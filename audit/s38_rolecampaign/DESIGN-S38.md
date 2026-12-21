# DESIGN-S38 — the exhaustive-completion round (amendment to DESIGN-S36)

> **Trigger:** the owner's directive — (1) "deep audit of last round's
> coverage; make sure all data collection is finished and the list is
> exhaustive — DONE = ALL DATA COLLECTED, AUDITED, VERIFIED, not just the
> process set up"; (2) "role-filtering waves of sub-agents on the ACTUAL
> roles — grocery was just an example, do your OWN homework"; (3)
> "startup job directories (YC etc.) — aggregator check, else scrape the
> source."
>
> **Evidence base (all live-probed this round, this sandbox):**
> `audit/s38_rolecampaign/engine-census-r2.md` (S38-A),
> `startup-census.md` (S38-B), `fp-wave1-titles.md` (S38-C2),
> `company_sectors.csv` (S38-C1) + this round's probe scripts under
> `scripts/` (sandbox) and the gj 6-query retry capture
> (562 cards — firecrawl's google tier recovered under backoff).

## 0. The completeness doctrine (what "ALL DATA COLLECTED" means)

A source is **COLLECTED** when the sweep has fetched every US PM-family
row the source can serve under its own limits, up to a **documented
politeness cap**; **AUDITED** when a sub-agent wave has adjudicated the
kept rows for FP classes; **VERIFIED** when the per-source yield is
re-measured post-fix and reconciled against the source's own claimed
total (hits/count/totalJobsCount), with the residual gap explained
(dedup overlap, non-PM noise, capped pages). The deliverable is the
coverage table (§5) — measured, not asserted.

## 1. Engine additions (the S38-A/B census verdicts, all endpoint-verified)

| # | source | layer | fetch shape (verified) | depth budget | notes |
|---|--------|-------|------------------------|--------------|-------|
| 1 | **Dice** | l1.5 | RSC flight JSON: GET `/jobs?q=<q>&location=United%20States` (plain urllib + Chrome UA works) → escaped `jobList.data` bracket-walk → 30 rows/page, `postedDate`, `salary`, 500-char `summary`, `detailsPageUrl` | ≤8 pages × 7 queries | keyless, HK-live; page clamp ~41 |
| 2 | **Careerjet v4** | l1.5 | `https://search.api.careerjet.net/v4/query` — Basic auth `key:`, Referer, quoted-phrase `keywords='"product manager"'`, `location=United States`, `sort=relevance|date` | ≤5 pages × 7 queries (20/page) | 6,165 hits claimed; snippet JD |
| 3 | **findwork.dev** | l1.5 | `/api/jobs/?search=product+manager&page=N`, Token key; title field = `role`, JD = `text` (full); client-side usgate | ≤17 pages (count 1,667) | ~7-15 PM/100 rows; full JD = high merge value |
| 4 | **The Muse** | l2 (GHA) | `/api/public/jobs?category=Product%20Management&location=United%20States&page=N` — keyless, full JD | ≤24 pages × 20 | 403 from HK (CloudFront), live from US (Azure lane) — fail-soft locally |
| 5 | **USAJOBS** | l2 (GHA) | `api.usajobs.gov/api/search?Keyword=<q>&LocationName=United States` + owned key + UA | ≤5 pages × 50 | 403 from HK; key verified valid from US |
| 6 | **YC WaaS** | l2 (`yc`) | GET `/jobs/l/product-manager` (curl_cffi chrome131) → Inertia `data-page` JSON (html.unescape) → `props.jobs[]` 25 rows + `totalJobsCount=247`; row: title/salary/location/companySlug/companyBatch/applyUrl | 1 page (no anonymous pagination — auth-walled beyond) | **the startup layer; YC-backed = tech-sector evidence** (`yc_startup`) |
| 7 | **ycombinator.com/jobs** | l2 (`yc`) | GET `/jobs/role/product-manager` (+ `/role/product-manager/remote`) → SSR JSON (34+9 rows) | 1 page | same fetcher, same job-id space |
| 8 | **Wellfound** | l2 | GET `/jobs` (curl_cffi) → `__NEXT_DATA__` apolloState `JobListing` entries (45 listings, 5 PM) | 1 page | keyless feed; GraphQL = CF-walled |
| 9 | **HN Who's Hiring** | l2 | the in-repo `hn_whos_hiring` adapter (live-verified: Oct-2026 = 266 comments, 20 PM-family) | current month | wire into the sweep (the deferred v1.5) |
| 10 | **Talent.com** | l2 | SERP JobCard HTML + JSON-LD, 20 rows | 1 page | closure-tier; no pagination |

Rejected (measured): Himalayas (no text-query param — closure cost
6,000+ requests; skip, documented), JSearch (surface removed — 404),
ZipRecruiter/Monster/SimplyHired/CareerBuilder/Glassdoor/Lensa/BuiltIn/
HiringCafe/WhatJobs/GetWork (CF/DataDome walls; BuiltIn = GHA-probe
candidate later), LinkUp (B2B paid), Otta→WTTJ (EU-heavy, not a US
layer), a16z/antler/sequoia/crunchboard (thin/closed).

**Aggregator check (S38-B, the directive's first branch):** NO covered
aggregator indexes the startup directories — Adzuna PM-100 freshest
scanned: zero startup-board domains in redirect URLs; Jooble: internal
jdp only; GJ via-histogram: LinkedIn/Indeed/Monster/Zip. → scrape the
source (the directive's expected best branch). Confirmed by measurement.

## 2. Depth fixes to existing layers

| source | was | now | expected delta |
|---|---|---|---|
| adzuna | pages 1-2 (100/q) | pages 1-10 (500/q) | 440→~2,000+ raw (pages verified full at 10; sort=relevance default) |
| jooble | pages 1-2 (60/q) | pages 1-5 (150/q) | 420→~900 raw |
| indeed (jobspy) | queries[:5] × 50 | all 7 × 100 | 250→~700 |
| li_keyword | page-0 ladder (unchanged — 429-tight; GHA lane) | — | 70 cards/run from Azure |
| **gj_role** | 1 attempt/query | **per-query retry ×3, 30-45s backoff** (proven: 6/6 queries captured = 562 cards this round) | 168→~700 raw |

## 3. Filter amendments (the S38-C FP waves — grocery was just the example)

**Verified findings:** staffing-repost class = 218 rows/155 companies
(17.8% of kept rows; adzuna 182 + jooble 30); physical-goods title
classes = 28 rows/9 classes; company-level physical-goods = 63 rows/58
companies (needs exact-key seeds, NOT substrings — "quest" would kill
Quest Software); JD-less blind spot = 335 rows (board 211, gj 57, li
63, arbeitnow 4) — G2's pending bucket is structurally 795 rows.

1. **G1B (title-only physical-goods gate)** — the tested 28-row/9-class
   regex from fp-wave1-titles.md §2, applied via a NEW `g1b_fires(title)`
   at the TITLE gate only (never JD: `product line`/`instrumentation`
   are JD-unsafe). Rows hit by G1B → the recoverable bucket (dropped
   CSV), same as G1-family hits today.
2. **Staffing flag (NOT a drop)** — `STAFF_TOKENS` + `STAFF_BRANDS`
   detector (tested: 218 rows, over-filter guard clean on
   Inc/LLC/Group suffixes) → a `staffing_evidence='agency'` flag on the
   row + `staffing_repost` counter in the envelope. Real employer
   unknown ≠ not a real PM opening; the UI surfaces the flag; wave-2
   adjudication revisits if the user wants them gone.
3. **G3 exact-key seeds** — `PHYSICAL_GOODS_SEED`: the 58-company list's
   clear subset (A.O. Smith, Pella, Hubbell, Waters, TE Connectivity,
   McLane, P&G, Procter & Gamble, Genentech, Amgen, Security Benefit,
   FCT …) matched by **normalized full-name equality** (companyKey
   exact), never substring. Division allowlist gains entries only from
   measured divisions (unchanged doctrine).
4. **YC/strong sector evidence** — rows from source `yc`:
   `sector_evidence='division'`, reason `yc_startup` (YC-backed =
   tech-startup evidence, board-curated). HN rows: `hn_whihiring`
   (community = tech companies by norm). Both are KEEP-side evidence —
   documented, not silent.
5. **Grammar fix** — "Manager, Product Program Management" must
   classify adjacent (program-mgmt redirect), not pm: noun-first
   `,\s*product\s+program` head-deny.
6. **Anonymized-employer class** (10 rows: Confidential/stealth/a vinyl
   bar in shibuya) — flag `employer_anonymized`, keep (the usgate and
   family gates already passed them; sector stays pending).

**Deliberately NOT filtered (the over-filter guard, pinned in tests):**
hardware/semiconductor PMs (NVIDIA 12 rows, Lenovo PLM-adjacent) —
owner's existing roster treats hardware cos as tech; fintech/insurtech/
healthtech software PMs; Medela "Devices & SaaS"; Fanatics "Supply
Chain Technology". Judgment calls recorded, not silently dropped.

## 4. The verification loop (AUDITED + VERIFIED, not just collected)

1. Full re-sweep with §1+§2 (local: dice/careerjet/findwork/yc/
   wellfound/hn/talent/adzuna-deep/jooble-deep/indeed-deep/wwr/trio;
   GHA lane: li/gj/muse/usajobs + all local layers).
2. **Wave-2 sub-agent audit on the NEW rows** (fresh agents): sector
   clustering + adjudication of the new engine mix (dice/careerjet
   bring different noise profiles than adzuna/jooble); staffing-flag
   adjudication; G1B blast-radius re-verification on the new corpus.
3. **The coverage report** (§5 table): per source — rows fetched / kept
   post-gates / source-claimed total / ceiling % / residual-gap
   explanation. This is the "DONE" artifact.
4. UI sync (dual-copy), ledger/drift (roles:pm envelope + runs), docs.

## 5. The coverage table (to be filled by the re-sweep — the DONE artifact)

| source | fetched raw | kept post-gates | source-claimed | ceiling % | gap explanation |
|---|---|---|---|---|---|
| (filled post-sweep) | | | | | |

---

# v2 — the R1 fold (review-r1.md: AMEND, F1-F21 all addressed)

> F1-F7 (required) + F8-F18 (recommended) + F19-F21 folded. Evidence
> additions: the adzuna density measurement (this round, scripts/
> s38_adzuna_density.py): **relevance sort holds 100% PM-family density
> through page 50** (50/50 at p1/5/10/15/20/30/40/50); date-sort
> collapses (11/50 p1, 1/50 p5); **relevance+max_days_old=45 = 100%
> density, dates bounded** — the deep config is RELEVANCE+45d.

## §1a. Posted-contract table (F1 — the P0)

| source | native date | mapping → `posted` |
|---|---|---|
| dice | `postedDate` ISO | `[:10]` |
| careerjet | `date` RFC2822 | parsed → ISO `%Y-%m-%d` |
| findwork | `date_posted` ISO | `[:10]` |
| muse | `publication_datetime` ISO (map pinned at first GHA success — F8) | `[:10]` |
| usajobs | `PublicationStartDate` (map pinned same way) | `[:10]` |
| yc WaaS | none in row | `''` (dateless-donor rule) |
| yc.com | `createdAt` epoch-ms (normalize; WaaS/yc.com same-id rows unify via rid-dedup) | ISO |
| wellfound | `liveStartAt` epoch-s | ISO |
| talent | JSON-LD `datePosted` | `[:10]` |
| hn | thread month `YYYY-MM-01` (+ previous month's thread, 2 extra calls — F21) | as-is |

**Two new merge rules (amend DESIGN-S36 §2.4):**
- **rid-dedup**: two rows sharing non-empty `rid` AND `source` merge
  unconditionally (yc WaaS↔yc.com; dice id space).
- **dateless-donor**: donor with `day=None` merges on exact raw-title
  equality + `company_key` equality; counted in `dedup_dateless`.

## §2a. Depth/amendments finalized (F5-F7, F16-F17)

- **adzuna**: `sort_by` UNCHANGED (relevance default — measured 100%
  PM density to p50) + `max_days_old=45` + pages 1-10 weekly (500
  PM-family rows/query cap; density verified to p50 — cap is politeness,
  not exhaustion; --full goes 15 pages).
- **jooble**: pages 1-5. **indeed**: 7 queries × 100. **gj**: retry ×3
  (30/45s backoff) on TRANSPORT ERRORS only — cardless shells don't
  retry (F17). Worst-case credits 21/wk, 42 monthly; fleet ≈ 90-130/mo
  vs ~1,190 banked → runway ≈ 9-13 mo.
- **--full (F16)**: tail queries capped at 3 pages (breadth over depth);
  core queries keep full depth.
- **yc layer adds fetch C** (F18): the 6 US city pages
  (`/jobs/location/{new-york,san-francisco,los-angeles,seattle,boston,
  austin}` — 50 rows each, keyless, client-side family filter, rid-dedup).
  Ceiling: 247 board PM total, ~70 role-page + ~300 city-page raw →
  after family filter/dedup the accessible ceiling; residual =
  auth-walled deep pagination, documented.
- **Politeness (F20)**: dice ≥1s, careerjet/findwork/muse/usajobs 1-1.5s.

## §3a. Filter amendments finalized (F3, F12-F15, F19)

- **G1B** fires at the TITLE gate alongside `g1_fires` → dropped CSV
  with `reason="g1b_title"`, **`recoverable=True`** (wave-2
  re-adjudication). Never merged into G1; never applied to JD/loc.
  T6 gains the software-PLM guard (negative lookahead for
  `platform|cloud|software|saas|api` — F13).
- **Staffing flag**: row fields `staffing_evidence`, `employer_anonymized`
  + counter `staffing_repost`; homes enumerated (F11): inventory CSV
  cols, UI bundle rows, job-explorer RoleRow + badge + stats line.
  Detector = STAFF_TOKENS ∪ STAFF_BRANDS (^-anchored — known
  limitation recorded). **Anonymized keys (`confidential`, `stealth*`,
  `unknown`, mangled names) are EXCLUDED from merge eligibility**
  (F14 — salted by rid).
- **PHYSICAL_GOODS_SEED matcher (F12)**: normalize company → strip legal
  suffix tail (inc|corp|corporation|llc|ltd|co|company|usa|americas|
  incorporated) → slug → **set equality** against seed slugs; seeds
  derived per observed variant form (P&G AND Procter and Gamble).
  Pins: "quest diagnostics" buckets, "quest software" survives.
- **YC evidence = 'board' grade** (F19), reason `yc_startup`/`hn_whihiring`;
  applied **post-merge keyed on companyKey** (F2 — the survivor inherits
  keep-side sector evidence from donors AND a YC_COMPANY_SLUG seed set
  built from the yc layer's companySlug values covers non-yc-sourced
  rows of the same companies). `sector_reason` column added to outputs.
- **board_family demotion DECIDED (F15): REMOVED** — the R2-hardened
  grammar is the family authority (88 adversarial pins); jobFamilyGroup
  remains as a note field only. The 44 mislabeled adjacent rows become
  pm. Corpus pins updated.
- **Grammar fix placement (F21)**: `,\s*product\s+program` head-deny
  lands in REDIRECT (step 2), before PM_CORE.

## §4a. Wave-2 + lane + coverage finalized (F4-F5, F7-F10)

- **Wave-2 scope = the FULL re-derived corpus** (post-re-sweep kept
  set), delta-vs-last-snapshot flagged for prioritization; the 45
  jd_g1_fires rows get explicit disposal (seed-absorbed vs adjudicated
  vs kept-pending); staffing adjudication included.
- **Lane (§6 new)**: `timeout-minutes: 90`; env block materializes
  CAREERJET_API_KEY/CAREERJET_REFERER, FINDWORK_API_KEY,
  USAJOBS_API_KEY/USAJOBS_USER_AGENT (from INGEST_ENV — the committed
  .env fallback works but the explicit materialization is the stated
  path); runtime comment updated (~15-20 min typical weekly).
- **Muse/USAJOBS field maps (F8)**: first successful GHA fetch captures
  one page JSON to `audit/s38_rolecampaign/` as evidence before gates
  rely on the maps (local runs 403 — fail-soft).
- **Coverage table (F7)**: per source — raw fetched / kept /
  source-claimed / **density-scaled PM-family estimate** /
  variant-overlap factor / ceiling% vs (d) / gap decomposed into
  measured buckets (family_other, usgate_non_us, dedup_merge,
  capped_pages, stale_tail, residual_dup).
- **Residual-dup audit (F10)**: post-merge pass counting rows sharing
  (title_core, loc-prefix) across sources → envelope counter
  `residual_dup_est`; the companyKey variant map grows from its
  measured top collisions (AMD↔Advanced Micro Devices class).
- **SRC_US priors (F21)**: dice/careerjet → client-side `_classify_loc`
  (1-2/30 leak measured, caught); findwork/muse/usajobs → client-side;
  yc → 'remote|us' prior from location string.
- **Fetch order within l1.5 (F9)**: findwork (full JD, cleanest) FIRST,
  then adzuna, dice, careerjet, jooble, indeed — intra-tier ties keep
  the first-registered row. muse/usajobs stay l2 = closure-tier
  (deliberate, documented).
- **CLI (F21)**: `--skip li,gj,muse,usajobs` flag for local runs.
