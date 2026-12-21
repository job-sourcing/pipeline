# S39-T2b — Mid-tail pending-cluster triage (91 companies / 422 rows)

**Agent:** S39-T2b (READ-ONLY on repo data; this file + one worklog entry; no git ops)
**Inputs:** `audit/s39/triage-slice-midtail.csv` (91 companies, ≥3 pending rows each, 422 rows
— none in the T1 banks / T2a payer-industrial / board slices), `ingest/data/ui/roles-pm.json`
(2,937 rows; pending = `sectorEvidence` empty/`pending`), prior adjudications built on:
S39-T1 `audit/s39/triage-banks.md`, S39-T3 `audit/s39/triage-bigtech-allowlist.md`.
**Method:** company-identity call first (brand knowledge), then JD text from the bundle
(`desc` field) for every ambiguous company — **note: the slice CSV's `jdMaxLen`/`jdRowsNonEmpty`
columns are all 0, which is a slice-generation bug** (they were computed against a
`description` field; the real field is `desc`). Actual JD text exists for 87/91 companies
(only board-source rows — bytedance, webull, tp-link, riot-games — lack it). ~32 companies'
JDs read in full or part; 0 public fetches needed (JD text + brand knowledge sufficed).
Row counts use the CSV slice numbers (422) as canonical; the JSON exact-key pending count
for these 91 keys is 428 (+6 drift on 5 keys: servicenow 6, incedo 5, software-guidance-
assistance 5, mmd-services 4, johnson-johnson 4 — snapshot/dedup drift, flagged for the fold).

## §0 Verdict summary

| verdict | companies | rows (of 422) | share |
|---|---|---|---|
| tech (TECH_SEED confirm) | 28 | 98 | 23.2% |
| staffing/consulting (agency-grade) | 40 | 196 | 46.4% |
| mixed (division-allowlist) | 17 | 110 | 26.1% |
| nontech (NONTECH deny) | 4 | 12 | 2.8% |
| unknown (honest pending) | 2 | 6 | 1.4% |

Rows fully resolved (tech + agency + nontech + division-rescuable mixed) = **361/422 = 85.5%**;
left pending = 55 mixed business-side rows + 6 unknown = **61 rows (14.5%)**. Conservative
headline (rule (c) honored — no guessed tech): tech+agency+nontech only = 306/422 = 72.5%.

## §1 Verdict table (91 rows)

Confidence: high = brand identity + JD/title unambiguous; med = one strong signal
(title pattern or single JD); low = would have been a guess (none of the 91 fell here).

### tech — TECH_SEED allowlist candidates (28 companies / 98 rows)

