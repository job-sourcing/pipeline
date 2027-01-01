#!/usr/bin/env python3
"""s66_tier6b_merge.py — the tier-6b slice: Wikidata software companies
with a website and 1-49 employees (below the S65 emp>=50 cut). Small
employers — but tech companies with careers pages; the resolve pass and
the Netlify chain grind them like any tier-6 record."""
from __future__ import annotations
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "ingest/data/tech_directory"


def norm(name: str) -> str:
    s = name.lower()
    s = re.sub(r"\b(inc|llc|ltd|limited|corp|corporation|co|company|"
               r"plc|ag|sa|nv|bv|gmbh|holdings?|group|technologies|"
               r"technology|labs|systems|software|solutions)\b", " ", s)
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
            if r.get("site") and 1 <= emp(r) < 50]
    wave.sort(key=lambda r: -emp(r))
    added = 0
    for r in wave:
        k = norm(r["name"])
        if k in have:
            continue
        comps["companies"].append({
            "name": r["name"], "homepage": r["site"], "tier": 6,
            "wikidata": r["qid"], "employees": emp(r)})
        have.add(k)
        added += 1
    json.dump(comps, open(DATA / "companies.json", "w"), indent=1)
    print(f"[t6b] added {added} (1-49 emp) -> {len(comps['companies'])} total")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
