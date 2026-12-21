#!/usr/bin/env python3
"""Bing search helper: query -> clean list of (title, url, snippet)."""
import sys, re, base64, urllib.parse, subprocess, html as htmllib

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

def bing_decode_url(href: str) -> str:
    """Decode bing /ck/a redirect URLs (u=a1<base64url>)."""
    if "bing.com/ck/a" not in href:
        return href
    m = re.search(r"[?&]u=a1([A-Za-z0-9_\-=]+)", href)
    if not m:
        return href
    b = m.group(1)
    b += "=" * (-len(b) % 4)
    try:
        return base64.urlsafe_b64decode(b).decode("utf-8", "replace")
    except Exception:
        return href

def fetch(url, timeout=20):
    r = subprocess.run(["curl", "-s", "-m", str(timeout), "-A", UA, "-L",
                        "--compressed", url], capture_output=True, text=True)
    return r.stdout

def strip_tags(s):
    s = re.sub(r"<[^>]+>", "", s)
    return htmllib.unescape(s).strip()

def search(query, count=25):
    q = urllib.parse.quote_plus(query)
    url = f"https://www.bing.com/search?q={q}&count={count}&mkt=en-US&setlang=en-US&cc=US"
    html = fetch(url)
    results = []
    blocks = re.split(r'<li class="b_algo', html)[1:]
    for blk in blocks:
        m = re.search(r'<h2[^>]*><a[^>]*href="([^"]+)"[^>]*>(.*?)</a></h2>', blk, re.S)
        if not m:
            continue
        href, title = m.group(1), strip_tags(m.group(2))
        real = bing_decode_url(htmllib.unescape(href))
        cap = re.search(r'<p class="b_lineclamp[^"]*"[^>]*>(.*?)</p>', blk, re.S)
        snippet = strip_tags(cap.group(1)) if cap else ""
        if real.startswith("http"):
            results.append((title, real, snippet[:220]))
    return results

if __name__ == "__main__":
    query = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 25
    res = search(query, n)
    seen = set()
    for t, u, s in res:
        if u in seen:
            continue
        seen.add(u)
        print(f"- {t}\n  {u}\n  {s}")
    if not res:
        print("(no results parsed)")
