# Coverage gaps on the S9-changed surface — untested-branch hunt (E3)

Auditor: S9-E3 (independent, read-only). Scope: `ingest/jobsearch/corroborate.py`,
`ingest/jobsearch/sources/linkedin_guest.py`, `scripts/board_dump.py`,
`scripts/gha_board_watch.py`; suite `ingest/tests/` (1055 passed, 21 deselected —
live-API marks — full run green, 43.9 s).

## Measurement method (and the scripts.* adaptation)

Branch coverage via `pytest --cov-branch --cov-report=term-missing`, run from
`ingest/`. The two scripts are NOT a package — tests load them with
`importlib.util.spec_from_file_location("board_dump"/"gha_board_watch", SCRIPT)`
(test_board_dump.py:36-38, test_board_watch.py:37-38, test_s9_titlesearch.py:40-49),
so plain `--cov=scripts.board_dump` measures nothing. Adapted to the module names
the tests actually register: `--cov=board_dump --cov=gha_board_watch` — coverage
then reports by file path and every line/branch below is real. All missing-line
numbers below were re-read against the source and cross-checked against the test
files (execution-covered ≠ behavior-pinned — see Finding 2).

| file | stmts | miss | branches | partial | **cov** |
|---|---|---|---|---|---|
| jobsearch/corroborate.py | 268 | 9 | 100 | 7 | **96%** |
| jobsearch/sources/linkedin_guest.py | 129 | 8 | 42 | 4 | **93%** |
| scripts/board_dump.py | 629 | 102 | 206 | 17 | **84%** |
| scripts/gha_board_watch.py | 624 | 106 | 242 | 24 | **83%** |
| TOTAL | 1650 | 225 | 590 | 52 | 86% |

S9-new code specifically: corroborate predicate API + search_title + multiset
tier + join_population ≈ **97%** (3 dark guards, all dead/vacuous — Finding 9);
phase_title_search ≈ **95%** (5 stmts + 1 partial dark); finish titlesearch gate
≈ **89%**; watch C5 fallback block (354-421) ≈ **79%** (14 stmts + 2 partials
dark — every bounded/edge path); **--refetch-similar 0%** (7/7 stmts dark);
job_key C4 collapse 100% but its ingestion-dedup consumers dark (Finding 10).

## Findings

### [P2] Finish-gate meta-drift hole unpinned: done=true + unprobed req never tested
- Evidence: board_dump.py:1073-1082 — the gate trusts `ts_meta["done"]` alone;
  TestFinishTitleSearchGate (test_s9_titlesearch.py:487-551) has exactly three
  fixtures: incomplete+unprobed→not_checked, complete+probed→no_match,
  absent→pre-S9. The fourth cell — **meta says done, a req has NO terminal line**
  — is never constructed; that is precisely the drift case A4 proved live
  (JR2013322 ships no_match unprobed). Related dark arcs: ts-meta corrupt →
  `pass` (1017-1018) and the ts-state non-terminal-line filter back-edge
  (1022->1021 — no finish test ever puts a blocked/error line in the state file;
  only absent-line reqs are exercised).
- Why it matters: a regression that makes `done` computation or the per-req
  terminality check wrong ships **no_match for unprobed reqs** (wrong data, the
  B5 violation the gate exists to prevent) with a green suite.
