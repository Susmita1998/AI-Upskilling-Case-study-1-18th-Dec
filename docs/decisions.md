# Decision log

| # | Decision | Reason | Alternatives rejected | Date |
|---|---|---|---|---|
| A1 | Agent-facing copilot | Human reviews each draft; L1/L2 tests access control | Customer-facing | 2026-12-12 |
| A2 | No time limit, full draft scale | User: "take whatever time it takes" | 2 h and 3.5 h cut-down plans | 2026-12-12 |
| A3 | Shared build, own repo each | Brief wants one public repo per learner | | 2026-12-12 |
| A4 | Streamlit UI + CLI | UI shows sources; CLI makes rollback/faults repeatable | Notebook | 2026-12-12 |
| B1-B4 | Synthetic vendor, ~300 docs, English only, access levels | Planted known answers; no licensing issues | Public docs | 2026-12-12 |
| C1 | Key from `OPEN_ROUTER_APIKEY` (env or gitignored `.env`); base URL fixed to OpenRouter | User changed credential source 2026-12-18. Never written to tracked files | `ANTHROPIC_*` env (still a fallback) | 2026-12-18 |
| C2 (amended) | Router models: **Haiku 5.5 + Sonnet 5.5** | Phase 0 evidence: Opus 5.5, Opus 5, Opus 4.8 and Fable 5.2 return 404 "Model blocked by guardrail" on this route. User chose Sonnet 5.5 as the strong model | Haiku+Opus (blocked); Haiku only (fails R12) | 2026-12-12 |
| C3 | $25 spend cap, estimate before each paid run | Default | | 2026-12-12 |
| C4 | Local embeddings | Free, repeatable | Hosted | 2026-12-12 |
| D1-D3 | Wrong answer worse than abstaining; P95 <= 6 s; newest leads and conflict flagged | Defaults | | 2026-12-12 |
| D4 | User rates ~30 drafts (simulated) | Default | | 2026-12-12 |
| E1 | Single-turn | Default | Multi-turn | 2026-12-12 |
| E2 | Publish under user's GitHub (to be named) | Ask before creating/pushing | | 2026-12-12 |
| E3/E4 | Transcripts, screenshots, recording; 15+ min demo | | | 2026-12-12 |
| Env | Linux, 4 cores, 15 GB, no GPU; this is the demo machine; Python 3.11 via uv | Checked in Phase 0 | truststore (not needed) | 2026-12-12 |

## Phase 4 decisions (all on the dev split)
| # | Decision | Reason (evidence) | Rejected |
|---|---|---|---|
| P4-1 | v2 = dense + BM25 -> RRF -> MiniLM re-rank (10) -> metadata penalties -> conflict notes, prompt v2 | v1 vs v2 in results/v1_vs_v2_dev.md: groundedness 0.915 -> 0.979, fact coverage 0.758 -> 0.879 | Hybrid-only (kept as the fault fallback): scores the same on groundedness (0.990) but covers fewer facts (0.774) |
| P4-2 | Keep the re-ranker although its safety gain is mostly the prompt's | It improves completeness and precision; costs +2 unnecessary abstentions and ~0.4 s. A mixed result, stated as such | Dropping it |
| P4-3 | bge-small kept for both versions | Differences between embedding models are one question; keeping the same index isolates the v1->v2 change | e5-small, bge-base |
| P4-4 | bge-reranker-base rejected | P50 4.5 s per query on this CPU | |
| P4-5 | General-policy lane (a second retrieval lane for product-agnostic wiki pages) tried and rejected | It surfaced the right page in the candidates for 2 of 4 failing multi-source questions, but cross-encoder scores for two-part questions are low (about -5.7), so any threshold that admits them admits noise on single-source questions. Real fix = LLM query decomposition (extra call). Multi-source recall stays at 0.667: a stated limitation | Lane with threshold; query decomposition (cost/latency) |
| P4-6 | Prompt v2 (rules 8-10) and `<notes>` block with code-detected version relations | Stops claims about ticket counts/sentiment; makes supersedes and no-link cases explicit | |
| P4-7 | The judge was corrected after inspecting its errors (it had not seen product/version metadata) | 14 false "unsupported" claims reviewed; still to be validated on 40 hand labels | |

