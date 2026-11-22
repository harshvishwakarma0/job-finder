"""Bounded retry with exponential backoff + jitter (PRD section 14).

Retries only within the configured budget, then the error propagates and
the caller stops the affected source gracefully.
"""
from __future__ import annotations

import asyncio
import logging
import random
from typing import Awaitable, Callable, TypeVar

from app.core.config import RateLimitConfig

T = TypeVar("T")

RETRYABLE_HTTP_STATUS = {408, 429, 500, 502, 503, 504}


class RetryableError(Exception):
    """Transient failure (timeout, rate limit, blocking page). Worth a bounded retry."""


class NonRetryableError(Exception):
    """Permanent failure (bad request class, source gone). Do not retry."""


async def with_bounded_retries(
    operation: Callable[[], Awaitable[T]],
    *,
    config: RateLimitConfig,
    logger: logging.Logger,
    source: str,
) -> T:
    """Run `operation` with exponential backoff. Raises after the budget is exhausted."""
    attempt = 0
    while True:
        try:
            return await operation()
        except RetryableError as exc:
            attempt += 1
            if attempt > config.max_retries:
                raise exc
            delay = config.backoff_base_seconds * (2 ** (attempt - 1)) + random.uniform(0, config.jitter_seconds)
            logger.warning("retry", {"reason": str(exc), "attempt": attempt, "source": source})
            await asyncio.sleep(delay)
        except NonRetryableError:
            raise