"""Agent tools (and the UI's calls) over the local legislation corpus: status and sync, find a norm, read an article as it was in force
on a date and its history, cite the norms a filed paper rests on, and report the cited articles that changed (see law.py)."""

from __future__ import annotations

import time
from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from . import model as M
from .hoard_link.agentkit import Empty, Tool, ann as _ann
from .law import ALIASES, ATTRIBUTION, EXCERPT, LawError

READ_TIMEOUT_S = 300


def _d(first: str, detail: str = "", synonyms: str = "") -> str:
    assert len(first) <= 110, first
    return "\n".join([first] + ([detail] if detail else []) + (["Sinónimos: " + synonyms] if synonyms else []))


class LawSyncArgs(BaseModel):
    full: bool = Field(False, description="Rebuild the whole index instead of adding the new reforms only.")


class LawFindArgs(BaseModel):
    query: str = Field(..., min_length=1, max_length=200, description="«Ley 39/2015», «RDL 6/2015», «Orden HFP/417/2017», an alias (lpac, lau, lcs, "
                       "código civil, ley de tráfico) or words of the title; a BOE id (BOE-A-2015-10565) goes straight to it.")
    limit: int = Field(8, ge=1, le=25)


class LawArticleArgs(BaseModel):
    norm: str = Field(..., min_length=1, max_length=200, description="BOE id, number («Ley 50/1980») or alias of the norm.")
    article: str = Field("", max_length=80, description="«30», «22», «veintidós», «9 bis», «disposición adicional tercera». Empty: list the articles.")
    date: str = Field("", max_length=10, description="YYYY-MM-DD: the text in force on that day (a paper's date). Empty: today.")
    words: str = Field("", max_length=120, description="Without article: only the articles whose text has all these words.")


class LawHistoryArgs(BaseModel):
    norm: str = Field(..., min_length=1, max_length=200, description="BOE id, number or alias of the norm.")
    article: str = Field(..., min_length=1, max_length=80, description="The article whose versions you want.")
    limit: int = Field(12, ge=1, le=30)


class LawCiteArgs(BaseModel):
    doc: str = Field(..., min_length=1, max_length=60, description="Document id (d_…).")
    refresh: bool = Field(False, description="Read the paper again and replace the citations found automatically (manual ones stay).")
    norm: str = Field("", max_length=200, description="Add this norm by hand (BOE id, number or alias) instead of searching.")
    article: str = Field("", max_length=80, description="With norm: the article to add.")
    text: bool = Field(False, description="Include each cited article's text as it read on the paper's date (capped).")


class LawUncite(BaseModel):
    citation: int = Field(..., ge=1, description="Citation id from kafka_law_cite.")


class LawChangesArgs(BaseModel):
    notify: bool = Field(False, description="Also send one notice per newly changed article (what the daily check does).")
    all_papers: bool = Field(False, description="Include archived papers too.")


# ---------------------------------------------------------------- helpers
def _resolve(svc: Any, norm: str) -> str:
    hits = svc.law.find(norm, limit=1)
    if not hits:
        raise LawError("not_found", f"No norm matches «{norm}».", "Try the number («Ley 39/2015»), an alias or words of the title.")
    return hits[0]["id"]


def _paper_date(doc: dict[str, Any]) -> str:
    day = (doc.get("issue_date") or "")[:10]
    if len(day) == 10:
        return day
    return datetime.fromtimestamp(float(doc.get("created_ts") or time.time())).date().isoformat()


def _open_doc_ids(svc: Any, include_archived: bool) -> Optional[set[str]]:
    if include_archived:
        return None
    return {r["id"] for r in svc.db.query("SELECT id FROM documents WHERE state != ?", (M.ARCHIVED,))}


def cite(svc: Any, doc_id: str, refresh: bool = False) -> list[dict[str, Any]]:
    doc = svc.store.document(doc_id)
    text = "\n".join(p["text"] for p in svc.store.pages(doc_id))
    deadlines = svc.store.deadlines(doc_id=doc_id, include_archived=True)
    if refresh:
        svc.db.execute("DELETE FROM law_citations WHERE doc_id = ? AND origin != 'manual'", (doc_id,))
    return svc.law.cite_document(doc, deadlines, f"{doc.get('title', '')}\n{text}", on=_paper_date(doc), clock=svc.clock, refresh=refresh)


