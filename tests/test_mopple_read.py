"""doc_search with knowledge.backend = mopple. ``strict`` (default): Mopple orders the pages the local search matches, the answer
keeps the local shape and members. ``semantic``: the earlier rule (any word plus meaning, pages chosen by Kafka).
The local answer is the fallback. Mopple is never contacted: every recall is a fake."""

from __future__ import annotations

import json
import threading
from urllib.parse import quote

import pytest

import docs
from conftest import tool
from kafka_hoard import mopple_read
from kafka_hoard.errors import KafkaError
from kafka_hoard.mopple_shadow import LOG_NAME

QUERY = "fecha"                     # on every seeded document, as a whole word of the page text


def seed(svc):
    for text, title in ((docs.INSURANCE, "Poliza hogar"), (docs.FINE, "Multa velocidad"), (docs.RECEIPT, "Ticket aspirador"),
                        (docs.ITV, "ITV coche"), (docs.DNI, "DNI de Ana")):
        tool(svc, "doc_add_text", title=title, text=text)
    return {r["title"]: r["id"] for r in svc.store.db.query("SELECT id, title FROM documents")}


def uri(doc_id: str) -> str:        # the importer's rule, written out independently of the module under test
    return "hoard://kafka/document/" + quote(str(doc_id), safe="")


def hit(doc_id: str, page=1, also_in=()) -> dict:
    return {"uri": uri(doc_id), "kind": "document", "locator": f"page:{page}" if page else None,
            "also_in": [{"uri": uri(d), "locator": f"page:{p}"} for d, p in also_in]}


class FakeMopple:
    """The semantic rule's recall: (query, limit, timeout_s)."""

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


class FakePassages:
    """The strict rule's paged recall: (arguments, timeout_s). ``hits`` is the whole list; offset and limit slice it."""

    def __init__(self, hits=None, envelope=None, raises=None):
        self.hits, self.envelope, self.raises = list(hits or []), envelope, raises
        self.calls: list[dict] = []

    def __call__(self, arguments, timeout_s):
        self.calls.append({**arguments, "timeout_s": timeout_s})
        if self.raises:
            raise self.raises
        if self.envelope is not None:
            return self.envelope
        start, size = arguments["offset"], arguments["limit"]
        page = self.hits[start:start + size]
        return {"ok": True, "via": "mopple", "result": {"ok": True, "hits": page, "total": len(self.hits),
                                                        "has_more": start + len(page) < len(self.hits)}}


def never(*_args):
    raise AssertionError("Mopple must not be asked")


def use(svc, fake=None, passages=None, backend="mopple", match="strict"):
    svc.shadow._recall = fake or never
    svc.mopple_read.passages = passages or never
    svc.set_settings({"knowledge.backend": backend, "knowledge.match": match})


def local_answer(svc, **args):
    svc.set_settings({"knowledge.backend": "local"})
    return tool(svc, "doc_search", **{"query": QUERY, **args})


def knowledge(svc):
    return svc.status()["knowledge"]


def keys(answer):
    return [(r["doc_id"], r["page"]) for r in answer["results"]]


# ---------------------------------------------------------------------------------------------- strict (default)

def test_the_match_setting_is_validated(svc):
    assert svc.settings()["knowledge.match"] == "strict" and knowledge(svc)["match"] == "strict"
    assert svc.set_settings({"knowledge.match": "semantic"})["knowledge.match"] == "semantic"
    with pytest.raises(KafkaError):
        svc.set_settings({"knowledge.match": "fuzzy"})
    assert svc.setting("knowledge.match") == "semantic" and knowledge(svc)["match"] == "semantic"


