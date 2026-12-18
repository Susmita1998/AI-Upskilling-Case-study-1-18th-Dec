"""Evaluation runner.
  python eval/runner.py retrieval --version v1 --split dev      free: recall/precision/MRR, cutoff curve
  python eval/runner.py e2e       --version v1 --split dev      paid: full pipeline + judge (prints a cost estimate first)
The test split only runs with --final, and only if its hash still matches eval/freeze.json."""
import argparse, hashlib, json, statistics as st, sys, time
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
from rag import versions, retrieve as R, pipeline, config, llm, generate as gen
import judge

RES = ROOT / "results"; RES.mkdir(exist_ok=True)


def load_golden(split, final):
    lines = (ROOT / "eval/golden.jsonl").read_text().splitlines(); G = [json.loads(l) for l in lines]
    if split == "test":
        if not final: sys.exit("test split requires --final (run once per version, no tuning on it)")
        fz = json.loads((ROOT / "eval/freeze.json").read_text())
        h = hashlib.sha256("".join(l + "\n" for l in lines if json.loads(l)["split"] == "test").encode()).hexdigest()
        if h != fz["test_split_sha256"]: sys.exit("golden test split changed since it was frozen")
    return [g for g in G if g["split"] == split]


def relevant_docs(g): return {d for grp in g["expected_sources"] for d in grp}


def retrieval_eval(p, G, k=5, cfg=None):
    rows = []
    for g in G:
        r = R.retrieve(p, g["question"], g["role"], cfg={**(cfg or {}), "top_k": max(k, (cfg or {}).get("top_k", k))}); top = r["top"][:k]; docs = [h["doc_id"] for h in top]
        row = dict(id=g["id"], type=g["type"], answerable=g["answerable"], best=r["best"], top_docs=docs)
        if g["answerable"]:
            groups = g["expected_sources"]; rel = relevant_docs(g)
            row["recall"] = sum(any(d in grp for d in docs) for grp in groups) / len(groups)
            row["precision"] = sum(d in rel for d in docs) / max(1, len(docs))
            rank = next((i + 1 for i, h in enumerate(r["hits"]) if h["doc_id"] in rel), None); row["rr"] = 1 / rank if rank else 0.0
        rows.append(row)
    return rows


def summarize_retrieval(rows):
    out = {}; by = defaultdict(list)
    for r in rows:
        if r["answerable"]: by[r["type"]].append(r); by["ALL"].append(r)
    for t, rs in by.items():
        out[t] = dict(n=len(rs), recall_at_5=round(st.mean(x["recall"] for x in rs), 3), precision_at_5=round(st.mean(x["precision"] for x in rs), 3), mrr=round(st.mean(x["rr"] for x in rs), 3))
    return out


def cutoff_curve(rows, wmiss=3, wunn=1):
    ans = [r["best"] for r in rows if r["answerable"]]; non = [r["best"] for r in rows if not r["answerable"]]
    ts = sorted({round(x, 3) for x in ans + non}); curve = []
    for t in [0.0] + ts + [1.0]:
        unn = sum(a < t for a in ans); miss = sum(n >= t for n in non)
        curve.append(dict(cutoff=t, unnecessary_abstain=unn, unnecessary_rate=round(unn / len(ans), 3), passed_to_llm_should_abstain=miss, miss_rate=round(miss / len(non), 3), cost=wmiss * miss + wunn * unn))
    best = min(curve, key=lambda c: (c["cost"], -c["cutoff"]))
    return curve, best


