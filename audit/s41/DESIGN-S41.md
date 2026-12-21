# DESIGN-S41 — the JD-refetch lane + the family/industry sweep generalization

> S41 directives: (a) "make sure you close all the current planned actions
> incl. refetch" — the JD-refetch is S41 #1; (b) two stress-test strategies
> (digital-marketing role family; home-services/construction × Bay Area
> industry sweep) — "standardized and not one-off used to extend the
> current pipeline, tooling and SOP".
>
> Status: v1 (pre-review). Reviewer: read this + the measured sections
> and attack the design.

## Part 1 — the JD-refetch lane (closes the pending queue's evidence gap)

### 1.1 The measured problem (2026-10-21, the 4,513-row live bundle)

917 pending rows (721 no_sector_evidence + 185 bank_review + 11
payer_review). By source:

| source | rows | descLen med | transport note |
|---|---|---|---|
| careerjet | 302 | **0** | API 403 on Azure (permanent); HK egress OK; firecrawl relay dead until the Oct-24 credit renewal |
| adzuna | 249 | 500 | search API caps desc ~500ch; row URL = adzuna redirect to the employer/ATS page |
| jooble | 214 | 297 | API desc is a snippet; URL = jooble redirect to employer page |
| indeed | 70 | 4000 | 27 rows <50ch; jobspy re-query or URL fetch |
| dice | 32 | 500 | flight-JSON desc cap; URL = dice detail page |
| talent | 10 | 210 | public page fetch |
| wellfound | 8 | **1** | fetch failure — page is JS-heavy |
| himalayas | 8 | **0** | public API desc empty on some rows |
| li | 5 | **0** | guest cards are title-only (no desc exists) |
| board | 4 | **0** | Workday CXS short_desc only — full JD exists via the posting API (the board-watch detail enricher pattern) |
| findwork/gj/jobicy/yc | 15 | 500-4000 | marker-less rows; refetch adds little |

descLen buckets: 0ch ×359, 1-49 ×9, 200-499 ×225, 500+ ×324.

Directly attackable from GHA/Azure (direct URL fetch): adzuna 249 +
jooble 214 + dice 32 + indeed 27 + talent 10 + himalayas 8 + misc ≈
**552**. careerjet 302 needs a second transport leg (HK sandbox local
run, or firecrawl relay after Oct-24). Total addressable ≈ 854/917.

### 1.2 Architecture: transport-agnostic cache + sweep-side consult

```
jd_refetch.py (lane or local leg)
  reads:  ingest/data/ui/roles-pm.json (the live bundle)
  select: pending rows ∧ descLen < 300 (default; --all-pending for the rest)
  fetch:  row.url via per-source transport, polite UA, 12s timeout,
          1 retry, anti-bot tolerant (failure = note, never crash — D3)
  writes: ingest/data/roles/jd_cache.jsonl  (append-or-update by rid:
          {rid, url, desc, desc_len, transport, fetched_at, status})
          ALSO a .report.md counter block per source×status.

role_sweep.py (grading consult hook — the key leverage)
  in _normalize/grading: if rid ∈ jd_cache and cached desc_len > row
  desc_len → the row's desc = cached desc (pre-grading). The daily
  sweep's seed-envelope re-gate re-runs the archive's pending rows
  through the family gate + sector verdicts — with cached full JDs the
  pending rows grade on real markers and FLIP OUT of pending without
  any bundle-surgery script. The cache is the ONLY write surface; the
  bundle regenerates naturally at the next daily sweep.
```

Why this shape (vs an offline bundle regrade like s40_regrade):
- RMW regrade scripts are event-boundary surgery (S40 F4 class); the
  cache + daily re-gate closes rows CONTINUOUSLY with zero bespoke
  merge semantics. The bundle stays single-writer (the sweep).
- Transport-agnostic: ANY leg (GHA lane, HK local, post-Oct-24 firecrawl
  leg) fills the same committed cache; the consumer doesn't care who
  fetched.

