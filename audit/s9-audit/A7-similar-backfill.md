# A7 — similarJobs backfill + similar_edges integrity (read-only audit)

Scope: completeness of the similarJobs backfill (commit e779756, predicate fix
8297b12), edge derivation math, edge semantics, staleness predicate
correctness, backfill data quality, CSV consumption. All numbers below were
recomputed independently from `ingest/data/workday/*` and git blobs
(`1eb7325`, `a7c5aea`, `8297b12`, `e779756`); scratch scripts in
`/home/z/tmp-a7/`. Note: the round's docs say `.details.done.json` — no such
file exists; the real artifact is `nvidia_us_fulltime.details.jsonl`
(append-only, last-wins per reqId).

## Findings

### [P2] The `--refetch-similar` staleness predicate has zero test coverage — the exact line fixed in 8297b12 is unpinned
- Evidence: `rg -n refetch ingest/tests/test_board_dump.py` → only
  `"refetch_similar": False` in two args fixtures (lines 459, 560). No test
  constructs a done-state with `similarJobsCount` but no `similarJobs` list
  and asserts the row is refetched (or that a list-carrying row is NOT).
  `TestSimilarJobsCapture` / `TestFinishEdges` cover capture + edge
  derivation only.
- Why it matters: the count-vs-list bug shipped green once already (79d1f27 →
  8297b12) precisely because nothing pinned the predicate. A regression back
  to count-keyed (or a rename of the payload key) would again make the flag a
  silent no-op. This is the textbook "test gap on a critical path" P2.
- Suggested fix: one test in `TestSimilarJobsCapture` (or a new class):
  write `.details.jsonl` with a settled record `{reqId, info, hiringOrg,
  similarJobsCount: 5}` (no list) + a second settled record WITH a list, run
  `phase_details` with `refetch_similar=True` and a mocked
  `workday.detail_payload`, assert exactly the count-only reqId is re-fetched
  (and both list-bearing and unsettled rows behave). Negative twin: a record
  with an EMPTY list (`similarJobs: []`) must NOT be re-fetched (it carries
  the key).

### [P2] A failed refetch appends an error record that SHADOWS the previously-good record at finish time (latent — did not fire in this backfill)
- Evidence: `scripts/board_dump.py:392-395` — when `detail_payload` returns
  None during a refetch, the appended record is `{reqId, error:
  "detail_unreachable", attempts: prev+1}` with no `info`. Both `phase_details`
  (`done[d["reqId"]] = d`, line 335-336) and `phase_finish` (lines 970-972)
  build last-wins dicts over the append-only file, so the error record
  replaces the old good one: the CSV row would lose description, startDate,
  locations, and get `similarJobsCount = det.get(...) or 0` → 0
  (`_derive_csv_row` line 913) — silently, rc=0 — until a later successful
  details pass re-fetches it (self-heals via the unsettled→todo path; only 3
  consecutive strikes make it permanent).
