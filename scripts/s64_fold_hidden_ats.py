#!/usr/bin/env python3
"""s64_fold_hidden_ats.py — THE FOLD (S64, the user's directive: custom
boards "fold into the existing ATS track as newly discovered slugs").

The custom/custom_unknown boards whose careers page hides a KNOWN ATS
platform behind the custom domain (the adapter-queue fingerprint's
discovery) get folded: the slug is extracted from the careers HTML, the
platform API is probed THROUGH THE EDGE PROXY (the S63 CDN-POP egress
law — the probes that failed from the datacenter egress at resolve time
hid these boards), and the live ones are seeded into the directory DB
+ the report record flips to ats_live (the fetch passes then cover them
through the platform FETCHERS).

Slug extraction per platform (the hidden forms measured S64):
  greenhouse — boards.greenhouse.io/embed/job_board/js?for=<slug>
               (also the plain path link form)
  workday    — <tenant>.<wdN>.myworkdayjobs.com/<site>
  ashby      — og:url jobs.ashbyhq.com/<slug> / app.ashbyhq.com assets
  lever      — jobs.lever.co/<slug>
  smartrecruiters — the careersite job links smartrecruiters.com/<co>/<id>

Usage:
  python3 scripts/s64_fold_hidden_ats.py [--budget 600] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DB = REPO / "ingest/data/ats_directory.db"
REPORT = REPO / "ingest/data/tech_directory/report.json"
QUEUE = REPO / "ingest/data/tech_directory/adapter_queue.json"

EDGE_PROXIES = [
    "https://jsr-edge-proxy-ariellebridget3.netlify.app/proxy",
    "https://jsr-edge-proxy-tonosuman293.netlify.app/proxy",
]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}

PLATS = ("workday", "greenhouse", "lever", "smartrecruiters", "ashby",
         "bamboohr", "personio", "rippling")
# NOTE: teamtailor custom-domain boards (careers.<co> with the CDN
# signature) are NOT slug folds — they go through the teamtailor-custom
# JSON-feed adapter (s64_teamtailor_feed.py).

GH_EMBED = re.compile(r"boards\.greenhouse\.io/embed/job_board(?:/js)?"
                      r"\?for=([A-Za-z0-9_.-]{2,80})")
GH_LINK = re.compile(r"(?:job-)?boards\.greenhouse\.io/([A-Za-z0-9_.-]{2,80})")
WD = re.compile(r"([a-z0-9][a-z0-9-]{1,60})\.(wd\d)\.myworkdayjobs\.com"
                r"(?:/([A-Za-z0-9_]{2,80}))?")
ASHBY = re.compile(r"jobs\.ashbyhq\.com/([A-Za-z0-9_.-]{2,80})")
LEVER = re.compile(r"jobs\.lever\.co/([A-Za-z0-9_.-]{2,80})")
SR_LINK = re.compile(r"smartrecruiters\.com/([A-Za-z0-9_]{2,80})/\d{6,}")


def _pget(url: str, i: int, timeout: int = 30,
          method: str = "GET", payload: bytes | None = None,
          ctype: str = "application/json") -> tuple[int, str]:
    import urllib.parse                                # noqa: PLC0415
    p = EDGE_PROXIES[i % len(EDGE_PROXIES)]
    q = p + "?u=" + urllib.parse.quote(url, safe="")
    if method == "POST":
        q += "&m=POST"
    req = urllib.request.Request(q, data=payload, headers={
        "Content-Type": ctype, **UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:                                    # noqa: BLE001
        return 0, ""


def extract_slug(platform: str, html: str) -> str:
    if platform == "greenhouse":
        m = GH_EMBED.search(html) or GH_LINK.search(html)
        return m.group(1) if m else ""
    if platform == "workday":
        m = WD.search(html)
        if not m:
            return ""
        site = m.group(3) or ""
        return f"{m.group(1)}|{m.group(2)}|{site}" if site else ""
    if platform == "ashby":
        m = ASHBY.search(html)
        return m.group(1) if m else ""
    if platform == "lever":
        m = LEVER.search(html)
        return m.group(1) if m else ""
    if platform == "smartrecruiters":
        m = SR_LINK.search(html)
        return m.group(1) if m else ""
    return ""


def probe_api(platform: str, slug: str, i: int) -> tuple[str, int, str]:
    """Proxy-backed platform-API probe → (status, jobs, company)."""
    if platform == "greenhouse":
        st, b = _pget(f"https://boards-api.greenhouse.io/v1/boards/"
                      f"{slug}/jobs?content=false", i)
        if st == 200:
            try:
                d = json.loads(b)
                co = (d.get("meta") or {}).get("company_name") or ""
                return ("live", len(d.get("jobs") or []), co)
            except ValueError:
                return ("error", 0, "")
        return ("dead" if st == 404 else "error", 0, "")
    if platform == "lever":
        st, b = _pget(f"https://api.lever.co/v0/postings/{slug}?mode=json",
                      i)
        if st == 200:
            try:
                d = json.loads(b)
                return ("live", len(d) if isinstance(d, list) else 0, "")
            except ValueError:
                return ("error", 0, "")
        return ("dead" if st == 404 else "error", 0, "")
    if platform == "smartrecruiters":
        st, b = _pget(f"https://api.smartrecruiters.com/v1/companies/"
                      f"{slug}/postings?limit=1", i)
        if st == 200:
            try:
                d = json.loads(b)
                return ("live", int(d.get("totalFound") or 0), slug)
            except ValueError:
                return ("error", 0, "")
        return ("dead" if st == 404 else "error", 0, "")
    if platform == "ashby":
        st, b = _pget(f"https://jobs.ashbyhq.com/{slug}", i)
        if st == 200 and len(b) > 10_000:
            return ("live", b.count('"title":'), "")
        if st == 404:
            return ("dead", 0, "")
        return ("error", 0, "")
    if platform == "workday":
        tenant, inst, site = (slug.split("|") + ["", "", ""])[:3]
        body = json.dumps({"appliedFacets": {}, "limit": 1,
                           "offset": 0, "searchText": ""}).encode()
        st, b = _pget(f"https://{tenant}.{inst}.myworkdayjobs.com/wday/cxs/"
                      f"{tenant}/{site}/jobs", i, method="POST",
                      payload=body)
        if st == 200:
            try:
                return ("live", int(json.loads(b).get("total") or 0),
                        tenant)
            except ValueError:
                return ("error", 0, "")
        return ("dead" if st in (404, 422) else "error", 0, "")
    return ("error", 0, "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=600)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    q = json.loads(QUEUE.read_text())["boards"]
    targets = {k: v for k, v in q.items() if v["platform"] in PLATS}
    rep = json.loads(REPORT.read_text())
    report = rep.setdefault("companies", {})

    t0 = time.time()
    folded = skipped = 0
    conn = sqlite3.connect(DB, timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    print(f"[fold] {len(targets)} platform-hidden boards to fold", flush=True)
    for i, (name, v) in enumerate(sorted(targets.items())):
        if time.time() - t0 > a.budget:
            print(f"[fold] budget reached ({i}/{len(targets)})")
            break
        plat = v["platform"]
        st, body = _pget(v["url"], i)
        if st != 200 or not body:
            print(f"  {name:26s} [page {st}] SKIP")
            skipped += 1
            continue
        slug = extract_slug(plat, body)
        if not slug:
            print(f"  {name:26s} [{plat}] no slug in page — queue for "
                  f"adapter research")
            q[name]["adapter"] = f"RESEARCH:{plat}"
            skipped += 1
            continue
        pstat, jobs, co = probe_api(plat, slug, i + 1)
        line = f"  {name:26s} [{plat:14s}] {slug:40s} → {pstat} {jobs}"
        print(line, flush=True)
        if pstat != "live":
            # [S64] DB-evidence fallback: a probe that errors through
            # both egresses may still be an ALREADY-live DB row (the
            # wd instance flakiness class) — the row is the evidence
            row = conn.execute("SELECT job_count, status, company FROM "
                               "directory WHERE ats=? AND slug=? COLLATE "
                               "NOCASE", (plat, slug)).fetchone()
            if row and row[1] == "live":
                pstat, jobs = "live", row[0]
                print(f"    (DB evidence: live row, {jobs} jobs — folding)")
            else:
                skipped += 1
                continue
        rec = report.setdefault(name, {"name": name})
        rec.update({"ats": plat, "slug": slug, "status": "ats_live",
                    "jobs": jobs, "folded_at": now})
        if co:
            rec["company_on_platform"] = co
        if a.dry_run:
            folded += 1
            continue
        row = conn.execute("SELECT status FROM directory WHERE ats=? "
                           "AND slug=?", (plat, slug)).fetchone()
        if row is None:
            conn.execute(
                "INSERT OR IGNORE INTO directory (ats, slug, company, "
                "job_count, status, last_probed_at) VALUES (?,?,?,?,?,?)",
                (plat, slug, name, jobs, "live", now))
        elif row[0] in ("dead", "error", "pending"):
            conn.execute(
                "UPDATE directory SET status='live', job_count=?, "
                "attempts=0, last_probed_at=? WHERE ats=? AND slug=?",
                (jobs, now, plat, slug))
        conn.commit()
        q[name]["adapter"] = f"FOLDED:{plat}"
        folded += 1
    conn.close()
    if not a.dry_run:
        REPORT.write_text(json.dumps(rep, indent=1))
        QUEUE.write_text(json.dumps({"boards": q}, indent=1))
    print(f"[fold] folded {folded} boards into the ATS track "
          f"({skipped} skipped/queued)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
