#!/usr/bin/env python3
"""measure_smb_rates.py — S48-B the offline smb_signal measurement.

Re-runnable, no network: classifies the CURRENT gen + dmm UI bundles'
rows through the emit-side classifier (role_sweep._smb_classify — the
SAME function the sweep runs, not a reimplementation) and prints the
per-class histogram that lands in the README's measured-rates table
(the numbers move as the bundles rotate; the ratios are the finding).

Usage:
  python3 audit/s48/census/measure_smb_rates.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "ingest"))

import role_sweep as rs                      # noqa: E402

BUNDLES = ("roles-gen.json", "roles-dmm.json")


def main() -> int:
    if not rs._smb_load_lookup():
        print("no lookup sets — run build_smb_lookup_sets.py first")
        return 1
    for name in BUNDLES:
        d = json.load(open(REPO / "ingest/data/ui" / name))
        hist = Counter(rs._smb_classify(r) for r in d.get("jobs", []))
        n = sum(hist.values())
        print(f"\n{name}: {n:,} rows (snapshotDate {d.get('snapshotDate')})")
        for cls, c in sorted(hist.items(), key=lambda kv: -kv[1]):
            print(f"  {cls:<15} {c:>7,}  ({c / max(n, 1):6.2%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
