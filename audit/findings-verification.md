# Fix-Verification Report — S7-V1 (independent READ-ONLY audit)

Date: 2026-09-10 · Repo HEAD: 0750870 (main) · Auditor: verification sub-agent
Method: every claimed fix re-derived from current code + targeted probes + live
test runs + full-suite run. Nothing taken from commit messages on faith.

**Verdict in one line: 16/16 claimed fixes CONFIRMED (none REFUTED, none
materially PARTIAL). Fresh sweep found 0 new P0/P1, 1 open P2 (the explicitly
deferred B6 — pre-existing, not introduced by the fixes), 10 P3. Full suite:
888 passed, 21 deselected, 38s.**

---

## 1. Verification table (wave-1 + wave-2 claimed fixes)

| # | Claimed fix | Verdict | Evidence (independently reproduced) |
|---|---|---|---|
| W1 | timeType facet applied via `workday.list_board` | **CONFIRMED** | `gha_board_watch.py:137-154` `current_postings` → `workday.list_board(board_spec, country=…, time_type=…, cfg=…)`; `workday.py:494-512` `list_board` → `resolve_facets` (raises ValueError on unknown facet → watch surfaces `failed`) → **refetches page 0 with facets** → `iter_board_postings`. Facets-asserting tests run green: `TestBacklogDrainsAcrossLegs::test_facets_actually_applied_to_page_requests` asserts BOTH `locationHierarchy1` AND `timeType` on the refetch + all pages; `test_country_only_watch_refetches_with_facet` (the old P2-E) passes. `appliedFacets` body construction now exists in exactly ONE place (`workday._page`, workday.py:148). |
| W2 | 1:1 greedy title join; zero shared linkedinUrls | **CONFIRMED** | `corroborate.py:239-297` — candidate pairs ranked `(proximity asc, card-date desc, cid, rid)`, `used_cards` + `joined` guard each card/req to ≤1 assignment. Adversarial probes: 1 card × 3 reqs → 1 join; proximity wins over recency; missing/invalid dates rank last but still join; `id(rec)` fallback unique. CSV recount (independent): **478 matched, 478 distinct linkedinUrls, 0 shared URLs, 0 fanout**; matchMethod = 64 reqId + 414 title. `TestJoinOneToOne` (3 tests) + `TestFinishJoin::test_one_card_one_req_no_fanout_in_finish` pass. |
| W3 | Backlog drains across legs (`needs_enrich` + recovery query) | **CONFIRMED** | `gha_board_watch.py:384-399` recovery query (`rid in current and rid not in enriched_feed and (needs_enrich or first_seen==today)`); `:474-475` sets the flag in the state rewrite; leg cap 6/day. Live run: `pytest tests/test_board_watch.py::TestBacklogDrainsAcrossLegs -v` → 3 tests PASS (3-leg drain 5→2+2+1, flag cleared at end). My own tmp-dir simulation: no stuck-flag path found; per-leg progress = DETAILS_MAX. |
| W4 | B5 statuses: no_match=882 / not_checked=0 / blocked=0 | **CONFIRMED** | CSV recount: `{'no_match': 882, 'matched': 478}`, no `not_checked`, no `blocked`. `report.txt` line 6 reads exactly `signals: matched=478 no_match=882 blocked=0 not_checked=0`. Backed by `li_index.meta.json` `done=true, cards=752` and signals.jsonl 752/752 matched (4 blocked cards retried → matched). `TestFinishB5Statuses` (4 tests) pass. |
| W5 | corroboratedOn non-empty exactly on matched rows | **CONFIRMED** | Recount: 478 rows with non-empty `corroboratedOn`, all 478 are `corroborationStatus=matched`; 0 matched rows missing it. `fetch_signals` stamps `fetched_at` on every record (752/752 in signals.jsonl; code corroborate.py:202-203). |
| W6 | detailError column: 31 cols, present, zero non-empty | **CONFIRMED** | CSV header has 31 columns, `detailError` at position 21 (board_dump.py:54-87); 0 rows with non-empty detailError; details.jsonl: 1360 `info` rows, 0 error rows, 1360 unique settled reqIds (the 4 unreachable retried OK — matches commit f337cb1). JSON v2: count=1360, details_merged=1360, signals_matched=478. |
| W7 | Watch failure visibility | **CONFIRMED** | `_fail_summary` (gha_board_watch.py:344-355): stderr + `GITHUB_STEP_SUMMARY` + alerts.log (durable). board-watch.yml:101-105 `Fail loudly on persistent watch failure` (`::error::` + exit 1 on `WATCH_RESULT == 'failed'`). Aggregation (gha_board_watch.py:578-580): failed+complete → **failed** (code-verified: `"backlog" if … else "failed" if "failed" in vals else "complete"`). run_watch failure paths tested (`test_total_list_failure_state_untouched`, `test_empty_board_anomaly_guard` assert `"failed"`). Caveat (P3-1, P3-8): aggregation/`_fail_summary`/the `::error::` step have no direct test, and `failed` is masked by `backlog` in multi-watch configs (see fresh sweep). |
| W8 | HTML escape + NEW ≤ 25 cap | **CONFIRMED** | `gha_board_watch.py:314-318` `_send_alerts` escapes each chunk (`html.escape`) before `<pre>` wrap; digest sliced at 3500 chars/chunk. `format_digest` `new_rows[:25]` + "… and N more". Live probe with `R&D <Engineer> & Ops` titles + 40 new: 25 NEW posting lines + 1 "and 15 more" line; sent chunks contain `R&amp;D`, none exceed cap; alerts.log keeps the raw digest. Caveat (P3-8): no unit test pins either behavior (only the GONE cap has `test_gone_capped_at_20`). |
| W9 | Per-card signals checkpoint + per-row details checkpoint + 3-strike + blocked-retry | **CONFIRMED** | corroborate.py:154-211 `fetch_signals(on_record=…)` per record; board_dump.py:303-309 `_checkpoint` writes+flushes per record, **no batch append**. details: board_dump.py:194-212 append+flush per row; 3-strike at :176-180 (attempts≥3 excluded) accumulating at :208-210; blocked-retry at :291-293 (done-set excludes `status=="blocked"`). Tests: `TestPhaseDetailsResume` (attempts 1→2→3→never-again, settled never refetched, rc=2 no-list), `TestPhaseCorroborateBlockedRetry`, `TestPhaseCorroborateCheckpoint` (mid-batch crash preserves records), `TestPhaseCorroborateIndexResume` (offset resume, done→never refreshed, page-0 blocked → meta) — all PASS. |
| W10 | `iter_board_postings`/`list_board` = one source of truth; v1 wrapper forwards | **CONFIRMED** | Exactly one `appliedFacets` POST construction remains (`workday._page`). Call sites: board_dump.py:131 `phase_list` → `list_board`; gha_board_watch.py:142 `current_postings` → `list_board`; workday.py:529 `dump_board` → `list_board`; scripts/workday_dump.py = 32-line runpy thin wrapper. Ran `python3 scripts/workday_dump.py --help` → board_dump's usage; `--phase bogus` → board_dump's argparse error (forwarding proven). `iter_board_postings` contract: adaptive offset (+=len(postings)), reqId dedup, page-0 total-driven stop, B1 partial-never-raise. |
| W11 | Backfill burn-proofing (3-strike + leg cap + dead slugs) | **CONFIRMED** | DB query re-run: reclaimable nameless greenhouse = **0**; 27 nameless rows at `name_attempts=3`; 5,267 named. `runner_legs` table in committed DB (`('backfill','2026-09-10',1)`). Offline tests: `test_gha_name_backfill.py` 17 PASS (migration idempotent ×4, 3-strike ×5, leg-cap ×5 incl. cap-exceeded→complete and zero-progress→complete, result contract ×3). Runner code: `ensure_schema` guarded ALTER; `pending` only while (reclaimable AND legs); `failed` never demoted. |
| W12 | Watch checkpoint rescues ONLY state files | **CONFIRMED** | board-watch.yml:69-72 + 81-83: patterns `*.state.jsonl *.newposts.jsonl *.alerts.log *.legs.json` only; `config.json` absent from every cp; glob no-match guarded (`2>/dev/null || true`); 3× race-proof loop intact; push-failure → `::error::` + exit 1. |
| W13 | Retrigger gates `if: always() &&` on all 3 chains; fail-loudly on drain/backfill | **CONFIRMED** | board-watch.yml:110 `always() && env.WATCH_RESULT == 'backlog'`; ats-drain.yml:150 `always() && env.DRAIN_RESULT == 'pending'`; ats-backfill.yml:142 `always() && env.BACKFILL_RESULT == 'pending'`. Fail-loudly: drain :144 `always() && env.DRAIN_RESULT == 'failed'`; backfill :132 same; watch :102 (plain `env.` — see P3-9, no silent-green path in practice). Runners emit the env vars on failure (gha_drain.py:226, gha_name_backfill.py:213/278). |
| W14 | ci.yml: PR + dispatch only, valid YAML, 15-min cap | **CONFIRMED** | ci.yml:23-25 `on: pull_request, workflow_dispatch` (no push), timeout-minutes 15 (:37), contents:read, yaml-lint step runs over ALL workflows including itself. `test_workflows.py` 4 PASS (parses + jobs declared + no-push + 15m cap; YAML-1.1 `on:`→True gotcha handled). `pyproject.toml` dev extras include `pyyaml>=6`. |
| W15 | Direct tests: TestEnrichNew/TestCorroborateNew, phase resumability, RAW-fidelity, vacuous test fixed | **CONFIRMED** | test_board_watch.py: `TestEnrichNew` (4: cfg threading to detail_payload, honest detail_unreachable, DETAILS_MAX bound, budget-stop keeps in-flight record) + `TestCorroborateNew` (8: cfg→get_provider, real job_key match, reqId-exact override, blocked index no-op, non-matched unused, fetch bound, empty short-circuit, budget skip) — PASS. test_board_dump.py: 9 resumability tests + `TestRawFidelity` (2, **PASSED not skipped** — real committed records through real `_derive_csv_row`). `test_blocked_never_joins` now asserts (blocked alone joins nothing; blocked never shadows a genuine match) + `join_by_req_id` skips blocked (corroborate.py:230-231). |
| W16 | jooble time-bombs fixed (relative dates) | **CONFIRMED** | Commit c5c251f diff: 5 inline fixtures + `_jooble_row` in test_sources_freekey_ext.py → `(date.today() - timedelta(days=2)).isoformat()`. Static `tests/fixtures/sources/jooble.json` dates remain hardcoded but are inert (its test passes no `date_filter`, so `is_within_days` never runs — pure passthrough, consistent with D4's stated policy). |

**Score: 16/16 CONFIRMED, 0 REFUTED, 0 PARTIAL.**

## 2. Full-suite run

`cd ingest && python3 -m pytest -q` → **888 passed, 21 deselected, 0 failed,
38.47s** — matches the S7-F1 end-state claim exactly. Targeted files:
test_board_watch 31, test_board_dump 33, test_corroborate 19,
test_workflows 4, test_gha_name_backfill 17, test_gha_drain 14 — all green,
no skips.

## 3. Fresh-sweep findings (new issues introduced / exposed by the fixes)

**P0: none. P1: none.**

### P2-1 (pre-existing, explicitly deferred — still open)
**Watch never retries a `detail_unreachable` row (deferred B6).**
`gha_board_watch.py:200` (error record), `:389-396` (recovery excludes rows
already in `enriched_feed`), `:474-475` (flag cleared once any record —
including an error record — lands in newposts). Probe-verified end-to-end in a
tmp-dir simulation: a permanently-404 detail produces one error record, flag
cleared, **zero retries on later legs** — the newposts feed keeps a record with
no locations/startDate/description forever. board_dump's 3-strike retry has no
watch counterpart (no attempts counter). This is S7-F1's own "B6 error-record
re-enrich — untouched, next wave" item, verified still open. Severity P2 (data
quality of the alert feed; transient outages masquerade as permanent
unreachability). **Answer to the mission's question: no path exists where a row
stays flagged forever** (flags clear on enrichment, on error record, or on
board-departure; drain rate = DETAILS_MAX/leg, capped 6 legs/day) — the
failure mode is the opposite: the flag clears too eagerly on error records.

