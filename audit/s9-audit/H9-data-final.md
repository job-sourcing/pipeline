# Data-final spot-check (S9-H9) — 25-row end-to-end trace + independent aggregate recount of CSV v2.4

Verifier: independent, READ-ONLY. Data: `ingest/data/workday/` +
`ingest/data/board_watch/` as shipped after the fix wave (CSV v2.4,
dumpDate 2026-09-16, post-regen 4d33981). Method: python3 one-liners/
scripts re-deriving every rule from the raw artifacts (list → details
last-good-view → signals/li_index → CSV → watch/reposts), plus a re-run
of `corroborate.compose_join` with finish's exact inputs. Nothing
outside `audit/s9-audit/` (this file) and the worklog was written.

## Findings

### [P2] JR2022552 — the known 1-row stale-detail escape: CONFIRMED still present in the final v2.4 (classification upgraded from H4's P3, concurring with A8)
- Data evidence: CSV row JR2022552 ships `startDate=2026-09-09`,
  `postingAgeDays=7`, `censored=false`, `earliestEvidenceDate=2026-09-09`,
  `lastResetDate=2026-09-14`, `firstSeenDate=2026-09-13`, status
  `no_match` (ts `no_card`, terminal — honest). `details.jsonl` holds
  exactly ONE record for the req (fetched ~09-13, `postedOn "Posted 4
  Days Ago"`, startDate 09-09) — never re-fetched. The watch measured a
  label regression 09-15T05:11Z ("Posted 5 Days Ago" → "Posted Today")
  with `new_startDate=2026-09-14` (reposts.jsonl, confidence `label`),
  and the watch state's `last_startDate` is 2026-09-14. Recount: of the
  72 rows with a non-empty watch `last_startDate`, JR2022552 is the
  ONLY one contradicting the CSV startDate (1/1,406).
- Impact: #6/#7 are provably wrong on a live row (current-vintage age
  is 2d, not 7d); #42/#33 remain honest existence floors (the req WAS
  on-market since 09-09), and #37 makes the incoherence
  consumer-visible — a mitigation, not a fix. Root cause unchanged: the
  details staleness/refetch predicate keys on the similarJobs list
  only, so a repost between detail fetch and dump escapes.
- Suggested fix (unchanged from A5/H4): extend the details staleness
  predicate to list-label regression vs the detail record's label (or
  compare fetch era to `list.status`); until then it stays a known
  1-row residual. Classification: P2 — a correctness bug reachable in
  normal operation (any repost in the fetch window), currently bounded
  to 1 row, mitigated by #37; NOT a regression of the claimed fix-wave
  state (CONTEXT/spec both carry it as a known residual).

### [P3] (known, H4) no_match rows ship `applicantCensored="false"` (not `""`) with empty `numApplicants` — re-confirmed, documented
- 356/356 no_match rows: `applicantCensored=false`, `numApplicants=""`.
  The recompute rule over (num, label) yields "unknown" for a missing
  count; the code ships `"false" if sig else ""` and the synthetic
  `{"status": "no_match"}` signal is truthy. On matched rows the
  recompute holds 1,050/1,050. Already documented in
  `docs/csv-v2-spec.md` §3 ("empty #24 disambiguates") — the residual
  is a spec'd behavior choice, mildly misleading for consumers
  filtering `applicantCensored=="false"` for exact counts.

### [P3] (known, H2/H6) hit-carrying no_match rows: every non-join is mechanically explained — 0 unexplained; state-file evidence-class wart corroborated from the CSV side
- 65 of the 356 no_match rows carry a terminal `hit_new`/`hit_indexed`
  probe (45 + 20). Independent census of every recorded probe hit:
  foreign-jr (the card's `job_req_id` names ANOTHER requisition — it
  legitimately serves that req or nobody) explains 55 reqs;
  sibling-consumed 1:1 (the verbatim card joined a same-titled sibling)
  10 reqs; non-verbatim recorded hit (the `mark_indexed=True`
  known-card branch bypasses the company+verbatim filters — H2 P3, H6
  live-quantified 17/33 hit_indexed lines) 6 reqs. **0 UNEXPLAINED** —
  no no_match row silently lost a card it should have joined. All hit
  cards were indexed and signal-fetched (0 hit_new cards left
  un-fetched), so no "card found but never corroborated" holes.
