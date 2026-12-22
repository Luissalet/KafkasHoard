"""What Kafka holds, for the other apps: papers, deadlines, dossiers and price series (``x-family.materials``).

``things`` lists them, ``preview`` shows their content and ``material`` exports them (the original, its text, an expense, a calendar).
The formats of a paper depend on the paper: only what it can really give is offered.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from . import letterdoc
from . import model as M
from . import readers
from .errors import KafkaError
from .hoard_link import fam_materials as fm
from .hoard_link.ics import build_ics
from .hoard_link.dates import parse_iso
from .hoard_link.money import format_money
from .util import human_day

OFFICE = {"docx": "document/docx", "pptx": "document/pptx"}
IMAGES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
#: papers that say what somebody pays
PAID = (M.INVOICE, M.RECEIPT, M.BILL, M.INSURANCE, M.SUBSCRIPTION, M.FINE, M.TAX)


def _uri(kind: str, ident: str) -> str:
    return f"hoard://kafka/{kind}/{ident}"


def _digest(*parts: Any) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def page_image(svc: Any, doc: dict[str, Any], number: int = 1) -> Path:
    """The page drawn once and kept in the cache (PDF and images)."""
    path = svc.files.path_of(doc["file_sha"], doc["file_ext"]) if doc.get("file_sha") else None
    if path is None or not path.is_file():
        raise KafkaError("not_found", "The stored file is missing." if path else "This document has no stored file.")
    if number < 1 or number > max(1, int(doc.get("pages") or 1)):
        raise KafkaError("not_found", f"The document has {doc.get('pages') or 1} page(s).")
    ext = (doc.get("file_ext") or "").lower()
    cache = svc.config.cache_dir / "pages"
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / f"{doc['id']}-{number}.png"
    if target.is_file():
        return target
    try:
        if ext == "pdf":
            target.write_bytes(readers.render_pdf_page(path.read_bytes(), number))
            return target
        if ext in readers.IMAGE_EXT and number == 1:
            from PIL import Image, ImageOps
            with Image.open(path) as im:
                ImageOps.exif_transpose(im).convert("RGB").save(target, "PNG")
            return target
    except Exception as exc:  # noqa: BLE001
        target.unlink(missing_ok=True)
        raise KafkaError("unsupported", f"The page could not be drawn ({type(exc).__name__}).") from exc
    raise KafkaError("unsupported", "Only PDFs and images have page previews.")


def image_pdf(svc: Any, doc: dict[str, Any]) -> Path:
    """A photographed or scanned paper as a one-page PDF, made once."""
    target = svc.config.cache_dir / "pages" / f"{doc['id']}.pdf"
    if not target.is_file():
        from PIL import Image
        with Image.open(page_image(svc, doc, 1)) as im:
            im.convert("RGB").save(target, "PDF", resolution=150)
    return target


class Materials:
    def __init__(self, services: Any):
        self._services = services

    @property
    def svc(self) -> Any:
        return self._services()

    @property
    def lang(self) -> str:
        return "en" if self.svc.setting("ui.language") == "en" else "es"

    def _tr(self, es: str, en: str) -> str:
        return en if self.lang == "en" else es

    def _day(self, iso: str) -> str:
        day = parse_iso(iso)
        return human_day(day, self.lang != "en") if day else ""

    # ------------------------------------------------------------------ things
    def things(self, q: Any) -> list[dict[str, Any]]:
        svc, store, out = self.svc, self.svc.store, []
        since = q.since.timestamp() if q.since else 0.0
        wanted = lambda kind: q.kinds is None or kind in q.kinds  # noqa: E731
        with svc.db.lock:
            if wanted("document"):
                found = {h["doc_id"] for h in store.search(q.text, limit=100)} if q.text and not q.id else set()
                if q.id:
                    rows = [store.find_document(q.id)]
                else:
                    ids = [r["id"] for r in svc.db.query(
                        "SELECT id FROM documents WHERE state != 'archived' AND updated_ts >= ? ORDER BY updated_ts DESC LIMIT ?",
                        (since, 2000 if q.text else q.limit))]
                    rows = store.documents(doc_ids=ids[:900], limit=900) if ids else []
                for doc in rows:
                    if doc:
                        out.append(self._doc_row(doc, matched=doc["id"] in found))
            if wanted("deadline"):
                rows = [store.find_deadline(q.id)] if q.id else store.deadlines(states=[M.OPEN], limit=2000 if q.text else 500)
                out += [self._deadline_row(t) for t in rows if t and t["updated_ts"] >= since]
            if wanted("dossier"):
                rows = [d for d in store.dossiers(500) if (not q.id or d["id"] == q.id) and d["updated_ts"] >= since]
                out += [self._dossier_row(d) for d in rows]
            if wanted("letter"):
                rows = [svc.letters.get(r["id"]) for r in svc.db.query("SELECT id FROM letters WHERE updated_ts >= ? AND (? = '' OR id = ?) ORDER BY updated_ts DESC LIMIT 200",
                                                                       (since, q.id or "", q.id or ""))]
                out += [self._letter_row(x) for x in rows]
            if wanted("series"):
                for s in store.all_series():
                    if q.id and s["id"] != q.id:
                        continue
                    docs = store.series_documents(s["id"])
                    if len(docs) > 1 and max(d["updated_ts"] for d in docs) >= since:
                        out.append(self._series_row(s, docs))
        return out

    def _doc_row(self, doc: dict[str, Any], *, matched: bool = False) -> dict[str, Any]:
        nxt = next(iter(self.svc.store.deadlines(doc_id=doc["id"], states=[M.OPEN], limit=1)), None)
        amount = format_money(doc["amount"], doc.get("currency") or "EUR", self.lang) if doc.get("amount") is not None else ""
        summary = ", ".join(x for x in (
            M.kind_label(doc["kind"], self.lang), amount, self._day(doc.get("issue_date") or ""),
            (self._tr("plazo ", "due ") + self._day(nxt["date"])) if nxt else "") if x)
        return fm.thing("document", doc["id"], doc["title"], updated=doc["updated_ts"], created=doc["created_ts"], summary=summary,
                        touched=fm.iso(max(doc["created_ts"], (doc.get("facts") or {}).get("edited_ts") or 0)),       # filed or corrected, not read again
                        revision=_digest(doc["file_sha"], [doc.get(k) for k in ("title", "kind", "issuer", "ref", "amount", "issue_date",
                                                                                 "period_from", "period_to", "item", "notes")]),
                        formats=self.formats(doc, nxt), **({"matched": True} if matched else {}))

    def _deadline_row(self, t: dict[str, Any]) -> dict[str, Any]:
        amount = format_money(t["amount"], "EUR", self.lang) if t.get("amount") is not None else ""
        return fm.thing("deadline", t["id"], t["title"], updated=t["updated_ts"], created=t["created_ts"],
                        touched=fm.iso(t["updated_ts"] if t.get("edited") else max(t["created_ts"], t.get("done_ts") or 0)),
                        revision=_digest([t.get(k) for k in ("title", "date", "state", "amount", "notes", "recurring", "basis")]),
                        summary=", ".join(x for x in (self._day(t["date"]), M.deadline_label(t["kind"], self.lang), amount) if x))

    def _letter_row(self, x: dict[str, Any]) -> dict[str, Any]:
        state = self._tr("enviado el ", "sent on ") + self._day(x["sent_on"]) if x["state"] == "sent" else self._tr("borrador", "draft")
        return fm.thing("letter", x["id"], x["subject"], updated=x["updated_ts"], created=x["created_ts"],
                        revision=_digest([x[k] for k in ("subject", "to_name", "to_address", "place", "date", "body", "state")], x["sender"]),
                        summary=", ".join(p for p in (x["to_name"], state) if p))

    def _dossier_row(self, d: dict[str, Any]) -> dict[str, Any]:
        n = len(d["sources"])
        return fm.thing("dossier", d["id"], d["question"], updated=d["updated_ts"], created=d["created_ts"],
                        revision=_digest(d["question"], d["sources"], d["conclusion"]),
                        summary=self._tr(f"{n} documento" + ("" if n == 1 else "s"), f"{n} document" + ("" if n == 1 else "s")))

    def _series_row(self, s: dict[str, Any], docs: list[dict[str, Any]]) -> dict[str, Any]:
        last = next((d for d in reversed(docs) if d.get("amount") is not None), None)
        summary = self._tr(f"{len(docs)} documentos", f"{len(docs)} documents")
        if last:
            summary += self._tr(", último ", ", latest ") + format_money(last["amount"], last.get("currency") or "EUR", self.lang)
        return fm.thing("series", s["id"], s["label"], updated=max(d["updated_ts"] for d in docs), created=s["created_ts"],
                        revision=_digest([(d["id"], d.get("amount")) for d in docs]), summary=summary)

    @staticmethod
    def formats(doc: dict[str, Any], nxt: Optional[dict[str, Any]]) -> list[str]:
        ext = (doc.get("file_ext") or "").lower()
        out: list[str] = []
        if doc.get("file_sha"):
            if ext == "pdf":
                out += ["document/pdf"]
            elif ext in OFFICE:
                out += [OFFICE[ext]]
            elif ext in IMAGES:
                out += [IMAGES[ext], "document/pdf"]
        if int(doc.get("pages") or 0):
            out += ["text/markdown"]
        if doc["kind"] in PAID and doc.get("amount") is not None:
            out += ["expense/json"]
        if nxt:
            out += ["deadline/ics", "deadline/json"]
        return out

    # ------------------------------------------------------------------ preview
    def preview(self, ref: Any) -> Optional[list[dict[str, Any]]]:
        svc, store = self.svc, self.svc.store
        if ref.kind == "document":
            doc = store.find_document(ref.id)
            return self._doc_blocks(doc, page=_page_of(ref.locator)) if doc else None
        if ref.kind == "deadline":
            t = store.find_deadline(ref.id)
            if not t:
                return None
            doc = store.find_document(t["doc_id"]) if t.get("doc_id") else None
            left = (parse_iso(t["date"]) - svc.engine.today()).days if parse_iso(t["date"]) else None
            blocks = [fm.facts([(("Fecha", "Date"), self._day(t["date"])), (("Quedan", "Left"), self._left(left) if t["state"] == M.OPEN else ""),
                                (("Importe", "Amount"), format_money(t["amount"], (doc or {}).get("currency") or "EUR", self.lang) if t.get("amount") is not None else ""),
                                (("Tipo", "Kind"), M.deadline_label(t["kind"], self.lang)), (("Papel", "Paper"), (doc or {}).get("title") or "")])]
            why = "\n\n".join(x for x in (t.get("basis"), f"«{t['evidence']}»" if t.get("evidence") else "", t.get("notes")) if x)
            if doc and doc.get("file_sha"):                       # the paper first: it is what a person recognises
                try:
                    blocks.append(fm.image(page_image(svc, doc, int(t.get("page") or 1)), alt=doc["title"]))
                except KafkaError:
                    pass
            if why:
                blocks.append(fm.text(why))
            return blocks
        if ref.kind == "letter":
            x = self._find_letter(ref.id)
            return None if x is None else [fm.text(letterdoc.markdown(x), format="markdown"), fm.facts([
                (("Para", "To"), x["to_name"]), (("Escrito", "Letter"), x["kind_label"]), (("Enviado", "Sent"), self._day(x["sent_on"] or "")),
                (("Límite", "Due"), self._day(x["due"] or "")), (("Falta", "Missing"), ", ".join(x["missing"]))])]
        if ref.kind == "dossier":
            row = self._find_dossier(ref.id)
            return None if row is None else [fm.text(self.dossier_markdown(row), format="markdown"), fm.table(
                [self._tr("Documento", "Document")], [[s["title"]] for s in row["sources"]])]
        if ref.kind == "series":
            rows = self._series_rows(ref.id)
            return None if rows is None else [fm.table(rows[0], rows[1:], total=len(rows) - 1)]
        return None

    def _left(self, days: Optional[int]) -> str:
        if days is None:
            return ""
        if days == 0:
            return self._tr("vence hoy", "due today")
        n = abs(days)
        unit = self._tr("día" if n == 1 else "días", "day" if n == 1 else "days")
        return f"{n} {unit}" if days > 0 else self._tr(f"venció hace {n} {unit}", f"{n} {unit} overdue")

    def _doc_blocks(self, doc: dict[str, Any], page: int = 1) -> list[dict[str, Any]]:
        svc, blocks = self.svc, []
        ext = (doc.get("file_ext") or "").lower()
        path = svc.files.path_of(doc["file_sha"], ext) if doc.get("file_sha") else None
        try:
            if path is not None and path.is_file() and ext == "pdf":
                blocks.append(fm.document(path, pages=doc.get("pages") or 1, image=page_image(svc, doc, min(page, doc.get("pages") or 1))))
            elif path is not None and path.is_file() and ext in readers.IMAGE_EXT:
                blocks.append(fm.image(page_image(svc, doc, 1), alt=doc["title"]))
        except KafkaError:
            pass
        nxt = next(iter(svc.store.deadlines(doc_id=doc["id"], states=[M.OPEN], limit=1)), None)
        money = format_money(doc["amount"], doc.get("currency") or "EUR", self.lang) if doc.get("amount") is not None else ""
        facts = fm.facts([(("Emisor", "Issuer"), doc.get("issuer")), (("Importe", "Amount"), money), (("Fecha", "Date"), self._day(doc.get("issue_date") or "")),
                          (("Referencia", "Reference"), doc.get("ref")), (("Próximo plazo", "Next deadline"), f"{self._day(nxt['date'])}, {nxt['title']}" if nxt else ""),
                          (("Tipo", "Kind"), M.kind_label(doc["kind"], self.lang))])
        text = self.markdown(doc, head=False)
        if text.strip():
            body = fm.text(text, format="markdown")
            blocks += [facts, body] if blocks else [body, facts]
        else:
            blocks.append(facts)
        return blocks

    # ------------------------------------------------------------------ material
    def material(self, ref: Any, type: str) -> Any:
        svc, store = self.svc, self.svc.store
        if ref.kind == "document":
            doc = store.find_document(ref.id)
            if not doc:
                return None
            ext = (doc.get("file_ext") or "").lower()
            path = svc.files.path_of(doc["file_sha"], ext) if doc.get("file_sha") else None
            if type not in self.formats(doc, next(iter(self._open_of(doc["id"])), None)):
                return None                                 # a note has no PDF, a manual no expense
            if type == "text/markdown":
                return fm.content(self.markdown(doc))
            if type == "expense/json":
                return fm.data(self.expense(doc))
            if type == "deadline/ics":
                return fm.content(self.calendar(self._open_of(doc["id"]), doc["title"]))
            if type == "deadline/json":
                rows = [self.deadline_data(t) for t in self._open_of(doc["id"])]
                return fm.data({**rows[0], "deadlines": rows} if rows else {"deadlines": []})
            name = Path(doc.get("file_name") or doc["title"]).stem
            if type == "document/pdf" and ext in readers.IMAGE_EXT:
                return fm.file(image_pdf(svc, doc), name=f"{name}.pdf")
            return fm.file(path, name=f"{name}.{ext}")
        if ref.kind == "deadline":
            t = store.find_deadline(ref.id)
            if not t:
                return None
            if type == "deadline/ics":
                return fm.content(self.calendar([t], t["title"]))
            return fm.data(self.deadline_data(t))
        if ref.kind == "letter":
            x = self._find_letter(ref.id)
            if x is None:
                return None
            if type == "text/markdown":
                return fm.content(letterdoc.markdown(x))
            return fm.file(svc.letters.export(x["id"], format="docx" if type == "document/docx" else "pdf")["path"])
        if ref.kind == "dossier":
            row = self._find_dossier(ref.id)
            if row is None:
                return None
            if type == "text/markdown":
                return fm.content(self.dossier_markdown(row))
            if type == "deadline/ics":
                return fm.content(svc.engine.dossier_calendar(row["id"])["ics"])
            return fm.file(svc.engine.export_dossier(row["id"])["path"])
        if ref.kind == "series":
            rows = self._series_rows(ref.id)
            if rows is None:
                return None
            buf = io.StringIO()
            csv.writer(buf).writerows(rows)
            return fm.content(buf.getvalue())
        return None

    def _open_of(self, did: str) -> list[dict[str, Any]]:
        return self.svc.store.deadlines(doc_id=did, states=[M.OPEN], limit=100)

    def _find_letter(self, ident: str) -> Optional[dict[str, Any]]:
        try:
            return self.svc.letters.get(ident)
        except KafkaError:
            return None

    def _find_dossier(self, ident: str) -> Optional[dict[str, Any]]:
        try:
            return self.svc.store.dossier(ident)
        except KafkaError:
            return None


    def markdown(self, doc: dict[str, Any], head: bool = True) -> str:
        """The paper as text: its title and facts, then every page (the structured reading when there is one)."""
        store = self.svc.store
        structures = store.page_structures(doc["id"])
        pages = [((structures.get(p["page"]) or {}).get("markdown") or p["text"]).strip() for p in store.pages(doc["id"])]
        parts = []
        if head:
            line = ", ".join(x for x in (doc.get("issuer"), doc.get("ref"), self._day(doc.get("issue_date") or ""),
                                          format_money(doc["amount"], doc.get("currency") or "EUR", self.lang) if doc.get("amount") is not None else "") if x)
            parts = [f"# {doc['title']}", line]
        for number, text in enumerate(pages, start=1):
            if text:
                parts += [f"## {self._tr('Página', 'Page')} {number}\n\n{text}" if len(pages) > 1 else text]
        return "\n\n".join(p for p in parts if p) + "\n"

    def expense(self, doc: dict[str, Any]) -> dict[str, Any]:
        """An expense any app can record: who, how much, when, what for, and the paper it comes from."""
        due = next((t["date"] for t in self._open_of(doc["id"]) if t["kind"] in (M.PAYMENT, M.FINE_DISCOUNT, M.TAX_DUE)), None)
        return {"merchant": doc.get("issuer") or doc["title"], "amount": doc.get("amount"), "currency": doc.get("currency") or "EUR",
                "date": doc.get("issue_date") or datetime.fromtimestamp(doc["created_ts"]).date().isoformat(), "due": due,
                "concept": doc.get("item") or doc["title"], "ref": doc.get("ref") or "", "kind": doc["kind"],
                "period": {"from": doc["period_from"], "to": doc["period_to"]} if doc.get("period_from") or doc.get("period_to") else None,
                "document": {"uri": _uri("document", doc["id"]), "title": doc["title"]}}

    def deadline_data(self, t: dict[str, Any]) -> dict[str, Any]:
        return {"title": t["title"], "date": t["date"], "kind": t["kind"], "state": t["state"], "amount": t.get("amount"), "recurring": t["recurring"],
                "basis": t.get("basis") or "", "notes": t.get("notes") or "", "uri": _uri("deadline", t["id"]),
                "document": _uri("document", t["doc_id"]) if t.get("doc_id") else None}

    @staticmethod
    def calendar(rows: list[dict[str, Any]], name: str) -> str:
        stamp = max((t["updated_ts"] for t in rows), default=0)
        return build_ics([{"id": f"kafka:deadline:{t['id']}", "title": t["title"], "start": t["date"], "all_day": True, "url": _uri("deadline", t["id"]),
                           "description": t["basis"], "categories": [t["kind"]]} for t in rows if parse_iso(t["date"])],
                         name=name, now=datetime.fromtimestamp(stamp, timezone.utc))

    def _series_rows(self, ident: str) -> Optional[list[list[Any]]]:
        if not any(s["id"] == ident for s in self.svc.store.all_series()):
            return None
        head = [self._tr("Fecha", "Date"), self._tr("Documento", "Document"), self._tr("Importe", "Amount"), self._tr("Moneda", "Currency"),
                self._tr("Cambio %", "Change %")]
        return [head] + [[r["date"], r["title"], r["amount"], r["currency"], r["pct"]] for r in self.svc.engine.price_history(ident)]

    def dossier_markdown(self, row: dict[str, Any]) -> str:
        parts = [f"# {row['question']}"]
        conclusion = row.get("conclusion") or {}
        text = conclusion.get("text") or conclusion.get("summary") or ""
        if isinstance(text, str) and text.strip():
            parts.append(text.strip())
        for source in row["sources"]:
            section = row["sections"].get(f"source:{source['doc_id']}") or {}
            lines = [f"- {p.get('text', '').strip()} {p.get('cite', '')}".rstrip() for p in section.get("passages") or [] if p.get("text")]
            parts.append("\n".join([f"## {source['title']}", "", *(lines or [self._tr("Sin pasajes sobre la pregunta.", "No passages about the question.")])]))
        dated = self.svc.engine.dossier_deadlines(row["id"])
        if dated:
            parts.append("\n".join([f"## {self._tr('Plazos', 'Deadlines')}", "", *(f"- {self._day(t['date'])}: {t['title']}" for t in dated)]))
        return "\n\n".join(parts) + "\n"


def _page_of(locator: Any) -> int:
    text = str(locator or "")
    return int(text[5:]) if text.startswith("page:") and text[5:].isdigit() and int(text[5:]) > 0 else 1


def install(app: Any) -> None:
    mine = Materials(lambda: app.state.services)
    app.state.materials = mine
    fm.install_fastapi(app, "kafka", things=mine.things, preview=mine.preview, material=mine.material)
