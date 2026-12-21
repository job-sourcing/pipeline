# S47-A2 — HOME-SERVICES/CONSTRUCTION industry pipeline deep audit (findings)

Audit agent: S47-A2 · 2026-10-24 · repo `/home/z/jsr/repo` (engine, read-only), data verified
against the fresher org copy `/home/z/org/repo/ingest/data/industry/` (both artifacts
`ran_at 2026-10-23T18:21Z`), upstream intel read from `/home/z/sib/ai-job-search-experiments`
(s46-b4-aggregator-catchall, DESIGN-S44, s46-b3-non-cslb-routes, s43-b1-smb-hiring-channels).
Engine code NOT modified; industry tests re-run read-only (`test_s41_industry.py` +
`test_s42_industry.py` = **85 passed**). 2 live adzuna probes run (polite, count-only, §2-B7).
`[K]` = recalled/not re-verified.

Severity: P0 = data-loss/silent-wrong-results · P1 = lane-killing/coverage-killing ·
P2 = efficiency/measurement gaps · P3 = polish.

---

## §0 Verified state numbers (all recomputed from the org artifacts, not read from prose)

**Lane cadence/timing** (org git: 928ea12, 7b0bf66, 3833be5): cron Fri 14:15Z
(industry-sweep.yml:26) actually **started 18:21:25Z (us) / 18:21:36Z (ba)** — a 4h06m GHA
schedule queue delay; matrix jobs ran in parallel (concurrency group
`industry-sweep`, industry-sweep.yml:32-34, applies per workflow-run, not per matrix job).
Measured runtimes from ran_at→checkpoint: **us ≈29 min, ba ≈11 min** — comfortably inside
budget (3000s/2400s) and timeout (90m/45m). **No `skipped:budget` verdicts in the latest run**
— the whole roster fit the budget (envelope sources have no budget labels).

**home_services_us (2026-10-23T18:21:25Z)** — every headline number recomputed and exact:
- raw 33,594 = fresh 21,707 (Σ per_source_raw: adzuna 9,526 + jooble 6,750 + indeed 3,664 +
  li 450 + dice 242 + findwork 69 + trio 599 + yc 193 + wellfound 49 + hn 165) + **seed 11,887**
  (`seed_envelope: ok:11887`).
- kept 14,877; gate counters sum to raw exactly (dup_url 4,449 + region_other 9,956 +
  no_affirm 3,904 + level drops 408 + kept 14,877 = 33,594) ✓.
- head-lined raw 6,416 (recomputed ✓), **unique rollup 3,964 (recomputed ✓)**, staffing 861 ✓.
- kept by source: jooble 5,929 · **careerjet 5,483 (36.9% — ALL seed-carried, raw 0,
  `error:construction:HTTPError`)** · indeed 2,641 · adzuna 524 · li 227 · dice 68 ·
  jobicy 2 · findwork/hn/yc 1 each.
- **seed fraction: 8,612/14,877 kept (57.9%)**; head seed fraction **56.2%** (3,607/6,416).
  seedGen dist: 0→6,265 fresh · 1→3,129 · 2→1,831 · 3→3,652.
- levels: corp_office 9,795 · **unclassified 4,899** · field_mgmt 183. affirmTier: title 5,711 ·
  **desc 5,503** · company 3,663. regions: us 14,765 · remote 112.
- dates: **dateless 5,932 (39.9% — jooble 5,929 + jobicy 2 + yc 1)**; dated 8,945: >30d 2,111 ·
  >45d 672 · **>60d 13 (ALL 13 are fresh dice rows, ages 62-177d — no freshness cap in
  fetch_dice)**; seed rows respect the 60d bound by construction.
- WHERE histogram recomputed = report-exact (CA 484, TX 465, FL 407, NY 317…; buckets
  `us` 1,529 + `US` 29 + `remote` 36 = **1,594 head rows (24.8%) unattributed to a state**).
- staffing: head 861/6,416 = **13.4%** (kept 1,635/14,877 = 11.0%); top head companies are
  staffing-heavy (Michael Page 320, The Staff Pad 78, GPAC 45, Jobot 45).

