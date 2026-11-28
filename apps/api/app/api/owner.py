"""Owner routes. Members receive 403."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.api.deps import CurrentUser, DbSession, SettingsDep, reject_foreign_origin
from app.domain import REFRESH_COOKIE
from app.errors import NotFoundError
from app.models import AppControl, User
from app.repositories.usage import UsageBreakdown
from app.schemas.owner import (
    ActivityList,
    ActivityOut,
    ControlsOut,
    ControlsPatch,
    DeleteConfirm,
    OwnerSessionOut,
    PersonDetail,
    PersonList,
    PersonOut,
    PersonUsageOut,
    UsageReport,
    UsageTotalsOut,
)
from app.security.client_ip import client_info
from app.services.owner import OwnerService, owner_guard
from app.services.roles import user_is_owner

router = APIRouter()


def _owner(user: CurrentUser, settings: SettingsDep) -> User:
    owner_guard(user, settings)
    return user


OwnerUser = Annotated[User, Depends(_owner)]


def _person(user: User, sessions: int, *, owner: bool) -> PersonOut:
    return PersonOut(
        id=user.id,
        email=str(user.email),
        display_name=user.display_name,
        created_at=user.created_at,
        last_seen_at=user.last_seen_at,
        status="suspended" if user.suspended_at is not None else "active",
        session_count=sessions,
        is_owner=owner,
    )


def _totals(row: UsageBreakdown) -> UsageTotalsOut:
    return UsageTotalsOut(
        requests=row.requests,
        transcription_seconds=str(row.stt_audio_seconds),
        read_aloud_characters=row.tts_characters,
        input_tokens=row.input_tokens,
        output_tokens=row.output_tokens,
        estimated_usd=str(row.estimated_usd),
        last_speech_at=row.last_at,
    )


def _controls_out(row: AppControl) -> ControlsOut:
    return ControlsOut(
        signup_enabled=row.signup_enabled,
        transcription_enabled=row.transcription_enabled,
        read_aloud_enabled=row.read_aloud_enabled,
        emergency_lock=row.emergency_lock,
        turnstile_enabled=row.turnstile_enabled,
        daily_cost_usd=str(row.daily_cost_usd),
        daily_stt_seconds=row.daily_stt_seconds,
        daily_tts_chars=row.daily_tts_chars,
    )


@router.get("/owner/people", response_model=PersonList)
async def list_people(
    actor: OwnerUser,
    session: DbSession,
    settings: SettingsDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
) -> PersonList:
    del actor
    rows = await OwnerService(session, settings).people(q.strip() if q else None)
    return PersonList(
        items=[_person(user, count, owner=user_is_owner(user, settings)) for user, count in rows]
    )


@router.get("/owner/people/{user_id}", response_model=PersonDetail)
async def person_detail(
    user_id: UUID,
    actor: OwnerUser,
    session: DbSession,
    settings: SettingsDep,
) -> PersonDetail:
    del actor
    service = OwnerService(session, settings)
    sessions = await service.sessions_for(user_id)
    people = await service.people(None)
    match = next((item for item in people if item[0].id == user_id), None)
    if match is None:
        raise NotFoundError("Account not found.")
    user, count = match
    base = _person(user, count, owner=user_is_owner(user, settings))
    return PersonDetail(
        **base.model_dump(),
        sessions=[
            OwnerSessionOut(
                id=row.id,
                title=row.title,
                status=row.status,
                language_mode=row.language_mode,
                source=row.source,
                duration_ms=row.duration_ms,
                created_at=row.created_at,
            )
            for row in sessions
        ],
    )


@router.post("/owner/people/{user_id}/suspend", response_model=PersonOut)
async def suspend_person(
    user_id: UUID,
    request: Request,
    actor: OwnerUser,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> PersonOut:
    target = await OwnerService(session, settings).suspend(actor, user_id, client_info(request))
    return _person(target, 0, owner=user_is_owner(target, settings))


@router.post("/owner/people/{user_id}/unsuspend", response_model=PersonOut)
async def unsuspend_person(
    user_id: UUID,
    request: Request,
    actor: OwnerUser,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> PersonOut:
    target = await OwnerService(session, settings).unsuspend(actor, user_id, client_info(request))
    return _person(target, 0, owner=user_is_owner(target, settings))


@router.post("/owner/people/{user_id}/make-owner", response_model=PersonOut)
async def make_owner(
    user_id: UUID,
    request: Request,
    actor: OwnerUser,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> PersonOut:
    target = await OwnerService(session, settings).grant_owner(actor, user_id, client_info(request))
    return _person(target, 0, owner=True)


@router.post("/owner/people/{user_id}/remove-owner", response_model=PersonOut)
async def remove_owner(
    user_id: UUID,
    request: Request,
    actor: OwnerUser,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> PersonOut:
    target = await OwnerService(session, settings).revoke_owner(
        actor, user_id, client_info(request)
    )
    return _person(target, 0, owner=user_is_owner(target, settings))


@router.post("/owner/people/{user_id}/delete", status_code=status.HTTP_204_NO_CONTENT)
async def delete_person(
    user_id: UUID,
    body: DeleteConfirm,
    request: Request,
    actor: OwnerUser,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> Response:
    del body
    await OwnerService(session, settings).delete_person(actor, user_id, client_info(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/owner/usage", response_model=UsageReport)
async def usage_report(
    actor: OwnerUser,
    session: DbSession,
    settings: SettingsDep,
    window: Annotated[Literal["today", "7d", "30d"], Query()] = "7d",
) -> UsageReport:
    del actor
    totals, people = await OwnerService(session, settings).usage(window)
    return UsageReport(
        window=window,
        totals=_totals(totals),
        people=[
            PersonUsageOut(
                user_id=user.id if user is not None else None,
                email=str(user.email) if user is not None else None,
                display_name=user.display_name if user is not None else None,
                usage=_totals(usage),
            )
            for user, usage in people
        ],
    )


@router.get("/owner/activity", response_model=ActivityList)
async def activity(
    actor: OwnerUser,
    session: DbSession,
    settings: SettingsDep,
) -> ActivityList:
    del actor
    rows = await OwnerService(session, settings).activity()
    return ActivityList(
        items=[
            ActivityOut(
                id=row.id,
                actor_email=row.actor_email,
                action=row.action,
                target_type=row.target_type,
                ip=row.ip,
                detail=row.detail if isinstance(row.detail, dict) else {},
                created_at=row.created_at,
            )
            for row in rows
        ]
    )


@router.get("/owner/controls", response_model=ControlsOut)
async def read_controls(
    actor: OwnerUser,
    session: DbSession,
    settings: SettingsDep,
) -> ControlsOut:
    del actor
    return _controls_out(await OwnerService(session, settings).controls())


@router.patch("/owner/controls", response_model=ControlsOut)
async def patch_controls(
    body: ControlsPatch,
    request: Request,
    actor: OwnerUser,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> ControlsOut:
    changes = body.model_dump(exclude_unset=True)
    row = await OwnerService(session, settings).update_controls(
        actor,
        changes,
        client_info(request),
        keep_token=request.cookies.get(REFRESH_COOKIE),
    )
    return _controls_out(row)


@router.post("/owner/sign-out-others", status_code=status.HTTP_204_NO_CONTENT)
async def sign_out_others(
    request: Request,
    actor: OwnerUser,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> Response:
    await OwnerService(session, settings).sign_out_others(
        actor,
        client_info(request),
        request.cookies.get(REFRESH_COOKIE),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
