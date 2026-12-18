import json, shutil
import pytest
from rag import config, router, versions, retrieve as R, pipeline, faults, generate as G, access

C = lambda cid, text="x", **kw: dict(chunk_id=cid, doc_id=cid.split("#")[0], type=kw.get("type", "manual"), status=kw.get("status", "current"), text=text, product="P", version="1", date="", section="s", supersedes="", title="t")

# ---- router: first matching rule wins
def test_router_high_risk_code():
    r = router.route("E-8301 on a PG-10", [C("M#1")], spent=0); assert r["rule"] == "1 high-risk" and r["model"] == config.STRONG_MODEL
def test_router_high_risk_text():
    assert router.route("customer wants to re-flash the firmware", [C("M#1")], spent=0)["rule"] == "1 high-risk"
def test_router_conflict_notes():
    r = router.route("what is the reset time", [C("M#1")], notes=[dict(newer="a", older="b", linked=True)], spent=0); assert r["rule"] == "2 conflict"
def test_router_conflict_stale_source():
    assert router.route("what is the reset time", [C("W#1", status="outdated")], spent=0)["rule"] == "2 conflict"
def test_router_complex_two_questions():
    assert router.route("why does it drop? and which channel should I use?", [C("M#1")], spent=0)["rule"] == "3 complex"
def test_router_complex_three_authoritative_docs():
    assert router.route("simple", [C("A#1"), C("B#1"), C("D#1")], spent=0)["rule"] == "3 complex"
def test_router_tickets_do_not_count_as_documents():
    assert router.route("simple", [C("T1#0", type="ticket"), C("T2#0", type="ticket"), C("T3#0", type="ticket")], spent=0)["rule"] == "4 default"
def test_router_default_cheap_model():
    r = router.route("how do I back up the config", [C("M#1")], spent=0); assert r["rule"] == "4 default" and r["model"] == config.FAST_MODEL
def test_cost_ceiling_downgrades_complex_only(monkeypatch):
    monkeypatch.setattr(config, "DAILY_COST_LIMIT_USD", 0.5)
    r = router.route("why? and how?", [C("M#1")], spent=0.9); assert r["model"] == config.FAST_MODEL and r["ceiling_applied"] and "downgraded" in r["rule"]
    assert router.route("E-8301 swollen battery", [C("M#1")], spent=0.9)["model"] == config.STRONG_MODEL        # rule 1 never downgrades
    assert router.route("x", [C("M#1")], notes=[dict(newer="a", older="b", linked=False)], spent=0.9)["model"] == config.STRONG_MODEL   # nor rule 2

# ---- conflict notes only for real differences
def test_conflict_notes_ignore_identical_text():
    a = {**C("M-A#1", "same"), "doc_id": "M-A", "date": "2025"}; b = {**C("M-B#1", "same"), "doc_id": "M-B", "date": "2024"}
    p = type("P", (), {})(); assert R.conflict_notes(p, [a, b]) == []
    b2 = {**b, "text": "different"}; assert R.conflict_notes(p, [a, b2])[0]["newer"] == "M-A#1"

# ---- faults, fallbacks and access on every path
@pytest.fixture(scope="module")
def p2(): return versions.load("v2")

@pytest.mark.parametrize("fault", [(), ("reranker",), ("dense",), ("dense", "reranker"), ("reranker-timeout",)])
@pytest.mark.parametrize("role", ["public", "l1", "l2"])
def test_no_unauthorised_chunk_on_any_retrieval_path(p2, fault, role):
    golden = [json.loads(l) for l in open("eval/golden.jsonl")][:80:4]
    for g in golden:
        out = pipeline.answer(g["question"], role, p=p2, call_llm=False, faults=fault, no_log=True)
        for s in out["source_details"]: assert access.visible(s["access"], role), (g["id"], fault, role, s["chunk_id"])

def test_fault_paths_are_visible_in_output(p2):
    pipeline.warmup(p2)
    assert any("reranker_failed" in x for x in pipeline.answer("E-5230 on a VX-200", "l1", p=p2, call_llm=False, faults=("reranker",), no_log=True)["degraded"])
    assert any("dense_failed" in x for x in pipeline.answer("E-5230 on a VX-200", "l1", p=p2, call_llm=False, faults=("dense",), no_log=True)["degraded"])

def test_llm_all_returns_verbatim_passages_without_generated_text(p2, monkeypatch):
    monkeypatch.setattr(G.llm, "client", lambda: (_ for _ in ()).throw(AssertionError("must not be called")))
    out = pipeline.answer("E-5230 on a VX-200, what's the fix", "l1", p=p2, faults=("llm-all",), no_log=True)
    assert out["outcome"] == "extractive_fallback" and out["draft"].startswith("AI draft unavailable") and not out["claims"]
    assert all(s["text"].split("\n")[0][:30] in out["draft"] for s in out["source_details"][:3])

def test_faults_are_cleared_after_a_request(p2):
    pipeline.answer("E-5230", "l1", p=p2, call_llm=False, faults=("dense",), no_log=True); assert not faults.ACTIVE

# ---- v1 failure paths fail closed (no cutoff exists for the BM25 scale)
def test_v1_dense_fault_fails_closed():
    p1 = versions.load("v1"); out = pipeline.answer("E-5230 on a VX-200", "l1", p=p1, call_llm=False, faults=("dense",), no_log=True)
    assert out["outcome"] == "abstained_retrieval" and any(x.startswith("no_cutoff_for_path") for x in out["degraded"])

# ---- rollback
def test_rollback_writes_audit_and_switches(tmp_path, monkeypatch):
    shutil.copytree(config.PIPELINES_DIR, tmp_path / "pipelines"); monkeypatch.setattr(config, "PIPELINES_DIR", tmp_path / "pipelines"); monkeypatch.setattr(config, "AUDIT_PATH", tmp_path / "audit.jsonl")
    (tmp_path / "pipelines" / "ACTIVE").write_text("v2\n")
    rec = versions.rollback("v1", "test", "tester")
    assert versions.active_version() == "v1" and rec["from"] == "v2"
    line = json.loads((tmp_path / "audit.jsonl").read_text().splitlines()[-1]); assert line["to"] == "v1" and line["who"] == "tester" and line["reason"] == "test"
def test_rollback_refuses_tampered_target(tmp_path, monkeypatch):
    shutil.copytree(config.PIPELINES_DIR, tmp_path / "pipelines"); monkeypatch.setattr(config, "PIPELINES_DIR", tmp_path / "pipelines"); monkeypatch.setattr(config, "AUDIT_PATH", tmp_path / "audit.jsonl")
    (tmp_path / "pipelines" / "v1" / "prompt.txt").write_text("tampered")
    with pytest.raises(RuntimeError): versions.rollback("v1", "x", "t")
    assert not (tmp_path / "audit.jsonl").exists()
