#!/usr/bin/env python3
"""s61_wdx_probe.py — probe the CDX-resolved workday triples (the wdx lane).

THE FRONT: s61_cdx_harvest.py recovers RESOLVED triples
(`tenant|wdN|site` — the site in the archived /wday/cxs/ path) from the
Wayback index, so the slow site-resolver is bypassed entirely: the only
work left is the CXS probe itself.

THE REALITY: Workday's CXS endpoint 429-walls a single IP within tens of
probes (the DB shows it: workday 4,905 error rows). So this is a BUDGETED
lane, not a batch job: a polite probe every few seconds with backoff, a
checkpoint every 30s, and the self-retrigger (cdx-harvest) brings the next
run. Errors never dead-flip — a 429 is a live board behind a wall.

State:   ingest/data/ats_seed/cdx_pools/cdx_wdx_state.json
Hits:    ingest/data/ats_seed/cdx_pools/cdx_wd_hits.json  (the
         wd_hits.jsonl shape — s60_seed_wd_hits.py seeds it unchanged)
Usage:
  python3 scripts/s61_wdx_probe.py [--budget 300] [--sleep 2]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "ingest" / "scripts"))
POOLS = REPO / "ingest/data/ats_seed/cdx_pools"
TRIPLES = POOLS / "cdx_wd_triples.txt"
HITS = POOLS / "cdx_wd_hits.json"
STATE = POOLS / "cdx_wdx_state.json"


def _read_state() -> dict:
    try:
        return json.loads(STATE.read_text() or "{}")
    except Exception:                                            # noqa: BLE001
        return {}


def _write_json(path: Path, data) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int,
                    default=int(os.environ.get("WDX_BUDGET", 300)))
    ap.add_argument("--sleep", type=float, default=2.0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if not TRIPLES.exists():
        print("[wdx] no triples file yet — the CDX lane has not landed any")
        return 0
    triples = [t.strip() for t in TRIPLES.read_text().splitlines()
               if t.strip() and t.count("|") == 2]
    hits: dict[str, int] = {}
    if HITS.exists():
        try:
            for h in json.loads(HITS.read_text()):
                if h.get("triple"):
                    hits[h["triple"]] = int(h.get("jobs") or 0)
        except ValueError:
            pass
    state = _read_state()
    cursor = int(state.get("cursor", 0))
    live_total = int(state.get("live", 0))
    probes_total = int(state.get("probes", 0))
    err_total = int(state.get("errors", 0))

    if cursor >= len(triples):
        print(f"[wdx] queue exhausted (cursor {cursor} / {len(triples)})")
        return 0

    import build_ats_directory as batd                            # noqa: PLC0415
    t0 = time.time()
    last_ckpt = time.time()
    probes = live = errs = 0
    print(f"[wdx] queue={len(triples)} cursor={cursor} "
          f"budget={a.budget}s sleep={a.sleep}s", flush=True)
    for i in range(cursor, len(triples)):
        if time.time() - t0 > a.budget:
            break
        triple = triples[i]
        try:
            status, jobs, _co = batd.probe_workday(triple)
        except Exception:                                        # noqa: BLE001
            status, jobs = "error", 0
        probes += 1
        if status == "live" and jobs > 0:
            hits[triple] = jobs
            live += 1
        elif status == "error":
            errs += 1
        cursor = i + 1
        if time.time() - last_ckpt > 30:
            if not a.dry_run:
                _write_json(HITS, [{"triple": t, "jobs": n}
                                   for t, n in sorted(hits.items())])
                _write_json(STATE, {"cursor": cursor, "probes": probes_total + probes,
                                    "live": live_total + live,
                                    "errors": err_total + errs,
                                    "updated": time.strftime(
                                        "%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
            print(f"[wdx] ckpt cursor={cursor} probes={probes} live={live} "
                  f"errors={errs}", flush=True)
            last_ckpt = time.time()
        # politeness: the CXS wall is the constraint, not the budget
        time.sleep(a.sleep + (2 if status == "error" else 0))

    if not a.dry_run:
        _write_json(HITS, [{"triple": t, "jobs": n}
                           for t, n in sorted(hits.items())])
        _write_json(STATE, {"cursor": cursor, "probes": probes_total + probes,
                            "live": live_total + live, "errors": err_total + errs,
                            "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                     time.gmtime())})
    print(f"[wdx] done cursor={cursor}/{len(triples)} probes={probes} "
          f"live={live} errors={errs} hits_total={len(hits)} "
          f"{time.time()-t0:.0f}s")
    if os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a") as f:
            f.write(f"WDX_LIVE={live_total + live}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
