"""memory_forget (tools/staff.py): immediate, self-scoped memory deletion -- unlike the
`memory` tool's action="remove", which only marks intent for the next compaction pass
and isn't guaranteed to actually happen."""
from __future__ import annotations

import json


def test_memory_forget_removes_matching_entry_immediately(tmp_data_root):
    from conciergedesk import staff as staff_api
    from conciergedesk.tools.staff import _memory_forget

    member = staff_api.create_staff("forgetful", "Has memory")
    staff_api.append_staff_memory(member, "outdated fact about the user")
    staff_api.append_staff_memory(member, "still-true fact")

    result = _memory_forget({"old_text": "outdated fact"}, {"staff_name": "forgetful"})
    assert json.loads(result)["success"] is True

    reloaded = staff_api.load_staff("forgetful", refresh=True)
    assert staff_api.staff_memory_entries(reloaded) == ["still-true fact"]


def test_memory_forget_requires_staff_identity(tmp_data_root):
    from conciergedesk.tools.staff import _memory_forget

    result = _memory_forget({"old_text": "x"}, {})
    assert json.loads(result)["success"] is False


def test_memory_forget_no_match_fails_cleanly(tmp_data_root):
    from conciergedesk import staff as staff_api
    from conciergedesk.tools.staff import _memory_forget

    staff_api.create_staff("forgetful2", "Has memory")
    result = _memory_forget({"old_text": "nonexistent"}, {"staff_name": "forgetful2"})
    assert json.loads(result)["success"] is False


def test_memory_forget_is_in_chief_tools(tmp_data_root):
    from conciergedesk import persona_chat

    assert "memory_forget" in persona_chat._CHIEF_TOOLS
