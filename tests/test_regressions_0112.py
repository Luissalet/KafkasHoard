"""Regressions found by the review of 1 December 2026: units of periods, twin invoices, review attachments, edited titles and reminders."""

from __future__ import annotations

from datetime import date, timedelta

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
