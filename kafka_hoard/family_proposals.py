"""Changes an assistant proposes on a paper or a deadline: the person keeps or discards each one where it is.

A paper is read as its data plus its deadlines, so one errand can fix an amount, move a date and add a deadline together. Keeping a
change goes through the same functions as the editors (``engine.update_document``, ``engine.update_deadline``): what is kept counts as
corrected by hand, and the deadlines of the paper are worked out again from it."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from .errors import KafkaError
from .hoard_link import fam_proposals

DOC_FIELDS = {"title": ("Título", "Title"), "kind": ("Tipo", "Kind"), "issuer": ("Emisor", "Issuer"), "ref": ("Referencia", "Reference"),
              "amount": ("Importe", "Amount"), "issue_date": ("Fecha", "Date"), "period_from": ("Periodo desde", "Period from"),
              "period_to": ("Periodo hasta", "Period to"), "item": ("Producto", "Item"), "tags": ("Etiquetas", "Tags"), "notes": ("Notas", "Notes"),
              "state": ("Estado", "State")}
DEADLINE_FIELDS = {"title": ("título", "title"), "date": ("fecha", "date"), "kind": ("tipo", "kind"), "amount": ("importe", "amount"),
                   "recurring": ("repetición", "repeats"), "remind": ("avisos", "reminders"), "notes": ("notas", "notes"), "state": ("estado", "state")}
#: what a deleted deadline needs to come back as it was
KEPT = ("basis", "evidence", "page", "confidence", "key", "auto", "rule", "url", "source_ref")
REHEARSE = {"doc_update", "deadline_add", "deadline_update", "deadline_delete", "doc_get", "docs_list", "deadline_get", "deadlines_list", "deadline_explain",
            "letter_update", "letter_get"}
#: these also mark what was corrected by hand, work dates out again or update a deadline another app keeps here: their own undo knows
OWN_UNDO = {"doc_update", "deadline_add", "deadline_update", "deadline_delete"}
COVERS = {"documents", "deadlines", "letters", "pages_fts", "pages_fts_*", "series"}
MISSING = fam_proposals.MISSING


def _deadline_doc(t: dict[str, Any]) -> dict[str, Any]:
    return {"id": t["id"], **{k: t.get(k) for k in DEADLINE_FIELDS}, **{k: t.get(k) for k in KEPT}}


def load_document(svc: Any, did: str) -> Optional[dict[str, Any]]:
    doc = svc.store.find_document(did)
    if doc is None:
        return None
    return {**{k: doc.get(k) for k in DOC_FIELDS}, "deadlines": [_deadline_doc(t) for t in svc.store.doc_deadlines(did)]}


def load_deadline(svc: Any, tid: str) -> Optional[dict[str, Any]]:
    t = svc.store.find_deadline(tid)
    return _deadline_doc(t) if t else None


def _set_deadline(svc: Any, tid: str, field: str, value: Any) -> None:
    if field in ("amount", "kind"):
        svc.store.update_deadline(tid, **{field: value}, edited=True)
    else:
        svc.engine.update_deadline(tid, {field: value})


def apply_document(svc: Any, ref: Any, value: Any) -> Optional[str]:
    if ref.parts[0] != "deadlines":
        svc.engine.update_document(ref.id, {ref.parts[0]: "" if value is None else value})
        return None
    return _apply_deadline(svc, ref.parts[1], ref.parts[2:], value, ref.id)


def _apply_deadline(svc: Any, tid: str, parts: tuple[str, ...], value: Any, doc_id: Optional[str]) -> Optional[str]:
    if parts:
        _set_deadline(svc, tid, parts[0], value)
    elif value is MISSING:
        svc.store.delete_deadline(tid)
    else:
        fields = {k: value.get(k) for k in (*DEADLINE_FIELDS, *KEPT) if value.get(k) is not None}
        made = svc.store.create_deadline(**{**fields, "id": value.get("id") or tid, "doc_id": doc_id})
        return f"deadlines/{made['id']}" if doc_id else None
    return None


def apply_deadline(svc: Any, ref: Any, value: Any) -> None:
    _apply_deadline(svc, ref.id, ref.parts, value, None)


LETTER_FIELDS = {"subject": ("Asunto", "Subject"), "to_name": ("Para", "To"), "to_address": ("Dirección", "Address"), "place": ("Lugar", "Place"),
                 "date": ("Fecha", "Date"), "body": ("Texto", "Text")}


def load_letter(svc: Any, lid: str) -> Optional[dict[str, Any]]:
    try:
        x = svc.letters.row(lid)
    except KafkaError:
        return None
    return {k: x[k] for k in LETTER_FIELDS}


def apply_letter(svc: Any, ref: Any, value: Any) -> None:
    svc.letters.update(ref.id, {ref.parts[0]: value or ""})


def _label(lang: str, doc: Any, path: str) -> str:
    parts, at = path.split("/"), 1 if lang == "en" else 0
    if parts[0] != "deadlines":
        return DOC_FIELDS.get(parts[0], (parts[0],) * 2)[at] if "deadlines" in (doc or {}) else DEADLINE_FIELDS.get(parts[0], (parts[0],) * 2)[at].capitalize()
    row = next((t for t in (doc or {}).get("deadlines", []) if t["id"] == parts[1]), None)
    name = row["title"] if row else ("Deadline" if at else "Plazo")
    return f"{name} · {DEADLINE_FIELDS.get(parts[2], (parts[2],) * 2)[at]}" if len(parts) > 2 else name


def _things(svc: Any, name: str, arguments: dict[str, Any], result: Any) -> Iterable[str]:
    if arguments.get("letter"):
        return [f"hoard://kafka/letter/{arguments['letter']}"]
    tid = str(arguments.get("deadline") or "")
    if tid and not name.startswith("letter_"):
        t = svc.store.find_deadline(tid)
        doc = (t or {}).get("doc_id")
        return [f"hoard://kafka/document/{doc}" if doc else f"hoard://kafka/deadline/{tid}"]
    if arguments.get("doc"):
        return [f"hoard://kafka/document/{arguments['doc']}"]
    made = (result or {}).get("deadline") if isinstance(result, dict) and name == "deadline_add" else None
    if isinstance(made, dict) and made.get("id"):
        return [f"hoard://kafka/deadline/{made['id']}"]
    return []


def build(app: Any, tools: Any, call: Any) -> fam_proposals.Proposals:
    config = app.state.config
    svc = lambda: app.state.services  # noqa: E731
    lang = lambda: "en" if svc().setting("ui.language") == "en" else "es"  # noqa: E731
    proposals = fam_proposals.Proposals(config.data_dir, app="kafka", ctx=svc, sandbox=lambda s: s.db.transaction())
    proposals.kind("document", load=load_document, apply=apply_document, title=lambda s, i: s.store.document(i)["title"],
                   label=lambda doc, path: _label(lang(), doc, path), url=lambda i, path: f"/#/documentos/{i}")
    proposals.kind("deadline", load=load_deadline, apply=apply_deadline, title=lambda s, i: s.store.deadline(i)["title"],
                   label=lambda doc, path: _label(lang(), doc, path), url=lambda i, path: f"/#/plazos/{i}", whole=True)
    proposals.kind("letter", load=load_letter, apply=apply_letter, title=lambda s, i: s.letters.row(i)["subject"],
                   label=lambda doc, path: LETTER_FIELDS.get(path, (path, path))[1 if lang() == "en" else 0], url=lambda i, path: f"/#/escritos/{i}")
    proposals.tools(tools, call=lambda s, name, args: call(s, name, args), rehearse=REHEARSE, covers=COVERS,
                    things=lambda name, args, result: _things(svc(), name, args, result), own_undo=OWN_UNDO)
    return proposals
