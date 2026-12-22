"""The work: read documents into the store, turn their dates into deadlines, remind the user and keep the books tidy.

Everything that changes a document or a deadline goes through ``Engine`` so the rules live in one place:

* **Ingestion**: a file (upload, watched folder, mail attachment, pasted text) is stored once by its SHA-256; text comes from the PDF
  text layer, OCR or the format's reader; the extraction (rules, optionally a local model) fills the fields and proposes deadlines.
* **Deadlines** created by the extraction are *auto*: re-processing a document replaces them, except the ones the user touched
  (``edited``) and the states the user chose.
* **Reminders**: for each open deadline and each lead day not yet notified whose day has come, one notification (the most urgent
  lead), once; overdue once. Nothing is sent at night; it waits for the morning.
* **History is quiet**: old mails and old files are filed without notifications and their past deadlines are created as done.
"""

from __future__ import annotations

import re

import base64
import hashlib
import json
import logging
import os
import threading
import time
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from email.utils import parseaddr
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import parse_qs, quote, urljoin, urlsplit

import httpx

from . import dossier as dossier_mod
from . import dossier_package
from . import handoffs
from . import model as M
from . import paths, readers
from .bizdays import Calendar
from .errors import KafkaError
from .extract import amounts as amounts_mod
from .extract import bought
from .extract import issuers as issuers_mod
from .extract import kinds as kinds_mod
from .extract import refs as refs_mod
from .extract import texts
from .extract.pipeline import extract
from .extract.rules import DEFAULT_WARRANTY_YEARS, warranty_end
from .extract.types import Ctx, Extraction, Hints, Meta
from .files import FileStore, sha256_file, sha256_of
from .hoard_link import fam_know
from .hoard_link.fam_proposals import rehearsing
from .hoard_link.fam_proposals import rehearsing
from .mail.classify import MailClass, classify_mail
from .hoard_link.money import format_money
from .hoard_link.notify_channels import in_quiet_hours
from .hoard_link.text import clamp_text, fold
from .hoard_link.dates import add_months, parse_iso
from .hoard_link.ics import build_ics, parse_ics, parse_ics
from .util import human_day, issuer_key, ts_date
from .workshop import jobs as workshop_jobs

log = logging.getLogger("kafka.engine")

IMPORT_AT_ONCE = 2000            # deadlines read from one file or list; a longer one says how many were left
DAY = 86400.0
QUIET_AGE_S = 2 * DAY                 # mails and files older than this are history: no notifications
ARCHIVE_DONE_DAYS = 30
DEADLINE_CHANNELS = ("toast", "ntfy", "telegram", "email")   # the bus event of a deadline is emitted by the engine itself
ROLL_AFTER_DAYS = 3                   # an open recurring deadline this late rolls to its next occurrence
OVERDUE_NOTIFY_MAX_DAYS = 14          # older than this and it is history, not news
REVIEW_CACHE_DAYS = 14                # cached attachments of a mail waiting in review are kept this long
REVIEW_CACHE_MAX_BYTES = 2 * 1024 ** 3  # and at most this much of them in all, newest mails first
SEND_TRIES = 4                        # a notification no channel delivered is tried this many times in all
RETRY_FIRST_S = 30 * 60               # wait before the second try; each later try waits twice as long
PRICE_RECENT_DAYS = 120
MAX_NEW_FILES_PER_SCAN = 200
SKIP_NAMES = ("~$", ".~lock", ".part", ".tmp", ".crdownload", ".download", "thumbs.db", "desktop.ini", ".ds_store")
SERIES_KINDS = (M.INSURANCE, M.SUBSCRIPTION, M.BILL)
PRICE_KINDS = (M.INSURANCE, M.SUBSCRIPTION)
LEDGER_KINDS = (M.INVOICE, M.RECEIPT)   # documents that may be a payment seen in Ledger
LEDGER_STRONG = 0.8                      # tx_find score that counts as a match
MINUTES_URI = "hoard://talos/minutes/"
LEDGER_RETRY_DAYS = 45                   # keep looking for the payment of a filed invoice this long
LEDGER_RETRY_EVERY_S = 20 * 3600.0
READER_VERSION = 3            # raise it when the reader learns something that older papers also need
RETURN_WITHIN_DAYS = 60
# why a deadline the reader had set is dismissed, in Spanish and in English
NO_GUARANTEE = ("No es una compra con garantía que apuntar.", "Not a purchase with a guarantee to note.")
REFUNDED = ("La compra se devolvió.", "The purchase was returned.")
SETTLED = ("El papel dice que ya está pagado.", "The paper says it is already paid.")
NOT_THERE = ("Releído: ese plazo no está en el papel.", "Read again: the paper does not hold that deadline.")
NEW_DAYS = ("event", "limit:", "instalment:", "signing", "deposit", "keys")
EDITABLE = ("title", "kind", "issuer", "ref", "amount", "issue_date", "period_from", "period_to", "item", "state", "tags", "notes")
OVERRIDE_FIELDS = ("kind", "issuer", "ref", "amount", "issue_date", "period_from", "period_to", "item")


def _bad_date(value: Any) -> bool:
    return bool(value) and parse_iso(str(value)) is None


SOURCE_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,39}$")


def _check_external(source: str, external_key: str) -> tuple[str, str]:
    source, external_key = (source or "").strip().lower(), (external_key or "").strip()
    if not SOURCE_RE.match(source):
        raise KafkaError("invalid", "source must be an app id (lowercase letters, digits, '-', '_' or '.').")
    if not 1 <= len(external_key) <= 160:
        raise KafkaError("invalid", "external_key must have 1 to 160 characters.")
    return source, external_key