def check_changes(svc: Any, notify: bool = True, include_archived: bool = False) -> dict[str, Any]:
    changed = svc.law.changes(_open_doc_ids(svc, include_archived))
    sent = 0
    if notify:
        from .engine import DEADLINE_CHANNELS
        for c in changed:
            if not c.get("new"):
                continue
            doc = svc.store.find_document(c["doc_id"]) or {}
            event = {"id": f"law:{c['id']}:{c['changed']['commit']}", "type": "law_changed", "severity": "medium",
                     "title": f"Cambió {c['label']} de {c['norm']}"[:200],
                     "summary": f"«{doc.get('title', '')}» citaba la versión de {c['version_date']}; en vigor desde {c['changed']['effective']}.",
                     "url": svc.engine.link_to(c["doc_id"]) if doc else c["url"], "bus": "kafka.law_changed",
                     "data": {"doc_id": c["doc_id"], "norm": c["norm"], "article": c["article"], "effective": c["changed"]["effective"]}}
            if svc.engine._send(event, list(DEADLINE_CHANNELS), doc_id=c["doc_id"], deadline_id=None, dedupe=event["id"]):
                sent += 1
    return {"changed": changed, "count": len(changed), "notified": sent}


def sync_and_check(svc: Any) -> dict[str, Any]:
    """The daily job: new reforms, index, then the changed citations of open papers (one notice each)."""
    out = svc.law.sync()
    svc.db.set_setting("law.last_sync", datetime.fromtimestamp(svc.clock()).isoformat(timespec="seconds"))
    out["changes"] = check_changes(svc, notify=True)["count"] if svc.db.one("SELECT 1 FROM law_citations LIMIT 1") else 0
    return out


def _trim(text: str, cap: int = EXCERPT * 4) -> str:
    return text if len(text) <= cap else text[:cap].rstrip() + " […]"


# ---------------------------------------------------------------- tools
def run_status(svc: Any, _: Empty) -> dict[str, Any]:
    out = svc.law.status()
    out["aliases"] = sorted({v[1] for v in ALIASES.values() if v[1]})
    out["citations"] = int(svc.db.one("SELECT COUNT(*) AS n FROM law_citations")["n"])
    return out


def run_sync(svc: Any, a: LawSyncArgs) -> dict[str, Any]:
    if a.full and svc.law.available():
        out = svc.law.index(full=True)
        svc.db.set_setting("law.last_sync", datetime.fromtimestamp(svc.clock()).isoformat(timespec="seconds"))
        return {**out, "status": svc.law.status()}
    out = sync_and_check(svc)
    return {**out, "status": svc.law.status()}


def run_find(svc: Any, a: LawFindArgs) -> dict[str, Any]:
    hits = svc.law.find(a.query, limit=a.limit)
    return {"query": a.query, "norms": hits, "count": len(hits),
            "hint": "" if hits else "Nothing matched: try the number («Ley 39/2015»), an alias or fewer words."}


def run_article(svc: Any, a: LawArticleArgs) -> dict[str, Any]:
    norm_id = _resolve(svc, a.norm)
    if not a.article.strip():
        if a.words.strip():
            return {"norm": svc.law.norm(norm_id), "date": a.date or date.today().isoformat(), "matches": svc.law.search(norm_id, a.words, a.date)}
        listing = svc.law.articles(norm_id, a.date)
        listing["count"] = len(listing["articles"])
        return listing
    out = svc.law.article(norm_id, a.article, a.date)
    out["text"] = _trim(out["text"])
    return out


def run_history(svc: Any, a: LawHistoryArgs) -> dict[str, Any]:
    out = svc.law.article_history(_resolve(svc, a.norm), a.article, limit=a.limit)
    for v in out["versions"]:
        v["text"] = _trim(v["text"], EXCERPT * 3)
    return out


