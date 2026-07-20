"""persona_chat._build_staff_registry: the actual permission-boundary logic --
CHIEF_ONLY_TOOLS/CHIEF_MANAGED_TOOLS exclusion for the unrestricted default toolset,
and explicit allowlists. This is the mechanism discussed at length this session
(staff_peek_* chief-exclusive, kanban/roster-management chief-managed); worth pinning
down with a real test instead of only ad hoc manual verification.
"""
from __future__ import annotations


def test_default_toolset_excludes_chief_only_and_chief_managed_tools(tmp_data_root):
    from conciergedesk import persona_chat, staff as staff_api
    from conciergedesk.tools.staff import CHIEF_MANAGED_TOOLS, CHIEF_ONLY_TOOLS

    member = staff_api.create_staff("plain-staff", "No tools: field set")
    registry = persona_chat._build_staff_registry(member)

    assert registry.names.isdisjoint(CHIEF_ONLY_TOOLS)
    assert registry.names.isdisjoint(CHIEF_MANAGED_TOOLS)
    # Sanity: the exclusion didn't just exclude everything.
    assert "respond_to_user" in registry.names
    assert "read_file" in registry.names


def test_explicit_allowlist_keeps_only_named_tools_plus_recall_tools(tmp_data_root):
    from conciergedesk import persona_chat, staff as staff_api

    member = staff_api.create_staff("narrow-staff", "Restricted", tools=["read_file"])
    registry = persona_chat._build_staff_registry(member)

    assert registry.names == {"read_file", "search_conversation_history", "read_conversation_at"}


def test_chief_explicit_allowlist_keeps_chief_only_tools(tmp_data_root):
    from conciergedesk import persona_chat, staff as staff_api

    member = staff_api.create_staff("chief", "The chief", tools=persona_chat._CHIEF_TOOLS)
    registry = persona_chat._build_staff_registry(member)

    assert "staff_peek_memory" in registry.names
    assert "staff_peek_files" in registry.names
    assert "kanban_dispatch" in registry.names