| companyKey | verdict | rows | conf | rationale |
|---|---|---|---|---|
| bytedance | tech | 5 | high | TikTok/PICO consumer internet; board rows = Compute/IaaS AI-infra + PICO Store PM (no JD; brand) |
| servicenow | tech | 4 | high | enterprise SaaS; Conversational-AI, Quote-to-Cash, Microsoft-partnership platform PMs (T3 seed) |
| anduril-industries | tech | 5 | med | defense-tech; ArsenalOS software lead + autonomy/Intel-Sys PMs; HAZARD: physical programs + 1 product-sourcing-eng row (T3) |
| webull | tech | 4 | high | trading-platform fintech; API Solutions / Market Data / Prime Services PMs (T1+T3) |
| transunion | tech | 4 | med | credit-bureau **data-analytics software**; Alt-Data, B2B portals, Analytics-Enablement are software lines (T3; bureau-line hazard noted) |
| trans-union-llc | tech | 4 | med | TransUnion name variant, same rows family (T3) |
| webmd | tech | 4 | med | internet health-media; JD: "public and private online portals" (WebMD/Medscape) — PM = digital product (T3) |
| red-ventures | tech | 4 | med | digital-media/internet portfolio; JD: "AI-enabled applications, proprietary distribution"; all rows AI PM (T3) |
| finario | tech | 4 | high | financial-planning SaaS, Stamford CT (T3) |
| volta | tech | 4 | med-high | AI-inference infra — Control Plane / Inference & Token Factory / Orchestration GPMs, Palo Alto (T3; collision vs defunct Volta Charging noted) |
| lexisnexis | tech | 4 | med | legal data/analytics software (RELX); Life-Sciences portfolio + Sr PMs (T3; publishing-side hazard) |
| wolters-kluwer | tech | 4 | med | legal/health SaaS — UpToDate Expert-AI, eOriginal e-closing (T3; publishing side hazard) |
| autodesk | tech | 3 | high | design software; Forma Preconstruction, Platform Trust (T3) |
| netapp | tech | 3 | med-high | storage HW+SW, hardware rule (T3) |
| palo-alto-networks | tech | 3 | high | cybersecurity software; SD-WAN GTM, Chronosphere (T3) |
| riot-games | tech | 3 | high | game software; VALORANT dev-tooling, Publishing Platform TPMs (T3) |
| tp-link-usa-corp | tech | 3 | med-high | networking hardware (hardware rule); SaaS & Mobile App Experience row (T3) |
| toast | tech | 3 | med-high | restaurant POS SaaS; Voice AI, Data Governance, Delivery Services (T3) |
| instacart | tech | 3 | med-high | grocery marketplace platform; Ad Formats, Order Quality, Retailer App Platform (T3) |
| ebay | tech | 3 | high | internet marketplace; Sr TPM Anaplan rows (T3) |
| procore-technologies | tech | 3 | high | construction SaaS (T3) |
| adp | tech | 3 | med-high | HCM/payroll SaaS; JD: "next-gen AI-native HCM platform" (T3) |
| globalfoundries | tech | 3 | med-high | semiconductor foundry (hardware rule); Quantum Photonics PMs (T3) |
| early-warning-services-llc | tech | 3 | med-high | Zelle/Paze payments software; JD: "powered the U.S. financial system… Zelle, Paze" (T3) |
| onto | tech | 3 | med | JD confirms Onto Innovation: 3D metrology/litho equipment, hardware rule (T3; key-identity caveat kept) |
| dualentry | tech | 3 | med | accounting-software startup, NYC (T3) |
| altruist | tech | 3 | high | fintech advisory-custody platform software (T1+T3) |
| spotify | tech | 3 | high | music-streaming software; Artist Products, Audiobooks (T3) |

### staffing/consulting — agency evidence-grade, keep flagged (40 companies / 196 rows)

Do NOT propose drops (~96% repost doctrine). "ev=N" = rows already carrying
`staffingEvidence:agency`; the rest need the flag applied at fold.

