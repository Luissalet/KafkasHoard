"""Routes for the bundled web UI.

The dashboard has its own endpoint (it is what the app shows on entry); everything else goes through
``POST /api/ui/call`` with ``{name, arguments}``, which runs the same tool handlers the assistant uses, uncapped.
The request guard (same-origin JSON only) protects these routes; the Bearer token is for the MCP bridge.
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel, Field

from ..agent_tools import TOOLS_BY_NAME, tool_catalog
from ..hoard_link import family
from .deps import services, tool

router = APIRouter(prefix="/api")


class CallBody(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    arguments: dict[str, Any] | None = None


@router.get("/dashboard")
def dashboard(request: Request):
    return services(request).dashboard()


@router.post("/dashboard/visit")
def visit(request: Request):
    return services(request).mark_visit()


@router.get("/family/archive-source")
def archive_source(request: Request, uri: str, revision: str | None = None):
    source = tool(request, "family_file_revision_link", {"uri": uri, "revision": revision})
    return RedirectResponse(source["url"])


@router.get("/dossiers/{dossier}/calendar.ics")
def dossier_calendar(request: Request, dossier: str):
    calendar = tool(request, "kafka_dossier_calendar", {"dossier": dossier})
    return Response(calendar["ics"], media_type="text/calendar",
                    headers={"Content-Disposition": 'attachment; filename="dossier-deadlines.ics"'})


class OcrEngineBody(BaseModel):
    engine: str = Field(..., min_length=1, max_length=20)


@router.get("/ocr")
def ocr_report(request: Request):
    """The OCR engine report: installed engines, the chain, the chosen engine."""
    return services(request).ocr.status()


@router.post("/ocr/engine")
def ocr_choose_engine(request: Request, body: OcrEngineBody):
    """Choose the OCR engine (auto, indra, current): the «Motor de OCR» setting."""
    return tool(request, "ocr_engine", {"engine": body.engine})


@router.get("/ui/tools")
def ui_tools():
    return {"tools": [t["name"] for t in tool_catalog()]}


@router.post("/ui/call")
def ui_call(request: Request, body: CallBody):
    if body.name not in TOOLS_BY_NAME:
        return {"error": f"Unknown tool: {body.name}"}
    t0 = time.monotonic()
    ok, error = False, ""
    try:
        result = tool(request, body.name, body.arguments)
        ok = True
        return result
    except Exception as exc:  # noqa: BLE001 — re-raised: the app's exception handlers shape the response
        error = str(exc)[:200]
        raise
    finally:
        family.record_call(body.name, ok, int((time.monotonic() - t0) * 1000), caller="ui", error=error)
