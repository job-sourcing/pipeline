# S38-A — Engine Census Round 2 (role-keyed PM campaign)

> Probed live 2026-10-14/15 from the HK Alibaba rotating egress by the
> engine-census sub-agent. Method: one probe script per source under
> `/home/z/my-project/scripts/s38a_probe_*.py`, 1-3 requests per source,
> 1-2s sleeps, 20-30s timeouts. PM probe query = "product manager" +
> US scope unless noted. No git ops, no pipeline runs, no code modified.
> Complements DESIGN-S36 §1 (engines measured in R1: Adzuna/Jooble/
> Indeed/li/gj/WWR/HN/remoteok/jobicy/arbeitnow/remotive-dead).

## 0. Verdict table

| # | Engine | live-from-HK? | auth | PM yield measured | pagination | US-scope | JD text? | verdict |
|---|---|---|---|---|---|---|---|---|
| 1 | **Dice** | **YES** (200, server-rendered) | keyless | 30 rows/page; 28-30/30 US; page cap **41 pages ≈ 1,230 rows** ("product manager" US) | `?page=N` 1→~41, deeper pages clamp | yes (location param honored) | 500-char `summary` snippet + salary + `detailsPageUrl` | **ADD-NOW** |
| 2 | CareerBuilder | NO (403 DataDome "enable JS" challenge) | guest walled; partner API keyed | 0 | — | — | — | **walled** (DataDome; GHA-datacenter unlikely to pass) |
| 3 | ZipRecruiter | NO (403 Cloudflare "Just a moment") | partner API only | 0 | — | — | — | **walled/keywall** |
| 4 | Monster | NO (403 DataDome cmsg challenge) | guest walled | 0 | — | — | — | **walled** |
| 5 | SimplyHired | NO (403 Cloudflare) | — | 0 | — | — | — | **walled** |
| 6 | Glassdoor | NO (403 "Security \| Glassdoor") | — | 0 | — | — | — | **walled** (expected) |
| 7 | **The Muse** | NO (CloudFront 403 both API paths) | keyless public API | US-egress: `/api/public/jobs?category=Product Management&location=United States` → 200, **151,786 B page 1 / 167,639 B page 2** (~20 rows/page w/ full JD); empty by page 25; **400 at page 100** (API cap) | pages 1-2 verified full; ends ≤ ~page 10-24; hard cap 100 | yes (location param) | yes (page size ≈ 150 KB / 20 rows = full JD inline) | **GHA-candidate** |
| 8 | Lensa | NO (403 Cloudflare on SERP + api host) | — | 0 | — | — | — | **walled** |
| 9 | **Talent.com** | **YES** (200, server-rendered) | keyless | 20 rows/page (`JobCard_*` HTML + JSON-LD ItemList); 18/20 US | **none** — `?page=N` ignored (identical first card pages 1/2/30/100; JS-only pagination) | yes (18/20 rows "…, United States") | no in SERP (detail at `/view?id=`) | **ADD-NOW (thin closure-tier, 20 rows)** |
| 10 | LinkUp | homepage 200 ("Job Market Data \| LinkUp") | B2B paid data products | n/a | — | — | — | **keywall/paid — skip** |
| 11 | eFinancialCareers | NO ("System Maintenance" 194B on every path) | — | 0 | — | — | — | **dead-from-HK** (soft-block or outage; finance vertical; re-verify from GHA) |
| 12 | **Careerjet v4** | **YES** (200 with owned key, NO allowlist error) | owned key + Referer | `keywords='"product manager"'&location=United States` → **hits=6,165, pages=309**, 20 rows/page (page_size=100 requested → server caps at 20), 16/20 PM (date sort) or **20/20 PM (relevance sort)** | page 2 verified | yes (location=US accepted; `locations` per row) | short JD snippet (140-300 chars) | **ADD-NOW** |
| 13 | **findwork.dev** | **YES** (200 with owned key) | owned key | `search=product manager` → **count=1,666** (fuzzy full-text), 100 rows/page, ~10-15 PM titles/page → est **~170-250 PM rows** total | page 2/3 verified (`&page=N`) | weak — `location=United States` exact → only count=6; most rows `location=null` (remote) | **FULL JD inline** (800-16,000 chars) | **ADD-NOW (small keyed enrichment layer; full-JD differentiator)** |
| 14 | **USAJOBS** | NO (403 Akamai on data.+api. hosts) | owned key | US-egress keyed: 200, **793,997 B** `application/hr+json` (50 rows/page w/ full JD); nokey: 401/165B → **key VALID** | ResultsPerPage=50; page param exists (untested past p1 from here) | yes (LocationName=United States) | yes (794 KB / 50 rows ≈ 15.9 KB/row) | **GHA-candidate** (fetch direct from Azure-US runner) |
| 15 | JSearch | gateway reachable, key accepted | owned key | **404 `Endpoint '/search' does not exist`** on /search, /search-jobs, /v1/search | — | — | — | **dead** (endpoint surface removed; confirms earlier verdict) |
| 16 | GetWork | NO (405 "Human Verification") | — | 0 | — | — | — | **walled** |
| 17 | hiringcafe.com | NO (403 Cloudflare) | — | 0 | — | — | — | **walled** |
| 18 | **Himalayas** (bonus) | **YES** (200, public JSON API) | keyless | `/jobs/api` totalCount=**123,330**; **no text-query param** (client-side PM filter; ~1/20-1/50 rows are PM-titled) | 20 rows/page (limit=50→20), **offset pagination works deep** (offset 5000 verified) | soft: `locationFilter=United States` → 15/20 US rows | **FULL JD inline** (6,776-char sample) | **ADD-NOW (closure-tier, remote-only)** |
| 19 | BuiltIn | NO (403 Cloudflare) | — | 0 | — | — | — | **walled** |
| 20 | beBee / WhatJobs / JobServe | 404 pattern / 403 CF / 73B empty shell | — | 0 | — | — | — | **dead/skip** |

