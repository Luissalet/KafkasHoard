"""The last day a paper gives to do something: pay a tax in its voluntary period, return a book, pick up a parcel, answer an
invitation, hand in a form, use a voucher. Read only from words next to the date («antes del», «hasta el», «al»), while it is to come."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Optional

from .. import model as M
from ..util import human_day
from . import bought, rules
from .texts import tr
from .types import Ctx, DeadlineDraft, Extraction

_WEEKDAY = r"(?:(?:lunes|martes|miercoles|jueves|viernes|sabado|domingo|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\s*,?\s*)?"
UNTIL = re.compile(r"(?:\bantes\s+del?(?:\s+dia)?|\bhasta(?:\s+el)?(?:\s+dia)?|\bal(?:\s+dia)?|(?<=\d\s)a(?:\s+el)?|(?<=\d\s)-|\bavant\s+le|\bate(?:\s+(?:o\s+dia|a|ao))?|\bno\s+mas\s+tarde\s+del|\bfecha\s+limite(?:\s+de\s+\w+)?\s*:?|\bdue\s+back\s*:?(?:\s*on)?|\b(?:before|by|until|no\s+later\s+than|to))\s*" + _WEEKDAY + r"$")
_ANY = (M.OTHER, M.OFFICIAL, M.RECEIPT, M.INVOICE, M.BILL, M.BANK, M.TAX)
# what the last day is for, the likeliest first; each with the kinds of paper where it is read
WHAT: list[tuple[str, tuple[str, ...], re.Pattern]] = [
    ("pay", _ANY, re.compile(r"\b(?:periodo|plazo)\b[^.]{0,60}\b(?:voluntari[oa]|pago|ingreso|cobro)|\b(?:pagar(?:se|lo|la)?|abonar(?:se)?|ingresar(?:se)?|ingreso|pago|abono|payment|pay)\b")),
    ("leave", (M.OTHER, M.BILL, M.SUBSCRIPTION, M.CONTRACT), re.compile(r"\bdar(?:se|te|me)?\s+de\s+baja\b|\bcancelar\w*\b|\brescindir\b|\bdesistir\b|\bcancel\b")),
    ("return", (M.OTHER, M.OFFICIAL, M.BANK), re.compile(r"\bdevol(?:ver|uci|verlo|verla|verse)\w*|\breturn\b|\bdue\s+back\b")),
    ("collect", (M.OTHER, M.OFFICIAL, M.RECEIPT, M.INVOICE), re.compile(r"\brecog(?:er|id)\w*|\bretirar\w*|\bcollect\w*|\bpick\s+up\b")),
    ("answer", (M.OTHER,), re.compile(r"\bconfirm\w+|\brsvp\b|\bs\.?r\.?c\b|\bresponde\w*|\bcontesta\w*")),
    ("sign_up", (M.OTHER, M.OFFICIAL, M.TAX), re.compile(r"\b(?:pre)?(?:matricula|inscripcion)(?:se|es)?\b|\binscrib\w+|\bapunt(?:ate|arse|ese)\b|\breserv\w+\s+(?:tu\s+|su\s+)?plaza\b|\bsolicitud(?:es)?\b|\bcandidaturas?\b|\benrol\w*|\bregistration\b|\bapplications?\b")),
    ("hand_in", (M.OTHER, M.OFFICIAL), re.compile(r"\b(?:entregar(?:se|lo|la)?|entrega|presentar(?:se|lo|la)?|presentacion|enviar(?:se|lo|la)?|aportar|hand\s+in|submit\w*|send)\b")),
    ("use", (M.OTHER, M.RECEIPT, M.INVOICE), re.compile(r"\b(?:vale|valido|valida|validez|canjea\w*|utiliza\w*|cupon|bono|tarjeta\s+regalo|valid|voucher|gift\s+card)\b")),
]
# what the paper is, when it is a thing with a last day of use
THINGS = [(re.compile(rf"\b(?:{words})\b"), es, en) for words, es, en in (
    ("vale(?=\\s+(?:regalo|descuento|por|de))", "el vale", "the voucher"), ("cupon", "el cupón", "the coupon"), ("bono\\s+(?:regalo|de)", "el bono", "the pass"), ("tarjeta\\s+regalo|gift\\s+card", "la tarjeta regalo", "the gift card"),
    ("voucher", "el vale", "the voucher"), ("receta", "la receta", "the prescription"), ("abono", "el abono", "the pass"), ("carnet?|carne\\s+de", "el carné", "the membership card"), ("certificado", "el certificado", "the certificate"),
    ("licencia", "la licencia", "the licence"), ("permiso", "el permiso", "the permit"))]
TAXES = [(re.compile(rf"\b(?:{words})\b"), es, en, short_es, short_en) for words, es, en, short_es, short_en in (
    ("ibi|bienes\\s+inmuebles", "del IBI", "the property tax", "IBI", "Property tax"), ("traccion\\s+mecanica|impuesto\\s+de\\s+circulacion|ivtm", "del impuesto de circulación", "the road tax", "Impuesto de circulación", "Road tax"),
    ("plusvalia", "de la plusvalía", "the capital gains on land", "Plusvalía", "Tax on land value"), ("(?:tasa|recogida)\\s+(?:de\\s+|por\\s+)?(?:la\\s+)?(?:recogida\\s+de\\s+)?basuras?|residuos\\s+(?:urbanos|solidos)", "de la tasa de basuras", "the waste charge", "Tasa de basuras", "Waste charge"),
    ("vado", "del vado", "the driveway permit", "Vado", "Driveway permit"))]
RETURNS = re.compile(r"\b(?:cambios?|devoluci(?:on|ones)|devolver)\b[^.\n]{0,60}?\b(\d{1,3})\s+dias\b|\b(\d{1,3})\s+dias\b[^.\n]{0,40}?\b(?:cambios?|devoluci(?:on|ones)|devolver)\b|\breturns?\b[^.\n]{0,40}?\b(\d{1,3})\s+days\b")
OFFER = re.compile(r"\b(?:validez|valid[oa]|vigencia)\b[^.\n]{0,50}?\b(\d{1,3})\s+dias\b")
QUOTE = re.compile(r"\b(?:presupuesto|oferta|quotation|quote)\b")


def thing_name(folded: str, ex: Extraction, ctx: Ctx) -> str:
    """«el vale de Hogar Plaza», «la receta de Centro de Salud Olivar»."""
    found = next(((es, en) for words, es, en in THINGS if words.search(folded)), None)
    if found is None:
        return ""
    return found[1] if ctx.lang == "en" else f"{found[0]} de {ex.issuer.name}" if ex.issuer.name else found[0]


def tax_name(folded: str, ex: Extraction, ctx: Ctx, short: bool = False) -> str:
    """The tax a town hall charges, by its everyday name: a person has several from the same place."""
    found = next((t for t in TAXES if t[0].search(folded)), None) if ex.kind in (M.TAX, M.OFFICIAL, M.BILL, M.OTHER) else None
    return "" if found is None else found[(4 if ctx.lang == "en" else 3) if short else (2 if ctx.lang == "en" else 1)]


def _said(folded: str, start: int) -> str:
    """The sentence a date closes, over the lines it was wrapped in."""
    text = folded[max(0, start - 170):start]
    text = re.split(r"\n\s*\n", text)[-1]
    text = re.split(r"(?<!\bn)(?<!\d)[.;]\s", text)[-1]
    # lines that end in a figure or a colon-less label are rows of a form, not a wrapped sentence
    rows = text.split("\n")
    keep = [rows[-1]]
    for row in reversed(rows[:-1]):
        if len(row.strip()) < 25 or re.search(r"(?:€|\d)\s*$", row):
            break
        keep.insert(0, row)
    return re.sub(r"\s+", " ", " ".join(keep))


def _draft(key: str, what: str, day: date, ex: Extraction, ctx: Ctx, evidence: str, page: Optional[int], basis: str = "", thing: str = "") -> DeadlineDraft:
    kind = M.TAX_DUE if what == "pay" and ex.kind == M.TAX else M.PAYMENT if what == "pay" else M.EXPIRY if what in ("use", "offer") else M.CANCEL_BY if what == "leave" else M.CUSTOM
    who = ex.issuer.name
    title = tr(ctx.lang, f"limit_{what}_thing", thing=thing) if thing else tr(ctx.lang, f"limit_{what}", who=who) if who else tr(ctx.lang, f"limit_{what}_alone")
    lead = list(ctx.leads.get(kind) or M.DEFAULT_LEADS[kind]) if kind != M.CUSTOM else [3, 1]
    return DeadlineDraft(key, kind, title, day, basis or tr(ctx.lang, "limit_basis", date=human_day(day, ctx.lang != "en")), evidence, page, 78, lead, ex.amount if what == "pay" else None)


def limits(folded: str, ex: Extraction, ctx: Ctx) -> list[DeadlineDraft]:
    out: dict[str, DeadlineDraft] = {}
    for hit in ex.dated.hits:
        if hit.date < ctx.today or hit.role in ("issue", "purchase", "delivery") and hit.label:
            continue
        said = _said(folded, hit.start)
        if not UNTIL.search(said):
            continue
        rest = re.split(r"[.;\n]", folded[hit.end:hit.end + 70])[0]          # «hasta el 29/12 para recogerlo»
        for what, kinds, words in [w for w in WHAT if w[2].search(said)] or WHAT:
            found = (words.search(said) or words.search(rest)) if ex.kind in kinds else None
            if not found:
                continue
            if what not in out:
                thing = thing_name(folded, ex, ctx) if what == "use" else tax_name(folded, ex, ctx) if what == "pay" else ""
                out[what] = _draft(f"limit:{what}", what, hit.date, ex, ctx, hit.evidence, hit.page, thing=thing)
            break
    out.update(_counted(folded, ex, ctx))
    return [*out.values(), *_instalments(folded, ex, ctx)]


ROW_WORDS = re.compile(r"plazo|cuota|vencimiento|pago|primer[oa]?|segund[oa]|tercer[oa]?|cuart[oa]|quint[oa]|first|second|third|instalment|payment")
ROW_MONEY = re.compile(r"(\d{1,3}(?:\.\d{3})*,\d{2}|\d+[.,]\d{2})\s*(?:€|eur)")


def _instalments(folded: str, ex: Extraction, ctx: Ctx) -> list[DeadlineDraft]:
    """A payment split in several: rows with a day and its amount."""
    if ex.kind not in (M.TAX, M.OFFICIAL, M.BILL, M.INVOICE, M.CONTRACT, M.BANK, M.OTHER):
        return []
    if ex.kind == M.BANK and not re.search(r"\bcuotas?\b|\bamortizacion\b", folded):       # the rows of a statement are movements
        return []
    rows = []
    for hit in ex.dated.hits:
        end = folded.find("\n", hit.end)
        after = folded[hit.end:len(folded) if end < 0 else end]
        money = ROW_MONEY.match(after.lstrip(" .:-|\t"))
        if money and not re.search(r"[a-z]{4,}", ROW_WORDS.sub("", folded[folded.rfind("\n", 0, hit.start) + 1:hit.start])):
            raw = money.group(1)
            rows.append((hit, float(raw.replace(".", "").replace(",", ".") if "," in raw else raw)))
    if len(rows) < 2 or len({h.date for h, _ in rows}) != len(rows):
        return []
    kind, who, of = M.TAX_DUE if ex.kind == M.TAX else M.PAYMENT, ex.issuer.name, len(rows)
    return [DeadlineDraft(f"instalment:{n}", kind, tr(ctx.lang, "instalment", n=n, of=of, who=who) if who else tr(ctx.lang, "instalment_alone", n=n, of=of), hit.date,
                          tr(ctx.lang, "limit_basis", date=human_day(hit.date, ctx.lang != "en")), hit.evidence, hit.page, 85, list(ctx.leads.get(kind) or M.DEFAULT_LEADS[kind]), amount)
            for n, (hit, amount) in enumerate(rows, 1) if hit.date >= ctx.today]


def _counted(folded: str, ex: Extraction, ctx: Ctx) -> dict[str, DeadlineDraft]:
    """Days counted from the day of the paper: to take a purchase back, and what an offer lasts."""
    try:
        base = date.fromisoformat(ex.issue_date)
    except ValueError:
        return {}
    hit = next((h for h in ex.dated.hits if h.date == base), None)
    evidence, page = (hit.evidence, hit.page) if hit else ("", None)
    found = RETURNS.search(folded) if ex.kind in (M.RECEIPT, M.INVOICE) and ex.lasts is not False and not bought.is_ticket(folded, ex) else None
    what, key = "take_back", "limit:take_back"
    if found is None and ex.kind in (M.OTHER, M.OFFICIAL) and re.search(r"\bcertificado\b", folded):
        lasts = next((p for p in ex.periods if re.search(r"\b(?:validez|valido|vigencia)\b[^\n.]{0,30}$", folded[:p.start])), None)
        if lasts:
            day = rules.period_end(base, lasts.n, lasts.unit)
            basis = tr(ctx.lang, "limit_basis", date=human_day(day, ctx.lang != "en"))
            return {"use": _draft("limit:use", "use", day, ex, ctx, evidence, page, basis, thing_name(folded, ex, ctx))} if day >= ctx.today else {}
    if found is None and ex.kind in (M.OTHER, M.INVOICE, M.CONTRACT) and QUOTE.search(folded):
        found, what, key = OFFER.search(folded), "offer", "limit:offer"
    if found is None:
        return {}
    n = int(next(g for g in found.groups() if g))
    day = base + timedelta(days=n)
    if not 0 < n <= 180 or day < ctx.today:
        return {}
    basis = tr(ctx.lang, "limit_counted", n=n, date=human_day(base, ctx.lang != "en"))
    return {what: _draft(key, what, day, ex, ctx, evidence, page, basis, thing=(ex.item or ex.thing) if what == "take_back" else "")}
