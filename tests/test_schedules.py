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
    assert entry["rrule"] is None
    assert schedules_api.list_schedules(member) == [entry]

    found = schedules_api.cancel_schedule(member, entry["id"])
    assert found is True
    assert schedules_api.list_schedules(member)[0]["active"] is False

    # Cancelling again (already inactive) should no-op, not raise or double-toggle.
    assert schedules_api.cancel_schedule(member, entry["id"]) is False


def test_update_schedule_changes_only_passed_fields(tmp_data_root):
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("updater", "Updates things")
    entry = schedules_api.create_schedule(
        member, prompt="check inbox", run_at="2026-08-01T09:00:00", title="Inbox check"
    )

    updated = schedules_api.update_schedule(member, entry["id"], run_at="2026-08-02T10:00:00")
    assert updated["run_at"] == "2026-08-02T10:00:00"
    assert updated["prompt"] == "check inbox"  # untouched
    assert updated["title"] == "Inbox check"  # untouched

    updated = schedules_api.update_schedule(member, entry["id"], prompt="check inbox and calendar")
    assert updated["prompt"] == "check inbox and calendar"
    assert updated["run_at"] == "2026-08-02T10:00:00"  # untouched from the previous update

    # Persisted, not just returned -- a fresh read reflects both updates.
    on_disk = schedules_api.list_schedules(member)[0]
    assert on_disk["run_at"] == "2026-08-02T10:00:00"
    assert on_disk["prompt"] == "check inbox and calendar"


def test_update_schedule_can_reactivate_and_clear_rrule(tmp_data_root):
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("updater2", "Updates things")
    entry = schedules_api.create_schedule(
        member, prompt="daily digest", run_at="2026-08-01T09:00:00", rrule="FREQ=DAILY"
    )
    schedules_api.cancel_schedule(member, entry["id"])
    assert schedules_api.list_schedules(member)[0]["active"] is False

    updated = schedules_api.update_schedule(member, entry["id"], active=True, rrule="")
    assert updated["active"] is True
    assert updated["rrule"] is None  # cleared -- now one-shot


def test_update_schedule_validates_new_run_at_and_rrule(tmp_data_root):
    import pytest
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("updater3", "Updates things")
    entry = schedules_api.create_schedule(member, prompt="x", run_at="2026-08-01T09:00:00")

    with pytest.raises(ValueError):
        schedules_api.update_schedule(member, entry["id"], run_at="not-a-datetime")
    with pytest.raises(ValueError):
        schedules_api.update_schedule(member, entry["id"], rrule="FREQ=DAILY;BYSETPOS=1")


def test_update_schedule_returns_none_for_unknown_id(tmp_data_root):
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("updater4", "Updates things")
    assert schedules_api.update_schedule(member, "sch_doesnotexist", prompt="x") is None


def test_delete_schedule_removes_entry_entirely(tmp_data_root):
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("deleter", "Deletes things")
    entry = schedules_api.create_schedule(member, prompt="x", run_at="2026-08-01T09:00:00")
    other = schedules_api.create_schedule(member, prompt="y", run_at="2026-08-02T09:00:00")

    assert schedules_api.delete_schedule(member, entry["id"]) is True
    remaining = schedules_api.list_schedules(member)
    assert [e["id"] for e in remaining] == [other["id"]]

    # Deleting again (already gone) should no-op, not raise.
    assert schedules_api.delete_schedule(member, entry["id"]) is False


def test_schedule_update_tool_scoped_to_calling_staff(tmp_data_root):
    from conciergedesk import schedules as schedules_api, staff as staff_api
    from conciergedesk.tools.schedule import _schedule_update
    import json as json_mod

    member = staff_api.create_staff("tool-updater", "x")
    entry = schedules_api.create_schedule(member, prompt="x", run_at="2026-08-01T09:00:00")

    result = json_mod.loads(
        _schedule_update({"schedule_id": entry["id"], "prompt": "y"}, {"staff_name": "tool-updater"})
    )
    assert result["success"] is True
    assert result["schedule"]["prompt"] == "y"


