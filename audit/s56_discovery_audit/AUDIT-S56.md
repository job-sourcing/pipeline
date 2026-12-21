# AUDIT-S56 — Scenario 2: the exhaustive ATS tenant-discovery round (2026-12-21)

**Charter (user):** push hard on Scenario 2 — "the key is discovering
the SLUG of a given tenant, and then we can get all the jobs (since the
adapter for ATS is free lunch)." The four named fronts: external seed
datasets (the Feashliaa lists), Common Crawl URL index, CT logs
(crt.sh), company-name derivation + probe. Plus the S50-era gap list:
only 4 platforms had probes; iCIMS/Jobvite/Taleo/SuccessFactors/UKG had
adapters but no enumeration; the Workday triples sat unloaded.

**The session's environment shift first (it shapes everything):** the
GH PAT died (rotated after Dec-17; both `ghp_vPJuWz…` forms 401 on
/user) — the private archive is unreachable on GitHub. This session
restored the repo from the S55-close tarball + the PUBLIC org repo
(HEAD 2b4745b, the GHA runtime — lanes alive: csv-export state-merge
Dec-21) and built the **new GitLab mirror** as the backup channel
(ansgareutychisC/job-sourcing-research, private, the orphan-snapshot
baseline + the living `s56` branch). **The org-push is blocked until a
fresh GH PAT arrives — the GHA drain picks up the new seeds only
after that push.** Everything session-side is committed to GitLab.

## A. The instruments (all committed)

| instrument | role |
|---|---|
| `scripts/s56_cc_discovery.py` | the Common Crawl cdx driver: cluster.idx range-location → Range-GET cdx slices from data.commoncrawl.org → gunzip multi-member slices → URL-key slug extraction per platform |
| `scripts/s56_cc_extract.py` / `s56_cc_ranges.py` | the raw slice fetcher + byte-range analyzer |
| `scripts/s56_workable_census.py` | the Workable XML feed stream-parser (the full-tenant feed) |
| `scripts/s56_name_derivation.py` | the LCA-backbone → candidate-slug → live-API prober (threaded, rate-capped) |
| `scripts/s56_verify_discovered.py` | the honest discovery gate: a slug is NEW only when its board API answers LIVE |

## B. The front-by-front verdicts (the measured matrix)

**1. Common Crawl index — THE yield. 8 collections × 13 platforms:**
CC-MAIN-2026-{51,47,43,39} + 2025-{51,47,43,33}. index.commoncrawl.org
is TCP-refused from the sandbox egress; the S3-direct route
(data.commoncrawl.org + cluster.idx + Range-GET cdx slices) works
perfectly and is now the doctrine. Per-collection byte volume:
greenhouse 0.8MB … workday 9.8MB compressed (the full workroom ~40MB
across 8). The union after cleaning:

| platform | CC union | seed baseline | new (cleaned) | verified LIVE | jobs behind |
|---|---|---|---|---|---|
| greenhouse | 9,438 | 8,333 | 2,298 | **1,363** | 39,459 |
| ashby | 6,600 | 3,161 | 3,088 | **1,031** | 15,727 |
| lever | 3,997 | 4,368 | 687 | **61** | 1,205 |
| bamboohr | 9,553 | 11,316 | 1,780 | pending pool | — |
| icims | 5,923 | 10,108 | 1,358 | pending pool | — |
| workday | 3,528 | 12,884 | 555 | pending pool | — |
| jobvite (NEW) | 3,745 | 0 | 3,099 | **1 live / 2,505 dead** | — |
| taleo (NEW) | 366 | 0 | 365 | **380 pairs live** | top: encompasshealth 1,864 |
| workable (NEW) | 823 subdomain | 0 | 815 | + feed census 4,887 | 153,040 |
| ultipro (NEW) | 141 | 0 | 141 | pending pool | — |
| personio | 128 | 117 | pending pool | — | — |

The taleo extension: the cdx records carry FULL careersection paths —
the extractor emits **(tenant, section) pairs** (535 pairs from 4
collections; sections like `uiowa|2b`, `chicago|103` are UNGUESSABLE —
the guess-form probe hit 1.5KB redirect shells; the pair-form found 380
live boards with counts. THE LESSON: crawl paths, not hosts — the URL
path is the enumeration, the subdomain alone is not).

