#!/usr/bin/env python3
"""s60_seed_pools.py — seed the landed CC-pool slugs as pending rows
(RA16-compliant: probe-supported ATS only).

THE LANE: the slug-harvest cron lands one older CC collection's pool every
2h into ingest/data/ats_seed/cc_pools/ (each a {ats: [slugs]} JSON). This
seeder walks every landed pool, drops the slugs already present, and seeds
the missing ones as PENDING — the drain's own probes then classify them
with the merged 22-platform registry (the S60 merge).

RA16 SKIPS (no contract = no seed — the S56-D mass-kill law):
  * workable      — the feed-census class (the XML census owns that
                    platform; a row probe does not exist)
  * taleo/jobvite/sapsf/successfactors — no probe contract anywhere
  * workday       — the pools carry BARE tenants (probe_workday needs the
                    triple tenant|wdN|site)
  * workday_pair  — the pair form; the wd chain (wd_worker) owns the
                    pair→triple resolution lane, not the row prober
"""
from __future__ import annotations

import glob
import json
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DB = REPO / "ingest/data/ats_directory.db"
POOLS = REPO / "ingest/data/ats_seed/cc_pools"

SKIP_ATS = {"workable", "taleo", "jobvite", "sapsf", "successfactors",
            "workday", "workday_pair"}
# [S61] 'workday' stays skipped: the drain's CXS probes 429-stall from the
# shared GHA egress (the wd lane's whole reason for existing) — CDX-resolved
# triples (the site in the archived /wday/cxs/ path) go to the grinder's
# wd lane instead (cdx-harvest feeds its wd_triples.txt), where the slow
# resolver's 429 reality is already the design constraint. The shape filter
# below stays as the RA16 guard for any future workday seeding.


def main() -> int:
    sys.path.insert(0, str(REPO / "ingest" / "scripts"))
    import build_ats_directory as batd                     # noqa: PLC0415
    probeable = set(batd.PROBES) - SKIP_ATS

    union: dict[str, set[str]] = {}
    files = sorted(glob.glob(str(POOLS / "seek_*.json")))
    # [S61] the Wayback CDX pools ride the same seeder (the archive-union
    # front; the same {ats: [slugs]} shape) — [S65 FIX] the CDX lane writes
    # to ats_seed/cdx_pools/ (NOT cc_pools/), so glob that dir too or 37k
    # landed slugs silently never seed (the 10-day gap this closed)
    files += sorted(glob.glob(str(POOLS / "cdx_*.json")))
    files += sorted(glob.glob(
        str(REPO / "ingest/data/ats_seed/cdx_pools/cdx_*.json")))
    for p in files:
        for ats, slugs in json.load(open(p)).items():
            if not isinstance(slugs, (list, set)):
                continue          # cdx_state.json's cursor/updated fields
            union.setdefault(ats, set()).update(slugs)
    # the workday SHAPE rule (RA16): only a resolved triple
    # (tenant|wdN|site) may seed — the CDX lane emits exactly that shape;
    # a bare tenant/pair from any other pool can never seed here
    if "workday" in union:
        union["workday"] = {s for s in union["workday"] if s.count("|") == 2}
        if not union["workday"]:
            del union["workday"]

    conn = sqlite3.connect(DB)
    try:
        seeded = 0
        for ats in sorted(union):
            slugs = union[ats]
            if ats in SKIP_ATS or ats not in probeable:
                print(f"[seed] skip {ats:<14} {len(slugs):>6} slugs "
                      f"{'(no contract)' if ats not in SKIP_ATS else '(lane-owned)'}")
                continue
            have = {r[0] for r in conn.execute(
                "SELECT slug FROM directory WHERE ats=?", (ats,)).fetchall()}
            fresh = [(ats, s) for s in slugs if s and s not in have]
            if fresh:
                conn.executemany(
                    "INSERT OR IGNORE INTO directory (ats, slug) "
                    "VALUES (?, ?)", fresh)
                conn.commit()
            seeded += len(fresh)
            print(f"[seed] {ats:<14} pool={len(slugs):>6} "
                  f"fresh={len(fresh):>6} already={len(have):>6}")
        st = dict(conn.execute(
            "SELECT status, COUNT(*) FROM directory GROUP BY status").fetchall())
        print(f"[seed] seeded {seeded} pending rows; DB: {st}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
