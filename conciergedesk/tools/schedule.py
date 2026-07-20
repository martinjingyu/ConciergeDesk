"""Tool-facing layer over conciergedesk.schedules -- lets a staff member (including
chief) set a reminder/check-in for itself: "check this OA deadline again in 2 days",
"summarize what happened today every evening at 20:00". Scoped per-run via
runtime["staff_name"] (threaded through by persona_chat's extra_runtime, same
mechanism staff_skills_dir already uses) -- a staff member can only ever manage its
own schedules, never another's, mirroring tools/staff.py's private-skill isolation.

Not registered as chief-only or added to CHIEF_MANAGED_TOOLS (tools/staff.py) --
every staff member gets these by default, since "a domain staff notices a deadline and
sets its own reminder" is the whole point (na-job-search scheduling its own OA
follow-up, not something only chief should be able to do).
"""
from __future__ import annotations

from .. import schedules as schedules_api
from .. import staff as staff_api
from .registry import json_result, registry


def _current_member(runtime: dict) -> staff_api.StaffMember | None:
    name = runtime.get("staff_name")
    if not name:
        return None
    try:
        return staff_api.load_staff(str(name))
    except FileNotFoundError:
        return None


def _schedule_create(args: dict, runtime: dict) -> str:
    member = _current_member(runtime)
    if member is None:
        return json_result(success=False, error="No staff identity in runtime for this run")
    prompt = str(args.get("prompt") or "").strip()
    run_at = str(args.get("run_at") or "").strip()
    repeat = args.get("repeat") or None
    title = str(args.get("title") or "")
    if not prompt:
        return json_result(success=False, error="prompt is required")
    if not run_at:
        return json_result(success=False, error="run_at is required (ISO datetime, e.g. 2026-07-25T09:00:00)")
    try:
        entry = schedules_api.create_schedule(member, prompt=prompt, run_at=run_at, repeat=repeat, title=title)
    except ValueError as exc:
        return json_result(success=False, error=str(exc))
    return json_result(success=True, schedule=entry)


def _schedule_list(args: dict, runtime: dict) -> str:
    member = _current_member(runtime)
    if member is None:
        return json_result(success=False, error="No staff identity in runtime for this run")
    entries = schedules_api.list_schedules(member)
    return json_result(success=True, schedules=entries, count=len(entries))


def _schedule_cancel(args: dict, runtime: dict) -> str:
    member = _current_member(runtime)
    if member is None:
        return json_result(success=False, error="No staff identity in runtime for this run")
    schedule_id = str(args.get("schedule_id") or "").strip()
    if not schedule_id:
        return json_result(success=False, error="schedule_id is required")
    found = schedules_api.cancel_schedule(member, schedule_id)
    if not found:
        return json_result(success=False, error=f"No active schedule found with id {schedule_id!r}")
    return json_result(success=True, message=f"Schedule {schedule_id} cancelled")


def register_schedule_tools() -> None:
    registry.register(
        "schedule_create",
        {
            "description": (
                "Set a reminder/check-in for YOURSELF at a future time -- for a deadline you just "
                "learned about ('check again in 2 days'), or a recurring check-in ('summarize today's "
                "progress every evening'). When it fires, you get a fresh turn with this exact prompt "
                "as your instruction -- you'll have all your normal tools available then, so don't try "
                "to pre-compute the answer now; just describe what to check/do at that time. If nothing "
                "turns out to be worth telling the user when it fires, say so briefly rather than "
                "inventing something to report."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "What you should do/check when this fires -- written as an instruction to your future self.",
                    },
                    "run_at": {
                        "type": "string",
                        "description": "ISO datetime of the first (or only) firing, e.g. '2026-07-25T09:00:00'.",
                    },
                    "repeat": {
                        "type": "string",
                        "enum": ["daily", "weekly"],
                        "description": "Omit for a one-shot reminder. 'daily'/'weekly' repeats at the same time-of-day starting from run_at.",
                    },
                    "title": {
                        "type": "string",
                        "description": "Short label for the Schedule Board UI. Defaults to a truncated prompt if omitted.",
                    },
                },
                "required": ["prompt", "run_at"],
            },
        },
        _schedule_create,
    )
    registry.register(
        "schedule_list",
        {
            "description": "List your own scheduled reminders/check-ins (active and inactive).",
            "parameters": {"type": "object", "properties": {}},
        },
        _schedule_list,
    )
    registry.register(
        "schedule_cancel",
        {
            "description": "Cancel one of your own scheduled reminders/check-ins by id (see schedule_list).",
            "parameters": {
                "type": "object",
                "properties": {"schedule_id": {"type": "string"}},
                "required": ["schedule_id"],
            },
        },
        _schedule_cancel,
    )
