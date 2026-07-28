from __future__ import annotations

from .registry import registry


_builtin_loaded = False


def load_builtin_tools() -> None:
    global _builtin_loaded
    if _builtin_loaded:
        return
    from . import background, compact, discord, files, kanban, respond, terminal  # noqa: F401
    try:
        from . import browser  # noqa: F401
    except ImportError:
        # agent_browser is a local sibling package (not on PyPI) -- optional. Without
        # it, browser_navigate/google_search/etc. just don't get registered; every
        # other tool still works.
        print("[tools] agent_browser not installed -- browser tools disabled.")
    _builtin_loaded = True


__all__ = ["registry", "load_builtin_tools"]
