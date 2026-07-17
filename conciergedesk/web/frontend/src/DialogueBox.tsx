import { useEffect, useRef, useState } from "react";
import type { ChatMessage } from "./api";

interface Props {
  title: string;
  subtitle?: string;
  avatar: string;
  loadHistory: () => Promise<{ messages: ChatMessage[] }>;
  send: (message: string) => Promise<{ final: string }>;
  reloadKey: string;
}

function displayableMessages(messages: ChatMessage[]): ChatMessage[] {
  // Working history may contain a compaction-summary user message and tool-call
  // exchanges -- only show plain user/assistant turns with real text content.
  return messages.filter(
    (m) =>
      (m.role === "user" || m.role === "assistant") &&
      typeof m.content === "string" &&
      m.content.trim().length > 0 &&
      !m.content.startsWith("[CONTEXT COMPACTION")
  );
}

export default function DialogueBox({ title, subtitle, avatar, loadHistory, send, reloadKey }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setLoading(true);
    loadHistory()
      .then((r) => setMessages(r.messages))
      .catch(() => setMessages([]))
      .finally(() => setLoading(false));
  }, [reloadKey]);

  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, busy]);

  async function onSend() {
    const text = draft.trim();
    if (!text || busy) return;
    setDraft("");
    setMessages((m) => [...m, { role: "user", content: text }]);
    setBusy(true);
    try {
      const r = await send(text);
      setMessages((m) => [...m, { role: "assistant", content: r.final }]);
    } catch (e) {
      setMessages((m) => [...m, { role: "assistant", content: `(error: ${String(e)})` }]);
    } finally {
      setBusy(false);
    }
  }

  const shown = displayableMessages(messages);

  return (
    <div className="panel dialogue-col">
      <div className="dialogue-log" ref={logRef}>
        {loading && <div className="empty-state">Loading…</div>}
        {!loading && shown.length === 0 && (
          <div className="empty-state">Walk up and say hello — this conversation just keeps going, no need to start over.</div>
        )}
        {shown.map((m, i) => (
          <div key={i} className={`dialogue-line ${m.role}`}>
            <span className="dialogue-portrait">{m.role === "user" ? "🧑" : avatar}</span>
            <div className="dialogue-bubble">{m.content}</div>
          </div>
        ))}
        {busy && (
          <div className="dialogue-line assistant">
            <span className="dialogue-portrait">{avatar}</span>
            <div className="dialogue-bubble">…</div>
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
          <button className="dialogue-send" onClick={onSend} disabled={busy || !draft.trim()}>
            ▶ Talk
          </button>
        </div>
      </div>
    </div>
  );
}
