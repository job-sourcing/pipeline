#!/usr/bin/env python3
"""s61_cdx_harvest.py — the Wayback CDX harvest lane (the S61 discovery push).

THE STRATEGY (new, measured): every ATS tenant host/path that the Wayback
Machine ever archived is a slug candidate with real evidence behind it —
the archive's urlkey index is a passive-DNS + crawl-union source that no
CC collection samples. Measured from the sandbox: tenant hosts under
greenhouse.io resolve to live greenhouse boards (tripadvisor 25, agoda
301, d2l 27, axiom 18) — the host IS the slug for the tenant-host
platforms; for the path platforms (lever/ashby/smartrecruiters/...) the
first path segment is the slug.

WHY A LANE: web.archive.org is TCP-refused from the sandbox (the egress
matrix law) and reachable from a GHA runner; the domain queries page
through 3k-row blocks with multi-second latency, so a full platform is
minutes-to-hours — the S60 self-retrigger pattern makes it durable:
each run advances a page cursor per query, commits the pools, and
dispatches its own next leg under a daily cap.

THE EXTRACTORS (per query key):
  path mode  — the first path segment (greenhouse /embed/?for= special)
  host mode  — the subdomain label under the tenant suffix
  workday    — host `tenant.instance.myworkdayjobs.com` + the
               `/wday/cxs/<tenant>/<site>/` path = a RESOLVED TRIPLE
               (the site is in the archived path — this skips the
               429-throttled wd resolver entirely); host-only rows
               become pairs for the grinder's wd lane.

OUTPUT (the seek-pool format, so s60_seed_pools reads it unchanged):
  ingest/data/ats_seed/cdx_pools/cdx_<key>.json   {"<ats>": [slugs]}
  ingest/data/ats_seed/cdx_pools/cdx_workday.json  {"workday": [triples]}
  ingest/data/ats_seed/cdx_pools/cdx_wd_pairs.txt   tenant|instance lines
  ingest/data/ats_seed/cdx_pools/cdx_state.json     the page cursors

Usage:
  python3 scripts/s61_cdx_harvest.py [--budget 480] [--max-pages 60]
                                     [--only key] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
POOLS = REPO / "ingest/data/ats_seed/cdx_pools"
STATE = POOLS / "cdx_state.json"

CDX = "https://web.archive.org/cdx/search/cdx"
UA = {"User-Agent": "jobsearch-research/1.0 (s61-cdx-harvest; contact:"
                    " strbtwc)"}

# ── the query map ────────────────────────────────────────────────────────
# key, ats, domain, mode, suffix
QUERIES: list[tuple[str, str, str, str, str]] = [
    # the path-mode platforms (the slug is the first path segment)
    ("lever", "lever", "jobs.lever.co", "path", ""),
    ("ashby", "ashby", "jobs.ashbyhq.com", "path", ""),
    ("smartrecruiters", "smartrecruiters", "careers.smartrecruiters.com",
     "path", ""),
    ("greenhouse_boards", "greenhouse", "boards.greenhouse.io", "path", ""),
    ("greenhouse_jobboards", "greenhouse", "job-boards.greenhouse.io",
     "path", ""),
    ("greenhouse_eu", "greenhouse", "boards.eu.greenhouse.io", "path", ""),
    ("workstream", "workstream", "www.workstream.us", "workstream", ""),
    ("mokahr", "mokahr", "app.mokahr.com", "mokahr", ""),
    ("rippling", "rippling", "ats.rippling.com", "path", ""),
    ("ultipro", "ultipro", "recruiting.ultipro.com", "path", ""),
    # the tenant-host platforms (the subdomain label is the slug)
    ("greenhouse_hosts", "greenhouse", "greenhouse.io", "host",
     ".greenhouse.io"),
    ("personio", "personio", "jobs.personio.com", "host",
     ".jobs.personio.com"),
    ("teamtailor", "teamtailor", "teamtailor.com", "host", ".teamtailor.com"),
    ("recruitee", "recruitee", "recruitee.com", "host", ".recruitee.com"),
    ("bamboohr", "bamboohr", "bamboohr.com", "host", ".bamboohr.com"),
    ("jazzhr", "jazzhr", "applytojob.com", "host", ".applytojob.com"),
    ("breezy", "breezy", "breezy.hr", "host", ".breezy.hr"),
    ("pinpoint", "pinpoint", "pinpointhq.com", "host", ".pinpointhq.com"),
    ("trakstar", "trakstar", "hire.trakstar.com", "host",
     ".hire.trakstar.com"),
    ("isolved", "isolved", "isolvedhire.com", "host", ".isolvedhire.com"),
    ("tribepad", "tribepad", "tribepad.com", "host", ".tribepad.com"),
    ("talentadore", "talentadore", "careers.talentadore.com", "host",
     ".careers.talentadore.com"),
    # [S69] the platform-front expansion (the S68 candidates): discovery
    # now, probe contracts when the first tenants land (RA16: non-probed
    # platforms are inert pending — the drain's gate + claim are
    # probe-filtered, so no spin).
    ("freshteam", "freshteam", "freshteam.com", "host", ".freshteam.com"),
    ("jobsoid", "jobsoid", "jobsoid.com", "host", ".jobsoid.com"),
    ("softgarden", "softgarden", "softgarden.io", "host", ".softgarden.io"),
    ("join", "join", "join.com", "host", ".join.com"),
    ("traffit", "traffit", "traffit.com", "host", ".traffit.com"),
    ("recruiterflow", "recruiterflow", "recruiterflow.com", "host",
     ".recruiterflow.com"),
    ("jobvite", "jobvite", "jobs.jobvite.com", "path", ""),
    # workday: host = pair, /wday/cxs/ path = resolved triple
    ("workday", "workday", "myworkdayjobs.com", "workday",
     ".myworkdayjobs.com"),
]

# the label stoplist — infrastructure/non-tenant hosts and first segments
STOP = {
    "www", "api", "admin", "app", "blog", "docs", "help", "legal", "privacy",
    "terms", "about", "login", "logout", "signup", "signin", "register",
    "settings", "static", "assets", "public", "media", "cdn", "img",
    "status", "support", "dev", "staging", "test", "demo", "sandbox",
    "careers", "jobs", "job", "search", "company", "companies",
    "en-us", "en-gb", "en", "de", "fr", "es", "nl", "it", "sv", "da", "fi",
    "no", "pl", "pt", "ja", "zh", "ko", "ru", "ar", "hi", "cs", "tr",
    "embed", "v0", "v1", "v2", "social-recruitment", "recruiting",
    "favicon.ico", "robots.txt", "sitemap.xml", "sitemap", "health",
    "sitemap-index.xml", "manifest.json", "humans.txt", "security.txt",
    # the ATS platforms' own infra labels (greenhouse's board hosts are
    # infra, not tenants: boards / job-boards / boards-eu / accounts ...)
    "boards", "job-boards", "boards-eu", "accounts", "api-geocode-earth",
    "email-address-validator", "interview", "admin", "api", "static",
}

# greenhouse's embed form: /embed/job_board?for=<slug> — the slug is the
# `for` param, not the path segment
_GH_FOR = re.compile(r"[?&]for=([A-Za-z0-9_.-]{2,80})")

_WD_CXS = re.compile(r"/wday/cxs/([A-Za-z0-9_-]{2,60})/([A-Za-z0-9_-]{2,60})")
_LOCALE = re.compile(r"^/(?:[a-z]{2}(?:-[a-z]{2,4})?)/([A-Za-z0-9_.-]{2,60})",
                     re.IGNORECASE)
# workday site ids are company-chosen (External / Careers / Professional),
# so only obvious junk is filtered — 'careers' IS a real site id
_WD_SITE_STOP = {"page", "search", "login", "logout", "jobs", "job",
                 "apply", "wday", "cxs", "error", "notfound", "index"}

_WD_HOST = re.compile(r"^([A-Za-z0-9_-]{2,60})\.([A-Za-z0-9_-]{2,20})"
                     r"\.myworkdayjobs\.com$")


def _slug_ok(s: str) -> bool:
    return bool(s) and len(s) <= 80 and s.lower() not in STOP \
        and not s.startswith("favicon") and re.fullmatch(r"[A-Za-z0-9_.-]+", s)


def extract(key: str, mode: str, url: str) -> list[str]:
    """One archived URL → 0..n slug rows (path/host/workday forms)."""
    try:
        p = urllib.parse.urlsplit(url)
    except ValueError:
        return []
    host = (p.hostname or "").lower()
    path = p.path or "/"
    segs = [s for s in path.split("/") if s]

    if mode == "workday":
        m = _WD_HOST.match(host)
        if not m:
            return []
        tenant_l, inst = m.group(1), m.group(2).lower()
        if tenant_l.lower() in STOP:
            return []
        # the archived PATH preserves Workday's case (the CXS API is
        # case-sensitive: `Cox_External`, not `cox_external`) — prefer it
        cx = _WD_CXS.search(path)
        if cx:
            tenant, site = cx.group(1), cx.group(2)
            if site.lower() in _WD_SITE_STOP:
                return []
            return [("triple", f"{tenant}|{inst}|{site}")]
        loc = _LOCALE.match(path)
        if loc:
            site = loc.group(1)
            if site.lower() not in _WD_SITE_STOP:
                return [("triple",
                         f"{tenant_l}|{inst}|{site}")]
        return [("pair", f"{tenant_l}|{inst}")]

    if mode == "host":
        suffix = next(q[4] for q in QUERIES if q[0] == key)
        if not host.endswith(suffix):
            return []
        label = host[: -len(suffix)]
        if "." in label or not _slug_ok(label):
            return []
        return [label]

    # mode == "workstream" / "mokahr" / "path"
    if mode == "workstream":
        if len(segs) >= 2 and segs[0] == "j":
            if _slug_ok(segs[1]):
                return [segs[1]]
        return []
    if mode == "mokahr":
        # app.mokahr.com/social-recruitment/<slug>/<n> — the slug is the
        # SECOND segment (the first is the platform's own prefix)
        if len(segs) >= 2 and segs[0] == "social-recruitment":
            if _slug_ok(segs[1]):
                return [segs[1]]
        return []
    # the generic first-segment form
    if key.startswith("greenhouse") and "embed" in segs[:1]:
        m = _GH_FOR.search(url)
        if m and _slug_ok(m.group(1)):
            return [m.group(1)]
        return []
    if segs and _slug_ok(segs[0]):
        return [segs[0]]
    return []


def _fetch(url: str, timeout: int = 90) -> tuple[int, str]:
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:200]
    except Exception as e:                                     # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"


def _pages_hint(domain: str) -> int | None:
    """→ the page count, or None when unavailable.

    Measured response form (the runner, 2026-12-24): `[["numpages"],
    ["419"]]` — a JSON array, NOT a bare integer (the sandbox could not
    measure this: web.archive.org is egress-refused).
    """
    st, body = _fetch(f"{CDX}?url={urllib.parse.quote(domain)}"
                      "&matchType=domain&output=json&showNumPages=true",
                      timeout=120)
    if st != 200:
        return None
    try:
        rows = json.loads(body)
        if isinstance(rows, list) and len(rows) >= 2 and rows[1] \
                and str(rows[1][0]).isdigit():
            return int(rows[1][0])
    except ValueError:
        pass
    return None


def _batch(domain: str, resume: str = "", limit: int = 20000) -> tuple[list[str], str]:
    """→ (urls, next_resume_key). The resumeKey form, NOT page pagination:
    `collapse=urlkey` is applied AFTER pagination, so a page-based query
    yields mostly-collapsed (empty) pages (measured: a 150k-row page gave
    2 slugs). The resumeKey walk collapses as it scans — the documented
    way to enumerate unique URLs."""
    q = (f"{CDX}?url={urllib.parse.quote(domain)}&matchType=domain"
         f"&output=json&fl=original&collapse=urlkey&limit={limit}"
         f"&showResumeKey=true")
    if resume:
        q += f"&resumeKey={urllib.parse.quote(resume, safe='')}"
    st, body = _fetch(q, timeout=180)
    if st != 200:
        raise RuntimeError(f"cdx http {st}: {body[:80]!r}")
    try:
        rows = json.loads(body)
    except ValueError:
        raise RuntimeError(f"cdx non-json: {body[:80]!r}")      # noqa: B904
    urls: list[str] = []
    next_resume = ""
    for row in rows:
        if not (isinstance(row, list) and row and isinstance(row[0], str)):
            continue
        val = row[0]
        if val in ("original", "urlkey", "url"):
            continue                        # the fl column header row
        if val.startswith("http"):
            urls.append(val)
        else:
            next_resume = val              # the trailing resume key
    return urls, next_resume


def _load_pool(path: Path) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text())
        except ValueError:
            pass
    return {}


def _atomic_write(path: Path, data) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1) if not isinstance(data, str)
                   else data)
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int,
                    default=int(os.environ.get("CDX_BUDGET", 480)))
    ap.add_argument("--max-pages", type=int, default=60)
    ap.add_argument("--only", default="")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    POOLS.mkdir(parents=True, exist_ok=True)
    state = _load_pool(STATE)
    queries: dict = state.setdefault("queries", {})
    # seed the workday side-pools from disk (cross-run dedupe — the CDX
    # pages repeat the same tenant URLs many times)
    _TRIPLES.update(_load_pool(POOLS / "cdx_workday.json").get("workday", []))
    if (POOLS / "cdx_wd_pairs.txt").exists():
        _PAIRS.update(l.strip() for l in
                      (POOLS / "cdx_wd_pairs.txt").read_text().splitlines()
                      if l.strip())
    t0 = time.time()
    budget = max(60, a.budget)
    new_slugs = 0
    new_pairs = 0
    new_triples = 0
    pages_done = 0
    done_all = True

    # the per-query sampling cap: 600 pages × ~3,000 archived URL keys
    # ≈ 1.8M URLs per platform — far beyond what slug discovery needs
    for key, ats, domain, mode, _sfx in QUERIES:
        if a.only and key != a.only:
            continue
        if time.time() - t0 > budget:
            done_all = False
            break
        q = queries.setdefault(key, {"done": False, "slugs": 0,
                                     "pages_hint": None, "resume": "",
                                     "batches": 0})
        if q.get("done"):
            continue
        if q.get("pages_hint") is None:
            hint = _pages_hint(domain)
            if hint is None:
                # the hint is an optimization, never a gate
                hint = 400
                q["hint_unknown"] = True
            q["pages_hint"] = hint
            print(f"[cdx] {key}: pages_hint={hint}", flush=True)
            if hint == 0:
                q["done"] = True
                continue
        pool_path = POOLS / f"cdx_{key}.json"
        pool = _load_pool(pool_path)
        have: set[str] = set(pool.get(ats, []))
        batches = 0
        while batches < a.max_pages and time.time() - t0 <= budget:
            try:
                urls, nxt = _batch(domain, q.get("resume", ""))
            except RuntimeError as e:
                print(f"[cdx] {key} batch: {e} — resting", flush=True)
                break
            batches += 1
            pages_done += 1
            if batches == 1:
                print(f"[cdx] {key}: {len(urls)} rows head={urls[:2]} "
                      f"resume={'yes' if nxt else 'END'}", flush=True)
            if not urls:
                q["done"] = True          # the index is exhausted
                break
            before = len(have)
            for u in urls:
                for item in extract(key, mode, u):
                    # the workday branch yields (kind, value); the path/host
                    # branches yield bare slugs — normalize here
                    if isinstance(item, tuple):
                        kind, val = item
                    else:
                        kind, val = "slug", item
                    if kind == "triple":
                        if val not in _TRIPLES:
                            _TRIPLES.add(val)
                            _TRIPLES_NEW.append(val)
                    elif kind == "pair":
                        if val not in _PAIRS:
                            _PAIRS.add(val)
                            _PAIRS_NEW.append(val)
                    elif val not in have:
                        have.add(val)
            if len(have) > before:
                q["slugs"] = len(have)
                # commit the pool incrementally (a crash loses ≤ batch)
                pool[ats] = sorted(have)
                if not a.dry_run:
                    _atomic_write(pool_path, pool)
            q["resume"] = nxt
            q["batches"] = int(q.get("batches", 0)) + 1
            if not nxt:
                q["done"] = True          # no further resume key
                break
            if not a.dry_run:
                state["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                time.gmtime())
                _atomic_write(STATE, state)
        if not q.get("done"):
            done_all = False
        q["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        print(f"[cdx] {key}: batches={q.get('batches')} "
              f"slugs={q.get('slugs')} done={q.get('done')} "
              f"(+{len(_PAIRS_NEW)} pairs, +{len(_TRIPLES_NEW)} triples "
              f"this run)", flush=True)
        if time.time() - t0 > budget:
            done_all = False
            break

    # the workday side-pools (atomic, only when they changed)
    if not a.dry_run:
        if _PAIRS_NEW:
            pairs_path = POOLS / "cdx_wd_pairs.txt"
            existing: set[str] = set()
            if pairs_path.exists():
                existing = {l.strip() for l in pairs_path.read_text().splitlines()
                            if l.strip()}
            existing.update(_PAIRS)
            _atomic_write(pairs_path, "\n".join(sorted(existing)) + "\n")
            new_pairs = len(_PAIRS_NEW)
        if _TRIPLES_NEW:
            tp = _load_pool(POOLS / "cdx_workday.json")
            tset = set(tp.get("workday", []))
            tset.update(_TRIPLES)
            tp["workday"] = sorted(tset)
            _atomic_write(POOLS / "cdx_workday.json", tp)
            new_triples = len(_TRIPLES_NEW)
        state["rounds"] = int(state.get("rounds", 0)) + 1
        state["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        _atomic_write(STATE, state)

    total = sum(q.get("slugs", 0) for q in queries.values())
    print(f"[cdx-harvest] pages={pages_done} total_slugs={total} "
          f"pairs={len(_PAIRS)} triples={len(_TRIPLES)} done_all={done_all} "
          f"{time.time()-t0:.0f}s")
    if os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a") as f:
            f.write(f"CDX_DONE={'1' if done_all else '0'}\n")
            f.write(f"CDX_TOTAL={total}\n")
    return 0


# module-level side pools (kept small: workday only)
_PAIRS: set[str] = set()
_PAIRS_NEW: list[str] = []
_TRIPLES: set[str] = set()
_TRIPLES_NEW: list[str] = []


if __name__ == "__main__":
    sys.exit(main())
