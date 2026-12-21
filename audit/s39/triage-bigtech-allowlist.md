# S39-T3 — Big-tech TECH_SEED allowlist for the pending sector-evidence block

**Agent:** S39-T3 (READ-ONLY on repo data; this file + one worklog entry; no git ops)
**Inputs:** `audit/s39/triage-pending-companies.csv` (1,148 company lines / 1,999 pending
rows), `ingest/data/ui/roles-pm.json` (2,937 rows; sectorEvidence `''`=pending 1,999 /
`jd` 925 / `board` 13), wave-2 audit `audit/s38_rolecampaign/fp-wave2-adjudication.md`
(§4: "the big known-tech block … is the lowest risk" → allowlist), wave-1 sector calls
`audit/s38_rolecampaign/company_sectors.csv`, D-S36-1 doctrine (DECISIONS.md,
G2-inverted: company membership is NOT tech evidence), S39-T1 banks-cluster findings
(`audit/s39/triage-banks.md`).
**Method:** adjudicated every company with ≥3 pending rows (128 companies / 814 rows) +
the 1–2-row tail for famous anchors. Row counts are computed from the JSON by
`companyKey` EXACT match (NOT substring). The extract CSV groups by (company,
companyKey), so name variants collapse: nvidia 59+1=60, amazon 20+2=22, anthropic
18+4=22, airwallex 19+3=22, fiserv 9+5=14, microsoft 8+7=15, openai 15+1=16, okx 4+2=6,
servicenow 4+2=6, athenahealth 4+3=7, amazon-web-services-aws 4+3=7. Where this file
disagrees with the CSV line count, the JSON key-aggregated number is authoritative.
Verification: 2 public page fetches (Adzuna detail pages for `volta`, `dualentry` —
title/loc only, no logins); everything else from corpus + prior-wave knowledge.
Repro: `/home/z/tmp_s39t3/compute.py` (scratch; counts below regenerated from it).

**Headline:** TECH_SEED = **196 companyKeys / 624 rows** (full-tech verdict) +
**Amazon mixed split resolving 18 of 22** → **642 of 1,999 pending rows (32.1%)**
resolved as `sector_evidence='roster'`; 21.9% of the full 2,937-row bundle. Remaining
1,357 pending rows are 65% unknown mid-tail (1–2-row companies) + the already-planned
staffing/consulting/banks/payers clusters. Board rows: 192 of 195 resolved.

---

## §1 The TECH_SEED list

Verdict **tech** (full allowlist — every row from the key gets
`sector_evidence='roster'`). Sorted by rows resolved, desc. Two tiers:
**1a main block** (mission-named anchors + companies with ≥3 pending rows,
451 rows over 54 keys) and
**1b anchor tail** (1–2 rows, famous/unambiguous software-internet-hardware-tech
employers, 173 rows over 142 keys — same rule, lower coverage weight,
grade-limited). Confidence: high / med-high / med / med-low; hazards in the rationale.

### 1a Main block (mission-named + ≥3 rows)

