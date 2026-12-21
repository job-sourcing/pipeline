# DESIGN-S50 — ATS-MAXXING: the exhaustive tenant-discovery charter

> **Status:** v2 FINAL — two peer-review rounds absorbed (R-A: T1/T2
> mechanical, 20 findings; R-B: strategy §1/3/4, 14 findings — both GO
> with amendments; all P0/P1 folded below, marked [RAn]/[RBn])
> **The user's charter:** "we solve the aggregator play here — exhaustively
> (or as close as we can) collect every ATS tenant; once we do, we are
> essentially a mini-aggregator operating at a much better scale."
> **Scenario 1** (targeted company + known ATS board → standardized adapter
> pipeline): BUILT and shipping. **Scenario 2** (exhaustive tenant/site-id
> discovery, then harvest the whole hose): HALF-BUILT, stuck, and its only
> runner is a green no-op zombie. This design finishes Scenario 2.

## 0. Audited state of the world (2026-10-30, all measured)

### The adapters (Scenario 1 — healthy)
`site_boards.py` (12,991L): **32 platform-general adapters** (Greenhouse,
Ashby, Lever, Workable, Paylocity, ADPWorkforceNow, JazzHR, Teamtailor,
Radancy, Rippling, Breezy, Jobvite, OracleHCM, TalentAdore, Workstream,
BambooHR, UltiPro, J2W, SmartRecruiters, Trakstar, iCIMS, Paycom, SSRPage,
Trinethire, MokaHR, Personio, Isolved, Tribepad, CWSJobs, LinkedInCompany,
GoogleJobs, RemoteAggSweep) + **~40 company-specific customs** (ByteDance,
Alibaba, TripCom, FeishuHire, XHS, WuXi Bio, AntIntl, Orbbec, Dify, A123,
Longi, SFUS, Infold, EcovacsUS, ...). Plus the `sources/` standalone
adapters (workday CXS, greenhouse, ashby, lever, smartrecruiters, personio,
workable). All map onto the workday-contract list-row shape → the phase
chain (extract→enrich→dedup→export) is platform-agnostic.

### The directory (Scenario 2 — the asset)
`ingest/data/ats_directory.db` — 15,872 rows: greenhouse 5,294 live /
3,039 dead (164,127 jobs on live), ashby 2,437 live / 724 dead (43,143
jobs), lever 1,964 live / 2,404 dead (57,952 jobs), smartrecruiters 10
live. **7,705 live boards ≈ 266k jobs sitting behind them.** Probe
machinery: 4 probes only (greenhouse/lever/ashby/smartrecruiters).

### The three defects (measured, root-caused)
1. **The drain bilateral defect (the zombie).** The workflow gate runs
   `gha_drain.py --counts` expecting a cheap needs-work count + a
   `DRAIN_PENDING` env; **gha_drain.py has no argparse at all** — it
   ignores `--counts`, runs the full `main()` (a no-op: no pending, no
   reclaimable errors → "complete"), **never emits DRAIN_PENDING (the
   variable does not exist in the file)**, and so every later step
   (`if: env.DRAIN_PENDING && ...`) SKIPS. The workflow comment promises
   an S37-W3 "refresh mode" (`--refresh-days 30 --dead-refresh-days 95`,
   "the no-op gate now counts refresh-eligible rows", "defaults live in
   gha_drain.py") — **none of it ever landed in either script** (the
   comment-only class). Result: `runner_legs` shows the last real
   activity 2026-09-10; the snapshot aged >6 weeks; the Oct 15/21/28
   runs were all green no-ops.
2. **Workday is dark.** The seed carries 7,617 `tenant|instance|site`
   triples; upstream has **12,884** (our copy is stale). There is no
   `probe_workday` in PROBES — the biggest ATS by tenant count (and the
   one with the best no-auth public CXS API, verified live 2026-09-08)
   has never been probed.
3. **Three seed lists are sitting unimported in the dataset we already
   use.** Feashliaa/job-board-aggregator (the source of our 3 seed
   lists) carries **7 platforms**: we import 3. Unimported, measured
   today: `bamboohr_companies.json` **11,316** slugs,
   `icims_companies.json` **10,108** slugs,
   `paylocity_companies_clean.json` **10,252** GUIDs (with company
   names + job counts!). Plus the workday refresh = **+36,943 new
   tenant rows** ready to import at zero cost. All three have production
   adapters already (`BambooHRAdapter`, `ICIMSAdapter`,
   `PaylocityAdapter` — live-pinned).

