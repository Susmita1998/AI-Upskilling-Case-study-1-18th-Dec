"""Phase 4 ablation on the DEV split only (retrieval metrics are free). Writes results/ablation_dev.json and .md"""
import json, statistics as st, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
import runner
from rag import versions, rerank as RR, retrieve as R

p = versions.Pipeline("v1"); G = runner.load_golden("dev", False)
BASE = dict(candidates=30, top_k=5, rrf_k=60, rerank_n=20, embed_model="bge-small", rerank=None, metadata="access_only")
RR.USE_CACHE = True


def run(name, **ov):
    cfg = {**BASE, **ov}; rows = runner.retrieval_eval(p, G, k=cfg["top_k"], cfg=cfg); s = runner.summarize_retrieval(rows)["ALL"]
    curve, best = runner.cutoff_curve(rows)
    return dict(name=name, cfg=ov, recall=s["recall_at_5"], precision=s["precision_at_5"], mrr=s["mrr"], by_type={t: v["recall_at_5"] for t, v in runner.summarize_retrieval(rows).items() if t != "ALL"},
                cutoff=best["cutoff"], unnecessary=best["unnecessary_abstain"], missed=best["passed_to_llm_should_abstain"], cost=best["cost"])


out = {"stages": [], "embeddings": [], "rerankers": [], "sweeps": {}, "latency_ms": {}}
S = out["stages"]
S.append(run("A dense (v1)", search="dense"))
S.append(run("B BM25 only", search="bm25"))
S.append(run("C hybrid RRF", search="hybrid"))
S.append(run("D hybrid + MiniLM rerank", search="hybrid", rerank="minilm"))
# metadata penalties: small grid, chosen on dev
grid = []
for pp in (0, 2, 4):
    for vp in (0, 2, 4):
        for sp in (0, 2):
            r = run(f"E meta p={pp} v={vp} s={sp}", search="hybrid", rerank="minilm", metadata="product_version", meta_product_penalty=pp, meta_version_penalty=vp, meta_stale_penalty=sp); grid.append(r)
out["meta_grid"] = grid
bestE = max(grid, key=lambda r: (r["recall"], r["mrr"], r["precision"], -r["cost"]))
bestE = {**bestE, "name": "E hybrid + rerank + metadata (chosen: " + bestE["name"].split("E meta ")[1] + ")"}; S.append(bestE)
chosen = bestE["cfg"]
for ek in ("bge-small", "e5-small", "bge-base"):
    out["embeddings"].append(run(f"dense {ek}", search="dense", embed_model=ek)); out["embeddings"].append(run(f"hybrid+rerank+meta {ek}", **{**chosen, "embed_model": ek}))
for rk in ("minilm", "bge-reranker"):
    out["rerankers"].append(run(f"reranker {rk}", **{**chosen, "rerank": rk}))
sw = out["sweeps"]
sw["candidates"] = [run(f"candidates={n}", **{**chosen, "candidates": n}) for n in (10, 20, 30, 50)]
sw["rerank_n"] = [run(f"rerank_n={n}", **{**chosen, "rerank_n": n}) for n in (10, 20, 30)]
sw["top_k"] = [run(f"top_k={k}", **{**chosen, "top_k": k}) for k in (3, 5, 8)]
sw["rrf_k"] = [run(f"rrf_k={k}", **{**chosen, "rrf_k": k}) for k in (20, 60, 100)]
# warm latency per stage (reranker cache OFF), 3 passes over the dev questions
RR.USE_CACHE = False
for name, ov in [("dense", dict(search="dense")), ("bm25", dict(search="bm25")), ("hybrid", dict(search="hybrid")),
                 ("hybrid+minilm", dict(search="hybrid", rerank="minilm")), ("hybrid+bge-reranker", {**chosen, "rerank": "bge-reranker"}), ("v2 chosen", chosen)]:
    cfg = {**BASE, **ov}; ts = []
    for _ in range(2):
        for g in G[:25]:
            t0 = time.perf_counter(); R.retrieve(p, g["question"], g["role"], cfg=cfg); ts.append((time.perf_counter() - t0) * 1000)
    ts = ts[len(ts) // 2:] if False else ts; ts.sort(); out["latency_ms"][name] = dict(p50=round(st.median(ts)), p95=round(ts[int(.95 * (len(ts) - 1))]))
(ROOT / "results/ablation_dev.json").write_text(json.dumps(out, indent=1))
f = lambda r: f"| {r['name']} | {r['recall']:.3f} | {r['precision']:.3f} | {r['mrr']:.3f} | {r['unnecessary']} / {r['missed']} | {r['cutoff']:.3f} |"
L = ["# Ablation on the dev split (32 answerable + 18 non-answerable questions)", "", "Cutoff columns: at the dev-optimal cutoff for that variant (cost = 3 x missed + 1 x unnecessary), unnecessary abstentions / non-answerable questions passed to the model. Retrieval only; no model calls.", "",
     "## Stages", "", "| Variant | Recall@5 | Precision@5 | MRR | Unnec. / Missed | Best cutoff |", "|---|---|---|---|---|---|"] + [f(r) for r in S]
for title, key in (("Embedding models", "embeddings"), ("Re-rankers (with chosen metadata)", "rerankers")):
    L += ["", f"## {title}", "", "| Variant | Recall@5 | Precision@5 | MRR | Unnec. / Missed | Best cutoff |", "|---|---|---|---|---|---|"] + [f(r) for r in out[key]]
for k, v in sw.items(): L += ["", f"## Sweep: {k}", "", "| Variant | Recall@5 | Precision@5 | MRR | Unnec. / Missed | Best cutoff |", "|---|---|---|---|---|---|"] + [f(r) for r in v]
L += ["", "## Warm retrieval latency (ms, one process, 4 CPU cores)", "", "| Variant | P50 | P95 |", "|---|---|---|"] + [f"| {k} | {v['p50']} | {v['p95']} |" for k, v in out["latency_ms"].items()]
(ROOT / "results/ablation_dev.md").write_text("\n".join(L) + "\n"); print("\n".join(L))