### 1.3 The lane (jd-refetch.yml)

- `workflow_dispatch` + daily cron 14:15Z (odd-minute; after the 12:00
  sweep's envelope lands, before the 22:17 csv-export evening slot).
- Legs: time-budgeted 8min fetch budget per leg (the DRAIN_BUDGET
  pattern), N-row cap 400/leg, consecutive-failure cutoff 8 sources,
  self-retrigger while backlog > 0 via GITHUB_TOKEN dispatch, capped
  6 legs/day (date-keyed counter — the board-watch budget-guard class).
- Target discovery at leg start (re-reads the bundle) → self-healing if
  the daily sweep changed the pending set between legs.
- Checkpoint: jd_cache.jsonl + report + counters committed race-proof
  (the /tmp-preserve + 3× reset-hard pattern — SKILL §A3.5).
- S35 triple rule (3rd recurrence pinned): the cache path rides the
  EXISTING roles/ mirror handler (verify: the handler copies the
  quartet by name — jd_cache must be added to the handler's file list
  IN THIS SAME CHANGE) + the lane's rescue globs + git-add pathspecs.
- Concurrency group `jd-refetch` (serialize legs, never overlap).

### 1.4 Transports (per-source, evidence-first — probe before trust)

| source | transport | expected on Azure | fallback |
|---|---|---|---|
| adzuna | follow row.url redirect (the /redirect?u= chain lands on employer/ATS page), strip HTML | mixed (ATS anti-bot varies) | re-query API w/ exact title+company, take longest desc |
| jooble | same redirect-follow | mixed | none (snippet is what it is) |
| dice | URL fetch (dice detail pages are public JSON-driven) | likely OK | none |
| indeed | URL fetch; else jobspy re-scrape by URL match | often 403 (Cloudflare) | jobspy |
| careerjet | URL fetch | 403 (documented) | firecrawl relay after Oct-24; HK local leg SOP |
| talent/himalayas | URL fetch (public boards) | likely OK | — |
| wellfound/li | SKIP (JS-heavy; li has no desc to fetch) | n/a | record as unreachable class |
| board | Workday posting API detail (reuse board-watch enricher) | likely OK | — |

Anti-bot posture: per-domain fetch caps (3 concurrent), 1.5-2s jitter,
real-browser UA + sec-ch-ua headers, never retry a 403 twice (record +
move on — the "403 is an answer, not a retry signal" rule). HTML→text
strip (the existing _clean_digest/strip class), absolute cap 12,000
chars/JD.

### 1.5 Grading-correctness invariants (what the reviewer must check)

1. Cache consult must be **rid-keyed** (the bundle id = ukey: rid is
   stable across sweeps for same url-identity rows; NEW postings get new
   rids and fetch fresh anyway).
2. Cache wins ONLY when strictly longer (`cached_len > row_len`) — a
   bad/truncated fetch must never REPLACE a good existing desc.
3. The cache is append/update-only — no deletion (a stale cached JD for
   a re-posted url is acceptable: the JD content is position-evidence,
   and url-identity merge keeps the rid stable).
4. desc merge happens BEFORE family gate re-run: a full JD never changes
   family (title-keyed) but DOES change sector verdicts (desc-informed
   N3B/N6B tiers) — intended.
5. bank_review rows: the full JD feeds BANK_TECH_DESC_TOKENS (specific
   tier only — never generic tokens; the BNY culture-blurb trap).
6. Counter deltas: the sweep must count `jd_cache_hits` (new counter)
   so envelope diffs show the flip attribution.

## Part 2 — Strategy 1: the DMM role family (digital-marketing demand side)

### 2.1 The user cut

"by job role: digital / online marketing, for running online ads
campaigns, digital marketing, ads performance, etc. on the ads demand
side. any roles junior or senior, any sector."

Family = the ads DEMAND side: people who BUY/RUN/MEASURE online ads
and digital marketing programs (agencies, in-house, any sector).
NOT: supply-side adtech platform engineering ("ads infrastructure
engineer"), NOT organic-only roles (SEO manager, content marketing,
social media manager = adjacent bucket, kept in the envelope like PM's
adjacent rows).

### 2.2 Family grammar (rolefamilies.py FAMILY registry)

```
FAMILIES = {
  "pm":  {queries: PM_QUERY_CORE/TAIL, gate: classify_family,
          seniority: pm_seniority, slug: "pm", ...},
  "dmm": {queries: DMM_QUERY_CORE/TAIL, gate: classify_dmm,
          seniority: pm_seniority (tier logic is role-agnostic;
          the lead/product pins are inert on DMM titles — accept),
          slug: "dmm"},
}
```

DMM_QUERY_CORE (demand-side heads, junior→senior):
"performance marketing manager", "digital marketing manager",
"paid search manager", "paid social manager", "paid media manager",
"growth marketing manager", "search engine marketing manager",
"sem manager"? — quote-phrase quality varies per source (the S38
careerjet quoted-phrase lesson) — final set = 10-12 core.

DMM_QUERY_TAIL: "ppc specialist", "ppc manager", "media buyer",
"programmatic trader", "programmatic buyer", "ad ops manager",
"adops specialist", "search marketing specialist", "digital marketing
specialist", "growth marketing lead", "digital marketing director",
"performance marketing director", "head of digital marketing",
" vp digital marketing", "performance marketing analyst".

classify_dmm: title-head regexes in precedence order —
  1. SUPPLY-SIDE deny: adtech/ads-infrastructure/ads-platform
     engineer|developer roles → "other".
  2. DEMAND-CORE: [performance|paid|digital|online|growth] +
     [search|social|media|marketing] + role-head (manager|specialist|
     analyst|director|coordinator|strategist|lead|head|associate|
     executive|buyer|trader|planner) → "dmm".
  3. TOKEN heads: PPC|SEM|ad ops|adops|media buy|programmatic (buyer|
     trader|analyst|manager) + role-head → "dmm".
  4. ADJACENT closed set: SEO manager/specialist, content marketing
     manager, social media manager, email marketing manager,
     marketing manager (generic w/o digital/paid/performance token),
     brand manager → "adjacent".
  5. else "other".
Pins battery: ~40 adversarial titles (the PM grammar's proven style:
"Staff Software Engineer, Ads Infrastructure" → other; "Senior
Manager, Performance Marketing" → dmm; "SEO Content Strategist" →
adjacent; "Marketing" bare → other; "Digital Marketing Coordinator"
→ dmm; "VP of Marketing" (no digital token) → adjacent...).

### 2.3 role_sweep.py parameterization (the standardized engine)

- `--family dmm` selects the FAMILY spec → queries, gate, seniority,
  seed-envelope path (`ui/roles-dmm.json`), quartet prefix
  (`dmm_*`), UI bundle path, drift ledger key. Default `pm` = every
  current behavior bit-identical (the PM lanes must not drift).
- The gate signature is uniform: `gate(title, query_is_family)` —
  dmm's gate takes the same shape (query-provenance bare-form rule:
  "media buyer" head-segment only).
