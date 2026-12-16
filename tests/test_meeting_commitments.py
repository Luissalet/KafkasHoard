"""A commitment of meeting minutes is one deadline, whatever the path or the retries, and a date moved here goes back to its origin."""
from __future__ import annotations

from conftest import FakeMail, build, tool

ORIGIN = "hoard://talos/minutes/20261210-195750-4eea"   # a dated id whose digits pass a card check digit


def put(svc, day, *, request_id=None, state="planned"):
    return tool(svc, "agenda_put_milestone", v=1, request_id=request_id or f"talos-{day}-{state}", flow_id="talos.meeting-commitments",
                origin={"uri": ORIGIN, "locator": "action:k1", "revision": f"{day}|{state}"}, scope={"sphere": "personal"},
                project={"uri": ORIGIN, "revision": "1"},
                payload={"key": "k1", "caption": "Send the test sample (yo → Ana)", "start": f"{day}T09:00:00", "state": state,
                         "person": "Ana", "direction": "i_owe", "quote": "I send the sample"})


def test_a_commitment_is_one_deadline_and_moves_back_to_its_origin(config, clock):
    sent = []

    def family_call(app, tool_name, args, timeout=None):
        if tool_name == "minutes_get":
            return {"ok": True, "result": {"ok": True, "title": "Test", "date": "2031-01-01", "action_items": [
                {"id": "k1", "address": ORIGIN + "#action:k1", "text": "Send the test sample", "owner": "yo", "due": "2031-01-15"}]}}
        sent.append((app, tool_name, args))
        return {"ok": True, "result": {"status": "done", "request_id": args["request_id"], "details": {"passed_on": {"people": {"state": "done"}}}}}

    s = build(config, clock, FakeMail(), family_call=family_call)
    try:
        first = put(s, "2031-01-15")
        uri = first["result"]["uri"]
        assert first["status"] == "done" and first["details"]["action"] == "created"
        assert put(s, "2031-01-15") == first                      # lost answer: the same request is answered from its receipt
        moved = put(s, "2031-01-17")                               # corrected at the origin
        assert moved["result"]["uri"] == uri and moved["details"]["action"] == "rescheduled"
        # The pull path (minutes_get) reaches the same deadline.
        pulled = tool(s, "deadlines_from_minutes", minutes_id="20261210-195750-4eea")
        assert pulled["added"] == [] and pulled["skipped"][0]["deadline_id"] == uri.rsplit("/", 1)[1]
        rows = [d for d in s.store.deadlines(source="talos")]
        assert len(rows) == 1 and rows[0]["source_ref"] == ORIGIN + "#action:k1"
        assert tool(s, "deadline_get", deadline=rows[0]["id"])["deadline"]["source_ref"] == ORIGIN + "#action:k1"   # not masked

        # Moved here by the user: the origin hears it once, with the commitment's key and address.
        updated = s.engine.update_deadline(rows[0]["id"], {"date": "2031-01-20"})
        assert updated["origin_sync"]["status"] == "done"
        (app, tool_name, change), = sent
        assert (app, tool_name) == ("talos", "agenda_apply_change")
        assert change["payload"]["key"] == "k1" and change["payload"]["start"] == "2031-01-20"
        assert change["payload"]["original"]["uri"] == ORIGIN and change["origin"]["uri"] == uri
        # Talos passing the same date on later is not a new change and keeps one deadline.
        assert put(s, "2031-01-20")["details"]["action"] in ("updated", "kept_user_edits")
        assert len(s.store.deadlines(source="talos")) == 1 and len(sent) == 1
    finally:
        s.stop()