**Bottom line**: ADD-NOW = Dice (1,230 PM-US rows, keyless), Careerjet v4
(6,165 PM-US hits, owned key, quote-the-phrase REQUIRED), findwork.dev
(~170-250 PM rows w/ full JD, owned key), Talent.com (20 rows, thin),
Himalayas (closure, full-JD, no query param). GHA-CANDIDATE = The Muse
(public API alive from US egress; CF-blocked from HK), USAJOBS (key
valid; Akamai blocks HK). Everything else is Cloudflare/DataDome-walled
or dead.

## 1. Per-engine probe logs (evidence)

### 1.1 Dice — ADD-NOW (the round's biggest find)

1. Their old frontend API is DEAD for the known public key:
   `POST https://job-search-api.svc.dhigroupinc.com/v1/dhi/jobs/search`
   with `x-api-key: 1YMWWTT4Qq3mP01kMX6OWkfTMkvvEn5q7GbiYQCT` + body
   `{"query":"Product Manager","location":"United States","page":1,...}`
   → **HTTP 403 `{"message":"Missing Authentication Token"}`** (key
   rotated/retired). Their JS chunks carry no `dhigroupinc` hint either.
2. The SERP is **server-rendered RSC** — this is the integration path:
   `GET https://www.dice.com/jobs?q=product%20manager&location=United%20States`
   → 200, ~387 KB HTML containing `self.__next_f.push([1,"...jobList
   {\"data\":[{...}]..."]])`. Escaped flight JSON is parsed by locating
   `jobList...\"data\":[` and bracket-walking (`unicode_escape` then
   `json.loads`) — extractor spec in `/home/z/my-project/scripts/
   s38a_probe_dice4.py::extract_jobs`.
