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
    rrule = args.get("rrule") or None
    title = str(args.get("title") or "")
    attach_check_results = args.get("attach_check_results") or None
    if not prompt:
        return json_result(success=False, error="prompt is required")
    if not run_at:
        return json_result(success=False, error="run_at is required (ISO datetime, e.g. 2026-07-25T09:00:00)")
    if attach_check_results:
        from ..persona_chat import CHIEF_STAFF_NAME

        if member.name != CHIEF_STAFF_NAME:
            return json_result(
                success=False,
                error="attach_check_results is chief-only -- only chief can read other staff's check results",
            )
    try:
        entry = schedules_api.create_schedule(
            member, prompt=prompt, run_at=run_at, rrule=rrule, title=title,
            attach_check_results=attach_check_results,
        )
    except ValueError as exc:
        return json_result(success=False, error=str(exc))
    return json_result(success=True, schedule=entry)


def _record_check_result(args: dict, runtime: dict) -> str:
    member = _current_member(runtime)
    if member is None:
        return json_result(success=False, error="No staff identity in runtime for this run")
    content = str(args.get("content") or "").strip()
    if not content:
        return json_result(success=False, error="content is required")
    path = schedules_api.record_check_result(member, content)
    if path is None:
        return json_result(success=False, error="No workspace available to record into")
    return json_result(success=True, path=str(path))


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


def _schedule_update(args: dict, runtime: dict) -> str:
    member = _current_member(runtime)
    if member is None:
        return json_result(success=False, error="No staff identity in runtime for this run")
    schedule_id = str(args.get("schedule_id") or "").strip()
    if not schedule_id:
        return json_result(success=False, error="schedule_id is required")
    if "attach_check_results" in args and args["attach_check_results"] is not None:
        from ..persona_chat import CHIEF_STAFF_NAME

        if member.name != CHIEF_STAFF_NAME:
            return json_result(
                success=False,
                error="attach_check_results is chief-only -- only chief can read other staff's check results",
            )
    try:
        entry = schedules_api.update_schedule(
            member,
            schedule_id,
            prompt=args.get("prompt"),
            run_at=args.get("run_at"),
            rrule=args.get("rrule"),
            title=args.get("title"),
            attach_check_results=args.get("attach_check_results"),
            active=args.get("active"),
        )
    except ValueError as exc:
        return json_result(success=False, error=str(exc))
    if entry is None:
        return json_result(success=False, error=f"No schedule found with id {schedule_id!r}")
    return json_result(success=True, schedule=entry)


