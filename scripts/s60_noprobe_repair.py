#!/usr/bin/env python3
"""s60_noprobe_repair.py — repair the Dec 21-23 no-probe dead-classification
damage (S60's audit finding).

THE DAMAGE CLASS: run_batch's no-probe branch marked ANY claimed row of an
unregistered ATS 'dead' — with attempts+1 and NO probe evidence at all.
The Dec 21-23 drain legs dead-classified:
    personio 2,027 · teamtailor 581 · pinpoint 73 · taleo 83 ·
    recruitee 5 · jazzhr 1 · jobvite 26  (~2,800 rows total)
None of those platforms was in the drain's PROBES registry, so the rows
were flipped purely by the claim loop touching them.

THE REPAIR:
  * dead rows of the NOW-PROBABLE platforms (the s57 contracts, merged
    into the registry this round) → back to PENDING with attempts=0 —
    the next drain leg probes them with real evidence.
  * dead rows of the still-no-contract platforms (taleo, jobvite, sapsf,
    workable-subdomain class) → 'noprobe' — the honest label for
    "no contract exists; no classification allowed" (the RA16 law).

Idempotent: re-running is a no-op once the statuses are repaired.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DB = REPO / "ingest/data/ats_directory.db"

# the platforms the merged registry can NOW genuinely probe (S60 merge)
S57_PLATFORMS = [
    "personio", "teamtailor", "jazzhr", "breezy", "trakstar", "rippling",
    "isolved", "tribepad", "talentadore", "workstream", "mokahr",
    "recruitee", "pinpoint", "ultipro",
]
# no contract anywhere — the honest 'noprobe' class
NO_CONTRACT = ["taleo", "jobvite", "sapsf", "successfactors"]

# the drain damage window (legs #27/#28 on Dec 21 + #29 on Dec 23)
DAMAGE_SINCE = "2026-12-21T00:00:00"


def main() -> int:
    conn = sqlite3.connect(DB)
    try:
        marks57 = ",".join("?" * len(S57_PLATFORMS))
        cur = conn.execute(
            f"UPDATE directory SET status='pending', attempts=0 "
            f"WHERE ats IN ({marks57}) AND status='dead' "
            f"AND last_probed_at >= ?", [*S57_PLATFORMS, DAMAGE_SINCE])
        requeued = cur.rowcount

        marksnc = ",".join("?" * len(NO_CONTRACT))
        cur = conn.execute(
            f"UPDATE directory SET status='noprobe' "
            f"WHERE ats IN ({marksnc}) AND status='dead' "
            f"AND last_probed_at >= ?", [*NO_CONTRACT, DAMAGE_SINCE])
        noprobe = cur.rowcount
        conn.commit()

        st = dict(conn.execute(
            "SELECT status, COUNT(*) FROM directory GROUP BY status").fetchall())
        print(f"[repair] requeued-to-pending: {requeued} "
              f"relabelled-noprobe: {noprobe}")
        print(f"[repair] DB status: {st}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