**home_services_ba (2026-10-23T18:21:36Z)**: kept 1,057 · head 383 · **unique 231** ✓ ·
staffing 79 ✓ · seed 298 (28.2%) · dateless 6 (0.6%) · >30d 93 · **careerjet contribution = 0**
(error verdict, no careerjet rows in kept); adzuna dominates kept (735 — the city+radius geo
pivot works) while **jooble ba keep-rate collapses to 3/3,219** (its loc strings
"Sunnyvale, Santa Clara County" lack CA context; only UNAMBIG_BAY cities survive
geo_levels.py:46-51,78-86). Kept includes **muse 1 + wwr 2 seed-carried rows** from the
pre-F10 v1 artifact (sources now declared skipped:pm-hardcoded).
- Both artifacts' per-source "kept" printouts show `None` for li_keyword/trio/yc/wellfound/hn
  (A2-6 below — actual li kept = 227).

**Engine suite**: 85 industry tests pass (re-run this audit). Registry verified:
home_services_us = 27 `_BA_QUERIES` + 18 `_US_EXTRA_QUERIES` = **45 queries**
(industry_sweep.py:86-140,187) [the sibling B4 doc says "47-query" — it measured the
pre-ship local leg with 2 extra queries].

---

## §1 Findings table

| ID | Sev | Where (file:line) | Finding | Fix direction |
|---|---|---|---|---|
| A2-1 | **P1** | industry-sweep.yml:71; role_sweep.py:572, 906, 1294; site_boards.py:9703-9725; ingest/.env:100,112 | **Firecrawl fleet invisible to the industry lane.** The lane wires only `secrets.FIRECRAWL_API_KEY` (= fleet[0], the dead key — measured `preflight-fail:credits=-1`); role_sweep's three fc call sites read `_env("FIRECRAWL_API_KEY")` only; the 4-key loader (`_firecrawl_keys`) exists only in site_boards and is never called by role_sweep/industry_sweep. The 4-key fleet (~5,100 credits) is in the committed `ingest/.env` (`FIRECRAWL_KEYS`) — so the data reaches GHA via checkout, but the code can't see it. Measured effect in the latest run: gj, builtin, usajobs-relay ALL dead on one exhausted key while ~5,100 fleet credits idle. (`INGEST_ENV` org secret: 0 refs in industry-sweep.yml — same class as DMM audit A1.) | Port `site_boards._firecrawl_keys` into role_sweep (`_fc_keys()` + rotate on 401/402/429 per call) — S. Optionally also materialize INGEST_ENV→ingest/.env (cf-board-watch.yml:47-50 pattern). |
| A2-2 | **P1** | industry_sweep.py:270-309 (seed); role_sweep.py:754-809 (fetcher); report.md:15 | **Careerjet is a decaying corpse: 36.9% of kept (34.5% of head) is 100% seed-carried with a 60-day fuse.** All 5,483 kept careerjet rows are dated (age 0-63d) and carried only by the seed. Projected weekly extinction: **279 rows die next run, 327, 672, 573, 624, 788, 934, 1,136, 150 — the entire slice is gone by run ~9 (≈2026-12-20)** unless a live careerjet leg runs. The HK box transport is allowlist-gated (egress 47.57.232.232 allowlisted; Azure 403s); the allowlist automation (`15_ip_submit.py --auto`) cannot cover rotating Azure egress (form caps at 8 IPs, 15_ip_submit.py:78-86). | Strategy ladder in §2-B1: box-side weekly careerjet leg (S) and/or a firecrawl-relay probe; keep seed doctrine as the carrier. |
| A2-3 | **P1** | role_sweep.py:2331-2379 (ziprecruiter), 2382-2413 (glassdoor), 2338-2341 (the comment); scripts/job_sourcer.py:52-53 | **ziprecruiter/glassdoor "auto-reopen" is comment-only — no firecrawl transport exists for either.** `fetch_ziprecruiter` = jobspy-direct only (403 `blocked:no-yield`); `fetch_glassdoor_zenrows` = ZenRows only (402 credits). The docstring's "auto-reopens when a transport clears (firecrawl re-arm / ZenRows credits)" (:2339-2341) has no mechanism behind it (the DMM audit's A14 finding, confirmed for this lane where the fetchers ARE registered attempt-and-record). Worse, the glassdoor verdict is **`error:PermissionError` — an import-time crash** (`job_sourcer.py` module-level `OUT_DIR=/home/z/my-project/download; mkdir` — not creatable on the GHA runner), masking the true ZenRows-402 state. | (i) Fix job_sourcer OUT_DIR (lazy/relative path) so the verdict measures the transport; (ii) build `fetch_ziprecruiter_fc`/`fetch_glassdoor_fc` (§2-B2); (iii) rewrite the comment to name the actual gate. |
| A2-4 | **P2** | industry_sweep.py:259-264 (rollup), 540-544 (report print) | **`×N locations` inflation: n_locations counts ROWS, not distinct locations.** `g["n_locations"] += 1` runs unconditionally (even for duplicate/empty locs) while `locations` collects distinct locs — 740/3,964 groups have n_locations > distinct-loc count; the report then prints "×72 locations" for what is 72 *rows* (e.g. The Staff Pad, report.md:50). Multi-source duplicates of one posting (URL dedupe only) inflate it. | Print `len(locations)` (or store both `n_rows`/`n_locations`). S, trivial. |
| A2-5 | **P2** | industry_sweep.py:227 (_LOC_PAREN), 242-248 (_title_norm), report.md:65,81,82,109-112 | **Rollup deflation: title-embedded city/salary suffixes split one role into many keys.** `_title_norm` strips only trailing `-`/`–`/`—`/paren-location endings — "Project Coordinator - Construction \| Becker, MN", "…- Base Salary to 100k/year - Warren, MI" (Michael Page style) survive and multiply the "unique" count; 41 rollup keys carry embedded city/state fragments, and identical titles with noise suffixes ("Construction Estimator (Experience Required)") stay distinct. The 3,964 figure is thus both inflated (A2-4 label) and deflated (key splits) at once. | Extend `_title_norm` to strip trailing `\|`-segments, salary fragments and "City, ST" tails pre-key (mirror of the us_region_tag state regex); S. |
| A2-6 | **P2** | industry_sweep.py:435 (row source tag), 527-532 (report print) | **Per-source kept counters lost to a roster-name mismatch.** Rows tag `source` as `li`/`jobicy`/`remotive`/`arbeitnow`/`muse`/`wwr`, but the report looks up roster names `li_keyword`/`trio`/`wellfound` → prints `kept None` for five sources in BOTH reports (us report.md:18,23-25; ba report.md:18,23,25) — the task's own "li_keyword 450/195?" is this bug (actual li kept = 227). | Emit `by_source_kept` keyed by roster name (pass the roster name into rows), or print via a name-alias map. S. |
| A2-7 | **P2** | industry_sweep.py:29,126 (docstring "field_mgmt … secondary"), 477-481 (head), 540-550 (report) | **56.9% of kept rows are invisible in the report.** Head-lining requires corp_office ∧ (us\|remote) ∧ affirm∈{company,title} — so 4,899 unclassified + 183 field_mgmt + 3,379 corp_office-but-desc-affirm rows (8,461) are kept "as evidence" but never listed or summarized anywhere in report.md (it prints only head roles). The docstring promises field_mgmt "secondarily shown" — it isn't. | Add a kept-not-head summary block (counts by level × affirmTier × source) to the report — S. |
| A2-8 | **P2** | industry_sweep.py:489-497 | **WHERE histogram undercounts states by ~25%.** `,\s*([A-Z]{2})\s*$` misses "City, ST, USA" (indeed/builtin loc style, e.g. report.md:75,89) and county-form strings → 1,529 rows fall into the `us` bucket + 29 into a separate cosmetic `US` bucket (same class, split key). 24.8% of head is geographically unattributed while the histogram presents as per-state. | Match `([A-Z]{2})(?:,\s*USA)?$` and merge `US` into `us`; S. |
| A2-9 | **P2** | role_sweep.py:666-… (fetch_dice, no date param) vs :323 (adzuna 45d), :400 (indeed 30d), :434 (li 30d) | **dice has no freshness cap** — the only source of >60d kept rows (13 rows, max 177d old). Everything else enforces the freshness doctrine; dice rows ride into a "fresh" weekly artifact. | Client-side age cap (≤45d) or dice `SearchDate`-style param; S. |
| A2-10 | **P2** | industry_sweep.py:468 (`titleMatchedQuery` bool), 501-512 (only kept persisted) | **Per-query yield is untraceable — the §4 coverage KPI can't be computed from the artifact.** The kept schema stores only the boolean `titleMatchedQuery`; the query string (present on raw rows, role_sweep.py:343,380,412…) is dropped, raw rows are not persisted at all, and gate counters are not per-source (aggregate only). Vertical-yield analysis had to be done by token proxy (§4). | Persist `r["query"]` in kept rows + add envelope `query_histogram` + per-source×gate counters; S. |
| A2-11 | **P2** | role_sweep.py:49-107 (jd_cache machinery), 1760-1777 (consult — inside role_sweep.run only); industry_sweep.py:335-368 (calls fetchers directly) | **The industry engine never consults jd_cache.jsonl** (908 ok JDs per the DMM audit §0:55-61). The consult lives only inside role_sweep's family `run()`; industry_sweep imports the fetchers, not the machinery → industry rows ship desc[:2000] API snippets while cached full JDs sit unused. | Reuse the S41 consult block at industry kept-emit (`description_source` stamp); S-M. |
| A2-12 | **P3** | role_sweep.py:942 (usajobs `queries[:4]`), 1299 (builtin `queries[:3]`), 826-827 (findwork `queries[0]`) | Partial-roster fetchers report plain `ok`: usajobs measures 4/45 queries, builtin 3/45, findwork 1/45 (its search endpoint takes one query and gets `queries[0]`). The verdicts understate the truncation. | Verdict suffix (`ok:q=4/45`) or loop with a page budget; S. |
| A2-13 | **P3** | geo_levels.py:250-257 | US_STATES includes dc+pr but omits GU/VI/AS/MP — rows for those territories drop as `region_other` (usajobs does list them). One-line set extension; S. |
| A2-14 | **P3** | industry-sweep.yml:82-114 | The "rescue" is `/tmp` only — on a 3× push failure the artifacts die with the runner (`::error` is the sole trace; no `actions/upload-artifact`). | Add an upload-artifact step on failure; S. |
| A2-15 | **P3** | industry_sweep.py:555-560; industry-sweep.yml (no consumer) | `INDUSTRY_KEPT/HEAD/HEAD_UNIQUE` are written to GITHUB_ENV but never read by the lane (no summary/job-output step). | Add a summary step or drop the writes; S. |
| A2-16 | **P3** | org ba artifact by_source_kept (muse 1, wwr 2); industry_sweep.py:373-374 vs 404-416 | Seed carries rows from sources the engine now declares skipped (pm-hardcoded v1-era muse/wwr rows pass the gates into kept). Labeled `seed:true` so it's honest, but the roster/seed contract drift is unflagged. | Guard or annotate; accept-as-evidence is defensible; S. |
| A2-17 | **P3** | industry_sweep.py:384-386 | The budget guard is checked BEFORE each source only — a single source that blows past the wall (ziprecruiter jobspy 45 queries, li 429 ladder up to 45/60/90s×45) can overshoot unbounded within its slot. Bounded today by measured runtimes, but the firecrawl re-arms add gj retries (30/45s ladders). | Optional intra-source deadline; accept current state; XS. |