- Fix: one RED test — ts_meta `{"done": true}`, req without terminal line →
  assert `not_checked` (fails today; pins A4's P1 fix).

### [P2] Sibling-dup test fake ignores known_ids — in-batch refresh is execution-covered but behavior-unpinned, and its comment claims an assertion it doesn't make
- Evidence: board_dump.py:668 `known_ids.add(str(h.get("id")))` is NOT in the
  missing-lines report (it executes), but test_s9_titlesearch.py:446-451 — the
  fake's `search_title` returns `[the_card]` iff `calls["n"] == 1` **regardless
  of `known_ids`**, so deleting line 668 leaves the suite green (C2 found the
  mechanism; confirmed here at fake level). Worse: the comment at :462 says
  "and the second probe SAW the card id in known_ids" while the assertion at
  :466 checks **state statuses only** — and `_TsProvider.known_ids_seen`
  (test_s9:318,323) is collected by a recorder that **no test ever reads**.
- Why it matters: without the refresh, sibling reqs double-append the same card
  to li_index → duplicate cards, double detail fetches, join-side pollution —
  silent wrong-data class. Coverage % overstates pinning here.
- Fix: make the fake respect `known_ids` (return the_card iff id ∉ known_ids)
  and assert `known_ids_seen[1] >= {"50"}`.

### [P2] The two production seams of C5 are dark at run_watch level: budget cell unpinned + `e["signals"] = s` never executes
- Evidence: gha_board_watch.py:911-912 passes
  `title_search_budget=[TITLE_SEARCH_MAX]` — TestRunWatch/TestRecorroborate/
  TestBacklogDrains stub `corroborate_new` with `**k`-swallowers
  (test_board_watch.py:470-474, 644-647, 692+); grep confirms
  `title_search_budget` appears ONLY in direct corroborate_new tests
  (test_s9:628,658,709). Deleting the kwarg = C5 silently off in production,
  suite green (D1's finding — coverage-confirmed). AND watch.py:916
  (`e["signals"] = s`, main-path attachment) is in the missing report — no test
  ever attaches a signal to an enriched record on the main path (TestRecorrobo-
  rate only exercises the lag pass with `enriched == []`).
- Why it matters: a regression in either ships missing applicant signals /
  disables the whole fallback silently (digest under-reports; the lag pass
  partially masks it next runs).
- Fix: a run_watch-level recorder fake asserting kwargs on the main call (cell
  present, == [TITLE_SEARCH_MAX]) and absent on the lag call; one run_watch
  test with corroborate_out={"JR1": sig} asserting newposts.jsonl last line has
  `signals`.

### [P2] phase_title_search's details plumbing (req_dates/req_locations) is never tested with non-empty details — join-population parity unpinned at phase level
- Evidence: board_dump.py:582 (`details[d["reqId"]] = d`) and :596
  (`req_locations[rid] = loc_str`) are both missing — every TestPhaseTitleSearch
  and TestFinishTitleSearchGate fixture seeds an EMPTY `.details.jsonl`
  (test_s9_titlesearch.py:349, 500). join_population's parity claim (design
  review finding 8: titlesearch and finish must agree via req_dates +
  req_locations) is unit-tested (test_parity_with_two_step_join) but the PHASE
  never passes anything but `{}`/`{}`.
- Why it matters: a regression dropping the details load (or passing empty
  dicts) drifts the no_match population between titlesearch and finish → the
  wrong reqs get probed / the gate answers for a different population — silent
  wrong-data class (the A4 drift family).
- Fix: seed one details row (startDate + location) in a phase_titlesearch test
  and assert the provider's queried population excludes details-joined reqs.

### [P2] --refetch-similar: 0% coverage (7/7 statements) — A5's predicate completely unpinned
- Evidence: board_dump.py:351-357 dark; `_det_args` hard-codes
  `refetch_similar: False` in every test (test_board_dump.py:459, 560); grep
  finds no `refetch_similar=True` anywhere in tests/. The S8-F list-based
  staleness predicate (line 352-354, the exact bug A5 proved count-vs-list on)
  has zero execution.
- Why it matters: a regression back to count-based staleness (the original
  no-op) or an over-broad predicate re-fetches nothing/everything silently —
  stale similarJobs lists ship to CSV/edges.
- Fix: two-case test — settled row lacking the list → re-fetched, last-wins
  replaces; row WITH the list → untouched.

### [P2] Watch C5 fallback edge matrix: ~21% of the block dark — breaker, deadline, budget-tail, empty-title, both exception swallows, served-dup guard, jr==rid serve
- Evidence (gha_board_watch.py, all in the missing report): 364 (budget ≤ 0 or
  none-unmatched → return), 371-373 (mid-loop deadline stop), 375-377
  (TITLE_SEARCH_BREAKER), 380 (empty title → no budget consume), 387-388
  (search exception → consecutive_blocked), 397-398 (fetch_signals exception →
  silent continue), 401 (no matched sig / card already served), 406-407
  (**jr == rid reqId-exact serve**), 412->415 (rid already served), 416->421
  (n_ts == 0 → no summary line). D1 enumerated these as unpinned; coverage now
  confirms every one never executes.
- Why it matters: mixed classes — breaker/deadline/budget misses are B5-safe
  capability loss, but **406-407 and 401/412->415 are 1:1/misattribution
  guards** whose regression attaches a sibling's card to the wrong req (wrong
  applicant counts) with a green suite.
