# 5-minute demo script

| Time | Action |
|---|---|
| 0:00 | Show architecture diagram from the README (30 s) |
| 0:30 | `GET /health` and `GET /documents` - show what is indexed |
| 1:00 | Index a NEW document: `curl -F "file=@new.pdf" .../documents` - point out the returned chunk count |
| 2:00 | Search it via `/ui/` - highlighted snippets, source + page + score |
| 3:00 | Show filters: same query with `doc_type` / `source` filter, and `min_score` |
| 3:45 | Show `experiments.md` - Config A vs B, name the winner and why |
| 4:30 | Worst-3 analysis, limitations |

## Prepared answers

**Why do some results look unrelated?**
Semantic search always returns the nearest vectors, even when nothing is truly relevant - there is no "no match" unless you set `min_score`. Causes: the answer is not in the corpus, chunks are too large/small so meaning is diluted or cut, the embedding model is weak for the domain/language, or filters are missing. Fixes: tune chunk size/overlap, add `min_score`, filter by metadata, use a better model, add hybrid keyword search or a re-ranker.

**How do you update documents?**
Documents are keyed by `source`. To update: `DELETE /documents/{source}` (removes all its chunks), then `POST /documents` with the new file. If chunk size or the embedding model changes, every document must be re-indexed (`index_docs.py --reset`), because vectors from different models/chunkings are not comparable.
