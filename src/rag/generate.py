"""Prompting, structured output, and the code-level citation check."""
import json, re, time
from . import config, llm, faults
from .chunk import ntok

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["status", "claims", "conflicts"], "properties": {
    "status": {"type": "string", "enum": ["answered", "partial", "unknown"]},
    "claims": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["text", "chunk_id", "quote"],
               "properties": {"text": {"type": "string"}, "chunk_id": {"type": "string"}, "quote": {"type": "string"}}}},
    "conflicts": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["description", "chunk_ids"],
                  "properties": {"description": {"type": "string"}, "chunk_ids": {"type": "array", "items": {"type": "string"}}}}}}}


class GenerationError(Exception):
    def __init__(self, kind, msg=""): super().__init__(f"{kind}: {msg}"); self.kind = kind


def assemble_context(p, top: list[dict]) -> tuple[list[dict], int]:
    """Evidence budget with a reserved share for the top-ranked source; unused reserve flows to the others."""
    budget = p.cfg["evidence_budget"]; reserve = int(budget * p.cfg["top_reserve"]); used, out = 0, []
    top_tok = ntok(p.by_id[top[0]["chunk_id"]]["text"]) if top else 0
    spare_reserve = max(0, reserve - top_tok)
    for i, h in enumerate(top):
        c = p.by_id[h["chunk_id"]]; n = ntok(c["text"])
        limit = budget if i == 0 else budget - spare_reserve
        if used + n > limit: continue
        out.append(c); used += n
    return out, used


def format_sources(chunks: list[dict]) -> str:
    return "\n".join(f'<source id="{c["chunk_id"]}" type="{c["type"]}" product="{c["product"]}" version="{c["version"] or "n/a"}" '
                     f'date="{c["date"]}" status="{c["status"]}">\n{c["text"]}\n</source>' for c in chunks)


def notes_block(notes: list[dict]) -> str:
    if not notes: return ""
    L = [(f"{n['newer']} supersedes {n['older']}: state the newer first and flag the conflict." if n["linked"] else
          f"{n['newer']} and {n['older']} are different versions of the same product manual with no supersedes link: do not pick one; state both and flag the conflict.") for n in notes]
    return "<notes>\n" + "\n".join(L) + "\n</notes>\n\n"


def call_model(p, model: str, question: str, chunks: list[dict], notes: list[dict] | None = None, is_primary: bool = True) -> dict:
    faults.check("llm-all")
    if is_primary: faults.check("llm-primary")
    user = f"<sources>\n{format_sources(chunks)}\n</sources>\n\n{notes_block(notes or [])}<question>\n{question}\n</question>"
    t0 = time.perf_counter()
    r = llm.client().messages.create(model=model, max_tokens=p.cfg["max_tokens"], system=p.prompt, messages=[{"role": "user", "content": user}],
                                      output_config={"effort": p.cfg["effort"], "format": {"type": "json_schema", "schema": SCHEMA}})
    ms = (time.perf_counter() - t0) * 1000
    if r.stop_reason == "refusal": raise GenerationError("refusal", str(getattr(r, "stop_details", "")))
    if r.stop_reason == "max_tokens": raise GenerationError("truncated")
    text = next((b.text for b in r.content if b.type == "text"), "")
    try: data = json.loads(text)
    except Exception as e: raise GenerationError("bad_json", str(e))
    return dict(data=data, in_tok=r.usage.input_tokens, out_tok=r.usage.output_tokens, ms=ms, cost=llm.cost(model, r.usage.input_tokens, r.usage.output_tokens), stop=r.stop_reason)


_norm = lambda s: re.sub(r"\s+", " ", re.sub(r"[`*_]", "", s)).strip().lower()


def check_citations(data: dict, chunks: list[dict]) -> dict:
    """Each chunk_id must be in the supplied context and each quote must appear in that chunk's text. Failing claims are removed."""
    by = {c["chunk_id"]: _norm(c["text"]) for c in chunks}; kept, removed = [], []
    for cl in data["claims"]:
        q = _norm(cl["quote"]); ok = cl["chunk_id"] in by and len(q) >= 8 and q in by[cl["chunk_id"]]
        (kept if ok else removed).append(cl)
    conflicts = [c for c in data["conflicts"] if c["chunk_ids"] and all(i in by for i in c["chunk_ids"])]
    status = data["status"]
    if not kept: status = "unknown"
    elif removed and status == "answered": status = "partial"
    return dict(status=status, claims=kept, removed=removed, conflicts=conflicts if kept else [])
