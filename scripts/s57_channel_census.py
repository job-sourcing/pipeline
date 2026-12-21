#!/usr/bin/env python3
"""S57: measure the two unlocked discovery channels.
(1) Wayback CDX pagination semantics + per-platform page counts.
(2) The full Common Crawl collection census (collinfo.json via the relay)."""
import json, os, re, sys, time
sys.path.insert(0, "/home/z/work/jsr/ingest")
os.chdir("/home/z/work/jsr/ingest")
from jobsearch import vendor_relay as vr

OUT = "/tmp/s57"
os.makedirs(OUT, exist_ok=True)

# ── (2) the CC collection census ────────────────────────────────────────────
r = vr.relay_fetch("https://index.commoncrawl.org/collinfo.json",
                   timeout=90, max_bases=1)
if r["status"] == 200:
    cols = json.loads(r["text"])
    ids = [c["id"] for c in cols]
    print(f"CC collections: {len(ids)}  {ids[:3]} … {ids[-3:]}", flush=True)
    with open(f"{OUT}/cc_collections.json", "w") as f:
        json.dump(ids, f)
else:
    print(f"collinfo FAILED: {r['err']} status={r['status']}", flush=True)

# ── (1) Wayback CDX: page size + page counts per platform ───────────────────
PLATFORMS = [
    ("greenhouse", "boards.greenhouse.io", "path"),
    ("greenhouse-boards", "job-boards.greenhouse.io", "path"),
    ("greenhouse-api", "boards-api.greenhouse.io", "api"),
    ("lever", "jobs.lever.co", "path"),
    ("lever-api", "api.lever.co", "api"),
    ("ashby", "jobs.ashbyhq.com", "path"),
    ("ashby-api", "api.ashbyhq.com", "api"),
    ("bamboohr", "bamboohr.com", "sub"),
    ("icims", "icims.com", "sub"),
    ("workday", "myworkdayjobs.com", "sub-wd"),
    ("taleo", "taleo.net", "sub"),
    ("smartrecruiters", "smartrecruiters.com", "sub"),
    ("personio", "personio.de", "sub"),
    ("teamtailor", "teamtailor.com", "sub"),
    ("jazzhr", "jazz.co", "sub"),
    ("breezy", "breezy.hr", "sub"),
    ("recruitee", "recruitee.com", "sub"),
    ("pinpoint", "pinpointhq.com", "sub"),
    ("workable", "workable.com", "sub"),
    ("ultipro", "ultipro.com", "sub"),
    ("trakstar", "trakstar.com", "sub"),
    ("rippling", "rippling.com", "sub"),
    ("radancy", "radancy.com", "sub"),
]

def cdx(host, page=0, limit=None, fl="original", collapse="urlkey"):
    params = (f"url={host}&matchType=domain&output=json&collapse={collapse}"
              f"&fl={fl}")
    if page:
        params += f"&page={page}"
    if limit:
        params += f"&limit={limit}"
    url = "https://web.archive.org/cdx/search/cdx?" + params
    for attempt in range(3):
        r = vr.relay_fetch(url, timeout=90, max_bases=1)
        if r["status"] == 200:
            try:
                return json.loads(r["text"]), None
            except json.JSONDecodeError as e:
                return None, f"json: {e}"
        if r["status"] == 503:
            time.sleep(5)
            continue
        return None, f"{r['err']} status={r['status']}"
    return None, "exhausted"

if __name__ == "__main__":
    counts = {}
    for name, host, mode in PLATFORMS:
        pages, err = cdx(host)
        if err:
            print(f"{name:<16} {host:<24} ERR {err[:50]}", flush=True)
            counts[name] = None
            continue
        n = pages[0][1] if pages and isinstance(pages[0], list) else "?"
        print(f"{name:<16} {host:<24} pages={n}", flush=True)
        counts[name] = n
    with open(f"{OUT}/wb_pages.json", "w") as f:
        json.dump(counts, f, indent=1)
    # page-size measurement on one platform
    rows, err = cdx("boards.greenhouse.io", page=0, limit=5)
    print(f"\npage-0 limit=5 → {len(rows) if rows else 0} rows, err={err}")
    if rows:
        for r_ in rows[:5]:
            print("  ", r_)
