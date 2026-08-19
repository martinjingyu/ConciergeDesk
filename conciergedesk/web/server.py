"""
Web dashboard server for Agent-Tutorial.

Endpoints:
  GET  /                           — dashboard SPA
  GET  /api/overview               — summary stats
  GET  /api/sessions               — list all sessions
  GET  /api/sessions/{id}          — full session (messages, usage, cost)
  DELETE /api/sessions/{id}        — delete session file
  GET  /api/kanban                 — list boards
  GET  /api/kanban/{board}         — board + tasks + worker outputs
  DELETE /api/kanban/{board}       — delete board and worker files
  GET  /api/meetings               — list meetings
  GET  /api/meetings/{id}          — meeting detail + full transcript
  DELETE /api/meetings/{id}        — delete meeting file
  GET  /api/costs                  — cost breakdown by model / session
  POST /api/chat                   — send message to agent (returns session_id)
  GET  /api/chat/{session_id}/stream — SSE stream for live agent output
  GET  /api/events                 — SSE stream for dashboard live updates
  GET  /api/staff                  — list staff (name, description)
  GET  /api/staff/{name}           — staff member detail (frontmatter, skills, tools, memory)
  PUT  /api/staff/{name}           — create/update a staff member's definition
  POST /api/staff/{name}/chat      — send a message to that staff member's persistent chat
  GET  /api/staff/{name}/chat/history — that staff member's working chat history
  GET  /api/staff/{name}/files     — that staff member's workspace file tree
  GET  /api/staff/{name}/files/content — a file's content for preview
  POST /api/staff/{name}/files/open — open a workspace path in the OS file explorer
  POST /api/chief/chat             — send a message to the chief Concierge
  GET  /api/chief/chat/history     — chief's working chat history
"""
from __future__ import annotations

import json
import os
import queue
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Generator

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from ..paths import SESSIONS_DIR
from ..state import new_session_id

