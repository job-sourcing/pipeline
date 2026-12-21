#!/usr/bin/env python3
"""S57: the relay-egress reachability test for the blocked enumeration channels
(Wayback CDX + CC collinfo) — the egress-matrix law applied to discovery."""
import json, os, sys, urllib.request, urllib.error

BASE = os.environ.get("NETLIFY_RELAY_URLS", "").split(",")[0].strip()
TOK = os.environ.get("NETLIFY_RELAY_TOKEN", "").strip()


def relay(url, timeout=90, method="GET"):
    job = {"url": url, "engine": "fetch", "method": method}
    req = urllib.request.Request(
        f"{BASE}/api/scrape",
        data=json.dumps({"jobs": [job], "result_mode": "inline"}).encode(),
        method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {TOK}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            w = json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return f"wrapper-http{e.code}"
    except Exception as e:
        return f"wrapper-{type(e).__name__}"
    res = (w.get("results") or [{}])[0]
    status = res.get("status")
    body = res.get("body") or res.get("text") or ""
    err = res.get("error") or ""
    return f"status={status} err={err!r} len={len(body)} head={body[:180]!r}"


if __name__ == "__main__":
    if not (BASE and TOK):
        sys.exit("relay env missing (source ingest/.env)")
    tests = [
        ("wb-cdx-domain", "https://web.archive.org/cdx/search/cdx?url=boards.greenhouse.io&matchType=domain&output=json&collapse=urlkey&fl=original&limit=5"),
        ("wb-cdx-prefix", "https://web.archive.org/cdx/search/cdx?url=boards.greenhouse.io/&matchType=prefix&output=json&collapse=urlkey&fl=original&limit=5"),
        ("wb-cdx-count", "https://web.archive.org/cdx/search/cdx?url=jobs.lever.co&matchType=domain&output=json&showNumPages=true"),
        ("cc-collinfo", "https://index.commoncrawl.org/collinfo.json"),
        ("cc-cdx-api", "https://index.commoncrawl.org/CC-MAIN-2026-51-index?url=boards.greenhouse.io/*&output=json&limit=3"),
        ("personio", "https://www.personio.de/routing/api/front/jobs"),
        ("smartr", "https://www.smartrecruiters.com/api/v1/companies?limit=1"),
    ]
    for name, url in tests:
        print(f"{name:<14} {relay(url)}", flush=True)