def test_strict_keeps_the_local_answer_in_mopple_order(svc):
    seed(svc)
    local = local_answer(svc)
    assert local["count"] == 5
    rows = {(r["doc_id"], r["page"]): r for r in local["results"]}
    order = keys(local)[::-1]
    passages = FakePassages([hit(d, p) for d, p in order])
    use(svc, passages=passages)
    answer = tool(svc, "doc_search", query=QUERY)
    assert set(answer) == set(local) and answer["query"] == local["query"] and answer["count"] == 5
    assert keys(answer) == order                                                    # Mopple's order
    assert all(r == rows[(r["doc_id"], r["page"])] for r in answer["results"])      # the very same rows, local snippets
    (call,) = passages.calls
    assert call["query"] == QUERY and call["match"] == "all" and call["granularity"] == "passage" and call["order"] == "relevance"
    assert call["per_document"] == 20 and call["source_app"] == "kafka" and call["kinds"] == ["document"] and call["offset"] == 0
    assert call["scope"] == {"sphere": "personal"} and call["limit"] == 100 and call["as_of"] and 0 < call["timeout_s"] <= 2.5
    k = knowledge(svc)
    assert k["served_by_mopple"] == 1 and k["fallbacks"] == 0 and k["local_only"] == 0 and k["last_mopple_calls"] == 1
    assert k["unmatched_pages"] == 0 and k["last_mopple_ms"] is not None
    assert not (svc.config.data_dir / LOG_NAME).exists()                            # no shadow comparison in this mode


def test_strict_in_the_local_order_is_exactly_the_local_answer(svc):
    seed(svc)
    local = local_answer(svc)
    use(svc, passages=FakePassages([hit(d, p) for d, p in keys(local)]))
    assert tool(svc, "doc_search", query=QUERY) == local


def test_the_http_route_answers_the_same_way(client):
    seed(client.svc)
    local = local_answer(client.svc)
    order = keys(local)[::-1]
    use(client.svc, passages=FakePassages([hit(d, p) for d, p in order]))
    body = client.post("/api/ui/call", json={"name": "doc_search", "arguments": {"query": QUERY}}).json()
    assert keys(body) == order and body["count"] == 5
    assert set(body["results"][0]) == {"doc_id", "title", "issuer", "kind", "issue_date", "page", "snippet", "cite"}
    assert client.svc.status()["knowledge"]["served_by_mopple"] == 1


def test_pages_the_local_search_does_not_match_never_show(svc):
    ids = seed(svc)
    svc.store.db.execute("UPDATE documents SET state = 'archived' WHERE id = ?", (ids["DNI de Ana"],))
    local = local_answer(svc, query="velocidad")
    assert keys(local) == [(ids["Multa velocidad"], 1)]
    hits = [hit("d_gone"), {"uri": "hoard://kafka/series/r_1", "locator": "page:1"}, {"uri": "hoard://coase/source/x1", "locator": "page:1"},
            hit(ids["DNI de Ana"]), hit(ids["Poliza hogar"]), hit(ids["Multa velocidad"], page=None), hit(ids["Multa velocidad"], page=9),
            hit(ids["Multa velocidad"])]
    use(svc, passages=FakePassages(hits))
    assert tool(svc, "doc_search", query="velocidad") == local                     # meaning-only, archived, unknown: out
    k = knowledge(svc)
    assert k["served_by_mopple"] == 1 and k["unmatched_pages"] == 4                 # d_gone, archived DNI, policy, page 9


def test_identical_pages_in_also_in_count(svc):
    ids = seed(svc)
    local = local_answer(svc)
    first, *rest = keys(local)
    use(svc, passages=FakePassages([hit(first[0], first[1], also_in=rest)]))
    answer = tool(svc, "doc_search", query=QUERY)
    assert keys(answer) == [first, *rest] and answer["count"] == 5 and len(ids) == 5


def test_strict_reads_page_after_page_until_the_answer_is_full(svc, monkeypatch):
    seed(svc)
    local = local_answer(svc)
    monkeypatch.setattr(mopple_read, "PAGE_SIZE", 2)
    passages = FakePassages([hit("d_gone", 1), hit("d_gone", 2)] + [hit(d, p) for d, p in keys(local)])
    use(svc, passages=passages)
    assert tool(svc, "doc_search", query=QUERY, limit=3)["count"] == 3
    assert [c["offset"] for c in passages.calls] == [0, 2, 4]                       # stops once three local pages are in
    assert len({c["as_of"] for c in passages.calls}) == 1                           # one order for every call
    assert knowledge(svc)["last_mopple_calls"] == 3


