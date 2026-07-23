"""talk_to_chief (tools/staff.py): synchronous, blocking cross-agent call -- a staff
asks chief something and gets chief's real (persistent, visible) turn's answer back
before continuing its own turn. Deliberately the one place send_message() is called
synchronously from inside another staff's own turn."""
from __future__ import annotations

import json


def test_talk_to_chief_runs_real_chief_turn_and_returns_response(tmp_data_root, fake_llm):
    from conciergedesk import persona_chat, staff as staff_api
    from conciergedesk.tools.staff import _talk_to_chief

    staff_api.create_staff("na-job-search", "Job search staff")
    staff_api.create_staff(persona_chat.CHIEF_STAFF_NAME, "The chief", tools=persona_chat._CHIEF_TOOLS)
    fake_llm.push_tool_call("respond_to_user", {"message": "The user is a CS master's student targeting SWE new-grad roles."})

    result = _talk_to_chief(
        {"question": "What's the user's target job search domain?"},
        {"staff_name": "na-job-search"},
    )
    parsed = json.loads(result)

    assert parsed["success"] is True
    assert parsed["chief_response"] == "The user is a CS master's student targeting SWE new-grad roles."

    # It's a real, visible turn on chief's own persistent chat, not a throwaway call.
    chief_history = persona_chat.load_working_history(persona_chat.CHIEF_STAFF_NAME)
    assert chief_history[0]["content"].startswith("[staff question] from na-job-search:")
    assert "target job search domain" in chief_history[0]["content"]


def test_talk_to_chief_requires_staff_identity(tmp_data_root):
    from conciergedesk.tools.staff import _talk_to_chief

    result = _talk_to_chief({"question": "x"}, {})
    assert json.loads(result)["success"] is False


def test_talk_to_chief_requires_question(tmp_data_root):
    from conciergedesk import staff as staff_api
    from conciergedesk.tools.staff import _talk_to_chief

    staff_api.create_staff("asker", "Asks things")
    result = _talk_to_chief({}, {"staff_name": "asker"})
    assert json.loads(result)["success"] is False


def test_talk_to_chief_chief_cannot_call_itself(tmp_data_root):
    from conciergedesk import persona_chat
    from conciergedesk.tools.staff import _talk_to_chief

    # No fake_llm response queued -- if this reached send_message() it would raise,
    # proving the self-call guard short-circuits before ever trying.
    result = _talk_to_chief({"question": "x"}, {"staff_name": persona_chat.CHIEF_STAFF_NAME})
    assert json.loads(result)["success"] is False


def test_talk_to_chief_propagates_chief_failure_gracefully(tmp_data_root, fake_llm):
    from conciergedesk import staff as staff_api
    from conciergedesk.tools.staff import _talk_to_chief

    staff_api.create_staff("asker2", "Asks things")
    # No fake_llm response queued for chief's turn -> chief's own send_message() raises.
    result = _talk_to_chief({"question": "x"}, {"staff_name": "asker2"})
    parsed = json.loads(result)
    assert parsed["success"] is False
    assert "error" in parsed


def test_talk_to_chief_is_available_to_plain_staff_but_not_chief(tmp_data_root):
    from conciergedesk import persona_chat, staff as staff_api

    plain = staff_api.create_staff("plain-staff", "No tools: field set")
    chief = staff_api.create_staff(persona_chat.CHIEF_STAFF_NAME, "The chief", tools=persona_chat._CHIEF_TOOLS)

    plain_registry = persona_chat._build_staff_registry(plain)
    chief_registry = persona_chat._build_staff_registry(chief)

    assert "talk_to_chief" in plain_registry.names
    assert "talk_to_chief" not in chief_registry.names


def test_talk_to_user_is_chief_only(tmp_data_root):
    from conciergedesk import persona_chat, staff as staff_api

    plain = staff_api.create_staff("plain-staff2", "No tools: field set")
    chief = staff_api.create_staff(persona_chat.CHIEF_STAFF_NAME, "The chief", tools=persona_chat._CHIEF_TOOLS)

    assert "talk_to_user" not in persona_chat._build_staff_registry(plain).names
    assert "talk_to_user" in persona_chat._build_staff_registry(chief).names


def test_talk_to_chief_flags_question_for_user_when_chief_uses_talk_to_user(tmp_data_root, fake_llm):
    """When chief decides it doesn't know the answer and calls talk_to_user instead of
    respond_to_user, talk_to_chief must not hand that text back as if it were a usable
    fact -- it should flag chief_needs_user_input so the calling staff knows to relay
    the question rather than treat it as an answer."""
    from conciergedesk import persona_chat, staff as staff_api
    from conciergedesk.tools.staff import _talk_to_chief

    staff_api.create_staff("na-job-search2", "Job search staff")
    staff_api.create_staff(persona_chat.CHIEF_STAFF_NAME, "The chief", tools=persona_chat._CHIEF_TOOLS)
    fake_llm.push_tool_call("talk_to_user", {"message": "What's the user's target salary range?"})

    result = _talk_to_chief(
        {"question": "What's the user's target compensation?"},
        {"staff_name": "na-job-search2"},
    )
    parsed = json.loads(result)

    assert parsed["success"] is True
    assert parsed.get("chief_needs_user_input") is True
    assert parsed["question_for_user"] == "What's the user's target salary range?"
    assert "chief_response" not in parsed
