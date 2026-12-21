"""S32 probe 7: typeahead-driven f_C feed validation (VeSync + Temu + HeyGen)."""
import sys, re, time, json
sys.path.insert(0, '/home/z/research/ingest')
from curl_cffi import requests as cffi
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}
SEARCH = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
TA = "https://www.linkedin.com/jobs-guest/api/typeaheadHits"

def typeahead(q):
    r = cffi.get(TA, params={"query": q, "type": "company"}, headers=UA, impersonate="chrome131", timeout=20, allow_redirects=False)
    try: return r.json()
    except: return []

def feed(urn, loc="United States", pages=10):
    rows = []
    for p in range(pages):
        r = cffi.get(SEARCH, params={"f_C": urn, "location": loc, "f_TPR": "r2592000", "sortBy": "DD", "start": str(p*10)},
                     headers=UA, impersonate="chrome131", timeout=30, allow_redirects=False)
        cs = cards(r.text)
        if not cs: break
        rows += cs
        time.sleep(0.5)
    return rows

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

for name in ["VeSync", "Temu", "HeyGen", "Govee", "Renogy", "JinkoSolar"]:
    hits = typeahead(name)
    print(f"\n== {name}: typeahead ->", [(h.get("id"), h.get("displayName")) for h in hits[:4]])
    # pick exact-name match, else first
    exact = [h for h in hits if h.get("displayName","").strip().lower() == name.lower()]
    pick = exact[0] if exact else (hits[0] if hits else None)
    if not pick: print("   no company hit"); continue
    urn = pick["id"]
    rows = feed(urn)
    print(f"   f_C={urn} ({pick['displayName']}): {len(rows)} US cards")
    for c in rows[:6]: print(f"     {c['date']:12s} {c['title'][:55]:55s} {c['loc'][:28]}")
    json.dump({"name": name, "urn": urn, "rows": rows}, open(f"probe7_{name.replace(' ','_').replace('.','')}.json","w"), indent=1)
