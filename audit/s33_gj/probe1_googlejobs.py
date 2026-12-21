"""S33 probe 1 — Google-Jobs-through-firecrawl PRODUCTIZATION.

Goal (user directive): not "that one Renogy" — a REUSABLE process for
any company that fits the path (zero-LinkedIn + zero-own-board +
aggregator-only postings). This probe pins the CURRENT live card shape
for the layer-2 watchlist and emits the contract evidence.

Evidence: audit/s33_gj/probe1_{Company}.md (the raw firecrawl markdown
per company) + the compact-card regex extraction printed below.

Run:  python3 audit/s33_gj/probe1_googlejobs.py [company ...]
      (default: the 6-company layer-2 watchlist from D-S32-1)
"""
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, "/home/z/work/research/ingest")

WATCHLIST = ["Renogy", "VAVA", "EVE Energy", "JinkoSolar", "Govee",
             "Jackery"]


def _key():
    env = open("/home/z/work/research/ingest/.env").read()
    return re.search(r"FIRECRAWL_API_KEY=(\S+)", env).group(1)


def fc_scrape(url: str, wait_ms: int = 4000):
    """One firecrawl credit: markdown format, JS wait for the jobs
    widget (direct curl_cffi serves a cardless shell — measured)."""
    req = urllib.request.Request(
        "https://api.firecrawl.dev/v2/scrape",
        data=json.dumps({"url": url, "formats": ["markdown"],
                         "onlyMainContent": False,
                         "waitFor": wait_ms}).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {_key()}"},
        method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    if not d.get("success"):
        return "", json.dumps(d)[:300]
    return d["data"].get("markdown", ""), None


# The card signature — TWO shapes observed in the wild:
#   v2 expanded (2026-10-13 evidence): title / company / "loc • via X"
#     / share-widget junk (0-30 lines) / posted-age / timeType
#   v1 compact (S32 evidence): title / "company · loc · via X" /
#     posted-age / timeType
# Core anchor = the "via <source>" loc line + posted-age + tt.
_AGE = (r"(?:\d+\+? (?:hour|day|week|month)s? ago)|"
        r"(?:[0-9]+ minutes? ago)|(?:hours? ago)|(?:just now)")
_TT = (r"Full[- ]time|Part[- ]time|Contract|Temporary|Internship|"
       r"Apprenticeship")
CARD_RE = re.compile(                       # v2 expanded (blank-line
    r"^(?P<title>[^\n•·]{3,140})\n+"        # tolerant, junk-bounded)
    r"(?P<company>[^\n•·]{2,80})\n+"
    r"(?P<loc>[^\n•]{2,80}) • via (?P<via>[^\n]{2,60})\n"
    r"(?:(?:[^\n]*\n){0,30}?)"
    rf"^(?P<posted>{_AGE})\n+"
    rf"(?P<tt>{_TT})[ \t]*$",
    re.MULTILINE)
CARD_COMPACT_RE = re.compile(               # v1 compact fallback
    rf"^(?P<title>[^\n•·]{{3,140}})\n+"
    r"(?P<company>[^\n•·]{2,80}) · (?P<loc>[^\n•·]{2,80}) · "
    r"via (?P<via>[^\n]{2,60})\n+"
    rf"^(?P<posted>{_AGE})\n+"
    rf"(?P<tt>{_TT})\s*$",
    re.MULTILINE)


def parse_cards(md: str) -> list[dict]:
    """Extract + dedupe job cards from a Google Jobs scrape markdown
    (both card shapes; dedupe on (title, loc, via) — the widget prints
    each card once per shape)."""
    out, seen = [], set()
    for rx in (CARD_RE, CARD_COMPACT_RE):
        for m in rx.finditer(md):
            d = m.groupdict()
            k = (d["title"].strip(), d["loc"].strip(), d["via"].strip())
            if k in seen:
                continue
            seen.add(k)
            out.append(d)
    return out


def main():
    companies = sys.argv[1:] or WATCHLIST
    outdir = os.path.dirname(os.path.abspath(__file__))
    for company in companies:
        q = f"{company} jobs USA"
        url = (f"https://www.google.com/search?q="
               f"{q.replace(' ', '+')}&ibp=htl;jobs")
        md, err = fc_scrape(url)
        if err:
            print(f"\n== {company}: SCRAPE ERR {err}")
            continue
        open(os.path.join(outdir, f"probe1_{company.replace(' ', '_')}.md"),
             "w", encoding="utf-8").write(md)
        cards = parse_cards(md)
        # dedupe consecutive double-prints (the widget prints each card
        # twice: expanded + compact)
        seen, uniq = set(), []
        for c in cards:
            k = (c["title"], c["loc"], c["via"])
            if k not in seen:
                seen.add(k)
                uniq.append(c)
        print(f"\n== {company}: {len(md)}B markdown, {len(uniq)} unique "
              f"cards ==")
        for c in uniq:
            print(f"   [{c['company']}] {c['title']} | {c['loc']} | "
                  f"via {c['via']} | {c['posted']} | {c['tt']}")
        if not uniq:
            # shape drift diagnostics: what does the page contain?
            for probe in ("via ", "ago", "Job description", "Apply on"):
                print(f"   marker {probe!r}: {md.count(probe)} hits")
    print("\nDONE")


if __name__ == "__main__":
    main()
