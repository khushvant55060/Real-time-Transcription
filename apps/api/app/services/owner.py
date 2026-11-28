"""Owner views: people, usage, activity, and the product switches."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.errors import ForbiddenError, NotFoundError, ValidationFailed
from app.models import AppControl, AuditEvent, Session, User
from app.repositories.controls import ControlsRepository
from app.repositories.refresh_tokens import RefreshTokenRepository
from app.repositories.usage import UsageBreakdown, UsageRepository
from app.repositories.users import UserRepository
from app.security.client_ip import ClientInfo
from app.security.tokens import hash_token
from app.services.audit import AuditService
from app.services.roles import is_configured_owner, user_is_owner

_SELF = "You cannot do that to your own account."
_PRIMARY = "This owner is set on the server and stays an owner."


class OwnerService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._users = UserRepository(session)
        self._controls = ControlsRepository(session)
        self._usage = UsageRepository(session)
        self._tokens = RefreshTokenRepository(session)
        self._audit = AuditService(session)

    async def people(self, query: str | None) -> list[tuple[User, int]]:
        count = func.count(Session.id).filter(Session.deleted_at.is_(None))
        stmt = (
            select(User, count)
            .outerjoin(Session, Session.user_id == User.id)
            .where(User.deleted_at.is_(None))
            .group_by(User.id)
            .order_by(User.created_at.desc())
            .limit(200)
        )
        if query:
            like = f"%{_escape(query)}%"
            stmt = stmt.where(
                or_(
                    User.email.ilike(like, escape="\\"),
                    User.display_name.ilike(like, escape="\\"),
                )
            )
        rows = (await self._session.execute(stmt)).all()
        return [(row[0], int(row[1] or 0)) for row in rows]

    async def sessions_for(self, user_id: uuid.UUID) -> list[Session]:
        person = await self._users.get_active_by_id(user_id)
        if person is None:
            raise NotFoundError("Account not found.")
        stmt = (
            select(Session)
            .where(Session.user_id == user_id, Session.deleted_at.is_(None))
            .order_by(Session.created_at.desc())
            .limit(50)
        )
        return list(await self._session.scalars(stmt))

    async def suspend(self, actor: User, user_id: uuid.UUID, info: ClientInfo) -> User:
        target = await self._require_other(actor, user_id)
        target.suspended_at = datetime.now(UTC)
        await self._tokens.revoke_all(target.id)
        await self._audit.write(
            action="suspend",
            actor=actor,
            target_type="user",
            target_id=target.id,
            ip=info.ip,
            user_agent=info.user_agent,
            detail={"email": str(target.email)},
        )
        return target

    async def unsuspend(self, actor: User, user_id: uuid.UUID, info: ClientInfo) -> User:
        target = await self._users.get_active_by_id(user_id)
        if target is None:
            raise NotFoundError("Account not found.")
        target.suspended_at = None
        await self._audit.write(
            action="unsuspend",
            actor=actor,
            target_type="user",
            target_id=target.id,
            ip=info.ip,
            user_agent=info.user_agent,
            detail={"email": str(target.email)},
        )
        return target

    async def delete_person(self, actor: User, user_id: uuid.UUID, info: ClientInfo) -> None:
        target = await self._require_other(actor, user_id)
        email = str(target.email)
        await self._audit.write(
            action="account_deleted",
            actor=actor,
            target_type="user",
            target_id=target.id,
            ip=info.ip,
            user_agent=info.user_agent,
            detail={"email": email},
        )
        removed = await self._users.delete_account(target.id)
        if not removed:
            raise NotFoundError("Account not found.")

    async def grant_owner(self, actor: User, user_id: uuid.UUID, info: ClientInfo) -> User:
        target = await self._users.get_active_by_id(user_id)
        if target is None:
            raise NotFoundError("Account not found.")
        target.is_owner = True
        await self._audit.write(
            action="owner_granted",
            actor=actor,
            target_type="user",
            target_id=target.id,
            ip=info.ip,
            user_agent=info.user_agent,
            detail={"email": str(target.email)},
        )
        return target

    async def revoke_owner(self, actor: User, user_id: uuid.UUID, info: ClientInfo) -> User:
        target = await self._users.get_active_by_id(user_id)
        if target is None:
            raise NotFoundError("Account not found.")
        if target.id == actor.id:
            raise ForbiddenError(_SELF)
        if is_configured_owner(target, self._settings):
            raise ForbiddenError(_PRIMARY)
        target.is_owner = False
        await self._audit.write(
            action="owner_revoked",
            actor=actor,
            target_type="user",
            target_id=target.id,
            ip=info.ip,
            user_agent=info.user_agent,
            detail={"email": str(target.email)},
        )
        return target

    async def usage(
        self, window: str
    ) -> tuple[UsageBreakdown, list[tuple[User | None, UsageBreakdown]]]:
        since = _since(window)
        totals = await self._usage.breakdown(since)
        grouped = await self._usage.by_user(since)
        ids = [row.user_id for row in grouped if row.user_id is not None]
        people: dict[uuid.UUID, User] = {}
        if ids:
            found = await self._session.scalars(select(User).where(User.id.in_(ids)))
            people = {row.id: row for row in found}
        listed = [
            (people.get(row.user_id) if row.user_id is not None else None, row.breakdown)
            for row in grouped
        ]
        return totals, listed

    async def activity(self) -> list[AuditEvent]:
        stmt = select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(100)
        return list(await self._session.scalars(stmt))

    async def controls(self) -> AppControl:
        return await self._controls.get_or_create(self._settings)

    async def update_controls(
        self,
        actor: User,
        changes: dict[str, Any],
        info: ClientInfo,
        *,
        keep_token: str | None,
    ) -> AppControl:
        row = await self._controls.get_or_create(self._settings)
        applied: dict[str, object] = {}
        for key, value in changes.items():
            current = getattr(row, key)
            if current != value:
                setattr(row, key, value)
                applied[key] = _jsonable(value)
        if not applied:
            return row
        locking = applied.get("emergency_lock") is True
        await self._controls.save(row)
        if locking:
            await self._tokens.revoke_except(hash_token(keep_token) if keep_token else None)
        await self._audit.write(
            action="switch_changed",
            actor=actor,
            ip=info.ip,
            user_agent=info.user_agent,
            detail={"changes": applied},
        )
        return row

    async def sign_out_others(self, actor: User, info: ClientInfo, keep_token: str | None) -> None:
        await self._tokens.revoke_except(hash_token(keep_token) if keep_token else None)
        await self._audit.write(
            action="sign_out_others",
            actor=actor,
            ip=info.ip,
            user_agent=info.user_agent,
        )

    async def _require_other(self, actor: User, user_id: uuid.UUID) -> User:
        target = await self._users.get_active_by_id(user_id)
        if target is None:
            raise NotFoundError("Account not found.")
        if target.id == actor.id:
            raise ForbiddenError(_SELF)
        if is_configured_owner(target, self._settings):
            raise ForbiddenError(_PRIMARY)
        return target


def _since(window: str) -> datetime:
    now = datetime.now(UTC)
    if window == "today":
        return now.replace(hour=0, minute=0, second=0, microsecond=0)
    if window == "7d":
        return now - timedelta(days=7)
    if window == "30d":
        return now - timedelta(days=30)
    raise ValidationFailed("Choose today, 7 days, or 30 days.")


def _jsonable(value: object) -> object:
    if isinstance(value, Decimal):
        return str(value)
    return value


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def owner_guard(user: User, settings: Settings) -> None:
    if not user_is_owner(user, settings):
        raise ForbiddenError("This page is for the owner.")
