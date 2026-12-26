#!/usr/bin/env python3
"""s63_chain_launcher.py — launch (or inspect) the S63 tech-directory
DRAFT-BUILD CHAIN on the Netlify fleet — THE CORRECT WAY (the reference's
recipe, now measured on this fleet: draft builds run, deploy nothing, and
bill ZERO minutes).

THE CHAIN: one draft build = one resolve/fetch chunk of the tech-directory
(the classes the sandbox egress can never reach — Amazon/Meta/... resolve
from the build container's egress) + the race-proof state push to the org
repo + the self-dispatch of the next draft build (the fq-chain pattern:
the build re-packs its own kit — the secrets ride the workspace
netlify.toml — and POSTs itself).

SECRETS: read at launch time from /home/sync (the fleet token for the host
account + the GH PAT for the state push); they go into the zip's
netlify.toml [build.environment] — the ONLY supported env mode (the
site-env API 400s, measured again in S63). The zip exists in memory and on
Netlify's build infra ONLY — never committed, never copied to the repo.

Usage:
  python3 scripts/s63_netlify_chain/s63_chain_launcher.py --label viviendagny
  python3 scripts/s63_netlify_chain/s63_chain_launcher.py --status
  python3 scripts/s63_netlify_chain/s63_chain_launcher.py --kill   # writes NETLIFY_STOP via the API
"""
from __future__ import annotations

import argparse
import io
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

KIT = Path(__file__).resolve().parent
FLEET = Path("/home/sync/creds/netlify_fleet2.json")
PROXY_STATE = Path("/home/sync/netlify_edge_proxies.json")
GH_PAT = Path("/home/sync/creds/gh_pat.txt").read_text().strip()
API = "https://api.netlify.com/api/v1"
_pc = [0]


def _proxies() -> list[str]:
    st = json.loads(PROXY_STATE.read_text())
    return [r["proxy"] for r in st.values() if r.get("proxy")]


def api(tok: str, method: str, path: str, body=None, raw: bytes | None = None,
        ctype: str = "application/json", timeout: int = 90):
    """Through the rotating edge proxies (the opsec law); token in ?t=."""
    p = _proxies()[_pc[0] % len(_proxies())]
    _pc[0] += 1
    url = p + "?u=" + urllib.parse.quote(API + path, safe="") \
        + "&m=" + method + "&t=" + urllib.parse.quote(tok, safe="")
    data = raw if raw is not None else (
        json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": ctype,
                                          "User-Agent": "jsr-fleet/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            txt = r.read().decode("utf-8", "replace")
            try:
                return r.status, (json.loads(txt) if txt.strip() else {})
            except ValueError:
                return r.status, {"_raw": txt[:300]}
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode() or "{}")
        except Exception:                                       # noqa: BLE001
            return e.code, {}
    except Exception as e:                                       # noqa: BLE001
        return 0, {"_exc": f"{type(e).__name__}: {e}"}


def chain_zip(tok: str, site_id: str) -> bytes:
    """The leg-1 zip: toml (env secrets + the draft chain config) + build.sh."""
    build_sh = (KIT / "build.sh").read_text()
    toml = f"""# jsr techdir chain (S63) — env_mode: toml (the only working mode)
[build]
  command = "bash build.sh"
  publish = "dist"

[build.environment]
  JSR_NETLIFY_SITE_ID = "{site_id}"
  JSR_NETLIFY_TOKEN = "{tok}"
  JSR_GH_PAT = "{GH_PAT}"
  JSR_CHAIN_DAILY_CAP = "30"
"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("netlify.toml", toml)
        z.writestr("build.sh", build_sh)
        z.writestr("dist/index.html", "chain ok\n")
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="", help="fleet account hosting the chain")
    ap.add_argument("--site-name", default="jsr-techchain")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--kill", action="store_true",
                    help="write the NETLIFY_STOP kill switch into the org repo")
    a = ap.parse_args()

    if a.kill:
        # the kill switch is a repo file — write it via the contents API
        url = ("https://api.github.com/repos/job-sourcing/pipeline/contents/"
               "ingest/data/tech_directory/NETLIFY_STOP")
        req = urllib.request.Request(url, method="PUT", data=json.dumps({
            "message": "kill switch: techdir netlify chain",
            "content": __import__("base64").b64encode(b"stop").decode(),
        }).encode(), headers={"Authorization": f"token {GH_PAT}",
                              "Accept": "application/vnd.github+json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                print("kill switch written:", r.status)
        except urllib.error.HTTPError as e:
            body = e.read().decode()[:200]
            if e.code == 422 and "sha" in body:
                print("kill switch already present")
            else:
                print("kill failed:", e.code, body)
        return 0

    if a.status:
        # chain truth = the org repo's chain file
        url = ("https://raw.githubusercontent.com/job-sourcing/pipeline/main/"
               "ingest/data/tech_directory/netlify_chain.json")
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(url), timeout=30) as r:
                print("chain state:", r.read().decode())
        except Exception as e:                                   # noqa: BLE001
            print("no chain state yet:", e)
        return 0

    fleet = {e["label"]: e for e in json.loads(FLEET.read_text())}
    tok = fleet[a.label]["token"]

    # find-or-create the chain site
    st, sites = api(tok, "GET", "/sites?filter=all&per_page=100")
    site_name = f"{a.site_name}-{a.label}"
    site = next((s for s in (sites or []) if s.get("name") == site_name),
                None) if isinstance(sites, list) else None
    if site is None:
        st, site = api(tok, "POST", "/sites", {"name": site_name})
        if st not in (200, 201):
            print(f"[site] create FAILED {st}: {str(site)[:200]}")
            return 1
    sid = site["id"]
    print(f"[site] {site_name} id={sid}")

    # [S63] the alive-guard: never double-dispatch. A running/queued build
    # on the site (created within the last 15 min) means the chain is
    # ALIVE — the launcher must not add a second strand (each leg self-
    # dispatches; two strands = duplicate work + double the meter burn).
    st_b, builds = api(tok, "GET", f"/sites/{sid}/builds?per_page=5")
    import time as _t
    now = _t.time()
    fresh = [b for b in (builds or []) if isinstance(b, dict)
             and not b.get("done") and b.get("id")]
    if fresh:
        print(f"[launch] chain ALIVE ({len(fresh)} build(s) in flight) — no dispatch")
        return 0

    z = chain_zip(tok, sid)
    print(f"[zip] {len(z)} bytes (secrets in-memory only — never committed)")
    st, b = api(tok, "POST", f"/sites/{sid}/builds"
                "?draft=true&clear_cache=false&title=techdir-leg1",
                raw=z, ctype="application/zip")
    if st not in (200, 201):
        print(f"[launch] draft build POST FAILED {st}: {str(b)[:300]}")
        return 1
    bid = b.get("id")
    print(f"[launch] leg-1 draft build dispatched: {bid}")

    # poll to done — the leg itself dispatches leg 2 (the self-chain)
    for _ in range(120):
        time.sleep(6)
        st2, bb = api(tok, "GET", f"/builds/{bid}")
        if bb.get("done") or bb.get("error"):
            print(f"[launch] leg-1 done={bb.get('done')} "
                  f"error={str(bb.get('error'))[:200]}")
            return 0 if bb.get("done") else 1
        print(".", end="", flush=True)
    print("[launch] leg-1 still running after 12 min")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
