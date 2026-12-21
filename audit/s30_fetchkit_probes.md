# S30 Task 2-b — Fetch-kit live probes: 4 blocked/gated boards

Session S30, sub-agent 2-b (fetchkit-prober). Date: 2026-10-10 (UTC).
Scope: live probing ONLY — no ingest/jobsearch/** or watch-config changes.
Kit: /home/z/research/tools/agent-fetch-kit (wfetch/wprobe/wgha), env sourced
from ingest/.env (SUPABASE/FIRECRAWL/ZENROWS/NETLIFY keys; none printed here).

## Ladder health this session (wprobe)

| Tier | Backend | Status today |
|---|---|---|
| 0 | local curl_cffi chrome131 (HK Alibaba 47.57.x) | OK — carried almost everything |
| 1 | supabase edge proxy | DEAD — `*.supabase.co` hostname no longer resolves (DNS gaierror; project paused/deleted) |
| 2 | netlify inline fetch (AWS us-east-2) | reachable (needed NETLIFY_TOKEN=NETLIFY_SCRAPER_TOKEN mapping; ingest/.env names it differently than kit config.py) |
| 3 | firecrawl | OK (2 credits spent total: 1 wprobe + 1 A123 stealth attempt) |
| 4 | zenrows | DEAD — 402 AUTH004 (exhausted key, as documented in REPO-INTEGRATION) |
| 5 | GHA (wgha) | NOT CONFIGURED — kit .env absent; strbtwc PAT can't see zmytone/agent-fetch-kit; remote-scrape workflow not at repo root. (board-probe.yml in strbtwc/job-sourcing-research accepts http-specs as an equivalent GHA-egress probe if ever needed.) |
| 6 | local patchright stealth browser | INSTALLED THIS SESSION (pip install patchright 1.63.0; reuses cached chromium-1243 at ~/.cache/ms-playwright via executable_path) — used on talentReef. Probe script: scripts/s30_stealth_probe.py |

---

## Target 1 — A123 Systems (万向, Wanxiang)

**Claim to break:** https://www.a123systems.com/careers → 403 异常访问 (CN WAF).

Tiers tried:
- local curl_cffi chrome131 on /careers → 403 异常访问 (1070 B). Same from netlify
  inline fetch (AWS us-east-2) and firecrawl stealth (1 credit) — the WAF blocks
  foreign IPs on unknown paths.
- KEY: homepage https://www.a123systems.com/ returns 200 (152 KB) from the same
  HK egress — the block is PATH-scoped, not site-scoped. The homepage's only
  careers link is **/join_us.html** (not /careers — that path does not exist on
  the site).

**What worked (tier 0 only):** `/join_us.html` → 200, 211 KB, full job table
rendered server-side (CMS "ngc" builder, instance=ngc202306290003). Pagination:
`/join_us/p-{offset}-6.html` (6 per page). Two pages live (p-0-6, p-6-6;
p-12-6 = empty).

**Extracted job evidence (11 jobs — titles + dept + location):**
US (Novi, Michigan — 6):
- Field Customer Quality & Warranty Engineer – Energy Storage Systems (ESS) | Engineering | Novi, Michigan | 09/02/2026
- Senior Technical Specialist – Embedded Cybersecurity & Diagnostics | Engineering | Novi, Michigan
- Sr. Platform Software Engineer | Software Engineering | Novi, Michigan
- Battery FEA Engineer | (Engineering) | Novi, MI
- Battery Simulation Engineer – Life Model/Simulation | Engineering | Novi, MI
- Sr. Program Manager | Novi, MI

CN (Hangzhou — 5):
- Quality Engineer | Quality&After-sales | Hangzhou, China
- Material Planner | Planning&Logistics | Hangzhou, China
- ME Engineer | Cell Operation Unit | Hangzhou, China
- Separator R&D Engineer | Cell R&D | Hangzhou, China
- Cell R&D Engineer | Cell R&D | Hangzhou, China

**ATS behind it:** Paycor (recruitingbypaycor.com) — 5 per-job links of the form
`https://recruitingbypaycor.com/career/JobIntroduction.action?clientId=8a7883d060ed7d890161013b37b90b81&id=<uuid>&...`
(live, 200, "Careers | A123 Systems LLC"). Old Newton-style board endpoints
(JobBoardIntroduction/AvailableJobs.action) are 404. Apply emails:
careers@a123systems.com / careers@a123systems.us.

