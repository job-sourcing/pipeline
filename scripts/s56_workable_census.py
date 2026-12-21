#!/usr/bin/env python3
"""S56: stream-parse the Workable public XML feed; emit the tenant census
(distinct <company> with live job counts + cities sample)."""
import sys, json, re
from collections import Counter, defaultdict
import xml.etree.ElementTree as ET

def main():
    path = sys.argv[1]
    companies = Counter()
    jobs_by = defaultdict(int)
    remote = 0
    total = 0
    truncated = False
    try:
        for event, elem in ET.iterparse(path, events=('end',)):
            if elem.tag != 'job':
                continue
            total += 1
            co = elem.findtext('company') or ''
            if co:
                companies[co.strip()] += 1
            if (elem.findtext('remote') or '').strip().lower() in ('true', '1', 'yes'):
                remote += 1
            elem.clear()
    except ET.ParseError as e:
        truncated = True
        print(f'[warn] feed truncated ({e}); census covers complete prefix',
              file=sys.stderr)
    out = {
        'total_jobs': total,
        'remote_jobs': remote,
        'companies': len(companies),
        'truncated': truncated,
    }
    print(json.dumps(out))
    # [S56r] the READER contract (probe_workable/seed_s56) wants a
    # DICT {company: jobs} — the list form crashed the probe on re-run
    # (the feeder/reader shape mismatch the review caught). Keep the
    # ranked list as the sibling artifact for eyeballing.
    out_d = {c: n for c, n in companies.most_common()}
    with open(sys.argv[2], 'w') as f:
        json.dump(out_d, f, indent=0)
    with open(sys.argv[2] + '.list.json', 'w') as f:
        json.dump([{'company': c, 'jobs': n}
                   for c, n in companies.most_common()], f, indent=1)

if __name__ == '__main__':
    main()
