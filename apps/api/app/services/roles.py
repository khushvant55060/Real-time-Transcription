"""Whether an account is an owner. The Render email and the database flag both count."""

from app.config import Settings
from app.models import User


def user_is_owner(user: User, settings: Settings) -> bool:
    configured = settings.owner_email.strip().casefold()
    email = str(user.email).casefold()
    return bool(user.is_owner) or (bool(configured) and email == configured)


def is_configured_owner(user: User, settings: Settings) -> bool:
    configured = settings.owner_email.strip().casefold()
    return bool(configured) and str(user.email).casefold() == configured
