from __future__ import annotations

import os
import time


def test_run_ephemeral_staff_does_not_write_staff_chat_history(tmp_data_root, fake_llm):
    from conciergedesk import staff as staff_api
    from conciergedesk.ephemeral_staff import run_ephemeral_staff

    staff_api.create_staff(
        "discord-test",
        "Discord test staff",
        tools=["respond_to_user", "read_file", "write_file", "list_files", "search_files"],
    )
    fake_llm.push_tool_call("respond_to_user", {"message": "hello discord"})

    result = run_ephemeral_staff(
        "discord-test",
        "hi",
        context={"channel_name": "新生答疑", "user_is_verified": True},
    )

    assert result["final"] == "hello discord"
    assert result["ephemeral"] is True
    member = staff_api.load_staff("discord-test")
    assert member.memory_path is not None
    assert not (member.memory_path.parent / "chat" / "working_history.json").exists()
    assert result["session_path"] is None


def test_run_ephemeral_staff_allows_workspace_writes_but_removes_temp_session(tmp_data_root, fake_llm):
    from conciergedesk import paths, staff as staff_api
    from conciergedesk.ephemeral_staff import run_ephemeral_staff

    staff_api.create_staff(
        "discord-writer",
        "Discord writer",
        tools=["respond_to_user", "write_file", "read_file"],
    )
    fake_llm.push_tool_call("write_file", {"path": "faq.md", "content": "FAQ draft"})
    fake_llm.push_tool_call("respond_to_user", {"message": "saved faq"})

    result = run_ephemeral_staff("discord-writer", "save this")

    assert result["final"] == "saved faq"
    member = staff_api.load_staff("discord-writer")
    assert (member.workspace_path / "faq.md").read_text(encoding="utf-8") == "FAQ draft"
    assert not any((paths.SESSIONS_DIR / ".ephemeral_staff").glob("**/session.json"))


def test_run_ephemeral_staff_can_keep_debug_session(tmp_data_root, fake_llm):
    from conciergedesk import staff as staff_api
    from conciergedesk.ephemeral_staff import run_ephemeral_staff

    staff_api.create_staff("discord-debug", "Discord debug staff", tools=["respond_to_user"])
    fake_llm.push_tool_call("respond_to_user", {"message": "debug reply"})

    result = run_ephemeral_staff("discord-debug", "hi", debug_keep_session=True)

    assert result["final"] == "debug reply"
    assert result["debug_kept_session"] is True
    assert result["session_path"]
    assert os.path.exists(result["session_path"])
    assert result["system_prompt_path"]
    assert os.path.exists(result["system_prompt_path"])
    assert result["debug_path"]
    assert os.path.exists(result["debug_path"])
    assert "You are discord-debug." in open(result["system_prompt_path"], encoding="utf-8").read()


def test_cleanup_ephemeral_staff_sessions_removes_old_debug_sessions(tmp_data_root):
    from conciergedesk import paths
    from conciergedesk.ephemeral_staff import cleanup_ephemeral_staff_sessions

    old_dir = paths.SESSIONS_DIR / ".ephemeral_staff" / "old"
    fresh_dir = paths.SESSIONS_DIR / ".ephemeral_staff" / "fresh"
    old_dir.mkdir(parents=True)
    fresh_dir.mkdir(parents=True)
    (old_dir / "session.json").write_text("[]", encoding="utf-8")
    (fresh_dir / "session.json").write_text("[]", encoding="utf-8")
    old_time = time.time() - 10 * 24 * 60 * 60
    os.utime(old_dir, (old_time, old_time))

    deleted = cleanup_ephemeral_staff_sessions(retention_days=7)

    assert deleted == 1
    assert not old_dir.exists()
    assert fresh_dir.exists()


def test_run_ephemeral_staff_includes_memory_by_default(tmp_data_root, fake_llm):
    from conciergedesk import staff as staff_api
    from conciergedesk.ephemeral_staff import run_ephemeral_staff

    member = staff_api.create_staff(
        "discord-memory",
        "Discord memory staff",
        tools=["respond_to_user"],
    )
    staff_api.append_staff_memory(member, "Use concise Chinese replies in community channels.")
    fake_llm.push_tool_call("respond_to_user", {"message": "ok"})

    run_ephemeral_staff("discord-memory", "hello")

    system_prompt = fake_llm.chat_calls[0]["messages"][0]["content"]
    user_prompt = fake_llm.chat_calls[0]["messages"][1]["content"]
    assert "Use concise Chinese replies in community channels." in system_prompt
    assert "hello" in user_prompt
    assert user_prompt.startswith("[Current time: ")


def test_run_discord_daily_brief_builds_scheduled_prompt(tmp_data_root, fake_llm):
    from conciergedesk import staff as staff_api
    from conciergedesk.ephemeral_staff import run_discord_daily_brief

    staff_api.create_staff(
        "discord-daily-test",
        "Discord daily brief test staff",
        tools=["respond_to_user", "read_file", "write_file", "append_file"],
    )
    fake_llm.push_tool_call("respond_to_user", {"message": "daily brief text"})

    result = run_discord_daily_brief(
        staff_name="discord-daily-test",
        target_date="2026-07-28",
        channel_name="每日新闻活动要点",
        channel_id="channel-123",
        admin_instruction="重点关注新生活动。",
        debug_keep_session=True,
    )

    assert result["final"] == "daily brief text"
    assert result["session_path"]
    user_prompt = fake_llm.chat_calls[0]["messages"][1]["content"]
    assert "scheduled_daily_brief" in user_prompt
    assert "2026-07-28" in user_prompt
    assert "workspace/daily/2026-07-28.md" in user_prompt
    assert "重点关注新生活动。" in user_prompt


def test_run_discord_daily_brief_prefers_saved_brief_over_status_final(tmp_data_root, fake_llm):
    from conciergedesk import staff as staff_api
    from conciergedesk.ephemeral_staff import run_discord_daily_brief

    member = staff_api.create_staff(
        "discord-daily-file-test",
        "Discord daily file test staff",
        tools=["respond_to_user", "write_file"],
    )
    daily_dir = member.workspace_path / "daily"
    daily_dir.mkdir(parents=True)
    (daily_dir / "2026-07-28.md").write_text("actual public brief", encoding="utf-8")
    fake_llm.push_tool_call(
        "respond_to_user",
        {"message": "Brief generated and saved to workspace/daily/2026-07-28.md. Ready to post."},
    )

    result = run_discord_daily_brief(
        staff_name="discord-daily-file-test",
        target_date="2026-07-28",
    )

    assert result["final"] == "actual public brief"
    assert result["brief_markdown"] == "actual public brief"
    assert result["brief_path"].endswith("2026-07-28.md")


def test_discord_bruin_staff_prompt_contains_kb_workflow():
    from conciergedesk import staff as staff_api

    member = staff_api.load_staff("discord-bruin-staff", refresh=True)
    prompt = staff_api.staff_system_prompt(member)

    assert "Before using web/search tools, inspect the local KB index" in prompt
    assert "After external verification, update or create the relevant KB file" in prompt
    assert "quarter-level schedule facts" in prompt
    assert "do not attempt to verify through web search" in prompt
    assert "official enrollment system" in prompt
    assert "verified_at" in prompt
    assert "expires_at" in prompt
