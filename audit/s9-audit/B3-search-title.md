# search_title provider contract + LinkedIn guest source (S9-B3)

Scope: `corroborate.py` (search_title / predicate API / get_provider /
index_cards / fetch_signals / CorroborationBlocked), `sources/linkedin_guest.py`
(guest client, job_key C4, _parse_search_results), both callers
(`board_dump.phase_title_search`, `gha_board_watch.corroborate_new` C5),
`test_s9_titlesearch.py`, plus an offline live-data re-audit of all 490
hit_new rows (505 hit cards) with corroborate's own predicates.

## Findings

### [P1] Entity-blind verbatim predicate: search_title (and the C3 multiset key) reject cards whose titles carry HTML entities (`&amp;`), while job_key unescapes and joins them
- File:line evidence: `ingest/jobsearch/sources/linkedin_guest.py:61-63`
  (`_extract` → `clean_html` strips tags, NEVER `unescape`s → card titles
  stored raw; 10 live li_index cards carry `&amp;`, e.g. 4464138724
  "Principal EDA R&amp;D Engineer"); `ingest/jobsearch/corroborate.py:127-147`
  (`title_tokens`/`_seniority_set`/`token_multiset_key` tokenize the raw
  string → `&amp;` yields a spurious `amp` token → F1 = 6/7 = 0.857 …
  12/13 = 0.923 < 0.95 → rejected). Contrast: `linkedin_guest.py:96` —
  `job_key` calls `unescape()` and is entity-SAFE.
- Live proof, three independent cuts (all recomputed offline with the
  shipped predicates):
  1. GT recheck on the 695 reqId-joined pairs: `verbatim_match` fails on
     exactly 3; **2 of the 3 are pure entity leaks** (JR2019332, JR2010623 —
     both pass after `unescape(card_title)`; the 3rd is a genuine
     reqId-override title divergence). The design's "F1=1.0 for 99%" residue
     IS this bug; C4 fixed the whitespace member of the residue but not the
     entity member (2 of 3).
  2. Probe line JR2013687 ("Senior Software R&D Engineer, VLSI Physical
     Design"): `page_cards=10, nvidia_cards=2, hits=0` — its `&amp;`-titled
     job_key-twin card (4395478290, already in-index) was demonstrably ON the
     served page and the predicate rejected it. Production `search_title`
     uses the same tokenizer → identical rejection.
  3. All 12 `&`-titled board reqs: `verbatim-cards=0` in the whole 1,465-card
     index; 7 nevertheless matched via the title tier (job_key unescapes).
- Why it matters / reachability: every `&`-titled req whose card is NOT
  already in the index gets a **terminal no_card** from titlesearch despite a
  page-1 verbatim card, and the C3 multiset tier cannot backstop (same
  blindness). The watch C5 fallback is equally blind for new postings outside
  the daily window (the window path's job_key is the only entity-safe
  matcher). 12/1,406 live reqs (0.85%) carry `&`; NVIDIA uses "R&D" routinely.
  Zero wrong CSV rows TODAY (the 7 matchable `&`-reqs were saved by list-era
  job_key joins; JR2013687's no_match is over-determined by sibling
  contention) — otherwise this would be P0.
- Suggested fix: `html.unescape` at the head of `title_tokens`,
  `_seniority_set` and `token_multiset_key` (the canonical predicate API —
  leaves stored li_index/signals data untouched, matches job_key's existing
  behavior). Regression tests: `verbatim_match("…R&D…", "…R&amp;D…")` is True;
  `token_multiset_key` equality for the same pair; a search_title page test
  with an `&amp;` card.

### [P2] Watch C5 fallback: TITLE_SEARCH_PAUSE_S is skipped on every non-assigned iteration — no-hit searches (the common case) run back-to-back with zero politeness
- File:line evidence: `scripts/gha_board_watch.py:386-415` — five `continue`
  paths (exc at 388, no hits at 391, fetch_signals failure at 398, blocked
  signal / already-served card at 401, foreign-reqId at 410) all skip the
  `time.sleep(corroborate.TITLE_SEARCH_PAUSE_S)` at 415; the sleep executes
  only after a jr-empty card assignment. Live run #4: "+4 matches from 13
  searches" → ≤4 pauses for 13 requests.
- Why it matters: contradicts the design's risk-table mitigation ("1.5 s
  politeness") for exactly the wall-risk the pause exists to manage; a no-hit
  streak can fire up to TITLE_SEARCH_MAX (40) guest searches bounded only by
  request latency. `board_dump.phase_title_search` sleeps after EVERY probe
  (board_dump.py:681) — only the watch deviates.
- Suggested fix: move the sleep to the top of the loop body (or immediately
  after every `provider.search_title` call), mirroring phase_title_search;
  pin with a test that counts sleeps == searches.

### [P2] no_card conflates "no verbatim card exists" with "verbatim card exists but lost 1:1 contention" — the production phase can never emit hit_indexed (dead status)
- File:line evidence: `corroborate.py:376-377` (search_title drops known_ids
  hits BEFORE returning) → `board_dump.py:670-674` writes only hit_new /
  no_card; `hit_indexed` exists in `_TS_TERMINAL` (board_dump.py:542) but all
  12 live hit_indexed lines came from the port script
  (`ingest/scripts/s9_port_probe.py`, probe semantics with
  `already_indexed` flags — `s9_title_probe.py:106-110`).
- Live scan (offline, shipped predicates): **22 of 288 no_card reqs have an
  in-index verbatim card today; all 22 cards are key-matching and consumed by
  a sibling req (0 unconsumed, 0 key-fails)** — pure 1:1 contention. The
  in-batch sibling case is even test-pinned as no_card
  (test_sibling_double_append_prevented asserts `["hit_new","no_card"]`).
- Why it matters: 7.6% of no_card state lines answer a different question
  than the label claims ("checked, nothing exists"). The CSV self-heals
  (finish re-joins; a departed sibling frees the card), so no wrong CSV data
  — misleading state/audit surface only. Cross-ref A4's P2 (11/12
  hit_indexed ship no_match) and A2's cross-tier P0.
