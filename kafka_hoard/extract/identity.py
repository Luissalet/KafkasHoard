"""Identity cards, passports and licences: whose they are and who gives them. Their big words are labels («APELLIDOS», «VALIDEZ»)."""

from __future__ import annotations

import re

from .issuers import NONE, Issuer, issuer_key, smart_title
from .texts import tr

CARDS = (("pasaporte", "doc_passport"), ("passport", "doc_passport"), ("permiso de conduc", "doc_driving"), ("driving licen", "doc_driving"),
         ("tarjeta sanitaria", "doc_health"), ("permiso de residencia", "doc_residence"), ("tarjeta de residencia", "doc_residence"),
         ("documento nacional de identidad", "doc_dni"), ("identidad de extranjero", "doc_nie"), ("dni", "doc_dni"), ("identidad", "doc_dni"))
POLICE = re.compile(r"documento nacional de identidad|\bdni\b|\bpasaporte\b[\s\S]{0,80}\b(?:espana|esp)\b|\bespana\b[\s\S]{0,80}\bpasaporte\b|identidad de extranjero")
TRAFFIC = re.compile(r"permiso de conduc")
_VALUE = r"[ \t]*[:.]?[ \t]*\n?[ \t]*([A-ZÁÉÍÓÚÜÑ][A-ZÁÉÍÓÚÜÑa-záéíóúüñ'\- ]{1,50})[ \t]*(?=\n|$)"
SURNAMES = re.compile(r"(?im)^[ \t]*(?:primer apellido|apellidos?|surnames?)(?:[ \t]*/[ \t]*\w+)?" + _VALUE)
SECOND = re.compile(r"(?im)^[ \t]*segundo apellido(?:[ \t]*/[ \t]*\w+)?" + _VALUE)
NAMES = re.compile(r"(?im)^[ \t]*(?:nombres?|given names?|name)(?:[ \t]*/[ \t]*[\w ]+)?" + _VALUE)


def card_name(folded: str, lang: str) -> str:
    """«el DNI», «the passport» …"""
    return tr(lang, next((key for words, key in CARDS if words in folded), "doc_generic"))


def holder(text: str) -> str:
    """The name on the card, «Marina Soler Baeza»; "" when it is not read whole."""
    found = [m.group(1).strip() if (m := rx.search(text)) else "" for rx in (NAMES, SURNAMES, SECOND)]
    return smart_title(" ".join(x for x in found if x)) if found[0] and found[1] else ""


def authority(folded: str) -> Issuer:
    name = "Dirección General de la Policía" if POLICE.search(folded) else "Dirección General de Tráfico" if TRAFFIC.search(folded) else ""
    return Issuer(name, issuer_key(name), "admin", "identity", 60) if name else NONE


def title(what: str, person: str, lang: str) -> str:
    what = re.sub(r"^(?:el|la|un|the|a)\s+", "", what)
    what = what[0].upper() + what[1:]
    return tr(lang, "id_of", what=what, who=person) if person else what
