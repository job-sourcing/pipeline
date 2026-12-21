# Workday ingestion surface (NOT changed by S9) — re-dispatch audit

Scope: `ingest/jobsearch/sources/workday.py`, `sources/base.py`, the source
REGISTRY (`sources/__init__.py`), and the `ingest/data/workday/` artifacts.
READ-ONLY; nothing fixed. Note: `_Pacer` lives in `sources/personio.py`
(NOT base.py as the brief assumed) — reviewed there.

## Findings

### [P2] `fetch()` search path paginates with a FIXED 20-step — the exact B2 anti-pattern the module's own dump primitive documents
- File: `ingest/jobsearch/sources/workday.py:430` — `offset += _PAGE_LIMIT`
  (fixed), vs the exhaustive primitive `_paginate` at `workday.py:523`
  (`offset += len(postings)`, adaptive). The `iter_board_postings` contract
  itself warns (workday.py:621-623): "pages can return <limit; a fixed step
  SKIPS cards".
- Why it matters / reachability: any REGISTRY-level Workday search
  (`jobsearch` CLI `--sources Workday`, sources/__init__.py:68) runs
  `_fetch_board`'s inline loop; one short page mid-list silently skips
  `20 − len(postings)` cards → missing keyword-search candidates. Dump
  pipeline unaffected (uses `iter_board_postings`).
- Fix: change line 430 to `offset += len(postings)` (the empty-page break at
  436-437 already covers termination), or refactor `_fetch_board` to reuse
  `iter_board_postings`.

### [P2] The `info:{}` zombie: a 200-without-jobPostingInfo response is indistinguishable at the source, becomes an UNCAPPED infinite retry, and ships with `detailError=""`
- File: `workday.py:206-220` (`detail_payload` returns any 200 dict — no
  shape check; `_detail` returns `{}` — a dict, falsy for `if info` callers
  but carrying no distinct status) + `scripts/board_dump.py:376-379`
  (`rec["info"] = payload.get("jobPostingInfo") or {}` — writes
  `{"reqId": X, "info": {}}` with NO error key) + `board_dump.py:339,340-342`
  (`settled` requires truthy `info`; the 3-strike cap only counts
  `error == "detail_unreachable"`).
- Why it matters / reachability: a req taken down between list and detail GET
  (normal operation) produces a zombie record that (a) is never `settled`
  and never 3-striked → re-fetched on EVERY `--phase details` run forever;
  (b) at finish (`board_dump.py:822,844`) yields `info={}` → the CSV row
  ships list-fallback fields (no startDate/timeType/locations/similarJobs)
  with `detailError=""` — reads as "detail fine", violating the honesty
  doctrine the same function espouses at 845-849. Current data: 0 zombies in
  2,766 detail records (latent only).
- Fix: in `phase_details`, treat a falsy `jobPostingInfo` as an error record
  (`rec["error"] = "detail_no_info"`, `attempts`++) so the existing 3-strike
  cap and `detailError` column apply; optionally make `detail_payload`
  return `None` when `jobPostingInfo` is absent.

### [P2] `clean_html` never unescapes HTML entities — confirmed; 9 raw call sites across 6 sources ship double-escaped text (corroborates B1/B3, adds caller census)
- File: `sources/base.py:92-94` — `re.sub(r"<[^>]+>", "", value).strip()`,
  no `html.unescape`; the only test (tests/test_sources.py:62-64) covers tag
  stripping only.
- Callers that compensate: `workday.py:274`, `greenhouse.py:191` (unescape
  first), `linkedin_guest.py:96` (unescape after). Callers that DON'T:
  `remotive.py:24`, `arbeitnow.py:29`, `lever.py:150`, `workable.py:107`,
  `personio.py:111,159`, `linkedin_guest.py:63,152` → literal `&amp;`
  `&#39;` `&nbsp;` flow into Job.description (search DB, TF-IDF/LLM scoring).
  The Workday DUMP path is NOT affected — the CSV uses
  `jobsearch/htmltext.py html_to_text` (unescapes; board_dump.py:92,842).
- Fix: strip tags first then `html.unescape` inside `clean_html` (order
  avoids resurrecting real tags from `&lt;`), or rename it `strip_tags` and
  unescape at the 9 raw call sites; add an entity fixture to the test.

### [P3] Sources REGISTRY silently skips unknown slugs at library level
- File: `sources/__init__.py:106-108` — `REGISTRY.get(name); if src is None:
  continue`. A typo'd or case-wrong name ("workday", "LinkedIn guest") is a
  silent no-op in `search_all_sources`. The CLI guards it (cli.py:69-74:
  unknown list + exit 2), so only direct library use is exposed. Contrast:
  `corroborate.get_provider` (corroborate.py:701-707) raises ValueError on
  unknown provider — the better pattern, and the one the corroborate phases
  rely on (board_dump.py:427,622, `--provider` default "linkedin" at 1242).
  Resolution is static import-time binding (no slug→module indirection);
  keys are display names ("LinkedIn Guest", "HN Who's Hiring").
- Fix: warn (or raise) on unknown names inside `search_all_sources`.

