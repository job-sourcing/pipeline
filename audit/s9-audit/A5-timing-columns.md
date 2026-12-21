# A5 — Timing/Age/Re-post Column Audit (S9-A3)

Scope: full-population recomputation (not sampling) of `postingAgeDays`,
`dateDeltaDays`, `daysOnMarket`, `daysOnMarketBasis`,
`earliestEvidenceDate`, `crossSourceRepostEvidence` for ALL 1,406 rows of
`ingest/data/workday/nvidia_us_fulltime.csv` (CSV v2.3, dumpDate
2026-09-15), plus the crossSourceRepostEvidence 102→144 accounting (OPEN
QUESTION c), off-by-one/timezone review, and the three-repost-signals
cross-check.

Method: independent formula implementation (never calling
`_derive_csv_row`) fed by the same raw inputs finish uses
(list/details/signals JSONL + the repo's join functions — the join itself
is A4's scope; every evidence hunt was ALSO run CSV-direct, join-free).
Old CSV extracted via `git show e779756^:ingest/data/workday/…csv`.
Scratch: /tmp/s9a3_*.py. Read-only except this file + worklog.

## Findings

### [P2] 11 of 62 `title`-evidence rows: the timing floor was moved by a card that provably belongs to ANOTHER requisition
- File:line evidence: `scripts/board_dump.py:1042-1046` — `phase_finish`
  runs `join_by_title` over ALL `matched` signals and ALL postings;
  cards already consumed by the reqId tier are NOT excluded
  (`corroborate.py:618-626` — `used_cards` is per-call). Data: 11 rows
  (JR2014978, JR2023944, JR2020348, JR2024825, JR2018101, JR2025082,
  JR2018693, JR2025616, JR2025158, JR2017843, JR2018255) are
  title-matched to cards whose own `job_req_id` names a different
  ON-BOARD req; 10 of those 11 cards are ALSO stamped on their true
  req's row via the reqId tier (e.g. JR2018255 title←card w/4439497043
  which is JR2021098's reqId card). Net effect on my columns:
  `daysOnMarket` floor shifted +1…+11 days (e.g. JR2025158 +11d,
  JR2025082 +8d) by a foreign requisition's card date, and
  `crossSourceRepostEvidence=title` asserts suggestive repost evidence
  that is KNOWN-invalid (not merely unconfirmed).
- Why it matters / reachability: the cross-tier card duplication is
  real and quantified — 1,095 matched rows carry only 1,045 distinct
  linkedinUrls (50 urls × 2 rows; S7-V1 had verified 478/478 DISTINCT
  in the v2.0 era). The v2.2 titlesearch pool growth (456 new cards,
  incl. second-postings of already-matched reqs) made the leak visible;
  the design doc §1 expected second-postings to yield "no new row".
  `corroborate.join_population` (corroborate.py:684-691) has the same
  leak (`setdefault` guards the req side only), so titlesearch/finish
  parity is preserved — both inherit it. Tag says "title" (suggestive)
  per the documented contract, so this is not wrong-data-shipped — but
  the honest floor for these 11 rows was `startDate`.
- Suggested fix: seed `join_by_title`'s `used_cards` with the
  reqId-tier-consumed card ids in `phase_finish` and `join_population`
  (one line each); minimal timing-side mitigation: in
  `_derive_csv_row`, suppress the evidence tag + floor when
  `sig["job_req_id"]` is set and != the row's reqId (free
  disconfirmation already in the signal record). Cross-ref OPEN
  QUESTION (d) / A4 (the same duplication also copies
  numApplicants/postedDate across reqs).

### [P3] `crossSourceRepostEvidence` would emit `titleMultiset`, violating the documented `""|reqId|title` contract, once the C3 tier yields
- File:line evidence: `scripts/board_dump.py:886`
  (`repost_evidence = sig.get("match_method") or "title"`) + 1066-1068
  (match_method = "titleMultiset" for multiset-tier joins);
  `CSV_COLUMNS` #43 comment says `""|reqId|title`.
