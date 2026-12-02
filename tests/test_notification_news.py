from __future__ import annotations

from conftest import tool


def _logical(dedupe: str, row_id) -> str:
    return dedupe[len("retry:"):] if dedupe.startswith("retry:") else (dedupe or f"row:{row_id}")


def test_retries_of_one_notice_are_one_piece_of_news(svc, monkeypatch, clock):
    tool(svc, "deadline_add", title="Aviso de prueba", date=svc.engine.today().isoformat(), remind=[0])
    monkeypatch.setattr(svc.engine.notifier, "send", lambda event, channels: [{"channel": "hub", "ok": False, "error": "down"}])
    for _ in range(12):
        svc.engine.run_reminders()
        clock.advance(4 * 3600)
    rows = svc.store.notifications(limit=200)
    soon = [n for n in rows if "soon:" in n["dedupe"]]
    assert len(soon) == 4 and len({_logical(n["dedupe"], n["id"]) for n in soon}) == 1     # four attempts, one notice
    news = [n for n in svc.dashboard()["news"] if "soon:" in n["dedupe"]]
    assert len(news) == 1 and not news[0]["dedupe"].startswith("retry:")
    unseen = [n for n in rows if not n["seen"]]
    assert svc.store.counts()["unseen_notifications"] == len({_logical(n["dedupe"], n["id"]) for n in unseen}) < len(unseen)


def test_distinct_notices_still_count_apart(svc, monkeypatch, clock):
    tool(svc, "deadline_add", title="Primero", date=svc.engine.today().isoformat(), remind=[0])
    tool(svc, "deadline_add", title="Segundo", date=svc.engine.today().isoformat(), remind=[0])
    before = svc.store.counts()["unseen_notifications"]
    monkeypatch.setattr(svc.engine.notifier, "send", lambda event, channels: [{"channel": "hub", "ok": True}])
    svc.engine.run_reminders()
    assert svc.store.counts()["unseen_notifications"] == before + 2
    assert len([n for n in svc.dashboard()["news"] if "soon:" in n["dedupe"]]) == 2