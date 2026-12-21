# S9 test suite — adversarial contract-coverage audit (S9-E1r, re-dispatch)

Auditor: S9-E1r (independent, read-only). Scope: `ingest/tests/test_s9_titlesearch.py`
(all 39 tests, read line-by-line) + S9-relevant tests in `test_board_dump.py`
(TestFinishJoin / TestFinishB5Statuses / TestV21Columns v2.3 / TestFinishLocationTiebreak),
`test_corroborate.py` (TestJoins / TestJoinOneToOne / TestIndexCardsPartitioned),
and `test_board_watch.py` (TestCorroborateNew / TestRunWatch / TestRecorroborate).
Note: the dispatch named "test_gha_board_watch.py" — no such file exists; the watch
suite is `test_board_watch.py` (1,479 lines). Contract source:
`audit/design-s9-titlesearch.md` v2 (C1–C5). Suite runs: test_s9_titlesearch.py
**39 passed in 0.53s**; the four files together **237 passed in 1.69s** (green,
no skips). Neighbors B3 §tests, C2 §test gaps, D1 §unpinned, E3 were read first;
their items are cross-referenced, not re-derived. New evidence this round: two
deletion experiments executed in /tmp (see Findings 1 and 7).

## The C1–C5 contract coverage map (primary deliverable)

Legend — **PINNED**: a regression against the claim turns a test red. **LOOSE**:
tests execute the claim but a fake swallows the very seam the claim lives at
(deleting the behavior can stay green). **UNPINNED**: no test would fail.
"(caveat …)" = the row is PINNED for its main axis but a named sub-contract is not.

### C1 — canonical predicate API + search_title (corroborate.py)

| # | Design claim (design-s9 §2 C1) | Status | Evidence |
|---|---|---|---|
| C1.1 | ONE canonical tokenizer (`title_tokens`), no script-local copies | **UNPINNED** | `title_tokens` imported test_s9:32, **never called by any test**; nothing pins "no script-local drift" — the watch still carries a private matcher (C1a.3) |
| C1.2 | `verbatim_match` = token-set F1 ≥ 0.95 + seniority-set equality | **PINNED** (caveat: the 0.95 boundary itself — only a 0.9 negative at test_s9:140-143; a threshold drift to 0.90 or 0.99 passes) | TestVerbatimMatch 6 tests: exact/order/punct/seniority/near-miss/empty |
| C1.3 | `li_location` table + unparsable → "United States" | **PINNED** | TestLiLocation 3 tests incl. the two-part conservative fallback |
| C1.4 | `token_multiset_key` = sorted token multiset + company | **PINNED** | TestTokenMultisetKey 3 tests (multiplicity, punctuation, company namespace) |
| C1.5 | `search_title(req_title, location, known_ids) → (hits, exc)` shape | **PINNED** | 4 tests drive the REAL method (only `fetch_text` faked) — the best fake in the file |
| C1.6 | ONE guest page: start=0, relevance sort, `keywords` = exact stripped req title, no sortBy/f_TPR | **UNPINNED** | `_page` fake (test_s9:182-195) ignores the URL entirely; no call-count assertion; a regression adding `sortBy=DD` or a second page passes (B3 P2, confirmed at fake level) |
| C1.7 | Returns NVIDIA-company cards passing verbatim_match | **PINNED** (caveat: the "nvidia ai" variant acceptance vs join-key asymmetry — B3 P2 — unpinned) | test_verbatim_hit_returned: foreign-co + near-miss both excluded |
| C1.8 | Excludes ids in `known_ids` | **PINNED** (provider level) | test_known_ids_excluded |
| C1.9 | **Caller** refreshes known_ids per accepted card within the batch (review finding 6) | **LOOSE** | test_sibling_double_append_prevented's fake returns `[]` on call 2 **regardless of known_ids**; deleting board_dump.py:668 keeps all 39 green — **verified by execution this audit** (Finding 1) |
| C1.10 | Exceptions returned as VALUES, never propagated | **PINNED** | test_transport_error_returned_as_value (real method, raising fetch_text) |
| C1.11 | `page_cards == 0` ⇒ `CorroborationBlocked('blocked_empty')`, retryable, never terminal | **PINNED** (provider level; empty-string page; a valid-HTML-zero-cards wall shares the same `if not cards` branch) | test_empty_page_is_blocked_empty |
| C1.12 | Phase-level blocked_empty/error status classification + retry | **UNPINNED** | the only phase-level blocked test uses `CorroborationBlocked("403 wall")` → status "blocked"; the "blocked_empty" and "error" arms of the substring ladder (board_dump.py:640-643) never execute in any test |
| C1.13 | "Module constants (test-pinnable): PAUSE_S = 1.5, BREAKER = 4" | **UNPINNED** | grep: no test asserts either value; both only ever monkeypatched (to 0 / 3 / 10). BREAKER 4→400 (breaker off) or PAUSE_S 1.5→0 ships green |

