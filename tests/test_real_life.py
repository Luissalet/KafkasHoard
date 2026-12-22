"""What a year of real mail does to the reader, told again with invented papers: figures that are no amount, small print, returns, parcels."""

from datetime import date

import pytest
from helpers import by_key, run
from kafka_hoard import model as M

TODAY, CAME = date(2026, 12, 22), date(2026, 12, 21)
CLAUSES = "La entidad podrá modificar estas condiciones. El titular dispone de un año para reclamar. " * 260


def read(text, **kw):
    return run(text, today=TODAY, received=CAME, **kw)


@pytest.mark.parametrize("text, amount", [
    ("Mascotas Sol\nTicket 12\n12/12/2026\nPienso gato 10 kg 42,50\nTotal artículos: 1\nTOTAL (Imp. incl.): 42,50 €\nPuntos obtenidos: 0,80", 42.5),
    ("Electro Valdemar\nFactura E-1\nFecha: 08/12/2026\nTotal 83,40 EUR\nPago inicial 83,40 EUR\nImporte a pagar 0,00 EUR", 83.4),
    ("Imprenta Dosmares\nFactura F-9\nCapital social: 2.345.678,00 €\nBase imponible 100,00\nTotal factura 121,00 €", 121.0),
    ("Banco del Llano\nContrato de cuenta\nImporte del ejercicio 2025\nFecha: 01/12/2026", None),
    ("Banco del Llano\nInforme anual\nLa emisión consta de\n4.321.765 €\ny se inscribió el 01/12/2026", None)])
def test_a_figure_is_an_amount_only_when_the_paper_says_so(text, amount):
    assert read(text).amount == amount


def test_a_word_on_page_forty_does_not_decide_what_a_long_paper_is():
    ex = read("Banco del Llano\nContrato de cuenta corriente\n" + CLAUSES + "\nseguridad social, tesorería general, expediente, administración, expediente\nImporte total 4.321.765 €\n" + CLAUSES)
    assert ex.kind != M.OFFICIAL and ex.amount is None and ex.deadlines == []


def test_the_small_print_of_a_shop_is_no_guarantee():
    ex = read("Condiciones generales de venta\nElectro Valdemar, S.L.\n" + "La garantía legal cubre el periodo de garantía. Número de serie. Un importe máximo de 250 000 euros. " * 90 + "\n3 de agosto de 2026")
    assert (ex.kind, ex.amount, ex.deadlines) == (M.OTHER, None, [])


def test_an_invoice_with_nothing_left_to_pay_asks_for_nothing():
    text = "Redes del Sur\nInvoice AV-1\nDate issued 29.12.2026\nDue date 29.12.2026\nTotal for payment: 642.00 EUR\nRemaining due: {} EUR"
    assert "payment" not in by_key(read(text.format("0.00"))) and "payment" in by_key(read(text.format("642.00")))


@pytest.mark.parametrize("lines, thing", [
    ("Art/ EA # 50617\nBANQUETA pr 240 gris\n41,20 0\n-----\nTotal 41,20\nMASTER 41,20 EUR", "BANQUETA pr 240 gris"),
    ("1 21,00% 83,40 EUR\n9000417 Mando inalámbrico Lumo\n1 21,00% 83,40 EUR 83,40 EUR\nTotal 83,40 EUR", "Mando inalámbrico Lumo"),
    ("QRT80451 1 52,10 € 50,88 €\nTOTAL TICKET (Imp. Incl.) 52,10 €", None), ("Vela perfumada\n4,10 0\nCaja rosa\n8,20 0\nTotal 31,60", None),
    ("# Baraja del Puerto,\nCaja con 5 sobres de\ncartas, +6 años\n1 21,00 36,50 30,17 36,50\nTOTAL FACTURA 36,50", None)])
def test_a_guarantee_has_the_name_of_a_thing_or_is_not_noted(lines, thing):
    d = by_key(read(f"Hogar Plaza\nTicket 9\n12/12/2026\n{lines}")).get("warranty")
    assert (d and d.title) == (thing and f"Fin de la garantía de {thing}")


BUY = "Hogar Plaza\nFactura {n}\nFecha: {day}\nTelevisor Norda 43\n1 21,00 {s}361,00 {s}298,35 {s}361,00\nTOTAL FACTURA {s}361,00"


