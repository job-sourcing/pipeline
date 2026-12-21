# S8-D — NVIDIA Full-Completeness Audit (roles · metadata · joins)

**Date:** 2026-09-13 · **Agent:** S8-D sub-agent (READ-ONLY on code; only this report + worklog appended)
**Subject:** `ingest/data/workday/nvidia_us_fulltime.*` (1,360-row dump, Sep 10) + the live Workday CXS board `nvidia|wd5|nvidiaExternalCareerSite`

**Method / call ledger.** Live CXS POSTs/GETs against
`https://nvidia.wd5.myworkdayjobs.com/wday/cxs/nvidia/NVIDIAExternalCareerSite`,
1.5 s sleep between calls, **exactly 25 requests total** (budget cap), 23×HTTP 200 + 2 expected
failures (an intern externalPath 404 variant, the dead hardware board 403). Part-3 join probes: 8 static GETs
(levels.fyi/Glassdoor/Salary.com/AmbitionBox/DOL) + 5 JSearch RapidAPI calls (budget cap) + 2 Supabase-proxy
GETs. Raw probe responses saved under `/home/z/my-project/scripts/probe_out/` (outside the repo, throwaway).
Offline evidence: `ingest/data/workday/nvidia_us_fulltime.{csv,details.jsonl,list.jsonl,report.txt,list.status}`,
`ingest/data/board_watch/nvidia_us_fulltime.{state.jsonl,newposts.jsonl,legs.json}`, `ingest/data/ats_directory.db`.

---

## Part 1 — Role completeness

### 1a. Exact production facets (verified from code + live)

`scripts/board_dump.py` defaults: `--country "United States"`, `--time-type "Full time"`
(board_dump.py:572-575) → `workday.list_board()` → `resolve_facets()`
(workday.py:409-430) → `_facet_id()` case-insensitive descriptor match → live IDs
(probe `p1_nofacet`):

| facet key | value | live facet id |
|---|---|---|
| `locationHierarchy1` | `United States` | `2fcb99c455831013ea52fb338f2932d8` |
| `timeType` | `Full time` | `5509c0b5959810ac0029943377d47364` |

So the dump = `appliedFacets:{locationHierarchy1:[US], timeType:[Full time]}, limit:20, offset:0.., searchText:""`.
Capitalization is irrelevant (case-insensitive descriptor match, workday.py:106-116). ✔ as expected.

### 1b. Baseline totals (live, 2026-09-13)

| filter | live `total` | true count (facet-count arithmetic) | note |
|---|---|---|---|
| none (whole board) | **2,000** | **2,657** | `total` is **CAPPED at 2,000** — see 1g |
| US only (`locationHierarchy1`) | 1,395 | 1,395 | = facet count (1395) |
| Full time only (`timeType`) | 2,000 | 2,655 | capped |
| **US + Full time (production)** | **1,395** | 1,395 | == US-only ⇒ **timeType is a NO-OP within the US** |
| US + workerSubType `Intern (Fixed Term)` | 21 | — | probe `p2_us_intern` |
| US + workerSubType `New College Graduate` | 41 | — | probe `p2_us_ncg` |
| `locations` facet = all 53 US sites at once | 1,395 | — | probe `p3_site_all_us` — the multi-location miss check |
| US+FT + `searchText:"a"` | 1,391 | — | search matches ~all rows |
| US+FT + `searchText:"JR2023969"` | 1 | — | reqId search = exact targeted retrieval |
| Part time (board-wide) | — | 2 | both non-US (US-only == US+FT) |

True board size **2,657** = three independent facet-count sums that agree exactly
(timeType 2,655+2; jobFamilyGroup 15 values; workerSubType 6 values — probe `p1_nofacet`).

### 1c. THE MULTI-LOCATION MISS CHECK — **0 verified misses**

*The task's prescribed method (page the whole no-facet list) is impossible on this board:
the no-facet `total` is capped at 2,000 < 2,657 real postings (1g). Adapted method: facet-partitioned
cross-referencing, which is strictly stronger per request.*

Evidence chain:

