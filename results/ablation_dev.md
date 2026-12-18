# Ablation on the dev split (32 answerable + 18 non-answerable questions)

Cutoff columns: at the dev-optimal cutoff for that variant (cost = 3 x missed + 1 x unnecessary), unnecessary abstentions / non-answerable questions passed to the model. Retrieval only; no model calls.

## Stages

| Variant | Recall@5 | Precision@5 | MRR | Unnec. / Missed | Best cutoff |
|---|---|---|---|---|---|
| A dense (v1) | 0.875 | 0.600 | 0.812 | 2 / 2 | 0.731 |
| B BM25 only | 0.906 | 0.638 | 0.870 | 13 / 1 | 23.219 |
| C hybrid RRF | 0.906 | 0.625 | 0.901 | 3 / 1 | 0.731 |
| D hybrid + MiniLM rerank | 0.875 | 0.719 | 0.871 | 5 / 1 | 3.298 |
| E hybrid + rerank + metadata (chosen: p=4 v=2 s=0) | 0.891 | 0.744 | 0.871 | 5 / 1 | 3.298 |

## Embedding models

| Variant | Recall@5 | Precision@5 | MRR | Unnec. / Missed | Best cutoff |
|---|---|---|---|---|---|
| dense bge-small | 0.875 | 0.600 | 0.812 | 2 / 2 | 0.731 |
| hybrid+rerank+meta bge-small | 0.891 | 0.744 | 0.871 | 5 / 1 | 3.298 |
| dense e5-small | 0.906 | 0.644 | 0.860 | 4 / 2 | 0.863 |
| hybrid+rerank+meta e5-small | 0.891 | 0.731 | 0.870 | 5 / 1 | 3.298 |
| dense bge-base | 0.875 | 0.688 | 0.858 | 5 / 1 | 0.690 |
| hybrid+rerank+meta bge-base | 0.891 | 0.744 | 0.871 | 5 / 1 | 3.298 |

## Re-rankers (with chosen metadata)

| Variant | Recall@5 | Precision@5 | MRR | Unnec. / Missed | Best cutoff |
|---|---|---|---|---|---|
| reranker minilm | 0.891 | 0.744 | 0.871 | 5 / 1 | 3.298 |
| reranker bge-reranker | 0.922 | 0.719 | 0.901 | 8 / 1 | 0.983 |

## Sweep: candidates

| Variant | Recall@5 | Precision@5 | MRR | Unnec. / Missed | Best cutoff |
|---|---|---|---|---|---|
| candidates=10 | 0.891 | 0.719 | 0.871 | 5 / 1 | 3.298 |
| candidates=20 | 0.891 | 0.731 | 0.871 | 5 / 1 | 3.298 |
| candidates=30 | 0.891 | 0.744 | 0.871 | 5 / 1 | 3.298 |
| candidates=50 | 0.891 | 0.731 | 0.870 | 5 / 1 | 3.298 |

## Sweep: rerank_n

| Variant | Recall@5 | Precision@5 | MRR | Unnec. / Missed | Best cutoff |
|---|---|---|---|---|---|
| rerank_n=10 | 0.906 | 0.700 | 0.872 | 5 / 1 | 3.298 |
| rerank_n=20 | 0.891 | 0.744 | 0.871 | 5 / 1 | 3.298 |
| rerank_n=30 | 0.875 | 0.738 | 0.871 | 5 / 1 | 3.298 |

## Sweep: top_k

| Variant | Recall@5 | Precision@5 | MRR | Unnec. / Missed | Best cutoff |
|---|---|---|---|---|---|
| top_k=3 | 0.844 | 0.812 | 0.871 | 5 / 1 | 3.298 |
| top_k=5 | 0.891 | 0.744 | 0.871 | 5 / 1 | 3.298 |
| top_k=8 | 0.938 | 0.590 | 0.871 | 5 / 1 | 3.298 |

## Sweep: rrf_k

| Variant | Recall@5 | Precision@5 | MRR | Unnec. / Missed | Best cutoff |
|---|---|---|---|---|---|
| rrf_k=20 | 0.891 | 0.744 | 0.871 | 5 / 1 | 3.298 |
| rrf_k=60 | 0.891 | 0.744 | 0.871 | 5 / 1 | 3.298 |
| rrf_k=100 | 0.891 | 0.744 | 0.871 | 5 / 1 | 3.298 |

## Warm retrieval latency (ms, one process, 4 CPU cores)

| Variant | P50 | P95 |
|---|---|---|
| dense | 32 | 39 |
| bm25 | 2 | 3 |
| hybrid | 33 | 46 |
| hybrid+minilm | 655 | 866 |
| hybrid+bge-reranker | 4469 | 5523 |
| v2 chosen | 691 | 887 |
