# CSV v2.4 end-to-end verification (S9-H4, read-only)

Scope: the regenerated deliverable `ingest/data/workday/nvidia_us_fulltime.csv`
(v2.4 @ 4d33981, 1,406 × 44, dumpDate 2026-09-16) — full-population recompute
of ALL 44 columns from raw, the four v2.4 additions, the v2.3 timing columns
under the new composed join, the column/encoding/report contract, and
docs/csv-v2-spec.md conformance. Method: independent formula implementations
(never calling `_derive_csv_row`) over list/details(last-good)/signals/
facet_tags JSONL + the repo's `corroborate.compose_join` (the same call
finish makes; join mechanics were A-wave/B-wave scope, invariants re-checked
here CSV-direct). Scratch: /tmp/h4/. Repo untouched except this file +
worklog.

## Findings

### [P3] docs/csv-v2-spec.md is a pre-regen snapshot — 2 semantic claims now false, the 44th column absent, and 8 live counts stale
- File:line evidence: docs/csv-v2-spec.md:20 (`v2.4 | 43+ | in flight`), :22-27
  (snapshot-honesty note still describing the on-disk v2.3 / 1,095 / 77.9%),
  :29 (`## 1. The 43 columns` — no #44 row in the table), :43 (#8
  `postingAgeDays | today (at row derivation)` — code froze it to
  `snapshot_date`, board_dump.py:1052-1058, test
  test_posting_age_frozen_to_snapshot), :48/:51 + :83-85 (`remoteFlag`/
  `questionnaire` "Python-style True/False", "casing … pinned as-shipped" —
  v2.4 ships uniform lowercase `true`/`false`; live census remoteFlag
  391×true/1,015×false, questionnaire 1,406×true), :123 (§3 "374/1,095 …
  floor, 104 at the cap" → live 357/99 of 1,050), :125 ("NOT yet a CSV
  column" — it is column #44), :110 + :141 (144 evidence rows → live 125),
  :143 (§5 "IN FLIGHT" — all four items landed in 9ed96cb/4d33981),
  :166-168 (li_index "1,465 = 1,009+456" → 1,502 = 1,009+493; title_search
  "490/12/288" → 516/33/303; meta "790/790" → 852/852, population 356).
- Why it matters: this is the operator-facing column contract (the doc's own
  header says "the code wins — file the drift"); today the drift list is
  long enough that a consumer coding against the spec (e.g. filtering
  `remoteFlag == "True"`, or assuming postingAgeDays is wall-clock-live)
  gets silently wrong behavior. All per-column SEMANTICS that remain in the
  table do match the code (verified one-by-one — see CLEAN list); the rot is
  framing + counts, not derivations.
- Suggested fix: one docs pass — add the #44 row, collapse §5 into the
  table/version-history (v2.4 | 44 | 2026-09-16 | landed), refresh the §3/§4/
  §6 numbers from the shipped artifact, fix the #8 mechanism and the boolean-
  casing paragraph, update the snapshot note.

### [P3] board_dump.py doc rot: the #37 inline comment is now false, and the C4-flagged inline-comment drift was not swept
- File:line evidence: scripts/board_dump.py:155-156 — `lastResetDate … # 37
  "" — reserved for the watch's repost detector` while the code fills it
  from repost events (1186-1189, 1352, 1400; 10 live rows) — NEW drift
  introduced by the fix wave (the module docstring block at 57-58 was
  updated, the inline comment was not). Persisting C4 P3s: :135-144 inline
  numbering off-by-one for #23-#31 (`linkedinPostedDate` commented `# 22` …
  `dumpDate` commented `# 30`); :141 matchMethod comment `reqId|title|""`
  omits `titleMultiset` (docstring block at 43 has it right); :149-151
  daysOnMarketBasis comment still promises the v2.1 enum + speculative
  future values while the live value is `startDate+linkedin`; :2 module
  header "board-dump v2.1"; :7 flow and :82-88 usage block omit the
  titlesearch phase.
- Why it matters: CSV_COLUMNS is the declared single source of truth; two
  in-file "sources of truth" (inline comments vs the docstring block)
  disagree, and one comment now describes behavior the code no longer has.
