# Corpus profile

Documents: **307** (tokenizer: bge-small WordPiece; embedding limit 512 tokens)

## Counts and token length by type

| Type | Docs | Mean | Median | P95 | Max | Over 512 |
|---|---|---|---|---|---|---|
| manual | 12 | 586 | 581 | 671 | 671 | 11 |
| release_note | 15 | 68 | 65 | 78 | 89 | 0 |
| wiki | 60 | 78 | 76 | 128 | 174 | 0 |
| ticket | 220 | 56 | 56 | 88 | 103 | 0 |

## Access levels

| Type | public | l1 | l2 | restricted |
|---|---|---|---|---|
| manual | 11 | 1 | 0 | 0 |
| release_note | 15 | 0 | 0 | 0 |
| wiki | 12 | 34 | 8 | 6 |
| ticket | 0 | 177 | 40 | 3 |

## Missing metadata (empty values)

| Field | Docs with empty value |
|---|---|
| doc_id | 0 |
| type | 0 |
| title | 0 |
| product | 0 |
| sku | 0 |
| version | 60 |
| date | 0 |
| supersedes | 305 |
| access | 0 |
| status | 0 |

Note: empty `version` is expected for general wiki pages; empty `supersedes` is the normal case (only two manual pairs are linked).

## Duplicates

- Exact duplicate texts (after normalising case and punctuation): **0**
- Tickets whose symptom+resolution text appears more than once: **0** (templated tickets; counted, not removed, since real desks also have repeats)

## Error-code and SKU frequency

Distinct error codes: **40**. Top 10:

| Code | Mentions |
|---|---|
| E-7021 | 8 |
| E-9301 | 7 |
| E-7110 | 7 |
| E-3021 | 7 |
| E-7010 | 6 |
| E-4330 | 6 |
| E-9010 | 5 |
| E-7230 | 5 |
| E-7402 | 5 |
| E-8105 | 5 |

| SKU | Mentions |
|---|---|
| PG-10 | 35 |
| NB-50 | 25 |
| BC-7 | 22 |
| VX-100 | 19 |
| NB-60 | 18 |
| VX-200 | 17 |
| VX-300 | 14 |
| VX-100E | 3 |

Look-alike pairs to watch in retrieval: E-4012/E-4021, E-7010/E-7110, E-7021/E-7121, VX-100/VX-100E, NB-50/NB-60.

## Product coverage

| Product | manual | release_note | wiki | ticket |
|---|---|---|---|---|
| BC-7 | 1 | 2 | 5 | 19 |
| NB-50 | 2 | 2 | 5 | 34 |
| NB-60 | 1 | 1 | 5 | 17 |
| PG-10 | 2 | 2 | 5 | 15 |
| VM | 1 | 1 | 5 | 22 |
| VX-100 | 2 | 3 | 5 | 42 |
| VX-200 | 2 | 2 | 5 | 35 |
| VX-300 | 1 | 2 | 5 | 33 |
| general | 0 | 0 | 20 | 3 |