app = FastAPI(title="Agent Dashboard", docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

STATIC_DIR   = Path(__file__).parent / "static"
KANBAN_DIR   = SESSIONS_DIR / "kanban"
MEETINGS_DIR = SESSIONS_DIR / "meetings"

# ── Token pricing (USD per million tokens) ────────────────────────────────

_PRICE: dict[str, dict[str, float]] = {
    "deepseek-v4-flash":    {"in": 0.07,  "out": 0.28},
    "deepseek-chat":        {"in": 0.27,  "out": 1.10},
    "deepseek-v3":          {"in": 0.27,  "out": 1.10},
    "deepseek-reasoner":    {"in": 0.55,  "out": 2.19},
    "deepseek-r1":          {"in": 0.55,  "out": 2.19},
    "claude-haiku-4-5":     {"in": 0.80,  "out": 4.00},
    "claude-sonnet-4-6":    {"in": 3.00,  "out": 15.00},
    "claude-opus-4-8":      {"in": 15.00, "out": 75.00},
    "gpt-4o-mini":          {"in": 0.15,  "out": 0.60},
    "gpt-4o":               {"in": 2.50,  "out": 10.00},
    "gpt-5.4":              {"in": 2.50,  "out": 10.00},
}

def _price_per_million(model: str) -> dict[str, float]:
    m = model.lower()
    for key, p in _PRICE.items():
        if key in m:
            return p
    return {"in": 0.0, "out": 0.0}

def _calc_cost(model: str, in_tok: int, out_tok: int) -> float:
    p = _price_per_million(model)
    return (in_tok * p["in"] + out_tok * p["out"]) / 1_000_000


# ── File helpers ──────────────────────────────────────────────────────────

def _read_json(path: Path) -> dict | list | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None

def _read_jsonl(path: Path) -> list[dict]:
    rows = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    except Exception:
        pass
    return rows


# ── Usage / cost helpers ──────────────────────────────────────────────────

def _usage_by_session() -> dict[str, dict]:
    rows = _read_jsonl(SESSIONS_DIR / "usage_log.jsonl")
    by_session: dict[str, dict] = {}
    for r in rows:
        sid   = r.get("session_id") or ""
        model = r.get("model") or ""
        in_t  = int(r.get("in") or 0)
        out_t = int(r.get("out") or 0)
        cost  = _calc_cost(model, in_t, out_t)
        s = by_session.setdefault(sid, {"in": 0, "out": 0, "cost": 0.0, "model": model})
        s["in"] += in_t; s["out"] += out_t; s["cost"] += cost
    return by_session


# ── Data readers ──────────────────────────────────────────────────────────

def _session_fingerprint(msgs: list) -> tuple | None:
    """(msg_count, first_user_content_prefix) — unique enough to match a session."""
    if not msgs:
        return None
    user_msgs = [m for m in msgs if isinstance(m, dict) and m.get("role") == "user"]
    if not user_msgs:
        return None
    first = str(user_msgs[0].get("content") or "")[:300]
    return (len(msgs), first)


def _sub_session_ids() -> set[str]:
    """Session IDs that belong to kanban sub-agents or meeting participants."""
    ids: set[str] = set()

    # Kanban worker caches
    if KANBAN_DIR.exists():
        for cache_file in KANBAN_DIR.glob("*/workers/*.json"):
            if ".payload." in cache_file.name:
                continue
            try:
                d = _read_json(cache_file)
                if isinstance(d, dict) and d.get("session_id"):
                    ids.add(str(d["session_id"]))
            except Exception:
                pass

    # Meeting participant sessions
    meetings_dir = SESSIONS_DIR / "meetings"
    if not meetings_dir.exists():
        return ids

    # Collect participant histories that need fingerprint matching
    needs_match: list[list] = []
    for mf in meetings_dir.glob("mtg_*.json"):
        try:
            d = _read_json(mf)
            if not isinstance(d, dict):
                continue
            for p in d.get("participants", {}).values():
                if not isinstance(p, dict):
                    continue
                if p.get("session_id"):
                    # New-style: session_id already stored
                    ids.add(str(p["session_id"]))
                elif p.get("session_history"):
                    # Old-style: need fingerprint match
                    needs_match.append(p["session_history"])
        except Exception:
            pass

    if not needs_match:
        return ids

    # Build fingerprint → session_id map from all session files
    fp_map: dict[tuple, str] = {}
    for sf in SESSIONS_DIR.glob("*.json"):
        try:
            msgs = _read_json(sf)
            if not isinstance(msgs, list):
                continue
            fp = _session_fingerprint(msgs)
            if fp:
                fp_map[fp] = sf.stem
        except Exception:
            pass

    for history in needs_match:
        fp = _session_fingerprint(history)
        if fp and fp in fp_map:
            ids.add(fp_map[fp])

    return ids


def _active_session_ids() -> set[str]:
    """Session IDs that are currently running (web chat or kanban workers)."""
    ids: set[str] = set()
    # Web chat sessions running in this server process
    for sid, data in _chat_sessions.items():
        if data.get("running"):
            ids.add(sid)
    # Kanban workers whose cache reports queued/running
    if KANBAN_DIR.exists():
        for cache_file in KANBAN_DIR.glob("*/workers/*.json"):
            if ".payload." in cache_file.name:
                continue
            try:
                d = _read_json(cache_file)
                if isinstance(d, dict) and d.get("status") in ("queued", "running") and d.get("session_id"):
                    ids.add(str(d["session_id"]))
            except Exception:
                pass
    return ids


def _list_sessions() -> list[dict]:
    sub_ids    = _sub_session_ids()
    active_ids = _active_session_ids()
    sessions = []
    seen_ids: set[str] = set()
    for f in sorted(SESSIONS_DIR.glob("*.json"), reverse=True):
        data = _read_json(f)
        if not isinstance(data, list):
            continue
        # Detect __meta__ sub_agent marker written by new-style agents
        has_meta = bool(data and isinstance(data[0], dict) and data[0].get("__meta__"))
        is_sub_by_meta = has_meta and bool(data[0].get("sub_agent"))
        msgs = data[1:] if has_meta else data
        session_id = f.stem
        seen_ids.add(session_id)
        model = next((m.get("model") for m in msgs if isinstance(m, dict) and m.get("model")), "")
        created = f.stat().st_mtime
        sessions.append({
            "id":            session_id,
            "created_at":    datetime.fromtimestamp(created).isoformat(timespec="seconds"),
            "message_count": len(msgs),
            "model":         model,
            "is_sub":        is_sub_by_meta or session_id in sub_ids,
            "is_active":     session_id in active_ids,
        })
    for session_id, sess in _chat_sessions.items():
        if session_id in seen_ids:
            continue
        history = sess.get("history") or []
        sessions.insert(0, {
            "id":            session_id,
            "created_at":    datetime.now().isoformat(timespec="seconds"),
            "message_count": len(history),
            "model":         "",
            "is_sub":        False,
            "is_active":     bool(sess.get("running")),
        })
    return sessions


def _session_messages(session_id: str) -> list[dict]:
    sess = _chat_sessions.get(session_id)
    if sess and sess.get("history"):
        return list(sess.get("history") or [])
    path = SESSIONS_DIR / f"{session_id}.json"
    if not path.exists():
        return []
    data = _read_json(path)
    if not isinstance(data, list):
        return []
    if data and isinstance(data[0], dict) and data[0].get("__meta__"):
        return data[1:]
    return data


def _list_boards() -> list[dict]:
    boards = []
    if not KANBAN_DIR.exists():
        return boards
    for f in sorted(KANBAN_DIR.glob("*.json")):
        data = _read_json(f)
        if not isinstance(data, dict):
            continue
        tasks = list(data.get("tasks", {}).values())
        status_counts: dict[str, int] = {}
        for t in tasks:
            s = t.get("status", "?")
            status_counts[s] = status_counts.get(s, 0) + 1
        boards.append({
            "name":          data.get("board", f.stem),
            "task_count":    len(tasks),
            "status_counts": status_counts,
            "has_active":    any(t.get("status") not in {"done","error","cancelled"} for t in tasks),
        })
    return boards


def _elapsed_seconds(started_at: str | None) -> float | None:
    if not started_at:
        return None
    try:
        t = datetime.fromisoformat(started_at)
        return (datetime.now() - t).total_seconds()
    except Exception:
        return None


def _board_detail(board_name: str) -> dict | None:
    path = KANBAN_DIR / f"{board_name}.json"
    if not path.exists():
        return None
    data = _read_json(path)
    if not isinstance(data, dict):
        return None
    tasks = list(data.get("tasks", {}).values())
    workers_dir = KANBAN_DIR / board_name / "workers"
    for task in tasks:
        tid = task.get("id") or ""
        cache = workers_dir / f"{tid}.json"
        if cache.exists():
            worker_data = _read_json(cache)
            if isinstance(worker_data, dict):
                task["worker_output"] = worker_data.get("output") or worker_data.get("final") or ""
                task["started_at"]    = worker_data.get("started_at") or task.get("created_at")
                task["elapsed_s"]     = _elapsed_seconds(task.get("started_at"))
    return {**data, "tasks": tasks}


def _list_meetings() -> list[dict]:
    meetings = []
    if not MEETINGS_DIR.exists():
        return meetings
    for f in sorted(MEETINGS_DIR.glob("mtg_*.json"), reverse=True):
        data = _read_json(f)
        if not isinstance(data, dict):
            continue
        mid = data.get("meeting_id") or ""
        meetings.append({
            "meeting_id":        mid,
            "name":              data.get("name") or mid,
            "created_at":        data.get("created_at"),
            "closed_at":         data.get("closed_at"),
            "agenda":            data.get("agenda") or "",
            "participant_count": len(data.get("participants") or {}),
            "participants":      list((data.get("participants") or {}).keys()),
            "has_conclusion":    bool(data.get("conclusion")),
        })
    return meetings


def _meeting_detail(meeting_id: str) -> dict | None:
    path = MEETINGS_DIR / f"{meeting_id}.json"
    if not path.exists():
        return None
    return _read_json(path)


def _cost_summary() -> dict:
    rows = _read_jsonl(SESSIONS_DIR / "usage_log.jsonl")
    total_in = total_out = 0
    total_cost = 0.0
    by_model: dict[str, dict] = {}
    by_session: dict[str, dict] = {}
    for r in rows:
        model = r.get("model") or "unknown"
        in_t  = int(r.get("in") or 0)
        out_t = int(r.get("out") or 0)
        cost  = _calc_cost(model, in_t, out_t)
        sid   = r.get("session_id") or ""
        total_in += in_t; total_out += out_t; total_cost += cost
        m = by_model.setdefault(model, {"in": 0, "out": 0, "cost": 0.0, "calls": 0})
        m["in"] += in_t; m["out"] += out_t; m["cost"] += cost; m["calls"] += 1
        s = by_session.setdefault(sid, {"in": 0, "out": 0, "cost": 0.0, "model": model})
        s["in"] += in_t; s["out"] += out_t; s["cost"] += cost
    return {
        "total_in":   total_in,
        "total_out":  total_out,
        "total_cost": round(total_cost, 6),
        "by_model":   by_model,
        "by_session": by_session,
        "prices":     _PRICE,
    }


# ── Chat (web sessions) ───────────────────────────────────────────────────

class _WebStreamUI:
    """Streams agent events to a SimpleQueue for SSE delivery.
    Compatible with ConsoleUI's interface — unknown methods are silently ignored.
    """
    label   = "web"
    enabled = False

    def __init__(self, q: "queue.SimpleQueue[dict]") -> None:
        self._q = q
        self._pending_response_message = ""

    def _push(self, **kwargs: Any) -> None:
        try:
            self._q.put_nowait(kwargs)
        except Exception:
            pass

    def session_start(self, session_id: str, task_id: str) -> None:
        self._push(type="session_start", session_id=session_id)

    def model_start(self, iteration: int) -> None:
        self._push(type="iteration", i=iteration)

    def tool_start(self, name: str, args: dict) -> None:
        if name == "respond_to_user":
            self._pending_response_message = str(args.get("message") or "")
            return
        self._push(type="tool_start", name=name,
                   args=json.dumps(args, ensure_ascii=False, indent=2))

    def tool_done(self, name: str, result: str) -> None:
        if name == "respond_to_user":
            if self._pending_response_message:
                self._push(type="assistant_message", text=self._pending_response_message)
            self._pending_response_message = ""
            return
        preview = result if len(result) <= 4000 else result[:4000] + "\n[...truncated]"
        self._push(type="tool_end", name=name, result=preview)

    def tool_end(self, name: str, result: str = "") -> None:
        self.tool_done(name, result)

    def event(self, label: str, detail: str = "") -> None:
        self._push(type="event", label=label, detail=detail)

    def compact(self, reason: str = "") -> None:
        self._push(type="compact", reason=reason)

    def final_answer(self, text: str, iterations: int) -> None:
        self._push(type="final_answer", text=text, iterations=iterations)

    def saved(self, path: str) -> None:
        self._push(type="saved", path=path)

    def println(self, line: str) -> None:
        self._push(type="print", text=line)

    def stop(self) -> None:
        pass

    def __getattr__(self, name: str):
        return lambda *a, **kw: None


# {session_id: {"history": [...], "q": SimpleQueue, "running": bool}}
_chat_sessions: dict[str, dict] = {}

# Recently auto-resumed session IDs (broadcast via global SSE, cleared after read)
_recently_resumed: list[str] = []
_recently_resumed_lock = threading.Lock()

NOTIFY_DIR = SESSIONS_DIR / "kanban" / "subscriptions"


def _auto_resume_session(session_id: str, wake: dict) -> None:
    """Auto-resume an idle session when a kanban board completes."""
    sess = _chat_sessions.get(session_id)
    if sess and sess.get("running"):
        return  # already running

    # Consume the pending notification content
    try:
        from ..tools.kanban import consume_pending_notifications
        pending_msgs = consume_pending_notifications()
    except Exception:
        pending_msgs = []

    if not pending_msgs:
        board = wake.get("board", "?")
        extra = wake.get("on_complete_prompt", "")
        content = f"[kanban notification] Board '{board}' pipeline_complete."
        if extra:
            content += f"\n\nRequested follow-up: {extra}"
        pending_msgs = [{"role": "user", "content": content}]

    trigger_message = "\n\n".join(m["content"] for m in pending_msgs)

    # Load saved session history
    history = _session_messages(session_id)

    q: "queue.SimpleQueue[dict]" = queue.SimpleQueue()
    _chat_sessions[session_id] = {"history": history, "q": q, "running": True, "cancel": False}

    def _run() -> None:
        try:
            from ..agent import GeneralAgent
            ui = _WebStreamUI(q)
            agent = GeneralAgent(
                max_iterations=30,
                ui=ui,
                session_id=session_id,
                cancel_check=lambda: bool(_chat_sessions.get(session_id, {}).get("cancel")),
            )
            result = agent.run(trigger_message, history=history)
            _chat_sessions[session_id]["history"] = result.get("messages", [])
            q.put({"type": "done", "final": result.get("final", "")})
        except Exception as exc:
            q.put({"type": "error", "error": str(exc)})
        finally:
            _chat_sessions[session_id]["running"] = False

    threading.Thread(target=_run, daemon=True).start()

    with _recently_resumed_lock:
        if session_id not in _recently_resumed:
            _recently_resumed.append(session_id)


def _notification_watcher() -> None:
    """Background thread: watches for kanban wake files and auto-resumes sessions."""
    while True:
        try:
            if NOTIFY_DIR.exists():
                for wake_file in sorted(NOTIFY_DIR.glob("wake_*.json")):
                    try:
                        wake = json.loads(wake_file.read_text(encoding="utf-8"))
                        sid = wake.get("session_id", "")
                        if sid:
                            _auto_resume_session(sid, wake)
                        wake_file.unlink(missing_ok=True)
                    except Exception:
                        pass
        except Exception:
            pass
        time.sleep(2)


# Start background watcher
threading.Thread(target=_notification_watcher, daemon=True).start()


# ── API routes ────────────────────────────────────────────────────────────

FRONTEND_DIST = Path(__file__).parent / "frontend" / "dist"

# New React app's bundled JS/CSS -- check_dir=False so import doesn't fail before the
# frontend has ever been built (npm run build). Vite's default build output.
app.mount(
    "/assets",
    StaticFiles(directory=str(FRONTEND_DIST / "assets"), check_dir=False),
    name="frontend-assets",
)


@app.get("/", response_class=HTMLResponse)
async def dashboard() -> HTMLResponse:
    index = FRONTEND_DIST / "index.html"
    if index.exists():
        return HTMLResponse(index.read_text(encoding="utf-8"))
    # Frontend not built yet for this branch -- fall back to the legacy dashboard so
    # `/` always serves something rather than erroring.
    return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))