- Suggested fix: sweep the 9 inline numbers, the #27/#34/#37 comment texts,
  the header version, and add the titlesearch line to the flow/usage.

### [P3] applicantCensored ships "false" on synthetic-signal rows — asserts an uncensored-exact count that does not exist
- File:line evidence: scripts/board_dump.py:1201-1205 —
  `"false" if sig else ""`; the synthetic `{"status": "no_match"}` /
  `not_checked` sigs (1387, 1391) are truthy dicts, so all 356 no_match rows
  ship `applicantCensored=false` with `numApplicants=""` (live census:
  false=950 = 594 matched-uncensored + 356 no_match; true=456; ""=0 — the
  third enum value is unreachable for no_match rows). The no-signal → ""
  case IS pinned (test_board_dump.py:1980) but the synthetic-sig case was
  not considered.
- Why it matters: a consumer filtering `applicantCensored == "false"` to
  get "exact counts" includes 356 rows with no count at all; "" (the
  documented "unknown") would be the honest value. Mild — the empty
  numApplicants makes it detectable.
- Suggested fix: emit "" when `sig.get("num_applicants") is None` (or
  document that "false" on no-signal rows means "no censoring applies").

### [P3] JR2022552: the stale-detail-record escape (A5 P3) survives the regen — now visible via #37 but still overclaiming precision
- Data evidence: CSV row JR2022552 ships startDate 2026-09-09 /
  postingAgeDays 7 / censored=false, while the watch measured a label
  regression + reset to 2026-09-14 (reposts.jsonl event;
  `lastResetDate=2026-09-14` on the row) and the watch state's
  `last_startDate` is 2026-09-14. The details.jsonl record was never
  re-fetched (staleness predicate keys on similarJobs-list presence only).
  Exactly 1/1,406 rows have watch `last_startDate` ≠ CSV startDate.
- Why it matters: the age columns claim precision the source lacks; the
  new #37 column at least makes the incoherence consumer-visible (a
  mitigation, not a fix). Bounded to the list↔detail fetch window.
- Suggested fix: extend the details staleness predicate to list-label
  regression vs detail label (or compare the detail record's fetch era to
  list.status); until then it is a known 1-row residual.

### [P3] phase_finish reads ts_done and never uses it (dead read left by the per-req gate fix)
- File:line evidence: scripts/board_dump.py:1311-1317 (`ts_done` parsed
  from title_search.meta.json) — the gate at 1378-1379 is purely per-req
  (`not ts_started or rid in ts_terminal`); ts_done has no consumer.
- Why it matters: a reader assumes the global done flag participates in
  the no_match decision (it did pre-cd12bc3); the leftover invites
  confusion or accidental re-coupling. Harmless at runtime (per-req is
  strictly stronger).
- Suggested fix: delete the read, or use it for a loud stderr warning when
  done=false (finish currently says nothing when titlesearch is incomplete
  and rows ship not_checked).

### [P3] A1's applicationDeadline floor P2 is only half-dead: disclosed in the module docstring, not in the spec row
- File:line evidence: scripts/board_dump.py:59-63 (docstring now says "a
  FLOOR, not a guarantee — negative #39 on a live posting is normal") vs
  docs/csv-v2-spec.md:73 (#38 row: "parsed from the description (1,391/
  1,406 = 98.9%); endDate fallback" — no floor qualifier). Live: 1,319/
  1,391 deadline rows carry negative daysLeftToApply on live postings
  (was 1,280/1,391 in v2.3); all deadlines ≥ startDate (0 violations);
  the 15 no-deadline rows genuinely have no endDate either.
- Why it matters: the misleading-output concern stands for spec-readers;
  the code-side note covers CLI/docstring readers only.
- Suggested fix: copy the floor sentence into the spec's #38 row (and
  optionally the report) — the values themselves are honest and should
  stay.

## Verdict

