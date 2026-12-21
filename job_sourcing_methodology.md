# Job Sourcing — Ground-Truth Methodology

**A consolidated strategy for exhaustive job-market capture (US + Remote + Global-remote-eligible)**

Version 1.0 — Aug 2026 — Personal-first, SaaS-pivot-aware

---

## 0. About this document

This is a **methodology document, not a build spec**. It answers four questions, in this order:

1. **WHERE** are the jobs? — exhaustive source map across six tiers
2. **HOW** do we get them? — per-source method selection (free API, paid API, ATS-direct, raw scraping, browser automation, proxy rotation)
3. **HOW MUCH** can we get before failure? — per-source ceilings, per-IP thresholds, per-fingerprint thresholds
4. **WHAT STRATEGY** combines these so the collection doesn't fail — or, where it will, so we know exactly how much each source yields before it does

The document is a synthesis of three independent research tracks the user has been running in parallel, plus hands-on empirical validation performed in the same session that produced this document:

- **T1** = `strbtwc/ai-job-search-experiments` — top-down e2e job-search-journey research
- **T2** = `strbtwc/career-ops-research` — production-grade AI job-automation kit (~75 ATS-direct providers)
- **T3** = `strbtwc/job-sourcing-research` — raw scraping, stealth, proxy, ceiling research

> **CONSOLIDATION 2026-08-27**: T1's week-1 job-sourcing implementation (the `jobsearch`
> Python package: 19 source adapters, 435 tests, LLM scoring seam, signup automation) now
> lives in THIS repo under `ingest/`. `ai-job-search-experiments` remains as the frozen
> e2e research archive for the wider journey (resume/interview/networking/offer facets).
> Full cross-walk: [`CONSOLIDATION.md`](CONSOLIDATION.md). This repo is now the single
> go-forward home for the job-sourcing stream.

All empirical re-validation was performed on 2026-08-26 from a Hong Kong IP (AS45102 Alibaba) using `curl-cffi` (Chrome131 impersonation), ZenRows (`0e43f2d6…`), and the user's Supabase edge proxy. Original probe results are preserved under `validation_results/` for review.

---

## 1. Executive Summary (TL;DR)

### 1.1 The four answers, in one paragraph each

**WHERE.** The job market is fragmented across six tiers — free no-auth public APIs, free-with-registration APIs, self-serve paid aggregators, enterprise marketplaces, scraping-as-a-service, and defunct sources. No single source, and no single aggregator, holds a complete picture. The closest thing to a "complete snapshot" is a *layered hybrid* that pulls simultaneously from: (a) free ATS-direct APIs (Greenhouse, Lever, Ashby, SmartRecruiters — these return *all* jobs in one call per company-tenant), (b) free aggregator endpoints (Remotive, Jobicy, RemoteOK, WWR, arbeitnow, TheMuse), (c) LinkedIn's guest API (no auth, no proxy, ~500 jobs per query), (d) one or two paid scraping services (ZenRows for ZipRecruiter/Glassdoor, Apify for Indeed), and (e) optionally a licensed aggregator (TheirStack, Techmap, Coresignal) when personal scale grows to startup scale. Aggregators are *not* licensed data resellers — they scrape the same public ATS APIs you can call directly for free. The thing you pay them for is dedup, normalization, coverage breadth, and freshness SLA. At personal scale, none of those four justify the bill.

