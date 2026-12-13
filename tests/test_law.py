"""The local legislation corpus: index from commit metadata, the article in force on a date, its history, the citations of a paper
frozen at its date and the warning when a cited article changes. Runs on a tiny git corpus built here (no network)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from conftest import Clock, FakeMail, build, make_config, tool
from kafka_hoard.law import article_key, norm_path, parse_reference

LPAC = "BOE-A-2015-10565"
LCS = "BOE-A-1980-22501"

FRONT = """---
title: "{title}"
identifier: "{id}"
---

# {title}

## TÍTULO PRELIMINAR

"""


def _commit(repo: Path, day: str, subject: str, body: str) -> None:
    env = {**os.environ, "GIT_AUTHOR_DATE": f"{day}T10:00:00", "GIT_COMMITTER_DATE": f"{day}T10:00:00",
           "GIT_AUTHOR_NAME": "corpus", "GIT_AUTHOR_EMAIL": "corpus@example.invalid", "GIT_COMMITTER_NAME": "corpus",
           "GIT_COMMITTER_EMAIL": "corpus@example.invalid"}
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True, env=env)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", subject, "-m", body], check=True, capture_output=True, env=env)


def _write(repo: Path, norm: str, title: str, articles: str) -> None:
    path = repo / norm_path(norm)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(FRONT.format(title=title, id=norm) + articles, encoding="utf-8")


def _trailer(norm: str, source: str, day: str, effective: str, affected: str, eli: str) -> str:
    return (f"Norm: {norm}\nDisposition: {source}\nDate: {day}\nSource: https://www.boe.es/eli/{eli}\n\nAffected articles: {affected}\n\n"
            f"Source-Id: {source}\nNorm-Id: {norm}\nSource-Date: {day}\nEffective-Date: {effective}")


@pytest.fixture
def corpus(tmp_path):
    repo = tmp_path / "legal"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    _write(repo, LPAC, "Ley 39/2015, de 1 de octubre, del Procedimiento Administrativo Común",
           "###### Artículo 30. Cómputo de plazos.\n\nLos plazos por días son hábiles (versión primera, prueba).\n\n"
           "###### Artículo 31. Registros.\n\nTexto del artículo 31 de prueba.\n")
    _commit(repo, "2015-10-02", "[new] Ley 39/2015, de 1 de octubre, del Procedimiento Administrativo Común",
            _trailer(LPAC, LPAC, "2015-10-02", "2016-10-02", "N/A", "es/l/2015/10/01/39"))
    _write(repo, LCS, "Ley 50/1980, de 8 de octubre, de Contrato de Seguro",
           "###### Artículo veintidós.\n\nEl tomador puede oponerse a la prórroga con un mes de antelación (prueba).\n")
    _commit(repo, "2016-01-01", "[bootstrap] Ley 50/1980, de 8 de octubre, de Contrato de Seguro",
            _trailer(LCS, LCS, "1980-10-17", "1980-11-17", "N/A", "es/l/1980/10/08/50"))
    _write(repo, LPAC, "Ley 39/2015, de 1 de octubre, del Procedimiento Administrativo Común",
           "###### Artículo 30. Cómputo de plazos.\n\nLos plazos por días son hábiles y se cuentan desde el día siguiente (versión segunda, prueba).\n\n"
           "###### Artículo 31. Registros.\n\nTexto del artículo 31 de prueba.\n")
    _commit(repo, "2019-12-20", "[reform] Ley de Procedimiento Administrativo Común — art. 30",
            _trailer(LPAC, "BOE-A-2019-99999", "2019-12-20", "2020-01-01", "Artículo 30", "es/l/2015/10/01/39"))
    return repo


@pytest.fixture
def lsvc(tmp_path, corpus, monkeypatch):
    monkeypatch.setenv("KAFKA_LAW_REPO", str(corpus))
    s = build(make_config(tmp_path / "app"), Clock(), FakeMail())
    s.law.index()
    yield s
    s.stop()


def test_article_keys_and_references():
    assert article_key("Artículo 30.") == "30"
    assert article_key("art. 9 bis") == "9 bis"
    assert article_key("artículo veintidós") == "22"
    assert article_key("Artículo treinta y tres") == "33"
    assert article_key("Disposición adicional tercera") == "disposicion adicional tercera"
    assert parse_reference("según la Ley 39/2015") == (["l"], 2015, "39")
    assert parse_reference("Real Decreto Legislativo 6/2015") == (["rdlg"], 2015, "6")
    assert parse_reference("Orden HFP/417/2017") == (["o"], 2017, "hfp417")


def test_find_article_in_force_and_history(lsvc):
    assert tool(lsvc, "kafka_law_find", query="Ley 39/2015")["norms"][0]["id"] == LPAC
    assert tool(lsvc, "kafka_law_find", query="lcs")["norms"][0]["id"] == LCS
    old = tool(lsvc, "kafka_law_article", norm="lpac", article="30", date="2018-05-01")
    assert "versión primera" in old["text"] and old["version"]["effective"] == "2016-10-02"
    assert old["changed_since"]["effective"] == "2020-01-01"
    new = tool(lsvc, "kafka_law_article", norm="Ley 39/2015", article="artículo 30", date="2021-01-01")
    assert "versión segunda" in new["text"] and new["changed_since"] is None and new["version"]["reform"] == "BOE-A-2019-99999"
    assert "prórroga" in tool(lsvc, "kafka_law_article", norm="Ley 50/1980", article="veintidós")["text"]
    listing = tool(lsvc, "kafka_law_article", norm=LPAC)
    assert [a["key"] for a in listing["articles"]] == ["30", "31"]
    history = tool(lsvc, "kafka_law_history", norm=LPAC, article="30")["versions"]
    assert [v["effective"] for v in history] == ["2016-10-02", "2020-01-01"]


def test_paper_cites_the_version_of_its_date_and_hears_of_changes(lsvc, corpus):
    text = "Resolución de prueba. Plazo de alegaciones conforme al artículo 30 de la Ley 39/2015, de 1 de octubre."
    doc = tool(lsvc, "doc_add_text", title="Notificación de prueba", text=text)["documents"][0]["id"]
    lsvc.store.update_document(doc, issue_date="2021-03-01")
    cited = tool(lsvc, "kafka_law_cite", doc=doc, text=True)
    row = next(c for c in cited["citations"] if c["norm"] == LPAC and c["article"] == "30")
    assert row["version_date"] == "2020-01-01" and row["origin"] == "text" and "versión segunda" in row["text"]
    assert tool(lsvc, "kafka_law_changes")["count"] == 0
    _write(corpus, LPAC, "Ley 39/2015, de 1 de octubre, del Procedimiento Administrativo Común",
           "###### Artículo 30. Cómputo de plazos.\n\nVersión tercera de prueba.\n\n###### Artículo 31. Registros.\n\nTexto del artículo 31 de prueba.\n")
    _commit(corpus, "2024-05-01", "[reform] Ley de Procedimiento Administrativo Común — art. 30",
            _trailer(LPAC, "BOE-A-2024-88888", "2024-05-01", "2024-05-02", "Artículo 30", "es/l/2015/10/01/39"))
    lsvc.law.index()
    changes = tool(lsvc, "kafka_law_changes", notify=True)
    assert changes["count"] == 1 and changes["changed"][0]["changed"]["effective"] == "2024-05-02" and changes["notified"] == 1
    assert "law_changed" in lsvc.notifier.types()
    again = tool(lsvc, "kafka_law_changes", notify=True)
    assert again["count"] == 1 and again["notified"] == 0          # the same change is told once
    manual = tool(lsvc, "kafka_law_cite", doc=doc, norm="lcs", article="22")
    assert any(c["origin"] == "manual" and c["norm"] == LCS for c in manual["citations"])
    cid = next(c["id"] for c in manual["citations"] if c["origin"] == "manual")
    assert tool(lsvc, "kafka_law_uncite", citation=cid)["removed"] == cid


def test_without_corpus_the_tools_say_how_to_get_it(tmp_path, monkeypatch):
    monkeypatch.setenv("KAFKA_LAW_REPO", str(tmp_path / "nothing"))
    s = build(make_config(tmp_path / "app2"), Clock(), FakeMail())
    try:
        status = tool(s, "kafka_law_status")
        assert status["available"] is False and status["norms"] == 0
        doc = tool(s, "doc_add_text", title="Papel de prueba", text="Texto de prueba.")["documents"][0]["id"]
        from kafka_hoard.errors import KafkaError
        with pytest.raises(KafkaError) as err:
            tool(s, "kafka_law_cite", doc=doc)
        assert err.value.code == "missing"
    finally:
        s.stop()
