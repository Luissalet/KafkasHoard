"""Amounts in Spanish («1.234,56 €») and English («€1,234.56») formats, preferring labelled totals."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from ..hoard_link.money import parse_amount

_CUR = r"(?:€|eur(?:os?)?|usd|\$|£|gbp)"
_NUM = r"\d{1,3}(?:[.,\s]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
MONEY = re.compile(rf"(?:(?P<pre>{_CUR})\s*)?(?P<num>{_NUM})(?!\d)(?:\s*(?P<post>{_CUR}\b|€))?")

CURRENCIES = {"€": "EUR", "eur": "EUR", "euro": "EUR", "euros": "EUR", "usd": "USD", "$": "USD", "£": "GBP", "gbp": "GBP"}


def parse_number(token: str, prefix_currency: bool = False) -> Optional[float]:
    """«1.234,56», «1,234.56», «1234,56», «12,5», «1.234» (thousands) as a float; None when it is not a number or is out of range.
    The reading rules are the family's (``money.parse_amount``); a currency written before the number means dot-decimal (English) text."""
    value = parse_amount(token, lang="en" if prefix_currency else "es")
    if value is None or not (0 <= value < 1_000_000_000):
        return None
    return float(value)


@dataclass
class AmountHit:
    value: float
    currency: str
    start: int
    end: int
    raw: str
    label: str = ""
    priority: int = 0
    labelled: bool = False
    page: int = 1
    evidence: str = ""


def money_hits(folded: str, original: str) -> list[AmountHit]:
    """Every number written with a currency marker (before or after)."""
    out: list[AmountHit] = []
    for m in MONEY.finditer(folded):
        pre, post = m.group("pre"), m.group("post")
        marker = (pre or post or "").lower()
        if not marker or re.match(r"\s*/\s*(?:kwh|kw|m3|m2|min|gb|km|l|h|hora|dia)\b", folded[m.end():m.end() + 10]):          # the price of a unit
            continue
        value = parse_number(m.group("num"), prefix_currency=bool(pre) and not post)
        if value is None:
            continue
        out.append(AmountHit(value, CURRENCIES.get(marker, "EUR"), m.start(), m.end(), original[m.start():m.end()]))
    return out


# label -> priority (higher = more likely to be THE amount to pay)
TOTAL_LABELS: list[tuple[int, re.Pattern]] = [
    (10, re.compile(r"total\s+a\s+pagar|importe\s+total\s+a\s+pagar|total\s+a\s+ingresar|importe\s+a\s+pagar|importe\s+a\s+cargar|"
                    r"amount\s+due|total\s+due|balance\s+due|(?:montant|net|total|reste)\s+a\s+payer|valor\s+a\s+pagar|(?:(?:total|importe)\s+)?pendiente\s+de\s+(?:pago|abono)(?!\s+(?:de\s+)?(?:facturas\s+)?anterior)|importe\s+de\s+la\s+sancion|importe\s+de\s+la\s+multa|importe\s+de\s+la\s+deuda|"
                    r"importe\s+a\s+ingresar|total\s+deuda|importe\s+de\s+la\s+liquidacion")),
    (9, re.compile(r"importe\s+total|total\s+(?:t\.?t\.?c\b\.?|com\s+iva)|nueva\s+(?:prima|cuota|tarifa)(?:\s+(?:anual|mensual|total))?|total\s+factura|total\s+de\s+la\s+factura|total\s+recibo|prima\s+total|total\s+prima|"
                   r"total\s*\(\s*iva\s+incluido\s*\)|total\s+iva\s+incluido|importe\s+del\s+recibo|total\s+amount|total\s+invoice|"
                   r"total\s+importe|total\s+ticket|total\s*\(\s*(?:imp|iva|impuestos)[^)\n]{0,20}\)|total\s+impuestos\s+incluidos|total\s+pedido|total\s+de\s+la\s+compra|total\s+compra")),
    (7, re.compile(r"importe\s+de\s+la\s+prima|cuota\s+total|prima\s+anual|prima\s+del\s+seguro|total\s+cuota|importe\s+anual|"
                   r"cuota\s+mensual|cuota\s+anual|precio\s+total|precio\s+final|amount\s+paid|importe\s+pagado|total\s+pagado")),
    (5, re.compile(r"(?<![\w])total(?![\w])|importe(?![\w])|amount(?![\w])|prima(?![\w])")),
]
IGNORE_BEFORE = re.compile(r"base\s+imponible|subtotal|sub-total|cuota\s+iva|\biva\b|\bvat\b|\btax\b|impuesto|descuento|recargo|"
                           r"bonificacion|gastos\s+de\s+envio|envio|propina|cambio|entregado|devuelto|consumo|exento|retencion|irpf|"
                           r"base\s+i\.?\s*v\.?\s*a|neto|prima\s+neta|cuota\s+neta")
