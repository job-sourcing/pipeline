# S38-C2 — Title-pattern FP audit, wave 1 (1,043-row US-tech PM sweep)

Agent: title-pattern adversarial sub-agent (READ-ONLY on data).
Input: `audit/s38_rolecampaign/fp_rows.csv` (1,043 rows; family ∈ {pm: 932, adjacent: 111};
sources adzuna 441 / board 211 / indeed 132 / jooble 119 / li 63 / gj 57 / wwr 11 / other 10).
Verification script: `/home/z/my-project/scripts/s38c2_audit.py` (run output:
`/home/z/my-project/scripts/s38c2_out.txt`). All hit lists below are the script's
actual output against the CSV, not estimates.

Baseline check: the current G1 title regex fires on **0 of 1,043** wave-1 rows
(consistent — these rows survived G1), so every class below is net-new signal.

FP definition used (per task): a row where "Product Manager" means a
physical-product or business-line/marketing role. TP guard: fintech / insurtech /
healthtech **software** PMs must survive (tested below).

---

## 1. Title-level FP classes found in the actual data (9 classes, 28 rows)

Every class is evidenced by rows in the CSV; counts are the script's final hit
counts.

### T1 — Appliances / HVAC / white goods / trades (7 rows)
| id | title | company | source |
|---|---|---|---|
| midea:fk0zvwd | Senior Product Manager (Light Commercial HVAC-Rooftop/RTU) | midea | board |
| gea:REQ-26166 | Senior Manager, Product - Residential HVAC- Remote or Hybrid | Haier | board |
| gea:REQ-26532 | Director, Product Management – Residential HVAC & Ductless Portfolio | Haier | board |
| midea:fk0zpvu | Technical Product Manager - Dishwasher | midea | board |
| tplink:5CFA50E419 | Sr. Product Marketing Manager, Robot Vacuum | tp-link-usa-corp | board |
| tti:05368db6fe2f1002057f55a1dc800000 | Sr. Product Marketing Manager – Abrasives | Techtronic Industries | board |
| tti:eb8601b1442d100119b24366d2930000 | Product Marketing Manager - Plumbing, Mechanical, & HVAC | Techtronic Industries | board |

### T2 — Medical / dental devices & instrumentation (3 rows)
| id | title | company | source |
|---|---|---|---|
| gj:…Crown and Bridge | Senior Product Manager, Crown and Bridge (dental prosthetics line) | Dandy | gj |
| michael-page:director of product technical instrumentation | Director of Product \| Technical Instrumentation (Remote, U.S.) | Michael Page | indeed |
| unitedimaging:4586458 | Product Marketing Manager, Computed Tomography (CT) | United Imaging | board |

Borderline, deliberately **not** flagged: Medela "Senior Product Manager, Connected
Medical Devices & SaaS" (devices **and** software — protected by the
`& SaaS` lookahead exception, G1-retail-banking style). `instrumentation` is a
future observability-PM risk — see §6 caveat.

### T3 — Life-science reagents / enzymes (2 rows)
| id | title | company | source |
|---|---|---|---|
| gj:…Precision Enzymes | Product Manager, Precision Enzymes (open to Senior…) | Watchmaker Genomics | gj |
| genscript:5239051007 | Strategic Product Manager, Biotech Reagents Portfolio | genscript | board |

### T4 — Insurance product-line PM (business product, not software) (2 rows)
| id | title | company | source |
|---|---|---|---|
| gj:…Senior Insurance Product Manager | Senior Insurance Product Manager | Steadily Insurance Company | gj |
| 5922278723 | Insurance Product Manager | Simply Business | adzuna |

Note: "Senior Insurance Product Manager" at an insurtech is the classic
policy-line PM. Acunor "Product Owner - Insurance" (5919080739) is a
staffing-repost of a likely *software* PO — left alone deliberately (over-filter
guard), it is caught by the staffing class in §3 instead.

