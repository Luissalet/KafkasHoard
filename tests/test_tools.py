"""Every tool of the catalogue through the agent bridge and the UI bridge."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import random
import re
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

import pytest

import docs
from conftest import build, tool
from kafka_hoard import agenda, model as M
from kafka_hoard.agent_tools import TOOLS, tool_catalog, uncapped
from kafka_hoard.workshop.printcraft import load_manifest
from kafka_hoard.hoard_link.agentkit import AppError
from kafka_hoard.hoard_link.ics import parse_ics


def test_document_list_pages_without_repeating_matching_documents(svc):
    for day in ("2026-03-04", "2026-03-03", "2026-03-02"):
        svc.store.create_document(title=f"Sample {day}", kind="invoice", issue_date=day)
    svc.store.create_document(title="Unrelated sample", kind="contract")
    first = tool(svc, "docs_list", kind="invoice", limit=2, offset=0)
    last = tool(svc, "docs_list", kind="invoice", limit=2, offset=first["next_offset"])
    assert [row["issue_date"] for row in first["documents"]] == ["2026-03-04", "2026-03-03"]
    assert [row["issue_date"] for row in last["documents"]] == ["2026-03-02"]
    assert first["previous_offset"] is None and last["next_offset"] is None and last["previous_offset"] == 0


def test_saved_deadline_search_reopens_its_current_status_filter(svc):
    a = tool(svc, "deadline_add", title="Sample inspection archived", date="2027-01-21")["deadline_id"]
    tool(svc, "deadline_add", title="Sample inspection pending", date="2027-01-22")
    tool(svc, "deadline_update", deadline=a, state="done")
    tool(svc, "search_preset_save", area="deadlines", name="Closed sample", parameters={"text": "Sample inspection", "filter": "done"})
    saved = tool(svc, "search_presets_list", area="deadlines")["searches"][0]
    found = tool(svc, "deadlines_list", **saved["parameters"])["deadlines"]
    assert [item["id"] for item in found] == [a]
    assert tool(svc, "search_presets_list", area="documents")["searches"] == []


def test_family_search_presets_keep_their_scope_and_are_listed_separately(svc, monkeypatch):
    observed = {}

    def recall(query, scope, **options):
        observed.update(query=query, scope=scope)
        return {"ok": True, "result": {"hits": []}}

    monkeypatch.setattr("kafka_hoard.engine.fam_know.recall", recall)
    tool(svc, "search_preset_save", area="documents", name="Sample notes", parameters={"q": "local terms"})
    saved = tool(svc, "search_preset_save", area="family", name="Sample notes", parameters={"q": "sample note", "sphere": "work"})
    assert tool(svc, "search_presets_list", area="family")["searches"] == [saved]
    tool(svc, "family_search", query=saved["parameters"]["q"], sphere=saved["parameters"]["sphere"])
    assert observed == {"query": "sample note", "scope": {"sphere": "work"}}


def test_search_preset_retains_filters_after_reopening_and_can_be_updated(svc, clock, fake_mail):
    args = {"area": "documents", "name": "Sample invoices", "parameters": {"q": "sample", "kind": "invoice", "year": "2026", "state": "ok"}}
    original = tool(svc, "search_preset_save", **args)
    restored = build(svc.config, clock, fake_mail)
    try:
        assert tool(restored, "search_presets_list", area="documents")["searches"] == [original]
        args["parameters"]["year"] = "2027"
        changed = tool(restored, "search_preset_save", **args)
        assert changed["id"] == original["id"] and changed["parameters"] == args["parameters"]
        tool(restored, "search_preset_remove", id=original["id"])
        assert tool(svc, "search_presets_list", area="documents")["searches"] == []
    finally:
        restored.stop()


def test_dossier_proofs_include_only_its_deadlines_and_keep_closed_occurrences(svc):
    dossier = tool(svc, "kafka_dossier_prepare", question="Sample display")["id"]
    doc = tool(svc, "doc_add_text", title="Sample receipt", text="The fictional sample payment was acknowledged.")["documents"][0]["id"]
    deadline = tool(svc, "kafka_dossier_add_deadline", dossier=dossier, title="Sample payment", due="2027-01-21")
    other = tool(svc, "deadline_add", title="Other sample payment", date="2027-01-22")["deadline_id"]
    tool(svc, "deadline_add_proof", deadline=other, doc=doc)
    tool(svc, "deadline_complete_with_proof", deadline=deadline["details"]["deadline"], doc=doc, occurrence="2027-01-21", page=2)
    proofs = tool(svc, "kafka_dossier_proofs", dossier=dossier)["proofs"]
    assert len(proofs) == 1
    assert proofs[0]["deadline"]["uri"] == deadline["result"]["uri"]
    assert proofs[0]["document"]["locator"] == "page:2" and proofs[0]["occurrence"] == "2027-01-21"


def test_dossier_package_keeps_proof_files_and_reuses_sources(svc):
    source = tool(svc, "doc_add_text", title="Sample notice", text="The fictional notice records the first request.")["documents"][0]["id"]
    proof_text = "The fictional acknowledgement arrived today."
    proof = tool(svc, "doc_add_text", title="Sample receipt", text=proof_text)["documents"][0]["id"]
    dossier = tool(svc, "kafka_dossier", question="Plan the sample response", doc_ids=[source])["id"]
    due = tool(svc, "deadline_add", title="Send the sample response", doc=source, date="2027-01-21")["deadline_id"]
    tool(svc, "deadline_add_proof", deadline=due, doc=source, page=1)
    tool(svc, "deadline_complete_with_proof", deadline=due, doc=proof, page=1, occurrence="2027-01-21")
    package = tool(svc, "kafka_dossier_package", dossier=dossier)
    path = parse_qs(urlsplit(package["download_url"]).query)["path"][0]
    with ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        documents = {item["document"]["title"]: item for item in manifest["proofs"]}
        assert documents["Sample notice"]["document"]["original"] == manifest["sources"][0]["original"]
        receipt = documents["Sample receipt"]
        assert receipt["occurrence"] == "2027-01-21" and receipt["document"]["locator"] == "page:1"
        assert archive.read(receipt["document"]["original"]) == proof_text.encode()
        assert len([name for name in archive.namelist() if "/originals/" in name]) == 1
        assert "Justificantes" in archive.read("index.md").decode()
    assert package["proofs"] == 2


def test_document_proof_backlinks_keep_each_occurrence(svc):
    doc = tool(svc, "doc_add_text", title="Sample receipt", text="The fictional payment was received.")["documents"][0]["id"]
    first = tool(svc, "deadline_add", title="Sample January payment", date="2027-01-21")["deadline_id"]
    second = tool(svc, "deadline_add", title="Sample February payment", date="2027-02-21")["deadline_id"]
    tool(svc, "deadline_add_proof", deadline=first, doc=doc)
    tool(svc, "deadline_add_proof", deadline=second, doc=doc, page=1)
    rows = tool(svc, "document_proof_deadlines", doc=doc)["deadlines"]
    assert [(row["deadline_id"], row["occurrence"], row["page"]) for row in rows] == [
        (second, "2027-02-21", 1), (first, "2027-01-21", 0),
    ]


def test_archived_family_original_becomes_proof_of_the_selected_occurrence(svc, monkeypatch):
    data = b"The fictional delivery was acknowledged."
    revision = "sha256:" + hashlib.sha256(data).hexdigest()
    uri = "hoard://atlas/file/sample"
    deadline = tool(svc, "deadline_add", title="Check sample delivery", date="2027-01-21")["deadline_id"]
    calls = []

    def file_revision(app, name, args):
        assert (app, name) == ("atlas", "atlas_file_revision")
        assert args == {"file_id": "sample", "revision": revision}
        return {"ok": True, "result": {"ref": {"uri": uri, "revision": revision}, "state": "available", "size_bytes": len(data)}}

    def download(asset):
        calls.append(asset.file.revision)
        return data, "sample-proof.txt"

    monkeypatch.setattr(svc.engine, "_fcall", file_revision)
    monkeypatch.setattr(svc.engine, "_revision_file", download)
    args = {"deadline": deadline, "uri": uri, "revision": revision, "occurrence": "2027-01-19", "page": 1}
    attached = tool(svc, "deadline_archive_proof", **args)
    assert tool(svc, "deadline_archive_proof", **args) == attached and calls == [revision]
    proof = tool(svc, "deadline_list_proofs", deadline=deadline)["proofs"][0]
    assert proof["occurrence"] == "2027-01-19" and proof["document"]["locator"] == "page:1"
    history = tool(svc, "family_delivery_history", uri=proof["document"]["uri"])["deliveries"]
    assert history[0]["request"]["origin"]["revision"] == revision


def test_completing_a_recurring_deadline_with_proof_advances_once(svc):
    doc = tool(svc, "doc_add_text", title="Sample receipt", text="The fictional payment was received.")["documents"][0]["id"]
    deadline = tool(svc, "deadline_add", title="Monthly sample", date="2027-01-21", recurring="monthly")["deadline_id"]
    args = {"deadline": deadline, "doc": doc, "occurrence": "2027-01-21", "page": 1}
    first = tool(svc, "deadline_complete_with_proof", **args)
    repeat = tool(svc, "deadline_complete_with_proof", **args)
    assert first["completed"] and not repeat["completed"]
    assert first["current"] == repeat["current"] == {"id": deadline, "state": "open", "date": "2027-02-21"}
    proofs = tool(svc, "deadline_list_proofs", deadline=deadline)["proofs"]
    assert len(proofs) == 1 and proofs[0]["occurrence"] == "2027-01-21"


def test_deadline_proof_keeps_the_date_and_the_exact_page(svc):
    source = tool(svc, "doc_add_text", title="Sample notice", text="The fictional notice has one requirement.")["documents"][0]["id"]
    proof = svc.store.create_document(title="Sample acknowledgement", source="manual", state="archived")["id"]
    svc.store.set_pages(proof, "Sample acknowledgement", "", ["Cover", "The notice was received."])
    deadline = tool(svc, "deadline_add", title="Acknowledge the sample notice", date="2027-01-21", doc=source)["deadline_id"]
    args = {"deadline": deadline, "doc": proof, "page": 2}
    receipt = tool(svc, "deadline_add_proof", **args)
    assert tool(svc, "deadline_add_proof", **args) == receipt
    assert svc.store.deadline(deadline)["doc_id"] == source
    proofs = tool(svc, "deadline_list_proofs", deadline=deadline)["proofs"]
    assert proofs == [{"title": "Sample acknowledgement", "occurrence": "2027-01-21", "document": receipt["document"]}]
    assert receipt["document"]["locator"] == "page:2"
    assert [item["id"] for item in tool(svc, "docs_list", text="Sample acknowledgement", include_archived=True)["documents"]] == [proof]


def test_dossier_package_carries_the_same_calendar_as_the_standalone_download(svc):
    dossier = tool(svc, "kafka_dossier_prepare", question="Plan the sample exhibition")["id"]
    tool(svc, "kafka_dossier_add_deadline", dossier=dossier, title="Sample display", due="2027-01-21")
    current = tool(svc, "kafka_dossier_calendar", dossier=dossier)["ics"]
    result = tool(svc, "kafka_dossier_package", dossier=dossier)
    path = parse_qs(urlsplit(result["download_url"]).query)["path"][0]
    with ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert archive.read(manifest["calendar"]).decode() == current
        assert "Calendario de plazos" in archive.read("index.md").decode()
    assert result["calendar_events"] == 1
    assert result["sha256"] == tool(svc, "kafka_dossier_package", dossier=dossier)["sha256"]


def test_cited_follow_up_keeps_its_dossier_and_exact_source(svc):
    dossier = tool(svc, "kafka_dossier_prepare", question="Plan the sample display")["id"]
    citation = {"source": {"uri": "hoard://sample/note/display", "revision": "sample", "locator": "page:2"},
                "excerpt": "The sample uses three boards."}
    args = {"title": "Check the sample note", "due": "2027-01-21", "citation": citation}
    local = tool(svc, "deadline_from_citation", **args)
    original_json = json.dumps(args, ensure_ascii=False, separators=(",", ":"))
    assert local["request_id"] == "kafka-citation-deadline-" + hashlib.sha256(original_json.encode()).hexdigest()
    attached = tool(svc, "deadline_from_citation", dossier=dossier, **args)
    assert attached != local
    assert [item["id"] for item in tool(svc, "kafka_dossier_deadlines", dossier=dossier)["deadlines"]] == [attached["details"]["deadline"]]
    record = tool(svc, "family_delivery_history", dossier=dossier)["deliveries"][0]
    assert record["request"]["payload"]["citations"] == [citation]


def test_dossier_calendar_download_keeps_current_dates_and_stable_links(client):
    dossier = tool(client.svc, "kafka_dossier_prepare", question="Plan the sample exhibition")["id"]
    first = tool(client.svc, "kafka_dossier_add_deadline", dossier=dossier, title="Sample display", due="2027-01-21")
    closed = tool(client.svc, "kafka_dossier_add_deadline", dossier=dossier, title="Sample proof", due="2027-01-20")
    tool(client.svc, "deadline_update", deadline=closed["details"]["deadline"], state="done")
    original = tool(client.svc, "kafka_dossier_calendar", dossier=dossier)["ics"]
    deadline_id = first["details"]["deadline"]
    tool(client.svc, "deadline_update", deadline=deadline_id, date="2027-01-25")
    response = client.get(f"/api/dossiers/{dossier}/calendar.ics")
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/calendar")
    assert response.text == tool(client.svc, "kafka_dossier_calendar", dossier=dossier)["ics"]
    events = parse_ics(response.text)
    assert len(events) == 1
    assert events[0]["start"] == "2027-01-25" and events[0]["all_day"]
    assert events[0]["uid"] == parse_ics(original)[0]["uid"] and events[0]["url"] == first["result"]["uri"]


def test_dossier_deadline_from_an_empty_dossier_joins_the_family_agenda(svc):
    dossier = tool(svc, "kafka_dossier_prepare", question="Prepare the fictional exhibition")["id"]
    args = {"dossier": dossier, "title": "Reserve the display stand", "due": "2027-01-21"}
    created = tool(svc, "kafka_dossier_add_deadline", **args)
    assert tool(svc, "kafka_dossier_add_deadline", **args) == created
    deadline_id = created["details"]["deadline"]
    deadlines = tool(svc, "kafka_dossier_deadlines", dossier=dossier)["deadlines"]
    assert [item["id"] for item in deadlines] == [deadline_id]
    items = agenda.items(svc, date(2027, 1, 21), date(2027, 1, 21))
    assert items[0]["id"] == f"kafka:deadline:{deadline_id}"
    receipt = tool(svc, "family_delivery_history", uri=created["result"]["uri"])["deliveries"][0]
    assert receipt["request"]["origin"]["uri"] == f"hoard://kafka/dossier/{dossier}"


def test_dossier_deadlines_unifies_sources_and_revised_agreements(svc):
    source = tool(svc, "doc_add_text", title="Sample inspection", text="The fictional inspection needs a written report.")["documents"][0]["id"]
    dossier = tool(svc, "kafka_dossier", question="Plan the sample inspection", doc_ids=[source])["id"]
    document_deadline = tool(svc, "deadline_add", title="File the sample report", date="2027-01-25", doc=source)["deadline_id"]
    tool(svc, "deadline_add", title="Unrelated sample", date="2027-01-20")
    for revision, due in (("1", "2027-01-22"), ("2", "2027-01-29")):
        agreement = tool(svc, "deadline_from_agreement", request_id=f"sample-{revision}", flow_id="sample",
                         project={"uri": "hoard://atlas/project/sample", "revision": "1"}, scope={"sphere": "work"},
                         origin={"uri": "hoard://sample/note/minutes", "revision": revision},
                         payload={"key": "inspect", "due": due, "dossier": {"uri": f"hoard://kafka/dossier/{dossier}", "revision": "1"},
                                  "agreement": {"excerpt": "Finish the sample inspection.",
                                                "source": {"uri": f"hoard://kafka/document/{source}", "revision": revision, "locator": "page:1"}}})
    agreed = agreement["result"]["uri"].rsplit("/", 1)[1]
    open_items = tool(svc, "kafka_dossier_deadlines", dossier=dossier)["deadlines"]
    assert [(item["id"], item["date"]) for item in open_items] == [(document_deadline, "2027-01-25"), (agreed, "2027-01-29")]
    assert open_items[1]["page"] == 1
    tool(svc, "deadline_update", deadline=document_deadline, state="done")
    assert [item["id"] for item in tool(svc, "kafka_dossier_deadlines", dossier=dossier)["deadlines"]] == [agreed]
    closed = tool(svc, "kafka_dossier_deadlines", dossier=dossier, include_closed=True)["deadlines"]
    assert closed[-1]["id"] == document_deadline and closed[-1]["state"] == "done"


def test_family_history_opens_the_exact_receipt(svc):
    source = {"uri": "hoard://sample/note/display", "revision": "sample", "locator": "page:2"}
    citation = {"source": source, "excerpt": "The sample uses three boards."}
    earlier = tool(svc, "deadline_from_citation", title="First sample", due="2027-01-22", citation=citation)
    tool(svc, "deadline_from_citation", title="Later sample", due="2027-01-29", citation=citation)
    history = tool(svc, "family_delivery_history", request_id=earlier["request_id"])["deliveries"]
    assert len(history) == 1 and history[0]["response"] == earlier
    assert history[0]["request"]["payload"]["citations"] == [citation]


def test_family_history_pages_only_matching_deliveries(svc):
    source = {"uri": "hoard://sample/note/display", "revision": "sample", "locator": "page:2"}
    citation = {"source": source, "excerpt": "The sample uses three boards."}
    dossier = tool(svc, "kafka_dossier_prepare", question="Plan the sample display")["id"]
    first = tool(svc, "kafka_dossier_add_citation", dossier=dossier, title="First sample", citation=citation)
    second = tool(svc, "kafka_dossier_add_citation", dossier=dossier, title="Second sample", citation=citation)
    tool(svc, "deadline_from_citation", title="Another sample", due="2027-01-22", citation=citation)

    args = {"operation": "dossier_add_citation", "limit": 1}
    latest = tool(svc, "family_delivery_history", **args)
    assert latest["deliveries"][0]["response"] == second and latest["next_offset"] == 1
    older = tool(svc, "family_delivery_history", **args, offset=latest["next_offset"])
    assert older["deliveries"][0]["response"] == first and older["next_offset"] is None and older["previous_offset"] == 0


def test_interrupted_document_deliveries_resume_after_reopening_the_database(svc, clock, fake_mail, monkeypatch):
    doc = tool(svc, "doc_add_text", title="Sample display", text="The fictional display uses three boards.")["documents"][0]["id"]
    project = {"uri": "hoard://atlas/project/sample", "revision": "current"}
    offline = False

    def destination(app, name, args, **options):
        if name == "mopple_ingest":
            return {"ok": True, "result": {"document": {"uri": args["uri"], "revision": "indexed"}}}
        if offline:
            return {"ok": False}
        if name == "mopple_remember":
            return {"ok": True, "result": {"item": args["item"]}}
        assert name == "atlas_file_upload" and args["project_id"] == "sample"
        return {"ok": True, "result": {"file": {"uri": "hoard://atlas/file/sample", "revision": "confirmed"}}}

    offline = True
    monkeypatch.setattr(svc.engine, "_fcall", destination)
    published = tool(svc, "document_publish_memory", doc=doc)
    uploaded = tool(svc, "document_send_originals", doc_ids=[doc], project=project)["items"][0]
    restored = build(svc.config, clock, fake_mail)
    try:
        pending = tool(restored, "family_pending_deliveries")["items"]
        assert {item["phase"] for item in pending} == {"metadata", "upload"}
        ids = [item["id"] for item in pending]
        monkeypatch.setattr(restored.engine, "_fcall", destination)
        awaiting = tool(restored, "family_pending_retry_many", ids=ids + ids)["items"]
        assert [item["id"] for item in awaiting] == ids and all(item["status"] == "failed" for item in awaiting)
        offline = False
        results = [tool(restored, "family_pending_retry", id=item["id"]) for item in pending]
        assert {result["request_id"] for result in results if result["status"] == "done"} == {published["request_id"], uploaded["request_id"]}
        assert tool(restored, "family_pending_deliveries")["items"] == []
        assert len(tool(restored, "family_delivery_history", uri=f"hoard://kafka/document/{doc}")["deliveries"]) == 2
    finally:
        restored.stop()


def test_family_projects_gives_the_same_addresses_the_sender_uses(svc, monkeypatch):
    def projects(app, name, args):
        assert (app, name, args) == ("atlas", "atlas_projects", {"state": "active"})
        return {"ok": True, "result": {"projects": [{"id": "sample", "name": "Fictional display", "goal": "Example"}]}}

    monkeypatch.setattr(svc.engine, "_fcall", projects)
    assert tool(svc, "family_projects")["projects"] == [{"name": "Fictional display", "uri": "hoard://atlas/project/sample"}]


def test_publish_selection_retries_only_the_unpublished_document(svc, monkeypatch):
    a = tool(svc, "doc_add_text", title="First sample", text="The first sample has one searchable page.")["documents"][0]["id"]
    b = tool(svc, "doc_add_text", title="Second sample", text="The second sample has one searchable page.")["documents"][0]["id"]
    calls = []

    def publish(app, name, args, **options):
        assert app == "mopple"
        if name == "mopple_remember":
            return {"ok": True, "result": {"item": args["item"]}}
        assert args["chunks"][0]["locator"] == "page:1"
        calls.append((args["uri"], args["idempotency_key"]))
        if len(calls) == 2:
            return {"ok": False}
        return {"ok": True, "result": {"document": {"uri": args["uri"], "revision": "confirmed", "chunk_count": 1}}}

    monkeypatch.setattr(svc.engine, "_fcall", publish)
    args = {"doc_ids": [a, b, "missing-sample"]}
    partial = tool(svc, "documents_publish_memory", **args)["items"]
    assert [item["status"] for item in partial] == ["done", "failed", "missing"]
    saved = tool(svc, "documents_publish_memory", **args)["items"]
    assert saved[0] == partial[0] and saved[1]["result"]["uri"] == f"hoard://kafka/document/{b}"
    assert len(calls) == 3 and calls[1] == calls[2]


def test_send_originals_keeps_results_across_a_partial_failure(svc, monkeypatch):
    a = b"The sample display opens in April."
    b = b"The sample display opens in May."
    first = svc.engine.ingest_bytes(a, "sample-first.txt", quiet=True)["document"]["id"]
    second = svc.engine.ingest_bytes(b, "sample-second.txt", quiet=True)["document"]["id"]
    text_only = svc.store.create_document(title="A sample note", source="manual")["id"]
    svc.store.set_pages(text_only, "A sample note", "", ["The note has text but no archived file."])
    calls = []

    def upload(app, name, args, **options):
        assert (app, name, args["project_id"]) == ("atlas", "atlas_file_upload", "sample")
        calls.append((args["upload_id"], base64.b64decode(args["data"])))
        if len(calls) == 2:
            return {"ok": False}
        return {"ok": True, "result": {"file": {"uri": f"hoard://atlas/file/sample-{len(calls)}", "revision": "confirmed"}}}

    monkeypatch.setattr(svc.engine, "_fcall", upload)
    args = {"doc_ids": [first, second, text_only], "project": {"uri": "hoard://atlas/project/sample", "revision": "current"}}
    partial = tool(svc, "document_send_originals", **args)["items"]
    assert [item["status"] for item in partial] == ["done", "failed", "no_original"]
    saved = tool(svc, "document_send_originals", **args)["items"]
    assert saved[0] == partial[0] and saved[1]["status"] == "done"
    assert [data for _, data in calls] == [a, b, b] and calls[1][0] == calls[2][0]
    history = tool(svc, "family_delivery_history", uri=f"hoard://kafka/document/{first}")["deliveries"]
    assert len(history) == 1 and history[0]["response"]["result"] == saved[0]["result"]


def test_deadline_from_citation_keeps_the_exact_passage(svc):
    source = {"uri": "hoard://sample/note/display", "revision": "note-3", "locator": "page:2"}
    citation = {"source": source, "excerpt": "Send the fictional display plan on Friday."}
    args = {"title": "Send the display plan", "due": "2027-01-22", "citation": citation}
    receipt = tool(svc, "deadline_from_citation", **args)
    deadline = svc.store.deadline(receipt["details"]["deadline"])
    assert deadline["date"] == args["due"] and deadline["evidence"] == citation["excerpt"]
    assert tool(svc, "deadline_from_citation", **args) == receipt
    history = tool(svc, "family_delivery_history", uri=receipt["result"]["uri"])["deliveries"]
    assert len(history) == 1 and history[0]["request"]["payload"]["citations"] == [citation]


def test_dossier_citation_is_replayable_and_appears_in_the_package(svc):
    dossier = tool(svc, "kafka_dossier_prepare", question="Plan the sample display")["id"]
    source = {"uri": "hoard://sample/note/display", "revision": "note-3", "locator": "page:2"}
    citation = {"source": source, "excerpt": "The fictional display uses three boards."}
    args = {"dossier": dossier, "title": "Sample display note", "citation": citation}
    receipt = tool(svc, "kafka_dossier_add_citation", **args)
    assert tool(svc, "kafka_dossier_add_citation", **args) == receipt
    assert tool(svc, "kafka_dossier_status", dossier=dossier, detail="index")["dossiers"][0]["citation_count"] == 1
    package = tool(svc, "kafka_dossier_package", dossier=dossier)
    path = parse_qs(urlsplit(package["download_url"]).query)["path"][0]
    with ZipFile(path) as archive:
        index = archive.read("index.md").decode()
        assert citation["excerpt"] in index and source["uri"] in index and "page:2" in index and "note-3" in index
        deliveries = json.loads(archive.read("manifest.json"))["deliveries"]
        assert len(deliveries) == 1 and deliveries[0]["request"]["payload"]["citations"] == [citation]


def test_family_revision_link_opens_the_provider_view(client, monkeypatch):
    uri = "hoard://atlas/file/sample"
    revision = "sha256:example"
    view = "/?file=sample&revision=sha256%3Aexample"

    def metadata(app, name, args):
        assert (app, name, args) == ("atlas", "atlas_file_revision", {"file_id": "sample", "revision": revision})
        return {"ok": True, "result": {"ref": {"uri": uri, "revision": revision}, "view_url": view,
                                      "state": "revision_unavailable"}}

    monkeypatch.setattr(client.svc.engine, "_fcall", metadata)
    monkeypatch.setattr(client.svc.engine, "app_url", lambda app: "http://atlas.test")
    args = {"uri": uri, "revision": revision}
    reference = tool(client.svc, "family_file_revision_link", **args)
    response = client.get("/api/family/archive-source", params=args, follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == reference["url"] == "http://atlas.test" + view


def test_publish_document_reuses_canonical_address_and_retries_metadata(svc, monkeypatch):
    stored = tool(svc, "doc_add_text", title="Sample pattern", text="The fictional pattern uses three blue panels.")
    doc = stored["documents"][0]["id"]
    uri = f"hoard://kafka/document/{doc}"
    calls = []
    blocked_once = False

    def publish(app, name, args, **options):
        nonlocal blocked_once
        assert app == "mopple"
        calls.append((name, args))
        if name == "mopple_ingest":
            assert args["uri"] == uri and args["scope"] == {"sphere": "personal"}
            assert args["chunks"] == [{"locator": "page:1", "text": "The fictional pattern uses three blue panels."}]
            return {"ok": True, "result": {"document": {"uri": uri, "revision": args["title"], "chunk_count": 1}}}
        assert args["item"]["uri"] == uri
        assert {"issuer", "kind", "state", "year"} == set(args["item"]["meta"])
        if not blocked_once:
            blocked_once = True
            return {"ok": False}
        return {"ok": True, "result": {"item": {"uri": uri}}}

    monkeypatch.setattr(svc.engine, "_fcall", publish)
    interrupted = tool(svc, "document_publish_memory", doc=doc)
    assert interrupted["phase"] == "metadata"
    saved = tool(svc, "document_publish_memory", doc=doc)
    assert saved["result"]["uri"] == uri and saved["request_id"] == interrupted["request_id"]
    assert tool(svc, "document_publish_memory", doc=doc) == saved
    assert len(calls) == 4 and calls[0][1]["idempotency_key"] == calls[2][1]["idempotency_key"]
    assert calls[1][1]["idempotency_key"] == calls[3][1]["idempotency_key"]
    svc.store.update_document(doc, title="Updated sample pattern")
    updated = tool(svc, "document_publish_memory", doc=doc)
    assert updated["result"]["uri"] == uri and updated["request_id"] != saved["request_id"]
    assert updated["details"]["title"] == "Updated sample pattern"


def test_family_search_uses_scope_and_keeps_citation(svc, monkeypatch):
    observed = {}

    def recall(query, scope, **options):
        observed.update(query=query, scope=scope, options=options)
        return {"ok": True, "result": {"total": 32, "has_more": True, "hits": [{
            "uri": "hoard://atlas/file/sample", "title": "Sample blueprint", "by_app": "atlas",
            "locator": "page:7", "snippet": "The sample uses a movable board.", "kind": "file",
            "meta": {"revision": "confirmed"},
        }]}}

    monkeypatch.setattr("kafka_hoard.engine.fam_know.recall", recall)
    data = tool(svc, "family_search", query="sample blueprint", sphere="work")
    assert data["total"] == 32 and data["next_offset"] == 24
    assert data["hits"][0]["locator"] == "page:7" and data["hits"][0]["revision"] == "confirmed"
    assert observed["scope"] == {"sphere": "work"} and observed["options"]["options"] == {"scope_mode": "sphere"}


def test_family_search_filters_by_app_and_kind(svc, monkeypatch):
    facets = {"origin_app": {"atlas": 4}, "kind": {"file": 4}}

    def recall(query, scope, **options):
        assert query == "sample report" and scope is None
        assert options["source_app"] == "atlas" and options["kinds"] == ["file"]
        assert options["facets"] == ["origin_app", "kind"]
        return {"ok": True, "result": {"total": 4, "facets": facets, "hits": [{
            "uri": "hoard://atlas/file/sample", "locator": "page:7",
        }]}}

    monkeypatch.setattr("kafka_hoard.engine.fam_know.recall", recall)
    data = tool(svc, "family_search", query="sample report", sphere="all", source_app="atlas", kind="file")
    assert data["total"] == 4 and data["facets"] == facets
    assert data["hits"][0]["locator"] == "page:7"


def test_family_search_can_sort_by_source_date(svc, monkeypatch):
    date = "2026-03-19T00:00:00+00:00"

    def recall(query, scope, **options):
        assert options["order"] == "recent" and options["order_by"] == "valid_from"
        assert options["dates"] is True and options["offset"] == 24
        return {"ok": True, "result": {"hits": [{
            "uri": "hoard://atlas/file/sample", "locator": "page:7", "valid_from": date,
        }]}}

    monkeypatch.setattr("kafka_hoard.engine.fam_know.recall", recall)
    data = tool(svc, "family_search", query="sample report", order="recent", offset=24)
    assert data["hits"][0]["valid_from"] == date and data["hits"][0]["locator"] == "page:7"
    assert data["previous_offset"] == 0


def test_archive_family_file_keeps_exact_revision_and_replays(svc, monkeypatch):
    uri = "hoard://atlas/file/sample"
    versions = {"1": b"The sample display opens in April.", "2": b"The sample display opens in May."}
    downloads = []

    def metadata(app, name, args):
        assert (app, name, args["file_id"]) == ("atlas", "atlas_file_revision", "sample")
        payload = versions[args.get("revision") or "2"]
        revision = "sha256:" + hashlib.sha256(payload).hexdigest()
        return {"ok": True, "result": {"ref": {"uri": uri, "revision": revision}, "state": "available", "size_bytes": len(payload)}}

    def download(asset):
        downloads.append(asset.file.revision)
        payload = next(data for data in versions.values() if hashlib.sha256(data).hexdigest() == asset.sha256)
        return payload, "sample-letter.txt"

    monkeypatch.setattr(svc.engine, "_fcall", metadata)
    monkeypatch.setattr(svc.engine, "_revision_file", download)
    first = tool(svc, "archive_family_file", uri=uri + "?revision=1")
    assert tool(svc, "archive_family_file", uri=uri, revision="1") == first
    latest = tool(svc, "archive_family_file", uri=uri)
    assert latest["result"]["uri"] != first["result"]["uri"] and len(downloads) == 2
    record = tool(svc, "family_delivery_history", uri=first["result"]["uri"])["deliveries"][0]
    assert record["request"]["origin"] == {"uri": uri, "revision": downloads[0]}


def test_prepare_dossier_accepts_the_first_delivered_document(svc, monkeypatch):
    prepared = tool(svc, "kafka_dossier_prepare", question="  Demonstration  meeting  ", lang="en")
    dossier = prepared["id"]
    assert prepared["reference"]["uri"] == f"hoard://kafka/dossier/{dossier}"
    status = tool(svc, "kafka_dossier_status", dossier=dossier)["status"]
    assert status["sources"] == [] and status["question"] == "Demonstration meeting"
    content = b"Agree on the fictional exhibit layout."
    monkeypatch.setattr(svc.engine, "_revision_file", lambda asset: (content, "meeting.txt"))
    receipt = tool(svc, "archive_revision", request_id="first-document", flow_id="sample",
                   origin={"uri": "hoard://talos/digest/sample", "revision": "1"}, scope={"sphere": "work"},
                   project={"uri": "hoard://atlas/project/sample", "revision": "1"},
                   payload={"dossier": prepared["reference"], "citations": [],
                            "rendered": {"file": {"uri": "hoard://atlas/file/sample", "revision": "1"}, "mime": "text/plain",
                                         "sha256": hashlib.sha256(content).hexdigest(), "size_bytes": len(content)}})
    assert receipt["result"]["uri"].startswith("hoard://kafka/document/")
    assert len(tool(svc, "kafka_dossier_status", dossier=dossier)["status"]["sources"]) == 1


def test_add_sources_to_an_existing_dossier_in_selection_order(svc):
    first = tool(svc, "doc_add_text", title="Sample plan", text="The sample plan needs a small stand.")["documents"][0]["id"]
    second = tool(svc, "doc_add_text", title="Sample sheet", text="Use a removable stand for the sample.")["documents"][0]["id"]
    dossier = tool(svc, "kafka_dossier_prepare", question="Choose a stand for the sample")["id"]
    first_result = tool(svc, "kafka_dossier_add_sources", dossier=dossier, doc_ids=[second, first, second])
    assert first_result["source_ids"] == [second, first]
    assert tool(svc, "kafka_dossier_add_sources", dossier=dossier, doc_ids=[first, second]) == first_result
    status = tool(svc, "kafka_dossier_status", dossier=dossier)["status"]
    assert [source["doc_id"] for source in status["sources"]] == [second, first]
    assert tool(svc, "kafka_dossier_status", detail="index")["dossiers"][0]["source_count"] == 2


def test_dossier_package_keeps_originals_and_identifies_text_only_sources(svc):
    stored = tool(svc, "doc_add_text", title="Sample original", text="The sample exhibit has a movable board.")
    original_id = stored["documents"][0]["id"]
    text_only = svc.store.create_document(title="Fictional note", source="manual")
    svc.store.set_pages(text_only["id"], text_only["title"], "", ["Move the mock display to the left."])
    dossier = tool(svc, "kafka_dossier", question="How should the sample exhibit be laid out?",
                   doc_ids=[original_id, text_only["id"]], lang="en")["id"]
    result = tool(svc, "kafka_dossier_package", dossier=dossier)
    path = parse_qs(urlsplit(result["download_url"]).query)["path"][0]
    with ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        first, second = manifest["sources"]
        assert archive.read(first["original"]) == b"The sample exhibit has a movable board."
        assert second["original"] is None
        assert b"[p. 1]" in archive.read(second["text"])
        assert second["pages"] == [{"uri": f"hoard://kafka/document/{text_only['id']}", "locator": "page:1"}]
        index = archive.read("index.md")
        assert b"Original unavailable" in index and b"Dossier passages" in index
        assert b"The sample exhibit has a movable board." in index
    assert result["sha256"] == tool(svc, "kafka_dossier_package", dossier=dossier)["sha256"]


def test_dossier_package_upload_resumes_and_keeps_confirmed_file(svc, monkeypatch):
    content = random.Random(12).randbytes(320 * 1024)
    sha, _ = svc.files.put(content, "bin")
    doc = svc.store.create_document(title="Sample attachment", file_name="sample.bin", file_sha=sha, file_ext="bin")
    dossier = tool(svc, "kafka_dossier", question="What files are part of the sample?", doc_ids=[doc["id"]])["id"]
    stored = bytearray()
    calls = []
    failed = False

    def upload(app, operation, args, **options):
        nonlocal failed
        assert (app, operation, args["project_id"]) == ("atlas", "atlas_file_upload", "sample")
        offset = args["offset"]
        calls.append((args["upload_id"], offset))
        if offset and not failed:
            failed = True
            return {"ok": False}
        chunk = base64.b64decode(args["data"])
        existing = stored[offset:offset + len(chunk)]
        assert chunk.startswith(existing)
        stored.extend(chunk[len(existing):])
        result = {"written": len(stored)}
        if len(stored) == args["size"]:
            result["file"] = {"uri": "hoard://atlas/file/sample-package", "revision": "confirmed"}
        return {"ok": True, "result": result}

    monkeypatch.setattr(svc.engine, "_fcall", upload)
    args = {"dossier": dossier, "project": {"uri": "hoard://atlas/project/sample", "revision": "1"}}
    partial = tool(svc, "kafka_dossier_send_package", **args)
    assert partial["status"] == "failed" and partial["retryable"]
    saved = tool(svc, "kafka_dossier_send_package", **args)
    assert saved["result"] == {"uri": "hoard://atlas/file/sample-package", "revision": "confirmed"}
    assert tool(svc, "kafka_dossier_send_package", **args) == saved
    assert len({request_id for request_id, _ in calls}) == 1
    assert [offset for _, offset in calls] == [0, 262144, 0, 262144]
    with ZipFile(io.BytesIO(stored)) as archive:
        assert archive.read("originals/001-sample.bin") == content
    history = tool(svc, "family_delivery_history", dossier=dossier)["deliveries"]
    assert [entry["response"] for entry in history] == [saved]


def test_archive_revision_preserves_two_delivered_versions(svc, monkeypatch):
    seed_doc = tool(svc, "doc_add_text", title="Sample agenda", text="Review the demonstration diagram.")["documents"][0]["id"]
    dossier = tool(svc, "kafka_dossier", question="When is the diagram review?", doc_ids=[seed_doc])["id"]
    assets = {"first": b"Review the diagram on 12 December.", "second": b"Review the diagram on 19 December."}
    downloads = []

    def download(asset):
        downloads.append(asset.file.revision)
        return assets[asset.file.revision], f"sample-{asset.file.revision}.txt"

    monkeypatch.setattr(svc.engine, "_revision_file", download)
    project = {"uri": "hoard://atlas/project/sample", "revision": "1"}
    citation = {"source": {"uri": f"hoard://kafka/document/{seed_doc}", "revision": "1", "locator": "page:1"},
                "excerpt": "Review the demonstration diagram."}

    def arguments(revision, previous=None):
        data = assets[revision]
        return {
            "request_id": revision, "flow_id": "sample", "project": project, "scope": {"sphere": "work"},
            "origin": {"uri": "hoard://talos/digest/sample", "revision": revision},
            "payload": {
                "dossier": {"uri": f"hoard://kafka/dossier/{dossier}", "revision": "1"},
                "rendered": {"file": {"uri": "hoard://atlas/file/sample", "revision": revision},
                             "mime": "text/plain", "sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)},
                "citations": [citation], "previous": previous,
            },
        }

    first_args = arguments("first")
    first = tool(svc, "archive_revision", **first_args)
    second = tool(svc, "archive_revision", **arguments("second", first["result"]))
    assert first["result"] != second["result"]
    assert tool(svc, "archive_revision", **first_args) == first
    assert tool(svc, "family_delivery_get", request_id="first") == first
    assert downloads == ["first", "second"]
    history = tool(svc, "family_delivery_history", dossier=dossier)["deliveries"]
    assert history[0]["request"]["payload"]["previous"] == {**first["result"], "locator": None}
    assert history[0]["request"]["payload"]["citations"] == [citation]
    comparison = {"before": first["result"]["uri"].rsplit("/", 1)[1], "after": second["result"]["uri"].rsplit("/", 1)[1]}
    assert history[0]["comparison"] == comparison
    assert tool(svc, "family_delivery_history", uri=second["result"]["uri"])["deliveries"][0]["comparison"] == comparison
    assert len(tool(svc, "kafka_dossier_status", dossier=dossier)["status"]["sources"]) == 3


def test_agreement_correction_keeps_deadline_and_both_citations(svc):
    stored = tool(svc, "doc_add_text", title="Sample agreement", text="Review the demonstration diagram.")
    doc = stored["documents"][0]["id"]
    dossier = tool(svc, "kafka_dossier", question="When is the diagram review?", doc_ids=[doc])["id"]

    def arguments(revision, date):
        return {
            "request_id": f"agreement-{revision}", "flow_id": "sample", "scope": {"sphere": "work"},
            "project": {"uri": "hoard://atlas/project/sample", "revision": "1"},
            "origin": {"uri": "hoard://talos/digest/sample", "revision": revision},
            "payload": {"key": "diagram", "due": date, "dossier": {"uri": f"hoard://kafka/dossier/{dossier}", "revision": "1"},
                        "agreement": {"source": {"uri": f"hoard://kafka/document/{doc}", "locator": "page:1", "revision": revision},
                                      "excerpt": "Review the demonstration diagram."}},
        }

    first = tool(svc, "deadline_from_agreement", **arguments("1", "2027-01-15"))
    corrected = tool(svc, "deadline_from_agreement", **arguments("2", "2027-01-22"))
    assert first["result"]["uri"] == corrected["result"]["uri"]
    assert corrected["result"]["revision"] == "2"
    assert tool(svc, "deadline_from_agreement", **arguments("1", "2027-01-15")) == first
    deadline = tool(svc, "deadline_get", deadline=first["result"]["uri"].rsplit("/", 1)[-1])["deadline"]
    assert (deadline["date"], deadline["page"], deadline["doc_id"]) == ("2027-01-22", 1, doc)
    history = tool(svc, "family_delivery_history", uri=first["result"]["uri"])["deliveries"]
    assert [entry["request"]["payload"]["due"] for entry in history] == ["2027-01-22", "2027-01-15"]


def test_send_passage_reuses_confirmed_notebook_reference(svc, monkeypatch):
    doc = tool(svc, "doc_add_text", title="Sample reading", text="The demonstration uses an adjustable stand.")["documents"][0]["id"]
    calls = []

    def destination(app, operation, delivery):
        calls.append((app, operation, delivery))
        return {"ok": True, "result": {"status": "done", "request_id": delivery["request_id"], "outputs": [],
                                      "result": {"uri": "hoard://hypatia/subject/sample", "revision": "confirmed"}}}

    monkeypatch.setattr(svc.engine, "_fcall", destination)
    args = {"doc": doc, "notebook": {"uri": "hoard://hypatia/subject/sample", "revision": "current"},
            "project": {"uri": "hoard://atlas/project/sample", "revision": "1"},
            "passages": [{"page": 1, "excerpt": "The demonstration uses an adjustable stand."}]}
    result = tool(svc, "document_send_study_passages", **args)
    assert tool(svc, "document_send_study_passages", **args) == result
    app, operation, delivery = calls[0]
    assert len(calls) == 1 and (app, operation) == ("hypatia", "study_import_passages")
    assert delivery["payload"]["passages"][0]["source"]["locator"] == "page:1"
    history = tool(svc, "family_delivery_history", uri=f"hoard://kafka/document/{doc}")["deliveries"]
    assert history[0]["response"]["result"]["revision"] == "confirmed"


def test_attach_document_keeps_exact_application_result(svc, monkeypatch):
    doc = tool(svc, "doc_add_text", title="Sample attachment", text="A fictional example of a product brief.")["documents"][0]["id"]
    calls = []

    def destination(app, operation, delivery):
        calls.append((app, operation, delivery["payload"]))
        return {"ok": True, "result": {"status": "done", "request_id": delivery["request_id"], "outputs": [],
                                      "result": {"uri": "hoard://jobhunter/job/sample", "locator": "section:offer", "revision": "confirmed"}}}

    monkeypatch.setattr(svc.engine, "_fcall", destination)
    args = {"doc": doc, "application": {"uri": "hoard://jobhunter/job/sample", "revision": "current"},
            "project": {"uri": "hoard://atlas/project/sample", "revision": "1"}, "purpose": "Sample portfolio artefact"}
    receipt = tool(svc, "document_attach_to_application", **args)
    assert tool(svc, "document_attach_to_application", **args) == receipt
    app, operation, payload = calls[0]
    assert len(calls) == 1 and (app, operation) == ("jobhunter", "application_attach_record")
    assert payload["document"]["uri"] == f"hoard://kafka/document/{doc}" and payload["purpose"] == args["purpose"]
    assert tool(svc, "family_delivery_get", request_id=receipt["request_id"])["result"]["locator"] == "section:offer"


def seed(svc):
    for text, title in ((docs.INSURANCE, "Poliza hogar"), (docs.FINE, "Multa velocidad"), (docs.RECEIPT, "Ticket aspirador"),
                        (docs.ITV, "ITV coche"), (docs.DNI, "DNI de Ana")):
        tool(svc, "doc_add_text", title=title, text=text)


def test_the_catalogue_has_unique_names_and_valid_schemas():
    names = [t.name for t in TOOLS]
    assert len(names) == len(set(names))
    assert sorted(t["name"] for t in tool_catalog()) == sorted(names)
    for t in TOOLS:
        schema = t.input_model if isinstance(t.input_model, dict) else t.input_model.model_json_schema()
        assert schema["type"] == "object"
        assert "Sinónimos:" in t.description
        assert {"readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"} <= set(t.annotations)


def test_link_health_avoids_the_store_mail_and_ocr(client, monkeypatch):
    from kafka_hoard import __version__
    from kafka_hoard.hoard_link import family, skills

    class TokenOnly:
        token = client.svc.token

        def __getattr__(self, name):
            raise AssertionError(f"Health accessed {name}")

    def forbidden(*args, **kwargs):
        raise AssertionError("Health emitted an event or refreshed skills")

    monkeypatch.setattr(client.app.state, "services", TokenOnly())
    monkeypatch.setattr(family, "record_call", forbidden)
    monkeypatch.setattr(skills.Shelf, "refresh_soon", forbidden)
    rows = client.get("/api/agent/tools").json()["tools"]
    probe = next(row for row in rows if row["name"] == "kafka_link_health")
    assert probe["annotations"]["readOnlyHint"] is True
    assert not probe["inputSchema"].get("required")
    body = {"name": probe["name"], "arguments": {}}
    assert client.post("/api/agent/call", json=body).status_code == 401
    result = client.post("/api/agent/call", json=body, headers=client.bearer)
    assert result.status_code == 200
    assert result.json() == {"ok": True, "app": "kafka", "version": __version__}


def test_overview_orders_what_matters(svc):
    seed(svc)
    o = tool(svc, "kafka_overview")
    assert o["today"] == "2026-10-01"
    titles = [d["title"] for d in o["this_week"] + o["next_30_days"]]
    assert any("50 %" in t for t in titles)
    assert o["counts"]["documents"] == 5 and o["counts"]["deadlines_open"] >= 5
    assert all(d["cite"].startswith("[d_") for d in o["this_week"])


def test_status_reports_every_part(svc):
    s = tool(svc, "kafka_status")
    for key in ("folders", "ocr", "scheduler", "settings", "secrets", "counts"):
        assert key in s, key
    assert s["ocr"]["available"] is False


def test_deadlines_list_filters(svc):
    seed(svc)
    up = tool(svc, "deadlines_list", filter="upcoming", days=30)
    assert up["count"] >= 3 and all(0 <= d["days_left"] <= 30 for d in up["deadlines"])
    by_kind = tool(svc, "deadlines_list", filter="open", kind="itv")
    assert by_kind["count"] == 1 and by_kind["deadlines"][0]["kind"] == "itv"
    assert tool(svc, "deadlines_list", filter="overdue")["count"] == 0
    assert tool(svc, "deadlines_list", filter="open", text="garantía")["count"] == 1


def test_deadline_get_and_explain_cite_the_document_page(svc):
    seed(svc)
    t = tool(svc, "deadlines_list", filter="open", text="50 %")["deadlines"][0]
    full = tool(svc, "deadline_get", deadline=t["id"])["deadline"]
    assert full["basis"] and full["rule"]["name"].startswith("DGT")
    ex = tool(svc, "deadline_explain", deadline=t["id"])
    assert ex["cite"].startswith("[d_") and ex["evidence"] and "legal advice" in ex["note"]
    assert ex["document"]["title"] == "Multa velocidad"


def test_deadline_write_tools(svc):
    added = tool(svc, "deadline_add", title="Renovar el pasaporte", date="2026-12-01", kind="expiry", remind=[30, 7])["deadline"]
    assert added["remind"] == [30, 7] and added["state"] == "open"
    upd = tool(svc, "deadline_update", deadline=added["id"], snooze_days=10)["deadline"]
    assert upd["date"] == "2026-12-01" or upd["date"] >= "2026-10-11"
    done = tool(svc, "deadline_update", deadline=added["id"], state="done")["deadline"]
    assert done["state"] == "done"
    with pytest.raises(AppError) as e:
        tool(svc, "deadline_delete", deadline=added["id"])
    assert e.value.code == "confirm_required"
    assert tool(svc, "deadline_delete", deadline=added["id"], confirm=True)["deleted"] == added["id"]
    with pytest.raises(AppError) as e:
        tool(svc, "deadline_get", deadline=added["id"])
    assert e.value.code == "not_found"


def test_docs_list_and_doc_get(svc):
    seed(svc)
    rows = tool(svc, "docs_list", kind="insurance")
    assert rows["count"] == 1
    doc_id = rows["documents"][0]["id"]
    got = tool(svc, "doc_get", doc=doc_id)
    assert got["document"]["kind"] == "insurance" and got["pages"] and got["deadlines"] and got["facts"]
    assert all(f["cite"].startswith(f"[{doc_id}") for f in got["facts"])
    assert tool(svc, "doc_get", doc=doc_id, include_text=False)["pages"] == []
    assert tool(svc, "docs_list", text="mapfre")["count"] == 1 and tool(svc, "docs_list", year="2019")["count"] == 0


def test_doc_locate_returns_text_even_without_geometry(svc):
    did = tool(svc, "doc_add_text", text="Factura de prueba con dos importes. Total 87,00 y pago 87,00.")["documents"][0]["id"]
    out = tool(svc, "doc_locate", doc=did, query="87,00")
    assert out["total"] == 2 and out["matches"][0]["boxes"] == []
    assert out["matches"][1]["occurrence"] == 2 and did in out["matches"][0]["cite"]
    assert next(t for t in TOOLS if t.name == "doc_locate").annotations["readOnlyHint"]


def test_doc_search_returns_citations(svc):
    seed(svc)
    r = tool(svc, "doc_search", query="velocidad")
    assert r["count"] >= 1 and r["results"][0]["cite"].startswith("[d_") and "**" in r["results"][0]["snippet"]
    assert tool(svc, "doc_search", query="inexistente zzz")["count"] == 0
    assert tool(svc, "doc_search", query="prima", kind="insurance")["count"] == 1


def test_doc_compare_is_an_available_readonly_tool(svc):
    schema=next(t for t in TOOLS if t.name=='doc_compare')
    assert schema.annotations['readOnlyHint'] is True
    d=tool(svc,'doc_add_text',title='Plain comparison',text='Plain text')['documents'][0]['id']
    assert tool(svc,'doc_compare',before=d,after=d)['same_text'] is True


def test_doc_add_file_and_its_refusals(svc, tmp_path):
    ok = tmp_path / "ticket.txt"
    ok.write_text(docs.RECEIPT, encoding="utf-8")
    r = tool(svc, "doc_add_file", path=str(ok))
    assert r["created"] and r["documents"][0]["kind"] == "receipt"
    assert tool(svc, "doc_add_file", path=str(ok))["created"] is False
    for bad in (tmp_path / ".env", tmp_path / "x.exe", tmp_path / "missing.pdf"):
        if bad.name == ".env":
            bad.write_text("A=1", encoding="utf-8")
        with pytest.raises(AppError):
            tool(svc, "doc_add_file", path=str(bad))


def test_doc_add_text_reports_deadlines(svc):
    r = tool(svc, "doc_add_text", title="Contrato móvil", text=docs.TELCO)
    d = r["documents"][0]
    assert d["kind"] == "contract" and any(x["kind"] == "permanence_end" for x in d["deadlines"])


def test_doc_update_reprocess_delete(svc):
    r = tool(svc, "doc_add_text", title="Ticket", text=docs.RECEIPT)
    did = r["documents"][0]["id"]
    out = tool(svc, "doc_update", doc=did, warranty_years=2)
    assert out["deadlines"][0]["date"] == "2028-08-15"
    out = tool(svc, "doc_update", doc=did, issuer="Tienda Demo", tags=["casa"])
    assert out["document"]["issuer"] == "Tienda Demo"
    rep = tool(svc, "doc_reprocess", doc=did)
    assert "issuer" in rep["kept_user_edits"] and rep["llm"] == "off"
    with pytest.raises(AppError):
        tool(svc, "doc_delete", doc=did)
    assert tool(svc, "doc_delete", doc=did, confirm=True)["deleted"] == did
    assert tool(svc, "docs_list")["count"] == 0 and tool(svc, "deadlines_list", filter="all")["count"] == 0


def test_extract_preview_saves_nothing(svc):
    p = tool(svc, "extract_preview", text=docs.FINE, received="2026-09-12")
    assert p["kind"] == "fine" and p["deadlines"] and p["note"].startswith("Preview only")
    assert svc.store.counts()["documents"] == 0


def test_warranty_check(svc):
    seed(svc)
    w = tool(svc, "warranty_check", text="aspirador")
    assert w["count"] == 1 and w["warranties"][0]["ends"] == "2029-08-15" and w["warranties"][0]["active"]
    assert tool(svc, "warranty_check", text="nevera")["count"] == 0
    assert tool(svc, "warranty_check")["count"] == 1


def test_series_and_price_history(svc):
    tool(svc, "doc_add_text", title="Poliza 2025", text=docs.INSURANCE)
    tool(svc, "doc_add_text", title="Poliza 2026", text=docs.insurance_renewal("352,00", "01/12/2026", "30/11/2027"))
    s = tool(svc, "series_list", kind="insurance")
    assert s["count"] == 1 and s["series"][0]["documents"] == 2 and s["series"][0]["latest_pct"] == 10.0
    h = tool(svc, "price_history", issuer="mapfre")
    assert [x["amount"] for x in h["series"][0]["history"]] == [320.0, 352.0]
    assert tool(svc, "price_history", series=s["series"][0]["id"])["series"][0]["latest_amount"] == 352.0
    with pytest.raises(AppError):
        tool(svc, "price_history")
    with pytest.raises(AppError):
        tool(svc, "price_history", issuer="nadie")


def test_mail_tools(svc, fake_mail):
    fake_mail.messages = [{"message_id": "q1@example.org", "subject": "Hola", "from_name": "Ana", "from_address": "ana@example.org", "ts": docs.T0 - 3600,
                           "text": "Nos vemos mañana en el sitio de siempre para comer, que hace mucho que no hablamos.", "attachments": []}]
    r = tool(svc, "mail_scan", since_days=7)
    assert r["ok"] and r["messages"] == 1
    listed = tool(svc, "mail_list", kind="all")
    assert listed["count"] == 1
    mid = listed["mails"][0]["message_id"]
    assert tool(svc, "mail_ignore", message_id=mid)["ignored"] == mid
    assert tool(svc, "mail_status")["ok"]
    with pytest.raises(AppError):
        tool(svc, "mail_accept", message_id="zzz@none")


def test_folder_tools(svc, tmp_path):
    folder = tmp_path / "papeles"
    folder.mkdir()
    f = folder / "nota.txt"
    f.write_text(docs.RECEIPT, encoding="utf-8")
    import os
    os.utime(f, (svc.clock() - 60, svc.clock() - 60))
    added = tool(svc, "folder_add", path=str(folder))
    assert added["added"]
    assert any(x["path"] == str(folder.resolve()) for x in tool(svc, "folders_list")["folders"])
    scan = tool(svc, "folder_scan")
    assert scan["new_documents"] == 1
    assert tool(svc, "folder_remove", path=str(folder))["removed"] == str(folder.resolve())
    with pytest.raises(AppError):
        tool(svc, "folder_add", path="/etc")


def test_phileas_sync_without_the_hub(svc):
    r = tool(svc, "phileas_sync")
    assert r["ok"] is False


def test_notification_tools(svc):
    seed(svc)
    svc.engine.run_reminders()
    assert tool(svc, "notifications_list")["notifications"]
    assert "toast" in tool(svc, "notify_status")["channels"]
    assert tool(svc, "notify_test", channel="toast")["ok"]
    assert tool(svc, "telegram_find_chat_id")["ok"] is False


def test_settings_and_secrets(svc):
    out = tool(svc, "settings_set", values={"warranty.years": 2, "calendar.region": "ES-CT", "remind.itv": "45,10"})
    assert out["settings"]["warranty.years"] == "2" and out["settings"]["calendar.region"] == "ES-CT"
    assert svc.engine.lead_days(M.ITV) == [45, 10]
    for bad in ({"warranty.years": 99}, {"nonsense.key": 1}, {"prices.alert_pct": "mucho"}, {"calendar.region": "ZZ"}):
        with pytest.raises(AppError):
            tool(svc, "settings_set", values=bad)
    sec = tool(svc, "secret_set", name="NTFY_TOPIC", value="mi-tema-secreto-123")
    assert sec["NTFY_TOPIC"]["value"].endswith("-123") and "mi-tema" not in json.dumps(sec)
    assert svc.secrets_status()["NTFY_TOPIC"]["configured"]
    assert tool(svc, "secret_set", name="NTFY_TOPIC", value="")["NTFY_TOPIC"]["configured"] is False


def test_scheduler_runs_and_housekeeping(svc):
    assert "lanes" in tool(svc, "scheduler_status")
    assert "archived_deadlines" in tool(svc, "housekeeping_run")
    tool(svc, "folder_scan")
    assert tool(svc, "runs_list")["runs"]


def test_language_setting_changes_titles(svc):
    tool(svc, "settings_set", values={"ui.language": "en"})
    r = tool(svc, "doc_add_text", title="Fine", text=docs.FINE)
    assert r["documents"][0]["deadlines"][0]["title"].startswith("Last day to pay")


# ------------------------------------------------------------------ masking
ID_TEXT = "Certificado\nTitular: Ana Ejemplo Prueba\nDNI 12345678Z\nCuenta ES9121000418450200051332\nTeléfono 612345678\nFecha de caducidad: 14/12/2026\n"


def test_identifiers_are_masked_for_the_assistant_unless_revealed(client):
    client.post("/api/ui/call", json={"name": "doc_add_text", "arguments": {"title": "Certificado", "text": ID_TEXT}})
    did = client.post("/api/ui/call", json={"name": "docs_list", "arguments": {}}).json()["documents"][0]["id"]
    masked = client.post("/api/agent/call", json={"name": "doc_get", "arguments": {"doc": did}}, headers=client.bearer).json()
    flat = json.dumps(masked)
    assert "12345678Z" not in flat and "ES9121000418450200051332" not in flat and "612345678" not in flat
    revealed = client.post("/api/agent/call", json={"name": "doc_get", "arguments": {"doc": did, "reveal": True}}, headers=client.bearer).json()
    assert "12345678Z" in json.dumps(revealed)
    ui = client.post("/api/ui/call", json={"name": "doc_get", "arguments": {"doc": did}}).json()
    assert "12345678Z" in json.dumps(ui)


def test_search_snippets_are_masked_too(client):
    client.post("/api/ui/call", json={"name": "doc_add_text", "arguments": {"title": "Certificado", "text": ID_TEXT}})
    r = client.post("/api/agent/call", json={"name": "doc_search", "arguments": {"query": "titular"}}, headers=client.bearer).json()
    assert r["count"] == 1 and "12345678Z" not in json.dumps(r)


def test_assistant_results_are_capped_but_the_ui_is_not(svc):
    for i in range(260):
        svc.engine.add_deadline(title=f"Plazo largo número {i} " + "x" * 100, date_=f"2026-11-{(i % 27) + 1:02d}")
    capped = tool(svc, "deadlines_list", filter="open", limit=500)
    assert "truncated" in capped and capped["count"] == 260 and len(capped["deadlines"]) < 260
    with uncapped():
        full = tool(svc, "deadlines_list", filter="open", limit=500)
    assert "truncated" not in full and len(full["deadlines"]) == 260


# ------------------------------------------------------------------ workshop tools in the catalogue
def test_the_workshop_tools_are_in_the_catalogue_and_documented():
    wanted = {"pdf_merge", "pdf_split", "pdf_pages", "pdf_compress", "pdf_protect", "pdf_watermark", "pdf_info", "pdf_metadata_set", "pdf_from_images",
              "pdf_from_office", "pdf_to_images", "images_compress", "pdf_to_markdown", "pdf_tables"}
    names = {t.name for t in TOOLS}
    assert wanted <= names
    controls = {"pdf_workflow", "pdf_engine_status", "pdf_artifacts", "pdf_catalog"}
    assert {"pdf_" + row["name"] for row in load_manifest()["tools"]} | controls <= names
    assert not [name for name in names if name.startswith("printcraft_")]      # listed once; the earlier names only answer
    api = (Path(__file__).resolve().parent.parent / "docs" / "API.md").read_text(encoding="utf-8")
    documented = re.findall(r"^## `([^`]+)`\s*$", api, re.MULTILINE)
    assert sorted(documented) == sorted(names)
    assert "/api/workshop/upload" in api and "/api/workshop/file" in api


def test_a_workshop_tool_runs_through_the_bridge_and_writes_next_to_the_source(svc, tmp_path):
    from pathlib import Path
    from pdfmaker import make_pdf
    src = tmp_path / "papeles" / "cuenta.pdf"
    src.parent.mkdir()
    src.write_bytes(make_pdf(["Página uno", "Página dos"]))
    info = tool(svc, "pdf_info", file=str(src))
    assert info["pages"] == 2 and info["has_text"] is True
    r = tool(svc, "pdf_pages", action="extract", file=str(src), pages="2")
    assert Path(r["output"]) == src.parent / "cuenta_paginas.pdf" and r["pages"] == 1 and r["size_before"] == src.stat().st_size
    assert tool(svc, "pdf_pages", action="extract", file=str(src), pages="2")["output"].endswith("cuenta_paginas (2).pdf")


def test_manual_kind_files_without_deadlines_and_is_searchable(svc, tmp_path):
    path = tmp_path / "lavadora.txt"
    path.write_text(docs.MANUAL, encoding="utf-8")
    r = tool(svc, "doc_add_file", path=str(path), kind="manual", item="Lavadora Demo WX-100")
    d = r["documents"][0]
    assert d["kind"] == "manual" and d["deadlines"] == [] and d["state"] == "ok" and d["item"] == "Lavadora Demo WX-100"
    hit = tool(svc, "doc_search", query="filtro bomba", doc_ids=[d["id"]])
    assert hit["count"] >= 1 and hit["results"][0]["doc_id"] == d["id"] and hit["results"][0]["cite"].startswith(f"[{d['id']} · p.")
    # the same manual pasted as text is recognised by its words, and a reprocess keeps it a manual
    t = tool(svc, "doc_add_text", title="Manual pegado", text=docs.MANUAL + "\nModelo WX-100")["documents"][0]
    assert t["kind"] == "manual" and t["deadlines"] == []
    assert tool(svc, "doc_reprocess", doc=d["id"])["document"]["kind"] == "manual"
    with pytest.raises(AppError) as e:
        tool(svc, "doc_add_text", title="x", text=docs.RECEIPT, kind="folleto")
    assert e.value.code == "invalid"


def test_explicit_kind_does_not_override_a_user_correction_on_a_duplicate(svc):
    first = tool(svc, "doc_add_text", title="Ticket", text=docs.RECEIPT)["documents"][0]
    tool(svc, "doc_update", doc=first["id"], kind="invoice")
    again = tool(svc, "doc_add_text", title="Ticket", text=docs.RECEIPT, kind="manual")
    assert again["created"] is False and again["documents"][0]["kind"] == "invoice"


def test_search_and_list_restricted_to_document_ids(svc):
    seed(svc)
    ids = {d["kind"]: d["id"] for d in tool(svc, "docs_list")["documents"]}
    only = tool(svc, "doc_search", query="2026", doc_ids=[ids["insurance"]])
    assert only["count"] >= 1 and {r["doc_id"] for r in only["results"]} == {ids["insurance"]}
    assert tool(svc, "doc_search", query="velocidad", doc_ids=[ids["insurance"]])["count"] == 0
    assert tool(svc, "doc_search", query="velocidad", doc_ids=[])["count"] == 0
    listed = tool(svc, "docs_list", doc_ids=[ids["fine"], ids["receipt"], "d_missing"])
    assert {d["id"] for d in listed["documents"]} == {ids["fine"], ids["receipt"]} and listed["missing"] == ["d_missing"]
    tool(svc, "doc_update", doc=ids["receipt"], state="archived")
    assert tool(svc, "docs_list", doc_ids=[ids["receipt"]])["count"] == 1


def test_deadlines_from_another_app_upsert_by_external_key(svc, clock):
    args = dict(title="Mantenimiento: revisión de la caldera (Caldera demo)", date="2026-11-15", source="homehoard", external_key="mt_1",
                basis="Mantenimiento por empresa habilitada al menos cada 2 años (RITE, RD 1027/2007, IT 3.3).", rule="RITE IT 3.3",
                remind=[30, 7, 0], url="http://127.0.0.1:5196/maintenance")
    first = tool(svc, "deadline_add", **args)
    assert first["action"] == "created" and first["deadline"]["source"] == "homehoard" and first["deadline"]["external_key"] == "mt_1"
    again = tool(svc, "deadline_add", **{**args, "title": "Mantenimiento: caldera (Caldera demo)"})
    assert again["action"] == "updated" and again["deadline"]["id"] == first["deadline"]["id"]
    assert again["deadline"]["title"] == "Mantenimiento: caldera (Caldera demo)"
    assert tool(svc, "deadlines_list", filter="all", source="homehoard")["count"] == 1
    ex = tool(svc, "deadline_explain", deadline=first["deadline"]["id"])
    assert ex["rule"]["name"] == "RITE IT 3.3" and "IT 3.3" in ex["basis"] and ex["source"] == "homehoard"
    # done in the owner app: it sends the next occurrence and the deadline reopens with fresh reminders
    moved = tool(svc, "deadline_add", **{**args, "date": "2028-11-15"})
    assert moved["action"] == "rescheduled" and moved["deadline"]["date"] == "2028-11-15" and moved["deadline"]["state"] == "open"
    closed = tool(svc, "deadline_update_by_key", source="homehoard", external_key="mt_1", state="done")
    assert closed["action"] == "closed" and closed["deadline"]["state"] == "done"
    reopened = tool(svc, "deadline_add", **{**args, "date": "2028-11-15"})
    assert reopened["action"] == "reopened" and reopened["deadline"]["state"] == "open"
    resched = tool(svc, "deadline_update_by_key", source="homehoard", external_key="mt_1", date="2029-01-10")
    assert resched["action"] == "rescheduled" and resched["deadline"]["date"] == "2029-01-10"
    with pytest.raises(AppError) as e:
        tool(svc, "deadline_update_by_key", source="homehoard", external_key="nope", state="done")
    assert e.value.code == "not_found"
    with pytest.raises(AppError):
        tool(svc, "deadline_add", title="x y", date="2026-12-01", source="homehoard")
    with pytest.raises(AppError):
        tool(svc, "deadline_add", title="x y", date="2026-12-01", source="Home Hoard!", external_key="k")


def test_user_edits_win_over_the_owner_app(svc):
    args = dict(title="Mantenimiento: purgar radiadores (Salón)", date="2026-10-20", source="homehoard", external_key="mt_2")
    t = tool(svc, "deadline_add", **args)["deadline"]
    tool(svc, "deadline_update", deadline=t["id"], title="Purgar radiadores yo mismo", date="2026-10-25")
    same = tool(svc, "deadline_add", **{**args, "title": "Mantenimiento: otra cosa"})
    assert same["action"] == "kept_user_edits"
    assert same["deadline"]["title"] == "Purgar radiadores yo mismo" and same["deadline"]["date"] == "2026-10-25"
    nxt = tool(svc, "deadline_add", **{**args, "date": "2027-10-20"})
    assert nxt["action"] == "rescheduled" and nxt["deadline"]["date"] == "2027-10-20" and nxt["deadline"]["title"] == "Purgar radiadores yo mismo"
    tool(svc, "deadline_update", deadline=t["id"], state="dismissed")
    kept = tool(svc, "deadline_add", **{**args, "date": "2028-10-20"})
    assert kept["action"] == "kept_user_dismissed" and kept["deadline"]["state"] == "dismissed"
    assert tool(svc, "deadline_update_by_key", source="homehoard", external_key="mt_2", state="open")["action"] == "kept_user_dismissed"


def test_reminders_of_an_external_deadline_link_back_to_the_owner_app(svc, clock):
    tool(svc, "deadline_add", title="Mantenimiento: filtro de la campana (Cocina)", date="2026-10-02", source="homehoard", external_key="mt_3",
         remind=[1, 0], url="http://127.0.0.1:5196/maintenance")
    svc.engine.run_reminders()
    event = next(e for e, _ in svc.notifier.sent if e["data"].get("external_key") == "mt_3")
    assert event["url"] == "http://127.0.0.1:5196/maintenance" and event["data"]["source"] == "homehoard"
