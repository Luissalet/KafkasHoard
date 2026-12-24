"""What a receipt paid for: a thing that lasts, and has a legal guarantee, or a coffee, a tank of petrol, the ticket to a fair.

Only words written on the paper decide, so a shop nobody has heard of works as well as a known one."""

from __future__ import annotations

import re
from typing import Optional

from .. import model as M
from ..hoard_link.text import fold
from .types import Extraction

# a name over the door that sells what is eaten, used or lived the same day
CONSUMED_SHOP = re.compile(
    r"\b(?:cafe|cafeteria|bar|restaurante?|pizzeria|hamburgueseria|taberna|bodegon|asador|marisqueria|heladeria|panaderia|pasteleria|horno\s+de\s+pan|"
    r"supermercados?|hipermercado|alimentacion|ultramarinos|fruteria|carniceria|pescaderia|charcuteria|gasolinera|estacion\s+de\s+servicio|aparcamientos?|parking|"
    r"autopistas?|hotel|hostal|pension|camping|albergue|apartamentos|peluqueria|barberia|farmacia|parafarmacia|taxi|museo|teatro|cines?|auditorio|zoo|acuario|"
    r"lavanderia|tintoreria|gimnasio|academia|ferrocarriles|aerolineas?|autobuses|naviera|bakery|coffee|restaurant|supermarket|grocery|pharmacy|hairdresser|museum|theatre|theater|railways?|airlines?|library|biblioteca|correos|pet|mascotas|veterinari[oa]|petshop)\b")
CONSUMED = re.compile(
    r"\b(?:menu\s+(?:del\s+dia|infantil|degustacion)|comensales|cubiertos?\s+\d|cafes?\s+(?:con|solo|cortado|american)|cortados?\s+\d|cervezas?|canas?\s+(?:de\s+cerveza|\d)|refrescos?|agua\s+mineral|tostadas?|"
    r"bocadillos?|raciones|racion|postres?|leche|huevos|pan|tomates?|patatas?|platanos?|manzanas?|yogur(?:es)?|arroz|aceite|pollo|ternera|merluza|queso|jamon|"
    r"gasoleo|gasolina|sin\s+plomo|diesel|surtidor|repostaje|peaje|zona\s+azul|ticket\s+de\s+aparcamiento|"
    r"\d+\s*mg|comprimidos|capsulas|jarabe|corte\s+(?:de\s+pelo|y)|peinado|manicura|masaje|consulta\s+(?:medica|de)|sesion\s+de|clases?\s+(?:de|particular)\w*|curso\s+(?:de|online)|inscripcion|"
    r"\d+\s+noches?|habitacion\s+(?:doble|individual|triple|n|\d)|tasa\s+turistica|taxi|sellos|"
    r"entradas?\s+(?:general|generales|adultos?|reducidas?|infantil|infantiles|n)|\d+\s*x?\s+entradas?|(?:butaca|asiento)\s+\d{1,3}[a-k]?\b(?![.,]\d)|localizador|embarque|billetes?\s+(?:de|sencillo|ida)|no\s+reembolsable|aforo|"
    r"breakfast|lunch|dinner|fuel|petrol|admission|boarding|\d+\s+nights?)\b")
# a book or a pack of cards is read or opened: nobody claims its guarantee
READ_OR_OPENED = re.compile(r"\b(?:libros?|novela|paperback|hardcover|tapa\s+(?:dura|blanda)|comics?|manga|revista|baraja|booster|elite\s+trainer|tcg|etb|sobres?|mini\s+latas?|cartas\s+coleccionables|trading\s+cards?|"
                            r"pienso|comida\s+para|arena\s+para|snacks?|golosinas|suplidos|arancel|aduaner[oa]|gestion\s+aduanera)\b")
# a parcel that only says who brings it or where it was bought
CARRIERS = {"seur", "correos", "mrw", "gls", "dhl", "ups", "ctt", "nacex", "inpost", "fedex", "tnt", "celeritas", "ontime", "ecoscooting", "amazon", "aliexpress", "ebay", "express", "delivery", "alertas", "logistics",
            "envio", "paquete", "pedido", "order", "parcel", "shipment", "logistica", "transportes", "mensajeria"}
