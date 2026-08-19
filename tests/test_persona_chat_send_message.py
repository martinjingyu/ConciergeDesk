"""persona_chat.send_message(): the actual agent-loop mechanics (tool dispatch, live
progress, compaction) driven through a scripted fake LLM instead of a real API call.
"""
from __future__ import annotations

import json

import pytest


def test_send_message_happy_path_calls_respond_to_user(tmp_data_root, fake_llm):
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("greeter", "Says hello back")
    fake_llm.push_tool_call("respond_to_user", {"message": "hello back"})

    final = persona_chat.send_message("greeter", "hi")

    assert final == "hello back"
    history = persona_chat.load_working_history("greeter")
    # Stamped with the current time (see _stamp_with_current_time) so a staff computing
    # a relative schedule_create run_at ("in 2 hours") has an actual "now" to work from.
    assert history[0]["role"] == "user"
    assert history[0]["content"].startswith("[Current time: ")
    assert history[0]["content"].endswith("]\nhi")


def test_stamp_with_current_time_skips_synthetic_markers():
    from conciergedesk.persona_chat import _stamp_with_current_time

    notification = "[kanban notification] Board 'x' pipeline_complete\n..."
    assert _stamp_with_current_time(notification) == notification

    plain = "remind me about this"
    stamped = _stamp_with_current_time(plain)
    assert stamped.startswith("[Current time: ")
    assert stamped.endswith(f"]\n{plain}")


def test_send_message_writes_and_cleans_up_live_cache(tmp_data_root, fake_llm):
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("greeter2", "Says hello back")
    fake_llm.push_tool_call("respond_to_user", {"message": "done"})

    live_path = persona_chat.live_chat_path("test-live-id")
    assert not live_path.exists()

    persona_chat.send_message("greeter2", "hi", live_id="test-live-id")

    # Cleaned up in send_message()'s finally block once the turn ends.
    assert not live_path.exists()


def test_running_turn_ignores_stale_orphaned_live_cache(tmp_data_root, monkeypatch):
    """A process killed mid-turn (not a normal error -- the whole process dying)
    never reaches send_message()'s finally block, so its live_chat file is orphaned
    on disk forever, permanently claiming "running": true. running_turn() must not
    resurface that as if it were today's live progress."""
    import json as json_mod
    import time as time_mod

    from conciergedesk import persona_chat

    stale_path = persona_chat.live_chat_path("orphaned-from-a-crash")
    stale_path.parent.mkdir(parents=True, exist_ok=True)
    stale_path.write_text(
        json_mod.dumps({"staff": "chief", "status": "running", "messages": [{"role": "user", "content": "old"}]}),
        encoding="utf-8",
    )
    old_time = time_mod.time() - persona_chat.LOCK_TIMEOUT_SECONDS - 60
    import os
    os.utime(stale_path, (old_time, old_time))

    assert persona_chat.running_turn("chief") is None

    # A fresh one (well within the timeout) is still found normally.
    fresh_path = persona_chat.live_chat_path("genuinely-in-progress")
    fresh_path.write_text(
        json_mod.dumps({"staff": "chief", "status": "running", "messages": [{"role": "user", "content": "new"}]}),
        encoding="utf-8",
    )
    found = persona_chat.running_turn("chief")
    assert found is not None
    assert found["messages"][0]["content"] == "new"


def test_send_message_live_cache_cleaned_up_even_on_error(tmp_data_root, fake_llm):
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("greeter3", "Errors out")
    # No scripted response queued -> fake_llm.chat() raises -> the turn errors.
    live_path = persona_chat.live_chat_path("test-live-id-2")

    try:
        persona_chat.send_message("greeter3", "hi", live_id="test-live-id-2")
    except Exception:
        pass

    assert not live_path.exists()