- Suggested fix: have search_title return in-index verbatim hits flagged
  (e.g. `known_hit=True`) so the phase can emit hit_indexed, or re-scan
  known cards in the phase before writing no_card; keep both terminal.

### [P2] search_title's URL contract is unpinned by tests, and "relevance sort" is only the server default
- File:line evidence: `corroborate.py:359-361` — the URL sets keywords /
  location / start=0 and NO `sortBy` (relevance = the endpoint's default;
  `_paginate_query` at 319-321 and `linkedin_guest.fetch` at 183-189 both
  explicitly set `sortBy=DD`). The probe (`s9_title_probe.py:85`) used the
  identical URL, so the 62.5% hit-rate evidence is consistent — but the
  contract rests on an undocumented server default. Tests:
  `test_s9_titlesearch.py:182-195` — the `_page` fake ignores the url
  entirely; no test asserts the param set, the absence of sortBy/f_TPR/f_WT,
  or that exactly ONE fetch happens. Contrast: the partitioned-index path IS
  url-pinned (test_corroborate.py:373-390 parses the query string).
- Why it matters: a regression adding `sortBy=DD`, `f_TPR` (fetch() carries
  it), or a second page would pass the entire suite and silently change
  recall/precision of the engagement-gap closer.
- Suggested fix: capture the URL in the fake fetch_text; assert
  `keywords == exact req title`, `location` passed through, `start=0`, no
  `sortBy`/`f_TPR`/`f_WT`, and fetch call count == 1.

### [P2] company-namespace asymmetry: search_title accepts "NVIDIA AI" cards that no title join can ever use
- File:line evidence: `corroborate.py:378` accepts `_company_variants`
  ("nvidia", "nvidia ai"), but the join keys compare the CARD's company
  against the req-side PARAM company: `corroborate.py:594 vs 603` (job_key
  tier) and `641 vs 646` (multiset tier); the watch's `_window_match`
  (`gha_board_watch.py:266 vs 271`) has the same asymmetry. `job_key("T",
  "NVIDIA AI") = "t||nvidia ai" ≠ "t||nvidia"` — a variant-company card is
  unjoinable by BOTH title tiers.
- Live data: 97/1,465 cards carry company "NVIDIA AI" (6 appended by
  titleSearch). All 6 titleSearch hits carried their prober's reqId → joined
  via the reqId tier (lucky, not designed). 2 list-era NVIDIA-AI cards
  without an embedded reqId are permanently unserved; 80/97 serve via reqId.
- Why it matters: a hit card with company "NVIDIA AI" and no embedded reqId
  produces hit_new (terminal) + append + signal fetch, then can never join →
  req ships no_match despite "hit". Latent today (0 live casualties among
  titleSearch hits), reachable in normal operation.
- Suggested fix: either restrict search_title's acceptance to the join's
  namespace (drop variants), or canonicalize company variants in job_key /
  token_multiset_key so the join can use what the provider accepts.

