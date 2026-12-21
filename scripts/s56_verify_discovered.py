#!/usr/bin/env python3
"""S56: verify the CC/name-derived slug candidates against the keyless
board APIs (the honest discovery gate: a slug is NEW only when LIVE).

Emits: {platform: {slug: jobs}} for live boards (gh/lever/ashby) and
status-classified counts for the others.
"""
import json, sys, time, threading, urllib.request, urllib.error, re
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) jsr-s56-verify/1.0"}

def gh(slug):
    try:
        with urllib.request.urlopen(urllib.request.Request(
            f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=false",
            headers=UA), timeout=15) as r:
            d = json.loads(r.read())
            return "live", len(d.get("jobs") or []), (d.get("meta") or {}).get("company_name") or ""
    except urllib.error.HTTPError as e:
        return ("dead" if e.code == 404 else "error"), 0, ""
    except Exception:
        return "error", 0, ""

def lever(slug):
    try:
        with urllib.request.urlopen(urllib.request.Request(
            f"https://api.lever.co/v0/postings/{slug}?mode=json", headers=UA),
                timeout=15) as r:
            d = json.loads(r.read())
            return "live", len(d) if isinstance(d, list) else 0, ""
    except urllib.error.HTTPError as e:
        return ("dead" if e.code == 404 else "error"), 0, ""
    except Exception:
        return "error", 0, ""

def ashby(slug):
    try:
        with urllib.request.urlopen(urllib.request.Request(
            f"https://jobs.ashbyhq.com/{slug}", headers=UA), timeout=20) as r:
            body = r.read()
            if len(body) < 10_000:
                return "dead", 0, ""
            return "live", body.count(b'"title":'), ""
    except urllib.error.HTTPError as e:
        return ("dead" if e.code == 404 else "error"), 0, ""
    except Exception:
        return "error", 0, ""

def jobvite(slug):
    """live marker: stays on jobs.jobvite.com with a real payload;
    dead = the support-redirect with invalid=1 (verified 2026-12-21)."""
    try:
        req = urllib.request.Request(f"https://jobs.jobvite.com/{slug}", headers=UA)
        with urllib.request.urlopen(req, timeout=15) as r:
            if "invalid=1" in (r.geturl() or ""):
                return "dead", 0, ""
            body = r.read()
            m = re.search(rb'window\.__JOBS__|"jobId"|"jobs":', body)
            return ("live" if m else "shell"), 0, ""
    except urllib.error.HTTPError as e:
        return ("dead" if e.code == 404 else "error"), 0, ""
    except Exception:
        return "error", 0, ""

PROBES = {"gh": gh, "lever": lever, "ashby": ashby, "jobvite": jobvite}

def main():
    cands = json.load(open(sys.argv[1]))
    out_path = sys.argv[2]
    plats = sys.argv[3].split(',') if len(sys.argv) > 3 else ['gh', 'lever', 'ashby']
    rate_n, gate, lock = [0], threading.Lock(), threading.Lock()
    def wait():
        with gate:
            rate_n[0] += 1
            iv = 1.0 / 8.0
            if rate_n[0] % 8 == 1:
                time.sleep(0)
    results = {p: {} for p in plats}
    stats = {p: {} for p in plats}
    work = [(p, s) for p in plats for s in cands.get(p.replace('gh','greenhouse'), [])] \
        if False else [(p, s) for p in plats for s in cands.get(
            {'gh': 'greenhouse', 'lever': 'lever', 'ashby': 'ashby',
             'jobvite': 'jobvite'}[p], [])]
    def run(item):
        p, s = item
        wait()
        st, jobs, co = PROBES[p](s)
        with lock:
            stats[p][st] = stats[p].get(st, 0) + 1
            if st == "live":
                results[p][s] = {"jobs": jobs, "company": co}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(run, work))
    print(json.dumps({p: stats[p] for p in plats}), file=sys.stderr)
    print(f"elapsed {time.time()-t0:.0f}s for {len(work)} probes", file=sys.stderr)
    json.dump(results, open(out_path, 'w'), indent=1)
    for p in plats:
        live = results[p]
        nj = sum(v['jobs'] for v in live.values())
        print(f"{p}: live={len(live)} jobs_behind={nj}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