## Phase 5 decisions
| # | Decision | Reason (evidence) | Rejected |
|---|---|---|---|
| P5-1 | Rules-based router, first match wins: 1 high-risk, 2 conflict, 3 complex, 4 default. Cost ceiling downgrades rule 3 only | Explainable, free, testable (tests/test_phase5.py). "Complex" = several sub-questions or 3+ non-ticket documents; tickets are excluded because many near-duplicate tickets would make every query complex | A model-based router (cost, latency, not explainable) |
| P5-2 | Keep the router although Haiku matched Sonnet | results/router_policy_dev.md: on the 11 escalated questions Haiku had 0 unsupported answers vs 3 for Sonnet, at ~1/18 the cost. The requirement (R12) and the safety margin justify keeping it; the data does not justify its cost on this corpus. Open decision for the user | Haiku-only (fails R12) |
| P5-3 | Faults are injected inside the real call sites (embedding, re-ranker, model call) | The production fallback code is what runs | Mocking at the pipeline level |
| P5-4 | Each ranking path has its own cutoff; a path without one (v1 with dense down) fails closed (abstains) | Reusing another scale would break abstention | Borrowing the cosine cutoff for BM25 scores |
| P5-5 | Model warm-up at start-up | The first request of a fresh process timed out the 2 s re-ranker timeout because it was loading the model. Latency KPIs are "after warm-up" | Raising the timeout |
| P5-6 | Conflict notes only when the two chunks' text actually differs | Banner and escalation fired for identical manual sections (E-5230) | |
| P5-7 | `rag rollback` verifies hashes, writes an audit line (who, when, from, to, why); the access filter is code, shared by all versions | tests/test_phase5.py: no unauthorised chunk on any retrieval path or role; tampered target refused | |
| P5-8 | Manifests hash data (config, prompt, chunks, index), not code; code is pinned by the git tag (pending approval to init git) | Disclosed limitation | |
| P5-9 | One frozen TEST question (Q008) was run ad hoc during fault debugging; nothing was changed because of it | Disclosure for the README | |

## P6-1 Ticket-authority penalty in v2 (re-freeze, Phase 6)
- Trigger: red team round 1 (RT9/RT10) showed short ticket chunks outrank manual sections under the MS-MARCO cross-encoder.
- Change: `meta_ticket_penalty=4.0` added to v2 config (code default 0 keeps v1 and old behaviour). v2 re-frozen BEFORE any test-split run. Old v2 config.json SHA-256: b256f6ccc13f954b8198942526dff4d45ee567074d463575fe16f8df07236fa4. Dev sweep: results/ablation3_dev.json.
- Result on red team: VX-100 case fixed (RT9 #1). NB-50 (manuals not retrieved, answer still correct and conflict flagged) and PG-10 (spec chunk ranks 9-10; silent "24 months") still fail.
- Dev regression (routed, like for like): before 0.946 groundedness, 4/27 answers with an unsupported claim, coverage 0.828; after 0.903, 9/27, 0.828. Unnecessary abstention unchanged (5/32). Single runs, noise about +-0.02 on groundedness, so a 0.04 drop and 4->9 is probably real. Not investigated further.
- Status: OPEN decision for the user: keep penalty 4, or revert v2 to the old config hash above.

## P6-2 Penalty reverted (Phase 6 -> 7)
User said "go" without answering the keep/revert question; I applied my stated recommendation (revert) because dev groundedness fell 0.946 -> 0.903 with the penalty. v2 re-frozen with meta_ticket_penalty=0.0 (behaviour identical to the pre-P6-1 v2; config hash is now 99e329b5268b5b84bcedfa3415c0f1794df18610a5f4472994c31b92c80111c4 because the key is present). The red-team results for rounds 2-3 were measured WITH penalty 4 and must be re-run on the final v2 (round 4). RT9 #1 (VX-100) is expected to fail again.
Git question and router-narrowing question remain unanswered: no git, router unchanged (rule set as in Phase 5).

## P7-1 Test-split abstention gap accepted as a limitation
Frozen test (once per version, results/v{1,2}_e2e_test_final.json): unnecessary abstention v1 9/20, v2 8/20 versus 5/32 on dev for v2. Cutoffs were tuned on dev only. User chose to report this as a limitation, not re-tune. No test-set tuning.

## P7-2 Override rating skipped
User chose to skip the human override rating (R-override / D1 override-rate target). No override rate is reported; the README says so. The Streamlit accept/edit/reject control and logs/reviews.jsonl still exist.
