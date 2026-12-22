"""Days a paper gives for something to happen: the meeting it calls, the contract it brings to sign, the keys, the rent.

A payment, a renewal or a legal period come from ``deadlines.build_deadlines``. These are the ones a person writes in a diary, read
only where the text says what the day is for, and only while it is still to come."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Iterator, Optional

from .. import model as M
from ..util import human_day
from . import bought, rules
from .dates import DateHit
from .texts import tr
from .types import Ctx, DeadlineDraft, Extraction

NEW_CONTRACT_DAYS = 31      # the rent of a contract that has been running for longer is no news to anybody
NUMBERS = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}
_N = r"(\d{1,2}|" + "|".join(NUMBERS) + r")"
MEETING = re.compile(r"\bconvo(?:catoria|ca|camos)\b[^\n]{0,60}\b(?:junta|asamblea|reunion)\b|\b(?:junta|asamblea)\s+(?:general\s+)?(?:extra)?ordinaria\b")
APPOINTMENT = re.compile(r"\bcita\s+(?:previa|medica|para|con|de)\b|\btiene\s+(?:una\s+)?cita\b|\bcitacion\b|\bappointment\b")
WHEN = re.compile(r"\b(?:dia|fecha(?:\s+y\s+hora)?|date|el)\s*:?\s*$|\b(?:celebrara|tendra\s+lugar|cita|appointment)\b[^\n]{0,40}$")
HOUR = re.compile(r"\b(?:hora|horas|a\s+las|a\s+partir\s+de\s+las|time|at|from)\b\s*:?\s*(?:a\s+las\s*)?(\d{1,2})[:.](\d{2})|\b(\d{1,2})[:.](\d{2})\s*h(?:oras?)?\b")
GOING = re.compile(r"\b(?:viaje|salida|ida|embarque|vuelo|tren|autobus|barco|ferry|departure|departs|flight|train|boarding)\b")
GO_WHEN = re.compile(r"\b(?:viaje|salida|ida|embarque|vuelo|evento|funcion|sesion|concierto|espectaculo|partido|dia|fecha|visita|departure|date|show|event)\b[^\n]{0,40}$")
GO_HOUR = re.compile(r"\b(?:salida|ida|hora|horas|inicio|comienzo|sesion|departure|departs|time|starts?)\b[^\n]{0,40}?\b(\d{1,2})[:.](\d{2})\b")
SHOW_NAME = re.compile(r"(?im)^\s*(?:concierto|espect[aá]culo|obra|evento|partido|pel[ií]cula|funci[oó]n|exposici[oó]n|visita|concert|show|event|film|movie|match)\s*:\s*([^\n]{2,70})$")
FROM_TO = re.compile(r"\b(?i:salida|origen|desde|from|departure)\s*:?\s+([A-ZÁÉÍÓÚÑ][\w .'’-]{1,30}?)\s*(?:\d{1,2}[:.]\d{2})?\s*(?:h\s*)?[\n,;/-]*\s*(?i:llegada|destino|hasta|to|arrival)\s*:?\s+([A-ZÁÉÍÓÚÑ][\w .'’-]{1,30}?)(?=\s+\d|\s*[\n,;]|\s*$)")
LEASE = re.compile(r"\barrendamiento\b|\balquiler\b|\barrendador|\blease\b|\blandlord\b")
SIGNED_AT = re.compile(r"^\s*en\s+[a-z][a-z .'-]{1,40},\s*a\s*$")
KEYS = re.compile(r"\bentrega\s+de\s+(?:las\s+)?llaves\b|\bhandover\s+of\s+the\s+keys\b")
DURATION = re.compile(r"\bduracion\b[^\n]{0,60}?\b" + _N + r"\s+(ano|mes)(?:es|s)?\b|\b" + _N + r"\s+(ano)s?\s*,?\s+(?:desde|a\s+contar)")
RENT_DAY = re.compile(r"\b" + _N + r"\s+primeros\s+dias\s+(?:habiles\s+|naturales\s+)?de\s+cada\s+mes|\b(?:del|entre\s+el)\s+(?:dia\s+)?1\s+(?:al|y\s+el)\s+(?:dia\s+)?(\d{1,2})\s+de\s+cada\s+mes")
MONEY = re.compile(r"(\d{1,3}(?:\.\d{3})*(?:,\d{2})|\d+(?:[.,]\d{2})?)\s*(?:€|eur)")
RENT = re.compile(MONEY.pattern + r"[^\n]{0,20}?\b(?:al\s+mes|mensual|cada\s+mes|/\s*mes)|\brenta\b[^\n]{0,60}?" + MONEY.pattern)
DEPOSIT = re.compile(r"\bfianza\b[^\n]{0,80}?" + MONEY.pattern + r"[^\n]{0,60}?\b(?:firma|momento|acto)\b")


def _day(day: date, ctx: Ctx) -> str:
    return human_day(day, ctx.lang != "en")


def _number(word: Optional[str]) -> int:
    return int(word) if word and word.isdigit() else NUMBERS.get(word or "", 0)


def _money(match: Optional[re.Match]) -> Optional[float]:
    raw = next((g for g in match.groups() if g), None) if match else None
    return float(raw.replace(".", "").replace(",", ".") if raw and "," in raw else raw) if raw else None


def _line(folded: str, hit: DateHit) -> tuple[str, str]:
    """What the line of a date says before it and after it (and on the next line, where the hour may be)."""
    start = folded.rfind("\n", 0, hit.start) + 1
    end = folded.find("\n", hit.end)
    end = len(folded) if end < 0 else end
    after = folded.find("\n", end + 1)
    return folded[start:hit.start], folded[hit.end:len(folded) if after < 0 else after]


def _place(name: str) -> str:
    name = name.strip()
    return name.title() if name.isupper() else name


def _ticket(text: str, folded: str, ex: Extraction, ctx: Ctx) -> Optional[DeadlineDraft]:
    """The day of the train or of the concert the ticket is for, or the day the room is taken."""
    stay = bought.is_stay(folded) and ex.kind in (M.RECEIPT, M.INVOICE, M.OTHER)
    if not stay and not bought.is_ticket(folded, ex):
        return None
    for hit in ex.dated.hits:
        before, after = _line(folded, hit)
        if stay and not bought.CHECK_IN.search(before):
            continue
        if hit.date < ctx.today or hit.role in ("purchase", "due", "expiry", "effect_to", "renewal"):
            continue
        hour = HOUR.search(after) or re.match(r"\s*,?\s*(?:-\s*)?(\d{1,2})[:.](\d{2})\b", after) or GO_HOUR.search(folded)
        if not (stay or GO_WHEN.search(before) or hour):
            continue
        clock = "{}:{}".format(*(g for g in hour.groups() if g)) if hour else ""
        route, name = FROM_TO.search(text), SHOW_NAME.search(text)
        if stay:
            title = tr(ctx.lang, "event_stay", who=ex.issuer.name) if ex.issuer.name else tr(ctx.lang, "event_stay_alone")
        elif route and GOING.search(folded):
            title = tr(ctx.lang, "event_trip", a=_place(route.group(1)), b=_place(route.group(2)))
        elif name:
            title = name.group(1).strip(" .")
        else:
            key = "event_ride" if GOING.search(folded) else "event_ticket"
            title = tr(ctx.lang, key, who=ex.issuer.name) if ex.issuer.name else tr(ctx.lang, f"{key}_alone")
        clock = re.sub(r"^0(?=\d:)", "", clock)
        return DeadlineDraft("event", M.CUSTOM, f"{title}, {clock}" if clock else title, hit.date,
                             tr(ctx.lang, "event_basis", date=_day(hit.date, ctx)), hit.evidence, hit.page, 80, [7, 1])
    return None


def _event(folded: str, ex: Extraction, ctx: Ctx) -> Optional[DeadlineDraft]:
    meeting = MEETING.search(folded)
    if not meeting and not APPOINTMENT.search(folded):
        return None
    for hit in ex.dated.hits:
        before, after = _line(folded, hit)
        if hit.date < ctx.today or not WHEN.search(before[-60:]):
            continue
        hour = HOUR.search(after)
        clock = "{}:{}".format(*(g for g in hour.groups() if g)) if hour else ""
        kind = "extra" if meeting and "extraordinaria" in folded else "meeting" if meeting else "appointment"
        title = tr(ctx.lang, f"event_{kind}", who=ex.issuer.name) if ex.issuer.name else tr(ctx.lang, f"event_{kind}_alone")
        return DeadlineDraft("event", M.CUSTOM, f"{title}, {clock}" if clock else title, hit.date, tr(ctx.lang, "event_basis", date=_day(hit.date, ctx)), hit.evidence, hit.page, 80, [7, 1])
    return None


def _first_rent(start: date, day: int, today: date) -> date:
    year, month = start.year, start.month
    while True:
        due = date(year, month, min(day, 28))
        if due >= max(today, start):
            return due
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)


def is_lease(folded: str, ex: Extraction) -> bool:
    return ex.kind == M.CONTRACT and bool(LEASE.search(folded))


def _lease(folded: str, ex: Extraction, ctx: Ctx) -> Iterator[DeadlineDraft]:
    if not is_lease(folded, ex):
        return
    who, lang = ex.issuer.name or tr(ctx.lang, "the_contract"), ctx.lang
    start_hit = ex.dated.first("effect_from")
    for hit in ex.dated.hits:
        before, _ = _line(folded, hit)
        if hit.date < ctx.today:
            continue
        if SIGNED_AT.search(before):
            basis = tr(lang, "event_basis", date=_day(hit.date, ctx))
            yield DeadlineDraft("signing", M.CUSTOM, tr(lang, "lease_sign", who=who), hit.date, basis, hit.evidence, hit.page, 80, [7, 1])
            deposit = _money(DEPOSIT.search(folded))
            if deposit:
                yield DeadlineDraft("deposit", M.PAYMENT, tr(lang, "lease_deposit", who=who), hit.date, tr(lang, "lease_deposit_basis", date=_day(hit.date, ctx)), hit.evidence, hit.page, 75, [3, 0], deposit)
        elif KEYS.search(before[-60:]):
            yield DeadlineDraft("keys", M.CUSTOM, tr(lang, "lease_keys", who=who), hit.date, tr(lang, "event_basis", date=_day(hit.date, ctx)), hit.evidence, hit.page, 80, [7, 1])
    if start_hit is None:
        return
    start = start_hit.date
    length = DURATION.search(folded)
    if length and ex.dated.first("effect_to", "renewal") is None:
        n, unit = (_number(length.group(1)), length.group(2)) if length.group(1) else (_number(length.group(3)), length.group(4))
        end = rules.period_end(start, n, "year" if unit == "ano" else "month") - timedelta(days=1) if n else None
        if end and end >= ctx.today:
            yield DeadlineDraft("renewal", M.RENEWAL, tr(lang, "renewal_title", who=who), end, tr(lang, "lease_end_basis", start=_day(start, ctx), end=_day(end, ctx)),
                                start_hit.evidence, start_hit.page, 75, list(ctx.leads.get(M.RENEWAL) or M.DEFAULT_LEADS[M.RENEWAL]))
    rent, day = _money(RENT.search(folded)), RENT_DAY.search(folded)
    if rent and day and start >= ctx.today - timedelta(days=NEW_CONTRACT_DAYS):
        last = _number(day.group(1) or day.group(2))
        if 1 <= last <= 28:
            yield DeadlineDraft("rent", M.PAYMENT, tr(lang, "lease_rent", who=who), _first_rent(start, last, ctx.today), tr(lang, "lease_rent_basis", day=last), "", None, 75,
                                list(ctx.leads.get(M.PAYMENT) or M.DEFAULT_LEADS[M.PAYMENT]), rent, "monthly")


def occasions(text: str, folded: str, ex: Extraction, ctx: Ctx) -> list[DeadlineDraft]:
    event = _event(folded, ex, ctx) or _ticket(text, folded, ex, ctx)
    return [*([event] if event else []), *_lease(folded, ex, ctx)]
