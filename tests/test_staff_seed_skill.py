"""staff_seed_skill (tools/staff.py): chief-only cross-staff private-skill write, and
staff.private_skill_entries() / persona_chat._sync_chief_tools -- see the fix for the
bug where chief tried to pre-load a skill into a newly hired staff member and it
landed in chief's own private skills folder instead (skill_manage is self-scoped)."""
from __future__ import annotations

import json


def test_staff_seed_skill_writes_to_target_not_caller(tmp_data_root):
    from conciergedesk import staff as staff_api
    from conciergedesk.tools.staff import _staff_seed_skill

    caller = staff_api.create_staff("chief-like", "Acts like chief")
    target = staff_api.create_staff("new-hire", "Freshly hired")
    runtime = {"staff_name": caller.name, "staff_skills_dir": str(caller.skills_path)}

    result = _staff_seed_skill(
        {"staff_name": "new-hire", "name": "onboarding-checklist", "description": "Day one steps", "body": "1. Do X\n2. Do Y"},
        runtime,
    )
    parsed = json.loads(result)
    assert parsed["success"] is True

    target = staff_api.load_staff("new-hire", refresh=True)
    private = staff_api.private_skill_entries(target)
    assert [s["name"] for s in private] == ["onboarding-checklist"]

    # Must NOT have landed in the caller's own private skills dir.
    caller = staff_api.load_staff("chief-like", refresh=True)
    assert staff_api.private_skill_entries(caller) == []


def test_staff_seed_skill_rejects_unknown_target(tmp_data_root):
    from conciergedesk.tools.staff import _staff_seed_skill

    result = _staff_seed_skill(
        {"staff_name": "nobody", "name": "x", "description": "y", "body": "z"}, {}
    )
    assert json.loads(result)["success"] is False


def test_staff_seed_skill_validates_fields(tmp_data_root):
    from conciergedesk import staff as staff_api
    from conciergedesk.tools.staff import _staff_seed_skill

    staff_api.create_staff("new-hire2", "Freshly hired")
    result = _staff_seed_skill({"staff_name": "new-hire2", "name": "Not Valid Name!"}, {})
    parsed = json.loads(result)
    assert parsed["success"] is False


def test_skill_manage_stays_self_scoped(tmp_data_root):
    """Contrast case: skill_manage (unlike staff_seed_skill) only ever writes to
    whatever staff_skills_dir the caller's own runtime carries -- there is no
    staff_name parameter to redirect it."""
    from conciergedesk import staff as staff_api
    from conciergedesk.tools.staff import _skill_manage

    caller = staff_api.create_staff("solo-staff", "Just itself")
    runtime = {"staff_skills_dir": str(caller.skills_path)}
    result = _skill_manage({"name": "note", "description": "d", "body": "b"}, runtime)
    assert json.loads(result)["success"] is True

    reloaded = staff_api.load_staff("solo-staff", refresh=True)
    assert [s["name"] for s in staff_api.private_skill_entries(reloaded)] == ["note"]


def test_sync_chief_tools_adds_missing_tools_without_disturbing_other_fields(tmp_data_root, monkeypatch):
    from conciergedesk import persona_chat, staff as staff_api

    monkeypatch.setattr(persona_chat, "_CHIEF_TOOLS", ["staff_list", "brand_new_tool"])
    staff_api.create_staff(
        persona_chat.CHIEF_STAFF_NAME,
        "The chief",
        purpose="Original purpose text",
        tools=["staff_list"],
    )
    member = staff_api.load_staff(persona_chat.CHIEF_STAFF_NAME)
    synced = persona_chat._sync_chief_tools(member)

    assert "brand_new_tool" in (synced.tool_names or [])
    assert "staff_list" in (synced.tool_names or [])
    assert synced.frontmatter.get("purpose") == "Original purpose text"


def test_skill_manage_delete_removes_own_private_skill(tmp_data_root):
    from conciergedesk import staff as staff_api
    from conciergedesk.tools.staff import _skill_manage

    member = staff_api.create_staff("deleter", "Has a skill to delete")
    runtime = {"staff_skills_dir": str(member.skills_path)}
    _skill_manage({"name": "temp-skill", "description": "d", "body": "b"}, runtime)
    assert len(staff_api.private_skill_entries(staff_api.load_staff("deleter", refresh=True))) == 1

    result = _skill_manage({"action": "delete", "name": "temp-skill"}, runtime)
    assert json.loads(result)["success"] is True
    assert staff_api.private_skill_entries(staff_api.load_staff("deleter", refresh=True)) == []


def test_skill_manage_delete_missing_skill_fails_cleanly(tmp_data_root):
    from conciergedesk import staff as staff_api
    from conciergedesk.tools.staff import _skill_manage

    member = staff_api.create_staff("deleter2", "Nothing to delete")
    runtime = {"staff_skills_dir": str(member.skills_path)}
    result = _skill_manage({"action": "delete", "name": "nonexistent"}, runtime)
    assert json.loads(result)["success"] is False


def test_staff_seed_skill_delete_removes_from_target(tmp_data_root):
    from conciergedesk import staff as staff_api
    from conciergedesk.tools.staff import _staff_seed_skill

    staff_api.create_staff("seed-delete-target", "Target")
    _staff_seed_skill({"staff_name": "seed-delete-target", "name": "s1", "description": "d", "body": "b"}, {})
    assert len(staff_api.private_skill_entries(staff_api.load_staff("seed-delete-target", refresh=True))) == 1

    result = _staff_seed_skill({"staff_name": "seed-delete-target", "action": "delete", "name": "s1"}, {})
    assert json.loads(result)["success"] is True
    assert staff_api.private_skill_entries(staff_api.load_staff("seed-delete-target", refresh=True)) == []


def test_sync_chief_tools_is_a_noop_when_already_caught_up(tmp_data_root, monkeypatch):
    from conciergedesk import persona_chat, staff as staff_api

    monkeypatch.setattr(persona_chat, "_CHIEF_TOOLS", ["staff_list"])
    staff_api.create_staff(persona_chat.CHIEF_STAFF_NAME, "The chief", tools=["staff_list"])
    member = staff_api.load_staff(persona_chat.CHIEF_STAFF_NAME)
    synced = persona_chat._sync_chief_tools(member)

    assert synced.tool_names == ["staff_list"]
