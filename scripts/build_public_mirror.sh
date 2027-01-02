#!/bin/bash
# build_public_mirror.sh — sync the private job-sourcing-research tree to the
# PUBLIC org repo job-sourcing/pipeline (fresh history, secrets NEVER enter).
#
# Excluded (secrets / internal-only / stale):
#   ingest/.env                     — the secret store (materialized on GHA from INGEST_ENV secret)
#   research_data/, validation_results/ — scraped third-party HTML (foreign tokens inside)
#   audit/, .agents/                — internal research/ops docs
#   PLAN.md HANDOFF.md worklog.md DECISIONS.md CONSOLIDATION.md job_sourcing_methodology.md
#   .github/workflows/ats-drain.yml ats-backfill.yml — surprise chains (port later, deliberately)
#   *.har, tool-results/, ingest/data/workday_v1_archive/
# Redaction: <local>@priv.email → redacted@priv.email in all text files.
#
# Idempotent: re-run to refresh the mirror and push (commit only if changed).
set -euo pipefail

SRC="${MIRROR_SRC:-/home/z/jsr}"
# S52-C (review R1 #1): DEST parameterized — the mirror-ship workflow
# points it at the runner's own org checkout; the session default stays.
DEST="${MIRROR_DEST:-/home/z/pipeline-mirror}"
# S52-C (review R1 #5): the PAT rides GIT_ASKPASS when the caller sets
# it (the runner); the session fallback keeps the classic embedded
# form. NEVER echo either into logs.
if [ -n "${GITHUB_PAT:-}" ]; then
  REMOTE="https://${GITHUB_PAT}@github.com/job-sourcing/pipeline.git"
elif [ -n "${GIT_ASKPASS:-}" ]; then
  REMOTE="https://github.com/job-sourcing/pipeline.git"
else
  echo "FAIL: set GITHUB_PAT (session) or GIT_ASKPASS (runner)" >&2
  exit 1
fi

# S52-C (review R1 #2): SRC commits need an identity — on a fresh
# runner there is no global git config and every back-sync commit
# would die at 'Author identity unknown', half-way through the script.
git -C "$SRC" config user.name "mirror-sync-bot" 2>/dev/null || true
git -C "$SRC" config user.email "mirror-sync@users.noreply.github.com" 2>/dev/null || true

mkdir -p "$DEST"

echo "== pull latest runtime state from the org repo (GHA checkpoint commits) =="
cd "$DEST"
if [ ! -d .git ]; then
  git init -b main
  git remote add origin "$REMOTE"
fi
# [S60] THE GITHUB-APP-EXTRAHEADER LAW: actions/checkout@v4 embeds the
# workflow's GITHUB_TOKEN as http.<url>.extraheader in THIS repo's local
# config, and that credential WINS over GIT_ASKPASS for github.com — so
# every org push from this checkout silently rides the Actions GitHub App
# token (contents:write only). That token CANNOT push workflow files
# ("refusing to allow a GitHub App to create or update workflow ... without
# workflows permission"), which only bites once the archive's workflows
# differ from the org's (the S59 residence repair made them differ). Unset
# the embedded header so the askpass PAT (workflow-scoped classic PAT)
# serves every fetch AND push from this mirror.
for _ in 1 2 3; do
  git config --local --unset http.https://github.com/.extraheader 2>/dev/null || break
done
git config user.name "mirror-sync-bot"
git config user.email "mirror-sync@users.noreply.github.com"
# S52-C (review R1 #4): the fetch is HARD-FAIL — a silently-swallowed
# fetch leaves DEST empty/stale, every back-sync no-ops, and the
# forward rsync then OVERWRITES the org's live runtime state with the
# stale archive tree (the 2026-09-19 config-clobber class, amplified
# from one file to the whole repo, twice a day, unattended).
BASE_SHA=$(git rev-parse HEAD 2>/dev/null || echo "")
git fetch origin main || { echo "FAIL: fetch of the org repo failed — aborting rather than risking a repo-wide regression push" >&2; exit 1; }
if git rev-parse --verify origin/main >/dev/null 2>&1; then
  git reset --hard origin/main   # take the org repo's state (GHA checkpoints)
fi

echo "== back-sync live watch state into the private archive =="
# STATE files flow org→archive (GHA checkpoints are newer). config.json is
# the ONE exception: it is locally-edited (archive→org one-way). The 2026-09-19
# incident: a mirror-behind-archive sync rsync'd the org's stale 1-watch config
# over the archive's 4-watch config and then SHIPPED the regression to the
# runtime — GHA silently kept running nvidia-only. Never back-sync config.
# NO --delete either (2nd incident, same day): a NEW watch's bootstrap state
# is seeded ONLY in the archive (openai/anthropic) — a deleting back-sync
# removed it before the push-out could ship it. Stale state files for removed
# watches linger harmlessly; the FORWARD rsync (--delete) cleans the org.
rsync -a --exclude=config.json "$DEST/ingest/data/board_watch/" "$SRC/ingest/data/board_watch/"
(cd "$SRC" && git add ingest/data/board_watch 2>/dev/null && \
  git diff --cached --quiet || git commit -q -m "watch state back-sync from org runtime")

