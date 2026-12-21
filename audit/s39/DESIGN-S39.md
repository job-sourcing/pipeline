# DESIGN-S39 — the double-the-corpus round (usgate P0 + sector-triage seeds)

> Status: v1 (pre-review). Parent: DESIGN-S38 v2 (the exhaustive-completion
> round). Evidence: `audit/s39/` (usgate-bug-measurement.txt, triage-*.md,
> probe-relay.md, triage-pending-companies.csv + slices).

## 0. Why this round exists

The user directive: "continue to push towards exhaustive completion for both
tracks, then any next steps / remaining gaps that make sense to tackle."

**Track A (collection)**: S38 closed at 2,937 rows / 17 sources but with two
unexplained symptoms: careerjet dead on every Azure lane run, and the startup
layer yielding 9 rows from 450 raw. **Both symptoms trace to ONE P0 bug**
(audit/s39/usgate-bug-measurement.txt): `_US_STATE_TOKENS` stores UPPERCASE
tokens while the membership test does `t.lower()` — **the state-code check has
never matched since S36**. Every "City, ST" loc from every client-side source
(jooble/careerjet/findwork/yc/wellfound/hn/talent/gj) was misdropped as
non-US. Measured recoverable: **~2,588 pm-family rows/sweep** (careerjet
1,905 + jooble 666 + startup layer 14 + others 103). The corpus should roughly
double to ~5,000-5,500 rows post-fix.

**Track B (filtering)**: the S38 wave-2 classes never folded (N3-N8) and the
1,999-row sector-pending queue (68% of the corpus) was never triaged. The
S39 triage wave (5 sub-agents on the actual rows, audit/s39/triage-*.md)
adjudicated: banks 253 rows (194 tech-TP / 27 business-FP / 32 review),
big-tech 624 rows (TECH_SEED 196 keys), midtail 422 rows (85.5% resolvable),
payers/industrial 103 rows. The fold architecture follows from their
measured specs.

## 1. Track A amendments

### A1. The usgate fix (P0)

Fix `_classify_loc`:
- (a) case fix: `US_STATE_TOKENS = {t.lower() for t in _US_STATE_TOKENS}` —
  compare lowercase-to-lowercase.
- (b) bare-city allowlist: top US cities + tech-hub multi-word forms
  ("san francisco", "new york", "salt lake city", "kansas city", "st louis",
  "washington dc", "bay area", "silicon valley"...) matched as substring or
  2-gram on the normalized loc; single-token cities only with len>2
  ("nyc" yes, "la"/"sf" no — foreign-collision guard). Risk accepted:
  ~40 ambiguous-name cities (Washington, Boston, Denver...) — all US-dominant
  in job-loc practice, and the sources in question are US-scoped engines
  whose leaks measured 1-2/30 (S38 F21); the city list merely stops the
  US-side bleeding. Non-US leak risk unchanged: "London, England", "Toronto",
  "Berlin" still non_us (verified in the measurement).
- (c) The ambiguous "" loc stays ambiguous (kept) — unchanged doctrine.
- Tests: the 17-case table from the measurement script (us/non_us/remote
  each way) + a pin that the OLD behavior would have dropped "New York, NY"
  (regression guard).

### A2. USAJOBS transport: the firecrawl relay + host fix

Probe (audit/s39/probe-relay.md): `api.usajobs.gov` returns IIS "Invalid
Hostname" 400 through firecrawl; **`data.usajobs.gov/api/search` works** with
firecrawl's `headers` option forwarding `User-Agent` + `Authorization-Key`
(the key was valid all along — only the egress was blocked). JSON returns in
`data.markdown` markdown-escaped; `re.sub(r"\\(.)", r"\1", md)` → parse.
- `fetch_usajobs`: switch host to `data.usajobs.gov`, route through firecrawl
  POST /v2/scrape (with headers) when direct urllib 403s (HK egress);
  the Azure lane tries direct first, falls back to firecrawl. 4 queries ×
  3 pages × 50.
