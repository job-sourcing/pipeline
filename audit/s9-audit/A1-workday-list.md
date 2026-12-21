# A1 — Workday CXS listing primitive (`ingest/jobsearch/sources/workday.py`)

Scope: `iter_board_postings` / `list_board` / `_page` / `_paginate` /
`_iter_partitioned`, `resolve_facets` / `facet_values` / `facet_census`,
`detail_payload`, `parse_board` / `discover_board_config`, timeouts/sleeps,
and a dedicated hunt for silent-truncation-as-complete. All behavior claims
verified against the committed data in `ingest/data/workday/` (list.status,
facets.json, list.jsonl, ats_seed) plus read-only python simulations with
`fetch_json`/`_page` monkeypatched (no network).

## Findings

### [P1] `fetch()`'s private pagination loop steps by a FIXED +20 offset — B2 violation, silently skips cards when a page serves < limit
- File: `ingest/jobsearch/sources/workday.py:430` — `offset += _PAGE_LIMIT`
  inside `_fetch_board`'s loop (lines 409–438), while the canonical
  `_paginate` at line 523 does `offset += len(postings)` and
  `iter_board_postings`' own docstring (lines 621–623) states "adaptive
  offset (advances by len(page postings), never a fixed step — pages can
  return <limit; a fixed step SKIPS cards)".
- Empirically reproduced (mocked `_page`): a board of 40 where page 0
  serves 17 postings → `fetch()` requests offsets `[0, 20]`; cards 17–19
  are NEVER fetched — 37/40 jobs returned, 3 silently gone. Reachable in
  normal operation: `fetch` is registered as the "Workday" source
  (`sources/__init__.py:68`) and is in `DEFAULT_SOURCES`
  (`sources/__init__.py:91`), so every default `search_all_sources` run
  (CLI search / alerts) goes through this loop. This is exactly the
  copy-drift class the primitive was created to kill ("was copy-drifted
  4x…", line 617) — this 5th copy survived the consolidation.
- Fix: `offset += len(postings)` (one line, mirrors `_paginate`). Add a
  regression test with a short mid-list page (none exists — see the test
  gap finding below).

### [P2] `_paginate` has an unbounded loop: page-0 `total=0` with non-empty postings never terminates (no page cap, no dedup-stall break)
- File: `ingest/jobsearch/sources/workday.py:509–532`. Break conditions
  are `if total and offset + len(postings) >= total` (line 519 — skipped
  when `total==0`) and `if not postings` (line 521 — never fires while
  the server keeps serving rows). `_MAX_PAGES=60` (line 61) exists ONLY in
  `_fetch_board`, not in the exhaustive loop.
- The module's own docstring documents the wrap-around quirk (line 15–16:
  "offset past the result count WRAPS AROUND to page 0"), so a page-0
  that reports `total=0` while serving postings (server inconsistency —
  the near-end `total=0` quirk is documented, page-0 variant unobserved)
  means page 0 is re-fetched forever at `sleep_s` spacing: hang +
  unbounded requests on the production listing path (`list_board` →
  board_dump/watch). Reproduced with a mock: 13+ fetches, terminated only
  by the mock raising.
- Fix: break when a full page adds zero new rows after dedup (stall
  detection), and/or treat `total==0 ∧ postings` as an error page; also
  add a sanity cap `pages > ceil(total/limit) + 5` → `complete=False`.

### [P2] The 2,000-cap guard is an exact-match heuristic verified on ONE instance; the committed census itself provides a generic cap signal the code ignores — a differently-capped tenant silently truncates as `complete=True`
- File: `ingest/jobsearch/sources/workday.py:647` — `if total == _CAPPED_TOTAL:`
  (`_CAPPED_TOTAL = 2000`, line 68; "live-verified 2026-09-13" on
  nvidia.wd5 only, lines 19–24). The seed carries 7,617 other tenant
  boards with unknown cap behavior.
- The committed `data/workday/nvidia_us_fulltime.facets.json` PROVES the
  generic signal: board-wide disjoint-facet census sums
  (jobFamilyGroup = workerSubType = timeType = 2672) exceed the capped
  `total` (2000) — i.e. `sum(census[timeType]) > total` detects capping
  without assuming the constant. The code never computes this. On a
  tenant capping at, say, 1000, a 1,500-posting board paginates 1,000
  rows, `complete = total <= len(rows)` → `True` — the exact
  silent-truncation-as-complete scenario; today it is latent (only the
  NVIDIA board is dumped, US+FullTime slice = 1,406 < 2,000), but it
  escalates to P0 the moment the multi-tenant seed rollout happens.
- Fix: in `iter_board_postings`, compute the census first; if any
  disjoint facet's count-sum exceeds `total`, treat the listing as capped
  (loud warning + partition fallback) regardless of the exact 2000 match.

