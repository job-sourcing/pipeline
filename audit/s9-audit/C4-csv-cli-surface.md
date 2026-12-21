# CSV column semantics + CLI/argparse surface + report/alerts side-products (S9-C4)

Auditor: csv-cli-surface (read-only). Code: `scripts/board_dump.py` @ HEAD
(a7c5aea-era file, regenerated data 2026-09-15); data:
`ingest/data/workday/nvidia_us_fulltime.{csv,report.txt,json}` + watch alert
code `scripts/gha_board_watch.py`. Every claim below was verified against code
AND the live artifact (re-parse, recompute, or targeted simulation; scratch in
/tmp only).

## Findings

### [P2] rc contract: 4 of 6 phases can "fail green" — an incomplete deliverable exits 0 everywhere
- File: scripts/board_dump.py:401-407 (details), 467-473 (corroborate), 701-705 (titlesearch), 1195-1196 (finish)
- Verified empirically (real module, temp dirs):
  - `--phase details` with every fetch failing → appends only
    `{reqId, error, attempts}` records, prints **"ALL 1 rows enriched"**, rc 0
    (confirms C1 at runtime).
  - `--phase finish` with no details/signals at all → ships a CSV with
    `corroborationStatus=not_checked`, `detailError=""` (empty!), rc 0. rc 1
    only with `--require-details` (verified both ways).
  - `--phase titlesearch` breaker abort / done=false → prints "re-run this
    phase", rc 0 (code path 647-655 → 705; C2's starvation sim).
  - `--phase corroborate` index blocked → rc 0 **by design** (B5, pinned by
    test "blocked ≠ fatal").
- Why it matters: the only phase that reliably fails loud is `list` (rc 1 on
  incomplete, pinned). An operator looping `details→titlesearch→finish` gets
  rc 0 at every step while the CSV quietly ships `not_checked` rows, error
  records, or empty descriptions. `--require-details` exists for details
  only; there is no `--require-corroborated` / not_checked gate at finish.
- Suggested fix: finish returns 1 when `n_sig_notchecked > 0` or
  `detailError` rows > 0 (or gate behind `--require-complete`, default on);
  details returns 1 when the batch appended ≥1 error record (and drop the
  "ALL N rows enriched" lie to "N rows fetched, M errors").

### [P2] numApplicants ships bucket floors/caps as exact counts; applicantCensored exists in signals+JSON but is dropped from the CSV (extends A1)
- File: ingest/jobsearch/corroborate.py:502-507 (signal carries
  `applicantCensored`); scripts/board_dump.py:931 (reads only
  `num_applicants`), CSV_COLUMNS:97-155 (no such column)
- Live data: 374 rows ship `numApplicants=25` (floor) and 104 ship `=200`
  (cap); labels disclose buckets on 466 of them ("among first N"/"Over N"),
  but **12 rows read fully exact** (`applicantLabel="25 applicants"` +
  `numApplicants=25` — value coincides with the floor, no textual hint).
- Extension over A1: only **292** of the affected CSV rows' signals even
  carry the flag — 752 matched signals in signals.jsonl predate the S8-E1
  field (341×`num=25` + 26×`num=200` have `applicantCensored` ABSENT), so a
  finish-side projection would under-flag even if it read the field. The
  JSON artifact DOES preserve the flag (nested `signals`), making the CSV
  the *less* honest of the two side-products.
- Suggested fix: project `applicantCensored` as column #44 (recompute for
  legacy signals via the same value/label heuristic), or blank
  `numApplicants` when censored.

### [P2] [CONFIRMS A1] firstSeenDate "(dump/watch)" — the watch half is unimplemented
- File: scripts/board_dump.py:127 (comment "(dump/watch)"), 1054-1055
  (`first_seen = dump_date` — "one-shot dump"; board_watch state never read)
- Live: 1,406/1,406 rows = 2026-09-15 while
  `board_watch/nvidia_us_fulltime.state.jsonl` holds `first_seen` 2026-09-09
  for the vast majority (up to 6 days earlier). Column name promises watch
  provenance; code hardcodes the finish date.
- Suggested fix: fold watch `first_seen` (min with dump date) in phase_finish
  the same way facet_tags are folded; else fix the comment to "(dump)".

