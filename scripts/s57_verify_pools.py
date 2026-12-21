#!/usr/bin/env python3
"""s57_verify_pools.py — verify discovered slug pools with the PRODUCTION
probe contracts (imported from build_ats_directory) — contract parity by
construction: whatever the drain will do to a row, this instrument does
first, so a seed row's status/count is the drain's own verdict.

Usage:
  python3 scripts/s57_verify_pools.py --ats icims --pools /tmp/s57/seek/UNION.json \
      --out /tmp/s57/verify/icims.json [--limit N] [--workers 12]
"""
from __future__ import annotations
import argparse, json, os, sys, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

REPO = "/home/z/work/jsr"
sys.path.insert(0, f"{REPO}/ingest/scripts")
sys.path.insert(0, f"{REPO}/ingest")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ats", required=True)
    ap.add_argument("--pools", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()

    import build_ats_directory as B          # noqa: PLC0415
    fn = B.PROBES.get(a.ats)
    if not fn:
        print(f"no production probe for {a.ats!r}; "
              f"have: {sorted(B.PROBES)}", flush=True)
        return 2

    pools = json.load(open(a.pools))
    slugs = list(pools.get(a.ats) or [])
    if a.limit:
        slugs = slugs[:a.limit]
    print(f"{a.ats}: probing {len(slugs)} slugs with {fn.__name__}",
          flush=True)

    live: dict[str, dict] = {}
    stats: Counter = Counter()
    errors: list[str] = []
    t0 = time.time()
    lock_out = Counter()

    def one(s: str):
        try:
            return s, fn(s)
        except Exception as e:                      # noqa: BLE001
            return s, ("error", 0, f"{type(e).__name__}")

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for slug, (st, n, co) in ex.map(one, slugs):
            stats[st] += 1
            if st == "live":
                live[slug] = {"jobs": n, "company": co}
            elif st == "error" and len(errors) < 10:
                errors.append(f"{slug}:{co}")
    print(f"{a.ats}: {len(slugs)} → {dict(stats)} "
          f"({len(live)} live) in {time.time()-t0:.0f}s", flush=True)
    if errors:
        print(f"  sample errors: {errors[:6]}", flush=True)
    if a.out:
        os.makedirs(os.path.dirname(a.out), exist_ok=True)
        json.dump(live, open(a.out, "w"))
        print(f"wrote {len(live)} live → {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
