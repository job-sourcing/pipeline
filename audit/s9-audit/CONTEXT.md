# S9 Audit Round — Shared Context (read this first)

You are one of MANY independent auditors reviewing the job-sourcing-research
pipeline after a major feature round (S9 "titlesearch"). Work READ-ONLY.
Write your findings to your assigned file under audit/s9-audit/ (the
orchestrator gave you the filename). Severity taxonomy: P0 = data-loss /
wrong-data-shipped / contract violation; P1 = correctness bug reachable in
normal operation; P2 = robustness gap / misleading output / test gap on a
critical path; P3 = cosmetic / docs / naming.

## What just changed (S9, 2026-09-15) — the highest-risk surface
1. `ingest/jobsearch/corroborate.py`: NEW canonical predicate API
   (title_tokens, token_multiset_key, verbatim_match, li_location,
   join_population) + provider.search_title (one-page exact-title guest
   search; empty page ⇒ CorroborationBlocked 'blocked_empty') + NEW third
   join tier in join_by_title keyed on token multiset (match_tier:
   'multiset' stamp).
2. `scripts/board_dump.py`: NEW --phase titlesearch (state: {out}.
   title_search.jsonl; terminal statuses ONLY = hit_new|hit_indexed|
   no_card; blocked/error retried; circuit breaker TITLE_SEARCH_BREAKER;
   completion meta {out}.title_search.meta.json) + finish gate (incomplete
   titlesearch ⇒ unprobed reqs ship not_checked, never no_match) + CSV v2.3
   columns #42 earliestEvidenceDate / #43 crossSourceRepostEvidence +
   --refetch-similar (staleness keyed on the similarJobs LIST).
3. `scripts/gha_board_watch.py`: corroborate_new refactored (_window_match
   helper) + S9 C5 title-search fallback (budget cell, run-level
   TITLE_SEARCH_MAX, lag pass NEVER title-searches).
4. `ingest/jobsearch/sources/linkedin_guest.py`: job_key whitespace
   collapse (also the fetch() ingestion dedup key).
5. Data regenerated (VERIFIED FRESH 2026-09-16, post-backfill commit
   e779756): board 1,406 rows; li_index.jsonl 1,465 cards (source:
   list=1,009, titleSearch=456); signals.jsonl 1,465 (all matched);
   CSV v2.3 = 43 columns, 1,406 rows, matched=1,095 (77.9%) /
   no_match=311 / not_checked=0; matchMethod reqId=695 title=400
   titleMultiset=0; daysOnMarketBasis startDate+linkedin=144 /
   startDate=1,262; crossSourceRepostEvidence 144 rows (82 reqId:,
   62 title:); title_search state 790 rows (hit_new=490 no_card=288
   hit_indexed=12, meta done=true); similar_edges 6,644;
   board_watch reposts.jsonl 14 events.
6. C5 live-validated on GHA run #4 (2026-09-15T05:09Z): "+14 new" →
   window 1/14 → title-search fallback "+4 matches from 13 searches
   (budget 27 left)". Run #5 (+0 new): main call correctly silent;
   "corroborated 1/78" was the lag pass (never title-searches).
7. OPEN QUESTIONS the orchestrator wants adjudicated:
   a. C3 multiset tier: ZERO titleMultiset rows in final CSV — GT
      predicted ~0.3% yield; is the tier reachable + correct (unit-
      level) but legitimately empty on this data, or is there a bug
      (e.g. title tier consumes everything, ordering, or the
      match_tier stamp lost between join and finish)?
   b. title_search state grew 770 → 790 probes after the port —
      account for the +20 (new board rows re-probed? idempotence?).
   c. crossSourceRepostEvidence grew 102 → 144 rows after the
      similar-backfill-era finish rerun — verify each of the +42.
   d. matchMethod 'title' 400 vs signals lacking match_method —
      finish-time derivation is the single source of truth; check
      reqId-exact signals that LOST to title rows (any 1:1 theft?).

