"""The letter a paper asks for: what is offered, what it says, its files, and marking it sent (and back)."""

from __future__ import annotations

import io
import zipfile

import pypdfium2
import pytest

from kafka_hoard import model as M
from kafka_hoard.errors import KafkaError

ME = {"me.name": "Marina Soler Vidal", "me.id": "00000000T", "me.address": "C/ del Olivar, 14, 3.º B\n46920 Valmora"}


@pytest.fixture
def svc(client):
    client.svc.set_settings(ME)
    return client.svc


def policy(svc, **kw):
    doc = svc.store.create_document(**{**dict(title="Mutua Alborada, Seguro, HG-1", kind=M.INSURANCE, issuer="Mutua Alborada", issuer_key="alborada", ref="HG-1", state=M.OK, amount=312.4, currency="EUR",
                                              facts={"extracted": [{"field": "date:renewal", "value": "2027-02-20"}]}), **kw})
    svc.store.set_pages(doc["id"], doc["title"], doc["issuer"], ["Póliza HG-1. Fecha de renovación: 20/02/2027"])
    cancel = svc.store.create_deadline(doc_id=doc["id"], kind=M.CANCEL_BY, title="Último día para cancelar", date="2027-01-20", recurring="yearly")
    renewal = svc.store.create_deadline(doc_id=doc["id"], kind=M.RENEWAL, title="Renovación", date="2027-02-20", recurring="yearly")
    return doc, cancel, renewal


def text_of(data: bytes) -> str:
    pdf = pypdfium2.PdfDocument(data)
    return "\n".join(page.get_textpage().get_text_range() for page in pdf)


def test_the_likeliest_letter_comes_first_and_says_what_the_paper_knows(svc):
    doc, cancel, _ = policy(svc)
    assert [k["kind"] for k in svc.letters.options(deadline_id=cancel["id"])["kinds"]] == ["no_renewal", "complaint"]
    x = svc.letters.prepare(deadline_id=cancel["id"])
    assert x["subject"] == "No renovación de la póliza HG-1" and x["to_name"] == "Mutua Alborada" and x["place"] == "Valmora"
    assert "20 de febrero de 2027" in x["body"] and "artículo 22 de la Ley 50/1980" in x["body"]
    assert x["missing"] == [] and [a["id"] for a in x["attachments"]] == [doc["id"]] and x["due"] == "2027-01-20"


def test_reasons_add_and_remove_only_their_own_paragraph(svc):
    fine = svc.store.create_document(title="Multa", kind=M.FINE, issuer="Ayuntamiento de Valmora", ref="88/26", state=M.OK, facts={"extracted": [{"field": "date:notified", "value": "2026-12-15"}]})
    x = svc.letters.prepare(doc_id=fine["id"], reasons=["evidence"])
    assert x["kind"] == "allegations" and "15 de diciembre de 2026" in x["body"] and "copia completa del expediente" in x["body"]
    x = svc.letters.update(x["id"], {"reasons": ["not_driver"]})
    assert "copia completa" not in x["body"] and "Yo no conducía" in x["body"] and len(x["missing"]) == 1
    assert x["body"].endswith("se archive el expediente.")                      # the request stays last
    mine = x["body"].replace("Yo no conducía el vehículo", "El coche no lo llevaba yo")
    svc.letters.update(x["id"], {"body": mine})
    assert "El coche no lo llevaba yo" in svc.letters.update(x["id"], {"reasons": []})["body"]        # rewritten by hand: kept


def test_a_rent_and_a_purchase_get_their_own_law(svc):
    rent = svc.store.create_document(title="Alquiler", kind=M.CONTRACT, issuer="Inmuebles Tejada", state=M.OK, issue_date="2024-03-01")
    svc.store.set_pages(rent["id"], "Alquiler", "", ["Contrato de arrendamiento de vivienda"])
    assert "Ley 29/1994" in svc.letters.prepare(doc_id=rent["id"])["body"]
    bought = svc.store.create_document(title="Lavadora", kind=M.INVOICE, issuer="Electrohogar", state=M.OK, item="Lavadora", ref="F1", facts={"extracted": [{"field": "date:delivery", "value": "2025-01-10"}]})
    x = svc.letters.prepare(doc_id=bought["id"])
    assert x["kind"] == "warranty" and "tres años" in x["body"] and "qué falla y desde cuándo" in x["missing"][0]


