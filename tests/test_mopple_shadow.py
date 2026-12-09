"""Document search against Mopple in shadow mode: the local answer never changes, the comparison is ids/counts/timings only.
Mopple is never contacted: every recall is a fake."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from urllib.parse import quote

import pytest

import docs
from conftest import tool
from kafka_hoard.errors import KafkaError
from kafka_hoard.mopple_shadow import LOG_NAME, Shadow, doc_id_of


def seed(svc):
    for text, title in ((docs.INSURANCE, "Poliza hogar"), (docs.FINE, "Multa velocidad"), (docs.RECEIPT, "Ticket aspirador"),
                        (docs.ITV, "ITV coche"), (docs.DNI, "DNI de Ana")):
        tool(svc, "doc_add_text", title=title, text=text)


def expected_uri(doc_id: str) -> str:     # the importer's rule, written out independently of the module under test
    return "hoard://kafka/document/" + quote(str(doc_id), safe="")


class FakeMopple:
    def __init__(self, hits=None, envelope=None, delay=0.0, raises=None):
        self.hits, self.envelope, self.delay, self.raises = hits, envelope, delay, raises
        self.calls: list[dict] = []
        self.gate = threading.Event()
        self.gate.set()

    def __call__(self, query, limit, timeout_s):
        self.calls.append({"query": query, "limit": limit, "timeout_s": timeout_s})
        self.gate.wait(5)
        if self.delay:
            time.sleep(self.delay)
        if self.raises:
            raise self.raises
        return self.envelope if self.envelope is not None else {"ok": True, "via": "mopple", "result": {"ok": True, "hits": self.hits or []}}


def log_rows(svc):
    path = svc.config.data_dir / LOG_NAME
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def use(svc, fake, backend="shadow"):
    svc.shadow._recall = fake
    svc.set_settings({"knowledge.backend": backend})


def test_default_is_local_and_touches_nothing(svc):
    seed(svc)
    fake = FakeMopple()
    svc.shadow._recall = fake
    assert svc.setting("knowledge.backend") == "local"
    result = tool(svc, "doc_search", query="velocidad")
    assert result["count"] >= 1
    assert fake.calls == [] and svc.shadow._thread is None and not (svc.config.data_dir / LOG_NAME).exists()
    assert svc.status()["knowledge"]["effective"] == "local" and svc.status()["knowledge"]["comparisons"] == 0


def test_shadow_returns_exactly_the_local_answer_and_records_a_comparison(svc):
    seed(svc)
    before = tool(svc, "doc_search", query="velocidad")
    ids = [r["doc_id"] for r in before["results"]]
    fake = FakeMopple(hits=[{"uri": expected_uri(i), "kind": "document"} for i in ids])
    use(svc, fake)
    after = tool(svc, "doc_search", query="velocidad")
    assert after == before
    assert svc.shadow.drain()
    (row,) = log_rows(svc)
    assert "query" not in row and row["query_sha"] == hashlib.sha256(b"velocidad").hexdigest()[:12] and row["query_len"] == 9
    assert row["local_ids"] == ids and row["mopple_ids"] == ids
    assert row["overlap_at_k"] == 1.0 and row["missing_in_mopple"] == [] and row["missing_in_local"] == [] and row["error"] == ""
    assert row["unmapped_mopple_uris"] == [] and row["local_ms"] >= 0 and row["mopple_ms"] >= 0
    assert len(fake.calls) == 1 and fake.calls[0]["timeout_s"] > 0
    summary = svc.status()["knowledge"]
    assert summary["effective"] == "shadow" and summary["comparisons"] == 1 and summary["mean_overlap"] == 1.0
    assert summary["errors"] == 0 and summary["mopple_reachable"] is True


def test_id_mapping_follows_the_importer_rule(svc):
    seed(svc)
    ids = [r["doc_id"] for r in tool(svc, "doc_search", query="velocidad")["results"]]
    odd = "d_a/b c%1"
    assert doc_id_of(expected_uri(odd)) == odd and doc_id_of(expected_uri(ids[0])) == ids[0]
    hits = [{"uri": expected_uri(odd)}, {"uri": "hoard://kafka/series/s_1"}, {"uri": "hoard://coase/source/x1"}, {"uri": expected_uri(ids[0])}]
    use(svc, FakeMopple(hits=hits))
    tool(svc, "doc_search", query="velocidad")
    assert svc.shadow.drain()
    (row,) = log_rows(svc)
    assert row["mopple_ids"] == [odd, ids[0]]                       # another app's document is ignored
    assert row["unmapped_mopple_uris"] == ["hoard://kafka/series/s_1"]
    assert row["missing_in_local"] == [odd] and row["missing_in_mopple"] == [i for i in ids if i != ids[0]]
    assert 0 < row["overlap_at_k"] < 1 or len(ids) == 1


def test_mopple_down_never_changes_the_answer_and_is_recorded(svc):
    seed(svc)
    before = tool(svc, "doc_search", query="velocidad")
    use(svc, FakeMopple(envelope={"ok": False, "kind": "hub_down", "error": "no hub", "via": "mopple"}))
    assert tool(svc, "doc_search", query="velocidad") == before
    assert svc.shadow.drain()
    (row,) = log_rows(svc)
    assert row["error"] == "hub_down" and row["overlap_at_k"] is None and row["mopple_ids"] == []
    summary = svc.status()["knowledge"]
    assert summary["errors"] == 1 and summary["last_error"] == "hub_down" and summary["mopple_reachable"] is False
    assert summary["mean_overlap"] is None


def test_a_raising_client_is_recorded_not_raised(svc):
    seed(svc)
    use(svc, FakeMopple(raises=RuntimeError("boom")))
    assert tool(svc, "doc_search", query="velocidad")["count"] >= 1
    assert svc.shadow.drain()
    assert "RuntimeError" in log_rows(svc)[0]["error"] and svc.status()["knowledge"]["errors"] == 1


def test_a_slow_mopple_does_not_delay_the_answer(svc):
    seed(svc)
    fake = FakeMopple()
    fake.gate.clear()                                               # Mopple hangs until released
    use(svc, fake)
    started = time.perf_counter()
    for _ in range(3):
        assert tool(svc, "doc_search", query="velocidad")["count"] >= 1
    assert time.perf_counter() - started < 2.0
    fake.gate.set()
    assert svc.shadow.drain()
    assert len(log_rows(svc)) == 3


def test_the_queue_is_bounded_and_drops_when_full(tmp_path):
    fake = FakeMopple()
    fake.gate.clear()
    shadow = Shadow(tmp_path, fake, queue_size=2)
    started = time.perf_counter()
    accepted = [shadow.submit(f"q{i}", ["d_1"], 1.0) for i in range(12)]
    assert time.perf_counter() - started < 1.0                       # submit never waits for the worker
    assert 2 <= sum(accepted) <= 3 and accepted.count(False) >= 9
    assert shadow.summary("shadow")["dropped"] == accepted.count(False)
    fake.gate.set()
    assert shadow.drain()
    assert len(log_rows_in(tmp_path)) == sum(accepted)
    shadow.close()


def log_rows_in(directory):
    path = directory / LOG_NAME
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def test_the_log_holds_ids_and_numbers_never_document_text(svc):
    seed(svc)
    use(svc, FakeMopple())
    for query in ("velocidad", "prima", "aspirador"):
        tool(svc, "doc_search", query=query)
    assert svc.shadow.drain()
    raw = (svc.config.data_dir / LOG_NAME).read_text(encoding="utf-8")
    rows = log_rows(svc)
    assert len(rows) == 3
    for row in rows:
        assert set(row) == {"ts", "query_sha", "query_len", "filtered", "lane", "local_ids", "mopple_ids", "overlap_at_k", "local_recall", "k",
                            "missing_in_mopple", "missing_in_local", "unmapped_mopple_uris", "local_ms", "mopple_ms", "error"}
        assert row["lane"] == "text"
    for query in ("velocidad", "prima", "aspirador"):
        assert query not in raw                                      # the query text is never persisted, only its short hash
    for title in ("Poliza hogar", "Multa velocidad", "Ticket aspirador", "ITV coche", "DNI de Ana"):
        assert title not in raw
    for text in (docs.INSURANCE, docs.FINE, docs.RECEIPT, docs.ITV, docs.DNI):
        for line in text.splitlines():
            if len(line.strip()) > 14:
                assert line.strip() not in raw
    assert "**" not in raw                                           # no snippet markup either


@pytest.mark.parametrize("extra,lane", [({}, "text"), ({"kind": "insurance"}, "filter_meta"), ({"year": "2026", "state": "ok"}, "filter_meta"),
                                        ({"issuer": "x"}, "filter_local"), ({"kind": "insurance", "issuer": "x"}, "filter_local"),
                                        ({"doc_ids": ["d_x"]}, "filter_local")])
def test_each_row_names_its_lane_and_the_central_call_is_never_filtered(svc, extra, lane):
    seed(svc)
    fake = FakeMopple()
    use(svc, fake)
    tool(svc, "doc_search", **{"query": "fecha", **extra})
    assert svc.shadow.drain()
    assert log_rows(svc)[-1]["lane"] == lane
    assert fake.calls and set(fake.calls[-1]) == {"query", "limit", "timeout_s"}   # no meta filter: Kafka's items carry none yet


def test_local_recall_is_the_share_of_the_local_documents_found(svc):
    seed(svc)
    local = tool(svc, "doc_search", query="fecha")
    ids = list(dict.fromkeys(r["doc_id"] for r in local["results"]))
    assert len(ids) >= 2
    use(svc, FakeMopple(hits=[{"uri": expected_uri(ids[0]), "kind": "document"}]))
    tool(svc, "doc_search", query="fecha")
    assert svc.shadow.drain()                       # the worker reads the recall when it runs: one fake at a time
    use(svc, FakeMopple(envelope={"ok": False, "kind": "timeout"}))
    tool(svc, "doc_search", query="fecha")
    assert svc.shadow.drain()
    use(svc, FakeMopple())
    tool(svc, "doc_search", query="zzzqqq")
    assert svc.shadow.drain()
    found, failed, empty = log_rows(svc)[-3:]
    assert found["local_recall"] == round(1 / len(ids), 4)
    assert failed["local_recall"] is None and failed["error"] == "timeout"
    assert empty["local_ids"] == [] and empty["local_recall"] is None


def test_the_default_recall_goes_through_the_public_client(monkeypatch):
    from kafka_hoard import mopple_shadow
    from kafka_hoard.hoard_link import fam_know
    seen = []
    monkeypatch.setattr(fam_know, "_read", lambda *a, **k: (_ for _ in ()).throw(AssertionError("private reader used")))
    monkeypatch.setattr(fam_know, "recall", lambda *a, **k: (seen.append((a, k)), {"ok": True, "result": {"hits": []}})[1])
    assert mopple_shadow._default_recall("fecha", 7, 1.5) == {"ok": True, "result": {"hits": []}}
    (args, kwargs), = seen
    assert args == ("fecha", {"sphere": "personal"}, ["document"])
    assert kwargs == {"limit": 7, "source_app": "kafka", "timeout_s": 1.5}


def test_the_log_is_capped(tmp_path):
    shadow = Shadow(tmp_path, FakeMopple(), max_lines=5)
    for i in range(260):
        shadow._append({"i": i})
    rows = log_rows_in(tmp_path)
    assert len(rows) <= 205 and rows[-1] == {"i": 259} and len(rows) >= 5


def test_the_backend_setting_is_validated(svc):
    assert svc.settings()["knowledge.backend"] == "local"
    for value in ("shadow", "mopple", "local"):
        assert svc.set_settings({"knowledge.backend": value})["knowledge.backend"] == value
    with pytest.raises(KafkaError):
        svc.set_settings({"knowledge.backend": "both"})
    assert svc.setting("knowledge.backend") == "local"
    svc.set_settings({"knowledge.backend": "mopple"})
    summary = svc.status()["knowledge"]
    assert summary["backend"] == "mopple" and summary["effective"] == "mopple" and "answered by Mopple" in summary["note"]


def test_mopple_backend_answers_instead_of_comparing(svc):
    seed(svc)
    before = tool(svc, "doc_search", query="velocidad")
    fake = FakeMopple()
    calls = []
    svc.mopple_read.passages = lambda arguments, timeout_s: (calls.append(arguments),          # Mopple finds nothing: the local answer
                                                             {"ok": True, "result": {"hits": [], "total": 0, "has_more": False}})[1]
    use(svc, fake, backend="mopple")
    assert tool(svc, "doc_search", query="velocidad") == before
    assert len(calls) == 1 and fake.calls == [] and log_rows(svc) == [] and svc.shadow._thread is None
    assert svc.status()["knowledge"]["last_fallback_reason"] == "empty"


def test_health_carries_the_block_from_memory(client, monkeypatch):
    """The hub's central memory panel reads /api/health first: the block is there, equal to /api/status, and costs no query."""
    health = client.get("/api/health").json()["knowledge"]
    assert health["backend"] == "local" and health["effective"] == "local" and health["comparisons"] == 0
    assert health["match"] == "strict" and health == client.get("/api/status").json()["knowledge"]
    client.svc.set_settings({"knowledge.backend": "shadow", "knowledge.match": "semantic"})

    def no_query(*args, **kwargs):
        raise AssertionError("the knowledge block must not read the settings table")
    with monkeypatch.context() as m:
        m.setattr(client.svc.db, "get_setting", no_query)
        block = client.svc.knowledge_summary()
    assert block["backend"] == "shadow" and block["effective"] == "shadow" and block["match"] == "semantic"
    assert client.get("/api/health").json()["knowledge"] == block


def test_undoing_a_knowledge_setting_reaches_the_health_block(client):
    from test_agent_accountability import agent_call, ok, undo
    ok(agent_call(client, "settings_set", {"values": {"knowledge.backend": "shadow"}}))
    assert client.get("/api/health").json()["knowledge"]["backend"] == "shadow"
    ok(undo(client, "s1", confirm=True))
    assert client.svc.setting("knowledge.backend") == "local"
    assert client.get("/api/health").json()["knowledge"]["backend"] == "local"
