"""Dates in Spanish and English text and the role each one plays (issue, due, renewal, expiry, notified…).

Everything works on the *folded* text (lowercase, no accents, same length as the original) so offsets can be used on both.
Text is untrusted data: every function is pure and bounded.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from ..hoard_link import dates as shared

MIN_YEAR, MAX_YEAR = 1990, 2100

# A paperwork date must carry its year: «15 de octubre» alone is not a date here, whereas the shared reader would place it near today.
_SPACED = re.compile(r"(?m)^[ \t]*(?:[a-z][a-z /.]{2,40}[: ]\s*)?(\d{2}) (\d{2}) (\d{4})[ \t]*$")
_SHORT_YEAR = re.compile(r"(?<![\w-])(\d{1,2})[-/ .]([a-z]{3,4})\.?[-/ .](\d{2})(?![\w:,.-]\d|\d)")      # «14-dic-26»
_EXPLICIT_YEAR = re.compile(r"\d{4}|\d[/.\-]\d{1,2}[/.\-]\d{2}")


@dataclass
class DateHit:
    date: date
    start: int
    end: int
    raw: str
    role: str = ""
    label: str = ""          # the words that gave the role
    certain: bool = False    # the role came from a label next to the date (not from a fallback)
    page: int = 1
    evidence: str = ""

    def to_dict(self) -> dict:
        return {"date": self.date.isoformat(), "role": self.role, "raw": self.raw, "page": self.page, "evidence": self.evidence,
                "label": self.label}


# «el martes 12 de enero a las 17:30», «antes del 20 de enero»: a notice leaves the year out, and the words around it say it is a day of now
_DAYS = {name: n for n, names in enumerate((("lunes", "monday"), ("martes", "tuesday"), ("miercoles", "wednesday"), ("jueves", "thursday"), ("viernes", "friday"),
                                            ("sabado", "saturday"), ("domingo", "sunday"))) for name in names}
_NAMED = re.compile(r"\b(" + "|".join(_DAYS) + r")\s*,?\s*(?:dia\s+)?$")
_DAY_OF_WEEK = re.compile(r"\b(" + "|".join(_DAYS) + r")\s*,?\s*(?:dia\s+)?(\d{1,2})/(\d{1,2})(?![/\d])")
_LIMIT = re.compile(r"\b(?:antes\s+del?(?:\s+dia)?|hasta\s+el(?:\s+dia)?|before|by|until)\s*$")
_ON = re.compile(r"\b(?:el(?:\s+(?:proximo|dia))*|al|dia\s*:?|fecha\s*:?|on)\s*$")
_AT = re.compile(r"\s*,?\s*(?:a\s+las|de|at|-|,)?\s*\d{1,2}(?:[:.]\d{2}|\s*h\b|\s*[ap]m\b)")


def _this_year(folded: str, hit, around: date) -> Optional[date]:
    before = folded[max(0, hit.start - 40):hit.start]
    named = _NAMED.search(before)
    if not (named or _LIMIT.search(before) or (_ON.search(before) and _AT.match(folded[hit.end:hit.end + 24]))) or re.match(r"\s*(?:de|del|,)?\s*\d{4}\b", folded[hit.end:hit.end + 12]):
        return None
    near = []
    for year in (around.year - 1, around.year, around.year + 1):
        try:
            day = hit.date.replace(year=year)
        except ValueError:
            continue
        if not named or day.weekday() == _DAYS[named.group(1)]:
            near.append(day)
    return min(near, key=lambda d: (abs((d - around).days), d < around)) if near else None


def find_dates(folded: str, around: Optional[date] = None) -> list[DateHit]:
    """Every date with its year in the text, in order of appearance (the shared reader, ``hoard_link.dates``, finds them). With ``around``,
    the day the paper came, also the ones a notice writes without it."""
    out: list[DateHit] = []
    for h in shared.find_dates(folded, dayfirst=True, loose=False, today=around):
        if not _EXPLICIT_YEAR.search(h.text) or not (MIN_YEAR <= h.date.year <= MAX_YEAR):
            day = _this_year(folded, h, around) if around and not re.search(r"\d{4}", h.text) else None
            if day is not None:
                out.append(DateHit(day, h.start, h.end, h.text))
            continue
        out.append(DateHit(h.date, h.start, h.end, h.text))
    for m in _SHORT_YEAR.finditer(folded):
        month = shared.month_number(m.group(2))
        if month and not any(o.start < m.end() and m.start() < o.end for o in out):
            try:
                out.append(DateHit(date(2000 + int(m.group(3)), month, int(m.group(1))), m.start(), m.end(), m.group(0)))
            except ValueError:
                continue
    for m in _DAY_OF_WEEK.finditer(folded) if around else ():                  # «el jueves 07/01 a las 08:50»: the name of the day tells the year
        if any(o.start < m.end() and m.start(2) < o.end for o in out):
            continue
        for year in (around.year, around.year + 1, around.year - 1):
            try:
                day = date(year, int(m.group(3)), int(m.group(2)))
            except ValueError:
                continue
            if day.weekday() == _DAYS[m.group(1)] and abs((day - around).days) < 300:
                out.append(DateHit(day, m.start(2), m.end(3), folded[m.start(2):m.end(3)]))
                break
    for m in _SPACED.finditer(folded):      # an identity card prints «VALIDEZ» and, under it, «03 04 2027»
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if MIN_YEAR <= year <= MAX_YEAR and not any(o.start < m.end() and m.start() < o.end for o in out):
            try:
                out.append(DateHit(date(year, month, day), m.start(1), m.end(3), m.group(0).strip()))
            except ValueError:
                continue
    return sorted(out, key=lambda o: o.start)


# ---------------------------------------------------------------------------------------------------------- roles
def _split_top(pattern: str) -> list[str]:
    """Split a regex on its top-level ``|`` so that each alternative is searched on its own (finditer would let the first
    alternative that matches hide a longer one that starts later)."""
    parts, depth, current, i = [], 0, [], 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "\\":
            current.append(pattern[i:i + 2])
            i += 2
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "|" and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
        i += 1
    parts.append("".join(current))
    return parts


class _Alts:
    def __init__(self, pattern: str):
        self.alts = [re.compile(part) for part in _split_top(pattern)]

    def finditer(self, text: str):
        for alt in self.alts:
            yield from alt.finditer(text)


def _p(pattern: str) -> _Alts:
    return _Alts(pattern)


ROLE_PATTERNS: list[tuple[str, _Alts]] = [
    ("issue", _p(r"fecha\s+(?:de\s+)?(?:la\s+)?(?:factura|emision|expedicion|edicion|documento|ticket|recibo\s+de\s+compra)|fecha\s+factura|"
                 r"invoice\s+date|date\s+of\s+issue|issue\s+date|issued\s+on|date\s+(?:de\s+(?:la\s+)?facture|d.emission)|data\s+d[ae]\s+(?:emissao|fatura)|\bdata\s*:|emitid[oa]\s+el|expedid[oa]\s+el|\bfecha\b|\bdate\b")),
    ("due", _p(r"fecha\s+(?:de\s+)?vencimiento|vencimiento|fecha\s+de\s+cargo|se\s+cargara(?:\s+en\s+su\s+cuenta)?(?:\s+el)?|cargo\s+en\s+(?:su\s+)?cuenta(?:\s+el)?|"
               r"fecha\s+limite\s+de\s+pago|fecha\s+limite|pagar\s+antes\s+del|pago\s+antes\s+del|antes\s+del|due\s+date|payment\s+due|"
               r"pay\s+by|\bdue\s*:|\bvence(?:ra)?\s+el|\bvto\b\.?|(?:a\s+)?payer\s+avant\s+le|date\s+limite\s+de\s+paiement|echeance(?:\s*:|\s+le)?|preleve(?:ment)?\s+le|data\s+(?:limite\s+)?d[eo]\s+(?:pagamento|vencimento)|\bvencimento|pagar\s+ate|debito\s+(?:em|a)|fecha\s+de\s+adeudo|adeudo|fecha\s+de\s+pago|se\s+pasara\s+al\s+cobro(?:\s+el)?|fecha\s+de\s+cobro|"
               r"plazo\s+de\s+pago|plazo\s+de\s+ingreso|(?:pago|pagar|abonar|ingreso|ingresar|abono)\s+(?:\w+\s+){0,3}hasta(?:\s+el)?|"
               r"se\s+cobrara(?:\s+el)?|cobro\s+el|fecha\s+de\s+domiciliacion|se\s+le\s+cargara(?:\s+el)?|"
               r"proximo\s+(?:cobro|cargo|pago|recibo)|proxima\s+cuota|proximo\s+vencimiento|next\s+(?:billing(?:\s+date)?|payment|charge)|billing\s+date")),
    ("effect_from", _p(r"fecha\s+de\s+efecto|fecha\s+efecto|efecto\s+desde|efecto\s*:|vigencia\s+desde|inicio\s+de\s+(?:la\s+)?vigencia|"
                       r"inicio\s+del\s+seguro|inicio\s+de\s+cobertura|desde\s+las\s+\d{1,2}[:.]\d{2}\s*(?:horas?)?\s*(?:del|de\s+el)?|"
                       r"desde\s+el|\bdesde\b|effective\s+date|start\s+date|valid\s+from|fecha\s+de\s+inicio|fecha\s+de\s+alta|\balta\s*:|inicio\s*:|(?:comienza|comenzara|empieza|empezara)\s+el")),
    ("effect_to", _p(r"fecha\s+de\s+fin|fin\s+de\s+(?:la\s+)?vigencia|vigencia\s+hasta|hasta\s+las\s+\d{1,2}[:.]\d{2}\s*(?:horas?)?\s*(?:del|de\s+el)?|"
                     r"hasta\s+el|\bhasta\b|fecha\s+de\s+finalizacion|fin\s+del\s+(?:seguro|contrato|periodo)|end\s+date|valid\s+to|"
                     r"fecha\s+de\s+vencimiento\s+del\s+seguro|(?:finaliza(?:ra)?|termina(?:ra)?|expira(?:ra)?|concluye)\s+el")),
    ("period_from", _p(r"periodo\s+de\s+facturacion|periodo\s+facturado|periodo\s+de\s+consumo|periodo\s+de\s+liquidacion|periodo|periode|billing\s+period")),
    ("renewal", _p(r"proxima\s+renovacion|fecha\s+de\s+renovacion|renovacion|se\s+renovara(?:\s+(?:automaticamente\s+)?el)?|"
                   r"renovar(?:se)?\s+(?:automaticamente\s+)?el|renews?\s+(?:automatically\s+)?(?:on)?|renewal\s+date|next\s+renewal|"
                   r"(?:fecha\s+de\s+)?vencimiento\s+(?:de\s+la\s+|del\s+)(?:poliza|seguro|contrato|periodo\s+de\s+seguro)|"
                   r"vencimiento\s+de\s+la\s+(?:poliza|cobertura)|(?:poliza|seguro|contrato)\s+(?:[\w.-]+\s+){0,3}vence(?:ra)?\s+el|prorroga\s+el|proxima\s+prorroga")),
    ("purchase", _p(r"fecha\s+de\s+(?:la\s+)?(?:compra|venta|pedido|operacion)|fecha\s+compra|order\s+date|date\s+of\s+purchase|purchase\s+date|"
                    r"comprad[oa]\s+el|pedido\s+realizado\s+el|fecha\s+del\s+pedido")),
    ("delivery", _p(r"fecha\s+de\s+entrega|\bentrega\s*:|entregad[oa]\s+el|delivered\s+on|delivery\s+date")),
    ("expiry", _p(r"valid[oa]\s+hasta|vigente\s+hasta|fecha\s+de\s+caducidad|fecha\s+caducidad|caducidad|caduca(?:\s+el)?|validez|valid\s+until|"
                  r"valable\s+jusqu.au|valid[oa]\s+ate|expires?(?:\s+on)?|expiry(?:\s+date)?|fecha\s+de\s+expiracion|fecha\s+de\s+validez|expiration(?:\s+date)?")),
    ("notified", _p(r"fecha\s+de\s+(?:la\s+)?notificacion|puesta\s+a\s+disposicion|notificad[oa]\s+(?:a\s+usted\s+)?el|fecha\s+de\s+recepcion|"
                    r"recibid[oa]\s+el|notification\s+date|date\s+of\s+notification|fecha\s+de\s+comparecencia|notificacion\s+(?:practicada\s+)?el|"
                    r"acceso\s+a\s+la\s+notificacion|fecha\s+de\s+envio\s+de\s+la\s+notificacion")),
    ("itv_next", _p(r"proxima\s+(?:inspeccion|itv|revision)(?:\s+(?:periodica|antes\s+del|el))?|fecha\s+de\s+la\s+proxima\s+inspeccion|next\s+inspection")),
    ("inspection", _p(r"fecha\s+de\s+(?:la\s+)?inspeccion|inspeccionado\s+el|fecha\s+de\s+la\s+itv")),
    ("permanence_end", _p(r"permanencia(?:\s+\w+){0,4}\s+hasta(?:\s+el)?|fin\s+de\s+(?:la\s+)?permanencia|fin\s+(?:del\s+)?compromiso|"
                          r"compromiso\s+de\s+permanencia\s+hasta|periodo\s+de\s+permanencia\s+hasta|permanencia\s+minima\s+hasta")),
    ("offence", _p(r"fecha\s+de\s+(?:la\s+)?(?:infraccion|denuncia|los\s+hechos|comision)|hecho\s+denunciado|fecha\s+y\s+hora\s+de\s+la\s+infraccion")),
    ("birth", _p(r"fecha\s+de\s+nacimiento|nacimiento|date\s+of\s+birth|\bborn\b|f\.\s*nac")),
]

_CONNECTOR = re.compile(r"^\s*(?:al|a|hasta(?:\s+el)?|hasta\s+las\s+\d{1,2}[:.]\d{2}(?:\s*horas?)?(?:\s+del|\s+de\s+el)?|-|–|—|au|ate|to|until|through|y\s+hasta(?:\s+el)?)\s*$")
_FROM_TO = {"effect_from": "effect_to", "period_from": "period_to"}
_PERIOD_WORDS = re.compile(r"periodo?|facturacion|consumo|liquidacion|billing")


def _line_bounds(text: str) -> list[int]:
    starts = [0]
    for m in re.finditer(r"\n", text):
        starts.append(m.end())
    return starts


def _best_label(context: str) -> tuple[str, str, int]:
    """(role, label text, end offset in context) of the label closest to the end of ``context``; longest wins a tie."""
    best: tuple[int, int, str, str] = (-1, 0, "", "")
    for role, pattern in ROLE_PATTERNS:
        for m in pattern.finditer(context):
            key = (m.end(), m.end() - m.start())
            if key > (best[0], best[1]):
                best = (m.end(), m.end() - m.start(), role, m.group(0))
    return best[2], best[3], best[0]


def _labels_in(context: str) -> list[tuple[int, str, str]]:
    """Non-overlapping labels of ``context`` left to right: [(start, role, text)]. Longest match first at each place."""
    found: list[tuple[int, int, str, str]] = []
    for role, pattern in ROLE_PATTERNS:
        for m in pattern.finditer(context):
            found.append((m.start(), m.end(), role, m.group(0)))
    found.sort(key=lambda f: (f[0], -(f[1] - f[0])))
    out: list[tuple[int, str, str]] = []
    last_end = -1
    for start, end, role, text in found:
        if start < last_end:
            continue
        out.append((start, role, text))
        last_end = end
    return out


def assign_roles(folded: str, hits: list[DateHit], window: int = 90) -> list[DateHit]:
    """Give each date the role of the label nearest before it on its line (or alone on the previous line), then pair
    «from … to» ranges and map table headers («Fecha factura   Fecha vencimiento») onto the dates under them."""
    starts = _line_bounds(folded)
    line_no = lambda off: bisect_right(starts, off) - 1  # noqa: E731

    def line_text(n: int) -> str:
        if n < 0 or n >= len(starts):
            return ""
        end = starts[n + 1] - 1 if n + 1 < len(starts) else len(folded)
        return folded[starts[n]:end]

    by_line: dict[int, list[DateHit]] = {}
    for h in hits:
        by_line.setdefault(line_no(h.start), []).append(h)

    for n, row in by_line.items():
        # table header on the previous line: as many labels as dates, in the same order
        prev = n - 1
        while prev >= 0 and not line_text(prev).strip():
            prev -= 1
        header = _labels_in(line_text(prev)) if prev >= 0 else []
        own_prefix = folded[starts[n]:row[0].start]
        if len(row) >= 2 and len(header) == len(row) and not _best_label(own_prefix[-window:])[0]:
            for h, (_, role, text) in zip(row, header):
                h.role, h.label, h.certain = role, text, True
            continue
        for index, h in enumerate(row):
            seg_start = max(starts[n], h.start - window)
            if index > 0:
                seg_start = max(seg_start, row[index - 1].end)
            context = folded[seg_start:h.start]
            role, label, end = _best_label(context)
            if role and len(context) - end <= 40:
                h.role, h.label, h.certain = role, label.strip(), True
                continue
            if not context.strip(" \t:-–—.,;()[]") or not role:
                prev = n - 1
                while prev >= 0 and not line_text(prev).strip():
                    prev -= 1
                if prev >= 0 and index == 0:
                    ptext = line_text(prev).strip()
                    if len(ptext) <= 70 and not re.search(r"\d[/.-]\d|\d{4}", ptext):          # a row that has its own date keeps its label
                        prole, plabel, pend = _best_label(ptext)
                        if prole and len(ptext) - pend <= 12:
                            h.role, h.label, h.certain = prole, plabel.strip(), True

    # labels one under another, and then their values in the same order: a table whose text came out by columns
    for n, row in by_line.items():
        if row[0].certain or len(row) > 1 or line_text(n).strip() != folded[row[0].start:row[0].end]:
            continue
        for size in range(2, 9):
            role, label, _ = _best_label(line_text(n - size).strip())
            if not role or _best_label(line_text(n - size))[2] < len(line_text(n - size).strip()):
                continue
            if any(all(line_text(i).strip() and not re.search(r"\d", line_text(i)) and re.search(r"\d", line_text(i + size)) and bool(_best_label(line_text(i))[0]) == (i + size in by_line)
                       for i in range(top - size, top)) for top in range(max(size, n - size + 1), n + 1)):
                row[0].role, row[0].label, row[0].certain = role, label.strip(), True
                break

    # «from … to» ranges: the second date takes the matching "to" role
    for a, b in zip(hits, hits[1:]):
        if not _CONNECTOR.match(folded[a.end:b.start]):
            continue
        base = a.role
        if base in _FROM_TO:
            b.role, b.certain, b.label = _FROM_TO[base], True, a.label
        elif not base or base in ("issue",):
            ctx = folded[max(0, a.start - window):a.start]
            kind = "period" if _PERIOD_WORDS.search(ctx) else "effect"
            a.role, b.role = f"{kind}_from", f"{kind}_to"
            a.certain = b.certain = True
    return hits


def attach_evidence(text: str, folded: str, hits: list[DateHit], page_of) -> None:
    """Fill ``page`` and ``evidence`` (the line around the date, trimmed) of each hit."""
    starts = _line_bounds(text)
    for h in hits:
        n = bisect_right(starts, h.start) - 1
        end = starts[n + 1] - 1 if n + 1 < len(starts) else len(text)
        line = text[starts[n]:end].strip()
        h.evidence = (line[:170] + "…") if len(line) > 170 else line
        h.page = page_of(h.start)


@dataclass
class Dated:
    """Dates of a document grouped by role (first occurrence wins; the nearest to the top of the document)."""
    hits: list[DateHit] = field(default_factory=list)

    def first(self, *roles: str) -> Optional[DateHit]:
        for role in roles:
            for h in self.hits:
                if h.role == role:
                    return h
        return None

    def all(self, role: str) -> list[DateHit]:
        return [h for h in self.hits if h.role == role]
