#!/usr/bin/env python3
"""s66_tier7_videogame_merge.py — merge the videogame-class enumeration
(wikidata_raw2.json) into companies.json as tier 7.

The class carries almost NO employee counts (P1128 sparse on game
studios) — the emp>=50 cut that made tier-6 meaningful yields ONE
company here. The notability proxy instead: Wikidata QID AGE (entities
created early are the notable ones — QID order roughly tracks creation
time). Take the lowest-N fresh QIDs with a website; the resolve pass +
the Netlify chain grind them; universities/electronics noise resolves
to error/custom classes harmlessly.
"""
from __future__ import annotations
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "ingest/data/tech_directory"
SLICE = 700


def norm(name: str) -> str:
    s = name.lower()
    s = re.sub(r"\b(inc|llc|ltd|limited|corp|corporation|co|company|"
               r"plc|ag|sa|nv|bv|gmbh|holdings?|group|technologies|"
               r"technology|labs|systems|software|solutions)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def qnum(r: dict) -> int:
    m = re.match(r"Q(\d+)", r.get("qid", ""))
    return int(m.group(1)) if m else 10 ** 9


def main() -> int:
    rows = json.loads((DATA / "wikidata_raw2.json").read_text())
    comps = json.load(open(DATA / "companies.json"))
    have = {norm(x["name"]) for x in comps["companies"]}
    fresh: dict[str, dict] = {}
    for r in rows:
        if not r["name"] or not r.get("site"):
            continue
        k = norm(r["name"])
        if k in have or k in fresh:
            continue
        fresh[k] = r
    wave = sorted(fresh.values(), key=qnum)[:SLICE]
    added = 0
    for r in wave:
        k = norm(r["name"])
        if k in have:
            continue
        try:
            emp = int(float(r.get("emp", "") or 0))
        except Exception:                                      # noqa: BLE001
            emp = 0
        comps["companies"].append({
            "name": r["name"], "homepage": r["site"], "tier": 7,
            "wikidata": r["qid"], "employees": emp})
        have.add(k)
        added += 1
    json.dump(comps, open(DATA / "companies.json", "w"), indent=1)
    print(f"[t7] videogame wave: +{added} -> {len(comps['companies'])} total")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