- Why it matters / reachability: only the `--refetch-similar` path re-fetches
  settled rows, so the window is a backfill era-transition with a flaky
  network (429 walls are documented in this pipeline's history). On THIS
  dataset it did not fire: the current `details.jsonl` contains **0 error
  records** at all, all 1,300 appended backfill records are clean, and CSV
  `detailError` is empty on all 1,406 rows. The repo has already done one
  era-transition backfill and will plausibly do another (next new captured
  field), so the trap is reachable in a repeat of this exact workflow —
  especially if finish runs while a row sits at 3 strikes ("ALL enriched"
  prints even then).
- Suggested fix: on refetch failure, carry the previous good record forward
  instead of shadowing (e.g. if `prev.get("info")` exists, write
  `{**prev, "refetchError": "detail_unreachable", "attempts": n}` — or simply
  skip appending and only bump a side-car attempts counter); at minimum,
  `phase_finish` could prefer the last record WITH `info` over the last record
  outright, and the details phase should print a loud warning when a stale-
  refetch row ends the run unsettled.

### [P3] Commit 8297b12's message misstates the pre-backfill numbers ("only 60 the list" — actual: 106 carried the list; 60 = non-empty lists; refetch was 1,300, not 1,346)
- Evidence: recomputed from the `8297b12` git blob of `details.jsonl` +
  `list.jsonl`: 1,406/1,406 current rows had `similarJobsCount`; **106**
  carried the `similarJobs` list (85 retained + 21 of the 22 new v2.2
  requisitions), of which **46 were empty** → **60 non-empty** = the 60 unique
  edge sources behind the 293 pre-backfill edges. The backfill therefore
  refetched **1,300** rows (1,406 − 106) — exactly the +1,300 lines in
  e779756's `details.jsonl` diff — not the 1,346 implied by the message (and
  repeated in the round's task briefs).
- Why it matters: no data impact (the predicate reads the data, not the
  message), but the round's audit trail now carries two wrong numbers
  ("60 the list", "~1,346 refetched") that future auditors will re-derive and
  trip over; the real invariant is "106 carried the list, 1,300 refetched,
  1,406/1,406 after".
- Suggested fix: one-line correction note in the next commit/docs touch-up;
  no code change.

### [P3] `similarJobsCount` is the RAW API count while the captured list is hard-capped `[:5]` — count≠len becomes possible if the API ever exceeds 5 (the only count-vs-list trap found; today 0 divergence)
- Evidence: `scripts/board_dump.py:382-391` — `rec["similarJobsCount"] =
  len(sim)` (full API list) then `rec["similarJobs"] = [...]][:5]`; CSV col
  #17 passes the count through (line 913). Pinned as intentional by
  `test_capture_bounds_at_five_entries` (count=7, list len=5, "raw count
  preserved"). On this data: max count = 5, count==len on all 1,406 rows, so
  `sum(similarJobsCount) == len(edges) == 6,644` holds today.
- Why it matters: if the API ever returns >5, the CSV count column will exceed
  the edges derivable from the captured list, and nothing flags it (edges
  silently undercount vs the count). The code comment documents the API bound;
  this is a latent semantics divergence, not a live bug.
- Suggested fix: either document in the CSV column semantics ("count may
  exceed captured list; edges derive from the capped list") or add a finish-
  time consistency check that warns when `similarJobsCount >
  len(similarJobs)` on any row. No other count-vs-captured-list pairs exist
  (`nLocations`, `descriptionLength`, `repostCount` are all derived from the
  captured data itself — verified).

### [P3] Edges carry no board-resolution status: 2 of 1,253 targets are ended postings, and edge sources are drawn from ALL detail records, not the current board
- Evidence: `scripts/board_dump.py:1110` iterates `details.items()` (every
  reqId ever detail-fetched, incl. departed rows) rather than the current
  `list.jsonl` rows; targets are written verbatim with no on-board/ended
  marker. Data: 1,251/1,253 unique targets resolve to live board reqIds; the
  2 off-board targets (`JR2020665`, `JR2021751`) both resolve to detail
  records and to board snapshots in git history (ended postings kept as-is —
  dangling-but-real reqIds, title from the API). Today all 1,347 sources are
  on the current board only because the 60 departed reqIds happen to be
  count-only (no lists); a future finish after board churn would emit edges
  whose source row no longer exists in the CSV.
- Why it matters: a consumer joining edges to CSV rows gets 2 dangling targets
  today and, later, potentially dangling sources; nothing in the file says
  which.
- Suggested fix: optional — add `targetOnBoard: true/false` at write time
  (cheap set lookup), or restrict/annotate sources to current rows in the
  finish docstring. Cosmetic.

## Verdict
**0 P0 / 0 P1 / 2 P2 / 3 P3** — The backfill itself is COMPLETE and exactly
reproducible: 1,406/1,406 rows carry the list, 6,644 edges == Σ list lengths
to the digit, zero error/duplicate/self/off-shape edges, and the 8297b12
predicate is correct in code. The residue is one missing test pin on the
fixed predicate, one latent shadowing path on refetch failure, and
documentation-level inaccuracies.

## What I checked and found CLEAN

- **Completeness (details)**: 2,766 records / 1,466 unique reqIds (1,406
  current + 60 departed); last-wins: **1,406/1,406 current rows carry the
  `similarJobs` list** (claim verified); 0 current rows lack a detail record;
  0 last-wins error rows; 0 records with `info` but missing the list key that
  are still on the board (the forever-stale shape — none).
- **List-length distribution**: min 0 / median 5.0 / max 5; histogram
  {0: 59, 1: 8, 2: 11, 3: 11, 4: 4, 5: 1313}; Σ = 6,644. **No hubs** (API
  caps at 5; max in-degree 26 — `JR2021625`/`JR2021345`, popular role
  titles; max out-degree 5).
- **Empty lists (59) are genuine API answers, not fetch artifacts**: every
  one sits on a record with full `info` and substantial descriptions
  (3,763–10,060 chars — not thin/error payloads), `similarJobsCount == 0`,
  and the file contains **zero** error records of any kind (an error fetch
  writes `{reqId, error, attempts}` with no list — none exist). 13 of the 59
  came from the refetch (fresh 2026-09-15 API answer), 46 pre-existed.
- **Edge math (exact)**: recomputed the finish-phase derivation
  (`board_dump.py:1109-1121`, including the `s.get("reqId") or
  _slug_req_id(...)` fallback and empty-srid skip) → **6,644 edges, EXACT
  match with the file in order and content**. Relation: 6,644 = Σ
  len(similarJobs) over last-wins detail records (the 60 departed contribute
  0; 0 entries skipped for unidentifiable slugs). **Directed, one line per
  (source, rank) pair, no dedup, no ÷2**: 6,644 directed = 5,107 undirected
  pairs, of which 1,537 reciprocal (both directions) + 3,570 one-way.
  Cross-checks: CSV Σ similarJobsCount = 6,644; JSON `similar_edges` = 6,644;
  report.txt "similar-job edges: 6644"; pre-backfill file had 293 (=
  6,644 − 6,351 net lines in e779756's diff).
- **Edge semantics**: `similar_reqId` values are **Workday requisition ids**
  (`^JR\d+$` on 100% of sources and targets) derived from the CXS
  `externalPath` slug via `_slug_req_id` (repost `-N` suffix stripped) — NOT
  LinkedIn card ids or external ids. All 1,347 sources on the current board.
- **Spot-verification (25 edges: first 5, middle 10, last 5, 5 random)**:
  25/25 — source on board, target on board, rank consistent with the source's
  own list position, and `similar_title` EXACTLY equals the target's board
  title after whitespace/case normalization. 0 mismatches.
- **Self-edges: 0. Duplicate directed pairs: 0. Ranks all within 1..5** (and
  rank preserves original list position when an unidentifiable entry is
  skipped — pinned by `test_edges_file_rank_and_skip_unidentifiable`).
- **Staleness predicate (8297b12)**: re-derived from the git diff — OLD
  (79d1f27): `"similarJobsCount" not in done[req]` → on the pre-backfill data
  1,406/1,406 had the count → **stale = 0, flag was a no-op** (bug confirmed;
  simulated on the 8297b12 blob: OLD=0 vs NEW=1,300). CURRENT
  (`board_dump.py:354`): exactly `"similarJobs" not in (done.get(r["reqId"])
  or {})` — a count-only record IS refetched now. Live proof: `JR2019800`
  (req on the Sep-10 board, gone at v2.1, back at v2.2) sat count-only
  through the v2.2 regen and was caught and refetched by the fixed predicate
  (2 records: count-only → full list). Post-backfill simulation: 0 stale
  (idempotent). The 60 departed count-only reqIds are correctly out of scope
  (predicate iterates `list.jsonl` rows only) and contribute 0 edges.
- **Backfill record quality**: the 1,300 appended records — 100% uniform keys
  `{reqId, hiringOrg, info, similarJobs, similarJobsCount}`, 0 without info,
  0 without the list, 0 error/attempts markers, 0 identical duplicate lines,
  appended in strict `list.jsonl` order (clean sequential batching; batch
  boundaries unobservable because detail records carry no timestamp — minor
  observability note, not a defect). All refetches happened 2026-09-15
  between a7c5aea (05:08Z) and e779756 (08:02Z); CSV `dumpDate` = 2026-09-15
  on all rows; `detailError` empty on all 1,406 rows.
- **CSV consumption**: CSV carries exactly one similar-derived column — #17
  `similarJobsCount` (per-row API count passthrough, not edge-derived);
  1,406 rows × 43 cols; **full recompute: CSV similarJobsCount ==
  len(details similarJobs list) on 1,406/1,406 rows**; CSV reqId set ==
  board reqId set. `similar_edges.jsonl` is written only by `phase_finish`
  and consumed by NOTHING else in the repo (rg over scripts/, ingest/,
  .github/: no readers). The watch (`gha_board_watch.py`) ignores
  similarJobs entirely (extracts locations/startDate/timeType/hiringOrg/
  description only — fixture models the key, code never reads it).
- **Downstream products consistent**: JSON `count=1406, details_merged=1406,
  similar_edges=6644`, all 1,406 JSON rows carry the list (Σ lens 6,644);
  report line matches; worktree clean vs e779756 for data + scripts (no
  uncommitted drift).
- **Tests**: `TestSimilarJobsCapture` (2) + `TestFinishEdges` (2) re-run
  green (4 passed) — capture shape, raw-count-vs-capped-list, rank/skip
  semantics, empty-edges file all pinned.
