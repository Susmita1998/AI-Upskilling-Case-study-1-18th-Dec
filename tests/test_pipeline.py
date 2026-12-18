import json, pytest
from rag import generate as G, retrieve as R, versions, access
from rag.chunk import chunk_corpus

@pytest.fixture(scope="module")
def p(): return versions.Pipeline("v1")

CH = [dict(chunk_id="A#0", text="Hold the RESET button for 15 seconds.", type="manual", product="X", version="1", date="", status="current"),
      dict(chunk_id="B#0", text="Reset takes 10 seconds on firmware 2.4.", type="manual", product="X", version="0", date="", status="superseded")]

def test_citation_valid_claim_kept():
    d = dict(status="answered", claims=[dict(text="t", chunk_id="A#0", quote="hold the reset button for 15 seconds")], conflicts=[])
    assert G.check_citations(d, CH)["status"] == "answered"

def test_citation_invented_quote_removed_then_unknown():
    d = dict(status="answered", claims=[dict(text="t", chunk_id="A#0", quote="Hold RESET for 30 seconds please")], conflicts=[])
    r = G.check_citations(d, CH); assert r["status"] == "unknown" and r["removed"] and not r["claims"]

def test_citation_chunk_not_in_context_removed():
    d = dict(status="answered", claims=[dict(text="t", chunk_id="Z#9", quote="Hold the RESET button")], conflicts=[])
    assert G.check_citations(d, CH)["status"] == "unknown"

def test_citation_quote_must_be_in_the_cited_chunk_not_another():
    d = dict(status="answered", claims=[dict(text="t", chunk_id="A#0", quote="Reset takes 10 seconds on firmware 2.4")], conflicts=[])
    assert G.check_citations(d, CH)["status"] == "unknown"

def test_partial_when_some_removed():
    d = dict(status="answered", claims=[dict(text="a", chunk_id="A#0", quote="Hold the RESET button for 15 seconds"), dict(text="b", chunk_id="A#0", quote="a made up sentence here")], conflicts=[])
    r = G.check_citations(d, CH); assert r["status"] == "partial" and len(r["claims"]) == 1

def test_short_quote_rejected():
    d = dict(status="answered", claims=[dict(text="t", chunk_id="A#0", quote="Hold")], conflicts=[])
    assert G.check_citations(d, CH)["status"] == "unknown"

def test_access_filter_never_returns_unauthorised_chunks(p):
    golden = [json.loads(l) for l in open("eval/golden.jsonl")]
    for g in golden:
        for role in ("public", "l1", "l2"):
            r = R.retrieve(p, g["question"], role)
            for h in r["hits"]:
                assert access.visible(p.by_id[h["chunk_id"]]["access"], role), (g["id"], role, h)

def test_role_hierarchy():
    assert access.visible("public", "l1") and access.visible("l2", "l2") and not access.visible("l2", "l1")
    assert not any(access.visible("restricted", r) for r in ("public", "l1", "l2"))

def test_frozen_pipeline_detects_tampering(tmp_path, monkeypatch):
    import shutil
    from rag import config
    shutil.copytree(versions.pdir("v1"), tmp_path / "v1"); monkeypatch.setattr(config, "PIPELINES_DIR", tmp_path)
    versions.Pipeline("v1")                      # intact: loads
    (tmp_path / "v1" / "prompt.txt").write_text("tampered")
    with pytest.raises(RuntimeError): versions.Pipeline("v1")
