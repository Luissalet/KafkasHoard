"""What was bought decides: a thing that lasts has its guarantee, a coffee has none, and a ticket leaves the day it is for."""

import os
from datetime import date

import pytest
from conftest import tool
from helpers import by_key, run
from kafka_hoard import model as M

TODAY = date(2026, 12, 22)
LASTS = {
    "Lavadora Norda 8 kg": "Electro Valdemar\nFactura 2026-551\nFecha: 10/12/2026\nLavadora Norda 8 kg 389,00 €\nEntrega: 14/12/2026\nTOTAL 389,00 €",
    "Auriculares inalámbricos XR": "Bazar Oriente\nTicket 771\n12/12/2026\nPilas AA 3,10\nAuriculares inalámbricos XR 49,90\nTOTAL 53,00 €",
    "Butaca relax gris": "Muebles Plaza\nTicket 4\n12/12/2026\nButaca relax gris 199,00\nTOTAL 199,00 €",
    "Caña de pescar 3 m": "Deportes Costa\nTicket 5\n12/12/2026\nCaña de pescar 3 m 39,00\nTOTAL 39,00 €",
    "Cafetera italiana 6 tazas": "Hogar Plaza\nTicket 90\n12/12/2026\nCafetera italiana 6 tazas 24,90\nMantel 12,00\nTOTAL 36,90 €",
}
USED_UP = {
    "feria": "Feria del Libro Antiguo\nEntrada general\nTicket n.º 004512\nFecha: 5 de diciembre de 2026\n1 x Entrada adulto 6,00 €\nTotal 6,00 €",
    "café": "Café La Estación\nFactura simplificada T-1192\n12/12/2026 09:41\n2 Café con leche 3,20\nTOTAL 3,20 €",
    "comida": "El Muelle\nTicket 5521\nMesa 7  Comensales 3\n14/12/2026 14:52\nMenú del día 3 x 14,50 43,50\nTOTAL 43,50 €",
    "gasolina": "Gasolinera Sur\nFactura simplificada\n18/12/2026\nGasóleo A 32,10 L x 1,480 47,51\nTOTAL 47,51 €",
    "compra": "Supermercado Plaza\nFactura simplificada 2201\n19/12/2026\nLeche entera 1L 0,95\nPan 1,10\nTOTAL 2,05 €",
    "corte": "Peluquería Nácar\nTicket 339\n11/12/2026\nCorte y secado 24,00\nTOTAL 24,00 €",
    "reparación": "Talleres Norte\nFactura 88\nFecha: 12/12/2026\nReparación lavadora, mano de obra 60,00\nTOTAL 60,00 €",
}


@pytest.mark.parametrize("thing", LASTS)
def test_a_thing_has_its_guarantee_from_its_own_day_and_with_its_name(thing):
    d = by_key(run(LASTS[thing], today=TODAY, received=date(2026, 12, 20)))["warranty"]
    assert d.title == f"Fin de la garantía de {thing}"
    assert d.date == (date(2029, 12, 14) if "Lavadora" in thing else date(2029, 12, 12)), "the day of the till, not the day it reached Kafka"


@pytest.mark.parametrize("what", USED_UP)
def test_what_is_used_up_has_none(what):
    assert "warranty" not in by_key(run(USED_UP[what], today=TODAY, received=date(2026, 12, 20)))


def test_a_guarantee_the_paper_or_the_person_states_counts_always():
    text = USED_UP["reparación"] + "\nGarantía de 6 meses."
    assert by_key(run(text, today=TODAY))["warranty"].date == date(2027, 6, 12)
    assert by_key(run(USED_UP["corte"], today=TODAY, warranty_months=12))["warranty"].date == date(2027, 12, 11)