- Fix: the three cheapest pins are jr==rid serve, served-dup guard, and a
  2-block breaker test.

### [P2] No cross-tier finish fixture: the Wave-A P0 composition is unpinned end-to-end (cross-ref, not re-derived)
- Evidence: corroborate.py:619 `used_cards` starts empty and join_by_title is
  never told about join_by_req_id's decisions (board_dump.py:1042-1046) — the
  mechanism A1/A2/A3/C2 confirmed with live data (50 shared-URL groups, 54
  misattributed rows). Test-side: TestFinishJoin (test_board_dump.py:243+)
  drives reqId-tier and title-tier populations that don't overlap; no test
  feeds phase_finish a card that is BOTH reqId-exact for one req and
  title/multiset-joinable for another. (C2's finding; verified here that no
  such fixture exists in test_board_dump.py or test_s9_titlesearch.py.)
- Why it matters: this is the highest-blast-radius gap in the suite — the fix
  wave needs a pin or the P0 can silently regress.
- Fix: cross-tier fixture — reqId-served req + sibling title card → assert the
  card is NOT re-served to a second req (RED until the P0 fix lands).

### [P3] Both main() CLI dispatchers are completely dark (62 + 59 statements)
- Evidence: board_dump.py:1200-1261 + 1265 and gha_board_watch.py:1100-1158 +
  1162 — zero tests invoke either main(); test_cli.py doesn't cover these
  scripts. The S9-relevant flags (--title-search-batch, --refetch-similar,
  --phase titlesearch choice) and the watch's WATCH_RESULT/env plumbing,
  unreadable-config exit-0, label filtering, per-watch crash isolation are all
  unexecuted.
- Why it matters: failure mode is a LOUD crash at runtime (argparse typo /
  dispatch regression), not wrong data — but a `--phase` typo ships to the GHA
  workflow before anyone notices.
- Fix: two smoke tests with monkeypatched sys.argv + tmp WATCH_DIR/out-dir.

### [P3] Coverage-guided dead/vacuous guards in the S9 code (verified by execution)
- corroborate.py:650-652 — the multiset tier's seniority-set guard is
  **structurally vacuous**: the tier only compares pairs whose token multisets
  are EQUAL (dict lookup at :649), and equal multisets ⇒ identical seniority
  token presence (verified 5/5 adversarial pairs + a live join demo: "Senior
  Engineer" ↔ "Engineer Senior" joins via multiset with the guard never
  consulted). Line 652 uncovered confirms. The protection is real but comes
  from multiset completeness, not the guard; the docstring (:632-633)
  over-credits the guard.
- corroborate.py:595 `if key:` — dead guard: `job_key` returns at minimum
  `"||"` (verified `job_key("","") == '||'`, truthy), so the branch is never
  false.
- corroborate.py:161 — verbatim_match's no-intersection guard is a
  **ZeroDivisionError guard** (p=r=0 → 2·0·0/(0+0)); untested but its removal
  crashes loudly, not silently.
- board_dump.py:826-827 — unreachable: `locations` is empty only when
  `primary` is falsy, which requires `locationsText` falsy too (:823), so the
  `if not locations and r.get("locationsText")` branch can't fire.
