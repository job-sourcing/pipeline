"""S32 probe 1: is the LinkedIn guest search endpoint alive from this
egress? Company-keyword search — the exact-card-string matching route."""
import sys, time
sys.path.insert(0, '/home/z/research/ingest')
from curl_cffi import requests as cffi

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}

def guest_search(keywords: str, location: str = "United States", start: int = 0, f_C: str = ""):
    params = {
        "keywords": keywords, "location": location,
        "f_TPR": "r2592000", "sortBy": "DD", "start": str(start),
    }
    if f_C: params["f_C"] = f_C
    url = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
    t0 = time.time()
    r = cffi.get(url, params=params, headers=UA, impersonate="chrome131", timeout=30, allow_redirects=False)
    return r, time.time() - t0

if __name__ == "__main__":
    kw = sys.argv[1] if len(sys.argv) > 1 else "Govee"
    r, dt = guest_search(kw)
    print(f"kw={kw!r} -> HTTP {r.status_code} in {dt:.1f}s, {len(r.text)}B, final-url={r.headers.get('location','-')[:80]}")
    # count cards
    import re
    ids = re.findall(r'urn:li:jobPosting:(\d+)', r.text)
    titles = re.findall(r'base-search-card__title[^>]*>(.*?)</h3>', r.text)
    comps = re.findall(r'base-search-card__subtitle[^>]*>\s*<a[^>]*>\s*(.*?)\s*</a>', r.text)
    print(f"cards: {len(set(ids))} unique ids; {len(titles)} titles")
    for t, c in list(zip(titles, comps))[:10]:
        print(f"  [{c[:32]:32s}] {t[:60]}")
