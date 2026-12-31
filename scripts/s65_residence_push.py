#!/usr/bin/env python3
"""s65_residence_push.py — push org-side code files to the private
archive (strbtwc/job-sourcing-research) via the GitHub contents API,
no clone needed (the S65 residence law tool: the mirror's code-residence
tripwire FAILS when org-side code is not archive-resident; this makes
it resident in one step).

Usage:
  python3 scripts/s65_residence_push.py <file1> [file2 ...]
Files are repo-root-relative. Skips unchanged (SHA match).
"""
from __future__ import annotations
import base64
import json
import sys
import urllib.request
from pathlib import Path

ARCHIVE = "strbtwc/job-sourcing-research"
PAT = Path("/home/sync/creds/gh_pat.txt").read_text().strip().split("\n")[0].strip()


def api(method: str, path: str, body: dict | None = None):
    req = urllib.request.Request(
        f"https://api.github.com{path}",
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {PAT}",
                 "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json"},
        method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.load(r) if r.status != 204 else {}
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
    except Exception:                                          # noqa: BLE001
        return 0, {}


def main() -> int:
    repo = Path(__file__).resolve().parent.parent
    for rel in sys.argv[1:]:
        p = repo / rel
        if not p.exists():
            print(f"[residence] MISSING {rel}")
            continue
        data = base64.b64encode(p.read_bytes()).decode()
        st, cur = api("GET", f"/repos/{ARCHIVE}/contents/{rel}?ref=main")
        remote_sha = (cur or {}).get("sha")
        # compare: push only if content differs
        if remote_sha and st == 200:
            st2, cur2 = api("GET", f"/repos/{ARCHIVE}/contents/{rel}?ref=main")
            if cur.get("content") is not None:
                import hashlib
                blob = base64.b64decode(cur["content"]) if cur.get("encoding") == "base64" else None
                if blob == p.read_bytes():
                    print(f"[residence] unchanged (skip) {rel}")
                    continue
        body = {"message": f"residence push (S65): {rel}",
                "content": data,
                "branch": "main"}
        if remote_sha:
            body["sha"] = remote_sha
        st, res = api("PUT", f"/repos/{ARCHIVE}/contents/{rel}", body)
        print(f"[residence] {rel}: HTTP {st} "
              f"{'OK' if st in (200, 201) else res.get('message', '?')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
