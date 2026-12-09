"""doc_search with knowledge.backend = mopple: Mopple ranks the documents, the local pages answer in the local shape,
the local answer is the fallback. Mopple is never contacted: every recall is a fake."""

from __future__ import annotations

import json
import threading
import time
from urllib.parse import quote

import pytest

import docs
from conftest import tool
from kafka_hoard.mopple_shadow import LOG_NAME

QUERY = "fecha"                     # on every seeded document


def seed(svc):
    for text, title in ((docs.INSURANCE, "Poliza hogar"), (docs.FINE, "Multa velocidad"), (docs.RECEIPT, "Ticket aspirador"),
                        (docs.ITV, "ITV coche"), (docs.DNI, "DNI de Ana")):
        tool(svc, "doc_add_text", title=title, text=text)
    return {r["title"]: r["id"] for r in svc.store.db.query("SELECT id, title FROM documents")}


def uri(doc_id: str) -> str:        # the importer's rule, written out independently of the module under test
    return "hoard://kafka/document/" + quote(str(doc_id), safe="")


def hit(doc_id: str, page=1) -> dict:
    return {"uri": uri(doc_id), "kind": "document", "locator": f"page:{page}" if page else None}


class FakeMopple:
    def __init__(self, hits=None, envelope=None, raises=None):
        self.hits, self.envelope, self.raises = hits or [], envelope, raises
        self.calls: list[dict] = []

    def __call__(self, query, limit, timeout_s):
        self.calls.append({"query": query, "limit": limit, "timeout_s": timeout_s})
        if self.raises:
            raise self.raises
        if self.envelope is not None:
            return self.envelope
        return {"ok": True, "via": "mopple", "result": {"ok": True, "hits": self.hits}}


def use(svc, fake, backend="mopple"):
    svc.shadow._recall = fake
    svc.set_settings({"knowledge.backend": backend})


def local_answer(svc, **args):
    svc.set_settings({"knowledge.backend": "local"})
    return tool(svc, "doc_search", **{"query": QUERY, **args})


def knowledge(svc):
    return svc.status()["knowledge"]


def test_the_answer_has_the_local_shape_in_mopple_order(svc):
    seed(svc)
    local = local_answer(svc)
    assert local["count"] == 5
    rows = {r["doc_id"]: r for r in local["results"]}
    order = [r["doc_id"] for r in local["results"]][::-1]
    fake = FakeMopple([hit(i) for i in order])
    use(svc, fake)
    answer = tool(svc, "doc_search", query=QUERY)
    assert set(answer) == set(local) and answer["query"] == local["query"] and answer["count"] == 5
    assert [r["doc_id"] for r in answer["results"]] == order                        # Mopple's order, not the local one
    assert all(r == rows[r["doc_id"]] for r in answer["results"])                   # hydrated: the very same rows
    assert len(fake.calls) == 1 and fake.calls[0]["query"] == QUERY and 0 < fake.calls[0]["timeout_s"] <= 2.5
    k = knowledge(svc)
    assert k["effective"] == "mopple" and k["served_by_mopple"] == 1 and k["fallbacks"] == 0 and k["last_fallback_reason"] == ""
    assert k["local_only"] == 0 and k["last_mopple_ms"] is not None and k["timeout_s"] == 2.5
    assert not (svc.config.data_dir / LOG_NAME).exists()                            # no shadow comparison in this mode


def test_the_http_route_answers_the_same_way(client):
    ids = seed(client.svc)
    order = [ids["ITV coche"], ids["Multa velocidad"]]
    client.svc.shadow._recall = FakeMopple([hit(i) for i in order])
    client.svc.set_settings({"knowledge.backend": "mopple"})
    body = client.post("/api/ui/call", json={"name": "doc_search", "arguments": {"query": QUERY}}).json()
    assert [r["doc_id"] for r in body["results"]] == order and body["count"] == 2
    assert set(body["results"][0]) == {"doc_id", "title", "issuer", "kind", "issue_date", "page", "snippet", "cite"}
    assert client.svc.status()["knowledge"]["served_by_mopple"] == 1


def test_unknown_archived_and_foreign_ids_drop_out(svc):
    ids = seed(svc)
    svc.store.db.execute("UPDATE documents SET state = 'archived' WHERE id = ?", (ids["DNI de Ana"],))
    hits = [hit("d_gone"), {"uri": "hoard://kafka/series/r_1"}, {"uri": "hoard://coase/source/x1"}, hit(ids["DNI de Ana"]),
            hit(ids["Ticket aspirador"]), hit(ids["Ticket aspirador"]), hit(ids["Poliza hogar"], page=None)]
    use(svc, FakeMopple(hits))
    answer = tool(svc, "doc_search", query=QUERY)
    assert [r["doc_id"] for r in answer["results"]] == [ids["Ticket aspirador"], ids["Poliza hogar"]] and answer["count"] == 2
    assert knowledge(svc)["served_by_mopple"] == 1


