"""Cloudflare Turnstile. Used only when the owner turns the check on."""

import httpx

from app.errors import ForbiddenError

_SITEVERIFY = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


async def verify_turnstile(token: str | None, secret: str, ip: str) -> None:
    """Refuse sign-up when the person check is on and the token does not pass."""
    if not secret:
        raise ForbiddenError("Sign-up is unavailable.")
    if not token:
        raise ForbiddenError("Confirm you are a person, then try again.")
    async with httpx.AsyncClient(timeout=5) as client:
        response = await client.post(
            _SITEVERIFY,
            data={"secret": secret, "response": token, "remoteip": ip},
        )
    try:
        body = response.json()
    except ValueError as exc:
        raise ForbiddenError("The person check failed. Try again.") from exc
    if not isinstance(body, dict) or body.get("success") is not True:
        raise ForbiddenError("The person check failed. Try again.")
