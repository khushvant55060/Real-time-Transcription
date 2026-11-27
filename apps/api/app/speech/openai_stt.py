"""OpenAI Realtime transcription. The browser never sees this socket."""

import asyncio
import base64
import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from app.config import Settings
from app.errors import ServiceUnavailableError
from app.speech.events import SttEvent
from app.speech.language import transcription_hint

logger = logging.getLogger("vaaniflow.stt")

_REALTIME_URL = "wss://api.openai.com/v1/realtime?intent=transcription"
Connect = Callable[..., Awaitable[Any]]


class OpenAiStt:
    """One transcription socket. Events are matched by item id inside this class."""

    bills_usage = True

    def __init__(self, settings: Settings, connect: Connect | None = None) -> None:
        self._settings = settings
        self._connect = connect
        self._socket: Any = None
        self._reader: asyncio.Task[None] | None = None
        self._queue: asyncio.Queue[SttEvent | None] = asyncio.Queue()
        self._ready = asyncio.Event()
        self._open_error: str | None = None
        self._generation = 0

    async def open(self, *, language_mode: str, hint_words: list[str]) -> None:
        """Connect and wait until the transcription session is ready for audio."""
        key = self._settings.openai_api_key.get_secret_value().strip()
        if not key:
            raise ServiceUnavailableError("Live transcription is not configured.")
        self._ready = asyncio.Event()
        self._open_error = None
        self._generation += 1
        generation = self._generation
        self._socket = await self._open_socket(key)
        hint = transcription_hint(language_mode, hint_words)
        transcription: dict[str, object] = {
            "model": self._settings.openai_stt_model,
            "delay": "low",
            "languages": hint.languages,
        }
        if hint.prompt:
            transcription["prompt"] = hint.prompt
        if hint.keywords:
            transcription["keywords"] = hint.keywords
        self._reader = asyncio.create_task(self._read(generation))
        await self._send(
            {
                "type": "session.update",
                "session": {
                    "type": "transcription",
                    "audio": {
                        "input": {
                            "format": {"type": "audio/pcm", "rate": 24000},
                            "transcription": transcription,
                            "turn_detection": None,
                        }
                    },
                },
            }
        )
        try:
            await asyncio.wait_for(self._ready.wait(), timeout=10)
        except TimeoutError as exc:
            raise ServiceUnavailableError("Live transcription did not start.") from exc
        if self._open_error:
            raise ServiceUnavailableError(self._open_error)

    async def append_audio(self, pcm: bytes) -> None:
        """Forward one PCM16 frame."""
        await self._send(
            {
                "type": "input_audio_buffer.append",
                "audio": base64.b64encode(pcm).decode("ascii"),
            }
        )

    async def commit(self) -> None:
        """Ask for a final transcript of the audio buffered since the last commit."""
        await self._send({"type": "input_audio_buffer.commit"})

    async def events(self) -> AsyncIterator[SttEvent]:
        """Yield mapped events until the socket closes."""
        while True:
            event = await self._queue.get()
            if event is None:
                return
            yield event

    async def close(self) -> None:
        """Close the provider socket and stop the reader."""
        self._generation += 1
        reader = self._reader
        self._reader = None
        if reader is not None:
            reader.cancel()
        socket = self._socket
        self._socket = None
        if socket is not None:
            await socket.close()
        await self._queue.put(None)

    async def _open_socket(self, key: str) -> Any:
        if self._connect is not None:
            return await self._connect()
        import websockets

        return await websockets.connect(
            _REALTIME_URL,
            additional_headers={"Authorization": f"Bearer {key}"},
            open_timeout=10,
            max_size=8_000_000,
            ping_interval=None,
        )

    async def _send(self, payload: dict[str, object]) -> None:
        if self._socket is None:
            raise ServiceUnavailableError("Live transcription is not connected.")
        await self._socket.send(json.dumps(payload))

    async def _read(self, generation: int) -> None:
        try:
            while self._socket is not None and generation == self._generation:
                raw = await self._socket.recv()
                if isinstance(raw, bytes):
                    continue
                self._accept(json.loads(raw))
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning("transcription socket closed")
            if generation == self._generation:
                await self._queue.put(
                    SttEvent("error", "", "Live transcription stopped.", recoverable=True)
                )
        finally:
            if generation == self._generation:
                await self._queue.put(None)

    def _accept(self, event: dict[str, Any]) -> None:
        kind = str(event.get("type", ""))
        turn_id = str(event.get("item_id", ""))
        if kind == "session.updated":
            self._ready.set()
        elif kind == "conversation.item.input_audio_transcription.delta":
            self._queue.put_nowait(SttEvent("interim", turn_id, str(event.get("delta", ""))))
        elif kind == "input_audio_buffer.committed":
            self._queue.put_nowait(SttEvent("committed", turn_id))
        elif kind == "conversation.item.input_audio_transcription.completed":
            self._queue.put_nowait(SttEvent("final", turn_id, str(event.get("transcript", ""))))
        elif kind in {"conversation.item.input_audio_transcription.failed", "error"}:
            message = _provider_message(event)
            logger.warning("transcription provider error: %s", message)
            if not self._ready.is_set():
                self._open_error = message
                self._ready.set()
            self._queue.put_nowait(SttEvent("error", turn_id, message, recoverable=True))


def _provider_message(event: dict[str, Any]) -> str:
    payload = event.get("error")
    if isinstance(payload, dict):
        message = payload.get("message")
        if isinstance(message, str) and message.strip():
            return message.strip()[:180]
    return "Live transcription failed."
