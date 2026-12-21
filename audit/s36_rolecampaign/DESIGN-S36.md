# DESIGN-S36 — Role-Keyed Sweep Campaign: Tech Product Management (v2)

> **Status**: v2.1 — FINAL-APPROVED. Round-1 reviews (R1 strategy
> ANOTHER-ROUND, R2 taxonomy AMEND) folded in v2; round-2 verification
> (R3) returned a 10-item doc-only residual list (`review-r3-verify.md`
> §F) with pre-authorization: "Fix list §F (one editing pass) → then
> FINAL-APPROVE." All 10 applied below. Evidence:
> `audit/s36_rolecampaign/probe_results.json` (committed) + the reviews.
> **v1→v2 deltas**: engine census completed (R1 P1-1: adzuna 244K /
> jooble 48K / jobspy-Indeed live / WWR / HN — "free tier is thin" was
> an artifact of probing 4 APIs); G2 inverted to tech-evidence-REQUIRED
> (R1 P0-1: the roster carries zero sector fields and includes
> Haidilao/PopMart/SHEIN — v1's premise was fabricated); position-aware
> family grammar (R2 P0-1: v1 was 34%-ambiguous on the corpus);
> bare-PM query-provenance (R2 P0-2); seniority = classify_tier + PM
> overlay (R2 P0-3: no silent fork); two-stage merge contract (R2 P0-4);
> G1 markers de-blunted (R2 P1-1); G3 → division-allowlist + recoverable
> review bucket (R1 P1-3 / R2 P1-2); usgate contract + L0-from-manifest
> (R1 P1-2); variant tiering + honest L1 budget + credit preflight
> (R1 P1-4); ledger paths pinned to mirror-safe `board_watch/` (R1 P2-1);
> cumulative closure ledger on companyKey (R1 P2-2); L4 probe-and-report
> (R1 P2-3); `description_source` + bounded enrichment (R1 P2-4);
> honest stress-test framing with one manifest-consuming gate (R1 P2-6).

## 0. Strategy in one paragraph

The company-keyed roster (284 watches) already yields 169 PM-titled
rows across 20 companies — the free floor, not the campaign. The role
campaign INVERTS the keying: queries are ROLE phrases, the universe is
every company that surfaces. The measured engine census sets the order:
**the free keyed tier is the volume floor** (Adzuna US 244K PM matches /
Jooble US 48K, owned keys; jobspy→Indeed live keyless), **Google-Jobs
is the aggregator-of-aggregators differentiator** (firecrawl, tiered
38/mo core+tail + fleet 21/mo ≈ 59/mo vs 1,202 banked, inline JD +
freshness + via-source), **LinkedIn-guest
keyword is a depth layer** (JD-less, politeness-capped page-0-per-
variant), **free keyless sources are closure** (WWR RSS, HN who-is-
hiring, remoteok/jobicy/arbeitnow; remotive dead), and **direct boards
are canonical** (probe-and-report onboarding of top PM hirers). The
output is a ROLE-KEYED inventory — a separate envelope + UI surface,
NOT watch state (R1 Q3 verdict: mechanically verified collision-free;
query-replace cadence doesn't fit the newposts incremental machinery;
the `*_us_fulltime` label convention stays load-bearing and untouched).

## 1. Engine census (all live-measured 2026-10-14, committed as probe_results.json)

| Engine | Measured | Tier |
|---|---|---|
| Adzuna US (`what=product manager`) | **244,124 total matches**, 50/page, owned keys (env) | volume floor |
| Jooble US (POST keywords) | **48,640 matches**, 30/page, owned key (env) | volume floor |
| jobspy→Indeed (site_name=["indeed"]) | live from HK: 20 US PM rows/page, keyless | volume floor |
| LinkedIn-guest keyword | HTTP 200, 10 cards/page (real cards measured); pagination 429-walled per-IP (GHA Azure = production lane) | depth (JD-less) |
| Google-Jobs via firecrawl | OUTAGE today (all google.com/search 500s incl. known-good); credits **1,202** (HANDOFF's ~405 stale); S33 mechanics unchanged | differentiator (JD inline) |
| WWR `remote-product-jobs.rss` | 20 items live (Lattice/Oportun/Expel) | closure (remote-only) |
| HN who-is-hiring | adapter in-repo, not re-probed (~15 PM/mo per R1) | closure |
| remoteok / jobicy / arbeitnow | 5 / 6 / 9 PM-titled, thin | closure |
| remotive | 15 fixed rows regardless of params — **DEAD** | retired (+ ra-lane cross-note) |
| The Muse / Careerjet / Workable | 403 from HK (Muse+Careerjet, R1 measured) / Workable keyless-global (R1 samples: Paris/Bengaluru/London, zero PM yield) — GHA week-1 probe candidates | unmeasured (decided-in week-1) |
| findwork.dev | keyed-owned, measured LIVE by R1 but thin — **decided OUT v1** (quota semantics unknown; reconsider at the week-1 yield check — no silent drops) | deferred |
| USAJOBS / careerjet-keyless / jooble-keyless | 403/403/401 — key-walled (measured) | rejected |
| bundle L0 | 169 PM rows / 20 companies by the design regex (evidence-file regex: 168/26 — boundary delta, both reproducible, noted per R1 P3-5). Canonical manifest-verified total = **8,088** (the 8,083 was the stale local UI copy at probe time) | floor |
| greenhouse/lever/ashby/workday APIs | keyless (sibling D25 + this repo's adapters) | canonical (L4) |

## 2. The role taxonomy (R2-tested contracts — verbatim adoption)

### 2.1 `role_family` — position-aware grammar, function-adjacency redirect FIRST

```python
REDIRECT = [  # "product <function>" adjacency -> that function's family
  (r"\bproduct\s*(?:&|and|,)?\s*(?:marketing|marketer)\b", "adjacent"),
  (r"\bproduct\s*(?:&|and|,)?\s*(?:operations|ops)\b", "adjacent"),
  (r"\bproduct\s+analys(?:t|ts)\b|\bproduct\s+analytics\b", "adjacent"),
  (r"\bproduct\s+program\s+manager\b|\btechnical\s+program\s+manager\b", "adjacent"),
  (r"\bproduct\s*(?:&|and|,)?\s*(?:legal|counsel|security|sales|engineering|talent|"
   r"recruit(?:ing|er|ment)|acquisition|design(?:er)?|finance|quality|test(?:ing|s)?|"
   r"safety|integrity|reliability|communications|comms|development)\b", "other"),
]
PM_CORE = r"""
  \b(?:product)\s*,?\s*(?:mgr\b|managers?|management|mgmt\b|owners?|leads?|directors?|gm\b|general\s+managers?)
| \bproduct\s+(?:line|segment|platform|portfolio)\s+manager\b
| \b(?:managers?|directors?|heads?|vp|vice\s+president|leads?)\s*,?\s*(?:of\s+)?\s*product(?:\s+management)?\b
| \b(?:director|vp|vice\s+president|head)\s+of\s+(?:product|pm)\b
| \bGPM\b|\bgroup\s+product\s+manager\b
"""
```

- Positional redirect BEFORE core; poison words only at adjacency —
  never anywhere-in-title (R2 tested: global poison kills 5 real PM
  rows: "Staff Product Manager, Embedded Finance" etc.).
- **ALL multi-line patterns compile with `re.I | re.VERBOSE`** —
  pinned (a naive compile matches almost nothing: every alternative
  but the last needs the newline treated as whitespace; R3 mechanical
  finding). The flag is pinned in §8.1's test plan.
- Corpus-validated: **pm 171 / adjacent 51 / other 304** on 526 distinct
  bundle titles; every R2 adversarial trap resolved except bare-PM.
- **Noun-first FP closure (R3 finding — the 2-of-4 residual):** the
  noun-first rule (`Manager|Director|Head, Product…`) additionally
  requires (a) a `GRC|governance|risk`-head or `Program`-head title →
  `other` (closes `GRC Program Manager, Product Lifecycle Assurance`);
  (b) the comma-phrase after the head terminates as
  `product( management)?( numeral)?` — an `&|and`-continuation chain
  ("Manager, Product & Technology Editorial Communications") →
  `other`. All 4 noun-first FP rows now close: 2 by the existing
  assistant/specialist head-deny + development redirect, 2 by these
  rules — pinned in §8.1.
- `Prod Mgr` REJECTED ("prod" = production-manager collision surface;
  `\bproduct(ion)?\b` boundary doctrine).
- **Product Owner = family pm** (pinned; §2.4's "adjacent-gate" note
  superseded).
- **Bare-PM (P0-2)**: `\b(?:Sr\.?|Jr\.?|Staff|Principal|Distinguished|
  Group|Associate|Senior)?\s*PM\b(?:\s+(?:I{1,3}|IV|V))?\b` → family=pm
  ONLY when the row's query was a PM variant (query-provenance,
  `family_evidence=qp`; L1-L3 only — L0 census: zero bare-PM rows).
- **Adjacent set closure (P1-4)**: PMM (manager|lead|director|marketer
  forms), TPM, product ops (manager|lead), product analyst, `head of
  product marketing`, `product program manager`, `product marketer`.
  Bare `program manager, product` dropped (GRC-leak surface). REJECTED:
  BA / Project Manager / Delivery Manager / Agile Coach / Chief of
  Staff (non-product families; enter via triage, not ingest).
- L0 rows ship `family_evidence=board_family` reusing `jobFamilyGroup`
  (54 'Marketing' PMM rows corroborate the adjacent split).

### 2.2 The non-tech-PM exclusion — gates apply to family=pm AND adjacent rows

**G1 title-pattern (R2 amended — fintech/app-store/adtech FPs fixed):**

```python
G1 = r"""
  \b(?:grocery|categor(?:y|ies)|merchandis\w*|private\s+label|planogram|shelf|cpg|f&b|apparel|e-?commerce\s+merchandising)\b
| \bretail\b(?!\s+(?:banking|bank|finance|financial|fintech|services|tech|technology|media|commerce|partnerships))
| \b(?:store|brand)\s+(?:operations?|clusters?|formats?|manager|management)\b
| \bbrand\s+(?:manager|management)\b
| \bskus?\s+rationaliz\w*|\bsku\s+count\b
"""
```
("Product Manager, Retail Banking" / "…Google Play Store" / "…Brand
Safety" pass; "Retail Product Manager, Store Operations" / "…Grocery
Category" / "…SKU Rationalization" fire.)

**G2 company-sector — INVERTED: tech-evidence-REQUIRED, roster-neutral**
(R1 P0-1): the roster is NOT tech evidence (Haidilao/PopMart/SHEIN/
Midea are roster members with PM-titled rows). Sector evidence chain:
(a) `_TECH_DIVISIONS` allowlist match on the org string →
`sector_evidence=division` (strongest); (b) `companyKey` join to the
roster → neutral (family proceeds; the owner's own non-tech roster
rows prove company-membership is not sector evidence); (c) JD markers:
STRONG = `roadmap|user stories|A/B test|APIs|SaaS|sprint`, WEAK =
`stakeholders|platform|OKR|cross-functional|agile|scrum` — **strong≥1
or weak≥2, AND zero G1 markers** → `sector_evidence=jd`; (d) no
evidence → row ships with `sector_evidence` BLANK + UI-flagged
(pending-review), not dropped (no silent defaults — the usgate
doctrine). **Policy pinned**: the mission filters retail/CPG PM noise;
fintech/bank PMs are tech-adjacent-kept (owner's Stripe example).

**G3 recoverable review bucket (not a delete)** — v1 seed is
**pure-grocery/retail chains only** (Albertsons, Ahold Delhaize,
Publix, Wegmans, Lidl, Aldi, Tesco, Carrefour — the unambiguous
cases), grown from G1-hit triage per R1's rule. The division-allowlist
mechanism (R2 P1-2, all three layers, reinstated):
1. **Division match** on the org string — Walmart[Global Tech,
   Connect], Target[Roundel, Target Tech], Kroger[84.51°, Kroger
   Technology], Nike[Nike Digital] are the documented EXAMPLES
   (added when those companies actually surface, not pre-seeded) →
   keep, `sector_evidence=division`.
2. **JD-marker override**: ≥1 STRONG tech marker AND zero G1
   markers → keep, `sector_evidence=jd`.
3. **Else** → `dropped-by-nontech.csv` with `reason=g3_deny,
   recoverable=true`; UI-hidden by default, toggleable — never
   silent, never unrecoverable. Triage can promote a company to a
division-allowlist entry.

**Three drop sinks, separate envelope counters** (R2 P1-1b):
`family_other`, `nontech_gate`, `dedup_merge`.

### 2.3 `seniority` — `classify_tier` + PM overlay (no silent fork)

Ordered first-match table (R2 §4, corpus-validated: mid 94 / senior 63
/ director+ 12 / junior 2 on the 171 pm titles; zero non-naming
disagreements vs `classify_tier`):

```python
def pm_seniority(title):
    # CPO/president→director+ ; VP→director+ ; director|head of→director+
    # GM|general manager→director+ ; distinguished|principal|staff|GPM→senior
    # senior|sr.→senior ; numeral III/IV/V→senior ; bare-lead PM forms→senior
    # numeral I | L1/L2→junior ; junior|jr|entry|intern|APM|new grad|graduate→junior
    # associate→junior (APM) ; else mid
```
- GPM→senior (v1 mis-tiered mid — 2 live rows); Product GM→director+
  (live airwallex row); PM III→senior / PM I→junior (numeral rules,
  classify_tier parity); Associate Director→director+ (guard-a
  parity); intern folds to junior (PINNED fold, documented).
- `experience_level` (the existing export consumer) semantics
  preserved: tier names map director+↔senior / junior↔entry+intern —
  one overlay module + a documented mapping note, not a second
  classifier.

### 2.4 Identity + dedup — two-stage merge, MERGE-not-drop (R2 P0-4)

1. **Intra-layer**: exact `(normalized title, companyKey, posted-day)`.
2. **Cross-layer only**: `title_core` + **±1-day tolerance**;
   `title_core` = repo normalizer → strip specialization tail →
   sr/jr/mgr expansions (seniority tokens SURVIVE) → `pm`→
   `product manager` (query-provenance context only). Merge table
   (R2's full 8 rules — R3 residual 3 reinstated): display title =
   priority-layer (L4>L3>L1>L2 — R1 P3-1: the JD-carrying layer
   outranks the JD-less); **company = priority-layer canonical name**;
   postedOn = earliest evidence + `postedOnSource`; location =
   most-specific; description = longest; **link/apply URL = priority
   layer**; family/seniority recomputed from the canonical title; both
   raw titles + layers recorded (provenance trail).
3. Envelope counters: `dedup_merges`, `dedup_day_delta_histogram`,
   `seniority_conflicts`, `title_conflicts`.
4. `description_source` pinned per row (`gj|adzuna|wwr|hn|li:card|
   none`) — R1 P2-4; senior-tier rows at unknown companies get a
   bounded keyless detail-fetch pass (≤50/wk) to feed G2's JD markers.

### 2.5 Query-variant census — TIERED (R1 P1-4)

**Core weekly (7)**: `product manager`, `senior product manager`,
`technical product manager`, `group product manager`, `director of
product`, `head of product`, `product owner`.
**Monthly-rotating tail (7)**: `VP product`, `principal product
manager`, `associate product manager`, `junior product manager`,
`product marketing manager`, `technical program manager`, `product
management`. Variant overlap on relevance-sorted page-0s is high; the
multi-query lesson was for COMPANY queries where entities differ —
tiering frees ~half the gj credits.

## 3. Layer architecture, budgets, verdicts

| Layer | Engines | Budget/run | Credits | Cadence |
|---|---|---|---|---|
| L0 | bundle PM projection (from export manifests, NOT the local UI copy) | 0 | 0 | rides export |
| L1.5 keyed-free | Adzuna (7 core variants × 2 pages × 50) + Jooble (7 × 2 × 30) | ~700 rows scanned | 0 | weekly |
| L1.5b jobspy-Indeed | 7 core variants × 1 call (~20-50 rows) | ~200 | 0 | weekly |
| L1 depth | LinkedIn-guest: 7 variants × page-0 (10 cards) ≈ **70 cards/run**; depth pages only for top 2-3 variants; no page-depth under 429 (the S33 ladder governs) | ~70-140 | 0 | weekly (GHA lane) |
| L2 keyless closure | WWR RSS + HN + remoteok/jobicy/arbeitnow; remotive retired (dead) | ~40 PM rows | 0 | weekly |
| L3 Google-Jobs | 7 core × 1 scrape | ~100-300 cards | **7/wk core, +7 monthly tail ≈ 38/mo**; fleet total ≈ 21/mo existing + 38 → 59/mo vs 1,202 banked (~20mo) | weekly |
| L4 canonical | slug-probe + report (boards of cumulative hirers) | 20-40 probes/wk keyless | 0 | weekly |

**Firecrawl preflight** (R1 P1-4.4): the lane checks
`/v2/team/credit-usage` (free) before scraping; below 200 credits =
fail-loudly (lane red, envelope skipped, state untouched).

**Failure doctrine** (inherited): per-source fail-soft (dead engine
skips + reported in envelope `sources_dead`); all-L1.5-dead or
all-sources-dead = red run; remotive's death carries the ra-lane
cross-note (P3-3: same retirement decision both lanes).

## 4. usgate — the role inventory's geo contract (R1 P1-2)

Per-source priors (the sibling's usgate L6, adapted): li
`location=United States` + `f_TPR` → us; Adzuna US endpoint → us;
Jooble `location=United States` → us (client-side verify — leaks
measured); jobspy-Indeed `location=United States` → us (verify);
WWR/HN "remote" → `us_status=remote` (**kept** — the D-S35-1
semantics: remote-foreign = signal); arbeitnow → client-side
`classify_location` with `us_evidence` recorded, no silent defaults.
Columns: `us_status` (`us|remote|non_us|ambiguous`), `us_evidence`.
**L0 merges from the export manifests** (`workday/{label}.export.json`
— the canonical gated 8,088 per manifest re-sum), not the local UI
copy; the
remote-foreign-keep carryover is recorded as a DECISIONS entry
(D-S36-x: D-S35-1 semantics extended to the role envelope) — and the
usgate helper is a MANIFEST-CONSUMING implementation (the A-prime
country normalizer reused, not re-implemented — R1 P2-6's honest
stress-test addition).

## 5. Output envelope + paths (the triple rule enumerated — R1 P2-1)

- `ingest/data/roles/pm_inventory.csv` + `pm_dropped.csv` +
  `pm_coverage.json` + `pm_envelope.json` (counts per layer/source/
  family/seniority/us_status; dedup counters; conflict counters;
  `sources_dead`).
- Ledger + drift baseline: **`ingest/data/board_watch/roles:pm.runs.jsonl`**
  (INSIDE board_watch/ — mirror-safe, back-synced; the existing
  runs.jsonl rescue globs already cover it). The drift SERIES folds
  into the existing single `ingest/data/board_watch/drift_baseline.json`
  under a `roles:pm` key (matches the tool + the existing checkpoint
  pathspec — R3 residual 9). `drift_alert.py` gains sweep-mode: label
  discovery for `roles:pm` is NEW code (labels are config-enumerated
  today — the sweep series self-registers), rows-collapse +
  source-death classes, same thresholds, same issue sink.
- Workflow rescue globs: `ingest/data/roles/**` +
  `ingest/data/board_watch/roles:pm*` — added to role-sweep-pm.yml AND
  the mirror back-sync AND the checkpoint git-add pathspecs (the S35
  new-artifact triple rule, enumerated).
- UI bundle: `roles-pm.json` built INTO `ingest/data/ui/` (rides the
  ui/ mirror sync) + the S33 dual-copy durability step (gateway
  `/home/z/my-project/public/data/` AND the job-explorer clone +
  commit).

## 6. Closure ledger (cumulative — R1 P2-2) + L4 probe-and-report

- Durable cumulative ledger `pm_companies.json`:
  `companyKey → first_seen, last_seen, weeks_present,
  max_consecutive, cumulative_pm_rows, boards_probed:{greenhouse:…,
  lever:…, ashby:…}, class`. The L4 trigger fires on
  **cumulative_pm_rows ≥ 2 over a rolling 8-week window** (NOT
  snapshot-count — query-replace defeats snapshot triggers).
- Classes: `onboarded_board | aggregator_only | deferred_queue`.
- companyKey join uses the REAL seam: `build_ui_bundle.company_key`
  (the S35 slug derivation) + the li_variants maps — documented
  limitation (R3): "Anker (US)" vs "Anker Innovations" unify only via
  the variant map, which the closure ledger builds incrementally from
  triage (the v1/v2 `company_norm` name was aspirational — no such
  module exists).
- L4 v1 = report PLUS automated slug-probe (greenhouse/lever/ashby
  from the companyKey slug; keyless 404-cheap; 20-40/wk) — the queue
  arrives pre-verified; human review stays for the wire decision only
  (onboarding also runs `_validate_variant_uniqueness` — the
  EcoFlow/MINISO collision class fails loudly at config load).
- The Muse / Careerjet: GHA week-1 probes (US egress; 403 from HK).

## 7. Stress-test framing (honest — R1 P2-6)

What the campaign genuinely stresses: the new-artifact triple rule
(the S36-open incident class, re-tested), a new lane + drift
sweep-mode, a UI bundle surface, two adapter query modes (li keyword /
gj role), the manifest-consuming usgate (a second A-prime consumer),
and the closure-ledger pattern. What it deliberately does NOT: the
newposts/state incremental machinery, the enrichment chain, the h1b
lane, the CSV v2 contract (the role envelope is additive, not
modifying). Claimed as exactly that.

## 8. Implementation plan

1. `ingest/jobsearch/rolefamilies.py` — taxonomy §2 (redirects, core,
   bare-PM qp, gates G1/G2/G3, pm_seniority overlay, title_core,
   merge contract) + `test_rolefamilies.py` pinning: R2's 40-title
   adversarial table, the 5 positional-poison rows, the 4 noun-first
   FP residuals (ALL 4 — closed by the §2.1 noun-first rules), `Sr.
   Specialist, Mobile SW Product Mgmt.`, the colon separator row, the
   GPM/GM/III/I seniority table, the merge-case R4 example,
   `product(ion)?\b` boundary, and **the `re.I|re.VERBOSE` compile
   contract** (patterns + flag pinned in the same test).
2. `scripts/role_sweep.py` — driver: L1.5 (adzuna/jooble/jobspy) +
   L1 (li keyword, GHA-lane) + L2 (WWR/HN/trio) + L3 (gj role, behind
   preflight + outage recovery) + L0 (manifests) → family/gates/
   usgate/dedup/merge → envelope + coverage + cumulative ledger.
   Week-1: L1.5+L2+L0 live (free, no firecrawl dependency); L3 when
   the outage clears; li keyword from GHA.
3. `role-sweep-pm.yml` (weekly Wed 12:00Z) + drift sweep-mode +
   mirror back-sync additions + tests.
4. `roles-pm.json` builder + job-explorer Roles view (facets: family,
   seniority, source, us_status; h1b wage bands labeled "pool
   distribution, level-mixed"; pending-review bucket toggle; G3
   recoverable toggle).
5. Validation: local L1.5/L2 run + suite green; GHA dispatch of the
   lane (li keyword measured from Azure); firecrawl recovery probe;
   UI review; The Muse/Careerjet GHA probes.
6. L4: closure-ledger report + slug-probe pass; onboarding decisions
   documented (audit trail).

## 9. Risks (v2 residuals)

- R1': Adzuna/Jooble free-tier quota semantics unknown beyond
  per-page limits (measure week-1; fail-soft covers).
- R2': gj role-query card volume still unmeasured (outage); page-0
  doctrine bounds parse size; 7-credit weekly budget is the cap.
- R3': `family_evidence=qp` trusts query provenance — a
  "product marketing manager" query surfacing a bare "PM" card would
  NOT be family=pm (only PM-variant queries qualify) — pinned in
  tests.
- R4': jobspy is an OPTIONAL extra no current workflow installs
  (R3 feasibility check) — the role-sweep workflow must add
  `pip install -e '.[jobspy]'`; the numpy-downgrade footprint is a
  NEW runner consideration (packaging smell documented in
  jobspy_source.py).
- R5': L0 detail-title as the display title (S34 title-hop history)
  — acceptable v1, `family_evidence=board_family` compensates.