### P3 findings
1. **Multi-watch aggregation masks `failed` under `backlog`.**
   `gha_board_watch.py:578-580`: `"backlog" in vals` is checked before
   `"failed"`. One failed watch + one backlog watch → `WATCH_RESULT=backlog`
   → the workflow's `::error::` fail-loudly step (board-watch.yml:102) does
   not fire (only the retrigger does). Single-watch config today (config.json
   has exactly 1 entry) → moot; failure remains visible via `_fail_summary`
   in the summary + alerts.log. Fix is a 2-line precedence flip when a second
   watch is added.
2. **`corroborate_new` inserts foreign reqIds into its output.**
   `gha_board_watch.py:261-263`: `out[s["job_req_id"]] = s` fires even when
   that reqId is NOT among the new postings (a card describing an older
   posting). Downstream only `signals.get(e["reqId"])` lookups occur →
   harmless, but the "corroborated N/M new postings" log line (line 266) can
   overcount. Cosmetic.
3. **Watch title-join is first-wins by insertion order, not date-proximity.**
   `gha_board_watch.py:243-265`: when one LinkedIn card's key matches several
   new postings, the FIRST req in `new_rows` order gets the signal. 1:1 holds
   (no fanout — pinned by D2's tests), but the winner is arbitrary, unlike
   `join_by_title`'s proximity ranking used by the dump. Consistency nit; the
   watch consumes a ~100-card recent window so ties are rare.
4. **`enrich_input = (new_rows + backlog_rows)[:DETAILS_MAX * 2]` is half-dead.**
   `gha_board_watch.py:403`: `enrich_new` internally caps at `DETAILS_MAX`,
   so the `*2` margin only widens `corroborate_new`'s title-match view; intent
   unclear, no harm. Suggest `[:DETAILS_MAX]` or a comment.
5. **`dump_board` silently drops the B1 meta.** `workday.py:529-531`: a
   partial listing (network break mid-list) returns as a plain list — legacy
   callers can't distinguish partial from complete. Production-dead path
   (tests only, per S7-B1), so P3; new code should prefer `list_board`.
6. **Workflow NEW-counter degrades to 0 on a corrupt newposts line.**
   board-watch.yml:90: `json.loads` of a torn line raises → `2>/dev/null ||
   echo 0` → commit message "+0 new postings". Cosmetic (message only; state
   intact). Also `r.get("reqId")`-less records would count `None` as a set
   member (cannot happen — `enrich_new` always sets reqId).
7. **`.gitignore` lacks `*.tmp` (deferred B8).** `_atomic_write`
   (gha_board_watch.py:129-132, board_dump.py:114-117) writes `*.tmp` then
   `replace`; a crash between write and replace leaves a `.tmp` that the
   checkpoint's `git add ingest/data/board_watch` would commit. Zero `.tmp`
   files tracked today; one-line ignore when addressed.
8. **Test gaps on the alerting surface.** No test pins `_send_alerts` HTML
   escaping/chunking, the NEW≤25 cap (only the GONE cap has
   `test_gone_capped_at_20`), `_fail_summary`'s summary/log writes, or the
   `main()` aggregation. All verified live by this audit's probes; behaviors
   exist but are unpinned against regression.
9. **board-watch.yml's fail-loudly step lacks `always()`.**
   board-watch.yml:102 uses plain `if: env.WATCH_RESULT == 'failed'`
   (implicit `success() &&`), unlike drain/backfill's `always() &&`. No
   silent-green path exists in practice (the run step always exits 0; a red
   checkpoint already reddens the job), but the asymmetry invites a future
   foot-gun.
10. **`runner_legs` grows one row per runner per day in the committed DB.**
    gha_name_backfill.py:151-175 / gha_drain.py:81-105. Trivial size; counter
    durability via the DB checkpoint is the point and works (verified: row
    committed for 2026-09-10). Optionally prune `date < today-7` in a sweep.

**Non-findings (checked, clean):** workday `iter_board_postings` empty-board
(total=0, empty page-0) → `complete=True` is correct semantics, and the
watch's `prior>=10` anomaly guard covers the suspicious-200-empty case;
`total>0` + empty page-0 → `complete=False` (defensive); the lag-pass
interaction with backlog recovery is sound (enriched_feed last-line-wins, lag
updates append-only, `signals` popped from candidates, never fatal);
`join_by_title`'s `id(rec)` fallback is unique per object and near-dead code;
blocked/`join_by_req_id` asymmetry is deliberate and test-pinned;
backfill migration idempotency + gate heal-in-place verified; `failed+complete
→ failed` verified. The jooble.json static fixture dates are inert (no
`date_filter` in that test path). `postingAgeDays` staleness in the shipped
CSV is inherent to a snapshot deliverable (dumpDate column discloses it).

## 4. Overstatement check (worklog / findings claims)

- f337cb1 data claims (478/882/0/0, corroboratedOn, all-recovered, leg-3
  live validation): every number independently recounted — exact.
- S7-F1 claims (27 dead slugs, capellaspace named, reclaimable=0, "the 06:30
  cron is a permanent no-op"): verified against the committed DB — exact.
- S7-F2 claims (test counts, RAW-fidelity on real data, vacuous-test fix):
  verified by running them — exact; 874→888 arithmetic consistent.
- 0750870's "all P0/P1 fixed this session": true for the audited P0/P1 list;
  B6 (P2) and B8 remain open as F1 itself disclosed.
- Minor wording nit only: S7-F1's commit 53d2d21 message lost backticks to
  bash (self-disclosed in the worklog) — cosmetic.

## 5. Overall verdict

**P3-only remaining? Effectively yes — with one asterisk.** All 16 wave-1/wave-2
fixes are real and verified; no new P0/P1 introduced; the one standing P2
(B6, watch error-record re-enrich) predates the fixes, was explicitly deferred
by S7-F1, and does not regress anything shipped. The deliverable CSV/JSON/
report are internally consistent at every recounted junction. Remaining items
are P3 polish (aggregation precedence, test pins on the alerting surface,
*.tmp ignore) plus the deferred B6/B8/B5-corrupt-config wave-1 B-list.
