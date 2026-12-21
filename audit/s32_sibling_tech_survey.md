# S32-a — Sibling-Repo Aggregator Tech Survey (the LinkedIn-only frontier + the aggregator layer)

> Task ID: s32-a (research sub-agent, READ-ONLY on both trees; this file +
> the worklog entry are the only writes). Date: 2026-10-12.
> Scope: /home/z/experiments (= `strbtwc/ai-job-search-experiments`, "canon",
> the e2e journey map repo; facet-02 is a LIVING PORT of the sourcing layer)
> and /home/z/research (= `strbtwc/job-sourcing-research`, "jsr", the main
> pipeline). Question: what job-sourcing/collection tech in the sibling repo
> is MORE ADVANCED than the main pipeline — especially at the AGGREGATOR
> level — and what should the ~40 LinkedIn-only census companies ride on?

---

## 1. Aggregator-tech inventory (tool · path · what it does · cost/auth · alive?)

### 1a. The journey map's validated picks (00_meta/research/FEATURE_MAP.md + GAP_RESOLUTIONS.md)

| Tool | Where cited | What it does | Cost/auth | Alive? |
|---|---|---|---|---|
| **ResumeWing `aggregator.py` pattern** (B1 pick) | `00_meta/research/FEATURE_MAP.md:271-308` | ThreadPoolExecutor parallel fetch of 5-12 no-key board APIs + MD5-of-URL dedup. Live-validated: 5/6 no-key APIs → 35 jobs/4.02s ("Python Developer": Remotive 4, Arbeitnow 8, TheMuse 8, RemoteOK 8, Jobicy 7; Himalayas 403) | free, no key | ✅ (this pattern IS the main repo's `sources/__init__.py` registry) |
| **job-ops Levenshtein dedup** (B1 pick, the "hybrid" second half) | `FEATURE_MAP.md:284`, `GAP_RESOLUTIONS.md:1788` | `deduplicateJobsByTitleAndEmployer` from `shared/src/job-matching.ts` (337 LOC) — catches cross-source dups MD5-of-URL misses (same job on LinkedIn vs company page) | free (port TS→Python) | recommended, NOT ported into main repo |
| **`speedyapply/JobSpy`** (gap-research headline find, 4.1k★) | `GAP_RESOLUTIONS.md:170, 237`; salary lane line 23 | Python multi-board scraper (LinkedIn/Indeed/Glassdoor/Google/ZipRecruiter/Bayt/Naukri/BDJobs). Map's verdict: "**Should replace B3 (LinkedIn auth) and complement B1**" — the biggest OSS coverage uplift | free, no key (tls-client impersonation) | ⚠️ partial in main repo: JobSpy:Indeed ✅, JobSpy:Google 429-intermittent, JobSpy:Glassdoor/Zip 403 CF (SOURCE_AUDIT §1) |
| **JobSpy GraphQL technique for Glassdoor** (D10/D12) | `GAP_RESOLUTIONS.md:35, 37` | Glassdoor GraphQL replay pattern for interview-process + reviews data | free-ish (login-ish, ToS risk) | not built anywhere |
| **hendrixfreire/linkedin-job-scraper** (B4 pick) | `FEATURE_MAP.md:328-342`; `facets/02_job_sourcing/research/09_linkedin_job_scraper/SUMMARY.md` | LinkedIn Guest API, stdlib-only, triple dedup (URL + `title\|\|company` + reported-signal). Live 8 jobs/6s; integrated `src/candidatura_agent/linkedin.py` is the production version | free, no auth | ✅ (this IS the main repo's `linkedin_guest.py`, lifted verbatim — byte-identical to the port today) |
| **career-ops `scan.mjs`** (~95 providers, B2/B5 pick) | `FEATURE_MAP.md:291-308` | Plugin-based portal scanner, ~95 provider configs; standalone runnable, Playwright only for `--verify` | free | vendored for facets 04/05 (cover-letter/apply), not as a sourcing source in either repo's ingest lane |
| **SerpAPI / Google-Jobs** | only research-summary mentions (`facets/09_offer_transition/research/15_gap_salary/raw/readme_alexzkhan07_compensation-benchmarking.md:71,308` — a third-party README) | Google Jobs SERP via SerpAPI | key, paid | ❌ never picked; JSearch (the RapidAPI Google-Jobs proxy) was the main repo's version and is now DEAD (key dead / worthless verdict, SOURCE_AUDIT §7) |
| **TheirStack / Techmap / Coresignal** (licensed aggregators) | main-repo authority: `job_sourcing_methodology.md:156-158, 231-238`; `.agents/kb/domain-source-landscape.md:31-33` | TheirStack $49–$5,500/mo (225M+ jobs, 352K sources, 200 credits/mo free); Techmap $1/1K jobs, free 1K/mo (407M jobs, 250 countries); Coresignal $49–$1,500/mo (399M jobs incl. **LinkedIn depth**, 14-day trial) | paid | not wired anywhere; methodology verdict: SKIP at personal scale ("aggregators are NOT licensed — they scrape the same public ATS APIs you can call free"; the pay-for is dedup/normalization/freshness SLA) |
| **Apify marketplace actors** (scraping-as-a-service) | `GAP_RESOLUTIONS.md:193, 224`; `job_sourcing_methodology.md:184` | `curious_coder/indeed-scraper` 90-95% success $0.25–$1/1K results; Glassdoor actors ~$5/mo credit | $5 free trial; PAYG | not wired; methodology's "personal-scale winner for Indeed" if Indeed is ever needed |

### 1b. The facet-02 living port's own aggregator surface (`facets/02_job_sourcing/build/jobsearch/sources/aggregators.py`)

The port's sweep lane (the gaming vertical, D23+) has **niche aggregators the
main repo does NOT have** — `SOURCES` registry at
`aggregators.py:130-139`, budgets at `:146-166`:

| Source | Endpoint (line) | What it does | Status |
|---|---|---|---|
| `hitmarker_sitemap` | sitemap.xml index → per-job pages (`:481-694`) | gaming-jobs aggregator crawled via XML sitemap; company-slug splitting; lastmod → posted_hint | ✅ live; 4-call budget (ToS) |
| `hitmarker_details` | detail-page row upgrade (`:798-1115`) | JSON-LD + embedded-JS extraction upgrades sitemap rows (salary, location, work-mode); budget 750/day @ ≤1 rps + ±30% jitter, **fleet batch lane** (12 jobs/req) | ✅ live; evidence-gated to 1,000 |
| `hitmarker companies()` | Sprig/Craft component pagination (`:695-797`, `census_sources.py`) | the 7,802-company directory walk (48/page via `actions/sprig-core/components/render`, keyless, page-bound component hashes) | ✅ live (census lane) |
| `wwi_rss` | `workwithindies.com/careers/rss.xml` (`:1116-1266`) | RSS + per-job JSON-LD detail upgrade (F12) | ✅ live; 100/req budget |
| `gjd_usa` | `gamesjobsdirect.com/jobs-in-usa` SSR pages (`:1267-1410`) | server-rendered listing pages, 160-page budget @0.5s delay | ✅ live |
| remotive / remoteok / jobicy / arbeitnow | (`:1411-1676`) | the horizontal remote-API re-sweeps with per-source budgets (Remotive ≤4/day ToS) | ✅ live (same APIs the main repo has, but budgeted) |

And the port's `site_boards.py` has **canon-native adapters absent from the
main repo's site_boards.py** (grep-verified: 0 hits for these kinds in
`/home/z/research/ingest/jobsearch/sources/site_boards.py`):

- `custom:googlecareers` (`site_boards.py:5555+`) — **Google's own board**
  (careers.google.com) via the SSR `AF_initDataCallback({key:'ds:1'})` data
  island; 21-field row shape pinned, null-rows pagination terminator,
  detail synthesized from cached list (zero extra network). 1,702 rows in
  the gaming inventory.
- `ats:avature:{portal}` (D29 §N4, `site_boards.py:40-46, 4544+`) —
  Avature portals, tenant→host map in-code.
- `ats:phenomsitemap:{refNum}` (`site_boards.py:4541+`, e.g. ACPUUS) —
  Phenom-tenant careers crawled via sitemap (the Activision lane).
- `custom:valve` (D29 §N5-C3) — Valve's custom board.

### 1c. Transport / IP-diversification tech (the "beyond Netlify" question)

| Tool | Path | What it does | Cost | Status |
|---|---|---|---|---|
| **agent-fetch-kit** (vendored) | `/home/z/experiments/vendor/agent-fetch-kit/` (README.md:10-18) | 7-tier escalation ladder: curl_cffi → Supabase edge proxy → Netlify edge → Firecrawl → Zenrows → GHA Azure compute → local patchright stealth browser | free + credits | ✅ vendored; ALSO vendored in the main repo at `/home/z/research/tools/agent-fetch-kit/` (slightly different revisions; main has REPO-INTEGRATION.md) |
| **THE NETLIFY WORKER FLEET (the headline find)** | `facets/02_job_sourcing/build/fleet/` (fleetctl.py, fleet-worker.mjs v1.1, fleet_transport.py, pacing.py, observe.py, seam.py) + `data/fleet/` | **91 anonymous Netlify accounts** (`tokens_raw.txt`, batch-created 2026-03-08/09, predating the 2026-07-28 anonymous-invocation cutover), each with a DRAFT-deployed (0-credit) fetch worker at a per-deploy URL; **86 verified / 5 dead** (sites.json, seq 271). Orchestrator side: per-domain scheduler (capacity-1 continuous refill, `FAMILIES` interval table, unknown-host 500ms→2s→1s pacing), round-robin dispatch over live sites, per-site caps ≤200 invocations/≤400 MB/day, platform-vs-target cooldown separation (outer 4xx/5xx cools the SITE; inner 429 cools the TARGET DOMAIN + sticky-halves family QPS with 24h decay), batch lane (12 jobs, conc 1, delay 1000), SSRF re-checks, rate-header normalization. Worker v1.1: 22s batch deadline, 4MB envelope budget with FIFO body demotion, charset sniffing, job-shape validation | free (draft deploys 0 credits; sync functions ~0.0006-0.167 cr/inv; design says ~3-46 cr/site/mo vs the 300-cr pool) | ✅ LIVE — the wikidata 429 wall fell fleet-first ("CENSUS COMPLETE in ONE run… 2,198 claims in 44 calls", EXECUTION_PLAN AA5); `fleet_proven.json` = 118 hosts proven, 3 fleet-first (`query.wikidata.org`, `www.wikidata.org`, `hitmarker.net`) |
| **fleet reference knowledge** | `facets/02_job_sourcing/research/netlify-free-tier-maxxing-AGENTS-vendored.md` | the empirical Netlify free-tier bible: draft deploys = 0 credits, N accounts = N×300 credits, per-deploy anonymous URLs, credit meters, API rate limits (500 req/min; deploys 3/min & 100/day) | free | ✅ vendored (canon-only) |
| **main repo's own fleet instrument (smaller)** | `/home/z/research/scripts/s21_netlify_fleet.mjs` (+ `ingest/.netlify_fleet_keys` = **93 keys**, registry `ingest/data/ats_seed/s21_fleet/sites.json` = **6 sites**) | same technique, earlier generation: generic worker (`op: fetch / search (DDG SERP) / ip`), CLI draft deploys, registry invoke | free | ✅ 6 sites deployed; NOT integrated into `ingest/jobsearch/transport.py` (the seam rungs live canon-side, `fleet/seam.py`) |
| **Netlify compute-as-build proof (leg-1)** | `/home/z/research/scripts/s30_netlify_leg1_*.mjs/.py/.sh` + `audit/s30_netlify_leg1_results.json` | zip-build trigger → poll → 0-credit guard → blobs harvest: ran 20 board URLs through a build-as-compute deploy | free | ✅ proven (S30); "leg-2 STILL deferred" (PLAN.md:1062) |
| firecrawl (stealth, JS render) | main repo `_fetch_text_laddered` (`ingest/jobsearch/sources/site_boards.py:9721+`); kit tier 3 | requests → curl_cffi chrome131 → firecrawl stealth for the CF-walled boards (gigacloud/mce/amcrest 403 every datacenter egress) | ~470 credits left; weekly cadence ~3 cr/wk | ✅ alive, budgeted |
| ZenRows / Supabase tiers | `ingest/jobsearch/transport.py:51-165, 166-227` | zenrows_fetch_json/text + supabase_fetch_json | — | ❌ **BOTH DEAD** (worklog S31: "supabase+zenrows dead; tier6 patchright now installed") |
| Proxies (residential/Bright Data/Oxylabs) | `job_sourcing_methodology.md` (M20: "buy only if curl-cffi doesn't solve it") | — | $ | never bought, never needed |

---

## 2. LinkedIn-guest history in these repos (everything known)

**Endpoints (both repos, byte-identical module
`ingest/jobsearch/sources/linkedin_guest.py` =
`facets/02_job_sourcing/build/jobsearch/sources/linkedin_guest.py`):**
- SEARCH: `https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search`
  (`linkedin_guest.py:21`) — params `keywords, location, f_WT (1/2/3),
  f_TPR=r2592000 (30d), sortBy=DD, start` (true offset).
- DETAIL: `https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}`
  (`:22`) — full description (`show-more-less-html__markup`), work mode,
  closed flag, applicant counts, req-id.

**Pagination & card shape (B2-fix 2026-09-09, SOURCE_AUDIT §1:36):**
~10 cards/page; `start` is a TRUE offset — the old fixed 25-step skipped
~60% of cards; the pager advances by cards RECEIVED (`linkedin_guest.py:252-254`);
a SHORT page (<10 with cards) = genuine tail; the tiny chromeless STUB
(~26B, `<!DOCTYPE html>\n\n<!---->`, H3v P2 live-probed 2026-09-17) =
genuine end-of-serving; a 302→authwall full page = the WALL; empty-200 =
soft-wall AMBIGUOUS, retryable, never terminal (the S9 doctrine,
`corroborate.py:452-510`).

**Ceilings (empirical, `job_sourcing_methodology.md:43, 264, 411`):**
~500 jobs per (keywords, location) query (189 jobs across 21 pages, empty
at `start=525`); **soft-block at ~1-2k requests/IP/24h before 429 +
authwall rechallenge**. Politeness posture in code: 1s page pause
(`_PAGE_PAUSE_S=1.0`, `_INDEX_PAUSE_S=1.0`), ≤10 pages / ≤100 cards per
fetch (`linkedin_guest.py:28-31`), circuit breaker on N consecutive blocked
details (`corroborate.py` fetch_signals).

**Transport:** curl_cffi `impersonate='chrome131'` + a Referer synthesized
from the search URL (`scripts/linkedin_validation.py:22-31`,
`linkedin_guest_scraper.py:32-42`). No auth, no proxy, no captcha. Plain
`requests` works too (the ingest `fetch_text` seam) — impersonation is
belt-and-braces.

**What does NOT work (all live-probed, both repos):**
- LinkedIn MAIN SPA `/jobs/search/`: 200 but **authwall** ("Sign in to view
  more jobs" CTA, no incremental cards) — plain Playwright AND stealth
  Playwright AND ZenRows all hit it (`research_data/stealth_tests/all_results.json`
  `linkedin/plain_playwright` blocked:True; `validation_results/zenrows_hk/zenrows_linkedin.html`
  contains "authwall"; methodology §41: "Returns 200 on LinkedIn main SPA
  but hits authwall — use Guest API instead").
- The **f_C= company facet** on the main SPA (e.g. Trina
  `linkedin.com/jobs/search/?f_C=696485`, `ingest/data/ats_seed/s31_wave/re_trina.md:59`)
  — auth-walled class; the S20 channel research verdict was
  "**CORROBORATION ONLY** (already wired)" (`s20_expansion/channel_research.md:21`).
  NOTABLY: f_C on the **guest** endpoint was never probed — the guest
  search only ever used keywords/location/f_WT/f_TPR in-repo.
- Supabase edge proxy on LinkedIn guest: WORKS (accelerator, 200 OK 263KB
  1.22s, edge-cache faster than direct) but is an accelerator/IP-rotator,
  not a bypass (60 req/min cap, AWS ASN-flagged for CF sites).
- ZenRows/Netlify tiers: LinkedIn guest reachable, main SPA not.

**Detail-page signal extraction (the corroboration value):**
`num-applicants__caption` is the AUTHORITATIVE applicant source (S9-audit
D3 P2 fix, anchored scan so description prose can't override an exact
"37 applicants"); requisition-id two-pass (anchored "Job Requisition ID"
label wins; bare `JR\d{7,8}` second pass — NVIDIA: only 8.6% of cards
carry the label, many more the bare token, `linkedin_guest.py:44-53`);
`posted-time-ago__text`. Observed buckets live: "among first 25" ×565,
"Over 200 applicants" ×108 (D3 audit). The join: NVIDIA 478 matched /
882 no_match on reqId+title (SOURCE_AUDIT §1:37).

**Dedup:** `job_key(title, company)` — lowercase, HTML-unescape, trailing
dash/paren/pipe qualifiers stripped, internal whitespace collapsed (S9 C4:
a true pair separated only by a double space) (`linkedin_guest.py:91-107`).
Reposts with new IDs = `possible_duplicate` signal, never auto-skip (exp 09).

**Corroboration machinery beyond the fetch (`corroborate.py`, 1042 LOC):**
`LinkedInSignalProvider` — `index_cards` (single mode) +
`index_cards_partitioned` (slice mode) with the blocked_empty doctrine;
`search_title` (S9 targeted one-page relevance search with the EXACT req
title, GT-calibrated verbatim_match); `fetch_signals` circuit breaker;
`_blocked_record` so a wall never masquerades as no_match (B5). Status
vocabulary `matched|no_match|blocked|not_checked`.

**Historical probes (the census-company evidence):**
- `scripts/s17_li_card_probe.py` / `s18_li_card_probe.py` — the S15/S17
  lesson: **li_variants must be the EXACT card strings (lowercased), probed
  live, never guessed**; probed MiniMax/Shengshu/Horizon Robotics
  (s17) and HoYoverse/miHoYo/PlusAI/Plus/United Imaging (s18) via
  `prov._paginate_query(company, "United States", variants, 2, 40, 0, seen)`.
  These prove the guest search + card-company-string matching surface
  works for exactly the LinkedIn-only census cohort.
- exp 09 (`facets/02_job_sourcing/research/09_linkedin_job_scraper/`):
  validated 2026-08-18 — "Guest API still alive, returns real BR jobs,
  NOT neutered"; 8 jobs/6s; the integrated `candidatura_agent/linkedin.py`
  is production-quality (the standalone has 3 documented bugs:
  work_mode enum, posted_at drop, weak description regex).
- `research_data/stealth_24_linkedin_guest_api.json` /
  `stealth_23_linkedin_authwall.json` — web-research captures confirming
  the two endpoints and the 24h-UTC rate-limit doctrine.
- Census seeds carry the surface hints:
  `linkedin.com/company/ugreen-technology/jobs/` (careers_hint,
  `s25_census/companies.jsonl`), Henlius USA LinkedIn jobs, Temu/Whaleco,
  XD/TapTap "18 US open roles via LinkedIn" — i.e. the census lane has
  already PRIMED the company-slugs; what's missing is the collection verb.

---

## 3. Anything more advanced than the main pipeline's census lane?

The main repo's per-company census lane (153 watches, ~39 adapter kinds,
j2w/ssrpage/beisen/mokahr/feishuhire/trinethire/tribepad...) is the
mature leader and the port tracks it (PROVENANCE pin bda6fdc, drift #40,
ledger #42; "upstream's S31 = the 111-custom-site adapter wave — expect a
BIGGER code window" = drift #41 incoming). The genuinely MORE-advanced
canon-side items:

1. **THE FLEET (D31) — IP diversification + per-domain rate scheduling.**
   The main repo's transport ladder (requests → curl_cffi → firecrawl;
   netlify=1 function, zenrows/supabase dead) has NO fleet rung in the
   ingest seam — only the standalone 6-site `s21_netlify_fleet.mjs`
   instrument and the leg-1 compute proof. Canon's fleet is 91 sites /
   86 live with the full scheduler/cooldown/budget machinery
   (`fleet_transport.py`), the seam rungs already wired at
   `_wd_api_get/_http_get/_http_post_json/aggregators/base`
   (EXECUTION_PLAN AA3), and the live proof that a per-IP 429 wall
   (wikidata) fell fleet-first. This is the single biggest capability gap.
2. **Niche-vertical aggregator sweep with per-source budgets** —
   hitmarker sitemap+details (incl. the fleet batch lane),
   workwithindies RSS+JSON-LD, gamesjobsdirect SSR; plus the
   Sprig-component company-directory walk (7,802 companies). Pattern
   generalizes to any sector vertical (the "second vertical" is already
   a planned canon roadmap item).
3. **`custom:googlecareers` / `ats:avature` / `ats:phenomsitemap` /
   `custom:valve` adapters** — surfaces the main census lane lacks
   (Google's own board is 1,702 rows of the gaming inventory).
4. **Job-ops Levenshtein cross-source dedup** — recommended in the map,
   never ported; the main repo's dedup is URL/`job_key`-based
   (cross-aggregator title+employer fuzzy dedup is the gap the map
   explicitly calls out).
5. **The gaming-vertical's census-side discovery stack** (Wikidata SPARQL
   census + Hitmarker directory + Wikipedia lists, `census_sources.py`)
   is a company-universe enumerator the jsr census lane doesn't have —
   though jsr's own census lane (LCA backbone + ats_directory 9,705 live
   boards + seed dictionaries, `s20_expansion/channel_research.md`) is
   the stronger general-purpose enumerator for the CN-company cohort.

Shared (NOT canon-ahead): the ats_directory (9,705 live boards:
greenhouse 5,294 / ashby 2,437 / lever 1,964 / SR 10; 266,231 jobs) is
jsr-native — canon absorbed the snapshot byte-identically (G2). The
LinkedIn guest client is byte-identical. The watch/one-fetch contract and
h1b lanes flow jsr→canon.

---

## 4. Top-3 recommendations (the ~40 LinkedIn-only companies + the aggregator layer)

### R1 — Wire a `linkedin_company_guest` "pseudo-board" watch class on the EXISTING guest machinery (free, ~1-2 days)

The 40 LinkedIn-only companies (Govee, JinkoSolar, EVE, VAVA, VeSync,
Skyworth, HeyTea, Renogy, Ugreen, Trina-US, XD/TapTap, Temu/Whaleco, ...) 
can ride `corroborate.LinkedInSignalProvider._paginate_query(company,
"United States", li_variants, ...)` — the s17/s18 card-probe pattern is
the worked example, and the census seeds already carry the LinkedIn
company slugs. Design constraints already solved in-repo: exact
card-string li_variants (S15 lesson), blocked≠no-match honesty (B5),
partitioned index + circuit breaker, 1s pacing. Volume math: 1 company
≈ 1-2 search pages + ~10-40 detail pages ⇒ the whole 40-company cohort
≈ 40 search queries + ≤400 details/day ≈ well under the ~1-2k req/IP/24h
soft block; run on GHA Azure egress (US IP, free minutes) or R2's fleet
for IP rotation. **Spike first:** probe `f_C={companyId}` on the GUEST
endpoint (never tested in-repo; the main-SPA f_C is authwalled but the
guest endpoint may honor the facet — the Trina f_C=696485 link is the
known ID to try) — if it works it beats keyword-noise matching.
Fallback verbs: `linkedin.com/jobs-guest/jobs/api/jobPosting/{id}` per
card; `job_key` dedup already exists.

### R2 — Adopt canon's fleet transport into the main repo's ladder (free, the highest-leverage port)

Port `fleet/fleet_transport.py` + `fleet-worker.mjs` + `fleetctl.py`
(same-owner code, MIT-grade provenance: PROVENANCE drift ledger already
treats canon↔jsr as one program) and wire it as a rung in
`ingest/jobsearch/transport.py` after curl_cffi (env-gated
`FLEET_TRANSPORT=1`, registry default `facets/02_job_sourcing/data/fleet/sites.json`
→ re-point at the main repo's own `ingest/.netlify_fleet_keys` (93 keys —
canon used 91 of the same batch; sites deploy via the existing
`s21_netlify_fleet.mjs deploy <n>`). Wins: 86+ fresh AWS us-east-2 IPs
for the LinkedIn guest soft block (1-2k/IP/day ⇒ ~170k req/day ceiling),
per-domain pacing that respects LinkedIn's 24h reset, retry-rescue for
the CF-3 boards (gigacloud/mce/amcrest 403 every datacenter egress —
though CF-hard sites need firecrawl, fleet AWS IPs are a cheaper first
rung). Honest costs: 5 dead tokens to replace; correlated-suspension
risk (one creation batch — D31 §2.2 disclosure); Netlify API rate limits
(500 req/min) are irrelevant at this dispatch volume.

### R3 — Refresh the aggregator layer: prune the dead, add budgeted sweeps + one cheap paid fallback

- **Prune/demote:** glassdoor (dead), jsearch (dead), jooble (500-req
  LIFETIME cap — keep opportunistic), careerjet (TRUST-3 120-char
  excerpts; keep the IP-allowlist automation for spot use).
- **Keep alive:** JobSpy Indeed (works, 3s/3 rows); JobSpy Google (429 —
  retry-tier); the 7 no-key remotes; WTTJ Algolia; Workable global.
- **Add (canon-proven patterns):** per-source budgeted sweep discipline
  (`DEFAULT_BUDGETS` caps + jitter) over the live set; and the niche
  aggregator pattern (hitmarker/wwi/gjd) generalized to the census
  verticals — e.g. the same sitemap+JSON-LD upgrade lane works for any
  jobs-sitemap aggregator in the census cohorts.
- **Paid fallback (only if the guest lane degrades):** Techmap free
  1K/month + $1/1K (bulk, 250 countries) or Coresignal's 14-day trial /
  $49 Starter — Coresignal is the one with **LinkedIn depth** (399M jobs
  scraped from LinkedIn/Indeed/Glassdoor), i.e. the only licensed
  aggregator that covers the LinkedIn-only cohort. Methodology verdict
  stands: SKIP at personal scale unless the free lane fails.
- **firecrawl (~470 credits)** stays the CF-walled tier (weekly cadence,
  ~3 cr/wk — D-S31-1); no firecrawl-search usage exists in either repo
  (the kit uses firecrawl scrape only) — firecrawl's /search endpoint is
  an untested option if a SERP lane is ever wanted.

---

### Evidence index (primary citations)
- `00_meta/research/FEATURE_MAP.md:271-342` (B1/B4 picks), `:1788` (jobspy note)
- `00_meta/research/GAP_RESOLUTIONS.md:23,35,170,193,224,237` (JobSpy/Apify/always-buy)
- `facets/02_job_sourcing/README.md` (charter; upstream split D22-d P2), `build/PROVENANCE.md` (pin bda6fdc, ledger #42)
- `facets/02_job_sourcing/build/jobsearch/sources/aggregators.py:128-190` (SOURCES + budgets)
- `facets/02_job_sourcing/build/jobsearch/sources/site_boards.py:5555+` (googlecareers), `:4541+` (phenomsitemap)
- `facets/02_job_sourcing/build/fleet/{fleetctl,fleet-worker.mjs,fleet_transport}.py` + `data/fleet/{sites.json,tokens_raw.txt,fleet_proven.json}`
- `facets/02_job_sourcing/research/vertical-sweep-design-d31-fleet-scale.md` (design), `netlify-free-tier-maxxing-AGENTS-vendored.md`
- `facets/02_job_sourcing/research/09_linkedin_job_scraper/SUMMARY.md` (exp 09)
- `ingest/jobsearch/sources/jobspy_source.py:1-41` (docstring: sites, footprint), `:122-166` (fetch)
- `ingest/jobsearch/sources/linkedin_guest.py:21-31,44-53,91-107,183-258`
- `ingest/jobsearch/corroborate.py:429-530` (LinkedInSignalProvider), `:87-112` (constants)
- `ingest/SOURCE_AUDIT.md:29-79,192-210` (per-source verdicts)
- `job_sourcing_methodology.md:39-45,129,157-158,184,264,302,313,329,411` (ceilings, pricing, LinkedIn row)
- `scripts/{linkedin_validation,linkedin_guest_scraper,s17_li_card_probe,s18_li_card_probe,s21_netlify_fleet.mjs,s30_netlify_leg1_*}.py`
- `research_data/stealth_tests/all_results.json`, `validation_results/zenrows_hk/*`, `research_data/zenrows_tests/zenrows_results.json`
- `ingest/data/ats_seed/s20_expansion/channel_research.md` (channel verdicts), `s25_census/companies.jsonl` (LinkedIn careers_hints), `s31_wave/re_trina.md:59` (f_C)
- `scripts/s30_stealth_probe.py` (patchright XHR capture), `ingest/jobsearch/sources/site_boards.py:9721+` (ladder)
- `PLAN.md:1057-1062`, `HANDOFF.md:99-104` (the frontier directive)
