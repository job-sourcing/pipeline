#!/usr/bin/env python3
"""s66_wikidata_expansion2.py — enumerate a Wikidata COMPANY CLASS (paged
SELECT, the S65 pattern that clears qlever's 30s-per-60s budget — COUNT
aggregates do NOT) into wikidata_raw2.json. Resume from cache.

Usage: python3 scripts/s66_wikidata_expansion2.py <QID> [tag]
"""
from __future__ import annotations
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "ingest/data/tech_directory"
OUT = DATA / "wikidata_raw2.json"
PAGE = 2500

PREFIXES = """PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""


def sparql(q: str) -> dict:
    url = ("https://qlever.dev/api/wikidata?format=json&query="
           + urllib.parse.quote(q))
    req = urllib.request.Request(
        url, headers={"Accept": "application/json",
                     "User-Agent": "jsr-s66/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def main() -> int:
    qid = sys.argv[1]
    tag = sys.argv[2] if len(sys.argv) > 2 else qid
    rows: list = []
    if OUT.exists():
        try:
            allrows = json.loads(OUT.read_text())
            rows = [r for r in allrows if r.get("cls") == tag]
            done_tags = {r.get("cls") for r in allrows}
            print(f"[wiki2] resuming {tag}: {len(rows)} cached rows")
        except Exception:                                    # noqa: BLE001
            allrows, rows, done_tags = [], [], set()
    else:
        allrows, done_tags = [], set()
    offset = (len(rows) // PAGE) * PAGE if rows else 0
    if tag in done_tags and len(rows) % PAGE != 0:
        print(f"[wiki2] {tag} already complete ({len(rows)} rows)")
        return 0
    while True:
        q = (PREFIXES +
             "SELECT DISTINCT ?item ?itemLabel ?emp ?site WHERE { "
             f"?item wdt:P31/wdt:P279* wd:{qid} . "
             "OPTIONAL { ?item wdt:P1128 ?emp } . "
             "OPTIONAL { ?item wdt:P856 ?site } . "
             "?item rdfs:label ?itemLabel . FILTER(LANG(?itemLabel)='en') "
             f"}} ORDER BY ?item OFFSET {offset} LIMIT {PAGE}")
        try:
            d = sparql(q)
        except urllib.error.HTTPError as e:
            d = None
            for att in range(12):                     # patient Retry-After loop
                ra = e.headers.get("Retry-After") if e.headers else None
                wait = int(ra) + 10 if ra and ra.isdigit() else 65 * (att + 1)
                print(f"[wiki2] offset {offset}: {e.code} — waiting {wait}s "
                      f"(attempt {att})", flush=True)
                time.sleep(wait)
                try:
                    d = sparql(q)
                    break
                except urllib.error.HTTPError as e2:
                    e = e2
                    continue
                except Exception:                             # noqa: BLE001
                    break
            if d is None:
                print(f"[wiki2] offset {offset} failed permanently")
                break
        except Exception as e:                                 # noqa: BLE001
            print(f"[wiki2] offset {offset}: {str(e)[:70]} — retrying")
            time.sleep(35)
            try:
                d = sparql(q)
            except Exception:                                 # noqa: BLE001
                print(f"[wiki2] offset {offset} failed permanently")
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
                "cls": tag,
            })
        print(f"[wiki2] {tag} offset={offset} got={len(page)} "
              f"total={len(rows)}", flush=True)
        # checkpoint (GIT IS DISK)
        keep = [r for r in allrows if r.get("cls") != tag]
        OUT.write_text(json.dumps(keep + rows, indent=0, ensure_ascii=False))
        if len(page) < PAGE:
            break
        offset += PAGE
        time.sleep(31)          # the 30s-per-60s query budget
    print(f"[wiki2] {tag} saved {len(rows)} rows -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
