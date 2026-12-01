"""
Retrieval evaluation for the Semantic Document Search API.

Calls POST /search for every query in eval_queries.json, computes
hit@1/3/5 and MRR, prints the 3 worst queries with a suggested fix,
and appends a row to experiments.csv / experiments.md.

Usage:
  python evaluate.py --label "A: 500 chars, MiniLM" --chunk-size 500 --model all-MiniLM-L6-v2
  (re-index with a different chunk size / model, then)
  python evaluate.py --label "B: 800 chars, MiniLM" --chunk-size 800 --model all-MiniLM-L6-v2
"""
import argparse
import csv
import json
import os
import statistics
import time
from datetime import datetime
from pathlib import Path

import requests

TOP_K = 5
FIELDS = ["label", "chunk_size", "model", "hit@1", "hit@3", "hit@5", "mrr", "p50_ms", "queries", "timestamp"]


def field(hit: dict, name: str):
    """Read a field from the hit itself or from its metadata/payload dict."""
    if name in hit:
        return hit[name]
    return (hit.get("metadata") or hit.get("payload") or {}).get(name)


def norm(src):
    return os.path.basename(str(src)).lower() if src else None


def search(base, api_key, query, top_k=TOP_K):
    t0 = time.perf_counter()
    r = requests.post(
        f"{base}/search",
        json={"query": query, "top_k": top_k},
        headers={"X-API-Key": api_key},
        timeout=30,
    )
    r.raise_for_status()
    ms = (time.perf_counter() - t0) * 1000
    data = r.json()
    hits = data["results"] if isinstance(data, dict) else data
    return hits, ms


def rank_of(hits, exp_source, exp_page, tol):
    """1-based rank of the first hit with the expected source (and page); None if absent."""
    for i, h in enumerate(hits, 1):
        if norm(field(h, "source")) != norm(exp_source):
            continue
        page = field(h, "page")
        if exp_page is None or page is None or abs(int(page) - int(exp_page)) <= tol:
            return i
    return None


def diagnose(hits, q):
    """Heuristic suggestion for why a query failed."""
    exp = norm(q["source"])
    sources = [norm(field(h, "source")) for h in hits]
    if exp in sources:
        return "CHUNKING - right document retrieved but wrong page/chunk; try a different chunk size/overlap."
    types = {field(h, "doc_type") for h in hits}
    if q.get("doc_type") and q["doc_type"] not in types:
        return "METADATA - results come from other doc types; apply a doc_type/source filter."
    return "EMBEDDING - expected document absent from top results; try a stronger/multilingual model or rewrite query."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:8000")
    ap.add_argument("--api-key", default=os.getenv("API_KEY", ""))
    ap.add_argument("--queries", default="eval_queries.json")
    ap.add_argument("--label", required=True)
    ap.add_argument("--chunk-size", default="")
    ap.add_argument("--model", default="")
    ap.add_argument("--page-tolerance", type=int, default=0, help="allow +/- N pages")
    args = ap.parse_args()

    queries = json.loads(Path(args.queries).read_text(encoding="utf-8"))
    if any("TODO" in q["query"] or "TODO" in str(q["source"]) for q in queries):
        raise SystemExit("Fill in eval_queries.json (replace every TODO) first.")

    rows, latencies = [], []
    for q in queries:
        hits, ms = search(args.base_url, args.api_key, q["query"])
        latencies.append(ms)
        rows.append({"q": q, "hits": hits, "rank": rank_of(hits, q["source"], q.get("page"), args.page_tolerance)})

    n = len(rows)
    hit = lambda k: sum(1 for r in rows if r["rank"] and r["rank"] <= k) / n
    mrr = sum(1 / r["rank"] for r in rows if r["rank"]) / n
    p50 = statistics.median(latencies)

    print(f"\n{args.label}\n{'-' * 50}")
    print(f"hit@1 {hit(1):.2f} | hit@3 {hit(3):.2f} | hit@5 {hit(5):.2f} | MRR {mrr:.2f} | p50 {p50:.0f} ms | n={n}")

    # per-query results
    Path("results").mkdir(exist_ok=True)
    safe = "".join(c if c.isalnum() else "_" for c in args.label)[:40]
    with open(f"results/{safe}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["query", "expected_source", "expected_page", "rank", "top1_source", "top1_page", "top1_score"])
        for r in rows:
            t = r["hits"][0] if r["hits"] else {}
            w.writerow([r["q"]["query"], r["q"]["source"], r["q"].get("page"), r["rank"] or "miss",
                        field(t, "source"), field(t, "page"), field(t, "score")])

    # 3 worst queries: misses first, then deepest rank
    worst = sorted(rows, key=lambda r: (r["rank"] is not None, -(r["rank"] or 0)))[:3]
    print("\n3 worst queries")
    for r in worst:
        print(f"\n* \"{r['q']['query']}\"  expected {r['q']['source']} p{r['q'].get('page')}  -> rank {r['rank'] or 'MISS'}")
        for h in r["hits"][:3]:
            print(f"    got {field(h, 'source')} p{field(h, 'page')} score={field(h, 'score')}")
        print("    fix:", diagnose(r["hits"], r["q"]))

    # experiment table
    new = not Path("experiments.csv").exists()
    with open("experiments.csv", "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow({"label": args.label, "chunk_size": args.chunk_size, "model": args.model,
                    "hit@1": f"{hit(1):.2f}", "hit@3": f"{hit(3):.2f}", "hit@5": f"{hit(5):.2f}",
                    "mrr": f"{mrr:.2f}", "p50_ms": f"{p50:.0f}", "queries": n,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M")})

    with open("experiments.csv", encoding="utf-8") as f:
        data = list(csv.DictReader(f))
    md = ["| " + " | ".join(FIELDS) + " |", "|" + "---|" * len(FIELDS)]
    md += ["| " + " | ".join(d[c] for c in FIELDS) + " |" for d in data]
    Path("experiments.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\nSaved: results/, experiments.csv, experiments.md")


if __name__ == "__main__":
    main()