def test_the_limit_caps_the_rows(svc):
    seed(svc)
    local = local_answer(svc)
    order = keys(local)[::-1]
    use(svc, passages=FakePassages([hit(d, p) for d, p in order]))
    answer = tool(svc, "doc_search", query=QUERY, limit=2)
    assert answer["count"] == 2 and keys(answer) == order[:2]


@pytest.mark.parametrize("extra", [{"kind": "other"}, {"state": "ok"}, {"year": "2026"}, {"issuer": "x"}])
def test_filters_are_applied_like_the_local_search(svc, extra):
    ids = seed(svc)
    svc.store.db.execute("UPDATE documents SET kind = 'other', state = 'ok', issue_date = '2026-01-01', issuer = 'X Corp', issuer_key = 'x corp' "
                         "WHERE id IN (?, ?)", (ids["ITV coche"], ids["Poliza hogar"]))
    svc.store._reindex_meta(ids["ITV coche"])
    svc.store._reindex_meta(ids["Poliza hogar"])
    local = local_answer(svc, **extra)
    every = local_answer(svc)
    assert 1 <= local["count"] <= every["count"]
    use(svc, passages=FakePassages([hit(d, p) for d, p in keys(every)[::-1]]))
    answer = tool(svc, "doc_search", **{"query": QUERY, **extra})
    assert sorted(keys(answer)) == sorted(keys(local)) and answer["count"] == local["count"]
    assert knowledge(svc)["served_by_mopple"] == 1


def test_doc_ids_keep_archived_documents_like_the_local_search(svc):
    ids = seed(svc)
    svc.store.db.execute("UPDATE documents SET state = 'archived' WHERE id = ?", (ids["DNI de Ana"],))
    chosen = [ids["DNI de Ana"], ids["ITV coche"], " ", ids["ITV coche"]]
    local = local_answer(svc, doc_ids=chosen)
    assert {d for d, _ in keys(local)} == {ids["DNI de Ana"], ids["ITV coche"]}
    use(svc, passages=FakePassages([hit(ids["ITV coche"]), hit(ids["Poliza hogar"]), hit(ids["DNI de Ana"])]))
    answer = tool(svc, "doc_search", query=QUERY, doc_ids=chosen)
    assert keys(answer) == [(ids["ITV coche"], 1), (ids["DNI de Ana"], 1)]


@pytest.mark.parametrize("query,reason", [
    ("5550012345", "lookup"), ("12/09/2026", "lookup"),
    ("zzqx flurble", "no_match"),
    ("coche", "title_or_issuer"),         # only in a title
    ("mapfre", "title_or_issuer"),        # in the page text and the issuer of one document, only the issuer of another
])
def test_searches_mopple_cannot_match_stay_local(svc, query, reason):
    ids = seed(svc)
    svc.store.db.execute("UPDATE documents SET issuer = 'Mapfre' WHERE id = ?", (ids["Multa velocidad"],))
    svc.store._reindex_meta(ids["Multa velocidad"])
    local = local_answer(svc, query=query)
    use(svc, passages=FakePassages([hit(d) for d in ids.values()]))
    assert tool(svc, "doc_search", query=query) == local
    k = knowledge(svc)
    assert k["local_only"] == 1 and k["local_only_reasons"][reason] == 1 and k["served_by_mopple"] == k["fallbacks"] == 0
    assert svc.mopple_read.passages.calls == []