### T5 — Power-generation / energy equipment (5 rows)
| id | title | company | source |
|---|---|---|---|
| 5914042903 | Senior Technical Product Manager – GW-scale Microgrid Solutions | Delta Electronics Americas | adzuna |
| 5914035903 | Technical Product Manager – Solid-State Transformer Systems Integration | Delta Electronics Americas | adzuna |
| 4478810615 | Senior Technical Product Manager – Solar Plant IOT Systems | Nextpower | li |
| weichai:9201593324134_1 | Product Manager, Lean Burn Gas Power Generation | Weichai America | board |
| gotion:344 | Technical Program Manager, Cell Product (battery cells) | gotion | board |

Guard: GM "Senior Product Manager –Residential Energy Software" (4474322994) does
**not** fire (no bare `energy` term — only generation-equipment terms).

### T6 — Physical product-line / segment management (classic industrial PLM) (6 rows)
| id | title | company | source |
|---|---|---|---|
| lenovo:81483 | Senior Product Segment Manager, Mobile Workstation (Worldwide) | Lenovo | board |
| lenovo:81572 | AI/HPC Product Line Manager | Lenovo | board |
| lenovo:81576 | Storage Product Line Manager | Lenovo | board |
| voyager-technologies-inc:… | Product Line Manager - Computing | Voyager Technologies, Inc. | indeed |
| gj:…Director of Product Line Management | Director of Product Line Management (US - Remote) | AXON Networks | gj |
| joyson:1439110600 | Sr Manager, Product Line Cost (auto-parts cost mgmt) | Joyson Safety Systems | board |

All six rows are hardware product lines. No software-PLM row in the wave
(`unit` tests pin these titles family=pm — G1B firing on them is the desired
FP-wave behavior, family pin is unaffected).

### T7 — "Product Control" (bank P&L function, not a PM role) (1 row)
| id | title | company | source |
|---|---|---|---|
| 5914059201 | Director, Product Control | JCW Group | adzuna |

### T8 — Talent-community / career-pool postings (not an open role) (1 row)
| id | title | company | source |
|---|---|---|---|
| genscript:5066196007 | Product Management and Marketing Talent - Join our Commercial Talent Community! | genscript | board |

### T9 — Pharma commercial marketing (1 row)
| id | title | company | source |
|---|---|---|---|
| 5914085181 | Senior Product Manager (Patient Marketing) | EPM Scientific | adzuna |

Classes from the task brief with **zero** rows in wave 1 (checked, no
amendment proposed): beauty/cosmetics, furniture, toys, wine/spirits, pet food,
agriculture, chemicals (except the 2 Xenon arc "Chemical" borderline rows,
§5), title-insurance/mortgage **title** markers (FCT/Titl are company-level,
§4), library/publishing, hotel product, print/packaging (Cimpress is
company-level).

---

## 2. Proposed regex amendment — TESTED

Single `G1B` pattern (G1 style: `re.I | re.VERBOSE`, negative-lookahead
exceptions), intended to be merged into `rolefamilies.G1`:

```python
G1B = re.compile(r"""
    # T1 white-goods / HVAC / trade products
    \b(?:hvac|ductless|rooftop|rtu|dishwasher|robot\s+vacuum|appliance\w*|
        plumbing|abrasives?)\b
    # T2 medical devices / dental / instrumentation (devices&saas exception)
  | \b(?:crown\s+and\s+bridge|computed\s+tomography|instrumentation|
        ophthalm\w*|orthodont\w*|surgical|dental)\b
  | \bmedical\s+devices?\b(?!\s*(?:&|and|/|\+)\s*(?:saas|software|cloud|app|platform))
    # T3 life-science reagents / enzymes
  | \b(?:enzymes?|reagents?|biotech\s+reagents|assay\w*)\b
    # T4 insurance product-line (business product, not software)
  | \binsurance\s+product\s+(?:manager|owner)\b
    # T5 power-generation equipment
  | \b(?:lean\s+burn|gas\s+power\s+generation|microgrid|solid[-\s]state\s+transformer|
        solar\s+plant|cell\s+product|genset\w*)\b
    # T6 physical product-line / segment management
  | \bproduct\s+(?:line|segment)\s+(?:manager|management|cost)\b
  | \bdirector\s+of\s+product\s+line\s+management\b
    # T7 bank product-control function (not a PM role)
  | \bproduct\s+control\b
    # T8 talent-community pool postings (not open roles)
  | \b(?:talent\s+community|talent\s+pool)\b
    # T9 pharma commercial marketing
  | \bpatient\s+marketing\b
""", re.I | re.VERBOSE)
```