@app.get("/legacy/", response_class=HTMLResponse)
async def legacy_dashboard() -> HTMLResponse:
    return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))


@app.get("/api/overview")
async def overview() -> dict:
    sessions = _list_sessions()
    boards   = _list_boards()
    meetings = _list_meetings()
    costs    = _cost_summary()
    return {
        "session_count":      len(sessions),
        "active_board_count": sum(1 for b in boards if b["has_active"]),
        "board_count":        len(boards),
        "meeting_count":      len(meetings),
        "open_meeting_count": sum(1 for m in meetings if not m["closed_at"]),
        "total_cost":         costs["total_cost"],
        "total_in_tokens":    costs["total_in"],
        "total_out_tokens":   costs["total_out"],
        "recent_sessions":    sessions[:8],
        "active_boards":      [b for b in boards if b["has_active"]],
        "open_meetings":      [m for m in meetings if not m["closed_at"]],
        "active_talks":       [s for s in sessions if s["is_active"] and not s["is_sub"]],
        "main_sessions":      [s for s in sessions if not s["is_sub"]],
    }


# ── Sessions ──────────────────────────────────────────────────────────────

@app.get("/api/sessions")
async def list_sessions() -> list:
    usage = _usage_by_session()
    sessions = _list_sessions()
    for s in sessions:
        u = usage.get(s["id"], {})
        s["in_tokens"]  = u.get("in", 0)
        s["out_tokens"] = u.get("out", 0)
        s["cost"]       = round(u.get("cost", 0.0), 6)
    return sessions


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str) -> dict:
    msgs  = _session_messages(session_id)
    usage = _usage_by_session().get(session_id, {})
    sess = _chat_sessions.get(session_id)
    return {
        "session_id": session_id,
        "messages":   msgs,
        "in_tokens":  usage.get("in", 0),
        "out_tokens": usage.get("out", 0),
        "cost":       round(usage.get("cost", 0.0), 6),
        "model":      usage.get("model", ""),
        "is_active":  bool(sess and sess.get("running")),
    }


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str) -> dict:
    path = SESSIONS_DIR / f"{session_id}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Session not found")
    path.unlink()
    # Also clean up spill cache
    spill = SESSIONS_DIR / ".tool_cache" / session_id
    if spill.exists():
        shutil.rmtree(spill, ignore_errors=True)
    # Remove from in-memory chat sessions
    _chat_sessions.pop(session_id, None)
    return {"ok": True}


