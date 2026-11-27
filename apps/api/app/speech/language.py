"""Language mode becomes the hint sent to live transcription."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TranscriptionHint:
    languages: list[str]
    prompt: str | None
    keywords: list[str] | None


def transcription_hint(language_mode: str, hint_words: list[str]) -> TranscriptionHint:
    """Map a VaaniFlow language mode to languages, a prompt, and keywords."""
    if language_mode == "hi":
        languages = ["hi"]
        prompt = None
    elif language_mode == "en":
        languages = ["en"]
        prompt = None
    else:
        languages = ["hi", "en"]
        prompt = "The speech mixes Hindi and English." if language_mode == "hinglish" else None
    keywords = hint_words or None
    return TranscriptionHint(languages=languages, prompt=prompt, keywords=keywords)
