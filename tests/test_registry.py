"""tools/registry.py: the ToolRegistry class itself (not any specific tool)."""
from __future__ import annotations

from conciergedesk.tools.registry import ToolRegistry, json_result


def _noop_handler(args, runtime):
    return json_result(success=True)


def test_without_excludes_only_named_tools():
    reg = ToolRegistry()
    reg.register("a", {"description": "a", "parameters": {"type": "object", "properties": {}}}, _noop_handler)
    reg.register("b", {"description": "b", "parameters": {"type": "object", "properties": {}}}, _noop_handler)
    reg.register("c", {"description": "c", "parameters": {"type": "object", "properties": {}}}, _noop_handler)

    filtered = reg.without({"b"})

    assert filtered.names == {"a", "c"}
    assert reg.names == {"a", "b", "c"}  # original registry untouched


def test_dispatch_unknown_tool_returns_error_not_exception():
    reg = ToolRegistry()
    result = reg.dispatch("does_not_exist", {}, {})
    assert '"success": false' in result.lower() or '"success":false' in result.lower().replace(" ", "")


def test_dispatch_handler_exception_is_caught():
    def _boom(args, runtime):
        raise ValueError("kaboom")

    reg = ToolRegistry()
    reg.register("boom", {"description": "", "parameters": {"type": "object", "properties": {}}}, _boom)
    result = reg.dispatch("boom", {}, {})
    assert "kaboom" in result
    assert "ValueError" in result
