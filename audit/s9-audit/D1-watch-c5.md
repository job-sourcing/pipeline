# Watch C5 title-search fallback — code-level deep audit (S9-D1)

Scope: `scripts/gha_board_watch.py` — `corroborate_new` (312-421), `_window_match`
(252-309), the main call site (909-912), the lag-pass call site (976-977),
`TITLE_SEARCH_MAX` (113), plus `corroborate.py` `search_title`/`fetch_signals`
contracts and the C5 tests (`ingest/tests/test_s9_titlesearch.py`
TestWatchTitleSearchFallback, `ingest/tests/test_board_watch.py`
TestCorroborateNew/TestRunWatch/TestRecorroborate). All behaviors below were
verified by execution probes against the real module (fakes injected at the
`watch.corroborate.get_provider` seam; scratch `/tmp/d1-watch/`, repo untouched).
Live evidence: GHA run #4 ("+14 new" → window 1/14 → "+4 matches from 13
searches (budget 27 left)") and run #5 (+0 new; "corroborated 1/78" = lag pass).

## Findings

### [P2] Window/fallback foreign-reqId policy asymmetry: a card whose job_req_id names ANOTHER new posting serves its req in the window path but nobody in the fallback
- Evidence: `gha_board_watch.py:293-301` (window): `jr` truthy → `if jr in
  input_rids and jr not in out: out[jr] = s` — serves the req NAMED BY the card
  (reassignment away from the title-matched row). `gha_board_watch.py:404-411`
  (fallback): `if jr: if jr == rid: out[rid] = s ... continue` — serves nobody
  unless jr equals the SEARCHING req. Same card shape, opposite outcome:
  probe P1 (window) → `{JR1}`; probe P2 (fallback, both siblings searched) →
  `{JR1}` only after JR1's own second search; probe P10 (fallback, budget=1
  consumed by the sibling's futile search first) → `{}` — the jr-named req
  never corroborated. The docstring (`:326-327` "the SAME reqId-exact / 1:1 /
  foreign-reqId-serves-nobody policy as the window path") and the inline
  comment (`:408-410` "serves nobody (same policy as the window path)") are
  both false in this corner. The dump disagrees too: `join_by_req_id`
  (corroborate.py:527-547) serves the jr-named req unconditionally — on the
  same data, window and dump corroborate JR1, fallback does not.
- Why it matters / reachability: sibling requisitions with verbatim-equal
  titles are the design's own documented case (8/192 probe hits ≈ 4%,
  design-s9 §1). The asymmetry self-heals only when the jr-named sibling gets
  its own search later in the loop; it becomes a PERMANENT watch-feed miss
  when the loop is cut first (budget 40-tail with >40 unmatched, deadline,
  breaker — P10 demonstrates the budget-tail form), because an
  enriched-but-signal-less row never re-enters the fallback population (see
  next finding). No wrong data ships — this is recall, not misattribution.
- Suggested fix: mirror the window policy — `if jr in input_rids and jr not in
  out: out[jr] = s; served_cards.add(...)` (serving the named req directly),
  and fix the two "same policy" comments; add the jr∈input∧jr≠rid test.

### [P2] hits[0]-only assignment: a sibling card at hits[0] starves the req's own card at hits[1] — never fetched
- Evidence: `gha_board_watch.py:392-394` — `card = hits[0]` with the comment
  "1:1 by construction — the card was FOUND by this req's exact title". Being
  found by exact title does not imply ownership — precisely the sibling
  collision the design documents. Probe P4: JR1 served card 7 (jr=JR1); JR2's
  search returns `[card7 (served), card8 (jr=JR2 — JR2's OWN card)]` → the
  served check at `:400` discards hits[0] and the loop CONTINUES — card 8 is
  never fetched → JR2 unmatched despite its reqId-exact card sitting at
  hits[1]. Same for the jr-less form (probe P3: both siblings get the same
  card; only the first is served, second gets nothing).
- Why it matters: recurring recall loss in exactly the collision family the
  fallback exists for (~4% of hit cards are verbatim hits for multiple sibling
  reqs); `search_title` already did the work (the card is in `hits`) and the
  caller throws it away. board_dump's phase_title_search, by contrast, takes
  ALL hits into the index and lets the join assign.
- Suggested fix: iterate `hits` in order — take the first hit with `jr == rid`
  if any, else the first unserved jr-less hit; stop at the first served/foreign
  hit only after checking the rest (still 1 detail fetch per tried hit,
  bounded by page size 10); pin with a sibling-order test.

