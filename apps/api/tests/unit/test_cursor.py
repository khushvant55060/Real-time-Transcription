"""Library cursors round-trip and reject junk."""

import uuid
from datetime import UTC, datetime

import pytest

from app.repositories.session_page import InvalidCursor, decode_cursor, encode_cursor


def test_cursor_round_trip() -> None:
    session_id = uuid.uuid4()
    created = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)
    encoded = encode_cursor(
        sort="newest",
        pinned=True,
        created_at=created,
        session_id=session_id,
        title="Lecture",
        duration_ms=None,
    )
    cursor = decode_cursor(encoded, expected_sort="newest")
    assert cursor.pinned is True
    assert cursor.session_id == session_id
    assert cursor.title == "Lecture"
    assert cursor.duration_ms is None


def test_cursor_for_a_different_sort_is_rejected() -> None:
    encoded = encode_cursor(
        sort="newest",
        pinned=False,
        created_at=datetime(2026, 11, 27, tzinfo=UTC),
        session_id=uuid.uuid4(),
        title="Notes",
        duration_ms=0,
    )
    with pytest.raises(InvalidCursor):
        decode_cursor(encoded, expected_sort="title")


def test_garbage_cursor_is_rejected() -> None:
    with pytest.raises(InvalidCursor):
        decode_cursor("not-a-cursor", expected_sort="newest")