# ── Kanban ────────────────────────────────────────────────────────────────

@app.get("/api/kanban")
async def list_boards() -> list:
    return _list_boards()


@app.get("/api/kanban/{board_name}")
async def get_board(board_name: str) -> dict:
    d = _board_detail(board_name)
    if d is None:
        raise HTTPException(status_code=404, detail="Board not found")
    return d


@app.get("/api/kanban/{board_name}/tasks/{task_id}/worker")
async def get_kanban_worker(board_name: str, task_id: str) -> dict:
    d = _board_detail(board_name)
    if d is None:
        raise HTTPException(status_code=404, detail="Board not found")
    task = None
    for candidate in d.get("tasks", []):
        if candidate.get("id") == task_id:
            task = candidate
            break
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    cache_path = task.get("cache_path") or str(KANBAN_DIR / board_name / "workers" / f"{task_id}.json")
    worker_data = _read_json(Path(str(cache_path)))
    if not isinstance(worker_data, dict):
        worker_data = {}
    return {
        "board": board_name,
        "task": task,
        "cache_path": cache_path,
        "status": worker_data.get("status") or task.get("status"),
        "final": worker_data.get("final") or task.get("final") or "",
        "messages": worker_data.get("messages") or [],
        "started_at": worker_data.get("started_at") or task.get("started_at") or task.get("created_at"),
        "completed_at": worker_data.get("completed_at") or task.get("completed_at"),
        "error": worker_data.get("error") or task.get("error"),
    }


