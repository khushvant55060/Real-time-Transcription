"""Read-aloud routes. The response audio is not written to the database."""

from fastapi import APIRouter
from fastapi.responses import Response, StreamingResponse

from app.api.deps import CurrentUser, DbSession, SettingsDep
from app.schemas.speech import SpeechIn, VoicesOut
from app.services.tts import SpeechRequest, TtsService

router = APIRouter()


def _request(body: SpeechIn) -> SpeechRequest:
    return SpeechRequest(
        text=body.text,
        session_id=body.session_id,
        start_seq=body.start_seq,
        end_seq=body.end_seq,
        voice=body.voice,
        speed=body.speed,
        version=body.version,
    )


@router.get("/tts/voices", response_model=VoicesOut)
async def list_voices(user: CurrentUser, session: DbSession, settings: SettingsDep) -> VoicesOut:
    del user
    payload = TtsService(session, settings).voices()
    return VoicesOut(voices=payload[0], disclosure=payload[1])


@router.post("/tts/stream")
async def stream_speech(
    body: SpeechIn,
    user: CurrentUser,
    session: DbSession,
    settings: SettingsDep,
) -> StreamingResponse:
    service = TtsService(session, settings)
    return StreamingResponse(
        service.stream(user.id, _request(body)),
        media_type="application/x-ndjson",
    )


@router.post("/tts/synthesize")
async def synthesize_speech(
    body: SpeechIn,
    user: CurrentUser,
    session: DbSession,
    settings: SettingsDep,
) -> Response:
    wav = await TtsService(session, settings).synthesize(user.id, _request(body))
    return Response(content=wav, media_type="audio/wav")
