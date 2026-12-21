# GHA workflows + public-mirror sync + secrets hygiene (S9-D4r — re-dispatch after timeout)
Scope: `.github/workflows/*` (archive strbtwc/job-sourcing-research vs public mirror
job-sourcing/pipeline), `scripts/build_public_mirror.sh` (host-side), secrets hygiene
across tracked files / local config / the public mirror. Method: GitHub REST API
(contents, actions/workflows, runs, check-run annotations, git/trees) + local git
(blob-SHA diff vs `git ls-tree HEAD`) + full tarball download of the mirror for a
secret sweep. READ-ONLY; scratch in /tmp/d4r. Builds on A6r (watch-state back-sync)
without re-deriving it.

## Findings

### [P1] Live GitLab PAT embedded in the archive's `.git/config` remote URL — in active use, printed by routine read-only commands
- Evidence: `.git/config` of /home/z/my-project/job-sourcing-research holds remote
  `gitlab = https://oauth2:glpat-<redacted ~60-char live-format token>@gitlab.com/ansgareutychisO/job-sourcing-research.git`
  (untracked, git-internal — invisible to `git grep`). The remote is NOT vestigial:
  `git branch -r` shows `gitlab/main` == current HEAD `29e0f47` (pushed
  2026-09-16T01:58Z, ~2h before this audit). The sibling `origin` URL was sanitized
  (`https://[REDACTED:github_token]@github.com/...`) — redaction was applied
  inconsistently and left the gitlab credential raw. Same pattern by design in
  `scripts/build_public_mirror.sh:19-20` (`PAT` from env is interpolated into
  `https://${PAT}@github.com/job-sourcing/pipeline.git` and `git remote add`ed at
  :28/:123 into /home/z/pipeline-mirror/.git/config — that clone is absent on the
  current host instance, so no second on-disk copy exists right now).
- Why it matters / how reachable: a plaintext live credential on disk in a 50-agent
  workspace where `git remote -v` is a routine read-only step (this audit's own
  command output captured it once; any auditor/CI-debug transcript that prints remotes
  exfiltrates it). P1 not P0: it is in no tracked file, not on the public mirror, and
  no evidence of external exposure.
- Suggested fix: `git remote set-url gitlab https://gitlab.com/...` (no token) +
  credential helper or `~/.git-credentials` outside the repo tree; **rotate the
  token** (it has now been displayed in agent command output at least once); add a
  `git remote -v` redaction note to ops docs; have build_public_mirror.sh use a
  one-shot `-c http.extraheader` push instead of a PAT-embedded remote.