def test_a_prefix_search_asks_for_the_words_the_stem_starts(svc):
    ids = seed(svc)
    tool(svc, "doc_add_text", title="Ticket aspiradora", text=docs.RECEIPT.replace("Aspirador", "Aspiradoras"))
    local = local_answer(svc, query="aspiradores fecha")        # stem "aspirador": a prefix of both words; AND with "fecha"
    assert local["count"] == 2
    order = keys(local)[::-1]
    passages = FakePassages([hit(ids["Poliza hogar"])] + [hit(d, p) for d, p in order])     # OR: the policy has "fecha" only
    use(svc, passages=passages)
    answer = tool(svc, "doc_search", query="aspiradores fecha")
    assert keys(answer) == order and answer["count"] == 2
    (call,) = passages.calls
    assert call["match"] == "text" and call["query"] == "aspirador aspiradoras fecha"
    k = knowledge(svc)
    assert k["served_by_mopple"] == 1 and k["prefix_expanded"] == 1 and k["unmatched_pages"] == 1


def test_a_stem_that_starts_too_many_words_stays_local(svc, monkeypatch):
    seed(svc)
    monkeypatch.setattr(mopple_read, "MAX_EXPANSIONS", 0)
    local = local_answer(svc, query="inspecciones")             # the stem "inspeccion" is a prefix of the page's word
    use(svc, passages=FakePassages([]))
    assert tool(svc, "doc_search", query="inspecciones") == local and local["count"] == 1
    assert knowledge(svc)["local_only_reasons"]["prefix"] == 1 and svc.mopple_read.passages.calls == []


def test_a_word_in_the_title_and_the_page_text_is_served(svc):
    ids = seed(svc)
    local = local_answer(svc, query="aspirador")
    use(svc, passages=FakePassages([hit(ids["Ticket aspirador"])]))
    assert tool(svc, "doc_search", query="aspirador") == local and knowledge(svc)["served_by_mopple"] == 1


@pytest.mark.parametrize("make,reason", [
    (lambda keys_: FakePassages(envelope={"ok": False, "kind": "hub_down", "error": "no hub", "via": "mopple"}), "error: hub_down"),
    (lambda keys_: FakePassages(raises=RuntimeError("boom")), "error: RuntimeError"),
    (lambda keys_: FakePassages(envelope=["not", "a", "dict"]), "error: bad_envelope"),
    (lambda keys_: FakePassages([]), "empty"),
    (lambda keys_: FakePassages([hit("d_gone")]), "empty"),
    (lambda keys_: FakePassages([hit(d, p) for d, p in keys_[:3]]), "incomplete"),     # Mopple's copy is behind
])
def test_strict_fallbacks_serve_the_local_answer(svc, make, reason):
    seed(svc)
    local = local_answer(svc)
    use(svc, passages=make(keys(local)))
    assert tool(svc, "doc_search", query=QUERY) == local
    k = knowledge(svc)
    assert k["fallbacks"] == 1 and k["last_fallback_reason"] == reason and k["served_by_mopple"] == 0


def test_too_many_calls_is_incomplete(svc, monkeypatch):
    seed(svc)
    local = local_answer(svc)
    monkeypatch.setattr(mopple_read, "PAGE_SIZE", 1)
    passages = FakePassages([hit("d_gone", n) for n in range(1, 6)] + [hit(d, p) for d, p in keys(local)])
    use(svc, passages=passages)
    assert tool(svc, "doc_search", query=QUERY) == local
    assert len(passages.calls) == mopple_read.MAX_CALLS and knowledge(svc)["last_fallback_reason"] == "empty"


def test_a_slow_mopple_falls_back_while_the_remote_call_is_pending(svc):
    seed(svc)
    local = local_answer(svc)
    gate = threading.Event()
    inner = FakePassages([hit(d, p) for d, p in keys(local)])
    use(svc, passages=lambda arguments, timeout_s: (gate.wait(5), inner(arguments, timeout_s))[1])
    svc.mopple_read.timeout_s = 0.2
    try:
        assert tool(svc, "doc_search", query=QUERY) == local
        assert not inner.calls
    finally:
        gate.set()
    k = knowledge(svc)
    assert k["fallbacks"] == 1 and k["last_fallback_reason"] == "timeout" and k["timeout_s"] == 0.2


