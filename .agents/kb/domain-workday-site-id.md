# Deep domain reference (moved verbatim from SKILL.md §5 — read on demand). — Workday Job_Posting_Site_ID discovery

## 5. Per-Company Job_Posting_Site_ID Discovery — Systematic Strategy

The Workday site ID problem is the single biggest barrier to scraping Workday at scale. Here's a systematic discovery strategy:

### Strategy A: URL parsing (works for default Workday-hosted tenants)

1. Visit the company's main careers page (e.g., `paypal.com/careers`)
2. Follow redirects — final URL usually lands on `https://{tenant}.wd{1,3,5}.myworkdayjobs.com/{locale}/{site_id}` or `https://careers.{company}.com/...`
3. The site ID is the LAST path segment before `/job/` in any job URL

```python
import requests, re

def discover_workday_site_id(company_careers_url):
    r = requests.get(company_careers_url, allow_redirects=True, timeout=15,
                     headers={'User-Agent': 'Mozilla/5.0'})
    # Look for wday/cxs/ pattern in HTML
    m = re.search(r'/wday/cxs/[^/]+/([^/]+)', r.text)
    if m:
        return m.group(1)
    # Look for myworkdayjobs.com/{locale}/{site_id}/ pattern
    m = re.search(r'myworkdayjobs\.com/[^/]+/([^/]+)', r.text)
    if m:
        return m.group(1)
    # Look for /job/ URL pattern
    m = re.search(r'/job/[^/]+/[^/]+_([^/_]+)_', r.text)
    if m:
        return m.group(1)
    return None
```

### Strategy B: Playwright XHR capture (works for custom-domain tenants)

For tenants that CNAME their own subdomain (e.g., Netflix's `explore.jobs.netflix.net`), URL parsing fails. You need to render the SPA and capture the XHR the page makes to `/wday/cxs/...`.

```python
# Pattern from xhr_capture_test.py in this research
async def discover_via_playwright(url):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, executable_path=CHROME_PATH)
        page = await browser.new_page()
        captured_xhrs = []
        async def on_request(req):
            if '/wday/cxs/' in req.url:
                captured_xhrs.append(req.url)
        page.on('request', on_request)
        await page.goto(url, wait_until='networkidle')
        await page.wait_for_timeout(5000)
        await browser.close()
    # The captured URL contains the site ID
    # Pattern: /wday/cxs/{locale}/{tenant}/{site_id}/jobs
    if captured_xhrs:
        m = re.search(r'/wday/cxs/[^/]+/[^/]+/([^/]+)/jobs', captured_xhrs[0])
        if m:
            return m.group(1)
    return None
```

### Strategy C: ZenRows with js_render (for sites that need a real browser session)

Some Workday tenants return 401 to plain `requests.post` because they require a session cookie established by the SPA's first load. Use ZenRows with `js_render=true` to render the SPA, then the CXS endpoint becomes accessible.

```python
# First fetch the careers page with ZenRows to establish session
# Then POST to CXS endpoint with the cookies from that session
# (This pattern is untested in the prior research but is the documented
# solution for Workday tenants that require session cookies.)
```

### Strategy D: Use existing scrapers

Don't reinvent: the Apify Workday scraper (`apify.com/vamsi-krishna/workday-jobs-scraper`) handles site ID discovery internally. For a personal user, this is the cheapest path — $5 free trial covers 5K-20K results.

### Tenant enumeration at scale

Sources for "which companies use Workday":
- `technologychecker.io/technology/workday` — 2,399 verified companies (free with registration)
- `theirstack.com/en/technology/workday` — 102,460 companies (paid API)
- `workday.com/en-us/w-list.html` — Workday's own Fortune 500 customer list (free, marketing data)
- `enlyft.com/tech/products/workday` — customer list with industry/revenue breakdowns

A realistic Workday scraping pipeline:
1. Download technologychecker.io Workday list (2,399 companies)
2. For each, visit `{company}.com/careers` and follow redirects to discover Workday URL
3. For default-hosted tenants: parse URL for site ID
4. For custom-domain tenants: render with Playwright + capture XHR
5. Store site IDs in a lookup table for subsequent CXS API calls
6. Daily: POST to `/wday/cxs/{tenant}/{site_id}/jobs` for each tenant, store results

---
