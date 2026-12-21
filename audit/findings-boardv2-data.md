# S7-A1 — NVIDIA v2 board-dump DATA audit (wave 1, data focus)

**Agent:** data-audit sub-agent · **Date:** 2026-09-10 · **Scope:** READ-ONLY audit of
`ingest/data/workday/nvidia_us_fulltime.*` + `ingest/data/board_watch/` produced by
`scripts/board_dump.py` (list → details → corroborate → finish) and `scripts/gha_board_watch.py`.
Audit scripts: `/tmp/audit/a1…a7*.py` (one-off, read-only; numbers below are their output).

## Verdict

**PASS (with one narrow P1).** The user-facing v2 dataset is correct, complete and
internally consistent to a very high standard: 1360/1360 rows unique, 1356/1360 fully
enriched, every derived column recomputes exactly, report.txt claims match actuals
line-for-line, and the 4 failures are honestly recorded rather than papered over. The one
P1 is a residual 0A violation on 2 rows (of 1360) whose Workday detail pages 404'd, leaving
the raw `6 Locations` truncation in the CSV with `nLocations=1` — plus a CSV consumer has
no way to tell "unknown" from "real". The corroboration join (0D) works and is disclosed
per-row, but 89% of it rests on a title-prefix normalizer whose fanout deserves a caveat
before the user treats `numApplicants` as per-requisition truth.

Counts by severity: **P0 = 0 · P1 = 1 · P2 = 3 · P3 = 9.**

User-requirement scorecard:
- **A) all locations enumerated** — 1358/1360 rows ✓ (2 P1 exceptions)
- **B) full description in data** — 1356/1360 rows ✓ (4 unreachable, honestly blank)
- **C) every metadata field** — all 17 RAW info fields preserved in JSON v2; 12 derived
  CSV columns recompute exactly ✓
- **D) corroborable signals** — 595/1360 rows carry LinkedIn numApplicants; 63 exact
  reqId joins + 532 title joins (disclosed `matchMethod`) ✓ with P2 caveats F2/F3

## Findings

