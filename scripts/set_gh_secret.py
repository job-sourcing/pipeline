#!/usr/bin/env python3
"""set_gh_secret.py — set a repo Actions secret with the sealed-box API.

Usage: python3 scripts/set_gh_secret.py <secret-name> <value-file>
"""
import base64
import json
import os
import sys
import urllib.request

REPO = os.environ.get("REPO", "job-sourcing/pipeline")
TOKEN = open("/home/sync/creds/gh_pat.txt").read().strip()


def api(method, path, body=None):
    req = urllib.request.Request(
        f"https://api.github.com{path}",
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={"Authorization": f"Bearer {TOKEN}",
                 "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req) as r:
        raw = r.read()
        return r.status, (json.loads(raw) if raw else {})


def main():
    name, valfile = sys.argv[1], sys.argv[2]
    value = open(valfile).read().strip()

    st, key = api("GET", f"/repos/{REPO}/actions/secrets/public-key")
    print("public-key:", st, key.get("key_id"))

    from nacl.encoding import Base64Encoder  # noqa: WPS433
    from nacl.public import PublicKey, SealedBox  # noqa: WPS433
    pk = PublicKey(key["key"].encode(), Base64Encoder)
    sealed = base64.b64encode(SealedBox(pk).encrypt(value.encode())).decode()

    st, resp = api(
        "PUT", f"/repos/{REPO}/actions/secrets/{name}",
        {"encrypted_value": sealed, "key_id": key["key_id"]})
    print("set:", name, st)
    return 0 if st in (201, 204) else 1


if __name__ == "__main__":
    sys.exit(main())
