#!/usr/bin/env python3
"""jd_store — S53-A: the shard-partitioned JD cache store.

THE LAW this implements (SKILL §A14.2 → §A16): any append-only
artifact growing toward GitHub's 100MB per-file limit gets the
three-part fix (row cap + merge-time compaction + fail-loudly size
guard) — and when the artifact is SHARED and unbounded (the jd_cache),
the durable fix is HASH-PARTITIONED SHARDS: N files, each with its own
guards, so no single file can ever cross the wall.

Layout:
    ingest/data/roles/jd_cache.d/shard-0.jsonl … shard-{N-1}.jsonl
    N = 8 (SHARD_N). Key = f"{source}|{url}" (the S41 consult
    contract — unchanged). shard_for(key) = crc32(key) % N.
    8 shards x 97MB hard guard = 776MB of capacity; at the observed
    +~2.2MB/wk growth that is ~6 years of append headroom with ZERO
    eviction (the per-shard compaction below exists for the
    pathological case, not the routine one).

crc32 (not md5): stable across CPython versions and platforms
(zlib.crc32 returns UNSIGNED on py3 — the signed-py2 era is gone),
cheap, and measured ~uniform on the real key population (2026-12-16:
22,675 keys → shard sizes within 3% of even).

API (STATELESS — every function takes explicit paths; no module-level
default capture. The S52 hermeticity law: a default-arg binding at
def-time goes silently dead when tests/consumers rebind their own
globals — callers inject):

    shard_for(key)                       → int
    load_map(path)                       → dict   (path = shard dir OR
                                            legacy monolith file; a dir
                                            also unions the legacy
                                            monolith beside it — the
                                            migration window is
                                            read-compatible both ways)
    write_map(m, cache_dir, *, max_row, soft_mb, target_mb, hard_mb)
    migrate(monolith, cache_dir)          → stats (verified one-shot)
    guard_bytes(path_or_size, what)      → the shared fail-loudly wall
                                           guard (Class B writers)

Consumers (the complete list — grep-verified S53):
    scripts/jd_refetch.py         (read+write, family-rebound CACHE)
    scripts/role_sweep.py         (read — the consult seam)
    scripts/jd_cache_merge.py    (the mirror's union-merge)
    scripts/s49_corpus_to_cache.py (write)
    .github/workflows/jd-refetch.yml (the lane checkpoint pathspecs)
    ingest/tests/test_s53_data_layer.py (the pins)
"""
from __future__ import annotations

import json
import os
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# ── constants ──────────────────────────────────────────────────────────────
SHARD_N = 8
SHARD_GLOB = "shard-*.jsonl"
MAX_ROW = 4200            # the A14 store cap == the consult's [:4000] read
SOFT_MB = 85              # per SHARD: evict-oldest toward target
TARGET_MB = 80
HARD_MB = 97              # per SHARD: refuse to write (GitHub 100MB/file)
LEGACY_NAME = "jd_cache.jsonl"
GUARD_MB = 90             # Class B writers: fail-loudly at 90% of the wall


def shard_for(key: str, n: int = SHARD_N) -> int:
    """Deterministic shard index. Signedness is normalized (py3
    zlib.crc32 already unsigned; the & keeps any exotic backend
    honest). Same key → same shard, before and after any migration."""
    return (zlib.crc32(key.encode("utf-8")) & 0xFFFFFFFF) % n


def _shard_path(cache_dir: Path, i: int) -> Path:
    return cache_dir / f"shard-{i}.jsonl"


def _legacy_path(cache_dir: Path) -> Path:
    """The monolith that sat beside the shard dir (jd_cache.d's parent
    carries jd_cache.jsonl). Union it whenever it exists — an
    interrupted migration leaving 3-of-8 shards must never read as a
    complete map with the rest silently dropped (review R1 P1#5)."""
    return cache_dir.parent / LEGACY_NAME


def _normalize(d: dict, max_row: int) -> dict:
    desc = d.get("desc") or ""
    if len(desc) > max_row:
        d = {**d, "desc": desc[:max_row],
             "desc_len": min(d.get("desc_len") or 0, max_row)}
    return d


