#!/usr/bin/env python3
"""S55-B — the missing-source-class live probes (the 'exhaust publicly' axis).

Probes the NEVER-COVERED public source classes from this sandbox
(curl-cffi chrome131 impersonation + plain urllib fallback), records
status / body shape / board-signature, and emits a verdict line per
source: reachable-no-key / reachable-key / cf-walled / geo-walled /
dead / defunct. Output feeds AUDIT-S55.md §missing-classes.
"""
from __future__ import annotations

import json
import re
import urllib.request

try:
    from curl_cffi import requests as cr
except ImportError:
    cr = None

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}

PROBES = [
    # (name, url, expect-marker regex for 'is this a jobs page/API')
    ("monster", "https://www.monster.com/jobs/search?q=product+manager&where=United+States",
     r"job|position|Search Jobs"),
    ("careerbuilder", "https://www.careerbuilder.com/jobs?keywords=product+manager&location=US",
     r"job|position|Save"),
    ("simplyhired", "https://www.simplyhired.com/search?q=product+manager&l=United+States",
     r"job|position|Remote"),
    ("calcareers", "https://www.jobs.ca.gov/CalCareer/Search?kwd=product+manager",
     r"job|position|CalCareer"),
    ("nycjobs", "https://cityjobs.nyc.gov/",
     r"job|position|NYC"),
    ("eures", "https://ec.europa.eu/esco/api/search?uri=http://data.europa.eu/esco/occupation&language=en&textLimit=200&text=engineer",
     r"_embedded|results"),
    ("workingnomads", "https://www.workingnomads.com/api/exposed_jobs/",
     r"company|jobs"),
    ("workingnomads_html", "https://www.workingnomads.com/jobs?category=development",
     r"job|company"),
    ("justremote", "https://justremote.co/remote-jobs",
     r"job|Remote Jobs"),
    ("remoteco_html", "https://remote.co/remote-jobs/",
     r"job|Remote"),
    ("dailyremote", "https://dailyremote.com/remote-jobs",
     r"job|Remote"),
    ("jobspresso", "https://jobspresso.co/remote-work/",
     r"job|Remote"),
    ("skipthedrive", "https://skipthedrive.com/",
     r"job|Remote"),
    ("weworkfromanywhere", "https://weworkremotely.com/remote-jobs",  # sanity: covered already
     r"job|Remote"),
    ("eurotechjobs", "https://www.eurotechjobs.com/",
     r"job|tech"),
    ("reed_uk", "https://www.reed.com/api/150/jobs?keywords=engineer",
     r"jobID|results"),
]


def probe(name: str, url: str, marker: str) -> None:
    body, status, kind = "", None, "?"
    if cr is not None:
        try:
            r = cr.get(url, impersonate="chrome131", timeout=25)
            status, body = r.status_code, r.text
            kind = "curl-cffi"
        except Exception as e:
            body, status = f"exc:{type(e).__name__}", None
    if status is None:
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=25) as resp:
                status, body = resp.status, resp.read(400_000).decode(
                    "utf-8", "replace")
            kind = "urllib"
        except urllib.error.HTTPError as h:
            status, body = h.code, h.read()[:2000].decode("utf-8", "replace")
            kind = "urllib"
        except Exception as e:
            body, status = f"exc:{type(e).__name__}", None
            kind = "urllib"
    sig = ""
    if isinstance(body, str):
        m = re.search(marker, body[:40000], re.I)
        sig = "MARKER" if m else "no-marker"
        cf = ("CF-challenge" if "Just a moment" in body[:4000]
              or "__cf_chl" in body[:4000] else "")
        geo = ("geo-block" if "not available in your" in body[:8000].lower()
               or "access denied" in body[:8000].lower() else "")
        print(f"{name:22s} {kind:9s} HTTP {status} len={len(body):>7} "
              f"{sig:10s} {cf} {geo}")
    else:
        print(f"{name:22s} {kind} exc body={body[:60]}")


def main() -> None:
    for name, url, marker in PROBES:
        probe(name, url, marker)


if __name__ == "__main__":
    main()
