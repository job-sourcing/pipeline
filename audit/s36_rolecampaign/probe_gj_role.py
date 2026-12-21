#!/usr/bin/env python3
"""S36 role probe: Google Jobs vertical with a ROLE query (1 firecrawl credit).
Measures: card count, PM-titled share, US/remote share, seniority spread,
via-source histogram (which aggregators Google pulls from)."""
import json, re, sys, urllib.request, urllib.parse

KEY = "fc-0d079e3913cc4bb99972ba148184b134"
QUERY = sys.argv[1] if len(sys.argv) > 1 else "product manager remote"
url = ("https://www.google.com/search?q=" + urllib.parse.quote_plus(QUERY)
       + "&ibp=htl;jobs&hl=en&gl=us")
req = urllib.request.Request("https://api.firecrawl.dev/v2/scrape",
    data=json.dumps({"url": url, "formats": ["markdown"], "onlyMainContent": False,
                     "waitFor": 4000}).encode(),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"},
    method="POST")
with urllib.request.urlopen(req, timeout=120) as r:
    d = json.loads(r.read().decode("utf-8", "replace"))
md = str((d.get("data") or {}).get("markdown") or "")
print(f"query={QUERY!r} -> markdown {len(md)} bytes, success={d.get('success')}")

_ANCHOR = re.compile(
    r"^(?P<title>[^\n•·]{3,140})\n+"
    r"(?P<company>[^\n•·]{2,80})\n+"
    r"(?P<loc>[^\n•]{2,80}) • via (?P<via>[^\n]{2,60})\n", re.MULTILINE)
_ANCHOR_C = re.compile(
    r"^(?P<title>[^\n•·]{3,140})\n+"
    r"(?P<company>[^\n•·]{2,80})[ \xa0]*·[ \xa0]*"
    r"(?P<loc>[^\n•·]{2,80})[ \xa0]*·[ \xa0]*via (?P<via>[^\n]{2,60})\n", re.MULTILINE)

cards = [m.groupdict() for m in _ANCHOR.finditer(md)]
seen = {c["title"] for c in cards}
for m in _ANCHOR_C.finditer(md):
    if m.group("title") not in seen:
        cards.append(m.groupdict()); seen.add(m.group("title"))
print(f"cards parsed: {len(cards)}")

PM = re.compile(r"\b(product manager|product management|product owner|group product|"
                r"director of product|vp of product|principal product|associate product|"
                r"technical product|product lead)\b", re.I)
SENIOR = re.compile(r"\b(senior|snr|sr\.?|staff|principal|lead)\b", re.I)
DIRECTOR = re.compile(r"\b(director|head of|vp|vice president)\b", re.I)
JUNIOR = re.compile(r"\b(junior|jr\.?|associate|entry|intern)\b", re.I)

pm = [c for c in cards if PM.search(c["title"])]
print(f"PM-titled: {len(pm)}")
usrem = [c for c in pm if re.search(r"\b(usa|united states|us|remote|wfh|work from home)\b", c["loc"] or "", re.I)]
print(f"  US/remote-loc: {len(usrem)}")
print(f"  senior: {sum(1 for c in pm if SENIOR.search(c['title']))} | director+: {sum(1 for c in pm if DIRECTOR.search(c['title']))} | junior: {sum(1 for c in pm if JUNIOR.search(c['title']))}")
from collections import Counter
via_hist = Counter(c["via"] for c in pm)
print("  via-sources:", dict(via_hist.most_common(10)))
for c in pm[:20]:
    print(f"   - {c['title'][:60]} | {c['company']} | {c['loc'][:30]} | via {c['via']}")
json.dump({"query": QUERY, "bytes": len(md), "cards": len(cards), "pm": len(pm),
           "samples": pm[:25]}, open(f"/home/z/repos/archive/audit/s36_rolecampaign/gj_probe_{re.sub(r'[^a-z0-9]+','_',QUERY.lower())[:40]}.json", "w"), indent=1, default=str)
print("saved evidence json")
