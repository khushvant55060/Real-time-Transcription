"""Short-lived access tokens. Refresh tokens are random secrets, not JWTs."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt

from app.config import Settings
from app.errors import ServiceUnavailableError, UnauthorizedError

_ALGORITHM = "HS256"


def hash_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest stored for a refresh token."""
    return hashlib.sha256(raw_token.encode()).hexdigest()


def new_refresh_token() -> str:
    """Return a new unguessable refresh token."""
    return secrets.token_urlsafe(32)


def issue_access_token(user_id: uuid.UUID, settings: Settings) -> tuple[str, int]:
    """Return a signed access token and its lifetime in seconds.

    Raises:
        ServiceUnavailableError: the server has no JWT secret configured.
    """
    secret = _secret(settings)
    expires_in = settings.access_token_minutes * 60
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "typ": "access",
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
    }
    token = jwt.encode(payload, secret, algorithm=_ALGORITHM)
    return token, expires_in


def decode_access_token(token: str, settings: Settings) -> uuid.UUID:
    """Return the user id from an access token.

    Raises:
        UnauthorizedError: the token is missing, expired, or not an access token.
        ServiceUnavailableError: the server has no JWT secret configured.
    """
    secret = _secret(settings)
    try:
        payload = jwt.decode(token, secret, algorithms=[_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Sign in again.") from exc
    if payload.get("typ") != "access":
        raise UnauthorizedError("Sign in again.")
    try:
        return uuid.UUID(str(payload.get("sub")))
    except ValueError as exc:
        raise UnauthorizedError("Sign in again.") from exc


def _secret(settings: Settings) -> str:
    secret = settings.jwt_secret.get_secret_value()
    if not secret:
        raise ServiceUnavailableError("Sign-in is not configured on this server.")
    return secret
