"""Owner page request and response models. Session rows here have no transcript text."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class PersonOut(BaseModel):
    id: UUID
    email: str
    display_name: str | None
    created_at: datetime
    last_seen_at: datetime | None
    status: Literal["active", "suspended"]
    session_count: int
    is_owner: bool


class PersonList(BaseModel):
    items: list[PersonOut]


class OwnerSessionOut(BaseModel):
    id: UUID
    title: str
    status: str
    language_mode: str
    source: str
    duration_ms: int | None
    created_at: datetime


class PersonDetail(PersonOut):
    sessions: list[OwnerSessionOut]


class UsageTotalsOut(BaseModel):
    requests: int
    transcription_seconds: str
    read_aloud_characters: int
    input_tokens: int
    output_tokens: int
    estimated_usd: str
    last_speech_at: datetime | None


class PersonUsageOut(BaseModel):
    user_id: UUID | None
    email: str | None
    display_name: str | None
    usage: UsageTotalsOut


class UsageReport(BaseModel):
    window: Literal["today", "7d", "30d"]
    totals: UsageTotalsOut
    people: list[PersonUsageOut]


class ActivityOut(BaseModel):
    id: UUID
    actor_email: str | None
    action: str
    target_type: str | None
    ip: str | None
    detail: dict[str, Any]
    created_at: datetime


class ActivityList(BaseModel):
    items: list[ActivityOut]


class ControlsOut(BaseModel):
    signup_enabled: bool
    transcription_enabled: bool
    read_aloud_enabled: bool
    emergency_lock: bool
    turnstile_enabled: bool
    daily_cost_usd: str
    daily_stt_seconds: int
    daily_tts_chars: int


class ControlsPatch(BaseModel):
    signup_enabled: bool | None = None
    transcription_enabled: bool | None = None
    read_aloud_enabled: bool | None = None
    emergency_lock: bool | None = None
    turnstile_enabled: bool | None = None
    daily_cost_usd: Decimal | None = Field(default=None, ge=0, le=1000)
    daily_stt_seconds: int | None = Field(default=None, ge=0, le=86_400)
    daily_tts_chars: int | None = Field(default=None, ge=0, le=1_000_000)


class DeleteConfirm(BaseModel):
    confirm: Literal["delete"]
