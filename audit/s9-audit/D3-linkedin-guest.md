# LinkedIn guest client (linkedin_guest.py) — index_cards / fetch / fetch_signals / pagination / parsing / rate-limit posture (S9-D3)

Independent read-only audit, S9 wave D. Scope: the REST of the LinkedIn
guest client beyond B3's search_title/entity-leak/job_key-asymmetry
findings (read first, not re-derived): `index_cards` + `_paginate_query`
+ `index_cards_partitioned` pagination and failure semantics, `fetch` /
`fetch_detail` / `fetch_signals` detail parsing (req-id, applicants,
posted-time), rate-limit/backoff/breaker posture, parsing robustness,
data cross-check (li_index 1,465 / signals 1,465 / CSV v2.3), security
hygiene, test pinning. Scratch: `/tmp/d3-audit/check{1..7}.py`,
`/tmp/d3-audit/adv.py` (all run against the shipped module + live data;
utf-8-sig). READ-ONLY respected.

## Findings

### [P2] Index paths treat an HTTP-200-empty page as TERMINAL exhaustion — the soft-wall doctrine S9 established for search_title (`blocked_empty`, retryable) was never applied to `index_cards`/`_paginate_query`/`index_cards_partitioned`, so a soft wall mid-index reads as `done=true` and the dump never re-opens the index
- File:line evidence: `ingest/jobsearch/corroborate.py:326-329` —
  `page_cards = _parse_search_results(html); if not page_cards:
  exhausted = True; break`. `index_cards` returns that `exhausted`
  (corroborate.py:405) and `board_dump.py:481-486` writes it straight
  into meta as `"done": exhausted`; the phase gate
  `board_dump.py:448` (`if … and not index_meta.get("done")`) then
  NEVER re-runs the index. Contrast the same signature on the S9 path:
  `search_title` (corroborate.py:366-371) converts 0-parsed-cards to
  `CorroborationBlocked('blocked_empty')` — retryable — because
  `audit/design-s9-titlesearch.md:168` declares "Silent soft wall
  (HTTP-200-empty) | page_cards==0 ⇒ blocked_empty (retryable), never
  terminal". The index path predates that doctrine and treats the
  identical signal as completion. Same landing for the other soft-wall
  shape: a 302→authwall (requests follows redirects → 200 HTML with no
  `data-entity-urn` cards) also parses to 0 cards → exhausted → done.
- Reproduced with the shipped module (`/tmp/d3-audit/check4.py`): page
  0 serves 1 card, page 1 returns "" → `index_cards` returns
  `(cards=1, offset=1, exhausted=True)` → dump meta `done=true`,
  terminal. Partitioned mode has the same hole per-slice
  (corroborate.py:326-329 shared; a walled slice counts as
  "page-cap complete", exhausting `exhausted_all` stays True).
- Why it matters / reachability: if the wall is real, the board's index
  is permanently truncated while meta claims complete — an
  under-coverage state that masquerades as done (the exact B5 confusion
  class, one layer up). Empirically latent TODAY: 0 walls in the whole
  live LinkedIn history (790 title probes + 770 pre-port probes [B3],
  li_index.meta `blocked:false done:true`, signals 0 blocked records),
  and the partitioned design already accepts page-cap ceilings as
  "complete serving" — but the S9 design itself says this signature is
  ambiguous, and only one of the two consumers of it was fixed.
- Suggested fix: in `_paginate_query`, distinguish "empty body at
  offset 0 of a query" (plausible exhaustion) from "empty body after ≥1
  served page" — or mirror search_title: return a
  `CorroborationBlocked('blocked_empty')`-style exc for 200-empty and
  let `index_cards` convert "nothing gained at all" to blocked /
  mid-run to `exhausted=False` (re-run). Pin with a test: page 1
  returns "" after page 0 served cards ⇒ `exhausted is False` (or
  blocked), never True.

