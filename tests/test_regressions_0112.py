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