3. Row fields (20-field schema): `id, guid, detailsPageUrl
   (https://www.dice.com/job-detail/<uuid>), companyName,
   companyProfileId, clientBrandId, employerType, employmentType,
   jobLocation{city,state,country,region,displayName}, postedDate
   (ISO8601), modifiedDate, salary ("USD 115,200.00 - 172,800.00 per
   year"), summary (500-char JD snippet — exactly 500 chars, truncated),
   title, easyApply, isRemote, workFromHomeAvailability, workplaceTypes,
   score`.
4. Measurements: page1 30 rows / 28 US; page3 30/29; page20 30/30.
   page100 == page200 (identical first row+salaries → clamp);
   pageCount field in payload = 41 (and 59 for the split-view panel);
   pages 41/45/60 all identical → **cap = 41 pages ≈ 1,230 rows**.
5. Samples (p1): Product Manager @ Analytics Solutions (Orlando FL,
   Contract, posted 2026-10-14); Technical AI Product Manager @ Mind
   Ware Inc (Reston VA); AI Product Manager 2 @ Randstad Digital
   (Redmond WA); Senior Product Manager, Service Enablement & Operations
   @ The Coca-Cola Company (Atlanta GA); Sr. PM @ State Street
   Corporation (Boston MA).
6. Sitemap `https://www.dice.com/sitemap.xml` → 404 (no sitemap path).

### 1.2 CareerBuilder — walled