- board_dump.py:234-238 `_append_jsonl` — dead code (no callers; watch has its
  own).
- gha_board_watch.py:196->199 — `_locations_of`'s `if info:` is always true
  from its only call site (:229-230 guards it); the real dark edge is :201
  (info present but no location fields → locationsText fallback).

### [P3] Error/edge long tail unpinned across both scripts (loud-failure or self-healing class)
- board_dump.py: 262-273 (phase_list ValueError/RuntimeError/generic ladder),
  399/403 (batch progress/remaining prints), 436-437 (corrupt index meta →
  pass), 444-445 (index mode-switch re-open), 491 (no-index-yet print),
  505->526 (corroborate with 0 todo cards → straight to join preview),
  573-579 (titlesearch no-list/no-signals guards), 627->685 (titlesearch
  idempotent re-run: empty batch → meta recompute only), 737-740/770-773/
  778-780 (tagfacets page-0/sub-page/capped-sub errors), 849 (detail-error
  honest-locations row), 835-836/857-858/872-873/894-895/926-927 (all
  `_derive_csv_row` ValueError guards: bad startDate/deadline/li_date),
  212-213 (deadline parse), 967-968 (finish no-list guard), 999-1000 (corrupt
  index meta in finish), 1175-1182 (facets-census report block).
- gha_board_watch.py: 97-98/118-119 (env-parse fallbacks), 160-161 (corrupt
  JSONL line — the WATCH's corrupt-tail tolerance, unlike board_dump's
  which IS tested), 184-185 (facet ValueError), 267->265 (blank-title row in
  window match), 276-278 (window 0-match early return), 459-467 (zoneinfo-less
  DST fallback), 514-515 (`_iso_date`), 648 (start-date channel rid not in
  prior/current), 688 (refetch empty externalPath), 778 (digest NEW overflow >
  25), **802-813 (`_send_alerts` entire body — every run_watch test stubs
  it)**, 846-847 (fail-summary GITHUB_STEP_SUMMARY write), 855-857 (list crash
  → "failed"), 961->1002 (budget exhausted → lag pass skipped), 969-970
  (bad first_seen), 974 (just-corroborated pop — signals always empty when the
  lag pass runs in tests), 981->979, 992-993 (lag-pass exception), 1071
  (leg-cap print).
- linkedin_guest.py: 202-204/218-220 (later-page HTTP/Connection error →
  partial-result break), 229/232 (fetch() id / **job_key dedup — the C4
  ingestion-dedup seam**, B3's half-done pin), 254-255 (detail exception →
  card kept).
- corroborate.py: 273 (`_applicant_censored(None)` → False), 454 (partitioned
  max_cards break), 519-520 (on_record checkpoint exception swallow),
  586-587 (_proximity malformed date), 642->637/648 (multiset empty-key
  guards — reachable only with titles lacking any 2+ char alnum token).

## Verdict

**0 P0 · 0 P1 · 7 P2 · 3 P3** (aggregated classes). Coverage is
volume-healthy but distribution-skewed: the library surface (corroborate 96%,
linkedin_guest 93%) is solid; the two stateful scripts (84%/83%) concentrate
225 dark statements + 52 partial branches exactly on the S9 risk classes —
state-machine edges (gate drift, in-batch dedup, breaker/deadline/budget,
refetch staleness), both CLI dispatchers, and error ladders. Critically,
several S9-critical lines are **execution-covered but behavior-unpinned**
(sibling known_ids refresh, gate done-flag, budget-cell wiring) — the suite's
fakes bypass the very contracts the S9 design added.

## Ranked untested-branch inventory (by blast radius)

