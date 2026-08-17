"""Per-staff schedule storage: staff/<name>/schedules.json -- see scheduler.py for the
background polling loop that actually fires these, and tools/schedule.py for the
LLM-facing schedule_create/schedule_list/schedule_cancel tools.

Each entry:
    {"id": "sch_xxxx", "prompt": "...", "title": "...",
     "run_at": "2026-07-25T09:00:00", "rrule": null | "FREQ=WEEKLY;BYDAY=MO,FR",
     "active": true, "created_at": "...", "last_fired_at": null}

Recurrence is expressed as a standard iCalendar RRULE string (RFC 5545, the same
format Google Calendar/Outlook use under the hood), computed via python-dateutil's
rrule module -- covers daily/weekly/monthly/yearly, arbitrary INTERVAL ("every 2
weeks"), and specific weekdays (BYDAY=MO,FR) uniformly, instead of hand-rolling a
separate case for each pattern as new ones come up. Deliberately restricted to a
narrow subset of RRULE fields (_ALLOWED_RRULE_KEYS below) -- the full spec has a lot
of rarely-needed surface area (BYSETPOS, BYYEARDAY, ...) that would just be more ways
for an LLM-authored rule to go wrong without adding real value here.

Lives under staff/, not sessions/, deliberately -- it's per-installation personal data
like chat history, so it gets the same staff/** merge=ours isolation already set up on
main (see .gitattributes): a schedule set up on a personal branch never crosses into
the clean install target on merge.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from dateutil.rrule import rrulestr

from . import staff as staff_api
from .filelock import FileLock

_ALLOWED_RRULE_KEYS = {"FREQ", "INTERVAL", "BYDAY", "COUNT", "UNTIL"}

CHECK_RESULTS_DIRNAME = "scheduled-checks"
CHECK_RESULT_RETENTION_DAYS = 30
"""record_check_result()'s output is a rolling log, not a durable record worth keeping
forever like memory.md -- each entry is only really useful for whatever consumed it
shortly after (chief's own digest, or the staff's own next check), so old entries are
pruned automatically rather than needing a manual cleanup button (contrast with the
Quest Board / diary entries, which ARE meant to be reviewed/curated later)."""


def _check_rrule_keys(rrule_str: str) -> None:
    body = rrule_str.split(":", 1)[-1]  # tolerate an optional leading "RRULE:"
    for part in body.split(";"):
        if not part:
            continue
        key = part.split("=", 1)[0].strip().upper()
        if key not in _ALLOWED_RRULE_KEYS:
            raise ValueError(
                f"Unsupported RRULE field {key!r} -- only {sorted(_ALLOWED_RRULE_KEYS)} are supported"
            )


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _lock_path(member: staff_api.StaffMember) -> Path | None:
    if member.schedules_path is None:
        return None
    return member.schedules_path.with_name(".schedules.lock")


def _lock(member: staff_api.StaffMember) -> FileLock:
    """The scheduler's background poll thread (mark_fired, on a 60s cadence) and a live
    chat turn (schedule_create/schedule_cancel, running in the main process or a
    kanban/scheduled-task subprocess) can both read-modify-write the same
    schedules.json at once -- without a lock, whichever writes last silently wins and
    the other's change is lost (e.g. a schedule created seconds before the scheduler
    happened to be firing a different entry for the same staff would just vanish, no
    error). Same lock-file mechanism as persona_chat's per-staff chat lock."""
    path = _lock_path(member)
    # No schedules_path means nothing to protect -- FileLock still needs *a* path, so
    # fall back to a path that can never collide with a real one rather than crashing.
    return FileLock(path if path is not None else Path(".unreachable-schedules.lock"))


