"""Record OpenAI usage and report what this app has spent."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.errors import RateLimitedError
from app.models import UsageEvent
from app.repositories.controls import ControlsRepository
from app.repositories.usage import UsageRepository, UsageTotals
from app.speech.pricing import estimate_cost_usd


class UsageService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._repo = UsageRepository(session)
        self._settings = settings

    async def record(
        self,
        *,
        kind: str,
        model: str,
        audio_seconds: Decimal | None = None,
        char_count: int | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        user_id: uuid.UUID | None = None,
        session_id: uuid.UUID | None = None,
    ) -> UsageEvent:
        """Store one speech call. Raises when today's cap is already reached."""
        cost = estimate_cost_usd(
            kind=kind,
            model=model,
            audio_seconds=audio_seconds,
            char_count=char_count,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )
        await self.ensure_within_budget(
            extra_cost=cost or Decimal(0),
            extra_stt_seconds=_stt_seconds(kind, audio_seconds),
            extra_tts_chars=_tts_chars(kind, char_count),
        )
        event = UsageEvent(
            kind=kind,
            model=model,
            audio_seconds=audio_seconds,
            char_count=char_count,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            estimated_cost_usd=cost,
            user_id=user_id,
            session_id=session_id,
        )
        return await self._repo.add(event)

    async def ensure_within_budget(
        self,
        *,
        extra_cost: Decimal = Decimal(0),
        extra_stt_seconds: Decimal = Decimal(0),
        extra_tts_chars: int = 0,
    ) -> None:
        controls = await ControlsRepository(self._session).get_or_create(self._settings)
        today = await self._repo.totals(_start_of_today())
        if today.estimated_usd + extra_cost > controls.daily_cost_usd:
            raise RateLimitedError(
                "Daily speech budget reached. No further speech calls will be made today."
            )
        if today.stt_audio_seconds + extra_stt_seconds > controls.daily_stt_seconds:
            raise RateLimitedError("Daily transcription time is used up.")
        if today.tts_characters + extra_tts_chars > controls.daily_tts_chars:
            raise RateLimitedError("Daily read-aloud character limit is used up.")

    async def summary(self) -> tuple[UsageTotals, UsageTotals, list[UsageEvent]]:
        today = await self._repo.totals(_start_of_today())
        overall = await self._repo.totals(None)
        recent = await self._repo.recent()
        return today, overall, recent


def _stt_seconds(kind: str, audio_seconds: Decimal | None) -> Decimal:
    if kind != "stt" or audio_seconds is None:
        return Decimal(0)
    return audio_seconds


def _tts_chars(kind: str, char_count: int | None) -> int:
    if kind != "tts" or char_count is None:
        return 0
    return char_count


def _start_of_today() -> datetime:
    now = datetime.now(UTC)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)
