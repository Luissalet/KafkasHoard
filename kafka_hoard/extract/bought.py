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
    r"lavanderia|tintoreria|gimnasio|academia|ferrocarriles|aerolineas?|autobuses|naviera|bakery|coffee|restaurant|supermarket|grocery|pharmacy|hairdresser|museum|theatre|theater|railways?|airlines?|library|biblioteca)\b")
CONSUMED = re.compile(
    r"\b(?:menu\s+(?:del\s+dia|infantil|degustacion)|comensales|cubiertos?\s+\d|cafes?\s+(?:con|solo|cortado|american)|cortados?\s+\d|cervezas?|canas?\s+(?:de\s+cerveza|\d)|refrescos?|agua\s+mineral|tostadas?|"
    r"bocadillos?|raciones|racion|postres?|leche|huevos|pan|tomates?|patatas?|platanos?|manzanas?|yogur(?:es)?|arroz|aceite|pollo|ternera|merluza|queso|jamon|"
    r"gasoleo|gasolina|sin\s+plomo|diesel|surtidor|repostaje|peaje|zona\s+azul|ticket\s+de\s+aparcamiento|"
    r"\d+\s*mg|comprimidos|capsulas|jarabe|corte\s+(?:de\s+pelo|y)|peinado|manicura|masaje|consulta\s+(?:medica|de)|sesion\s+de|clases?\s+(?:de|particular)\w*|curso\s+(?:de|online)|inscripcion|"
    r"\d+\s+noches?|habitacion\s+(?:doble|individual|triple|n|\d)|tasa\s+turistica|taxi|sellos|"
    r"entradas?\s+(?:general|generales|adultos?|reducidas?|infantil|infantiles|n)|\d+\s*x?\s+entradas?|(?:butaca|asiento)\s+\d{1,3}[a-k]?\b(?![.,]\d)|localizador|embarque|billetes?\s+(?:de|sencillo|ida)|no\s+reembolsable|aforo|"
    r"breakfast|lunch|dinner|fuel|petrol|admission|boarding|\d+\s+nights?)\b")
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
    r"\bentradas?\b|\b(?:butaca|asiento)\s+\d{1,3}[a-k]?\b(?![.,]\d)|\blocalizador\b|\bpasajer[oa]s?\b|\bpassengers?\b|\bvuelo\s+[a-z0-9]{2}\s?\d{2,4}\b|\btarjeta\s+de\s+embarque\b|\bbilletes?\s+(?:de|sencillo|ida|n)|\bboarding\s+pass\b|\b(?:train|concert|event|plane|bus)\s+tickets?\b|\badmission\b")
STAY = re.compile(r"\b(?:hotel|hostal|alojamiento|apartamento|habitacion|noches?|check-?\s?in|nights?|room)\b")
CHECK_IN = re.compile(r"\b(?:entrada|llegada|check-?\s?in|arrival)\b[^\n]{0,40}$", re.M)

_LINE = re.compile(r"^\s*(?:\d{1,3}\s*(?:x|uds?\.?)?\s+)?(?P<name>[^\W\d_][^\n]{2,70}?)\s+(?:\d{1,3}\s*x\s*)?(?:\d[\d.,]*\s*(?:€|eur)?\s+)*?(?P<price>\d{1,3}(?:[. ]\d{3})*,\d{2}|\d+[.,]\d{2})\s*(?:€|eur)?\s*$", re.I)
_NOT_A_THING = re.compile(
    r"^(?:sub)?-?\s*total|^(?:iva|i\.v\.a|base|cuota|cambio|entregado|efectivo|tarjeta(?!\s+(?:de|graf))|pagad[oa]|pago|importe|a\s+pagar|descuento|dto|envio|portes|gastos|propina|redondeo|saldo|puntos|ahorro|cobrado|"
    r"recargo|visa|mastercard|precio|unidades|fecha|tax|vat|cash|change|card|shipping|discount|amount|balance|paid)\b")


def main_thing(text: str) -> str:
    """The line of the receipt that costs the most, as it is written: «Auriculares inalámbricos XR». Empty when the lines do not say."""
    best: tuple[bool, float, str] = (False, 0.0, "")
    for line in text.splitlines():
        m = _LINE.match(line)
        if not m:
            continue
        name = re.sub(r"\s+", " ", m.group("name")).strip(" .:-x\t")
        folded = fold(name)
        if len(name) < 3 or _NOT_A_THING.search(folded):
            continue
        raw = m.group("price").replace(" ", "")
        price = float(raw.replace(".", "").replace(",", ".") if "," in raw else raw)
        found = (bool(DURABLE.search(folded)), price, name)
        if found[:2] > best[:2]:
            best = found
    return best[2][:80]


def is_stay(folded: str) -> bool:
    """A room booked for some nights, with its day in and its day out."""
    return bool(STAY.search(folded) and CHECK_IN.search(folded))


def is_ticket(folded: str, ex: Extraction) -> bool:
    return ex.kind in (M.RECEIPT, M.INVOICE, M.OTHER) and bool(TICKET.search(folded)) and not DURABLE.search(folded)


def lasts(folded: str, ex: Extraction) -> Optional[bool]:
    """Whether what was bought is a thing with a guarantee. None: the paper does not say."""
    if DURABLE.search(folded):
        return None if WORK.search(folded) else True        # a washing machine that was repaired was not bought
    if TICKET.search(folded) or CONSUMED_SHOP.search(fold(ex.issuer.name or "")) or CONSUMED.search(folded):
        return False
    return None
