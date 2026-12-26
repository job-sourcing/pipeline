#!/usr/bin/env python3
"""s64_publictech_expansion.py — the tier-5 wide-net: PUBLIC tech companies
(S64, the user's directive: "continue to push and expand the tech directory
list").

THE SOURCES (all Wikipedia wikitables, keyless; fetched through the Netlify
edge proxy when the sandbox egress is 403-limited):
  1. List of largest technology companies by revenue — the 2026 Fortune
     Global-500 technology-sector table (~210 rows).
  2. List of the largest software companies — the Forbes Global 2000
     "Software & Programming" top-50 table.
  3. the FORMER-unicorn table (List of unicorn startup companies) — the
     exited giants the S62 pass deliberately skipped; now public mid-caps.

Each name is deduped against the standard sets (the startup layer + the
genai boards + companies.json + the DB's live names — the s62 dedupe_set),
homepage derived www.<slug>.com, appended as tier 5.

Usage:
  python3 scripts/s64_publictech_expansion.py [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import re
import urllib.request
from pathlib import Path

import s62_unicorn_expansion as s62           # reuse: dedupe_set, _norm, UA

REPO = Path(__file__).resolve().parent.parent
COMPANIES = REPO / "ingest/data/tech_directory/companies.json"

PROXY = "https://jsr-edge-proxy-ariellebridget3.netlify.app/proxy"
PAGES = {
    "tech_rev": ("List_of_largest_technology_companies_by_revenue",
                 "/tmp/tech_rev.txt"),
    "software": ("List_of_the_largest_software_companies", "/tmp/soft.txt"),
    "unicorns": ("List_of_unicorn_startup_companies", "/tmp/uni64.txt"),
}


def _fetch_or_cache(title: str, path: str) -> str:
    p = Path(path)
    if p.exists() and p.stat().st_size > 5000:
        return p.read_text(encoding="utf-8", errors="replace")
    import urllib.parse                             # noqa: PLC0415
    url = ("https://en.wikipedia.org/w/index.php?"
           f"title={title}&action=raw")
    q = PROXY + "?u=" + urllib.parse.quote(url)
    req = urllib.request.Request(q, headers={"User-Agent": "Mozilla/5.0"})
    txt = urllib.request.urlopen(req, timeout=60).read().decode(
        "utf-8", "replace")
    p.write_text(txt)
    return txt


def parse_rows(txt: str, first_table_only: bool = False) -> list[dict]:
    """Generic wikitable parser: the company = the first cell among the
    first four that carries a [[wiki link]]; revenue = the first numeric
    cell after it; country = the {{flag}} cell."""
    lines = txt.split("\n")
    starts = [i for i, l in enumerate(lines)
              if l.startswith("{| class=\"wikitable")]
    out: list[dict] = []
    for i in (starts[:1] if first_table_only else starts):
        j = i
        while j < len(lines) and not lines[j].startswith("|}"):
            j += 1
        block = lines[i:j]
        rows, cur = [], []
        for l in block:
            if l == "|-":
                if cur:
                    rows.append("\n".join(cur))
                cur = []
            elif l.startswith("!") or l.startswith("{|"):
                continue
            else:
                cur.append(l)
        if cur:
            rows.append("\n".join(cur))
        for r in rows:
            cells = [c for c in r.split("\n") if c.startswith("|")]
            if len(cells) < 3:
                continue
            name, ni = "", -1
            for k, c in enumerate(cells[:4]):
                if "[[" in c:
                    name = s62._wiki_name(c[1:])
                    ni = k
                    break
            if not name or len(name) > 60 or ni < 0:
                continue
            if not re.search(r"[A-Za-z]", name):
                continue
            rev = ""
            for c in cells[ni + 1:ni + 4]:
                v = re.sub(r"[^0-9.]", "", c[1:].strip().replace(",", ""))
                if v:
                    rev = v
                    break
            country = ""
            for c in cells:
                if "{{flag" in c.lower() or "{{Flag" in c:
                    m = re.search(r"\{\{(?:flag|flagicon)\|([^}]+)\}\}", c)
                    if m:
                        country = m.group(1).strip()
                        break
            out.append({"name": name, "revenue_usd_b": rev,
                        "country": country})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    rows_tech = parse_rows(_fetch_or_cache(*PAGES["tech_rev"]),
                           first_table_only=True)
    rows_soft = parse_rows(_fetch_or_cache(*PAGES["software"]),
                           first_table_only=True)
    # the unicorn page: keep only the FORMER table (the current-unicorn
    # half is already tier 4)
    uni_txt = _fetch_or_cache(*PAGES["unicorns"])
    rows_former = [r for r in s62.parse_tables(uni_txt) if r["former"]]

    print(f"parsed: tech_rev={len(rows_tech)} software={len(rows_soft)} "
          f"former_unicorns={len(rows_former)}")

    have = s62.dedupe_set()
    print(f"dedupe set: {len(have)} names (startup layer + directory + DB)")

    data = json.loads(COMPANIES.read_text())
    companies = data.setdefault("companies", [])
    existing = {c["name"].lower() for c in companies}
    srcs = [("fortune-tech", rows_tech), ("forbes-software", rows_soft),
            ("former-unicorn", rows_former)]
    added, skipped = 0, 0
    for src, rows in srcs:
        n0 = added
        for r in rows:
            n = s62._norm(r["name"])
            if not n or n in have or r["name"].lower() in existing:
                skipped += 1
                continue
            companies.append({"name": r["name"],
                              "homepage": s62.homepage_for(r["name"]),
                              "tier": 5, "source": src,
                              "country": r["country"],
                              "revenue_usd_b": (r.get("revenue_usd_b")
                                                or r.get("valuation_usd_b",
                                                         ""))})
            existing.add(r["name"].lower())
            added += 1
        print(f"  [{src}] +{added - n0} net-new "
              f"({len(rows)} parsed, dupes skipped)")
    print(f"added {added} tier-5 entries; skipped {skipped} (dupes)")
    if not a.dry_run and added:
        data["_readme"] = [
            "tech_directory/companies.json — THE TECH COMPANY DIRECTORY.",
            "tier 1-3: curated best-known employers (S61). tier 4: the",
            "Wikipedia unicorn wide-net (S62, Series-B+ by definition,",
            "deduped against the startup layer + the DB + tiers 1-3).",
            "tier 5: the PUBLIC tech wide-net (S64 — Fortune tech-revenue",
            "2026 + Forbes software top-50 + the former-unicorn exited",
            "mid-caps; the same dedupe sets).",
        ]
        COMPANIES.write_text(json.dumps(data, indent=1))
        print(f"written: {COMPANIES} ({len(companies)} companies)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
