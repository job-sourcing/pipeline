# Facets phase + tagfacets state + slug/facet tagging surface (S9-C3)

Scope: `scripts/board_dump.py` `--phase tagfacets` (facet tag computation,
done-marker/resume), the `facet_tags.jsonl` artifact + its consumers
(finish/CSV/report/JSON), the `facets.json` census, current data state, and
the a7c5aea "tagfacets done-marker population drift (wipe+rerun)" fix.

## Findings

### [P1] tagfacets done-marker is population-blind — the drift WILL recur on the next board refresh (fix was data-only, no code guard exists)
- Evidence:
  - `scripts/board_dump.py:747-751` — resume state = set of `(facetDone,
    value)` **descriptor pairs** read from marker lines; `:763-765` — `if
    (param, descriptor) in done_pairs: continue` skips the pair **wholesale,
    without re-checking the sub-list population**. The value enumeration
    source is a FRESH unfiltered page-0 (`:736` `workday._page(board, {}, 0,
    cfg)`), so only *brand-new facet values* self-heal; **new rows under
    existing values get +0 tags**.
  - The "fix" in a7c5aea touched **no code**: commit stat = data files +
    `scripts/s9_port_probe.py` only; `phase_facet_tags` is byte-identical
    since 9822009 (S8-E3) — verified by extracting the function from both
    commits and diffing (IDENTICAL). The artifact was wiped and re-emitted
    (pre 2,811 lines / 1,395 tagged → post 2,833 / 1,406; 21 markers
    unchanged).
  - **Reproduced with the shipped code** (read-only simulation, /tmp/c3-sim):
    seeded one done pair + a board that gained a row under it → re-run
    prints `resuming: 1 (facet, value) pairs already tagged`, writes **+0
    tag rows**, exits **rc=0**. The new reqId ships with empty
    workerSubType/jobFamilyGroup.
  - This exact failure already happened at the Sep-15 refresh: board
    a7c5aea^ 1,395 rows (all tagged) → a7c5aea 1,406 rows; the **22 new
    reqIds were precisely the 22 untagged rows pre-fix** (measured:
    POST-board reqIds not tagged in the PRE file = 22, all new, 0
    old-but-untagged). No new facet descriptors appeared (21→21 markers), so
    100% of new rows were affected.
- Why it matters: the dump flow's refresh cycle (`--phase list` re-run →
  tagfacets → finish) is the normal operating mode; every future refresh
  that adds rows under already-done values (i.e. nearly all of them —
  Engineering/Sales/… are stable descriptors) silently degrades CSV cols
  #40/#41 for exactly the newest rows. Nothing gates, nothing fails (rc=0,
  exit clean); the only trace is a report count a human must think to
  compare against `rows: N`.
- Suggested fix (concrete):
  1. Make the marker population-aware: write `{"facetDone": param, "value":
     descriptor, "n": len(sub_rows)}` and on resume fetch the value's
     sub-list page-0 (1 request/value; ~21 total for nvidia) — re-run the
     pair when the current total ≠ stored `n` (row lines are idempotent
     last-wins at finish, so re-emission is safe).
  2. Add a finish-side coverage gate mirroring the titlesearch meta gate
     (`board_dump.py:1002-1024`): when `facet_tags` is non-empty and
     `tagged∩board < board`, emit a stderr warning + a report line
     `facet tag coverage: X/Y (Z untagged)` (optionally non-zero exit unless
     an opt-out flag), so a stale artifact can never ship silently.
  3. Re-pin the resume test (see P2 below) to model board growth.

### [P2] An INCOMPLETE sub-list still writes its facetDone marker — a mid-list network failure permanently strands the un-fetched tail
- Evidence: `scripts/board_dump.py:787-788` writes the marker
  unconditionally after `iter_board_postings` returns;
  `:791-794` consults `sub_meta.get("complete")` **only to change the
  printed note** (", INCOMPLETE") — the marker is already on disk and the
  phase continues to the next value, ending `rc=0` (`:796-798`). The
  underlying B1 semantics (`workday.py:524-528`) return `(partial rows,
  complete=False)` on a mid-list page failure without raising.
- Why it matters: rows beyond the failure page under that value are never
  tagged AND the pair is marked done — the P1 drift class triggered by a
  transient network error instead of a board refresh. Reachable in normal
  operation (~141 pages of sub-list pagination per full run).