| companyKey | verdict | rows | conf | rationale |
|---|---|---|---|---|
| motion-recruitment-partners-llc | agency | 22 | high | IT staffing firm (flagged, ev=all); client reposts: payments-infra, Guidewire, ERP start-up PM roles |
| apex-systems | agency | 16 | high | ASC staffing giant (flagged, ev=all); reposted client PM/TPM roles incl. "IT - Product Manager/Technology" |
| kforce-technology-staffing | agency | 12 | high | staffing (flagged, ev=all); reposts incl. Store-Systems/ShiftSmart (Walmart-flavor) client roles |
| randstad-digital | agency | 8 | high | Randstad digital staffing arm (flagged, ev=all); Agentforce/Marketing-Cloud client posts |
| photon | agency | 6 | med | digital-engineering IT consultancy ("powered Digital Experiences for the Fortune 500"); PayFac/AI-Solutions PMs are client-platform roles; direct-FTE note |
| insight-global | agency | 6 | high | staffing (flagged, ev=all); generic client PM/PO reposts |
| next-step-systems | agency | 5 | med | IT staffing (unflagged); coded "Work From Home - G/M" AI-PM posts, no client name — T3 flagged as suspect, JDs confirm pattern |
| ptr-global | agency | 5 | high | staffing (flagged, ev=all); TV+ Publicity, Treasury-Tech, Liquidity client reposts |
| agile-resources-inc | agency | 5 | high | staffing (flagged, ev=all); Reston TPM reposts |
| judge-group-inc | agency | 5 | high | staffing (flagged, ev=all); Digital PM / R&D client reposts |
| eliassen-group | agency | 5 | high | staffing (flagged, ev=all); AdTech PO/BA client reposts |
| robert-half | agency | 5 | high | staffing (flagged, ev=all); Protivity-flavor reposts |
| motion-recruitment | agency | 5 | high | same firm as -llc key (flagged, ev=all); GenAI PO reposts |
| synechron | agency | 4 | med | fintech IT consulting ("global consulting firm… servicing financial services firms"); Banking&Data/CRM POs = client placements |
| incedo-inc | agency | 4 | med | "US-based consulting, data science and technology services firm" per JD; Digital-Payments/Wealth-Mgmt client roles |
| govcio | agency | 4 | med | federal IT-services consultancy; direct-FTE Senior PM on VHA Office-of-Connected-Care product (FHIR data gov) — **direct-role caveat, see §2 note** |
| lumen-solutions-group-inc | agency | 4 | high | self-described "IT consulting + **IT Staffing**" services firm; ServiceNow/Network-Infra placements |
| inspyr-solutions | agency | 4 | high | staffing (unflagged): "6 month contract to hire, $70–$75/hr" — placement pricing in JD |
| system-one | agency | 4 | high | staffing/engineering-services (unflagged): "Contract To Hire, $73/hr" in JD; Reston AI PO roles |
| yoh-a-day-zimmerman-company | agency | 4 | high | Yoh = Day & Zimmermann staffing arm: "join our **insurance and mobility client**", "6-Month Contract W2 Only" |
| compri-consulting | agency | 4 | high | staffing (flagged, ev=all); Boulder PO reposts |
| software-guidance-assistance | agency | 4 | high | SGA staffing (flagged, ev=all); WealthTech&AI / TPM reposts |
| harnham | agency | 4 | high | data/AI search firm (flagged, ev=all); Head-of-Product searches for clients |
| manpowergroup | agency | 3 | high | world's #3 staffing firm (unflagged in slice): "**Our client**, a leading financial services provider… $80/hr W2" |
| ltm | agency | 3 | high | = LTIMindtree ("global technology consulting and digital solutions company" per JD); ServiceNow / Capital-Markets client roles |
| j-vers-llc | agency | 3 | high | micro-staffing firm (unflagged); reposts on behalf of clients: Kohler Digital (Ann Sacks), Greensboro IT modernization |
| bc-forward | agency | 3 | high | "IT consulting and **workforce solutions** firm" per JD; 12-month $/hr W2 contract posts |
| clearbridge-technology-group | agency | 3 | high | "**Our client**, a leading Government Systems Integrator, is in need of 8 Product Owners for initial 12 month contracts" |
| blue-signal-search | agency | 3 | high | executive search firm (unflagged); "Our client is building…" / "A global industrial manufacturing organization is seeking…" — pure reposts |
| producto | agency | 3 | high | product-exec search/consultancy (unflagged); "We are kicking off a search…", "We've just onboarded a … HealthTech organization" |
| raft | agency | 3 | med | gov digital-services consultancy (TeamRaft): "programs we support" for federal clients; direct-FTE caveat like GovCIO |
| mitchell-martin-inc | agency | 3 | high | staffing (flagged, ev=all); generic PM reposts |
| mmd-services | agency | 3 | high | staffing (flagged, ev=all); Chicago PM/IT-PM reposts |
| jobot | agency | 3 | high | staffing (flagged, ev=all); Automotive F&I / Electronics-Hardware client reposts |
| genesis10 | agency | 3 | high | staffing (flagged, ev=all); Tech-Delivery PO reposts |
| vega-consulting-solutions | agency | 3 | high | staffing (flagged, ev=all); ServiceNow c2h + AI-Healthcare client posts |
| jsr-tech-consulting | agency | 3 | high | IT staffing (flagged, ev=all); generic PO reposts |
| aditi-consulting | agency | 3 | high | staffing (flagged, ev=all); TPM/PM reposts |
| mindlance | agency | 3 | high | staffing (flagged, ev=all); Vendavo PO repost |
| servit-consulting-llc | agency | 3 | high | IT staffing (flagged, ev=all); Commercial-Lending PO, "W2 Only" row |

