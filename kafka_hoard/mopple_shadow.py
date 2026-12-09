"""Shadow comparison of the document search against Mopple's Hoard (the family's central memory).

``knowledge.backend`` is ``local`` (default: nothing here runs), ``shadow`` (the local answer is returned unchanged and the same question
is asked to Mopple in a background worker, only to compare) or ``mopple`` (Mopple answers: see ``mopple_read``; no comparison runs).
The comparison log holds ids, counts and timings only, never document text or snippets.

Each row names its ``lane``: ``text`` (no filter), ``filter_meta`` (every filter is one the central memory could apply as a
``meta`` equality: ``kind``, ``state``, a four-digit ``year``) or ``filter_local`` (``issuer``, a partial match here, or
``doc_ids``). The central memory is asked without filters in every lane: Kafka's items there carry no ``meta`` yet, and a
``meta`` filter then finds nothing (measured 2026-12-09: local recall 0, three to four times slower). ``local_recall`` is the
share of the local documents the central answer also lists."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import queue
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import quote, unquote

log = logging.getLogger("kafka.mopple_shadow")

SETTING = "knowledge.backend"
BACKENDS = ("local", "shadow", "mopple")
LOG_NAME = "mopple-shadow.jsonl"
URI_PREFIX = "hoard://kafka/document/"      # how Mopple's importer names a Kafka document: quote(id, safe="")
APP_PREFIX = "hoard://kafka/"
QUEUE_SIZE = 16
TIMEOUT_S = 5.0
MAX_LINES = 2000
FETCH_MAX = 50                              # most hits asked of Mopple per comparison
SCOPE = {"sphere": "personal"}
LANES = ("text", "filter_meta", "filter_local")


def query_fingerprint(query: Any) -> tuple[str, int]:
    """(first 12 hex chars of the SHA-256 of the stripped, lower-cased query in UTF-8, its length in characters). The text itself is never stored."""
    text = str(query)
    return hashlib.sha256(text.strip().lower().encode("utf-8")).hexdigest()[:12], len(text)


def doc_uri(doc_id: str) -> str:
    return URI_PREFIX + quote(str(doc_id), safe="")


def doc_id_of(uri: Any) -> Optional[str]:
    if isinstance(uri, str) and uri.startswith(URI_PREFIX) and len(uri) > len(URI_PREFIX):
        return unquote(uri[len(URI_PREFIX):])
    return None


def effective(backend: str) -> str:
    """What actually answers: ``local``, ``shadow`` (local answers, Mopple compared) or ``mopple``."""
    return backend if backend in BACKENDS else "local"


def meta_equivalent(filters: Optional[dict]) -> Optional[dict]:
    """The ``meta`` filter that would express these local filters exactly (``kind``, ``state``, ``year`` as an integer), or
    None. Used to name the lane; not sent (see the module note)."""
    filters = filters or {}
    meta: dict[str, Any] = {}
    for name in ("kind", "state"):
        value = str(filters.get(name) or "").strip()
        if value:
            meta[name] = value
    year = str(filters.get("year") or "").strip()
    if len(year) == 4 and year.isascii() and year.isdigit():
        meta["year"] = int(year)
    return meta or None


def lane_of(filters: Optional[dict], doc_ids: bool = False) -> str:
    """``text`` (no filter), ``filter_meta`` (every filter has a ``meta`` equivalent) or ``filter_local`` (issuer, doc_ids or
    a year that is not four digits)."""
    given = {k: str(v).strip() for k, v in (filters or {}).items() if str(v or "").strip()}
    if not given and not doc_ids:
        return "text"
    return "filter_meta" if not doc_ids and set(given) <= set(meta_equivalent(given) or {}) else "filter_local"


def _default_recall(query: str, limit: int, timeout_s: float) -> dict:
    from .hoard_link import fam_know
    return fam_know.recall(query, dict(SCOPE), ["document"], limit=limit, source_app="kafka", timeout_s=timeout_s)


def _hits(envelope: Any) -> list[dict]:
    data = envelope.get("result") if isinstance(envelope, dict) else None
    hits = data.get("hits") if isinstance(data, dict) else data
    return [h for h in hits if isinstance(h, dict)] if isinstance(hits, list) else []


class Shadow:
    def __init__(self, data_dir: Path, recall: Optional[Callable[[str, int, float], dict]] = None, *, queue_size: int = QUEUE_SIZE,
                 timeout_s: float = TIMEOUT_S, max_lines: int = MAX_LINES, clock: Callable[[], float] = time.time):
        self.path = Path(data_dir) / LOG_NAME
        self._recall = recall or _default_recall
        self._timeout_s, self._max_lines, self._clock = timeout_s, max_lines, clock
        self._queue: "queue.Queue[Optional[dict]]" = queue.Queue(maxsize=queue_size)
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._lines: Optional[int] = None
        self._stats = {"comparisons": 0, "overlap_sum": 0.0, "errors": 0, "dropped": 0, "last_error": "", "reachable": None,
                       "recall_sum": 0.0, "recall_n": 0}

    # ------------------------------------------------------------------ request side (never blocks, never raises)
    def submit(self, query: str, local_ids: list[str], local_ms: float, filtered: bool = False, limit: int = 10,
               filters: Optional[dict] = None, doc_ids: bool = False) -> bool:
        try:
            job = {"query": query, "local": list(local_ids), "local_ms": round(local_ms, 1), "filtered": bool(filtered), "k": max(1, int(limit)), "ts": self._clock(),
                   "lane": lane_of(filters, doc_ids)}
            self._queue.put_nowait(job)
        except queue.Full:
            with self._lock:
                self._stats["dropped"] += 1
            return False
        except Exception:  # noqa: BLE001
            return False
        self._ensure_worker()
        return True

    def _ensure_worker(self) -> None:
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._run, name="kafka-mopple-shadow", daemon=True)
                self._thread.start()

    def close(self, timeout: float = 2.0) -> None:
        thread = self._thread
        if thread is None or not thread.is_alive():
            return
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            return
        thread.join(timeout)

    def drain(self, timeout: float = 5.0) -> bool:
        """Wait until the queued comparisons are done (tests)."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self._queue.unfinished_tasks == 0:
                return True
            time.sleep(0.01)
        return False

    # ------------------------------------------------------------------ worker
    def _run(self) -> None:
        while True:
            job = self._queue.get()
            try:
                if job is None:
                    return
                self._compare(job)
            except Exception as exc:  # noqa: BLE001 — the worker must survive anything
                self._fail(f"{type(exc).__name__}: {exc}"[:200])
            finally:
                self._queue.task_done()

    def _compare(self, job: dict) -> None:
        local = job["local"]
        k = job["k"]
        started = time.perf_counter()
        error = ""
        mopple: list[str] = []
        unmapped: list[str] = []
        try:
            envelope = self._recall(job["query"], min(FETCH_MAX, k), self._timeout_s)
        except Exception as exc:  # noqa: BLE001
            envelope = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        mopple_ms = round((time.perf_counter() - started) * 1000, 1)
        if not isinstance(envelope, dict):
            error = "bad_envelope"
        elif not envelope.get("ok"):
            error = str(envelope.get("kind") or envelope.get("error") or "error")[:120]
        else:
            for hit in _hits(envelope):
                uri = hit.get("uri")
                if not isinstance(uri, str) or not uri.startswith(APP_PREFIX):
                    continue                                    # another app's document
                doc_id = doc_id_of(uri)
                if doc_id is None:
                    unmapped.append(uri[:200])
                elif doc_id not in mopple:
                    mopple.append(doc_id)
            mopple = mopple[:k]
        overlap = local_recall = None
        if not error:
            union = max(len(local), len(mopple))
            overlap = 1.0 if union == 0 else round(len(set(local) & set(mopple)) / union, 4)
            if local:
                local_recall = round(len(set(local) & set(mopple)) / len(local), 4)
        query_sha, query_len = query_fingerprint(job["query"])
        row = {"ts": round(job["ts"], 3), "query_sha": query_sha, "query_len": query_len, "filtered": job["filtered"],
               "lane": job.get("lane") or "text", "local_ids": local, "mopple_ids": mopple,
               "overlap_at_k": overlap, "local_recall": local_recall, "k": k, "missing_in_mopple": [i for i in local if i not in mopple] if not error else [],
               "missing_in_local": [i for i in mopple if i not in local], "unmapped_mopple_uris": unmapped,
               "local_ms": job["local_ms"], "mopple_ms": mopple_ms, "error": error}
        self._append(row)
        with self._lock:
            self._stats["comparisons"] += 1
            self._stats["reachable"] = not error
            if error:
                self._stats["errors"] += 1
                self._stats["last_error"] = error
            else:
                self._stats["overlap_sum"] += overlap or 0.0
                if local:           # share of the local page Mopple also found: the overlap is capped by the shorter list
                    self._stats["recall_sum"] += len(set(local) & set(mopple)) / len(local)
                    self._stats["recall_n"] += 1

    def _fail(self, message: str) -> None:
        with self._lock:
            self._stats["errors"] += 1
            self._stats["last_error"] = message
        log.warning("shadow comparison failed: %s", message)

    def _append(self, row: dict) -> None:
        line = json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n"
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8", newline="\n") as handle:
                handle.write(line)
            self._lines = (self._lines if self._lines is not None else self._count()) + 1
            if self._lines > self._max_lines + 200:
                self._trim()
        except OSError as exc:
            self._fail(f"log: {exc}"[:200])

    def _count(self) -> int:
        with open(self.path, "rb") as handle:
            return sum(1 for _ in handle)

    def _trim(self) -> None:
        with open(self.path, "r", encoding="utf-8", newline="\n") as handle:
            keep = handle.readlines()[-self._max_lines:]
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
            handle.writelines(keep)
        os.replace(tmp, self.path)
        self._lines = len(keep)

    # ------------------------------------------------------------------ status
    def summary(self, backend: str) -> dict[str, Any]:
        with self._lock:
            s = dict(self._stats)
        done = s["comparisons"] - s["errors"]
        out = {"backend": backend, "effective": effective(backend), "comparisons": s["comparisons"],
               "mean_overlap": round(s["overlap_sum"] / done, 4) if done > 0 else None,
               "mean_local_recall": round(s["recall_sum"] / s["recall_n"], 4) if s["recall_n"] else None, "errors": s["errors"],
               "last_error": s["last_error"], "mopple_reachable": s["reachable"], "dropped": s["dropped"]}
        if backend == "mopple":
            out["note"] = ("text searches are answered by Mopple and hydrated locally (knowledge.match: strict keeps the local matches, "
                           "semantic adds meaning); local answers on error, timeout, empty or incomplete")
        return out

