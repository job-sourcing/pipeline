# Git lineage + remote sync + public-mirror state — post-fix-wave verification (S9-H7)

Scope: push state (origin + gitlab), commit-message honesty for the fix wave
(cd12bc3..HEAD, 14 commits — 20+ numeric claims recounted from the actual
data/diffs), worklog sync gap (F2's P1 follow-up), public mirror
job-sourcing/pipeline state (tree/blob-level vs archive, data freshness,
secrets re-scan), untracked-file hygiene, and GHA run status against pre/post-fix
code. READ-ONLY; scratch in /tmp/h7-scratch. Verified at 2026-09-16T09:31–09:50Z.

## Findings

### [P1] The S9 provenance record is STILL ~97% outside pushed git — and the two worklog copies have now DIVERGED IN BOTH DIRECTIONS (F2's P1 evolved: a naive final sync would LOSE an entry)
- File:line evidence: archive `worklog.md` = 946 lines, last touched by 0ddfbb6
  ("docs: post-regen pass", pushed) — it now carries exactly ONE S9 entry,
  `Task ID: S9-H5` (lines 929-946), because the H5 agent appended IN-REPO while
  every other agent appended to the live file. The LIVE worklog
  (`/home/z/my-project/worklog.md`, 1,129 lines / 180,993 B, outside the repo,
  still uncommitted in the parent workspace repo — `git status` there shows
  `M worklog.md`, last auto-commit still 99cff45 2026-09-13) carries the S7
  tail (8 S7 entries) + **32 S9 entries**: S9-ORCH, A1-A6r, B1/B2/B2r/B3,
  C1-C4, D1-D4r, E1r/E2r/E3, F1/F2/F3r/F4, G2/G3/G8, H1r/H2/H4 — the entire
  audit + fix-wave + verification narrative (S9 block = lines 157-1,129,
  ~973 lines). It does NOT contain S9-H5.
- Why it matters: 32 of 33 S9 entries (including the explanation of 15 code/data
  commits) exist in NO archive commit and would be destroyed by one container
  recycle (DECISIONS S2's own rationale). NEW drop-risk vs F2's finding: since
  H5 lives ONLY in the archive and the other 32 live ONLY in the parent-dir
  file, the orchestrator's planned "final sync" cannot be a `cp`-over — it must
  MERGE (append live's S9 block into the archive worklog while keeping H5,
  ideally ordered). A wholesale copy silently deletes the H5 entry.
- Suggested fix (concrete): `git log --follow -- worklog.md` currently shows
  82cee75 → 0ddfbb6 only. At round close: insert the live file's S9 block
  (lines 157-EOF) after the S8 close / before or after H5 in chronological
  position, keep H5, `git add worklog.md audit/s9-audit/*.md`, commit
  "audit: S9 round close — findings + worklog", push origin AND gitlab. Then
  make the archive worklog the single append target (F2's structural fix) so
  H1r-style split-brain can't recur.

### [P2] Public mirror is 5 commits behind (2 of them CODE fixes) and ZERO watch runs have executed against post-fix code — the fix wave is live-unvalidated on the runtime that is supposed to exercise it
- Evidence: mirror HEAD = `b4613af` "mirror sync from private archive @ 4d33981"
  (2026-09-16T08:12:03Z; previous sync `e543134` @ 362ad7b 05:35:22Z). Archive
  HEAD = `165064c`. Unmirrored: e13d56a (digest), **16982ae (code: corroborate/
  board_dump P1+P2 fixes)**, 0ddfbb6 (docs+worklog), **098ab5c (code: H1r
  blocked-twins fix in corroborate.py)**, 165064c (audit reports). Blob-level:
  mirror `ingest/jobsearch/corroborate.py` = 2b4fdc33 (@4d33981) vs HEAD
  aef72b18; `scripts/board_dump.py` = 7c1e8c14 vs HEAD b6a12762. GHA: Board
  Watch workflow `active`, 5/5 runs success — but the LAST run is #5
  (schedule, 2026-09-15T12:09:32Z, head_sha `dadfae1` = **pre-fix-wave code**,
  the run D4r/A6r already documented). Today's 06:45Z cron had NOT fired as of
  09:50Z (historical schedule delay is 5-6.5h — runs #3/#5 fired 13:22Z/12:09Z —
  so it may still be pending, but if it never fires it is the first missed day).
- Why it matters: the 852bb5f watch fixes (backlog recovery fetching REAL urls,
  first_seen preservation, C5 pause/hits-iteration/policy-symmetry) have never
  run in production; the mirror README's quick-start would execute code missing
  the H-wave hardening. The dispatch's "does its log show the new behaviors"
  is answered: there is NO log yet to show them.
- Suggested fix: one more mirror sync after round close (the 5 commits include
  code); watch today's delayed run (or dispatch one) and confirm the log shows
  the new C5/backlog lines; schedule the sync (A6r/D4r's still-open ask).

### [P3] gitlab backup is 1 commit behind AND a 2-commit feature branch exists only on origin — "zero unique commits outside origin-main ∪ gitlab-main" no longer holds
- Evidence: `git ls-remote gitlab refs/heads/main` = **098ab5c** (first attempt,
  no WAF flake this time; gitlab carries only refs/heads/main) vs local/origin
  main = **165064c** (committed 09:29:05Z, ~2 min before my check — origin was
  pushed, gitlab was not). Additionally origin now has branch
  `wave-r-corpus-export` = 51ea276 (09:09:51Z) + 1a116cb (08:51:03Z), forked
  from 9ed96cb — a JSONL corpus-export feature + 1,108-posting corpus data,
  NOT merged to main and NOT on gitlab.
- Why it matters: transient for main (a routine push closes it), but if the
  round closed right now the gitlab backup would lack the Wave-H reports
  commit; the wave-r branch is durable on origin yet invisible to the backup
  remote and to the mirror — it needs a merge-or-record decision before round
  close (its corpus data predates 4d33981's regen, forked at 9ed96cb, so it
  will need rework or rebase onto the unified-composition regen anyway).
- Suggested fix: push main to gitlab at round close; either merge wave-r or
  note it in HANDOFF as open work; consider pushing branches to gitlab too.

### [P3] `ingest/.coverage` (untracked test artifact) LEAKED to the public mirror — F2's open .gitignore P3 now has a public-exposure dimension
- Evidence: mirror tree (373 entries) contains `ingest/.coverage`, blob
  byte-identical (md5 82b4e440…) to the local untracked file (143,360 B, mtime
  2026-09-16 03:12 — predates the 08:12Z sync). It is the ONLY mirror file not
  present in archive@4d33981's tree: the sync's rsync copies the WORKING TREE,
  so untracked files that aren't in the exclude list ship publicly. Locally,
  `.gitignore` still has no `.coverage` rule (F2's P3 unchanged) and
  `git status --short` shows exactly `?? ingest/.coverage` (plus, after this
  audit, the expected untracked H7 findings file).
- Why it matters: no secrets (it is a coverage SQLite DB of file paths), but a
  disposable build artifact is now in public git history forever, and the same
  rsync hole would ship ANY future untracked file (e.g. a scratch dump with
  pasted tokens) — the mirror's secret cleanliness currently depends on
  discipline, not mechanism.
- Suggested fix: add `.coverage` + `.coverage.*` to .gitignore AND to
  build_public_mirror.sh's rsync excludes (or make the build export a clean
  `git archive` of HEAD instead of rsyncing the working tree — that also fixes
  the class); `git rm --cached` nothing needed (never tracked); optionally
  strip it from mirror history on the next sync.

### [P3] Fix-wave commit-message honesty: 2 imprecisions in 4d33981, everything else EXACT (20+ claims recounted)
- Evidence (verified EXACT against the working tree == 4d33981's output, the
  CSV/state files are untouched since): 1,406×44 CSV; matched 1,050 (74.7%);
  no_match 356 / not_checked 0; reqId 722 / title 328 / multiset 0; li_index
  1,502; title_search 852 rows ALL terminal (516 hit_new + 33 hit_indexed +
  303 no_card); re-probe diff vs 826ff35 = exactly 62 new reqIds = 26 hit_new +
  21 hit_indexed + 15 no_card + 0 blocked; 0 duplicate linkedinUrls (pre-fix
  recount: exactly 50); 0 foreign-jr title rows (pre-fix via signals: exactly
  54); 0 unprobed no_match; crossSourceRepostEvidence 125 = 81 reqId + 44
  title, all on matched; applicantCensored 456 true / 950 false; firstSeenDate
  1,406; lastResetDate 10; "+37 signals" (1,465→1,502). 362ad7b: 37 repost
  events + state 1,406 ✓✓. 826ff35: "31/790" ✓ (exactly 31 state-suffixed
  remote forms — 'US, CA, Remote'×20 + 8 others; the 4 plain 'US, Remote'
  correctly excluded). 098ab5c: "+1 pin" ✓ (1 test added) and **"1117 passed"
  reproduced by running the suite: 1117 passed / 21 deselected in 48.51s**.
  The two imprecisions, both in 4d33981's body: (a) "0 verbatim predicate
  failures (was 115)" — the CURRENT 0 is exact (328/328 pass under the shipped
  `verbatim_match`), but the pre-fix recount under the same predicate is
  **109**, not 115 (the 115 is Wave-A's F1-metric number; F1-fails = 109,
  seniority-fails = 0); (b) "21 hit_indexed — the status's FIRST production
  emission" — defensible (no committed pre-81a9757 code could emit hit_indexed;
  grep of a7c5aea shows no writer), but the a7c5aea state already contained 12
  hit_indexed rows written by code that exists in NO commit — a small
  orphan-write wrinkle in an otherwise fully traceable lineage.
- Why it matters: message-as-provenance for the load-bearing regen commit is
  now 2-for-2 waves with minor numeric drift; both imprecisions are in
  "was X" context numbers, not in the operative current-state claims.
- Suggested fix: none required for correctness (current-state claims all
  exact); optionally note the 109-vs-115 metric difference in the spec doc;
  keep the "claim only what this commit's diff shows" rule.

## Verdict
P1×1, P2×1, P3×3. The fix wave's DATA and CODE are exactly where they claim to
be — every operative numeric claim recounted from the artifacts is exact, the
suite reproduces "1117 passed", origin is 0/0, and the public mirror ships the
honest v2.4 regen blob-identical to the sync point with zero secrets and
audit/ correctly absent. The residual risk is concentrated in the round's OWN
bookkeeping: the worklog split-brain (P1, with a new merge-don't-copy hazard),
the mirror's code lag + zero post-fix runtime validation, and one untracked
artifact that escaped to public git.

## What I checked and found CLEAN
- **Push state (origin)**: `git fetch origin` → `origin/main..main` = 0 and
  `main..origin/main` = 0; HEAD = origin/main = **165064c** (fetched one new
  ref: `wave-r-corpus-export`, see P3).
- **gitlab**: `ls-remote` succeeded on attempt 1 (no WAF flake observed this
  round); only ref = refs/heads/main @ 098ab5c (gap = 1 commit, P3 above).
- **Commit-message honesty (14-commit fix wave)**: 20+ numeric claims recounted
  (list in the P3 finding) — all EXACT except the two "was X" imprecisions.
  Pre-fix baselines re-derived independently: 50 dup URLs / 54 foreign-jr
  title rows / 1,095 matched at 826ff35 — matching the claims' "was" numbers.
- **Test suite**: full run = 1117 passed / 21 deselected (48.51s) — 4d33981's
  "1109 passed" → 098ab5c's "1117 passed" arithmetic consistent (+4 tests in
  4d33981, +1 pin 098ab5c, +2 in 16982ae, 0ddfbb6 docs-only).
- **Mirror sync point integrity**: blob-SHA diff mirror vs archive@4d33981 —
  319 shared files, **308 identical**, 11 differing = exactly D4r's known
  redaction-only set (.gitignore, README.md, SOURCE_AUDIT.md, signup/* ×7,
  usajobs_reregister.py). board_dump.py / gha_board_watch.py / corroborate.py
  / CSV / reposts / li_index / title_search all blob-identical to the sync
  point (CSV identical to HEAD too — unchanged since 4d33981).
- **Mirror data freshness (recounted from the downloaded tarball)**: CSV
  1,406×44, matched 1,050 (74.7%) / no_match 356, reqId 722 / title 328,
  0 dup URLs, cse 125 = 81+44, applicantCensored 456/950 — the PUBLIC mirror
  ships the honest post-fix regen (D4r's "v2.2, 41 columns public" P2 is
  RESOLVED). reposts.jsonl 37 events, title_search 852, li_index 1,502.
- **Watch-state bidirectional drift (A6r P2 / D4r P2)**: RESOLVED as of
  b4613af — the 362ad7b back-sync (37 events / state 1,406) reached the mirror
  and no run has fired since, so mirror board_watch state == archive,
  blob-identical, for the first time since the org migration.
- **audit/ exclusion**: 0 of 373 mirror tree entries under audit/ — excluded
  by design, confirmed. `worklog.md` also absent from the mirror (the P1 gap
  does not leak publicly). `ingest/.env` absent.
- **Secrets re-scan (full mirror tarball, 9.77 MB)**: ghp_ / github_pat_ /
  glpat- / AKIA / xox- / sk- / AIza patterns → single hit =
  `tools/agent-fetch-kit/SKILL.md:131` `glpat-your-gitlab-pat-placeholder`
  (the known obvious placeholder, D4r-documented). No real tokens.
- **GHA workflow health (mirror)**: Board Watch `active`, CI `active`; 5/5
  runs success, no failed steps in history; ci.yml never triggered
  (pull_request/dispatch only, by design). Workflow files blob-identical to
  the archive (none of the 5 unmirrored commits touch .github/).
- **Untracked/hygiene**: `git status --short` = only `?? ingest/.coverage`
  (the 30 audit/s9-audit findings files are ALL committed+pushed now — 19
  untracked at F2's time, 0 today; my H7 file adds one expected untracked).
  No stash, no new tracked build junk. (`.gitignore` `.coverage` gap and the
  `/tmp/s8e1/wt` prunable worktree — both F2 P3s — still open, unchanged.)
