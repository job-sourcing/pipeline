# S39-P: Firecrawl relay-transport probes (USAJOBS / BuiltIn / Otta / Himalayas / Careerjet)

Task ID: S39-P · Date: 2026-10-15 · Lane: HK egress (this container) + Firecrawl US egress
Mission: can Firecrawl (credit-based scrape API, US egress) act as relay transport for the three known walls, and do Otta/Himalayas have direct-HK-reachable structures?

**Credit accounting:** baseline 1166 → **1157 remaining** = **9 credits spent, 13 `/v2/scrape` calls** (cap was <30). Failed scrapes charge too (HTTP 500 `SCRAPE_SITE_ERROR` = 1 credit); pure 400 validation errors charge 0.
Evidence: `/home/z/my-project/download/s39-evidence/` (usajobs_relay*.json, builtin_*.json|md, otta_himalayas_direct.json, himalayas_*.json|md, careerjet_relay.json, himalayas_api_params.json). Env var NAMES only in this file; values live in `ingest/.env`.

---

## 0. Firecrawl transport facts (ground truth, from docs + httpbin echo)

- Endpoint: `POST https://api.firecrawl.dev/v2/scrape`, `Authorization: Bearer <FIRECRAWL_API_KEY>`, JSON body `{url, formats, onlyMainContent:false, headers?, waitFor?, proxy?}`.
- **`headers` option IS supported and forwarded**: docs (api-reference/endpoint/scrape, YAML spec): `headers: {type: object, description: "Headers to send with the request. Can be used to send cookies, user-agent, etc."}`. Empirical proof (evidence `usajobs_relay_diag.json`): `httpbin.org/headers` scraped via firecrawl with `headers:{"X-S39P-Probe":"relay-test-42","User-Agent":"s39p-test-agent/1.0"}` — target echoed both back verbatim.
- Transport is a **browser render** (target saw Chrome sec-ch-ua, `Referer: https://www.google.com/`); custom headers **override** the defaults (custom UA replaced Chrome UA in the echo).
- JSON API responses come back inside `data.markdown` with **markdown-escaped brackets** (`\[`, `\\"`). Recover the JSON with `re.sub(r"\\(.)", r"\1", md)` then `json.loads`. `data.metadata.statusCode` carries the true target status; 200-envelope with `success:true` even when the target returned 4xx.
- URLs with **embedded credentials are rejected**: `https://user:pass@host/...` → HTTP 400 `{"code":"BAD_REQUEST","error":"Invalid URL","details":[{"path":["url"],"message":"Invalid URL"}]}`.

---

## (a) USAJOBS — VERDICT: **RELAY-WORKS**

| Lane | Result |
|---|---|
| Direct HK + auth headers | 403 Akamai `Access Denied` (baseline, unchanged) |
| Firecrawl, no auth headers | target 400 (api.usajobs.gov host: IIS "Bad Request - Invalid Hostname") |
| Firecrawl + `headers` | **200, JSON with SearchResultItems** (data.usajobs.gov host) |

**Working endpoint spec (the relay):**
```
POST https://api.firecrawl.dev/v2/scrape
Authorization: Bearer <FIRECRAWL_API_KEY>            # ingest/.env FIRECRAWL_API_KEY
Content-Type: application/json
{
  "url": "https://data.usajobs.gov/api/search?Keyword=product%20manager&LocationName=United%20States&ResultsPerPage=10",
  "formats": ["markdown"],
  "onlyMainContent": false,
  "headers": {"User-Agent": "<USAJOBS_USER_AGENT>",        # ingest/.env — must be the registered email
              "Authorization-Key": "<USAJOBS_API_KEY>",     # ingest/.env
              "Accept": "application/json"}
}
```
Response: `data.markdown` = the USAJOBS JSON (markdown-escaped) → unescape `\\(.)`→`\1` → `json.loads`. `data.metadata`: `statusCode:200`, `contentType:"application/hr+json; charset=utf-8"`, `proxyUsed:"basic"`. 1 credit per page.

**Host caveat (important for the adapter):** through firecrawl, `api.usajobs.gov` returns IIS *"Bad Request - Invalid Hostname"* (400) — use **`data.usajobs.gov`** (the documented host; also the one the `.env` verification note uses). `scripts/role_sweep.py::fetch_usajobs` currently targets `api.usajobs.gov` — switch host when moving to the firecrawl relay path.

**Sample parsed row** (Keyword=product manager, ResultsPerPage=10 → 10 rows, SearchResultCountAll=46):
`title: "Product Manager / Senior Product Manager" | company: "Social Security Administration" | loc: "Woodlawn, Maryland" | url: https://www.usajobs.gov:443/job/865315600 | posted: (PublicationStartDate)`
Row fields map 1:1 to the existing adapter: `MatchedObjectDescriptor.PositionTitle / OrganizationName / PositionLocation[0].LocationName / PositionURI / UserArea.Details.JobSummary` (full JD present, 493 chars in sample).

