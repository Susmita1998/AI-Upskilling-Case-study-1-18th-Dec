"""Retrieval. v1 = dense + access filter + cosine cutoff. v2 = dense + BM25 -> RRF -> cross-encoder -> metadata adjustments.
Every stage is switchable through the pipeline config (ablation), and every stage has a real failure path (fallbacks)."""
import re, time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutTimeout
import numpy as np
from . import access, embed, rerank as RR

TOKEN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SKU = re.compile(r"\b(VX-100E|VX-100|VX-200|VX-300|NB-50|NB-60|PG-10|BC-7)\b", re.I)
CODE = re.compile(r"\bE-\d{4}\b", re.I)
VERSION = re.compile(r"\b(\d\.\d)(?:\.\d)?\b")
DEFAULTS = dict(rrf_k=60, rerank_n=20, rerank_timeout_s=2.0, meta_product_penalty=0.0, meta_version_penalty=0.0, meta_stale_penalty=0.0, meta_ticket_penalty=0.0, max_tickets=None)


def tokenize(text: str) -> list[str]:
    out = []
    for t in TOKEN.findall(text.lower()):
        out.append(t)
        if "-" in t: out.extend(t.split("-"))      # "e-4012" is kept whole and also as "e", "4012"
    return out


def allowed_mask(p, role: str) -> np.ndarray:
    """Access filter runs BEFORE any scoring, so a filtered chunk can never influence the result or a fallback."""
    return np.array([access.visible(c["access"], role) for c in p.chunks])


def _bm25(p):
    if "bm25" not in p.extra:
        from rank_bm25 import BM25Okapi
        p.extra["bm25"] = BM25Okapi([tokenize(c["index_text"]) for c in p.chunks])
    return p.extra["bm25"]


def emb_for(p, key: str) -> np.ndarray:
    if key == p.cfg["embed_model"]: return p.emb
    import hashlib
    from . import config
    h = hashlib.sha256((config.PIPELINES_DIR / p.v / "chunks.jsonl").read_bytes()).hexdigest()[:10]
    f = config.ROOT / ".cache" / f"emb_{key}_{h}.npy"
    if "emb" + key not in p.extra:
        if f.exists(): p.extra["emb" + key] = np.load(f)
        else:
            f.parent.mkdir(exist_ok=True); e = embed.embed_passages(key, [c["index_text"] for c in p.chunks]); np.save(f, e); p.extra["emb" + key] = e
    return p.extra["emb" + key]


def code_products(p) -> dict:
    if "codes" not in p.extra:
        m = {}
        for c in p.chunks:
            if c["product"] != "general" and c["type"] == "manual":
                for code in CODE.findall(c["text"]): m.setdefault(code.upper(), set()).add(c["product"])
        p.extra["codes"] = m
    return p.extra["codes"]


def detect(p, q: str) -> dict:
    prods = {s.upper() for s in SKU.findall(q)}
    if "VX-100E" in prods: prods.add("VX-100")
    for c in CODE.findall(q): prods |= code_products(p).get(c.upper(), set())
    if re.search(r"veltrix manager|\bmanager\b", q, re.I): prods.add("VM")
    return dict(products=prods, versions=set(VERSION.findall(q)))


def _rrf(lists: list[list[int]], k: int) -> dict:
    s = {}
    for lst in lists:
        for r, i in enumerate(lst): s[i] = s.get(i, 0.0) + 1.0 / (k + r + 1)
    return s


