"""Periodic sweep that reclaims stale scratch data this project accumulates but never
cleans up on its own: background-job logs (tools/background.py), tool-result spillover
(agent.py's .tool_cache), orphaned AgentBrowser scratch profiles (browser_profile.py),
and orphaned persona_chat live-progress files (persona_chat.py's LIVE_CHAT_DIR).
Started once, as a daemon thread, from web/server.py's run() -- see
start_gc_thread() -- mirroring scheduler.py's poll-loop pattern, just on a much longer
interval since none of this needs minute-level freshness.

Each sweep uses a DIFFERENT safety check, because "is this actually safe to delete"
means something different for each:
- Background logs: no cross-process way to know if the job is still running (see
  tools/background.py's own docstring on this), so this leans on file age alone --
  generous enough (24h) that a still-running job's log would almost certainly have a
  much more recent mtime than that.
- Tool-cache spillover: NOT reproducible once deleted -- it's the only remaining copy
  of a tool result too large to keep in a conversation's own history, not a cache in
  the "safe to regenerate" sense. Retention here is deliberately longer (7 days) than
  the other two for that reason.
- AgentBrowser run_<pid>/ scratch copies: the pid is literally in the directory name,
  so this is the one case with a real liveness check (same pid_alive() tools/
  background.py already exposes) -- delete on sight once the pid is confirmed dead,
  no age threshold needed at all.
- Live-chat progress files: only ever deleted by send_message()'s own finally block,
  so a process killed mid-turn (not just a turn erroring normally) leaves one
  orphaned forever, frozen at whatever content was current when it died -- and
  because it's the ONLY thing distinguishing "the current turn" from garbage
  (persona_chat.running_turn() has no other freshness signal), a stale one can
  resurface as if it were live progress on some later, unrelated turn. Same
  LOCK_TIMEOUT_SECONDS threshold running_turn() itself now uses to ignore these on
  the read side -- this just makes the ignored ones actually go away instead of
  sitting there forever for every future read to filter past.
- Dead schedules: unlike the others here, this isn't scratch/cache data -- it's a
  real record (schedules.py's staff/<name>/schedules.json) a person or an agent
  explicitly created. Only entries that are BOTH inactive (can never fire again
  on their own -- see schedules.prune_dead_schedules) AND have been that way for a
  while are removed, so a schedule cancelled a minute ago and possibly about to be
  reconsidered isn't yanked out from under anyone.
"""
from __future__ import annotations

import shutil
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

from .filelock import LOCK_TIMEOUT_SECONDS
from .paths import PROJECT_ROOT, SESSIONS_DIR

POLL_INTERVAL_SECONDS = 6 * 60 * 60  # 6 hours -- see module docstring, no need for finer granularity

BACKGROUND_LOG_MAX_AGE = timedelta(hours=24)
BACKGROUND_NOTIFY_MAX_AGE = timedelta(days=7)
TOOL_CACHE_MAX_AGE = timedelta(days=7)
LIVE_CHAT_MAX_AGE = timedelta(seconds=LOCK_TIMEOUT_SECONDS)
DEAD_SCHEDULE_MAX_AGE = timedelta(days=14)

_IGNORED_DIR_NAMES = {".git", "node_modules", "__pycache__", ".agentbrowser"}


def _older_than(path: Path, max_age: timedelta) -> bool:
    try:
        mtime = datetime.fromtimestamp(path.stat().st_mtime)
    except OSError:
        return False
    return datetime.now() - mtime > max_age


def _cleanup_background_logs() -> int:
    """.background_<job_id>.log files are written into whatever workdir the command
    ran in (see tools/background.py's run_with_settle), not one central directory --
    so this walks the whole project rather than a fixed path. Excludes sessions/ and
    .agentbrowser/ (neither ever contains these) purely to keep the walk cheap."""
    removed = 0
    for path in PROJECT_ROOT.rglob(".background_*.log"):
        if any(part in _IGNORED_DIR_NAMES for part in path.parts):
            continue
        if _older_than(path, BACKGROUND_LOG_MAX_AGE):
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
    return removed


def _cleanup_background_notify() -> int:
    """Orphaned pending_<job_id>.json completion notices -- normally consumed (and
    deleted) within one turn by consume_pending_background_notifications(), but leak
    if the session that started the job is never resumed. Small metadata files, no
    real content loss, so a generous age threshold is just extra caution."""
    notify_dir = SESSIONS_DIR / ".background_notify"
    if not notify_dir.exists():
        return 0
    removed = 0
    for path in notify_dir.glob("pending_*.json"):
        if _older_than(path, BACKGROUND_NOTIFY_MAX_AGE):
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
    return removed