- Envelope/quartet: `ingest/data/roles/dmm_{envelope.json,inventory.
  csv,dropped.csv,coverage.json}`; UI `ui/roles-dmm.json`.
- seed-envelope: first run has no prior envelope → `--seed-envelope`
  optional (absent file = skip, recorded in envelope sources).
- Sector machinery (roster/agency/bank/payer verdicts, company seeds)
  is company-keyed → shared as-is. The DMM corpus will be mostly
  NONTECH/UNKNOWN companies initially — expected; the seed corpus
  grows via future triage waves if the stress test graduates.
- New lane role-sweep-dmm.yml: weekly Wed 13:00Z (after the PM sweep's
  12:00 slot; concurrency separate so they can overlap runners) +
  dispatch. Cron can go daily later if the corpus proves valuable.
- The MIRROR: the roles back-sync handler currently hardcodes pm_*
  quartet names → generalize to per-family globs IN THIS SAME CHANGE
  (S35 rule — 3rd recurrence lesson).

### 2.4 The stress-test value (what we measure)

1. Does the family parameterization hold without PM-specific leakage?
   (pins: run role_sweep --family dmm on a fixture corpus; assert zero
   pm_* paths written; assert the envelope carries the dmm queries.)
2. Source yield per family (the aggregator density question: are
   demand-side roles visible on the same 20 sources, or is this family
   LinkedIn/agency-board-shaped?)