def _schedule_delete(args: dict, runtime: dict) -> str:
    member = _current_member(runtime)
    if member is None:
        return json_result(success=False, error="No staff identity in runtime for this run")
    schedule_id = str(args.get("schedule_id") or "").strip()
    if not schedule_id:
        return json_result(success=False, error="schedule_id is required")
    found = schedules_api.delete_schedule(member, schedule_id)
    if not found:
        return json_result(success=False, error=f"No schedule found with id {schedule_id!r}")
    return json_result(success=True, message=f"Schedule {schedule_id} deleted")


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
                "inventing something to report.\n\n"
                "If it was missed (app wasn't running at the scheduled time), it fires once when the "
                "app is next available, not once per missed occurrence -- you never get spammed with "
                "backlog."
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
                        "description": "ISO datetime of the first (or only) firing, e.g. '2026-07-25T09:00:00'. No timezone offset -- always your local time.",
                    },
                    "rrule": {
                        "type": "string",
                        "description": (
                            "Omit for a one-shot reminder. Otherwise a standard RRULE recurrence string "
                            "(the iCalendar/Google Calendar format), anchored at run_at. Only these "
                            "fields are supported: FREQ (DAILY/WEEKLY/MONTHLY/YEARLY), INTERVAL (every N "
                            "-- e.g. INTERVAL=2 with FREQ=WEEKLY is every 2 weeks), BYDAY (specific "
                            "weekdays, e.g. MO,FR), COUNT (stop after N occurrences), UNTIL (stop after "
                            "this date). Examples: 'FREQ=DAILY' (every day), 'FREQ=WEEKLY;BYDAY=MO,FR' "
                            "(every Monday and Friday), 'FREQ=WEEKLY;BYDAY=SA,SU' (weekends), "
                            "'FREQ=MONTHLY' (same day each month -- note: a month without that day, e.g. "
                            "the 31st, is skipped that month, not clamped to month-end), 'FREQ=YEARLY', "
                            "'FREQ=WEEKLY;INTERVAL=2' (every other week)."
                        ),
                    },
                    "title": {
                        "type": "string",
                        "description": "Short label for the Schedule Board UI. Defaults to a truncated prompt if omitted.",
                    },
                    "attach_check_results": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": (
                            "Chief-only. A list of staff names whose most recent record_check_result "
                            "content (from today, if any) gets automatically read and inlined into the "
                            "prompt the moment this schedule fires -- no tool calls needed on your part, "
                            "it's already in the message when your turn starts. Use this to build a "
                            "digest that pulls together several staff's own scheduled checks (each of "
                            "which calls record_check_result when IT fires) without you having to "
                            "individually peek at each one and burn a tool-call round trip per staff. "
                            "Set your own run_at a bit later than theirs so they've likely finished."
                        ),
                    },
                },
                "required": ["prompt", "run_at"],
            },
        },
        _schedule_create,
    )
    registry.register(
        "record_check_result",
        {
            "description": (
                "Record the outcome of a scheduled check-in you just did (from schedule_create firing) "
                "so it can be picked up later -- most commonly by chief's own digest schedule via "
                "attach_check_results, without chief needing to peek at your files directly. Writes to "
                "a fixed, date-stamped location (today's date, computed automatically -- you don't "
                "choose the path). Calling this again today overwrites today's entry, so call it once "
                "per check with your complete findings. Old entries are pruned automatically after "
                f"{schedules_api.CHECK_RESULT_RETENTION_DAYS} days -- no cleanup needed on your part."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "content": {
                        "type": "string",
                        "description": "What you found/did during this check, in your own words.",
                    },
                },
                "required": ["content"],
            },
        },
        _record_check_result,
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
            "description": (
                "Stop one of your own scheduled reminders/check-ins from firing again (see "
                "schedule_list for ids) -- deactivates it but keeps the record. Use schedule_delete "
                "instead if it shouldn't have existed at all (created by mistake, a duplicate)."
            ),
            "parameters": {
                "type": "object",
                "properties": {"schedule_id": {"type": "string"}},
                "required": ["schedule_id"],
            },
        },
        _schedule_cancel,
    )
    registry.register(
        "schedule_update",
        {
            "description": (
                "Change one of your own scheduled reminders/check-ins (see schedule_list for ids) -- "
                "reschedule it, edit what it should do, switch it between one-shot and recurring, or "
                "reactivate one you'd cancelled. Only pass the fields you want to change; anything "
                "omitted stays as it is."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "schedule_id": {"type": "string"},
                    "prompt": {"type": "string", "description": "New instruction for when this fires. Omit to leave unchanged."},
                    "run_at": {
                        "type": "string",
                        "description": "New ISO datetime for the next/only firing (naive local time, no timezone offset). Omit to leave unchanged.",
                    },
                    "rrule": {
                        "type": "string",
                        "description": (
                            "New RRULE recurrence string (same format as schedule_create), anchored at "
                            "the (possibly just-updated) run_at. Pass an empty string to make a "
                            "recurring schedule one-shot. Omit to leave the current recurrence unchanged."
                        ),
                    },
                    "title": {"type": "string", "description": "New short label for the Schedule Board UI. Omit to leave unchanged."},
                    "attach_check_results": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Chief-only -- same meaning as in schedule_create. Omit to leave unchanged.",
                    },
                    "active": {
                        "type": "boolean",
                        "description": (
                            "Set true to reactivate a schedule you (or schedule_cancel) had deactivated "
                            "-- this is the only way back for one that's stopped firing; omit if you're "
                            "not changing active status. Setting false has the same effect as "
                            "schedule_cancel, just via this tool instead."
                        ),
                    },
                },
                "required": ["schedule_id"],
            },
        },
        _schedule_update,
    )
    registry.register(
        "schedule_delete",
        {
            "description": (
                "Permanently remove one of your own scheduled reminders/check-ins (see schedule_list "
                "for ids) -- unlike schedule_cancel, this deletes the record entirely rather than just "
                "deactivating it. Use this for one created by mistake or a duplicate, not for a "
                "reminder that simply isn't needed anymore going forward (schedule_cancel is enough "
                "for that, and keeps the history)."
            ),
            "parameters": {
                "type": "object",
                "properties": {"schedule_id": {"type": "string"}},
                "required": ["schedule_id"],
            },
        },
        _schedule_delete,
    )
