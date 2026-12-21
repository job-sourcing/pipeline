# A4 — Join correctness: the matched=1,095 join (independent reimplementation + adversarial verification)

Assignment: S9-A2 (read-only auditor). Scope: the reqId/title/multiset join that
produced matched=1,095, its finish-time matchMethod derivation, 1:1 invariants,
verbatim-predicate audit of all 400 title rows, and open questions (a) C3
multiset zero-yield and (d) 1:1 theft.

Method: I reimplemented the ENTIRE join from scratch in /tmp (own tokenizer,
own `job_key`, own greedy tiers — no import of `jobsearch` for the diff), from
the raw inputs only (list.jsonl, details.jsonl last-wins, signals.jsonl,
li_index.jsonl), then diffed per-reqId against the shipped CSV. Cross-checks
ran the SHIPPED `corroborate` functions. Nothing in the repo was modified.

## Reimplementation diff result

| Check (per reqId, n=1,406) | Shipped CSV | Independent reimpl | Diff |
|---|---|---|---|
| matched set | 1,095 | 1,095 | **0** |
| matchMethod=reqId | 695 | 695 | **0** |
| matchMethod=title | 400 | 400 | **0** |
| matchMethod=titleMultiset | 0 | 0 | **0** |
| linkedinUrl chosen per matched row | — | — | **0 disagreements** |
| numApplicants per matched row | — | — | **0 disagreements** |

The shipped join is fully deterministic and exactly reproducible from the raw
inputs (order-dependent parts — `join_by_req_id` first-wins, greedy sort keys
`(not overlap, proximity, -card_ord, card_id, req_id)` — are stable).

## Findings

### [P0] Cross-tier 1:1 violation: 50 LinkedIn cards are attributed to TWO rows each; 54 title rows carry a card that provably belongs to a different requisition
- Evidence (code): `scripts/board_dump.py:1042-1046` computes `sig_by_req =
  join_by_req_id(matched, req_ids)` and then calls `join_by_title(matched, …)`
  over the **same full signal list** — nothing removes the 695 reqId-consumed
  cards (nor the 77 duplicate-reqId loser claimants) from the title-tier pool.
  `ingest/jobsearch/corroborate.py:593-598` builds `by_key` from every signal
  with no reservation parameter; the greedy `used_cards` (L619-626) only knows
  about cards consumed *within* `join_by_title`. The C3 multiset tier has the
  same hole (`corroborate.py:636-643` — excludes only the job_key tier's
  `used_cards`; proven reachable synthetically, see open-question (a) T5).
- Evidence (data): 50 URLs appear on exactly 2 matched rows each (100 rows);
  every group is one `reqId`-method row + one `title`-method row (0 reqId+reqId,
  0 title+title — within-tier greedy 1:1 works). For **all 50** title rows the
  card's own `job_req_id` names the *other* row's requisition, e.g. card
  4453612152 ("Enterprise AV Design and Collaboration Engineer", 109
  applicants, embeds `JR2022903`) is shipped on BOTH JR2022903 (reqId) and
  JR2025082 (title). 4 further title rows (JR2018101, JR2022280, JR2024491,
  JR2010271) carry *loser-claimant* cards that embed another req's id (second
  postings whose reqId race was lost first-wins) — **54 provably misattributed
  rows total** (13.5% of title rows, 3.8% of the CSV). 13 of the 100 dup rows
  carry `crossSourceRepostEvidence` (10 title-method rows: wrong-card dates
  feeding `earliestEvidenceDate`/`daysOnMarketBasis=startDate+linkedin`).
