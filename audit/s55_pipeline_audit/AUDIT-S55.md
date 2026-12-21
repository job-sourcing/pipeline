# S55 — the FULL pipeline + sourcing-strategy + collection audit

> Owner directive (2026-12-17): "now fully audit the current data
> pipeline and job sourcing strategies & collections owned by this
> JSR repo, to ensure everything is all up to date, correct, and
> optimal, esp. on the sourcing strategy front it should exhaust what
> we can get publicly."
>
> This is the 2026-12-12 successor of the Aug-2026
> `ingest/SOURCE_AUDIT.md` (the adapter-era matrix) and the S54
> collection-freshness audit (`audit/s54_collection_audit/`). Three
> axes: (A) pipeline correctness/health, (B) the sourcing-strategy
> exhaustion matrix — every publicly-reachable source class vs ours,
> (C) collection freshness (the S54 instrument re-run).

## A. Pipeline health — verdict: GREEN, three data-quality defects found (one fixed in-session)

**The lane fleet (20 workflows, checked Dec-17):** all nine daily/
weekly lanes green on their latest runs (board-watch 297, li-board 70,
jd-refetch 328 on the S53 shard layout, mirror-ship 3, csv-export 132,
refresh-watchdog 151, the four role sweeps, ra/cf/gj board watches,
industry, ats-drain, sector-probe 807). The overnight unattended cycles
after the S54 close ran clean (the 22:47Z back-sync wave; the 14:15Z
jd-refetch slot fired 22:11Z — the S26 scheduler-delay class, ~8h late
but green). The only red lane = gj-dormant-watch (rides the firecrawl
fleet credit reset Dec 22-30, documented S54; the per-key verdicts are
in its run-6 log).

**The guards (S53/A16):** shard store 85/80/97MB per-shard guards, the
20k-row cap on roles-gen, the 90MB fail-loud backstops, write-guards
on industry JSONs + UI payloads, rolling trims on logs — all live
(the overnight mirror round exercised the union-merge + back-syncs with
zero tripwire hits).

**Data-quality defects (the "correct" axis):**
1. **[FIXED S55] the pm l0 date bug** — project_l0's posted fallback
   sliced the corpus' relative-date strings ('6 Days Ago'[-10:] →
   '6 Days Ago'; 'Posted Today'[-10:] → 'sted Today'): 62 pm-bundle
   rows shipped garbage dates. gen fixed the same seam in S49-B
   (audit F8, earliestEvidenceDate); the pm twin now mirrors it.
   Verified live: 0 garbage dates / 172 real dates / 64 honestly
   dateless.
2. **[FIXED S55] the audit instrument's clone-artifact stamp** — the
   s54 collection instrument read file mtimes; a fresh clone stamps
   every file "today" (the SMB pools read "Dec-17 fresh" on a day
   nothing touched them). Tracked files now floor at the git commit
   date (the pools read 2026-10-28 — aging, the standing re-vendor
   owner item).
3. **[documented] the 'retired-label residue' re-confirmation** —
   the Oct-07 `*_us_fulltime` cluster (cognition/creatify/fireworks/
   genspark/hyperbolic/onyx) = one-leg-ever state files with no config
   entry (retired residue, not dead lanes — the S54 verdict re-verified).

## B. The sourcing-strategy exhaustion matrix (the emphasized ask)

### B.1 — the source-health table (the sweep layer, verdicts from the Dec-16 envelopes + live probes Dec-17)

