"""S32 probe 12: RCA for zero-LinkedIn companies — do they hire ANYWHERE visible?"""
import sys, json, re, requests
env = open('/home/z/research/ingest/.env').read()
KEY = re.search(r'FIRECRAWL_API_KEY=(\S+)', env).group(1)

def fc_scrape(url, wait=4000):
    r = requests.post("https://api.firecrawl.dev/v1/scrape",
                      json={"url": url, "formats": ["markdown"], "waitFor": wait, "onlyMainContent": False},
                      headers={"Authorization": f"Bearer {KEY}"}, timeout=120)
    d = r.json()
    if not d.get("success"): return None, json.dumps(d)[:150]
    return d["data"].get("markdown",""), None

for label, url in [
    ("govee-gj-retry", "https://www.google.com/search?q=%22Govee%22+jobs&ibp=htl;jobs"),
    ("jackery-gj", "https://www.google.com/search?q=%22Jackery%22+jobs&ibp=htl;jobs"),
    ("govee-indeed", "https://www.indeed.com/q-govee-jobs"),
]:
    md, err = fc_scrape(url)
    if err: print(f"{label}: ERR {err}"); continue
    lines = [l.strip() for l in md.split("\n") if len(l.strip()) > 20]
    brand = label.split("-")[0]
    hits = [l for l in lines if brand.lower() in l.lower() or any(k in l.lower() for k in ["posted", "via ", "apply now"])]
    print(f"\n== {label}: {len(md)}B, {len(hits)} brand/via lines ==")
    for h in hits[:14]: print("   ", h[:120])
    open(f"rca_{label}.md","w").write(md)
