"""Async request pacing (PRD section 14).

Reuses the RateLimitConfig model from Stage B (app/core/config.py).
Controlled delays + bounded concurrency; no aggressive rotation.
"""
from __future__ import annotations

import asyncio
import random
from time import monotonic

from app.core.config import RateLimitConfig


class RateLimiter:
    """Enforces a random delay in [min, max] between paced calls, with bounded concurrency."""

    def __init__(self, config: RateLimitConfig) -> None:
        self._min = config.min_delay_seconds
        self._max = max(config.max_delay_seconds, config.min_delay_seconds)
        self._concurrency = max(1, config.concurrency)
        self._semaphore = asyncio.Semaphore(self._concurrency)
        self._last_call_at = 0.0

    async def wait(self) -> None:
        """Sleep enough that this call lands after `last_call_at + delay`."""
        async with self._semaphore:
            delay = random.uniform(self._min, self._max)
            now = monotonic()
            wait_for = (self._last_call_at + delay) - now
            if wait_for > 0:
                await asyncio.sleep(wait_for)
            self._last_call_at = monotonic()