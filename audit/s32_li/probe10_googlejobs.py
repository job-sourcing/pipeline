"""S32 probe 10: Google Jobs vertical via firecrawl — the aggregator that
aggregates EVERYTHING. Question: does it find postings LinkedIn-guest misses?"""
import sys, json, os, re
sys.path.insert(0, '/home/z/research/ingest')
env = open('/home/z/research/ingest/.env').read()
KEY = re.search(r'FIRECRAWL_API_KEY=(\S+)', env).group(1)

import requests
def fc_scrape(url):
    r = requests.post("https://api.firecrawl.dev/v1/scrape",
                      json={"url": url, "formats": ["markdown"], "waitFor": 3000,
                            "onlyMainContent": False},
                      headers={"Authorization": f"Bearer {KEY}"}, timeout=90)
    d = r.json()
    if not d.get("success"): return None, json.dumps(d)[:200]
    return d["data"].get("markdown",""), None

# Google jobs vertical for the zero-LinkedIn companies
for company in ["Govee", "Renogy", "VAVA"]:
    url = f"https://www.google.com/search?q={company.replace(' ','+')}+jobs+USA&ibp=htl;jobs"
    md, err = fc_scrape(url)
    if err: print(f"{company}: ERR {err}"); continue
    # find job-posting-looking lines
    lines = [l for l in md.split("\n") if len(l) > 15 and not l.startswith("[")]
    hits = [l for l in lines if any(k in l.lower() for k in ["posted", "apply", "engineer", "manager", "specialist", "analyst", "coordinator", "associate", "govee", "renogy", "vava"])]
    print(f"\n== {company}: {len(md)}B markdown, {len(hits)} candidate lines ==")
    for h in hits[:12]: print("   ", h[:110])
    open(f"googlejobs_{company}.md","w").write(md)
