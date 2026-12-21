# FINDINGS — Test-Suite Quality + Durability/Ops Doctrine (wave 2, cross-cutting)

Task ID: S7-B3 · 2026-09-10 · Auditor: test-quality/durability sub-agent (READ-ONLY)
Scope: (A) all of `ingest/tests/` (829 tests, 38 files, all green — re-run in this audit,
53s) + (B) the three GHA chains (ats-drain, ats-backfill, board-watch) and the phased
dumpers (`scripts/board_dump.py`, `scripts/gha_board_watch.py`) against SKILL §A3 / S12.
Method: full read of both flagship test files + the three runner scripts + three
workflows; AST scan for assertion-free tests; grep census of network mocks; fixture
shapes diffed against the RAW preserved payloads (`ingest/data/workday/*.details.jsonl`,
`signals.jsonl`, `li_index.jsonl`, `list.jsonl`); live probe of the 28 nameless
greenhouse slugs; secrets grep over tracked files; `sqlite3` inspection of the committed
DB. Complementary to wave-1 (S7-A1 data, S7-A2 code, S7-A3 pipeline) — no overlap
except where wave-1 items are *still* open at HEAD, marked "(wave-1, open)".

---

## Verdict

**SHIP-WITH-FIXES.** The suite is genuinely large and much of it is contract-asserting
(the freekey/usajobs/jsearch/careerjet/jooble adapters and the whole workday source
module record URL/params/body and assert them — the pattern is right where it exists).
But the *flagship ops layer* is exactly where the suite is weakest, and this session's
three shipped regressions (cfg=None live-path crash, timeType facet never assigned,
postingAgeDays time-bomb) are all instances of one structural hole: **the network-facing
functions of the newest code (enrich_new, corroborate_new, phase_details,
phase_corroborate, both GHA runners) are only ever exercised through replacement mocks
or not at all, and nothing enforces the suite at commit time (no CI).** On durability:
all three chains implement the §A3 recipe faithfully (race-proof fetch→reset→restore
loop, `if:always()` checkpoints, `[skip ci]`, gates, budgets), **but the backfill still
contains the unbounded-retrigger defect that burned 1,240 GHA minutes on 2026-09-09 —
it has no leg cap and failed name-lookups never leave the pending set; 28 nameless
greenhouse slugs are committed RIGHT NOW and live-probed as (mostly) hard 404s, so the
burn restarts on the first cron after the spending limit resets.**

Counts: **A: P1 ×5 · P2 ×5 · P3 ×4. B: P1 ×3 · P2 ×7 · P3 ×4.**
Suite state at HEAD: 829 passed, 21 deselected (53s) — matches the claim.

---

# (A) TEST-QUALITY FINDINGS

## A.1 Findings table

