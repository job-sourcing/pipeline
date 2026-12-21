# C1 — board_dump.py list + details phases (incl. --refetch-similar)

Scope: `phase_list` (B2 pagination, slug handling, list_complete honesty, the
"+93/−82" board-diff accounting), `phase_details` (3-strike, done semantics,
checkpoint mechanics), the `--refetch-similar` path (predicate, selection,
batching, the A5 failed-refetch shadow), details.jsonl/done-state consistency,
`fetched_at` absence, checkpoint atomicity (B7), and test pinning. Verified
against HEAD 29e0f47 code + the live `ingest/data/workday/` artifacts, with
four read-only simulations of the real module in /tmp (refetch failure
timeline end-to-end through finish; zombie payload; batch starvation;
torn-write glue). Builds on Wave-A A2-details-phase (not re-derived where
confirmed; every A2 finding in my scope was re-verified at HEAD).

**Premise correction for the record (task briefing):** there is NO
`{out}.details.done.json` — not in the data dir, not written by any code
(grep: zero hits outside audit prose). The "per-row checkpoint" IS
details.jsonl itself: every consumer (`phase_details` board_dump.py:334-336,
`phase_title_search` :580-582, `phase_finish` :970-972) rebuilds a
`{reqId: record}` dict in file order → **last-wins**. All shadowing mechanics
below follow from that.

## Findings

### [P1] A transient failure during --refetch-similar permanently downgrades a settled row: error record last-wins-shadows the good record at finish, and after 3 total failed runs the row is frozen out of recovery entirely (A2 P1 confirmed at HEAD + freeze aggravation)
- Evidence: `board_dump.py:392-395` — on `payload is None` the phase appends
  a bare `{"reqId", "error": "detail_unreachable", "attempts": prev+1}` even
  when `done[reqId]` was a fully settled record (the refetch target). All
  consumers load last-wins (`:334-336`, `:580-582`, `:970-972`), so the error
  record becomes the effective one. **Reproduced with the real module**
  (/tmp/c1-sim/sim.py), exact timeline:
  - T0: JR1 settled `{reqId, info(desc/startDate/locations), hiringOrg,
    similarJobsCount: 3}` (count-only-era record).
  - T1: `--refetch-similar` run, fetch fails → appends `{reqId, error:
    detail_unreachable, attempts: 1}`. Phase exits **rc 0** and prints
    **"ALL 1 rows enriched"** (see P2-1) — the failure is invisible.
  - T2: `--phase finish` (the documented S8-F flow, flag help `:1218-1221`)
    → CSV row: `detailError=detail_unreachable`, description/descriptionLength
    empty, `similarJobsCount` 3→0 (`_derive_csv_row` `det.get(
    "similarJobsCount") or 0`, `:913`), startDate/hiringOrg/locations empty;
    report.txt shows `descriptions present: 0` (the one honest channel).
  - T3: operator re-runs plain `--phase details` twice during the outage
    (the 2-min-kill retry doctrine) → attempts 2, then 3 → `three_strikes`
    (`:340-343`) → row excluded from `todo` forever.
  - T4: outage over, detail works again — even `--refetch-similar` prints
    "0 to fetch": the row is neither `settled` (so not `stale`) nor in
    `todo` (3-strike). **No recovery without manual file surgery** — the
    good T0 record survives on disk but is unreachable by any consumer.
