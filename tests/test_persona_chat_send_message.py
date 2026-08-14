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