- Why it matters: latent only (titleMultiset=0 rows today), but the C3
  tier is live shipped code (f13269e) and OPEN QUESTION (a) exists
  precisely because its yield is suspicious — if it ever fires, the
  evidence column silently grows a fourth value.
- Suggested fix: map multiset → "title" in the evidence derivation, or
  extend the documented contract before the tier fires.

### [P3] `postingAgeDays` (per-row `date.today()`) vs `daysOnMarket` (frozen snapshot) diverge on a midnight-crossing finish
- File:line evidence: `scripts/board_dump.py:828` (`today =
  date.today()` re-evaluated inside every `_derive_csv_row` call) vs
  829/855/891 (snapshot from `snapshot_date`, frozen at
  `phase_finish` start, line 1054/1090).
- Why it matters: a finish that crosses midnight produces rows where
  `postingAgeDays` = `daysOnMarket`+1 for the post-millisecond slice —
  internally inconsistent columns. Unreached this run (finish 08:01,
  single process, verified: all 1,262 startDate-basis rows have
  postingAgeDays == daysOnMarket). The test comment at
  test_board_dump.py:1056-1062 documents the epoch split deliberately,
  but mid-run crossing was not considered.
- Suggested fix: derive both from the one snapshot (postingAgeDays is
  "age at dump time" — the snapshot IS the dump date).

### [P3] `dumpDate`/`daysOnMarket` timezone basis = finish machine's LOCAL date; the watch's doctrine is PT — two bases across products
- File:line evidence: `scripts/board_dump.py:1054` (`date.today()`,
  machine-local) vs `scripts/gha_board_watch.py:441-472`
  (`_pt_run_date` — PT, with the empirical proof that Workday
  `postedOn` labels are Pacific-calendar).
- Why it matters: a finish run at 00:30 PT (07:30Z) vs 23:30 UTC dates
  the dump differently → ALL rows' `daysOnMarket`/`postingAgeDays`
  shift together by 1 day (uniform, never per-row; internally
  consistent with dumpDate). `dateDeltaDays`/`earliestEvidenceDate`
  are pure date differences — immune. THIS run: finish 2026-09-15
  08:01 UTC = 01:01 PT — same calendar date in both zones, zero skew;
  and the list phase ran 04:50Z (= 21:50 PT Sep-14), so the freshest
  possible startDate is 2026-09-14 → min postingAgeDays = 1 (no
  zero-day rows) — a coherent story end to end.
- Suggested fix: declare one basis (PT, matching the watch's proven
  doctrine) for dumpDate, or at minimum document the local-clock basis
  in the dumpDate column comment.

### [P3] Stale detail record escapes both the refetch and the censoring net (1 provable row: JR2022552)
- File:line evidence: `scripts/board_dump.py` staleness predicate
  (commit 8297b12: keys on `similarJobs` LIST presence only);
  `censored` rule at 862-863 (startDate vs WATCH_SEED).
- Data: JR2022552 — list label "Posted Today" (list fetched Sep-15
  04:50Z) vs detail label "Posted 4 Days Ago" + startDate 2026-09-09
  (pre-refresh detail record, kept because it already carried the
  similarJobs list — one of the 60). A label regressing from "4 days
  ago" to "Today" is a repost (exactly the watch's label-regression
  detector semantics) → the true current-posting age is ~1d, the CSV
  ships 6d, and `censored=false` claims precision. Bounded: only the
  60 list-carrying rows were exposed to the window between their detail
  fetch and the Sep-15 list refresh; exactly 1 is provably reset.
- Suggested fix: staleness should also compare the detail record's
  fetch era to the latest list run (list.status timestamp), not only
  similarJobs-list presence; or re-fetch on list-label regression vs
  detail label.

### [P3] CSV v2.3 timing-floor contract is code-only (no design-doc section); two latent label gaps
- Evidence: grep over the repo — `earliestEvidenceDate` /
  `crossSourceRepostEvidence` appear only in `board_dump.py`,
  `test_board_dump.py`, `CONTEXT.md`, and the CSV; the task brief's
  cited "design-s9-titlesearch.md § CSV v2.3" does not exist. The
  semantics live in `CSV_COLUMNS` comments + commit 79d1f27.