### [P3] Zero retry/backoff in the whole HTTP layer; Workday pacing is per-call-site sleeps only
- File: `base.py:188-192,195-200` — single-shot `requests.request`,
  `timeout=cfg.http_timeout_s` (default 15s, config.py:42), no 429/5xx
  retry; `jobsearch/transport.py` (corroborate path) is likewise retry-free
  (only raises timeout floors to 60-120s). Resilience is delegated to
  script-level resume (details 3-strike cap, B1 partials, re-runs) — a
  workable design, but one transient 429 burns a detail strike (S7-A2 H
  history: 429s lost descriptions before the cap). Workday pacing:
  `_DETAIL_SLEEP_S=0.35` after each detail (workday.py:458),
  `sleep_s=0.2` between list pages (530) — no global pacer needed for CXS.
  Personio's `_Pacer` (personio.py:57-81) is CORRECT: lock held across
  sleep+request, ≥25s process-wide across tenants, KeyboardInterrupt-safe
  release, timestamp stamped at exit.
- Fix (optional): one backoff retry on 429/5xx in `fetch_json`, or don't
  count 429s against the 3-strike cap.

### [P3] Capped-total partition union can miss facet-null postings (latent, >2,000-posting boards only)
- File: `workday.py:571-599` — `_iter_partitioned` enumerates only values
  with count>0 of ONE partition facet; a posting carrying no value for that
  facet appears in no sub-list (only the 20 seeded page-0 rows could catch
  it), and no cross-check verifies partition-total coverage. Latent: the
  recovery path never ran on this data (US fulltime total 1,406 < the 2,000
  cap; `list.status` = complete:true, 71 pages).
- Fix: after the union, cross-check the sum of partition totals against a
  second facet's census sum and warn on shortfall.

### [P3] 90 in-source startDate resets are observed in the data but surfaced nowhere (`lastResetDate` is a permanently empty column)
- File: `workday.py` detail path is stable (`jobPostingInfo.startDate` —
  all 2,766 records carry it); the 90 drifts (e.g. JR2024972
  2026-09-08 → 2026-09-12) are server-side VALUE changes from repost
  resets, caught by the `--refetch-similar` re-fetch. But `phase_finish`
  last-wins (board_dump.py:971-972) simply takes the newest value; the
  reset EVIDENCE (two detail records differing) is discarded —
  `lastResetDate` (board_dump.py:953) is hard-coded `""`, and #42/#43
  evidence columns only ever fire on LinkedIn dates.
- Fix: at finish, when a reqId's detail records disagree on startDate,
  populate `lastResetDate` with the earlier value (data already on disk).

## Verdict
3×P2, 4×P3 — the S9-untouched Workday surface is fundamentally sound (dump
pagination, facet machinery, and CSV derivation all verify clean against the
live data); the gaps are a fixed-step bug on the lesser-used search path, a
latent 200-zombie retry/labeling hole, and the known entities issue in the
shared helper.

## What I checked and found CLEAN
- **Dump pagination (B2)**: `_paginate` steps by `len(postings)` (523),
  stops on empty page (521-522), bounds by page-0 total ONLY (505 — the
  near-end total=0 quirk), reqId-dedups the offset-wrap duplicates
  (513-514), B1 partial-never-raise (524-528), conservative `complete`
  (531). `list.status` {rows:1406, total:1406, complete:true, pages:71} —
  70 full pages + one 6-row page, exactly what adaptive stepping predicts.
- **detail_payload field paths**: startDate/title/location/
  additionalLocations ← `jobPostingInfo.*`; similarJobs ← top-level array,
  count = `len(sim)` pre-slice (board_dump.py:382-391). Path is stable
  across all 2,766 records (0 missing startDate/title); the 90 startDate
  drifts are value changes, not path drift. CSV carries the LAST record —
  full sweep 1,406/1,406 CSV==last-detail on startDate, timeType,
  similarJobsCount, title.
- **Three-way cross-check, 15 random reqIds (seed 42)**: list row vs detail
  record vs CSV row on title, primaryLocation, timeType, workerSubType,
  jobFamilyGroup, similarJobsCount → **0/90 mismatches**; 0 list-vs-detail
  title diffs. Full sweeps: 0 mismatches on all six fields across all 1,406
  rows. (An initial 15/15 workerSubType "mismatch" was MY script's bug —
  last-line-wins per reqId; finish's own fold at board_dump.py:980-987
  merges workerSubType-line + jobFamilyGroup-line correctly.)
- **facet enumeration role**: filters (`resolve_facets` raises ValueError
  listing available countries), 2,000-cap partition recovery, tagfacets
  tagging, and the facets.json census all route through
  `facet_census`/`facet_values`; census internally consistent (timeType sum
  2,672 == workerSubType sum 2,672); facet_tags reqIds == list reqIds
  exactly (1,406).
- **Orphans**: 60 detail-only reqIds (dead reqs from the 09-08 era, count-
  only similarJobs) correctly excluded from the list-driven CSV and never
  refetched (refetch-similar only covers live rows). 8 reqIds with title
  drift across detail records — CSV title == list title (freshest). 0 error
  records, CSV `detailError` non-empty = 0 (3-strike machinery dormant).
- **base.py helpers**: `detect_h1b` negation-guard ordering; `normalize_date`
  ISO/epoch/RFC2822 coercion; `is_within_days` unknown-date-inclusive
  policy; `Source.is_configured` dynamic-over-legacy precedence — all as
  documented.
- **Registry wiring for Workday**: `"Workday" → workday.fetch` signature
  compatible with the `s.fetch(keywords, location, num_per_source, cfg=cfg)`
  call; default board = NVIDIA pilot only (documented).