### Probe contracts (all live-verified this session)
- **workday**: `POST https://{tenant}.{inst}.myworkdayjobs.com/wday/cxs/
  {tenant}/{site}/jobs` body `{"limit":1,"offset":0,"searchText":""}` →
  200 `{total}` (capped 2,000); 404 → dead. (Adapter docstring quirk-set
  applies; `limit` MUST be ≤20.)
- **bamboohr**: `GET https://{slug}.bamboohr.com/jobs/embed2.php?
  version=1.0.0&format=json` → 200 JSON `departments[].positions[]`
  (count = Σ positions); 404 → dead. Verified live (100percentgroup).
- **icims**: `GET https://{slug}.icims.com/jobs/search` (slug INCLUDES
  the `careers-` prefix where present) → follow redirects; live =
  200 with `iCIMS_JobCardItem` markers (or the `/jobs/{id}/` link
  shape); 404 → dead; 200-without-markers → error (never misclassify a
  parking page). Verified live (careers-gbrx 200, careers-westallisheating
  200; theharrispoll 301, msasafety 302 — redirect-follow required).
- **paylocity**: `GET https://recruiting.paylocity.com/recruiting/jobs/
  All/{guid}` → 200 HTML with `window.pageData = {... "Jobs": [...]}`;
  count = len(Jobs); 404 → dead. The seed itself carries `name` + a
  `jobs` count → the probe can also TRUST the seed count for
  zero-request seeding (but still verify).
- greenhouse/lever/ashby/smartrecruiters: as in PROBES today.

### The consumption side (how tenants become jobs)
- `ats_resolve.AtsDirectory.resolve(company)` → board URLs → the
  adapters' `*_ORGS`/`*_BOARDS` knobs (company→board lookup).
- `detect_platform(link)` → (platform, slug) from any stored job URL
  (applies retroactively to ~50k stored rows — an untapped mining
  surface; see T6).
- The census consumes `ats_directory_snapshot.json` as a company axis.
- The corpus (jobs.json, 8,126 rows / 359 companies) is fed by the
  283-watch board_watch lane + board_dump — today a curated-CA-only
  intake. **The 7.7k live boards are NOT harvested** — the gap between
  the directory asset and actual job collection.

## 1. The strategy (three horizons)