(Agency = 40 companies / 196 rows. All stay keep+flagged — no drops proposed, per the
~96% repost doctrine.)

### mixed — division-allowlist (17 companies / 110 rows; 55 rows rescue-eligible)

"rescue" = pending rows whose company+title contains the division keyword.

| companyKey | verdict | rows | conf | rationale |
|---|---|---|---|---|
| bny | mixed | 22 | med-high | global bank; 8/22 rescue — Technical PM, AI Security, AI Hub, Digital Assets (T1 JD pass scored 12/1/9 — N3B supersedes bare keywords) |
| j-p-morgan | mixed | 20 | med-high | bank; 8/20 rescue — Chase Digital Assistant, Data Platform, Employee-Platforms Data, 55ip (T1: 19/3/6) |
| citi | mixed | 14 | med-high | bank; 5/14 rescue — Digital PM, Technology PM Group Mgr (SVP), AI & Intelligent Data Platforms (T1: 11/9/0) |
| capital-one | mixed | 6 | med-high | self-styled tech bank; only 1/6 bare-keyword rescue (Risk Data) — T1's JD pass got 4/1/1; use N3B |
| citigroup | mixed | 6 | med-high | Citi name variant; 4/6 rescue — Digital Payments SB, Technology PM, Digital PM AVP |
| usaa | mixed | 4 | med-high | insurer/bank; 2/4 rescue — Digital/Technical PM rows (T3 hand-off: ["digital","technical"]) |
| ameriprise | mixed | 4 | med-high | asset mgr/insurer; 2/4 rescue — CRM Technical PM, Technical PM; Multi-Asset/Cash-Products rows are fund lines |
| blackrock | mixed | 3 | med-high | asset mgr; 3/3 rescue — Aladdin Trader / Aladdin ASO / Data PM (Aladdin = the platform software; T3 hand-off) |
| barclays | mixed | 3 | med | bank; 1/3 rescue — Fraud-IDV PO (MarTech/GRC portfolios are software-ish but corporate) |
| new-york-life-insurance-company | mixed | 3 | med | insurer; 1/3 rescue — CVP Digital PO; 2/3 Group-Benefits product-lead rows are insurance lines |
| gilead-sciences-inc | mixed | 5 | med | pharma; 4/5 rescue — Workday People-Tech, IT Data & AI POs (Clinical/PDM); 1 pharma product-mgmt row |
| merck | mixed | 4 | med | pharma; 3/4 rescue — Technical PM rows; Director Product Compliance is pharma-side |
| j-j-family-of-companies | mixed | 4 | med | pharma/medtech; 3/4 rescue — Chemistry IT Systems, Technical PO; regulatory row is device-side |
| johnson-johnson | mixed | 3 | med | J&J variant; 3/4 rescue (JSON) — Chemistry IT, Technical PM, PLM |
| edwards-lifesciences | mixed | 3 | med | medical devices; 3/3 rescue — TPM (Software), TPM (Data), Group Digital PM |
| fanatics | mixed | 3 | med | sports-commerce; 2/3 rescue — Supply Chain Technology, Trust & Safety (T3 division-rescue); Loyalty row is retail-marketing |
| jpmorgan-chase | mixed | 3 | med-high | bank; 2/3 rescue — Group AI Product Director (agentic AI), Employee-Platforms Data PM |

### nontech — NONTECH deny-seed (4 companies / 12 rows)

| companyKey | verdict | rows | conf | rationale |
|---|---|---|---|---|
| gartner | nontech | 3 | med-high | research/advisory business-services; JD: "product portfolio serving Chief Procurement Officers… procurement research portfolio"; "MVP" = Gartner's Managing-VP research rank — **new deny (not in T3 §3)** |
| blue-origin | nontech | 3 | med | aerospace mfr; TeraWave/AI TPMs are physical-program roles (T3 §3) |
| danaher-corporation | nontech | 3 | med | science/industrial conglomerate (Sunnyvale = Molecular Devices instruments); product-innovation PMs (T3 §3) |
| the-coca-cola-company | nontech | 3 | high | CPG; RGM (revenue-growth-mgmt) + service-enablement business PMs (T3 §3) |