def test_schedule_update_tool_can_reactivate_via_active_param(tmp_data_root):
    """Regression test: update_schedule() (schedules.py) always supported `active`,
    but the schedule_update TOOL's own args-passthrough and JSON schema never
    exposed it -- an agent trying to reactivate a cancelled schedule this way would
    silently get nothing back for `active` and see it stay cancelled, despite the
    tool's own description claiming reactivation was possible."""
    from conciergedesk import schedules as schedules_api, staff as staff_api
    from conciergedesk.tools.schedule import _schedule_update, register_schedule_tools
    from conciergedesk.tools.registry import registry
    import json as json_mod

    member = staff_api.create_staff("tool-reactivator", "x")
    entry = schedules_api.create_schedule(member, prompt="x", run_at="2026-08-01T09:00:00")
    schedules_api.cancel_schedule(member, entry["id"])
    assert schedules_api.list_schedules(member)[0]["active"] is False

    result = json_mod.loads(
        _schedule_update({"schedule_id": entry["id"], "active": True}, {"staff_name": "tool-reactivator"})
    )
    assert result["success"] is True
    assert result["schedule"]["active"] is True
    assert schedules_api.list_schedules(member)[0]["active"] is True

    # The tool's registered JSON schema must actually expose `active` too -- passing
    # the args check alone doesn't catch a schema that silently omits a real param.
    register_schedule_tools()
    schema = registry.definitions()
    update_def = next(d for d in schema if d["function"]["name"] == "schedule_update")
    assert "active" in update_def["function"]["parameters"]["properties"]


def test_prune_dead_schedules_only_removes_old_inactive_entries(tmp_data_root):
    import json as json_mod
    from datetime import datetime, timedelta
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("pruner", "x")
    active_entry = schedules_api.create_schedule(member, prompt="a", run_at="2026-08-01T09:00:00")
    old_dead = schedules_api.create_schedule(member, prompt="b", run_at="2026-08-01T09:00:00")
    schedules_api.cancel_schedule(member, old_dead["id"])
    recent_dead = schedules_api.create_schedule(member, prompt="c", run_at="2026-08-01T09:00:00")
    schedules_api.cancel_schedule(member, recent_dead["id"])

    # Backdate old_dead's created_at (its only anchor -- it never fired) past the
    # retention window; leave recent_dead's alone (cancelled "just now").
    entries = json_mod.loads(member.schedules_path.read_text(encoding="utf-8"))
    for e in entries:
        if e["id"] == old_dead["id"]:
            e["created_at"] = (datetime.now() - timedelta(days=30)).isoformat(timespec="seconds")
    member.schedules_path.write_text(json_mod.dumps(entries), encoding="utf-8")

    removed = schedules_api.prune_dead_schedules(member, older_than=timedelta(days=14))

    assert removed == 1
    remaining_ids = {e["id"] for e in schedules_api.list_schedules(member)}
    assert remaining_ids == {active_entry["id"], recent_dead["id"]}


def test_schedule_delete_tool_scoped_to_calling_staff(tmp_data_root):
    from conciergedesk import schedules as schedules_api, staff as staff_api
    from conciergedesk.tools.schedule import _schedule_delete
    import json as json_mod

    member = staff_api.create_staff("tool-deleter", "x")
    entry = schedules_api.create_schedule(member, prompt="x", run_at="2026-08-01T09:00:00")

    result = json_mod.loads(
        _schedule_delete({"schedule_id": entry["id"]}, {"staff_name": "tool-deleter"})
    )
    assert result["success"] is True
    assert schedules_api.list_schedules(member) == []


def test_create_schedule_rejects_bad_run_at(tmp_data_root):
    import pytest
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("planner2", "Plans things")
    with pytest.raises(ValueError):
        schedules_api.create_schedule(member, prompt="x", run_at="not-a-date")


