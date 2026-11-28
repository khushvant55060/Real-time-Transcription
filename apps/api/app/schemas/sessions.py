"""Session library request and response models."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SessionCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(default="Untitled", min_length=1, max_length=200)
    language_mode: Literal["auto", "hi", "en", "hinglish"]
    notes: str | None = Field(default=None, max_length=10_000)
    tags: list[str] = Field(default_factory=list, max_length=20)
    text_only: bool = True
    body: str | None = Field(default=None, max_length=20_000)


class SessionUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    version: int = Field(ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    notes: str | None = Field(default=None, max_length=10_000)
    language_mode: Literal["auto", "hi", "en", "hinglish"] | None = None
    tags: list[str] | None = Field(default=None, max_length=20)
    is_pinned: bool | None = None
    archived: bool | None = None


class SegmentOut(BaseModel):
    id: UUID
    seq: int
    start_ms: int
    end_ms: int
    original_text: str
    edited_text: str | None
    language: str
    is_final: bool
    version: int


class SessionDetail(BaseModel):
    id: UUID
    title: str
    status: str
    language_mode: str
    source: str
    started_at: datetime | None
    ended_at: datetime | None
    duration_ms: int | None
    notes: str | None
    is_pinned: bool
    archived_at: datetime | None
    tags: list[str]
    segments: list[SegmentOut]
    version: int
    created_at: datetime
    updated_at: datetime


class SessionListItem(BaseModel):
    id: UUID
    title: str
    status: str
    language_mode: str
    source: str
    duration_ms: int | None
    is_pinned: bool
    archived_at: datetime | None
    tags: list[str]
    snippet: str | None
    version: int
    created_at: datetime
    updated_at: datetime


class SessionList(BaseModel):
    items: list[SessionListItem]
    next_cursor: str | None