### [P2] Applicant-count parse is unanchored whole-HTML scan with inverted precedence — an exact topcard count ("37 applicants") is OVERRIDDEN by any "over N applicants" / "first N applicants" phrase anywhere later in the page (description prose included), fabricating a wrong count+label
- File:line evidence: `ingest/jobsearch/sources/linkedin_guest.py:104-126`
  — `_parse_num_applicants` runs three independent `re.search`es over
  the ENTIRE raw detail HTML in precedence order: `_APPLICANTS_OVER_RE`
  first (110-113), then the "first N" pattern (116-119), then the
  generic `([\d,]+)\s+applicants?\b` (120-125). None is anchored to the
  applicants caption element even though a stable class exists — the
  repo's own test fixture uses `class="num-applicants__caption"`
  (test_sources.py:394) but the parser ignores it. Verified with the
  shipped module (`/tmp/d3-audit/adv.py`):
  - `'<span class="num-applicants__caption">37 applicants</span> … We
    received over 500 applicants for the last opening'` →
    `(500, 'Over 500 applicants')` — the exact count is discarded.
  - Same topcard + "you will be among the first 10 applicants to be
    considered" in the description → `(10, 'among first 10')`.
  - Positive: JSON `"numApplicants":122` in an earlier `<script>` does
    NOT collide with the caption (no digit-adjacency) → (37) correct;
    leftmost generic match wins when only counts compete.
- Live damage: ZERO — all 1,465 signals re-checked: label↔num 0
  inconsistencies; the only bucket forms ever observed are the two
  canonical topcard phrasings ("among first 25" ×565, "Over 200
  applicants" ×108; numApplicants min 25 / max 200; 0 sub-25). The
  misfire needs description prose containing "over/first N applicants"
  — rare but a recruiter-boilerplate class ("We received over 1,000
  applicants for our last opening").
- Why it matters: numApplicants is the flagship corroboration signal (a
  CSV column); this mechanism ships a fabricated number while LOOKING
  bucket-censored ("Over 500 applicants" label ⇒ the S8-E1 censored
  doctrine would even bless it as a cap observation). Latent → P2, not
  P1 (never fired on live data).
- Suggested fix: anchor the scan to the caption node first (e.g.
  `num-applicants__caption[^>]*>([^<]+)<` → run the three patterns on
  the captured text), falling back to the whole-HTML scan only if the
  class is absent; pin with a topcard+description-prose test asserting
  the caption wins.

### [P3] Mid-run index transport errors are silently swallowed — no log, no status; the watch additionally discards the `exhausted` flag wholesale
- File:line evidence: `corroborate.py:322-325` returns the exc;
  `index_cards` (corroborate.py:401-405) raises ONLY on the
  page-0-nothing-gained case and otherwise DROPS the exc (returns
  partial cards, `exhausted=False`). `board_dump.py:474-489` resumes
  from `next_offset` (safe direction, meta done=False) but prints
  nothing about the failure. `gha_board_watch.py:336-339` —
  `cards, _, _ = provider.index_cards(...)` discards BOTH the exc and
  `exhausted`: a 429 at page 3 yields a 30-card window
  indistinguishable from a complete one (only the "0 cards" case
  prints). Also note the no-gain-blocked boundary is narrower than it
  looks: page 0 serving 10 cards that ALL fail the company filter +
  page-1 429 → `([], offset=10, False)` → no raise, watch prints
  "returned 0 cards". Verified end-to-end (`/tmp/d3-audit/check4.py`).
  The dump's resume is correct; the gap is silence + watch-side
  B5-blindness for one stateless run (fallback partially compensates).
  Pre-existing note "mid-flow partial return untested"
  (audit/findings-boardv2-code.md item 6) is STILL true — no test pins
  it. Suggested fix: `print(exc)` to stderr on the mid-run path (as
  `linkedin_guest.fetch` does at 202-203/218-219) and have the watch
  consume `exhausted` for a "[watch] partial index" line; add the
  mid-flow test.

### [P3] Req-id extraction edge inventory (adversarial): the anchored pass accepts arbitrary 4–15-char WORDS as req ids; first bare token wins on multiples; lowercase bare tokens missed — all latent (777/777 live extractions well-formed JR#######)
- File:line evidence: `linkedin_guest.py:38-40` —
  `_REQ_ID_RE = r"Job Requisition ID[\s:]*([A-Z0-9-]{4,15})(?![A-Z0-9-])"`
  with `re.IGNORECASE`: the class `[A-Z0-9-]` under IGNORECASE also
  matches lowercase letters. Verified (`/tmp/d3-audit/adv.py`):
  "Job Requisition ID: none" → `"none"`; "…ID Number is below" →
  `"Number"`; "…ID: undisclosed" → `"undisclosed"`; truncated
  "…ID JR20" → `"JR20"` (4-char minimum). These become garbage
  `job_req_id` values in signals — join-safe (garbage never matches a
  real reqId set, `corroborate.py:544-545`) but dirty data for any
  other company onboarded onto this generic client. 0 live occurrences
  (all 777 non-empty ids match `^JR\d{7,8}$`; 688 empty).
  Other verified edges, for the record: (a) anchored-wins-over-earlier-
  bare is real and test-pinned (test_sources.py:436-442); (b) MULTIPLE
  bare JR tokens → the FIRST occurrence wins — "works with JR2021111
  team; your req is JR2022222" → JR2021111 (wrong-one risk if a
  description references a sibling requisition first; no live evidence
  — GT calibration: reqId-joined pairs 99% verbatim); (c) entity-
  encoded / HTML-comment JR ids DO match (`&lt;!-- JR2023999 --&gt;` →
  JR2023999) because `_parse_req_id` correctly runs on RAW html
  (151-164, docstring explains the `<br>`-concatenation trap) —
  benign-to-positive; (d) lowercase "jr2023999" → "" (bare RE is
  case-sensitive — NVIDIA shape is uppercase; fine); (e) an HTML tag
  between label and id ("Job Requisition ID<br>JR2023808") defeats the
  ANCHORED pass but the bare pass recovers NVIDIA-shaped ids.
- Suggested fix: tighten the anchored capture to something like
  `\b[A-Z]?\d{4,}\b`-ish per company, or at minimum require ≥1 digit in
  the captured token (`(?=[^\s]*\d)`); add negative pins for
  "none"/"Number"/truncated forms.

### [P3] `applicantCensored` is a fetch-time-only field — 752/1,465 live signal records (all fetched 2026-09-10, pre-S8-E1) lack the key entirely, 356 of them bucket-censored; a naive "project the stored flag" fix for the Wave-A CSV gap would silently under-report censoring
- File:line evidence: the flag is written only inside `fetch_signals`
  (`corroborate.py:506-507`); matched records are terminal for re-fetch
  (`board_dump.py:499-501` done_ids), so records fetched before the
  S8-E1 upgrade (commit 3a5e19d) can never acquire it. Measured on live
  signals.jsonl: 752 records (fetched 2026-09-10T01:51→03:10) have NO
  `applicantCensored` key; 713 records (2026-09-13→09-15) have it.
  Among the 752, 356 carry bucket labels ("among first 25"/"Over 200")
  — 356/673 = 53% of all bucketed observations are unflagged in the
  stored data. `_applicant_censored` (corroborate.py:265-277) is a pure
  function of (num, label), so the flag is exactly recomputable —
  which is what any CSV projection MUST do (recompute), not read.
  Cross-ref Wave A's open P2 "applicantCensored not projected to CSV"
  and A1's 466/1,095 bucketed-as-exact rows (my re-count: 466 matched
  rows carry "among first 25" ×362 + "Over 200 applicants" ×104 labels;
  plus 12 rows at exactly "25 applicants" that the num-in-(25,200) rule
  would conservatively flag). Note the CSV DOES ship `applicantLabel`
  alongside the int, so the raw material survives to the product.
