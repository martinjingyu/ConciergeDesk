"""Generic cross-process file lock -- extracted from persona_chat.py's original
_ChatLock (which protected working_history.json) so schedules.py can protect
schedules.json against the same class of race: a background thread/process and a live
chat turn both doing read-modify-write on the same JSON file at once.

A lock file older than the timeout is treated as abandoned (crashed holder) and
reclaimed rather than deadlocking forever.
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

LOCK_TIMEOUT_SECONDS = 300
LOCK_POLL_SECONDS = 0.2


class FileLock:
    def __init__(self, path: Path, *, timeout_seconds: float = LOCK_TIMEOUT_SECONDS):
        self._path = path
        self._timeout_seconds = timeout_seconds
        self._fd: int | None = None
        self._heartbeat_stop: threading.Event | None = None
        self._heartbeat_thread: threading.Thread | None = None

    def __enter__(self) -> "FileLock":
        deadline = time.monotonic() + self._timeout_seconds
        while True:
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                self._fd = os.open(str(self._path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                self._start_heartbeat()
                return self
            except FileExistsError:
                try:
                    if time.time() - self._path.stat().st_mtime > self._timeout_seconds:
                        self._path.unlink(missing_ok=True)
                        continue
                except OSError:
                    continue
                if time.monotonic() > deadline:
                    raise TimeoutError(f"Timed out waiting for {self._path} -- another holder may be stuck.")
                time.sleep(LOCK_POLL_SECONDS)

    def _start_heartbeat(self) -> None:
        """A lock legitimately held for a long time (a slow multi-tool-call agent
        turn, several LLM calls each retrying with backoff) must not look
        "abandoned" just because it's slow -- the mtime check above is the ONLY
        signal staleness detection has, and until now nothing ever refreshed it
        after the initial os.open(). Touching it periodically while genuinely held
        means only a holder that's actually gone (process killed, thread died) ever
        goes stale; a real crash stops this thread too, so detection still works.
        Interval is a quarter of the timeout so a slow scheduling tick or two never
        accidentally lets a heartbeat lapse past the threshold."""
        self._heartbeat_stop = threading.Event()

        def _beat() -> None:
            while not self._heartbeat_stop.wait(self._timeout_seconds / 4):
                try:
                    os.utime(self._path, None)
                except OSError:
                    return

        self._heartbeat_thread = threading.Thread(target=_beat, daemon=True, name="filelock-heartbeat")
        self._heartbeat_thread.start()

    def __exit__(self, *exc: object) -> None:
        if self._heartbeat_stop is not None:
            self._heartbeat_stop.set()
        if self._fd is not None:
            os.close(self._fd)
        self._path.unlink(missing_ok=True)