def test_send_message_preserves_partial_progress_on_failure(tmp_data_root, fake_llm):
    """A turn that fails partway through used to lose everything -- the user's
    message AND whatever tool calls already completed -- silently reverting to
    whatever was persisted before the turn started. It should instead keep the
    user's message and the real completed steps, plus a note explaining the failure,
    and still raise (callers/UI still need to know the turn didn't finish cleanly)."""
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("flaky", "Writes a file, then the LLM call after it fails")
    # First LLM call: the model writes a file (a real, observable side effect).
    fake_llm.push_tool_call("write_file", {"path": "progress.md", "content": "got this far"})
    # Second LLM call (what to do after seeing the tool result): nothing scripted ->
    # fake_llm.chat() raises AssertionError, simulating a real mid-turn failure.

    with pytest.raises(Exception):
        persona_chat.send_message("flaky", "do the thing")

    member = staff_api.load_staff("flaky")
    assert (member.workspace_path / "progress.md").read_text(encoding="utf-8") == "got this far"

    history = persona_chat.load_working_history("flaky")
    assert history[0]["role"] == "user"
    assert history[0]["content"].endswith("]\ndo the thing")
    tool_calls = [m for m in history if m.get("role") == "assistant" and m.get("tool_calls")]
    assert any(tc["function"]["name"] == "write_file" for m in tool_calls for tc in m["tool_calls"])
    assert any(m.get("role") == "tool" for m in history)
    # The failure is visible in the persisted history, not just raised and forgotten.
    assert "didn't finish" in history[-1]["content"]


def test_request_cancel_stops_turn_at_next_checkpoint(tmp_data_root, fake_llm, monkeypatch):
    """End-to-end: persona_chat.request_cancel() sets a flag GeneralAgent's own
    (pre-existing) cancel_check picks up as soon as a response arrives -- BEFORE
    dispatching that response's own tool calls, even if the model already decided to
    make one. The second scripted response (a whole extra LLM round-trip) is never
    reached either way, confirming the turn genuinely stopped rather than merely
    finishing what was already in flight."""
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("cancelable", "Can be cancelled mid-turn")
    fake_llm.push_tool_call("write_file", {"path": "progress.md", "content": "step 1"})
    fake_llm.push_tool_call("respond_to_user", {"message": "should never be reached"})

    original_chat = fake_llm.chat
    calls = {"n": 0}

    def chat_then_cancel(messages, tools):
        calls["n"] += 1
        result = original_chat(messages, tools)
        if calls["n"] == 1:
            persona_chat.request_cancel("cancelable")
        return result

    monkeypatch.setattr(fake_llm, "chat", chat_then_cancel)

    final = persona_chat.send_message("cancelable", "do a multi-step thing")

    assert "Interrupted by user" in final
    assert calls["n"] == 1  # the second scripted response was never consumed
    member = staff_api.load_staff("cancelable")
    assert not (member.workspace_path / "progress.md").exists()


def test_request_cancel_from_a_previous_turn_does_not_affect_the_next_one(tmp_data_root, fake_llm):
    """A cancel flag left over from a turn that already ended must not immediately
    cancel the very next, brand-new turn -- send_message() clears it at the start."""
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("stale-cancel", "Had an old cancel flag lying around")
    persona_chat.request_cancel("stale-cancel")
    fake_llm.push_tool_call("respond_to_user", {"message": "went through fine"})

    final = persona_chat.send_message("stale-cancel", "hello")

    assert final == "went through fine"


def test_pending_injection_round_trips_through_append_read_pop(tmp_data_root):
    from conciergedesk import persona_chat

    assert persona_chat._read_pending_injections("nobody-yet") == []

    persona_chat._append_pending_injection("queue-target", "user", "first")
    persona_chat._append_pending_injection("queue-target", "trigger", "second")

    entries = persona_chat._read_pending_injections("queue-target")
    assert [e["content"] for e in entries] == ["first", "second"]
    assert [e["source"] for e in entries] == ["user", "trigger"]
    assert all("added_at" in e for e in entries)

    popped = persona_chat._pop_pending_injections("queue-target")
    assert popped == entries
    # Consumed -- doesn't resurface on a later read.
    assert persona_chat._read_pending_injections("queue-target") == []


