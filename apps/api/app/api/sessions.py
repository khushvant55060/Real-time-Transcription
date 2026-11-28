"""Session library routes."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status

from app.api.deps import CurrentUser, DbSession, SettingsDep
from app.domain import SessionFilters
from app.schemas.sessions import SessionCreate, SessionDetail, SessionList, SessionUpdate
from app.schemas.speech import TicketOut
from app.security.client_ip import client_info
from app.security.rate_limit import ticket_limit
from app.services.audit import AuditService
from app.services.controls import require_transcription
from app.services.export import ExportService
from app.services.sessions import SessionService
from app.services.tickets import TicketService

router = APIRouter()


def _filters(
    q: Annotated[str | None, Query(max_length=200)] = None,
    status_filter: Annotated[
        Literal["recording", "paused", "interrupted", "completed", "failed"] | None,
        Query(alias="status"),
    ] = None,
    language: Annotated[Literal["auto", "hi", "en", "hinglish"] | None, Query()] = None,
    tag: Annotated[str | None, Query(max_length=40)] = None,
    created_from: Annotated[datetime | None, Query(alias="from")] = None,
    created_to: Annotated[datetime | None, Query(alias="to")] = None,
    archived: Annotated[Literal["exclude", "include", "only"], Query()] = "exclude",
    sort: Annotated[Literal["newest", "oldest", "title", "duration"], Query()] = "newest",
    cursor: Annotated[str | None, Query(max_length=500)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    source: Annotated[Literal["recording", "pasted"] | None, Query()] = None,
) -> SessionFilters:
    text = q.strip() if q else None
    return SessionFilters(
        q=text or None,
        status=status_filter,
        language=language,
        tag=tag.strip() if tag else None,
        created_from=created_from,
        created_to=created_to,
        archived=archived,
        sort=sort,
        cursor=cursor,
        limit=limit,
        source=source,
    )


@router.post("/sessions", response_model=SessionDetail)
async def create_session(
    body: SessionCreate,
    request: Request,
    user: CurrentUser,
    session: DbSession,
    settings: SettingsDep,
    response: Response,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> SessionDetail:
    if not body.text_only:
        await require_transcription(session, settings)
    outcome = await SessionService(session).create(user.id, body, idempotency_key)
    if outcome.created:
        info = client_info(request)
        await AuditService(session).write(
            action="session_created",
            actor=user,
            target_type="session",
            target_id=outcome.session.id,
            ip=info.ip,
            user_agent=info.user_agent,
            detail={"source": outcome.session.source},
        )
    response.status_code = status.HTTP_201_CREATED if outcome.created else status.HTTP_200_OK
    return outcome.session


@router.get("/sessions", response_model=SessionList)
async def list_sessions(
    user: CurrentUser,
    session: DbSession,
    filters: Annotated[SessionFilters, Depends(_filters)],
) -> SessionList:
    return await SessionService(session).list_sessions(user.id, filters)


@router.get("/sessions/{session_id}", response_model=SessionDetail)
async def get_session_detail(
    session_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> SessionDetail:
    return await SessionService(session).detail(user.id, session_id)


@router.patch("/sessions/{session_id}", response_model=SessionDetail)
async def update_session(
    session_id: UUID,
    body: SessionUpdate,
    user: CurrentUser,
    session: DbSession,
) -> SessionDetail:
    return await SessionService(session).update(user.id, session_id, body)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: UUID,
    request: Request,
    user: CurrentUser,
    session: DbSession,
    version: Annotated[int, Query(ge=1)],
) -> None:
    await SessionService(session).delete(user.id, session_id, version)
    info = client_info(request)
    await AuditService(session).write(
        action="session_deleted",
        actor=user,
        target_type="session",
        target_id=session_id,
        ip=info.ip,
        user_agent=info.user_agent,
    )


@router.post("/sessions/{session_id}/restore", response_model=SessionDetail)
async def restore_session(
    session_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> SessionDetail:
    return await SessionService(session).restore(user.id, session_id)


@router.post("/sessions/{session_id}/resume", response_model=SessionDetail)
async def resume_session(
    session_id: UUID,
    user: CurrentUser,
    session: DbSession,
    settings: SettingsDep,
) -> SessionDetail:
    await require_transcription(session, settings)
    return await SessionService(session).resume(user.id, session_id)


@router.post("/sessions/{session_id}/finish", response_model=SessionDetail)
async def finish_session(
    session_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> SessionDetail:
    return await SessionService(session).finish(user.id, session_id)


@router.get("/sessions/{session_id}/export")
async def export_session(
    session_id: UUID,
    request: Request,
    user: CurrentUser,
    session: DbSession,
    export_format: Annotated[Literal["txt", "pdf"], Query(alias="format")],
    version: Annotated[Literal["edited", "original"], Query()] = "edited",
    timestamps: Annotated[bool, Query()] = False,
) -> Response:
    content, media, filename = await ExportService(session).build(
        user.id,
        session_id,
        export_format=export_format,
        version=version,
        timestamps=timestamps,
    )
    info = client_info(request)
    await AuditService(session).write(
        action="download",
        actor=user,
        target_type="session",
        target_id=session_id,
        ip=info.ip,
        user_agent=info.user_agent,
        detail={"format": export_format},
    )
    return Response(
        content=content,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/sessions/{session_id}/ws-ticket", response_model=TicketOut)
async def issue_ticket(
    session_id: UUID,
    request: Request,
    user: CurrentUser,
    session: DbSession,
    settings: SettingsDep,
) -> TicketOut:
    await ticket_limit(request, str(user.id), settings)
    await require_transcription(session, settings)
    raw, lifetime = await TicketService(session, settings).issue(user.id, session_id)
    return TicketOut(ticket=raw, expires_in=lifetime)
