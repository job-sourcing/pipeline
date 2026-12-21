# A2 — board_dump.py details phase + the capture contract

Scope: `scripts/board_dump.py` `phase_details` (+ `_slug_req_id`, `_load_jsonl`,
`_append_jsonl`), the `--refetch-similar` backfill, similarJobs capture, RAW
fidelity, and the details-phase progress counter. Verified against the live
`ingest/data/workday/nvidia_us_fulltime.details.jsonl` (2,766 lines / 1,466
unique reqIds / 1,300 intentional last-wins duplicates) plus two read-only
simulations of `phase_details` in /tmp using the real module.

## Findings

### [P1] A transient failure during `--refetch-similar` shadows a settled record: finish then ships the row as detail_unreachable with detail columns and similarJobsCount regressed
- Evidence: `scripts/board_dump.py:392-395` — on `payload is None` the phase
  appends a bare `{"reqId", "error": "detail_unreachable", "attempts": 1}`
  record even when `done[reqId]` was fully settled (the refetch target). The
  done-dict is last-wins in file order (`board_dump.py:334-336`), and
  `phase_finish` loads the same way (`board_dump.py:970-972`), so the error
  record becomes the effective one. **Reproduced with the real code** (tmp
  simulation): a settled count-only-era record (info + similarJobsCount=3)
  followed by one failed refetch ⇒ finish sees `info=None`,
  `error=detail_unreachable`, `similarJobsCount=None` → CSV `similarJobsCount`
  goes 3→0 (`_derive_csv_row` `or 0`, `board_dump.py:913`), description/
  locations/startDate/hiringOrg all empty, `detailError=detail_unreachable`.
  The old record survives on disk but every consumer uses last-wins.
- Why it matters: `--refetch-similar` is the documented S8-F backfill flow
  (flag help `board_dump.py:1218-1221`: run it, then finish). Transient
  detail failures are exactly what motivated the 3-strike machinery
  (S7-A2 H), i.e. normal-operating conditions; 1,300 refetches ran clean on
  2026-09-15 (verified: 0 error records in the file), but one 429 in that
  run would have silently downgraded a fully-enriched row in the shipped
  CSV. Self-heals only if the operator happens to run plain
  `--phase details` again before finish.
- Fix: in the error branch, when `done[reqId]` already has `info`, do NOT
  append a bare error record — either skip (leave the old record effective
  and count it as "refetch failed, old retained") or append a merged record
  carrying the previous `info`/`hiringOrg`/`similarJobsCount` plus a
  `refetchError` marker. At minimum, preserve `similarJobsCount` from `prev`.

### [P2] three_strikes is permanent, reqId-keyed only, with no override: 3 transient 429s across runs freeze a row forever, and a board-side rename (same reqId, new externalPath) is never revisited
- Evidence: `board_dump.py:340-344` — `three_strikes` and `todo` filter on
  `r["reqId"]` alone; the error record (`board_dump.py:394-395`) stores no
  externalPath and no error class. `workday.detail_payload`
  (`ingest/jobsearch/sources/workday.py:214-219`) collapses every exception
  (429, 5xx, DNS, 404) into `None` → one undifferentiated
  `detail_unreachable`. There is no CLI flag to reset attempts or force a
  retry (argparse `board_dump.py:1199-1246`); recovery requires manual file
  surgery. Attempts do reset after any success (last record wins), which is
  the only mitigation.
- Why it matters: the 2-min-kill doctrine means an operator legitimately
  re-runs details 3× within minutes during a rate-limit window — that's a
  permanent hole in every subsequent artifact. Because the strike set
  ignores externalPath, a posting the board renamed (same reqId, new slug —
  the exact scenario the S8-C repost analysis documents) can never be
  re-fetched after 3 strikes, and nothing records which path failed.
  Currently latent: 0 error records in the live file.
- Fix: (a) record `externalPath` (and HTTP status class when available) on
  the error record; (b) key the strike exclusion on `(reqId, externalPath)`
  or reset `attempts` when the list row's externalPath changes; (c) add
  `--retry-errors` to clear/ignore the cap for one run; (d) treat 404/410
  as terminal-gone and 429/5xx as retryable with a time-based rather than
  count-based cap.

### [P2] A 200-OK dict payload without `jobPostingInfo` produces an `info: {}` zombie: never settled, never error-counted, retried on every run forever
- Evidence: `board_dump.py:377-379` — `info = payload.get("jobPostingInfo")
  or {}` and `rec["info"] = info`; an empty dict is falsy, so
  `settled` (`:339`) excludes it, but the record has no `error` key so
  `three_strikes` (`:340-342`) excludes it too. `workday.detail_payload`
  (`workday.py:220`) returns ANY dict payload as success
  (`fetch_json` raises on non-200 via `raise_for_status`,
  `sources/base.py:191`, so the trigger is a 200 body with an error
  envelope or `jobPostingInfo: null`). **Reproduced**: 3 simulated runs →
  3 appended `{"reqId", "info": {}, "hiringOrg": null,
  "similarJobsCount": 0, "similarJobs": []}` records, phase prints
  "0 error rows" each time, row re-enters todo every run.