**2. External seed datasets — the aging law, now measured:** the
Feashliaa lists age exactly as predicted (gh 8,333 seeded → 4,977
live = 60%; the CC union confirms the same population + the churn).
The upstream repo's own architecture note: they scrape 7 lists +
Workable's XML feed — no taleo/sf/ukg lists exist ANYWHERE upstream
(verified against the repo's data/ + README).

**3. CT logs (crt.sh) — measured near-DEAD for this domain family:**
`%.lever.co` / `%.greenhouse.io` / `%.jobvite.com` return the VENDOR'S
own infra wildcards (admin2.sandbox, hire.blue…); `%.myworkdayjobs.com`
502s on size and the per-instance `%.wd1.…` query returns 2 "tenants"
(envops-gms + infra) — **the wildcard-cert reality: providers hide
individual tenants**; `%.taleo.net` = 24 subdomains of which ~20 are
Taleo's own infra; icims/ultipro/sapsf = infra + a handful of real
subdomains (amway-class, ~dozens). Yield: single-digit real tenants
vs thousands needed. **DEAD FRONT — documented with evidence.**

**4. Name derivation + probe — the long-tail catcher, LIVE:** the DOL
LCA backbone (59,649 employers) → suffix-strip/first-word/concat
candidates → keyless board APIs. Running full-GH in background at
~8 probes/s: **1,551 hits in the first 34,500 probes (4.5% live-hit
rate)** — after dedup vs the seed + CC union this is the third
independent discovery channel (the one that catches tenants no crawl
ever saw). Lever/Ashby variants queued behind it.

**5. Workable — the complete census (the S51 RB7 promise, delivered
differently):** the public XML feed (workable.com/boards/workable.xml,
~870MB, rebuilt hourly — documented for job boards by Workable
themselves) IS the full tenant enumeration: **4,887 distinct companies
/ 153,040 live postings** (44k remote), no probing needed. The JSON
API (jobs.workable.com/api/v1/jobs, limit max 20/page, 173,066 jobs)
carries company handles but rate-limits hard (429 after ~1,160 pages)
— the feed is the census surface, the API is the adapter's (already
built). The feed fetch truncated at 747MB (HTTP/2 stream error) — the
census covers the complete prefix; re-fetch for the tail is a rerun.

**6. The dead/dying platform verdicts (honest):**
- **Jobvite: 96% dead** (1 live of 3,099 verified; 566 shells) —
  the platform is end-of-life; the contract is kept for the census
  axis, the seed = the shell pool only.
- **SuccessFactors/sapsf: ZERO vendor-domain boards in 8 crawls** —
  the Career-Site-Builder migration moved tenants off
  {tenant}.sapsf.com onto customer domains. Vendor-domain enumeration
  is IMPOSSIBLE for this class now; discovery = company-site crawling
  (the board-detect lane's job).
- **SERP site: — no yield from the sandbox tooling** (the WebSearch
  engine returns nothing for site: queries; zai search 429s after
  20-50). DEAD until a scalable SERP exists.

## C. What shipped into the pipeline (all local + GitLab, org-blocked)

- **seed_s56()** in build_ats_directory.py: verified-live rows land
  live+counted+stamped (saving the drain the re-probe); dead rows
  resurrect (the S54 craigslist-refresh class); pending pools land
  pending (the drain classifies on cadence). The DB is at
  **74,914 rows (+14,478 from 60,436: 7,722 verified-live inserts +
  194 dead→live resurrections + 6,756 pending)**: gh live 6,340 / ashby 3,342 / lever 1,833 /
  workable 4,887 live / taleo 380 live. (Jobvite's 566 shells did NOT
  ship as seed rows this round — the platform is 96% dead; the
  contract + pins exist for a future census round. The workday/
  personio/ultipro/workable-subdomain CC pools were DROPPED from the
  pending file by the review's mass-kill finding — probe-less or
  dialect-mismatched rows would have died evidence-free on the first
  drain leg.)
- **3 new probe contracts**: probe_jobvite (the invalid-redirect
  marker), probe_taleo (the pair form), probe_workable (the
  feed-census read). All pinned in test_ats_directory.py
  (**19 new pins**).
- **Suite: 2,760 green** — including the session's collateral fixes:
  the 6 org-side time-bomb tests (fixed Oct dates crossing the 60-day
  staleness cutoff between Dec-17 and Dec-21 — fixtures rebased to
  relative dates; the class is real: any fixed-date fixture has a
  fuse) and the s38 live-census nio/nio-usa pair (the Dec-21
  csv-export bundle shipped 5 nio-usa rows alongside 'nio' — the
  corporate-suffix gap; alias added + bundle re-keyed).

## D. The open queue (next session)

1. **The org push (PAT-gated)** — the new seeds/code/DB reach the GHA
   drain only via push to job-sourcing/pipeline. Ask the user for a
   fresh GH PAT; then: push, dispatch ats-drain, watch the first leg
   classify the 5,822 pending pool.
2. **The derivation full run** (background, ~3h more) — harvest its
   hits, then the lever/ashby variants; merge into a 4th seed file.
3. **The workable feed re-fetch** (the 120MB tail) + the JSON-API
   handle pagination (429-limited; secondary).
4. **The Workday 4,912 stale-error pool** re-probe (pre-existing; the
   drain's retry-errors pass).
5. The ukghc/jobvite-era UKG modern forms + the Personio census —
   low priority (their CC pools are HELD OUT of the pending file
   until probe contracts exist — the RA16 law).
6. **The taleo alias-pair class** (healthsouth|encompasshealth both
   host the same 1,864-job board post-rename) — the directory models
   hostnames so both rows are legitimate; job-count SUMS across
   aliases double-count (a stats-interpretation caveat, not a data
   bug; the export dedup can collapse them later if needed).
7. **The workable feed tail** — the census file re-fetch re-run (the
   747MB prefix covered 4,887 companies; the ~120MB tail re-fetch is
   a rerun of s56_workable_census.py — now writes the DICT form the
   probe reads).

## E. The env/hygiene ledger

- GH PAT dead (both forms 401); org repo public + reachable; GitLab
  mirror = the backup channel (gl-snapshot baseline on main + s56
  living branch). The /home/sync tarball at session close.
- The firecrawl credit window (Dec 22-30 reset) — the S55 queue's
  post-reset build round remains the OTHER pending round; untouched
  this session by design (the discovery charter burned no credits —
  all keyless).
