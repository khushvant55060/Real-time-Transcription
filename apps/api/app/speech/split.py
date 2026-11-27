"""Split read-aloud text under the Speech API character cap."""

import re

_SENTENCE = re.compile(r"(?<=[.!?।])\s+")


def split_speech(text: str, limit: int) -> list[str]:
    """Return sentence pieces, then hard splits, each at most `limit` characters."""
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    chunks: list[str] = []
    current = ""
    for part in _SENTENCE.split(cleaned):
        if len(part) > limit:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(part[index : index + limit] for index in range(0, len(part), limit))
            continue
        if current and len(current) + 1 + len(part) > limit:
            chunks.append(current)
            current = part
        else:
            current = f"{current} {part}".strip()
    if current:
        chunks.append(current)
    return chunks
