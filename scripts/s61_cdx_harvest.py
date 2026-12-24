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


def _page(domain: str, page: int) -> list[str]:
    # pageSize=50 is the DEFAULT: one request returns a full zipnum-block
    # page (up to ~150k collapsed rows) — measured: a pageSize=1 request
    # costs the same tens of seconds for 1/50th of the rows, so the page
    # count from showNumPages only matches the iteration at the default
    q = (f"{CDX}?url={urllib.parse.quote(domain)}&matchType=domain"
         f"&output=json&fl=original&collapse=urlkey&page={page}")
    st, body = _fetch(q, timeout=120)
    if st != 200:
        raise RuntimeError(f"cdx http {st}: {body[:80]!r}")
    if len(body) > 90_000_000:
        raise RuntimeError(f"cdx page too large ({len(body)} bytes)")
    try:
        rows = json.loads(body)
    except ValueError:
        # the CDX server sometimes answers a plain-text error
        raise RuntimeError(f"cdx non-json: {body[:80]!r}")
    urls: list[str] = []
    for row in rows:
        if isinstance(row, list) and row and isinstance(row[0], str):
            urls.append(row[0])
        elif isinstance(row, dict):
            u = row.get("url") or row.get("original")
            if isinstance(u, str):
                urls.append(u)
    # the CDX json form carries the `fl` column name as a header row
    # (measured: a page yields ["original"] first) — drop it
    while urls and urls[0] in ("original", "urlkey", "url"):
        urls = urls[1:]
    return urls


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
    SAMPLE_CAP = 600
    for key, ats, domain, mode, _sfx in QUERIES:
        if a.only and key != a.only:
            continue
        if time.time() - t0 > budget:
            done_all = False
            break
        q = queries.setdefault(key, {"done": False, "slugs": 0,
                                     "pages_hint": None, "sampled": []})
        if q.get("done"):
            continue
        if q.get("pages_hint") is None:
            hint = _pages_hint(domain)
            if hint is None:
                # the hint is an optimization, never a gate — sample a
                # bounded range when it is unavailable
                hint = 400
                q["hint_unknown"] = True
            q["pages_hint"] = hint
            print(f"[cdx] {key}: pages_hint={hint}", flush=True)
            if hint == 0:
                q["done"] = True
                continue
        hint = int(q["pages_hint"])
        sampled: list[int] = q.setdefault("sampled", [])
        have_pages: set[int] = set(sampled)
        pool_path = POOLS / f"cdx_{key}.json"
        pool = _load_pool(pool_path)
        have: set[str] = set(pool.get(ats, []))
        pages = 0
        empty_streak = 0
        while pages < a.max_pages and time.time() - t0 <= budget:
            if len(sampled) >= min(hint, SAMPLE_CAP):
                q["done"] = True
                break
            # RANDOM page sampling: the urlkey index is alphabetically
            # sorted, so a sequential cursor only ever covers one slice of
            # it — sampling spreads the coverage across the whole index
            page = random.randrange(hint)
            tries = 0
            while page in have_pages and tries < 8:
                page = random.randrange(hint)
                tries += 1
            if page in have_pages:
                q["done"] = True      # the sampled set is dense — done
                break
            try:
                urls = _page(domain, page)
            except RuntimeError as e:
                print(f"[cdx] {key} page {page}: {e} — resting", flush=True)
                break
            pages += 1
            pages_done += 1
            if pages == 1:
                print(f"[cdx] {key} page {page}: {len(urls)} rows "
                      f"head={urls[:2]}", flush=True)
            sampled.append(page)
            have_pages.add(page)
            if not a.dry_run:
                state["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                time.gmtime())
                _atomic_write(STATE, state)
            if not urls:
                empty_streak += 1
                if empty_streak >= 3:
                    q["done"] = True
                    print(f"[cdx] {key}: empty x3 — done", flush=True)
                    break
                continue
            empty_streak = 0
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
                # commit the pool incrementally (a crash loses ≤ page)
                pool[ats] = sorted(have)
                if not a.dry_run:
                    _atomic_write(pool_path, pool)
        if not q.get("done"):
            done_all = False
        q["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        print(f"[cdx] {key}: sampled={len(sampled)}/{min(hint, SAMPLE_CAP)} "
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
