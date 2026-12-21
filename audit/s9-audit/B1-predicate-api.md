# B1 — Predicate API adversarial audit (corroborate.py canonical predicates)

Independent read-only audit, S9 wave B. Scope: `title_tokens`,
`token_multiset_key`, `verbatim_match`, `li_location`, `_US_STATES`,
TOKEN_STOPWORDS/SENIORITY_TOKENS, the C3 multiset tier's predicate use, and
THE CENTRAL QUESTION (Wave A's 115/400 title rows failing F1 ≥ 0.95).
All measurements run against the live snapshot (CSV v2.3, 1,406 rows;
signals 1,465; verified fresh 2026-09-16). Scratch scripts:
`/home/z/tmp-b1/measure*.py`, `/home/z/tmp-b1/props.py`.

## Findings

### [P1] job_key suffix-stripping makes title-tier key equality WEAKER than the canonical verbatim predicate — the 115/400 F1 failures are 108/115 this mechanism
- Evidence: `ingest/jobsearch/sources/linkedin_guest.py:98-99` — job_key strips
  `\s*[-–—]\s*.*$` (everything after the FIRST dash), `\s*\(.*?\)\s*$`
  (trailing parenthetical) and `\s*\|.*$` from both title and company, then
  lowercases. `corroborate.py:594/603` key the job_key tier on it
  (`job_key(rec["title"], rec["company"])` vs `job_key(title, company)`), while
  `title_tokens` (`corroborate.py:127-131`) keeps every alphanumeric token
  including the specialization. So "Senior Software Engineer - GPU" and
  "Senior Software Engineer - CUDA" (and "… - Santa Clara" vs "… - Austin")
  have EQUAL job_keys but F1 = 0.75/0.57.
- Measurement (all 400 CSV matchMethod=title rows re-scored with the shipped
  `verbatim_match`): 285 pass / 115 fail — reproduces Wave A exactly (min F1
  0.364). Decomposition of the 115 (each row classified, 0 unexplained):
  - 108 pure suffix-strip: base before first dash/paren/pipe identical, raw
    titles differ in specialization/location. Examples: JR1996363
    'Senior Software Program Manager - Datacenter Compute Server' ↔ card
    '… – CSP Engagements' (F1 0.62); JR2023944 'Senior Manager, Engineering -
    Autonomous Vehicles' ↔ '… - Data Center Firmware' (F1 0.55).
  - 6 HTML-entity leaks (see next finding — provably TRUE pairs).
  - 1 seniority mismatch: JR2024196 'Senior Technical Marketing Engineer -
    DSX Content Strategy Lead' ↔ card '… - Datacenter Networking'
    (F1 0.571, card_req=JR2002475 — also a foreign-card row).
- Why it matters: the S9 design (§1 GT calibration: reqId-joined pairs are
  verbatim, F1=1.0 for 99%) means a same-key NON-verbatim card is a DIFFERENT
  requisition's posting. 115/400 title rows (28.75% of the tier; 8.2% of all
  matched rows) ship another posting's numApplicants/dates/evidence while the
  module's own GT-calibrated predicate (`corroborate.py:150-165`, written 15
  lines below the join) says "not a copy". The C3 comment
  (`corroborate.py:629-633`) inverts the truth on this axis: it claims
  "F1>=0.95 is looser than job_key equality" — true for punctuation/word
  order, FALSE for dash/paren/pipe suffixes, where job_key is the looser one.
  This is NOT Wave A's P0 (cross-tier card theft): only 38 of the 115 are
  foreign-card rows (77 have no embedded reqId; 0 name their own req); the
  A2 P0 fix (reserving reqId-claimant cards) cures none of these 77.
  Note the behavior is pinned as intended by S7-era tests
  (test_corroborate.py:214-225, test_board_watch.py:350-352 join
  "Senior Engineer - DGX Cloud" to posting "Senior Engineer") — S9
  introduced the canonical predicate but never gated the join with it.
- Threshold sweep proves it is NOT predicate over-strictness: at F1 ≥ 0.90
  only +11 rows pass (296/400); at 0.70, 331/400; even at 0.50, 386/400 —
  14 rows still fail. No threshold fixes a key that equates different
  specializations.