def test_pending_injection_appears_after_next_tool_result(tmp_data_root, fake_llm, monkeypatch):
    """The actual point of the feature: something queued mid-turn shows up as a new
    user-role message right after the next tool result, before the following LLM
    call -- not held until the turn ends and not silently dropped.

    send_message() itself pops this same queue once, right at the start (folding in
    any leftover from a race -- see test_send_message_folds_in_leftover_pending_
    injections_at_start), so pre-seeding the queue before calling send_message would
    just be swallowed by that leading pop instead of exercising the mid-loop path
    this test is actually after. Delaying the append to right after that leading pop
    (via the first _pop_pending_injections call) simulates it genuinely arriving
    while the turn is already running, which is the real scenario."""
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("worker3", "Does multi-step work")

    original_pop = persona_chat._pop_pending_injections
    calls = {"n": 0}

    def pop_with_delayed_arrival(staff_name):
        calls["n"] += 1
        if calls["n"] == 1:
            # This is send_message()'s own leading pop -- nothing has arrived yet.
            # Queue the "mid-turn" message right after, so it's genuinely present
            # (on disk, via the real append) by the time the loop's own pending_check
            # (the next call) goes looking for it.
            persona_chat._append_pending_injection(staff_name, "user", "actually, focus on X instead")
            return []
        return original_pop(staff_name)

    monkeypatch.setattr(persona_chat, "_pop_pending_injections", pop_with_delayed_arrival)

    fake_llm.push_tool_call("write_file", {"path": "notes.md", "content": "step 1"})
    fake_llm.push_tool_call("respond_to_user", {"message": "done"})

    final = persona_chat.send_message("worker3", "do the thing")

    assert final == "done"
    assert len(fake_llm.chat_calls) == 2
    second_call_messages = fake_llm.chat_calls[1]["messages"]
    injected = [
        m for m in second_call_messages
        if m.get("role") == "user" and "Received while you were working" in str(m.get("content"))
    ]
    assert len(injected) == 1
    assert "actually, focus on X instead" in injected[0]["content"]
    assert "a message from the user" in injected[0]["content"]

    # Popped -- doesn't resurface on a later turn/compaction.
    assert persona_chat._read_pending_injections("worker3") == []


def test_pending_injection_labels_non_user_source_distinctly(tmp_data_root, fake_llm):
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("worker4", "Does multi-step work")
    persona_chat._append_pending_injection("worker4", "kanban", "board X also finished")

    fake_llm.push_tool_call("write_file", {"path": "notes.md", "content": "step 1"})
    fake_llm.push_tool_call("respond_to_user", {"message": "done"})

    persona_chat.send_message("worker4", "do the thing")

    second_call_messages = fake_llm.chat_calls[1]["messages"]
    injected = [m for m in second_call_messages if "board X also finished" in str(m.get("content"))]
    assert len(injected) == 1
    assert "another task dispatched to you (kanban)" in injected[0]["content"]


def test_send_or_inject_queues_when_staff_already_running(tmp_data_root):
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("busy-staff", "x")
    # Simulate a turn already in progress: is_running() just checks the lock file's
    # mtime, so writing it directly (fresh) is enough without actually running a
    # concurrent turn in this test.
    lock_path = persona_chat._lock_path("busy-staff")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text("", encoding="utf-8")
    try:
        result = persona_chat.send_or_inject("busy-staff", "please check X too")
    finally:
        lock_path.unlink(missing_ok=True)

    assert result == {"injected": True, "final": None}
    queued = persona_chat._read_pending_injections("busy-staff")
    assert len(queued) == 1
    assert "please check X too" in queued[0]["content"]
    assert queued[0]["source"] == "user"


def test_send_or_inject_runs_normally_when_nothing_running(tmp_data_root, fake_llm):
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("idle-staff", "x")
    fake_llm.push_tool_call("respond_to_user", {"message": "hi"})

    result = persona_chat.send_or_inject("idle-staff", "hello")

    assert result == {"injected": False, "final": "hi"}


def test_send_message_folds_in_leftover_pending_injections_at_start(tmp_data_root, fake_llm):
    """Covers the narrow race send_or_inject documents: something got queued but the
    turn it was meant for already finished by the time anyone pops it -- the very
    next turn must fold it in as leading context instead of losing it."""
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("worker5", "x")
    persona_chat._append_pending_injection("worker5", "user", "leftover from a race")

    fake_llm.push_tool_call("respond_to_user", {"message": "ok"})

    persona_chat.send_message("worker5", "hi")

    first_call_messages = fake_llm.chat_calls[0]["messages"]
    leftover = [m for m in first_call_messages if "leftover from a race" in str(m.get("content"))]
    assert len(leftover) == 1
    assert "Received just before this turn started" in leftover[0]["content"]
    assert persona_chat._read_pending_injections("worker5") == []


