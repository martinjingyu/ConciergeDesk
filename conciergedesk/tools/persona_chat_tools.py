"""Recall tools for persona_chat.py's persistent per-staff-member conversations.

Scoped per-turn via runtime["archive_path"] (set through GeneralAgent's extra_runtime,
same mechanism staff_memory_path already uses) rather than a global override -- safe
regardless of which staff member's chat is currently running.

search_conversation_history finds *where* a detail lives (like grep: location + a short
snippet), read_conversation_at pulls the *full* original content at that location on
demand. Deliberately simple (substring match over an append-only JSONL log) -- no
embeddings/vector DB for this pass.
"""
from __future__ import annotations

import json
from pathlib import Path

from .registry import json_result, registry

MAX_MATCHES = 10
SNIPPET_RADIUS = 120


def _load_archive(path: Path) -> list[dict]:
    if not path.exists():
        return []
    entries = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                entries.append(json.loads(line))
    return entries


def _snippet(content: str, query: str) -> str:
    idx = content.lower().find(query.lower())
    if idx == -1:
        return content[:SNIPPET_RADIUS * 2]
    start = max(0, idx - SNIPPET_RADIUS)
    end = min(len(content), idx + len(query) + SNIPPET_RADIUS)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(content) else ""
    return prefix + content[start:end] + suffix


def _search_conversation_history(args: dict, runtime: dict) -> str:
    archive_path = runtime.get("archive_path")
    if not archive_path:
        return json_result(success=False, error="No archive_path in runtime for this chat session")
    query = str(args.get("query") or "").strip()
    if not query:
        return json_result(success=False, error="query is required")

    entries = _load_archive(Path(archive_path))
    matches = []
    for entry in entries:
        content = entry.get("content")
        if not isinstance(content, str) or query.lower() not in content.lower():
            continue
        matches.append({
            "turn_index": entry.get("turn_index"),
            "timestamp": entry.get("timestamp"),
            "role": entry.get("role"),
            "snippet": _snippet(content, query),
        })
        if len(matches) >= MAX_MATCHES:
            break
    return json_result(success=True, query=query, matches=matches, count=len(matches))


def _read_conversation_at(args: dict, runtime: dict) -> str:
    archive_path = runtime.get("archive_path")
    if not archive_path:
        return json_result(success=False, error="No archive_path in runtime for this chat session")
    turn_index = args.get("turn_index")
    if turn_index is None:
        return json_result(success=False, error="turn_index is required")

    entries = _load_archive(Path(archive_path))
    for entry in entries:
        if entry.get("turn_index") == turn_index:
            return json_result(success=True, entry=entry)
    return json_result(success=False, error=f"No archived entry at turn_index={turn_index}")


def register_persona_chat_tools() -> None:
    registry.register(
        "search_conversation_history",
        {
            "description": (
                "Search your full conversation archive with this user for a keyword. "
                "Returns WHERE it appears (turn_index + a short snippet), not the full "
                "content -- use read_conversation_at on a promising turn_index to see the "
                "complete original message. Use this when you need to recall something "
                "specific from earlier in the relationship that isn't in your current context."
            ),
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
        _search_conversation_history,
    )
    registry.register(
        "read_conversation_at",
        {
            "description": "Read the full original message at a turn_index found via search_conversation_history.",
            "parameters": {
                "type": "object",
                "properties": {"turn_index": {"type": "integer"}},
                "required": ["turn_index"],
            },
        },
        _read_conversation_at,
    )
