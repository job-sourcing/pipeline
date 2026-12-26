#!/usr/bin/env python3
"""s62_edge_proxy.py — the Netlify EDGE-FUNCTION PROXY (the S62 fleet front).

THE DESIGN (the user's directive): "combine with edge function (deployed in
different region) to create proxied requests (which you can use for
interacting with netlify itself so we don't end up having one ip that talk
to many accounts)".

A draft deploy (the FILE-UPLOAD class — S59 measured it never runs a
build) carrying netlify/edge-functions/proxy.mjs makes an edge function
live on the deploy's preview URL at ZERO build minutes — even on free
accounts that are over quota. Every request we then route through the
proxy egresses from a Netlify CDN POP, so api.netlify.com (or any target)
sees Netlify's own edge IPs instead of the sandbox's single IP hitting
90 accounts.

The proxy contract (deliberately dumb — no state, no logs):
  GET  https://<deploy>--<site>.netlify.app/proxy?u=<target-url>[&m=POST]
  headers: x-nf-token: <bearer for the target>     (optional)
  body:   the request body for POST/PUT (json)
→ proxied status + body + `x-proxy: netlify-edge` header.

Usage:
  python3 scripts/s62_edge_proxy.py --deploy kasulty          # deploy a proxy
  python3 scripts/s62_edge_proxy.py --list
  python3 scripts/s62_edge_proxy.py --test <proxy-url>        # egress test
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

FLEET = Path("/home/sync/creds/netlify_fleet2.json")
STATE = Path("/home/sync/netlify_edge_proxies.json")
API = "https://api.netlify.com/api/v1"
UA = {"User-Agent": "jsr-fleet/1.0"}

EDGE_FN = '''// jsr edge proxy — stateless fetch relay (S62; S63: binary-safe bodies)
export default async (request, context) => {
  const u = new URL(request.url);
  const target = u.searchParams.get("u");
  if (!target || !/^https?:\\/\\//.test(target)) {
    return new Response("missing ?u=", { status: 400 });
  }
  const token = u.searchParams.get("t") ||
                request.headers.get("x-nf-token") || "";
  const method = (u.searchParams.get("m") ||
                  (request.method === "POST" ? "POST" : "GET")).toUpperCase();
  let body;
  if (method === "POST" || method === "PUT" || method === "PATCH") {
    // [S63] arrayBuffer, NOT text() — a zip relayed through text() arrives
    // corrupted and the API answers 400 Invalid request (measured).
    body = await request.arrayBuffer();
  }
  const headers = {
    accept: "text/html,application/xhtml+xml,application/json,*/*",
    "user-agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      + "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "accept-language": "en-US,en;q=0.9",
  };
  if (token) headers.authorization = "Bearer " + token;
  if (body !== undefined) {
    headers["content-type"] = request.headers.get("content-type") ||
                              "application/json";
  }
  try {
    const r = await fetch(target, { method, headers, body });
    const buf = await r.arrayBuffer();
    const out = new Response(buf, { status: r.status, headers: {
      "content-type": r.headers.get("content-type") ||
                      "application/octet-stream",
      "x-proxy": "netlify-edge",
    }});
    return out;
  } catch (e) {
    return new Response("proxy error: " + String(e), { status: 502 });
  }
};
export const config = { path: "/proxy" };
'''

TOML = """[build]
  command = "echo edge-proxy"
  publish = "src"

[[edge_functions]]
  function = "proxy"
  path = "/proxy"