echo "== back-sync the tech-directory state into the private archive (S65) =="
# S65: the adapter queue + report/state/jobs lived ONLY on the org side
# (S64 fingerprinted 294 boards into adapter_queue.json); the forward
# rsync --delete WIPED it on the very next mirror round (the same class
# as CONTEXT.md's S64 deletion — an org-only file the archive never
# carried). Copy-back-before-forward so the rsync carries the superset.
if [ -d "$DEST/ingest/data/tech_directory" ]; then
  mkdir -p "$SRC/ingest/data/tech_directory"
  rsync -a "$DEST/ingest/data/tech_directory/" "$SRC/ingest/data/tech_directory/"
  (cd "$SRC" && git add ingest/data/tech_directory 2>/dev/null && \
    git diff --cached --quiet || git commit -q -m "tech-directory state back-sync from org runtime (S65)")
fi

echo "== back-sync the mass JOB-HARVEST store into the private archive (S70) =="
# S70: the harvest lane writes ingest/data/jobs/<ats>/*.jsonl.gz ORG-side
# (the GHA legs commit there); the forward rsync --delete would wipe it
# on the next round (the silent-revert family) — copy-back-first.
if [ -d "$DEST/ingest/data/jobs" ]; then
  mkdir -p "$SRC/ingest/data/jobs"
  rsync -a "$DEST/ingest/data/jobs/" "$SRC/ingest/data/jobs/"
  (cd "$SRC" && git add ingest/data/jobs 2>/dev/null && \
    git diff --cached --quiet || git commit -q -m "job-harvest store back-sync from org runtime (S70)")
fi

