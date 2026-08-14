"""LLMClient's cancel_check plumbing through _with_retry/_codex_retry -- the fix for
a cancel button not taking effect until a retry's full backoff sleep (up to 60s) or
even the underlying request's own timeout (up to 600s) finally elapsed. See
filelock.py's heartbeat fix and persona_chat.py's request_cancel() for the related
pieces of this same "a turn stuck retrying looked abandoned/uncancelable" story.
"""
from __future__ import annotations

import time

import pytest

from conciergedesk.llm import Cancelled, LLMClient


def test_with_retry_stops_immediately_once_cancelled():
    calls = {"n": 0}
    cancel_after = 1

    def cancel_check() -> bool:
        return calls["n"] >= cancel_after

    def flaky() -> None:
        calls["n"] += 1
        raise TimeoutError("simulated transient failure")

    client = LLMClient(model="deepseek-v4-flash", provider="deepseek", cancel_check=cancel_check)
    # Backoff between attempt 0 and 1 would normally be ~5-8s -- if cancellation
    # didn't interrupt it, this test would take that long instead of near-instant.
    started = time.monotonic()
    with pytest.raises(Cancelled):
        client._with_retry(flaky)
    elapsed = time.monotonic() - started

    assert calls["n"] == 1  # never got to a second attempt
    assert elapsed < 2


def test_with_retry_succeeds_normally_when_never_cancelled():
    client = LLMClient(model="deepseek-v4-flash", provider="deepseek", cancel_check=lambda: False)
    assert client._with_retry(lambda: "ok") == "ok"


def test_sleep_cancellable_returns_early_on_cancel():
    calls = {"n": 0}

    def cancel_check() -> bool:
        calls["n"] += 1
        return calls["n"] > 2  # flips true after a couple of checks

    client = LLMClient(cancel_check=cancel_check)
    started = time.monotonic()
    with pytest.raises(Cancelled):
        client._sleep_cancellable(30)
    assert time.monotonic() - started < 2
