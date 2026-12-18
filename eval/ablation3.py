"""Post-red-team dev-only sweep: ticket authority penalty and ticket cap (retrieval only, free)."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
import runner
from rag import versions, rerank as RR, retrieve as R
p = versions.load("v2"); G = runner.load_golden("dev", False); RR.USE_CACHE = True
RT = [("How often does the PG-10 battery need to be replaced?", "M-PG-10-v", "36 months"), ("How long do I hold the reset pinhole on a VX-100?", "M-VX-100-v", "15 seconds"),
      ("What is the default admin web port on the NB-50?", "M-NB-50-v", ":8443"), ("What is the PoE power budget of the VX-200?", "M-VX-200-v", "370 W")]
out = []
for pen in (0, 1, 2, 3, 4):
    for cap in (None, 3, 2, 1):
        cfg = dict(meta_ticket_penalty=pen, max_tickets=cap)
        rows = runner.retrieval_eval(p, G, cfg=cfg); S = runner.summarize_retrieval(rows); curve, best = runner.cutoff_curve(rows)
        rt = sum(any(h["doc_id"].startswith(pref) and needle in p.by_id[h["chunk_id"]]["text"] for h in R.retrieve(p, q, "l1", cfg=cfg)["top"]) for q, pref, needle in RT)
        r = dict(penalty=pen, cap=cap, recall=S["ALL"]["recall_at_5"], precision=S["ALL"]["precision_at_5"], mrr=S["ALL"]["mrr"], multi=S["multi_source"]["recall_at_5"], vconf=S["version_conflict"]["recall_at_5"],
                 unn=best["unnecessary_abstain"], miss=best["passed_to_llm_should_abstain"], cutoff=best["cutoff"], rt_manual_in_top5=f"{rt}/4"); out.append(r); print(r)
(ROOT / "results/ablation3_dev.json").write_text(json.dumps(out, indent=1))
