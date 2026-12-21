import sys, re
sys.path.insert(0, '/home/z/research/ingest')
from curl_cffi import requests as cffi
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}
r = cffi.get("https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search",
             params={"keywords": sys.argv[1], "location": "United States", "f_TPR": "r2592000", "sortBy": "DD", "start": "0"},
             headers=UA, impersonate="chrome131", timeout=30, allow_redirects=False)
open(f"raw_{sys.argv[1]}.html","w").write(r.text)
# one full card
m = re.search(r'(<li>.*?</li>)', r.text, re.DOTALL)
print(m.group(1)[:2500] if m else "NO <li> — first 800B:", "\n...\n" if m else r.text[:800])