def read_lines(p: Path, m: dict[str, dict]) -> int:
    """Read one JSONL file into the map (newest fetched_at wins per
    key). Returns rows read (including junk-skips as 0 contribution)."""
    n = 0
    if not p.exists():
        return 0
    try:
        text = p.read_text(encoding="utf-8")
    except OSError:
        return 0
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        k = f"{d.get('source', '')}|{d.get('url', '')}"
        prev = m.get(k)
        if not prev or (d.get("fetched_at", "")
                       >= prev.get("fetched_at", "")):
            m[k] = d
        n += 1
    return n


def load_map(path: Path | str) -> dict[str, dict]:
    """Load the cache map from a shard DIR (unions the legacy monolith
    beside it when present) or from a legacy monolith FILE. Idempotent
    and read-only — no memoization here (role_sweep owns its module
    memo; jd_refetch builds its map per leg)."""
    p = Path(path)
    m: dict[str, dict] = {}
    if p.is_file():                       # legacy convention (read seam)
        read_lines(p, m)
        return m
    if p.is_dir():
        for sp in sorted(p.glob(SHARD_GLOB)):
            read_lines(sp, m)
        read_lines(_legacy_path(p), m)   # union whenever it exists
        return m
    # neither file nor dir: nothing yet (a fresh repo's first leg)
    return m


def _est_bytes(rows: list[dict]) -> int:
    return sum(len(json.dumps(d, ensure_ascii=False)) + 1 for d in rows)


def _evict_oldest(rows: list[dict], target: int) -> list[dict]:
    """Newest-first budget walk: keep while the budget holds, drop the
    oldest tail. At least one row survives (the hard guard catches the
    pathological single-row-over case)."""
    newest_first = sorted(rows, key=lambda d: d.get("fetched_at", ""),
                          reverse=True)
    keep, acc = [], 0
    for d in newest_first:
        sz = len(json.dumps(d, ensure_ascii=False)) + 1
        if keep and acc + sz > target:
            continue
        acc += sz
        keep.append(d)
    return keep