### [P2] The public mirror is one full feature-wave BEHIND on code+data while its watch state runs AHEAD — both directions of the unscheduled sync (extension of A6r's P2)
- Evidence: blob-SHA diff (mirror `git/trees/main` vs archive `git ls-tree -r HEAD`):
  318 shared files, 295 identical, 23 drifted. Of the 23: 5 are board_watch state
  (mirror ahead — A6r's un-back-synced `dadfae1`/`299bc68`); the other 18 are the
  archive being ahead, all explained by the 5 commits after the last mirror sync
  (`64c965d` "mirror sync from private archive @ a7c5aea", 2026-09-15T05:08:50Z;
  unpushed range a7c5aea..HEAD = 79d1f27 + 8297b12 + e779756 + 2 audit-only):
  - `ingest/data/workday/nvidia_us_fulltime.csv` — mirror ships **v2.2, 41 columns**
    (no `earliestEvidenceDate`/`crossSourceRepostEvidence`), 1,406 rows, verified by
    parsing the raw file; archive HEAD ships v2.3, 43 columns.
  - `similar_edges.jsonl` — mirror has **293 lines** vs archive **6,644** (the entire
    S9 similarJobs backfill, e779756, is missing from the public copy);
    details.jsonl / report.txt / nvidia_us_fulltime.json likewise pre-regen.
  - `scripts/board_dump.py` + `ingest/tests/test_board_dump.py` — mirror copies lack
    the CSV v2.3 columns and the 8297b12 refetch-similar staleness fix (49 diff lines).
  - Remaining 10 drifted files (signup/*, SOURCE_AUDIT.md, usajobs_reregister.py) are
    **redaction-only deltas** (`@priv.email → redacted@priv.email`, per
    build_public_mirror.sh:61-65) — benign, by design (see the last P3 for their side
    effect).
- Why it matters: the mirror README advertises `scripts/board_dump.py (exhaustive
  list → details → corroborate → finish CSV)` as the product and its quick-start
  would generate the pre-S9 41-column schema; the "VERIFIED FRESH 2026-09-16" data
  snapshot in CONTEXT.md describes a CSV the public mirror does not have. Root cause
  is exactly A6r's: nothing schedules `scripts/build_public_mirror.sh`, so the gap
  grows silently in BOTH directions (state +2 runs, code+data −1 feature wave).
- Suggested fix: same as A6r's (schedule the sync; commit the script); additionally
  stamp the mirror README/sync commit with the archive SHA it was cut from so docs
  and auditors can cite the vintage (the sync commit already does — surface it).

### [P3] Node-20 deprecation warning on EVERY mirror run + major-tag action pinning
- Evidence: check-run annotations for all 5 runs of job-sourcing/pipeline (run #1
  2026-09-13 → #5 2026-09-15), one identical warning each: "Node.js 20 is deprecated.
  The following actions target Node.js 20 but are being forced to run on Node.js 24:
  actions/checkout@v4, actions/setup-python@v5." All 4 workflows pin by major tag
  (`@v4`/`@v5`), no SHA pinning anywhere.
- Why it matters: currently non-breaking (GitHub force-runs on Node 24), but it is
  the only warning the runtime emits and tag-pinning accepts silent major bumps.
- Suggested fix: bump to `actions/checkout@v5` + `actions/setup-python@v6` (or
  SHA-pin) next time the workflows are touched.

### [P3] board-watch.yml's fail-loudly step lacks `always()` — inconsistent with its drain/backfill twins; diagnostic lost after a red checkpoint
- Evidence: board-watch.yml:122 `if: env.WATCH_RESULT == 'failed'` (implicit
  `success() &&` prepended) vs ats-drain.yml:144 and ats-backfill.yml:132
  `if: always() && env.DRAIN_RESULT == 'failed'` / `BACKFILL_RESULT`. Reachable path:
  the watch step sets WATCH_RESULT=failed and exits 0 (documented always-exit-0
  doctrine, gha_board_watch.py:49) → the `if: always()` checkpoint step runs and its
  push fails → `exit 1` → the fail-loudly step is now SKIPPED, so the `::error::`
  pointer to the job summary / alerts.log is lost (the job is still red from the
  checkpoint, but the diagnosis hint isn't emitted). The B4 lesson was applied to the
  re-trigger step (:130 `always() &&`) but not to this one.
- Suggested fix: `if: always() && env.WATCH_RESULT == 'failed'` to match the twins.

### [P3] Stale header comment: "same concurrency group so they serialize" contradicts the actual own-group design and the mirror reality
- Evidence: board-watch.yml:14-15 ("daily cadence only (06:45 UTC, after drain 06:00 +
  backfill 06:30, same concurrency group so they serialize, never overlap)") vs :38-42
  (concurrency group `board-watch`, OWN group since S7-A3 P1-3). On the mirror the
  drain/backfill crons do not exist at all (workflows excluded by build script), so
  the "after the drain + backfill crons" rationale (:32) is dead text there too.
- Suggested fix: reword to "staggered 06:45 UTC; own concurrency group since S7-A3".

### [P3] Mirror README quick-start references a nonexistent path: `cp ingest/.env.example ingest/.env`
- Evidence: build_public_mirror.sh:103 (README heredoc) instructs copying
  `ingest/.env.example`; the file lives at repo ROOT (`.env.example`, 14 lines,
  placeholder-only, identical on both sides) — no `ingest/.env.example` exists on
  either side (verified locally and in the mirror tree).
- Suggested fix: `cp .env.example ingest/.env` (or move the example into ingest/).

### [P3] Mirror hygiene strays: dev-scratch, build artifacts, and root-level research files ship in the "clean" public mirror; redaction lobotomizes the mirrored signup tooling
- Evidence (mirror tree): `ingest/data/workday/s9_title_probe.jsonl` +
  `s9_title_probe_log.jsonl` (S9 dev probes), `ingest/jobsearch.egg-info/` (7 build
  files), root-level `personal_52_gpts_2025.json` / `stealth_06_crawlee.json` /
  `indeed_blocked.png` (same content class as the excluded `research_data/`, escaped
  the exclusion by sitting at root), and `download/` (scraped third-party artifacts:
  `jobs_20260825_114340.json`, `linkedin_jobs_20260825_113917.json`, research PDFs —
  the same "foreign tokens inside" class that motivated excluding research_data/,
  build_public_mirror.sh:7). Additionally the blanket priv.email sed (:61-65)
  rewrites RUNTIME values in the mirrored signup tooling (`ALIASES` dicts in
  email_unified.py / usajobs_reregister.py now hold `"redacted@priv.email"`), making
  those scripts silently non-functional on the mirror — undocumented.
- Suggested fix: extend the rsync excludes (`s9_title_probe*`, `*.egg-info/`, the
  three root strays; decide `download/` explicitly); one README line stating signup/
  tooling is redacted-inert on the mirror.

## Verdict
P0×0 · P1×1 · P2×1 · P3×5. The workflows themselves are mechanically sound and the
public mirror is verifiably SECRET-CLEAN (full-tarball sweep, zero live tokens); the
real exposures are the credential embedded in the local git config (P1) and the
bidirectional staleness of the unscheduled mirror sync — code+data one feature wave
behind (v2.2 CSV public) while watch state runs ahead (A6r).

## What I checked and found CLEAN
- **Workflow file parity**: `board-watch.yml` and `ci.yml` byte-identical between
  archive and mirror (raw fetch + diff). All 4 local + 2 mirror YAMLs parse under
  pyyaml. The only archive→mirror workflow difference is the DELIBERATE exclusion of
  `ats-drain.yml`/`ats-backfill.yml` (build_public_mirror.sh:53-54, "port later,
  deliberately").
- **Workflow states (API)**: archive — ats-drain + ats-backfill `disabled_manually`
  (both since 2026-09-09T00:08Z, the budget-burn day; the dispatch's suspicion
  CONFIRMED on the archive), board-watch `disabled_manually` (2026-09-13,
  doctrine-correct post-org-migration), ci `active`. Mirror — board-watch `active`
  (5 runs, all success), ci `active` but never triggered (pull_request/dispatch only,
  0 runs; no-push-trigger rationale documented in the yml).
- **board-watch.yml mechanics**: cron `45 6 * * *` (matches design; today's firing
  not yet due at audit time 03:54Z); own concurrency group `board-watch` +
  `cancel-in-progress: false`; `timeout-minutes: 20` (consistent with the ≤42-min/day
  budget doctrine); re-trigger gate `always() && env.WATCH_RESULT == 'backlog'`
  matches the script's WATCH_RESULT vocabulary `complete|backlog|failed`
  (gha_board_watch.py:48-49 — the dispatch-guessed 'pending' belongs to
  drain/backfill only); checkpoint pushes via checkout-persisted GITHUB_TOKEN (no PAT
  in the workflow), author `board-watch-bot <actions@github.com>`, `[skip ci]`
  suffix, race-proof 3-attempt reset--hard/push loop, red `exit 1` on persistent
  push failure; state-rescue globs exclude config.json (S7-B2 fix intact, includes
  `*.reposts.jsonl`); INGEST_ENV materialization has a graceful warning path when the
  secret is unset (and the step ran green on the mirror → secret is set).
- **Permissions least-privilege**: board-watch/ats-drain/ats-backfill =
  `contents: write` + `actions: write` (exactly what checkpoint-push + workflow
  re-dispatch need); ci = `contents: read`.
- **WATCH_* env knobs**: the workflow sets none — all script defaults apply
  (WATCH_BUDGET_SECONDS 240, WATCH_DETAILS_MAX 40, WATCH_LEGS_MAX_PER_DAY 6,
  WATCH_LI_INDEX_PAGES 10, WATCH_TITLE_SEARCH_MAX 40, WATCH_RECORROBORATE_DAYS 2,
  WATCH_DETAIL_SLEEP 0.25, WATCH_LIST_SLEEP 0.2, WATCH_REPOST_REFETCH_MAX 5,
  WATCH_REPOST_REFETCH_SLEEP 1.5 — gha_board_watch.py:99-134). D1's
  docstring-omission note cross-referenced, not re-derived.
- **Secrets (a) tracked files**: `git grep -I -nE "ghp_…|glpat-…"` → single hit
  `tools/agent-fetch-kit/SKILL.md:131` = `glpat-your-gitlab-pat-placeholder`
  (obvious placeholder, also present on the mirror). Zero real GitHub/GitLab tokens
  in tracked files. Untracked-file sweep: same single placeholder.
- **Secrets (b) config.json**: token-free (`{label, board, company, country,
  time_type}`), blob-identical on the mirror. Does sync to the public mirror, but
  carries no webhook/Telegram credentials → NOT a P0 trigger.
- **Secrets (c) public mirror**: NO `ingest/.env`, NO `signup_artifacts/`, NO
  `research_data/`, NO `validation_results/`, NO `*.har`, NO `tracker.db` in the
  318-file tree. Full tarball sweep for ghp_/github_pat_/glpat-(live)/AKIA/xox/
  sk-/AIza/Telegram-bot patterns → 0 hits; no literal API_KEY/TOKEN/PASSWORD
  assignments with real values; `.env.example` placeholder-only and identical both
  sides; priv.email redaction complete (only domain-level mentions remain); mirror
  `.gitignore` carries the public-guard block. The PUBLIC exposure of board_watch
  state/config/CSV/reference-dump is README-DECLARED design ("ingest/data/ —
  committed operational state") and contains public job-posting data only — by
  design, not a leak (recorded because the dispatch asked to "verify NO … is
  public": the design goal was secrets-exclusion, not data-exclusion).
- **ingest/.env in the private archive**: real third-party API keys + Careerjet
  partner password + v3mail admin password, TRACKED deliberately (file header +
  DECISIONS.md D3/R4 "git is our disk" doctrine; the file itself predicts reviewers
  will flag it). Verified it does NOT reach the mirror (rsync exclude + .gitignore +
  tarball sweep all confirm). Residual single-repo blast radius noted, out of scope
  to fix.
- **Mirror runtime health**: 5/5 runs success; run #5 (2026-09-15T12:09Z, schedule)
  all steps green with fail-loudly + re-trigger correctly skipped
  (WATCH_RESULT=complete); "Materialize ingest/.env from secret" green on all runs;
  no failed steps anywhere in run history.
- **Archive git state**: 0 commits ahead of origin/main (fully pushed);
  gitlab/main fully current (see P1 for the credential that pushed it).
- **A6r cross-check**: mirror commit log re-verified — last sync `64c965d`
  (09-15T05:08:50Z), then checkpoints `dadfae1` + `299bc68` un-back-synced; the
  misleading "+107 new postings" cumulative commit message (A6r P3) reproduces on
  both new checkpoints.
