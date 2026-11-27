"""Speech helpers that do not touch the database."""

import json

import pytest

from app.speech.language import transcription_hint
from app.speech.openai_stt import OpenAiStt
from app.speech.split import split_speech


class _ScriptedSocket:
    def __init__(self, incoming: list[dict[str, object]]) -> None:
        self.sent: list[dict[str, object]] = []
        self._incoming = [json.dumps(item) for item in incoming]

    async def send(self, raw: str) -> None:
        loaded = json.loads(raw)
        assert isinstance(loaded, dict)
        self.sent.append(loaded)

    async def recv(self) -> str:
        if not self._incoming:
            import asyncio

            await asyncio.sleep(10)
        return self._incoming.pop(0)

    async def close(self) -> None:
        return None


def test_split_keeps_pieces_under_the_cap() -> None:
    pieces = split_speech("One sentence. " + ("word " * 30), limit=40)
    assert pieces
    assert all(len(piece) <= 40 for piece in pieces)


def test_hinglish_hint_names_both_languages() -> None:
    hint = transcription_hint("hinglish", ["VaaniFlow"])
    assert hint.languages == ["hi", "en"]
    assert hint.prompt is not None
    assert hint.keywords == ["VaaniFlow"]


@pytest.mark.asyncio
async def test_openai_events_match_on_item_id() -> None:
    from app.config import get_settings

    socket = _ScriptedSocket(
        [
            {
                "type": "conversation.item.input_audio_transcription.delta",
                "item_id": "item_9",
                "delta": "Hel",
            },
            {"type": "input_audio_buffer.committed", "item_id": "item_9"},
            {
                "type": "conversation.item.input_audio_transcription.completed",
                "item_id": "item_9",
                "transcript": "Hello",
            },
        ]
    )

    async def connect() -> _ScriptedSocket:
        return socket

    settings = get_settings()
    adapter = OpenAiStt(settings, connect)
    adapter._socket = socket
    adapter._accept(
        {
            "type": "conversation.item.input_audio_transcription.completed",
            "item_id": "item_9",
            "transcript": "Hello",
        }
    )
    event = await adapter._queue.get()
    assert event is not None
    assert event.kind == "final"
    assert event.turn_id == "item_9"
    assert event.text == "Hello"
    await adapter._send({"type": "input_audio_buffer.commit"})
    assert socket.sent[0]["type"] == "input_audio_buffer.commit"