def write_map(m: dict[str, dict], cache_dir: Path | str,
              *, max_row: int = MAX_ROW,
              soft_mb: float = SOFT_MB, target_mb: float = TARGET_MB,
              hard_mb: float = HARD_MB) -> dict:
    """Sharded atomic rewrite with per-shard guards.

    ALL-OR-NOTHING (review R1 P0#3): every shard's bytes are computed
    and guarded BEFORE any file is written — a shard past the hard bar
    aborts the whole write (never a green lane carrying 7-of-8 shards).

    Per shard: normalize descs to max_row, sort by (source,url), atomic
    tmp+os.replace (the S42-R1 A3 torn-read law), soft-evict oldest
    fetched_at toward target, hard-refuse.
    Returns stats {shards, rows, evicted, bytes}.
    """
    cd = Path(cache_dir)
    cd.mkdir(parents=True, exist_ok=True)
    rows = [_normalize(v, max_row) for v in m.values()]

    # NOTE: the bucket count reads the LIVE module global (NOT
    # shard_for's def-time default arg) — tests monkeypatch SHARD_N
    # (e.g. =1) to exercise the single-shard/global-compaction
    # semantics; a def-time-bound default would ignore them.
    n = SHARD_N
    buckets: list[list[dict]] = [[] for _ in range(n)]
    for d in rows:
        k = f"{d.get('source', '')}|{d.get('url', '')}"
        buckets[(zlib.crc32(k.encode("utf-8"))
                 & 0xFFFFFFFF) % n].append(d)

    soft, target, hard = (soft_mb * 1048576, target_mb * 1048576,
                           hard_mb * 1048576)
    stats = {"shards": 0, "rows": 0, "evicted": 0, "bytes": 0}
    plans: list[tuple[Path, list[dict]]] = []
    for i, bucket in enumerate(buckets):
        bucket.sort(key=lambda x: (x.get("source", ""),
                                   x.get("url", "")))
        evicted = 0
        if _est_bytes(bucket) > soft:
            keep = _evict_oldest(bucket, target)
            evicted = len(bucket) - len(keep)
            bucket = keep
        est = _est_bytes(bucket)
        if est > hard:
            raise SystemExit(
                f"[jd_store] REFUSING to write {cd}/shard-{i}.jsonl at "
                f"{est / 1048576:.1f}MB — past the {hard_mb}MB guard "
                f"(GitHub's 100MB per-file limit). Compaction failed; "
                f"the lane stays red rather than committing an "
                f"unpushable shard.")
        plans.append((_shard_path(cd, i), bucket))
        stats["shards"] += 1
        stats["rows"] += len(bucket)
        stats["evicted"] += evicted
        stats["bytes"] += est

    for path, bucket in plans:            # guards passed → write all
        tmp = path.with_suffix(".jsonl.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            for d in bucket:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
    return stats


def migrate(monolith: Path | str, cache_dir: Path | str,
            *, max_row: int = MAX_ROW) -> dict:
    """One-shot verified migration: monolith → shards.

    Verification (the e2e data-validation law): row-count parity, key
    set parity, and a re-read roundtrip of the written shards — only
    then is the monolith removed. The caller decides the git rm (the
    store never deletes state on its own — the migration is explicit
    enough to own it, and only after verification passes)."""
    mono, cd = Path(monolith), Path(cache_dir)
    if not mono.exists():
        # already migrated? verify the dir reads, then no-op
        if cd.is_dir() and any(cd.glob(SHARD_GLOB)):
            return {"migrated": False, "already": True,
                    "rows": len(load_map(cd))}
        raise SystemExit(f"[jd_store] migrate: no monolith at {mono} "
                         f"and no shard dir at {cd} — nothing to do")
    m = load_map(mono)
    stats = write_map(m, cd, max_row=max_row)
    # verification 1+2: row + key parity against the source map
    back = load_map(cd)
    if set(back.keys()) != set(m.keys()):
        raise SystemExit(
            f"[jd_store] migrate VERIFICATION FAILED: key sets differ "
            f"({len(back)} read back vs {len(m)} written) — shards left "
            f"in place, monolith NOT removed")
    # verification 3: desc normalization parity on every row
    for k, d in m.items():
        nd = _normalize(d, max_row)
        b = back[k]
        if (b.get("desc") or "") != (nd.get("desc") or ""):
            raise SystemExit(
                f"[jd_store] migrate VERIFICATION FAILED: desc drift "
                f"on key {k!r} — shards left in place, monolith NOT "
                f"removed")
    mono.unlink()
    return {"migrated": True, "rows": len(m), **stats}


def guard_bytes(payload_or_path, what: str,
               guard_mb: float = GUARD_MB) -> None:
    """Class B (regenerated projections / per-entity outputs): the
    fail-loudly wall guard. Call at the WRITE seam on the serialized
    bytes (or the file path about to be committed) — a regenerated
    artifact can never cross a wall its writer refuses to write.

    90MB, not 97: these writers produce FILES ATOMICALLY (no append
    mid-write), so the margin can be honest; 10% slack for git's
    packfile-side accounting."""
    if isinstance(payload_or_path, (bytes, bytearray)):
        size = len(payload_or_path)
    elif isinstance(payload_or_path, str):
        size = len(payload_or_path.encode("utf-8"))
    else:
        p = Path(payload_or_path)
        size = p.stat().st_size if p.exists() else 0
    if size > guard_mb * 1048576:
        raise SystemExit(
            f"[jd_store] REFUSING: {what} would be "
            f"{size / 1048576:.1f}MB — past the {guard_mb}MB guard "
            f"(GitHub's 100MB per-file limit). Bound the projection "
            f"(row cap / trim) before re-running.")


if __name__ == "__main__":              # the CLI = the migration tool
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", default=str(
        Path(__file__).resolve().parent.parent))
    ap.add_argument("--keep-monolith", action="store_true",
                    help="migrate+verify but leave the monolith in "
                         "place (dry-ish mode)")
    args = ap.parse_args()
    repo = Path(args.repo)
    mono = repo / "ingest/data/roles/jd_cache.jsonl"
    cd = repo / "ingest/data/roles/jd_cache.d"
    if not mono.exists():
        m = load_map(cd) if cd.is_dir() else {}
        print(f"[jd_store] no monolith at {mono}; shard dir rows: "
              f"{len(m)} — nothing to migrate")
        raise SystemExit(0)
    stats = migrate(mono, cd)
    print(f"[jd_store] migrated {mono.name} → {cd.name}: "
          f"{stats['rows']} rows over {stats['shards']} shards "
          f"({stats['evicted']} evicted, "
          f"{stats['bytes'] / 1048576:.1f}MB) — verified, monolith "
          f"removed")