Sample: audit/s30_fetchkit_samples/a123_jobs.json (11 rows).

**WIRE-VERDICT: wire-ready (adapter kind: custom-CMS scrape; base URL
https://www.a123systems.com/join_us.html + /join_us/p-{N}-6.html pagination;
org: a123systems). Homonym guard PASSED — real Michigan battery jobs + 5
Hangzhou roles; the /careers 403 was a red herring (dead path, not a dead
board).** Note for triage: 2-a's "200/214KB from HK" note was about the
homepage-adjacent join_us page being reachable, not /careers.

---

## Target 2 — PSI (Power Solutions International, Weichai America) on Paycom

**Claim to break:** the Paycom career portal SPA
`https://www.paycomonline.net/v4/ats/web.php/portal/39DCF574C16448FF09ADD3EF809F9EF2/career-page`
(197 KB "Loading..." shell; static HTML has zero jobs).

Tiers tried:
- tier 0 static: fetched shell + the JS chain WITHOUT rendering:
  1. Shell HTML embeds `var configsFromHost = {...}` incl. a fresh
     `sessionJWT` (RS256, aud/clientcode "0NU75").
  2. Shell references `atsPortalMantlePreambleUrl` =
     `https://portal-applicant-tracking.us-cent.paycomonline.net/career-portal/sprawl.json`
     → module manifest → main bundle
     `.../career-portal/main/index-sprawl-OLC7O5R5.js` (6.3 MB).
  3. Bundle grep → the job-data XHR endpoints and their headers/body contract.
- tier 6 patchright: not needed for Paycom (API cracked statically); used on
  the talentReef portal below.

**API found (all tier 0, no browser):**

- **Base:** `https://portal-applicant-tracking.us-cent.paycomonline.net/` (the
  "atsPortalMantleServiceUrl"; region segment us-cent varies per portal).
- **Jobs:** `POST {base}api/ats/job-posting-previews/search`
  - Headers: `Authorization: <sessionJWT verbatim from the portal page's
    configsFromHost>`, `Locale: en`, `Translation-Highlights: 0`,
    `Content-Type: application/json`.
  - Body: `{"skip":0,"take":100,"filtersForQuery":{"keywordSearchText":"","location":"","sortOption":"","filters":[]}}`
    (take=100 returns the whole board in one call; skip/take paginate).
  - Response keys: `jobPostingPreviews: [{jobId, jobTitle, positionType,
    remoteType, locations, description, postedOn, isHotJob}]`,
    `jobPostingPreviewsCount`.
  - NOTE: body MUST include the filtersForQuery sub-keys; a bare
    `{skip,take,filtersForQuery:{}}` returns 0 jobs (silently).
- **Filters:** `GET {base}api/ats/job-posting-previews/filters` →
  workEnvironments/positionTypes/categories/locations/jobSearchSettingsFilters
  (ids + labels; useful for faceting).
- **Company check:** `GET {base}api/ats/company-name` → `{"companyName":"Power Solutions International Inc"}` (homonym guard).
- Session JWT: minted per page view (embedded server-side in the portal HTML);
  adapter flow = GET portal URL → regex `sessionJWT` out of configsFromHost →
  POST search. No login needed.

**Extracted job evidence: 45 live postings** (jobPostingPreviewsCount=45).
Locations: Wood Dale IL (Corporate HQ 201), Itasca IL (1465), Darien WI,
Beloit WI (incl. Beloit 2), Waterford MI, Burr Ridge IL, Lubbock TX, plus
"WI Remote" field-service roles (Jackson MS / Columbus OH). Sample titles:
- Quality Engineer II | Darien WI + Beloit WI ($88–94k in description)
- Manufacturing Engineer / Electrical Engineer / Electrical Controls Engineer 2 | Darien WI
- Sr. Program… Investor Relations Director/Manager | Itasca IL
- Field Service Technician (Jackson, Mississippi / Columbus, Ohio) | WI Remote
- Engine Mechanic | Waterford MI; Field Service Technician III – Diesel Generator | Lubbock TX
- ~30 assembly/materials/fabrication team-member roles across IL/WI plants.

