# S36-R2 — Adversarial review: §2 role taxonomy + §4 dedup/identity (DATA-QUALITY)

> **Reviewer**: S36-R2 (adversarial, taxonomy + data-quality focus)
> **Design under review**: `DESIGN-S36.md` v1 (§2.1 role family grammar, §2.2
> G1-G3 gates, §2.3 seniority, §2.4 dedup key, R2/R5)
> **Evidence base**: all claims below are machine-tested — a throwaway harness
> (kept out of the repo, at `/home/z/s36_r2_harness.py` during the session,
> deleted after) driving: (a) the 40-title adversarial list from the review
> brief, (b) the **live bundle** (`public/data/jobs.json`, 8,083 rows → 526
> distinct product-substring titles across 66 companies), (c) the repo's own
> existing machinery (`ingest/jobsearch/categorize.classify_tier`,
> `reposts.role_fuzzy_match`, `dedup.normalize_job_title` /
> `calculate_similarity`, `reposts.SENIORITY_TOKENS`).
> **Verdict**: **AMEND** — see §V. Four P0 contract defects, each with a
> tested amendment; nothing requires a new live probe round.

---

## 0. What the existing machinery actually says (the consistency baseline)

Before attacking §2, the baseline the campaign must not silently contradict:

- **`ingest/jobsearch/categorize.py::classify_tier`** — the repo's
  seniority classifier (T2 lineage, ported + test-pinned): tiers
  `intern | entry | mid | senior`, **leftmost marker wins**, weight breaks
  same-offset ties. Markers: `chief/vp/vice president/director/principal/
  staff/lead/senior/sr/head of` → senior; `ii` → mid; **`iii/iv/v` → senior;
  `i` → entry**; `l4/l5` → mid, `l1/l2` → entry; `entry/associate/junior` →
  entry; guards: "Associate Director/VP/…" → senior (guard a), "Intern
  Program Director" → senior (guard b). **Exported as `experience_level`**
  to the facet-01 consumer (`export.py` L22-24). DESIGN-S36 never mentions it.