| # | Sev | Location | Finding | Evidence | Fix |
|---|-----|----------|---------|----------|-----|
| A1 | **P1** | `ingest/tests/test_corroborate.py:226-231` `TestJoins::test_blocked_never_joins` | **Vacuous test: zero assertions.** The body computes `join_by_req_id(...)` then only a comment — it would pass against any implementation, including one that happily joins blocked records (which `join_by_req_id` *does* — the comment even admits it). Known case flagged in the mission; still open at HEAD after wave-1. | AST scan (no `assert`, no `pytest.raises`); body is 5 lines, none asserting. | Assert the documented contract: blocked records ARE returned by the exact join (caller checks status) but `join_by_title` call sites filter to matched-only — pin both halves, e.g. `assert joined == {"JR2026100": signals[0]}` + a title-join negative with the same record. |
| A2 | **P1** | `ingest/tests/test_board_watch.py` (whole file) | **`enrich_new` and `corroborate_new` have ZERO direct tests — and the module docstring *claims* they do** ("enrich_new bounds (DETAILS_MAX) + detail_unreachable recorded honestly", "corroborate_new: title-key match, reqId-exact override, blocked → {}"). In every `run_watch` test they are monkeypatched away. This is the same mock-blindness class that shipped the cfg=None crash (fixed only by `test_provider_defaults_to_real_config`) and the timeType-facet omission. Untested surface: `workday.detail_payload(board, path, cfg)` cfg-threading (a signature regression ships green), DETAILS_MAX slicing, budget-stop break, `detail_unreachable` record shape, index-bounded corroboration, `CorroborationBlocked → {}`. | grep: `enrich_new`/`corroborate_new` appear ONLY as monkeypatch targets (lines 144, 148, 319, 322, 367, 368); no test constructs or calls them. | Add a `TestEnrichNew` (mock `workday.detail_payload` with a recording fake asserting `(board, externalPath, cfg)` and returning the RAW-shaped `jobPostingInfo`; assert bounded-rows, error-record, budget-stop) and a `TestCorroborateNew` (fake provider via `monkeypatch` on `corroborate.get_provider` — assert title-key match, reqId-override, blocked → {}). Fix the docstring to match reality either way. |
| A3 | **P1** | `scripts/board_dump.py::phase_details` (201-261) + `::phase_corroborate` (266-366) | **The two resumable phases have no tests at all.** The wave-1 fixes (cd7fd2e) added the 3-strike retry, `attempts` accumulation, error-row retry, blocked-card retry (`done_ids` filter), index accumulate/resume from `li_index.meta.json` offset, and the per-card `on_record` checkpoint — but the claimed "+6 regression tests" landed in `test_corroborate.py`/`test_board_dump.py` at *join* level. The orchestration (file IO, resume semantics, batch bounds) is untested: a regression in `done_ids`/`three_strikes` filtering or the meta-offset resume ships green. | `test_board_dump.py` covers only `_state_codes`, `_derive_csv_row`, `_load_jsonl`, CSV round-trip, `phase_list`, `phase_finish`; zero tests call `phase_details`/`phase_corroborate` (grep). | Two test classes writing list/details/signals fixtures into `tmp_path` and invoking the phases twice: (1) error-row retried until `attempts>=3` then settled; (2) blocked signal rows excluded from `done_ids` → re-fetched; (3) index meta `done:false` + offset → resumes, `done:true` → skipped; (4) mid-phase kill simulated by pre-truncating outputs. |
| A4 | **P1** | `.github/workflows/` (repo-wide) | **Nothing runs the 829-test suite on push/PR — there is no CI at all.** The three workflows are ops chains; every commit this session (including the four board-watch commits) landed on main without the suite ever executing automatically. All three shipped regressions of this session passed "green" *because the green gate only exists locally*. | `ls .github/workflows` → ats-drain, ats-backfill, board-watch only; no `pytest` anywhere in `.github/`; no pre-commit, no Makefile. | Add `ci.yml` (`on: push`/`pull_request`, `pip install -e ingest`, `pytest -q`, ~2 min) — cheap public-runner minutes if repo is private-but-budgeted, or gate on `ubuntu-latest` with a job budget; at minimum a nightly run. |
| A5 | **P1** | `.github/workflows/*.yml` vs tests | **No YAML syntax/schema validation test or step** — the broken board-watch.yml that shipped this session was caught only by manual `pyyaml`. All three YAMLs parse at HEAD (verified here), but a duplicate key or bad indent in the next edit ships silently (and the workflow won't run at all — silent dead cron). | No test references `workflows|yaml` (grep: 0 matches); the session post-mortem in the mission statement. | One test: `for p in REPO/.github/workflows/*.yml: yaml.safe_load(read); assert 'jobs' in d` + optionally `actionlint` in CI. Pins `if: always()` presence on checkpoint steps and `[skip ci]` in commit-message templates while at it. |
| A6 | **P2** | `test_board_watch.py:80-81, 96-97, 107, 116-117` etc. | **`_facet_id` is always stubbed to a constant** (`lambda p, param, label: "f1"`) — the REAL facet discovery (nested `locationMainGroup` flattening, case-insensitive match, missing-facet → `{}`/False fail path) is never exercised through the watch. A regression in `workday._facet_id` (or the flatten walk) makes every watch fail-closed — and only the constant stub keeps the tests green. Wave-1's facet-contract test asserts what's *passed*, not what the real resolver returns. | Compare `test_board_watch` fakes vs `test_sources_workday.py::test_flatten_facets_handles_nested_location_tree` (which does test the real walk — but only for the source, not the watch path). | In the watch's facet tests, use the REAL `_facet_id` against a realistic `_facets_payload()` (copy from test_sources_workday) and stub only `fetch_json`/`_page`; one test where the facet label doesn't exist → watch returns `{}`/False → run_watch → "failed". |
| A7 | **P2** | tests repo-wide | **Time-bomb class not lint-guarded.** 167 hardcoded `20xx-xx-xx` dates across 34 files. The dangerous instances are fixed (jooble/careerjet date_filter → relative, S6/3c88ba9; board_dump postingAgeDays/dateDeltaDays → dynamic `_TODAY/_YESTERDAY`), but nothing prevents the next one: `test_sources_freekey_ext.py:219 _jooble_row` still hardcodes `"updated": "2026-08-20"` (inert today, a trap the moment a `date_filter` test reuses the helper — exactly the 2026-09-08 rot). | grep census (this audit); S6 worklog "time-bomb test" incident; `postingAgeDays` rot of last night (fixed via dynamic fixture). | (a) freeze the clock: a `conftest` autouse fixture monkeypatching `jobsearch…date`/`datetime` to a fixed date, making hardcoded fixtures deterministic; or (b) a guard test that greps test sources for `20\d\d-\d\d-\d\d` OUTSIDE an allowlist (echo fixtures) — cheap and catches the class. |
| A8 | **P2** | `test_board_dump.py:53-70` vs `ingest/data/workday/*.details.jsonl` | **Fixture-fidelity drift + triple duplication of the Workday shapes.** Three parallel fixture families implement the same API: `_post`/`_page_payload` (watch tests), `_posting`/`_page_response`/`_Recorder` (workday source tests), `_list_row`/`_detail_info` (dump tests). None is derived from the RAW preserved payloads; `_detail_info` omits 3 of the 17 real `jobPostingInfo` fields (`jobPostingId`, `jobPostingSiteId`, `jobRequisitionLocation`), so the "RAW preservation — every jobPostingInfo field" contract (`phase_details` rec["info"] = info) has no pinning test anywhere. | Real keys: canApply, country, externalUrl, id, includeResumeParsing, jobDescription, jobPostingId, jobPostingSiteId, jobReqId, jobRequisitionLocation, location, posted, postedOn, questionnaireId, startDate, timeType, title (+ additionalLocations on 509/1360 rows). Fixture has 14 + additionalLocations. | Move one `tests/fixtures/workday.py` helper (or conftest fixture) that loads a REAL row from the preserved details.jsonl (read-only path) and derives `_list_row`/`_detail_info`/`_page_payload` from it; add one test: every `info` key of the RAW record survives `phase_details` (round-trip RAW → rec["info"] keys ⊇ real keys). |
| A9 | **P2** | `scripts/gha_board_watch.py::main` (575-632) | **main() untested:** the WATCH_RESULT aggregation (`backlog` > `failed` > `complete` precedence), `$GITHUB_ENV` emission, `--label` filtering, `--seed-from` guard, and the config-unreadable→0 path. The workflow's red/green and retrigger behavior hangs on exactly this aggregation; a precedence typo masks failures chain-wide. | No test constructs `main()`-level behavior; only `run_watch` is covered. | Unit-test main() with monkeypatched `WATCH_DIR`/`CONFIG_PATH` + `GITHUB_ENV=tmp_path` env: three watches with mixed results → assert the env file contains the aggregated `WATCH_RESULT` and `WATCH_RESULTS_JSON`. |
| A10 | **P2** | `scripts/gha_drain.py`, `scripts/gha_name_backfill.py` | **Both GHA runners have zero tests.** The drain's batch loop, slow-batch shrink, 5-failure cutoff, F4 sweep logic, F5 no-raise wrapper, F6 timeout scaling — none pinned. These are the reference implementations of the repo's own durability doctrine (SKILL §A3); a refactor that breaks the cutoff ships green. | grep: `gha_drain|gha_name_backfill` → 0 matches in tests. | Import-by-path (the same `importlib` pattern test_board_watch uses) + fake `subprocess.run`/`sqlite3` on a tmp DB: budget-exhaust → pending; 5 fails → failed; pending==0 + reclaimable>0 → sweep runs once. |
| A11 | **P3** | `test_pipeline_lock.py:36-41, 86-93, 120-122`; `test_storage.py:58-60` | Assertion-free "does-not-raise" smoke tests (`test_reentrant_after_release`, `test_ownerless_dir_older_than_grace_is_reclaimed`, `test_release_of_absent_lock_is_a_noop`, `test_store_constructor_is_idempotent`). Semi-valid for lock semantics but they pass against a no-op implementation. | AST scan. | One observable assert each (e.g. lock dir removed after release; second `Store()` reuses schema version). |
| A12 | **P3** | `test_ops_primitives.py:223, 504`; `test_storage_busy.py:58`; `test_regressions.py:361` | Timing-window tests (0.03–0.2s sleeps) — mild flake risk under parallel CI load; currently deterministic in serial runs. | grep for `time.sleep` in tests. | Acceptable as-is; if CI lands (A4), watch for flakes and widen windows or poll on condition. |
| A13 | **P3** | `test_sources_freekey.py` etc. | 71 `lambda *a, **k: fx` blind stubs across 12 files — fine where sibling tests pin the request contract (they do for adzuna/jsearch/usajobs/jooble/careerjet/findwork/zenrows/transport/wttj/hn/smartrecruiters), but the pattern silently rots: a new param the source should send is invisible to the blind stubs. | grep census; contrast `test_sources_workday._Recorder` (asserts url/method/json) and `seen["params"]` assertions in freekey/ext files. | Convention: at least one contract test per source that records and asserts URL + full params/body (exists for most; missing for: arbeitnow, remoteok, jobicy, themuse, jobspy, personio, ashby search-pagination params). |
| A14 | **P3** | `test_board_watch.py:36-38` vs config | Test CFG duplicates the live `config.json` entry by hand (board spec, country, time_type) — a config-schema change (e.g. new required field) won't be reflected; the committed config.json itself has no schema/guard test (a bad label → `w["label"]` KeyError → caught by main()'s try/except → "failed", OK, but an invalid *board spec* fails at list time). | config.json read vs CFG literal. | One test that loads the committed `config.json` and validates required keys + `workday.parse_board(board)` parses for every entry. |