Sample: audit/s30_fetchkit_samples/psi_paycom_search.json (45 rows),
psi_paycom_filters.json, psi_paycom_configsFromHost_sample.txt (JWT redacted).

**Second portal (talentReef):** https://apply.jobappnetwork.com/powersolutions/en
is a 751-byte React shell (title "talentReef"). Rendered with patchright
(tier 6): the shell calls
`GET https://prod-kong.internal.talentreef.com/apply/careerPages/alias/powersolutions`
→ **404 "CareerPage with URL alias powersolutions was not found"** (alias
checked directly for 6 spelling variants — all dead). talentReef API shape
(banked): search URL = `{elasticSearchURL}/{siteAlias}/posting/_search`,
prod elasticSearchURL = `https://prod-kong.internal.talentreef.com/apply/proxy-es`
(hostname resolves publicly despite "internal"), BFF =
`https://prod-applicant-bff-external-api.jobappnetwork.com`. PSI's powersolutions.com
redirects to gopowersolutions.com with NO careers link — the Paycom portal is
the only live board.

**WIRE-VERDICT: wire-ready (adapter kind: paycom-mantle; portal key
39DCF574C16448FF09ADD3EF809F9EF2, clientcode 0NU75, mantle region us-cent;
org: powersolutions-international). 45 live US jobs = homonym guard PASSED
(Paycom is the ATS vendor, PSI/Weichai the employer). talentReef
jobappnetwork link: blocked/deprioritized because the alias is deleted
(404-verified).**

---

## Target 3 — Polestar (极星, Geely)

**Claim to break:** polestar.com/us/careers is a JS app; workday tenant
polestar.wd3.myworkdayjobs.com/Careers total=0; jobs.polestar.com timed out.

Findings (all tier 0):
- **jobs.polestar.com is globally dead** — DNS status 0 / no A record via
  dns.google DoH (not an egress block). The Phenom board is gone.
- www.polestar.com/us/careers/ → 404; /careers/ → geo-redirects to /hk/careers/
  → 404. The real page: **https://www.polestar.com/global/about/careers/**
  (200, "Apply for a career at Polestar"), which links out to
  **https://polestar.teamtailor.com/jobs** — Polestar moved to **Teamtailor**.
- Teamtailor board is fully server-side rendered HTML (no API key needed):
  - list: `https://polestar.teamtailor.com/jobs` (20/page),
    pagination via `GET /jobs/show_more?page=2` (HTML partial),
    filters via `?location=…&department=…&query=…`.
  - job card markup: `<li class="group">` with `<a href="https://polestar.teamtailor.com/jobs/{id}-{slug}">TITLE</a>`
    + spans (department · location).
- Cross-checks: Workday CXS
  `POST polestar.wd3.myworkdayjobs.com/wday/cxs/polestar/Careers/jobs` →
  `{"total":0}` (confirmed dead); SmartRecruiters
  `api.smartrecruiters.com/v1/companies/Polestar/postings` → totalFound=0.
  No Phenom/SuccessFactors in play anymore.

**Extracted job evidence: 22 live postings, ZERO US.** Full list in
audit/s30_fetchkit_samples/polestar_teamtailor_jobs.json. Locations: Gothenburg
Sweden ×8, Cologne Germany ×2, Brussels Belgium ×2, Bicester UK ×2, Oslo
Norway, Vienna Austria, Seoul South Korea, Beesd Netherlands, Mascouche Quebec
Canada, Nantes France. The careers page's location data confirms historical US
sites (Mahwah NJ / Miami FL / Los Angeles CA links point at Teamtailor
`?location=` filters) but every US filter returns 0 items today.

**WIRE-VERDICT: wire-ready (adapter kind: teamtailor; org: polestar).
22 live jobs — all EU/CA/KR, US headcount surface currently zero (honest-0
class, like the S27 petkit finding). The old Workday tenant + SmartRecruiters
+ jobs.polestar.com are all dead/empty — do NOT wire those.**

---

## Target 4 — MokaHR portal for LianLian (连连数字)

