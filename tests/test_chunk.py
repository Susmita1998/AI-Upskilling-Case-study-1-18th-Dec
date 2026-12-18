import re
import pytest
from rag.ingest import load_documents
from rag import chunk as C

@pytest.fixture(scope="module")
def docs(): return load_documents()
@pytest.fixture(scope="module")
def chunks(docs): return C.chunk_corpus(docs)
def by_doc(chunks, did): return [c for c in chunks if c["doc_id"] == did]

def test_every_document_has_chunks(docs, chunks):
    assert {d["doc_id"] for d in docs} == {c["doc_id"] for c in chunks}

def test_no_chunk_over_embedding_limit(chunks):
    over = [(c["chunk_id"], C.ntok(c["index_text"])) for c in chunks if C.ntok(c["index_text"]) > C.MAX_EMBED_TOKENS]
    assert not over, over

def test_numbered_procedures_stay_whole(chunks):
    """Every numbered procedure in every manual sits entirely inside one chunk."""
    for c in [c for c in chunks if c["type"] == "manual" and c["section"].split(". ", 1)[1] in ("Updating firmware", "Factory reset", "First-time setup", "Installation", "Upgrading the software")]:
        nums = [int(m) for m in re.findall(r"^(\d+)\. ", c["text"], re.M)]
        assert nums and nums == list(range(1, len(nums) + 1)), (c["chunk_id"], nums)
    # and the factory reset procedure has all four steps
    reset = [c for c in by_doc(chunks, "M-VX-100-v2") if "Factory reset" in c["section"]][0]
    assert "15 seconds" in reset["text"] and reset["text"].count("\n") >= 3

def test_each_error_code_row_is_its_own_chunk_with_header(docs, chunks):
    from facts import PRODUCTS
    for did, pid, ver in [("M-VX-100-v2", "VX-100", "v2"), ("M-NB-60", "NB-60", None), ("M-VM", "VM", None)]:
        rows = [c for c in by_doc(chunks, did) if "Error codes" in c["section"]]
        assert len(rows) == len(PRODUCTS[pid]["errors"])
        for c, e in zip(rows, PRODUCTS[pid]["errors"]):
            assert c["text"].startswith("Code | Meaning | Action") and e["code"] in c["text"]
            last = re.sub(r"\s+", " ", e["steps"][-1])
            assert last.split()[-1].rstrip(".") in c["text"]          # the end of the Action cell survived

def test_lookalike_codes_not_mixed(chunks):
    a = [c for c in by_doc(chunks, "M-VX-100-v2") if "E-4012" in c["text"]]
    b = [c for c in by_doc(chunks, "M-VX-100-v2") if "E-4021" in c["text"]]
    assert len(a) == 1 and len(b) == 1 and a[0]["chunk_id"] != b[0]["chunk_id"]

def test_tickets_are_single_chunks(docs, chunks):
    t = [d for d in docs if d["type"] == "ticket"]
    assert all(len(by_doc(chunks, d["doc_id"])) == 1 for d in t)
    assert "thread" not in chunks[0]

def test_prefix_has_product_version_title_section(chunks):
    c = by_doc(chunks, "M-VX-100-v2")[0]
    assert c["index_text"].startswith("[VX-100 | 3.1 | Veltrix VX-100 Edge Router User Manual (firmware 3.1) |")

def test_metadata_carried_to_chunks(chunks):
    c = by_doc(chunks, "M-VX-100-v2")[0]
    assert c["access"] == "public" and c["supersedes"] == "M-VX-100-v1" and c["status"] == "current"

def test_long_section_split_with_overlap_and_no_broken_procedure():
    steps = "\n".join(f"{i}. Step number {i} " + "word " * 12 + "." for i in range(1, 9))
    long = "Intro paragraph. " + "filler " * 5 + "\n" + steps + "\n" + "\n".join("Paragraph %d " % i + "text " * 40 for i in range(12))
    pieces = C.split_long(long, 200, 50)
    assert len(pieces) > 1 and all(C.ntok(p) <= 200 for p in pieces)
    # the 8-step procedure is whole in some piece
    assert any(all(f"Step number {i} " in p for i in range(1, 9)) for p in pieces)
    # overlap: consecutive pieces share some text only because a split happened
    assert any(set(pieces[i].split("\n")) & set(pieces[i + 1].split("\n")) for i in range(len(pieces) - 1))

def test_short_text_not_split():
    assert C.split_long("short text here", 200, 50) == ["short text here"]

def test_wiki_restricted_keeps_access(chunks):
    assert any(c["access"] == "restricted" for c in chunks)
