# CSV v2.3 end-to-end integrity audit (S9-A1, read-only)

Scope: `ingest/data/workday/nvidia_us_fulltime.csv` (shipped product, 1,406 × 43) as a
data product — schema, field-level fidelity vs sources, join invariants, date coherence,
claimed aggregates. All checks run against the actual data (scripts under /home/z/tmp-a1/,
seed(42) sample + full-population re-derivation). Git history used for vintage diffs
(a7c5aea / 79d1f27 / e779756).

## Findings

### [P0] Join tiers don't compose: reqId-consumed/served reqs leak into the title tier — duplicated cards, foreign-card `title` rows, and reqs wrongly shipped as `no_match`
- Evidence (data, all reproducible):
  - **50 linkedinUrls are shared by 2 rows each** (1,095 matched rows → only 1,045 unique
    URLs; every group is exactly one `reqId` row + one `title` row). Example: card
    `4407970359` (its own `job_req_id` = JR2017358) is joined to JR2017358 (`reqId`) AND
    stamped onto JR2014978 (`title`) — same numApplicants=157, same liDate on both rows.
    The S7-era invariant "no linkedinUrl shared by 2+ rows" (verified clean at 478 matched
    in S7-V1) is violated 50× in v2.3. Materialized at a7c5aea (S9 refresh, matched
    625→1,095): 49 groups there, 50 at HEAD.
  - **54 `matchMethod=title` rows carry a card whose own `job_req_id` names a DIFFERENT
    requisition** (50 via the shared-card double-assignment + 4 via second-cards of the 56
    reqIds claimed by >1 LinkedIn card). All 54 foreign reqIds are themselves CSV rows.
    11 of the 54 also carry `crossSourceRepostEvidence` inferred from the foreign card.
    31 of the 54 had an unused same-title card available (potential displacement).
  - **35 reqs ship `no_match` that would match under a correctly composed join.** The
    title tier assigned 652 cards to reqs the reqId tier already serves (those assignments
    are discarded in `phase_finish`, burning the cards); re-running `join_by_title` over
    only unserved reqs yields +35 matches (all 35 currently `no_match`; e.g. JR2024968:
    matched at 79d1f27, `no_match` at HEAD because the backfill's startDate drift
    (JR1996987 09-05→09-13, JR2024972 09-08→09-12) re-ranked card 4460679395 onto
    reqId-served JR2024972, where it was discarded). Matched is understated:
    1,095 (77.9%) → ≥1,130 (80.4%).
- Code: `scripts/board_dump.py:1042-1046` — `sig_by_req = join_by_req_id(matched,
  req_ids)` then `title_join = join_by_title(matched, postings, …)` over the FULL
  postings/signal set; `ingest/jobsearch/corroborate.py:618-626` — `used_cards` starts
  empty and nothing excludes reqId-consumed cards, reqId-served reqs, or cards carrying a
  foreign `job_req_id` (no such guard exists in any tier; git history confirms it never
  did — the bug is latent since S7 and materialized at S9 scale). `join_population`
  (corroborate.py:672-691) composes the same way, so the titlesearch phase's no_match
  population inherits the flaw.
- Why it matters: wrong data shipped — 54 rows carry another requisition's
  numApplicants/linkedinPostedDate/dateDeltaDays/url (13.5% of title matches, 3.8% of all
  rows); the explicit no-shared-URL product contract is broken; matched/no_match
  aggregates are wrong; downstream distributions double-count 50 cards.
- Suggested fix (no re-fetch needed, `--phase finish` only): in `phase_finish`, pass
  `postings` to `join_by_title` MINUS the reqId-served reqs, and add to `join_by_title`
  (both tiers) a foreign-reqId guard: skip a card whose `job_req_id` is non-empty and ≠
  the candidate req (mirror in `join_population`); add regression tests: (a) 2 reqs + 1
  card claiming req A ⇒ B never gets it; (b) card with foreign reqId never title-joins;
  (c) reqId-served req's title-twin can still match the *other* card. Then regenerate.

