"""The family agenda: what Kafka knows that has a date, for the hub's Today view and the family calendar.

``GET /api/family/agenda`` (installed in ``main.py`` with ``hoard_link.fam_agenda``) answers with the open deadlines of the
window. Deadlines of other apps keep the kind of thing they are (maintenance, follow-up, exam); the priority comes from how
close or overdue the date is and how serious the kind is (a missed appeal or fine discount costs money, a warranty end does not).
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Optional

from . import model as M
from .hoard_link.dates import parse_iso
from .hoard_link.fam_agenda import Change, ChangeError
from .hoard_link.text import clamp_text

KIND_OF = {
    M.RENEWAL: "renewal", M.CANCEL_BY: "renewal", M.PERMANENCE_END: "renewal", M.EXPIRY: "renewal",
    M.ITV: "maintenance", M.WARRANTY_END: "deadline", M.PAYMENT: "deadline", M.APPEAL: "deadline",
    M.FINE_DISCOUNT: "deadline", M.TAX_DUE: "deadline", M.CUSTOM: "deadline",
}
# a deadline another app keeps here is the kind of thing that app deals with
SOURCE_KIND = {"homehoard": "maintenance", "people": "followup", "funes": "followup", "hypatia": "exam"}
SERIOUS = (M.APPEAL, M.FINE_DISCOUNT, M.CANCEL_BY, M.TAX_DUE, M.PAYMENT)
# dates counted from a paper by the rule of a law or a contract: moving them here would only hide the real one
SET_BY_LAW = (M.APPEAL, M.FINE_DISCOUNT, M.TAX_DUE, M.CANCEL_BY)
FIXED = {"es": "La fecha sale del papel y de su norma; se corrige en Kafka", "en": "The date comes from the paper and its rule; correct it in Kafka"}
# a ticket, a booking or an appointment read in a paper keeps its hour at the end of its title («Viaje a Puerto, 8:15»)
WITH_HOUR = re.compile(r"^(.+), ([01]?\d|2[0-3]):([0-5]\d)$")


def event_hour(t: dict[str, Any]) -> Optional[re.Match]:
    return WITH_HOUR.match(t["title"]) if str(t.get("key") or "").split(":")[0] == "event" else None


def movable(t: dict[str, Any]) -> bool:
    return not (t.get("auto") and t["kind"] in SET_BY_LAW)


def agenda_kind(t: dict[str, Any]) -> str:
    source = str(t.get("source") or "")
    if source in SOURCE_KIND and t.get("kind") == M.CUSTOM:
        return SOURCE_KIND[source]
    return KIND_OF.get(t.get("kind") or M.CUSTOM, "deadline")


def agenda_priority(deadline_kind: str, days_left: int) -> str:
    """Overdue and last-day deadlines are urgent when missing them costs money (appeal, fine discount, cancellation window, tax,
    payment), high otherwise; the nearer, the higher."""
    serious = deadline_kind in SERIOUS
    if days_left <= 0:
        return "urgent" if serious else "high"
    if days_left <= 3:
        return "high" if serious else "normal"
    if days_left <= 14:
        return "normal" if serious else "low"
    return "low"


def items(svc: Any, date_from: date, date_to: date, sphere: str = "") -> list[dict[str, Any]]:
    """Open deadlines dated inside the window, as agenda items."""
    today = svc.engine.today()
    base = svc.engine.base_url()
    rows = svc.store.deadlines(states=[M.OPEN], date_from=date_from.isoformat(), date_to=date_to.isoformat(), limit=1000)
    docs: dict[str, Optional[dict[str, Any]]] = {}
    out = []
    for t in rows:
        day = parse_iso(t["date"])
        if day is None:
            continue
        doc = None
        if t.get("doc_id"):
            if t["doc_id"] not in docs:
                docs[t["doc_id"]] = svc.store.find_document(t["doc_id"])
            doc = docs[t["doc_id"]]
        kind = agenda_kind(t)
        days_left = (day - today).days
        detail = " · ".join(x for x in (clamp_text(t.get("basis") or "", 160), f"«{doc['title']}»" if doc else "") if x)
        if t.get("url"):
            url = t["url"]
        elif doc and base:
            url = f"{base}/#/documentos/{doc['id']}"
        else:
            url = f"{base}/#/plazos" if base else ""
        item = {"id": f"kafka:deadline:{t['id']}", "title": t["title"], "start": t["date"], "all_day": True, "kind": kind,
                "priority": agenda_priority(t["kind"], days_left), "url": url, "detail": detail, "uri": f"hoard://kafka/deadline/{t['id']}",
                "can": ["move", "done", "remove", "rename"] if movable(t) else ["done", "remove", "rename"], **({} if movable(t) else {"fixed": FIXED})}
        timed = event_hour(t)
        if timed:
            item.update(title=timed[1], start=f"{t['date']}T{int(timed[2]):02d}:{timed[3]}:00", all_day=False, kind="appointment", can=["move", "time", "done", "remove", "rename"])
        if t.get("source_ref"):
            # A deadline another app pushed here (HomeHoard's maintenance, a follow-up) is already in that app's own agenda: the
            # ref of the original record lets the hub show it once.
            item["dedupe_key"] = str(t["source_ref"])
        out.append(item)
    return out


def change(svc: Any, c: Change) -> dict[str, Any]:
    """What the family calendar changes here, through the same functions as the page, and what puts it back."""
    if c.action == "add":
        made = svc.engine.add_deadline(title=c.title, date_=_day(c.start).isoformat(), notes=c.notes)
        return {"id": f"kafka:deadline:{made['id']}", "uri": f"hoard://kafka/deadline/{made['id']}",
                "undo": {"id": f"kafka:deadline:{made['id']}", "action": "remove", "made": made["updated_ts"]}}
    t = svc.store.find_deadline(c.ref)
    if t is None:
        raise ChangeError("gone", "Ese plazo ya no está en Kafka", "That deadline is no longer in Kafka")
    timed = event_hour(t)
    if c.action == "move":
        if not movable(t) and not c.raw.get("back"):
            raise ChangeError("fixed", FIXED["es"], FIXED["en"])
        values: dict[str, Any] = {"date": _day(c.start).isoformat()}
        if timed and isinstance(c.start, datetime):
            values["title"] = f"{timed[1]}, {_here(c.start).strftime('%H:%M').removeprefix('0')}"
        svc.engine.update_deadline(t["id"], values)
        before = f"{t['date']}T{int(timed[2]):02d}:{timed[3]}:00" if timed else t["date"]
        return {"undo": {"action": "move", "start": before, "all_day": not timed, "back": True}}
    if c.action == "rename":
        svc.engine.update_deadline(t["id"], {"title": f"{c.title}, {timed[2]}:{timed[3]}" if timed else c.title})
        return {"undo": {"action": "rename", "title": timed[1] if timed else t["title"]}}
    if c.action == "reopen":
        svc.engine.update_deadline(t["id"], {"state": M.OPEN})
        return {"undo": {"action": "done"}}
    if c.action == "remove" and c.raw.get("made") == t["updated_ts"]:          # taking back what the calendar has just written
        svc.store.delete_deadline(t["id"])
        return {}
    after = svc.engine.update_deadline(t["id"], {"state": M.DONE if c.action == "done" else M.DISMISSED})
    if after["date"] != t["date"]:                                             # it repeats: done, it went on to its next date
        return {"undo": {"action": "move", "start": t["date"], "back": True}}
    return {"undo": {"action": "reopen"}}


def _here(when: datetime) -> datetime:
    return when.astimezone() if when.tzinfo else when


def _day(when: Any) -> date:
    return _here(when).date() if isinstance(when, datetime) else when