def test_send_message_multi_tool_call_turn(tmp_data_root, fake_llm):
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("worker", "Writes then confirms")
    fake_llm.push_tool_call("write_file", {"path": "notes.md", "content": "hello"})
    fake_llm.push_tool_call("respond_to_user", {"message": "wrote the file"})

    final = persona_chat.send_message("worker", "write a note")

    assert final == "wrote the file"
    member = staff_api.load_staff("worker")
    assert (member.workspace_path / "notes.md").read_text(encoding="utf-8") == "hello"


def test_compact_threshold_is_model_aware(tmp_data_root):
    from conciergedesk import persona_chat, staff as staff_api

    default_model_staff = staff_api.create_staff("default-model-staff", "No model override")
    pro_staff = staff_api.create_staff("pro-staff", "Uses deepseek-v4-pro", model="deepseek-v4-pro")
    unknown_model_staff = staff_api.create_staff("unknown-model-staff", "Uses something unlisted", model="some-other-model")

    assert persona_chat._compact_threshold_for(default_model_staff) == persona_chat.COMPACT_THRESHOLD_TOKENS
    assert persona_chat._compact_threshold_for(pro_staff) == persona_chat._COMPACT_THRESHOLD_OVERRIDES["deepseek-v4-pro"]
    assert persona_chat._compact_threshold_for(pro_staff) > persona_chat._compact_threshold_for(default_model_staff)
    assert persona_chat._compact_threshold_for(unknown_model_staff) == persona_chat.COMPACT_THRESHOLD_TOKENS


def test_compact_threshold_is_case_insensitive(tmp_data_root):
    from conciergedesk import persona_chat, staff as staff_api

    member = staff_api.create_staff("pro-staff-caps", "Uses DeepSeek-V4-Pro", model="DeepSeek-V4-Pro")
    assert persona_chat._compact_threshold_for(member) == persona_chat._COMPACT_THRESHOLD_OVERRIDES["deepseek-v4-pro"]


def test_compaction_fires_past_threshold_and_applies_memory_ops(tmp_data_root, fake_llm, monkeypatch):
    from conciergedesk import persona_chat, staff as staff_api

    monkeypatch.setattr(persona_chat, "COMPACT_THRESHOLD_TOKENS", 50)
    monkeypatch.setattr(persona_chat, "PROTECT_LAST", 2)
    member = staff_api.create_staff("veteran", "Has a long history")

    # Build a working history long enough to cross the tiny test threshold.
    long_history = []
    for i in range(20):
        long_history.append({"role": "user", "content": f"message number {i} with some padding text to add tokens"})
        long_history.append({"role": "assistant", "content": f"reply number {i} with some padding text to add tokens"})
    persona_chat.save_working_history("veteran", long_history)

    # Compact and memory-update run concurrently -- keyed responses so each thread gets
    # the right one regardless of which LLM call actually goes first.
    fake_llm.push_keyed_text(
        'mode="compact"',
        json.dumps({"checkpoint": "## Goal\nTesting compaction.\n## Next Steps\nNone."}),
    )
    fake_llm.push_keyed_text(
        'mode="memory_update"',
        json.dumps({"memory_ops": [{"action": "add", "content": "learned something durable"}], "description_update": None}),
    )
    fake_llm.push_tool_call("respond_to_user", {"message": "ok"})

    persona_chat.send_message("veteran", "one more thing")

    assert "learned something durable" in staff_api.staff_memory_entries(staff_api.load_staff("veteran", refresh=True))
    history = persona_chat.load_working_history("veteran")
    assert any(
        isinstance(m.get("content"), str) and "CONTEXT COMPACTION" in m["content"]
        for m in history
    )


def _long_history(n: int = 20) -> list[dict]:
    history = []
    for i in range(n):
        history.append({"role": "user", "content": f"message number {i} with some padding text to add tokens"})
        history.append({"role": "assistant", "content": f"reply number {i} with some padding text to add tokens"})
    return history


