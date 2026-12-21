"""S33 probe 2 — Google Jobs with FORCED English locale + locale-tolerant
anchor parser.

probe1 lesson (productization gold): firecrawl egress locale varies
PER REQUEST (Govee served EN, Renogy/EVE/Jinko/Jackery/VAVA served FR —
"À plein temps", localized share junk). Fix = hl=en&gl=us params +
a parser anchored ONLY on the locale-independent 3-line signature
(title / company / "loc • via X") with best-effort age/tt scan in the
card window (stops at the next anchor — no cross-card bleed).

Re-probes the watchlist with the pinned URL; saves probe2_*.md evidence.
"""
import json
import os
import re
import sys
import urllib.request

WATCHLIST = ["Renogy", "VAVA", "EVE Energy", "JinkoSolar", "Govee",
             "Jackery"]


def _key():
    env = open("/home/z/work/research/ingest/.env").read()
    return re.search(r"FIRECRAWL_API_KEY=(\S+)", env).group(1)


def fc_scrape(url: str, wait_ms: int = 4000):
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


# locale-independent anchors (the two card shapes; \xa0-tolerant)
_ANCHOR_RE = re.compile(                    # expanded: title/company/loc•via
    r"^(?P<title>[^\n•·]{3,140})\n+"
    r"(?P<company>[^\n•·]{2,80})\n+"
    r"(?P<loc>[^\n•]{2,80}) • via (?P<via>[^\n]{2,60})\n",
    re.MULTILINE)
_ANCHOR_COMPACT_RE = re.compile(            # compact: title/company·loc·via
    r"^(?P<title>[^\n•·]{3,140})\n+"
    r"(?P<company>[^\n•·]{2,80})[ \xa0]*·[ \xa0]*"
    r"(?P<loc>[^\n•·]{2,80})[ \xa0]*·[ \xa0]*via (?P<via>[^\n]{2,60})\n",
    re.MULTILINE)
_AGE_RE = re.compile(
    r"^\s*(?P<age>\d+\+? (?:hour|day|week|month)s? ago|"
    r"\d+ minutes? ago|hours? ago|just now)\s*$", re.MULTILINE)
_TT_RE = re.compile(
    r"^\s*(?P<tt>Full[- ]time|Part[- ]time|Contract|Temporary|"
    r"Internship|Apprenticeship)\s*$", re.MULTILINE)


def parse_cards(md: str) -> list[dict]:
    """Anchor-based card extraction — locale-tolerant. Each card window
    runs from its anchor end to the NEXT anchor start (or +2500B):
    age/tt/JD are best-effort scans inside the window."""
    anchors = [(m.start(), m.end(), m.groupdict())
               for rx in (_ANCHOR_RE, _ANCHOR_COMPACT_RE)
               for m in rx.finditer(md)]
    anchors.sort(key=lambda t: t[0])
    cards, seen = [], set()
    for i, (s, e, g) in enumerate(anchors):
        nxt = anchors[i + 1][0] if i + 1 < len(anchors) else e + 2500
        window = md[e:min(nxt, e + 2500)]
        k = (g["title"].strip(), g["loc"].strip(), g["via"].strip())
        if k in seen:
            continue
        seen.add(k)
        age_m = _AGE_RE.search(window)
        tt_m = _TT_RE.search(window)
        jd_at = window.find("## Job description")
        cards.append({
            "title": g["title"].strip(),
            "company": g["company"].strip(),
            "loc": g["loc"].strip(),
            "via": g["via"].strip(),
            "posted": age_m.group("age") if age_m else "",
            "tt": tt_m.group("tt") if tt_m else "",
            "jd_chars": max(0, len(window) - jd_at)
                        if jd_at >= 0 else 0,
            "window_chars": len(window),
        })
    return cards


def gj_url(company: str) -> str:
    q = f"{company} jobs USA"
    return (f"https://www.google.com/search?q={q.replace(' ', '+')}"
            f"&ibp=htl;jobs&hl=en&gl=us")


def main():
    companies = sys.argv[1:] or WATCHLIST
    outdir = os.path.dirname(os.path.abspath(__file__))
    for company in companies:
        md, err = fc_scrape(gj_url(company))
        if err:
            print(f"\n== {company}: SCRAPE ERR {err}")
            continue
        fn = os.path.join(outdir, f"probe2_{company.replace(' ', '_')}.md")
        open(fn, "w", encoding="utf-8").write(md)
        cards = parse_cards(md)
        en = "hl=en" in md[:2000] or "Job description" in md
        print(f"\n== {company}: {len(md)}B, en={en}, "
              f"{len(cards)} cards ==")
        for c in cards[:14]:
            print(f"   [{c['company']}] {c['title'][:50]} | "
                  f"{c['loc'][:30]} | via {c['via'][:24]} | "
                  f"{c['posted'] or '-'} | {c['tt'] or '-'} | "
                  f"jd~{c['jd_chars']}B")
    print("\nDONE")


if __name__ == "__main__":
    main()
