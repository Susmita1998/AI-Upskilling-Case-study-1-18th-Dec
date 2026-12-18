# Hyperparameter register (final values, dev evidence only)

| Parameter | Start | Final | Evidence |
|---|---|---|---|
| Chunk size / overlap | per type (docs/chunking.md) | unchanged | Not swept: sections are shorter than the limits (profile), so size rarely binds; 0 chunks over 512 tokens. |
| Embedding model | bge-small | **bge-small** | results/ablation_dev.md: dense recall@5 bge-small 0.875, e5-small 0.906, bge-base 0.875 (a 1-question difference); after hybrid + re-rank all three give 0.891. No model won on both ticket and manual questions, so the smallest model and the v1 index were kept. |
| Candidates per retriever | 30 | **20** | Recall@5 identical (0.891) from 10 to 50 candidates; 20 keeps a margin. |
| RRF k | 60 | **60** | rrf_k 20 / 60 / 100 gave identical results. |
| Re-ranked candidates | 20 | **10** | rerank_n=10 recall 0.906 vs 0.891 at 20; warm retrieval P50 about 390 ms vs 655 ms. |
| Re-ranker | MiniLM-L-6 | **MiniLM-L-6** | bge-reranker-base: recall 0.922 but P50 4,469 ms / P95 5,523 ms (over the 2 s re-ranker timeout and most of the 6 s budget) and 8 unnecessary abstentions. Rejected for latency. |
| top-k to the model | 5 | **5** | e2e dev: k=3 -> 1 missed abstention, groundedness 0.891; k=8 -> groundedness 0.933, coverage 0.810; k=5 best on both. |
| Cutoff (per path) | none | **rerank 3.298; fused 0.731 (best dense cosine); bm25 23.219; v1 cosine 0.731** | results/v2_cutoffs_dev.json, curves from dev, cost = 3 x missed + 1 x unnecessary. BM25-only discriminates poorly (13/32 unnecessary): that path is for degraded mode only. |
| Product / version / stale penalties | none | **4 / 2 / 0** (re-ranker logits) | 18-point dev grid in results/ablation_dev.json: recall 0.875 -> 0.891, precision 0.719 -> 0.744 (about one question). Small effect, honestly reported. Stale penalty had no effect. |
| Evidence budget | 3,000 tokens | **3,000** | Never binds: evidence actually used averages 315 tokens (max 462). |
| Top-source reserve | 40% | **40%** | No benefit measured. At a binding 450-token budget: 0% -> 0.979, 40% -> 0.956, 60% -> 0.920 groundedness (small and within noise at the low end). With the real 3,000 budget the value has no effect. Kept at the plan's starting value. |
| Effort | low | **low** | medium: groundedness 0.963 vs 0.979, coverage 0.845 vs 0.879, P95 6.6 s vs 4.0 s. No gain, slower. |
| Temperature | not settable | n/a | 5.5 models reject it (400); consistency is measured in Phase 7. |
| max_tokens | 4,000 | **4,000** | 0 truncated replies across all 11 dev runs. |
| Model timeout / retries | 8 s / 0 | **8 s / 0** | Slowest dev model call stayed under the limit; P95 end-to-end 4.0 s. |
| Re-ranker timeout | 2 s | **2 s** | Warm re-ranked retrieval P95 about 555 ms (3.6x margin). |
| General-policy lane | n/a | **off** | Tried and rejected, see docs/decisions.md. |
