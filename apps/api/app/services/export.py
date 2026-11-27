"""Turn a session into a TXT or PDF download. The file is not stored."""

import re
import uuid
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFoundError, ServiceUnavailableError
from app.models import TranscriptSegment
from app.repositories.sessions import SessionRepository

_FONTS = Path(__file__).resolve().parents[1] / "fonts"
_NAME = re.compile(r"[^A-Za-z0-9._-]+")


class ExportService:
    def __init__(self, session: AsyncSession) -> None:
        self._sessions = SessionRepository(session)

    async def build(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        *,
        export_format: str,
        version: str,
        timestamps: bool,
    ) -> tuple[bytes, str, str]:
        """Return file bytes, a media type, and a download name."""
        row = await self._sessions.get(user_id, session_id)
        if row is None:
            raise NotFoundError("Session not found.")
        segments = await self._sessions.segments_for(user_id, session_id)
        lines = [_line(segment, version, timestamps) for segment in segments]
        body = "\n\n".join(line for line in lines if line)
        filename = _safe_name(row.title)
        if export_format == "txt":
            text = f"{row.title}\n\n{body}\n"
            return text.encode("utf-8"), "text/plain; charset=utf-8", f"{filename}.txt"
        return _pdf(row.title, row.language_mode, body), "application/pdf", f"{filename}.pdf"


def _line(segment: TranscriptSegment, version: str, timestamps: bool) -> str:
    text = (
        segment.original_text
        if version == "original"
        else (segment.edited_text or segment.original_text)
    )
    text = text.strip()
    if not text:
        return ""
    if not timestamps:
        return text
    return f"[{_clock(segment.start_ms)}–{_clock(segment.end_ms)}] {text}"


def _clock(ms: int) -> str:
    total = max(ms, 0) // 1000
    return f"{total // 60:02d}:{total % 60:02d}"


def _safe_name(title: str) -> str:
    cleaned = _NAME.sub("-", title).strip("-")
    return cleaned[:80] or "transcript"


def _pdf(title: str, language_mode: str, body: str) -> bytes:
    latin = _FONTS / "NotoSans-Regular.ttf"
    devanagari = _FONTS / "NotoSansDevanagari-Regular.ttf"
    if not latin.is_file() or not devanagari.is_file():
        raise ServiceUnavailableError("Export fonts are not installed.")
    pdf = FPDF()
    pdf.add_font("Noto", "", str(latin))
    pdf.add_font("NotoDev", "", str(devanagari))
    pdf.set_fallback_fonts(["NotoDev"])
    pdf.add_page()
    pdf.set_font("Noto", size=18)
    pdf.multi_cell(0, 10, title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Noto", size=11)
    pdf.multi_cell(0, 7, f"Language: {language_mode}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(4)
    pdf.multi_cell(0, 7, body or "No phrases yet.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    return bytes(pdf.output())
