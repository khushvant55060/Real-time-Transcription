"""Tag a phrase by the scripts present in its letters."""

import re

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_LATIN = re.compile(r"[A-Za-z]")


def script_tag(text: str) -> str:
    """Return devanagari, latin, or mixed. Text with neither is latin."""
    has_devanagari = _DEVANAGARI.search(text) is not None
    has_latin = _LATIN.search(text) is not None
    if has_devanagari and has_latin:
        return "mixed"
    if has_devanagari:
        return "devanagari"
    return "latin"