**Claim to break:** https://app.mokahr.com/social-recruitment/yintong/45487#/ is
a MokaHR SPA; task = find the /api/outer/ contract.

Findings (tier 0, no browser needed):
- The SPA shell (200, 91 KB) **embeds the full first-page job list as
  plaintext JSON** in `<input id="init-data" type="hidden" value="…">`
  (HTML-entity-encoded). Keys: org, websiteVersion, jobs[15],
  jobStats, jobsGroupedByLocation, departmentsStructure, zhineng groupings,
  aesIv, siteId, mode.
- **API contract (from the 4.2 MB recruitmentWeb bundle,
  static-ats.mokahr.com/recruitment-web-client/javascripts/recruitmentWeb-*.js):**
  - `POST https://app.mokahr.com/api/outer/ats-apply/website/jobs/v2`
    body: `{orgId:"yintong", siteId:45487, locale:"zh-CN", pageNo:1,
    pageSize:20}` (bundle also sends previewKey/sourceToken/recommendCode/
    locale per-route). Verified live: 200 OK — but the response is
    **AES-ENCRYPTED** (`{"data":"+1h73wx…"}`, key/iv not trivially derivable;
    the only plaintext CryptoJS.AES.decrypt in the bundle is for candidate
    phone fields). So the practical scrape path = the SSR init-data blob.
  - 75 /api/outer/ routes banked in
    mokahr_api_outer_routes.json (jobs/v2, jobs/v2/filterFieldsAggregations,
    jobs/departments/flat, jobs/departments/structure, job, group-by-job,
    settings/jobs, ats-jc/website/top-job-ids, etc.).
  - URL pattern for the adapter class: `https://app.mokahr.com/{campus|social}-recruitment/{orgId}/{siteId}#/`.

**Extracted job evidence: 15 open jobs on the site (jobStats.total=46
org-wide across sites) — ALL China (Hangzhou 滨江区 越达巷79号连连大厦 ×13,
Yiwu 义乌 ×1, one 外派东南亚 secondment). Titles: KA 销售总监（AI产品）,
法务, 跨境支付客户经理, 资深风控策略分析师（B2B跨境支付）, 大客户成功经理-杭州,
客户经理-B2C（外派东南亚）, 外卡收单产品专家, 外汇产品经理, 合规产品经理,
B2B客户经理（义乌）, AI产品专家, 跨境支付销售总监（B2B）, 线上销售专员（AI产品）,
风控反洗钱专家, KA大客户经理.** global.lianlianpay.com/company/join links ONLY
to this MokaHR portal (+ their own /cross-career-link job platform); no US/EU
board exists.

Samples: mokahr_lianlian_embedded.json (full init-data object),
mokahr_api_encrypted_response.json, mokahr_api_outer_routes.json.

**WIRE-VERDICT: CN-only board. The MOKAHR ADAPTER CLASS is unlocked — adapter
kind: mokahr (orgId + siteId params, scrape = SSR init-data HTML-entity JSON;
API = POST /api/outer/ats-apply/website/jobs/v2, response AES-encrypted).
LianLian itself: blocked/deprioritized for the US corpus because the portal is
CN-jobs-only (Hangzhou/Yiwu) — but the adapter class generalizes to every
MokaHR-hosted company (e.g. PingCAP's careers.pingcap.com is the same class).**

---

## Cross-session notes

1. Zenrows + supabase tiers are dead this session — the "free ladder" for
   future HK-blocked probes is: local curl_cffi → netlify (needs env var name
   mapping) → firecrawl (credits) → patchright → GHA-via-board-probe.yml.
2. Paycom "sprawl" portals are systematically crackable WITHOUT a browser:
   configsFromHost JWT + portal-applicant-tracking.{region}.paycomonline.net
   mantle API. Every Paycom-hosted board (a big China-owned-in-US class) now
   has a wire recipe.
3. MokaHR: init-data SSR blob > encrypted API. Same for many CN ATS SPAs.
4. Teamtailor boards are plain SSR HTML — trivial adapter, worth a
   generic 'teamtailor' kind alongside greenhouse/lever.
5. Firecrawl spend this task: 2 credits. Zenrows: 0. z-ai quota: 0.