## Repo map (audience guide)
- ingest/jobsearch/ = the library (sources/, corroborate.py, workday logic
  in sources/workday.py); scripts/ = stateful CLI phases (board_dump.py,
  gha_board_watch.py) writing JSONL checkpoints under ingest/data/.
- B5 = "blocked ≠ no_match" — every status surface must distinguish
  retryable (blocked/blocked_empty/error/not_checked) from terminal
  (matched/no_match).
- B2 = pagination steps by CARDS RECEIVED, never fixed steps.
- Design docs: audit/design-s9-titlesearch.md (v2, amended after a 16-
  finding review round); audit/design-board-v2.md (the v2 dump design).
- The live data: ingest/data/workday/nvidia_us_fulltime.* and
  ingest/data/board_watch/*.

## Output contract (your findings file)
```markdown
# <audit name>
## Findings
### [P0|P1|P2|P3] <one-line title>
- File:line evidence
- Why it matters / how reachable
- Suggested fix (concrete)
## Verdict
<count per severity> + <one-line overall>
## What I checked and found CLEAN
<bullet list — negative results matter too>
```
Be adversarial: hunt for the flaw the author missed. Verify claims
against the ACTUAL code and data (run python3 one-liners under ingest/
with sys.path if needed). Do NOT modify any file outside audit/s9-audit/.

## Wave A findings digest (2026-09-16, for later waves — build on, don't re-derive)
CONFIRMED P0 (A1+A2 independently, A3 corroborated): cross-tier 1:1
violation — phase_finish passes ALL matched signals to join_by_title;
corroborate.py join_by_title's used_cards starts empty → 50 cards on 2
rows each (1,095 matched / 1,045 unique URLs), 54 title rows carry cards
whose job_req_id names a DIFFERENT requisition, 11-13 of those carry
contaminated crossSourceRepostEvidence, ~35 no_match rows would match
under composed semantics. Fix direction (A2 simulated): reserve
reqId-tier cards + drop reqId-served reqs from title postings pool →
0 dups, 0 misattributions. If your scope touches the join: verify the
MECHANISM at code level and hunt for ADDITIONAL distinct issues.
CONFIRMED P1 (A4): finish done-gate ts_done shortcut labels unprobed
reqs no_match (JR2013322 never probed, ships no_match) — needs per-req
ts_terminal check.
Other P2s open: firstSeenDate=dumpDate despite watch first_seen;
applicantCensored not projected to CSV; applicationDeadline stale-floor
semantics; 115/400 title rows fail design F1>=0.95 (adjudicate vs
job_key token-stripping); join_by_req_id first-wins staleness; 11/12
hit_indexed ship no_match; refetch-similar predicate unpinned by tests;
failed-refetch error record shadows good record at finish.

## FIX WAVE digest (2026-09-16, for Wave-H verifiers — verify against THIS state)
Commits: cd12bc3 (P0 unified composition + verbatim guard + entity +
freshest-reqId + per-req gate), 362ad7b (watch back-sync: 37 repost
events, state 1,406), 852bb5f (watch: backlog from current rows +
first_seen + C5 fixes), e5def90 (facets fingerprint + coverage line),
763dffd (docs + docs/csv-v2-spec.md), 9289e50 (sources: soft-wall
retryable + caption-anchored parse + info:{} error-shape + adaptive
pagination + clean_html unescape), 81a9757 (details last-good-view +
fetched_at + rc + B7 tail guard + ts strike cap + flush order +
hit_indexed via mark_indexed), 9ed96cb (CSV v2.4), 826ff35 (li_location
Remote), 4d33981 (foreign-jr guard + FULL REGEN).
DATA: CSV v2.4 = 1,406 × 44; matched 1,050 (74.7% HONEST — was 1,095
with 54 provably-misattributed + ~115 specialization-confused);
no_match 356; not_checked 0; reqId 722 / title 328 / multiset 0;
li_index 1,502; ts state 852 terminal (hit_indexed now emitted: 21 in
the re-probe round); signals 1,502. INVARIANTS all green: 0 dup URLs,
0 foreign-jr title rows, 0 verbatim fails, 0 unprobed no_match.
Tests: 1,109 passed / 21 deselected.