No P0 found: artifacts are internally consistent (gate sums, rollup recompute, WHERE recompute all
exact), seed/rollup/budget doctrines are test-pinned (85 green), checkpoint protocol is sound
(A1-audit-verified pattern), and every dead source is honestly labeled — the pipeline measures
itself correctly even where it's blocked.

---

## §2 Hard blockers × strategy matrix

| # | Blocker | Verified state (cited) | Strategy (concrete steps) | Effort | Robustness |
|---|---|---|---|---|---|
| B1 | **careerjet HK-only** — the single biggest industry source rides a dying seed | 5,483 kept (36.9%)/2,216 head all seed-carried; `error:construction:HTTPError` from Azure; 60d fuse burns 279→1136/wk, extinct ≈2026-12-20 (§1 A2-2); allowlist automation exists: `scripts/careerjet_allowlist/15_ip_submit.py --auto` (partner login, csrf, ≤8 IPs, same-day effect — .env:49-66) but Azure IPs rotate → infeasible | **(1) Box-side weekly careerjet leg** (the standing doctrine the engine itself cites, industry_sweep.py:270-278): a HK-box cron runs `industry_sweep.py --industry home_services_us --skip <all but careerjet>` (or a careerjet-only leg) and commits — the seed union carries rows into the lane automatically; the box IP stays allowlisted via 15_ip_submit --auto. **(2) firecrawl relay probe** (the `_fc_relay_json` precedent, role_sweep.py:900-925, works for usajobs): one polite probe of the v4 query API through fc US egress with Basic+Referer; if 200, wire as transport leg (S). **(3) allowlist Azure = reject** (IP rotation). | S (box leg) / M (relay) | box leg high (proven HK path); relay untested |
| B2 | **ziprecruiter (403 jobspy) + glassdoor (402 ZenRows + PermissionError crash)** — the home-services-heavy SMB boards | role_sweep.py:2331-2413; job_sourcer.py:52-53 (the crash); B4 §1.3: CF ~50 req/dc-IP/hr; ZenRows bypass ≈25+ credits/req, credits exhausted 2026-10-22; **no fc path exists** — "auto-reopen" comment-only (A2-3) | (i) Fix job_sourcer OUT_DIR (trivial, restores honest verdicts). (ii) Port the fleet loader (B8 in DMM audit — same as A2-1). (iii) Build `fetch_ziprecruiter_fc`: fc `/v2/scrape` markdown of `ziprecruiter.com/jobs-search?search=<q>&location=United+States`, card regex per the builtin precedent (role_sweep.py:1287-1366) — **~1 credit/page vs ZenRows ~25+ → ~25× cheaper**; glassdoor_fc similarly on the GD SERP [K: fc passes CF per the builtin precedent — needs 1 probe]. (iv) Probe ONE query attempt-and-record; register in the roster only when a leg yields (the F12 doctrine, role_sweep.py:2375-2378). Credit math: 45 queries × 1-2 pages ≈ 45-90 credits/run. | M | medium (parse fragility, CF rotation) |
| B3 | **gj / builtin / usajobs — funded fleet, zero code change needed once visible** | All three died on the single dead key: gj `preflight-fail:credits=-1` (preflight `CREDIT_PREFLIGHT_MIN=200`, role_sweep.py:141,576-580), builtin `error:construction:HTTPError`, usajobs `error:relay-error:HTTPError` (relay leg :955-973) | Fix A2-1 (fleet loader in role_sweep) → all three auto-reopen. Credit cost per us run at 45 queries: **gj ≈45** (1/query; retries 30/45s only on transport errors), **builtin ≈12** (3 queries×4 pages, :1299-1300), **usajobs ≤12** (4 queries×3 relay pages) ≈ **69/run**; ba run ≈51. Both slugs weekly ≈ **120 credits/wk ≈ 2.4% of the 5,100 fleet** (≈42 weeks of headroom before B2 additions). | S | high (all three transports proven when key funded) |
| B4 | **PM-hardcoded feeds (muse/talent/himalayas/wwr)** — honest skipped (industry_sweep.py:329,373-374) | Declared `skipped:pm-hardcoded`, never run (F10). Query-parameterizable surfaces exist for some (muse `category=`, talent `k=`, wwr category RSS, himalayas client-side keywords — DMM audit B6 lines) but **none carries a home-services category** [K: muse/talent/wwr/himalayas are tech/PM-shaped feeds] | **Verdict: keep honest-skipped for THIS industry — zero real value.** The locked-endpoint doctrine (B4 §1.2) stands; parameterization effort is not worth it for home-services. Revisit only if a trades category appears on any feed. | none | — |
| B5 | **Craigslist W4 lane — the smallest-tier coverage gap** (B1: the aggregators see only the formal/paid slice) | DESIGN-S44 W4 (:232): **RUN FROM THE BOX, not GHA** (3taps-precedent IP reputation); per-city harvest ~30 metros × trade+office queries; personal-scale rate limits; **derived counts + per-company leads only, NEVER republished post text** (ToS posture). B1 §1.2 measured (2026-10-22, HK egress): static HTML, no captcha — NYC hvac 52 · LA 74 · Dallas 40 · Phoenix 55 · Atlanta 30; NYC "office assistant" 49; RSS blocked; $25/post most cities, $75 SF Bay [K]; ~3-4k light fetches for 450 cities × 6-10 queries | **A separate box-side fetcher + a registry-shaped config, not a GHA lane**: `scripts/craigslist_sweep.py` (fetcher: `www.craigslist.org/search/area/{city}?cat=jjj&query=…` static `cl-static-search-result` rows) + an `INDUSTRIES["home_services_cla"]`-shaped config block (city list × ~10 queries: hvac, plumber, electrician, roofing, construction, dispatcher, office assistant, estimator, coordinator, project coordinator) reusing geo_levels/affirm gates via import. HK egress verified live by B1's probes. Output: `<slug>.json` with derived fields only (title/company/loc/date/query/source + counts) — the committed artifact carries NO post bodies. Box cron weekly; canon absorbs via the drift ritual. Scale: 30 metros × 10 queries ≈ 300 fetches/wk ≈ personal-scale. | M | medium-high (HTML shape stable since 2026-10; ToS posture documented) |
| B6 | **License-board census upstream (CSLB/DCA/DRE/FBN/Socrata) — two uses for the postings pipeline** | Verified census: CSLB full master **233,427 CLEAR+phone / 118,773 hire-capable** (enumerated-pool-full-census.json:8-9); DCA Box 35 boards **3.8M license rows** (B3 §0.1); DRE 427k (§0.2); LA FBN ArcGIS 277k (§0.3); LA Socrata 632k active NAICS-coded (§0.4). Existing machinery: `ingest/data/ats_directory.db`, `build_ats_directory.py`, `board_probe.py`, `gha_board_watch.yml`, `ats_resolve.py` | **(a) Coverage denominator (measurement):** join the harvest's 3,964 head companies to the census → the honest "% of licensed universe captured". Expectation set honestly: S44 L2 measured the name-join ceiling at ~7% (39/558 CA companies; ~40% of CSLB sole owners license under person names) — the CSLB-first enumeration is the engine, the join is enrichment-where-it-hits, and the denominator should be reported per-trade × county (e.g. C-20 HVAC hire-capable LA 470 vs our LA hvac office rows) not as one global %. **(b) ATS-board seed generator (capture):** census (hire-capable, org-flagged, business-type corp) → website discovery (B3 Phase-1 free stack: DCA/DRE/Socrata name+address; Serper/Brave for domains) → `ats_resolve`/`board_probe` against the found sites → seed `ats_directory.db` + the board-watch lanes (`weekly-board-watch.yml` et al) so franchise/regional SMB boards become a FIRST-CLASS posting source (B1's finding 10: our harvest has zero coverage of company career pages). Start with the 118,773 hire-capable CSLB slice (CA-first, per W0 default), then DCA org slices. | (a) S (join + report field) · (b) L (census→website→ATS pipeline, reuses S31-wave machinery) | (a) low-precision-but-honest · (b) high (government data + proven board machinery) |
| B7 | **adzuna `category=` for home services — noise vs evidence** | Probed live this audit (2026-10-24, US-wide, `what=construction office manager`, 45d): **count 1,191 unfiltered → 669 with `category=trade-construction-jobs` (1.8× cut) → 75 with `category=admin-jobs`**. Adzuna current keep-rate 524/9,526 = 5.5% (killed across region/affirm/level gates — not decomposable per-source, A2-10). B4 §3.4 doctrine: category cuts noise AND stamps sectorEvidence (their marketing probe: 5.1× cut); category tags return on rows even unfiltered (B4 §A.1) | **Stamp, don't filter** (or rotate): the corp-office cut lives under admin-jobs/sales-jobs as often as trade-construction — a hard `category=trade-construction-jobs` filter would amputate the 75-admin-jobs class. Recommended: (i) add `category` field from every adzuna row → `sectorEvidence=adzuna_category` (free, per B4 §3.4); (ii) optional query-class rotation (trade-construction for trade queries, admin-jobs for office queries) to buy API quota headroom (250 req/day free, B4 §2). | S | high (live-verified twice) |

