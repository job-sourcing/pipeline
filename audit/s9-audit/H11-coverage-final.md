# Coverage delta on the fix-wave's changed lines — final verification (H11)

Auditor: S9-H11 (independent, read-only). Scope: E3's four files after the
fix wave (+ the Wave-H fix commits 098ab5c/16982ae/992c949/f80ae84 that
landed between E3 and now — the tree also carries unrelated Wave-R corpus
work, which touches none of these modules). Suite: **1,166 passed / 21
deselected / 55.6 s** (E3: 1,055 / 43.9 s). Method identical to E3:
`pytest --cov-branch --cov-report=term-missing` from `ingest/`, scripts
measured under the module names tests register (`--cov=board_dump
--cov=gha_board_watch`). Every missing line below was re-read against
source and cross-checked against the test files.

## Coverage table — before (E3, pre-fix) → after (H11, post-fix)

| file | E3 cov (stmts/miss/br/part) | H11 cov (stmts/miss/br/part) | Δ |
|---|---|---|---|
| jobsearch/corroborate.py | **96%** (268/9/100/7) | **96%** (323/11/116/7) | = ; +55 stmts absorbed |
| jobsearch/sources/linkedin_guest.py | **93%** (129/8/42/4) | **93%** (132/8/42/4) | = |
| scripts/board_dump.py | **84%** (629/102/206/17) | **86%** (754/108/258/25) | **+2 pp** |
| scripts/gha_board_watch.py | **83%** (624/106/242/24) | **84%** (644/101/258/21) | **+1 pp** |
| TOTAL | **86%** (1650/225/590/52) | **87%** (1853/228/674/57) | **+1 pp** |

The surface grew 12% (1650→1853 stmts; board_dump alone +125) while the
miss count stayed ~flat (225→228): the fix wave added ~200 statements of
new composition/C5/details/CSV-v2.4 code and pinned nearly all of it. The
concentrated dark mass E3 flagged (CLI dispatchers, error ladders,
alerting) is unchanged in size, not grown.

E3's sub-areas, post-fix: **--refetch-similar 0% → covered** (predicate
board_dump:462-471 executes; one behavioral pin). Watch C5 fallback block
≈79% → the wrong-data edges (jr==rid serve, served-dup, foreign-hit
parity, empty-title) all now covered; remaining dark is the B5-safe tail
(early-return/deadline/breaker/exception/no-sig). Finish gate 89% → core
gate incl. the drift cell covered; corrupt-meta + non-terminal back-edge
still dark. S9 library surface (predicates + compose_join): the only dark
statements are guards.

## Findings

### [P2] E3 gap #4 is still open: details→join plumbing unexercised at the titlesearch phase and the corroborate preview
- Evidence: board_dump.py:749 (`req_locations[rid] = loc_str` in
  phase_title_search) and :672 (`prev_locs[rid] = loc_str` in the
  phase_corroborate join preview) are BOTH still in the missing report —
  every TestPhaseTitleSearch / TestFinishTitleSearchGate / TestTsStrikeCap
  fixture still seeds an EMPTY `.details.jsonl`
  (test_s9_titlesearch.py:365, 527, 921). The req_dates comprehension
  (740-741) executes but always yields ""-valued keys. Finish-level
  plumbing IS covered (TestFinishJoin / TestFinishLocationTiebreak seed
  details with info; 1366-1375 not missing) — the gap is exactly the
  phase that decides WHO GETS PROBED.
- Why it matters: a regression dropping the details load in
  phase_title_search drifts the probed population away from the
  population finish answers for (the A4 drift family) with the suite
  green. E3 quick win #4 was asked for and not delivered.
- Fix: one fixture — seed a details row (startDate + location) for a
  no_match req in TestPhaseTitleSearch and assert the req is EXCLUDED
  from the probed population (details-driven join parity); the same row
  covers :672 via a corroborate-preview assertion.

### [P2] E3 gap #7's second half is still open: the main-path `e["signals"] = s` attach (watch:985) never executes
- Evidence: gha_board_watch.py:985 in the missing report — every
  run_watch-level test stubs `corroborate_new` with a `{}`-returning
  recorder/swallower (TestTitleSearchBudgetWiring's own recorder returns
  `{}`); the lag-pass attach (:1052) IS pinned (TestRecorroborate,
  test_board_watch.py:709). E3's quick win #3 half (budget cell) landed;
  this half didn't.
- Why it matters: a regression in the attach ships newposts.jsonl feed
  records without applicant signals — the watch-side product silently
  degrades; the lag pass only partially masks it next runs.
- Fix: one run_watch test whose corroborate_new stub returns
  `{"JRx": sig}` on the MAIN call → assert the last newposts.jsonl line
  carries `signals`.