| # | Sev | Location | Finding & evidence |
|---|-----|----------|--------------------|
| F1 | **P1** | `nvidia_us_fulltime.csv` rows `JR2020416`, `JR2017221` (via `scripts/board_dump.py:351-356` locations fallback) | 0A violation, 2 rows: `locations="6 Locations"`, `nLocations=1` (wrong — the label implies 6), `stateCodes=""`, `remoteFlag=False` (actually unknown), `descriptionLength=0`. Root cause: both reqs are `detail_unreachable` (Workday detail 404; also `JR2011002`, `JR2016697`, which had non-truncated `locationsText`). 509 list rows carried the truncation; 507 were resolved via details — these 2 could not be. Mitigation: report.txt honestly states "locations enumerated: 1358"; JSON v2 rows carry `error="detail_unreachable"`; **but the CSV has no status/error column**, so a CSV-only consumer cannot distinguish unknown from real (`nLocations=1` reads as a single-location job). Note `JR2020416` additionally shows `corroborationStatus=matched, numApplicants=25` — a half-empty row that looks fully corroborated. |
| F2 | **P2** | CSV col 29 `corroboratedOn`; `ingest/jobsearch/corroborate.py:180-193` (`fetch_signals` record shape) | `corroboratedOn` is empty in **1360/1360 rows (100%)**. The CSV contract (`board_dump.py:83` "ISO timestamp of signal fetch") is unimplemented — signals records carry no `fetched_at`, so `phase_finish` writes `""` (`board_dump.py:458-459`). The user cannot tell from the deliverable how fresh an applicant count is (applicant counts age fast). |
| F3 | **P2** | CSV cols 22/27 (`numApplicants`, `matchMethod`); `ingest/jobsearch/corroborate.py:212-229` + `ingest/jobsearch/sources/linkedin_guest.py:78-86` (`job_key`) | Title-join is a **title-prefix join**: `job_key` strips everything from the first " - " onward, so `Senior Software Engineer - CUDA Driver` ≡ `Senior Software Engineer - Autonomous Vehicles`. 532/595 (89%) of corroborated rows are title-joined; 292/595 (49%) share one LI card with ≥1 other row; fanout distribution per card: {1:303, 2:39, 3:12, 4:9, 5:4, 6:1, 7:4, 9:2, 10:1, 11:1, 18:1, **31:1**}. Worst case: card 4451468853 ("Senior System Software Engineer - Simulation Software", Seattle, 32 applicants) supplies `numApplicants` to **31 different reqs across 19 distinct board titles**; card 4444612989 → 18 rows. Also 193/532 title-joined rows have an LI city not present in the row's locations, and `dateDeltaDays` spans −136…+243 (|Δ|>30 for 281 rows) — old cards joined to newer reposts. `matchMethod="title"` discloses the heuristic per-row, but the column reads as a per-req count. Sanity check itself PASSED: all 532 title pairs have exact normalized-key equality (10 sampled pairwise, incl. reqId-joined rows where company="NVIDIA AI" variants key differently — no cross-key leakage). |
| F4 | **P2** | CSV cols 15/16/5 (and 7 metadata cols) for the 4 `detail_unreachable` rows | Unknown is conflated with real values: `questionnaire=False` (vs `bool(info.get("questionnaireId"))` → False when info is missing — `board_dump.py:388`), `similarJobsCount=0` (indistinguishable from a genuine 0; 44 rows show 0, 4 of them are these unknowns), and `hiringOrg/timeType/startDate/postingAgeDays/country/description` blank (0.3% each). JSON v2 records `error` per row; the CSV deliverable does not. |
| F5 | P3 | `board_watch/nvidia_us_fulltime.newposts.jsonl` lines 9 & 21 | `JR2015157` appears twice (plain, then with `signals`, 100 applicants) — the append-only "last line wins" design (`gha_board_watch.py:405-436` documents it). 21 lines / 20 unique reqIds; digest "+20 new" counts unique (correct). Divergence: alert digest shows 2 applicant-annotated NEW rows, but the feed ends with 3 corroborated — JR2015157's signal was found in the later 0-delta leg, and alerts only fire when new/gone rows exist (`gha_board_watch.py:470`). |
| F6 | P3 | CSV col 17 `description` (all 1356 enriched rows) | Bullet rendering: `<li><p>text</p></li>` renders as `•\nText` (bullet alone on its line) — `htmltext.py:46` emits `"\n• "` then the `<p>` start emits `"\n"`, so the line-stripper isolates the bullet. Only 79/1356 rows contain an inline `"• "`; all 1356 contain `"•"`. Readable, structure preserved — cosmetic shape defect. |
| F7 | P3 | CSV cols 22/24 | `numApplicants` boundary values are censored floors: 25 = "among first 25" (256 CSV rows, true count <25); 200 = "Over 200 applicants" (29 rows, true count >200). Exact counts exist only for 26–199. Honest (labels preserved in `applicantLabel`), but 285/595 matched rows carry floor values. |
| F8 | P3 | CSV col 8 `reqYear` | 17 rows carry impossible "years" 1966–1992 (NVIDIA founded 1993), e.g. `JR1973423 → 1973`, `JR1966147 → 1966`. The reqId prefix is a requisition-numbering series, not always a calendar year. Column header promises "req age signal" — misleading for ~1.25% of rows. |
| F9 | P3 | CSV cols 6/7 | 1-day skew by construction: `postedOn` labels were captured at list time (2026-09-09) while `postingAgeDays` is computed to dumpDate (2026-09-10) — "Posted Yesterday" rows show age 2. Internally consistent (recomputes exactly for all 1356), mildly confusing side-by-side. |
| F10 | P3 | CSV cols 13/14/11 | `US, Remote` location strings yield no state code (regex requires `US, XX,`), e.g. `JR2020825` has `stateCodes=""` for a US-only remote job; `JR2014704` mixes `Canada, Toronto` + `US, Remote` into its 10 locations while `country="United States of America"` (primary-country semantics — accurate but worth a column doc note). |
| F11 | P3 | list vs details payload drift; CSV col 1 | 4 rows where list title ≠ detail title (Workday-side drift): `JR2001987` list title is **empty** (CSV correctly recovers from details); `JR2023960` `…LSF - EDA Infrastructure` vs `…LSF`; etc. CSV prefers the detail title (good). Side effect: `board_watch/state.jsonl` titles (from list) mismatch CSV titles on those 4 rows. NBSP (`\xa0`) retained in 6 titles and 256 descriptions (raw `&nbsp;` unescaped; only `[ \t]` collapsed). |
| F12 | P3 | `board_watch/nvidia_us_fulltime.state.jsonl` | `last_startDate` is `""` for all 1363 rows — field exists in schema, never populated (watch doesn't fetch details into state). |
| F13 | P3 | repo `worklog.md` (S7-a stage summary) | Claims "CSV 1360 rows × **31** cols" — actual is **30** cols (verified `CSV_COLUMNS` + parsed header). Documentation-only error. |

## Data-quality observations

- **Counts (all agree):** list 1360 = unique 1360; details 1360 (1356 info + 4
  `error=detail_unreachable`); CSV 1360×30 (utf-8-sig BOM verified `EF BB BF`); JSON v2
  count=1360 / details_merged=1356 / signals_matched=595 / len(rows)=1360; identical reqId
  order across list → CSV → JSON; `list.status` complete=true (68 pages × 20).
- **report.txt: all 7 claims exact** — 1360/1360, 1356, 1356, 1358, 1356, matched=595
  no_match=0 blocked=0 not_checked=765, ΣnLocations=2473 (recomputed, equal).
- **Reposts / duplicate titles (legit):** 91 titles cover 228 rows via distinct reqIds;
  max 12× "Senior Mixed Signal Design Engineer" (startDates 2026-01-09 → 2026-08-07);
  7× "Senior ASIC Verification Engineer"; 5× "Senior System Software Engineer - AV
  Platform" all dated 2026-08-29. Every row is a distinct req — no row duplication.
- **Date skew / staleness:** no posting older than 2026-01-09 (max age 244d, range
  2–244, all within the 0–400 plausibility band; nothing >1yr). startDate by month:
  2026-01:58, 02:33, 03:31, 04:66, 05:89, 06:113, 07:241, 08:498, 09:227. Age buckets:
  0-7d:157, 8-14d:225, 15-30d:226, 31-60d:291, 61-120d:237, 121-244d:220. All 719
  "Posted 30+ Days Ago" rows have true age ≥32d — label/age fully consistent.
- **Signals coverage:** 752 index cards = 752 signal records (1:1, all unique, meta says
  done=true at offset 830); 748 matched / 4 blocked (HTTPError, `num_applicants=None`,
  zero blocked cards leaked into the CSV join). 370/748 matched cards join to nothing
  (multi-location dupes / reqs off this board — e.g. card carrying `JR2023143`, a req
  not in the US-fulltime list, correctly excluded). 378 cards cover 595 rows.
  Corroborated-card recency (posted_time_ago): 0-1d:52, 2-7d:491, 8-30d:202, >30d:3.
- **Location corpus:** ΣnLocations=2473 over 1358 enumerated rows; 507 multi-location
  rows (up to 10 locations); 34 distinct state codes (CA 1293, TX 245, WA 155, MA 90,
  NC 81, OR 71, NY 45…); 362 rows remote-flagged; stateCodes re-derived with 0
  mismatches on all 1360 rows; remoteFlag re-checked with 0 mismatches.
- **Description corpus:** length 2399–9591 chars (mean 4347, median 4221); 1356/1356
  non-empty where details merged; zero HTML tags (the single `<` is literal "V/F <-> Power"
  text, JR2018836), zero entity sequences, zero control chars; newlines inside all 1356
  descriptions (properly CSV-quoted).
- **Raw info preservation:** 20 distinct `jobPostingInfo` keys in details.jsonl (17 core
  present in all 1356 + `additionalLocations` ×507, `endDate` ×39,
  `secondaryQuestionnaireId` ×23); hiringOrg always "2100 NVIDIA USA"; `questionnaireId`
  present in 1356/1356; similarJobsCount 0–5 (5 for 1287 rows).
- **Empty-string rates (CSV):** core metadata 4/1360 (0.3%, the unreachable rows);
  stateCodes 3/1360; signal columns 765/1360 (56.2% — `not_checked` by design);
  dateDeltaDays 766/1360 (765 + JR2020416); `corroboratedOn` 1360/1360 (F2).
- **Watch layer:** state 1363 = 1360 − 17 gone + 20 new (digest matches exactly; 20 NEW
  + 17 GONE alert lines, 17 gone ids verified against CSV set); first_seen 2026-09-09
  ×1343 (seed) / 2026-09-10 ×20 (new); last_seen 2026-09-10 ×1363; newposts full field
  set (description 2.9k–7.7k chars, enumerated locations arrays — e.g. JR2024790 lists
  all 6 — startDate, postedOn, timeType, hiringOrg, externalUrl; `url` field always
  empty, externalUrl used). legs.json: 2 legs on 2026-09-10 (seed run + 0-delta sync;
  the 0-delta leg correctly wrote no alert).

## Pass/fail per check

| # | Check | Verdict | Notes |
|---|-------|---------|-------|
| 1 | Count consistency | **PASS** | every count agrees; report.txt exact; 4 unreachable honestly recorded (error field, info=null); list.status complete |
| 2 | 0A locations | **PASS\*** | 0 nLocations/split mismatches, 0 stateCode/remoteFlag mismatches (all 1360 recomputed); *2 rows keep the "6 Locations" truncation (F1, P1) |
| 3 | 0B descriptions | **PASS** | length exact 1360/1360; no tag/entity leakage; bullets present in 1356/1356 (shape caveat F6) |
| 4 | 0C metadata | **PASS** | startDate ISO + age exact, 2–244d; reqYear 1360/1360 derivable; hiringOrg/country/questionnaire/similarJobsCount/postedOn all populated for detail rows (F4 unknown-conflation caveat) |
| 5 | 0D signals | **PASS\*** | 595/595 matched rows carry linkedinUrl+numApplicants+date (1 exception: JR2020416 dateDelta blank, no startDate); numApplicants 25–200 in band; 4 blocked cards honestly excluded; join counts replicated exactly (63/532); title-join sanity exact-key equality on all 532 (10 sampled) *with F3 fanout caveat; corroboratedOn never populated (F2) |
| 6 | JSON v2 integrity | **PASS** | rows[] nest raw detail+signals; 0 mismatches vs source JSONL (40-row + full-signal sample); counts == CSV |
| 7 | Watch data | **PASS** | state 1363 unique, first_seen sensible, digest == actuals; newposts well-formed; F5 minor append-only duplication + alert/feed divergence |
| 8 | Data quality | **PASS** | reposts are distinct reqIds (no dupes); empty rates all explained; no stale >1yr postings; 4-row title drift (F11) |

## Next actions

1. **F1/F4:** add a `status`/`error` CSV column (or blank-out `nLocations`/`questionnaire`/
   `similarJobsCount` when details are unreachable) so the 2 truncated-locations rows and
   4 unknown-metadata rows can't masquerade as real values; optionally re-try the 4 stale
   reqs once before publishing.
2. **F2:** emit `fetched_at` in `fetch_signals` records and propagate to `corroboratedOn`.
3. **F3:** tighten `job_key` for the title join (keep the first dash-segment, or require
   location overlap / dateDelta ≤ window) and/or surface `fanout` in the CSV so
   `numApplicants` isn't read as per-req; 63/595 exact reqId joins is the gold subset.
4. **F6:** render `<li>` inline (`"• "` then suppress the immediate block newline) so
   bullets read "• item".
