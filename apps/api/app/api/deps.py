"""Shared route dependencies."""

import re
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_session
from app.errors import ForbiddenError, UnauthorizedError
from app.models import User
from app.repositories.controls import ControlsRepository
from app.repositories.users import UserRepository
from app.security.tokens import decode_access_token
from app.services.roles import user_is_owner

DbSession = Annotated[AsyncSession, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
_REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
_SEEN_EVERY = timedelta(minutes=5)


async def get_current_user(
    request: Request,
    session: DbSession,
    settings: SettingsDep,
) -> User:
    """Return the signed-in account, or refuse the request."""
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise UnauthorizedError("Sign in to continue.")
    user_id = decode_access_token(token.strip(), settings)
    user = await UserRepository(session).get_active_by_id(user_id)
    if user is None:
        raise UnauthorizedError("Sign in again.")
    if user.suspended_at is not None:
        raise UnauthorizedError("This account is paused.")
    configured = settings.owner_email.strip().casefold()
    if configured and str(user.email).casefold() == configured and not user.is_owner:
        user.is_owner = True
    controls = await ControlsRepository(session).get_or_create(settings)
    if controls.emergency_lock and not user_is_owner(user, settings):
        raise UnauthorizedError("Sign-in is temporarily unavailable.")
    seen = user.last_seen_at
    if seen is not None and seen.tzinfo is None:
        seen = seen.replace(tzinfo=UTC)
    now = datetime.now(UTC)
    if seen is None or now - seen >= _SEEN_EVERY:
        user.last_seen_at = now
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def reject_foreign_origin(request: Request, settings: SettingsDep) -> None:
    """Refuse cookie requests from a browser origin this API does not allow."""
    origin = request.headers.get("origin")
    if origin is None:
        return
    if origin not in settings.cors_origin_list:
        raise ForbiddenError("This browser origin is not allowed.")


def request_id(value: str | None) -> str:
    """Return a safe request id, ignoring values that could break a header."""
    if value and _REQUEST_ID.fullmatch(value):
        return value
    from uuid import uuid4

    return uuid4().hex


def user_agent(request: Request) -> str | None:
    """Return a short user agent with newlines removed."""
    raw = request.headers.get("user-agent")
    if not raw:
        return None
    cleaned = raw.replace("\r", " ").replace("\n", " ").strip()
    return cleaned[:200] or None
