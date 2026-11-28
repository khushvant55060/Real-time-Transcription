"""Product switches consulted by recording, read-aloud, and the owner page."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.errors import ForbiddenError
from app.models import AppControl
from app.repositories.controls import ControlsRepository

_RECORDING = "Recording is paused. You can still read what you saved."
_READ_ALOUD = "Read-aloud is paused. Saved text stays."


async def load_controls(session: AsyncSession, settings: Settings) -> AppControl:
    return await ControlsRepository(session).get_or_create(settings)


async def require_transcription(session: AsyncSession, settings: Settings) -> None:
    if not (await load_controls(session, settings)).transcription_enabled:
        raise ForbiddenError(_RECORDING)


async def require_read_aloud(session: AsyncSession, settings: Settings) -> None:
    if not (await load_controls(session, settings)).read_aloud_enabled:
        raise ForbiddenError(_READ_ALOUD)