def test_a_change_the_origin_did_not_hear_waits_and_the_title_follows_the_origin(config, clock):
    answers, sent = [{"ok": False, "error": "closed"}], []

    def family_call(app, tool_name, args, timeout=None):
        sent.append(args)
        return answers.pop(0) if answers else {"ok": True, "result": {"status": "done", "request_id": args["request_id"], "details": {}}}

    s = build(config, clock, FakeMail(), family_call=family_call)
    try:
        did = put(s, "2031-01-15")["result"]["uri"].rsplit("/", 1)[1]
        assert s.engine.update_deadline(did, {"date": "2031-01-20"})["origin_sync"]["status"] == "pending"
        assert s.deadline_card(s.store.deadline(did))["origin_pending"]
        assert put(s, "2031-01-15", request_id="again")["details"]["due"] == "2031-01-20"     # the origin's old day does not undo it
        assert s.engine.resume_milestone_changes() == {"sent": 1, "pending": 0}
        assert sent[0]["request_id"] == sent[1]["request_id"] and not s.store.milestone_changes()

        # Moved here, but not renamed: a corrected owner at the origin reaches the title.
        request = {"v": 1, "request_id": "owner", "flow_id": "f", "origin": {"uri": ORIGIN, "locator": "action:k1", "revision": "3"},
                   "scope": {"sphere": "personal"}, "project": {"uri": ORIGIN, "revision": "1"},
                   "payload": {"key": "k1", "caption": "Send the test sample (Bruno)", "start": "2031-01-20T09:00:00", "state": "planned", "person": "Bruno"}}
        tool(s, "agenda_put_milestone", **request)
        row = s.store.deadline(did)
        assert (row["title"], row["date"]) == ("Send the test sample (Bruno)", "2031-01-20")

        # Dismissed here and confirmed; the origin reopens it.
        s.engine.update_deadline(did, {"state": "dismissed"})
        request["request_id"] = "reopened"
        tool(s, "agenda_put_milestone", **request)
        assert s.store.deadline(did)["state"] == "open" and len(s.store.deadlines(source="talos")) == 1
        # Deleted here: the same request brings it back instead of naming a deadline that is gone.
        s.store.delete_deadline(did)
        back = tool(s, "agenda_put_milestone", **request)
        assert s.store.find_deadline(back["result"]["uri"].rsplit("/", 1)[1])
    finally:
        s.stop()


def test_versions_of_the_minutes_are_filed_together_without_inventing_deadlines(config, clock):
    import hashlib

    texts = {n: f"# Acta: Taller\n\n- Versión: {n}\n\n## Acciones\n\n- [ ] **Ana**: enviar la muestra · para 2031-01-{14 + n}\n" for n in (1, 2)}

    def family_call(app, tool_name, args, timeout=None):
        assert (app, tool_name) == ("talos", "minutes_revision_get")
        return {"ok": True, "result": {"text": texts[args["revision"]], "filename": f"Acta Taller v{args['revision']}.md"}}

    s = build(config, clock, FakeMail(), family_call=family_call)
    try:
        dossier = tool(s, "kafka_dossier_prepare", question="Reunión: Taller")["reference"]

        def archive(n, previous=None):
            data = texts[n].encode()
            origin = {"uri": ORIGIN, "revision": str(n)}
            return tool(s, "archive_revision", request_id=f"acta-{n}", flow_id="f", origin=origin, scope={"sphere": "personal"}, project=origin,
                        payload={"dossier": dossier, "rendered": {"file": origin, "mime": "text/markdown", "sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)},
                                 "citations": [{"source": {**origin, "locator": "action:k1"}, "excerpt": "Yo envío la muestra"}], "previous": previous})

        first = archive(1)
        second = archive(2, first["result"])
        assert first["status"] == second["status"] == "done" and first["result"]["uri"] != second["result"]["uri"]
        assert s.store.deadlines() == []
        entries = s.engine.family_delivery_history(dossier=dossier["uri"].rsplit("/", 1)[1])
        assert entries[0]["comparison"] and entries[0]["request"]["payload"]["citations"][0]["source"]["locator"] == "action:k1"
        assert len(s.store.dossier(dossier["uri"].rsplit("/", 1)[1])["sources"]) == 2
    finally:
        s.stop()