- Why it matters: the CSV contract (`linkedinUrl` = "matched LI posting" for
  THE req; S7-A2 finding B: "one LinkedIn signal describes ONE LinkedIn
  posting") is violated; 54 rows ship another requisition's
  URL/applicants/date, and 10 ship repost evidence derived from the wrong
  card. This is the S7 N:1 fanout class resurfacing *across* tiers. It is
  pre-existing (same call shape since S7) but amplified by S9's reqId growth
  (63 → 695 winners in the title pool).
- Suggested fix (concrete): give `join_by_title` a `reserved_cards:
  Optional[set]` + `prejoined_reqs: Optional[set]` parameter; in
  `phase_finish` (and `join_population`, corroborate.py:672-691, which shares
  the shape) pass the reqId join's consumed card ids — winners AND all other
  claimants of board reqIds — and restrict the title-tier postings to reqs
  not in `sig_by_req`. Simulated impact of the full fix on this data: matched
  1,095 → 1,069 (695 reqId + 374 title), **0 dup URLs, 0 provable
  misattributions**, +5 rows newly matched (cards freed from discarded
  assignments), 53 rows change card (26 of them away from provably-wrong
  cards), 31 rows correctly lose a match that only existed via another req's
  card. Minimal variant (reserve winners only): 400 → 353 title rows, 0 dups,
  but the 4 loser-claimant rows survive — prefer the full fix.

### [P2] Greedy waste: 652 title-tier assignments are discarded at finish; 149 non-echo cards consumed by reqId-matched reqs starve title-only reqs
- Evidence: `corroborate.join_by_title` runs over ALL 1,406 postings; 652 of
  its 1,052 assignments go to reqs that already have a reqId match and are
  dropped at `board_dump.py:1063` (`title_join.get` only consulted when
  `sig_by_req` misses). 503 of those are echoes (same card as the reqId join);
  **149 are different cards no row ever displays**. Under clean semantics 5
  currently-`no_match` reqs would match (e.g. JR2016368 'Senior Validation
  Engineer' ↔ card 4410873497 'Senior Validation Engineer', no reqId, F1=1.0)
  and 53 rows would get closer cards.
- Why it matters: recall loss + hidden order-dependence; the same root cause
  as the P0 (fix once, both go).
- Suggested fix: as above (restrict title-tier postings to non-reqId reqs).

### [P2] 115/400 title-matched pairs (28.8%) FAIL the design's own verbatim predicate; 1 seniority mismatch; 23 rows fail both F1 and location plausibility
- Evidence: recomputed token-F1 + seniority-set equality (design-s9 §C1
  predicate) between the list-row title and the matched card title for ALL
  400 title rows: 285 pass fully; **115 have F1 < 0.95** (histogram: 11@0.4,
  18@0.5, 21@0.6, 32@0.7, 15@0.8, 18@0.9, 285@1.0); 1 seniority mismatch
  (JR2024196 'Senior Technical Marketing Engineer - DSX Content Strategy' ↔
  card '…- Datacenter Networking', F1=0.57); 31 rows have no req↔card location
  overlap even with state-code↔name mapping, 23 of which also fail F1 (e.g.
  JR2024825 'Senior SW Eng - Distributed Systems' ↔ card '…GPU Local AI
  Platform', req WA-Remote vs card Santa Clara CA, F1=0.43). 54 of the 115
  are the provably-wrong rows of the P0; the other 61 are unproven
  sibling-stem matches from the dash-stripped `job_key`
  (`sources/linkedin_guest.py:85-101` strips ` - <everything>`).
- Why it matters: the broad title tier is a documented tradeoff (design §1,
  S7-V1), but the shipped magnitude (29% of title rows failing the
  GT-calibrated predicate the same design ships in `verbatim_match`) is
  disclosed nowhere (report.txt/coverage docs). Anyone consuming
  `matchMethod=title` as "verbatim cross-post" is misled for ~1 in 3.5 rows.
- Suggested fix: (a) apply `verbatim_match` as an acceptance guard on
  title-tier assignments (with the P0 fix, the residual failing set shrinks
  to ~61); or at minimum (b) report the failing fraction in the coverage
  report; (c) add the state-code↔name equivalence to
  `corroborate._location_tokens` (L280-286) so 'US, CA, Santa Clara' overlaps
  'California, United States' — today the location tiebreak is blind to its
  own board's location format.

### [P2] `join_by_req_id` first-wins ships stale applicant counts when a fresher duplicate claimant exists
- Evidence: `corroborate.py:541-546` keeps the FIRST signal per reqId in
  signals.jsonl order (= li_index order: list-era cards before titleSearch-era
  cards). 56 reqIds have 2+ claimants (second postings). No winner is closed
  (0 closed signals at all), but 3 winners are 36-113 days staler than an
  available claimant of the SAME reqId: JR2001098 ships 25 applicants from a
  2026-05-16 card while a 2026-09-06 card of the same reqId shows 81; JR2022543
  ships 45 (08-07) vs 62 (09-12).
- Why it matters: the CSV's numApplicants/corroboratedOn for those rows
  describe a months-old posting of the req; order-dependent (a re-fetch that
  reorders li_index flips the winner).
- Suggested fix: rank same-reqId claimants by `linkedin_posted_date` desc (or
  `fetched_at` desc) instead of file order; keep first-wins only as the
  final tiebreak.

### [P3] Multiset tier would inherit the cross-tier hole (latent, currently unreachable)
- Evidence: `corroborate.py:636-643` — the C3 pool excludes only the job_key
  tier's `used_cards`, not reqId-consumed cards. Synthetic T5: a card joined
  by reqId to req A also multiset-joins req B and is stamped
  `match_tier: multiset` → would ship a `titleMultiset`-labeled duplicate URL.
  Zero rows on current data (tier yielded nothing), so latent only.
- Suggested fix: fold into the P0 fix's `reserved_cards` parameter (one code
  path, both tiers).

## Open-question adjudications

### (a) C3 multiset tier zero-yield: REACHABLE + CORRECT at unit level, LEGITIMATELY EMPTY on this data — no bug
- Unit level (run against the SHIPPED `corroborate.join_by_title`):
  - T1 word-order variant "Senior Software Engineer, CUDA" ↔ "CUDA Software
    Engineer, Senior" → joins, `match_tier: multiset` ✓
  - T2 punctuation variant "…Engineer - Tegra" ↔ "…Engineer, Tegra" (the
    design's own example) → joins via multiset ✓
  - T3 seniority guard (senior vs staff, multiset-equal) → correctly blocked ✓
  - T4 job_key twin + multiset twin compete for one card → job_key tier wins ✓
- Real data: 43 (req, card) pairs are multiset-equal + seniority-equal but
  job_key-DIFFERENT. Their fates: 15 pairs req-unmatched but card already
  consumed by the title tier (e.g. ten 'Senior Mixed Signal Design Engineer'
  reqs vs card 4395483256 'Senior Mixed-Signal Design Engineer', consumed by
  JR2013975); 8+6 pairs where the req got a reqId match; 8+6 where the req got
  a title match. **The only corner the tier can join — req unmatched AND card
  unconsumed — has 0 pairs.** Hence 0 rows, correctly.
- The match_tier stamp is NOT lost: `corroborate.py:665` stamps
  `match_tier: "multiset"`; `board_dump.py:1066-1068` maps it to
  `titleMultiset`; my reimplementation (which derives labels the same way)
  reproduced the shipped labels exactly.
- The GT's "~0.3% expected yield" was a mis-derivation: it came from job_key
  equality being 99.7% among the 318 reqId-joined GT pairs — but those pairs
  join by reqId regardless of job_key; the multiset tier's addressable
  population (no reqId signal AND no job_key twin AND card unconsumed) is a
  different, here-empty set. Recommend correcting the expectation in the
  design doc, not the code.

### (d) matchMethod finish-time derivation / 1:1 theft: derivation is faithful; theft is REAL but cross-tier, not tier-internal
- Derivation: `board_dump.py:1056-1068` — `sig_by_req` first (label `reqId`),
  then `title_join` (label `title`/`titleMultiset` by `match_tier`), then
  blocked join, then the no_match/not_checked gate. Reproduced exactly; no
  title row had a reqId-exact signal for its own reqId (**0 cases** — reqId
  always wins when it exists; the 5 signals with off-board reqIds belong to
  genuinely departed reqs, no fuzzy-format near-misses, and none of their
  cards appear in the CSV).
- Theft found (the inverse direction): 54 rows display cards that provably
  belong to other requisitions — 50 reqId-tier winners double-attributed via
  the title tier + 4 loser claimants (the P0 above). Plus 149 cards wasted by
  discarded assignments (P2) and 3 stale first-wins picks (P2). Within each
  tier the greedy 1:1 holds (0 title+title / 0 reqId+reqId duplicate URLs).

## Verdict
P0 ×1, P1 ×0, P2 ×3, P3 ×1. The join is exactly reproducible and its method
labels are faithful, but the shipped CSV violates the 1:1 contract across
tiers: 54 rows carry another requisition's LinkedIn card (50 of them on a
URL shared with the card's true row), which is wrong-data-shipped; one
parameter-plumbing fix in `join_by_title` + its two callers removes all of it
at a cost of 26 net matched rows (1,095 → 1,069, correctly).

## What I checked and found CLEAN
- **Full independent reimplementation** (own tokenizer/keys/tiers, raw inputs
  only): matched set, per-row matchMethod, linkedinUrl and numApplicants all
  **bit-identical** to the shipped CSV (1,095/695/400/0; 0 diffs on 1,406
  rows). The join is deterministic — no hidden run-to-run state.
- Hand-rolled verbatim predicate (from the design doc text) agrees with the
  shipped `corroborate.verbatim_match` on 2,000 random title pairs (0
  mismatches); implementation matches the doc (F1 ≥ 0.95 over
  `[a-z0-9]{2,}` tokens minus TOKEN_STOPWORDS + seniority-set equality).
- `li_index.jsonl`: 1,465 unique ids and unique urls; every signal id is in
  the index; every CSV linkedinUrl maps to exactly one card; the
  url→card→signal trace reproduces the CSV's numApplicants and
  linkedinPostedDate on all 1,095 matched rows (0 mismatches).
- Within-tier 1:1: no URL on 2+ title rows; no URL on 2+ reqId rows; the
  title tier's `used_cards` and reqId tier's one-record-per-req both hold.
- `join_by_req_id` blocked-signal exclusion is moot-but-correct (0 blocked
  signals; 1,465/1,465 matched); `join_population` (titlesearch parity
  helper) uses the same join shape and inputs as finish — parity holds.
- Off-board reqId signals (5): all genuinely departed reqs (no
  numeric-fuzzy board equivalents); none of their cards reached the CSV.
- Multiset tier unit behavior (T1-T4 above) and the match_tier→titleMultiset
  stamp path (corroborate.py:665 → board_dump.py:1066-1068).
- Headline derivations reproduce the snapshot: corroborationStatus
  matched=1,095 / no_match=311 / not_checked=0 (finish gate held:
  title_search meta done=true); daysOnMarketBasis 144 startDate+linkedin /
  1,262 startDate; crossSourceRepostEvidence 144 = 82 `reqId:` + 62 `title:`;
  earliestEvidenceDate consistent with its derivation rule on all 1,406 rows
  (0 violations).
- details.jsonl last-wins semantics (2,766 lines, 1,466 unique reqIds — 60
  off-board extras harmlessly ignored) replicated and confirmed.
