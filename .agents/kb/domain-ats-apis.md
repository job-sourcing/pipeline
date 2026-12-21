# Deep domain reference (moved verbatim from SKILL.md §3 — read on demand). — ATS public API pagination/scale quirks

## 3. ATS Public APIs — Pagination & Scale Behavior

⚠️ RE-VERIFY if more than 6 months old. Vendors do change these.

### Greenhouse Job Board API

- **Endpoint:** `https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?per_page=500`
- **Pagination:** `per_page` accepts up to 500. The `page` parameter exists but **DOES NOT actually paginate** — it returns the same data on every page. The API returns ALL jobs in a single response regardless of `per_page` value.
- **Verified:** Stripe → 585 jobs in one response (`meta.total=585`); Airbnb → 188 jobs; VoxMedia → 15 jobs.
- **For scale:** Just call once per company, get all jobs. No pagination loop needed.
- **Rate limits:** No documented rate limit. Be polite — 0.5s between calls is fine.
- **Slug discovery:** Greenhouse has ~7,500 customer boards. Enumerate via:
  - Vendor customer lists on Enlyft, 6sense, technologychecker.io, bloomberry.com
  - Guess common slugs (lowercase company name)
  - 404 response = slug doesn't exist or company not on Greenhouse

### Lever Postings API

- **Endpoint:** `https://api.lever.co/v0/postings/{slug}?limit=1000`
- **Pagination:** `limit` accepts up to 1000. `offset` parameter is **accepted but doesn't actually return different results** — same as Greenhouse, returns all jobs in one shot.
- **Verified:** Plaid returned `[]` (0 openings — Plaid uses Lever but had no current jobs at test time).
- **Slug case sensitivity:** Slugs are case-sensitive but typically all-lowercase. `Notion` → 404; `notion` → also 404 (Notion uses a different ATS).
- **For scale:** Single request per company, no pagination needed.
- **Slug discovery:** ~5,000 customers. Same approach as Greenhouse.

### Ashby Job Posting API

- **Endpoint:** `https://api.ashbyhq.com/posting-api/job-board/{slug}`
- **Pagination:** None — returns ALL jobs in one response. Responses can be HUGE (1MB-12MB+).
- **Verified:** OpenAI → 754 jobs in single 12.4MB response. Ashby (vendor itself) → 60 jobs / 1.77MB.
- **Slug case sensitivity:** All-lowercase.
- **For scale:** Single request per company. Be polite with longer delay (1s) because of response size.
- **Slug discovery:** ~3,000 customers. Tech/AI unicorns heavily represented.

### SmartRecruiters Public Postings

- **Endpoint:** `https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset=0`
- **Pagination:** `limit` (max 100) + `offset` — TRUE pagination (returns different results).
- **Response includes:** `totalFound` (total count), `content[]` (current page).
- **Verified:** `smartrecruiters` slug → totalFound=8, returned 8 jobs in one page.
- **Slug case sensitivity:** All-lowercase.
- **For scale:** Paginate with `offset += 100` until `offset >= totalFound`.

### LinkedIn Guest API (THE highest-leverage free source)

- **Endpoint:** `https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords={kw}&location={loc}&start={N}`
- **Pagination:** `start` parameter increments of 25 (25 jobs per page).
- **Real-world cap:** ~500 jobs per (keywords, location) query (NOT 1000 as some docs claim). Empirically: query "software engineer San Francisco" returned 189 jobs across 21 pages (start=0..475), then empty at start=500.
- **Auth:** None required.
- **Stealth needed:** NO — works with plain `curl_cffi` + Chrome131 impersonation + 1s delay between pages.
- **For scale:** Build a query matrix of (keywords, location) tuples. 10 queries × ~500 jobs = ~5,000 jobs/day at $0 cost. ~15 minutes of run time.
- **Headers that work:**
  ```python
  headers = {
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.9',
    'Referer': f'https://www.linkedin.com/jobs/search/?keywords={kw}',
  }
  ```
- **HTML parsing:** Look for `data-entity-urn="urn:li:jobPosting:NUMBER"` to extract job IDs; titles in `<h3 class="base-search-card__title">`, companies in `<h4 class="base-search-card__subtitle">`.

### Workday CXS API (the hardest "free" target)

- **Endpoint pattern:** `https://{tenant}.wd{1,3,5}.myworkdayjobs.com/wday/cxs/{locale}/{tenant_lower}/{site_id}/jobs` (POST with JSON body)
- **DNS sinkhole:** Shared parent domain `wd{1,3,5}.myworkdayjobs.com` returns 127.0.0.1 via public DNS. **Per-tenant subdomains resolve fine** (e.g., `bf.wd5.myworkdayjobs.com`).
- **Job_Posting_Site_ID discovery:** NOT the same as subdomain prefix. Per-company configured identifier.
  - Brown-Forman tenant subdomain: `bf.wd5.myworkdayjobs.com`. Site ID: NOT "bf" (returns 404). Must be discovered by visiting the careers page and finding a job URL like `/wday/cxs/en-US/BF/{site_id}/jobs` or by rendering the SPA with Playwright and capturing the XHR call.
  - Some customers CNAME their own subdomain to Workday (e.g., `explore.jobs.netflix.net`). The CXS endpoint works the same way once you know the site ID, but discovery is harder because the URL doesn't reveal the tenant directly.
- **Workday tenant enumeration sources:**
  - technologychecker.io/technology/workday — 2,399 verified companies
  - theirstack.com/en/technology/workday — 102,460 companies
  - workday.com/en-us/w-list.html — Fortune 500 customers
- **Apify Workday scraper exists:** `apify.com/vamsi-krishna/workday-jobs-scraper` handles site ID discovery internally.
- **Open source reference:** `github.com/erona-enner/workday-jobs-crawler` — the README shows the response field `jobPostingSiteId` is returned in the API response, meaning once you successfully call the CXS endpoint for any tenant, the response reveals the site ID.
- **`total` is CAPPED at 2,000 (live-verified 2026-09-13):** a board/facet-set
  with more postings reports exactly 2,000 and naive pagination silently
  truncates (NVIDIA no-facet: reported 2,000, true 2,657 via three
  independent facet-count sums). ALWAYS guard: if first-page total == 2000,
  partition by a facet (per-country works — each stays under the cap) and
  union-dedupe by reqId. The repo's `iter_board_postings` implements this.
- **`postedOn` labels and detail `startDate` RESET TOGETHER on repost**
  (live-verified: 12.7% of measurable NVIDIA rows showed reset evidence in a
  4-day window, up to +244 days; the URL slug suffix `-N` is Workday's own
  repost counter). Single-snapshot consistency between the two proves
  nothing — repost detection needs longitudinal observation (the watch's
  daily state file in git history IS the time series).

---