Credits: 5 scrape calls / 4 charged (2× target-400, 3× 200 = httpbin 1 + usajobs 2 + …). See §0 accounting.

---

## (b) BuiltIn — VERDICT: **RELAY-WORKS** (Cloudflare passes; card extraction trivial)

| Lane | Result |
|---|---|
| Direct HK | 403 Cloudflare "Just a moment…" |
| Firecrawl | **200**, markdown 43.9 KB, rawHtml 590 KB, 20–25 job cards per page |

**Working endpoint spec:**
```
POST https://api.firecrawl.dev/v2/scrape
Authorization: Bearer <FIRECRAWL_API_KEY>
{ "url": "https://www.builtin.com/jobs?search=product%20manager",
  "formats": ["markdown","rawHtml"], "onlyMainContent": false, "waitFor": 3000 }
```
Pagination: `&page=2…` (page links present in markdown). 1 credit/page.

**URL-shape caveat:** only the **query-param search SSRs the filtered list** (`/jobs?search=product%20manager` → 25 cards, 23 PM-titled). The path-style role/city URLs — `/jobs/senior-product-manager` and `/jobs/product-manager/jobs?city=new-york` — SSR the **generic "Top Tech Jobs" feed** (keyword NOT applied server-side).

**Card structure (from markdown, stable and regex-friendly):**
```
[![Logo](cdn...)](https://builtin.com/company/{slug})   ← company block
[Datadog](https://builtin.com/company/datadog)          ← company name + link
## [Product Operations Manager](https://builtin.com/job/{slug}/{id})   ← title + job link
18 Minutes AgoSaved                                    ← posted (also "Reposted N Ago")
Easy Apply
Hybrid                                                  ← work type (Remote or Hybrid|Hybrid|In-Office)
New York, NY, USA                                       ← location (or "N Locations")
204K-255K Annually / Senior level / Categories • … / JD paragraph / Top Skills:…
```

**Sample parsed row:** `title: "Product Operations Manager" | company: "Datadog" | loc: "New York, NY, USA" (Hybrid) | url: https://builtin.com/job/product-operations-manager/11701108 | posted: "18 Minutes Ago"`.
Parser: split on `^## \[…\]\(https://builtin\.com/job/…\)` blocks; company from `\[…\]\(https://builtin\.com/company/…\)`; loc from the line after the work-type line.

Credits: 3 scrape calls / 3 charged (city page, role page, search page).

---

## (c) Otta + Himalayas — direct HK reachability (no firecrawl for reachability)

### Himalayas — VERDICT: **DIRECT-HK-WORKS** (open JSON firehose; SSR pages CF-walled)

- **JSON API works from HK, no key:** `GET https://himalayas.app/jobs/api?limit=20&offset=0` → 200 `application/json` (~130 KB/20 rows). Top-level: `comments, updatedAt, offset, limit, totalCount, nextCursor, jobs`. **Cursor pagination preferred** (API `comments` field: "Cursor pagination is now available… Pass the nextCursor value back as ?cursor=. offset is deprecated").
- Row schema: `title, companyName, companySlug, applicationLink, guid, description (full JD), excerpt, locationRestrictions[], timezoneRestrictions[], employmentType, seniority, minSalary/maxSalary/currency/salaryPeriod, categories, parentCategories, pubDate, expiryDate, companyLogo`.
- **No server-side keyword search**: `query=`, `search=`, `keyword=`, `title=`, `categories=`, `locationFilter=` are all ignored (totalCount stays ≈122.7K, titles unfiltered). It is a **full firehose** — filter client-side (title/categories/locationRestrictions) while walking the cursor.
- SSR pages (`himalayas.app/jobs?query=…`) are **Cloudflare-walled from HK** (403 "Just a moment…"); firecrawl passes CF (200, 40 cards) but the `query` param is not SSR-applied there either.
- Sample row: `title: "Senior Account Director, Blavity Media Group" | company: "Blavity Inc." | loc: ["United States"] | url: https://himalayas.app/companies/blavity-inc/jobs/senior-account-director-blavity-media-group`.

### Otta (Welcome to the Jungle) — VERDICT: **WALLED (auth-gated GraphQL; no public JSON)**