def test_create_schedule_rejects_unsupported_rrule_fields(tmp_data_root):
    import pytest
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("planner2c", "Plans things")
    # BYSETPOS etc. are deliberately not in the supported subset -- narrower surface
    # area than full RRULE, see schedules.py's _ALLOWED_RRULE_KEYS.
    with pytest.raises(ValueError):
        schedules_api.create_schedule(member, prompt="x", run_at="2026-08-01T09:00:00", rrule="FREQ=MONTHLY;BYSETPOS=-1;BYDAY=FR")


def test_create_schedule_rejects_malformed_rrule(tmp_data_root):
    import pytest
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("planner2d", "Plans things")
    with pytest.raises(ValueError):
        schedules_api.create_schedule(member, prompt="x", run_at="2026-08-01T09:00:00", rrule="not a valid rrule")


def test_create_schedule_rejects_rrule_with_no_future_occurrences(tmp_data_root):
    import pytest
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("planner2e", "Plans things")
    # UNTIL before run_at itself -- the rule can never actually fire.
    with pytest.raises(ValueError):
        schedules_api.create_schedule(
            member, prompt="x", run_at="2026-08-01T09:00:00", rrule="FREQ=DAILY;UNTIL=20260101T000000"
        )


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
    assert schedules_api.next_run_at("2026-08-01T09:00:00", "FREQ=DAILY", now=just_fired) == "2026-08-02T09:00:00"
    assert schedules_api.next_run_at("2026-08-01T09:00:00", "FREQ=WEEKLY", now=just_fired) == "2026-08-08T09:00:00"


def test_next_run_at_skips_multiple_missed_occurrences(tmp_data_root):
    """Alarm-clock semantics, not a catch-up queue: missing 5 days of a daily reminder
    (app was closed/asleep) should jump straight to the next still-future occurrence
    in one step, not fire once per missed day on successive polls."""
    from datetime import datetime
    from conciergedesk import schedules as schedules_api

    result = schedules_api.next_run_at("2026-08-01T09:00:00", "FREQ=DAILY", now=datetime(2026, 8, 6, 12, 0, 0))
    assert result == "2026-08-07T09:00:00"


def test_next_run_at_supports_byday_interval_and_monthly(tmp_data_root):
    from datetime import datetime
    from conciergedesk import schedules as schedules_api

    # Aug 1 2026 is a Saturday; BYDAY=MO,FR from that anchor -> next is Mon Aug 3.
    assert schedules_api.next_run_at(
        "2026-08-01T09:00:00", "FREQ=WEEKLY;BYDAY=MO,FR", now=datetime(2026, 8, 1, 10, 0, 0)
    ) == "2026-08-03T09:00:00"

    # Every 2 weeks from Aug 1 -> next is Aug 15, not Aug 8.
    assert schedules_api.next_run_at(
        "2026-08-01T09:00:00", "FREQ=WEEKLY;INTERVAL=2", now=datetime(2026, 8, 1, 10, 0, 0)
    ) == "2026-08-15T09:00:00"

    # Monthly, same day-of-month.
    assert schedules_api.next_run_at(
        "2026-08-01T09:00:00", "FREQ=MONTHLY", now=datetime(2026, 8, 1, 10, 0, 0)
    ) == "2026-09-01T09:00:00"


def test_next_run_at_returns_none_when_rrule_exhausted(tmp_data_root):
    from datetime import datetime
    from conciergedesk import schedules as schedules_api

    # COUNT=2: run_at itself is occurrence 1, one more after that, then nothing.
    result = schedules_api.next_run_at(
        "2026-08-01T09:00:00", "FREQ=DAILY;COUNT=2", now=datetime(2026, 8, 5, 0, 0, 0)
    )
    assert result is None


