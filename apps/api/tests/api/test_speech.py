"""Tickets, live finals, phrase edits, and read-aloud without an OpenAI call."""

import asyncio
import json
from typing import Any
from uuid import UUID

from app.config import get_settings
from app.services.live import LiveRoom
from app.speech.fake import FakeStt
from tests.conftest import Api

_PASSWORD = "correct-horse-1"


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _user(api: Api, email: str) -> tuple[str, str]:
    response = await api.client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": _PASSWORD},
    )
    assert response.status_code == 201
    body = response.json()
    return str(body["access_token"]), str(body["user"]["id"])


async def _recording(api: Api, token: str) -> dict[str, Any]:
    response = await api.client.post(
        "/api/v1/sessions",
        headers=_bearer(token),
        json={"language_mode": "hinglish", "text_only": False, "title": "Live"},
    )
    assert response.status_code == 201, response.text
    payload: dict[str, Any] = response.json()
    return payload


async def test_ticket_is_single_use_and_hidden_from_other_users(api: Api) -> None:
    token, _user_id = await _user(api, "live@example.com")
    other, _other_id = await _user(api, "other-live@example.com")
    created = await _recording(api, token)
    issued = await api.client.post(
        f"/api/v1/sessions/{created['id']}/ws-ticket",
        headers=_bearer(token),
    )
    assert issued.status_code == 200
    assert issued.json()["expires_in"] == 30
    raw = issued.json()["ticket"]
    first = await _consume(api, raw)
    second = await _consume(api, raw)
    foreign = await api.client.post(
        f"/api/v1/sessions/{created['id']}/ws-ticket",
        headers=_bearer(other),
    )
    assert first is not None
    assert second is None
    assert foreign.status_code == 404


async def test_fake_commit_saves_a_final(api: Api) -> None:
    token, user_id = await _user(api, "phrase@example.com")
    created = await _recording(api, token)
    room = LiveRoom(
        api._factory,
        get_settings(),
        FakeStt(["Aaj hum caching ke baare mein baat karenge"]),
        UUID(user_id),
        UUID(created["id"]),
    )
    assert await room.start("hinglish", ["caching"]) is None
    await room.audio(1, b"\x00\x01" * 48)
    await room.commit_turn(0, 900)
    messages = await _collect(room)
    finals = [message for message in messages if message.get("type") == "final"]
    assert finals[0]["text"] == "Aaj hum caching ke baare mein baat karenge"
    assert finals[0]["language"] == "latin"
    detail = await api.client.get(f"/api/v1/sessions/{created['id']}", headers=_bearer(token))
    assert detail.json()["segments"][0]["original_text"].startswith("Aaj")
    await room.stop()


async def test_edit_conflict_and_revert(api: Api) -> None:
    token, user_id = await _user(api, "edit@example.com")
    created = await _recording(api, token)
    room = LiveRoom(
        api._factory,
        get_settings(),
        FakeStt(["Hello caching"]),
        UUID(user_id),
        UUID(created["id"]),
    )
    assert await room.start("en", []) is None
    await room.commit_turn(0, 400)
    await _collect(room)
    await room.stop()
    detail = await api.client.get(f"/api/v1/sessions/{created['id']}", headers=_bearer(token))
    segment = detail.json()["segments"][0]
    edited = await api.client.patch(
        f"/api/v1/segments/{segment['id']}",
        headers=_bearer(token),
        json={"version": segment["version"], "text": "Hello cache"},
    )
    assert edited.status_code == 200
    stale = await api.client.patch(
        f"/api/v1/segments/{segment['id']}",
        headers=_bearer(token),
        json={"version": segment["version"], "text": "too late"},
    )
    assert stale.status_code == 409
    reverted = await api.client.post(
        f"/api/v1/segments/{segment['id']}/revert",
        headers=_bearer(token),
        json={"version": edited.json()["version"]},
    )
    assert reverted.status_code == 200
    assert reverted.json()["edited_text"] is None
    assert reverted.json()["original_text"] == "Hello caching"


async def test_read_aloud_streams_pcm_without_storing_it(api: Api) -> None:
    token, _user_id = await _user(api, "voice@example.com")
    response = await api.client.post(
        "/api/v1/tts/stream",
        headers=_bearer(token),
        json={"text": "Hello from the studio. Second sentence."},
    )
    assert response.status_code == 200
    lines = [json.loads(line) for line in response.text.splitlines() if line]
    assert lines[-1]["done"] is True
    assert lines[0]["sampleRate"] == 24000
    assert lines[0]["pcmBase64"]
    usage = await api.scalar("SELECT count(*) FROM usage_events")
    assert usage == 0
    wav = await api.client.post(
        "/api/v1/tts/synthesize",
        headers=_bearer(token),
        json={"text": "Short line."},
    )
    assert wav.status_code == 200
    assert wav.content.startswith(b"RIFF")


async def test_voices_include_the_disclosure(api: Api) -> None:
    token, _user_id = await _user(api, "voices@example.com")
    response = await api.client.get("/api/v1/tts/voices", headers=_bearer(token))
    assert response.status_code == 200
    assert "marin" in response.json()["voices"]
    assert "AI-generated" in response.json()["disclosure"]


async def _consume(api: Api, raw: str) -> tuple[str, str] | None:
    from app.services.tickets import TicketService

    async with api._factory() as session:
        found = await TicketService(session, get_settings()).consume(raw)
        await session.commit()
    if found is None:
        return None
    return str(found[0]), str(found[1])


async def _collect(room: LiveRoom) -> list[dict[str, object]]:
    found: list[dict[str, object]] = []
    while True:
        message = await asyncio.wait_for(room.outgoing.get(), timeout=2)
        if message is None or message.get("type") == "final":
            if message is not None:
                found.append(message)
            break
        found.append(message)
    return found