### [P2] `_iter_partitioned` never verifies partition coverage — a truncated facet-value census or a sub-list disagreeing with its census count ships `complete=True`
- File: `ingest/jobsearch/sources/workday.py:571` — `for descriptor, vid,
  _count in values_by_param[param]`: the census per-value COUNT is
  fetched and then discarded (only `>0` filtering at line 551). The
  sub-list's `sub_total` is never compared to the census count for that
  value, and the union's coverage is never checked — the only output is a
  print of the sub-total sum (lines 601–603), compared against nothing.
- Consequence: (a) if the server truncates the page-0 facet VALUE list
  (unverifiable offline — e.g. `locations` shows 128 values on nvidia),
  postings in unlisted values appear in NO partition and are silently
  dropped; (b) a partition page-0 that (transiently) reports `total=0` or
  any count ≠ census count contributes wrong/zero rows with no signal;
  (c) a posting lacking a value for the chosen partition facet is in no
  sub-list. All three ship `complete=True`. Only the page-0 seed rows
  (first ~20) are protected (lines 566–570).
- Fix: for each partition, `mismatch = sub_total != count` → warn loudly
  and set `complete=False`; for disjoint facets (timeType/
  workerSubType/jobFamilyGroup — verified exactly disjoint on the
  committed data: filtered sums = 1406 = total) additionally require
  `sum(sub_totals) == sum(census counts)` before allowing `complete=True`.

### [P2] Test gaps on the primitive's own core contracts: plain-path B1 mid-list failure, short-page adaptive offset, and total=0 termination are all untested
- File: `ingest/tests/test_sources_workday.py` (whole file). The B1
  mid-list network-failure path of `_paginate`
  (`workday.py:524–528`, `return rows, {"complete": False, …}`) has NO
  test — only the partition variant is covered
  (`test_iter_capped_partition_page0_failure_is_partial`, line 443). No
  test serves a short (<20) page mid-list (all fixtures use full 20-row
  pages; `test_dump_board_is_exhaustive_and_dedups` asserts offsets
  [0,20,40]). No test exercises `total=0`. These are precisely the
  behaviors the docstring claims (adaptive offset, B1) and the two P1/P2
  findings above break.
- Why it matters: the untested properties are the module's headline
  contracts (B1/B2); the fixed-step bug in `fetch()` survived because no
  test pins card-received stepping.
- Fix: add (1) plain `_paginate` mid-list `RuntimeError` → partial rows +
  `complete=False`; (2) short page mid-list → offsets follow
  `len(postings)`, no cards skipped (would have caught the P1); (3)
  `total=0` + postings → terminates (would have caught the unbounded
  loop).

### [P3] `_fetch_board` detail pass contradicts its own comment: "detail failures keep the list-level Job (flag, never drop)" — unconfirmed multi-location candidates ARE silently dropped
- File: `ingest/jobsearch/sources/workday.py:441–442` (comment) vs
  450–454: for a "4 Locations" candidate whose detail GET fails
  (`info is None`), `_loc_matches(needle, "4 Locations", "")` is False →
  `continue` → the job vanishes from search results with no flag
  anywhere. Related: `confirmed_cap` (line 403–404) counts unconfirmed
  candidates, so failed confirmations can leave `detailed` short of
  `num_results` even when more matches exist deeper in the list.
- Fix: on detail failure for an unconfirmed candidate, keep the job with
  a `location_unconfirmed` marker (or at least fix the comment); consider
  topping up the detail pass from beyond `confirmed_cap` when
  confirmations fail.