- Suggested fix: gate the job_key tier's candidate pairs on
  `verbatim_match(req_title, card_title)` (the same predicate search_title
  uses — predicate coherence), letting non-verbatim same-key pairs fall
  through to the (already token-preserving, seniority-guarded) multiset tier
  which will reject them. Simulated on live data: title tier 400 → 335 rows
  (34 of the 115 re-served a different verbatim card, 17 other reqs gain a
  card, net −65 with the P0 leak still unfixed — must be co-designed with
  A2's reserve fix, which alone yields 374 title rows). Also fix the
  inverted C3 comment.

### [P1] HTML-entity leak in LinkedIn card titles: `&amp;` becomes a phantom "amp" token — 10/1,465 live cards, 8 CSV rows fail the pipeline's own predicate on provably-true pairs
- Evidence: `sources/base.py:92-94` `clean_html` strips tags but never
  unescapes; `linkedin_guest.py:61-63/74` `_parse_search_results` uses it for
  card titles, so titles ship as e.g. 'Senior Software R&amp;D Engineer'.
  `job_key` (`linkedin_guest.py:96`) DOES `unescape(...)` — which is exactly
  why the join keys match while `title_tokens`/`verbatim_match`/
  `token_multiset_key` (no unescape, `corroborate.py:127-147`) see a phantom
  token: 'R&amp;D Engineer' → ['amp', 'engineer'] vs req 'R&D Engineer' →
  ['engineer'] (single letters r/d are dropped), F1 0.80-0.94.
- Live damage: 6 of the 115 title-tier failures (JR2025342, JR2024440,
  JR2014458, JR2020646, JR2015155, JR2019330) and 2 reqId-tier rows
  (JR2019332, JR2010623) carry cards IDENTICAL to the req title after
  unescape — all 8 verbatim_match flips False→True under an unescape fix.
  Recall direction: any future `search_title` probe whose true card carries
  `&amp;` (LinkedIn serves it whenever the title has an ampersand) is
  rejected → terminal no_card. (JR2013687's no_match traces to sibling 1:1
  exhaustion — its in-index card went to JR2015155 — but the pair
  JR2015155↔card is itself one of the 6 entity failures.)
- Why it matters: the repo already has this doctrine pinned elsewhere —
  test_regressions.py CR-1 and test_sources.py:213 require 'JACK &amp;
  JONES' → 'JACK & JONES' for other sources; the LinkedIn title path misses
  it, and the canonical predicate silently disagrees with job_key on the
  same strings.
- Suggested fix: `unescape` in `_parse_search_results._extract` (or make
  `clean_html` decode entities repo-wide and re-pin). One-line, flips 8 rows
  to predicate-passing and removes the phantom-token class. (Fixing only
  `title_tokens` would leave `token_multiset_key` split and the stored
  titles dirty; fix at parse time.)

### [P2] li_location maps 3-part remote locations to a nonexistent place: "US, CA, Remote" → "Remote, California" (31/790 live probes)
- Evidence: `corroborate.py:193-196` — only `len(parts) >= 3 and parts[1] in
  _US_STATES` is checked; parts[2] is passed through verbatim. The docstring
  (`corroborate.py:190-192`) promises "Unparsable / remote / country-level
  → 'United States'", and the design spec says the same — but only the
  2-part form "US, Remote" hits the fallback (pinned by
  test_s9_titlesearch.py:111). The dominant real form is 3-part
  ('US, CA, Remote' = 92 detail rows).
- Reachability: 31/790 title_search probes ran with query_location
  'Remote, <State>' (20 hit_new, 11 no_card). LinkedIn evidently
  best-effort-matches the state (20 hits), but the 11 no_card probes were
  searched against a nonsense location string — under-searched relative to
  the documented "United States" behavior.
- Suggested fix: treat parts[2].lower() == "remote" (or any non-city token)
  as unparsable → "United States"; pin 'US, CA, Remote' in the
  li_location test table.

### [P2] Company-variant asymmetry: NVIDIA AI cards (97/1,465) can never join via the title or multiset tiers
- Evidence: card side keys on the card's own company — `corroborate.py:594`
  (`job_key(rec["title"], rec["company"])`) and `:641`
  (`token_multiset_key(rec["title"], rec["company"])`) — while the req side
  keys on `args.company` ("NVIDIA") — `:603`/`:646`. `_company_variants`
  (`corroborate.py:242-246`) exists precisely because NVIDIA posts under
  "NVIDIA AI", and the index/search filters accept those cards
  (`:333`, `:378`), but the join keys can never equal ("…||nvidia ai" vs
  "…||nvidia").
- Reachability: 97 live cards are NVIDIA AI. 90 carry on-board reqIds
  (reqId tier saves them), 5 name departed reqs, and 2 with no reqId
  ('Senior HPC and Quantum Systems Engineer' #4451211014, 'Senior Account
  Manager – Digital Health Accounts' #4464221517) verbatim-match currently
  matched reqs (second postings — both reqs matched other cards) → ZERO
  live row loss today, but any AI card without an embedded reqId (2/97 ≈ 2%
  of AI cards) is structurally unjoinable by both title tiers.
- Suggested fix: key both sides through `_company_variants` (e.g. normalize
  the card company to the variant base before keying), with a test pinning
  an "NVIDIA AI" card title-joining a req.

### [P2] Test gaps on the critical predicate path (test_s9_titlesearch.py + repo-wide)
- Untested adversarial cases from this audit's list (all verified live
  behaviors above):
  - `title_tokens` has ZERO direct unit tests (imported at
    test_s9_titlesearch.py:32, never called). No pins for: unicode (é →
    'caf', ™, Cyrillic lookalike 'Е' → 'ngineer'), hyphenation ('co-op' →
    ['co','op'] vs 'coop'), ampersands ('R&D' → [] — single letters
    dropped), roman numerals (II/III/IV are TOKEN_STOPWORDS),
    'Engineer 2' vs 'Engineer 2026', None input, stopword table itself.
  - verbatim_match: no F1-threshold boundary test (the 20-token F1=0.9500
    inclusive pass / 19-token 0.9474 fail pair); no location-suffix pair
    ('… - Santa Clara' vs '… - Austin' — the 108-row live mechanism); no
    stopword-order pair ('Director of Product' ↔ 'Product Director' passes
    verbatim but FAILS the multiset key — the predicate-coherence seam); no
    entity-title case; no unicode lookalikes; symmetry unpinned.
  - li_location: no 3-part remote case (the live bug), no lowercase input,
    no non-US 3-part ('MX, CA, Tijuana' → 'Tijuana, California'), no None.
  - token_multiset_key: no None-company pin (the port's setdefault trap —
    current code is safe via `(company or "")` at corroborate.py:147 but
    unpinned), no entity case.
  - The job_key tier's acceptance of non-verbatim same-key pairs is pinned
    only as S7-era intended behavior (test_corroborate.py:214-225); no test
    expresses the S9 design contract that a title-tier join should pass
    verbatim_match.
- Why it matters: this is the canonical predicate API whose drift the
  design review (finding 10) created it to stop; its tokenizer edge cases
  are exactly where the two P1s above hid.
- Suggested fix: add the cases above as table-driven pins (most are
  one-line asserts).

### [P3] Tokenizer conflation classes accept substantively different titles (latent — 0 live collisions)
- Evidence: `corroborate.py:115-131` — TOKEN_STOPWORDS contains ii/iii/iv/us/
  usa/united/states/new/team(s); `[a-z0-9]{2,}` drops single letters.
  Therefore verbatim_match is TRUE for: 'Software Engineer II' ↔
  'Software Engineer III' ↔ '… IV'; 'R&D Engineer' ↔ 'Engineer'; 'Manager,
  Team A' ↔ 'Manager, Team B'; 'US Sales Manager' ↔ 'Sales Manager';
  'New College Graduate' ↔ 'College Graduate'; 'A/V Engineer' ↔ 'Engineer'.
- Live exposure census (1,406 board titles): roman-numeral titles = 0,
  'Team <single-char>' = 0, 'US'-prefixed = 0; R&D titles = 7 but no
  colliding bare partner; full board token-set collision scan after
  unescape = 15 groups, ALL benign punctuation/word-order variants
  (e.g. 'Senior Account Manager - Walmart' ↔ 'Senior Account Manager,
  Walmart'). So: latent only — but these classes are one re-org of NVIDIA's
  title scheme away from misattribution, and 'New College Graduate' is an
  active NVIDIA naming component (41 titles contain 'New').
- Suggested fix: at minimum document the conflation decisions (why ii/iii/
  iv are stopwords — LinkedIn dropping level suffixes?); consider keeping
  roman numerals and multi-Char '&'→'and' normalization out of scope only
  with a census test that fails if a collision class appears in live data.

### [P3] li_location robustness: city case passthrough + country prefix never validated
- Evidence: `corroborate.py:193-196` — parts[2] is emitted uncapitalized
  ('us, ca, santa clara' → 'santa clara, California') and parts[0] is never
  checked ('MX, CA, Tijuana' → 'Tijuana, California'; 'GB, CA, Cambridge' →
  'Cambridge, California'). Unreachable with live Workday data: all 24
  distinct detail locations are 'US, XX, Title Case' (censused).
- Suggested fix: `.title()`-case the city (or leave), and require
  parts[0].upper() == "US" for the 3-part branch.

### [P3] C3 predicate-coherence claim is incomplete: verbatim_match accepts stopword-order variants the multiset tier refuses
- Evidence: `verbatim_match` drops TOKEN_STOPWORDS before F1, so 'Director
  of Product' ↔ 'Product Director' is a verbatim TRUE pair (F1=1.0,
  seniority equal), but `token_multiset_key` keeps stopwords
  (`corroborate.py:140-147`, by design — the 28-title collision finding)
  so the C3 tier will never assign it. `search_title` will therefore
  accept (and append) cards that the join then refuses — the exact
  incoherence class design §C3 was written to close, one dimension short.
- Live reachability: among the 12 hit_indexed and the 23 no_card reqs with
  in-index verbatim cards, every case is 1:1 card exhaustion (31/31 cards
  owned by another row) — zero stopword-order instances in this snapshot.
- Suggested fix: none required for data correctness (conservative
  direction); amend the C3 justification to disclose the stopword-order
  residue, or key the multiset tier on stopword-stripped multisets with
  the seniority guard (re-run the 28-title collision census first).

## Verdict
P0×0 / P1×2 / P2×3 / P3×3. The canonical predicate API itself is faithful
to the design (threshold math, seniority guard, stopword doctrine all
verified) — but the join below it ignores it: job_key's suffix stripping
accepts pairs the predicate rejects (108/115 of Wave A's F1 failures), and
the tokenizer's HTML-entity blindness rejects true pairs job_key accepts
(6/115 + 2 reqId rows). Central-question verdict: **(ii) job_key
over-normalization** — see below.

### Central question (Wave A's 115/400) — verdict: (ii), with a sibling bug
Mechanism (code-level): `join_by_title` requires job_key equality
(corroborate.py:594/603), and job_key (linkedin_guest.py:98-99) deletes
everything after the first dash/en-dash/em-dash, any trailing
parenthetical, and any pipe — the exact material `title_tokens`
(corroborate.py:127-131) keeps as tokens. Key-equal pairs therefore
routinely differ by a whole specialization/location suffix; F1 over the
kept tokens drops to 0.36-0.94. Numbers on the real 400 rows:
- F1 distribution: 285 rows at 1.0; failures 0.364-0.944 (18 in the
  0.90-0.944 near-miss band). Threshold sweep: 0.90 → 296/400, 0.70 →
  331, 0.50 → 386 — no threshold closes the gap.
- Classification of the 115: **108 job_key suffix-strip** (different
  specialization after dash/paren — per the GT calibration these are
  other requisitions' postings), **6 HTML-entity leak** (provably TRUE
  pairs; a tokenizer bug, not strictness), **1 seniority-set catch**
  (JR2024196, F1 0.571 anyway). Zero rows unexplained; zero rows whose
  card names its own req.
- Overlap with the P0 misattribution set (A2's 54 foreign-card rows):
  38 of the 115 (16 foreign rows PASS F1). The P0 and the F1 failure are
  independent symptoms of the same weak title-tier key — the P0 fix alone
  cures none of the 77 non-foreign failures.
- Guard simulations: adding `verbatim_match` as the title-tier join guard
  → 285/400 rows keep a verbatim card directly; after re-greedy 34 of the
  115 are re-served a different verbatim card (title tier 400 → 335, net
  −65 with the P0 leak still present; co-design with A2's reserve fix).
  The seniority-set guard ALONE would block exactly 1 row (JR2024196 —
  which F1 blocks anyway); seniority mismatch is NOT a material cause.
- Not (i): only 38/115 are misattributed-foreign cards, and even those
  fail F1 through the same strip mechanism. Not (iii): the 0.95 threshold
  is correctly calibrated (the only true pairs it rejects are the 6 entity
  rows — a tokenization bug, and those pass at F1 0.86-0.94 only because
  of a phantom token).

## What I checked and found CLEAN
- verbatim_match vs design spec C1 on 45 adversarial pairs: exact copies,
  word-order variants, seniority-set mismatches (senior/staff/principal/
  sr/jr/manager/director/intern/lead/architect — set equality blocks all,
  position-invariant), stopwords-only differences, one-token substitutions
  at the F1 boundary (n=19 → 0.9474 FAIL, n=20 → 0.9500 PASS — the ≥ is
  inclusive, matching "token-F1 ≥ 0.95"), location-suffix pairs, unicode
  lookalikes (Cyrillic Е, é, ™ — all diverge, none collide), empty/None/
  stopword-only inputs (all False, no ZeroDivisionError — inter-empty
  guard at corroborate.py:157-161 holds), perfect symmetry
  (verbatim_match(a,b) == verbatim_match(b,a) on every pair).
- title_tokens on 36 inputs: punctuation, en/em-dash, slashes, colons,
  apostrophes, trailing punctuation, case, digits ('2026' kept, '2'
  dropped), very long input, None → [] (no crash), fullwidth/Cyrillic →
  no tokens (divergence, not collision).
- token_multiset_key: None/empty/whitespace company all safe
  (`(company or "").strip().lower()` — the port's setdefault trap is NOT
  present in the library); company namespace separates; stopword
  PRESERVATION verified as designed ('Director of Product' ≠ 'Product
  Director' as multisets; '…Manager - Walmart' = '…Manager, Walmart');
  co-op vs coop stay distinct; phantom 'amp' confirmed to split the
  multiset key too (entity fix must be at parse time).
- Seniority guard in the C3 tier (corroborate.py:650-651) blocks
  seniority-mismatched multiset pairs; C3 1:1 + ranking logic re-verified
  through the shipped join (1052 title-tier joins reproduced; multiset
  tier = 0 on live data, consistent with A2's "legitimately empty").
- li_location on 21 adversarial inputs: canonical 3-part, case-insensitive
  state abbrev, extra whitespace, trailing comma, 2-part fallback, empty,
  None, non-US, city/state-only — all per spec except the findings above.
  Round-trip vs card location strings: 'US, CA, Santa Clara' req ↔
  'Santa Clara, CA' card overlap via _location_tokens ✓; state-level
  cards ('California, United States', 83 cards) never overlap city-level
  reqs (state code 'ca' ≠ 'california') — conservative tiebreak-only,
  no correctness impact.
- job_key whitespace collapse (C4) re-verified (double space, tab/newline);
  job_key unescape behavior confirmed (it is the join that works while
  the predicate fails — root of the entity asymmetry).
- reqId-tier contrast: 3/695 reqId rows fail verbatim_match — 2 entity
  cases (above) + JR2021947 (F1 0.25, card's embedded reqId names the
  req; reqId evidence legitimately outranks title divergence — inside
  GT's disclosed 1% non-verbatim).
- No dangerous multiset collision found where the seniority guard fails
  (constructed attempts: word-order, roman-numeral, Team A/B, cross-
  company — all either distinct keys or seniority-equal benign).
- search_title contract (corroborate.py:343-383): verbatim filter,
  known_ids exclusion, company variants, exceptions-as-values,
  empty-page ⇒ CorroborationBlocked('blocked_empty') — read clean
  (unit-level; phase-level was A4's scope).
- Data integrity for this audit's inputs: all 400 title rows resolve to
  signals by URL; all 400 are job_key-equal (join invariant holds);
  seniority-set equality holds on 399/400 (the 1 is JR2024196).