def test_mark_fired_deactivates_one_shot_and_reschedules_recurring(tmp_data_root):
    from datetime import datetime
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("planner3", "Plans things")
    one_shot = schedules_api.create_schedule(member, prompt="x", run_at="2026-08-01T09:00:00")
    recurring = schedules_api.create_schedule(member, prompt="y", run_at="2026-08-01T09:00:00", rrule="FREQ=DAILY")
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


def test_record_and_read_check_result(tmp_data_root):
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("checker", "Records checks")
    assert schedules_api.read_check_result(member) is None

    path = schedules_api.record_check_result(member, "Found 3 new job postings.")
    assert path is not None
    assert path.name.endswith(".md")
    assert schedules_api.read_check_result(member) == "Found 3 new job postings."

    # Calling again the same day overwrites, doesn't append/duplicate.
    schedules_api.record_check_result(member, "Updated: found 5 new postings.")
    assert schedules_api.read_check_result(member) == "Updated: found 5 new postings."


def test_record_check_result_prunes_old_entries(tmp_data_root):
    from datetime import datetime, timedelta
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("checker2", "Records checks")
    old_date = datetime.now() - timedelta(days=schedules_api.CHECK_RESULT_RETENTION_DAYS + 5)
    recent_date = datetime.now() - timedelta(days=1)

    schedules_api.record_check_result(member, "old finding", now=old_date)
    schedules_api.record_check_result(member, "recent finding", now=recent_date)

    directory = member.workspace_path / schedules_api.CHECK_RESULTS_DIRNAME
    remaining = {f.stem for f in directory.glob("*.md")}
    assert old_date.strftime("%Y-%m-%d") not in remaining
    assert recent_date.strftime("%Y-%m-%d") in remaining


def test_create_schedule_rejects_unknown_attach_check_results_staff(tmp_data_root):
    import pytest
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("chief-like", "Acts like chief")
    with pytest.raises(ValueError):
        schedules_api.create_schedule(
            member, prompt="digest", run_at="2026-08-01T09:00:00", attach_check_results=["nonexistent-staff"]
        )


def test_schedule_create_tool_attach_check_results_is_chief_only(tmp_data_root):
    import json
    from conciergedesk import staff as staff_api
    from conciergedesk.tools import schedule as schedule_tool

    staff_api.create_staff("not-chief", "A regular staff")
    staff_api.create_staff("target-staff", "Gets read")
    result = schedule_tool._schedule_create(
        {"prompt": "digest", "run_at": "2026-08-01T09:00:00", "attach_check_results": ["target-staff"]},
        {"staff_name": "not-chief"},
    )
    assert json.loads(result)["success"] is False


def test_schedule_create_tool_attach_check_results_allowed_for_chief(tmp_data_root):
    import json
    from conciergedesk import persona_chat, staff as staff_api
    from conciergedesk.tools import schedule as schedule_tool

    staff_api.create_staff(persona_chat.CHIEF_STAFF_NAME, "The chief")
    staff_api.create_staff("target-staff2", "Gets read")
    result = schedule_tool._schedule_create(
        {"prompt": "digest", "run_at": "2026-08-01T09:00:00", "attach_check_results": ["target-staff2"]},
        {"staff_name": persona_chat.CHIEF_STAFF_NAME},
    )
    assert json.loads(result)["success"] is True


def test_scheduler_inlines_attach_check_results_into_fired_prompt(tmp_data_root):
    from conciergedesk import schedules as schedules_api, staff as staff_api, scheduler

    reporter = staff_api.create_staff("reporter", "Reports findings")
    schedules_api.record_check_result(reporter, "Found something worth mentioning.")
    silent = staff_api.create_staff("silent-staff", "Never checked in")

    entry = {
        "id": "sch_test",
        "prompt": "daily digest",
        "title": "Daily digest",
        "attach_check_results": ["reporter", "silent-staff"],
    }
    prompt = scheduler._scheduled_prompt(entry)

    assert "Found something worth mentioning." in prompt
    assert "reporter" in prompt
    assert "(no check result recorded today)" in prompt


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
