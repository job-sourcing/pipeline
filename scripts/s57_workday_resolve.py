#!/usr/bin/env python3
"""s57_workday_resolve.py — the wdN-resolution lane (S56's open queue item).

THE PROBLEM: probe_workday needs a triple 'tenant|instance|site'. The crawl
gives the instance (the PAIR form: tenant|wd3) but never the site — the S56
note called this "the workday wdN-resolution lane".

THE S57 FINDING (live-measured): for a subset of tenants **site == tenant**
(the CXS endpoint answers 200 + a total). So the resolution order is:
  1. site = tenant            (the cheap, no-extra-request path)
  2. discovered from the board page's embedded config (board_probe's regexes)
  3. 429 → back off and retry (Workday throttles hard); 404/422 → the form
     is wrong, not the tenant.
Only a LIVE answer with a resolved triple is emitted — a wrong site must
never be seeded (that would dead-classify a live board: the RA16 hazard).

Usage:
  python3 scripts/s57_workday_resolve.py --pairs FILE --out OUT [--limit N]
"""
from __future__ import annotations
import argparse, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor

import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
T = 25
_SITE_PATS = (
    r'"site"\s*:\s*"([A-Za-z0-9_-]{3,60})"',
    r'(?:canonical|href)="?/([A-Za-z0-9_-]{3,60})(?:/|\?|["\' ])',
    r'site\s*=\s*"([A-Za-z0-9_-]{3,60})"',
)


def _discover(tenant: str, inst: str) -> str | None:
    try:
        r = requests.get(
            f"https://{tenant}.{inst}.myworkdayjobs.com/", headers=UA,
            timeout=T)
    except requests.RequestException:
        return None
    if r.status_code != 200:
        return None
    html = r.text or ""
    for pat in _SITE_PATS:
        m = re.search(pat, html)
        if m and not m.group(1).lower().startswith(("en", "en-us", "jobs")):
            return m.group(1)
    return None


def _cxs(tenant: str, inst: str, site: str):
    """→ (status, count): live | dead | error."""
    for attempt in range(3):
        try:
            r = requests.post(
                f"https://{tenant}.{inst}.myworkdayjobs.com/wday/cxs/"
                f"{tenant}/{site}/jobs",
                json={"appliedFacets": {}, "limit": 1, "offset": 0,
                      "searchText": ""},
                headers={"Content-Type": "application/json", **UA},
                timeout=T)
        except requests.RequestException:
            return "error", 0
        if r.status_code == 429:                 # Workday throttles hard
            time.sleep(5 * (attempt + 1))
            continue
        break
    else:
        return "error", 0
    if r.status_code in (404, 422):
        return "dead", 0
    if r.status_code != 200:
        return "error", 0
    try:
        return "live", int(r.json().get("total") or 0)
    except ValueError:
        return "error", 0


def resolve(pair: str):
    tenant, _, inst = pair.partition("|")
    if not inst:
        return pair, None, "error", 0
    # 1. the cheap form: site == tenant
    st, n = _cxs(tenant, inst, tenant)
    if st == "live":
        return pair, f"{tenant}|{inst}|{tenant}", "live", n
    # 2. discover the site from the board page, then re-probe
    site = _discover(tenant, inst)
    if site and site != tenant:
        st2, n2 = _cxs(tenant, inst, site)
        if st2 == "live":
            return pair, f"{tenant}|{inst}|{site}", "live", n2
    return pair, None, st if st != "live" else "error", 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    data = json.load(open(a.pairs))
    pairs = data.get("workday_pair") if isinstance(data, dict) else data
    if a.limit:
        pairs = pairs[:a.limit]
    print(f"resolving {len(pairs)} workday pairs", flush=True)
    live: dict[str, dict] = {}
    stats: dict[str, int] = {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for pair, triple, st, n in ex.map(resolve, pairs):
            stats[st] = stats.get(st, 0) + 1
            if st == "live" and triple:
                live[triple] = {"jobs": n, "company": triple.split("|")[0]}
    print(f"workday: {len(pairs)} → {stats} ({len(live)} live) "
          f"in {time.time()-t0:.0f}s", flush=True)
    if a.out:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        json.dump(live, open(a.out, "w"))
        print(f"wrote {len(live)} live → {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
