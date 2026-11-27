"""Phrase writes. original_text is set only on insert."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Session, TranscriptSegment


class SegmentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_final(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        *,
        text: str,
        start_ms: int,
        end_ms: int,
        language: str,
    ) -> TranscriptSegment | None:
        """Insert the next final phrase for an owned session. A replay returns the existing row."""
        owner = await self._lock_session(user_id, session_id)
        if owner is None:
            return None
        next_seq = await self._next_seq(session_id)
        row = TranscriptSegment(
            session_id=session_id,
            seq=next_seq,
            start_ms=start_ms,
            end_ms=end_ms,
            original_text=text,
            language=language,
            is_final=True,
            version=1,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def edit(
        self,
        user_id: uuid.UUID,
        segment_id: uuid.UUID,
        version: int,
        text: str,
        language: str,
    ) -> TranscriptSegment | None:
        """Replace edited text when the version still matches. original_text stays."""
        now = datetime.now(UTC)
        stmt = (
            update(TranscriptSegment)
            .where(
                TranscriptSegment.id == segment_id,
                TranscriptSegment.version == version,
                TranscriptSegment.session_id.in_(self._owned_ids(user_id)),
            )
            .values(
                edited_text=text,
                edited_at=now,
                language=language,
                version=TranscriptSegment.version + 1,
            )
            .returning(TranscriptSegment)
        )
        return (await self._session.scalars(stmt)).one_or_none()

    async def revert(
        self, user_id: uuid.UUID, segment_id: uuid.UUID, version: int, language: str
    ) -> TranscriptSegment | None:
        """Clear edited text when the version still matches."""
        stmt = (
            update(TranscriptSegment)
            .where(
                TranscriptSegment.id == segment_id,
                TranscriptSegment.version == version,
                TranscriptSegment.session_id.in_(self._owned_ids(user_id)),
            )
            .values(
                edited_text=None,
                edited_at=None,
                language=language,
                version=TranscriptSegment.version + 1,
            )
            .returning(TranscriptSegment)
        )
        return (await self._session.scalars(stmt)).one_or_none()

    async def get_for_user(
        self, user_id: uuid.UUID, segment_id: uuid.UUID
    ) -> TranscriptSegment | None:
        """Return one phrase when the session belongs to this user."""
        stmt = (
            select(TranscriptSegment)
            .join(Session, Session.id == TranscriptSegment.session_id)
            .where(
                TranscriptSegment.id == segment_id,
                Session.user_id == user_id,
                Session.deleted_at.is_(None),
            )
        )
        return (await self._session.scalars(stmt)).one_or_none()

    async def text_for(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        *,
        version: str,
        start_seq: int | None,
        end_seq: int | None,
    ) -> str | None:
        """Join owned phrase text. None means the session is not owned."""
        owner = await self._lock_session(user_id, session_id)
        if owner is None:
            return None
        stmt = (
            select(TranscriptSegment)
            .where(TranscriptSegment.session_id == session_id)
            .order_by(TranscriptSegment.seq)
        )
        if start_seq is not None:
            stmt = stmt.where(TranscriptSegment.seq >= start_seq)
        if end_seq is not None:
            stmt = stmt.where(TranscriptSegment.seq <= end_seq)
        rows = list(await self._session.scalars(stmt))
        parts: list[str] = []
        for row in rows:
            if version == "original":
                parts.append(row.original_text)
            else:
                parts.append(row.edited_text or row.original_text)
        return " ".join(part.strip() for part in parts if part.strip())

    async def _lock_session(self, user_id: uuid.UUID, session_id: uuid.UUID) -> Session | None:
        stmt = (
            select(Session)
            .where(
                Session.id == session_id,
                Session.user_id == user_id,
                Session.deleted_at.is_(None),
            )
            .with_for_update()
        )
        return (await self._session.scalars(stmt)).one_or_none()

    async def _next_seq(self, session_id: uuid.UUID) -> int:
        stmt = select(func.coalesce(func.max(TranscriptSegment.seq), 0)).where(
            TranscriptSegment.session_id == session_id
        )
        current = await self._session.scalar(stmt)
        return int(current or 0) + 1

    def _owned_ids(self, user_id: uuid.UUID) -> Select[Any]:
        return select(Session.id).where(Session.user_id == user_id, Session.deleted_at.is_(None))