def test_a_purchase_that_is_returned_loses_its_guarantee(svc):
    kept = svc.engine.ingest_text("compra", BUY.format(n="A-1", day="10/09/2026", s=""), quiet=True)["document"]
    assert [t["state"] for t in svc.store.doc_deadlines(kept["id"])] == [M.OPEN]
    back = svc.engine.ingest_text("abono", BUY.format(n="R-1", day="20/09/2026", s="-"), quiet=True)["document"]
    [gone] = svc.store.doc_deadlines(kept["id"])
    assert (gone["state"], gone["notes"], svc.store.doc_deadlines(back["id"])) == (M.DISMISSED, "La compra se devolvió.", [])


@pytest.mark.parametrize("name, price, noted", [("Proyector Norda", 815.0, True), ("Cable de red 2 m", 5.9, False), ("Rápido Express", None, False), ("Bazar Oriente", 41.0, False),
                                                ("Noches de faro: edición ilustrada", 16.6, False), ("Lámpara de pie Lumo", None, True), ("Baraja de combate", 49.9, False)])
def test_a_parcel_leaves_a_guarantee_when_somebody_would_claim_it(svc, name, price, noted):
    doc = svc.store.create_document(title=name, item=name, kind=M.WARRANTY, issuer="Bazar Oriente", issuer_key="bazar oriente", source="phileas", source_ref=name, amount=price, issue_date="2026-09-21",
                                    state=M.OK, confidence=90, facts={"edited": [], "notes": [], "delivered": "2026-09-21"})
    svc.engine._refresh_phileas_doc(doc)
    assert bool(svc.store.doc_deadlines(doc["id"])) is noted
    svc.store.create_deadline(doc_id=doc["id"], kind=M.WARRANTY_END, title="Fin", date="2029-09-21", basis="", evidence="", confidence=90, state=M.OPEN, remind=[60], notified=[], key="warranty", auto=True)
    svc.engine.housekeeping()
    assert (M.OPEN in {t["state"] for t in svc.store.doc_deadlines(doc["id"])}) is noted


def test_the_receipt_that_came_with_the_invoice_closes_its_payment(svc):
    invoice = svc.engine.ingest_text("f", "Nube Norte Ltd\nInvoice number N-7\nDate of issue 11/09/2026\nDue date 02/10/2026\nAmount due $47.30", quiet=True)["document"]
    receipt = svc.engine.ingest_text("r", "Nube Norte Ltd\nReceipt\nInvoice number N-7\nReceipt date 11/09/2026\nAmount paid $47.30", quiet=True)["document"]
    [t] = svc.store.doc_deadlines(invoice["id"])
    svc.store.update_document(receipt["id"], state=M.ARCHIVED)
    facts = svc.store.document(invoice["id"])["facts"]
    svc.store.update_document(invoice["id"], facts={**facts, "copies": [receipt["id"]]})
    assert svc.engine.housekeeping()["paid"] == 1
    assert svc.store.deadline(t["id"])["state"] == M.DONE and "Pagado" in svc.store.deadline(t["id"])["notes"]


def test_closing_what_ledger_has_paid_is_proposed_once_and_not_done(client):
    svc = client.svc
    doc = svc.engine.ingest_text("f", "Imprenta Dosmares\nFactura F-8\nFecha: 16/09/2026\nVencimiento: 01/10/2026\nTotal factura 121,00 €", quiet=True)["document"]
    [t] = svc.store.doc_deadlines(doc["id"])
    svc.store.update_document(doc["id"], facts={**svc.store.document(doc["id"])["facts"], "ledger_tx": {"tx_id": "tx1", "ref": "hoard://ledger/tx/tx1", "date": "2026-09-30"}})
    assert (svc.engine.housekeeping()["proposed_paid"], svc.engine.housekeeping()["proposed_paid"]) == (1, 0)
    assert svc.store.deadline(t["id"])["state"] == M.OPEN
    [p] = client.app.state.proposals.list()["proposals"]
    client.app.state.proposals.decide(p["id"], keep="all")
    assert svc.store.deadline(t["id"])["state"] == M.DONE
