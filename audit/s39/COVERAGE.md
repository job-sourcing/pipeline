# S39 COVERAGE — the exhaustive-completion artifact

> Generated from the live envelope (ran_at 2026-10-15T19:00:56Z, rows_kept 4845). 
> All claims measured this round; evidence in audit/s39/ (usgate-bug-measurement.txt, careerjet-casefix-measurement.txt,
> probe-relay.md, the triage files, review-r1.md).

## The per-source table

| source | kept rows | notes |
|---|---|---|
| adzuna | 1559 | full 10-page relevance run (3,500 raw); the per-key quota wall did NOT fire this round |
| careerjet | 1469 | RECOVERED: the usgate P0 fix (bare state names 'California' → us); 1,469 kept (was 0 on every lane run) |
| jooble | 432 | usgate fix (666 recoverable measured); client-side classify |
| indeed | 341 | jobspy guest; local not-installed this run (lane carries it) |
| gj | 316 | 7/7 queries via the retry ladder (562 cards) |
| dice | 302 | RSC flight JSON; html-unescape fix |
| board | 195 | L0 bundle projection |
| findwork | 97 | full-JD tier |
| li | 52 | Azure lane only (HK 429-walled) |
| talent | 23 | 20-card closure |
| builtin | 19 | NEW: firecrawl relay (?search= SSR form; company-before-title pairing fix) — 19 kept |
| yc | 12 | startup layer; bare-city usgate fix (+6 rows) |
| himalayas | 11 | NEW: open JSON firehose (keyless, full-JD) |
| wellfound | 5 | title-less rows filtered; 5 PM rows survive (bare-city fix) |
| jobicy | 4 |  |
| hn | 3 | community tier (enumeration-heavy by nature) |
| usajobs | 2 | NEW TRANSPORT: firecrawl relay (data.usajobs.gov + header forwarding) — first live capture |
| remoteok | 2 |  |
| arbeitnow | 1 |  |

## The gate decomposition (measured buckets)

- non-PM titles matched by query text: **3176**
- A-prime country gate (was 1,377 — the P0 bug): **88**
- cross-engine same-job merges: **6229**
- G1+G3+NONTECH deny buckets (recoverable): **462**
- physical-goods titles (recoverable): **130**
- N7 skill-screen titles (recoverable): **61**
- prior-envelope rows unioned in: **3684**
- seed rows re-merged into fresh (the union dedup): **3183**
- seed rows surviving as unique (the carried careerjet tail): **494**
- un-merged same-job estimate (93% non-dup per S38-C4): **2031**

## The sector-evidence ledger (the S39 grades)

- blank: 2615
- roster: 826
- jd: 705
- agency: 381
- division: 299
- board: 19

## The honesty notes

- The usgate state-token case bug (shipped S36, fixed S39) was the
  single biggest corpus limiter: ~2,555 pm-family rows/sweep
  measured recoverable (careerjet 1,884 + others 671).
- careerjet is HK-only (403 on Azure; firecrawl relay broken —
  probe-relay.md). The seed-envelope union carries it to
  production: 3684-in / 3183-absorbed / 494-residual.
- USAJOBS: firecrawl relay transport (data.usajobs.gov + headers)
  — the first live capture; 83 raw, PM-family thin as measured.
- Otta: auth-gated GraphQL (WALLED, probe-relay.md); LinkedIn-
  authed/Zip/Monster/CB/Glassdoor/Lensa: CF/DataDome walls
  (documented inaccessible set, methodology §3).
- Pending (▲) is 2,615 rows / 54% — the corpus doubled faster
  than the triage; the ▲ queue is the designed iterative
  surface (next wave: the 685-company unknown mid-tail).
- Adzuna single key pair; the 245K fuzzy count is the
  density-scaled denominator (S38 F7 doctrine).
