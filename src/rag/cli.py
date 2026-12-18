import argparse, os, sys, time
from . import config


def doctor() -> int:
    ok = True
    def line(name, good, detail=""):
        nonlocal ok
        ok &= good
        print(f"[{'PASS' if good else 'FAIL'}] {name} {detail}")
    line("python 3.11", sys.version_info[:2] == (3, 11), sys.version.split()[0])
    from .llm import client, cost
    line("OPEN_ROUTER_APIKEY set (env or .env)", bool(os.environ.get("OPEN_ROUTER_APIKEY")), "(value not shown)")
    c = client()
    for m in (config.FAST_MODEL, config.STRONG_MODEL):
        t = time.time()
        try:
            r = c.messages.create(model=m, max_tokens=200,
                                  messages=[{"role": "user", "content": "Reply with one word: pong"}])
            usd = cost(m, r.usage.input_tokens, r.usage.output_tokens)
            line(f"live call {m}", r.stop_reason == "end_turn",
                 f"stop={r.stop_reason} {time.time()-t:.2f}s ${usd:.6f}")
        except Exception as e:
            line(f"live call {m}", False, f"{type(e).__name__}: {str(e)[:100]}")
    from sentence_transformers import SentenceTransformer, CrossEncoder
    for k, name in config.EMBED_MODELS.items():
        try:
            SentenceTransformer(name); line(f"embedding {k}", True, name)
        except Exception as e:
            line(f"embedding {k}", False, str(e)[:100])
    for k, name in config.RERANKERS.items():
        try:
            CrossEncoder(name); line(f"reranker {k}", True, name)
        except Exception as e:
            line(f"reranker {k}", False, str(e)[:100])
    print("doctor:", "ALL PASS" if ok else "FAILURES")
    return 0 if ok else 1


def profile() -> int:
    from . import profile as pr
    out = pr.run(); (config.ROOT / "results").mkdir(exist_ok=True)
    (config.ROOT / "results" / "corpus_profile.md").write_text(out); print(out); return 0


def build_cmd(a) -> int:
    from . import pipeline
    cfgs = {"v1": pipeline.V1_CFG, "v2": pipeline.V2_CFG}
    pipeline.build(a.version, cfgs[a.version], config.ROOT / "pipelines" / f"_prompt_{a.version}.txt"); return 0


def freeze_cmd(a) -> int:
    from . import versions
    import json
    upd = json.loads(a.config_json) if a.config_json else {}
    if a.cutoff is not None: upd["cutoff"] = {"value": a.cutoff}
    m = versions.freeze(a.version, **upd); print("frozen", a.version); print(m["files"]); return 0


def ask_cmd(a) -> int:
    from . import pipeline, versions
    pipeline.warmup()
    o = pipeline.answer(a.question, a.role, a.version, faults=tuple(a.fault))
    print(f"[pipeline {o['pipeline']}] role={a.role} status={o['status']} outcome={o['outcome']} confidence={o['confidence']}")
    if o["route"]: print("route:", {k: (round(v, 6) if isinstance(v, float) else v) for k, v in o["route"].items()})
    if o["degraded"]: print("DEGRADED:", o["degraded"])
    print(o["draft"])
    for c in o["conflicts"]: print("CONFLICT FLAGGED:", c["description"], c["chunk_ids"])
    print("sources:", [(s["chunk_id"], round(s["score"], 2)) for s in o["sources"]])
    print("latency_ms:", o["latency_ms"], "cost: $%.5f" % o["cost"]); return 0


def rollback_cmd(a) -> int:
    import getpass
    from . import versions
    rec = versions.rollback(a.to, a.reason, getpass.getuser())
    print(f"ACTIVE: {rec['from']} -> {rec['to']} (hashes verified; audit line written to logs/audit.jsonl)"); return 0


def status_cmd(a) -> int:
    from . import versions
    print("active pipeline:", versions.active_version())
    if config.AUDIT_PATH.exists():
        for l in config.AUDIT_PATH.read_text().splitlines()[-5:]: print("audit:", l)
    return 0


def overrides_cmd(a) -> int:
    import json
    f = config.ROOT / "logs" / "reviews.jsonl"
    if not f.exists(): print("no reviews yet"); return 0
    R = [json.loads(l) for l in f.read_text().splitlines()]; n = len(R); bad = sum(r["decision"] in ("edited", "rejected") for r in R)
    print(f"drafts reviewed: {n}; edited or rejected: {bad}; override rate (SIMULATED reviewer): {bad / n:.1%}"); return 0


def main():
    p = argparse.ArgumentParser(prog="rag")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    sub.add_parser("profile")
    b = sub.add_parser("build"); b.add_argument("version")
    f = sub.add_parser("freeze"); f.add_argument("version"); f.add_argument("--cutoff", type=float); f.add_argument("--config-json", help="JSON dict merged into config before freezing")
    q = sub.add_parser("ask"); q.add_argument("question"); q.add_argument("--role", default="l1"); q.add_argument("--version")
    q.add_argument("--fault", action="append", default=[], choices=["reranker", "reranker-timeout", "dense", "llm-primary", "llm-all"])
    rb = sub.add_parser("rollback"); rb.add_argument("--to", required=True); rb.add_argument("--reason", default="manual rollback")
    sub.add_parser("status"); sub.add_parser("overrides")
    a = p.parse_args()
    if a.cmd == "build": sys.exit(build_cmd(a))
    if a.cmd == "freeze": sys.exit(freeze_cmd(a))
    if a.cmd == "ask": sys.exit(ask_cmd(a))
    if a.cmd == "rollback": sys.exit(rollback_cmd(a))
    if a.cmd == "status": sys.exit(status_cmd(a))
    if a.cmd == "overrides": sys.exit(overrides_cmd(a))
    sys.exit({"doctor": doctor, "profile": profile}[a.cmd]())