@app.delete("/api/kanban/{board_name}")
async def delete_board(board_name: str) -> dict:
    board_file = KANBAN_DIR / f"{board_name}.json"
    if not board_file.exists():
        raise HTTPException(status_code=404, detail="Board not found")
    board_file.unlink()
    board_dir = KANBAN_DIR / board_name
    if board_dir.exists():
        shutil.rmtree(board_dir, ignore_errors=True)
    return {"ok": True}


@app.post("/api/kanban/{board_name}/clear-done")
async def clear_done_kanban_tasks(board_name: str) -> dict:
    """Removes finished tasks (done/blocked/error/cancelled) from a board so the Quest
    Board doesn't accumulate forever -- kanban has no automatic expiry, this is the
    manual "clear completed" action the web UI's Quest Board button calls."""
    from ..tools.kanban import TERMINAL_STATES, _load_board, _save_board

    data = _load_board(board_name)
    tasks = data.get("tasks", {})
    remaining = {tid: t for tid, t in tasks.items() if t.get("status") not in TERMINAL_STATES}
    removed = len(tasks) - len(remaining)
    data["tasks"] = remaining
    _save_board(data, board_name)
    return {"ok": True, "removed": removed}


@app.post("/api/kanban/{board_name}/tasks/{task_id}/cancel")
async def cancel_kanban_task(board_name: str, task_id: str) -> dict:
    from ..tools.kanban import _event, _kill_pid, _load_board, _save_board

    data = _load_board(board_name)
    task = data.get("tasks", {}).get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    pid = task.get("pid")
    if pid:
        try:
            _kill_pid(int(pid))
        except Exception:
            pass
    task["status"] = "cancelled"
    task["completed_at"] = datetime.now().isoformat(timespec="seconds")
    task["error"] = "cancelled from web dashboard"
    task["updated_at"] = datetime.now().isoformat(timespec="seconds")
    cache_path = task.get("cache_path")
    if cache_path:
        try:
            cached = _read_json(Path(str(cache_path)))
            if not isinstance(cached, dict):
                cached = {}
            Path(str(cache_path)).write_text(
                json.dumps(
                    {
                        **cached,
                        "status": "cancelled",
                        "error": "cancelled from web dashboard",
                        "completed_at": task["completed_at"],
                    },
                    ensure_ascii=False,
                    indent=2,
                    default=str,
                ),
                encoding="utf-8",
            )
        except Exception:
            pass
    _event(data, "task_cancelled", task_id=task_id, pid=pid, error=task["error"])
    _save_board(data, board_name)
    return {"ok": True, "board": board_name, "task_id": task_id, "pid": pid}


# ── Meetings ──────────────────────────────────────────────────────────────

@app.get("/api/meetings")
async def list_meetings() -> list:
    return _list_meetings()


@app.get("/api/meetings/{meeting_id}")
async def get_meeting(meeting_id: str) -> dict:
    d = _meeting_detail(meeting_id)
    if d is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return d


@app.delete("/api/meetings/{meeting_id}")
async def delete_meeting(meeting_id: str) -> dict:
    path = MEETINGS_DIR / f"{meeting_id}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Meeting not found")
    path.unlink()
    return {"ok": True}


# ── Costs ─────────────────────────────────────────────────────────────────

@app.get("/api/costs")
async def costs() -> dict:
    return _cost_summary()


# ── Chat ──────────────────────────────────────────────────────────────────

@app.post("/api/shutdown")
async def shutdown_server(request: Request) -> dict:
    client_host = request.client.host if request.client else ""
    if client_host not in {"127.0.0.1", "::1", "localhost"}:
        raise HTTPException(status_code=403, detail="Shutdown is only allowed from localhost")

    # os._exit(0) below is a hard kill -- no exception, no traceback, no cleanup, and
    # uvicorn.run() is started with log_level="warning" so its own access log never
    # shows this request either. Without this print, a shutdown call here is
    # completely untraceable after the fact -- the process just vanishes. print()
    # (not the suppressed uvicorn logger) so it always shows regardless of log_level.
    print(
        f"[shutdown] /api/shutdown called by {client_host}, "
        f"user-agent={request.headers.get('user-agent', '?')!r} -- exiting in 0.25s",
        flush=True,
    )

    def _shutdown() -> None:
        import os
        time.sleep(0.25)
        os._exit(0)

    threading.Thread(target=_shutdown, daemon=True, name="web-shutdown").start()
    return {"ok": True, "message": "Server shutting down"}


@app.delete("/api/chat/{session_id}/lock")
async def force_unlock_session(session_id: str) -> dict:
    """Force-clear the 'running' flag for a stuck session."""
    sess = _chat_sessions.get(session_id)
    if sess:
        sess["running"] = False
    return {"ok": True, "session_id": session_id}