- Why it matters: unbounded re-fetching and file growth with zero
  accounting; the CSV row shows `detailError=""` (not unreachable) while
  carrying no detail-derived columns — the S7-A1 F1 "honest unknown"
  branch (`board_dump.py:848`) does not trigger because `detail_error` is
  empty. Latent (0 occurrences in live data) but a single WAF/interstitial
  JSON 200 would start the loop.
- Fix: in the success branch, treat a missing/non-dict `jobPostingInfo` as
  a failure — record `error: "detail_unreachable"` (or a distinct
  `detail_malformed`) with attempts, or store `info: null` explicitly and
  branch on `isinstance(info, dict)` at load/settled time.

### [P2] `--refetch-similar` (new S8-F surface) shipped with zero test coverage
- Evidence: `ingest/tests/test_board_dump.py:457-461` — `_det_args` defaults
  `refetch_similar: False` and no test ever passes True (grep for
  `refetch_similar` + True: no hits; only `:459` and `:560`, both False).
  The stale predicate (`board_dump.py:351-355`), its disjointness from
  `todo`, idempotence across repeat runs, batch mixing, and — critically —
  the P1 failure interaction above are all unasserted.
- Why it matters: the 3-strike orchestration shipped untested once before
  (test docstring `test_board_dump.py:465-467` says exactly this); the same
  gap recurs on the newer, riskier path (it re-fetches 1,300 settled rows
  and can downgrade them).
- Fix: port the `TestPhaseDetailsResume` harness to a
  `TestRefetchSimilar` class: (1) stale selection keyed on similarJobs-key
  presence, (2) success replaces the record last-wins, (3) failure appends
  an error record (documenting the P1 behavior or its fix), (4) second run
  with `refetch_similar=True` is a no-op, (5) batch accounting when todo
  and stale mix.

### [P3] Details-phase progress counter overstates from the start: `settled` is done-based (includes 60 ghost reqIds no longer in the list) and refetch-similar double-counts stale rows
- Evidence: `board_dump.py:358-361` and `:398-400` print
  `len(settled) + i / len(rows)`. Live data: details file has 1,466 unique
  reqIds vs 1,406 list rows — 60 "ghost settled" reqIds (count-only-era
  records of postings absent from the current list; they also permanently
  lack the similarJobs list because `stale` iterates list rows only,
  `board_dump.py:352-354`). So the counter starts at 1,466/1,406 and, on a
  refetch-similar run where stale rows are already inside `settled`, runs
  up to (1466+150)/1406 ≈ 1616/1406 (~15% overrun). Verified numerically
  against the live files.
- Why it matters: cosmetic only (known S8 P3, confirmed still present and
  now amplified by refetch-similar and by list refreshes shrinking the
  board), but "ALL 1406 rows enriched" / the x/y total can exceed y and
  misleads an operator gauging remaining work.
- Fix: compute `settled_in_list = len(settled & {r["reqId"] for r in
  rows})` and print that; when refetching, track a separate
  "(i refetched / N stale)" counter.

### [P3] RAW-fidelity doc claim overstates: hiringOrganization is reduced to `.name`, `jobPostingInfo: null` is coerced to `{}`, and non-jobPostingInfo top-level fields are dropped
- Evidence: module docstring `board_dump.py:15-17` claims "RAW-preserved
  (every jobPostingInfo field + hiringOrganization + similarJobs list)".
  Code: `rec["hiringOrg"] = org.get("name")` (`:380-381`) keeps only the
  name (identifier/logo/etc. dropped); `payload.get("jobPostingInfo") or
  {}` (`:377`) conflates "absent/null" with "empty object" (feeds the P2
  zombie above); `userAuthenticated` and any other top-level fields are
  dropped (`workday.py:206-212` docstring lists it as part of the payload).
  Inside `info` itself fidelity is exact: the dict is stored verbatim (20
  distinct fields in live data; keys absent rather than nulled — e.g.
  `endDate` present in 45/1,466 rows, null in 0).
- Why it matters: the claim is the capture contract downstream consumers
  rely on; "hiringOrganization" reads as the full object.
- Fix: either store the full `hiringOrganization` dict (cheap, one per
  row) or reword the docstring to "hiringOrganization.name"; store
  `info: null` when the key is absent rather than `{}`.

