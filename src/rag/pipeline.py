"""End-to-end flow: access filter -> retrieve -> cutoff -> assemble -> route -> generate -> citation check -> log."""
import json, shutil, time
import numpy as np
from . import config, embed, log, versions, retrieve as R, generate as G, router
from .chunk import chunk_corpus
from .ingest import load_documents


def build(v: str, cfg: dict, prompt_src) -> None:
    d = versions.pdir(v)
    if (d / "manifest.json").exists(): raise SystemExit(f"{v} is frozen; refusing to rebuild")
    shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    chunks = chunk_corpus(load_documents())
    emb = embed.embed_passages(cfg["embed_model"], [c["index_text"] for c in chunks])
    (d / "chunks.jsonl").write_text("\n".join(json.dumps(c) for c in chunks) + "\n"); np.save(d / "embeddings.npy", emb)
    (d / "prompt.txt").write_text(open(prompt_src).read()); (d / "config.json").write_text(json.dumps(cfg, indent=1))
    print(f"built {v}: {len(chunks)} chunks, emb {emb.shape}")


V1_CFG = dict(version="v1", embed_model="bge-small", search="dense", candidates=30, top_k=5, rerank=None, metadata="access_only",
              conflicts=False, cutoff={"type": "cosine", "value": None}, evidence_budget=3000, top_reserve=0.4, effort="low", max_tokens=config.MAX_TOKENS)


V2_CFG = dict(version="v2", embed_model="bge-small", search="hybrid", candidates=20, top_k=5, rrf_k=60, rerank="minilm", rerank_n=10, metadata="product_version",
              meta_product_penalty=4, meta_version_penalty=2, meta_stale_penalty=0, general_lane=0, conflict_notes=True,
              cutoff={"type": "rerank", "value": None}, cutoffs={}, evidence_budget=3000, top_reserve=0.4, effort="low", max_tokens=config.MAX_TOKENS,
              rerank_timeout_s=2.0)


def render(claims: list[dict]) -> str:
    return "\n".join(f"- {c['text']} [{c['chunk_id']}]" for c in claims)


def warmup(p=None) -> None:
    """Load every model once so request latency (and the re-ranker timeout) measures inference, not model loading."""
    from . import embed, rerank, faults as F
    from .chunk import ntok
    saved = set(F.ACTIVE); F.ACTIVE.clear()
    try:
        p = p or versions.load(versions.active_version()); ntok("warm up")
        embed.embed_query(p.cfg["embed_model"], "warm up")
        if p.cfg.get("rerank"): rerank.scores(p.cfg["rerank"], "warm up", ["warm up passage"])
        R.retrieve(p, "warm up", "l1")
    finally: F.ACTIVE.update(saved)


def other_model(m: str) -> str:
    return config.STRONG_MODEL if m == config.FAST_MODEL else config.FAST_MODEL


def extractive(chunks: list[dict], n: int = 3) -> str:
    """No generated text: the top passages verbatim with their sources. Used when both models are unavailable."""
    body = "\n".join(f"- [{c['chunk_id']}] ({c['title']}, {c['section']}): {c['text']}" for c in chunks[:n])
    return "AI draft unavailable. The most relevant passages are shown verbatim, with their sources:\n" + body


def source_details(p, hits: list[dict]) -> list[dict]:
    out = []
    for h in hits:
        c = p.by_id[h["chunk_id"]]
        out.append(dict(chunk_id=h["chunk_id"], doc_id=c["doc_id"], title=c["title"], type=c["type"], version=c["version"], date=c["date"], status=c["status"],
                        section=c["section"], access=c["access"], score=round(h["score"], 3), text=c["text"]))
    return out


def answer(question: str, role: str, version: str | None = None, p=None, call_llm: bool = True, faults=(), force_model: str | None = None, **kw) -> dict:
    from . import faults as F
    prev = set(F.ACTIVE); F.ACTIVE.clear(); F.ACTIVE.update(faults)
    try: return _answer(question, role, version, p, call_llm, force_model, **kw)
    finally: F.ACTIVE.clear(); F.ACTIVE.update(prev)