| # | Branch (file:line) | Class | If regressed, ships… | Reachability |
|---|---|---|---|---|
| 1 | finish gate done=true + unprobed (board_dump:1073-1082; fixture absent) | P2 wrong-data | **no_match for unprobed reqs** (B5 violation) | live today (A4: JR2013322) |
| 2 | cross-tier used_cards composition (corroborate:619 + board_dump:1042-46; no fixture) | P2 wrong-data | misattributed applicants + dup URLs | live today (Wave-A P0: 54 rows) |
| 3 | in-batch known_ids refresh (board_dump:668; fake ignores it) | P2 wrong-data | duplicate index cards → join pollution | sibling reqs = 8/192 rate (design) |
| 4 | multiset-tier 1:1 / seniority stamp path — covered, but C3's zero-rows question means the **empty outcome** is the pinned one; the guards that keep it honest (652) are vacuous, so a future predicate change (e.g. stopword-stripped keys) would silently enable misjoins | P2 latent wrong-data | seniority-blind multiset joins | only on predicate change |
| 5 | C5 fallback jr==rid serve + served-dup guard (watch:406-407, 401, 412->415) | P2 wrong-data | sibling's card on the wrong req | run #4 had 4 fallback matches |
| 6 | phase_title_search details→join_population parity (board_dump:582,596) | P2 wrong-data | titlesearch probes a different population than finish answers for | any details-bearing dump |
| 7 | run_watch budget-cell wiring + e["signals"] attach (watch:911-912, 916) | P2 silent capability/data loss | fallback off / signals missing from feed | every production run |
| 8 | --refetch-similar staleness predicate (board_dump:351-357) | P2 stale-data | stale similarJobs lists → wrong edges | on every similar-capture change |
| 9 | C5 fallback breaker/deadline/budget-tail/empty-title (watch:364-380) | P2→P3 missed matches | fewer matches, B5-safe | blocked day / long runs |
| 10 | watch corrupt-tail tolerance (160-161) + _send_alerts (802-813) + lag-pass edges (961->1002, 974, 992-993) | P3 | alert/durability regressions, loud or self-healing | crash windows / budget days |
| 11 | both main() dispatchers (board_dump:1200-1265, watch:1100-1162) | P3 loud crash | CLI misuse discovered at runtime | operator error only |
| 12 | _derive_csv_row ValueError guards + detail-error row (827-927 passim) | P3 loud/blank | blank cells (ValueError would crash) | malformed Workday data |
| 13 | dead/vacuous guards (corroborate:161,595,650-652; board_dump:826-827,234-238; watch:196->199) | P3 dead code | nothing (misleading docs) | never |

## Test-to-code ratio honesty (code-lines = non-blank/non-comment/non-docstring, AST-counted)

| file | code-lines | attributed test-lines | ratio | verdict |
|---|---|---|---|---|
| corroborate.py | 400 | 608 (test_corroborate 485 + s9 spans 123) | **1.5:1** | proportional |
| linkedin_guest.py | 184 | 204 (test_sources LinkedIn 196 + s9 job_key 8) | **1.1:1** | thinnest, but surface is small; dedup/error paths dark |
| board_dump.py | 922 | 1513 (test_board_dump 1278 + s9 spans 235) | **1.6:1** | volume fine; S9 edges + CLI + refetch dark |
| gha_board_watch.py | 770 | 1215 (test_board_watch 1127 + s9 span 88) | **1.6:1** | volume fine; C5 production seams + alerting dark |

Conclusion: the S9 surface IS tested proportionally to its size — but NOT
proportionally to its RISK: the 5 branches that can ship wrong data silently
(rows 1-8 above) sit exactly where the suite's fakes stub the contract away,
while high-volume low-risk parsing/formatting code absorbs the test budget.

## Quick wins — 10 cheapest tests closing the highest-blast-radius gaps

