#!/usr/bin/env python3
"""s64_probe_hidden_ats.py — dump the platform-link context lines from the
custom-domain boards whose fingerprint says a known ATS hides behind the
custom domain (the S64 fold: custom board → existing ATS track slug)."""
import json
import re
import sys
import urllib.request
import urllib.parse

EDGE_PROXIES = [
    "https://jsr-edge-proxy-ariellebridget3.netlify.app/proxy",
    "https://jsr-edge-proxy-tonosuman293.netlify.app/proxy",
]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
PLATS = ["greenhouse", "lever", "ashby", "smartrecruiters", "teamtailor",
         "workday", "myworkdayjobs", "bamboohr", "personio", "rippling",
         "recruitee", "jobylon", "icims", "phenom", "eightfold", "avature"]


def fetch(url: str, i: int) -> tuple[int, str]:
    p = EDGE_PROXIES[i % len(EDGE_PROXIES)]
    q = p + "?u=" + urllib.parse.quote(url, safe="")
    req = urllib.request.Request(q, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def main() -> int:
    names = sys.argv[1:] if len(sys.argv) > 1 else []
    q = json.load(open("ingest/data/tech_directory/adapter_queue.json")
                  )["boards"]
    targets = [n for n in names] or [n for n, v in q.items()
                                      if v["platform"] in
                                      ("workday", "greenhouse", "lever",
                                       "smartrecruiters", "ashby",
                                       "bamboohr", "personio", "teamtailor",
                                       "rippling")]
    for i, name in enumerate(sorted(targets)):
        v = q.get(name, {})
        url = v.get("url", "")
        if not url:
            continue
        st, body = fetch(url, i)
        print(f"=== {name} [{st}] {url}")
        if st != 200 or not body:
            continue
        hits = 0
        for plat in PLATS:
            for m in re.finditer(plat.replace(".", r"\."), body):
                s = max(0, m.start() - 90)
                snippet = body[s:m.end() + 90].replace("\n", " ")
                print(f"  [{plat}] …{snippet}…")
                hits += 1
                if hits > 400:
                    break
            if hits > 400:
                break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
