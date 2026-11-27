"""OpenAI Speech API. Audio is streamed and not stored."""

import logging
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.config import Settings
from app.errors import ServiceUnavailableError

logger = logging.getLogger("vaaniflow.tts")
_SPEECH_URL = "https://api.openai.com/v1/audio/speech"


class OpenAiTts:
    """Stream PCM16 from the Speech API. Speed stays at 1; the player changes speed."""

    bills_usage = True

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client

    async def speak(self, text: str, voice: str) -> AsyncIterator[bytes]:
        """Yield PCM chunks for one piece of text already under the character cap."""
        key = self._settings.openai_api_key.get_secret_value().strip()
        if not key:
            raise ServiceUnavailableError("Read-aloud is not configured.")
        body = {
            "model": self._settings.openai_tts_model,
            "input": text,
            "voice": voice,
            "response_format": "pcm",
            "stream_format": "audio",
            "speed": 1,
        }
        if self._client is not None:
            async for chunk in _read(self._client, body, key):
                yield chunk
            return
        async with httpx.AsyncClient(timeout=60) as client:
            async for chunk in _read(client, body, key):
                yield chunk


async def _read(client: httpx.AsyncClient, body: dict[str, Any], key: str) -> AsyncIterator[bytes]:
    headers = {"Authorization": f"Bearer {key}"}
    try:
        async with client.stream("POST", _SPEECH_URL, json=body, headers=headers) as response:
            if response.status_code >= 400:
                logger.error("speech request failed status=%s", response.status_code)
                raise ServiceUnavailableError("Read-aloud is unavailable right now.")
            async for chunk in response.aiter_bytes():
                if chunk:
                    yield chunk
    except httpx.HTTPError as exc:
        logger.exception("speech request failed")
        raise ServiceUnavailableError("Read-aloud is unavailable right now.") from exc
