"""Health and local usage routes."""

from datetime import UTC, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import text

from app.api.deps import DbSession, SettingsDep
from app.errors import ForbiddenError
from app.repositories.controls import ControlsRepository
from app.repositories.usage import UsageTotals
from app.services.usage import UsageService
from app.speech.pricing import PRICE_NOTE

router = APIRouter()
_LOCAL_HOSTS = {"127.0.0.1", "::1", "testclient"}


def require_local(request: Request) -> None:
    host = request.client.host if request.client else ""
    if host not in _LOCAL_HOSTS:
        raise ForbiddenError()


class UsageWindow(BaseModel):
    requests: int
    stt_audio_seconds: str
    tts_characters: int
    estimated_usd: str


class UsageCaps(BaseModel):
    daily_cost_usd: str
    daily_stt_seconds: int
    daily_tts_chars: int
    remaining_usd_today: str


class UsageEventOut(BaseModel):
    id: str
    kind: str
    model: str
    audio_seconds: str | None
    char_count: int | None
    estimated_usd: str | None
    created_at: str


class UsageResponse(BaseModel):
    generated_at: str
    price_note: str
    today: UsageWindow
    all_time: UsageWindow
    caps: UsageCaps
    recent: list[UsageEventOut]


def _money(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return f"{value.quantize(Decimal('0.000001'))}"


def _window(totals: UsageTotals) -> UsageWindow:
    return UsageWindow(
        requests=totals.requests,
        stt_audio_seconds=_money(totals.stt_audio_seconds) or "0.000000",
        tts_characters=totals.tts_characters,
        estimated_usd=_money(totals.estimated_usd) or "0.000000",
    )


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
async def ready(session: DbSession) -> dict[str, str]:
    await session.execute(text("SELECT 1"))
    return {"status": "ready"}


@router.get("/usage", response_model=UsageResponse, dependencies=[Depends(require_local)])
async def usage(session: DbSession, settings: SettingsDep) -> UsageResponse:
    """Live totals for speech calls this app has made."""
    service = UsageService(session, settings)
    controls = await ControlsRepository(session).get_or_create(settings)
    today, overall, recent = await service.summary()
    remaining = controls.daily_cost_usd - today.estimated_usd
    if remaining < 0:
        remaining = Decimal(0)
    return UsageResponse(
        generated_at=datetime.now(UTC).isoformat(),
        price_note=PRICE_NOTE,
        today=_window(today),
        all_time=_window(overall),
        caps=UsageCaps(
            daily_cost_usd=_money(controls.daily_cost_usd) or "0.000000",
            daily_stt_seconds=controls.daily_stt_seconds,
            daily_tts_chars=controls.daily_tts_chars,
            remaining_usd_today=_money(remaining) or "0.000000",
        ),
        recent=[
            UsageEventOut(
                id=str(event.id),
                kind=event.kind,
                model=event.model,
                audio_seconds=_money(event.audio_seconds),
                char_count=event.char_count,
                estimated_usd=_money(event.estimated_cost_usd),
                created_at=event.created_at.isoformat(),
            )
            for event in recent
        ],
    )