| companyKey | rows | conf | rationale |
|---|---|---|---|
| `nvidia` | 60 | high | GPU/AI silicon + platform; wave-1 hardware-KEPT owner call |
| `indeed` | 47 | high | job-search internet platform; PM=software product |
| `netflix` | 31 | high | streaming software product co (owner call; mission-named) |
| `google` | 25 | high | internet giant |
| `airwallex` | 22 | high | cross-border payments platform software |
| `anthropic` | 22 | high | AI lab (Claude) |
| `openai` | 16 | high | AI lab |
| `microsoft` | 15 | high | software giant |
| `fiserv` | 14 | med | fintech/payments software vendor (bank-software vendor, S39-T1 guard); HAZARD card/processing business lines + Clover hardware |
| `lenovo` | 12 | high | PC OEM; wave-1 hardware-KEPT owner call |
| `oracle` | 11 | high | enterprise software |
| `coinbase` | 8 | high | crypto exchange software |
| `visa` | 7 | med | payments network software; HAZARD card/commercial business-product titles |
| `trinet` | 7 | med-high | PEO with SaaS platform (wave-1 true) |
| `bloomberg` | 7 | med-high | Terminal/data/finance software; HAZARD media/journalism side |
| `athenahealth` | 7 | high | EHR/practice SaaS |
| `amazon-web-services-aws` | 7 | high | AWS cloud (distinct key; wave-1 true) |
| `servicenow` | 6 | high | enterprise SaaS |
| `affirm` | 6 | med-high | BNPL software platform; HAZARD card-product titles |
| `okx` | 6 | high | crypto exchange software |
| `mastercard` | 5 | med | payments network software; HAZARD card-product titles |
| `bytedance` | 5 | high | consumer internet apps (TikTok) |
| `anduril-industries` | 5 | med | defense-tech, software-heavy (ArsenalOS/autonomy); HAZARD physical programs + 1 sourcing-eng row |
| `webull` | 4 | high | trading platform software |
| `transunion` | 4 | med | credit-bureau data analytics software; HAZARD bureau business lines |
| `trans-union-llc` | 4 | med | TransUnion name variant |
| `webmd` | 4 | med | internet health media; PM=digital product |
| `red-ventures` | 4 | med | digital media/internet portfolio (AI PM rows) |
| `finario` | 4 | high | financial-planning SaaS |
| `volta` | 4 | med-high | AI inference infra (Control Plane/Token Factory); name-collision note vs defunct Volta Charging |
| `t-mobile` | 4 | med | telecom carrier; all 4 rows Technical-PM; HAZARD FS/retail divisions |
| `lexisnexis` | 4 | med | legal data/analytics software (RELX); HAZARD publishing/risk-data mix |
| `wolters-kluwer` | 4 | med | legal/health software (UpToDate/ELM SaaS); HAZARD publishing side |
| `ebay` | 3 | high | internet marketplace |
| `instacart` | 3 | med-high | grocery marketplace platform software; HAZARD retail-media/retailer-side |
| `palo-alto-networks` | 3 | high | cybersecurity software |
| `netapp` | 3 | med-high | storage HW+SW (hardware rule) |
| `globalfoundries` | 3 | med-high | semiconductor foundry (hardware rule) |
| `procore-technologies` | 3 | high | construction SaaS |
| `autodesk` | 3 | high | design software |
| `spotify` | 3 | high | music streaming software |
| `riot-games` | 3 | high | game software |
| `toast` | 3 | med-high | restaurant POS SaaS; minor hardware hazard |
| `tp-link-usa-corp` | 3 | med-high | networking hardware (hardware rule) |
| `early-warning-services-llc` | 3 | med-high | Zelle fintech software (bank-owned) |
| `adp` | 3 | med-high | HCM software/payroll SaaS; services mix |
| `onto` | 3 | med | semiconductor metrology equipment, Onto Innovation (hardware rule); key-identity unverified |
| `dualentry` | 3 | med | accounting software startup (PM - Accounting, NYC) |
| `altruist` | 3 | high | fintech advisory platform software |
| `starrez` | 3 | high | student-housing SaaS |
| `1password` | 3 | high | security SaaS |
| `meta` | 3 | high | internet giant |
| `workday` | 2 | high | HCM SaaS |
| `workday-inc` | 1 | high | Workday name variant |

**Sub-total 1a: 54 keys, 451 rows.**

### 1b Anchor tail (1–2 rows)