- Suggested fix: when projecting censoring to the CSV, derive via
  `_applicant_censored(num, label)` (or the label prefix) rather than
  the stored field; optionally backfill the key in signals.jsonl once.

### [P3] Legacy `fetch()` (still registered in the search aggregator REGISTRY) fetches detail pages with ZERO politeness pause between them, and its work-mode regex false-positives on negations
- File:line evidence: `linkedin_guest.py:244-255` — the detail loop
  calls `fetch_detail` per card with no `time.sleep` anywhere (contrast
  `_PAGE_PAUSE_S` between search pages at 241-242, corroborate's
  `_DETAIL_PAUSE_S` per record at corroborate.py:521). `fetch` is a
  production path via `sources/__init__.py` REGISTRY
  ("LinkedIn Guest", linkedin_guest.fetch) — a search run with
  details enabled fires N detail requests back-to-back (bounded only
  by num_results ≤ 100). Also `linkedin_guest.py:153` —
  `\b(Remote|Hybrid|On-site)\b` on the whole cleaned text: "This is
  not a remote role" → work_mode="Remote" → `Job.remote=True`
  (fetch-only field; corroborate never reads work_mode). Both
  legacy-path-only (the board pipeline uses `fetch_signals`, which
  pauses 1.0 s per record); no live damage surface. Suggested fix:
  sleep `_PAGE_PAUSE_S` between detail fetches in `fetch()`; anchor
  work-mode to the workplace-type badge or accept as legacy.

