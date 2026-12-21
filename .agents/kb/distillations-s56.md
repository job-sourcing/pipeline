# S56 distillations (2026-12-21) — Scenario-2 tenant discovery

## What actually produced tenants (the yield ranking)
1. **Common Crawl via S3-direct** (cluster.idx + Range-GET cdx slices):
   GH +1,363 live / ashby +1,031 / lever +61 / taleo 380 pair-live.
   8 collections union; per-collection compressed volume 0.5-10MB.
2. **The Workable public XML feed** = the complete census (4,887
   tenants/153k postings). One fetch, no probing.
3. **Name-derivation against keyless APIs** (LCA backbone): 4.5%
   live-hit rate — the long-tail catcher.
4. crt.sh: dead (wildcard certs). SERP site:: dead (tooling). Jobvite:
   96% dead (EOL platform). SF/sapsf: vendor domains abandoned.

## The transferable mechanics
- SURT key forms: reverse-label hosts (`boards.greenhouse.io` →
  `io,greenhouse,boards)`); tenant = path component 1 (path-based
  platforms) or the label after the platform domain
  (subdomain-tenant platforms; workday = LAST label skipping wd\d+).
- Multi-member gzip slices decompress via decompressobj chaining on
  unused_data; cluster.idx entries = whole gzip members (Range-safe).
- Taleo sections are only in crawl PATHS — extract (tenant, section)
  pairs, never guess.
- The Jobvite dead-marker: unknown tenants 200-redirect to
  www.jobvite.com/support/job-seeker-support?invalid=1.
- Workable XML feed URL: workable.com/boards/workable.xml (~870MB,
  rebuilt hourly; HTTP/2 stream error truncates ~747MB in — the
  census covers the complete prefix).

## The process lessons
- A "suite was green at close" claim has a fuse if fixtures carry
  hardcoded dates (the 60-day staleness cutoffs crossed 6 org tests
  in 4 days). _ago() relative fixtures + dynamic reference stamps.
- Fresh-context review caught the mass-kill class: seeding pending
  pools for probe-less ATSes = 1,600 rows dead evidence-free on the
  first drain leg. The pool-probe pin now enforces.
- A census-as-probe needs: normalization-tolerant lookup, absence→
  shell (never dead), shape-pinned feeder/reader, hostname guard on
  board_url templates.
