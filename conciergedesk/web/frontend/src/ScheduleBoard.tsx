import { useEffect, useState } from "react";
import { api, type Schedule } from "./api";

export default function ScheduleBoard() {
  const [schedules, setSchedules] = useState<Schedule[] | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .listSchedules()
      .then((res) => {
        if (!cancelled) setSchedules(res.schedules);
      })
      .catch(() => setSchedules([]));
    return () => { cancelled = true; };
  }, []);

  async function handleCancel(s: Schedule) {
    try {
      await api.cancelSchedule(s.staff, s.id);
      setSchedules((prev) => prev && prev.map((x) => (x.id === s.id ? { ...x, active: false } : x)));
    } catch {
      // ignore -- button stays clickable, user can retry
    }
  }

  if (schedules === null) return <div className="empty-state">Loading schedule board…</div>;
  if (schedules.length === 0) {
    return <div className="empty-state">No schedules yet — ask any staff to set a reminder or check-in for itself.</div>;
  }

  return (
    <div className="schedule-board">
      {schedules.map((s) => (
        <div className="schedule-row" key={`${s.staff}/${s.id}`}>
          <div className="schedule-title">{s.title}</div>
          <div className="schedule-meta">staff: {s.staff}</div>
          <div className="schedule-meta">next: {s.run_at}{s.repeat ? ` (${s.repeat})` : ""}</div>
          <span className={`schedule-status ${s.active ? "active" : "inactive"}`}>
            {s.active ? "active" : "inactive"}
          </span>
          {s.active && (
            <button className="schedule-cancel" onClick={() => handleCancel(s)}>
              cancel
            </button>
          )}
        </div>
      ))}
    </div>
  );
}