### [P3] CSV_COLUMNS inline comments #23-#31 are off-by-one (copy-paste drift)
- File: scripts/board_dump.py:121-129 — `linkedinPostedDate` is commented
  `# 22` (actual 23) through `dumpDate` commented `# 30` (actual 31). The
  module docstring block (lines 31-41) numbers the same columns CORRECTLY,
  so two "sources of truth" in one file disagree. Fix the 9 inline numbers.

### [P3] Module docstring is two versions stale (v2.1 header, 41-column list, flow w/o titlesearch)
- File: scripts/board_dump.py:2 ("board-dump v2.1"), 28-29 ("41 columns"),
  7 (flow "list → details → [corroborate] → [tagfacets] → finish" — no
  titlesearch), 68-74 (usage block — no titlesearch line). The column list
  ends at #41 jobFamilyGroup; #42/#43 exist only in CSV_COLUMNS. Anyone
  reading the docstring (e.g. an LLM consumer) gets the wrong contract.

### [P3] Enum drift in column comments: matchMethod and crossSourceRepostEvidence don't list "titleMultiset"
- File: scripts/board_dump.py:126 (`# 27 reqId|title|""`), 150-154
  (`# 43 ""|reqId|title`). Code emits `titleMultiset` for both (1066-1068 →
  886); simulated: a multiset-tier signal with an earlier card yields
  `matchMethod=titleMultiset`, `crossSourceRepostEvidence=titleMultiset`.
  Latent (0 live rows — join tier empty), but the fix wave that revives C3
  will ship values the documented enum forbids. CONTEXT itself documents
  titleMultiset as a real matchMethod, so the comments are stale, not the
  code. Same class as C2's evidence-tag finding, now pinned for both
  columns.

### [P3] daysOnMarket/daysOnMarketBasis comments describe v2.1 semantics; v2.3 changed them
- File: scripts/board_dump.py:132-136. Actual (verified on live data +
  simulation):
  - #33 `daysOnMarket` = snapshot − **earliestEvidenceDate** (not
    startDate) on 144 live rows; also computed when startDate is missing but
    a li date exists.
  - #34 `daysOnMarketBasis` live enum = `startDate` (1,262) |
    `startDate+linkedin` (144) — the comment promises `"startDate" | ""`
    plus *future* values `startDate+history|linkedin|slugSuffix`; neither
    the live value's name nor the "grows once the watch feeds" framing
    matches what shipped.
  - Edge (0 live rows, simulated): no startDate + li date ⇒ basis
    `startDate+linkedin` while startDate is empty — the basis names evidence
    that doesn't exist (confirms C2).
- Confirms A3/C2; the fix is comment-side (or rename the li-only case).

### [P3] Boolean casing is inconsistent: Python "True"/"False" vs lowercase "true"/"false"
- File: scripts/board_dump.py:909/912 (bool → "True"/"False") vs 862-863
  (`censored` = "true"/"false" strings). Live: remoteFlag/questionnaire ship
  Title-case, censored ships lower-case. A consumer filtering
  `censored == "True"` gets silently zero rows. Pick one convention
  (lowercase matches the censored design note and JSON).

### [P3] detail-unreachable rows: the S7-A1 F1 shape persists despite the comment claiming it was fixed
- File: scripts/board_dump.py:845-849 — comment says locations/nLocations
  are "UNKNOWN — surface it honestly instead of nLocations=1 reading as
  single location", but the code sets `locations=[locationsText]` ⇒
  `nLocations=1`, `primaryLocation="6 Locations"` (simulated with a real
  detail-error record). 0 live rows (detailError empty everywhere). Also:
  `similarJobsCount=0` and `detailError=""`-when-never-fetched are
  unknown-as-value traps of the same class (a req with NO details.jsonl
  record is indistinguishable from a fully-healthy row except by its empty
  description/startDate).

### [P3] postingAgeDays ignores the snapshot_date parameter (uses date.today() per row)
- File: scripts/board_dump.py:828, 834 vs 829, 855. `postingAgeDays` uses
  `today = date.today()` evaluated inside `_derive_csv_row`, while
  `daysOnMarket`/`daysLeftToApply` use the passed `snapshot_date`. In
  phase_finish they coincide (both = today at start), but a finish crossing
  midnight, or any historical-snapshot re-derivation, splits the two age
  columns (simulated: snapshot=2020 ⇒ postingAgeDays=32,
  daysOnMarket=-2404). Confirms A3's midnight finding at code level and
  generalizes it.