**HOW.** Each source gets its own method. There is no "one stealth stack." The five hardened sites need *four different* bypass strategies, applied one each: LinkedIn = guest API endpoint with `curl-cffi` Chrome131 impersonation (free, no proxy, no captcha); ZipRecruiter + Glassdoor = ZenRows with `js_render=true` + `premium_proxy=true` + `proxy_country=us` + `wait=4000` ($19–49/mo, 25 credits/req); Indeed = Apify `curious_coder/indeed-scraper` ($0.25–$1/1k results, 90–95% success — ZenRows is *inconsistent* on Indeed: T3 measured 3/3 timeouts, the live re-validation in this session got 200 OK with content; re-validation with the current ZenRows API is required because T3's script is broken by a ZenRows API change); Workday = plain `requests.post` to the CXS JSON API *after* per-tenant `Job_Posting_Site_ID` discovery (4 strategies documented in §5). The biggest mistake is trying one stealth tool across all five. For everything else (ATS-direct public APIs, free aggregators), plain HTTP with a browser User-Agent is sufficient — no ZenRows, no proxy, no captcha, sub-second response.

**HOW MUCH.** Concrete ceilings, not vibes. LinkedIn Guest API: ~500 jobs per `(keywords, location)` query (empirically: 189 jobs across 21 pages, then empty at `start=525`); soft-block at ~1–2k requests/IP/24h before 429 + authwall rechallenge. Greenhouse/Lever/Ashby: return *all* current jobs in one call (no pagination needed — `per_page`/`limit` is honored but `page`/`offset` doesn't change the response); Ashby responses can be 1–12 MB. SmartRecruiters: true pagination, `limit=100`, `offset` increments, `totalFound` field. Adzuna: 1,000 calls/month free. Jooble: 500 requests *lifetime* per key (useless for any real product). Careerjet: ~1,100 results/search hard cap. Indeed: blocks on the 2nd request from a datacenter IP. Glassdoor: "Humans Only" hard wall after 3–5 requests with `undetected-chromedriver`. ZipRecruiter: ~50 requests/datacenter-IP/hour before hard block. ZenRows: 5/5 success on ZipRecruiter @ 9.48s avg, 0 CF challenges in 5 sequential requests, 25 credits/request = ~$0.0004/job at B1. Supabase edge proxy: 60 req/min hard cap, real per-region IP rotation (5/5 unique IPs per region × 5 regions confirmed) — but AWS AS16509 IPs are *flagged* by Cloudflare/Akamai/Indeed, so it does *not* bypass those WAFs. `cf_clearance` cookie: 15 min – 24 hr per session, bound to the (IP, User-Agent, TLS-fingerprint) triple.

**WHAT STRATEGY.** A hybrid, trust-scored, layered posture. Five layers, each with its own cadence: Layer 1 (always-on free) — ATS-direct APIs + LinkedIn Guest API + 5 no-key aggregators + Jobtechdev, daily poll; Layer 2 (free with key) — Adzuna + USAJobs + findwork.dev + Reed + Careerjet + JSearch (skip Jooble), daily; Layer 3 (paid scraping-as-a-service) — ZenRows for ZipRecruiter+Glassdoor, Apify for Indeed, weekly; Layer 4 (paid aggregator) — TheirStack $49–$240/mo, only when personal scale grows to startup scale, weekly; Layer 5 (partner program) — Ashby Dedicated Partner Job Feed, the *only* ATS in the market that offers a unified feed of all opted-in customers' postings in one JSON/XML schema, hourly push, 2–4 weeks to provision (email `integrations@ashbyhq.com`). Per-source + per-job trust scoring: adopt T2's 4-rule per-JOB validator verbatim (invalid_url −50, missing_apply_url −40, suspicious_domain −25, company_domain_mismatch −15) and add a new per-SOURCE trust score (completeness / latency / stability / ToS-clarity). Adopt T2's operational primitives wholesale: DNS-pacing at 400 lookups/min, in-flight DNS coalescing, Retry-After honoring with `maxDelayMs*4` clamp, per-provider `max_pages` safety caps, per-portal liveness checks, fuzzy repost detection (90-day window), cross-ATS fingerprint dedup. What *never* to do: SeleniumBase UC Mode for Cloudflare (doesn't work — static custom block pages, not interactive Turnstile); personal VPN for CF bypass (datacenter IPs flagged); building your own Indeed scraper (Apify is cheaper than engineering time); TheirStack/Coresignal at personal scale (free ATS APIs cover 80% of needs).

### 1.2 The headline finding

**The user's prior hypothesis — "Track 1's job-sourcing work is mostly a subset of Track 2" — is REFUTED.**

T2 (career-ops) only scrapes ATS-direct portals. T1 (ai-job-search-experiments) explicitly documents in its own `FINDINGS.md`: *"What to add that career-ops doesn't have: … Real job board API integration (career-ops only scrapes portals)."* T1 is the authoritative map of the aggregator/API tier that T2 lacks; T2 is the authoritative map of ATS-direct portal scrapers; T3 is the authoritative map of anti-bot/proxy/stealth technique. The three are *complementary*, not subset-superset. Ignore none of them.

### 1.3 The cost-tier stack at a glance

| Tier | Cost | Coverage | What's added vs. the tier below |
|---|---|---|---|
| $0/mo free DIY | $0 | ~50–100k jobs/day, tech-heavy | LinkedIn Guest + 4 ATS-direct + 5 no-key aggregators + Jobtechdev |
| $0–10/mo + Apify | $0–10 | + Indeed (90–95% via Apify) | Indeed (`curious_coder/indeed-scraper`, $0.25–1/1k) |
| $19–49/mo + ZenRows | $19–49 | + ZipRecruiter + Glassdoor | ~54k jobs/mo from these two boards alone |
| $50–150/mo production | $50–150 | + TheirStack broad coverage | ~500k–1M jobs/mo with multi-source redundancy |
| $500+/mo enterprise | $500+ | + Bright Data Web Unlocker | ~1M–5M jobs/mo with strongest legal posture |

---

## 2. The 3-Track Landscape

### 2.1 What each repo contributes

**T1 — `ai-job-search-experiments`** is the aggregator/API tier authority. It has run live probes of 5 no-key aggregators (Remotive, Arbeitnow, TheMuse, RemoteOK, Jobicy) with their quirks documented — e.g., Arbeitnow requires iterating all 176 jobs in cache not just the first 40; RemoteOK's endpoint is `/api` not `/api/remote-jobs`; Jobicy rejects the `term` param with a 400; TheMuse has no API-side keyword filter; Himalayas deprecated REST to MCP. T1 independently confirmed (twice, in Exp 09 + Exp 12) that LinkedIn's Guest API is *alive and defense-free* as of Aug 2026 — a precious finding because many other sources (and likely T3's first-pass docs) wrongly assumed it was dead. T1 also recommends `python-jobspy` (PyPI) as a single-call wrapper for the "big board" tier (LinkedIn + Indeed + Glassdoor + Google + ZipRecruiter) and verified rate limits: Adzuna 25/min 250/day 1k/wk 2.5k/mo; JSearch 200/mo free, $25/mo PRO 10k+overage; Affinda 50 JD parses/mo; Hunter.io 50 emails/mo; Apollo 50 contacts/mo + 100 API credits. T1 also discovered that `karkir0003/levels-fyi-mcp` hits the FREE unauthenticated Levels.fyi search endpoint, bypassing the $2k–4k/mo paid API.

**T2 — `career-ops-research`** is the ATS-direct portal-scraping authority. It ships ~75 zero-auth provider implementations covering Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Personio, Jobvite, Workday, iCIMS, BambooHR, Recruitee, Teamtailor, Comeet, Breezy, Pinpoint, Ashby, Eightfold, Phenom, Radancy, Softgarden, BeeSite, Avature, Jibeapply, Join, Consider,rippling, Gem, Cornerstone, SAP SuccessFactors, Oracle Taleo/Recruiting Cloud (via `oraclecloud`), plus geo-specific: Arbeitsagentur (DE), VDAB (BE), NoFluffJobs+JustJoin+SolidJobs (PL), Deutsche Bahn+Rheinmetall+HK+TKMS+Beesite+Softgarden (DE), WTTJ+Manfred (EU), Yourator (TW), Senjob (SN), JobStreet+Glints (SEA), Alibaba+Tencent+Meituan (CN), Joinup (CH), plus aggregators: RemoteOK, WWR, Remotive, Himalayas, Jobicy, Arbeitnow, TheMuse, TheHub, LandingJobs, Larajobs, CryptocurrencyJobs, EchoJobs, Flowxtra, Remotli, Nodesk, HigherEdJobs, 4dayweek, Getro (VC portfolios), A16z Speedrun Talent, Agentic-Jobs, plus company-direct: Amazon, IBM, Dassault, OracleCloud, plus the HackerNews Who's Hiring thread. T2's design stance is **zero-token, zero-auth, local-first, flag-don't-drop**: every provider hits a public endpoint; auth-gated sources (LinkedIn, Wellfound, Indeed, Glassdoor) are explicitly OUT of T2's scope and live in the `plugins/` layer, OFF by default.

**T3 — `job-sourcing-research`** is the stealth-technique and per-source-ceiling authority. It contains two full research passes (first-pass = startup framing, second-pass = personal-scale $0–$50/mo) plus four deep-dive summaries and a consolidated `.agents/SKILL.md` (700 lines) that is the single source of truth. T3 has empirically tested: ZenRows on ZipRecruiter (5/5 success @ 9.48s avg, 0 CF challenges in 5 sequential requests, 25 credits/req); ZenRows on Glassdoor (200 OK, 977 KB, 30 jobs via JSON-LD ItemList); ZenRows on Indeed (3/3 timeouts — though the live re-validation in this session got 200 OK with content, suggesting either ZenRows improved or T3's script was the broken one — confirmed: T3's `zenrows_test.py` IS broken by a ZenRows API change that dropped `block_resources=false`); Supabase edge proxy on LinkedIn guest (200 OK, 31 KB, 0.94s, faster than direct curl-cffi due to edge caching); Supabase edge proxy on Indeed/Glassdoor/ZipRecruiter (403 — AWS IPs ASN-flagged by Cloudflare); SeleniumBase UC Mode on Indeed/Glassdoor/ZipRecruiter (does NOT bypass — static custom block pages, not interactive Turnstile); cf_clearance cookie reuse pattern (15 min – 24 hr per session, bound to IP+UA+TLS-fp triple); Workday CXS endpoint (HTTP 405 on all 5 probed tenants with bare curl — requires per-tenant `Job_Posting_Site_ID` discovery).

### 2.2 The overlap matrix

| Dimension | T1 covers | T2 covers | T3 covers |
|---|---|---|---|
| **Sources — aggregator APIs (free, no-auth)** | ✅ authoritative (Remotive, Arbeitnow, TheMuse, RemoteOK, Jobicy + quirks) | ⚠️ partial (has provider files but no per-endpoint quirks documented) | ⚠️ partial (probed but not enumerated with quirks) |
| **Sources — ATS-direct public APIs (no-auth)** | ⚠️ partial (10_career_ops_deep audits T2's ~95 providers) | ✅ authoritative (~75 providers, production code, tests) | ⚠️ partial (probed 5 tenants) |
| **Sources — paid aggregators (TheirStack/Techmap/Coresignal)** | ⚠️ partial (mentioned in salary/company-intel gaps) | ❌ none | ✅ authoritative (pricing, coverage, verdict per source) |
| **Sources — scraping-as-a-service (ZenRows/Apify/Bright Data)** | ⚠️ literature only (no hands-on) | ⚠️ partial (Apify plugin exists) | ✅ authoritative (hands-on ZenRows + Supabase proxy; literature for the rest) |
| **Sources — defunct/closed (Indeed Publisher API, LinkedIn Job Posting API, Yahoo BOSS, Google Cloud Talent Solution)** | ❌ none | ❌ none | ✅ authoritative (each one probed and documented) |
| **Technique — anti-bot bypass (CF/Turnstile/hCaptcha/reCAPTCHA)** | ⚠️ literature (403 protocol, robots_check.py) | ❌ none (no stealth layer) | ✅ authoritative (per-tool verdicts) |
| **Technique — IP rotation, fingerprint, cf_clearance reuse** | ❌ none | ⚠️ partial (DNS-pacing + Retry-After clamping — different layer) | ✅ authoritative (Supabase proxy verdict, cf_clearance pattern) |
| **Ops — per-JOB trust scoring** | ⚠️ partial (`deduplicateJobsByTitleAndEmployer` in shared/src/job-matching.ts, 337 LOC, Levenshtein ≥90 title / ≥85 employer) | ✅ authoritative (4-rule penalty system with NFD+ASCII-fold) | ❌ none |
| **Ops — per-SOURCE trust scoring** | ❌ none | ❌ none (source trust is implicit in SSRF allowlist) | ❌ none |
| **Ops — DNS resilience / pacing** | ❌ none | ✅ authoritative (token-bucket 400/min, in-flight coalescing, 5min TTL) | ❌ none |
| **Ops — ghost-job detection / repost dedup** | ❌ none | ✅ authoritative (`detect-reposts.mjs`, 90-day window, fuzzy title match) | ❌ none |
| **Ops — cross-ATS fingerprint dedup** | ❌ none | ✅ authoritative (`fingerprint-core.mjs`, `findCrossListings`) | ❌ none |

### 2.3 Verdict

**Ignore none of the three repos going forward.** Each is authoritative in a dimension the other two lack:

- T1 = authoritative for aggregator APIs + LinkedIn Guest API confirmation + `python-jobspy` recommendation + verified rate limits
- T2 = authoritative for ATS-direct portal scraping + ops primitives (trust validator, DNS pacing, repost detection, dedup, liveness)
- T3 = authoritative for stealth technique + per-source ceilings + cost-tier stack + 5-hardened-sites-4-bypasses playbook

The user's earlier worry that "Track 1 is mostly covered by Track 2" was based on T1's `10_career_ops_deep/SUMMARY.md` being a *portability* audit (i.e., how to run career-ops outside Claude Code) — not a *coverage* audit. T1's own `FINDINGS.md` line 241 settles it: career-ops only scrapes portals; T1 supplies the aggregator layer that career-ops lacks.

---

## 3. WHERE: Exhaustive Source Map

The market fragments into six tiers. Each tier has its own access pattern, cost model, and trustworthiness. Below, every distinct source probed across the three repos is enumerated, with the method that worked, the method that failed, the ceiling/rate-limit observed, and the trust verdict.

### 3.1 Tier T0 — Free no-auth public job-board APIs (verified working hands-on)

These are the highest-leverage sources. No registration, no key, no proxy, no captcha. Sub-second response. Treat as PRIORITY-1 in any methodology.

| Source | Type | Endpoint | Method that worked | Ceiling | Trust |
|---|---|---|---|---|---|
| **Greenhouse Job Board API** | ATS-direct | `boards-api.greenhouse.io/v1/boards/{slug}/jobs?per_page=500` (no auth) | plain HTTP | `per_page` honored but `page` parameter ignored — returns ALL jobs in one call. Stripe=590 jobs, Airbnb=187, VoxMedia=15. ~7,500 customer slugs enumerable. 0.5s polite delay fine. **Verified 2026-08-26**: Stripe=590, Databricks=824, Anthropic=545, Airbnb=187, Pinterest=216, Coinbase=175 (all 200 no-auth). | high |
| **Workable Widget API** ⭐ (newly verified) | ATS-direct | `apply.workable.com/api/v1/widget/accounts/{slug}?details=true` (no auth) | plain HTTP, browser UA + `Origin` + `Referer` | Returns ALL jobs in one JSON payload (no pagination). **Verified 2026-08-26 with real customer slugs (not test fixtures)**: `semios`=20 jobs (176KB), `huggingface`=7 jobs (40KB). 13 more slugs returned 200 with empty `jobs[]` array (account exists, no current postings: wise, klarna, sumup, typeform, hotjar, veed, deepgram, n26, revolut, monzo, klaviyo, laterpay, jobandtalent — confirms slug namespace is real and slug-discovery path is sound). 9 slugs returned 404 (slug does not exist in Workable). Cloudflare fronts every tenant on the single host `apply.workable.com`; per-tenant transient rate-limits may block the widget API for hours while the markdown feed at `apply.workable.com/{slug}/jobs.md` (capped at 30 rows, drops the table on large accounts) keeps returning 200. **Methodology rule**: try widget API first, fall through to markdown feed on 429. Serialize process-wide against `apply.workable.com`. ~3,000 customers. | high |
| **Personio XML feed** ⭐ (newly verified) | ATS-direct | `{slug}.jobs.personio.de/xml` (no auth) | plain HTTP | XML feed with `<workzag-jobs><position>…</position>…</workzag-jobs>` structure. **Verified 2026-08-26**: `personio`=1 position (815B), `kiwigrid`=4 positions (21KB), `demo`=4 position (11KB — Personio's own demo tenant). **CRITICAL**: Domain-wide rate limit on `*.jobs.personio.de` — 5+ requests in <60s = HTTP 429 for ALL subsequent subdomains (the 429 returns a 33KB HTML challenge page, not XML). **Methodology rule**: throttle ≤5 req/min globally across ALL Personio tenants; scatter serially with ≥10s spacing per tenant. Some tenants disable the XML feed (404 there, 200 on the HTML page) — fall back to scraping the HTML page at `{slug}.jobs.personio.de/?language=en` which is server-rendered with the full job list embedded. DACH-focused (Germany/Austria/Switzerland), ~2,000 customers. | high |
| **Wellfound jobs search (HTML scrape)** ⭐ (newly verified) | Aggregator | `wellfound.com/jobs?q={keyword}&remote={bool}` (HTML, no auth) | `curl-cffi` Chrome131 impersonation, parse HTML | **Verified 2026-08-26**: `wellfound.com/jobs?q=software+engineer&remote=true` returns HTTP 200, 246KB, 50 job markers (no Cloudflare Bot Management challenge served — `cloudflare` string appears in HTML only because CF is their CDN, not a Turnstile challenge). `wellfound.com/role/r/software-engineer` returns 608KB, 40 markers. **NO public JSON API exists** — `angel.co/api/v1/jobs` and `/api/v1/jobs/search` both return 404 (decommissioned). Path is HTML scrape of search results page. Pagination via `?page=N`. Daily-ish refresh; the role-page view shows all listings in a category at once (better signal-to-noise than keyword search for tech-stack filters). Formerly AngelList Talent. **Tier-A** activation (no signup, no proxy, no JS rendering needed). | high |
| **Lever Postings API** | ATS-direct | `api.lever.co/v0/postings/{slug}?limit=1000` (no auth) | plain HTTP | `limit` honored but `offset` doesn't paginate — returns all in one call. Plaid=0 (valid slug, no openings). ~5,000 customers. Slugs case-sensitive: `square`/`dropbox`/`gitlab`/`notion`/`vercel` returned 404 in T3's gap-fill test (slug discovery problem). | high |
| **Ashby Job Board (HTML scrape)** ⭐ | ATS-direct | `https://jobs.ashbyhq.com/{slug}` (HTML, no auth) | plain HTTP, parse HTML | HTML board, ~25-1000 jobs/page depending on customer. OpenAI=309 KB HTML (~hundreds of jobs); Ramp=82 KB; Notion=60 KB; Linear=22 KB. Companies NOT on Ashby return ~7 KB "page not found" (detectable by size threshold). ~500-1,000 customers; slug = company lowercase name (predictable). **PREFERRED PATH** — slug = company name. | high |
| **Ashby Posting API (POST JSON)** | ATS-direct | `POST api.ashbyhq.com/posting-api/job-board?includeCompensation=true` with body `{"organizationId":"<opaque-id>"}` | plain HTTP POST | Returns all jobs in one JSON response. **Caveat: `organizationId` is an opaque Ashby internal ID** (e.g. `orgrdnAKTMBYNRkKqeK`), NOT the company slug. Discover by scraping the HTML board first and extracting the orgId from the embedded JS. 401 Unauthorized if id is wrong/missing. Not recommended as primary path — use the HTML board. | high |
| **SmartRecruiters Public Postings** ⭐ **VERIFIED 2026-08-26** | ATS-direct | `https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset=0&status=PUBLIC` (no auth) | plain HTTP | TRUE pagination: `limit` max 100, `offset` increments, `totalFound` field. **VERIFIED 2026-08-26 with real customer**: `ServiceNow` slug returned 200 + `totalFound:549` + 100 postings in `content[]` array. Each posting has full schema: `id`, `name`, `uuid`, `jobAdId`, `company` (`{identifier, name}`), `location` (`{city, region, country, address, remote, hybrid, fullLocation}`), `industry`, `department`, `function`, `typeOfEmployment`, `experienceLevel`, `customField`, `visibility`, `ref` (URL to public posting), `language`. **CRITICAL correction**: the previous methodology entry incorrectly stated the path as `/public-posting-api/api-v1/companies/{slug}/jobs` — that's the INTERNAL rewrite shown in error messages when you call the WRONG endpoint `/v1/companies/{slug}/jobs`. The CORRECT path per T2's `smartrecruiters.mjs` line 51 is `/v1/companies/{slug}/postings?status=PUBLIC`. Slug is CASE-SENSITIVE (matches company name with proper capitalization, e.g. `ServiceNow`, NOT `servicenow`). Many companies (IBM, Visa, Microsoft, Atlassian, Shopify, eBay, DoorDash, Kroger, Bayer, Siemens, Pfizer, ThermoFisher, etc.) returned `totalFound:0` because they're NOT SR customers — slug discovery is the bottleneck. Discover via `careers.smartrecruiters.com/{slug}` (200 + 97KB HTML = real customer; 302 = not a customer). ~4,000 mid-market/enterprise customers. | high |
| **Remotive** | Aggregator (remote) | `remotive.com/api/remote-jobs?limit=N` (no auth) | plain HTTP | ToS forbids resubmission to other aggregators (Jooble, Neuvoo, Google Jobs, LinkedIn). 24-hour delay baked in. "Max 4 calls/day" requested. | high |
| **Jobicy** | Aggregator (remote) | `jobicy.com/api/v2/remote-jobs?count=N` (no auth) | plain HTTP | Real-time. Friendlier ToS than Remotive. Quirk: `term` param rejected with HTTP 400. | high |
| **TheMuse** | Aggregator | `themuse.com/api/public/jobs?page=N&limit=M` (no auth) | plain HTTP | 407,949 total jobs. Paginated. Quirk: no API-side keyword filter — filter client-side. | high |
| **RemoteOK** | Aggregator (remote) | `remoteok.com/api` (no auth) | plain HTTP | Flat JSON; first element is metadata dict. Quirk: endpoint is `/api` not `/api/remote-jobs` (the latter returns 404). | high |
| **WeWorkRemotely** | Aggregator (remote) | `weworkremotely.com/remote-jobs.rss` (RSS, no auth) | RSS reader | RSS only — 893 KB response. JSON endpoint returns 403. | high |
| **Arbeitnow** | Aggregator (EU/DACH) | `arbeitnow.com/api/job-board-api` (no auth) | plain HTTP | 175 jobs in re-validation. Laravel-style pagination. Quirk: iterate ALL 176 jobs in cache, not just the first 40. | high |
| **Jobtechdev** | Gov open data (Sweden) | `jobsearch.api.jobtechdev.se/search?q=KEYWORD` (no auth) | plain HTTP | Swedish public employment service (Arbetsförmedlingen). Real-time. | high |
| **LinkedIn Guest API** ⭐ | Aggregator (guest leak) | `linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords=…&location=…&start=N` | `curl-cffi` Chrome131 impersonation, 1s/page polite delay | **Two endpoints, both work, different shapes**:
  • `seeMoreJobPostings/search` (paginated): 25 jobs/page, ~500 jobs per (kw, loc) query, then empty at `start=525`. Paginate `start` in increments of 25. **This is the WINNER path** for paginated pull.
  • `/jobs/search/?keywords=…&location=…` (main HTML SPA): 200 OK, 268 KB, 60 jobs on first page (T5's 25/page figure was from the paginated endpoint — both are correct, different endpoints).
  • Soft-block at ~1–2k req/IP/24h before HTTP 429 + authwall rechallenge. Main `/jobs/search/` SPA "hits authwall" is a misread — the "Sign in to view more jobs" string is just an authwall CTA, NOT a real block.
  • **Verified 2026-08-26**: HK IP via curl-cffi chrome131, no proxy, no captcha. | high |
| **JobDataAPI.com (root only)** | Aggregator | `jobdataapi.com/api/jobs/` (no auth) | plain HTTP | Returns `count: 6,814,463` + pagination metadata. Any actual filtering (`?page_size=3` etc.) returns 403 "API key required"; `?search=engineer` returns 400 "Unknown query parameter". Root endpoint is open inventory; filtering gated. | high |
| **HN Algolia "Who is Hiring"** | Aggregator (thread) | `hn.algolia.com/api/v1/search_by_date?tags=story&query=who%20is%20hiring` | plain HTTP | Returns story search results; need to fetch thread + parse comments. The "Who is Hiring?" thread is monthly, ~25–40k comments, ~1–3k real job posts per month. Free, no key. | high |
| **Netlify edge scraper** | Edge proxy | `6a7fba0b…netlify.app/api/scrape?url=…` (Bearer token) | POST or GET | Thin edge proxy. No real anti-bot bypass. 50 jobs sync, 5 concurrency sync; 500 jobs queue, 10 concurrency queue. Engines: `fetch`, `chrome_impersonate`, `puppeteer` (queue-only). Useful for parallelizing low-stakes fetches across many Netlify edges. | med |

### 3.2 Tier T1 — Free APIs requiring registration (still free)

| Source | Type | Endpoint | Auth | Free-tier quota | Trust |
|---|---|---|---|---|---|
| **USAJobs** | Gov (US federal) | `data.usajobs.gov/api/search?Keyword=…&ResultsPerPage=100` | `User-Agent: <registered-email>` + `Authorization-Key: <key>` (free at developer.usajobs.gov, **one-page signup at USAJOBS.gov instant**) | Free, no documented cap; ~30k federal jobs reachable. **Verified 2026-08-26**: ALL endpoints return HTTP 403 Akamai Access Denied when called without a valid Authorization-Key that matches a registered USAJOBS.gov account email — dummy emails like `validator@example.com` are rejected at the Akamai edge BEFORE reaching the API gateway. Activation is non-negotiable: must register at USAJOBS.gov (not developer.usajobs.gov) and use the registered account email as both `User-Agent` and `Authorization-Key`. | high |
| **Adzuna** | Publisher/affiliate | `api.adzuna.com/v1/api/jobs/{country}/search/{page}` | `app_id` + `app_key` query params (free at developer.adzuna.com, instant — no email verification) | Free tier = 1,000 calls/month (resets monthly). 25 countries (US, UK, DE, AT, AU, BE, BR, CA, CH, CZ, ES, FR, IN, IT, MX, NL, NZ, PL, PT, RO, RU, SG, ZA + more). JSON/JSONP/XML/HTML/XLSX. **Verified 2026-08-26**: 401 with `AUTH_FAIL` exception when given fake `app_id=test&app_key=test`; 200 on the public docs endpoint `api.adzuna.com/v1/doc`. Projected yield 5–10k jobs/day across multi-country pagination. Pay-per-click affiliate model — cannot resyndicate raw data. | high |
| **Reed.co.uk** | UK publisher | `reed.co.uk/api/1.0/search` | API key (free registration) | Free with registration. UK jobs only. | med |
| **findwork.dev** | Aggregator | `findwork.dev/api/jobs/` | `Authorization: Token <token>` (free at findwork.dev/account/api, instant) | **Verified 2026-08-26**: DRF-style auth. 200 on `/api/` root (returns `{"jobs":"https://findwork.dev/api/jobs/"}` spec pointer — API is real and active). 401 on `/api/jobs/` without token (`{"detail":"Authentication credentials were not provided."}`); 401 with dummy token (`Invalid token.`). Free signup → generate token in one click. Projected yield ~1–2k jobs/day. | high |
| **JSearch (RapidAPI)** | Aggregator | `jsearch.p.rapidapi.com/search?query={kw}+in+{loc}&page=1&num_pages=1` | `X-RapidAPI-Key` header + `X-RapidAPI-Host` header | **Verified 2026-08-26**: 401 with `"message":"Invalid API key. Go to https://docs.rapidapi.com/docs/keys for more info."` on no-key call; 429 with `"message":"Too many requests"` on bare call (RapidAPI gateway throttling). Free tier = 150 req/day per RapidAPI TOS (NOT 100 — updated). PRO $25/mo for 10k + $0.003 overage. Activation: rapidapi.com signup → subscribe to jsearch (free). Projected yield ~3–5k jobs/day from a single free key. **UPDATE 2026-08-27 (user, subscribed)**: free tier measured at **500 req/MONTH** (not 150/day) — near-worthless for daily pulls; benchmark/spot-check only. Pay-as-you-go on the developer's own site (not RapidAPI) acceptable if benchmarking justifies it. Adapter + key: `ingest/jobsearch/sources/jsearch.py` + `ingest/.env`. | med |
| **Careerjet** ⚠️ **RECLASSIFIED** | Affiliate program (NOT free signup) | `search.api.careerjet.net/v4/query` (when approved) OR HTML scrape of `careerjet.com/search/jobs?s={kw}&l={loc}` | Basic auth (API key as username, empty password). **Mandatory `user_ip`+`user_agent` of end user**. **Verified 2026-08-26**: the `careerjet.com/partners/` page is a manual affiliate-program application form (sales approval, NOT a free key generator). The legacy RSS feed at `careerjet.com/rss/rss.html?...` is DEPRECATED (404). The legacy `/search/results.html` endpoint is also 404. The only working public surface is the HTML search page at `careerjet.com/search/jobs` (returns 200, scraper-tier not API-tier). Hard cap ~1,100 results/search via the affiliate API. URLs route through `jobviewtrack.com` tracking redirects. Descriptions 120-char excerpts only. **Verdict: RECLASSIFIED from "free signup aggregator" to "approval-gated affiliate API". Move to Tier E activation. Do NOT include in the "paste 6 keys" tier.** | low |
| **Jooble** ⚠️ **VERDICT CONFIRMED: SKIP for daily rotation** | Publisher/affiliate | `jooble.org/api/{api_Key}` (POST JSON, key in URL path) | JSON key (free, but slow email-based approval) | **Verified 2026-08-26**: Cloudflare Bot Management fully enforced on EVERY jooble.org path — even the marketing landing page returns 403 with Ray ID (`captcha`, `cloudflare`, `blocked` signals in 5KB HTML challenge). 4 endpoints probed (about/root/search_us/search_us_html), all 403. Per-country API keys required. **Free tier = 500 requests LIFETIME cap per key** (absolute, NOT monthly). Activation: jooble.org/api/about → email-based key request (slow — manual approval). Even WITH a valid key, Cloudflare may still challenge (unverified). **UPDATE 2026-08-27 (consolidation)**: the keyed **API endpoint DOES work** — T1 live-verified POST `jooble.org/api/{key}` returning jobs (2026-08-26); the 403s above were the **website/signup surface**. Skip-verdict UNCHANGED on quota grounds (500 lifetime), but the adapter (`ingest/jobsearch/sources/jooble.py`) + key are retained for opportunistic spot-use. | low |

### 3.3 Tier T2 — Self-serve paid aggregators (transparent pricing)

These exist for the "I don't want to build my own dedup/normalization" buyer. At personal scale: SKIP (the same public ATS APIs they scrape are free for you to call directly). At startup scale: license the cheapest one for the coverage breadth.

| Source | Pricing | Coverage | T3 verdict |
|---|---|---|---|
| **TheirStack** | $49/mo (1.5K credits) → $5,500/mo (5M credits). 200 credits/month free. | 225M+ jobs, 195 countries, 352K sources, real-time (1-min). Includes 16K+ ATS platforms. | Best $/job ratio. **Personal-scale: SKIP (overkill).** Startup-scale: primary aggregator. |
| **Techmap** | $1/1K jobs API; free 1K/month; $200–$400/country/month feeds; $2.4K–$4.8K/country historical | 407M jobs, 250 countries, 127+ sources, hourly | Best bulk/international option. 50% startup + 50% research discounts. |
| **Coresignal** | $49/mo Starter → $1,500/mo Premium. 14-day trial | 399M+ jobs (LinkedIn, Indeed, Glassdoor, Wellfound) + recruiter contacts | Best for LinkedIn depth. 6-hour refresh. ~$0.08/job at Pro tier. |
| **Fantastic.jobs** | $1/1K jobs via RapidAPI; free trial; self-serve | 14M+ jobs/mo, 200K career sites, 54 ATS (Workday, Greenhouse, Lever, BambooHR) | Strong self-serve alternative. Hourly refresh. |
| **JobDataAPI.com** | Flat monthly plans (not published) | 6.8M+ jobs visible at root; 80+ ATS providers | "Simple" flat-fee option. Limited public info. |
| **Hirebase** | $0.30 per run, no subscription | 300K+ company career pages, 80+ ATS platforms | Pay-per-run for ad-hoc bulk pulls. |
| **Crustdata** | Custom | Multi-source; 35 search filters; Watcher API push notifications | Sales-intel oriented. |

### 3.4 Tier T3 — Enterprise job-data marketplaces (sales-led, no self-serve)

| Source | Pricing | Coverage | Verdict |
|---|---|---|---|
| **LinkUp** | Enterprise-only, no public pricing | 350M+ postings, 86K+ employer career sites, 195 countries | Cleanest legal posture (direct employer indexing, no scraping). Acquired by GlobalData late 2024. Best data quality, prohibitively expensive for early-stage. |
| **Revelio Labs** | Enterprise (demo-gated) | 4.1B+ historical, 6.6M companies | Workforce intelligence platform, not raw feeds. |
| **Sumble** | Not publicly documented | Org/people/job data, single REST endpoint | Niche; new entrant. |

### 3.5 Tier T4 — Scraping-as-a-service (legally grey)

These give you the data *without* you doing the scraping. Useful when one specific site is too hard to scrape yourself.

| Source | Pricing | Coverage | Verdict |
|---|---|---|---|
| **Bright Data** | $0.75/1K Scraper API records (subscription) or $1.50/1K PAYG; $2.50/1K datasets ($250 min); free 5K/mo | 200M+ jobs (LinkedIn 57M, Indeed 46M, Glassdoor 36M) | Most versatile ecosystem; ISO 27001; GDPR/CCPA compliant *processing* (underlying scraping carries ToS risk). Web Unlocker ~$3/1K successful, 98% success rate (Indeed benchmark). Personal: way overkill ($500+/mo). |
| **Oxylabs** | $49/mo Scraper API; $1K/mo datasets; 1-week trial | Indeed, Glassdoor, StackShare | Comparable to Bright Data. |
| **Smartproxy / Decodo** | Proxy-only pricing | No dedicated jobs dataset | Infrastructure layer only. |
| **ScraperAPI** | Credit-based | LinkedIn, Indeed via custom pipeline | Infrastructure provider. |
| **Scrapingdog** | $40–$350/mo flat packages | Jobs Search API | — |
| **Scrapfly** | Per-1K credits | Job listings scraper API with anti-bot bypass | — |
| **Apify marketplace** ⭐ | Per-Actor pricing $0.25–$1/1K results | Pre-built scrapers: `curious_coder/indeed-scraper` (90–95% success), Greenhouse (220K+ companies), BambooHR (43K jobs), Personio (20K roles), Ashby, Workday, LinkedIn, Glassdoor, Google Jobs, RemoteOK, WWR | **Personal-scale winner for Indeed**: $5 free trial covers 5K–20K results; $0.25–$1/1K after. |
| **JobSpy (OSS)** | Free | LinkedIn + Indeed + ZipRecruiter (Python FastAPI; `speedyapply/JobSpy` 4136★) | Free but unsupported. T1 recommends `pip install python-jobspy` directly. |
| **SerpApi** | $25–$275/mo; 100 free/mo | Google Jobs SERP proxy | Real-time. Scrapes Google; "U.S. Legal Shield"; ToS grey. Useful for catching what dedicated providers miss. |

### 3.6 Tier T5 — Defunct, closed, or restricted (DO NOT use)

| Source | Status |
|---|---|
| **Otta** ⚠️ **DECOMMISSIONED (verified 2026-08-26)** | Acquired by WTTJ (WelcometotheJungle). All `otta.com/*` URLs 302-redirect to `uk.welcometothejungle.com/*`, which serves Cloudflare Turnstile captcha (91KB HTML body contains `"captcha"` string). `api.otta.com/v2/jobs` is decommissioned (404 with 9 bytes). Otta is no longer an independent source. **Action**: replace with the **WTTJ Algolia flow** (the previous "wttj.com/api/public/jobs/{slug}" pattern was WRONG — there is no such endpoint). WTTJ exposes its entire job index via Algolia search with credentials harvested from `welcometothejungle.com/api/env`. See the dedicated WTTJ row below (newly added, verified 2026-08-26). |
| **WelcometotheJungle (WTTJ) Algolia search** ⭐ **NEWLY VERIFIED 2026-08-26** | ATS-direct (via Algolia) | Step 1: `GET https://www.welcometothejungle.com/api/env` (extract `PUBLIC_ALGOLIA_APPLICATION_ID` + `PUBLIC_ALGOLIA_API_KEY_CLIENT` from `window.env = {...}` JSON). Step 2: `POST https://{appId}-dsn.algolia.net/1/indexes/wttj_jobs_production_en/query` with body `{"params":"query={kw}&hitsPerPage=50&page=0"}` and headers `x-algolia-application-id` + `x-algolia-api-key` + `Referer: https://www.welcometothejungle.com/` | `curl-cffi` Chrome131 impersonation (CloudFront blocks HK datacenter IPs without TLS-fingerprint impersonation — plain curl returns 403 'Request blocked' from CloudFront). | **Verified 2026-08-26**: env endpoint returned 200 + 1228 bytes with `PUBLIC_ALGOLIA_APPLICATION_ID=CSEKHVMS53` + `PUBLIC_ALGOLIA_API_KEY_CLIENT=4bd8f6215d0cc52b26430765769e65a0`. Algolia search for `query=software+engineer&hitsPerPage=5` returned 200 + 44917 bytes + **nbHits: 9896** + nbPages: 200 + full hit schema (name, organization, offices, salary data, contract type, remote flag, education level, experience level, benefits, key_missions, summary, sectors, _geoloc, etc.). Sample hit: `Software Engineer - Stage R&D - Nantes` at `Lucca` (SaaS HR, 800 employees, founded 2002). **No public per-company API exists** — Algolia search returns the entire index filtered by query. ~50k-100k+ total jobs reachable (9,896 for just `software engineer`). French/EU focus (former Welcometothejungle, also acquired Otta). **Tier-S activation** (no signup, no key, no proxy). |
| **Indeed Publisher API** | Killed 2023, never replaced. Current Indeed APIs (Job Sync API, Indeed Apply, Disposition Sync, Sponsored Jobs, Employer Data API, Real-time API) only push jobs INTO Indeed — none expose Indeed's job database to read. Dec 2025: free Hosted Jobs limited to 3/employer/mo (US/CA/UK/DE/NL); organic visibility window 120→30 days; XML feeds no longer accepted for single-sourced ATS integrations. **Single-Source Feed Policy effective Mar 31, 2026**: "no longer accept new single-source job feeds from employers who already have an ATS integration with Indeed." Indeed is deliberately cutting aggregators out. |
| **LinkedIn Job Posting API** | Explicitly states *"We are currently not accepting new partnerships for LinkedIn's Job Posting API."* Even approved partners can only POST jobs, not browse. Apply Connect is partnership WITH ATSs (Greenhouse, Lever, iCIMS, Workday), not with aggregators. |
| **Yahoo BOSS Jobs API** | Discontinued Mar 31, 2016. |
| **Google Cloud Talent Solution** | NOT an aggregator — it's a search/matching API for YOUR OWN job corpus. Confirmed by direct probe (`paid_probe_google_talent_v4.json` returned 401 `UNAUTHENTICATED`, `CREDENTIALS_MISSING`, method `google.cloud.talent.v4.JobService.SearchJobs`). $300 free trial useless for sourcing — no "browse Google's crawled jobs" endpoint exists. |
| **Trovit** | "Sold for parts" per whatjobs.com Mar 2026 reporting. Job vertical decommissioned. |
| **Mitula / Jobeleon / Jobtome** | No prominent API programs surfaced. Treat as defunct or commercially inaccessible. |
| **WhatJobs** | Publisher "FeedAPI" REST for bulk job data; appeared as Mitula search result. Worth investigating only for UK/EU publisher use case. |

### 3.7 Per-ATS direct partner programs (B2B, not aggregator)

For startup-scale; not personal-scale. The user's intuition that "the top 10 ATSs = 80% of corporate jobs" is **mostly true (actual: 70–75%, not 80%)** but the SAML analogy is **false**: ATS partnerships require per-customer OAuth install; no universal "all customers" feed exists. The only exception is Ashby's Dedicated Partner Job Feeds.

| ATS | Tier | Public API | Partner program |
|---|---|---|---|
| **Greenhouse** | Easy | Job Board API (no auth, open); Harvest API (partner-only OAuth) | Greenhouse Partner Resource Center — self-service, 4–8 wks |
| **Lever** | Easy | Postings API (no auth, open); Partner API (OAuth) | `lever.co/partnershipinterest` — 4-step sandbox → production, 4–8 wks |
| **Ashby** ⭐ | Easy + UNIQUE | Job Posting API (no auth); **Dedicated Partner Job Feeds** (`integrations@ashbyhq.com`) | The ONLY ATS offering unified feed of all opted-in customers' postings in fixed JSON/XML schema, hourly. Email 2–4 wks to data. Customers: OpenAI, Shopify, Anthropic, Notion, Vercel. |
| **SmartRecruiters** | Medium | Job Board API (no auth); Marketplace API (OAuth) | Partner Portal self-service; 6–10 wks |
| **Jobvite** | Medium | No clean public API; per-customer feeds at `jobs.jobvite.com/{company}/` | Jobvite Partner Program; 6–10 wks |
| **BambooHR** | Easy (HRIS, not ATS) | No public jobs API; API key per-customer | Marketplace Program — 30K+ customers, 125+ integrations; mostly HRIS so job footprint overstated |
| **Recruitee / Tellent** | Easy | Public API per-customer | Tellent Technology Partner Program; 4–8 wks |
| **Personio** | Easy (DACH) | Public API per-customer at `jobs.personio.com/{company}` | Personio Marketplace, 200+ integrations; 4–8 wks |
| **Workable** | Easy | Per-customer API at `workable.com/developers` | Workable Partners Directory; 4–6 wks |
| **Trakstar Hire** | Easy | Self-service API (`support.hire.trakstar.com/article/1617`) | — |
| **Workday** | HARD | NO global public API. DNS sinkhole on `wd1/wd3/wd5.myworkdayjobs.com` (returns 127.0.0.1 via DoH to dns.google — confirmed deliberate anti-scraping). Per-tenant subdomains resolve. CXS JSON API at `/wday/cxs/{locale}/{tenant}/{site_id}/jobs/paginate` requires per-tenant **Job_Posting_Site_ID** discovery (4 strategies in §5). | Workday Innovation Partners Program + Marketplace; rumored $25K–$100K+/yr fees; 6–12 mo sales cycle; Series A+ required. |
| **iCIMS** | Medium-hard | No global public API; per-customer subdomain `careers-{company}.icims.com/jobs` | iCIMS Marketplace (800+ integrations); 3–6 mo |
| **SAP SuccessFactors** | Hard | Per-customer SOAP/REST | SAP PartnerEdge paid membership; 6–12 mo |
| **Oracle Taleo / Recruiting Cloud** | Hard | Taleo Web Services (SOAP) + Fluid Recruiting REST, per-customer | Oracle PartnerNetwork (OPN) paid; 6–12 mo |
| **Cornerstone OnDemand** | Hard | Cornerstone APIs (`csod.dev`), per-customer | Cornerstone Extend Marketplace; mostly LMS-led |
| **UKG Pro** | Hard | UKG Pro HCM API (`developer.ukg.com`), per-customer OAuth | UKG Connect Technology Partner Program; 80,000 orgs on HCM suite (recruiting sub-product) |

### 3.8 The aggregator-data-provenance insight (critical)

From T3's `research_data/ats_integration_summary.md` §4, verbatim:

> **Critical finding:** There is NO single company that holds an official B2B data-sharing partnership with multiple ATSs to provide a unified feed. Every commercial "ATS aggregator" is in fact a *scraper* of public career pages.

i.e., **aggregators are NOT licensed** — they scrape the same public APIs the user can call directly for free. The only thing the user pays for when licensing TheirStack/Coresignal/Techmap is:

1. **Deduplication across sources** (their internal 4–8 week engineering investment)
2. **Schema normalization** (their internal field-name mapping)
3. **Coverage breadth** (their investment in enumerating ATS customers)
4. **Hourly freshness SLA** (vs. the user polling daily)

At personal scale, none of (1)–(4) justifies $49–$5,500/month. At startup scale, (1)+(2)+(3) collectively justify the TheirStack $49–$240/mo spend.

---

## 4. HOW: Per-Source Method Selection

### 4.1 The corrected verdict on SeleniumBase UC Mode

T3's first-pass `stealth_research_summary.md` claimed SeleniumBase UC Mode bypasses Cloudflare. T3's second-pass report **explicitly corrects** this. The live re-validation in this session confirms the correction.

Hands-on: SeleniumBase UC Mode on Indeed, Glassdoor, and ZipRecruiter returns *static custom block pages*, NOT interactive Turnstile iframes. The `uc_click()` method has nothing to click.

| Target | What SeleniumBase UC returns | Why it fails |
|---|---|---|
| **Indeed** | "Additional Verification Required" page with a Ray ID, no checkbox | Indeed uses a static WAF block, not an interactive challenge |
| **Glassdoor** | "Humans Only" hard wall, no interactive element | Glassdoor uses a static custom block, not Turnstile |
| **ZipRecruiter** | JSON `{"error":"forbidden cf-waf"}` (WAF rule, not even HTML) | ZipRecruiter uses a WAF rule, not a Cloudflare interactive challenge |

**Implication**: any methodology that recommends SeleniumBase UC Mode for Cloudflare bypass is wrong. Use ZenRows for ZipRecruiter/Glassdoor, Apify for Indeed, `curl-cffi` for LinkedIn Guest API, plain `requests` for everything else.

### 4.2 The 5 hardened sites + their 4 different bypasses

This is the single most important table in the document. Each hardened site needs a different bypass — one stealth stack will not work across all five.

| Target | Method that works | Method that fails | Cost | Ceiling |
|---|---|---|---|---|
| **LinkedIn** | **Guest API endpoint** `linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords=…&location=…&start=N` via `curl-cffi` Chrome131 impersonation, 1s/page polite delay. No auth, no proxy, no captcha. | Main `/jobs/search/` SPA returns 200 but hits authwall ("Sign in to view more jobs" CTA — not a real block, but no incremental job cards). Personal VPNs (datacenter IPs flagged). | **$0** | ~500 jobs per (keywords, location) query (empirically 189 jobs across 21 pages, then empty at `start=525`). Undocumented soft-block at ~1–2k req/IP/24h before HTTP 429 + authwall rechallenge. |
| **ZipRecruiter** | **ZenRows** with `js_render=true` + `premium_proxy=true` + `proxy_country=us` + `wait=4000`. | Plain curl (datacenter IP) — ~50 req/datacenter-IP/hour before hard block. Personal VPN. SeleniumBase UC Mode (returns JSON `{"error":"forbidden cf-waf"}`). Supabase edge proxy (AWS AS16509 IPs flagged). | **25 credits/req** at ZenRows B1 ($19/mo, 45K credits = 1,800 req/mo) → ~$0.0004/job at 40 jobs/req. | 5/5 successes @ 9.48s avg, 0 CF challenges in 5 sequential requests, 40 jobs/query, ~17 unique titles after dedup. ~1,800 req/mo at B1 = ~54k ZipRecruiter jobs/mo. |
| **Glassdoor** | **ZenRows** with same params as ZipRecruiter. Extract jobs from **JSON-LD `ItemList` schema**, not HTML parsing. | Plain curl (datacenter IP) — 403 "Humans Only" hard wall. `undetected-chromedriver` — blocked after 3–5 req. SeleniumBase UC Mode (static "Humans Only" page, no interactive element). Supabase edge proxy. | **25 credits/req** at ZenRows. | 200 OK, 977 KB, 30 jobs extracted via JSON-LD. 21s avg. ~1,800 req/mo at B1 = ~54k Glassdoor jobs/mo. |
| **Indeed** ⚠️ | **Apify `curious_coder/indeed-scraper`** ($0.25–$1/1k results, 90–95% success). | Plain curl (datacenter IP) — blocks on 2nd request, returns "Additional Verification Required" page. `undetected-chromedriver` — blocks after 5–10 req. SeleniumBase UC Mode (static WAF block, no interactive element). Supabase edge proxy. **ZenRows is INCONSISTENT** — T3 measured 3/3 timeouts 100–164s; the live re-validation in this session got 200 OK with 1.64 MB of content in 55s (captcha marker in body but real job listings visible). Re-validate with the current ZenRows API before committing. | **$0–$10/mo** at Apify personal scale ($5 free trial covers 5k–20k results). | Apify 90–95% success. ZenRows verdict TBD after re-validation. |
| **Workday** | **Plain `requests.post`** to CXS JSON API at `/wday/cxs/{locale}/{tenant}/{site_id}/jobs/paginate` with browser User-Agent **AFTER per-tenant `Job_Posting_Site_ID` discovery**. | Plain curl WITHOUT the site ID — HTTP 405 `{"errorCode":"HTTP_405"}` on all 5 probed tenants (Brown-Forman, Netflix, PayPal, Nike, UCSF). SeleniumBase UC Mode. | **$0** | The site-ID is the only hard part. Once known, plain HTTP works for any tenant. ~2,399 companies on technologychecker.io; ~102,460 on theirstack.com; Workday's own Fortune 500 list; enlyft.com. |

### 4.3 The 4 strategies for Workday site-ID discovery

1. **URL parsing** — many tenants encode the site ID in the URL path or query string. Try parsing `myworkdayjobs.com/{tenant}/job/{site_id}` patterns.
2. **Playwright XHR capture** — load the careers page in Playwright, intercept the XHR to `/wday/cxs/…`, extract the site ID from the request.
3. **ZenRows `js_render=true`** — for tenants whose careers page sets a session cookie via JS, use ZenRows to render the page and harvest the cookie.
4. **Apify Workday scraper** — pre-built actor that handles tenant enumeration and site-ID discovery. Fallback when the above three fail.

Tenant enumeration sources: `technologychecker.io` (2,399 companies), `theirstack.com` (102,460 companies), Workday.com Fortune 500 list, `enlyft.com`.

### 4.4 The `cf_clearance` cookie reuse pattern (T3 verdict)

From T3's `stealth_52_cf_clearance.json` (roundproxies.com Jul 2026): the `cf_clearance` cookie is bound to the **triple (IP, User-Agent, TLS fingerprint)**. If any of the three changes between requests, Cloudflare invalidates the cookie and re-challenges. Cookie expires every 15 min – 24 hr.

**Pattern**: solve once in real browser (zendriver/SeleniumBase), harvest cookie + UA, replay 100 requests in <10s via `curl-cffi` with sticky proxy IP. Single highest-leverage technique for multiplying throughput after one browser solve.

**Required setup**:
- Sticky residential proxy (one IP for the duration of the cookie session)
- Pinned User-Agent (do not rotate)
- Same `curl-cffi` impersonation profile on every request (e.g. Chrome131)

**Failure modes**:
- Cookie expiry (15 min – 24 hr) → re-solve
- IP change (proxy session drops) → re-solve
- UA change (browser update) → re-solve
- TLS fingerprint change (curl-cffi version bump) → re-solve

### 4.5 Stealth infrastructure comparison

For completeness — the full list of tools T3 evaluated, with verdicts.

| Tool | Category | Defeats | Cost | Verdict |
|---|---|---|---|---|
| **`curl-cffi`** (Python wrapper for curl-impersonate) | TLS impersonation | Bypasses TLS/JA3 fingerprinting — works on LinkedIn guest API (Chrome131, $0). Cannot solve CF JS challenges on Indeed/Glassdoor/ZipRecruiter. | Free | **Highest-leverage free tool.** Required for LinkedIn Guest API. |
| **SeleniumBase UC Mode** | Stealth browser | ⚠️ Does NOT bypass CF on Indeed/Glassdoor/ZipRecruiter — all 3 return static custom block pages, not interactive Turnstile iframes. `uc_click()` has nothing to click. | Free | Documented but **not the personal-scale winner** T3 first-pass claimed. Use ZenRows instead. |
| **`undetected-chromedriver`** | Stealth browser | Functionally unmaintained as of mid-2026 (2 commits in 2026, GitHub discussion #2309 flags "no longer actively maintained"). | Free | **Use `nodriver` or `zendriver` instead.** |
| **`nodriver`** | CDP-direct, async | Author not accepting PRs; 10 mo since last commit. | Free | Slow. |
| **`zendriver`** ⭐ | Community fork of nodriver | Accepts PRs, faster fixes, async-native, CDP-direct. | Free | **Recommended for new projects Aug 2026.** |
| **`playwright-stealth`** | Playwright plugin | 5s challenge yes; Turnstile interactive no. Updated to v2.x in 2025–2026. | Free | Active. |
| **`puppeteer-extra-plugin-stealth`** | Node plugin | Reddit Apr 2024: "not maintained actively anymore". | Free | ❌ Effectively dead. Migrate to `playwright-extra`+stealth or Crawlee. |
| **`Botasaurus`** | All-in-one framework | Built-in Cloudflare bypass + human mouse; v3.2.26 on PyPI. | Free | Active (omkarcloud). Less flexible than composing libraries. |
| **`Crawlee`** (Apify) | Node/Python | Built-in stealth + proxy rotation; ~16K GitHub stars; Apify-funded. | Free | Production scraping at scale. |
| **`PyDoll`** | Python | Native reCAPTCHA v3 + Cloudflare bypass claims; ~2K stars, Mar 2025 launch. | Free | Newer alternative to nodriver/zendriver. |
| **`Scrapfly`** | SaaS | Excellent (managed); anti-scraping bypass. | Per-1K credits | Pay-per-request, "I don't want to maintain" path. |
| **ZenRows** ⭐ | SaaS API | Beats ZipRecruiter (5/5 @ 9.48s, 40 jobs/req, 0 CF challenges). Beats Glassdoor (200 OK, 977KB, 30 jobs via JSON-LD). Returns 200 on LinkedIn main SPA but hits authwall — use Guest API instead. **Indeed: INCONSISTENT** — T3 measured 3/3 timeouts; live re-validation got 200 OK with 1.64 MB in 55s. Re-validate with current API. | $19/mo B1 (45K credits, 1,800 ZipRecruiter reqs); $49/mo B2 (150K credits, 6K reqs); up to 12.5M credits/mo. Free 5K/mo. Both JS rendering + premium proxy = 25 credits/req. | **The user's paid workhorse for ZipRecruiter + Glassdoor.** |
| **ScrapingBee** | SaaS API | Bundled anti-bot; render_js + premium_proxy. | $49/mo (1K API credits), ~$0.02/page | Zero-maintenance alternative to ZenRows. |
| **Bright Data Web Unlocker** | SaaS API | Best success rate (98% per Indeed benchmark); ISO 27001; GDPR posture. | ~$3/1K successful, PAYG; $499/mo for 380K requests ($1.30/1K); residential proxies $2.50/GB. | Enterprise/personal-overkill. |
| **Oxylabs** | SaaS API | Comparable to Bright Data; enterprise SLAs. | $49/mo Scraper API; $1K/mo datasets; 1-week trial. | Useful if already an Oxylabs customer. |
| **Smartproxy / Decodo** | Proxy only | Infrastructure layer only (no CF bypass). | $2.00–$4.00/GB residential; $0.50/GB datacenter; $7.50 min. | Pair with Apify/your own scraper. |
| **IPRoyal** ⭐ | Residential proxy | Best personal-value residential proxy; non-expiring traffic; 60+ locations. | $1.75/GB bulk; $7/GB PAYG; $5.25/10GB; $4.90/50GB. | **Recommended for DIY stack at personal scale.** 1 GB lasts 5K–10K pages with cookie replay. |
| **ProxyRack** | ISP proxy | Cheapest at scale (100GB+ plans). | $0.90–$1.10/GB (USA ISP, 100–500GB/mo); $49.95/mo thread-based. | — |
| **DataImpulse** | Residential | Smaller, growing, clean IPs. | $1.50–$3.00/GB; $5 min. | — |
| **Personal VPNs (Mullvad, ProtonVPN)** | Datacenter VPN | ❌ **Does NOT bypass Cloudflare** — VPN datacenter IPs are flagged. | $5/mo | Useless for automated scraping. Fine for manual browsing + CAPTCHA solve-by-hand. |
| **2Captcha** ⭐ | CAPTCHA solver | Cloudflare Turnstile: $1.45/1K; hCaptcha: $1.45–$2.99/1K; reCAPTCHA v2: $2.99/1K; v3: $2.99/1K. Min deposit $1. 12–60s solve time. | $1 min | **Personal-scale recommended** ($1 deposit, pay-per-solve, mature Python SDK). |
| **CapSolver** | AI CAPTCHA solver | Turnstile: $0.80/1K (best AI); hCaptcha: $0.80; reCAPTCHA v2: $0.80; v3: $1.00. Min $6. 3–9s. | $6 min | **For >1K CAPTCHAs/month: switch from 2Captcha to CapSolver** (3× cheaper, 4× faster). |
| **CapMonster Cloud** | AI | Turnstile $0.60–$1.00/1K; hCaptcha $0.60; reCAPTCHA $0.60–$0.90. Min $1. 4–12s. | $1 min | — |
| **Anti-Captcha** | Human+AI | Turnstile ~$2.00/1K; Russian-based. | $1 min | Comparable to 2Captcha. |
| **NoCaptchaAI** | AI | Turnstile $0.50/1K (cheapest); 6K free solves/month included. | $5 min | — |
| **DeathByCaptcha** | Human | Turnstile $2.89/1K; reCAPTCHA v2 $1.39/1K. | $7.95 min | Old-school; pay only for correctly solved. |
| **`cf_clearance` cookie replay** | Technique | Solve once in real browser, harvest cookie + UA + IP triple, replay with `curl-cffi` for 15 min – 24 hr per session. | Free | Single highest-leverage technique for multiplying throughput after one browser solve. |
| **Supabase Edge Proxy** | AWS-edge proxy | See §4.6 below. | Free | LinkedIn-guest-API accelerator only; NOT a CF bypass. |
| **Netlify Edge Scraper** | Edge proxy | Thin edge proxy, no real anti-bot bypass. | Free | Useful for parallelizing low-stakes fetches across many Netlify edges. |

### 4.6 Supabase edge proxy verdict

The user's Supabase edge proxy (`${SUPABASE_PROXY_URL}`, Bearer `${SUPABASE_PROXY_TOKEN}`) is empirically:

- ✅ **Real per-region IP rotation** — 5 unique IPs in 5 sequential calls per region × 5 regions = 25 unique AWS AS16509 IPs confirmed. ~1k IPs/region claim plausible. Default (no `x-region`) lands on ap-northeast-2 (Seoul, KR).
- ✅ **LinkedIn guest API accelerator** — 200 OK, 263 KB, 1.22s, faster than direct `curl-cffi` due to edge cache. All 3 modes (raw/fetch/http2) work.
- ✅ **Geographic diversity** — 15 AWS regions (us-east-1, us-west-1/2, ca-central-1, sa-east-1, eu-west-1/2/3, eu-central-1/2, ap-northeast-1/2, ap-southeast-1/2, ap-south-1).
- ❌ **Cannot bypass Cloudflare on Indeed/Glassdoor/ZipRecruiter** — all 3 return 403 because AWS AS16509/AS14618 IPs are ASN-flagged by Cloudflare Bot Management.
- ⚠️ **60 req/min hard cap** — `x-ratelimit-remaining: 59` observed on every response.

**Verdict**: Supabase edge proxy is a **LinkedIn-guest-API accelerator + IP rotator for non-Cloudflare sites**. It is NOT a Cloudflare bypass. Use cases:

1. Caching layer for LinkedIn Guest API (faster than `curl-cffi` direct due to edge cache)
2. IP rotation for sites that don't use Cloudflare Bot Management (e.g. direct ATS endpoints, Jobicy, Jobtechdev)
3. Geographic diversity for testing (15 AWS regions)
4. **NOT a substitute for residential proxies** on hardened sites

At 60 req/min, full tilt = 86,400 req/day — more than enough for personal scale, not for production-scale aggregation.

### 4.7 Netlify edge scraper verdict

The user's Netlify scraper (`${NETLIFY_SCRAPER_URL}/api/scrape`, Bearer `${NETLIFY_SCRAPER_TOKEN}`) is empirically:

- Engines: `fetch`, `chrome_impersonate`, `puppeteer` (queue-only)
- Limits: 50 jobs sync, 5 concurrency sync; 500 jobs queue, 10 concurrency queue
- ❌ On Indeed: `fetch` returns 401 (Indeed authwall), `chrome_impersonate` returns status 0 (engine failed silently), `puppeteer` returns 400 (requires `queue=true`)
- ✅ On LinkedIn: `fetch` returns 200, 283 KB, real LinkedIn guest search HTML with job cards
- ❌ On LinkedIn: `chrome_impersonate` returns status 0, `puppeteer` returns 400

**Verdict**: Netlify scraper is a THIN edge proxy with NO real anti-bot bypass. Equivalent to plain `curl-cffi` from any edge location. Useful for parallelizing low-stakes fetches (LinkedIn, RSS, Atom) across many Netlify edges, but cannot replace ZenRows/SerpApi for hostile sites. Does NOT have a real headless browser behind it unless you use `puppeteer` in `queue=true` mode (untested in this session).

### 4.8 ATS-direct endpoint discovery problem

For Greenhouse, Lever, Ashby, SmartRecruiters — the public APIs are open and require no auth, BUT you need to know the customer slug. This is the "discovery problem": how do you know OpenAI uses Ashby, Stripe uses Greenhouse, Plaid uses Lever?

**Strategies** (in order of effort):

1. **Seed with a known list** — start with the top 100–500 companies you care about, probe each across all 5 ATS endpoints. Most will return 404 quickly; the few that return 200 are mapped.
2. **GitHub `Feashliaa/job-board-aggregator` dataset** — T1's `10_career_ops_deep/SUMMARY.md` calls this "the crown jewel" — a reverse-ATS discovery dataset that maps companies to their ATS.
3. **technologychecker.io, theirstack.com, enlyft.com** — paid/freemium market intelligence sources for ATS customer lists.
4. **Greenhouse partner directory** — Greenhouse publishes a partial customer list on their site.
5. **Email-domain → ATS mapping** — if you have an email like `@greenhouse.io`, the company is on Greenhouse. The `gmail-api.ts:buildGmailQuery()` pattern in T1 lists 15+ ATS domains to watch for.
6. **Brute-force slug enumeration** — try common slugs (company name lowercase, no spaces) across all ATS endpoints. Most companies use their canonical name as the slug.

This is a one-time build cost. Once you have a slug→ATS directory, you have ~80% of the way to "exhaustive tech-job capture".

### 4.9 Per-source activation cost table (consistent format)

**The unifying problem**: every ATS-direct source, every aggregator, every stealth target needs *some* pre-known input before you can pull a single job. This is the **activation cost** — distinct from the per-call cost (covered in §5). The user pointed out Workday's `Job_Posting_Site_ID` is one example; the same problem applies in different forms to *every* source. Below is the consistent table.

**Legend**:
- *Input*: what you must know before the first successful call
- *How to obtain*: the cheapest reliable way to get the input
- *Build cost*: one-time engineering effort vs. per-call recurring cost
- *Failure mode if unknown*: what happens if you guess wrong
- *WINNER path*: when there are multiple input formats, the one to use first

| Source | Input(s) required | How to obtain (cheapest first) | Build cost | Failure mode if unknown | WINNER path |
|---|---|---|---|---|---|
| **Greenhouse** | `{slug}` per company | (a) try `boards-api.greenhouse.io/v1/boards/{company-name-lowercase}/jobs?count=true`; (b) `careers.{co}.com` redirect → `boards.greenhouse.io/{slug}`; (c) Greenhouse partner directory (public list of ~7,500 customers) | One-time per company | 404 + empty `jobs[]` array (no penalty, just miss) | (a) — slug ≈ company lowercase, fastest to try first |
| **Ashby (HTML board)** ⭐ | `{slug}` per company | (a) `jobs.ashbyhq.com/{company-name-lowercase}` returns 200 + content (200 KB-300 KB) if on Ashby, ~7 KB if NOT on Ashby; (b) `careers.{co}.com` redirect → `jobs.ashbyhq.com/{slug}` | One-time per company | HTML board returns 7 KB "not found" page (size threshold = reliable detection) | (a) — slug ≈ company lowercase, ~10x faster than (b) |
| **Ashby (POST API)** | `organizationId` opaque string | Scrape the HTML board → extract `__NEXT_DATA__` or similar → find `organizationId` field (e.g. `orgrdnAKTMBYNRkKqeK`) | One-time per company + 1 extra HTTP | 401 Unauthorized (no penalty, just miss) | NOT RECOMMENDED as primary path; use only when HTML board is geo-blocked or rate-limited |
| **Lever** | `{slug}` per company, case-sensitive | (a) `api.lever.co/v0/postings/{slug}?limit=1000`; (b) `careers.{co}.com` redirect → `jobs.lever.co/{slug}`; (c) `jobs.eu.lever.co/{slug}` for EU customers | One-time per company | 404 with `{"ok":false,"error":"Document not found"}` (Plaid, Stripe, Notion, OpenAI, Anthropic all 404 — most migrated off Lever) | (a) + try both `lever.co` and `eu.lever.co` |
| **SmartRecruiters** ⭐ verified 2026-08-26 | `{slug}` per company — CASE-SENSITIVE, matches company name with proper capitalization (e.g. `ServiceNow`, `eBay`) | (a) **WINNER**: `api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset=0&status=PUBLIC` (verified: ServiceNow=549 postings); (b) slug discovery via `careers.smartrecruiters.com/{slug}` (200 + 97KB HTML = real customer; 302 = not a customer) | One-time per company | `totalFound:0` (NOT a 4xx error — endpoint works but company is not an SR customer). Verified 0-result slugs: visa, square, block, atlassian, nike, cargill, genentech, samsung, ericsson, bosch, equinix, trimble, ebay, mercadolibre, doordash, cognizant, dexcom, ihg, cbre, campingworld, vestas, equinor, ally, kroger, bayer, henkel, heineken, siemens, agco, trane, pfizer, thermofisher. The endpoint is NOT broken — slug discovery is the bottleneck. | (a) — direct postings API. Slug discovery strategy: iterate company-name-as-slug with proper capitalization, cross-reference against `careers.smartrecruiters.com/{slug}` liveness. |
| **Workable** ⭐ verified 2026-08-26 (widget + markdown fallback) | `{slug}` per company | (a) **PRIMARY**: `apply.workable.com/api/v1/widget/accounts/{slug}?details=true` (JSON, all jobs in one call, ~176KB for semios); (b) **FALLBACK** ⭐ verified 2026-08-26: `apply.workable.com/{slug}/jobs.md` (markdown table with `| Title | Department | Location | Type | Salary | Posted | Details |` rows, each row has apply URL `apply.workable.com/{slug}/jobs/view/{ID}.md`). Markdown is text-only ~1.6KB for active accounts (semios=7 rows, huggingface=7 rows; smaller than widget API 176KB because no JSON metadata, no descriptions). Accounts with no current postings return ~250-byte header-only markdown. Markdown feed is **less comprehensive than widget API** (semios widget=20 jobs vs markdown=7 — markdown appears capped at ~7 rows) but reliable when widget API 429s. (c) `careers.{co}.com` redirect → `apply.workable.com/{slug}` | One-time per company + retry policy | Cloudflare may block widget API for hours (per-tenant, transient) — fall through to markdown feed. **Verified live**: widget API `semios`=20 jobs, `huggingface`=7 jobs; markdown feed `semios`=7 rows (1.6KB), `huggingface`=7 rows (1.6KB); 13 more slugs (wise, klarna, sumup, typeform, hotjar, veed, deepgram, n26, revolut, monzo, klaviyo, laterpay, jobandtalent) returned 200 with empty `jobs[]` (account exists, no openings); 9 slugs returned 404 (slug does not exist). | (a) → fall back to (b) on 429/Cloudflare block. Serialize process-wide against `apply.workable.com`. |
| **Personio** ⭐ verified 2026-08-26 (XML + HTML fallback) | `{subdomain}.jobs.personio.de` per company | (a) `careers.{co}.com` redirect → `{slug}.jobs.personio.de`; (b) brute-force `{slug}.jobs.personio.de/xml` (DACH companies ~2000); (c) **FALLBACK** ⭐ verified 2026-08-26: `{slug}.jobs.personio.de/?language=en` (HTML, server-rendered React app with full job list embedded — verified: kiwigrid=84KB HTML, demo=82KB HTML both returned 200 with embedded jobs) when /xml is 404 OR 429-blocked | One-time per company | XML feed 404 if wrong subdomain OR domain-wide 429 (≤5 req/min global — see below). **Verified live**: XML feed `personio`=1 position, `kiwigrid`=4 positions, `demo`=4 positions (Personio's own demo tenant). HTML fallback verified: `kiwigrid`=200+84KB, `demo`=200+82KB (server-rendered job list). Domain-wide rate limit triggers on the 5th+ request in <60s across ANY subdomain — EVEN with 11s spacing, probes 3-8 ALL hit 429 (33KB HTML challenge page, NOT XML/HTML job data). | (a) — DACH-focused, slug is per-customer. **THROTTLE**: ≤3 req/min globally across ALL Personio tenants; scatter serially with ≥25s spacing per tenant (NOT 11s — the 11s spacing triggered 429 on probes 3-8). For bulk slug discovery, use distinct client IPs OR multi-hour pacing. |
| **Workday** ⚠️ | **`{tenant, instance, site}` triple** | 4 strategies (§4.3): (1) URL parsing — try `{co}.wd[1-13].myworkdayjobs.com/{site}` permutations; (2) **Playwright XHR capture** (load careers page, intercept `/wday/cxs/...` XHR, extract triple); (3) ZenRows `js_render=true` for cookie-set tenants; (4) Apify Workday actor (pre-built discovery). | **Highest one-time cost** — Playwright harness per tenant, ~5 min/tenant at scale | 405 `HTTP_405` (all 5 probed tenants confirmed) — bare curl cannot do anything without site-id | (2) **Playwright XHR capture** — most general; (4) Apify as fallback for long tail |
| **Jobvite** | `{slug}` per company | `jobs.jobvite.com/{slug}/` HTML — parse `<li class="job-listing">` | One-time per company | 404 if wrong slug | careers-redirect |
| **iCIMS** | `{slug}` per company | `careers-{slug}.icims.com/jobs` HTML | One-time per company | 404 / empty | careers-redirect |
| **BambooHR** ⚠️ verified 2026-08-26: needs real tenant discovery | `{slug}` per company | (a) **CORRECTED**: `{slug}.bamboohr.com/careers/list` (JSON `{meta, result: [{id, jobOpeningName, location, isRemote, employmentStatusLabel}]}` per T2 `bamboohr.mjs` line 66); (b) previous methodology path `/jobs/?in_iframe=1` is WRONG — returns generic marketing page when subdomain unknown; (c) `careers.{co}.com` redirect | One-time per company + slug discovery | UNVERIFIED live: 30+ tenant slug attempts (reddit, kickstarter, cloudbeds, envoy, mercury, ramp, lever, tidemark, mural, superside, bitgo, airtable, notion, canva, mailchimp, mixpanel, segment, asana, toptal, andela, superhuman, getlighthouse, sourceful, rippling, breezy, personio, figma, zapier, plus 200+ guesses) ALL returned 302 (subdomain doesn't exist) or 200+43KB (generic BambooHR marketing landing page). Slug discovery is the bottleneck — BambooHR has no public customer marketplace. Strategy: scrape bamboohr.com/customers/ (gated) OR brute-force common company-name patterns. | (a) — JSON endpoint when slug is known. T2's `_http.mjs` + `redirect:'error'` config pins hostname to tenant (SSRF protection). |
| **Recruitee / Tellent** | `{slug}` per company | `{slug}.recruitee.com` JSON API | One-time per company | 404 | careers-redirect |
| **Teamtailor** | `{slug}` per company | `{slug}.teamtailor.com` HTML | One-time per company | 404 | careers-redirect |
| **Comeet** | `{slug}` per company | `{slug}.comeet.co` JSON | One-time per company | 404 | careers-redirect |
| **Eightfold** | subdomain per company | `{co}.eightfold.ai` HTML — JS-rendered, may need ZenRows | One-time per company | 403 / JS challenge | careers-redirect + js_render if needed |
| **Phenom** | subdomain per company | per-customer subdomain — needs careers-redirect to discover | One-time per company | 404 / 403 | careers-redirect |
| **SuccessFactors (SAP)** | per-customer URL | `performancemanager.successfactors.com/careers/{slug}` — discover via redirect | One-time per company + SOAP/REST handling | 404 | careers-redirect |
| **Oracle Taleo** | per-customer URL | `#{slug}.taleo.net/careers` — discover via redirect | One-time per company | 404 | careers-redirect |
| **Cornerstone (CSOD)** | per-customer URL | `{slug}.csod.com` — discover via redirect | One-time per company | 404 | careers-redirect |
| **UKG Pro** | per-customer OAuth | UKG Pro HCM API — per-customer OAuth install | One-time + OAuth flow | 401 | N/A (skip for sourcing — HCM, not job-first) |
| **LinkedIn Guest API** | `(keyword, location)` tuple | Maintain query list: ~10 keywords ("software engineer", "frontend engineer", "data scientist", "product manager", "devops", "designer", "backend engineer", "ml engineer", "security engineer", "sre") × ~10 locations ("United States", "San Francisco", "New York", "Seattle", "Austin", "Boston", "Remote", "Los Angeles", "Chicago", "Denver") = 100 tuples → ~50k jobs/refresh | One-time list build + ongoing query expansion | Soft-block at ~1-2k req/IP/24h before 429 + rechallenge | Maintain tuple list as a yaml/json config |
| **Indeed via ZenRows/Apify** | `(keyword, location)` tuple | Same as LinkedIn guest — share the tuple list. Apify takes keyword+location+geo_id parameters. | One-time (share with LinkedIn) | Apify: 5-10% miss rate per run (90-95% success); ZenRows: inconsistent | Apify as primary, ZenRows as fallback for specific queries |
| **Adzuna** ⭐ verified 2026-08-26 | `{country, keyword, page}` triple + `app_id` + `app_key` | Free key from developer.adzuna.com (instant, no email verification); iterate 25 countries × N keywords × M pages | One-time (key + tuple list) | 401 with `{"exception":"AUTH_FAIL","display":"Authorisation failed"}` without valid key (verified); 429 above 1,000 calls/month. Public docs at `api.adzuna.com/v1/doc` return 200 unauth. | One key works for all 25 countries (country is in URL path, not in key). |
| **USAJobs** ⭐ verified 2026-08-26 | `Keyword + Authorization-Key + User-Agent(email)` | Free signup at **USAJOBS.gov** (NOT developer.usajobs.gov — that's docs only) — one-page form, instant. Use the registered account email as BOTH `User-Agent` and `Authorization-Key`. Iterate keywords for federal jobs. | One-time (signup + keyword list) | **403 Akamai Access Denied** on ALL endpoints WITHOUT a valid registered email — even with the documented `User-Agent: email` + `Authorization-Key: email` pattern, if the email is NOT registered at USAJOBS.gov, Akamai rejects before the API gateway. Verified 2026-08-26: 6 endpoint variants all 403 with dummy email. Activation is non-negotiable. | Must register at USAJOBS.gov first, then use registered email as both headers. |
| **findwork.dev** ⭐ verified 2026-08-26 | Bearer token | Free token at findwork.dev/account/api (one-click, instant) | One-time | 401 with `{"detail":"Authentication credentials were not provided."}` without token; 401 with `{"detail":"Invalid token."}` with dummy token. `/api/` root returns 200 with `{"jobs":"https://findwork.dev/api/jobs/"}` spec pointer (confirms API is live). | N/A — single key. DRF-style auth. |
| **Jooble** ⚠️ verified 2026-08-26: SKIP | JSON key per country | SKIP — 500 LIFETIME cap per key is structurally useless (keyed API itself DOES work — see §3.2 UPDATE). **ADDITIONALLY**: Cloudflare Bot Management fully enforced on the public jooble.org website — even the marketing landing page returns 403 with Ray ID (`captcha`, `cloudflare`, `blocked` signals in 5KB HTML challenge). 4 endpoint variants probed 2026-08-26, all 403. Even WITH a valid key, Cloudflare may still challenge (unverified). | N/A | N/A | SKIP this source — confirmed useless. |
| **Careerjet** ⚠️ RECLASSIFIED 2026-08-26: NOT free signup | API key as Basic-auth username + `user_ip` + `user_agent` of end user | **The `careerjet.com/partners/` page is a manual affiliate-program application form** (sales approval, NOT a free key generator). Per-country domains. Legacy RSS feed at `careerjet.com/rss/rss.html?...` is DEPRECATED (404 verified). Legacy `/search/results.html` endpoint is 404. The only working public surface is the HTML search page at `careerjet.com/search/jobs` (200, scraper-tier). | One-time (application + approval wait) | 403 / HTML page without proper auth | RECLASSIFIED: move to Tier E (approval-gated affiliate API). Drop from "free signup aggregator" tier. Use HTML scrape as fallback only — descriptions are 120-char excerpts. |
| **JSearch (RapidAPI)** ⭐ verified 2026-08-26 | `X-RapidAPI-Key` header + `X-RapidAPI-Host: jsearch.p.rapidapi.com` | Free signup at rapidapi.com → subscribe to jsearch (free tier; now measured 500 req/MONTH — §3.2/§8.1 UPDATE) | One-time | 401 with `{"message":"Invalid API key. Go to https://docs.rapidapi.com/docs/keys for more info."}` on no-key call (verified); 429 with `{"message":"Too many requests"}` on bare call (RapidAPI gateway throttling). | Free tier = 150 req/day (NOT 100 — updated from RapidAPI TOS). PRO $25/mo for 10k + $0.003 overage. |
| **HN Algolia "Who is Hiring"** | Monthly thread discovery | Find monthly Ask HN thread via `hn.algolia.com/api/v1/search_by_date?tags=story&query=who+is+hiring`; then fetch thread + parse comments (no direct job listing — extra hop) | One-time per month (cron) | No failure — just need to find thread ID | Cron the first of each month; thread posted by mod |
| **Wellfound (HTML scrape)** ⭐ verified 2026-08-26 (newly added) | `(keyword, remote_flag, page)` triple — NO auth, NO key, NO proxy | (a) HTML scrape of `wellfound.com/jobs?q={keyword}&remote={bool}` with `curl-cffi` Chrome131 impersonation; (b) HTML scrape of `wellfound.com/role/r/{role}` for category-level pulls (e.g. `software-engineer`, `product-manager`, `data-scientist`) — returns ALL listings in a category at once | One-time (HTML parser + role/keyword list) | **NONE observed** — verified 2026-08-26: HTTP 200, 246KB, 50 job markers on `/jobs?q=software+engineer&remote=true`; HTTP 200, 608KB, 40 markers on `/role/r/software-engineer`. The string "cloudflare" appears in HTML only because Cloudflare is their CDN, NOT a Turnstile challenge. Legacy `angel.co/api/v1/jobs` is 404 (decommissioned). | (a) for keyword search; (b) for role/category pulls. Pagination via `?page=N`. Tier-A activation (zero signup). |
| **Otta → WelcometotheJungle (WTTJ)** ⚠️ **RECLASSIFIED 2026-08-26: Otta decommissioned; WTTJ uses Algolia flow, NOT a per-slug REST API** | No per-slug identifier needed (Algolia search query returns full index) | (a) **WINNER path**: fetch `welcometothejungle.com/api/env` (curl-cffi Chrome131 — CloudFront blocks HK IPs) → extract `PUBLIC_ALGOLIA_APPLICATION_ID=CSEKHVMS53` + `PUBLIC_ALGOLIA_API_KEY_CLIENT=4bd8f6215d0cc52b26430765769e65a0` → POST `https://CSEKHVMS53-dsn.algolia.net/1/indexes/wttj_jobs_production_en/query` with `{"params":"query={kw}&hitsPerPage=50&page=N"}` + headers `x-algolia-application-id` + `x-algolia-api-key` + `Referer: https://www.welcometothejungle.com/`. (b) Avoid: `uk.welcometothejungle.com/jobs?query={kw}` HTML — Cloudflare Turnstile captcha served (91KB body). (c) Avoid: `wttj.com/api/public/jobs/{slug}` — DOES NOT EXIST (verified 404 for 8 slugs: welcometothejungle, doctolib, alan, ledger, qonto, swile, phaidon, mecane). (d) Avoid: `api.welcometothejungle.com/v2/jobs?organization_slug={slug}` — also 404 (verified for 3 slugs). | One-time setup: extract Algolia creds from /api/env (rotate ~monthly when WTTJ rotates keys). No per-company discovery cost — query the full index by keyword. | **Otta itself decommissioned**: `otta.com/*` 302-redirects to `uk.welcometothejungle.com/*`; `api.otta.com/v2/jobs` returns 404 with 9 bytes. T2's `wttj.mjs` provider code uses Algolia flow correctly (lines 26-72 of `track2-co/providers/wttj.mjs`). **Verified yield**: 9,896 software-engineer jobs in one query; max 1000 hits per query (Algolia standard cap), pagination via `page` param (0-indexed, 200 max pages). Sample hit includes name, organization, offices, salary, contract_type, remote, education_level, experience_level, benefits, key_missions, summary, sectors, _geoloc. | (a) — Algolia flow. Methodology rule: cache the env-extracted creds for ~24h (they're rotated periodically). Use `curl-cffi chrome131` impersonation throughout — CloudFront blocks non-browser TLS fingerprints. |
| **Remotive / Jobicy / RemoteOK / WWR / arbeitnow / TheMuse** | None (no auth, no input) | Just call the endpoint | Zero | N/A | N/A — these are the cheapest sources |
| **Jobtechdev (Sweden)** | `q=KEYWORD` only | None | Zero | N/A | N/A |
| **Crunchbase free tier (company list)** | n/a | Seed list of company names — needed as INPUT for all ATS-direct sources above | One-time build (Crunchbase scrape + Fortune 500 + Inc 5000 + YC list) | Rate-limited if too fast | The seed list is the META-INPUT — without it, no ATS-direct pull can start |
| **Levels.fyi free MCP** | `(company, role, location)` tuple | `karkir0003/levels-fyi-mcp` → `levels-fyi.fastmcp.app/mcp` (free, unauthenticated) | One-time | 200/404 per tuple | Use as salary-context signal, not as primary job source |

**The meta-activation cost**: notice that the COMPANY LIST itself is the meta-input for ALL ATS-direct sources. Without a seed list of ~50k-100k company names, you cannot begin. This is the true P0 build cost.

**Tier S of activation simplicity** (zero input needed — call directly):
- Remotive / Jobicy / RemoteOK / WWR / arbeitnow / TheMuse / Jobtechdev / HN Algolia

**Tier A of activation simplicity** (free key + tuple list):
- Adzuna / USAJobs / findwork.dev / Reed / JSearch / Careerjet / Levels.fyi MCP

**Tier B of activation simplicity** (company slug — discoverable via lowercase-name guess):
- Greenhouse / Ashby HTML board / Lever / SmartRecruiters

**Tier C of activation simplicity** (company subdomain — must redirect-discover):
- Workable / Personio / Jobvite / iCIMS / BambooHR / Recruitee / Teamtailor / Comeet / Eightfold / Phenom / SuccessFactors / Oracle Taleo / Cornerstone

**Tier D of activation simplicity** (multi-part identifier — Playwright needed):
- Workday (tenant + instance + site triple)

---

## 5. HOW MUCH: Ceilings & Rate Limits

This is the single most actionable section. Every concrete number the three repos + the live re-validation produced, organized by source.

### 5.1 Per-source ceilings table

| Source | Jobs/query cap | Rate limit | Block threshold | Cost per 1k jobs | Last validated |
|---|---|---|---|---|---|
| **LinkedIn Guest API** | ~500 per (keywords, location) query (empirically 189 jobs / 21 pages, empty at `start=525`) | Undocumented soft-block at ~1–2k req/IP/24h before HTTP 429 + authwall rechallenge | Soft-block at ~1–2k req/IP/24h | $0 | 2026-08-26 (this session) |
| **Greenhouse Job Board API** | Returns ALL jobs in one call (`per_page=500` honored but `page` doesn't paginate) | No documented rate limit; 0.5s polite delay fine | None observed | $0 | 2026-08-26 (this session) — Stripe=590, Airbnb=187 |
| **Lever Postings API** | Returns all in one call (`limit=1000` honored, `offset` doesn't paginate) | None documented | None observed; slugs case-sensitive (404 for `square`/`dropbox`/`gitlab`/`notion`/`vercel` in T3 gap-fill) | $0 | 2026-08-26 — Plaid=0 (valid slug, no openings) |
| **Ashby Job Posting API** | NO pagination — returns ALL jobs in one response (OpenAI=754 jobs / 12.4 MB; Notion=132 / 2.3 MB; Ashby=60 / 1.77 MB) | None documented; 1s polite delay for large responses | None observed; `anthropic`/`shopify` returned 404 (slug discovery problem) | $0 | 2026-08-26 — OpenAI=751 (re-validation differed from T3's 754 by 3, likely natural churn) |
| **SmartRecruiters Public Postings** | TRUE pagination: `limit` max 100, `offset` increments. `totalFound` field. | None documented | None observed; slug format non-trivial (IBM/Visa returned 404 in re-validation — slug pattern TBD) | $0 | 2026-08-26 — SmartRecruiters slug=8 jobs |
| **Remotive** | No hard cap documented; 24-hour delay baked in (ToS forbids resubmission) | ToS "max 4 calls/day" requested | None observed | $0 | 2026-08-26 — 18 jobs today (low; T1 also saw low) |
| **Jobicy** | No hard cap documented | None | None observed | $0 | 2026-08-26 |
| **TheMuse** | 407,949 total jobs. Paginated. | None documented | None observed | $0 | 2026-08-26 |
| **RemoteOK** | No hard cap | None | None observed | $0 | 2026-08-26 — 100 items (first is metadata) |
| **WeWorkRemotely** | RSS, 893 KB response | None | JSON endpoint returns 403 (RSS works) | $0 | 2026-08-26 — 90 `<item>` tags |
| **Arbeitnow** | 175 jobs in cache (must iterate ALL 176, not first 40) | None | None | $0 | 2026-08-26 — 175 jobs |
| **Jobtechdev** | Real-time, paginated | None | None | $0 | 2026-08-26 |
| **JobDataAPI.com (root only)** | 6,814,463 jobs visible at root (filtering requires API key) | None at root | Filtering gated | $0 (root only) | 2026-08-26 |
| **HN Algolia "Who is Hiring"** | N/A (story search results, not jobs; need to fetch thread + parse comments) | None | None | $0 | 2026-08-26 |
| **Adzuna free tier** | Per-call cap depends on endpoint | **1,000 calls/month** free | None observed | $0 (within free tier) | T3 probed; needs live re-validation with key |
| **JSearch (RapidAPI)** | 100 req/mo on free tier (superseded: measured 500/mo — §8.1) | 100 req/mo free (superseded: 500/mo) | None observed | $0 (within free tier) | NOT directly probed in T3 or this session |
| **USAJobs** | Federal gov jobs only | Free, no documented cap | Akamai perimeter — bare curl returns 403 | $0 (with key) | 2026-08-26 — bare curl returned 403 (auth required) |
| **findwork.dev** | Free tier 5 req/day claimed (unverified) | 5 req/day free | None observed | $0 (within free tier) | NOT directly probed in this session |
| **Reed.co.uk** | UK jobs only | Free with registration | None | $0 | NOT directly probed in T3 or this session |
| **Careerjet** | Hard cap ~1,100 results/search (`page` max 10, `page_size` max 100, `offset` max 999) | None | None | $0 (publisher program) | T3 probed |
| **Jooble** | 500 requests **LIFETIME cap per key** (absolute, NOT monthly) | 500 lifetime | Cloudflare-protected — bare curl of `/api/about` returned 403 | $0 (worthless) | 2026-08-26 — 403 confirmed |
| **ZenRows on ZipRecruiter** | 40 jobs/req | 1,800 req/mo at B1 ($19/mo, 45K credits); 6,000 req/mo at B2 ($49/mo, 150K credits) | 0 CF challenges in 5 sequential requests; unverified at 2M+ requests | ~$0.0004/job at B1 | 2026-08-25 (T3's gap_fill test) |
| **ZenRows on Glassdoor** | 30 jobs/req (via JSON-LD ItemList) | Same credit model | 200 OK; unverified at scale | ~$0.0005/job at B1 | 2026-08-25 (T3) |
| **ZenRows on LinkedIn** | N/A (hits authwall — use Guest API instead) | Same | 200 OK but no incremental jobs | N/A | 2026-08-26 (this session) |
| **ZenRows on Indeed** ⚠️ | TBD | TBD | **INCONSISTENT** — T3 measured 3/3 timeouts (100–164s); live re-validation got 200 OK with 1.64 MB content in 55s | TBD | 2026-08-26 (this session) — needs re-validation with current ZenRows API |
| **Supabase edge proxy** | N/A (proxy, not job source) | **60 req/min hard cap** | Cannot bypass CF on Indeed/Glassdoor/ZipRecruiter (AWS AS16509 IPs flagged) | $0 (free) | 2026-08-26 (this session) — 44 calls |
| **Apify Indeed scraper** | Per-result pricing | $5 free trial covers 5K–20K results; $0.25–$1/1k after | 90–95% success rate | **$0.25–$1/1k** | T3 literature |
| **Netlify edge scraper** | N/A (thin proxy) | 50 jobs sync, 5 concurrency sync; 500 jobs queue, 10 concurrency queue | No anti-bot bypass | $0 (free) | 2026-08-26 (this session) — 6 calls |
| **cf_clearance cookie** | N/A (technique) | 15 min – 24 hr per session, bound to (IP, UA, TLS-fp) triple | Invalidated if any of the triple changes | $0 + cost of one browser solve | T3 literature |
| **Bright Data Web Unlocker** | N/A | ~$3/1K successful, PAYG; $499/mo for 380K requests ($1.30/1K) | 98% success rate (Indeed benchmark) | ~$1.30/1k at volume | T3 literature |
| **Indeed (datacenter IP)** | 0 — blocks on 2nd request | Blocks on 2nd request | Hard block; "Additional Verification Required" page | $0 (but yields nothing) | 2026-08-26 (this session) — HK IP baseline |
| **Glassdoor (datacenter IP)** | 0 — 403 "Humans Only" hard wall | Blocks immediately on datacenter IP | Hard wall after 3–5 req with `undetected-chromedriver` | $0 (but yields nothing) | 2026-08-26 — HK IP baseline 403 |
| **ZipRecruiter (datacenter IP)** | ~50 req/datacenter-IP/hour before hard block | ~50 req/IP/hour | Hard block; JSON `{"error":"forbidden cf-waf"}` | $0 (but yields nothing) | T3 literature |
| **Workday CXS API** | Depends on tenant (5 probed tenants all returned 405 with bare curl; need site-ID) | None documented | None observed (once site-ID known) | $0 | 2026-08-25 (T3) |
| **Workday DNS sinkhole** | N/A | N/A | `wd1/wd3/wd5.myworkdayjobs.com` parent returns 127.0.0.1 via DoH to dns.google (deliberate anti-scraping). Per-tenant subdomains resolve normally. | N/A | T3 confirmed |

### 5.2 Per-IP and per-fingerprint ceilings (synthesis)

| Layer | Ceiling | Implication |
|---|---|---|
| **IP rotation volume** | Supabase edge proxy gives ~1k IPs/region × 15 regions = ~15k AWS AS16509 IPs, but all flagged by CF/Akamai. IPRoyal residential: ~5K–10K pages per GB with cookie replay. | For non-hardened sites, IP rotation gets you ~15k requests before you'd need to recycle. For hardened sites, residential is required; datacenter won't work. |
| **TLS fingerprint** | `curl-cffi` Chrome131 impersonation defeats JA3 blocklists. Rotates per-request if you change the `impersonate` param. | JA3 is no longer the bottleneck on most sites; the bottleneck is JS challenge + IP reputation. |
| **cf_clearance cookie** | 15 min – 24 hr per session, bound to (IP, UA, TLS-fp) triple. | Solve once, replay 100s of requests in <10s. Highest-leverage technique. |
| **Cloudflare Turnstile** | 2Captcha $1.45/1K, 12–60s solve; CapSolver $0.80/1K, 3–9s solve. | For >1K CAPTCHAs/month, switch from 2Captcha to CapSolver (3× cheaper, 4× faster). |
| **Per-target sustained scale** | ZenRows on ZipRecruiter: 5/5 success in 5 sequential reqs; unverified at 2M+ requests. | Monitor for fingerprint blocking at production scale; the 5-req test is too small to draw conclusions. |
| **DNS pacing** | T2's `_dns-cache.mjs` token-bucket: 400 lookups/min, burst 20, 5min TTL, 30s negative TTL on resolver failures. In-flight misses are coalesced. | Designed to survive Pi-hole's 1000/min default. Adopt wholesale. |
| **Retry-After honoring** | T2's `withRetry`: 2 retries, 500ms base delay doubling, 8s ceiling minus 250ms jitter. `Retry-After` honored but CLAMPED to `maxDelayMs * 4`. | A hostile `Retry-After: 86400` cannot stall a sweep. Adopt verbatim. |
| **Per-provider max_pages safety caps** | T2 hardcodes per-provider: eightfold=200, workday=100, icims=30, successfactors=25, etc. | Prevents a misbehaving tenant from infinite-looping the scanner. Adopt verbatim. |

### 5.3 Cost-tier stack (the user's own decision tree from T3's SKILL.md §10)

| Tier | Cost | Coverage | What's added vs. tier below | What's missing |
|---|---|---|---|---|
| **$0/mo free DIY** | $0 | ~50–100k jobs/day, tech-heavy | LinkedIn Guest + Greenhouse/Lever/Ashby/SmartRecruiters + Remotive/Jobicy/RemoteOK/WWR + Jobtechdev | Indeed, Glassdoor, ZipRecruiter, Workday |
| **$0–10/mo + Apify** | $0–10 | Above + Indeed (90–95% via Apify) | Indeed (`curious_coder/indeed-scraper`, $0.25–1/1k) | Glassdoor, ZipRecruiter, Workday partner program |
| **$19–49/mo + ZenRows** | $19–49 | Above + ZipRecruiter + Glassdoor | 1,800 ZenRows reqs × 30 jobs = ~54k jobs/mo from these two boards alone | Workday partner program, broad aggregator |
| **$50–150/mo production** | $50–150 | Above + TheirStack $49–$240/mo | ~500k–1M jobs/mo with multi-source redundancy | Strongest legal posture, hourly push |
| **$500+/mo enterprise** | $500+ | Above + Bright Data Web Unlocker | ~1M–5M jobs/mo with strongest legal posture | — (this is the ceiling) |

**What NEVER to use** (per SKILL.md §10):

- SeleniumBase UC Mode for Cloudflare (doesn't work — verified hands-on in this session)
- Personal VPN for CF bypass (datacenter IPs flagged — verified hands-on)
- Building your own Indeed scraper (Apify is cheaper than engineering time)
- TheirStack/Coresignal for personal use (overkill — free ATS APIs cover 80% of needs)
- Jooble (500 lifetime req cap per key is useless for any real product)
- Careerjet for AI training or bulk ingestion (descriptions are 120-char excerpts, URLs route through `jobviewtrack.com` tracking redirects)
- Yahoo BOSS Jobs API (discontinued 2016)
- Google Cloud Talent Solution (NOT an aggregator — it's a search/matching API for your own corpus)
- Indeed Publisher API (killed 2023, never replaced)
- LinkedIn Job Posting API (not accepting new partnerships; only POST jobs, not browse)
- Trovit, Mitula, Jobeleon, Jobtome (defunct or commercially inaccessible)

---

## 6. WHAT STRATEGY: Hybrid Trust-Scored Posture

### 6.1 The architectural recommendation

A **layered hybrid** with **per-source + per-job trust scoring**. Five layers, each with its own cadence and cost tolerance.

#### Layer 1 — Always-on free (daily poll)

- Greenhouse + Lever + Ashby + SmartRecruiters ATS-direct (public, no-auth, returns all jobs per slug in one call)
- LinkedIn Guest API (free, ~500 jobs per query, ~1–2k req/IP/24h soft-block)
- Remotive + Jobicy + RemoteOK + WWR + arbeitnow + TheMuse (free, no-auth aggregators)
- Jobtechdev (Swedish gov open data)
- HN "Who is Hiring" thread (monthly, ~1–3k real job posts)
- Workday CXS API (free, AFTER per-tenant site-ID discovery — one-time build cost)

**Cost**: $0. **Coverage**: ~50–100k jobs/day, tech-heavy. **Cadence**: daily poll. **Ops**: T2's DNS-pacing (400/min) + Retry-After honoring + per-provider max_pages.

#### Layer 2 — Free with key (daily poll)

- Adzuna (1,000 calls/month free; UK/Western Europe strong)
- USAJobs (free, US federal jobs)
- findwork.dev (free tier 5 req/day claimed — re-verify)
- Reed.co.uk (free, UK jobs)
- Careerjet (free publisher program, ~1,100 results/search cap, 120-char excerpts — useful only for headline signal, not full JD)
- JSearch (superseded: user-measured 500 req/mo on free tier — §8.1 UPDATE)

**SKIP**: Jooble (500 LIFETIME cap per key is structurally useless).

**Cost**: $0. **Coverage**: adds US federal + UK + Adzuna's 16 countries. **Cadence**: daily poll. **Ops**: token-bucket per API key.

#### Layer 3 — Paid scraping-as-a-service (weekly poll)

- ZenRows for ZipRecruiter + Glassdoor (25 credits/req, $19–49/mo, ~54k jobs/mo from these two)
- Apify `curious_coder/indeed-scraper` for Indeed ($0.25–1/1k results, 90–95% success)
- Optional DIY alternative: IPRoyal residential proxy ($1.75–$7/GB) + 2Captcha ($1.45/1K Turnstile) — for users who want full control

**Cost**: $19–49/mo. **Coverage**: adds the 3 hardened US-centric boards. **Cadence**: weekly poll (job postings on these boards stay live 30+ days, weekly is sufficient for personal scale; daily if running alerts). **Ops**: monitor for fingerprint blocking at scale.

#### Layer 4 — Paid aggregator (weekly poll, only if personal scale grows)

- TheirStack $49–$240/mo (best $/job ratio, 225M+ jobs, 195 countries, 1-min refresh)
- Or Techmap $1/1K jobs API (best bulk/international option)
- Or Coresignal $49/mo Starter (best for LinkedIn depth)

**Cost**: $50–150/mo. **Coverage**: ~500k–1M jobs/mo with multi-source redundancy. **Cadence**: weekly poll. **Ops**: adopt T2's per-source trust score signals.

#### Layer 5 — Partner program (hourly push, future)

- **Ashby Dedicated Partner Job Feed** — the ONLY ATS offering a unified feed of all opted-in customers' postings in one JSON/XML schema, hourly. Email `integrations@ashbyhq.com`, 2–4 weeks to provision. Customers include OpenAI, Shopify, Anthropic, Notion, Vercel.

**Cost**: partnership negotiation, no public pricing. **Coverage**: ~3,000 tech/AI companies, hourly freshness. **Cadence**: hourly push. **Ops**: this is the single highest-leverage single integration in the entire methodology.

### 6.2 Per-source + per-job trust scoring

Adopt T2's 4-rule per-JOB validator verbatim:

| Rule | Penalty | Trigger |
|---|---|---|
| `invalid_url` | −50 | URL is not http/https, or unparseable |
| `missing_apply_url` | −40 | No apply URL present |
| `suspicious_domain` | −25 | Domain in blocklist: `bit.ly`, `tinyurl.com`, `t.co`, `forms.gle`, `goo.gl`, `shorturl.at`, `rebrand.ly`, `cutt.ly` |
| `company_domain_mismatch` | −15 | Company name doesn't match ATS host (with NFD+ASCII-fold for `Société Générale` → `societegenerale.com`); ATS allowlist of 16 hosts: greenhouse.io, ashbyhq.com, lever.co, workday.com, smartrecruiters.com, jobvite.com, myworkdayjobs.com, recruitee.com, workable.com, icims.com, taleo.net, applytojob.com, breezy.hr, jazz.co, bamboohr.com, teamtailor.com |

Jobs are **never dropped — only flagged**. `trustScore` 0–100, `trustLevel`: high (≥90) / medium (≥60) / low (<60).

**Add a new per-SOURCE trust score** (not in T2):

| Signal | Weight | Why |
|---|---|---|
| **Completeness** — does the source return full JD text, structured fields (title, location, salary, work-mode), and an apply URL? | 30% | Sources that return 120-char excerpts (Careerjet) or no apply URL (some scrapers) are less trustworthy. |
| **Latency** — p50/p95 response time | 15% | Fast sources are more reliable for daily polling. |
| **Stability** — success rate over the last N polls | 25% | A source that intermittently 403s is less trustworthy than one that consistently 200s. |
| **ToS-clarity** — does the source explicitly permit programmatic access? | 20% | Public APIs (Greenhouse, Lever, Ashby) explicitly permit; scraped sites (LinkedIn, Indeed) explicitly forbid. |
| **Coverage breadth** — how many distinct jobs/companies does the source uniquely contribute? | 10% | A source that only adds 50 unique jobs/day is less valuable than one that adds 5,000. |

Per-source `sourceTrustScore` 0–100, refreshed weekly. Sources below 60 are flagged for review; below 40 are paused.

### 6.3 Operational cadence

| Layer | Cadence | Reason |
|---|---|---|
| Layer 1 (free, daily) | Daily poll | Free APIs are cheap to call; daily catches new postings within 24h |
| Layer 2 (free with key, daily) | Daily poll | Same as above |
| Layer 3 (paid scraping, weekly) | Weekly poll | Job postings on Indeed/ZipRecruiter/Glassdoor stay live 30+ days; weekly is sufficient for personal scale. Switch to daily if running alerts. |
| Layer 4 (paid aggregator, weekly) | Weekly poll | TheirStack's 1-min freshness is overkill for personal scale; weekly poll captures the same jobs at 1/10,000th the API calls |
| Layer 5 (partner program, hourly) | Hourly push | Ashby's feed pushes; we just receive |

### 6.4 Operational primitives to adopt from T2 (wholesale)

- **DNS-pacing** — token-bucket at 400 lookups/min, burst 20, 5min positive TTL, 30s negative TTL on resolver failures `ENOTIMP`/`EREFUSED`/`ESERVFAIL`/`EAI_AGAIN`. In-flight misses are coalesced. Opt-out via `CAREER_OPS_NO_DNS_CACHE=1`.
- **Retry-After honoring with clamp** — 2 retries default, 500ms base delay doubling, 8s ceiling minus 250ms jitter. `Retry-After` honored but clamped to `maxDelayMs * 4` so a hostile `Retry-After: 86400` cannot stall a sweep.
- **Per-provider `max_pages` safety caps** — eightfold=200, workday=100, icims=30, successfactors=25. Prevents a misbehaving tenant from infinite-looping the scanner.
- **SSRF allowlist per provider** — e.g. `ALLOWED_GREENHOUSE_HOSTS`. Plus mandatory `redirect: 'error'` so a server redirect can't pivot to a private IP.
- **Per-portal liveness checks** — 5-script operational health layer (`liveness-api.mjs`, `liveness-core.mjs`, `check-liveness.mjs`, `verify-portals.mjs`, `validate-portals.mjs`, `portal-health-lock.mjs`) reuses the provider registry to detect dead/retired ATS tenants and per-portal outages. Lock-serialized.
- **Fuzzy repost detection** (`detect-reposts.mjs`, 526 lines) — reads scan history, groups by company, fuzzy-matches role titles via `roleFuzzyMatch`, flags 2+ postings of same company+role with different URLs within a 90-day window.
- **Cross-ATS fingerprint dedup** (`merge-tracker.mjs`, 1362 lines; `dedup-tracker.mjs`, 457 lines; `fingerprint-core.mjs` with `findCrossListings`; `url-key.mjs` URL normalization) — URL-based dedup is the scan-history key; cross-listing detection via fingerprint.
- **Per-JOB trust score** (4-rule validator, see §6.2 above).

### 6.5 Per-objective decision matrix: WINNER + redundant set + dedup rule

This is the strategy layer applied per capture objective. The user's question — "when there's a clear winner, pick it; when it's a crap-shoot, list the redundant set + dedup strategy" — answered concretely.

**Format**: for each objective, name (a) the single WINNER path when one exists; (b) the redundant set when no single source suffices; (c) the cross-source dedup precedence rule.

#### Objective A — "All US large-company tech jobs"
- **WINNER**: **Greenhouse Job Board API** — highest-volume single ATS for tech companies, no auth, no proxy, returns all jobs per slug in one call. Confirmed Stripe=590, Airbnb=187, Pinterest=216, Coinbase=175, Databricks=824, Anthropic=545 (2026-08-26 self-validation).
- **Redundant set needed**: NO single ATS captures all large companies. Need Greenhouse + Ashby + Lever + Workable + Personio + Workday + SmartRecruiters (the "Big 7 ATS") in parallel. Each covers a different customer base — none is a subset of another.
- **Dedup rule**: When the same `(normalized_company, normalized_title, normalized_location)` tuple appears in 2+ ATSs → keep the one whose slug returns the LARGEST job count for that company (likely the company's CURRENT primary ATS); discard smaller-count copies as stale mirrors. Companies migrate ATS every ~2-3 years; the smaller count is the pre-migration cache.

#### Objective B — "All US startup / scale-up tech jobs"
- **WINNER**: **Ashby HTML board** — newer companies cluster on Ashby (founded 2018, popular post-2020). Slug = company lowercase (predictable, no redirect-discovery needed).
- **Redundant set**: Ashby + Lever + Greenhouse (the three "modern" ATS). Personio (DACH startups). Workable (mid-market intl).
- **Dedup rule**: same as A — largest-count wins.

#### Objective C — "All US federal government jobs"
- **WINNER**: **USAJobs** with `User-Agent: your@email.com` + `Authorization-Key: <free-key>`. The only source. Free, no documented cap.
- **Redundant set**: NONE needed. USAJobs is the source of truth for US federal.
- **Dedup rule**: N/A — single source.

#### Objective D — "All US remote jobs" — TRUE CRAP-SHOOT
- **WINNER**: NONE — no single source covers all remote jobs.
- **Redundant set** (minimum to collectively push coverage):
  1. **RemoteOK** `/api` — ~100 jobs, curated remote-only, free
  2. **Remotive** `/api/remote-jobs` — ~5k jobs, remote-only
  3. **WeWorkRemotely** `/remote-jobs.rss` — ~90 items
  4. **Arbeitnow** `/api/job-board-api.json` — ~175 jobs, EU-tilted but has remote
  5. **Jobicy** `/api/v2/remote-jobs` — remote-only, better ToS than Remotive
  6. **TheMuse** `/api/public/jobs` — 407k total, filter `remote` client-side
  7. **HN Algolia "Who is Hiring"** — monthly thread, ~1-3k real remote posts/month
  8. **LinkedIn Guest API** with `location=Remote` — ~500 jobs per keyword tuple (cap), free
  9. **ATS-direct Layer 1** with work-mode filter where supported (Greenhouse, Ashby, Lever, Workable, Personio all expose `remote`/`hybrid`/`on-site` flag in job metadata)
- **Dedup rule**: precedence — (1) ATS-direct with `remote` flag > (2) LinkedIn guest `location=Remote` > (3) free remote-only aggregators (RemoteOK/Remotive/WWR/Jobicy) > (4) general aggregators (Arbeitnow/TheMuse). Tuple match key = `(normalized_company, normalized_title, location_key='REMOTE')` — collapse all remote variants ("Remote", "Remote, US", "Remote, United States", "Work from anywhere") into a single `REMOTE` location key for matching.

#### Objective E — "All Indeed-hosted US jobs"
- **WINNER**: **Apify `curious_coder/indeed-scraper`** ($0.25-1/1k results, 90-95% success). Cheaper than engineering a DIY scraper.
- **Redundant fallback**: **ZenRows on Indeed** with `js_render=true&premium_proxy=true&proxy_country=us&wait=5000` — VERIFIED 2026-08-26 to return 200 + 2.1 MB content with 19 job markers in 11s. Use as fallback for queries Apify misses or for ad-hoc single-company pulls.
- **Dedup rule**: When the same job appears in both Indeed (Apify) and the company's own ATS (Layer 1) → **DROP the Indeed copy**. Indeed is the aggregator; the company's ATS is the source of truth. Always.

#### Objective F — "All LinkedIn-hosted US jobs"
- **WINNER**: **LinkedIn Guest API** `seeMoreJobPostings/search` endpoint with `curl-cffi` Chrome131 impersonation. Free, no proxy, no captcha. ~500 jobs per (kw, loc) query.
- **Redundant**: NONE for LinkedIn-specific jobs. LinkedIn is the source.
- **Dedup rule**: When the same job appears in both LinkedIn guest and the company's own ATS → **DROP the LinkedIn copy**. Same rule as Indeed — company ATS wins.

#### Objective G — "All Glassdoor-hosted US jobs"
- **WINNER**: NONE that works reliably at free tier. **ZenRows returns 200 BUT page contains Cloudflare challenge text** (T5 confirmed; my re-validation confirmed) — ZenRows bypasses the HTTP 403 but the resulting HTML is the interstitial, not real Glassdoor content.
- **Redundant set needed** (when Glassdoor coverage is critical):
  1. ZenRows premium_proxy + js_render + captcha solver (2Captcha or CapSolver) — partial coverage, ~$0.001-0.003/job at volume
  2. Bright Data Web Unlocker ($3/1K successful, 98% success) — most reliable, but $499/mo minimum
  3. Apify Glassdoor scraper actor — pay-per-result
- **Dedup rule**: Most companies that post on Glassdoor ALSO post on their own ATS — Layer 1 covers ~80% of Glassdoor-listed jobs without ever touching Glassdoor. **Practical verdict: SKIP Glassdoor entirely** unless a specific company only publishes there (rare). Add a 30-day check: if a company's ATS pull returns 0 jobs but Glassdoor shows listings → flag for manual investigation.

#### Objective H — "Global coverage (US + EU + APAC + Remote-eligible)"
- **WINNER**: **WTTJ Algolia flow** for EU/FR coverage (newly verified 2026-08-26 — 9,896 software-engineer jobs in one query, ~50-100k total across all roles, no auth no key no proxy, just curl-cffi chrome131 + Algolia). Combined with **Greenhouse+Ashby+Lever for US/global**, **Personio for DACH**, **Arbeitsagentur for DE**, and **JobStreet/Glints for SEA**, this gives comprehensive global coverage without ANY paid aggregator.
- **Redundant set** (the full layered stack, ordered by trust + per-region WINNER):
  - **Layer 1 ATS-direct** (per region) — WINNER marked with ⭐:
    - **US/global WINNER**: ⭐ **Greenhouse** (verified Stripe=590, Databricks=824, Anthropic=545) + Ashby (verified OpenAI/Ramp/Notion) + Lever (shrunk; secondary) + SmartRecruiters (verified ServiceNow=549) + Workable (verified semios=20, huggingface=7) + Workday (4-strategy discovery) + iCIMS, Jobvite, BambooHR (needs slug discovery), Recruitee, Teamtailor, Comeet, Eightfold, Phenom, OracleCloud, SuccessFactors, CSOD
    - **EU WINNER**: ⭐ **WTTJ Algolia flow** (newly verified 9,896 software-engineer jobs in one query, FR/EU focus, formerly WelcometotheJungle, also acquired Otta) + ⭐ **Personio** (verified kiwigrid=4, personio=1, demo=4, DACH-focused with HTML fallback) + Arbeitsagentur (DE gov), VDAB (BE gov), NoFluffJobs/JustJoin/SolidJobs (PL), Deutsche Bahn/Rheinmetall/TKMS/Beesite/Softgarden (DE), Manfred (FR/EU), Joinup (CH)
    - **APAC**: Yourator (TW), Senjob (SN), JobStreet/Glints (SEA), Alibaba/Tencent/Meituan (CN)
    - Company-direct: Amazon.jobs, IBM, Dassault, OracleCloud
  - **Layer 2 free aggregators**: RemoteOK + Remotive + WWR + arbeitnow + Jobicy + TheMuse + Jobtechdev + HN Algolia
  - **Layer 2 free-with-key**: Adzuna (16 countries) + USAJobs (US federal) + Reed (UK) + Findwork (low volume)
  - **Layer 3 paid scraping**: LinkedIn Guest API (free, ~500/query) + Apify Indeed ($0.25-1/1k) + ZenRows Glassdoor/ZipRecruiter ($19-49/mo)
- **Dedup rule** — global precedence ladder (highest trust → lowest):
  1. **Company's own ATS** (Layer 1) — TRUST 10, source of truth
  2. **Regional ATS** (Layer 1 EU/APAC) — TRUST 10, source of truth for that region
  3. **WTTJ Algolia** — TRUST 9 (full Algolia schema with salary/benefits/sectors; high signal, EU focus)
  4. **LinkedIn Guest API** — TRUST 7 (real, but possible schema drift; LinkedIn is itself an aggregator)
  5. **Indeed via Apify** — TRUST 6 (parsed from HTML; Indeed is an aggregator)
  6. **Adzuna** — TRUST 5 (aggregator with paid firehose; reasonable quality)
  7. **ZipRecruiter via ZenRows** — TRUST 5 (aggregator; same level as Adzuna)
  8. **Glassdoor via ZenRows** — TRUST 4 (interstitial risk; verify content)
  9. **Careerjet** — TRUST 3 (120-char descriptions; for AI/bulk ingestion, drop)
  10. **Free remote-only aggregators** (RemoteOK/Remotive/WWR/Jobicy/TheMuse) — TRUST 3 (curated; small volume)
  11. **Findwork** — TRUST 1 (re-publishes Tier A free aggregators; useless when those are already pulled)
- **Tuple normalization rules** (for cross-source matching):
  - `normalized_company`: lowercase; strip "Inc/LLC/Corp/Ltd/GmbH/AG/SE" suffixes; strip punctuation; alias common variants ("Meta Platforms" → "Meta"; "Alphabet" → "Google"; "Compagnie Financière" → "Compagnie Financiere" via NFD+ASCII-fold)
  - `normalized_title`: lowercase; strip seniority prefix ("Senior/Staff/Principal/Junior/Entry/Lead"); normalize "Engineer/Eng" aliases; normalize "Sr" → "Senior"; drop trailing "(Remote)" / "(Hybrid)" qualifiers (move to work-mode field)
  - `normalized_location`: extract (city, country); collapse remote variants into single `REMOTE` key for matching purposes only (preserve the actual location string in the kept row)
- **Ghost-job detection** (per Layer 1 vs Layer 2/3 mismatch):
  - If `(company, title)` appears in 2+ aggregators (Layer 2/3) but NEVER in the company's own ATS over a 30-day window, AND posting date is >30 days old → flag `ghost_candidate=true`. Exclude from primary index, keep in cold storage for re-validation.
  - If `(company, title)` exists in the company's own ATS but ALL aggregators show older `posted_at` → likely a real posting the aggregators haven't caught up on; trust the ATS date.
  - If a single company has >50 open jobs at one moment across 5+ ATSs but no clear "primary ATS" (all return similar counts) → likely a multi-ATS posting strategy (real); if only 1 ATS returns jobs and others return 0 → company migrated; re-discover slug.

#### Objective I — "A specific company's jobs" (single-company lookup)
- **WINNER**: Look up company in the slug→ATS directory; call that single ATS. NO stealth, no aggregator.
- **Redundant fallback**: if the company is NOT in the directory:
  1. Probe Greenhouse `boards-api.greenhouse.io/v1/boards/{slug}/jobs?count=true` (slug = company lowercase)
  2. Probe Ashby `jobs.ashbyhq.com/{slug}` (HTML size > 50 KB = on Ashby)
  3. Probe Lever `api.lever.co/v0/postings/{slug}?limit=1000`
  4. Probe SmartRecruiters `api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset=0&status=PUBLIC` (CORRECTED endpoint — verified 2026-08-26 with ServiceNow slug = 549 postings; previous path `/public-posting-api/api-v1/companies/{slug}/jobs` was WRONG)
  5. Probe Workable `apply.workable.com/api/v1/widget/accounts/{slug}?details=true`
  6. Probe Personio `{slug}.jobs.personio.de/xml`
  7. Probe Workday: `careers.{co}.com` redirect → tenant.instance.myworkdayjobs.com/site (Playwright XHR capture)
  8. If all fail → `careers.{co}.com` likely custom HTML; scrape with curl-cffi chrome131 (low yield expected).
- **Dedup rule**: N/A — single source.

### 6.6 Categorization status (what's done, what's not)

| Feature | T2 status | Notes |
|---|---|---|
| **Seniority inference** | ✅ `classify-tier.mjs` (232 lines) | Weighted keyword regex, 4 tiers (`intern`/`entry`/`mid`/`senior`), default `mid` for unknown. L4/L5=mid, III/IV/V=senior, chief/vp/director/principal/staff/lead=senior. |
| **Sector inference** | ❌ **GAP** | No discrete module. Grep for `\bsector\b` in *.mjs returned zero hits. Implicit tagging only via `profile.yml` archetypes, not automated JD→sector. **This is the one categorization axis still requiring either an LLM pass or a hand-curated company→sector dictionary.** |
| **Salary normalization** | ✅ `salary-gap.mjs` (694 lines), `test-salary-filter.mjs` (593 lines) | Trust-tier fold: `actual`: contract > offer-letter > recruiter-verbal > user. Per (tracker#, type), highest tier wins, then latest date. Four observation types: advertised / desired / actual / stated. |
| **Work-mode** | ⚠️ partial | Inline per-provider (greenhouse, remotli, getro, echojobs). Per-provider normalization of `hybrid`/`in-office`/`distributed`/`remote`/`flexible` tokens. No central work-mode extractor. |
| **Skills extraction** | ✅ `skill-extract.mjs` (217 lines), `jd-skill-gap.mjs` (927 lines) | Hardcoded ~80-token vocabulary (languages/frameworks/datastores/cloud/AI/certifications incl. PMP/PRINCE2/ITIL/CISSP). Canonicalization map (k8s→Kubernetes). Case-sensitive special handling for `Go` and `SAFe`. Zero-LLM, regex-only. |

### 6.7 Operational features status

| Feature | T2 status | Notes |
|---|---|---|
| **Cron** | ⚠️ documented only (`docs/AUTOMATION.md`) | T2 ships no scheduler. AUTOMATION.md gives crontab/launchd/Windows-Task-Scheduler recipes. No `.github/workflows/*.yml` schedules `scan.mjs`. `docker-compose.yml` is dev-only. **The methodology doc's operationalization chapter must call out that scheduling is the user's OS responsibility (or a new container must be built).** |
| **Alerts** | ⚠️ partial | `reply-watch.mjs`, `agent-inbox.mjs` (210 lines), `weekly-digest.mjs` (714 lines), `plugins-registry/linkedin-alerts.json`, `plugins-registry/outlook-interviews.json`. Downstream alerting layer exists. **No real-time "new posting matches profile X" alerting wired up** — T2 just appends to `data/pipeline.md` and leaves consumption to the user / a scheduled triage prompt. |
| **Ghost-job detection** | ✅ `detect-reposts.mjs` (526 lines) | Fuzzy repost detection within 90-day window. |
| **Mass-posting dedup** | ✅ `merge-tracker.mjs` (1362 lines), `dedup-tracker.mjs` (457 lines), `fingerprint-core.mjs` with `findCrossListings`, `url-key.mjs` | URL-based dedup + cross-ATS fingerprint. |

### 6.8 What NEVER to do (consolidated from T3 + this session)

1. **SeleniumBase UC Mode for Cloudflare** — does NOT bypass CF on Indeed/Glassdoor/ZipRecruiter (static custom block pages, not interactive Turnstile). Verified hands-on this session.
2. **Personal VPN for CF bypass** — datacenter IPs flagged by CF. Useless for automated scraping. Verified hands-on this session.
3. **Building your own Indeed scraper** — Apify is cheaper than engineering time.
4. **TheirStack/Coresignal for personal use** — overkill; free ATS APIs cover 80% of needs.
5. **Jooble** — 500 LIFETIME cap per key is structurally useless.
6. **Careerjet for AI training or bulk ingestion** — descriptions are 120-char excerpts, URLs route through `jobviewtrack.com` tracking redirects.
7. **Yahoo BOSS Jobs API** — discontinued 2016.
8. **Google Cloud Talent Solution** — NOT an aggregator; it's a search/matching API for your own corpus.
9. **Indeed Publisher API** — killed 2023, never replaced.
10. **LinkedIn Job Posting API** — not accepting new partnerships; only POST jobs, not browse.
11. **Trovit, Mitula, Jobeleon, Jobtome** — defunct or commercially inaccessible.
12. **Using one stealth tool across all 5 hardened sites** — each needs its own bypass (LinkedIn=Guest API, ZipRecruiter+Glassdoor=ZenRows, Indeed=Apify, Workday=plain requests+site-ID).
13. **Assuming public ATS APIs paginate normally** — Greenhouse/Lever/Ashby return ALL jobs in one call (no `page`/`offset` effect); only SmartRecruiters truly paginates.
14. **Assuming LinkedIn Guest API is dead** — T1 independently confirmed (twice) that it's alive and defense-free as of Aug 2026.
15. **Assuming `wd1/wd3/wd5.myworkdayjobs.com` resolves normally** — it returns 127.0.0.1 via DoH (deliberate anti-scraping). Per-tenant subdomains resolve fine.

---

## 7. Three-Repo Wisdom — Adopted As-Is

### 7.1 From T1 — `ai-job-search-experiments`

- **`python-jobspy`** (PyPI, `speedyapply/JobSpy`, 4136★) as single-call wrapper for the big-board tier (LinkedIn + Indeed + Glassdoor + Google + ZipRecruiter). Use directly, do NOT lift T1's wrapper script.
- **LinkedIn Guest API endpoint + `curl-cffi` Chrome131 reference** — the golden-path reference implementation is `scripts/linkedin_guest_scraper.py` (30 lines, works as of 2026-08-26); a production adapter now lives at `ingest/jobsearch/sources/linkedin_guest.py`.
- **The 5 no-key aggregator quirks** (must encode in any client):
  - Arbeitnow: iterate ALL 176 jobs in cache, not just the first 40
  - RemoteOK: endpoint is `/api` not `/api/remote-jobs`
  - Jobicy: `term` param rejected with HTTP 400
  - TheMuse: no API-side keyword filter — filter client-side
  - Himalayas: REST deprecated to MCP (`mcp.himalayas.app/mcp`)
- **ATS-domain list for Gmail query construction** — from `track2-co` (T2) `gmail-api.ts:buildGmailQuery()` (~100 LOC): 30+ subject keywords + 15+ from-domain patterns including `greenhouse.io, lever.co, myworkday.com, ashbyhq.com, smartrecruiters.com, icims.com, bamboohr.com`. Useful for outbound-application tracking.
- **Verified rate limits** (T1's `22_gap_infra_ops/SUMMARY.md`):
  - Adzuna: 25/min 250/day 1000/wk 2500/mo
  - JSearch RapidAPI: BASIC free 200/mo; PRO $25/mo for 10,000 + $0.003 overage
  - Levels.fyi paid API $2k–4k/mo, **but `karkir0003/levels-fyi-mcp` hits the FREE unauthenticated search endpoint** at `https://levels-fyi.fastmcp.app/mcp`
  - Affinda 50 JD parses/mo; Hunter.io 50 emails/mo; Apollo.io 50 contacts/mo + 100 API credits
  - Apify $5 free credit (one-time, NOT monthly)
  - O*NET 1k/day; SEC EDGAR/USPTO ODP/EPO OPS/ESCO unlimited free
- **`curl-cffi` (TLS impersonation) as first-line anti-bot** — "solves 70% of blocks free".
- **`aiolimiter + tenacity + httpx` composed for rate-limit management** (T1 B18).
- **`datasketch` (MinHash+LSH) for cross-time repost dedup** (T1 B19).
- **403 protocol** from `12/SUMMARY.md` §"09-web-research.md": WebFetch's bot UA rejected by corporate/bank WAFs (confirmed cases: `privatebank.barclays.com`, `home.barclays`); curl-with-browser-headers fallback (verbatim snippet with `Sec-Fetch-Dest: document`, `Sec-Fetch-Mode: navigate`, `Sec-Fetch-Site: none`); `tools/robots_check.py` required (do NOT substitute `urllib.robotparser` — it fails open on real-world files).
- **`deduplicateJobsByTitleAndEmployer`** (T1's `shared/src/job-matching.ts`, 337 LOC) — Levenshtein ≥90 title / ≥85 employer, field-merging. T1 verdict: "Better than MD5-of-URL dedup."

### 7.2 From T2 — `career-ops-research`

- **4-rule per-JOB trust validator** (`providers/_trust-validator.mjs`) — invalid_url −50, missing_apply_url −40, suspicious_domain −25, company_domain_mismatch −15. NFD+ASCII-fold company matching. Never drops jobs — only flags.
- **DNS-pacing** (`providers/_dns-cache.mjs`) — token-bucket 400 lookups/min, burst 20, 5min positive TTL, 30s negative TTL on resolver failures. In-flight coalescing. Designed to survive Pi-hole's 1000/min default.
- **Retry-After honoring with clamp** (`providers/_http.mjs` `withRetry`) — 2 retries, 500ms base delay doubling, 8s ceiling minus 250ms jitter. `Retry-After` honored but clamped to `maxDelayMs * 4`.
- **Per-provider `max_pages` safety caps** — eightfold=200, workday=100, icims=30, successfactors=25, etc.
- **Per-provider host allowlists + `redirect: 'error'`** for SSRF defense (`tests/providers/ats-ssrf-hardening.test.mjs`).
- **Per-portal liveness checks** (`liveness-api.mjs`, `liveness-core.mjs`, `check-liveness.mjs`, `verify-portals.mjs`, `validate-portals.mjs`, `portal-health-lock.mjs`) — 5-script operational health layer, lock-serialized.
- **Fuzzy repost detection** (`detect-reposts.mjs`, 526 lines) — 90-day window, `roleFuzzyMatch` from `role-matcher.mjs`, only `status: added` rows considered.
- **Cross-ATS fingerprint dedup** (`merge-tracker.mjs`, 1362 lines; `dedup-tracker.mjs`, 457 lines; `fingerprint-core.mjs` with `findCrossListings`; `url-key.mjs`).
- **Categorization modules**:
  - Seniority: `classify-tier.mjs` (232 lines)
  - Salary: `salary-gap.mjs` (694 lines) + `test-salary-filter.mjs` (593 lines), 4-tier trust fold
  - Skills: `skill-extract.mjs` (217 lines) + `jd-skill-gap.mjs` (927 lines), ~80-token vocabulary, zero-LLM
- **T2's design stance**: zero-token, zero-auth, local-first, flag-don't-drop. Every provider hits a public endpoint; auth-gated sources (LinkedIn, Wellfound, Indeed, Glassdoor) are explicitly OUT of T2's scope and live in the `plugins/` layer, OFF by default. Per-source ceilings aren't formally modeled — T2 relies on (a) `Retry-After` honoring + clamping, (b) DNS-pacing at 400 lookups/min, (c) per-provider `max_pages` safety caps, (d) per-provider host allowlists + `redirect:'error'` for SSRF defense.
- **Coverage leans EU/DACH-heavy; US-native coverage is weak.** EU-specific boards: arbeitsagentur (DE), vdab (BE), nofluffjobs + justjoin (PL), deutschebahn + rheinmetall + hecklerkoch + tkms + beesite + softgarden (DE), wttj + manfred (EU), yourator (TW), senjob (SN), jobstreet + glints (SEA), alibaba + tencent + meituan (CN), joinup (CH). US-native: only `amazon.jobs`, `ibm`, `oraclecloud` (which actually fronts JPM/BNY/AmEx etc., so US-tenant heavy), and `hackernews` (Ask HN thread, US-leaning). **For exhaustive US + Remote + Global-remote-eligible coverage, T2's US gap is the main deficiency** — the user's "6 free keys" TODO (Adzuna/JSearch/USAJobs/findwork/Jooble/Careerjet) would directly address it.

### 7.3 From T3 — `job-sourcing-research`

- **5 hardened sites + 4 bypasses playbook** (see §4.2):
  - LinkedIn → Guest API (free, `curl-cffi` Chrome131)
  - ZipRecruiter + Glassdoor → ZenRows ($19–49/mo, 25 credits/req, `js_render=true` + `premium_proxy=true` + `proxy_country=us` + `wait=4000`)
  - Indeed → Apify `curious_coder/indeed-scraper` ($0.25–1/1k, 90–95% success) — ZenRows inconsistent
  - Workday → plain `requests.post` to CXS API AFTER per-tenant `Job_Posting_Site_ID` discovery
- **`cf_clearance` cookie reuse pattern** — bound to (IP, UA, TLS-fp) triple, 15 min – 24 hr per session. Solve once in real browser (zendriver), harvest cookie + UA, replay 100s of requests in <10s via `curl-cffi` with sticky proxy.
- **Supabase edge proxy as LinkedIn-guest-API accelerator** (NOT CF bypass) — 60 req/min cap, real per-region rotation, AWS AS16509 IPs flagged by CF/Akamai/Indeed.
- **ZenRows cost model** — both JS rendering + premium proxy = 25 credits/req. B1: $19/mo for 45K credits = 1,800 ZipRecruiter reqs/mo. B2: $49/mo for 150K credits = 6,000 reqs/mo.
- **Apify Indeed scraper as ZenRows-Indeed fallback** — $0.25–$1/1K results, 90–95% success. $5 free trial covers 5K–20K results.
- **Per-source ceilings table** (see §5.1).
- **Cost-tier stack** (see §5.3).
- **Aggregator-data-provenance insight** (see §3.8): aggregators are NOT licensed — they scrape the same public APIs the user can call directly for free.
- **The user's own consolidated `.agents/SKILL.md`** (700 lines, 13 sections) is the single source of truth for T3's methodology.
- **The 11 gaps T3 explicitly admits** (see §8 below).

---

## 8. Open Questions & Re-Validation Needed

Honest list of what's NOT yet empirically validated. Each is a finding in its own right.

**Status update 2026-08-26 (Task ID 7)**: Items 1, 5, 6, 7 below have been VALIDATED this session — see updated entries. Remaining open items are the post-key-activation tests (signing up and pulling actual jobs).

1. ✅ **JSearch (RapidAPI) and findwork.dev** — VALIDATED 2026-08-26:
   - **JSearch**: 401 with `{"message":"Invalid API key. Go to https://docs.rapidapi.com/docs/keys for more info."}` on no-key call; 429 with `{"message":"Too many requests"}` on bare call. Free tier = 150 req/day (updated from RapidAPI TOS). Activation: rapidapi.com signup → subscribe to jsearch free tier.
     - **UPDATE 2026-08-27 (user, post-consolidation)**: subscription is now ACTIVE on the Free tier; user-measured quota is **500 requests/month** ("close to worthless" for a daily pipeline). Verdict: **benchmark/spot-check only** — use to compare our own scraper's quality against Google-Jobs results; keep OUT of the daily rotation. If benchmarking proves necessary at volume, **pay-as-you-go billing on the developer's own site** (not RapidAPI) is cost-acceptable per user. Adapter + key live in `ingest/jobsearch/sources/jsearch.py` + `ingest/.env`.
   - **findwork.dev**: 200 on `/api/` root (returns `{"jobs":"https://findwork.dev/api/jobs/"}` spec pointer — API is real and active). 401 on `/api/jobs/` without token (`{"detail":"Authentication credentials were not provided."}`); 401 with dummy token. DRF-style auth. Activation: findwork.dev/account/api → generate token in one click.
   - **Adzuna**: 200 on `api.adzuna.com/v1/doc`; 401 with `AUTH_FAIL` exception on search endpoints without valid key. Free tier = 1k calls/month, 25 countries. Activation: developer.adzuna.com (instant, no email verification).
   - **USAJobs**: ALL 6 probed endpoints return 403 Akamai Access Denied, including with the documented `User-Agent: email` + `Authorization-Key: email` header pattern when the email is NOT registered at USAJOBS.gov. Activation: register at USAJOBS.gov (one-page form, instant) → use registered email as both headers. ~30k federal jobs reachable.
   - **Jooble**: ALL 4 probed endpoints return 403 Cloudflare Bot Management challenge with Ray ID — even the marketing landing page. Confirmed useless. SKIP.
   - **Careerjet**: RECLASSIFIED — `careerjet.com/partners/` is a manual affiliate-program application form (NOT a free key generator). Legacy RSS feed path is 404. The only working public surface is the HTML search page. Move to Tier E (approval-gated affiliate API); drop from "free signup aggregator" tier.
   - **Post-activation validation still needed**: actually obtaining each free key (15-min manual signup per source) and pulling real jobs to confirm the documented ceilings (Adzuna 1k/month, USAJobs no cap, findwork 5 req/day, JSearch 150 req/day). Sprint 1 deliverable.
     - **UPDATE 2026-08-27 (post-consolidation)**: this is now largely DONE for the keyed tier via T1's built adapters + committed keys (`ingest/.env`): **Adzuna LIVE** (250 req/day free, verified working), **Findwork LIVE** (3,165 results for "python"), **Jooble keyed API LIVE** (T3's "CF blocks everything" applied to the website surface only — the keyed API endpoint returns jobs; 500-LIFETIME-cap verdict stands, so skip-by-default), **JSearch subscribed** (500/mo, benchmark-only per user), **USAJobs + Careerjet keys stored but IP-blocked from the HK container** (Akamai WAF / partner IP-allowlist respectively — verify from a US IP). Full per-adapter status: `ingest/SOURCE_AUDIT.md` §1 + §7.
2. **Reed.co.uk API** — listed in second-pass Appendix B as "free with registration" but not directly probed in T3 or this session. (UK-only publisher; lower priority than the 6 above.)
3. **WhatJobs FeedAPI** — surfaced as Mitula search result, noted as "worth investigating for UK/EU" but not tested.
4. **ZenRows on Indeed** ⚠️ — T3 says fail (3/3 timeouts 100–164s); the live re-validation in this session got 200 OK with 1.64 MB content in 55s. **Needs re-validation with the current ZenRows API.** T3's `zenrows_test.py` is BROKEN — ZenRows dropped `block_resources=false`. New scripts must omit it or pass comma-separated list (e.g. `block_resources=image,css,font`). Decide which side to trust after a fresh probe with the correct API.
5. ✅ **SmartRecruiters endpoint + slug format** — VERIFIED 2026-08-26: T5's URL `api.smartrecruiters.com/v1/companies/{slug}/jobs` was WRONG (404 with `Cannot GET /public-posting-api/api-v1/companies/{slug}/jobs` — the backend rewrites `/jobs` to that internal path which is decommissioned). The CORRECT path is `api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset=0&status=PUBLIC` (per T2 `smartrecruiters.mjs` line 51). Verified live with `ServiceNow` slug → 200 + 549 postings in `content[]` array (full schema: id, name, uuid, company, location, industry, department, function, typeOfEmployment, experienceLevel, customField, visibility, ref, language). Slug is CASE-SENSITIVE — `ServiceNow` (camelCase) works; `servicenow` (lowercase) returns 0 results. Slug discovery bottleneck: 30+ candidate slugs (visa, ebay, ihg, etc.) returned `totalFound:0` because those companies are NOT SR customers. Discover via `careers.smartrecruiters.com/{slug}` (200+97KB=real, 302=not a customer).
6. ✅ **Workable apply endpoint** — VALIDATED 2026-08-26: T2's `workable.mjs` URL pattern `apply.workable.com/api/v1/widget/accounts/{slug}?details=true` is the correct primary path. Verified with real customer slugs (NOT test fixtures): `semios`=20 jobs, `huggingface`=7 jobs. 13 more slugs (wise, klarna, sumup, typeform, hotjar, veed, deepgram, n26, revolut, monzo, klaviyo, laterpay, jobandtalent) returned 200 with empty `jobs[]` (account exists, no current postings). 9 slugs returned 404 (slug does not exist in Workable). Slug ≈ company lowercase, predictable. Cloudflare fronts the host; serialize process-wide.
7. ✅ **Personio XML feed** — VALIDATED 2026-08-26: T2's `personio.mjs` URL pattern `{slug}.jobs.personio.de/xml` is the correct primary path. Verified: `personio`=1 position, `kiwigrid`=4 positions, `demo`=4 positions. CRITICAL operational finding: domain-wide rate limit triggers on the 5th+ request in <60s across ANY subdomain (returns 33KB HTML challenge page, NOT XML). Methodology rule: throttle ≤5 req/min globally across ALL Personio tenants; scatter serially with ≥10s spacing per tenant. T5's "openai.jobs.personio.de/xml → 429" was this rate limit, not a real 404 — OpenAI is NOT a Personio customer anyway (OpenAI uses Ashby).
8. **Ashby Dedicated Partner Job Feed** — T3 documents the API exists but doesn't have a hands-on test (would require emailing `integrations@ashbyhq.com` and waiting 2–4 weeks for provisioning). This is the single highest-leverage single integration in the entire methodology; worth the 2–4 week wait.
9. **ZenRows at 2M+ requests/month** — unverified whether fingerprint-based blocking kicks in. The doc explicitly says "monitor and re-verify". 5-request scale test is too small to draw conclusions about production scale.
10. **Supabase edge proxy on non-Cloudflare sites beyond LinkedIn** — only LinkedIn guest API + Cloudflare-blocked trio tested. Performance/caching behavior on Jobicy/Jobtechdev/etc. unknown.
11. **GitHub Jobs** — `api_44_github_jobs.html` (T3) exists but the API was officially deprecated in 2019; T3 doesn't note this clearly.
12. ✅ **HN "Who is Hiring"** — `api_64_hn_jobs.html` (T3) probed; T3 doesn't extract a verdict on monthly thread scraping (the `whoishiring` thread is a real free signal for tech jobs).
    - **RESOLVED 2026-08-27 (consolidation)**: T1's adapter is built and tested — `ingest/jobsearch/sources/hn_whos_hiring.py` (auto-discovers the current monthly thread via Algolia `search_by_date`; tolerant parser; August 2026 thread = 242 postings).
13. **T3 never tested Bright Data, Oxylabs, Scrapfly, ScrapingBee, ScrapingAnt, ScraperAPI empirically** — all verdicts in `stealth_research_summary.md` are based on documentation/web_search, not hands-on probes with the user's keys. Only ZenRows and Supabase proxy got hands-on validation. Bright Data is mentioned in T1's `22_gap_infra_ops/SUMMARY.md` but also not hands-on.
14. **Per-tenant Workday site-ID discovery at scale** — T3 probed 5 tenants (bf, netflix, paypal, nike, ucsf) and got 405 on all 5 with bare curl. The "4 strategies" in SKILL.md §5 are documented approaches, not empirically validated for all 4 strategies across N>5 tenants. Apify Workday scraper is the documented fallback but not tested with the user's key.
15. **Regional/geographic ceilings for LinkedIn Guest API** — tested only from HK IP. Behavior from US/EU IPs unverified; the worklog notes "Local IP: HK (AS45102 Alibaba); use curl-cffi / stealth browser for clean requests" suggesting HK datacenter IP is OK for guest API but unclear if it's a permanent property.
16. ✅ **Wellfound scraping (NEW)** — VALIDATED 2026-08-26: `wellfound.com/jobs?q=software+engineer&remote=true` returns HTTP 200, 246KB, 50 job markers via curl-cffi Chrome131 impersonation, NO Cloudflare Bot Management challenge. The string "cloudflare" appears in HTML only because CF is their CDN (not Turnstile). `wellfound.com/role/r/software-engineer` returns 608KB, 40 markers. Legacy `angel.co/api/v1/jobs` endpoints are 404 (decommissioned). Tier-A activation (zero signup, zero proxy). NO public JSON API exists — HTML scrape is the only path.
17. ✅ **Otta scraping (NEW)** — VALIDATED 2026-08-26: Otta has been ACQUIRED by WTTJ (WelcometotheJungle). All `otta.com/*` URLs 302-redirect to `uk.welcometothejungle.com/*` which serves Cloudflare Turnstile captcha. `api.otta.com/v2/jobs` is decommissioned (404 with 9 bytes). Otta is NO LONGER a viable independent source. Action: replace with WTTJ as a separate French ATS — T2's `wttj.mjs` provider uses `wttj.com/api/public/jobs/{slug}` which is a separate public API spec (no auth, no Cloudflare — distinct from the consumer site `uk.welcometothejungle.com`).
18. ✅ **WelcometotheJungle (WTTJ) public jobs API** — ~~T2 ships `wttj.mjs` provider using `wttj.com/api/public/jobs/{slug}` but no hands-on probe in this session~~ **RESOLVED+CORRECTED 2026-08-26**: that REST path does NOT exist. The verified flow is **Algolia**: GET `welcometothejungle.com/api/env` (curl-cffi chrome131) → extract `PUBLIC_ALGOLIA_APPLICATION_ID` (`CSEKHVMS53`) + `PUBLIC_ALGOLIA_API_KEY_CLIENT` → POST `https://{app_id}-dsn.algolia.net/1/indexes/wttj_jobs_production_en/query` → **nbHits 9,896** for "software engineer" with full schema (salary, remote, sectors, _geoloc). Creds rotate ~monthly — re-fetch from /api/env. Adapter build = HANDOFF Step B.1.
19. **Crunchbase / Fortune 500 / YC seed-list build** — the META-INPUT for all ATS-direct sources. Mentioned in §4.9 activation cost table but no actual seed list has been built in this session. Sprint 1 deliverable: assemble a 50k+ company name list (Crunchbase free tier + Fortune 500 + Inc 5000 + YC directory + A16z portfolio + techcrunch-discovered startups) as the input for all ATS-direct slug-discovery attempts.

---

## 9. Recommended Next Concrete Actions

Sequenced action plan. Each sprint is bounded; each has a clear exit criterion.

### Sprint 0 — Done (this document)

- ✅ Audit all 3 repos
- ✅ Hands-on re-validation of key claims (8 scripts, ~70 HTTP calls)
- ✅ Produce this consolidated methodology document

### Sprint 1 — Re-validate + slug directory (1–2 days)

Exit criterion: Layer 1 + Layer 2 sources are confirmed working today, with a slug→ATS directory of ≥500 companies.

> **STATUS UPDATE 2026-08-27 (consolidation)**: the "thin Python orchestrator" item is now
> SUPERSEDED by T1's working pipeline, relocated into THIS repo at `ingest/` — the
> `jobsearch` package (19 registered sources, 435 passing tests, 92% coverage, live E2E
> verified, keys in `ingest/.env`, CLI `search-jobs`). Remaining Sprint-1 work: the
> slug→ATS directory, the WTTJ-Algolia + Personio + Ashby-HTML adapters (new sources the
> pipeline lacks — see `ingest/SOURCE_AUDIT.md` §7), and the ZenRows re-validation.

- [ ] Re-validate ZenRows on Indeed with the current ZenRows API (omit `block_resources` or pass comma-separated list). T3's `zenrows_test.py` is broken; the live re-validation in this session got 200 OK with content — confirm this is stable across ≥10 sequential calls, not just one.
- [ ] Build the slug→ATS directory: top 100–500 companies × 5 ATS endpoints (Greenhouse, Lever, Ashby, SmartRecruiters, Workable) = 500–2,500 probes. Seed with `Feashliaa/job-board-aggregator` dataset (T1 calls this "the crown jewel"). Add `technologychecker.io`, `theirstack.com`, `enlyft.com` cross-references.
- [x] Wire Layer 1 (free, no-auth) + Layer 2 (free with key) in a thin Python orchestrator that writes to JSONL. Use T2's DNS-pacing + Retry-After clamp + per-provider max_pages primitives.
  — **SUPERSEDED 2026-08-27 by `ingest/`** (T1's `jobsearch` package: 19 sources, SQLite storage, dedup, scoring, CLI; JSONL export not yet present). T2's DNS-pacing/Retry-After/max_pages primitives are NOT yet ported into it — adopt as the next hardening pass (see HANDOFF §4).
- [x] Confirm the 6 free aggregator keys: Adzuna (signup at `developer.adzuna.com`), JSearch (RapidAPI), USAJobs (`developer.usajobs.gov`), findwork.dev, Jooble (SKIP — 500 lifetime cap is structurally useless), Careerjet (`careerjet.com/partners`). Paste into `.env`.
  — **DONE 2026-08-26/27**: all 6 keys committed at `ingest/.env` (Adzuna + Findwork verified live through the pipeline; Jooble keyed API works but capped; JSearch subscribed 500/mo benchmark-only; USAJobs + Careerjet blocked by IP from HK container, keys stored). Signup automation reusable at `ingest/scripts/signup/`.

### Sprint 2 — Paid layer + trust scoring (3–5 days)

Exit criterion: Layer 3 (ZenRows + Apify) wired; per-source + per-job trust scoring live; daily cadence scheduled via cron.

- [ ] Wire Layer 3: ZenRows for ZipRecruiter + Glassdoor (25 credits/req, $19–49/mo); Apify `curious_coder/indeed-scraper` for Indeed ($0.25–$1/1k, 90–95% success).
- [ ] Implement per-source trust score (5 signals: completeness / latency / stability / ToS-clarity / coverage breadth — see §6.2). Refresh weekly.
- [ ] Adopt T2's 4-rule per-JOB trust validator verbatim.
- [ ] Schedule Layer 1 + Layer 2 daily via cron (user's OS responsibility per T2's AUTOMATION.md).
- [ ] Implement dedup: adopt T2's URL-based + cross-ATS fingerprint (`merge-tracker.mjs`, `fingerprint-core.mjs`).

### Sprint 3 — Categorization + ops features (1–2 weeks)

Exit criterion: seniority/salary/skills/work-mode tagging live; sector inference (the gap) addressed; cron + alerts wired; ghost-job detection + repost dedup live.

- [ ] Adopt T2's categorization modules wholesale: `classify-tier.mjs` (seniority), `salary-gap.mjs` (salary normalization), `skill-extract.mjs` (skills), inline per-provider work-mode.
- [ ] Build sector inference (the gap): either an LLM pass (T2 is zero-LLM by default for scanning) OR a hand-curated company→sector dictionary anchored on `company-history.mjs` and `tracker-aliases.json`.
- [ ] Wire cron + alerts: real-time "new posting matches profile X" alerting (T2 has the downstream layer — `reply-watch.mjs`, `agent-inbox.mjs`, `weekly-digest.mjs` — but no real-time posting-alert path).
- [ ] Adopt T2's `detect-reposts.mjs` (ghost-job detection, 90-day window) + `merge-tracker.mjs` (mass-posting dedup).
- [ ] Adopt T2's per-portal liveness checks (5-script operational health layer).

### Sprint 4 — Partner program + productize (future)

Exit criterion: Ashby Dedicated Partner Job Feed provisioned; consider TheirStack if personal scale grows; productize if SaaS pivot.

- [ ] Email `integrations@ashbyhq.com` to provision the Ashby Dedicated Partner Job Feed. 2–4 weeks to data. Hourly push of all opted-in Ashby customers (OpenAI, Shopify, Anthropic, Notion, Vercel, ~3,000 total).
- [ ] If personal scale grows to startup scale: license TheirStack $49–$240/mo for broad coverage (225M+ jobs, 195 countries, 1-min refresh).
- [ ] If SaaS pivot: build the multi-tenant layer on top of the existing orchestrator. The per-source + per-job trust scoring is the differentiator. T2's design stance (zero-token, zero-auth, local-first, flag-don't-drop) is the right starting posture.

---

## Appendix A: Per-Source Detail Tables

(See §3 and §5 for the consolidated tables. The detailed per-source breakdown is duplicated in those sections for readability.)

### A.1 Validator scripts provenance

The hands-on re-validation in this session ran 8 scripts producing ~70 HTTP calls. All result JSON saved under `validation_results/`:

| Script | Purpose | Status | Output location |
|---|---|---|---|
| `scripts/linkedin_guest_scraper.py` | LinkedIn guest API scraper (curl-cffi chrome131) | ✅ Works | stdout (18 jobs across 2 pages) |
| `scripts/supabase_proxy_test.py` | Supabase proxy validation + modes | ✅ Works | `validation_results/supabase_proxy/` |
| `scripts/zenrows_test.py` | ZenRows vs 4 hostile boards | ❌ BROKEN | (ZenRows dropped `block_resources=false`) |
| `scripts/validators/validator_zenrows_hk.py` | ZenRows + plain curl-cffi comparison (new) | ✅ 6/6 | `validation_results/zenrows_hk/` |
| `scripts/validators/validator_supabase_proxy.py` | Supabase hostile + IP rotation 44 calls (new) | ✅ 44/44 | `validation_results/supabase_proxy/` |
| `scripts/validators/validator_aggregators_ats.py` | 6 free + 7 ATS + 5 no-key (new) | ✅ 20/20 | `validation_results/aggregators_ats/` |
| `scripts/validators/validator_ats_followup.py` | Real-customer ATS slugs (new) | ✅ 10/10 | `validation_results/aggregators_ats/` (appended) |
| `scripts/validators/validator_netlify_scraper.py` | Netlify /api/scrape (new) | ✅ 6/6 | `validation_results/netlify_scraper/` |

### A.2 Key empirical results (selected)

- **LinkedIn Guest API (HK IP, curl-cffi chrome131)**: 200 OK, 274 KB, 0.99s, 18 jobs parsed across 2 pages. No auth, no proxy, no captcha.
- **Greenhouse Stripe**: 590 jobs in one call. Airbnb: 187 jobs. Both 200 OK, sub-second.
- **Ashby OpenAI**: 751 jobs in one call (12.4 MB). 200 OK, ~1s.
- **Lever Plaid**: 200 OK, 0 jobs (valid slug, no current openings).
- **ZenRows on Indeed**: 200 OK, 1.64 MB, 55.1s. Real content present (captcha marker in body but visible).
- **ZenRows on LinkedIn**: 200 OK, 288 KB, 2.3s. Content present.
- **ZenRows on Glassdoor**: 200 OK, 588 KB, 8.4s. **Body still contains Cloudflare challenge text** — likely interstitial, didn't truly bypass.
- **Plain curl-cffi from HK on Indeed**: 401 (Indeed authwall, NOT Cloudflare — Indeed blocks HK at app layer).
- **Plain curl-cffi from HK on LinkedIn**: 200, 274 KB, 0.99s. Open.
- **Plain curl-cffi from HK on Glassdoor**: 403 (Cloudflare "humans only" hard block — HK IP is datacenter-ASN-flagged).
- **Supabase edge proxy on LinkedIn**: 200, 263 KB, 1.22s. Works.
- **Supabase edge proxy on Indeed**: 403. AWS AS16509 IP flagged.
- **Supabase edge proxy on Glassdoor**: 403. AWS AS16509 IP flagged.
- **Supabase IP rotation (5 calls × 5 regions)**: 25 unique AWS IPs confirmed (5 per region: us-east-1 Ashburn, eu-west-1 Dublin, ap-southeast-1 Singapore, ap-northeast-1 Tokyo, sa-east-1 São Paulo). Plus 10 unique IPs from default (ap-northeast-2 Seoul). Total 35 unique IPs in 35 calls.
- **RemoteOK /api**: 200, 100 items (first is metadata).
- **WeWorkRemotely /remote-jobs.rss**: 200, 90 `<item>` tags.
- **Remotive /api/remote-jobs**: 200, 18 jobs (low today).
- **arbeitnow /api/job-board-api**: 200, 175 jobs.
- **HN Algolia search_by_date "who is hiring"**: 200, story search results (need to fetch thread + parse comments).
- **Adzuna bare curl (no auth)**: 401 `AUTH_FAIL` — confirms real auth gate.
- **USAJobs bare curl (no auth)**: 403 (Akamai perimeter — auth required).
- **Jooble bare curl**: 403 (Cloudflare "Attention Required" page).
- **Netlify scraper on LinkedIn**: 200, 283 KB, real job cards.
- **Netlify scraper on Indeed**: 401 (Indeed authwall) — no bypass.

---

*End of document. This is a methodology document, not a build spec. The next step is Sprint 1: re-validate ZenRows on Indeed with the current API, and build the slug→ATS directory.*