echo "== back-sync GHA-produced H-1B LCA extracts into the private archive =="
# The h1b-extract workflow commits {label}.h1b_lca.jsonl on the ORG repo
# (US egress downloads the DOL xlsx; the HK sandbox + Netlify are
# Akamai-blocked, the supabase proxy truncates at ~10.5MB). Pull ONLY
# the extract files back — the rest of ingest/data/workday flows
# archive → mirror (the rsync --delete below would otherwise WIPE the
# extract from the mirror since the archive doesn't have it yet).
mkdir -p "$SRC/ingest/data/workday"
if ls "$DEST"/ingest/data/workday/*.h1b_lca.jsonl >/dev/null 2>&1; then
  rsync -a "$DEST"/ingest/data/workday/*.h1b_lca.jsonl "$SRC/ingest/data/workday/"
  (cd "$SRC" && git add ingest/data/workday/*.h1b_lca.jsonl && \
    git diff --cached --quiet || git commit -q -m "h1b extract back-sync from org runtime")
fi

echo "== back-sync GHA-produced board CSVs + the UI bundle (S26 D-S26-2) =="
# The chains (board_dump) and the S26 csv-export workflow write
# {label}.csv on the ORG repo; without this back-sync the archive —
# the SOURCE OF TRUTH — silently misses them (S26 audit: 31 of 124
# CSVs were org-only). Same org→archive flow as the LCA extracts:
# copy BEFORE the forward rsync (which would otherwise wipe them from
# the mirror), then commit. The {label}.h1b_lca.csv linked views ride
# along. The UI bundle (ingest/data/ui/) is GHA-built too — same hole,
# same fix.
if ls "$DEST"/ingest/data/workday/*_us_fulltime.csv >/dev/null 2>&1; then
  # S27 (the resurrection lesson): membership-aware back-sync. CSVs
  # whose label is NOT in config.json (removed boards — zingage + the
  # 21 us_only removals) must NOT resurrect into the archive; they are
  # DELETED org-side so the forward rsync deletes them runtime-side
  # too, and the next bundle build drops the company.
  python3 - "$DEST/ingest/data/workday" \
    "$SRC/ingest/data/board_watch/config.json" <<'PYMEM'
import json, pathlib, sys
dest = pathlib.Path(sys.argv[1])
labels = {w["label"] for w in
          json.loads(open(sys.argv[2]).read())["watches"]}
removed = []
for f in sorted(dest.glob("*_us_fulltime.csv")):
    if f.stem not in labels:
        f.unlink()
        view = f.with_name(f.name.replace("_us_fulltime.csv",
                                           "_us_fulltime.h1b_lca.csv"))
        if view.exists():
            view.unlink()
        removed.append(f.stem)
print(f"[back-sync-membership] pruned {len(removed)} removed-board "
      f"CSVs org-side: {', '.join(removed[:8])}"
      f"{' …' if len(removed) > 8 else ''}")
PYMEM
  rsync -a "$DEST"/ingest/data/workday/*_us_fulltime.csv \
    "$DEST"/ingest/data/workday/*.h1b_lca.csv \
    "$SRC/ingest/data/workday/" 2>/dev/null || \
    rsync -a "$DEST"/ingest/data/workday/*_us_fulltime.csv \
      "$SRC/ingest/data/workday/"
  # S52 (the 10th S35-class recurrence, caught on the 2026-12-16 round):
  # the genai boards' CSVs carry NO _us_fulltime suffix (label-named:
  # genai_higgsfield.csv etc.) — the suffix-glob back-sync missed them
  # and the forward rsync --delete WIPED 8 org-side CSVs. Label-driven
  # copy: EVERY config label's {label}.csv + {label}.h1b_lca.csv rides
  # org→archive regardless of the naming convention.
  python3 - "$DEST/ingest/data/workday" "$SRC/ingest/data/workday" \
    "$SRC/ingest/data/board_watch/config.json" <<'PYCSV'
import json, pathlib, shutil, sys
dest, src, cfgp = map(pathlib.Path, sys.argv[1:4])
labels = {w["label"] for w in
          json.loads(open(cfgp).read())["watches"]}
n = 0
for label in sorted(labels):
    for name in (f"{label}.csv", f"{label}.h1b_lca.csv"):
        f = dest / name
        if f.exists():
            shutil.copy2(f, src / name)
            n += 1
print(f"[csv-back-sync] label-driven copy: {n} CSV(s) org->archive")
PYCSV
  (cd "$SRC" && git add ingest/data/workday 2>/dev/null && \
    git diff --cached --quiet || \
    git commit -q -m "board CSV back-sync from org runtime (chains + csv-export)")
fi
# S36 (the P0 recovery): the export manifests ({label}.export.json —
# the A-prime gate identity, read by the e2e audit + drift auditor)
# are lane-written on the ORG side. Without a back-sync they were
# org-only; the forward rsync --delete WIPED 178 of them (the
# S35-new-artifact-rule (b) was declared but never implemented). Same
# membership guard as the CSVs: removed labels must not resurrect.
if ls "$DEST"/ingest/data/workday/*.export.json >/dev/null 2>&1; then
  python3 - "$DEST/ingest/data/workday" \
    "$SRC/ingest/data/board_watch/config.json" <<'PYEXP'
import json, pathlib, sys
dest = pathlib.Path(sys.argv[1])
labels = {w["label"] for w in
          json.loads(open(sys.argv[2]).read())["watches"]}
pruned = []
for f in sorted(dest.glob("*.export.json")):
    if f.stem.replace(".export", "") not in labels:
        f.unlink()
        pruned.append(f.stem)
if pruned:
    print(f"[back-sync-manifests] pruned {len(pruned)} orphan manifest(s)"
          f" org-side: {', '.join(pruned[:8])}")
PYEXP
  rsync -a "$DEST"/ingest/data/workday/*.export.json \
    "$SRC/ingest/data/workday/"
  (cd "$SRC" && git add ingest/data/workday/*.export.json && \
    git diff --cached --quiet || \
    git commit -q -m "export manifests back-sync from org runtime (S36 P0 fix)")
fi
# S36: the role-sweep envelope (ingest/data/roles/* — written by the
# role-sweep-pm lane org-side; roles-pm.json rides the ui/ sync, the
# ledger + baseline ride board_watch/). Same back-sync-or-wipe class
# as the manifests (the S36-open P0).
if [ -d "$DEST/ingest/data/roles" ]; then
  mkdir -p "$SRC/ingest/data/roles"
  # S40: newest-wins by pm_envelope.json ran_at - the quartet is
  # TWO-SIDED (the GHA lane writes it org-side; local full runs write
  # it archive-side). The blind rsync clobbered the archive's fresh
  # local-run quartet with the org's stale copy twice (S39/S40 - same
  # class as the S38 roles-pm.json incident).
  python3 - "$DEST" "$SRC" <<'PYROLE'
import json, os, shutil, sys
sys.path.insert(0, os.path.join(
    os.environ.get("MIRROR_SRC", "."), "ingest"))
dest, src = sys.argv[1], sys.argv[2]
# S41-R1 F15: PER-FAMILY gates — the single pm_envelope gate dropped a
# newer dmm quartet whenever the archive's pm envelope was newer (then
# the forward rsync --delete wiped the org's dmm files). Each family's
# tuple gates on ITS OWN envelope ran_at.
# [W2a-5/W2c-2 — the 8th S35-class recurrence] REGISTRY-DRIVEN list:
# the hardcoded (pm, dmm) tuple predated the gen family — its quartet
# had no newest-wins gate (one lane-run away from the clobber).
try:
    from jobsearch.rolefamilies import FAMILIES
    prefixes = tuple(f["quartet_prefix"] for f in FAMILIES.values()
                     if f.get("quartet_prefix"))
except Exception:
    prefixes = ("pm", "dmm", "gen", "gtm")       # full-list fallback
    # [S53-D] gtm joins the full-list fallback (a partial tuple here
    # re-arms the 7th S35 incident for roles-gtm.json)
for prefix in prefixes:
    def ran_at(base, p=prefix):
        try:
            e = json.load(open(os.path.join(
                base, f"ingest/data/roles/{p}_envelope.json")))
            return e.get("regenerated_at") or e.get("ran_at") or ""
        except Exception:
            return ""
    d_ran, s_ran = ran_at(dest), ran_at(src)
    if d_ran >= s_ran:      # org newer (or archive missing) - back-sync
        for f in (f"{prefix}_inventory.csv", f"{prefix}_dropped.csv",
                  f"{prefix}_envelope.json", f"{prefix}_coverage.json"):
            df = os.path.join(dest, "ingest/data/roles", f)
            if os.path.exists(df):
                shutil.copy2(df, os.path.join(src, "ingest/data/roles", f))
        print(f"[roles-sync] back-synced org {prefix} quartet "
              f"(ran {d_ran} >= {s_ran})")
    elif s_ran:
        print(f"[roles-sync] kept archive {prefix} quartet "
              f"(ran {s_ran} > {d_ran}) - it flows forward in the rsync")
PYROLE
  (cd "$SRC" && git add ingest/data/roles && \
    git diff --cached --quiet || \
    git commit -q -m "role envelope back-sync from org runtime (newest-wins by pm_envelope ran_at - S40)")
fi
# S41 (the THIRD S35-new-artifact-rule recurrence, 2026-10-21): the adhoc
# company-test results (ingest/data/adhoc/<company>.json + .report.md)
# are lane-written on the ORG side. The lane's first successful run
# landed 0f59b213; the very next mirror's forward rsync --delete WIPED
# it (6634 lines) because this handler did not exist — caught within
# minutes via the contents-API probe, restored by lane re-dispatch.
# Same org→archive flow as the quartet: copy back BEFORE the forward
# rsync, then commit. Append-per-company (multiple adhoc tests can
# coexist; each lane run rewrites only its own company's files).
if [ -d "$DEST/ingest/data/adhoc" ]; then
  mkdir -p "$SRC/ingest/data/adhoc"
  rsync -a "$DEST"/ingest/data/adhoc/ "$SRC/ingest/data/adhoc/"
  (cd "$SRC" && git add ingest/data/adhoc && \
    git diff --cached --quiet || \
    git commit -q -m "adhoc company-test results back-sync from org runtime (S41 S35-rule fix)")
fi
# S41-R1 F6: jd_cache.jsonl is written on BOTH sides (the GHA jd-refetch
# lane AND HK local legs) — a gated or naive copy loses one side's
# appends every cycle, and the quartet handler's pm_envelope gate does
# NOT cover it. UNCONDITIONAL union-merge by (source,url) key, newest
# fetched_at wins (the ats_seed verdict-merge precedent). Must run
# BEFORE the forward rsync so the rsync carries the merged superset.
# [S53-A] the merge is SHARD-NATIVE now (scripts/jd_cache_merge.py —
# jd_cache.d/shard-*.jsonl via jd_store.write_map). The old inline
# heredoc was monolith-only: its trigger `[ -e jd_cache.jsonl ]` goes
# false on the org side after the migration and the merge would
# silently NEVER run again (review R1 P0#1 — the S35-class
# recurrence, one level up). Trigger: shard dir OR legacy monolith.
if [ -d "$DEST/ingest/data/roles/jd_cache.d" ] \
   || [ -e "$DEST/ingest/data/roles/jd_cache.jsonl" ]; then
  mkdir -p "$SRC/ingest/data/roles"
  python3 "$SRC/scripts/jd_cache_merge.py" \
      --dest "$DEST" --src "$SRC"
  (
    cd "$SRC" \
    && if [ -d ingest/data/roles/jd_cache.d ]; then
         git add ingest/data/roles/jd_cache.d
       fi \
    && if [ -e ingest/data/roles/jd_cache.jsonl ]; then
         git add ingest/data/roles/jd_cache.jsonl
       fi \
    && git diff --cached --quiet \
    || git commit -q -m "jd_cache union-merge from org runtime (S53-A shard-native; S41-R1 F6 — unconditional, both-sided writer)"
  )
fi
# S41 Strategy-2 (S35 rule 4th check — the lesson APPLIED proactively):
# the industry sweep's artifacts (ingest/data/industry/<slug>.json +
# .report.md) are lane-written on the ORG side; this handler exists in
# the SAME change as the path itself. Copy-back-before-rsync (the
# adhoc pattern); per-slug files (each run rewrites only its slug).
if [ -d "$DEST/ingest/data/industry" ]; then
  mkdir -p "$SRC/ingest/data/industry"
  # [9th-incident fix, S52-C hardening (review R1 #7)] — the original
  # `rsync -a --update` gated on MTIME, which degenerates on fresh
  # clones (git does not preserve mtimes: every file's mtime = clone
  # time, the receiver always 'newer', the back-sync silently skips,
  # and the forward rsync then ships the archive's STALE copy over
  # the org's fresh one — the exact regression the flag was added to
  # prevent, inverted). Content-gated copy: ship when the bytes
  # actually differ; archive-side redactions still win (the source of
  # truth is the file the private repo carries).
  python3 - "$DEST/ingest/data/industry" "$SRC/ingest/data/industry" <<'PYIND'
import json, pathlib, shutil, sys
dest, src = map(pathlib.Path, sys.argv[1:3])
def stamp(p):
    try:
        return (json.loads(p.read_text(encoding="utf-8"))
                .get("ran_at", ""))
    except Exception:
        return ""
shipped = kept_archive = 0
for f in sorted(dest.iterdir()):
    if not f.is_file():
        continue
    dst = src / f.name
    if dst.exists() and dst.read_bytes() == f.read_bytes():
        continue
    if dst.exists() and stamp(dst) >= stamp(f):
        kept_archive += 1     # archive newer or redacted-at-same-stamp
        continue
    shutil.copy2(f, dst)
    shipped += 1
print(f"[industry-back-sync] stamp-gated copy: {shipped} shipped, "
      f"{kept_archive} archive-side (newer/redacted) kept")
PYIND
  (cd "$SRC" && git add ingest/data/industry && \
    git diff --cached --quiet || \
    git commit -q -m "industry sweep results back-sync from org runtime (S41 Strategy-2, S35 rule)")
fi
# S42-1 (S35 rule 5th check — the violation CAUGHT LIVE): the jd_refetch
# state/report files are lane-written on the ORG side (jd_refetch_state
# .json/_report.md for pm; jd_refetch_dmm_state.json/_report.md for the
# S42 family twins). Run 10 committed them; the NEXT mirror's forward
# rsync --delete WIPED them (the archive never carried the dmm twins —
# the handler must exist in the SAME change as the path, not one
# session later). Glob covers any future family twins.
if ls "$DEST"/ingest/data/roles/jd_refetch*_state.json \
     "$DEST"/ingest/data/roles/jd_refetch*_report.md \
     >/dev/null 2>&1; then
  mkdir -p "$SRC/ingest/data/roles"
  for f in "$DEST"/ingest/data/roles/jd_refetch*_state.json \
           "$DEST"/ingest/data/roles/jd_refetch*_report.md; do
    cp "$f" "$SRC/ingest/data/roles/"
  done
  (cd "$SRC" && git add ingest/data/roles/jd_refetch*_state.json \
    ingest/data/roles/jd_refetch*_report.md 2>/dev/null; \
    git diff --cached --quiet || \
    git commit -q -m "jd_refetch state/report back-sync from org runtime (S42 family twins, S35 rule 5th check)")
fi
# S47-A3 → S50 fix: the ats-drain lane rewrites ingest/data/
# ats_directory.db + ats_directory_snapshot.json on the ORG side every
# drain (Wed), AND the archive now SEEDS the DB jsr-side (S50's +44,560
# rows). The old blind org-wins copy-back clobbered the freshly-seeded
# archive DB with the org's stale 15,872-row copy on the very mirror
# that was supposed to SHIP it (the RA8 trap, fired 2026-10-30).
# NEWEST-WINS by DB content: more rows wins (seeding only ADDS rows);
# on a tie, the newer max(last_probed_at) wins (probing only updates).
# The snapshot follows its DB.
if [ -e "$DEST/ingest/data/ats_directory.db" ]; then
  mkdir -p "$SRC/ingest/data"
  python3 - "$DEST/ingest/data/ats_directory.db" \
      "$SRC/ingest/data/ats_directory.db" <<'DBEOF'
import sqlite3, sys, shutil
dest_db, src_db = sys.argv[1], sys.argv[2]
def fingerprint(path):
    try:
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        n = db.execute("SELECT COUNT(*) FROM directory").fetchone()[0]
        mx = db.execute(
            "SELECT MAX(last_probed_at) FROM directory").fetchone()[0] or ""
        db.close()
        return n, mx
    except Exception:
        return -1, ""
dn, dmx = fingerprint(dest_db)
sn, smx = fingerprint(src_db)
if (dn, dmx) > (sn, smx):
    print(f"  [ats-db] org wins: rows {dn} vs {sn}, probed {dmx} vs {smx}")
    shutil.copyfile(dest_db, src_db)
else:
    print(f"  [ats-db] archive wins: rows {sn} vs {dn}, probed {smx} vs {dmx}")
DBEOF
  if [ -e "$DEST/ingest/data/ats_directory_snapshot.json" ] && \
     [ "$SRC/ingest/data/ats_directory.db" -nt "$SRC/ingest/data/ats_directory_snapshot.json" ]; then
    :  # snapshot staleness handled by the row-count compare below
  fi
  # the snapshot follows the DB verdict: compare exported_at ONLY when
  # the org DB won (the drain exports after each leg); when the archive
  # DB won, its snapshot is the fresher export of the fresher DB
  python3 - "$DEST" "$SRC" <<'SNAPEOF'
import json, sys, os, shutil
dest, src = sys.argv[1], sys.argv[2]
dp = os.path.join(dest, "ingest/data/ats_directory_snapshot.json")
sp = os.path.join(src, "ingest/data/ats_directory_snapshot.json")
if not os.path.exists(dp):
    sys.exit(0)
try:
    dexp = json.load(open(dp)).get("exported_at", "")
except Exception:
    dexp = ""
try:
    sexp = json.load(open(sp)).get("exported_at", "")
except Exception:
    sexp = ""
# S50: row-count the snapshots describe — a 60k-DB snapshot beats a 15k
# one regardless of exported_at (the org snapshot describes its stale DB)
try:
    dn = len(json.load(open(dp)).get("boards", []))
except Exception:
    dn = -1
try:
    sn = len(json.load(open(sp)).get("boards", []))
except Exception:
    sn = -1
if (dn, dexp) > (sn, sexp):
    print(f"  [ats-snap] org wins: boards {dn} vs {sn}, exported {dexp} vs {sexp}")
    shutil.copyfile(dp, sp)
else:
    print(f"  [ats-snap] archive wins: boards {sn} vs {dn}, exported {sexp} vs {dexp}")
SNAPEOF
  (cd "$SRC" && git add ingest/data/ats_directory.db \
    ingest/data/ats_directory_snapshot.json 2>/dev/null; \
    git diff --cached --quiet || \
    git commit -q -m "ats_directory newest-wins back-sync (S50 fix of the S47-A3 org-wins clobber)")
fi
if [ -d "$DEST/ingest/data/ui" ]; then
  mkdir -p "$SRC/ingest/data/ui"
  # S38 fix: roles-pm.json is written on BOTH sides (the GHA lane AND
  # local full runs) — the blind org-wins back-sync just clobbered the
  # S38 local sweep's 2,616-row file with the org's stale 1,043 copy
  # (observed 2026-10-15). Newest-wins by envelope.ran_at instead.
  python3 - "$DEST" "$SRC" <<'PYEOF'
import json, sys, shutil, os
sys.path.insert(0, os.path.join(
    os.environ.get("MIRROR_SRC", "."), "ingest"))
dest, src = sys.argv[1], sys.argv[2]
# S41-R1 F15: per-family newest-wins — roles-pm.json AND roles-dmm.json
# each gate on their own family envelope ran_at
# S47-R2 (the 7th S35-class incident): the hardcoded two-file tuple
# predated the gen family — roles-gen.json was DELETED from the archive
# by the rsync --delete below (the org never had the file; the round
# trip preserves only what the ARCHIVE carries). REGISTRY-DRIVEN now:
# the list derives from FAMILIES so a new family can never be missed.
try:
    from jobsearch.rolefamilies import FAMILIES
    fam_files = tuple(f["ui_file"] for f in FAMILIES.values()
                      if f.get("ui_file"))
except Exception:
    # [W2a-19] the import-failure fallback must degrade to the FULL
    # family set, never the pre-gen partial tuple — a partial tuple
    # here re-arms the 7th S35 incident (roles-gen.json rsync-deleted)
    fam_files = ("roles-pm.json", "roles-dmm.json",
                 "roles-gen.json",
                 "roles-gtm.json")   # full-list fallback [S53-D]
for fam_file in fam_files:
    env_file = fam_file.replace("roles-", "").replace(".json", "_envelope.json")
    df = os.path.join(dest, f"ingest/data/ui/{fam_file}")
    sf = os.path.join(src, f"ingest/data/ui/{fam_file}")
    if not os.path.exists(df):
        continue
    def _ran(path):
        try:
            _e = (json.load(open(path)).get("envelope") or {})
            return _e.get("regenerated_at") or _e.get("ran_at", "")
        except Exception:
            return ""
    d_ran, s_ran = _ran(df), _ran(sf)
    if d_ran > s_ran:                    # org copy is newer — back-sync it
        shutil.copy2(df, sf)
        print(f"[ui-roles-sync] back-synced org {fam_file} "
              f"(ran {d_ran} > {s_ran})")
    elif s_ran > d_ran:
        print(f"[ui-roles-sync] kept archive {fam_file} "
              f"(ran {s_ran} > {d_ran}) - it flows forward in the rsync")
PYEOF
  # every family's ui_file is newest-wins-gated above — the rsync
  # excludes derive from the SAME registry (never rsync-deleted again)
  _uiexcl=$(python3 -c 'import sys,os; sys.path.insert(0, os.path.join(os.environ.get("MIRROR_SRC","."),"ingest")); from jobsearch.rolefamilies import FAMILIES; print(" ".join("--exclude="+v["ui_file"] for v in FAMILIES.values() if v.get("ui_file")))' 2>/dev/null || true)
  [ -n "$_uiexcl" ] || _uiexcl="--exclude=roles-pm.json --exclude=roles-dmm.json --exclude=roles-gen.json --exclude=roles-gtm.json"  # [W2a-19] full-list fallback [S53-D gtm added]
  rsync -a --delete $_uiexcl \
      "$DEST"/ingest/data/ui/ "$SRC"/ingest/data/ui/
  (cd "$SRC" && git add ingest/data/ui 2>/dev/null && \
    git diff --cached --quiet || \
    git commit -q -m "UI bundle back-sync from org runtime (csv-export; roles-pm.json newest-wins)")
fi
# S38: the WORKFLOW back-sync — the THIRD recurrence of the org-only
# runtime-file class (S35 f5e1660a: 2 lanes; S37 f3c28cb3:
# weekly-board-watch.yml; S38: this fix after it wiped again). Any
# workflow that exists org-side but not in the archive is pulled back
# BEFORE the forward rsync --delete can kill it (the residence rule:
# org-side commits are cache; the archive is the residence).
if [ -d "$DEST/.github/workflows" ]; then
  mkdir -p "$SRC/.github/workflows"
  for wf in "$DEST"/.github/workflows/*.yml; do
    base=$(basename "$wf")
    if [ ! -f "$SRC/.github/workflows/$base" ]; then
      cp "$wf" "$SRC/.github/workflows/$base"
      echo "[back-sync-workflows] rescued $base (org-only lane)"
    fi
  done
  (cd "$SRC" && git add .github/workflows 2>/dev/null && \
    git diff --cached --quiet || \
    git commit -q -m "lane workflow back-sync from org runtime (S38 — the 3rd-recurrence fix)")
fi

echo "== back-sync the refresh-watchdog heartbeat ledger (P0-1) =="
# The watchdog commits logs/refresh_watchdog.jsonl on the ORG repo; the
# forward rsync --delete below would REMOVE it (the archive has no such
# file — observed live at e590cc5). Pull it back first, then the
# forward sync keeps it.
if [ -f "$DEST/logs/refresh_watchdog.jsonl" ]; then
  mkdir -p "$SRC/logs"
  rsync -a "$DEST/logs/refresh_watchdog.jsonl" "$SRC/logs/"
  (cd "$SRC" && git add logs/refresh_watchdog.jsonl && \
    git diff --cached --quiet || \
    git commit -q -m "watchdog ledger back-sync from org runtime")
fi

echo "== back-sync sector-census probe evidence (GHA sector-probe legs) =="
# S23: the sector-probe workflow commits probe/<slug>.json evidence on
# the ORG repo (US-egress reads). Pull them back into the archive —
# the same org-to-archive state-flow as h1b extracts above (the forward
# rsync would otherwise wipe them from the mirror).
if [ -d "$DEST/ingest/data/ats_seed" ]; then
  for d in "$DEST"/ingest/data/ats_seed/*/; do
    name=$(basename "$d")
    if [ -d "$d/probe" ]; then
      mkdir -p "$SRC/ingest/data/ats_seed/$name/probe"
      # MERGE, never overwrite: an incoming org-side probe file must
      # not clobber archive-side ADJUDICATION/s23_verdict fields (the
      # S23-audit P1: f40a1a4 wiped 37 verdicts). Python merge keeps
      # the incoming probe body + re-applies archive verdict keys.
      (cd "$SRC" && python3 - "$d/probe" "ingest/data/ats_seed/$name/probe" <<'PYEOF'
import json, sys, shutil
from pathlib import Path
incoming, target = Path(sys.argv[1]), Path(sys.argv[2])
VERDICT_KEYS = ("adjudication", "s23_verdict")
n_merged = 0
for f in incoming.glob("*.json"):
    dst = target / f.name
    try:
        new = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        shutil.copyfile(f, dst); continue
    if dst.exists():
        try:
            old = json.loads(dst.read_text(encoding="utf-8"))
        except Exception:
            shutil.copyfile(f, dst); continue
        for k in VERDICT_KEYS:
            if k in old and k not in new:
                new[k] = old[k]; n_merged += 1
    dst.write_text(json.dumps(new, indent=1, ensure_ascii=False),
                   encoding="utf-8")
print(f"[back-sync-merge] {incoming.name}: {n_merged} verdict key(s) preserved")
PYEOF
)
    fi
  done
  (cd "$SRC" && git add ingest/data/ats_seed 2>/dev/null && \
    git diff --cached --quiet || git commit -q -m "sector-probe evidence back-sync from org runtime (adjudication-merge)")
