"""S32 probe 5: keyword coverage scan across the LinkedIn-only tail cohort."""
import sys, re, time, json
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
        l = re.search(r"job-search-card__location[^>]*>\s*(.*?)\s*</span>", card, re.DOTALL)
        t = re.search(r"base-search-card__title[^>]*>\s*(.*?)\s*</h3>", card, re.DOTALL)
        out.append((jid, c.group(1).strip() if c else "", (t.group(1).strip() if t else ""), (l.group(1).strip() if l else "")))
    return out

COHORT = [
    ("Govee", "govee"), ("VeSync", "vesync"), ("VAVA", "vava"), ("EVE Energy", "eve energy"),
    ("JinkoSolar", "jinkosolar"), ("Renogy", "renogy"), ("Jackery", "jackery"),
    ("HeyTea", "heytea"), ("HeyGen", "heygen"), ("TigerGraph", "tigergraph"),
    ("TDengine", "tdengine"), ("Temu", "temu"), ("UniUni", "uniuni"),
    ("Century Games", "century games"), ("GrubMarket", "grubmarket"),
    ("Shokz", "shokz"), ("Renpho", "renpho"), ("Dreo", "dreo"),
    ("Bluetti", "bluetti"), ("Zendure", "zendure"), ("Olight", "olight"),
    ("Hollyland", "hollyland"), ("Aputure", "apture"), ("Zepp Health", "zepp"),
    ("XREAL", "xreal"), ("Anycubic", "anycubic"), ("Elegoo", "elegoo"),
    ("Creality", "creality"), ("Baseus", "baseus"), ("MINISO", "miniso"),
    ("Tims China", "tims"), ("XTransfer", "xtransfer"), ("LianLian", "lianlian"),
    ("Skyworth", "skyworth"), ("Otter.ai", "otter.ai"), ("BentoML", "bentoml"),
    ("AFFiNE", "affine"), ("OpusClip", "opusclip"), ("Retell AI", "retell"),
    ("LlamaIndex", "llamaindex"), ("Onyx", "danswer"), ("GPTZero", "gptzero"),
    ("PixVerse", "pixverse"), ("FinalRound AI", "finalround"),
]
results = []
for name, kw in COHORT:
    try:
        r = cffi.get(SEARCH, params={"keywords": kw, "location": "United States", "f_TPR": "r2592000", "sortBy": "DD", "start": "0"},
                     headers=UA, impersonate="chrome131", timeout=30, allow_redirects=False)
        cs = cards(r.text)
        tgt = [(i, c, t, l) for i, c, t, l in cs if kw.split()[0].lower() in c.lower()]
        results.append({"company": name, "kw": kw, "http": r.status_code, "cards": len(cs), "matches": len(tgt),
                        "sample": [(c, t, l) for i, c, t, l in tgt[:3]]})
        print(f"{name:15s} kw={kw:12s} HTTP {r.status_code} cards={len(cs):2d} matches={len(tgt)}")
        if tgt: 
            for c, t, l in [(c,t,l) for i,c,t,l in tgt[:2]]: print(f"    [{c[:26]:26s}] {t[:48]:48s} {l[:24]}")
    except Exception as e:
        results.append({"company": name, "kw": kw, "error": str(e)[:80]})
        print(f"{name:15s} ERROR {str(e)[:60]}")
    time.sleep(0.8)
json.dump(results, open("probe5_results.json", "w"), indent=1)
print("\nsummary:", sum(1 for r in results if r.get("matches",0)>0), "/", len(results), "companies have LinkedIn-guest US postings via keyword")