def _read(member: staff_api.StaffMember) -> list[dict[str, Any]]:
    path = member.schedules_path
    if path is None or not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _write(member: staff_api.StaffMember, entries: list[dict[str, Any]]) -> None:
    path = member.schedules_path
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write-to-temp-then-rename: a reader that happens to read mid-write (the lock
    # above only serializes other create/cancel/mark_fired calls, not due_schedules'
    # plain reads) sees either the old or the new complete file, never a torn partial
    # write.
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def list_schedules(member: staff_api.StaffMember, *, active_only: bool = False) -> list[dict[str, Any]]:
    entries = _read(member)
    return [e for e in entries if e.get("active")] if active_only else entries


def _validate_run_at(run_at: str) -> None:
    # Validates the ISO format up front -- a malformed run_at would otherwise silently
    # never fire (due_schedules() skips unparseable entries rather than raising).
    parsed = datetime.fromisoformat(run_at)
    if parsed.tzinfo is not None:
        # due_schedules() compares against datetime.now() (naive, local) -- comparing a
        # naive and an aware datetime raises TypeError, which used to be uncaught and
        # would silently break every staff sorted after this one in that poll cycle,
        # every 60s, forever. Reject at creation time instead of discovering it there.
        raise ValueError(
            "run_at must be a naive local datetime with no timezone offset "
            "(e.g. '2026-07-25T09:00:00', not '...+08:00' or '...Z')"
        )


def _validate_rrule(run_at: str, rrule: str | None) -> str | None:
    rrule = (rrule or "").strip() or None
    if rrule is None:
        return None
    _check_rrule_keys(rrule)
    parsed = datetime.fromisoformat(run_at)
    try:
        rule = rrulestr(rrule, dtstart=parsed)
        first_occurrence = rule.after(parsed, inc=True)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Invalid rrule {rrule!r}: {exc}") from exc
    if first_occurrence is None:
        raise ValueError(f"rrule {rrule!r} produces no occurrences at or after run_at -- check COUNT/UNTIL")
    return rrule


def _validate_attach_check_results(attach_check_results: list[str] | None) -> list[str] | None:
    attach_check_results = [str(s).strip() for s in (attach_check_results or []) if str(s).strip()] or None
    if attach_check_results is not None:
        known = set(staff_api.list_staff())
        unknown = [s for s in attach_check_results if s not in known]
        if unknown:
            raise ValueError(f"attach_check_results references unknown staff: {unknown}")
    return attach_check_results


def create_schedule(
    member: staff_api.StaffMember,
    *,
    prompt: str,
    run_at: str,
    rrule: str | None = None,
    title: str = "",
    attach_check_results: list[str] | None = None,
) -> dict[str, Any]:
    _validate_run_at(run_at)
    rrule = _validate_rrule(run_at, rrule)
    attach_check_results = _validate_attach_check_results(attach_check_results)

    entry = {
        "id": f"sch_{uuid.uuid4().hex[:8]}",
        "prompt": prompt,
        "title": title.strip() or prompt.strip()[:60],
        "run_at": run_at,
        "rrule": rrule,
        "attach_check_results": attach_check_results,
        "active": True,
        "created_at": _now(),
        "last_fired_at": None,
    }
    with _lock(member):
        entries = _read(member)
        entries.append(entry)
        _write(member, entries)
    return entry


def update_schedule(
    member: staff_api.StaffMember,
    schedule_id: str,
    *,
    prompt: str | None = None,
    run_at: str | None = None,
    rrule: str | None = None,
    title: str | None = None,
    attach_check_results: list[str] | None = None,
    active: bool | None = None,
) -> dict[str, Any] | None:
    """Only fields explicitly passed (not None) are changed -- None means "leave as
    is", not "clear this field" (attach_check_results/rrule can still be explicitly
    cleared by passing [] / "" rather than omitting them, since _validate_* already
    treats an empty list/string as "no value" and returns None for the stored field)."""
    with _lock(member):
        entries = _read(member)
        target = next((e for e in entries if e.get("id") == schedule_id), None)
        if target is None:
            return None

        new_run_at = run_at if run_at is not None else target["run_at"]
        if run_at is not None:
            _validate_run_at(new_run_at)
        if rrule is not None:
            target["rrule"] = _validate_rrule(new_run_at, rrule)
        if run_at is not None:
            target["run_at"] = new_run_at
        if prompt is not None:
            target["prompt"] = prompt
        if title is not None:
            target["title"] = title.strip() or target["prompt"].strip()[:60]
        if attach_check_results is not None:
            target["attach_check_results"] = _validate_attach_check_results(attach_check_results)
        if active is not None:
            target["active"] = active

        _write(member, entries)
        return target


def cancel_schedule(member: staff_api.StaffMember, schedule_id: str) -> bool:
    with _lock(member):
        entries = _read(member)
        found = False
        for e in entries:
            if e.get("id") == schedule_id and e.get("active"):
                e["active"] = False
                found = True
        if found:
            _write(member, entries)
    return found


def delete_schedule(member: staff_api.StaffMember, schedule_id: str) -> bool:
    """Unlike cancel_schedule (deactivates, keeps the record), this actually removes
    the entry -- for when the schedule shouldn't have existed at all (created by
    mistake, duplicate), not just stopped from firing again."""
    with _lock(member):
        entries = _read(member)
        remaining = [e for e in entries if e.get("id") != schedule_id]
        found = len(remaining) != len(entries)
        if found:
            _write(member, remaining)
    return found


def prune_dead_schedules(member: staff_api.StaffMember, *, older_than: timedelta) -> int:
    """Removes entries that can never fire again (active=False -- either explicitly
    cancelled, or a recurrence that's exhausted its own COUNT/UNTIL via mark_fired)
    AND have been that way for a while, so a schedule someone just cancelled a
    minute ago and might reconsider isn't yanked out from under them. "A while" is
    measured from last_fired_at if the entry ever fired, otherwise created_at (a
    cancelled-before-ever-firing entry has no last_fired_at to anchor on). Called by
    gc.py's periodic sweep -- see its own module docstring for why this, unlike
    cancel_schedule's soft deactivate, is a real deletion."""
    cutoff = datetime.now() - older_than
    with _lock(member):
        entries = _read(member)
        keep = []
        removed = 0
        for e in entries:
            if e.get("active"):
                keep.append(e)
                continue
            anchor = e.get("last_fired_at") or e.get("created_at")
            try:
                stale = anchor is None or datetime.fromisoformat(anchor) < cutoff
            except ValueError:
                stale = True  # unparseable timestamp -- treat as old enough to clean up
            if stale:
                removed += 1
            else:
                keep.append(e)
        if removed:
            _write(member, keep)
    return removed


def next_run_at(run_at: str, rrule: str | None, *, now: datetime | None = None) -> str | None:
    """The next fire time strictly after `now`, given the RRULE anchored at `run_at`.
    None means "no more firings" -- caller should deactivate (one-shot reminder, or a
    recurring rule that's exhausted its COUNT/UNTIL).

    Alarm-clock semantics, not a catch-up queue, for free: dateutil's rrule.after()
    computes the next occurrence directly rather than enumerating every missed one, so
    a recurring schedule missed for 5 days (app was down/asleep) fires once (now-ish)
    when the app comes back, not 5 times in rapid succession on the next 5 polls."""
    if not rrule:
        return None
    now = now or datetime.now()
    dtstart = datetime.fromisoformat(run_at)
    nxt = rrulestr(rrule, dtstart=dtstart).after(now, inc=False)
    return nxt.isoformat(timespec="seconds") if nxt is not None else None


def mark_fired(member: staff_api.StaffMember, schedule_id: str, *, now: datetime | None = None) -> dict[str, Any] | None:
    """Called by the scheduler right before spawning a subprocess for this entry --
    NOT after -- so the rescheduled/deactivated state is persisted immediately and a
    long-running fire can't leave the entry looking "still due" and get picked up
    twice on the next poll. Returns the updated entry, or None if not found/inactive."""
    with _lock(member):
        entries = _read(member)
        updated: dict[str, Any] | None = None
        for e in entries:
            if e.get("id") == schedule_id and e.get("active"):
                e["last_fired_at"] = _now()
                new_run_at = next_run_at(e["run_at"], e.get("rrule"), now=now)
                if new_run_at is None:
                    e["active"] = False
                else:
                    e["run_at"] = new_run_at
                updated = e
                break
        if updated is not None:
            _write(member, entries)
    return updated


def due_schedules(member: staff_api.StaffMember, *, now: datetime | None = None) -> list[dict[str, Any]]:
    now = now or datetime.now()
    due = []
    for e in list_schedules(member, active_only=True):
        # create_schedule() rejects timezone-aware run_at now, but this stays
        # defensive against pre-existing/hand-edited entries -- comparing a naive and
        # an aware datetime raises TypeError, and this whole call sits inside
        # scheduler.py's per-staff loop with no per-entry isolation, so one bad entry
        # here used to silently block every staff sorted after it, every poll, forever.
        try:
            run_at = datetime.fromisoformat(e["run_at"])
            if run_at.tzinfo is not None:
                run_at = run_at.replace(tzinfo=None)
            is_due = run_at <= now
        except (KeyError, TypeError, ValueError):
            continue
        if is_due:
            due.append(e)
    return due


def _check_results_dir(member: staff_api.StaffMember) -> Path | None:
    if member.workspace_path is None:
        return None
    return member.workspace_path / CHECK_RESULTS_DIRNAME


def _prune_old_check_results(member: staff_api.StaffMember, *, now: datetime | None = None) -> None:
    directory = _check_results_dir(member)
    if directory is None or not directory.exists():
        return
    now = now or datetime.now()
    cutoff = now - timedelta(days=CHECK_RESULT_RETENTION_DAYS)
    for f in directory.glob("*.md"):
        try:
            file_date = datetime.strptime(f.stem, "%Y-%m-%d")
        except ValueError:
            continue  # not one of ours (unexpected filename) -- leave it alone
        if file_date < cutoff:
            try:
                f.unlink()
            except OSError:
                pass


def record_check_result(member: staff_api.StaffMember, content: str, *, now: datetime | None = None) -> Path | None:
    """Writes today's scheduled-check finding to a fixed, date-stamped location --
    staff/<name>/workspace/scheduled-checks/<YYYY-MM-DD>.md -- so chief (or the staff
    itself, later) can find exactly what's new without guessing a path or re-reading
    the staff's entire memory. Calling this again the same day overwrites that day's
    entry. Also prunes entries older than CHECK_RESULT_RETENTION_DAYS as a side effect,
    so this rolling log doesn't grow forever without needing a separate cleanup step."""
    directory = _check_results_dir(member)
    if directory is None:
        return None
    now = now or datetime.now()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{now.strftime('%Y-%m-%d')}.md"
    path.write_text(content.strip() + "\n", encoding="utf-8")
    _prune_old_check_results(member, now=now)
    return path


def read_check_result(member: staff_api.StaffMember, *, date_str: str | None = None) -> str | None:
    """Today's (or a specific date's) recorded check result for this staff, or None if
    there isn't one -- used by scheduler.py to inline attach_check_results content into
    a fired prompt without any tool call/LLM round-trip."""
    directory = _check_results_dir(member)
    if directory is None:
        return None
    date_str = date_str or datetime.now().strftime("%Y-%m-%d")
    path = directory / f"{date_str}.md"
    if not path.exists():
        return None
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip() or None
    except OSError:
        return None


def all_schedules_across_staff() -> list[dict[str, Any]]:
    """Every schedule for every staff member, each entry tagged with its owning
    staff -- backs the web UI's cross-staff Schedule Board (GET /api/schedules)."""
    result: list[dict[str, Any]] = []
    for name in staff_api.list_staff():
        try:
            member = staff_api.load_staff(name)
        except FileNotFoundError:
            continue
        for entry in list_schedules(member):
            result.append({**entry, "staff": name})
    return result