- Suggested fix: write the marker only `if sub_meta.get("complete")`;
  otherwise leave the pair unmarked so the next run retries it (row lines
  already written are harmless duplicates, last-wins at finish — the
  phase's own docstring at `:722-725` already relies on this).

### [P2] Finish consumes the tagfacets artifact with no staleness/coverage gate — stale artifact ships untagged rows silently
- Evidence: `scripts/board_dump.py:980-987` folds `facet_tags.jsonl`;
  `:874`, `:956-957` derive CSV #40/#41; `:1098-1099`, `:1135`,
  `:1183-1187` enrich JSON + report. Nowhere is the artifact compared to
  the current board (contrast the S9 titlesearch completion gate at
  `:1002-1024` and the index-done gate at `:992-1000`). The report line
  `facet-tagged rows: workerSubType=N …` is informational only and (see
  P3) can even overcount.
- Why it matters: this is the shipping seam of the P1 drift — the artifact
  is append-only and never invalidated when `list.jsonl` gains rows.
- Suggested fix: same finish-side coverage line/gate as P1 item 2; also key
  the artifact to the list snapshot (e.g. compare against `facets.json`'s
  `capturedAt`/`total`) if a hard gate is wanted.

### [P2] The resume test pins the population-blind skip as intended behavior — the drift is test-blessed, not just untested
- Evidence: `ingest/tests/test_board_dump.py:1525-1554`
  (`test_resume_skips_done_pairs`) — docstring: "completed pairs (marker
  present) are **never re-fetched**"; asserts the done pair's sub-list is
  not fetched and its rows are not re-emitted. No test anywhere models a
  board gaining rows under an already-done pair (the exact Sep-15
  scenario), an INCOMPLETE sub-list, or finish coverage vs board size.
- Why it matters: any future fix to the P1 will need this test rewritten;
  as it stands the suite would have kept the drift green forever (and did
  — the drift shipped through 1,013→1,055 green tests).
- Suggested fix: extend the fixture so the second run's board/sub-list
  contains a new reqId under the done pair and assert it gets tagged (or,
  post-fix, that the pair is re-checked); add the INCOMPLETE-marker test
  and a finish coverage-report test.

### [P3] `facet_tagged_rows` and the report counts include off-board reqIds — misleading after a no-wipe refresh
- Evidence: `scripts/board_dump.py:1135` (`"facet_tagged_rows":
  len(facet_tags)`) and `:1183-1187` count **all** reqIds in the artifact;
  the artifact is append-only and nothing prunes departed reqIds.
  Currently exact (1,406 = board; 0 stale — verified), but only because of
  the wipe; after the next no-wipe refresh the counts would include
  departed reqIds and overstate coverage while new rows go untagged.
- Suggested fix: count `len(facet_tags.keys() & req_ids)` and report
  coverage as `X/Y rows`.

