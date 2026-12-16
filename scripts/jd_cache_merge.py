#!/usr/bin/env python3
"""jd_cache_merge — S53-A: the mirror's shard-aware JD-cache union-merge.

Replaces the S41-R1 F6 inline PYJD heredoc in build_public_mirror.sh
(the heredoc was monolith-only: after the shard migration its trigger
`[ -e jd_cache.jsonl ]` goes false on the org side and the merge
silently never runs again — review R1 P0#1, the S35-class recurrence).

Semantics (unchanged in spirit, shard-native now): the cache is written
on BOTH sides (the GHA jd-refetch lane on the org AND local legs /
spikes on the archive) — a gated or naive copy loses one side's appends
every cycle. UNCONDITIONAL union-merge by (source,url) key, newest
fetched_at wins, written as SHARDS archive-side (normalized to the
4,200 store cap; per-shard guards via jd_store.write_map). Must run
BEFORE the forward rsync so the rsync carries the merged superset.

Reads (union everything that exists on either side):
  org:     {dest}/ingest/data/roles/jd_cache.d/shard-*.jsonl
           {dest}/ingest/data/roles/jd_cache.jsonl        (legacy)
  archive: {src}/ingest/data/roles/jd_cache.d/shard-*.jsonl
           {src}/ingest/data/roles/jd_cache.jsonl          (legacy)

Writes archive-side shards ONLY (never the legacy monolith — the
migration is one-way). The stale legacy monolith (org- or archive-side)
is LEFT IN PLACE for the forward rsync/tripwire to handle as a single
deletion — the merge never deletes state on its own.

Usage (from build_public_mirror.sh):
  python3 scripts/jd_cache_merge.py \
      --dest "$DEST" --src "$SRC" [--commit-dirs]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import jd_store


def _side(base: Path) -> dict[str, dict]:
    """Load one side's cache: shards ∪ legacy monolith."""
    roles = base / "ingest/data/roles"
    m: dict[str, dict] = {}
    shard_dir = roles / "jd_cache.d"
    if shard_dir.is_dir():
        for sp in sorted(shard_dir.glob(jd_store.SHARD_GLOB)):
            jd_store.read_lines(sp, m)
    jd_store.read_lines(roles / jd_store.LEGACY_NAME, m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dest", required=True,
                    help="the ORG runtime clone (the mirror DEST)")
    ap.add_argument("--src", required=True,
                    help="the ARCHIVE clone (the mirror SRC)")
    args = ap.parse_args()
    dest, src = Path(args.dest), Path(args.src)

    org_m = _side(dest)
    arch_m = _side(src)
    merged = dict(org_m)
    added = 0
    for k, d in arch_m.items():
        prev = merged.get(k)
        if not prev or (d.get("fetched_at", "")
                        >= prev.get("fetched_at", "")):
            merged[k] = d
            added += 1
    stats = jd_store.write_map(merged, src / "ingest/data/roles/jd_cache.d")
    print(f"[jd-cache-sync] union-merge: org={len(org_m)} "
          f"archive={len(arch_m)} → merged={len(merged)} shards "
          f"(archive-side contributions kept: {added}; rows "
          f"{stats['rows']}, evicted {stats['evicted']}, "
          f"{stats['bytes'] / 1048576:.1f}MB) — written as shards")
    # the audit trail for the e2e pin: the merge line must print on
    # every round (a silent no-op is the R1 P0#1 failure signature)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
