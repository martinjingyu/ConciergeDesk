"""Background polling loop that fires due staff schedules (conciergedesk/schedules.py).

Started once, as a daemon thread, from web/server.py's run() -- see
start_scheduler_thread(). Every poll interval it scans every staff member's
schedules.json for entries whose run_at has passed, marks each one fired (persisting
the rescheduled/deactivated state *before* spawning, so a slow-running fire can't get
picked up twice on the next poll), and spawns a subprocess for it via
subprocess_worker.spawn_payload() -- the same dispatch path tools/kanban.py's
_spawn_worker() uses for kanban tasks, just with payload["kind"] = "scheduled_task"
instead of "kanban_worker". Runs in the main server process, so firing must never call
persona_chat.send_message()/notify_staff() synchronously here -- that would serialize
every due schedule across every staff behind whichever fires first, and would block
this thread (and therefore every later poll) on a slow LLM call.
"""
from __future__ import annotations

import sys
import threading
import time
from datetime import datetime
from typing import Any

from . import schedules as schedules_api
from . import staff as staff_api
from .paths import SESSIONS_DIR

POLL_INTERVAL_SECONDS = 60
SCHEDULED_DIR = SESSIONS_DIR / "scheduled"


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _attached_check_results(staff_names: list[str]) -> str:
    """Resolves attach_check_results at fire time: reads each listed staff's TODAY
    entry (record_check_result's output) directly off disk and inlines it -- no tool
    call, no LLM round-trip, so a digest across N staff costs the same one API call as
    a digest with none attached."""
    sections = []
    for name in staff_names:
        try:
            member = staff_api.load_staff(name)
        except FileNotFoundError:
            sections.append(f"## {name}\n(staff no longer exists)")
            continue
        result = schedules_api.read_check_result(member)
        sections.append(f"## {name}\n{result if result else '(no check result recorded today)'}")
    return "\n\n".join(sections)


def _scheduled_prompt(entry: dict[str, Any]) -> str:
    content = (
        f"[scheduled task] {entry.get('title') or entry.get('prompt')}\n\n"
        f"You set this reminder/check-in for yourself earlier:\n{entry['prompt']}\n\n"
        "This is a fresh turn triggered by that schedule firing, not a message from the "
        "user. Review current state with your normal tools, then call respond_to_user "
        "with whatever is actually worth telling the user -- or a brief note that "
        "there's nothing new, if that's genuinely the case. Do not invent content just "
        "to fill this turn."
    )
    attach = entry.get("attach_check_results")
    if attach:
        content += (
            "\n\nAttached -- today's recorded check results from the staff you asked for "
            "(already fetched, no tool call needed):\n\n" + _attached_check_results(attach)
        )
    return content


def _cache_paths(staff_name: str, schedule_id: str):
    root = SCHEDULED_DIR / staff_name
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S%f")
    base = root / f"{schedule_id}_{stamp}"
    cache_path = base.with_suffix(".json")
    payload_path = base.with_name(base.name + ".payload.json")
    stdout_path = base.with_name(base.name + ".stdout.txt")
    stderr_path = base.with_name(base.name + ".stderr.txt")
    return cache_path, payload_path, stdout_path, stderr_path


def _fire_schedule(staff_name: str, entry: dict[str, Any]) -> None:
    from .subprocess_worker import spawn_payload

    cache_path, payload_path, stdout_path, stderr_path = _cache_paths(staff_name, entry["id"])
    prompt = _scheduled_prompt(entry)
    payload = {
        "kind": "scheduled_task",
        "status": "queued",
        "run_id": f"schedule_{entry['id']}",
        "cache_path": str(cache_path),
        "payload_path": str(payload_path),
        "stdout_path": str(stdout_path),
        "stderr_path": str(stderr_path),
        "started_at": _now(),
        "parent_session_id": None,
        "parent_task_id": None,
        "user_prompt": prompt,
        "staff_ref": staff_name,
        "schedule_id": entry["id"],
    }
    spawn_payload(
        payload,
        cache_path=cache_path,
        payload_path=payload_path,
        stdout_path=stdout_path,
        stderr_path=stderr_path,
    )


def _poll_once() -> None:
    for staff_name in staff_api.list_staff():
        # One staff's bad data (or any other unexpected error) must never stop the
        # rest of the roster from being checked this cycle -- previously an uncaught
        # error partway through due_schedules()/mark_fired() for one staff would abort
        # this whole for-loop, silently skipping every staff sorted after it.
        try:
            member = staff_api.load_staff(staff_name)
            due = schedules_api.due_schedules(member)
            for entry in due:
                # Persist the rescheduled/deactivated state before spawning -- see
                # schedules.mark_fired()'s docstring for why this ordering matters.
                updated = schedules_api.mark_fired(member, entry["id"])
                if updated is None:
                    continue
                try:
                    _fire_schedule(staff_name, updated)
                except Exception as exc:
                    # Isolated per-entry: a spawn failure for one schedule shouldn't
                    # stop this same staff's other due entries from firing too.
                    print(f"[scheduler] failed to fire schedule {entry['id']!r} for staff {staff_name!r}: {exc}", file=sys.stderr)
        except FileNotFoundError:
            continue
        except Exception as exc:
            print(f"[scheduler] failed processing schedules for staff {staff_name!r}: {exc}", file=sys.stderr)


def _loop() -> None:
    while True:
        try:
            _poll_once()
        except Exception as exc:
            print(f"[scheduler] poll failed: {exc}", file=sys.stderr)
        time.sleep(POLL_INTERVAL_SECONDS)


def start_scheduler_thread() -> None:
    threading.Thread(target=_loop, daemon=True, name="schedule-poller").start()
