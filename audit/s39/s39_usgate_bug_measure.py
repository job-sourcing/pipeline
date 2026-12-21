#!/usr/bin/env python3
"""S39 P0 measurement: how many rows does the case-mismatched state-token
usgate bug drop? Re-runs the affected fetchers (client-side-classified
sources) and compares current vs fixed classification.

Fix under test: (a) lowercase state-token compare, (b) + US-city allowlist
for bare city names ('San Francisco', 'New York', ...).
"""
import re
import sys
from collections import Counter

sys.path.insert(0, "/home/z/repos/job-sourcing-research/ingest")
sys.path.insert(0, "/home/z/repos/job-sourcing-research/scripts")

import role_sweep as rs  # noqa: E402
from jobsearch.rolefamilies import classify_family  # noqa: E402

# ── the fixed classifier (candidate) ────────────────────────────────────
US_STATE_TOKENS = {t.lower() for t in rs._US_STATE_TOKENS}
# top US cities by population + tech hubs + common short forms
US_CITIES = {
    "new york", "new york city", "nyc", "los angeles", "la", "chicago",
    "houston", "phoenix", "philadelphia", "san antonio", "san diego",
    "dallas", "san jose", "austin", "jacksonville", "san francisco",
    "sf", "columbus", "fort worth", "charlotte", "indianapolis",
    "seattle", "denver", "washington dc", "washington", "boston",
    "el paso", "nashville", "detroit", "oklahoma city", "las vegas",
    "portland", "louisville", "memphis", "baltimore", "milwaukee",
    "albuquerque", "tucson", "fresno", "sacramento", "kansas city",
    "mesa", "atlanta", "omaha", "raleigh", "long beach", "colorado",
    "springs", "virginia beach", "miami", "oakland", "minneapolis",
    "tulsa", "bakersfield", "wichita", "arlington", "aurora", "tampa",
    "new orleans", "cleveland", "honolulu", "anaheim", "lexington",
    "orlando", "pittsburgh", "cincinnati", "st louis", "saint louis",
    "st paul", "corpus christi", "salt lake city", "slc", "provo",
    "boise", "santa monica", "mountain view", "palo alto", "san mateo",
    "redwood city", "berkeley", "cupertino", "sunnyvale", "santa clara",
    "san bruno", "burlingame", "menlo park", "newark", "belmont",
    "foster city", "campbell", "milpitas", "cambpell", "remote - us",
    "us remote", "remote us", "america", "usa", "bay area", "sf bay area",
    "silicon valley", "sterling", "herndon", "reston", "vienna",
    "arlington va", "cambridge ma", "somerville ma", "brookline ma",
    "durham nc", "cary nc", "bellevue wa", "kirkland wa", "redmond wa",
    "round rock tx", "plano tx", "frisco tx", "irving tx", "allen tx",
    "framingham ma", "waltham ma", "burlington ma", "needham ma",
    "woburn ma", "billerica ma", "westford ma", "nard ma", "newton ma",
    "shrewsbury ma", "marlborough ma", "hudson ma", "westborough ma",
}
_BIG_TECH_HUBS = {  # multi-word safe forms handled via substring check
    "new york", "san francisco", "salt lake", "kansas city", "st louis",
    "saint louis", "st paul", "washington dc", "bay area", "silicon valley",
}


def classify_loc_fixed(loc: str) -> str:
    l = (loc or "").lower().strip()
    if not l:
        return "ambiguous"
    if any(w in l for w in rs._REMOTE_WORDS):
        return "remote"
    toks = set(re.split(r"[^a-z.]+", l))
    if rs._US_WORDS & toks:
        return "us"
    for t in re.split(r"[^a-z]+", l):
        if t in US_STATE_TOKENS:
            return "us"
    # bare/leading US city names (substring on the full normalized string)
    for city in _BIG_TECH_HUBS:
        if city in l:
            return "us"
    # single-token or comma-separated city words
    for t in toks:
        if t in US_CITIES and len(t) > 2:
            return "us"
    # two-word city sequences ("san francisco" etc.)
    words = re.sub(r"[^a-z ]", " ", l).split()
    for i in range(len(words) - 1):
        if f"{words[i]} {words[i+1]}" in US_CITIES:
            return "us"
    return "non_us"


def main():
    print("sanity: NY/DC/Austin now:",
          classify_loc_fixed("New York, NY"),
          classify_loc_fixed("Washington DC"),
          classify_loc_fixed("Austin"),
          classify_loc_fixed("San Francisco"),
          classify_loc_fixed("London, England, GB"),
          classify_loc_fixed("Toronto"),
          classify_loc_fixed("Berlin, Freiburg, NYC"))
    print("baseline bug check:",
          rs._classify_loc("New York, NY"),
          rs._classify_loc("Austin, TX"))

    sources = [
        ("dice", rs.fetch_dice),
        ("jooble", rs.fetch_jooble),
        ("findwork", rs.fetch_findwork),
        ("talent", rs.fetch_talent),
        ("yc", rs.fetch_yc),
        ("wellfound", rs.fetch_wellfound),
        ("hn", rs.fetch_hn),
    ]
    queries = ["product manager", "senior product manager",
               "technical product manager", "group product manager",
               "director of product", "head of product", "product owner"]
    grand = Counter()
    for name, fn in sources:
        args = [queries] if fn.__code__.co_argcount > 0 else []
        try:
            rows, v = fn(*args)
        except Exception as exc:
            print(f"{name}: fetch failed {exc}")
            continue
        n_pm = 0
        flipped = []
        for r in rows:
            fam, _ = classify_family(r.get("title", ""), query_is_pm=True)
            if fam == "other":
                continue
            n_pm += 1
            old = rs._classify_loc(r.get("loc", ""))
            new = classify_loc_fixed(r.get("loc", ""))
            if old == "non_us" and new in ("us", "remote"):
                flipped.append((r.get("loc", "")[:40], r.get("title", "")[:40]))
            grand[f"{name}:pm"] += 1
            if old == "non_us":
                grand[f"{name}:dropped_old"] += 1
            if new == "non_us":
                grand[f"{name}:dropped_new"] += 1
        print(f"\n{name}: {len(rows)} raw / {n_pm} pm-family, verdict={v}")
        print(f"  usgate drops: OLD {grand[f'{name}:dropped_old']}"
              f" -> FIXED {grand[f'{name}:dropped_new']}"
              f"  (recovered {len(flipped)})")
        for loc, t in flipped[:5]:
            print(f"    recovered: {t!r} @ {loc!r}")

    print("\n=== TOTALS ===")
    old_t = sum(v for k, v in grand.items() if k.endswith(":dropped_old"))
    new_t = sum(v for k, v in grand.items() if k.endswith(":dropped_new"))
    pm_t = sum(v for k, v in grand.items() if k.endswith(":pm"))
    print(f"pm-family rows: {pm_t}; usgate drops OLD {old_t} -> FIXED {new_t}"
          f" (recoverable: {old_t - new_t})")


if __name__ == "__main__":
    main()
