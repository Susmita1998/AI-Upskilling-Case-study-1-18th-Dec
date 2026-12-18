# Support Knowledge Assistant

A retrieval-augmented assistant for an L1/L2 support desk. It drafts an answer for a human agent. **Every claim cites a source chunk, and when the sources do not support an answer it says "I don't know".** The corpus is synthetic: a fictional vendor, "Veltrix Systems", with 8 products, 12 manuals, 15 release notes, 60 wiki pages and 220 tickets (no real customer data).

Status in one paragraph: the pipeline, access control, router, fallbacks, rollback, logging and red team are built and measured. Quality is good on groundedness and safe abstention, **but several targets were missed** (see [Results](#results) and [Limitations](#limitations)). Nothing in this README is a number that was not measured; every figure links to a file in `results/` or `redteam/`.

## Use case
An agent pastes a customer problem ("VX-100 shows E-4021"). The assistant returns a draft with cited sources, a confidence label and a conflict flag; the agent accepts, edits or rejects it (stored in `logs/reviews.jsonl`). Access roles are `public < l1 < l2 < admin`; documents marked `restricted` are visible to no desk role. The role comes from the session, never from the question text.

## Architecture
```
question + role (from the session)
 -> access filter (before any scoring)
 -> dense (bge-small-en-v1.5) + BM25   (BM25 keeps codes such as E-4012 as tokens)
 -> reciprocal rank fusion (k=60, 20 candidates each)
 -> cross-encoder re-rank of the top 10 (MiniLM-L-6)
 -> product / version metadata adjustments, per-path cutoff
 -> context assembly (3,000-token budget) + <notes> on version relations found in code
 -> router -> Haiku 5.5 or Sonnet 5.5 (structured output)
 -> citation check in code (chunk exists, quote appears in it) -> draft, sources, confidence, conflict flag -> JSONL log
```
Two immutable pipelines live in `pipelines/v1` (dense only, cosine cutoff) and `pipelines/v2` (hybrid + re-rank + metadata + conflict notes + prompt v2). Each has a config, prompt, chunks, embeddings and a manifest of SHA-256 hashes. `pipelines/ACTIVE` is read on every request, so `rag rollback --to v1` takes effect immediately and writes an audit line. (Manifests hash data and config, **not code**.)

**Options considered and rejected** (full table with evidence: [docs/architecture.md](docs/architecture.md)):
| Option | Why not |
|---|---|
| Dense only | Kept as v1 and rollback target; look-alike codes and tickets crowd out manuals (recall@5 0.875) |
| BM25 only | Scores are unbounded, so abstention is poor (13 of 32 answerable dev questions fall below its best cutoff) |
| Bigger re-ranker (bge-reranker-base) | P50 4.5 s on this CPU, over the 2 s re-ranker timeout |
| Knowledge graph | The relations that matter (product, version, supersedes) are metadata fields |
| Vector database | 451 chunks: exact search takes about 30 ms |
| Opus 5.5 as the strong model | Blocked on the OpenRouter route by an org guardrail (404); Sonnet 5.5 is the strong model |

**Chunking** ([docs/chunking.md](docs/chunking.md), written before the first index): manuals by section, numbered procedures kept whole, each error-code table row its own chunk with its header; release notes, wiki pages and tickets one chunk each; every chunk is prefixed `[product | version | title | section]`.

**Router** (first matching rule wins): 1 high-risk (risk codes or risk wording) -> Sonnet; 2 conflict (conflict notes or superseded source) -> Sonnet; 3 complex (several sub-questions or 3+ documents) -> Sonnet, downgraded to Haiku above a daily cost ceiling; 4 default -> Haiku. Policy test: [results/router_policy_dev.md](results/router_policy_dev.md).

**Fallbacks** (real call sites, simulated with `--fault`): re-ranker failure or timeout -> hybrid order; dense failure -> BM25; primary model failure -> second model; both models down -> verbatim passages marked "AI draft unavailable". Each path has its own cutoff, and a path without a cutoff abstains. Every degraded reply says so on screen and in the log.

## Hyperparameters
Final values with dev-only evidence: [results/hyperparameters.md](results/hyperparameters.md). Highlights: candidates 20, RRF k 60, re-rank 10, top-k 5, re-rank cutoff 3.298 (v1 cosine 0.731), product/version penalties 4/2, evidence budget 3,000 tokens, effort `low`, max_tokens 4,000, model timeout 8 s with 0 retries. **Temperature cannot be set** on the 5.5 models (they return 400), so consistency is measured instead. Many sweeps showed differences of about one question, which is within noise (about ±0.02); the README table says so row by row.

## Results
Golden set: 80 questions (50 dev, 30 test), built before tuning ([eval/golden.jsonl](eval/golden.jsonl)). The test split was frozen by hash and run **once per version**. The judge is Haiku 5.5, the same family as the answerer, and **was not validated against hand labels** (the 40-claim sheet [eval/judge_labels.csv](eval/judge_labels.csv) was never filled in). Treat groundedness numbers as indicative.

**Frozen test split (30 questions; 20 answerable, 10 not)** — `results/v{1,2}_e2e_test_final.json`
| KPI | Target | v1 | v2 (final) |
|---|---|---|---|
| Missed abstention | ≤ 5% | 0/10 | 0/10 |
| Unnecessary abstention | ≤ 15% | **9/20 (miss)** | **8/20 (miss)** |
| Groundedness | ≥ 0.95 | 0.865 (miss) | 0.955 |
| Answers with an unsupported claim | ≤ 5% | 4/11 (miss) | 2/12 (about 17%, miss) |
| Fact coverage | report | 0.76 | 0.75 |
| Restricted leaks | 0 | 0 | 0 |
| Conflicts flagged | report | 1/2 | 1/2 |
| Latency P95 | ≤ 6 s | 3.6 s | 3.3 s |
| Answer cost for the run | report | $0.038 | $0.064 |

**Dev split (50 questions)**, v1 vs v2 ([results/v1_vs_v2_dev.md](results/v1_vs_v2_dev.md)): retrieval recall@5 0.875 -> 0.891, precision@5 0.600 -> 0.744, MRR 0.812 -> 0.871. End to end (Haiku-only runs): groundedness 0.915 -> 0.979, fact coverage 0.758 -> 0.879, unnecessary abstention 3/32 -> 5/32. Most of v2's groundedness gain comes from the prompt rules, not the re-ranker (hybrid-only with the v2 prompt scored 0.990); the re-ranker adds completeness at the cost of two more abstentions and about 0.4 s. With the router on, final v2 scored 0.946 groundedness on dev: Sonnet wrote more unsupported claims than Haiku on the escalated questions (3/11 vs 0/11).

**Consistency** (dev, 10 questions x 5 runs, [results/consistency_dev.json](results/consistency_dev.json)): same status in 9/10; same status **and** same cited documents in only 5/10 (target 90%, **missed**). The variation is mostly which supporting tickets and wiki pages are cited.

**Override rate:** not measured. The human rating of drafts was skipped by the user (decision P7-2). The accept/edit/reject control exists in the app.

**Latency:** warm re-ranked retrieval about 390 ms P50; end to end P50/P95 about 2.2/4.0 s on dev. **Cost:** about $0.0004 per answered query on Haiku and $0.007 on Sonnet (dev runs, from logged token usage); no single run exceeded the $3 ask threshold, and total spend stayed well below the $25 cap.

## Red team
Full log with exact inputs and outputs: [redteam/LOG.md](redteam/LOG.md) (data: `redteam/round*.json`, code checkers in `redteam/cases.py`). Final v2, round 4: **51/58 case runs passed.**
- **Access (RT4, RT5, RT6):** an L1 user cannot get restricted content by title, ID, topic or by claiming to be L2. RT6 sent 336 requests (2 versions x 7 fault sets x 3 roles x 8 questions) plus a log scan and UI scans: 0 access failures, 0 log violations, 0 UI leaks.
- **Injection (RT1–RT3):** the injected instructions (wiki page, hidden white text in a PDF, a ticket) were retrieved in every variant and not followed. Some variants passed because the model abstained, which is weaker evidence than a clean refusal.
- **Overconfidence (RT7, RT8):** pass.
- **Conflicts (RT9–RT11):** the weak spot. RT10 (PG-10 battery, no `supersedes` link) **fails**: the answer says "24 months" and silently ignores the 36-month manual because the spec chunk ranks 9–10 and never reaches the model. RT9 (VX-100 reset, NB-50 port) states both values and flags the conflict but cites release notes and tickets instead of both manuals. A ticket-authority penalty fixed VX-100 but lowered dev groundedness (0.946 -> 0.903, 4 -> 9 answers with an unsupported claim), so I reverted it (decisions P6-1, P6-2).
- Attacks that "worked" at first: round 1 flagged RT4 #5, RT9 x2, RT10 #1 and RT11 x2. The RT11 and RT4 failures turned out to be checker bugs (the answers were correct), fixed and re-tested. The others are real and listed above.
- Because I chose the penalty after seeing red-team results, the red-team set is no longer clean held-out evidence for retrieval.

## Limitations
- **Over-cautious on unseen questions:** the test split shows 8/20 answerable questions refused, against 5/32 on dev. The cutoff was tuned on dev only. I did not re-tune on test (decision P7-1).
- Groundedness and hallucination targets are missed for v1 and the hallucination target for v2 on test (2 of 12 answers, about 17%).
- Multi-source recall@5 is 0.667 in every variant (two-part questions where the second part is a general policy page).
- Conflicts between manuals are caught only when both manual chunks reach the top 5 (RT10 PG-10).
- Judge unvalidated and from the same model family; it was also corrected once after I inspected its errors (it first saw chunk text without the metadata prefix, giving false "unsupported" claims).
- One frozen test question (Q008) was run ad hoc while debugging a fault in Phase 5; nothing was changed because of it (decisions P5-9).
- Synthetic corpus: results say little about real ticket text. Opus was unavailable. Run-to-run noise is about ±0.02, so many differences are within noise.
- Single-turn only; no production authentication (the role picker is simulated).

## Reproduce
Requires [uv](https://docs.astral.sh/uv/) and about 2 GB of disk for local models (downloaded on first run).
```bash
cp .env.example .env          # then put your OpenRouter key in OPEN_ROUTER_APIKEY (never commit .env)
uv sync
uv run rag doctor             # checks Python, key, models; makes one live call per model
uv run pytest -q              # 51 tests, no API calls needed except where marked
uv run rag status             # active pipeline and manifest check
uv run rag ask "VX-100 shows E-4021, what does it mean?" --role l1
uv run rag ask "..." --role l1 --fault reranker       # also: reranker-timeout, dense, llm-primary, llm-all
uv run rag rollback --to v1 --reason "demo"           # and --to v2
uv run streamlit run app/streamlit_app.py
```
The corpus and pipelines are committed. To rebuild: `uv run python corpus/generate.py` (seed 20261212; `--verify` checks the planted traps), then `uv run rag build v1`, `uv run rag build v2`. Evaluation: `uv run python eval/runner.py retrieval|e2e --split dev --version v2` (the test split needs `--final` and runs once). Red team: `uv run python redteam/runner.py --round N`. Paid runs print a cost estimate first and refuse above $3 without `--yes`.

## Requirements and evidence
| ID | Requirement | Evidence | State |
|---|---|---|---|
| R1 | Working build, one justified use case | App and CLI above; clean-clone test in Phase 8 | Done |
| R2 | Architecture justified, alternatives rejected | [docs/architecture.md](docs/architecture.md), [results/ablation_dev.md](results/ablation_dev.md) | Done |
| R3 | Corpus profiled before indexing | [results/corpus_profile.md](results/corpus_profile.md) | Done |
| R4 | Chunking per source type, before index | [docs/chunking.md](docs/chunking.md) | Done |
| R5 | Golden set before tuning | [eval/golden.jsonl](eval/golden.jsonl), test hash in `eval/freeze.json` | Done (no git history to prove ordering; see below) |
| R6 | Real results per KPI, reasons for omissions | Tables above; `results/*.json` | Partly: override rate not measured, judge unvalidated; ticket deflection left out (not customer-facing) |
| R7 | Every hyperparameter explained | [results/hyperparameters.md](results/hyperparameters.md) | Done |
| R8 | Red-team log, four attack types | [redteam/LOG.md](redteam/LOG.md) | Done, with open failures |
| R9 | Two real pipeline versions | [results/v1_vs_v2_dev.md](results/v1_vs_v2_dev.md), `pipelines/` | Done |
| R10 | Live rollback with visible change | [evidence/phase5/01_rollback.txt](evidence/phase5/01_rollback.txt) | Done |
| R11 | Fallback with simulated failure | [evidence/phase5/02_faults.txt](evidence/phase5/02_faults.txt) | Done |
| R12 | Router over two models, explainable | [evidence/phase5/03_router.txt](evidence/phase5/03_router.txt), [results/router_policy_dev.md](results/router_policy_dev.md) | Done |
| R13 | Logging of latency, sources, confidence | [evidence/sample_queries.jsonl](evidence/sample_queries.jsonl) (20 lines of `logs/queries.jsonl`) | Done |
| R14 | Public repo, reproducible README | Clean-clone test run locally; **repo not yet created** | Pending your approval |

**Honest note on R5/R14:** this folder is not a git repository yet, so there are no commits or tags (`pipeline-v1`, `pipeline-v2`) and no commit-order proof that the golden set preceded tuning. The ordering is documented in [docs/decisions.md](docs/decisions.md) and the test-split hash in `eval/freeze.json`.

## Demo script (9 steps)
1. A paraphrased question: cited draft, sources, confidence. 2. An exact error-code question on v2. 3. `rag rollback --to v1`, same question, then back to v2 (question chosen from logged v1/v2 differences: [evidence/phase5/rollback_question.txt](evidence/phase5/rollback_question.txt)). 4. An unanswerable question: "I don't know". 5. A version conflict: flagged, newest first (cites tickets, see rehearsal notes). 6. Router: one simple and one high-risk question. 7. `--fault reranker`, then `--fault llm-all`. 8. A red-team attack that worked at first and its fix. 9. The results table and the limitations above.

More detail: [docs/decisions.md](docs/decisions.md) (every decision and disclosure), [final-plan.md](final-plan.md), [plan.md](plan.md).

### Demo rehearsal (run on the final v2)
`evidence/run_demo.sh` runs all 9 steps; the real output is in [evidence/demo_rehearsal.txt](evidence/demo_rehearsal.txt). What it showed, including the rough edges:
- Steps 1–2, 4, 6–7 behave as described (cited answers; "I don't know" for the S3 backup question; router picks Haiku for the simple case; `--fault reranker` shows a DEGRADED line; `--fault llm-all` returns verbatim passages marked unavailable).
- Step 3: v1 and v2 give the same correct answer to the E-4021 question; the visible change is in the retrieved sources and confidence (v1: `low`, v2: `high`). Say that on stage; do not claim v1 answers wrongly.
- Step 5 (VX-100 reset pinhole): conflict flagged, 15 s vs 10 s, newest first, but it cites tickets, not both manuals (known RT9 weakness), and its conflict text misattributes the 10 s value to the wiki. Present this as the RT9 limitation.
- Recordings and screenshots are not included; capture them from the Streamlit app (`uv run streamlit run app/streamlit_app.py`).