## A.2 Mock-blindness census (module → only-mocked surface → contract to assert)

| Module | Only exercised through… | What the mock hides | Contract to assert |
|---|---|---|---|
| `scripts/gha_board_watch.py::enrich_new` | never (0 tests; stubbed in run_watch tests) | `workday.detail_payload(board, path, cfg)` signature/cfg threading; DETAILS_MAX slice; budget break; error record | recording fake asserting `(board, externalPath, cfg)`; RAW info→record mapping incl. `locations`/`startDate`/`html_to_text` |
| `scripts/gha_board_watch.py::corroborate_new` | never (stubbed) | `corroborate.get_provider("linkedin", cfg=cfg)`; `index_cards(company=, location=, max_pages=, max_cards=, start_offset=0)` kwargs; blocked → {} | fake provider capturing the index_cards call kwargs; matched/title/reqId-override mapping |
| `scripts/board_dump.py::phase_details` / `phase_corroborate` | never | resume sets (`settled`/`three_strikes`/`done_ids` blocked-filter), index meta offset resume, `on_record` wiring | two-invocation resume tests on tmp files (see A3) |
| `scripts/gha_drain.py` / `gha_name_backfill.py` | never | batch loop, cutoff, sweep, result emission | fake subprocess + tmp DB (see A10) |
| `jobsearch.corroborate.fetch_text` (index) | mocked in all 12 index tests | real URL query (`keywords`, `location`, `start`, `sortBy=DD`) — asserted only implicitly via `start=` offset parse in `_patch_pages` | assert full query params once (keywords=company, sortBy=DD) |
| `workday._facet_id` (watch path) | constant stubs | real nested-facet resolution (locationMainGroup tree), missing-facet fail path | real `_facet_id` over realistic facets payload (see A6) |
| `linkedin_guest.fetch_detail` | `_FlakyFetch`/lambda | detail URL shape (`/jobs/view/{id}`), cfg threading (now pinned once via TestRegistry) | one recording fake asserting URL + cfg is the provider's real Config |
| `alerts.send_telegram` | mocked in alert tests; watch digest chunking untested end-to-end | HTML chunk boundaries at 3500 chars, `parse_mode` correctness (J fixed escape — untested), never-raise on 400 | one test of the chunk loop with a >3500-char digest: chunk count, each chunk escaped, send_telegram called with `<pre>` wrapper |
| `transport.zenrows/supabase` | request-recording fakes (good) | — (already contract-asserting) | — |
| freekey adapters (adzuna/jsearch/usajobs/jooble/careerjet/findwork) | mixed: `seen[...]` recorders (good) + 7 blind lambdas in freekey_ext | request shape for the blind-lambda tests only (pagination/date_filter are asserted) | keep; convert blind ones opportunistically |

