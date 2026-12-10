"""Build related-item questions from the local document title and the personal scope."""

from __future__ import annotations

import asyncio
import re
from typing import Any, Optional
from urllib.parse import quote, unquote

from .hoard_link import fam_open, fam_related

APP = "kafka"
SCOPE = {"sphere": "personal"}
URI_PREFIX = "hoard://kafka/document/"
RELATED_TIMEOUT_S = 4.0
TITLE_CHARS = 120


def document_uri(doc_id: Any) -> str:
    """The document's URI in the central memory (the importer's form)."""
    return URI_PREFIX + quote(str(doc_id), safe="")


def doc_id_of(uri: Any) -> Optional[str]:
    parsed = fam_open.parse(uri)
    if not parsed or not parsed["uri"].startswith(URI_PREFIX):
        return None
    ident = unquote(parsed["uri"][len(URI_PREFIX):])
    return ident if ident and ident not in {".", ".."} and not any(c in ident for c in "/\\") else None


def _clip(value: Any, limit: int) -> str:
    text = " ".join(str(value or "").split())
    return text[:limit].rstrip()


# An optional label ("Ref.", "Nº", "Expediente:") and then a token that mixes letters and digits (REF-2026-0331,
# ES9121000418450200051332, 1234ABC) or a run of five or more digits, grouped or not (12345678, 000 123 456).
_LABEL = r"(?:\b(?:ref(?:erencia|erence)?|n[º°o]|num(?:ero|ber)?|número|expediente|exp|pedido|order|id|cups|iban|nif|cif|dni|nie)\.?\s*[:#]?\s*)?"
_MIXED = r"(?=[\w./-]{4,})(?=[\w./-]*\d)(?=[\w./-]*[^\W\d_])[^\W_][\w./-]*[^\W_]"
_DIGITS = r"\d(?:[ .\-/]?\d){4,}"
_IDENT = re.compile(r"(?<![\w])" + _LABEL + r"(?:" + _MIXED + r"|" + _DIGITS + r")(?![\w])", re.IGNORECASE)
_SEPARATORS = re.compile(r"\s*(?:[·|,;:#/]|\s-\s|\s–\s|\s—\s)(?:\s*(?:[·|,;:#/]|-|–|—))*\s*")
_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[^\W\d_]+")
_ADDRESS = re.compile(r"\b(?:calle|avenida|plaza|paseo|camino|ronda|carretera|c/)\s+[^·|,;\n]{1,70}?\s+\d{1,5}\b", re.IGNORECASE)
_EDGES = " ·|,;:#/-–—.()[]"


def scrub(value: Any, doc: Optional[dict[str, Any]] = None) -> str:
    """Remove known identifying fields and tokens that look like identifiers."""
    text = " ".join(str(value or "").split())
    for key in ("ref", "order_ref", "issuer", "item"):
        own = str((doc or {}).get(key) or ((doc or {}).get("facts") or {}).get(key) or "").strip()
        if len(own) >= 3:
            text = re.sub(r"(?<![\w])" + _LABEL + re.escape(own) + r"(?![\w])", " ", text, flags=re.IGNORECASE)
    text = _IDENT.sub(" ", _ADDRESS.sub(" ", _EMAIL.sub(" ", text)))
    parts = [p.strip(_EDGES) for p in _SEPARATORS.split(text)]
    seps = _SEPARATORS.findall(text)
    out = ""
    for i, part in enumerate(parts):
        if not part:
            continue
        if out:
            sep = seps[i - 1].strip()[:1] if i - 1 < len(seps) else ""
            out += (" " + sep + " ") if sep and sep not in ",;:" else (sep + " " if sep else " ")
        out += part
    return " ".join(out.split()).strip(_EDGES)


def question_for(store: Any, uri: Any) -> Optional[dict[str, str]]:
    """Use only the saved title of a visible document. Never trust query text from the browser."""
    ident = doc_id_of(uri)
    doc = store.find_document(ident) if ident else None
    if not doc or doc["state"] == "archived" or private_document(doc):
        return None
    title = _clip(scrub(doc.get("title"), doc), TITLE_CHARS)
    return {"uri": document_uri(doc["id"]), "title": title}


def private_document(doc: dict[str, Any]) -> bool:
    return any(str(tag).strip().casefold() in {"private", "privado", "privada"} for tag in doc.get("tags") or [])


def install(app: Any) -> dict[str, Any]:
    """The shared routes (open, element) plus Kafka's own ``GET /api/family/related`` in front of the shared one."""
    from starlette.responses import JSONResponse

    installed = fam_related.install_fastapi(app, scope=SCOPE, exclude_app=APP)

    async def related_route(request: Any) -> Any:
        q = request.query_params
        try:
            limit = int(q.get("limit") or fam_related.DEFAULT_LIMIT)
        except ValueError:
            limit = fam_related.DEFAULT_LIMIT
        svc = request.app.state.services
        asked = await asyncio.to_thread(question_for, svc.store, q.get("uri"))
        if asked is None:
            body = fam_related.declined()
        else:
            body = await asyncio.to_thread(fam_related.related, **asked, scope=SCOPE, exclude_app=APP, limit=limit,
                                           timeout_s=RELATED_TIMEOUT_S)
        return JSONResponse(body, headers={"Cache-Control": "no-store"})

    routes = app.router.routes
    before = len(routes)
    app.add_route(fam_related.RELATED_PATH, related_route, methods=["GET"], include_in_schema=False)
    ours = routes[before:]
    del routes[before:]
    routes[0:0] = ours                  # ahead of the shared route of the same path (and of the SPA catch-all)
    return {**installed, "question": "document title", "scope": SCOPE}