### [P3] `fetch_signals`' no-raise contract breaks on a malformed card dict — a missing key escapes the exception net via `_blocked_record`
- File:line evidence: `corroborate.py:483-487` — `fetch_detail(
  card["id"], …)` is inside `try/except Exception`, so a `KeyError` on
  `"id"` is caught; but the handler immediately calls
  `_blocked_record(card, …)` (corroborate.py:224-231) which itself
  indexes `card["url"]`, `card["title"]`, `card["company"]`,
  `card["location"]` OUTSIDE any try — a well-formed-JSON li_index line
  missing one of those keys crashes the phase, violating the
  "EXACTLY one record per input card; NEVER raises mid-batch" contract
  (corroborate.py:463-465). Latent: live cards are uniform (two key
  shapes only, both complete — verified on all 1,465; `_card` test
  factory always complete). Suggested fix: `card.get(...)` in
  `_blocked_record` (and in the matched-record build at 496-500).

### [P3] Politeness/sleep hygiene: trailing sleeps after the LAST page/record (pinned as current behavior), and offset-resume × sortBy=DD drift can skip cards between runs
- Evidence (verified, `/tmp/d3-audit/check4.py`): `_paginate_query`
  sleeps `_INDEX_PAUSE_S` at the END of every loop iteration with no
  `page+1 < max_pages` guard (corroborate.py:340) — 3 pages → 3 sleeps
  (2 needed); `fetch_signals` sleeps `detail_pause_s` after the last
  record and for every circuit_open record (corroborate.py:521). The
  partitioned slice-pause test pins the current shape
  (test_corroborate.py:480-498). Wasted time only (~1 s/query, ~30 s
  per partitioned run, 1 s/batch) — extra politeness, wrong
  bookkeeping. `linkedin_guest.fetch` DOES guard (241-242).
  Second, minor: single-mode index resume (`start_offset` persisted,
  board_dump.py:466) combined with `sortBy=DD` means the sort order can
  shift between runs (new postings insert at top) — id-dedup prevents
  duplicates but shifted windows can SKIP a card permanently. Latent
  (live mode is partitioned = offset-0 + id-union; the watch is
  stateless). No fix required beyond awareness; a `f_TPR`-bounded
  window or cursor would remove the drift class.

### [P3] Test-gap inventory for this client's parse paths (what silently survives a LinkedIn HTML change)
- Unpinned (would pass the suite while behavior changes):
  (1) the applicants-precedence order and caption anchoring — no test
  with multiple count phrases (the P2 above would survive any fixture
  tweak); (2) the req-id IGNORECASE word-capture (no "none"/"Number"
  negative pins — the existing negatives cover only digit-count and
  glue, test_sources.py:431-433); (3) `_parse_search_results`
  brittleness markers themselves are only tested via a SYNTHETIC
  fixture (`_li_page_html`, test_sources.py:281-301) — a LinkedIn
  class rename (`base-search-card__title` → anything) degrades to
  0 cards = `blocked_empty` on the titlesearch path (safe, retryable)
  but to `exhausted=True` on the index path (the P2 above) and to
  "0 jobs" on the legacy search path, all silently; (4) `fetch()`
  mid-page HTTPError degrade (198-204) has no test (only page-0
  translations, test_sources.py:532-559, and empty-body truncation,
  498-519); (5) `index_cards` mid-flow partial return — STILL untested
  (flagged in findings-boardv2-code.md item 6 pre-S9, unchanged).
  Pinned and solid: B2 card-received stepping (fetch + index + slices,
  4 tests), max_cards bound, page-0 blocked raise, company-variant
  filter, slice union dedup + slice pauses, 3-strike breaker +
  circuit_open + one-in-one-out + blocked-record field set +
  fetched_at + on_record, num-applicants 7 variants incl. comma +
  first-to-apply, req-id anchored + bare (6/9-digit/glued negatives) +
  anchored-wins, fetch_detail end-to-end signals, closed-skip,
  HTTPError 403/429/500/conn translations, TestApplicantCensored 8
  cases. Suggested fix: add the missing pins alongside the two P2
  fixes.

