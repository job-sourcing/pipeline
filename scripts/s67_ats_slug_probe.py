#!/usr/bin/env python3
"""S67: direct ATS slug probe for the js-app queue class — try each name
across the known board APIs (greenhouse/lever/ashby/smartrecruiters/
rippling) via the edge proxy. A hit = the board is on that ATS (fold!)."""
import json
import re
import urllib.parse
import urllib.request

PROXIES = ["https://jsr-edge-proxy-ariellebridget3.netlify.app/proxy",
           "https://jsr-edge-proxy-tonosuman293.netlify.app/proxy"]
_ep = [0]


def get(url, timeout=30):
    p = PROXIES[_ep[0] % 2]; _ep[0] += 1
    q = p + "?u=" + urllib.parse.quote(url, safe="")
    try:
        with urllib.request.urlopen(
                urllib.request.Request(q, headers={"User-Agent": "Mozilla/5.0"}),
                timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except Exception:                                        # noqa: BLE001
        return 0, ""


def slug(n):
    return re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")


def probe_ats(slug_name):
    hits = []
    st, b = get(f"https://api.greenhouse.io/v1/boards/{slug_name}/jobs")
    if st == 200 and '"jobs"' in b and len(b) > 200:
        try:
            n = len(json.loads(b).get("jobs", []))
            if n:
                hits.append(("greenhouse", n))
        except ValueError:
            pass
    st, b = get(f"https://api.lever.co/v0/postings/{slug_name}?mode=json")
    if st == 200 and b.startswith("["):
        try:
            n = len(json.loads(b))
            if n:
                hits.append(("lever", n))
        except ValueError:
            pass
    st, b = get(f"https://api.ashbyhq.com/posting-api/job-board/{slug_name}")
    if st == 200 and '"jobs"' in b:
        try:
            n = len(json.loads(b).get("jobs", []))
            if n:
                hits.append(("ashby", n))
        except ValueError:
            pass
    st, b = get(f"https://api.smartrecruiters.com/v1/companies/{slug_name}/postings")
    if st == 200 and '"content"' in b:
        try:
            n = len(json.loads(b).get("content", []))
            if n:
                hits.append(("smartrecruiters", n))
        except ValueError:
            pass
    st, b = get(f"https://api.rippling.com/careers/list?platform=web&slug={slug_name}")
    if st == 200 and '"jobs"' in b.lower():
        try:
            d = json.loads(b)
            n = len(d.get("jobs", d if isinstance(d, list) else []))
            if n:
                hits.append(("rippling", n))
        except ValueError:
            pass
    return hits


def main():
    q = json.load(open("/home/z/work/jsr/ingest/data/tech_directory/adapter_queue.json"))
    names = [k for k, v in q["boards"].items() if v.get("platform") == "js-app"]
    found = {}
    for i, name in enumerate(names):
        s = slug(name)
        variants = {s, s.replace("-", "")}
        for v in variants:
            hits = probe_ats(v)
            if hits:
                found[name] = {"slug": v, "hits": hits}
                print(f"{name}: {v} -> {hits}", flush=True)
                break
        if (i + 1) % 10 == 0:
            print(f"...{i+1} probed, {len(found)} folded", flush=True)
    json.dump(found, open("/tmp/s67_ats_slug_hits.json", "w"), indent=1)
    print(f"FOLDED: {len(found)} of {len(names)}")


if __name__ == "__main__":
    main()
