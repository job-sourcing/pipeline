# B2 — Join machinery audit (three-tier joins: join_by_req_id / join_by_title job_key+multiset / join_population)

> **Re-dispatch note (S9-B2r).** The first B2 dispatch was lost to a transport
> failure after writing this file. This is the re-dispatched audit: every
> load-bearing number of the first dispatch that this scope touches was
> re-run and reproduced (title-tier anatomy: 1,052 internal joins / 652
> discarded / 577 reqId-winner cards consumed / 400 shipped title rows — all
> re-derived independently), and the re-dispatch DELTA (determinism mechanism
> via git-vintage experiment, reqId ranking census + design adjudication,
> multiset-tier dangerous-pair census, join_population parity run,
> idempotence/PYTHONHASHSEED) is new below. One causal claim of the first
> dispatch is CORRECTED (see the determinism finding). Scratch:
> `/home/z/tmp-b2r/exp{1..9}*.py`.

Scope: `ingest/jobsearch/corroborate.py` join functions + their composition
in `scripts/board_dump.py` (phase_finish, phase_title_search). All numbers
computed on the LIVE data (board 1,406 rows / signals 1,465 all-matched /
details 2,766 lines, 1,300 dup) by reproducing phase_finish's join exactly —
the reproduction matches the shipped CSV bit-for-bit on the join columns
(1,095 matched = 695 reqId + 400 title, 50 dup URLs), so every delta below is
real, not a reproduction artifact.

## Findings

### [P0] Cross-tier 1:1 violation — Wave-A P0 CONFIRMED at code level and fully anatomized (577 double-used cards, not just the 50 visible)
- Evidence (mechanism, line-by-line):
  `board_dump.py:1030` `matched = [s for s in signals if status=="matched"]` (ALL 1,465);
  `:1042` `sig_by_req = join_by_req_id(matched, req_ids)` (reqIds = all 1,406 board rows);
  `:1043-1046` `title_join = join_by_title(matched, {ALL 1,406 rows}, ...)` — **no reqId-tier
  card is excluded and no reqId-served req is dropped**; `corroborate.py:619`
  `used_cards: set[str] = set()` starts EMPTY; `:634` multiset tier's
  `remaining_reqs = [rid for rid in postings if rid not in joined]` likewise sees
  served reqs. Per-req precedence is applied only at CSV-emit time
  (`board_dump.py:1058-1068`: reqId tier first, then title), i.e. AFTER the
  title tier has already consumed cards.
