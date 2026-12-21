"""S32 probe 6: the FULL company chain — keyword -> card -> detail -> URN -> f_C feed."""
import sys, re, time, json
sys.path.insert(0, '/home/z/research/ingest')
from curl_cffi import requests as cffi
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}
SEARCH = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"

def cards(html):
    out = []
    for m in re.finditer(r'data-entity-urn="urn:li:jobPosting:(\d+)"(.*?)</li>', html, re.DOTALL):
        jid, card = m.groups()
        c = re.search(r"hidden-nested-link[^>]*>\s*(.*?)\s*</a>", card, re.DOTALL)
        l = re.search(r"job-search-card__location[^>]*>\s*(.*?)\s*</span>", card, re.DOTALL)
        t = re.search(r"base-search-card__title[^>]*>\s*(.*?)\s*</h3>", card, re.DOTALL)
        d = re.search(r'datetime="([^"]+)"', card)
        out.append({"id": jid, "company": c.group(1).strip() if c else "",
                    "title": t.group(1).strip() if t else "", "loc": l.group(1).strip() if l else "",
                    "date": d.group(1) if d else ""})
    return out

def find_urn(job_id):
    d = cffi.get(f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}",
                 headers=UA, impersonate="chrome131", timeout=30, allow_redirects=False)
    m = re.search(r'facetCurrentCompany[=/](\d+)', d.text)
    return m.group(1) if m else None, d.status_code

# step 1: keyword page 0
r = cffi.get(SEARCH, params={"keywords": "VeSync", "location": "United States", "f_TPR": "r2592000", "sortBy": "DD"},
             headers=UA, impersonate="chrome131", timeout=30, allow_redirects=False)
cs = [c for c in cards(r.text) if "vesync" in c["company"].lower()]
print("VeSync cards on kw page0:", [(c["id"], c["title"]) for c in cs])
assert cs, "no VeSync card — chain breaks"

# step 2: URN via detail
urn, st = find_urn(cs[0]["id"])
print(f"detail {cs[0]['id']}: HTTP {st}, facetCurrentCompany URN = {urn}")

# step 3: f_C exhaustive feed (walk pages)
allrows = []
for page in range(10):
    r = cffi.get(SEARCH, params={"f_C": urn, "location": "United States", "f_TPR": "r2592000", "sortBy": "DD", "start": str(page*10)},
                 headers=UA, impersonate="chrome131", timeout=30, allow_redirects=False)
    rows = cards(r.text)
    if not rows: break
    allrows += rows
    time.sleep(0.6)
print(f"f_C={urn} feed: {len(allrows)} rows")
for c in allrows: print(f"  {c['date']:12s} {c['company'][:20]:20s} {c['title'][:50]:50s} {c['loc'][:30]}")
json.dump({"urn": urn, "rows": allrows}, open("probe6_vesync_chain.json","w"), indent=1)