**Tested hit counts (script, final):** T1=7, T2=3, T3=2, T4=2, T5=5, T6=6,
T7=1, T8=1, T9=1 → **union 28 rows / 1,043 (2.7% blast radius)**, no
cross-class overlap.

**Guard results:** 15/15 TP guards clean, including the 6 negative pins from
`test_rolefamilies.G1_TABLE` (Retail Banking / Google Play Store / App Store /
Amazon Store / Retail Media / Brand Safety) and the over-filter guards
"–Residential Energy Software" (GM), "Supply Chain Technology" (Fanatics),
"Connected Medical Devices & SaaS" (Medela), "Clinical Analytics"
(Intermountain), "Device API Integration" (TP-Link), "Design for
Manufacturability" (Xometry). The two expected-FP sanity titles fire as
intended. Existing G1 pins (5 positives) unaffected (no overlap of terms).

**Merging caveat (important):** `sector_verdict()` applies `g1_fires()` to JD
text as well as titles. `product line` (T6) and `instrumentation` (T2) are
JD-unsafe — "own the product line" and "instrumentation/telemetry" are routine
software-PM JD phrasing. Recommendation: apply G1B to **titles only** (a
separate `g1b_fires(title)` called at the title gate), or strip those two terms
before any JD-level use.

---

## 3. Staffing / consulting repost class (real employer unknown) — 218 rows

Company-name pattern class, as directed. Two-part detector (tested):
generic staffing/consulting **tokens** + a curated **known-firm brand** list
(the brands are needed because e.g. "Judge Group", "Eliassen", "Korn Ferry",
"Optomi", "Swoon" carry no token).

```python
STAFF_TOKENS = re.compile(r"""
    \b(?:staffing|recruiting|recruitment|recruiters?|talent|personnel|
        placements?|consulting|consultants?|consultancy|executive\s+search)\b
""", re.I | re.VERBOSE)

STAFF_BRANDS = re.compile(r"""
    ^(?:kforce|eliassen|judge\s+group|korn\s+ferry|robert\s+half|randstad|
       genesis10|apex\s+systems|insight\s+global|brooksource|actalent|
       mastech(?:\s+digital)?|mindlance|swoon|optomi|harnham|mitchell\s+martin|
       cypress\s+hcm|mmd\s+services|madison-davis|carrera\s+agency|
       gravity\s+it\s+resources|innovative\s+systems\s+group|stellent\s+it|
       vdart|accion\s+labs|techno-comp|ispace|innova\s+solutions|snapcode|
       aptara|hexacorp|merican|lorven|inficare|acunor|infovision|
       acadia\s+technologies|atlantic\s+partners|groupa|g3\s+business|kpg99|
       caler\s+group|purple\s+squirrel|established\s+search|outscout|oxenham|
       higher\s+people|hansell\s+tierney|creative\s+people|headfarmer|angove|
       epm\s+scientific|martyn\s+bassett|seattle\s+corporate\s+search|
       michael\s+page|kelly\s+services|lhh|akkodis|ledgent|
       new\s+york\s+technology\s+partners|prokatchers|pro\s+integrate|
       burtch\s+works|harrison\s+clarke|tech\s+observer|hmg\s+america|
       agile\s+resources|agility\s+partners|jcw\s+group|jobot|epic\s+placements|
       evona|biotalent|hour\s+consulting|jsr\s+tech|calculated\s+hire|
       critical\s+river|edify\s+technologies|enfec|fild|echo\s+it|
       hire\s+it\s+people|hirekeyz|hirewell|hire\s+level|
       software\s+guidance|the\s+sage\s+group|the\s+ceres\s+group|
       the\s+brixton\s+group|widescope|strategic\s+resources|
       summit\s+group\s+solutions|tammina|vits\s+consulting|zaddy|
       peterson\s+technology\s+partners|ptr\s+global|pts\s+advance|venture\s+up|
       dolphin\s+solutions|methodhub|peoplentech|logicplanet|newt\s+global|
       sofratech|petadata|mroads|xaxis\s+solutions|theboss\.us|
       virtual\s+vocations|ziprecruiter|jobicy|certitude|kimaru|
       iris\s+software|lumen\s+solutions|m9\s+solutions|procyon\s+ts|
       tech\s+tammina|sts\s+technical)\b
""", re.I | re.VERBOSE)
```

