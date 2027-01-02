#!/usr/bin/env python3
"""s70_job_harvest.py — the MASS job harvest over the live boards.

THE GAP THIS CLOSES (S70): the drain DISCOVERS ~2.5M jobs on 99k live
boards (the probe job_counts) but only ~45k records (1.8%) were ever
FETCHED. This harvester iterates the live boards, fetches each board's
FULL listing via its platform fetcher, and writes gzip shards to
ingest/data/jobs/<ats>/<slug>.jsonl.gz — the ATS-maxxing track's job
collection at discovery scale.

Usage:
  python3 scripts/s70_job_harvest.py --shard 0 --shards 4 [--budget 2700]
      [--ats greenhouse,lever,...] [--limit N] [--dry-run]

The state rides the repo: ingest/data/jobs/_state/shard<k>.json
(fetched cursor + per-shard counts) — a leg resumes where the last
left off; a full pass sets done=True.
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sqlite3
import sys
import time
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "ingest" / "scripts"))
sys.path.insert(0, str(REPO / "scripts"))

DB = REPO / "ingest/data/ats_directory.db"
JOBS = REPO / "ingest/data/jobs"
STATE = JOBS / "_state"

# ---------------------------------------------------------------- fetchers
def _q(s: str) -> str:
    from urllib.parse import quote
    return quote(s, safe="")


def _get(url: str, timeout: int = 30):
    """Direct-first with the edge-proxy fallback (the S63 law)."""
    import urllib.error
    import urllib.request
    UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        st = e.code
    except Exception:                                        # noqa: BLE001
        st = 0
    if st in (0, 403, 406, 429, 503) or st >= 500:
        import urllib.parse
        for p in ("https://jsr-edge-proxy-ariellebridget3"
                  ".netlify.app/proxy",
                  "https://jsr-edge-proxy-tonosuman293.netlify.app/proxy"):
            q = p + "?u=" + urllib.parse.quote(url, safe="")
            try:
                with urllib.request.urlopen(
                        urllib.request.Request(q, headers=UA),
                        timeout=timeout + 15) as r:
                    return r.status, r.read().decode("utf-8", "replace")
            except Exception:                                # noqa: BLE001
                continue
    return st, ""


def _json_feed(url: str, keys=("jobs", "data", "positions", "results")):
    """Fetch a JSON listing; return the list under the first known key."""
    st, body = _get(url)
    if st != 200 or not body:
        return None
    try:
        d = json.loads(body)
    except ValueError:
        return None
    if isinstance(d, list):
        return d
    if isinstance(d, dict):
        for k in keys:
            v = d.get(k)
            if isinstance(v, list):
                return v
    return None


def f_breezy(slug: str) -> list[dict]:
    jobs = _json_feed(f"https://{_q(slug)}.breezy.hr/json")
    out = []
    for j in jobs or []:
        out.append({"title": j.get("title", ""),
                    "url": f"https://{slug}.breezy.hr/positions/"
                           f"{j.get('id','')}/",
                    "location": (j.get("location") or {}).get("name", "")
                    if isinstance(j.get("location"), dict) else "",
                    "posted": j.get("createdDate", "")})
    return out


def f_pinpoint(slug: str) -> list[dict]:
    jobs = (_json_feed(f"https://{_q(slug)}.pinpointhq.com/api/jobs")
            or _json_feed(f"https://{_q(slug)}.pinpointhq.com/jobs.json"))
    out = []
    for j in jobs or []:
        out.append({"title": j.get("title", ""),
                    "url": j.get("url") or j.get("applyUrl") or "",
                    "location": j.get("location", "") if isinstance(
                        j.get("location"), str) else "",
                    "posted": j.get("postedAt", "")})
    return out


def f_recruitee(slug: str) -> list[dict]:
    base = f"https://{_q(slug)}.recruitee.com"
    jobs = (_json_feed(base + "/api/jobs?limit=100")
            or _json_feed(base + "/jobs.json"))
    out = []
    for j in jobs or []:
        out.append({"title": j.get("title", "") or j.get("name", ""),
                    "url": j.get("careers_url") or j.get("url") or "",
                    "location": (j.get("location") or {}).get("name", "")
                    if isinstance(j.get("location"), dict) else "",
                    "posted": j.get("created_at", "")})
    return out


def f_trakstar(slug: str) -> list[dict]:
    jobs = _json_feed(f"https://{_q(slug)}.hire.trakstar.com/jobs.json")
    out = []
    for j in jobs or []:
        out.append({"title": j.get("title", ""),
                    "url": j.get("url") or j.get("absolute_url") or "",
                    "location": j.get("location", "") if isinstance(
                        j.get("location"), str) else "",
                    "posted": j.get("published_date", "")})
    return out


def f_jazzhr(slug: str) -> list[dict]:
    """The listing HTML: /apply/<id> links carry the titles."""
    st, body = _get(f"https://{_q(slug)}.applytojob.com")
    if st != 200 or not body or "inactive career page" in body.lower():
        return []
    out = []
    for m in re.finditer(
            r'<a[^>]+href="[^"]*/apply/(\d+)"[^>]*>(.*?)</a>',
            body, re.S):
        title = re.sub(r"<[^>]+>", " ", m.group(2))
        title = " ".join(title.split())
        if title:
            out.append({"title": title[:150],
                        "url": f"https://{slug}.applytojob.com/apply/{m.group(1)}",
                        "posted": ""})
    return out


def f_workstream(slug: str) -> list[dict]:
    """www.workstream.us/j/{slug}/positions?page=N — the listing pages
    (the probe counts /j/ links)."""
    out = []
    seen = set()
    for page in range(1, 6):
        st, body = _get(
            f"https://www.workstream.us/j/{_q(slug)}/positions?page={page}")
        if st != 200 or "workstream" not in (body or "").lower():
            break
        found = 0
        for m in re.finditer(r'href="(/j/[^"]+?/jobs/[^"]+)"[^>]*>(.*?)</a>',
                             body, re.S):
            url = "https://www.workstream.us" + m.group(1)
            if url in seen:
                continue
            seen.add(url)
            title = " ".join(re.sub(r"<[^>]+>", " ", m.group(2)).split())
            if title:
                out.append({"title": title[:150], "url": url, "posted": ""})
                found += 1
        if not found:
            break
        time.sleep(0.2)
    return out


def f_paylocity(guid: str) -> list[dict]:
    """recruiting.paylocity.com/.../All/{guid}: the pageData JSON island
    carries the Jobs array (the probe's count source)."""
    st, body = _get(
        f"https://recruiting.paylocity.com/recruiting/jobs/All/{_q(guid)}")
    if st != 200 or not body:
        return []
    m = re.search(r'"Jobs"\s*:\s*(\[.*?\])\s*,\s*"', body, re.S)
    if not m:
        return []
    try:
        jobs = json.loads(m.group(1))
    except ValueError:
        return []
    out = []
    for j in jobs:
        if not isinstance(j, dict):
            continue
        out.append({"title": j.get("JobTitle", ""),
                    "url": "https://recruiting.paylocity.com/recruiting/jobs/All/"
                           f"{guid}/{j.get('JobId', '')}",
                    "location": ", ".join(x for x in (
                        j.get("City"), j.get("State")) if x),
                    "posted": j.get("PostedDate", "")})
    return out


def f_icims(slug: str) -> list[dict]:
    """The iCIMS sitemap walk (the S65 adapter: /sitemap.xml carries the
    full posting set)."""
    root = f"https://{slug}.icims.com"
    st, body = _get(root + "/sitemap.xml")
    if st != 200 or not body:
        return []
    locs = re.findall(r"<loc>([^<]+)</loc>", body)
    if "<sitemapindex" in body:
        child = []
        for cu in locs[:4]:
            st2, b2 = _get(cu)
            if st2 == 200 and b2:
                child += re.findall(r"<loc>([^<]+)</loc>", b2)
        locs = child
    out = []
    seen = set()
    for u in locs:
        low = u.lower()
        if "/job/" not in low and "/employment/" not in low:
            continue
        if u in seen:
            continue
        seen.add(u)
        segs = [s for s in u.rstrip("/").split("/") if s]
        title = ""
        for seg in reversed(segs[1:]):
            if "-" in seg and len(seg) > 10 and not seg.replace(
                    "-", "").isdigit():
                title = seg
                break
        if not title:
            continue
        from urllib.parse import unquote
        out.append({"title": unquote(title).replace("-", " ").strip()[:150],
                    "url": u, "posted": ""})
    return out


# s61's platform FETCHERS (greenhouse/lever/ashby/smartrecruiters/
# teamtailor/bamboohr/personio/rippling/workday) — imported lazily
def _s61_fetchers() -> dict:
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "s61", REPO / "scripts" / "s61_tech_directory.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return dict(m.FETCHERS)


def build_fetchers() -> dict:
    reg = _s61_fetchers()
    reg.update({"breezy": f_breezy, "pinpoint": f_pinpoint,
                "recruitee": f_recruitee, "trakstar": f_trakstar,
                "jazzhr": f_jazzhr, "workstream": f_workstream,
                "paylocity": f_paylocity, "icims": f_icims})
    return reg


# ---------------------------------------------------------------- the pass
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--shards", type=int, default=1)
    ap.add_argument("--budget", type=int, default=2400)
    ap.add_argument("--ats", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    t0 = time.time()
    STATE.mkdir(parents=True, exist_ok=True)
    sp = STATE / f"shard{a.shard}of{a.shards}.json"
    state = json.loads(sp.read_text()) if sp.exists() else {}
    cursor = int(state.get("cursor", 0))

    fetchers = build_fetchers()
    ok_ats = set(a.ats.split(",")) if a.ats else set(fetchers)

    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = db.execute(
        "SELECT ats, slug, job_count FROM directory "
        "WHERE status='live' ORDER BY ats, slug").fetchall()
    db.close()
    mine = [r for r in rows if r[0] in ok_ats
            and zlib.crc32(r[1].encode()) % a.shards == a.shard]
    mine.sort(key=lambda r: (r[0], r[1]))
    total = len(mine)
    if a.limit:
        mine = mine[:a.limit]
    print(f"[harvest] shard {a.shard}/{a.shards}: {total} live boards "
          f"({len(ok_ats)} ats) — resuming at cursor {cursor}",
          flush=True)

    fetched = jobs_n = empty = errors = 0
    stop = False
    for i in range(cursor, len(mine)):
        if time.time() - t0 > a.budget:
            stop = True
            break
        ats, slug, expected = mine[i]
        fn = fetchers.get(ats)
        if not fn:
            continue
        # [S70-fix] a PER-BOARD wall cap: a hung fetcher (a slow-paging
        # big board) must not eat the leg — SIGALRM kills the fetch
        # after 120s and the board is a miss. The first legs hung 95+
        # min past their budget on single boards (no per-board timeout).
        import signal

        def _alarm(signum, frame):
            raise TimeoutError("board fetch exceeded 120s")
        signal.signal(signal.SIGALRM, _alarm)
        signal.alarm(120)
        try:
            jobs = fn(slug)
        except Exception as e:                                # noqa: BLE001
            print(f"[miss] {ats}/{slug}: {type(e).__name__} {str(e)[:60]}",
                  flush=True)
            jobs, errors = None, errors + 1
            signal.alarm(0)
            continue
        finally:
            signal.alarm(0)
        fetched += 1
        if not jobs:
            empty += 1
        else:
            jobs_n += len(jobs)
            if not a.dry_run:
                d = JOBS / ats
                d.mkdir(parents=True, exist_ok=True)
                safe = re.sub(r"[^a-z0-9_.-]+", "_", slug.lower())[:120]
                with gzip.open(d / f"{safe}.jsonl.gz", "wt") as f:
                    for j in jobs:
                        j.setdefault("ats", ats)
                        j.setdefault("company_slug", slug)
                        f.write(json.dumps(j) + "\n")
        cursor = i + 1
        if (fetched + errors) % 25 == 0:
            state.update({"cursor": cursor, "fetched": fetched,
                          "jobs": jobs_n, "empty": empty,
                          "errors": errors, "at":
                          time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                        time.gmtime())})
            sp.write_text(json.dumps(state, indent=1))
            print(f"[harvest] cursor={cursor}/{len(mine)} fetched={fetched} "
                  f"jobs={jobs_n} empty={empty} err={errors} "
                  f"{time.time()-t0:.0f}s", flush=True)
        time.sleep(0.15)                       # politeness
    done = cursor >= len(mine)
    state.update({"cursor": cursor, "fetched": fetched, "jobs": jobs_n,
                  "empty": empty, "errors": errors, "done": done,
                  "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    if not a.dry_run:
        sp.write_text(json.dumps(state, indent=1))
    print(f"[harvest] {'DONE' if done else 'BUDGET'} — cursor={cursor}/"
          f"{len(mine)} fetched={fetched} jobs={jobs_n} empty={empty} "
          f"err={errors} {time.time()-t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
