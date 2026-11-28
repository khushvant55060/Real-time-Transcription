"""Browser transcription socket. The ticket is the credential, not the access token."""

import json
import logging
from collections.abc import Mapping
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import get_settings
from app.db import SessionLocal, unit_of_work
from app.services.live import LiveRoom
from app.services.tickets import TicketService
from app.speech.factory import build_stt

router = APIRouter()
logger = logging.getLogger("vaaniflow.live")


@router.websocket("/ws/transcribe")
async def transcribe(websocket: WebSocket) -> None:
    """Run one live session. Messages are the set in the architecture."""
    await websocket.accept()
    settings = get_settings()
    origin = websocket.headers.get("origin")
    if origin is not None and origin not in settings.cors_origin_list:
        await _send_error(websocket, "FORBIDDEN", "This browser origin is not allowed.")
        await websocket.close()
        return
    factory = _factory(websocket)
    identity = await _consume(factory, websocket.query_params.get("ticket", ""))
    if identity is None:
        await _send_error(websocket, "UNAUTHORIZED", "This recording link has expired.")
        await websocket.close()
        return
    user_id, session_id = identity
    if not await _transcription_open(factory):
        await _send_error(
            websocket,
            "PAUSED",
            "Recording is paused. You can still read what you saved.",
        )
        await websocket.close()
        return
    room = LiveRoom(factory, settings, build_stt(settings), user_id, session_id)
    try:
        started = await _until_start(websocket, room)
        if started:
            await _conversation(websocket, room)
    except WebSocketDisconnect:
        return
    finally:
        await room.close()


def _factory(websocket: WebSocket) -> async_sessionmaker[AsyncSession]:
    stored = getattr(websocket.app.state, "session_factory", None)
    if isinstance(stored, async_sessionmaker):
        return stored
    return SessionLocal


async def _transcription_open(factory: async_sessionmaker[AsyncSession]) -> bool:
    from app.services.controls import load_controls

    async with unit_of_work(factory) as session:
        controls = await load_controls(session, get_settings())
        return controls.transcription_enabled


async def _consume(
    factory: async_sessionmaker[AsyncSession], raw_ticket: str
) -> tuple[Any, Any] | None:
    if not raw_ticket:
        return None
    async with unit_of_work(factory) as session:
        return await TicketService(session, get_settings()).consume(raw_ticket)


async def _until_start(websocket: WebSocket, room: LiveRoom) -> bool:
    message = await websocket.receive()
    if message.get("type") == "websocket.disconnect":
        return False
    payload = _json(message)
    if payload.get("type") != "start":
        await _send_error(websocket, "PROTOCOL", "The first message must start the recording.")
        await websocket.close()
        return False
    language = str(payload.get("languageMode") or "auto")
    raw_hints = payload.get("hintWords")
    hint_list: list[object] = raw_hints if isinstance(raw_hints, list) else []
    words = [str(word)[:40] for word in hint_list[:20]]
    error = await room.start(language, words)
    if error is not None:
        await websocket.send_json(error)
        await websocket.close()
        return False
    return True


async def _conversation(websocket: WebSocket, room: LiveRoom) -> None:
    import asyncio
    import time

    sender = _pump(websocket, room)
    last_heard = time.monotonic()
    timeout = get_settings().heartbeat_timeout_s
    try:
        while True:
            try:
                incoming = await asyncio.wait_for(websocket.receive(), timeout=5)
            except TimeoutError:
                if time.monotonic() - last_heard > timeout:
                    await room.interrupt()
                    return
                continue
            last_heard = time.monotonic()
            if incoming.get("type") == "websocket.disconnect":
                return
            try:
                if incoming.get("bytes") is not None:
                    await _audio(websocket, room, incoming["bytes"])
                else:
                    await _control(room, _json(incoming))
            except Exception:
                logger.exception("recording message failed")
                await _send_error(
                    websocket,
                    "SPEECH",
                    "The recording hit a problem. You can keep speaking or press Stop.",
                )
    finally:
        sender.cancel()


def _pump(websocket: WebSocket, room: LiveRoom) -> Any:
    import asyncio

    async def send() -> None:
        while True:
            message = await room.outgoing.get()
            if message is None:
                await websocket.close()
                return
            await websocket.send_json(message)

    return asyncio.create_task(send())


async def _audio(websocket: WebSocket, room: LiveRoom, frame: bytes) -> None:
    settings = get_settings()
    if len(frame) < 4 or len(frame) > settings.max_ws_frame_bytes:
        await _send_error(websocket, "FRAME", "That audio frame cannot be accepted.")
        return
    seq = int.from_bytes(frame[:4], "big")
    await room.audio(seq, frame[4:])


async def _control(room: LiveRoom, payload: dict[str, Any]) -> None:
    kind = str(payload.get("type", ""))
    if kind == "commit":
        await room.commit_turn(int(payload.get("startMs") or 0), int(payload.get("endMs") or 0))
    elif kind == "pause":
        await room.pause()
    elif kind == "resume":
        await room.resume()
    elif kind == "stop":
        await room.stop()
    elif kind == "ping":
        return
    else:
        await room.outgoing.put(
            {
                "type": "error",
                "code": "PROTOCOL",
                "message": "Unknown recording message.",
                "recoverable": False,
            }
        )


def _json(message: Mapping[str, Any]) -> dict[str, Any]:
    raw = message.get("text")
    if not isinstance(raw, str):
        return {}
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    if isinstance(loaded, dict):
        return loaded
    return {}


async def _send_error(websocket: WebSocket, code: str, message: str) -> None:
    await websocket.send_json(
        {"type": "error", "code": code, "message": message, "recoverable": False}
    )
