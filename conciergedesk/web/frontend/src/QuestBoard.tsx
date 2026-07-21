import { useEffect, useState } from "react";
import { api } from "./api";

interface Quest {
  board: string;
  id: string;
  title: string;
  status: string;
  staff_ref?: string | null;
}

const DONE_STATES = new Set(["done", "blocked", "error", "cancelled"]);

export default function QuestBoard() {
  const [quests, setQuests] = useState<Quest[] | null>(null);
  const [clearing, setClearing] = useState(false);

  function load() {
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
  }
  useEffect(load, []);

  async function handleClearDone() {
    if (quests === null) return;
    setClearing(true);
    const boards = Array.from(new Set(quests.filter((q) => DONE_STATES.has(q.status)).map((q) => q.board)));
    try {
      await Promise.all(boards.map((b) => api.clearDoneKanbanTasks(b)));
    } finally {
      setClearing(false);
      load();
    }
  }

  if (quests === null) return <div className="empty-state">Loading quest board…</div>;

  const hasDone = quests.some((q) => DONE_STATES.has(q.status));

  if (quests.length === 0) {
    return <div className="empty-state">No quests posted yet — dispatch work through the chief's kanban tools.</div>;
  }

  return (
    <div>
      <div className="quest-board-toolbar">
        <button className="quest-clear-btn" onClick={handleClearDone} disabled={!hasDone || clearing}>
          {clearing ? "Clearing…" : "Clear completed"}
        </button>
      </div>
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
    </div>
  );
}
