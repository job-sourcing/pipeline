"""[S49-B verify / audit F9] the ladder A/B differential proof.

The by_key dict-indexing optimization (role_sweep.py, [S49-B / audit F9])
must be result-preserving. The S49-B diff never touched the ladder block,
so git HEAD's copy of the block IS the pre-optimization ladder — this
harness execs BOTH the HEAD block and the working-tree block as
standalone functions and runs them on identical synthetic inputs that
exercise every rule (rid-dedup, url-identity, exact, re7 ±7d, xs3
cross-source, adzuna B6 city-suffix, core±1 cross-layer, dateless-donor,
layer-rank survivor swaps + post-swap re-match, geoTier tiebreak swaps,
anon-key salting, bulk recurring keys). Outputs — every merged row's
fields + provenance counts, all counters, the day-delta histogram, the
conflict tallies — must be IDENTICAL.

Usage: python3 audit/s49/ladder_diff_verify.py
"""
import copy
import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO / "ingest"))
sys.path.insert(0, str(REPO / "scripts"))

import role_sweep as rs  # noqa: E402

MARK_START = '    _ANON_KEYS = {"confidential"'
MARK_END = "    merged = list(by_key.values())"


def extract_ladder(path_text: str) -> str:
    lines = path_text.splitlines()
    i0 = next(i for i, ln in enumerate(lines)
              if ln.startswith(MARK_START))
    i1 = next(i for i, ln in enumerate(lines) if ln == MARK_END)
    return "\n".join(lines[i0:i1 + 1])


head_text = subprocess.run(
    ["git", "-C", str(REPO), "show", "HEAD:scripts/role_sweep.py"],
    capture_output=True, text=True, check=True).stdout
cur_text = (REPO / "scripts/role_sweep.py").read_text()

block_old = extract_ladder(head_text)
block_new = extract_ladder(cur_text)
assert 'ix_ukey' not in block_old and '_ix_add' not in block_old, \
    "HEAD extraction sanity (HEAD predates the indexing)"
assert "ix_ukey" in block_new, "worktree extraction sanity"
assert block_old.splitlines()[0].lstrip().startswith("_ANON_KEYS"), \
    "extraction starts at the anon-key set"


def make_ladder(block: str):
    src = ("def _ladder(kept, counters, day_delta_hist, family,\n"
           "         seniority_conflicts=0, title_conflicts=0):\n"
           + block + "\n"
           + "    return merged, seniority_conflicts, title_conflicts\n")
    ns = dict(re=re, json=json, _norm_day=rs._norm_day,
              title_core_family=rs.title_core_family,
              LAYER_RANK=rs.LAYER_RANK, GEO_TIER_RANK=rs.GEO_TIER_RANK)
    exec(compile(src, "<ladder>", "exec"), ns)   # noqa: S102
    return ns["_ladder"]


ladder_old = make_ladder(block_old)
ladder_new = make_ladder(block_new)


def row(title, company, source, layer, posted, rid="", url="",
        desc="d", ck=None, geoTier="", staffing=""):
    return {"title": title, "company": company,
            "company_key": ck if ck is not None else
            re.sub(r"[^a-z0-9]+", "-", company.lower()).strip("-"),
            "loc": "Chicago, IL", "url": url, "posted": posted,
            "desc": desc, "source": source, "layer": layer,
            "query": "q", "rid": rid, "geoTier": geoTier,
            "staffing_evidence": staffing, "sector_evidence": "",
            "sector_reason": "", "seniority": "mid", "us_status": "us"}


kept = []
# 1. rid-dedup: same rid arrives twice
kept += [row("Software Engineer", "Acme", "yc", "l2", "2026-10-01",
             rid="yc:77", url="https://a/1"),
         row("Software Engineer", "Acme", "yc", "l2", "2026-10-03",
             rid="yc:77", url="https://a/1x")]
# 2. url-identity: board-employer salted ck, same url+source+title
kept += [row("Data Analyst", "Indeed", "adzuna", "l1.5", "2026-10-02",
             url="https://b/2", desc="dd"),
         row("Data Analyst", "Indeed", "adzuna", "l1.5", "2026-10-04",
             url="https://b/2", desc="longer desc wins")]
# 3. exact: same t_norm+ck+layer+day, DIFFERENT url/rid
kept += [row("Accountant", "Beta", "careerjet", "l1.5", "2026-10-05",
             url="https://c/3"),
         row("Accountant", "Beta", "careerjet", "l1.5", "2026-10-05",
             url="https://c/4")]
# 4. re7: same source+title+ck, 5 days apart (not exact, <=7)
kept += [row("Sales Rep", "Gamma", "jooble", "l1.5", "2026-09-28"),
         row("Sales Rep", "Gamma", "jooble", "l1.5", "2026-10-03")]
