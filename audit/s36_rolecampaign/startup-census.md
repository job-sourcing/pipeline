# S38-B — Startup Job Directory Census (role-campaign layer extension)

> **Task**: S38-B, RESEARCH ONLY (probe live sources; no git, no pipeline,
> no firecrawl/zenrows spend). Owner directive: *"startup jobs, from all
> the startup job directories (e.g. y combinator etc.) — see if there's
> an aggregator already or go and scrape the source."*
> Probed live 2026-10-15 (HK/Alibaba egress; curl_cffi chrome131 where
> noted). Probe scripts: `/home/z/my-project/scripts/s38b_probe_*.py`.
> Evidence blobs: `/home/z/my-project/scripts/probe_out/`.

## 1. Aggregator-coverage verdict table

| Source | Aggregated by an already-covered engine? | Evidence | Direct API path (keyless unless noted) | PM yield (measured) | Pagination | Verdict |
|---|---|---|---|---|---|---|
| **YC Work at a Startup** (workatastartup.com) | NO | Adzuna US PM 100 freshest rows: 0 `redirect_url`/company matches for `workatastartup`; Jooble 30 rows: links are `jooble.org/jdp/…` internal redirects, 0 matches | **Inertia SSR JSON**: `GET /jobs/l/product-manager` → `<div data-page="{…}">` blob (25 rows + `totalJobsCount`); detail `GET /jobs/{id}` → full JD | **247 board-total PM**; 25/role-page, 21 PM-titled | `?page=N` ignored (SSR + X-Inertia); Algolia `Job_production_v2` exists but anon-walled (403) | **ADD-AS-LAYER (top pick #1)** |
| **ycombinator.com/jobs** (YC's own SEO pages) | NO | same as above (same employer universe) | `GET /jobs/role/product-manager` → Inertia `WaasJobListingsPage` `jobPostings` (34 rows, richer fields) | 34 rows / 20 PM-titled / 23 US-ish; `/remote` sub-page 9 rows / 5 PM | none (fixed caps 34/50) | **ADD-AS-LAYER (same fetcher as WaaS)** |
| **Wellfound** (ex-AngelList Talent) | NO | Adzuna/Jooble scans above; GJ via-histogram (S36-impl) = LinkedIn/Indeed/Monster/Zip only | `GET /jobs` → `__NEXT_DATA__` apolloState (45 JobListing + 45 Startup) — **works keyless with curl_cffi chrome131 from HK**; detail `GET /jobs/{id}-{slug}` → SSR HTML w/ full JD | 45-row anon feed / **5 PM-family**; search/filters server-side-ignored | none anonymously; search = client GraphQL `POST wellfound.com/graphql` → **CF 403 "Security Check"** from HK (GET+POST) | **ADD-AS-LAYER (feed only) + GHA-candidate (GraphQL search)** |
| **BuiltIn** (builtin.com + city boards) | partially via GJ? (unverified) — not by Adzuna/Jooble | Adzuna scan: 0 `builtin` domains | **walled from HK**: every path → CF "Just a moment…" 403 (cf-ray …HKG), incl. `api.builtin.com` | unmeasurable from HK | n/a | **GHA-candidate** (week-1 Azure probe) |
| **HN Who's Hiring** | n/a (thread source, not a board) | — | in-repo adapter `ingest/jobsearch/sources/hn_whos_hiring.py` **VERIFIED live end-to-end** | Oct 2026 thread (id 49922569): **266 top-level comments / 20 PM-family (7.5%) / 12 US-ish**; Sept 2026 = 392 comments | 2 API calls per fetch (discovery + tree) | **ADD-AS-LAYER (wire the existing adapter — it was "v1.5 deferred")** |
| **Otta** (otta.com) | NO (and low value: EU) | `otta.com` → 301 → `uk.welcometothejungle.com` ("formerly Otta") | = WTTJ Algolia (in-repo `wttj.py`, creds from `/api/env`) | "product manager": 14,371 hits, **4/50 US-office rows, 3 US+PM**; `facetFilters country_code:US` → 0 (wrong facet name) | 500 pages × 20 | **already-covered adapter; NOT a US-PM layer** (EU-heavy) |
| **startup.jobs** | unknown | CF 403 from HK on `/` and `/search` | walled | unmeasurable | n/a | **GHA-candidate** |
| **YC company directory** (ycombinator.com/companies) | NO | — | Algolia `YCCompany_production` w/ page-embedded secured key | **6,304 companies** / 500 pages; hit has `isHiring`, batch, locations, team_size, industry — **no job rows** | 500 pages × 20 | **census/ledger seed (L4), not a job layer** |
| **jobs.a16z.com** (a16z portfolio board) | NO | — | keyless 200; sitemap.xml = 710 URLs = **354 companies**; detail URLs embed greenhouse/ashby IDs | landing 26 jobs / 0 PM; databricks page 23 / 0 PM; clickup 16 / 0 PM | per-company pages | **marginal (low visible PM yield); sweep-candidate only** |
| antler.co | — | `antler.co/jobs` → `careers.antler.co/jobs` (Next.js shell, `initialState.companyDetails.jobs = []`, client-side fetch) | engine unidentified | 0 rows server-side | n/a | **skip** |
| Sequoia talent | — | `sequoiacap.com/talent/` → 404 | none found | n/a | n/a | **skip (no public portal)** |
| crunchboard.com / techcrunch.com/jobs | NO | `crunchboard.com` SSL cert mismatch; `www.` → CF 403 HK; `techcrunch.com/jobs` → 404 (dead) | walled/dead | n/a | n/a | **skip** |
| gun.io | NO | `gun.io/jobs/` 200 keyless | HTML | 0 PM (freelance eng gigs: "AI/ML backend engineer", "Senior React") | n/a | **skip (per directive)** |
| remoteok startup filter | n/a | already in role_sweep L2 (not re-probed per directive) | — | — | — | **already covered** |

**Aggregator-coverage evidence (the (a) checks):**
- Adzuna US, `what=product manager`, `sort_by=date`, `max_days_old=45`, 50/page × 2 pages
  (3 requests incl. sample): **total 157,239 matches**; 7/100 rows PM-titled
  (loose relevance, known); **zero** occurrences of workatastartup / wellfound /
  angel / builtin / otta / welcometothejungle / startup.jobs / ycombinator /
  antler / crunchboard / gun in `redirect_url` or company display-name.
  (Caveat: 100-row sample of 157K; but Adzuna redirect URLs are
  employer-ATS-shaped and the GJ via-histogram corroborates.)
- Jooble US POST (1 request): **49,862 matches**, 30 rows; links =
  `https://jooble.org/jdp/-NNNN` internal redirects, employers are
  enterprise ATS (Amazon, Infosys, Fitch…) — no startup-board domains.
- Google-Jobs (already measured in S36-impl): via-histogram =
  LinkedIn/Indeed/Monster/Zip — not the startup directories.

**Conclusion: the startup directories are a genuinely NEW layer — no
already-covered aggregator indexes them. The direct sources are the way
(the owner's "probably the best" instinct is confirmed).**

## 2. Per-source probe logs

### 2.1 YC Work at a Startup — the winner

**Recon.** `GET https://www.workatastartup.com/jobs` (curl_cffi
`impersonate=chrome131`) → 200, 81.7 KB HTML, cf-ray present (Cloudflare
fronted but **no challenge for this UA fingerprint from HK**). The app is
Rails + **Inertia.js** (react on `bookface-static.ycombinator.com/vite`
bundles): every SSR page embeds
`<div id="app" data-page="{JSON}">` with `component` / `props` / `url` /
`version`. Candidate REST endpoints `/api/*`, `/graphql` → 404 (21 B JSON
`{"error":"not found"}`); `/jobs.json` → 406.

**List page.** `GET /jobs/l/product-manager` → 200 (76.7 KB) →
`data-page` JSON:
- `component: "jobs/public/pages/JobsV2Page"`, `url: /jobs/l/product-manager`
- `props.jobs`: **25 rows**; `props.totalJobsCount`: **247** (the board's
  PM-role total); `roleLinks` = the 10 role paths
  (`/jobs/l/software-engineer`, …, `/jobs/l/product-manager`, …).
- Row shape (complete — this is a full fetcher contract):
  ```json
  {"id": 107562, "title": "Lead Product Manager, Integrations",
   "jobType": "Full-time", "location": "US / Remote (US)",
   "salary": "$140K - $207K", "companyName": "GiveCampus",
   "companySlug": "givecampus", "companyBatch": "S15",
   "companyOneLiner": "The fundraising platform for schools.",
   "companyLogoUrl": "https://bookface-images.s3…",
   "applyUrl": "https://account.ycombinator.com/authenticate?continue=…signup_job_id%3D107562…"}
  ```
- 21/25 PM-titled on page 1. US-heavy locations (`US / Remote (US)`,
  `San Francisco, CA, US`).

**Detail page.** `GET /jobs/107562` → 200 (108.8 KB) →
`component: "jobs/public/pages/JobDetailV2Page"`:
- `props.job`: `descriptionHtml` (**12,006 chars of real JD**),
  `salaryRange`, `equityRange`, `minExperience` ("6+ years"),
  `sponsorsVisa` ("US citizen/visa only" — a direct visa signal for the
  mission!), `jobType`, `location`, `skills`, `interviewProcessHtml`.
- `props.company`: `batch`, `industries`, `teamSize`, `description`,
  `founders`, `jobs` (other openings), `url` — the YC company profile.

**Pure-JSON protocol (no HTML parsing).** With headers
`X-Inertia: true`, `X-Inertia-Version: <version>`,
`Accept: application/json, text/plain, */*`, `Referer: <page URL>` and a
URL differing from the Referer (e.g. `?page=2` appended):
→ **200 `application/json`** Inertia page object (19.7 KB vs 76.7 KB HTML).
Referer-equal URL → 406. `?page=2/3/4` all return the **same 25 rows**
(page param ignored) — SSR list is a fixed recent-25 window.

**Algolia (the deep path — auth-walled).** `window.AlgoliaOpts` in the
page HTML = `{"app":"45BWZJ1SGC","key":"<base64 secured key>","…"}`. The
secured key decodes to parent search key + params
`analyticsTags=waas&restrictIndices=*_production&tagFilters=[["none"]]&validUntil=<+24h>`
(rotates per page load — WTTJ-style fresh-mint doctrine). Queried
`https://45bwzj1sgc-dsn.algolia.net/1/indexes/{name}/query`:
`Company_production` → **200** (company index, exists); `Job_production_v2`
→ **403 "Index not allowed with this API key"** — i.e. the jobs index
EXISTS but the anonymous key doesn't cover it (`*_production` wildcard
doesn't match the `_v2` suffix). The frontend's authenticated search uses
`GET /jobs_algolia_credential.json` → **401 Unauthorized** (login-walled).
**Anonymous deep pagination is not available; the 25-row recent window is
the anonymous contract.**

**Query search.** `GET /jobs?query=product+manager` → 30 rows but
`totalJobsCount` stays 2929 (the whole-board count; query param is a
client-side hint only — SSR ignores it).

### 2.2 ycombinator.com/jobs — richer rows, US city scoping

`GET https://www.ycombinator.com/jobs/role/product-manager` → 200
(253.9 KB) → `data-page` JSON, `component: "WaasJobListingsPage"`,
`props.jobPostings`: **34 rows**, 20 PM-titled, 23 US-ish locations.
Row shape = WaaS list row **plus** `createdAt`, `lastActive`, `visa`,
`minExperience`, `equityRange`, `hiringManager`, `prettyRole`, `type`.
(The role filter is the companies' self-tagged `role=product`, so
"Customer Success Manager - EMEA" rides along — title filtering still
required downstream, as with everything.)
Other pages (all Inertia, all keyless):
- `/jobs/role/product-manager/remote` → 9 rows (5 PM, 5 US-ish).
- `/jobs/location/{san-francisco,new-york,los-angeles,seattle,austin,
  chicago,india}` → 50 rows each (all-roles; SF page: 5 PM-titled of 50).
  `jobLocations`/`jobRoles` taxonomies are embedded in the props.
- `?page=2` → identical set (no pagination; fixed caps).
- `GET /jobs` (root, 396 KB) = landing page with role/location link
  directory; `window.AlgoliaOpts` = `{"indices_not_set":true}` here.

### 2.3 YC company directory (the startup census)

`GET https://www.ycombinator.com/companies` → 200 → embedded
`window.AlgoliaOpts` secured key
(`restrictIndices=YCCompany_production,YCCompany_By_Launch_Date_production&tagFilters=[["ycdc_public"…]]`).
Query `…/1/indexes/YCCompany_production/query` with it → **200,
nbHits=6,304, nbPages=500** (20/page). Hit shape: `id, name, slug,
former_names, all_locations, batch, launched_at, stage, status,
team_size, industry, subindustry, regions, tags, one_liner,
long_description, website, isHiring, small_logo_thumb_url, nonprofit, …`
— **no job rows** (jobs live on WaaS), but `isHiring` + locations make
this the closure-ledger/company-census seed for L4 onboarding.

### 2.4 Wellfound — keyless anonymous feed; search is CF-walled

- `GET https://wellfound.com/jobs` (curl_cffi chrome131) → **200**
  (241.9 KB) with `__NEXT_DATA__` (46.3 KB):
  `pageProps.apolloState.data` = 45 `JobListing:` + 45 `Startup:` +
  `ROOT_QUERY`. **5 PM-family titles of 45**. Row shape:
  ```json
  {"__typename":"JobListing","id":"4849721","slug":"director-digital-marketing",
   "title":"Director, Digital Marketing","compensation":"$155k – $205k",
   "locationNames":["United States"],"acceptedRemoteLocationNames":["United States"],
   "remote":true,"liveStartAt":"1792063850",
   "primaryRole":{"__typename":"Role","slug":"developer"},
   "startup":{"__ref":"Startup:9656102"}}
  ```
  (Startup entities carry name/slug/logo — the existing
  `wellfound.py::_build_job` already maps this exact shape.)
- URL params `?query= / ?role= / ?page= / ?jobLocations=` are all
  **ignored server-side** (same 45 rows, same apolloState).
- `GET /jobs/3547959-2-lead-product-manager` → **200** (88.5 KB) — job
  detail SSR HTML, full meta description ("Code for America is hiring a
  Lead Product Manager in San Francisco - Apply now…"), no
  `__NEXT_DATA__` (detail pages are the older SSR stack; JD extractable
  from HTML body).
- Search/filter = client-side GraphQL at `https://wellfound.com/graphql`
  (from the page's runtime config `GRAPHQL_URI`). **POST → 403
  "Security Check | Wellfound"** CF interstitial (also GET with
  `?query=`); curl_cffi chrome131 does NOT pass the POST challenge from
  HK.
- RSS: `/jobs.rss` 403, `/rss` + `/feeds` 404, `angel.co/jobs.rss` 403.
  `robots.txt` 200 (readable; disallows `?role=`, `?jobId=`, `?jobSlug=`,
  `/_jobs/`, `/embed/`…). `sitemap.xml` 403.
- **The in-repo `wellfound.py` adapter is STALE**: its role URL
  `/role/j/remote-{role}` now 404s (37838 B CF page). Its `/jobs`
  fallback still works (returns the same 45-job feed through
  `__NEXT_DATA__`, but via Playwright, which is no longer required for
  the plain feed — curl_cffi suffices). Playwright would remain the
  transport if the GraphQL search is ever pursued (CF challenge needs a
  real browser).
- `api.wellfound.com` / `/api/jobs` → 404.

### 2.5 HN Who's Hiring — adapter verified + current-month measurement

Ran the in-repo adapter end-to-end (`hn_whos_hiring.fetch("product
manager", num_results=500)`): **works** — 166 keyword-filtered rows
(the adapter's `keyword_match` is loose; downstream family grammar still
needed). Discovery call
`GET hn.algolia.com/api/v1/search_by_date?query=Who+is+hiring&tags=story&hitsPerPage=30`
found the monthly threads (Oct id **49922569**, Sept id 49522897, Aug id
49156683). `GET /api/v1/items/49922569` → tree with **266 top-level
children** (Oct 2026, as of Oct 15). Independent PM-family regex over
all 266: **20 PM-family rows (7.5%)**, 12/20 with US-ish geo tokens;
samples: Shepherd (Product Manager, SF/NY), Baton (PM, SF hybrid),
Komodo Health (Principal PM AI, $213k-$288k SF/NYC), SwingVision (Head
of Product, Berkeley), Checkly, Sourcegraph, Brain Corp. The directive's
alt path `search_by_date?tags=comment,story_<id>` → nbHits=393
(Algolia's comment index view — usable but the items tree is the
adapter's cleaner path). DESIGN-S36's "~15 PM/mo per R1" updated to 20
(my regex adds product-owner/PM-plural forms).

### 2.6 Otta / WTTJ, startup.jobs, BuiltIn, a16z, antler, sequoia, crunchboard, gun.io

- **otta.com** → 301 → `https://uk.welcometothejungle.com/` ("Welcome To
  The Jungle UK (formerly Otta)"). WTTJ creds flow (`/api/env`, curl_cffi
  chrome131 — CloudFront 403s plain requests) → app `CSEKHVMS53`, index
  `wttj_jobs_production_en`: "product manager" = **14,371 hits**; page 0
  (50): 33 PM-titled, but only **4 rows with US offices, 3 US+PM**
  (ZipRecruiter ×2, YipitData). `facetFilters=[["country_code:US"]]` → 0
  hits (facet name wrong; offices carry `country_code`). US yield is
  marginal → not a US-PM layer; the in-repo `wttj.py` adapter already
  covers EU if ever needed.
- **startup.jobs**: `/` and `/search?query=…` → CF "Just a moment…"
  403 (HKG). GHA-candidate.
- **builtin.com**: every path (`/jobs`, `/jobs/product-manager`,
  `builtinnyc.com`, `api.builtin.com`, `/api/jobs`) → CF "Just a
  moment…" 403 from HK with chrome131. Internal JSON API shape unknown
  (cannot be discovered from HK). GHA week-1 probe candidate per
  DESIGN-S36 §6 (same bucket as The Muse/Careerjet).
- **jobs.a16z.com**: keyless 200 from HK. Landing = 26 featured job
  links (0 PM). `sitemap.xml` = 710 URLs: `/company/{slug}` +
  `/jobs/{slug}` pairs = **354 portfolio companies** (box, databricks,
  mistral-ai, anduril, elevenlabs, fivetran, engflow, kalshi, opendoor,
  hippocratic-ai…). Company pages: databricks 23 own-job links (0 PM),
  clickup 16 (0 PM). Detail URL forms embed ATS IDs
  (`…/5266303007--electrical-engineer-maritime` = greenhouse id;
  `…/afd8c097-…--sales-engineer` = ashby uuid) — the board aggregates
  portfolio greenhouse/ashby boards. Visible PM yield ~0 on samples;
  full sweep = 354 requests (out of research scope). Verdict: marginal.
- **antler.co/jobs** → `careers.antler.co/jobs` 200 (312 KB Next.js
  shell): `initialState.companyDetails.jobs = []` — jobs render
  client-side; engine not identified. Skip.
- **sequoiacap.com/talent/** → 404. No public jobs portal found. Skip.
- **crunchboard.com**: direct GET → TLS error (cert subject mismatch);
  `www.crunchboard.com` → CF 403; `techcrunch.com/jobs/` → 404 (dead).
  Skip.
- **gun.io/jobs/**: 200 keyless; freelance eng gigs only (0 PM). Skip.
- **ZenRows credits**: no free status endpoint exists
  (`/v1/credits`, `/v1/status`, `/v1/usage` all 404) — credit semantics
  cannot be verified cheaply. Per directive: **no Zenrows spend**; treat
  credits as unknown. (Firecrawl untouched: 1,202 banked per S36-R1.)
- **remoteok startup filter**: already covered in role_sweep L2
  (remoteok source); not re-probed per directive.

## 3. Recommended integration plan

### 3.1 Layer ranking (new PM rows per weekly run, keyless, HK-runnable)

| Rank | Source | New PM rows/wk (measured basis) | JD? | Why |
|---|---|---|---|---|
| 1 | **WaaS + yc.com/jobs** (one "yc" layer) | ~60-100 unique PM rows (247 board-total; 25 WaaS role + 34 yc role + 9 yc remote + optional 7×50 city pages, deduped) | yes — `/jobs/{id}` detail: 12K-char JD, salary, **visa flag**, minExperience, company profile | biggest NEW startup-PM surface, fully keyless from HK, complete row shape |
| 2 | **HN Who's Hiring** (wire the existing adapter) | ~20 PM-family/mo (Oct 2026: 20/266) | comment body = JD-ish | 513-LOC adapter already in-repo + verified; 2 API calls; the design's deferred "v1.5" |
| 3 | **Wellfound anon feed** | ~5 PM/wk (45-row feed) + JD detail pages | yes (HTML detail) | keyless, HK-runnable via curl_cffi; startup-specific board; complements as a weekly freshness capture |
| — | GHA week-1 probes | unknown | — | builtin.com (city boards + PM category, CF-HK-walled), startup.jobs, wellfound GraphQL search (CF POST challenge) — from Azure-US |

### 3.2 The exact fetcher shape for the winner ("yc" layer)

```python
# transport: curl_cffi requests, impersonate="chrome131", timeout 25, 1.5s sleep
# fetch A — the PM role list (WaaS):
GET https://www.workatastartup.com/jobs/l/product-manager
  → regex '<div id="app" data-page="([^"]+)">' → html.unescape → json.loads
  → rows = page["props"]["jobs"]            # 25 rows
  → board_total = page["props"]["totalJobsCount"]   # 247 (envelope coverage stat)
# fetch B — richer rows + US scoping (yc.com):
GET https://www.ycombinator.com/jobs/role/product-manager           # 34 rows
GET https://www.ycombinator.com/jobs/role/product-manager/remote    # 9 rows
  → same data-page regex; rows = page["props"]["jobPostings"]
  → fields: id/title/companyName/location/salaryRange/equityRange/
    minExperience/visa/createdAt/lastActive/type/url/applyUrl
# fetch C (optional, US city scoping — all-roles, filter client-side):
GET https://www.ycombinator.com/jobs/location/{san-francisco,new-york,
    los-angeles,seattle,austin,chicago}     # 50 rows each
# fetch D (bounded JD enrichment, e.g. ≤50/wk for senior rows at unknown cos):
GET https://www.workatastartup.com/jobs/{id}
  → data-page → props.job.descriptionHtml (12K chars), sponsorsVisa,
    salaryRange, minExperience; props.company (batch/industries/teamSize)
# dedup key: (normalized title, companySlug/companyName, posted-day) —
#   WaaS id == yc.com id (same job ids across both hosts; overlap measured 6/50 vs SF page)
#   → single natural key: job id.
```
Notes for the implementer: (1) pagination does NOT exist anonymously —
`?page=` is ignored everywhere; the fixed windows (25/34/9/50) are the
per-run contract, query-replace cadence; deep pagination would need the
auth-walled Algolia `Job_production_v2` or `/jobs_algolia_credential.json`
(401) — out of scope. (2) The Inertia pure-JSON protocol
(`X-Inertia: true` + `X-Inertia-Version` + `Accept:
"application/json, text/plain, */*"` + Referer ≠ URL) halves payload
size if the HTML regex is ever a problem. (3) title-family filtering is
still required (the yc role page includes `role=product`-tagged
non-PM titles). (4) usgate: locations are explicit strings
("US / Remote (US)", "San Francisco, CA, US") + the `visa` field.

### 3.3 HN wiring (the deferred v1.5)

`scripts/role_sweep.py` L2 should add `fetch_hn()` calling
`jobsearch.sources.hn_whos_hiring.fetch(keywords="product manager",
num_results=500)` — already verified end-to-end; map rows with
`source="hn"`, `layer="l2"`. Expect ~20 PM-family/mo (Oct 2026
measured); usgate "remote"→us_status=remote doctrine per DESIGN-S36 §4.

### 3.4 Wellfound (feed-only layer)

curl_cffi chrome131 `GET wellfound.com/jobs` → `__NEXT_DATA__` →
`apolloState.data` JobListing/Startup entities → the existing
`wellfound.py::_build_job` shape (id/slug/title/compensation/
locationNames/remote/liveStartAt/startup-ref) — 45 rows, ~5 PM/wk.
Do NOT use the Playwright path for the feed (unnecessary now); do NOT
chase the GraphQL search from HK (CF-walled; GHA candidate). Fix-note
for the orchestrator: the adapter's `_ROLE_MAP`/`/role/j/remote-*` URLs
are dead (404) — if the adapter stays in the registry, its role-page
branch should be removed or re-pointed (RESEARCH-ONLY constraint
prevented me from touching it).

### 3.5 GHA week-1 probe list (Azure egress, free)

1. `builtin.com/jobs` + a PM category page + whatever internal JSON the
   frontend calls (CF lets HK-403s through from US usually; measure PM
   category yield + city board pagination).
2. `startup.jobs` search (CF 403 from HK).
3. `wellfound.com/graphql` POST (CF challenge behavior from US IP) —
   if it passes, the full PM search unlocks (the biggest startup board).
4. (already on DESIGN-S36 §6 list: The Muse + Careerjet — same trip.)

### 3.6 Non-recommendations (recorded to prevent re-probing)

- Otta/WTTJ for US PM: 3 US+PM rows per 50 — EU-heavy by design.
- a16z portfolio board: 354-company sweep for ~0 visible PM yield on
  samples — only revisit if a specific portfolio-PM gap is identified.
- antler (client-side shell), sequoia (no portal), crunchboard (dead-ish
  + CF), gun.io (freelance eng only) — closed verdicts.
- YC companies Algolia (6,304 cos): NOT a job layer; use as the
  closure-ledger/census seed (isHiring flag, companyKey join source)
  when L4 onboarding machinery wants a startup universe.
