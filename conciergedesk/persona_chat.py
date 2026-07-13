"""Persistent, continuous chat with a role -- no session-id concept exposed to the
caller. Two files per role under roles/<name>/chat/:

  - working_history.json: what actually gets sent to the LLM each turn. Kept small by
    construction: role_memory (pinned, injected into the system prompt, never part of
    this list at all) + a rolling compact_messages() summary + the recent raw tail.
  - archive.jsonl: append-only, nothing is ever discarded. Every message compact_
    messages() is about to fold into a summary gets archived here FIRST, verbatim.

This exists because GeneralAgent's own auto-compaction (agent.py/context.py) is
triggered by iteration count *within one run() call* -- replaying an ever-growing
`history=` into repeated single-turn run() calls (a plain back-and-forth chat, mostly
1 iteration per turn) would never cross that trigger and would grow unbounded. So this
module does the same compact_messages() call research_agent already has, just
triggered at the chat-turn boundary instead of the iteration boundary.

Precise recall of anything compacted away is not lost -- see tools/persona_chat_tools.py:
search_conversation_history() finds *where* a detail lives in the archive (like grep),
read_conversation_at() pulls the full original content on demand (like read_file).
This mirrors a pattern already used twice in this codebase (skills_list/skill_view,
search_files/read_file): a small default index/context, full detail on demand.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from . import roles as roles_api
from .agent import GeneralAgent
from .context import compact_messages, rough_tokens
from .llm import LLMClient
from .paths import roles_root
from .tools import load_builtin_tools, registry as global_registry
from .tools.persona_chat_tools import register_persona_chat_tools
from .ui import ConsoleUI

COMPACT_THRESHOLD_TOKENS = 12_000
"""Deliberately small -- this is a chat working set, not a long agentic task's
trajectory (agent.py's own threshold, 90k, is tuned for the latter)."""
PROTECT_LAST = 8
"""~4 recent turns kept verbatim -- smaller than agent.py's tool-loop-tuned default
(12), since a plain chat adds ~2 messages/turn with no multi-tool-call tail to protect
against fragmenting mid-call."""


def _chat_dir(role_name: str) -> Path:
    path = roles_root() / role_name / "chat"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _working_history_path(role_name: str) -> Path:
    return _chat_dir(role_name) / "working_history.json"


def _archive_path(role_name: str) -> Path:
    return _chat_dir(role_name) / "archive.jsonl"


def load_working_history(role_name: str) -> list[dict[str, Any]]:
    path = _working_history_path(role_name)
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def save_working_history(role_name: str, messages: list[dict[str, Any]]) -> None:
    _working_history_path(role_name).write_text(
        json.dumps(messages, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )


def _archive_count(role_name: str) -> int:
    path = _archive_path(role_name)
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8") as f:
        return sum(1 for _ in f)


def archive_messages(role_name: str, messages: list[dict[str, Any]]) -> None:
    if not messages:
        return
    path = _archive_path(role_name)
    start = _archive_count(role_name)
    with path.open("a", encoding="utf-8") as f:
        for i, msg in enumerate(messages):
            entry = {
                "turn_index": start + i,
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "role": msg.get("role"),
                "content": msg.get("content"),
            }
            f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")


def _build_role_registry(role: roles_api.RoleDefinition):
    load_builtin_tools()
    register_persona_chat_tools()
    from .tools.roles import register_role_tools
    register_role_tools()  # role_list/role_load -- harmless to register globally, gated by each role's own tool_names allowlist below
    allowed = role.tool_names
    if allowed is None:
        return global_registry.without(set())
    keep = set(allowed) | {"search_conversation_history", "read_conversation_at"}
    return global_registry.without(global_registry.names - keep)


def _maybe_compact(role: roles_api.RoleDefinition, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    system_prompt = roles_api.role_system_prompt(role)
    if rough_tokens(messages, system_prompt) <= COMPACT_THRESHOLD_TOKENS:
        return messages

    protect_first = 2
    if len(messages) <= protect_first + PROTECT_LAST + 1:
        return messages
    to_archive = messages[protect_first:-PROTECT_LAST]
    archive_messages(role.name, to_archive)

    llm = LLMClient(model=role.model, provider=role.provider)
    load_builtin_tools()  # compact_checkpoint must be available regardless of the
    # role's own tool allowlist -- compaction is infrastructure, not part of what the
    # role itself can do.
    return compact_messages(
        messages, llm, system_prompt, global_registry,
        protect_first=protect_first, protect_last=PROTECT_LAST,
    )


CHIEF_ROLE_NAME = "chief"
"""The chief Concierge -- not a user-defined domain role, but implemented as one
(auto-bootstrapped via ensure_chief_role()) so it reuses this entire module unchanged:
same persistent-chat/compaction/archive/recall mechanism, just with a fixed identity
and a wider tool allowlist (full kanban dispatch + role_list/role_load) than a normal
domain role would get by default."""

_CHIEF_TOOLS = [
    "kanban_create_task", "kanban_create_pipeline", "kanban_dispatch",
    "kanban_list_tasks", "kanban_show_task", "kanban_update_task", "kanban_retry_task",
    "kanban_notify_subscribe", "kanban_list_boards",
    "role_list", "role_load",
    "search_conversation_history", "read_conversation_at",
]


def ensure_chief_role() -> roles_api.RoleDefinition:
    try:
        return roles_api.load_role(CHIEF_ROLE_NAME)
    except FileNotFoundError:
        return roles_api.create_role(
            CHIEF_ROLE_NAME,
            description="The chief Concierge -- plans work and dispatches domain agents.",
            purpose=(
                "Help the user plan their work across domains and get it done by "
                "delegating to their domain agents rather than doing it yourself. Use "
                "role_list/role_load to see which domain agents exist and what each is "
                "for. Use kanban_create_task (or kanban_create_pipeline for multi-step "
                "work) with role_ref set to the right domain agent's name, then "
                "kanban_dispatch to actually start it. Use kanban_list_tasks/"
                "kanban_show_task to check on progress when asked."
            ),
            tools=_CHIEF_TOOLS,
        )


def send_message(role_name: str, text: str) -> str:
    role = roles_api.load_role(role_name)
    working_history = load_working_history(role_name)
    working_history = _maybe_compact(role, working_history)

    registry = _build_role_registry(role)
    agent = GeneralAgent(
        model=role.model,
        provider=role.provider,
        max_iterations=role.max_iterations,
        self_review=False,
        registry=registry,
        ui=ConsoleUI(enabled=False),
        sub_agent=True,
        agent_role="persona_chat",
        extra_runtime={
            "role_memory_path": str(role.memory_path),
            "role_skills": role.skill_names,
            "archive_path": str(_archive_path(role_name)),
        },
    )
    result = agent.run(text, history=working_history, system_prompt=roles_api.role_system_prompt(role))
    save_working_history(role_name, result["messages"])
    return result.get("final") or ""
