"""One-time transcription tickets. The raw token is never stored."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import WsTicket


class TicketRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, ticket: WsTicket) -> None:
        """Store a hashed ticket bound to one user and session."""
        self._session.add(ticket)
        await self._session.flush()

    async def consume(self, token_hash: str, now: datetime) -> WsTicket | None:
        """Mark a live ticket used. A second call returns nothing."""
        stmt = (
            update(WsTicket)
            .where(
                WsTicket.token_hash == token_hash,
                WsTicket.used_at.is_(None),
                WsTicket.expires_at > now,
            )
            .values(used_at=now)
            .returning(WsTicket)
        )
        return (await self._session.scalars(stmt)).one_or_none()


def aware(now: datetime | None = None) -> datetime:
    """Return a timezone-aware timestamp."""
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        return current.replace(tzinfo=UTC)
    return current


def new_ticket_row(
    token_hash: str,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    expires_at: datetime,
) -> WsTicket:
    """Build a ticket row. The caller supplies the hash, not the raw token."""
    return WsTicket(
        token_hash=token_hash,
        user_id=user_id,
        session_id=session_id,
        expires_at=expires_at,
    )