P0×0 · P1×0 · P2×0 · P3×6. **The regenerated CSV v2.4 is verbatim-correct:
independent full-population recompute of all 44 columns × 1,406 rows found
ZERO cell diffs, every claimed invariant of the fix wave reproduced exactly
(0 dup URLs, 0 foreign-jr title rows, 0 verbatim failures, 0 unprobed
no_match, evidence 125 = 81 reqId + 44 title, applicantCensored 456 true,
firstSeenDate 1,406 from watch, lastResetDate 10 from repost events), and
all three named A1 pre-fix P2s are dead.** The residue is documentation
drift around a now-correct artifact (spec + inline comments), one mild
enum-semantics trap on #44's "false", and the known 1-row stale-detail
escape.

## What I checked and found CLEAN

- **Full-population recompute (the bar): 0 cell diffs on all 44 columns ×
  1,406 rows** — independent derivations of every column (incl. the four
  v2.4 additions and the v2.3 timing trio) from list/details(last-good)/
  signals/facet_tags + compose_join, diffed cell-by-cell against the CSV.
- **Column contract**: exactly 44 columns; header == `CSV_COLUMNS`
  name-for-name in order (and DictReader fieldnames too); strict re-parse:
  1,406 rows × 44 fields; BOM present (utf-8-sig round-trips); \r\n
  terminators = 1,407 (header+rows); embedded bare-LF newlines intact in
  descriptions (98,998; all 1,406 rows have them) with double quotes on 49;
  0 NULs, 0 lone CRs, trailing newline; reqIds unique 1,406/1,406 and ==
  list.jsonl's set; formula-injection scan (leading =/+/-/@/tab/CR,
  numeric negatives excluded): 0 hits.
- **Census/aggregates (all recomputed, match the 4d33981 commit + CONTEXT
  digest)**: matched 1,050 (74.68%≈74.7%) / no_match 356 / blocked 0 /
  not_checked 0; matchMethod reqId 722 / title 328 / titleMultiset 0;
  daysOnMarketBasis startDate 1,281 + startDate+linkedin 125 = 1,406;
  censored 1,210 true / 196 false; repostCount 153 nonzero (150×1, 2×2,
  1×3); endDate 43 rows; applicationDeadline 1,391 (98.9%); corroboratedOn
  well-formed ISO, range 09-10T01:51 → 09-16T08:06 (fresh regen fetches).
- **report.txt line-exact vs CSV recount** (all 10 lines, including
  details_merged 1,406 == reqIds with a good detail record, ΣnLocations
  2,608, edges 6,644, facet census 7/190, facet-tagged 1,406/1,406, 0
  untagged); **JSON artifact stats == CSV** (count 1,406, details_merged
  1,406, signals_matched 1,050, similar_edges 6,644, facet_tagged_rows
  1,406; nested signals.status == CSV corroborationStatus on 1,406/1,406).
- **Join invariants (CSV-direct, join-free)**: 0 duplicate linkedinUrls
  (1,050 matched → 1,050 unique; was 50 dups in v2.3); 0 title rows whose
  card's job_req_id names another requisition (was 54); 0 title rows
  failing `verbatim_match` (was ~109-115); 0 reqId rows whose card
  job_req_id ≠ reqId; reqId-tier completeness: all 722 board reqs with an
  exact non-blocked claimant are matched via reqId (0 unserved, 0
  mislabeled); every matched row's linkedinUrl exists in signals.jsonl
  with identical num/label/liDate/fetched_at (0 mismatches); 0 matched
  rows with empty linkedinUrl / numApplicants / linkedinPostedDate.
