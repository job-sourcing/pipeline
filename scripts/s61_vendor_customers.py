#!/usr/bin/env python3
"""s61_vendor_customers.py — the VENDOR CUSTOMER-LIST slug front (S61).

THE STRATEGY (the user's directive — "go after public info on their client
list"): every ATS vendor publishes a customer page whose logos/case-study
links name real companies. A company named on <vendor>'s customer page is
a very high-prior slug for THAT platform — the derivation success rate is
far above the blind LCA-name grinder (which tries 4 platforms per name).

Measured page inventory (2026-12-24):
  ashbyhq.com/customers         462 logo alts   (Xero, Shopify, Ramp, ...)
  teamtailor.com/customers      167 logo alts   (Lotus, AB Tasty, Åhléns, ...)
  smartrecruiters.com/customers  31 alts + success links
  lever.co/customers             14 alts (Lucidworks, Hot Topic, Kinsta, ...)
  greenhouse.io/customer-stories 12 alts + 13 story links (zapier, hipages)
  recruitee.com/customer-stories 62 alts + 29 story links (bunq, heras, ...)
  bamboohr.com/customers          7 alts + 18 story links (aapc, cypfer, ...)
  jazzhr.com/customers            (JS logos — link/name mining)
  pinpointhq.com/customers        (JS logos — link/name mining)

THE MECHANICS: names → normalized candidate slugs (≤3 variants) → the
platform's own probe contract (the merged 22-platform registry) → a live
probe lands live with the vendor page's display name as evidence; a miss
is recorded for the grinder's queue. Workable is census-owned (no probe).

Usage:
  python3 scripts/s61_vendor_customers.py [--workers 6] [--dry-run]
                                          [--only ashby] [--out FILE]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DB = REPO / "ingest/data/ats_directory.db"
OUT = REPO / "ingest/data/ats_seed/vendor_customers.json"
sys.path.insert(0, str(REPO / "ingest" / "scripts"))
sys.path.insert(0, str(REPO / "scripts"))

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml"}
T = 25

# (vendor-ats, page url, extract kinds, probe-ats-or-None)
VENDORS = [
    ("ashby", "https://www.ashbyhq.com/customers", ("alt",), "ashby"),
    ("teamtailor", "https://www.teamtailor.com/customers", ("alt",),
     "teamtailor"),
    ("smartrecruiters", "https://www.smartrecruiters.com/customers",
     ("alt", "link"), "smartrecruiters"),
    ("lever", "https://www.lever.co/customers", ("alt",), "lever"),
    ("greenhouse", "https://www.greenhouse.io/customer-stories",
     ("alt", "link"), "greenhouse"),
    ("recruitee", "https://www.recruitee.com/customer-stories",
     ("alt", "link"), "recruitee"),
    ("bamboohr", "https://www.bamboohr.com/customers", ("alt", "link"),
     "bamboohr"),
    ("jazzhr", "https://www.jazzhr.com/customers", ("alt", "link"), "jazzhr"),
    ("pinpoint", "https://www.pinpointhq.com/customers", ("alt", "link"),
     "pinpoint"),
    # the census lane owns workable — names only (no row probe exists)
    ("workable", "https://www.workable.com/customers", ("alt",), None),
]

# generic alt noise (social icons, ui glyphs, the vendor's own name)
ALT_STOP = {"logo", "icon", "facebook", "linkedin", "youtube", "instagram",
            "tiktok", "twitter", "x", "arrow", "close", "menu", "search",
            "play", "pause", "chevron", "loading", "avatar", "image",
            "greenhouse", "teamtailor", "recruitee", "bamboohr", "jazzhr",
            "pinpoint", "smartrecruiters", "lever", "ashby", "workable",
            "tellent recruitee", "master_recruitee_colour"}
LEGAL = {"inc", "llc", "corp", "co", "ltd", "gmbh", "the", "company",
         "corporation", "plc", "sa", "ag", "bv", "nv", "srl", "pty",
         "limited", "lp", "llp", "incorporated", "group", "holdings"}
LINK_RE = re.compile(r'href="([^"]+)"')


def _get(url: str) -> str:
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=T) as r:
            return r.read().decode("utf-8", "replace")
    except Exception as e:                                      # noqa: BLE001
        print(f"[vendor] fetch {url}: {type(e).__name__}", file=sys.stderr)
        return ""


def _norm(name: str) -> str:
    n = unicodedata.normalize("NFKD", name)
    n = "".join(c for c in n if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", n.lower())


def _variants(name: str) -> list[str]:
    """≤3 slug candidates from one display name."""
    n = _norm(name)
    words = [w for w in re.split(r"[^a-z0-9]+", name.lower()) if w]
    while len(words) > 1 and words[-1] in LEGAL:
        words = words[:-1]
    out = [n]
    joined = "".join(words)
    if joined and joined != n:
        out.append(joined)
    if len(words) > 1 and words[0] not in LEGAL:
        out.append(words[0])
    seen, uniq = set(), []
    for s in out:
        if s and s not in seen and 2 <= len(s) <= 60:
            seen.add(s)
            uniq.append(s)
    return uniq[:3]


def extract_names(html: str, kinds: tuple[str, ...]) -> list[str]:
    names: list[str] = []
    if "alt" in kinds:
        for alt in re.findall(r'alt="([^"]{2,60})"', html):
            a = alt.strip()
            if a.lower() in ALT_STOP or not re.search(r"[A-Za-z]", a):
                continue
            if any(w in a.lower() for w in ("icon", "logo", "portrait",
                                            "navigation")):
                continue
            names.append(a)
    if "link" in kinds:
        for href in LINK_RE.findall(html):
            if not re.search(r"(?:customer|stor)", href, re.IGNORECASE):
                continue
            seg = [s for s in re.split(r"[/#?]", href) if s]
            if not seg:
                continue
            slug = seg[-1]
            if re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+){0,5}", slug):
                phrase = slug.replace("-", " ")
                if len(words := phrase.split()) <= 5:
                    names.append(phrase)
    # dedupe preserving order
    seen, uniq = set(), []
    for n in names:
        k = n.lower()
        if k not in seen:
            seen.add(k)
            uniq.append(n)
    return uniq


def _probes() -> dict:
    import build_ats_directory as batd                            # noqa: PLC0415
    import s57_new_probes as s57                                 # noqa: PLC0415
    reg = dict(batd.PROBES)
    for name in dir(s57):
        if name.startswith("probe_"):
            reg.setdefault(name[6:], getattr(s57, name))
    return reg


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--only", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()

    probes = _probes()
    report: dict[str, dict] = {}
    if os.path.exists(a.out):
        try:
            report = json.loads(open(a.out).read())
        except ValueError:
            report = {}

    import build_ats_directory as batd                            # noqa: PLC0415
    conn = batd._connect()
    now = batd._now()
    total_live = 0

    for ats, url, kinds, probe_ats in VENDORS:
        if a.only and ats != a.only:
            continue
        html = _get(url)
        if not html:
            report[ats] = {"error": "fetch failed"}
            continue
        names = extract_names(html, kinds)
        cands: list[tuple[str, str]] = []
        seen = set()
        for n in names:
            for v in _variants(n):
                if v not in seen:
                    seen.add(v)
                    cands.append((v, n))
        print(f"[vendor] {ats}: {len(names)} names → {len(cands)} candidates",
              flush=True)
        if probe_ats is None or probe_ats not in probes:
            report[ats] = {"names": len(names), "probed": 0,
                           "note": "census-owned / no contract"}
            continue
        probe = probes[probe_ats]
        results: list[tuple[str, str, str, int, str]] = []
        lock_stop = False

        def work(item):
            slug, disp = item
            time.sleep(0.12)
            try:
                st, jobs, co = probe(slug)
            except Exception:                                     # noqa: BLE001
                st, jobs, co = "error", 0, ""
            return slug, disp, st, int(jobs or 0), co or ""

        t0 = time.time()
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            for res in ex.map(work, cands):
                results.append(res)
        live = [(s, d, j) for s, d, st, j, _c in results if st == "live"]
        live_slugs = sorted({s for s, _d, _j in live})
        new_live = 0
        if live and not a.dry_run:
            for slug, disp, jobs in live:
                row = conn.execute(
                    "SELECT status FROM directory WHERE ats=? AND slug=?",
                    (probe_ats, slug)).fetchone()
                if row is None:
                    conn.execute(
                        "INSERT OR IGNORE INTO directory (ats, slug, "
                        "company, job_count, status, last_probed_at) "
                        "VALUES (?,?,?,?,?,?)",
                        (probe_ats, slug, disp, jobs, "live", now))
                    new_live += 1
                elif row[0] in ("dead", "error", "pending"):
                    conn.execute(
                        "UPDATE directory SET status='live', job_count=?, "
                        "attempts=0, last_probed_at=?, company=CASE WHEN "
                        "directory.company='' THEN ? ELSE directory.company "
                        "END WHERE ats=? AND slug=?",
                        (jobs, now, disp, probe_ats, slug))
                    new_live += 1
            conn.commit()
        total_live += new_live
        errs = sum(1 for *_x, st, _j, _c in results if st == "error")
        report[ats] = {"names": len(names), "candidates": len(cands),
                       "live": len(live_slugs), "new_live": new_live,
                       "errors": errs,
                       "live_slugs": live_slugs[:400],
                       "seconds": round(time.time() - t0, 1)}
        print(f"[vendor] {ats}: live={len(live_slugs)} new_live={new_live} "
              f"errors={errs} ({time.time()-t0:.0f}s)", flush=True)
        if not a.dry_run:
            Path(a.out).write_text(json.dumps(report, indent=1) + "\n")

    if not a.dry_run:
        Path(a.out).write_text(json.dumps(report, indent=1) + "\n")
    print(f"[vendor] total new_live={total_live} → {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