- Why it matters: 1,300 refetches ran this exact surface on 2026-09-15
  (0 error records — it didn't fire); one 429 in that run would have shipped
  a silently blanked row in the deliverable CSV. A2 rated the shadow "P1,
  self-heals if the operator re-runs plain details before finish" — the
  heal window is actually only 2 re-runs wide, then the downgrade is
  PERMANENT (A2's separate 3-strike P2 closing on top of the shadow).
- Fix: in the error branch, when `done[reqId]` already has `info`, do not
  append a bare error record — carry the previous `info`/`hiringOrg`/
  `similarJobsCount` forward with a `refetchError` marker (or skip + count
  "refetch failed, old retained"). Independently: never let 3-strike freeze
  a row whose on-disk history contains a settled record (see P2-2).

### [P2] Details phase exits rc 0 with "ALL N rows enriched" after a batch that produced only error records — the P1 failure mode ships unnoticed
- Evidence: `board_dump.py:401-406` — `remaining = len(todo) - len(batch)`;
  `return 0` unconditionally (rc≠0 only for the no-list-file case, `:330-332`,
  `:547-551`). Reproduced in sim T1: batch of 1, the one row failed, output
  ends "[details] ALL 1 rows enriched". Compare `phase_list`, which returns 1
  on an incomplete listing (`:317-320`) — the details phase has no equivalent
  "this batch went red" signal; the only honest number is the start-of-run
  "N error rows" line from the PREVIOUS run's failures.
- Why it matters: the operator's decision point (proceed to finish or retry)
  is exactly here; a green rc + "ALL enriched" after a 429-walled batch
  directly enables the P1 shadow. Also misleads on plain runs (100%-error
  batch reads as success).
- Fix: track `n_err` in the batch; print "[details] batch done — N error
  rows (re-run)" and `return 1` when `n_err == len(batch)` (or when n_err>0
  and no rows remain), mirroring phase_list's incomplete rc.

### [P2] 3-strike cap is permanent, reqId-keyed only, no override — and a single rate-limit window freezes the WHOLE batch simultaneously (A2 P2 confirmed open at HEAD, aggravated)
- Evidence: `board_dump.py:340-344` (strike set keyed on reqId alone),
  `:394-395` (error record stores no externalPath, no error class;
  `workday.detail_payload` collapses 429/5xx/DNS/404 into one
  `detail_unreachable`, workday.py:206-219). No CLI flag resets attempts
  (argparse `:1199-1246`). No circuit breaker in phase_details (unlike
  titlesearch's TITLE_SEARCH_BREAKER) — one 429-walled run appends up to
  `--details-batch` (150) error records, each attempts=1; the operator's
  documented re-run habit means 3 runs ≈ 3 strikes → **mass freeze of every
  in-flight row at once** (up to 450 rows), all shipping detailError with no
  recovery path. A board-side rename (same reqId, new externalPath — the S8-C
  repost scenario) is never revisited after 3 strikes.
- Currently latent: 0 error records in the live file (re-verified).
- Fix (from A2, endorsed): record externalPath + HTTP class on the error
  record; key strikes on (reqId, externalPath) or reset on slug change; add
  `--retry-errors`; treat 404/410 as terminal-gone vs 429/5xx time-based.
  Minimum for this round: a breaker (stop the batch after K consecutive
  failures) so one outage costs one attempt, not one per row.

### [P2] A 200-OK payload without jobPostingInfo produces an `info: {}` zombie: never settled, never error-counted, re-fetched every run forever (A2 P2 re-confirmed at HEAD)
- Evidence: `board_dump.py:377-379` (`payload.get("jobPostingInfo") or {}` —
  absent/null conflated with empty), `:339` (settled requires truthy info),
  `:340-342` (strike requires error key — the zombie has none). Re-simulated:
  3 runs → 3 appended `{"reqId", "info": {}, "hiringOrg": "X",
  "similarJobsCount": 0, "similarJobs": []}` records, phase prints "0 error
  rows" each time, row re-enters todo every run. CSV consequence:
  `detailError=""` (so the S7-A1 F1 honest-unknown branch at `:848` does NOT
  fire) while all detail-derived columns are empty.
- Fix: treat missing/non-dict jobPostingInfo as a failure — `error:
  "detail_malformed"` with attempts, or store `info: null` and branch on
  isinstance at load time.

### [P2] Detail records carry NO timestamp of any kind — staleness/vintage auditing is git-archaeology-only (A5 observability gap, verified and classified)
- Evidence: full census of the 2,766 live records: top-level keys are exactly
  `{reqId, info, hiringOrg, similarJobsCount[, similarJobs][, error,
  attempts]}` — zero time-ish fields; `info` sub-keys are board data
  (postedOn is a relative label, startDate/endDate are posting facts, not
  fetch times). `.list.status` has no timestamp either; the only machine
  timestamps in the dump ecosystem are facets.json `capturedAt`
  (2026-09-15T04:50:03), signals `fetched_at`, and the li_index/title_search
  metas. Consequences already paid this round: A1/A3 could only audit the 90
  startDate-drift rows by diffing git blobs; the P1 shadow is undatable from
  data alone; the refetch predicate is key-presence, so it cannot
  time-bound staleness — and if Workday ever stops returning `similarJobs`,
  every `--refetch-similar` run re-fetches all 1,406 rows forever (successes
  never trip the 3-strike) with no signal.
- Severity: P2, not P3 — it is the enabling condition for silent
  mixed-vintage shipping (A3's P3 is the symptom; this is the mechanism),
  and two independent auditors needed git forensics for questions the data
  should answer. Classification honest caveat: git-is-the-disk does bound
  vintages at commit granularity; mid-session vintages (like the 90-row
  drift between 79d1f27 and e779756 finishes) remain invisible.
- Fix: `rec["fetched_at"] = datetime.now().isoformat()` in both branches of
  phase_details (mirrors the signals contract; corroboratedOn already
  threads through finish); add `"at"` to .list.status. One line + a test pin.

### [P2] B7 torn-write append hazard STILL OPEN at HEAD — demonstrated glue-cascade swallows the post-crash run's first good record (known deferred since S7)
- Evidence: all JSONL checkpoints are append + `flush()` only —
  `board_dump.py:396-397` (details per-record), `:513-515` (signals
  on_record), `:676-678` (titlesearch state + index), `:783-789` (tagfacets)
  — no fsync, no pre-append tail check. `_load_jsonl` (`:219-231`) tolerates
  a corrupt line read-side only. Simulated: a torn tail (crash mid-line, no
  `\n`) + the next run's append GLUE into one line → **both** the torn
  record and the freshly-fetched-and-flushed record are skipped at load
  ("[warn] skipping corrupt line"); the good record's fetch is wasted and
  the corrupt line persists forever. This is exactly S7's B7
  (findings-stack-quality.md §B B7, originally wave-1 L; explicitly deferred
  "next wave" in S7-F1's stage summary) — still unfixed, and phase_details
  is the highest-frequency append surface in the repo (2,766 lines to date).
- Fix (as B7 proposed): one pre-append guard helper — open `r+b`, check the
  last byte, truncate a trailing partial line (or append a `"\n"` guard) —
  used by every append site. Note the `.tmp` files from `_atomic_write_text`
  also still lack a gitignore entry (B8, unchanged).

### [P2] --refetch-similar still ships with ZERO test coverage (A2 P2 confirmed at HEAD)
- Evidence: `ingest/tests/test_board_dump.py:457-461` — `_det_args` defaults
  `refetch_similar: False`; grep over the file: no test ever passes True
  (only `:459` and `:560`, both False). Unpinned behaviors: the
  list-presence staleness predicate (`:351-355`), todo-before-stale batch
  composition (`:355`, `:366`), idempotence of repeat runs, the P1 shadow +
  freeze timeline, the zombie interaction. The pinned neighbors
  (TestPhaseDetailsResume 3-strike/settled, TestSimilarJobsCapture trim/
  bound) all pass at HEAD (10/10 re-run green) but none exercises the flag.
- Fix: port the resume harness to a `TestRefetchSimilar` class — (1) stale
  selection keyed on similarJobs-key presence; (2) success replaces
  last-wins; (3) failure appends the error record (pin the P1 behavior or
  its fix); (4) second run is a no-op; (5) todo+stale mixing order and the
  shared `--details-batch` bound.

### [P3] Board-diff accounting: a7c5aea's "+93/−82" is unreproducible from ANY committed data — the correct Sep-15 board movement is +22 new / −11 gone reqIds (A4's P3 resolved with a full scan)
- Evidence: computed against every vintage available: list.jsonl reqId-set
  diffs vs a7c5aea → parent f13269e(1,395 rows): **+22/−11** (633 additional
  rows changed postedOn-label only; 0 slug/title changes); 0ef4e1d2(1,360):
  +106/−60; 6e59320d(1,428): +123/−145; watch state(1,403): +14/−11 (==
  GHA run #4's digest); raw line numstat: +655/−644. No pair yields 93/82
  (both it and the truth share net +11, so it likely came from an untracked
  intermediate state or a mis-derived count). Which is RIGHT: +22/−11 —
  reqId-set semantics is the repo's own code-computed diff (the watch
  digest, gha_board_watch.py:871-876: new = current−prior, gone =
  prior−current, gated on list_complete). No code anywhere computes a
  dump-commit diff number — the figure was hand-written.
- Fix: make it machine-computed — in `phase_list`, before overwriting
  list.jsonl (`:274`), load the previous file and record
  `{"diff": {"new": n, "gone": m}}` into `.list.status`; commit messages
  then quote the artifact, not a hand count.

### [P3] The S7-V1 `[:DETAILS_MAX*2]` half-dead slice is STILL PRESENT (watch surface, cross-confirmation)
- Evidence: `scripts/gha_board_watch.py:906` —
  `enrich_input = (new_rows + backlog_rows)[:DETAILS_MAX * 2] if
  backlog_rows else new_rows`. Unchanged since S7-V1's P3: the ×2 cap only
  shapes what `corroborate_new` sees and truncates backlog beyond 80 while
  `enrich_new` itself re-slices to the first 40 (`:218`) — recovery pacing
  is distorted (backlog drains ≤40/leg regardless), benign under the
  leg-cap self-retrigger. Cross-ref: D-wave (watch) auditor owns the fix.

### [P3] The B1 honesty artifact `.list.status` is write-only: no code consumer — phase_finish/phase_details never check it
- Evidence: grep `list.status` across scripts/: only board_dump writes it
  (`:255`, `:316`); the watch does its own listing (`current_postings` →
  `workday.list_board`, gha_board_watch.py:173-190, reads `meta["complete"]`
  directly). `phase_finish` builds the CSV off whatever list.jsonl contains —
  an operator who missed phase_list's rc=1/WARNING can finish a partial dump
  and ship a short CSV with no marker (the status file sits next to it saying
  complete:false). The reset-first honesty fix (S7-A2 M) is in place and
  verified (`:252-256`), so this is a finish-side gate gap, not a status bug.
- Fix: `phase_finish` reads `.list.status` and refuses (rc 1, or a loud
  `listComplete=false` field in the JSON/report) when complete is false.

### [P3] `_append_jsonl` in board_dump.py is dead code; details progress counter still overstates (A2 P3s, both confirmed at HEAD)
- Evidence: `board_dump.py:234-238` — zero call sites in the file (the live
  append sites are inline opens; the watch has its own diverging
  `_append_jsonl` at gha_board_watch.py:142). Progress counter
  (`:398-400`): prints `len(settled)+i / len(rows)` where settled includes
  60 departed-reqId ghosts → starts at 1,466/1,406 today and over-runs on
  refetch batches (cosmetic, gates nothing). Related: the 60 departed
  reqIds are exempt from all retry while off-board and permanently lack the
  similarJobs list (stale iterates list rows only, `:352-354`) — today 0 of
  them carry errors, and finish ignores them except `similar_edges`, which
  iterates the full details dict (`:1110`) — 0 edges from them today since
  their last records are count-only-era.
- Fix: delete or use `_append_jsonl`; compute
  `settled_in_list = len(settled & list_reqIds)`; optionally a separate
  "(i refetched / N stale)" counter.

## Verdict
P0: 0 · P1: 1 · P2: 5 · P3: 4 — the list phase is honest and B2-clean, the
details checkpoint machinery (last-wins, per-row append+flush, 3-strike
attempt counting) works exactly as designed and today's data is fully
consistent (1,406/1,406 settled with the similarJobs list, 0 error records),
but the --refetch-similar path can permanently downgrade a settled row on a
transient failure while reporting success (rc 0, "ALL enriched"), the 3-strike
freeze has no escape and can fire en masse, detail records are unauditable
for vintage without git, and the long-known B7 torn-tail hazard is still
open on the highest-frequency append surface.

## What I checked and found CLEAN
- **B2 pagination (cards-received stepping)**: `workday._paginate`
  (workday.py:523 `offset += len(postings)`), termination on short/empty
  page (`:519-522`), reqId dedup for the offset-past-total wrap, total
  trusted only from page-0 — independently re-verified; the fixed-step P1
  lives in `_fetch_board`'s `fetch()` only (A1's finding, search path, not
  the dump path). Live math checks: 71 pages × 20 + 6 = 1,406, offsets
  0…1400, no over-fetch.
- **list_complete honesty**: status reset to `{rows:0, complete:false}`
  BEFORE any work (`:252-256`, atomic tmp+replace), rewritten only on
  completion (`:310-316`); error paths (ValueError rc 2 / RuntimeError rc 1 /
  Exception rc 1) all return before touching list.jsonl; partial listing →
  rows still written + WARNING + rc 1 (`:317-320`). Current artifact:
  `{"rows": 1406, "total": 1406, "complete": true, "pages": 71}` — matches
  the file exactly. Pinned by TestListStatusGuard (passes at HEAD).
- **Slug handling**: list rows keep the raw CXS posting + derived
  reqId/company/url (`_row_of`); `_slug_req_id`/`_slug_repost_count` handle
  the `-N` repost suffix, trailing slashes, missing `_` (pinned by
  TestSlugHelpers); all 1,406 live list reqIds are bare `JR\d+` from
  bulletFields, agreeing with slug-derived keys (A2 verified; spot-checked).
- **done/settled semantics (Q2 core)**: settled = last record has truthy
  `info` — an error row is NEVER settled and is retried while attempts<3;
  a settled row is never re-fetched (pinned by
  test_settled_rows_are_never_refetched); attempts accumulate per
  last-wins prev record and effectively reset on success (pinned by
  test_error_row_retried_and_attempts_accumulate, 1→2→3→skip). The only
  "done-with-error" paths are the 3-strike freeze (P2 above, CSV stays
  B5-honest via detailError + unknown-branches) and the zombie (P2 above).
  Departed reqIds are outside todo (list-driven) — 0 carry errors today.
- **details.jsonl ↔ consumers consistency TODAY (Q4)**: 2,766 records /
  1,466 reqIds (1,300 intentional refetch dups); every one of the 1,300
  dups has its LAST record as the similarJobs-bearing refetch; all 1,406
  current-list rows settled with the list in their last record; 0 error
  records; all three consumers load identically last-wins → every consumer
  reads the same, freshest vintage. The 90 startDate-drift reqIds: all 90
  moved LATER and the CSV matches the LAST record on 90/90 (freshest wins
  everywhere — no consumer reads a stale vintage).
- **--refetch-similar selection flow (Q3)**: predicate = list-presence
  (`"similarJobs" not in last_record`, `:351-355`) — count-only-era records
  (1,300 + 60 departed) are stale, `similarJobs: []` from a genuinely
  empty board answer counts as fresh (59 such rows stay unfetched —
  correct); stale ∩ todo = ∅ by construction; selection is list-order;
  ONE shared `--details-batch` (default 150) bounds the COMBINED todo+stale
  batch — new rows have strict priority (simulated: 3 todo + 2 stale,
  batch=2 → stale waits until todos drain; benign, refetches are
  already-settled rows); resume across runs is real (success adds the key →
  not stale next run; idempotent). The A5 shadow mechanics are the P1 above.
- **RAW fidelity in scope**: `rec["info"] = info` stores jobPostingInfo
  verbatim — live census: 17 core fields + additionalLocations (1,044) +
  endDate (82) + secondaryQuestionnaireId (40), no field selection; the
  count-vs-[:5]-list divergence is intended and test-pinned (count 7 / list
  5). hiringOrg reduced to `.name` and `info:{}` conflation are A2 P3/P2
  (not re-counted here).
- **Checkpoint write/read mechanics (Q6, minus B7)**: per-record
  append+flush (`:396-397`) means a kill loses at most the in-flight line;
  `_load_jsonl` corrupt-tail tolerance verified (pinned by
  TestLoadJsonlTolerance); `_atomic_write_text` (tmp+replace) used for
  every whole-file rewrite (status/facets/idx/meta/edges/report). No
  fsync anywhere (process-kill doctrine: acceptable; power-loss would lose
  flushed-but-unsynced lines). No file lock — concurrent invocations
  double-fetch + interleave, but under last-wins this can only undercount
  attempts (more retries, never fewer); no other writer touches
  details.jsonl (watch writes its own newposts feed).
- **Board-diff accounting inputs (Q1d)**: the only code-computed board diff
  is the watch digest (reqId set diff, complete-gated) — re-verified +6
  state/list numbers reconcile with GHA run #4's "+14 new, -11 gone".
- **Tests that DO pin my scope (all re-run green at HEAD)**:
  TestListStatusGuard (B1 partial → status honest + rc 1),
  TestPhaseDetailsResume ×3 (3-strike accumulation, settled-never-refetched,
  no-list rc 2), TestSimilarJobsCapture ×2 (trim + 5-bound),
  TestLoadJsonlTolerance, TestPhaseListFacetCensus, TestPhaseListCappedTotal.
  Gaps are the P2s above (refetch-similar, all-error rc, zombie) — A1's
  workday-level gaps (short-page mid-list, total=0) remain open on the
  primitive, out of this file's scope.
