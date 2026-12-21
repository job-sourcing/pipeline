"""[S49-B / audit F9] the merge-ladder cost harness.

Times the REAL sweep pipeline (gate loop → usgate → g1/g1b/screening →
sector verdict → the 8-rule dedup/merge ladder → the writers) over the
gen seed envelope (15,302 staleness-eligible rows) + project_l0_gen()
(8,161 all-roles corpus rows) with EVERY fetcher patched to zero rows —
the fetchless upper bound on the post-fetch CPU (the S48 classify-cap
law's binding cost). No lane artifacts: all outputs repointed to a tmp
dir; roles-gen.json is NEVER touched.

Usage: python3 audit/s49/merge_ladder_timing.py
"""
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO / "ingest"))
sys.path.insert(0, str(REPO / "scripts"))

import role_sweep as rs
from jobsearch.rolefamilies import family_spec

tmp = Path(tempfile.mkdtemp(prefix="s49_ladder_"))
(tmp / "ui").mkdir()
# the corpus + desc store stay REAL (read-only): symlinks, never copies
(tmp / "ui" / "desc").symlink_to(REPO / "ingest/data/ui/desc")
(tmp / "ui" / "jobs.json").symlink_to(REPO / "ingest/data/ui/jobs.json")
(tmp / "roles").mkdir()
(tmp / "watch").mkdir()

rs.UI_DIR = tmp / "ui"
rs.BUNDLE = tmp / "ui" / "jobs.json"
rs.ROLES_DIR = tmp / "roles"
rs.WATCH_DIR = tmp / "watch"
rs.BASELINE = tmp / "watch" / "drift_baseline.json"
rs._EVIDENCE_DIR = tmp / "audit"

# every fetcher: zero rows (the harness times the ladder, not the wire)
_zero = lambda *a, **k: ([], "skip:timing")
for attr in ("fetch_findwork", "fetch_adzuna", "fetch_dice",
             "fetch_careerjet", "fetch_jooble", "fetch_jobspy_indeed",
             "fetch_li_keyword", "fetch_yc", "fetch_wellfound",
             "fetch_hn", "fetch_wwr", "fetch_free_trio", "fetch_talent",
             "fetch_muse", "fetch_usajobs", "fetch_gj_role",
             "fetch_builtin", "fetch_himalayas", "fetch_ziprecruiter",
             "fetch_glassdoor_zenrows"):
    setattr(rs, attr, _zero)

t0 = time.time()
rc = rs.sweep(family_spec("gen")["queries_core"],
              seed_envelope="ingest/data/ui/roles-gen.json",
              family="gen")
t1 = time.time()
print(f"\n[s49-timing] full pipeline (l0 projection + seed union + "
      f"gate/dedup ladder + writers): {t1 - t0:.1f}s | rc={rc}")
print(f"[s49-timing] tmp outputs: {tmp}")