- Reachable from HK (all 200): `otta.com` (marketing, "Welcome To The Jungle UK (formerly Otta)"), `app.otta.com/` + `/login` (44 KB SPA shell, JS at `static.otta.com/frontends/search-wttj/assets/index-*.js`), `api.otta.com/` (alive/version).
- The search SPA talks **Apollo GraphQL → `https://api.exp.welcometothejungle.com/graphql`** (`credentials:"include"`; CSRF headers `X-CSRF-Token`/`X-XSRF-Token` from cookies — found in the bundle).
- GraphQL endpoint is HK-reachable and answers anonymous POSTs, but **auth-gated**: `{__schema{queryType{fields{name}}}}` → `{"errors":[{"message":"Unauthorized"}]}`; `{user{__typename}}` → `data.user=null + "Unauthenticated"`. No SSR job cards (SPA). WTTJ main site: **AWS WAF challenge** from HK (`x-amzn-waf-action: challenge`, HTTP 202, CloudFront).
- Practical: job search needs an account session (signup + cookie/CSRF flow) — same playbook as the careeret partner account, but no public/anonymous surface to relay.

---

## (d) Careerjet v4 via firecrawl relay — VERDICT: **RELAY-BROKEN** (both variants; double-blocked)

Baseline: direct HK with `Authorization: Basic <base64(KEY:)>` + `Referer: <CAREERJET_REFERER>` against `https://search.api.careerjet.net/v4/query` → **200, 6165 hits** (HK IP allowlisted, unchanged). Sample row: `title: "Principal Product Manager - Technical, External Services, AWS Billing" | company: "Amazon" | url: jobviewtrack.com/... (142-char desc)`.

| Relay variant | Firecrawl response |
|---|---|
| basic-auth-in-URL `https://<KEY>:@search.api.careerjet.net/v4/query?…` | **HTTP 400** `{"code":"BAD_REQUEST","error":"Invalid URL","details":[{"path":["url"]}]}` — firecrawl rejects credential URLs (0 credits) |
| `headers` relay `{Authorization: Basic …, Referer: …, User-Agent: …}` | **HTTP 500** `{"code":"SCRAPE_SITE_ERROR","error":"The URL failed to load in the browser with error code \"ERR_BLOCKED_BY_CLIENT\" …"}` — firecrawl's browser transport blocks the auth-header'd API fetch (1 credit charged) |

Even if the transport loaded it, careerjet v4 enforces the **publisher IP allowlist** on the connecting IP — firecrawl's rotating US datacenter egress is not allowlisted (the same reason the Azure GHA lane 403s). So firecrawl cannot serve as the careerjet relay for the GHA lane.

Side checks: v3 public endpoint `public.api.careerjet.net/p/3/search` = **connection refused** from HK (retired). Mission-suggested host `api.careerjet.com/search/results` was not pursued — the live verified v4 host is `search.api.careerjet.net`.

**GHA-lane options for careerjet (next actions):** (1) keep careerjet on the HK lane (works; already the case), (2) allowlist a fixed-egress relay we control via the automated partner-account IP submit (`scripts/careerjet_allowlist/15_ip_submit.py --auto`, allowlist changes are immediate) — e.g. the Netlify edge leg, then relay v4 through it, (3) GHA egress IPs rotate across Azure ranges — not allowlistable.

---

## Verdict summary

| Target | Verdict | Transport |
|---|---|---|
| USAJOBS | **RELAY-WORKS** | firecrawl + `headers{User-Agent, Authorization-Key}` → `data.usajobs.gov` (NOT api.usajobs.gov) |
| BuiltIn | **RELAY-WORKS** | firecrawl plain scrape → `builtin.com/jobs?search=<kw>` (CF passes; `?search=` is the only SSR filter) |
| Himalayas | **DIRECT-HK-WORKS** | `himalayas.app/jobs/api` firehose, cursor pagination, client-side filter |
| Otta | **WALLED** | auth-gated GraphQL (`api.exp.welcometothejungle.com/graphql`), WTTJ site AWS-WAF; no public JSON |
| Careerjet | **RELAY-BROKEN** | firecrawl rejects cred-URLs (400) and browser-blocks header-auth APIs (500); IP allowlist would fail anyway |

## Next actions
1. Wire a `usajobs_firecrawl` relay into the GHA lane: swap host to `data.usajobs.gov`, forward `USAJOBS_USER_AGENT`/`USAJOBS_API_KEY` via the `headers` option, unescape+`json.loads` the markdown; ~1 credit/page, 46+46… paginated.
2. Add a `builtin_firecrawl` engine for the GHA lane (`/jobs?search=<query>&page=N`, card regex above); ~1 credit/page.
3. Consider a keyless `himalayas` engine on the HK lane (or GHA if the API tolerates datacenter IPs — untested from Azure): walk `/jobs/api` cursor, client-side US+PM filter.
4. Careerjet on GHA: do not use firecrawl; evaluate the Netlify-leg + IP-allowlist option.
