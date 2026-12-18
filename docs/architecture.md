# Architecture (R2)

```
question + role (from the session, never from the question text)
  -> access filter (before any scoring)
  -> dense (bge-small) + BM25 (keeps codes like E-4012 as tokens)
  -> reciprocal rank fusion (k = 60, 20 candidates each)
  -> cross-encoder re-rank of the top 10 (MiniLM-L-6)
  -> product / version / stale adjustments, cutoff on the re-ranker score
  -> context assembly (3,000-token budget, 40% top-source reserve) + <notes> on version relations
  -> router (Phase 5) -> Haiku 5.5 or Sonnet 5.5, structured output
  -> citation check in code -> draft + sources + confidence + conflict flag -> log
```

## Why this and not the alternatives (tied to this corpus)
| Option | Verdict | Evidence |
|---|---|---|
| Dense only (v1) | Kept as the baseline and rollback target | dev recall@5 0.875, MRR 0.812, precision 0.600; look-alike codes (E-4012/E-4021, E-7010/E-7110) and tickets crowding out manuals |
| BM25 only | Rejected as the main path | recall 0.906 but 13 of 32 answerable questions fall below its best cutoff; scores are unbounded, so abstention is poor |
| Hybrid without re-ranking | Kept as the re-ranker-fault fallback | MRR 0.901 (best), 0.4 s faster, but lower precision (0.625) and fact coverage (0.774) |
| **Hybrid + re-rank + light metadata** | **Chosen** | precision@5 0.713, fact coverage 0.879, groundedness 0.979 (with prompt v2). Cost: 0.4 s and more unnecessary abstentions |
| Bigger re-ranker | Rejected | bge-reranker-base: 4.5 s P50 on this CPU |
| Knowledge graph | Rejected | The relationships that matter (product, version, supersedes) are metadata fields |
| Vector database | Not used | 451 chunks: an exact search takes about 30 ms. At a million chunks this would change to an approximate-nearest-neighbour index with metadata filtering |

## Known limits
- Multi-source recall@5 is 0.667 in every variant: second-half questions answered by general policy pages are missed (P4-5).
- The re-ranker score is a weaker abstention signal than hoped (5 of 32 answerable dev questions fall below the cutoff).
- Dev numbers use an unvalidated LLM judge from the same model family as the answer model.