- Latent gaps while here: (a) the `elif li_date and not start` branch
  (board_dump.py:887-888) labels basis `startDate+linkedin` when NO
  startDate exists — the v2.1 column comment reserved `linkedin` for
  exactly that case (0 rows today); (b) `censored` stays
  startDate-keyed while `daysOnMarket` measures from earliest — 83
  evidence rows read `censored=false` with a pre-WATCH_SEED earliest
  (defensible: censored speaks to current-posting age; the floor is
  itself exact evidence-of-existence — but it deserves a sentence of
  documentation).
- Suggested fix: add the §CSV v2.3 paragraph to the design doc (or a
  CSV_COLUMNS-linked spec) covering: min() floor, strictly-earlier
  boundary, reqId/title tag semantics, basis values incl. the
  li-only case, and the three-repost-signals semantics below.

## OPEN QUESTION (c): crossSourceRepostEvidence 102 → 144 — VERDICT: fully accounted, every addition CORRECT (data-driven, not an artifact)

| quantity | value |
|---|---|
| old (e779756^ = 8297b12 tree) | 102 rows = 55 reqId + 47 title |
| new (e779756, current) | 144 rows = 82 reqId + 62 title |
| row sets | IDENTICAL (1,406 = 1,406), same dumpDate 2026-09-15, same status split |
| set diff | +44 added, −2 removed, 100 kept (net +42) |
| derivation code 79d1f27→HEAD | `_derive_csv_row` UNCHANGED (git diff = details-phase staleness predicate only) |

Accounting of the +44 (each verified: card date strictly < startDate by
date-object comparison, tag == matchMethod, reqId-tags backed by
signal.job_req_id == reqId):
- **43 startDate-driven** — the `--refetch-similar` backfill re-fetched
  stale detail records; ALL 90 rows whose startDate changed moved
  LATER (repost resets; range e.g. 2026-01-09→2026-09-10,
  2026-08-10→2026-09-14), pushing startDate past the (unchanged)
  matched-card date. Every one of the 90 has exactly 2 records in
  details.jsonl (old + new startDate both present, last-wins) — fully
  traceable re-fetches, no unexplained mutation. 5 of the 43 are
  independently corroborated by the watch's 2026-09-14 repost events
  (JR1996987, JR2007944, JR2020783, JR2020844, JR2025019); 5 further
  watch events were already-evidence rows (kept).
- **1 pure card reshuffle** — JR2025273 gained card w/4395488182
  (li 09-04 < start 09-08) exactly as JR1997214 lost it (its new card
  is same-day as its new start) — a net-zero pair from the greedy
  re-ranking after req_dates changed; both sides correct per the rule.
- The −2 removals: JR1997214 (same-day card → correctly no evidence)
  and JR2024968 (lost its match entirely → no card → no evidence).
- Of the 90 startDate-changed rows: 43 gained evidence, 26 kept, 1
  lost (JR1997214), 20 never had any (card date still ≥ new start).

The old CSV's own 102 rows also satisfied the rule on old data (0
over-, 0 under-reported there) — the rule was stable; only the inputs
got fresher.

## Verdict

P0×0 · P1×0 · P2×1 · P3×6 — **the timing arithmetic is exactly right**:
full-population independent recomputation found ZERO mismatches on all
six columns (1,406/1,406), and the +42 evidence growth is genuine
repost signal from fresher detail records, not a recomputation artifact.
The one substantive issue is evidence QUALITY on 11 title-tier rows
inherited from the cross-tier card-duplication leak (cross-ref OPEN
QUESTION d / A4); everything else is latent-edge or documentation.

## What I checked and found CLEAN

- **Recompute diff (independent formulas, all 1,406 rows):**
  postingAgeDays 0 · dateDeltaDays 0 · daysOnMarket 0 ·
  daysOnMarketBasis 0 · earliestEvidenceDate 0 ·
  crossSourceRepostEvidence 0 mismatches.
