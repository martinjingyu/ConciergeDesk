"""persona_chat.send_message(): the actual agent-loop mechanics (tool dispatch, live
progress, compaction) driven through a scripted fake LLM instead of a real API call.
"""
from __future__ import annotations

import json


def test_send_message_happy_path_calls_respond_to_user(tmp_data_root, fake_llm):
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("greeter", "Says hello back")
    fake_llm.push_tool_call("respond_to_user", {"message": "hello back"})

    final = persona_chat.send_message("greeter", "hi")

    assert final == "hello back"
    history = persona_chat.load_working_history("greeter")
    assert history[0] == {"role": "user", "content": "hi"}


def test_send_message_writes_and_cleans_up_live_cache(tmp_data_root, fake_llm):
    from conciergedesk import persona_chat, staff as staff_api

    staff_api.create_staff("greeter2", "Says hello back")
    fake_llm.push_tool_call("respond_to_user", {"message": "done"})

    live_path = persona_chat.live_chat_path("test-live-id")
    assert not live_path.exists()

    persona_chat.send_message("greeter2", "hi", live_id="test-live-id")

    # Cleaned up in send_message()'s finally block once the turn ends.
    assert not live_path.exists()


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
