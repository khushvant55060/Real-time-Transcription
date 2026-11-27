"""Cost estimates do not need a database."""

from decimal import Decimal

from app.speech.pricing import estimate_cost_usd


def test_live_transcription_price_for_one_minute() -> None:
    cost = estimate_cost_usd(
        kind="stt",
        model="gpt-live-transcribe",
        audio_seconds=Decimal(60),
        char_count=None,
        input_tokens=None,
        output_tokens=None,
    )
    assert cost == Decimal("0.017")


def test_tts_uses_token_rates_when_the_response_has_them() -> None:
    cost = estimate_cost_usd(
        kind="tts",
        model="gpt-4o-mini-tts",
        audio_seconds=None,
        char_count=20,
        input_tokens=1_000_000,
        output_tokens=1_000_000,
    )
    assert cost == Decimal("12.60")


def test_tts_falls_back_to_the_per_minute_estimate() -> None:
    cost = estimate_cost_usd(
        kind="tts",
        model="gpt-4o-mini-tts",
        audio_seconds=None,
        char_count=1000,
        input_tokens=None,
        output_tokens=None,
    )
    assert cost == Decimal("0.015")


def test_unknown_model_has_no_invented_price() -> None:
    cost = estimate_cost_usd(
        kind="stt",
        model="some-future-model",
        audio_seconds=Decimal(30),
        char_count=None,
        input_tokens=None,
        output_tokens=None,
    )
    assert cost is None
