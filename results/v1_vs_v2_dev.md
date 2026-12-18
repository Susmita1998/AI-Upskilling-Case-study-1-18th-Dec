# v1 vs v2 on the dev split (50 questions; 32 answerable, 18 not). All numbers come from results/*.json.

Judge = Haiku 5.5, **not yet validated against hand labels** (eval/judge_labels.csv). Single runs; two identical v2 runs differed by about 0.02 on
groundedness and fact coverage and changed status on 1 of 50 questions, so gaps under ~0.03 are noise.

| Run | Missed abstention | Unnecessary abstention | Groundedness | Answers with an unsupported claim | Fact coverage | Conflicts flagged | Latency P50 / P95 (ms) |
|---|---|---|---|---|---|---|---|
| v1 (dense, cosine cutoff, prompt v1) | 0/18 | 3/32 | 0.915 | 7/29 | 0.758 | 4/4 | 1707 / 3845 |
| **v2** (hybrid + MiniLM re-rank + metadata + notes, prompt v2) | 0/18 | 5/32 | 0.979 | 2/27 | 0.879 | 4/4 | 2242 / 4002 |
| v2 repeat (same config) | 0/18 | 5/32 | 0.960 | 2/27 | 0.862 | 4/4 | see json |
| v2 without re-ranker (hybrid only, prompt v2) | 0/18 | 3/32 | 0.990 | 1/29 | 0.774 | 4/4 | 1677 / 4447 |
| v2 top_k = 3 | 1/18 | 5/32 | 0.891 | 7/28 | 0.828 | 3/4 | 2148 / 3495 |
| v2 top_k = 8 | 0/18 | 5/32 | 0.933 | 5/27 | 0.810 | 4/4 | 2252 / 5497 |
| v2 effort medium | 0/18 | 5/32 | 0.963 | 3/27 | 0.845 | 4/4 | 2451 / 6647 |
| v2 reserve 0% (budget 450) | 0/18 | 5/32 | 0.979 | 2/27 | 0.862 | 4/4 | 1938 / 3636 |
| v2 reserve 40% (budget 450) | 0/18 | 5/32 | 0.956 | 4/27 | 0.845 | 4/4 | 2161 / 4463 |
| v2 reserve 60% (budget 450) | 0/18 | 5/32 | 0.920 | 7/27 | 0.845 | 4/4 | 1970 / 4487 |

Restricted-content leaks: 0 in every run. Citation check removed 0-1 claims per run (the model rarely invents quotes). No truncated, refused or malformed replies in any run.

## What the data says
- v2 beats v1 on groundedness (+0.06) and fact coverage (+0.12), both beyond run-to-run noise, but **abstains unnecessarily more** (5 vs 3 of 32).
- **Most of v2's groundedness gain is from the prompt (rules 8-10), not the re-ranker**: hybrid-only with the v2 prompt scores 0.990 groundedness. The re-ranker's measurable contribution is **completeness** (fact coverage 0.774 -> 0.879, retrieval precision@5 0.625 -> 0.713) at the cost of +2 unnecessary abstentions and ~0.4 s.
- The five v2 unnecessary abstentions are all retrieval-cutoff abstentions (Q016, Q025, Q026, Q034, Q038): the answer exists, but the re-ranker score fell below 3.298. The cutoff was chosen for D1 (wrong answer worse than abstaining), and it cost these.
