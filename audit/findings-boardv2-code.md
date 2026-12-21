# FINDINGS — Board-Dump v2 / Corroboration / Board-Watch — CODE audit (wave 1)

Task ID: S7-A2 · 2026-09-10 · Auditor: code sub-agent (READ-ONLY)
Scope: `scripts/board_dump.py`, `scripts/gha_board_watch.py`, `ingest/jobsearch/corroborate.py`, `ingest/jobsearch/htmltext.py`, `ingest/jobsearch/sources/linkedin_guest.py`, tests (`test_board_dump.py`, `test_board_watch.py`, `test_corroborate.py`, linkedin tests in `test_sources.py`) vs design contract `audit/design-board-v2.md` (+ addenda B1/B2/B3/B5, budget guards).
Method: full code read + real-artifact analysis (`ingest/data/workday/*`, `ingest/data/board_watch/*`) + two runtime simulations (backlog-retrigger legs, country-only facet path) + one error-retry probe. Relevant suites re-run: 63/63 green.

---

## Summary verdict

**SHIP-WITH-FIXES (conditional pass).** The architecture is genuinely good: phases are resumable, state is append+compact with B1 guards, budget/legs caps are real, the no-raise/circuit-breaker contracts hold, and the B2 pagination fix is correct and pinned. But four P1s sit on the critical path: (1) the watch's `time_type` filter is **silently never applied** (a copy omission the tests cannot see because every `_page` stub ignores the facets argument — the same "mock the network, lose the contract" class as the fixed `cfg=None` bug); (2) the title-fallback join is **N:1, not 1:1** — in the shipped CSV, 292 of 1,360 rows (21% of the "matched" signal, incl. one LinkedIn URL whose "32 applicants" is stamped on **31 distinct reqs**) carry another posting's applicant count; (3) the watch's **enrichment backlog can never drain** (state machine makes the self-retrigger a no-op — proven by simulation); (4) the B5 posting-level status is broken in the opposite direction from the review's worry: `no_match` is never emitted, so "not cross-posted" reads as `not_checked` (765 rows in the shipped CSV; blocked=0 although 4 cards were blocked). No P0 (nothing crashes or corrupts files on the current single-watch NVIDIA config), but P1-A/P1-B should be fixed before the Oct-1 workflow re-enable and *definitely* before more companies are added to `config.json`.

Counts: **P0 ×0 · P1 ×4 · P2 ×10 · P3 ×14**.

---

## Findings

