"""«Related across the family» on the document detail: the routes, the question built from the record (never the page
text), the imposed personal scope and the shipped page mounting <hoard-related>. The memory is a fake (no hub)."""

from __future__ import annotations

from pathlib import Path

import pytest

from kafka_hoard import family_related
from kafka_hoard.hoard_link import fam_related

STATIC = Path(family_related.__file__).resolve().parent / "static"
PAGE_TEXT = "Zenobia Quarteroni DNI 12345678Z cuenta ES9121000418450200051332 Calle Inventada 7"


def hit(uri, title, scope=None, snippet="An invented passage"):
    return {"uri": uri, "title": title, "kind": uri.split("/")[3], "by_app": uri.split("/")[2], "snippet": snippet,
            "scope": scope or {"sphere": "personal", "project": None, "world": None}, "score": 0.5, "source": {}}


@pytest.fixture
def memory(monkeypatch):
    """Replaces the central memory: records each recall and answers invented hits."""
    calls = []
    hits = [hit("hoard://links/link/l1", "Guide to the invented tariff"),
            hit("hoard://kafka/document/other", "Another paper of this app"),
            hit("hoard://talos/minutes/m1", "Work meeting", scope={"sphere": "work"}),
            hit("hoard://hypatia/document/s1", "Study note", scope={"sphere": "personal", "project": "hypatia:sub1"})]

    def recall(query, scope=None, **kw):
        calls.append({"query": query, "scope": scope, **kw})
        return {"ok": True, "result": {"hits": hits}}

    monkeypatch.setattr(fam_related._know, "recall", recall)
    monkeypatch.setattr(fam_related, "_apps", lambda timeout: {"links": {"name": "Links Hoard", "url": "http://127.0.0.1:9"}})
    fam_related.forget()
    yield calls
    fam_related.forget()


def new_doc(client, **kw):
    base = dict(title="Invented power bill March", kind="invoice", issuer="Lumina Invented Energy", issuer_key="lumina",
                state="ok", item="Flat Calle Ficticia")
    base.update(kw)
    return client.svc.store.create_document(**base)


def test_routes_are_installed_ahead_of_the_spa(client):
    script = client.get("/api/family/related.js")
    assert script.status_code == 200 and "javascript" in script.headers["content-type"]
    assert "customElements.define" in script.text
    paths = [getattr(r, "path", "") for r in client.app.router.routes]
    assert paths.index(fam_related.RELATED_PATH) < paths.index(fam_related.RELATED_PATH + fam_related.OPEN_SUFFIX)


def test_question_is_built_from_the_record_never_from_the_page(client, memory):
    doc = new_doc(client)
    uri = family_related.document_uri(doc["id"])
    r = client.get("/api/family/related", params={"uri": uri, "title": "Page title ignored", "text": PAGE_TEXT, "scope": "work"})
    body = r.json()
    assert r.status_code == 200 and body["ok"] is True and r.headers["cache-control"] == "no-store"
    [call] = memory
    assert call["query"].startswith("Invented power bill March")
    assert "lumina" in call["query"].lower()
    for secret in ("zenobia", "quarteroni", "12345678z", "es9121000418450200051332", "ignored"):
        assert secret not in call["query"].lower()
    assert len(call["query"]) <= fam_related.MAX_QUERY_CHARS
    asked = family_related.question_for(client.svc.store, uri)
    assert asked["text"] and len(asked["text"]) <= family_related.TEXT_CHARS


def test_scope_is_personal_whatever_the_page_asks_and_kafka_is_left_out(client, memory):
    doc = new_doc(client)
    body = client.get("/api/family/related", params={"uri": family_related.document_uri(doc["id"]), "scope": "work"}).json()
    assert memory[0]["scope"] == {"sphere": "personal"}
    assert [item["uri"] for item in body["items"]] == ["hoard://links/link/l1"]      # no kafka, no work, no project
    assert body["apps"][0]["name"] == "Links Hoard"


def test_unknown_document_asks_with_the_page_title_only(client, memory):
    long_title = "T" * 400
    client.get("/api/family/related", params={"uri": "hoard://kafka/document/nope", "title": long_title, "text": PAGE_TEXT})
    [call] = memory
    assert call["query"] == "T" * family_related.TITLE_CHARS


def test_no_question_without_document_or_title(client, memory):
    body = client.get("/api/family/related", params={"text": PAGE_TEXT}).json()
    assert body["ok"] is True and body["reason"] == "no_query" and memory == []


