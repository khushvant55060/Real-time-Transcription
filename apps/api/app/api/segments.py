"""Phrase edit routes."""

from uuid import UUID

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.sessions import SegmentOut
from app.schemas.speech import SegmentEdit, SegmentRevert
from app.services.segments import SegmentService

router = APIRouter()


@router.patch("/segments/{segment_id}", response_model=SegmentOut)
async def edit_segment(
    segment_id: UUID,
    body: SegmentEdit,
    user: CurrentUser,
    session: DbSession,
) -> SegmentOut:
    return await SegmentService(session).edit(user.id, segment_id, body.version, body.text)


@router.post("/segments/{segment_id}/revert", response_model=SegmentOut)
async def revert_segment(
    segment_id: UUID,
    body: SegmentRevert,
    user: CurrentUser,
    session: DbSession,
) -> SegmentOut:
    return await SegmentService(session).revert(user.id, segment_id, body.version)
