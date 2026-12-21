"""Typed access to the database: documents and their pages (with full-text index), deadlines, series, mails, watched files,
notifications and runs."""

from __future__ import annotations

import json
import time
from datetime import date, datetime
from typing import Any, Callable, Iterable, Optional

from .db import Database
from .errors import KafkaError
from .hoard_link.docs.textsearch import fts_query
from .hoard_link.text import fold
from .util import new_id

HIT_OPEN, HIT_CLOSE = "⟦", "⟧"

DOC_JSON = ("tags", "facts")
DOC_FIELDS = (
    "title", "kind", "issuer", "issuer_key", "ref", "amount", "currency", "issue_date", "period_from", "period_to", "item", "file_sha",
    "file_ext", "file_name", "mime", "size", "pages", "ocr", "source", "source_ref", "mail_subject", "mail_from", "received_ts", "state",
    "confidence", "series_id", "tags", "notes", "facts")
DL_JSON = ("remind", "notified")
DL_FIELDS = ("doc_id", "kind", "title", "date", "basis", "evidence", "page", "confidence", "state", "remind", "notified", "amount",
             "recurring", "key", "auto", "edited", "archived", "notes", "done_ts", "source", "external_key", "ext_date", "rule", "url", "source_ref")
MAIL_JSON = ("doc_ids", "attachments", "reasons")


RETRY_PREFIX = "retry:"
# The logical notice of a notification row: the failed attempts of a send are logged under ``retry:<dedupe>`` and belong to
# the same notice as the row finally logged under ``<dedupe>``; a row without a dedupe key is a notice of its own.
NOTICE_KEY_SQL = ("(CASE WHEN dedupe LIKE 'retry:%' THEN substr(dedupe, 7) "
                  "WHEN dedupe = '' THEN 'row:' || id ELSE dedupe END)")


def notice_key(dedupe: str, row_id: Any) -> str:
    if dedupe.startswith(RETRY_PREFIX):
        return dedupe[len(RETRY_PREFIX):]
    return dedupe or f"row:{row_id}"


def _loads(value: Any, default: Any) -> Any:
    if not isinstance(value, str):
        return value if value is not None else default
    try:
        return json.loads(value or json.dumps(default))
    except ValueError:
        return default


def _doc(row: Any) -> Optional[dict[str, Any]]:
    if row is None:
        return None
    data = dict(row)
    data["tags"] = _loads(data.get("tags"), [])
    data["facts"] = _loads(data.get("facts"), {})
    data["ocr"] = bool(data.get("ocr"))
    return data


def _dl(row: Any) -> Optional[dict[str, Any]]:
    if row is None:
        return None
    data = dict(row)
    data["remind"] = _loads(data.get("remind"), [])
    data["notified"] = _loads(data.get("notified"), [])
    for key in ("auto", "edited", "archived"):
        data[key] = bool(data.get(key))
    return data


def _mail(row: Any) -> Optional[dict[str, Any]]:
    if row is None:
        return None
    data = dict(row)
    for key, default in (("doc_ids", []), ("attachments", []), ("reasons", [])):
        data[key] = _loads(data.get(key), default)
    return data


def _enc(value: Any) -> Any:
    return value if isinstance(value, (str, int, float)) or value is None else json.dumps(value, ensure_ascii=False, default=str)