SMALL = 15.0                 # below it, not even a thing made to last
UNNAMED_FROM = 100.0         # a purchase whose thing nobody names is worth a note only when it cost this
# things that are bought to last, wherever they are bought
DURABLE = re.compile(
    r"\b(?:lavadora|lavavajillas|secadora|frigorifico|nevera|congelador|microondas|horno\s+(?:electrico|multifuncion|de\s+conveccion)|vitroceramica|campana\s+extractora|televisor|smart\s*tv|"
    r"ordenador|portatil|tableta|smartphone|telefono\s+movil|auriculares|altavoz|impresora|monitor|teclado|raton\s+(?:inalambrico|optico)|disco\s+duro|ssd|tarjeta\s+(?:grafica|de\s+memoria)|router|consola|"
    r"camara\s+(?:de\s+fotos|digital|reflex|compacta|web)|objetivo\s+\d+\s*mm|reloj|cafetera|tostadora|batidora|freidora|robot|aspiradora?|plancha\s+de\s+(?:vapor|ropa)|ventilador|calefactor|estufa|termo|"
    r"caldera|aire\s+acondicionado|colchon|sofa|silla|sillon|escritorio|armario|estanteria|lampara|bicicleta|patinete|casco|taladro|atornillador|sierra|herramientas?|maleta|mochila|gafas|"
    r"botas|zapatos|zapatillas|abrigo|chaqueta|pantalon(?:es)?|vestido|camisa|jersey|neumaticos?|bateria|cargador|"
    r"washing\s+machine|dishwasher|fridge|laptop|headphones|speaker|printer|keyboard|camera|watch|vacuum|mattress|bicycle|shoes|boots|jacket)\b")
WORK = re.compile(r"\b(?:reparacion|mano\s+de\s+obra|alquiler|arrendamiento|servicio\s+tecnico|repair|labou?r|rental)\b")
TICKET = re.compile(
    r"\bentradas?\b|\b(?:butaca|asiento)\s+\d{1,3}[a-k]?\b(?![.,]\d)|\blocalizador\b|\bpasajer[oa]s?\b|\bpassengers?\b|\bpassager\b|\bpassageir[oa]\b|\bvuelo\s+[a-z0-9]{2}\s?\d{2,4}\b|\btarjeta\s+de\s+embarque\b|\bbillet\s+(?:de|d.avion)|\bbilletes?\s+(?:de|sencillo|ida|n)|\bboarding\s+pass\b|\b(?:train|concert|event|plane|bus)\s+tickets?\b|\badmission\b")
STAY = re.compile(r"\b(?:hotel|hostal|alojamiento|apartamento|habitacion|noches?|check-?\s?in|nights?|room)\b")
CHECK_IN = re.compile(r"\b(?:entrada|llegada|arrivee|chegada|check-?\s?in|arrival)\b[^\n]{0,40}$", re.M)

_LINE = re.compile(r"^\s*(?:\d{1,3}\s*(?:x|uds?\.?)?\s+)?(?P<name>[^\W\d_][^\n]{2,70}?)\s+(?:\d{1,3}\s*x\s*)?(?:\d[\d.,]*\s*(?:€|eur)?\s+)*?(?P<price>\d{1,3}(?:[. ]\d{3})*,\d{2}|\d+[.,]\d{2})\s*(?:€|eur)?\s*$", re.I)
_NOT_A_THING = re.compile(
    r"master(?:card)?\b|maestro\b|contactless|^(?:sub)?-?\s*total|^(?:iva|i\.v\.a|base|cuota|cambio|entregado|efectivo|tarjeta(?!\s+(?:de|graf))|pagad[oa]|pago|importe|a\s+pagar|descuento|dto|envio|portes|gastos|propina|redondeo|saldo|puntos|ahorro|cobrado|"
    r"recargo|visa|mastercard|precio|unidades|fecha|tax|vat|cash|change|card|shipping|discount|amount|balance|paid)\b")


_TAIL = re.compile(r"(?:\s+(?:[\d.,]+%?|diff\.?\*?|uds?\.?|x))+\s*$", re.I)


def _a_name(folded: str) -> bool:
    """«auriculares xr», and not a code of the till («qrt80451», «abc900100 1»)."""
    words = [w for w in re.findall(r"[a-z0-9]+", folded) if not any(c.isdigit() for c in w)]
    return any(len(w) > 3 for w in words) and sum(map(len, words)) > 4