### [P2] One-shot fallback opportunity: enriched-but-unmatched rows are never title-searched again, and the lag pass is structurally blind to their cards
- Evidence: fallback population = `corroborate_new`'s input = `enrich_input`
  (new + backlog only, `:906`, `:362`). A row that WAS enriched but got no
  signal (blocked index that day, budget-tail, deadline) has a feed record
  with no error → `_recoverable` (`:888-896`) is False → never in backlog →
  never in a future `corroborate_new` input. Its only retry is the lag pass
  (`:961-991`), which by design never title-searches and whose window is the
  same ~100 most-recent-cards index the main call already missed — run #4
  proves the population exists (4 of 13 unmatched rows' cards were OUTSIDE the
  window and only the fallback found them; a card outside the top-100 by date
  ages further out, so tomorrow's lag pass cannot see it either). The design
  C5 resolution "signal-less rows are already retried by the lag pass"
  (design-s9-titlesearch.md:139-140) is true only for window-reachable cards,
  not for the fallback's own target population. Blocked-index day: verified
  probe P7 — `CorroborationBlocked` at `:340-342` returns {} BEFORE the
  fallback (0 searches; correct per-request hygiene since `search_title` rides
  the same walled guest endpoint), but that day's new rows then fall into
  exactly this hole.
- Why it matters: a single bad day (wall, budget, deadline) permanently
  degrades the watch feed for that day's niche-title cohort — the watch-side
  analog of the B5 class (blocked ≠ no_match) with no state to retry from.
  Watch feed only; the CSV is covered independently by board_dump's
  titlesearch phase.
- Suggested fix (cheap): extend the lag pass's `recent` eligibility to rows
  with no signals within RECORROBORATE_DAYS and let THE LAG PASS pass a budget
  cell too (e.g. a small one) — or feed signal-less first_seen-today rows
  back as backlog; either way, document the retry doctrine.

### [P2] C5 critical-path test gaps: the production wiring itself (run_watch → budget cell) and 7 fallback behaviors are unpinned
- Evidence (tests read in full): `TestWatchTitleSearchFallback`
  (test_s9_titlesearch.py:597-711) pins only 4 behaviors — happy-path jr-less
  serve (with li_location assertion), budget cell bounding, no-cell → no
  search, foreign jr (∉ input) serves nobody. `TestCorroborateNew`
  (test_board_watch.py:318-444) pins window-path behaviors only, and its
  `_FakeProvider` (test_board_watch.py:291-315) has NO `search_title` — every
  TestCorroborateNew test calls corroborate_new WITHOUT a cell (a cell would
  crash on the missing method). `TestRunWatch._run` and `TestRecorroborate`
  stub `watch.corroborate_new` with `**k`-swallowing lambdas
  (test_board_watch.py:471-473, 645-649) — so NOTHING asserts run_watch passes
  `title_search_budget=[TITLE_SEARCH_MAX]` at gha_board_watch.py:912:
  deleting that one kwarg (production fallback disable) ships green. Unpinned
  additionally: (a) jr ∈ input ∧ jr ≠ rid (the P2 asymmetry — would fail if
  asserted as window parity); (b) jr == rid reqId-exact serve in the fallback
  (`_sig` defaults req_id="", so only the jr-less path is ever exercised);
  (c) watch-level circuit breaker (probe P8: fires at exactly 4 — unpinned);
  (d) mid-fallback deadline stop (probe P12 — unpinned); (e) sibling-dup /
  served_cards cross-path 1:1 at watch level (no watch sibling test at all —
  B3/C2 flagged the board_dump sibling fake ignoring known_ids; the watch
  counterpart doesn't exist); (f) blocked-index-with-cell → fallback skipped
  (probe P7); (g) empty-title skip consuming no budget (probe P9);
  multi-watch budget isolation; the "+N from M (budget K left)" arithmetic;
  the e["signals"] attachment at :913-916 for MAIN-path (fallback) matches.
- Why it matters: the fallback's guardedness claims (budget/deadline/breaker/
  1:1/policy parity) are mostly real in code but unprotected against
  regression — the same mock-swallow shape that let the cfg=None crash ship
  (test_board_watch.py:199-201 documents that precedent).
- Suggested fix: one run_watch-level test with a recording fake asserting the
  main call got a cell and the lag call didn't; one fake with search_title
  used across the missing matrix above (the probes in /tmp/d1-watch/probe2-4
  .py are directly transcribable).

### [P3] Deadline is not re-checked between search_title and fetch_signals; served-card check happens after the fetch (wasted duplicate fetch + bounded overshoot)
- Evidence: `gha_board_watch.py:370` checks the deadline at loop top only;
  `:382-396` then runs search_title → fetch_signals with no re-check (probe
  P13: a search starting before the deadline still performs the detail fetch
  after it). Overshoot is constant-bounded: one search (≤ cfg.http_timeout_s
  = 15s) + one detail fetch (≤15s + _DETAIL_PAUSE_S 1.0s inside fetch_signals)
  + TITLE_SEARCH_PAUSE_S 1.5s at :415 ≈ ≤ ~32.5s worst case — same
  one-iteration-overshoot idiom as enrich_new (`:244-248`), so acceptable.
  Separately, `:396-401` fetches signals for the hit BEFORE the
  `in served_cards` test — in sibling-collision runs the same card is
  detail-fetched twice within seconds (probes P3/P4/P5/P11 all show
  fetches `[['7'], ['7']]`). The `except Exception: continue` at `:397-398`
  is silent and no breaker counts fetch failures (B3's P3 "breaker blind to
  detail-fetch blocks" — corroborated here).
- Suggested fix: hoist the served_cards test above fetch_signals; re-check
  the deadline between search and fetch; log swallowed fetch exceptions.

### [P3] No fallback provenance in newposts.jsonl — fallback matches are indistinguishable from window matches in the artifact
- Evidence: `:913-916` attaches the same signal record either way; signal
  records carry no method/source field (verified on the local feed: 93 unique
  reqIds, 7 with signals, key set = the provider's 13-key contract — no
  provenance; the design's C5 note "the watch feed has NO corroborationStatus
  field" anticipated this). The ONLY observability of the split is the console
  line "[watch] title-search fallback: +N matches from M searches (budget K
  left)" (:418-420) in the GHA log. The run #4 "+4" therefore cannot be
  re-derived from the committed artifact after log expiry.
- Suggested fix: stamp `e["signals"]["match_method"] = "title_search_fallback"
  | "window"` (or a sibling field on the record) at attach time — one line,
  keeps the feed self-describing for future audits.

### [P3] Multi-watch budget scaling is latent and undocumented; env knobs missing from the docstring
- Evidence: the budget cell is created inside `run_watch` (`:912`), so each
  watch gets a fresh TITLE_SEARCH_MAX=40 and its own BUDGET_SECONDS deadline
  (`:905`) — per-run-per-watch, not per-process. config.json has exactly ONE
  watch today (verified), so no live exposure; a second board doubles guest
  search volume to 80/run with no cross-watch accounting. Adjudication vs the
  design: design-s9 C5's "run-level cap" is written in the main-vs-lag
  context ("corroborate_new runs TWICE per watch run", design:140-144) and
  the analogous BUDGET_SECONDS is also per-watch — so per-watch is the
  coherent reading and the implementation matches intent; the doc simply
  never contemplated multi-watch totals. No test pins the isolation. Also:
  `WATCH_TITLE_SEARCH_MAX` (:113) and `WATCH_RECORROBORATE_DAYS` (:114) are
  absent from the module docstring's "Env knobs" list (:60-62).
- Suggested fix: one docstring line ("budgets are PER WATCH — N watches × 40
  searches") + the two env knobs in the list; optionally a multi-watch test.

## Verdict
P0×0 / P1×0 / P2×4 / P3×3(+1 verified B3 cross-ref) — the C5 fallback is
correct on every guarded axis I could execute (budget, breaker, deadline,
1:1, B5 directions, lag-pass exclusion, run #4 arithmetic), but its
assignment policy diverges from the window path in the sibling-reqId corner
(itself plus hits[0]-only loses the req's own card at hits[1]), the
opportunity is one-shot with a structurally blind retry path, and the
production wiring that enables the fallback at all is unpinned by tests.

## What I checked and found CLEAN
- **Budget-cell mechanics** (`:313-421, :909-912, :976-977`): fresh cell per
  run_watch; lag-pass call passes NO cell (returns before the fallback block
  at `:360-361`) — design-conformant, pinned by test_lag_pass_never_title_
  searches. Budget decremented exactly once per executed search (`:384`),
  never on skip paths — empty-title rows consume nothing (probe P9: 1 search,
  39 left); pre-loop (`:363`) + in-loop (`:368`) checks both present. Cell
  shared across the whole unmatched loop including backlog rows (enrich_input)
  — intended extension, bounded.
- **Run #4 arithmetic** (live evidence, mirror state not local — git remote -v
  shows only the private archive origin; last back-sync predates run #4, so
  verified from code + log): 14 new − 1 window = 13 unmatched searched;
  40 − 13 = 27 left ✓; "+4" = unmatched rows that entered `out` during the
  loop (window matches excluded by construction — `unmatched` filtered at
  `:362` before any fallback serve); no breaker/budget-stop/deadline lines in
  the log ↔ none fired (13 < 40, 0 consecutive blocks). Run #5: +0 new →
  `if not new_rows: return {}` before provider construction (pinned) — silent
  no-op; "corroborated 1/78" is the lag pass (window-only, no cell) ✓.
- **Early-exit fallthrough** (`:328-353`): no-cards path prints and FALLS
  THROUGH to the fallback with known_ids=∅ (correct — the fallback is exactly
  for window-invisible postings); no-window-match path returns ({}, ∅) and
  falls through; blocked index returns {} BEFORE the fallback (probe P7: 0
  searches) — correct: search_title rides the same guest endpoint, so
  searching into a wall would burn 4 requests to the breaker for nothing;
  B5-safe (the watch writes nothing terminal; postings stay signal-less).
  Deadline-past-at-entry skips everything (probe P6).
- **served_cards cross-path 1:1**: known_ids at `:383` = ALL index card ids
  (probe P11: verified the set contains the window-served card) — the
  fallback can never return a window card at all; even a provider that
  ignores known_ids is stopped by the served_cards guard at `:400` (probe
  P11: no re-serve); fallback→fallback sibling dups blocked the same way
  (probe P3: one serve, second skipped). Window and fallback write the SAME
  `out`/`served_cards` objects — no cross-path double-serve exists.
- **ReqId-exact and jr-less serves in the fallback** behave as coded (probes
  P5/P3); matched-only signal filter (`:399`) identical to the window's
  `sig_by_card` filter; `str(card["id"])` id-normalization consistent across
  both paths and known_ids.
- **newposts.jsonl effect** (`:913-917`): fallback matches land in the feed
  with signals attached identically to window matches (same `signals` var);
  the lag pass's just-corroborated skip (`:973-974`) pops fallback matches
  too — no double corroboration; digest NEW lines include fallback
  applicants via the same `signals` dict.
- **Breaker**: fires at exactly corroborate.TITLE_SEARCH_BREAKER=4 consecutive
  exc-values, resets on any clean return including empty hits (probe P8);
  checked at loop top before each search. (B3's P3 — breaker counts ALL
  exceptions, not just blocked/blocked_empty per the design letter — applies
  here; not re-derived.)
- **B3's P2 (pause placement) VERIFIED, not re-derived**: `:415` is reached
  ONLY on the jr-less title-serve path; the continue paths that skip it are
  exc (`:386-388`), no-hits (`:390-391`), fetch-exception (`:397-398`),
  no-signal/already-served (`:399-401`), and the whole `if jr:` block
  (`:404-411`) — i.e. BOTH the foreign-reqId skip AND the successful
  reqId-exact serve skip the pause (B3's enumeration listed five paths; the
  jr-exact serve is the sixth, same family). board_dump sleeps per probe
  unconditionally — asymmetry confirmed as filed.
- **Enrichment interplay**: BUDGET_SECONDS deadline is created per run_watch
  (`:905`) — the fallback cannot starve the NEXT watch's enrichment (each
  watch gets a fresh 240s); within one watch it can preempt the repost R2
  re-fetch (deadline-checked per event, `:682-685`, degrades to 'label'
  confidence) and the lag pass (>30s gate, `:961`) — both graceful-by-design
  degradations. Worst-case fallback wall-clock is deadline-bounded (loop-top
  check, probe P12: mid-loop expiry stops the next search); politeness sleeps
  ≤ 40×(1.5 + 1.0)s given the pause-skip paths.
- **Constants/wiring**: TITLE_SEARCH_MAX=40 default; no WATCH_TITLE_SEARCH_
  MAX override in .github/workflows/board-watch.yml (GHA runs the default);
  20-min job timeout, 6 legs/day cap bound total exposure; config.json = 1
  watch; workflow checkpoint rescues only runner-owned state files.
- **Test suite re-run**: the 4 TestWatchTitleSearchFallback tests +
  TestCorroborateNew (9) pass as shipped (executed via probes reproducing
  their fixtures — no repo test files were modified).
