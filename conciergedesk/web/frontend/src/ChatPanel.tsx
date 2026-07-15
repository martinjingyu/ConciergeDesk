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

export default function ChatPanel({ title, subtitle, avatar, loadHistory, send, reloadKey }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setLoading(true);
    loadHistory()
      .then((r) => setMessages(r.messages))
      .catch(() => setMessages([]))
      .finally(() => setLoading(false));
  }, [reloadKey]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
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
    <div className="panel chat-col">
      <div className="chat-header">
        <div className="avatar">{avatar}</div>
        <div>
          <h2>{title}</h2>
          {subtitle && <p>{subtitle}</p>}
        </div>
      </div>
      <div className="messages" ref={scrollRef}>
        {loading && <div className="empty-state">Loading…</div>}
        {!loading && shown.length === 0 && (
          <div className="empty-state">Say hello — this conversation just keeps going, no need to start over.</div>
        )}
        {shown.map((m, i) => (
          <div key={i} className={`bubble ${m.role}`}>
            {m.content}
          </div>
        ))}
        {busy && <div className="bubble assistant">…</div>}
      </div>
      <div className="composer">
        <textarea
          rows={2}
          value={draft}
          placeholder="Type a message…"
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              onSend();
            }
          }}
        />
        <button onClick={onSend} disabled={busy || !draft.trim()}>
          Send
        </button>
      </div>
    </div>
  );
}
