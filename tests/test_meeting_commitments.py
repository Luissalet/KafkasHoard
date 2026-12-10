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
