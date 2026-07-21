"""staff.py: roster CRUD and memory entries. All isolated under tmp_data_root, so
these never touch the real staff/ directory."""
from __future__ import annotations

import pytest


def test_create_and_load_staff_roundtrip(tmp_data_root):
    from conciergedesk import staff as staff_api

    member = staff_api.create_staff("tutor", "A tutor", "Body text.", purpose="Teach things.")
    assert member.name == "tutor"
    assert member.description == "A tutor"

    loaded = staff_api.load_staff("tutor", refresh=True)
    assert loaded.frontmatter["purpose"] == "Teach things."
    assert loaded.body == "Body text."


def test_create_staff_without_overwrite_raises_on_duplicate(tmp_data_root):
    from conciergedesk import staff as staff_api

    staff_api.create_staff("dup", "First")
    with pytest.raises(FileExistsError):
        staff_api.create_staff("dup", "Second")


def test_load_missing_staff_raises(tmp_data_root):
    from conciergedesk import staff as staff_api

    with pytest.raises(FileNotFoundError):
        staff_api.load_staff("nobody")


def test_tool_names_none_when_unset(tmp_data_root):
    from conciergedesk import staff as staff_api

    member = staff_api.create_staff("generalist", "No restrictions")
    assert member.tool_names is None


def test_tool_names_explicit_allowlist(tmp_data_root):
    from conciergedesk import staff as staff_api

    member = staff_api.create_staff("restricted", "Limited", tools=["read_file", "respond_to_user"])
    assert member.tool_names == ["read_file", "respond_to_user"]


def test_memory_add_and_read(tmp_data_root):
    from conciergedesk import staff as staff_api

    member = staff_api.create_staff("rememberer", "Has memory")
    staff_api.append_staff_memory(member, "likes teal")
    staff_api.append_staff_memory(member, "likes teal")  # duplicate, should not double up

    entries = staff_api.staff_memory_entries(member)
    assert entries == ["likes teal"]


def test_memory_replace_only_when_exactly_one_match(tmp_data_root):
    from conciergedesk import staff as staff_api

    member = staff_api.create_staff("rememberer2", "Has memory")
    staff_api.append_staff_memory(member, "favorite color: teal")

    replaced = staff_api.replace_staff_memory(member, "favorite color", "favorite color: green")
    assert replaced is True
    assert staff_api.staff_memory_entries(member) == ["favorite color: green"]

    # No match -- should no-op, not raise.
    replaced_again = staff_api.replace_staff_memory(member, "nonexistent", "x")
    assert replaced_again is False


def test_remove_staff_memory_at_removes_exact_index(tmp_data_root):
    from conciergedesk import staff as staff_api

    member = staff_api.create_staff("indexed-memory", "Has memory")
    staff_api.append_staff_memory(member, "fact one")
    staff_api.append_staff_memory(member, "fact two")
    staff_api.append_staff_memory(member, "fact three")

    removed = staff_api.remove_staff_memory_at(member, 1)
    assert removed is True
    assert staff_api.staff_memory_entries(member) == ["fact one", "fact three"]


def test_remove_staff_memory_at_out_of_range_is_a_noop(tmp_data_root):
    from conciergedesk import staff as staff_api

    member = staff_api.create_staff("indexed-memory2", "Has memory")
    staff_api.append_staff_memory(member, "only fact")

    assert staff_api.remove_staff_memory_at(member, 5) is False
    assert staff_api.remove_staff_memory_at(member, -1) is False
    assert staff_api.staff_memory_entries(member) == ["only fact"]


def test_memory_remove(tmp_data_root):
    from conciergedesk import staff as staff_api

    member = staff_api.create_staff("rememberer3", "Has memory")
    staff_api.append_staff_memory(member, "fact one")
    staff_api.append_staff_memory(member, "fact two")

    removed = staff_api.remove_staff_memory(member, "fact one")
    assert removed == 1
    assert staff_api.staff_memory_entries(member) == ["fact two"]


def test_staff_system_prompt_lists_the_shared_skill_library(tmp_data_root):
    """Regression: the shared library used to be completely invisible in the prompt --
    a staff only ever learned it existed by proactively calling skill_list, which
    nothing prompted it to do. staff_system_prompt() now always renders an index of it,
    same as it already does for a staff's own assigned/private skills."""
    from conciergedesk import staff as staff_api
    from conciergedesk.paths import SKILLS_DIR

    skill_dir = SKILLS_DIR / "some-shared-skill"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: some-shared-skill\ndescription: A reusable technique.\n---\nDo the thing.\n",
        encoding="utf-8",
    )

    member = staff_api.create_staff("prompt-check", "Checks its own prompt")
    prompt = staff_api.staff_system_prompt(member)

    assert "Shared skill library" in prompt
    assert "some-shared-skill" in prompt
    assert "A reusable technique." in prompt


def test_staff_system_prompt_omits_shared_library_section_when_empty(tmp_data_root):
    from conciergedesk import staff as staff_api

    member = staff_api.create_staff("prompt-check2", "Checks its own prompt")
    prompt = staff_api.staff_system_prompt(member)

    assert "Shared skill library" not in prompt


def test_update_staff_description_preserves_other_fields(tmp_data_root):
    from conciergedesk import staff as staff_api

    member = staff_api.create_staff("evolve", "Old description", purpose="Original purpose")
    staff_api.update_staff_description(member, "New description")

    reloaded = staff_api.load_staff("evolve", refresh=True)
    assert reloaded.description == "New description"
    assert reloaded.frontmatter["purpose"] == "Original purpose"