# What a policy covers or a contract would charge is not what the paper costs.
LIMIT_BEFORE = re.compile(r"capital|continente|contenido|robo|responsabilidad\s+civil|franquicia|cobertura|suma\s+asegurada|asistencia|hasta|maxim[oa]|minim[oa]|capital\s+social|superior\s+a|inferior\s+a|"
                          r"penalizacion|penalidad|ayuda|subvencion|fianza|deposito|saldo|limite")
REDUCED_LABELS = re.compile(r"(?:con\s+)?(?:la\s+)?reduccion\s+(?:del\s+)?50\s*%?|importe\s+reducido|pronto\s+pago|50\s*%\s+de\s+reduccion|"
                            r"reducida|importe\s+con\s+descuento\s+del\s+50")


def _orphan(folded: str, original: str, plain: list[AmountHit]) -> Optional[AmountHit]:
    """A box with its label on one side and its figure on the other: the text layer gives them as separate lines, in any order. When one
    line of the paper is just an amount and a total-like label has no figure on its own line, they belong together."""
    alone = [h for h in plain if folded[slice(*_line_span(folded, h.start))].strip() == folded[h.start:h.end].strip()]
    if len({h.value for h in alone}) != 1:
        return None
    for priority, pattern in TOTAL_LABELS[:-1]:
        for m in pattern.finditer(folded):
            ls, le = _line_span(folded, m.start())
            if not re.search(r"\d", folded[ls:le]) and le - ls <= 60:
                hit = alone[0]
                return AmountHit(hit.value, hit.currency, hit.start, hit.end, hit.raw, label=original[m.start():m.end()], priority=priority, labelled=True)
    return None


def _line_span(text: str, pos: int) -> tuple[int, int]:
    start = text.rfind("\n", 0, pos) + 1
    end = text.find("\n", pos)
    return start, len(text) if end == -1 else end


def _first_money(region: str):
    """First number of ``region`` that is not part of a date, a time or a reference («12/10/2026», «10:30»)."""
    for m in MONEY.finditer(region):
        before = region[m.start() - 1:m.start()] if m.start() else ""
        after = region[m.end():m.end() + 1]
        below = before == "-" and (m.start() < 2 or region[m.start() - 2].isspace()) and re.search(r"[.,]\d{2}$", m.group("num"))        # «-349,99» gives it back
        if (before in ("/", "-", ":") and not below) or after in ("/", ":", "%") or region[m.end():m.end() + 2].strip().startswith("%"):
            continue
        if before.isalpha() and before not in ("€",):
            continue
        return m
    return None


def labelled_amounts(folded: str, original: str) -> list[AmountHit]:
    """Amounts that follow a total-like label on the same line (or alone on the next line)."""
    out: list[AmountHit] = []
    seen: set[int] = set()
    for priority, pattern in TOTAL_LABELS:
        for m in pattern.finditer(folded):
            ls, le = _line_span(folded, m.end())
            prefix = folded[ls:m.start()]
            if IGNORE_BEFORE.search(prefix[-30:]) and priority <= 5:
                continue
            # the label must not be a prefix of an ignored phrase («total descuento», «importe iva»)
            tail = folded[m.end():m.end() + 14]
            if re.match(r"\s*(?:de\s+)?(?:descuento|h\.?t\b|sem\s+iva|hors\s+taxes|iva\b(?!\s+incl)|impuestos?\b(?!\s+incl)|base|bonificacion|recargo|envio|articulos|unidades|uds|productos|bultos|lineas|puntos|ahorr|fideliz|maximo|minimo|superior|inferior|items\b|points\b)", tail):
                continue
            region_end = le
            region = folded[m.end():region_end]
            nm = _first_money(region)
            if nm is None or not re.search(r"\d", region[:40]):
                # amount alone on the next line
                nxt_end = folded.find("\n", le + 1)
                nxt_end = len(folded) if nxt_end == -1 else nxt_end
                nxt = folded[le + 1:nxt_end]
                if len(nxt.strip()) <= 24:
                    nm2 = _first_money(nxt)
                    if nm2 and nm2.start() <= 3:
                        region, nm, base = nxt, nm2, le + 1
                    else:
                        continue
                else:
                    continue
            else:
                base = m.end()
            if nm.start() > 60:
                continue
            pre, post = nm.group("pre"), nm.group("post")
            value = parse_number(nm.group("num"), prefix_currency=bool(pre) and not post)
            if value is None or (not (pre or post) and re.fullmatch(r"(?:19|20)\d\d", nm.group("num"))):        # «importe 2025» is a year
                continue
            pos = base + nm.start()
            if pos in seen:
                continue
            seen.add(pos)
            marker = (pre or post or "").lower()
            out.append(AmountHit(value, CURRENCIES.get(marker, "EUR"), pos, base + nm.end(), original[pos:base + nm.end()],
                                 label=original[m.start():m.end()].strip(), priority=priority, labelled=True))
    return out


NET_PAY = re.compile(r"liquido(?:\s+total)?\s+a\s+percibir|total\s+(?:liquido|neto|a\s+percibir)|importe\s+(?:liquido|neto)|neto\s+a\s+(?:percibir|cobrar)|salario\s+neto|net\s+(?:pay|salary)")