def test_memory_down_is_a_quiet_answer(client, monkeypatch):
    monkeypatch.setattr(fam_related._know, "recall", lambda *a, **k: {"ok": False, "kind": "hub_down"})
    fam_related.forget()
    doc = new_doc(client)
    r = client.get("/api/family/related", params={"uri": family_related.document_uri(doc["id"])})
    assert r.status_code == 200 and r.json() == {**r.json(), "ok": False, "reason": "memory_unavailable", "items": []}
    fam_related.forget()


def test_no_reference_travels_in_the_title_or_the_text(client, memory):
    doc = new_doc(client, title="Invented power bill March \u00b7 REF-2026-0331", ref="REF-2026-0331", order_ref="PO-77-ZX",
                  item="Car 1234ABC \u00b7 contract 000123456 \u00b7 PO-77-ZX")
    r = client.get("/api/family/related", params={"uri": family_related.document_uri(doc["id"])})
    assert r.status_code == 200
    [call] = memory
    query = call["query"].lower()
    assert query.startswith("invented power bill march")
    for leaked in ("ref-2026-0331", "2026-0331", "0331", "1234abc", "000123456", "po-77-zx", "77-zx"):
        assert leaked not in query, leaked
    assert "\u00b7 \u00b7" not in call["query"] and not call["query"].rstrip().endswith("\u00b7")


@pytest.mark.parametrize("title, expected", [
    ("Factura luz marzo 2026 \u00b7 N\u00ba 12345678", "Factura luz marzo 2026"),
    ("Contrato alquiler, expediente 2026/000123", "Contrato alquiler"),
    ("Recibo agua \u00b7 ES9121000418450200051332 \u00b7 Calle Ficticia 7", "Recibo agua \u00b7 Calle Ficticia 7"),
    ("Q1 2026 report", "Q1 2026 report"),
])
def test_scrub_keeps_words_and_cuts_identifiers(title, expected):
    assert family_related.scrub(title) == expected


def test_unknown_document_title_is_scrubbed_too(client, memory):
    client.get("/api/family/related", params={"uri": "hoard://kafka/document/nope", "title": "Lease \u00b7 REF-9-ABC-1"})
    [call] = memory
    assert "ref-9" not in call["query"].lower() and call["query"].startswith("Lease")


def test_family_links_routes_are_mounted_ahead_of_the_spa(client):
    from kafka_hoard.hoard_link import fam_open
    script = client.get(fam_open.SCRIPT_PATH)
    assert script.status_code == 200 and "javascript" in script.headers["content-type"]
    assert "hoard-links" in script.text and "enhance" in script.text
    bad = client.get(fam_open.OPEN_PATH, params={"uri": "not a uri"})
    assert bad.status_code == 400 and bad.json() == {"ok": False, "reason": "bad_uri"}
    assert bad.headers["cache-control"] == "no-store"
    bad = client.get(fam_open.OPEN_PATH + fam_open.DESCRIBE_SUFFIX, params={"uri": "nope"})
    assert bad.status_code == 400 and bad.json()["reason"] == "bad_uri"
    paths = [getattr(r, "path", "") for r in client.app.router.routes]
    assert fam_open.OPEN_PATH in paths and fam_open.SCRIPT_PATH in paths
    catch_all = [i for i, p in enumerate(paths) if "{" in p and p.startswith("/{")]
    assert all(paths.index(fam_open.OPEN_PATH) < i for i in catch_all)


def test_family_links_describe_answers_without_the_memory(client, monkeypatch):
    from kafka_hoard.hoard_link import fam_open
    monkeypatch.setattr(fam_open, "_ask_memory", lambda uri, timeout_s: ("memory_unavailable", None))
    fam_open.forget()
    body = client.get(fam_open.OPEN_PATH + fam_open.DESCRIBE_SUFFIX, params={"uri": "hoard://links/link/l1"}).json()
    assert body["app"] == "links" and body["kind"] == "link" and body["known"] is False
    fam_open.forget()


def test_shipped_detail_page_enhances_family_links():
    bundle = "".join(p.read_text(encoding="utf-8") for p in (STATIC / "assets").glob("index-*.js"))
    assert "uri-links.js" in bundle and "doc-notes-links" in bundle


def test_shipped_detail_page_mounts_the_element():
    bundle = "".join(p.read_text(encoding="utf-8") for p in (STATIC / "assets").glob("index-*.js"))
    assert "hoard-related" in bundle and "related.js" in bundle and "hoard://kafka/document/" in bundle
    assert "text-from" not in bundle                      # the page never sends the paper's text