class Store:
    def __init__(self, db: Database, clock: Callable[[], float] = time.time):
        self.db = db
        self.clock = clock

    def today(self) -> date:
        return datetime.fromtimestamp(self.clock()).date()

    # ------------------------------------------------------------------ documents
    def create_document(self, **fields: Any) -> dict[str, Any]:
        now = self.clock()
        did = fields.pop("id", None) or new_id("d", now)
        data = {k: _enc(v) for k, v in fields.items() if k in DOC_FIELDS}
        if "ocr" in data:
            data["ocr"] = int(bool(data["ocr"]))
        cols = ["id", "created_ts", "updated_ts", *data.keys()]
        self.db.execute(f"INSERT INTO documents({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})", [did, now, now, *data.values()])
        return self.document(did)

    def update_document(self, did: str, **fields: Any) -> dict[str, Any]:
        data = {k: _enc(v) for k, v in fields.items() if k in DOC_FIELDS}
        if "ocr" in data:
            data["ocr"] = int(bool(data["ocr"]))
        if data:
            sets = ", ".join(f"{k} = ?" for k in data)
            self.db.execute(f"UPDATE documents SET {sets}, updated_ts = ? WHERE id = ?", [*data.values(), self.clock(), did])
            if "title" in data or "issuer" in data:
                self._reindex_meta(did)
        return self.document(did)

    def document(self, did: str) -> dict[str, Any]:
        row = _doc(self.db.one("SELECT * FROM documents WHERE id = ?", (did,)))
        if row is None:
            raise KafkaError("not_found", f"No document {did}.", "List documents with docs_list.")
        return row

    def find_document(self, did: str) -> Optional[dict[str, Any]]:
        return _doc(self.db.one("SELECT * FROM documents WHERE id = ?", ((did or "").strip(),)))

    # ------------------------------------------------------------------ dossiers
    DOSSIER_JSON = ("sources", "sections", "synthesis", "conclusion")

    def _dossier(self, row: Any) -> Optional[dict[str, Any]]:
        if row is None:
            return None
        d = dict(row)
        for k in self.DOSSIER_JSON:
            d[k] = _loads(d.get(k), [] if k == "sources" else {})
        return d

    def create_dossier(self, **fields: Any) -> dict[str, Any]:
        now = self.clock()
        did = new_id("dos", now)
        data = {k: _enc(v) for k, v in fields.items() if k in ("question", "lang", "max_passages", *self.DOSSIER_JSON)}
        cols = ["id", "created_ts", "updated_ts", *data.keys()]
        self.db.execute(f"INSERT INTO dossiers({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})", [did, now, now, *data.values()])
        return self.dossier(did)

    def update_dossier(self, did: str, **fields: Any) -> dict[str, Any]:
        data = {k: _enc(v) for k, v in fields.items() if k in ("lang", "max_passages", *self.DOSSIER_JSON)}
        if data:
            sets = ", ".join(f"{k} = ?" for k in data)
            self.db.execute(f"UPDATE dossiers SET {sets}, updated_ts = ? WHERE id = ?", [*data.values(), self.clock(), did])
        return self.dossier(did)

    def dossier(self, did: str) -> dict[str, Any]:
        row = self._dossier(self.db.one("SELECT * FROM dossiers WHERE id = ?", ((did or "").strip(),)))
        if row is None:
            raise KafkaError("not_found", f"No dossier {did}.", "List them with kafka_dossier_status.")
        return row

    def dossiers(self, limit: int = 100) -> list[dict[str, Any]]:
        return [self._dossier(r) for r in self.db.query("SELECT * FROM dossiers ORDER BY updated_ts DESC LIMIT ?", (limit,))]

    def dossier_index(self) -> list[dict[str, Any]]:
        return [
            {"id": row["id"], "question": row["question"], "source_count": len(_loads(row["sources"], [])),
             "citation_count": row["citation_count"]}
            for row in self.db.query(
                "SELECT id, question, sources, (SELECT count(*) FROM family_deliveries "
                "WHERE dossier_id = dossiers.id AND operation = 'dossier_add_citation') AS citation_count "
                "FROM dossiers ORDER BY updated_ts DESC"
            )
        ]

    def delete_dossier(self, did: str) -> None:
        self.db.execute("DELETE FROM dossiers WHERE id = ?", (did,))

    def save_search_preset(self, area: str, name: str, parameters: dict[str, str]) -> dict[str, Any]:
        with self.db.transaction():
            now = self.clock()
            self.db.execute(
                "INSERT INTO saved_searches(id, area, name, parameters, updated_ts) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(area, name) DO UPDATE SET parameters = excluded.parameters, updated_ts = excluded.updated_ts",
                (new_id("search", now), area, name, _enc(parameters), now),
            )
            row = self.db.one("SELECT id, area, name, parameters FROM saved_searches WHERE area = ? AND name = ?", (area, name))
            return {**dict(row), "parameters": json.loads(row["parameters"])}

    def search_presets(self, area: str) -> list[dict[str, Any]]:
        return [
            {**dict(row), "parameters": json.loads(row["parameters"])}
            for row in self.db.query(
                "SELECT id, area, name, parameters FROM saved_searches WHERE area = ? ORDER BY updated_ts DESC, name COLLATE NOCASE",
                (area,),
            )
        ]

    def remove_search_preset(self, preset_id: str) -> None:
        self.db.execute("DELETE FROM saved_searches WHERE id = ?", (preset_id,))

    def family_delivery(self, request_id: str) -> dict[str, Any] | None:
        row = self.db.one("SELECT fingerprint, response FROM family_deliveries WHERE request_id = ?", (request_id,))
        return {"fingerprint": row["fingerprint"], "response": json.loads(row["response"])} if row else None

    def save_family_delivery(self, operation: str, fingerprint: str, request: dict, response: dict, *,
                             object_uri: str, dossier_id: str = "") -> None:
        self.db.execute(
            "INSERT INTO family_deliveries(request_id, operation, fingerprint, dossier_id, object_uri, request, response) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (request["request_id"], operation, fingerprint, dossier_id, object_uri, _enc(request), _enc(response)),
        )

    def family_deliveries(self, *, uri: str = "", dossier: str = "", operation: str = "", request_id: str = "",
                          offset: int = 0, limit: int = -1) -> list[dict[str, Any]]:
        filters = {"object_uri": uri, "dossier_id": dossier, "operation": operation, "request_id": request_id}
        conditions = [f"{column} = ?" for column, value in filters.items() if value]
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        arguments = [value for value in filters.values() if value]
        return [
            {"operation": row["operation"], "request": json.loads(row["request"]), "response": json.loads(row["response"])}
            for row in self.db.query(
                f"SELECT operation, request, response FROM family_deliveries{where} ORDER BY rowid DESC LIMIT ? OFFSET ?",
                [*arguments, limit, offset],
            )
        ]

    def milestone_changes(self, deadline_id: str = "") -> list[dict[str, Any]]:
        """Changes of commitments another app owns that it has not confirmed yet, oldest first."""
        return [{**dict(row), "request": json.loads(row["request"])} for row in self.db.query(
            "SELECT * FROM milestone_changes WHERE (? = '' OR deadline_id = ?) ORDER BY updated_ts", (deadline_id, deadline_id))]

    def set_milestone_change(self, deadline_id: str, request: dict, error: str = "") -> None:
        """Only the last state matters to the owner, so a newer change of the same deadline takes the place of the one waiting."""
        self.db.execute(
            "INSERT INTO milestone_changes(deadline_id, request_id, request, error, updated_ts) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(deadline_id) DO UPDATE SET request_id = excluded.request_id, request = excluded.request, "
            "error = excluded.error, updated_ts = excluded.updated_ts",
            (deadline_id, request["request_id"], _enc(request), error[:300], self.clock()),
        )

    def clear_milestone_change(self, deadline_id: str, request_id: str) -> None:
        self.db.execute("DELETE FROM milestone_changes WHERE deadline_id = ? AND request_id = ?", (deadline_id, request_id))

    def set_family_pending(self, pending_id: str, doc_id: str, operation: str, attempt: str, arguments: dict) -> None:
        self.db.execute(
            "INSERT INTO family_pending(id, doc_id, operation, attempt, arguments, updated_ts) VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET attempt = excluded.attempt, arguments = excluded.arguments, "
            "phase = '', updated_ts = excluded.updated_ts",
            (pending_id, doc_id, operation, attempt, _enc(arguments), self.clock()),
        )

    def family_pending(self, pending_id: str = "") -> list[dict[str, Any]]:
        return [
            {**dict(row), "arguments": json.loads(row["arguments"])}
            for row in self.db.query(
                "SELECT p.*, d.title FROM family_pending p JOIN documents d ON d.id = p.doc_id "
                "WHERE (? = '' OR p.id = ?) ORDER BY p.updated_ts DESC, p.id", (pending_id, pending_id),
            )
        ]

    def fail_family_pending(self, pending_id: str, attempt: str, phase: str) -> None:
        self.db.execute("UPDATE family_pending SET phase = ? WHERE id = ? AND attempt = ?", (phase, pending_id, attempt))

    def clear_family_pending(self, pending_id: str, attempt: str) -> None:
        self.db.execute("DELETE FROM family_pending WHERE id = ? AND attempt = ?", (pending_id, attempt))

    # ---------------------------------------------------------- PrintCraft receipts
    def create_printcraft_artifact(self, *, artifact_id: str, source_doc_id: Optional[str], parent_artifact_id: str,
                                   path: str, source_sha: str, output_sha: str, engine_release: str,
                                   operation: str) -> dict[str, Any]:
        self.db.execute(
            "INSERT INTO printcraft_artifacts(artifact_id, source_doc_id, parent_artifact_id, path, source_sha, output_sha, engine_release, operation, created_ts) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (artifact_id, source_doc_id, parent_artifact_id or None, path, source_sha, output_sha, engine_release, operation, self.clock()),
        )
        return self.printcraft_artifact(artifact_id)

    def printcraft_artifact(self, artifact_id: str) -> dict[str, Any]:
        row = self.db.one("SELECT * FROM printcraft_artifacts WHERE artifact_id = ?", (artifact_id,))
        if row is None:
            raise KafkaError("not_found", f"No existe la revisión PrintCraft {artifact_id}.")
        return dict(row)

    def printcraft_artifacts(self, source_doc_id: str = "") -> list[dict[str, Any]]:
        if not source_doc_id:
            rows = self.db.query("SELECT * FROM printcraft_artifacts ORDER BY created_ts DESC LIMIT 100")
        else:
            rows = self.db.query("SELECT * FROM printcraft_artifacts WHERE source_doc_id = ? ORDER BY created_ts", (source_doc_id,))
        return [dict(row) for row in rows]

    def printcraft_artifact_path_exists(self, path: str) -> bool:
        return self.db.one("SELECT 1 FROM printcraft_artifacts WHERE path = ? LIMIT 1", (path,)) is not None

    def document_by_sha(self, sha: str) -> Optional[dict[str, Any]]:
        return _doc(self.db.one("SELECT * FROM documents WHERE file_sha = ? AND file_sha != '' ORDER BY created_ts LIMIT 1", (sha,)))

    def document_by_source(self, source: str, source_ref: str) -> Optional[dict[str, Any]]:
        return _doc(self.db.one("SELECT * FROM documents WHERE source = ? AND source_ref = ? ORDER BY created_ts LIMIT 1", (source, source_ref)))

    def sha_users(self, sha: str, excluding: str = "") -> int:
        row = self.db.one("SELECT COUNT(*) FROM documents WHERE file_sha = ? AND id != ?", (sha, excluding))
        return int(row[0]) if row else 0

    def documents(self, *, kind: str = "", issuer: str = "", year: str = "", state: str = "", text: str = "", series_id: str = "",
                  source: str = "", tag: str = "", exclude_archived: bool = False, doc_ids: Optional[list[str]] = None, limit: int = 100,
                  offset: int = 0) -> list[dict[str, Any]]:
        sql, params = "SELECT * FROM documents WHERE 1=1", []
        if doc_ids is not None:
            if not doc_ids:
                return []
            sql += f" AND id IN ({', '.join('?' for _ in doc_ids)})"
            params.extend(doc_ids)
        if kind:
            sql += " AND kind = ?"
            params.append(kind)
        if issuer:
            sql += " AND (issuer_key LIKE ? OR issuer LIKE ?)"
            params.extend([f"%{fold(issuer)}%", f"%{issuer}%"])
        if year:
            sql += " AND (substr(issue_date, 1, 4) = ? OR (issue_date = '' AND strftime('%Y', created_ts, 'unixepoch') = ?))"
            params.extend([str(year), str(year)])
        if state:
            sql += " AND state = ?"
            params.append(state)
        elif exclude_archived:
            sql += " AND state != 'archived'"
        if series_id:
            sql += " AND series_id = ?"
            params.append(series_id)
        if source:
            sql += " AND source = ?"
            params.append(source)
        if tag:
            sql += " AND EXISTS (SELECT 1 FROM json_each(documents.tags) WHERE lower(value) = lower(?))"
            params.append(tag)
        if text:
            like = f"%{text}%"
            sql += " AND (title LIKE ? OR issuer LIKE ? OR ref LIKE ? OR item LIKE ? OR file_name LIKE ? OR mail_subject LIKE ?)"
            params.extend([like] * 6)
        sql += " ORDER BY COALESCE(NULLIF(issue_date, ''), strftime('%Y-%m-%d', created_ts, 'unixepoch')) DESC, created_ts DESC, rowid LIMIT ? OFFSET ?"
        params.extend([max(1, min(int(limit), 2000)), max(0, int(offset))])
        return [_doc(r) for r in self.db.query(sql, params)]

    def count_documents(self, **kw: Any) -> int:
        return len(self.documents(limit=2000, **kw))

    def delete_document(self, did: str) -> None:
        self.db.execute("DELETE FROM pages_fts WHERE doc_id = ?", (did,))
        self.db.execute("DELETE FROM page_structure WHERE doc_id = ?", (did,))
        self.db.execute("DELETE FROM documents WHERE id = ?", (did,))     # pages and deadlines cascade

    # ------------------------------------------------------------------ pages and full-text index
    def set_pages(self, did: str, title: str, issuer: str, pages: list[str], structures: Optional[dict[int, dict[str, Any]]] = None) -> None:
        """The text of every page (and its full-text index); ``structures`` (page -> OCR structure) replaces the stored ones."""
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM pages WHERE doc_id = ?", (did,))
            conn.execute("DELETE FROM pages_fts WHERE doc_id = ?", (did,))
            conn.execute("DELETE FROM page_structure WHERE doc_id = ?", (did,))
            for number, text in enumerate(pages, start=1):
                conn.execute("INSERT INTO pages(doc_id, page, text) VALUES (?, ?, ?)", (did, number, text or ""))
                conn.execute("INSERT INTO pages_fts(title, issuer, text, doc_id, page) VALUES (?, ?, ?, ?, ?)",
                             (title or "", issuer or "", text or "", did, number))
            for number, data in (structures or {}).items():
                if 1 <= int(number) <= len(pages) and data:
                    conn.execute("INSERT INTO page_structure(doc_id, page, data, created_ts) VALUES (?, ?, ?, ?)",
                                 (did, int(number), json.dumps(data, ensure_ascii=False), time.time()))

    def set_page_structures(self, did: str, structures: dict[int, dict[str, Any]], texts: Optional[dict[int, str]] = None) -> None:
        """Store (replace) the structure of some pages; ``texts`` also replaces their text and full-text index (a structured OCR redone)."""
        doc = self.db.one("SELECT title, issuer FROM documents WHERE id = ?", (did,))
        with self.db.transaction() as conn:
            for number, data in structures.items():
                conn.execute("INSERT INTO page_structure(doc_id, page, data, created_ts) VALUES (?, ?, ?, ?) "
                             "ON CONFLICT(doc_id, page) DO UPDATE SET data = excluded.data, created_ts = excluded.created_ts",
                             (did, int(number), json.dumps(data, ensure_ascii=False), time.time()))
            for number, text in (texts or {}).items():
                conn.execute("UPDATE pages SET text = ? WHERE doc_id = ? AND page = ?", (text or "", did, int(number)))
                conn.execute("DELETE FROM pages_fts WHERE doc_id = ? AND page = ?", (did, int(number)))
                conn.execute("INSERT INTO pages_fts(title, issuer, text, doc_id, page) VALUES (?, ?, ?, ?, ?)",
                             ((doc["title"] if doc else "") or "", (doc["issuer"] if doc else "") or "", text or "", did, int(number)))

    def page_structures(self, did: str, selected_pages: Optional[list[int]] = None) -> dict[int, dict[str, Any]]:
        rows = self.db.query("SELECT page, data FROM page_structure WHERE doc_id = ? ORDER BY page", (did,))
        out = {int(r["page"]): _loads(r["data"], {}) for r in rows}
        if selected_pages is not None:
            out = {k: v for k, v in out.items() if k in set(selected_pages)}
        return out

    def _reindex_meta(self, did: str) -> None:
        d = self.db.one("SELECT title, issuer FROM documents WHERE id = ?", (did,))
        if d is None:
            return
        self.db.execute("UPDATE pages_fts SET title = ?, issuer = ? WHERE doc_id = ?", (d["title"], d["issuer"], did))

    def pages(self, did: str, selected_pages: Optional[list[int]] = None) -> list[dict[str, Any]]:
        if selected_pages is not None:
            if not selected_pages:
                return []
            marks = ",".join("?" for _ in selected_pages)
            return [dict(r) for r in self.db.query(f"SELECT page, text FROM pages WHERE doc_id = ? AND page IN ({marks}) ORDER BY page",
                                                 (did, *selected_pages))]
        return [dict(r) for r in self.db.query("SELECT page, text FROM pages WHERE doc_id = ? ORDER BY page", (did,))]

    def page_text(self, did: str, page: int) -> str:
        row = self.db.one("SELECT text FROM pages WHERE doc_id = ? AND page = ?", (did, page))
        return row["text"] if row else ""

    def search(self, text: str, *, kind: str = "", issuer: str = "", state: str = "", year: str = "", doc_ids: Optional[list[str]] = None,
               limit: int = 20) -> list[dict[str, Any]]:
        """Page hits (``doc_id``, ``page``, ``snippet``, ``rank``), best first: every content word of ``text`` (stopwords dropped)
        must be on the page, as a prefix of its light stem, in the title, the issuer or the page text."""
        return self.match_pages(text, kind=kind, issuer=issuer, state=state, year=year, doc_ids=doc_ids, limit=max(1, min(int(limit), 200)))

    def match_pages(self, text: str, *, kind: str = "", issuer: str = "", state: str = "", year: str = "", doc_ids: Optional[list[str]] = None,
                    words: str = "prefix", text_only: bool = False, limit: Optional[int] = None) -> list[dict[str, Any]]:
        """The query behind :meth:`search`, with two knobs to compare it with other indexes: ``words`` is ``prefix`` (the search's own
        rule) or ``whole`` (every word as a whole word), ``text_only`` leaves the title and issuer columns out. ``limit=None`` reads
        every match. Archived documents are left out unless ``state`` or ``doc_ids`` is given, as in the search."""
        query = fts_query(text, mode="prefix" if words == "prefix" else "and")
        if not query or (doc_ids is not None and not doc_ids):
            return []
        if text_only:
            query = f"text : ({query})"
        sql = ("SELECT f.doc_id AS doc_id, f.page AS page, snippet(pages_fts, 2, ?, ?, '\u2026', 14) AS snippet, bm25(pages_fts, 4.0, 2.0, 1.0) AS rank "
               "FROM pages_fts f JOIN documents d ON d.id = f.doc_id WHERE pages_fts MATCH ?")
        params: list[Any] = [HIT_OPEN, HIT_CLOSE, query]
        if doc_ids is not None:
            sql += f" AND d.id IN ({', '.join('?' for _ in doc_ids)})"
            params.extend(doc_ids)
        if kind:
            sql += " AND d.kind = ?"
            params.append(kind)
        if issuer:
            sql += " AND (d.issuer_key LIKE ? OR d.issuer LIKE ?)"
            params.extend([f"%{fold(issuer)}%", f"%{issuer}%"])
        if state:
            sql += " AND d.state = ?"
            params.append(state)
        elif doc_ids is None:
            sql += " AND d.state != 'archived'"
        if year:
            sql += " AND substr(d.issue_date, 1, 4) = ?"
            params.append(str(year))
        sql += " ORDER BY rank"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))
        try:
            return [{"doc_id": r["doc_id"], "page": int(r["page"]), "snippet": r["snippet"], "rank": r["rank"]} for r in self.db.query(sql, params)]
        except Exception:  # noqa: BLE001 - a malformed query must never break the caller
            return []

    # ------------------------------------------------------------------ series
    def find_series(self, issuer_key: str, ref: str = "", kind: str = "") -> Optional[dict[str, Any]]:
        if ref:
            row = self.db.one("SELECT * FROM series WHERE issuer_key = ? AND ref = ? ORDER BY created_ts LIMIT 1", (issuer_key, ref))
        else:
            row = self.db.one("SELECT * FROM series WHERE issuer_key = ? AND ref = '' AND kind = ? ORDER BY created_ts LIMIT 1", (issuer_key, kind))
        return dict(row) if row else None

    def create_series(self, kind: str, issuer_key: str, ref: str, label: str) -> dict[str, Any]:
        sid = new_id("r", self.clock())
        self.db.execute("INSERT INTO series(id, kind, issuer_key, ref, label, created_ts) VALUES (?, ?, ?, ?, ?, ?)",
                        (sid, kind, issuer_key, ref, label, self.clock()))
        return self.series(sid)

    def series(self, sid: str) -> dict[str, Any]:
        row = self.db.one("SELECT * FROM series WHERE id = ?", (sid,))
        if row is None:
            raise KafkaError("not_found", f"No series {sid}.", "List series with series_list.")
        return dict(row)

    def all_series(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.db.query("SELECT * FROM series ORDER BY created_ts DESC")]

    def series_documents(self, sid: str) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT * FROM documents WHERE series_id = ? AND state != 'archived' "
                             "ORDER BY COALESCE(NULLIF(period_to, ''), NULLIF(period_from, ''), NULLIF(issue_date, ''), strftime('%Y-%m-%d', created_ts, 'unixepoch')), created_ts",
                             (sid,))
        return [_doc(r) for r in rows]

    def drop_empty_series(self) -> int:
        return self.db.execute("DELETE FROM series WHERE id NOT IN (SELECT series_id FROM documents WHERE series_id IS NOT NULL)").rowcount

    # ------------------------------------------------------------------ deadlines
    def create_deadline(self, **fields: Any) -> dict[str, Any]:
        now = self.clock()
        tid = fields.pop("id", None) or new_id("t", now)
        data = {k: _enc(v) for k, v in fields.items() if k in DL_FIELDS}
        for key in ("auto", "edited", "archived"):
            if key in data:
                data[key] = int(bool(data[key]))
        cols = ["id", "created_ts", "updated_ts", *data.keys()]
        self.db.execute(f"INSERT INTO deadlines({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})", [tid, now, now, *data.values()])
        return self.deadline(tid)

    def update_deadline(self, tid: str, **fields: Any) -> dict[str, Any]:
        data = {k: _enc(v) for k, v in fields.items() if k in DL_FIELDS}
        for key in ("auto", "edited", "archived"):
            if key in data:
                data[key] = int(bool(data[key]))
        if data:
            sets = ", ".join(f"{k} = ?" for k in data)
            self.db.execute(f"UPDATE deadlines SET {sets}, updated_ts = ? WHERE id = ?", [*data.values(), self.clock(), tid])
        return self.deadline(tid)

    def deadline(self, tid: str) -> dict[str, Any]:
        row = self.find_deadline(tid)
        if row is None:
            raise KafkaError("not_found", f"No deadline {tid}.", "List deadlines with deadlines_list.")
        return row

    def find_deadline(self, tid: str) -> Optional[dict[str, Any]]:
        return _dl(self.db.one("SELECT * FROM deadlines WHERE id = ?", ((tid or "").strip(),)))

    def dossier_deadline_ids(self, dossier_id: str) -> list[str]:
        rows = self.db.query(
            "SELECT DISTINCT object_uri FROM family_deliveries WHERE dossier_id = ? "
            "AND operation IN ('deadline_from_agreement', 'dossier_add_deadline', 'deadline_from_citation', 'agenda_put_milestone')",
            (dossier_id,),
        )
        return [row["object_uri"].removeprefix("hoard://kafka/deadline/") for row in rows]

    def deadlines(self, *, states: Optional[Iterable[str]] = None, date_from: str = "", date_to: str = "", kind: str = "", text: str = "",
                  doc_id: str = "", source: str = "", include_archived: bool = False, limit: int = 500,
                  newest_first: bool = False, not_notified: str = "") -> list[dict[str, Any]]:
        sql, params = "SELECT * FROM deadlines WHERE 1=1", []
        if not_notified:                       # leave out the ones whose ``notified`` list already holds this marker
            sql += " AND notified NOT LIKE ?"
            params.append(f'%"{not_notified}"%')
        if source:
            sql += " AND source = ?"
            params.append(source)
        if states:
            states = list(states)
            sql += f" AND state IN ({', '.join('?' for _ in states)})"
            params.extend(states)
        if date_from:
            sql += " AND date >= ?"
            params.append(date_from)
        if date_to:
            sql += " AND date <= ?"
            params.append(date_to)
        if kind:
            sql += " AND kind = ?"
            params.append(kind)
        if text:
            sql += " AND (title LIKE ? OR basis LIKE ? OR notes LIKE ?)"
            params.extend([f"%{text}%"] * 3)
        if doc_id:
            sql += " AND doc_id = ?"
            params.append(doc_id)
        if not include_archived:
            sql += " AND archived = 0"
        sql += f" ORDER BY date {'DESC' if newest_first else 'ASC'}, created_ts LIMIT ?"
        params.append(max(1, min(int(limit), 5000)))
        return [_dl(r) for r in self.db.query(sql, params)]

    def deadline_by_key(self, source: str, external_key: str) -> Optional[dict[str, Any]]:
        if not source or not external_key:
            return None
        return _dl(self.db.one("SELECT * FROM deadlines WHERE source = ? AND external_key = ?", (source, external_key)))

    def doc_deadlines(self, did: str) -> list[dict[str, Any]]:
        return self.deadlines(doc_id=did, include_archived=True, limit=500)

    def delete_deadline(self, tid: str) -> None:
        self.db.execute("DELETE FROM deadlines WHERE id = ?", (tid,))

    def save_deadline_proof(self, tid: str, doc_id: str, page: int, occurrence: str, revision: str) -> None:
        self.db.execute(
            "INSERT INTO deadline_proofs(deadline_id, doc_id, page, occurrence, revision, created_ts) "
            "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(deadline_id, doc_id, page, occurrence) DO NOTHING",
            (tid, doc_id, page, occurrence, revision, self.clock()),
        )

    def deadline_proofs(self, tid: str) -> list[dict[str, Any]]:
        return [dict(row) for row in self.db.query(
            "SELECT p.doc_id, p.page, p.occurrence, p.revision, d.title FROM deadline_proofs p "
            "JOIN documents d ON d.id = p.doc_id WHERE p.deadline_id = ? ORDER BY p.occurrence DESC, p.rowid DESC", (tid,),
        )]

    def document_proof_deadlines(self, doc_id: str) -> list[dict[str, Any]]:
        return [dict(row) for row in self.db.query(
            "SELECT p.deadline_id, p.occurrence, p.page, d.title FROM deadline_proofs p "
            "JOIN deadlines d ON d.id = p.deadline_id WHERE p.doc_id = ? ORDER BY p.occurrence DESC, p.rowid DESC",
            (doc_id,),
        )]

    # ------------------------------------------------------------------ mails
    def known_message_ids(self, limit: int = 20000) -> list[str]:
        return [r["message_id"] for r in self.db.query("SELECT message_id FROM mails ORDER BY ts DESC LIMIT ?", (limit,))]

    def mail(self, message_id: str) -> Optional[dict[str, Any]]:
        return _mail(self.db.one("SELECT * FROM mails WHERE message_id = ?", (message_id,)))

    def save_mail(self, message: dict[str, Any], *, kind: str, score: int, state: str, doc_ids: list[str], reasons: list[str]) -> None:
        text = " ".join(str(message.get("text") or "").split())
        snippet = text[:280]
        attachments = [{k: a.get(k) for k in ("name", "mime", "size", "sha", "path")} for a in (message.get("attachments") or [])]
        self.db.execute(
            "INSERT INTO mails(message_id, ts, from_address, from_name, subject, account, kind, score, state, doc_ids, snippet, body, attachments, reasons, created_ts, hub_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(message_id) DO UPDATE SET kind = excluded.kind, score = excluded.score, "
            "state = excluded.state, doc_ids = excluded.doc_ids, reasons = excluded.reasons, attachments = excluded.attachments, "
            "hub_id = CASE WHEN excluded.hub_id != '' THEN excluded.hub_id ELSE mails.hub_id END",
            (message.get("message_id"), message.get("ts"), message.get("from_address") or "", message.get("from_name") or "",
             message.get("subject") or "", message.get("account") or "", kind, int(score), state, json.dumps(doc_ids), snippet,
             str(message.get("text") or "")[:24000], json.dumps(attachments, ensure_ascii=False), json.dumps(reasons, ensure_ascii=False), self.clock(),
             str(message.get("hub_id") or "")))

    def set_mail_state(self, message_id: str, state: str, doc_ids: Optional[list[str]] = None) -> None:
        if doc_ids is None:
            self.db.execute("UPDATE mails SET state = ? WHERE message_id = ?", (state, message_id))
        else:
            self.db.execute("UPDATE mails SET state = ?, doc_ids = ? WHERE message_id = ?", (state, json.dumps(doc_ids), message_id))

    def review_attachment_refs(self) -> list[tuple[str, float]]:
        """``(path, created_ts)`` of every cached attachment of the mails still waiting in review (state ``new``)."""
        out: list[tuple[str, float]] = []
        for row in self.db.query("SELECT attachments, created_ts FROM mails WHERE state = 'new'"):
            for att in _loads(row["attachments"], []) or []:
                if isinstance(att, dict) and att.get("path"):
                    out.append((str(att["path"]), float(row["created_ts"] or 0.0)))
        return out

    def mails(self, *, kind: Optional[Iterable[str]] = None, state: Optional[Iterable[str]] = None, limit: int = 100) -> list[dict[str, Any]]:
        sql, params = "SELECT * FROM mails WHERE 1=1", []
        if kind:
            kind = list(kind)
            sql += f" AND kind IN ({', '.join('?' for _ in kind)})"
            params.extend(kind)
        if state:
            state = list(state)
            sql += f" AND state IN ({', '.join('?' for _ in state)})"
            params.extend(state)
        sql += " ORDER BY ts DESC LIMIT ?"
        params.append(max(1, min(limit, 2000)))
        return [_mail(r) for r in self.db.query(sql, params)]

    # ------------------------------------------------------------------ watched files
    def file_seen(self, path: str) -> Optional[dict[str, Any]]:
        row = self.db.one("SELECT * FROM files_seen WHERE path = ?", (path,))
        return dict(row) if row else None

    def mark_file_seen(self, path: str, mtime: float, size: int, sha: str) -> None:
        self.db.execute("INSERT INTO files_seen(path, mtime, size, sha, ts) VALUES (?, ?, ?, ?, ?) ON CONFLICT(path) DO UPDATE SET "
                        "mtime = excluded.mtime, size = excluded.size, sha = excluded.sha, ts = excluded.ts", (path, mtime, size, sha, self.clock()))

    def forget_folder(self, folder: str) -> int:
        prefix = folder.rstrip("/\\")
        return self.db.execute("DELETE FROM files_seen WHERE path LIKE ? OR path LIKE ?", (prefix + "/%", prefix + "\\%")).rowcount

    # ------------------------------------------------------------------ notifications and runs
    def add_notification(self, *, doc_id: Optional[str], deadline_id: Optional[str], type_: str, severity: str, title: str, body: str,
                         results: list[dict[str, Any]], dedupe: str) -> int:
        cur = self.db.execute("INSERT INTO notifications(ts, doc_id, deadline_id, type, severity, title, body, results, dedupe) "
                              "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                              (self.clock(), doc_id, deadline_id, type_, severity, title, body, json.dumps(results, default=str), dedupe))
        return int(cur.lastrowid)

    def notification_attempts(self, dedupe: str) -> tuple[int, float]:
        """How many notifications were logged under ``dedupe`` and when the last one was (0, 0.0 when none)."""
        row = self.db.one("SELECT COUNT(*) AS n, MAX(ts) AS last FROM notifications WHERE dedupe = ?", (dedupe,))
        return (int(row["n"] or 0), float(row["last"] or 0.0)) if row else (0, 0.0)

    def notified(self, dedupe: str) -> bool:
        return self.db.one("SELECT 1 FROM notifications WHERE dedupe = ? LIMIT 1", (dedupe,)) is not None

    def notifications(self, *, unseen: bool = False, limit: int = 50) -> list[dict[str, Any]]:
        sql = "SELECT * FROM notifications" + (" WHERE seen = 0" if unseen else "") + " ORDER BY ts DESC, id DESC LIMIT ?"
        out = []
        for r in self.db.query(sql, (max(1, min(limit, 500)),)):
            data = dict(r)
            data["results"] = _loads(data.get("results"), [])
            out.append(data)
        return out

    @staticmethod
    def notice_news(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """One entry per logical notice, newest first: the attempts logged under ``retry:<dedupe>`` and the final row of the
        same notice are a single piece of news (the rows themselves stay in the notification log)."""
        seen: set[str] = set()
        out = []
        for row in rows:
            key = notice_key(row.get("dedupe") or "", row.get("id"))
            if key not in seen:
                seen.add(key)
                out.append(row)
        return out

    def mark_notifications_seen(self, before: float) -> int:
        return self.db.execute("UPDATE notifications SET seen = 1 WHERE seen = 0 AND ts <= ?", (before,)).rowcount

    def add_run(self, kind: str, ref: str, ok: bool, duration_ms: int, detail: str) -> None:
        self.db.execute("INSERT INTO runs(ts, kind, ref, ok, duration_ms, detail) VALUES (?, ?, ?, ?, ?, ?)",
                        (self.clock(), kind, ref, int(ok), duration_ms, detail[:500]))
        self.db.execute("DELETE FROM runs WHERE id IN (SELECT id FROM runs ORDER BY id DESC LIMIT -1 OFFSET 2000)")

    def runs(self, kind: str = "", limit: int = 50) -> list[dict[str, Any]]:
        if kind:
            rows = self.db.query("SELECT * FROM runs WHERE kind = ? ORDER BY id DESC LIMIT ?", (kind, limit))
        else:
            rows = self.db.query("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------ counts
    def facets(self) -> dict[str, Any]:
        """What the papers that are not archived divide into: how many of each kind and of each tag."""
        kinds = self.db.query("SELECT kind, COUNT(*) FROM documents WHERE state != 'archived' GROUP BY kind ORDER BY 2 DESC, 1")
        tags = self.db.query("SELECT MIN(value), COUNT(DISTINCT documents.id) FROM documents, json_each(documents.tags) "
                             "WHERE state != 'archived' AND value != '' GROUP BY lower(value) ORDER BY 2 DESC, 1 LIMIT 40")
        return {"kinds": [{"kind": r[0], "n": r[1]} for r in kinds], "tags": [{"tag": r[0], "n": r[1]} for r in tags]}

    def counts(self) -> dict[str, int]:
        one = lambda sql, p=(): int((self.db.one(sql, p) or [0])[0] or 0)  # noqa: E731
        today = self.today().isoformat()
        return {
            "documents": one("SELECT COUNT(*) FROM documents WHERE state != 'archived'"),
            "review": one("SELECT COUNT(*) FROM documents WHERE state = 'review'"),
            "archived": one("SELECT COUNT(*) FROM documents WHERE state = 'archived'"),
            "deadlines_open": one("SELECT COUNT(*) FROM deadlines WHERE state = 'open' AND archived = 0"),
            "overdue": one("SELECT COUNT(*) FROM deadlines WHERE state = 'open' AND archived = 0 AND date < ?", (today,)),
            "series": one("SELECT COUNT(*) FROM series"),
            "mails": one("SELECT COUNT(*) FROM mails"),
            "mails_review": one("SELECT COUNT(*) FROM mails WHERE kind = 'maybe' AND state = 'new'"),
            "unseen_notifications": one("SELECT COUNT(DISTINCT " + NOTICE_KEY_SQL + ") FROM notifications WHERE seen = 0"),
        }
