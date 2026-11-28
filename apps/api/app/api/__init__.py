"""HTTP routes."""

from fastapi import APIRouter

from app.api.auth import router as auth_router
from app.api.health import router as health_router
from app.api.owner import router as owner_router
from app.api.segments import router as segments_router
from app.api.sessions import router as sessions_router
from app.api.tts import router as tts_router

router = APIRouter(prefix="/api/v1")
router.include_router(health_router)
router.include_router(auth_router)
router.include_router(sessions_router)
router.include_router(segments_router)
router.include_router(tts_router)
router.include_router(owner_router)
