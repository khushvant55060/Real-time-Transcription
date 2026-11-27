"""Refresh-token cookie. The raw token is never put in JSON."""

from fastapi import Response

from app.config import Settings
from app.domain import REFRESH_COOKIE, REFRESH_COOKIE_PATH


def set_refresh_cookie(response: Response, raw_token: str, settings: Settings) -> None:
    """Store a rotating refresh token in an httpOnly cookie."""
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=raw_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        path=REFRESH_COOKIE_PATH,
    )


def clear_refresh_cookie(response: Response, settings: Settings) -> None:
    """Remove the refresh cookie."""
    response.delete_cookie(
        key=REFRESH_COOKIE,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )
