"""Issue and consume one-time transcription tickets."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.errors import NotFoundError
from app.repositories.sessions import SessionRepository
from app.repositories.tickets import TicketRepository, new_ticket_row
from app.security.tokens import hash_token, new_refresh_token


class TicketService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._sessions = SessionRepository(session)
        self._tickets = TicketRepository(session)

    async def issue(self, user_id: uuid.UUID, session_id: uuid.UUID) -> tuple[str, int]:
        """Return a raw ticket and its lifetime. The database stores only the hash."""
        owned = await self._sessions.get(user_id, session_id)
        if owned is None or owned.deleted_at is not None:
            raise NotFoundError("Session not found.")
        raw = new_refresh_token()
        lifetime = self._settings.ws_ticket_seconds
        expires = datetime.now(UTC) + timedelta(seconds=lifetime)
        await self._tickets.add(new_ticket_row(hash_token(raw), user_id, session_id, expires))
        return raw, lifetime

    async def consume(self, raw_ticket: str) -> tuple[uuid.UUID, uuid.UUID] | None:
        """Return user and session ids, or None when the ticket is spent or expired."""
        row = await self._tickets.consume(hash_token(raw_ticket), datetime.now(UTC))
        if row is None:
            return None
        return row.user_id, row.session_id
