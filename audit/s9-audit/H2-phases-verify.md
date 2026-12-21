# H2 — board_dump phase-level fixes verification (S9 Wave-H, read-only)

Auditor: S9-H2 (independent verifier). Scope: the G5 details/titlesearch fix
commit 81a9757 + the G2 facets fix commit e5def90, verified at HEAD e13d56a
against audit/s9-audit/C1-list-details.md, C2-titlesearch-finish.md,
C3-facets.md and the fix-wave digest. Method: full code re-derivation + seven
behavioral simulations of the REAL module in /tmp (`exp1` refetch shadowing
end-to-end, `exp2` torn-tail repair semantics + integration, `exp3/3b` ts
strike cap + breaker + hit_indexed, `exp5/5b` facets fingerprint replay,
`exp6` rc contract + never-settled rows, `exp7` loader edges + finish gate) +
live-data recounts. Suite re-run: **1,109 passed / 21 deselected** (matches
the digest).

## Findings (NEW — everything else verified FIXED, see bottom)

### [P1] REGRESSION of the good-view fix: a row whose detail records are ALL errors (never settled) now ships at finish with detailError="" and the nLocations=1 lie — the pre-fix code shipped the honest marker on this exact state
- Evidence (reproduced with the real module, /tmp/h2-sim/exp6): list rows
  JR1/JR2 with `details.jsonl` = only error records (JR1 attempts=1 — one
  transient 429; JR2 attempts=3 — struck out). `--phase finish` (no
  `--require-details`) → rc 0 and BOTH rows ship
  `detailError=''`, `locations='6 Locations'`,
  `nLocations='1'`, `description=''`, `similarJobsCount=0`, JSON
  `error: null`. Pre-fix consumer (last-wins record, reconstructed in the
  same sim): `detailError='detail_unreachable'`, `nLocations=''`. Mechanism:
  `_load_details_state` (board_dump.py:277-302) returns `good = {rid: last
  record WITH info}` — a req with no good record is ABSENT from the map, so
  `phase_finish` (:1252, :1362) derives the row from `det = {}`; the honest
  branch `if detail_error and not info:` (_derive_csv_row :1073-1077) can
  never fire because `detail_error` is empty. The same hole applies to
  `phase_details`' own view (the row is retried there, so self-heals) — only
  finish and the JSON are wrong.
- Why it matters / how reachable: this is the exact S7-A1 F1 dishonesty class
  (`locationsText "6 Locations"` → nLocations=1) that the branch was built to
  prevent, re-opened BY the fix on a DIFFERENT row class. Reachable in normal
  operation: one transient detail failure (the phase now exits rc 1, loud —
  the mitigation) + operator proceeds to finish anyway; or the 3-strike
  freeze (C1 P2, still open); or a torn details tail + finish-before-retry
  (the dropped torn record leaves no good record either). The existing pin
  `test_nlocations_unknown_on_error_rows` (test_board_dump.py:2015-2024)
  feeds the error record DIRECTLY to `_derive_csv_row` — the loader change
  bypasses it, so the suite stays green on the regressed path.
- Suggested fix (concrete): in `_load_details_state`, when a reqId has NO
  good record, fall back to its LAST error record for the payload view
  (`good[rid] = last error record` when no info-bearing record exists —
  strikes already tracked separately; `three_strikes` uses `rid not in good`,
  which must then become "not settled": keep a separate settled-set). Or
  synthesize at finish: `det = {"error": ...}` for reqs present in the
  discarded `attempts` map but not in `good`. Add a RED-first pin that runs
  the REAL phase_finish over a never-settled error state and asserts
  `detailError == "detail_unreachable"` and `nLocations == ""`.

### [P2] `_repair_jsonl_tail` is itself non-atomic — open("wb") zeroes the entire checkpoint BEFORE the good bytes are written back
- Evidence: board_dump.py:270-271 — `with open(path, "wb") as f: f.write(good)`.
  Demonstrated (/tmp/h2-sim/exp2 §2h): `open(p, "wb")` truncates a 41,000-byte
  file to 0 at open; a process kill between the open and the completed write
  (both under the repo's own 2-min-SIGKILL doctrine, which is exactly when
  this repair runs — at the top of the NEXT crash-recovery invocation)
  destroys EVERY record, not just the torn tail. The function meant to guard
  against B7 introduces a total-loss window that is worse than the hazard it
  repairs. `_atomic_write_text` (:313-316, tmp+replace) exists in the same
  file and is not used here.
