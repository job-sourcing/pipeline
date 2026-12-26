#!/usr/bin/env python3
"""s63_marquee_probe.py — probe the marquee custom sites' job APIs (the
one-off adapter queue: Apple/Netflix/Adobe/Google/Amazon/Meta per the
HANDOFF). Discovers the JSON endpoints empirically (never assume a shape).

Usage: python3 scripts/s63_marquee_probe.py
"""
from __future__ import annotations

import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept": "application/json,text/html;q=0.9,*/*;q=0.8"}

CANDIDATES = {
    "apple_v1_search_get": ("GET", "https://jobs.apple.com/api/v1/search?page=1&sort=newest", None),
    "apple_v1_search_post": ("POST", "https://jobs.apple.com/api/v1/search",
        {"query": "", "filters": {"postingpostLine": ["post"]}, "page": 1, "sort": "newest"}),
    "amazon_search_json": ("GET", "https://www.amazon.jobs/en/search.json?offset=0&result_limit=10&sort=recent", None),
    "netflix_explore_api": ("GET", "https://explore.jobs.netflix.net/api/jobs?limit=10", None),
    "netflix_jobs_root": ("GET", "https://jobs.netflix.com/", None),
    "adobe_api_search": ("GET", "https://careers.adobe.com/api/search?q=&limit=10", None),
    "adobe_us_jobs": ("GET", "https://careers.adobe.com/us/en/search-results", None),
    "google_careers_api": ("GET", "https://careers.google.com/api/jobs/v1/search?query=&limit=10", None),
    "google_careers_root": ("GET", "https://www.google.com/about/careers/applications/", None),
    "meta_careers_api": ("GET", "https://www.metacareers.com/api/jobs?limit=10", None),
}


def probe(name: str, method: str, url: str, body: dict | None) -> None:
    data = json.dumps(body).encode() if body else None
    hdr = dict(UA)
    if body:
        hdr["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=hdr)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            raw = r.read(700).decode("utf-8", "replace")
            ct = r.headers.get("content-type", "")
            print(f"[{name}] {r.status} ct={ct[:30]} :: {raw[:180]!r}")
    except Exception as e:                                        # noqa: BLE001
        print(f"[{name}] EXC {type(e).__name__}: {str(e)[:110]}")


for name, (m, u, b) in CANDIDATES.items():
    probe(name, m, u, b)
