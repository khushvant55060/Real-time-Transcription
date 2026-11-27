"""Choose the speech adapter. `auto` uses OpenAI only when a key is configured."""

from app.config import Settings
from app.speech.fake import FakeStt, FakeTts
from app.speech.openai_stt import OpenAiStt
from app.speech.openai_tts import OpenAiTts


def provider_name(settings: Settings) -> str:
    """Return `openai` or `fake` for the ready message and the adapters."""
    chosen = settings.speech_provider.strip().lower()
    if chosen == "openai":
        return "openai"
    if chosen == "fake":
        return "fake"
    if settings.openai_api_key.get_secret_value().strip():
        return "openai"
    return "fake"


def build_stt(settings: Settings) -> FakeStt | OpenAiStt:
    """Return the live transcription adapter for this process."""
    if provider_name(settings) == "openai":
        return OpenAiStt(settings)
    return FakeStt()


def build_tts(settings: Settings) -> FakeTts | OpenAiTts:
    """Return the read-aloud adapter for this process."""
    if provider_name(settings) == "openai":
        return OpenAiTts(settings)
    return FakeTts()
