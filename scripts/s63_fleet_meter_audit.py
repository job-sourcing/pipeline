#!/usr/bin/env python3
"""s63_fleet_meter_audit.py — refresh every fleet account's build-minute METER
through the edge proxies (the opsec law: never one fixed IP -> many accounts)
and diff against the last census baseline.

Purpose (S63): the user reported build minutes depleting "like crazy" —
this measures WHO burned WHAT since the baseline census (2026-12-24), and
lists per-account build history (the recent builds list) for the top
burners, so the depletion's source is named, not guessed.

Usage:
  python3 scripts/s63_fleet_meter_audit.py                # meters + diff
  python3 scripts/s63_fleet_meter_audit.py --builds LABEL#N  # recent builds for one account
  python3 scripts/s63_fleet_meter_audit.py --top 5         # build lists for the 5 biggest deltas
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

FLEET = Path("/home/sync/creds/netlify_fleet2.json")
BASE = Path("/home/sync/netlify_fleet2_census.json")
OUT = Path("/home/sync/netlify_fleet2_meters_s63.json")
PROXIES = [p for p in json.loads(
    Path("/home/sync/netlify_edge_proxies.json").read_text()).values()] \
    if Path("/home/sync/netlify_edge_proxies.json").exists() else []
API = "https://api.netlify.com/api/v1"
_pc = [0]


def proxy_get(path: str, tok: str = "", timeout: int = 40):
    """GET via the rotating edge proxies; token rides ?t= (query param law)."""
    if not PROXIES:
        raise SystemExit("no edge proxies in /home/sync/netlify_edge_proxies.json")
    p = PROXIES[_pc[0] % len(PROXIES)]
    _pc[0] += 1
    url = p["proxy"] + "?u=" + urllib.parse.quote(API + path, safe="") \
        + (("&t=" + urllib.parse.quote(tok, safe="")) if tok else "")
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/131.0",
        "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode() or "{}")
        except Exception:                                      # noqa: BLE001
            return e.code, {}
    except Exception as e:                                     # noqa: BLE001
        return 0, {"_exc": f"{type(e).__name__}: {e}"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--builds", default="", help="label -> recent builds list")
    ap.add_argument("--top", type=int, default=0, help="build lists for N biggest deltas")
    ap.add_argument("--gap", type=float, default=1.0)
    a = ap.parse_args()

    fleet = {e["label"]: e for e in json.loads(FLEET.read_text())}
    base = json.loads(BASE.read_text()) if BASE.exists() else {}

    if a.builds:
        label = a.builds
        ent = fleet[label]
        st, sites = proxy_get("/sites?filter=all&per_page=100", ent["token"])
        lst = sites if isinstance(sites, list) else []
        print(f"[{label}] {len(lst)} sites")
        for s in lst:
            st2, builds = proxy_get(
                f"/sites/{s['id']}/builds?per_page=3", ent["token"])
            rows = builds if isinstance(builds, list) else []
            if rows:
                recent = [(b.get("created_at"), b.get("done"),
                           (b.get("error") or "")[:40])
                          for b in rows[:3]]
                print(f"  site {s.get('name')}: "
                      + " | ".join(str(r) for r in recent))
            time.sleep(0.4)
        return 0

    meters, diffs = {}, []
    for label, ent in fleet.items():
        b = base.get(label, {})
        slug = b.get("account_slug")
        if not slug:
            continue
        st, m = proxy_get(f"/{slug}/builds/status", ent["token"])
        mm = (m or {}).get("minutes") or {}
        cur = mm.get("current")
        bcur = (b.get("minutes") or {}).get("current") or 0
        meters[label] = {"cur": cur, "base": bcur,
                        "delta": (cur or 0) - (bcur or 0),
                        "period_end": str(mm.get("period_end_date"))[:10],
                        "active": (m or {}).get("active")}
        if cur is not None:
            diffs.append((label, (cur) - (bcur), cur, bcur))
        time.sleep(a.gap)

    OUT.write_text(json.dumps(meters, indent=1))
    diffs.sort(key=lambda d: -d[1])
    print(f"{'label':24s} {'delta':>7s} {'cur':>7s} {'base':>7s}  period_end")
    burned = 0
    for label, d, cur, bcur in diffs:
        if d > 0:
            burned += d
            print(f"{label:24s} {d:>7} {cur:>7} {bcur:>7}  "
                  f"{meters[label]['period_end']}")
    print(f"\nTOTAL new minutes since baseline: {burned}")
    zero = [l for l, d, c, b in diffs if d == 0]
    print(f"unchanged: {len(zero)} accounts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