fi

echo "== pre-rsync cleanup (leaked untracked files; rsync --delete cannot remove excluded dest paths) =="
rm -f "$DEST/ingest/.coverage"

echo "== the code-residence tripwire (S60: org-side code drift — the mirror would SILENTLY revert it) =="
# [S60] THE 4TH RECURRENCE of the residence rule eating live code: this
# round reverted 8 code files org-side (chain-grind v2, slug-harvest v2,
# the S60 drain/builder repairs, the s60 scripts) because the archive is
# the residence and code flows archive->org only. A session that edits
# code org-side MUST make it archive-resident; if it did not, the forward
# rsync silently reverted hours of work mid-round. This tripwire FAILS
# LOUDLY instead: every org-side code file that differs from the archive
# copy is named, with the remediation (push the archive, or re-apply).
DRIFT=""
while IFS= read -r f; do
  if [ -f "$SRC/$f" ]; then
    cmp -s "$DEST/$f" "$SRC/$f" || DRIFT="$DRIFT $f"
  else
    DRIFT="$DRIFT $f(org-only)"
  fi
done < <(cd "$DEST" && find scripts ingest/scripts ingest/jobsearch \
          ingest/tests .github/workflows -name "*.py" -o -name "*.sh" \
          -o -name "*.yml" 2>/dev/null | grep -v "^scripts/tmp" | sort)