## A.3 Time-bomb list

| Site | Status | Note |
|---|---|---|
| jooble/careerjet date_filter fixtures | **FIXED** (S6/3c88ba9) | relative `date.today()-2d` (freekey_ext:144, 310) |
| board_dump `postingAgeDays`/`dateDeltaDays` fixtures | **FIXED** (this session) | `_TODAY/_YESTERDAY` dynamic |
| `test_sources_freekey_ext.py:219 _jooble_row` "updated":"2026-08-20" | LIVE, inert | trap if reused under `date_filter` |
| 167 hardcoded dates / 34 files | inert (passthrough/epoch asserts) | no guard against the class (A7) |
| naive `date.today()`/`datetime.now()` in ALL ops scripts (board_dump 389/507, watch 103/232/324/372/439/467/506/561, corroborate 202) | latent | committed state timestamps + date-keyed legs depend on runner TZ; sandbox & GHA are UTC *today* (verified: `date` = UTC; the mission's UTC+8 memory is stale — but nothing pins TZ; `first_seen`/`fetched_at` will silently jump 8h if a runner is ever not-UTC) |

## A.4 What's already good (for balance)

Workday source tests (`test_sources_workday.py`) are the model the rest should copy:
`_Recorder` asserts url/method/body, facet IDs, limit=20, offsets, wrap-guard; the
facet-contract regression test added this session (`test_facets_actually_applied_to_page_requests`)
is exactly the right shape. `test_provider_defaults_to_real_config` pins the cfg=None
class. Fixture files for 17 sources preserve real payload shapes. The vacuous-test
count is 10 by AST but 9 are does-not-raise smokes (P3), only one is truly vacuous (A1).

---

# (B) DURABILITY / OPS-DOCTRINE FINDINGS

## B.1 Findings table

| # | Sev | Location | Finding | Evidence | Fix |
|---|-----|----------|---------|----------|-----|
| B1 | **P1** (budget-bomb recurrence) | `scripts/gha_name_backfill.py::run_batch` + `.github/workflows/ats-backfill.yml` | **The 2026-09-09 31-leg/1,240-min burn is not structurally fixed.** The backfill has (a) NO legs/day cap (only the watch got `LEGS_MAX_PER_DAY`) and (b) NO failure-attempt tracking — a slug whose `/v1/boards/{slug}` 404s stays in the nameless set FOREVER (`fetch_name` → None → row untouched; `ORDER BY RANDOM()` re-selects it every batch; the `attempted==0` break never fires because attempted>0). **28 nameless greenhouse boards are in the committed DB right now; live probe (this audit): clickhouse/climatex/deepmind/ferocia = hard 404 (permanently nameless), capellaspace = 200 "Capella" (nameable, 1 row of progress).** When the spending limit resets (Oct 1) and the 06:30 cron fires, the chain re-ignites: 40-min legs of ~27 dead slugs, retrigger on `BACKFILL_RESULT=pending`, no cap — all day, every day. | DB query (28 rows); urllib probe of 5/28 (4×404, 1×200); code read (no attempts column touched in run_batch); workflow read (no leg cap; retrigger only gated on `pending`); the incident is documented in board-watch.yml's own header comment. | Copy the drain's bounded-retry model: add `name_attempts` (skip rows with attempts≥2 at claim time, bump on failure), and/or a date-keyed `LEGS_MAX_PER_DAY` retrigger cap; also make the workflow's gate count only *reclaimable* nameless rows like ats-drain's F4 gate does. |
| B2 | **P1** | `.github/workflows/board-watch.yml` checkpoint (62-90) | **The watch checkpoint can clobber human `config.json` edits.** The rescue copies the WHOLE board_watch dir (`cp -r ingest/data/board_watch/. /tmp/watch_state/`), and the race-proof loop restores it wholesale after `git reset --hard origin/main` — so a `config.json` edit that lands on main mid-leg is reverted by the checkpoint commit (the runner's stale checkout overwrites the fresh one, then commits+pushes). Config-as-data is a stated design pillar; drain/backfill avoid this by rescuing only their two specific state files. | Step 1 rescues dir incl. config.json; step 2 `reset --hard` then `cp -r /tmp/watch_state/.` back; `git add ingest/data/board_watch` adds everything. | Rescue/restore only the state files (`{label}.state.jsonl`, `.newposts.jsonl`, `.legs.json`, `.alerts.log` — glob them), never `config.json`; or restore config.json from the freshly-reset tree instead of /tmp. |
| B3 | **P1** | `ats-drain.yml` / `ats-backfill.yml` (no step) | **`DRAIN_RESULT=failed` / `BACKFILL_RESULT=failed` run GREEN.** Only board-watch added a "Fail loudly on persistent watch failure" step (`::error::` + exit 1). A drain leg that hits the 5-consecutive-failure cutoff, or a backfill whose DB is missing (`emit_result("failed")`), produces a green run — the honest-failure doctrine (SKILL §A3/S12: "honest failure surfacing") is enforced on one chain of three. Inconsistent contracts (mission B4). | Workflow read: no step conditions on the failed marker; `gha_drain.py:226` sets `result="failed"` and exits 0 by design; gha_name_backfill.py:137 same. | Add the same fail-loudly step to both workflows (`if: env.DRAIN_RESULT == 'failed'` → `::error::` + exit 1). Cheap, mirrors the watch. |
| B4 | **P2** | `ats-drain.yml:127-129` comment + re-trigger steps in all 3 workflows | **Wrong claim about GHA `if:` semantics — the retrigger does NOT run after a failed checkpoint.** The comment says "The re-trigger step below still runs (its explicit if: replaces the implicit success() gate)". False: a custom `if:` without a status function gets implicit `success() &&` (GitHub docs), so after the checkpoint exits 1 (push failure, F1), the re-trigger step is SKIPPED. The chain then stalls ≤24h on the cron fallback — self-healing is delayed, and the documented behavior is wrong. | Workflow step conditions: `if: env.DRAIN_RESULT == 'pending'` (no `always()`/status fn); GHA documented implicit-success rule. | `if: always() && env.DRAIN_RESULT == 'pending'` (and same for the watch/backfill re-trigger steps) — then the comment becomes true. |
| B5 | **P2** | `scripts/gha_board_watch.py:591-593` (main, config-unreadable) | **Corrupt committed `config.json` → silent green no-op forever.** `except (json.JSONDecodeError, OSError): return 0` with only a stderr print — no job summary, no alerts.log, no `::error::`, no "failed" result. "Tomorrow retries" never helps a persistently corrupt file; the watch dies silently in exactly the way the failure-visibility fixes were meant to prevent. | Code read of the exception path. | Route it through `_fail_summary`-equivalent (summary + alerts.log) and emit `WATCH_RESULT=failed` (the workflow's fail-loudly step then fires), or at least `::error::`. |
| B6 | **P2** | `gha_board_watch.py:435-443` (recovery query) | **Watch error-records are never re-enriched.** `enrich_new` writes `detail_unreachable` records into newposts.jsonl; the P0-1 recovery query treats *presence in the feed* as enriched (`rid not in enriched_feed`), so a transient detail failure (429/timeout) is permanent in the alert feed — no 3-strike retry exists on the watch side (the dump side got one, cd7fd2e). | Code read: `enriched_feed[e["reqId"]] = e` for every feed record incl. error ones; no error-record retry path. | Exclude `e.get("error")` records from `enriched_feed` (or re-feed them via `needs_enrich`), with a small attempts cap to avoid retrying genuinely dead postings forever — the same trade the dump made. |
| B7 | **P2** (wave-1 L, open) | all append sites (`board_dump.py:107/233/342`, `gha_board_watch.py:106/458/490`) | **Torn-write append hazard: corrupt-tail tolerance is read-side only.** A kill mid-`write()` leaves a partial line; the next append concatenates onto it → merged line unparseable → the freshly re-fetched record is swallowed (recovers only on the second retry; the corrupt line persists). | `_load_jsonl` skips corrupt lines; no pre-append tail check anywhere. | Pre-append guard: open `r+b`, check last byte, truncate a trailing partial line (or always append `"\n"` guard). One helper, used by every append site. |
| B8 | **P2** | `ingest/data/board_watch/*`, `ingest/data/workday/*` | **Unbounded git-bloat trajectory, no compaction policy.** newposts.jsonl = 108K for 22 records (~5K/record with full descriptions); at the observed ~20 rec/day → ~36MB/yr uncompressed; state.jsonl (268K) is fully rewritten daily (fine, delta-compresses); alerts.log grows ~0.5-2K/day; every re-dump rewrites 24MB (details+csv+json) as new blobs (f337cb1 rewrote all three). Also `.tmp` files from `_atomic_write` are not gitignored — a crash between write and replace leaves a trackable leftover that the watch checkpoint would commit. | `du` (this audit); `git show --stat f337cb1` (8.4k insertions across the 3 big files); .gitignore read. | (a) gitignore `*.tmp`; (b) decide a retention policy for newposts (e.g. compact >N days into monthly shards, keep the alert feed append-only but descriptions-trimmed after 90d); (c) re-dumps should perhaps rotate the CSV rather than rewrite in-place. Not urgent, but write the policy before company #2 lands in config.json. |
| B9 | **P2** | `scripts/validators/validator_netlify_scraper.py:14`, `tools/agent-fetch-kit/scripts/{_netlify_debug,eval_netlify,eval_netlify_poll,eval_netlify_submit}.py` | **Live Netlify token `nfp_…` hardcoded in 5 tracked scripts** (in addition to the policy-committed `ingest/.env`). Also `ingest/scripts/signup/lib/v3mail.py:20` hardcodes a mail.tm token. No NEW secrets from this session (S7/board-watch adds none — Telegram is env-config-only), but these are rotation traps: rotating the token means finding 6 copies. | grep over tracked files (this audit). | Read from `ingest/.env` in those scripts (env-first pattern already exists elsewhere, e.g. Firecrawl key fix); keep one canonical copy. |
| B10 | **P2** | repo-wide | **No CI = no durability gate for the code that runs the chains** (same root as A4): every checkpoint-commit and self-retrigger executes code that was never automatically tested. Combined with B1, the next budget incident is one bad push away. | See A4. | See A4. |
| B11 | **P3** | `gha_board_watch.py:451-458` | Enrich results are checkpointed only AFTER `corroborate_new` returns (minutes later); a cancel/timeout between them loses the leg's detail fetches — recoverable via `needs_enrich` on the next leg (re-fetch, not data loss), so this is waste, not loss. The d43651d commit message says "incremental enrich checkpoint" but the code appends once, after both calls. | Code order 451→458. | Pass an `on_record`-style callback into `enrich_new` (mirroring `fetch_signals`) or append right after `enrich_new` returns. |
| B12 | **P3** | all three scripts | **Naive local timestamps in committed state** (`fetched_at`, `alerts.log` `(_now_iso)`, `first_seen/last_seen`, legs meta `date.today()`): correctness depends on runner TZ (UTC today on both sandbox and GHA — verified — but unpinned; a UTC+8 history means mixed-locale timestamps in already-committed data, e.g. `fetched_at 01:51` vs commit `03:12Z`). | `date` = UTC; git commit timestamps vs fetched_at; grep of naive now/today. | Standardize on `datetime.now(timezone.utc)` for state files (docs already treat dates as day-granular; leg counters would then be UTC-day-keyed consistently). |
| B13 | **P3** | `board_dump.py:547-566` (phase_finish) | The 9.3MB JSON and 6.3MB CSV are written non-atomically (report IS atomic); a crash mid-finish leaves a truncated deliverable next to a fresh report. Cheap re-run makes this tolerable. | Code read. | Reuse `_atomic_write_text` for both (or document re-run). |
| B14 | **P3** | `board_dump.py:281` | `phase_corroborate` builds its provider via `get_provider(args.provider)` without cfg (defaults to `Config()` — fine post-fix, but it's the same bifurcation the watch fixed by passing cfg through). | Code read. | `get_provider(args.provider, cfg=cfg)` with the hoisted cfg. |

## B.2 Doctrine scorecard (SKILL §A3 recipe, per chain)

| Recipe point | ats-drain | ats-backfill | board-watch |
|---|---|---|---|
| State committed to git | ✅ DB+snapshot, WAL-checkpointed, sanity-checked before clobber (F7/F8) | ✅ same | ✅ board_watch dir (⚠️ incl. config.json — B2) |
| Resumable/idempotent phases | ✅ pending/error rows, sweep (F4) | ❌ **failed rows never leave the set** (B1) | ✅ state diff + needs_enrich recovery (⚠️ error-records B6) |
| Race-proof checkpoint (fetch→reset→restore ×3) | ✅ battle-validated 3× | ✅ (copied) | ✅ (⚠️ clobber config B2) |
| `if: always()` on checkpoint | ✅ | ✅ | ✅ |
| Self-retrigger + run caps | ⚠️ retrigger yes, **no leg cap** (bounded only by pending exhaustion + 5-fail cutoff) | ❌ **retrigger, no cap, no progress guarantee → the burn** (B1) | ✅ LEGS_MAX_PER_DAY=6, date-keyed (the model) |
| Budget guards | ✅ 4800s < 120min timeout; slow-batch shrink; 5-fail cutoff | ⚠️ 2400s budget but each leg can burn it zero-progress | ✅ 240s + DETAILS_MAX + leg cap |
| Honest failure surfacing | ⚠️ ::error:: on push-fail only; `failed` runs green (B3); retrigger-skip mis-documented (B4) | ⚠️ same (B3/B4) | ✅ fail-loudly step + summary + alerts.log + WATCH_RESULTS_JSON |
| `[skip ci]` checkpoint discipline | ✅ | ✅ | ✅ |
| Concurrency groups | ✅ `ats-drain` shared with backfill (serializes the two DB writers — correct) | ✅ (same group) | ✅ own group (disjoint paths; cross-chain push races handled by the 3× loop) |
| Billing awareness | ✅ (2,000 min/mo noted) | ❌ **the one chain that actually blew the budget, unfixed** | ✅ (42 min/day worst case documented) |

## B.3 Phased-dumper semantics (board_dump) at HEAD

- `phase_list`: idempotent rewrite; **honest `.list.status` from the start** (M fixed: status written before truncation); B1 verdict `complete:false` on partial; rc=1. ✅
- `phase_details`: resume by done-set; **3-strike error retry with attempts accumulation (H fixed)**; per-row append+flush. ⚠️ B7 (torn-tail), and no tests (A3).
- `phase_corroborate`: index accumulates + resumes via meta offset; **blocked cards retried (G fixed — `done_ids` filters `status != "blocked"`)**; per-card `on_record` checkpointing (K fixed). ⚠️ no tests (A3).
- `phase_finish`: 1:1 greedy title-join (B fixed — pinned by `TestJoinOneToOne` + `TestFinishB5Statuses`); B5 statuses incl. `no_match` (D fixed); `fetched_at` → `corroboratedOn` (F fixed; verified: 752/752 signals carry it). ⚠️ B13 non-atomic big writes.
- Watch: state compact-rewrite atomic; newposts append (last-wins supersede — documented); legs meta atomic; B1 empty-anomaly guard; B1 partial-list guard. ⚠️ B6, B11.

---

# Prioritized fix list

1. **B1 — backfill burn-proofing** (before Oct 1 budget reset): name-attempts column +
   claim-time filter, or date-keyed leg cap; make the gate count reclaimable rows only.
   30 min of work; prevents a guaranteed ~1,000+ min/day burn with 27 proven-dead slugs
   sitting in the committed DB.
2. **A4/B10 — add a CI workflow that runs pytest + YAML validation (A5)**: the single
   highest-leverage process fix; every shipped regression this session would have been
   caught or deterred at commit time. (`ci.yml`, ~10 lines.)
3. **B2 — stop the watch checkpoint from clobbering config.json** (rescue only state
   files). One-line-ish; protects the config-as-data pillar.
4. **A2 — direct tests for `enrich_new`/`corroborate_new`** (and fix the docstring);
   the same mock-blindness class that shipped cfg=None + timeType will ship the next one
   from exactly here.
5. **A3 — resume-semantics tests for `phase_details`/`phase_corroborate`** (3-strike,
   blocked-retry, index resume, per-card checkpoint).
6. **B3 — fail-loudly steps for drain/backfill `failed` results** (+ B4: `if: always() &&`
   on all re-trigger steps; fix the wrong comment).
7. **B5 — corrupt config → failed (not silent green) in the watch.**
8. **B6 — retry error-records in the watch feed** (bounded attempts, dump-style).
9. **A1 — make `test_blocked_never_joins` assert something** (5-minute fix, known-open).
10. **A7/A8 — frozen-clock fixture + shared Workday fixtures derived from the RAW
    payloads** (kills the time-bomb class and the triple fixture drift at once).
11. **B7 — pre-append torn-tail guard** (one helper, all append sites). (wave-1 open)
12. **B9 — de-hardcode the Netlify/v3mail tokens** (read from ingest/.env).
13. B8 (gitignore `*.tmp` + newposts retention policy), B11–B14, A6, A9–A14 as cleanup.

---

*Audit artifacts: all evidence gathered in-session (AST scan script, mock census greps,
live slug probes, DB queries, YAML parse check). Read-only — no production files touched;
this report + the worklog entry are the only writes.*
