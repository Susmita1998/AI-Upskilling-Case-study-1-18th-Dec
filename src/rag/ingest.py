"""Load the corpus (PDF, Markdown, JSONL) into plain dicts: metadata + text."""
import json
from pathlib import Path
from . import config

META_FIELDS = ["doc_id", "type", "title", "product", "sku", "version", "date", "supersedes", "access", "status"]


def _pdf_text(p: Path) -> str:
    from pypdf import PdfReader
    return "\n".join(pg.extract_text() or "" for pg in PdfReader(str(p)).pages)


def load_documents(root: Path = config.CORPUS_DIR) -> list[dict]:
    docs = []
    for p in sorted((root / "manuals").glob("*.pdf")) + sorted((root / "release_notes").glob("*.pdf")):
        meta = json.loads(p.with_suffix(".meta.json").read_text())
        docs.append({**meta, "text": _pdf_text(p)})
    for p in sorted((root / "wiki").glob("*.md")):
        raw = p.read_text(); _, fm, body = raw.split("---\n", 2)
        meta = dict(line.split(": ", 1) if ": " in line else (line.rstrip(":"), "") for line in fm.strip().splitlines())
        docs.append({**meta, "text": body.strip()})
    for line in (root / "tickets" / "tickets.jsonl").read_text().splitlines():
        t = json.loads(line)
        docs.append({"doc_id": t["ticket_id"], "type": "ticket", "title": t["subject"], "product": t["product"], "sku": t["sku"],
                     "version": t["firmware"] or "", "date": t["date"], "supersedes": "", "access": t["access"], "status": t["status"],
                     "symptom": t["symptom"], "resolution_summary": t["resolution_summary"], "error_code": t["error_code"],
                     "thread": t["thread"], "text": f"Symptom: {t['symptom']}\nResolution: {t['resolution_summary']}"})
    return docs
