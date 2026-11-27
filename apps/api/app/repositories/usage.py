"""Usage queries. Totals are computed from the rows, not from a cached counter."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.models import UsageEvent


@dataclass(frozen=True)
class UsageTotals:
    requests: int
    stt_audio_seconds: Decimal
    tts_characters: int
    estimated_usd: Decimal


class UsageRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, event: UsageEvent) -> UsageEvent:
        self._session.add(event)
        await self._session.commit()
        await self._session.refresh(event)
        return event

    async def totals(self, since: datetime | None) -> UsageTotals:
        filters = []
        if since is not None:
            filters.append(UsageEvent.created_at >= since)

        requests = await self._count(filters)
        stt_seconds = await self._sum(
            UsageEvent.audio_seconds, [*filters, UsageEvent.kind == "stt"]
        )
        tts_chars = await self._sum(UsageEvent.char_count, [*filters, UsageEvent.kind == "tts"])
        cost = await self._sum(UsageEvent.estimated_cost_usd, filters)
        return UsageTotals(
            requests=requests,
            stt_audio_seconds=stt_seconds,
            tts_characters=int(tts_chars),
            estimated_usd=cost,
        )

    async def recent(self, limit: int = 20) -> list[UsageEvent]:
        stmt = select(UsageEvent).order_by(UsageEvent.created_at.desc()).limit(limit)
        result = await self._session.scalars(stmt)
        return list(result.all())

    async def _count(self, filters: Sequence[ColumnElement[bool]]) -> int:
        stmt = select(func.count()).select_from(UsageEvent)
        if filters:
            stmt = stmt.where(*filters)
        value = await self._session.scalar(stmt)
        return int(value or 0)

    async def _sum(self, column: object, filters: Sequence[ColumnElement[bool]]) -> Decimal:
        stmt = select(func.coalesce(func.sum(column), 0))
        if filters:
            stmt = stmt.where(*filters)
        value = await self._session.scalar(stmt)
        return Decimal(str(value or 0))