| companyKey | rows | conf | rationale |
|---|---|---|---|
| `amazon-data-services-inc` | 2 | high | AWS subsidiary (CloudFront PM) |
| `boulevard` | 2 | high | salon SaaS |
| `celerdata` | 2 | high | analytics database |
| `cisco` | 2 | high | networking HW+SW |
| `databricks` | 2 | high | data/AI platform |
| `datadog` | 2 | high | observability SaaS |
| `digicert` | 2 | high | PKI SaaS |
| `echostar` | 2 | med | EchoStar name variant |
| `echostar-corporation` | 2 | med | satellite/comm tech HW+SW |
| `equinix` | 2 | med-high | data-center interconnection (tech infra) |
| `fleetworks` | 2 | high | trucking AI software |
| `grubhub` | 2 | high | food-delivery platform software |
| `help-scout` | 2 | high | SaaS |
| `housecall-pro` | 2 | high | field-service SaaS |
| `ibm` | 2 | high | software/infra giant |
| `ibs-software` | 2 | high | travel SaaS |
| `luxer-one` | 2 | med-high | smart-locker IoT hardware+app (wave-1 hardware-KEPT list) |
| `penn-interactive-ventures` | 2 | med | digital sportsbook tech (ESPN BET platform) |
| `q2-software-inc` | 2 | high | banking SaaS (S39-T1: bank-software vendor must survive) |
| `rocketrez-inc` | 2 | high | rec SaaS |
| `sage` | 2 | high | ERP/accounting SaaS |
| `salesforce` | 2 | high | SaaS giant |
| `stripe` | 2 | high | payments API platform |
| `stubhub` | 2 | high | ticket marketplace software |
| `toshiba-global-commerce-solutions` | 2 | med | retail-POS tech SW+HW |
| `true-anomaly` | 2 | med-low | space-defense software (both rows say Software); small co |
| `ukg` | 2 | high | HCM SaaS |
| `veeva-systems` | 2 | high | pharma SaaS |
| `verisk` | 2 | med | insurance data-analytics software |
| `waymo` | 2 | high | autonomous-driving software (Alphabet) |
| `xiaohongshu` | 2 | high | consumer social app |
| `acumatica` | 1 | high | ERP SaaS |
| `advancedmd` | 1 | high | health-practice software |
| `akamai-technologies` | 1 | high | CDN/security platform |
| `amazon-development-center-u-s-inc` | 1 | high | AWS subsidiary (Distributed SQL) |
| `amd-advanced-micro-devices` | 1 | high | semis (hardware rule) |
| `analog-devices-inc` | 1 | high | semis (hardware rule) |
| `apple-inc` | 1 | high | consumer HW+SW giant |
| `applied-systems` | 1 | med-high | insurtech SaaS vendor |
| `appzen-inc` | 1 | high | finance AI SaaS |
| `asana` | 1 | high | work-mgmt SaaS |
| `avidxchange` | 1 | high | payments SaaS |
| `bazaarvoice` | 1 | high | commerce UGC SaaS |
| `betmgm` | 1 | med | sportsbook app software |
| `bigbear-ai` | 1 | med | AI analytics for defense/gov |
| `bitdeer` | 1 | med | crypto-mining/cloud-compute infra (board row) |
| `biwin-technology` | 1 | med-high | flash-storage modules, semis (hardware rule) |
| `blend` | 1 | high | mortgage SaaS |
| `brighthire` | 1 | med | hiring SaaS |
| `broadcom-corporation` | 1 | high | semis/networking SW (hardware rule) |
| `cadence-design-systems-inc` | 1 | high | EDA software |
| `calm` | 1 | high | consumer wellness app |
| `clickhouse` | 1 | high | columnar DB platform |
| `clickup-project-management` | 1 | high | SaaS |
| `coreweave` | 1 | high | GPU cloud |
| `coupang` | 1 | med | e-commerce tech platform (compute-platform PM row) |
| `cresta` | 1 | med-high | AI contact-center SaaS |
| `crypto-com` | 1 | high | crypto exchange app |
| `datacore-france` | 1 | high | storage SaaS (DataCore) |
| `dnsfilter` | 1 | high | security SaaS |
| `domaintools` | 1 | high | security/intel software |
| `doordash` | 1 | high | delivery platform |
| `earnin` | 1 | high | fintech app |
| `egnyte` | 1 | high | cloud content SW |
| `epic-games` | 1 | high | game engine/games |
| `experian` | 1 | med | bureau data-analytics software (TransUnion class) |
| `f5-networks` | 1 | high | app-delivery/network SW |
| `finite-state` | 1 | med | IoT-device security SaaS |
| `gen-digital` | 1 | high | consumer security SW (Norton) |
| `github` | 1 | high | developer platform |
| `gitlab` | 1 | high | DevOps platform |
| `gusto` | 1 | high | payroll SaaS |
| `healthstream` | 1 | med | health workforce SaaS |
| `hid` | 1 | med | access-control HW+SW (hardware rule) |
| `highlevel` | 1 | high | marketing SaaS |
| `hisense-usa` | 1 | med-high | consumer electronics (board row) |
| `imply` | 1 | high | analytics DB (Druid) |
| `infor` | 1 | high | ERP software |
| `intuit` | 1 | high | financial software |
| `jd-com` | 1 | med-high | e-commerce/tech platform (board row) |
| `lattice` | 1 | high | HR SaaS |
| `lightning-ai` | 1 | high | AI platform |
| `livekit` | 1 | high | realtime video infra |
| `lyft` | 1 | high | ride-hail platform |
| `mattson-technology` | 1 | med | semiconductor wafer-processing equipment (hardware rule; board row) |
| `mcafee-inc` | 1 | high | security software |
| `micron-technology-inc` | 1 | high | memory semis (hardware rule) |
| `mitratech` | 1 | high | legal/compliance SaaS |
| `nokia-global` | 1 | med-high | telecom equipment SW+HW (hardware rule) |
| `nubank` | 1 | high | fintech bank software |
| `nutanix` | 1 | high | hybrid-cloud infra SW |
| `omnivision` | 1 | high | CMOS image sensors, semis (hardware rule; board row) |
| `paessler-gmbh` | 1 | high | monitoring software |
| `pantheon-united-states-of-america-remote` | 1 | high | web-platform hosting (Pantheon) |
| `pax8` | 1 | high | cloud-marketplace SaaS |
| `paxos` | 1 | high | blockchain/token infra |
| `payoneer` | 1 | med-high | payments platform (S39-T1 PayPal-class guard, fintech not bank) |
| `pendo` | 1 | high | product-analytics SaaS |
| `powerschool` | 1 | high | edtech SaaS |
| `prefect` | 1 | high | workflow orchestration |
| `prime-video-amp-amazon-mgm-studios` | 1 | high | Prime Video streaming software |
| `qase` | 1 | high | test-ops SaaS |
| `qualcomm-technologies` | 1 | high | semis (hardware rule) |
| `qualio` | 1 | high | quality-mgmt SaaS |
| `rapid7` | 1 | high | security software |
| `rippling` | 1 | high | HR SaaS |
| `robinhood` | 1 | high | trading app |
| `samba-tv` | 1 | med | TV-viewing data analytics |
| `samsara` | 1 | high | IoT fleet SaaS (samsara-inc name variant) |
| `samsara-inc` | 1 | high | IoT fleet SaaS |
| `samsung` | 1 | high | consumer electronics giant |
| `sap` | 1 | high | software giant |
| `sap-americas-inc` | 1 | high | SAP name variant |
| `shutterstock` | 1 | med-high | internet content marketplace |
| `skyworth` | 1 | med-high | consumer electronics (board row) |
| `smartsheet` | 1 | high | work-mgmt SaaS |
| `socure` | 1 | high | identity SaaS |
| `sony-interactive-entertainment-sie` | 1 | high | game platform |
| `sprout-social` | 1 | high | social-mgmt SaaS |
| `stream` | 1 | high | chat/activity API |
| `tdk-aisight` | 1 | med | TDK camera/sensor hardware (hardware rule) |
| `teachable` | 1 | high | course-platform SaaS |
| `temporal-technologies` | 1 | high | workflow orchestration |
| `tempus-ai` | 1 | med | precision-medicine data/AI software |
| `tencent` | 1 | high | internet giant (board row) |
| `tp-link` | 1 | med-high | TP-Link networking hardware |
| `tripcom` | 1 | med | online-travel platform software (board row) |
| `triple-whale` | 1 | high | ecom analytics SaaS |
| `twitch` | 1 | high | streaming platform (Amazon) |
| `typeform` | 1 | high | forms SaaS |
| `uber` | 1 | high | ride-hail/delivery platform |
| `ura` | 1 | high | Oura wearable+app (hardware rule) |
| `vanta` | 1 | high | security SaaS |
| `veriff` | 1 | high | identity SaaS |
| `verisign` | 1 | high | DNS/registry infra |
| `vesync` | 1 | med-high | IoT smart-home (hardware rule) |
| `vultr` | 1 | high | cloud |
| `weaviate` | 1 | high | vector DB |
| `wrike` | 1 | high | work-mgmt SaaS |
| `yext` | 1 | high | search/AI SaaS |
| `zip` | 1 | med | BNPL app (Zip Co) |
| `zip-co-limited` | 1 | med | Zip Co name variant |

