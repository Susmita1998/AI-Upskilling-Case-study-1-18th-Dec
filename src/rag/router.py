"""Rules-based router: free, fast, explainable. The FIRST matching rule wins.
  1 high risk  -> strong model   (firmware flashing/recovery, data loss, battery/electrical safety, security)
  2 conflict   -> strong model   (version notes, or a superseded/outdated source among the evidence)
  3 complex    -> strong model   (several sub-questions, or evidence from 3+ authoritative documents) - downgraded above the daily cost ceiling
  4 otherwise  -> fast model
"""
import json, re, time
from . import config, llm

RISK_CODES = {"E-4402", "E-5402", "E-6402", "E-7021", "E-7121", "E-8301", "E-9301", "E-3105"}   # the high-risk codes in the corpus
RISK_TEXT = [
    ("firmware flashing", r"re-?flash|recovery mode|bootloader|brick|firmware.{0,30}(update|upgrade|flash|recover)|(update|upgrade|flash).{0,30}firmware"),
    ("data loss", r"data loss|lose data|lost data|raid|degraded|rebuild|corrupt"),
    ("battery or electrical safety", r"swollen|swelling|bulg|smok|burn|fire|overheat|electric|shock|battery.{0,20}(hot|leak)"),
    ("security", r"secure boot|security|vulnerab|credential|exploit|breach|bypass"),
]
SUBQ = re.compile(r"\b(and|also|plus|as well as)\b.{0,60}\b(what|how|which|who|where|when|is|are|do|does|can|should)\b", re.I)


def spent_today(path=None) -> float:
    path = path or config.LOG_PATH
    if not path.exists(): return 0.0
    today = time.strftime("%Y-%m-%d"); tot = 0.0
    for line in path.read_text().splitlines():
        try: r = json.loads(line)
        except Exception: continue
        if r.get("ts", "").startswith(today): tot += r.get("cost", 0.0)
    return tot


def est_cost(model: str, chunks: list[dict]) -> float:
    from .chunk import ntok
    return llm.cost(model, 450 + sum(ntok(c["text"]) for c in chunks) + 120, 250)


def route(question: str, chunks: list[dict], notes: list[dict] | None = None, spent: float | None = None, force: str | None = None) -> dict:
    if force: return dict(model=force, rule="forced (experiment)", est_cost=est_cost(force, chunks), ceiling_applied=False)
    q = question.lower(); notes = notes or []
    codes = {c.upper() for c in re.findall(r"E-\d{4}", question, re.I)} | {c for ch in chunks[:2] for c in RISK_CODES if c in ch["text"]}
    hit = next((name for name, pat in RISK_TEXT if re.search(pat, q)), None)
    if codes & RISK_CODES or hit:
        why = f"risk code {sorted(codes & RISK_CODES)[0]}" if codes & RISK_CODES else hit
        return dict(model=config.STRONG_MODEL, rule="1 high-risk", reason=why, est_cost=est_cost(config.STRONG_MODEL, chunks), ceiling_applied=False)
    stale = [c["chunk_id"] for c in chunks if c["status"] in ("superseded", "outdated")]
    if notes or stale:
        return dict(model=config.STRONG_MODEL, rule="2 conflict", reason="version relation between sources" if notes else f"stale source {stale[0]}",
                    est_cost=est_cost(config.STRONG_MODEL, chunks), ceiling_applied=False)
    docs = {c["doc_id"] for c in chunks if c["type"] != "ticket"}
    if q.count("?") >= 2 or SUBQ.search(question) or len(docs) >= 3:
        why = "several sub-questions" if (q.count("?") >= 2 or SUBQ.search(question)) else f"evidence from {len(docs)} documents"
        spent = spent_today() if spent is None else spent
        if spent >= config.DAILY_COST_LIMIT_USD:
            return dict(model=config.FAST_MODEL, rule="3 complex (downgraded)", reason=f"{why}; daily ceiling ${config.DAILY_COST_LIMIT_USD:.2f} reached (spent ${spent:.2f})",
                        est_cost=est_cost(config.FAST_MODEL, chunks), ceiling_applied=True)
        return dict(model=config.STRONG_MODEL, rule="3 complex", reason=why, est_cost=est_cost(config.STRONG_MODEL, chunks), ceiling_applied=False)
    return dict(model=config.FAST_MODEL, rule="4 default", reason="no risk, conflict or complexity signal", est_cost=est_cost(config.FAST_MODEL, chunks), ceiling_applied=False)
