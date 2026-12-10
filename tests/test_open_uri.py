"""x-family.open: the Hub's own resolver turns each URI this app publishes to the central memory into a page it serves."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HUB = Path(os.environ.get("HOARD_HUB_DIR") or ROOT.parent / "Hoard Hub")

# (uri, locator, path expected under the app's address)
CASES = [
    ("hoard://kafka/document/d_7f3a", "page:3", "/#/documentos/d_7f3a?p=3&family=1"),
    ("hoard://kafka/document/d_7f3a", None, "/#/documentos/d_7f3a?family=1"),
    ("hoard://kafka/document/d_7f3a#page:2", None, "/#/documentos/d_7f3a?p=2&family=1"),
    ("hoard://kafka/document/d_7f3a", "chars:0-120", "/#/documentos/d_7f3a?family=1"),
    ("hoard://kafka/document/d%20x", "page:1", "/#/documentos/d%20x?p=1&family=1"),
    ("hoard://kafka/series/r_1", None, "/#/series/r_1?family=1"),
    ("hoard://kafka/deadline/t_1", None, "/#/plazos/t_1?family=1"),
    ("hoard://kafka/dossier/d_1", None, "/#/expedientes/d_1?family=1"),
]
NOT_LINKED = ["hoard://kafka/unknown/x", "hoard://kafka/document/..", "hoard://kafka/document/a%2Fb"]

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
    if not (HUB / "hoard_link" / "hub" / "open_uri.py").is_file():
        pytest.skip("set HOARD_HUB_DIR to the Hub repository to verify the shared resolver")
    script = tmp_path / "resolve_with_hub.py"
    script.write_text(RESOLVER, encoding="utf-8")
    out = subprocess.run([sys.executable, str(script), str(HUB)], input=json.dumps({"manifest": _manifest(), "cases": cases}),
                         capture_output=True, text=True, timeout=120, cwd=str(tmp_path))
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_open_patterns_are_valid_for_the_hub(tmp_path):
    declared = _manifest()["x-family"]["open"]
    answer = _hub_resolve(tmp_path, [])
    assert answer["errors"] == [] and answer["patterns"] == len(declared) == 5


def test_each_uri_opens_the_exact_page(tmp_path):
    answer = _hub_resolve(tmp_path, [[u, loc] for u, loc, _ in CASES] + [[u, None] for u in NOT_LINKED])
    results = answer["results"]
    for (uri, locator, path), res in zip(CASES, results):
        assert res["ok"] and res["exact"], (uri, res)
        assert res["url"] == "http://app.test" + path, (uri, locator, res["url"])
    for uri, res in zip(NOT_LINKED, results[len(CASES):]):
        assert not res.get("exact") and res.get("url") in (None, "http://app.test/"), (uri, res)


def test_the_manifest_routes_are_served_by_the_spa(client):
    for _, _, path in CASES:
        page = client.get(path.split("#", 1)[0])
        assert page.status_code == 200 and 'id="root"' in page.text