**Sub-total 1b: 142 keys, 173 rows.**

**Mission-named companies — status check:**
present & seeded: NVIDIA 60, Indeed 47, Netflix 31, Google 25, anthropic 22, openai 16,
Microsoft 15, Oracle 11, Lenovo 12, Amazon 22 (mixed, §2), Coinbase 8, Affirm 6, OKX 6,
Fiserv 14, Bloomberg 7, Visa 7, Mastercard 5, Trinet 7, ServiceNow 6, Salesforce 2,
Workday 3, Datadog 2, Stripe 2, Lattice 1, Smartsheet 1, Wrike 1, Typeform 1, Calm 1.
**Not present in the pending set at all (0 rows — nothing to resolve):** Adobe,
Atlassian, Snowflake, Cloudflare, Squarespace, Vercel, 6sense, Expel.

**Deliberate exclusions (genuine business-product PM risk → other agents' clusters):**
- `mercury` (3): bank-product titles (consumer card / business & personal banking) —
  S39-T1 already guards it as a bank-token name; identity (Mercury Technologies vs
  Mercury Financial) unresolved → banks cluster, NOT seed.
- banks/asset-mgrs: `bny` 22, `j-p-morgan`+`jpmorganchase`+`jpmorgan-chase-amp-co` 25,
  `citi`+`citigroup` 20, `capital-one` 6, `usaa` 4, `blackrock` 3, `morgan-stanley` 3,
  `barclays` 3, `ameriprise` 4, `new-york-life-insurance-company` 3, `vanguard` 3.
- payers/providers: `unitedhealth-group` 5, `hca-healthcare` 4, `cvs-health` 3,
  `humana` 2 — S39 payers cluster.
- pharma/med-devices: `gilead-sciences-inc` 5, `merck` 4, `j-j-family-of-companies` 4 +
  `johnson-johnson` 4, `edwards-lifesciences` 3 — S39 medical cluster.
- industrial/defense/auto: `hii-mission-technologies` 6, `caci` family 8, `blue-origin` 3,
  `ford-motor-company` 4, `general-motors` 4 — S39 industrial cluster.
- staffing/consulting (incl. unflagged suspects): `motion-recruitment-partners-llc` 22 +
  `motion-recruitment` 5, `apex-systems` 16, `kforce-technology-staffing` 12,
  `randstad-digital` 8, `insight-global` 6, `robert-half` 5, `next-step-systems` 5
  (IT staffing, unflagged — AI-skill-screen titles), `ltm` 3 (ServiceNow/capital-markets
  reposts), `j-vers-llc` 3 (reposts incl. Ann Sacks/Kohler), `photon` 6, `deloitte` 5 …
- media conglomerates left pending (PM rows skew corporate): `warner-bros-discovery` 3
  ("Financial Solutions (Order to Cash)"), `the-walt-disney-company` 2, `paramount` 1.
  Netflix/Spotify/Riot are the carve-out: their product IS software (owner call).

---

## §2 Mixed-company division-allowlist additions

**The Amazon split (the only MIXED verdict in the seed):**

| key | rows | treatment |
|---|---|---|
| `amazon` | 22 | **mixed** — NOT full-tech. Rows rescued per-division/shape below; rest pending. |
| `amazon-web-services-aws` | 7 | full tech (AWS entity, distinct key — wave-1: AWS=software/true) |
| `amazon-data-services-inc` | 2 | full tech (AWS subsidiary; CloudFront PM) |
| `amazon-development-center-u-s-inc` | 1 | full tech (AWS subsidiary; Distributed SQL) |
| `prime-video-amp-amazon-mgm-studios` | 1 | full tech (Prime Video streaming software) |

Division-allowlist entry (DIVISION_ALLOWLIST format, matched on company+title — see §5
impl. note):

```
DIVISION_ALLOWLIST["amazon"] = [
    "aws", "amazon web services", "kiro", "agentcore", "quick sight", "quicksight",
    "velocity labs", "amazon quick", "prime video", "alexa", "lab126", "twitch",
    "kindle", "amazon ads", "amazon leo", "kuiper", "stores fintech", "creator products",
]
```

Measured effect on the 22 `amazon` rows (adzuna 20 + dice `Amazon.com` 2):
- **14 rows division-matched** (AWS Transform/Agentic AI, AWS Security & Identity PMM,
  Kiro, AgentCore, QuickSight ×3, Velocity Labs Agentic AI ×3, Amazon Leo/DTD [Kuiper],
  Stores FinTech, Creator Products ×2 — the duplicate counts as 2 rows).
- **4 rows rescued by the Amazon tech-PM shape rule** (`technical product manager` /
  `product manager - tech` — Amazon's own nomenclature distinguishing tech PMs from
  business PMs): "Modeling and Optimization", "Compliance and Safety Services (CoSS)",
  "Senior PM - Tech", "Special Projects". Encode as a documented title-shape extension,
  NOT silent keep.
- **4 rows stay pending** (genuine retail-side risk): "Senior Product Manager" ×2,
  "Senior Product Manager, Commerce", "Director, Head of Product Marketing".
- Amazon total: 18/22 roster-resolved, 4 pending — matches the wave-1 doctrine
  (Amazon=retail/mixed distinct from AWS=software/true).

**Related leaks/notes for the implementer:**
- `enterprise-security` (1 row): company string "Enterprise security" with title "Head
  of Product Marketing, AWS Security & Identity" — an AWS team posting under a mangled
  company string. Fix belongs to company-key normalization (S38 merge-key work), not
  the allowlist; flagged here so it isn't lost.
- Homonym traps to pin (exact-key matching only, never substring): `rockstar`
  (Rockstar Games vs Rockstar Energy — left pending), `mercury` (fintech vs lender vs
  insurer — banks cluster), `zip` (Zip Co BNPL — seeded med, vs zip codes), `volta`
  (AI-infra vs defunct Volta Charging), `onto` (Onto Innovation vs others — med,
  key-identity unverified), `samsara` vs `samsara-inc` (same company, two keys).

**Hand-off to the banks cluster (S39-T1 territory) — division candidates observed but
NOT seeded by me:** `blackrock` → ["aladdin"] (2 of its 3 pending rows are Aladdin
platform PMs), `usaa` → ["digital", "technical"] (2 of 4 rows Digital/Technical PM),
`j-p-morgan`/`jpmorgan-chase` AI/Employee-Platforms rows. Encode in N3B, not in
TECH_SEED.

---

## §3 Obvious NONTECH deny list encountered (G3 bucket path)

Retail/CPG/logistics/restaurant/manufacturing with ≥3 pending rows (by companyKey):

| companyKey | rows | class | note |
|---|---|---|---|
| `stanley-black-decker` + `stanley-black-and-decker` + `stanley-black-decker-inc` | 4 (3 keys) | tools manufacturer | DEWALT hand-tools PMs — physical goods |
| `j-j-family-of-companies` + `johnson-johnson` | 8 (2 keys) | pharma/medtech mfg | Chemistry-IT/regulatory PMs |
| `hii-mission-technologies` | 6 | defense/gov services | Product-Owner-with-clearance reqs |
| `gilead-sciences-inc` | 5 | pharma | IT/clinical-data PMs |
| `caci-international-inc` + `caci` + `caci-international` | 8 (3 keys) | defense IT services | DevOps PO reqs |
| `ford-motor-company` | 4 | automotive | non-vehicle eCommerce + product-ops |
| `general-motors` | 4 | automotive | ADAS/energy-software rows — division candidate for industrial cluster |
| `merck` | 4 | pharma | enterprise-resilience/compliance PMs |
| `unitedhealth-group` | 5 | payer | Optum/UHC Digital division candidates (S38 already noted) |
| `hca-healthcare` | 4 | provider | mobile-apps/technical PMs — division candidate |
| `blue-origin` | 3 | aerospace | TeraWave/AI PMs, physical programs |
| `edwards-lifesciences` | 3 | medical devices | data/software PMs inside device co |
| `danaher-corporation` | 3 | industrial/science mfg | product-innovation PMs |
| `mcdonald-s` | 3 | restaurant | HAZARD: all 3 rows are "Technical Product Management" (McD digital org) — deny + division candidate `["mcdonald's digital", "technical product"]` |
| `the-coca-cola-company` | 3 | CPG | RGM (revenue-growth-mgmt) business PM |
| `fanatics` | 3 | retail/e-comm | HAZARD: rows are platform software (Supply Chain Technology, Trust & Safety) — wave-1 deliberately kept; deny company, division-rescue `["supply chain technology", "trust and safety"]` |
| `circle-k-stores` | 3 (2 lines) | convenience retail | retail-media data PM |
| `cvs-health` | 3 | payer | ServiceNow/Epic internal-tool PMs |

Sub-threshold (1–2-row) nontech sightings — same G3 path when the cluster agents sweep:
`7-eleven` 2, `uline` 2, `constellation-brands` 2 (CPG), `hard-rock-international` 2
(restaurant/casino), `pilot-thomas-logistics` 2, `hd-supply` 2, `supplyhouse-com` 2,
`sarnova` 2, `avis-budget-group` 2, `caterpillar` 2, `pentair` 2, and 1-row: `subway`,
`procter-gamble`, `unfi`, `sprouts-farmers-market`, `home-depot`, `skechers`,
`ralph-lauren`, `carter-s-oshkosh`, `the-clorox-company`, `vf-corporation`,
`hni-corporation`, `grainger-businesses`, `ollie-s-bargain-outlet`, `rei`, `icp-group`,
`novolex`, `bridgestone-americas`, `autonation` + `autonation-mobile-service`,
`the-realreal`, `frank-darling`, `faraday-future`, `scout-motors`, `boeing`, `raytheon`,
`leidos`, `ge-aerospace`, `ge-vernova`, `x-energy`, `caterpillar`, `rockwell-automation`,
`carrier-corporation`, `copeland`, `prysmian`, `hydac`, `graco`, `milwaukee-tool`,
`mitutoyo-america`, `siemens`, `bosch`, `chamberlain-group`, `aalberts-integrated-piping-systems`,
`astrodyne-tdi`, `veir`, `united-imaging-north-america`, `abbott`, `terumo-medical-corporation`,
`intuitive-surgical`, `regeneron-pharmaceutical(s)`, `thermofisher-scientific`,
`novo-nordisk-inc`, `sanofi-u-s`, `takeda-pharmaceutical`, `labcorp`, `lifestation`,
`tactile-medical`, `ascom`, `banfield-pet-hospital`, `northwestern-memorial-hospital` +
`northwestern-medicine`, `penn-medicine`, `intermountain-health`, `hyatt-corporatation`,
`hilton`, `tovala`, `second-nature`, `omg-technologies` (unclear), `it-supply-corp-erp`
(unclear).

---

## §4 Coverage math

| bucket | rows | % of 1,999 pending |
|---|---|---|
| TECH_SEED 1a main block (54 keys) | 451 | 22.6% |
| TECH_SEED 1b anchor tail (142 keys) | 173 | 8.7% |
| Amazon division + tech-shape (mixed key `amazon`) | 18 of 22 | 0.9% |
| **Total roster-resolved** | **642** | **32.1%** (21.9% of the 2,937-row bundle) |
| **Remaining pending** | **1,357** (1,353 + 4 amazon retail-side) | 67.9% |

Without the Amazon tech-shape rule (division keywords only): 638 (31.9%).

**What legitimately remains pending (1,357 rows) — by wave-1 sector of the remaining
companies:**

| remaining sector | rows | disposition |
|---|---|---|
| unknown / untagged mid-tail | 878 | the honest core: 685 companies at 1–2 rows (avg 1.28) — small/unknown/startup/consulting-shell names; needs JD pass or cluster sweeps, NOT company-fame guessing |
| staffing/recruiting agencies | 194 | S39 staffing cluster (repost class; flagged + unflagged suspects) |
| consulting/professional services | 88 | S39 consulting cluster |
| banking/financial services | 66 | S39-T1 banks cluster (194 tech / 27 FP / 32 review there) |
| software/internet (not seeded) | 37 | small unfamiliar software shops (obin-ai, chalice, driftrock, …) + wave-1 sector mislabels (cyberobotix = repost shell) — med-confidence allowlist wave 2 if wanted |
| healthcare providers/payers | 22 | payers cluster |
| retail/e-comm | 11 | G3 path (§3) |
| manufacturing/industrial | 8 | industrial cluster |
| medical devices/healthtech | 8 | medical cluster |
| automotive/aerospace/defense | 6 | industrial cluster |
| media/entertainment | 5 | media cluster (WBD/Disney/Paramount kept pending by design) |
| restaurants/hospitality | 5 | G3 path |
| insurance 4, CPG 4, energy 3, education 3, logistics 2, pharma 2, gov 2, travel 2, hardware 2 (cyberobotix — wave-1 sector mislabel, a repost shell), payments 1 | 21 | clusters |
| amazon retail-side residual | 4 | pending (Amazon split, §2) |

**Board rows:** 192 of the 195 board-source pending rows are roster-resolved by the
seed (the board boards are exactly the S27-curated roster: nvidia/netflix/anthropic/
openai/airwallex/lenovo/okx/webull/bytedance/tp-link/riot-games/celerdata/xiaohongshu/
tencent/jd-com/tripcom/omnivision/hisense/skyworth/mattson/bitdeer/vesync…). The 3
remaining: `faraday-future` (EV auto), `united-imaging-north-america` (medical imaging),
`it-supply-corp-erp` (unknown) — correctly NOT seed entries.
**Remaining by source:** adzuna 896, dice 213, indeed 83, jooble 71, gj 31, li 20,
talent 19, findwork 13, board 3, remoteok/jobicy/arbeitnow/muse 1 each.

---

## §5 Doctrine amendment — grading and pinning `sector_evidence='roster'`

D-S36-1 ("company membership is NOT tech evidence") stays TRUE in general; the
TECH_SEED is a **curated, evidence-graded exception** with the following contract
(recommended amendment to DESIGN-S38/rolefamilies.py):

1. **Evidence rank:** `division` > `jd` (strong-marker/weak-x2) > **`roster`** > pending.
   Roster never overrides an existing jd/division verdict; it only fills pending.
   Reason string: `roster:tech_seed:<confidence>` so rows stay individually auditable
   and countable (envelope counter `roster_resolved`).
2. **Config shape:** `TECH_SEED: dict[str, tuple[confidence, rationale]]` keyed by
   companyKey, exact-equality match ONLY (no substring — the §2 homonym traps:
   mercury/rockstar/zip/volta/onto/enterprise-security). Every entry MUST carry a
   non-empty rationale and a confidence in {high, med-high, med, med-low};
   med-low entries additionally require a hazard note (currently only
   `true-anomaly`) and should be capped (pin ≤ 3).
3. **Pin tests (ship in ingest/tests alongside the G1/G1B pins):**
   - Size pin: `len(TECH_SEED) == 196` (54 main + 142 anchor) + the single
     mixed entry — any growth fails the test until a dated DECISIONS.md D-entry
     (owner-approved) bumps the pin. Additions REQUIRE a rationale; deletions
     likewise.
   - Spot-check pins: nvidia (board row), google (adzuna), amazon-web-services-aws,
     anthropic, netflix, indeed → `sector_evidence == 'roster'`; `mcdonald-s`,
     `j-p-morgan`, `citi`, `warner-bros-discovery` → still pending (NOT roster);
     amazon bare "Senior Product Manager" → pending; amazon "AWS Security & Identity"
     → division/roster; `rockstar`/`mercury` → pending (homonym guard).
   - Coverage pin: roster-resolved rows ≤ 35% of pending at any snapshot (currently
     32.1% — headroom deliberately small); roster share of the full bundle reported
     in the envelope.
4. **Mixed companies stay OUT of TECH_SEED** — they enter only via
   DIVISION_ALLOWLIST (Amazon model). Implementation note: the current matcher
   searches only the normalized company string; the mixed entry needs the haystack
   extended to company+title (adzuna/dice rows carry the division in the title:
   "AWS Transform", "Kiro", "Velocity Labs"). The Amazon `-Tech/Technical` suffix
   rule must be documented as an explicit shape entry, never a silent keep.
5. **Audit cadence:** quarterly 10-row random sample of roster rows, title-vs-company
   eyeball; one wrong call → demote that company to pending (removal = pin bump +
   D-entry). Roster rows that later acquire JD evidence keep 'roster' (no silent
   upgrade path needed; rank rule already prefers jd at write-time).
6. **Honesty guarantee vs the grocery-roster failure mode (Haidilao/PopMart/SHEIN):**
   the roster 113/129 carries zero sector fields and stays that way — TECH_SEED is a
   SEPARATE, tech-only, rationale-bearing structure. Never derive TECH_SEED from board
   membership; only the reverse inference was used here (board rows from curated
   tech boards were corroborating evidence, not the source).

**Next actions:** (1) implement TECH_SEED + pins in `ingest/jobsearch/rolefamilies.py`
(owner gate: pin sizes); (2) N3B banks rule (S39-T1) in the same PR; (3) staffing and
consulting cluster agents for the 194+88-row blocks; (4) a 1-2-row mid-tail JD pass or
human-spot bucket for the 878-row unknown tail — do NOT extend fame-based guessing
there (that's the D-S36-1 trap).
