# S47-E — the census bridge, Phase 1 (the measured slice)

> Task ID: S47-E · 2026-10-26 · DESIGN-S47 §4 + the v2 amendments
> (F8–F11). Every number on this page is recomputed by
> [`build_census_phase1.py`](build_census_phase1.py) from the two raw
> sources (the sibling canon CSLB master + the jsr industry harvest);
> the canon B3 numbers (233,427 / 118,773) are the **cross-check** and
> they verify exactly.

## 1. The coverage denominator — the honest statement

**Our harvest's 313 CA-located companies ≈ 0.13% of the 233,427
CLEAR+phone California licensed contractors (0.26% of the 118,773
hire-capable).** The aggregator net covers a rounding error of the
local employer universe — the census bridge's whole reason to exist.

| Quantity | Value | Recomputed from |
|---|---|---|
| Harvest kept rows | 14,877 | artifact `kept` (verified: head gate re-derived 6,416 = `headlined_raw`) |
| Head-lined unique roles (company×title) | 3,964 | artifact `headlined_unique` |
| Distinct companies (normed / raw strings) | **2,955 / 3,044** | `industry_sweep._company_norm` over the rolled set |
| CA-loc'd head rows (first-seen loc) | 400 | `st()` regex (cslb-match.py) |
| **Distinct CA companies — the numerator** | **313** | same norm, CA rows only |
| — upper bracket (any-location CA sighting) | 320 | rolled `locations` lists |
| — state-unattributed rows (caveat) | 74 | loc with no parseable state |

The review's F8 figure ("≈317 CA companies") sits inside the
313–320 bracket — same order, exact method differs (first-loc vs
any-loc attribution). **313 is our number** (the conservative
first-loc reading). The F8 amendment's other correction is folded: the
3,964 headline figure is ROLES, not companies; companies = 2,955.

| CSLB denominator (streamed from the 18MB master, 245,545 rows) | Value |
|---|---|
| Total licenses in master | 245,545 |
| CLEAR status | 233,668 |
| Phone-bearing (any status) | 245,291 (99.90%) |
| **CLEAR + phone (the canon pool)** | **233,427** ✓ canon |
| **Hire-capable (WC-reported)** | **118,773** ✓ canon |
| Person-shaped sole owners | 86,348 (37% — the join ceiling) |
| C-20 HVAC membership (all / hire-capable) | 11,644 / 11,632 |
| C-36 Plumbing membership | 17,591 / 8,584 |
| D-* limited-specialty membership | 20,185 / 13,332 |

### The name-join caveat (stated as S44-R2 measured — the join is a WEAK instrument)

Any harvest↔CSLB name-join is capped twice (both S44-R2 measurements,
sibling `s43-r2-design-s44-review.md`):

1. **The ~60% trade-name ceiling**: 86,348 of 233,427 CLEAR+phone
   licenses (37%) are person-shaped sole-owner records (name+address+
   phone of a person, "DOCKERY RANDALL MARK") — they can essentially
   never match a harvest trade-name, capping the join at ~63% (~60%
   as S44-R2 framed it).
2. **The ~7% observed join**: with the full normalization stack, the
   harvest↔CSLB join measured ~7% (S44-R2 §5: "the join hits ~7%") —
   the CSLB-first pool is by construction mostly NOT in the harvest's
   company dictionary.

So: the coverage fraction above is a **lower-bound-flavored
estimate** (the numerator's distinct-CA-company count is solid; the
name-join can only under-count if used in reverse), and any
name-join-derived stat must be reported with both ceilings.

## 2. The vendored 200-company slice (`cslb_slice_200.json`)

The board-seed slice: **C-20 (HVAC) + C-36 (Plumbing) + D-\*
(limited specialty, any bare-D code)** — F10's correction (the design's
"C-10 plumbing" was wrong; C-10 is electrical) — in the **10 CA
counties with the most head-lined roles in our harvest**. County
derivation: the harvest carries city-level locs only, so a
**city→county majority map was built from the CSLB master itself**
(1,393 cities); it maps 397/400 CA rows (the 3 misses are the
`CA, USA` no-city rows).

Top-10 counties (harvest-bridged): Los Angeles (101 roles), San Diego
(41), Orange (38), Santa Clara (37), Sacramento (27), San Bernardino
(27), Solano (16), San Francisco (14), Contra Costa (13), Fresno
(12). Cross-check: CSLB's own top-10 differs in 3 places (has
Riverside/Alameda/Ventura instead of Solano/San Francisco/Fresno) —
the harvest slice skews Bay Area + Fresno; we keep the
harvest-derived list (the slice exists to seed boards where our
harvest already proves demand).

**Selection** (27,313 CLEAR+phone candidates in those counties):
hire-capable preferred (WC proxy) → ranked by **hiring-signal
substitute** (see honesty note) → trade quotas 70/70/60 → county
quotas proportional to harvest role shares (largest-remainder).

- Composition: **70 C-20 + 70 C-36 + 60 D-\***; all 200 are CLEAR,
  phone-bearing, hire-capable (WC-reported), Corporation org-form —
  the all-Corporation outcome is the direct consequence of the
  ranking (org-form is rank 0 after hire-capable), documented, not
  curated.
- County spread: LA 63, San Diego 25, Orange 23, Santa Clara 23,
  Sacramento 17, San Bernardino 17, SF 9, Solano 9, Contra Costa 8,
  Fresno 6.