def net_pay(folded: str, original: str) -> Optional[AmountHit]:
    """What a payslip pays into the account."""
    for m in NET_PAY.finditer(folded):
        ls, le = _line_span(folded, m.end())
        nxt = folded.find("\n", le + 1)
        for start, region in ((m.end(), folded[m.end():le]), (le + 1, folded[le + 1:len(folded) if nxt < 0 else nxt])):
            found = _first_money(region)
            value = parse_number(found.group("num")) if found else None
            if value:
                pos = start + found.start()
                return AmountHit(value, "EUR", pos, start + found.end(), original[pos:start + found.end()], label=original[m.start():m.end()], priority=10, labelled=True)
    return None


REFUND = re.compile(r"(?:total\s+factura|importe\s+total|total\s+impuestos\s+incluidos|total\s+a\s+pagar|total\s+de\s+la\s+factura|total|importe\s+a\s+abonar)\s*:?\s*(?:€|eur)?\s*[-−]\s?\d[\d.,]*\d|\bfactura\s+(?:rectificativa|de\s+abono)\b|\bnota\s+de\s+abono\b|\bcredit\s+note\b")
SETTLED = re.compile(r"\b(?:(?:remaining|balance|amount|total)\s+due|importe\s+(?:a\s+pagar|pendiente)|(?:total\s+)?pendiente(?:\s+de\s+pago)?|saldo\s+pendiente)\s*:?\s*(?:€|\$|£|eur|usd)?\s*0[.,]00\b|\bpaid\s+in\s+full\b")


def is_refund(folded: str) -> bool:
    """The money comes back: a total below zero, or an invoice that corrects another."""
    return bool(REFUND.search(folded))


PAID = re.compile(r"\b(?:amount|date)\s+paid\b|\breceipt\s+date\b|\bimporte\s+pagado\b|\btotal\s+pagado\b|\bpagad[oa]\s+(?:el|con)\b|\bpaid\s+(?:on|with|in\s+full)\b|\bcomprobante\s+de\s+pago\b")


def is_paid(folded: str) -> bool:
    """A receipt: «Amount paid $12.00», and not the invoice that asks for it."""
    return bool(PAID.search(folded))


def called_a_total(folded: str, hit: AmountHit) -> bool:
    """Whether the words that make it a total stand on its own line, close before it."""
    start, _ = _line_span(folded, hit.start)
    before = folded[start:hit.start]
    return not LIMIT_BEFORE.search(before) and any(len(before) - m.end() <= 25 for _, pattern in TOTAL_LABELS for m in pattern.finditer(before))


def is_settled(folded: str) -> bool:
    """Nothing is left to pay: «Importe a pagar 0,00 EUR»."""
    return bool(SETTLED.search(folded))


def choose_amount(folded: str, original: str) -> tuple[Optional[AmountHit], Optional[AmountHit]]:
    """(amount, reduced amount). Labelled totals win; the reduced (50 %) fine amount is the one next to a reduction label."""
    labelled = labelled_amounts(folded, original)
    reduced: Optional[AmountHit] = None
    plain = money_hits(folded, original)
    starts = sorted({x.start for x in plain})
    ends = sorted({x.end for x in plain})
    for h in plain + labelled:
        ls, le = _line_span(folded, h.start)
        # The label of an amount sits between it and its neighbours: «Importe: 100,00 €. Importe con reducción: 50,00 €»
        # must not lend the reduction label to the 100.
        prev_end = max([e for e in ends if e <= h.start] or [ls])
        next_start = min([s for s in starts if s >= h.end] or [le])
        before = folded[max(ls, prev_end, h.start - 80):h.start]
        after = folded[h.end:min(le, next_start, h.end + 60)]
        after = re.split(r"[.;|]\s|\s{2,}", after, maxsplit=1)[0]  # the next sentence labels the next amount
        context = before + " " + after
        if REDUCED_LABELS.search(context):
            reduced = reduced or h
    best: Optional[AmountHit] = None
    orphan = _orphan(folded, original, plain)
    if orphan is not None and orphan.start not in {h.start for h in labelled}:
        labelled.append(orphan)
    pool = [h for h in labelled if h is not reduced and not (reduced and h.start == reduced.start)]
    if any(h.value > 0 for h in pool):                  # «Importe a pagar 0,00» says it is paid, not what it cost
        pool = [h for h in pool if h.value > 0]
    if pool:
        best = max(pool, key=lambda h: (h.priority, -h.start))
    else:
        candidates = [h for h in plain if not (reduced and h.start == reduced.start)]
        # unlabelled: skip amounts on ignored lines (tax, base) and take the largest
        keep = []
        for h in candidates:
            ls, le = _line_span(folded, h.start)
            if IGNORE_BEFORE.search(folded[ls:h.start]) or LIMIT_BEFORE.search(folded[ls:h.start]):
                continue
            keep.append(h)
        if keep:
            best = max(keep, key=lambda h: h.value)
    if reduced is not None and best is not None and reduced.value >= best.value:
        reduced = None
    return best, reduced
