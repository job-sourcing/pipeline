#!/usr/bin/env python3
"""S57: the working relay route + the Wayback CDX test (the 10x channel).

Finding: the per-deploy NETLIFY_RELAY_URLS are dead (site-not-found) but the
PRODUCTION site URL + NETLIFY_SCRAPER_TOKEN answer, with NO 32KB inline cap
(520KB returned for the greenhouse board API). This script pins the route
and tests the blocked discovery channels through it."""
import json, os, sys, time, urllib.request, urllib.error

BASE = os.environ.get("NETLIFY_SCRAPER_URL", "").strip().rstrip("/")
TOK = os.environ.get("NETLIFY_SCRAPER_TOKEN", "").strip()


def relay(url, timeout=90, method="GET", headers=None):
    job = {"url": url, "engine": "fetch", "method": method}
    if headers:
        job["headers"] = headers
    req = urllib.request.Request(
        f"{BASE}/api/scrape",
        data=json.dumps({"jobs": [job], "result_mode": "inline"}).encode(),
        method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {TOK}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        w = json.loads(r.read().decode("utf-8", "replace"))
    res = (w.get("results") or [{}])[0]
    return res.get("status"), (res.get("content") or res.get("body") or ""), res.get("error") or ""


if __name__ == "__main__":
    if not (BASE and TOK):
        sys.exit("NETLIFY_SCRAPER_URL / NETLIFY_SCRAPER_TOKEN missing")
    tests = [
        ("wb-count-gh", "https://web.archive.org/cdx/search/cdx?url=boards.greenhouse.io&matchType=domain&output=json&showNumPages=true"),
        ("wb-sample-gh", "https://web.archive.org/cdx/search/cdx?url=boards.greenhouse.io&matchType=domain&output=json&collapse=urlkey&fl=original&limit=8"),
        ("wb-count-lever", "https://web.archive.org/cdx/search/cdx?url=jobs.lever.co&matchType=domain&output=json&showNumPages=true"),
        ("wb-count-ashby", "https://web.archive.org/cdx/search/cdx?url=jobs.ashbyhq.com&matchType=domain&output=json&showNumPages=true"),
        ("wb-count-bamboo", "https://web.archive.org/cdx/search/cdx?url=bamboohr.com&matchType=domain&output=json&showNumPages=true"),
        ("cc-collinfo", "https://index.commoncrawl.org/collinfo.json"),
        ("cc-cdx-gh", "https://index.commoncrawl.org/CC-MAIN-2026-51-index?url=boards.greenhouse.io/*&output=json&limit=3"),
        ("personio-de", "https://www.personio.de/routing/api/front/jobs"),
        ("smartr-co", "https://www.smartrecruiters.com/api/v1/companies?limit=1"),
        ("yc-companies", "https://www.workatastartup.com/companies"),
    ]
    for name, url in tests:
        t0 = time.time()
        try:
            status, body, err = relay(url)
            print(f"{name:<15} status={status} len={len(body)} err={err[:40]!r} "
                  f"head={body[:160]!r} {time.time()-t0:.1f}s", flush=True)
        except Exception as e:
            print(f"{name:<15} EXC {type(e).__name__}: {str(e)[:120]}", flush=True)
