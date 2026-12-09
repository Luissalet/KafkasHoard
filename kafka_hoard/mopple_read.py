"""``knowledge.backend = mopple``: ``doc_search`` text searches answered by Mopple's Hoard and hydrated from the local database.

Mopple ranks the documents, Kafka's own pages answer. Mopple is asked for Kafka's ``document`` items (origin app ``kafka``,
personal sphere) with the content words of the query (the same words the local search uses: stopwords dropped). Each hit maps
back to a local document id by the importer's URI rule; ids that no longer exist locally, and archived documents (which the
local search leaves out too), drop out. Every remaining document gives at most ``PER_DOC`` page hits: the page Mopple cited
first, then its best local full-text pages; a page the local index does not match gets a plain excerpt of its own text.
The rows are built by the same code as the local answer, so the shape is identical; ``count`` and the ``limit`` cap work as before.

The local answer is served instead, and counted as a fallback, when Mopple fails, takes longer than ``timeout_s`` or finds
nothing where the local search finds something. Searches Mopple cannot honour stay local and are counted as ``local_only``:
any filter (``kind``, ``issuer``, ``state``, ``year``, ``doc_ids``: Mopple does not filter on them and a fixed window of hits
could miss what the filter keeps) and lookups without a single word of letters (a reference or a number). Nothing here writes."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Any, Callable, Optional

from .hoard_link.docs.textsearch import content_words, query_terms, snippet
from .mopple_shadow import APP_PREFIX, _hits, doc_id_of

TIMEOUT_S = 2.5                 # longer than this and the local answer is served
WINDOW = 20                     # documents asked of Mopple per search: 50 takes seconds, 20 stays well under the threshold
PER_DOC = 2                     # page hits listed per document (Mopple's own default for passages)
WORKERS = 4
FILTERS = ("kind", "issuer", "state", "year")
ARCHIVED = "archived"
LOCAL_FETCH = 200               # local full-text page hits read to choose pages and snippets (the store's maximum)

Recall = Callable[[str, int, float], dict]


def _locator_page(locator: Any) -> Optional[int]:
    if isinstance(locator, str) and locator.startswith("page:"):
        tail = locator[5:]
        if tail.isascii() and tail.isdecimal():
            return int(tail)
    return None


def resolve(hits: list[dict]) -> list[tuple[str, Optional[int]]]:
    """(document id, cited page or None) for Kafka's document hits, in Mopple's order, each document once.
    Another app's items and Kafka URIs that are not documents are ignored."""
    out: list[tuple[str, Optional[int]]] = []
    seen: set[str] = set()
    for hit in hits:
        uri = hit.get("uri")
        if not isinstance(uri, str) or not uri.startswith(APP_PREFIX):
            continue
        doc_id = doc_id_of(uri)
        if doc_id is None or doc_id in seen:
            continue
        seen.add(doc_id)
        out.append((doc_id, _locator_page(hit.get("locator"))))
    return out


