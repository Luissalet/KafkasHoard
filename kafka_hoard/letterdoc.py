"""A letter as a printable PDF and as a Word file: sender, place and date, addressee, subject, text, signature and what goes with it.

Both are written here, without a print engine: A4, the PDF's own serif (so nothing is embedded) and Word's plainest document."""

from __future__ import annotations

import io
import unicodedata
import zipfile
import zlib
from typing import Any
from xml.sax.saxutils import escape

A4 = (595.28, 841.89)
MARGIN = 72.0
SIZE = 11.5
LEAD = 16.5
_WIDTHS = {
    "R": "250 333 408 500 500 833 778 180 333 333 500 564 250 333 250 278 500 500 500 500 500 500 500 500 500 500 278 278 564 564 564 444 921 722 667 667 722 "
         "611 556 722 722 333 389 722 611 889 722 722 556 722 667 556 611 722 722 944 722 722 611 333 278 333 469 500 333 444 500 444 500 444 333 500 500 278 "
         "278 500 278 778 500 500 500 500 333 389 278 500 500 722 500 500 444 480 200 480 541",
    "B": "250 333 555 500 500 1000 833 278 333 333 500 570 250 333 250 278 500 500 500 500 500 500 500 500 500 500 333 333 570 570 570 500 930 722 667 722 722 "
         "667 611 778 778 389 500 778 667 944 722 778 611 778 722 556 667 722 722 1000 722 722 667 333 278 333 581 500 333 500 556 444 556 444 333 500 556 278 "
         "333 556 278 833 556 500 556 556 444 389 333 556 500 722 500 500 444 394 220 394 520",
}
_TABLE = {face: [int(x) for x in row.split()] for face, row in _WIDTHS.items()}
_EXTRA = {"€": 500, "«": 500, "»": 500, "º": 310, "ª": 276, "·": 250, "–": 500, "—": 1000, "…": 1000, "“": 444, "”": 444, "‘": 333, "’": 333, "¿": 444, "¡": 333, "°": 400}


def _width(text: str, face: str = "R", size: float = SIZE) -> float:
    total = 0
    for ch in text:
        if ch in _EXTRA:
            total += _EXTRA[ch]
            continue
        base = unicodedata.normalize("NFD", ch)[0]
        total += _TABLE[face][ord(base) - 32] if 32 <= ord(base) <= 126 else 500
    return total * size / 1000


def _wrap(text: str, width: float, face: str = "R") -> list[str]:
    lines: list[str] = []
    for raw in text.split("\n"):
        line = ""
        for word in raw.split():
            trial = f"{line} {word}".strip()
            if line and _width(trial, face) > width:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
    return lines


def layout(letter: dict[str, Any]) -> list[tuple[str, str, float]]:
    """The lines from top to bottom: (text, face, space before)."""
    out: list[tuple[str, str, float]] = []
    width = A4[0] - 2 * MARGIN

    def block(text: str, face: str = "R", before: float = 0.0) -> None:
        for n, line in enumerate(_wrap(text, width, face)):
            out.append((line, face, before if n == 0 else 0.0))

    me = letter["sender"]
    contact = ", ".join(x for x in (me.get("email"), me.get("phone")) if x)
    for n, line in enumerate(x for x in (me.get("name"), me.get("id") and f"DNI/NIE {me['id']}", *str(me.get("address") or "").split("\n"), contact) if x):
        block(line, "B" if n == 0 else "R")
    to = [x for x in (letter["to_name"], *str(letter["to_address"] or "").split("\n")) if x]
    for n, line in enumerate(to):
        block(line, "B" if n == 0 else "R", LEAD * 1.4 if n == 0 else 0)
    block(letter["place_date"], "R", LEAD * 1.4)
    block(f"Asunto: {letter['subject']}", "B", LEAD * 1.1)
    for paragraph in [p.strip() for p in letter["body"].split("\n\n") if p.strip()]:
        block(paragraph, "R", LEAD * .75)
    block(me.get("name") or "", "R", LEAD * 4.2)
    if me.get("id"):
        block(f"DNI/NIE {me['id']}")
    if letter["attachments"]:
        block("Se adjunta:", "R", LEAD * 1.4)
        for n, item in enumerate(letter["attachments"], start=1):
            block(f"{n}. {item['title']}")
    return out