### C1a — join_population shared helper

| # | Claim | Status | Evidence |
|---|---|---|---|
| C1a.1 | One shared join helper; titlesearch & finish agree (req_dates/req_locations included) | **PINNED** at unit level | test_parity_with_two_step_join |
| C1a.2 | …including the details.jsonl plumbing at PHASE level | **UNPINNED** | every TestPhaseTitleSearch + TestFinishTitleSearchGate fixture seeds an EMPTY `.details.jsonl` (test_s9:349, 500) → board_dump:582/596 dark (E3 P2, confirmed) |
| C1a.3 | Watch unified on `corroborate.join_by_title` ("kills the 3-copy drift") | **UNPINNED — and unimplemented** | watch still runs a private `_window_match` (gha_board_watch.py:252-309, job_key-only, NO multiset tier); no test asserts unification (cross-ref B2 P1, opposite direction) |

### C2 — phase titlesearch (board_dump.py)

| # | Claim (design §2 C2) | Status | Evidence |
|---|---|---|---|
| C2.1 | Loads list+details+signals+li_index; population via the shared helper | **LOOSE** | loads execute in every phase test, but the details half is never non-empty (C1a.2) — population parity is pinned only where both phases compute it from the same empty inputs |
| C2.2 | State: one line per probed reqId; terminal = hit_new\|hit_indexed\|no_card ONLY; blocked\|error retried | **PINNED** (caveat: blocked_empty & "error" status strings never produced in any phase test; `hit_indexed` is a dead status the phase never emits — B3 P2 / C2 P3) | test_resume_skips_terminal (no_card), test_blocked_is_not_terminal_and_retries (blocked → re-search on rerun), state lines asserted in 5 tests |
| C2.3 | Hit cards appended with `source: "titleSearch"` | **PINNED** | test_hit_appends_card_with_source_and_writes_state |
| C2.4 | Batch knob `--title-search-batch` (default 50) | **UNPINNED** | `todo[:args.title_search_batch]` (board_dump.py:623) never exercised — every fixture is under the batch size; deleting the slice ships green |
| C2.5 | Circuit breaker on 4 consecutive blocked/blocked_empty | **LOOSE** | mechanism pinned with BREAKER monkeypatched to 3 (test_circuit_breaker_stops_batch); the default 4, the reset-on-success, and the counts-"error"-too drift (design-letter deviation, B3/C2 P3) are all unpinned |
| C2.6 | Politeness 1.5 s | **UNPINNED** | PAUSE_S zeroed in all 11 phase/watch tests; board_dump's per-probe sleep vs the watch's pause-skipping asymmetry (B3 P2) unpinned |
| C2.7 | Completion meta `{done, probed, terminal}` updated EVERY invocation; done=true only when every no_match req terminal | **PINNED** (caveat: the idempotent re-run path — empty todo, meta recompute only — is dark (E3); probed==terminal conflation untested (C2 P3)) | done True/False, terminal==0, population==1 all asserted (test_s9:377, 409-411) |
| C2.8 | Next `--phase corroborate` fetches signals for new cards ("no changes needed") | **PINNED** | TestCorroboratePicksUpTitleSearchCards — fetch_calls == [["2"]], exactly the unsignaled titleSearch card |
| C2.9 | Finish gate: no_match requires titlesearch done; unprobed ⇒ not_checked, never no_match (the P0) | **PINNED** for done=false + unprobed→not_checked, done=false + probed→no_match, done=true + probed→no_match, absent→pre-S9 | TestFinishTitleSearchGate 3 tests |
| C2.10 | …the drift cell: meta done=true + req with NO terminal line | **UNPINNED** — a correct pin (assert not_checked) is **RED today** (A4's live JR2013322 ships no_match); also no finish test ever seeds a non-terminal state line (ts_terminal filter back-edge dark — E3) | fixture absent from test_s9:487-551 |
| C2.11 | hit_indexed emission (in-index verbatim card found) | **UNPINNED** | status exists only in `_TS_TERMINAL` (board_dump:542) and finish's hardcoded tuple (:1022-1023); the 12 live lines are port artifacts (B3/C2) |

### C3 — join_by_title multiset tier

| # | Claim (design §2 C3) | Status | Evidence |
|---|---|---|---|
| C3.1 | Multiset key + company, seniority-set equality guard | **PINNED** for joins; the guard itself is **VACUOUS** — the test pair ("Senior Silicon Validation Engineer" vs "Silicon Validation Engineer") has UNEQUAL multiset keys so the pair never reaches the guard (verified this audit); equal multisets ⇒ equal seniority sets structurally (6/6 adversarial pairs; E3) | TestJoinMultisetTier.test_seniority_guard_blocks_tier — deleting corroborate.py:650-652 keeps it green |
| C3.2 | Joins order/punctuation variants job_key cannot (predicate coherence) | **PINNED** (caveat: design's 28-title collision corpus never used — 2 synthetic pairs stand in for the calibration) | test_order_variant_joins_when_job_key_fails, test_punctuation_variant_joins |
| C3.3 | Stopword-sensitive keys stay distinct | **PINNED** | test_stopword_distinction_holds + test_stopword_multiplicity_distinct |
| C3.4 | `match_tier: 'multiset'` stamp | **PINNED** at join level | asserted in 3 join tests |
| C3.5 | Greedy 1:1 within the tier | **PINNED** | test_greedy_one_to_one_in_tier |
| C3.6 | job_key tier consumes cards first (precedence) | **PINNED** | test_job_key_tier_still_wins_first |
| C3.7 | Cross-tier composition: reqId-served cards not re-assignable by title/multiset tiers at finish | **UNPINNED** | no fixture feeds phase_finish a card that is BOTH reqId-exact for one req and title-joinable for another — the Wave-A P0 (50 shared-URL groups, 54 misattributed rows) is invisible to the suite (C2/E3 confirmed; corroborate.py:619 `used_cards` starts empty) |
| C3.8 | Downstream: matchMethod='titleMultiset' + crossSourceRepostEvidence enum | **UNPINNED** | TestV21Columns v2.3 tests (test_board_dump.py:1081-1113) cover reqId/title/"" only; no multiset row ever derived (C2 P3 test-side) |

### C4 — job_key whitespace collapse

| # | Claim | Status | Evidence |
|---|---|---|---|
| C4.1 | `re.sub(r"\s+", " ", …)` on title+company | **PINNED** | TestJobKeyWhitespace 2 tests (double-space GT miss, tab/newline) |
| C4.2 | Disclosed side effect: fetch() ingestion dedup collapses whitespace variants | **UNPINNED** | linkedin_guest.py:229/232 dark; no `fetch()`-level dedup test (B3 P3 half-done pin, E3 confirmed) |
| C4.3 | Existing equality pins survive | **PINNED** | test_sources dash/paren pins green in the suite run |

### C5 — watch title-search fallback (gha_board_watch.py)

| # | Claim (design §2 C5) | Status | Evidence |
|---|---|---|---|
| C5.1 | Budget cell mechanics: shared mutable `[remaining]`, decrement per executed search, pre+in-loop checks | **PINNED** (function level) | test_budget_cell_bounds_searches: 5 rows, cell [2] → exactly 2 searches |
| C5.2 | No cell ⇒ NO title search (stateless lag shape) | **PINNED** (function level) | test_lag_pass_never_title_searches |
| C5.3 | Run-level wiring: main call gets `[TITLE_SEARCH_MAX]`, lag call gets none; MAX default 40 | **UNPINNED** | grep: `title_search_budget` appears ONLY in direct corroborate_new tests (test_s9:628,658,709); TestRunWatch/TestRecorroborate stub `corroborate_new` with `**k`-swallowers (test_board_watch.py:471-473, verified) → **deleting the kwarg at gha_board_watch.py:912 disables C5 in production, suite green** (D1/E3, independently confirmed); `TITLE_SEARCH_MAX` is referenced by NO test |
| C5.4 | Fallback serve: verbatim hit → fetch → assign; query = (req title, li_location) | **PINNED** | test_fallback_matches_unmatched_posting asserts ts_calls[0] == (title, "Santa Clara, California") |
| C5.5 | Foreign-reqId card serves nobody | **PINNED** | test_foreign_reqid_card_serves_nobody |
| C5.6 | jr == rid reqId-exact serve (watch:405-407) | **UNPINNED** | `_sig` defaults `req_id=""` → only the jr-less path is ever exercised in the fallback tests (D1/E3) |
| C5.7 | hits[0]-only assignment / served_cards 1:1 / sibling order | **UNPINNED** | no watch sibling test at all (D1 P2: hits[1] starvation) |
| C5.8 | Breaker / mid-loop deadline / budget-tail / empty-title-skip / both exception swallows | **UNPINNED** | watch:364-380 dark (E3 coverage-confirmed; D1 probes verified behavior but no test) |
| C5.9 | known_ids = window card ids passed to search_title (watch:383) | **UNPINNED** | every watch fake swallows args (`*a, **k` or records only title/location) |
| C5.10 | `e["signals"]` attachment on the main path (watch:916) | **UNPINNED** | E3: never executes in tests |

**Map totals: 47 normative claims extracted — 25 PINNED · 3 LOOSE · 19 UNPINNED.**
Unpinned per contract: **C1: 4 (+1 loose) · C1a: 2 · C2: 4 (+2 loose) · C3: 2 · C4: 1 · C5: 6.**
Six further PINNED rows carry named caveats (C1.2 boundary, C1.7 variants, C2.2
status strings, C2.7 idempotent re-run, C3.1 guard, C3.2 live corpus).

## Findings

### [P2] The in-batch known_ids refresh — the design's review-finding-6 contract — is not pinned by the test named after it; deletion survives, and the test's own comment asserts something it never checks
- File:line evidence: test_s9_titlesearch.py:436-466 (fake at 446-451 returns `[]` on call 2 unconditionally, ignoring `known_ids`); comment at :462 "and the second probe SAW the card id in known_ids" — no such assertion exists; `_TsProvider.known_ids_seen` (:318, :323, :450) is collected by a recorder **no test ever reads** (dead code in the test file — the pin was intended and lost). **Verified by execution this audit**: a /tmp copy of board_dump.py with line 668 (`known_ids.add(str(h.get("id")))`) deleted passes a verbatim replica of the test (1 passed, /tmp/e1r/test_mut_sibling.py). C2/E3 found the mechanism; this adds the execution proof + the dead-recorder evidence.
- Why it matters: without the refresh, sibling requisitions (the design's own 8/192 case) double-append cards to li_index → duplicate detail fetches + join pollution, silent wrong-data class, suite green.
- Suggested fix: make the fake consult known_ids (return the_card iff id ∉ known_ids) and assert `known_ids_seen[1] ⊇ {"50"}`; delete the misleading comment. (E3 quick-win #2 — unchanged.)

### [P2] search_title's URL and call-count contract is completely unpinned — the C1 "ONE relevance-sorted page, keywords = exact title" claim rests on an URL-blind fake
- File:line evidence: test_s9_titlesearch.py:182-195 — `_page` monkeypatches `corroborate.fetch_text` with `lambda url, *, params=None, cfg=None: html`; no test parses the query string, asserts `start=0`, the absence of `sortBy`/`f_TPR`/`f_WT`, `keywords == stripped req title`, or that exactly ONE fetch happens. Contrast the partitioned-index path, which IS URL-pinned (test_corroborate.py:373-390, parse_qs + served-tuple assertions). B3 P2 filed this; confirmed at fake level and re-listed here because it is one of the two largest holes in the C1 map.
- Why it matters: a regression adding `sortBy=DD` (both other call sites carry it), a page-2 sweep, or dropping the location param passes the entire suite and silently changes the recall/precision of the engagement-gap closer.
- Suggested fix: capture (url, call_count) in the fake; assert keywords/location/start and the absence of sortBy + count == 1 (E3 quick-win #9).

### [P2] The C5 production seam is guarded only by kwarg-swallowing stubs: deleting the budget-cell wiring disables the fallback in production with a green suite
- File:line evidence: gha_board_watch.py:912 (`title_search_budget=[TITLE_SEARCH_MAX]`); grep over ingest/tests: `title_search_budget` appears only in the three direct corroborate_new tests (test_s9:628,658,709); TestRunWatch._run and TestRecorroborate stub `watch.corroborate_new` with `lambda *a, **k: corroborate_out or {}` (test_board_watch.py:471-473 — read and verified). `TITLE_SEARCH_MAX` (and its default 40) is referenced by NO test. D1 P2/E3 P2 filed; independently confirmed via grep + stub read.
- Why it matters: the exact mock-swallow shape that let the cfg=None crash ship (documented precedent at test_board_watch.py:199-201); the fallback's live value (+4 matches on run #4) would silently vanish.
- Suggested fix: one run_watch-level recorder test — main call receives a cell == [watch.TITLE_SEARCH_MAX], lag call receives none (E3 quick-win #3); plus a constants test (`TITLE_SEARCH_MAX == 40`, `TITLE_SEARCH_BREAKER == 4`, `TITLE_SEARCH_PAUSE_S == 1.5`).

### [P2] The finish gate's drift cell (meta done=true + req with no terminal line) is unpinned — and a faithful pin is RED against today's code
- File:line evidence: board_dump.py:1073-1078 (`elif index_done and (not ts_started or ts_done or r["reqId"] in ts_terminal): sig = {"status": "no_match"}`); TestFinishTitleSearchGate (test_s9:487-551) constructs exactly three cells — done=false+unprobed, done=true+probed, absent. The fourth (done=true + unprobed) is the A4 live bug (JR2013322 ships no_match never probed) with three live reachability paths (C2 P1). Additionally no finish test ever seeds a blocked/error line in the state file (the ts_terminal filter's negative path is dark — E3).
- Why it matters: this is the B5 violation class the gate exists to prevent; the suite currently certifies the buggy behavior as untested rather than pinning the design.
- Suggested fix: RED test now (ts_meta {"done": true}, req without terminal line → assert not_checked) that turns green with A4/C2's per-req gate fix (E3 quick-win #1).

### [P2] The design's own §5 test matrix is not met: 2 items MISSING, 3 HALF-done — the suite is narrower than the contract it claims to implement
- File:line evidence (design-s9-titlesearch.md §5, 14 items): **MISSING** — "mid-batch crash recovery" (no test kills a titlesearch run mid-batch; the crash-window flush-order risk C2 P2 is exactly untested) and "port-migration test (terminal lines + cards materialized atomically)" (grep over ingest/tests: zero references to the port; the 12 hit_indexed live lines are covered by NO test). **HALF** — "token_multiset_key non-conflation against the 28-title collision corpus" (2 synthetic pairs; the live corpus never loaded), "job_key whitespace regression (incl. ingestion dedup pin)" (dedup pin absent — B3 P3), "duplicate-append prevention (in-batch known_ids refresh)" (Finding 1). 9 of 14 items are genuinely pinned. Not filed by neighbors as a design-matrix conformance gap (E3's coverage work overlaps but does not score the declared matrix).
- Why it matters: the design's review round conditioned approval on this matrix; three of the five misses sit on wrong-data paths (crash window, port atomics, double-append).
- Suggested fix: score the matrix in CI-facing terms — add the two missing tests, close the three halves (E3 quick-wins #2/#5 + a corpus-driven parametrization).

### [P3] test_seniority_guard_blocks_tier never reaches the guard it names — the C3 seniority guard is protected by multiset inequality, not by the test
- File:line evidence: test_s9_titlesearch.py:260-264; verified this audit: `token_multiset_key("Senior Silicon Validation Engineer","NVIDIA") != token_multiset_key("Silicon Validation Engineer","NVIDIA")` → the pair is never a multiset candidate, so corroborate.py:650-652 is never consulted; 6/6 equal-multiset adversarial pairs have equal seniority sets (guard structurally vacuous — E3's finding, test-side confirmed here). Deleting the guard keeps the suite green.
- Why it matters: misleading test name; if the multiset key ever changes (e.g. stopword stripping — the exact rejected v1 variant), seniority-blind misjoins would surface with the guard's test still green.
- Suggested fix: either document the guard as belt-and-braces in the test, or pin the real invariant: for equal-multiset pairs the seniority sets are equal (a property test), and add the seniority-mismatch case ONLY as a join-level negative (multiset-equal + seniority-different is unconstructible today).

### [P3] Phase-level status ladder ("blocked_empty" / "error") and the 429-classification drift are unpinned
- File:line evidence: board_dump.py:640-643 — substring classification ("blocked_empty" / "403"|"blocked" / else "error"); the only phase-level exception test uses `CorroborationBlocked("403 wall")` → "blocked" (test_s9:392-417). No test produces a "blocked_empty" or "error" status line at phase level; B3/C2's P3 (429 reads "error"; breaker counts error — design-letter deviation) is therefore invisible to the suite. Both statuses are equally retryable so no state effect today.
- Suggested fix: parametrize the blocked test over ["403 wall", CorroborationBlocked("blocked_empty…"), RuntimeError("read timeout")] asserting non-terminal in all three.

### [P3] verbatim_match's 0.95 threshold and title_tokens itself have no direct pin
- File:line evidence: the near-miss negative is F1≈0.9 (test_s9:140-143); no boundary case at ≈0.95 (e.g. 19/20-token overlap). `title_tokens` — the C1 centerpiece "ONE canonical tokenizer" — is imported (test_s9:32) and never asserted directly; nothing pins the tokenizer's stopword/seniority composition or prevents script-local re-implementations.
- Suggested fix: one boundary test (F1 exactly at threshold, one token below); one direct title_tokens test (stopwords dropped, case, punctuation) + a lint-style guard is overkill — a pin on the module-level API presence in corroborate (not scripts) suffices.

### [P3] Watch fallback jr==rid serve, served-dup guard, breaker/deadline/tail, known_ids arg, signals attach — the C5 edge matrix is pinned nowhere (census consolidation)
- File:line evidence: watch:405-407 (jr==rid), :400-401/:412-415 (served-dup + already-served), :374-377 (breaker), :370-373 (deadline), :368-369 (tail), :379-380 (empty-title), :383 (known_ids arg), :916 (signals attach) — all dark (E3) / behavior-verified-only-by-probes (D1). The 4 shipped TestWatchTitleSearchFallback tests cover: happy jr-less serve, budget bound, no-cell, foreign-jr. D1 P2 enumerated the matrix; this audit's contribution is only the map placement (C5.6-C5.10) — no new items.
- Suggested fix: D1's /tmp probes are directly transcribable; cheapest three = jr==rid serve, served-dup guard, 2-block breaker (E3 quick-wins #6-8).

## Vacuous/loose census over the 39 tests

Per-test classification (name → what is actually pinned):
- **31/39 SOLID** — would fail on the regression their name/docstring promises.
- **5/39 PIN-LESS-THAN-NAMED** (execute the claim, fake swallows a named seam):
  1. `test_verbatim_hit_returned` — filter pinned; URL + call-count seam swallowed by `_page`.
  2. `test_parity_with_two_step_join` — unit parity pinned; phase-level details plumbing never exercised (C1a.2).
  3. `test_circuit_breaker_stops_batch` — stop-mechanism pinned at BREAKER=3; default, reset-on-success, and trip-set drift unpinned.
  4. `test_fallback_matches_unmatched_posting` — serve + query args pinned; known_ids/company args swallowed.
  5. `test_budget_cell_bounds_searches` — count bound pinned; `index_cards(**k)` / `search_title(*a, **k)` swallow every argument (the only C5 test that could check them).
- **3/39 WOULD SURVIVE DELETING THE NAMED BEHAVIOR**:
  1. `test_sibling_double_append_prevented` — survives deleting board_dump.py:668 (executed proof, Finding 1).
  2. `test_seniority_guard_blocks_tier` — survives deleting the seniority guard (Finding 7).
  3. `test_lag_pass_never_title_searches` — pins the corroborate_new no-cell contract but is the only guard for "lag pass never searches" as a SYSTEM; deleting the run_watch kwarg that distinguishes main from lag (gha_board_watch.py:912 in reverse: removing the CELL from the main call) leaves it green.

**Worst 5 (one-line reasons):**
1. `test_sibling_double_append_prevented` (test_s9:436) — fake ignores known_ids, comment claims an assertion that doesn't exist, dead `known_ids_seen` recorder; deletion-proven unpinned.
2. `test_seniority_guard_blocks_tier` (test_s9:260) — never reaches the guard; pins multiset inequality under a guard-pinning name.
3. `TestSearchTitle` as a class (test_s9:182-238) — the URL-blind `_page` fake leaves C1's entire request contract (one page, keywords, start, no sortBy) unpinned while the tests read as provider-contract pins.
4. `test_lag_pass_never_title_searches` (test_s9:661) — function-level pin standing in for a production seam that only `**k`-swallowers touch; C5 can be disabled in production, suite green.
5. `test_budget_cell_bounds_searches` (test_s9:634) — `**k` swallowing + count-only assertion; no C5 test validates ANY argument production sends (company, known_ids) except title/location in test #4 of the class.

## Fake-vs-real contract mismatches

- **Exceptions-as-values: MODELED CORRECTLY.** TestSearchTitle drives the real `search_title` (only `fetch_text` faked — the strongest pattern in the file); `_TsProvider` returns `(hits, exc)` tuples; `CorroborationBlocked("…")` single-arg matches the real `class CorroborationBlocked(RuntimeError)` (corroborate.py:218). Residual gap: the phase's substring classification ladder never sees a realistic timeout/429 message (Finding 8).
- **blocked_empty vs no_card: provider-level pinned with an empty-string page.** A real soft wall is more plausibly valid-HTML-with-zero-cards (login/interstitial); both collapse into `if not cards` (corroborate.py:367) so the pin holds structurally — but the phase-level `blocked_empty` status and its retry are unpinned, and the watch never tests blocked_empty at all (it decrements budget then continues — correct per D1, unpinned).
- **known_ids: the one bug-hiding mismatch.** `_TsProvider` accepts and records but never consults known_ids (deletion-proof, Finding 1); the watch fakes swallow it entirely (C5.9). The real provider consults it (corroborate.py:376) and the real watch passes the window's card ids (gha_board_watch.py:383) — a regression passing `set()` would re-offer already-indexed cards and no test would notice.
- **company: fakes never exercise the degenerate shapes.** `_card` always carries a company; no test feeds search_title a company-less/None card (real `_parse_search_results` can emit them; excluded safely at corroborate.py:378 via `(card.get("company") or "")`), and the "nvidia ai" variant acceptance-vs-join-key asymmetry (B3 P2) is unpinned. The port's historical company=None trap has no test.
- **`_sig` default `req_id=""`** — realistic for jr-less cards, but as the only shape used in the fallback happy path it leaves jr==rid unpinned (C5.6). TestCorroborateNew (window path) exercises jr shapes properly — the fallback's fake matrix is the thin one.
- **`_TsProvider`'s script-routing heuristic** (`rid.endswith("_" + req_title[:8]) or rid in req_title`, test_s9:326) matches nothing in any fixture — every test rides single-key or homogeneous scripts through the sequential fallback. Latent fake fragility: a second req with a different scripted outcome would silently mis-route.

## Verdict

**P2×5 (2 execution-verified confirmations of neighbor items with new evidence, 2 cross-ref confirmations at fake/wiring level, 1 new design-matrix conformance gap) · P3×4** — the suite is green, fast (39 tests / 0.53 s; 237 / 1.69 s across the four files), and genuinely pins the C1 predicate core, the C3 join mechanics, the C2 state-machine happy paths, and the finish gate's done=false direction. But the coverage map shows **19 of 47 normative claims unpinned and 3 loose**, concentrated exactly where the fakes stub the contract away: the request-level URL contract (C1), the in-batch dedup and status ladder (C2), the cross-tier composition and CSV stamp (C3), the ingestion dedup (C4), and the entire C5 production seam + edge matrix. The design's own §5 matrix is 9/14 pinned, 3 half, 2 missing. The single most actionable fact: **the two tests whose names promise the two behaviors the design review round specifically added (in-batch known_ids refresh, seniority guard) both survive deleting those behaviors.**

## What I checked and found CLEAN
- Suite health: 39/39 green in 0.53 s (test_s9_titlesearch.py); 237/237 green in 1.69 s across test_s9 + test_board_dump + test_corroborate + test_board_watch; no flakes, no skips, no collection warnings.
- The 4 TestSearchTitle tests drive the REAL provider method with only `fetch_text` faked — provider-level pins (verbatim filter incl. near-miss + foreign company, known_ids exclusion, exceptions-as-values, empty-page → blocked_empty) are trustworthy.
- C3 join mechanics: 5 of 6 TestJoinMultisetTier tests are genuine pins (order/punctuation joins, stopword distinctness, job_key precedence, greedy 1:1, match_tier stamp) — the multiset tier's core is the best-covered C-contract.
- The finish gate's three shipped cells are correctly constructed (matched/probed/unprobed triple in the incomplete fixture; absent-state back-compat) and assert the CSV-level outcome (corroborationStatus), not internals.
- TestCorroboratePicksUpTitleSearchCards pins the exact fetch set ([["2"]] — only the unsignaled titleSearch card), the design's "no changes needed" claim.
- TestCorroborateNew (window path) is the model the fallback tests should follow: real job_key matching, reqId-exact override, foreign-reqId, blocked-index no-op, DETAILS_MAX bound, kwargs recorded and asserted (index_calls == exact dict).
- The board_dump.py state-write assertions (status, reqId, source stamp, meta done/population/terminal) read the actual files back — no in-memory shortcut assertions.
- No test depends on wall-clock or network; time-bomb-free (the S7 class is guarded, e.g. test_days_on_market_uses_snapshot_date's date-independent expectation).
- Both monkeypatch seams are the production ones (`corroborate.fetch_text` module attr, `board_dump.corroborate.get_provider`), and constants are read at call time (monkeypatchable — B3's clean check re-confirmed).
- Fake signatures match the real ones positionally (`search_title(req_title, location, known_ids, company="NVIDIA")` — corroborate.py:343-345); the `_page` HTML shape exercises the real parser's card markers.
