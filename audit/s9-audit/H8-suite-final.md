# H8 — Final Suite-Health Verification (post-fix-wave, E2's domain)

Verifier: S9-H8 (independent, read-only; scratch in /tmp). Scope: re-run of E2's
whole-suite health audit against the post-fix-wave state (HEAD f80ae84).
Reference dates: E2 ran at baseline 1,055 passed / 21 deselected / 38.79s;
fix-wave digest (e13d56a) reported 1,109; today = **2026-09-16**.

## Suite reproduction (mandate #1)

- Run #1 (`python3 -m pytest -q`): **1,166 passed, 21 deselected in 48.69s**.
- Run #2 (`python3 -m pytest -q -rs --durations=15`): **1,166 passed, 21
  deselected in 49.10s** — identical counts, zero SKIPPED (with `-rs`, none
  listed). Expected 1,166/21 reproduced exactly; deterministic, no flakes.
- Growth vs E2 baseline: +111 tests (1,055 → 1,166; +57 after the digest),
  wall time 38.79s → ~49s (+~10s: +9.0s of NEW real pause sleeps, mandate #3,
  plus ~1s of ordinary test growth). Duration delta between runs 0.41s —
  consistent with the fixed sleeps (25.0 + 9.0 + 2×2.0 + 2.0s) plus jitter.

## Findings

### [P2·NEW] TestShapeBurnedRowsHeal is a tautology — the f80ae84 url-less strike-cap bypass ships UNPINNED
- File:line evidence: `tests/test_board_watch.py:1797-1808` — the class's
  only test asserts `feed["error"] and not (feed.get("url") or "").strip()`,
  i.e. re-states the fixture literal three lines above; NO production code
  runs (no `run_watch`, no enrich seam). Its own comment claims "the
  targeted assertion lives in the recovery test below" — **the file ends at
  :1809; no such test exists** (collect-only: the class = exactly 1 test).
  The pinned-elsewhere candidates don't cover it: `TestB6ErrorRetry`
  :868-871 pins the cap for LEGIT failures (`url: "https://real/JR1"`,
  attempts=3 → skipped); `TestBacklogRecoveryUsesCurrentRows`
  `test_error_retry_uses_current_rows_and_keeps_first_seen` :952-955 uses a
  url-less error record but at **attempts=1** (recoverable via the ordinary
  <3 branch — indistinguishable from the bypass). The production branch
  `scripts/gha_board_watch.py:951-953` (`error` and empty `url` →
  recoverable=True regardless of attempts) is reachable only through
  `run_watch`'s closure `_recoverable`.
- Why it matters: deleting gha_board_watch.py:951-953 keeps the suite green
  (statically mutation-proof: every behavioral fixture either uses a real
  url or attempts<3). This is exactly the class E2/D1 flagged (comments
  claiming checks that are not made; **k-swallowing stubs) — and it guards
  the heal path for the 25 live shape-burned rows that motivated commit
  f80ae84.
- Suggested fix (concrete): replace the tautology with a behavioral pin —
  run one `run_watch` leg (the `_run_once` harness from TestB6ErrorRetry
  fits) with a feed record `{"error": "detail_unreachable", "attempts": 3,
  "url": ""}` + a working `enrich_new` seam, and assert the row IS
  re-enriched (mirror of `test_three_strike_error_not_retried` which pins
  the legit-shape side).