- Cost: ~12 firecrawl credits/run. Cap: queries[:4] as today.

### A3. BuiltIn fetcher (new, firecrawl relay)

Probe: CF passes via firecrawl on `builtin.com/jobs?search=product%20manager`
(25 cards/page, `&page=N`); card markdown links carry title/company/slug/id.
Path URLs SSR a generic feed — use ONLY the `?search=` form. New fetcher
`fetch_builtin`: 3 queries × 4 pages (politeness; ~300 raw). Loc extraction
from the card lines. CF-walled from HK direct — firecrawl-only transport.

### A4. Himalayas fetcher (new, direct JSON)

Probe: `himalayas.app/jobs/api?limit=20&cursor=<nextCursor>` — open
keyless JSON firehose, full-JD rows, no server-side search (filter
client-side over paginated pulls; ~122.7K jobs total — cap at 30 pages × 20
= 600 recent, filter PM-family client-side, politeness-capped like the
trio). New fetcher `fetch_himalayas`, layer l2.

### A5. Careerjet: the seed-envelope union (transport doctrine)

Careerjet works from HK (2,623 raw/2,322 pm-family; the biggest single
engine post-usgate-fix) but 403s on Azure (lane IP not allowlisted — owner
action in the Careerjet publisher portal, documented). Firecrawl relay
measured BROKEN (browser transport, ERR_BLOCKED_BY_CLIENT).
**Union doctrine**: local sweep runs carry careerjet; the GHA lane runs
everything else; production = the union. Implementation: `--seed-envelope
<path>` CLI flag — rows from a prior envelope re-enter the sweep as input
rows (source/layer/query preserved, rid preserved for rid-dedup), pass
through the same gates, and merge by the existing rules (exact + cross-layer
core±1d + dateless-donor). The lane's dispatch command seeds the archive's
latest local envelope; the local run seeds the lane's latest envelope (the
mirror reconciles which file is newest by ran_at — existing newest-wins
logic). No new merge semantics; the envelope's own rows are just inputs.
Ledger stays cumulative.

### A6. Small fetcher fixes

- wellfound: drop rows with empty titles early (they inflate raw counts,
  75/80 rows; keep the PM-titled ones).
- dice: HTML-unescape title/company/loc (`Procter &amp; Gamble` →
  `procter & gamble` — also fixes the company_seed_key escape class T2a
  found: the P&G row escapes its own deny seed through the entity form).
- adzuna: single key pair only (the HANDOFF's "×2" was app_id+key, not two
  keys). Quota wall accepted + documented; the 45d window re-harvests next
  run (the S36 doctrine).

## 2. Track B amendments

### B1. Sector evidence grades (the doctrine amendment)

New grades on `sector_evidence` (the D-S36-1 curated exception, per T3 §5):
- `'roster'` — company ∈ TECH_SEED (allowlist): company membership IS tech
  evidence for the curated 200ish keys (each entry: confidence + rationale
  recorded in the seed source-of-truth file; size pinned; spot-check pins
  nvidia→roster, mcdonald-s→pending).
- `'agency'` — staffing-flagged rows (is_staffing_company): the employer is
  a reposting agency; role is real, attribution broken (the ~96% bucket-a
  doctrine; never a drop).
- Ranking (rescue-first, T1's measured ordering): division > jd > roster >
  agency > pending. Reason strings: `roster:tech_seed`, `agency:repost`.
- Coverage pins: roster ≤ 35% of kept rows (the honesty cap); pending count
  drops from 1,999 to ~600 expected (banks 66 + mixed business-side 61 +
  unknown mid-tail + board rows are structurally pending).

### B2. The seed files (source of truth)

`ingest/jobsearch/company_seeds.py` (new module, imported by rolefamilies):
- `TECH_SEED: set[str]` — companyKeys (exact-key). T3's 196 + T1 tech table
  (~33) + T2a's 7 (CACI/HII/Leidos/Warby — T2a's JD-verified tech-lean
  WINS over T3's provisional nontech listing) + T2b's 28 (all already in
  T3 — union).
- `NONTECH_SEED: set[str]` — deny keys: the T2a industrial 7 (SBD ×2
  variants, Uline, Kohler, HNI, Terumo, SHD, P&G) + T2b's 4 (gartner,
  blue-origin, danaher, coca-cola) + T3's (mcdonald-s stays DENY+rescue
  per T2a, fanatics, circle-k, stanley-black-decker, J&J...) — routed to
  the existing G3 bucket path (recoverable, never silent).
