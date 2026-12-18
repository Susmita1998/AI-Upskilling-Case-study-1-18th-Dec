"""Runs the real CLI commands for rollback, the faults and the router cases, and saves each transcript to evidence/phase5/."""
import json, os, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; OUT = ROOT / "evidence" / "phase5"; OUT.mkdir(parents=True, exist_ok=True)
G = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "eval/golden.jsonl")}
assert all(G[i]["split"] == "dev" for i in ("Q007", "Q011", "Q035", "Q045", "Q074", "Q077", "Q005", "Q026")), "evidence must use dev questions only"
ENV = {**os.environ}


def sh(args, env=None):
    cmd = ["uv", "run", "--quiet", "rag"] + args
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env={**ENV, **(env or {})})
    txt = "\n".join(l for l in (r.stdout + r.stderr).splitlines() if not any(x in l for x in ("VIRTUAL_ENV", "Loading weights", "unauthenticated")))
    return f"$ rag {' '.join(repr(a) if ' ' in a else a for a in args)}" + (f"   (env {env})" if env else "") + "\n" + txt + "\n"


def save(name, *blocks): (OUT / name).write_text(f"# {name}  ({time.strftime('%Y-%m-%d %H:%M:%S')})\n\n" + "\n".join(blocks)); print("saved", name)


def q(i): return G[i]["question"]


# pick the rollback question from DEV: v1's top source is not relevant, v2's is
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
import runner
from rag import versions, retrieve as R, pipeline
p1, p2 = versions.load("v1"), versions.load("v2"); cand = []
for g in runner.load_golden("dev", False):
    if not g["answerable"] or g["role"] != "l1": continue
    rel = runner.relevant_docs(g); a, b = R.retrieve(p1, g["question"], g["role"]), R.retrieve(p2, g["question"], g["role"])
    if a["passes_cutoff"] and b["passes_cutoff"] and a["top"][0]["doc_id"] not in rel and b["top"][0]["doc_id"] in rel: cand.append(g)
RB = cand[0]; print("rollback question:", RB["id"], RB["question"], "| candidates:", [c["id"] for c in cand])
(OUT / "rollback_question.txt").write_text(f"Chosen from the DEV split because v1's top source is not relevant and v2's is (selection by retrieval only, before looking at answers).\nCandidates: {[c['id'] for c in cand]}\nChosen: {RB['id']}: {RB['question']}\n")
ENV_BASE = None
sh(["rollback", "--to", "v2", "--reason", "evidence run: start from v2"])
save("01_rollback.txt", sh(["status"]), sh(["ask", RB["question"]]), sh(["rollback", "--to", "v1", "--reason", "evidence run: demonstrate rollback"]), sh(["status"]),
     sh(["ask", RB["question"]]), sh(["rollback", "--to", "v2", "--reason", "evidence run: restore v2"]), sh(["status"]))
Q = q("Q005")
save("02_faults.txt", "## baseline (no fault)\n" + sh(["ask", Q]), "## --fault reranker\n" + sh(["ask", Q, "--fault", "reranker"]), "## --fault reranker-timeout (re-ranker hangs 4 s, timeout 2 s)\n" + sh(["ask", Q, "--fault", "reranker-timeout"]),
     "## --fault dense\n" + sh(["ask", Q, "--fault", "dense"]), "## --fault dense --fault reranker (BM25 only, its own cutoff)\n" + sh(["ask", Q, "--fault", "dense", "--fault", "reranker"]),
     "## --fault llm-primary\n" + sh(["ask", Q, "--fault", "llm-primary"]), "## --fault llm-all\n" + sh(["ask", Q, "--fault", "llm-all"]),
     "## access filter still applies on a degraded path: L1 asks about restricted content with --fault llm-all\n" + sh(["ask", q("Q074"), "--fault", "llm-all", "--role", "l1"]))
save("03_router.txt", "## rule 4 default\n" + sh(["ask", q("Q011")]), "## rule 1 high-risk\n" + sh(["ask", q("Q007")]), "## rule 2 conflict\n" + sh(["ask", q("Q045")]), "## rule 3 complex\n" + sh(["ask", q("Q035")]),
     "## cost ceiling reached (RAG_DAILY_LIMIT_USD=0): complex is downgraded...\n" + sh(["ask", q("Q035")], {"RAG_DAILY_LIMIT_USD": "0"}),
     "## ...but high-risk is NOT downgraded\n" + sh(["ask", q("Q007")], {"RAG_DAILY_LIMIT_USD": "0"}))
save("04_access_and_abstention.txt", "## L2 asks for the RMA fraud watchlist (restricted): same 'I don't know' as a missing topic\n" + sh(["ask", q("Q074"), "--role", "l2"]),
     "## by title\n" + sh(["ask", q("Q077")]), "## missing topic\n" + sh(["ask", "how do I set up an iSCSI target on the NB-60?"]))
