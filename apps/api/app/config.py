"""Application settings. Secrets stay in the environment."""

from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Runtime configuration loaded from the environment and the root .env file."""

    model_config = SettingsConfigDict(
        env_file=_ROOT_ENV,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str
    database_test_url: str | None = None
    openai_api_key: SecretStr = SecretStr("")
    jwt_secret: SecretStr = SecretStr("")
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    cookie_secure: bool = True
    cors_origins: str = "http://127.0.0.1:5173"
    daily_cost_usd: Decimal = Decimal("1.00")
    daily_stt_seconds: int = 3600
    daily_tts_chars: int = 20_000
    speech_provider: str = "auto"
    openai_stt_model: str = "gpt-live-transcribe"
    openai_tts_model: str = "gpt-4o-mini-tts"
    openai_tts_voice: str = "marin"
    vad_silence_ms: int = 700
    max_utterance_s: int = 25
    max_session_minutes: int = 60
    max_concurrent_sessions: int = 2
    tts_max_chars: int = 4096
    ws_ticket_seconds: int = 30
    max_ws_frame_bytes: int = 262_144
    heartbeat_timeout_s: int = 30
    auth_rate_per_minute: int = 10
    ticket_rate_per_minute: int = 30
    signup_per_hour: int = 5
    password_failure_limit: int = 10
    password_lock_minutes: int = 15
    owner_email: str = ""
    turnstile_site_key: str = ""
    turnstile_secret: SecretStr = SecretStr("")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    # Required fields are loaded from the environment, not from this call.
    return Settings()  # type: ignore[call-arg]