if [ -n "$DRIFT" ]; then
  echo "FAIL: org-side code drift — the forward rsync would REVERT these files to the archive copies (they were never made resident):$DRIFT" >&2
  echo "      remediation: push the same changes to the private archive (strbtwc/job-sourcing-research), then re-run — the mirror keeps org==archive" >&2
  exit 1
fi

echo "== rsync tree (with exclusions) =="
rsync -a --delete \
  --exclude='.git/' \
  --exclude='ingest/.env' \
  --exclude='ingest/.netlify_fleet_keys' \
  --exclude='research_data/' \
  --exclude='validation_results/' \
  --exclude='audit/' \
  --exclude='.agents/' \
  --exclude='PLAN.md' --exclude='HANDOFF.md' --exclude='worklog.md' \
  --exclude='DECISIONS.md' --exclude='CONSOLIDATION.md' \
  --exclude='job_sourcing_methodology.md' \
  --exclude='.github/workflows/ats-drain.yml' \
  --exclude='.github/workflows/ats-backfill.yml' \
  --exclude='*.har' \
  --exclude='tool-results/' \
  --exclude='ingest/data/workday_v1_archive/' \
  --exclude='.env' \
  --exclude='ingest/.coverage' \
  "$SRC"/ "$DEST"/

echo "== redact priv.email addresses in text files =="
find "$DEST" -type f \( -name '*.md' -o -name '*.py' -o -name '*.txt' \
  -o -name '*.json' -o -name '*.jsonl' -o -name '*.yml' -o -name '*.yaml' \
  -o -name '*.example' -o -name '*.sh' -o -name '*.cfg' -o -name '*.toml' \) \
  -exec sed -i -E 's/[A-Za-z0-9._%+-]+@priv\.email/redacted@priv.email/g' {} +

