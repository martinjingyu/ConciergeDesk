"""Per-staff schedule storage: staff/<name>/schedules.json -- see scheduler.py for the
background polling loop that actually fires these, and tools/schedule.py for the
LLM-facing schedule_create/schedule_list/schedule_cancel tools.

Each entry:
    {"id": "sch_xxxx", "prompt": "...", "title": "...",
     "run_at": "2026-07-25T09:00:00", "repeat": null | "daily" | "weekly",
     "active": true, "created_at": "...", "last_fired_at": null}

Lives under staff/, not sessions/, deliberately -- it's per-installation personal data
like chat history, so it gets the same staff/** merge=ours isolation already set up on
main (see .gitattributes): a schedule set up on a personal branch never crosses into
the clean install target on merge.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta
from typing import Any

from . import staff as staff_api

VALID_REPEATS = {"daily", "weekly"}


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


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
    path.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")


def list_schedules(member: staff_api.StaffMember, *, active_only: bool = False) -> list[dict[str, Any]]:
    entries = _read(member)
    return [e for e in entries if e.get("active")] if active_only else entries


def create_schedule(
    member: staff_api.StaffMember,
    *,
    prompt: str,
    run_at: str,
    repeat: str | None = None,
    title: str = "",
) -> dict[str, Any]:
    # Validates the ISO format up front -- a malformed run_at would otherwise silently
    # never fire (due_schedules() skips unparseable entries rather than raising).
    datetime.fromisoformat(run_at)
    if repeat is not None and repeat not in VALID_REPEATS:
        raise ValueError(f"repeat must be one of {sorted(VALID_REPEATS)} or omitted, got {repeat!r}")

    entry = {
        "id": f"sch_{uuid.uuid4().hex[:8]}",
        "prompt": prompt,
        "title": title.strip() or prompt.strip()[:60],
        "run_at": run_at,
        "repeat": repeat,
        "active": True,
        "created_at": _now(),
        "last_fired_at": None,
    }
    entries = _read(member)
    entries.append(entry)
    _write(member, entries)
    return entry


def cancel_schedule(member: staff_api.StaffMember, schedule_id: str) -> bool:
    entries = _read(member)
    found = False
    for e in entries:
        if e.get("id") == schedule_id and e.get("active"):
            e["active"] = False
            found = True
    if found:
        _write(member, entries)
    return found


def next_run_at(run_at: str, repeat: str | None) -> str | None:
    """The next fire time after `run_at` has just fired, given `repeat`. None means
    "no more firings" -- caller should deactivate (one-shot reminder, already done)."""
    if not repeat:
        return None
    dt = datetime.fromisoformat(run_at)
    if repeat == "daily":
        return (dt + timedelta(days=1)).isoformat(timespec="seconds")
    if repeat == "weekly":
        return (dt + timedelta(days=7)).isoformat(timespec="seconds")
    return None


def mark_fired(member: staff_api.StaffMember, schedule_id: str) -> dict[str, Any] | None:
    """Called by the scheduler right before spawning a subprocess for this entry --
    NOT after -- so the rescheduled/deactivated state is persisted immediately and a
    long-running fire can't leave the entry looking "still due" and get picked up
    twice on the next poll. Returns the updated entry, or None if not found/inactive."""
    entries = _read(member)
    updated: dict[str, Any] | None = None
    for e in entries:
        if e.get("id") == schedule_id and e.get("active"):
            e["last_fired_at"] = _now()
            new_run_at = next_run_at(e["run_at"], e.get("repeat"))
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
        try:
            run_at = datetime.fromisoformat(e["run_at"])
        except (KeyError, TypeError, ValueError):
            continue
        if run_at <= now:
            due.append(e)
    return due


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