**H1 — Import + probe the known universe (mechanical, this session).**
+36,943 seed rows, 4 new probes, the drain repaired, the campaign runs
itself on free GHA minutes. Directory grows 15,872 → ~53k rows. Expected
live yield (at gh/ashby/lever's ~62% live ratio): ~25-30k live boards.

**H2 — The refresh heartbeat (this session).** The refresh mode the
workflow already describes: live>30d and dead>95d re-probe cycles,
attempts reset per cycle, staleness-first. Steady state ≈ 2,740
re-probes/week (the workflow's own arithmetic, now actually true).

**H3 — The harvest bridge + the expansion plays (design now, build
next).** Live boards must FLOW into job collection (the mini-aggregator
step), and tenant discovery must go BEYOND the 7 dataset platforms
(name-derivation probing, apply-URL mining, careers-page fingerprinting,
Common-Crawl enumeration). These are designed in §3/§4; implementation
is S51+ scope.

## 2. T1/T2 — the mechanical build (the drain repair + the expansion)

### T1. gha_drain.py gets an argparse (the bilateral fix, both sides)
```
gha_drain.py [--counts] [--refresh-days N] [--dead-refresh-days M]
```
- `--counts` = the gate: computes needs-work = pending + reclaimable
  errors + refresh-eligible live (stale > N days) + refresh-eligible
  dead (stale > M days). Emits `DRAIN_PENDING=<n>` (always, 0 included)
  to GITHUB_ENV + a stats line. **Never bumps legs, never probes.**
  Missing/unreadable DB → print + `DRAIN_PENDING=0` + **exit 1** (RED —
  the promised SystemExit behavior).
- The drain driver (no flags) = today's loop, but `run_batch` passes
  `--refresh-days/--dead-refresh-days` through to the builder, and the
  completion predicate uses the same needs-work count (one predicate,
  no copies — the W6c P3-4 doctrine done right).
- Knob defaults live HERE (30/95) as the workflow comment claims.
- Pins: `--counts` emits DRAIN_PENDING (stale → >0, fresh → 0, missing
  DB → rc 1), `--counts` never bumps legs, the drain predicate == the
  gate predicate (a golden-shape pin), the driver passes the knobs.

### T2. build_ats_directory.py: refresh mode + 4 new probes + seed growth
1. **Refresh mode:** `--refresh-days N --dead-refresh-days M` (defaults
   none). When armed, the batch claim order = (a) true pending, then
   (b) refresh-eligible live (staleness-first: oldest `last_probed_at`
   first), then (c) refresh-eligible dead, then (d) aged error sweep.
   A claimed row's `attempts` RESETS to 0 for the cycle (per-cycle
   budget — the cap never marches across cycles; the workflow comment's
   semantics). Status stays live/dead while probing; a re-probed live
   board updates job_count + last_probed_at; a dead board that came
   back → live (the resurrection class); attempts++ per probe as today.
2. **probe_workday(slug_triple)**: POST CXS limit=1 → total (honest cap
   note: total ≥ 2,000 records as 2,000 — the 2,000-cap quirk; the
   count is a floor, fine for directory purposes). 404/000 → dead.
   Slug format in the DB: store the full triple string in `slug`
   (`tenant|inst|site`) — the row's primary key stays (ats, slug).
   Company = tenant (canonical enough; the resolve() seam joins by
   name later — gha_name_backfill already exists for the name pass).
3. **probe_bamboohr(slug)**: embed2.php JSON → Σ positions across
   departments; `{"departments":[]}` with 200 → live:0 (honest — a
   live board with no open roles is LIVE, not dead; the blankState
   JSON shape proves the tenant exists); 404 → dead; JSON-fail → error.
4. **probe_icims(slug)**: `{slug}.icims.com/jobs/search` (allow_redirects
   =True, the 301/302 class): 200 + `iCIMS_JobCardItem` (or
   `Page 1 of N`) → live, count = N×50 estimate if pager present else
   count of card items (honest floor); 404 → dead; 200-without-markers
   → error (the parking-page guard); connection-error → error.
5. **probe_paylocity(guid)**: jobs/All/{guid} → pageData Jobs count
   (seed's `jobs` field cross-checked — probe wins); 404 → dead.
6. **seed()**: loads all 7 lists (the 3 today + bamboohr + icims +
   paylocity [dict-shape: take `guid`] + workday). The upstream files
   are committed at `ingest/data/ats_seed/` (bamboohr/icims/paylocity
   downloaded this session; workday refreshed 7,617 → 12,884).
   SmartRecruiters keeps its curated 10 (no upstream list exists).
7. **Pins:** each probe (live case pinned to a recorded response shape,
   dead case, marker-gate case), seed idempotency for the 4 new lists,
   the refresh claim order, the attempts-reset per cycle, the
   resurrection path (dead→live), live-with-0-jobs ≠ dead.

**Throttle policy:** bamboohr.com / icims.com / paylocity.com /
myworkdayjobs.com are 4 new probe hosts — the existing per-request sleep
(0.3s) + per-batch spread (ORDER BY RANDOM across ATSes) applies; no new
politics needed. iCIMS gets a redirect-follow timeout bump (15s as-is).

### The campaign arithmetic (T3 — runs itself once T1/T2 ship)
~36,943 new + 9,705 stale-live + 6,167 stale-dead ≈ 52.7k probes. At
the measured ~1.1s/probe (0.3 sleep + ~0.8 fetch) ≈ 4,300/80-min leg →
~13 legs ≈ **2 days at the 8-legs/day cap**, zero credits, free minutes.
Then steady state per the workflow arithmetic (~2,740 re-probes/week).

## 3. T4 — the harvest bridge (design; build = S51)

The gap: 7.7k live boards (→ ~25-30k after H1) with ~266k+ jobs are a
DIRECTORY asset, not collected rows. Options considered:

- **(a) Widen board_watch** — add live boards as 283-style watches.
  REJECTED as the primary path: the watch is a curated-CA target list
  with per-company corroborate/titlesearch depth (expensive per row);
  scaling it to 25k boards destroys its semantics and its GHA budget.
- **(b) A new mass-harvest lane (chosen).** A directory-harvest workflow:
  daily, take the live boards by staleness/job-count priority, run the
  LIST phase only (no corroborate/titlesearch — those are per-target
  depth tools), emit rows into a new `ats_harvest` tier (an l0-sibling:
  corpus-grade, US-filtered where the board serves country facets),
  bounded per-leg (time-budgeted like the drain, checkpointed to git).
  Rows land in the corpus union → the existing dedup/grading/emit
  chains. Rate: ~7.7k boards × 1-3 req ≈ a 1-2h/day lane at steady
  state — GHA-feasible, zero credits, no new secrets.
- **(c) Query-based intake via the existing role sweeps** — the sweeps
  already union seed envelopes; the harvest tier feeds the same envelope
  seam (board rows, layer l0). CHOSEN AS THE EMIT SHAPE: the harvest
  emits the same bundle rows the l0 corpus uses, so the UI + dedup +
  the JD-cache consult (S49-C's machinery) all work unchanged.

Design decision for peer review: the harvest's board-priority function
`stale_first + job_count_desc + (CA-relevance boost via census key
join)`, and whether the harvest tier ships `geoTier` (probably "l0"
layer only, no geoTier — the tier ladder is fetch-scope metadata).

## 4. T5/T6 — the expansion plays (design; build = S51+)

Beyond the 7 dataset platforms, the tenant-discovery ladder (all
measured-cheap, ordered by yield/cost):

1. **Apply-URL mining (zero external requests, do FIRST).**
   `detect_platform` over every stored job URL (~50k rows across the
   role bundles + the corpus + the CSV exports): each row's url/apply
   link classifies its company's ATS + slug → a discovered-boards.jsonl.
   This mines iCIMS/jobvite/oracle/paycom-class tenants WE ALREADY
   touched (the aggregators link to apply pages). Yield estimate: the
   aggregator rows (adzuna/indeed/careerjet ~11k in gen alone) carry
   apply URLs on a large fraction — thousands of tenant discoveries at
   zero cost. Feeds the directory as `ats=discovered:<platform>` rows
   (company-keyed, verified by one probe each).
2. **Name-derivation probing (cheap, bounded).** For shared-surface
   hosts, company names → candidate slugs (the normalize_match_text
   derivatization: lowercase, strip spaces/inc/punctuation). Probe:
   `{cand}.bamboohr.com`, `{cand}.applytojob.com` (JazzHR),
   `{cand}.breezyhr.com`, `{cand}.teamtailor.com`, `{cand}.workable.com`,
   `careers.smartrecruiters.com/{cand}` (SR api), `{cand}.personio.de`,
   `jobs.jobvite.com/{cand}`. Run over the 550k CA universe + the
   census roster + the directory's learned company names
   (cross-pollination: a greenhouse tenant is a name-candidate for 8
   other platforms). Cost: ~10 req/company × however many we prioritize
   — CA-relevant first. This is the "close to exhaustive" play for the
   shared-surface class.
3. **Careers-page fingerprinting (medium cost).** The census/probe
   machinery (S49's three-tier ladder incl. the free Netlify fleet)
   already fetches company careers pages; classify the HTML by embed
   markers (boards.greenhouse.io/embed, jobs.ashbyhq.com script,
   api.lever.co, myworkdayjobs.com, iCIMS_Anchor classes, Oracle
   hcmUI/CandidateExperience, successfactors career.*, paycom,
   recruiting.paylocity.com). The census corpus already holds 359
   companies' pages; the 550k universe is the long tail. Catches the
   custom-domain tenants no slug surface exposes.
4. **Common Crawl index enumeration (free, exhaustive-ish, stale).**
   `index.commoncrawl.org` URL-prefix queries for
   `jobs.lever.co/*`, `jobs.ashbyhq.com/*`, `boards.greenhouse.io/*`,
   `*.myworkdayjobs.com/*`, `*.bamboohr.com/careers*`,
   `*.applytojob.com/*`, `jobs.jobvite.com/*` → the crawl-visible
   tenant list per host. Bounded by crawl freshness (months) — good for
   FOUNDATIONAL coverage, weak for new tenants. A one-shot per crawl
   release (quarterly), batched into the directory as pending rows.
5. **The dead-refresh resurrection (already T1).** Dead boards at 95d
   re-probe — tenants migrate ATSes constantly; the dead pool is where
   the lever→greenhouse moves show up.

**Not in scope (explicit):** paid tenant-directories (LinkUp/Indeed
data feeds), LinkedIn-authed surfaces, per-customer-auth ATSes (the
D2 line), and any human-assist scraping. The honest ceiling stands.

## 5. Risks / gotchas (pre-identified for the reviewers)

1. **The live-with-0-jobs semantics** — BambooHR's blankState is a LIVE
   tenant with no roles (the directory's `job_count` floor is honest 0;
   harvest must not treat 0 as dead). The refresh cycle re-checks them
   at the live cadence (30d).
2. **iCIMS redirects** — 301/302 to marketing pages exist; the
   marker-gate (iCIMS_JobCardItem / Page 1 of N) is the live proof.
   Redirect-follow ON but final-response-gated.
3. **Workday's 2,000-cap** — total is a floor; fine for the directory;
   the harvest list-phase uses the facet-partitioned fallback (already
   built in iter_board_postings).
4. **Paylocity GUID keys** — the DB's (ats, slug) PK holds the GUID as
   slug; company names ride the `company` column (seed-provided).
5. **DB growth** — 15,872 → ~53k rows; the snapshot JSON grows ~3.4×
   (fine; the snapshot is the committed fallback, resolve() also uses
   the DB); the census axis-read is one-shot per run.
6. **The greenhouse dead pool is 3,039** — dead:live ≈ 37% suggests the
   upstream list has aged (companies left greenhouse); the 95d
   resurrection cycle is the honest counter.
7. **The mirror** — the ats_seed files + the DB + snapshot ride the
   jsr→org mirror like every other data artifact; the workflow is
   org-side (free minutes). The INGEST_ENV secret is NOT involved (no
   credentials needed — pure public endpoints; per the workflow's own
   "Install package (base deps only — no credentials needed)").
8. **seed() ordering vs the campaign** — seed BEFORE the drain legs run
   (the drain claims pending rows; seeding mid-campaign is fine — new
   pending rows are claimed next leg; idempotent INSERT OR IGNORE).
9. **The snapshot export cadence** — export_ats_directory.py runs in
   the workflow behind DRAIN_PENDING (fixed by T1); the census reads
   the snapshot — after the campaign the census axis grows with it.

## 6. The test plan (with the suite)

- `test_gha_drain_counts.py`: the gate contract (5 pins, T1).
- `test_ats_directory.py` (extend): 4 new probes × 3 cases + seed
  idempotency + refresh-claim order + attempts-reset + resurrection
  (12-14 pins, T2).
- The identity doctrine: existing directory pins must stay green
  (the refresh mode is flag-gated; default behavior unchanged).

## 7. Session split (context budget)

- **S50 (this session):** T1 + T2 + the seed import + pins + the drain
  campaign START (dispatch the workflow) + this design + peer review.
- **S51:** T3 verification + the harvest bridge (b) + apply-URL mining
  (T6.1) + name-derivation sweep design-final.
- **S52+:** careers-page fingerprinting at census scale, Common Crawl
  enumeration, the expansion metrics (the coverage matrix refresh).

---

## 8. v2 AMENDMENTS (the peer-review absorption — binding)

### From R-A (T1/T2 mechanical review):

**[RA1·P0] The --counts RED path must escape the rc-0 catch-all.** The
current `__main__` wraps everything in BaseException→emit_result(failed)
+ rc 0 — a corrupt-DB day would produce a GREEN gate with no
DRAIN_PENDING: the zombie reborn. --counts runs OUTSIDE that wrapper;
every DB read wrapped in `except sqlite3.Error → print + DRAIN_PENDING=0
+ sys.exit(1)` (missing AND unreadable both RED). --counts never emits
DRAIN_RESULT.
**[RA2·P0] ALL five driver predicate sites move to needs_work()** —
`:229` early-exit (the day-one trap: 0 pending + 15,872 refresh-eligible
must yield verdict `pending`, never "nothing pending — complete"), the
`:235` sweep-arm check, `:248-249` result, `:272` loop break, `:285-286`
final result. The entry predicate `needs_work() == 0 → complete, no leg
bumped` stays BEFORE _leg_guard (the no-work-day-burns-no-leg pin).
**[RA3·P0] The cross-file invariant gets a golden pin:** on a fixture
DB with one row in every (status × attempts × age) cell:
needs_work() > 0 ⟺ the builder's combined claim classes are non-empty;
needs_work() == 0 ⟹ next run_batch claims 0 rows. Refresh-eligible
live/dead claims are NOT attempts-gated (the claim-time reset handles
the cap); error sweeps stay attempts-gated.
**[RA4·P1] The probe UPDATE must not clobber company:**
`company = CASE WHEN ? <> '' THEN ? ELSE company END` — else the
paylocity seed names die on first probe and every 30d greenhouse refresh
wipes the name-backfill lane's work (the ping-pong-forever defect).
**[RA5·P1] workday: 404 → dead; connection/timeout/non-200 → error**
(NOT terminal dead — a DNS blip must not freeze a board 95 days).
**[RA6·P1] needs-work is FIVE-term:** pending + same-cycle reclaimable
errors (1h/attempts<2) + **error rows aged past dead_refresh_days
(cycle-rollover, claimed with attempts reset — the iCIMS parking-page
round-1 pool must not accrete terminal)** + stale-live + stale-dead.
**[RA7·P1] _BOARD_URL gaps fixed with T2:** icims +
paylocity templates added; workday template triple-aware
(`{tenant}.{inst}.myworkdayjobs.com/{site}`) — else the export ships
literal `https://nvidia|wd5|...` garbage mid-campaign. Pins for all.
**[RA8·P1] The seed runbook:** seed runs LOCALLY, commits DB + 4 seed
JSONs, rides the mirror; the org row-count is verified >50k BEFORE the
first dispatch (a lagged mirror = the gate counts 0 = silent no-start).
**[RA9·P1] paylocity probe refuse-cases:** 200-without-pageData →
error; pageData-without-Jobs → error; brace-matched extractor (the
adapter's tolerant fallback), never naive json.loads.
**[RA10·P2] Cutoffs computed in Python as ISO-T strings** passed as
SQL params (the latent T-vs-space comparison quirk in the -1h sweep).
**[RA11·P2] _REQUEST_S = 15.0 + float(SLEEP).**
**[RA13·P2] iCIMS N×50 relabeled: cap-bounded ESTIMATE** (cards +
(N−1)×50 when the pager is present).
**[RA16/17/18·P2] Pins:** seeded-ats ⊆ PROBES; paylocity dict-branch
skips+counts guid-less entries; seed provenance ledger (source URLs +
download dates + counts committed with the lists).
**[RA19·P2] Probe company per platform:** workday=tenant, icims=slug
minus `careers-` prefix, bamboohr='' (rides RA4's CASE).
**[RA12·P2] Steady-state is ~7.5–9k re-probes/week post-expansion**
(not 2,740 — that was pre-expansion arithmetic).

### From R-B (strategy review):

**[RB1·P0] The harvest lands in a SEPARATE `ingest/data/ats_harvest/`
store (harvest.db, the committed-DB pattern), NOT the l0 corpus union**
— the corpus is the curated-CA artifact (8,126 rows / 359 companies);
harvest volume (0.9–1.6M jobs) would explode jobs.json to ~340MB–1.35GB
and the per-company file layout to ~35k files. A bounded top-N
promotion feeds the curated tier.
**[RB2·P0] The harvest enters the sweeps via a `project_harvest()`
projection TWIN with source tag `harvest` (NOT `board`, NOT the
seed-envelope seam)** — verified dead-on-arrival otherwise (the S50-A
board skip eats it; the dateless rule drops most ATS list rows).
Rows family-stamped in the projection (the PM-16 law).
**[RB3·P0] The honest harvest lane:** staleness N=7d priority,
job_count DESC, per-ATS quotas (workday's ~7.7k boards would
monopolize), per-day cap ~6,400 boards (2×80-min legs at ~1.5s/board)
→ full ~35k sweep every ~5.5 days; own workflow + concurrency group +
date-keyed leg cap. NOT "1-2h/day" (off by 2-3×; ~10× post-expansion).
**[RB4·P0] Apply-URL mining re-scoped:** measured yield is ~48 pairs /
~29 net-new (the aggregator rows carry shell permalinks — 0/7,211
adzuna, 0/4,039 indeed, 0/3,660 careerjet); still first (zero-cost) but
with honest numbers; _PLATFORM_PATTERNS extended with iCIMS (866
unclassified corpus URLs!)/jobvite/oracle-hcm/paycom/workstream/adp
shapes; the "aggregator deep-apply unwrapping" is a separate S52+
fleet-costed play.
**[RB5·P1] company_key for harvest rows:** harvest-store dedup by
(ats, slug, reqId); bundle-side `company_key = _company_key(learned_name
or humanize(slug))` through the same variants map; a one-request name
backfill INSIDE the harvest lane (lever board <title>, bamboohr/workday
og:site_name, paylocity seed); extend gha_name_backfill beyond
greenhouse (it is greenhouse-only today).
**[RB6·P1] Honest yields (fresh 30/platform samples):** bamboohr 87%
live but mean 6.8 jobs/board (SMB reality); paylocity 81% carry jobs
(109k claimed total, seed-provided); workday 60% live + 40% error
round-1 class (datacenter egress); iCIMS WAF-gated from datacenter
(hardened UA + marker-gate; expect a large round-1 error pool the
cycle-rollover reclaims). Totals: ~35k live boards (design's 25-30k
was LOW), 0.9–1.6M jobs behind them.
**[RB7·P1] NEW PLAY — the platforms' own aggregators:**
`jobs.workable.com/api/v1/jobs?query=…` is LIVE and public (measured:
totalSize 16,726 for one generic query, geo-partitioned works,
nextPageToken, rows carry company GUID + NAME) → a near-complete
Workable tenant census for ~1-2k requests, names included. PROMOTED to
S51 first-position. SmartRecruiters has NO cross-tenant search (404,
measured; the curated-10 has slug-case artifacts: 'Ubisoft' live:0
while 'Ubisoft2' = 313 jobs — a curation fix). Check teamtailor/
breezy equivalents in S51.
**[RB9·P1] Common Crawl endpoint form fixed:**
`index.commoncrawl.org/CC-MAIN-<id>-index?url=…` (the /index path
404s); unreachable from this sandbox — a runner-side reachability leg
verifies; a one-shot per crawl release, never a lane.
**[RB12·P2] Platform ranking (S51+):** iCIMS name-guessing PARKED
(~0.2-0.5% hit-rate at 7-15s/miss beyond the 10,108 list); OracleHCM
S52 via CC prefix + name-derivation; SuccessFactors ADAPTER-FIRST (no
adapter exists today — verified); Jobvite/JazzHR/Breezy name-derivation
S52 waves; Teamtailor/Personio DEPRIORITIZED (EU-weighted, the CA
charter); Workable promoted.
**[RB13·P2] Added risks:** WAF/anti-bot from datacenter egress (the
curl_cffi/fleet displacement machinery is the fallback class);
git-committed state growth at harvest scale (the harvest.db + bounded
snapshot pattern, never raw jsonl); paylocity single-host concentration
(10,252 GUIDs on recruiting.paylocity.com — the seed's zero-request
job counts make the priority function load-bearing); seed quality nits
(iCIMS `-careers-…` malformed entries; workday 40% error round-1).
**[RB14·P2] geoTier: ship NONE** — verified all 6,956 board rows carry
geoTier="" and the rank semantics make any tiered twin win the merge;
pin it. CA-relevance boost demoted to a when-name-available tiebreaker.

### The binding session split (v2):
- **S50 (this session):** T1 + T2 with ALL [RA] P0/P1 amendments +
  the seed import (provenance ledger) + pins + mirror + dispatch + a
  runner-side CC-reachability note + _PLATFORM_PATTERNS extension
  (RB4's cheap half) if context allows.
- **S51:** the harvest bridge per [RB1/2/3/5] + the Workable
  enumeration (RB7) + the SR slug-case curation fix + name-backfill
  extension + apply-URL mining with honest numbers.
- **S52+:** fingerprinting at census scale, Common Crawl one-shots
  (runner-verified), OracleHCM/SuccessFactors/Jobvite plays, the
  coverage-matrix refresh.
