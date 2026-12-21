"""S32 probe 9: FULL cohort scan — the definitive LinkedIn-guest coverage number."""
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

def norm(s): return re.sub(r'[^a-z0-9]', '', s.lower())

def typeahead(q):
    try:
        r = cffi.get(TA, params={"query": q, "type": "company"}, headers=UA, impersonate="chrome131", timeout=20)
        return r.json()
    except Exception: return []

def feed(urn, pages=5):
    rows = []
    for p in range(pages):
        r = cffi.get(SEARCH, params={"f_C": urn, "location": "United States", "f_TPR": "r2592000", "sortBy": "DD", "start": str(p*10)},
                     headers=UA, impersonate="chrome131", timeout=30, allow_redirects=False)
        cs = cards(r.text)
        if not cs: break
        rows += cs
        time.sleep(0.35)
    return rows

COHORT = ["Govee","VeSync","VAVA","EVE Energy","JinkoSolar","Renogy","Jackery","HeyTea","HeyGen",
          "TigerGraph","TDengine","Temu","UniUni","Century Games","GrubMarket","Shokz","Renpho",
          "Dreo","Bluetti","Zendure","Olight","Hollyland","Aputure","Zepp Health","XREAL","Anycubic",
          "Elegoo","Creality","Baseus","MINISO","Tims China","XTransfer","LianLian","Skyworth",
          "Otter.ai","BentoML","AFFiNE","OpusClip","Retell AI","LlamaIndex","Onyx","GPTZero",
          "PixVerse","FinalRound AI","Databend","StarRocks","Firework","Notta","Sider","Pollo AI",
          "Vidnoz","Fotor","BougeRV","Ecoflow","Sengled","Moondrop","Sharge","XGIMI","Torras",
          "Timekettle","Zhiyun","Wyze","Aqara","SwitchBot","Petlibro","MINISO Group","Mixue","Merach"]

results = {}
n_req = 0
for name in COHORT:
    hits = typeahead(name); n_req += 1
    nq = norm(name)
    # entity candidates: displayName contains the normalized query (handles 'VeSync (CN)', 'JinkoSolar Co.')
    ents = [h for h in hits if nq in norm(h.get("displayName",""))][:5] or hits[:1]
    agg, ents_used = [], []
    for h in ents:
        rows = feed(h["id"]); n_req += 1 + (len(rows)//10)
        for c in rows:
            agg.append({**c, "entity": h.get("displayName")})
        ents_used.append((h["id"], h.get("displayName"), len(rows)))
        if not rows: continue
    # dedup by job id
    seen, dedup = set(), []
    for c in agg:
        if c["id"] not in seen: seen.add(c["id"]); dedup.append(c)
    results[name] = {"entities": ents_used, "us_rows": len(dedup), "sample": dedup[:3]}
    flag = "●" if dedup else "○"
    print(f"{flag} {name:16s} entities={len(ents)} us_rows={len(dedup):3d} " +
          " ".join(f"[{n}:{r}]" for _, n, r in ents_used[:3]))
    time.sleep(0.3)
json.dump(results, open("probe9_cohort_results.json","w"), indent=1)
n_with = sum(1 for v in results.values() if v["us_rows"]>0)
print(f"\n=== LINKEDIN-GUEST COVERAGE: {n_with}/{len(results)} companies, {n_req} requests ===")
print(f"total US rows: {sum(v['us_rows'] for v in results.values())}")