### [P2] `firstSeenDate` = dumpDate on all 1,406 rows, ignoring the board watch's earlier `first_seen`
- Evidence: all rows `firstSeenDate=2026-09-15`; `ingest/data/board_watch/
  nvidia_us_fulltime.state.jsonl` (1,403 reqs) holds `first_seen` 2026-09-09 for 1,299 of
  the 1,392 CSV rows it tracks (20 @09-10, 65 @09-13, 8 @09-14) — 1,392 rows understated,
  by up to 6 days.
- Code: `scripts/board_dump.py:1054-1055` (`first_seen = dump_date` "one-shot dump"),
  while CSV_COLUMNS #29 documents "first sighting by us (dump/watch)" and design D4's
  watch state carries `first_seen`.
- Why it matters: firstSeenDate is the age-floor anchor for watch-era analyses; shipping
  the finish date for reqs observed 6 days earlier misleads (and contradicts the column
  doc). The data is on disk.
- Suggested fix: finish optionally merges `board_watch/{label}.state.jsonl`
  `first_seen` via `min(dump_date, watch first_seen)` behind a `--watch-state` path
  (board-agnostic opt-in); until then, retitle the column doc to "dump generation date
  (duplicate of dumpDate)" — today it is literally a second dumpDate column.

### [P2] `applicantCensored` is dropped at the CSV boundary — 466/1,095 matched rows (42.6%) ship bucket boundaries as exact counts
- Evidence: 362 rows `applicantLabel` = "among first N" (floor ⇒ true count ≤ N) + 104
  "Over N" (cap ⇒ > N); every `numApplicants`=25 (374 rows) and =200 (104 rows) value is
  a bucket boundary. Signal records carry `applicantCensored` (713/1,465 records have the
  key, 321 True) but no CSV column projects it.
- Code: produced at `ingest/jobsearch/corroborate.py:265-277, 504-507`; not in
  `CSV_COLUMNS` (`scripts/board_dump.py:97-155`) nor in `_derive_csv_row`'s signal
  projection (lines 928-937). Note 752 pre-S8-E1 signal records lack the key entirely —
  the label-prefix fallback in `_applicant_censored` already handles that shape.
- Why it matters: `numApplicants` reads as an exact count; for 42.6% of matched rows it is
  a censored bound, recoverable only by re-parsing free text.
- Suggested fix: add column #44 `applicantCensored` (bool; derive
  `_applicant_censored(num, label)` so old records work); document #24's semantics.

### [P2] `applicationDeadline`/`daysLeftToApply` present a stale "at least until" floor as the deadline — 1,280/1,391 deadline rows (91%) ship negative days-left on live postings
- Evidence: deadlines range 2026-01-13→2026-09-18; 1,280 are before dumpDate 2026-09-15
  while those postings are live (`info.posted=True`/`canApply=True` on 1,406/1,406; e.g.
  JR2013503 start 2026-02-18, deadline 2026-02-22 = "accepted at least until", still
  listed). 15 rows say "accepted on an ongoing basis" → correctly empty. All deadlines ≥
  startDate (0 violations); daysLeftToApply arithmetics verified exact.
- Code: `scripts/board_dump.py:171-173` (regex), 867 (deadline = parsed or endDate),
  868-873 (daysLeft) — formula faithfully implemented; the semantics of the source
  sentence ("at least until" = floor, not close date) is lost.
- Why it matters: a consumer filtering `daysLeftToApply > 0` discards 91% of live
  postings; the column reads as broken.
- Suggested fix: capture the "at least" prefix in the regex into a
  `deadlineIsFloor` flag (or rename the column `applicationDeadlineFloor`), keep the
  negative values (they are honest), and add a report.txt line "N rows past their stated
  floor date".

