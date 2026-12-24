#!/usr/bin/env python3
"""s62_unicorn_expansion.py — the Series-B+ wide-net expansion of the
tech-company directory (S62, the user's directive: "go beyond 210 — all the
serie-B+ tech companies... dedupe with the startup board").

THE SOURCE: Wikipedia's List of unicorn startup companies (the keyless,
public, ~1500-company table — unicorns are by definition Series-B+; the
former-unicorn table carries the exited giants). One wikitext fetch, no API,
no key.

THE DEDUPE SETS (the user's "startup board" = the role-sweep's startup layer
— YC workatastartup + Wellfound + HN who-is-hiring — plus everything the
directory already covers):
  1. the roles inventories' company names (dmm/gen/gtm + the startup layer)
  2. the s51 genai boards (95)
  3. the tech_directory's existing companies.json
  4. the DB's live-board company names

The output: entries appended to companies.json as tier 4 (unicorns) with the
homepage DERIVED from the name (www.<slug>.com) — the resolver's
career-guess fallbacks carry the resolution; misses land in homepage_error
and get a second pass later.

Usage:
  python3 scripts/s62_unicorn_expansion.py [--dry-run] [--max 0]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
COMPANIES = REPO / "ingest/data/tech_directory/companies.json"
ROLES = REPO / "ingest/data/roles"
DB = REPO / "ingest/data/ats_directory.db"
UNI_URL = ("https://en.wikipedia.org/w/index.php?"
           "title=List_of_unicorn_startup_companies&action=raw")
UA = {"User-Agent": "jobsearch-research/1.0 (tech-directory-expansion)"}

# noise names in the tables that are not employers
STOP = {"google", "alphabet inc.", "meta platforms"}


def _wiki_name(cell: str) -> str:
    """[[Name]] / [[Name|display]] / plain text → the display name."""
    m = re.search(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", cell)
    if m:
        return (m.group(2) or m.group(1)).strip()
    return cell.strip()


def parse_tables(txt: str) -> list[dict]:
    lines = txt.split("\n")
    starts = [i for i, l in enumerate(lines)
              if l.startswith('{| class="wikitable')]
    out: list[dict] = []
    for si, i in enumerate(starts):
        header = " ".join(lines[i + 1:i + 12])
        if "Company" not in header:
            continue
        former = "Exit" in header          # the former-unicorn table
        j = i
        while j < len(lines) and not lines[j].startswith("|}"):
            j += 1
        block = lines[i:j]
        rows: list[str] = []
        cur: list[str] = []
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
            if not cells:
                continue
            name_cell = cells[0][1:]
            name = _wiki_name(name_cell)
            if not name or len(name) > 60 or name.lower() in STOP \
                    or not re.search(r"[A-Za-z]", name):
                continue
            # valuation = the first numeric-looking cell after the name
            val = ""
            for c in cells[1:3]:
                v = re.sub(r"[^0-9.]", "", c[1:].strip().replace(",", ""))
                if v:
                    val = v
                    break
            # country: the cell with flag templates or a bare country
            country = ""
            for c in cells:
                if "{{flag" in c.lower() or "{{flagicon" in c.lower():
                    m = re.search(r"\{\{(?:flag|flagicon)\|([^}]+)\}\}", c)
                    if m:
                        country = m.group(1).strip()
                        break
            if not country:
                # last-ish cells sometimes hold a bare country
                for c in cells[-4:]:
                    cc = c[1:].strip()
                    if 3 < len(cc) < 30 and re.fullmatch(
                            r"[A-Za-z .'&-]+(?<!^[0-9])", cc):
                        country = cc
                        break
            out.append({"name": name, "valuation_usd_b": val,
                        "country": country, "former": former})
    return out


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def dedupe_set() -> set[str]:
    names: set[str] = set()
    # 1. the roles inventories (the startup layer rides the same files)
    for inv in ROLES.glob("*_inventory.csv"):
        try:
            with inv.open(encoding="utf-8", errors="replace") as f:
                for row in csv.DictReader(f):
                    for k in ("company", "Company", "employer", "companyKey"):
                        if row.get(k):
                            names.add(_norm(row[k]))
        except Exception:                                    # noqa: BLE001
            pass
    # 2. the s51 genai boards
    try:
        d = json.loads((REPO / "ingest/data/ats_seed/s51_genai_boards.json"
                        ).read_text())
        for b in d.get("boards", []):
            if b.get("company"):
                names.add(_norm(b["company"]))
    except Exception:                                        # noqa: BLE001
        pass
    # 3. the tech directory's companies
    if COMPANIES.exists():
        for c in json.loads(COMPANIES.read_text()).get("companies", []):
            names.add(_norm(c["name"]))
    # 4. the DB's live company names
    try:
        import sqlite3                                     # noqa: PLC0415
        conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        for (co,) in conn.execute(
                "SELECT DISTINCT company FROM directory "
                "WHERE company != '' LIMIT 200000"):
            names.add(_norm(co))
        conn.close()
    except Exception:                                        # noqa: BLE001
        pass
    return names


def homepage_for(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "", name.lower()) or "x"
    return f"https://www.{slug[:30]}.com"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max", type=int, default=0)
    ap.add_argument("--src", default="/tmp/uni.txt")
    a = ap.parse_args()

    p = Path(a.src)
    if p.exists():
        txt = p.read_text(encoding="utf-8", errors="replace")
    else:
        req = urllib.request.Request(UNI_URL, headers=UA)
        txt = urllib.request.urlopen(req, timeout=60).read().decode(
            "utf-8", "replace")
    rows = parse_tables(txt)
    current = [r for r in rows if not r["former"]]
    former = [r for r in rows if r["former"]]
    print(f"parsed: current unicorns={len(current)} "
          f"former={len(former)}")

    have = dedupe_set()
    print(f"dedupe set: {len(have)} names (startup layer + directory + DB)")

    data = json.loads(COMPANIES.read_text()) if COMPANIES.exists() else {}
    companies = data.setdefault("companies", [])
    existing = {c["name"].lower() for c in companies}
    added = 0
    for r in current:
        if a.max and added >= a.max:
            break
        n = _norm(r["name"])
        if not n or n in have or r["name"].lower() in existing:
            continue
        companies.append({"name": r["name"],
                           "homepage": homepage_for(r["name"]),
                           "tier": 4, "country": r["country"],
                           "valuation_usd_b": r["valuation_usd_b"]})
        existing.add(r["name"].lower())
        added += 1
    print(f"added {added} unicorn entries (tier 4); "
          f"skipped {len(current) - added} (dupes)")
    if not a.dry_run:
        data["_readme"] = [
            "tech_directory/companies.json — THE TECH COMPANY DIRECTORY.",
            "tier 1-3: curated best-known employers (S61). tier 4: the",
            "Wikipedia unicorn wide-net (S62, Series-B+ by definition,",
            "deduped against the startup layer + the DB + tiers 1-3).",
        ]
        COMPANIES.write_text(json.dumps(data, indent=1))
        print(f"written: {COMPANIES} ({len(companies)} companies)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
