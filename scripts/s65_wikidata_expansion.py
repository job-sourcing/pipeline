#!/usr/bin/env python3
"""s65_wikidata_expansion.py — the tier-6 Wikidata wide-net (the SPARQL
enumeration the A28.5 saturation law prescribes: the English list sources
are exhausted; the yield lives in the structured-data enumeration).

Source: qlever.dev's full-Wikidata SPARQL endpoint (query.wikidata.org
403s the sandbox + 500s through the edge proxy; qlever is the reachable
replica). Class: software company Q1058914 (+subclasses) = ~10.8k
entities. Rate budget: 30s query-time per 60s window → page slowly.

Output: ingest/data/tech_directory/wikidata_raw.json (the raw page merge)
+ prints the dedupe stats vs the 66.6k set. The tier-6 merge itself is
a follow-up step (name-normalized dedupe + tier-6 append).
"""
from __future__ import annotations
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "ingest/data/tech_directory"
OUT = DATA / "wikidata_raw.json"
PREFIXES = ("PREFIX wdt: <http://www.wikidata.org/prop/direct/>\n"
            "PREFIX wd: <http://www.wikidata.org/entity/>\n"
            "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n")
PAGE = 2500
UA = {"User-Agent": "jobsearch-research/1.0",
      "Accept": "application/sparql-results+json"}


def sparql(q: str, tries: int = 4):
    url = ("https://qlever.dev/api/wikidata?format=json&query="
           + urllib.parse.quote(q))
    req = urllib.request.Request(url, headers=UA)
    for t in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read()
            if e.code == 429 or b"budget" in body:
                print(f"  [429] budget-locked, waiting 31s (try {t+1})")
                time.sleep(31)
                continue
            print("  HTTP", e.code, body[:150])
            time.sleep(3)
        except Exception as e:                                # noqa: BLE001
            print("  ", type(e).__name__, str(e)[:80])
            time.sleep(5)
    return None


def normalize(name: str) -> str:
    s = name.lower()
    s = re.sub(r"\b(inc|llc|ltd|limited|corp|corporation|co|company|"
               "plc|ag|sa|nv|bv|gmbh|holdings?|group|technologies|"
               "technology|labs|systems|software|solutions)\b", " ", s)
    s = re.sub(r"[^a-z0-9]+", "", s)
    return s


def main() -> int:
    rows: list[dict] = []
    if OUT.exists():                 # resume: keep already-fetched rows
        try:
            rows = json.loads(OUT.read_text())
            print(f"[wiki] resuming with {len(rows)} cached rows")
        except Exception:                                # noqa: BLE001
            rows = []
    offset = (len(rows) // PAGE) * PAGE if rows else 0
    while True:
        q = (PREFIXES +
             "SELECT DISTINCT ?item ?itemLabel ?emp ?site WHERE { "
             "?item wdt:P31/wdt:P279* wd:Q1058914 . "
             "OPTIONAL { ?item wdt:P1128 ?emp } . "
             "OPTIONAL { ?item wdt:P856 ?site } . "
             "?item rdfs:label ?itemLabel . FILTER(LANG(?itemLabel)='en') "
             f"}} ORDER BY ?item OFFSET {offset} LIMIT {PAGE}")
        d = sparql(q)
        if not d:
            print(f"[wiki] page at offset {offset} failed permanently")
            break
        page = d["results"]["bindings"]
        if not page:
            break
        for b in page:
            rows.append({
                "qid": b["item"]["value"].split("/")[-1],
                "name": b.get("itemLabel", {}).get("value", ""),
                "emp": b.get("emp", {}).get("value", ""),
                "site": b.get("site", {}).get("value", ""),
            })
        print(f"[wiki] page offset={offset} got={len(page)} total={len(rows)}")
        if len(page) < PAGE:
            break
        offset += PAGE
        time.sleep(31)          # the 30s-per-60s query budget
        # checkpoint as we go (GIT IS DISK)
        OUT.write_text(json.dumps(rows, indent=0, ensure_ascii=False))
    OUT.write_text(json.dumps(rows, indent=0, ensure_ascii=False))
    print(f"[wiki] saved {len(rows)} rows -> {OUT}")

    # dedupe vs the existing companies.json + the big name set
    comps = json.load(open(DATA / "companies.json"))
    have = {normalize(x["name"]) for x in comps["companies"]}
    fresh = [r for r in rows if r["name"] and normalize(r["name"]) not in have]
    print(f"[wiki] dedupe: {len(rows)} raw / {len(fresh)} not-in-directory "
          f"(of which with-website: {sum(1 for r in fresh if r['site'])})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