def test_staff_messages_urgent_dispatches_to_valid_target(tmp_data_root, fake_llm, monkeypatch):
    from conciergedesk import persona_chat, staff as staff_api
    import conciergedesk.subprocess_worker as subprocess_worker_mod

    monkeypatch.setattr(persona_chat, "COMPACT_THRESHOLD_TOKENS", 50)
    monkeypatch.setattr(persona_chat, "PROTECT_LAST", 2)

    staff_api.create_staff("travel-planner", "Plans trips")
    staff_api.create_staff(persona_chat.CHIEF_STAFF_NAME, "The chief", tools=persona_chat._CHIEF_TOOLS)
    persona_chat.save_working_history(persona_chat.CHIEF_STAFF_NAME, _long_history())

    dispatched: list[dict] = []
    monkeypatch.setattr(subprocess_worker_mod, "spawn_payload", lambda payload, **kw: dispatched.append(payload))

    fake_llm.push_keyed_text('mode="compact"', json.dumps({"checkpoint": "## Goal\nx"}))
    fake_llm.push_keyed_text(
        'mode="memory_update"',
        json.dumps({
            "memory_ops": [],
            "description_update": None,
            "profile_markdown": "## Career\nSomething durable.",
            "staff_messages": [{"staff": "travel-planner", "message": "user prefers budget trips", "urgent": True}],
        }),
    )
    fake_llm.push_tool_call("respond_to_user", {"message": "ok"})

    persona_chat.send_message(persona_chat.CHIEF_STAFF_NAME, "one more thing")

    assert len(dispatched) == 1
    payload = dispatched[0]
    assert payload["staff_ref"] == "travel-planner"
    assert payload["kind"] == "chief_broadcast"
    assert payload["user_prompt"].startswith("[chief update]")
    assert "user prefers budget trips" in payload["user_prompt"]

    member = staff_api.load_staff(persona_chat.CHIEF_STAFF_NAME, refresh=True)
    assert (member.workspace_path / "user_profile.md").read_text(encoding="utf-8").strip() == "## Career\nSomething durable."

    # Not urgent -- nothing gets parked as a chill note either.
    assert persona_chat._read_chief_notes("travel-planner") == []


def test_staff_messages_defaults_to_chill_note_not_dispatch(tmp_data_root, fake_llm, monkeypatch):
    """urgent defaults to false (omitted entirely here) -- should be parked as a note
    for travel-planner's own next compaction, not spawn a real turn right now."""
    from conciergedesk import persona_chat, staff as staff_api
    import conciergedesk.subprocess_worker as subprocess_worker_mod

    monkeypatch.setattr(persona_chat, "COMPACT_THRESHOLD_TOKENS", 50)
    monkeypatch.setattr(persona_chat, "PROTECT_LAST", 2)

    staff_api.create_staff("travel-planner2", "Plans trips")
    staff_api.create_staff(persona_chat.CHIEF_STAFF_NAME, "The chief", tools=persona_chat._CHIEF_TOOLS)
    persona_chat.save_working_history(persona_chat.CHIEF_STAFF_NAME, _long_history())

    dispatched: list[dict] = []
    monkeypatch.setattr(subprocess_worker_mod, "spawn_payload", lambda payload, **kw: dispatched.append(payload))

    fake_llm.push_keyed_text('mode="compact"', json.dumps({"checkpoint": "## Goal\nx"}))
    fake_llm.push_keyed_text(
        'mode="memory_update"',
        json.dumps({
            "memory_ops": [],
            "description_update": None,
            "profile_markdown": None,
            "staff_messages": [{"staff": "travel-planner2", "message": "user mentioned liking budget trips"}],
        }),
    )
    fake_llm.push_tool_call("respond_to_user", {"message": "ok"})

    persona_chat.send_message(persona_chat.CHIEF_STAFF_NAME, "one more thing")

    assert dispatched == []
    notes = persona_chat._read_chief_notes("travel-planner2")
    assert len(notes) == 1
    assert notes[0]["message"] == "user mentioned liking budget trips"
    assert "added_at" in notes[0]


