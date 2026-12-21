# DESIGN-S47 — The upstream strategy: systematic home-services capture + DMM breadth

> **Task**: the S47 directives — (a) full audit of the two stress
> pipelines with hard-blocker workarounds (DONE: audit/s47/findings-
> a{1,2,3}*.md); (b) "figure out where is the upstream — form a
> strategy that can systematically tackle this, not random fishing";
> (c) finish full fetches LOCALLY to completion (never blind-schedule);
> (d) then the massive audit waves.
> **Evidence**: the 3 audit reports · the sibling B4 capability matrix
> (s46-b4-aggregator-catchall.md, live-probed 2026-10-23) · B3 non-CSLB
> routes (live-probed 2026-10-24) · DESIGN-S44 (canon) · today's
> transport probes (ziprecruiter OPEN via firecrawl: 591 rows/query;
> glassdoor OPEN: 4,557 rows/query, jl= detail URLs).

---

## §0 Verified state (2026-10-24, the audit round)

| Pipeline | Artifact | State |
|---|---|---|
| DMM family | roles-dmm.json | **4,409 rows** post-restore (was 3,416 — the S47-A2 clobber; 993 lane rows re-admitted from org rev 91c80c2) |
| DMM pending | refetch dmm state | 907 transport-stuck rows of 1,810 (jooble 274 / careerjet 148 / adzuna ~166 / li 118) |
| DMM queries | rolefamilies.py | 20 titles (core 10 + tail 10) — B4 clusters 1–5 only; **clusters 6–12 (53 titles) have zero queries** |
| Industry us | home_services_us.json | 3,964 unique head-lined (raw 33,594 / kept 14,877; seed-carried 57.9% of kept — the careerjet fuse) |
| Industry ba | home_services_ba.json | 231 unique head-lined |
| Dark channels | today's probes | ziprecruiter OPEN (firecrawl) · glassdoor OPEN (firecrawl) · gj/builtin/usajobs-relay funded+rotating (fleet wired today) · careerjet still HK-only for the API |
| Firecrawl fleet | 4 keys | **5,117 credits** (925 + 1,397 + 1,399 + 1,396); INGEST_ENV + vault + 4 lanes wired today |
| Vertical yield | the 18 F9 verticals | 13 of 18 yield ≤2 head rows (pool/appliance = 0) — they live at T0 (craigslist), not aggregators |

## §1 The upstream tier model (the answer to "where is the upstream")

Home-services postings ORIGINATE at three tiers. Aggregators are
**downstream** of all three — fishing them is partial and delayed:

- **T0 — the smallest tier** (sole props, 1–5 staff, word-of-mouth):
  **craigslist gigs/jobs** (enumerable: static HTML, no captcha — B1
  measured NYC hvac 52 / LA 74 / Dallas 40 / Phoenix 55 from the HK
  sandbox) + FB groups (unenumerable by design — a manual weekly pass
  OUTSIDE this pipeline). The F9 verticals with zero aggregator yield
  (pool cleaning, appliance repair, moving, junk removal...) live HERE.
- **T1 — the franchise/regional/staffing tier**: company ATS boards
  (Workday/iCIMS/Greenhouse/SmartRecruiters) + the aggregators that
  ingest them. The aggregator side is covered (now with ziprecruiter +
  glassdoor reopened); the **company-board side is the census project**
  (§4): our 283 watched boards are tech/bank-shaped.
- **T2 — the employer universe itself** (the true upstream, verified
  live by B3): **CSLB 233,427 CLEAR+phone CA licenses / 118,773
  hire-capable** · DCA Box 35 boards / 3.8M license rows (name+address,
  no phones) · DRE 427,313 · LA FBN ArcGIS 277,468 (new-business
  firehose) · Socrata city rolls (LA 632,799 active, NAICS-coded).

**The systematic strategy (not random fishing):** enumerate upstream →
derive coverage → close gaps by tier:
1. Keep the aggregator net (T1-downstream) — reopen channels, widen
   queries, stamp sector evidence (§2, §5).
2. Stand up the **craigslist lane** (T0) — per-city × trade+office
   queries from the box (§3).
3. Build the **census bridge** (T2): the licensed-universe census →
   (a) a coverage DENOMINATOR (what fraction of the local employer
   universe do our 3,964 companies represent?) and (b) an ATS-board
   SEED GENERATOR: census slice → company websites → the existing
   ats_directory/board_probe machinery → board-watch (§4).

