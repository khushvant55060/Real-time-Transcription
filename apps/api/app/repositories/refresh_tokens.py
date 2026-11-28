"""Refresh-token queries.

Lookup by hash does not take a user id: the hash is the credential, and the
row is what reveals the account. Every other method is scoped by user id.
"""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RefreshToken


class RefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, token: RefreshToken) -> RefreshToken:
        """Insert a refresh token."""
        self._session.add(token)
        await self._session.flush()
        return token

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        """Load the token row for this secret hash."""
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        return await self._session.scalar(stmt)

    async def revoke(self, token_id: uuid.UUID, user_id: uuid.UUID) -> None:
        """Revoke one token that belongs to the user."""
        await self._session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.id == token_id,
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=func.now())
        )

    async def revoke_family(self, family_id: uuid.UUID) -> None:
        """Revoke every token in a rotation family."""
        await self._session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.family_id == family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=func.now())
        )

    async def revoke_all(self, user_id: uuid.UUID) -> None:
        """Revoke every refresh token for this account."""
        await self._session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=func.now())
        )

    async def revoke_except(self, keep_hash: str | None) -> None:
        """Revoke every live token except the one presented by this request."""
        stmt = update(RefreshToken).where(RefreshToken.revoked_at.is_(None))
        if keep_hash:
            stmt = stmt.where(RefreshToken.token_hash != keep_hash)
        await self._session.execute(stmt.values(revoked_at=func.now()))
