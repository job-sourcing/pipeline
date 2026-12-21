#!/usr/bin/env python3
"""S57 reachability matrix: which enumeration channels answer from this egress."""
import json, time, urllib.request, urllib.error, socket, sys

def probe(name, url, timeout=45, expect_json=False):
    t0 = time.time()
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
            "Accept": "application/json,text/plain,*/*"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(20000)
            code = r.status
        dec = body.decode("utf-8", "replace")
        if expect_json:
            try:
                j = json.loads(dec)
                shape = f"json keys={list(j)[:6] if isinstance(j, dict) else type(j).__name__}"
            except Exception:
                shape = f"nonjson {len(body)}B"
        else:
            shape = f"{len(body)}B first={dec[:60]!r}"
        return (name, code, shape, round(time.time()-t0, 1))
    except urllib.error.HTTPError as e:
        return (name, e.code, f"HTTPError {e.reason}", round(time.time()-t0, 1))
    except Exception as e:
        return (name, "ERR", f"{type(e).__name__}: {e}", round(time.time()-t0, 1))

PROBES = [
    # --- Wayback CDX (the untested 10x channel) ---
    ("wb-cdx-domain", "https://web.archive.org/cdx/search/cdx?url=boards.greenhouse.io&matchType=domain&output=json&collapse=urlkey&fl=original&limit=3"),
    ("wb-cdx-prefix", "https://web.archive.org/cdx/search/cdx?url=boards.greenhouse.io/&matchType=prefix&output=json&collapse=urlkey&fl=original&limit=3"),
    ("wb-cdx-plain", "https://web.archive.org/cdx/search/cdx?url=jobs.lever.co&matchType=domain&output=json&limit=2"),
    ("wb-avail", "https://archive.org/wayback/available?url=boards.greenhouse.io"),
    ("wb-memento", "https://timetravel.mementoweb.org/timemap/link/https://boards.greenhouse.io/"),
    # --- New vendor namespaces ---
    ("personio-de", "https://www.personio.de/routing/api/front/jobs", 30, True),
    ("personio-careers", "https://careers.personio.com/", 30),
    ("smartr-jobs", "https://jobs.smartrecruiters.com/api/v1/jobs?limit=1", 30),
    ("smartr-company", "https://www.smartrecruiters.com/api/v1/companies?limit=1", 30),
    ("teamtailor", "https://career.teamtailor.com/", 30),
    ("jazzhr", "https://www.jazz.co/", 30),
    ("breezy", "https://www.breezy.hr/", 30),
    ("recruitee", "https://www.recruitee.com/", 30),
    ("pinpointhq", "https://www.pinpointhq.com/", 30),
    ("workable-api", "https://apply.workable.com/api/v1/jobs?limit=1", 30),
    ("gh-boards-api", "https://boards-api.greenhouse.io/v1/boards/anthropic/jobs", 30, True),
    ("lever-api", "https://api.lever.co/v0/postings/leverdemo?mode=json", 30),
    ("ashby-api", "https://api.ashbyhq.com/posting-api/job-board/ashby", 30, True),
    # --- Aggregators with company slugs ---
    ("wellfound", "https://wellfound.com/api/v1/...", 20),
    ("himalayas", "https://himalayas.app/api/jobs?limit=1", 30),
    ("yc-companies", "https://www.workatastartup.com/companies", 30),
    ("welcomejungle", "https://www.welcometothejungle.com/", 30),
    # --- Sitemap surfaces ---
    ("smartr-sitemap", "https://jobs.smartrecruiters.com/sitemap.xml", 30),
    ("lever-sitemap", "https://jobs.lever.co/sitemap.xml", 30),
    ("ashby-sitemap", "https://jobs.ashbyhq.com/sitemap.xml", 30),
]

if __name__ == "__main__":
    names = sys.argv[1:]
    for p in PROBES:
        if names and p[0] not in names:
            continue
        name, url = p[0], p[1]
        timeout = p[2] if len(p) > 2 else 45
        expect_json = p[3] if len(p) > 3 else False
        r = probe(name, url, timeout, expect_json)
        print(f"{r[0]:<18} {str(r[1]):>5}  {r[2][:100]:<100} {r[3]}s", flush=True)
