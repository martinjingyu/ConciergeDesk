"""Shared pytest fixtures.

Two isolation problems every test in this suite has to solve:

1. Filesystem isolation. staff_root()/workspace_root() (conciergedesk/paths.py) are
   real functions with a documented override hook (set_staff_root/set_workspace_root),
   so redirecting them is safe and official. PROJECT_ROOT/SKILLS_DIR/SESSIONS_DIR are
   NOT functions -- they're plain module-level constants computed once at import time,
   and re-exported into ~9 other modules via `from .paths import SESSIONS_DIR`-style
   imports. Monkeypatching conciergedesk.paths.SESSIONS_DIR does nothing to those other
   modules' own already-bound copies of the same name -- each has to be patched
   individually. This is a real wart in the current design (staff_root/workspace_root
   don't have this problem specifically because they're functions), not something this
   fixture can paper over cleanly; see tmp_data_root's docstring below.

2. LLM isolation. Nothing here should make a real API call -- see fake_llm.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable

import pytest


@pytest.fixture
def tmp_data_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Redirect every persistent-data path this codebase knows about into a fresh
    tmp_path for the duration of one test. Covers both the function-based overrides
    (staff_root/workspace_root -- the supported way) and the plain-constant ones
    (PROJECT_ROOT/SKILLS_DIR/SESSIONS_DIR -- patched per-module since each importer
    has its own bound copy, see module docstring). Add a line here if a new module
    starts importing one of the plain constants directly.
    """
    from conciergedesk import paths, staff as staff_mod

    staff_dir = tmp_path / "staff"
    workspace_dir = tmp_path / "workspace"
    skills_dir = tmp_path / "skills"
    sessions_dir = tmp_path / "sessions"

    # set_staff_root()/set_workspace_root() mutate persistent module state (a plain
    # global and a threading.local respectively) -- monkeypatch only auto-reverts
    # setattr() calls it made itself, not side effects of calling a function, so these
    # need explicit teardown below. staff.staff (the load_staff() in-memory cache, keyed
    # by name only) has the same problem: two tests creating a same-named staff member
    # in two different tmp dirs would otherwise see a stale cached object from the
    # first test's directory.
    paths.set_staff_root(staff_dir)
    paths.set_workspace_root(workspace_dir)
    monkeypatch.setattr(paths, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(paths, "SKILLS_DIR", skills_dir)
    monkeypatch.setattr(paths, "SESSIONS_DIR", sessions_dir)
    # staff.py's own bound copy (`from .paths import SKILLS_DIR`) -- iter_shared_skills()
    # / staff_system_prompt() would otherwise read the real project skills/ directory
    # even inside an isolated test.
    monkeypatch.setattr(staff_mod, "SKILLS_DIR", skills_dir)

    # Modules that captured their own copy via `from ..paths import SESSIONS_DIR` /
    # `PROJECT_ROOT` at import time -- see this file's module docstring.
    import conciergedesk.agent as agent_mod
    import conciergedesk.browser_profile as browser_profile_mod
    import conciergedesk.gc as gc_mod
    import conciergedesk.persona_chat as persona_chat_mod
    import conciergedesk.state as state_mod
    import conciergedesk.tools.background as background_mod
    import conciergedesk.tools.kanban as kanban_mod

    monkeypatch.setattr(agent_mod, "SESSIONS_DIR", sessions_dir)
    monkeypatch.setattr(persona_chat_mod, "SESSIONS_DIR", sessions_dir)
    monkeypatch.setattr(state_mod, "SESSIONS_DIR", sessions_dir)
    monkeypatch.setattr(background_mod, "SESSIONS_DIR", sessions_dir)
    monkeypatch.setattr(kanban_mod, "SESSIONS_DIR", sessions_dir)
    # kanban_mod no longer imports PROJECT_ROOT directly -- Popen's cwd now comes from
    # subprocess_worker.spawn_payload(), which resolves paths.PROJECT_ROOT (patched
    # above) via a local import at call time, so no separate module patch is needed here.
    monkeypatch.setattr(kanban_mod, "KANBAN_DIR", sessions_dir / "kanban")
    monkeypatch.setattr(kanban_mod, "NOTIFY_DIR", sessions_dir / "kanban" / ".notify")
    monkeypatch.setattr(browser_profile_mod, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(browser_profile_mod, "PROFILES_DIR", tmp_path / ".agentbrowser" / "profiles")
    monkeypatch.setattr(gc_mod, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(gc_mod, "SESSIONS_DIR", sessions_dir)
    # persona_chat's own live-chat scratch dir is derived from SESSIONS_DIR at import
    # time too (LIVE_CHAT_DIR = SESSIONS_DIR / ".live_chat").
    monkeypatch.setattr(persona_chat_mod, "LIVE_CHAT_DIR", sessions_dir / ".live_chat")

    try:
        yield tmp_path
    finally:
        paths._staff_root_override = None
        paths._workspace_local.override = None
        staff_mod.staff.clear()


class FakeLLMClient:
    """Drop-in replacement for llm.LLMClient -- scripted responses instead of a real
    API call. Shape matches what the real client's .chat() returns
    (response.choices[0].message.{content,tool_calls}), see llm.py's
    _chat_completion_like/_make_tool_call, which this mirrors.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.model = kwargs.get("model") or "fake-model"
        self.provider = kwargs.get("provider") or "fake"
        self._queue: list[SimpleNamespace] = []
        # (substring-to-match-in-last-message-content, response) -- checked before the
        # plain FIFO queue. Needed because persona_chat's compaction runs the compact
        # and memory-update LLM calls *concurrently* (two threads racing on the same
        # fake client), so plain FIFO order isn't reliable when a test needs those two
        # calls to get distinguishable scripted responses -- see push_keyed().
        self._keyed: list[tuple[str, SimpleNamespace]] = []
        self._lock = threading.Lock()
        self.chat_calls: list[dict[str, Any]] = []
        self.complete_text_calls: list[str] = []
        self._complete_text_queue: list[str] = []

    def push_tool_call(self, name: str, arguments: dict[str, Any] | None = None, *, content: str = "") -> None:
        """Queue a response where the model calls exactly one tool."""
        self.push_response(content=content, tool_calls=[(name, arguments or {})])

    def push_text(self, content: str) -> None:
        """Queue a plain-text (no tool call) response."""
        self.push_response(content=content, tool_calls=[])

    def push_response(self, *, content: str | None, tool_calls: list[tuple[str, dict[str, Any]]]) -> None:
        self._queue.append(self._build_response(content, tool_calls))

    def push_keyed_text(self, match_substring: str, content: str) -> None:
        """Respond with `content` the next time the *last* message's content contains
        match_substring -- for scripting concurrent calls (compact vs memory-update)
        where FIFO order isn't guaranteed. e.g. push_keyed_text('mode="compact"', ...).
        """
        with self._lock:
            self._keyed.append((match_substring, self._build_response(content, [])))

    @staticmethod
    def _build_response(content: str | None, tool_calls: list[tuple[str, dict[str, Any]]]) -> SimpleNamespace:
        calls = [
            SimpleNamespace(id=f"call_{i}", function=SimpleNamespace(name=name, arguments=json.dumps(args, ensure_ascii=False)))
            for i, (name, args) in enumerate(tool_calls)
        ]
        message = SimpleNamespace(content=content, tool_calls=calls)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    def push_complete_text(self, text: str) -> None:
        self._complete_text_queue.append(text)

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Any:
        self.chat_calls.append({"messages": messages, "tools": tools})
        last_content = str((messages[-1] or {}).get("content") or "") if messages else ""
        with self._lock:
            for i, (needle, response) in enumerate(self._keyed):
                if needle in last_content:
                    return self._keyed.pop(i)[1]
            if self._queue:
                return self._queue.pop(0)
        raise AssertionError(
            "FakeLLMClient.chat() called with no scripted response queued -- "
            "call push_tool_call()/push_text()/push_keyed_text() for each expected LLM turn before running the code under test."
        )

    def complete_text(self, prompt: str) -> str:
        self.complete_text_calls.append(prompt)
        if not self._complete_text_queue:
            raise AssertionError("FakeLLMClient.complete_text() called with no scripted response queued.")
        return self._complete_text_queue.pop(0)


@pytest.fixture
def fake_llm(monkeypatch: pytest.MonkeyPatch) -> FakeLLMClient:
    """Patches every module that constructs its own LLMClient(...) so the whole call
    chain (agent tool loop, persona_chat compaction/memory-update) runs against one
    shared scripted fake instead of a real API. Push responses in the exact order the
    code under test will consume them -- see FakeLLMClient.push_tool_call/push_text.
    """
    import conciergedesk.agent as agent_mod
    import conciergedesk.persona_chat as persona_chat_mod

    client = FakeLLMClient()
    factory: Callable[..., FakeLLMClient] = lambda *a, **kw: client
    monkeypatch.setattr(agent_mod, "LLMClient", factory)
    monkeypatch.setattr(persona_chat_mod, "LLMClient", factory)
    return client
