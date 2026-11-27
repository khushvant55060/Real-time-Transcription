"""In-memory limits for sign-in, refresh, and recording tickets."""

import time
from collections import deque

from fastapi import Request

from app.config import Settings
from app.errors import RateLimitedError

_WINDOW_S = 60
_hits: dict[str, deque[float]] = {}


def reset_limits() -> None:
    """Clear counters. Tests use this so one case does not affect the next."""
    _hits.clear()


def auth_limit(request: Request, settings: Settings, account: str) -> None:
    """Limit register and login by address and by account."""
    _enforce(f"auth-ip:{_host(request)}", settings.auth_rate_per_minute)
    _enforce(f"auth-account:{account.casefold()}", settings.auth_rate_per_minute)


def refresh_limit(request: Request, settings: Settings) -> None:
    """Limit refresh calls from one address."""
    _enforce(f"refresh-ip:{_host(request)}", settings.auth_rate_per_minute)


def ticket_limit(request: Request, user_id: str, settings: Settings) -> None:
    """Limit socket tickets by address and by account."""
    _enforce(f"ticket-ip:{_host(request)}", settings.ticket_rate_per_minute)
    _enforce(f"ticket-account:{user_id}", settings.ticket_rate_per_minute)


def _host(request: Request) -> str:
    return request.client.host if request.client else "local"


def _enforce(key: str, limit: int) -> None:
    if limit <= 0 or _allowed(key, limit):
        return
    raise RateLimitedError("Too many attempts. Wait a minute and try again.")


def _allowed(key: str, limit: int) -> bool:
    now = time.monotonic()
    bucket = _hits.setdefault(key, deque())
    while bucket and now - bucket[0] > _WINDOW_S:
        bucket.popleft()
    if len(bucket) >= limit:
        return False
    bucket.append(now)
    return True
