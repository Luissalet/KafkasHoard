"""Locate archived text in a PDF without exposing the original page to agents.

The text index is authoritative. PDFium runs out of process (it is not thread
safe with the page renderer) and can only add verified normalized rectangles.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import threading
from contextlib import closing

_WORKERS = threading.BoundedSemaphore(2)


def _clean(text: str) -> str:
    return " ".join(text.split())


def _fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _inside_number(text: str, i: int, j: int) -> bool:
    # Do not quote part of a larger amount (87,00 inside 187,00).
    return ((text[i].isdigit() and i > 0 and text[i-1].isdigit())
            or (text[j-1].isdigit() and j < len(text) and text[j].isdigit()))


def locate(pages: list[dict], query: str, path: Path | None, offset: int, limit: int, *, local: bool) -> dict:
    from .errors import KafkaError
    from .hoard_link._process import run_hidden
    from .privacy import mask_text

    query = _clean(query)
    if not query or "\0" in query:
        raise KafkaError("invalid", "Enter a non-empty phrase.")
    pattern = re.compile(re.escape(query), re.I)
    rows, selected, total = [], {}, 0
    for page in pages:
        original = _clean(page["text"])
        if not pattern.search(original):
            continue
        text = original if local else mask_text(" " + original)[1:]
        page_no = page["page"]
        # Match only after masking the whole page, before cutting an excerpt.
        # If masking changes the number of matches the offsets are unreliable.
        raw_count = sum(1 for _ in pattern.finditer(original))
        if text != original and raw_count != sum(1 for _ in pattern.finditer(text)):
            continue
        occurrence = 0
        for index, match in enumerate(pattern.finditer(text)):
            i, j = match.span()
            if _inside_number(text, i, j):
                continue
            occurrence += 1
            total += 1
            if total <= offset or len(rows) >= limit:
                continue
            rows.append({"page": page_no, "occurrence": occurrence, "locator": f"page:{page_no}",
                         "context": text[max(0, i-64):j+64], "start": min(64, i),
                         "end": min(64, i) + j - i, "boxes": []})
            if page_no not in selected:
                selected[page_no] = {"count": raw_count, "indexes": {}, "fingerprint": _fingerprint(original)}
            selected[page_no]["indexes"][index] = len(rows)-1
    if path and path.is_file() and selected:
        # Keep document paths and search strings out of process arguments.
        payload = json.dumps({"file": str(path), "query": query, "selected": selected}).encode()
        with _WORKERS:
            try:
                work = run_hidden([sys.executable, "-I", str(Path(__file__).resolve())], input=payload,
                                  capture_output=True, timeout=10, check=True)
                for key, area in json.loads(work.stdout).items():
                    rows[int(key)].update(area)
            except (OSError, ValueError, subprocess.SubprocessError):
                pass  # Text and page references remain usable when the PDF cannot be read.
    return {"matches": rows, "total": total, "offset": offset,
            "next_offset": offset + len(rows) if offset + len(rows) < total else None}


def _boxes(page, text, start, length):
    """Use the same page-to-device transform as render(), including intrinsic rotation and crop."""
    import pypdfium2.raw as raw

    def point(x, y):
        dx, dy = ctypes.c_int(), ctypes.c_int()
        if not raw.FPDF_PageToDevice(page, 0, 0, 100000, 100000, 0, x, y, ctypes.byref(dx), ctypes.byref(dy)):
            raise ValueError("unmappable point")
        return dx.value / 100000, dy.value / 100000

    count = text.count_rects(start, length)
    if not 0 < count <= 12:
        return []
    boxes = []
    for index in range(count):
        left, bottom, right, top = text.get_rect(index)
        (x1, y1), (x2, y2) = point(left, top), point(right, bottom)
        x1, x2 = sorted((x1, x2))
        y1, y2 = sorted((y1, y2))
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            return []
        boxes.append([x1, y1, x2, y2])
    return boxes


def _direction(page, text, start, length):
    """Clockwise direction of a single line, in rendered page coordinates."""
    if length <= 1:
        return 0
    import pypdfium2.raw as raw
    import math

    radians = raw.FPDFText_GetCharAngle(text, start)
    if radians < 0:
        return 0
    return (page.get_rotation() - round(math.degrees(radians) / 90) * 90) % 360


def _resolve(pdf, number, query, selected):
    if selected["count"] > 10000:
        return {}
    with closing(pdf[number-1]) as page, closing(page.get_textpage()) as text:
        # OCR, an older extraction or a missing text layer can disagree even
        # when both have the same number of occurrences. Never guess a box.
        if _fingerprint(_clean(text.get_text_bounded())) != selected["fingerprint"]:
            return {}
        text.count_rects()
        result = {}
        with closing(text.search(query)) as search:
            for index in range(selected["count"]):
                found = search.get_next()
                if not found or _clean(text.get_text_range(*found)).casefold() != query.casefold():
                    return {}
                key = selected["indexes"].get(str(index))
                if key is not None:
                    boxes = _boxes(page, text, *found)
                    if boxes:
                        result[key] = {"boxes": boxes, "rotation": _direction(page, text, *found)}
            return {} if search.get_next() else result


if __name__ == "__main__":
    import pypdfium2 as pdfium

    request = json.load(sys.stdin.buffer)
    result = {}
    with closing(pdfium.PdfDocument(request["file"])) as pdf:
        for number, selected in request["selected"].items():
            try:
                result.update(_resolve(pdf, int(number), request["query"], selected))
            except (ValueError, IndexError, pdfium.PdfiumError):
                continue
    print(json.dumps(result))
