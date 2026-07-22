from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from .env import load_dotenv
from .platform_utils import IS_WINDOWS, hidden_subprocess_kwargs


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _write_cache(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    # Windows: retry rename with backoff to handle transient lock contention
    for attempt in range(5):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt < 4:
                time.sleep(0.1 * (attempt + 1))
                continue
            # Last resort: write directly (non-atomic but better than losing data)
            path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2, default=str),
                encoding="utf-8",
            )
            try:
                tmp.unlink(missing_ok=True)
            except Exception:
                pass
            return


def spawn_payload(payload: dict[str, Any], *, cache_path: Path, payload_path: Path, stdout_path: Path, stderr_path: Path) -> dict[str, Any]:
    """Writes the cache/payload files and launches the subprocess that will process
    `payload` (a kanban worker task or a fired schedule -- see main()'s kind dispatch).
    Shared by tools/kanban.py's _spawn_worker() and scheduler.py so the frozen-vs-dev
    command split and hidden_subprocess_kwargs() usage exist in exactly one place."""
    from .paths import PROJECT_ROOT

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    payload_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    kwargs: dict[str, Any] = hidden_subprocess_kwargs()
    # A packaged (PyInstaller) build has no separate python.exe -- sys.executable IS the
    # frozen app, which doesn't understand `-m`. Re-exec it with a marker flag instead;
    # run_agent.py's main() intercepts it and dispatches straight to subprocess_worker.
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--subprocess-worker", str(payload_path)]
    else:
        cmd = [sys.executable, "-B", "-m", "conciergedesk.subprocess_worker", str(payload_path)]
    with stdout_path.open("w", encoding="utf-8") as stdout, stderr_path.open("w", encoding="utf-8") as stderr:
        proc = subprocess.Popen(
            cmd,
            cwd=str(PROJECT_ROOT),
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=stderr,
            **kwargs,
        )
    return {
        "pid": int(proc.pid),
        "cache_path": str(cache_path),
        "payload_path": str(payload_path),
        "stdout_path": str(stdout_path),
        "stderr_path": str(stderr_path),
    }


def _process_exists(pid: int) -> bool:
    if pid <= 0:
        return False
    if IS_WINDOWS:
        import ctypes

        handle = ctypes.windll.kernel32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not handle:
            return False
        ctypes.windll.kernel32.CloseHandle(handle)
        return True
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _start_parent_monitor(cache_path: Path) -> None:
    if os.environ.get("AGENT_KILL_CHILDREN_ON_PARENT_EXIT") != "1":
        return
    try:
        parent_pid = int(os.environ.get("AGENT_PARENT_PID") or "0")
    except ValueError:
        return
    if parent_pid <= 0:
        return

    def _monitor() -> None:
        while True:
            time.sleep(2)
            if _process_exists(parent_pid):
                continue
            try:
                cached: dict[str, Any] = {}
                if cache_path.exists():
                    cached = json.loads(cache_path.read_text(encoding="utf-8"))
                    if cached.get("status") in {"completed", "error", "cancelled"}:
                        os._exit(0)
                _write_cache(
                    cache_path,
                    {
                        **cached,
                        "status": "cancelled",
                        "error": f"parent process {parent_pid} exited",
                        "completed_at": _now(),
                    },
                )
            finally:
                os._exit(130)

    threading.Thread(target=_monitor, daemon=True, name="parent-process-monitor").start()


def _run_staff_task(staff_ref: str, prompt: str, payload: dict[str, Any], cache_path: Path) -> None:
    """staff_ref (set via kanban_create_task/kanban_create_pipeline's staff_ref field):
    route the task straight through that staff member's own persistent chat instead of
    spinning up a disposable blank-history session -- a kanban-dispatched request should
    land in the exact same ongoing conversation a direct/chief-relayed chat message
    would. persona_chat.send_message() locks per-staff internally, so this safely
    serializes against a concurrent direct chat with the same staff member."""
    from . import persona_chat
    if payload.get("kind") in ("scheduled_task", "chief_broadcast"):
        # A fired schedule, or a message chief's memory-update pass decided another
        # staff should hear, is inherently a proactive, unprompted turn -- route it
        # through notify_staff() (not send_message() directly) so the village-map
        # badge's .last_proactive marker gets written, same as a kanban completion.
        final = persona_chat.notify_staff(staff_ref, prompt)
    else:
        final = persona_chat.send_message(staff_ref, prompt)
    cached = {
        "kind": payload.get("kind") or "kanban_worker",
        "status": "completed",
        "started_at": payload.get("started_at"),
        "completed_at": _now(),
        "parent_session_id": payload.get("parent_session_id"),
        "parent_task_id": payload.get("parent_task_id"),
        "user_prompt": prompt,
        "auto_compact": bool(payload.get("auto_compact", True)),
        "final": final,
        "staff_ref": staff_ref,
    }
    _write_cache(cache_path, cached)
    _auto_advance(payload)


