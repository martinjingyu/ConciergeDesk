import { useEffect, useRef, useState } from "react";
import { marked } from "marked";
import type { ChatMessage, SendResult } from "./api";

interface Props {
  title: string;
  subtitle?: string;
  avatar: string;
  loadHistory: () => Promise<{ messages: ChatMessage[] }>;
  send: (message: string, liveId: string) => Promise<SendResult>;
  loadLive: (liveId: string) => Promise<{ status: string; messages: ChatMessage[] }>;
  reloadKey: string;
  // Staff-scoped "is this agent mid-loop right now" signal, sourced from the roster
  // poll (GET /api/staff) rather than this tab's own live_id -- lets a turn started
  // elsewhere (another tab, a kanban dispatch, a fired schedule) still show progress
  // here once you select that staff.
  running: boolean;
  loadRunning: () => Promise<{ status: string; messages: ChatMessage[] }>;
  // Requests a stop at the next checkpoint (before the next LLM call, between tool
  // calls, or now during a retry's backoff sleep too) -- not instant if a call is
  // actually in flight, see GeneralAgent's own cancel_check docs. Works for a turn
  // this tab started OR one it's only watching via `running` (kanban/schedule/
  // another tab) -- cancellation is per-staff, not tied to this tab's own live_id.
  onCancel: () => Promise<{ ok: boolean }>;
}

interface ActionStep {
  thought: string;
  toolName: string;
  args: string;
  result: string | null;
}

interface Turn {
  user: string;
  isNotification: boolean;
  steps: ActionStep[];
  finalText: string | null;
}

function prettyJson(text: string): string {
  try {
    return JSON.stringify(JSON.parse(text), null, 2);
  } catch {
    return text;
  }
}

const NOTIFICATION_PREFIXES = [
  "[kanban notification]",
  "[scheduled task]",
  "[chief update]",
  "[staff question]",
  "[staff report]",
];

function notificationLabel(content: string): string {
  if (content.startsWith("[kanban notification]")) return "Kanban board finished — reviewing results";
  if (content.startsWith("[scheduled task]")) return "Scheduled check-in fired";
  if (content.startsWith("[chief update]")) return "Message from chief";
  if (content.startsWith("[staff question]")) return "A staff member is asking chief something";
  if (content.startsWith("[staff report]")) return "A staff member flagged a self-review report";
  return "System notification";
}

// Working history is the raw OpenAI-format transcript (user / assistant-with-tool_calls /
// tool / final-assistant, repeated). Group it into one entry per user message so each
// turn's tool-call steps can render as a separate collapsible action log above the
// final reply, instead of dumping the whole raw transcript into the chat log.
function groupIntoTurns(messages: ChatMessage[]): Turn[] {
  const turns: Turn[] = [];
  let current: Turn | null = null;
  let stepById: Record<string, ActionStep> = {};

  for (const m of messages) {
    if (m.role === "user") {
      const content = typeof m.content === "string" ? m.content : "";
      if (content.startsWith("[CONTEXT COMPACTION")) continue; // synthetic, not a real turn
      // A kanban board finishing, a staff-set schedule firing, or chief's memory-update
      // pass deciding another staff should hear something, all trigger a real turn on
      // that staff (see tools/kanban.py's fire_notifications, scheduler.py, and
      // persona_chat._dispatch_chief_message -- all funnel through notify_staff) with
      // one of these prefixes -- it's not something the user typed, render it distinctly
      // (not as a user bubble).
      const isNotification = NOTIFICATION_PREFIXES.some((p) => content.startsWith(p));
      current = { user: content, isNotification, steps: [], finalText: null };
      turns.push(current);
      stepById = {};
      continue;
    }
    if (!current) continue;
    if (m.role === "assistant") {
      const toolCalls = (m.tool_calls as Array<{ id: string; function: { name: string; arguments: string } }>) || [];
      if (toolCalls.length > 0) {
        const thought = typeof m.content === "string" ? m.content : "";
        for (const tc of toolCalls) {
          if (tc.function?.name === "respond_to_user") {
            // The turn's real final answer lives in THIS tool call's arguments, not
            // a separate plain-content assistant message -- pull it out instead of
            // burying it as just another step in the collapsed action log.
            try {
              const args = JSON.parse(tc.function.arguments || "{}");
              if (typeof args.message === "string" && args.message.trim()) {
                current.finalText = args.message;
              }
            } catch {
              // malformed arguments -- fall through, nothing to show for this call
            }
            continue;
          }
          const step: ActionStep = { thought, toolName: tc.function?.name || "?", args: tc.function?.arguments || "", result: null };
          current.steps.push(step);
          stepById[tc.id] = step;
        }
      } else if (typeof m.content === "string" && m.content.trim()) {
        current.finalText = m.content;
      }
      continue;
    }
    if (m.role === "tool") {
      const step = stepById[String(m.tool_call_id)];
      if (step) step.result = typeof m.content === "string" ? m.content : JSON.stringify(m.content);
    }
  }
  return turns;
}

