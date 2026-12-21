# Watch + sources tight verification (S9-H3v, Wave H re-dispatch)

Independent READ-ONLY verification of the fix-wave changes on the
watch/sources surface. Scope per dispatch: `scripts/gha_board_watch.py`
(backlog_rows / first_seen / C5 fallback / budget-cell pin),
`ingest/jobsearch/sources/linkedin_guest.py` `_parse_num_applicants`,
`ingest/jobsearch/corroborate.py` `_paginate_query` + `li_location`,
`ingest/jobsearch/sources/workday.py` `fetch`/`detail_payload`,
`ingest/jobsearch/sources/base.py` `clean_html`. Pre-fix findings verified
against: D2-watch-mainloop.md (P1 backlog shape, P2 first_seen drift),
D3-linkedin-guest.md (P2 empty-200-terminal, P2 applicants precedence),
F3-workday-surface.md (P2 fixed-step, P2 info:{} zombie, P2 clean_html
entities), plus D1-watch-c5.md (P2×4 fallback policy/pause/provenance/
test-gap). Method: full code-walk of every touched function with line
citations, targeted test run (`tests/test_board_watch.py +
test_sources.py + test_sources_workday.py + test_corroborate.py` —
**208 passed in 11.2s**), live-data cross-checks on
`data/workday/nvidia_us_fulltime.list.jsonl` (1,406 rows) and
`data/board_watch/nvidia_us_fulltime.newposts.jsonl` (161 lines / 107
unique reqIds). Tight re-dispatch: no elaborate simulations.

## Findings

