"""What Kafka gives to and takes from any other app: things, previews, exports and the tools of the manifest."""

import json

import pytest

from kafka_hoard.extract.amounts import choose_amount
from kafka_hoard.extract.issuers import detect_issuer
from kafka_hoard.hoard_link import fam_materials as fm
from kafka_hoard.hoard_link.text import fold

BILL = ("Luz del Llano Energía, S.A.\nCIF A12345674\nFactura de electricidad\nFactura n.º LL-1187\nFecha de emisión: 02/09/2026\n"
        "Fecha de vencimiento: 28/12/2099\nTotal a pagar: 83,12 €\n")


@pytest.fixture
def filed(client, agent):
    made = agent("doc_add_text", {"title": "Factura de la luz", "text": BILL})["documents"][0]
    return made["id"]


def get(client, path, **params):
    return client.get(path, params=params, headers=client.bearer)


def test_a_paper_is_listed_previewed_and_exported_as_what_it_is(client, filed):
    uri = f"hoard://kafka/document/{filed}"
    row = get(client, "/api/family/things", uri=uri).json()["things"][0]
    assert row["type"] == "document" and "83,12" in row["summary"]
    assert {"text/markdown", "expense/json", "deadline/ics"} <= set(row["formats"])
    blocks = get(client, "/api/family/things/preview", uri=uri).json()["blocks"]
    assert "Total a pagar" in next(b for b in blocks if b["as"] == "text")["text"]
    expense = get(client, "/api/family/material", uri=uri, type="expense/json").json()["json"]
    assert (expense["amount"], expense["due"], expense["document"]["uri"]) == (83.12, "2099-12-28", uri)
    assert "DTSTART;VALUE=DATE:20991228" in get(client, "/api/family/material", uri=uri, type="deadline/ics").json()["text"]
    assert get(client, "/api/family/material", uri=uri, type="document/pdf").status_code in (404, 406)


def test_the_revision_changes_with_the_paper_and_not_with_its_reading(client, agent, filed):
    uri = f"hoard://kafka/document/{filed}"
    first = get(client, "/api/family/things", uri=uri).json()["things"][0]["revision"]
    agent("doc_reprocess", {"doc": filed})
    assert get(client, "/api/family/things", uri=uri).json()["things"][0]["revision"] == first
    agent("doc_update", {"doc": filed, "amount": 84})
    assert get(client, "/api/family/things", uri=uri).json()["things"][0]["revision"] != first


def test_a_new_reading_does_not_bring_a_paper_to_today_and_a_correction_does(client, agent, clock, filed):
    row = lambda kind: get(client, "/api/family/things", kind=kind).json()["things"][0]  # noqa: E731
    paper, due = row("document"), row("deadline")
    assert paper["touched"] == paper["created"] and due["touched"] == due["created"]
    clock.advance(40 * 86400)
    agent("doc_reprocess", {"doc": filed})
    client.svc.store.update_document(filed, notes="leída otra vez")
    again = row("document")
    assert again["updated"] > paper["updated"] and again["touched"] == paper["touched"] and row("deadline")["touched"] == due["touched"]
    clock.advance(86400)
    agent("doc_update", {"doc": filed, "issuer": "Luz del Llano"})
    assert row("document")["touched"] > again["touched"]
    agent("deadline_update", {"deadline": due["uri"].rsplit("/", 1)[-1], "snooze_days": 3})
    assert row("deadline")["touched"] > due["touched"]


def test_search_finds_a_paper_by_what_it_says(client, filed):
    assert get(client, "/api/family/things", q="electricidad", kind="document").json()["things"][0]["uri"].endswith(filed)


def test_deadlines_come_from_a_calendar_and_from_another_app_once(client, agent, tmp_path):
    ics = tmp_path / "a.ics"
    ics.write_text("BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:a1\nSUMMARY:Revisión\nDTSTART;VALUE=DATE:20990112\nEND:VEVENT\nEND:VCALENDAR\n", encoding="utf-8")
    first = agent("deadlines_import", {"path": str(ics)})["deadlines"][0]
    again = agent("deadlines_import", {"path": str(ics)})["deadlines"][0]
    assert (first["date"], first["action"], again["id"], again["action"]) == ("2099-01-12", "created", first["id"], "updated")
    task = tmp_path / "t.json"
    task.write_text(json.dumps({"title": "Entregar", "due": "2099-02-01", "uri": "hoard://atlas/task/9"}), encoding="utf-8")
    made = agent("deadlines_import", {"path": str(task)})["deadlines"][0]
    row = agent("deadline_get", {"deadline": made["id"]})
    assert "hoard://atlas/task/9" in json.dumps(row)


def test_the_manifest_declares_tools_that_exist():
    import pathlib

    from kafka_hoard.agent_tools import tool_catalog
    manifest = json.loads((pathlib.Path(__file__).parent.parent / "faustus-plugin.json").read_text(encoding="utf-8"))
    declared = fm.read_declaration(manifest)
    assert not declared["errors"] and not declared["warnings"]
    assert not fm.check_tools(declared, tool_catalog())


def test_the_premium_is_the_amount_of_a_policy_and_not_what_it_covers():
    text = ("312,40 €\nMutua Alborada\nMarina Soler\nC/ del Olivar, 14\nAviso de renovación del seguro\nPrima anual\nFecha de renovación: 20/02/2027\n"
            "Continente 118.000,00 €\nResponsabilidad civil 300.000,00 €\nFranquicia por daños: 150,00 €\n")
    assert choose_amount(fold(text), text)[0].value == 312.4
    assert detect_issuer(text, fold(text)).name == "Mutua Alborada"
    addressed = "Marina Soler Vidal\nC/ del Olivar, 14\n46920 Valmora\nLe escribimos por su contrato.\n"
    assert detect_issuer(addressed, fold(addressed)).name == ""


def test_a_question_in_ones_own_words_finds_its_papers(client, agent, filed):
    made = agent("kafka_dossier", {"question": "¿Cuánto me cuesta la electricidad y cuándo toca pagarla?"})
    assert [s["doc_id"] for s in made["status"]["sources"]] == [filed]


def test_a_long_calendar_is_read_whole_or_says_how_much_was_left(client, agent, monkeypatch):
    items = [{"title": f"Cita {n}", "date": "2027-03-01", "id": f"c{n}"} for n in range(260)]
    out = agent("deadlines_import", {"items": items})
    assert "left_out" not in out and client.svc.store.db.one("SELECT COUNT(*) FROM deadlines")[0] == 260
    from kafka_hoard import engine
    monkeypatch.setattr(engine, "IMPORT_AT_ONCE", 5)
    assert agent("deadlines_import", {"items": items[:7]})["left_out"] == 2