def test_chief_notes_get_folded_into_next_compaction_and_cleared(tmp_data_root, fake_llm, monkeypatch):
    """The whole point of the chill channel: a note left for a staff shows up in that
    staff's OWN next memory-update pass (no extra LLM call spawned for it), and is
    cleared afterward so it doesn't resurface a second time."""
    from conciergedesk import persona_chat, staff as staff_api

    monkeypatch.setattr(persona_chat, "COMPACT_THRESHOLD_TOKENS", 50)
    monkeypatch.setattr(persona_chat, "PROTECT_LAST", 2)

    staff_api.create_staff("notetaker", "Has a pending note")
    persona_chat._append_chief_note("notetaker", "chief noticed something in passing")
    persona_chat.save_working_history("notetaker", _long_history())

    fake_llm.push_keyed_text('mode="compact"', json.dumps({"checkpoint": "## Goal\nx"}))
    fake_llm.push_keyed_text(
        'mode="memory_update"',
        json.dumps({
            "memory_ops": [{"action": "add", "content": "learned via chief's note"}],
            "description_update": None,
        }),
    )
    fake_llm.push_tool_call("respond_to_user", {"message": "ok"})

    persona_chat.send_message("notetaker", "one more thing")

    assert "learned via chief's note" in staff_api.staff_memory_entries(staff_api.load_staff("notetaker", refresh=True))
    # Consumed -- doesn't resurface on a later compaction.
    assert persona_chat._read_chief_notes("notetaker") == []

    # The note's actual text was really in the memory-update call's prompt, not just
    # coincidentally matched by push_keyed_text's substring check.
    memory_update_calls = [
        c for c in fake_llm.chat_calls
        if isinstance(c["messages"][-1].get("content"), str) and 'mode="memory_update"' in c["messages"][-1]["content"]
    ]
    assert len(memory_update_calls) == 1
    assert "chief noticed something in passing" in memory_update_calls[0]["messages"][-1]["content"]


def test_chief_report_urgent_dispatches_to_chief(tmp_data_root, fake_llm, monkeypatch):
    """The reverse of staff_messages: a domain staff's own memory-update pass flags
    something urgent about its OWN tooling -- should spawn a real turn on chief right
    away, not wait for chief's own next compaction."""
    from conciergedesk import persona_chat, staff as staff_api
    import conciergedesk.subprocess_worker as subprocess_worker_mod

    monkeypatch.setattr(persona_chat, "COMPACT_THRESHOLD_TOKENS", 50)
    monkeypatch.setattr(persona_chat, "PROTECT_LAST", 2)

    staff_api.create_staff("researcher", "Does research")
    persona_chat.save_working_history("researcher", _long_history())

    dispatched: list[dict] = []
    monkeypatch.setattr(subprocess_worker_mod, "spawn_payload", lambda payload, **kw: dispatched.append(payload))

    fake_llm.push_keyed_text('mode="compact"', json.dumps({"checkpoint": "## Goal\nx"}))
    fake_llm.push_keyed_text(
        'mode="memory_update"',
        json.dumps({
            "memory_ops": [],
            "description_update": None,
            "chief_report": {"message": "web_search keeps timing out on this domain", "urgent": True},
        }),
    )
    fake_llm.push_tool_call("respond_to_user", {"message": "ok"})

    persona_chat.send_message("researcher", "one more thing")

    assert len(dispatched) == 1
    payload = dispatched[0]
    assert payload["staff_ref"] == persona_chat.CHIEF_STAFF_NAME
    assert payload["kind"] == "chief_broadcast"
    assert payload["user_prompt"].startswith("[staff report] from researcher")
    assert "web_search keeps timing out" in payload["user_prompt"]

    # Not chill -- nothing parked as a note either.
    assert persona_chat._read_staff_reports() == []


def test_chief_report_defaults_to_chill_note_not_dispatch(tmp_data_root, fake_llm, monkeypatch):
    """urgent defaults to false (omitted entirely here) -- should be parked in chief's
    own inbox for chief's next compaction, not spawn a real turn right now."""
    from conciergedesk import persona_chat, staff as staff_api
    import conciergedesk.subprocess_worker as subprocess_worker_mod

    monkeypatch.setattr(persona_chat, "COMPACT_THRESHOLD_TOKENS", 50)
    monkeypatch.setattr(persona_chat, "PROTECT_LAST", 2)

    staff_api.create_staff("researcher2", "Does research")
    persona_chat.save_working_history("researcher2", _long_history())

    dispatched: list[dict] = []
    monkeypatch.setattr(subprocess_worker_mod, "spawn_payload", lambda payload, **kw: dispatched.append(payload))

    fake_llm.push_keyed_text('mode="compact"', json.dumps({"checkpoint": "## Goal\nx"}))
    fake_llm.push_keyed_text(
        'mode="memory_update"',
        json.dumps({
            "memory_ops": [],
            "description_update": None,
            "chief_report": {"message": "wish I had a pdf_extract tool"},
        }),
    )
    fake_llm.push_tool_call("respond_to_user", {"message": "ok"})

    persona_chat.send_message("researcher2", "one more thing")

    assert dispatched == []
    reports = persona_chat._read_staff_reports()
    assert len(reports) == 1
    assert reports[0]["from"] == "researcher2"
    assert reports[0]["message"] == "wish I had a pdf_extract tool"
    assert "added_at" in reports[0]


