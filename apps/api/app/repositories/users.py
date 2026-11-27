"""User queries. Every method is scoped to one account."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Session, UsageEvent, User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, user: User) -> User:
        """Insert a user and populate database defaults."""
        self._session.add(user)
        await self._session.flush()
        await self._session.refresh(user)
        return user

    async def get_active_by_id(self, user_id: uuid.UUID) -> User | None:
        """Return the account when it has not been deleted."""
        stmt = select(User).where(User.id == user_id, User.deleted_at.is_(None))
        return await self._session.scalar(stmt)

    async def get_active_by_email(self, email: str) -> User | None:
        """Return the account for this email when it has not been deleted."""
        stmt = select(User).where(User.email == email, User.deleted_at.is_(None))
        return await self._session.scalar(stmt)

    async def save(self, user: User) -> User:
        """Flush profile changes and refresh database timestamps."""
        user.updated_at = datetime.now(UTC)
        await self._session.flush()
        await self._session.refresh(user)
        return user

    async def delete_account(self, user_id: uuid.UUID) -> bool:
        """Remove the account, its sessions, and its usage rows.

        Returns:
            False when the account was already gone.
        """
        await self._session.execute(
            delete(UsageEvent).where(
                or_(
                    UsageEvent.user_id == user_id,
                    UsageEvent.session_id.in_(select(Session.id).where(Session.user_id == user_id)),
                )
            )
        )
        result = await self._session.execute(
            delete(User).where(User.id == user_id, User.deleted_at.is_(None)).returning(User.id)
        )
        return result.scalar_one_or_none() is not None