### unknown — honest pending (2 companies / 6 rows)

| companyKey | verdict | rows | conf | rationale |
|---|---|---|---|---|
| mercury | unknown | 3 | low | homonym guard: T1 verdicts tech-fintech (guard load-bearing), T3 keeps pending (identity mercury.com vs Mercury Financial unresolved). JDs are payments-history essays (fits mercury.com blog style), SF loc fits; but "Consumer Credit Card" row fits Mercury Financial — **owner call** |
| warner-bros-discovery | unknown | 3 | low | T3 contract pin: WBD stays pending; rows skew corporate (Financial Solutions O2C, generic Sr PM, Muse "Advanced PM") |

## §2 Fold-ready seed lists

### TECH_SEED (confirmation set — 28 keys / 98 rows)

**No new keys.** Every tech verdict below was already seeded by S39-T3 §1a (or T1's tech
table for webull/altruist/early-warning). T2b's contribution = row-level confirmation for
the mid-tail slice + rationale refresh. Fold as `sector_evidence='roster'` per T3 §5 contract.

`bytedance, servicenow, anduril-industries, webull, transunion, trans-union-llc, webmd,
red-ventures, finario, volta, lexisnexis, wolters-kluwer, autodesk, netapp,
palo-alto-networks, riot-games, tp-link-usa-corp, toast, instacart, ebay,
procore-technologies, adp, globalfoundries, early-warning-services-llc, onto, dualentry,
altruist, spotify`

### NONTECH_SEED (deny, G3 path — 4 keys / 12 rows; normalized exact-key form given)

| companyKey | normalized (lowercase, legal suffix stripped) | rows | new vs T3 §3? |
|---|---|---|---|
| gartner | gartner | 3 | **NEW** (JD-verified research/advisory) |
| blue-origin | blue origin | 3 | already T3 §3 |
| danaher-corporation | danaher | 3 | already T3 §3 |
| the-coca-cola-company | coca-cola (strip "the", "company") | 3 | already T3 §3 |

### DIVISION_ALLOWLIST (17 keys / 110 rows; 55 rows fire)

| companyKey | keywords (match on company+title, case-insensitive) | rows firing |
|---|---|---|
| bny | technical, digital, ai, data | 8/22 |
| j-p-morgan | digital, data, ai, platform, 55ip | 8/20 |
| citi | digital, technology, ai, data | 5/14 |
| citigroup | digital, technology, data | 4/6 |
| capital-one | digital, technology, data, risk data | 1/6 |
| jpmorgan-chase | ai, data, platform, employee platforms | 2/3 |
| usaa | digital, technical | 2/4 |
| blackrock | aladdin, data | 3/3 |
| barclays | digital, data, fraud, idv, technology | 1/3 |
| ameriprise | technical, crm | 2/4 |
| new-york-life-insurance-company | digital | 1/3 |
| gilead-sciences-inc | data, ai, it, technology, workday | 4/5 |
| merck | technical | 3/4 |
| j-j-family-of-companies | it, technical, plm, chemistry | 3/4 |
| johnson-johnson | it, technical, plm, chemistry | 3/4 |
| edwards-lifesciences | software, data, digital | 3/3 |
| fanatics | supply chain technology, trust and safety | 2/3 |

Fold note: for the 6 bank keys, T1's JD-calibrated N3B rule (tech-division tokens fire
BEFORE bank-product tokens) resolves more rows than these bare keywords (BNY 12 vs 8,
JPMC 19 vs 8, Citi 11 vs 5, CapOne 4 vs 1) — **encode N3B, not this keyword list, for the
bank keys**; this list is the fallback for the 11 non-bank mixed keys (pharma/medtech +
fanatics + blackrock/usaa), which no other agent has claimed.

### AGENCY_GRADE (40 keys / 196 rows) — resolve `sectorEvidence='agency'`, keep flagged, NO drops

