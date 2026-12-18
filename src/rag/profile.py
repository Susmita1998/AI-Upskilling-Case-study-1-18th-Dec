"""Corpus profile (requirement R3): produced BEFORE any index is built."""
import re, hashlib, statistics as st
from collections import Counter
from . import config
from .ingest import load_documents, META_FIELDS

CODE = re.compile(r"\bE-\d{4}\b"); SKU = re.compile(r"\b(?:VX-\d{3}E?|NB-\d{2}|PG-10|BC-7)\b")


def run() -> str:
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(config.EMBED_MODELS["bge-small"])
    docs = load_documents()
    for d in docs: d["n_tok"] = len(tok(d["text"], add_special_tokens=False)["input_ids"])
    L = ["# Corpus profile", "", f"Documents: **{len(docs)}** (tokenizer: bge-small WordPiece; embedding limit 512 tokens)", ""]
    L += ["## Counts and token length by type", "", "| Type | Docs | Mean | Median | P95 | Max | Over 512 |", "|---|---|---|---|---|---|---|"]
    for ty in ("manual", "release_note", "wiki", "ticket"):
        n = sorted(d["n_tok"] for d in docs if d["type"] == ty)
        L.append(f"| {ty} | {len(n)} | {st.mean(n):.0f} | {st.median(n):.0f} | {n[int(.95*(len(n)-1))]} | {n[-1]} | {sum(x > 512 for x in n)} |")
    L += ["", "## Access levels", "", "| Type | " + " | ".join(["public", "l1", "l2", "restricted"]) + " |", "|---|---|---|---|---|"]
    for ty in ("manual", "release_note", "wiki", "ticket"):
        c = Counter(d["access"] for d in docs if d["type"] == ty)
        L.append(f"| {ty} | " + " | ".join(str(c.get(a, 0)) for a in ["public", "l1", "l2", "restricted"]) + " |")
    L += ["", "## Missing metadata (empty values)", "", "| Field | Docs with empty value |", "|---|---|"]
    for f in META_FIELDS: L.append(f"| {f} | {sum(not str(d.get(f, '')).strip() for d in docs)} |")
    L += ["", "Note: empty `version` is expected for general wiki pages; empty `supersedes` is the normal case (only two manual pairs are linked)."]
    norm = lambda s: re.sub(r"\W+", " ", s.lower()).strip()
    h = Counter(hashlib.md5(norm(d["text"]).encode()).hexdigest() for d in docs)
    exact = sum(v - 1 for v in h.values() if v > 1)
    tk = Counter(norm(d["text"]) for d in docs if d["type"] == "ticket")
    L += ["", "## Duplicates", "", f"- Exact duplicate texts (after normalising case and punctuation): **{exact}**",
          f"- Tickets whose symptom+resolution text appears more than once: **{sum(v for v in tk.values() if v > 1)}** (templated tickets; counted, not removed, since real desks also have repeats)"]
    cc = Counter(c for d in docs for c in CODE.findall(d["text"])); sc = Counter(s for d in docs for s in SKU.findall(d["text"]))
    L += ["", "## Error-code and SKU frequency", "", f"Distinct error codes: **{len(cc)}**. Top 10:", "", "| Code | Mentions |", "|---|---|"]
    L += [f"| {c} | {n} |" for c, n in cc.most_common(10)]
    L += ["", "| SKU | Mentions |", "|---|---|"] + [f"| {s} | {n} |" for s, n in sc.most_common()]
    L += ["", "Look-alike pairs to watch in retrieval: E-4012/E-4021, E-7010/E-7110, E-7021/E-7121, VX-100/VX-100E, NB-50/NB-60."]
    pc = Counter((d["product"], d["type"]) for d in docs)
    L += ["", "## Product coverage", "", "| Product | manual | release_note | wiki | ticket |", "|---|---|---|---|---|"]
    for p in sorted({d["product"] for d in docs}): L.append(f"| {p} | " + " | ".join(str(pc.get((p, t), 0)) for t in ("manual", "release_note", "wiki", "ticket")) + " |")
    return "\n".join(L) + "\n"