def run_cite(svc: Any, a: LawCiteArgs) -> dict[str, Any]:
    if not svc.law.available() or not svc.law.count():
        raise LawError("missing", "The legislation corpus is not on this computer yet.", "Run kafka_law_sync once (about 170 MB).")
    doc = svc.store.document(a.doc)
    if a.norm.strip():
        norm_id = _resolve(svc, a.norm)
        if a.article.strip():
            svc.law.article(norm_id, a.article, _paper_date(doc))        # fails clearly when the article is not there
        svc.law.add_citation(doc["id"], norm_id, a.article, on=_paper_date(doc), origin="manual", note="Añadida a mano", clock=svc.clock)
        rows = svc.law.citations(doc["id"])
    else:
        rows = cite(svc, doc["id"], refresh=a.refresh)
    if a.text:
        for c in rows:
            if c["article"]:
                try:
                    c["text"] = _trim(svc.law.article(c["norm"], c["article"], c["as_of"])["text"], EXCERPT)
                except LawError as exc:
                    c["text"] = ""
                    c["error"] = exc.message
    return {"doc": doc["id"], "date": _paper_date(doc), "citations": rows, "count": len(rows), "attribution": ATTRIBUTION,
            "note": "Kafka cita el texto consolidado del BOE vigente en la fecha del papel; no es asesoramiento jurídico."}


def run_uncite(svc: Any, a: LawUncite) -> dict[str, Any]:
    if not svc.law.remove_citation(a.citation):
        raise LawError("not_found", f"No citation {a.citation}.", "List them with kafka_law_cite.")
    return {"removed": a.citation}


def run_changes(svc: Any, a: LawChangesArgs) -> dict[str, Any]:
    return check_changes(svc, notify=a.notify, include_archived=a.all_papers)


TOOLS: list[Tool] = [
    Tool("kafka_law_status", _d("Local Spanish legislation corpus: present, norms, newest reform, last sync. Estado de las leyes.",
         "The corpus is the consolidated BOE in Markdown with its history, kept on this computer.", "leyes descargadas, BOE local, corpus legal"),
         Empty, _ann(True), run_status),
    Tool("kafka_law_sync", _d("Download new reforms of Spanish law, index them and flag cited articles that changed. Actualizar leyes.",
         "The first run clones the corpus (commits only, about 170 MB); later runs fetch only what is new. Daily on its own while law.auto_sync is on.",
         "actualizar BOE, descargar legislación, sincronizar leyes"), LawSyncArgs, _ann(False, idempotent=True, open_world=True), run_sync, timeout_s=1800),
    Tool("kafka_law_find", _d("Find a Spanish norm by number, alias or title words. Buscar una ley.",
         "«Ley 39/2015», «RDL 6/2015», «Orden HFP/417/2017», lpac, lau, lcs, código civil, ley de tráfico, or words of the title.",
         "qué ley es, buscar ley, buscar real decreto, BOE"), LawFindArgs, _ann(True), run_find),
    Tool("kafka_law_article", _d("A law's article as in force on a date, with the reform that set it. Artículo vigente en una fecha.",
         "Without article it lists the articles (or, with words, those that contain them). changed_since says if it reads differently today.",
         "qué dice el artículo, artículo vigente, texto de la ley, cita legal"), LawArticleArgs, _ann(True), run_article, timeout_s=READ_TIMEOUT_S),
    Tool("kafka_law_history", _d("Every version of one article of a Spanish law, oldest first. Historial de un artículo.",
         "Each version with its entry into force, the reform (BOE id and link) and its text.", "cómo ha cambiado el artículo, reformas, versiones"),
         LawHistoryArgs, _ann(True), run_history, timeout_s=READ_TIMEOUT_S),
    Tool("kafka_law_cite", _d("The norms a filed paper rests on, frozen at its date (or add one). Base legal de un papel.",
         "Rules behind its deadlines (fines, appeals, insurance, warranty, tax, rent) plus the norms its text names, each as it read on the paper's date.",
         "base legal, qué ley aplica, citar artículo, normativa de la multa"), LawCiteArgs, _ann(False, idempotent=True, draft_safe=True), run_cite,
         timeout_s=READ_TIMEOUT_S),
    Tool("kafka_law_uncite", _d("Remove one law citation from a paper. Quitar una cita legal.", synonyms="borrar cita, quitar norma"),
         LawUncite, _ann(False, destructive=True, idempotent=True), run_uncite),
    Tool("kafka_law_changes", _d("Cited articles of open papers that read differently in force today. Normas citadas que cambiaron.",
         "notify=true also sends one notice per new change, like the daily check.", "ha cambiado la ley, reforma que afecta, aviso de cambio legal"),
         LawChangesArgs, _ann(False, idempotent=True), run_changes, timeout_s=READ_TIMEOUT_S),
]