### [P2] The watch's C5 title-search location targeting is DEAD in production — watch rows never carry `primaryLocation`, so every fallback search runs location="United States"; the pin test feeds dump-shaped rows and asserts targeting production cannot reach
- File:line evidence: `scripts/gha_board_watch.py:406` —
  `loc = corroborate.li_location(r.get("primaryLocation") or "")` where
  `r` comes from `enrich_input` = `new_rows + backlog_rows`, BOTH built
  from `current[rid]` (gha_board_watch.py:916, :948-949) — CXS LIST rows.
  Live list.jsonl: **0/1,406 rows carry `primaryLocation`** (key set =
  bulletFields, company, externalPath, locationsText, postedOn, reqId,
  title, url — verified by script). The field exists only on DETAIL
  payloads (`jobPostingInfo.location`), which the fallback never sees.
  So `r.get("primaryLocation")` is always `""` → `li_location("")` →
  `"United States"` (corroborate.py:231) for EVERY watch title search.
  Meanwhile `tests/test_s9_titlesearch.py:630-632` builds watch rows
  WITH `"primaryLocation": "US, CA, Santa Clara"` and :668 asserts
  `P.ts_calls[0][1] == "Santa Clara, California"` — the test pins a
  production-unreachable shape (D1's probe fixture shape, carried over).
- Why it matters / how reachable: every watch fallback search (run #4:
  13 searches) runs US-wide instead of city-targeted. Safe direction
  (broader recall, no misattribution — verbatim + reqId policies still
  guard), but for common titles the req's own card can rank below the
  one-page top-10 in a US-wide relevance sort that a city-targeted
  search would surface — a recall gap in exactly the fallback's mission
  (cards the window missed). Also means the 826ff35 "Remote" li_location
  fix has ZERO effect on the watch path (dump-only benefit), and the
  code+testcombo actively misleads readers into believing the watch
  targets locations.
- Suggested fix: either derive the search location from a field the list
  rows DO carry (e.g. map `locationsText`, or thread `enrich_new`'s
  detail-fetched `jobPostingInfo.location` for rows enriched this run),
  or honestly pass `location="United States"` and delete the dead read;
  fix the test fixture to watch-shaped rows so the pin reflects reality.

### [P2] The 25 pre-fix shape-burned rows are TERMINALLY unenriched and will NOT heal — the D2 P1 remedy's promised recovery is not implemented (no attempts reset for url=="" records), and the first_seen fix perpetuates their drifted feed dates
- File:line evidence: `_recoverable` (gha_board_watch.py:938-946) retries
  enriched-with-error rows only while `attempts < 3`. Live feed (back-
  synced at 362ad7b, pre-dating fix 852bb5f): 25 unique reqIds with a
  last-record error, **all 25 at attempts=3**, **all 25 still on the
  1,406-row board**, and all 77 error records in the feed have
  `url=""` (the pre-fix state-shaped burn — no post-fix retry has ever
  run). D2's P1 fix text explicitly promised "the 25 rows heal on their
  next retry once fixed … simplest: reset attempts for records with
  `url == ''`" — no such reset exists anywhere in the current code
  (grep: no attempts reset path). Net: the MECHANISM is fixed (verified
  below) but the 25 live postings (23% of the feed's 107 unique reqIds)
  remain permanently without watch-side enrichment/signals; the lag pass
  cannot rescue them either (their last-record `first_seen` is the
  drifted 09-13/09-14 date — outside RECORROBORATE_DAYS=2 — and they
  carry error records, not signal-less records). Compounding: the
  first_seen fix (enrich_new :228-229) prefers the FEED record's
  `first_seen` over the STATE's (prior_feed seeding at :962-965 only
  fires for reqIds ABSENT from the feed) — for these 25 rows the feed
  date is the drifted one (verified: 25/25 last-record first_seen ≠
  state first_seen), so even a forced retry would perpetuate the drift
  instead of healing from the state's true first sighting.
- Why it matters: the watch feed is the durable per-reqId product (the
  digest's NEW-line tenure/applicant evidence); 25 live postings have
  no startDate/description/signals there and never will. CSV impact is
  nil (board_dump's independent details phase covers all 1,406 — F3
  verified), so P2 not P1.
- Suggested fix: in the feed load (or `_recoverable`), treat error
  records with `url == ""` as shape-broken-era strikes (attempts=0) so
  the fixed retry path picks them up; when retrying such rows, seed
  first_seen from the STATE row when the feed record predates the fix
  (or always prefer state first_seen — it is the authoritative first
  sighting; the feed-seeding branch then only covers crash survivors).

### [P2] `blocked_empty` cannot distinguish a genuinely-empty query from a soft wall → a never-done LIVELOCK class: single-mode resume landing at the exact serving end re-blocks forever; a legitimately-zero-result partitioned slice forces the full ~90-request matrix to re-run EVERY invocation with `done` never set
- File:line evidence: `_paginate_query`
  (corroborate.py:379-388) converts ANY 0-parsed-card 200 page — empty
  BODY or wall-HTML alike — into `CorroborationBlocked('blocked_empty')`
  with `exhausted` left False. Two livelock shapes follow:
  (a) SINGLE-mode resume: `index_cards` (corroborate.py:481-484) raises
  when nothing was gained at `start_offset`; board_dump.py:594 resumes
  from the persisted offset and :596-600 writes `{offset, done:False,
  blocked:True}` on the raise — a resume boundary landing exactly at
  the serving end (page-cap or card-cap exit after a FULL last page,
  e.g. exactly 100 cards with max_pages=10) re-raises on every future
  run, never completing, never advancing.
  (b) PARTITIONED: a NON-first slice whose query legitimately returns
  zero results (normal board churn on narrow slices like
  "NVIDIA software" × "Austin, Texas") sets `exhausted_all=False`
  (corroborate.py:534) → meta `done:false` → the gate
  (board_dump.py:576 `not index_meta.get("done")`) re-runs the ENTIRE
  30-slice × 3-page matrix every invocation, forever. This is PINNED as
  intended (`test_zero_result_slice_is_retryable_not_complete`,
  test_corroborate.py:595-606) — the conservative direction is
  defensible (B5: never certify done on an ambiguous page), but the
  termination/cost consequence was not weighed: the live data got
  `done:true` only because all 30 slices happened to serve ≥1 card.
- Why it matters / how reachable: no wrong data ships (both shapes are
  retry-not-terminal, B5-consistent); the cost is an unbounded re-run
  loop (~90 guest requests per invocation) plus a permanently
  never-done marker once any slice empties — a plausible normal-
  operation state on a churning board.
- Suggested fix: distinguish the two empty shapes the repo ALREADY
  distinguishes on the legacy path — `linkedin_guest.fetch`
  (linkedin_guest.py:240-241) treats `not html.strip()` (empty BODY) as
  genuine exhaustion and only a non-empty-HTML-with-0-cards page as
  ambiguous. Mirror that in `_paginate_query`: empty body →
  `exhausted=True` (or at least at a resume boundary / offset-0 of a
  fresh query); non-empty 0-card HTML → keep `blocked_empty`. Add pins
  for both.

### [P3] `clean_html`'s new unescape made the three pre-existing compensating call sites DOUBLE-unescape (idempotent for realistic input, corrupting for pathological double-escaped raw text)
- File:line evidence: base.py:101 now unescapes inside `clean_html`;
  the compensating sites were not removed: `linkedin_guest.py:102`
  (`job_key`: `unescape(clean_html(value))`), `workday.py:288`
  (`clean_html(html_mod.unescape(...))`), `greenhouse.py:191`
  (`clean_html(html_mod.unescape(content))`). For single-escaped raw
  input the second unescape is a no-op (`"R&amp;D"` → `"R&D"` →
  `"R&D"`), so live behavior is unchanged (job_key joins included);
  but raw double-escaped text (`"R&amp;amp;D"`, the true display text
  being `R&amp;D`) now decodes twice → `"R&D"` — wrong, and on the
  job_key path a join-key mutation. Latent/pathological only.
- Suggested fix: drop the now-redundant unescape at the three sites (or
  keep exactly one); add a double-escaped fixture to the clean_html
  test documenting the single-unescape contract.

### [P3] Residuals of the fix wave left open (known-class, unchanged, for the record)
- gha_board_watch.py:956 — the `(new_rows + backlog_rows)[:DETAILS_MAX*2]`
  slice survives the fix commit with mangled inline spacing
  (`...[:DETAILS_MAX * 2]         if backlog_rows else new_rows` on one
  line) and is still the misnamed corroborate-input cap D2 P3 filed
  (it never bounded enrichment; the boundary is still unpinned).
- D3 P3 (mid-run index exc silently swallowed; watch discards
  `exhausted` wholesale) is still open: `gha_board_watch.py:357`
  `cards, _, _ = provider.index_cards(...)`; `index_cards`
  (corroborate.py:485) drops the mid-run exc value. With the new
  blocked_empty semantics a mid-run soft wall now yields partial cards
  + `exhausted=False` + silence; the watch's fallback partially
  compensates (verified: early-exit paths fall through to the fallback,
  :370-374).
- D2 P3 (cross-call card double-serve between the main corroborate
  call and the lag pass — per-call `served_cards`, no cross-call
  memory) is still open: `served_cards` dies at :466; the lag pass
  (:1035) matches a fresh pool with only req-level dedup (:1032-1033).

## Verdict
P0×0 · P1×0 · P2×3 · P3×2 (+3 open residuals logged) — **all six
dispatched verification points CONFIRMED FIXED at the mechanism level**
with meaningful test pins (208/208 green in the four targeted files);
the three new P2s are (1) a dead production dimension the pin test
masks (watch location targeting), (2) the un-implemented data heal for
the 25 rows the D2 P1 fix was meant to rescue, and (3) a never-done
livelock class inside the new blocked_empty doctrine.

## Per-point verification detail (dispatch → verdict)
1. **gha_board_watch.py — VERIFIED.** backlog_rows from `current[rid]`
   (:948-949; predicate guarantees `rid in current`); enrich fetches the
   real `externalPath`/`url` (:232-234) — pinned end-to-end with REAL
   enrich_new + detail seam mocked (test_board_watch.py:900-933 crash
   survivor asserts `calls == ["/job/JR1"]`, `rec["url"] ==
   "https://x/JR1"`; :935-967 error-retry variant). first_seen:
   enrich_new :228-229 (`prev.get("first_seen") or today`) + run_watch
   :962-965 seeds state first_seen for feed-absent reqIds — both pinned
   (:930 state 2026-09-12; :967 prior-record date). C5 fallback: pause
   after EVERY executed search (:409-416, budget decremented first;
   pre-loop skips consume nothing — pinned test_board_watch.py:1066-1090,
   3 sleeps == 3 ts_calls, JR4 empty-title never searched); hits
   iteration jr==rid-first-else-first-unserved-jr-less (:432-460, jrless
   held only while `rid not in out`, post-loop re-check prevents double
   serve — pinned :1017-1032 hits[1] reached, :1034-1050 composite
   hold+sibling); foreign-reqId mirrors the window's jr∈input
   (:453 ↔ :301, both `jr in input_rids and jr not in out`, else serve
   nobody — pinned :1052-1064); served check hoisted BEFORE
   fetch_signals (:433 vs :436 — pinned via `fetch_calls == [["7"],
   ["8"]]`, card 7 fetched exactly once); provenance stamp
   `_fallback_serve` :318-325 `match_method="titleSearchFallback"`,
   window deliberately unstamped — pinned :1092-1109. Budget-cell pin:
   TestTitleSearchBudgetWiring (test_board_watch.py:1112-1150) runs REAL
   run_watch with a recording corroborate_new and asserts the MAIN call
   gets `[TITLE_SEARCH_MAX]` (:1147) and the LAG call gets `None`
   (:1150) with both calls' row shapes — deleting the kwarg at
   gha_board_watch.py:971 fails it; meaningful (complements the
   corroborate_new-level cell-bound pin, test_s9_titlesearch.py:688-694).
2. **linkedin_guest._parse_num_applicants — VERIFIED.** :124-125:
   caption scope EXCLUSIVE when `_APPLICANTS_CAPTION_RE` (:42-43)
   matches, whole-HTML otherwise; an unparsable caption is final (no
   prose fallback). Pinned incl. the exact D3 repro (caption 37 + "over
   500" prose → (37, "37 applicants")), both live bucket forms through
   the anchor, unparsable-caption-final, and the no-caption legacy scan
   (test_sources.py:428-460).
3. **corroborate._paginate_query — VERIFIED.** Empty-200 (0 parsed
   cards) ⇒ `CorroborationBlocked('blocked_empty')` with
   `exhausted=False` (:379-388) — retryable, never done; short-page-
   with-cards ⇒ `exhausted=True` (:397-402) — genuine tail; pinned
   (test_corroborate.py:185-217 inversion pin, :219-227 page-0 raise,
   :229-243 short-tail-even-at-cap, :546-560 + :595-606 partitioned
   flavors). Watch call path: page-0 raise caught at
   gha_board_watch.py:361-363 → stderr + `return {}` (no partial
   writes; pinned test_board_watch.py:451-457); 0-cards-without-raise
   and no-window-match both FALL THROUGH to the fallback (:370-374,
   :281-284). NEW livelock caveat: finding 3 above.
4. **workday — VERIFIED.** `fetch()` steps `offset += len(postings)`
   (workday.py:449, adaptive B2; empty-page break :455-456; pinned
   test_sources_workday.py:164-178 — short 15-card page then offsets
   [0, 20, 35], nothing skipped). `detail_payload` returns None on
   200-without-jobPostingInfo (workday.py:229-233, absent/empty/
   non-dict/transport all → None; pinned :269-301 incl. the empty-
   `jobPostingInfo:{}` zombie shape); BOTH callers translate None into
   their error path: board_dump.py:490-515 (`error:
   "detail_unreachable"` + attempts++ → 3-strike applies) and the
   watch's enrich_new :243-248 (attempts accumulate via prev record).
5. **base.clean_html — VERIFIED.** :101 `unescape(re.sub(r"<[^>]+>",
   "", value)).strip()` — strip BEFORE unescape; the order is pinned by
   the resurrection guard test (`&lt;b&gt;bold&lt;/b&gt;` → `<b>bold</b>`,
   test_sources.py:77) plus the entity fixtures (:66-74). New P3:
   double-unescape at the 3 compensating sites (finding 4 above).
6. **li_location — VERIFIED.** corroborate.py:226-231: "US, CA, Remote"
   → parts[1]="CA" ∈ _US_STATES ∧ parts[2].lower()=="remote" →
   "Remote"; pinned (test_s9_titlesearch.py:852-859 incl. TX variant
   and non-remote 3-part forms). Caveat: dead on the watch path
   (finding 1) — the fix benefits the dump's titlesearch phase only.
7. **New-flaw scan** — 3×P2 + 2×P3 filed above; scanned and found
   nothing else in: `_window_match` (input_rids/policies/1:1 re-checked),
   `_fallback_serve` (stamp lands in the feed via run_watch :972-975),
   fallback budget arithmetic (`n_ts`/summary line counts mid-loop-served
   siblings correctly), `index_cards`/`index_cards_partitioned` caps and
   first-slice raise symmetry, `search_title` known_ids vs served_cards
   (the watch's served-check achieves the sibling guard the dump gets
   from known_ids refresh — no double-fetch, no double-serve), enrich_new
   success-path record shape (error/attempts keys absent → not
   recoverable → correct), lag-pass update records (first_seen
   untouched), workday fetch loop termination (total/pages/empty-page
   bounds all present).

## What I checked and found CLEAN
- **Backlog-recovery mechanism end-to-end**: current-row shape, real
  externalPath, needs_enrich clearing, error-record handoff into the
  retry predicate — the D2 P1 seam is now pinned by tests that run REAL
  enrich_new (the old mock-tolerant seam is closed).
- **first_seen preservation** both branches (feed-present retry,
  feed-absent crash survivor) + lag-pass updates never touch it.
- **C5 fallback guard stack**: budget cell (main-only), wall-clock
  deadline re-checked per iteration (:395), TITLE_SEARCH_BREAKER=4
  consecutive-block stop (:399-402), TITLE_SEARCH_PAUSE_S=1.5 after
  every executed search, TITLE_SEARCH_MAX=40 fresh per run
  (gha_board_watch.py:113), lag pass passes no cell → can never
  title-search (:381-382; pinned).
- **Window/fallback policy symmetry**: reqId-exact, 1:1 per card,
  foreign-jr∈input-serves-named-req, foreign-jr∉input-serves-nobody —
  identical in both paths, all pinned.
- **`_parse_num_applicants` scope exclusivity** incl. the unparsable-
  caption-is-final semantics (no prose leak) and the whole-HTML
  fallback only when the caption element is absent.
- **Soft-wall doctrine wiring on the watch**: page-0 blocked → clean
  no-op; 0-cards and no-window-match fall through to the fallback
  (early-exit regression D1 would have caught is pinned).
- **workday fetch()** adaptive stepping, wrap-around guard
  (`offset >= total`), `_MAX_PAGES` bound, near-end total=0 tolerance —
  all pinned; `detail_payload`'s None contract consistently consumed by
  all four callers (board_dump details, watch enrich, `_detail`/fetch
  legacy path keeps list-level Job, watch R2 refetch stays 'label').
- **clean_html order** (strip → unescape → strip) + the resurrection
  guard pin.
- **Test runs**: 208/208 green across the four dispatched files
  (test_board_watch 81+, test_sources, test_sources_workday,
  test_corroborate), consistent with the wave digest's 1,116 total.
