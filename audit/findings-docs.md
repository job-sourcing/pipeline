# Documentation Consistency Audit — findings-docs.md

**Repo:** `job-sourcing-research` @ `3c88ba9` (main, clean) · **Date:** 2026-09-08
**Scope:** cross-check PLAN.md, HANDOFF.md, README.md, .agents/SKILL.md, DECISIONS.md,
ingest/DECISIONS.md, ingest/SOURCE_AUDIT.md, worklog.md (latest entries),
job_sourcing_methodology.md (status sections only), CONSOLIDATION.md + archive/
against each other and the repo's actual state. READ-ONLY audit — no repo files modified.

**Verification methods used:** full reads of all in-scope docs; ripgrep sweeps for every
ground-truth number (24/22 · 712/21 · 15,872 · 9,694 · 264,781 · 6,164 · 14 · 12,88x ·
schema vN · PR #3); existence checks on every backticked path in HANDOFF/PLAN/README/
CONSOLIDATION; code-level confirmation (REGISTRY=24, DEFAULT_SOURCES=22,
SCHEMA_VERSION=5); live SQLite read of `ingest/data/ats_directory.db`
(dead=6164, error=14, live=9694, Σjobs=264,781 → total 15,872) and the committed
snapshot; `git remote -v` (origin GitHub + gitlab confirmed); commit-existence checks
(47325f2, 1bd23bb, d0ac7de, cfa60fb, 37803b3, 5bbcbd9, e60ba8e, 7c596ce, a04803c — all
present).

---

## Summary counts

| Class | Count |
|---|---|
| MISLEADING | 1 |
| BROKEN-REF | 2 |
| STALE | 10 (5 significant, 5 trivial) |

**Bottom line:** the core numbers are in excellent shape — 24/22, 712+21, 15,872/9,694/
264,781/6,164/14, schema v5, PR#3-merged-at-47325f2 are IDENTICAL across all current
docs and match the code/DB exactly. The one genuinely misleading item is a stale
"drain still running" cell in PLAN §3. Two workspace-absolute paths baked into committed
docs no longer resolve. Everything else is cosmetic drift.

---

## MISLEADING

### M1 — PLAN.md §3, line 75 (Sprint-1 verdict row): drain said to be "still running"
- **Says:** "✅ DONE & EXCEEDED — 24 sources live (was 19); directory at 3,962+ live
  boards **(drain still running)**."
- **Reality:** drain COMPLETE 2026-08-30 11:07 UTC — 15,872/15,872 probed →
  **9,694 live boards / 264,781 jobs** / 6,164 dead / 14 error (confirmed in the live
  committed DB). PLAN §2 and Phase D1 (§4, lines 110–112) in the SAME FILE say COMPLETE,
  as do HANDOFF, README, and worklog S5 addendum 2.
- **Should say:** "directory at 9,694 live boards (drain COMPLETE 2026-08-30)".
- **Why it matters:** the §3 reconciliation table reads as a *current* verdict table (it
  is not marked as a point-in-time snapshot); a fresh session skimming it top-down after
  PLAN §2 could believe the drain is in flight and waste a cycle checking/resuming it,
  or distrust the committed snapshot. It is also a direct internal contradiction
  (§3 vs §2/§4 D1) inside the single source of truth for "where we are."

---

## BROKEN-REF

### B1 — .agents/SKILL.md §A4, line 147: `/home/z/my-project/worklog.md`
- **Says:** "Subagents don't inherit conversation context or skills — pass
  self-contained prompts; check `/home/z/my-project/worklog.md` protocol."
- **Reality:** that path does not exist in the workspace (checked
  2026-09-08). The subagent protocol pointer is dangling.
- **Fix:** point at a repo-committed location (or delete the clause). The workspace-level
  file was presumably a sandbox-local artifact that did not survive.

### B2 — ingest/SOURCE_AUDIT.md §6, line 180: `/home/z/my-project/upload/SKILL-email-svc-consumer.md`
- **Says:** "The ImprovMX consumer skill at /home/z/my-project/upload/SKILL-email-svc-consumer.md
  only exposes metadata (subject + sender), not bodies."
- **Reality:** path does not exist. The substantive claim (v3-mail admin API = the
  body-access layer) is unaffected and still true.
- **Fix:** drop the dead path or replace with a repo-relative description.

---

## STALE — significant

### S1 — "12,886 tenant slugs" vs actual file containing 12,884
- **Where:** PLAN.md §4 Phase S5-2 (lines 141–142: "12,886 tenant slugs already in
  `ingest/data/ats_seed/workday_companies.json`") and .agents/SKILL.md §14 Workday
  (lines 928–929: "12,886 tenant slugs already sit in …").
- **Reality:** the file contains **12,884** unique `tenant|instance|site` entries —
  verified live AND at its import commit `1bd23bb` (never changed since). Worklog's
  Step-E entry (line 531) also records "workday **12,884** tenant|instance".
  (Note: the audit brief's ground-truth list also said 12,886; that figure appears to
  be sourced from PLAN/SKILL rather than the file.)
- **Should say:** 12,884 (or re-audit the seed if 12,886 is authoritative upstream —
  then the file is missing 2 slugs). Off-by-2, no decision changes ("~12.9k" in worklog
  line 741 remains right either way).

### S2 — job_sourcing_methodology.md §9 / §0 status annotations are superseded but present-tense
- **Where / says:**
  - §9 Sprint-1 "STATUS UPDATE 2026-08-27" block (lines 878–883): "jobsearch package
    (19 registered sources, 435 passing tests…)" and "Remaining Sprint-1 work: the
    slug→ATS directory, the WTTJ-Algolia + Personio + Ashby-HTML adapters …, and the
    ZenRows re-validation."
  - §9 line 888: "JSONL export not yet present" and "T2's DNS-pacing/Retry-After/
    max_pages primitives are NOT yet ported".
  - §0 consolidation banner (lines 24–25): "19 source adapters, 435 tests".
- **Reality:** all of those "remaining" items are done or moot — WTTJ/Ashby/Personio
  built+verified 2026-08-27 (SOURCE_AUDIT §7/§8); directory drained 2026-08-30;
  ZenRows credits exhausted 2026-08-29; current package = 24 registered / 712 tests /
  `--jsonl` live; ops primitives ported (test_ops_primitives.py, R4 session).
- **Classification rationale:** STALE rather than MISLEADING because the doc is
  explicitly declared a static spec and every other artifact (PLAN header, DECISIONS S13,
  HANDOFF doc-map) routes status-reading to PLAN §4 — but if a session jumps straight
  into §9 it would conclude the directory and three adapters don't exist yet.
- **Fix:** one-line stamp on the §9 block ("superseded — see PLAN.md §3/§4; directory
  drained 2026-08-30") would neutralize it.

### S3 — No session record for the 2026-09-08 work (test time-bomb fix + GitLab remote)
- **Where:** worklog.md (latest entry = S5, 2026-08-30), PLAN.md "Last updated: 2026-08-30",
  HANDOFF state one-liner (2026-08-30).
- **Reality:** HEAD `3c88ba9` (2026-09-08) rewrote the two Jooble/Careerjet date_filter
  time-bomb fixtures (tests now compute rolling 'recent' dates) — no worklog entry, no
  PLAN/HANDOFF refresh, per `git show --stat` (only ingest/tests/test_sources_freekey_ext.py
  touched). A GitLab second remote was also added (verified via `git remote -v`) and is
  documented nowhere; HANDOFF §2 still bootstraps from GitHub only (still correct, but
  the mirror is invisible to a fresh session).
- **Why flagged:** SKILL §A7/S13 protocol requires a worklog append + artifact refresh
  every session. No *numbers* contradict (712/21 still correct), so this is a protocol/
  completeness gap, not misinformation. A fresh session reading worklog bottom-up will
  not know the two date-filter tests were made date-robust or that a GitLab mirror exists.

### S4 — ingest/SOURCE_AUDIT.md pointers to the pre-rewrite HANDOFF sections
- **Where / says:**
  - Header (lines 6–8): "…complements … `../HANDOFF.md` (**verified/unverified source
    lists from the validation sessions**)".
  - §7 preamble (line 195): "…the validation-session findings in `../HANDOFF.md` §3."
  - §7 tail (line 213): "The strategy layer for *which sources to add next* is
    `../job_sourcing_methodology.md` §9 (Sprint 1) and `../HANDOFF.md` §4."
- **Reality:** the S5 rewrite (2026-08-30) changed HANDOFF §3 into the fresh-sandbox
  recovery checklist and §4 into environment facts; the validation-session source lists
  and next-steps content now live in worklog history / PLAN §4 / this file's own §7–§8.
  The pointers resolve to sections that no longer contain the promised content.
- **Fix:** re-point to worklog (validation sessions) and PLAN §4 (what's next).

### S5 — PLAN.md §5 (line 184): verdicts pointer "From methodology §6.8 + HANDOFF §4"
- **Says:** the parked/do-not-re-litigate list is sourced from "methodology §6.8 +
  HANDOFF §4".
- **Reality:** current HANDOFF §4 (env facts) carries only some of those verdicts
  (JSearch benchmark-only, ZenRows exhausted, Careerjet notes); Otta/Glassdoor-direct/
  SeleniumBase/VPN/LinkedIn-authed verdicts live in methodology §6.8 and DECISIONS.md
  (S4/S5) — and in PLAN §5 itself.
- **Fix:** "From methodology §6.8 + DECISIONS.md (S4/S5)".

---

## STALE — trivial (cosmetic drift; listed for completeness)

### T1 — Coverage-estimate drift
PLAN.md §2 says "~75–80% of accessible US tech postings"; ingest/SOURCE_AUDIT.md
§1/§3/§5 (dated 2026-08-26/27 prose) say "~70-75%". Both are explicitly unmeasured
estimates pending Phase Q1 (`--measure-coverage` confirmed NOT built — no flag in cli.py,
consistent with PLAN). No reader harm; harmonize when Q1 lands.

### T2 — Safety-cron no-op duration
PLAN.md line 115, HANDOFF.md line 107, ats-drain.yml comment line 15 all say "no-ops in
~40 s"; observed runs (2026-09-07 and earlier) no-op in ~0.2 min (~12 s). Same message
("fast no-op"), different number.

### T3 — Dated file/dir counts in CONSOLIDATION.md (and README's "~700 files")
CONSOLIDATION.md (dated 2026-08-27 record, by design): "`validation_results/` (16 files,
8 subdirs)" — currently 7 subdirs; "git ls-files 569 → 692" — now 755 tracked; "19-source
package / 435 tests / 699-L SKILL" snapshots. All explicitly consolidation-time records —
acceptable history. README's "~700 files" (755 actual) is within rounding.

### T4 — HANDOFF.md §2 line 42 bootstrap expectation comment
"# expect: PR#3 merge + drain infra on top" — HEAD is now 3c88ba9 (test fix) on top of
a04803c/e60ba8e (drain-complete docs/checkpoint). The general expectation (main carries
PR#3 merge + drain infra) still holds; the literal "-3" output differs.

### T5 — "schema v2" mentions in dated prose
PLAN.md §3 Sprint-2 row "(Step D + schema v2)" and SOURCE_AUDIT.md §8 item 5 ("per-job
trust scores persist on jobs (schema v2)") describe the schema version *at the time
those features landed*; current storage is v5 (README/PLAN/HANDOFF/current code all say
v5). Historical phrasing, not a current claim.

---

## Verified clean (no findings)

1. **Core numbers identical everywhere:** 24 registered / 22 default (PLAN §2, HANDOFF
   one-liner + §2, README, SKILL-adjacent claims, SOURCE_AUDIT §1/§7/§8, worklog-latest)
   — confirmed against `jobsearch/sources/__init__.py` (REGISTRY 24 entries,
   DEFAULT_SOURCES 22, lists match PLAN §2 name-for-name). 712 passed / 21 deselected
   (HANDOFF §2 twice, PLAN §2, README twice, DECISIONS S10) — matches ground truth;
   all other test counts (435/444/468/480/515/532/553/556) appear only in dated
   worklog/CONSOLIDATION history, which is legitimate.
2. **Drain numbers:** 15,872 / 9,694 / 264,781 / 6,164 / 14 identical in PLAN §2+§4,
   HANDOFF one-liner + §3, worklog S5 addendum 2 — and byte-identical to the live
   committed DB and snapshot (`SELECT status, COUNT(*)` → dead 6164 / error 14 /
   live 9694; Σjob_count(live) = 264,781; total 15,872). "Drain COMPLETE" claims in
   PLAN/HANDOFF/README/worklog match ground truth; the only "running" wording is M1
   (PLAN §3) and inside superseded worklog history (S5 main entry line 718, corrected
   by its own addendum 2 later in the same entry — latest entries do NOT contradict).
3. **PR #3:** every reference says merged at `47325f2` (PLAN §2, HANDOFF ×3, README,
   DECISIONS S10, worklog S4). No "PR #3 open" claims anywhere. Commit exists on main.
4. **Schema:** v5 in README + PLAN; `storage.py` `SCHEMA_VERSION = 5`. DEVELOPMENT.md
   migration prose is v4/v5-consistent. No doc claims a different *current* schema.
5. **HANDOFF §2 bootstrap commands all match the repo:** clone URL = origin
   (github.com/strbtwc/job-sourcing-research); `pip install -e ".[dev,jobspy]"` — extras
   exist in pyproject; `bash bootstrap.sh` exists; `search-jobs` console script wired;
   `curl_cffi` (wttj.py, wellfound.py) + `playwright-stealth` (signup lib) genuinely
   required; `python3 -m pytest -q` expectation = 712/21 = ground truth; opt-in
   `--sources ZipRecruiter` note matches the exhausted-ZenRows state.
6. **HANDOFF §4 env-facts paths all exist** (15_ip_submit.py, usajobs_reregister.py,
   06_register_firecrawl.py, job_sourcer.py, signup/lib/v3mail.py, ats-drain.yml,
   gha_drain.py, ats_prober_daemon.py, ats_directory.db + snapshot, seeds, scheduler
   knobs match scripts/search_scheduler.py incl. `min 30`). The one absent path —
   `ingest/data/signup_artifacts/careerjet/state.json` — is *declared gitignored by the
   doc itself*, which correctly points to the durable copy (CAREERJET_PARTNER_EMAIL/
   PASSWORD verified present in ingest/.env). Self-consistent; not a finding.
7. **Doc maps resolve:** HANDOFF doc-map (8 docs), README quick-nav (all targets),
   SKILL §A1/§A2 artifact table (8 artifacts) — every file exists and every section
   reference resolves: SKILL Part A §A1–§A7 ✓, Part B §0–§14 ✓ (matches the S5
   restructure), methodology §1/§3/§4.3/§6.5 (Objectives A/B at lines 633/638)/§6.8/§9 ✓,
   SOURCE_AUDIT §3/§7/§8 ✓, worklog "R4 section" ✓, DECISIONS S1–S13 / ingest
   D1–D13 ✓, ingest/DECISIONS_REVIEW.md ✓.
8. **CONSOLIDATION.md + archive/ structure:** all "moved here" paths exist under ingest/
   (jobsearch modules incl. prompts/score_jobs.md, llm/ + vendored SDK, signup lib,
   docs/DEVELOPMENT.md, pyproject/package.json/bootstrap.sh/LICENSE, SOURCE_AUDIT,
   DECISIONS(+_REVIEW)); all "stayed in T1" absences are by design; archive/
   track1-experiments has exactly the 6 advertised summaries; scripts/validators has
   exactly the 8 advertised scripts; research_data summaries referenced by SKILL §13
   all exist.
9. **job_sourcing_methodology.md §6.6/§6.7:** both are *T2-status* tables (column header
   "T2 status") describing the career-ops reference repo — not claims about this
   pipeline — so they do not mislead; the sector-inference "GAP" row is about T2's
   zero-LLM stance, while this repo's LLM sector pass is separately documented live
   (DECISIONS S7, PLAN §2). Consistent with the static-spec designation.
10. **GitLab second remote:** confirmed present (`git remote -v` shows origin + gitlab).
    (Its absence from docs is covered by S3.)

---

## Suggested next actions (priority order)

1. Fix PLAN §3 Sprint-1 row (M1) — one-line edit; it's the only finding that can point
   a fresh session at a "running" drain.
2. Add a supersession stamp to methodology §9's STATUS UPDATE block (S2).
3. Correct 12,886 → 12,884 in PLAN §4 and SKILL §14 (S1) — after confirming which
   number is authoritative.
4. Re-point the four stale HANDOFF §3/§4 references in SOURCE_AUDIT (S4) and PLAN §5 (S5).
5. On the next session close: append the missing worklog entry for 2026-09-08
   (time-bomb fixture fix, GitLab mirror) per SKILL §A7 (S3), and note the GitLab
   remote in HANDOFF §1/§4.
6. Drop or re-anchor the two dead workspace-absolute paths (B1, B2).
7. Optional cosmetics: T1–T5.
