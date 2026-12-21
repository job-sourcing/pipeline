#!/usr/bin/env python3
"""s57_export_seeds.py — turn the verified pools into the seed files
`seed_s57()` reads, plus the pending pool for probe-bearing platforms.

Inputs (discovery artifacts):
  /tmp/s57/seek/UNION.json        {ats: [slug, …]}      the CC union
  /tmp/s57/verify/{ats}.json      {slug: {jobs, company}} verified live
  /tmp/s57/verify/{ats}_status.json  {slug: "dead"|"error"|"shell"} (optional)

Outputs → ingest/data/ats_seed/s57/:
  {ats}_verified.json   live rows  (seed live + counted + stamped)
  pending_cc.json       unverified slugs of probe-bearing platforms (the
                        drain classifies them on cadence — the RA16 law)
  shells.json           probe-answered SHELL tenants (seeded pending)
"""
from __future__ import annotations
import json, os, sys
from collections import defaultdict

REPO = "/home/z/work/jsr"
sys.path.insert(0, f"{REPO}/ingest/scripts")
sys.path.insert(0, f"{REPO}/ingest")

SEEK = "/tmp/s57/seek/UNION.json"
VER = "/tmp/s57/verify"
OUT = f"{REPO}/ingest/data/ats_seed/s57"


def main() -> int:
    import build_ats_directory as B              # noqa: PLC0415
    os.makedirs(OUT, exist_ok=True)
    pools = json.load(open(SEEK)) if os.path.exists(SEEK) else {}
    verified: dict[str, dict] = {}
    pending: dict[str, list] = defaultdict(list)
    shells: dict[str, list] = defaultdict(list)
    dropped = []
    # the SHAPE rule (the RA16 law's subtler form): a probe existing is
    # not enough — the pool must be probe-SHAPED. workday's probe takes a
    # 'tenant|instance|site' triple while the CC pool is BARE tenants:
    # seeding those dead-classifies live boards (the pair form
    # tenant|wdN resolves the instance at harvest time — see
    # s57_workday_resolve.py — but not the site, so the pool stays out
    # until a triple-shaped pass exists).
    UNSHAPED = {"workday"}
    for ats, slugs in sorted(pools.items()):
        if ats not in B.PROBES:
            dropped.append(ats)          # the RA16 law
            continue
        if ats in UNSHAPED:
            print(f"{ats}: probe exists but the pool shape does not match "
                  f"(bare tenants vs the triple probe) — held out")
            continue
        # merge BOTH verification passes: {ats}.json (the 4-collection
        # calibration pass) and full_{ats}.json (the full-union pass) —
        # a slug verified live in either is live (idempotent: the union
        # of the dicts, later values win on count)
        v = {}
        for name in (f"{ats}.json", f"full_{ats}.json"):
            vpath = os.path.join(VER, name)
            if os.path.exists(vpath):
                try:
                    v.update(json.load(open(vpath)) or {})
                except (OSError, json.JSONDecodeError):
                    pass
        if v:
            verified[ats] = v
        left = [s for s in slugs if s not in v]
        if left:
            pending[ats] = sorted(left)
    # shells are recorded by the verifier when it distinguishes them
    spath = os.path.join(VER, "shells.json")
    if os.path.exists(spath):
        for ats, slugs in json.load(open(spath)).items():
            if ats in B.PROBES:
                shells[ats] = sorted(set(slugs))

    for ats, v in verified.items():
        p = os.path.join(OUT, f"{ats}_verified.json")
        json.dump(v, open(p, "w"))
        print(f"{ats}_verified.json: {len(v)} rows "
              f"({sum(int(x.get('jobs') or 0) for x in v.values())} jobs)")
    if pending:
        json.dump(pending, open(os.path.join(OUT, "pending_cc.json"), "w"))
        print(f"pending_cc.json: { {k: len(v) for k, v in pending.items()} }")
    if shells:
        json.dump(shells, open(os.path.join(OUT, "shells.json"), "w"))
        print(f"shells.json: { {k: len(v) for k, v in shells.items()} }")
    if dropped:
        print(f"DROPPED (no probe contract — RA16): {dropped}")
    total = sum(len(v) for v in verified.values())
    print(f"\nverified-live rows: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
