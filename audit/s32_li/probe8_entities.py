"""S32 probe 8: multi-entity aggregation + no-location feed + geoId variant."""
import sys, re, time, json
sys.path.insert(0, '/home/z/research/ingest')
from curl_cffi import requests as cffi
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}
SEARCH = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
TA = "https://www.linkedin.com/jobs-guest/api/typeaheadHits"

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

def feed(params, pages=10):
    rows = []
    for p in range(pages):
        pp = {**params, "start": str(p*10)}
        r = cffi.get(SEARCH, params=pp, headers=UA, impersonate="chrome131", timeout=30, allow_redirects=False)
        cs = cards(r.text)
        if not cs: break
        rows += cs
        time.sleep(0.4)
    return rows

# Govee: no-location global feed + geoId variant
print("== Govee 82532514 variants ==")
for desc, params in [
    ("no-loc + f_TPR", {"f_C": "82532514", "f_TPR": "r2592000", "sortBy": "DD"}),
    ("no-loc, no-TPR", {"f_C": "82532514", "sortBy": "DD"}),
    ("geoId US", {"f_C": "82532514", "geoId": "103644278", "f_TPR": "r2592000", "sortBy": "DD"}),
]:
    rows = feed(params, pages=3)
    locs = {}
    for c in rows: locs[c["loc"]] = locs.get(c["loc"], 0) + 1
    print(f"  {desc:18s}: {len(rows)} cards, locs={list(locs.items())[:6]}")

# GoveeLife entity
rows = feed({"f_C": "110895359", "location": "United States", "f_TPR": "r2592000"}, pages=2)
print(f"  GoveeLife US      : {len(rows)} cards", [c["title"][:40] for c in rows[:3]])

# JinkoSolar all entities
print("\n== JinkoSolar entities ==")
for urn, nm in [("81503115","JinkoSolar Co."), ("81504019","JinkoSolar Technology Co."), ("112728469","JinkoSolar Indo-Pacific")]:
    rows = feed({"f_C": urn, "location": "United States", "f_TPR": "r2592000"}, pages=3)
    print(f"  {nm:28s}: {len(rows)} US cards", [f"{c['title'][:36]}@{c['loc'][:16]}" for c in rows[:2]])

# Renogy entities
print("\n== Renogy entities ==")
for q in ["Renogy", "Renogy US"]:
    r = cffi.get(TA, params={"query": q, "type": "company"}, headers=UA, impersonate="chrome131", timeout=20)
    print(f"  typeahead {q!r}:", [(h.get("id"), h.get("displayName")) for h in r.json()[:5]])
rows = feed({"f_C": "2039334", "f_TPR": "r2592000", "sortBy": "DD"}, pages=3)
locs = {}
for c in rows: locs[c["loc"]] = locs.get(c["loc"], 0) + 1
print(f"  RENOGY global feed: {len(rows)} cards, top locs={sorted(locs.items(), key=lambda x:-x[1])[:8]}")
