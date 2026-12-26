#!/usr/bin/env python3
"""s64_custom_queue.py — THE CUSTOM-BOARD ADAPTER QUEUE (S64, the user's
directive: custom job boards "fold into that track to create adapt one-off
queuing up").

Reads the tech-directory report's custom / custom_unknown companies,
fetches each careers page through the rotating Netlify edge proxies (the
S63 CDN-POP egress law — many of these boards wall datacenter/sandbox
egresses), FINGERPRINTS the page for the underlying platform, and writes
ingest/data/tech_directory/adapter_queue.json — the durable one-off
adapter queue: which board runs which platform, which known adapter
covers it, and which need a bespoke one-off.

The fingerprint classes:
  known-ats   — the careers HTML links out to a platform the FETCHERS
               already cover (workday/greenhouse/lever/ashby/smart-
               recruiters/bamboohr/personio/teamtailor/rippling)
  phenom      — Phenom People SPA (ptags/phm; the Netflix class)
  avature     — Avature portal (careers.<co> with avature assets)
  eightfold   — eightfold.ai SPA
  icims / successfactors / pageup / taleo / brassring
  js-app      — a React/Next/Angular SPA (needs the XHR research)
  static-html — plain links (the generic html-links adapter may work)

Usage:
  python3 scripts/s64_custom_queue.py [--budget 900] [--refresh]
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
REPORT = REPO / "ingest/data/tech_directory/report.json"
QUEUE = REPO / "ingest/data/tech_directory/adapter_queue.json"

EDGE_PROXIES = [
    "https://jsr-edge-proxy-ariellebridget3.netlify.app/proxy",
    "https://jsr-edge-proxy-tonosuman293.netlify.app/proxy",
]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}

# platform → regex signature (first hit wins; ordered by specificity)
SIGNS: list[tuple[str, str]] = [
    ("workday", r"myworkdayjobs\.com|wd\d\.myworkdayjobs"),
    ("greenhouse", r"(?:job-)?boards\.greenhouse\.io|grnhse_"),
    ("lever", r"jobs\.lever\.co"),
    ("smartrecruiters", r"smartrecruiters\.com|careers\.smartrecruiters"),
    ("ashby", r"ashbyhq\.com|jobs\.ashbyhq"),
    ("bamboohr", r"bamboohr\.com"),
    ("personio", r"personio\.com/jobs|jobs\.personio"),
    ("teamtailor", r"teamtailor\.com"),
    ("rippling", r"rippling\.com/job|jobs\.rippling"),
    ("phenom", r"phenom(?:people)?\.com|ptags|phm-|phenom-tracking"),
    ("avature", r"avature(?:\.net|\.com)"),
    ("eightfold", r"eightfold\.ai"),
    ("icims", r"icims\.com"),
    ("successfactors", r"successfactors\.com|sapsf"),
    ("taleo", r"taleo\.net"),
    ("brassring", r"my\.brassring"),
    ("pageup", r"pageuppeople\.com"),
    ("workable", r"workable\.com|apply\.workable"),
    ("jobvite", r"jobvite\.com"),
    ("recruitee", r"recruitee\.com"),
    ("jobylon", r"jobylon\.com"),
    ("smartjobboard", r"smartjobboard\.com"),
    ("jazzhr", r"jazzhr\.com|apply\.jazzhr"),
    ("recruitingbox", r"recruitingbox"),
]

FETCHERS_COVERED = {"workday", "greenhouse", "lever", "smartrecruiters",
                    "ashby", "bamboohr", "personio", "teamtailor",
                    "rippling"}


def _get_via_proxy(url: str, i: int, timeout: int = 25) -> tuple[int, str]:
    import urllib.parse                                # noqa: PLC0415
    p = EDGE_PROXIES[i % len(EDGE_PROXIES)]
    q = p + "?u=" + urllib.parse.quote(url, safe="")
    req = urllib.request.Request(q, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:                                    # noqa: BLE001
        return 0, ""


def fingerprint(html: str) -> str:
    low = html.lower()
    for plat, sig in SIGNS:
        if re.search(sig, low):
            return plat
    if "__NEXT_DATA__" in html or "id=\"root\"" in html or \
            "id=\"__next\"" in html or "ng-app" in low or \
            "data-react-root" in low:
        return "js-app"
    return "static-html"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=900)
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()

    rep = json.loads(REPORT.read_text())["companies"]
    q = {}
    if QUEUE.exists() and not a.refresh:
        q = json.loads(QUEUE.read_text()).get("boards", {})
    targets = {k: v for k, v in rep.items()
               if v.get("status") in ("custom", "custom_unknown")}
    print(f"[queue] {len(targets)} custom/custom_unknown boards; "
          f"{len(q)} already fingerprinted", flush=True)

    t0 = time.time()
    done = 0
    for i, (name, rec) in enumerate(sorted(targets.items())):
        if name in q and not a.refresh:
            continue
        if time.time() - t0 > a.budget:
            print(f"[queue] budget reached at {i}/{len(targets)}",
                  flush=True)
            break
        url = rec.get("careers_url") or rec.get("homepage") or ""
        if not url:
            continue
        st, body = _get_via_proxy(url, i)
        plat = fingerprint(body) if st == 200 and body else "fetch_error"
        entry = {"name": name, "url": url, "http": st, "platform": plat,
                  "status": rec.get("status"),
                  "adapter": ("FETCHERS:" + plat
                              if plat in FETCHERS_COVERED else ""),
                  "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                               time.gmtime())}
        q[name] = entry
        done += 1
        if done % 10 == 0:
            QUEUE.write_text(json.dumps({"boards": q}, indent=1))
            print(f"[queue] {done} fingerprinted "
                  f"({time.time()-t0:.0f}s)", flush=True)
    QUEUE.write_text(json.dumps({"boards": q}, indent=1))
    import collections                                         # noqa: PLC0415
    plats = collections.Counter(v["platform"] for v in q.values())
    print(f"[queue] done: {len(q)} boards fingerprinted this run; "
          f"platforms: {dict(plats)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