echo "== public .gitignore additions =="
cat >> "$DEST/.gitignore" <<'EOF'

# --- public-mirror guards (never commit these here) ---
ingest/.env
research_data/
validation_results/
audit/
.agents/
*.har
tool-results/
EOF

echo "== public README =="
cat > "$DEST/README.md" <<'EOF'
# job-sourcing pipeline

Job-source ingestion pipeline + **board-watch**: a daily diff-and-alert layer
over company job boards (Workday CXS boards today; config-as-data — one JSON
line per company in `ingest/data/board_watch/config.json`).

What's here:
- `ingest/` — the Python pipeline: 25 registered job sources (ATS-direct +
  aggregators), SQLite storage, dedup, scoring seam, ghost/repost detection,
  corroboration module (LinkedIn guest applicant-count signals joined 1:1 to
  Workday requisitions).
- `scripts/` — operational runners: `board_dump.py` (exhaustive list →
  details → corroborate → finish CSV), `gha_board_watch.py` (the daily watch
  runner used by the GitHub Actions workflow).
- `.github/workflows/board-watch.yml` — the durable daily watch chain
  (race-proof checkpointed state committed back to this repo).
- `ingest/data/` — committed operational state: watch state, the NVIDIA v2
  reference dump, ATS directory snapshot.