## §2 DMM breadth — the B4 port (jsr side of the two-repo plan)

1. **Query widening 10→100** (rolefamilies.py): CORE 10→20 (B4 §3.2b
   cluster heads), TAIL 10→80 (the full 100-title list, 12 clusters —
   the sibling's first-class draft). `classify_dmm` already classifies
   the whole space (DMM_DEMAND_CORE / TOKEN_HEADS / ADJACENT cover all
   12 clusters) — **only the query list changes**, no grammar work.
2. **Monthly --full rotation** — shipped today (the A4 cron).
3. **Geo ladder** (B4 §3.3): `--geo-ladder` — pass location to the
   location-aware fetchers (fetch_adzuna/jooble/careerjet/indeed all
   take the kwarg already; sweep() never passes it) + geoTier row
   stamp + the more-specific-tier merge preference.
4. **adzuna category=pr-advertising-marketing-jobs** for dmm + stamp
   `sectorEvidence=adzuna_category` on every adzuna row (B4 §3.4 —
   measured 5.1× cut for marketing).
5. **Sector-gate family-awareness (the A3 unlock)**: the PM
   tech-evidence doctrine runs cross-family on dmm — 78.7% pending,
   229 dmm rows dropped by PM non-tech denies (Media.Monks class).
   Design: family-scoped sector policy — for dmm, the sector-evidence
   pass should accept MARKETING-STACK evidence (ad platform/martech/
   performance/growth tokens + the ad-agency employer class), while
   the PM families keep the TECH-seed doctrine. Implemented as a
   per-family `sector_policy` in the FAMILIES registry (default pm =
   current behavior, bit-identical, pinned).

## §3 The craigslist lane (T0) — the box-side fetcher

- **New fetcher** `fetch_craigslist(cities × queries)` in
  scripts/role_sweep.py: `https://{city}.craigslist.org/search/jjj?query=...`
  + `/search/ggg` (gigs), static HTML → parse rows (title, in-city,
  posted date from the `datetime` attr, the listing URL; NO post body —
  the derived-data doctrine: metadata + counts, never republished text).
- **Registry shape**: `CRAIGSLIST_CITIES` (~30 metros, B1's list) × the
  home-services trade+office query set; output
  `ingest/data/industry/craigslist_home_services.json` + report
  (per-city×query counts + company-mention ledger).
- **Transport**: RUN FROM THE BOX (IP reputation — the S44/R1 doctrine;
  never GHA), personal-scale pacing (1 rps/city, serial), foreground
  chunks ≤9min + commit between (the sandbox reaping rule).
- **Honest verdicts**: any city that 302s/403s records it (the IP-rep
  class); no captcha bypass (no attempt — if it appears, that city
  pauses).
- **Egress check first**: B1 measured craigslist live from the HK
  sandbox — verify from THIS box before building (1 probe).

## §4 The census bridge (T2) — CSLB-first, measured slice

- **Phase 1 (this session)**: the CSLB master (committed in canon at
  facets/02_job_sourcing/data/local_entities/cslb/) →
  1. **Coverage denominator**: CSLB hire-capable (118,773) × our
     harvest's CA companies → the honest name-join ceiling (~7%
     measured by S44-R2 with the full normalization stack — the join
     is a WEAK instrument; the DENOMINATOR statement is
     "3,964 companies ≈ X% of CA licensed contractors" with the
     caveat that trade-name ↔ person-name licensing caps matching at
     ~60%).
  2. **ATS-board seed generator (the systematic part)**: census slice
     (C-20 HVAC + C-10 plumbing + C-61 limited, × the 10 CA counties
     with the most head-lined roles) → company names → website
     discovery (existing machinery: the repo's company-site probes)
     → ats_directory/board_probe discovery → candidate boards for
     board-watch. Cap Phase 1 at ~200 companies (the MEASURED slice
     that proves the loop end-to-end; the full 118k enumeration is
     canon's local-contractors project, not ours).
- **Phase 2+ (post-review)**: DCA Box (35 boards — the NON-construction
  home-services universe: cosmetology, automotive, alarm firms) + the
  Socrata NAICS-coded city rolls for state-external coverage.

## §5 Transport hardening (the blocker × strategy matrix)

| Blocker | Status today | The workaround (shipped/queued) |
|---|---|---|
| ziprecruiter 403 | **OPEN via firecrawl** (1 credit/query) | fetcher ladder shipped; first full fetch in §7 |
| glassdoor 402 | **OPEN via firecrawl** (jl= URLs) | fetcher ladder shipped; glassdoor rows jd-refetchable via fc_relay |
| gj/builtin/usajobs | funded + fleet-rotating | lane wiring shipped (INGEST_ENV); next runs green |
| careerjet API | HK-only (the fuse: seed rows age out weekly) | the weekly box-leg runbook (§7) + fc_relay probe for detail pages |
| jooble 403 detail pages | terminal-direct | fc_relay leg overrides (shipped: transport-aware semantics) |
| jd-refetch backlog | 923 rows (pm 16 + dmm 907) | fc_relay legs ≈ 923 credits (18% of fleet) — run locally in chunks (§7), lane weekly thereafter |
| jsearch | 200 req/MONTH | verdict recorded (S42); spot-check only |
| FB groups | unenumerable | OUT of pipeline scope (the manual weekly pass — canon's track) |

## §6 Industry engine fixes (the P2 round, rides this design)

1. ×N-locations counts rows not locations (740/3,964 groups) — count
   DISTINCT loc strings per rollup key.
2. Rollup key splits from title-embedded city/salary suffixes — strip
   before keying.
3. `kept None` for 5 wide sources in the report (li actual kept=227,
   invisible) — fix the counters + full head list output.
4. Per-query yield traceability — persist per-source×query raw/kept
   in the artifact (today only booleans survive).
5. Industry consults jd_cache (908 JDs idle for industry rows).
6. dice freshness cap (177d rows observed).
7. adzuna category stamp (never filter — the 1.8× cut amputates
   admin-classified office rows).

## §7 The full-fetch plan (LOCAL, to completion — the directive)

All runs from THIS box in foreground chunks (≤9 min, commit between);
nothing is blind-scheduled:

1. **DMM widened sweep** (after §2 review+impl): HK box — careerjet
   full + the widened queries on adzuna/jooble/indeed/dice/findwork +
   ziprecruiter/glassdoor (firecrawl) + gj/builtin (fleet).
2. **Industry us + ba re-runs** with the reopened channels
   (ziprecruiter/glassdoor live; gj/builtin/usajobs on the lane).
3. **Craigslist first pass** (after §3): ~30 metros × trade+office
   queries — the T0 census.
4. **jd-refetch fc_relay legs**: pm (16) + dmm (907) in chunks of
   ~150/leg; budget 923 credits; every artifact (cache + state +
   report twins) committed per chunk.
5. **Verification**: every artifact re-read from disk; envelope ==
   bundle rows; report counters sum; metadata field-completeness
   check (§8) before close.

## §8 Metadata completeness (the "nothing is lost" doctrine)

Per-row required fields on every new artifact: title, company, loc,
url (or the honest no-url rid), posted (or the dateless marker),
source, query, geo/geoTier, level tag, source verdict, fetched_at.
Per-run required: the per-source verdict ledger, gate counters that
SUM to raw, per-query yield, and the evidence dump (page-1 markdown
per firecrawl source — the _evidence_dump precedent). Any row that
loses a field the source carried = a defect.

---

*S47 design · 2026-10-24 · audit round: a1/a2/a3 findings folded ·
sibling evidence: B4 (s46-b4-aggregator-catchall), B3, DESIGN-S44,
s43-b1 channels census.*

---

# v2 — the S47-R1 review amendments (2026-10-24, findings-r1.md)

**Verdicts**: §1 SHIP · §6 SHIP · §3/§7/§8 AMEND · §0/§2/§4/§5 REWORK.
2×P0 + 8×P1 + 7×P2 + 4×P3 folded. F1 (the restore claim) REFUTED by
re-verification: archive + org GitHub both carry the 4,409-row restored
bundle (the reviewer read a stale pre-mirror clone at /home/z/org/repo;
org remote verified at 4,409 + restored_union marker).

- **F3 (P0)** glassdoor fetched ONE query while reporting ok:firecrawl
  (the `probed` flag) → FIXED: per-query loop, no probe short-circuit.
- **F2 (P1)** glassdoor rows unselectable in jd_refetch (the superset
  set missed its own fc_relay class) → FIXED: `_ok` includes fc_relay.
- **F4 (P1)** 25 of the 100 B4 titles route `other` → the grammar pass
  IS in scope: DMM_TOKEN_HEADS += spelled-out `ad operations`;
  DEMAND_CORE += head/vp-of-growth, user-acquisition; ADJACENT +=
  content manager/writer, creative strategist, ad creative, email
  campaign, crm manager, retention specialist, marketing automation,
  martech, marketing analytics, marketing data analyst, affiliate
  manager, social media analyst, organic search manager — pinned by
  extending the DMM_CASES block.
- **F4b** hygiene BEFORE widening: A5 the wwr lock alias (`"wwr"` vs
  the roster name `wwr_rss` — the lock never fired); A6 findwork
  `queries[0]`-only (19/20 new core queries would never hit the
  full-JD source); A7 `--gj-only` probes PM core under any family.
- **F6 (P1)** the shipped monthly cron was a blind schedule: restructure
  to WEEKLY tail buckets (a `--query-window N/M` rotation on the Wed
  run; 20 tail queries/week) + timeout 60→90 + li ladder capped in
  full mode. Adzuna/day re-arithmeticed: Wed = dmm 40q ≈ 100 req + pm
  14q ≈ 35 req ≪ 250/day; NO single 100-query run ever fires.
- **F7 (P1)** the geo ladder is priced for GEN in B4 §3.9 — dmm stays
  **T3-only** (US-wide) this session; T2 CA-state is a post-review
  opt-in with its own budget line. Merge semantics: the geoTier
  preference must be an explicit rank override inside the merge block
  (not "a preference line"); deferred with the ladder.
- **F13/F14 (P2)** dmm sector policy = **TAG-MODE**: sector evidence is
  stamped as metadata (ranked adzuna_category > marketing-stack tokens
  > agency-employer), the pending/bucket actions are DISABLED for dmm
  (sectorReason=no_sector_evidence never mints dmm refetch targets);
  pm bit-identical. The category is persisted as its OWN row field
  (`adzuna_category`) — stamp, never filter (both families + industry).
- **F17 (P1)** ziprecruiter/glassdoor defs sit AFTER the `if __name__`
  guard → move above + register in the family roster (attempt-and-
  record, the F9 honest-0 doctrine) — only then does §7.1 hold.
- **F5 (P1)** the fc_relay backlog is **~2,812 rows** (pm 1,291 +
  dmm 1,521 replayed live — "923" was the stale state file): probe-
  first (5 careerjet jobviewtrack + 5 jooble detail URLs), legs of
  ~65 rows ≈ 8 min; the full drain is a WEEKLY lane slot (F16 wire),
  not one sitting. Budget: 2,812 ≈ 55% of fleet → the local wave this
  session runs the probe + the priority classes only (jooble-403 +
  careerjet-hk first); the rest drains at ≤300 credits/week.
- **F8-F11 (P1/P2)** census bridge re-scoped: the numerator is
  **≈317 CA-loc'd companies** (3,028 distinct US-wide; the 3,964 is
  company×title ROLES); trade codes **C-20 HVAC + C-36 Plumbing +
  D-\* limited** (C-10 is ELECTRICAL); the name→domain step DOES NOT
  EXIST in-repo → Phase 1 = denominator + the vendored 200-company
  slice (jsr-side artifact, canon-cited, ≤60d freshness rule) + a
  manual/LLM-assisted domain curation; automation deferred.
- **F12 (P2)** restated: 4-5 of the 18 verticals are at/near zero at
  head (pool/appliance/junk/moving) — the T0 conclusion stands.
- **F15 (P2)** craigslist: canonical `www.craigslist.org/search/area/
  {city}?cat=jjj` (the per-subdomain form 301s); rows are DATELESS
  (no datetime attr) — no per-post detail fetches to recover dates;
  1-fetch/3s pacing; jjj first (probe ggg before doubling); company =
  title-text extraction; no RSS (measured blocked).
- **F16 (P2)** jd-refetch.yml: `transport` dispatch input + a WEEKLY
  fc_relay slot (Sat), same per-family retrigger predicate.
- **F19** §6.1 keeps `n_locations` (pin updated to distinct-count) +
  adds `n_rows`; §6.2 is a labeled metric re-derivation.
- **F20** §6.4 (query-per-row + per-source×query counters) lands BEFORE
  §7.5's completeness gate; §8's "source-carried" scope = doctrine-
  allowed (no post bodies — craigslist title/URL/dateless only).
