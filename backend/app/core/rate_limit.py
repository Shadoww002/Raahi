"""Thread-safe in-memory sliding-window rate limiter for API routes."""

from __future__ import annotations

import math
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.core.logging import get_logger

logger = get_logger("rate_limit")


class SlidingWindowRateLimiter:
    """Simple per-(scope, key) 60-second sliding-window rate limiter."""

    def __init__(self, enabled: bool = True, window_seconds: int = 60) -> None:
        self.enabled = enabled
        self.window_seconds = window_seconds
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, scope: str, key: str, limit: int) -> None:
        """Raise HTTP 429 if the caller exceeded `limit` requests within the window."""
        if not self.enabled or limit <= 0:
            return

        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket_key = (scope, key)

        with self._lock:
            q = self._hits[bucket_key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, math.ceil(q[0] + self.window_seconds - now))
                logger.warning("Rate limit exceeded for scope=%s key=%s limit=%s", scope, key, limit)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait a moment and try again.",
                    headers={"Retry-After": str(retry_after)},
                )
            q.append(now)


def extract_client_key(request: Request) -> str:
    """Determine client IP safely (respecting proxy X-Forwarded-For first hop)."""
    forwarded = request.headers.get("x-forwarded-for", "").strip()
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit_dependency(scope: str, attr_name: str):
    """Build a FastAPI dependency checking rate limits against Settings.<attr_name>."""

    def _checker(request: Request) -> None:
        limiter: SlidingWindowRateLimiter | None = getattr(request.app.state, "rate_limiter", None)
        settings = getattr(request.app.state, "settings", None)
        if limiter is None or settings is None:
            return
        limit = int(getattr(settings, attr_name, 0) or 0)
        limiter.check(scope, extract_client_key(request), limit)

    return _checker