### [P3] `postedOn` labels reference the board's locale day (2026-09-14 US-Pacific) while dumpDate is UTC 2026-09-15; one row genuinely incoherent
- Evidence: 0 rows have startDate=2026-09-15; all 646 non-"30+" label rows are exactly
  coherent against a 2026-09-14 reference (38 "Posted Today" ↔ startDate 2026-09-14);
  finish ran 2026-09-15T05:08Z ≈ 09-14 22:00 Pacific. JR2022552 is the lone true
  incoherence ("Posted Today", startDate 2026-09-09). 760 "Posted 30+ Days Ago" rows are
  label-censored (actual age 31-248 days) — passthrough, fine.
- Why it matters: design-board-v2.md's [VERIFIED] "Posted Today ↔ startDate == today"
  holds only in the board's locale; naive label→age math in a consumer is off by one day.
- Suggested fix: document in CSV_COLUMNS #6 that postedOn is a locale-relative label and
  startDate is authoritative (postingAgeDays already derives from startDate only).

### [P3] `details.jsonl` holds 2 records for 1,300 of 1,466 reqIds (2,766 lines) — correctness silently depends on append order (last-wins) and the snapshot is mixed-vintage with no per-record timestamp
- Evidence: first-vs-last `info` drift: startDate 90, jobDescription 90, title 8,
  location 3, additionalLocations 5, endDate 7, similarJobs 1,287. The shipped CSV
  provably used the LAST record (my last-wins re-derivation matches 100%). Detail records
  have no `fetched_at` (keys: reqId/info/hiringOrg/similarJobs/similarJobsCount), so
  vintages aren't auditable from the artifact; the backfill refetch changed 90 rows'
  startDate, which is what re-ranked the P0's join.
- Why it matters: any future append of a stale/partial record silently flips CSV fields;
  a single dumpDate fronts a mixed-vintage snapshot.
- Suggested fix: `phase_details` compacts settled duplicates (or finish warns on dup
  reqIds with divergent `info`); add `fetched_at` to detail records.

### [P3] Finish output is not stable across regenerations — a row flipped matched→no_match with unchanged signals/list
- Evidence: JR2024968 title-matched (card 4460679395) at 79d1f27 → `no_match` at HEAD;
  JR1997214 switched cards (4395488182→4395486145, evidence correctly dropped).
  Between the two finishes only details.jsonl changed (+1,300 records). Root cause is the
  P0 composition flaw (greedy re-ranking on drifted req_dates), so it should subside
  after the P0 fix — but consumers diffing CSVs must not read engagement deltas as market
  events (that's the watch's job).
- Suggested fix: document "finish is a full re-derivation; diff via board_watch events,
  not CSV row deltas"; the P0 fix removes the known flip class.

## Verdict
P0×1, P2×3, P3×3. The CSV is schema-perfect and every derivable field faithfully
reproduces from the JSONL sources (0 diffs on all 1,406 rows, 0/60 on the seed-42
sample) — but the join composition defect ships genuinely wrong engagement data on 54
rows, breaks the no-shared-URL contract on 50, and mislabels ≥35 rows `no_match`;
regeneration via `--phase finish` after the join fix is required.

## What I checked and found CLEAN
- **Schema**: exactly 43 columns; header == `CSV_COLUMNS` (scripts/board_dump.py:97-155)
  name-for-name and in order; strict `csv.reader` re-parse: all 1,406 data rows have
  exactly 43 fields (descriptions contain newlines on 1,406/1,406 rows, commas on
  1,406, double quotes on 49 — quoting verified by the strict re-parse); BOM present
  (utf-8-sig), round-trips, no NULs, CRLF terminators per RFC 4180, trailing newline;
  1,406 rows exactly; reqIds unique 1,406/1,406 and == list.jsonl's set.