def test_a_document_found_only_by_meaning_cites_its_page_with_a_plain_excerpt(svc):
    ids = seed(svc)
    assert local_answer(svc, query="penalizacion conduccion")["count"] == 0
    use(svc, FakeMopple([hit(ids["Multa velocidad"]), hit(ids["Poliza hogar"], page=7)]))
    answer = tool(svc, "doc_search", query="penalizacion conduccion")      # no local match: Mopple found them by meaning
    assert [(r["doc_id"], r["page"]) for r in answer["results"]] == [(ids["Multa velocidad"], 1), (ids["Poliza hogar"], 1)]
    fine = answer["results"][0]
    assert fine["cite"] == f"[{ids['Multa velocidad']} · p. 1]" and fine["snippet"] and "**" not in fine["snippet"]
    assert knowledge(svc)["served_by_mopple"] == 1                                    # local was empty: Mopple's answer stands


def test_the_limit_caps_the_rows(svc):
    ids = seed(svc)
    use(svc, FakeMopple([hit(i) for i in ids.values()]))
    answer = tool(svc, "doc_search", query=QUERY, limit=2)
    assert answer["count"] == 2 and [r["doc_id"] for r in answer["results"]] == list(ids.values())[:2]


@pytest.mark.parametrize("fake,reason", [
    (FakeMopple(envelope={"ok": False, "kind": "hub_down", "error": "no hub", "via": "mopple"}), "error: hub_down"),
    (FakeMopple(raises=RuntimeError("boom")), "error: RuntimeError"),
    (FakeMopple(envelope=["not", "a", "dict"]), "error: bad_envelope"),
    (FakeMopple([]), "empty"),
    (FakeMopple([hit("d_gone"), {"uri": "hoard://coase/source/x1"}]), "empty"),
])
def test_fallbacks_serve_the_local_answer(svc, fake, reason):
    seed(svc)
    local = local_answer(svc)
    use(svc, fake)
    assert tool(svc, "doc_search", query=QUERY) == local
    k = knowledge(svc)
    assert k["fallbacks"] == 1 and k["last_fallback_reason"] == reason and k["served_by_mopple"] == 0


def test_a_slow_mopple_falls_back_within_the_threshold(svc):
    ids = seed(svc)
    local = local_answer(svc)
    gate = threading.Event()
    fake = FakeMopple([hit(ids["ITV coche"])])
    use(svc, lambda q, limit, timeout_s: (gate.wait(5), fake(q, limit, timeout_s))[1])
    svc.mopple_read.timeout_s = 0.2
    started = time.perf_counter()
    assert tool(svc, "doc_search", query=QUERY) == local
    assert time.perf_counter() - started < 1.5
    gate.set()
    k = knowledge(svc)
    assert k["fallbacks"] == 1 and k["last_fallback_reason"] == "timeout" and k["timeout_s"] == 0.2


def test_mopple_gets_the_content_words(svc):
    ids = seed(svc)
    fake = FakeMopple([hit(ids["ITV coche"])])
    use(svc, fake)
    tool(svc, "doc_search", query="la fecha de la inspeccion")
    assert fake.calls[0]["query"] == "fecha inspeccion"


@pytest.mark.parametrize("extra", [{"kind": "insurance"}, {"issuer": "mapfre"}, {"state": "ok"}, {"year": "2026"},
                                   {"doc_ids": ["d_x"]}, {"query": "5550012345"}, {"query": "12/09/2026"}])
def test_filters_and_lookups_stay_local(svc, extra):
    seed(svc)
    local = local_answer(svc, **extra)
    fake = FakeMopple([hit("d_x")])
    use(svc, fake)
    assert tool(svc, "doc_search", **{"query": QUERY, **extra}) == local and fake.calls == []
    k = knowledge(svc)
    assert k["local_only"] == 1 and k["fallbacks"] == 0 and k["served_by_mopple"] == 0


def test_local_and_shadow_never_use_the_reader(svc):
    ids = seed(svc)
    before = local_answer(svc)
    fake = FakeMopple([hit(ids["ITV coche"])])
    for backend in ("local", "shadow"):
        use(svc, fake, backend=backend)
        assert tool(svc, "doc_search", query=QUERY) == before                      # the local answer, unchanged
    assert svc.shadow.drain()
    k = knowledge(svc)
    assert k["served_by_mopple"] == k["fallbacks"] == k["local_only"] == 0
    assert len(fake.calls) == 1                                                     # the one shadow comparison
    (row,) = [json.loads(line) for line in (svc.config.data_dir / LOG_NAME).read_text(encoding="utf-8").splitlines()]
    assert row["mopple_ids"] == [ids["ITV coche"]] and k["mean_local_recall"] == 0.2  # one of the five local documents


def test_writes_are_untouched(svc):
    fake = FakeMopple()
    use(svc, fake)
    tool(svc, "doc_add_text", title="Multa velocidad", text=docs.FINE)
    assert fake.calls == [] and knowledge(svc)["served_by_mopple"] == 0