- Why it matters / how reachable: details.jsonl is 2,766 lines / the whole
  dump checkpoint; the repair runs on every phase_details/titlesearch
  invocation. Probability is low (milliseconds) but the blast radius is the
  entire artifact and the trigger scenario (kill during crash recovery) is
  the doctrine's own failure mode.
- Suggested fix (concrete): truncate in place — `with open(path, "r+b") as
  f: f.truncate(len(good))` (ftruncate never extends; a crash mid-truncate
  leaves either the original torn state or the repaired state, both no worse
  than before), or tmp+replace via `_atomic_write_text`. Keep the warning.

### [P2] The B7 tail guard is NOT applied at two appending phases — signals.jsonl (phase_corroborate) and facet_tags.jsonl (phase_facet_tags); the commit message overclaims "called at every appending phase"
- Evidence: `_repair_jsonl_tail` call sites are exactly board_dump.py:306
  (dead `_append_jsonl`), :406 (details), :731-732 (ts state + li_index).
  `phase_corroborate` opens sig_path `"a"` at :606 and appends per-record via
  `_checkpoint` (:608-610) with NO repair; `phase_facet_tags` opens tag_path
  `"a"` at :954 with NO repair. A torn tail on either file welds the next
  append into one silently-skipped corrupt line — precisely C1's B7
  demonstration (:513-515 and :783-789 in the pre-fix numbering were both
  named in that finding). signals.jsonl is the second-highest-frequency
  append surface in the repo (1,502 live lines); facet_tags.jsonl now also
  carries facetPop supersede records whose loss would re-fetch every value
  (benign) but whose WELD to a row line corrupts a tag row (silently skipped
  → coverage warning would eventually catch it). Cross-ref (D-wave's file):
  the watch's own `_append_jsonl` (gha_board_watch.py:142-145) is also
  unguarded.
- Suggested fix (concrete): call `_repair_jsonl_tail(sig_path)` before the
  :606 open and `_repair_jsonl_tail(tag_path)` before the :954 open (or route
  both through the now-guarded `_append_jsonl` where batching allows); add
  the same two call sites for the watch's writer in its file.

### [P2] The titlesearch cross-run strike cap (_TS_STRIKE_CAP) has ZERO test coverage — deleting the capped-req filter from `todo` keeps the suite green
- Evidence: grep over ingest/tests/ for `_TS_STRIKE_CAP|strike` → no test in
  test_s9_titlesearch.py touches it (the word "strike" appears only in
  test_board_dump.py's details 3-strike tests). The 8 pins added by 81a9757
  cover the details fixes, the rc, fetched_at, the repair helper, and the
  sibling/hit_indexed contract — not the cap. Unpinned behaviors: a req with
  3 prior blocked/error lines is excluded from todo, the census prints "N
  past 3-strike cap", capped reqs never re-burn probes, and the
  terminal-dominates-strike ordering (a terminal line always wins over
  strikes). Verified working by simulation (/tmp/h2-sim/exp3: JR1-4 with 3
  seeded blocked lines each were excluded in run 1; after 3 runs all 8 reqs
  capped at exactly 3 blocked lines each, no re-burn — vs the pre-fix
  4-probes-per-run-forever).
- Suggested fix (concrete): a `TestTsStrikeCap` — seed 3 blocked lines for
  one req + fresh others, wall-provider; assert the capped req is not
  searched, the census line prints, a terminal line in the state dominates
  the cap, and meta done stays false with unprobed counted.

### [P3] Strike-cap permanence mirrors the details 3-strike: no un-cap, no decay, no CLI reset — and `ts_strikes` counts `error` (timeout) lines toward the cap
- Evidence: board_dump.py:735-744 — every non-terminal line with any status
  (blocked, blocked_empty, error) increments the per-req strike; `capped`
  excludes the req from todo forever (append-only state, no reset flag in
  argparse :1528-1574). Three transient network timeouts on the same req
  across runs permanently exclude it from probing → finish ships not_checked
  (B5-honest) but coverage silently stalls with no recovery short of file
  surgery. Same design as details' 3-strike (C1 P2, still open); disclosed
  here for the ts side because the fix commit introduced it.
- Suggested fix: time-decay (ignore strikes older than N days — the state
  lines carry no timestamp for this either), or a `--retry-capped` flag for
  both phases; at minimum count only blocked/blocked_empty toward the cap
  (mirroring the C2 P3 note on the breaker's trip set).

### [P3] A known-but-NON-verbatim card is flagged `indexed` and misclassifies the req as hit_indexed (diagnostic-only)
- Evidence: corroborate.py:447-454 — the `cid in known_ids` branch appends
  the flagged card BEFORE the company/verbatim filters run (they sit after
  the `continue`); board_dump.py:798/813-818 classifies `elif hits:` →
  hit_indexed. A relevance page whose only known card is a near-miss (not
  `verbatim_match` for this req's title) yields hit_indexed — the state then
  claims "verbatim card(s) EXIST but are already indexed" when none does.
  CSV outcome is identical (terminal no-match either way; the join never
  reads the state), so impact is census/diagnostic honesty only.
- Suggested fix: apply the same company+verbatim filters to known cards
  before flagging (flag only cards that WOULD have been hits).

### [P3] Loader-robustness edges (verified tolerated, none crash — recording the two that matter)
- `_load_details_state` on an error record WITHOUT an `attempts` key:
  contributes 0 strikes (board_dump.py:297-301) — such a row retries forever.
  Latent only (both writers always set attempts; pre-fix records too).
- `_repair_jsonl_tail` on a single COMPLETE line lacking the trailing "\n":
  drops the whole line (no `last_nl` → `good = b""`, :267-268). Benign for
  the three guarded files (records are re-fetchable/re-probeable) but a
  silent data-loss edge if any future writer emits a final line without "\n".
- Related hygiene: `_append_jsonl` (:305-310) is STILL dead code (C1 P3) —
  the fix even bolted the B7 guard onto it, unused.

### [P3] tagfacets "per-row checkpoint" comment is misleading — the ENTIRE sub-list is paginated into memory before the first row line is written
- Evidence: board_dump.py:972-978 (`sub_rows, sub_meta =
  workday.iter_board_postings(...)` materializes all pages) precedes the row-write
  loop (:989-994) whose comment claims "per-row checkpoint (2-min-bash
  doctrine)". A kill mid-pagination (Engineering = 901 rows ≈ 46 pages)
  loses the whole sub-list fetch and leaves NO marker (correct) but also NO
  partial progress. Pre-existing (not this fix wave); the fix's own
  crash-safety claim ("a crash before any fetch leaves the old state intact")
  was verified TRUE — only the comment overstates.
- Suggested fix: stream rows via a callback (like signals' `on_record`) or
  drop the comment.

## Verdict
P0: 0 · P1: 1 · P2: 3 · P3: 4(+2 edge notes) — all six assigned fixes are
REAL and work as claimed (independently re-derived and behaviorally
reproduced, including a live-data 356/356 gate recount), but the
good-view fix silently dropped the never-settled error rows' honesty channel
at finish (P1 regression), the B7 guard covers only 3 of the 5 appending
surfaces and is itself non-atomic, and the ts strike cap ships unpinned.

## What I checked and found CLEAN (per-fix verdicts + negative results)

- **Fix 1 — refetch-shadowing (C1/A5 P1): VERIFIED FIXED.** Real-module sim
  (/tmp/h2-sim/exp1): settled count-only-era record + 3 failed
  `--refetch-similar` runs → at EVERY run the finish-view (same
  `_load_details_state` helper) keeps `detailError=''`, description,
  startDate, hiringOrg, similarJobsCount=3; attempts accumulate 1→2→3; each
  failing run exits **rc 1** with the loud "N ERROR record(s) written"
  line (C4 fix). Run 4 (outage over): "1 past strike cap", ZERO fetches —
  the freeze is on the work, not the data (the row keeps its payload
  forever; it just can never gain the similarJobs list — documented
  residual). All four consumers share the helper (:413 details, :626
  corroborate preview, :700 titlesearch, :1252 finish). Pins:
  `test_failed_refetch_does_not_shadow_good_record`,
  `test_refetch_strike_cap_keeps_good_record` (both would be RED pre-fix).
- **Fix 1b — fetched_at (C1 P2): VERIFIED.** Both branches stamp
  `fetched_at` (UTC ISO, :459-462) — including ERROR records (sim exp1:
  records 2-4 carry it). Note: the LIVE details.jsonl (2,766 records,
  0 errors, all settled) has **0** fetched_at values — the artifact predates
  the fix (write-time only); vintage auditing stays git-only for the
  current file until the next fetch round. Not a flaw; recorded so nobody
  "verifies" the column against old records.
- **Fix 1c — the info:{} zombie (C1 P2): VERIFIED FIXED** (via commit
  9289e50's workday change, pinned end-to-end): `detail_payload`
  (workday.py:229-234) returns None for 200-without-jobPostingInfo /
  non-dict bodies → the phase writes error+attempts → 3-strike settles
  (test_empty_info_200_settles_as_error_record_with_attempts runs the REAL
  fetch seam). The never-settled-at-finish honesty of those rows is the P1
  above.
- **Fix 2 — torn-tail (B7): VERIFIED on the three GUARDED surfaces.** Sim
  exp2: exact-byte truncation of the partial line (19B dropped = torn line
  length, good lines byte-identical); next append welds cleanly (3 rows
  parse, 0 corrupt warnings); empty file no-op; blank-line tail unchanged;
  binary garbage doesn't crash; `phase_details` integration (torn
  details.jsonl → repaired with warning, prior good record kept, new record
  appends clean); `phase_title_search` repairs BOTH ts state and li_index
  (2 warnings, good card kept, partial card dropped). The unguarded
  surfaces + the non-atomic window are the P2s above.
- **Fix 3 — ts strike cap (C2 P2 re-burn): VERIFIED FIXED.** Sim exp3
  (persistent 403 wall, 8 reqs, 4 pre-capped): capped reqs excluded +
  census prints "N past 3-strike cap"; fresh reqs burn exactly 1 probe per
  run (breaker still trips at 4 within a run); after 3 runs ALL reqs capped
  at 3 blocked lines each — total probes per walled req bounded at 3
  (pre-fix: 4/run forever). Terminal-dominates-strike ordering confirmed by
  code-read (:740-747) — a terminal line always satisfies the resume check
  regardless of strike count. Test gap is the P2 above.
- **Fix 3b — flush order (C2 P2 crash window): VERIFIED, direction correct.**
  Code :828-830: state line written to the buffer, then `ix.flush()` BEFORE
  `tf.flush()` — the card append is durable first. Crash between flushes →
  durable card + lost state line → req re-probed → the card is in
  known_ids → flagged → `hit_indexed` (idempotent, terminal, honest). The
  pre-fix reverse (durable hit_new line, lost card) was the permanent
  wrong-no_match class. No fsync (process-kill doctrine, power-loss
  accepted) — consistent with the repo's stated stance.
- **Fix 3c — hit_indexed emission (B3/F1): VERIFIED end-to-end.** Sim exp3b:
  known verbatim card + `mark_indexed=True` → provider returns it flagged
  (corroborate.py:447-454), phase classifies `hit_indexed`, does NOT
  re-append to li_index (0 source=titleSearch lines), meta done=true.
  `_TS_TERMINAL` includes hit_indexed (:657) and finish's per-req gate
  checks membership. The watch's call (gha_board_watch.py:407-408) passes NO
  `mark_indexed` → default False → drop-known behavior UNCHANGED (grep: the
  string appears nowhere in the watch) — exactly the fix's promise. The
  known-but-non-verbatim misclassification is the P3 above. Live recount:
  33 hit_indexed terminal lines (12 port-era + 21 code-emitted in the
  re-probe round — matches the digest's "21").
- **Fix 4 — finish per-req gate (C2/A4 P1): VERIFIED on live data + sim.**
  Sim exp7: ts meta done=true, terminal line only for JR1 → JR1 no_match,
  JR2 (unprobed) **not_checked** — the `ts_done` shortcut is gone
  (board_dump.py:1378-1391: `no_match` requires `not ts_started` or
  `ts_terminal` membership; `elif index_done:` → not_checked). LIVE recount:
  CSV 1,406 rows = matched 1,050 / no_match 356 / **not_checked 0**; all
  **356/356** no_match reqIds have terminal ts lines (0 missing); ts state
  852 terminal lines / 852 unique reqIds / 0 non-terminal, 0 status flips;
  meta done=true, population=356, unprobed=0; li_index meta done=true.
  Pins: `test_done_true_but_unprobed_ships_not_checked` (+3 gate
  direction tests). Note (not re-filed, known design): 20/33 hit_indexed
  and 45/516 hit_new reqs ship no_match — all 532 recorded hit ids ARE in
  li_index and have signals (recounted), so this is join refusal
  (reservation/verbatim guard), i.e. the D-S9-20 coverage trade-off, not
  the old missing-signal hole.
- **Fix 5 — facets fingerprint (C3 P1/P2): VERIFIED by full replay against
  the current code** (/tmp/h2-sim/exp5+5b, real `phase_facet_tags` with the
  workday seams mocked): (a) C3's exact recurrence — done pair + new reqId
  under an EXISTING value → "board population changed… superseding N stale
  marker(s), re-tagging all values", the new row gets BOTH tags (the bug
  shipped +0); (b) unchanged board → "resuming: N pairs already tagged
  (board unchanged)" with ZERO sub-list fetches (the design's free-resume
  goal); (c) INCOMPLETE sub-list → row lines written, marker WITHHELD
  ("marker withheld, tail retried next run", run-tail "(1 value(s)
  INCOMPLETE — re-run…)"), healed retry earns it; (d) legacy artifact (21
  markers, no facetPop — the LIVE file's exact shape, re-verified: 2,833
  lines = 2,812 rows + 21 markers + 0 facetPop) → superseded + full re-tag
  + facetPop baseline written; (e) facetPop written LAZILY after the first
  value's sub-list returns, before its row lines — a crash before that
  leaves the file byte-identical (verified); (f) finish fold skips facetPop
  records and the coverage gate emits "facet tag coverage: X/Y rows (Z
  untagged)" + stderr WARNING (sim: 3/4 rows, 1 untagged) — board-scoped
  per carried params, listing-incomplete note included. Pins: 5 facet tests
  incl. growth-retag / unchanged-skip / incomplete-withhold / legacy-
  supersede + 2 coverage tests. Residuals already on file (not re-filed):
  same-population value swap keeps a stale tag (docstring-disclosed),
  `facet_tagged_rows` JSON count includes off-board reqIds (C3 P3).
- **Fix 6 — rc contract: VERIFIED + residuals classified.** Details exits 1
  whenever the batch wrote ≥1 error record (board_dump.py:489-496; pinned
  by 3 tests incl. the refetch sim) and 0 with "N rows remaining" when
  clean. Fail-green residuals CONFIRMED still rc 0, both documented-by-
  design under the B5 no-raise contract (phase_corroborate docstring
  :511-512 "Blocked is a recorded status, never fatal"): titlesearch
  breaker-abort → rc 0 with "re-run this phase until done=true" (sim exp3;
  backstopped by meta done=false → finish not_checked, and the strike cap
  now bounds the re-burn); corroborate index-blocked → rc 0 with the meta
  `blocked` marker (:562-568). No new filing — these are the designed B5
  semantics, and each has a loud print + a downstream gate.
- **Watch-state loaders (phase_finish): VERIFIED on live data.**
  `_watch_first_seen` / `_watch_repost_resets` (:1209-1241) resolve
  data/board_watch/{stem}.state.jsonl / .reposts.jsonl (both present), skip
  marker-less records, last-wins per req; live: 1,406/1,406 state rows carry
  first_seen → CSV firstSeenDate = 1,299×2026-09-09 + 65×09-13 + 20×09-10 +
  14×09-15 + 8×09-14 (real watch sightings, not the dump date — the A1/C4
  fix works); 37 repost events → 10 distinct reqs → 10 CSV lastResetDate
  values (6×09-14, 4×09-13) — the A6r/C4 fix works.
- **Loader edge cases (assignment item 7): all tolerated** (sim exp7):
  record with BOTH info and error → good wins, attempts still accumulate;
  error-without-attempts → 0 strikes (P3 note); error→good→error ordering →
  last-good payload + max strikes across all records + similarJobs from the
  good record; non-numeric attempts → 0 (no crash); reqId-less record →
  skipped. `three_strikes` correctly requires `rid not in good` (:419-420) —
  a settled row can never be frozen out of its payload.
- **Negative results**: no fsync anywhere (unchanged doctrine); no
  concurrent-writer regression introduced (single-process phases, no new
  shared files); the ts state/li_index repairs happen BEFORE the loads that
  feed `known_ids` (:731-732 vs :755); meta recompute reflects the batch's
  own appends (done=false on abort — sim exp3); `--require-details` still
  gates finish rc on missing details (would catch the P1 class if passed);
  full suite green at HEAD (1,109/21).
