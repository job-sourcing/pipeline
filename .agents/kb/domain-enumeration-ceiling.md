# kb: the enumeration ceiling — the measured tenant-discovery map (S57)

> The S56/S57 discovery rounds measured, per platform, how many ATS tenants
> actually exist, how many a crawl can see, and how many survive a probe.
> Read this before promising a discovery yield, and before adding a new
> platform to the harvest.

## 1. The three numbers per platform (and which one people quote wrongly)

For every vendor-domain ATS there are three different counts:

1. **The addressable market** — how many tenants the vendor has (their
   marketing number, minus the ones not on the vendor's subdomain form).
2. **The crawl-visible pool** — how many distinct slugs Common Crawl's URL
   index has ever seen. This is a SAMPLE: it depends on which career pages
   were crawled, and it is always smaller than (1) — often by 30-50%, and
   for small platforms by 100%.
3. **The verified-live rate** — of a discovered pool, the fraction whose
   board API answers live *today*. This is the only number that matters for
   yield, and it must be measured per platform on a random sample.

**The trap:** quoting (2) as if it were (3). "6,891 iCIMS tenants" is a
census of dead hosts; "0 live of 6,891 verified" is the finding.

## 2. The measured table (S57, 2026-12-21)

| platform | pool (16 collections) | verified live | live rate | notes |
|---|---|---|---|---|
| bamboohr | 10,762 | 8,452 | **79%** | the single biggest win; subdomain form is durable |
| smartrecruiters | 2,926 | 2,847 | **97%** | JSON API, almost no churn |
| teamtailor | 2,968 | 2,300 | **88%** | JSON-Feed at `/jobs.json` |
| recruitee | 2,806 | 1,164 | 93% | SSR HTML only (no JSON feed) |
| greenhouse | 11,133 | 4,002 | ~70% | near its ~8-10k ceiling |
| ashby | 6,086 | 3,066 | 52% | |
| personio | 5,348 | 2,035 | 45% | the 42x jump was a SURT fix (`.jobs.personio.de`) |
| workable | 10,050 | 2,177 live | 31% live / **69% shell** | the XML feed is the real census (4,887) |
| workday | 3,833 | 1,034 | **~5%** at the throttled rate | pair form `tenant\|wdN` resolves the instance; Workday 429s hard |
| taleo | 478 | 380 | — | needs `(tenant, section)` pairs from crawl PATHS |
| **icims** | 6,891 | **0** | **0%** | **the whole pool is NXDOMAIN** — iCIMS tenants do not survive on vendor subdomains |
| jobvite | 26 | — | 96% dead (S56) | end-of-life platform |
| sapsf / successfactors | 0 | — | — | zero vendor-domain boards; the Career-Site-Builder migration moved everyone to customer domains |
| breezy / talentadore / trakstar / tribepad / pinpoint | ~0-373 | — | — | **CC misses them entirely** — name-derivation is the only route |

## 3. The families that are NOT enumerable from the vendor domain

- **Path-based tenants** (no slug in the host): paylocity
  (`recruiting.paylocity.com/…`), paycom (`www.paycomonline.net/v4/ats/
  web.php/{org}`), isolved (`{sub}.isolvedhire.com` — actually subdomain, but
  tiny), workstream (`www.workstream.us/j/{org}`), rippling
  (`ats.rippling.com/{org}`), mokahr (`app.mokahr.com/social-recruitment/{org}`).
  These ARE enumerable — but from the URL **path**, not the host. Use a
  `pathN` SURT mode, not `sub`.
- **Customer-domain tenants**: SuccessFactors, UKG, Radancy, most
  Cornerstone/Oracle HCM. Discovery = company-site crawling (the
  board-detect lane), never a vendor-domain scan.

## 4. The ceiling arithmetic (answer to "is there 10x more?")

Addressable vendor-domain tenants ≈ 150-200k globally. Directory at S57:
108,272 rows / 51,751 live. **Headroom on tenants: 2-4x.**
The 10x is real in **jobs** (51,751 live boards → 1.62M postings; the
enumerable market is ~5-6M postings) and in the **pending pools** the drain
classifies on cadence.

## 5. The discovery channels, ranked by measured yield per hour

1. **Common Crawl via the seek harvester** (binary search over the sorted
   cluster.idx) — the engine. ~3 min per collection for all 26 platforms.
2. **A public full-tenant feed** when one exists (Workable's XML) — a
   complete census, zero probing. Look for one first.
3. **Name-derivation + probe** — the only channel for platforms CC misses
   (4.5% hit rate on the LCA backbone at 8 probes/s).
4. **Wayback CDX** — reachable through the relay (`matchType=prefix` works;
   `matchType=domain` times out); 298 CDX pages for `boards.greenhouse.io`,
   but each page query takes 30-60s and the service 503s under load. An
   opportunistic lane, not a pipeline.
5. **crt.sh / CT logs** — dead for wildcard-cert providers (measured S56).
6. **SERP `site:` queries** — dead by tooling (zai 429s after 20-50).

## 6. The extraction-mode cheat sheet

| platform | SURT prefix | mode | slug |
|---|---|---|---|
| greenhouse | `io,greenhouse,boards)` / `job-boards)` | path | component 1 |
| greenhouse api | `io,greenhouse,boards-api)` | path3 | after `v1/boards/` |
| lever | `co,lever,jobs)` / `eu,lever,jobs)` | path | component 1 |
| ashby | `com,ashbyhq,jobs)` / `com,ashbyhq,api)` | path / path3 | |
| workable | `com,workable,apply)` / `com,workable,` | path / sub | |
| bamboohr | `com,bamboohr,` | sub | 1st label after |
| icims | `com,icims,` | sub | (dead pool) |
| workday | `com,myworkdayjobs,` | sub-wd / sub-wd-pair | `tenant\|wdN` |
| personio | `de,personio,jobs,` / `com,personio,jobs,` | **sub3** | |
| teamtailor | `com,teamtailor,` | sub | |
| jazzhr | `com,applytojob,` | sub | |
| recruitee | `com,recruitee,` | sub | |
| pinpoint | `com,pinpointhq,` | sub | |
| trakstar | `com,trakstar,hire,` | **sub3** | |
| talentadore | `com,talentadore,careers,` | sub3 | |
| taleo | `net,taleo,` | sub (+ PATH pairs) | sections unguessable |
| rippling | `com,rippling,ats)` | path | |
| mokahr | `com,mokahr,app)` | path2 | |
| breezy | `hr,breezy,` (**not** `com,`) | sub | |
