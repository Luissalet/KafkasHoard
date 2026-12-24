"""What a scan gets wrong in figures and in the words around them: «T0TAL ll0,75», «l9/12/2O26», «18 , 40».

Every repair keeps the length of the text, so a place found in the repaired one is the same place in the original."""

from __future__ import annotations

import re
from itertools import product

_D = r"[\dOolI|]"
_FIGURE = re.compile(rf"(?<![\w.,/:-])(?:{_D}{{1,2}}([/.-]){_D}{{1,2}}\1(?:{_D}{{4}}|{_D}{{2}})|{_D}{{1,3}}(?:\.{_D}{{3}})*,{_D}{{2}}|{_D}{{1,2}}:{_D}{{2}})(?![\w/:-]|[.,]\d)")
_TO_DIGIT = str.maketrans("OolI|", "00111")
_SPACED_DATE = re.compile(r"(?<![\d/.-])(\d{1,2}) ?([/.-]) ?(\d{1,2}) ?\2 ?(\d{4})(?!\d)")
_SPACED_MONEY = re.compile(r"(?<![\d,.])(\d{1,3}(?:\.\d{3})*) , ?(\d{2})(?=[ \t]*(?:€|eur\b|$))", re.I | re.M)
# the words that say what a figure is; only these are mended, because a code may mix letters and digits on purpose
_WORDS = {"total", "importe", "pago", "pagar", "factura", "simplificada", "fecha", "emision", "vencimiento", "limite", "cargo", "recibo", "plazo", "ticket", "imponible", "iva", "poliza", "notificacion", "caducidad", "periodo"}
_MIXED = re.compile(r"(?<![\w-])(?=[^\W\d_]*[0156lI])[^\W_]{3,16}(?![\w-])")
_MISREAD = {"0": "o", "6": "o", "1": "il", "5": "s", "l": "li"}
_PLAIN = str.maketrans("áéíóúü", "aeiouu")


def _same_length(m: re.Match, text: str) -> str:
    return text + " " * (len(m.group(0)) - len(text))


def _word(m: re.Match) -> str:
    word = m.group(0)
    if word.lower().translate(_PLAIN) in _WORDS:
        return word
    if sum(c in _MISREAD for c in word.lower()) > 5:
        return word
    for letters in product(*(_MISREAD.get(c, c) for c in word.lower())):
        read = "".join(letters)
        if read.translate(_PLAIN) in _WORDS:
            return read.upper() if sum(c.isupper() for c in word) > len(word) / 2 else read
    return word


def mend(text: str) -> str:
    """The text with its misread figures and labels as they were printed, letter by letter in the same place."""
    text = _FIGURE.sub(lambda m: m.group(0).translate(_TO_DIGIT) if sum(c.isdigit() for c in m.group(0)) >= 2 else m.group(0), text)
    text = _SPACED_DATE.sub(lambda m: _same_length(m, m.group(2).join((m.group(1), m.group(3), m.group(4)))), text)
    text = _SPACED_MONEY.sub(lambda m: _same_length(m, f"{m.group(1)},{m.group(2)}"), text)
    return _MIXED.sub(_word, text)
