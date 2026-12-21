# DESIGN-S40 — the pending-queue fold (Track B close-out) v1

> Basis: `audit/s40/fold-ready.json` (reconcile.py over 6 waves:
> TAIL-A 801 / TAIL-B 543 / BANK 159 rows / MIDA 184 / MIDB1 93 /
> MIDB2 92 — 1,713 companies, 0 cross-wave key conflicts, 291 low/UNKNOWN
> gated out). Evidence files: `audit/s40/triage/`.

## 0. Headline mechanics

Pending queue 2,556 → ~714 floor (+ bank_review/payer_review re-pends)
of 5,026 production rows. Fold by list:

| fold list | +keys | rows leaving ▲ | grade path |
|---|---|---|---|
| TECH_SEED | +495 (after §1 flips) | 651 | roster ⓡ keep |
| NONTECH_SEED | +573 (after §1 flips) | 774 | division rescue → jd override → bucket |
| STAFF_BRANDS | +179 | 234 | agency Ⓖ keep+flag |
| BANK_SEED | +126 | 165 | N3B (tech-div keep / business bucket / review) |
| PAYER_SEED | +12 | 18 | N6B |

291 low-confidence/UNKNOWN companies stay pending BY DESIGN (the
iterative surface; 104 UNKNOWN are genuinely opaque keys).

## 1. Cross-wave reconciliations (decisions)

**D-S40-1 (the OEM flip rule).** MIDA filed hardware OEMs (dell, hpe,
hp, epson) INDUSTRIAL under its wave-local "software-core" rule; TAILA
filed dell-technologies TECH; MIDB1 filed logitech/pure-storage
INDUSTRIAL, samsung PHYSICAL. Corpus unit-of-account = ROWS: the OEM
flips go to TECH_SEED when the OBSERVED rows are software/digital PM
roles (the corpus keeps them; G1B title guards still catch
physical-goods rows at the gate layer — double safety), NONTECH when
rows are physical/brand PM.
- FLIP → TECH_SEED: dell, dell-technologies, hewlett-packard-enterprise,
  hp (if distinct key), epson, logitech, pure-storage
  (row evidence: AI Engineering/Agent Ops PM, Kubernetes/Containers TPM,
  Software PM–HP Solutions, Subscription Programs, L4B Services,
  Data Management/Subsystems).
- STAY NONTECH: samsung (mixed rows; add DIVISION entry `mobile payment`),
  tp-link, 3m, applied-materials, analog-devices, quera-computing,
  northrop-grumman (defense hardware; SW rows rescue via DIVISION).

**D-S40-2 (contractor taxonomy).** GOV = actual agencies (SSA, NYC OTI,
federal). Contractors/consultancies = CONSULTING. Both fold to
NONTECH_SEED — the distinction is recorded in the reason text only.

**D-S40-3 (fintech-software).** Fintechs grade TECH (zip/wealthfront/wex/
western-union precedent from MIDB2 + MIDB1): ripple and mercury move
FINTECH_GUARD→TECH_SEED (F14 resolved by wave evidence); other
FINTECH_GUARD members keep their guard (no bank grading). BLOCKED set
was empty — no bank verdict landed on a guard member.

**D-S40-4 (dup keys).** All variants seed identically (pnc ×3, ntt-data ×3,
jpm ×3, citi ×2, sas ×2, yoh ×2, adecco ×2, ameriprise ×2, crum-forster ×2)
— merge-side normalization is S41 scope (PLAN).

## 2. rulefamilies.py amendments

**B-S40-1 STAFF_BRANDS**: +179 keys (re.compile-escaped, word-bounded,
from fold.json). These are agency/repost rows — keep + flag, never drop.

**B-S40-2 BANK/PAYER ordering overrides** (bank wave ≥80%-decided rule):
`BANK_OVERRIDES = {'citi': 'business_first', 'michigan-farm-bureau':
'business_first', 'citigroup': 'business_first'}`
`PAYER_OVERRIDES = {'humana': 'tech_first'}`
- N3B default order IS tech-first (unchanged); `business_first` swaps
  the product-token check before the tech-token check.
