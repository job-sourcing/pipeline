"""S32 probe 11: rate-limit ceiling measurement — burst requests, count blocks."""
import sys, re, time
sys.path.insert(0, '/home/z/research/ingest')
from curl_cffi import requests as cffi
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}
SEARCH = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
# rotate f_C across known URNs to vary requests meaningfully
URNS = ["696485","3374179","82350899","90534028","2039334","1035","1441","1337"]
t0, codes, sizes = time.time(), {}, []
N = 80
for i in range(N):
    urn = URNS[i % len(URNS)]
    r = cffi.get(SEARCH, params={"f_C": urn, "location": "United States", "f_TPR": "r2592000", "sortBy": "DD", "start": str((i//8)*10)},
                 headers=UA, impersonate="chrome131", timeout=30, allow_redirects=False)
    codes[r.status_code] = codes.get(r.status_code, 0) + 1
    sizes.append(len(r.text))
    if r.status_code != 200:
        print(f"  req {i}: HTTP {r.status_code} {len(r.text)}B loc={r.headers.get('location','-')[:60]}")
        if r.status_code == 429: break
    time.sleep(0.25)
print(f"burst: {N} reqs in {time.time()-t0:.0f}s -> codes={codes}")
print("size distribution: min/median/max:", min(sizes), sorted(sizes)[len(sizes)//2], max(sizes))
small = sum(1 for s in sizes if s < 1000)
print("tiny responses (<1KB = stubs/challenges):", small)
