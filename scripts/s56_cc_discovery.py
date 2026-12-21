#!/usr/bin/env python3
"""S56: the Common Crawl ATS-tenant discovery driver (Scenario 2 front).

For each crawl collection's cluster.idx: locate the byte ranges covering
each ATS platform's SURT prefix, Range-GET the cdx slices from
data.commoncrawl.org, stream-parse the CDX records, and extract the
distinct tenants/slugs per platform.

Platform spec: (name, [surt-prefixes], mode)
  mode 'path'    → slug = path component 1 after ')' (greenhouse/lever/ashby/jobvite)
  mode 'sub'     → tenant = host label(s) after the platform domain prefix
                   (skip platform-own infra labels; for workday take the
                   last label, skipping wd\d+ forms)
"""
from __future__ import annotations
import sys, os, re, json, gzip, bisect, time, urllib.request, zlib
from collections import defaultdict

BASE = "https://data.commoncrawl.org/cc-index/collections/{col}/indexes/{seg}"

PLATFORMS = [
    # name, surt prefixes, mode
    ("greenhouse", ["io,greenhouse,boards)", "io,greenhouse,job-boards)",
                    "eu,greenhouse,boards)", "eu,greenhouse,job-boards)"], "path"),
    ("lever", ["co,lever,jobs)", "eu,lever,jobs)"], "path"),
    ("ashby", ["com,ashbyhq,jobs)"], "path"),
    ("jobvite", ["com,jobvite,jobs)"], "path"),
    ("workday", ["com,myworkdayjobs,"], "sub-wd"),
    ("icims", ["com,icims,"], "sub"),
    ("ultipro", ["com,ultipro,"], "sub"),
    ("sapsf", ["com,sapsf,"], "sub"),
    ("successfactors", ["com,successfactors,"], "sub"),
    ("taleo", ["net,taleo,"], "sub"),
    ("personio", ["com,personio,"], "sub"),
    ("workable", ["com,workable,"], "sub"),
    ("bamboohr", ["com,bamboohr,"], "sub"),
]

INFRA = {"www", "api", "app", "apply", "admin", "blog", "cdn", "static",
         "assets", "docs", "help", "support", "status", "staging", "dev",
         "test", "mail", "smtp", "autodiscover", "ns1", "ns2", "vpn", "sso",
         "login", "auth", "dashboard", "remote", "webmail", "ftp", "git",
         "jenkins", "jira", "wiki", "redirect", "go", "links", "careers"}

def load_idx(path):
    keys, rows = [], []
    rx = re.compile(r'(\S+)\s+(\d{14})\t(\S+)\t(\d+)\t(\d+)\t(\d+)')
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            m = rx.match(line)
            if m:
                keys.append(m.group(1))
                rows.append((m.group(3), int(m.group(4)), int(m.group(5))))
    return keys, rows

def fetch_range(col, seg, off, ln, tries=3):
    url = BASE.format(col=col, seg=seg)
    for a in range(tries):
        try:
            req = urllib.request.Request(url, headers={'Range': f'bytes={off}-{off+ln-1}'})
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except Exception as e:
            if a == tries - 1:
                print(f"[warn] fetch fail {url} @{off}: {e}", file=sys.stderr)
                return b''
            time.sleep(3)

def gunzip_members(blob):
    out, pos = [], 0
    while pos < len(blob):
        d = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            out.append(d.decompress(blob[pos:]))
        except zlib.error:
            break
        unused = d.unused_data
        if not unused:
            break
        pos = len(blob) - len(unused)
    return b''.join(out)

def slug_of(urlkey, mode, platform):
    host, _, path = urlkey.partition(')')
    if not path:
        return None
    labels = host.split(',')
    if mode == 'path':
        parts = path.lstrip('/').split('/')
        if not parts or not parts[0]:
            return None
        s = parts[0].split('?')[0].split('#')[0]
        s = s.strip()
        if not s or s in ('robots.txt', 'sitemap.xml', 'favicon.ico', 'embed',
                          'jobs', 'job', 'boards'):
            return None
        return s
    # subdomain modes: label(s) after the platform domain
    # platform prefixes end with ',' (sub) — labels[0]='com'/'io'/'eu', etc.
    # find where the platform domain ends
    if mode == 'sub-wd':
        # com,myworkdayjobs,wd1,alterra) OR com,myworkdayjobs,tenant)
        rest = labels[2:]
        if not rest:
            return None
        cand = rest[-1].strip()
        if re.fullmatch(r'wd\d+', cand) or not cand or cand in INFRA:
            return None
        return cand
    # plain sub: com,icims,tenant) or com,icims,tenant,sub2)
    rest = labels[2:]
    if not rest:
        return None
    cand = rest[0].strip()
    if not cand or cand in INFRA:
        return None
    return cand

def run_collection(col, idx_path, outdir, platforms=None):
    keys, rows = load_idx(idx_path)
    results = defaultdict(set)
    for name, prefixes, mode in PLATFORMS:
        if platforms and name not in platforms:
            continue
        for prefix in prefixes:
            lo = bisect.bisect_left(keys, prefix)
            hi = bisect.bisect_left(keys, prefix[:-1] + chr(ord(prefix[-1]) + 1))
            fetched = set()
            for i in range(lo, hi):
                seg, off, ln = rows[i]
                key = (seg, off, ln)
                if key in fetched:
                    continue
                fetched.add(key)
                blob = fetch_range(col, seg, off, ln)
                if not blob:
                    continue
                text = gunzip_members(blob).decode('utf-8', errors='replace')
                for line in text.splitlines():
                    uk = line.split(' ', 1)[0]
                    if not uk or ')' not in uk:
                        continue
                    s = slug_of(uk, mode, name)
                    if s:
                        results[name].add(s)
        print(f"[{col}] {name}: {len(results[name])} slugs", file=sys.stderr)
    out = {n: sorted(v) for n, v in results.items()}
    with open(os.path.join(outdir, f"cc_{col}.json"), "w") as f:
        json.dump(out, f)
    return out

def main():
    outdir = sys.argv[1]
    os.makedirs(outdir, exist_ok=True)
    cols = {}
    for a in sys.argv[2:]:
        col, idx = a.split('=', 1)
        cols[col] = idx
    platforms = None
    if os.environ.get('PLATFORMS'):
        platforms = set(os.environ['PLATFORMS'].split(','))
    allres = defaultdict(set)
    for col, idx in cols.items():
        outp = os.path.join(outdir, f"cc_{col}.json")
        if os.path.exists(outp):
            prev = json.load(open(outp))
            for n, v in prev.items():
                allres[n].update(v)
            print(f"[skip] {col} already done", file=sys.stderr)
            continue
        res = run_collection(col, idx, outdir, platforms)
        for n, v in res.items():
            allres[n].update(v)
        # write the union after each collection (checkpointing)
        json.dump({n: sorted(v) for n, v in allres.items()},
                  open(os.path.join(outdir, "cc_union.json"), "w"))
    print(json.dumps({n: len(v) for n, v in allres.items()}))

if __name__ == '__main__':
    main()
