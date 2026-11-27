"""Register, login, refresh rotation, and account deletion."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.domain import TTS_VOICES
from app.errors import ConflictError, NotFoundError, UnauthorizedError, ValidationFailed
from app.models import RefreshToken, User
from app.repositories.refresh_tokens import RefreshTokenRepository
from app.repositories.users import UserRepository
from app.schemas.auth import AuthOut, MePatch, UserOut
from app.security.passwords import hash_password, verify_dummy_password, verify_password
from app.security.tokens import (
    hash_token,
    issue_access_token,
    new_refresh_token,
)

_LOGIN_FAILED = "Email or password is incorrect."


@dataclass(frozen=True)
class IssuedAuth:
    body: AuthOut
    refresh_token: str


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._db = session
        self._users = UserRepository(session)
        self._tokens = RefreshTokenRepository(session)
        self._settings = settings

    async def register(
        self, email: str, password: str, display_name: str | None, user_agent: str | None
    ) -> IssuedAuth:
        """Create an account and sign it in.

        Raises:
            ConflictError: the email is already registered.
        """
        normalised = email.lower()
        if await self._users.get_active_by_email(normalised) is not None:
            raise ConflictError("An account with this email already exists.")
        user = User(
            email=normalised,
            password_hash=hash_password(password),
            display_name=display_name or None,
            settings={},
        )
        try:
            async with self._db.begin_nested():
                await self._users.add(user)
        except IntegrityError as exc:
            raise ConflictError("An account with this email already exists.") from exc
        return await self._issue(user, user_agent)

    async def login(self, email: str, password: str, user_agent: str | None) -> IssuedAuth:
        """Sign in with email and password.

        Raises:
            UnauthorizedError: the email or password does not match.
        """
        user = await self._users.get_active_by_email(email.lower())
        if user is None:
            verify_dummy_password(password)
            raise UnauthorizedError(_LOGIN_FAILED)
        if not verify_password(password, user.password_hash):
            raise UnauthorizedError(_LOGIN_FAILED)
        return await self._issue(user, user_agent)

    async def refresh(self, raw_token: str | None, user_agent: str | None) -> IssuedAuth:
        """Rotate a refresh token and return a new access token.

        A revoked token revokes the rest of its family.

        Raises:
            UnauthorizedError: the cookie is missing, expired, or already used.
        """
        if not raw_token:
            raise UnauthorizedError("Sign in again.")
        row = await self._tokens.get_by_hash(hash_token(raw_token))
        if row is None:
            raise UnauthorizedError("Sign in again.")
        if row.revoked_at is not None:
            await self._tokens.revoke_family(row.family_id)
            await self._db.commit()
            raise UnauthorizedError("This session was already used. Sign in again.")
        expires_at = row.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= datetime.now(UTC):
            raise UnauthorizedError("Sign in again.")
        user = await self._users.get_active_by_id(row.user_id)
        if user is None:
            raise UnauthorizedError("Sign in again.")
        await self._tokens.revoke(row.id, row.user_id)
        return await self._issue(user, user_agent, family_id=row.family_id)

    async def logout(self, raw_token: str | None) -> None:
        """Revoke the presented refresh token. Missing cookies still succeed."""
        if not raw_token:
            return
        row = await self._tokens.get_by_hash(hash_token(raw_token))
        if row is None or row.revoked_at is not None:
            return
        await self._tokens.revoke(row.id, row.user_id)

    async def logout_all(self, user_id: uuid.UUID) -> None:
        """Revoke every refresh token for this account."""
        await self._tokens.revoke_all(user_id)

    async def profile(self, user: User) -> UserOut:
        """Return the public profile."""
        return _user_out(user)

    async def update_profile(self, user: User, patch: MePatch) -> UserOut:
        """Apply a profile or settings change."""
        if "display_name" in patch.model_fields_set:
            user.display_name = patch.display_name or None
        if patch.settings is not None:
            user.settings = _merge_settings(dict(user.settings or {}), patch)
        saved = await self._users.save(user)
        return _user_out(saved)

    async def delete_account(self, user_id: uuid.UUID) -> None:
        """Remove the account and the rows that belong to it.

        Raises:
            NotFoundError: the account is already gone.
        """
        removed = await self._users.delete_account(user_id)
        if not removed:
            raise NotFoundError("Account not found.")

    async def _issue(
        self,
        user: User,
        user_agent: str | None,
        family_id: uuid.UUID | None = None,
    ) -> IssuedAuth:
        access, expires_in = issue_access_token(user.id, self._settings)
        raw = new_refresh_token()
        await self._tokens.add(
            RefreshToken(
                user_id=user.id,
                token_hash=hash_token(raw),
                family_id=family_id or uuid.uuid4(),
                expires_at=datetime.now(UTC) + timedelta(days=self._settings.refresh_token_days),
                user_agent=user_agent,
            )
        )
        return IssuedAuth(
            body=AuthOut(
                access_token=access,
                expires_in=expires_in,
                user=_user_out(user),
            ),
            refresh_token=raw,
        )


def _user_out(user: User) -> UserOut:
    settings = user.settings if isinstance(user.settings, dict) else {}
    return UserOut(
        id=user.id,
        email=str(user.email),
        display_name=user.display_name,
        settings=settings,
    )


def _merge_settings(current: dict[str, object], patch: MePatch) -> dict[str, object]:
    incoming = patch.settings
    if incoming is None:
        return current
    fields = incoming.model_fields_set
    if "language_mode" in fields and incoming.language_mode is not None:
        current["language_mode"] = incoming.language_mode
    if "theme" in fields and incoming.theme is not None:
        current["theme"] = incoming.theme
    if "voice" in fields:
        if incoming.voice:
            if incoming.voice not in TTS_VOICES:
                raise ValidationFailed("Choose a voice from the list.")
            current["voice"] = incoming.voice
        else:
            current.pop("voice", None)
    if "speed" in fields and incoming.speed is not None:
        current["speed"] = incoming.speed
    return current
