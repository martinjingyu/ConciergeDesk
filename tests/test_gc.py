from __future__ import annotations

import os
import time
from pathlib import Path

from conciergedesk import gc


def _age(path: Path, seconds_ago: float) -> None:
    stamp = time.time() - seconds_ago
    os.utime(path, (stamp, stamp))


def test_background_log_removed_only_when_old_enough(tmp_data_root):
    old_log = tmp_data_root / "staff" / "researcher" / "workspace" / ".background_abc123.log"
    old_log.parent.mkdir(parents=True)
    old_log.write_text("done")
    _age(old_log, seconds_ago=25 * 3600)

    fresh_log = tmp_data_root / "staff" / "researcher" / "workspace" / ".background_fresh1.log"
    fresh_log.write_text("still running")
    _age(fresh_log, seconds_ago=3600)

    results = gc.run_gc_sweep()

    assert results["background_logs"] == 1
    assert not old_log.exists()
    assert fresh_log.exists()


def test_background_notify_removed_only_when_old_enough(tmp_data_root):
    notify_dir = tmp_data_root / "sessions" / ".background_notify"
    notify_dir.mkdir(parents=True)
    old_pending = notify_dir / "pending_abc123.json"
    old_pending.write_text("{}")
    _age(old_pending, seconds_ago=8 * 24 * 3600)

    fresh_pending = notify_dir / "pending_fresh1.json"
    fresh_pending.write_text("{}")
    _age(fresh_pending, seconds_ago=3600)

    results = gc.run_gc_sweep()

    assert results["background_notify"] == 1
    assert not old_pending.exists()
    assert fresh_pending.exists()


def test_live_chat_orphan_removed_only_when_old_enough(tmp_data_root):
    live_chat = tmp_data_root / "sessions" / ".live_chat"
    live_chat.mkdir(parents=True)
    orphaned = live_chat / "dead-process-id.json"
    orphaned.write_text('{"staff": "chief", "status": "running", "messages": []}')
    _age(orphaned, seconds_ago=3600)  # a process killed mid-turn an hour ago

    fresh = live_chat / "current-turn-id.json"
    fresh.write_text('{"staff": "chief", "status": "running", "messages": []}')
    _age(fresh, seconds_ago=5)

    results = gc.run_gc_sweep()

    assert results["live_chat"] == 1
    assert not orphaned.exists()
    assert fresh.exists()


def test_tool_cache_removed_only_when_old_enough(tmp_data_root):
    tool_cache = tmp_data_root / "sessions" / ".tool_cache"
    old_session = tool_cache / "session_old"
    old_session.mkdir(parents=True)
    old_file = old_session / "result_0001.txt"
    old_file.write_text("stale spillover")
    _age(old_file, seconds_ago=8 * 24 * 3600)

    fresh_session = tool_cache / "session_fresh"
    fresh_session.mkdir(parents=True)
    fresh_file = fresh_session / "result_0001.txt"
    fresh_file.write_text("recent spillover")
    _age(fresh_file, seconds_ago=3600)

    results = gc.run_gc_sweep()

    assert results["tool_cache"] == 1
    assert not old_session.exists()
    assert fresh_session.exists()


def test_empty_tool_cache_session_removed_regardless_of_age(tmp_data_root):
    tool_cache = tmp_data_root / "sessions" / ".tool_cache"
    empty_session = tool_cache / "session_empty"
    empty_session.mkdir(parents=True)

    results = gc.run_gc_sweep()

    assert results["tool_cache"] == 1
    assert not empty_session.exists()


def test_browser_profile_removed_only_when_pid_dead(tmp_data_root, monkeypatch):
    import conciergedesk.tools.background as background_mod

    profiles_dir = tmp_data_root / ".agentbrowser" / "profiles"
    shared = profiles_dir / "shared"
    shared.mkdir(parents=True)
    (shared / "marker.txt").write_text("keep me")

    dead_slot = profiles_dir / "run_99999"
    dead_slot.mkdir(parents=True)

    alive_slot = profiles_dir / "run_11111"
    alive_slot.mkdir(parents=True)

    monkeypatch.setattr(
        background_mod, "pid_alive", lambda pid: pid == 11111
    )

    results = gc.run_gc_sweep()

    assert results["browser_profiles"] == 1
    assert not dead_slot.exists()
    assert alive_slot.exists()
    assert shared.exists()
    assert (shared / "marker.txt").exists()


def test_dead_schedules_pruned_via_gc_sweep(tmp_data_root):
    import json as json_mod
    from datetime import datetime, timedelta
    from conciergedesk import schedules as schedules_api, staff as staff_api

    member = staff_api.create_staff("gc-schedule-owner", "x")
    dead = schedules_api.create_schedule(member, prompt="x", run_at="2026-08-01T09:00:00")
    schedules_api.cancel_schedule(member, dead["id"])
    entries = json_mod.loads(member.schedules_path.read_text(encoding="utf-8"))
    for e in entries:
        e["created_at"] = (datetime.now() - timedelta(days=30)).isoformat(timespec="seconds")
    member.schedules_path.write_text(json_mod.dumps(entries), encoding="utf-8")

    results = gc.run_gc_sweep()

    assert results["dead_schedules"] == 1
    assert schedules_api.list_schedules(member) == []


def test_gc_sweep_isolates_failures(tmp_data_root, monkeypatch):
    """One sweep raising must not stop the others from running (mirrors
    scheduler._poll_once's per-staff isolation)."""
    def _boom() -> int:
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(gc, "_cleanup_background_logs", _boom)

    results = gc.run_gc_sweep()

    assert results["background_logs"] == 0
    assert "tool_cache" in results
    assert "browser_profiles" in results
