"""Token bucket rate limiter for controlling API request rate.

Implements a token bucket algorithm supporting Perplexity's Tier 0 limit
of 50 requests per minute.
"""

from __future__ import annotations

import asyncio
import time


class TokenBucketRateLimiter:
    """Thread-safe async token bucket rate limiter.

    Tokens are added at ``rate`` tokens/second up to ``capacity``.
    Each call to :meth:`acquire` consumes one token.  If no tokens are
    available the coroutine suspends until one becomes available.

    Args:
        rate: Token refill rate in tokens per second.
        capacity: Maximum bucket size (default 50 for Perplexity Tier 0).
    """

    # Default capacity matches Perplexity Tier 0: 50 requests/minute
    _DEFAULT_CAPACITY = 50

    def __init__(self, rate: float, capacity: int = _DEFAULT_CAPACITY) -> None:
        self.rate = rate
        self.capacity = capacity
        # Start full
        self._tokens: float = float(capacity)
        self._last_refill: float = time.monotonic()
        self._lock = asyncio.Lock()

    def _refill(self) -> None:
        """Refill tokens based on elapsed time since last refill (no lock needed inside lock)."""
        now = time.monotonic()
        elapsed = now - self._last_refill
        added = elapsed * self.rate
        self._tokens = min(float(self.capacity), self._tokens + added)
        self._last_refill = now

    def available(self) -> int:
        """Return the number of whole tokens currently available.

        Returns:
            Integer count of available tokens (floor of current bucket level).
        """
        self._refill()
        return int(self._tokens)

    async def acquire(self) -> None:
        """Acquire one token, waiting if necessary.

        Suspends the calling coroutine until a token becomes available,
        then consumes one token.
        """
        while True:
            async with self._lock:
                self._refill()
                if self._tokens >= 1.0:
                    self._tokens -= 1.0
                    return
                # Calculate how long until next token available
                wait_time = (1.0 - self._tokens) / self.rate

            # Release lock while sleeping to allow other coroutines to progress
            await asyncio.sleep(wait_time)
