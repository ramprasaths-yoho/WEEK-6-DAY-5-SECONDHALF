# Semantic Document Search

FastAPI service that indexes PDF / Word / TXT documents into a vector database and answers natural-language queries with the most relevant chunks, including source and page.

## Architecture

```mermaid
flowchart LR
    U[User / Web UI] -->|POST /search| API[FastAPI]
    U -->|POST /documents| API
    API --> P[Parser: PDF / DOCX / TXT]
    P --> C[Chunker]
    C --> E[Embedding model - loaded at startup]
    E --> V[(Vector DB + metadata)]
    API -->|query embedding| E
    E -->|top_k + filters| V
    V --> API
```

## Setup

```bash
git clone https://github.com/ramprasaths-yoho/<repo>.git
cd <repo>
python -m venv .venv && .venv\Scripts\activate      # Windows
pip install -r requirements.txt
cp .env.example .env                                 # set API_KEY, CHUNK_SIZE, model, DB settings
uvicorn app.main:app --reload
```

Web UI: http://localhost:8000/ui/  ·  Swagger: http://localhost:8000/docs

## How to index

```bash
# one document
curl -X POST http://localhost:8000/documents -H "X-API-Key: $API_KEY" -F "file=@docs/handbook.pdf"

# a whole folder
python index_docs.py docs/ --api-key $API_KEY
```

Updating a document: `DELETE /documents/{source}` then upload the new version (or re-run `index_docs.py --reset` after changing chunk size / model).

## API examples

```bash
curl -X POST http://localhost:8000/search -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d '{"query": "what is the refund policy?", "top_k": 5, "filters": {"doc_type": "pdf"}, "min_score": 0.3}'

curl http://localhost:8000/documents -H "X-API-Key: $API_KEY"
curl -X DELETE http://localhost:8000/documents/handbook.pdf -H "X-API-Key: $API_KEY"
curl http://localhost:8000/health
```

## Evaluation

20 queries in `eval_queries.json`, each with an expected source document and page.

```bash
python evaluate.py --label "A: 500 chars" --chunk-size 500 --model all-MiniLM-L6-v2
python evaluate.py --label "B: 800 chars" --chunk-size 800 --model all-MiniLM-L6-v2
```

Experiment table (paste from `experiments.md`):

| label | chunk_size | model | hit@1 | hit@3 | hit@5 | mrr | p50_ms |
|---|---|---|---|---|---|---|---|
| A | | | | | | | |
| B | | | | | | | |

### Worst-3 query analysis

| Query | Expected | Got | Root cause | Fix |
|---|---|---|---|---|
| | | | chunking / embedding / metadata | |
| | | | | |
| | | | | |

## Limitations

- Scanned PDFs without OCR produce no text.
- Pure semantic search can miss exact keywords, IDs and numbers (consider hybrid search with BM25).
- Chunk boundaries can split an answer across two chunks.
- Quality depends on the embedding model; English-focused models do poorly on other languages.
- Updating a document means delete + re-index; there is no incremental diff.
- Single API key, no per-user access control.
