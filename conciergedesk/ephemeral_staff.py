from __future__ import annotations

import shutil
import time
import uuid
from datetime import date
from pathlib import Path
from typing import Any

from . import paths
from . import staff as staff_api
from .agent import GeneralAgent
from .persona_chat import _build_staff_registry, _stamp_with_current_time
from .ui import ConsoleUI

EPHEMERAL_SESSION_DIRNAME = ".ephemeral_staff"
DEFAULT_EPHEMERAL_RETENTION_DAYS = 7


def _format_context(context: dict[str, Any] | None) -> str:
    if not context:
        return ""
    lines = ["Discord request context:"]
    for key in sorted(context):
        value = context[key]
        if value is None or value == "":
            continue
        lines.append(f"- {key}: {value}")
    return "\n".join(lines)


def _ephemeral_sessions_root() -> Path:
    return paths.SESSIONS_DIR / EPHEMERAL_SESSION_DIRNAME


def cleanup_ephemeral_staff_sessions(retention_days: int = DEFAULT_EPHEMERAL_RETENTION_DAYS) -> int:
    """Delete saved ephemeral staff sessions older than retention_days."""
    root = _ephemeral_sessions_root()
    if retention_days < 0 or not root.exists():
        return 0
    cutoff = time.time() - retention_days * 24 * 60 * 60
    deleted = 0
    for child in root.iterdir():
        if not child.is_dir():
            continue
        try:
            if child.stat().st_mtime >= cutoff:
                continue
            shutil.rmtree(child, ignore_errors=True)
            deleted += 1
        except OSError:
            continue
    return deleted


def _looks_like_status_only(text: str) -> bool:
    lowered = text.strip().lower()
    if not lowered:
        return True
    status_markers = [
        "brief generated",
        "saved to workspace/",
        "sent-log updated",
        "ready to post",
        "ready to send",
    ]
    return any(marker in lowered for marker in status_markers)


def run_ephemeral_staff(
    staff_name: str,
    text: str,
    *,
    context: dict[str, Any] | None = None,
    include_memory: bool = True,
    debug_keep_session: bool = False,
    session_retention_days: int = DEFAULT_EPHEMERAL_RETENTION_DAYS,
) -> dict[str, Any]:
    """Run one staff turn without appending to that staff member's chat history.

    This is intended for external adapters such as Discord:
    - The staff identity, tools, memory.md, private skills, and workspace are reused.
    - The caller's per-message context is passed in as plain text.
    - No prior chat history is replayed.
    - The temporary GeneralAgent session transcript is deleted by default, or kept
      under sessions/.ephemeral_staff when debug_keep_session=True.

    The staff can still write durable files in its own workspace when its tool
    allowlist permits it. That is the intended place for community-level reusable
    notes, indexes, and generated reports.
    """
    member = staff_api.load_staff(staff_name)
    if debug_keep_session:
        cleanup_ephemeral_staff_sessions(session_retention_days)
    registry = _build_staff_registry(member)
    session_id = f"ephemeral_{staff_name}_{uuid.uuid4().hex[:12]}"
    scratch_root = _ephemeral_sessions_root() / session_id
    session_path = scratch_root / "session.json"

    context_block = _format_context(context)
    user_message = text if not context_block else f"{context_block}\n\nUser message:\n{text}"

    try:
        agent = GeneralAgent(
            model=member.model,
            provider=member.provider,
            max_iterations=member.max_iterations,
            registry=registry,
            ui=ConsoleUI(enabled=False),
            sub_agent=True,
            agent_role="ephemeral_staff",
            workspace_root=member.workspace_path,
            session_id=session_id,
            session_path=session_path,
            extra_runtime={
                "staff_name": member.name,
                "staff_skills": member.skill_names,
                "staff_skills_dir": str(member.skills_path),
                "ephemeral": True,
                "discord_context": dict(context or {}),
            },
        )
        result = agent.run(
            _stamp_with_current_time(user_message),
            history=[],
            system_prompt=staff_api.staff_system_prompt(member, include_memory=include_memory),
        )
        return {
            "staff": member.name,
            "final": result.get("final") or "",
            "session_id": session_id,
            "session_path": str(session_path) if debug_keep_session else None,
            "ephemeral": True,
            "debug_kept_session": debug_keep_session,
            "session_retention_days": session_retention_days if debug_keep_session else None,
        }
    finally:
        if not debug_keep_session:
            shutil.rmtree(scratch_root, ignore_errors=True)
            shutil.rmtree(paths.SESSIONS_DIR / ".tool_cache" / session_id, ignore_errors=True)


def run_discord_daily_brief(
    *,
    target_date: str | date | None = None,
    staff_name: str = "discord-daily-brief-staff",
    channel_name: str = "每日新闻活动要点",
    channel_id: str | None = None,
    admin_instruction: str | None = None,
    debug_keep_session: bool = False,
    session_retention_days: int = DEFAULT_EPHEMERAL_RETENTION_DAYS,
) -> dict[str, Any]:
    """Generate one Discord-ready daily brief through the daily brief staff.

    The Discord adapter should call this on a schedule, then send result["final"] to
    the configured channel. This function deliberately does not send Discord
    messages itself, so Discord credentials stay outside ConciergeDesk's agent loop.
    """
    if target_date is None:
        target = date.today().isoformat()
    elif isinstance(target_date, date):
        target = target_date.isoformat()
    else:
        target = str(target_date)

    prompt = f"""Generate the UCLA Bruin 客栈 daily brief for {target}.

Target Discord channel: #{channel_name}

Requirements:
- Produce Discord-ready text that can be sent directly to the channel.
- The public Discord message MUST be written in Simplified Chinese.
- English is allowed only for official titles, organization names, product names, course/program names, and URLs.
- Focus only on UCLA-relevant news, events, and academic/life deadlines useful to students.
- Prefer official UCLA sources and include source links for concrete claims.
- Separate confirmed items from items that need manual verification; mark uncertain items as "待核实".
- Avoid repeating non-urgent items already sent recently; check workspace logs when available.
- Save the final brief to workspace/daily/{target}.md.
- Update workspace/sent-log.md with a short record of what was included.
- Keep the public Discord message concise. If the research notes are longer, put the detailed version in the saved file.
"""
    if admin_instruction and admin_instruction.strip():
        prompt += f"\nAdditional admin instruction:\n{admin_instruction.strip()}\n"

    result = run_ephemeral_staff(
        staff_name,
        prompt,
        context={
            "trigger": "scheduled_daily_brief",
            "target_date": target,
            "channel_name": channel_name,
            "channel_id": channel_id,
        },
        debug_keep_session=debug_keep_session,
        session_retention_days=session_retention_days,
    )
    member = staff_api.load_staff(staff_name)
    brief_path = (member.workspace_path / "daily" / f"{target}.md") if member.workspace_path else None
    if brief_path and brief_path.exists():
        brief_markdown = brief_path.read_text(encoding="utf-8", errors="replace").strip()
        result["brief_path"] = str(brief_path)
        result["brief_markdown"] = brief_markdown
        if _looks_like_status_only(str(result.get("final") or "")):
            result["final"] = brief_markdown
    return result
