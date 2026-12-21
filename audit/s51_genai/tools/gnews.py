#!/usr/bin/env python3
"""Google News RSS search helper: query -> (title, url, source, date)."""
import sys, re, subprocess, urllib.parse, html as h

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

def fetch(url, timeout=20):
    r = subprocess.run(["curl", "-s", "-m", str(timeout), "-A", UA, "-L",
                        "--compressed", url], capture_output=True, text=True)
    return r.stdout

def gnews(query, n=25, when=None):
    q = urllib.parse.quote_plus(query)
    url = (f"https://news.google.com/rss/search?q={q}"
           f"&hl=en-US&gl=US&ceid=US:en")
    if when:
        url = (f"https://news.google.com/rss/search?q={q}+when:{when}"
               f"&hl=en-US&gl=US&ceid=US:en")
    xml = fetch(url)
    items = re.findall(r"<item>(.*?)</item>", xml, re.S)
    out = []
    for it in items[:n]:
        t = re.search(r"<title>(.*?)</title>", it, re.S)
        l = re.search(r"<link>(.*?)</link>", it, re.S)
        d = re.search(r"<pubDate>(.*?)</pubDate>", it, re.S)
        s = re.search(r"<source[^>]*>(.*?)</source>", it, re.S)
        title = h.unescape(t.group(1)) if t else ""
        link = h.unescape(l.group(1)) if l else ""
        date = d.group(1) if d else ""
        src = h.unescape(s.group(1)) if s else ""
        out.append((title, link, src, date))
    return out

if __name__ == "__main__":
    query = sys.argv[1]
    when = sys.argv[2] if len(sys.argv) > 2 else None
    for t, l, s, d in gnews(query, 30, when):
        print(f"- [{s} {d[:16]}] {t}\n  {l}")