def names_nothing(name: str, merchant: str = "") -> bool:
    """The name of a carrier or of a shop: who brings it or where, and not what it is."""
    words = set(re.findall(r"[a-z0-9]+", fold(name))) - {"de", "del", "la", "el", "sl", "sa", "es", "com"}
    return not words - CARRIERS - set(re.findall(r"[a-z0-9]+", fold(merchant)))


def thing_lasts(name: str) -> Optional[bool]:
    folded = fold(name)
    if READ_OR_OPENED.search(folded):
        return False
    return True if DURABLE.search(folded) else False if CONSUMED.search(folded) else None


def worth_a_guarantee(lasting: Optional[bool], amount: Optional[float], named: bool, least: float) -> bool:
    """The law covers any purchase; a deadline is noted for the ones somebody would claim."""
    if lasting is False:
        return False
    if lasting:
        return amount is None or amount >= min(least, SMALL)
    return amount is not None and amount >= (least if named else max(least, UNNAMED_FROM))


_ROW = re.compile(r"^[\d\s.,%*x€$-]*(?:(?:eur|uds?)\b[\d\s.,%*x€$-]*)*$", re.I)
_PRICE = re.compile(r"(?<![\d.,])(\d{1,3}(?:\.\d{3})*,\d{2}|\d+\.\d{2})(?![\d%])")
_HEADING = re.compile(r"^(?:art\b|art/|ref\b|cant(?:idad)?\b|precio\b|importe\b|descripcion\b|concepto\b|iva\b|fecha\b|n\.?\s*[ºo°]|numero|cajero\b|cliente\b|direccion\b|metodo\b|forma\s+de\b|operacion\b|pedido\b|factura\b|ticket\b|tienda\b|cif\b|nif\b|tel(?:efono|f)?\b)|\b(?:descripcion|cantidad|precio\s+unitario)\b|:\s*$|@|https?:")


def _price(raw: str) -> float:
    return float(raw.replace(".", "").replace(" ", "").replace(",", ".") if "," in raw else raw)


def main_thing(text: str) -> tuple[str, Optional[float]]:
    """The line of the receipt that costs the most, as it is written, and what it cost: («Auriculares inalámbricos XR», 49.9).
    Some tills print the name and, under it, a row of figures. Empty when the lines do not say."""
    best: tuple[bool, float, str] = (False, 0.0, "")
    above: list[str] = []

    def keep(raw_name: str, price: float) -> None:
        nonlocal best
        name = _TAIL.sub("", re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", " ", raw_name))).strip(" .:-x,#*\t")
        name = re.sub(r"^(?:\d{1,14}\s+)+", "", name)
        folded = fold(name)
        if _a_name(folded) and not _NOT_A_THING.search(folded):
            found = (bool(DURABLE.search(folded)), price, name)
            if found[:2] > best[:2]:
                best = found
    for line in (row.strip() for row in text.splitlines()):
        m = _LINE.match(line)
        if m:
            keep(m.group("name"), _price(m.group("price")))
            above = []
        elif line and _ROW.match(line):
            prices = _PRICE.findall(line)
            if prices and above:
                keep(" ".join(above[-4:]), _price(prices[-1]))
            above = []
        elif not line or _HEADING.search(fold(line)) or _NOT_A_THING.search(fold(line)):
            above = []
        else:
            above = [line] if line.startswith("#") else [*above, line]
    return (best[2][:80], best[1]) if best[2] else ("", None)


def is_stay(folded: str) -> bool:
    """A room booked for some nights, with its day in and its day out."""
    return bool(STAY.search(folded) and CHECK_IN.search(folded))


def is_ticket(folded: str, ex: Extraction) -> bool:
    return ex.kind in (M.RECEIPT, M.INVOICE, M.OTHER) and bool(TICKET.search(folded)) and not DURABLE.search(folded)


def lasts(folded: str, ex: Extraction) -> Optional[bool]:
    """Whether what was bought is a thing with a guarantee. None: the paper does not say."""
    if ex.thing and READ_OR_OPENED.search(fold(ex.thing)):
        return False
    if DURABLE.search(folded):
        return None if WORK.search(folded) else True        # a washing machine that was repaired was not bought
    if TICKET.search(folded) or CONSUMED_SHOP.search(fold(ex.issuer.name or "")) or CONSUMED.search(folded) or READ_OR_OPENED.search(folded):
        return False
    return None