- **The per-req gate (A4's P1 fix)**: all 356 no_match reqs are in
  ts_terminal (0 unprobed no_match); not_checked 0. JR2013322 (the P1 live
  case) is now matched (title) — the gate isn't exercised by it, and the
  gate itself is code-verified + exercised by 0 live rows needing it.
- **v2.3 timing columns under the new join**: evidence rows = 125 exactly
  (81 reqId + 44 title — matches the claim); every one has liDate
  STRICTLY < startDate (date-string compare, zero-padded ISO); tag ==
  matchMethod class on all 125; set equality {li<start} == {evidence} ==
  {basis=startDate+linkedin} == 125 rows; under-reporting hunt (matched,
  li<start, no tag): **0**; over-reporting hunt (tag but li≥start): **0**;
  20 same-day (li==start) rows carry no evidence (boundary honored);
  `daysOnMarket − postingAgeDays == −dateDeltaDays` on all 125;
  earliestEvidenceDate == min(startDate, liDate[:10]) on all 1,406 rows;
  no_match rows carry no card dates and earliest == startDate, basis
  startDate.
- **A1's pre-fix P2s dead (the three named)**: (1) firstSeenDate —
  1,406/1,406 == watch state first_seen, distribution 09-09×1,299 /
  09-10×20 / 09-13×65 / 09-14×8 / 09-15×14, ZERO rows == dumpDate
  (2026-09-16), none predate the watch seed; (2) applicantCensored —
  column present, 456 true / 950 false; bidirectionally consistent (all
  357 floor-25 and 99 cap-200 rows true; 0 censored-true without bucket
  num/label); the 11 "fully exact reading" rows (num=25, label "25
  applicants") are now flagged true; recomputed-from-(num,label) beats the
  stored flag exactly as D3 predicted (stored key present on only 672 of
  the matched rows' signals, 283 stored-true vs 456 recomputed-true, 0
  disagreements where the key exists); (3) nLocations — 0 error rows live
  (detailError empty on 1,406/1,406), the ""-on-error path is pinned by
  test_nlocations_unknown_on_error_rows (test_board_dump.py:2015-2024);
  TestCsvV24Columns (5 tests) + the full board_dump suite (93) +
  corroborate/titlesearch/reposts (132) all pass.
- **v2.4 mechanics**: postingAgeDays frozen to the snapshot (== dumpDate −
  startDate on all 1,406; B2r pin test_posting_age_frozen_to_snapshot);
  booleans uniform lowercase (remoteFlag/questionnaire/censored/
  applicantCensored); lastResetDate == the LAST repost event's
  new_startDate per req on all 10 filled rows (37 events → 10 distinct
  reqs, all still on board, 0 events on departed reqs); the other 9 of 10
  agree with CSV startDate, and 7 evidence rows carry lastResetDate
  coherently (multi-signal reposts).
- **Sibling artifacts**: li_index 1,502 cards (1,009 list + 493
  titleSearch), 0 dup ids; signals 1,502, all status=matched, 0 missing
  fetched_at, 0 None num_applicants; title_search state 852 rows = 852
  distinct reqs (516 hit_new / 303 no_card / 33 hit_indexed), meta
  done=true probed=terminal=852 population=356 unprobed=0; hit_indexed →
  13 matched + 20 no_match at finish (composed-join verdict, coherent);
  similar_edges 6,644 == per-row Σ similarJobs; facet_tags 1,406 distinct
  on-board reqIds (0 off-board, 0 untagged); list.status complete=true
  (1,406 = total).
- **Fidelity spot-scales**: descriptionLength == len(description) on
  1,406/1,406 (CSV-direct); similarJobsCount == len(similarJobs) == stored
  field on 1,406/1,406; the 356 no_match rows are honestly empty on every
  signal-derived column (linkedinUrl/PostedDate/numApplicants/label/
  dateDelta/matchMethod/corroboratedOn/evidence all ""; earliestEvidenceDate
  == startDate is by design); watch-state cross-check: 1,406/1,406 reqIds
  match, only JR2022552's last_startDate diverges (finding above).
- **v2.3→v2.4 regen characterization** (git e779756 vs 4d33981): same
  1,406 row set; status flips matched→no_match 62 (ALL title-method; 36
  carried a foreign-reqId card — the provably-misattributed class) +
  no_match→matched 17 (all title; the burned reqs re-matched); 98
  kept-matched rows changed cards (claimant re-ranking + composition);
  evidence 120 kept / 24 lost / 5 gained — every change traceable to a
  card/startDate change, none to derivation drift (0 recompute diffs on
  both vintages' own rules).
- **Test suite**: test_board_dump.py 93 passed; test_corroborate.py +
  test_s9_titlesearch.py + test_reposts.py 132 passed (read-only run,
  -p no:cacheprovider; working tree untouched).