### [P3] list↔tagfacets facet-arg consistency is operator-discipline only
- Evidence: `scripts/board_dump.py:726-727` (docstring: "Run with the SAME
  --country/--time-type as --phase list") — no enforcement. The dump's
  applied facets ARE persisted (`facets.json` `appliedFacets`, written at
  `:282-305`) but `phase_facet_tags` never cross-checks them; it re-resolves
  from the fresh page-0 (`:742-743`). A tagfacets run with a *narrower*
  country/time-type than the list would silently leave the out-of-slice
  rows untagged; a *wider* one wastes requests tagging off-board reqIds
  (harmless to the CSV join).
- Suggested fix: on phase entry, read `facets.json` `appliedFacets` and
  hard-fail (rc=2) on mismatch with the resolved `dump_facets`.

### [P3] a7c5aea's commit message misdescribes the drift round's magnitude (cross-ref)
- Evidence: message says "board refresh Sep-15: +93/-82"; measured from the
  committed list vintages: **+22 new / −11 gone** (net +11; 1,395→1,406).
  The 22 is exactly the untagged-pre-fix count (independently confirmed
  here). Cross-refs S9-A5/S9-C6's finding that the +93/−82 number matches
  no vintage pair; cosmetic, but the permanent record understates by 4×
  how many rows the drift silently degraded.
- Suggested fix: none possible retroactively; note for future commit
  messages to use code-computed diffs (the watch digest already does).

## Verdict
**P0×0, P1×1, P2×3, P3×3** — the tagfacets surface is currently complete
and internally consistent (1,406/1,406 tagged, exact census parity, zero
value drift across the wipe+rerun), but the done-marker design that caused
the Sep-15 drift is **unchanged and unguarded**: the fix was a data wipe,
not a code fix, and the recurrence is mechanically certain on the next
board refresh that adds rows under existing facet values (demonstrated with
the shipped code, rc=0, +0 tags).

## What I checked and found CLEAN
- **Done-marker keying adjudicated**: keyed on `(facetParameter,
  descriptor)` pairs — NOT snapshot hash, NOT date, NOT row count.
  Descriptor-keyed (not facet-id) means a renamed value re-tags itself
  (mild self-healing); a count→0→count>0 value does not.
- **Wipe+rerun history fully accounted** (a7c5aea^ vs a7c5aea vs worktree):
  pre 1,395/1,395 tagged (21 markers); post 1,406/1,406 tagged (21
  markers); diff = +44 new-row lines (22 reqIds × 2 params), −22 gone-row
  lines (11 × 2), 74 deleted/re-added lines that are an **identical
  multiset** (pure server-order reordering, zero value changes), 0 marker
  changes. Tag stability: 1,384 common reqIds, **0 value changes, 0 params
  lost/gained**. Worktree file byte-identical to the a7c5aea blob (no
  post-fix drift).
- **Current data state**: 1,406/1,406 rows carry BOTH workerSubType and
  jobFamilyGroup; 0 empty, 0 stale reqIds, exact parity with
  `list.jsonl`; CSV cols #40/#41 match the artifact on **all 1,406 rows**
  (0 mismatches — full check, not a sample).
- **Independent cross-validation**: the tag value distribution reproduces
  the server's own list-time `facets.json` `facets_filtered` census
  EXACTLY — workerSubType 1226/117/23/40, jobFamilyGroup 901/163/80/67/
  62/33/28/23/17/15/5/5/4/2/1 (both sum to 1,406). Every row's tag is
  corroborated by the census captured at 2026-09-15T04:50, pre-tagging.
- **Spot-checks (56 rows, incl. the required 15)**: all 23 Intern (Fixed
  Term) rows have Intern/Internships titles (initial regex flagged 15 —
  all are the "NVIDIA 2027 Internships: …" family; zero genuine
  contradictions); 40/40 NCG titles contain "New College Grad"; 0 rows
  titled Intern/NCG tagged otherwise; Univ Employment (23 rows) is 100%
  Intern (Fixed Term) — coherent with NVIDIA's taxonomy; Management×
  jobFamilyGroup spread sane; Sales/Engineering rows sane vs titles +
  locations. Details payloads contain **no** workerSubType/jobFamilyGroup-
  like field (key census over all detail records), so no tag can
  contradict raw details — the facet-list is the only source, as designed.
- **Tags vs details independence** (scope Q2): tag computation reads ONLY
  facet-partitioned list sub-lists (`phase_facet_tags` never opens
  `details.jsonl`) — a req with missing/failed details is tagged exactly
  like any other (not skipped, not emptied). Currently moot: 0
  detailError rows, details merged 1,406/1,406.
- **CSV column provenance verified**: facet-fed columns are **#40
  workerSubType and #41 jobFamilyGroup only** (the task brief's #41/#42
  guess is off by one — #42 earliestEvidenceDate / #43
  crossSourceRepostEvidence are S9 v2.3 signal-fed; #5 timeType, #14
  stateCodes, #15 country are detail-fed). Header verified against
  CSV_COLUMNS (`:145-146`) and the actual file.
- **Facet inventory** (scope Q2): tagged params = `workerSubType` +
  `jobFamilyGroup` (`_TAG_FACETS`, `:176`). The census (`facets.json`)
  additionally records jobFamilyGroup, workerSubType, timeType,
  locationMainGroup, locationHierarchy1/2, locations (7 facets / 190
  values) — census is informational only, does not feed the CSV. 21
  markers = 6 global workerSubType + 15 global jobFamilyGroup values with
  count>0; the two slice-empty ones (Academic (Fixed Term), Regular
  Employee (Fixed Term), 1 global row each) cost 2 harmless empty
  sub-lists.
- **Finish interaction** (scope Q5): finish re-derives nothing facet-side;
  it is a pure consumer (fold at `:980-987`). Marker/corrupt lines are
  skipped (`:982-983`); duplicate tag lines are last-wins (pinned by
  `test_duplicate_tag_lines_are_last_wins`). No titlesearch-style gate —
  see P2 — but also no crash paths: absent file → empty columns (pinned),
  malformed lines tolerated.
- **Other consumers**: nothing else reads `facet_tags.jsonl` — watch
  (`gha_board_watch.py`) neither consumes nor refreshes it (grep-verified);
  the artifact has exactly one producer and one consumer, both in
  board_dump.py.
- **2,000-cap interaction**: a capped sub-list raises RuntimeError → rc=1
  fail-loud (`:778-780`; `workday.py:647-657`), never silent truncation;
  current largest sub-list (Engineering) = 901 < 2,000.
- **Tests** (scope Q6): 11 facet-surface tests, all green (run this
  session): `TestPhaseFacetTags` (6 — markers written + dump-facets
  threading, resume-skip, clean rc=2 errors, silent no-facet board,
  end-to-end into CSV) + `TestFinishFacetTags` (3 — join+report, absent
  file, last-wins) + 2 `_derive_csv_row` v2.1 tag tests (`:1150-1154`).
- CSV encoding utf-8-sig confirmed (`:1141`); report/JSON lines
  reconcile with the data (facet-tagged rows: 1406/1406; facet census 7
  facets/190 values).
