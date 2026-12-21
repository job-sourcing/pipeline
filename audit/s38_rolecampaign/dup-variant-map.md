# S38-C4 — Residual-dup variant map (roles:pm sweep)

Task: measure the sweep's 1,144-row residual-dup bucket (rows sharing
`title_core` + loc-prefix — role_sweep.py L1360-1370, the
`residual_dup_est` counter), adjudicate the TRUE same-employer
company-name variants behind it, propose the concrete variant map in
the sweep's `_company_key(company, existing)` format, and estimate the
post-map residual count. Companion invariant check: duplicate ids.

- Input: `audit/s38_rolecampaign/fp_rows_v2.csv` — 2,616 kept rows
  (id, title, company, companyKey, loc, source, …). `companyKey` ==
  sweep slug of `company` on 2,607/2,616 rows; the 9 exceptions are
  L0 board rows carrying bundle-issued alias keys (riotgames→
  riot-games ×3, faradayfuture→faraday-future, "Bitdeer Technologies
  Group"→bitdeer) and 3 empty-company rows keyed `unknown` (jooble/
  careerjet) — consistent with the runtime-empty variant map.
- Layer/posted join: `ingest/data/ui/roles-pm.json` (2,616 rows,
  positional 1:1 with the CSV on id/title/company/loc/source — 0
  mismatches) supplies `layer` + `postedOn` so the merge simulation
  below runs the sweep's real rules, not a proxy.
- Script: `s38c4_dup_audit.py` (workspace copy; repo untouched).
  Re-runnable: `python3 s38c4_dup_audit.py`.

## 0. Headline

- Residual bucket verified: 2,616 rows − 1,472 unique
  `(title_core, loc-prefix)` pairs = **1,144** residual rows.