1. **Known multi-country probe row.** Exactly 1 of our 1,360 US rows has a non-US additional
   location: `JR2014704` (primary `US, CA, Santa Clara`, additionals incl. `Canada, Toronto` +
   8 US remote buckets) — offline census of `details.jsonl`. It is in the US list, and **not** in
   the Canada-filtered list (12 rows, probe `p2_canada`) nor the `Canada, Toronto` site-filtered
   list (7 rows, probe `p3_site_toronto`) ⇒ **additionalLocations are not matched by the
   country/site facet filters** (for remote-style virtual locations at least).
2. **The decisive invariant:** applying the `locations` facet with **all 53 US site IDs at once**
   returns `total = 1,395` — **identical to the US country filter** (probe `p3_site_all_us`).
   The sites facet *counts* provably include additional locations (US site count-sum = 2,588 ≫
   1,395 primaries; matches our own `sum nLocations = 2,483` at Sep-10 + churn), and count==filter
   held on all 6 probed facets (Canada 12=12, Taiwan 118=118, Israel 420=420, Toronto 7=7, US
   1,395=1,395, all-US-sites 1,395=1,395). Under those (count==filter, additionals-indexed)
   semantics: **every role with any US site is already in the US-filtered set → 0 missed roles.**
3. **Direct sampling:** 97 non-US rows fetched (Canada 12, Taiwan 58 across 3 pages, Israel 20,
   Toronto-site 7) — **zero** reqId overlap with the Sep-10 US set or the Sep-13 watch set; 2
   detail GETs (Canada `JR2023147` → `Canada, Remote`, addls=None; Taiwan `JR2025314` →
   `Taiwan, Taipei`, addls=None) — no US locations on non-US primaries.