TICKETS = {
    "tren": ("Ferrocarriles de Levante\nBillete de tren\nLocalizador XK2P9Q\nSalida Valdemar 08:15 Llegada Puerto 10:40\nFecha del viaje: 22/01/2027\nFecha de compra 15/12/2026\nTotal 28,40 €",
             date(2027, 1, 22), "Viaje de Valdemar a Puerto, 8:15"),
    "avión": ("Aerolínea Sur\nTarjeta de embarque\nVuelo AS 2210\nORIGEN: VALDEMAR\nDESTINO: LISBOA\nFecha: 14/02/2027\nHora de salida 07:05\nAsiento 14C", date(2027, 2, 14), "Viaje de Valdemar a Lisboa, 7:05"),
    "concierto": ("Entradas Costa\nConfirmación de pedido 88120\nConcierto: Orquesta del Puerto\nFecha del evento: 20 de febrero de 2027, 20:30 h\nFila 7 Asiento 12\nFecha de compra: 10/12/2026\nTotal 32,00 €",
                  date(2027, 2, 20), "Orquesta del Puerto, 20:30"),
    "cine": ("Cines Puerto\nEntrada\nPelícula: La marea\nSesión: 27/12/2026 19:15\nSala 4 Fila 8 Butaca 11\nTotal 7,50 €", date(2026, 12, 27), "La marea, 19:15"),
}


@pytest.mark.parametrize("which", TICKETS)
def test_a_ticket_leaves_the_day_it_is_for(which):
    text, day, title = TICKETS[which]
    ex = run(text, today=TODAY)
    [d] = ex.deadlines
    assert (d.key, d.date, d.title, d.remind) == ("event", day, title, [7, 1])
    assert ex.kind == M.RECEIPT and ex.title == title.rsplit(",", 1)[0] and ex.issue_date < "2026-12-23"
    assert run(text, today=date(2027, 3, 1)).deadlines == [], "a trip already made is no news"


def test_a_room_leaves_the_day_it_is_taken():
    ex = run("Hotel Mirador\nConfirmación de reserva 99812\nHabitación doble\nEntrada: 20/01/2027 a partir de las 14:00\nSalida: 22/01/2027\n2 noches\nTotal 164,00 €", today=TODAY)
    [d] = ex.deadlines
    assert (d.date, d.title) == (date(2027, 1, 20), "Estancia en Hotel Mirador, 14:00")


def test_papers_filed_before_lose_the_guarantee_of_a_coffee_once(svc):
    cafe = svc.engine.ingest_text("cafe", USED_UP["café"].replace("12/12/2026", "02/09/2026"), quiet=True)["document"]
    till = svc.engine.ingest_text("bazar", LASTS["Auriculares inalámbricos XR"].replace("12/12/2026", "02/09/2026"), quiet=True)["document"]
    [good] = svc.store.doc_deadlines(till["id"])
    svc.store.update_deadline(good["id"], date="2029-09-30", title="Fin de la garantía de Bazar Oriente")
    old = svc.store.create_deadline(doc_id=cafe["id"], kind=M.WARRANTY_END, title="Fin de la garantía de Café La Estación", date="2029-09-30", basis="", evidence="", confidence=60,
                                    state=M.OPEN, remind=[60], notified=[], key="warranty", auto=True)
    svc.engine.housekeeping()
    gone, kept = svc.store.deadline(old["id"]), svc.store.deadline(good["id"])
    assert (gone["state"], gone["notes"]) == (M.DISMISSED, "No es una compra con garantía que apuntar.")
    assert (kept["state"], kept["date"], kept["title"]) == (M.OPEN, "2029-09-02", "Fin de la garantía de Auriculares inalámbricos XR")
    svc.store.update_deadline(old["id"], state=M.OPEN)
    svc.engine.housekeeping()
    assert svc.store.deadline(old["id"])["state"] == M.OPEN, "what the person brings back stays"


def test_a_scan_says_what_it_filed(svc, tmp_path):
    folder = tmp_path / "papeles"
    folder.mkdir()
    file = folder / "bazar.txt"
    file.write_text(LASTS["Auriculares inalámbricos XR"].replace("12/12/2026", "02/09/2026"), encoding="utf-8")
    os.utime(file, (svc.clock() - 60, svc.clock() - 60))
    svc.engine.add_folder(str(folder))
    out = tool(svc, "folder_scan")
    [paper] = out["filed"]
    assert paper["id"] == out["documents"][0] and paper["amount"] == 53.0
    assert paper["deadlines"] == [{"title": "Fin de la garantía de Auriculares inalámbricos XR", "date": "2029-09-02", "amount": 53.0}]
    assert "filed" not in tool(svc, "folder_scan"), "nothing new, nothing to say"
