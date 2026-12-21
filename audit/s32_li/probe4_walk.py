"""S32 probe 4: keyword deep-walk + rate-limit measurement + end-of-serving shape."""
import sys, re, time
sys.path.insert(0, '/home/z/research/ingest')
from curl_cffi import requests as cffi
from collections import Counter
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}
SEARCH = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"

def cards(html):
    out = []
    for m in re.finditer(r'data-entity-urn="urn:li:jobPosting:(\d+)"(.*?)</li>', html, re.DOTALL):
        jid, card = m.groups()
        c = re.search(r"hidden-nested-link[^>]*>\s*(.*?)\s*</a>", card, re.DOTALL)
        out.append((jid, c.group(1).strip() if c else ""))
    return out

kw = sys.argv[1]
target = sys.argv[2].lower() if len(sys.argv) > 2 else kw.lower()
all_cards, target_cards = [], []
t_start = time.time()
n_req = 0
for page in range(25):
    r = cffi.get(SEARCH, params={"keywords": kw, "location": "United States", "f_TPR": "r2592000", "sortBy": "DD", "start": str(page*10)},
                 headers=UA, impersonate="chrome131", timeout=30, allow_redirects=False)
    n_req += 1
    cs = cards(r.text)
    status, size = r.status_code, len(r.text)
    tgt = [(i, c) for i, c in cs if target in c.lower()]
    all_cards += cs; target_cards += tgt
    print(f"page {page:2d} start={page*10:3d}: HTTP {status} {size:6d}B cards={len(cs):3d} target={len(tgt)} elapsed={time.time()-t_start:5.1f}s")
    if status != 200 or size < 200 or not cs:
        print("  -> STOP (end/block)")
        if size < 5000 and size > 0:
            print("  tail body:", r.text[:300].replace("\n"," ")[:280])
        break
    time.sleep(1.0)
print(f"\nTOTAL: {n_req} reqs, {len(all_cards)} cards, {len(set(i for i,_ in all_cards))} unique, target-cards={len(target_cards)}")
print("top companies:", Counter([c for _,c in all_cards]).most_common(10))
print("target matches:", target_cards[:8])
