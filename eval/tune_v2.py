"""Choose v2's cutoffs on DEV: one per ranking path (rerank / fused / bm25), then print the JSON to freeze with."""
import json, sys, statistics as st
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
import runner
from rag import versions, rerank as RR
RR.USE_CACHE = True
p = versions.Pipeline("v2", allow_draft=True); G = runner.load_golden("dev", False)
paths = {"rerank": {}, "fused": dict(rerank=None), "bm25": dict(search="bm25", rerank=None)}
res = {}
for name, ov in paths.items():
    rows = runner.retrieval_eval(p, G, cfg=ov); curve, best = runner.cutoff_curve(rows)
    ans = sorted(r["best"] for r in rows if r["answerable"])
    res[name] = dict(type=name, value=best["cutoff"], hi=round(ans[int(.9 * (len(ans) - 1))], 3) if name != "fused" else 1.0,
                     dev_unnecessary=f'{best["unnecessary_abstain"]}/{len(ans)}', dev_missed=f'{best["passed_to_llm_should_abstain"]}/{sum(not r["answerable"] for r in rows)}')
    print(name, res[name])
cfg = {"cutoff": {k: res["rerank"][k] for k in ("type", "value", "hi")}, "cutoffs": {n: {k: v[k] for k in ("type", "value", "hi")} for n, v in res.items()}}
Path(ROOT / "results/v2_cutoffs_dev.json").write_text(json.dumps(res, indent=1)); print(json.dumps(cfg))