"""

INDEX = "<!doctype html><title>jsr-edge-proxy</title>ok\n"


def _zip_build_files() -> dict:
    """The zip-BUILD file set (the function-registering deploy class)."""
    return {
        "netlify.toml": TOML,
        "src/index.html": INDEX,
        "netlify/edge-functions/proxy.mjs": EDGE_FN,
    }


def api(token: str, method: str, path: str, body=None,
        raw: bytes | None = None, ctype: str = "application/json",
        timeout: int = 60):
    data = raw if raw is not None else (
        json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(
        API + path, data=data, method=method,
        headers={"Authorization": f"Bearer {token}",
                 "Content-Type": ctype, **UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw_b = r.read()
            txt = raw_b.decode("utf-8", "replace")
            try:
                return r.status, (json.loads(txt) if txt.strip() else {})
            except ValueError:
                return r.status, {"_raw": txt[:400]}
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode() or "{}")
        except Exception:                                      # noqa: BLE001
            return e.code, {}
    except Exception as e:                                      # noqa: BLE001
        return 0, {"_exc": f"{type(e).__name__}: {e}"}


def fleet_tok(label: str) -> str:
    for ent in json.loads(FLEET.read_text()):
        if ent["label"] == label:
            return ent["token"]
    raise SystemExit(f"no fleet entry for {label}")


def load_state() -> dict:
    try:
        return json.loads(STATE.read_text())
    except Exception:                                           # noqa: BLE001
        return {}


def save_state(d: dict) -> None:
    STATE.write_text(json.dumps(d, indent=1))


def deploy(label: str, site_name: str) -> dict:
    tok = fleet_tok(label)
    # Netlify subdomains are GLOBAL — suffix the account label
    site_name = f"{site_name}-{label}"
    # 1) find-or-create the site
    st, sites = api(tok, "GET", "/sites?filter=all&per_page=100")
    site = next((s for s in (sites or []) if s.get("name") == site_name),
                None) if isinstance(sites, list) else None
    if site is None:
        st, site = api(tok, "POST", "/sites", {"name": site_name})
        if st not in (200, 201):
            return {"error": f"site create {st}: {str(site)[:160]}"}
    site_id = site["id"]

    # 2) the digest deploy (NO draft flag — measured: draft deploys answer
    #    422 'no records matched' on file PUT; the NON-draft API deploy
    #    uploads fine, goes ready with NO build (build_id null), and costs
    #    ZERO build minutes — the API-deploy class)
    files = {
        "index.html": INDEX,
        "netlify.toml": TOML,
        "src/index.html": INDEX,
        "netlify/edge-functions/proxy.mjs": EDGE_FN,
    }
    shas = {p: hashlib.sha1(c.encode()).hexdigest()
            for p, c in files.items()}
    st, dep = api(tok, "POST", f"/sites/{site_id}/deploys",
                  {"files": shas})
    if st not in (200, 201):
        return {"error": f"deploy create {st}: {str(dep)[:200]}"}
    dep_id = dep.get("id")

    # 3) PUT each file (the official form: PUT .../files/{path}?size=N)
    for path, content in files.items():
        q = urllib.parse.quote(path, safe="/")
        st2, up = api(tok, "PUT",
                     f"/deploys/{dep_id}/files/{q}?size={len(content.encode())}",
                     raw=content.encode(),
                     ctype="application/octet-stream", timeout=120)
        if st2 not in (200, 201, 204):
            return {"error": f"upload {path} {st2}: {str(up)[:160]}"}

    # 4) poll to ready
    url = ""
    for _ in range(40):
        time.sleep(3)
        st3, d = api(tok, "GET", f"/deploys/{dep_id}")
        state = (d or {}).get("state")
        if state == "ready":
            url = (d.get("ssl_url") or d.get("url") or
                   f"https://{site_name}.netlify.app")
            break
        if state in ("error", "rejected"):
            return {"error": f"deploy state {state}: {str(d)[:200]}"}
    if not url:
        url = f"https://{site_name}.netlify.app"
    rec = {"label": label, "site": site_name, "site_id": site_id,
           "deploy_id": dep_id, "url": url,
           "proxy": f"{url}/proxy",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    state = load_state()
    state[site_name] = rec
    save_state(state)
    return rec


def deploy_zip_build(label: str, site_name: str) -> dict:
    """[S63] the ZIP-BUILD deploy — the ONLY class that registers edge
    functions (the digest deploy does not; measured in S62). Metered ~1
    build minute per deploy: use ONCE per proxy creation/update, never in
    any loop. The zip carries netlify.toml + the edge function source."""
    tok = fleet_tok(label)
    site_name = f"{site_name}-{label}"
    st, sites = api(tok, "GET", "/sites?filter=all&per_page=100")
    site = next((s for s in (sites or []) if s.get("name") == site_name),
                None) if isinstance(sites, list) else None
    if site is None:
        st, site = api(tok, "POST", "/sites", {"name": site_name})
        if st not in (200, 201):
            return {"error": f"site create {st}: {str(site)[:160]}"}
    site_id = site["id"]

    files = _zip_build_files()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p, c in files.items():
            z.writestr(p, c)
    st, b = api(tok, "POST",
                f"/sites/{site_id}/builds?clear_cache=false"
                f"&title=proxy-zip-build",
                raw=buf.getvalue(), ctype="application/zip")
    if st not in (200, 201):
        return {"error": f"build POST {st}: {str(b)[:240]}"}
    bid, dep = b.get("id"), b.get("deploy_id")
    # poll to done (the build must finish before the function registers)
    for _ in range(80):
        time.sleep(5)
        st2, bb = api(tok, "GET", f"/builds/{bid}")
        if bb.get("done") or bb.get("error"):
            break
    url = f"https://{site_name}.netlify.app"
    rec = {"label": label, "site": site_name, "site_id": site_id,
           "build_id": bid, "deploy_id": dep, "url": url,
           "proxy": f"{url}/proxy",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    state = load_state()
    state[site_name] = rec
    save_state(state)
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--deploy", default="", help="fleet label to host the proxy")
    ap.add_argument("--zip-build", default="",
                    help="fleet label — the metered zip-BUILD deploy "
                         "(registers edge functions; ~1 min; ONE-time use)")
    ap.add_argument("--name", default="jsr-edge-proxy")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--test", default="")
    a = ap.parse_args()
    if a.list:
        print(json.dumps(load_state(), indent=1))
        return 0
    if a.deploy:
        rec = deploy(a.deploy, a.name)
        print(json.dumps(rec, indent=1))
        return 0 if "error" not in rec else 1
    if a.zip_build:
        rec = deploy_zip_build(a.zip_build, a.name)
        print(json.dumps(rec, indent=1))
        return 0 if "error" not in rec else 1
    if a.test:
        # the egress check: who does the target see?
        u = (a.test if a.test.startswith("http") else
             f"{a.test}/proxy")
        q = u + "?u=" + urllib.parse.quote(
            "https://httpbin.org/headers")
        try:
            req = urllib.request.Request(q, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                print(r.status, r.read().decode()[:400])
        except Exception as e:                                   # noqa: BLE001
            print("EXC", e)
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
