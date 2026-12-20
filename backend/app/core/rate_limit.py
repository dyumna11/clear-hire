import threading
import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, Request, status

from app.core.config import settings
from app.models.recruiter import Recruiter
from app.services.auth_service import get_current_recruiter


class InMemoryRateLimiter:
    """Thread-safe sliding-window rate limiter for single-instance deployments."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._last_cleanup = time.monotonic()

    def _cleanup(self, now: float, max_window: int) -> None:
        if now - self._last_cleanup < 300:
            return
        cutoff = now - max_window
        stale_keys = [k for k, dq in self._hits.items() if not dq or dq[-1] <= cutoff]
        for k in stale_keys:
            self._hits.pop(k, None)
        self._last_cleanup = now

    def check(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        if not settings.RATE_LIMIT_ENABLED:
            return True, 0
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            self._cleanup(now, max(window_seconds, 60))
            dq = self._hits[key]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= limit:
                retry_after = max(1, int(window_seconds - (now - dq[0])) + 1)
                return False, retry_after
            dq.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
            self._last_cleanup = time.monotonic()


rate_limiter = InMemoryRateLimiter()


def get_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        first_ip = forwarded_for.split(",")[0].strip()
        if first_ip:
            return first_ip
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit_by_ip(scope: str, limit: int, window_seconds: int = 60):
    def dependency(request: Request) -> None:
        key = f"{scope}:ip:{get_client_ip(request)}"
        allowed, retry_after = rate_limiter.check(key, limit, window_seconds)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again later.",
                headers={"Retry-After": str(retry_after)},
            )

    return dependency


def rate_limit_by_user(scope: str, limit: int, window_seconds: int = 60):
    def dependency(
        request: Request,
        recruiter: Recruiter = Depends(get_current_recruiter),
    ) -> None:
        key = f"{scope}:user:{recruiter.id}:ip:{get_client_ip(request)}"
        allowed, retry_after = rate_limiter.check(key, limit, window_seconds)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many AI requests. Please wait before trying again.",
                headers={"Retry-After": str(retry_after)},
            )

    return dependency
