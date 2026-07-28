from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from .registry import json_result, registry

DEFAULT_BRIDGE_URL = "http://127.0.0.1:8765"
MAX_LIMIT = 30
MAX_SCAN_LIMIT = 200


def _bridge_url() -> str:
    return os.environ.get("DISCORD_TOOL_BRIDGE_URL", DEFAULT_BRIDGE_URL).rstrip("/")


def _bridge_token() -> str:
    return os.environ.get("DISCORD_TOOL_BRIDGE_TOKEN", "")


def _clamp_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = default
    return min(maximum, max(minimum, parsed))


def _discord_context(runtime: dict[str, Any]) -> dict[str, Any]:
    context = runtime.get("discord_context") or {}
    return context if isinstance(context, dict) else {}


def _with_context(args: dict[str, Any], runtime: dict[str, Any]) -> dict[str, Any]:
    context = _discord_context(runtime)
    payload = dict(args)
    for key in ("guild_id", "channel_id", "thread_id", "message_id"):
        if payload.get(key) in (None, "") and context.get(key):
            payload[key] = context[key]
    return payload


def _post(endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        f"{_bridge_url()}{endpoint}",
        data=data,
        method="POST",
        headers={
            "content-type": "application/json; charset=utf-8",
            **({"authorization": f"Bearer {_bridge_token()}"} if _bridge_token() else {}),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            body = response.read().decode("utf-8", errors="replace")
            return json.loads(body)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            payload = {"error": body or str(exc)}
        return {"success": False, **payload}
    except Exception as exc:
        return {"success": False, "error": f"{type(exc).__name__}: {exc}"}


def _read_thread_context(args: dict[str, Any], runtime: dict[str, Any]) -> str:
    payload = _with_context(args, runtime)
    if not payload.get("before_message_id") and payload.get("message_id"):
        payload["before_message_id"] = payload["message_id"]
    payload["limit"] = _clamp_int(payload.get("limit"), 12, 1, MAX_LIMIT)
    return json_result(**_post("/discord/read-thread-context", payload))


def _search_channel_messages(args: dict[str, Any], runtime: dict[str, Any]) -> str:
    payload = _with_context(args, runtime)
    if not str(payload.get("query") or "").strip():
        return json_result(success=False, error="query is required")
    if not payload.get("before_message_id") and payload.get("message_id"):
        payload["before_message_id"] = payload["message_id"]
    payload["limit"] = _clamp_int(payload.get("limit"), 10, 1, MAX_LIMIT)
    payload["scan_limit"] = _clamp_int(payload.get("scan_limit"), 100, 1, MAX_SCAN_LIMIT)
    return json_result(**_post("/discord/search-channel-messages", payload))


def _get_message(args: dict[str, Any], runtime: dict[str, Any]) -> str:
    payload = _with_context(args, runtime)
    if not payload.get("message_id"):
        return json_result(success=False, error="message_id is required")
    return json_result(**_post("/discord/get-message", payload))


registry.register(
    "discord_read_thread_context",
    {
        "description": (
            "Read recent messages from the current Discord thread/channel. Defaults to "
            "the guild_id/channel_id/thread_id from the Discord request context. Use this "
            "when the user's message appears to be a follow-up and you need the real "
            "Discord thread context."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "guild_id": {"type": "string"},
                "channel_id": {"type": "string"},
                "thread_id": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": MAX_LIMIT},
                "before_message_id": {"type": "string"},
            },
        },
    },
    _read_thread_context,
)

registry.register(
    "discord_search_channel_messages",
    {
        "description": (
            "Search recent messages in the current Discord channel/thread by keyword. "
            "This scans a bounded recent window rather than the whole server. Use this "
            "to find earlier posts in the same discussion before answering with a link."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "guild_id": {"type": "string"},
                "channel_id": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": MAX_LIMIT},
                "scan_limit": {"type": "integer", "minimum": 1, "maximum": MAX_SCAN_LIMIT},
                "before_message_id": {"type": "string"},
            },
            "required": ["query"],
        },
    },
    _search_channel_messages,
)

registry.register(
    "discord_get_message",
    {
        "description": (
            "Read one Discord message by message_id in the current channel. Defaults to "
            "the current Discord request's guild_id/channel_id."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "guild_id": {"type": "string"},
                "channel_id": {"type": "string"},
                "message_id": {"type": "string"},
            },
            "required": ["message_id"],
        },
    },
    _get_message,
)
