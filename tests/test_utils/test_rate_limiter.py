"""Tests for the token bucket rate limiter."""

from __future__ import annotations

import asyncio
import time

from prompt_enhancer.utils.rate_limiter import TokenBucketRateLimiter


class TestTokenBucketRateLimiter:
    """Tests for TokenBucketRateLimiter."""

    def test_available_tokens_at_capacity_on_init(self) -> None:
        """Newly created limiter should have full capacity available."""
        limiter = TokenBucketRateLimiter(rate=10.0, capacity=50)
        assert limiter.available() == 50

    def test_available_returns_int(self) -> None:
        """available() must return an integer."""
        limiter = TokenBucketRateLimiter(rate=1.0, capacity=10)
        result = limiter.available()
        assert isinstance(result, int)

    async def test_rate_limiter_blocking(self) -> None:
        """acquire() should block when no tokens available."""
        # Very slow rate: 1 token per 10 seconds, capacity=1
        limiter = TokenBucketRateLimiter(rate=0.1, capacity=1)
        # Drain the one token
        await limiter.acquire()
        assert limiter.available() == 0
        # A second acquire must block; verify it does not complete immediately
        start = time.monotonic()
        acquire_task = asyncio.create_task(limiter.acquire())
        # Give it a short time - it should NOT have completed yet because rate is 0.1/s
        await asyncio.sleep(0.05)
        assert not acquire_task.done(), "acquire should block when tokens exhausted"
        # Cancel to clean up - avoid test hanging
        acquire_task.cancel()
        try:
            await acquire_task
        except asyncio.CancelledError:
            pass
        elapsed = time.monotonic() - start
        assert elapsed < 2.0, "Test should not have waited too long"

    async def test_rate_limiter_refill(self) -> None:
        """Tokens should refill over time at the configured rate."""
        # 10 tokens per second, capacity=10; start with 0 tokens
        limiter = TokenBucketRateLimiter(rate=10.0, capacity=10)
        # Drain all tokens
        for _ in range(10):
            await limiter.acquire()
        assert limiter.available() == 0
        # Wait 0.2s at 10/s -> 2 tokens should be added
        await asyncio.sleep(0.2)
        available = limiter.available()
        # Allow some timing slack: expect at least 1 token
        assert available >= 1, f"Expected at least 1 token after 0.2s, got {available}"

    async def test_acquire_decrements_available(self) -> None:
        """Each successful acquire should reduce available count by 1."""
        limiter = TokenBucketRateLimiter(rate=100.0, capacity=5)
        assert limiter.available() == 5
        await limiter.acquire()
        assert limiter.available() == 4
        await limiter.acquire()
        assert limiter.available() == 3

    def test_default_capacity_is_50(self) -> None:
        """Default capacity for Perplexity Tier 0 is 50 RPM."""
        limiter = TokenBucketRateLimiter(rate=50 / 60)
        assert limiter.capacity == 50

    def test_custom_rate_and_capacity(self) -> None:
        """Constructor should store rate and capacity correctly."""
        limiter = TokenBucketRateLimiter(rate=2.5, capacity=20)
        assert limiter.rate == 2.5
        assert limiter.capacity == 20