- **The bucket is ~93% NOT duplicate rows.** Decomposition of the
  1,144 (each residual row compared to prior rows of its own group):
  - **A — same employer under a different raw companyKey (the variant
    map's target): 28 rows (2.4%)**
  - **B — same employer, same raw key (merge rules blocked): 345 rows
    (30.2%)** — of which only **72** have an identical raw title
    (true same-job candidates); **273** are `title_core` collapsing
    *different* jobs of one employer (bjak "TPM – AI Finance" vs
    "TPM – AI Neobank"; okta's 5 specializations; jobgether's 21
    remote reqs).
  - **C — different employer entirely: 771 rows (67.4%)** (59
    distinct employers hire "senior product manager" in the
    `usa` loc-prefix alone).
- Merge simulation (sweep rules replicated on the CSV+bundle: exact →
  cross-layer core ±1 day → dateless-donor; anon keys salted per F14):
  the proposed map merges **8 of the 1,144** residual rows
  (residual 1,144 → **1,138**; rows 2,616 → 2,606). Empty-map
  idempotence check: 2 same-key core±1d merges (CVS Health, Veeva
  Systems) are fetch-order artifacts of the re-simulation, not map
  effects — they are excluded from the map's 8.
- **TRUE variant count: 49 map entries** (15 collision-evidenced,
  34 measured-but-non-colliding). Post-map residual estimate:
  **≈1,138** (−6; the map's honest counter effect is −5 to −6).

## 1. Collision groups (top 30 by row count)

319 collision groups hold 1,463 rows → 1,144 residual rows. Format:
`title_core | loc-prefix | rows | residual | distinct employers |
repeat keys | sources`.

| group | rows | resid | empl | repeat companyKeys | sources |
|---|---|---|---|---|---|
| senior product manager \| usa | 79 | 78 | 59 | instacart 5, okta 5, coad 5, seismic 3, smartsheet/affirm/govcio/zillow/expedia/michael-page 2 | careerjet 78, jobicy 1 |
| senior product manager \| remote | 61 | 60 | 48 | jobgether 6, instacart 3, engine 3, upstart/vanta/foodsmart/hungerrush 2 | jooble 43, indeed 18 |
| product manager \| us | 38 | 37 | 31 | nvidia 6, infinite-computer-solutions 2 | adzuna 31, board 6, hn 1 |
| technical product manager \| us | 37 | 36 | 30 | bjak 7, **the-vanguard-group 2** | adzuna 36, board 1 |
| senior product manager \| us | 33 | 32 | 20 | nvidia 13, govcio 2 | adzuna 20, board 13 |
| product manager \| san francisco | 25 | 24 | 4 | anthropic 13, openai 10 | board 23, indeed 2 |
| senior product manager \| new york | 24 | 23 | 22 | toast 2, affirm 2 | dice 12, indeed 6, adzuna 6 |
| product manager \| new york | 22 | 21 | 20 | ande 2, motion-recruitment-partners-llc 2 | dice 9, indeed 7, adzuna 5, board 1 |
| senior product manager \| (empty loc) | 20 | 19 | 18 | confluent 2, highlevel 2 | findwork 19, dice 1 |
| product owner \| usa | 20 | 19 | 17 | avenu/genesis10/majesco 2 | careerjet 20 |
| product owner \| remote | 18 | 17 | 17 | southern-hobby-distribution 2 | jooble 13, indeed 4, findwork 1 |
| senior technical product manager \| us | 17 | 16 | 15 | nvidia 3 | adzuna 14, board 3 |
| technical product manager \| usa | 17 | 16 | 6 | bjak 12 | careerjet 17 |
| product manager \| remote | 16 | 15 | 16 | — | indeed 12, jooble 2, findwork 2 |
| senior product manager \| grand central | 15 | 14 | 15 | — | adzuna 15 |
| director of product \| remote | 13 | 12 | 10 | bobtail/tenna/order-co 2 | indeed 9, jooble 4 |
| product manager \| usa | 13 | 12 | 13 | — | careerjet 13 |
| product manager \| (empty loc) | 12 | 11 | 10 | cohere 2, cyber-sphere-llc 2 | findwork 10, dice 2 |
| technical product manager \| new york city | 12 | 11 | 11 | bloomberg 2 | adzuna 12 |
| senior product manager \| redmond | 11 | 10 | 2 | **microsoft-corporation 10 + microsoft 1** | adzuna 11 |
| technical product manager \| grand central | 11 | 10 | 4 | blackrock 4, bloomberg 5 | adzuna 11 |
| senior technical product manager \| usa | 10 | 9 | 9 | xsolla 2 | careerjet 10 |
| senior product manager \| atlanta | 10 | 9 | 7 | trinet 3, hd-supply 2 | adzuna 6, dice 4 |
| group product manager \| mountain view | 10 | 9 | 1 | google 10 | adzuna 10 |
| group product manager \| us | 9 | 8 | 7 | navex 2, starrez 2 | adzuna 9 |
| senior product manager \| northlake | 9 | 8 | 4 | trinet 6 | adzuna 9 |
| director of product \| usa | 9 | 8 | 8 | consilio 2 | careerjet 9 |
| director \| usa | 9 | 8 | 7 | **bold-limited 2 (+bold elsewhere)**, capital-one 2 | careerjet 9 |
| product owner \| charlotte | 9 | 8 | 8 | servit-consulting-llc 2 | dice 9 |
| lead product manager \| remote | 8 | 7 | 5 | jobgether 3, lattice 2 | jooble 7, findwork 1 |

Reading: the two group shapes are (a) loc-prefix = `usa`/`us`/`remote`/
empty — coarse prefixes that stack dozens of *different employers*
(Class C), and (b) city groups where one employer posts many
specializations (Class B, `title_core`-collapsed). Only a handful of
groups contain a name-variant pair (bold in the table: redmond
microsoft, warren GM, us the-vanguard-group, usa director bold-limited
— full list in §2). Note `usa` vs `us` split the same job across
groups (careerjet "USA" vs adzuna "US") — the counter misses those
pairs entirely while counting different jobs as duplicates.

## 2. Adjudicated TRUE variants (with evidence)

Doctrine applied: unify ONLY clear same-employer identity —
legal-suffix/punctuation variants, co-brand/rebrand forms,
abbreviations, misspellings/HTML-entity artifacts. Affiliated-but-
distinct entities stay split (company_sectors.csv enumerates AWS,
Amazon, Amazon Data Services Inc, Amazon Development Center, Amazon.com
Services, Kuiper, Prime Video & Amazon MGM as separate companyKeys —
respected). 40 of 42 normalization-fused key families adjudicated
TRUE; 2 rejected.

### 2.1 Collision-evidenced (15) — the measured residual-dup variants

| variant → canonical | evidence (collision group rows) |
|---|---|
| `microsoft-corporation` → `microsoft` | (senior product manager\|redmond): MS Corp ×10 "Senior Product Manager" adzuna + Microsoft "Senior Product Manager – AI Infrastructure" adzuna; also (senior technical product manager\|redmond) 2+2, (principal technical product manager\|redmond) 1+2 |
| `t-mobile-usa-inc` → `t-mobile` | (senior ai technical product manager\|frisco): "T-Mobile USA, Inc." + "T-Mobile" — identical title, adzuna ×2 |
| `truist-bank` → `truist` | (group product manager ii\|charlotte): "Truist Bank" + "Truist" — identical title "Group Product Manager II - Agile", adzuna ×2 |
| `general-motors-gm` → `general-motors` | (senior product manager\|warren): "General Motors (GM)" indeed + "General Motors" adzuna |
| `servicenow-inc` → `servicenow` | (senior staff technical product manager\|san diego): "ServiceNow, Inc." + "ServiceNow", identical title, adzuna ×2 |
| `bny-mellon` → `bny` | (vice president\|pittsburgh): "BNY Mellon" + "BNY" — identical title, adzuna ×2 (2024 rebrand) |
| `harbourvest-partners-llc` → `harbourvest-partners` | (director\|boston): "HarbourVest Partners, LLC" + "HarbourVest Partners" — identical title, dice ×2 |
| `calm-com` → `calm` | (growth product manager\|remote): "Calm" jooble + "Calm.com" findwork — identical title |
| `simpro-software` → `simpro` | (product manager\|miami): "Simpro Software" adzuna + "Simpro" indeed — identical title |
| `uline-inc` → `uline` | (product management analyst\|pleasant prairie): "Uline Inc." + "Uline" — identical title, adzuna ×2 |
| `johnson-and-johnson` → `johnson-johnson` | (technical product manager\|jacksonville): "Johnson & Johnson" + "Johnson and Johnson" — identical title "…- Vision Plan", adzuna ×2 |
| `mutual-of-enumclaw-insurance-company` → `mutual-of-enumclaw-insurance` | (senior product manager\|usa): "…Insurance Company" + "…Insurance" — identical "Sr. Product Manager", careerjet ×2 |
| `guardian-life-insurance-company` → `guardian-life` | (2027 guardian summer intern\|boston): identical title, adzuna ×2 |
| `steps-talent-llc` → `steps-talent` | (senior product manager\|grand central): "STEPS TALENT, LLC" + "STEPS Talent", adzuna ×2 |
| `tp-link-usa-corp` → `tp-link` | (senior product manager\|irvine): 2 board rows (greenhouse card `tp-link-usa-corp`) + 1 board "TP-Link" row. **L0 caveat below** |

### 2.2 Measured TRUE variants, non-colliding (34) — 0 residual effect

Pair measured in the corpus, same-employer identity clear, but the two
rows don't share `(title_core, loc-prefix)` (so they don't move the
counter; the map still fixes companyKey grouping and future growth):

- Name/rebrand forms: `amazon-com`→`amazon` ("Amazon.com" indeed/dice;
  Amazon name form — NOT the AWS-entity family, which stays split),
  `meta-platforms`→`meta`, `bny`… (already above), `motive-technologies`
  →`motive`, `procter-amp-gamble`→`procter-gamble` (dice emits
  **HTML-escaped** "Procter &amp; Gamble" — adapter-level bug, same
  class as wave-1's "Prime Video &amp; Amazon MGM Studios"),
  `omg-technology`→`omg-technologies` (gj/dice singular-plural, same
  job "Bioinformatics Product Owner"), `bold-limited`→`bold`
  (careerjet "BOLD Limited" mirrors indeed "Bold" postings
  "Director, Product Management - Search & Match" / "- Job Ingestion").
- Legal-suffix forms: `amazon-web-services-inc`→`amazon-web-services-aws`
  (v2 has only the -inc form; canonical pinned to the wave-1
  company_sectors key for sector-lookup alignment), `fiserv-inc`,
  `ford-motor`→`ford-motor-company` (legal name, 5:1 majority),
  `jpmorgan-chase-co`→`jpmorgan-chase`, `the-vanguard-group`,
  `allstate-insurance-company`, `compsych-corporation`,
  `prysmian-group`, `bosch-group`, `the-boeing-company`, `the-cigna-group`,
  `eagleview-technologies`, `hiscox-ltd`, `circle-k-stores-inc`,
  `caterpillar-inc`, `true-anomaly-inc`, `icf-international-inc`,
  `software-guidance-assistance-inc`, `mmd-services-inc`,
  `construction-specialties-inc`, `talent-software-services-inc`,
  `apn-consulting-inc`, `clindcast-llc`, `cummins-inc`,
  `noblesoft-technologies-inc`, `the-standard-insurance`→
  `standard-insurance-company`, `metasense-inc`→`metasense` (a staffing
  co; nothing to do with Meta), `t-mobile-usa`→`t-mobile`.

### 2.3 Doctrine examples NOT measured as split pairs (no entry needed)

- **AMD vs Advanced Micro Devices**: the corpus has ONE AMD row, as
  the combined form "AMD (Advanced Micro Devices)" → slug
  `amd-advanced-micro-devices`. No bare `amd` or `advanced-micro-
  devices` key exists — nothing to unify. (Cross-artifact note:
  build_ui_bundle.company_key strips the trailing parenthetical →
  `amd`; the sweep's slug doesn't. One-sided re-key = cosmetic churn;
  recorded for slug-alignment awareness, not mapped.)
- **Waters vs Waters Corporation**: one row, "Waters Corporation"
  only. No pair.
- **Meta vs Facebook**: no Facebook-keyed rows; Meta appears as `meta`
  (1 row) + `meta-platforms` (1 row) — mapped in §2.2.
- **Alphabet vs Google**: no Alphabet rows; all 35 Google rows are the
  single `google` key. (Wave-1 had `google-deepmind` as its own key —
  a distinct entity, correctly split.)
- **P&G vs Procter and Gamble**: measured, but as the dice
  HTML-entity artifact (§2.2).

### 2.4 Rejected (normalization false-positives)

- `sage` / `the-sage-group` (and wave-1 `sage-dining-services`): three
  DIFFERENT companies (Sage software co, The Sage Group staffing,
  SAGE Dining). No unification.
- `kutir-inc` / `kutir-technologies`: different job postings
  (ServiceNow vs AML), no shared job signature — insufficient
  identity evidence; leave for triage growth, don't guess.
- All Amazon-affiliated entity keys (`amazon-data-services-inc`,
  `amazon-development-center-u-s-inc`, `amazon-com-services-llc`,
  `amazon-kuiper-…`, `prime-video-amp-…`): distinct employment
  entities per company_sectors.csv / AWS≠Amazon doctrine.

## 3. The proposed variant map (sweep format)

`_company_key(company, existing)` resolves `slug(company)` through
`existing` — this dict, grown by triage exactly like
build_ui_bundle.py's `_COMPANY_KEY_ALIAS`:

```json
{"allstate-insurance-company": "allstate-insurance", "amazon-com": "amazon", "amazon-web-services-inc": "amazon-web-services-aws", "apn-consulting-inc": "apn-consulting", "bny-mellon": "bny", "bold-limited": "bold", "bosch-group": "bosch", "calm-com": "calm", "caterpillar-inc": "caterpillar", "circle-k-stores-inc": "circle-k-stores", "clindcast-llc": "clindcast", "compsych-corporation": "compsych", "construction-specialties-inc": "construction-specialties", "cummins-inc": "cummins", "eagleview-technologies": "eagleview", "fiserv-inc": "fiserv", "ford-motor": "ford-motor-company", "general-motors-gm": "general-motors", "guardian-life-insurance-company": "guardian-life", "harbourvest-partners-llc": "harbourvest-partners", "hiscox-ltd": "hiscox", "icf-international-inc": "icf-international", "johnson-and-johnson": "johnson-johnson", "jpmorgan-chase-co": "jpmorgan-chase", "meta-platforms": "meta", "metasense-inc": "metasense", "microsoft-corporation": "microsoft", "mmd-services-inc": "mmd-services", "motive-technologies": "motive", "mutual-of-enumclaw-insurance-company": "mutual-of-enumclaw-insurance", "noblesoft-technologies-inc": "noblesoft-technologies", "omg-technology": "omg-technologies", "procter-amp-gamble": "procter-gamble", "prysmian-group": "prysmian", "servicenow-inc": "servicenow", "simpro-software": "simpro", "software-guidance-assistance-inc": "software-guidance-assistance", "steps-talent-llc": "steps-talent", "t-mobile-usa": "t-mobile", "t-mobile-usa-inc": "t-mobile", "talent-software-services-inc": "talent-software-services", "the-boeing-company": "boeing", "the-cigna-group": "cigna", "the-standard-insurance": "standard-insurance-company", "the-vanguard-group": "vanguard", "tp-link-usa-corp": "tp-link", "true-anomaly-inc": "true-anomaly", "truist-bank": "truist", "uline-inc": "uline"}
```

49 entries: 15 collision-evidenced + 34 measured non-colliding.
Integration notes:

- Landing site: `role_sweep.py` sweep() L1144 currently calls
  `r.setdefault("company_key", _company_key(r["company"], {}))` — the
  `{}` is the empty runtime map.
  Hoist this dict to a module constant (mirroring
  `_COMPANY_KEY_ALIAS`'s triage-growth comment) and pass it.
- **L0 bypass**: fetchers use `r.setdefault("company_key", …)` — board
  rows arrive with a preset bundle companyKey and are NEVER re-keyed
  by the sweep map. The `tp-link-usa-corp`/`tp-link` split (all L0
  rows) therefore also needs a build_ui_bundle `_COMPANY_KEY_ALIAS`
  entry; direction there should follow the dominant watch card
  (greenhouse companyId `tp-link-usa-corp` carried 4 wave-1 rows —
  possibly inverted vs this map; pick one artifact to own the
  canonical and align the other).
- Anonymized keys (`unknown`, `confidential`, …) never map (F14
  false-merge guard); none of the entries touch them.

## 4. Post-map residual estimate

Merge simulation (sweep rules on fp_rows_v2 + bundle layer/postedOn;
CSV order = bundle order = merged-survivor order; rid-dedup already
applied upstream):

| run | merges | rows after | unique pairs | residual |
|---|---|---|---|---|
| measured CSV (pre-map truth) | — | 2,616 | 1,472 | **1,144** |
| sim, empty map (idempotence) | 2* | 2,614 | 1,471 | 1,143 |
| sim, proposed map | 10 | 2,606 | 1,468 | **1,138** |

\* CVS Health + Veeva Systems, same-key core±1d pairs that the real
run's fetch-order state didn't produce (the sim's 5-tuple/positional
order differs from fetch order) — order artifacts, excluded from the
map's effect.

- **Map-introduced merges: 8** — all via the `exact` rule (identical
  normalized title + same layer + same day/both-dateless): Prysmian,
  Truist, ComPsych, BNY Mellon, EagleView, Johnson & Johnson, Cummins,
  Caterpillar (ComPsych careerjet"USA"↔adzuna"US" and EagleView
  indeed"Remote, USA"↔careerjet"USA" merge *across* loc-prefixes —
  the merge never looks at loc).
- **Post-map residual: ≈1,138** (−6; map's net effect −5 after
  discounting the order artifacts). **0.7% of the 1,144**.
- Why so small — the A-class ceiling is 28 rows and the rules block
  25 of them: all variant mates are intra-L1.5 (adzuna/dice/careerjet/
  indeed/jooble share layer `l1.5`), so the cross-layer `core±1d` rule
  can never fire; 13 are same-title but day-window/dateless blocked,
  12 are different-title (microsoft Redmond). The variant map fixes
  companyKey GROUPING (UI + future cross-run merges) far more than it
  fixes today's residual count.
- The real levers for true dups in the bucket, measured:
  - B-class same-employer+identical-raw-title rows: **72** (e.g.,
    Seismic ×3 "Senior Product Manager - Financial Services AI",
    careerjet, posted 2026-10-01/02/03 — same job, day-window blocked;
    instacart "Senior Product Manager, Ad Formats" jooble+indeed) —
    need an intra-layer rule (exact-title+company+loc ±N days, or a
    dateless-donor-into-dated direction) not a variant map.
  - loc-prefix normalization: `usa`/`us`/`Remote, USA`/`remote`/
    empty — the counter both over- and under-counts around it.
  - The 273 B-class + 771 C-class rows are different jobs at one or
    many employers: `residual_dup_est` measures title_core+loc
    collision density, not duplicates. Rename/redefine it (e.g.,
    same-employer residual = A+B = 373, or merge-eligible residual
    ≈ 80) before using it as a dedup KPI.

## 5. id invariants

- **VIOLATED: 62 ids appear more than once (95 excess rows).** Worst:
  `bjak:technical product manager` ×12, `instacart:senior product
  manager` ×8, `jobgether:senior product manager` ×6, okta/coad ×5,
  engine/tremendous/jobgether-lead/crypto-com:og-com/disney-ii/
  pnc/seismic ×3.
- Root cause: engines without reqIds emit SYNTHETIC ids
  `companyId:title-slug` — **311 rows carry title-embedded ids** — so
  same employer + same title at different dates/locs/sources collides.
  50 of the 62 duplicate-id sets sit inside one (title_core, loc)
  group; 12 spread across groups (careerjet `USA` vs adzuna `US`).
- **8 id+title+company+loc+source tuples are fully duplicated (10
  excess rows)** — literally identical kept rows (seismic ×3,
  govcio ×2, pnc ×3, consilio ×2, …) that no rule merged (same layer,
  days >1 apart, both dated → exact/core/dateless all blocked).
- No empty ids; no id-count drift CSV↔bundle (0 join mismatches).

## 6. Next actions

1. Land the 49-entry variant map as the `existing` dict in
   role_sweep.py (thread through the L1144 setdefault call); copy the
   15 collision-evidenced entries into the worklog'd triage list for
   the next bundle census.
2. Add the tp-link board split to build_ui_bundle `_COMPANY_KEY_ALIAS`
   (sweep-side map can't re-key L0 rows — setdefault bypass).
3. Fix the dice/li HTML-entity leak at the adapter ("Procter &amp;
   Gamble"); the map entry is the runtime band-aid, not the cure.
4. Split the residual counter: keep `residual_dup_est` as a density
   metric, add `residual_dup_same_employer` (A+B = 373 today, 373−8
   after the map) and consider `residual_dup_merge_eligible` (~80).
5. Merge-rule follow-ups for the 72 same-employer/identical-title
   rows: intra-layer day window (Seismic class), dateless→dated
   donor direction, and a loc-prefix canonicalizer (`usa`≡`us`,
   `Remote, USA`≡`remote`, empty) in both merge and counter.
6. Adapter follow-up: emit stable reqIds (or salt synthetic ids with
   loc+day) to restore the id uniqueness invariant; 311 rows carry
   title-derived ids today.
