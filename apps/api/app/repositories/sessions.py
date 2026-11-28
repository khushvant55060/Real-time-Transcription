"""Session queries. Every method takes user_id and applies it in the WHERE.

No method updates transcript_segments.original_text.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, delete, func, or_, select, text, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.domain import SNIPPET_LENGTH, SessionFilters
from app.models import IdempotencyKey, Session, SessionTag, Tag, TranscriptSegment
from app.repositories.session_page import (
    after_cursor,
    decode_cursor,
    encode_cursor,
    order_by,
)


@dataclass(frozen=True)
class ListedSession:
    session: Session
    tags: list[str]
    snippet: str | None


class SessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, row: Session) -> Session:
        """Insert a session owned by the user already set on the row."""
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return row

    async def get(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        *,
        include_deleted: bool = False,
    ) -> Session | None:
        """Return one session owned by this user."""
        stmt = select(Session).where(Session.id == session_id, Session.user_id == user_id)
        if not include_deleted:
            stmt = stmt.where(Session.deleted_at.is_(None))
        return await self._session.scalar(stmt)

    async def list_for_user(
        self, user_id: uuid.UUID, filters: SessionFilters
    ) -> tuple[list[ListedSession], str | None]:
        """Return one page of this user's sessions and a cursor when another page exists.

        Raises:
            InvalidCursor: filters.cursor cannot be read.
        """
        stmt = select(Session).where(
            Session.user_id == user_id,
            Session.deleted_at.is_(None),
        )
        stmt = _apply_filters(stmt, user_id, filters)
        if filters.cursor:
            stmt = stmt.where(
                after_cursor(decode_cursor(filters.cursor, expected_sort=filters.sort))
            )
        stmt = stmt.order_by(*order_by(filters.sort)).limit(filters.limit + 1)
        rows = list(await self._session.scalars(stmt))
        has_more = len(rows) > filters.limit
        page = rows[: filters.limit]
        ids = [row.id for row in page]
        tags = await self.tags_for(user_id, ids)
        snippets = await self.snippets_for(user_id, ids)
        listed = [
            ListedSession(
                session=row,
                tags=tags.get(row.id, []),
                snippet=snippets.get(row.id) or _snippet(row.notes),
            )
            for row in page
        ]
        next_cursor = None
        if has_more and page:
            last = page[-1]
            next_cursor = encode_cursor(
                sort=filters.sort,
                pinned=last.is_pinned,
                created_at=last.created_at,
                session_id=last.id,
                title=last.title,
                duration_ms=last.duration_ms,
            )
        return listed, next_cursor

    async def tags_for(
        self, user_id: uuid.UUID, session_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, list[str]]:
        """Return tag names for these sessions, limited to tags this user owns."""
        if not session_ids:
            return {}
        stmt = (
            select(SessionTag.session_id, Tag.name)
            .join(Tag, Tag.id == SessionTag.tag_id)
            .where(SessionTag.session_id.in_(session_ids), Tag.user_id == user_id)
            .order_by(Tag.name)
        )
        grouped: dict[uuid.UUID, list[str]] = {session_id: [] for session_id in session_ids}
        for session_id, name in (await self._session.execute(stmt)).all():
            grouped.setdefault(session_id, []).append(name)
        return grouped

    async def snippets_for(
        self, user_id: uuid.UUID, session_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, str]:
        """Return a short preview from the first phrase of each owned session."""
        if not session_ids:
            return {}
        text = func.coalesce(TranscriptSegment.edited_text, TranscriptSegment.original_text)
        stmt = (
            select(TranscriptSegment.session_id, text)
            .join(Session, Session.id == TranscriptSegment.session_id)
            .where(
                TranscriptSegment.session_id.in_(session_ids),
                Session.user_id == user_id,
            )
            .ext(distinct_on(TranscriptSegment.session_id))
            .order_by(TranscriptSegment.session_id, TranscriptSegment.seq)
        )
        found: dict[uuid.UUID, str] = {}
        for session_id, phrase in (await self._session.execute(stmt)).all():
            preview = _snippet(phrase)
            if preview:
                found[session_id] = preview
        return found

    async def segments_for(
        self, user_id: uuid.UUID, session_id: uuid.UUID
    ) -> list[TranscriptSegment]:
        """Return phrases for one owned session, in order."""
        stmt = (
            select(TranscriptSegment)
            .join(Session, Session.id == TranscriptSegment.session_id)
            .where(Session.id == session_id, Session.user_id == user_id)
            .order_by(TranscriptSegment.seq)
        )
        return list(await self._session.scalars(stmt))

    async def add_text_segment(
        self, user_id: uuid.UUID, session_id: uuid.UUID, text: str, language: str
    ) -> bool:
        """Store the first phrase of a text session. Returns false when the session is not owned."""
        owner = await self.get(user_id, session_id)
        if owner is None:
            return False
        self._session.add(
            TranscriptSegment(
                session_id=session_id,
                seq=1,
                start_ms=0,
                end_ms=0,
                original_text=text,
                language=language,
                is_final=True,
                version=1,
            )
        )
        await self._session.flush()
        return True

    async def replace_tags(
        self, user_id: uuid.UUID, session_id: uuid.UUID, names: list[str]
    ) -> None:
        """Replace the tags on an owned session. Names must already be cleaned."""
        owner = await self.get(user_id, session_id)
        if owner is None:
            return
        await self._session.execute(delete(SessionTag).where(SessionTag.session_id == session_id))
        for name in names:
            tag = await self._get_or_create_tag(user_id, name)
            self._session.add(SessionTag(session_id=session_id, tag_id=tag.id))
        await self._session.flush()

    async def apply_update(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        version: int,
        values: dict[str, object],
    ) -> Session | None:
        """Update one owned session when the version still matches."""
        stmt = (
            update(Session)
            .where(
                Session.id == session_id,
                Session.user_id == user_id,
                Session.version == version,
                Session.deleted_at.is_(None),
            )
            .values(**values)
            .returning(Session)
            .execution_options(synchronize_session="fetch")
        )
        return (await self._session.scalars(stmt)).one_or_none()

    async def mark_deleted(
        self, user_id: uuid.UUID, session_id: uuid.UUID, version: int
    ) -> Session | None:
        """Soft-delete one owned session when the version still matches."""
        now = datetime.now(UTC)
        return await self.apply_update(
            user_id,
            session_id,
            version,
            {"deleted_at": now, "updated_at": now, "version": version + 1},
        )

    async def restore(self, user_id: uuid.UUID, session_id: uuid.UUID) -> Session | None:
        """Clear deleted_at on an owned session. Returns none when it is not deleted."""
        current = await self.get(user_id, session_id, include_deleted=True)
        if current is None or current.deleted_at is None:
            return None
        now = datetime.now(UTC)
        stmt = (
            update(Session)
            .where(
                Session.id == session_id,
                Session.user_id == user_id,
                Session.deleted_at.is_not(None),
            )
            .values(deleted_at=None, updated_at=now, version=current.version + 1)
            .returning(Session)
            .execution_options(synchronize_session="fetch")
        )
        return (await self._session.scalars(stmt)).one_or_none()

    async def mark_capture(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        *,
        status: str,
        language_mode: str | None = None,
        engine: str | None = None,
        last_seq: int | None = None,
        duration_ms: int | None = None,
        finish: bool = False,
    ) -> Session | None:
        """Update live-recording fields on an owned session. This does not touch phrases."""
        current = await self.get(user_id, session_id)
        if current is None:
            return None
        now = datetime.now(UTC)
        values: dict[str, object] = {"status": status, "updated_at": now}
        if language_mode is not None:
            values["language_mode"] = language_mode
        if engine is not None:
            values["engine"] = engine
        if last_seq is not None:
            values["last_seq_acked"] = last_seq
        if duration_ms is not None:
            values["duration_ms"] = duration_ms
        if current.started_at is None and status == "recording":
            values["started_at"] = now
        if finish:
            values["ended_at"] = now
        stmt = (
            update(Session)
            .where(
                Session.id == session_id, Session.user_id == user_id, Session.deleted_at.is_(None)
            )
            .values(**values)
            .returning(Session)
            .execution_options(synchronize_session="fetch")
        )
        return (await self._session.scalars(stmt)).one_or_none()

    async def idempotent_session_id(self, user_id: uuid.UUID, key: str) -> uuid.UUID | None:
        """Return the session created earlier with this Idempotency-Key."""
        stmt = select(IdempotencyKey.session_id).where(
            IdempotencyKey.user_id == user_id,
            IdempotencyKey.key == key,
        )
        return await self._session.scalar(stmt)

    async def add_idempotency(self, user_id: uuid.UUID, key: str, session_id: uuid.UUID) -> None:
        """Remember which session a create key produced."""
        self._session.add(IdempotencyKey(user_id=user_id, key=key, session_id=session_id))
        await self._session.flush()

    async def _get_or_create_tag(self, user_id: uuid.UUID, name: str) -> Tag:
        existing = await self._session.scalar(
            select(Tag).where(Tag.user_id == user_id, func.lower(Tag.name) == name.lower())
        )
        if existing is not None:
            return existing
        tag = Tag(user_id=user_id, name=name)
        try:
            async with self._session.begin_nested():
                self._session.add(tag)
                await self._session.flush()
        except IntegrityError:
            raced = await self._session.scalar(
                select(Tag).where(Tag.user_id == user_id, func.lower(Tag.name) == name.lower())
            )
            if raced is None:
                raise
            return raced
        return tag


def _apply_filters(stmt: Select[Any], user_id: uuid.UUID, filters: SessionFilters) -> Select[Any]:
    query = stmt
    if filters.status:
        query = query.where(Session.status == filters.status)
    if filters.language:
        query = query.where(Session.language_mode == filters.language)
    if filters.source:
        query = query.where(Session.source == filters.source)
    if filters.created_from is not None:
        query = query.where(Session.created_at >= filters.created_from)
    if filters.created_to is not None:
        query = query.where(Session.created_at <= filters.created_to)
    if filters.archived == "exclude":
        query = query.where(Session.archived_at.is_(None))
    elif filters.archived == "only":
        query = query.where(Session.archived_at.is_not(None))
    if filters.tag:
        query = query.where(
            Session.id.in_(
                select(SessionTag.session_id)
                .join(Tag, Tag.id == SessionTag.tag_id)
                .where(Tag.user_id == user_id, func.lower(Tag.name) == filters.tag.lower())
            )
        )
    if filters.q:
        query = query.where(_search_clause(filters.q))
    return query


def _search_clause(term: str) -> ColumnElement[bool]:
    like = f"%{_escape_like(term)}%"
    phrase = func.coalesce(TranscriptSegment.edited_text, TranscriptSegment.original_text)
    segment_match = (
        select(TranscriptSegment.id)
        .where(
            TranscriptSegment.session_id == Session.id,
            or_(
                TranscriptSegment.original_text.ilike(like, escape="\\"),
                TranscriptSegment.edited_text.ilike(like, escape="\\"),
                phrase.ilike(like, escape="\\"),
            ),
        )
        .exists()
    )
    return or_(
        text("sessions.search_vector @@ plainto_tsquery('simple', :search_q)").bindparams(
            search_q=term
        ),
        Session.title.ilike(like, escape="\\"),
        Session.notes.ilike(like, escape="\\"),
        segment_match,
    )


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _snippet(text: str | None) -> str | None:
    if text is None:
        return None
    compact = " ".join(text.split())
    if not compact:
        return None
    if len(compact) <= SNIPPET_LENGTH:
        return compact
    return compact[: SNIPPET_LENGTH - 3] + "..."
