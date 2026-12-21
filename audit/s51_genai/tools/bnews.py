#!/usr/bin/env python3
"""Bing News RSS search helper: query -> (title, url, source, date)."""
import sys, re, subprocess, urllib.parse, html as h

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

def fetch(url, timeout=20):
    r = subprocess.run(["curl", "-s", "-m", str(timeout), "-A", UA, "-L",
                        "--compressed", url], capture_output=True, text=True)
    return r.stdout

def clean_url(link):
    """Extract real url from bing apiclick redirect."""
    m = re.search(r"[?&]url=([^&]+)", link)
    if m:
        return h.unescape(urllib.parse.unquote(m.group(1)))
    return link

def bnews(query, n=20, freshness=None):
    q = urllib.parse.quote_plus(query)
    url = f"https://www.bing.com/news/search?q={q}&format=rss&mkt=en-US&setLang=en-US"
    if freshness:
        url += f"&qft=interval%3d%22{freshness}%22"
    xml = fetch(url)
    items = re.findall(r"<item>(.*?)</item>", xml, re.S)
    out = []
    for it in items[:n]:
        t = re.search(r"<title>(.*?)</title>", it, re.S)
        l = re.search(r"<link>(.*?)</link>", it, re.S)
        d = re.search(r"<pubDate>(.*?)</pubDate>", it, re.S)
        s = re.search(r"<News:Source>(.*?)</News:Source>", it, re.S)
        title = h.unescape(t.group(1)) if t else ""
        link = clean_url(h.unescape(l.group(1))) if l else ""
        date = d.group(1) if d else ""
        src = h.unescape(s.group(1)) if s else ""
        out.append((title, link, src, date))
    return out

if __name__ == "__main__":
    query = sys.argv[1]
    fr = sys.argv[2] if len(sys.argv) > 2 else None
    for t, l, s, d in bnews(query, 25, fr):
        print(f"- [{s} {d[:16]}] {t}\n    {l[:140]}")