1. RED pin for the gate hole: ts_meta `{"done": true}` + req with no terminal line → assert `not_checked` (fails today; pins A4 P1 fix).
2. Rewrite the sibling-dup fake to respect `known_ids` and assert `known_ids_seen[1] ⊇ {"50"}` (pins board_dump:668; delete the misleading comment at test_s9:462).
3. run_watch recorder test: main corroborate_new call receives `title_search_budget == [watch.TITLE_SEARCH_MAX]`; lag call receives no cell.
4. Seed one details row (startDate + location) in TestPhaseTitleSearch → assert the probed population reflects details-driven join parity (board_dump:582,596).
5. `--refetch-similar` two-case test: list-less settled row re-fetched (last-wins), list-bearing row untouched (board_dump:351-357).
6. C5 fallback jr==rid serve test: hit card whose detail carries the probing req's own reqId → `out[rid]` (watch:406-407).
7. C5 fallback served-dup guard: same card served twice → second serve skipped, no double fetch (watch:400-401, 412->415).
8. C5 fallback breaker: monkeypatch TITLE_SEARCH_BREAKER=2, all searches raise → exactly 2 searches, budget decremented twice, no summary crash on n_ts=0 (watch:374-377, 416->421).
9. search_title URL pin (B3's ask): assert fetch_text called ONCE with `keywords=<stripped title>`, `location`, `start=0`, and NO `sortBy` (mirror test_corroborate's URL-pinned slice test).
10. Cross-tier finish fixture: reqId-served req + sibling title-matching card → assert single serve / no misattribution (RED until Wave-A P0 fix; pins it).

(Bonus beyond 10, still cheap: main() argv smoke tests ×2 — closes ~120 dark
statements; corrupt ts-meta → ts_done False; `_send_alerts` real-path test with
a tmp WATCH_DIR; phase_title_search idempotent re-run with empty todo.)

## What I checked and found CLEAN

- The suite is green and fast (1055 passed / 43.9 s); no flaky or collection issues; branch coverage measurable for all four files after the module-name adaptation.
- S9 core happy paths are genuinely pinned: search_title's 4-contract tests (verbatim filter incl. near-miss + foreign company, known_ids exclusion, exceptions-as-values, empty→blocked_empty); multiset tier's 6 tests (order/punctuation variants join + `match_tier` stamp, job_key tier precedence, greedy 1:1, stopword distinction, seniority-mismatch no-join); join_population parity (unit); li_location matrix; job_key C4 whitespace (2 tests); phase_titlesearch's 7 tests (hit/no_card/blocked-retry/breaker/resume-terminal/meta); finish gate's 3 fixture cells (the core gate logic IS tested — only the drift hole isn't); corroborate-picks-up-titleSearch-cards; C5's 4 direct tests (match, budget-bound, lag-pass-no-search, foreign-reqId-serves-nobody).
- _window_match (the S9 refactor) is well covered by TestCorroborateNew: title-key match via REAL job_key, reqId-exact override, foreign-reqId, blocked-index no-op, DETAILS_MAX bound, empty-rows, budget-exhausted — plus cfg threading.
- phase_corroborate's resume machinery fully pinned: blocked-card retry, on_record checkpoint crash-survival, offset resume + dedup, done-skip, page-0-blocked meta, partitioned-mode call + blocked-page-0 meta; phase_details 3-strike (retry + attempts accumulation + settled-skip + no-list guard) pinned; CSV v2.1/v2.3 derivation rules pinned (earliest-evidence both directions, censored seed boundary, deadline fallbacks, snapshot-date).
- The 9 missing statements in corroborate.py are all guards (None/empty/exception) — none on a matched-data path; the 8 in linkedin_guest.py are all in the legacy `fetch()` path or later-page degradation, not in the corroborate path (fetch_detail/fetch_signals/_parse_* are covered).
- Verified-by-execution negative results: `job_key` never returns falsy; equal token multisets always imply equal seniority sets (so the multiset tier cannot seniority-misjoin today); disjoint-title verbatim pairs would ZeroDivisionError without the :161 guard (crash-loud, not silent).
- No test outside tests/ (probe scripts s9_title_probe.py / s9_port_probe.py exist in repo root but are not part of the suite — they duplicate production logic unpinned by CI, noted by B3 already).
