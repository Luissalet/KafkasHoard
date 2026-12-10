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


def _index(row: dict, sources: list[dict], deliveries: list[dict], calendar: str, proofs: list[dict]) -> str:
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
    if proofs:
        lines.extend(["", "## Justificantes" if es else "## Proof documents", ""])
        for proof in proofs:
            doc = proof["document"]
            archive_path = doc["original"] or doc["text"]
            title = escape(doc["title"])
            label = f"[{title}](<{archive_path}>)" if archive_path else title
            page = f" · {doc['locator']}" if doc.get("locator") else ""
            lines.append(f"- {escape(proof['deadline']['title'])} · {proof['occurrence']} · {label}{page}")
    if calendar:
        lines.extend(["", f"[{'Calendario de plazos' if es else 'Deadline calendar'}]({calendar})"])
    lines.extend(["", "[Datos de citas y entregas](manifest.json)" if es else "[Citation and delivery data](manifest.json)"])
    return "\n".join(lines) + "\n"


def _write_document(archive: ZipFile, files: FileStore, number: int, doc_id: str, title: str,
                    doc: dict | None, pages: list[dict], prefix: str = "") -> dict:
    uri = f"hoard://kafka/document/{doc_id}"
    item = {"title": title, "uri": uri, "original": None, "text": None, "pages": []}
    if not doc:
        return item
    sha, ext = doc["file_sha"], doc["file_ext"]
    if files.exists(sha, ext):
        name = safe_filename(doc["file_name"] or title, doc_id)
        try:
            source_file = files.path_of(sha, ext).open("rb")
        except FileNotFoundError:
            pass
        else:
            item["original"] = f"{prefix}originals/{number:03d}-{name}"
            with source_file, archive.open(_entry(item["original"]), "w") as entry:
                shutil.copyfileobj(source_file, entry)
            item["sha256"] = sha
    if pages:
        item["text"] = f"{prefix}text/{number:03d}-{doc_id}.txt"
        item["pages"] = [{"uri": uri, "locator": f"page:{page['page']}"} for page in pages]
        extracted = "\n\n".join(f"[p. {page['page']}]\n{page['text']}" for page in pages)
        archive.writestr(_entry(item["text"]), extracted)
    return item


def write(path: Path, row: dict, source_records: list[tuple[dict, dict | None, list[dict]]],
          deliveries: list[dict], files: FileStore, *, calendar: str = "", proofs: list[dict], proof_documents: dict) -> dict:
    dossier_id = row["id"]
    sources = []
    documents = {}
    filed_proofs = []
    with ZipFile(path, "w") as archive:
        for number, (source, doc, pages) in enumerate(source_records, start=1):
            doc_id = source["doc_id"]
            title = (doc or {}).get("title") or source["title"]
            item = _write_document(archive, files, number, doc_id, title, doc, pages)
            sources.append(item)
            documents[doc_id] = item
        for number, proof in enumerate(proofs, start=1):
            doc_id = proof["doc_id"]
            if doc_id not in documents:
                doc, pages = proof_documents[doc_id]
                documents[doc_id] = _write_document(archive, files, number, doc_id, proof["title"], doc, pages, "proofs/")
            document = {**documents[doc_id], "revision": proof["revision"]}
            if proof["page"]:
                document["locator"] = f"page:{proof['page']}"
            filed_proofs.append({"deadline": {"uri": proof["deadline_uri"], "title": proof["deadline_title"]},
                                 "occurrence": proof["occurrence"], "document": document})
        manifest = {"dossier": {"uri": f"hoard://kafka/dossier/{dossier_id}", "title": row["question"]},
                    "sources": sources, "sections": row["sections"], "deliveries": deliveries}
        if filed_proofs:
            manifest["proofs"] = filed_proofs
        calendar_entry = "calendar.ics" if calendar else ""
        if calendar_entry:
            manifest["calendar"] = calendar_entry
            archive.writestr(_entry(calendar_entry), calendar)
        archive.writestr(_entry("manifest.json"), json.dumps(manifest, ensure_ascii=False, indent=2))
        archive.writestr(_entry("index.md"), _index(row, sources, deliveries, calendar_entry, filed_proofs))
    return {"sources": len(sources), "originals": sum(bool(item["original"]) for item in sources),
            "deliveries": len(deliveries), "proofs": len(filed_proofs)}
