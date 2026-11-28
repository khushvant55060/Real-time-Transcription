"""Session library rules: create, list, edit metadata, delete, restore, resume, finish."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import (
    SOURCE_PASTED,
    SOURCE_RECORDING,
    STATUS_COMPLETED,
    STATUS_INTERRUPTED,
    STATUS_RECORDING,
    SessionFilters,
)
from app.errors import ConflictError, NotFoundError, ValidationFailed
from app.models import Session, TranscriptSegment
from app.repositories.session_page import InvalidCursor
from app.repositories.sessions import SessionRepository
from app.schemas.sessions import (
    SegmentOut,
    SessionCreate,
    SessionDetail,
    SessionList,
    SessionListItem,
    SessionUpdate,
)
from app.services.script import script_tag
from app.services.tags import clean_tags

_STALE = "This session was updated somewhere else. Reload it and try again."
_MISSING = "Session not found."


@dataclass(frozen=True)
class CreateOutcome:
    session: SessionDetail
    created: bool


class SessionService:
    def __init__(self, session: AsyncSession) -> None:
        self._db = session
        self._repo = SessionRepository(session)

    async def create(
        self, user_id: uuid.UUID, body: SessionCreate, idempotency_key: str | None
    ) -> CreateOutcome:
        """Create a text session or a recording session.

        A repeated Idempotency-Key returns the original session.

        Raises:
            ValidationFailed: the body breaks a library rule.
            NotFoundError: the idempotent session was deleted.
        """
        prepared = _prepare(body)
        key = _clean_key(idempotency_key)
        if key:
            existing = await self._repo.idempotent_session_id(user_id, key)
            if existing is not None:
                return CreateOutcome(await self.detail(user_id, existing), created=False)
        try:
            async with self._db.begin_nested():
                row = await self._insert(user_id, prepared)
                if key:
                    await self._repo.add_idempotency(user_id, key, row.id)
        except IntegrityError:
            self._db.expire_all()
            if not key:
                raise
            existing = await self._repo.idempotent_session_id(user_id, key)
            if existing is None:
                raise
            return CreateOutcome(await self.detail(user_id, existing), created=False)
        return CreateOutcome(await self.detail(user_id, row.id), created=True)

    async def list_sessions(self, user_id: uuid.UUID, filters: SessionFilters) -> SessionList:
        """Return one page of the user's library.

        Raises:
            ValidationFailed: the date range or cursor is not usable.
        """
        if (
            filters.created_from is not None
            and filters.created_to is not None
            and filters.created_from > filters.created_to
        ):
            raise ValidationFailed("The start of the date range is after the end.")
        try:
            rows, cursor = await self._repo.list_for_user(user_id, filters)
        except InvalidCursor as exc:
            raise ValidationFailed("This page link is not valid. Refresh the library.") from exc
        return SessionList(
            items=[_list_item(row.session, row.tags, row.snippet) for row in rows],
            next_cursor=cursor,
        )

    async def detail(self, user_id: uuid.UUID, session_id: uuid.UUID) -> SessionDetail:
        """Return one owned session and its phrases.

        Raises:
            NotFoundError: the session is missing or belongs to someone else.
        """
        self._db.expire_all()
        row = await self._repo.get(user_id, session_id)
        if row is None:
            raise NotFoundError(_MISSING)
        tags = await self._repo.tags_for(user_id, [row.id])
        segments = await self._repo.segments_for(user_id, row.id)
        return _detail(row, tags.get(row.id, []), segments)

    async def update(
        self, user_id: uuid.UUID, session_id: uuid.UUID, body: SessionUpdate
    ) -> SessionDetail:
        """Change title, notes, language, tags, pin, or archive.

        Raises:
            NotFoundError: the session is missing.
            ConflictError: the version is stale.
            ValidationFailed: a tag is not usable.
        """
        current = await self._require(user_id, session_id)
        if current.version != body.version:
            raise ConflictError(_STALE)
        changes = body.model_fields_set - {"version"}
        if not changes:
            return await self.detail(user_id, session_id)
        values = _update_values(current, body)
        values["version"] = current.version + 1
        values["updated_at"] = datetime.now(UTC)
        updated = await self._repo.apply_update(user_id, session_id, current.version, values)
        if updated is None:
            raise ConflictError(_STALE)
        if "tags" in changes and body.tags is not None:
            await self._repo.replace_tags(user_id, session_id, clean_tags(body.tags))
        return await self.detail(user_id, session_id)

    async def delete(self, user_id: uuid.UUID, session_id: uuid.UUID, version: int) -> None:
        """Soft-delete a session.

        Raises:
            NotFoundError: the session is missing.
            ConflictError: the version is stale.
        """
        current = await self._require(user_id, session_id)
        if current.version != version:
            raise ConflictError(_STALE)
        deleted = await self._repo.mark_deleted(user_id, session_id, version)
        if deleted is None:
            raise ConflictError(_STALE)

    async def restore(self, user_id: uuid.UUID, session_id: uuid.UUID) -> SessionDetail:
        """Undo a soft-delete.

        Raises:
            NotFoundError: the session is missing.
            ConflictError: the session is not deleted.
        """
        current = await self._repo.get(user_id, session_id, include_deleted=True)
        if current is None:
            raise NotFoundError(_MISSING)
        if current.deleted_at is None:
            raise ConflictError("This session is not deleted.")
        restored = await self._repo.restore(user_id, session_id)
        if restored is None:
            raise ConflictError("This session is not deleted.")
        return await self.detail(user_id, session_id)

    async def resume(self, user_id: uuid.UUID, session_id: uuid.UUID) -> SessionDetail:
        """Mark an interrupted session as recording again.

        Raises:
            NotFoundError: the session is missing.
            ConflictError: the session is not interrupted.
        """
        current = await self._require(user_id, session_id)
        if current.status != STATUS_INTERRUPTED:
            raise ConflictError("Only an interrupted session can be resumed.")
        now = datetime.now(UTC)
        values: dict[str, object] = {
            "status": STATUS_RECORDING,
            "ended_at": None,
            "version": current.version + 1,
            "updated_at": now,
        }
        if current.started_at is None:
            values["started_at"] = now
        updated = await self._repo.apply_update(user_id, session_id, current.version, values)
        if updated is None:
            raise ConflictError(_STALE)
        return await self.detail(user_id, session_id)

    async def finish(self, user_id: uuid.UUID, session_id: uuid.UUID) -> SessionDetail:
        """Mark an interrupted session completed.

        Raises:
            NotFoundError: the session is missing.
            ConflictError: the session is not interrupted.
        """
        current = await self._require(user_id, session_id)
        if current.status != STATUS_INTERRUPTED:
            raise ConflictError("Only an interrupted session can be finished.")
        now = datetime.now(UTC)
        values: dict[str, object] = {
            "status": STATUS_COMPLETED,
            "ended_at": now,
            "version": current.version + 1,
            "updated_at": now,
        }
        if current.duration_ms is None and current.started_at is not None:
            started = current.started_at
            if started.tzinfo is None:
                started = started.replace(tzinfo=UTC)
            values["duration_ms"] = max(0, int((now - started).total_seconds() * 1000))
        updated = await self._repo.apply_update(user_id, session_id, current.version, values)
        if updated is None:
            raise ConflictError(_STALE)
        return await self.detail(user_id, session_id)

    async def _require(self, user_id: uuid.UUID, session_id: uuid.UUID) -> Session:
        row = await self._repo.get(user_id, session_id)
        if row is None:
            raise NotFoundError(_MISSING)
        return row

    async def _insert(self, user_id: uuid.UUID, body: SessionCreate) -> Session:
        now = datetime.now(UTC)
        if body.text_only:
            row = Session(
                user_id=user_id,
                title=body.title,
                status=STATUS_COMPLETED,
                language_mode=body.language_mode,
                source=SOURCE_PASTED,
                started_at=now,
                ended_at=now,
                duration_ms=0,
                notes=body.notes,
                is_pinned=False,
                last_seq_acked=0,
                version=1,
            )
        else:
            row = Session(
                user_id=user_id,
                title=body.title,
                status=STATUS_RECORDING,
                language_mode=body.language_mode,
                source=SOURCE_RECORDING,
                started_at=now,
                notes=body.notes,
                is_pinned=False,
                last_seq_acked=0,
                version=1,
            )
        await self._repo.add(row)
        if body.tags:
            await self._repo.replace_tags(user_id, row.id, body.tags)
        if body.text_only and body.body:
            stored = await self._repo.add_text_segment(
                user_id, row.id, body.body, script_tag(body.body)
            )
            if not stored:
                raise NotFoundError(_MISSING)
        return row


def _prepare(body: SessionCreate) -> SessionCreate:
    notes = body.notes or None
    text = body.body or None
    _reject_nul(body.title, "Title")
    if notes:
        _reject_nul(notes, "Notes")
    if text and not body.text_only:
        raise ValidationFailed("Text can be saved on a text-only session.")
    if text:
        _reject_nul(text, "Text")
    return body.model_copy(update={"notes": notes, "body": text, "tags": clean_tags(body.tags)})


def _clean_key(value: str | None) -> str | None:
    if value is None:
        return None
    key = value.strip()
    if not key:
        return None
    if len(key) > 200 or any(ord(char) < 32 for char in key):
        raise ValidationFailed("The idempotency key is not valid.")
    return key


def _reject_nul(value: str, label: str) -> None:
    if "\x00" in value:
        raise ValidationFailed(f"{label} contains an unsupported character.")


def _update_values(current: Session, body: SessionUpdate) -> dict[str, object]:
    values: dict[str, object] = {}
    fields = body.model_fields_set
    if "title" in fields and body.title is not None:
        _reject_nul(body.title, "Title")
        values["title"] = body.title
    if "notes" in fields:
        notes = body.notes or None
        if notes:
            _reject_nul(notes, "Notes")
        values["notes"] = notes
    if "language_mode" in fields and body.language_mode is not None:
        values["language_mode"] = body.language_mode
    if "is_pinned" in fields and body.is_pinned is not None:
        values["is_pinned"] = body.is_pinned
    if "archived" in fields and body.archived is not None:
        if body.archived and current.archived_at is None:
            values["archived_at"] = datetime.now(UTC)
        elif not body.archived:
            values["archived_at"] = None
    return values


def _list_item(row: Session, tags: list[str], snippet: str | None) -> SessionListItem:
    return SessionListItem(
        id=row.id,
        title=row.title,
        status=row.status,
        language_mode=row.language_mode,
        source=row.source,
        duration_ms=row.duration_ms,
        is_pinned=row.is_pinned,
        archived_at=row.archived_at,
        tags=tags,
        snippet=snippet,
        version=row.version,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _detail(row: Session, tags: list[str], segments: list[TranscriptSegment]) -> SessionDetail:
    return SessionDetail(
        id=row.id,
        title=row.title,
        status=row.status,
        language_mode=row.language_mode,
        source=row.source,
        started_at=row.started_at,
        ended_at=row.ended_at,
        duration_ms=row.duration_ms,
        notes=row.notes,
        is_pinned=row.is_pinned,
        archived_at=row.archived_at,
        tags=tags,
        segments=[
            SegmentOut(
                id=segment.id,
                seq=segment.seq,
                start_ms=segment.start_ms,
                end_ms=segment.end_ms,
                original_text=segment.original_text,
                edited_text=segment.edited_text,
                language=segment.language,
                is_final=segment.is_final,
                version=segment.version,
            )
            for segment in segments
        ],
        version=row.version,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )
