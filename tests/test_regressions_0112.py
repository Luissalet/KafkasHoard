"""Regressions found by the review of 1 December 2026: units of periods, twin invoices, review attachments, edited titles and reminders."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from conftest import tool
from docs import INSURANCE, T0
from helpers import run
from kafka_hoard.extract.periods import find_periods
from pdfmaker import make_pdf


def ingest(svc, text, title=""):
    return svc.engine.ingest_text(title or text.splitlines()[0], text)["document"]


# ------------------------------------------------------------------ «días de calendario» are calendar days
def test_calendar_days_keep_the_stated_unit():
    for text in ("plazo de 10 dias de calendario para presentar alegaciones", "plazo de 10 calendar days to respond",
                 "plazo de 10 dias naturales para alegar", "plazo de diez (10) dias de calendario"):
        [period] = find_periods(text)
        assert period.working is False, text
    [working] = find_periods("plazo de 10 dias habiles para alegar")
    assert working.working is True


def test_a_request_with_calendar_days_ends_on_the_calendar_day():
    ex = run("AGENCIA TRIBUTARIA\nRequerimiento\nFecha de notificacion: 05/10/2026\n"
             "Dispone de un plazo de 10 dias de calendario para presentar alegaciones.", today=date(2026, 10, 6))
    appeals = [d for d in ex.deadlines if d.kind == "appeal"]
    assert [d.date for d in appeals] == [date(2026, 10, 15)]

# ------------------------------------------------------------------ two invoices of the same amount are two payments
def _mail_with_pdfs(svc, fake_mail, mid, bodies):
    cache = svc.config.mail_cache_dir
    cache.mkdir(parents=True, exist_ok=True)
    attachments = []
    for name, body in bodies:
        path = cache / name
        path.write_bytes(make_pdf(body))
        attachments.append({"name": path.name, "path": str(path), "size": path.stat().st_size, "mime": "application/pdf"})
    fake_mail.messages = [{"message_id": mid, "subject": "Facturas", "text": "", "ts": T0 - 3600, "from_name": "Empresa Demo",
                           "attachments": attachments}]
    return tool(svc, "mail_scan")


def _invoice(ref, due):
    return (f"EMPRESA DEMO\nFactura n. {ref}\nFecha de emision: 02/10/2026\nFecha de vencimiento: {due}\n"
            "Base imponible: 100,00 EUR\nIVA: 21,00 EUR\nTotal factura: 121,00 EUR")


def test_distinct_invoices_of_the_same_amount_keep_both_payment_deadlines(svc, fake_mail):
    out = _mail_with_pdfs(svc, fake_mail, "two-invoices@example.invalid",
                          [("factura-AA-1001.pdf", _invoice("AA-1001", "15/10/2026")), ("factura-AA-1002.pdf", _invoice("AA-1002", "22/10/2026"))])
    assert out["documents_created"] == 2
    doc_ids = svc.store.mail("two-invoices@example.invalid")["doc_ids"]
    payments = [d for doc_id in doc_ids for d in svc.store.doc_deadlines(doc_id) if d["kind"] == "payment"]
    assert sorted((d["date"], d["state"]) for d in payments) == [("2026-10-15", "open"), ("2026-10-22", "open")]
    assert all(not (svc.store.document(i).get("facts") or {}).get("copy_of") for i in doc_ids)


# ------------------------------------------------------------------ an edited title survives a re-read
def test_a_title_only_edit_survives_reprocess(svc):
    doc = ingest(svc, INSURANCE)
    cancel = next(d for d in svc.store.doc_deadlines(doc["id"]) if d["key"] == "cancel_by")
    svc.engine.update_deadline(cancel["id"], {"title": "Cancelacion de ejemplo"})
    svc.engine.reprocess(doc["id"])
    after = svc.store.deadline(cancel["id"])
    assert after["title"] == "Cancelacion de ejemplo" and after["date"] == cancel["date"]


# ------------------------------------------------------------------ a reminder nobody received is tried again
def test_a_reminder_is_retried_after_every_channel_failed(svc, monkeypatch, clock):
    today = svc.engine.today().isoformat()
    deadline = tool(svc, "deadline_add", title="Aviso de prueba", date=today, remind=[0])["deadline"]
    attempts = []

    def send(event, channels):
        attempts.append(event["id"])
        return [{"channel": "hub", "ok": len(attempts) > 1, "error": "" if len(attempts) > 1 else "temporarily unavailable"}]

    monkeypatch.setattr(svc.engine.notifier, "send", send)
    first = svc.engine.run_reminders()
    assert first["sent"] == 0 and first["failed"] == 1 and svc.store.deadline(deadline["id"])["notified"] == []
    assert svc.engine.run_reminders()["sent"] == 0 and len(attempts) == 1          # it waits before trying again
    clock.advance(31 * 60)
    second = svc.engine.run_reminders()
    assert second["sent"] == 1 and len(attempts) == 2 and svc.store.deadline(deadline["id"])["notified"] == [0]
    assert svc.engine.run_reminders()["sent"] == 0 and len(attempts) == 2           # delivered once, never again


def test_a_channel_that_keeps_failing_is_tried_a_bounded_number_of_times(svc, monkeypatch, clock):
    tool(svc, "deadline_add", title="Aviso de prueba", date=svc.engine.today().isoformat(), remind=[0])
    attempts = []

    def send(event, channels):
        attempts.append(event["id"])
        return [{"channel": "hub", "ok": False, "error": "down"}]

    monkeypatch.setattr(svc.engine.notifier, "send", send)
    for _ in range(12):
        svc.engine.run_reminders()
        clock.advance(4 * 3600)
    soon = [a for a in attempts if a.startswith("soon:")]
    assert len(soon) == 4 and len(set(soon)) == 1                    # three retries, then it gives up
    assert len([n for n in svc.store.notifications(limit=200) if n["dedupe"].endswith(soon[0])]) == 4


def test_skipped_channels_are_not_failures_and_the_bus_still_hears_the_deadline(svc, monkeypatch, clock):
    tool(svc, "deadline_add", title="Aviso de prueba", date=svc.engine.today().isoformat(), remind=[0])
    attempts, bus = [], []
    monkeypatch.setattr(svc.engine.notifier, "send",
                        lambda event, channels: attempts.append(event["id"]) or [{"channel": c, "ok": False, "error": "disabled", "skipped": True} for c in channels])
    monkeypatch.setattr(svc.engine, "emit", lambda type_, data: bus.append(type_))
    for _ in range(3):
        svc.engine.run_reminders()
        clock.advance(3600)
    assert len(attempts) == 1 and bus.count("kafka.deadline.soon") == 1

# ------------------------------------------------------------------ old open deadlines never hide today's
def test_old_open_deadlines_do_not_block_todays_reminder(svc):
    today = svc.engine.today()
    old = (today - timedelta(days=30)).isoformat()
    for i in range(2001):
        svc.store.create_deadline(id=f"t_old{i:05d}", title=f"Old {i}", date=old, remind=[0], notified=["overdue"])
    target = tool(svc, "deadline_add", title="Vence hoy", date=today.isoformat(), remind=[0])["deadline"]
    assert svc.engine.run_reminders()["sent"] == 1
    assert svc.store.deadline(target["id"])["notified"] == [0]


# ------------------------------------------------------------------ a mail left for review can still be filed
def _review_image_mail(svc, fake_mail, mid):
    from PIL import Image

    cache = svc.config.mail_cache_dir
    cache.mkdir(parents=True, exist_ok=True)
    evidence = cache / f"{mid.split('@')[0]}.png"
    Image.effect_noise((320, 320), 30).save(evidence)
    assert evidence.stat().st_size >= 40_000
    fake_mail.messages = [{"message_id": mid, "subject": "Documentos", "text": "", "ts": T0 - 3600,
                           "attachments": [{"name": "scan.png", "path": str(evidence), "size": evidence.stat().st_size, "mime": "image/png"}]}]
    assert tool(svc, "mail_scan")["maybe"] == 1
    assert svc.store.mail(mid)["state"] == "new"
    return evidence


def test_review_can_file_an_image_attachment(svc, fake_mail):
    evidence = _review_image_mail(svc, fake_mail, "review-image@example.invalid")
    assert evidence.exists()                                   # kept while the mail waits in review
    assert tool(svc, "mail_accept", message_id="review-image@example.invalid")["documents"]
    assert not evidence.exists()                               # filed: the cached copy goes


def test_review_attachments_outlive_the_daily_cache_purge_and_go_once_ignored(svc, fake_mail, clock):
    import os

    evidence = _review_image_mail(svc, fake_mail, "review-later@example.invalid")
    os.utime(evidence, (clock.t - 3 * 86400, clock.t - 3 * 86400))
    svc.engine.housekeeping()
    assert evidence.exists()                                   # the mail is in review: kept although the file is old
    svc.engine.ignore_mail("review-later@example.invalid")
    assert evidence.exists()                                   # ignoring can be undone: the file waits for housekeeping
    svc.store.set_mail_state("review-later@example.invalid", "new")      # what undoing the ignore does
    assert tool(svc, "mail_accept", message_id="review-later@example.invalid")["documents"]
    assert not evidence.exists()                               # filed: nothing in review refers to it any more


def test_a_file_shared_by_two_mails_in_review_survives_either_of_them(svc, fake_mail, clock):
    from PIL import Image

    cache = svc.config.mail_cache_dir
    cache.mkdir(parents=True, exist_ok=True)
    shared = cache / "same-content.png"
    Image.effect_noise((320, 320), 30).save(shared)
    att = {"name": "scan.png", "path": str(shared), "size": shared.stat().st_size, "mime": "image/png"}
    fake_mail.messages = [{"message_id": f"{n}@example.invalid", "subject": "Documentos", "text": "", "ts": T0 - 3600 + i,
                           "attachments": [dict(att)]} for i, n in enumerate(("first", "second"))]
    assert tool(svc, "mail_scan")["maybe"] == 2
    svc.engine.ignore_mail("first@example.invalid")
    svc.engine.housekeeping()
    assert shared.exists()
    assert tool(svc, "mail_accept", message_id="second@example.invalid")["documents"]


def test_review_protection_follows_the_mail_not_the_file_age(svc, fake_mail, clock):
    import os

    evidence = _review_image_mail(svc, fake_mail, "reused@example.invalid")
    os.utime(evidence, (clock.t - 30 * 86400, clock.t - 30 * 86400))    # the helper reused an old file of the same content
    svc.engine.housekeeping()
    assert evidence.exists()
    clock.advance(15 * 86400)                                  # the mail itself is now past the review window
    svc.engine.housekeeping()
    assert not evidence.exists()


def test_the_message_for_a_mail_that_cannot_be_filed_follows_the_language(svc, fake_mail):
    from kafka_hoard.errors import KafkaError

    evidence = _review_image_mail(svc, fake_mail, "gone@example.invalid")
    evidence.unlink()
    from kafka_hoard.extract import texts

    with pytest.raises(KafkaError) as error:
        svc.engine.accept_mail("gone@example.invalid")
    assert error.value.message == texts.tr(svc.engine.lang(), "mail_nothing_to_file")


# ------------------------------------------------------------------ a mail date with an unknown zone is UTC, not local time
def test_eml_date_with_unknown_zone_keeps_the_utc_instant():
    from datetime import datetime, timezone

    from kafka_hoard.readers import read_eml

    raw = (b"From: Demo <demo@example.invalid>\r\nSubject: Requerimiento\r\nDate: Tue, 06 Oct 2026 23:30:00 -0000\r\n"
           b"Content-Type: text/plain; charset=utf-8\r\n\r\nTexto de prueba.\r\n")
    read = read_eml(raw)
    assert read.mail["ts"] == datetime(2026, 10, 6, 23, 30, tzinfo=timezone.utc).timestamp()


def _numbered(ref, due="15/10/2026"):
    return (f"EMPRESA DEMO\nNumero de factura: {ref}\nFecha de emision: 02/10/2026\nFecha de vencimiento: {due}\n"
            "Base imponible: 100,00 EUR\nIVA: 21,00 EUR\nTotal factura: 121,00 EUR")


def _payments(svc, mid):
    doc_ids = svc.store.mail(mid)["doc_ids"]
    docs = [svc.store.document(i) for i in doc_ids]
    return docs, [d for doc_id in doc_ids for d in svc.store.doc_deadlines(doc_id) if d["kind"] == "payment"]


def test_invoices_with_their_own_numbers_and_the_same_due_date_stay_apart(svc, fake_mail):
    _mail_with_pdfs(svc, fake_mail, "numbered@example.invalid", [("page-a.pdf", _numbered("AA-1001")), ("page-b.pdf", _numbered("AA-1002"))])
    docs, payments = _payments(svc, "numbered@example.invalid")
    assert sorted(d.get("ref") for d in docs) == ["AA-1001", "AA-1002"]
    assert [p["state"] for p in payments] == ["open", "open"]


def test_a_real_copy_folds_without_taking_a_different_invoice_with_it(svc, fake_mail):
    _mail_with_pdfs(svc, fake_mail, "copy-and-other@example.invalid",
                    [("factura-BB-1001.pdf", _numbered("BB-1001")), ("factura-BB-1001-copia.pdf", _numbered("BB-1001") + "\nCopia"),
                     ("factura-BB-1002.pdf", _numbered("BB-1002"))])
    docs, payments = _payments(svc, "copy-and-other@example.invalid")
    by_ref = {}
    for d in docs:
        by_ref.setdefault(d.get("ref"), []).append(d)
    assert len(by_ref["BB-1001"]) == 2 and sum(bool((d.get("facts") or {}).get("copy_of")) for d in by_ref["BB-1001"]) == 1
    assert not (by_ref["BB-1002"][0].get("facts") or {}).get("copy_of")
    assert sorted(p["state"] for p in payments) == ["dismissed", "open", "open"]


def test_announced_overdue_deadlines_do_not_hide_one_still_to_announce(svc):
    today = svc.engine.today()
    yesterday = (today - timedelta(days=1)).isoformat()
    for i in range(2000):
        svc.store.create_deadline(id=f"t_ann{i:05d}", title=f"Announced {i}", date=yesterday, remind=[0], notified=["overdue"])
    pending = svc.store.create_deadline(id="t_pending", title="Pendiente", date=(today - timedelta(days=3)).isoformat(), remind=[0])
    assert svc.engine.run_reminders()["overdue"] == 1
    assert "overdue" in svc.store.deadline(pending["id"])["notified"]
