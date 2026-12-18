# Support Knowledge Assistant: Final Plan (no time limit)

## Context
Build the RAG assistant described in plan.md for an L1/L2 support desk. Every answer is cited, and the assistant says "I don't know" when it can't support one. The user removed the time limit, so this plan keeps the draft design at full scale. The working directory holds only plan.md and the case-study PDF, and is not a git repo. Section 13 (decision log) will be filled in `docs/decisions.md` on approval.

## Decisions (to be recorded in the decision log)
| # | Decision | Reason |
|---|---|---|
| A1 | Agent-facing copilot | Human reviews each draft; L1/L2 gives a natural access-control test |
| A2 | No time limit | User: "take whatever time it takes" |
| A3 | Shared build, own repo each | Brief requires one public repo per learner. Teammates must be able to explain all parts |
| A4 | Streamlit UI + CLI | UI shows sources; CLI makes rollback and faults repeatable |
| Scope | Full draft scope, no stretch | R8–R12 never cut |
| Machine | This Linux box (4 cores, 15 GB RAM, no GPU) is also the demo machine | Section 3's Windows/truststore assumptions dropped. Re-measure re-ranker latency here |
| B1–B4 | Synthetic fictional vendor, ~300 docs, English only, with access levels | Plants known-answer conflicts, injections, near-identical codes |
| C1 | Key from `OPEN_ROUTER_APIKEY` in env or gitignored `.env`; base URL is OpenRouter | Changed by the user in Phase 6. Never written to tracked files |
| C2 | Haiku 5.5 + Sonnet 5.5 (Opus blocked, see decisions.md) | Widest gap, visible routing effect |
| C3 | $25 cap, estimate before each paid run, stop at cap | Default |
| C4 | Local embeddings | Free, repeatable, offline-capable |
| D1–D3 | Wrong answer worse than abstention; P95 ≤ 6 s; newest leads and conflict flagged | Defaults |
| D4 | User rates ~30 drafts, labelled simulated | Scaled from ~30 |
| E1 | Single-turn | Default |
| E2 | Publish under the user's GitHub account (to be named) | Ask again before creating the repo and before pushing |
| E3/E4 | Transcripts, screenshots, short recording; 15+ min slot, so the full 9-step demo script | |

## Changes from the draft
No time limit (user: "take whatever time it takes"), so the draft's full scale is restored:
- **Corpus:** ~300 docs: ~12 manuals, ~15 release notes, ~60 wiki, ~220 tickets. Planted: ≥4 contradictions (2 with no `supersedes`), ≥3 injections, ≥6 restricted docs, near-identical codes, missing topics.
- **Golden set: 80** (50 dev / 30 test): exact-code 16, paraphrase 18, multi-source 10, version-conflict 8, unanswerable 18, restricted 10. User reviews ≥20 by hand.
- **Embeddings:** `bge-small-en-v1.5`, `e5-small-v2`, `bge-base-en-v1.5`. Re-rankers: MiniLM-L-6 and `bge-reranker-base`.
- **Judge:** Haiku 5.5, checked on ~40 hand-labelled claims (≥85% agreement or fix first).
- **Consistency:** 10 questions × 5 runs. Override rate on ~30 drafts.
- **Hyperparameters:** full Section 7 register tuned on dev only.
- **Stretch items** stay out unless everything else is done and the user asks.
- **Python:** uv-pinned 3.11. No truststore unless Phase 0 shows certificate errors.
- **Process:** phases run in order with an exit check and short gate; no time budget, but R8–R12 are never cut.

## Design (unchanged from draft Section 5)
Flow: access/version filter → BM25 + dense → RRF → cross-encoder → cutoff → context assembly (3,000-token budget, 40% top-source reserve) → rules-based router (high-risk/conflict/complex → Sonnet, else Haiku) → code-level citation check → logged draft.
- v1 = dense only, access filter, cosine cutoff. v2 = hybrid + re-ranker + product/version awareness + re-ranker cutoff. Each version has its own cutoff, and rollback never weakens access filters.
- Pipelines are immutable folders `pipelines/v1|v2` with hashed manifests. `pipelines/ACTIVE` is read per request. `rag rollback --to v1` writes an audit line. Git tags `pipeline-v1/v2`.
- Fallbacks via `--fault reranker|dense|llm-primary|llm-all` at real call sites. `llm-all` shows verbatim passages marked "AI draft unavailable".
- Claude API specifics: no `temperature` (400 on 5.5 models), so consistency is measured; SDK retries set explicitly (timeout 8 s, retries 0); check `stop_reason` including `refusal`; thinking tokens count toward `max_tokens`. Confirm model IDs/prices in Phase 0 using the claude-api skill.

## Critical files (all new)
`pyproject.toml`, `.gitignore`/`.env.example` (before first commit), `corpus/generate.py` + `PLANTED.md`, `src/rag/{ingest,chunk,retrieve,rerank,generate,router,fallback,versions,log,cli}.py`, `app/streamlit_app.py`, `eval/{golden.jsonl,runner.py,judge.py}`, `redteam/{cases,runner,LOG.md}`, `docs/{chunking,architecture,decisions}.md`, `tests/`.

## Verification (each phase exit check shows real output)
- Phase 0: `rag doctor` passes, one live call per router model.
- Phase 1: `results/corpus_profile.md` exists and `PLANTED.md` matches the files.
- Phase 2: chunker tests pass (procedures and table rows intact, no chunk over the embedding limit); golden test split frozen.
- Phase 3–4: `results/*.json` for v1, hybrid and v2; ablation table; cutoff chosen from a precision/recall curve.
- Phase 5: one script runs rollback, all four faults and router cases, saving transcripts to `evidence/`.
- Phase 6: every RT item has a pass/fail in `redteam/LOG.md`, including attacks that worked at first.
- Phase 8: fresh-folder reproduction from the README only; secret/path scan of files and git history; every row of the requirements table (R1–R14) linked to evidence.

## Rules held throughout
No invented metrics or results, no tuning on test, no secrets committed, no real customer data, and I ask before creating the repo, pushing, or any paid run estimated above $3.
