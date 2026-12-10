"""Write a portable dossier package using the filed originals and saved citations."""

import json
import shutil
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .files import FileStore
from .store import Store
from .workshop.names import safe_filename


def _entry(name: str) -> ZipInfo:
    entry = ZipInfo(name)
    entry.compress_type = ZIP_DEFLATED
    return entry


def write(path: Path, row: dict, store: Store, files: FileStore) -> dict:
    dossier_id = row["id"]
    es = row["lang"] == "es"
    sources = []
    archive_operations = {"archive_revision", "deadline_from_agreement"}
    deliveries = [item for item in store.family_deliveries(dossier=dossier_id) if item["operation"] in archive_operations]
    with ZipFile(path, "w") as archive:
        for number, source in enumerate(row["sources"], start=1):
            doc_id = source["doc_id"]
            doc = store.find_document(doc_id)
            title = (doc or {}).get("title") or source["title"]
            uri = f"hoard://kafka/document/{doc_id}"
            item = {"title": title, "uri": uri, "original": None, "text": None, "pages": []}
            sources.append(item)
            if not doc:
                continue
            sha, ext = doc["file_sha"], doc["file_ext"]
            if files.exists(sha, ext):
                name = safe_filename(doc["file_name"] or title, doc_id)
                item["original"] = f"originals/{number:03d}-{name}"
                with files.path_of(sha, ext).open("rb") as source_file, archive.open(_entry(item["original"]), "w") as entry:
                    shutil.copyfileobj(source_file, entry)
                item["sha256"] = sha
            pages = store.pages(doc_id)
            if pages:
                item["text"] = f"text/{number:03d}-{doc_id}.txt"
                item["pages"] = [{"uri": uri, "locator": f"page:{page['page']}"} for page in pages]
                extracted = "\n\n".join(f"[p. {page['page']}]\n{page['text']}" for page in pages)
                archive.writestr(_entry(item["text"]), extracted)
        manifest = {"dossier": {"uri": f"hoard://kafka/dossier/{dossier_id}", "title": row["question"]},
                    "sources": sources, "sections": row["sections"], "deliveries": deliveries}
        archive.writestr(_entry("manifest.json"), json.dumps(manifest, ensure_ascii=False, indent=2))
        lines = [f"# {row['question']}", "", "## Fuentes" if es else "## Sources", ""]
        for item in sources:
            original = item["original"]
            label = f"[Original](<{original}>)" if original else ("Original no disponible" if es else "Original unavailable")
            text = f" · [{'Texto' if es else 'Text'}](<{item['text']}>)" if item["text"] else ""
            lines.append(f"- {item['title']} · {label}{text} · {item['uri']}")
        lines.extend(["", "[Citas y entregas](manifest.json)" if es else "[Citations and deliveries](manifest.json)"])
        archive.writestr(_entry("index.md"), "\n".join(lines) + "\n")
    return {"sources": len(sources), "originals": sum(bool(item["original"]) for item in sources),
            "deliveries": len(deliveries)}
