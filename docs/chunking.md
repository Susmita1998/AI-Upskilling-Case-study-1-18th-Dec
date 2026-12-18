# Chunking strategy (R4)

Written before the first index was built. Chunk sizes below are the starting values from the plan; they are checked against the
corpus profile (`results/corpus_profile.md`) and only changed in Phase 4 on the **dev** split.

| Source | Split on | Max size | Overlap | Why |
|---|---|---|---|---|
| Manual | Numbered section heading (`5. Factory reset`). A numbered procedure is never split unless it alone exceeds the limit. The **Error codes** table is cut into **one chunk per row**, each carrying the header `Code \| Meaning \| Action`. | 450 tokens | 50, only when a section has to be split | Manuals average 586 tokens (11 of 12 exceed the 512-token embedding limit). Agents search by exact code, so one row per chunk keeps look-alike codes (E-4012 / E-4021) in different chunks and makes the table row the unit that is retrieved and cited. Splitting a procedure mid-way would let the assistant cite half a reset procedure. |
| Release note | Whole note (they are ~68 tokens). If one ever exceeds the limit: split on its headings. | 450 | 50 | Notes are short; one chunk keeps *New / Fixed / Known issues* of one version together. |
| Wiki | `##` headings; sections under 60 tokens are merged into the previous one. | 300 | 30 | Median page is 76 tokens, so most pages are one chunk. |
| Ticket | One chunk = **symptom + resolution summary**. The full thread is stored in the document record but not indexed. | whole (median 56) | none | The thread contains wrong early guesses; indexing it would retrieve the wrong fix. |

## Metadata prefix
Every chunk's indexed text starts with `[product | version | document title | section path]` (about 30 tokens), because the same
fact ("hold reset for N seconds") differs between versions and products. The raw text (without prefix) is what gets quoted for citations.
Access level, status, date and `supersedes` are carried on each chunk for filtering and conflict handling.

## Limits and checks (tests/test_chunk.py)
- No chunk's indexed text exceeds 512 tokens (bge-small tokenizer; e5-small-v2 and bge-base share the BERT uncased vocabulary), because text beyond the limit is silently cut off by the embedding model. Chunker budget is 450 minus 40 tokens of prefix.
- Numbered procedures are intact; each error-code row has its header and its full Action cell; look-alike codes are in separate chunks; tickets are single chunks; long sections split with overlap only when needed.
- Known limitation: manual section headings are recognised by a layout heuristic (numbered, short, no trailing full stop). That is enough for this synthetic corpus; real PDFs would need a layout-aware parser.

## Result on this corpus
307 documents become 451 chunks (manual 156, release note 15, wiki 60, ticket 220); the longest indexed chunk is 192 tokens.
