#!/usr/bin/env python3
"""s60_seed_wd_hits.py — seed the workday-triple hits from the chain's
wd_hits.jsonl into the directory DB + the workday_verified seed file.

The wd lane (chain-grind's wd_worker phase on the grind branch; the
Netlify wd-eu/wd-ap sites on their own branches) resolves `tenant|wdN|site`
triples that the 429 wall blocks from the sandbox/GHA egress. Each hit is
LIVE-MEASURED evidence (jobs > 0), so a hit lands live; an existing
dead/error/pending row for the same triple is a RESURRECTION.

[§A20.4] the upsert covers the full status set it upgrades (a hit that
matches an existing live row just refreshes count + stamp).

[S61] the wdx lane (the CDX-resolved triples probed org-side by
s61_wdx_probe.py) rides the same seeder — its hits merge in when no
--hits file is passed.

Usage:
  python3 scripts/s60_seed_wd_hits.py [--hits /path/to/wd_hits.jsonl]
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "ingest" / "scripts"))

WD_URL = ("https://raw.githubusercontent.com/strbtwc/jsr-grinder/"
          "grind/wd_hits.jsonl")
SEED = REPO / "ingest/data/ats_seed/s57/workday_verified.json"
# [S61] the wdx lane's hits (the CDX-resolved triples probed org-side)
CDX_HITS = REPO / "ingest/data/ats_seed/cdx_pools/cdx_wd_hits.json"
# [S62] the edge-proxy worker's hits (the 429-walled class resolved through
# the Netlify CDN egress — the highest-yield workday lane)
S62_HITS = REPO / "ingest/data/ats_seed/cdx_pools/s62_wd_hits.json"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hits", default="")
    a = ap.parse_args()

    if a.hits:
        hits = json.loads(Path(a.hits).read_text())
    else:
        hits = []
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(WD_URL), timeout=60) as r:
                hits = json.loads(r.read())
        except Exception as e:                                    # noqa: BLE001
            print(f"[wd-seed] grinder fetch failed: {e}")
        # [S61] the wdx lane rides the same seeder (the same hit shape)
        for hits_file in (CDX_HITS, S62_HITS):
            if hits_file.exists():
                try:
                    extra = json.loads(hits_file.read_text())
                    have = {h.get("triple") for h in hits}
                    merged = [h for h in extra
                              if isinstance(h, dict) and h.get("triple")
                              and h.get("triple") not in have]
                    hits += merged
                    print(f"[wd-seed] {hits_file.name} merged: {len(merged)}")
                except Exception as e:                             # noqa: BLE001
                    print(f"[wd-seed] {hits_file.name} unreadable: {e}")

    if not isinstance(hits, list):
        print("[wd-seed] unreadable hits")
        return 1

    import build_ats_directory as batd                            # noqa: PLC0415
    conn = batd._connect()
    now = batd._now()
    seeded = resurrected = refreshed = 0
    try:
        for h in hits:
            triple, jobs = h.get("triple"), int(h.get("jobs") or 0)
            if not triple or jobs <= 0:
                continue
            row = conn.execute(
                "SELECT status FROM directory WHERE ats='workday' "
                "AND slug=?", (triple,)).fetchone()
            if row is None:
                conn.execute(
                    "INSERT OR IGNORE INTO directory (ats, slug, company, "
                    "job_count, status, last_probed_at) "
                    "VALUES ('workday', ?, ?, ?, 'live', ?)",
                    (triple, triple.split("|")[0], jobs, now))
                seeded += 1
            elif row[0] in ("dead", "error", "pending", "shell"):
                conn.execute(
                    "UPDATE directory SET status='live', job_count=?, "
                    "attempts=0, last_probed_at=? WHERE ats='workday' "
                    "AND slug=?", (jobs, now, triple))
                resurrected += 1
            else:
                conn.execute(
                    "UPDATE directory SET job_count=?, last_probed_at=? "
                    "WHERE ats='workday' AND slug=?", (jobs, now, triple))
                refreshed += 1
        conn.commit()
    finally:
        conn.close()

    # the seed file (the durable evidence record the S58-E form uses)
    try:
        seed = json.loads(SEED.read_text()) if SEED.exists() else {}
        for h in hits:
            triple, jobs = h.get("triple"), int(h.get("jobs") or 0)
            if triple and jobs > 0:
                seed[triple] = {"jobs": jobs,
                                "company": triple.split("|")[0]}
        SEED.write_text(json.dumps(seed, indent=1) + "\n")
    except Exception as e:                                         # noqa: BLE001
        print(f"[wd-seed] seed file update failed: {e}")

    print(f"[wd-seed] hits={len(hits)} seeded={seeded} "
          f"resurrected={resurrected} refreshed={refreshed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