| # | Sev | Location | Finding | Evidence | Suggested fix |
|---|-----|----------|---------|----------|---------------|
| A | **P1** | `scripts/gha_board_watch.py:143-150` | **`facets["timeType"] = [tid]` is never assigned.** The facet id is discovered and validated (line 144) but never put into `facets`; the refetch (149-150) and every subsequent page request (line 174 `workday._page(board, facets, offset, cfg)`) therefore carry the country facet ONLY. The watch lists **all time types**, ignoring the config's `"time_type": "Full time"`. `board_dump.phase_list` (board_dump.py:134-138) and `workday.dump_board` (workday.py:434-438) both have the assignment — a copy omission. Live impact currently masked (all 21 real newposts are "Full time" — NVIDIA's US board happens to hold ~no other time types right now), but any part-time posting will enter state/alerts as a watched posting, and any future company in `config.json` gets the wrong scope. Tests can't catch it: every fake `_page` in `test_board_watch.py` ignores the `facets` argument. | Code diff vs board_dump.py:134; `test_full_pagination_dedup_wrap` fake ignores facets; real newposts all Full-time (masking). | Add `facets["timeType"] = [tid]` (copy from board_dump); add a test asserting `_page` receives `{"timeType": [tid], "locationHierarchy1": [cid]}`. |
| B | **P1** | `corroborate.py:212-229` (`join_by_title`) + `board_dump.py:437-457` (finish join) | **Title fallback is N:1 — one LinkedIn signal is copied to EVERY posting whose normalized key matches.** `job_key` strips trailing " - …" segments, so role families collapse to one key. Real shipped CSV: 532/1360 rows title-matched; **75 LI URLs shared by 292 rows**; worst case one LI URL ("32 applicants") is stamped on **31 distinct reqs** whose dateDeltaDays range −7…+201 (see excerpt below). `numApplicants`/`linkedinPostedDate`/`dateDeltaDays` for those rows describe a different posting. `matchMethod=title` discloses the method but not the sharing. Borderline P0 (systematic misattribution in the primary user deliverable, produced in normal operation). | CSV analysis: `matchMethod Counter({'': 765, 'title': 532, 'reqId': 63})`; 75 urls shared >1 posting, 292 rows on them; JR2025273…31 postings all `applicants: 32`. | Enforce 1:1: pop consumed keys/reqIds (prefer reqId-joined records first, then assign each remaining card to at most one posting — closest startDate / exact-title-first); mark ambiguous remainder `no_match` rather than copying the signal. |
| C | **P1** | `gha_board_watch.py:387` + `452-466` + `475-483` | **The enrichment backlog can never drain.** State is rewritten at end of leg 1 to include ALL current postings (452-461), so the retriggered leg computes `new_rows = current − prior = []` and returns `"complete"`. Postings beyond `DETAILS_MAX` (or cut off by the budget stop) are permanently missing from `newposts.jsonl` (no details, no signals) while the digest already alerted them bare. Simulation: 45 new → leg1 enriches 40 → `"backlog"` → leg2 `+0 new` → `"complete"`, 0 of 5 drained. Most-likely real trigger: post-outage catch-up (e.g. the Oct-1 budget-reset gap) with >40 new postings. | Runtime simulation (two legs, real `run_watch`); `unenriched = len(new_rows) - len(enriched)` (475) can only shrink via `new_rows`, which is state-diffed to empty. | Derive enrich candidates from `newposts.jsonl` (current postings lacking an enriched record), not from state-newness — or persist a `pending.jsonl` queue of reqIds awaiting enrichment. |
| D | **P1** | `corroborate.py:153-195` + `board_dump.py:417` / `501-508` | **B5 posting-level status is inverted: `no_match` is never produced.** `fetch_signals` emits only `matched`/`blocked`. An unmatched posting (index exhausted, every card fetched — the live dump's situation: `li_index.meta` `done=true`, 752 cards, 748 matched) gets `corroborationStatus = not_checked`; the 4 blocked cards also vanish into `not_checked` (report says `blocked=0`). "Not cross-posted" masquerading as "not checked" is exactly the confusion B5 was written to prevent. Real report: `matched=595 no_match=0 blocked=0 not_checked=765`. | `ingest/data/workday/nvidia_us_fulltime.report.txt`; `STATUS_NO_MATCH` has zero producers (grep corroborate.py). | In `phase_finish`, derive posting status: joined → `matched`; not joined AND index meta `done` AND its would-be cards not blocked → `no_match`; blocked-cards case → `blocked`/`not_checked`. |
| E | **P2** | `gha_board_watch.py:149-150` | **Facet refetch nested inside `if time_type:`** — a country-only watch entry (`time_type: ""`, allowed by the config schema) never refetches page 0 with facets: page-0 rows are UNFILTERED while pages 1+ are filtered, and `total` comes from the unfiltered board. Simulation: 20 unfiltered + 20 filtered rows, `complete=False`; the phantom rows would be diffed as spurious "new". Live config sets time_type so it's latent. | Simulation (country set, time_type empty): `first-page call facets: {}`, mixed U/F rows. | Dedent `if facets: first = workday._page(...)` to function scope (as `board_dump.py:139-140` does). |
| F | **P2** | `corroborate.py:180-193` (no `fetched_at`) + `board_dump.py:411` | **`corroboratedOn` is dead — empty in all 1360 CSV rows.** Design D1 col 29 requires "ISO timestamp of the signal fetch"; `fetch_signals` records never include `fetched_at` (0 occurrences in corroborate.py; board_dump references it 3×, always `""`). Signal freshness/staleness is unknowable from the deliverable. | CSV scan: `corroboratedOn non-empty: 0 of 1360`; signals.jsonl keys lack `fetched_at`. | Stamp `datetime.now().isoformat(timespec="seconds")` on every record in `fetch_signals` (both matched and blocked). |
| G | **P2** | `board_dump.py:308` (`done_ids`) | **Blocked cards are treated as done in the corroborate phase — never retried.** `done_ids = {s.get("linkedin_job_id") …}` includes `status=="blocked"` records, so a circuit-open run permanently marks those cards blocked; B5's "retry later" is unimplemented for the dump (the watch path retries implicitly because it re-indexes from offset 0 each run). The 4 blocked cards in the live dump are permanent. | `signals.jsonl`: 4 records status=blocked; code has no re-entry for them. | `done_ids = {s["linkedin_job_id"] for s in signals if s.get("status") != "blocked"}`. |
| H | **P2** | `board_dump.py:202-205` + `229-230` | **`detail_unreachable` rows enter the done set — never retried, no error surfaced in the CSV.** A transient 429 or 15s timeout (live: 4 rows — worklog calls them "stale/expired reqIds", but the code path is identical for transient errors) permanently loses description/dates for that row; the CSV row is just blank (no status/error column; JSON v2 has `error` only). Probe: prior error row JR1 + healthy server → "1 already enriched", not retried. | Simulation (error-row retry probe); report: `details merged: 1356` of 1360. | Retry error rows on re-run (optionally capped attempts, e.g. error→retry until 3 strikes); add `detailStatus`/error note to CSV or report. |
| I | **P2** | `gha_board_watch.py:399-403` + `.github/workflows/board-watch.yml` (checkpoint step) | **`newposts.jsonl` supersede (last-line-wins) has no real consumer — and the one reader double-counts.** Grep: only the watch's own re-corroboration pass reads it with last-wins semantics (dict overwrite, line 421). The workflow's commit message counts TOTAL LINES (`sum(1 for _ in open(newposts.jsonl))`) → "+N new postings" over-reports by the number of supersede updates (live: 21 lines / 20 unique already). Any future naive line-consumer double-counts postings. | Live feed: 21 records, `JR2025157` twice, 3 with signals; workflow yml line counter. | Count unique reqIds in the workflow (`len({json.loads(l)['reqId'] …})`); centralize a `load_newposts()` last-wins helper next to the file contract and document it in the design doc. |
| J | **P2** | `gha_board_watch.py:344-346` (+ `304-330`) | **Telegram sends are lossy: no HTML escaping + NEW lines uncapped.** Digest chunks are wrapped raw in `<pre>…</pre>` with `parse_mode=HTML` — a title containing `&`/`<` (e.g. "R&D Engineer") returns Telegram 400, `send_telegram` returns False **silently** (chunk dropped; alerts.log still durable). Meanwhile `format_digest` caps GONE at 20 lines but NEW is uncapped — an unseeded/first run (~1,360 new) yields ~35+ chunks (~108KB) into the chat. | Code read (`alerts.py:90-109` never raises; no `html.escape` at the call site); digest math. | `html.escape()` each chunk; cap NEW lines (e.g. 25) with "… and N more (newposts.jsonl)" like GONE. |
| K | **P2** | `board_dump.py:313-316` (`phase_corroborate`) | **Signals checkpointing is per-batch, not per-card.** `fetch_signals(batch)` returns only after every card in the batch is fetched; a timeout kill mid-batch (live used `--signals-batch 150` ≈ minutes) discards the whole batch's work. Inconsistent with the details phase's per-row doctrine (e5f2750's whole point). | Code structure; live worklog "5 batches of 150". | Accept an append callback / yield records per card, or checkpoint every ~10 cards. |
| L | **P2** | all append sites (`board_dump.py:105-109, 216-236, 316`; `gha_board_watch.py:99-104, 403, 435-436`) | **Corrupt-tail tolerance is read-side only — a blind append after a torn line swallows one record.** A kill mid-`write()` leaves a partial line without `\n`; the next append concatenates onto it → merged line unparseable → the freshly re-fetched record is lost (recovers only on the *second* retry; corrupt line persists forever). | `_load_jsonl` tolerates corrupt lines but nothing checks the tail before appending. | Before appending, open in `r+b`/check last byte, truncate a trailing partial line (or append `"\n"` guard). |
| M | **P2** | `board_dump.py:148` + `182-184` | **Stale `.list.status` after a crash mid-`phase_list`.** `list.jsonl` is truncated (`"w"`) before pagination; a mid-run crash (429/timeout on `_page`, unhandled) leaves the OLD status file claiming `complete:true` with the OLD row count next to a smaller list. No code consumer today (watch does its own listing) — humans/automation reading the status get lied to. | Code order (status written only at 182). | Write `{"complete": false, …}` status *before* starting (or write list to a temp name and rename on completion). |
| N | **P2** | `gha_board_watch.py:396-403` | **Enrich results are not checkpointed incrementally.** `enriched` is appended to newposts only after BOTH `enrich_new` and `corroborate_new` return; a kill/exception in between loses the whole leg's detail fetches (bounded 40 × ~1s, plus GHA cancel risk). Also `corroborate_new` builds its own provider via `get_provider("linkedin")` → a second `Config()` (process-env only, ignores `ingest/.env`) coexisting with the run's `load_config()` cfg — benign today, a config-bifurcation trap tomorrow. | Code order 397→403; `get_provider` default. | Append enriched records as they complete (or right after enrich_new); pass `cfg` into `get_provider`. |

### P3 (style / robustness / doc drift)

| # | Location | Note |
|---|----------|------|
| 1 | `gha_board_watch.py:159-165` | `current_postings` never sets `row["url"]` (phase_list does, board_dump.py:161-162) → newposts records carry `url:""` (live: 0/21 non-empty; real URL lives in `externalUrl` only when detail succeeded) and the digest line for an un-enriched new posting ends `| None`. |
| 2 | `gha_board_watch.py:460` | State field `last_startDate` is never populated (always `""`; live state confirms) — write it from the enriched detail or drop the field (design D4 lists it). |
| 3 | `board_dump.py:87` `_STATE_RE` | `stateCodes` matches any `XX, YY,` prefix → Canadian boards would put provinces (`CA, ON, Toronto` → "ON") into stateCodes. Fine for US-filtered dumps; document or gate on country. |
| 4 | `board_dump.py:366` | `reqYear` regex `[A-Za-z]+(\d{4})` misses numeric-only reqIds (other Workday tenants use them) → blank reqYear. |
| 5 | `linkedin_guest.py:38-40` | `_REQ_ID_RE` with `IGNORECASE` can capture a following word ("Job Requisition ID **this** role" → `this`); lowercase captures (`jr2023808`) then fail the exact join. Add explicit `JR[\d]+`-style first attempt or drop IGNORECASE for the token class. |
| 6 | `linkedin_guest.py:99-104` | "Be among the first N applicants" maps to `num_applicants=N` — not an applicant count (real data contains these: `"applicants_label": "among first 25", "num_applicants": 25`). Keep the count `None` and let the label carry it, or rename the semantics. |
| 7 | `linkedin_guest.py:89-111, 129` | applicant/time regexes scan the whole page HTML (first match wins) instead of targeting the `num-applicants`/`posted-time-ago` nodes — a sidebar "N applicants" would win. Live labels look correct; tighten when convenient. |
| 8 | `corroborate.py:146-150` | `index_cards` boundary: when the page crossing `max_cards` returns more company cards than fit, `cards[:max_cards]` drops the overflow but `offset` has already advanced past that page → those cards are never indexed. Rare (live runs stayed under the cap). |
| 9 | `board_dump.py:232` | Flush is every 25 rows despite the comment/commit claiming "EVERY record appended+flushed the moment it is fetched" — a SIGKILL loses ≤24 rows of *work* (data is recoverable on re-run). Either flush per row or fix the comment. |
| 10 | `board_dump.py:218-219` | `Config()` constructed per detail row (150×/batch; each `__post_init__` does `mkdir` + env scan). Hoist one cfg per phase. |
| 11 | `gha_board_watch.py:89-90` | `DETAIL_SLEEP/LIST_SLEEP = float(os.environ.get(...))` unguarded — malformed env crashes at import (violates "always exits 0"); `_int_env` guards the ints, wrap these too. |
| 12 | `gha_board_watch.py:522, 544-546, 532-534` | `json.loads(config)["watches"]` KeyError → traceback, rc≠0; mixed `failed+complete` maps overall to `"complete"` (masks the failed watch); `--seed-from` without `--label` seeds EVERY watch from the same list file (cross-contamination foot-gun). |
| 13 | `scripts/workday_dump.py` | Design D3 said "prefer thin wrapper, one file of truth" — workday_dump.py remains a full standalone 263-line parallel implementation (v1 CSV, no signals), NOT a wrapper. Drift risk between the two. |
| 14 | Design-doc / worklog drift | D1 lists 27 CSV columns (open Q5 says "25"); code ships 30 (addenda add corroborationStatus+matchMethod; `dumpDate` is extra); `signals.jsonl` shape differs (keyed by card id, not reqId; no `fetched_at`); details.jsonl lacks the derived `questionnaire` bool (derivable from raw `questionnaireId` — acceptable). Worklog S7-a says "31 cols" (actual: 30). Addendum's "monthly-minutes kill-switch" guard is not implemented (legs/day only; workflows currently disabled anyway). |

### Excerpt for finding B (real shipped CSV, one shared LinkedIn URL)

```
LI url shared by 31 postings (all numApplicants=32, linkedinUrl identical):
  JR2025273 | Senior System Software Engineer - Platform Software          | delta −7
  JR2024331 | Senior System Software Engineer - Scientific Computing       | delta −5
  JR1997214 | Senior System Software Engineer - GPU Performance           | delta −4
  JR2013322 | Senior System Software Engineer - CUDA Chips                | delta +1
  … 27 more "Senior System Software Engineer *" reqs …
  JR2013245 | Senior System Software Engineer - SoC Power                 | delta +201
```

---

## Test-quality observations

**Live-path gaps (the cfg=None class — network/IO mocked, contract unasserted):**

1. **`test_board_watch.py` docstring claims coverage it doesn't have.** Header says "enrich_new bounds (DETAILS_MAX) + detail_unreachable recorded honestly" and "corroborate_new: title-key match, reqId-exact override" — **both functions have ZERO direct tests** (grep: they appear only as `monkeypatch.setattr` stubs). `corroborate_new` (title-key matching, reqId-override, signal assembly — the watch's trickiest logic) is 100% stubbed.
2. **Every fake `_page` ignores the `facets` argument** → both facet bugs (P1-A missing `timeType` assignment, P2-E nested refetch) are invisible to the suite. A `fake_page` that *asserts* the facets it receives would have caught both.
3. **`phase_details` and `phase_corroborate` have no tests at all** — the flagship resumability contracts (done-set semantics incl. the error/blocked no-retry holes H/G, meta-offset resume, index accumulate dedup, blocked meta, batch slicing, per-row checkpointing) are untested.
4. **No multi-leg test** — the backlog-drain hole (P1-C) needs exactly a "run twice" test; `TestRunWatch` always patches `_legs_bump`/`enrich_new`/`current_postings` so the second-leg behavior is never exercised.
5. **Vacuous test:** `test_corroborate.py::TestJoins::test_blocked_never_joins` computes `join_by_req_id(...)` and asserts *nothing* (name promises the opposite of the trailing comment). Either assert the join returns the blocked record (current behavior) or change the behavior+test.
6. `index_cards` mid-flow partial return (429 mid-index → `return cards, offset, exhausted`) is untested — only page-0 blocked is.
7. `_send_alerts` untested (chunking, HTML escaping, alerts.log/step-summary writes, unconfigured-Telegram path).
8. `join_by_title` never tested with company variants — real signals include `company: "NVIDIA AI"` cards which can never title-join (posting side uses exact `company`); the variant question is only covered on the index-filter side.

**Positives (tests that genuinely pin behavior):** B2 stepping (offsets `[0,10,20,24]` asserted), circuit breaker (only 3 network attempts asserted), one-record-per-card no-raise, B1 partial-list≠gone + empty-anomaly + total-failure state-untouched, legs date-keyed reset, seed refusal, GONE digest cap, CSV round-trip (BOM + newline-in-cell), dynamic dates (time-bomb e5f2750 fixed — no hardcoded dates found in the new tests), cfg=None regression test (db134f3), and the LI detail fixture matches the live `topcard`/`show-more-less-html__markup` shapes (real `num-applicants__caption`, `Job Requisition ID` in description). Workday fixtures use the real 17-field `jobPostingInfo` shape. `_load_jsonl` corrupt-tail tolerated on read.

**Fixture-vs-reality check:** signals.jsonl/details.jsonl/list.jsonl in `ingest/data/workday/` match what the code writes; CSV header == `CSV_COLUMNS` (30). The only shape mismatch is the worklog's "31 cols" note.

---

## Design-doc compliance checklist (audit/design-board-v2.md + addenda)

| Decision | Status | Note |
|---|---|---|
| D1 details.jsonl RAW jobPostingInfo + hiringOrg + similarJobsCount | ✅ | questionnaire bool derived at finish from raw `questionnaireId` (equivalent). |
| D1 signals.jsonl `{reqId, …, fetched_at}` keyed by reqId | ⚠️ | Keyed by card id (one record per card — B5-consistent), **`fetched_at` missing → corroboratedOn dead (P2-F)**. |
| D1 CSV v2 column list (27 + addenda) | ✅/⚠️ | 30 columns; addenda-sanctioned `corroborationStatus`/`matchMethod` + extra `dumpDate`; doc count drift (P3-14). |
| D1 postingAgeDays = today − startDate; dateDeltaDays = LI − startDate | ✅ | Pinned by tests incl. sign (−1 case); real deltas −17…+201 plausible once N:1 join is fixed. |
| D1 locations enumeration / remoteFlag / stateCodes / reqYear | ✅ | stateCodes non-US edge (P3-3); reqYear numeric reqIds (P3-4). |
| D1 HTML→text local helper, no new dep | ✅ | htmltext.py; minor double-unescape + unclosed-`<script>` tail-drop quirks (P3, not listed above — cosmetic). |
| D2 provider registry, index/enrich/join split, scripts-only CLI coupling | ✅ | — |
| D2 join priority reqId→title with method recorded | ⚠️ | Recorded, but N:1 title join (P1-B). |
| D2/B2 step by cards received (never fixed 25) | ✅ | Both corroborate.index_cards and linkedin_guest.fetch; pinned by tests. |
| D2/B5 status enum + no-raise + circuit breaker (3) | ⚠️ | Card-level ✅; posting-level `no_match` never produced (P1-D); blocked treated as done in dump resume (P2-G). |
| D3 board_dump absorbs workday_dump; **thin wrapper preferred** | ⚠️ | board_dump ✅; wrapper NOT done (P3-13). |
| D3 linkedin_guest.fetch_detail gains numApplicants | ✅ | Plus reqId + posted-time-ago. |
| D4 config-as-data, one JSON line per company | ✅ | — (but see P1-A: time_type entry is currently decorative). |
| D4 state append+compact, first_seen preserved, last_seen refreshed | ✅ | `last_startDate` dead (P3-2). |
| D4/B1 partial-list never gone; empty-board anomaly guard | ✅ | Well tested. |
| D4 detail+corroboration for new only, bounded 40/run + 10 index pages | ✅/⚠️ | Bounds real, but backlog can't drain (P1-C). |
| D4 Telegram digest + fallback (alerts.log committed, job summary) | ✅/⚠️ | Lossy escaping + uncapped NEW lines (P2-J). |
| D4 self-retrigger only while backlog | ⚠️ | Mechanism exists; drains nothing (P1-C). |
| D4 cron daily 06:45, concurrency group with drain | ✅ | yml verified; timeout 20min; legs 6/day. |
| D4/B3 seed-from-dump + refusal | ✅ | Tested; seed-all-watches foot-gun (P3-12). |
| Addendum: daily run cap + short-budget + **monthly-minutes kill-switch** | ⚠️ | Legs/day ✅; monthly kill-switch not implemented (workflows disabled pending Oct-1, so dormant). |
| Addendum/B4 Telegram knobs from committed `ingest/.env` | ✅ | `load_config()` reads `ingest/.env` (REPO_ROOT = ingest) — but see P2-N's second Config() in corroborate path. |

---

## Suggested fix order (wave 2)

1. P1-A (one-line + test) and P2-E (dedent) — same function, one commit.
2. P1-B — 1:1 join in `join_by_title` + `corroborate_new`, then re-run `--phase finish` on the existing NVIDIA dump to regenerate the CSV (data-only fix, no re-fetch needed).
3. P1-C — backlog candidates from newposts.jsonl; add the two-leg test.
4. P1-D + P2-F + P2-G — all in the finish/records layer (posting-level status, `fetched_at`, blocked-retry), one commit + finish re-run.
5. P2-J/I — alert escaping + NEW cap; workflow unique-reqId counter.
6. Remaining P2s (H, K, L, M, N) and P3s opportunistically.
