#!/bin/bash
# usage: ./check.sh <url> <tag>  -> writes analysis/check_<tag>.txt
U="$1"; T="$2"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
F="raw/$T.html"
mkdir -p raw analysis
code=$(curl -sS -m 18 -L -A "$UA" -H "Accept-Language: zh-CN,zh;q=0.9,en;q=0.8" "$U" -o "$F" -w "%{http_code}" 2>/dev/null)
{
echo "URL: $U"
echo "HTTP: $code  SIZE: $(wc -c < "$F" 2>/dev/null)"
echo "FINAL: $(curl -sS -m 5 -o /dev/null -w '%{url_effective}' -L -A "$UA" "$U" 2>/dev/null)"
python3 - "$F" << 'PYEOF'
import re, sys, html
try: d = open(sys.argv[1], encoding='utf-8', errors='ignore').read()
except: sys.exit()
t = re.search(r'<title[^>]*>(.*?)</title>', d, re.S)
print('TITLE:', html.unescape(t.group(1)).strip()[:150] if t else '-')
icp = re.findall(r'[\u4e00-\u9fa5]?ICP\u5907?\S{0,30}', d)
print('ICP:', list(dict.fromkeys([html.unescape(i) for i in icp]))[:3])
# copyright / company name
cp = re.findall(r'(?:Copyright|©|\u7248\u6743\u6240\u6709)[^<>]{0,80}', d)
print('COPYRIGHT:', [html.unescape(c)[:80] for c in cp[:2]])
# careers links
links = re.findall(r'href="([^"]+)"[^>]*>([^<]*(?:\u62db\u8058|\u52a0\u5165\u6211\u4eec|careers|jobs|join|recruit|\u4eba\u624d)[^<]*)"', d, re.I)
extra = re.findall(r'href="([^"]*(?:career|jobs|join|zhaopin|recruit)[^"]*)"', d, re.I)
print('CAREERLINKS:', [(u, html.unescape(x).strip()[:30]) for u,x in links[:4]], [e for e in list(dict.fromkeys(extra))[:3]])
# meta desc
m = re.search(r'name="description" content="([^"]+)"', d)
print('DESC:', html.unescape(m.group(1))[:250] if m else '-')
PYEOF
} > "analysis/$T.txt" 2>/dev/null