def _run_agent(payload: dict[str, Any], cache_path: Path) -> None:
    prompt = str(payload.get("user_prompt") or "")
    staff_ref = payload.get("staff_ref")
    if not staff_ref:
        raise ValueError(
            "Kanban tasks must set staff_ref -- there is no generic non-staff worker "
            "path anymore; every task runs inside a staff member's own persistent chat."
        )
    _run_staff_task(str(staff_ref), prompt, payload, cache_path)


def _auto_advance(payload: dict[str, Any]) -> None:
    """After this worker finishes, push the kanban board forward autonomously.

    Spawns all newly-ready tasks whose parents are now done.
    If the board reaches completion (no running/ready tasks remain),
    fires any registered notifications.
    """
    board_name = payload.get("kanban_board")
    if not board_name:
        return
    try:
        from .tools.kanban import (
            _load_board, _save_board, _sync_running,
            _parents_done, _spawn_worker, READY_STATES, TERMINAL_STATES,
            fire_notifications,
        )
        data = _load_board(board_name)
        _sync_running(data)  # marks this task as completed
        runtime = {
            "session_id": payload.get("parent_session_id", ""),
            "task_id":    payload.get("parent_task_id", ""),
        }
        spawned = 0
        for task in sorted(data["tasks"].values(), key=lambda t: t.get("created_at", "")):
            if task.get("status") not in READY_STATES:
                continue
            if not _parents_done(data["tasks"], task):
                continue
            spawn_info = _spawn_worker(task, board_name, runtime)
            task.update(spawn_info)
            task["status"] = "running"
            spawned += 1
        _save_board(data, board_name)
        if spawned:
            print(f"[kanban auto-advance] board={board_name} spawned={spawned}", flush=True)

        # Check if board is now fully complete → fire subscriptions
        all_tasks = list(data.get("tasks", {}).values())
        still_active = any(
            t.get("status") not in TERMINAL_STATES and t.get("status") != "done"
            for t in all_tasks
        )
        if not still_active:
            fire_notifications(board_name, data)

    except Exception as exc:
        print(f"[kanban auto-advance] failed: {exc}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    """argv defaults to sys.argv[1:] for the normal `python -m
    conciergedesk.subprocess_worker <payload.json>` invocation used in dev. A packaged
    (PyInstaller) build has no separate python.exe to `-m` into -- sys.executable IS the
    frozen app -- so run_agent.py instead re-execs itself with a `--subprocess-worker`
    marker and calls this directly with the remaining args; see kanban.py's
    _spawn_worker() for the frozen-vs-dev command split."""
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: python -m conciergedesk.subprocess_worker <payload.json>", file=sys.stderr)
        return 2
    load_dotenv()
    payload_path = Path(argv[0]).resolve()
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    cache_path = Path(payload["cache_path"]).resolve()
    _start_parent_monitor(cache_path)

    try:
        if payload.get("kind") in ("kanban_worker", "scheduled_task", "chief_broadcast"):
            _run_agent(payload, cache_path)
        else:
            raise ValueError(f"Unknown subprocess kind: {payload.get('kind')}")
    except Exception as exc:
        # The agent's own top-level loop only retries transient API errors a couple of
        # times before re-raising (see LLMClient.chat / GeneralAgent.run). If that happens
        # here, this task cannot make further progress on its own - mark it blocked (not a
        # code bug, just "needs a human/main-agent decision") and, critically, still run
        # _auto_advance so the board gets synced and any pending notification actually
        # fires. Without this, a crash here would leave the board stuck on "running"
        # forever, since _auto_advance is normally only called from the success path.
        _write_cache(
            cache_path,
            {
                **payload,
                "status": "blocked",
                "error": f"{type(exc).__name__}: {exc}",
                "completed_at": _now(),
            },
        )
        _auto_advance(payload)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
