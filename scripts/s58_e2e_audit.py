#!/usr/bin/env python3
"""s58_e2e_audit.py — validate the directory end-to-end against reality.

THE QUESTION: the directory says a board is live with N jobs. Is that TRUE
today? The drain re-probes on cadence (live boards refresh at 30 days, dead
at 95), so a row's verdict is always a bit stale. This instrument measures
the actual drift: re-probe a random sample of live rows with the SAME
production probe contracts the drain uses and compare.

    drift = rows whose fresh status differs from the stored status
    count_drift = |fresh_count - stored_count| (the floor-vs-estimate class:
                  several probes return a CAP-BOUNDED estimate, so a big
                  positive delta is expected and fine — a negative delta
                  means the stored count is inflated)

Usage:
  python3 scripts/s58_e2e_audit.py [--n 40] [--ats bamboohr,paylocity]
"""
from __future__ import annotations

import argparse
import random
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "ingest" / "scripts"))
DB = REPO / "ingest" / "data" / "ats_directory.db"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--ats", default="")
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()

    import build_ats_directory as batd                # noqa: PLC0415
    conn = sqlite3.connect(DB)
    where = "WHERE status='live' AND ats IN (%s)" % ",".join(
        "?" * len(a.ats.split(","))) if a.ats else "WHERE status='live'"
    params = tuple(a.ats.split(",")) if a.ats else ()
    rows = conn.execute(
        f"SELECT ats, slug, job_count FROM directory {where}", params
    ).fetchall()
    conn.close()
    if not rows:
        print("[audit] no live rows")
        return 0
    rnd = random.Random(a.seed)
    sample = rnd.sample(rows, min(a.n, len(rows)))
    print(f"[audit] sampling {len(sample)} of {len(rows)} live rows "
          f"({dict(Counter(r[0] for r in sample))})")

    verdicts: Counter = Counter()
    per_ats = defaultdict(Counter)
    deltas: list[int] = []
    examples = []
    for ats, slug, jobs in sample:
        fn = batd.PROBES.get(ats)
        if not fn:
            verdicts["noprobe"] += 1
            per_ats[ats]["noprobe"] += 1
            continue
        try:
            st, n, _co = fn(slug)
        except Exception as e:                          # noqa: BLE001
            st, n = f"exc:{type(e).__name__}", 0
        verdicts[st] += 1
        per_ats[ats][st] += 1
        if st == "live":
            deltas.append(int(n or 0) - int(jobs or 0))
        elif st in ("dead", "shell"):
            if len(examples) < 8:
                examples.append((ats, slug, jobs, st, n))

    print(f"[audit] verdicts: {dict(verdicts)}")
    for ats, c in sorted(per_ats.items()):
        print(f"         {ats:<18} {dict(c)}")
    if deltas:
        pos = sum(1 for d in deltas if d > 0)
        neg = [d for d in deltas if d < 0]
        print(f"[audit] count deltas over {len(deltas)} re-probed live rows: "
              f"mean={sum(deltas)/len(deltas):.0f} "
              f"positive(floor-vs-estimate)={pos} negative(stored-inflated)="
              f"{len(neg)}")
        if neg:
            print(f"         worst negative deltas: {sorted(neg)[:5]}")
    if examples:
        print(f"[audit] drift examples (stored live, fresh not-live):")
        for e in examples:
            print(f"         {e[0]:<16} {e[1][:34]:<34} jobs={e[2]} → {e[3]}"
                  f" (fresh count {e[4]})")
    bad = verdicts.get("dead", 0) + verdicts.get("shell", 0)
    print(f"[audit] DRIFT: {bad}/{len(sample)} live rows no longer live "
          f"({bad/max(len(sample),1):.1%}) — the drain's 30-day refresh "
          f"window is the expected repair path")
    return 0


if __name__ == "__main__":
    sys.exit(main())