---

## §3 The UPSTREAM map for home services (tier model → systematic capture per tier)

Verified model (B1 §0.10, S44 §1/L1): the aggregator stack sees the **formal, paid, mid-market
slice**; the harvest's own head-mix (estimator 23.2%, sales rep/consultant 27.0%, coordinator
11.3%, project manager 11.0%, bookkeeper/accounting 10.2%, scheduler 6.3%, office manager 6.5%,
dispatcher 2.8% of head) is exactly the franchise/regional/staffing tier's office side —
**staffing-mediated (861 head rows = 13.4%; Michael Page alone 320)**.

| Tier | Where its jobs live (evidence) | Systematic capture (what exists → what's missing) |
|---|---|---|
| **T0 smallest** (sole props, sub-10 shops) | craigslist ($25/post, $75 SF Bay) + FB groups (unenumerable) + word-of-mouth + shop window (B1 §1.1/§1.3; FB Jobs product dead since Feb 2023 [K]) | **Missing → B5**: craigslist W4 lane (box-side, derived counts, ~30 metros); FB stays manual (the honest unenumerable); employer side → CSLB-first census + phone-first outreach (S44 L2/L5) |
| **T1 franchise/regional** (ARS 67, Morton Buildings, Carrier, F.H. Furr…) | aggregators (careeret/jooble/adzuna/indeed), staffing mediators, some own ATS boards | **Exists** = this pipeline (kept 14,877, head 6,416/3,964 unique) + B1/B2/B3/B7 unblocks (careerjet leg, zip/gd fc transport, fleet wiring, category stamps). Gap A2-10 (per-query yield) before more queries are minted |
| **T2 employer side** (the licensed universe) | license boards (CSLB 233k CLEAR+phone CA / 118,773 hire-capable; DCA 3.8M; DRE 427k; FBN 277k; Socrata LA 632k NAICS) → company sites → ATS boards | **Partially exists**: ats_directory.db + board_probe + watch lanes are proven (S31-wave machinery) but seeded from AI/tech censuses, not trades. **B6(b)**: census → websites → ATS discovery → board-watch = converts the employer side into a first-class posting source; **B6(a)**: coverage denominator per trade×county (the honest 3,964-vs-233,427 measurement, join-caveat ~7% name-match ceiling per S44 L2) |
| **T3 staffing/recruiting** (the visible middleman) | gpac/Michael Page/Jobot/Actalent/K2/AllSearch… (B1 §0.7) | **Exists**: `is_staffing_company` flag (rolefamilies.py:375-384) + headlined_staffing 861; the split works — use it to route rows (staffing rows = role-market intel, non-staffing = employer leads) |

---

## §4 Per-vertical yield table (which queries earn their keep)

Proxy method (necessarily — A2-10: query text isn't persisted): vertical-token scan of
title+company on the 6,416 head rows and 14,877 kept rows. The 18 `_US_EXTRA_QUERIES`
(industry_sweep.py:121-140) map onto the S42-F9 verticals:

| Vertical (query class) | HEAD rows | KEPT rows | Verdict |
|---|---|---|---|
| construction (broad sweeps + office queries) | **4,126 (64.3%)** | 5,576 | earns its keep massively |
| hvac (hvac sales…) | 731 | 1,309 | strong |
| roofing | 414 | 627 | strong |
| plumbing | 410 | 690 | strong |
| electric | 338 | 470 | strong |
| landscaping | 283 | 313 | ok |
| water/restoration | 116 | 323 | ok |
| fence | 81 | 86 | ok |
| gutter | 74 | 87 | ok |
| solar | 67 | 84 | ok |
| insulation | 62 | 68 | ok |
| concrete | 61 | 79 | ok |
| paving | 50 | 71 | borderline |
| painting | 33 | 137 | thin at head |
| flooring | 33 | 60 | thin |
| kitchen/bath remodel | 29 | 89 | thin |
| handyman | 26 | 313 | thin at head (company-name affirm mostly) |
| countertop | 24 | 29 | thin |
| excavation | 21 | 37 | thin |
| garage door | 19 | 29 | thin |
| security systems | 13 | 13 | near-zero |
| tree service | 12 | 13 | near-zero |
| septic | 12 | 22 | near-zero |
| sewer/drain | 10 | 30 | near-zero |
| drywall | 8 | 9 | near-zero |
| chimney | 7 | 10 | near-zero |
| moving company | 2 | 15 | zero-value |
| cleaning service | 2 | 18 | zero-value |
| junk removal | 1 | 1 | zero-value |
| **pool service** | **0** | (0 token hits) | **zero — the F9 vertical's null result** |
| **appliance repair** | **0** | (0 token hits) | **zero** |

Reading: **the harvest's own finding confirmed** — office-side construction roles dominate;
13 of the 18 F9 vertical queries yield ≤2 head rows each (the "pool service coordinator" class
titles barely exist on aggregators — the jobs exist at T0, i.e. craigslist per B1). Coverage
action: (a) don't mint more aggregator queries for the near-zero verticals (the aggregator
universe doesn't carry them); (b) point those verticals at the B5 craigslist lane + B6(b)
ATS boards instead; (c) fix A2-10 first so per-query (not per-token) yield becomes the gate.

---

## §5 Metadata completeness gaps ("nothing is lost" doctrine)

Per-row schema today (industry_sweep.py:457-469): title, company, loc, url, posted, desc
(≤2,000ch), source, region, affirmTier, level, staffingBrand, srcMode, seed, seedGen,
titleMatchedQuery(bool). Missing, ranked by doctrine cost:

| Field | Why it matters | Cost |
|---|---|---|
| **query text** | per-query yield is the coverage KPI (§4 was forced to token-proxy) | S (persist `r["query"]`) |
| **companyKey** (normalized slug) | the rollup computes `_company_norm` internally but doesn't persist it — no join to jobs.json/roles families, no CSLB/census join (B6a) possible without re-deriving | S |
| **salary** | adzuna salary_min/max + careeret/jooble salary strings all discarded by the fetchers (role_sweep.py:336-345, 796-805, 373-382) — same gap the DMM audit §4 flagged; home-services pay is a first-class decision field | S |
| **sectorEvidence (adzuna category tag)** | free per-row evidence even unfiltered (B4 §A.1; §2-B7) | S |
| **jd_cache consult / descriptionSource** | 908 ok cached JDs unused by this engine (A2-11); industry rows ship 2,000ch snippets while full JDs sit on disk | S-M |
| **distinct n_locations vs rows** | A2-4: the ×N label is rows, not locations | S |
| **firstSeen/lastSeen** | no freshness lifecycle field — staleness analysis (§0) had to be reconstructed from posted+seedGen | S |
| **geoTier / smbSignal** | absent; the B4 §3.3/§3.6 ladder + CSLB-join classes (§2-B6) need them | M |
| **per-source×gate counters + raw-bundle retention** | drops are aggregate-only; raw rows (the per-query/per-source measurement base) are discarded at emit (A2-10) | S-M |
| **run elapsed per source** | the budget guard (F4) has no measured durations to tune budget_seconds against — runtime had to be inferred from commit timestamps | S |

Not gaps (verified fine): region/level/affirm/staffing flags populated and report-consistent;
seed provenance (seed/seedGen/srcMode) complete and test-pinned; gate counters sum exactly;
WHERE histogram report-consistent with the artifact.

---

*— S47-A2 audit sub-agent. Evidence: org artifacts recomputed in full (python), engine read at
cited lines, 85 industry tests green, 2 live adzuna probes (§2-B7), sibling docs read for
strategy intel, org git history for cadence. Nothing committed, nothing pushed.*
