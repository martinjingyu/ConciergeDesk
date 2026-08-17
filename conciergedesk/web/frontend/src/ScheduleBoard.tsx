import { useEffect, useMemo, useState } from "react";
import { api, type Schedule } from "./api";

interface Props {
  staffName: string;
  isChief: boolean;
}

export default function ScheduleBoard({ staffName, isChief }: Props) {
  const [schedules, setSchedules] = useState<Schedule[] | null>(null);
  // Chief only -- "" means no filter (show everyone). A non-chief staff's own view
  // is never filterable, it's just always scoped to itself (see `visible` below).
  const [staffFilter, setStaffFilter] = useState("");

  useEffect(() => {
    let cancelled = false;
    api
      .listSchedules()
      .then((res) => {
        if (!cancelled) setSchedules(res.schedules);
      })
      .catch(() => setSchedules([]));
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleCancel(s: Schedule) {
    try {
      await api.cancelSchedule(s.staff, s.id);
      setSchedules((prev) => prev && prev.map((x) => (x.id === s.id ? { ...x, active: false } : x)));
    } catch {
      // ignore -- button stays clickable, user can retry
    }
  }

  async function handleDelete(s: Schedule) {
    try {
      await api.deleteSchedule(s.staff, s.id);
      setSchedules((prev) => prev && prev.filter((x) => x.id !== s.id));
    } catch {
      // ignore -- row stays, user can retry
    }
  }

  // A plain staff's own tab only ever shows its own schedules -- with 15+ staff each
  // running several, "everyone's schedules mixed together" on every single tab was
  // the actual readability complaint this component existed to fix. Chief keeps the
  // cross-staff view (it's the one place a "what's scheduled across everyone" answer
  // actually belongs), with a filter to narrow down instead of always showing all.
  const visible = useMemo(() => {
    if (!schedules) return schedules;
    if (!isChief) return schedules.filter((s) => s.staff === staffName);
    return staffFilter ? schedules.filter((s) => s.staff === staffFilter) : schedules;
  }, [schedules, isChief, staffName, staffFilter]);

  const staffOptions = useMemo(() => {
    if (!isChief || !schedules) return [];
    return Array.from(new Set(schedules.map((s) => s.staff))).sort();
  }, [isChief, schedules]);

  if (schedules === null || visible === null) return <div className="empty-state">Loading schedule board…</div>;

  return (
    <div className="schedule-board">
      {isChief && staffOptions.length > 0 && (
        <div className="schedule-filter-row">
          <label htmlFor="schedule-staff-filter">Staff:</label>
          <select
            id="schedule-staff-filter"
            value={staffFilter}
            onChange={(e) => setStaffFilter(e.target.value)}
          >
            <option value="">All staff</option>
            {staffOptions.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </div>
      )}
      {visible.length === 0 ? (
        <div className="empty-state">
          {isChief
            ? "No schedules yet — ask any staff to set a reminder or check-in for itself."
            : "No schedules for this staff yet — ask it to set a reminder or check-in for itself."}
        </div>
      ) : (
        visible.map((s) => (
          <div className="schedule-row" key={`${s.staff}/${s.id}`}>
            <div className="schedule-title">{s.title}</div>
            {isChief && <div className="schedule-meta">staff: {s.staff}</div>}
            <div className="schedule-meta">next: {s.run_at}{s.rrule ? ` (${s.rrule})` : ""}</div>
            <span className={`schedule-status ${s.active ? "active" : "inactive"}`}>
              {s.active ? "active" : "inactive"}
            </span>
            {s.active && (
              <button className="schedule-cancel" onClick={() => handleCancel(s)}>
                cancel
              </button>
            )}
            <button className="schedule-delete" onClick={() => handleDelete(s)}>
              delete
            </button>
          </div>
        ))
      )}
    </div>
  );
}