def _cleanup_tool_cache() -> int:
    """sessions/.tool_cache/<session_id>/ -- explicit cleanup already exists for
    ephemeral/deleted sessions (ephemeral_staff.py, web/server.py's delete_session);
    this catches the remaining case, a persistent session whose spillover just sits
    there forever. Age is judged by the newest file in the directory, not the
    directory's own mtime (which can be stale even while files keep getting added)."""
    tool_cache_dir = SESSIONS_DIR / ".tool_cache"
    if not tool_cache_dir.exists():
        return 0
    removed = 0
    for session_dir in tool_cache_dir.iterdir():
        if not session_dir.is_dir():
            continue
        files = list(session_dir.iterdir())
        newest_mtime = max((f.stat().st_mtime for f in files if f.is_file()), default=None)
        if newest_mtime is None:
            # Empty directory -- nothing to preserve, safe regardless of age.
            shutil.rmtree(session_dir, ignore_errors=True)
            removed += 1
            continue
        if datetime.now() - datetime.fromtimestamp(newest_mtime) > TOOL_CACHE_MAX_AGE:
            shutil.rmtree(session_dir, ignore_errors=True)
            removed += 1
    return removed


def _cleanup_browser_profiles() -> int:
    """.agentbrowser/profiles/run_<pid>/ scratch copies -- cleaned up on normal exit
    by browser_profile.cleanup_run_profile(), but leak if the process is killed or
    crashes first. Never touches profiles/shared/ (the one real profile) -- only
    slots literally named run_<pid>, same guard cleanup_run_profile() itself uses."""
    from .browser_profile import PROFILES_DIR
    from .tools.background import pid_alive

    if not PROFILES_DIR.exists():
        return 0
    removed = 0
    for slot in PROFILES_DIR.iterdir():
        if not slot.is_dir() or not slot.name.startswith("run_"):
            continue
        pid_part = slot.name[len("run_"):]
        if not pid_part.isdigit():
            continue
        if not pid_alive(int(pid_part)):
            shutil.rmtree(slot, ignore_errors=True)
            removed += 1
    return removed


def _cleanup_live_chat() -> int:
    """persona_chat.py's LIVE_CHAT_DIR -- see module docstring. Straight age check,
    same threshold running_turn() already uses to ignore these on the read side."""
    from .persona_chat import LIVE_CHAT_DIR

    if not LIVE_CHAT_DIR.exists():
        return 0
    removed = 0
    for path in LIVE_CHAT_DIR.glob("*.json"):
        if _older_than(path, LIVE_CHAT_MAX_AGE):
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
    return removed


def _cleanup_dead_schedules() -> int:
    """staff/<name>/schedules.json -- see module docstring. Walks every staff member,
    not a fixed path, same reasoning as _cleanup_background_logs."""
    from . import schedules as schedules_api
    from . import staff as staff_api

    removed = 0
    for name in staff_api.list_staff():
        try:
            member = staff_api.load_staff(name)
        except FileNotFoundError:
            continue
        removed += schedules_api.prune_dead_schedules(member, older_than=DEAD_SCHEDULE_MAX_AGE)
    return removed


def run_gc_sweep() -> dict[str, int]:
    """Runs all six cleanups, each isolated -- one failing must never block the
    others (same reasoning as scheduler._poll_once's per-staff isolation)."""
    results: dict[str, int] = {}
    for name, fn in (
        ("background_logs", _cleanup_background_logs),
        ("background_notify", _cleanup_background_notify),
        ("tool_cache", _cleanup_tool_cache),
        ("browser_profiles", _cleanup_browser_profiles),
        ("live_chat", _cleanup_live_chat),
        ("dead_schedules", _cleanup_dead_schedules),
    ):
        try:
            results[name] = fn()
        except Exception as exc:
            print(f"[gc] {name} sweep failed: {exc}", file=sys.stderr)
            results[name] = 0
    return results


def _loop() -> None:
    while True:
        try:
            results = run_gc_sweep()
            if any(results.values()):
                print(f"[gc] sweep removed: {results}")
        except Exception as exc:
            print(f"[gc] sweep failed: {exc}", file=sys.stderr)
        time.sleep(POLL_INTERVAL_SECONDS)


def start_gc_thread() -> None:
    threading.Thread(target=_loop, daemon=True, name="gc-sweeper").start()
