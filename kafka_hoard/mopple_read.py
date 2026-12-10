"""``knowledge.backend = mopple``: ``doc_search`` answered by Mopple's Hoard and hydrated from the local database.

The setting ``knowledge.match`` chooses the rule.

``strict`` (default) behaves like the local search; Mopple only decides the order. Mopple is asked for passages of Kafka's
documents (origin app ``kafka``, personal sphere, ``granularity: passage``, up to ``PER_DOCUMENT`` per document) that hold every
content word of the query (``match: all``), in its relevance order, ``PAGE_SIZE`` at a time (``offset``, ``total``,
``has_more``). Each passage maps back to a local page by the importer's rule (document URI and ``page:N`` locator; identical
pages named in ``also_in`` count as well). Only pages the local search itself matches are kept, each with the local snippet,
so nothing is listed for its meaning alone, archived documents and unknown ids drop out, and the filters (``kind``, ``issuer``,
``state``, ``year``, ``doc_ids``) apply exactly as they do locally. ``count`` and ``limit`` work as before.

Mopple matches whole words inside one page's text; the local search matches prefixes of light word stems in the title, the
issuer and the page text. When a word of the query matches only as the start of longer words (``factura`` in ``facturas``),
Mopple is asked instead for any of the words of the local pages that start with each stem (``match: text``); keeping only
the local pages restores the AND (see :meth:`MoppleRead.plan`). A search with a page that matches only through its title or
issuer (not in Mopple's passages) stays local and is counted as ``local_only`` with the reason ``title_or_issuer``, one
whose stems start too many words with ``prefix``; so are lookups without a word of letters (``lookup``) and searches the
local index does not match at all (``no_match``: the strict answer is empty, so Mopple is not asked). The local answer is
served as a fallback when Mopple fails, is slower than ``timeout_s`` (all of its calls together), or lists fewer of the local
pages than the answer needs (``empty``, ``incomplete``: its copy of the documents is behind).

``semantic`` is the earlier rule: any word plus meaning, over a window of ``WINDOW`` documents, with at most ``PER_DOC`` pages per
document chosen by Kafka (the page Mopple cited, then the best local pages, else a plain excerpt); searches with a filter stay
local. Nothing here writes.

Filters are applied here, not sent as a ``meta`` filter: Kafka's items in the central memory carry no ``meta`` yet (a ``meta``
filter found nothing, measured 2026-12-09), and pages outside the filter cost nothing but a dropped key (one call either way)."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from .hoard_link.docs.textsearch import PREFIX_MIN_CHARS, content_words, fold, query_terms, snippet, stem, tokens
from .mopple_shadow import APP_PREFIX, _hits, doc_id_of

MATCH_SETTING = "knowledge.match"
MATCHES = ("strict", "semantic")
TIMEOUT_S = 2.5                 # longer than this and the local answer is served
WORKERS = 4
FILTERS = ("kind", "issuer", "state", "year")
ARCHIVED = "archived"
# strict
PAGE_SIZE = 100                 # passages per call (the tool's maximum)
MAX_CALLS = 4                   # calls per search at most
PER_DOCUMENT = 20               # the tool's maximum: the local search does not cap the pages of one document
FILTERS_VIA_MOPPLE = True       # filtered searches are ordered by Mopple too (the filter itself is applied locally)
MAX_EXPANSIONS = 32             # words a prefix may stand for before the search stays local
MAX_TERMS = 12                  # query words the local search uses (fts_query's default)
SCOPE = {"sphere": "personal"}
LOCAL_ONLY_REASONS = ("lookup", "filter", "no_match", "prefix", "title_or_issuer")
# semantic
WINDOW = 20                     # documents asked of Mopple per search: 50 takes seconds, 20 stays well under the threshold
PER_DOC = 2                     # page hits listed per document (Mopple's own default for passages)
LOCAL_FETCH = 200               # local full-text page hits read to choose pages and snippets (the store's maximum)

Recall = Callable[[str, int, float], dict]
Passages = Callable[[dict, float], dict]


_NAMED = ("source_app", "granularity", "per_document", "match", "order", "offset")


def default_passages(arguments: dict, timeout_s: float) -> dict:
    """``mopple_recall`` with every argument as given, through the shared client's public ``recall``: the named options as
    keywords, anything else through ``options``."""
    from .hoard_link import fam_know
    rest = dict(arguments)
    named = {name: rest.pop(name, None) for name in _NAMED}
    query, scope, kinds = rest.pop("query"), rest.pop("scope", None), rest.pop("kinds", None)
    as_of, limit = rest.pop("as_of", None), rest.pop("limit", 10)
    return fam_know.recall(query, scope, kinds, as_of, limit, **named, options=rest or None, timeout_s=timeout_s)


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


def passage_pages(hits: list[dict]) -> list[tuple[str, int]]:
    """(document id, page) of every Kafka page a passage hit names, in Mopple's order: the hit itself, then the identical
    pages of other documents listed in ``also_in``. Another app's items, non-document URIs and locators that are not
    ``page:N`` are ignored; repeats are kept (the caller dedupes)."""
    out: list[tuple[str, int]] = []
    for hit in hits:
        also = hit.get("also_in")
        for entry in [hit, *(a for a in (also if isinstance(also, list) else []) if isinstance(a, dict))]:
            doc_id, page = doc_id_of(entry.get("uri")), _locator_page(entry.get("locator"))
            if doc_id is not None and page is not None:
                out.append((doc_id, page))
    return out


def has_letters(text: str) -> bool:
    return any(any(ch.isalpha() for ch in word) for word in content_words(text))


class MoppleRead:
    def __init__(self, store: Any, recall_of: Callable[[], Recall], *, timeout_s: float = TIMEOUT_S, window: int = WINDOW,
                 match_of: Callable[[], str] = lambda: "strict", passages: Passages = default_passages):
        self.store = store
        self._recall_of = recall_of     # read at each call, so the shadow's client (and a test's fake) is the one used
        self._match_of = match_of
        self.passages = passages        # strict: one mopple_recall call with every argument (tests replace it)
        self.timeout_s, self.window = timeout_s, window
        self._pool: Optional[ThreadPoolExecutor] = None
        self._slots = threading.BoundedSemaphore(WORKERS)
        self._lock = threading.Lock()
        self._stats: dict[str, Any] = {"served_by_mopple": 0, "fallbacks": 0, "last_fallback_reason": "", "local_only": 0,
                                       "local_only_reasons": {r: 0 for r in LOCAL_ONLY_REASONS}, "last_mopple_ms": None,
                                       "last_mopple_calls": None, "unmatched_pages": 0, "prefix_expanded": 0}

    def match(self) -> str:
        try:
            value = str(self._match_of() or "")
        except Exception:  # noqa: BLE001 - a broken setting read means the default
            value = ""
        return value if value in MATCHES else "strict"

    @staticmethod
    def eligible(args: Any) -> bool:
        """Semantic rule: a free-text search without filters, with at least one word of letters."""
        text = str(getattr(args, "query", "") or "").strip()
        if not text or any(getattr(args, name, "") for name in FILTERS) or getattr(args, "doc_ids", None) is not None:
            return False
        return has_letters(text)

    @staticmethod
    def mopple_query(text: str) -> str:
        """The words the local search matches on (stopwords and one-letter words dropped)."""
        return " ".join(content_words(str(text).strip())) or str(text).strip()

    def search(self, args: Any, local: dict[str, Any], render: Callable[[list[dict[str, Any]]], dict[str, Any]], *,
               doc_ids: Optional[list[str]] = None) -> dict[str, Any]:
        """Mopple's answer rendered like the local one, or ``local`` (already computed) when Mopple cannot answer. Never raises.
        ``doc_ids`` is the cleaned list the local search used."""
        try:
            if self.match() == "semantic":
                if not self.eligible(args):
                    return self._local_only(local, "filter" if has_letters(str(getattr(args, "query", "") or "")) else "lookup")
                return self._serve(args, local, render)
            return self._strict(args, local, render, doc_ids)
        except Exception as exc:  # noqa: BLE001 - a bug here must never cost the search
            return self._fallback(local, f"error: {type(exc).__name__}")

    # ------------------------------------------------------------------ strict
    def _strict(self, args: Any, local: dict[str, Any], render: Callable[[list[dict[str, Any]]], dict[str, Any]],
                doc_ids: Optional[list[str]]) -> dict[str, Any]:
        text = str(getattr(args, "query", "") or "").strip()
        if not text or not has_letters(text):
            return self._local_only(local, "lookup")
        filters = {name: str(getattr(args, name, "") or "") for name in FILTERS}
        if doc_ids is None and getattr(args, "doc_ids", None) is not None:
            doc_ids = list(dict.fromkeys(str(i).strip() for i in args.doc_ids if str(i).strip()))[:100]
        if (any(filters.values()) or doc_ids is not None) and not FILTERS_VIA_MOPPLE:
            return self._local_only(local, "filter")
        pages = self.store.match_pages(text, doc_ids=doc_ids, **filters)                  # the local search, every match
        if not pages:
            return self._local_only(local, "no_match")
        reason, query, match = self.plan(text, pages, doc_ids, filters)
        if reason:
            return self._local_only(local, reason)
        if match == "text":
            self._count("prefix_expanded")
        by_key = {(p["doc_id"], p["page"]): p for p in pages}
        limit = max(1, int(getattr(args, "limit", 10) or 10))
        need = min(limit, len(by_key))
        started = time.perf_counter()
        outcome, reason = self._remote(self._collect, query, match, set(by_key), need, started)
        if reason:
            return self._fallback(local, reason)
        with self._lock:
            self._stats["last_mopple_ms"] = round((time.perf_counter() - started) * 1000, 1)
            self._stats["last_mopple_calls"] = outcome["calls"]
            self._stats["unmatched_pages"] += outcome["unmatched"]
        if outcome["error"]:
            return self._fallback(local, outcome["error"])
        found = outcome["found"]
        if len(found) < need:
            return self._fallback(local, "incomplete" if found else "empty")
        hits = [{k: by_key[key][k] for k in ("doc_id", "page", "snippet")} for key in found[:limit]]
        self._count("served_by_mopple")
        return render(hits)

    def plan(self, text: str, pages: list[dict[str, Any]], doc_ids: Optional[list[str]], filters: dict[str, str]) -> tuple[str, str, str]:
        """How Mopple can list every local page: ``(reason, query, match)``. ``reason`` is ``""`` when it can:

        * every word is whole in the page text of every local page: the content words with ``match: all``;
        * some word matches only as the start of a longer one (``factura`` in ``facturas``): the words of the local pages that
          start with each stem, OR'ed (``match: text``); only local pages are kept, so the AND of the local search stands.

        It cannot (``title_or_issuer``) when a page matches only through its title or issuer, which Mopple's passages do not
        hold, nor (``prefix``) when the stems start more than ``MAX_EXPANSIONS`` different words."""
        keys = {(p["doc_id"], p["page"]) for p in pages}

        def same(rows: list[dict[str, Any]]) -> bool:
            return {(r["doc_id"], r["page"]) for r in rows} == keys

        if not same(self.store.match_pages(text, doc_ids=doc_ids, text_only=True, **filters)):
            return "title_or_issuer", "", ""
        if same(self.store.match_pages(text, doc_ids=doc_ids, words="whole", text_only=True, **filters)):
            return "", self.mopple_query(text), "all"
        words = self.expansions(text, keys)
        if not words or len(words) > MAX_EXPANSIONS:
            return "prefix", "", ""
        return "", " ".join(words), "text"

    def expansions(self, text: str, keys: set[tuple[str, int]]) -> list[str]:
        """The words of these pages' text that the local search's terms match: the whole word for a term shorter than
        ``PREFIX_MIN_CHARS``, else every word starting with the term's light stem. Folded, sorted, each once."""
        terms: list[tuple[str, bool]] = []
        for word in dict.fromkeys(w.lower() for w in content_words(text)):
            prefix = len(word) >= PREFIX_MIN_CHARS
            terms.append((fold(stem(word)) if prefix else fold(word), prefix))
        terms = terms[:MAX_TERMS]
        found: set[str] = set()
        for doc_id, page in keys:
            for token in set(tokens(self.store.page_text(doc_id, page))):
                if any(token.startswith(t) if prefix else token == t for t, prefix in terms):
                    found.add(token)
        return sorted(found)

    def _collect(self, query: str, match: str, wanted: set[tuple[str, int]], need: int, started: float) -> dict[str, Any]:
        """Mopple's pages that the local search matches, in Mopple's order, read call after call until ``need`` are found."""
        found: list[tuple[str, int]] = []
        seen: set[tuple[str, int]] = set()
        unmatched, calls, offset = 0, 0, 0
        as_of = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")      # the same order on every call

        def done(error: str = "") -> dict[str, Any]:
            return {"found": found, "calls": calls, "unmatched": unmatched, "error": error}

        while calls < MAX_CALLS and len(found) < need:
            remaining = self.timeout_s - (time.perf_counter() - started)
            if remaining <= 0:
                return done("timeout")
            arguments = {"query": query, "scope": dict(SCOPE), "kinds": ["document"], "source_app": "kafka", "as_of": as_of,
                         "granularity": "passage", "per_document": PER_DOCUMENT, "match": match, "order": "relevance",
                         "offset": offset, "limit": PAGE_SIZE}
            envelope = self.passages(arguments, remaining)
            calls += 1
            if not isinstance(envelope, dict):
                return done("error: bad_envelope")
            if not envelope.get("ok"):
                return done("error: " + str(envelope.get("kind") or envelope.get("error") or "error")[:120])
            result = envelope.get("result")
            hits = _hits(envelope)
            for key in passage_pages(hits):
                if key in seen:
                    continue
                seen.add(key)
                if key in wanted:
                    found.append(key)
                else:
                    unmatched += 1
            if not hits or not (isinstance(result, dict) and result.get("has_more") is True):
                break
            offset += len(hits)
        return done()

    # ------------------------------------------------------------------ semantic
    def _serve(self, args: Any, local: dict[str, Any], render: Callable[[list[dict[str, Any]]], dict[str, Any]]) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            envelope, reason = self._remote(self._recall_of(), self.mopple_query(args.query), self.window, self.timeout_s)
            if reason:
                return self._fallback(local, reason)
        except Exception as exc:  # noqa: BLE001
            return self._fallback(local, f"error: {type(exc).__name__}")
        with self._lock:
            self._stats["last_mopple_ms"] = round((time.perf_counter() - started) * 1000, 1)
            self._stats["last_mopple_calls"] = 1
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

    # ------------------------------------------------------------------ plumbing
    def _remote(self, work: Callable[..., Any], *args: Any) -> tuple[Any, str]:
        # A timed-out caller leaves any active request in its slot until the transport actually returns.
        if not self._slots.acquire(blocking=False):
            return None, "busy"
        try:
            future = self._executor().submit(work, *args)
        except BaseException:
            self._slots.release()
            raise
        future.add_done_callback(lambda _: self._slots.release())
        try:
            return future.result(self.timeout_s), ""
        except FutureTimeout:
            future.cancel()
            return None, "timeout"

    def _executor(self) -> ThreadPoolExecutor:
        with self._lock:
            if self._pool is None:
                self._pool = ThreadPoolExecutor(max_workers=WORKERS, thread_name_prefix="kafka-mopple-read")
            return self._pool

    def _count(self, key: str) -> None:
        with self._lock:
            self._stats[key] += 1

    def _local_only(self, local: dict[str, Any], reason: str) -> dict[str, Any]:
        with self._lock:
            self._stats["local_only"] += 1
            self._stats["local_only_reasons"][reason] = self._stats["local_only_reasons"].get(reason, 0) + 1
        return local

    def _fallback(self, local: dict[str, Any], reason: str) -> dict[str, Any]:
        with self._lock:
            self._stats["fallbacks"] += 1
            self._stats["last_fallback_reason"] = reason
        return local

    def summary(self) -> dict[str, Any]:
        with self._lock:
            stats = {**self._stats, "local_only_reasons": dict(self._stats["local_only_reasons"])}
        return {**stats, "match": self.match(), "timeout_s": self.timeout_s}

    def close(self) -> None:
        pool, self._pool = self._pool, None
        if pool is not None:
            pool.shutdown(wait=False, cancel_futures=True)
