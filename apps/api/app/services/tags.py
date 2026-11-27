"""Normalise tag names before they are stored."""

from app.domain import MAX_TAG_LENGTH, MAX_TAGS
from app.errors import ValidationFailed


def clean_tags(names: list[str]) -> list[str]:
    """Return trimmed, de-duplicated tag names.

    Raises:
        ValidationFailed: a tag is too long or there are too many.
    """
    cleaned: list[str] = []
    seen: set[str] = set()
    for name in names:
        text = " ".join(name.split())
        if not text:
            continue
        if "\x00" in text:
            raise ValidationFailed("A tag contains an unsupported character.")
        if len(text) > MAX_TAG_LENGTH:
            raise ValidationFailed("Tags must be 40 characters or fewer.")
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(text)
    if len(cleaned) > MAX_TAGS:
        raise ValidationFailed("A session can have at most 20 tags.")
    return cleaned
