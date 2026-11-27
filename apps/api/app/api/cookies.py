"""Refresh-token cookie. The raw token is never put in JSON."""

import sys
from datetime import datetime
from typing import Literal

from fastapi import Response

from app.config import Settings
from app.domain import REFRESH_COOKIE, REFRESH_COOKIE_PATH


def _cookie_scope(settings: Settings) -> tuple[Literal["lax", "none"], bool]:
    """A secure cookie has to be cross-site so the Vercel page can reach Render."""
    if settings.cookie_secure:
        return "none", True
    return "lax", False


def set_refresh_cookie(response: Response, raw_token: str, settings: Settings) -> None:
    """Store a rotating refresh token in an httpOnly cookie."""
    same_site, partitioned = _cookie_scope(settings)
    _write_cookie(
        response,
        value=raw_token,
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        same_site=same_site,
        secure=settings.cookie_secure,
        partitioned=partitioned,
    )


def clear_refresh_cookie(response: Response, settings: Settings) -> None:
    """Remove the refresh cookie."""
    same_site, partitioned = _cookie_scope(settings)
    _write_cookie(
        response,
        value="",
        max_age=0,
        expires=0,
        same_site=same_site,
        secure=settings.cookie_secure,
        partitioned=partitioned,
    )


def _write_cookie(
    response: Response,
    *,
    value: str,
    max_age: int,
    same_site: Literal["lax", "strict", "none"],
    secure: bool,
    partitioned: bool,
    expires: datetime | str | int | None = None,
) -> None:
    """Write the cookie. Python 3.12 cannot mark it partitioned on its own."""
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=value,
        max_age=max_age,
        expires=expires,
        path=REFRESH_COOKIE_PATH,
        secure=secure,
        httponly=True,
        samesite=same_site,
        partitioned=partitioned and sys.version_info >= (3, 14),
    )
    if partitioned and sys.version_info < (3, 14):
        header, cookie = response.raw_headers[-1]
        if b"partitioned" not in cookie.lower():
            response.raw_headers[-1] = (header, cookie + b"; Partitioned")
