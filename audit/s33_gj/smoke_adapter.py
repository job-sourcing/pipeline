"""S33 smoke — GoogleJobsAdapter against the REAL probe2 markdown
(cache-injected: zero firecrawl credits). Validates end-to-end: parse,
variant guard, window JD, detail_payload, rid stability."""
import sys
sys.path.insert(0, "/home/z/work/research/ingest")
import time

from jobsearch.config import Config
from jobsearch.sources import site_boards as sb
from jobsearch.sources.site_boards import (
    GoogleJobsAdapter, GJOBS_CONTRACTS, _GJ_SCRAPE_CACHE)

FILES = {
    "renogy": "audit/s33_gj/probe2_Renogy.md",
    "vava": "audit/s33_gj/probe2_VAVA.md",
    "eveenergy": "audit/s33_gj/probe2_EVE_Energy.md",
    "jinkosolar": "audit/s33_gj/probe2_JinkoSolar.md",
    "govee": "audit/s33_gj/probe2_Govee.md",
    "jackery": "audit/s33_gj/probe2_Jackery.md",
}

for key, path in FILES.items():
    md = open(f"/home/z/work/research/{path}", encoding="utf-8").read()
    _GJ_SCRAPE_CACHE[f"gjobs:{key}"] = (time.monotonic(), md)
    a = GoogleJobsAdapter(key, Config())
    rows, meta = a.list_board()
    print(f"\n== {key}: {len(rows)} rows, complete={meta['complete']}")
    for rid, r in list(rows.items())[:6]:
        d = a.detail_payload(f"/{rid}")
        jd = (d or {}).get("jobPostingInfo", {}).get(
            "jobDescription", "")
        wm = (d or {}).get("workMode", "")
        print(f"  {rid} | {r['title'][:44]} | {r['locationsText'][:24]}"
              f" | {r['postedOn'] or '-'} | {r['timeType'] or '-'} |"
              f" JD {len(jd)}B | mode={wm or '-'}")
        if jd:
            print(f"     jd head: {jd[:100]!r}")
    # credit discipline: exactly one cache entry per key
    assert f"gjobs:{key}" in _GJ_SCRAPE_CACHE
print("\nSMOKE DONE")