### [P2·CONFIRMED STILL OPEN] The 25s Personio pacer sleep — still the suite's single biggest cost (E2 P2 #1, unfixed)
- Evidence: durations run #2 — `25.00s call
  tests/test_sources_new3.py::TestPersonio::test_fetch_falls_back_to_html_on_404`
  (rank #1 of 1,166). Code unchanged: `tests/test_sources_new3.py:431-445`
  monkeypatches `personio.fetch_text` but not the pacer clock;
  `jobsearch/sources/personio.py:40` `_MIN_SPACING_S = 25.0` unchanged;
  the 404-fallback path enters a second `_Pacer()` → 25s real sleep. The
  fast-forward pattern exists 20 lines down (:456-469,
  `test_pacer_enforces_global_spacing`) — same as at E2.
- Share of wall time: 25.00/48.69 = **51.3%** (run #2: 50.9%) — down from
  E2's 64% only because the suite got 10s LONGER, not because anything
  improved. Still P2 (operational tax on every CI run / audit dispatch /
  operator gate; `_last_request_ts` module-global guard still only in
  `TestPersonio.setup_method` :385-387).
- Suggested fix (unchanged, concrete): in the 404-fallback test add
  `monkeypatch.setattr(personio, "_MIN_SPACING_S", 0.0)` (or the clock
  fast-forward at :459-461). Suite → ~24s immediately.

### [P3·NEW] TestTitleSearchFallbackFixes pays 9.0s of REAL politeness pauses — the new #2 cost cluster
- Evidence: durations run #2 — `test_hits_iterated_sibling_served_then_own_card`
  3.00s (2 searches), and 1.50s each for `test_jr_exact_hit_serves_the_searching_req`,
  `test_jrless_hold_beats_nothing_foreign_hit_serves_named_req`,
  `test_foreign_hit_serves_the_req_it_names`,
  `test_fallback_provenance_stamp_window_unstamped` — 6 executed searches ×
  `TITLE_SEARCH_PAUSE_S = 1.5` (`jobsearch/corroborate.py:111`, slept at
  `scripts/gha_board_watch.py:416`). Only
  `test_pause_after_every_executed_search` fakes the sleep (:1084-1085);
  every sibling test in `test_s9_titlesearch.py` zeroes the constant
  (:378, :401, :418, :444, :477, :507, :666, :696, :722, :747, :931) — the
  new class alone doesn't.
- Why it matters: 9.0s = 18.5% of suite wall time for zero test value (the
  pause is politeness against the real guest endpoint; the provider here is
  a fake). Combined with Personio: ~70% of every run is sleep.
- Suggested fix (concrete): add `monkeypatch.setattr(
  watch.corroborate, "TITLE_SEARCH_PAUSE_S", 0)` in `TestTitleSearchFallbackFixes._run`
  (:998-1005) — one line, recovers 9s. (The pause-behavior itself stays
  pinned by `test_pause_after_every_executed_search`.)

### [P3·CONFIRMED STILL ARMED] Time-bomb re-derivation (mandate #2) — 1 of E2's 3 flagged bombs defused
Re-derived with today = 2026-09-16 (full table below). Summary:

| E2 # | Bomb | E2 verdict | Status at HEAD (2026-09-16) |
|---|---|---|---|
| 1 | `test_board_dump.py` postingAgeDays drift pin (P2) | pins prod drift +1/day | **DEFUSED** — production flipped: `scripts/board_dump.py:1088` `snapshot = fromisoformat(snapshot_date) if snapshot_date else today`, `:1093 age = (snapshot − start).days`; the drift pin is gone; the freeze is now pinned twice: `TestV21Columns.test_days_on_market_uses_snapshot_date` :1102-1106 (`postingAgeDays == 5`, snapshot 2026-09-13) and `TestCsvV24Columns.test_posting_age_frozen_to_snapshot` :2026-2031 (`== 8` = fixed 2026-09-16 − 09-08, all-fixed dates, deterministic) |
| 2 | `test_ops_primitives.py:156` HTTP-date fixture `datetime(2030,1,1)` | breaks after 2030-01-01 | **STILL ARMED** — :154-159 unchanged (`assert ms is not None and ms > 0`); fuse = **1,203 days** (2026-09-16 → 2030-01-01); after that the date is past → `parse_retry_after_ms` returns 0 (per :174-178) → fails. Relative sibling :161-172 shows the trivial fix |
| 3 | `test_board_dump.py:54` `_TODAY` import-time vs run-time (midnight skew) | flake iff suite spans local midnight | **STILL ARMED, unchanged** — `TestDeriveCsvRow._row` :98-99 passes `_TODAY_ISO` as dump_date/first_seen but NOT `snapshot_date` → `_derive_csv_row` falls back to run-time `date.today()` (:1087-1088) while startDate = import-time `_YESTERDAY` → `test_metadata_fields` :135 expects 1, would get 2 iff local (UTC) midnight falls between module import and that test (~seconds/night; theoretical). Note: `TestRawConformance._derive` :955-959 recomputes today at run time consistently → effectively immune; all v2.1/v2.3/v2.4 classes pass explicit fixed snapshots → immune |
| 14 | watch B6/backlog hardcoded `first_seen` 2026-09-01/09-10 vs lag horizon today−2 | vacuous-by-date, never fails | **STILL PRESENT** — `TestB6ErrorRetry._run_once` :824 seeds `first_seen: "2026-09-01"`; today's horizon = 2026-09-14 (`gha_board_watch.py:1032`, RECORROBORATE_DAYS=2) → both 09-01 and 09-10 fixtures aged out; green only because `corroborate_new` is stubbed `lambda *a, **k: {}` (:840). Any future lag-pass coverage test must use relative first_seen (TestTitleSearchBudgetWiring :1130 already models the correct pattern) |

Clean rows of E2's table re-checked and still clean at HEAD: freekey_ext
date_filter fixtures (runtime −2d), reposts/cli old-recent ghosts,
gha_drain/gha_name_backfill yesterday, TestRecorroborate relative today,
enrichment first_seen (:1448-area → now :911/:948 relative), corroborate/s9
fixed-string-vs-fixed-string fixtures, explicit-snapshot deadline tests,
RUN_DATE=2026-09-13 pure detector tests.

### [P3·CONFIRMED STILL OPEN] Carried E2 residuals re-verified unfixed
- Wellfound 2 × 2.00s production sleeps: durations #3/#4 of run #2;
  `jobsearch/sources/wellfound.py:191` `time.sleep(2)` unchanged
  (`test_sources_p0.py` tests still don't patch it).
- No session-level network block: `tests/conftest.py` (86 lines) has no
  autouse socket guard — offline-ness still convention-only (E2 P2 #2).
- The 21 live tests still never CI-run: `pyproject.toml:33`
  `addopts = "-m 'not live'"` + `.github/workflows/ci.yml:59` plain
  `pytest -q`; no live-smoke workflow exists (ats-backfill.yml is a DB
  script, not pytest) — E2 P2 #3 unchanged, CI still dormant until
  2026-10-01 per ci.yml header.

## Deselections (mandate #5)
- Still exactly **21**, both runs. `pytest -m live --collect-only` → 21
  collected / 1,166 deselected (1,187 total). Per-file distribution
  IDENTICAL to E2's enumeration: test_live_api ×7, test_sources_freekey ×6,
  test_sources_p0 ×2, test_sources_ats_gl ×2, test_sources_ats_as ×2,
  test_sources_jobspy ×1, test_sources_hn ×1. Raw grep shows 24
  `@pytest.mark.live` strings — 3 are prose mentions in module docstrings
  (hn:22, jobspy:8, p0:4), 21 are decorators. Marker + docstring intact in
  pyproject; no accidental non-live skips (0 SKIPPED under `-rs`).

## Weak-assertion census delta (mandate #4)
Methodology reproduced E2 exactly (assert-line-scoped rg; verified by
re-running at E2's baseline commit `cd12bc3~1`: **is-not-None 30,
exact-equality 1,742 — matches E2's published numbers to the digit**).

| Metric | E2 baseline (cd12bc3~1) | fix digest (e13d56a) | HEAD (f80ae84) |
|---|---|---|---|
| exact-equality assert lines | 1,742 | 1,869 | **1,920** (+178) |
| `is not None` assert lines | 30 | 30 | **30** (+0) |
| `not in` assert lines | 74 | — | 87 |
| `len(...) > 0` | 13 | — | 13 |

The ~111 new tests added ZERO weak `is not None` asserts and +178
exact-equality pins — the equality discipline HELD through the fix wave
(weak share of the is-not-None class: 30/1,950 ≈ 1.5%; composite weak share
still ~6%). The one regression is qualitative, not quantitative: the new
TestShapeBurnedRowsHeal tautology (P2 above) joins E2's
"comment-claims-a-check-that-isn't-made" worst-5 class.

## New-bomb scan of the fix-wave tests (mandate #6)
Census of every `date.today()` / `datetime.now()` / `time.time()` site in
tests/ (24 sites), then targeted read of all new-wave classes
(TestS9AuditDetailsFixes, TestCsvV24Columns, TestNeverSettledErrorMarker,
TestS9AuditJoinFixes, TestForeignReqIdCardServesNobody, TestTsStrikeCap,
TestBlockedTwinReservation, TestTitleSearchFallbackFixes,
TestTitleSearchBudgetWiring, TestShapeBurnedRowsHeal,
TestBacklogRecoveryUsesCurrentRows):

- **0 new date bombs.** New-wave runtime-date usages are all the correct
  relative pattern: :911/:948 `last_seen: date.today()` (input fixtures),
  :1130 `today` for first_seen (deliberately fresh so the lag pass selects
  the row — the exact pattern E2 demanded), :1757 same. All new-class date
  literals are fixed-vs-fixed (e.g. TestCsvV24 snapshot default
  "2026-09-16" vs startDate "2026-09-08" → deterministic `== 8`;
  TestBlockedTwin winner/loser dates 2026-09-10/2026-05-01 feed only the
  fixed ranking; fetched_at "2026-09-16T00:00:00" fixed strings).
- TestTitleSearchFallbackFixes / TestTsStrikeCap exercise no date surface
  at all (rows carry no first_seen; corroborate_new is horizon-free — the
  horizon filter lives in run_watch's caller, gha_board_watch.py:1032).
- TestTsStrikeCap properly zeroes TITLE_SEARCH_PAUSE_S (:931); the one
  date-free quality defect found in the new wave is the ShapeBurned
  tautology (P2 above).

## Verdict

**0 P0 / 0 P1 / 2 P2 (1 NEW: ShapeBurned tautology; 1 confirmed-open:
Personio 25s) / 4 P3-class (1 NEW: 9s pause cluster; 3 confirmed-open:
2030 fuse, midnight `_TODAY`, carried E2 residuals).** The suite is
deterministic and order-stable at its new size (1,166/21 twice, identical;
zero skips), the fix wave defused E2's headline P2 time-bomb
(postingAgeDays now snapshot-frozen in production AND pinned as such) and
added 111 tests with zero new date bombs and zero new weak `is not None`
asserts. Remaining exposures are the same operational ones E2 filed — the
25s Personio sleep (now 51% of a LONGER suite), offline-by-convention,
never-run live markers — plus two new fix-wave self-inflicted costs: 9s of
real politeness pauses in the new fallback tests, and a tautological test
that leaves f80ae84's heal-path branch unpinned.

## What I checked and found CLEAN
- Suite reproduction: two full runs, identical counts (1,166 passed / 21
  deselected), 48.69s / 49.10s, zero SKIPPED under `-rs`, no flakes, no
  order-dependence signals (durations profile stable across runs).
- postingAgeDays fix verified END-TO-END: production
  (`board_dump.py:1087-1093, :1171` — snapshot-derived, wall-clock only as
  default), old drift pin absent, two new freeze pins
  (:1102-1106, :2026-2031), and the snapshot-defaults invariant
  (`test_snapshot_date_defaults_to_today` :1202-1207) intact.
- Deselection mechanics: 21 decorators == 21 collected == 21 deselected;
  same 7 files as E2; marker docstring intact; the 3 extra grep hits are
  docstring prose, not marks.
- New-wave date hygiene: every runtime date in the ~60 new tests is
  relative-and-fresh or fixed-vs-fixed; no new member of E2's bomb table.
- Assertion discipline: census reproduced E2's baseline numbers exactly
  (30 / 1,742 at cd12bc3~1), HEAD = 30 / 1,920 — new tests are
  equality-pinned; `len>0` count unchanged at 13.
- Personio order-dependence guard still present and still scoped correctly
  (TestPersonio.setup_method :385-387 resets `_last_request_ts`); no new
  personio tests appeared outside the guarded class.
- TestTitleSearchBudgetWiring pins the C5 wiring gap E2/D1 flagged
  (budget cell → main call only, lag pass gets none) — a former
  **k-swallowing blind spot now covered behaviorally.
- TestTsStrikeCap / TestBlockedTwinReservation / TestForeignReqIdCardServesNobody:
  real compose_join/join_by_title/phase_title_search calls with exact-equality
  pins on served-card identity — strong tests, no date surface.
