# S39-T2a — Payers + industrial/defense/CPG/auto pending-cluster triage

**Agent:** S39-T2a (READ-ONLY on repo data; this file + one worklog entry; no git ops).
**Inputs:** pre-digested slices `audit/s39/triage-slice-payer.csv` (30 rows / 15 name
strings / 12 companyKeys), `triage-slice-industrial.csv` (71 rows / 39 name strings /
37 companyKeys / 33 entities), `triage-slice-board.csv` (2 rows / 2 keys), plus the
full bundle `ingest/data/ui/roles-pm.json` (2,937 rows) for JD verification.
**Method:** every pending row's title + JD text (`desc`; adzuna ~500 chars, dice/gj up
to 12k, gj = broken Google-HTML scrapes) read for the call; `company_seed_key()`
normalization run against every slice company name (3 guard findings, §5); rule
effects measured with scratch regexes over the actual rows (numbers below are
script-measured, not estimated). Web: 5 fetch attempts, 1 substantive (STS
Technical Group = "Workforce Solutions" — confirms staffing); elite technical +
pinnacle homepages blocked (Cloudflare challenge / domain-parked lander) — JD text
was already conclusive for both. Prior work built on, not re-litigated:
`audit/s38_rolecampaign/fp-wave2-adjudication.md` §1 N4/N5/N6, `audit/s39/triage-banks.md`
(S39-T1, owns Morgan Stanley + Hyundai Capital America), `audit/s39/triage-bigtech-allowlist.md`
(S39-T3, already TECH_SEEDs athenahealth 7, epic-games 1, nokia-global 1, prime-video 1).

**Cluster scope note:** the mission's "14 payer companies" counts name strings after
case-dedupe (CIGNA/The Cigna Group share key `cigna`); by companyKey the cluster is
12 entities. Same for industrial: 39 name strings → 33 entities (CACI 3 keys, SBD
3 keys, Caterpillar/Uline 2 names→1 key each).

## §0 Verdict summary

| cluster | tech | mixed | nontech(deny) | staffing/other-cluster |
|---|---|---|---|---|
| payers (12 entities / 30 rows) | **3** (athenahealth, cedar, epic-games) | **8** (UHG, CVS, Humana, Cigna, Kaiser, HCA, Intermountain, Penn) | **0** | 1 (CHG → staffing) |
| industrial (33 entities / 71 rows) | **16** | **10** | **7** | 5 staffing + 6 cross-cluster (T1: morgan-stanley, hyundai-capital; T3-seeded: nokia-global, prime-video) |

Row-level (JD-informed): payers **28 tech / 2 review / 0 business-FP** (the N6
business-product prototype rows — Humana "Insurance Products & Benefits" — are
already `sect=jd`, i.e. wave-1 JD-resolved; the pending payer rows are
overwhelmingly tech-rescueable). Industrial: **47 keep-tech-lean / 11 deny→bucket
/ 1 deny→JD-override (P&G) / 1 review (GE-SAP) / 11 staffing & cross-cluster**
(mixed-review 10 = 8 JD-rescued [Ford ×4, GM ×2, Boeing, Siemens-Grid] + GE-SAP
review + Honeywell→bucket). Board: 2 rows kept (§3).

---

## §1 Payers / providers — company table + N6 calibration

Division keywords are title/JD-scannable tokens (fold must extend the
DIVISION_ALLOWLIST haystack to company+title+JD, per T3 §5 contract). Confidence:
high = JD text or unambiguous identity; med = title-pattern only.

### tech — healthtech vendors (HEALTHTECH_GUARD; never hit by payer seeds)