### [P2] NEW dark seam from the fix wave: the REAL provider.search_title mark_indexed branch has zero execution
- Evidence: corroborate.py:450-453 (`if mark_indexed: indexed = dict(card)
  … out.append(indexed)`) in the missing report. The hit_indexed contract
  (commit 81a9757) is pinned ONLY at fake level —
  test_sibling_double_append_prevented's `_TsProvider._flag` models
  known_ids/mark_indexed (test_s9:340-347); grep confirms no test calls
  the real `search_title` with `mark_indexed=True` and a known-id hit.
- Why it matters: the phase-level pin proves phase_title_search HANDLES
  an indexed-marked hit; nothing proves the real provider EMITS one. A
  regression in the real branch (e.g. dropping the `indexed` stamp or
  re-appending the card) keeps the suite green while hit_indexed becomes
  wrong at the source.
- Fix: one TestSearchTitle case — `_page` with a card whose id ∈
  known_ids, `mark_indexed=True` → assert the card returns with
  `indexed: True`; plus the `mark_indexed=False` drop (already covered by
  test_known_ids_excluded).

### [P3] --refetch-similar: predicate covered, but only one of the two E3 cases is asserted
- Evidence: board_dump:462-471 now executes
  (test_failed_refetch_does_not_shadow_good_record, test_board_dump:1866-
  1895: count-only-era settled row → re-fetch attempted, fails, good
  record survives). The complementary leg — a settled row that HAS the
  similarJobs LIST stays untouched under `--refetch-similar=True` — is
  asserted nowhere (test_settled_rows_are_never_refetched runs with
  refetch_similar=False; TestSimilarJobsCapture tests capture shape).
  A predicate widening back to "refetch everything settled" would re-fetch
  ~1,300 rows silently. One two-line fixture closes it.

### [P3] Remaining dark inventory (classes unchanged from E3, line numbers moved)
- Watch C5 B5-safe tail: 385 (early return: no-unmatched / budget≤0),
  396-398 (mid-loop deadline), 400-402 (watch-level TITLE_SEARCH_BREAKER
  — E3 quick win #8 NOT landed; the existing breaker test is
  phase_title_search's, a different mechanism), 437-438 (fetch_signals
  exception), 442 (no matched sig), partials 456->432 / 461->466
  (n_ts==0 summary).
- Watch long tail: 97-98/118-119 (env-parse), 160-161 (corrupt JSONL),
  184-185 (facet ValueError), 196->199+201 (`_locations_of`), 273->271/
  282-284 (window 0-match), 504-512 (zoneinfo-less DST), 559-560
  (`_iso_date`), 693/733 (start-date/refetch skip edges), 823 (digest NEW
  overflow >25), **847-858 (`_send_alerts` entire body — every run_watch
  test still stubs it)**, 891-892/900-902 (fail-summary / list crash),
  1030->1071 (budget-exhausted → lag skipped), 1038-1039/1043/1050->1048/
  1061-1062 (lag-pass edges), 1140 (leg cap), **1169-1227 + 1231
  (main())**.
- board_dump long tail: 252-253 (deadline parse), 321/329-330
  (`_load_details_state` rid-less line / malformed-attempts guard — the
  loader itself IS pinned), **338-343 (`_append_jsonl` — still dead code,
  no callers; the fix wave even edited it to add the B7 guard)**, 367-378
  (phase_list error ladder), 519/531/564-573 (details prints), 727-733
  (titlesearch no-list/no-signals guards), 772-773 + 776->769 (ts-state
  rid-less / status-less lines), 795->871 (empty-batch idempotent re-run
  — meta-recompute-only still unexercised), 952-1013 (tagfacets error
  ladder), 1094-1195 passim (all `_derive_csv_row` ValueError guards),
  1351-1352 (corrupt ts-meta → ts_done False), 1356->1355 (non-terminal
  ts line at finish — no finish fixture puts a blocked/error line in ts
  state), 1389-1395 (watch-map prints), 1524-1531 (facets census),
  1553->1559+1555 (incomplete-listing note), **1567-1628 + 1632
  (main())**.
- corroborate guards (all pre-existing classes): 189 (verbatim
  no-intersection — the ZeroDivision guard), 537 (partitioned max_cards
  break), 616-617 (on_record exception swallow), 709-710 (_proximity
  ValueError), 725->723 (`if key:` — still dead), 783->778/789/793
  (multiset empty-key + the seniority guard E3 proved structurally
  vacuous — H6r adjudicated the tier honestly empty).
