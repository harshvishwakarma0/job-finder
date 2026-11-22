"""Rate limiter + bounded retries (PRD section 14)."""
from __future__ import annotations

import asyncio
import time

import pytest

from app.core.config import RateLimitConfig
from app.core.rate_limit import RateLimiter
from app.core.retries import NonRetryableError, RetryableError, with_bounded_retries

_logger = __import__("logging").getLogger("test")


def _config(**overrides) -> RateLimitConfig:
    base = dict(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=2, backoff_base_seconds=0.001, jitter_seconds=0.0)
    base.update(overrides)
    return RateLimitConfig(**base)


def test_retry_success_first_try():
    calls = []
    async def run():
        return await with_bounded_retries(lambda: _op(calls, fail_first=False), config=_config(), logger=_logger, source="test")

    assert asyncio.run(run()) == "ok"
    assert calls == [1]


def test_retry_then_success():
    calls = []
    async def run():
        return await with_bounded_retries(lambda: _op(calls), config=_config(), logger=_logger, source="test")

    assert asyncio.run(run()) == "ok"
    assert calls == [1, 2]  # first attempt failed, second succeeded


def test_budget_exhausted_propagates():
    calls = []
    async def run():
        return await with_bounded_retries(lambda: _op(calls, always_fail=True), config=_config(max_retries=1), logger=_logger, source="test")

    with pytest.raises(RetryableError):
        asyncio.run(run())
    assert len(calls) == 2  # 1 + 1 retry, no more


def test_non_retryable_never_retried():
    calls = []

    async def boom():
        calls.append(1)
        raise NonRetryableError("nope")

    with pytest.raises(NonRetryableError):
        asyncio.run(with_bounded_retries(boom, config=_config(), logger=_logger, source="test"))
    assert calls == [1]


def test_ratelimiter_paces_second_call():
    limiter = RateLimiter(_config(min_delay_seconds=0.06, max_delay_seconds=0.07))

    async def run():
        start = time.monotonic()
        await limiter.wait()
        t1 = time.monotonic() - start
        await limiter.wait()
        t2 = time.monotonic() - start
        return t1, t2

    first, total = asyncio.run(run())
    assert first < 0.05  # first call unblocked
    assert total >= 0.055  # second call respects the min delay


async def _op(calls: list, always_fail: bool = False, fail_first: bool = True) -> str:
    calls.append(len(calls) + 1)
    if always_fail or (fail_first and len(calls) == 1):
        raise RetryableError("transient")
    return "ok"