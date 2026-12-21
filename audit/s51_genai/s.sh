#!/bin/bash
# usage: ./s.sh "query" [outfile]
Q=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$1")
OUT="${2:-s_out.html}"
curl -sS -m 20 -L -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36" -H "Accept-Language: en-US,en;q=0.9,zh-CN;q=0.8" "https://www.bing.com/search?q=$Q&count=20" -o "$OUT" 2>/dev/null
python3 - "$OUT" << 'PYEOF'
import re, sys, html
data = open(sys.argv[1], encoding='utf-8', errors='ignore').read()
items = re.findall(r'<li class="b_algo".*?</li>', data, re.S)
for it in items[:15]:
    m = re.search(r'<h2><a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', it, re.S)
    if not m: continue
    url, title = m.group(1), re.sub(r'<[^>]+>', '', m.group(2))
    snip = re.search(r'<p[^>]*>(.*?)</p>', it, re.S)
    sn = re.sub(r'<[^>]+>', '', snip.group(1)) if snip else ''
    print(f"* {html.unescape(title)}\n  {html.unescape(url)}\n  {html.unescape(sn)[:220]}\n")
PYEOF
