"""Refresh-token cookie. The raw token is never put in JSON."""

from fastapi import Response

from app.config import Settings
from app.domain import REFRESH_COOKIE, REFRESH_COOKIE_PATH


def _cookie_scope(settings: Settings) -> tuple[str, bool]:
    """A secure cookie has to be cross-site so the Vercel page can reach Render."""
    if settings.cookie_secure:
        return "none", True
    return "lax", False


def set_refresh_cookie(response: Response, raw_token: str, settings: Settings) -> None:
    """Store a rotating refresh token in an httpOnly cookie."""
    same_site, partitioned = _cookie_scope(settings)
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=raw_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=same_site,
        partitioned=partitioned,
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        path=REFRESH_COOKIE_PATH,
    )


def clear_refresh_cookie(response: Response, settings: Settings) -> None:
    """Remove the refresh cookie."""
    same_site, partitioned = _cookie_scope(settings)
    response.delete_cookie(
        key=REFRESH_COOKIE,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=same_site,
        partitioned=partitioned,
    )