- N6B default IS business-first (the S39 Humana case); `tech_first`
  moves the tech-token check first. (humana: 5/5 decided rows TECH —
  outweighs the 1-row S39 case.)
- lpl-financial + h-r-block tech-first = default N3B order (no entry).

**B-S40-3 token additions** (bank wave notes 5-6, only measured-decisive):
- BANK_TECH_TOKENS += appian, salesforce, sdk, developer platform,
  api first, data product, applied ai, digital utilities, informatics,
  mobile product manager, it product owner, ad server, ivr,
  agile squad, user stories, backlog groom
- BANK_PRODUCT_TOKENS += p l ownership→skip (too fuzzy; use 'p&l' is
  punctuation-fragile — dropped), go to market, market positioning,
  industry strategy, policy positions, installments, co branded,
  virtual cards, embedded payments, checking, trade working capital,
  fx, ach, corporate trust, escrow, global family office,
  deposits and cash management, retail lending, claims and disputes,
  commerce offerings, cardmembers, product line,
  acquisition and retention
- PAYER_TECH_TOKENS += informatics, claims platform, care platform

**B-S40-4 PAIR_RULES** (bank wave notes 4/7/8) — compact co-token
mechanism inside N3B/N6B only:
- ('platform' | 'agentic' | 'ai agent' | 'aml' | 'fraud' |
  'financial crimes') counts as TECH only with co-token
  {api, developer, engineering, sdk, data, monitoring, solutions,
  technology, build}; leans BUSINESS with co-token
  {payments, cash, card, lending, market, strategy, policy, standards}.
- Implementation: BANK_PAIR_RULES list of (primary, tech_cotokens,
  business_cotokens); checked after the plain-token phases, before
  the review-pend return. NO changes to global _JD_STRONG (corpus-wide
  risk; deliberately out of scope).

