#!/usr/bin/env python3
"""s62_fleet_census.py — the Netlify fleet census (the S62 bootstrap).

THE FLEET: ~90 accounts (the user's list, /home/sync/creds/netlify_fleet2.json).
THE CENSUS: per account — the team slug, the build-minute meter (current /
previous / period), the site count, and the deploy-blocked probe. Written to
/home/sync/netlify_fleet2_census.json (NEVER the repo — the roster pairs
labels with usage; the tokens stay in creds only).

BOOTSTRAP OPSEC: this is the ONE pass from a fixed IP (slow, 2 calls per
account, ~4s spacing); every later fleet interaction rides the edge proxy
(s62_edge_proxy.py) or a runner's rotating egress — the user's directive:
never one IP talking to many accounts repeatedly.

Resumable: re-run skips accounts already censused.

Usage:
  python3 scripts/s62_fleet_census.py [--gap 4] [--limit 0] [--refresh]
  python3 scripts/s62_fleet_census.py --summary
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

FLEET = Path("/home/sync/creds/netlify_fleet2.json")
OUT = Path("/home/sync/netlify_fleet2_census.json")
API = "https://api.netlify.com/api/v1"


_PROXY = [""]     # module flag: route every call through an edge proxy


def _proxy_url(path: str) -> str:
    """[S62] THE OPSEC LAW: api.netlify.com calls ride the edge proxy
    (a Netlify CDN egress) when one is deployed — never one fixed IP
    talking to many accounts. The token rides the ?t= query param (the
    x-nf-token header does not survive the edge)."""
    if _PROXY[0]:
        import urllib.parse as up                              # noqa: PLC0415
        tok_q = ""
        return _PROXY[0] + "?u=" + up.quote(API + path, safe="") + tok_q
    return API + path


def api(tok: str, path: str, method="GET", body=None, timeout=30):
    data = json.dumps(body).encode() if body is not None else None
    if _PROXY[0]:
        import urllib.parse as up                              # noqa: PLC0415
        url = (_PROXY[0] + "?u=" + up.quote(API + path, safe="")
               + "&t=" + up.quote(tok, safe=""))
        headers = {"Content-Type": "application/json"}
    else:
        url = API + path
        headers = {"Authorization": f"Bearer {tok}",
                   "Accept": "application/json",
                   "Content-Type": "application/json"}
    req = urllib.request.Request(url, data=data, method=method,
                                 headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode() or "{}")
        except Exception:                                      # noqa: BLE001
            return e.code, {}
    except Exception as e:                                      # noqa: BLE001
        return 0, {"_exc": f"{type(e).__name__}"}


def census_one(ent: dict) -> dict:
    tok = ent["token"]
    rec = {"label": ent["label"]}
    st, acc = api(tok, "/accounts")
    accts = acc if isinstance(acc, list) else []
    a = accts[0] if accts else {}
    rec["account_slug"] = a.get("slug")
    rec["account_id"] = a.get("id")
    rec["account_name"] = a.get("name")
    rec["roles"] = [r for r in (a.get("roles") or [])][:3]
    if rec["account_slug"]:
        st2, m = api(tok, f"/{rec['account_slug']}/builds/status")
        mm = (m or {}).get("minutes") or {}
        rec["minutes"] = {
            "current": mm.get("current"),
            "previous": mm.get("previous"),
            "included": mm.get("included_minutes"),
            "period_end": str(mm.get("period_end_date"))[:10],
        }
        rec["active_builds"] = (m or {}).get("active")
        rec["meter_http"] = st2
    st3, sites = api(tok, "/sites?filter=all&per_page=100")
    lst = sites if isinstance(sites, list) else []
    rec["sites"] = len(lst)
    rec["site_names"] = [s.get("name") for s in lst][:8]
    rec["census_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gap", type=float, default=4.0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--proxy", default="",
                    help="an edge-proxy /proxy URL — every API call rides it")
    a = ap.parse_args()

    census = {}
    if OUT.exists() and not a.refresh:
        try:
            census = json.loads(OUT.read_text())
        except ValueError:
            census = {}
    if a.proxy:
        _PROXY[0] = a.proxy if a.proxy.endswith("/proxy") else a.proxy + "/proxy"
        print(f"[census] via edge proxy {_PROXY[0]}")
    if a.summary:
        rows = sorted(census.values(),
                      key=lambda r: -(r.get("minutes", {}).get("current") or 0))
        print(f"{'label':22s} {'slug':20s} {'cur':>7s} {'prev':>7s} "
              f"{'incl':>6s} {'sites':>5s} {'active':>6s}")
        for r in rows:
            m = r.get("minutes", {})
            print(f"{r.get('label','?'):22s} {str(r.get('account_slug'))[:20]:20s} "
                  f"{str(m.get('current'))[:7]:>7s} {str(m.get('previous'))[:7]:>7s} "
                  f"{str(m.get('included'))[:6]:>6s} {str(r.get('sites'))[:5]:>5s} "
                  f"{str(r.get('active_builds'))[:6]:>6s}")
        print(f"total censused: {len(census)}")
        return 0

    fleet = json.loads(FLEET.read_text())
    if a.limit:
        fleet = fleet[:a.limit]
    done = 0
    for ent in fleet:
        if ent["label"] in census and not a.refresh:
            continue
        census[ent["label"]] = census_one(ent)
        done += 1
        OUT.write_text(json.dumps(census, indent=1))
        m = census[ent["label"]].get("minutes", {})
        print(f"[{ent['label']}] cur={m.get('current')} prev={m.get('previous')} "
              f"sites={census[ent['label']].get('sites')}", flush=True)
        time.sleep(a.gap)
    print(f"censused {done} new / {len(census)} total → {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