`GET https://www.careerbuilder.com/jobs?keywords=product+manager&location=United+States`
→ **403** + DataDome challenge page (`#cmsg` animation "Please enable JS
and disable any ad blocker"). Legacy RSS
`/rss/rss.aspx?query=...` → **404** (page survives without DataDome —
only the search path is challenged, but it's gone). Partner API
(api.careerbuilder.com) requires partner tokens we don't own. Verdict:
walled; DataDome typically blocks US datacenter IPs too, so GHA odds are
poor.

### 1.3 ZipRecruiter — walled

`GET https://www.ziprecruiter.com/jobs-search?search=Product+Manager&location=United+States`
→ **403 Cloudflare "Just a moment..."** (HK datacenter IP). Public jobs
API (jobs-api.ziprecruiter.com) is partnership-gated. Verdict: walled.

### 1.4 Monster — walled

`GET https://www.monster.com/jobs/search?q=product+manager&where=United+States`
→ **403** + DataDome `cmsg` challenge (same pattern as CareerBuilder).
Verdict: walled.

### 1.5 SimplyHired — walled

`GET https://www.simplyhired.com/search?q=product+manager&l=United+States`
→ **403 Cloudflare "Just a moment..."**. (Indeed/Recruit sibling —
same protection class as Indeed guest HTML.) Verdict: walled.

### 1.6 Glassdoor — walled (as expected)

`GET https://www.glassdoor.com/Job/united-states-product-manager-jobs-SRCH_IL.0,13_IN1_KO14,28.htm`
→ **403 "Security | Glassdoor"** WAF page. Consistent with the repo's
existing Glassdoor-dead verdict. No further probing.

### 1.7 The Muse — GHA-candidate (public API ALIVE from US egress)

- Direct from HK (browser headers + Referer + Origin):
  `GET https://www.themuse.com/api/public/jobs?page=1&location=United%20States`
  AND `https://www.themuse.com/developers/api/v1/jobs?...` → both
  **403 CloudFront** ("Request blocked" — geo-block on HK IPs, matches
  S36-R1).
- Via the owned Netlify US-egress transport (scrape leg works — see
  §3 infra note): **`/api/public/jobs?page=1&location=United States` →
  target status 200, size 145,619 B, `application/json; charset=UTF-8`**
  (a full ~20-row page with full JDs by size). The docs path
  `/developers/api/v1/jobs?...` → 404/10,197 B HTML (old docs URL dead).
- **Category slug correction**: the task brief's example
  `category=Product+Project+Management` returns 200/**128 B**
  (empty-error body). The real slug is **`category=Product Management`**:
  `?category=Product%20Management&page=1&location=United%20States` →
  200, **151,786 B**; page 2 → 200, **167,639 B**; page 25/50/51 →
  200/**~130 B** (data ends); page 100/101 → **400/50 B** (API page
  cap = 100). So US PM category yield ≈ 40-160 rows across ≤ ~8 pages.
- The page-1 location-only (no category) response is also 145 KB →
  location filter alone yields a full page.
- Could not read row content from this session (Netlify blob-read leg
  401s — §3); sizes/status are from the scrape-leg metadata.

### 1.8 Lensa — walled

`GET https://lensa.com/search?q=product%20manager&l=United%20States` →
**403 Cloudflare "Just a moment..."**; `GET https://api.lensa.com/v1/jobs?...`
→ same Cloudflare 403. Verdict: walled.

### 1.9 Talent.com — ADD-NOW (thin)

- `GET https://www.talent.com/jobs?k=product+manager&l=United+States` →
  **200, ~678 KB server-rendered** SERP (title "product manager Jobs in
  United States | Hiring Now | Talent.com"). Cards:
  `<h2 class="JobCard_title__X32Qk">`, `JobCard_company__NmRol`,
  `JobCard_location__nmTtw`; 20 cards/page; **JSON-LD `ItemList`** with
  `https://www.talent.com/view?id=<snowflake>` URLs is also embedded.
- Samples: Product Manager - Product Manager @ Apex Systems (Orlando,
  FL, United States); Product Manager @ Super Micro Computer (San Jose,
  CA); Product Manager / Sr. PM @ Bosch Group (Oakbrook Terrace,
  Illinois); PM/Product Owner @ Mindlance (Raleigh, NC); "US Government
  Jobs - Other Agencies" rows present.
- US-scope: 18/20 rows carry "United States" on every measured page.
- **Pagination: NOT reachable keyless** — `?page=2/30/100` all return
  the identical first card (param ignored; pagination is JS/routing
  via `/jobs/k-...-l-...` SEO URLs, no `rel=next` in HTML). Budget as a
  20-row closure source. Internal API probe `/api/search?...` → 404.

### 1.10 LinkUp — keywall/paid, skip

Homepage 200 ("Job Market Data | LinkUp") — they are a B2B job-market-
data vendor; their API is a paid product with no public job-search
surface. Skip (as briefed).

### 1.11 eFinancialCareers — dead-from-HK

`GET https://www.efinancialcareers.com/jobs?search=product+manager&location=United+States`,
`/search?q=product%20manager`, `jobs.efinancialcareers.com/jobs?q=...`,
and `/rss/jobs.xml` → all **200 but a 194-byte "Scheduled Maintenance"
page**. Soft-block (or genuine outage). Finance vertical anyway; low
priority. Re-verify from GHA if ever needed.

### 1.12 Careerjet v4 — ADD-NOW (owned key, HK-live, quote-the-phrase)

- Endpoint (mirrors `ingest/jobsearch/sources/careerjet.py`):
  `GET https://search.api.careerjet.net/v4/query?keywords=<kw>&
  location=United%20States&locale_code=en_US&page_size=99&page=1&sort=...
  &user_ip=127.0.0.1&user_agent=<ua>` with headers
  `Authorization: Basic base64(<key>:)` + **`Referer: <CAREERJET_REFERER>`**
  (owned key `4a15...aab5`, referer
  `https://transcendent-cheesecake-03f934.netlify.app/find-jobs/`).
- **No IP-allowlist error from the rotating HK egress** — the Referer
  authorizes (matches the adapter's documented contract). The account's
  allowlist automation is NOT needed for the v4-with-Referer path.
- **CRITICAL query note: the keywords MUST be a quoted phrase.**
  `keywords=product+manager` (unquoted) → 20 rows of mostly NON-PM
  jobs (Floor Manager @ Jetro/Restaurant Depot, QC Inspector @
  Hoerbiger, Licensed Optician @ BJ's…) — the unquoted multi-word query
  degrades to noise. `keywords='"product manager"'` → clean PM rows.
- Measured with quoted phrase, location=United States, sort=date:
  **`type:JOBS`, `hits:6165`, `pages:309`, 20 rows/page** (page_size=99
  requested — the server caps at 20/page). Relevance sort: **20/20
  PM-titled**; date sort: 16/20.
- Row fields: `title, company, locations, date (RFC2822), description
  (140-300 char snippet), url, site, salary_min/max/type/currency`.
  Full JD is on the `url` landing page, not inline.
- Samples: Principal Product Manager - Technical, External Services,
  AWS Billing @ Amazon; Product Manager, Semi-Custom @ Advanced Micro
  Devices; Crypto Product Manager - Executive Director @ Morgan
  Stanley; Product Manager - Technical II, Amazon Leo Government @ KGS
  LLC; Sr. PMT-ES, Amazon Bedrock @ Amazon.
- Page 2 verified (20 rows). Pagination to 309 pages nominally; the
  repo adapter's 3-page politeness cap stands.
- v3 legacy endpoint `https://public.api.careerjet.net/p/3/search?...
  &affid=<key>` → **connection refused** from here (dead/blocked).

### 1.13 findwork.dev — ADD-NOW (small keyed layer, full JD inline)

- `GET https://findwork.dev/api/jobs/?search=product+manager` with
  `Authorization: Token <key>` (`a916...cba6`) → 200:
  **`count=1666`** (fuzzy full-text match), 100 rows/page, `next=true`.
  `&page=2/3` verified (page 3: 100 rows, 15 PM-titled).
- Row fields: `id, role, company_name, company_num_employees,
  employment_type, location, remote, logo, url, text (FULL JD —
  800-16,000 chars measured), date_posted, keywords, source, apply_url`
  (role/company/location/remote/text…).
- **Param findings**: `search` is the productive param (the `.env`
  comment's `query=` style still returns 200 but count=20 for the same
  words — different, weaker semantics). `location=United States` (exact
  string) → count=6 only (the filter matches the raw location field;
  remote rows carry `location=null`). `country=US` → ignored (same
  count=1666). So US-scoping must be client-side (`location` startsWith
  US-state list + `remote` handling) — or use `remote=true` (count=1289)
  and filter.
- PM precision: 10-15 PM-titled rows per 100 (page 1: 10, page 3: 15)
  → est **~170-250 real PM rows** across the 17 pages. Samples:
  Principal Product Manager, NVIDIA Trust Services – DGX Cloud @
  NVIDIA; Lead Product Manager @ Lattice; Principal Product Manager,
  Savings @ Oportun; Agile Product Manager @ Toptal.
- Quota semantics still unknown (R1 caveat stands); keep it out of
  heavy daily rotation until a usage response header is observed.

### 1.14 USAJOBS — GHA-candidate (key VALID, Akamai blocks HK)

- Direct from HK: `GET https://data.usajobs.gov/api/search?Keyword=
  Product+Manager&LocationName=United+States&ResultsPerPage=50` with
  `Authorization-Key: <key>` (`HN6C…618=`) + `User-Agent:
  redacted@priv.email` → **403 Akamai "Access Denied"** (both
  `data.usajobs.gov` and `api.usajobs.gov` — re-confirmed, no
  browser-header bypass).
- Via Netlify US-egress transport (headers forwarded verbatim):
  - keyed → **target 200, size 793,997 B, `application/hr+json`**
    (a full 50-row page ≈ 15.9 KB/row → full JD inline, consistent with
    the API's UserArea.Details.JobSummary blocks);
  - **no key → 401, 165 B** (`Access Denied: user does not have
    access`).
  → The **owned key + registered User-Agent are VALID** (the 401 in my
  first netlify attempt was the Netlify BLOB store's own 401, not
  USAJOBS — see §3).
- Verdict: GHA-candidate — the prod lane should call it **directly from
  the Azure-US runner** (no proxy needed; Akamai only blocks the HK
  egress). Federal-sector PM inventory; expect modest PM volume vs
  commercial boards but high JD quality.

### 1.15 JSearch — dead (surface removed)

`GET https://jsearch.p.rapidapi.com/search?query=product%20manager%
20united%20states&num_pages=1` (key `880c…79bd`) → **404
`{"message":"Endpoint '/search' does not exist"}`**; also 404 for
`/search-jobs`, `/v1/search`. The RapidAPI gateway recognizes the key
(a bad key would 401/403) but the classic endpoint set is gone.
Confirms the earlier "dead" verdict — do not schedule.

### 1.16 GetWork — walled

`GET https://www.getwork.com/jobs?k=product+manager&l=United+States` →
**405 "Human Verification"** page. Walled.

### 1.17 hiringcafe.com — walled

`GET https://www.hiringcafe.com/jobs?title=Product%20Manager&location=United%20States`
→ **403 Cloudflare "Just a moment..."**. Walled.

### 1.18 Himalayas (bonus, not in the brief's list) — ADD-NOW closure-tier

- `GET https://himalayas.app/jobs/api?limit=50&offset=0` → 200 keyless:
  `{"jobs":[…20…],"totalCount":123330,"limit":20?,"offset":0,
  "nextCursor":…,"updatedAt":…}`. **20 rows/page** (limit=50 honored as
  20), **offset pagination works deep** (offset=5000 verified, 20 rows).
- Row fields: `guid, title, companyName, companySlug, categories,
  parentCategories, description (FULL JD, 6,776-char sample), excerpt,
  applicationLink, employmentType, seniority, minSalary/maxSalary/
  currency/salaryPeriod, pubDate, expiryDate, locationRestrictions
  (["United States"]), timezoneRestrictions, companyLogo`.
- **No text-query param** in the public API → PM filter is client-side
  (PM density: 0/20 page 1, 1/20 at offset 5000 — roughly 5%).
  `locationFilter=United%20States` is a SOFT filter (15/20 US rows).
  Remote-only source. Verdict: closure-tier like arbeitnow; enumerate
  the daily delta (first N pages by pubDate) and filter client-side.
- Sample: Technical Project Manager (Public Sector) @ Akamai
  Technologies (Canada); Senior Technical Product Manager,
  Infrastructure Resilience (US, found at offset 5000).

### 1.19 BuiltIn / beBee / WhatJobs / JobServe — walled/dead

- builtin.com/jobs?search=… → **403 Cloudflare**.
- bebee.com/l/jobs?q=… → 404 (their URL grammar differs; not chased).
- whatjobs.com/jobs/product-manager/United-States → **403 Cloudflare**.
- jobserve.com/us/en/Job-Search/product-manager/ → 200 but **73-byte
  empty shell** (JS-only).

## 2. Top-line ranking for the orchestrator (PM campaign)

1. **Dice — add-now, highest new keyless yield**: ~1,230 PM-US rows
   reachable per sweep window (41 pages × 30), salary + 500-char
   summary + clean JSON via HTML flight-payload. This is the only
   major commercial US board that is keyless + HK-live + deep.
2. **Careerjet v4 — add-now** (already has an adapter; add the ROLE
   campaign mode with `keywords='"<phrase>"'` + `sort=relevance` +
   location=United States): 6,165 PM-US hits, 20/page, snippet JD.
   Confirm the 3-page politeness cap is raised or kept per design.
3. **findwork.dev — add-now as keyed enrichment**: full JD inline for
   ~170-250 PM rows; client-side US/PM filtering; watch quota.
4. **USAJOBS — GHA-candidate**: fetch direct from the Azure-US runner
   with the owned key (verified valid); 50 rows/page w/ full JD.
5. **The Muse — GHA-candidate**: `/api/public/jobs?category=Product
   Management&page=N&location=United States`, ~20 rows/page full JD,
   data ends ~page ≤ 24, hard cap page 100, keyless.
6. **Talent.com / Himalayas — closure-tier adds**: 20 rows/query
   (Talent, US-clean) and full-JD remote delta (Himalayas).
7. Everything else measured this round is Cloudflare/DataDome-walled
   (Zip/Monster/SimplyHired/CB/Lensa/BuiltIn/WhatJobs/hiringcafe/
   GetWork), geo-blocked (Glassdoor), or dead (JSearch, eFC-from-HK,
   LinkUp-surface).

## 3. Infra findings (transports) — for the orchestrator

- **Netlify US-egress transport is HALF-broken from this container**:
  `POST {NETLIFY_SCRAPER_URL}/api/scrape` works (returns per-job
  `status/size/content_type/blob_key/elapsed_ms` — this is how Muse +
  USAJOBS were liveness-verified), but the **blob-read leg 401s for
  every URL form** tried (`api.netlify.com/api/v1/blobs/<site-id>/
  site:scraper-results/<key>`, encoded-slash variant, sites-style
  variant, bearer/no-auth/Netlify-API-Token header variants) with
  `{"code":401,"message":"Access Denied: user does not have access"}`.
  The current `NETLIFY_SCRAPER_TOKEN` (nfp_…87, last-4) appears to
  have lost blob-scope (or the blob API auth changed). Consequence:
  any adapter that relies on `netlify_fetch_json` for JSON targets
  (e.g. the USAJobs adapter) will fail in its current form from HK;
  the GHA lane should prefer DIRECT fetches from the Azure-US runner
  for US-geo-blocked sources, or the token needs a scope fix/rotation
  (owner action).
- **Supabase proxy is DEAD**: `pxrpbzmnwtxqpvqgqdqt.supabase.co` is
  NXDOMAIN from the local resolver AND from 8.8.8.8 / 1.1.1.1 — the
  free-tier function project is paused/deleted. `SUPABASE_PROXY_URL`
  in `.env` is unusable as-is.
- **ZenRows**: not spent (credits exhausted per `.env` note; brief
  says skip if uncertain — skipped).
- **Firecrawl**: not spent (explicitly out of scope this round).
- DNS note: `api.netlify.com` resolves fine; only the supabase host
  is NXDOMAIN (so it is a project-side issue, not sandbox DNS).
- r.jina.ai as a free US-egress reader: blocked from this IP
  ("bad IP reputation" 401 for anonymous queries) — not a fallback.

## 4. Probe script inventory (all under /home/z/my-project/scripts/)

| script | covered |
|---|---|
| s38a_probe_dice.py / dice2 / dice3 / dice4 / dice5 | Dice API 403, JS-bundle key hunt, HTML row extraction, pagination cap |
| s38a_probe_careerbuilder.py | CB guest + RSS |
| s38a_probe_ziprecruiter.py / monster / simplyhired / glassdoor_muse | guest walls + Muse direct |
| s38a_probe_muse2.py | Muse 403 body + netlify transport |
| s38a_probe_lensa.py / talent.py / talent2.py | Lensa wall; Talent rows + pagination |
| s38a_probe_linkup_efc.py | LinkUp + eFC |
| s38a_probe_getwork_hiringcafe.py | GetWork + HiringCafe |
| s38a_probe_careerjet.py / 2 / 3 | v4 owned-key yield + param experiments |
| s38a_probe_findwork.py | findwork yield + params |
| s38a_probe_usajobs.py / usajobs_muse_direct.py | USAJOBS direct + netlify + api host |
| s38a_probe_jsearch.py | JSearch re-probe |
| s38a_probe_builtin_jobserve.py / bebee_whatjobs.py / himalayas.py | bonus engines |

(Probe scripts are throwaway evidence; none touch repo code. The
extractor spec for Dice lives in s38a_probe_dice4.py::extract_jobs —
copy into the future fetcher.)