- **Field-level fidelity**: FULL-population independent re-derivation of every derivable
  column (title, company, hiringOrg, timeType, postedOn, startDate, postingAgeDays,
  reqYear, primaryLocation, nLocations, locations, remoteFlag, stateCodes, country,
  questionnaire, similarJobsCount, description, descriptionLength, url, detailError,
  linkedinUrl, linkedinPostedDate, numApplicants, applicantLabel, dateDeltaDays,
  corroborationStatus, corroboratedOn, endDate, daysOnMarket, daysOnMarketBasis,
  censored, repostCount, applicationDeadline, daysLeftToApply, workerSubType,
  jobFamilyGroup, earliestEvidenceDate, crossSourceRepostEvidence) from
  list/details/signals/facet_tags JSONL with independent logic: **0 diffs on all 1,406
  rows**; seed(42) 60-row sample: **0/60 rows with any mismatch** (sample mix: 26 reqId,
  22 title, 12 no_match). description == html_to_text(jobDescription) and
  descriptionLength exact on all rows; similarJobsCount == len(similarJobs) ==
  stored field on all rows.
- **Join invariants (the formal ones)**: corroboratedOn non-empty iff matched (0/0
  violations); matchMethod ∈ {reqId,title,titleMultiset} iff matched (0/0); linkedinUrl
  non-empty iff matched (0/0); detailError empty on all 1,406 rows. (The no-shared-URL
  invariant FAILS — see P0.)
- **Date coherence**: single dumpDate 2026-09-15 across all rows (no drift; CSV committed
  2026-09-15T08:02Z, dumpDate honest); postingAgeDays == dumpDate−startDate and
  daysOnMarket == dumpDate−earliestEvidenceDate on all rows; earliestEvidenceDate ==
  min(startDate, linkedinPostedDate) on all rows; crossSourceRepostEvidence set iff
  liDate<startDate and == matchMethod on all 144 (82 reqId + 62 title — matches the
  claimed split); daysOnMarketBasis 1,262 startDate + 144 startDate+linkedin = 1,406;
  censored == (no startDate or startDate<2026-09-09) on all rows; all 196 non-censored
  rows have startDate and applicationDeadline; corroboratedOn well-formed ISO timestamps
  (range 2026-09-10→09-15, matches signals' fetched_at exactly); dateDeltaDays ==
  liDate−startDate wherever both present.
- **Aggregates (CONTEXT.md claims, all recomputed)**: matched=1,095 (77.88%≈77.9%),
  no_match=311, not_checked=0, matchMethod reqId=695 / title=400 / titleMultiset=0;
  title_search state 790 (hit_new 490 / no_card 288 / hit_indexed 12, meta done=true,
  unprobed=0 — the finish not_checked gate correctly found nothing to gate); li_index
  1,465 cards (1,009 list + 456 titleSearch), 0 duplicate ids; signals 1,465 all matched,
  0 missing fetched_at, 0 None num_applicants; similar_edges.jsonl 6,644 == sum of
  per-row similarJobs (every entry has a join key); report.txt line-for-line matches my
  independent counts; JSON artifact (count/details_merged/signals_matched/edges/
  facet_tagged_rows) matches the CSV; reposts.jsonl 14 events; facet tags complete
  (workerSubType + jobFamilyGroup non-empty on 1,406/1,406).
- **Cross-checks on the +42 evidence growth (open question c)**: v2.3-first (79d1f27) 102
  evidence rows (55 reqId/47 title) → HEAD 144 (82/62): +44 added / −2 removed = net +42.
  All 44 added rows verified individually (liDate < startDate, evidence == matchMethod,
  none are new board rows — they come from the backfill-era finish rerun over drifted
  startDates + re-ranked joins); both removals explained (JR2024968 join flip = P0/P3;
  JR1997214 startDate drift 09-05→09-09 made liDate==startDate, evidence correctly
  dropped).
- **Source hygiene**: no corrupt JSONL lines in any input; list.jsonl 0 duplicate reqIds;
  no linkedinUrl appears that isn't a real signal card; blocked=0 (so the blocked-join
  path is inert in this data); the 15 no-deadline rows genuinely say "accepted on an
  ongoing basis" (regex correctly declines).
