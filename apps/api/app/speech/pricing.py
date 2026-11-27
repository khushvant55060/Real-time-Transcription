"""Published list prices used to estimate spend. These are not an invoice."""

from decimal import Decimal

# OpenAI pricing page, checked 27 Nov 2026.
STT_USD_PER_MINUTE: dict[str, Decimal] = {
    "gpt-live-transcribe": Decimal("0.017"),
}
# Vendor per-minute estimate for gpt-4o-mini-tts. Token rates are preferred
# when the response includes them: $0.60 / 1M text input, $12 / 1M audio output.
TTS_USD_PER_MINUTE: dict[str, Decimal] = {
    "gpt-4o-mini-tts": Decimal("0.015"),
}
TTS_TEXT_USD_PER_MILLION = Decimal("0.60")
TTS_AUDIO_USD_PER_MILLION = Decimal("12")
CHARS_PER_MINUTE = Decimal(1000)

PRICE_NOTE = (
    "Estimated from OpenAI list prices for calls this app records. "
    "It does not include use of the same key by another application."
)


def estimate_cost_usd(
    *,
    kind: str,
    model: str,
    audio_seconds: Decimal | None,
    char_count: int | None,
    input_tokens: int | None,
    output_tokens: int | None,
) -> Decimal | None:
    """Return an estimated USD cost, or None when the model has no known rate."""
    if kind == "tts" and output_tokens is not None:
        cost = Decimal(output_tokens) * TTS_AUDIO_USD_PER_MILLION / Decimal(1_000_000)
        if input_tokens is not None:
            cost += Decimal(input_tokens) * TTS_TEXT_USD_PER_MILLION / Decimal(1_000_000)
        return cost

    if kind == "stt":
        rate = STT_USD_PER_MINUTE.get(model)
        if rate is None or audio_seconds is None:
            return None
        return rate * audio_seconds / Decimal(60)

    rate = TTS_USD_PER_MINUTE.get(model)
    if rate is None or not char_count:
        return None
    return rate * Decimal(char_count) / CHARS_PER_MINUTE