def test_saturated_memory_search_keeps_serving_the_local_answer(svc):
    from concurrent.futures import ThreadPoolExecutor

    seed(svc)
    local = local_answer(svc)
    use(svc, passages=lambda *args: pytest.fail("a saturated search must stay local"))
    reader = svc.mopple_read
    reader.timeout_s = 15
    ready = threading.Barrier(mopple_read.WORKERS + 1)
    release = threading.Event()

    def occupy_slot():
        ready.wait(timeout=10)
        assert release.wait(10)

    with ThreadPoolExecutor(max_workers=mopple_read.WORKERS) as pool:
        running = [pool.submit(reader._remote, occupy_slot) for _ in range(mopple_read.WORKERS)]
        try:
            ready.wait(timeout=10)
            assert tool(svc, "doc_search", query=QUERY) == local
            assert knowledge(svc)["last_fallback_reason"] == "busy"
        finally:
            release.set()
        assert [f.result() for f in running] == [(None, "")] * mopple_read.WORKERS


def test_mopple_gets_the_content_words(svc):
    seed(svc)
    passages = FakePassages([])
    use(svc, passages=passages)
    tool(svc, "doc_search", query="la fecha de la inspeccion")
    assert passages.calls[0]["query"] == "fecha inspeccion"


def test_writes_are_untouched(svc):
    use(svc)
    tool(svc, "doc_add_text", title="Multa velocidad", text=docs.FINE)
    assert knowledge(svc)["served_by_mopple"] == 0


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


def test_default_passages_maps_every_argument_onto_the_public_client(monkeypatch):
    from kafka_hoard.hoard_link import fam_know
    seen = []
    monkeypatch.setattr(fam_know, "_read", lambda *a, **k: (_ for _ in ()).throw(AssertionError("private reader used")))
    monkeypatch.setattr(fam_know, "recall", lambda *a, **k: (seen.append((a, k)), {"ok": True})[1])
    arguments = {"query": "fecha", "scope": {"sphere": "personal"}, "kinds": ["document"], "source_app": "kafka", "as_of": "2026-12-09T00:00:00Z",
                 "granularity": "passage", "per_document": 20, "match": "all", "order": "relevance", "offset": 100, "limit": 100}
    assert mopple_read.default_passages(dict(arguments), 2.0) == {"ok": True}
    (args, kwargs), = seen
    assert args == ("fecha", {"sphere": "personal"}, ["document"], "2026-12-09T00:00:00Z", 100)
    assert kwargs == {"source_app": "kafka", "granularity": "passage", "per_document": 20, "match": "all", "order": "relevance",
                      "offset": 100, "options": None, "timeout_s": 2.0}
    seen.clear()
    mopple_read.default_passages({**arguments, "with_title": True}, 2.0)
    assert seen[0][1]["options"] == {"with_title": True}


def test_the_strict_read_sends_no_meta_filter(svc):
    ids = seed(svc)
    svc.store.db.execute("UPDATE documents SET kind = 'other'")
    for doc_id in ids.values():
        svc.store._reindex_meta(doc_id)
    passages = FakePassages([hit(d) for d in ids.values()])
    use(svc, passages=passages)
    assert tool(svc, "doc_search", query=QUERY, kind="other")["count"] >= 1
    assert len(passages.calls) == 1 and "meta" not in passages.calls[0] and knowledge(svc)["served_by_mopple"] == 1


def test_passage_pages_reads_hits_and_also_in():
    hits = [hit("d_a", 2, also_in=[("d_b", 3)]), {"uri": "hoard://kafka/document/d_c", "locator": "chars:0-10"},
            {"uri": "hoard://other/document/d_x", "locator": "page:1"}, {"uri": uri("d_a"), "locator": "page:2", "also_in": "bad"}]
    assert mopple_read.passage_pages(hits) == [("d_a", 2), ("d_b", 3), ("d_a", 2)]


# ---------------------------------------------------------------------------------------------- semantic