| Source | Runner verdict (Dec-16) | Live probe (sandbox) | Root cause | S55 state |
|---|---|---|---|---|
| dice | ok | ok (210 rows/q) | — | healthy |
| findwork | ok | ok (1,000 rows) | — | healthy |
| indeed (jobspy) | ok | — | — | healthy (the biggest aggregator we reach) |
| adzuna | ok / quota / HTTP503 | ok (500 rows) | free-tier 500/day quota across multi-family sweeps | by-design cycle |
| talent | ok | — | — | healthy |
| himalayas | ok | — | — | healthy |
| wellfound | ok | — | — | healthy |
| yc (Y-combinator boards) | ok | — | — | healthy |
| hn (Who's Hiring) | ok | — | — | healthy |
| wwr_rss (WeWorkRemotely) | ok | — | — | healthy |
| free_trio (remoteok+jobicy+arbeitnow) | ok | — | remotive retired D-S36-1 | healthy |
| ziprecruiter (B4 only, firecrawl) | blocked:x1 / ok:firecrawl | — | key-class | works via firecrawl on gtm |
| gj_role (Google Jobs L3, firecrawl) | http500 / preflight | firecrawl-side | firecrawl google-scrape 5xx under the credit crunch | structurally revived S54; harvests when firecrawl stabilizes (Dec 22-30 reset) |
| li_keyword (LinkedIn guest) | blocked:429 | — | the LI guest rate-wall | bounded (25-query cap); L0 li-board lane carries the boards directly |
| adzuna pm | HTTP503 | quota class | same | same |
| **jooble** | HTTPError (all 4 families) | **ok (147 rows)** | **Azure-egress block: Cloudflare on the GHA datacenter range**; dmm's 2,723 rows were ALL dateless (decaying to zero on the F1 bound) | **[FIXED S55] zenrows POST fallback, page-1 bounded, 25-call/run budget** (live-verified 20 rows/page under the 32KB relay cap) |
| **careerjet** | HTTPError (all families) | **ok (495 rows)** | **egress-blocked EVERYWHERE cloud: Azure 403, netlify-relay 403 ("Unauthorized access from IP 13.229.113.7"), zenrows 422/403×4 countries** — the referer+key auth works only from the session egress | **verdict: session-side-only source** (the craigslist doctrine class). The fetcher stays fail-soft on the runner (honest verdict); rows refresh only from session egress. Bundle residue: 32 dmm / 182 gen rows, Oct-dated, aging out |
| **muse** | HTTPError | CF 'Just a moment' 403 | **the muse public API got CF-walled recently** (was 'live from the Azure lane'); zenrows 404/422 | blocked class; rides the kit blob redesign + a post-reset firecrawl probe |
| usajobs | relay:truncated-body | direct 403 from HK | the relay's 32KB cap + RPP=3 STILL truncates (usajobs rows ≈ 11KB each — fat JobSummaries) | owner item (kit blob redesign); 6 pm-bundle rows remain |
| builtin | relay:truncated-body | direct 403 | builtin page > 32KB even with onlyMainContent | rides the kit blob redesign |
| glassdoor (B4, zenrows) | blocked:zenrows | — | zenrows block | B4-only; post-reset probe |

**The transport layer under it all (A17.1/2 doctrine held):** the
distinct-verdict + shrink-ladder design caught every class above
honestly — no mis-classified bad-json remains.

### B.2 — the missing-source-class verdicts (never-covered classes, live-probed Dec-17, `scripts/s55_gap_probes.py`)

| Class | Representative | Probe verdict | Decision |
|---|---|---|---|
| **remote-board long tail (keyless)** | **WorkingNomads** `/api/exposed_jobs/` | **200 keyless JSON, full JDs, ISO dates (42 rows)** | **[BUILT S55] fetch_wn live** — the Aug audit's never-built list starts draining |
| same list | JustRemote | 200 SSR (161KB) | post-reset build queue (HTML parse) |
| same list | DailyRemote | 200 SSR (290KB) | post-reset build queue |
| same list | Remote.co | 200 (thin stub page) | low value; parked |
| same list | Jobspresso / SkipTheDrive | CF-challenge / thin | parked |
| **legacy big boards** | **CareerBuilder** | **firecrawl-scrapeable: 4.2KB SERP, 57 markers** (probed, no 5xx/truncation) | **post-reset build queue (Dec 22-30): firecrawl adapter, 1 credit/query** |
| same class | Monster | firecrawl reachable but 141B shell (needs JS-render tuning) | post-reset probe |
| same class | SimplyHired | CF-challenge (curl-cffi chrome131 too) | post-reset probe |
| **state/local job banks** | CalCareers (jobs.ca.gov) | **200 keyless SSR (53KB)** | next-session build: a `custom:calcareers` board-watch watch (the l0 lane — the right lane for state banks; usajobs covers federal only, state/local = the genuine public gap) |
| same class | NYC cityjobs | 200 keyless SSR (66KB) | same queue |
| EU portals | EURES/ESCO | 200 (skills API; the jobs portal needs its own probe) | out of the US lens; parked (the wttj adapter exists, unwired — same class verdict) |
| UK boards | reed.co.uk | the keyless API is gone (404) | out of lens; parked |
| authed classes | LinkedIn-authed, Glassdoor-full | doctrine D2 | deliberately skipped (standing) |
| gig platforms | Upwork/Toptal | out of scope (gig ≠ W2 postings) | doctrine |
| H-1B / LCA | DOL extract | done (h1b-extract research lane) | complete |

### B.3 — what we already cover (the production census)

- **L0 company-board corpus**: 309 board labels / 291 watches across
  **33+ ATS platforms** (greenhouse, ashby, lever, workable, feishuhire,
  adp, rippling, jazzhr, teamtailor, j2w, trinethire, oraclehcm,
  ultipro=UKG, paylocity, talentadore, bamboohr, radancy, trakstar,
  icims, jobvite, isolved, paycom, cwsjobs=Taleo, mokahr, personio,
  ttiproxy, workstream, breezy, wpjobboard, antintl, wuxibio,
  smartrecruiters, + 171 custom site scrapers) + 21 gj google-jobs
  contracts + 39 LinkedIn-guest boards + 8 quarantined.
- **ATS directory discovery**: 8 platforms × 31,290 live boards
  (paylocity 9,988 / bamboohr 8,650 / greenhouse 4,977 / icims 2,544 /
  ashby 2,311 / lever 1,772 / workday 1,034 / smartrecruiters 14),
  self-chaining ats-drain.
- **The sweep layer**: 22 fetchers incl. wn (above) across 4 role
  families × 114 GTM / 7 pm / dmm / gen queries.
- **Meta/aggregation**: Google-Jobs L3 (firecrawl, all four families,
  revived S54) + the gj board contracts.
- **Industry lanes**: genai_media + home_services + craigslist
  (session-side doctrine, refreshed S54: 8,352 rows/30 cities).
- **Federal**: usajobs (degraded under the cap, owner item).

### B.4 — the coverage verdict

Honest framing per class (a single % would be false precision):
aggregator-SERP coverage is strong (9 of 12 named classes healthy,
2 restore paths live this session, 3 blocked classes with routes
queued); ATS-direct + company boards are the repo's strongest class
(33 platforms + 36k-board directory — the unique-company spine);
the genuinely-missing public classes after S55 = the legacy big
boards (firecrawl route verified, credits-gated), the state/local
job banks (keyless, probed — next-session build), and the long-tail
remote boards (WorkingNomads done; 4 more in queue). The Aug-2026
"~70-75% of accessible US tech postings" estimate is superseded by
this per-class matrix; the ceiling classes (LinkedIn-authed, full
Glassdoor, Careerjet-from-cloud) stay doctrine-or-blocked.

## C. Collections — re-audit (the S54 instrument, Dec-17 re-run)

Unchanged from the S54 census except: every GHA-refreshed collection
advanced with its lane (boards Dec-16→stamps current, four role
bundles Dec-16, shards 26,875 rows, workday 486 files, ui fresh);
the SMB pools read their TRUE Oct-28 stamps post-instrument-fix
(the standing re-vendor owner item, due Dec-21); craigslist stays
the session-side doctrine lane (refreshed Dec-16 S54-D). The audit-
then-refresh law (A17.5): nothing new to refresh — everything GHA-
covered SKIPS; no lane-coverage gap exists.

## D. The S55 in-session changes

1. `scripts/role_sweep.py` — fetch_jooble zenrows fallback (the
   Azure-egress restore); fetch_wn (WorkingNomads, keyless); the pm
   l0 earliestEvidenceDate fix (F8's twin); the wn roster + layer-map
   registrations.
2. `scripts/s54_collection_audit.py` — the clone-artifact stamp fix.
3. `scripts/s55_source_health.py` + `scripts/s55_gap_probes.py` —
   the two reusable audit instruments (source-health probes; the
   missing-class probes).
4. `ingest/tests/test_s55_source_health.py` — 7 pins.

## E. The queue this audit leaves

1. **Post-credit-reset (Dec 22-30) build round**: CareerBuilder adapter
   (firecrawl, verified 4.2KB SERP), Monster JS-render probe,
   SimplyHired probe, jooble pages-2+ restoration check, muse
   firecrawl probe, the gj L3 harvest verification.
2. **Next session**: the state/local job-bank class (CalCareers +
   NYC as `custom:` board watches — the l0 lane), JustRemote/
   DailyRemote HTML adapters.
3. **Standing owner items**: the agent-fetch-kit blob redesign
   (restores usajobs/builtin/muse + the long-page class), the SMB
   re-vendor (due Dec-21, sibling-repo sources), the GitLab mirror
   (project not found), the M1 quarantine re-probe lane, the
   error-kind taxonomy.
