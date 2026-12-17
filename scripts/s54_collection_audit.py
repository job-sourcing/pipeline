#!/usr/bin/env python3
"""s54_collection_audit.py — the FULL collection-universe freshness audit.

Owner directive (S54): "if everything has been continuously refreshed by
scheduled GHA then we don't necessarily have to refresh everything (but
do audit everything to understand the latest and then decide what we
should refresh vs. skip)."

Walks EVERY collection family the project has ever covered and reports:
  latest data stamp | the lane that owns it (cadence) | freshness
  verdict | the refresh-vs-skip decision basis.

Output: JSON to stdout (the audit doc renders it into a table).
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
D = REPO / "ingest/data"

now = datetime.now(timezone.utc)


def _days(ts: str) -> float | None:
    if not ts:
        return None
    try:
        t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (now - t).total_seconds() / 86400.0


def _j(p: Path):
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def _tail_stamp(path: Path, key: str = "last_seen") -> str:
    """Latest last_seen/first_seen from a state.jsonl (tail rows)."""
    try:
        lines = path.read_text().strip().splitlines()
    except OSError:
        return ""
    best = ""
    for ln in lines[-400:]:
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:
            continue
        v = r.get(key) or ""
        if v and v > best:
            best = v
    return best


def board_lanes():
    """Every watched board label + its newest state row + quarantine."""
    out = []
    bw = D / "board_watch"
    for f in sorted(bw.glob("*.state.jsonl")):
        label = f.name.replace(".state.jsonl", "")
        quar = (bw / f"{label}.quarantine.json").exists()
        # legs.json carries the newest per-leg run stamps
        legs = _j(bw / f"{label}.legs.json") or {}
        newest_leg = ""
        try:
            vals = [v for v in legs.values()
                     if isinstance(v, (str, int, float))]
            newest_leg = max(str(v) for v in vals) if vals else ""
        except Exception:
            pass
        stamp = _tail_stamp(f) or newest_leg
        out.append({"collection": label, "stamp": stamp[:10],
                    "leg": newest_leg[:19],
                    "quarantined": quar})
    return out


def main():
    report: dict = {}

    # ── 1. board-watch universe ──────────────────────────────────────
    boards = board_lanes()
    # stale-lane detection: BOTH the data stamp AND the lane's newest
    # healthy leg are old (a dormant board keeps old data with a FRESH
    # leg — that is correct, not staleness)
    report["boards"] = {
        "count": len(boards),
        "quarantined": sum(1 for b in boards if b["quarantined"]),
        "stale30": [b for b in boards
                    if b["stamp"] and b["stamp"] < "2026-11-16"
                    and (b["leg"] or "")[:10] < "2026-12-02"],
        "nostamp": [b["collection"] for b in boards if not b["stamp"]],
    }

    # ── 2. industry sweeps ────────────────────────────────────────────
    inds = []
    for f in sorted((D / "industry").glob("*.json")):
        d = _j(f) or {}
        env = d.get("envelope") if isinstance(d, dict) else {}
        if isinstance(env, dict):
            stamp = env.get("ran_at") or env.get("generated_at") or ""
        else:
            stamp = ""
        m = f.name
        rows = d.get("rows") if isinstance(d, dict) else 0
        inds.append({"collection": m, "stamp": (stamp or "")[:10],
                      "rows": len(rows) if isinstance(rows, list) else rows})
    report["industries"] = inds

    # ── 3. role families ──────────────────────────────────────────────
    fams = []
    for fam in ("pm", "dmm", "gen", "gtm"):
        d = _j(D / "ui" / f"roles-{fam}.json") or {}
        env = d.get("envelope") or {}
        fams.append({
            "collection": f"roles-{fam}",
            "stamp": (d.get("snapshotDate") or "")[:10],
            "rows": d.get("rows", 0),
            "ran_at": (env.get("ran_at") or "")[:16],
        })
    # the JD cache shards
    shards = sorted((D / "roles" / "jd_cache.d").glob("shard-*.jsonl"))
    import os
    total = sum(s.stat().st_size for s in shards)
    rows = sum(s.read_text().count("\n") for s in shards if s.stat().st_size)
    report["jd_cache"] = {"shards": len(shards), "bytes": total,
                          "rows_approx": rows,
                          "mtime": datetime.fromtimestamp(
                              max(s.stat().st_mtime for s in shards),
                              timezone.utc).isoformat()[:16]}
    report["role_families"] = fams

    # ── 4. workday scrapes ───────────────────────────────────────────
    wd = D / "workday"
    wdf = sorted(wd.glob("*.json")) if wd.exists() else []
    wdstamps = []
    for f in wdf[:500]:
        m = re.search(r"(\d{4}-\d{2}-\d{2})", f.read_text()[:2000])
        if m:
            wdstamps.append(m.group(1))
    report["workday"] = {"files": len(wdf),
                         "newest_stamp": max(wdstamps) if wdstamps else ""}

    # ── 5. ATS directory ─────────────────────────────────────────────
    snap = _j(D / "ats_directory_snapshot.json")
    report["ats"] = {"boards": len((snap or {}).get("boards") or []),
                      "exported": str((snap or {}).get("exported_at")
                                      or "")[:19]}

    # ── 6. census probes / corpus ────────────────────────────────────
    manifest = _j(D / "corpus" / "manifest.json") or {}
    report["corpus"] = {k: str(v)[:19] for k, v in
                        list((manifest or {}).items())[:8]}
    report["ui_jobs"] = {"size": _s(D / "ui" / "jobs.json")}

    # ── 7. SMB name lists (census) ────────────────────────────────────
    # [S55 patch] mtime lies on a fresh clone (checkout stamps every
    # file "today"); for git-tracked files the last COMMIT date is the
    # truth (the clone-artifact class: the S54 re-run read the SMB
    # pools as "2026-12-17 fresh" on a day nothing touched them).
    census_files = sorted((D / "census").glob("smb_*"))
    report["census_smb"] = {
        f.name: _data_stamp(f) for f in census_files}

    print(json.dumps(report, indent=1, default=str))


def _s(p: Path) -> int:
    try:
        return p.stat().st_size
    except OSError:
        return 0


def _data_stamp(p: Path) -> str:
    """mtime + git-commit-date, whichever is EARLIER for tracked files
    (a checkout mtime newer than the last commit = clone artifact)."""
    import subprocess
    mtime = datetime.fromtimestamp(p.stat().st_mtime,
                                  timezone.utc).date().isoformat()
    try:
        g = subprocess.run(
            ["git", "log", "-1", "--format=%cs", "--", str(p)],
            cwd=str(REPO), capture_output=True, text=True,
            timeout=15).stdout.strip()
    except Exception:
        g = ""
    return min(mtime, g) if g else mtime


if __name__ == "__main__":
    sys.exit(main())
