"""Account request and response models."""

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)
    display_name: str | None = Field(default=None, max_length=80)
    turnstile_token: str | None = Field(default=None, max_length=2048)


class LoginIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)


class SettingsPatch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    language_mode: Literal["auto", "hi", "en", "hinglish"] | None = None
    theme: Literal["light", "dark"] | None = None
    voice: str | None = Field(default=None, max_length=40)
    speed: float | None = Field(default=None, ge=0.75, le=1.5)


class MePatch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    display_name: str | None = Field(default=None, max_length=80)
    settings: SettingsPatch | None = None


class UserOut(BaseModel):
    id: UUID
    email: str
    display_name: str | None
    is_owner: bool
    settings: dict[str, Any]


class AuthOut(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    user: UserOut


class AuthStatusOut(BaseModel):
    signup_enabled: bool
    turnstile_site_key: str | None = None


class ProductOut(BaseModel):
    transcription_enabled: bool
    read_aloud_enabled: bool


class MonthUsageOut(BaseModel):
    transcription_seconds: str
    read_aloud_characters: int