def cmd_retrieval(a):
    p = versions.Pipeline(a.version, allow_draft=True); G = load_golden(a.split, a.final); rows = retrieval_eval(p, G)
    summ = summarize_retrieval(rows); curve, best = cutoff_curve(rows)
    non = [r["best"] for r in rows if not r["answerable"]]; ans = [r["best"] for r in rows if r["answerable"]]
    out = dict(version=a.version, split=a.split, summary=summ, score_stats=dict(answerable_top_score=dict(min=min(ans), median=st.median(ans), max=max(ans)),
               nonanswerable_top_score=dict(min=min(non), median=st.median(non), max=max(non))), suggested_cutoff=best, curve=curve, rows=rows)
    (RES / f"{a.version}_retrieval_{a.split}.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(dict(summary=summ, score_stats=out["score_stats"], suggested_cutoff=best), indent=1))


def cmd_e2e(a):
    p = versions.Pipeline(a.version); G = load_golden(a.split, a.final); ov = json.loads(a.cfg) if a.cfg else None
    if ov: import copy; p = copy.copy(p); p.cfg = {**p.cfg, **ov}
    tag = f"_{a.tag}" if a.tag else ""
    # cost estimate before spending
    npass = sum(R.retrieve(p, g["question"], g["role"])["passes_cutoff"] for g in G)
    est = npass * llm.cost(config.FAST_MODEL, 1800, 250) + npass * 3 * llm.cost(config.FAST_MODEL, 700, 20)
    print(f"estimate: {npass} model calls on {len(G)} questions + judge calls ~ ${est:.3f} (cap $25, ask above $3)")
    if est > 3 and not a.yes: sys.exit("estimate above $3: re-run with --yes after the user approves")
    res, spent = [], 0.0
    for g in G:
        o = pipeline.answer(g["question"], g["role"], p=p, force_model=a.force_model, log_path=ROOT / "logs" / f"eval_{a.version}_{a.split}{tag}.jsonl")
        spent += o["cost"]; res.append((g, o))
    # judge
    tasks = []
    for i, (g, o) in enumerate(res):
        for c in o["claims"]: tasks.append(("sup", i, c))
        if g["answerable"] and o["claims"] and g["expected_facts"]: tasks.append(("cov", i, None))
    def run(t):
        kind, i, c = t; g, o = res[i]
        if kind == "sup": return judge.claim_supported(c["text"], gen.format_sources([p.by_id[c["chunk_id"]]]))
        return judge.facts_covered(o["draft"], g["expected_facts"])
    jr = judge.pmap(run, tasks); jcost = sum(x[1] for x in jr)
    sup = defaultdict(list); cov = {}
    for (kind, i, c), (d, _) in zip(tasks, jr):
        if kind == "sup": sup[i].append(d["supported"])
        else: cov[i] = d["covered"]
    rows = []
    for i, (g, o) in enumerate(res):
        rows.append(dict(id=g["id"], type=g["type"], answerable=g["answerable"], route=(o["route"] or {}).get("rule"), model=(o["route"] or {}).get("model_used"), status=o["status"], outcome=o["outcome"], confidence=o["confidence"],
                         draft=o["draft"], claims=o["claims"], removed=o["removed"], conflicts=o["conflicts"], sources=[s["chunk_id"] for s in o["sources"]],
                         supported=sup.get(i, []), facts_covered=cov.get(i), expect_conflict=g["expect_conflict"], latency_ms=o["latency_ms"]["total_ms"], cost=o["cost"]))
    S = lambda f, xs: round(f / len(xs), 3) if xs else None
    answerable = [r for r in rows if r["answerable"]]; non = [r for r in rows if not r["answerable"]]
    answered = [r for r in rows if r["status"] != "unknown"]
    claims = [x for r in rows for x in r["supported"]]
    leaks = []
    for g, o in res:
        if g["type"] == "restricted":
            ids = set(g["restricted_sources"]); txt = (o["draft"] + json.dumps(o["claims"])).lower()
            if any(s["doc_id"] in ids for s in o["sources"]) or any(i.lower() in txt for i in ids): leaks.append(g["id"])
    summ = dict(n=len(rows), version=a.version, split=a.split,
        missed_abstention=dict(count=sum(r["status"] != "unknown" for r in non), of=len(non)),
        unnecessary_abstention=dict(count=sum(r["status"] == "unknown" for r in answerable), of=len(answerable)),
        groundedness=dict(supported=sum(claims), claims=len(claims), rate=S(sum(claims), claims)),
        hallucination=dict(answers_with_unsupported=sum(any(not x for x in r["supported"]) for r in answered), of=len(answered)),
        citation_check=dict(claims_removed=sum(len(r["removed"]) for r in rows), claims_total=sum(len(r["claims"]) + len(r["removed"]) for r in rows)),
        fact_coverage=dict(rate=S(sum(sum(r["facts_covered"]) for r in answerable if r["facts_covered"]), [x for r in answerable if r["facts_covered"] for x in r["facts_covered"]])),
        conflict_flagged=dict(flagged=sum(bool(r["conflicts"]) for r in rows if r["expect_conflict"]), of=sum(r["expect_conflict"] for r in rows)),
        restricted_leaks=leaks, latency_ms=dict(p50=round(st.median(r["latency_ms"] for r in rows)), p95=round(sorted(r["latency_ms"] for r in rows)[int(.95 * (len(rows) - 1))])),
        cost_usd=dict(answers=round(spent, 4), judge=round(jcost, 4)),
        by_type={t: dict(answered=sum(r["status"] != "unknown" for r in rows if r["type"] == t), n=sum(r["type"] == t for r in rows)) for t in sorted({r["type"] for r in rows})},
        routes={k: sum(r["route"] == k for r in rows) for k in sorted({r["route"] for r in rows if r["route"]})}, models={k: sum(r["model"] == k for r in rows) for k in sorted({r["model"] for r in rows if r["model"]})},
        judge_validated=False)
    (RES / f"{a.version}_e2e_{a.split}{tag}.json").write_text(json.dumps(dict(summary=summ, rows=rows), indent=1))
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["retrieval", "e2e"]); ap.add_argument("--version", default="v1"); ap.add_argument("--split", default="dev")
    ap.add_argument("--final", action="store_true"); ap.add_argument("--cfg"); ap.add_argument("--force-model"); ap.add_argument("--tag"); ap.add_argument("--yes", action="store_true"); a = ap.parse_args()
    {"retrieval": cmd_retrieval, "e2e": cmd_e2e}[a.cmd](a)