class MoppleRead:
    def __init__(self, store: Any, recall_of: Callable[[], Recall], *, timeout_s: float = TIMEOUT_S, window: int = WINDOW):
        self.store = store
        self._recall_of = recall_of     # read at each call, so the shadow's client (and a test's fake) is the one used
        self.timeout_s, self.window = timeout_s, window
        self._pool: Optional[ThreadPoolExecutor] = None
        self._lock = threading.Lock()
        self._stats: dict[str, Any] = {"served_by_mopple": 0, "fallbacks": 0, "last_fallback_reason": "", "local_only": 0,
                                       "last_mopple_ms": None}

    @staticmethod
    def eligible(args: Any) -> bool:
        text = str(getattr(args, "query", "") or "").strip()
        if not text or any(getattr(args, name, "") for name in FILTERS) or getattr(args, "doc_ids", None) is not None:
            return False
        return any(any(ch.isalpha() for ch in word) for word in content_words(text))

    @staticmethod
    def mopple_query(text: str) -> str:
        """The words the local search matches on: Mopple ORs every word it is given, stopwords included."""
        return " ".join(content_words(str(text).strip())) or str(text).strip()

    def search(self, args: Any, local: dict[str, Any], render: Callable[[list[dict[str, Any]]], dict[str, Any]]) -> dict[str, Any]:
        """Mopple's answer rendered like the local one, or ``local`` (already computed) when Mopple cannot answer. Never raises."""
        if not self.eligible(args):
            self._count("local_only")
            return local
        try:
            return self._serve(args, local, render)
        except Exception as exc:  # noqa: BLE001 - a bug here must never cost the search
            return self._fallback(local, f"error: {type(exc).__name__}")

    def _serve(self, args: Any, local: dict[str, Any], render: Callable[[list[dict[str, Any]]], dict[str, Any]]) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            envelope = self._executor().submit(self._recall_of(), self.mopple_query(args.query), self.window, self.timeout_s).result(self.timeout_s)
        except FutureTimeout:
            return self._fallback(local, "timeout")
        except Exception as exc:  # noqa: BLE001
            return self._fallback(local, f"error: {type(exc).__name__}")
        with self._lock:
            self._stats["last_mopple_ms"] = round((time.perf_counter() - started) * 1000, 1)
        if not isinstance(envelope, dict):
            return self._fallback(local, "error: bad_envelope")
        if not envelope.get("ok"):
            return self._fallback(local, "error: " + str(envelope.get("kind") or envelope.get("error") or "error")[:120])
        answer = render(self._hydrate(args, resolve(_hits(envelope))))
        if not answer.get("count") and local.get("count"):
            return self._fallback(local, "empty")
        self._count("served_by_mopple")
        return answer

    def _hydrate(self, args: Any, found: list[tuple[str, Optional[int]]]) -> list[dict[str, Any]]:
        """Page hits in the local search's form (``doc_id``, ``page``, ``snippet``), documents in Mopple's order."""
        limit = max(1, int(getattr(args, "limit", 10) or 10))
        docs = [(doc_id, cited) for doc_id, cited in found if self._visible(doc_id)]
        if not docs:
            return []
        ranked: dict[str, list[dict[str, Any]]] = {}
        for hit in self.store.search(args.query, doc_ids=[d for d, _ in docs], limit=LOCAL_FETCH):
            ranked.setdefault(hit["doc_id"], []).append(hit)
        terms = query_terms(args.query)
        out: list[dict[str, Any]] = []
        for doc_id, cited in docs:
            by_page = {h["page"]: h for h in ranked.get(doc_id, [])}
            pages = [cited] if cited is not None and (cited in by_page or self._page_exists(doc_id, cited)) else []
            pages += [p for p in by_page if p not in pages]
            if not pages:
                first = self._first_page(doc_id)
                pages = [first] if first is not None else []
            for page in pages[:PER_DOC]:
                hit = by_page.get(page)
                text = hit["snippet"] if hit else snippet(self.store.page_text(doc_id, page), terms)
                out.append({"doc_id": doc_id, "page": page, "snippet": text})
                if len(out) >= limit:
                    return out
        return out

    def _visible(self, doc_id: str) -> bool:
        row = self.store.db.one("SELECT state FROM documents WHERE id = ?", (doc_id,))
        return row is not None and row["state"] != ARCHIVED

    def _page_exists(self, doc_id: str, page: int) -> bool:
        return self.store.db.one("SELECT 1 FROM pages WHERE doc_id = ? AND page = ?", (doc_id, int(page))) is not None

    def _first_page(self, doc_id: str) -> Optional[int]:
        row = self.store.db.one("SELECT MIN(page) AS page FROM pages WHERE doc_id = ?", (doc_id,))
        return int(row["page"]) if row is not None and row["page"] is not None else None

    def _executor(self) -> ThreadPoolExecutor:
        with self._lock:
            if self._pool is None:
                self._pool = ThreadPoolExecutor(max_workers=WORKERS, thread_name_prefix="kafka-mopple-read")
            return self._pool

    def _count(self, key: str) -> None:
        with self._lock:
            self._stats[key] += 1

    def _fallback(self, local: dict[str, Any], reason: str) -> dict[str, Any]:
        with self._lock:
            self._stats["fallbacks"] += 1
            self._stats["last_fallback_reason"] = reason
        return local

    def summary(self) -> dict[str, Any]:
        with self._lock:
            return {**self._stats, "timeout_s": self.timeout_s}

    def close(self) -> None:
        pool, self._pool = self._pool, None
        if pool is not None:
            pool.shutdown(wait=False, cancel_futures=True)