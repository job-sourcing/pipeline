#!/usr/bin/env python3
"""s65_tier6_merge.py — merge the Wikidata SPARQL enumeration's best
slice (website + employees >= 50) into companies.json as tier 6.

The raw pool (wikidata_raw.json, 10.3k net-new vs the 66.6k dedupe set)
is mostly long-tail; the meaningful-employer slice is what merges now;
the rest stays in the raw file for future waves (the enumerator resumes
from it)."""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "ingest/data/tech_directory"


def norm(name: str) -> str:
    s = name.lower()
    s = re.sub(r"\b(inc|llc|ltd|limited|corp|corporation|co|company|"
               "plc|ag|sa|nv|bv|gmbh|holdings?|group|technologies|"
               "technology|labs|systems|software|solutions)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def main() -> int:
    rows = json.loads((DATA / "wikidata_raw.json").read_text())
    comps = json.load(open(DATA / "companies.json"))
    have = {norm(x["name"]) for x in comps["companies"]}
    seen: dict[str, dict] = {}
    for r in rows:
        if not r["name"]:
            continue
        k = norm(r["name"])
        if k in have or k in seen:
            continue
        seen[k] = r

    def emp(r: dict) -> int:
        try:
            return int(float(r.get("emp", "") or 0))
        except Exception:                                      # noqa: BLE001
            return 0

    wave = [r for r in seen.values()
            if r.get("site") and emp(r) >= 50]
    wave.sort(key=lambda r: -emp(r))
    added = 0
    for r in wave:
        k = norm(r["name"])
        if k in have:
            continue
        comps["companies"].append({
            "name": r["name"],
            "homepage": r["site"],
            "tier": 6,
            "wikidata": r["qid"],
            "employees": emp(r),
        })
        have.add(k)
        added += 1
    (DATA / "companies.json").write_text(
        json.dumps(comps, indent=1, ensure_ascii=False))
    print(f"[tier6] added {added} companies (website+emp>=50) -> "
          f"total {len(comps['companies'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
