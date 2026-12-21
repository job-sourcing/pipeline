# Deep domain reference (moved verbatim from SKILL.md §6 — read on demand). — Cloudflare bypass (Indeed/Glassdoor/ZipRecruiter)

## 6. Bypassing Cloudflare on Indeed / Glassdoor / ZipRecruiter

### What does NOT work (verified hands-on, 2026-08)

- ❌ Plain Playwright (headless) — all 3 sites return Cloudflare challenges
- ❌ Playwright + `playwright-stealth` — same result
- ❌ SeleniumBase UC Mode alone — sites use Cloudflare custom block responses, NOT interactive Turnstile iframes. There is nothing for `uc_click()` to click.
- ❌ `curl_cffi` with Chrome131 impersonation alone — works for LinkedIn guest API (no Cloudflare wall on that endpoint), but DOES NOT bypass Cloudflare on Indeed/Glassdoor/ZipRecruiter. TLS fingerprinting alone is insufficient.
- ❌ Supabase Edge Proxy alone — uses AWS IPs which are ASN-flagged by Cloudflare. Works for LinkedIn guest API caching (faster than curl_cffi due to cache) but cannot defeat Cloudflare Bot Management.
- ❌ Personal VPNs (Mullvad, ProtonVPN) — datacenter IP ranges are flagged. Residential proxies required.

### What DOES work (verified hands-on, 2026-08)

- ✅ **ZenRows** with `js_render=true` + `premium_proxy=true` + `proxy_country=us` + `wait=4000`
  - ZipRecruiter: 200 OK, ~670KB, ~40 articles per page (20 unique after dedup), 8-12s per request, **0 Cloudflare challenges in 5 sequential requests**
  - Glassdoor: 200 OK, ~977KB, 30 jobs extracted from JSON-LD `ItemList` schema, 25s per request
  - LinkedIn: 200 OK but hits authwall (use the guest API endpoint directly instead)
  - Indeed: ❌ Times out — Indeed uses Cloudflare's most aggressive protection. ZenRows returns RESP001 ("Could not get content") even with custom headers and Google referer. **Use Apify Indeed scraper as fallback.**

### ZenRows cost model

| Configuration | Credits per successful request |
|---------------|--------------------------------|
| Base (no special options) | 1 |
| JavaScript rendering only | 5 |
| Premium proxy only | 10 |
| **Both (JS + premium proxy)** | **25** |
| Adaptive Stealth Mode (`mode=auto`) | Dynamic 1-25 |

Plan pricing (shared credit balance across Fetch / Extract / Batch / Browser Sessions):
- Free: 5,000 credits/month
- Build B1: $19/mo for 45,000 credits (= 1,800 ZipRecruiter requests/month at 25 credits each)
- Build B2: $49/mo for ~150,000 credits (= 6,000 ZipRecruiter requests/month)
- Higher tiers scale to 12.5M credits/month

**Cost math for personal scale:** At B1 ($19/mo), you get 1,800 ZipRecruiter/Glassdoor requests/month. If each returns ~30 jobs, that's ~54K jobs/month — well above personal need.

### Sustained scale behavior (validated 2026-08-25)

Ran 5 sequential ZipRecruiter requests with different (keyword, location) tuples:
- 5/5 successes (100%)
- 0 Cloudflare challenges
- Average 9.48s per request
- 84 unique jobs extracted across 5 queries (~17 jobs per query after dedup)

**Extrapolation to 1,800 requests/month (B1 plan):** Expected ~30K jobs/month from ZipRecruiter alone, all at the same success rate. **No evidence of fingerprint-based blocking** at this volume. If scaling to 6,000+ requests/month, monitor for rate-limit responses (429) and add jitter.

**Unverified at higher scale (2M+ requests from same fingerprint strategy):** ZenRows documentation does not specify whether premium_proxy rotates residential IPs per request or holds them in sessions. If held, expect blocking after ~10K-100K requests to the same target. Monitor and re-verify.

### The Apify fallback for Indeed

For Indeed specifically (where ZenRows struggles), use `apify.com/curious_coder/indeed-scraper`:
- $5 free trial covers 5K-20K results
- $0.25-$1.00 per 1K results after that
- 90-95% success rate
- Apify handles the Cloudflare bypass internally — you just call the Apify API

```python
from apify_client import ApifyClient

def fetch_indeed_via_apify(query, location, apify_token):
    client = ApifyClient(apify_token)
    run = client.actor('curious_coder/indeed-scraper').call(run_input={
        'position': query,
        'location': location,
        'maxItems': 100,
    })
    return list(client.dataset(run['defaultDatasetId']).iterate_items())
```

---
