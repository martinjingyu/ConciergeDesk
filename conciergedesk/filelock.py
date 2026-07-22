"""Generic cross-process file lock -- extracted from persona_chat.py's original
_ChatLock (which protected working_history.json) so schedules.py can protect
schedules.json against the same class of race: a background thread/process and a live
chat turn both doing read-modify-write on the same JSON file at once.

A lock file older than the timeout is treated as abandoned (crashed holder) and
reclaimed rather than deadlocking forever.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

LOCK_TIMEOUT_SECONDS = 300
LOCK_POLL_SECONDS = 0.2


class FileLock:
    def __init__(self, path: Path, *, timeout_seconds: float = LOCK_TIMEOUT_SECONDS):
        self._path = path
        self._timeout_seconds = timeout_seconds
        self._fd: int | None = None

    def __enter__(self) -> "FileLock":
        deadline = time.monotonic() + self._timeout_seconds
        while True:
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                self._fd = os.open(str(self._path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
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

    def __exit__(self, *exc: object) -> None:
        if self._fd is not None:
            os.close(self._fd)
        self._path.unlink(missing_ok=True)