Flagged in CSV (23 keys / 133 rows; rows already carry `staffingEvidence:agency`):
`motion-recruitment-partners-llc, apex-systems, kforce-technology-staffing, randstad-digital,
insight-global, robert-half, agile-resources-inc, ptr-global, judge-group-inc, eliassen-group,
motion-recruitment, compri-consulting, software-guidance-assistance, harnham,
mitchell-martin-inc, mmd-services, jobot, genesis10, vega-consulting-solutions,
jsr-tech-consulting, aditi-consulting, mindlance, servit-consulting-llc`

Unflagged additions identified by T2b (17 keys / 63 rows; JD-verified agency/consulting —
61 of the 196 agency rows lack `staffingEvidence:agency` today and need the flag applied):
`photon, synechron, incedo-inc, govcio, lumen-solutions-group-inc, inspyr-solutions,
system-one, yoh-a-day-zimmerman-company, manpowergroup, next-step-systems, ltm, j-vers-llc,
bc-forward, clearbridge-technology-group, blue-signal-search, producto, raft`

**Owner-review note:** GovCIO, Raft, Photon, Synechron, Incedo post some **direct-FTE**
roles (not pure client reposts — e.g. GovCIO's Senior PM on the VHA OCC product). Agency
grade applied per T2b directive (mission: "staffingFlagged=yes ones + IT-consulting firms"),
but this conflicts with the T3 §3 precedent that treated CACI/HII (defense IT-services
integrators) as **nontech**. Reconcile at fold: either (a) agency for all
consultancy-posted rows, or (b) nontech-services for direct-FTE integrators. Recommendation:
keep agency (conservative, keeps them out of the tech census) and note the exception.

### UNKNOWN (stay pending — 2 keys / 6 rows)

`mercury` (homonym, T1-vs-T3 conflict — owner call), `warner-bros-discovery` (T3 pin).

## §3 Coverage math

| bucket | companies | rows | % of 422 |
|---|---|---|---|
| tech → roster (all already T3-seeded) | 28 | 98 | 23.2% |
| agency-grade (roster-exempt) | 40 | 196 | 46.4% |
| mixed → division (55 rows fire / 55 business-side stay) | 17 | 110 | 26.1% |
| nontech deny | 4 | 12 | 2.8% |
| unknown | 2 | 6 | 1.4% |
| **total** | **91** | **422** | 100% |

- **Fully resolved: 361/422 = 85.5%** (tech 98 + agency 196 + nontech 12 + division-firing 55).
- **Left pending: 61 rows (14.5%)** — 55 mixed business-side rows (bank/pharma product
  lines: BNY POM/payroll 14, JPMC payments/insurance/asset-mgmt 12, Citi cards/commerce 9,
  USAA bank/card 2, NYL group-benefits 2, Gilead/Merck/J&J pharma-side ~5, CapOne
  virtual-cards/acquisitions 5, Ameriprise fund lines 2, Barclays 2, Fanatics loyalty 1,
  WBD-style corporate 1) + 6 unknown.
- **Cross-agent double-counts (fold precedence required):** my 98 tech rows are the same
  rows T3 already resolved via TECH_SEED roster (T3's 624-row total includes them); my 9
  nontech rows overlap T3 §3 (coca-cola, danaher, blue-origin). Net-new row resolutions
  from T2b: agency 196 (61 rows lacked the agency evidence), division 55 non-bank rows,
  nontech 3 (gartner), unknown stays 0-resolved → ~254 rows newly actionable.
- **Data-quality findings for the fold:** (1) slice CSV `jdMaxLen`/`jdRowsNonEmpty` are
  uniformly 0 — wrong field name (`description` vs actual `desc`); 87/91 companies DO have
  JD text. (2) JSON pending drift +6 rows on 5 keys (servicenow, incedo, sga, mmd, jj) vs
  the CSV snapshot. (3) `citi`/`citigroup` and `j-p-morgan`/`jpmorgan-chase` are same-employer
  key pairs — fold as one logical company with merged division lists (T1 did the same).
  (4) Motion Recruitment appears under 2 keys (27 rows total).
