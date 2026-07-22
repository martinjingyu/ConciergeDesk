"""schedules.py: per-staff schedule CRUD + next-fire-time computation, plus
tools/schedule.py's tool layer and the notify_staff()-driven firing path used by
scheduler.py."""
from __future__ import annotations


def test_concurrent_create_schedule_does_not_lose_entries(tmp_data_root):
    """Regression: schedules.json's read-modify-write had no locking -- two concurrent
    writers (e.g. the scheduler's mark_fired and a live schedule_create) could clobber
    each other, silently dropping one write. 20 threads all appending one entry each
    should end with all 20 present, not fewer."""
    import threading
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("concurrent-planner", "Plans things")

    def create_one(i: int) -> None:
        schedules_api.create_schedule(member, prompt=f"task {i}", run_at="2026-08-01T09:00:00")

    threads = [threading.Thread(target=create_one, args=(i,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    entries = schedules_api.list_schedules(member)
    assert len(entries) == 20
    assert len({e["id"] for e in entries}) == 20


def test_create_list_cancel_roundtrip(tmp_data_root):
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("planner", "Plans things")
    entry = schedules_api.create_schedule(member, prompt="check inbox", run_at="2026-08-01T09:00:00")

    assert entry["active"] is True
    assert entry["repeat"] is None
    assert schedules_api.list_schedules(member) == [entry]

    found = schedules_api.cancel_schedule(member, entry["id"])
    assert found is True
    assert schedules_api.list_schedules(member)[0]["active"] is False

    # Cancelling again (already inactive) should no-op, not raise or double-toggle.
    assert schedules_api.cancel_schedule(member, entry["id"]) is False


def test_create_schedule_rejects_bad_run_at_and_repeat(tmp_data_root):
    import pytest
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("planner2", "Plans things")
    with pytest.raises(ValueError):
        schedules_api.create_schedule(member, prompt="x", run_at="not-a-date")
    with pytest.raises(ValueError):
        schedules_api.create_schedule(member, prompt="x", run_at="2026-08-01T09:00:00", repeat="monthly")


def test_create_schedule_rejects_timezone_aware_run_at(tmp_data_root):
    import pytest
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("planner2b", "Plans things")
    # due_schedules() compares against a naive datetime.now() -- an aware run_at would
    # crash that comparison later instead of failing loudly here at creation time.
    with pytest.raises(ValueError):
        schedules_api.create_schedule(member, prompt="x", run_at="2026-08-01T09:00:00+08:00")
    with pytest.raises(ValueError):
        schedules_api.create_schedule(member, prompt="x", run_at="2026-08-01T09:00:00Z")


def test_next_run_at_one_shot_daily_weekly(tmp_data_root):
    from datetime import datetime
    from conciergedesk import schedules as schedules_api

    just_fired = datetime(2026, 8, 1, 9, 0, 5)  # a few seconds after run_at -- "just fired"
    assert schedules_api.next_run_at("2026-08-01T09:00:00", None, now=just_fired) is None
    assert schedules_api.next_run_at("2026-08-01T09:00:00", "daily", now=just_fired) == "2026-08-02T09:00:00"
    assert schedules_api.next_run_at("2026-08-01T09:00:00", "weekly", now=just_fired) == "2026-08-08T09:00:00"


def test_next_run_at_skips_multiple_missed_occurrences(tmp_data_root):
    """Alarm-clock semantics, not a catch-up queue: missing 5 days of a daily reminder
    (app was closed/asleep) should jump straight to the next still-future occurrence
    in one step, not fire once per missed day on successive polls."""
    from datetime import datetime
    from conciergedesk import schedules as schedules_api

    result = schedules_api.next_run_at("2026-08-01T09:00:00", "daily", now=datetime(2026, 8, 6, 12, 0, 0))
    assert result == "2026-08-07T09:00:00"


def test_mark_fired_deactivates_one_shot_and_reschedules_recurring(tmp_data_root):
    from datetime import datetime
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("planner3", "Plans things")
    one_shot = schedules_api.create_schedule(member, prompt="x", run_at="2026-08-01T09:00:00")
    recurring = schedules_api.create_schedule(member, prompt="y", run_at="2026-08-01T09:00:00", repeat="daily")
    just_fired = datetime(2026, 8, 1, 9, 0, 5)

    updated_one_shot = schedules_api.mark_fired(member, one_shot["id"], now=just_fired)
    assert updated_one_shot["active"] is False
    assert updated_one_shot["last_fired_at"] is not None

    updated_recurring = schedules_api.mark_fired(member, recurring["id"], now=just_fired)
    assert updated_recurring["active"] is True
    assert updated_recurring["run_at"] == "2026-08-02T09:00:00"

    # Firing an already-inactive entry is a no-op, not an error.
    assert schedules_api.mark_fired(member, one_shot["id"], now=just_fired) is None


def test_due_schedules_only_returns_past_active_entries(tmp_data_root):
    from datetime import datetime
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("planner4", "Plans things")
    past = schedules_api.create_schedule(member, prompt="past", run_at="2020-01-01T00:00:00")
    future = schedules_api.create_schedule(member, prompt="future", run_at="2099-01-01T00:00:00")
    schedules_api.create_schedule(member, prompt="cancelled", run_at="2020-01-01T00:00:00")
    schedules_api.cancel_schedule(member, schedules_api.list_schedules(member)[2]["id"])

    due = schedules_api.due_schedules(member, now=datetime(2026, 1, 1))
    due_ids = {e["id"] for e in due}
    assert due_ids == {past["id"]}
    assert future["id"] not in due_ids


def test_all_schedules_across_staff_tags_owner(tmp_data_root):
    from conciergedesk import schedules as schedules_api, staff as staff_api

    a = staff_api.create_staff("staff_a", "A")
    b = staff_api.create_staff("staff_b", "B")
    schedules_api.create_schedule(a, prompt="a-task", run_at="2026-08-01T09:00:00")
    schedules_api.create_schedule(b, prompt="b-task", run_at="2026-08-01T09:00:00")

    all_entries = schedules_api.all_schedules_across_staff()
    tagged = {(e["staff"], e["prompt"]) for e in all_entries}
    assert ("staff_a", "a-task") in tagged
    assert ("staff_b", "b-task") in tagged


def test_schedule_create_tool_scoped_to_calling_staff(tmp_data_root):
    from conciergedesk import schedules as schedules_api, staff as staff_api
    from conciergedesk.tools import schedule as schedule_tool

    staff_api.create_staff("toolstaff", "Uses tools")
    runtime = {"staff_name": "toolstaff"}

    result = schedule_tool._schedule_create(
        {"prompt": "remind me", "run_at": "2026-08-01T09:00:00"}, runtime
    )
    import json
    parsed = json.loads(result)
    assert parsed["success"] is True

    member = staff_api.load_staff("toolstaff")
    assert len(schedules_api.list_schedules(member)) == 1


def test_schedule_create_tool_requires_staff_identity(tmp_data_root):
    import json
    from conciergedesk.tools import schedule as schedule_tool

    result = schedule_tool._schedule_create({"prompt": "x", "run_at": "2026-08-01T09:00:00"}, {})
    assert json.loads(result)["success"] is False


def test_notify_staff_writes_marker_and_prefixed_turn(tmp_data_root, fake_llm):
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("notified", "Gets pinged")
    fake_llm.push_tool_call("respond_to_user", {"message": "nothing new"})

    assert persona_chat.last_proactive_at("notified") is None

    final = persona_chat.notify_staff("notified", "[scheduled task] check in\n\nDo the thing.")

    assert final == "nothing new"
    assert persona_chat.last_proactive_at("notified") is not None

    history = persona_chat.load_working_history("notified")
    assert history[0]["content"].startswith("[scheduled task]")