def test_semantic_answers_in_mopple_document_order(svc):
    seed(svc)
    local = local_answer(svc)
    rows = {r["doc_id"]: r for r in local["results"]}
    order = [r["doc_id"] for r in local["results"]][::-1]
    fake = FakeMopple([hit(i) for i in order])
    use(svc, fake, match="semantic")
    answer = tool(svc, "doc_search", query=QUERY)
    assert set(answer) == set(local) and answer["count"] == 5
    assert [r["doc_id"] for r in answer["results"]] == order
    assert all(r == rows[r["doc_id"]] for r in answer["results"])
    assert len(fake.calls) == 1 and fake.calls[0]["query"] == QUERY and 0 < fake.calls[0]["timeout_s"] <= 2.5
    k = knowledge(svc)
    assert k["match"] == "semantic" and k["served_by_mopple"] == 1 and k["local_only"] == 0


def test_semantic_lists_a_document_found_only_by_meaning(svc):
    ids = seed(svc)
    assert local_answer(svc, query="penalizacion conduccion")["count"] == 0
    use(svc, FakeMopple([hit(ids["Multa velocidad"]), hit(ids["Poliza hogar"], page=7)]), match="semantic")
    answer = tool(svc, "doc_search", query="penalizacion conduccion")
    assert [(r["doc_id"], r["page"]) for r in answer["results"]] == [(ids["Multa velocidad"], 1), (ids["Poliza hogar"], 1)]
    fine = answer["results"][0]
    assert fine["cite"] == f"[{ids['Multa velocidad']} · p. 1]" and fine["snippet"] and "**" not in fine["snippet"]


def test_strict_never_lists_a_document_found_only_by_meaning(svc):
    ids = seed(svc)
    local = local_answer(svc, query="penalizacion conduccion")
    use(svc, passages=FakePassages([hit(ids["Multa velocidad"])]))
    assert tool(svc, "doc_search", query="penalizacion conduccion") == local and local["count"] == 0
    assert knowledge(svc)["local_only_reasons"]["no_match"] == 1


def test_semantic_drops_unknown_archived_and_foreign_ids(svc):
    ids = seed(svc)
    svc.store.db.execute("UPDATE documents SET state = 'archived' WHERE id = ?", (ids["DNI de Ana"],))
    hits = [hit("d_gone"), {"uri": "hoard://kafka/series/r_1"}, {"uri": "hoard://coase/source/x1"}, hit(ids["DNI de Ana"]),
            hit(ids["Ticket aspirador"]), hit(ids["Ticket aspirador"]), hit(ids["Poliza hogar"], page=None)]
    use(svc, FakeMopple(hits), match="semantic")
    answer = tool(svc, "doc_search", query=QUERY)
    assert [r["doc_id"] for r in answer["results"]] == [ids["Ticket aspirador"], ids["Poliza hogar"]] and answer["count"] == 2


@pytest.mark.parametrize("fake,reason", [
    (FakeMopple(envelope={"ok": False, "kind": "hub_down", "error": "no hub", "via": "mopple"}), "error: hub_down"),
    (FakeMopple(raises=RuntimeError("boom")), "error: RuntimeError"),
    (FakeMopple([]), "empty"),
])
def test_semantic_fallbacks_serve_the_local_answer(svc, fake, reason):
    seed(svc)
    local = local_answer(svc)
    use(svc, fake, match="semantic")
    assert tool(svc, "doc_search", query=QUERY) == local
    assert knowledge(svc)["last_fallback_reason"] == reason


@pytest.mark.parametrize("extra,reason", [({"kind": "insurance"}, "filter"), ({"doc_ids": ["d_x"]}, "filter"),
                                          ({"query": "5550012345"}, "lookup")])
def test_semantic_filters_and_lookups_stay_local(svc, extra, reason):
    seed(svc)
    local = local_answer(svc, **extra)
    fake = FakeMopple([hit("d_x")])
    use(svc, fake, match="semantic")
    assert tool(svc, "doc_search", **{"query": QUERY, **extra}) == local and fake.calls == []
    assert knowledge(svc)["local_only_reasons"][reason] == 1
