"""Exercise the built app and its family scripts with invented data."""
import asyncio
import json
import os
import re
import socket
import sys
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import uvicorn

from conftest import build, make_config, tool
from kafka_hoard import main
from kafka_hoard.hoard_link import fam_open, fam_related


@pytest.fixture
def running_app(tmp_path, monkeypatch, clock, fake_mail):
    config = make_config(tmp_path, offline=True)
    svc = build(config, clock, fake_mail)
    store = svc.store
    series = store.create_series("invoice", "sample", "", "Inspection history")["id"]
    document = store.create_document(title="Workshop inspection sample", kind="invoice", state="ok",
                                     source="manual", series_id=series, notes="Read hoard://sample/note/demo")["id"]
    prior = store.create_document(title="Previous inspection sample", kind="invoice", source="manual",
                                  state="ok", series_id=series)["id"]
    private = store.create_document(title="Private sample inspection", kind="invoice", tags=["privado"], state="ok")["id"]
    store.set_pages(document, "Workshop inspection sample", "", ["Sample first page", "Second page only <b>literal</b>"])
    store.set_pages(prior, "Previous inspection sample", "", ["The inspection needs a written report."])
    deadline = store.create_deadline(title="Check sample report", date="2026-12-20", kind="custom", doc_id=document,
                                     source="sample", url="https://outbound.example.test/",
                                     notes="See hoard://sample/note/demo", basis="Example basis")["id"]
    dossier = tool(svc, "kafka_dossier", question="Check the inspection requirements", doc_ids=[document, prior])["id"]
    if os.environ.get("KAFKA_BROWSER_STATIC"):
        monkeypatch.setattr(main, "STATIC_DIR", Path(os.environ["KAFKA_BROWSER_STATIC"]))
    monkeypatch.setenv("HOARD_EVENTS", "0")

    hit = {"uri": "hoard://sample/note/demo", "title": "Sample family note", "by_app": "sample",
           "kind": "note", "locator": "page:2", "scope": {"sphere": "personal"}}
    state = {"mode": "slow", "requests": [], "opens": [], "action": "open"}

    def recall(query, **options):
        state["requests"].append(query)
        if state["mode"] == "slow":
            time.sleep(2.5)
            return {"ok": True, "result": {"hits": [hit]}}
        if state["mode"] == "empty":
            return {"ok": True, "result": {"hits": []}}
        return {"ok": False, "kind": "app_down" if state["mode"] == "off" else "tool_error"}

    with socket.socket() as sock:
        sock.bind(("localhost", 0))
        port = sock.getsockname()[1]
        base = f"http://localhost:{port}"

        def fake_hub(url, body=None, *, method="GET", **options):
            if method == "POST":
                state["opens"].append(body)
                return 200, {"ok": True, "opened": True}
            state["locator"] = parse_qs(urlsplit(url).query).get("locator")
            return 200, {"ok": True, "url": base, "exact": True, "action": state["action"],
                         "app": "sample", "app_name": "Sample"}

        monkeypatch.setattr(fam_related._know, "recall", recall)
        monkeypatch.setattr(fam_related, "_apps", lambda timeout: {"sample": {"name": "Sample", "url": base}})
        monkeypatch.setattr(fam_open, "_fetch", fake_hub)
        monkeypatch.setattr(fam_open, "_ask_memory", lambda *args: ("ok", "Sample family note"))
        fam_related.forget()
        server = uvicorn.Server(uvicorn.Config(main.create_app(config, services=svc), log_level="warning", ws="none"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            end = time.monotonic() + 30
            while not server.started and thread.is_alive() and time.monotonic() < end:
                threading.Event().wait(0.05)
            assert server.started
            yield base, state, document, series, deadline, dossier, private, config
        finally:
            server.should_exit = True
            thread.join(30)
            fam_related.forget()


@pytest.mark.parametrize(("width", "lang"), [(1440, "es"), (390, "en")])
def test_family_circuit_in_the_built_app(running_app, width, lang):
    browser_api = pytest.importorskip("playwright.sync_api")
    base, state, document, series, deadline, dossier, private, _ = running_app
    en = lang == "en"
    with browser_api.sync_playwright() as playwright:
        if not Path(playwright.chromium.executable_path).exists():
            pytest.skip("install the Playwright Chromium browser")
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce")
        page = context.new_page()
        page.add_init_script(f"localStorage.setItem('kafka-lang', '{lang}')")
        page.set_default_timeout(12000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda entry: errors.append((entry.text, entry.location.get("url"))) if entry.type == "error" else None)

        def visible():
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            assert page.locator("html").get_attribute("lang") == lang

        page.goto(f"{base}/#/documentos/{document}?p=2&family=1")
        target = page.locator("[data-hoard-arrived]")
        browser_api.expect(target).to_be_focused()
        browser_api.expect(target).to_contain_text("Second page only <b>literal</b>")
        assert target.locator("b").count() == 0
        related = page.locator("hoard-related")
        shortcut = page.get_by_role("button", name="Related" if en else "Relacionado", exact=True)
        shortcut.press("Enter")
        browser_api.expect(page.locator("#document-related")).to_be_focused()
        browser_api.expect(page.get_by_text("Still looking…" if en else "Sigue buscando…")).to_be_visible()
        browser_api.expect(related.get_by_text("Sample family note")).to_be_visible()
        browser_api.expect(page.get_by_role("status").filter(has_text="Opened from the family" if en else "Abierto desde la familia")).to_contain_text("2")
        visible()
        if os.environ.get("KAFKA_BROWSER_EVIDENCE"):
            page.screenshot(path=Path(os.environ["KAFKA_BROWSER_EVIDENCE"]) / f"related-{width}-{lang}.png")

        indicator = page.get_by_role("button", name="Related (1)" if en else "Relacionado (1)")
        indicator.focus()
        page.keyboard.press("Enter")
        browser_api.expect(page.locator("#document-related")).to_be_focused()
        link = related.get_by_role("link", name=re.compile("Sample family note"))
        with page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/api/family/open")):
            link.press("Enter")
        assert state["opens"] and state["opens"][-1]["locator"] == "page:2"

        state["action"] = "start"
        link.press("Enter")
        prompt = page.get_by_role("alertdialog")
        browser_api.expect(prompt).to_be_visible()
        page.keyboard.press("Escape")
        browser_api.expect(prompt).to_have_count(0)
        assert len(state["opens"]) == 1
        state["action"] = "open"

        notes = page.locator("[data-testid=doc-notes-links]")
        browser_api.expect(notes.locator("a[data-hoard-uri]")).to_contain_text("Sample family note")
        target_paths = [
            (f"series/{series}", "Inspection history"),
            (f"plazos/{deadline}", "Check sample report"),
            (f"expedientes/{dossier}", "Check the inspection requirements"),
        ]
        for path, title in target_paths:
            page.goto(f"{base}/#/{path}?family=1")
            browser_api.expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
            browser_api.expect(page.locator("[data-hoard-arrived]")).to_be_focused()
            visible()
        page.goto(f"{base}/#/plazos/{deadline}?family=1")
        assert page.locator("a[href*='outbound.example.test']").count() == 0
        page.get_by_role("button", name="Why this date?" if en else "¿Por qué esta fecha?").click()
        browser_api.expect(page.locator("a[data-hoard-uri]")).to_contain_text("Sample family note")

        page.goto(f"{base}/#/documentos/{private}?family=1")
        browser_api.expect(page.locator("hoard-related").get_by_text(
            "Private item: the memory is not asked." if en else "Elemento privado: no se consulta la memoria."
        )).to_be_visible()
        assert len(state["requests"]) == 1
        with page.expect_response(lambda response: (
            response.status == 404 and response.url == f"{base}/api/ui/call"
            and response.request.post_data_json.get("arguments") == {"series": "missing"}
        )) as missing:
            page.goto(f"{base}/#/series/missing?family=1")
        browser_api.expect(page.get_by_role("heading", name="This item is no longer available" if en else "Este elemento ya no está")).to_be_focused()

        for mode, es, english in [
            ("empty", "Nada relacionado en otras aplicaciones", "Nothing related in other apps"),
            ("off", "La memoria central no está en marcha.", "The central memory is not running."),
            ("error", "La memoria central no ha podido contestar.", "The central memory could not answer."),
        ]:
            fam_related.forget()
            state["mode"] = mode
            page.goto(f"{base}/#/documentos/{document}?family=1&mode={mode}")
            page.locator("#document-related").scroll_into_view_if_needed()
            browser_api.expect(page.locator("hoard-related").get_by_text(english if en else es)).to_be_visible()
            page.goto(f"{base}/#/documentos")
        for path, es, english in [
            ("", "Plazos", "Deadlines"), ("documentos", "Documentos", "Documents"),
            ("revision", "Revisión", "Review"), ("taller", "Taller", "Workshop"),
            ("ajustes", "Ajustes", "Settings"), ("expedientes", "Expedientes", "Dossiers"),
        ]:
            page.goto(f"{base}/#/{path}")
            browser_api.expect(page.get_by_role("heading", name=english if en else es, exact=True).first).to_be_visible()
            visible()
        page.get_by_role("link", name=re.compile("contenido|content", re.I)).focus()
        page.keyboard.press("Enter")
        browser_api.expect(page.locator("main")).to_be_focused()
        assert page.url.endswith("#/expedientes")
        expected_error = (
            "Failed to load resource: the server responded with a status of 404 (Not Found)",
            missing.value.url,
        )
        if expected_error in errors:
            errors.remove(expected_error)
        assert not errors, errors
        browser.close()


def test_family_reads_over_stdio_mcp(running_app):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    base, _, document, series, deadline, dossier, _, config = running_app

    async def verify():
        options = StdioServerParameters(command=sys.executable, args=["mcp_server.py"], env={
            **os.environ, "KAFKA_URL": base, "KAFKA_TOKEN_FILE": str(config.token_path),
            "KAFKA_BRIDGE_AUTOSTART": "0",
        })
        async with stdio_client(options) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                for name, args, expected in [
                    ("doc_get", {"doc": document}, document),
                    ("deadline_get", {"deadline": deadline}, deadline),
                    ("price_history", {"series": series}, series),
                    ("kafka_dossier_status", {"dossier": dossier}, dossier),
                ]:
                    result = await session.call_tool(name, args)
                    assert not result.isError and expected in json.dumps(result.model_dump())

    asyncio.run(asyncio.wait_for(verify(), timeout=45))