**Final count: 218 rows / 155 distinct companies.** By source: adzuna 182,
jooble 30, li 3, gj 2, indeed 1 — the class is dominated by adzuna + jooble
(generic aggregators), as expected for reposts. Top firms: Kforce (10),
Brooksource (6), Eliassen (6), Motion Recruitment (5+3), Harnham (4),
Software Guidance & Assistance (4+1), Agile Resources (3), MMD Services (3),
Optomi (3), Randstad Digital (3), Success Matcher (3), TheBoss.us (3).

Why not the naive `Inc|LLC|Group|Solutions|Partners|Services` company-suffix
detector suggested in the brief: tested — it sweeps **180 rows incl. Amazon Web
Services (7), Trans Union (4), UnitedHealth Group (2), Epson America (2),
Early Warning Services (2)**, i.e. ~161 rows at real employers. Generic
suffixes alone are unusable; tokens+brands is the conjunction that works.

Excluded by policy (real employers, not reposts): Deloitte, PwC, Capgemini,
Booz Allen, CACI/ManTech/Raft (contractors), Synechron, Hexaware, Photon,
Nisum, Incedo, KANINI. Ambiguous keep-outs worth a manual look: "Atrium"
(5914056423 — staffing firm or health-tech?), "Global Partners" (2),
"Lumen Solutions Group Inc." (1), ZipRecruiter row (gj:…Employer Acquisition —
could be ZipRecruiter's own role, not a repost).

Full row list (ids) grouped by company — see `/home/z/my-project/scripts/s38c2_out.txt`
(§ S1) and the id dump in the script run; companies with ≥2 rows: Kforce
Technology Staffing, Brooksource, Eliassen Group, Motion Recruitment (+
Partners LLC), Harnham, Software Guidance & Assistance, Agile Resources,
MMD Services, Optomi, Randstad Digital, Success Matcher Recruitment,
TheBoss.us, AC Lion Digital Executive Search, Alined Consulting Group, Apex
Systems, Aptara, Cypress HCM, Epic Placements, Established Search, Insight
Global, iSpace (×2 spellings), JSR Tech, Judge Group, Martyn Bassett,
Michael Page, Mitchell Martin, NY Technology Partners, OutScout, TALENT
Software Services, Techno-Comp, The Sage Group, W Talent (+ ~125
single-row firms).

This class is a **bucket, not an auto-delete**: the underlying role is often a
real software PM — the *employer attribution* is what's broken (repost).
Recommended handling: route to a `staffing-repost` review bucket keyed on
`company`, dedupe against the client company when the JD names it.

---

## 4. Anonymized / mangled employer names — 10 rows

| company | rows | ids |
|---|---|---|
| Confidential / CONFIDENTIAL | 4 | confidential:senior product manager; 5914026196; confidential:technical product manager; 5914076958 |
| "a vinyl bar in shibuya" (anonymized startup) | 2 | 5914041571; 5927937672 (both "Founding Head of Product", director+) |
| Stealth Startup / Stealth AI Startup | 3 | 5914025982 (Senior PM, Edge AI); 5878000310 (Head of Product); 5927283992 (Product Manager) — likely real stealth tech; review-only |
| Company field = another job title | 1 | senior-software-engineer-typescript-backend-ai-ml:principal product manager — company is literally "Senior Software Engineer (Typescript / Backend) - AI/ML" (arbeitnow) |

Related field-quality anomalies: HUG row
(`hug:technical product manager…`) has ad junk in the **title**:
"Technical Product Manager | AI Native Fintech | Up to $250K + Equity";
Bradesco row title "Product Owner | Cards" carries a pipe; "Akamai Career
Site" / "Jobicy" as company are gj scrape artifacts (Akamai row is real).

---

## 5. Company-level physical-goods / business-product employers — 63 rows (G3-style, not title regex)

Bare "Product Manager" titles at clearly physical-goods / business-product
companies. Title regexes can't catch these — they need the G3 deny-seed
mechanism (`G3_GROCERY_SEED` + `DIVISION_ALLOWLIST`). Proposed seed extension
(evidence = the 63 rows; 62 are company-level-only, 1 (Joyson) already caught
by T6):

- **grocery/CPG (extends the grocery seed):** mclane company (jd_g1_fires=1 —
  grocery distributor), procter & gamble + PROCTER & GAMBLE (2; one is "Walmart
  Customer Team" — retail account tech)
- **consumer/industrial hard goods:** a.o. smith (2), pella + pella corporation
  (2), oldcastle apg, delta light group, gator co., interstate batteries,
  penn-plax, buckhorn inc, thermon, gc america (dental), radians (PPE),
  regal rexnord, hubbell, westinghouse electric, vehicle service group,
  tempo communications, global finishing solutions, calnetix, braun corporation,
  yibi group (2, luxury-jewelry mfr), everpure, ecoflow (us), hisense usa,
  skyworth, omnivision, intellian (2), biwin technology, mattson technology,
  waters corporation, te connectivity ("Panel & Relay Solutions"), micron
  technology, tdk aisight, coats (thread; "Global Brands"), cimpress (custom
  print; "Comet Manufacturing"), lem products, seek thermal, immersivetouch
  (surgical sim), osteocentric technologies, aalberts (piping), joyson safety
  systems, faradayfuture (EV PMM)
- **diagnostics / pharma business lines:** quest diagnostics (2 — "– HIV",
  "– Women's Health" lab-test service lines), genentech ("Head of Product
  Biometrics" — pharma biometrics function), 1001 amgen (pharma commercial),
  baylor genetics (genetic-testing service line)
- **F&B services:** sage dining services
- **insurance / annuity / title business products:** security benefit
  (annuities), fct (2, title insurance), group 1001 (annuities)
- **marketing/agency employers (marketing-side "product" roles):** fingerpaint,
  wild marketing group, the people brand, productwind, semify

Full row list in the script output (§ S3).

---

## 6. Judgment-call class: hardware / semiconductor platform PMs — 24 rows

Per the strict FP definition (physical product) these are FPs, but they are
prime big-tech PM supply (NVIDIA 12, Lenovo 4, Rachio 3, VeriFone, Luxer One,
Everpure, United Imaging HSI, Michael Page "Semiconductor"). NOT
recommended for silent G1 merge — owner decision. Tested pattern:

```python
HW_PM = re.compile(r"""
    \b(?:hardware|hw\b|gpus?|soc\b|semiconductor\w*|silicon|photonics|
       dgx\b|laptop|workstation\w*|servers?|firmware)\b
""", re.I | re.VERBOSE)
```

Hits (24): lenovo:82148 (Servers), lenovo:81386 (Firmware), lenovo:81483
(Mobile Workstation — also T6), lenovo:80237 (Workstation Graphics);
nvidia JR2027080, JR1996264, JR2001089, JR2024647, JR2024923, 4395491125,
4475134505, JR2021455, JR2022670, JR2019242, JR2020110, JR2025670
(GPU/DGX/SoC/silicon/DGX Cloud); 5893494006 (Michael Page, Semiconductor);
Rachio ×3 (TPM Hardware ×2, Director of Product Hardware); 5920159936
(Luxer One, Hardware); verifone:product manager (Hardware); 5928085062
(Everpure, Storage HW & Networking); unitedimaging:4526053 (HSI
Hardware/Software/Intelligence).

If the owner keeps them, T6's Lenovo PLM rows should stay consistent with that
call (they are the same hardware product lines).

**Borderline rows surfaced for owner review (no regex proposed — too
generic):** Medela devices+SaaS (TP-leaning, protected), Xenon arc "Technical
Product Manager (Chemical)" ×2 (chemical-commerce platform, could be digital),
JD.com "International Logistics Product Manager" (logistics service vs JD
Logistics SaaS), Slate Auto "Sales & Services" (EV business function),
Hard Rock "PM/Game Producer - Casino Games" (digital games lean),
Siemens "Grid Planning" (grid software lean), Amgen "AI Digital PM -
Commercial Value & Access" (pharma commercial, digital-leaning), Quest
Diagnostics 2 rows (service-line PMs — company class), Coats/Cimpress/TE
Connectivity (company class), GM "Product Manager" (961, bare — GM row
4474322994 is energy *software* TP), "Head of Product, Portfolio Management,
Advice and Wealth Management" (Vanguard 5851672437 — wealth business line vs
digital advice).

---

## 7. Invariants / distribution checks

- **family:** values ∈ {pm 932, adjacent 111} only — **no 'other' leak**. BUT
  44/1,043 rows (4.2%) carry family labels that disagree with the current
  `rolefamilies.classify_family` (all csv=adjacent, module=pm; NVIDIA/riotgames/
  genscript/webull/openai/anthropic/tripcom/xiaohongshu board rows). Direction
  is safe (under-calling pm), but the extract's family column was produced by
  an older/different path — worth re-deriving on next build. One grammar gap
  found: "Manager, Product Program Management" (anthropic:PIP-267864) is
  family=pm although REDIRECT intends program-management → adjacent (the
  noun-first `Manager, Product…` form short-circuits PM_CORE before the
  redirect — 1 row).
- **seniority:** 0 mismatches vs `pm_seniority` (1,043/1,043). 7 junior rows
  all legitimate (APM ×3, PM I, MBA intern, CPaaS intern, Associate FDP) — no
  oddities. 218 director+ / 400 senior / 418 mid — no anomaly.
- **layer/source:** l1.5 692 / l0 211 / l1 63 / l3 57 / l2 20. Staffing class
  concentrates in adzuna (182/441 = 41% of adzuna rows) — worth an
  upstream `company` normalizer.
- **Evidence columns:** descLen=0 on 335 rows (32%) — no JD evidence possible;
  sectorEvidence 'pending' 795 (76%); jd_g1_fires=1 on 45 rows (JD-level
  grocery/retail markers, kept-flagged by design — includes McLane, P&G
  Walmart Customer Team, CAbi, Caraway, Ollie's, Radians; the §5 company
  seeds absorb the physical ones). postedOn empty on 197 rows.
- **PMM scope observation:** 55 rows are product-marketing (family=adjacent by
  design). Not auto-FP for software products; the physical-domain PMMs are
  already caught by T1/T2 (TTI ×2, United Imaging ×2, Hisense, OmniVision,
  Faraday, OsteoCentric, plus T9 patient marketing).

---

## 8. Blast-radius summary (distinct rows)

| class | rows | note |
|---|---|---|
| T1–T9 title G1B | 28 | recommend adopt (title-only application) |
| hardware/semiconductor judgment | 24 | owner decision (overlap w/ G1B: 1) |
| staffing repost bucket | 218 | review bucket, employer unknown |
| anonymized/mangled employer | 10 | 7 hard-unknown + 3 stealth |
| physical-goods companies (G3-style) | 63 | deny-seed extension |
| **union** | **335 (32.1%)** | staffing dominates; title-level is only 2.7% |

## 9. Recommended next actions

1. Adopt `G1B` as a **title-only** gate (`g1b_fires`) alongside G1; keep G1's
   JD application untouched (T6 `product line` / T2 `instrumentation` are
   JD-unsafe). Add the G1_TABLE negatives + the 15 guards here to
   `test_rolefamilies.py` when merging.
2. Ship `STAFF_TOKENS + STAFF_BRANDS` as a `staffing-repost` bucket flag
   (company-level), not a delete.
3. Extend the G3 deny-seed with the §5 company list (grocery/CPG + hard goods
   + diagnostics/pharma + annuity/title + agency), with a
   `DIVISION_ALLOWLIST` escape hatch for e.g. grainger.com digital.
4. Decide the hardware/semiconductor class (24 rows) explicitly.
5. Fix data quality: company field carrying job titles / ad junk
   ("Senior Software Engineer…", "AI Native Fintech | $250K"), re-derive
   family for the 44 mismatched rows, patch the
   "Manager, Product Program Management" REDIRECT gap.
