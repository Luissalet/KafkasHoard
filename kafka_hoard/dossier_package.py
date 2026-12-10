"""Write a portable dossier package using the filed originals and saved citations."""

import json
import shutil
from html import escape
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .files import FileStore
from .workshop.names import safe_filename


def _entry(name: str) -> ZipInfo:
    entry = ZipInfo(name)
    entry.compress_type = ZIP_DEFLATED
    return entry


def _index(row: dict, sources: list[dict], deliveries: list[dict], calendar: str) -> str:
    es = row["lang"] == "es"
    lines = [f"# {escape(row['question'])}", "", "## Fuentes" if es else "## Sources", ""]
    for item in sources:
        original = item["original"]
        label = f"[Original](<{original}>)" if original else ("Original no disponible" if es else "Original unavailable")
        text = f" · [{'Texto' if es else 'Text'}](<{item['text']}>)" if item["text"] else ""
        lines.append(f"- {escape(item['title'])} · {label}{text} · {item['uri']}")
    quoted = [section for section in row["sections"].values() if section.get("passages")]
    if quoted:
        lines.extend(["", "## Pasajes del expediente" if es else "## Dossier passages", ""])
        for section in quoted:
            lines.extend([f"### {escape(section['title'])}", ""])
            for passage in section["passages"]:
                lines.append(f"- {escape(passage['cite'])} · {escape(passage['text'])}")
            lines.append("")
    if deliveries:
        lines.extend(["", "## Citas y entregas" if es else "## Citations and deliveries", ""])
        for item in deliveries:
            request = item["request"]
            origin, payload = request["origin"], request["payload"]
            if item["operation"] in {"dossier_add_citation", "dossier_add_deadline"}:
                label = escape(payload["title"]) or ("Cita" if es else "Citation")
            elif item["operation"] == "deadline_from_citation":
                label = "Plazo desde una cita" if es else "Deadline from a citation"
            else:
                label = "Revisión" if es else "Revision"
            version = f" · {escape(origin['revision'])}" if origin["revision"] else ""
            lines.append(f"- {label}{version} · {origin['uri']}")
            if due := payload.get("due"):
                lines.append(f"  - {'Vencimiento' if es else 'Due date'} · {due}")
            for quote in [payload["agreement"]] if "agreement" in payload else payload.get("citations", []):
                source = quote["source"]
                place = f" · {source['locator']}" if source.get("locator") else ""
                excerpt = escape(" ".join(quote["excerpt"].split()))
                text = f"{excerpt} · " if excerpt else ""
                lines.append(f"  - {text}{source['uri']}{place}")
    if calendar:
        lines.extend(["", f"[{'Calendario de plazos' if es else 'Deadline calendar'}]({calendar})"])
    lines.extend(["", "[Datos de citas y entregas](manifest.json)" if es else "[Citation and delivery data](manifest.json)"])
    return "\n".join(lines) + "\n"


def write(path: Path, row: dict, source_records: list[tuple[dict, dict | None, list[dict]]],
          deliveries: list[dict], files: FileStore, *, calendar: str = "") -> dict:
    dossier_id = row["id"]
    sources = []
    with ZipFile(path, "w") as archive:
        for number, (source, doc, pages) in enumerate(source_records, start=1):
            doc_id = source["doc_id"]
            title = (doc or {}).get("title") or source["title"]
            uri = f"hoard://kafka/document/{doc_id}"
            item = {"title": title, "uri": uri, "original": None, "text": None, "pages": []}
            sources.append(item)
            if not doc:
                continue
            sha, ext = doc["file_sha"], doc["file_ext"]
            if files.exists(sha, ext):
                name = safe_filename(doc["file_name"] or title, doc_id)
                try:
                    source_file = files.path_of(sha, ext).open("rb")
                except FileNotFoundError:
                    pass
                else:
                    item["original"] = f"originals/{number:03d}-{name}"
                    with source_file, archive.open(_entry(item["original"]), "w") as entry:
                        shutil.copyfileobj(source_file, entry)
                    item["sha256"] = sha
            if pages:
                item["text"] = f"text/{number:03d}-{doc_id}.txt"
                item["pages"] = [{"uri": uri, "locator": f"page:{page['page']}"} for page in pages]
                extracted = "\n\n".join(f"[p. {page['page']}]\n{page['text']}" for page in pages)
                archive.writestr(_entry(item["text"]), extracted)
        manifest = {"dossier": {"uri": f"hoard://kafka/dossier/{dossier_id}", "title": row["question"]},
                    "sources": sources, "sections": row["sections"], "deliveries": deliveries}
        calendar_entry = "calendar.ics" if calendar else ""
        if calendar_entry:
            manifest["calendar"] = calendar_entry
            archive.writestr(_entry(calendar_entry), calendar)
        archive.writestr(_entry("manifest.json"), json.dumps(manifest, ensure_ascii=False, indent=2))
        archive.writestr(_entry("index.md"), _index(row, sources, deliveries, calendar_entry))
    return {"sources": len(sources), "originals": sum(bool(item["original"]) for item in sources),
            "deliveries": len(deliveries)}