def retrieve(p, question: str, role: str, timings: dict | None = None, cfg: dict | None = None) -> dict:
    c = {**DEFAULTS, **p.cfg, **(cfg or {})}; t = timings if timings is not None else {}; path = []
    t0 = time.perf_counter(); mask = allowed_mask(p, role); t["filter_ms"] = (time.perf_counter() - t0) * 1000
    n, N = c["candidates"], len(p.chunks); mode = c["search"]
    dense = np.zeros(N); bm = np.zeros(N); lists = []; dense_ok = False; bm_used = False
    if mode in ("dense", "hybrid"):
        t0 = time.perf_counter()
        try:
            q = embed.embed_query(c["embed_model"], question)       # <- real call site; fault "dense" fires inside
            dense = np.where(mask, emb_for(p, c["embed_model"]) @ q, -1.0); dense_ok = True; lists.append(list(np.argsort(-dense)[:n]))
        except Exception as e:
            path.append(f"dense_failed:{type(e).__name__}")
        t["dense_ms"] = (time.perf_counter() - t0) * 1000
    if mode in ("bm25", "hybrid") or not dense_ok:
        t0 = time.perf_counter(); bm = np.where(mask, _bm25(p).get_scores(tokenize(question)), -1.0); t["bm25_ms"] = (time.perf_counter() - t0) * 1000
        lists.append([i for i in np.argsort(-bm)[:n] if bm[i] > 0] if dense_ok else list(np.argsort(-bm)[:n])); bm_used = True
        if not dense_ok: path.append("bm25_only")
    lists = [[i for i in l if mask[i]] for l in lists]
    fused = _rrf(lists, c["rrf_k"]); order = sorted(fused, key=lambda i: -fused[i])
    final = {i: fused[i] for i in order}; rr = {}
    used = "fused" if (dense_ok and bm_used) else ("dense" if dense_ok else "bm25")
    if c.get("rerank") and order:
        t0 = time.perf_counter(); ex = ThreadPoolExecutor(1)
        try:
            cand = order[: c["rerank_n"]]
            fut = ex.submit(RR.scores, c["rerank"], question, [p.chunks[i]["index_text"] for i in cand])   # <- real call site; faults fire inside
            rr = dict(zip(cand, fut.result(timeout=c["rerank_timeout_s"]))); final = dict(rr); used = "rerank"
        except FutTimeout:
            path.append("reranker_failed:timeout")
        except Exception as e:
            path.append(f"reranker_failed:{type(e).__name__}")
        finally:
            ex.shutdown(wait=False)
        t["rerank_ms"] = (time.perf_counter() - t0) * 1000
    if c.get("metadata") == "product_version" and used == "rerank":
        d = detect(p, question)
        for i in list(final):
            ch = p.chunks[i]
            if d["products"] and ch["product"] not in d["products"] and ch["product"] != "general": final[i] -= c["meta_product_penalty"]
            if d["products"] and ch["product"] in d["products"] and d["versions"] and ch["version"] and ch["version"] not in d["versions"]: final[i] -= c["meta_version_penalty"]
            if ch["status"] in ("superseded", "outdated"): final[i] -= c["meta_stale_penalty"]
            if ch["type"] == "ticket": final[i] -= c["meta_ticket_penalty"]      # authority: manuals and release notes outrank informal tickets
    ranked = sorted(final, key=lambda i: -final[i])
    hits = [dict(chunk_id=p.chunks[i]["chunk_id"], doc_id=p.chunks[i]["doc_id"], score=float(final[i]), dense=float(dense[i]), bm25=float(bm[i]), rrf=float(fused.get(i, 0)),
                 rerank=float(rr[i]) if i in rr else None) for i in ranked]
    top = hits[: c["top_k"]]
    if c.get("max_tickets") is not None:          # near-duplicate tickets must not crowd out authoritative documents
        top, nt = [], 0
        for h in hits:
            if p.by_id[h["chunk_id"]]["type"] == "ticket":
                if nt >= c["max_tickets"]: continue
                nt += 1
            top.append(h)
            if len(top) == c["top_k"]: break
    # each ranking path has its own cutoff on its own scale; if a path has none, FAIL CLOSED (abstain) instead of borrowing another scale
    cut = c.get("cutoffs", {}).get(used)
    if cut is None and (used == c["cutoff"]["type"] or (used == "dense" and c["cutoff"]["type"] == "cosine")): cut = c["cutoff"]
    if used == "rerank": best = max((h["rerank"] for h in top if h["rerank"] is not None), default=-99.0)
    elif used == "bm25": best = max((h["bm25"] for h in top), default=0.0)
    else: best = max((h["dense"] for h in top), default=0.0)
    if not top: best = 0.0
    conf = None
    if cut is None:
        path.append(f"no_cutoff_for_path:{used}"); passes = False
    else:
        v = cut["value"]; passes = v is None or best >= v
        if v is not None: conf = max(0.0, min(1.0, (best - v) / max(1e-6, cut.get("hi", 1.0) - v)))
    return dict(hits=hits, top=top, best=float(best), cutoff_used=used, cutoff_value=(cut or {}).get("value"), passes_cutoff=passes, retrieval_confidence=conf,
                path=path, query_meta={k: sorted(x) for k, x in detect(p, question).items()})


def conflict_notes(p, chunks: list[dict]) -> list[dict]:
    """Code-detected version relationships between retrieved chunks (same product, different manual versions, same section)."""
    out = []
    for i, a in enumerate(chunks):
        for b in chunks[i + 1:]:
            same_text = re.sub(r"\s+", " ", a["text"]).strip().lower() == re.sub(r"\s+", " ", b["text"]).strip().lower()
            if a["product"] == b["product"] != "general" and a["type"] == b["type"] == "manual" and a["doc_id"] != b["doc_id"] and a["section"] == b["section"] and not same_text:
                new, old = (a, b) if a["date"] >= b["date"] else (b, a)
                out.append(dict(newer=new["chunk_id"], older=old["chunk_id"], linked=new["supersedes"] == old["doc_id"]))
    return out
