#!/usr/bin/env python3
"""s52_compact_jd_cache.py — the one-off jd_cache compaction (S52-A).

The 2026-11-07 lane death: `ingest/data/roles/jd_cache.jsonl` grew
past GitHub's 100MB per-file hard limit (12,000-char descs × 31,001
rows), so every jd-refetch checkpoint push was rejected and the lane
span in a 6-failed-runs/day loop for 5.5 weeks. This script applies
the store-cap law (SKILL §A14) to the CURRENT file:

  1. referenced-filter: keep only rows whose (source,url) key appears
     in ANY current family bundle (roles-{pm,dmm,gen}.json `jobs` —
     the consult's only targets). Measured 2026-12-16: 16,745 of
     31,001 rows referenced — 14,256 orphan rows are postings that
     left every bundle (dead weight; a repost would refetch in 1).
  2. desc truncation to jd_refetch.MAX_FETCH_LEN (4,200 — the
     consult reads [:4000]).
  3. size cap: evict oldest-fetched_at rows until <= --target-mb
     (default 80), refuse > --hard-mb (default 97).

Usage:
  python3 scripts/s52_compact_jd_cache.py --repo /path/to/repo \
      [--target-mb 80] [--dry-run]

--repo points at a checkout (default: this repo). The bundles are
read from {repo}/ingest/data/ui/roles-*.json; the cache is rewritten
atomically (tmp + os.replace, the lanes' doctrine).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jd_refetch import MAX_FETCH_LEN  # noqa: E402


def _load_cache(p: Path) -> list[dict]:
    rows = []
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return rows


def _referenced_keys(repo: Path) -> set[str]:
    ref: set[str] = set()
    for fam in ("pm", "dmm", "gen"):
        p = repo / f"ingest/data/ui/roles-{fam}.json"
        if not p.exists():
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            sys.exit(f"FAIL: unreadable bundle {p}: {e}")
        for r in (d.get("jobs") or []):
            ref.add(f"{r.get('source', '')}|{r.get('url', '')}")
    return ref


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(
        Path(__file__).resolve().parent.parent))
    ap.add_argument("--target-mb", type=int, default=80)
    ap.add_argument("--hard-mb", type=int, default=97)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    repo = Path(args.repo).resolve()
    cache = repo / "ingest/data/roles/jd_cache.jsonl"
    if not cache.exists():
        sys.exit(f"FAIL: no cache at {cache}")

    rows = _load_cache(cache)
    ref = _referenced_keys(repo)
    kept = [r for r in rows
            if f"{r.get('source', '')}|{r.get('url', '')}" in ref]
    print(f"[s52-compact] rows {len(rows)} -> referenced "
          f"{len(kept)} (dropped {len(rows) - len(kept)} orphans; "
          f"bundle keys {len(ref)})")

    def _norm(d: dict) -> dict:
        desc = d.get("desc") or ""
        if len(desc) > MAX_FETCH_LEN:
            return {**d, "desc": desc[:MAX_FETCH_LEN],
                    "desc_len": min(d.get("desc_len") or 0,
                                    MAX_FETCH_LEN)}
        return d

    kept = [_norm(r) for r in kept]
    est = sum(len(json.dumps(d, ensure_ascii=False)) + 1 for d in kept)
    target = args.target_mb * 1048576
    if est > target:
        kept.sort(key=lambda d: d.get("fetched_at", ""))
        acc, out = 0, []
        for d in kept:
            sz = len(json.dumps(d, ensure_ascii=False)) + 1
            if acc + sz > target:
                continue
            acc += sz
            out.append(d)
        kept, est = out, acc
    if est > args.hard_mb * 1048576:
        sys.exit(f"FAIL: even compacted the estimate is "
                 f"{est / 1048576:.1f}MB > {args.hard_mb}MB — refusing")
    kept.sort(key=lambda x: (x.get("source", ""), x.get("url", "")))
    print(f"[s52-compact] final: {len(kept)} rows, "
          f"{est / 1048576:.1f}MB (was "
          f"{cache.stat().st_size / 1048576:.1f}MB)")
    if args.dry_run:
        print("[s52-compact] dry-run — not writing")
        return 0
    tmp = cache.with_suffix(".jsonl.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        for d in kept:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    os.replace(tmp, cache)
    print(f"[s52-compact] wrote {cache}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