### [P3] Circuit breaker counts ALL exception values, not just blocked/blocked_empty (design-letter deviation); 429 classifies as "error"
- `board_dump.py:639-647` and `gha_board_watch.py:386-388`: any non-None exc
  increments `consecutive_blocked` (the probe script,
  s9_title_probe.py:111-123, counted only 'blocked' and RESET on error —
  production is stricter). The status string-match also sends HTTP 429 to
  "error" not "blocked" (only "403"/"blocked" match). Both statuses are
  equally retryable and equally counted by the breaker, so there is no state
  effect — doc-vs-code drift only. Design C1 says "consecutive
  blocked/blocked_empty".

### [P3] board_dump phase lacks the empty-title guard the watch has
- `gha_board_watch.py:379-380` skips empty titles; `board_dump.py:631` does
  not — an empty-title req would burn a request and take a terminal no_card
  (vacuous verbatim: empty req tokens → False). 0 live rows (0/1,406 list
  rows have empty titles). Latent only.

### [P3] No in-page id-dedup in search_title or the phase append loop
- `corroborate.py:374-382` checks only the CALLER's known_ids; a page
  showing the same urn twice would put the card twice into `hits`, and
  `board_dump.py:664-668` writes before/after `known_ids.add` without a
  pre-check within one hits list → double append. 0 live occurrences
  (1,465/1,465 unique ids). Latent; sibling (cross-request) dedup IS pinned
  by test.

### [P3] Roman-numeral stopwording makes "Engineer II" verbatim-match "Engineer III"
- `corroborate.py:115-119`: "ii"/"iii"/"iv" are TOKEN_STOPWORDS and absent
  from SENIORITY_TOKENS → both titles reduce to {engineer}, F1=1.0,
  seniority sets equal → verbatim True. Zero live exposure (0 board titles
  carry II/III/IV; 0 cross-numeral pairs in index/state). Latent precision
  hazard of the GT-calibrated stopword choice; worth a documenting test or
  moving numerals into the seniority set.

### [P3] Design test-plan item "job_key whitespace regression (incl. ingestion dedup pin)" is half-done
- test_s9_titlesearch.py:168-177 pins job_key collapse (2 tests) but no
  `fetch()`-level test pins that whitespace variants now dedup at ingestion
  (the disclosed C4 side effect). test_sources.py:316-322 pins only the
  pre-existing dash/paren normalizations.

### [P3] Watch fallback breaker is blind to detail-fetch blocks
- `gha_board_watch.py:395-401`: a blocked `fetch_signals` (s=None →
  continue) never increments `consecutive_blocked` (reset at 389 because the
  SEARCH succeeded) — a wall serving search pages but blocking detail pages
  burns the full budget (bounded by TITLE_SEARCH_MAX=40 + deadline) without
  tripping the breaker.

## Verdict
P0×0 · P1×1 · P2×4 · P3×6 — the search_title contract is faithfully
implemented against the design (one page, exceptions-as-values,
blocked-empty vs no_card distinction, known_ids, location plumbing all
verified clean on code AND all 490 live hit rows), with one substantive
predicate defect: the tokenizer is entity-blind while the join key is not,
which the design's own GT calibration had already surfaced as 2 of its 3
non-verbatim pairs. No wrong card was appended (505/505 pass the predicate
today); no shipped CSV row is wrong due to this scope.

## What I checked and found CLEAN
- **(a) One page, relevance sort**: search_title makes exactly ONE
  fetch_text call, no loop, start=0 (corroborate.py:359-371); sortBy omitted
  = server-default relevance, identical to the probe URL that produced the
  62.5% evidence (finding above re: pinning).
- **(b) Verbatim filter before return**: single append site after all three
  filters (known_ids → company variants → verbatim_match,
  corroborate.py:374-382) — structurally cannot return a non-verbatim card;
  empty title/company degrade to exclusion, never vacuous acceptance.
  Adversarial live recheck: 505/505 hit cards re-pass verbatim_match today →
  **0 P0-class wrong-card appends**.
- **(c) known_ids exclusion**: verified in provider + in-batch refresh in
  the phase (board_dump.py:668) + cross-request sibling test pinned; the
  watch guards double-serve via served_cards.
- **(d) Exceptions as values**: the ONLY raising seam is fetch_text, wrapped
  in `except Exception` (corroborate.py:362-365) — HTTP 403/429/5xx, timeouts
  and connection errors all return as values; no JSON parsing exists in the
  path (fetch_text returns r.text, a str, never None);
  _parse_search_results/clean_html/verbatim_match are total functions on
  str; KeyboardInterrupt (BaseException) correctly propagates. Live state:
  0 blocked/error/aborted lines in 790 probes.
