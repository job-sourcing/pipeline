#!/usr/bin/env python3
"""S55-A — the source-health live probe (one per degraded sweep source).

Probes each source class exactly the way the production fetcher does
(import from role_sweep where possible), from THIS sandbox egress,
and records the verdict + row counts. Output: a JSON table on stdout
plus a row-count matrix. This is the AUDIT instrument for
AUDIT-S55.md §source-health.

Usage:
  python3 scripts/s55_source_health.py [source ...]
"""
from __future__ import annotations

import sys
import traceback

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "ingest"))

import role_sweep as rs  # noqa: E402

PROBES = [
    # (name, fn, args, n_rows_expected_sample)
    ("careerjet", rs.fetch_careerjet, [["product manager"], None]),
    ("jooble", rs.fetch_jooble, [["product manager"], None, False]),
    ("adzuna", rs.fetch_adzuna, [["product manager"], None, None, None, None]),
    ("dice", rs.fetch_dice, [["product manager"]]),
    ("findwork", rs.fetch_findwork, [["product manager"], False]),
    ("muse", rs.fetch_muse, ["pm"]),
    ("usajobs", rs.fetch_usajobs, [["product manager"]]),
    ("builtin", rs.fetch_builtin, [["product manager"]]),
    ("himalayas", rs.fetch_himalayas, ["pm"]),
    ("talent", rs.fetch_talent, ["pm"]),
    ("wwr_rss", rs.fetch_wwr, ["pm"]),
    ("free_trio", rs.fetch_free_trio, []),
    ("yc", rs.fetch_yc, ["pm"]),
    ("wellfound", rs.fetch_wellfound, []),
    ("hn", rs.fetch_hn, ["pm"]),
]


def main() -> None:
    only = set(sys.argv[1:])
    for name, fn, args in PROBES:
        if only and name not in only:
            continue
        print(f"== {name} ", end="", flush=True)
        try:
            rows, verdict = fn(*args)
            print(f"rows={len(rows)} verdict={verdict}")
            if rows:
                r = rows[0]
                print(f"   sample: {r.get('title','')[:44]!r} @ "
                      f"{r.get('company','')[:28]!r} src={r.get('source')}")
        except Exception as exc:
            print(f"crash:{type(exc).__name__}: {exc}")
            traceback.print_exc()


if __name__ == "__main__":
    main()
