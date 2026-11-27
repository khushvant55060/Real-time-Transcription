"""Cursor pagination for the session library."""

import base64
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, or_
from sqlalchemy.sql.elements import ColumnElement

from app.domain import SORT_DURATION, SORT_NEWEST, SORT_OLDEST, SORT_TITLE
from app.models import Session


class InvalidCursor(Exception):
    """The cursor query parameter cannot be read."""


@dataclass(frozen=True)
class Cursor:
    sort: str
    pinned: bool
    created_at: datetime | None
    session_id: uuid.UUID
    title: str | None
    duration_ms: int | None


def encode_cursor(
    *,
    sort: str,
    pinned: bool,
    created_at: datetime,
    session_id: uuid.UUID,
    title: str,
    duration_ms: int | None,
) -> str:
    """Return an opaque cursor for the next library page."""
    payload = {
        "sort": sort,
        "pinned": pinned,
        "created_at": created_at.astimezone(UTC).isoformat(),
        "id": str(session_id),
        "title": title,
        "duration_ms": duration_ms,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(value: str, *, expected_sort: str) -> Cursor:
    """Read a cursor produced by encode_cursor.

    Raises:
        InvalidCursor: the value is not a cursor for this sort.
    """
    padded = value + "=" * (-len(value) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(padded))
    except (json.JSONDecodeError, ValueError) as exc:
        raise InvalidCursor() from exc
    if not isinstance(payload, dict) or payload.get("sort") != expected_sort:
        raise InvalidCursor()
    if not isinstance(payload.get("pinned"), bool):
        raise InvalidCursor()
    try:
        session_id = uuid.UUID(str(payload.get("id")))
    except (ValueError, TypeError) as exc:
        raise InvalidCursor() from exc
    created_at = _optional_datetime(payload.get("created_at"))
    title = payload.get("title")
    duration = payload.get("duration_ms")
    if title is not None and not isinstance(title, str):
        raise InvalidCursor()
    if duration is not None and not isinstance(duration, int):
        raise InvalidCursor()
    if expected_sort in {SORT_NEWEST, SORT_OLDEST} and created_at is None:
        raise InvalidCursor()
    if expected_sort == SORT_TITLE and not isinstance(title, str):
        raise InvalidCursor()
    if expected_sort == SORT_DURATION and "duration_ms" not in payload:
        raise InvalidCursor()
    return Cursor(
        sort=expected_sort,
        pinned=bool(payload["pinned"]),
        created_at=created_at,
        session_id=session_id,
        title=title if isinstance(title, str) else None,
        duration_ms=duration if isinstance(duration, int) else None,
    )


def order_by(sort: str) -> tuple[ColumnElement[Any], ...]:
    """Return the library order. Pinned sessions stay at the top."""
    pin = Session.is_pinned.desc()
    if sort == SORT_OLDEST:
        return (pin, Session.created_at.asc(), Session.id.asc())
    if sort == SORT_TITLE:
        return (pin, Session.title.asc(), Session.id.asc())
    if sort == SORT_DURATION:
        return (pin, Session.duration_ms.desc().nulls_last(), Session.id.desc())
    return (pin, Session.created_at.desc(), Session.id.desc())


def after_cursor(cursor: Cursor) -> ColumnElement[bool]:
    """Rows that sort strictly after the cursor."""
    if cursor.sort == SORT_OLDEST:
        return _with_pin(cursor, _after_time(cursor, descending=False))
    if cursor.sort == SORT_TITLE:
        return _with_pin(cursor, _after_title(cursor))
    if cursor.sort == SORT_DURATION:
        return _with_pin(cursor, _after_duration(cursor))
    return _with_pin(cursor, _after_time(cursor, descending=True))


def _with_pin(cursor: Cursor, within_group: ColumnElement[bool]) -> ColumnElement[bool]:
    if cursor.pinned:
        return or_(
            Session.is_pinned.is_(False),
            and_(Session.is_pinned.is_(True), within_group),
        )
    return and_(Session.is_pinned.is_(False), within_group)


def _after_time(cursor: Cursor, *, descending: bool) -> ColumnElement[bool]:
    created_at = cursor.created_at
    if created_at is None:
        raise InvalidCursor()
    if descending:
        return or_(
            Session.created_at < created_at,
            and_(Session.created_at == created_at, Session.id < cursor.session_id),
        )
    return or_(
        Session.created_at > created_at,
        and_(Session.created_at == created_at, Session.id > cursor.session_id),
    )


def _after_title(cursor: Cursor) -> ColumnElement[bool]:
    if cursor.title is None:
        raise InvalidCursor()
    return or_(
        Session.title > cursor.title,
        and_(Session.title == cursor.title, Session.id > cursor.session_id),
    )


def _after_duration(cursor: Cursor) -> ColumnElement[bool]:
    if cursor.duration_ms is None:
        return and_(Session.duration_ms.is_(None), Session.id < cursor.session_id)
    return or_(
        Session.duration_ms < cursor.duration_ms,
        Session.duration_ms.is_(None),
        and_(
            Session.duration_ms == cursor.duration_ms,
            Session.id < cursor.session_id,
        ),
    )


def _optional_datetime(value: object) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise InvalidCursor()
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise InvalidCursor() from exc
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed
