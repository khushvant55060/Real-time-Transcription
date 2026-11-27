"""Live transcription room. One socket, one session, finals saved as they arrive."""

import asyncio
import logging
import time
import uuid
from collections import deque
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.db import unit_of_work
from app.domain import (
    PCM_BYTES_PER_SAMPLE,
    PROTOCOL_VERSION,
    SAMPLE_RATE_HZ,
    STATUS_COMPLETED,
    STATUS_INTERRUPTED,
    STATUS_PAUSED,
    STATUS_RECORDING,
)
from app.errors import AppError
from app.models import Session
from app.repositories.segments import SegmentRepository
from app.repositories.sessions import SessionRepository
from app.services.script import script_tag
from app.services.usage import UsageService
from app.speech.events import SttEvent
from app.speech.factory import provider_name
from app.speech.fake import FakeStt
from app.speech.openai_stt import OpenAiStt

_OPENABLE = {STATUS_RECORDING, STATUS_PAUSED, STATUS_INTERRUPTED}
ServerMessage = dict[str, object]
_MIN_COMMIT_BYTES = SAMPLE_RATE_HZ * PCM_BYTES_PER_SAMPLE // 10
logger = logging.getLogger("vaaniflow.live")


class LiveSlots:
    """How many transcription sockets this process has open."""

    def __init__(self) -> None:
        self._open: set[uuid.UUID] = set()

    def acquire(self, session_id: uuid.UUID, limit: int) -> str | None:
        """Reserve a slot. Returns an error code when the session or the process is full."""
        if session_id in self._open:
            return "SESSION_BUSY"
        if len(self._open) >= limit:
            return "CONCURRENCY"
        self._open.add(session_id)
        return None

    def release(self, session_id: uuid.UUID) -> None:
        """Free the slot when the socket ends."""
        self._open.discard(session_id)


slots = LiveSlots()


class LiveRoom:
    """Rules for one live socket. The route only reads and writes frames."""

    def __init__(
        self,
        factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        stt: FakeStt | OpenAiStt,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
    ) -> None:
        self._factory = factory
        self._settings = settings
        self._stt = stt
        self._user_id = user_id
        self._session_id = session_id
        self.outgoing: asyncio.Queue[ServerMessage | None] = asyncio.Queue()
        self._pending: deque[tuple[int, int]] = deque()
        self._times: dict[str, tuple[int, int]] = {}
        self._pcm_bytes = 0
        self._since_commit = 0
        self._total_pcm = 0
        self._last_seq = 0
        self._state = "connecting"
        self._started_at = datetime.now(UTC)
        self._duration_ms = 0
        self._pump: asyncio.Task[None] | None = None
        self._held = False
        self._live = False
        self._language = "auto"
        self._hints: list[str] = []
        self._partials: dict[str, str] = {}
        self._persisted_at = 0.0

    async def start(self, language_mode: str, hint_words: list[str]) -> ServerMessage | None:
        """Open the speech adapter. Returns an error message when the session cannot start."""
        refusal = slots.acquire(self._session_id, self._settings.max_concurrent_sessions)
        if refusal is not None:
            return _error(refusal, "Another recording is already open.", recoverable=False)
        self._held = True
        row = await self._load()
        if row is None or row.status not in _OPENABLE:
            self._release()
            return _error("NOT_LIVE", "This session is not open for recording.", recoverable=False)
        self._last_seq = row.last_seq_acked
        self._started_at = row.started_at or datetime.now(UTC)
        self._duration_ms = row.duration_ms or 0
        if self._too_long():
            self._release()
            return _error("SESSION_LENGTH", "This recording reached 60 minutes.", recoverable=False)
        if self._stt.bills_usage:
            try:
                await self._guard_budget()
            except AppError as exc:
                self._release()
                return _error(exc.code, exc.message, recoverable=False)
        engine = self._settings.openai_stt_model if self._stt.bills_usage else "fake"
        self._language = language_mode
        self._hints = hint_words
        try:
            await self._stt.open(language_mode=language_mode, hint_words=hint_words)
        except AppError as exc:
            self._release()
            return _error(exc.code, exc.message, recoverable=False)
        await self._mark(STATUS_RECORDING, language_mode=language_mode, engine=engine)
        self._state = STATUS_RECORDING
        self._live = True
        self._pump = asyncio.create_task(self._read_events())
        await self.outgoing.put(_ready(self._settings))
        await self.outgoing.put({"type": "status", "status": "listening"})
        return None

    async def audio(self, seq: int, pcm: bytes) -> None:
        """Forward one frame while recording, and ack it."""
        if self._state != STATUS_RECORDING or not pcm:
            return
        if self._too_long():
            await self.interrupt()
            return
        if seq <= self._last_seq:
            await self.outgoing.put({"type": "ack", "lastSeq": self._last_seq})
            return
        if not await self._forward(pcm):
            await self.outgoing.put(
                _error(
                    "SPEECH",
                    "Live transcription hiccuped. Keep speaking, or press Stop to save.",
                    recoverable=True,
                )
            )
            return
        self._pcm_bytes += len(pcm)
        self._since_commit += len(pcm)
        self._total_pcm += len(pcm)
        self._last_seq = seq
        now = time.monotonic()
        if now - self._persisted_at >= 1:
            await self._mark(STATUS_RECORDING, last_seq=seq)
            self._persisted_at = now
        await self.outgoing.put({"type": "ack", "lastSeq": seq})

    async def commit_turn(self, start_ms: int, end_ms: int) -> None:
        """End a phrase. Usage is recorded before a billed adapter is asked for the final."""
        if end_ms < start_ms:
            await self.outgoing.put(_error("VALIDATION", "Phrase end is before its start."))
            return
        self._duration_ms = max(self._duration_ms, end_ms, self._heard_ms())
        if self._stt.bills_usage and self._since_commit < _MIN_COMMIT_BYTES:
            return
        self._pending.append((start_ms, end_ms))
        if self._stt.bills_usage:
            try:
                await self._record_audio()
            except AppError as exc:
                self._pending.pop()
                await self.outgoing.put(_error(exc.code, exc.message, recoverable=False))
                return
        else:
            self._pcm_bytes = 0
        self._since_commit = 0
        try:
            await self._stt.commit()
        except Exception:
            logger.exception("could not commit a phrase")
            self._pending.pop()
            await self.outgoing.put(
                _error("SPEECH", "That phrase could not be saved. Keep speaking.", recoverable=True)
            )

    async def pause(self) -> None:
        """Stop forwarding audio. A silent pause is not a phrase."""
        self._state = STATUS_PAUSED
        await self._mark(STATUS_PAUSED)
        await self.outgoing.put({"type": "status", "status": "saving"})

    async def resume(self) -> None:
        """Continue the same session."""
        if self._too_long():
            await self.interrupt()
            return
        self._state = STATUS_RECORDING
        await self._mark(STATUS_RECORDING)
        await self.outgoing.put({"type": "status", "status": "listening"})

    async def stop(self) -> None:
        """Save the open phrase, wait for its transcript, then mark the session completed."""
        self._state = "stopping"
        try:
            await self._drain()
        except Exception:
            logger.exception("could not finish the open phrase")
        await self._finish(STATUS_COMPLETED, "stopped")

    async def interrupt(self) -> None:
        """Keep saved phrases and mark the session interrupted."""
        if self._state == "closed":
            return
        await self._finish(STATUS_INTERRUPTED, "interrupted")

    async def close(self) -> None:
        """Release the slot. A socket that never started does not change the session."""
        if not self._live or self._state == "closed":
            self._release()
            return
        if self._state == "stopping":
            return
        await self.interrupt()

    async def _read_events(self) -> None:
        while self._state != "closed":
            async for event in self._stt.events():
                await self._apply(event)

    async def _apply(self, event: SttEvent) -> None:
        if event.kind == "committed" and self._pending:
            self._times[event.turn_id] = self._pending.popleft()
        elif event.kind == "interim":
            text = self._partials.get(event.turn_id, "") + event.text
            self._partials[event.turn_id] = text
            await self.outgoing.put({"type": "interim", "turnId": event.turn_id, "text": text})
        elif event.kind == "final":
            self._partials.pop(event.turn_id, None)
            await self._save_final(event)
        elif event.kind == "error":
            await self.outgoing.put(_error("SPEECH", event.text, recoverable=event.recoverable))

    async def _save_final(self, event: SttEvent) -> None:
        text = event.text.strip()
        if not text:
            self._times.pop(event.turn_id, None)
            return
        start_ms, end_ms = self._times.pop(event.turn_id, (0, self._duration_ms))
        async with unit_of_work(self._factory) as session:
            row = await SegmentRepository(session).add_final(
                self._user_id,
                self._session_id,
                text=text,
                start_ms=start_ms,
                end_ms=max(end_ms, start_ms),
                language=script_tag(text),
            )
        if row is None:
            return
        await self.outgoing.put(
            {
                "type": "final",
                "segmentId": str(row.id),
                "seq": row.seq,
                "text": row.original_text,
                "startMs": row.start_ms,
                "endMs": row.end_ms,
                "language": row.language,
            }
        )

    async def _drain(self) -> None:
        heard = self._heard_ms()
        self._duration_ms = max(self._duration_ms, heard)
        if self._since_commit >= _MIN_COMMIT_BYTES and not self._pending:
            await self.commit_turn(max(0, heard - self._uncommitted_ms()), heard)
        for _ in range(150):
            if not self._pending and not self._times:
                break
            await asyncio.sleep(0.1)
        await self._mark(
            STATUS_RECORDING,
            last_seq=self._last_seq,
            duration_ms=self._duration_ms,
        )

    async def _finish(self, status: str, reason: str) -> None:
        if self._state == "closed":
            return
        self._state = "closed"
        await self._stt.close()
        if self._pump is not None:
            try:
                await asyncio.wait_for(self._pump, timeout=2)
            except TimeoutError:
                self._pump.cancel()
            self._pump = None
        await self._mark(status, duration_ms=self._duration_ms, finish=status == STATUS_COMPLETED)
        await self.outgoing.put({"type": "closed", "reason": reason})
        await self.outgoing.put(None)
        self._release()

    async def _forward(self, pcm: bytes) -> bool:
        try:
            await self._stt.append_audio(pcm)
            return True
        except Exception:
            logger.warning("transcription append failed; opening the speech session again")
        try:
            await self._stt.close()
            await self._stt.open(language_mode=self._language, hint_words=self._hints)
            await self._stt.append_audio(pcm)
            return True
        except Exception:
            logger.exception("transcription session could not be restored")
            return False

    def _heard_ms(self) -> int:
        return int(self._total_pcm / (SAMPLE_RATE_HZ * PCM_BYTES_PER_SAMPLE) * 1000)

    def _uncommitted_ms(self) -> int:
        return int(self._since_commit / (SAMPLE_RATE_HZ * PCM_BYTES_PER_SAMPLE) * 1000)

    def _release(self) -> None:
        if self._held:
            slots.release(self._session_id)
            self._held = False

    def _too_long(self) -> bool:
        limit = timedelta(minutes=self._settings.max_session_minutes)
        return datetime.now(UTC) - self._started_at > limit

    async def _load(self) -> Session | None:
        async with unit_of_work(self._factory) as session:
            return await SessionRepository(session).get(self._user_id, self._session_id)

    async def _mark(
        self,
        status: str,
        *,
        language_mode: str | None = None,
        engine: str | None = None,
        last_seq: int | None = None,
        duration_ms: int | None = None,
        finish: bool = False,
    ) -> None:
        async with unit_of_work(self._factory) as session:
            await SessionRepository(session).mark_capture(
                self._user_id,
                self._session_id,
                status=status,
                language_mode=language_mode,
                engine=engine,
                last_seq=last_seq,
                duration_ms=duration_ms,
                finish=finish,
            )

    async def _guard_budget(self) -> None:
        async with unit_of_work(self._factory) as session:
            await UsageService(session, self._settings).ensure_within_budget(
                extra_stt_seconds=Decimal(1)
            )

    async def _record_audio(self) -> None:
        seconds = Decimal(self._pcm_bytes) / Decimal(SAMPLE_RATE_HZ * PCM_BYTES_PER_SAMPLE)
        self._pcm_bytes = 0
        if seconds <= 0:
            return
        async with unit_of_work(self._factory) as session:
            await UsageService(session, self._settings).record(
                kind="stt",
                model=self._settings.openai_stt_model,
                audio_seconds=seconds,
                user_id=self._user_id,
                session_id=self._session_id,
            )


def _ready(settings: Settings) -> ServerMessage:
    return {
        "type": "ready",
        "protocol": PROTOCOL_VERSION,
        "adapter": provider_name(settings),
        "limits": {
            "maxFrameBytes": settings.max_ws_frame_bytes,
            "vadSilenceMs": settings.vad_silence_ms,
            "maxUtteranceMs": settings.max_utterance_s * 1000,
            "sampleRate": SAMPLE_RATE_HZ,
            "maxSessionMinutes": settings.max_session_minutes,
        },
    }


def _error(code: str, message: str, recoverable: bool = True) -> ServerMessage:
    return {"type": "error", "code": code, "message": message, "recoverable": recoverable}