3. Sector-grade distribution on a NON-tech-native corpus (the PM
   corpus is tech-heavy; DMM is cross-sector — exercises NONTECH
   machinery at scale).

## Part 3 — Strategy 2: the industry×region sweep (home services / construction × SF Bay Area)

### 3.1 The user cut

"by company / industry + region (SF bay area again): local home
services / construction related, any roles that doesn't require license
(not a licensed contractor / professional, but corp / office jobs all
okay), local or remote, anything that is not pure labor but can help
access the business, likely lower end pay but okay, SMB fine or bigger.
be exhaustive... try exhaustively all the sources as they may not all
be on linkedin... indeed.com etc. likely will have them but not easy
to scrape."

### 3.2 The engine (industry_sweep.py — second standardized engine)

Reuses: role_sweep fetchers (all 17, via import — the adhoc-proven
pattern) + the adhoc region classifier (extracted to a shared module)
+ the same checkpoint/mirror SOP. Adds the geo dimension:

- **fetcher location param**: `fetch_adzuna(queries, location=None)` —
  None = today's US-wide behavior (PM lanes untouched, pinned). With
  location: adzuna `where=`+`distance=`, jooble `location`, careerjet
  `location`, jobspy-indeed `location`, dice (dice is tech-shaped,
  keep US-wide), gj query-suffix (" near San Francisco"). Keyless
  whole-index fetchers (muse/talent/himalayas/wwr/findwork/yc/
  wellfound/hn) stay US/remote-wide + client-side region filter.
- **INDUSTRIES registry** (data, not code — new industries = new
  entry): `home_services_ba` = {queries: role×industry matrix, region:
  bay_area, level gates, affirm gates}.
- **Queries (v1, 30)**: role-first with industry qualifier (relevance
  beats exhaustiveness-per-query on capped APIs):
  office/admin: "construction office manager", "construction
  administrative assistant", "construction dispatcher", "plumbing
  office", "construction receptionist";
  sales/CS: "home services sales", "remodeling sales representative",
  "construction sales", "plumbing customer service", "construction
  customer service representative", "hvac sales";
  ops: "construction project coordinator", "construction estimator",
  "construction assistant project manager", "remodeling project
  coordinator", "landscaping account manager", "construction
  scheduler", "construction purchasing";
  marketing/GA: "construction marketing coordinator", "home services
  marketing", "construction bookkeeper", "construction accounting",
  "home services operations manager";
  broad: "home services jobs", "construction company office", "bay
  area construction careers", "home improvement jobs".
- **Location strategy**: 2-pivot probing — primary
  "San Francisco Bay Area, CA"; secondary per-city split (San
  Francisco/Oakland/San Jose) only if the primary starves (recorded
  as evidence in the report, decided by the NEXT run's operator —
  v1 ships primary-only).