- Not CSV-facing (hit_indexed and no_card gate `no_match` identically
  at finish); affects only state-file consumers/statistics.

## Verdict
0 P0 · 0 P1 · 1 P2 · 2 P3 (both P3s pre-known; the P2 is the
pre-known 1-row residual, upgraded on A8's reasoning). **The shipped
CSV v2.4 matches the claimed final state on every checked surface:
25/25 sampled rows pass 546 end-to-end checks with 0 mismatches, every
claimed aggregate recounts exactly, and all join invariants hold on a
full-population recompute.** No new data defects.

## What I checked and found CLEAN

**1. 25-row stratified random trace (seed 20260916) — 25/25 PASS, 0 mismatches.**
Procedure: `random.seed(20260916)`; strata sorted by reqId; proportional
draw 12 `matched/reqId` + 6 `matched/title` + 7 `no_match` (populations
722/328/356). Per row, checked against the RAW artifacts (not the CSV):
list row (url, postedOn), detail record via an independent re-implementation
of the last-good-view loader (title, startDate, primaryLocation,
locations ";"-joined, nLocations, similarJobsCount, hiringOrg), the exact
joined signal record from a re-run of `compose_join` (linkedinUrl,
numApplicants, applicantLabel, linkedinPostedDate, corroboratedOn — also
located verbatim in signals.jsonl by fetched_at), the li_index card
(url/id/title/date), matchMethod logic, and every derived timing column.
25 checks per reqId row, 27 per title row, 12 per no_match row = 546
checks, 0 failures.

| stratum (n) | reqIds traced | verdict |
|---|---|---|
| matched/reqId (12) | JR2005705, JR2013152, JR2015175, JR2017905, JR2020746, JR2021002, JR2021693, JR2022754, JR2023669, JR2024686, JR2024965, JR2025167 | 12/12 ✓ |
| matched/title (6) | JR2022177, JR2022632, JR2022959, JR2023153, JR2023962, JR2024363 | 6/6 ✓ |
| no_match (7) | JR2015047, JR2017176, JR2017380, JR2017843, JR2021297, JR2022626, JR2024816 | 7/7 ✓ |

Per-row rule outcomes (all 25): `postingAgeDays == dumpDate − startDate`
✓; `earliestEvidenceDate == min(startDate, linkedinPostedDate)` ✓;
`crossSourceRepostEvidence` = reqId/title only when li STRICTLY predates
start ✓; `firstSeenDate == watch first_seen` ✓ (25/25 from the watch, 0
fallback); `applicantCensored == recompute(num, label)` ✓ on all matched
rows; `matchMethod`: every reqId row's signal `job_req_id == reqId`;
every title row passes `verbatim_match` on BOTH the list title (the join
input) and the shipped detail title, with signal `job_req_id ∈ {"", rid}`
(no foreign jr).

**2. Independent aggregate recount — every claim matches.**

| metric | claimed | recounted | ✓ |
|---|---|---|---|
| CSV rows / columns | 1,406 / 44 | 1,406 / 44 | ✓ |
| corroborationStatus | 1,050 / 356 / 0 / 0 | matched 1,050 · no_match 356 · blocked 0 · not_checked 0 | ✓ |
| matchMethod | 722 / 328 / 0 | reqId 722 · title 328 · titleMultiset 0 ("" ×356) | ✓ |
| duplicate linkedinUrls (matched) | 0 | 1,050 URLs, 1,050 distinct | ✓ |
| crossSourceRepostEvidence | 125 (81+44) | 81 reqId + 44 title; 20 same-day boundary rows correctly bare | ✓ |
| applicantCensored | 456 / 950 | true 456 (= 357 floor-25 + 99 cap-200) / false 950 (incl. the 356 documented no_match rows) | ✓ |
| similar_edges | 6,644 | 6,644 lines | ✓ |
| firstSeenDate from watch | 1,406 | 1,406/1,406 == watch first_seen; 0 == dumpDate; dist 09-09×1,299 / 09-10×20 / 09-13×65 / 09-14×8 / 09-15×14 | ✓ |
| lastResetDate | 10 | 10 filled = exactly the 10 reqs with a measured `new_startDate` event; last-event-wins map matches 10/10; 0 filled without event | ✓ |
| li_index / signals | 1,502 / 1,502 | 1,502 = 1,009 list + 493 titleSearch; 0 dup ids/urls; signals 1,502 records = 1 per card (0 refetches), 814 carry job_req_id | ✓ |
| reposts / watch state | 37 / 1,406 | 37 events (10 with measured new_startDate) / 1,406 rows | ✓ |
| report.txt | — | every line matches the recount (rows, details 1,406, descriptions 1,406, startDate 1,406, signals 1,050/356/0/0, edges 6,644, facets 7/190, tag coverage 1,406/1,406) | ✓ |

**3. Full-population join recompute (bonus beyond the 25):** re-ran
`corroborate.compose_join` with finish's exact inputs (postings = list
titles, req_dates/req_locations from the last-good detail view,
company "NVIDIA") and re-derived every row's signal the way
`phase_finish` does. Across ALL 1,406 rows: 0 mismatches on status,
matchMethod, linkedinUrl, numApplicants, applicantLabel,
linkedinPostedDate, corroboratedOn. Tier invariants: 0 reqId-method
rows whose signal `job_req_id ≠ reqId`; 0 title-method rows failing
`verbatim_match` (vs the list title — the join's input); 0 title-method
rows with a foreign `job_req_id`; every matched card present in
li_index (0 dangling). Also 0 rows failing the evidence / earliest /
postingAge / daysOnMarket(==dumpDate−earliest) / daysOnMarketBasis
rules, and `matchMethod`-set ⟺ `matched` on all rows.

**4. no_match honesty (check 3): 10 random no_match rows (fresh
seed 20260916) — 10/10 terminal (8 no_card, 2 hit_new), every probe
answered.** The 2 hit_new rows (JR2025082, JR2014640) had their probe
card indexed AND signal-fetched; the card's `job_req_id` names a
different requisition (JR2022903, JR2005608) which the card serves —
the foreign-jr guard correctly keeps it off this req. Plus the census
above: all 65 hit-carrying no_match reqs mechanically explained, 0
unexplained, 0 never-fetched probe cards. ts meta `{done: true, probed
852, terminal 852, population 356, unprobed 0}` matches the file; ts
state 852 lines (516 hit_new / 33 hit_indexed / 303 no_card), 0
duplicate reqIds; 0 unprobed no_match (the per-req gate holds).

**5. Other clean cross-checks:** unique reqIds 1,406 (0 dups); all
details settled (1,406/1,406, 0 detailError rows, 60 settled-but-
departed extras harmless in the append-only store); repostCount>0 on
153 rows, applicationDeadline 1,391, endDate 43 — all match spec §1
notes; censored column 1,210 true / 196 false (startDate < watch seed
2026-09-09 or missing ⇒ true); matched 1,050/1,406 = 74.68% ≈ the
claimed 74.7% honest rate; dateDeltaDays == li − start on all matched
rows; **JR2013322** (A4's emblematic unprobed-`no_match` case) now
ships `matched` (title) with coherent timing (startDate 09-14,
li 09-09 → evidence `title`, lastResetDate 09-14) — the cd12bc3
per-req gate + re-probe resolved it.