def _text(value: str) -> bytes:
    raw = value.encode("cp1252", "replace")
    return raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def pdf(letter: dict[str, Any]) -> bytes:
    pages: list[list[bytes]] = [[]]
    y = A4[1] - MARGIN
    for text, face, before in layout(letter):
        y -= before + LEAD
        if y < MARGIN:
            pages.append([])
            y = A4[1] - MARGIN - LEAD
        if text:
            pages[-1].append(b"/F%s %.1f Tf 1 0 0 1 %.2f %.2f Tm (%s) Tj" % (b"2" if face == "B" else b"1", SIZE, MARGIN, y, _text(text)))
    objects: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R /Lang (es-ES) >>", b""]
    objects += [b"<< /Type /Font /Subtype /Type1 /BaseFont /%s /Encoding /WinAnsiEncoding >>" % name for name in (b"Times-Roman", b"Times-Bold")]
    objects.append(b"<< /Title (%s) /Producer (Kafka's Hoard) >>" % _text(letter["subject"]))
    kids = []
    for lines in pages:
        stream = zlib.compress(b"BT\n" + b"\n".join(lines) + b"\nET")
        objects.append(b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(stream) + stream + b"\nendstream")
        objects.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents %d 0 R >>" % (*A4, len(objects)))
        kids.append(b"%d 0 R" % len(objects))
    objects[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(kids), len(kids))
    out, offsets = io.BytesIO(), []
    out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    for number, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n" % number + body + b"\nendobj\n")
    start = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offsets))
    out.write(b"trailer\n<< /Size %d /Root 1 0 R /Info 5 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, start))
    return out.getvalue()


def markdown(letter: dict[str, Any]) -> str:
    me = letter["sender"]
    head = "  \n".join(x for x in (f"**{me['name']}**" if me.get("name") else "", *str(me.get("address") or "").split("\n")) if x)
    to = "  \n".join(x for x in (f"**{letter['to_name']}**", *str(letter["to_address"] or "").split("\n")) if x)
    tail = "\n".join(f"{n}. {item['title']}" for n, item in enumerate(letter["attachments"], start=1))
    return "\n\n".join(x for x in (f"# {letter['subject']}", head, to, letter["place_date"], letter["body"], me.get("name") or "", f"Se adjunta:\n\n{tail}" if tail else "") if x) + "\n"


_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG = "http://schemas.openxmlformats.org/package/2006"
_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def docx(letter: dict[str, Any]) -> bytes:
    def par(text: str, bold: bool = False, before: int = 0) -> str:
        runs = '<w:br/>'.join(f'<w:t xml:space="preserve">{escape(line)}</w:t>' for line in text.split("\n"))
        return f'<w:p><w:pPr><w:spacing w:before="{before}" w:after="0" w:line="320" w:lineRule="auto"/></w:pPr><w:r><w:rPr>{"<w:b/>" if bold else ""}</w:rPr>{runs}</w:r></w:p>'

    me, body = letter["sender"], []
    contact = ", ".join(x for x in (me.get("email"), me.get("phone")) if x)
    for n, line in enumerate(x for x in (me.get("name"), me.get("id") and f"DNI/NIE {me['id']}", *str(me.get("address") or "").split("\n"), contact) if x):
        body.append(par(line, n == 0))
    for n, line in enumerate(x for x in (letter["to_name"], *str(letter["to_address"] or "").split("\n")) if x):
        body.append(par(line, n == 0, 440 if n == 0 else 0))
    body += [par(letter["place_date"], before=440), par(f"Asunto: {letter['subject']}", True, 320)]
    body += [par(p.strip(), before=220) for p in letter["body"].split("\n\n") if p.strip()]
    body.append(par("\n".join(x for x in (me.get("name"), me.get("id") and f"DNI/NIE {me['id']}") if x), before=1300))
    if letter["attachments"]:
        body.append(par("Se adjunta:", before=440))
        body += [par(f"{n}. {item['title']}") for n, item in enumerate(letter["attachments"], start=1)]
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    files = {
        "[Content_Types].xml": f'{head}<Types xmlns="{_PKG}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                               '<Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" '
                               'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" '
                               'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>',
        "_rels/.rels": f'{head}<Relationships xmlns="{_PKG}/relationships"><Relationship Id="r1" Type="{_REL}/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/_rels/document.xml.rels": f'{head}<Relationships xmlns="{_PKG}/relationships"><Relationship Id="r1" Type="{_REL}/styles" Target="styles.xml"/></Relationships>',
        "word/styles.xml": f'{head}<w:styles xmlns:w="{_W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
                           '<w:sz w:val="23"/><w:lang w:val="es-ES"/></w:rPr></w:rPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>',
        "word/document.xml": f'{head}<w:document xmlns:w="{_W}"><w:body>{"".join(body)}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                             '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>',
    }
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), text)
    return out.getvalue()
