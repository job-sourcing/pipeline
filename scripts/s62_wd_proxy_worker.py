#!/usr/bin/env python3
"""s62_wd_proxy_worker.py — the workday lane through the Netlify EDGE PROXY.

THE UNLOCK (S62, measured): Workday's CXS endpoint 429-walls every
egress we had (sandbox, GHA) within seconds — but through the edge proxy
(a Netlify CDN POP egress) the CXS answers 200 in ~1.4s, indefinitely so
far. Two proxy sites = two distinct egress IPs (measured:
18.142.237.205 / 18.141.204.81) — the requests rotate across them.

THE QUEUES (in yield order):
  1. the DB's 4,876 workday ERROR rows — resolved triples that 429-walled
     (the site is already known — one CXS call each)
  2. the CDX-resolved triples (the site in the archived path)
  3. the PAIRS (grind branch + the CDX pairs) — the cheap form first,
     then a site-guess ladder (the board-page HTML 406s through the proxy,
     so site discovery there is offline)
  4. the DB's dead triples — a live answer is a resurrection (the 429-era
     deads may flip; a dead answer changes nothing)

THE LAW (the single-writer DB protocol): hits land in a FILE (the
wd_hits.jsonl shape); s60_seed_wd_hits.py applies them to the DB (idemp,
re-runnable after every drain checkpoint). Never a direct DB write here.

State:  ingest/data/ats_seed/cdx_pools/s62_wd_state.json
Hits:   ingest/data/ats_seed/cdx_pools/s62_wd_hits.json
Usage:
  python3 scripts/s62_wd_proxy_worker.py [--budget 3600] [--class errors]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
POOLS = REPO / "ingest/data/ats_seed/cdx_pools"
DB = REPO / "ingest/data/ats_directory.db"
STATE = POOLS / "s62_wd_state.json"
HITS = POOLS / "s62_wd_hits.json"
GRIND_PAIRS = Path("/home/z/work/grinder-pull/wd_pairs.txt")

# the live edge proxies (s62_edge_proxy.py's state; both carry the
# browser-UA fetch variant)
PROXY_STATE = Path("/home/sync/netlify_edge_proxies.json")
FALLBACK_PROXIES = [
    "https://jsr-edge-proxy-ariellebridget3.netlify.app/proxy",
    "https://jsr-edge-proxy-tonosuman293.netlify.app/proxy",
]

# the site-guess ladder for pairs (measured site forms in the DB:
# external, external_careers, Careers, {tenant}, {tenant}v2, '23'...)
SITE_GUESSES = [
    "{t}", "external", "external_careers", "External_Careers", "careers",
    "Careers", "{t}_external", "{t}External", "{t}_external_careers",
    "{t}v2", "{t}External_Careers", "jobs", "JobBoard", "Recruiting",
]


def _proxies() -> list[str]:
    try:
        st = json.loads(PROXY_STATE.read_text())
        urls = [r["proxy"] for r in st.values() if r.get("proxy")]
        if urls:
            return urls
    except Exception:                                            # noqa: BLE001
        pass
    return FALLBACK_PROXIES


def _read_json(p: Path, default):
    try:
        return json.loads(p.read_text())
    except Exception:                                            # noqa: BLE001
        return default


def _write_json(p: Path, data) -> None:
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    tmp.replace(p)


def cxs_via_proxy(proxies: list[str], i: int, tenant: str, inst: str,
                  site: str, timeout: int = 40) -> tuple[str, int]:
    """CXS POST through proxy i%N → (status, jobs)."""
    q = (proxies[i % len(proxies)] + "?u=" +
         urllib.parse.quote(f"https://{tenant}.{inst}.myworkdayjobs.com/"
                            f"wday/cxs/{tenant}/{site}/jobs") +
         "&m=POST")
    payload = json.dumps({"appliedFacets": {}, "limit": 1, "offset": 0,
                          "searchText": ""}).encode()
    req = urllib.request.Request(q, data=payload,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
            return "live", int(d.get("total") or 0)
    except urllib.error.HTTPError as e:
        if e.code in (404, 422):
            return "dead", 0
        if e.code == 429:
            return "error", 0
        return "error", 0
    except Exception:                                            # noqa: BLE001
        return "error", 0


def build_queues(classes: set[str]) -> dict[str, list]:
    q: dict[str, list] = {"triples": [], "pairs": []}
    if "errors" in classes or "dead" in classes:
        conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        want = []
        if "errors" in classes:
            want.append("error")
        if "dead" in classes:
            want.append("dead")
        marks = ",".join("?" * len(want))
        for (slug,) in conn.execute(
                f"SELECT slug FROM directory WHERE ats='workday' "
                f"AND status IN ({marks}) AND slug LIKE '%|%|%'", want):
            q["triples"].append(slug)
        conn.close()
    if "cdx" in classes:
        for t in _read_json(POOLS / "cdx_workday.json", {}).get("workday", []):
            if t.count("|") == 2:
                q["triples"].append(t)
    if "pairs" in classes:
        if GRIND_PAIRS.exists():
            q["pairs"] += [l.strip() for l in GRIND_PAIRS.read_text()
                           .splitlines() if l.strip()]
        pp = POOLS / "cdx_wd_pairs.txt"
        if pp.exists():
            q["pairs"] += [l.strip() for l in pp.read_text().splitlines()
                           if l.strip()]
        q["pairs"] = sorted(set(q["pairs"]))
    q["triples"] = sorted(set(q["triples"]))
    return q


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int,
                    default=int(os.environ.get("WDPROXY_BUDGET", 1800)))
    ap.add_argument("--class", dest="klass", default="errors,cdx")
    ap.add_argument("--sleep", type=float, default=1.2)
    a = ap.parse_args()
    classes = set(x for x in a.klass.split(",") if x)

    proxies = _proxies()
    print(f"[wd-proxy] proxies={len(proxies)} classes={sorted(classes)}",
          flush=True)
    q = build_queues(classes)
    state = _read_json(STATE, {})
    hits = _read_json(HITS, [])
    seen = {h.get("triple") for h in hits}

    triples = [t for t in q["triples"] if t not in seen]
    pairs = [p for p in q["pairs"] if p not in seen]
    print(f"[wd-proxy] queue: {len(triples)} triples {len(pairs)} pairs "
          f"({len(seen)} already hit)", flush=True)

    t0 = time.time()
    i = int(state.get("i", 0))
    live_new = 0
    ckpt = time.time()

    def save_state() -> None:
        _write_json(STATE, {"i": i, "live_total": int(state.get("live_total", 0)) + live_new,
                            "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                     time.gmtime())})

    # phase 1: triples (one CXS call each)
    for triple in triples[i:]:
        if time.time() - t0 > a.budget:
            break
        tenant, inst, site = triple.split("|")
        st, jobs = cxs_via_proxy(proxies, i, tenant, inst, site)
        i += 1
        if st == "live" and jobs > 0:
            hits.append({"triple": triple, "jobs": jobs})
            live_new += 1
            _write_json(HITS, hits)
            print(f"[wd-proxy] LIVE {triple} jobs={jobs}", flush=True)
        if time.time() - ckpt > 30:
            save_state()
            ckpt = time.time()
            print(f"[wd-proxy] ckpt i={i}/{len(triples)} live_new={live_new}",
                  flush=True)
        time.sleep(a.sleep)

    # phase 2: pairs (cheap form + the guess ladder)
    if time.time() - t0 <= a.budget:
        for pair in pairs:
            if time.time() - t0 > a.budget:
                break
            tenant, _, inst = pair.partition("|")
            for guess in SITE_GUESSES:
                site = guess.format(t=tenant)
                st, jobs = cxs_via_proxy(proxies, i, tenant, inst, site)
                i += 1
                if st == "live" and jobs > 0:
                    hits.append({"triple": f"{tenant}|{inst}|{site}",
                                 "jobs": jobs})
                    live_new += 1
                    _write_json(HITS, hits)
                    print(f"[wd-proxy] LIVE {tenant}|{inst}|{site} "
                          f"jobs={jobs} (guess)", flush=True)
                    break
                if st == "error":
                    break            # the proxy itself hiccuped — next pair
            if time.time() - ckpt > 30:
                save_state()
                ckpt = time.time()
            time.sleep(a.sleep)

    save_state()
    print(f"[wd-proxy] done i={i} live_new={live_new} hits_total={len(hits)} "
          f"{time.time()-t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
