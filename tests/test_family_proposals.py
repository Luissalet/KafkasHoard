"""An assistant leaves its changes on a paper; the person keeps some, discards others and takes one back."""

import pytest

TEXT = ("Mutua Alborada\nPóliza n.º HG-5580192\nSeguro de hogar\nFecha de emisión: 01/09/2026\nPrima anual: 312,40 €\nFecha de renovación: 20/02/2099\n")


@pytest.fixture
def paper(client, agent):
    return agent("doc_add_text", {"title": "Póliza", "text": TEXT})["documents"][0]["id"]


def call(client, name, arguments, **extra):
    r = client.post("/api/agent/call", json={"name": name, "arguments": {"reason": "Lo dice la carta", **arguments}, **extra},
                    headers={**client.bearer, "X-Agent-Id": "faustus", "X-Agent-Session": "s1"})
    assert r.status_code == 200, r.text
    return r.json()


def test_changes_wait_and_are_decided_one_by_one(client, paper):
    svc = client.svc
    before = svc.store.document(paper)
    renewal = next(t for t in svc.store.doc_deadlines(paper) if t["key"] == "renewal")
    uri = f"hoard://kafka/document/{paper}"
    pid = call(client, "proposal_open", {"uri": uri, "request": "Repasa la póliza"})["id"]
    call(client, "doc_update", {"doc": paper, "amount": 298.1, "notes": "Rebaja por fidelidad."})
    call(client, "deadline_update", {"deadline": renewal["id"], "date": "2099-02-18"})
    call(client, "deadline_add", {"title": "Pedir otra oferta", "date": "2098-12-01", "doc": paper})
    call(client, "proposal_ready", {"proposal": pid, "summary": "Tres cambios"})
    assert svc.store.document(paper)["amount"] == before["amount"]             # nothing touched yet
    assert len(svc.store.doc_deadlines(paper)) == 2

    got = client.get(f"/api/family/proposals/{pid}", headers=client.bearer).json()
    by_path = {c["path"].split("/")[0] + "/" + c["path"].split("/")[-1]: c for c in got["changes"]}
    amount, notes = by_path["amount/amount"], by_path["notes/notes"]
    date = by_path["deadlines/date"]
    added = next(c for c in got["changes"] if c["op"] == "insert")
    assert amount["label"] == "Importe" and date["label"].endswith("· fecha") and got["counts"]["pending"] == 4

    decide = lambda **ids: client.post(f"/api/family/proposals/{pid}/decide", json=ids, headers=client.bearer).json()  # noqa: E731
    answer = decide(keep=[amount["id"], added["id"]], discard=[notes["id"], date["id"]])
    assert answer["ok"] and not answer["failed"] and not answer["stale"], answer
    doc = svc.store.document(paper)
    assert (doc["amount"], doc["notes"]) == (298.1, "")
    assert svc.store.deadline(renewal["id"])["date"] == renewal["date"]
    assert any(t["title"] == "Pedir otra oferta" for t in svc.store.doc_deadlines(paper))

    undone = client.post(f"/api/family/proposals/{pid}/undo", json={"changes": [amount["id"]]}, headers=client.bearer).json()
    assert undone["ok"], undone
    assert svc.store.document(paper)["amount"] == before["amount"]


def test_a_deleted_deadline_comes_back_whole(client, paper):
    svc = client.svc
    renewal = next(t for t in svc.store.doc_deadlines(paper) if t["key"] == "renewal")
    made = call(client, "deadline_delete", {"deadline": renewal["id"], "confirm": True, "_mode": "propose"})["proposal"]
    assert svc.store.find_deadline(renewal["id"])
    client.post(f"/api/family/proposals/{made['id']}/decide", json={"keep": "all"}, headers=client.bearer)
    assert svc.store.find_deadline(renewal["id"]) is None
    client.post(f"/api/family/proposals/{made['id']}/undo", json={}, headers=client.bearer)
    back = svc.store.find_deadline(renewal["id"])
    assert [back[k] for k in ("title", "date", "basis", "key", "auto", "doc_id")] == [renewal[k] for k in ("title", "date", "basis", "key", "auto", "doc_id")]
