"""A letter as a file, for the page (the rest goes through /api/ui/call)."""

from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import Response

from .. import letterdoc

router = APIRouter(prefix="/api")
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@router.get("/letters/{letter}/file.{ext}")
def file(request: Request, letter: str, ext: str, attachments: bool = False, inline: bool = False) -> Response:
    letters = request.app.state.services.letters
    data = letters.get(letter)
    body, mime = (letterdoc.docx(data), DOCX) if ext == "docx" else (letters.pdf(letter, attachments=attachments), "application/pdf")
    name = quote(f"{letters.name(data)}.{'docx' if ext == 'docx' else 'pdf'}")
    return Response(body, media_type=mime, headers={"Content-Disposition": f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{name}", "Cache-Control": "no-store"})
