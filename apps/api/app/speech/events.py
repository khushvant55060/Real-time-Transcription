"""Events a speech adapter yields. OpenAI names stay inside the adapter."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class SttEvent:
    """One transcription signal for the live session service."""

    kind: Literal["interim", "committed", "final", "error"]
    turn_id: str
    text: str = ""
    recoverable: bool = True
