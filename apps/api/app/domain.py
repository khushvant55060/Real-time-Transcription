"""Shared constants for accounts and the session library."""

from dataclasses import dataclass
from datetime import datetime

STATUS_RECORDING = "recording"
STATUS_PAUSED = "paused"
STATUS_INTERRUPTED = "interrupted"
STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"

LANGUAGE_AUTO = "auto"
LANGUAGE_HI = "hi"
LANGUAGE_EN = "en"
LANGUAGE_HINGLISH = "hinglish"

SOURCE_RECORDING = "recording"
SOURCE_PASTED = "pasted"

SORT_NEWEST = "newest"
SORT_OLDEST = "oldest"
SORT_TITLE = "title"
SORT_DURATION = "duration"

ARCHIVED_EXCLUDE = "exclude"
ARCHIVED_INCLUDE = "include"
ARCHIVED_ONLY = "only"

MAX_TAG_LENGTH = 40
MAX_TAGS = 20
SNIPPET_LENGTH = 160
REFRESH_COOKIE = "vaaniflow_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth"

SAMPLE_RATE_HZ = 24_000
PCM_BYTES_PER_SAMPLE = 2
PROTOCOL_VERSION = 1
AI_VOICE_DISCLOSURE = "This voice is AI-generated."
TTS_VOICES = (
    "marin",
    "cedar",
    "alloy",
    "ash",
    "ballad",
    "coral",
    "echo",
    "fable",
    "nova",
    "onyx",
    "sage",
    "shimmer",
    "verse",
)


@dataclass(frozen=True)
class SessionFilters:
    """Query limits for one library page. Built at the route, applied in the repository."""

    q: str | None
    status: str | None
    language: str | None
    tag: str | None
    created_from: datetime | None
    created_to: datetime | None
    archived: str
    sort: str
    cursor: str | None
    limit: int
    source: str | None = None
