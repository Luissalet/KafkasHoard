"""The papers of an invented person who is moving house: the card, the contract to sign, the owners' meeting, the reminder of an invoice."""

from datetime import date

import docs
from conftest import tool
from helpers import by_key, run
from kafka_hoard import model as M
from pdfmaker import make_pdf

CARD = "DOCUMENTO NACIONAL DE IDENTIDAD\nAPELLIDOS\nSOLER BAEZA\nNOMBRE\nMARINA\nNACIMIENTO\n17 08 1988\nVALIDEZ\n03 04 2027\nDNI\n00000000T\n"
LEASE = """CONTRATO DE ARRENDAMIENTO DE VIVIENDA
En Valdemar, a 14 de enero de 2027.
Arrendador: Inmuebles Tejada, S.L., CIF B00000000. Arrendataria: doña Marina Soler Baeza.
Primera. Objeto. Vivienda en la calle de la Barca, 7, 2.º A, Valdemar.
Segunda. Duración. Un año, desde el 1 de febrero de 2027, prorrogable hasta cinco años. La entrega de llaves será el 1 de febrero de 2027.
Tercera. Renta. 820,00 € al mes, que se pagarán por transferencia dentro de los cinco primeros días de cada mes.
Cuarta. Fianza. Una mensualidad, 820,00 €, que se entrega a la firma.
"""
MEETING = """Comunidad de propietarios
Calle del Olivar, 14 - Valdemar
CONVOCATORIA DE JUNTA EXTRAORDINARIA
Día: 27 de enero de 2027. Hora: 19:00, segunda convocatoria.
Lugar: portal del edificio.
Orden del día:
1. Reparación de la cubierta.
2. Derrama de 135,00 euros por vivienda, a pagar antes del
    15 de febrero de 2027 en la cuenta de la comunidad.
"""


def test_a_card_read_from_a_photo_says_whose_it_is_and_when_it_expires():
    ex = run(CARD)
    d = by_key(ex)["expiry"]
    assert (ex.kind, ex.title, ex.issuer.name) == (M.IDENTITY, "DNI de Marina Soler Baeza", "Dirección General de la Policía")
    assert d.date == date(2027, 4, 3) and ex.period_to == "2027-04-03"


def test_a_contract_to_sign_leaves_its_days():
    ex = run(LEASE)
    d = by_key(ex)
    assert {k: (v.kind, v.date, v.amount) for k, v in d.items()} == {
        "signing": (M.CUSTOM, date(2027, 1, 14), None), "deposit": (M.PAYMENT, date(2027, 1, 14), 820.0), "keys": (M.CUSTOM, date(2027, 2, 1), None),
        "rent": (M.PAYMENT, date(2027, 2, 5), 820.0), "renewal": (M.RENEWAL, date(2028, 1, 31), None)}
    assert d["rent"].recurring == "monthly" and d["signing"].title == "Firmar el contrato con Inmuebles Tejada S.L."


def test_the_rent_of_a_contract_that_has_been_running_is_not_news():
    ex = run(LEASE.replace("14 de enero de 2027", "14 de enero de 2023").replace("1 de febrero de 2027", "1 de febrero de 2023"))
    assert not {"rent", "deposit", "keys", "signing"} & set(by_key(ex))


def test_a_meeting_is_a_day_with_its_hour_and_the_levy_its_payment():
    ex = run(MEETING)
    d = by_key(ex)
    assert ex.issuer.name == "Comunidad de propietarios Calle del Olivar, 14" and ex.title == "Junta extraordinaria: Comunidad de propietarios Calle del Olivar, 14"
    assert (d["event"].date, d["event"].title.endswith(", 19:00")) == (date(2027, 1, 27), True)
    assert (d["payment"].date, d["payment"].amount) == (date(2027, 2, 15), 135.0)


def test_correcting_the_expiry_of_a_card_by_hand_moves_its_deadline(svc):
    doc = svc.engine.ingest_text("dni", CARD.replace("VALIDEZ\n03 04 2027\n", ""), quiet=True)["document"]
    assert svc.store.doc_deadlines(doc["id"]) == []
    svc.engine.update_document(doc["id"], {"period_to": "2027-04-03"})
    [d] = svc.store.doc_deadlines(doc["id"])
    assert (d["kind"], d["date"]) == (M.EXPIRY, "2027-04-03")


def test_a_deadline_that_comes_from_a_paper_here_is_of_that_paper(svc):
    doc = svc.engine.ingest_text("dni", CARD, quiet=True)["document"]
    made = tool(svc, "deadline_add", title="Renovar el DNI", date="2027-02-26", source_ref=f"hoard://kafka/document/{doc['id']}", reason="Lo ha pedido")
    assert svc.store.deadline(made["deadline_id"])["doc_id"] == doc["id"]


def test_a_reminder_with_the_same_invoice_has_nothing_to_decide(svc):
    cache = svc.config.mail_cache_dir
    cache.mkdir(parents=True, exist_ok=True)

    def message(mid, data):
        path = cache / "same-content.pdf"          # the helper names the files by what they hold
        path.write_bytes(data)
        return {"message_id": mid, "subject": "Recordatorio: factura F-2026/0918", "text": "Te reenvío la factura F-2026/0918 por si se te pasó. Son 145,20 euros, antes del 10 de enero.",
                "from_name": "Imprenta Dosmares", "from_address": "administracion@imprentadosmares.example", "ts": docs.T0 - 3600,
                "attachments": [{"name": "F-2026-0918 (copia).pdf", "path": str(path), "size": len(data), "type": "application/pdf"}]}
    invoice = make_pdf("Imprenta Dosmares\nFactura F-2026/0918. Fecha: 11 de diciembre de 2026\nTOTAL 145,20 €\nTransferencia antes del 10 de enero de 2027.")
    out = svc.engine.ingest_messages([message("m1", invoice), message("m2", invoice)])
    assert (out["docs"], out["maybe"], out["documents_created"]) == (2, 0, 1)
    assert {(m["kind"], m["state"], tuple(m["doc_ids"])) for m in svc.store.mails(limit=10)} == {("doc", "filed", tuple(out["documents"]))}
    assert not (cache / "same-content.pdf").exists()
