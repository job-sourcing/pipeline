#!/usr/bin/env python3
"""s66_report_union_merge.py — merge two report.json versions by per-company
union (keep the better-ranked status). The A28.4 concurrent-report-writer
law: both writers' records are deterministic per company, so the union with
status preference IS what an idempotent re-run converges to.

Usage: git merge conflict on report.json/state.json ->
   git show :2:<path> > /tmp/ours.json ; git show :3:<path> > /tmp/theirs.json
   python3 scripts/s66_report_union_merge.py /tmp/ours.json /tmp/theirs.json out.json
   cp out.json <path> ; git add <path>
"""
import json
import sys
from pathlib import Path

RANK = {"ats_live": 6, "custom": 5, "custom_unknown": 4, "careers_error": 3,
        "homepage_error": 2, "fetch_error": 1}


def merge_reports(ours: dict, theirs: dict) -> dict:
    oc = ours.get("companies", {})
    tc = theirs.get("companies", {})
    out: dict = {}
    for name in {**oc, **tc}:
        o, t = oc.get(name), tc.get(name)
        if o and t:
            ro, rt = RANK.get(o.get("status"), 0), RANK.get(t.get("status"), 0)
            keep = o if ro >= rt else t
            other = t if ro >= rt else o
            # FIELD-LEVEL merge (S66 repair): a tie on status must not lose
            # the other side's fetch metadata/pointers — merge the fields,
            # the kept record's non-empty values win.
            for k, v in other.items():
                if k == "status":
                    continue
                if not keep.get(k) and v:
                    keep[k] = v
                elif isinstance(v, dict) and isinstance(keep.get(k), dict):
                    for kk, vv in v.items():
                        if vv and not keep[k].get(kk):
                            keep[k][kk] = vv
            out[name] = keep
        else:
            out[name] = o or t
    statuses: dict = {}
    ats_live: dict = {}
    for rec in out.values():
        s = rec.get("status", "?")
        statuses[s] = statuses.get(s, 0) + 1
        if s == "ats_live":
            k = rec.get("ats", "?")
            ats_live[k] = ats_live.get(k, 0) + 1
    return {"companies": out,
            "_summary": {"companies": len(out), "statuses": statuses,
                         "ats_live": ats_live}}


def merge_states(ours: dict, theirs: dict) -> dict:
    out = dict(theirs)
    out["cursor"] = max(int(ours.get("cursor", 0)), int(theirs.get("cursor", 0)))
    for k in set(ours) | set(theirs):
        if k in ("cursor",):
            continue
        ov, tv = ours.get(k), theirs.get(k)
        if isinstance(ov, dict) and isinstance(tv, dict):
            m = dict(tv)
            for kk, vv in ov.items():
                if kk not in m or RANK.get(vv, 0) >= RANK.get(m[kk], 0):
                    m[kk] = vv
            out[k] = m
        elif ov is not None and tv is None:
            out[k] = ov
    return out


def main() -> int:
    ours_p, theirs_p, out_p = sys.argv[1], sys.argv[2], sys.argv[3]
    ours = json.loads(Path(ours_p).read_text())
    theirs = json.loads(Path(theirs_p).read_text())
    if "companies" in ours or "companies" in theirs:
        merged = merge_reports(ours, theirs)
    else:
        merged = merge_states(ours, theirs)
    Path(out_p).write_text(json.dumps(merged, indent=1, ensure_ascii=False))
    if "_summary" in merged:
        print(f"[union] companies={merged['_summary']['companies']} "
              f"statuses={merged['_summary']['statuses']}")
    else:
        print(f"[union] state merged cursor={merged.get('cursor')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