def test_staff_reports_get_folded_into_chiefs_next_compaction_and_cleared(tmp_data_root, fake_llm, monkeypatch):
    """The whole point of the chill channel, reversed direction: a report left for
    chief shows up in CHIEF's own next memory-update pass (no extra LLM call spawned
    for it), and is cleared afterward so it doesn't resurface a second time."""
    from conciergedesk import persona_chat, staff as staff_api

    monkeypatch.setattr(persona_chat, "COMPACT_THRESHOLD_TOKENS", 50)
    monkeypatch.setattr(persona_chat, "PROTECT_LAST", 2)

    staff_api.create_staff(persona_chat.CHIEF_STAFF_NAME, "The chief", tools=persona_chat._CHIEF_TOOLS)
    persona_chat._append_staff_report("researcher3", "tool X kept failing")
    persona_chat.save_working_history(persona_chat.CHIEF_STAFF_NAME, _long_history())

    fake_llm.push_keyed_text('mode="compact"', json.dumps({"checkpoint": "## Goal\nx"}))
    fake_llm.push_keyed_text(
        'mode="memory_update"',
        json.dumps({
            "memory_ops": [{"action": "add", "content": "researcher3 hit tool X failures"}],
            "description_update": None,
            "profile_markdown": None,
            "staff_messages": [],
        }),
    )
    fake_llm.push_tool_call("respond_to_user", {"message": "ok"})

    persona_chat.send_message(persona_chat.CHIEF_STAFF_NAME, "one more thing")

    assert "researcher3 hit tool X failures" in staff_api.staff_memory_entries(
        staff_api.load_staff(persona_chat.CHIEF_STAFF_NAME, refresh=True)
    )
    assert persona_chat._read_staff_reports() == []

    memory_update_calls = [
        c for c in fake_llm.chat_calls
        if isinstance(c["messages"][-1].get("content"), str) and 'mode="memory_update"' in c["messages"][-1]["content"]
    ]
    assert len(memory_update_calls) == 1
    assert "tool X kept failing" in memory_update_calls[0]["messages"][-1]["content"]


def test_staff_messages_ignores_unknown_and_self_targets(tmp_data_root, fake_llm, monkeypatch):
    from conciergedesk import persona_chat, staff as staff_api
    import conciergedesk.subprocess_worker as subprocess_worker_mod

    monkeypatch.setattr(persona_chat, "COMPACT_THRESHOLD_TOKENS", 50)
    monkeypatch.setattr(persona_chat, "PROTECT_LAST", 2)

    staff_api.create_staff(persona_chat.CHIEF_STAFF_NAME, "The chief", tools=persona_chat._CHIEF_TOOLS)
    persona_chat.save_working_history(persona_chat.CHIEF_STAFF_NAME, _long_history())

    dispatched: list[dict] = []
    monkeypatch.setattr(subprocess_worker_mod, "spawn_payload", lambda payload, **kw: dispatched.append(payload))

    fake_llm.push_keyed_text('mode="compact"', json.dumps({"checkpoint": "## Goal\nx"}))
    fake_llm.push_keyed_text(
        'mode="memory_update"',
        json.dumps({
            "memory_ops": [],
            "description_update": None,
            "profile_markdown": None,
            "staff_messages": [
                {"staff": "nonexistent-staff", "message": "should be dropped"},
                {"staff": persona_chat.CHIEF_STAFF_NAME, "message": "talking to myself"},
            ],
        }),
    )
    fake_llm.push_tool_call("respond_to_user", {"message": "ok"})

    persona_chat.send_message(persona_chat.CHIEF_STAFF_NAME, "one more thing")

    assert dispatched == []


def test_cross_staff_memory_snapshot_lists_every_staff_even_without_memory(tmp_data_root):
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("brand-new-staff", "Fresh hire, nothing recorded yet")
    member = staff_api.create_staff("has-memory-staff", "Has recorded facts")
    staff_api.append_staff_memory(member, "likes teal")

    snapshot = persona_chat._cross_staff_memory_snapshot()

    assert "brand-new-staff -- Fresh hire, nothing recorded yet" in snapshot
    assert "(no memory yet)" in snapshot
    assert "has-memory-staff -- Has recorded facts" in snapshot
    assert "likes teal" in snapshot
