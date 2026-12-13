"""Spanish legislation kept on this computer, with its history, so a paper can cite the article in force on its own date.

The corpus is a git repository of the consolidated BOE texts in Markdown (one file per norm, one commit per reform with the dates
of publication and entry into force in its trailers: ``Norm-Id``, ``Source-Date``, ``Effective-Date``, ``Affected articles``).
Kafka keeps a *blobless* clone in ``data/legal/legalize-es`` (about 170 MB: every commit and tree, the texts are fetched the first
time a version is read and stay local). ``KAFKA_LAW_REPO`` points at another clone.

* ``LawCorpus.index()`` reads the commit metadata (no texts) into ``law_norms``: id, ELI type/year/number, title, versions.
* ``find("Ley 39/2015")``, ``find("lpac")``, ``find("BOE-A-2015-10565")`` or words of the title resolve a norm.
* ``article(norm, "30", "2024-05-01")`` gives the article as it read on that date (the version whose entry into force is the last
  one on or before the date), with the reform that set it and the BOE link; ``article_history`` lists the versions that changed it.
* ``cite_document`` stores, per filed paper, the norms its deadlines rest on (``RULE_CITES``) and the ones its own text names, each
  frozen at the paper's date; ``changes`` reports the citations of papers still open whose article reads differently today.

Kafka does not give legal advice: it quotes the official consolidated text, which the BOE itself calls informative.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import subprocess
import threading
import unicodedata
from collections import OrderedDict
from datetime import date
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

from .errors import KafkaError

log = logging.getLogger("kafka.law")

REPO_URL = "https://github.com/legalize-dev/legalize-es.git"
ATTRIBUTION = "Fuente: Agencia Estatal Boletín Oficial del Estado (https://www.boe.es). Texto consolidado de carácter meramente informativo."
GIT_TIMEOUT_S = 600
TEXT_CACHE = 24
EXCERPT = 700

# ---------------------------------------------------------------- names people use for the usual norms (all checked in the corpus)
ALIASES: dict[str, tuple[str, str]] = {
    "lpac": ("BOE-A-2015-10565", "Ley 39/2015 del Procedimiento Administrativo Común"),
    "ley de procedimiento administrativo": ("BOE-A-2015-10565", ""),
    "lrjsp": ("BOE-A-2015-10566", "Ley 40/2015 de Régimen Jurídico del Sector Público"),
    "ley de trafico": ("BOE-A-2015-11722", "Ley sobre Tráfico y Seguridad Vial (RDL 6/2015)"),
    "lsv": ("BOE-A-2015-11722", ""),
    "ley de seguridad vial": ("BOE-A-2015-11722", ""),
    "reglamento general de circulacion": ("BOE-A-2003-23514", "Reglamento General de Circulación (RD 1428/2003)"),
    "rgc": ("BOE-A-2003-23514", ""),
    "ley de contrato de seguro": ("BOE-A-1980-22501", "Ley 50/1980 de Contrato de Seguro"),
    "lcs": ("BOE-A-1980-22501", ""),
    "ley de consumidores": ("BOE-A-2007-20555", "Ley General para la Defensa de los Consumidores y Usuarios (RDL 1/2007)"),
    "trlgdcu": ("BOE-A-2007-20555", ""),
    "lgdcu": ("BOE-A-2007-20555", ""),
    "ley de arrendamientos urbanos": ("BOE-A-1994-26003", "Ley 29/1994 de Arrendamientos Urbanos"),
    "lau": ("BOE-A-1994-26003", ""),
    "codigo civil": ("BOE-A-1889-4763", "Código Civil"),
    "ley general tributaria": ("BOE-A-2003-23186", "Ley 58/2003 General Tributaria"),
    "lgt": ("BOE-A-2003-23186", ""),
    "ley de enjuiciamiento civil": ("BOE-A-2000-323", "Ley 1/2000 de Enjuiciamiento Civil"),
    "lec": ("BOE-A-2000-323", ""),
    "ley de propiedad horizontal": ("BOE-A-1960-10906", "Ley 49/1960 sobre propiedad horizontal"),
    "lph": ("BOE-A-1960-10906", ""),
    "estatuto de los trabajadores": ("BOE-A-2015-11430", "Estatuto de los Trabajadores (RDL 2/2015)"),
    "irpf": ("BOE-A-2006-20764", "Ley 35/2006 del IRPF"),
    "lirpf": ("BOE-A-2006-20764", ""),
    "iva": ("BOE-A-1992-28740", "Ley 37/1992 del IVA"),
    "liva": ("BOE-A-1992-28740", ""),
    "proteccion de datos": ("BOE-A-2018-16673", "Ley Orgánica 3/2018 de Protección de Datos"),
    "lopdgdd": ("BOE-A-2018-16673", ""),
    "ley general de telecomunicaciones": ("BOE-A-2022-10757", "Ley 11/2022 General de Telecomunicaciones"),
}
LPAC, LSV, LCS, CONSUMERS, LAU, LGT = ("BOE-A-2015-10565", "BOE-A-2015-11722", "BOE-A-1980-22501", "BOE-A-2007-20555",
                                     "BOE-A-1994-26003", "BOE-A-2003-23186")

# The norm and article each kind of deadline rests on (the rules in extract/rules.py), per document kind ("*" any).
RULE_CITES: dict[str, list[tuple[str, str, str, str]]] = {
    # deadline kind: [(document kind or *, norm, article, why)]
    "fine_discount": [("*", LSV, "94", "Pago con reducción del 50 % dentro de los 20 días naturales (procedimiento abreviado).")],
    "appeal": [("fine", LSV, "95", "Alegaciones en el procedimiento sancionador ordinario de tráfico."),
               ("*", LPAC, "30", "Cómputo de plazos administrativos: días hábiles desde el día siguiente a la notificación."),
               ("official_notice", LPAC, "122", "Plazo del recurso de alzada."),
               ("official_notice", LPAC, "124", "Plazo del recurso de reposición.")],
    "cancel_by": [("insurance", LCS, "22", "Oposición a la prórroga del seguro: un mes de antelación el tomador, dos el asegurador."),
                  ("contract", LAU, "10", "Prórroga del arrendamiento de vivienda y preaviso para no renovar.")],
    "renewal": [("insurance", LCS, "22", "Duración y prórroga del contrato de seguro."),
                ("contract", LAU, "10", "Prórroga del arrendamiento de vivienda.")],
    "warranty_end": [("*", CONSUMERS, "120", "Plazo de la garantía legal: tres años desde la entrega (bienes).")],
    "tax": [("*", LGT, "62", "Plazos para el pago de las deudas tributarias.")],
    "payment": [("tax", LGT, "62", "Plazos para el pago de las deudas tributarias."),
                ("official_notice", LPAC, "30", "Cómputo de plazos administrativos.")],
}
RULE_NEEDS = {LAU: ("arrend", "alquiler", "inquilin")}      # a norm cited by rule only when the paper's text says this


# ---------------------------------------------------------------- text helpers
def fold(text: str) -> str:
    text = unicodedata.normalize("NFD", str(text or "").lower())
    return re.sub(r"\s+", " ", "".join(c for c in text if unicodedata.category(c) != "Mn")).strip()


def fold_same_length(text: str) -> str:
    """Lower case without accents, one character for each character of ``text`` (positions map back to the original)."""
    out = []
    for c in str(text or ""):
        d = "".join(x for x in unicodedata.normalize("NFD", c.lower()) if unicodedata.category(x) != "Mn")
        out.append(d[0] if d else " ")
    return "".join(out)


_UNITS = ["", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve"]
_TEENS = {10: "diez", 11: "once", 12: "doce", 13: "trece", 14: "catorce", 15: "quince", 16: "dieciseis", 17: "diecisiete", 18: "dieciocho",
          19: "diecinueve", 20: "veinte", 21: "veintiuno", 22: "veintidos", 23: "veintitres", 24: "veinticuatro", 25: "veinticinco",
          26: "veintiseis", 27: "veintisiete", 28: "veintiocho", 29: "veintinueve"}
_TENS = {3: "treinta", 4: "cuarenta", 5: "cincuenta", 6: "sesenta", 7: "setenta", 8: "ochenta", 9: "noventa"}
_HUNDREDS = {1: "ciento", 2: "doscientos", 3: "trescientos", 4: "cuatrocientos", 5: "quinientos", 6: "seiscientos", 7: "setecientos",
             8: "ochocientos", 9: "novecientos"}
ORDINALS = {"primero": 1, "segundo": 2, "tercero": 3, "cuarto": 4, "quinto": 5, "sexto": 6, "septimo": 7, "octavo": 8, "noveno": 9, "decimo": 10}
SUFFIXES = ("bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "nonies", "decies")


def _words(n: int) -> str:
    if n == 100:
        return "cien"
    h, r = divmod(n, 100)
    parts = [_HUNDREDS[h]] if h else []
    if r:
        if r < 10:
            parts.append(_UNITS[r])
        elif r < 30:
            parts.append(_TEENS[r])
        else:
            t, u = divmod(r, 10)
            parts.append(_TENS[t] + (f" y {_UNITS[u]}" if u else ""))
    return " ".join(parts)


WORD_NUMBERS = {_words(n): n for n in range(1, 1000)}


def article_key(label: str) -> str:
    """One spelling per article: «Artículo 30.» «art. 30» «artículo treinta» → «30»; «Artículo 9 bis» → «9 bis»;
    «Disposición adicional tercera» → «disposicion adicional tercera»; «ANEXO I» → «anexo i»."""
    text = fold(label).strip(" .:;,")
    text = re.sub(r"^(articulos?\b|arts?\b\.?)\s*", "", text)
    if not text:
        return ""
    if text.startswith(("disposicion", "anexo", "preambulo")):
        return text
    m = re.match(r"^(\d+)(?:\s*\.?\s*(" + "|".join(SUFFIXES) + r"))?\b", text)
    if m:
        return m.group(1) + (f" {m.group(2)}" if m.group(2) else "")
    tokens = text.split(" ")
    suffix = ""
    if len(tokens) > 1 and tokens[-1] in SUFFIXES:
        suffix, tokens = tokens[-1], tokens[:-1]
    base = " ".join(tokens)
    number = WORD_NUMBERS.get(base) or ORDINALS.get(base)
    if number:
        return f"{number}" + (f" {suffix}" if suffix else "")
    return base + (f" {suffix}" if suffix else "")


def article_label(key: str) -> str:
    if not key:
        return ""
    if key[0].isdigit():
        return f"art. {key}"
    return key[:1].upper() + key[1:]


def _heading_key(line: str) -> tuple[int, str, str]:
    """``(level, key, heading text)`` for a Markdown heading that opens an article, a provision or an annex; level 0 otherwise."""
    m = re.match(r"^(#{1,6})\s+(.*)$", line)
    if not m:
        return 0, "", ""
    head = m.group(2).strip()
    folded = fold(head)
    if not folded.startswith(("articulo", "disposicion", "anexo")):
        return len(m.group(1)), "", head
    first = re.split(r"\.\s|\.$", head, maxsplit=1)[0]
    return len(m.group(1)), article_key(first), head


def split_articles(markdown: str) -> "OrderedDict[str, dict[str, Any]]":
    """Articles of a norm by key, in order: ``{key: {"heading", "text", "line"}}`` (the first one wins when a key repeats)."""
    out: "OrderedDict[str, dict[str, Any]]" = OrderedDict()
    lines = markdown.splitlines()
    current: Optional[tuple[int, str, str, int]] = None
    body: list[str] = []

    def close() -> None:
        if current and current[1] and current[1] not in out:
            out[current[1]] = {"heading": current[2], "text": "\n".join(body).strip(), "line": current[3] + 1}

    for i, line in enumerate(lines):
        level, key, head = _heading_key(line)
        if level:
            if current is not None and level <= current[0]:
                close()
                current, body = None, []
            if key:
                close() if current else None
                current, body = (level, key, head, i), []
                continue
        if current is not None:
            body.append(line)
    close()
    return out


def frontmatter(markdown: str) -> dict[str, str]:
    m = re.match(r"^---\n(.*?)\n---", markdown, re.S)
    out: dict[str, str] = {}
    if m:
        for line in m.group(1).splitlines():
            k, sep, v = line.partition(":")
            if sep and not line.startswith(" "):
                out[k.strip()] = v.strip().strip('"')
    return out


def trailers(body: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in (body or "").splitlines():
        m = re.match(r"^([A-Z][A-Za-z-]*(?: articles)?):\s*(.*)$", line.strip())
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


def norm_path(norm_id: str, directory: str = "es") -> str:
    return f"{directory}/{hashlib.sha1(norm_id.encode('utf-8')).hexdigest()[:2]}/{norm_id}.md"


ELI_RX = re.compile(r"https?://www\.boe\.es/eli/([a-z-]+)/([a-z]+)/(\d{4})/\d{2}/\d{2}/([^/\s]+)")
TYPE_WORDS = [("real decreto legislativo", ["rdlg"]), ("real decreto-ley", ["rdl"]), ("real decreto ley", ["rdl"]),
              ("real decreto", ["rd"]), ("decreto legislativo", ["dlg"]), ("decreto-ley", ["dl"]), ("ley organica", ["lo"]),
              ("ley foral", ["lf"]), ("ley", ["l"]), ("rdleg", ["rdlg"]), ("rdlg", ["rdlg"]), ("rdl", ["rdlg", "rdl"]),
              ("r.d.l.", ["rdlg", "rdl"]), ("rd", ["rd"]), ("r.d.", ["rd"]), ("lo", ["lo"]), ("orden", ["o"]), ("decreto", ["d"])]
NUMBER_RX = re.compile(r"(?<![\w/])(" + "|".join(r"\s+".join(re.escape(p) for p in w.split(" ")) for w, _ in TYPE_WORDS) + r")\s+(?:n\.?º\s*)?([a-z]{2,5}/)?(\d{1,5})/(\d{4})\b")
ARTICLE_RX = re.compile(r"\bart(?:iculo|s?\.)\s*(\d+(?:\s*(?:" + "|".join(SUFFIXES) + r"))?)", re.I)


def parse_reference(query: str) -> Optional[tuple[list[str], int, str]]:
    """«Ley 39/2015» → (["l"], 2015, "39"); «Orden HFP/417/2017» → (["o"], 2017, "hfp417"); None when it is not a number."""
    m = NUMBER_RX.search(fold(query))
    if not m:
        return None
    word = re.sub(r"\s+", " ", m.group(1))
    types = next(t for w, t in TYPE_WORDS if w == word)
    prefix = (m.group(2) or "").rstrip("/")
    return types, int(m.group(4)), f"{prefix}{int(m.group(3))}"


def _iso(value: Any) -> str:
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip()[:10]
    return text if re.match(r"^\d{4}-\d{2}-\d{2}$", text) else ""


TYPE_LABELS = {"l": "Ley", "lo": "Ley Orgánica", "rdlg": "Real Decreto Legislativo", "rdl": "Real Decreto-ley", "rd": "Real Decreto",
               "dlg": "Decreto Legislativo", "dl": "Decreto-ley", "lf": "Ley Foral", "o": "Orden", "d": "Decreto"}


def display_title(r: dict[str, Any]) -> str:
    """The stored title, led by «Ley 39/2015 ·» when the title itself does not say its number."""
    title = r.get("title") or r.get("id") or ""
    label = TYPE_LABELS.get(r.get("eli_type") or "")
    number = str(r.get("number") or "")
    if label and r.get("year") and number.isdigit() and f"{number}/{r['year']}" not in title:
        return f"{label} {number}/{r['year']} · {title}"
    return title


class LawError(KafkaError):
    """``LawError(code, message, hint)``: a corpus that is not there yet, a norm or article not found, git failing."""

    STATUS = {**KafkaError.STATUS, "missing": 503, "git": 502, "timeout": 504}


# ================================================================ the corpus
class LawCorpus:
    """The local clone, its index in ``law_norms`` and the reading of versions and articles. Thread-safe for reads; one sync at a time."""

    def __init__(self, repo_dir: Path, db: Any, *, settings_get: Callable[[str, Optional[str]], Optional[str]],
                 settings_set: Callable[[str, str], None], runner: Optional[Callable[..., subprocess.CompletedProcess]] = None,
                 offline: bool = False, url: str = REPO_URL):
        self.repo = Path(repo_dir)
        self.db = db
        self.get, self.set = settings_get, settings_set
        self.offline = offline
        self.url = url
        self._run = runner or subprocess.run
        self._sync_lock = threading.Lock()
        self._texts: "OrderedDict[tuple[str, str], str]" = OrderedDict()
        self._versions: dict[str, tuple[str, list[dict[str, Any]]]] = {}
        self._cache_lock = threading.Lock()

    # ------------------------------------------------------------ git
    def git(self, *args: str, timeout: float = GIT_TIMEOUT_S, check: bool = True, cwd: Optional[Path] = None) -> str:
        cmd = ["git", "-c", "core.quotepath=off", *(["-C", str(self.repo)] if cwd is None else []), *args]
        kw: dict[str, Any] = {"capture_output": True, "timeout": timeout}
        if os.name == "nt":
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            proc = self._run(cmd, cwd=str(cwd) if cwd else None, **kw)
        except FileNotFoundError as exc:
            raise LawError("unavailable", "git is not installed.", "Install git to keep the legislation corpus.") from exc
        except subprocess.TimeoutExpired as exc:
            raise LawError("timeout", f"git {args[0]} took too long.", "Try again; the first read of a law downloads its text.") from exc
        out = proc.stdout.decode("utf-8", "replace") if isinstance(proc.stdout, bytes) else (proc.stdout or "")
        if check and proc.returncode != 0:
            err = proc.stderr.decode("utf-8", "replace") if isinstance(proc.stderr, bytes) else (proc.stderr or "")
            raise LawError("git", f"git {args[0]} failed: {err.strip()[:300]}", "Check the network on the first read of a law, or run kafka_law_sync.")
        return out

    def available(self) -> bool:
        return (self.repo / ".git").exists() or (self.repo / "HEAD").exists() and (self.repo / "objects").exists()

    def head(self) -> str:
        if not self.available():
            return ""
        try:
            return self.git("rev-parse", "HEAD", timeout=30).strip()
        except LawError:
            return ""

    def setup(self) -> dict[str, Any]:
        """Clone the corpus (commits and trees only) when it is not there yet. Returns what happened."""
        if self.available():
            return {"cloned": False, "path": str(self.repo)}
        if self.offline:
            raise LawError("offline", "Kafka is offline: the legislation corpus cannot be downloaded.", "")
        self.repo.parent.mkdir(parents=True, exist_ok=True)
        self.git("clone", "--filter=blob:none", "--no-checkout", self.url, str(self.repo), cwd=self.repo.parent, timeout=3600)
        return {"cloned": True, "path": str(self.repo)}

    def sync(self) -> dict[str, Any]:
        """Download the new reforms (metadata only), move the local branch to them and index what changed."""
        with self._sync_lock:
            setup = self.setup()
            before = self.head()
            fetched = False
            if not setup["cloned"] and not self.offline:
                self.git("fetch", "--filter=blob:none", "--quiet", "origin", timeout=1800)
                remote = self.git("symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", check=False, timeout=30).strip() or "refs/remotes/origin/main"
                self.git("update-ref", "HEAD", remote, timeout=30)
                fetched = True
            indexed = self.index()
            after = self.head()
            with self._cache_lock:
                self._versions.clear()
            return {"cloned": setup["cloned"], "fetched": fetched, "before": before[:12], "head": after[:12], "changed": before != after,
                    **indexed}

    # ------------------------------------------------------------ index (commit metadata only)
    def index(self, full: bool = False) -> dict[str, Any]:
        if not self.available():
            raise LawError("missing", "The legislation corpus is not on this computer yet.", "Run kafka_law_sync once (about 170 MB).")
        head = self.head()
        done = self.get("law.indexed_head", "") or ""
        if done == head and not full:
            return {"indexed_commits": 0, "norms": self.count()}
        rev = "HEAD"
        if done and not full and self._is_ancestor(done, head):
            rev = f"{done}..HEAD"
        else:
            full = True
        raw = self.git("log", "--format=%x1e%H%x1f%ad%x1f%s%x1f%b", "--date=short", rev, timeout=1800)
        norms: dict[str, dict[str, Any]] = {}
        commits = 0
        for rec in raw.split("\x1e"):
            if not rec.strip():
                continue
            parts = rec.split("\x1f")
            if len(parts) < 4:
                continue
            sha, day, subject, body = parts[0].strip(), parts[1].strip(), parts[2].strip(), parts[3]
            t = trailers(body)
            nid = t.get("Norm-Id") or t.get("Norm") or ""
            if not nid.startswith("BOE-"):
                continue
            commits += 1
            effective = _iso(t.get("Effective-Date")) or _iso(t.get("Source-Date")) or _iso(day)
            tag_m = re.match(r"^\[(\w+)\]\s*", subject)
            tag = tag_m.group(1) if tag_m else ""
            title = subject[tag_m.end():] if tag_m else subject
            title = re.sub(r"\s+—\s+(arts?\.|original version).*$", "", title).strip()
            n = norms.setdefault(nid, {"id": nid, "dir": "es", "eli": "", "eli_type": "", "year": None, "number": "", "title": "",
                                      "strong": False, "versions": 0, "first_date": effective, "last_date": effective, "last_commit": sha})
            n["versions"] += 1
            n["first_date"] = min(n["first_date"], effective)
            n["last_date"] = max(n["last_date"], effective)
            strong = tag in ("new", "bootstrap", "initial")
            if title and ((strong and not n["strong"]) or (strong == n["strong"] and len(title) > len(n["title"]))):
                n["title"], n["strong"] = title, strong
            m = ELI_RX.search(t.get("Source", ""))
            if m and not n["eli"]:
                n["eli"], n["dir"], n["eli_type"], n["year"], n["number"] = m.group(0), m.group(1), m.group(2), int(m.group(3)), m.group(4).lower()
        with self.db.transaction() as conn:
            for n in norms.values():
                old = conn.execute("SELECT * FROM law_norms WHERE id = ?", (n["id"],)).fetchone()
                if old is not None and not full:
                    title = n["title"] if n["strong"] or not old["title"] else old["title"]
                    conn.execute("UPDATE law_norms SET title = ?, title_fold = ?, versions = versions + ?, first_date = MIN(first_date, ?), "
                                 "last_date = MAX(last_date, ?), last_commit = ?, dir = CASE WHEN eli = '' THEN ? ELSE dir END, "
                                 "eli_type = CASE WHEN eli = '' THEN ? ELSE eli_type END, year = COALESCE(year, ?), "
                                 "number = CASE WHEN eli = '' THEN ? ELSE number END, eli = CASE WHEN eli = '' THEN ? ELSE eli END WHERE id = ?",
                                 (title, fold(title), n["versions"], n["first_date"], n["last_date"], n["last_commit"], n["dir"], n["eli_type"],
                                  n["year"], n["number"], n["eli"], n["id"]))
                else:
                    conn.execute("INSERT OR REPLACE INTO law_norms(id, dir, eli, eli_type, year, number, title, title_fold, versions, first_date, "
                                 "last_date, last_commit) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                 (n["id"], n["dir"], n["eli"], n["eli_type"], n["year"], n["number"], n["title"], fold(n["title"]), n["versions"],
                                  n["first_date"], n["last_date"], n["last_commit"]))
        self.set("law.indexed_head", head)
        return {"indexed_commits": commits, "norms": self.count(), "full": full}

    def _is_ancestor(self, a: str, b: str) -> bool:
        try:
            cmd = ["git", "-C", str(self.repo), "merge-base", "--is-ancestor", a, b]
            kw: dict[str, Any] = {"capture_output": True, "timeout": 60}
            if os.name == "nt":
                kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            return self._run(cmd, **kw).returncode == 0
        except Exception:  # noqa: BLE001
            return False

    def count(self) -> int:
        row = self.db.one("SELECT COUNT(*) AS n FROM law_norms")
        return int(row["n"] or 0) if row else 0

    def status(self) -> dict[str, Any]:
        ok = self.available()
        head_date = ""
        if ok:
            try:
                head_date = self.git("log", "-1", "--format=%ad", "--date=short", timeout=30).strip()
            except LawError:
                pass
        return {"available": ok, "path": str(self.repo), "norms": self.count() if ok else 0, "head": self.head()[:12],
                "newest_reform": head_date, "indexed_head": (self.get("law.indexed_head", "") or "")[:12],
                "last_sync": self.get("law.last_sync", "") or "", "auto_sync": (self.get("law.auto_sync", "1") or "1") == "1",
                "source": self.url, "attribution": ATTRIBUTION}

    # ------------------------------------------------------------ finding a norm
    def norm(self, norm_id: str) -> dict[str, Any]:
        row = self.db.one("SELECT * FROM law_norms WHERE id = ?", (norm_id.strip().upper(),))
        if row is None:
            raise LawError("not_found", f"No norm {norm_id} in the corpus.", "Search it with kafka_law_find (number, alias or words of the title).")
        return self._view(dict(row))

    @staticmethod
    def _view(r: dict[str, Any]) -> dict[str, Any]:
        return {"id": r["id"], "title": display_title(r), "scope": r["dir"], "type": r["eli_type"], "year": r["year"], "number": r["number"],
                "versions": r["versions"], "first_date": r["first_date"], "last_date": r["last_date"], "eli": r["eli"],
                "url": f"https://www.boe.es/buscar/act.php?id={r['id']}", "uri": f"hoard://kafka/law/{r['id']}"}

    def find(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        q = (query or "").strip()
        if not q:
            return []
        m = re.search(r"BOE-[A-Z]-\d{4}-\d+", q.upper())
        if m:
            row = self.db.one("SELECT * FROM law_norms WHERE id = ?", (m.group(0),))
            return [self._view(dict(row))] if row else []
        folded = fold(q)
        if folded in ALIASES:
            row = self.db.one("SELECT * FROM law_norms WHERE id = ?", (ALIASES[folded][0],))
            if row:
                return [self._view(dict(row))]
        ref = parse_reference(q)
        if ref:
            types, year, number = ref
            marks = ",".join("?" for _ in types)
            rows = self.db.query(f"SELECT * FROM law_norms WHERE eli_type IN ({marks}) AND year = ? AND number = ? "
                                 f"ORDER BY dir = 'es' DESC, versions DESC LIMIT ?", (*types, year, number, limit))
            if rows:
                return [self._view(dict(r)) for r in rows]
        words = [w for w in re.split(r"[^\w/]+", folded) if len(w) > 2 and w not in ("del", "las", "los", "por", "que", "para", "una")]
        if not words:
            return []
        alias_hits = [nid for name, (nid, _) in ALIASES.items() if all(w in name for w in words)]
        clauses = " AND ".join("title_fold LIKE ?" for _ in words)
        rows = self.db.query(f"SELECT * FROM law_norms WHERE {clauses} ORDER BY dir = 'es' DESC, versions DESC, last_date DESC LIMIT ?",
                             (*[f"%{w}%" for w in words], limit))
        out = [self._view(dict(r)) for r in rows]
        for nid in reversed(alias_hits):
            row = self.db.one("SELECT * FROM law_norms WHERE id = ?", (nid,))
            if row and all(o["id"] != nid for o in out):
                out.insert(0, self._view(dict(row)))
        return out[:limit]

    # ------------------------------------------------------------ versions and texts
    def path_of(self, norm_id: str) -> str:
        row = self.db.one("SELECT dir FROM law_norms WHERE id = ?", (norm_id,))
        return norm_path(norm_id, row["dir"] if row and row["dir"] else "es")

    def versions(self, norm_id: str) -> list[dict[str, Any]]:
        """Every version of a norm, newest first: commit, entry into force, publication, the reform and the articles it touched."""
        head = self.head()
        with self._cache_lock:
            hit = self._versions.get(norm_id)
            if hit and hit[0] == head:
                return hit[1]
        raw = self.git("log", "--format=%x1e%H%x1f%ad%x1f%s%x1f%b", "--date=short", "HEAD", "--", self.path_of(norm_id), timeout=300)
        out: list[dict[str, Any]] = []
        for rec in raw.split("\x1e"):
            parts = rec.split("\x1f")
            if len(parts) < 4:
                continue
            t = trailers(parts[3])
            affected = [a.strip() for a in (t.get("Affected articles") or "").split(",") if a.strip() and a.strip().upper() != "N/A"]
            out.append({"commit": parts[0].strip(), "effective": _iso(t.get("Effective-Date")) or _iso(t.get("Source-Date")) or _iso(parts[1]),
                        "published": _iso(t.get("Source-Date")) or _iso(parts[1]), "reform": t.get("Source-Id") or t.get("Disposition") or "",
                        "kind": (re.match(r"^\[(\w+)\]", parts[2].strip()) or [None, ""])[1],
                        "affected": affected, "affected_keys": [article_key(a) for a in affected]})
        if not out:
            raise LawError("not_found", f"No text for {norm_id} in the corpus.", "Run kafka_law_sync, or check the identifier.")
        # newest entry into force first; equal dates keep the history order
        out = sorted(enumerate(out), key=lambda p: (p[1]["effective"], -p[0]), reverse=True)
        out = [v for _, v in out]
        with self._cache_lock:
            self._versions[norm_id] = (head, out)
        return out

    def version_at(self, norm_id: str, on: str = "") -> tuple[dict[str, Any], bool]:
        """The version in force on ``on`` (today when empty) and whether ``on`` falls before the first version on record."""
        day = _iso(on) or date.today().isoformat()
        versions = self.versions(norm_id)
        for v in versions:
            if v["effective"] <= day:
                return v, False
        return versions[-1], True

    def text(self, norm_id: str, commit: str) -> str:
        key = (norm_id, commit)
        with self._cache_lock:
            if key in self._texts:
                self._texts.move_to_end(key)
                return self._texts[key]
        body = self.git("show", f"{commit}:{self.path_of(norm_id)}", timeout=300)
        with self._cache_lock:
            self._texts[key] = body
            while len(self._texts) > TEXT_CACHE:
                self._texts.popitem(last=False)
        return body

    # ------------------------------------------------------------ articles
    def articles(self, norm_id: str, on: str = "") -> dict[str, Any]:
        version, before = self.version_at(norm_id, on)
        arts = split_articles(self.text(norm_id, version["commit"]))
        return {"norm": self.norm(norm_id), "version": self._version_view(version), "before_first_version": before,
                "articles": [{"key": k, "label": article_label(k), "heading": a["heading"]} for k, a in arts.items()]}

    @staticmethod
    def _version_view(v: dict[str, Any]) -> dict[str, Any]:
        return {"commit": v["commit"][:12], "effective": v["effective"], "published": v["published"], "reform": v["reform"],
                "reform_url": f"https://www.boe.es/buscar/doc.php?id={v['reform']}" if v["reform"] else "", "affected": v["affected"][:20]}

    def article(self, norm_id: str, article: str, on: str = "") -> dict[str, Any]:
        key = article_key(article)
        if not key:
            raise LawError("invalid", "Say which article: «30», «22», «9 bis», «disposición adicional tercera».")
        version, before = self.version_at(norm_id, on)
        arts = split_articles(self.text(norm_id, version["commit"]))
        art = arts.get(key)
        if art is None:
            close = [k for k in arts if k.startswith(key.split(" ")[0])][:8]
            raise LawError("not_found", f"{article_label(key)} is not in {norm_id} as it read on {version['effective']}.",
                           f"Articles that look close: {', '.join(close) or 'none'}. List them with kafka_law_article and no article.")
        text = art["text"]
        current, _ = self.version_at(norm_id, "")
        later = None
        if current["commit"] != version["commit"]:
            now_text = split_articles(self.text(norm_id, current["commit"])).get(key, {}).get("text")
            if now_text != text:
                later = {"effective": current["effective"], "reform": current["reform"], "repealed": now_text is None}
        return {"norm": self.norm(norm_id), "article": key, "label": article_label(key), "heading": art["heading"], "text": text,
                "sha": hashlib.sha1(text.encode("utf-8")).hexdigest()[:16], "as_of": _iso(on) or date.today().isoformat(),
                "version": self._version_view(version), "before_first_version": before, "changed_since": later,
                "attribution": ATTRIBUTION}

    def article_history(self, norm_id: str, article: str, limit: int = 30) -> dict[str, Any]:
        """The versions in which the article's text changed, oldest first, each with its text."""
        key = article_key(article)
        versions = self.versions(norm_id)
        oldest_first = list(reversed(versions))
        touched = [v for v in oldest_first if key in v["affected_keys"]]
        if not any(v["affected_keys"] for v in versions):
            touched = oldest_first
        candidates = [oldest_first[0]] + [v for v in touched if v is not oldest_first[0]]
        out: list[dict[str, Any]] = []
        last_text: Optional[str] = None
        for v in candidates[: max(1, limit) * 2]:
            arts = split_articles(self.text(norm_id, v["commit"]))
            text = arts[key]["text"] if key in arts else None
            if text == last_text:
                continue
            out.append({**self._version_view(v), "present": text is not None, "text": text or "",
                        "heading": arts[key]["heading"] if key in arts else ""})
            last_text = text
            if len(out) >= limit:
                break
        if not any(o["present"] for o in out):
            raise LawError("not_found", f"{article_label(key)} never appears in {norm_id}.", "List the articles with kafka_law_article.")
        return {"norm": self.norm(norm_id), "article": key, "label": article_label(key), "versions": out, "attribution": ATTRIBUTION}

    def search(self, norm_id: str, words: str, on: str = "", limit: int = 10) -> list[dict[str, Any]]:
        version, _ = self.version_at(norm_id, on)
        needles = [w for w in fold(words).split(" ") if w]
        out = []
        for key, a in split_articles(self.text(norm_id, version["commit"])).items():
            hay = fold(a["heading"] + " " + a["text"])
            if all(n in hay for n in needles):
                i = hay.find(needles[0]) if needles else 0
                out.append({"article": key, "label": article_label(key), "heading": a["heading"],
                            "snippet": a["text"][max(0, i - 120): i + 240].replace("\n", " ")})
                if len(out) >= limit:
                    break
        return out

    # ------------------------------------------------------------ citations of filed papers
    def references_in(self, text: str) -> list[tuple[str, str, str]]:
        """``(norm id, article key or "", quote)`` for each norm a paper's text names, with the article written just before it."""
        text = str(text or "")
        folded = fold_same_length(text)
        found: list[tuple[str, str, str]] = []
        seen: set[tuple[str, str]] = set()
        for m in NUMBER_RX.finditer(folded):
            norms = self.find(m.group(0), limit=1)
            if not norms:
                continue
            window = folded[max(0, m.start() - 160): m.start()]
            window = re.split(r"[.;]\s|\n", window)[-1]
            arts = list(ARTICLE_RX.finditer(window))
            key = article_key(arts[-1].group(1)) if arts else ""
            pair = (norms[0]["id"], key)
            if pair not in seen:
                seen.add(pair)
                quote = re.sub(r"\s+", " ", text[max(0, m.start() - len(window)): m.end()]).strip()
                found.append((norms[0]["id"], key, quote[:200]))
        return found

    def rule_references(self, doc: dict[str, Any], deadlines: Iterable[dict[str, Any]], text: str) -> list[tuple[str, str, str]]:
        folded = fold(text)
        out: list[tuple[str, str, str]] = []
        for d in deadlines:
            for doc_kind, norm_id, art, why in RULE_CITES.get(d.get("kind") or "", []):
                if doc_kind not in ("*", doc.get("kind")):
                    continue
                if norm_id in RULE_NEEDS and not any(w in folded for w in RULE_NEEDS[norm_id]):
                    continue
                if all((n, a) != (norm_id, art) for n, a, _ in out):
                    out.append((norm_id, art, why))
        return out

    def cite_document(self, doc: dict[str, Any], deadlines: list[dict[str, Any]], text: str, *, on: str, clock: Callable[[], float],
                      refresh: bool = False) -> list[dict[str, Any]]:
        """Find and store the norms a paper rests on, each frozen as it read on ``on``; returns the stored citations."""
        if refresh or not self.db.one("SELECT 1 FROM law_citations WHERE doc_id = ? LIMIT 1", (doc["id"],)):
            wanted = [(n, a, why, "rule") for n, a, why in self.rule_references(doc, deadlines, text)]
            wanted += [(n, a, quote, "text") for n, a, quote in self.references_in(text)]
            for norm_id, art, note, origin in wanted:
                self.add_citation(doc["id"], norm_id, art, on=on, origin=origin, note=note, clock=clock, replace=refresh)
        return self.citations(doc["id"])

    def add_citation(self, doc_id: str, norm_id: str, article: str, *, on: str, origin: str, note: str, clock: Callable[[], float],
                     replace: bool = True) -> Optional[int]:
        key = article_key(article) if article else ""
        try:
            self.norm(norm_id)
            if key:
                a = self.article(norm_id, key, on)
                version, sha, heading = a["version"], a["sha"], a["heading"]
            else:
                v, _ = self.version_at(norm_id, on)
                version, sha, heading = self._version_view(v), "", ""
        except LawError as exc:
            log.info("citation %s %s skipped: %s", norm_id, key, exc)
            return None
        verb = "INSERT OR REPLACE" if replace else "INSERT OR IGNORE"
        cur = self.db.execute(f"{verb} INTO law_citations(doc_id, norm_id, article, origin, note, as_of, version_commit, version_date, "
                              "text_sha, heading, changed_commit, changed_date, created_ts) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', ?)",
                              (doc_id, norm_id, key, origin, note[:300], _iso(on), version["commit"], version["effective"], sha, heading, clock()))
        return int(cur.lastrowid or 0) or None

    def citations(self, doc_id: str) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT c.*, n.title, n.eli_type, n.number, n.year FROM law_citations c LEFT JOIN law_norms n ON n.id = c.norm_id WHERE c.doc_id = ? "
                             "ORDER BY c.origin = 'rule' DESC, c.id", (doc_id,))
        return [self._citation_view(dict(r)) for r in rows]

    @staticmethod
    def _citation_view(r: dict[str, Any]) -> dict[str, Any]:
        return {"id": r["id"], "doc_id": r["doc_id"], "norm": r["norm_id"], "title": display_title(r) if r.get("title") else "", "article": r["article"],
                "label": article_label(r["article"]) or "norma completa", "heading": r["heading"], "origin": r["origin"], "note": r["note"],
                "as_of": r["as_of"], "version_date": r["version_date"],
                "changed": {"effective": r["changed_date"], "commit": r["changed_commit"][:12]} if r["changed_commit"] else None,
                "url": f"https://www.boe.es/buscar/act.php?id={r['norm_id']}", "uri": f"hoard://kafka/law/{r['norm_id']}"}

    def remove_citation(self, cid: int) -> bool:
        return self.db.execute("DELETE FROM law_citations WHERE id = ?", (cid,)).rowcount > 0

    def changes(self, open_doc_ids: Optional[set[str]] = None) -> list[dict[str, Any]]:
        """Citations (of open papers when ``open_doc_ids`` is given) whose article reads differently in force today. Marks each one."""
        out = []
        for r in self.db.query("SELECT c.*, n.title, n.eli_type, n.number, n.year FROM law_citations c LEFT JOIN law_norms n ON n.id = c.norm_id WHERE c.article != ''"):
            r = dict(r)
            if open_doc_ids is not None and r["doc_id"] not in open_doc_ids:
                continue
            try:
                current, _ = self.version_at(r["norm_id"], "")
                if current["commit"].startswith(r["version_commit"]) or current["commit"][:12] == r["changed_commit"][:12]:
                    if r["changed_commit"]:
                        out.append(self._citation_view(r))
                    continue
                now = split_articles(self.text(r["norm_id"], current["commit"])).get(r["article"])
                sha = hashlib.sha1(now["text"].encode("utf-8")).hexdigest()[:16] if now else "repealed"
            except LawError:
                continue
            if sha == r["text_sha"]:
                continue
            self.db.execute("UPDATE law_citations SET changed_commit = ?, changed_date = ? WHERE id = ?",
                            (current["commit"], current["effective"], r["id"]))
            r["changed_commit"], r["changed_date"] = current["commit"], current["effective"]
            view = self._citation_view(r)
            view["new"] = True
            view["repealed"] = sha == "repealed"
            out.append(view)
        return out