### [P3] similarJobs count/list can diverge and unidentifiable entries vanish without any accounting
- Evidence: `board_dump.py:382-391` — `similarJobsCount = len(sim)` counts
  the RAW list (before the non-dict filter and the `[:5]` slice), while the
  stored list is filtered and sliced; tests pin the divergence as intended
  (`test_board_dump.py:1206-1212`: count=7, list=5). At edge generation
  (`board_dump.py:1112-1115`) entries whose slug yields no reqId
  (`_slug_req_id` returns `""` when the slug has no `_`, `:179-187`) are
  skipped with `continue` — no counter, log, or report line records the
  drop. Live data: 6,644 entries, 0 empty reqIds, 0 non-dicts, count==len
  everywhere, 0 self-edges from the `-N` strip; 6,642/6,644 edge targets
  join the current list (2 danglers: JR2020665, JR2021751 — postings gone
  from the board, correct to keep).
- Why it matters: if the board raises the similar cap beyond 5 or changes
  slug format, edges silently shrink while `similarJobsCount` stays "raw"
  — a silent coverage regression with no signal.
- Fix: count dropped/unidentifiable entries at capture (e.g.
  `rec["similarJobsDropped"] = len(sim) - len(rec["similarJobs"])`) and
  surface a total in the finish report next to "similar-job edges".

## Verdict
P0: 0 · P1: 1 · P2: 3 · P3: 3 — checkpointing itself is honest (per-row
append+flush, last-wins reload verified against 2,766 live lines), but the
new `--refetch-similar` path can downgrade settled rows on a transient
failure and shipped untested; the 3-strike cap has no escape hatch.

## What I checked and found CLEAN
- **Per-row checkpointing honesty (Q1)**: every record is written+flushed
  the moment it is fetched (`board_dump.py:396-397`); a mid-batch SIGKILL
  loses at most the in-flight line, which `_load_jsonl` tolerates as a
  corrupt tail (`:227-230`; a truncated JSON object prefix can never parse,
  so no valid-but-partial record can result). Reload semantics verified:
  `done[d["reqId"]] = d` in file order = append order = chronological —
  all 1,300 duplicate reqIds in the live file have their LAST record as the
  similarJobs-bearing refetch, i.e. last-wins works as documented. All
  three consumers (details :334-336, titlesearch :580-582, finish :970-972)
  load identically — no consumer double-counts the 1,300 duplicate lines
  (similar_edges = 6,644 = exactly the live entry total).
- **No duplicate fetch of settled rows**: `todo` excludes settled; stale
  (refetch) ∩ todo = ∅ by construction (`settled` vs not-settled); list
  reqIds are unique (1,406/1,406); a successful refetch makes the row
  non-stale (key-presence predicate — `similarJobs: []` from a board with
  no similar jobs still counts as fresh, verified: 59 in-list rows have
  count 0 and all carry the key), so repeat `--refetch-similar` runs are
  idempotent.
- **Batch accounting boundaries**: `todo + stale` then one `[:batch]`
  slice; the run's end message and remaining-count are consistent; no
  reqId can be fetched twice within one run.
- **`_slug_req_id` derivation (Q4)**: `…/Title_JR2018179-3` → `JR2018179`
  (repost suffix stripped, requisition-level join by design); trailing
  slash, empty path, title-internal underscores, and missing `_` all
  handled; matches the list-phase key (`workday.py:489-490` bulletFields
  reqId — all 1,406 live list reqIds are bare `JR\d+`, 0 rows lack
  bulletFields, so bullet-vs-slug derivations agree in practice); 0
  self-edges live despite the strip making them representable.
- **`attempts` accumulation**: `prev.get("attempts") + 1` over the
  last-wins record is correct across arbitrary interleavings of
  error/settled records; a success resets effectively (settled record
  carries no attempts); each reqId is fetched at most once per run, so
  attempts == failed-runs-since-last-success. Test coverage exists for the
  accumulation and the settled-never-refetched invariant
  (`test_board_dump.py:495-543`).
- **RAW info fidelity (Q5, inasmuch as claimed)**: `rec["info"] = info`
  stores the jobPostingInfo dict verbatim — 20 fields in live data, no
  field selection, nulls round-trip (would be preserved; currently no
  null-valued fields — absent keys, not nulls). CSV coercion
  (`det.get(...) or 0/""`) is presentation-layer only.
- **Progress counter (Q6)**: confirmed still cosmetic — it never gates any
  control flow; exit code and the "remaining" message derive from
  `len(todo) - len(batch)`, not the counter.
- **Concurrency note (not a finding)**: the details phase takes no file
  lock, so two concurrent invocations would double-fetch and interleave
  appends; under last-wins this stays correct (error-record interleaving
  can only undercount attempts → more retries, never fewer), and no other
  component writes details.jsonl (gha_board_watch does not touch it). No
  fsync — acceptable under the process-kill doctrine, would lose
  flushed-but-unsynced lines only on power loss.
