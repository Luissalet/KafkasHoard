"""What is already stored when a new version opens it."""

import sqlite3

from kafka_hoard import db as dbmod


def _from_before(path, monkeypatch, steps):
    monkeypatch.setattr(dbmod, "MIGRATIONS", dbmod.MIGRATIONS[:steps])
    return dbmod.Database(path)


def test_only_the_titles_the_app_made_change_their_dots(tmp_path, monkeypatch):
    path, steps = tmp_path / "kafka.db", dbmod.MIGRATIONS.index(dbmod._titles_with_commas)
    whole = dbmod.MIGRATIONS
    old = _from_before(path, monkeypatch, steps)
    titles = {"d1": "Luz del Norte · Contrato", "d2": "InPost · pedido 123 · Factura · 2026-03", "d3": "Agua · 2026 · casa · ñ", "d4": "Factura · la del baño",
              "d5": "Casa de la playa · Contrato", "d6": "Coche · Factura · 2026-02"}
    facts = {"d5": '{"edited": ["title"]}', "d6": '{"title_given": true, "edited": []}'}         # a person's own titles
    for n, title in titles.items():
        old.execute("INSERT INTO documents(id, title, facts, created_ts, updated_ts) VALUES (?, ?, ?, 1, 1)", (n, title, facts.get(n, "{}")))
        old.execute("INSERT INTO deadlines(id, doc_id, title, date, kind, created_ts, updated_ts) VALUES (?, ?, ?, '2027-02-14', 'renewal', 1, 1)",
                    ("t" + n, n, f"Renovación de {title}"))
    old.execute("INSERT INTO deadlines(id, title, date, kind, created_ts, updated_ts) VALUES ('mine', 'Coche · ITV', '2027-03-01', 'itv', 1, 1)")
    old.execute("INSERT INTO deadlines(id, doc_id, title, date, kind, edited, created_ts, updated_ts) "
                "VALUES ('changed', 'd1', 'Llamar por Luz del Norte · Contrato', '2027-03-01', 'custom', 1, 1, 1)")
    old.conn.close()
    monkeypatch.setattr(dbmod, "MIGRATIONS", whole)

    now = dbmod.Database(path)
    made = {**titles, "d1": "Luz del Norte, Contrato", "d2": "InPost · pedido 123, Factura, 2026-03"}
    assert {r["id"]: r["title"] for r in now.query("SELECT id, title FROM documents")} == made
    assert {r["id"]: r["title"] for r in now.query("SELECT id, title FROM deadlines")} == {
        "mine": "Coche · ITV", "changed": "Llamar por Luz del Norte · Contrato", **{"t" + n: f"Renovación de {title}" for n, title in made.items()}}
    now.conn.close()
    kept = sqlite3.connect(tmp_path / f"kafka.db.before-v{steps}")
    assert dict(kept.execute("SELECT id, title FROM documents")) == titles
    kept.close()
    dbmod.Database(path).conn.close()                       # a second start changes nothing
    assert len(list(tmp_path.glob("*.before-v*"))) == 1
