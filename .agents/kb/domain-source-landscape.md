# Deep domain reference (moved verbatim from SKILL.md §1 — read on demand). — The 4-tier source landscape

## 1. The Landscape — 4 Tiers of Job Data Sources

The market is NOT monolithic. Vendors in different tiers serve different use cases. Conflating them leads to bad architectural decisions.

### Tier 0 — Free, no-auth, public job board APIs (verified working)

These are the easiest entry point. They return structured JSON with full job descriptions, no auth, no rate limit issues at personal scale.

| Source | Endpoint pattern | Coverage | Verified |
|--------|------------------|----------|----------|
| **Greenhouse Job Board API** | `boards-api.greenhouse.io/v1/boards/{slug}/jobs?per_page=500` | ~7,500 tech companies (Stripe, Airbnb, etc.) | ✅ Working 2026-08-25 — Stripe returned 585 jobs in one response |
| **Lever Postings API** | `api.lever.co/v0/postings/{slug}?limit=1000` | ~5,000 tech companies | ✅ Working — Plaid, Coursera (slugs are case-sensitive) |
| **Ashby Job Posting API** | `api.ashbyhq.com/posting-api/job-board/{slug}` | ~3,000 tech/AI companies (OpenAI, Shopify, Anthropic, Notion, Vercel) | ✅ Working — OpenAI returned 754 jobs in single 12.4MB response |
| **SmartRecruiters public postings** | `api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100` | ~4,000 mid-market/enterprise | ✅ Working — supports `limit` + `offset` pagination |
| **Remotive** | `remotive.com/api/remote-jobs?limit=N` | Remote jobs (24-hour delay; ToS forbids resubmission to other aggregators) | ✅ Working |
| **Jobicy** | `jobicy.com/api/v2/remote-jobs?count=N` | Remote jobs (real-time, friendlier ToS than Remotive) | ✅ Working |
| **TheMuse** | `themuse.com/api/public/jobs?page=N&limit=M` | 407K total jobs | ✅ Working |
| **RemoteOK** | `remoteok.com/api` | Remote tech jobs | ✅ Working |
| **WeWorkRemotely RSS** | `weworkremotely.com/remote-jobs.rss` | Remote jobs (RSS only; JSON endpoint is 403) | ✅ Working |
| **Jobtechdev (Sweden)** | `jobsearch.api.jobtechdev.se/search?q=KEYWORD` | Swedish public employment service (gov open data) | ✅ Working |
| **LinkedIn Guest API** | `linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search` | ~500 jobs per (keywords, location) query | ✅ Working via `curl_cffi` Chrome131 impersonation — no auth, no proxy |

### Tier 1 — Self-serve paid aggregators

These vendors package scraped data into a unified API with transparent pricing.

| Vendor | Pricing | Coverage | Use case |
|--------|---------|----------|----------|
| **Techmap** | $1/1K jobs; free 1K/month | 407M jobs, 250 countries | Bulk/historical backfill |
| **TheirStack** | $49-$5,500/mo; 200 credits free | 225M+ jobs, 352K sources, real-time | Production-scale multi-source; best $/job ratio |
| **Coresignal** | $49-$1,500/mo; 14-day trial | 399M+ jobs (LinkedIn, Indeed, Glassdoor, Wellfound) | LinkedIn depth; recruiter contacts |
| **Fantastic.jobs** | $1/1K jobs via RapidAPI | 14M+ jobs/month | Self-serve alternative |
| **JobDataAPI.com** | Flat monthly plans | 6.8M+ jobs (root endpoint public, filtering gated) | Simpler schema, flat-fee model |
| **Hirebase** | $0.30 per run | 300K+ career pages, 80+ ATS platforms | Pay-per-run for ad-hoc bulk pulls |

### Tier 2 — Enterprise job data marketplaces (sales-led)

| Vendor | Pricing | Notes |
|--------|---------|-------|
| **LinkUp** | Enterprise-only, no public pricing | 350M+ postings from 86K+ employer career sites; cleanest legal posture; acquired by GlobalData late 2024 |
| **Revelio Labs** | Enterprise-only | 4.1B+ historical postings; workforce intelligence |
| **Crustdata** | Custom | Real-time webhooks; sales-intel oriented |

### Tier 3 — Scraping-as-a-service (legally grey)

| Vendor | Pricing | Use case |
|--------|---------|----------|
| **Bright Data** | $0.75/1K Scraper API records; $2.50/1K dataset; free 5K/mo | ISO 27001, GDPR posture; widest ecosystem; ToS risk on customer |
| **Oxylabs** | $49/mo Scraper API; $1K/mo datasets | Comparable to Bright Data |
| **Smartproxy** | Proxy-only pricing | Infrastructure layer only |
| **ScraperAPI** | Credit-based | Similar to Oxylabs |
| **Apify marketplace** | Per-Actor pricing | Pre-built scrapers for LinkedIn, Indeed, Glassdoor, etc. |

### Tier 4 — Defunct / closed / restricted (DO NOT use)

- **Indeed Publisher API** — killed 2023, never replaced. Today's Indeed APIs only push jobs INTO Indeed.
- **LinkedIn Job Posting API** — explicitly states "not accepting new partnerships". Even approved partners can only POST jobs, not browse.
- **Yahoo BOSS Jobs API** — discontinued March 2016.
- **Google Cloud Talent Solution** — NOT an aggregator. It's a search/matching API for your OWN job corpus. You have to source the jobs first.

---
