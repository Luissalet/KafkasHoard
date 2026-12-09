"""«Related across the family» on a document's detail view: what the other apps know about this paper.

The shared package (``hoard_link.fam_related``) asks the central memory and serves the ``<hoard-related>`` element.
Kafka adds two rules of its own on top of :func:`fam_related.install_fastapi`:

* **The question is built here, from the stored document**, never from what the page sends: the title, the issuer,
  the kind and the item (at most :data:`TEXT_CHARS` characters). The page text of a paper (OCR, amounts, references,
  names) never travels; ``text`` and ``title`` from the browser are ignored for a known document. A URI that names no
  document of this app falls back to the page's title alone, cut to :data:`TITLE_CHARS`, still without its text.
* **The scope is imposed**: every Kafka document lives in the personal sphere (the memory's importer and
  ``mopple_read`` use the same rule), so the page's ``scope`` parameter is ignored and Kafka itself is left out.

``GET /api/family/related/open`` and ``GET /api/family/related.js`` are the shared ones."""

from __future__ import annotations

import asyncio
from typing import Any, Optional
from urllib.parse import quote, unquote

from . import model as M
from .hoard_link import fam_related

APP = "kafka"
SCOPE = {"sphere": "personal"}
URI_PREFIX = "hoard://kafka/document/"
TEXT_CHARS = 160
TITLE_CHARS = 120


def document_uri(doc_id: Any) -> str:
    """The document's URI in the central memory (the importer's form)."""
    return URI_PREFIX + quote(str(doc_id), safe="")


def doc_id_of(uri: Any) -> Optional[str]:
    text = str(uri or "").strip()
    if not text.startswith(URI_PREFIX):
        return None
    ident = unquote(text[len(URI_PREFIX):]).strip()
    return ident or None


def _clip(value: Any, limit: int) -> str:
    text = " ".join(str(value or "").split())
    return text[:limit].rstrip()


def question_for(store: Any, uri: Any, page_title: Any = None, lang: str = "es") -> dict[str, Any]:
    """``{"uri", "title", "text"}``: what is asked for this document. Only fields of the record are used: title,
    issuer, kind label and item. Never the page text, the notes, the amounts or the references."""
    ident = doc_id_of(uri)
    doc = store.find_document(ident) if ident else None
    if not doc:
        return {"uri": None, "title": _clip(page_title, TITLE_CHARS) or None, "text": None}
    parts = [doc.get("issuer"), M.kind_label(doc.get("kind") or "", lang) if doc.get("kind") else "", doc.get("item")]
    text = _clip(" · ".join(_clip(p, 80) for p in parts if p and str(p).strip()), TEXT_CHARS)
    return {"uri": document_uri(doc["id"]), "title": _clip(doc.get("title"), TITLE_CHARS) or None, "text": text or None}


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
        lang = "es"
        try:
            lang = svc.engine.lang()
        except Exception:  # noqa: BLE001 - the label language is cosmetic
            pass
        asked = await asyncio.to_thread(question_for, svc.store, q.get("uri"), q.get("title"), lang)
        body = await asyncio.to_thread(fam_related.related, uri=asked["uri"], title=asked["title"], text=asked["text"],
                                       scope=SCOPE, exclude_app=APP, limit=limit)
        return JSONResponse(body, headers={"Cache-Control": "no-store"})

    routes = app.router.routes
    before = len(routes)
    app.add_route(fam_related.RELATED_PATH, related_route, methods=["GET"], include_in_schema=False)
    ours = routes[before:]
    del routes[before:]
    routes[0:0] = ours                  # ahead of the shared route of the same path (and of the SPA catch-all)
    return {**installed, "question": "document fields", "scope": SCOPE}