- **`reposts.py` / `corroborate.py::SENIORITY_TOKENS`** — `{junior, mid,
  middle, senior, staff, principal, lead, head, chief, associate, intern,
  entry}` with `SUB_BASELINE_SENIORITY = {associate, junior, entry, intern}`.
  Doctrine (#2009 lineage): a senior/non-senior title pair is a **different
  req**; a lone sub-baseline qualifier on one side is a level disagreement.
  This is the repo's dedup-identity semantics for seniority.
- **csv-v2-spec (#44-49)** — the "banding" columns are **DOL H-1B/LCA WAGE
  bands**, not levels: join is "level-code-free token SET", "DOMAIN
  conditioning outranks LEVEL conditioning", and the shipped band is "the
  POOL's distribution, **level-mixed**" (spec §7). Live bundle: 1,762 rows
  banded (NVIDIA 764, bytedance 301, openai 176, netflix 173, …).
- **`public/data/jobs.json`** — the bundle ships **no tier/seniority
  column** (fields verified) but **does** ship a board-reported family
  column: `jobFamilyGroup` ('Product' ×42, 'Product Management' ×18,
  'Marketing' ×54, 'Product Design' ×5, 'Operations' ×31 … over the 569
  product-substring rows).
- **`dedup.py`** — the repo's merge doctrine: title>90 AND employer>85 →
  **merge, first-non-null wins** ("near-duplicates … are MERGED into one
  enriched listing, not dropped").

**Conclusion for §2.3**: there is no shipped seniority column to literally
reuse, but there IS a shipped seniority *classifier* + seniority-agreement
identity doctrine. §2.3 as written forks both (§ P0-3).

---

## 1. §2.1 IN-family grammar — the grammar is positional-ambiguous (P0-1)

The design text — "title matches `product` + `manager|management|owner|lead|
director|vp|head` grammar, OR the compound forms" — admits two readings. I
implemented and measured both against the 526 distinct corpus titles:

| reading | rule | corpus matches | comment |
|---|---|---|---|
| **V1 loose** | `\bproduct\b … \b(nouns)\b` in either order | 247 | admits function-family false positives |
| **V2 adjacency** | product adjacent to role-noun / X-of-product / compound list | 162 | **V2-only = 0** — strictly a subset of V1 |

**The two readings disagree on 85/247 = 34% of the product-word population.**
A third of the campaign's yield depends on an unstated parse. The damage
zone (V1-only, both real FPs and real PM shapes live there):

- **V1 false positives** (must be OUT, loose reading admits them):
  `Director, Product Legal (EmFi & Payments)`, `Associate Director, Talent
  Acquisition (Product & Design)`, `Head of Product Design`, `Creative &
  Product Design Director`, `Senior Product Security Engineer`, `Director,
  Server CPU Product Architecture`, `New Product Introduction (NPI) Sourcing
  Manager` — all *live bundle rows*.
- **V1/V2 legitimate forms** (must be IN, adjacency reading drops them):
  `Senior Manager, Product`, `Manager, Product Marketing - Member
  Experience`, `Senior Manager, Product - Residential HVAC`, `Sr Manager,
  Product Line Cost`, `AI/HPC Product Line Manager`, `Storage Product Line
  Manager` (PLM form), all ~40 PMM titles (see P1-3).

Adversarial-list results (V1 / V2):

| title | V1 | V2 | correct family |
|---|---|---|---|
| Product Manager II / , Payments / (Remote) / III / I | ✓ | ✓ | pm |
| Product Owner - Scrum / Technical Product Owner | ✓ | ✓ | pm (but see P1-3) |
| **Senior Manager, Product** | ✓ | **✗** | pm |
| **Manager, Product Management** | ✓ | ✓ | pm |
| **Product Mgr / Prod Mgr** | **✗** | **✗** | pm / reject (P0-2) |
| **PM II / Group PM / Sr PM, Platform / Distinguished PM / Staff PM / Principal Group PM** | **✗** | **✗** | pm (P0-2) |
| **Product GM, Spend** (live airwallex row) | **✗** | **✗** | pm, director+ |
| Product Manager, Retail Banking | ✓ | ✓ | pm (P1-1 G1 fires wrongly) |
| Senior Category Manager / Merchandising Product Analyst | ✗ | ✗ | other/adjacent (G1 case, P1-5) |

### Proposed amendment — position-aware grammar (tested)

Order matters: **function-adjacency redirect runs FIRST**, then the PM core.

```python
# Step 1 — REDIRECT: "product <function>" (or "product & <function>") adjacency
#           → that function's family. Function words in the TAIL after a comma
#           are DOMAIN, not function (see test evidence below).
REDIRECT = [
  (r"\bproduct\s*(?:&|and|,)?\s*(?:marketing|marketer)\b",                       "adjacent"),
  (r"\bproduct\s*(?:&|and|,)?\s*(?:operations|ops)\b",                           "adjacent"),
  (r"\bproduct\s+analys(?:t|ts)\b|\bproduct\s+analytics\b",                      "adjacent"),
  (r"\bproduct\s+program\s+manager\b|\btechnical\s+program\s+manager\b",         "adjacent"),
  (r"\bproduct\s*(?:&|and|,)?\s*(?:legal|counsel|security|sales|engineering|"
   r"talent|recruit(?:ing|er|ment)|acquisition|design(?:er)?|finance|quality|"
   r"test(?:ing|s)?|safety|integrity|reliability|communications|comms)\b",        "other"),
]
# Step 2 — PM CORE: product adjacent to role head (with abbreviation forms),
#           explicit count-noun bridge, noun-first reversed, X-of-product
PM_CORE = r"""
  \b(?:product|prod)\s*,?\s*(?:mgr\b|managers?|management|mgmt\b|owners?|
     leads?|directors?|gm\b|general\s+managers?)            # Product Manager/Mgr/GM
| \bproduct\s+(?:line|segment|platform|portfolio)\s+manager\b  # Product Line Manager
| \b(?:managers?|directors?|heads?|vp|vice\s+president|leads?)\s*,?\s*
     (?:of\s+)?\s*product(?:\s+management)?\b                # Manager, Product (Mgmt)
| \b(?:director|vp|vice\s+president|head)\s+of\s+(?:product|pm)\b
| \bGPM\b|\bgroup\s+product\s+manager\b
"""
```

**Why redirects must be positional (evidence)**: my first attempt poisoned
function words *anywhere* in the title and it killed five real PM rows —
`Senior Product Manager, Identity & User Security`, `Staff Product Manager,
Embedded Finance`, `Product Manager - Content Finance` (netflix),
`Product Manager, Ads (Billing and Finance)`, `Product Manager, Financial
Engineering` — all PMs whose *specialization tail* is a finance/security
domain. Positional adjacency fixes all five while still excluding
`Director, Product Legal`, `Head of Product Design`, `Associate Director,
Talent Acquisition (Product & Design)`, `Product Security Engineer`,
`Product Finance …`, `Product Quality Engineer`.

**Measured result on the 526 corpus titles**: `pm` 171 · `adjacent` 51 ·
`other` 304, with every adversarial trap in the brief resolved except the
bare-PM class (P0-2). Residual noun-first FPs (4 corpus rows, P2-5):
`GRC Program Manager, Product Lifecycle Assurance`, `Administrative
Assistant, Product Management`, `Manager, Product & Technology Editorial
Communications`, `Manager, Product Development Engineering - HBM` — add an
assistant/specialist head-deny + a product-development redirect and pin.

**Additions over §2.1 as written** (each with corpus or adversarial
evidence): `mgr`/`mgmt` abbreviations (`Product Mgr` brief case; live row
`Sr. Specialist, Mobile SW Product Mgmt.`), `GM / general manager`
(`Product GM, Spend` — live airwallex row), `product (line|segment|
platform|portfolio) manager` (3 live rows), noun-first `Manager/Director/
Head, Product …` (≈10 live rows), colon separator (`North America Product
Manager: Localization & GTM Strategy` — live row). **Reject** `prod mgr`:
"prod" is the production-manager collision surface (the design's own
`\bproduct(ion)?\b` word-boundary pin exists for exactly this class).

---

## 2. Bare-PM forms — a coverage hole the grammar cannot close (P0-2)

`PM II`, `Group PM`, `Sr PM, Platform`, `Distinguished PM`, `Staff PM`,
`Principal Group PM` match **no** product-word grammar variant (V1/V2/V4
all fail). Measured mitigation:

- **L0 (bundle) is safe**: census over the 171 pm-family corpus titles →
  bare-PM `0`, numerals `0`, `mgr` `0`, `sr` ×6, `gm` ×1. Board-layer titles
  are verbose. No L0 change needed.
- **L1-L3 (li/gj cards) are the exposed surface** — cards abbreviate
  (`Sr Product Manager`, and LinkedIn-guest titles in particular). Fix:
  **query-provenance family assignment** — a card whose title matches
  `\b(?:[A-Z][a-z]*\s)?(?:Sr\.?|Jr\.?|Staff|Principal|Distinguished|Group|
  Associate|Senior)?\s*PM\b(?:\s+(?:I{1,3}|IV|V))?\b` is family=`pm` **only
  when the layer's query for that card was a PM variant** (the sweep owns
  its queries, so provenance is free, deterministic evidence); carry
  `family_evidence=qp` so it is reviewable. Out-of-query bare PM
  (e.g. discovered on a "product marketing manager" query) → NOT pm.
- Pin the abbreviations in the core for non-bare cases: `Sr`/`Jr`/`Mgr`/
  `Mgmt` are unambiguous once the product word is present.

---

## 3. §2.2 gates

### G1 title-pattern (P1-1) — four markers are too blunt, tested

| title | G1 as written | G1 amended (below) | truth |
|---|---|---|---|
| Product Manager, Retail Banking | **FIRE (wrong)** | pass | fintech/bank PM |
| Product Manager, Google Play Store | **FIRE (wrong)** | pass | flagship tech PM |
| Product Manager, App Store | **FIRE (wrong)** | pass | tech PM |
| Product Manager, Amazon Store | **FIRE (wrong)** | pass | tech PM |
| Senior Product Manager, Retail Media | **FIRE (wrong)** | pass | adtech PM |
| Product Manager, Brand Safety | **FIRE (wrong)** | pass | adtech PM |
| Retail Product Manager, Store Operations | FIRE ✓ | FIRE ✓ | retail |
| Product Manager, Grocery Category | FIRE ✓ | FIRE ✓ | retail |
| Category Manager – Grocery | FIRE ✓ | FIRE ✓ | retail (but see P1-1b) |
| Merchandising Product Analyst | FIRE ✓ | FIRE ✓ | retail (if gates apply to adjacent — P1-5) |
| Product Manager - SKU Rationalization | pass | FIRE ✓ (needs `\w*` fix) | retail |

`retail`, `store`, `brand`, `SKU` are one-word markers firing on
domain/tech phrases. Amended (tested against the full table above):

```python
G1_AMENDED = r"""
  \b(?:grocery|categor(?:y|ies)|merchandis\w*|private\s+label|planogram|
     shelf|cpg|f&b|apparel|e-?commerce\s+merchandising)\b
| \bretail\b(?!\s+(?:banking|bank|finance|financial|fintech|services|tech|
     technology|media|commerce|partnerships))\b
| \b(?:store|brand)\s+(?:operations?|clusters?|formats?|manager|management)\b
| \bbrand\s+(?:manager|management)\b
| \bskus?\s+rationaliz\w*|\bsku\s+count\b
"""
```

(n.b. my first amended draft had `\bskus?\s+(?:rationaliz|count)\b` — the
trailing `\b` fails inside "rationalization"; use `rationaliz\w*`.)

**(P1-1b) Accounting bug**: "Senior Category Manager" and "Category Manager
– Grocery" never reach G1 — they are `family=other` (no product word), so
they die in the §2.1 OUT bucket with the dropped-verdict counter, NOT in
`dropped-by-nontech.csv`. The design's G1 example set conflates the two
sinks. Three sinks need separate, envelope-visible counters:
`family_other` (title never PM), `nontech_gate` (G1/G2/G3), `dedup_merge`.

### G2 company-sector (P2-6) — JD-marker list too weak

`stakeholders`, `platform`, `OKR` are common in retail PM JDs. Split:
**STRONG** = `roadmap | user stories | A/B test | APIs | SaaS | sprint`;
**WEAK** = the rest. Require strong≥1 or weak≥2, AND zero retail markers
(they already exist in the G2 list). "Product Manager - Payments" @ Stripe
(census company) → keep, no JD needed. @ Chase → G2(b) miss → JD markers →
strong markers present → keep with `sector_evidence=jd` (correct per
design, R2 already flags the weaker evidence; banks/insurers are the
systematic population — see P1-2).

### G3 sector-known-bad (P1-2) — company-level denial is too blunt; proposed mechanism

"Walmart Global Tech" has real digital PMs; "Digital Product Manager" @
Walmart dies under G3-as-designed. Replace the flat deny with a
**three-layer override**:

1. **Sub-entity allowlist (org-string evidence)**: aggregator cards carry
   the division in the org/company string — `Walmart Global Tech`, `Walmart
   Connect`, `Kroger Technology`, `Target / Roundel`, `JPMorganChase
   Technology`. A deny-list entry becomes `(company, [division patterns])`;
   a card matching a division pattern bypasses the deny, keeps
   `sector_evidence=division` (a NEW, STRONGER evidence class than `jd`).
2. **JD-marker override** (fallback for cards without division strings):
   ≥1 STRONG tech marker AND zero retail markers → keep with
   `sector_evidence=jd` — the G2 evidence mechanism, extended to override
   G3 rather than only rescue G2-unknowns.
3. **Triage loop**: G3 seeds from G1-hit triage (already designed — good);
   extend so triage can *promote* a company to a division-allowlist entry.
   `dropped-by-nontech.csv` stays the review trail for every G3 drop
   (fail-loudly, not silent).

This keeps the grocery-store PM flood out (the deny still fires on
plain "Walmart" org strings with retail JDs) while admitting Global Tech.

---

## 4. §2.3 seniority (P0-3) — mis-tiers + an undocumented fork of `classify_tier`

### Measured mis-tiers of §2.3-as-written (ordered, first-match-wins)

| title | §2.3 as written | existing `classify_tier` | proposed | industry truth |
|---|---|---|---|---|
| **Group Product Manager, Plans Innovation** (live row) | **mid** | **mid** (gap too) | senior | senior/staff band (Google GPM) |
| **Group Product Manager, Title Launch Management** (live row) | **mid** | **mid** (gap too) | senior | senior/staff band |
| **Product GM, Spend** (live row) | **mid** | **mid** (gap too) | director+ | GM band ≥ director |
| Product Manager III | **mid** | senior ✓ | senior | senior (numeral III) |
| Product Manager I | **mid** | entry ✓ | junior | junior (numeral I) |
| Distinguished PM | senior ✓ | **mid** (gap) | senior | senior+ (above principal) |
| Product Manager II | mid ✓ | mid ✓ | mid | mid |
| Entry Level Product Manager / Product Manager, Entry | junior ✓ | entry ✓ | junior | junior |
| Associate Director, Product | director+ ✓ | senior (guard a) ✓ | director+ | director+ |
| Staff PM / Principal Group PM / Distinguished | senior ✓ | senior ✓ (bare forms out of family, P0-2) | senior | senior |

Root causes: rule 2's marker list omits `group` (so GPM — an §2.1 IN-family
form and an §2.4 query variant — tiers as **mid**; the rule-1 phrase
"GPM-group staff" is garbled and cannot be implemented as written), omits
`GM`, and has no numeral rules at all.

### The fork (consistency finding #6)

§2.3 introduces tier names `director+ / senior / mid / junior` and cut
points that contradict the repo's shipped classifier
(`intern/entry/mid/senior`, leftmost-marker, guards, numerals II/III —
`experience_level` export consumer) **without citing it**. And it
contradicts `reposts.py`'s seniority-agreement doctrine in spirit: that
code treats `senior` vs non-`senior` as *different reqs*; the campaign must
not re-rank the same title differently in two subsystems.

**Recommendation (measured)**: implement §2.3 as
`classify_tier(title)` (reuse — battle-tested engine + both guards) **+ a
thin PM overlay**:

```python
def pm_seniority(title):                       # ordered, first match wins
    if re.search(r"\b(?:chief\s+product\s+officer|cpo|president,\s*product)\b", t, re.I):
        return "director+"                     # exec band
    if re.search(r"\b(?:vp|vice\s+president)\b", t, re.I):
        return "director+"
    if re.search(r"\bdirector\b|\bhead\s+of\b", t, re.I):
        return "director+"                     # Associate Director guard = classify_tier guard (a)
    if re.search(r"\bGM\b|\bgeneral\s+manager\b", t):
        return "director+"                     # Product GM (airwallex row)
    if re.search(r"\b(?:distinguished|principal|staff|group\s+product\s+manager|gpm)\b", t, re.I):
        return "senior"                        # GPM + distinguished = classify_tier patch
    if re.search(r"\b(?:senior|sr\.?)\b", t, re.I):
        return "senior"
    if re.search(r"\b[a-z]{2,}[\s-](?:iii|iv|v)\b", t, re.I):
        return "senior"                        # numeral III — classify_tier parity
    if re.search(r"\b(?:product|pm)\s+lead\b|\blead,?\s*(?:product|pm)\b|\blead\s+product\b", t, re.I):
        return "senior"                        # bare-lead pin (§2.3 already notes)
    if re.search(r"\b[a-z]{2,}[\s-]i\b|\b(?:l1|l2)\b", t, re.I):
        return "junior"                        # numeral I — classify_tier parity
    if re.search(r"\b(?:junior|jr\.?|entry(?:\s+level)?|intern(?:ship)?|apm|"
                 r"new\s+grad|graduate(?:\s+(?:program|scheme))?)\b", t, re.I):
        return "junior"                        # intern folds to junior — PIN the fold
    if re.search(r"\bassociate\b", t, re.I):
        return "junior"                        # APM junior / Associate Director handled above
    return "mid"
```

**Corpus validation (171 pm-family distinct titles)**:
§2.3-as-written `mid 97 / senior 61 / director+ 11 / junior 2` →
proposed `mid 94 / senior 63 / director+ 12 / junior 2`
(`classify_tier` baseline: `mid 97 / senior 72 / intern 2`). The proposed
rule set vs `classify_tier` has **zero disagreements beyond the two
documented naming folds** (director+↔senior, junior↔entry/intern) and
fixes the same 3 GPM/GM rows `classify_tier` also mis-tiers. The fork is
therefore *cheap to close*: one overlay module + a documented
mapping note, instead of a second classifier.

**H1B-band interaction (brief question #6, answered)**: no contradiction
with the *join* — the banding columns are wage distributions over
level-mixed pools (spec §7), so a `junior` PM row showing a senior-looking
`h1bWageP50` is expected, not drift. But the roles view MUST label the
wage bands "pool distribution, level-mixed (see h1bMatchTitle)" or it will
read as a seniority contradiction in the UI. And reuse, don't re-derive:
bundle rows already carry `jobFamilyGroup` (board-reported family) — the
L0 projection should ship it as corroborating family evidence
(`family_evidence=board_family`), e.g. the 54 'Marketing' rows that are
PMM-adjacent.

---

## 5. §2.4 dedup key (P0-4) — fails the canonical cross-layer collision

Tested with the repo's own normalizer on the brief's exact case
(li card "Senior Product Manager" vs gj card "Sr Product Manager —
Payments", same company, same day):

```
design key:  ('senior product manager', 'stripe', '2026-10-14')
          vs ('sr product manager — payments', 'stripe', '2026-10-14')
EQUAL? False → same req counted TWICE (overcount)
```

- `dedup.calculate_similarity` (fuzzy): **44%** — far under the repo's 90
  threshold. The repo's own fuzzy dedup also misses it.
- `reposts.role_fuzzy_match`: **False** — correctly so by its own lights
  (shared tokens `product, manager` are all BASELINE; `payments` is
  one-sided specialization; and `seniority-set` {senior} vs {} … passes the
  seniority check, then fails the baseline rule). Both existing matchers
  *refuse* this merge for repost-detection reasons — but the campaign has
  different intent: cross-layer granularity collapse, not repost identity.
- The design (R4) specifies layer priority only for **posted-day** conflicts;
  title-granularity conflicts are unaddressed, and day-bucket equality is
  itself fragile (aggregator propagation lag: li "2 days ago" vs gj
  "3 days ago" → different ISO buckets → overcount even for identical
  titles).

### Proposed merge contract (tested)

**Two-stage key, MERGE-not-drop** (the repo's `dedup.py` doctrine):

1. **Intra-layer**: exact `(normalized title, companyKey, posted-day)` —
   no tolerance (same layer posting both a generic and a specialized PM
   title = genuinely different reqs; this is also `role_fuzzy_match`'s
   specialization doctrine).
2. **Cross-layer only** (different layer, same companyKey): collapse on
   `title_core` + **±1-day bucket tolerance**:

```python
def title_core(title):
    t = normalize_job_title(title)                    # repo normalizer
    t = re.split(r"\s+[-–—]\s+|,\s+|\(|\s+—\s*", t)[0]  # strip specialization TAIL
    t = re.sub(r"\bsr\.?\b",  "senior", t, flags=re.I)  # abbrev expansions —
    t = re.sub(r"\bjr\.?\b",  "junior", t, flags=re.I)  # seniority tokens SURVIVE
    t = re.sub(r"\bmgr\b\.?", "manager", t, flags=re.I) # (senior≠non-senior =
    t = re.sub(r"\bpm\b", "product manager", t)         #  different req, #2009)
    return re.sub(r"\s+", " ", t)
```

`title_core("Senior Product Manager") == title_core("Sr Product Manager —
Payments") == "senior product manager"` → merge (fuzzy sim 100). The
seniority tokens are deliberately *kept* in the core so "Senior PM" vs
"Product Manager" never merge (the repo's seniority-agreement doctrine).
`PM → product manager` expansion is only sound inside the pm-family sweep
(query-provenance context, P0-2) — never in the generic pipeline.

**Conflicting-field merge table** (the brief's question — merge, never
drop; L4 > L1 > L3 > L2 priority is already R4's order and is the right
one, since L4 = the company's own board):

| field | rule |
|---|---|
| title (display) | priority-layer title (L4 board title = ATS truth) |
| company | priority layer (board canonical name) |
| postedOn | **earliest** day across members (the bundle's `earliestEvidenceDate` doctrine — first sighting, not the freshest card) + `postedOnSource` |
| location | most-specific wins: L4 detail > gj card > li card (li city-level) |
| description | longest (gj carries full JD, li cards carry none) — first-non-null spirit |
| link/apply URL | priority layer |
| family / seniority | **recomputed from the canonical (priority-layer) title**; count `seniority_conflicts` in the envelope |
| provenance | both raw titles + both layers recorded on the merged row (review trail) |

Envelope additions: `dedup_merges`, `dedup_day_delta_histogram`,
`seniority_conflicts`, `title_conflicts`. Cap day tolerance at ±1 (±2
starts merging genuinely-distinct same-week reqs; measure the histogram
first and widen only on evidence).

---

## 6. Adjacent set (brief question #2) — right core, missing closure, five rejections

**Keep**: PMM, TPM, product ops, product analyst — all real populations in
the corpus (51 distinct adjacent titles; PMM alone ≈ 40, dominated by
netflix/openai/airwallex rows). Add `product program manager` /
`product marketer` forms (live: `Product Marketer, T:0`, `Product Program
Manager`).

**Close the set with role nouns (tested)**: the loose form
`product marketing` admits `Product Marketing Specialist` (design says
specialist is OUT), `Product Marketing Engineer`, `GRC Program Manager,
Product Lifecycle Assurance` (compliance!). Closure
`product marketing (manager|lead|director|marketer|assistant manager)` +
`head of product marketing` + `product (operations|ops) (manager|lead)` +
`product analys(t|ts)` → 50 loose matches → **42 closed**, 8 leaks listed
in the harness output. `program manager, product` as a bare adjacent form
should be dropped from the set (it is the GRC-leak surface; TPM covers the
real population).

**Reject from adjacent** (owner said "consider" — consideration done):
`Business Analyst`, `Project Manager`, `Delivery Manager`, `Agile Coach`,
`Chief of Staff`. Rationale: they are delivery-method/exec-ops roles, not
product-building roles; each would need its own query variants (§2.4
budget) and pollutes the seniority facet counts (a "Senior Project
Manager" row reads as a senior PM-family hit in every facet but the
family one). The adjacent *flag* (toggle-off in one click) is the right
home for genuinely product-side judgment calls (PMM/TPM/ops/analyst);
adding non-product families makes the toggle mean "maybe-relevant" instead
of "adjacent product role". If the owner later wants CoS-at-tech-companies,
it enters via triage, not via v1 ingest.

**Product Owner contradiction (P1-3)**: §2.1's grammar puts `owner` in the
IN family ("Product Owner" = pm) but §2.4 lists "`product owner`
(adjacent-gate)". Pin ONE. Recommendation: **family=pm** (PO is the
product-side role in agile shops; "Product Owner - Scrum" and "Technical
Product Owner" both parse IN; live corpus row `Sr Product Owner`). Update
§2.4's annotation, keep the query variant.

---

## 7. Findings register

### P0 (contract defects — amend before implementation)

- **P0-1** §2.1 grammar is positional-ambiguous: loose vs adjacency
  readings disagree on **85/247 (34%)** of corpus product-word matches;
  loose admits `Director, Product Legal`, `Associate Director, Talent
  Acquisition (Product & Design)`, `Head of Product Design` (live rows);
  adjacency drops `Senior Manager, Product` + ~10 real forms + all PMM.
  Fix: position-aware grammar (§1) — function-adjacency redirect FIRST,
  then PM core with noun-first + count-noun-bridge + abbreviations.
  Function poison must be positional, never anywhere-in-title (kills 5
  real PM rows otherwise — tested).
- **P0-2** Bare-PM forms (`PM II`, `Group PM`, `Sr PM, Platform`,
  `Distinguished PM`, `Staff PM`, `Principal Group PM`) match no grammar
  variant. Fix: query-provenance family assignment (`family_evidence=qp`)
  for L1-L3 only; L0 census shows zero bare-PM rows (no impact).
- **P0-3** §2.3-as-written mis-tiers GPM→mid (2 live rows), `Product GM`→
  mid (1 live row), `PM III`→mid / `PM I`→mid (numeral rules absent), and
  forks the repo's `classify_tier` contract undocumented. Fix: ordered rule
  table (§4) implemented as `classify_tier` + PM overlay — measured zero
  non-naming disagreements on the 171-title corpus.
- **P0-4** Dedup key `(normalized title, company, posted-day)` fails the
  canonical cross-layer collision (tested: overcount; `role_fuzzy_match`
  and `dedup.py` fuzzy both decline it by design) and day-bucket equality
  is propagation-lag-fragile. Fix: two-stage merge contract (§5) with
  `title_core` + ±1-day tolerance, cross-layer only, field merge table,
  envelope conflict counters.

### P1 (design amendments)

- **P1-1** G1 markers `retail`/`store`/`brand`/`SKU` fire on fintech,
  app-store, adtech PM titles (tested table, §3). Amended pattern given.
  Plus: G1's doc examples conflate the `family=other` sink with the
  nontech-drop sink — three separate envelope counters required.
- **P1-2** G3 company-level deny is too blunt (Walmart Global Tech digital
  PMs). Mechanism: division-allowlist (`sector_evidence=division`) + JD
  strong-marker override + triage promotion loop (§3).
- **P1-3** §2.1 vs §2.4 contradiction on Product Owner (IN grammar vs
  "adjacent-gate"). Pin family=pm; adjacent set needs role-noun closure
  (loose form leaks Specialist/Engineer/GRC rows — 50→42 tested).
- **P1-4** Adjacent set additions/rejections (§6): add
  `product program manager`/`product marketer`; drop bare
  `program manager, product`; reject BA/PM/Delivery/Agile/CoS.
- **P1-5** Gates must be pinned to apply to **adjacent rows too**
  ("Merchandising Product Analyst" must die at G1; §2.2's "a row with a PM
  title" is ambiguous as written). G2 JD-marker list needs strong/weak
  split (stakeholders/platform are retail-JD words).

### P2 (should-fix)

- **P2-1** `rolefamilies.py` test pins must include: this review's 40-title
  adversarial table, the 5 positional-poison PM rows, the 4 noun-first FP
  rows, `Sr. Specialist, Mobile SW Product Mgmt.`, the colon separator
  row, `product(ion)?\b`, `Product GM`, `Product Line Manager`,
  `Digital Product Manager`, `Merchandising Product Analyst`, plus the
  seniority table rows (GPM/GM/III/I/Associate-Director).
- **P2-2** L0 should reuse `jobFamilyGroup` as `family_evidence=board_family`
  (54 'Marketing' PMM rows corroborate the adjacent split) instead of
  forking a second family classification silently.
- **P2-3** Roles-view UI must label the h1b wage bands as level-mixed pool
  distributions (spec §7) or they will read as contradicting the new
  seniority column.
- **P2-4** `probe_results.json` (the design's cited evidence base) is not
  in the repo — only the probe scripts are. Commit it (git-as-disk).
- **P2-5** Noun-first FP residuals (4 corpus rows) — assistant/specialist
  head-deny + `product development` redirect; pin.
- **P2-6** G2 JD-marker strong/weak split (details in §3).

### P3 (notes / judgment calls, pinned as-is)

- "Senior Manager, Product Management" is a people-leader band above
  senior PM at several companies — senior tier is acceptable; note in docs.
- "Product Policy Manager" / "Product Engagement Manager, User Operations"
  — judgment calls; default pm per grammar, pin the titles.
- My amended G1's `rationaliz\w*` fix (draft `\b` bug) — noted honestly.
- R5 (bundle detail-title as L0 source) — acceptable for v1; the
  `jobFamilyGroup` reuse (P2-2) partially compensates.

---

## V. Verdict

**AMEND.** The layer architecture, budgets, envelope, and L4 onboarding
design are sound and untouched by this review. But §2 is the
load-bearing contract and it currently cannot be implemented as written:
the family grammar is ambiguous at the 34%-of-population scale (P0-1), the
seniority table mis-tiers its own IN-family forms (P0-3), the dedup key
fails the design's own R4 example (P0-4), and the bare-PM abbreviation
surface is uncovered (P0-2). Every amendment above is drop-in and
corpus-tested against live bundle rows; no new live probes are required
(G1/G3 validation remains a live-sweep milestone as already planned).
One more design revision folding P0-P1 + the pinned test table, then
FINAL-APPROVE.

*— S36-R2, 2026-10-14. Harness: throwaway, /home/z (not committed); all
numbers reproducible from jobs.json + ingest/jobsearch.*
