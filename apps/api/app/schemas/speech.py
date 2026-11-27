"""Speech request and ticket models."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class TicketOut(BaseModel):
    ticket: str
    expires_in: int


class SegmentEdit(BaseModel):
    version: int = Field(ge=1)
    text: str = Field(min_length=1, max_length=20_000)


class SegmentRevert(BaseModel):
    version: int = Field(ge=1)


class SpeechIn(BaseModel):
    text: str | None = Field(default=None, max_length=100_000)
    session_id: UUID | None = None
    start_seq: int | None = Field(default=None, ge=1)
    end_seq: int | None = Field(default=None, ge=1)
    voice: str = "marin"
    speed: float = Field(default=1, ge=0.75, le=1.5)
    version: Literal["edited", "original"] = "edited"


class VoicesOut(BaseModel):
    voices: list[str]
    disclosure: str