- Fields: license_no, business_name, personnel_count, city, county,
  state, zip, phone, license_class, status (+ classes, hire_capable,
  business_type, wc_type — all public CSLB license-record fields; no
  street address, no PII beyond the public record).

**Honesty note — `personnel_count` is `null` everywhere.** The CSLB
master carries no personnel data (CSLB publishes a separate
personnel file, not harvested — B3 synthesis §"who runs each
office"). The task's "personnel_count ≥ 1, prioritize descending" is
substituted by the documented proxy stack: (a) the WC hire-capable
cut (the canon B3 has-employees signal — exactly the "≥1 employees"
gate), (b) org-form class (Corporation > LLC > Partnership/JV > Sole
Owner — the establishment signal), (c) classification breadth (the
S44-R2 "dual-class shop is the bigger shop" finding).

**Freshness (F8's ≤60d rule):** master's own LastUpdate max =
2026-10-22 (canon census `generated` matches); vendored 2026-10-26;
**re-vendor by 2026-12-21** at the latest (the canon master refresh
is the driver; the slice follows it).

## 3. Domain curation, top 50 (`cslb_domains_50.json`)

The top 50 of the 200 by the same ranking →
**35/50 domains found (30 HIGH + 5 MEDIUM confidence), 15 null**
(null is a fine value; no name-pattern guessing). Method (F8: the
name→domain step does NOT exist in-repo — this is the bounded
manual/LLM-assisted curation):

- Round 1: one web search per company (`"<business name> <city> CA"`)
  — 50 queries, raw evidence in `r1.json`.
- Round 2 (the unresolved 14 only): refined queries — 14 queries,
  raw evidence in `r2.json` (total ≤ the 2–3/company budget).
- Verification: every recorded domain's root page fetched and checked
  for name + city/zip/trade tokens (`verify_domains.sh`,
  `domain_verify_list.txt`); two candidate domains were **rejected on
  verification** (dashconstruction.com = a Texas remodeler;
  timelessdevelopmentcorp.com = a Chicagoland remodeler — the same
  name, different companies → null).
- The search engine: this sub-agent has no literal `WebSearch` tool —
  the equivalent used is the z-ai-web-dev-sdk `web_search` function
  (driven by `domain_curation.mjs`), which returns ranked results
  (url/name/snippet) — the same evidence class the task specified.
- MEDIUM entries carry explicit caveats (e.g. reyeselectric.com's
  legal name is "Reyes Electrical Contractor, Inc." vs the CSLB's
  "Reyes Engineering Corp", same Glendale 91201; kolinklein-
  construction.com is "Kolin Klein Construction", LA — plausible but
  address-unverified).

Yield by trade (of the 50): C-20 22/27 found, C-36 3/9, D-* 10/14.
The nulls are the directories-only class (buildzoom/bluebook/yelp
surfaces, no own site) — consistent with the B4 §4 SMB read: the
smaller the shop, the less likely a website at all.

## 4. Harvest cross-match + board-seed candidates

`_company_norm` (the repo's own rollup normalizer) + exact-string
match, against the harvest's 2,955 distinct companies:

- **4 of the 200** already appear in the harvest: SOUTHLAND
  INDUSTRIES, MURRAY COMPANY, ALCAL SPECIALTY CONTRACTING, SWINERTON
  BUILDERS — i.e. the four largest mechanical GCs in the slice; the
  aggregator net catches exactly the big end. **1 of the top-50**
  (Swinerton) is a match.
- **`board_seed_candidates.json`: 34 companies** = the domain-bearing,
  non-harvest-matching set (29 HIGH + 5 MEDIUM) — the
  `ats_directory`/`board_probe` discovery queue. **board_probe is NOT
  run here** (Phase 1 only emits the queue): C-20 22 / D-\* 9 / C-36
  3, spread over 8 counties.

## 5. Files

| File | What |
|---|---|
| `build_census_phase1.py` | the re-runnable builder (no network; recomputes every number above) |
| `cslb_coverage_denominator.json` | the coverage fractions + both cuts + the canon cross-check + the county bridge detail |
| `cslb_slice_200.json` | the vendored slice (freshness-stamped) |
| `domain_curation_targets_50.json` | the top-50 manifest (input to curation) |
| `cslb_domains_50.json` | the 50 domain judgments (domain/null, evidence URL, confidence, note) |
| `board_seed_candidates.json` | the 34-candidate discovery queue |
| `domain_curation.mjs` + `q1/q2/r1/r2.json` + `verify_domains.sh` + `domain_verify_list.txt` | the curation driver + the raw search-evidence trail |

## 6. Next actions (out of Phase-1 scope)

1. Run `board_probe` over the 34 candidates' domains (the loop's
   final leg: census slice → domain → ATS board → board-watch).
2. The follow-on census denominators (Phase 2+): DCA Box 35 boards
   (3.9M license rows, the NON-construction home-services universe),
   Socrata NAICS-coded city rolls.
3. Extend the domain-curation class to the remaining 150 of the 200
   (the 35/50 ≈ 70% yield suggests ~140 domains for the full slice).
4. The `smbSignal` seam (B4 §4): wire the cross-match as a
   `cslb_match`/`unknown_local` company_key class at emit time.