# 5. xs3 cross-source: l1.5, different source, 2 days apart
kept += [row("Nurse", "Delta", "adzuna", "l1.5", "2026-10-01"),
         row("Nurse", "Delta", "careerjet", "l1.5", "2026-10-03")]
# 6. B6 adzuna staffing city-suffix
kept += [row("Recruiter", "Epsilon Staffing", "adzuna", "l1.5",
             "2026-10-02", url="https://f/6"),
         row("Recruiter (Chicago)", "Epsilon Staffing", "adzuna", "l1.5",
             "2026-10-02", url="https://f/7", staffing="agency")]
# 7. core ±1 cross-layer (hn l2 vs board l0 — title_core equal, 1 day)
kept += [row("Senior Product Manager", "Zeta", "hn", "l2", "2026-10-04"),
         row("Senior Product Manager (Remote)", "Zeta", "board", "l0",
             "2026-10-05")]
# 8. dateless-donor: no posted, same title+ck as a DATED row
kept += [row("Barista", "Eta Cafe", "wwr", "l2", "2026-10-06"),
         row("Barista", "Eta Cafe", "wwr", "l2", "")]
# 9. survivor swap by layer rank: l0 row arrives AFTER its l2 double
kept += [row("Head of Design", "Theta", "hn", "l2", "2026-10-01",
             desc="thin"),
         row("Head of Design", "Theta", "board", "l0", "2026-10-01",
             desc="full jd from the corpus store", url="https://i/9")]
# 9b. ...and then a THIRD exact copy arrives post-swap (bucket re-entry)
kept += [row("Head of Design", "Theta", "board", "l0", "2026-10-01",
             desc="", rid="board:zz", url="")]
# 10. geoTier tiebreak swap (same layer, t2 beats t3), then re-match
kept += [row("Ops Manager", "Iota", "adzuna", "l1.5", "2026-10-02",
             geoTier="t3"),
         row("Ops Manager", "Iota", "adzuna", "l1.5", "2026-10-02",
             geoTier="t2"),
         row("Ops Manager", "Iota", "adzuna", "l1.5", "2026-10-02",
             geoTier="t4")]
# 11. anon key: two Indeed rows same title/day — salted, NEVER merge
kept += [row("Warehouse Associate", "Indeed", "jooble", "l1.5",
             "2026-10-03", url="https://j/10"),
         row("Warehouse Associate", "Indeed", "jooble", "l1.5",
             "2026-10-03", url="https://j/11")]
# 12. bulk: 900 synthetic rows with recurring titles/companies/days
for n in range(300):
    kept += [
        row(f"Engineer {n % 7}", f"Company{n % 41}", "adzuna", "l1.5",
            f"2026-{9 if n % 2 else 10}-{1 + n % 27:02d}",
            rid=f"adz:{n}" if n % 3 == 0 else "",
            url=f"https://k/{n}" if n % 5 else ""),
        row(f"Engineer {n % 7}", f"Company{n % 41}", "careerjet", "l1.5",
            f"2026-10-{1 + n % 27:02d}", url=f"https://k2/{n}"),
        row("Manager", f"Company{n % 41}", "li", "l1", "",
            url="", desc=""),
    ]


def run(ladder, data):
    counters = {"dedup_merge": 0, "dedup_dateless": 0, "res7_merge": 0,
                "cross_src_merge": 0, "seed_dup_residual": 0,
                "seed_dup_absorbed": 0}
    ddh = {}
    merged, sc, tc = ladder(copy.deepcopy(data), counters, ddh, "gen")
    out = sorted(json.dumps(
        {k: r.get(k) for k in ("title", "company", "source", "layer",
                               "posted", "url", "desc", "geoTier",
                               "description_source", "postedOnSource",
                               "sector_evidence")},
        default=str) + f"|prov={len(r.get('provenance', []))}"
        for r in merged)
    return out, counters, ddh, sc, tc, len(merged)


o = run(ladder_old, kept)
n = run(ladder_new, kept)
labels = ("rows(json+prov)", "counters", "day_delta_hist",
          "seniority_conflicts", "title_conflicts", "n_merged")
ok = True
for label, a, b in zip(labels, o, n):
    same = a == b
    ok &= same
    print(f"[diff] {label:22s} identical={same}")
    if not same:
        print("  old:", a)
        print("  new:", b)
print(f"\n[diff] n_merged={o[5]} | VERDICT: "
      f"{'IDENTICAL - optimization is result-preserving' if ok else 'DIVERGENCE - FIX REQUIRED'}")
sys.exit(0 if ok else 1)
