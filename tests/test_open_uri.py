"""x-family.open: the Hub's own resolver turns each URI this app publishes to the central memory into a page it serves."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HUB = Path(os.environ.get("HOARD_HUB_DIR") or ROOT.parent / "Hoard Hub")

# (uri, locator, path expected under the app's address)
CASES = [
    ("hoard://kafka/document/d_7f3a", "page:3", "/#/documentos/d_7f3a?p=3"),
    ("hoard://kafka/document/d_7f3a", None, "/#/documentos/d_7f3a"),
    ("hoard://kafka/document/d_7f3a#page:2", None, "/#/documentos/d_7f3a?p=2"),
    ("hoard://kafka/document/d_7f3a", "chars:0-120", "/#/documentos/d_7f3a"),
    ("hoard://kafka/document/d%20x", "page:1", "/#/documentos/d%20x?p=1"),
]
NOT_LINKED = ["hoard://kafka/series/r_1"]

RESOLVER = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from hoard_link.hub.open_uri import declared_patterns, resolve
data = json.loads(sys.stdin.read())
family = data["manifest"].get("x-family") or {}
patterns, errors = declared_patterns(family)
apps = [{"id": data["manifest"]["id"], "name": data["manifest"]["name"], "url": "http://app.test", "state": "running",
         "launchable": True, "family": family}]
print(json.dumps({"patterns": len(patterns), "errors": errors,
                  "results": [resolve(c[0], c[1], apps) for c in data["cases"]]}))
'''


def _manifest() -> dict:
    return json.loads((ROOT / "faustus-plugin.json").read_text(encoding="utf-8"))


def _hub_resolve(tmp_path: Path, cases: list) -> dict:
    python = next((HUB / rel for rel in (".venv/Scripts/python.exe", ".venv/bin/python", "venv/Scripts/python.exe",
                                         "venv/bin/python") if (HUB / rel).is_file()), None)
    if python is None or not (HUB / "hoard_link" / "hub" / "open_uri.py").is_file():
        pytest.skip("the Hub repository (with its venv) is not next to this one; set HOARD_HUB_DIR")
    script = tmp_path / "resolve_with_hub.py"
    script.write_text(RESOLVER, encoding="utf-8")
    out = subprocess.run([str(python), str(script), str(HUB)], input=json.dumps({"manifest": _manifest(), "cases": cases}),
                         capture_output=True, text=True, timeout=120, cwd=str(tmp_path))
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_open_patterns_are_valid_for_the_hub(tmp_path):
    declared = _manifest()["x-family"]["open"]
    answer = _hub_resolve(tmp_path, [])
    assert answer["errors"] == [] and answer["patterns"] == len(declared) == 2


def test_each_uri_opens_the_exact_page(tmp_path):
    answer = _hub_resolve(tmp_path, [[u, loc] for u, loc, _ in CASES] + [[u, None] for u in NOT_LINKED])
    results = answer["results"]
    for (uri, locator, path), res in zip(CASES, results):
        assert res["ok"] and res["exact"], (uri, res)
        assert res["url"] == "http://app.test" + path, (uri, locator, res["url"])
    for uri, res in zip(NOT_LINKED, results[len(CASES):]):
        assert res["exact"] is False and res["url"] == "http://app.test/", uri


def test_the_routes_exist_in_the_interface(client):
    app = (ROOT / "client" / "src" / "App.jsx").read_text(encoding="utf-8")
    assert re.search(r'path: "documentos"', app)
    docs = (ROOT / "client" / "src" / "pages" / "Documentos.jsx").read_text(encoding="utf-8")
    assert "if (param) return <Detalle id={param} query={query} />" in docs
    detail = (ROOT / "client" / "src" / "pages" / "Detalle.jsx").read_text(encoding="utf-8")
    assert 'query?.get("p")' in detail and "initialPage={initialPage}" in detail
    page = client.get("/")
    assert page.status_code == 200 and "<div id=\"root\">" in page.text.replace("'", '"')