- Measured anatomy on live data (re-verified this dispatch): the title tier
  internally joined 1,052 reqs (652 of them reqId-served → assignments
  discarded at CSV). Of the 1,052 cards it consumed, **577 are reqId-tier
  winner cards** (612 are some reqId claimant's card): 50 land on non-served
  reqs (= the 50 CSV dup URLs, all reqId+title pairs) and **527 are silently
  wasted** on reqId-served reqs; 400 title rows ship (1052 − 652).
- Symptom reduction (the orchestrator's question — see Verdict): symptom 1
  (50 dup URLs) 100% this cause. Symptom 2 (54 misattributed title rows): 50 of
  54 this cause; **4 need a second fix** (see P1 below): JR2010271←JR2023059,
  JR2018101←JR2018334, JR2022280←JR2012573, JR2024491←JR2013271 (cards whose
  job_req_id names an on-board req but which LOST the reqId-tier first-wins
  race, then title-joined a different req). Symptom 3: 14 reqs had ALL their
  job_key candidate cards consumed by reqId-served reqs' discarded assignments
  (JR2022102, JR2014626, JR2016589, JR2019821, JR2016368, …); 13 of 100
  dup-URL rows and 11 of 54 misattributed rows carry contaminated
  crossSourceRepostEvidence (matches Wave A's 11–13).
- Downstream: `join_population` (corroborate.py:684-690) has the IDENTICAL hole
  (calls join_by_title with all matched signals + all postings, unseeded) — so
  the titlesearch phase's no_match population (board_dump.py:597-601) is
  computed with the same contaminated join and **under-probes by ~26–31 reqs**
  (reqs whose only "match" is another requisition's card are never title-searched).
- Suggested fix (concrete): compose the tiers ONCE — e.g. give `join_by_title`
  a `reserved_cards: set[str]` / `served_reqs: set[str]` pair (seed
  corroborate.py:619 and filter `postings` before BOTH the job_key tier and
  the `:634` multiset `remaining_reqs`), have `join_population` perform that
  composition, and make `phase_finish` call `join_population` (or a shared
  compose helper) instead of re-implementing the precedence inline. Simulated
  effect of correct composition (reserve winners + drop served reqs + block
  reqId-bearing cards, i.e. the P0+P1 fixes together): **0 dup URLs, 0
  misattributions, 1,069 matched (−26 net)** — see the P2 coverage note for
  the required disclosure.

### [P1] NEW (distinct from the P0): the canonical title tier has NO guard against cards whose job_req_id names a DIFFERENT requisition — the watch's guard never made it into corroborate.py (the C1a/C5 unification drifted in the wrong direction)
- Evidence: `corroborate.py:593-611` (job_key tier) and `:644-659` (multiset
  tier) consider a card for req R purely on title key; nothing checks
  `rec["job_req_id"]`. Contrast `scripts/gha_board_watch.py:293-303`, which
  explicitly refuses: "jr NOT in input rids: this LinkedIn posting IS a
  different requisition that merely shares the title family — serving our rows
  with it would misattribute; skip the card entirely". Design-s9 C5 said the
  watch would be unified ON `corroborate.join_by_title`; instead the watch kept
  its (correct) private matcher and the canonical join never gained the guard.
  Design-s9 risk table line 169 claims "reqId-in-description override … reqId
  join outranks" as a mitigation — it does not hold in the dump's join.
- Reachability: 4 shipped rows today via the race-loser path (list above); after
  the P0 fix alone it becomes the DOMINANT misattribution source — simulation
  of "reserve winners + drop served reqs" WITHOUT this guard still yields **9
  misattributed rows** (the 4 above plus JR2020348, JR2017581, JR2023238,
  JR2021404, JR2018150). Wave-A's "0 misattributions" outcome holds ONLY when
  cards carrying an on-board reqId are also excluded from the title pool
  (Variant B: 772 cards blocked → 0 dups, 0 misattributions). Foreign-reqId
  cards (5 today, 0 currently title-assigned) are likewise unguarded in the
  dump join — only the watch refuses them (pinned by
  test_s9_titlesearch.py:686 at WATCH level; no join-level test pins it).
- Suggested fix: in both title sub-tiers, skip any candidate card whose
  `(job_req_id or "").strip()` is non-empty and ≠ the candidate req (on-board
  or foreign — the reqId embedded in the description is authoritative
  evidence the card is another requisition's posting). Add join-level tests:
  race-loser card never title-serves a sibling; foreign-reqId card never
  title-serves.

### [P2] A1's regen instability (JR2024968 matched→no_match) — mechanism PROVEN by git-vintage experiment: NOT in-function nondeterminism, but details.jsonl last-wins vintage drift feeding the proximity tiebreak; first dispatch's causal story CORRECTED
- Evidence (experiment, exp1/exp2): checked out the join inputs at BOTH git
  vintages — `79d1f27` (CSV v2.3 commit, where A1 saw JR2024968 matched) and
  HEAD — and re-ran phase_finish's join verbatim. **`signals.jsonl`,
  `list.jsonl`, `li_index.jsonl` and the title_search state are byte-identical
  across the two commits** (git diff empty; JSON-level equality asserted).
  The ONLY changed join input is `details.jsonl` (+1,300 lines, the
  `--refetch-similar` backfill of 8297b12/e779756; last-wins at
  board_dump.py:971-972): **90 reqIds' last-wins startDate drifted (ALL
  later; 15 are >30-day corrections of bad Workday dates, e.g. JR2008226
  2026-01-09→2026-09-10, JR2011649 2026-01-20→2026-09-09) and 5 locations
  drifted**. Reproduced flip on the real functions: JR2024968 title-joined
  card 4460679395 at 79d1f27, joins nothing at HEAD. Full CSV-level diff of
  the two vintages: **exactly 4 status flips** (down: JR2024968, JR2013322;
  up: JR2015666, JR2017457) + **27 card swaps**; aggregate counts identical
  (1,095/695/400). The first dispatch attributed the pool drift to
  "titlesearch appended 456 cards+signals" — WRONG for this flip: those
  appends predate 79d1f27 (a7c5aea); between 79d1f27 and HEAD the drift is
  100% the details channel (the 90-key census was right, the narrative was
  not).
- The drifting keys, NAMED (exp4 bisection, single-key reverts on the real
  join): **JR2024968's flip is a COMPOUND two-key drift** — reverting
  JR1996987's startDate (2026-09-05→2026-09-13) alone does NOT restore it,
  reverting JR2024972's (2026-09-08→2026-09-12) alone does NOT; reverting
  BOTH does. Mechanism (exp5 instrumented global greedy): both are members of
  JR2024968's job_key collision family ('senior systems software
  engineer||nvidia' — job_key strips '- Machine Learning', leaving a 15-req ×
  7-card family). At 79d1f27, JR1996987@09-05 took the Deep-Learning card at
  proximity 0 and JR2024972@09-08 took the GPU-Diagnostics card at 4, leaving
  the EDA card 4460679395 for JR2024968@09-13 at proximity 11. At HEAD,
  JR1996987@09-13 and JR2024972@09-12 rank later for their old cards; the
  cascade ends with JR2024972 (reqId-served — assignment discarded at CSV,
  the P0 waste) taking the EDA card at proximity 10, one step ahead of
  JR2024968's 11. **JR2013322's flip is SELF-caused**: its OWN startDate
  drifted 2026-08-31→2026-09-14 (single-key revert restores the match). Note
  JR2013322 is exactly the C2/A4 P1 done-gate row — this experiment supplies
  its proven drift mechanism: it was matched at the last titlesearch run
  (population 782; zero state lines for it), the backfill flipped it out of
  the join, meta stayed done=true, finish shipped no_match unprobed.
- Purity verdict: the join IS a pure function of (signals, postings, company,
  req_dates, req_locations) AS LOADED — but req_dates/req_locations load from
  a mutable vintage channel (details.jsonl last-wins). It is NOT a pure
  function of (signals, list) alone. Sensitivity is structural: perturbing
  every req_date by uniform ±3 days flips 8–13 matched rows per trial
  (exp: 5 jitter trials); the observed regen flip is a typical draw. All 90
  shifts moved startDates LATER (refetch CORRECTED stale Workday dates), so
  the HEAD join is better-grounded than 79d1f27's — the instability is real
  but the current state is the more correct one, and JR2024968's HEAD
  no_match is arguably right (its 79d1f27 "match" was a sibling steal: it
  held the EDA card while the EDA req went reqId-served).
- No join-input fingerprint exists anywhere (report.txt, metas — checked):
  a consumer cannot detect that the join inputs drifted between regens.
- Why it matters / reachability: every `--refetch-similar` / details re-fetch
  can silently flip matched↔no_match and swap cards with signals unchanged;
  interacts with the P1 done-gate (unprobed reqs ship no_match during the
  window between drift and the next titlesearch re-run).
- Suggested fix: collapses into the open job_key dash-stripping adjudication
  (verbatim/F1 gate on title-tier pairs — B1's P1 — which also kills the
  15-req collision family at the root); independently, (a) record a join-input
  fingerprint (e.g. sha of details/list/signals vintages) in the CSV meta or
  report so drift is detectable, and (b) the A4/C2 per-req terminal gate
  closes the unprobed-window symptom. Pin determinism with a golden-output
  test on a frozen fixture.

### [P2] join_by_req_id first-wins has NO ranking rule at all — census extends Wave-A's "3 reqIds" to 19 staler-shipping reqIds (14 with wrong applicant counts); NO design doc specifies reqId tie-breaking
- Evidence (code): `corroborate.py:540-547` — plain `for rec in signals` with
  `rid not in joined`; the winner is simply the first record in FILE ORDER.
  The docstring promises no ordering; there is no proximity/recency logic in
  this tier (that exists only in join_by_title's sort key,
  corroborate.py:620-621). **Design adjudication (re-dispatch delta): neither
  design-board-v2.md nor design-s9-titlesearch.md specifies any reqId-tier
  tie-break** — board-v2 documents only "foreign reqId serves nobody" + the
  title-tier proximity greedy (lines 222-226); design-s9 re-specifies only the
  C3 multiset tier. First-wins is an unspecified implementation default, not
  a design decision — so the rule is not "wrong per design"; it is
  un-designed, and its OUTCOME contradicts the pipeline's own newer-card-first
  philosophy (join_by_title sorts `-ord(card_date)`) and the point-in-time
  semantics of the CSV columns it feeds (numApplicants, corroboratedOn).
- Measured (re-dispatch census, exp6, full-timestamp): 56 reqIds have >1
  same-reqId claimant. In 56/56 the winner is the earliest-in-file/earliest-
  fetched claimant (first-wins = systematically oldest fetch); in 56/56 some
  alternative was fetched strictly later (13 by day-granularity). **19 winners
  are posted-date-staler than an available same-reqId claimant, 14 of them
  with a materially different num_applicants**. Worst rows (winner shipped vs
  fresher claimant): JR2001098 113d stale, 25 vs **81** applicants (2026-05-16
  card vs 2026-09-06); JR2022543 36d, 45 vs 62; JR2022831 22d, 39 vs **161**;
  JR2023620 22d, 25 vs 25; JR2018334 21d, 25 vs 41; JR2017360 18d, 25 vs
  **167**; JR2020883 14d; JR2021915 9d, 25 vs 35; JR2018568 7d, 25 vs 89;
  JR1968313 5d, 25 vs **200**; +9 more at ≤5d. Wave-A's "3 reqIds 36-113d
  staler" refines to: **2 rows in the 36-113d band; 19 staler-shipping rows
  overall**. 0 winners are closed-with-open-alternative (the `closed` flag is
  never consulted — today harmlessly, all signals open).
- Why it matters: the CSV's numApplicants/corroboratedOn for those rows
  describe a months-old posting of the req; order-dependent (a re-fetch that
  reorders signals flips the winner); also stales crossSourceRepostEvidence's
  li_date input.
- Suggested fix (concrete): among candidates for a reqId rank by
  `(closed asc, fetched_at desc, linkedin_posted_date desc)` — freshest signal
  for a point-in-time column, consistent with the title tier's newer-card-first
  philosophy. Pin it with a test (two vintages, assert the later-fetched one
  wins).

### [P2] Wave-A's "~35 lost matches" is a 7× overcount from an incomplete fix simulation — the true composed-join effect is +5 / −31, and 4 of the 5 recoveries are themselves non-verbatim sibling steals
- Evidence: the ~35 number reproduces ONLY under "drop reqId-served reqs from
  postings but DON'T reserve reqId-winner cards" — that variant still leaves
  **82 cross-tier dup URLs** (measured), i.e. it "recovers" reqs by handing
  them cards that are other reqs' reqId winners. Under the complete fix
  (reserve + drop + reqId-bearing-card guard): matched 1,095 → 1,069; **+5**
  newly matched (JR2001863, JR2015734, JR2016368, JR2017830, JR2024968 — only
  JR2016368 'Senior Validation Engineer' is a verbatim-correct match; the
  other 4 pair a "- Suffix" req with a sibling's card, verbatim=False) and
  **−31** currently-matched rows correctly relabeled no_match (all title-method
  rows corroborated by another requisition's card).
- Why it matters: the fix PR must disclose the coverage move 77.9% → 76.0%
  (design-s9 §1 "honest coverage" / risk-table reshuffle disclosure), and must
  NOT chase the phantom 35. The 4 non-verbatim "recoveries" are the job_key
  dash-stripping class (Wave-A open P2 "115/400 title rows fail F1≥0.95"),
  not join-order bugs.

### [P2] The finish⇄join_population parity is real today (re-proven EXACTLY by the re-dispatch run) but enforced by duplicated code, not shared code — the P0 fix will silently break it if landed in only one place
- Evidence (re-dispatch run, exp8): `join_population(signals, postings,
  "NVIDIA", req_dates, req_locations)` on the current artifacts returns
  matched=1,095 / unmatched=311 with **sym-diff 0 against the CSV's matched
  AND no_match sets** (not_checked=0). Both call paths build
  req_dates/req_locations identically from the same last-wins details
  (board_dump.py:585-601 vs :1027-1046 — verified line-by-line; same
  `{k:v for ... if v}` filtering). The titlesearch probe population = the
  finish no_match population TODAY: of the 311, 310 carry terminal state
  lines; the meta's population=782/probed=790 is that run's snapshot.
- DELTA beyond the shared P0 (this dispatch's quantification): **zero drift**
  — the only population/finish divergences are (a) the shared P0 composition
  (both wrong the same way), (b) one latent asymmetry: `join_population`
  passes only `matched` signals, so a req whose ONLY card is blocked lands in
  `unmatched` (gets probed) while finish would ship `blocked` via
  blocked_join — benign direction (over-probe), 0 blocked signals today;
  (c) the details-vintage drift channel (previous finding): population is
  recomputed per run, so a req that drifts OUT of the join after the last
  titlesearch run is unprobed while meta says done — exactly 1 such req today
  (JR2013322), the C2/A4 P1 row, whose flip mechanism is now proven above.
- Why it matters: parity holds because both copies are wrong the same way —
  a fix seeded into phase_finish's inline join (or only into join_population)
  recreates precisely the drift design C1a was written to kill, and the
  titlesearch phase would then probe the wrong population.
- Suggested fix: single compose function (see P0 fix); add the real-data
  parity check as a CI-able property test (join_population vs CSV matched
  set) or at least a fixture-level finish-vs-population equality test.

### [P3] Multiset tier (C3) without a verbatim guard: PROVEN no-op guard — 0 dangerous pairs exist; the tier's true residual is word-order meaning-flips that verbatim_match itself accepts
- Evidence (re-dispatch census, exp7): the C3 tier's addressable population
  TODAY is 311 unmatched reqs × 413 unconsumed cards (job_key tier consumed
  1,052 of 1,465 cards) — **0 multiset-key collisions exist in that corner**
  (the tier's zero yield is pool emptiness, re-confirming A4's adjudication
  with the exact corner census). Board-wide: 1,663 (req, card) pairs are
  multiset-equal + seniority-equal, of which **0 fail verbatim_match** — the
  implication "multiset-equality ∧ seniority-equality ⇒ verbatim_match" holds
  on the ENTIRE live cross product. Structural reason: the multiset key keeps
  stopwords (corroborate.py:140-147), so equal multisets ⇒ identical
  stopword-stripped token sets ⇒ token-set F1 = 1.0 (verbatim's own
  threshold is ≥ 0.95) — a verbatim guard on C3 can only reject the
  inter-empty corner (both titles entirely stopwords), which has 0 live
  members (0 board titles, 0 card titles with empty title_tokens; the
  synthetic corner 'US Team'↔'Team US' is itself a benign word-order pair).
- The REAL residual risk (constructed, exp7): word-order MEANING-flips that
  pass BOTH the multiset key AND verbatim_match — 'Product Marketing Manager'
  ↔ 'Product Manager, Marketing' (multiset-equal, F1=1.0, seniority-equal);
  'Manager, Product Marketing' ↔ 'Marketing Product Manager'. A verbatim
  guard would NOT block these; the exposure is the word-order blindness
  verbatim_match itself was calibrated with (and `search_title` shares it).
  All 43 live multiset-equal + job_key-DIFFERENT pairs are benign
  punctuation/word-order variants of the same role ('Senior Mixed Signal
  Design Engineer' ↔ 'Senior Mixed-Signal Design Engineer'; '…- AI
  Infrastructure' ↔ '…, AI Infrastructure'; 'Senior Security Software
  Engineer' ↔ 'Senior Software Engineer, Security') — full list in
  exp7 output.
- Adjudication of "shipping the tier without the guard": **P3** — zero live
  yield, zero dangerous pairs today, and the proposed guard is provably a
  no-op; the dangerous class that does exist is design-accepted predicate
  blindness shared with the S9 acceptance predicate, not a C3-specific hole.
  (The C3 seniority guard EXISTS and works — corroborate.py:650-651; the
  cross-tier reservation hole is the shared P0, not re-filed here.)
- Suggested fix: none required for correctness; optionally document in the C3
  comment (corroborate.py:628-633) that multiset-equality implies F1=1.0
  (today's comment says "F1>=0.95 is looser than job_key equality", which is
  only true for punctuation/word-order — B1's P1 covers the dash-suffix
  inversion); add a census test that fails if a (multiset-equal,
  verbatim-false) pair ever appears in live data.

### [P3] Latent nondeterminism: `cid` falls back to `id(rec)` (memory address) when a record has neither linkedin_job_id nor id
- Evidence: corroborate.py:607-608 and :655-656
  (`str(rec.get("linkedin_job_id") or rec.get("id") or id(rec))`). If two such
  records compete for one req and tie on (overlap, proximity, card date), the
  greedy winner depends on memory addresses → varies across runs. Unreachable
  with current record shapes (all 1,465 signals carry linkedin_job_id; 0
  duplicate card ids in signals.jsonl today), but the API accepts arbitrary
  dicts. Fix: fall back to a deterministic counter keyed on record content,
  or drop the fallback and require an id.

### [P3] Vintage-selection inconsistency between tiers on duplicate card records (reqId tier = FIRST/oldest; title tier = LAST/newest, order-dependent payload)
- Evidence: synthetic two-vintage test: join_by_req_id picks the first record
  (num_applicants 10), join_by_title's `rec_by_pair[(…, cid, rid)] = rec`
  dict-overwrite picks the LAST (99), and reversing input order flips the
  title tier's payload. Today latent (0 duplicate cards in signals.jsonl; the
  corroborate phase's done_ids logic prevents matched-card re-fetches), but
  the two tiers would pick OPPOSITE vintages if duplicates ever appear. Fix:
  de-duplicate signals by linkedin_job_id (latest fetched_at wins) before
  joining, in one place.

### [P3] blocked_join omits req_locations (location tiebreak disabled for blocked assignment)
- Evidence: board_dump.py:1048-1050 passes `req_dates` but not `req_locations`
  (the main title join at :1043-1046 passes both). A blocked card can attach
  to the "wrong" same-title req — but the payload is status-only (B5-safe
  direction: a req reads `blocked` instead of no_match), so impact is cosmetic.
  Pass req_locations for symmetry.

### [P3] The corroborate-phase join preview still drifts from finish (the exact drift C1a killed for titlesearch/finish)
- Evidence: board_dump.py:527-534 calls join_by_req_id/join_by_title with NO
  req_dates/req_locations — the printed "join preview: N by reqId, +M by title"
  counts can differ from finish's (different greedy without the location
  tiebreak). Printed only; switch the preview to join_population.

### [P3] Empty-title postings/cards would join on the truthy key "||nvidia"
- Evidence: `job_key("", "NVIDIA")` returns `"||nvidia"` (truthy) —
  corroborate.py:594/603 has no emptiness guard (the multiset tier DOES:
  `if mk[0]` at :642/:647). 0 empty titles in today's board/signals, so
  latent. Guard `if not key or key.startswith("||"): continue`.

## Verdict
P0×1, P1×1, P2×4, P3×6. The three-tier join is deterministic (proven
byte-identical across double-calls, reversed input order, separate processes
and PYTHONHASHSEED 0/1/987654321) and its multiset tier is correctly built,
strictly tighter than the canonical verbatim predicate on tokens, and
legitimately empty on this data (0 collisions in its 311×413 addressable
corner; 0 dangerous multiset-equal/verbatim-false pairs board-wide). But the
COMPOSITION is broken exactly as Wave A reported — and not wholly: the P0
explains symptom 1 entirely and 50/54 of symptom 2, while **4 of the 54
misattributions (9 post-fix) require a SECOND, distinct fix** (the
reqId-bearing-card guard the watch already has), and symptom 3's "~35" is a
7× overcount (true recovery: 5 rows, 1 verbatim-correct; true cost: 31 rows
correctly relabeled no_match). The regen instability A1 observed is NOT
nondeterminism: proven by git-vintage experiment to be details.jsonl
last-wins startDate drift (90 keys, all corrected-later; JR2024968 = compound
2-key drift JR1996987+JR2024972; JR2013322 = own-key drift) reshuffling the
greedy proximity race inside job_key collision families. The reqId tier's
first-wins ships stale data on 19 of 56 multi-claimant reqIds (14 with wrong
applicant counts, worst 113d/25-vs-81) under a tie-break rule no design doc
ever specified.

## What I checked and found CLEAN
- **Reproduction fidelity**: re-implementation of the join composition
  (exp1) equals the shipped CSV's matched set/method counts/dup-URL count
  exactly at BOTH git vintages (1,095 = 695 + 400 / 50 dup URLs; and at
  79d1f27: JR2024968 matched-title card 4460679395, JR2013322 matched-title
  card 4451451918 — matching that commit's shipped CSV rows).
- **Determinism/idempotence (re-dispatch, exp9)**: identical output across
  double-run, REVERSED signal order, separate processes under PYTHONHASHSEED
  0 / 1 / 987654321 (md5-identical canonical dumps of reqId join, title
  join, and population). Sort key is a total order over distinct (cid, rid);
  `id(rec)` fallback never fires on real data. Same inputs ⇒ same output —
  confirmed empirically, not assumed.
- **Input-channel isolation (exp1/exp2)**: signals.jsonl, list.jsonl,
  li_index.jsonl and title_search state are byte-identical between 79d1f27
  and HEAD — the li_index-card-order and signals-vintage hypotheses for the
  regen flip are DISMISSED; the only drift vector is details.jsonl last-wins
  (90 startDates, 5 locations).
- **join_by_req_id blocked-skip (B5)**: corroborate.py:542-543 skips
  STATUS_BLOCKED; pinned by test_corroborate.py:226-241. All 1,465 live
  signals are `matched` today, so the path is code+test verified only.
- **Foreign-reqId exclusion from the reqId tier**: `rid in req_ids` filter
  (corroborate.py:544-545) + test_foreign_req_id_serves_nobody
  (test_corroborate.py:640-652). 5 foreign signals today, 0 reqId-joined.
- **join_by_title ranking rule matches its docstring**: location-overlap
  (False<True) → date-proximity asc (unknown=9999 ranks last) → newer card
  first (−ord) → cid → rid; dateless cards rank after dated ones at equal
  proximity. All pinned by TestJoinLocationTiebreak (5 tests).
- **Multiset tier (C3) construction + safety (re-dispatch census, exp7)**:
  sees only unconsumed pairs; same greedy 1:1; seniority-set guard EXISTS
  (:650-652) and blocks seniority-mismatched pairs; **multiset-equality
  implies verbatim_match on the entire live cross product (1,663 pairs, 0
  violations)**; 0 collisions in the addressable corner (311×413); 0 live
  titles with empty title_tokens (the only structural corner where the
  implication fails). Synthetic reachability re-confirmed: word-order and
  punctuation-variant pairs fire with match_tier="multiset" (6 unit tests).
- **match_tier stamp path intact (A4 re-verified)**: corroborate.py:665 stamps
  a copy; board_dump.py:1066-1068 maps it to matchMethod "titleMultiset";
  `_derive_csv_row` emits sig["match_method"] (board_dump.py:935). The 0 count
  is input emptiness, not a lost stamp.
- **join_population parity TODAY (re-dispatch run, exp8)**: exact set equality
  with the shipped CSV matched AND no_match sets (1,095/1,095 sym-diff 0;
  311/311 sym-diff 0); both call paths build req_dates/req_locations
  identically (verified line-by-line); titlesearch probe population = 310 of
  the 311 current no_match reqs carry terminal state; the 1 exception
  (JR2013322) is the P1 done-gate row with a now-proven drift mechanism, not
  a population-parity break.
- **blocked_join cross-contamination**: blocked signals are disjoint from
  `matched` (status filter at board_dump.py:1030-1031), so blocked cards can
  never ride the reqId/main-title tiers; blocked_join consulted only when both
  are absent (:1069). B5 status surface preserved through finish.
- **Greedy knife-edge is symmetric and small**: ±3-day uniform jitter on all
  req_dates flips 8-13 rows per trial (~1% of matched rows) — the observed
  4-flip regen delta is within this structural sensitivity; no evidence of
  pathological cascades.
- **Test suite**: tests/test_corroborate.py + tests/test_s9_titlesearch.py —
  82 passed. Multiset tier has 6 targeted tests; population parity has a unit
  test; the join-level gaps are the P0/P1 composition and guard (no test pins
  cross-tier card reservation — the tiers are only tested in isolation).
