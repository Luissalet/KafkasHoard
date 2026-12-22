"""SQLite connection (WAL) and ordered schema migrations."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Callable, Union

from . import model as M
from .hoard_link.sqlkit import keep_before, rewrites


def _titles_with_commas(conn: sqlite3.Connection) -> None:
    """The titles the app made used to join their parts with a dot («Luz del Norte · Contrato · 2026-02»); now with commas.
    Only the parts it added, the kind of paper and what follows: a name, a subject or a title somebody typed keep theirs, and
    so do the deadlines somebody changed."""
    labels = {label for names in M.KIND_LABELS.values() for label in names.values()}
    for row in conn.execute("SELECT id, title, facts FROM documents WHERE title LIKE '% · %'").fetchall():
        try:
            facts = json.loads(row["facts"] or "{}")
        except ValueError:
            facts = {}
        if isinstance(facts, dict) and (facts.get("title_given") or "title" in (facts.get("edited") or [])):
            continue                                   # somebody wrote it, even if it looks like one of the app's
        parts = row["title"].split(" · ")
        at = next((n for n, part in enumerate(parts) if n and part in labels), 0)
        if not at or len(parts) - at > 2:              # the kind goes last, or before one reference or month
            continue
        title = ", ".join([" · ".join(parts[:at]), *parts[at:]])
        conn.execute("UPDATE documents SET title = ? WHERE id = ?", (title, row["id"]))
        conn.execute("UPDATE deadlines SET title = REPLACE(title, ?, ?) WHERE doc_id = ? AND edited = 0", (row["title"], title, row["id"]))


MIGRATIONS: list[Union[str, Callable[[sqlite3.Connection], None]]] = [
    # 1: settings, documents, pages (+ FTS5), deadlines, series, mails, watched files, notifications, runs
    """
    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE series (
      id TEXT PRIMARY KEY,
      kind TEXT NOT NULL DEFAULT '',
      issuer_key TEXT NOT NULL DEFAULT '',
      ref TEXT NOT NULL DEFAULT '',
      label TEXT NOT NULL DEFAULT '',
      created_ts REAL NOT NULL
    );
    CREATE INDEX series_key ON series(issuer_key, ref, kind);
    CREATE TABLE documents (
      id TEXT PRIMARY KEY,
      title TEXT NOT NULL DEFAULT '',
      kind TEXT NOT NULL DEFAULT 'other',
      issuer TEXT NOT NULL DEFAULT '',
      issuer_key TEXT NOT NULL DEFAULT '',
      ref TEXT NOT NULL DEFAULT '',
      amount REAL,
      currency TEXT NOT NULL DEFAULT '',
      issue_date TEXT NOT NULL DEFAULT '',
      period_from TEXT NOT NULL DEFAULT '',
      period_to TEXT NOT NULL DEFAULT '',
      item TEXT NOT NULL DEFAULT '',
      file_sha TEXT NOT NULL DEFAULT '',
      file_ext TEXT NOT NULL DEFAULT '',
      file_name TEXT NOT NULL DEFAULT '',
      mime TEXT NOT NULL DEFAULT '',
      size INTEGER NOT NULL DEFAULT 0,
      pages INTEGER NOT NULL DEFAULT 0,
      ocr INTEGER NOT NULL DEFAULT 0,
      source TEXT NOT NULL DEFAULT 'upload',
      source_ref TEXT NOT NULL DEFAULT '',
      mail_subject TEXT NOT NULL DEFAULT '',
      mail_from TEXT NOT NULL DEFAULT '',
      received_ts REAL,
      state TEXT NOT NULL DEFAULT 'review',
      confidence INTEGER NOT NULL DEFAULT 0,
      series_id TEXT REFERENCES series(id) ON DELETE SET NULL,
      tags TEXT NOT NULL DEFAULT '[]',
      notes TEXT NOT NULL DEFAULT '',
      facts TEXT NOT NULL DEFAULT '{}',
      created_ts REAL NOT NULL,
      updated_ts REAL NOT NULL
    );
    CREATE INDEX documents_sha ON documents(file_sha);
    CREATE INDEX documents_issuer ON documents(issuer_key, kind);
    CREATE INDEX documents_state ON documents(state, created_ts);
    CREATE INDEX documents_series ON documents(series_id);
    CREATE INDEX documents_source ON documents(source, source_ref);
    CREATE TABLE pages (
      doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
      page INTEGER NOT NULL,
      text TEXT NOT NULL DEFAULT '',
      PRIMARY KEY (doc_id, page)
    );
    CREATE VIRTUAL TABLE pages_fts USING fts5(title, issuer, text, doc_id UNINDEXED, page UNINDEXED, tokenize = 'unicode61 remove_diacritics 2');
    CREATE TABLE deadlines (
      id TEXT PRIMARY KEY,
      doc_id TEXT REFERENCES documents(id) ON DELETE CASCADE,
      kind TEXT NOT NULL DEFAULT 'custom',
      title TEXT NOT NULL DEFAULT '',
      date TEXT NOT NULL,
      basis TEXT NOT NULL DEFAULT '',
      evidence TEXT NOT NULL DEFAULT '',
      page INTEGER,
      confidence INTEGER NOT NULL DEFAULT 70,
      state TEXT NOT NULL DEFAULT 'open',
      remind TEXT NOT NULL DEFAULT '[]',
      notified TEXT NOT NULL DEFAULT '[]',
      amount REAL,
      recurring TEXT NOT NULL DEFAULT 'none',
      key TEXT NOT NULL DEFAULT '',
      auto INTEGER NOT NULL DEFAULT 0,
      edited INTEGER NOT NULL DEFAULT 0,
      archived INTEGER NOT NULL DEFAULT 0,
      notes TEXT NOT NULL DEFAULT '',
      created_ts REAL NOT NULL,
      updated_ts REAL NOT NULL,
      done_ts REAL
    );
    CREATE INDEX deadlines_open ON deadlines(state, date);
    CREATE INDEX deadlines_doc ON deadlines(doc_id);
    CREATE TABLE mails (
      message_id TEXT PRIMARY KEY,
      ts REAL,
      from_address TEXT NOT NULL DEFAULT '',
      from_name TEXT NOT NULL DEFAULT '',
      subject TEXT NOT NULL DEFAULT '',
      account TEXT NOT NULL DEFAULT '',
      kind TEXT NOT NULL DEFAULT 'noise',
      score INTEGER NOT NULL DEFAULT 0,
      state TEXT NOT NULL DEFAULT 'new',
      doc_ids TEXT NOT NULL DEFAULT '[]',
      snippet TEXT NOT NULL DEFAULT '',
      body TEXT NOT NULL DEFAULT '',
      attachments TEXT NOT NULL DEFAULT '[]',
      reasons TEXT NOT NULL DEFAULT '[]',
      created_ts REAL NOT NULL
    );
    CREATE INDEX mails_kind ON mails(kind, state, ts);
    CREATE TABLE files_seen (
      path TEXT PRIMARY KEY,
      mtime REAL NOT NULL,
      size INTEGER NOT NULL,
      sha TEXT NOT NULL DEFAULT '',
      ts REAL NOT NULL
    );
    CREATE TABLE notifications (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      ts REAL NOT NULL,
      doc_id TEXT,
      deadline_id TEXT,
      type TEXT NOT NULL,
      severity TEXT NOT NULL DEFAULT 'medium',
      title TEXT NOT NULL DEFAULT '',
      body TEXT NOT NULL DEFAULT '',
      results TEXT NOT NULL DEFAULT '[]',
      dedupe TEXT NOT NULL DEFAULT '',
      seen INTEGER NOT NULL DEFAULT 0
    );
    CREATE INDEX notifications_ts ON notifications(ts);
    CREATE INDEX notifications_dedupe ON notifications(dedupe);
    CREATE TABLE runs (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      ts REAL NOT NULL,
      kind TEXT NOT NULL,
      ref TEXT NOT NULL DEFAULT '',
      ok INTEGER NOT NULL DEFAULT 1,
      duration_ms INTEGER NOT NULL DEFAULT 0,
      detail TEXT NOT NULL DEFAULT ''
    );
    CREATE INDEX runs_ts ON runs(ts);
    """,
    # 2: deadlines kept for another app of the family (source + external_key), with the basis and rule it sends
    """
    ALTER TABLE deadlines ADD COLUMN source TEXT NOT NULL DEFAULT '';
    ALTER TABLE deadlines ADD COLUMN external_key TEXT NOT NULL DEFAULT '';
    ALTER TABLE deadlines ADD COLUMN ext_date TEXT NOT NULL DEFAULT '';
    ALTER TABLE deadlines ADD COLUMN rule TEXT NOT NULL DEFAULT '';
    ALTER TABLE deadlines ADD COLUMN url TEXT NOT NULL DEFAULT '';
    CREATE UNIQUE INDEX deadlines_external ON deadlines(source, external_key) WHERE external_key != '';
    """,
    # 3: the record a deadline came from (hoard:// uri) and the hub's id of a mail that was read through the gateway
    """
    ALTER TABLE deadlines ADD COLUMN source_ref TEXT NOT NULL DEFAULT '';
    ALTER TABLE mails ADD COLUMN hub_id TEXT NOT NULL DEFAULT '';
    """,
    # 4: immutable PrintCraft outputs linked to their source document/revision
    """
    CREATE TABLE printcraft_artifacts (
      artifact_id TEXT PRIMARY KEY,
      source_doc_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
      parent_artifact_id TEXT REFERENCES printcraft_artifacts(artifact_id) ON DELETE SET NULL,
      path TEXT NOT NULL,
      source_sha TEXT NOT NULL DEFAULT '',
      output_sha TEXT NOT NULL,
      engine_release TEXT NOT NULL,
      operation TEXT NOT NULL,
      created_ts REAL NOT NULL
    );
    CREATE INDEX printcraft_artifacts_source ON printcraft_artifacts(source_doc_id, created_ts);
    """,
    # 5: document dossiers: a question, the source versions (text hashes) each section was built from, and the sections
    """
    CREATE TABLE dossiers (
      id TEXT PRIMARY KEY,
      question TEXT NOT NULL,
      lang TEXT NOT NULL DEFAULT 'es',
      max_passages INTEGER NOT NULL DEFAULT 6,
      sources TEXT NOT NULL DEFAULT '[]',
      sections TEXT NOT NULL DEFAULT '{}',
      synthesis TEXT NOT NULL DEFAULT '{}',
      conclusion TEXT NOT NULL DEFAULT '{}',
      created_ts REAL NOT NULL,
      updated_ts REAL NOT NULL
    );
    CREATE INDEX dossiers_updated ON dossiers(updated_ts);
    """,
    # 6: the structured version of OCR'd pages (Markdown, blocks in reading order, tables as rows, language), JSON per page
    """
    CREATE TABLE page_structure (
      doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
      page INTEGER NOT NULL,
      data TEXT NOT NULL DEFAULT '{}',
      created_ts REAL NOT NULL DEFAULT 0,
      PRIMARY KEY (doc_id, page)
    );
    """,
    # 7: confirmed family handoffs, including the citation and revision at the time of delivery
    """
    CREATE TABLE family_deliveries (
      request_id TEXT PRIMARY KEY,
      operation TEXT NOT NULL,
      fingerprint TEXT NOT NULL,
      dossier_id TEXT NOT NULL,
      object_uri TEXT NOT NULL,
      request TEXT NOT NULL,
      response TEXT NOT NULL
    );
    CREATE INDEX family_deliveries_object ON family_deliveries(object_uri);
    CREATE INDEX family_deliveries_dossier ON family_deliveries(dossier_id);
    """,
    # 8: outgoing document handoffs that can be resumed from the family workspace
    """
    CREATE TABLE family_pending (
      id TEXT PRIMARY KEY,
      doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
      operation TEXT NOT NULL,
      attempt TEXT NOT NULL,
      arguments TEXT NOT NULL,
      phase TEXT NOT NULL DEFAULT '',
      updated_ts REAL NOT NULL
    );
    """,
    # 9: documents kept as proof of individual deadline occurrences
    """
    CREATE TABLE deadline_proofs (
      deadline_id TEXT NOT NULL REFERENCES deadlines(id) ON DELETE CASCADE,
      doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
      page INTEGER NOT NULL,
      occurrence TEXT NOT NULL,
      revision TEXT NOT NULL,
      created_ts REAL NOT NULL,
      PRIMARY KEY (deadline_id, doc_id, page, occurrence)
    );
    CREATE INDEX deadline_proofs_document ON deadline_proofs(doc_id);
    """,
    # 10: explicitly saved searches, distinct from browsing history
    """
    CREATE TABLE saved_searches (
      id TEXT PRIMARY KEY,
      area TEXT NOT NULL,
      name TEXT NOT NULL,
      parameters TEXT NOT NULL,
      updated_ts REAL NOT NULL,
      UNIQUE (area, name)
    );
    """,
    # 11: the local legislation corpus: an index of its norms (from the commit metadata) and the norms each paper cites, frozen at its date
    """
    CREATE TABLE law_norms (
      id TEXT PRIMARY KEY,
      dir TEXT NOT NULL DEFAULT 'es',
      eli TEXT NOT NULL DEFAULT '',
      eli_type TEXT NOT NULL DEFAULT '',
      year INTEGER,
      number TEXT NOT NULL DEFAULT '',
      title TEXT NOT NULL DEFAULT '',
      title_fold TEXT NOT NULL DEFAULT '',
      versions INTEGER NOT NULL DEFAULT 0,
      first_date TEXT NOT NULL DEFAULT '',
      last_date TEXT NOT NULL DEFAULT '',
      last_commit TEXT NOT NULL DEFAULT ''
    );
    CREATE INDEX law_norms_number ON law_norms(eli_type, year, number);
    CREATE TABLE law_citations (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
      norm_id TEXT NOT NULL,
      article TEXT NOT NULL DEFAULT '',
      origin TEXT NOT NULL DEFAULT 'manual',
      note TEXT NOT NULL DEFAULT '',
      as_of TEXT NOT NULL DEFAULT '',
      version_commit TEXT NOT NULL DEFAULT '',
      version_date TEXT NOT NULL DEFAULT '',
      text_sha TEXT NOT NULL DEFAULT '',
      heading TEXT NOT NULL DEFAULT '',
      changed_commit TEXT NOT NULL DEFAULT '',
      changed_date TEXT NOT NULL DEFAULT '',
      created_ts REAL NOT NULL,
      UNIQUE (doc_id, norm_id, article)
    );
    CREATE INDEX law_citations_norm ON law_citations(norm_id);
    """,
    # 12: a change made here to a commitment another app owns, kept until that app confirms it
    """
    CREATE TABLE milestone_changes (
      deadline_id TEXT PRIMARY KEY REFERENCES deadlines(id) ON DELETE CASCADE,
      request_id TEXT NOT NULL,
      request TEXT NOT NULL,
      error TEXT NOT NULL DEFAULT '',
      updated_ts REAL NOT NULL
    );
    """,
    """
    CREATE TABLE letters (
      id TEXT PRIMARY KEY,
      doc_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
      deadline_id TEXT REFERENCES deadlines(id) ON DELETE SET NULL,
      kind TEXT NOT NULL,
      subject TEXT NOT NULL DEFAULT '',
      to_name TEXT NOT NULL DEFAULT '',
      to_address TEXT NOT NULL DEFAULT '',
      place TEXT NOT NULL DEFAULT '',
      date TEXT NOT NULL DEFAULT '',
      body TEXT NOT NULL DEFAULT '',
      reasons TEXT NOT NULL DEFAULT '[]',
      attachments TEXT NOT NULL DEFAULT '[]',
      state TEXT NOT NULL DEFAULT 'draft',
      sent_on TEXT,
      channel TEXT NOT NULL DEFAULT '',
      result TEXT NOT NULL DEFAULT '{}',
      created_ts REAL NOT NULL,
      updated_ts REAL NOT NULL
    );
    CREATE INDEX letters_state ON letters(state, updated_ts);
    CREATE INDEX letters_doc ON letters(doc_id);
    """,
    _titles_with_commas,
]


class Database:
    """One connection shared by every thread, guarded by a re-entrant lock.

    The app is the only writer; the MCP bridge never opens this file.
    """

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.migrate()

    def migrate(self) -> None:
        with self.lock:
            self.conn.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
            row = self.conn.execute("SELECT MAX(version) AS v FROM schema_version").fetchone()
            current = row["v"] or 0
            if current and any(rewrites(step) for step in MIGRATIONS[current:]):
                keep_before(self.path, current)
            for index, step in enumerate(MIGRATIONS, start=1):
                if index <= current:
                    continue
                try:
                    if callable(step):
                        self.conn.execute("BEGIN IMMEDIATE")
                        step(self.conn)
                        self.conn.execute("INSERT INTO schema_version(version) VALUES (?)", (index,))
                        self.conn.execute("COMMIT")
                    else:
                        self.conn.executescript(f"BEGIN;\n{step}\nINSERT INTO schema_version(version) VALUES ({index});\nCOMMIT;")
                except Exception:
                    if self.conn.in_transaction:
                        self.conn.execute("ROLLBACK")
                    raise

    def version(self) -> int:
        row = self.one("SELECT MAX(version) AS v FROM schema_version")
        return int(row["v"] or 0)

    def query(self, sql: str, params: tuple | list = ()) -> list[sqlite3.Row]:
        with self.lock:
            return self.conn.execute(sql, params).fetchall()

    def one(self, sql: str, params: tuple | list = ()) -> sqlite3.Row | None:
        with self.lock:
            return self.conn.execute(sql, params).fetchone()

    def execute(self, sql: str, params: tuple | list = ()) -> sqlite3.Cursor:
        with self.lock:
            return self.conn.execute(sql, params)

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        row = self.one("SELECT value FROM settings WHERE key = ?", (key,))
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        self.execute("INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))

    def transaction(self):
        """`with db.transaction():` — BEGIN IMMEDIATE / COMMIT (ROLLBACK on error) under the lock."""
        return _Transaction(self)

    def close(self) -> None:
        with self.lock:
            try:
                self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except sqlite3.Error:
                pass
            self.conn.close()


class _Transaction:
    def __init__(self, db: Database):
        self.db = db

    def __enter__(self):
        self.db.lock.acquire()
        try:
            self.nested = self.db.conn.in_transaction
            self.db.conn.execute("SAVEPOINT kafka_nested" if self.nested else "BEGIN IMMEDIATE")
        except BaseException:
            self.db.lock.release()
            raise
        return self.db.conn

    def __exit__(self, exc_type, exc, tb):
        try:
            if self.nested:
                if exc_type is not None:
                    self.db.conn.execute("ROLLBACK TO kafka_nested")
                self.db.conn.execute("RELEASE kafka_nested")
            elif exc_type is None:
                self.db.conn.execute("COMMIT")
            else:
                self.db.conn.execute("ROLLBACK")
        finally:
            self.db.lock.release()
        return False
