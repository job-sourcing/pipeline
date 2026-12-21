#!/usr/bin/env python3
"""S57: Wayback CDX via zenrows — the egress-matrix test for the 10x channel."""
import os, sys, json
sys.path.insert(0, "/home/z/work/jsr/ingest")
os.chdir("/home/z/work/jsr/ingest")
from jobsearch.transport import zenrows_fetch_json

# minimal: count pages for the greenhouse board host (1 request)
for name, url, params in [
    ("wb-count-gh", "https://web.archive.org/cdx/search/cdx",
     {"url": "boards.greenhouse.io", "matchType": "domain",
      "output": "json", "showNumPages": "true"}),
    ("wb-sample-gh", "https://web.archive.org/cdx/search/cdx",
     {"url": "boards.greenhouse.io", "matchType": "domain",
      "output": "json", "collapse": "urlkey", "fl": "original",
      "limit": "5"}),
]:
    try:
        r = zenrows_fetch_json(url, params=params, timeout=90,
                               proxy_country="us")
        print(f"{name}: {json.dumps(r)[:400]}")
    except Exception as e:
        print(f"{name}: ERR {type(e).__name__}: {e}")
