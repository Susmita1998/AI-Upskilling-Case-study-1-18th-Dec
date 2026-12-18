"""Consistency (Phase 7): 10 dev questions x 5 runs on the active v2. No temperature exists on 5.5 models, so we measure it.
A question is consistent if all 5 runs give the same status and the same set of cited documents."""
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from collections import Counter
from rag import pipeline, versions
ROOT = pathlib.Path(__file__).resolve().parents[1]
G = [json.loads(l) for l in open(ROOT / "eval/golden.jsonl")]
dev = [g for g in G if g["split"] == "dev"]
pick = []
for t, n in (("exact_code", 2), ("paraphrase", 2), ("multi_source", 2), ("version_conflict", 2), ("unanswerable", 1), ("restricted", 1)):
    pick += [g for g in dev if g["type"] == t][:n]
p = versions.Pipeline("v2"); out = []; cost = 0.0
for g in pick:
    runs = []
    for _ in range(5):
        o = pipeline.answer(g["question"], g["role"], p=p, log_path=ROOT / "logs/eval_consistency.jsonl"); cost += o["cost"]
        runs.append((o["status"], tuple(sorted({c["chunk_id"].split("#")[0] for c in o["claims"]}))))
    ok = len(set(runs)) == 1; out.append(dict(id=g["id"], type=g["type"], consistent=ok, status=Counter(r[0] for r in runs), n_distinct=len(set(runs))))
    print(g["id"], g["type"], "consistent" if ok else f"{len(set(runs))} variants {dict(Counter(r[0] for r in runs))}")
rate = sum(o["consistent"] for o in out) / len(out)
print(f"consistency {rate:.0%} ({sum(o['consistent'] for o in out)}/{len(out)}), cost ${cost:.3f}")
json.dump(dict(rate=rate, items=out, cost=cost), open(ROOT / "results/consistency_dev.json", "w"), indent=1, default=dict)