**B-S40-5 SERP-junk digest strip** (bank wave note 1): a digest whose
head matches Google-chrome signatures ('Skip to main content
[Accessibility help]', 'Go to Google Home', 'google.com/websearch') is
treated as EMPTY before grading (sweep-side util `_clean_digest()` used
by sector_verdict call sites; regrade tool uses it too). ~6 measured
bank-review rows + the wider pending queue benefit; title tokens then
carry the row.

**Explicitly deferred (S41, PLAN)**: MIDA #1 client-product re-attribution
(staffing rows keep Ⓖ flag — no loss), boilerplate stripping (note 3,
per-domain profiles needed), companyKey merge-side normalization,
internal-ops gray-zone bucket (note 10), USAJOBS PM-thin queries,
builtin '2 Locations'.

## 3. company_seeds.py amendments

C-S40-1 TECH_SEED += fold list (495 + 7 OEM flips − dell overlap) ≈ +501
C-S40-2 NONTECH_SEED += fold list (573 − 7 flips − moved-to-TECH) ≈ +566
C-S40-3 BANK_SEED += fold list (126; guard-checked: 0 blocked)
C-S40-4 PAYER_SEED += fold list (12)
C-S40-5 DIVISION_ALLOWLIST_ADD += observed software lines at NONTECH
majors (substring-scoped per company — safe-rescue direction):
- samsung: ['mobile payment']
- northrop-grumman: ['software product', 'sw product', 'agile product owner']
- rockwell-automation: ['plex', 'data integration', 'ai product owner']
- marathon-petroleum: ['cybersecurity', 'fusion center']
- mckesson: ['ai analytics', 'ai analytics']
- nelnet: ['nbs', 'payment technology']
- pga-tour: ['shotlink']
- pearson: ['digital learning', 'pearson vue', 'assessment platform']
- pilot-thomas-logistics: ['onshape', 'cpq']
- 3m: ['ecommerce', 'digital']
- applied-materials: ['enterprise ai', 'ai']
- intuitive-surgical: ['downstream software', 'digital solutions']
- getinge: ['act digital', 'digital solutions']
- caesars-entertainment: ['poker']
- hard-rock-international: ['casino games', 'game producer']
- banfield-pet-hospital: ['mars digital'] (if key present; else skip)

C-S40-6 roster tripwire re-arm: TECH roster after fold ≈ 694 keys;
re-derive the ≤35%-of-pending tripwire share on the regraded bundle
(D-S36-1 accountability — the roster is now wave-evidenced, every key
traceable to a findings row, but the tripwire must still hold).

## 4. The offline regrade (production without a fresh sweep)

`scripts/s40_regrade.py`: load the 5,026-row bundle → for each pending
row apply the NEW sector_verdict (title, company, cleaned jd, ck) →
update sectorEvidence/sectorReason → rewrite roles-pm.json + the quartet
(pm_envelope/pm_coverage/pm_dropped/pm_inventory from the graded rows)
→ regenerate COVERAGE.md. Expected: ▲ 2,556 → ~714+review-repends;
production count dips by the nontech-bucketed rows (recoverable bucket
records every drop; next lane run re-fetches with Fix-A JDs and
re-evaluates). Then: sync job-explorer bundle; mirror to org; dispatch
lane #6 (E2E: Fix A-D + fold). Lane #6 is the validation that the same
grading emerges from the live sweep path.

## 5. Test battery (pins)

1. fold-list membership pins: one representative key per list + the 7
   OEM flips + ripple/mercury TECH + samsung/tp-link NONTECH (14 keys).
2. override pins: citi 'Product Manager - Card Partnerships' →
   business-first bucket; citi 'Controls Room technology' → tech keep
   (post-pair-rules); humana 'Senior Product Owner' → tech_first keep;
   michigan-farm-bureau 'Product Owner (Core Business Transformation)'
   → business_first bucket.
3. pair-rule pins: 'Global Clearing Platform' alone → review; 'Global
   Clearing Platform API' → tech; 'AML Agentic Solutions' → tech;
   'Core Cash Fraud Prevention - Payments' → business; 'agentic commerce
   industry strategy policy positions' → business.
4. SERP-strip pin: a 'Skip to main content' digest grades as empty →
   title-token fallback.
5. division pins: northrop 'SW Product Owner' rescue; samsung 'Mobile
   Payment' rescue; epson→TECH roster keep.
6. TP-guard pins: 2 known-good TECH rows at bank companies stay kept;
   agency rows keep (never dropped); G1B title at a TECH seed still
   gates (double-safety pin).

---

# v2 — the review fold (S40-R1: AMEND, 12 findings — F1-F12)

## Amendment deltas

**A1 (F1) — N3B/N6B go desc-informed.** Both bank/payer rules now consult
the CLEANED jd for their token sets (strong/role-specific tokens only,
`not g1_fires(jd)` guard, after the SERP strip), in addition to
title/company+title. This implements the bank wave's actual evidence
base (122 decided rows were JD-digest-decided). Consequence: the
citi/MFB `business_first` overrides become REAL (business tokens from
desc fire first), and humana's rows grade `payer_tech_lean` via desc —
**PAYER_OVERRIDES humana is DROPPED** (F10: the 1-row S39 case is
G1B-bucketed upstream and never reaches N6B; the override is inert;
F1 makes the base order sufficient).

**A2 (F2) — platform demoted to pair-primary.** `platform`/`platforms`
move OUT of BANK_TECH_TOKENS/PAYER_TECH_TOKENS into the pair-rule
primaries. Pair haystack = title + cleaned desc (matches the amended
N3B/N6B phases). Pair rules run BEFORE the plain tech-token phase
(else solo-platform keeps would preempt them).

**A3 (F3) — STAFF_SEED_ADD as a slug set.** The +179 fold as
companyKey slugs in company_seeds.py (`staff_seed_hit`, _both_forms),
wired into the sweep's agency-resolution block — NOT into the
display-name STAFF_BRANDS regex (slug keys ≠ display names; measured
77/234 as a regex). §4 regrade recomputes `staffingEvidence` for
pending rows + applies the agency overlay (mirroring
role_sweep.py:1677-1686).

**A4 (F4) — regrade = read-modify-write.** pm_dropped.csv read+append;
pm_coverage.json cumulative ledger RMW (first_seen/weeks_preserved);
envelope process counters (dedup_merge/seed_rows_in/…) carried over
from lane #5, only grade-dependent fields recomputed; bundle desc is
4,000-truncated — regrade grades on the truncated desc and lane #6
grades on full desc (338 rows may differ; lane #6 is the authority;
documented).

**A5 (F5/F7) — division entries re-derived from actual row text.**
- DEAD/dropped: nelnet (BANK fold preempts step 3), banfield 'mars
  digital' (row text differs), applied-materials bare 'ai'.
- Fixed: mckesson 'analytics' (the & case), pearson 'technical product',
  7-eleven 'digital product management', autozone 'b2c', hilton
  'digital', avis 'web and ai', applied-materials 'enterprise ai'.
- OEM re-scope (F7): dell, dell-technologies, hpe stay TECH flips;
  hp, epson, logitech, pure-storage → NONTECH + division entries from
  their observed rows (hp 'software product'/'hp solutions' — the
  Docks-and-Displays row buckets, correctly; epson 'subscription
  program'; logitech 'l4b'; pure-storage 'data management').

**A6 (F8) — variant-key resolutions.** tp-link → TECH_SEED (matches
live tp-link-usa-corp; identical titles must not grade oppositely);
samsung → TECH_SEED (same reason, live samsung-electronics); zip-co-
limited dropped from BANK fold (D-S40-3; zip is TECH). D-S40-4
restated: seed every observed variant identically; conflict detection
runs on company_seed_key equivalence (not exact keys).

**A7 (F9) — jdblind marker.** No re-pend clause (55% < 60%); bucket
reason gains `|jdblind` when the cleaned desc is empty (re-fetch
prioritization). Expected production dip ~744 rows → ~4,282 (stated).

**A8 (F11/F12) — hygiene.** ripple+mercury removed from FINTECH_GUARD
explicitly; token-list deltas documented (Delinea/Epic/value
propositions/product marketing/trust and agency added where measured
— dropped tokens listed); pin set rewritten to measured outcomes (F6);
count bases restated: fold 1,385 + skipped 291 + 37 already-live
re-verdicts = 1,713; BANK fold 165 rows → 76 leave / 89 re-pend;
PAYER 18 → 11 leave / 7 re-pend; C-S40-2 NONTECH count recomputed at
implementation time.

## The final pin set (S40 battery — measured outcomes)

1. fold membership: dell + hpe + tp-link + samsung + ripple + mercury
   → TECH_SEED; hp/epson/logitech/pure-storage/3m/samsung-family
   non-flips → NONTECH_SEED; zip-co-limited NOT in BANK_SEED.
2. desc-informed N3B: citi 'Citi Commerce, Product Lead' (desc:
   "commerce offerings ... cardmembers") → business_first bucket;
   barclays 'MarTech capabilities' desc → bank_tech_division keep.
3. pair rules: solo 'Global Clearing Platform' title → review;
   'Global Clearing Platform API' → tech keep; 'AML Agentic Solutions'
   → tech; 'Core Cash Fraud Prevention - Payments' → business;
   'agentic commerce industry strategy policy positions' → business.
4. SERP strip: 'Skip to main content' desc → graded as empty.
5. division rescue: hp 'Software Product Manager - HP Solutions' keep
   + hp 'Docks and Displays' bucket; mckesson 'AI & Analytics' rescue;
   7-eleven 'Group Digital Product Management' rescue.
6. jdblind: nontech deny with empty desc → reason ends '|jdblind'.
7. agency overlay: fold-STAFF row regrades to agency:repost (kept).
8. TP-guards: 2 known-good bank tech rows stay kept; G1B title at a
   TECH seed still gates (double-safety).