- **Post-fetch gates** (client-side, evidence-tagged):
  1. region gate: `region_tag` (CA-context-gated bay_area ∨ remote) —
     the adhoc classifier extracted to `ingest/jobsearch/geo_levels.py`
     (shared by adhoc + industry_sweep — NO copies; adhoc's pins stay
     green by import).
  2. industry-affirm gate: company ∨ title ∨ desc-500ch must hit an
     industry token (construction|remodel|plumb|electrical|hvac|
     heating|roof|landscap|pest|floor|paint|window|door|solar|home
     improvement|restoration|handyman|property management|building
     trades|contractor...) — else the row is a query-noise leak
     ("office manager at a tech company" surfaced by "construction
     office manager" substring matches) → bucket
     industry_no_affirm (counted, not kept).
  3. level gate (the license/labor cut — title+desc evidence):
     licensed_professional (electrician, plumber, hvac
     tech/mechanic, journeyman, licensed contractor, architect,
     professional engineer, land surveyor, locksmith, pest control
     applicator, operator licenses) → EXCLUDED;
     pure_labor (laborer, helper, apprentice, installer, crew,
     framer, carpenter, drywall, painter-hand, mover, driver,
     warehouse associate, demo, concrete finisher, tile setter,
     roofer, welder, equipment operator, cleaner) → EXCLUDED;
     field_mgmt (superintendent, foreman, field engineer) → kept,
     tagged (business-access but field);
     corp_office (coordinator, dispatcher, estimator, sales, cs,
     office manager, admin, bookkeeper, accountant, HR, marketing,
     purchaser, scheduler, assistant PM, PM, ops manager, GM,
     branch manager, region manager, bid, contracts) → kept,
     HEAD-LINED;
     retail_service (cashier, retail associate) → excluded.
  4. Outputs: `ingest/data/industry/<slug>.json` + report.md
     (head-lines corp_office ∧ (bay_area ∨ remote), field_mgmt
     secondary, all excluded buckets counted with the rule that
     caught them — the sweep is a measuring instrument, every drop
     is labeled).
- **The lane** (industry-sweep.yml): workflow_dispatch
  `?industry=home_services_ba` + weekly Fri 14:15Z cron; S35: the
  mirror handler for `ingest/data/industry/` IN THIS SAME CHANGE
  (the adhoc lesson — 3rd recurrence was minutes-fatal).

### 3.3 The stress-test value

1. Do the source adapters hold on a NON-tech SMB corpus? (hypothesis:
   indeed/adzuna/jooble carry it; muse/talent/yc/hn ≈ 0 — measured
   either way.)
2. Does the geo dimension work per-source (the location params are
   per-API dialects — each needs its own pin)?
3. Does the license/labor/corp taxonomy survive adversarial titles
   ("Apprentice Electrician" → licensed/labor-excluded;
   "Electrical Estimator" → corp_office despite the electrical token;
   "Construction Superintendent" → field_mgmt)?
4. The exhaustion question: aggregator coverage vs the SMB reality —
   the report records per-source yield so the "not on LinkedIn"
   hypothesis becomes data.

## Part 4 — execution order + risk ledger

1. jd-refetch (cache consult hook + lane + mirror handler) — the
   close-out item; highest value (854 rows).
2. family parameterization + DMM grammar + pins + lane — Strategy 1.
3. geo_levels extraction + industry registry + industry_sweep + lane —
   Strategy 2.
4. Small closures as context allows: companyKey merge normalization,
   USAJOBS query variants.

Risks: (a) the cache-consult hook touches the production grading path
— guarded by pins + the daily sweep's own drift audit; (b) family
parameterization risks PM drift — pinned by identity tests; (c)
adzuna/jooble redirect-follow may hit anti-bot walls — evidence-first
probes, per-source degradation recorded, never crash; (d) GHA
schedule backlog (observed 4-5h today) — lanes are independent, no
cross-lane serialization, the queue drains.

---

## v2 — the review round (S41-R1, 17 findings, all folded)

**AMEND-applied (P0/P1):**
- **F7**: PM sweep checkpoint PATHS → FILE-LEVEL (pm_inventory.csv,
  pm_dropped.csv, pm_envelope.json, pm_coverage.json only). The
  12:05Z-snapshot → 17:10Z-restore dir-copy deleted any concurrent
  jd_cache push daily. New lanes are file-level from day one.
- **F6**: jd_cache mirror back-sync = UNCONDITIONAL + UNION-MERGE by
  key (the ats_seed verdict-merge precedent) — NOT a slot in the
  gated quartet tuple (the pm_envelope gate skips → forward rsync
  --delete wipes the org cache).
- **F2**: cache key = (source, url) — 89% of default targets carry
  row-hash ids with the mutable posted basis; zero targets lack url.
  Bundle id stored as alias only.
- **F3**: store-time quality gates (BUILD an HTML→text stripper —
  none exists; _clean_digest is SERP-signature-only) + consult-time
  token-overlap sanity vs the API snippet + description_source tag.
- **F4**: selection = per-source fullness bar (adzuna/dice/jooble/
  talent: ALL pending — the 500ch cap is the gap, not <300) → v1
  target ≈ 552 Azure-addressable + 302 careerjet (HK/post-Oct-24 leg).
- **F5**: selection transport-allowlist (careerjet× from Azure,
  wellfound/li/board-employer rows out) + "jobleads" →
  BOARD_EMPLOYER_SEED (43 un-flagged rows). li/board/wellfound =
  selection-time exclusions, recorded per-leg.
- **F1**: re-gate covers DATED rows only; jooble 214 dateless rows
  ride fresh re-crawl — pending_attrition counter added; seed union
  admits dateless pending rows WITH a jd_cache hit.
- **F9**: the 7 PM-hardcoded fetchers (talent/muse/wwr/yc/hn/
  himalayas endpoints, project_l0 prefilter, findwork queries[0])
  declared `locked_endpoint` in the envelope per family — honest
  "0 rows" measurement instead of silent misconfiguration;
  drift_alert labels glob roles:*; title_core pm-expansion is
  family-scoped (no cross-family merge-key contamination).
- **F10**: DMM grammar v2 — REDIRECT-style deny layer (ad-sales,
  EA/admin, supply-side) AHEAD of demand-core; spelled
  search-engine-marketing + sem tokens; vp/president/heads of
  heads; ad[- ]ops variants; media-buyer digital qualifier; brand
  mgr dropped (G1 already hard-drops); no leading-space query.
- **F11**: level taxonomy adds `unclassified` default; token guards
  (crew scheduler/dispatcher, driver recruiter, installation
  coordinator are corp); licensed forms qualified (HVAC Project
  Manager ≠ licensed); retail widened (store #).
- **F12**: affirm gate boundary-matches door/window/paint;
  "contractor" only as qualified phrases (general|licensed|building
  contractor); desc-affirm needs qualified phrases; company∨title
  affirm is primary.
- **F13**: region_tag gains the VDC deny (Virtual Design and
  Construction ≠ remote) + 10 missing BA cities (San Leandro, San
  Carlos, Belmont, San Bruno, Brisbane, E Palo Alto, Oakley,
  American Canyon, Windsor, Healdsburg); pins written AT EXTRACTION
  (none exist today — verified).
- **F15**: mirror quartet gate = PER-FAMILY (dmm_envelope ran_at
  gates only the dmm tuple); ui handler generalized (roles-dmm.json
  back-synced + excluded from --delete).
- **F16**: archive .gitignore + `!ingest/data/industry/` (matched
  ingest/data/* — the industry lane's checkpoint breaks on run 1).

**Note-only (P2, folded):** F8 (single budget knob binds; adzuna URL
reality = details page then hop; himalayas double-prefix URL fix at
fetch time; board-4 = 3× Lever JSON + 1× Workday; jdblind 19 rows =
OUT of v1 scope, recorded), F14 (adzuna where= probe; expected-zero
sources pre-declared), F17 (per-family drift baseline keys; absent
seed = ok:skipped), placement = the :1615 all_rows loop top.