### [P3] Terminal-status set is defined twice (drift risk)
- File: scripts/board_dump.py:542 (`_TS_TERMINAL = {"hit_new",
  "hit_indexed", "no_card"}`) vs 1022-1023 (finish gate re-hardcodes the
  tuple inline). If a status is ever added (e.g. a terminal "error_final"),
  one site will drift. Same duplicated-code class B2 flagged for
  join_population. Use `_TS_TERMINAL` in phase_finish.

### [P3] Dump has no alert path at all; S9 dump failure modes are stdout-only
- File: scripts/board_dump.py (grep: zero alert/telegram references; breaker
  message 650-653 goes to stdout, rc 0). gha_board_watch.py:799-813 is the
  only `_send_alerts`, gated at 1056-1057 on new/gone/repost events.
  Consequences: titlesearch breaker trip, done=false, details 3-strike
  freeze, corroborate index blocked — all invisible to every alert channel.
  The watch's own S9 title-search breaker/budget-stop (374-377, 368-372)
  are also log-only, though their postings still alert as NEW (without
  match info). Data honesty (B5) holds — report.txt/CSV state not_checked —
  so this is visibility, not correctness. Suggested: append a WARNING line
  to report.txt when not_checked/blocked/error counts > 0 (report is the
  dump's "alert channel").

### [P3] Telegram chunking escapes AFTER slicing — expansion can breach the 4096 cap
- File: scripts/gha_board_watch.py:811-813 — chunks of 3500 are cut from
  the raw digest, then `_html.escape`d (`&`→`&amp;` etc.). A chunk with
  ~150 escapable chars expands past Telegram's hard cap ⇒ send fails
  silently (`send_telegram` returns False, never raises, no log). Live
  digests are far below (titles rarely carry & < >), but "R&D"-heavy
  titles + 25 NEW lines is the realistic near-miss. Escape first, then
  chunk at 3500.

### [P3] argparse surface: silent flag-ignoring, undocumented default-phase, missing help strings
- File: scripts/board_dump.py:1199-1246.
  - `--refetch-similar` / `--title-search-batch` / `--corroborate-index` /
    `--require-details` are phase-scoped but enforced nowhere:
    `--refetch-similar --phase finish` silently no-ops (verified: flag is
    read only at 351). No warning, no mutually-exclusive group.
  - `--phase` **defaults to `finish`** (1213) with no help string — a bare
    `python3 scripts/board_dump.py` regenerates/overwrites the CSV from
    whatever state exists. Also no help for `--phase`, `--require-details`,
    `--details-batch`, `--sleep`, `--detail-sleep`, `--li-index-cards`.
  - `--refetch-similar` help says "detail record predates the similarJobs
    capture" — records carry NO timestamps (C1); the actual predicate is
    key-absence (`"similarJobs" not in done[rid]`, 352-354). Functionally
    equivalent today, wording implies time knowledge that doesn't exist.
  - Micro: `out.parent.mkdir` (1249) creates the out-dir even on rc-2
    bail-outs (verified in /tmp).
- rc semantics themselves are consistent where defined: 2 = missing
  state/bad choice (verified live for details/titlesearch/finish/argparse),
  1 = list incomplete (pinned), 0 = everything else — see the P2 above for
  why "everything else" is too broad.

### [P3] Test/doc pinning gaps on this surface
- ingest/tests/test_board_dump.py:4 — module docstring still says "30 cols";
  :104 — `assert len(CSV_COLUMNS) == 43  # v2.1: +10 (S8-E3)` — the comment
  mis-attributes 43 to v2.1 (31+10+2); nothing pins the *names* of #42/#43
  (only the count) nor the enum values of matchMethod/evidence.
- Unpinned (grep-verified): rc on all-error details batch; rc/behavior of
  finish with not_checked; NEW-cap 25 (only GONE-cap 20 and REPOSTED-cap 10
  are pinned, test_board_watch 583-585/1258-1259); the real `_send_alerts`
  chunk/escape path (every watch test monkeypatches it away); refetch
  predicate (C1); titleMultiset→CSV stamp end-to-end; firstSeenDate;
  applicantCensored; boolean casing; CSV-injection guard (none exists).

### [P3] report.txt facet-census line is computed from a different source than the CSV rows
- File: scripts/board_dump.py:1173-1182 — the "facet census: 7 facets / 190
  values" line reads `{out}.facets.json` (a list-phase side-product), while
  every other line is computed from `csv_rows` in-run. Same-vintage today
  (both 04:50/08:01 same-day chain, values re-verified exact), but a
  finish run against a stale/absent facets.json silently omits or
  mis-reports the line. Micro-edge found while re-verifying: the
  "locations enumerated" honesty check (1149-1150) tests
  `"Locations" not in locations[:12]` — a truncated **singular** label
  ("1 Location") passes it (0 live rows; harmless since singular is
  honest).

## Wave-A / C-wave confirmations (verified, not re-filed)
- **A4 P1 gate hole**: `ts_done` short-circuits the per-req terminal check
  (1073-1074: `... or ts_done or rid in ts_terminal`); live data: 310/311
  no_match reqs are terminally probed, the exception is exactly
  **JR2013322** (never probed, ships no_match).
- **A1 applicationDeadline floor semantics**: regex (171-173) captures the
  "accepted … until {date}" sentence but drops the "at least" qualifier —
  live: 1,280/1,391 deadline rows have negative daysLeftToApply on postings
  still listed; endDate fallback (867) mixes a different semantic (job end
  date ≠ application deadline) but fired on 0 live rows (43 endDate rows,
  0 coincidences).
- **C1 details fail-green**: empirically reproduced (see P2 above).
- **CSV encoding contract**: BOM present (utf-8-sig, rationale documented
  inline at 1139 "Excel-safe bullets/newlines" + test docstring; NOT in
  design-board-v2.md), `newline=""` + DictWriter defaults ⇒ QUOTE_MINIMAL,
  `\r\n` row terminators (1,407 = header+rows), embedded newlines are bare
  LF (100,405), 0 NULs, header == CSV_COLUMNS, 1,406/1,406 rows × 43 fields
  (re-verified — A1's result holds).
- **CSV injection**: scanned every cell of all 43 columns × 1,406 rows for
  leading `= + - @ tab CR` (numeric negatives excluded): **0 hits**. The
  class is unguarded in code (no sanitization; description/labels/titles
  are third-party-controlled) — honest classification for a research
  artifact: currently clean, latently exposed only if a future posting's
  description/label starts with a formula character AND a consumer opens
  the CSV in Excel/Sheets. A one-line README note suffices; no code guard
  warranted for this consumer profile.

## The 43-column catalog (deliverable — actual derivation from code, live-data census)

| # | column | actual derivation (board_dump.py `_derive_csv_row` unless noted) | verdict |
|---|--------|------------------------------------------------------------------|---------|
| 1 | reqId | list.jsonl `reqId` verbatim | OK |
| 2 | title | detail `info.title`, else list title | OK |
| 3 | company | list row `company` ("NVIDIA"), else `--company` | OK |
| 4 | hiringOrg | detail record `hiringOrg` (hiringOrganization.name); "" when absent | OK |
| 5 | timeType | `info.timeType` | OK |
| 6 | postedOn | list `postedOn` preferred over detail's (relative label) | OK |
| 7 | startDate | `info.startDate` (ISO string, Workday) | OK |
| 8 | postingAgeDays | `date.today() − startDate` per row — NOT the snapshot_date param; "" on parse fail | trap (mild; diverges from #33 across midnight/historical snapshot; identical live) |
| 9 | reqYear | regex `[A-Za-z]+(\d{4})` on reqId | OK |
| 10 | primaryLocation | `info.location`, else list `locationsText` (truncated "6 Locations" on detail-error) | trap (latent, 0 live) |
| 11 | nLocations | `len(primary+additionalLocations)`; detail-error rows → 1 | doc-mismatch (code comment 845-848 claims the S7-A1 F1 shape was fixed; it persists) + trap (latent) |
| 12 | locations | "; "-join(primary + additionalLocations); locationsText fallback | OK |
| 13 | remoteFlag | `any("remote" in loc.lower())` → "True"/"False" | OK (see #35 casing) |
| 14 | stateCodes | per-location regex `^[A-Z]{2},\s*([A-Z]{2}),`, dedup, ";"-join | OK |
| 15 | country | `info.country.descriptor` | OK |
| 16 | questionnaire | `bool(info.questionnaireId)` → "True"/"False" | OK (casing) |
| 17 | similarJobsCount | `det.similarJobsCount or 0`; error/never-fetched rows → 0 | trap (unknown-as-0, latent; live == len(similarJobs) on 1,406/1,406) |
| 18 | description | `html_to_text(info.jobDescription)`; "" when absent | OK |
| 19 | descriptionLength | `len(description)` | OK |
| 20 | url | list `url`, else `info.externalUrl` | OK |
| 21 | detailError | `det.error` — "detail_unreachable" only; never-fetched rows ALSO ship "" | trap (mild: missing ≠ errored indistinguishable) |
| 22 | linkedinUrl | joined signal's `linkedin_url` (reqId tier → title tier → blocked join) | OK (join correctness = Wave-A P0, out of catalog scope) |
| 23 | linkedinPostedDate | signal `linkedin_posted_date` ([:10] at fetch) | OK (inline comment mis-numbered "# 22") |
| 24 | numApplicants | signal `num_applicants`; 25/200 are bucket floor/cap reading as exact; censor flag dropped (JSON keeps it) | **trap (P2 — see finding)** |
| 25 | applicantLabel | raw `applicants_label` — the only bucket hint in the CSV | OK |
| 26 | dateDeltaDays | `li_date − startDate`, only when both present+parse | OK |
| 27 | corroborationStatus | signal `status`; synthetic `no_match`/`not_checked` at 1078/1082 | OK |
| 28 | matchMethod | "reqId" (setdefault 1061) \| "title" \| "titleMultiset" (match_tier, 1066-68) \| "" | doc-mismatch (comment enum omits titleMultiset; latent 0 live) |
| 29 | firstSeenDate | hardcoded `dump_date` (finish day); watch `first_seen` never read | **doc-mismatch (P2; "(dump/watch)" half unfulfilled; 1,406/1,406 = 2026-09-15)** |
| 30 | corroboratedOn | signal `fetched_at` | OK |
| 31 | dumpDate | `date.today()` at finish start (1054) | OK |
| 32 | endDate | `str(info.endDate)[:10]` | OK |
| 33 | daysOnMarket | snapshot − startDate, **recomputed from earliestEvidenceDate when a li card predates** (144 live rows) or when start missing but li exists | doc-mismatch (comment: "snapshot_date − startDate" only) |
| 34 | daysOnMarketBasis | "startDate" (1,262) \| "startDate+linkedin" (144; also emitted with NO startDate — latent 0 rows); "" only when no evidence at all | doc-mismatch (comment enum `"startDate" | ""` + speculative future values) |
| 35 | censored | lowercase "true"/"false"; true iff startDate missing or < WATCH_SEED 2026-09-09 (string compare); 1,210 true live | trap (casing inconsistent with #13/#16) |
| 36 | repostCount | trailing "-N" from slug (externalPath \| url \| externalUrl); live 0×1253/1×150/2×2/3×1 | OK |
| 37 | lastResetDate | always "" (hardcoded 953; reserved for a watch feed that never came — 37 events unjoined per A6r) | trap (permanent empty; A6r P2) |
| 38 | applicationDeadline | regex "applications … accepted … until {Month D, YYYY}" from description; `endDate` fallback (0 live); "at least" floor qualifier dropped | trap (1,280/1,391 negative daysLeft on live postings; A1 P2) |
| 39 | daysLeftToApply | `deadline − snapshot` (int \| "") | OK (inherits #38 semantics) |
| 40 | workerSubType | facet_tags join (tagfacets phase; "" when not run) | OK |
| 41 | jobFamilyGroup | facet_tags join | OK |
| 42 | earliestEvidenceDate | startDate; li_date if `li_date < start[:10]` (string cmp); li when no start; "" when neither — equals min(available) on 1,406/1,406 live rows | OK |
| 43 | crossSourceRepostEvidence | `sig.match_method` when li predates start (defaults "title" if absent); can emit "titleMultiset" | doc-mismatch (enum ""\|reqId\|title; latent 0 live) |

**Tally: 29 OK / 6 doc-mismatch (#11, #28, #29, #33, #34, #43) / 8 trap (#8, #10, #17, #21, #24, #35, #37, #38).**
(Traps = code matches its local comment but the semantics can mislead a
consumer; doc-mismatches = comment/docstring promises ≠ code.)

## report.txt + JSON artifact reconciliation (scope item 4)
Re-derived every report line from the CSV itself: rows 1,406 / unique 1,406 /
descriptions 1,406 / locations enumerated 1,406 / startDate 1,406 /
matched=1,095 no_match=311 blocked=0 not_checked=0 / ΣnLocations 2,608 /
edges 6,644 — **all line-exact vs report.txt** (A1's claim re-verified).
JSON artifact: `signals_matched`=1,095 == CSV matched; `similar_edges`=6,644
== file; per-row nested `signals.status` == CSV `corroborationStatus` on
1,406/1,406 (0 mismatches). Different-source stats (drift risk, all
consistent today): "facet census" ← facets.json (list phase); "details
merged"/"similar-job edges" ← details state in-run; "facet-tagged rows" ←
facet_tags.jsonl. No stat is computed from a stale or divergent source
except the facets.json line (P3 above). No code consumer reads the CSV
(grep: only board_dump writes it) — it is purely the user-facing terminal
artifact, so encoding/BOM choices are consumer-facing contracts.

## _send_alerts + dump-vs-watch alert surface (scope item 5)
- The **dump has no alert path at all** (grep: no alert/telegram import);
  its "alert channel" is stdout + report.txt. All `_send_alerts` machinery
  lives in the watch (gha_board_watch.py:799-813): alerts.log always +
  GITHUB_STEP_SUMMARY always + Telegram when configured, chunked at 3,500
  chars, `html.escape`d per chunk, `send_telegram` never-raises (pinned by
  test_alerts.py:115-165). S7-era behaviors intact: NEW-cap 25 (767),
  GONE-cap 20 (780, pinned), REPOSTED-cap 10 (790, pinned), alert gate
  `new or gone or repost_events` (1056) — reposts alone alert (S8-E2).
- S9 paths that alert only implicitly or not at all: watch title-search
  fallback results appear in alerts solely as the "— N applicants" extra on
  NEW lines (the "+4 matches from 13 searches" line is stdout-only);
  watch title-search breaker/budget-stop are stdout-only; **dump**
  titlesearch breaker/done=false/details-freeze have no alert surface
  anywhere (P3 above). Nothing incorrectly alerts (no false positives
  found; run #5's silence was correct per C5).

## Verdict
**P0×0 / P1×0 / P2×3 (1 new synthesis + 1 extension + 1 confirmed) / P3×12.**
The CSV write machinery itself is mechanically sound (schema, quoting, BOM,
field counts, report/JSON reconciliation all exact), but the *contract
surface* around it is stale and leaky: 6 of 43 column comments/docstrings
disagree with the code, 8 columns carry consumer traps (2 of them P2-grade:
bucket applicant counts, dead-watch firstSeenDate), 4 of 6 CLI phases can
fail green, and the S9 phases added no alert visibility. Column catalog
delivered above for the fix wave.

## What I checked and found CLEAN
- CSV parse: header == CSV_COLUMNS (43), 1,406/1,406 rows × 43 fields, BOM
  utf-8-sig round-trip, 0 NULs, 0 bare CRs, \r\n terminators = 1,407,
  embedded LF newlines intact, QUOTE_MINIMAL quoting correct (0 field-count
  violations — re-verified).
- report.txt and JSON artifact: every count line-exact vs CSV (incl.
  matched/no_match/not_checked/blocked, edges, unique reqIds, ΣnLocations);
  JSON nested signals consistent 1,406/1,406; no stat drift on live data.
- Formula-injection scan: 0 cells with leading =/+/-/@/tab/CR across all
  43×1,406 cells (numeric negatives excluded).
- earliestEvidenceDate == min(startDate, linkedinPostedDate) on all rows;
  evidence tag == matchMethod on all 144 evidence rows (82 reqId + 62
  title); censored flag exactly matches (no start ∨ start < 2026-09-09) on
  all rows; matchMethod census reqId=695/title=400/""=311 matches CONTEXT.
- rc=2 paths: missing list file (details/titlesearch/finish), invalid
  --phase choice — all verified live; argparse rejects bad choices cleanly.
- Test suite: test_board_dump.py + test_s9_titlesearch.py = 113 passed;
  v2.3 earliest-evidence columns and deadline phrasings ARE unit-pinned
  (TestV21Columns), as are B5 statuses, CSV round-trip + BOM, column-count
  contract, GONE/REPOSTED digest caps, send_telegram never-raises.
- `--refetch-similar` semantics: key-absence predicate matches help intent
  (all live detail records carry the key; 0 rows eligible today).
- Dump CLI: no phase writes anything before its state-file guard (rc-2
  bail-outs leave the tree untouched except the empty out-dir mkdir).