class Engine:
    def __init__(self, store: Any, files: FileStore, notifier: Any, ocr: Any, *, settings_get: Callable[[str, Optional[str]], Optional[str]],
                 settings_set: Callable[[str, str], None], emit: Callable[[str, dict], None] = lambda t, d: None,
                 clock: Callable[[], float] = time.time, mail_source: Any = None, data_dir: Optional[Path] = None,
                 mail_cache_dir: Optional[Path] = None, inbox_dir: Optional[Path] = None, page_cache_dir: Optional[Path] = None,
                 llm: Any = None, family_call: Optional[Callable[..., dict]] = None, base_url: Callable[[], str] = lambda: "",
                 submit: Optional[Callable[[str, str], Any]] = None, mail_claim: Optional[Callable[..., dict]] = None,
                 refs_link: Optional[Callable[..., dict]] = None, app_url: Optional[Callable[[str], str]] = None):
        self.store = store
        self.files = files
        self.notifier = notifier
        self.ocr = ocr
        self.get = settings_get
        self.set = settings_set
        self.emit = emit
        self.clock = clock
        self.mail = mail_source
        self.data_dir = Path(data_dir) if data_dir else None
        self.mail_cache_dir = Path(mail_cache_dir) if mail_cache_dir else None
        self.inbox_dir = Path(inbox_dir) if inbox_dir else None
        self.page_cache_dir = Path(page_cache_dir) if page_cache_dir else None
        self.llm = llm
        self.family_call = family_call
        self.base_url = base_url
        self.submit = submit
        self.mail_claim = mail_claim      # (hub mail ids, kind, hoard:// ref) -> the hub's answer; None without a hub
        self.refs_link = refs_link        # (from_uri, to_uri, rel, from_label=, to_label=) -> the hub's answer
        self.app_url = app_url            # app id -> its base url as the hub knows it ('' when unknown)
        self.proposals: Any = None        # where a suggestion waits for the person (main.py gives it)
        self._memory_publish_lock = threading.Lock()

    # ------------------------------------------------------------------ settings
    def setting(self, key: str, default: str = "") -> str:
        try:
            value = self.get(key, None)
        except Exception:  # noqa: BLE001
            value = None
        return default if value in (None, "") else str(value)

    def lang(self) -> str:
        return "en" if self.setting("ui.language", "es") == "en" else "es"

    def calendar(self) -> Calendar:
        extra = []
        for chunk in self.setting("calendar.extra_holidays", "").replace(";", ",").split(","):
            d = parse_iso(chunk.strip()) if chunk.strip() else None
            if d:
                extra.append(d)
        return Calendar(self.setting("calendar.region", "ES-MD"), extra)

    def today(self) -> date:
        return datetime.fromtimestamp(self.clock()).date()

    def warranty_least(self) -> float:
        """What a thing has to cost for its guarantee to be noted by itself."""
        try:
            return max(0.0, float(self.setting("warranty.least", "30").replace(",", ".")))
        except ValueError:
            return 30.0

    def warranty_years(self) -> int:
        try:
            return max(1, min(10, int(float(self.setting("warranty.years", str(DEFAULT_WARRANTY_YEARS))))))
        except ValueError:
            return DEFAULT_WARRANTY_YEARS

    def leads(self) -> dict[str, list[int]]:
        out: dict[str, list[int]] = {}
        for kind in M.DEADLINE_KINDS:
            raw = self.setting(f"remind.{kind}", "")
            if raw:
                try:
                    values = sorted({int(x) for x in raw.replace(";", ",").split(",") if x.strip()}, reverse=True)
                except ValueError:
                    continue
                out[kind] = [v for v in values if 0 <= v <= 365] or list(M.DEFAULT_LEADS[kind])
        return out

    def lead_days(self, kind: str) -> list[int]:
        return self.leads().get(kind) or list(M.DEFAULT_LEADS.get(kind, [7, 1]))

    def ctx(self, doc: Optional[dict[str, Any]] = None) -> Ctx:
        facts = (doc or {}).get("facts") or {}
        overrides: dict[str, Any] = {}
        if doc:
            for name in facts.get("edited") or []:
                if name in OVERRIDE_FIELDS and doc.get(name) not in (None, ""):
                    overrides[name] = doc[name]
        months = facts.get("warranty_months")
        return Ctx(today=self.today(), cal=self.calendar(), lang=self.lang(), warranty_years=self.warranty_years(),
                   warranty_least=self.warranty_least(), warranty_months=int(months) if months else None, leads=self.leads(), overrides=overrides)

    def link_to(self, doc_id: str) -> str:
        base = self.base_url()
        return f"{base}/#/documentos/{doc_id}" if base else ""


    # ------------------------------------------------------------------ family: events, calls, references
    def _emit_event(self, type_: str, data: dict[str, Any]) -> None:
        """A fact for the family bus (ids and short titles only). Events are hints: they never fail the work."""
        try:
            self.emit(type_, data)
        except Exception:  # noqa: BLE001
            log.info("event %s not sent", type_)

    def _fcall(self, app: str, tool: str, args: dict[str, Any], timeout: float = 15.0) -> dict[str, Any]:
        """Call a tool of another app through the hub; always a dict, ``{"ok": False, "error": ...}`` when nothing answered."""
        if self.family_call is None:
            return {"ok": False, "error": "no hub connection"}
        try:
            try:
                answer = self.family_call(app, tool, args, timeout=timeout)
            except TypeError:
                answer = self.family_call(app, tool, args)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:120]}"}
        return answer if isinstance(answer, dict) else {"ok": False, "error": "unexpected answer"}

    @staticmethod
    def _unwrap(answer: dict[str, Any]) -> dict[str, Any]:
        """The tool's own result inside the hub's ``{ok, app, tool, result|error}`` envelope."""
        if not answer.get("ok"):
            return {"ok": False, "error": str(answer.get("error") or "the app did not answer")[:200]}
        inner = answer.get("result")
        if isinstance(inner, dict):
            if inner.get("ok") is False:
                return {"ok": False, "error": str(inner.get("error") or "the tool failed")[:200], **{k: v for k, v in inner.items() if k not in ("ok", "error")}}
            return {"ok": True, **inner}
        return {"ok": True, "result": inner}

    @staticmethod
    def doc_ref(doc_id: str) -> str:
        return f"hoard://kafka/document/{doc_id}"

    def order_ref_of(self, doc: dict[str, Any]) -> str:
        """The order number of a purchase document: the shipment's for a parcel, else the one found in the text."""
        facts = doc.get("facts") or {}
        if doc.get("source") == "phileas":
            return str(doc.get("ref") or "")
        if doc.get("ref") and facts.get("ref_what") == "order":
            return str(doc["ref"])
        return str(facts.get("order_ref") or "")

    def _emit_archived(self, doc: dict[str, Any]) -> None:
        self._emit_event("kafka.document.archived", {
            "doc_id": doc["id"], "kind": doc["kind"], "merchant": doc.get("issuer") or "", "amount": doc.get("amount"),
            "currency": (doc.get("currency") or "") if doc.get("amount") is not None else "", "date": doc.get("issue_date") or "",
            "order_ref": self.order_ref_of(doc), "message_id": doc.get("source_ref") if doc.get("source") == "mail" else ""})

    def _emit_deadline_created(self, t: dict[str, Any]) -> None:
        if t.get("state") == M.OPEN:
            self._emit_event("kafka.deadline.created", {"deadline_id": t["id"], "title": t["title"], "due": t["date"], "kind": t["kind"]})

    # ------------------------------------------------------------------ Ledger: an invoice and the payment that paid it
    def _ledger_enabled(self) -> bool:
        return self.setting("links.ledger", "1") == "1"

    def _ledger_eligible(self, doc: dict[str, Any]) -> str:
        """'' when the document can be looked up in Ledger, else why not."""
        if doc.get("kind") not in LEDGER_KINDS:
            return "only invoices and receipts are looked up in Ledger"
        if doc.get("amount") is None or not parse_iso(doc.get("issue_date")):
            return "the document needs an amount and an issue date"
        return ""

    def ledger_candidates(self, doc: dict[str, Any]) -> dict[str, Any]:
        args: dict[str, Any] = {"amount": doc["amount"], "date": doc["issue_date"], "days": 5}
        if doc.get("issuer"):
            args["merchant"] = doc["issuer"]
        if doc.get("currency"):
            args["currency"] = doc["currency"]
        res = self._unwrap(self._fcall("ledger", "tx_find", args))
        if not res.get("ok"):
            return {"ok": False, "error": res.get("error") or "Ledger did not answer", "matches": []}
        matches = []
        for m in res.get("matches") or []:
            if not isinstance(m, dict) or m.get("tx_id") in (None, ""):
                continue
            try:
                score = float(m.get("score") or 0)
            except (TypeError, ValueError):
                score = 0.0
            matches.append({"tx_id": str(m["tx_id"]), "date": str(m.get("date") or ""), "amount": m.get("amount"),
                            "merchant": str(m.get("merchant") or "")[:80], "score": round(score, 3)})
        matches.sort(key=lambda m: -m["score"])
        return {"ok": True, "matches": matches}

    def link_ledger(self, did: str, *, tx_id: str = "") -> dict[str, Any]:
        """Find the Ledger transaction of an invoice or receipt and link both ways.

        Without ``tx_id``: exactly one candidate with a score of 0.8 or more is linked, otherwise the candidates come back.
        With ``tx_id`` the chosen transaction is linked (the manual choice)."""
        doc = self.store.document(did)
        facts = dict(doc.get("facts") or {})
        current = facts.get("ledger_tx")
        if current and not tx_id:
            return {"ok": True, "linked": True, "tx_id": current["tx_id"], "ref": current["ref"], "candidates": [], "reason": "already linked"}
        why = self._ledger_eligible(doc)
        if why:
            return {"ok": False, "linked": False, "candidates": [], "reason": why}
        found = self.ledger_candidates(doc)
        facts["ledger_checked_ts"] = self.clock()
        self.store.update_document(did, facts=facts)
        if not found["ok"]:
            return {"ok": False, "linked": False, "candidates": [], "reason": found["error"]}
        matches = found["matches"]
        chosen: Optional[dict[str, Any]] = None
        if tx_id:
            chosen = next((m for m in matches if m["tx_id"] == str(tx_id)), {"tx_id": str(tx_id), "date": "", "amount": None, "merchant": "", "score": 0.0})
        else:
            strong = [m for m in matches if m["score"] >= LEDGER_STRONG]
            if len(strong) == 1:
                chosen = strong[0]
        if chosen is None:
            reason = "no transaction matches" if not matches else ("several transactions match: pick one" if len([m for m in matches if m["score"] >= LEDGER_STRONG]) > 1
                                                                       else "no transaction is a strong match: pick one")
            return {"ok": True, "linked": False, "candidates": matches, "reason": reason}
        return self._attach_ledger(doc, chosen, matches)

    def _attach_ledger(self, doc: dict[str, Any], tx: dict[str, Any], candidates: list[dict[str, Any]]) -> dict[str, Any]:
        ref = f"hoard://ledger/tx/{tx['tx_id']}"
        label = clamp_text(doc.get("title") or doc.get("issuer") or doc["id"], 120)
        res = self._unwrap(self._fcall("ledger", "tx_attach_doc", {"tx_id": tx["tx_id"], "doc_ref": self.doc_ref(doc["id"]), "label": label}))
        if not res.get("ok"):
            return {"ok": False, "linked": False, "candidates": candidates, "reason": f"Ledger did not attach the document: {res.get('error')}"}
        if self.refs_link is not None:
            try:
                self.refs_link(ref, self.doc_ref(doc["id"]), "invoice", from_label=" ".join(x for x in (tx.get("merchant"), str(tx.get("amount") or "")) if x),
                               to_label=label)
            except Exception:  # noqa: BLE001 — references are hints
                log.info("reference to %s not recorded", ref)
        base = ""
        if self.app_url is not None:
            try:
                base = (self.app_url("ledger") or "").rstrip("/")
            except Exception:  # noqa: BLE001
                base = ""
        facts = dict(self.store.document(doc["id"]).get("facts") or {})
        facts["ledger_tx"] = {"tx_id": tx["tx_id"], "ref": ref, "score": tx.get("score"), "merchant": tx.get("merchant") or "",
                              "amount": tx.get("amount"), "date": tx.get("date") or "", "linked_ts": self.clock(),
                              "url": f"{base}/#/movimientos?tx={tx['tx_id']}" if base else ""}
        self.store.update_document(doc["id"], facts=facts)
        return {"ok": True, "linked": True, "tx_id": tx["tx_id"], "ref": ref, "candidates": candidates, "reason": ""}

    def _auto_link_ledger(self, doc: dict[str, Any]) -> None:
        if not self._ledger_enabled() or self.family_call is None or self._ledger_eligible(doc):
            return
        try:
            self.link_ledger(doc["id"])
        except Exception:  # noqa: BLE001 — a missing Ledger never stops filing
            log.info("ledger lookup for %s failed", doc["id"])

    # ------------------------------------------------------------------ minutes: the dated action items become deadlines
    MINUTES_ME = ("yo", "me", "i", "mi", "mí", "myself")

    def _mine(self, owner: str) -> bool:
        """An action item is the user's when it names nobody or names the user (the minutes.me setting, or «yo»/«me»)."""
        owner = fold(owner or "").strip()
        if not owner:
            return True
        mine = {fold(x).strip() for x in self.setting("minutes.me", "").replace(";", ",").split(",") if x.strip()} | {fold(x) for x in self.MINUTES_ME}
        return owner in mine or any(part.strip() in mine for part in re.split(r"[,/&]|\by\b|\band\b", owner) if part.strip())

    def deadlines_from_minutes(self, minutes_id: str) -> dict[str, Any]:
        """Read the minutes from Talos through the hub; one deadline per action item that has a date and is not someone else's.

        An item that carries its id and address (current Talos) is kept under the same key Talos uses when it sends the
        commitment itself, so both paths reach the same deadline, which opens at that item of the minutes."""
        res = self._unwrap(self._fcall("talos", "minutes_get", {"minutes_id": minutes_id}, timeout=30.0))
        if not res.get("ok"):
            return {"ok": False, "error": res.get("error") or "Talos did not answer", "added": [], "skipped": []}
        title = str(res.get("title") or "").strip()
        when = parse_iso(str(res.get("date") or ""))
        es = self.lang() == "es"
        ref = f"hoard://talos/minutes/{quote(minutes_id, safe='')}"
        added: list[dict[str, Any]] = []
        skipped: list[dict[str, Any]] = []
        for item in res.get("action_items") or []:
            if isinstance(item, str):
                item = {"text": item}
            if not isinstance(item, dict):
                continue
            text = clamp_text(str(item.get("text") or ""), 160)
            if not text:
                continue
            due = parse_iso(str(item.get("due") or ""))
            owner = str(item.get("owner") or "").strip()
            if due is None or len(str(item.get("due") or "").strip()) < 10:
                skipped.append({"text": text, "reason": "no date"})
                continue
            if not self._mine(owner):
                skipped.append({"text": text, "reason": f"belongs to {owner}"})
                continue
            address = str(item.get("address") or "")
            if item.get("id") and address.startswith("hoard://talos/minutes/"):
                source, key, item_ref = "talos", self.milestone_key(address.split("#", 1)[0], str(item["id"])), address
            else:
                source, key, item_ref = "funes", f"minutes:{minutes_id}:{hashlib.sha1(fold(text).encode('utf-8')).hexdigest()[:12]}", ref
            basis = ((f"Acción acordada en la reunión «{title}»" + (f" del {human_day(when, True)}" if when else "") + ".") if es else
                     (f"Action item from the meeting «{title}»" + (f" of {human_day(when, False)}" if when else "") + "."))
            r = self.upsert_external(source=source, external_key=key, title=text, date_=due.isoformat(), kind=M.CUSTOM, basis=basis,
                                     rule="Talos", source_ref=item_ref)
            row = {"deadline_id": r["deadline"]["id"], "title": text, "due": due.isoformat(), "action": r["action"]}
            if r["action"] == "created":
                added.append(row)
            else:
                skipped.append({"text": text, "reason": f"already added ({r['action']})", "deadline_id": row["deadline_id"]})
        return {"ok": True, "minutes": {"id": minutes_id, "title": title, "date": res.get("date") or ""}, "added": added, "skipped": skipped}

    def retry_ledger_links(self, limit: int = 20) -> int:
        """The payment often shows up in Ledger after the invoice was filed: look again for recent unlinked invoices, once a day."""
        if not self._ledger_enabled() or self.family_call is None:
            return 0
        now, tried = self.clock(), 0
        for doc in self.store.documents(limit=400, exclude_archived=True):
            if tried >= limit:
                break
            facts = doc.get("facts") or {}
            if facts.get("ledger_tx") or self._ledger_eligible(doc) or doc.get("source") == "phileas":
                continue
            if now - float(doc.get("created_ts") or 0) > LEDGER_RETRY_DAYS * DAY or now - float(facts.get("ledger_checked_ts") or 0) < LEDGER_RETRY_EVERY_S:
                continue
            tried += 1
            self._auto_link_ledger(doc)
        return tried

    # ================================================================== ingestion
    def _delivery_replay(self, request_id: str, fingerprint: str) -> dict | None:
        receipt = self.store.family_delivery(request_id)
        if receipt is None:
            return None
        if receipt["fingerprint"] != fingerprint:
            return {"status": "failed", "request_id": request_id, "code": "request_mismatch", "retryable": False}
        return receipt["response"]

    def _queue_family_delivery(self, doc_id: str, operation: str, destination: str, attempt: str, arguments: dict) -> str:
        pending_id = "pending-" + sha256_of(json.dumps([doc_id, operation, destination]).encode())
        self.store.set_family_pending(pending_id, doc_id, operation, attempt, arguments)
        return pending_id

    def retry_family_delivery(self, pending_id: str) -> dict:
        if not pending_id:
            return {"status": "missing"}
        pending = self.store.family_pending(pending_id)
        if not pending:
            return {"status": "missing"}
        entry = pending[0]
        if entry["operation"] == "memory_document_publish":
            result = self.publish_documents([entry["doc_id"]])["items"][0]
        else:
            request = handoffs.SendDocumentOriginals.model_validate(entry["arguments"])
            result = self.send_document_originals(request)["items"][0]
        if result["status"] in {"missing", "no_original"}:
            self.store.clear_family_pending(pending_id, entry["attempt"])
        return result

    def family_delivery_history(self, *, uri: str = "", dossier: str = "", operation: str = "", request_id: str = "",
                                offset: int = 0, limit: int = -1) -> list[dict]:
        with self.store.db.lock:
            entries = self.store.family_deliveries(uri=uri, dossier=dossier, operation=operation, request_id=request_id,
                                                   offset=offset, limit=limit)
            indexes = {}
            for entry in entries:
                payload = entry["request"]["payload"]
                if entry["operation"] != "archive_revision" or not payload.get("previous"):
                    continue
                dossier_ref = handoffs.Ref.model_validate(payload["dossier"])
                dossier_id = handoffs.record_id(dossier_ref, "kafka", "dossier")
                if dossier_id not in indexes:
                    complete_dossier = dossier == dossier_id and not (uri or operation or request_id or offset) and limit < 0
                    dossier_entries = entries if complete_dossier else self.store.family_deliveries(dossier=dossier_id)
                    indexes[dossier_id] = self._archived_revision_index(dossier_entries)
                previous = payload["previous"]
                result = indexes[dossier_id].get((previous["uri"], previous["revision"]))
                if result:
                    before, _ = self._citation_document_page(handoffs.Ref.model_validate(result))
                    after, _ = self._citation_document_page(handoffs.Ref.model_validate(entry["response"]["result"]))
                    if before and after:
                        entry["comparison"] = {"before": before, "after": after}
        return entries

    @staticmethod
    def _archived_revision_index(entries: list[dict]) -> dict:
        index = {}
        for entry in entries:
            if entry["operation"] != "archive_revision":
                continue
            request = entry["request"]
            result = entry["response"]["result"]
            for ref in (request["origin"], request["payload"]["rendered"]["file"], result):
                index.setdefault((ref["uri"], ref["revision"]), result)
        return index

    def save_search_preset(self, area: str, name: str, parameters: dict[str, str]) -> dict:
        name = " ".join(name.split())
        if not name:
            raise KafkaError("invalid", "Give the saved search a name.")
        return self.store.save_search_preset(area, name, parameters)

    def remove_search_preset(self, preset_id: str) -> dict:
        self.store.remove_search_preset(preset_id)
        return {"removed": preset_id}

    def search_family(
        self, query: str, sphere: str, offset: int, *, source_app: str = "", kind: str = "", order: str = "relevance",
    ) -> dict:
        if not query.strip():
            return {"hits": [], "total": 0, "offset": 0, "next_offset": None, "previous_offset": None}
        page_size = 24
        scope = None if sphere == "all" else {"sphere": sphere}
        response = fam_know.recall(query.strip(), scope, limit=page_size, offset=offset, match="all",
                                  source_app=source_app or None, kinds=[kind] if kind else None, facets=["origin_app", "kind"],
                                  dates=True, order=order, order_by="valid_from" if order == "recent" else None,
                                  options={"scope_mode": "all" if scope is None else "sphere"}, timeout_s=8)
        if not response.get("ok"):
            raise KafkaError("memory_unavailable", "The central memory could not return these results.", status=503)
        result = response["result"]
        hits = [
            {**{key: hit.get(key) for key in ("uri", "title", "kind", "by_app", "locator", "snippet", "valid_from")},
             "revision": hit.get("revision") or (hit.get("meta") or {}).get("revision")}
            for hit in result.get("hits", [])
        ]
        return {
            "hits": hits, "total": result.get("total", len(hits)), "offset": offset,
            "facets": result.get("facets") or {},
            "next_offset": offset + page_size if result.get("has_more") else None,
            "previous_offset": max(0, offset - page_size) if offset else None,
        }

    def _document_revision(self, doc_id: str) -> handoffs.Ref:
        doc = self.store.document(doc_id)
        return handoffs.Ref(uri=self.doc_ref(doc["id"]), revision=doc["file_sha"] or str(doc["updated_ts"]))

    def publish_document(self, doc_id: str) -> dict:
        with self._memory_publish_lock:
            return self._publish_document(doc_id)

    def publish_documents(self, doc_ids: list[str]) -> dict:
        items = []
        for doc_id in dict.fromkeys(doc_ids):
            try:
                result = self.publish_document(doc_id)
            except KafkaError as error:
                if error.code != "not_found":
                    raise
                result = {"status": "missing"}
            items.append({"doc_id": doc_id, **result})
        return {"items": items}

    def _publish_document(self, doc_id: str) -> dict:
        with self.store.db.lock:
            doc = self.store.document(doc_id)
            pages = self.store.pages(doc_id)
        uri = self.doc_ref(doc_id)
        title = doc["title"]
        scope = {"sphere": "personal"}
        added = datetime.fromtimestamp(doc["created_ts"], timezone.utc)
        issue = parse_iso(doc["issue_date"])
        period = parse_iso(doc["period_from"])
        valid_from = datetime.combine(issue, datetime.min.time(), timezone.utc).isoformat() if issue else added.isoformat()
        meta = {"issuer": doc["issuer"] or None, "kind": doc["kind"], "state": doc["state"], "year": (issue or period or added).year}
        origin = {"uri": uri, "publisher": "kafka", "file_sha": doc["file_sha"], "updated_ts": doc["updated_ts"]}
        chunks = [{"locator": f"page:{page['page']}", "text": page["text"]} for page in pages]
        base = {"uri": uri, "title": title, "scope": scope, "by_app": "kafka", "valid_from": valid_from}
        document = {**base, "origin": origin, "chunks": chunks}
        item = {**base, "source": origin, "kind": "document", "text": doc["issuer"] or "", "meta": meta}
        fingerprint = sha256_of(json.dumps([document, item], sort_keys=True).encode())
        request_id = f"kafka-memory-{fingerprint}"
        with self.store.db.transaction():
            if replay := self._delivery_replay(request_id, fingerprint):
                return replay
            if self.store.find_document(doc_id) is None:
                return {"status": "missing"}
            pending_id = self._queue_family_delivery(doc_id, "memory_document_publish", "", request_id, {})
        indexed = self._unwrap(self._fcall("mopple", "mopple_ingest", {**document, "idempotency_key": request_id}, timeout=30))
        if not indexed.get("ok"):
            self.store.fail_family_pending(pending_id, request_id, "pages")
            return {"status": "failed", "request_id": request_id, "phase": "pages", "retryable": True}
        stored = indexed["document"]
        saved = self._unwrap(self._fcall("mopple", "mopple_remember", {
            "item": item, "idempotency_key": request_id + ":meta",
        }, timeout=15))
        if not saved.get("ok"):
            self.store.fail_family_pending(pending_id, request_id, "metadata")
            return {"status": "failed", "request_id": request_id, "phase": "metadata", "retryable": True}
        result = {"uri": stored["uri"], "revision": stored["revision"]}
        receipt = {"status": "done", "request_id": request_id, "result": result,
                   "outputs": [], "details": {"pages": stored.get("chunk_count", len(chunks)), "title": title}}
        envelope = {"request_id": request_id, "origin": {"uri": uri, "revision": doc["file_sha"] or str(doc["updated_ts"])},
                    "payload": {"title": title}}
        with self.store.db.transaction():
            self.store.clear_family_pending(pending_id, request_id)
            if replay := self._delivery_replay(request_id, fingerprint):
                return replay
            self.store.save_family_delivery("memory_document_publish", fingerprint, envelope, receipt, object_uri=uri)
        return receipt

    def _dispatch_document(self, app: str, operation: str, request: handoffs.DocumentDispatch, origin: handoffs.Ref,
                           payload: dict) -> dict:
        delivery = {
            "v": 1, "flow_id": f"kafka-{request.doc}", "origin": origin.model_dump(exclude_none=True),
            "scope": request.scope, "project": request.project.model_dump(exclude_none=True), "payload": payload,
        }
        fingerprint = sha256_of(json.dumps([operation, delivery], sort_keys=True).encode())
        request_id = delivery["request_id"] = f"kafka-{fingerprint}"
        if replay := self._delivery_replay(request_id, fingerprint):
            return replay
        outcome = self._unwrap(self._fcall(app, operation, delivery))
        if not outcome.get("ok"):
            return {"status": "failed", "request_id": request_id, "code": "destination_unavailable", "retryable": True}
        receipt = {key: value for key, value in outcome.items() if key != "ok"}
        if receipt.get("status") != "done":
            return receipt
        with self.store.db.transaction():
            if replay := self._delivery_replay(request_id, fingerprint):
                return replay
            self.store.save_family_delivery(operation, fingerprint, delivery, receipt, object_uri=origin.uri)
        return receipt

    def send_study_passages(self, request: handoffs.SendStudyPassages) -> dict:
        origin = self._document_revision(request.doc)
        passages = [
            {"source": {**origin.model_dump(exclude_none=True), "locator": f"page:{passage.page}"}, "excerpt": passage.excerpt}
            for passage in request.passages
        ]
        return self._dispatch_document("hypatia", "study_import_passages", request, origin, {
            "passages": passages, "notebook": request.notebook.model_dump(exclude_none=True),
        })

    def attach_to_application(self, request: handoffs.AttachToApplication) -> dict:
        origin = self._document_revision(request.doc)
        return self._dispatch_document("jobhunter", "application_attach_record", request, origin, {
            "application": request.application.model_dump(exclude_none=True), "document": origin.model_dump(exclude_none=True),
            "purpose": request.purpose,
        })

    def _minutes_revision(self, asset: handoffs.Asset) -> tuple[bytes, str]:
        """The exact version of some minutes, asked to the app that writes them and checked against the announced hash."""
        result = self._unwrap(self._fcall("talos", "minutes_revision_get", {
            "minutes_id": handoffs.record_id(asset.file, "talos", "minutes"), "revision": int(asset.file.revision)}, timeout=40.0))
        text = result.get("text")
        if not isinstance(text, str):
            raise KafkaError("source_unavailable", "The app that keeps the minutes did not answer.")
        data = text.encode("utf-8")
        if len(data) != asset.size_bytes or sha256_of(data) != asset.sha256.lower():
            raise KafkaError("revision_unavailable", "The minutes differ from the requested version.")
        return data, str(result.get("filename") or "minutes.md")

    def _revision_file(self, asset: handoffs.Asset) -> tuple[bytes, str]:
        if asset.file.uri.startswith(MINUTES_URI):
            return self._minutes_revision(asset)
        file_id = handoffs.record_id(asset.file, "atlas", "file")
        result = self._unwrap(self._fcall("atlas", "atlas_file_download", {
            "file_id": file_id, "revision": asset.file.revision,
        }))
        if result.get("state") == "revision_unavailable":
            raise KafkaError("revision_unavailable", "The requested file revision is unavailable.")
        address = result.get("download_url")
        base = self.app_url("atlas") if self.app_url and address else ""
        if not base:
            raise KafkaError("source_unavailable", "The file provider did not return a download.")
        try:
            with httpx.Client(base_url=base, timeout=30, trust_env=False) as client:
                # The local file server issues its browser session on the app's home route.
                client.get("/").raise_for_status()
                with client.stream("GET", address) as response:
                    if response.status_code in (404, 409):
                        raise KafkaError("revision_unavailable", "The requested file revision is unavailable.")
                    response.raise_for_status()
                    data = bytearray()
                    for chunk in response.iter_bytes():
                        data.extend(chunk)
                        if len(data) > readers.MAX_FILE_BYTES:
                            raise KafkaError("too_large", "The file is larger than the archive accepts.")
        except httpx.HTTPError as error:
            raise KafkaError("source_unavailable", "The file revision could not be downloaded.") from error
        if len(data) != asset.size_bytes or sha256_of(data) != asset.sha256.lower():
            raise KafkaError("revision_unavailable", "The downloaded bytes differ from the requested revision.")
        return bytes(data), result.get("filename") or file_id

    def _atlas_file_revision(self, request: handoffs.ArchiveFamilyFile) -> dict:
        address = urlsplit(request.uri)
        requested = request.revision or parse_qs(address.query).get("revision", [None])[0]
        supplied = handoffs.Ref(uri=request.uri, revision=requested or "")
        file_id = handoffs.record_id(supplied, "atlas", "file")
        args = {"file_id": file_id, **({"revision": requested} if requested else {})}
        metadata = self._unwrap(self._fcall("atlas", "atlas_file_revision", args))
        if not metadata.get("ok"):
            raise KafkaError("source_unavailable", "The file provider did not answer.")
        return metadata

    def family_file_revision_link(self, request: handoffs.ArchiveFamilyFile) -> dict:
        metadata = self._atlas_file_revision(request)
        view = metadata.get("view_url")
        if not view:
            raise KafkaError("revision_unavailable", "The file provider does not know this revision.", status=404)
        base = self.app_url("atlas") if self.app_url else ""
        if not base:
            raise KafkaError("source_unavailable", "The file provider is unavailable.", status=503)
        return {"source": metadata["ref"], "url": urljoin(base, view)}

    def archive_family_file(self, request: handoffs.ArchiveFamilyFile) -> dict:
        metadata = self._atlas_file_revision(request)
        if metadata.get("state") != "available":
            raise KafkaError("revision_unavailable", "The requested file revision is unavailable.")
        origin = handoffs.Ref.model_validate(metadata["ref"])
        fingerprint = sha256_of(f"{origin.uri}\n{origin.revision}".encode())
        request_id = f"kafka-file-{fingerprint}"
        if replay := self._delivery_replay(request_id, fingerprint):
            return replay
        asset = handoffs.Asset(file=origin, size_bytes=metadata["size_bytes"],
                               sha256=origin.revision.removeprefix("sha256:"), mime="application/octet-stream")
        data, filename = self._revision_file(asset)
        with self.store.db.transaction():
            if replay := self._delivery_replay(request_id, fingerprint):
                return replay
            archived = self.ingest_bytes(data, filename, source="upload", source_ref=origin.uri, quiet=True)
            doc = archived["document"]
            result = handoffs.Ref(uri=self.doc_ref(doc["id"]), revision=doc["file_sha"])
            receipt = {"status": "done", "request_id": request_id, "result": result.model_dump(exclude_none=True),
                       "outputs": [handoffs.Ref(uri=self.doc_ref(item["id"]), revision=item["file_sha"]).model_dump(exclude_none=True)
                                   for item in archived["documents"] if item["id"] != doc["id"]],
                       "details": {"created": archived["created"]}}
            envelope = {"request_id": request_id, "origin": origin.model_dump(exclude_none=True),
                        "payload": {"source_revision": origin.revision}}
            self.store.save_family_delivery("atlas_file_archive", fingerprint, envelope, receipt, object_uri=result.uri)
            return receipt

    def archive_revision(self, request: handoffs.ArchiveRevision) -> dict:
        operation = "archive_revision"
        fingerprint = handoffs.fingerprint(operation, request)
        if replay := self._delivery_replay(request.request_id, fingerprint):
            return replay
        payload = request.payload
        dossier_id = handoffs.record_id(payload.dossier, "kafka", "dossier")
        self.store.dossier(dossier_id)
        try:
            data, filename = self._revision_file(payload.rendered)
        except KafkaError as error:
            return {"status": "failed", "request_id": request.request_id, "code": error.code,
                    "retryable": error.code == "source_unavailable"}
        with self.store.db.transaction():
            if replay := self._delivery_replay(request.request_id, fingerprint):
                return replay
            row = self.store.dossier(dossier_id)
            ingested = self.ingest_bytes(data, filename, source="upload", source_ref=request.origin.uri, quiet=True)
            documents = ingested["documents"]
            self._attach_dossier_sources(row, documents)
            doc = ingested["document"]
            if ingested["created"] and request.origin.uri.startswith(MINUTES_URI):
                doc = self.store.update_document(doc["id"], state=M.OK)     # there is nothing to check in one's own minutes
            result = handoffs.Ref(uri=self.doc_ref(doc["id"]), revision=doc["file_sha"])
            receipt = handoffs.completed(request, result, details={"dossier": payload.dossier.uri})
            receipt["outputs"] = [
                handoffs.Ref(uri=self.doc_ref(item["id"]), revision=item["file_sha"]).model_dump(exclude_none=True)
                for item in documents if item["id"] != doc["id"]
            ]
            self.store.save_family_delivery(operation, fingerprint, request.model_dump(mode="json"), receipt,
                                            object_uri=result.uri, dossier_id=dossier_id)
            return receipt

    def ingest_bytes(self, data: bytes, name: str, *, source: str = "upload", source_ref: str = "", mail: Optional[dict[str, Any]] = None,
                     received_ts: Optional[float] = None, quiet: bool = False) -> dict[str, Any]:
        """Store and read one file. ``created`` is False when the same content is already filed (``document`` is then the existing one)."""
        if not data:
            raise KafkaError("invalid", "The file is empty.")
        if len(data) > readers.MAX_FILE_BYTES:
            raise KafkaError("too_large", f"{name} is larger than {readers.MAX_FILE_BYTES // (1024 * 1024)} MB.")
        sha = sha256_of(data)
        existing = self.store.document_by_sha(sha)
        if existing is not None:
            return {"created": False, "document": existing, "documents": [existing], "duplicate_of": existing["id"]}
        name = os.path.basename(str(name or "")) or "document"
        notes: list[str] = []
        try:
            read = readers.read_bytes(name, data, self.ocr)
        except readers.ReadError as exc:
            read = readers.ReadResult("unsupported", readers.sniff(name, data) or "bin", "application/octet-stream", [], 0, [f"unreadable: {exc}"])
        notes.extend(read.notes)
        if read.kind == "eml":
            return self._ingest_eml(data, name, sha, read, source=source, source_ref=source_ref, received_ts=received_ts, quiet=quiet)
        self.files.put(data, read.ext, sha)
        mail = dict(mail or {})
        doc = self.store.create_document(
            title=Path(name).stem[:160], file_sha=sha, file_ext=read.ext, file_name=name, mime=read.mime, size=len(data), pages=len(read.pages),
            ocr=bool(read.ocr_pages), source=source, source_ref=source_ref, mail_subject=str(mail.get("subject") or "")[:300],
            mail_from=_format_sender(mail), received_ts=received_ts if received_ts is not None else mail.get("ts"),
            state=M.REVIEW, facts={"notes": notes, "edited": [], **({"ocr_engine": read.engine} if read.engine else {})})
        if read.kind == "unsupported":
            self.store.update_document(doc["id"], title=Path(name).stem[:160] or name, state=M.REVIEW,
                                       facts={"notes": notes or ["unsupported type"], "edited": [], "unsupported": True})
            self.store.set_pages(doc["id"], doc["title"], "", [])
            return {"created": True, "document": self.store.document(doc["id"]), "documents": [self.store.document(doc["id"])],
                    "notes": notes or ["unsupported type"]}
        self.store.set_pages(doc["id"], doc["title"], "", read.pages, structures=read.structures)
        doc = self.process_document(doc["id"], quiet=quiet, announce=True)
        return {"created": True, "document": doc, "documents": [doc], "notes": notes}

    def _ingest_eml(self, data: bytes, name: str, sha: str, read: readers.ReadResult, *, source: str, source_ref: str,
                    received_ts: Optional[float], quiet: bool) -> dict[str, Any]:
        mail = read.mail
        ref = source_ref or mail.get("message_id") or f"eml:{sha[:16]}"
        out: list[dict[str, Any]] = []
        created_any = False
        body = (read.pages[0] if read.pages else "").strip()
        if body:
            probe = self._probe_text(body, mail)
            if probe.kind != M.OTHER and probe.kind_score >= 10:
                self.files.put(data, "eml", sha)
                doc = self.store.create_document(
                    title=clamp_text(str(mail.get("subject") or Path(name).stem), 160), file_sha=sha, file_ext="eml", file_name=name,
                    mime=readers.MIME["eml"], size=len(data), pages=1, source=source, source_ref=ref, mail_subject=str(mail.get("subject") or "")[:300],
                    mail_from=_format_sender(mail), received_ts=mail.get("ts") or received_ts, state=M.REVIEW, facts={"notes": [], "edited": []})
                self.store.set_pages(doc["id"], doc["title"], "", read.pages)
                out.append(self.process_document(doc["id"], quiet=quiet, announce=True))
                created_any = True
        for child in read.children:
            result = self.ingest_bytes(child.data, child.name, source=source, source_ref=ref, mail=mail, received_ts=mail.get("ts") or received_ts, quiet=quiet)
            created_any = created_any or result["created"]
            out.extend(result["documents"])
        if not out:
            return {"created": False, "document": None, "documents": [], "notes": ["no_documents_in_mail"]}
        return {"created": created_any, "document": out[0], "documents": out, "notes": []}

    def ingest_text(self, title: str, text: str, *, source: str = "paste", source_ref: str = "", mail: Optional[dict[str, Any]] = None,
                    received_ts: Optional[float] = None, quiet: bool = False) -> dict[str, Any]:
        text = readers.clean_text(text or "")
        if len(text.strip()) < 10:
            raise KafkaError("invalid", "The text is too short to be a document.")
        data = text.encode("utf-8")
        name = (title.strip() or "text")[:80] + ".txt"
        existing = self.store.document_by_sha(sha256_of(data))
        if existing is not None:
            return {"created": False, "document": existing, "documents": [existing], "duplicate_of": existing["id"]}
        sha = sha256_of(data)
        self.files.put(data, "txt", sha)
        mail = dict(mail or {})
        doc = self.store.create_document(
            title=clamp_text(title.strip() or text.strip().splitlines()[0], 160), file_sha=sha, file_ext="txt", file_name=name, mime="text/plain",
            size=len(data), pages=0, source=source, source_ref=source_ref, mail_subject=str(mail.get("subject") or "")[:300],
            mail_from=_format_sender(mail), received_ts=received_ts if received_ts is not None else mail.get("ts"), state=M.REVIEW,
            facts={"notes": [], "edited": [], "title_given": bool(title.strip())})
        pages = readers.split_pages(text[:readers.MAX_TEXT_CHARS])
        self.store.set_pages(doc["id"], doc["title"], "", pages)
        self.store.update_document(doc["id"], pages=len(pages))
        doc = self.process_document(doc["id"], quiet=quiet, announce=True)
        return {"created": True, "document": doc, "documents": [doc]}

    def ingest_path(self, path: str, *, source: str = "upload", source_ref: str = "", quiet: bool = False) -> dict[str, Any]:
        reason = paths.unsafe_file(path, self.data_dir)
        if reason:
            raise KafkaError("forbidden", f"Cannot read {path}: {reason}.", "Give the path of a document (PDF, image, .eml, .txt, .html, .docx, .pptx) outside system folders.")
        p = Path(path).expanduser().resolve()
        if p.suffix.lower().lstrip(".") not in readers.SUPPORTED_EXT:
            raise KafkaError("unsupported", f"{p.suffix or 'That'} files are not documents Kafka can read.", f"Supported: {', '.join(sorted(readers.SUPPORTED_EXT))}.")
        try:
            size = p.stat().st_size
        except OSError as exc:
            raise KafkaError("not_found", f"Cannot read {path}.") from exc
        if size > readers.MAX_FILE_BYTES:
            raise KafkaError("too_large", f"{p.name} is larger than {readers.MAX_FILE_BYTES // (1024 * 1024)} MB.")
        return self.ingest_bytes(p.read_bytes(), p.name, source=source, source_ref=source_ref or str(p), quiet=quiet)

    def apply_given(self, result: dict[str, Any], *, kind: str = "", item: str = "") -> dict[str, Any]:
        """Apply a kind or item stated by the caller (another app, the assistant) to what was just filed, like a user edit.
        A document already on file keeps a kind or item the user corrected before."""
        values = {k: v for k, v in (("kind", kind), ("item", item.strip())) if v}
        if not values:
            return result
        docs = []
        for doc in result.get("documents") or []:
            if doc is None:
                continue
            edited = set((doc.get("facts") or {}).get("edited") or [])
            todo = values if result.get("created") else {k: v for k, v in values.items() if k not in edited}
            docs.append(self.update_document(doc["id"], todo) if todo else doc)
        return {**result, "documents": docs, "document": docs[0] if docs else result.get("document")}

    def _probe_text(self, text: str, mail: dict[str, Any]) -> Extraction:
        meta = Meta(from_name=str(mail.get("from_name") or ""), from_address=str(mail.get("from_address") or ""), subject=str(mail.get("subject") or ""))
        return extract([text], meta, self.ctx())

    # ================================================================== processing
    def _meta(self, doc: dict[str, Any]) -> Meta:
        raw = str(doc.get("mail_from") or "")
        m = re.match(r"^\s*\"?(.*?)\"?\s*<([^<>@\s]+@[^<>\s]+)>\s*$", raw)
        # «Ejemplo, PBC <x@y>»: parseaddr splits at the comma and loses the name
        name, address = (m.group(1).strip(), m.group(2).strip()) if m else parseaddr(raw)
        received = ts_date(doc.get("received_ts"))
        return Meta(from_name=name, from_address=address, subject=doc.get("mail_subject") or "", received=received,
                    source=doc.get("source") or "upload", file_name=doc.get("file_name") or "")

    def process_document(self, did: str, *, quiet: bool = False, announce: bool = False, llm: bool = False,
                         hints: Optional[Hints] = None) -> dict[str, Any]:
        """(Re)run the extraction for a stored document and apply it, keeping what the user edited."""
        doc = self.store.document(did)
        facts = dict(doc.get("facts") or {})
        facts.setdefault("edited", [])
        pages = [p["text"] for p in self.store.pages(did)]
        if doc["source"] == "phileas" and not pages:
            return self._refresh_phileas_doc(doc)
        ex = extract(pages, self._meta(doc), self.ctx(doc), hints)
        if llm and hints is None and self.llm is not None and ex.state == M.REVIEW:
            got = self.llm.hints("\n\n".join(pages))
            facts["llm"] = {"tried_ts": self.clock(), "used": got is not None, "error": getattr(self.llm, "last_error", "") if got is None else ""}
            if got is not None:
                ex = extract(pages, self._meta(doc), self.ctx(doc), got)
        edited = set(facts["edited"])
        fields: dict[str, Any] = {}
        keep = lambda name: name in edited  # noqa: E731
        if not keep("kind"):
            fields["kind"] = ex.kind
        fields["issuer"] = ex.issuer.name if not keep("issuer") else doc["issuer"]
        fields["issuer_key"] = issuer_key(fields["issuer"]) or ex.issuer.key
        if not keep("ref"):
            fields["ref"] = ex.ref
        if not keep("amount"):
            fields["amount"] = ex.amount
            fields["currency"] = (ex.currency or "EUR") if ex.amount is not None else ""
        if not keep("issue_date"):
            fields["issue_date"] = ex.issue_date
        if not keep("period_from"):
            fields["period_from"] = ex.period_from
        if not keep("period_to"):
            fields["period_to"] = ex.period_to
        if not keep("item"):
            fields["item"] = ex.item
        if not keep("title") and not facts.get("title_given"):
            fields["title"] = ex.title or doc["title"]
        fields["confidence"] = ex.confidence
        if not keep("state"):
            fields["state"] = M.REVIEW if ex.state == M.REVIEW else M.OK
        elif doc["state"] == M.OK and ex.state == M.REVIEW:
            fields["state"] = M.OK
        joined = "\n".join(pages)[:60_000]
        facts.update({"ref_what": ex.ref_what, "order_ref": refs_mod.find_order_ref(joined, fold(joined)),
                      "extracted": ex.facts, "notes": sorted(set((facts.get("notes") or []) + ex.notes)), "kind_reasons": ex.kind_reasons,
                      "amount_reduced": ex.amount_reduced, "period_hint": ex.period_hint, "processed": self.clock(),
                      "relative": [{"n": p.n, "unit": p.unit, "working": p.working, "purpose": p.purpose, "raw": p.raw} for p in ex.periods]})
        facts["notes"] = [n for n in facts["notes"] if n not in ("no_deadline_found", "kind_unknown", "no_dates") or n in ex.notes]
        doc = self.store.update_document(did, **fields, facts=facts)
        old_past_quiet = quiet or self._is_history(doc)
        self._merge_deadlines(doc, ex, quiet=old_past_quiet)
        self._apply_links(doc)
        self._join_series(doc, ex, quiet=old_past_quiet)
        doc = self.store.document(did)
        self._fold_series_deadlines(doc)
        if ex.refund:
            self._take_back(doc)
        if announce:
            self._announce_document(doc, quiet=old_past_quiet)
            if not old_past_quiet:
                self._emit_archived(doc)
            self._auto_link_ledger(doc)
            doc = self.store.document(did)
            if (doc["state"] == M.REVIEW and self.setting("extract.llm", "auto") == "auto" and self.llm is not None and self.submit is not None
                    and "llm" not in (doc.get("facts") or {})):
                try:
                    self.submit("llm", did)
                except Exception:  # noqa: BLE001
                    log.info("could not queue the model pass for %s", did)
        return doc

    def _is_history(self, doc: dict[str, Any]) -> bool:
        ts = doc.get("received_ts")
        return bool(ts) and self.clock() - float(ts) > QUIET_AGE_S

    def llm_pass(self, did: str) -> dict[str, Any]:
        """Ask the local model about a document that stayed in review. Skips silently when no model answers."""
        if self.llm is None:
            return {"llm": "unavailable", "reason": "no model pass configured"}
        ok, why = self.llm.available()
        if not ok:
            doc = self.store.document(did)
            facts = dict(doc.get("facts") or {})
            facts["llm"] = {"tried_ts": self.clock(), "used": False, "error": why}
            self.store.update_document(did, facts=facts)
            return {"llm": "unavailable", "reason": why}
        before = self.store.document(did)
        doc = self.process_document(did, llm=True)
        return {"llm": "used" if (doc.get("facts") or {}).get("llm", {}).get("used") else "no_answer", "state": doc["state"],
                "was": before["state"], "document": doc["id"]}

    def reprocess(self, did: str, *, llm: bool = False) -> dict[str, Any]:
        doc = self.store.document(did)
        if llm and self.llm is not None:
            ok, why = self.llm.available()
            if not ok:
                result = self.process_document(did)
                return {"document": result, "llm": "unavailable", "reason": why}
        result = self.process_document(did, llm=llm)
        return {"document": result, "llm": ("used" if (result.get("facts") or {}).get("llm", {}).get("used") else "off") if llm else "off",
                "unchanged_edited": (doc.get("facts") or {}).get("edited") or []}

    # ------------------------------------------------------------------ deadlines from an extraction
    def _merge_deadlines(self, doc: dict[str, Any], ex: Extraction, *, quiet: bool) -> None:
        today = self.today()
        existing = [d for d in self.store.doc_deadlines(doc["id"]) if d["auto"]]
        pool = list(existing)
        pending = []
        # The agreements of archived minutes arrive as deadlines of their own, tied to their place in the minutes.
        for draft in () if str(doc.get("source_ref") or "").startswith(MINUTES_URI) else ex.deadlines:
            match = next((e for e in pool if e["key"] == draft.key and e["date"] == draft.date.isoformat()), None)
            if match is not None:
                pool.remove(match)
                self._refresh_deadline(match, draft)
            else:
                pending.append(draft)
        for draft in pending:
            same_key = next((e for e in pool if e["key"] == draft.key), None)
            if same_key is not None:
                pool.remove(same_key)
                if same_key["edited"]:
                    continue
                self._refresh_deadline(same_key, draft, date_changed=True)
                continue
            past = draft.date < today
            state = M.DONE if (past and quiet) else M.OPEN
            notified = [] if state == M.OPEN else [*draft.remind, "overdue"]
            created = self.store.create_deadline(doc_id=doc["id"], kind=draft.kind, title=draft.title, date=draft.date.isoformat(), basis=draft.basis,
                                                 evidence=draft.evidence, page=draft.page, confidence=draft.confidence, state=state,
                                                 remind=draft.remind, notified=notified, amount=draft.amount, recurring=draft.recurring, key=draft.key,
                                                 auto=True, done_ts=self.clock() if state == M.DONE else None)
            if not quiet:
                self._emit_deadline_created(created)
        for stale in pool:
            if stale["state"] == M.OPEN and not stale["edited"]:
                self.store.delete_deadline(stale["id"])

    def _refresh_deadline(self, existing: dict[str, Any], draft: Any, date_changed: bool = False) -> None:
        fields: dict[str, Any] = {"basis": draft.basis, "evidence": draft.evidence, "page": draft.page,
                                  "confidence": draft.confidence, "amount": draft.amount}
        if not existing["edited"]:
            fields["title"] = draft.title             # a title the person wrote is kept, like the date
            fields["recurring"] = draft.recurring
            fields["remind"] = draft.remind
            if date_changed:
                fields.update(date=draft.date.isoformat(), notified=[])
        elif date_changed:
            return
        self.store.update_deadline(existing["id"], **fields)

    # ------------------------------------------------------------------ announcements, series and prices
    def _announce_document(self, doc: dict[str, Any], *, quiet: bool) -> None:
        if quiet:
            return
        es = self.lang() == "es"
        kind = M.kind_label(doc["kind"], self.lang())
        title = (f"Nuevo documento: {doc['title']}" if es else f"New document: {doc['title']}")
        body = ", ".join(x for x in (kind, doc.get("issuer"), format_money(doc.get("amount"), doc.get("currency") or "EUR", "es" if es else "en")) if x)
        event = {"id": f"doc:{doc['id']}", "type": M.N_DOC, "severity": "low", "title": title, "summary": body, "url": self.link_to(doc["id"]),
                 "bus": "kafka.document.added", "data": {"doc_id": doc["id"], "title": doc["title"], "kind": doc["kind"], "issuer": doc["issuer"]}}
        self._send(event, ["hub"], doc_id=doc["id"], deadline_id=None, dedupe=f"doc:{doc['id']}")

    def _join_series(self, doc: dict[str, Any], ex: Extraction, *, quiet: bool) -> None:
        key = doc.get("issuer_key") or ""
        series_id: Optional[str] = None
        if key and doc["kind"] in M.KINDS:
            ref = ex.series_ref if (ex.series_ref and doc["kind"] != M.OTHER) else ""
            if doc["ref"] and "ref" in ((doc.get("facts") or {}).get("edited") or []):
                ref = doc["ref"]
            if ref or doc["kind"] in SERIES_KINDS:
                found = self.store.find_series(key, ref, "" if ref else doc["kind"])
                if found is None:
                    label = ", ".join(x for x in (doc["issuer"] or key, ref or M.kind_label(doc["kind"], self.lang())) if x)
                    found = self.store.create_series(doc["kind"], key, ref, label)
                series_id = found["id"]
        if (doc.get("series_id") or None) != series_id:
            self.store.update_document(doc["id"], series_id=series_id)
            self.store.drop_empty_series()
        if series_id and not quiet:
            self.check_price(self.store.document(doc["id"]))

    def _fold_series_deadlines(self, doc: dict[str, Any]) -> None:
        """The renewal notice and the policy it renews state the same date: one deadline stays, on the newest paper of the series.

        What an older paper calls a payment and a newer one the renewal, the same day, is one charge."""
        if not doc.get("series_id") or doc["kind"] not in (M.INSURANCE, M.SUBSCRIPTION, M.CONTRACT):
            return
        kept: dict[tuple[str, str], str] = {}
        papers = sorted(self.store.series_documents(doc["series_id"]), key=lambda d: (d.get("issue_date") or "", d["created_ts"]), reverse=True)
        for paper in papers:
            for t in self.store.doc_deadlines(paper["id"]):
                if t["state"] != M.OPEN or not t["auto"]:
                    continue
                charge = t["kind"] in (M.PAYMENT, M.RENEWAL)
                newer = kept.get(("charge", t["date"])) if charge else None
                first = kept.setdefault((t["key"], t["date"]), paper["title"])
                if newer is not None and newer is not paper["title"]:
                    first = newer
                elif charge:
                    kept[("charge", t["date"])] = paper["title"]
                if first is not paper["title"] and not t["edited"]:
                    note = (f"Lo recoge «{first}»." if self.lang() == "es" else f"Kept on “{first}”.")
                    self.store.update_deadline(t["id"], state=M.DISMISSED, done_ts=self.clock(), notes=note)

    def price_history(self, series_id: str) -> list[dict[str, Any]]:
        rows, previous = [], None
        for d in self.store.series_documents(series_id):
            amount = d.get("amount")
            change = pct = None
            if previous is not None and amount is not None and previous > 0:
                change = round(amount - previous, 2)
                pct = round((amount - previous) / previous * 100, 1)
            rows.append({"doc_id": d["id"], "title": d["title"], "date": d.get("period_to") or d.get("period_from") or d.get("issue_date") or "",
                         "issue_date": d.get("issue_date") or "", "amount": amount, "currency": d.get("currency") or "EUR", "change": change, "pct": pct})
            if amount is not None:
                previous = amount
        return rows

    def check_price(self, doc: dict[str, Any]) -> bool:
        """Notify once when this (newest) document of a series costs ``prices.alert_pct`` % more than the one before."""
        kinds = PRICE_KINDS + ((M.BILL,) if self.setting("prices.bills", "0") == "1" else ())
        if doc["kind"] not in kinds or not doc.get("series_id") or doc.get("amount") is None:
            return False
        try:
            threshold = float(self.setting("prices.alert_pct", "5"))
        except ValueError:
            threshold = 5.0
        docs = [d for d in self.store.series_documents(doc["series_id"]) if d.get("amount") is not None]
        if len(docs) < 2 or docs[-1]["id"] != doc["id"]:
            return False
        old = docs[-2]["amount"]
        if not old or old <= 0:
            return False
        pct = (doc["amount"] - old) / old * 100
        if pct < threshold:
            return False
        stamp = ts_date(doc.get("received_ts")) or parse_iso(doc.get("issue_date")) or self.today()
        if (self.today() - stamp).days > PRICE_RECENT_DAYS:
            return False
        dedupe = f"price:{doc['series_id']}:{doc['id']}"
        if self.store.notified(dedupe):
            return False
        es = self.lang() == "es"
        noun = texts.tr(self.lang(), "noun_insurance" if doc["kind"] == M.INSURANCE else "noun_subscription" if doc["kind"] == M.SUBSCRIPTION else "noun_other")
        pct_text = f"{pct:.0f}"
        title = texts.tr(self.lang(), "price_change", issuer=doc["issuer"] or "?", noun=noun, pct=pct_text,
                         old=format_money(old, doc.get("currency") or "EUR", "es" if es else "en"), new=format_money(doc["amount"], doc.get("currency") or "EUR", "es" if es else "en"))
        event = {"id": dedupe, "type": M.N_PRICE, "severity": "medium", "title": title, "summary": doc["title"], "url": self.link_to(doc["id"]),
                 "bus": "kafka.price.change", "data": {"series": doc["series_id"], "issuer": doc["issuer"], "old": old, "new": doc["amount"], "pct": round(pct, 1)}}
        self._send(event, ["toast", "hub", "ntfy", "telegram", "email"], doc_id=doc["id"], deadline_id=None, dedupe=dedupe)
        return True

    # ================================================================== editing
    def update_document(self, did: str, values: dict[str, Any]) -> dict[str, Any]:
        doc = self.store.document(did)
        facts = dict(doc.get("facts") or {})
        edited = set(facts.get("edited") or [])
        fields: dict[str, Any] = {}
        recompute = False
        for name, value in values.items():
            if value is None:
                continue
            if name == "warranty_years":
                try:
                    years = float(value)
                except (TypeError, ValueError) as exc:
                    raise KafkaError("invalid", "warranty_years must be a number.") from exc
                if not 0 < years <= 10:
                    raise KafkaError("invalid", "warranty_years must be between 0 and 10.")
                facts["warranty_months"] = int(round(years * 12))
                recompute = True
                continue
            if name not in EDITABLE:
                continue
            if name == "kind" and value not in M.KINDS:
                raise KafkaError("invalid", f"Unknown kind {value}.", f"Known: {', '.join(M.KINDS)}.")
            if name == "state" and value not in M.DOC_STATES:
                raise KafkaError("invalid", f"Unknown state {value}.", f"Known: {', '.join(M.DOC_STATES)}.")
            if name in ("issue_date", "period_from", "period_to") and _bad_date(value):
                raise KafkaError("invalid", f"{name} must be YYYY-MM-DD.")
            if name == "amount":
                value = None if value == "" else float(value)
                if value is not None and value < 0:
                    raise KafkaError("invalid", "amount cannot be negative.")
            if name == "tags":
                value = [str(t).strip()[:40] for t in (value if isinstance(value, list) else str(value).split(",")) if str(t).strip()][:20]
            if name in ("title", "issuer", "ref", "item", "notes"):
                value = str(value).strip()[: 4000 if name == "notes" else 160]
            fields[name] = value
            if name not in ("tags", "notes") and doc.get(name) != value:
                edited.add(name)
            if name in OVERRIDE_FIELDS:
                recompute = True
        if "issuer" in fields:
            fields["issuer_key"] = issuer_key(fields["issuer"])
        if "amount" in fields:
            fields["currency"] = (doc.get("currency") or "EUR") if fields["amount"] is not None else ""
        if "title" in fields and not fields["title"]:
            raise KafkaError("invalid", "The title cannot be empty.")
        facts["edited"] = sorted(edited)
        facts["edited_ts"] = self.clock()           # by somebody: a new reading or a check of the whole archive does not move it
        self.store.update_document(did, **fields, facts=facts)
        if recompute and not rehearsing():   # a proposal only shows what was corrected; its deadlines follow when it is kept
            self.process_document(did)
        return self.store.document(did)

    def delete_document(self, did: str) -> dict[str, Any]:
        doc = self.store.document(did)
        sha, ext = doc.get("file_sha") or "", doc.get("file_ext") or ""
        shared = bool(sha) and self.store.sha_users(sha, excluding=did) > 0
        self.store.delete_document(did)
        removed = False
        if sha and not shared:
            removed = self.files.remove(sha, ext)
        if self.page_cache_dir:
            for png in self.page_cache_dir.glob(f"{did}-*.png"):
                try:
                    png.unlink()
                except OSError:
                    pass
        self.store.drop_empty_series()
        return {"deleted": did, "file_removed": removed, "file_kept_for_other_documents": shared}

    # ------------------------------------------------------------------ deadline actions
    def add_deadline(self, *, title: str, date_: str, kind: str = M.CUSTOM, remind: Optional[list[int]] = None, doc_id: str = "",
                     recurring: str = "none", notes: str = "", amount: Optional[float] = None) -> dict[str, Any]:
        day = parse_iso(date_)
        if day is None or len(str(date_).strip()) < 10:
            raise KafkaError("invalid", "date must be YYYY-MM-DD.")
        if kind not in M.DEADLINE_KINDS:
            raise KafkaError("invalid", f"Unknown kind {kind}.", f"Known: {', '.join(M.DEADLINE_KINDS)}.")
        if recurring not in M.RECURRING:
            raise KafkaError("invalid", f"recurring must be one of {', '.join(M.RECURRING)}.")
        if doc_id:
            self.store.document(doc_id)
        leads = sorted({int(x) for x in remind}, reverse=True) if remind else self.lead_days(kind)
        title = (title or "").strip()
        if not title:
            raise KafkaError("invalid", "The deadline needs a title.")
        notified = ["overdue"] if day < self.today() else []
        created = self.store.create_deadline(doc_id=doc_id or None, kind=kind, title=title[:160], date=day.isoformat(),
                                             basis=texts.tr(self.lang(), "custom_basis"), confidence=100, state=M.OPEN, remind=leads,
                                             notified=notified, amount=amount, recurring=recurring, key="manual", auto=False, edited=True, notes=notes[:2000])
        self._emit_deadline_created(created)
        return created

    def deadline_from_citation(self, request: handoffs.DeadlineFromCitation) -> dict:
        operation = "deadline_from_citation"
        origin = request.citation.source
        fingerprint = sha256_of(request.model_dump_json(exclude={"dossier"} if not request.dossier else None).encode())
        request_id = f"kafka-citation-deadline-{fingerprint}"
        with self.store.db.transaction():
            if replay := self._delivery_replay(request_id, fingerprint):
                return replay
            dossier = self.store.dossier(request.dossier) if request.dossier else None
            doc_id, page = self._citation_document_page(origin)
            deadline = self.add_deadline(title=request.title, date_=request.due, doc_id=doc_id)
            self.store.update_deadline(deadline["id"], page=page, evidence=request.citation.excerpt)
            result = {"uri": f"hoard://kafka/deadline/{deadline['id']}", "revision": str(deadline["created_ts"])}
            receipt = {"status": "done", "request_id": request_id, "result": result,
                       "outputs": [], "details": {"deadline": deadline["id"]}}
            envelope = {"request_id": request_id, "origin": origin.model_dump(exclude_none=True),
                        "payload": {"due": deadline["date"], "citations": [request.citation.model_dump(exclude_none=True)]}}
            if dossier:
                envelope["payload"]["dossier"] = {"uri": f"hoard://kafka/dossier/{dossier['id']}", "revision": str(dossier["updated_ts"])}
            self.store.save_family_delivery(operation, fingerprint, envelope, receipt, object_uri=result["uri"],
                                            dossier_id=dossier["id"] if dossier else "")
            return receipt

    def _citation_document_page(self, source: handoffs.Ref) -> tuple[str, int | None]:
        if source.uri.startswith("hoard://kafka/document/"):
            doc_id = handoffs.record_id(source, "kafka", "document")
            if self.store.find_document(doc_id):
                page = re.match(r"page:(\d+)", source.locator or "")
                return doc_id, int(page[1]) if page else None
        return "", None

    # ------------------------------------------------------------------ deadlines kept for another app (source + external key)
    def deadline_from_agreement(self, request: handoffs.DeadlineFromAgreement) -> dict:
        operation = "deadline_from_agreement"
        fingerprint = handoffs.fingerprint(operation, request)
        payload = request.payload
        with self.store.db.transaction():
            if replay := self._delivery_replay(request.request_id, fingerprint):
                return replay
            dossier_id = handoffs.record_id(payload.dossier, "kafka", "dossier")
            self.store.dossier(dossier_id)
            source = urlsplit(request.origin.uri).netloc
            external_key = "agreement:" + sha256_of(f"{request.origin.uri}\n{payload.key}".encode())
            doc_id, page = self._citation_document_page(payload.agreement.source)
            outcome = self.upsert_external(
                source=source, external_key=external_key, title=payload.agreement.excerpt, date_=payload.due,
                doc_id=doc_id, source_ref=request.origin.uri, basis=payload.agreement.excerpt,
            )
            deadline_id = outcome["deadline"]["id"]
            self.store.update_deadline(deadline_id, doc_id=doc_id or None, page=page,
                                       evidence=payload.agreement.excerpt)
            result = handoffs.Ref(uri=f"hoard://kafka/deadline/{deadline_id}", revision=request.origin.revision)
            receipt = handoffs.completed(request, result, details={"dossier": payload.dossier.uri, "action": outcome["action"]})
            self.store.save_family_delivery(operation, fingerprint, request.model_dump(mode="json"), receipt,
                                            object_uri=result.uri, dossier_id=dossier_id)
            return receipt

    # ------------------------------------------------------------------ commitments kept in step with their origin
    @staticmethod
    def milestone_key(origin_uri: str, key: str) -> str:
        """The external key of a commitment another app owns: its origin address and its key, whatever path brought it."""
        return "milestone:" + sha256_of(f"{origin_uri}\n{key}".encode())[:48]

    @staticmethod
    def _local_day(value: str) -> str:
        text = str(value or "").strip()
        if len(text) > 10:
            moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
            return (moment.astimezone() if moment.tzinfo else moment).date().isoformat()
        day = parse_iso(text)
        if day is None:
            raise KafkaError("invalid", "start must be YYYY-MM-DD or an ISO date-time.")
        return day.isoformat()

    def put_milestone(self, request: handoffs.MilestonePut) -> dict:
        """A commitment of another app (Talos's minutes) as one deadline: same origin and key, same deadline, whatever
        the date or how often it is sent. A repeated request id returns the saved receipt."""
        operation = "agenda_put_milestone"
        fingerprint = handoffs.fingerprint(operation, request)
        payload = request.payload
        with self.store.db.transaction():
            source = urlsplit(request.origin.uri).netloc
            previous = self.store.deadline_by_key(source, self.milestone_key(request.origin.uri, payload.key))
            replay = self._delivery_replay(request.request_id, fingerprint)
            if replay and (previous or replay["status"] != "done"):
                return replay
            address = request.origin.uri + (f"#{request.origin.locator}" if request.origin.locator else "")
            wanted = {"done": M.DONE, "cancelled": M.DISMISSED}.get(payload.state, M.OPEN)
            waiting = bool(previous and self.store.milestone_changes(previous["id"]))
            if previous and wanted == M.OPEN and previous["state"] != M.OPEN and not waiting:
                # Closed here and confirmed by the origin, which now reopens it.
                previous = self.store.update_deadline(previous["id"], state=M.OPEN, done_ts=None)
            last = self.store.family_deliveries(uri=f"hoard://kafka/deadline/{previous['id']}", operation=operation, limit=1) if previous else []
            es = self.lang() == "es"
            quote = payload.quote.strip()
            basis = ((f"Acuerdo de una reunión: «{quote}»." if es else f"Agreed in a meeting: «{quote}».") if quote
                     else (f"Compromiso enviado por {source}." if es else f"Commitment sent by {source}."))
            outcome = self.upsert_external(source=source, external_key=self.milestone_key(request.origin.uri, payload.key),
                                           title=payload.caption, date_=self._local_day(payload.start), basis=basis,
                                           rule=source.capitalize(), source_ref=address)
            deadline = outcome["deadline"]
            title = payload.caption.strip()[:160]
            if deadline["title"] != title and last and deadline["title"] == str(last[0]["request"]["payload"]["caption"]).strip()[:160]:
                # Moving it here does not freeze its name: only a title the person wrote stays.
                deadline = self.store.update_deadline(deadline["id"], title=title)
            if deadline["state"] != wanted and not (wanted == M.OPEN and waiting):
                deadline = self.store.update_deadline(deadline["id"], state=wanted,
                                                      done_ts=self.clock() if wanted != M.OPEN else None)
            dossier_id = ""
            if payload.dossier:
                try:
                    dossier_id = self.store.dossier(handoffs.record_id(payload.dossier, "kafka", "dossier"))["id"]
                except KafkaError:
                    dossier_id = ""                                         # the dossier was deleted: the deadline does not depend on it
            if replay:                                                      # its deadline was deleted here: the receipt names one that is gone
                self.store.db.execute("DELETE FROM family_deliveries WHERE request_id = ?", (request.request_id,))
            result = handoffs.Ref(uri=f"hoard://kafka/deadline/{deadline['id']}", revision=request.origin.revision)
            receipt = handoffs.completed(request, result, details={"key": payload.key, "action": outcome["action"],
                                                                   "due": deadline["date"], "original": address})
            self.store.save_family_delivery(operation, fingerprint, request.model_dump(mode="json"), receipt, object_uri=result.uri,
                                            dossier_id=dossier_id)
            return receipt

    def _return_milestone_change(self, before: dict[str, Any], after: dict[str, Any]) -> Optional[dict[str, Any]]:
        """The user moved, closed or reopened here a deadline that came from another app's commitment: tell that app,
        which passes it on to the others that hold the same commitment."""
        sent = self.store.family_deliveries(uri=f"hoard://kafka/deadline/{after['id']}", operation="agenda_put_milestone", limit=1)
        if not sent:
            return None
        state_of = {M.DONE: "done", M.DISMISSED: "cancelled"}
        state = state_of.get(after["state"], "planned")
        if after["date"] == before["date"] and state == state_of.get(before["state"], "planned"):
            return None
        origin_request = sent[0]["request"]
        origin = origin_request["origin"]
        app = urlsplit(origin["uri"]).netloc
        change = {
            "v": 1, "request_id": "kafka-" + sha256_of(f"{after['id']}|{after['date']}|{state}|{self.clock()}".encode())[:32],
            "flow_id": origin_request.get("flow_id") or "", "origin": {"uri": f"hoard://kafka/deadline/{after['id']}", "revision": f"{after['date']}|{state}"},
            "scope": origin_request.get("scope") or {}, "project": origin_request.get("project"),
            "payload": {"key": origin_request["payload"]["key"], "start": after["date"], "state": state, "original": origin},
        }
        self.store.set_milestone_change(after["id"], change)     # kept before it leaves: a lost answer is asked again
        return self._send_milestone_change(after["id"], change)

    def _send_milestone_change(self, deadline_id: str, change: dict[str, Any]) -> dict[str, Any]:
        app = urlsplit(change["payload"]["original"]["uri"]).netloc
        answer = self._unwrap(self._fcall(app, "agenda_apply_change", change, timeout=40.0))
        if answer.get("ok") and answer.get("status") == "done":
            # The origin now holds this date: a later send of the same date is not a new one.
            self.store.update_deadline(deadline_id, ext_date=change["payload"]["start"])
            self.store.clear_milestone_change(deadline_id, change["request_id"])
            return {"app": app, "status": "done", "passed_on": (answer.get("details") or {}).get("passed_on") or {}}
        error = str(answer.get("error") or answer.get("code") or "no answer")
        if answer.get("status") == "failed" and answer.get("retryable") is False:      # the origin no longer has this commitment
            self.store.clear_milestone_change(deadline_id, change["request_id"])
            return {"app": app, "status": "refused", "error": error, "request_id": change["request_id"]}
        self.store.set_milestone_change(deadline_id, change, error)
        return {"app": app, "status": "pending", "error": error, "request_id": change["request_id"]}

    def resume_milestone_changes(self) -> dict[str, Any]:
        """Tell the origin apps the changes they did not confirm, such as the ones made while they were closed."""
        results = [self._send_milestone_change(entry["deadline_id"], entry["request"]) for entry in self.store.milestone_changes()]
        return {"sent": sum(r["status"] == "done" for r in results), "pending": sum(r["status"] == "pending" for r in results)}

    def upsert_external(self, *, source: str, external_key: str, title: str, date_: str, kind: str = M.CUSTOM, remind: Optional[list[int]] = None,
                        recurring: str = "none", notes: str = "", amount: Optional[float] = None, basis: str = "", rule: str = "",
                        url: str = "", doc_id: str = "", source_ref: str = "") -> dict[str, Any]:
        """Add or update the deadline another app keeps here under (source, external_key); never a duplicate.

        The owner app moves the occurrence (a new date reopens it); what the user changed here wins for the current occurrence:
        an edited title, reminders or notes stay, a date the user moved stays until the app sends a new one, and a deadline the
        user dismissed stays dismissed."""
        source, external_key = _check_external(source, external_key)
        day = parse_iso(date_)
        if day is None or len(str(date_).strip()) < 10:
            raise KafkaError("invalid", "date must be YYYY-MM-DD.")
        if kind not in M.DEADLINE_KINDS:
            raise KafkaError("invalid", f"Unknown kind {kind}.", f"Known: {', '.join(M.DEADLINE_KINDS)}.")
        if recurring not in M.RECURRING:
            raise KafkaError("invalid", f"recurring must be one of {', '.join(M.RECURRING)}.")
        if doc_id:
            self.store.document(doc_id)
        title = (title or "").strip()[:160]
        if not title:
            raise KafkaError("invalid", "The deadline needs a title.")
        leads = sorted({int(x) for x in remind}, reverse=True) if remind else self.lead_days(kind)
        basis = (basis or "").strip()[:1500] or texts.tr(self.lang(), "external_basis", source=source)
        rule, url = (rule or "").strip()[:120], (url or "").strip()[:500]
        iso_day = day.isoformat()
        past = ["overdue"] if day < self.today() else []
        existing = self.store.deadline_by_key(source, external_key)
        if existing is None:
            t = self.store.create_deadline(doc_id=doc_id or None, kind=kind, title=title, date=iso_day, basis=basis, confidence=100, state=M.OPEN,
                                           remind=leads, notified=past, amount=amount, recurring=recurring, key="external", auto=False, edited=False,
                                           notes=notes[:2000], source=source, external_key=external_key, ext_date=iso_day, rule=rule, url=url,
                                           source_ref=(source_ref or "").strip()[:300])
            self._emit_deadline_created(t)
            return {"deadline": t, "action": "created"}
        if existing["state"] == M.DISMISSED and existing["edited"]:
            t = self.store.update_deadline(existing["id"], basis=basis, rule=rule, url=url)
            return {"deadline": t, "action": "kept_user_dismissed"}
        fields: dict[str, Any] = {"basis": basis, "rule": rule, "url": url, "kind": kind, "amount": amount, "doc_id": doc_id or existing["doc_id"]}
        if source_ref:
            fields["source_ref"] = source_ref.strip()[:300]
        if not existing["edited"]:
            fields.update(title=title, remind=leads, recurring=recurring, notes=notes[:2000])
        action = "updated"
        if iso_day != existing["ext_date"]:
            fields.update(date=iso_day, ext_date=iso_day, state=M.OPEN, done_ts=None, notified=past)
            action = "rescheduled"
        elif existing["state"] != M.OPEN and not existing["edited"]:
            fields.update(state=M.OPEN, done_ts=None, notified=past if existing["date"] == iso_day else existing["notified"])
            action = "reopened"
        elif existing["edited"]:
            action = "kept_user_edits"
        return {"deadline": self.store.update_deadline(existing["id"], **fields), "action": action}

    def import_deadlines(self, *, path: str = "", items: Any = None, source_ref: str = "") -> dict[str, Any]:
        """Deadlines written elsewhere (a calendar file, a task or a deadline of another app). The same record twice is one deadline."""
        if path:
            file = Path(path)
            if not file.is_file() or file.stat().st_size > 2_000_000:
                raise KafkaError("invalid", "There is no calendar or JSON file of up to 2 MB at that path.")
            raw = file.read_text(encoding="utf-8-sig", errors="replace")
            if "BEGIN:VCALENDAR" in raw[:2000].upper() or "BEGIN:VEVENT" in raw.upper():
                items = parse_ics(raw)
            else:
                try:
                    items = json.loads(raw)
                except ValueError as exc:
                    raise KafkaError("invalid", "The file is neither a calendar (.ics) nor JSON.") from exc
        if isinstance(items, dict):
            nested = next((items[k] for k in ("deadlines", "tasks", "items", "events") if isinstance(items.get(k), list)), None)
            items = nested if nested is not None else [items]
        made, skipped = [], []
        items = items if isinstance(items, list) else []
        for item in items[:IMPORT_AT_ONCE]:
            if not isinstance(item, dict):
                continue
            pick = lambda *names: next((str(item[n]).strip() for n in names if item.get(n) not in (None, "")), "")  # noqa: B023, E731
            title, when = pick("title", "summary", "name", "text", "caption"), pick("date", "due", "start", "deadline", "when")
            day = parse_iso(when[:10]) or (parse_iso(f"{when[:4]}-{when[4:6]}-{when[6:8]}") if re.match(r"\d{8}", when) else None)
            if not title or day is None:
                skipped.append({"title": title, "reason": "no_date" if title else "no_title"})
                continue
            origin = pick("uri", "source_ref", "url") if pick("uri", "source_ref", "url").startswith("hoard://") else source_ref
            if origin.startswith("hoard://kafka/deadline/"):
                skipped.append({"title": title, "reason": "already_here"})
                continue
            kind = pick("kind") if pick("kind") in M.DEADLINE_KINDS else M.CUSTOM
            key = sha256_of(json.dumps([origin, pick("id", "uid"), fold(title), "" if pick("id", "uid") else day.isoformat()]).encode())[:24]
            source = origin[len("hoard://"):].split("/", 1)[0] if origin else "calendar"
            amount = item.get("amount") if isinstance(item.get("amount"), (int, float)) and item["amount"] >= 0 else None
            recurring = pick("recurring") if pick("recurring") in M.RECURRING else "none"
            r = self.upsert_external(source=source, external_key=f"in:{key}", title=title[:160], date_=day.isoformat(), kind=kind,
                                     notes=pick("notes", "description", "detail")[:2000], basis=pick("basis")[:1500], amount=amount,
                                     recurring=recurring, source_ref=origin)
            made.append({"id": r["deadline"]["id"], "title": r["deadline"]["title"], "date": r["deadline"]["date"], "action": r["action"]})
        if not made and not skipped:
            raise KafkaError("invalid", "Nothing with a title and a date to add.")
        left = max(0, len(items) - IMPORT_AT_ONCE)
        return {"deadlines": made, "skipped": skipped, **({"left_out": left, "note": f"Only the first {IMPORT_AT_ONCE} were read."} if left else {})}

    def update_external(self, *, source: str, external_key: str, values: dict[str, Any]) -> dict[str, Any]:
        """The owner app closes, reopens or reschedules its deadline. A deadline the user dismissed here stays dismissed."""
        source, external_key = _check_external(source, external_key)
        d = self.store.deadline_by_key(source, external_key)
        if d is None:
            raise KafkaError("not_found", f"No deadline from {source} with key {external_key}.", "Create it with deadline_add (source, external_key).")
        if d["state"] == M.DISMISSED and d["edited"]:
            return {"deadline": d, "action": "kept_user_dismissed"}
        fields: dict[str, Any] = {}
        action = "unchanged"
        if values.get("date"):
            day = parse_iso(values["date"])
            if day is None:
                raise KafkaError("invalid", "date must be YYYY-MM-DD.")
            if day.isoformat() != d["ext_date"] or day.isoformat() != d["date"]:
                fields.update(date=day.isoformat(), ext_date=day.isoformat(), state=M.OPEN, done_ts=None,
                              notified=["overdue"] if day < self.today() else [])
                action = "rescheduled"
        if values.get("title") and not d["edited"]:
            fields["title"] = str(values["title"]).strip()[:160]
            action = "updated" if action == "unchanged" else action
        if values.get("notes") is not None and not d["edited"]:
            fields["notes"] = str(values["notes"])[:2000]
            action = "updated" if action == "unchanged" else action
        state = values.get("state")
        if state:
            if state not in M.DEADLINE_STATES:
                raise KafkaError("invalid", f"state must be one of {', '.join(M.DEADLINE_STATES)}.")
            fields["state"] = state
            fields["done_ts"] = self.clock() if state in (M.DONE, M.DISMISSED) else None
            if state == M.OPEN and "date" not in fields:
                fields["notified"] = ["overdue"] if (parse_iso(d["date"]) or self.today()) < self.today() else []
            action = {"done": "closed", "dismissed": "closed", "open": "reopened"}[state] if "date" not in fields or state != M.OPEN else action
        if not fields:
            return {"deadline": d, "action": action}
        return {"deadline": self.store.update_deadline(d["id"], **fields), "action": action}

    def update_deadline(self, tid: str, values: dict[str, Any]) -> dict[str, Any]:
        d = self.store.deadline(tid)
        fields: dict[str, Any] = {"edited": True}
        if values.get("title"):
            fields["title"] = str(values["title"]).strip()[:160]
        if values.get("date"):
            day = parse_iso(values["date"])
            if day is None:
                raise KafkaError("invalid", "date must be YYYY-MM-DD.")
            if day.isoformat() != d["date"]:
                fields.update(date=day.isoformat(), notified=["overdue"] if day < self.today() else [])
        if values.get("remind") is not None:
            fields["remind"] = sorted({int(x) for x in values["remind"]}, reverse=True)
        if values.get("notes") is not None:
            fields["notes"] = str(values["notes"])[:2000]
        if values.get("recurring"):
            if values["recurring"] not in M.RECURRING:
                raise KafkaError("invalid", f"recurring must be one of {', '.join(M.RECURRING)}.")
            fields["recurring"] = values["recurring"]
        if values.get("snooze_days"):
            days = int(values["snooze_days"])
            if not 1 <= days <= 365:
                raise KafkaError("invalid", "snooze_days must be between 1 and 365.")
            base = max(parse_iso(d["date"]) or self.today(), self.today())
            new_day = base + timedelta(days=days)
            fields.update(date=new_day.isoformat(), notified=[], state=M.OPEN, done_ts=None)
        state = values.get("state")
        if state:
            if state not in M.DEADLINE_STATES:
                raise KafkaError("invalid", f"state must be one of {', '.join(M.DEADLINE_STATES)}.")
            if state == M.DONE and d["recurring"] != "none" and d["state"] != M.DONE and "date" not in fields:
                return self._roll(d, fields)
            fields["state"] = state
            fields["done_ts"] = self.clock() if state in (M.DONE, M.DISMISSED) else None
            if state == M.OPEN and "date" not in fields:
                fields["notified"] = ["overdue"] if (parse_iso(d["date"]) or self.today()) < self.today() else []
        updated = self.store.update_deadline(tid, **fields)
        if str(d.get("external_key") or "").startswith("milestone:"):
            synced = self._return_milestone_change(d, updated)
            if synced is not None:
                return {**updated, "origin_sync": synced}
        return updated

    def add_deadline_proof(self, request: handoffs.DeadlineProof) -> dict:
        with self.store.db.transaction():
            deadline = self.store.deadline(request.deadline)
            return self._record_deadline_proof(deadline, request)

    def add_atlas_deadline_proof(self, request: handoffs.AtlasDeadlineProof) -> dict:
        deadline = self.store.deadline(request.deadline)
        archived = self.archive_family_file(request)
        if archived["status"] != "done":
            return archived
        reference = handoffs.Ref.model_validate(archived["result"])
        doc_id = handoffs.record_id(reference, "kafka", "document")
        proof = self.add_deadline_proof(handoffs.DeadlineProof(deadline=deadline["id"], doc=doc_id, page=request.page,
                                                              occurrence=request.occurrence or deadline["date"]))
        return {"status": "done", **proof}

    def complete_deadline_with_proof(self, request: handoffs.CompleteDeadlineProof) -> dict:
        with self.store.db.transaction():
            deadline = self.store.deadline(request.deadline)
            proof = self._record_deadline_proof(deadline, request)
            completed = deadline["state"] == M.OPEN and deadline["date"] == proof["occurrence"]
            if completed:
                deadline = self.update_deadline(deadline["id"], {"state": M.DONE})
        return {"proof": proof, "completed": completed, "current": {key: deadline[key] for key in ("id", "state", "date")}}

    def _record_deadline_proof(self, deadline: dict, request: handoffs.DeadlineProof) -> dict:
        source = self._document_revision(request.doc)
        occurrence = parse_iso(request.occurrence or deadline["date"])
        if occurrence is None:
            raise KafkaError("invalid", "The occurrence must be a date in YYYY-MM-DD format.")
        if request.page:
            source.locator = f"page:{request.page}"
        day = occurrence.isoformat()
        self.store.save_deadline_proof(deadline["id"], request.doc, request.page or 0, day, source.revision)
        return {"deadline": deadline["id"], "occurrence": day, "document": source.model_dump(exclude_none=True)}

    def _roll(self, d: dict[str, Any], fields: dict[str, Any]) -> dict[str, Any]:
        """Done on a recurring deadline: it moves to its next occurrence and stays open."""
        current = parse_iso(d["date"]) or self.today()
        step = 1 if d["recurring"] == "monthly" else 12
        nxt = add_months(current, step)
        while nxt <= self.today():
            nxt = add_months(nxt, step)
        return self.store.update_deadline(d["id"], **{**fields, "date": nxt.isoformat(), "notified": [], "state": M.OPEN, "done_ts": self.clock(), "edited": True})

    # ================================================================== folders
    def watched_folders(self) -> list[str]:
        raw = self.setting("folders.watch", "")
        if not raw:
            return [str(self.inbox_dir)] if self.inbox_dir else []
        try:
            data = json.loads(raw)
        except ValueError:
            return []
        return [str(x) for x in data if isinstance(x, str)] if isinstance(data, list) else []

    def _save_folders(self, folders: list[str]) -> None:
        self.set("folders.watch", json.dumps(folders, ensure_ascii=False))

    def add_folder(self, path: str) -> dict[str, Any]:
        reason = paths.unsafe_folder(path, self.data_dir)
        if reason:
            raise KafkaError("forbidden", f"Cannot watch {path}: {reason}.", "Pick an existing folder that is not a drive root, the profile folder or a system folder.")
        resolved = str(Path(path).expanduser().resolve())
        folders = self.watched_folders()
        if resolved in folders:
            return {"added": False, "folders": folders}
        self._save_folders(folders + [resolved])
        return {"added": True, "folders": self.watched_folders()}

    def remove_folder(self, path: str) -> dict[str, Any]:
        folders = self.watched_folders()
        try:
            resolved = str(Path(path).expanduser().resolve())
        except OSError:
            resolved = path
        target = next((f for f in folders if f in (path, resolved)), None)
        if target is None:
            raise KafkaError("not_found", f"{path} is not a watched folder.", "List them with folders_list.")
        self._save_folders([f for f in folders if f != target])
        self.store.forget_folder(target)
        return {"removed": target, "folders": self.watched_folders()}

    def scan_folders(self, folder: str = "") -> dict[str, Any]:
        t0 = time.monotonic()
        folders = [folder] if folder else self.watched_folders()
        out = {"folders": len(folders), "files": 0, "new_documents": 0, "duplicates": 0, "skipped": 0, "errors": [], "documents": []}
        budget = MAX_NEW_FILES_PER_SCAN
        for root in folders:
            base = Path(root)
            if not base.is_dir():
                out["errors"].append(f"{root}: folder not found")
                continue
            if paths.unsafe_folder(root, self.data_dir):
                out["errors"].append(f"{root}: {paths.unsafe_folder(root, self.data_dir)}")
                continue
            for file in self._walk(base):
                if budget <= 0:
                    break
                try:
                    stat = file.stat()
                except OSError:
                    continue
                key = str(file)
                seen = self.store.file_seen(key)
                if seen and abs(seen["mtime"] - stat.st_mtime) < 0.001 and seen["size"] == stat.st_size:
                    continue
                if self.clock() - stat.st_mtime < 2.0:        # still being written: next scan
                    out["skipped"] += 1
                    continue
                out["files"] += 1
                budget -= 1
                if stat.st_size > readers.MAX_FILE_BYTES or stat.st_size == 0:
                    self.store.mark_file_seen(key, stat.st_mtime, stat.st_size, "")
                    out["skipped"] += 1
                    continue
                try:
                    data = file.read_bytes()
                    quiet = self.clock() - stat.st_mtime > QUIET_AGE_S
                    result = self.ingest_bytes(data, file.name, source="folder", source_ref=key, quiet=quiet)
                except KafkaError as exc:
                    out["errors"].append(f"{file.name}: {exc.message}")
                    self.store.mark_file_seen(key, stat.st_mtime, stat.st_size, "")
                    continue
                except Exception as exc:  # noqa: BLE001 — one bad file must not stop the scan
                    log.exception("folder scan: %s failed", file)
                    out["errors"].append(f"{file.name}: {type(exc).__name__}")
                    continue
                self.store.mark_file_seen(key, stat.st_mtime, stat.st_size, sha256_of(data))
                if result["created"]:
                    out["new_documents"] += len(result["documents"])
                    out["documents"].extend(d["id"] for d in result["documents"])
                else:
                    out["duplicates"] += 1
        self.set("folders.last_scan_ts", str(self.clock()))
        self.store.add_run("folders", "", not out["errors"] or out["new_documents"] > 0, int((time.monotonic() - t0) * 1000),
                           f"{out['files']} files, {out['new_documents']} new, {out['duplicates']} known, {len(out['errors'])} errors")
        return out

    def _walk(self, base: Path, depth: int = 3):
        try:
            entries = sorted(base.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            return
        for entry in entries:
            name = entry.name.lower()
            if name.startswith(".") or any(name.startswith(s) or name.endswith(s) for s in SKIP_NAMES):
                continue
            if entry.is_symlink():
                continue
            if entry.is_dir():
                if depth > 0:
                    yield from self._walk(entry, depth - 1)
            elif entry.is_file():
                yield entry

    # ================================================================== mail
    def scan_mail(self, *, since_days: Optional[int] = None, query: str = "", limit: int = 0) -> dict[str, Any]:
        if self.mail is None:
            return {"ok": False, "error": "no mail source"}
        first = self.setting("mail.first_scan_done", "0") != "1"
        days = since_days or int(self.setting("mail.first_days", "180") if first else self.setting("mail.window_days", "14"))
        limit = limit or (800 if first else 150)
        t0 = time.monotonic()
        attachments_dir = str(self.mail_cache_dir) if self.mail_cache_dir else ""
        if attachments_dir:
            Path(attachments_dir).mkdir(parents=True, exist_ok=True)
        answer = self.mail.scan(since_days=days, limit=limit, skip=self.store.known_message_ids(), query=query, attachments_dir=attachments_dir)
        if not answer.get("ok"):
            error = str(answer.get("error") or "mail failed")
            self.store.add_run("mail", "", False, int((time.monotonic() - t0) * 1000), error)
            self.set("mail.last_error", error[:300])
            return {"ok": False, "error": error, "accounts": answer.get("accounts") or []}
        messages = answer.get("messages") or []
        summary = self.ingest_messages(messages, bootstrap=first)
        if first and not since_days and not query:
            self.set("mail.first_scan_done", "1")
        commit = getattr(self.mail, "commit", None)
        if commit is not None:                        # what the hub's gateway handed over is now filed: resume after it
            commit()
        self.set("mail.last_scan_ts", str(self.clock()))
        self.set("mail.last_error", "")
        self.store.add_run("mail", "", True, int((time.monotonic() - t0) * 1000),
                           f"{len(messages)} mails, {summary['docs']} with documents, {summary['maybe']} to review, {summary['documents_created']} new documents")
        return {"ok": True, "accounts": answer.get("accounts") or [], "messages": len(messages), "error": answer.get("error") or "", **summary}

    def ingest_messages(self, messages: list[dict[str, Any]], *, bootstrap: bool = False) -> dict[str, Any]:
        out = {"docs": 0, "maybe": 0, "noise": 0, "documents_created": 0, "documents": []}
        known = set(self.store.known_message_ids())
        read: list[dict[str, Any]] = []
        for message in sorted(messages, key=lambda m: m.get("ts") or 0):
            mid = str(message.get("message_id") or "")
            if not mid or mid in known:
                continue
            known.add(mid)
            result = classify_mail(message)
            quiet = bootstrap or (bool(message.get("ts")) and self.clock() - float(message["ts"]) > QUIET_AGE_S)
            doc_ids: list[str] = []
            kind, state = result.kind, "new"
            if result.kind == "doc":
                doc_ids = self._file_mail(message, result, quiet=quiet)
                if doc_ids:
                    state = "filed"
                    out["docs"] += 1
                else:
                    kind = "maybe"
                    out["maybe"] += 1
            elif result.kind == "maybe":
                doc_ids = self._already_filed(message)      # a reminder with the same invoice: there is nothing to decide
                if doc_ids:
                    kind, state = "doc", "filed"
                    out["docs"] += 1
                else:
                    out["maybe"] += 1
            else:
                state = "ignored"
                out["noise"] += 1
            if doc_ids and message.get("hub_id"):
                self._claim_mail(message["hub_id"], doc_ids[0])
            created = [d for d in doc_ids if d not in out["documents"] and self.store.document(d).get("source_ref") == mid]
            out["documents"].extend(created)
            out["documents_created"] += len(created)
            self.store.save_mail(message, kind=kind, score=result.score, state=state, doc_ids=doc_ids, reasons=result.reasons)
            if state != "new":
                read.append(message)     # a mail left for review keeps them until it is accepted or ignored
        for message in read:             # once all are read: files are named by their content, and a reminder shares its invoice's
            self._drop_cached_attachments(message)
        return out

    def _already_filed(self, message: dict[str, Any]) -> list[str]:
        """The papers this mail attaches, when every one of them is already filed; [] when it brings anything new."""
        found: list[str] = []
        for att in message.get("attachments") or []:
            data = self._read_attachment(att)
            doc = self.store.document_by_sha(sha256_of(data)) if data else None
            if doc is None:
                return []
            found.append(doc["id"])
        return list(dict.fromkeys(found))

    def _claim_mail(self, hub_id: Any, doc_id: str) -> None:
        """Tell the hub this mail became a document, so it leaves the person's «sin dueño» tray."""
        if self.mail_claim is None:
            return
        try:
            self.mail_claim([int(hub_id)], "document", self.doc_ref(doc_id))
        except Exception:  # noqa: BLE001 — a claim is a hint
            log.info("mail claim for %s failed", doc_id)

    def _file_mail(self, message: dict[str, Any], result: MailClass, *, quiet: bool, force: bool = False) -> list[str]:
        ids: list[str] = []
        mid = str(message.get("message_id") or "")
        meta = {"subject": message.get("subject"), "from_name": message.get("from_name"), "from_address": message.get("from_address"), "ts": message.get("ts")}
        attachments = result.attachments if not force else [a for a in (message.get("attachments") or []) if a.get("path") or a.get("sha")]
        for att in attachments:
            data = self._read_attachment(att)
            if not data:
                continue
            try:
                got = self.ingest_bytes(data, str(att.get("name") or "attachment"), source="mail", source_ref=mid, mail=meta,
                                        received_ts=message.get("ts"), quiet=quiet)
            except KafkaError as exc:
                log.info("mail attachment skipped: %s", exc.message)
                continue
            ids.extend(d["id"] for d in got["documents"])
        if not ids and (not attachments or force):
            text = str(message.get("text") or "")
            probe = self._probe_text(text, meta) if text.strip() else None
            if probe is not None and (force or (probe.kind != M.OTHER and probe.kind_score >= 10)):
                try:
                    got = self.ingest_text(str(message.get("subject") or ""), text, source="mail", source_ref=mid, mail=meta,
                                           received_ts=message.get("ts"), quiet=quiet)
                    ids.extend(d["id"] for d in got["documents"])
                except KafkaError as exc:
                    log.info("mail body skipped: %s", exc.message)
        ids = list(dict.fromkeys(ids))
        self._fold_copies(ids)
        return ids

    _COPY_RANK = re.compile(r"(?i)factura|invoice")

    def _fold_copies(self, ids: list[str]) -> None:
        """One payment, two PDFs (shops on card processors send «Invoice-123.pdf» and «Receipt-123.pdf»): the invoice
        stays as the document, the receipt is archived beside it with a link, so the payment and its deadlines count once."""
        docs = [d for d in (self.store.document(i) for i in ids) if d is not None]
        groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
        for d in docs:
            if d.get("amount") is None or not d.get("issue_date"):
                continue
            groups.setdefault((round(float(d["amount"]), 2), d["issue_date"], d.get("issuer_key") or ""), []).append(d)
        for same in groups.values():
            if len(same) < 2:
                continue
            same.sort(key=lambda d: (0 if self._COPY_RANK.search(str(d.get("file_name") or "")) else 1, str(d.get("created_ts") or "")))
            # one cluster per payment: documents whose invoice numbers or payment dates differ are different payments
            clusters: list[list[tuple[dict[str, Any], tuple[str, frozenset]]]] = []
            for d in same:
                mark = self._payment_mark(d)
                home = next((c for c in clusters if all(not self._marks_conflict(mark, m) for _, m in c)), None)
                if home is None:
                    clusters.append([(d, mark)])
                else:
                    home.append((d, mark))
            for cluster in clusters:
                self._fold_into(cluster[0][0], [d for d, _ in cluster[1:]])

    def _fold_into(self, keep: dict[str, Any], copies: list[dict[str, Any]]) -> None:
        """Archive ``copies`` beside ``keep``: one payment, its deadlines counted once."""
        for copy in copies:
            facts = dict(copy.get("facts") or {})
            facts["copy_of"] = keep["id"]
            note = texts.tr(self.lang(), "copy_note", name=str(keep.get("file_name") or keep.get("title") or keep["id"]))
            facts["notes"] = [*(facts.get("notes") or []), note]
            self.store.update_document(copy["id"], state=M.ARCHIVED, facts=facts)
            for t in self.store.doc_deadlines(copy["id"]):
                if t["state"] == M.OPEN and not t["edited"]:
                    self.store.update_deadline(t["id"], state=M.DISMISSED, done_ts=self.clock())
            self._paid_by(keep["id"], copy)
            kfacts = dict((self.store.document(keep["id"]) or {}).get("facts") or {})
            kfacts["copies"] = sorted({*(kfacts.get("copies") or []), copy["id"]})
            self.store.update_document(keep["id"], facts=kfacts)

    def _paid_by(self, did: str, receipt: dict[str, Any]) -> int:
        """The receipt that came with an invoice says it is paid: its payment is done, and the note says by which paper."""
        text = fold("\n".join(p["text"] for p in self.store.pages(receipt["id"])))
        if not amounts_mod.is_paid(text):
            return 0
        name, n = str(receipt.get("file_name") or receipt.get("title") or ""), 0
        for t in self.store.doc_deadlines(did):
            if t["state"] == M.OPEN and t["key"] == "payment" and t["auto"] and not t["edited"]:
                note = f"Pagado: lo dice «{name}»." if self.lang() == "es" else f"Paid: “{name}” says so."
                self.store.update_deadline(t["id"], state=M.DONE, done_ts=self.clock(), notes=note)
                n += 1
        return n

    def _propose_paid(self) -> int:
        """Ledger has the payment of an invoice whose day has come: closing it is proposed on the deadline, once."""
        if self.proposals is None:
            return 0
        n = 0
        for t in self.store.deadlines(states=[M.OPEN], date_to=self.today().isoformat(), limit=2000):
            doc = self.store.find_document(t["doc_id"]) if t["kind"] == M.PAYMENT and t.get("doc_id") else None
            facts = dict((doc or {}).get("facts") or {})
            tx = facts.get("ledger_tx")
            if not tx or t["id"] in (facts.get("paid_asked") or []):
                continue
            es, day = self.lang() == "es", parse_iso(tx.get("date"))
            when = f" el {human_day(day, True)}" if es and day else f" on {human_day(day, False)}" if day else ""
            try:
                pid = self.proposals.open(self.doc_ref(doc["id"]), "Ledger tiene el pago" if es else "Ledger has the payment", agent="Ledger", bind=False)["id"]
                self.proposals.add(pid, [{"path": f"deadlines/{t['id']}/state", "after": M.DONE, "reason": f"Ledger lo tiene pagado{when}." if es else f"Ledger has it paid{when}."}])
                self.proposals.ready(pid)
            except Exception:  # noqa: BLE001 — a suggestion that cannot be left is no reason to stop the tidy-up
                log.exception("could not propose closing %s", t["id"])
                continue
            self.store.update_document(doc["id"], facts={**facts, "paid_asked": [*(facts.get("paid_asked") or []), t["id"]]})
            n += 1
        return n

    def _payment_mark(self, doc: dict[str, Any]) -> tuple[str, frozenset]:
        """What tells one payment from another among documents of the same amount, day and issuer: the invoice number and
        the payment due dates (either may be empty when the text does not carry it)."""
        dues = frozenset(t["date"] for t in self.store.doc_deadlines(doc["id"]) if t["kind"] == M.PAYMENT)
        return str(doc.get("ref") or "").strip().casefold(), dues

    @staticmethod
    def _marks_conflict(a: tuple[str, frozenset], b: tuple[str, frozenset]) -> bool:
        return bool(a[0] and b[0] and a[0] != b[0]) or bool(a[1] and b[1] and a[1] != b[1])

    def _read_attachment(self, att: dict[str, Any]) -> bytes:
        path = att.get("path")
        if not path:
            return b""
        try:
            p = Path(str(path)).resolve()
            if self.mail_cache_dir is not None and self.mail_cache_dir.resolve() not in p.parents:
                return b""                         # only what the mail helper wrote into the cache folder
            if p.stat().st_size > 15 * 1024 * 1024:
                return b""
            return p.read_bytes()
        except OSError:
            return b""

    def _review_attachments(self) -> dict[str, float]:
        """Cached attachment files referenced by mails still waiting in review, with when the newest of those mails arrived
        (the helper names files by content, so two mails can share one)."""
        out: dict[str, float] = {}
        for path, created in self.store.review_attachment_refs():
            try:
                key = str(Path(path).resolve())
            except OSError:
                continue
            out[key] = max(created, out.get(key, 0.0))
        return out

    def _drop_cached_attachments(self, message: dict[str, Any]) -> None:
        """Remove the cached files of ``message`` that no mail still in review refers to."""
        in_review = None
        for att in message.get("attachments") or []:
            try:
                p = Path(str(att.get("path") or ""))
                if self.mail_cache_dir is not None and p.is_file() and self.mail_cache_dir.resolve() in p.resolve().parents:
                    in_review = self._review_attachments() if in_review is None else in_review
                    if str(p.resolve()) not in in_review:
                        p.unlink()
            except OSError:
                continue

    def _protected_review_files(self, now: float) -> set[str]:
        """Cached files housekeeping must leave: those of mails in review that arrived less than ``REVIEW_CACHE_DAYS`` ago,
        newest first, up to ``REVIEW_CACHE_MAX_BYTES`` in all."""
        refs = [(created, path) for path, created in self._review_attachments().items() if now - created < REVIEW_CACHE_DAYS * DAY]
        kept: set[str] = set()
        total = 0
        for _, path in sorted(refs, reverse=True):
            try:
                size = Path(path).stat().st_size
            except OSError:
                continue
            if total + size > REVIEW_CACHE_MAX_BYTES:
                break
            total += size
            kept.add(path)
        return kept

    def accept_mail(self, message_id: str) -> dict[str, Any]:
        mail = self.store.mail(message_id)
        if mail is None:
            raise KafkaError("not_found", "No such mail.", "List mails with mail_list.")
        message = {"message_id": message_id, "subject": mail["subject"], "from_name": mail["from_name"], "from_address": mail["from_address"],
                   "ts": mail["ts"], "text": mail.get("body") or mail.get("snippet") or "", "attachments": mail.get("attachments") or []}
        ids = self._file_mail(message, MailClass("doc", mail["score"], mail.get("reasons") or []), quiet=False, force=True)
        if not ids:
            raise KafkaError("invalid", texts.tr(self.lang(), "mail_nothing_to_file"),
                             texts.tr(self.lang(), "mail_attachments_gone", days=REVIEW_CACHE_DAYS))
        self.store.set_mail_state(message_id, "filed", ids)
        self._drop_cached_attachments(message)
        if mail.get("hub_id"):
            self._claim_mail(mail["hub_id"], ids[0])
        return {"message_id": message_id, "documents": ids}

    def ignore_mail(self, message_id: str) -> dict[str, Any]:
        mail = self.store.mail(message_id)
        if mail is None:
            raise KafkaError("not_found", "No such mail.")
        self.store.set_mail_state(message_id, "ignored")
        # its cached files stay until housekeeping finds nothing in review using them, so undoing this can still file it
        return {"ignored": message_id}

    # ================================================================== Phileas (delivered parcels -> warranties)
    def sync_phileas(self) -> dict[str, Any]:
        if self.setting("links.phileas", "1") != "1":
            return {"ok": False, "skipped": True, "reason": "links.phileas is off"}
        if self.family_call is None:
            return {"ok": False, "skipped": True, "reason": "no hub connection"}
        t0 = time.monotonic()
        answer = self.family_call("phileas", "shipments_list", {"filter": "delivered", "limit": 200})
        if not isinstance(answer, dict) or not answer.get("ok"):
            error = str((answer or {}).get("error") or "Phileas did not answer")[:200]
            self.store.add_run("phileas", "", False, int((time.monotonic() - t0) * 1000), error)
            self.set("links.phileas.last_error", error)
            return {"ok": False, "error": error}
        result = answer.get("result") or {}
        shipments = result.get("shipments") if isinstance(result, dict) else None
        created = linked = skipped = 0
        for s in shipments or []:
            sid = str(s.get("id") or "")
            label = str(s.get("label") or s.get("item") or "").strip()
            delivered = ts_date(s.get("delivered_ts"))
            known = self.store.document_by_source("phileas", sid) if sid else None
            if known is not None:
                self._refresh_phileas_doc(known, quiet=True)  # applies newer rules (second-hand, unnamed parcels) to old ones
                skipped += 1
                continue
            if not sid or not label or delivered is None or not self._names_a_product(s):
                skipped += 1
                continue
            twin = self._find_purchase(s, delivered)
            if twin is not None:
                facts = dict(twin.get("facts") or {})
                links = [x for x in facts.get("links", []) if x.get("phileas") != sid]
                links.append({"phileas": sid, "label": label, "delivered": delivered.isoformat()})
                facts["links"] = links
                self.store.update_document(twin["id"], facts=facts)
                self._apply_links(self.store.document(twin["id"]))
                linked += 1
                continue
            doc = self.store.create_document(
                title=label[:160], kind=M.WARRANTY, issuer=str(s.get("merchant") or "")[:80], issuer_key=issuer_key(str(s.get("merchant") or "")),
                ref=str(s.get("order_ref") or "")[:60], amount=s.get("price") if isinstance(s.get("price"), (int, float)) else None,
                currency=str(s.get("currency") or "EUR") if s.get("price") else "", issue_date=delivered.isoformat(), item=label[:120],
                source="phileas", source_ref=sid, state=M.OK, confidence=90,
                facts={"edited": [], "notes": [], "delivered": delivered.isoformat(), "from": "phileas"})
            self._refresh_phileas_doc(doc, quiet=self._is_history_day(delivered))
            created += 1
        self.set("links.phileas.last_sync_ts", str(self.clock()))
        self.set("links.phileas.last_error", "")
        self.store.add_run("phileas", "", True, int((time.monotonic() - t0) * 1000), f"{created} new warranties, {linked} linked, {skipped} skipped")
        return {"ok": True, "created": created, "linked": linked, "skipped": skipped}

    def _is_history_day(self, day: date) -> bool:
        return (self.today() - day).days > 2

    def _find_purchase(self, shipment: dict[str, Any], delivered: date) -> Optional[dict[str, Any]]:
        key = issuer_key(str(shipment.get("merchant") or ""))
        if not key:
            return None
        order = str(shipment.get("order_ref") or "").strip()
        price = shipment.get("price") if isinstance(shipment.get("price"), (int, float)) else None
        for d in self.store.documents(limit=500):
            if d["source"] == "phileas" or d["issuer_key"] != key or d["kind"] not in (M.INVOICE, M.RECEIPT, M.WARRANTY):
                continue
            if order and d.get("ref") and order == d["ref"]:
                return d
            when = parse_iso(d.get("issue_date"))
            if when and abs((when - delivered).days) <= 10 and price is not None and d.get("amount") is not None and abs(d["amount"] - price) < 0.01:
                return d
        return None

    # Marketplaces between private people: the consumer guarantee (RDL 7/2021) binds a business seller, not a neighbour.
    SECOND_HAND_C2C = ("wallapop", "vinted", "milanuncios", "todocoleccion", "segundamano", "leboncoin", "kleinanzeigen")
    _UNNAMED_PARCEL = re.compile(r"^\S+(?:\s+\S+)?\s+·\s+(?:pedido|order|env[ií]o|paquete)\b", re.I)

    def _second_hand(self, merchant: str) -> bool:
        key = issuer_key(merchant or "")
        return any(name in key.replace(" ", "") for name in self.SECOND_HAND_C2C)

    def _names_a_product(self, shipment: dict[str, Any]) -> bool:
        """A parcel Phileas only knows as «InPost · pedido 123» says nothing about what was bought: no warranty to keep."""
        if str(shipment.get("item") or "").strip():
            return True
        return not self._UNNAMED_PARCEL.match(str(shipment.get("label") or "").strip())

    def _refresh_phileas_doc(self, doc: dict[str, Any], quiet: bool = False) -> dict[str, Any]:
        facts = dict(doc.get("facts") or {})
        if doc.get("source") == "phileas" and not self._names_a_product({"item": "", "label": doc.get("title") or ""}):
            self._drop_auto_warranty(doc)
            if doc.get("state") != M.ARCHIVED:
                self.store.update_document(doc["id"], state=M.ARCHIVED)
            return self.store.document(doc["id"])
        if self._second_hand(doc.get("issuer") or "") and not facts.get("warranty_months"):
            note = texts.tr(self.lang(), "c2c_note")
            if note not in (facts.get("notes") or []):
                facts["notes"] = [*(facts.get("notes") or []), note]
                self.store.update_document(doc["id"], facts=facts)
            self._drop_auto_warranty(doc)
            return self.store.document(doc["id"])
        delivered = parse_iso(facts.get("delivered") or doc.get("issue_date"))
        if delivered is not None:
            self._set_delivery_warranty(doc, delivered, quiet=quiet, shipment_id=str(doc.get("source_ref") or "") if doc.get("source") == "phileas" else "")
        return self.store.document(doc["id"])

    def _delivery_worth(self, doc: dict[str, Any]) -> bool:
        """Whether what a parcel brought is a thing whose guarantee somebody would claim: not a book, a cable or a name of the carrier."""
        facts = doc.get("facts") or {}
        if facts.get("warranty_months"):
            return True
        label = next((x.get("label") for x in facts.get("links") or [] if x.get("label")), "") if doc.get("source") != "phileas" else ""
        name = str(doc.get("item") or label or doc.get("title") or "")
        return bought.worth_a_guarantee(bought.thing_lasts(name), doc.get("amount"), not bought.names_nothing(name, doc.get("issuer") or ""), self.warranty_least())

    def _drop_auto_warranty(self, doc: dict[str, Any]) -> None:
        for d in self.store.doc_deadlines(doc["id"]):
            if d["key"] == "warranty" and not d["edited"] and d["state"] == M.OPEN:
                self.store.update_deadline(d["id"], state=M.DISMISSED, done_ts=self.clock())

    def _apply_links(self, doc: dict[str, Any]) -> None:
        links = (doc.get("facts") or {}).get("links") or []
        for link in links:
            delivered = parse_iso(link.get("delivered"))
            if delivered is not None:
                self._set_delivery_warranty(doc, delivered, quiet=self._is_history_day(delivered), shipment_id=str(link.get("phileas") or ""))

    def _set_delivery_warranty(self, doc: dict[str, Any], delivered: date, *, quiet: bool, shipment_id: str = "") -> None:
        lang = self.lang()
        months = (doc.get("facts") or {}).get("warranty_months") or self.warranty_years() * 12
        if not self._delivery_worth(doc) and not any(d["key"] == "warranty" for d in self.store.doc_deadlines(doc["id"])):
            return
        end = warranty_end(delivered, months=int(months))
        what = doc.get("item") or doc.get("title") or doc.get("issuer") or ""
        title = texts.tr(lang, "warranty_title", what=what)
        basis = texts.tr(lang, "phileas_basis", years=texts.years_text(lang, int(months)), date=human_day(delivered, lang != "en"))
        existing = next((d for d in self.store.doc_deadlines(doc["id"]) if d["key"] == "warranty"), None)
        evidence = f"Phileas: {doc.get('title') or what}"
        if existing is not None:
            if existing["edited"]:
                return
            changed = existing["date"] != end.isoformat()
            self.store.update_deadline(existing["id"], title=title, basis=basis, evidence=evidence, auto=True,
                                       **({"date": end.isoformat(), "notified": []} if changed else {}))
            return
        past = end < self.today()
        state = M.DONE if (past and quiet) else M.OPEN
        leads = self.lead_days(M.WARRANTY_END)
        created = self.store.create_deadline(doc_id=doc["id"], kind=M.WARRANTY_END, title=title, date=end.isoformat(), basis=basis, evidence=evidence,
                                             confidence=90, state=state, remind=leads, notified=[] if state == M.OPEN else [*leads, "overdue"],
                                             key="warranty", auto=True, done_ts=self.clock() if state == M.DONE else None)
        if not quiet:
            self._emit_deadline_created(created)
            self._emit_event("kafka.warranty.created", {"doc_id": doc["id"], "shipment_id": shipment_id, "merchant": doc.get("issuer") or "",
                                                         "until": end.isoformat()})

    # ================================================================== reminders
    def _in_night(self) -> bool:
        """Is it inside the quiet window (``notify.night_from`` to ``notify.night_to``, in whole hours)? The urgent exception is the caller's."""
        try:
            start, end = int(float(self.setting("notify.night_from", "23"))), int(float(self.setting("notify.night_to", "7")))
        except ValueError:
            start, end = 23, 7
        return in_quiet_hours(datetime.fromtimestamp(self.clock()), start * 60, end * 60, priority="normal", allow_high=False)

    def run_reminders(self) -> dict[str, Any]:
        """Notify the deadlines whose lead day has come (once each) and the ones that just became overdue."""
        today = self.today()
        sent = overdue = deferred = failed = 0
        night = self._in_night()
        night_high = self.setting("notify.night_high", "0") == "1"
        horizon = (today + timedelta(days=400)).isoformat()
        # upcoming ones from today, then the overdue ones newest first: a backlog of long-overdue deadlines (already announced)
        # must never take the places of today's
        upcoming = self.store.deadlines(states=[M.OPEN], date_from=today.isoformat(), date_to=horizon, limit=2000)
        past = self.store.deadlines(states=[M.OPEN], date_to=(today - timedelta(days=1)).isoformat(), limit=2000, newest_first=True,
                                    not_notified="overdue")
        for d in [*past, *upcoming]:
            day = parse_iso(d["date"])
            if day is None:
                continue
            days_left = (day - today).days
            notified = list(d["notified"])
            doc = self.store.find_document(d["doc_id"]) if d["doc_id"] else None
            if days_left < 0:
                if "overdue" in notified:
                    continue
                if night and not night_high:
                    deferred += 1
                    continue
                if -days_left <= OVERDUE_NOTIFY_MAX_DAYS:
                    if not self._notify_deadline(d, doc, days_left, overdue=True):
                        failed += 1
                        continue
                    overdue += 1
                self.store.update_deadline(d["id"], notified=[*notified, "overdue"])
                continue
            due = sorted(l for l in d["remind"] if l not in notified and days_left <= l)
            if not due:
                continue
            severity = M.severity_for(d["kind"], days_left)
            if night and not (night_high and severity == "high"):
                deferred += 1
                continue
            if not self._notify_deadline(d, doc, days_left):
                failed += 1
                continue
            sent += 1
            self.store.update_deadline(d["id"], notified=sorted({*[x for x in notified], *due}, key=lambda v: (isinstance(v, str), v)))
        return {"sent": sent, "overdue": overdue, "deferred": deferred, "failed": failed, "night": night}

    def _notify_deadline(self, d: dict[str, Any], doc: Optional[dict[str, Any]], days_left: int, overdue: bool = False) -> bool:
        """Send the reminder; False when no channel took it (the lead day stays pending and the next run tries again)."""
        es = self.lang() == "es"
        day = parse_iso(d["date"]) or self.today()
        pretty = human_day(day, es)
        if overdue:
            n = -days_left
            title = (f"Vencido hace {n} {'día' if n == 1 else 'días'}: {d['title']}" if es else f"Overdue by {n} day{'s' if n != 1 else ''}: {d['title']}")
            type_, severity, bus = M.N_OVERDUE, "high", "kafka.deadline.overdue"
            dedupe = f"overdue:{d['id']}:{d['date']}"
        else:
            when = (("hoy" if days_left == 0 else "mañana" if days_left == 1 else f"en {days_left} días") if es
                    else ("today" if days_left == 0 else "tomorrow" if days_left == 1 else f"in {days_left} days"))
            title = f"{when.capitalize()}: {d['title']}"
            type_, severity, bus = M.N_SOON, M.severity_for(d["kind"], days_left), "kafka.deadline.soon"
            dedupe = f"soon:{d['id']}:{d['date']}:{days_left}"
        parts = [f"{pretty}", clamp_text(d.get("basis") or "", 220)]
        if d.get("amount") is not None:
            parts.insert(1, format_money(d["amount"], (doc or {}).get("currency") or "EUR", "es" if es else "en"))
        if doc:
            parts.append(f"«{doc['title']}»")
        data = {"deadline_id": d["id"], "title": d["title"], "due": d["date"], "date": d["date"], "days_left": days_left, "kind": d["kind"],
                "severity": severity, "doc_id": doc["id"] if doc else None, "source": d.get("source") or None,
                "external_key": d.get("external_key") or None}
        event = {"id": dedupe, "type": type_, "severity": severity, "title": title[:200], "summary": ", ".join(p for p in parts if p),
                 "url": self.link_to(doc["id"]) if doc else (d.get("url") or ""), "bus": bus, "data": data}
        delivered = self._send(event, list(DEADLINE_CHANNELS), doc_id=doc["id"] if doc else None, deadline_id=d["id"], dedupe=dedupe) \
            or self.store.notified(dedupe)
        # the bus event of the state (soon, overdue): once per deadline, date and state, whatever the lead day that triggered it
        marker = f"evt.{'overdue' if overdue else 'soon'}.{d['id']}.{d['date']}"      # a new date is a new state
        if self.setting(marker) == "":
            self.set(marker, "1")
            if self.setting("notify.hub.enabled", "1") != "0":
                self._emit_event(bus, {k: data[k] for k in ("deadline_id", "title", "due", "days_left", "kind", "doc_id")})
        return delivered

    def _send(self, event: dict[str, Any], channels: list[str], *, doc_id: Optional[str], deadline_id: Optional[str], dedupe: str) -> bool:
        """Send once per ``dedupe``. True when it was delivered, or when the channels that were tried all failed for the last
        allowed time. A send where every tried channel failed is logged under ``retry:<dedupe>`` and tried again later, waiting
        longer each time; channels skipped by the settings (disabled, below their minimum severity) are not failures."""
        if self.store.notified(dedupe):
            return False
        retry_key = "retry:" + dedupe
        tries, last_ts = self.store.notification_attempts(retry_key)
        if tries and self.clock() - last_ts < RETRY_FIRST_S * 2 ** (tries - 1):
            return False                       # waiting before the next try
        try:
            results = self.notifier.send(event, channels)
        except Exception as exc:  # noqa: BLE001
            results = [{"channel": "all", "ok": False, "error": type(exc).__name__}]
        tried = [r for r in results if not r.get("skipped")]
        failed = bool(tried) and not any(r.get("ok") for r in tried)
        last_try = failed and tries + 1 >= SEND_TRIES
        self.store.add_notification(doc_id=doc_id, deadline_id=deadline_id, type_=event["type"], severity=event["severity"], title=event["title"],
                                    body=event.get("summary") or "", results=results, dedupe=retry_key if failed and not last_try else dedupe)
        return not failed or last_try

    # ================================================================== housekeeping
    def housekeeping(self) -> dict[str, Any]:
        now, today = self.clock(), self.today()
        archived = rolled = relinked = purged = 0
        for d in self.store.deadlines(states=[M.DONE, M.DISMISSED], limit=5000):
            stamp = d.get("done_ts") or d.get("updated_ts") or now
            if now - float(stamp) > ARCHIVE_DONE_DAYS * DAY:
                self.store.update_deadline(d["id"], archived=True)
                archived += 1
        for d in self.store.deadlines(states=[M.OPEN], limit=5000):
            if d["recurring"] == "none":
                continue
            day = parse_iso(d["date"])
            if day is None or (today - day).days < ROLL_AFTER_DAYS:
                continue
            step = 1 if d["recurring"] == "monthly" else 12
            nxt = add_months(day, step)
            while nxt <= today:
                nxt = add_months(nxt, step)
            self.store.update_deadline(d["id"], date=nxt.isoformat(), notified=[], edited=True)
            rolled += 1
        by_mail: dict[str, list[str]] = {}
        for doc in self.store.documents(limit=2000, exclude_archived=True):
            if doc.get("source") == "mail" and doc.get("source_ref"):
                by_mail.setdefault(doc["source_ref"], []).append(doc["id"])
        for ids in by_mail.values():
            if len(ids) > 1:
                self._fold_copies(ids)
        for doc in self.store.documents(limit=2000, exclude_archived=True):
            if doc.get("series_id") is None and doc.get("issuer_key") and doc["kind"] in SERIES_KINDS:
                ex = Extraction(kind=doc["kind"], series_ref="")
                self._join_series(doc, ex, quiet=True)
                relinked += 1
        self.store.drop_empty_series()
        reread = self._read_again()
        cutoffs = [(self.page_cache_dir, 30 * DAY), (self.mail_cache_dir, DAY)]
        protected = self._protected_review_files(now)
        for folder, age in cutoffs:
            if folder and folder.is_dir():
                for file in folder.iterdir():
                    try:
                        if folder == self.mail_cache_dir and str(file.resolve()) in protected:
                            continue
                        if file.is_file() and now - file.stat().st_mtime > age:
                            file.unlink()
                            purged += 1
                    except OSError:
                        continue
        jobs_purged = workshop_jobs.purge(self.data_dir / "workshop", now) if self.data_dir else 0
        return {"archived_deadlines": archived, "rolled_recurring": rolled, "series_relinked": relinked, "cache_files_purged": purged,
                "workshop_jobs_purged": jobs_purged, **reread, "ledger_lookups": self.retry_ledger_links(), "proposed_paid": self._propose_paid()}

    def _dismiss(self, t: dict[str, Any], es: str, en: str) -> None:
        self.store.update_deadline(t["id"], state=M.DISMISSED, done_ts=self.clock(), notes=es if self.lang() == "es" else en)

    def _read_again(self) -> dict[str, int]:
        """Once for each better reader, the papers filed before it. A wrong amount is corrected, a deadline the paper does not hold is dismissed
        with its reason (it can be brought back) and the days still to come that were missed are added. What somebody wrote or moved stays."""
        out = {"days_found": 0, "dismissed": 0, "amounts": 0, "paid": 0}
        if int(self.setting("reader.version", "1") or 1) >= READER_VERSION:
            return out
        returned = []
        for row in self.store.documents(limit=5000, exclude_archived=True):
            doc = self.store.document(row["id"])
            facts = doc.get("facts") or {}
            if str(doc.get("source_ref") or "").startswith(MINUTES_URI):
                continue
            rows = self.store.doc_deadlines(doc["id"])
            ours = [t for t in rows if t["state"] == M.OPEN and t["auto"] and not t["edited"]]
            delivery = doc["source"] == "phileas" or any(x.get("phileas") for x in facts.get("links") or [])
            if delivery:
                for t in [t for t in ours if t["key"] == "warranty" and not self._delivery_worth(doc)]:
                    self._dismiss(t, *NO_GUARANTEE)
                    out["dismissed"] += 1
            pages = [p["text"] for p in self.store.pages(doc["id"])]
            if doc["source"] == "phileas" or (facts.get("llm") or {}).get("used") or not any(p.strip() for p in pages):
                continue
            ctx, came = self.ctx(doc), ts_date(doc.get("received_ts")) or parse_iso(doc.get("issue_date")) or self.today()
            meta = self._meta(doc)
            now, then = extract(pages, meta, ctx), extract(pages, meta, replace(ctx, today=min(came, self.today())))
            self._correct(doc, now, set(facts.get("edited") or []), out)
            if now.refund:
                returned.append(self.store.document(doc["id"]))
            for t in ours:
                if delivery and t["key"] == "warranty":
                    continue
                draft = next((d for ex in (now, then) for d in ex.deadlines if d.key == t["key"] and (d.date.isoformat() == t["date"] or d.key == "warranty")), None)
                if draft is None:
                    self._dismiss(t, *(REFUNDED if now.refund else SETTLED if now.settled and t["key"] == "payment" else NO_GUARANTEE if t["key"] == "warranty" else NOT_THERE))
                    out["dismissed"] += 1
                else:
                    self._refresh_deadline(t, draft, date_changed=draft.date.isoformat() != t["date"])
            days = {d["date"] for d in rows}
            for draft in now.deadlines:
                if not draft.key.startswith(NEW_DAYS) or draft.date.isoformat() in days or draft.date < self.today():
                    continue
                self.store.create_deadline(doc_id=doc["id"], kind=draft.kind, title=draft.title, date=draft.date.isoformat(), basis=draft.basis, evidence=draft.evidence, page=draft.page,
                                           confidence=draft.confidence, state=M.OPEN, remind=draft.remind, notified=[], amount=draft.amount, recurring=draft.recurring, key=draft.key, auto=True)
                out["days_found"] += 1
        for row in self.store.documents(limit=5000, exclude_archived=True):
            for copy in (self.store.document(row["id"]).get("facts") or {}).get("copies") or []:
                if self.store.find_document(copy):
                    out["paid"] += self._paid_by(row["id"], self.store.document(copy))
        for doc in returned:
            out["dismissed"] += self._take_back(doc)
        self.set("reader.version", str(READER_VERSION))
        return out

    def _correct(self, doc: dict[str, Any], ex: Extraction, edited: set[str], out: dict[str, int]) -> None:
        """The amount as it is read now, and what the paper is when only stray words of a long text had decided it."""
        fields: dict[str, Any] = {}
        if "amount" not in edited and ex.amount != doc.get("amount"):
            fields.update(amount=ex.amount, currency=(ex.currency or "EUR") if ex.amount is not None else "")
            out["amounts"] += 1
        long = "terms" in ex.kind_reasons or ex.text_length > kinds_mod.LONG
        if long and "kind" not in edited and ex.kind != doc.get("kind"):
            fields["kind"] = ex.kind
            if "title" not in edited and not (doc.get("facts") or {}).get("title_given"):
                fields["title"] = ex.title or doc["title"]
        if fields:
            self.store.update_document(doc["id"], **fields)

    def _take_back(self, refund: dict[str, Any]) -> int:
        """A purchase that was returned has no guarantee to keep nor payment to make: the invoice that gives the money back says so."""
        amount, day, n = refund.get("amount"), parse_iso(refund.get("issue_date")), 0
        if not amount or day is None or not refund.get("issuer_key"):
            return 0
        bought_before = [d for d in self.store.documents(limit=5000) if d["id"] != refund["id"] and d.get("issuer_key") == refund["issuer_key"] and d.get("amount") == amount
                         and d["kind"] in (M.INVOICE, M.RECEIPT, M.WARRANTY) and (when := parse_iso(d.get("issue_date"))) is not None and 0 <= (day - when).days <= RETURN_WITHIN_DAYS]
        for d in sorted(bought_before, key=lambda d: d.get("issue_date") or "", reverse=True):
            open_rows = [t for t in self.store.doc_deadlines(d["id"]) if t["state"] == M.OPEN and t["auto"] and not t["edited"] and (t["key"] in ("warranty", "payment", "limit:take_back"))]
            if not open_rows:
                continue
            for t in open_rows:
                self._dismiss(t, *REFUNDED)
                n += 1
            break
        return n

    # ------------------------------------------------------------------ dossiers (a question over several sources already filed)
    def _dossier_pages(self, doc_id: str) -> tuple[Optional[dict[str, Any]], list[dict[str, Any]]]:
        doc = self.store.find_document(doc_id)
        return doc, (self.store.pages(doc_id) if doc else [])

    def prepare_dossier(self, question: str, lang: str) -> dict:
        question = " ".join(question.split())
        if not question:
            raise KafkaError("invalid", "Write a question or title for the dossier.")
        return self.store.create_dossier(
            question=question, lang=lang, sources=[], **dossier_mod.assemble({}, lang, self.clock()),
        )

    def dossier_deadlines(self, dossier_id: str, *, include_closed: bool = False) -> list[dict]:
        with self.store.db.lock:
            row = self.store.dossier(dossier_id)
            return self._dossier_deadline_rows(row, include_closed=include_closed)

    def add_dossier_deadline(self, request: handoffs.DossierDeadline) -> dict:
        title, due = request.title.strip(), request.due.strip()
        with self.store.db.transaction():
            row = self.store.dossier(request.dossier)
            fingerprint = sha256_of(json.dumps([row["id"], title, due]).encode())
            request_id = f"kafka-dossier-deadline-{fingerprint}"
            if replay := self._delivery_replay(request_id, fingerprint):
                return replay
            deadline = self.add_deadline(title=title, date_=due)
            origin = {"uri": f"hoard://kafka/dossier/{row['id']}", "revision": str(row["updated_ts"])}
            result = {"uri": f"hoard://kafka/deadline/{deadline['id']}", "revision": str(deadline["created_ts"])}
            receipt = {"status": "done", "request_id": request_id, "result": result,
                       "outputs": [], "details": {"deadline": deadline["id"]}}
            envelope = {"request_id": request_id, "origin": origin,
                        "payload": {"dossier": origin, "title": deadline["title"], "due": deadline["date"]}}
            self.store.save_family_delivery("dossier_add_deadline", fingerprint, envelope, receipt,
                                            object_uri=result["uri"], dossier_id=row["id"])
            return receipt

    def _dossier_deadline_rows(self, row: dict, *, include_closed: bool = False) -> list[dict]:
        deadlines = {deadline["id"]: deadline for source in row["sources"]
                     for deadline in self.store.doc_deadlines(source["doc_id"])}
        for deadline_id in self.store.dossier_deadline_ids(row["id"]):
            if deadline_id not in deadlines and (deadline := self.store.find_deadline(deadline_id)):
                deadlines[deadline_id] = deadline
        visible = (item for item in deadlines.values() if include_closed or (item["state"] == M.OPEN and not item["archived"]))
        return sorted(visible, key=lambda item: (item["state"] != M.OPEN, item["date"], item["id"]))

    def dossier_calendar(self, dossier_id: str) -> dict:
        with self.store.db.lock:
            row = self.store.dossier(dossier_id)
            deadlines = self._dossier_deadline_rows(row)
        return self._build_dossier_calendar(row, deadlines)

    @staticmethod
    def _build_dossier_calendar(row: dict, deadlines: list[dict]) -> dict:
        events = [
            {"id": f"kafka:deadline:{item['id']}", "title": item["title"], "start": item["date"],
             "all_day": True, "url": f"hoard://kafka/deadline/{item['id']}",
             "description": item["basis"], "categories": [item["kind"]]}
            for item in deadlines if parse_iso(item["date"])
        ]
        stamp = max([row["updated_ts"], *(item["updated_ts"] for item in deadlines)])
        calendar = build_ics(events, name=row["question"], now=datetime.fromtimestamp(stamp, timezone.utc))
        return {"ics": calendar, "count": len(events)}

    def dossier_proofs(self, dossier_id: str) -> list[dict]:
        with self.store.db.lock:
            return self._dossier_proof_rows(self.store.dossier(dossier_id))

    def _dossier_proof_rows(self, row: dict) -> list[dict]:
        return [
            {**proof, "deadline_uri": f"hoard://kafka/deadline/{deadline['id']}", "deadline_title": deadline["title"]}
            for deadline in self._dossier_deadline_rows(row, include_closed=True)
            for proof in self.store.deadline_proofs(deadline["id"])
        ]

    def export_dossier(self, dossier_id: str) -> dict:
        with self.store.db.lock:
            row = self.store.dossier(dossier_id)
            source_records = [(source, *self._dossier_pages(source["doc_id"])) for source in row["sources"]]
            proofs = self._dossier_proof_rows(row)
            sources = {source["doc_id"] for source in row["sources"]}
            proof_documents = {doc_id: self._dossier_pages(doc_id)
                               for doc_id in dict.fromkeys(proof["doc_id"] for proof in proofs) if doc_id not in sources}
            deliveries = [item for item in self.store.family_deliveries(dossier=dossier_id)
                          if item["operation"] in {"archive_revision", "deadline_from_agreement", "dossier_add_citation",
                                                   "dossier_add_deadline", "deadline_from_citation"}]
            deadlines = self._dossier_deadline_rows(row)
        calendar = self._build_dossier_calendar(row, deadlines)
        folder = workshop_jobs.out_dir(self.data_dir / paths.WORKSHOP, workshop_jobs.new_job())
        folder.mkdir(parents=True)
        path = folder / f"dossier-{dossier_id}.zip"
        try:
            counts = dossier_package.write(path, row, source_records, deliveries, self.files,
                                           calendar=calendar["ics"] if calendar["count"] else "",
                                           proofs=proofs, proof_documents=proof_documents)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return {**counts, "path": path, "sha256": sha256_file(path), "size_bytes": path.stat().st_size,
                "calendar_events": calendar["count"]}

    def family_projects(self) -> dict:
        response = self._unwrap(self._fcall("atlas", "atlas_projects", {"state": "active"}))
        if not response.get("ok"):
            raise KafkaError("projects_unavailable", "The project catalogue did not answer.", status=503)
        return {"projects": [{"name": project["name"], "uri": f"hoard://atlas/project/{project['id']}"}
                             for project in response["projects"]]}

    def send_document_originals(self, request: handoffs.SendDocumentOriginals) -> dict:
        project_id = handoffs.record_id(request.project, "atlas", "project")
        return {"items": [self._send_document_original(doc_id, request.project, project_id) for doc_id in dict.fromkeys(request.doc_ids)]}

    def _send_document_original(self, doc_id: str, project: handoffs.Ref, project_id: str) -> dict:
        doc = self.store.find_document(doc_id)
        if doc is None:
            return {"doc_id": doc_id, "status": "missing"}
        sha = doc["file_sha"]
        if not sha:
            return {"doc_id": doc_id, "status": "no_original"}
        origin = {"uri": self.doc_ref(doc_id), "revision": sha}
        fingerprint = sha256_of(f"{project_id}\n{doc_id}\n{sha}".encode())
        request_id = f"kafka-original-{fingerprint}"
        project_ref = project.model_dump(exclude_none=True)
        with self.store.db.transaction():
            if replay := self._delivery_replay(request_id, fingerprint):
                return replay
            if self.store.find_document(doc_id) is None:
                return {"doc_id": doc_id, "status": "missing"}
            pending_id = self._queue_family_delivery(doc_id, "document_original_upload", project_id, request_id,
                                                     {"doc_ids": [doc_id], "project": project_ref})
        path = self.files.path_of(sha, doc["file_ext"])
        name = doc["file_name"] or f"{doc_id}.{doc['file_ext']}"
        try:
            with path.open("rb") as stream:
                file = self._upload_project_file(stream, name, os.fstat(stream.fileno()).st_size, project_id, request_id)
        except FileNotFoundError:
            self.store.clear_family_pending(pending_id, request_id)
            return {"doc_id": doc_id, "status": "no_original"}
        if not file:
            self.store.fail_family_pending(pending_id, request_id, "upload")
            return {"doc_id": doc_id, "status": "failed", "request_id": request_id, "retryable": True}
        receipt = {"doc_id": doc_id, "status": "done", "request_id": request_id,
                   "result": {"uri": file["uri"], "revision": file["revision"]},
                   "outputs": [], "details": {"name": file.get("name") or name}}
        envelope = {"request_id": request_id, "origin": origin,
                    "payload": {"project": project_ref, "name": name}}
        with self.store.db.transaction():
            self.store.clear_family_pending(pending_id, request_id)
            if replay := self._delivery_replay(request_id, fingerprint):
                return replay
            self.store.save_family_delivery("document_original_upload", fingerprint, envelope, receipt, object_uri=origin["uri"])
        return receipt

    def send_dossier_package(self, request: handoffs.SendDossierPackage) -> dict:
        project_id = handoffs.record_id(request.project, "atlas", "project")
        artifact = self.export_dossier(request.dossier)
        path = artifact["path"]
        fingerprint = sha256_of(f"{project_id}\n{artifact['sha256']}".encode())
        request_id = f"kafka-dossier-{fingerprint}"
        try:
            if replay := self._delivery_replay(request_id, fingerprint):
                return replay
            size = artifact["size_bytes"]
            original = handoffs.Ref(uri=f"hoard://kafka/dossier/{request.dossier}", revision=artifact["sha256"])
            with path.open("rb") as stream:
                file = self._upload_project_file(stream, path.name, size, project_id, request_id)
            if not file:
                return {"status": "failed", "request_id": request_id, "code": "upload_incomplete", "retryable": True}
            receipt = {"status": "done", "request_id": request_id,
                       "result": {"uri": file["uri"], "revision": file["revision"]},
                       "outputs": [], "details": {"name": file.get("name") or path.name}}
            envelope = {"request_id": request_id, "origin": original.model_dump(exclude_none=True),
                        "payload": {"dossier": original.model_dump(exclude_none=True),
                                    "project": request.project.model_dump(exclude_none=True), "name": path.name}}
            with self.store.db.transaction():
                if replay := self._delivery_replay(request_id, fingerprint):
                    return replay
                self.store.save_family_delivery("dossier_package_upload", fingerprint, envelope, receipt,
                                                object_uri=original.uri, dossier_id=request.dossier)
            return receipt
        finally:
            path.unlink(missing_ok=True)

    def _upload_project_file(self, stream, name: str, size: int, project_id: str, upload_id: str) -> dict | None:
        offset = 0
        while offset < size:
            stream.seek(offset)
            block = stream.read(256 * 1024)
            answer = self._unwrap(self._fcall("atlas", "atlas_file_upload", {
                "project_id": project_id, "upload_id": upload_id, "name": name, "size": size,
                "offset": offset, "data": base64.b64encode(block).decode("ascii"),
            }, timeout=30))
            file = answer.get("file")
            if isinstance(file, dict) and file.get("uri") and file.get("revision"):
                return file
            written = answer.get("written")
            if not answer.get("ok") or not isinstance(written, int) or not offset < written <= size:
                return None
            offset = written
        return None

    def dossier_build(self, question: str, doc_ids: Optional[list[str]] = None, *, lang: str = "es", max_passages: int = 6) -> dict[str, Any]:
        question = " ".join((question or "").split())
        if len(question) < 3:
            raise KafkaError("invalid", "Write the question the dossier should answer.")
        ids = list(dict.fromkeys(i.strip() for i in (doc_ids or []) if i and i.strip()))
        if not ids:
            ids = list(dict.fromkeys(h["doc_id"] for h in self.store.search(question, limit=40)))[:6] or self._papers_about(question) or self._papers_about(question)
            if not ids:
                raise KafkaError("not_found", "No filed document matches the question.", "Pass doc_ids, or file the sources first (doc_add_file, doc_add_text).")
        if len(ids) > dossier_mod.MAX_SOURCES:
            raise KafkaError("invalid", f"At most {dossier_mod.MAX_SOURCES} sources per dossier.")
        now = self.clock()
        sources, pairs = [], []
        for i in ids:
            doc = self.store.document(i)                 # not_found for an unknown id
            pairs.append((doc, self.store.pages(i)))
        built = dossier_mod.build_sections(question, pairs, lang=lang, max_passages=max_passages, now=now)
        for doc, _ in pairs:
            sec = built["sections"][f"source:{doc['id']}"]
            sources.append({"doc_id": doc["id"], "title": doc["title"], "text_sha": sec["text_sha"], "file_sha": doc.get("file_sha", "")})
        row = self.store.create_dossier(question=question, lang=lang, max_passages=max_passages, sources=sources, **built)
        self.store.add_run("dossier", row["id"], True, 0, f"{len(sources)} sources")
        return row

    def _papers_about(self, question: str, limit: int = 4) -> list[str]:
        """No paper holds every word of a question asked in one's own words: the papers that hold most of them, best first."""
        score: dict[str, float] = {}
        words = dossier_mod.keywords(question)
        for word in words:
            hits = {h["doc_id"] for h in self.store.search(word, limit=100)}
            for did in hits:
                score[did] = score.get(did, 0) + 1 / len(hits) ** 0.5   # a word of few papers says more
        best = sorted(score, key=lambda d: -score[d])
        return [d for d in best if score[d] >= 0.5 * score[best[0]]][:limit]

    def dossier_state(self, row: dict[str, Any]) -> dict[str, Any]:
        """Per source: fresh, changed (its text is not the one the section was built from) or missing (the document was deleted)."""
        out = []
        for s in row["sources"]:
            doc, pages = self._dossier_pages(s["doc_id"])
            if doc is None:
                state, current = "missing", ""
            else:
                current = dossier_mod.text_sha(pages)
                state = "fresh" if current == s["text_sha"] else "changed"
            out.append({"doc_id": s["doc_id"], "title": (doc or {}).get("title") or s["title"], "state": state, "recorded_sha": s["text_sha"][:12],
                        "current_sha": current[:12], "depends": [f"source:{s['doc_id']}", "synthesis", "conclusion"] if state != "fresh" else []})
        stale = [s for s in out if s["state"] != "fresh"]
        return {"id": row["id"], "question": row["question"], "state": "stale" if stale else "fresh", "sources": out,
                "stale_sections": [f"source:{s['doc_id']}" for s in stale] + (["synthesis", "conclusion"] if stale else []), "updated_ts": row["updated_ts"]}

    def add_dossier_sources(self, dossier_id: str, doc_ids: list[str]) -> dict:
        with self.store.db.transaction():
            row = self.store.dossier(dossier_id)
            documents = [self.store.document(doc_id) for doc_id in dict.fromkeys(doc_ids)]
            return self._attach_dossier_sources(row, documents)

    def add_dossier_citation(self, request: handoffs.DossierCitation) -> dict:
        operation = "dossier_add_citation"
        origin = request.citation.source
        fingerprint = sha256_of(request.model_dump_json().encode())
        request_id = f"kafka-dossier-citation-{fingerprint}"
        with self.store.db.transaction():
            row = self.store.dossier(request.dossier)
            if replay := self._delivery_replay(request_id, fingerprint):
                return replay
            result = {"uri": f"hoard://kafka/dossier/{row['id']}", "revision": str(row["updated_ts"])}
            receipt = {"status": "done", "request_id": request_id, "result": result,
                       "outputs": [], "details": {"dossier": row["id"]}}
            envelope = {"request_id": request_id, "origin": origin.model_dump(exclude_none=True),
                        "payload": {"title": request.title, "citations": [request.citation.model_dump(exclude_none=True)]}}
            self.store.save_family_delivery(operation, fingerprint, envelope, receipt, object_uri=result["uri"], dossier_id=row["id"])
            return receipt

    def _attach_dossier_sources(self, row: dict, documents: list[dict]) -> dict:
        existing = {source["doc_id"] for source in row["sources"]}
        added = {document["id"]: document for document in documents if document["id"] not in existing}
        if not added:
            return row
        now = self.clock()
        sections = dict(row["sections"])
        sources = list(row["sources"])
        for doc_id, doc in added.items():
            section = dossier_mod.extract_source(doc, self.store.pages(doc_id), row["question"],
                                                 max_passages=row["max_passages"], now=now)
            sections[f"source:{doc_id}"] = section
            sources.append({"doc_id": doc_id, "title": doc["title"], "text_sha": section["text_sha"], "file_sha": doc["file_sha"]})
        return self.store.update_dossier(row["id"], sources=sources,
                                         **dossier_mod.assemble(sections, row["lang"], now))

    def dossier_refresh(self, did: str) -> dict[str, Any]:
        row = self.store.dossier(did)
        state = self.dossier_state(row)
        if state["state"] == "fresh":
            return {"dossier": row, "recomputed": [], "dropped": [], "unchanged": True}
        now = self.clock()
        sections, sources = dict(row["sections"]), []
        recomputed, dropped = [], []
        for s, st in zip(row["sources"], state["sources"]):
            key = f"source:{s['doc_id']}"
            if st["state"] == "missing":
                sections.pop(key, None)
                dropped.append(s["doc_id"])
                continue
            if st["state"] == "changed":
                doc, pages = self._dossier_pages(s["doc_id"])
                sec = dossier_mod.extract_source(doc, pages, row["question"], max_passages=row["max_passages"], now=now)
                sections[key] = sec
                s = {**s, "title": doc["title"], "text_sha": sec["text_sha"], "file_sha": doc.get("file_sha", "")}
                recomputed.append(key)
            sources.append(s)
        assembled = dossier_mod.assemble(sections, row["lang"], now)
        recomputed += ["synthesis", "conclusion"]
        row = self.store.update_dossier(did, sources=sources, **assembled)
        self.store.add_run("dossier", did, True, 0, f"refreshed {', '.join(recomputed)}")
        return {"dossier": row, "recomputed": recomputed, "dropped": dropped, "unchanged": False}

    def dossier_delete(self, did: str) -> dict[str, Any]:
        row = self.store.dossier(did)
        self.store.delete_dossier(row["id"])
        return {"deleted": row["id"]}

    def requirements_diff(self, before: str, after: str, *, lang: str = "es") -> dict[str, Any]:
        b, a = self.store.document(before), self.store.document(after)
        return dossier_mod.requirements_diff(b, self.store.pages(b["id"]), a, self.store.pages(a["id"]), lang=lang)


def _format_sender(mail: dict[str, Any]) -> str:
    name, address = str(mail.get("from_name") or "").strip(), str(mail.get("from_address") or "").strip()
    if name and address:
        return f"{name} <{address}>"
    return address or name


__all__ = ["Engine", "issuers_mod"]
