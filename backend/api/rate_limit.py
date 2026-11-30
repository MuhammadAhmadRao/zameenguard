"""Per-user sliding-window in-memory rate limiter for abuse protection."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque

from .errors import ApiError


class SlidingWindowRateLimiter:
    """Async-safe per-user 60-second sliding-window request limiter."""

    def __init__(self, max_requests_per_minute: int) -> None:
        self._limit = max(1, max_requests_per_minute)
        self._window_seconds = 60.0
        self._lock = asyncio.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def check_and_record(self, user_id: str) -> None:
        """Raise ApiError(429) if the caller exceeded the per-minute request cap."""
        now = time.monotonic()
        cutoff = now - self._window_seconds
        async with self._lock:
            timestamps = self._hits[user_id]
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()
            if len(timestamps) >= self._limit:
                raise ApiError(
                    status_code=429,
                    code="RATE_LIMIT_EXCEEDED",
                    message="Too many requests. Please wait before retrying.",
                    details={"limit_per_minute": self._limit},
                )
            timestamps.append(now)

