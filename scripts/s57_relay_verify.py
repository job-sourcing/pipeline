#!/usr/bin/env python3
"""S57: verify the deploy-mortality repair + test the blocked channels
through the repaired relay (Wayback CDX, CC index, personio, smartrecruiters)."""
import os, sys, json, time
sys.path.insert(0, "/home/z/work/jsr/ingest")
os.chdir("/home/z/work/jsr/ingest")
from jobsearch import vendor_relay as vr

print("fleet:", len(vr.relay_bases()), "fallbacks:", len(vr._production_sites()),
      "tokens:", len(vr.relay_tokens()), flush=True)
print("sites:", vr._production_sites()[:3], flush=True)

TESTS = [
    ("gh-api", "https://boards-api.greenhouse.io/v1/boards/anthropic/jobs"),
    ("wb-count-gh", "https://web.archive.org/cdx/search/cdx?url=boards.greenhouse.io&matchType=domain&output=json&showNumPages=true"),
    ("wb-sample-gh", "https://web.archive.org/cdx/search/cdx?url=boards.greenhouse.io&matchType=domain&output=json&collapse=urlkey&fl=original&limit=8"),
    ("wb-count-lever", "https://web.archive.org/cdx/search/cdx?url=jobs.lever.co&matchType=domain&output=json&showNumPages=true"),
    ("wb-count-bamboo", "https://web.archive.org/cdx/search/cdx?url=bamboohr.com&matchType=domain&output=json&showNumPages=true"),
    ("cc-collinfo", "https://index.commoncrawl.org/collinfo.json"),
    ("personio-de", "https://www.personio.de/routing/api/front/jobs"),
]
for name, url in TESTS:
    t0 = time.time()
    try:
        r = vr.relay_fetch(url, timeout=120, max_bases=1)
        print(f"{name:<16} status={r['status']} base={r['base'][:34]} "
              f"len={len(r['text'])} err={r['err'][:44]!r} "
              f"head={r['text'][:150]!r} {time.time()-t0:.1f}s", flush=True)
    except Exception as e:
        print(f"{name:<16} EXC {type(e).__name__}: {str(e)[:100]}", flush=True)
