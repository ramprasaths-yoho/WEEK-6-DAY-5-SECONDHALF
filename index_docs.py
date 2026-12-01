"""Upload every PDF/DOCX/TXT in a folder through POST /documents, then list what is indexed.
Usage: python index_docs.py docs/ --api-key KEY
Re-index after changing CHUNK_SIZE / model: delete old docs first with --reset."""
import argparse
import os
from pathlib import Path

import requests

ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("--base-url", default="http://localhost:8000")
ap.add_argument("--api-key", default=os.getenv("API_KEY", ""))
ap.add_argument("--field", default="file", help="multipart field name used by your upload endpoint")
ap.add_argument("--reset", action="store_true", help="DELETE all existing documents first")
a = ap.parse_args()
H = {"X-API-Key": a.api_key}

if a.reset:
    existing = requests.get(f"{a.base_url}/documents", headers=H).json()
    items = existing.get("documents", existing) if isinstance(existing, dict) else existing
    for d in items:
        src = d["source"] if isinstance(d, dict) else d
        r = requests.delete(f"{a.base_url}/documents/{src}", headers=H)
        print("deleted", src, r.status_code)

for p in sorted(Path(a.folder).iterdir()):
    if p.suffix.lower() not in {".pdf", ".docx", ".txt"}:
        continue
    with open(p, "rb") as f:
        r = requests.post(f"{a.base_url}/documents", files={a.field: (p.name, f)}, headers=H)
    print(p.name, r.status_code, r.text[:120])

print(requests.get(f"{a.base_url}/documents", headers=H).text)
