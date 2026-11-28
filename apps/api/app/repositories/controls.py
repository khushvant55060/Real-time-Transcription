"""The single product-switch row."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.models import AppControl


class ControlsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_or_create(self, settings: Settings) -> AppControl:
        """Return the switch row, creating it from the environment the first time."""
        row = await self._session.scalar(select(AppControl).where(AppControl.id == 1))
        if row is not None:
            return row
        created = AppControl(
            id=1,
            signup_enabled=True,
            transcription_enabled=True,
            read_aloud_enabled=True,
            emergency_lock=False,
            turnstile_enabled=False,
            daily_cost_usd=settings.daily_cost_usd,
            daily_stt_seconds=settings.daily_stt_seconds,
            daily_tts_chars=settings.daily_tts_chars,
            updated_at=datetime.now(UTC),
        )
        try:
            async with self._session.begin_nested():
                self._session.add(created)
                await self._session.flush()
        except IntegrityError:
            existing = await self._session.scalar(select(AppControl).where(AppControl.id == 1))
            if existing is None:
                raise
            return existing
        return created

    async def save(self, row: AppControl) -> AppControl:
        row.updated_at = datetime.now(UTC)
        await self._session.flush()
        await self._session.refresh(row)
        return row


def money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"))