- linkedin_guest 8 misses: unchanged classes, all in the legacy `fetch()`
  path (218-220/234-236 later-page degradation, 245/248 id/job_key dedup
  — the C4 ingestion seam B3 half-pinned, 270-271 detail exception). The
  fix wave's guest changes (soft-wall, caption parse, malformed-card
  guard) are covered.

## The five top blast-radius gaps — closure verdict (E3's ranking)

| # | E3 gap | Verdict | Pin |
|---|---|---|---|
| 1 | finish gate done=true + unprobed | **CLOSED** | `test_done_true_but_unprobed_ships_not_checked` (test_s9:580-592): ts_meta done=true, ts_state=[] → not_checked. The per-req `ts_terminal` filter (board_dump:1413-14) covered; E3's dark arcs (corrupt meta, blocked-line back-edge) remain P3-dark |
| 2 | cross-tier used_cards composition | **CLOSED at the unified seam** | `TestS9AuditJoinFixes` ×7 (cross-tier reservation incl. the no-card-serves-two-reqs invariant, population view, reqId freshest/open-beats-closed, entity, company token) + `TestForeignReqIdCardServesNobody` ×4 + `TestBlockedTwinReservation` ×2 (incl. the H6r reqId-loser variant post-992c949). The P0 fix unified composition into `compose_join`, now the single entry phase_finish (board_dump:1376) and join_population (corroborate:879) both call — so the unit pins guard the mechanism. Residual: no phase_finish-level fixture with a reqId-served req + title-joinable sibling card (TestFinishJoin's populations don't overlap); a finish-level duplicate-URL assertion would close it fully |
| 3 | sibling known_ids refresh | **CLOSED** | `test_sibling_double_append_prevented` (test_s9:452-493): always-returns-card fake + `_flag` respecting known_ids/mark_indexed; asserts appended==1, `known_ids_seen[0] ∌ "50"`, `known_ids_seen[1] ∋ "50"`, statuses `[hit_new, hit_indexed]`. E3's misleading comment is gone. New residue: the REAL mark_indexed branch is dark (Finding 3 above) |
| 4 | C5 production seams | **HALF-CLOSED** | Budget cell: **CLOSED** — `TestTitleSearchBudgetWiring` (test_board_watch:1122-1153): main call `== [watch.TITLE_SEARCH_MAX]`, lag call `None`. `e["signals"]` main-path attach: **STILL DARK** (Finding 2). Edge matrix: jr==rid serve, served-dup-before-fetch, jrless hold, foreign-hit window parity, pause-per-every-search, provenance stamp all pinned (`TestTitleSearchFallbackFixes` ×6 + `TestWatchTitleSearchFallback` ×4) |
| 5 | details→join plumbing (req_dates/req_locations) | **OPEN at titlesearch phase + preview** | Finding 1 — fixtures still seed empty details.jsonl; finish-level plumbing covered |

## New dark spots the fix wave created — audit

| new seam | status |
|---|---|
| `compose_join` blocked-twin filter (corroborate:760-820) | **covered + pinned** (TestBlockedTwinReservation ×2) |
| `_load_details_state` error-fallback / never-settled marker (:331-334) | **covered + pinned** (TestNeverSettledErrorMarker ×2, TestS9AuditDetailsFixes ×3); only the rid-less-line and malformed-attempts guards dark (:321, :329-330) |
| strike cap `_TS_STRIKE_CAP` (board_dump:768-784) | **covered + pinned** (TestTsStrikeCap) |
| `_repair_jsonl_tail` (board_dump:267-295) | **covered + pinned** (test_repair_jsonl_tail_drops_partial_line: torn line dropped, clean tail no-op) |
| `mark_indexed` branch in real search_title (corroborate:450-453) | **DARK — the one new fix-wave seam with zero execution** (Finding 3) |
| C5 hits-iteration + served-check-before-fetch (watch:424-460) | covered + pinned |
| CSV v2.4 columns (applicantCensored, firstSeenDate, lastResetDate, snapshot-frozen age, honest nLocations) | covered + pinned (TestCsvV24Columns ×8) |
| shape-burned rows heal (f80ae84) | covered + pinned (TestShapeBurnedRowsHeal) |

Executed-never-asserted seams that remain (beyond the findings above):
- phase_corroborate's join preview (board_dump:659-683) runs
  join_population with req_dates/req_locations — always `{}`/`{}` in
  tests; the F1 parity claim (preview agrees with finish) has no
  details-bearing assertion.
- finish's watch-map wiring (fs_map/rs_map → `_derive_csv_row` at
  :1433-1435) executes with empty maps only; the loaders and the derive
  step are unit-pinned separately, the seam between them is not.

## Quick-wins scorecard (E3's 10)

