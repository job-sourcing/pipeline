#!/usr/bin/env python3
"""s58_netlify_fleet.py — create the IP-diverse Netlify build fleet.

THE INSIGHT (user): every Netlify build runs in a fresh container with a
fresh IP, and separate sites at different regions give DIFFERENT IPs — so a
rate-limit that stops one IP (Workday's CXS 429s within seconds) never binds
the whole pool. One site = one chain; N sites at different regions = N
parallel chains with different egress IPs.

Per site: create → deploy key (account) → add the key to the private GitHub
repo (read-only) → PATCH the site's repo/build settings → trigger the first
build. Idempotent: an existing site of the same name is reused.

Usage:
  python3 scripts/s58_netlify_fleet.py --create wd-eu --cmd "python3 wd_worker.py" --region eu-west-1
  python3 scripts/s58_netlify_fleet.py --trigger wd-eu
  python3 scripts/s58_netlify_fleet.py --list
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

NP = open("/home/sync/creds/netlify_pat.txt").read().strip()
GH = open("/home/sync/creds/gh_pat.txt").read().strip()
GH_REPO = "strbtwc/jsr-grinder"
GH_REPO_ID = 1506310003
STATE = "/home/sync/netlify_fleet.json"


def api(method: str, path: str, body=None, tok=None, base="https://api.netlify.com/api/v1"):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        f"{base}{path}", data=data, method=method,
        headers={"Authorization": f"Bearer {tok or NP}",
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        return e.code, (json.loads(raw) if raw.strip().startswith("{") else raw)
    except Exception as e:                                   # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"


def gh(method: str, path: str, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        f"https://api.github.com{path}", data=data, method=method,
        headers={"Authorization": f"token {GH}",
                 "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:200]
    except Exception as e:                                   # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"


def load_state() -> dict:
    try:
        return json.loads(open(STATE).read())
    except Exception:                                        # noqa: BLE001
        return {}


def save_state(d: dict) -> None:
    json.dump(d, open(STATE, "w"), indent=1)


def create(name: str, cmd: str, region: str, branch: str = "grind") -> dict:
    st, body = api("POST", "/sites",
                   {"name": name, **({"region": region} if region else {})})
    if st not in (200, 201):
        print(f"[{name}] create HTTP {st}: {str(body)[:160]}")
        if st == 422:            # name taken → adopt it
            st2, sites = api("GET", "/sites?per_page=100")
            for s in (sites if isinstance(sites, list) else []):
                if s.get("name") == name:
                    body = s
                    break
        else:
            return {}
    site_id = body.get("id")
    print(f"[{name}] site {site_id} region={body.get('region') or region}")
    # deploy key
    stk, key = api("POST", "/deploy_keys", {"key_name": name})
    pub = (key or {}).get("public_key") if isinstance(key, dict) else ""
    kid = (key or {}).get("id") if isinstance(key, dict) else ""
    if not pub:
        print(f"[{name}] deploy key failed: {stk} {str(key)[:120]}")
        return {}
    ghk, _ = gh("POST", f"/repos/{GH_REPO}/keys",
                {"title": f"netlify-{name}", "key": pub, "read_only": True})
    print(f"[{name}] deploy key {kid} → github {ghk}")
    pk, pres = api("PATCH", f"/sites/{site_id}",
                   {"repo": {"id": GH_REPO_ID, "provider": "github",
                             "repo_path": GH_REPO, "repo_branch": branch,
                             "dir": ".", "cmd": cmd,
                             "deploy_key_id": kid},
                    "build_settings": {"cmd": cmd, "dir": ".", "branch": "main"}})
    bs = (pres or {}).get("build_settings") or {} if isinstance(pres, dict) else {}
    print(f"[{name}] patched {pk} cmd={bs.get('cmd')} key={bs.get('deploy_key_id')}")
    rec = {"id": site_id, "name": name, "region": body.get("region"),
           "cmd": cmd, "key_id": kid, "url": body.get("url")}
    state = load_state()
    state[name] = rec
    save_state(state)
    return rec


def trigger(name: str) -> None:
    state = load_state()
    rec = state.get(name)
    if not rec:
        print(f"[{name}] unknown site")
        return
    st, body = api("POST", f"/sites/{rec['id']}/builds", {"branch": "grind"})
    print(f"[{name}] trigger HTTP {st} deploy={body.get('deploy_id') if isinstance(body, dict) else body}")


def status(name: str) -> None:
    state = load_state()
    rec = state.get(name)
    if not rec:
        print(f"[{name}] unknown site")
        return
    st, dps = api("GET", f"/sites/{rec['id']}/deploys?per_page=3")
    for d in (dps if isinstance(dps, list) else [])[:3]:
        print(f"[{name}] {d.get('id')[:8]} {d.get('state')} "
              f"{d.get('created_at', '')[:19]} {(d.get('error_message') or '')[:60]}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--create", nargs=2, metavar=("NAME", "CMD"))
    ap.add_argument("--region", default="")
    ap.add_argument("--trigger", default="")
    ap.add_argument("--status", default="")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.create:
        create(a.create[0], a.create[1], a.region)
    if a.trigger:
        trigger(a.trigger)
    if a.status:
        status(a.status)
    if a.list:
        for n, r in load_state().items():
            print(f"  {n:<18} {r.get('id')} region={r.get('region')} "
                  f"cmd={r.get('cmd')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