- `earliestEvidenceDate == min(startDate, linkedinPostedDate)` on all
  1,095 both-present rows; the 311 no_match rows: earliest ==
  startDate, basis `startDate`, no card dates at all (0 no_match rows
  carry a linkedinPostedDate).
- Evidence ⇔ strictly-earlier ⇔ basis: exact set equality
  ({li<start} = {evidence} = {basis=startDate+linkedin} = 144 rows);
  date-object strict comparison passes on all 144; the 30 same-day
  rows (li == start) carry NO evidence — the boundary is honored (old
  CSV: 37 same-day, 0 evidence).
- Under-reporting hunt (matched, card<startDate, no tag): **0** — by
  the recomputed join AND CSV-direct. Over-reporting hunt (tag but
  card ≥ startDate): **0** — both methods.
- Tag ↔ matchMethod identical on all 144; **82/82 reqId-evidence rows
  have signal.job_req_id == row reqId** — the "confirmed repost (the
  card IS the same requisition)" semantics hold exactly.
- `dateDeltaDays`: negative on exactly the 144 evidence rows, 0 on the
  30 same-day, positive on 921; range −142…+241; the identity
  `daysOnMarket − postingAgeDays == −dateDeltaDays` holds on all 144.
- Date-only arithmetic, no timestamp leakage: 100% of startDate
  (1,406), linkedin_posted_date (1,465 signals), earliest are 10-char
  zero-padded ISO (string compare == chronological);
  corroboratedOn/fetched_at timestamps are never operands.
- `dumpDate` constant 2026-09-15 on all rows, consistent with artifact
  mtimes (finish 08:01Z) and report.txt; `postingAgeDays ==
  (dumpDate − startDate)` exact on all 1,406; no negative ages;
  daysOnMarket ∈ [1, 249]; zero empty cells in any timing column
  (every row has a startDate).
- `postingAgeDays == daysOnMarket` on all 1,262 startDate-basis rows
  (snapshot == derive-time today in this run — no midnight crossing).
- postedOn-label coherence: 1,405/1,406 within ±1 day of the
  startDate-implied age (±1 = the PT/UTC label boundary); all 760
  "Posted 30+ Days Ago" rows imply age ≥ 29; the single outlier
  (JR2022552, 6d) is a raw-source discrepancy, faithfully surfaced
  (see P3 finding), not a derivation error.
- Three repost signals — distinct semantics, **zero contradictions**:
  `repostCount` = Workday slug "-N" chain counter at list time (153
  rows > 0); `lastResetDate` = always "" (reserved — verified NO code
  path feeds board_watch/reposts.jsonl into board_dump finish);
  `crossSourceRepostEvidence` = LI-card-predates-startDate floor.
  evidence∩slugN=19, evidence∩slug0=125 (FINE/expected: a reset
  without a slug bump), slugN∩no-evidence=134. The watch's 14 events:
  14/14 CSV startDate == new_startDate (or new_implied when None);
  10/14 rows carry evidence (all consistent), 4/14 are unmatched rows
  (no card → correctly no evidence). JR2024570 carries all three
  signals at once (watch event + slug -1 + reqId evidence) — a
  coherent ≥2-reset history, not a contradiction.
- Old CSV integrity: 102 evidence rows correct on old data; the 2
  removals and 100 keepers close the set arithmetic exactly (100+44−2
  = 144).
- details.jsonl: 2,766 records / 1,466 reqIds (1,406 current + 60
  departed-era); the 90 startDate changes each have both values in
  their 2-record sequence — last-wins loading behaves as documented.
- Test pins exist for the v2.3 trio (evidence / no-evidence-when-newer
  / unmatched: test_board_dump.py:1080-1113) and snapshot semantics
  (1052-1063); the raw-fidelity test derives postingAgeDays from the
  real artifacts. Not pinned: the same-day boundary and the li-only
  branch (both exercised by 0 rows today).