| # | quick win | status |
|---|---|---|
| 1 | gate-hole RED pin | **landed** (test_done_true_but_unprobed_ships_not_checked) |
| 2 | sibling fake respects known_ids + `known_ids_seen[1] ⊇ {"50"}` | **landed** (test_sibling_double_append_prevented) |
| 3 | run_watch budget-cell recorder | **landed** (TestTitleSearchBudgetWiring) |
| 4 | details row in TestPhaseTitleSearch | **not landed** (fixtures still empty; :749 dark) |
| 5 | --refetch-similar two-case | **half** (list-less re-fetch leg landed; list-bearing-untouched leg unasserted) |
| 6 | C5 jr==rid serve | **landed** (test_jr_exact_hit_serves_the_searching_req) |
| 7 | C5 served-dup guard | **landed** (test_hits_iterated_sibling_served_then_own_card — card 7 fetched exactly once, hits[1] reached) |
| 8 | C5 breaker (watch level) | **not landed** (watch:399-402 still dark) |
| 9 | search_title URL pin (keywords/start=0/no sortBy) | **not landed** (`_page` swallows params; no URL/params assertion anywhere) |
| 10 | cross-tier finish fixture | **landed at the compose_join seam** (the fix unified composition; TestS9AuditJoinFixes pins it); phase_finish-level fixture still absent |

**Score: 6 landed + 1 half + 3 not landed.** Weighted by E3's blast-radius
ranking the wrong-data classes (#1 gate, #2 cross-tier, #3 sibling, #5
jr==rid/served-dup, #7 budget cell, #10 cross-tier) ALL landed; the misses
are one wrong-data-class item (#4 details parity) and two lower-class
items (#8 breaker, #9 URL contract). Bonus list: main() smokes ×2, corrupt
ts-meta, `_send_alerts` real-path, idempotent empty-batch re-run — none
landed.

## Verdict

**0 P0 · 0 P1 · 3 P2 · 2 P3 (aggregated classes).** The fix wave moved
coverage in the right direction on the right lines: +2 pp on board_dump,
+1 pp on the watch, TOTAL 86→87% while the measured surface grew 12%, and
five of E3's six wrong-data-class gaps now have RED-grade pins that
execute the real production seam. What remains open is one wrong-data
gap E3 ranked #6 (details→join parity at the titlesearch phase — the
probed-population seam), the feed-side signals attach, and the new
mark_indexed seam that every pin fakes. The dark mass that persists is
the same B5-safe/loud-failure long tail E3 catalogued (CLI dispatchers,
error ladders, alerting, breaker/deadline edges) — unchanged in size,
with ~120 of its statements closable by the two still-unwritten main()
smoke tests.

## What I checked and found CLEAN

- Suite green and fast (1,166 / 55.6 s, 21 live-API deselected); branch
  coverage measurable for all four files with E3's exact flags — numbers
  are directly comparable, no method drift.
- Gap-1 pin is real and minimal: ts_meta `{"done": true}` + empty ts_state
  → `not_checked` (the exact A4/JR2013322 cell); the gate's per-req
  terminal filter (board_dump:1353-58, 1413-14) covered by it.
- Gap-2 pins assert the invariant itself (no card serves two reqs across
  tiers), not just outputs; join_population parity re-pinned at
  population level; blocked twins and foreign-jr cards covered in BOTH
  tiers plus the blocked tier.
- Gap-3 pin's fake models the full contract (`_flag`: known dropped /
  marked indexed) and the assertion E3 asked for (`known_ids_seen[1] ∋
  id`) is present; the old misleading comment is gone.
- Gap-4 half: the budget-cell pin asserts the cell VALUE on the main call
  AND absence on the lag call; the C5 edge pins use REAL corroborate_new
  with the provider faked only at get_provider (search_title included) —
  the production loop, pause accounting, budget decrement, and
  served-check ordering are all executed.
- The fix wave's riskiest new machinery is pinned: strike cap, torn-tail
  repair, last-good-view details state (+ never-settled marker, H2 P1),
  failed-refetch no-shadow (C1/A5 P1), CSV v2.4 derivations, loc_sum
  crash fix (H6r P1, TestFinishSurvivesErrorRows).
- corroborate.py's 11 dark statements are all guards (vacuous/dead or
  crash-loud classes E3 already adjudicated) except the new mark_indexed
  branch; linkedin_guest's 8 are all in the legacy fetch() path the
  corroborate pipeline doesn't use; the fix wave's guest-side changes
  are covered.
- No coverage-method gaming detected: no `# pragma: no cover` on
  non-tzdata code in the measured files (only the tzdata fallback at
  watch:499, pre-existing); the numbers moved because tests were added,
  not because code was excluded.