| companyKey | company | rows | conf | rationale |
|---|---|---|---|---|
| athenahealth | Athenahealth/athenahealth | 7 PEND (+1 sect=jd) | high | EHR/practice SaaS vendor; **already T3 TECH_SEED**. LOAD-BEARING GUARD: "Senior PM – **Payer Enrollment** & Core Configuration" is a *software connectivity feature* of athenaCollector's RCM platform (JD-verified) — any payer business-token regex containing `payer`/`insurance` must be company-guarded, never global. CoreAI / AI Trust & Transparency / athenaEDI / Medications rows = software. |
| cedar | Cedar | 1 | high | healthcare-payments fintech; "Group Lead PM (**Patient Data Platform**)" + JD "leverage data science, smart product design" → software. GUARD: bare `patient` token must not FP (it's a *data platform*). Net-new TECH_SEED. |
| epic-games | Epic Games | 1 | high | **name hazard, not a payer**: Cary NC (Epic Games HQ), JD "building award-winning games or crafting engine technology" — NOT Epic Systems (Verona WI; 0 rows anywhere in the bundle). T3 already TECH_SEEDs it. Any `epic` healthtech seed must stay exact-key (`epic`), never substring (`epic-games` would be hit). |

### mixed — payer/provider WITH tech division (division allowlist below; N6B rule applies)

| companyKey | company | rows | division-allowlist | conf | rationale + business/tech title split |
|---|---|---|---|---|---|
| unitedhealth-group | UnitedHealth Group | 5 | optum, optum tech, uhc digital, technology | high | **tech**: Principal TPM; Principal TPM – Machine & Agentic Identity; Lead TPM (all "Job category: Technology", JD = **Optum**/"Optum Tech… data analytics and AI to cybersecurity"); TPM at UnitedHealthcare ("Job category: Business Operations" — title 'Technical' rescues, JD truncated). **review/business-lean**: "Director of Network Programs (Sr. PM)" (Optum provider-network ops, no tech token). Business lines (Medicare/UHC plan ops) produce the FP class; Optum/UHC-Digital produce the keep class. |
| cvs-health | CVS Health | 3 | cvs digital, interoperability | high | all 3 tech: PO Interoperability (health-IT platform); Sr TPM – ServiceNow HRSD (internal IT); Sr TPM – Documents Domain-**Epic** (EHR integration). Titles carry their own tokens — CVS's Aetna/Caremark plan lines never appear in pending rows. |
| humana | Humana | 2 PEND (+6 sect=jd) | centerwell, digital pharmacy, pharmacy, technology | high | **tech** (sect=jd, calibration set): Lead AI TPM ×2 ("AI-first enterprise"); Lead TPM – **Digital Pharmacy**; **business-FP prototype**: "Senior *Technical* PM – **Insurance Products & Benefits**" (JD: "scalable technology solutions FOR managing various Medicare/Medicaid plans" — N6 FP call stands: the product is the plan line; the title's 'Technical' must NOT rescue it → business tokens evaluated BEFORE generic tech tokens). **review (pending)**: Senior PM ×2 (one JD-tech-lean "clinical care management and enterprise technology solutions… data systems"; one generic "customer journey"). |
| cigna | The Cigna Group / CIGNA | 2 | evernorth, applied ai | high | both rows "TPM – **Applied AI**" (Finance AI, "Engineering, Data, Architecture, Enterprise AI teams") → tech. Cigna payer lines + Evernorth services exist but no pending row hits them. KEY HAZARD: company_seed_key("The Cigna Group") = **'the cigna'** — a 'cigna' seed misses it (§5). |
| kaiser-permanente | Kaiser Permanente | 1 | technology, clinical applications | high | "Healthcare Technology PM" — JD: "software product manager owns end-to-end lifecycle of clinical applications" → tech. |
| hca-healthcare | HCA Healthcare | 4 | itg, dt&i, digital transformation, information technology group | high | provider (hospital chain), NOT a payer; all 4 rows are **ITG**/"Digital Transformation & Innovation (DT&I)" per JD ("What makes ITG unique as a *technology company*") — TPM/TPM-Director-Mobile-Apps + Sr PM (ITG in JD) → tech. |
| intermountain-health | Intermountain Health | 1 | selecthealth, clinical analytics | high | "Group PM – **Clinical Analytics**" (JD: "data-driven products and solutions"; row sits at **SelectHealth**, Intermountain's payer arm — division token doubles the value) → tech-lean. |
| penn-medicine | Penn Medicine | 1 | penndna, digital | high | "Lead PM" — JD (indeed, 4.2k): "Department: **PennDnA** Product Management" (Penn's data/digital division) → tech via JD; title-only = review. |
| chg-healthcare | CHG Healthcare | 2 | — (referral) | high | **healthcare STAFFING** (JD: "invented the locum tenens staffing model… largest physician staffing firm") that landed in the payer slice on its 'healthcare' name. Rows are internal TPM/Quality-Engineering (tech-lean, keep) but the company routes to the **staffing cluster** — and must NOT be hit by payer seeds (exact-key only; a substring 'health'/'healthcare' seed would FP it). |

### N6 title rule (calibrated; mirrors T1's N3B ordering)

Ordered, applied ONLY to companies in the **payer seed** (below):

1. `companyKey ∈ HEALTHTECH_GUARD` → **tech** (athenahealth, cedar, epic/epic-games,
   zocdoc, nextgen, oscar-health-insurance, optum, majesco, waystar/availity class —
   see guard list) — skip everything.
2. title/JD division token (Optum/UHC Digital/Centerwell/Evernorth/Digital
   Pharmacy/Applied AI/ITG/PennDnA/SelectHealth — §4 allowlist) → **tech**
   (sector_evidence='division').
3. title ~ `\b(?:medicare|medicaid|insurance\s+products?|products?\s*&\s*benefits|patient\s+support|hub\s+services?|benefits?\s+administration)\b`
   → **business (FP)** — fires BEFORE generic tech tokens: this is the only ordering
   that reproduces the S38 call on Humana "Senior *Technical* PM – Insurance
   Products & Benefits". (Patient HUB: the Neumeric/N6 row; token `hub services`.)
4. title ~ `\b(?:technic\w*|technolog\w*|digital|data|platform|api|\bai\b|\bml\b|interoperab\w*|analytics|software|cloud|cyber|servicenow|automation)\b`
   → **tech-lean** (title rescue).
5. else → **review** (JD spot-check).

Tokens deliberately NOT in the business regex (verified FP-causing):
- `payer` / `payer enrollment` — athenahealth software feature (guard-load-bearing);
- bare `patient` — Cedar Patient *Data Platform*; `pharmacy` bare is a rescue token
  (Humana Digital Pharmacy), not business;
- `benefits` bare — HCA/HR contexts; only the compound `products & benefits` /
  `insurance products` forms fire;
- `claims`, `network` — UHG "Director of Network Programs" stays review (not auto-FP);
  Optum "Facilities Claims Review" (sect=jd row, Optum Insight) is a data-product role.
- `plan` — collides with platform/plan-design noise; use `medicare|medicaid` instead.

Measured on the cluster (title-only, no JD): 30 pending → 25 tech (9 guard + 2
division + 14 title) + 5 review; 9 sect=jd → 4 tech + 1 business (the Humana
prototype, correctly) + 3 review + 1 guard. JD moves +3 review→tech (Penn PennDnA,
HCA ITG, Humana enterprise-tech) and confirms 0 business FPs among pending rows.
**The payer cluster is tech-heavy like the bank cluster: the business-product FP
risk is latent (future re-sweeps), not present in this corpus.**

### Payer seed (deny-side; company_seed_key-normalized) — for future sweeps

`humana`, `unitedhealth` (from "UnitedHealth Group"), `cvs health`, `cigna`,
`the cigna`, `kaiser permanente`, `aetna`, `centene`, `elevance` (aetna/centene/
elevance have 0 rows now — seed for the next crawl). Allstate is S39-T1's (N3B
insurer bucket), not N6's. Guard list (never hit): athenahealth, cedar,
epic-games (homonym: any `epic` seed exact-key only), zocdoc, nextgen healthcare,
**oscar-health-insurance** (in corpus, 2 sect=jd rows: "Group PM, Lucie Platform",
"first health insurance company built around a full stack technology platform" —
insurtech), **optum** (in corpus as its own employer: "Director of Product,
Facilities Claims Review", Optum Insight data products), **majesco** (in corpus:
"PO Director- Underwriting & AI Innovation" — insurance software vendor;
`underwriting` must not fire), waystar/availity/change-healthcare class.

---

## §2 Industrial / defense / CPG / auto — company table + deny seeds

### nontech → G3 deny seeds (exact-key, normalized = company_seed_key output)

| company (names in slice) | companyKey(s) | rows | seed(s) to write | conf | rationale |
|---|---|---|---|---|---|
| Stanley Black & Decker / …, Inc. / Stanley Black and Decker | stanley-black-decker, stanley-black-decker-inc, stanley-black-and-decker | 4 | `stanley black & decker` + `stanley black and decker` (+ `stanley black &amp decker` variant, §5) | high | all rows = DEWALT hand-tools / construction hard goods PMs (N4 class). NOTE: `and` vs `&` = two distinct keys. |
| Uline / Uline Inc. | uline | 2 | `uline` | high | shipping/packaging distributor; catalog product-line + "Associate PM – Packaging Products" (N4 reconfirm). |
| Kohler | kohler | 1 | `kohler` | high | "Manufacturing PM — kitchen, bath, power solutions" (N4 reconfirm; full JD = physical portfolio). |
| HNI Corporation | hni-corporation | 1 | `hni` | high | HBF furniture/textiles subsidiary ("Head of Product, Textiles & Furniture", N4). |
| Terumo Medical Corporation | terumo-medical-corporation | 1 | `terumo medical` | high | "Sr. PM – Cardiology" device line; JD = classic device marketing deliverables (N5). |
| SHD Composite Materials Inc | shd-composite-materials-inc | 1 | `shd composite materials` | high | "Aerospace and Defense PM" for thermoset prepregs (N4). |
| McDonald's | mcdonald-s | 3 | `mcdonald s` (from "McDonald's") — **deny + division rescue** | high | restaurant co, but **JD overturns the pure-nontech pre-cast**: all 3 rows are "Technical Product Management" in McD's digital org ("Double Down on the 3Ds — Delivery, Digital and Drive Thru… accelerate technology innovation"). Deny-seed + allowlist (below) rescues all 3 as `sector_evidence='division'` (matches T3 §3's candidate). |
| Procter &amp; Gamble | procter-gamble | 1 | already seeded (`procter & gamble`, `p&g`) — **but the seed MISSES this row** (§5 finding: key = `procter &amp gamble`) | high | the row itself is TECH: "Sr TPM – Walmart Customer Team" (P&G IT; SQL/Python/Databricks, Agile; "deliver IT to help P&G win") → even after the §5 fix it deny-hits then survives via `g3_jd_override` (JD has `roadmap`). P&G verdict: mixed (real IT org), deny+JD-override is correct behavior. |

### mixed — deny-seed + DIVISION_ALLOWLIST rescue (G3 semantics)

| companyKey | company | rows | division-allowlist | conf | rationale |
|---|---|---|---|---|---|
| ford-motor-company | Ford Motor Company | 4 | enterprise technology, integrated services, model e, digital, software, data | high | "Group PM, Non-Vehicle eCommerce" ×2 → **Enterprise Technology** (JD: "Enterprise Technology plays a critical part…") = tech; "Group PM, Transformation & Product Ops" ×2 → **Integrated Services** (JD: "integrating hardware, software and services… OTA-driven experiences… connected, digital platforms") = tech-lean. sect=jd rows (Director PM Electrification = "digital product strategy", Data PM) confirm the digital org. |
| general-motors | General Motors | 4 | software, energy, digital, data, ai, technology | high | "Sr PM –Residential Energy **Software**" ×2 (GM Energy ecosystem — software in title); "Product **Cybersecurity** TPM" (Product Cybersecurity org); "Sr PM – ADAS" (software-defined-vehicle, JD leans hardware/battery — tech-lean mixed). sect=jd: AV Data Tools (tech). |
| ge-aerospace | GE Aerospace | 2 | data product marketplace, digital technology, data, technology | high | "Sr Staff TPM – **Data Product Marketplace**, Defense & Systems Data Fabric" (catalog/self-service workflows) = TP-lean (S38 review → resolved tech); "SAP Inventory TPM" (JD: "hiring a **Digital Technology** professional", greenfield S/4HANA) = internal-ERP review — stays review, division tokens correctly do NOT rescue it. |
| ge-vernova | GE Vernova | 1 | ai, software, data, technology | med | "Senior PM AI" — enterprise AI products (GridOS/electrification software co-adjacent). |
| boeing | Boeing | 1 | mission system software, software, digital, cyber | high | "PO (Experienced and Senior)" — JD: "**Mission System Software** team" → tech via JD; title-only = review. |
| raytheon | Raytheon | 2 | cyber, cybersecurity, software, digital | med | "Principal Cybersecurity Engineer – Product Owner" ×2 (dup pair adzuna+dice, RTX cyber = tech-lean). |
| siemens | Siemens | 2 | grid software, software, digital industries, technical | high | "Head of Product – Grid Planning" = **Siemens Grid Software** (JD: "autonomous grid management… software and digital technology") → tech; "Technical PO" (Electrification & Automation) → title rescue. |
| caterpillar | Caterpillar, Inc. / Caterpillar | 2 | technical, technology, digital, data | high | "Technical PM (Safety & Compliance)" + "Technical PM" — both JD "Career Area: **Technology, Digital and Data**" = internal-systems tech-lean (S38 review → resolved tech-lean). |
| honeywell-technologies | Honeywell Technologies | 1 | forge, software, connected, digital | med | row = **AMI metering hardware** ("networking products for electric and gas… AMI metering market", Offering Mgmt) → FP-lean/bucket; Honeywell overall is mixed (Forge software) so seed `honeywell` + allowlist, and this row correctly falls through to bucket/review. Do NOT seed Honeywell as pure nontech. |
| pepsico | Pepsico | 1 | data & analytics, d&ai, data, digital | high | "Data PM" — JD: "**PepsiCo Data & Analytics (D&Ai)**… platform of data products" → tech (division). |
| emerson | Emerson | 1 | software, technical, test software | high | "Technical PM" — JD: "PM for **Test software**… Electronics, Electromechanical and Embedded SW Test" → software product. |
| toyota-automated-logistics | Toyota Automated Logistics | 1 | software, technology | high | "Software PM" — JD: "business owner for high profile **automation software products**… TAL software offerings" → tech. |
| mcdonald-s | McDonald's | 3 | technical product, mcdonald's digital, technology, digital | high | (§2 deny table — listed here for the allowlist entry.) |

### tech-lean keep (no deny; includes cross-cluster + T3-seeded)

| companyKey(s) | company | rows | call |
|---|---|---|---|
| caci, caci-international, caci-international-inc | CACI / CACI International (, Inc.) | 8 | **JD overturns T3 §3's provisional nontech listing**: every row is "Job Category: Information Technology" / "join our software engineering team" / DevSecOps / C-UxS open-architecture software → gov-IT software. TECH_SEED add (med-high). 3 keys, all seed-normalize to `caci`. |
| hii-mission-technologies | HII Mission Technologies | 6 | Enlighten (HII sub) JD: "big data solution development and deployment, cloud-based services, software and systems engineering, cyber, data science" → defense-tech software. TECH_SEED add (med-high). T3 §3 nontech listing overturned. |
| leidos | Leidos | 2 | SRE Product Owner ("reliability and platform capabilities for mission-critical systems"), Automation & Intelligence w/ Splunk → gov-IT software. TECH_SEED add (med-high). |
| deloitte | Deloitte | 5 | consulting, mixed tech-lean: BankingSuite (Converge FSI software products); Appian PM (low-code platform practice); TPM Global CoRe (DDAI — Digital, Data, Analytics & Innovation); ConvergeHEALTH (S38 review → tech-lean). No seed; keep, title tokens rescue. |
| accenture | Accenture | 2 | Accenture Federal Services "technology consulting" — PO + AI TPM → tech-lean keep, no seed. |
| warby-parker | Warby Parker | 1 | DTC e-comm w/ real software org; row = "Business Systems PM" (JD: "leading and optimizing technology solutions" for supply-chain systems) → tech-lean. TECH_SEED add (med). |
| nokia-global, prime-video-amp-amazon-mgm-studios | Nokia Global / Prime Video & Amazon MGM Studios | 2 | already T3 TECH_SEED (no duplicate fold entries). |
| morgan-stanley, hyundai-capital-america | Morgan Stanley / Hyundai Capital America | 4 | **T1's calls stand** (Morgan Stanley: 2 tech-lean [cyber TPM, crypto PO] + 1 review [QNR]; Hyundai Capital: review, business-lean captive finance). Cross-cluster rows — not re-adjudicated here. |
| elite-technical | Elite Technical | 2 | **unflagged IT staffing** (Reston VA): "Our client has an immediate job opportunity…", "Absolutely no third parties… W2 then convert" → client placements (ServiceNow PO, AI PO). Referral → staffing cluster (N7 detector + STAFF_BRANDS candidate). Homepage Cloudflare-blocked; JD conclusive. |
| pinnacle-technical-resources | Pinnacle Technical Resources | 2 | **unflagged IT staffing**: "PM - Lead - W2 Only… collaborate with… Discover teams" (bank placement); "PO – Intraday Liquidity & Treasury Technology" ("Finance Analyst 4 – Contingent… contract till Dec 2027") → treasury-token territory is T1's N3; employer field = agency. Referral → staffing cluster. Homepage domain-parked. |
| sts-technical-services | STS Technical Services | 1 | staffing-flagged already; **web-verified**: ststechnical.com = "Workforce Solutions, Engineering & Additive Manufacturing". Row = Epicor ERP-PO placement at a manufacturer → N4/N7 path, not a sector deny. |

Measured fold effect on the 71 industrial pending rows (title-only): 24 tech-lean
keep + 12 division-rescue + 3 deny→rescue (McD) + 10 deny→bucket (SBD 4, Uline 2,
Kohler/HNI/Terumo/SHD 1 ea) + 1 deny→JD-override (P&G) + 10 mixed-review + 11
cross-cluster/staffing. JD moves 8 of the 10 mixed-review → tech (Ford eCommerce ×2,
Ford Transformation ×2, GM ADAS + GM Product-Cybersecurity, Boeing, Siemens Grid);
GE-SAP stays review; Honeywell AMI-hardware → bucket. **Net: 11 rows auto-bucketed,
1 JD-override keep, 1 review-keep, 58 kept.**

---

## §3 Board rows — attribution-FP approach confirmed

Both rows are the **same talent.com public-notice pool posting** ("This announcement
serves as public notice… vacancies may be filled for up to 6 m[onths]", Gwynn Oak MD,
distinct talent.com view-ids) for a "Product Manager / Senior Product Manager"
register — one rehosted with the **board as employer** ("US Government Jobs - Other
Agencies", already in `BOARD_EMPLOYER_SEED`), one carrying the real agency
("Social Security Administration").

**Confirmed approach (no change needed):**
1. Board row → `employer_anonymized` flag + **keep** (never silently drop) +
   merge-excluded per F14 — `is_board_employer()` already fires ("us government
   jobs").
2. SSA row → genuine-agency employer; sector = government/public (SSA runs real
   digital-modernization product teams). Desc is a stub public notice with zero
   `_JD_STRONG/_JD_WEAK` markers → correctly stays **pending/review**, flagged not
   dropped.
3. Extra finding: this is also an **N8-style cross-employer duplicate** (same req
   under two employer strings → companyKeys differ → merge keys will never
   collide). Flag for the dedup review queue; do not merge (one side is an
   anonymized employer, F14 excludes it from merge eligibility anyway).

---

## §4 Fold-ready seed lists

### TECH_SEED additions (net-new beyond T3's 196 keys; companyKey form)

```python
TECH_SEED_ADD = {
    # key: (rows, confidence, rationale)
    "cedar":                          (1,  "high",     "healthcare-payments fintech; Patient Data Platform (JD-verified). Guard: 'patient' token must not FP."),
    "caci":                           (8,  "med-high", "defense IT services; all rows 'Job Category: Information Technology'/software-engineering (JD). 3 keys: caci, caci-international, caci-international-inc."),
    "hii-mission-technologies":       (6,  "med-high", "defense tech (Enlighten: big-data/cloud/software/systems engineering, JD). T3 §3 nontech listing overturned."),
    "leidos":                         (2,  "med-high", "gov IT; SRE/platform PO for mission-critical systems (JD)."),
    "warby-parker":                   (1,  "med",      "DTC e-comm with real software org; row = Business Systems PM (supply-chain tech solutions, JD)."),
}
# 7 keys / 18 pending rows resolved as roster-tech.
# NOT duplicated: athenahealth, epic-games, nokia-global, prime-video-amp-amazon-mgm-studios (T3 §1).
# Guard-only (0 pending rows; add to HEALTHTECH_GUARD, not TECH_SEED): oscar-health-insurance, optum, majesco, zocdoc, nextgen.
```

### NONTECH_SEED (deny) additions (exact-key normalized = company_seed_key output)

```python
NONTECH_SEED_ADD = [
    "stanley black & decker",        # 3 keys → 4 rows (DEWALT hand tools)
    "stanley black and decker",      # the 'and' variant is a DISTINCT key — both required
    "kohler",                        # 1 (N4 reconfirm)
    "uline",                         # 2 (covers 'Uline' and 'Uline Inc.')
    "hni corporation",               # → key 'hni'; 1 (N4)
    "terumo medical",                # 1 (N5 cardiology device line)
    "shd composite materials",       # 1 (N4 aerospace composites)
    "mcdonald s",                    # 3 — deny + division rescue (see allowlist); from "McDonald's"
    # already seeded (no-op, listed for completeness): "procter & gamble", "p&g",
    #   "honeywell" is NOT added (mixed — see allowlist), "caterpillar" NOT added (mixed).
]
# Payer-side deny seeds (N6, future-sweep value): "humana", "unitedhealth", "cvs health",
#   "cigna", "the cigna", "kaiser permanente", "aetna", "centene", "elevance"
#   (see §1; all pending payer rows are tech-rescued today — 0 auto-FPs).
```

### DIVISION_ALLOWLIST additions ({companyKey: [keywords]} — match haystack = company + title + JD)

```python
DIVISION_ALLOWLIST_ADD = {
    # payers (N6)
    "unitedhealth-group":  ["optum", "optum tech", "uhc digital", "technology"],
    "humana":              ["centerwell", "digital pharmacy", "pharmacy", "technology"],
    "cigna":               ["evernorth", "applied ai"],
    "cvs-health":          ["cvs digital", "interoperability"],
    "kaiser-permanente":   ["technology", "clinical applications"],
    "hca-healthcare":      ["itg", "dt&i", "digital transformation", "information technology group"],
    "intermountain-health": ["selecthealth", "clinical analytics"],
    "penn-medicine":       ["penndna", "digital"],
    # industrial (G3 mixed)
    "mcdonald-s":          ["technical product", "mcdonald's digital", "technology", "digital"],
    "ford-motor-company":  ["enterprise technology", "integrated services", "model e", "digital", "software", "data"],
    "general-motors":      ["software", "energy", "digital", "data", "ai", "technology"],
    "ge-aerospace":        ["data product marketplace", "digital technology", "data", "technology"],
    "ge-vernova":          ["ai", "software", "data", "technology"],
    "boeing":              ["mission system software", "software", "digital", "cyber"],
    "raytheon":            ["cyber", "cybersecurity", "software", "digital"],
    "siemens":             ["grid software", "software", "digital industries", "technical"],
    "caterpillar":         ["technical", "technology", "digital", "data"],
    "honeywell-technologies": ["forge", "software", "connected", "digital"],  # row is AMI hardware → correctly NOT rescued
    "pepsico":             ["data & analytics", "d&ai", "data", "digital"],
    "emerson":             ["software", "technical", "test software"],
    "toyota-automated-logistics": ["software", "technology"],
    "procter-gamble":      ["information technology", "data & analytics"],   # on top of existing pg seeds
}
```

### Staffing-cluster referrals (not sector seeds; route to N7/STAFF_BRANDS)

`elite-technical` (2 rows), `pinnacle-technical-resources` (2 rows) — unflagged IT
staffing (no STAFF_TOKENS/BRANDS match; "technical"/"resources" in the name
masquerades as tech); `chg-healthcare` (2 rows) — healthcare staffing in the payer
slice. Candidate STAFF_BRANDS additions + N7 screening-title detector territory.
`sts-technical-services` already flagged (web-verified).

---

## §5 Guard findings (pipeline bugs — fix before folding)

1. **HTML-entity + '&' + 'the' normalization gaps defeat exact-key seeds** (the
   fold blocker): `company_seed_key("Procter &amp; Gamble")` = `procter &amp gamble`
   (≠ seeded `procter & gamble` — the pending P&G row is **not deny-hit today**);
   `"Procter&Gamble"` → `procter&gamble` (miss); `"The Cigna Group"` → `the cigna`
   (a `cigna` seed misses); `"Stanley Black &amp; Decker"` → third SBD variant;
   entity even propagates into companyKeys (`prime-video-amp-amazon-mgm-studios`).
   Fix in `company_seed_key`: `html.unescape()` + `&`→space-collapse + strip
   leading `the ` (keep `&`-seed compat by also seeding the space-collapsed form),
   or seed every observed variant. **Must land in the same PR as §4.**
2. **Epic homonym**: `epic-games` (game-engine tech, T3-seeded) sits in the payer
   slice; an `epic` healthtech seed is exact-key-safe but any substring/prefix
   match FPs it. Symmetrically athenahealth's "Payer Enrollment" title proves
   payer business tokens (`payer`, `insurance`) must stay company-gated — the
   HEALTHTECH_GUARD list is load-bearing, same design as T1's FINTECH_GUARD.
3. **Unflagged staffing agencies inside both slices** (Elite Technical, Pinnacle
   Technical Resources, CHG Healthcare — 6 rows): zero staffing flags (name has no
   staff token/brand); rows are client placements incl. a treasury-token bank PO
   (Pinnacle) that overlaps T1's N3 vocabulary. Without the staffing-cluster
   referral these rows get sector-verdicted on the *agency* name — wrong employer
   attribution. Also `morgan-stanley` + `hyundai-capital-america` appear in the
   industrial slice but are T1's bank-cluster property — adjudication ownership
   must follow the company, not the slice.

## Hand-off (next actions)

1. Fix §5-1 normalizer (html-unescape, & collapse, leading-'the' strip) + unit-test
   against the observed variants; re-run `_PG_SEED_KEYS` build.
2. Fold §4 lists into `ingest/jobsearch/rolefamilies.py` alongside T3's TECH_SEED
   and T1's N3B (same PR): payer seed + HEALTHTECH_GUARD + N6 ordered rule (§1);
   industrial NONTECH_SEED + DIVISION_ALLOWLIST (§4).
3. Re-run over the 1,999 pending rows: this cluster resolves 30 payer + 71
   industrial + 2 board = 103 rows (18 roster-tech via new TECH_SEED, ~47
   division/title/JD tech keeps, 11 deny-buckets, 2 review, 23 staffing/cross-cluster
   referrals stay for their owning clusters).
4. Staffing cluster (S38 priority order: banks ✓ → staffing → payers ✓ →
   industrial ✓) is now the critical path — take Elite/Pinnacle/CHG + T3's
   unflagged list (motion-recruitment family, apex, kforce, next-step-systems, ltm,
   j-vers, photon).
