"""Register, login, refresh rotation, and account deletion."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.domain import TTS_VOICES
from app.errors import (
    ConflictError,
    ForbiddenError,
    LoginDenied,
    NotFoundError,
    UnauthorizedError,
    ValidationFailed,
)
from app.models import RefreshToken, User
from app.repositories.controls import ControlsRepository
from app.repositories.refresh_tokens import RefreshTokenRepository
from app.repositories.users import UserRepository
from app.schemas.auth import AuthOut, MePatch, UserOut
from app.security.client_ip import ClientInfo
from app.security.passwords import hash_password, verify_dummy_password, verify_password
from app.security.rate_limit import clear_password_failures
from app.security.tokens import (
    hash_token,
    issue_access_token,
    new_refresh_token,
)
from app.services.audit import AuditService
from app.services.roles import user_is_owner

_LOGIN_FAILED = "Email or password is incorrect."
_PAUSED = "This account is paused."
_LOCKED = "Sign-in is temporarily unavailable."
_SIGNUP_PAUSED = "Sign-up is paused."
_SIGNUP_LOCKED = "Sign-up is temporarily unavailable."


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
        self._audit = AuditService(session)
        self._controls = ControlsRepository(session)

    async def register(
        self,
        email: str,
        password: str,
        display_name: str | None,
        info: ClientInfo,
    ) -> IssuedAuth:
        """Create an account and sign it in.

        Raises:
            ConflictError: the email is already registered.
            ForbiddenError: sign-up is paused or the site is locked.
        """
        controls = await self._controls.get_or_create(self._settings)
        if controls.emergency_lock:
            raise ForbiddenError(_SIGNUP_LOCKED)
        if not controls.signup_enabled:
            raise ForbiddenError(_SIGNUP_PAUSED)
        normalised = email.lower()
        if await self._users.get_active_by_email(normalised) is not None:
            raise ConflictError("An account with this email already exists.")
        user = User(
            email=normalised,
            password_hash=hash_password(password),
            display_name=display_name or None,
            settings={},
            is_owner=user_is_owner_email(normalised, self._settings),
        )
        try:
            async with self._db.begin_nested():
                await self._users.add(user)
        except IntegrityError as exc:
            raise ConflictError("An account with this email already exists.") from exc
        await self._audit.write(
            action="signup",
            actor=user,
            ip=info.ip,
            user_agent=info.user_agent,
        )
        return await self._issue(user, info.user_agent)

    async def login(self, email: str, password: str, info: ClientInfo) -> IssuedAuth:
        """Sign in with email and password.

        Raises:
            LoginDenied: the email or password does not match.
            UnauthorizedError: the account is paused or member sign-in is locked.
        """
        user = await self._users.get_active_by_email(email.lower())
        if user is None or not verify_password(password, user.password_hash):
            if user is None:
                verify_dummy_password(password)
            raise LoginDenied(_LOGIN_FAILED)
        if user.suspended_at is not None:
            raise UnauthorizedError(_PAUSED)
        await self._remember_owner(user)
        if (
            await self._controls.get_or_create(self._settings)
        ).emergency_lock and not user_is_owner(user, self._settings):
            raise UnauthorizedError(_LOCKED)
        await clear_password_failures(self._db, str(user.email))
        user.last_seen_at = datetime.now(UTC)
        await self._audit.write(action="login", actor=user, ip=info.ip, user_agent=info.user_agent)
        return await self._issue(user, info.user_agent)

    async def refresh(self, raw_token: str | None, user_agent: str | None) -> IssuedAuth:
        """Rotate a refresh token and return a new access token.

        A revoked token revokes the rest of its family.

        Raises:
            UnauthorizedError: the cookie is missing, expired, already used, or no longer allowed.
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
        if user.suspended_at is not None:
            raise UnauthorizedError(_PAUSED)
        await self._remember_owner(user)
        if (
            await self._controls.get_or_create(self._settings)
        ).emergency_lock and not user_is_owner(user, self._settings):
            raise UnauthorizedError(_LOCKED)
        await self._tokens.revoke(row.id, row.user_id)
        return await self._issue(user, user_agent, family_id=row.family_id)

    async def logout(self, raw_token: str | None, info: ClientInfo) -> None:
        """Revoke the presented refresh token. Missing cookies still succeed."""
        if not raw_token:
            return
        row = await self._tokens.get_by_hash(hash_token(raw_token))
        if row is None or row.revoked_at is not None:
            return
        await self._tokens.revoke(row.id, row.user_id)
        user = await self._users.get_active_by_id(row.user_id)
        await self._audit.write(
            action="logout",
            actor=user,
            actor_email=str(user.email) if user is not None else None,
            ip=info.ip,
            user_agent=info.user_agent,
        )

    async def logout_all(self, user: User, info: ClientInfo) -> None:
        """Revoke every refresh token for this account."""
        await self._tokens.revoke_all(user.id)
        await self._audit.write(
            action="logout_all", actor=user, ip=info.ip, user_agent=info.user_agent
        )

    async def profile(self, user: User) -> UserOut:
        """Return the public profile."""
        await self._remember_owner(user)
        return _user_out(user, self._settings)

    async def update_profile(self, user: User, patch: MePatch) -> UserOut:
        """Apply a profile or settings change."""
        if "display_name" in patch.model_fields_set:
            user.display_name = patch.display_name or None
        if patch.settings is not None:
            user.settings = _merge_settings(dict(user.settings or {}), patch)
        saved = await self._users.save(user)
        return _user_out(saved, self._settings)

    async def delete_account(self, user: User, info: ClientInfo) -> None:
        """Remove the account and the rows that belong to it.

        Raises:
            NotFoundError: the account is already gone.
        """
        await self._audit.write(
            action="account_deleted",
            actor=user,
            target_type="user",
            target_id=user.id,
            ip=info.ip,
            user_agent=info.user_agent,
            detail={"email": str(user.email)},
        )
        removed = await self._users.delete_account(user.id)
        if not removed:
            raise NotFoundError("Account not found.")

    async def _remember_owner(self, user: User) -> None:
        configured = self._settings.owner_email.strip().casefold()
        if configured and str(user.email).casefold() == configured and not user.is_owner:
            user.is_owner = True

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
                user=_user_out(user, self._settings),
            ),
            refresh_token=raw,
        )


def user_is_owner_email(email: str, settings: Settings) -> bool:
    configured = settings.owner_email.strip().casefold()
    return bool(configured) and email.casefold() == configured


def _user_out(user: User, settings: Settings) -> UserOut:
    stored = user.settings if isinstance(user.settings, dict) else {}
    return UserOut(
        id=user.id,
        email=str(user.email),
        display_name=user.display_name,
        is_owner=user_is_owner(user, settings),
        settings=stored,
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
