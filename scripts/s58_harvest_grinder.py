#!/usr/bin/env python3
"""s58_harvest_grinder.py — pull the long-tail derivation hits out of the
jsr-grinder repo and turn them into ATS-directory seed rows.

THE LOOP THIS CLOSES: the grinder (a GHA cron in strbtwc/jsr-grinder) grinds
LCA employer names → candidate slugs → keyless board probes, committing
`hits.jsonl` + `state.json` to its `grind` branch. Without this harvester
those hits only accumulate in a side repo. With it:

    hits → dedupe against the directory → verified-live rows land live
           (+counted +stamped) and the unknown ones land pending for the
           drain's own probe (the RA16 law: every platform here HAS a probe
           contract — the grinder only probes greenhouse/lever/personio/
           smartrecruiters).

Usage:
  python3 scripts/s58_harvest_grinder.py [--hits /path/to/hits.jsonl]
                                        [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "ingest" / "scripts"))

HITS_URL = ("https://raw.githubusercontent.com/strbtwc/jsr-grinder/"
            "grind/hits.jsonl")
STATE_URL = ("https://raw.githubusercontent.com/strbtwc/jsr-grinder/"
             "grind/state.json")
UA = {"User-Agent": "jobsearch/1.0 (s58-harvest)"}


def fetch(url: str) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    except Exception as e:                                  # noqa: BLE001
        print(f"[warn] {url}: {type(e).__name__}", file=sys.stderr)
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hits", default="")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    raw = Path(a.hits).read_bytes() if a.hits else fetch(HITS_URL)
    if not raw:
        print("[s58-harvest] no hits file — nothing to do")
        return 0
    try:
        hits = json.loads(raw)
    except ValueError as exc:
        print(f"[s58-harvest] unreadable hits: {exc}")
        return 1
    if not isinstance(hits, list):
        print("[s58-harvest] hits must be a list")
        return 1

    state_raw = fetch(STATE_URL) if not a.hits else None
    if state_raw:
        try:
            st = json.loads(state_raw)
            print(f"[s58-harvest] grinder state: cursor={st.get('cursor')} "
                  f"probes={st.get('probes')} loops={st.get('loops')} "
                  f"zero_job={st.get('zero_job')}")
        except ValueError:
            pass

    import build_ats_directory as batd                # noqa: PLC0415
    conn = batd._connect()
    try:
        now = batd._now()
        per_ats: dict[str, int] = defaultdict(int)
        new_live = new_pending = resurr = 0
        for h in hits:
            ats, slug = h.get("ats"), h.get("slug")
            if ats not in batd.PROBES or not slug:
                continue
            jobs = int(h.get("jobs") or 0)
            employer = h.get("employer") or ""
            existing = conn.execute(
                "SELECT status, job_count FROM directory "
                "WHERE ats=? AND slug=?", (ats, slug)).fetchone()
            if existing is None:
                # a verified hit lands live (the grinder's probe IS the
                # evidence — the same keyless API the drain uses)
                if not a.dry_run:
                    conn.execute(
                        "INSERT OR IGNORE INTO directory (ats, slug, "
                        "company, job_count, status, last_probed_at) "
                        "VALUES (?,?,?,?,?,?)",
                        (ats, slug, employer, jobs, "live", now))
                new_live += 1
                per_ats[ats] += 1
            elif existing[0] in ("dead", "error", "pending"):
                if not a.dry_run:
                    conn.execute(
                        "UPDATE directory SET status='live', job_count=?, "
                        "last_probed_at=?, attempts=0, company=CASE WHEN "
                        "directory.company='' THEN ? ELSE directory.company "
                        "END WHERE ats=? AND slug=?",
                        (jobs, now, employer, ats, slug))
                resurr += 1
                per_ats[ats] += 1
        if not a.dry_run:
            conn.commit()
        print(f"[s58-harvest] {'DRY ' if a.dry_run else ''}"
              f"hits={len(hits)} new_live={new_live} "
              f"resurrected={resurr} per_ats={dict(per_ats)}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