def test_the_files_say_the_same_and_the_papers_can_go_behind(svc, client):
    doc, cancel, _ = policy(svc)
    x = svc.letters.prepare(deadline_id=cancel["id"])
    svc.letters.update(x["id"], {"to_address": "Avenida del Puerto, 3\n46001 Valmora", "body": x["body"] + "\n\n" + "Añado más: «ñandú», 1.284,50 €. " * 90})
    data = client.get(f"/api/letters/{x['id']}/file.pdf").content
    text = text_of(data).replace("\r\n", " ").replace("\n", " ")
    assert "Marina Soler Vidal" in text and "«ñandú», 1.284,50 €" in text and "Avenida del Puerto, 3" in text and "1. Mutua Alborada" in text
    assert len(pypdfium2.PdfDocument(data)) > 1
    word = zipfile.ZipFile(io.BytesIO(client.get(f"/api/letters/{x['id']}/file.docx").content)).read("word/document.xml").decode()
    assert "ñandú" in word and "No renovación de la póliza HG-1" in word
    blank = pypdfium2.PdfDocument.new()
    blank.new_page(300, 300)
    buf = io.BytesIO()
    blank.save(buf)
    filed = svc.engine.ingest_bytes(buf.getvalue(), "recibo.pdf", quiet=True)["document"]
    svc.letters.update(x["id"], {"attachments": [filed["id"]]})
    assert len(pypdfium2.PdfDocument(svc.letters.pdf(x["id"], attachments=True))) == len(pypdfium2.PdfDocument(svc.letters.pdf(x["id"]))) + 1


def test_sent_files_it_closes_its_deadlines_and_waits_for_the_answer_and_back(svc):
    doc, cancel, renewal = policy(svc)
    x = svc.letters.prepare(deadline_id=cancel["id"])
    x = svc.letters.sent(x["id"], on="2026-12-22", channel="burofax")
    filed = svc.store.document(x["result"]["filed"])
    assert x["state"] == "sent" and filed["tags"] == ["escrito"] and filed["pages"] == 1 and filed["title"].startswith("Escrito: ")
    assert svc.store.deadline(cancel["id"])["state"] == M.DONE and svc.store.deadline(renewal["id"])["state"] == M.DISMISSED
    assert svc.store.deadline(x["result"]["reply"])["date"] == "2027-01-06"
    with pytest.raises(KafkaError):
        svc.letters.update(x["id"], {"body": "otro"})
    copy = svc.files.path_of(filed["file_sha"], "pdf")
    assert copy.is_file()
    back = svc.letters.reopen(x["id"])
    assert not copy.exists()
    assert back["state"] == "draft" and svc.store.find_document(filed["id"]) is None and svc.store.find_deadline(x["result"]["reply"]) is None
    was = svc.store.deadline(cancel["id"])
    assert (was["state"], was["recurring"], was["date"]) == (M.OPEN, "yearly", "2027-01-20") and svc.store.deadline(renewal["id"])["state"] == M.OPEN


def test_a_subject_with_line_breaks_is_a_file_name_all_the_same(svc):
    doc, *_ = policy(svc)
    x = svc.letters.prepare(doc_id=doc["id"], kind="complaint")
    svc.letters.update(x["id"], {"subject": "Reclamación\nsegunda línea"})
    assert svc.letters.export(x["id"])["path"].endswith("Reclamación segunda línea.pdf")


def test_a_letter_with_gaps_is_not_sent(svc):
    bought = svc.store.create_document(title="Lavadora", kind=M.INVOICE, issuer="Electrohogar", state=M.OK)
    x = svc.letters.prepare(doc_id=bought["id"])
    with pytest.raises(KafkaError) as e:
        svc.letters.sent(x["id"])
    assert "gaps" in str(e.value)


def test_who_signs_is_guessed_from_the_address_the_papers_share(client):
    svc = client.svc
    for n, issuer in enumerate(("Luz del Llano", "Mutua Alborada", "Clínica Aroa")):
        d = svc.store.create_document(title=issuer, kind=M.BILL, issuer=issuer, issuer_key=str(n), state=M.OK)
        svc.store.set_pages(d["id"], issuer, issuer, [f"{issuer}\nCalle Mayor, {n}\n0800{n} Otra\nMarina Soler Vidal\nC/ del Olivar, 14, 3.º B\n46920 Valmora\nFactura"])
    me = svc.letters.sender()
    assert me["guessed"] and me["name"] == "Marina Soler Vidal" and me["address"] == "C/ del Olivar, 14, 3.º B\n46920 Valmora"


def test_an_assistant_rewrites_the_text_as_a_proposal(svc, agent):
    _, cancel, _ = policy(svc)
    x = svc.letters.prepare(deadline_id=cancel["id"])
    uri = f"hoard://kafka/letter/{x['id']}"
    made = agent("proposal_open", {"uri": uri, "request": "más corto"})
    pid = made["proposal"]["id"] if "proposal" in made else made["id"]
    agent("proposal_add", {"proposal": pid, "changes": [{"op": "set", "path": "subject", "after": "No renovación, póliza HG-1"}]})
    assert svc.letters.get(x["id"])["subject"] == "No renovación de la póliza HG-1"            # nothing changes until it is kept
