"""Support Knowledge Assistant - agent-facing copilot (Streamlit). Run: uv run streamlit run app/streamlit_app.py"""
import getpass, json, sys, time
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from rag import config, faults, pipeline, versions

st.set_page_config(page_title="Support Knowledge Assistant", layout="wide")


@st.cache_resource(show_spinner="Loading models (one time)...")
def _warm():
    pipeline.warmup(); return True


_warm()
REVIEWS = ROOT / "logs" / "reviews.jsonl"

with st.sidebar:
    st.header("Session")
    role = st.selectbox("Signed-in role (simulated login)", ["l1", "l2", "public"], help="This picker SIMULATES sign-in. In production the role would come from SSO, never from the question text.")
    active = versions.active_version()
    st.metric("Active pipeline", active, help="Read on every request. Change it with: rag rollback --to v1")
    st.caption("Roll back from a terminal: `rag rollback --to v1 --reason ...`")
    with st.expander("Failure simulation (demo only)"):
        sel = st.multiselect("Inject faults", list(faults.NAMES))
    if config.AUDIT_PATH.exists():
        with st.expander("Pipeline audit log"):
            for l in config.AUDIT_PATH.read_text().splitlines()[-5:]:
                r = json.loads(l); st.caption(f"{r['ts']} {r['who']}: {r['from']} -> {r['to']} ({r['reason']})")

st.title("Support Knowledge Assistant")
st.caption("Drafts are for an agent to review. Every claim is cited; when the sources do not support an answer, the assistant says so.")
q = st.text_input("Customer question", placeholder="e.g. customer says E-4012 on their VX-100, internet keeps dropping")
if st.button("Draft answer", type="primary") and q.strip():
    with st.spinner("Searching and drafting..."):
        st.session_state["out"] = pipeline.answer(q.strip(), role, faults=tuple(sel)); st.session_state["q"] = q.strip(); st.session_state["role"] = role
        st.session_state.pop("reviewed", None)

out = st.session_state.get("out")
if out:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Pipeline", out["pipeline"]); c2.metric("Confidence", out["confidence"])
    rt = out.get("route") or {}
    c3.metric("Model", (rt.get("model_used") or rt.get("model") or "none (answered before any model call)").replace("claude-", ""))
    c4.metric("Latency", f"{out['latency_ms']['total_ms'] / 1000:.1f} s")
    if rt: st.caption(f"Router: rule **{rt['rule']}** - {rt.get('reason', '')}. Estimated cost ${rt.get('est_cost', 0):.4f}; actual ${out['cost']:.4f}.")
    if out["degraded"]: st.warning("**Degraded mode** - " + "; ".join(out["degraded"]))
    for c in out["conflicts"]: st.warning(f"**Conflict flagged:** {c['description']}  \nSources: {', '.join(c['chunk_ids'])}")
    if out["status"] == "unknown": st.info("**I don't know.** " + out["draft"].replace("I don't know. ", ""))
    elif out["status"] == "unavailable": st.error(out["draft"])
    else: st.markdown("### Draft\n" + out["draft"])
    st.markdown("### " + ("Closest sources you may see" if out["status"] == "unknown" else "Sources"))
    for s in out["source_details"]:
        with st.expander(f"[{s['chunk_id']}] {s['title']} - {s['type']}, v{s['version'] or 'n/a'}, {s['date']}, {s['status']} (score {s['score']})"):
            st.text(s["text"])
    if "reviewed" not in st.session_state:
        st.markdown("### Agent review")
        edited = st.text_area("Edit the draft if needed", value=out["draft"], height=120)
        b1, b2, b3 = st.columns(3)
        def save(decision):
            rec = dict(ts=time.strftime("%Y-%m-%dT%H:%M:%S"), request_id=out["request_id"], pipeline=out["pipeline"], role=st.session_state["role"], reviewer=getpass.getuser(),
                       decision=decision, edited_text=edited if decision == "edited" else None, simulated=True)
            REVIEWS.parent.mkdir(exist_ok=True); open(REVIEWS, "a").write(json.dumps(rec) + "\n"); st.session_state["reviewed"] = decision
        if b1.button("Accept"): save("accepted"); st.rerun()
        if b2.button("Save edited draft"): save("edited" if edited.strip() != out["draft"].strip() else "accepted"); st.rerun()
        if b3.button("Reject"): save("rejected"); st.rerun()
    else:
        st.success(f"Review recorded: {st.session_state['reviewed']}")
