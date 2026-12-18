# Router policy test on the dev split (v2 pipeline, 50 questions, 28 reach a model)

Same retrieval, same prompt, same judge (Haiku 5.5, not yet validated against hand labels). Opus 5.5 was unavailable (see decisions.md C2), so "strong" = Sonnet 5.5.

| Run | Missed abstention | Unnecessary abstention | Groundedness | Answers with an unsupported claim | Fact coverage | Latency P50 / P95 (ms) | Answer cost (28 calls) |
|---|---|---|---|---|---|---|---|
| Haiku only | 1/18 | 5/32 | 0.989 | 1/28 | 0.845 | 2043 / 3781 | $0.0107 |
| Sonnet only | 0/18 | 5/32 | 0.941 | 5/27 | 0.879 | 2417 / 4299 | $0.1930 |
| **Routed** (current policy) | 0/18 | 5/32 | 0.946 | 4/27 | 0.828 | 2038 / 4510 | $0.0907 |

Routing split: rule 1 high-risk 4, rule 2 conflict 3, rule 3 complex 4, rule 4 default 17 (17 Haiku, 11 Sonnet).

On the 11 questions the router escalates (same questions, both models):

| Model | Claims | Supported | Answers with an unsupported claim | Expected facts covered |
|---|---|---|---|---|
| Haiku | 42 | 1.00 | 0 / 11 | 20 / 23 |
| Sonnet | 46 | 0.91 | 3 / 11 | 19 / 23 |

## Reading
- **Haiku matches Sonnet on this corpus, and is better on groundedness**, at about 1/18 of the cost. Sonnet writes slightly more claims and a few are unsupported. Rule: "if Haiku matches the stronger model, say so" - it does.
- The routed run is therefore **costlier (about 8x Haiku-only) without a measurable quality gain** here. The policy is still explainable and implemented as required (R12), and its value is a safety margin for high-risk and conflicting-source questions that this synthetic corpus does not stress. One Haiku-only answer (Q058, a missing topic) was a missed abstention; the routed and Sonnet runs abstained on it, a single question and not enough to conclude.
- Single runs; two identical v2 runs differed by about 0.02 in groundedness. n = 11 escalated questions is small.
- The cost ceiling works as designed: with the limit at $0, rule 3 downgrades to Haiku; rules 1 and 2 never do (tests + evidence/phase5/03_router.txt).