@app.post("/api/chat/{session_id}/interrupt")
async def interrupt_chat(session_id: str) -> dict:
    sess = _chat_sessions.get(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    sess["cancel"] = True
    sess["running"] = bool(sess.get("running"))
    q = sess.get("q")
    if q:
        q.put({"type": "event", "label": "interrupt", "detail": "requested"})
    return {"ok": True, "session_id": session_id, "running": sess.get("running", False)}


@app.post("/api/chat")
async def chat_send(body: dict) -> dict:
    sid     = body.get("session_id") or new_session_id()
    message = (body.get("message") or "").strip()
    model   = body.get("model") or None
    provider = body.get("provider") or None

    if not message:
        raise HTTPException(status_code=400, detail="message required")

    sess = _chat_sessions.get(sid)
    if sess and sess.get("running"):
        raise HTTPException(status_code=409, detail="session busy")

    q: "queue.SimpleQueue[dict]" = queue.SimpleQueue()
    history = (sess or {}).get("history") or (_session_messages(sid) if sid else [])
    display_history = [*history, {"role": "user", "content": message}]
    _chat_sessions[sid] = {"history": display_history, "q": q, "running": True, "cancel": False}

    def _run() -> None:
        try:
            from ..agent import GeneralAgent
            ui = _WebStreamUI(q)
            agent = GeneralAgent(
                model=model,
                provider=provider,
                max_iterations=30,
                ui=ui,
                session_id=sid,
                cancel_check=lambda: bool(_chat_sessions.get(sid, {}).get("cancel")),
            )
            result = agent.run(message, history=history)
            _chat_sessions[sid]["history"] = result.get("messages", [])
            q.put({"type": "done", "final": result.get("final", "")})
        except Exception as exc:
            q.put({"type": "error", "error": str(exc)})
        finally:
            _chat_sessions[sid]["running"] = False

    threading.Thread(target=_run, daemon=True).start()
    return {"session_id": sid, "status": "running"}


@app.get("/api/chat/{session_id}/stream")
async def chat_stream(session_id: str) -> StreamingResponse:
    """SSE stream for a running chat session. Closes when agent finishes."""
    def generate() -> Generator[str, None, None]:
        # Wait up to 30s for the session to appear
        for _ in range(60):
            if session_id in _chat_sessions:
                break
            time.sleep(0.5)

        sess = _chat_sessions.get(session_id)
        if not sess:
            yield 'data: {"type":"error","error":"session not found"}\n\n'
            return

        q = sess["q"]
        while True:
            try:
                event = q.get(timeout=60)
            except queue.Empty:
                yield 'data: {"type":"heartbeat"}\n\n'
                continue

            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

            if event.get("type") in ("done", "error"):
                break

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── Dashboard live events ─────────────────────────────────────────────────

@app.get("/api/events")
async def sse_events() -> StreamingResponse:
    def generate() -> Generator[str, None, None]:
        while True:
            try:
                boards   = _list_boards()
                meetings = _list_meetings()
                costs    = _cost_summary()
                active_board_details = []
                for b in boards:
                    if b["has_active"]:
                        d = _board_detail(b["name"])
                        if d:
                            active_board_details.append(d)
                with _recently_resumed_lock:
                    resumed = list(_recently_resumed)
                    _recently_resumed.clear()
                data = {
                    "boards":           active_board_details,
                    "meetings":         [_meeting_detail(m["meeting_id"]) for m in meetings
                                         if not m["closed_at"] and m["meeting_id"]],
                    "cost":             costs["total_cost"],
                    "resumed_sessions": resumed,
                    "active_talks":      [s for s in _list_sessions() if s["is_active"] and not s["is_sub"]],
                }
                yield f"data: {json.dumps(data)}\n\n"
            except Exception:
                yield "data: {}\n\n"
            time.sleep(3)

    return StreamingResponse(generate(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ── Staff + persona chat (agent switcher UI, chief Concierge) ────────────

@app.get("/api/staff")
async def list_staff_route() -> dict:
    from .. import persona_chat, staff as staff_api
    names = staff_api.list_staff()
    out = []
    for name in names:
        try:
            member = staff_api.load_staff(name)
            out.append({
                "name": member.name,
                "description": member.description,
                "last_proactive_at": persona_chat.last_proactive_at(name),
                "running": persona_chat.is_running(name),
            })
        except Exception:
            continue
    return {"staff": out}


@app.get("/api/staff/{name}")
async def get_staff_route(name: str) -> dict:
    from .. import staff as staff_api
    try:
        member = staff_api.load_staff(name)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Staff member not found")

    return {
        "name": member.name,
        "description": member.description,
        "frontmatter": member.frontmatter,
        "body": member.body,
        "skills": member.skill_names,
        "private_skills": staff_api.private_skill_entries(member),
        "tools": member.tool_names,
        "model": member.model,
        "provider": member.provider,
        "max_iterations": member.max_iterations,
        "memory_entries": staff_api.staff_memory_entries(member),
    }


@app.put("/api/staff/{name}")
async def update_staff_route(name: str, body: dict) -> dict:
    from .. import staff as staff_api
    description = str(body.get("description") or "")
    frontmatter = {k: v for k, v in body.items() if k not in ("name", "description", "body")}
    try:
        member = staff_api.create_staff(name, description, body.get("body") or "", overwrite=True, **frontmatter)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "name": member.name}


@app.delete("/api/staff/{name}/memory/{index}")
async def delete_staff_memory_route(name: str, index: int) -> dict:
    from .. import staff as staff_api
    try:
        member = staff_api.load_staff(name)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Staff member not found")
    if not staff_api.remove_staff_memory_at(member, index):
        raise HTTPException(status_code=404, detail="No memory entry at that index")
    return {"ok": True}


# ── Staff workspace files (agent-generated .md/.html/etc, Obsidian-vault-compatible) ──
# A staff member's workspace_path (staff/<name>/workspace/) is exactly what GeneralAgent's
# file tools write into for that member (see runner wiring in persona_chat.py/subprocess_worker.py)
# -- it's a plain folder of files, so it already works as-is if opened directly as an
# Obsidian vault. These routes just expose it for browsing/preview in the UI.

_TEXT_PREVIEW_EXTENSIONS = {".md", ".txt", ".json", ".csv", ".py", ".js", ".ts", ".css", ".yml", ".yaml"}
MAX_PREVIEW_BYTES = 400_000


def _staff_workspace_dir(name: str) -> Path:
    from .. import staff as staff_api
    try:
        member = staff_api.load_staff(name)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Staff member not found")
    if member.workspace_path is None:
        raise HTTPException(status_code=404, detail="Staff member has no workspace")
    member.workspace_path.mkdir(parents=True, exist_ok=True)
    return member.workspace_path


def _safe_workspace_path(base: Path, rel_path: str) -> Path:
    raw = Path(rel_path)
    if raw.is_absolute() or ".." in raw.parts:
        raise HTTPException(status_code=400, detail="path must be relative and cannot contain ..")
    target = (base / raw).resolve()
    if base.resolve() not in target.parents and target != base.resolve():
        raise HTTPException(status_code=400, detail="path escapes workspace")
    return target


def _file_kind(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".md":
        return "markdown"
    if ext in (".html", ".htm"):
        return "html"
    if ext in _TEXT_PREVIEW_EXTENSIONS:
        return "text"
    return "binary"


def _build_file_tree(base: Path, current: Path) -> list[dict]:
    entries = []
    try:
        children = sorted(current.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    except OSError:
        return []
    for child in children:
        if child.name.startswith("."):
            continue
        rel = str(child.relative_to(base)).replace("\\", "/")
        if child.is_dir():
            entries.append({"name": child.name, "path": rel, "type": "dir", "children": _build_file_tree(base, child)})
        else:
            try:
                stat = child.stat()
            except OSError:
                continue
            entries.append({
                "name": child.name, "path": rel, "type": "file",
                "kind": _file_kind(child), "size": stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
            })
    return entries


@app.get("/api/staff/{name}/files")
async def staff_files_route(name: str) -> dict:
    base = _staff_workspace_dir(name)
    return {"staff": name, "root": str(base), "tree": _build_file_tree(base, base)}


@app.get("/api/staff/{name}/files/content")
async def staff_file_content_route(name: str, path: str) -> dict:
    base = _staff_workspace_dir(name)
    target = _safe_workspace_path(base, path)
    if not target.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    kind = _file_kind(target)
    size = target.stat().st_size
    if kind == "binary" or size > MAX_PREVIEW_BYTES:
        return {"path": path, "kind": kind, "size": size, "content": None, "truncated": size > MAX_PREVIEW_BYTES}
    content = target.read_text(encoding="utf-8", errors="replace")
    return {"path": path, "kind": kind, "size": size, "content": content, "truncated": False}


@app.post("/api/staff/{name}/files/open")
async def staff_files_open_route(name: str, path: str = "") -> dict:
    """Open a staff member's workspace (or a subfolder of it) in the OS file explorer
    (Explorer on Windows, Finder on Mac). Only meaningful when the server runs on the
    same machine as the browser -- fine for this app's local personal-tool deployment,
    not something to expose remotely."""
    from ..platform_utils import open_in_file_explorer

    base = _staff_workspace_dir(name)
    target = _safe_workspace_path(base, path) if path else base
    if not target.exists():
        raise HTTPException(status_code=404, detail="Path not found")
    folder = target if target.is_dir() else target.parent
    try:
        open_in_file_explorer(folder)
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Failed to open: {exc}")
    return {"ok": True, "path": str(folder)}


async def _persona_chat_response(staff_name: str, message: str, live_id: str | None) -> dict:
    from .. import persona_chat
    if not message.strip():
        raise HTTPException(status_code=400, detail="message required")
    try:
        # send_or_inject() blocks on the LLM/tool loop for the whole turn when it
        # actually runs one -- run it in the threadpool instead of awaiting it
        # directly, otherwise it'd hog the single asyncio event loop for the turn's
        # entire duration and the live-progress polling route below could never
        # actually be served concurrently. (The "injected" branch is fast -- a file
        # append -- but routing both branches through the same call keeps this simple.)
        result = await run_in_threadpool(persona_chat.send_or_inject, staff_name, message, live_id=live_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Staff member not found")
    return {"staff": staff_name, **result}


def _persona_chat_history(staff_name: str) -> dict:
    from .. import persona_chat
    return {"staff": staff_name, "messages": persona_chat.load_working_history(staff_name)}


def _persona_chat_live(live_id: str) -> dict:
    from .. import persona_chat
    path = persona_chat.live_chat_path(live_id)
    if not path.exists():
        return {"status": "pending", "messages": []}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        # Turn just finished and send_message()'s finally block deleted the file (or
        # a write was mid-flight) between the exists() check and the read -- treat it
        # the same as "nothing to show yet", the frontend's own refresh() picks up the
        # real result once the POST resolves.
        return {"status": "pending", "messages": []}


def _persona_chat_running(staff_name: str) -> dict:
    from .. import persona_chat
    payload = persona_chat.running_turn(staff_name) or {"status": "running", "messages": []}
    return {"running": persona_chat.is_running(staff_name), **payload}


@app.post("/api/staff/{name}/chat")
async def staff_chat_route(name: str, body: dict) -> dict:
    return await _persona_chat_response(name, str(body.get("message") or ""), body.get("live_id"))


@app.get("/api/staff/{name}/chat/history")
async def staff_chat_history_route(name: str) -> dict:
    return _persona_chat_history(name)


@app.get("/api/staff/{name}/chat/live/{live_id}")
async def staff_chat_live_route(name: str, live_id: str) -> dict:
    return _persona_chat_live(live_id)


@app.get("/api/staff/{name}/chat/running")
async def staff_chat_running_route(name: str) -> dict:
    return _persona_chat_running(name)


@app.post("/api/staff/{name}/chat/cancel")
async def staff_chat_cancel_route(name: str) -> dict:
    from .. import persona_chat
    persona_chat.request_cancel(name)
    return {"ok": True}


@app.post("/api/chief/chat")
async def chief_chat_route(body: dict) -> dict:
    from .. import persona_chat
    persona_chat.ensure_chief_staff()
    return await _persona_chat_response(persona_chat.CHIEF_STAFF_NAME, str(body.get("message") or ""), body.get("live_id"))


@app.get("/api/chief/chat/history")
async def chief_chat_history_route() -> dict:
    from .. import persona_chat
    persona_chat.ensure_chief_staff()
    return _persona_chat_history(persona_chat.CHIEF_STAFF_NAME)


@app.get("/api/chief/chat/live/{live_id}")
async def chief_chat_live_route(live_id: str) -> dict:
    return _persona_chat_live(live_id)


@app.get("/api/chief/chat/running")
async def chief_chat_running_route() -> dict:
    from .. import persona_chat
    return _persona_chat_running(persona_chat.CHIEF_STAFF_NAME)


@app.post("/api/chief/chat/cancel")
async def chief_chat_cancel_route() -> dict:
    from .. import persona_chat
    persona_chat.request_cancel(persona_chat.CHIEF_STAFF_NAME)
    return {"ok": True}


@app.get("/api/schedules")
async def list_schedules_route() -> dict:
    from .. import schedules as schedules_api
    return {"schedules": schedules_api.all_schedules_across_staff()}


@app.post("/api/schedules/{name}/{schedule_id}/cancel")
async def cancel_schedule_route(name: str, schedule_id: str) -> dict:
    from .. import schedules as schedules_api
    from .. import staff as staff_api
    try:
        member = staff_api.load_staff(name)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Staff member not found")
    found = schedules_api.cancel_schedule(member, schedule_id)
    if not found:
        raise HTTPException(status_code=404, detail="Schedule not found or already inactive")
    return {"ok": True}


@app.delete("/api/schedules/{name}/{schedule_id}")
async def delete_schedule_route(name: str, schedule_id: str) -> dict:
    from .. import schedules as schedules_api
    from .. import staff as staff_api
    try:
        member = staff_api.load_staff(name)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Staff member not found")
    found = schedules_api.delete_schedule(member, schedule_id)
    if not found:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return {"ok": True}


# ── Browser profile setup (one-time, from the UI instead of a CLI flag) ────
# login_session() blocks until the user closes the Chrome window it opens, and
# setup_profile() does file/sqlite copying that can take a few seconds for a large
# profile -- both run in a background thread so the HTTP request returns immediately;
# the frontend polls _browser_action_state via GET to know when it's done.

_browser_action_state: dict[str, Any] = {"kind": None, "status": "idle", "message": ""}
_browser_action_lock = threading.Lock()


def _run_browser_action(kind: str, fn) -> None:
    try:
        fn()
        with _browser_action_lock:
            _browser_action_state.update(kind=kind, status="done", message="")
    except Exception as exc:
        with _browser_action_lock:
            _browser_action_state.update(kind=kind, status="error", message=str(exc))


@app.get("/api/browser/status")
async def browser_status_route() -> dict:
    with _browser_action_lock:
        return dict(_browser_action_state)


@app.post("/api/browser/login")
async def browser_login_route() -> dict:
    """Opens a real, visible Chrome window under the agent's own dedicated profile
    (not the user's regular Chrome) for manual login -- the safer of the two setup
    paths since it never touches the user's real browsing/cookie data, and what
    gets logged in is exactly what the user chooses to log in during that window."""
    from .. import browser_profile
    with _browser_action_lock:
        if _browser_action_state["status"] == "running":
            raise HTTPException(status_code=409, detail="A browser setup action is already running")
        _browser_action_state.update(kind="login", status="running", message="")
    threading.Thread(target=_run_browser_action, args=("login", browser_profile.login_session), daemon=True).start()
    return {"ok": True, "status": "running"}


@app.post("/api/browser/setup-profile")
async def browser_setup_profile_route(body: dict | None = None) -> dict:
    """Copies the user's existing (real) Chrome profile -- all its cookies/login
    state -- into the agent's shared profile, so already-logged-in sites work without
    a fresh manual login. This hands the agent every login the user's real Chrome
    already has, so it's kept as an explicit, separate opt-in from browser_login_route
    rather than something offered as the default."""
    from .. import browser_profile
    profile_name = str((body or {}).get("profile_name") or "").strip() or None
    with _browser_action_lock:
        if _browser_action_state["status"] == "running":
            raise HTTPException(status_code=409, detail="A browser setup action is already running")
        _browser_action_state.update(kind="setup-profile", status="running", message="")
    threading.Thread(
        target=_run_browser_action, args=("setup-profile", lambda: browser_profile.setup_profile(profile_name)), daemon=True
    ).start()
    return {"ok": True, "status": "running"}


# ── Dev server launcher ───────────────────────────────────────────────────

def run(port: int = 7855, host: str = "127.0.0.1") -> None:
    import os
    import uvicorn
    from ..gc import start_gc_thread
    from ..scheduler import start_scheduler_thread
    os.environ["AGENT_PARENT_PID"] = str(os.getpid())
    os.environ["AGENT_KILL_CHILDREN_ON_PARENT_EXIT"] = "1"
    start_scheduler_thread()
    start_gc_thread()
    print(f"  Agent Dashboard → http://{host}:{port}")
    uvicorn.run(app, host=host, port=port, log_level="warning")