## Verdict
P0×0 · P1×0 · P2×2 · P3×7 — the guest client's core mechanics are sound
and empirically clean (B2 pagination exact, parsing degrades in the
safe direction, zero parse inconsistencies across 1,465 cards + 1,465
signals, zero walls in the entire live request history), with two
latent wrong-data-class mechanisms worth fixing before they fire: the
index path's 200-empty ⇒ terminal-done inversion (the S9 soft-wall
doctrine was applied to search_title only) and the unanchored
applicant-count parse whose precedence lets description prose override
an exact caption count.

### Scope-question answers (explicit)
- **index_cards pagination**: loop advances `start` by cards RECEIVED
  (`offset += max(len(page_cards), 1)`, corroborate.py:337) — B2 holds
  in all three surfaces and is test-pinned. Caps: watch passes
  `max_pages=10, max_cards=100` (gha_board_watch.py:336-339) — they
  bind together at 10×10; with noise cards filtered client-side the
  PAGE cap binds first; with >10-card pages the CARD cap trims
  (`cards[:max_cards]`, corroborate.py:405 — the offset-overshoot
  residue is pre-filed findings-boardv2-code #8, still present).
  Dump defaults: single 10 pages/100 cards; partitioned 3 pages/slice
  × 30 slices ≈ 90 requests (page budget binds; union cap 1000 never
  reached — live union 1,009 accumulated across runs).
- **sortBy=DD recency window**: DD IS sent on every index URL
  (corroborate.py:319-321) — the watch's "~100 most recent" comment is
  accurate; no `f_TPR` recency filter on index queries (by design —
  16/1,465 live cards are older than 30d, fine for an index).
- **Company filter**: keywords=company is SENT (a real query param)
  AND cards are re-filtered client-side against `_company_variants`
  ("nvidia"/"nvidia ai", corroborate.py:333). **Location**:
  "United States" is a REAL API param (urlencode'd into every query),
  never a post-filter.
- **Empty vs blocked vs rate-limited**: page-0 transport exc with
  nothing gained → `CorroborationBlocked` (retryable; dump writes
  blocked meta + rc 0; watch prints + no-op — both pinned); mid-run
  exc → silent partial + resume (P3 above); HTTP-200-empty →
  exhausted=done terminal (P2 above). 429/403 are not distinguished
  from each other anywhere on the corroborate path (both are just
  exc-values; the legacy fetch() translates them to distinct
  RuntimeErrors, pinned).
- **Bucket boundary → exact number**: at the PARSE —
  `linkedin_guest.py:110-119` converts "Over 200 applicants" → int
  200 and "Be among the first 25 applicants" → int 25 at extraction
  time; every downstream stage (fetch_signals record, join,
  `_derive_csv_row`) copies the int verbatim. The censoring semantics
  ride `applicants_label` (which DOES reach CSV) + `applicantCensored`
  (which does not — Wave A P2; and is absent on 752 pre-S8 records —
  P3 above).
- **Breaker persistence**: `_MAX_CONSECUTIVE_BLOCKED = 3` is
  per-`fetch_signals`-CALL, in-memory only (corroborate.py:476-490) —
  resets every batch and every run; NOT persistent. Per-batch cost
  against a hard wall: 3 requests (then circuit_open records,
  no requests). `TITLE_SEARCH_BREAKER = 4` is caller-side per-run
  (B3 audited). LinkedIn-guest resilience posture overall: single
  attempt per request (no in-client retry/backoff — `fetch_text` is
  one `requests.get`, timeout 15 s, `raise_for_status`), politeness
  via the pause constants above, recovery via caller-level re-run
  doctrine — empirically adequate (0 walls in ~1,560+ guest requests
  across the live history; the "~1/3 fail" environment note refers to
  the GitLab WAF, not this client).

## What I checked and found CLEAN
- **B2 stepping by cards received**: verified in `fetch` (offset +=
  len(page_cards), linkedin_guest.py:238), `_paginate_query`
  (corroborate.py:337), and slice mode; pinned by 4 tests; the
  `max(len(page_cards), 1)` guard is dead-but-harmless (0-card pages
  break before it).
- **Caps interplay**: fetch pages = min(10, max(max_pages,
  ceil(num/10))); card cap `min(num_results, _MAX_CARDS=100)` with
  `cards[:num_results]` trim; index `cards[:max_cards]`; partitioned
  `max(1, max_cards - len(union))` per slice + union break — no
  unbounded request paths anywhere.
- **URL construction / injection**: urlencode escapes `&`, `"`,
  `<script>`, unicode — round-tripped exactly through `parse_qs`
  (verified live-form); `DETAIL_URL.format(job_id=…)` is fed
  digits-only ids from `_CARD_RE`/li_index (1,465/1,465 digits, url
  shape uniform); no query-string injection surface.
- **Credentials**: none — no auth, cookies, or token headers anywhere
  in linkedin_guest/base; single spoofed Chrome-126 UA (base.py:19-22)
  on every request; guest contract holds.
- **Data cross-check, li_index (1,465)**: 0 missing/empty title,
  company, location, date (job_key inputs always present — B2's
  empty-key truthy trap has 0 live exposure); 0 duplicate ids; company
  ∈ {NVIDIA 1,368, NVIDIA AI 97}; locations all 2-part ("City, ST"
  1,271 — CA 848, TX 156, WA 115…; "<State>, United States" 194; 0
  "Remote"-form); dates all exactly YYYY-MM-DD (2026-04-25→09-15);
  456 cards carry source="titleSearch", 1,009 are list-era (no field) —
  provenance split matches CONTEXT's 1,009/456.
- **Data cross-check, signals (1,465)**: 100% matched, 0 blocked/error;
  label↔num 0 inconsistencies; bucket forms exactly "among first 25"
  (565, all num=25) and "Over 200 applicants" (108, all num=200) —
  APPLICANT_BUCKET_FLOOR/CAP (25/200) match observed reality exactly;
  job_req_id: 777 all `^JR\d{7,8}$`, 688 empty, 0 malformed/garbage;
  0 closed; 0 empty linkedin_posted_date / posted_time_ago;
  fetched_at 100% present; exactly two record shapes (the applicant
  -Censored vintage split, P3 above).
- **Card-parse adversarial (verified with shipped module)**: truncated
  card (no `</li>`) → dropped (safe); non-digit entity-urn → dropped;
  missing company → "" → excluded by the index company filter (safe
  direction) — parse brittleness degrades to 0 cards, never a wrong
  card; title with nested tags → tag-stripped correctly (the entity
  member of the residue is B1/B3's P1, confirmed at parse level, not
  re-derived).
- **job_key**: unescape at linkedin_guest.py:96 + suffix-strip patterns
  at 98-99 + whitespace collapse at 97 verified exactly as B1/B3 filed
  (join-side over-normalization and entity asymmetry are THEIR
  findings; no additional job_key defect found in this pass — the
  double `clean_html` inside job_key is harmless no-op).
- **fetch_signals contract**: one record per card, never raises on
  transport errors, per-record fetched_at, on_record isolation
  (checkpoint IO swallowed safely — record absent ⇒ retried),
  3-strike breaker marks the rest circuit_open without network calls —
  all pinned (test_corroborate.py:56-127); blocked records carry full
  card-side fields and never join by reqId (pinned).
- **429/403 handling (legacy fetch)**: page-0 403/429/other → distinct
  friendly RuntimeErrors (pinned ×4); page-N>0 → degrade-and-keep
  (unpinned, noted in the test-gap finding); ConnectionError →
  friendly message; corroborate paths return all of them as values —
  no raising seam except the designed page-0 CorroborationBlocked.
- **index_cards blocked-at-page-0 contract**: `exc + no cards +
  offset unmoved` → raise; dump writes blocked meta (offset preserved,
  done=False) + rc 0; watch prints + returns {} — B5-retryable on both
  callers, pinned by tests.
- **Test suite status for this scope**: TestLinkedInGuest +
  TestLinkedInGuestHTTPErrors + TestIndexCards + TestPartitionedIndex +
  TestFetchSignals + TestApplicantCensored re-read in full; the pinned
  inventory is listed in the test-gap finding (no re-run needed —
  B3 re-ran the S9 suite green this round; no file touched by me).
