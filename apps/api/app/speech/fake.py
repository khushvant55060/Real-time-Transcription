"""Scripted speech adapters. Tests and a missing API key use these."""

import asyncio
import math
from collections.abc import AsyncIterator

from app.domain import SAMPLE_RATE_HZ
from app.speech.events import SttEvent

_PRACTICE = "Practice phrase from the local speech adapter."


class FakeStt:
    """Yield a scripted interim and final each time the browser commits a phrase."""

    bills_usage = False

    def __init__(self, phrases: list[str] | None = None) -> None:
        self._phrases = phrases or [_PRACTICE]
        self._count = 0
        self._queue: asyncio.Queue[SttEvent | None] = asyncio.Queue()

    async def open(self, *, language_mode: str, hint_words: list[str]) -> None:
        """Accept the same arguments as the live adapter."""
        del language_mode, hint_words

    async def append_audio(self, pcm: bytes) -> None:
        """Accept a frame. The scripted adapter does not decode it."""
        del pcm

    async def commit(self) -> None:
        """Queue the next practice phrase for this turn."""
        self._count += 1
        text = self._phrases[(self._count - 1) % len(self._phrases)]
        turn_id = f"turn-{self._count}"
        partial = text[: max(1, len(text) // 2)]
        await self._queue.put(SttEvent("committed", turn_id))
        await self._queue.put(SttEvent("interim", turn_id, partial))
        await self._queue.put(SttEvent("final", turn_id, text))

    async def events(self) -> AsyncIterator[SttEvent]:
        """Yield queued events until close."""
        while True:
            event = await self._queue.get()
            if event is None:
                return
            yield event

    async def close(self) -> None:
        """Stop the event stream."""
        await self._queue.put(None)


class FakeTts:
    """Yield a short tone so the player can run without an OpenAI call."""

    bills_usage = False

    async def speak(self, text: str, voice: str) -> AsyncIterator[bytes]:
        """Yield one PCM16 buffer. The text is not stored."""
        del text, voice
        yield _tone()


def _tone(duration_s: float = 0.2, frequency: float = 440.0) -> bytes:
    count = int(SAMPLE_RATE_HZ * duration_s)
    samples = bytearray()
    for index in range(count):
        value = int(8000 * math.sin(2 * math.pi * frequency * index / SAMPLE_RATE_HZ))
        samples += int(value).to_bytes(2, "little", signed=True)
    return bytes(samples)