def _answer(question, role, version, p, call_llm, force_model, **kw) -> dict:
    T = {}; t_all = time.perf_counter(); rid = log.new_request_id()
    p = p or versions.load(version or versions.active_version())        # ACTIVE is read on every request
    if kw.get("cfg"):                       # experiment-only overrides (never used by the app)
        import copy
        p = copy.copy(p); p.cfg = {**p.cfg, **kw["cfg"]}
    rec = dict(request_id=rid, pipeline=p.v, role=role, question=question, fallback_path=[], cost=0.0, tokens_in=0, tokens_out=0)
    r = R.retrieve(p, question, role, T)
    rec["retrieved"] = [dict(chunk_id=h["chunk_id"], doc_id=h["doc_id"], score=round(h["score"], 3)) for h in r["top"]]
    rec["retrieval_confidence"] = r["retrieval_confidence"]; rec["top_score"] = r["best"]; rec["cutoff_path"] = r["cutoff_used"]
    rec["fallback_path"] += r["path"]
    out = dict(request_id=rid, pipeline=p.v, status="unknown", claims=[], removed=[], conflicts=[], draft="", sources=r["top"], source_details=source_details(p, r["top"]),
               confidence="none", outcome="abstained_retrieval", route=None, conflict_notes=[], degraded=list(r["path"]))
    if not r["passes_cutoff"] or not r["top"]:
        out["draft"] = "I don't know. The documents available to you do not contain a supported answer. Closest sources are listed."
    else:
        t0 = time.perf_counter(); chunks, used = G.assemble_context(p, r["top"]); T["assemble_ms"] = (time.perf_counter() - t0) * 1000
        notes = R.conflict_notes(p, chunks) if p.cfg.get("conflict_notes") else []
        out["conflict_notes"] = notes; rec["conflict_notes"] = notes
        rt = router.route(question, chunks, notes, force=force_model); out["route"] = rt; rec["route"] = rt
        if not call_llm:
            out["outcome"] = "retrieval_only"
        else:
            g = None; last_err = None
            for i, m in enumerate((rt["model"], other_model(rt["model"]))):
                try:
                    g = G.call_model(p, m, question, chunks, notes, is_primary=(i == 0)); rt = {**rt, "model_used": m}; break
                except Exception as e:
                    kind = e.kind if isinstance(e, G.GenerationError) else type(e).__name__
                    rec["fallback_path"].append(f"llm_{'primary' if i == 0 else 'secondary'}_failed:{kind}:{m}"); last_err = f"{kind}: {str(e)[:120]}"
            if g is None:
                out.update(status="unavailable", outcome="extractive_fallback", confidence="none", draft=extractive(chunks)); rec["error"] = last_err
            else:
                if rt["model_used"] != rt["model"]: rec["fallback_path"].append(f"llm_fallback_model:{rt['model_used']}")
                out["route"] = rt; rec["route"] = rt
                T["llm_ms"] = g["ms"]; rec.update(cost=g["cost"], tokens_in=g["in_tok"], tokens_out=g["out_tok"], stop_reason=g["stop"])
                t0 = time.perf_counter(); chk = G.check_citations(g["data"], chunks); T["check_ms"] = (time.perf_counter() - t0) * 1000
                out.update(status=chk["status"], claims=chk["claims"], removed=chk["removed"], conflicts=chk["conflicts"], model_status=g["data"]["status"])
                out["outcome"] = chk["status"] if chk["status"] != "unknown" else ("model_unknown" if g["data"]["status"] == "unknown" else "citation_check_failed")
                out["draft"] = render(chk["claims"]) if chk["claims"] else "I don't know. The sources provided do not support an answer."
                frac = len(chk["claims"]) / max(1, len(chk["claims"]) + len(chk["removed"]))
                rc = r["retrieval_confidence"] or 0
                out["confidence"] = "none" if not chk["claims"] else ("high" if rc >= 0.5 and frac == 1 else "medium" if rc >= 0.2 and frac >= 0.5 else "low")
    out["degraded"] = list(rec["fallback_path"])
    T["total_ms"] = (time.perf_counter() - t_all) * 1000
    rec.update(latency_ms={k: round(v, 1) for k, v in T.items()}, confidence=out["confidence"], outcome=out["outcome"], status=out["status"],
               claims_kept=len(out["claims"]), claims_removed=len(out["removed"]), conflicts=len(out["conflicts"]), degraded=bool(out["degraded"]))
    out["latency_ms"] = rec["latency_ms"]; out["cost"] = rec["cost"]
    if not kw.get("no_log"): log.write(rec, kw.get("log_path"))
    return out
