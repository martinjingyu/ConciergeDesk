"""FileLock's staleness-reclaim behavior, and the heartbeat that keeps a genuinely
long-held lock from being mistaken for an abandoned one -- see filelock.py's
_start_heartbeat docstring for the bug this guards against (a slow multi-tool-call
turn's lock getting stolen out from under it by a second concurrent request).
"""
from __future__ import annotations

import os
import threading
import time

from conciergedesk.filelock import FileLock


def test_stale_lock_with_no_heartbeat_is_reclaimed(tmp_path):
    lock_path = tmp_path / "test.lock"
    lock_path.write_text("", encoding="utf-8")
    old_time = time.time() - 10
    os.utime(lock_path, (old_time, old_time))

    # timeout_seconds=1 -- the file above is already "stale" relative to this, so
    # acquiring must reclaim it immediately rather than waiting out the full timeout.
    started = time.monotonic()
    with FileLock(lock_path, timeout_seconds=1):
        pass
    assert time.monotonic() - started < 1


def test_heartbeat_keeps_a_slow_holder_from_being_reclaimed(tmp_path):
    """The exact bug this fixes: previously the lock file's mtime was only ever
    written once, at acquisition -- a holder doing genuinely slow work (not dead,
    just slow) would look abandoned to a second concurrent acquire attempt once
    enough real time passed, and get its lock stolen out from under it."""
    lock_path = tmp_path / "test.lock"
    timeout = 0.4  # heartbeat interval = timeout/4 = 0.1s
    second_acquired_at: list[float] = []

    def hold_for_a_while() -> None:
        with FileLock(lock_path, timeout_seconds=timeout):
            # Held well past `timeout` -- without the heartbeat, a second acquire
            # attempt partway through this sleep would see a stale mtime and steal it.
            time.sleep(timeout * 3)

    holder = threading.Thread(target=hold_for_a_while)
    holder.start()
    time.sleep(timeout * 0.5)  # let the holder actually acquire first

    def try_second_acquire() -> None:
        with FileLock(lock_path, timeout_seconds=timeout * 10):
            second_acquired_at.append(time.monotonic())

    second = threading.Thread(target=try_second_acquire)
    start = time.monotonic()
    second.start()
    second.join(timeout=timeout * 10)
    holder.join(timeout=timeout * 10)

    assert second_acquired_at, "second acquirer never got the lock"
    # It must have waited for the FIRST holder to actually finish (timeout*3 total
    # hold time), not snuck in early because the lock looked abandoned partway through.
    # 0.7 rather than a tighter margin -- pure timing, under load (full suite, CI)
    # thread scheduling jitter can eat a chunk of the margin without the underlying
    # behavior (waited instead of stealing) actually being wrong.
    assert second_acquired_at[0] - start >= timeout * 3 * 0.7


def test_lock_file_removed_after_release(tmp_path):
    lock_path = tmp_path / "test.lock"
    with FileLock(lock_path):
        assert lock_path.exists()
    assert not lock_path.exists()