function ActionLog({ steps, defaultOpen }: { steps: ActionStep[]; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(!!defaultOpen);
  return (
    <div className="action-log">
      <button className="action-log-toggle" onClick={() => setOpen((o) => !o)}>
        {open ? "▾" : "▸"} {steps.length} action{steps.length === 1 ? "" : "s"}
      </button>
      {open && (
        <div className="action-log-body">
          {steps.map((s, i) => (
            <div className="action-step" key={i}>
              {s.thought && <div className="action-thought">{s.thought}</div>}
              <div className="action-tool-name">🔧 {s.toolName}</div>
              <pre className="action-args">{prettyJson(s.args)}</pre>
              {s.result && <pre className="action-result">{prettyJson(s.result)}</pre>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

const LIVE_POLL_MS = 700;
const IDLE_POLL_MS = 8000;

export default function DialogueBox({ title, subtitle, avatar, loadHistory, send, loadLive, reloadKey, running, loadRunning, onCancel }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [canceling, setCanceling] = useState(false);
  const [loading, setLoading] = useState(true);
  const [pendingUser, setPendingUser] = useState<string | null>(null);
  const [liveTurn, setLiveTurn] = useState<Turn | null>(null);
  const [liveStatus, setLiveStatus] = useState<string | null>(null);
  const [externalLive, setExternalLive] = useState<Turn | null>(null);
  const [externalStatus, setExternalStatus] = useState<string | null>(null);
  const logRef = useRef<HTMLDivElement>(null);
  const pollRef = useRef<number | null>(null);
  const externalPollRef = useRef<number | null>(null);
  const busyRef = useRef(busy);
  busyRef.current = busy;
  // "Stick to bottom" like a normal chat UI: auto-scroll on new content only while the
  // user is already near the bottom. Once they scroll up to read history, repeated
  // live-turn updates (every 700ms mid-generation) must not yank them back down.
  const stickToBottomRef = useRef(true);

  function handleLogScroll() {
    const el = logRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    stickToBottomRef.current = distanceFromBottom < 80;
  }

  function refresh() {
    return loadHistory()
      .then((r) => setMessages(r.messages))
      .catch(() => setMessages([]));
  }

  useEffect(() => {
    setLoading(true);
    stickToBottomRef.current = true; // switching staff/reloading -- always land at the bottom
    // This component instance is reused across staff switches (no key-based remount --
    // see App.tsx's history for why: adding key={activeStaffName} here caused DialogueBox
    // instances to accumulate instead of replacing each other, a real React-reconciliation
    // oddity specific to this component that wasn't worth chasing further once a clean
    // workaround existed). So any in-flight turn state from whichever staff was active
    // before must be reset by hand here, or switching staff mid-turn would keep showing
    // the PREVIOUS staff's busy/pendingUser/liveTurn indicators on the new staff's view.
    if (pollRef.current !== null) {
      window.clearInterval(pollRef.current);
      pollRef.current = null;
    }
    if (externalPollRef.current !== null) {
      window.clearInterval(externalPollRef.current);
      externalPollRef.current = null;
    }
    setBusy(false);
    setCanceling(false);
    setPendingUser(null);
    setLiveTurn(null);
    setLiveStatus(null);
    setExternalLive(null);
    setExternalStatus(null);
    refresh().finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reloadKey]);

  useEffect(() => {
    // A turn that's running but wasn't started by this tab (another tab, a kanban
    // dispatch, a fired schedule) -- surface its progress the same way onSend()'s
    // own poll does, sourced from the roster-driven `running` prop instead of a
    // tab-local live_id. Skipped while this tab is already tracking its own turn
    // (busyRef) so the two overlays never fight over the same UI.
    if (!running || busyRef.current) {
      if (externalPollRef.current !== null) {
        window.clearInterval(externalPollRef.current);
        externalPollRef.current = null;
      }
      if (externalLive !== null || externalStatus !== null) {
        setExternalLive(null);
        setExternalStatus(null);
        setCanceling(false);
        refresh(); // pick up the now-finished turn through normal history
      }
      return;
    }
    if (externalPollRef.current !== null) return; // already polling
    const poll = async () => {
      const r = await loadRunning().catch(() => null);
      if (!r) return;
      setExternalStatus(r.status);
      // A kanban-dispatched task, a fired schedule, or a chief broadcast never carries
      // a live_id (see persona_chat.py's running_turn docstring), so r.messages is
      // routinely empty even though the staff genuinely is running -- externalStatus
      // alone (rendered below as a plain "working" bubble) is what covers that case.
      // Only replace it with real step-by-step detail once there's something to show.
      if (r.messages.length === 0) return;
      const turns = groupIntoTurns(r.messages);
      if (turns.length > 0) setExternalLive(turns[turns.length - 1]);
    };
    poll(); // fire immediately -- switching onto an already-running staff shouldn't
    // wait out a full LIVE_POLL_MS/roster-poll cycle before anything shows.
    externalPollRef.current = window.setInterval(poll, LIVE_POLL_MS);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running, reloadKey]);

  useEffect(() => {
    // Idle polling: a kanban board finishing can trigger a real turn on this staff
    // (chief especially -- see tools/kanban.py's fire_notifications) with nobody
    // having sent a message, so the new turn needs to surface on its own instead of
    // waiting for the user to send something or switch tabs. Skipped while busy
    // (the live-turn poll already covers that case) and length-checked so an
    // unchanged history never disrupts scroll position or in-progress state.
    const id = window.setInterval(() => {
      if (busyRef.current) return;
      loadHistory()
        .then((r) => setMessages((prev) => (r.messages.length !== prev.length ? r.messages : prev)))
        .catch(() => {});
    }, IDLE_POLL_MS);
    return () => window.clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reloadKey]);

  useEffect(() => {
    if (!stickToBottomRef.current) return;
    // "auto" (instant), not "smooth" -- an in-flight smooth-scroll animation fires
    // scroll events at intermediate (still far-from-bottom) positions, which the
    // handleLogScroll listener below would misread as "user scrolled up" and cancel
    // the very stick-to-bottom behavior this effect is trying to do.
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: "auto" });
  }, [messages, busy, liveTurn, externalLive, running]);

  useEffect(() => {
    // Stop polling if the component unmounts (e.g. switching staff) mid-turn.
    return () => {
      if (pollRef.current !== null) window.clearInterval(pollRef.current);
      if (externalPollRef.current !== null) window.clearInterval(externalPollRef.current);
    };
  }, []);

  async function sendWhileBusy(text: string) {
    // A turn is already in flight for this staff (this tab's own send, or an
    // external trigger) -- don't start a second poll loop or touch pendingUser/
    // liveTurn/externalLive, that state belongs to whichever turn is already
    // running. send_or_inject() (persona_chat.py) queues this for that turn to pick
    // up at its next tool-result checkpoint instead of blocking behind it.
    try {
      const result = await send(text, crypto.randomUUID());
      if (!result.injected) {
        // Rare race: nothing was actually running by the time this reached the
        // server (the in-flight turn finished in the gap), so it just ran as a
        // real, complete turn of its own -- pick up its result.
        await refresh();
      }
      // injected: true -- nothing else to do here. It's now part of the running
      // turn's own messages; that turn's own poll (this tab's pollRef, or the
      // external-turn effect) will surface it once that turn finishes and calls
      // refresh() itself.
    } catch {
      // Best effort -- if this genuinely fails (server unreachable), the user can
      // just send it again once things recover; nothing to reconcile locally here
      // since this message was never optimistically rendered.
    }
  }

  async function onSend() {
    const text = draft.trim();
    if (!text) return;
    setDraft("");

    if (busy || running) {
      await sendWhileBusy(text);
      return;
    }

    setBusy(true);
    setPendingUser(text); // shows immediately, not only after the whole turn finishes
    setLiveTurn(null);
    stickToBottomRef.current = true; // sending a message re-anchors to the bottom

    const liveId = crypto.randomUUID();
    pollRef.current = window.setInterval(async () => {
      const r = await loadLive(liveId).catch(() => null);
      if (!r) return;
      setLiveStatus(r.status);
      if (r.messages.length === 0) return;
      const turns = groupIntoTurns(r.messages);
      if (turns.length > 0) setLiveTurn(turns[turns.length - 1]);
    }, LIVE_POLL_MS);

    try {
      await send(text, liveId);
      await refresh(); // re-fetch so this turn's real tool-call steps are available, not just the final text
    } catch (e) {
      // persona_chat.send_message() now saves whatever actually completed (plus a
      // failure note) before re-raising, even when the turn itself errored out -- so
      // the real, persisted record (not just this local guess) is one refresh() away.
      // Only fall back to a synthetic local message if that refresh itself fails too
      // (e.g. the server is genuinely unreachable), so the user still sees SOMETHING.
      await refresh().catch(() => {
        setMessages((m) => [...m, { role: "user", content: text }, { role: "assistant", content: `(error: ${String(e)})` }]);
      });
    } finally {
      if (pollRef.current !== null) window.clearInterval(pollRef.current);
      pollRef.current = null;
      setPendingUser(null);
      setLiveTurn(null);
      setLiveStatus(null);
      setBusy(false);
      setCanceling(false);
    }
  }

  async function handleCancel() {
    setCanceling(true);
    await onCancel().catch(() => {});
    // Not cleared here -- the turn is still technically running until its own
    // finally block above (or the running-effect's cleared-external-turn branch)
    // flips busy/running back to false; clearing canceling early would let the
    // button re-enable and look clickable again before the cancel has actually
    // taken effect.
  }

  const turns = groupIntoTurns(messages);

  function handleExportPdf() {
    // No PDF library, no generated file -- print-only CSS (see index.css's
    // @media print block) hides everything except the conversation itself when
    // this fires, and the browser's own print dialog is what actually produces the
    // PDF ("Save as PDF" as the destination). Zero new dependencies, and it
    // inherits real text/markdown rendering for free since it's the same DOM.
    window.print();
  }

  return (
    <div className="panel dialogue-col">
      <div className="dialogue-toolbar">
        <button className="export-pdf-btn" onClick={handleExportPdf} title="Opens your browser's print dialog -- choose 'Save as PDF' as the destination">
          📄 Export PDF
        </button>
      </div>
      <div className="dialogue-log" ref={logRef} onScroll={handleLogScroll}>
        <div className="print-only-heading">
          <div className="title">{avatar} {title}{subtitle ? ` — ${subtitle}` : ""}</div>
          <div className="subtitle">Exported {new Date().toLocaleString()}</div>
        </div>
        {loading && <div className="empty-state">Loading…</div>}
        {!loading && turns.length === 0 && !pendingUser && !running && (
          <div className="empty-state">Walk up and say hello — this conversation just keeps going, no need to start over.</div>
        )}
        {turns.map((turn, i) => (
          <div className="dialogue-turn" key={i}>
            {turn.isNotification ? (
              <div className="dialogue-system-marker">🔔 {notificationLabel(turn.user)}</div>
            ) : (
              <div className="dialogue-line user">
                <span className="dialogue-portrait">🧑</span>
                <div className="dialogue-bubble">{turn.user}</div>
              </div>
            )}
            {turn.steps.length > 0 && <ActionLog steps={turn.steps} />}
            {turn.finalText && (
              <div className="dialogue-line assistant">
                <span className="dialogue-portrait">{avatar}</span>
                <div
                  className="dialogue-bubble md-preview"
                  dangerouslySetInnerHTML={{ __html: marked.parse(turn.finalText) as string }}
                />
              </div>
            )}
          </div>
        ))}
        {pendingUser && (
          <div className="dialogue-turn">
            <div className="dialogue-line user">
              <span className="dialogue-portrait">🧑</span>
              <div className="dialogue-bubble">{pendingUser}</div>
            </div>
            {liveTurn && liveTurn.steps.length > 0 && <ActionLog steps={liveTurn.steps} defaultOpen />}
            {liveTurn?.finalText ? (
              <div className="dialogue-line assistant">
                <span className="dialogue-portrait">{avatar}</span>
                <div
                  className="dialogue-bubble md-preview"
                  dangerouslySetInnerHTML={{ __html: marked.parse(liveTurn.finalText) as string }}
                />
              </div>
            ) : (
              <div className="dialogue-line assistant">
                <span className="dialogue-portrait">{avatar}</span>
                <div className="dialogue-bubble">
                  {liveStatus === "compacting" ? "Tidying up memory before replying…" : "…"}
                </div>
              </div>
            )}
          </div>
        )}
        {!pendingUser && running && (
          <div className="dialogue-turn">
            {externalLive ? (
              <>
                {externalLive.isNotification ? (
                  <div className="dialogue-system-marker">🔔 {notificationLabel(externalLive.user)}</div>
                ) : (
                  <div className="dialogue-line user">
                    <span className="dialogue-portrait">🧑</span>
                    <div className="dialogue-bubble">{externalLive.user}</div>
                  </div>
                )}
                {externalLive.steps.length > 0 && <ActionLog steps={externalLive.steps} defaultOpen />}
                {externalLive.finalText && (
                  <div className="dialogue-line assistant">
                    <span className="dialogue-portrait">{avatar}</span>
                    <div
                      className="dialogue-bubble md-preview"
                      dangerouslySetInnerHTML={{ __html: marked.parse(externalLive.finalText) as string }}
                    />
                  </div>
                )}
              </>
            ) : (
              // No live_id (kanban dispatch / fired schedule / chief broadcast -- see
              // persona_chat.py's running_turn docstring) means there's no step-by-step
              // detail to show, but the roster's own lock-based `running` still knows
              // for certain this staff is genuinely mid-turn -- show that much rather
              // than nothing at all.
              <div className="dialogue-line assistant">
                <span className="dialogue-portrait">{avatar}</span>
                <div className="dialogue-bubble">
                  {externalStatus === "compacting" ? "Tidying up memory before replying…" : "Working…"}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
      <div className="dialogue-box">
        <span className="dialogue-nameplate">{avatar} {title}{subtitle ? ` — ${subtitle}` : ""}</span>
        <div className="dialogue-input-row">
          <textarea
            rows={2}
            value={draft}
            placeholder="Say something…"
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                onSend();
              }
            }}
          />
          <button
            className="dialogue-send"
            onClick={onSend}
            disabled={!draft.trim()}
            title={busy || running ? "Sends into the turn that's already running, instead of waiting for it to finish" : undefined}
          >
            {busy || running ? "▶ Send anyway" : "▶ Talk"}
          </button>
          {(busy || running) && (
            <button className="dialogue-cancel" onClick={handleCancel} disabled={canceling} title="Stop at the next checkpoint -- not instant if a call is currently in flight">
              {canceling ? "Stopping…" : "✕ Stop"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
