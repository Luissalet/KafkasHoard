"""Original-page citations over synthetic PDFs, including a rotated page."""
import io
import json

import pypdfium2 as pdfium
import pytest
from PIL import Image

from conftest import tool
from kafka_hoard.hoard_link.agentkit import AppError
from kafka_hoard.readers import render_pdf_page
from pdfmaker import make_pdf


def invoice():
    pages = [
        "FACTURA DE PRUEBA\nBase imponible: 187,00 EUR\nAnticipo: 87,00 EUR\nCuota: 87,00 EUR",
        "FACTURA DE PRUEBA\nImporte anterior: 87,00 EUR\nTOTAL A PAGAR: 283,25 EUR",
        "ANEXO DE PRUEBA\nImporte de referencia: 87,00 EUR",
    ]
    doc = pdfium.PdfDocument(make_pdf(pages))
    try:
        page = doc[2]
        page.set_rotation(90)
        page.close()
        buffer = io.BytesIO()
        doc.save(buffer)
        return buffer.getvalue()
    finally:
        doc.close()


def test_from_field_to_original_after_correction(svc, tmp_path):
    path = tmp_path / "invoice.pdf"
    content = invoice()
    path.write_bytes(content)
    did = tool(svc, "doc_add_file", path=str(path))["documents"][0]["id"]
    path.unlink()  # All further lookups must read the archived original.
    key = dict(doc=did, query="87,00")
    first = tool(svc, "doc_locate", **key, limit=2)
    assert first["total"] == 4 and first["next_offset"] == 2
    tail = tool(svc, "doc_locate", **key, offset=first["next_offset"])
    assert tail["next_offset"] is None
    hits = first["matches"] + tail["matches"]
    assert [(h["page"], h["occurrence"]) for h in hits] == [(1, 1), (1, 2), (2, 1), (3, 1)]
    assert hits[0]["boxes"][0][1] < hits[1]["boxes"][0][1]
    for h in hits:
        assert h["context"][h["start"]:h["end"]] == "87,00"
        image = Image.open(io.BytesIO(render_pdf_page(content, h["page"]))).convert("L")
        l, t, r, b = h["boxes"][0]
        assert 0 <= l < r <= 1 and 0 <= t < b <= 1
        assert (r-l < b-t) == (h["page"] == 3)
        assert h["rotation"] == (90 if h["page"] == 3 else 0)
        crop = image.crop((l*image.width, t*image.height, r*image.width, b*image.height))
        assert crop.getextrema()[0] < 80
    assert tool(svc, "doc_locate", **key, page=2)["total"] == 1
    assert not tool(svc, "doc_locate", doc=did, query="87,0")["matches"]
    before = tool(svc, "doc_get", doc=did)
    amount = next(f for f in before["facts"] if f["field"] == "amount")
    assert amount["page"] == 2 and amount["value"] == 283.25
    tool(svc, "doc_update", doc=did, amount=281.75)
    tool(svc, "doc_reprocess", doc=did)
    after = tool(svc, "doc_get", doc=did)
    assert after["document"]["amount"] == 281.75
    assert amount in after["facts"]
    original = tool(svc, "doc_locate", doc=did, query=amount["evidence"].lower(), page=2)
    assert original["total"] == 1 and original["matches"][0]["boxes"]
    assert not tool(svc, "doc_locate", doc=did, query="281,75")["matches"]
    for args in ({"query": "   "}, {"query": "x", "page": 4}):
        with pytest.raises(AppError):
            tool(svc, "doc_locate", doc=did, **args)


def test_mask_before_crop_and_return_no_image_in_agent_api(client):
    identifier = "12345678Z"
    text = "Factura de prueba DNI " + identifier + " " + "x" * 58 + " saldo final"
    did = tool(client.svc, "doc_add_text", text=text)["documents"][0]["id"]
    args = {"name": "doc_locate", "arguments": {"doc": did, "query": "saldo"}}
    agent = client.post("/api/agent/call", headers=client.bearer, json=args).json()
    assert agent["total"] == 1 and identifier[-4:] not in json.dumps(agent)
    assert "image" not in agent["matches"][0]
    args["arguments"]["query"] = identifier
    assert client.post("/api/agent/call", headers=client.bearer, json=args).json()["total"] == 0
    assert client.post("/api/ui/call", json=args).json()["total"] == 1


def test_unverifiable_layer_does_not_guess_a_box(tmp_path):
    from kafka_hoard.locator import locate
    path = tmp_path / "original.pdf"
    path.write_bytes(invoice())
    result = locate([{"page": 2, "text": "Anticipo: 87,00 EUR"}], "87,00", path, 0, 4, local=False)
    assert result["total"] == 1 and result["matches"][0]["boxes"] == []


def test_pdf_masks_nearby_identifiers_without_removing_a_safe_citation(client, tmp_path):
    identifier = "12345678Z"
    path = tmp_path / "receipt.pdf"
    path.write_bytes(make_pdf("Factura de prueba con un DNI " + identifier + " y un importe de 87,00 EUR."))
    did = tool(client.svc, "doc_add_file", path=str(path))["documents"][0]["id"]
    body = {"name": "doc_locate", "arguments": {"doc": did, "query": "87,00"}}
    masked = client.post("/api/agent/call", headers=client.bearer, json=body).json()
    assert masked["total"] == 1 and masked["matches"][0]["boxes"]
    assert identifier not in json.dumps(masked) and "[oculto: DNI]" in masked["matches"][0]["context"]
    assert "image" not in masked["matches"][0]
    body["arguments"]["query"] = identifier
    assert client.post("/api/agent/call", headers=client.bearer, json=body).json()["matches"] == []
