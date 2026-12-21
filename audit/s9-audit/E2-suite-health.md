# E2 — Whole-Suite Health (flakiness, time bombs, order dependence, deselections)

Auditor: S9-E2r (re-dispatch after timeout). Scope: the whole suite under
`ingest/tests/` (baseline 1,055 passed / 21 deselected, ~39s). All runs from
`/home/z/my-project/job-sourcing-research/ingest`. READ-ONLY; scratch in /tmp.

## Suite reproduction (evidence base)

- Run #1: `python3 -m pytest -q -rs --durations=15` → **1055 passed, 21
  deselected in 38.79s** (baseline reproduced exactly).
- Run #2 (same order): **1055 passed, 21 deselected in 38.88s** — identical.
- 5 biggest files in isolation: board_dump 74, board_watch 81,
  freekey_ext 66, freekey 32(+6 deselected), s9_titlesearch 39 — all pass,
  same counts as in-suite. Same 5 files as one group in REVERSED order:
  **292 passed, 6 deselected** — identical. No pass/fail flips anywhere.
- Live tests were NOT executed (they hit real APIs; static analysis only).

## Findings

### [P2] One test sleeps 25.0 real seconds — 64% of total suite wall time
- Evidence: durations run #1 — `25.00s call
  tests/test_sources_new3.py::TestPersonio::test_fetch_falls_back_to_html_on_404`;
  suite total 38.79s (file alone: 25.53s of 25.53s+0.5 → see isolation run).
- Mechanism: `jobsearch/sources/personio.py:40` `_MIN_SPACING_S = 25.0`
  (global pacer, comment: "≥25s spacing (11s verified insufficient)");
  `_fetch_slug` (:181-191) enters `_Pacer()` for the XML fetch and, on 404,
  enters a SECOND `_Pacer()` for the HTML fallback → `Pacer.__enter__`
  (:69-71) sleeps `25 − elapsed` in real time. The test
  (test_sources_new3.py:431-445) monkeypatches `personio.fetch_text` but
  NOT the pacer clock — unlike its sibling
  `test_pacer_enforces_global_spacing` (:456-462) which fast-forwards
  `personio.time`.
- Why it matters: the suite's "~39s" budget is ⅔ one sleep; every CI run,
  every audit re-dispatch (this round burned it twice), every operator gate
  pays 25s. Latent coupling: `_last_request_ts` is module-global state;
  `TestPersonio.setup_method` (:385-387) resets it ("so sleeps don't
  cascade") — the guard exists ONLY in that class. Any new personio test
  outside TestPersonio, or a future second paced call in another test,
  re-adds 25s silently (order-dependent SLOWNESS, not failure).
- Suggested fix (concrete): in test_fetch_falls_back_to_html_on_404 add
  `monkeypatch.setattr(personio, "_MIN_SPACING_S", 0.0)` (or the
  clock fast-forward used by :459-461). Suite → ~14s.

### [P2] No session-level network block — "offline by convention" only
- Evidence: `tests/conftest.py` (43 lines) has no autouse socket/requests
  guard; no `requests_mock`/`responses`/`respx` anywhere in the repo
  (grep). Every one of the 1,055 tests stays offline only by individually
  monkeypatching the correct module-bound seam.
- Seam census (grep-verified, all present and correct):
  `fetch_json`/`fetch_text` patched on each source module (greenhouse,
  lever, smartrecruiters, ashby, workday, wttj, hn_whos_hiring,
  personio …); `zenrows_fetch_text/_json` (ziprecruiter, glassdoor,
  usajobs); `workday._page` / `workday.detail_payload` (board_dump,
  board_watch, 20+ sites); `corroborate.fetch_text` (search_title /
  fetch_signals); `alerts_mod.requests.post`; `transport.requests.*`;
  `ZAI_MOCK` env for the node LLM subprocess (test_llm_seam).
  Scripts board_dump.py / gha_board_watch.py import NO HTTP client
  directly — all network routes through `workday` + `corroborate`
  (verified: no `requests.` calls in either script).
- Why it matters: this is exactly the class that produced the past
  "~50 real GETs via a missed monkeypatch seam" incident. A refactor that
  swaps one `fetch_text` call for a direct `requests.get` (or a new test
  exercising an unpatched path) ships green and quietly hits the network —
  in CI (GHA runners have network) and locally. The per-test discipline is
  currently complete, but nothing ENFORCES it.
- Suggested fix: ~10-line autouse fixture in conftest.py —
  `socket.socket.connect` raising unless `request.node.get_closest_marker
  ("live")`. Turns the convention into a contract; live tests keep working.

### [P2] The 21 live tests are never run by CI — and CI itself is dormant
- Evidence: `ingest/pyproject.toml:33` `addopts = "-m 'not live'"`;
  `.github/workflows/ci.yml:59` runs plain `python3 -m pytest -q` (the
  addopts apply) → CI NEVER selects live tests. No other workflow invokes
  pytest. `-rs` does not even list them (deselected ≠ skipped).
- Enumeration of the 21 (`pytest -m live --collect-only -q`):
  test_live_api.py ×7 (remotive, search_all-degrades, wttj, personio,
  careerjet-referer, usajobs-zenrows-fallback, aggregator-trust),
  test_sources_freekey.py ×6 (adzuna, jsearch, usajobs, findwork, jooble,
  careerjet), test_sources_ats_as.py ×2 (smartrecruiters, ashby),
  test_sources_ats_gl.py ×2 (greenhouse-stripe, lever-spotify),
  test_sources_p0.py ×2 (workable, wellfound), test_sources_hn.py ×1
  (algolia auto-discover), test_sources_jobspy.py ×1 (indeed).
- Would they pass if selected? (static; NOT executed): keyless public-API
  tests (greenhouse, lever, smartrecruiters, ashby, hn-algolia) plausibly
  pass with network; key-requiring ones (adzuna/jsearch/usajobs/findwork/
  jooble/careerjet/zenrows-fallback/wttj-env-creds/aggregator) need
  `ingest/.env` — absent on the public mirror (D4) → would fail there;
  locally they are the operator's manual smoke suite. The marker design
  itself is correct and documented (pyproject marker + per-file
  docstrings) — the gap is rotation: nothing ever runs `-m live` on a
  schedule, so source-API drift is detected only in production.
- Compounding: ci.yml's own header states GHA budget is exhausted until
  2026-10-01 and the trigger is PR/dispatch-only → the ENTIRE suite's CI
  backstop is currently dormant; local pytest remains the primary gate.
- Suggested fix: a `workflow_dispatch`-only `live-smoke` job (post-Oct)
  or a documented monthly local `pytest -m live` ritual; at minimum a
  README/DEVELOPMENT.md line stating live tests are never CI-run.

### [P2] postingAgeDays: the suite PINS the production time-drift (B2r cross-ref)
- Evidence: `scripts/board_dump.py:828` `today = date.today()` feeds
  `postingAgeDays` (:831-834) even when `snapshot_date` is supplied
  (daysOnMarket correctly uses `snapshot`, :855/:891).
  `tests/test_board_dump.py:1056-1062` deliberately asserts the drift:
  `assert row["postingAgeDays"] == (_d.today() - _d(2026, 9, 8)).days`
  with the comment "postingAgeDays stays the CURRENT-epoch age …
  semantics documented".
- Why it matters: this is B2r's production finding seen from the test
  side — the CSV column drifts +1 day per wall-clock day until the next
  regeneration, and the test ENCODES that as contract. It never breaks
  (it recomputes today), so the suite cannot catch the drift; fixing B2r
  in production requires consciously updating this pin.
- Suggested fix: when B2r is fixed (postingAgeDays from snapshot), flip
  the pin to `== (snapshot − start)` and keep a regression test asserting
  postingAgeDays == daysOnMarket when snapshot == today (the
  `test_snapshot_date_defaults_to_today` at :1158-1163 already models
  the invariant).

### [P3] Time-bomb residues (full inventory in the table below)
- `tests/test_ops_primitives.py:156` — Retry-After HTTP-date fixture
  `datetime(2030, 1, 1)` with `assert ms > 0`: **breaks after 2030-01-01**
  (3.3-year fuse; trivial to make relative like its sibling :166).
- `tests/test_board_dump.py:54` — `_TODAY = _dt.date.today()` is module
  import-time state vs `date.today()` evaluated at test run
  (board_dump.py:828): a 1-day skew arises iff the suite spans local
  midnight between collection and `test_metadata_derived`
  (:135 asserts `postingAgeDays == 1` from `_YESTERDAY`). Window is
  seconds per night; theoretical flake only.
- Watch lag-pass horizon (`scripts/gha_board_watch.py:963`,
  `today.toordinal() − RECORROBORATE_DAYS(2)`): tests that seed
  newposts rows with hardcoded `first_seen: "2026-09-01"/"2026-09-10"`
  (TestB6ErrorRetry :797-818, :774-775) already age out of the horizon
  (today 2026-09-16 > 09-14) — they stay green only because
  `corroborate_new` is stubbed with a `**k`-swallower; the lag pass
  silently selects fewer rows over time. Not a failure, but any future
  test that wants lag-pass coverage MUST use relative `first_seen`
  (the dedicated TestRecorroborate :618-659 correctly uses `today`).

### Time-bomb inventory table
| # | Test / site | Date source | Verdict |
|---|---|---|---|
| 1 | test_board_dump.py:1062 postingAgeDays pin | recomputes `_d.today()` vs fixed 2026-09-08 | never breaks; PINS prod drift +1/day (P2 above) |
| 2 | test_ops_primitives.py:156 test_http_date | fixed future 2030-01-01 | **breaks after 2030-01-01** (P3) |
| 3 | test_board_dump.py:54/135 `_TODAY`+`_YESTERDAY` | import-time today vs run-time today | flake only if suite spans local midnight (P3) |
| 4 | test_sources_freekey_ext.py:97,115,133,150,231,322,372 date_filter fixtures | `date.today() − 2d` (runtime) | CLEAN — comments cite the fixed 2026-09-08 rot (S7-B3 A7) |
| 5 | test_reposts.py:180-249 old/recent ghosts | `date.today() − 45/5/60d` | CLEAN |
| 6 | test_cli.py:186-187 old/recent | `date.today() − 45/10d` | CLEAN |
| 7 | test_gha_drain.py:87, test_gha_name_backfill.py:203 yesterday | `date.today() − 1d` | CLEAN |
| 8 | test_board_watch.py:618-659 TestRecorroborate | `first_seen = today`, horizon today−2 | CLEAN (relative) |
| 9 | test_board_watch.py:670-679 backlog drain | `today` | CLEAN |
| 10 | test_board_watch.py:1448 enrichment first_seen | `date.today()` | CLEAN |
| 11 | test_corroborate / test_s9 card+startDate fixtures | fixed strings, compared only to fixed strings / explicit snapshots | CLEAN (posted_time_ago is passthrough-only, corroborate.py:509; date derives from card["date"], :501) |
| 12 | test_board_dump.py:1052-1163 v2.1/v2.3 + deadline tests | explicit `snapshot_date` param | CLEAN |
| 13 | RUN_DATE = date(2026,9,13) pure detector tests (:850+) | fixed, passed explicitly | CLEAN |
| 14 | watch B6/backlog fixtures first_seen 2026-09-01/09-10 vs horizon today−2 | hardcoded ages out | vacuous-by-date for lag pass (P3 note above), never fails |

### [P3] Wellfound tests pay 2 × 2.00s of production sleep
- Evidence: durations #3/#4; `jobsearch/sources/wellfound.py:191`
  `time.sleep(2)` ("let Next.js write __NEXT_DATA__ to the DOM") executes
  inside the mocked-playwright flow of
  test_sources_p0.py::test_wellfound_uses_role_specific_url /
  test_wellfound_fetch_with_mock_returns_jobs. ~10% of suite time.
- Fix: `monkeypatch.setattr(wellfound.time, "sleep", lambda s: None)` in
  those two tests (the sleep is load-bearing only for a real browser).

### [P3] Weak-assertion census and worst-5
- Census (rg over tests/): **1,742 exact-equality** vs 30 `is not None`,
  63 bare-truthiness, 13 `len(...) > 0`, 375 `in` / 74 `not in`
  (membership with concrete operands) → ~6% weak; overall the suite is
  strongly equality-pinned.
- Worst-5 high-value (each cross-checked, most corroborate E1/D1/B3):
  1. test_s9_titlesearch.py:436-466 `test_sibling_double_append_prevented`
     — the fake's `search_title` returns `[]` unconditionally on call 2,
     so `known_ids` consultation is never required; the
     `known_ids_seen` recorder (:450) is collected by NO assertion; the
     comment at :462 claims a check that is not made. Survives deleting
     board_dump.py:668 (E1 proved by mutation).
  2. test_s9 seniority-guard test — pair has UNEQUAL token multisets, so
     the multiset-tier seniority guard is never consulted (vacuous; E1
     verified); also E3 proved equal multisets always imply equal
     seniority sets (guard itself vacuous in production).
  3. test_board_watch.py:1295-1296 (and :790) — `corroborate_new`
     stubbed as `lambda *a, **k: {}`: swallows the S9 `title_search_budget`
     kwarg; deleting gha_board_watch.py:912's wiring stays green (D1/E1).
  4. search_title tests (test_s9 :202-227) — fake `fetch_text`/page seam
     never asserts the request URL/params (keywords, start=0, no sortBy);
     the URL contract is unpinned (B3).
  5. test_corroborate.py:269 `assert p.cfg is not None` (construction
     smoke) and test_cli.py:91 `assert run["finished_at"]` (truthy-only
     on a run-lifecycle field that has an exact ISO shape to check).

### [P3] Runtime profile (durations=15)
- Top-5: (1) 25.00s Personio 404-fallback (P2 above); (2) 2.01s
  llm_seam timeout-kills-process-group (deliberate, robust); (3)+(4)
  2.00s ×2 wellfound (P3 above); (5) 0.40s board_watch full-pagination
  dedup wrap. Everything else ≤0.30s. Post-fixes the suite would run
  ~10-14s.

## Verdict

**0 P0 / 0 P1 / 4 P2 / 4 P3.** The suite is deterministic and
order-independent (two identical full runs; isolation and reversed-order
group runs identical; all writes confined to tmp_path), the historical
S7 time-bomb class has been properly de-fused with runtime-relative
fixtures, and the assertion discipline is strong (94% exact-equality).
The real exposures are operational: 64% of the wall clock is ONE
unmocked 25s pacer sleep, offline-ness is enforced only by per-test
convention (the exact class of the past ~50-real-GET incident), the 21
live tests are never run by CI (which is itself dormant until Oct), and
the B2r postingAgeDays drift is not merely unpinned — it is pinned AS
contract.

## What I checked and found CLEAN

- Order dependence: two full-suite runs identical; 5 biggest files in
  isolation match in-suite counts exactly; the same 5 run as a group in
  reversed order identical (292/6). Module-global mutable state census:
  `personio._last_request_ts` (reset in TestPersonio.setup_method:385-387),
  `wttj._env_cache` (reset in TestWTTJ.setup_method:42-43) — both guarded;
  no other cross-test module state found in jobsearch/ or the scripts.
- Env-dependence / writes: every test write goes through tmp_path-derived
  paths (`wdir`, `out`, `tmp_path` fixtures; conftest db_path/store/cfg);
  zero writes to real `ingest/data/`; no `os.chdir` anywhere in tests;
  test_workflows.py only READS ../.github/workflows. (The stray
  `ingest/.coverage` file is a prior agent's coverage run, not a test
  artifact.)
- Deselection mechanics: exactly 21 `@pytest.mark.live` marks (grep) ==
  21 collected under `-m live` == 21 deselected; marker declared in
  pyproject with a docstring; no accidental non-live skips — `-rs` shows
  zero SKIPPED tests in the default run (all 1,055 pass, none skip).
- Network seams: complete per-module patch census (see P2 finding) — no
  test file exercises a requests-importing module without a patch on the
  exact seam that module's code path uses; llm subprocess fully mocked
  via ZAI_MOCK on every test that spawns it; corroborate search_title and
  fetch_signals both route through `corroborate.fetch_text` (patched).
- Time bombs: full inventory table above — every date-sensitive test
  either uses runtime-relative dates, explicit snapshot_date params, or
  fixed dates compared only against other fixed dates; corroborate
  card/signal dates are fixed strings (posted_time_ago is passthrough,
  never converted with today); deadline tests pin explicit snapshots.
- Flakiness: no sleeps beyond the two flagged (personio 25s, wellfound
  2×2s); timing-sensitive tests (storage_busy, pipeline_lock ~0.16-0.23s
  thread/lock waits; llm timeout-kill 2.01s) are bounded and low-risk;
  no random/shuffle plugins installed (dev deps: pytest, pytest-cov,
  pyyaml only).