- `DIVISION_ALLOWLIST: dict[str, list[str]]` — extensions from T1 (36
  mixed-company entries), T2a (22), T2b (17), Amazon (T3's split: the
  matcher haystack extends to company+title — T3's measured requirement).
- Each list ships with provenance comments (which triage file, which rows).

### B3. The bank rule (N3B, company-gated, rescue-first)

Per T1's calibration (title regex alone FPs Mercury/Payoneer/PayPal rows —
the fintech guards are load-bearing):
```
bank row (company ∈ BANK_SEED) ∧
  NOT company ∈ FINTECH_GUARD (mercury, paypal, payoneer, expedia,
    affirm, coinbase, chime, block, stripe, plaid, robinhood, dave,
    current, upgrade, betterment, sofi...) ∧
  NOT tech-division token in company+title (technical|digital|data|
    platform|ai|ml|engineering|cyber|aladdin|technology) ∧
  NOT jd_strong (JD override — T1: JD text beats title; JPM "Utilities PM"
    = Digital Utilities platform per JD) ∧
  bank-product token in title (deposits?|treasur\w*|wealth management|
    commercial banking|business banking|lending|mortgage|card acquisitions?|
    annuit\w*|consumer cards?|credit cards?|group benefits|group retirement|
    investment solutions|capital management|due diligence|quantitative)
  → bucket (recoverable, reason 'bank_business_product')
```
NEVER-gate tokens (T1's measured hazards): `utilities`, `payments`,
`payroll`, `margin`, bare `cards`, `wealth advisors group`.
BANK_SEED: jpm/jpmorgan-chase, citi/citigroup, city national bank, pnc,
synchrony, capital one, western alliance, m&t, santander, bny/bny-mellon,
wells fargo, truist, regions, keybank, us bank, ally, american express,
navy federal, discover, citizens bank, comerica, huntington, zions,
barclays, hsbc, td bank, fifth third, charles schwab, fidelity, vanguard +
insurance carriers (prudential, new york life, nationwide, allstate,
liberty mutual, aig, chubb, travelers, principal) — but each mixed company
keeps its division escape. Fiserv/Jack Henry/Q2/Global Payments/FIS = the
BANK_SOFTWARE_VENDOR class → TECH_SEED (sector-guard, never title-match).

### B4. G1B title extensions (N4/N5/N6, guarded)

From wave-2 §3 + T2a's calibration:
- T1' industrial: `\b(?:furnitur\w*|textil\w*|packag\w*|chemical\w*|automotive|aerospace|composites?|engineered\s+hardware)\b(?!.{0,60}\b(?:platform|software|saas|marketplace|cloud|api|data|systems)\b)` (T2a: 'systems' added — Sandalwood guard)
- T2' medical specialty: `\b(?:cardiolog\w*|oncolog\w*|radiolog\w*|diagnostic\s+(?:x-?ray|imaging)|x-?ray|ultrasound|orthoped\w*|implant\w*)\b` — NOT bare 'device' (TP guards: TP-Link Device API, Okta Device Access, Netflix TV+Device)
- T4' insurance products (plural head): `\binsurance\s+products?\b` — guarded to NOT fire on "P&C Insurance Technology"/"Underwriting Platform" (Majesco/Zip)
- T6' product-group engineering: `\bproduct\s+group\s+engineering\b`
- T7' product-control: `\bproduct\s+control\w*\b`
- T9' patient programs: `\bpatient\s+(?:support|engagement)\s+programs?\b`
- All title-only, recoverable bucket routing (never silent), each with the
  TP-guard pin battery from wave-2 §3 + T2a.

### B5. The screening-post detector (N7, company-independent)

Title-shape rule (wave-2 §1 N7's tested regex, verbatim):
```
\b(?:product (?:owner|manager)|po|pm)\s*[/&-]\s*(?:business analyst|project manager|scrum master|ba)
| \b(?:business analyst|scrum master)\s*(?:and\s*|/)\s*(?:senior\s+)?product (?:owner|manager)
| \bwith\s+[^,|]{3,50}\b(?:experience|skills?|background)\b | \b(?:experience|background)\s+required\b
| \(\s*\d+\+?\s*(?:years|yrs|yoe)\s+only\s*\) | \(3-5\+\s*yoe\) | \bproduct manager - product manager\b
| \bproduct owner,\s*3\s+senior\b | \bw2\s+only\b
```
→ bucket (recoverable, reason 'screening_post'); catches the 13 flagged +
12 unflagged rows. NOT a drop (owner reviews the bucket, then decides the
final drop — the 13-row packet stays the owner call).

### B6. Multi-agency pair dedup (N8)

At merge time: for staffing-flagged rows, strip a trailing
`\((?:[A-Z][a-z]+(?:\s[A-Z][a-z]+)?)\)$` city-suffix from the title before
title_core, and allow a cross-company same-loc+title_core merge for
adzuna-sourced staffing pairs (the measured 6 pairs). Conservative: only
same-source (adzuna), only staffing-flagged, only when loc-prefix matches.

### B7. company_seed_key normalization hardening

(T2a's load-bearing finding — same root cause as the dice entity leak):
- html-unescape input (`&amp;` → `&`) before normalizing
- collapse `&`-spacing variants: "Procter&Gamble" ≡ "procter & gamble"
- strip leading "the " ("The Cigna Group" ≡ "cigna")
- the SBD family variants ("Stanley Black & Decker" / "Stanley Black and
  Decker") — normalize " and " ≡ " & " in the seed-key space.
Pins: P&G entity-form row hits the existing P&G deny seed; Cigna leading-the
matches.

## 3. What is deliberately NOT in this round

- LinkedIn-authed volume, Zip/Monster/CB/Glassdoor/Lensa (CF/DataDome
  walls) — documented inaccessible (COVERAGE honesty notes).
- Otta (auth-gated GraphQL; the probe measured WALL) — documented.
- The 13 resume-fishing drops — the bucket ships; the drop decision stays
  the owner call (S38 §6.3).
- Adzuna second key (none exists) — quota wall accepted + documented.
- USAJOBS direct-from-Azure (datacenter 403) — relay is the transport.
- sector_evidence for board rows (structurally evidence-less; they stay
  pending by design, documented in COVERAGE).
- Full 1-148-company triage: the ~600-row unknown mid-tail (685 companies ×
  1.28 rows) stays pending — honest iterative queue, next waves.

## 4. Verification plan

- Unit pins: usgate 17-case table; every new seed list fires on its
  measured rows and NOT on its guard rows (Mercury/Payoneer/Majesco/TP-Link/
  Okta/PTC/Photon/NVIDIA/GM-energy); G1B' extension battery; screening-post
  13+12 rows + Motion/level-range non-FP guards; seed-key normalization
  battery; roster/agency grade pins + coverage caps.
- Corpus pins: family/seniority distributions post-fold; pending count
  ~600±100; roster ≤35%; agency grade ≈ staffing count.
- E2E: local full sweep with the usgate fix → expect ~5,000±500 kept
  (the careerjet/jooble recovery doubles the L1.5 tier; dedup absorbs the
  cross-engine overlap — the residual_dup counter will rise; the residual
  decomposition is already measured as 93% non-dup).
- Lane: re-dispatch with the seed-envelope union; careerjet contribution
  carried via the seed; USAJOBS + BuiltIn + Himalayas live on the lane;
  COVERAGE.md regenerated on the production envelope.
- UI: /roles consumes the new grades additively (roster/agency chips —
  the facet-chip pattern extends; sectorEvidence chip splits).

## 5. Risk register

- usgate city allowlist false-US (Washington UK etc.): accepted — the
  sources are US-scoped engines; the leak rate was measured at 1-2/30.
- roster grade drift (the 196-key list going stale): size pin + quarterly
  10-row spot audit (T3 §5).
- careerjet seed-envelope double-counting: rid-dedup + the exact-merge
  rules absorb re-seeded rows (the seed rows carry their rids); measured
  by the dedup_merge counter delta.
- The corpus doubling changes FP surface: the N3B/N4-N6/N7 folds ship in
  the SAME round (that's why Track B folds first, then the re-sweep).
- Bank rule misfire on mixed banks (BNY digital org): the division tokens +
  JD override rescue-first ordering (T1 measured 12/22 BNY tech rows kept).

---

# DESIGN-S39 v2 — review-r1 fold (F1-F15)

> Verdict was AMEND (15 findings, 465-line review in review-r1.md). All
> folded below. v1 sections stand except where amended here.

## v2 amendments

**F1 — seed-envelope contract (replaces §A5's mechanism):**
- Seed source: the UI bundle `roles-pm.json` rows, with an EXPLICIT field
  map: title/company/companyKey/company_key, loc, url,
  postedOn→posted, description→desc (accept the 4,000-char cap), source;
  layer RECONSTRUCTED from source (SOURCE→LAYER map: adzuna/dice/careerjet/
  jooble/indeed/findwork→l1.5, li→l1, gj→l3, yc/wellfound/hn/wwr/remoteok/
  jobicy/arbeitnow/muse/usajobs/talent→l2, board→l0); query='seed'; rid: the
  UI id carries `src:rid` forms for rid-bearing rows — parse `^(.*?):` prefix
  where the prefix matches the source, else '' (row-hash ids are NOT rids —
  leave '').
- Arrival order: seed rows APPENDED AFTER all fresh rows (dateless-donor
  rule then fires seed→fresh as donor).
- New merge semantic (acknowledged, F15): **intra-L1.5 cross-source exact
  title_norm + same company_key + day Δ≤3** (the cross-engine date-skew
  class: careerjet/adzuna re-host the same ATS feed with 0-3d date skew;
  title_core NOT used — the bjak 12-variant multi-req class stays
  un-merged). Guards: both l1.5, different source, non-anonymized ck.
- New counters: `seed_dup_absorbed` (merges where the donor was a seed row)
  + `seed_rows_in` (seed-eligible rows ingested). The double-count is
  MEASURED per run, not assumed.
- Dedup claim corrected: careerjet/jooble/talent/wwr/arbeitnow rows carry
  rid='' (v1's "seed rows carry their rids" was false); the mechanism is
  the exact rule + arrival order + the new cross-source rule.

**F2 — staleness bound:** seed-eligible iff `posted` parses AND ≥ now-60d
(the freshness doctrine's outer bound; dateless rows are NOT seed-eligible —
they can't prove freshness). Corpus semantic: union-of-bounded-snapshots
(~45-60d union horizon), NOT an archive. Pin: stale-row share
(posted > 60d) < 5% of the bundle.

**F3 — headline number now fully measured:** careerjet case-fix-only
measured (audit/s39/careerjet-casefix-measurement.txt): 2,322 pm-family,
1,985→101 drops, **recover 1,884** (careerjet's US rows carry bare state
names — 'California', 'Washington'). Total measured recovery: 671 (other
sources, case+city fix) + 1,884 (careerjet) = **2,555/sweep**. Corpus pin
~5,000±600 post-dedup-absorption.

**F4 — city allowlist corrections:** remove vienna/newark/sterling; add a
country-marker guard BEFORE all US checks (tokens: england|scotland|wales|
india|australia|canada|kingdom|usa-free — 'united kingdom', plus trailing
', GB|UK|AU|IN|CA|DE|FR|NL|SG|JP|HK|IE' country-code suffixes → non_us);
add a foreign-city leading-token guard for the state-code collision class
({chennai, perth, delhi, mumbai, bangalore, hyderabad, toronto, vancouver,
montreal, sydney, melbourne, brisbane, auckland, dublin} as the loc's
leading comma-segment → non_us even when a US state token follows —
'Chennai, TN' / 'Perth, WA' / 'Delhi, IN'). US-cities that legitimately
share names with foreign cities (Washington/Boston/Denver/Manchester-NH/
Birmingham-AL) stay allowed — US-dominant in US-scoped engines.

**F5 — agency-grade coverage:** add T2b's 17 unflagged consultancy keys to
STAFF_BRANDS (extracted from triage-midtail.md §2 at implementation:
coforge, perficient, hexaware, photon interactive(?), govcio, raft,
fstone, informatic technologies, netserv, iris software, reuben cooley,
cosmic-i, sincera, prominent technology, bc forward, manpowergroup,
ltimindtree) — each pinned to fire on its measured row. Agency-grade
coverage pin: agency_count == staffing-flagged count.

**F6 — precedence + key spaces + cap:**
- Precedence EXPLICIT: TECH_SEED membership overrides ALL deny seeds
  (physical-goods + grocery + nontech) — checked FIRST in sector_verdict.
- All new seed sets live in ONE key space: company_seed_key (the normalized
  full-name key; B7's hardening applies). DIVISION_ALLOWLIST new entries
  match exact company_seed_key; the legacy 4 keys stay substring (their
  measured behavior, pinned).
- L0 rows run through the variant map before seeding (project_l0's
  setdefault bypass).
- Disjointness pin: TECH_SEED ∩ NONTECH_SEED = ∅. CACI/HII/Leidos resolve
  TECH (T2a's JD-verified call wins; T3's §3 listing corrected at fold).
- Honesty cap restored: roster ≤ 35% OF PENDING (tripwire), plus report
  both ratios in the envelope.

**F7 — N3B fidelity to T1:**
- Token lists VERBATIM from T1: tech-division tokens add
  software|cloud|api|security|automation|infra|developer|verint (full:
  technic*|technolog*|digital|data|platform|api|ai|ml|software|cloud|
  infra*|engineer*|cyber|security|automation|developer|aladdin|verint);
  bank-product tokens add consumer community banking|small business banking.
- Terminal state: non-matching bank rows → **pending** (reason
  `bank_review`), NEVER auto-bucket — the ~32 review rows ride the ▲ queue
  for owner triage.
- Rule home: INSIDE sector_verdict, after the deny path, before the
  pending return.
- JD-dependent rescues: accepted as title-only at sweep time (the shipped
  descs are 500-char stubs — JD_STRONG inert on the JPM-Utilities class);
  the JD-verified cases get DIVISION_ALLOWLIST entries instead (jpm:
  digital utilities, information technology; p&g: information technology,
  customer technology; bny: digital, technology). The JD re-fetch queue for
  review rows is deferred (S40 candidate).
- BANK_SEED scope: T1's full mixed list (adds morgan stanley, blackrock,
  goldman sachs, state street, lpl financial, capital group, lseg, peak6,
  empower, northern trust, massmutual, pacific life, guardian, ny life).

**F8 — screening-post regex compile contract:** rewritten as a single-line
alternation (re.I, NO VERBOSE — the repo's pinned hazard), `\s+`-normalized
whitespace, trailing `\b` on the bare-`ba` arm; pin battery adds the 2
missed targets ('Business Analyst and Project Manager, Product Owner',
'Senior BA / PO – WealthTech' via a `\bba\b` arm); re-measured on the
post-fix corpus (the 12-row unflagged class stays owner-review).

**F9 — USAJOBS hosts split:** api.usajobs.gov stays the DIRECT-lane URL
(Azure tries direct first — the S38 census verified the key there);
data.usajobs.gov appears ONLY in the firecrawl relay URL. First relay run
pins ResultsPerPage behavior (50 unverified on the data host — start at 25,
adjust on evidence).

**F10 — G1B' guards:** `packag\w*` → `\bpackag(?:ing|e)\b(?!.{0,30}\boptics?\b)`
(kills the Co-Packaged-Optics FP, keeps both measured packaging rows);
bare `x-?ray` dropped — T2' keeps only `diagnostic\s+(?:x-?ray|imaging)`
and `x-?ray` gated `\bx-?ray\b(?=.{0,30}\b(?:radiolog|imaging|medical)\b)`;
T7' is an AMENDMENT of existing G1B T7 (noted; `control\w*` deliberately
catches 'Product Controller').

**F11 — new-fetcher priors:** SRC_US += builtin: None (client-side, with
the 'N Locations'/'Locations'-only form → ambiguous rule added to
_classify_loc — `^\d+\s+locations?$` → ambiguous, never non_us);
himalayas: None (loc = locationRestrictions joined; rid = `him:{guid}`).
Politeness: sleep ≥1.0s/page, 30 pages ≈ 35s — the 600-row recent-window
firehose is 10× the trio's request count for ~20 PM rows: accepted for the
full-JD evidence value (the trio's thin-density precedent inverted: full JD
= sector evidence even at low PM density).

**F12 — pending T-account (honest):** 1,999 pending − roster 624 −
agency 196 − T2a payer/industrial resolutions ~75 − T2b midtail
tech+division ~153 + T1/T2b overlap correction −84 + bank-review 32 +
bank-residual 66 + unknown mid-tail 878 (685 cos × 1.28) + board 3 ≈
**~850-1,050 rows stay pending** (not 600). Pins: pending post-fold in
[700, 1,200]; usgate_non_us post-fix = 40±30 (collapse to ~0 = city
over-fire; ~700 = fix didn't land); seed_dup_absorbed measured per run;
residual-dup re-decomposition on the doubled corpus (S40 if context runs
out).

**F13 — credit/runway arithmetic:** per run: usajobs 12 + builtin 12 +
gj 7-21 (retry ladder) = 31-45 credits; weekly fleet ≈ 135-195/mo;
runway at 1,157 credits ≈ **5-8 months**; CREDIT_PREFLIGHT_MIN=200 guards
~4 runs of headroom (raise to 240 when two new consumers land). Lane yml
diff: + `--seed-envelope ingest/data/ui/roles-pm.json` on dispatch (the
org repo's own file — the mirror's newest-wins back-sync feeds it), +
 USAJOBS/BUILTIN relay env passthrough (FIRECRAWL key already there),
runtime +8-12 min (builtin waitFor ×12 + himalayas 30 pages + seed re-gate
of ~3,000 rows) — the 90-min timeout holds.

**F14 — mercury routed to pending:** mercury's 3 rows are NOT guard-kept
(the T1-vs-T2b identity conflict is unresolved: mercury.com fintech vs
Mercury Financial lender; 'Consumer Credit Card' titles fit the lender).
Mercury stays OUT of FINTECH_GUARD; the bank rule routes its rows to
bank_review-pending. D-entry recorded in DECISIONS.md at implementation.
Payoneer stays guarded (payments-platform company; 'PAYO Digital Bank' is
its product line) with its pin.

**F15 — small:** the 17-case usgate test table written properly (incl. the
F4 collision cases 'Chennai, TN', 'Perth, WA', 'Vienna', 'Newark,
Nottingham, UK', 'Remote - Canada' → remote KEPT per A-prime); wellfound
empty-title verified before filtering (count measured at implementation);
B6 city-suffix strip applies to the MERGE KEY ONLY (shipped title never
mutated); vanguard's leading-the strip is load-bearing (B7 pin:
'The Vanguard Group' → matches BANK_SEED 'vanguard').