- **(e) Empty-page vs zero-hit distinction**: 0 parsed cards (empty string
  OR valid-HTML-no-cards — _parse_search_results returns [] for both) ⇒
  CorroborationBlocked("blocked_empty…") retryable; cards-but-no-verbatim ⇒
  ([], None) ⇒ terminal no_card. Both pinned by tests
  (test_empty_page_is_blocked_empty, test_no_card_is_terminal_no_match).
  Empirical: all 770 probe pages served exactly 10 cards (min=med=max);
  86 no_card pages had 0 NVIDIA cards, 191 had NVIDIA cards failing the
  predicate — the distinction held on every live page and blocked_empty
  never fired (0 walls in 790 requests).
- **(f) Location plumbing**: li_location normalization happens in BOTH
  callers BEFORE the request (board_dump.py:632-638, watch:381-383);
  search_title defaults empty → "United States". All 790/790 state lines'
  query_location == li_location(primaryLocation). DC mapped; "US, WI,
  Remote" → "Remote, Wisconsin" works (9/9 remote-state hits same-state).
- **(g) Company param**: default "NVIDIA" (argparse board_dump.py:1203,
  watch config) — a client-side FILTER on returned cards (variants), never a
  query-scoping hint; keywords = the exact req title only. Consistent with
  the design's "Returns NVIDIA-company cards…" (asymmetry filed above).
- **Guest client robustness**: URL built via urlencode (proper escaping);
  card markers = data-entity-urn + class-anchored title/company/location
  regexes — parse brittleness degrades to 0 cards = blocked_empty
  (retryable, safe direction), never to a wrong card; missing company/title
  exclude the card (safe direction). B2 stepping (offset += cards received)
  intact in _paginate_query/fetch.
- **C4 job_key whitespace collapse**: `re.sub(r"\s+", " ", …)` applies to
  BOTH title and company (the loop at linkedin_guest.py:94-101), placed
  before suffix-stripping (order-insensitive — verified both orders give
  identical keys on dash/paren variants); li_index append dedup in the dump
  path is ID-based (no uncollapsed-key evasion possible); the fetch()
  ingestion dedup uses the same collapsed job_key; the port's company=None
  trap is fixed (0 empty companies in 1,465 cards; port defaults to
  "NVIDIA").
- **Live spot audit (all 490 hit_new rows, 505 cards — task asked ≥15)**:
  505/505 verbatim vs the req title; 505/505 present in li_index as
  source=titleSearch (append integrity); 51 sibling collapses in state
  consistent with A4's 49 unique cards; location consistency 505/505 (480
  direct city/state token overlap, 9 remote-state same-state, 16
  country-level neutral queries) — **0 true location mismatches**.
- **Predicate coherence search_title ↔ join (live)**: 0 hit_new cards fail
  job_key AND multiset AND reqId join for their prober (every appended card
  joined its req); among the 22 in-index-verbatim no_card reqs, 0 key-fails
  (all pure 1:1 contention) — the F1↔multiset coherence the design claimed
  holds on live data except for the entity case (P1 above).
- **Caller error paths**: board_dump — blocked/blocked_empty/error all
  non-terminal → retried (state resume terminal-only, pinned); meta
  recompute uses terminal-only statuses; `done=false` with unprobed reqs;
  finish gate maps unprobed → not_checked; corrupt meta JSON → ts_done=False
  (safe direction); corrupt state lines tolerated (_load_jsonl); breaker
  writes the aborted line then stops; abort forces done=false (belt and
  braces). Watch — exceptions-as-values → continue (stateless run, nothing
  to poison); budget decremented only on consumed searches; breaker +
  wall-clock deadline checked before each search; lag pass excluded via the
  budget cell (None ⇒ no search — pinned); early-exit paths (0 index cards /
  no window matches) fall THROUGH to the fallback as designed; foreign-reqId
  cards serve nobody (pinned, and matches the dump's reqId-override policy).
- **Provider plumbing**: get_provider ValueError only for unknown names
  (argparse choices prevent it at the CLI); cfg=None → real Config (the
  db134f3 regression fix holds); fetch_signals' no-raise contract, per-record
  fetched_at, on_record isolation and internal 3-strike breaker unchanged
  and consistent with prior rounds' pins.
- **Tests**: test_s9_titlesearch.py 39/39 green (re-run this audit);
  constants read at call time (monkeypatchable, and monkeypatched).
- Cross-check vs Wave A: A4's clean-check "search_title contract vs design"
  missed the entity hole (it verified state/index integrity, not the
  tokenizer-vs-parser entity seam) — this round's P1 is the delta; the 115/400
  F1 failures A2 found are the join-side looser-than-predicate direction and
  unrelated to this scope's provider contract.
