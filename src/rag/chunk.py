"""Chunkers, one per source type (see docs/chunking.md for the reasoning)."""
import re
from functools import lru_cache
from . import config

MAX_EMBED_TOKENS = 512            # input limit of all three shortlisted embedding models
SIZES = {"manual": (450, 50), "release_note": (450, 50), "wiki": (300, 30)}   # (max tokens, overlap)
PREFIX_BUDGET = 40                # headroom reserved for the metadata prefix
HEADING = re.compile(r"^\d+\. [A-Za-z][A-Za-z ,&/-]{2,45}$")      # "5. Factory reset": no trailing full stop
STEP = re.compile(r"^\d+\. ")
CODE_ROW = re.compile(r"^E-\d{4}\b")


@lru_cache(maxsize=1)
def _tok():
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(config.EMBED_MODELS["bge-small"])


def ntok(text: str) -> int:
    return len(_tok()(text, add_special_tokens=False)["input_ids"])


def prefix(doc: dict, section: str) -> str:
    return f"[{doc['product']} | {doc.get('version') or 'n/a'} | {doc['title']} | {section}]"


def _make(doc, section, text, n):
    cid = f"{doc['doc_id']}#{n}"
    return dict(chunk_id=cid, doc_id=doc["doc_id"], type=doc["type"], product=doc["product"], sku=doc.get("sku", ""),
                version=doc.get("version", ""), date=doc.get("date", ""), access=doc["access"], status=doc.get("status", ""),
                supersedes=doc.get("supersedes", ""), title=doc["title"], section=section, text=text,
                index_text=prefix(doc, section) + "\n" + text)


# ---- generic: split a long section into blocks without breaking a numbered procedure
def _blocks(lines):
    """Group lines into atomic blocks: a numbered procedure is one block; other lines are one block each."""
    out, cur = [], []
    for ln in lines:
        if STEP.match(ln):
            cur.append(ln)
        elif cur and not STEP.match(ln) and not ln.startswith(("WARNING",)) and ln[:1].islower():   # wrapped line of a step
            cur[-1] += " " + ln
        else:
            if cur: out.append(cur); cur = []
            out.append([ln])
    if cur: out.append(cur)
    return ["\n".join(b) for b in out]


def split_long(body: str, max_tok: int, overlap: int) -> list[str]:
    """Pack blocks up to max_tok. Overlap (whole blocks, about `overlap` tokens) is added only when a split happens."""
    if ntok(body) <= max_tok: return [body]
    blocks = []
    for b in _blocks([l for l in body.split("\n") if l.strip()]):
        if ntok(b) <= max_tok: blocks.append(b)
        else:                                            # a single procedure longer than the limit: split by step, with overlap
            blocks.extend(b.split("\n"))
    chunks, cur = [], []
    for b in blocks:
        if cur and ntok("\n".join(cur + [b])) > max_tok:
            chunks.append("\n".join(cur))
            tail, t = [], 0
            for x in reversed(cur):
                if t + ntok(x) > overlap: break
                tail.insert(0, x); t += ntok(x)
            cur = tail
        cur.append(b)
    if cur: chunks.append("\n".join(cur))
    return chunks


# ---- manuals and release notes
def sections(text: str):
    """Split extracted PDF text into (heading, body). Text before the first heading is dropped (it is the title)."""
    lines = [l.rstrip() for l in text.split("\n")]
    out, head, buf = [], None, []
    for ln in lines:
        if HEADING.match(ln.strip()) and not ln.strip().endswith("."):
            if head: out.append((head, buf))
            head, buf = ln.strip(), []
        elif head: buf.append(ln)
    if head: out.append((head, buf))
    return [(h, [l for l in b if l.strip()]) for h, b in out]


def chunk_manual(doc: dict) -> list[dict]:
    mx, ov = SIZES["manual"]; mx -= PREFIX_BUDGET
    chunks = []
    for head, lines in sections(doc["text"]):
        if head.split(". ", 1)[1] == "Error codes":
            rows, cur = [], None
            for ln in lines:      # lines before the first code row are the table header
                if CODE_ROW.match(ln):
                    cur = [ln]; rows.append(cur)
                elif cur is not None: cur.append(ln)
            for r in rows:    # one chunk per table row, kept together with its header
                chunks.append(_make(doc, head, "Code | Meaning | Action\n" + " ".join(r), len(chunks)))
            continue
        body = "\n".join(_blocks(lines))
        for piece in split_long(body, mx, ov):
            chunks.append(_make(doc, head, piece, len(chunks)))
    return chunks


def chunk_release_note(doc: dict) -> list[dict]:
    mx, ov = SIZES["release_note"]; mx -= PREFIX_BUDGET
    body = "\n".join(l.strip() for l in doc["text"].split("\n") if l.strip())
    return [_make(doc, "release", p, i) for i, p in enumerate(split_long(body, mx, ov))]


# ---- wiki
def chunk_wiki(doc: dict) -> list[dict]:
    mx, ov = SIZES["wiki"]; mx -= PREFIX_BUDGET
    parts, head, buf = [], doc["title"], []
    for ln in doc["text"].split("\n"):
        m = re.match(r"^#{1,3} (.+)", ln)
        if m and ln.startswith("##"):
            parts.append((head, buf)); head, buf = m.group(1), []
        elif not (m and not ln.startswith("##")): buf.append(ln)
    parts.append((head, buf))
    merged = []
    for h, b in parts:                                    # merge very short sections into the previous one
        txt = "\n".join(b).strip()
        if merged and ntok(txt) < 60: merged[-1] = (merged[-1][0], merged[-1][1] + "\n" + (f"{h}\n" if h != doc["title"] else "") + txt)
        elif txt: merged.append((h, txt))
    chunks = []
    for h, txt in merged:
        for piece in split_long(txt, mx, ov): chunks.append(_make(doc, h, piece, len(chunks)))
    return chunks


# ---- tickets: one chunk = symptom + resolution; the full thread is stored but not indexed
def chunk_ticket(doc: dict) -> list[dict]:
    c = _make(doc, f"ticket {doc.get('error_code') or 'general'}", doc["text"], 0)
    return [c]


def chunk_document(doc: dict) -> list[dict]:
    return {"manual": chunk_manual, "release_note": chunk_release_note, "wiki": chunk_wiki, "ticket": chunk_ticket}[doc["type"]](doc)


def chunk_corpus(docs: list[dict]) -> list[dict]:
    return [c for d in docs for c in chunk_document(d)]