Secrets are **never committed here** — `ingest/.env` is materialized at
runtime from the `INGEST_ENV` repo secret (see the workflow). Local dev:
`cp ingest/.env.example ingest/.env` and fill keys as needed (most sources
work keyless).

Quick start:
```bash
pip install -e ingest
python3 -m pytest -q          # offline suite
python3 scripts/gha_board_watch.py   # run the watch locally (idempotent)
```

This is the public runtime mirror of a private research archive; sensitive
credentials, internal research docs, and scraped third-party HTML stay in the
private copy.
EOF

echo "== git init / commit / push (freshness-guarded, tripwired) =="
cd "$DEST"
if [ ! -d .git ]; then
  git init -b main
  git remote add origin "$REMOTE"
fi
git config user.name "mirror-sync-bot"
git config user.email "mirror-sync@users.noreply.github.com"
git add -A
if git diff --cached --quiet; then
  echo "no changes to sync"
else
  # S52-C (review R1 #13): the deletion tripwire — a broken mirror
  # round (an org-side artifact class missing a back-sync handler)
  # surfaces as mass DELETIONS in the forward rsync --delete. Refuse
  # to push when the round deletes > 20 files or any watch-state /
  # newposts / export-manifest artifact the archive does not carry:
  # this catches the entire 10-incident S35 class mechanically.
  DELS=$(git diff --cached --name-status | awk '$1 ~ /^D/' | wc -l)
  DANGER=$(git diff --cached --name-status | awk '$1 ~ /^D/ {print $2}' \
    | grep -cE '\.(state\.jsonl|newposts\.jsonl|export\.json|quarantine\.json)$|jd_cache\.d/shard-[0-9]+\.jsonl$' || true)
  echo "[tripwire] staged deletions: ${DELS} (protected-class: ${DANGER})"
  if [ "${DELS}" -gt 20 ] || [ "${DANGER}" -gt 0 ]; then
    echo "FAIL: mirror round wants to delete ${DELS} file(s) (${DANGER} protected-class) — aborting BEFORE push (see the S35 class: an unhandled org-side artifact class). Inspect with: git -C $DEST diff --cached" >&2
    exit 1
  fi
  # S52-C (review R1 #12): freshness — the push below is FF-ONLY; if a
  # lane committed mid-round the push fails loudly and the next cron
  # re-runs the whole script (idempotent). Never force, never rebase a
  # tree-snapshot commit.
  SRC_SHA=$(cd "$SRC" && git rev-parse --short HEAD)
  git commit -q -m "mirror sync from private archive @ ${SRC_SHA} [skip ci]"
fi
# S52-C: non-FF push = the org advanced mid-round → fail the run (the
# next cron re-runs the whole script idempotently); never force, never
# rebase a tree-snapshot commit.
if ! git push origin main; then
  echo "FAIL: org push REJECTED — read the git rejection line ABOVE this message (non-FF mid-round race OR a permission class: a token without workflow-file rights says 'refusing to allow ... to create or update workflow without workflows permission' — that class NEVER heals by retry; re-set GH_SHIP_PAT with a workflow-scoped classic PAT)" >&2
  exit 1
fi
echo "== DONE: public mirror at $(git rev-parse --short HEAD) =="