### [P3] `_job_from_detail`'s missing-externalUrl fallback links to the board ROOT, not the posting
- File: `ingest/jobsearch/sources/workday.py:269–272` — `link =
  _board_base_url(tenant, instance, _site)` with no `externalPath`
  appended (the function doesn't receive it). A detail-enriched Job whose
  payload lacks `externalUrl` gets a useless apply link.
- Fix: pass `external_path` into `_job_from_detail` and fall back to
  `board_base + external_path` (mirroring `_job_from_list`, line 299).

### [P3] `parse_board` does no charset validation on tenant/instance/site; module docstring seed count is stale (12,884 vs actual 7,617)
- File: `ingest/jobsearch/sources/workday.py:88–97`. A spec like
  `nvidia|wd5|../../x` or a site containing `?`/`#` interpolates raw into
  the CXS URL (line 196, 216) — path traversal/query injection confined
  to `*.myworkdayjobs.com` (host injection is impossible: tenant/instance
  are always subdomains, line 101). All 7,617 committed seed specs parse
  to tame URLs (verified), so exposure is the `WORKDAY_BOARDS` env
  override only. Docstring line 4–5 claims "12,884" triples; the seed
  file holds 7,617.
- Fix: validate `tenant`/`instance` against `[a-z0-9-]+` and `site`
  against `[A-Za-z0-9_-]+` in `parse_board` (loud ValueError otherwise);
  refresh the docstring count.

### [P3] `dump_board` discards `meta["complete"]` — a partial listing is returned as an indistinguishable plain list
- File: `ingest/jobsearch/sources/workday.py:708–710` — `_rows, _meta =
  list_board(…)` then `return list(rows.values())`. The docstring
  (line 698) calls it an "EXHAUSTIVE list-level dump", but a mid-list
  network failure yields silent partial rows with no flag — a B1-blind
  API. Currently tests/legacy-only (no production caller in the repo),
  hence P3 not P2.
- Fix: return `(rows, meta)` in a v2 wrapper or attach meta; at minimum
  document that callers must not treat it as exhaustive.

### [P3] `_row_of` reqId extraction mis-parses a string `bulletFields` into a one-character dedup key
- File: `ingest/jobsearch/sources/workday.py:489–490` —
  `(p.get("bulletFields") or [None])[0]` indexes strings too:
  `bulletFields="JR123"` → rid `"J"` for EVERY row → all postings
  dedupe-collapse to one. Committed data is safe (1,406/1,406 rows have
  `bulletFields` as a 1-element list, all reqIds unique — verified), so
  this is server-shape-drift robustness only.
- Fix: `bf = p.get("bulletFields"); rid = (bf[0] if isinstance(bf, list)
  and bf else None) or p.get("externalPath", "")`.

### [P3] `discover_board_config`'s field regexes scan the entire HTML and return silent `None`s
- File: `ingest/jobsearch/sources/workday.py:253–261` —
  `re.search(rf'\b{name}\s*:\s*"([^"]*)"', html)` can match a `tenant:`
  in ANY script on the page (not just the `window.workday` config),
  silently returning a wrong tenant; absent fields become `None` with no
  error. Off the listing path (S5-2 discovery helper), hence P3.
- Fix: slice the HTML from the `_WORKDAY_CFG_RE` match to the next
  `</script>` and search only that span; raise if `tenant`/`siteId` is
  missing.

## Verdict
P0=0 · P1=1 · P2=4 · P3=6 — the listing primitive's core semantics (B1
partials, reqId dedup, cap-guard loudness, census honesty) are sound and
data-verified, but the module still harbors a drifted 5th pagination copy
in `fetch()` that silently skips cards (B2), and the exhaustive path has
two unguarded liveness/exhaustiveness holes (total=0 loop, unverified
partition coverage) plus a single-instance cap constant.

## What I checked and found CLEAN
- **B1 semantics of `_paginate`**: mid-list fetch failure → partial rows +
  `complete=False`, never raises (workday.py:524–528); over-reported total
  (wrap re-serving page 0) → rows stall below total → `complete=False` —
  the watch's gone-events can't fire on a partial (gha_board_watch only
  trusts `complete`).
- **Committed data consistency**: `list.status` = {rows 1406, total 1406,
  complete true, pages 71} matches adaptive-stepping math exactly
  (70×20+6=1406, offsets 0…1400, no over-fetch past total).
- **Cap-guard behavior when it DOES fire**: loud stderr warning, meta
  `total_capped`/`partition_facet`/`partitions`, sub-list that also reports
  2,000 → RuntimeError (never silent recursion), partition page-0 failure
  → `complete=False` (all pinned by tests, lines 363–455); page-0 rows
  seeded into the union survive partition failures.
- **resolve_facets cannot silently filter everything**: unknown
  country/timeType → ValueError listing available values (workday.py:474–481);
  `list_board`/`dump_board`/watch all surface it as a loud exit, never an
  empty "complete" list.
- **Facet-census counts are honest on the committed data**: board-wide
  disjoint sums jobFamilyGroup=workerSubType=timeType=2672 (three
  independent server reports agreeing, > the 2,000-capped total); filtered
  sums = 1406 = total exactly; overlapping facets (countries 2791,
  locations 4596) exceed total as multi-location overlap should.
- **`meta["facets"]` board-wide vs `facets_filtered`**: implemented and
  tested (list_board passes the discovery census; filtered census separate,
  additive keys only).
- **`detail_payload`**: returns the RAW top-level dict (jobPostingInfo +
  hiringOrganization + similarJobs preserved verbatim — board_dump stores
  `info` raw and slices similarJobs to 5 defensively); any exception →
  None, callers record `detail_unreachable` with a 3-strike retry cap —
  never fatal, never confused with an empty payload (missing
  jobPostingInfo → `{}` → error path). No `exactLocation` field exists in
  this API (disproven in worklog.md:858) — nothing dropped.
- **URL/host injection via board specs**: impossible to leave
  `*.myworkdayjobs.com` (tenant/instance always subdomains; site confined
  to the path); all 7,617 seed specs parse to tame URLs.
- **Timeouts/pacing**: every request goes through `fetch_json` with
  `cfg.http_timeout_s` (default 15s, config.py:42); sleeps are fixed
  constants between pages/partitions/details; the only unbounded loop is
  the P2 above (`_fetch_board` is capped at 60 pages).
- **`_page` request shape**: `limit` always 20 (≤ the CXS cap),
  `appliedFacets` as id-lists keyed by facet parameter — pinned by tests
  (`test_fetch_applies_country_and_timetype_facets`).
- **timeType-facet regression (S7-B1 SA-1)**: the watch/dump paths both
  route through `list_board` → `resolve_facets` — no remaining drift copy
  on the listing surface (the surviving drift is the `fetch()` search loop,
  P1 above).