4. **Reverse sanity (US ⊆ no-filter):** structurally guaranteed (facets only narrow) and
   spot-verified: US+FT pages at offsets 660/1380 returned 20/15 unique rows, 100% ⊆ the Sep-13
   watch set (which itself == today's live total, 1d below).

**Residual caveat:** if the sites *filter* were primary-only (contradicting 6/6 count==filter
observations), the miss population is bounded by the board's 118 multi-country "slots"
(country-count sum 2,775 − 2,657 roles) and sampled evidence — expected ≈1-3 roles at most.
**Cheap permanent guard (recommended):** the watch can compare `all-US-sites total` vs
`US-country total` in **one extra page-0 call per day**; any drift > 0 → enumerate the delta via
the sites filter. Turns this audit into a daily invariant.

### 1d. timeType audit — policy flag for the orchestrator

- **Internships are `Full time` on this board.** Live detail of `JR2023496` ("NVIDIA 2027
  Internships: Autonomous Vehicles and Robotics"): `timeType: "Full time"` (probe
  `p2_detail_intern`). The watch's "Solutions Architecture Intern - Summer 2027" (`JR2025245`)
  newpost also carries `timeType: "Full time"` (`board_watch/nvidia_us_fulltime.newposts.jsonl`).
  The CSV contains **28 intern postings** (23 "NVIDIA 2027/Summer/Spring Internships:" family reqs
  + 5 individual intern reqs; offline census with Internet/Internal false-positives excluded,
  `nvidia_us_fulltime.csv`).
- **The `Full time` facet excludes nothing in the US:** US-only total == US+FT total == 1,395.
  Board-wide, only **2 Part-time** postings exist (both non-US). There is no
  "Contractor/Intern" timeType value — the real differentiator is the **`workerSubType` facet**
  (uncollected): Regular Employee 2,320 · Management 196 · **Intern (Fixed Term) 74** ·
  **New College Graduate 65** · Regular Employee (Fixed Term) 1 · Academic (Fixed Term) 1
  (probe `p1_nofacet`). US slices: **21 Intern · 41 NCG**.
- **Policy flag:** the config's "US full-time" currently equals "every US role" on this board —
  the mission statements "every US role" and "US full-time" coincide here, so nothing is missed
  under either reading *today*. If the orchestrator wants interns/NCG *excluded* (or separately
  tracked), that requires the `workerSubType` facet (see Part 2 gap table + top-5 #2) — the
  current filter cannot express it. Conversely, watch alerts reporting intern postings as NEW
  are correct behavior, not noise.

### 1e. Pagination integrity (re-verified)

- Sep-10 dump: 1,360 unique reqIds == page-0 total; `list.status` = complete/68 pages
  (`nvidia_us_fulltime.list.status`, `report.txt`).
- Sep-13 watch (same `iter_board_postings` primitive): 1,395 unique reqIds ==
  **today's live production-facet total (1,395)** — fresh full-pagination count matches the
  server count exactly (`board_watch/nvidia_us_fulltime.state.jsonl` vs probe `p1_prod_us_ft`).
- Spot pages today at offsets 660 (20 rows) and 1380 (15 rows): all unique, 100% ⊆ watch set
  (probes `p3_usft_off660/1380`). Near-end pages report `total=0` while still returning rows —
  the documented quirk; trusting only page-0's total (workday.py:490, board_dump.py:119-129)
  is correct.
- Churn sanity: 1,360 → 1,395 net (+35) over 3 days; watch recorded +55 new/~31 removed over
  Sep 10→13 — consistent churn, not a bug.

### 1f. searchText

- `searchText:"JR2023969"` → exactly 1 row (probe `p1_search_reqid`): reqId-targeted retrieval
  works — useful for future per-req refreshes.
- `searchText:"a"` (no facets) → total 2,000 (capped — inconclusive by construction); within
  US+FT → 1,391 of 1,395 (search matches title+description broadly).
- **No evidence of search-only roles** (roles invisible to the default list). The genuine
  completeness trap on this board is the **2,000 total cap** (1g), not search.

### 1g. NEW CXS QUIRK — `total` is capped at 2,000 (silent truncation risk)

Three capped responses at exactly 2,000 (no-facet, FT-only, search "a") vs true sizes 2,657 /
2,655 / ≥2,000. Consequences:

- **Our US+FT set (1,395 < 2,000) is unaffected** — pagination bound is valid.
- **A no-facet full-board dump of NVIDIA via pagination would silently return 2,000 of 2,657
  postings** (657 silently missing) — `iter_board_postings` (workday.py:433-491) has no guard.
  Any Workday board/facet-set with ≥2,000 postings (the 7,617-tenant seed drain will hit these)
  silently truncates today.
- Escape hatch (verified indirectly): every country filter is ≤1,395 < 2,000, so
  **facet-partitioned enumeration (per-country) covers the full board** — country counts sum to
  2,775 ≥ 2,657. Recommend: guard `if page-0 total >= 2000: partition by locationHierarchy1 and
  merge` in `iter_board_postings`/`list_board`.
- The workday.py docstring quirk list (offset wrap, near-end total=0, limit≤20) should gain this
  fourth quirk.

### Side findings (Part 1)

- **CSV `url` column uses the lowercase site segment** (`/nvidiaexternalcareersite/job/...` —
  built from the CLI arg's case in `iter_board_postings`, workday.py:472-473) while the canonical
  `externalUrl` uses `/NVIDIAExternalCareerSite/...`. **Verified live: the lowercase URL returns
  HTTP 200** (probe `p2_url_case`) — not a bug; prefer canonical `externalUrl` when convenient
  (detail-level, exact-case).
- **Dead boards re-verified:** `nvidiaexternalcareersitehardware` → HTTP 403 `permission denied`
  (probe `p2_hw_board`; matches S6 documentation). The ATS-directory row
  `smartrecruiters/nvidia` (`job_count=0`, probed "live" 2026-08-30) is stale/empty — NVIDIA's
  only real public board is the Workday one (Part 3).

---

## Part 2 — Detail-metadata census + gap table

### 2a. What the CXS API actually returns (census of 1,360 raw detail payloads)

`jobPostingInfo` (all 1,360/1,360 rows unless noted; examples PII-free):

| field | % | example (redacted) | in CSV (31 cols)? |
|---|---|---|---|
| `id` | 100% | hex posting id `72824c…` | ✗ (zero value) |
| `title` | 100% | "Staff Site Reliability Engineer - AI Platform Runtime" | ✓ col 2 |
| `jobDescription` | 100% | HTML, clean-text 2,399–9,591 chars (median 4,219) | ✓ col 18 |
| `location` | 100% | "US, CA, Santa Clara" | ✓ col 10 |
| `postedOn` | 100% | "Posted Yesterday" | ✓ col 6 |
| `startDate` | 100% | "2026-09-08" (ISO) | ✓ col 7 |
| `timeType` | 100% | "Full time" (all 1,360) | ✓ col 5 |
| `jobReqId` | 100% | "JR2023969" | ✓ col 1 |
| `jobPostingId` | 100% | "Staff-…-JR2023969" slug | ✗ (redundant) |
| `jobPostingSiteId` | 100% | "NVIDIAExternalCareerSite" (constant) | ✗ (constant) |
| `country` | 100% | `{descriptor, id, alpha2Code:"US"}` | ✓ col 15 (descriptor only) |
| `canApply` / `posted` / `includeResumeParsing` | 100% | `true` (all rows — zero variance here) | ✗ |
| `jobRequisitionLocation` | 100% | `{descriptor, country{…, alpha2Code}}` | ✓ via col 10 |
| `externalUrl` | 100% | canonical apply URL | partial (col 20 = list-built variant) |
| `questionnaireId` | 100% | hex id | ✓ col 16 (as bool; **constant true** here) |
| `additionalLocations` | 37% (509) | `["US, CA, Remote"]` | ✓ cols 11-12 |
| `endDate` | 2.9% (39) | "2026-11-30" | **✗ GAP** |
| `secondaryQuestionnaireId` | 1.7% (23) | hex id | **✗ GAP** (weak) |

Top-level payload: `hiringOrganization{name,url}` (name ✓ col 4 — **single value "2100 NVIDIA
USA"** on all rows; url always ""), `similarJobs` (list; only **count** kept — see gap table),
`userAuthenticated` (false; useless). Live shape probe `p2_detail_shape` confirms the field set
is exactly the above — **no** `question####` screening fields, **no** tags/categories,
**no** video/media, **no** exactLocation, **no** lastModified on this board (hypotheses from the
task brief: disproven; repost detection stays with `startDate` + `dateDeltaDays` ✓ cols 7/25).

List payload fields: `title, externalPath, locationsText, postedOn, bulletFields`.
**`bulletFields` is always exactly `[reqId]` on this board (1,360/1,360)** — no team/level
information (hypothesis disproven); it is how `iter_board_postings` derives reqId (workday.py:465).

### 2b. The uncollected FACET census (page-0 payload — currently discarded by every phase)

One no-facet page-0 response carries, with live per-value counts (probe `p1_nofacet`):

- `jobFamilyGroup` — **NVIDIA's own job-category taxonomy**: Engineering 1,746 · Sales 334 ·
  Operations 138 · Program Manager 98 · Marketing 91 · **Univ Employment 76** · IT 46 · Research
  42 · Professional Services 38 · Finance 22 · HR 8 · BizDev 8 · Legal 5 · Facilities 3 ·
  Administration 2. (Sum = 2,657 = board size.)
- `workerSubType` — Regular Employee 2,320 · Management 196 · Intern (Fixed Term) 74 · New
  College Graduate 65 · Fixed Term 1 · Academic 1.
- `locationHierarchy1` — 34 countries with counts (US 1,395, Israel 420, India 245, China 201,
  Taiwan 118, …).
- `locationHierarchy2` — Office 2,516 / Remote 583.
- `locations` ("Sites") — 128 site values with counts (53 US sites, sum 2,588).

None of this is persisted anywhere today (`phase_list` keeps only `jobPostings` rows;
`iter_board_postings` ignores the facets payload).

### 2c. GAP TABLE — available but not collected, ranked by analysis value

| # | gap | where it lives | value class | what it buys | effort |
|---|---|---|---|---|---|
| 1 | **`similarJobs` list** (5 entries/row × 6 fields: title, externalPath, timeType, locationsText, postedOn, startDate; 1,291 rows have 5, 40 have 0 → ~6,600 edges/snapshot) | detail payload; **discarded** by `phase_details` (board_dump.py:205-206 keeps count only) | analytic | free **role-similarity graph** from the board itself: "similar to X" adjacency, seniority/location neighborhood structure, cluster seeds — no external data needed | S: store the list in the detail record; derive edges in `finish` |
| 2 | **`workerSubType` per row** (Intern / NCG / Management / Regular / Fixed Term) | facet; recoverable per-row via facet-partitioned dumps (US∩Intern=21, US∩NCG=41) | per-row enriching + policy | ground-truth early-career vs regular classification — resolves the 1d policy flag without title regexes | S-M: partition the US dump by workerSubType (6 sub-lists, same total page count ≈70) and tag rows |
| 3 | **`jobFamilyGroup` per row** (15 NVIDIA categories) | facet; same partition trick | per-row enriching | **ground-truth category** for every role — validates/replaces LLM `categorize.py` for this company; sector-level trend analysis | S-M: same mechanism as #2 (15 sub-lists; or partition by category×US only) |
| 4 | **page-0 facet census with counts** (all five facets above) | page-0 payload; discarded | analytic (board-level) | free daily **board-composition KPIs**: jobs per country/category/workerSubType, Office/Remote split — hiring-trend signals from a call the watch already makes | S: persist `facets` from page 0 in phase_list/watch; one JSON per leg |
| 5 | **`endDate`** (39 rows) | already in `details.jsonl` `info`; not in CSV | per-row enriching | posting close dates → deadline urgency + auto-expiry prediction (complements ghost-repost heuristics) | XS: one CSV column in `_derive_csv_row` |
| 6 | **2,000-total cap guard** (1g) | `iter_board_postings` | correctness | prevents silent truncation on any board ≥2,000 postings (incl. future full-board NVIDIA dumps and the 7,617-tenant workday drain) | S-M: detect total≥2000 → partition by `locationHierarchy1` and merge |
| 7 | `secondaryQuestionnaireId` (23 rows) | `details.jsonl` | per-row (weak) | extra-screening friction signal | XS |
| 8 | canonical `externalUrl` in CSV instead of list-built lowercase URL | `details.jsonl` | robustness | exact-case apply link (current one verified 200 — cosmetic) | XS |
| 9 | `country.alpha2Code`, `id`, `jobPostingId`, `jobPostingSiteId`, `posted/canApply/includeResumeParsing`, `hiringOrganization.url` | `details.jsonl` | — | zero/near-zero variance or derivable — keep in RAW only (already the case) | — |

---

## Part 3 — Join opportunities (beyond LinkedIn applicants)

| source | live probe result | feasibility verdict | join-key design |
|---|---|---|---|
| **DOL H-1B / LCA disclosure data** | direct GET → **403 Akamai geo-block** from this egress; via the repo's **Supabase US-egress proxy → 200**, page lists quarterly files (e.g. `…/media/LCA_Disclosure_Data_FY2026_Q3.xlsx`, `H-1B_Disclosure_Data_FY*.xlsx`) — URLs verified live, file NOT downloaded | **STRONG — accessible with existing repo transport** (`supabase_fetch_json`, transport.py:165; public government data, no auth, no ToS issue) | employer name → "NVIDIA" rows → **title→wage bands** (LCA fields: employer, job title, SOC code, wage rate + unit, prevailing wage, worksite city/state). Join to CSV on normalized title + `stateCodes` (col 14) → wage context per role; SOC code gives occupation family rollup. One cached NVIDIA-only extract per quarterly file |
| **levels.fyi** | home 200; company/salary pages (`/t/software-engineer/nvidia`, `/company/Nvidia/`) → **202 AWS-WAF challenge** (`gokuProps`); guessed `/api/v1/*` → 404 | **LOW for automation** (WAF + ToS hostile to scraping); practical path = paid API or one-off manual export | title+level+location → level/comp bands; our `title` → their level strings (Senior/Staff/Principal already parseable from titles — 864 Senior / 82 Principal / 15 Distinguished / 49 Architect / 115 Manager in the CSV, offline census) |
| **Glassdoor** | 403 Cloudflare "Security" page | **WALLED** (CF) — record only | — |
| **Salary.com** | root 200 (no hard wall); company URL shape 404 | **REACHABLE but low value** — needs path discovery; data largely paywalled/lead-gen | title+location → salary range (if paths found) |
| **AmbitionBox** | 403 Akamai Access Denied | **WALLED**; also India-centric (would cover the 245 India postings at best) | — |
| **Our ATS directory** (offline) | `AtsDirectory.resolve("NVIDIA")` → `smartrecruiters/nvidia`, `job_count=0` (stale, probed 2026-08-30); workday seed has 2 NVIDIA boards — main (live, 1,395 US) + hardware (**403**, probe `p2_hw_board`) | **Confirmed: Workday-only.** No second live NVIDIA board exists in the directory | n/a — but the resolver's `job_count=0` row should be marked dead/re-probed |
| **JSearch (RapidAPI)** | `GET /search` → **404 "Endpoint '/search' does not exist"** (×2); `/search-all`, `/v2/search` → 404; **`/job-details` → 200** (empty for fake id). 5-call budget spent | **UNPROVEN — and the repo adapter is currently BROKEN live** (endpoint drift; tests are mocked so the suite stays green — same class as the cfg=None/timeType regressions) | if re-enabled: Google-for-Jobs aggregation of NVIDIA postings; historical fields incl. `job_min/max_salary`, `job_posted_at_datetime_utc`, `apply_options` (would carry the Workday apply URL → possible reqId join). Needs endpoint rediscovery first |
| **BLS OEWS (occupational wages)** | not probed (noted for completeness) | probably accessible (bls.gov, public CSVs) | SOC occupation × metro → wage distribution; coarser than H-1B (no employer), useful as fallback |

**Best joins, ranked:** (1) DOL H-1B/LCA — accessible now via supabase proxy, employer+title+state precision,
public data; (2) similarJobs self-graph — zero external dependency; (3) levels.fyi — highest comp
specificity but WAF/ToS-blocked (manual export); (4) JSearch — only after endpoint fix.

---

## Top-5 implementation list (ranked)

1. **Persist `similarJobs` lists** in `phase_details` records + emit an edges file (or CSV cols)
   in `finish`. ~10 lines; retro-derivable for the current snapshot only by re-fetching details
   (1,360 GETs ≈ one nightly batch) — or start capturing on the next watch regen. Effort: **S
   (<1 h)**. Value: free role-similarity graph (~6,600 edges/snapshot).
2. **Facet-partitioned tagging: `workerSubType` + `jobFamilyGroup` per row.** Replace the single
   US dump with sub-lists per facet value (same ~70 pages total) and tag rows; surface 2 new CSV
   columns. Resolves the intern/NCG policy flag with ground truth and gives every role NVIDIA's
   own category. Effort: **M (half-day incl. tests)**. Verify live that `appliedFacets` accepts
   these parameters (facet params exist in the payload; filtering by them was not tested —
   budget-capped).
3. **Persist the page-0 facet census (with counts) per watch leg** → board-composition time
   series (country/category/workerSubType/Office-Remote daily counts) + free detection of the
   ≥2,000-cap situation. Effort: **S (<1 h)**.
4. **`iter_board_postings` 2,000-total cap guard + per-country partition fallback** (1g).
   Effort: **S-M (half-day incl. regression tests)**; correctness-critical before the workday
   tenant drain (S5-2) touches any big board.
5. **DOL H-1B/LCA join via the supabase transport**: download the quarterly LCA xlsx once per
   quarter through the US-egress proxy (files are large — stream + filter to NVIDIA rows before
   storing), then title+state → wage-band columns. Effort: **M-L (1–2 days)**. Highest-value
   external enrichment available without auth.

*(Bonus, tiny: fix the JSearch adapter's dead `/search` endpoint — live-broken today; and add
`endDate`/`secondaryQuestionnaireId` CSV columns — XS.)*

---

### Appendix — probe call ledger (CXS, 25 total)

| # | probe | result |
|---|---|---|
| 1-6 | nofacet / prod_us_ft / us_only / ft_only / search_a / search_reqid | 200; totals 2000 / 1395 / 1395 / 2000 / 2000 / 1 |
| 7-11 | canada / taiwan / us_intern / us_ncg / hw_board | 200×4 (12 / 118 / 21 / 41) + 403 (dead board) |
| 12-17 | detail GETs: shape / canada / taiwan / intern(404) / intern(200) / url_case | 200×5 + 1 expected 404 |
| 18-24 | site_toronto / site_all_us / usft_search_a / usft_off660 / usft_off1380 / taiwan_off60 / taiwan_off100 | 200×7 (7 / 1395 / 1391 / 20 / 15 / 20 / 18) |
| 25 | israel_p0 | 200 (420) |

Part-3: levels.fyi ×5 (200 home / 202 WAF ×2 / 404 ×2), Glassdoor 403, Salary.com 200+404,
AmbitionBox 403, DOL direct 403×3, DOL via supabase proxy 200×2, JSearch ×5 (404×4, 200×1).
