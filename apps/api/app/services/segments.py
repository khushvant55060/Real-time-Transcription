"""Edit a saved phrase. The original transcript is left in place."""

import uuid
from typing import NoReturn

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import ConflictError, NotFoundError, ValidationFailed
from app.models import TranscriptSegment
from app.repositories.segments import SegmentRepository
from app.schemas.sessions import SegmentOut
from app.services.script import script_tag


class SegmentService:
    def __init__(self, session: AsyncSession) -> None:
        self._segments = SegmentRepository(session)

    async def edit(
        self, user_id: uuid.UUID, segment_id: uuid.UUID, version: int, text: str
    ) -> SegmentOut:
        """Save an edit. A stale version is a conflict, not an overwrite."""
        cleaned = _clean(text)
        row = await self._segments.edit(user_id, segment_id, version, cleaned, script_tag(cleaned))
        if row is None:
            await self._missing_or_stale(user_id, segment_id)
        return _out(row)

    async def revert(self, user_id: uuid.UUID, segment_id: uuid.UUID, version: int) -> SegmentOut:
        """Clear the edit and show the original phrase again."""
        current = await self._segments.get_for_user(user_id, segment_id)
        if current is None:
            raise NotFoundError("Phrase not found.")
        row = await self._segments.revert(
            user_id, segment_id, version, script_tag(current.original_text)
        )
        if row is None:
            raise ConflictError("This phrase changed. Reload it and try again.")
        return _out(row)

    async def _missing_or_stale(self, user_id: uuid.UUID, segment_id: uuid.UUID) -> NoReturn:
        found = await self._segments.get_for_user(user_id, segment_id)
        if found is None:
            raise NotFoundError("Phrase not found.")
        raise ConflictError("This phrase changed. Reload it and try again.")


def _clean(text: str) -> str:
    if "\x00" in text:
        raise ValidationFailed("The phrase contains a character that cannot be saved.")
    cleaned = text.strip()
    if not cleaned:
        raise ValidationFailed("The phrase cannot be empty. Revert it to restore the original.")
    return cleaned


def _out(row: TranscriptSegment) -> SegmentOut:
    return SegmentOut(
        id=row.id,
        seq=row.seq,
        start_ms=row.start_ms,
        end_ms=row.end_ms,
        original_text=row.original_text,
        edited_text=row.edited_text,
        language=row.language or script_tag(row.original_text),
        is_final=row.is_final,
        version=row.version,
    )
