"""Usage queries. Totals are computed from the rows, not from a cached counter."""

import uuid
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


@dataclass(frozen=True)
class UsageBreakdown:
    requests: int
    stt_audio_seconds: Decimal
    tts_characters: int
    input_tokens: int
    output_tokens: int
    estimated_usd: Decimal
    last_at: datetime | None


@dataclass(frozen=True)
class PersonUsage:
    user_id: uuid.UUID | None
    breakdown: UsageBreakdown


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

    async def breakdown(
        self, since: datetime | None, user_id: uuid.UUID | None = None
    ) -> UsageBreakdown:
        filters: list[ColumnElement[bool]] = []
        if since is not None:
            filters.append(UsageEvent.created_at >= since)
        if user_id is not None:
            filters.append(UsageEvent.user_id == user_id)
        return await self._breakdown(filters)

    async def by_user(self, since: datetime | None) -> list[PersonUsage]:
        filters: list[ColumnElement[bool]] = []
        if since is not None:
            filters.append(UsageEvent.created_at >= since)
        stmt = (
            select(
                UsageEvent.user_id,
                func.count(),
                func.coalesce(
                    func.sum(UsageEvent.audio_seconds).filter(UsageEvent.kind == "stt"), 0
                ),
                func.coalesce(func.sum(UsageEvent.char_count).filter(UsageEvent.kind == "tts"), 0),
                func.coalesce(func.sum(UsageEvent.input_tokens), 0),
                func.coalesce(func.sum(UsageEvent.output_tokens), 0),
                func.coalesce(func.sum(UsageEvent.estimated_cost_usd), 0),
                func.max(UsageEvent.created_at),
            )
            .group_by(UsageEvent.user_id)
            .order_by(func.coalesce(func.sum(UsageEvent.estimated_cost_usd), 0).desc())
        )
        if filters:
            stmt = stmt.where(*filters)
        rows = (await self._session.execute(stmt)).all()
        return [
            PersonUsage(
                user_id=row[0],
                breakdown=UsageBreakdown(
                    requests=int(row[1] or 0),
                    stt_audio_seconds=Decimal(str(row[2] or 0)),
                    tts_characters=int(row[3] or 0),
                    input_tokens=int(row[4] or 0),
                    output_tokens=int(row[5] or 0),
                    estimated_usd=Decimal(str(row[6] or 0)),
                    last_at=row[7],
                ),
            )
            for row in rows
        ]

    async def _breakdown(self, filters: Sequence[ColumnElement[bool]]) -> UsageBreakdown:
        stmt = select(
            func.count(),
            func.coalesce(func.sum(UsageEvent.audio_seconds).filter(UsageEvent.kind == "stt"), 0),
            func.coalesce(func.sum(UsageEvent.char_count).filter(UsageEvent.kind == "tts"), 0),
            func.coalesce(func.sum(UsageEvent.input_tokens), 0),
            func.coalesce(func.sum(UsageEvent.output_tokens), 0),
            func.coalesce(func.sum(UsageEvent.estimated_cost_usd), 0),
            func.max(UsageEvent.created_at),
        ).select_from(UsageEvent)
        if filters:
            stmt = stmt.where(*filters)
        row = (await self._session.execute(stmt)).one()
        return UsageBreakdown(
            requests=int(row[0] or 0),
            stt_audio_seconds=Decimal(str(row[1] or 0)),
            tts_characters=int(row[2] or 0),
            input_tokens=int(row[3] or 0),
            output_tokens=int(row[4] or 0),
            estimated_usd=Decimal(str(row[5] or 0)),
            last_at=row[6],
        )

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
