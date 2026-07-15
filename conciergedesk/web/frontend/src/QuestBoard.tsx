import { useEffect, useState } from "react";
import { api } from "./api";

interface Quest {
  board: string;
  id: string;
  title: string;
  status: string;
  staff_ref?: string | null;
}

export default function QuestBoard() {
  const [quests, setQuests] = useState<Quest[] | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .kanbanBoards()
      .then(async (boards) => {
        const names = boards.map((b) => String(b.name));
        const details = await Promise.all(
          names.map((n) => api.kanbanBoardDetail(n).catch(() => ({ tasks: [] })))
        );
        if (cancelled) return;
        const all: Quest[] = [];
        details.forEach((d, i) => {
          for (const t of d.tasks || []) {
            all.push({
              board: names[i],
              id: String(t.id),
              title: String(t.title || t.id),
              status: String(t.status || "?"),
              staff_ref: (t.staff_ref as string | null) ?? null,
            });
          }
        });
        setQuests(all);
      })
      .catch(() => setQuests([]));
    return () => { cancelled = true; };
  }, []);

  if (quests === null) return <div className="empty-state">Loading quest board…</div>;
  if (quests.length === 0) {
    return <div className="empty-state">No quests posted yet — dispatch work through the chief's kanban tools.</div>;
  }

  return (
    <div className="quest-board">
      {quests.map((q) => (
        <div className="quest-card" key={`${q.board}/${q.id}`}>
          <div className="quest-title">{q.title}</div>
          <div className="quest-meta">{q.staff_ref ? `assigned: ${q.staff_ref}` : "unassigned"}</div>
          <div className="quest-meta">board: {q.board}</div>
          <span className={`quest-status ${q.status}`}>{q.status}</span>
        </div>
      ))}
    </div>
  );
}
