"""Read text aloud. Audio is streamed to the browser and not stored."""

import base64
import json
import uuid
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.domain import AI_VOICE_DISCLOSURE, SAMPLE_RATE_HZ, TTS_VOICES
from app.errors import NotFoundError, ValidationFailed
from app.repositories.segments import SegmentRepository
from app.services.controls import require_read_aloud
from app.services.usage import UsageService
from app.speech.factory import build_tts
from app.speech.split import split_speech
from app.speech.wav import pcm_to_wav


class SpeechRequest:
    """What the user asked to hear."""

    def __init__(
        self,
        *,
        text: str | None,
        session_id: uuid.UUID | None,
        start_seq: int | None,
        end_seq: int | None,
        voice: str,
        speed: float,
        version: str,
    ) -> None:
        self.text = text
        self.session_id = session_id
        self.start_seq = start_seq
        self.end_seq = end_seq
        self.voice = voice
        self.speed = speed
        self.version = version


class TtsService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings

    async def stream(self, user_id: uuid.UUID, request: SpeechRequest) -> AsyncIterator[bytes]:
        """Yield newline-delimited frames. Each frame is one chunk of PCM16."""
        voice, chunks = await self._prepare(user_id, request)
        engine = build_tts(self._settings)
        for index, chunk in enumerate(chunks):
            if engine.bills_usage:
                await self._record(user_id, request.session_id, chunk)
            pcm = bytearray()
            async for piece in engine.speak(chunk, voice):
                pcm.extend(piece)
            frame = {
                "seq": index + 1,
                "sampleRate": SAMPLE_RATE_HZ,
                "text": chunk,
                "pcmBase64": base64.b64encode(bytes(pcm)).decode("ascii"),
                "done": index == len(chunks) - 1,
            }
            yield (json.dumps(frame) + "\n").encode()

    async def synthesize(self, user_id: uuid.UUID, request: SpeechRequest) -> bytes:
        """Return one WAV for a short request. The file is not stored."""
        voice, chunks = await self._prepare(user_id, request)
        engine = build_tts(self._settings)
        pcm = bytearray()
        for chunk in chunks:
            if engine.bills_usage:
                await self._record(user_id, request.session_id, chunk)
            async for piece in engine.speak(chunk, voice):
                pcm.extend(piece)
        return pcm_to_wav(bytes(pcm))

    def voices(self) -> tuple[list[str], str]:
        """Return the voice ids and the disclosure the screen must show."""
        return list(TTS_VOICES), AI_VOICE_DISCLOSURE

    async def _prepare(self, user_id: uuid.UUID, request: SpeechRequest) -> tuple[str, list[str]]:
        await require_read_aloud(self._session, self._settings)
        text = await self._text(user_id, request)
        chunks = split_speech(text, self._settings.tts_max_chars)
        if not chunks:
            raise ValidationFailed("There is no text to read.")
        voice = request.voice if request.voice in TTS_VOICES else self._settings.openai_tts_voice
        return voice, chunks

    async def _text(self, user_id: uuid.UUID, request: SpeechRequest) -> str:
        has_text = bool(request.text and request.text.strip())
        if has_text == (request.session_id is not None):
            raise ValidationFailed("Send either text or a session, not both.")
        if request.session_id is None:
            return request.text or ""
        loaded = await SegmentRepository(self._session).text_for(
            user_id,
            request.session_id,
            version=request.version,
            start_seq=request.start_seq,
            end_seq=request.end_seq,
        )
        if loaded is None:
            raise NotFoundError("Session not found.")
        return loaded

    async def _record(self, user_id: uuid.UUID, session_id: uuid.UUID | None, chunk: str) -> None:
        await UsageService(self._session, self._settings).record(
            kind="tts",
            model=self._settings.openai_tts_model,
            char_count=len(chunk),
            user_id=user_id,
            session_id=session_id,
        )
