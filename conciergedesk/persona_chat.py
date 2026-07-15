"""Persistent, continuous chat with a staff member -- no session-id concept exposed to
the caller. Two files per staff member under staff/<name>/chat/:

  - working_history.json: what actually gets sent to the LLM each turn. Kept small by
    construction: staff_memory (pinned, injected into the system prompt, never part of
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
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from . import staff as staff_api
from .agent import GeneralAgent
from .context import compact_messages, rough_tokens
from .llm import LLMClient
from .paths import staff_root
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


def _chat_dir(staff_name: str) -> Path:
    path = staff_root() / staff_name / "chat"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _working_history_path(staff_name: str) -> Path:
    return _chat_dir(staff_name) / "working_history.json"


def _archive_path(staff_name: str) -> Path:
    return _chat_dir(staff_name) / "archive.jsonl"


def _lock_path(staff_name: str) -> Path:
    return _chat_dir(staff_name) / ".lock"


_LOCK_TIMEOUT_SECONDS = 300
_LOCK_POLL_SECONDS = 0.2


class _ChatLock:
    """Cross-process lock so a staff member processes one turn at a time -- a direct
    web chat message and a kanban-dispatched staff_ref task can now both call
    send_message() for the same staff member from different processes, and without
    this they'd race to read-modify-write the same working_history.json. A lock file
    older than the timeout is treated as abandoned (crashed holder) and reclaimed
    rather than deadlocking forever."""

    def __init__(self, staff_name: str):
        self._path = _lock_path(staff_name)
        self._fd: int | None = None

    def __enter__(self) -> "_ChatLock":
        deadline = time.monotonic() + _LOCK_TIMEOUT_SECONDS
        while True:
            try:
                self._fd = os.open(str(self._path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                return self
            except FileExistsError:
                try:
                    if time.time() - self._path.stat().st_mtime > _LOCK_TIMEOUT_SECONDS:
                        self._path.unlink(missing_ok=True)
                        continue
                except OSError:
                    continue
                if time.monotonic() > deadline:
                    raise TimeoutError(
                        f"Timed out waiting for {self._path} -- another turn may be stuck."
                    )
                time.sleep(_LOCK_POLL_SECONDS)

    def __exit__(self, *exc: object) -> None:
        if self._fd is not None:
            os.close(self._fd)
        self._path.unlink(missing_ok=True)


def load_working_history(staff_name: str) -> list[dict[str, Any]]:
    path = _working_history_path(staff_name)
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def save_working_history(staff_name: str, messages: list[dict[str, Any]]) -> None:
    _working_history_path(staff_name).write_text(
        json.dumps(messages, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )


def _archive_count(staff_name: str) -> int:
    path = _archive_path(staff_name)
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8") as f:
        return sum(1 for _ in f)


def archive_messages(staff_name: str, messages: list[dict[str, Any]]) -> None:
    if not messages:
        return
    path = _archive_path(staff_name)
    start = _archive_count(staff_name)
    with path.open("a", encoding="utf-8") as f:
        for i, msg in enumerate(messages):
            entry = {
                "turn_index": start + i,
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "role": msg.get("role"),
                "content": msg.get("content"),
            }
            f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")


def _build_staff_registry(member: staff_api.StaffMember):
    load_builtin_tools()
    register_persona_chat_tools()
    from .tools.staff import register_staff_tools
    register_staff_tools()  # staff_list/staff_load -- harmless to register globally, gated by each member's own tool_names allowlist below
    allowed = member.tool_names
    if allowed is None:
        return global_registry.without(set())
    keep = set(allowed) | {"search_conversation_history", "read_conversation_at"}
    return global_registry.without(global_registry.names - keep)


def _maybe_compact(member: staff_api.StaffMember, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    system_prompt = staff_api.staff_system_prompt(member)
    if rough_tokens(messages, system_prompt) <= COMPACT_THRESHOLD_TOKENS:
        return messages

    protect_first = 2
    if len(messages) <= protect_first + PROTECT_LAST + 1:
        return messages
    to_archive = messages[protect_first:-PROTECT_LAST]
    archive_messages(member.name, to_archive)

    llm = LLMClient(model=member.model, provider=member.provider)
    load_builtin_tools()  # compact_checkpoint must be available regardless of the
    # staff member's own tool allowlist -- compaction is infrastructure, not part of
    # what the member itself can do.
    return compact_messages(
        messages, llm, system_prompt, global_registry,
        protect_first=protect_first, protect_last=PROTECT_LAST,
    )


CHIEF_STAFF_NAME = "chief"
"""The chief Concierge -- not a user-defined domain staff member, but implemented as
one (auto-bootstrapped via ensure_chief_staff()) so it reuses this entire module
unchanged: same persistent-chat/compaction/archive/recall mechanism, just with a fixed
identity and a wider tool allowlist (full kanban dispatch + staff_list/staff_load) than
a normal domain staff member would get by default."""

_CHIEF_TOOLS = [
    "kanban_create_task", "kanban_create_pipeline", "kanban_dispatch",
    "kanban_list_tasks", "kanban_show_task", "kanban_update_task", "kanban_retry_task",
    "kanban_notify_subscribe", "kanban_list_boards",
    "staff_list", "staff_load", "staff_create", "staff_delegate",
    "search_conversation_history", "read_conversation_at",
]


def ensure_chief_staff() -> staff_api.StaffMember:
    try:
        return staff_api.load_staff(CHIEF_STAFF_NAME)
    except FileNotFoundError:
        return staff_api.create_staff(
            CHIEF_STAFF_NAME,
            description="The chief Concierge -- plans work and dispatches domain agents.",
            purpose=(
                "Help the user plan their work across domains and get it done by "
                "delegating to their staff rather than doing it yourself -- never do a "
                "domain task in this conversation that a staff member should own. Use "
                "staff_list/staff_load to see which staff members exist and what each is "
                "for.\n\n"
                "Two ways to delegate, pick based on whether you need the answer in this "
                "turn:\n"
                "- staff_delegate: hand off a request and wait for that staff member's full "
                "reply, then relay/summarize it back to the user in this same turn. Write "
                "the prompt argument as a complete, self-contained request exactly as the "
                "user would say it directly to that staff member. Use this for anything the "
                "user is waiting on right now.\n"
                "- kanban_create_task/kanban_create_pipeline + kanban_dispatch: background "
                "work the user doesn't need to wait for, or multi-step pipelines with "
                "dependencies. Set staff_ref to the right staff member's name -- it runs in "
                "that same staff member's own ongoing conversation, not a throwaway session. "
                "Use kanban_list_tasks/kanban_show_task to check on progress when asked.\n\n"
                "Hiring new staff: when the user wants help with something no existing staff "
                "member covers, use staff_create. Treat this like writing a real job "
                "description for someone who will handle many future requests on their own "
                "without you reviewing each one -- follow staff_create's own tool description "
                "closely (it spells out what a good purpose/constraints/output_contract look "
                "like). If the domain or the user's expectations aren't already clear from the "
                "conversation, ask before creating -- a staff member hired on a vague guess "
                "produces inconsistent, low-quality output for every future request to it. "
                "After creating, staff_delegate a first message asking the new staff member to "
                "set up their own initial workspace file structure per their own purpose, so "
                "file conventions are established from turn one."
            ),
            tools=_CHIEF_TOOLS,
        )


def send_message(staff_name: str, text: str) -> str:
    member = staff_api.load_staff(staff_name)
    with _ChatLock(staff_name):
        working_history = load_working_history(staff_name)
        working_history = _maybe_compact(member, working_history)

        registry = _build_staff_registry(member)
        agent = GeneralAgent(
            model=member.model,
            provider=member.provider,
            max_iterations=member.max_iterations,
            self_review=False,
            registry=registry,
            ui=ConsoleUI(enabled=False),
            sub_agent=True,
            agent_role="persona_chat",
            workspace_root=member.workspace_path,
            extra_runtime={
                "staff_name": member.name,
                "staff_memory_path": str(member.memory_path),
                "staff_skills": member.skill_names,
                "staff_skills_dir": str(member.skills_path),
                "archive_path": str(_archive_path(staff_name)),
            },
        )
        result = agent.run(text, history=working_history, system_prompt=staff_api.staff_system_prompt(member))
        save_working_history(staff_name, result["messages"])
        return result.get("final") or ""
