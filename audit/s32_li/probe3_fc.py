"""S32 probe 3: f_C company-facet spike + company-jobs page + shape with DOTALL."""
import sys, re, time
sys.path.insert(0, '/home/z/research/ingest')
from curl_cffi import requests as cffi

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}
SEARCH = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"

def cards(html):
    out = []
    for m in re.finditer(r'data-entity-urn="urn:li:jobPosting:(\d+)"(.*?)</li>', html, re.DOTALL):
        jid, card = m.groups()
        t = re.search(r"base-search-card__title[^>]*>\s*(.*?)\s*</h3>", card, re.DOTALL)
        c = re.search(r"hidden-nested-link[^>]*>\s*(.*?)\s*</a>", card, re.DOTALL)
        l = re.search(r"job-search-card__location[^>]*>\s*(.*?)\s*</span>", card, re.DOTALL)
        d = re.search(r'datetime="([^"]+)"', card)
        out.append((jid, t.group(1).strip() if t else "", c.group(1).strip() if c else "",
                    l.group(1).strip() if l else "", d.group(1) if d else ""))
    return out

def search(**params):
    r = cffi.get(SEARCH, params={"location": "United States", "f_TPR": "r2592000", "sortBy": "DD", **params},
                 headers=UA, impersonate="chrome131", timeout=30, allow_redirects=False)
    return r

# 1. f_C spike: Trina URN 696485 (known from sub-agent)
r = search(keywords="", f_C="696485")
cs = cards(r.text)
print(f"f_C=696485 (Trina): HTTP {r.status_code} {len(r.text)}B -> {len(cs)} cards")
for jid, t, c, l, d in cs[:5]: print(f"   [{c[:28]:28s}] {t[:52]:52s} {l[:22]:22s} {d}")

# 2. f_C + keywords combo
r2 = search(keywords="engineer", f_C="696485")
cs2 = cards(r2.text)
print(f"f_C=696485 + kw=engineer: HTTP {r2.status_code} -> {len(cs2)} cards")

# 3. company-jobs page (guest?)
r3 = cffi.get("https://www.linkedin.com/jobs/govee-jobs", headers=UA, impersonate="chrome131", timeout=30, allow_redirects=True)
print(f"jobs/govee-jobs page: HTTP {r3.status_code} {len(r3.text)}B url_now={r3.url[:90]}")
m = re.search(r'f_C=([\d,]+)', r3.text)
print("  f_C param found on page:", m.group(1) if m else None)
cs3 = cards(r3.text)
print(f"  cards on page: {len(cs3)}")
for jid, t, c, l, d in cs3[:5]: print(f"   [{c[:28]:28s}] {t[:52]:52s} {l[:22]:22s} {d}")
