"""Second dev-only sweep: general-policy lane, rerank_n and candidates (retrieval only, free)."""
import json, sys, time, statistics as st
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
import runner
from rag import versions, rerank as RR, retrieve as R
p = versions.Pipeline("v1"); G = runner.load_golden("dev", False); RR.USE_CACHE = True
CH = dict(candidates=30, top_k=5, rrf_k=60, rerank_n=20, embed_model="bge-small", search="hybrid", rerank="minilm", metadata="product_version",
          meta_product_penalty=4, meta_version_penalty=2, meta_stale_penalty=0)
def run(name, **ov):
    cfg = {**CH, **ov}; rows = runner.retrieval_eval(p, G, k=cfg["top_k"], cfg=cfg); S = runner.summarize_retrieval(rows); s = S["ALL"]; curve, best = runner.cutoff_curve(rows)
    return dict(name=name, cfg=ov, recall=s["recall_at_5"], precision=s["precision_at_5"], mrr=s["mrr"], multi=S["multi_source"]["recall_at_5"], unn=best["unnecessary_abstain"], miss=best["passed_to_llm_should_abstain"], cutoff=best["cutoff"])
out = []
for rn in (10, 20):
    for cand in (20, 30):
        out.append(run(f"rerank_n={rn} candidates={cand}", rerank_n=rn, candidates=cand))
for lane in (0, 1, 2):
    for th in (-2.0, 0.0, 2.0, 4.0):
        if lane == 0 and th != 0.0: continue
        out.append(run(f"rerank_n=10 lane={lane} thr={th}", rerank_n=10, candidates=20, general_lane=lane, lane_threshold=th))
RR.USE_CACHE = False
for name, ov in [("rerank_n=10 no lane", dict(rerank_n=10, candidates=20)), ("rerank_n=10 lane=1", dict(rerank_n=10, candidates=20, general_lane=1))]:
    ts = []
    for _ in range(2):
        for g in G[:25]:
            t0 = time.perf_counter(); R.retrieve(p, g["question"], g["role"], cfg={**CH, **ov}); ts.append((time.perf_counter() - t0) * 1000)
    ts.sort(); out.append(dict(name="latency " + name, p50=round(st.median(ts)), p95=round(ts[int(.95 * (len(ts) - 1))])))
(ROOT / "results/ablation2_dev.json").write_text(json.dumps(out, indent=1))
for r in out: print(r["name"], {k: v for k, v in r.items() if k not in ("name", "cfg")})
