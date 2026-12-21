# S39-T1 — Banks / financial-services pending-cluster triage (adjudication)

Agent: S39-T1 (READ-ONLY on repo data; this file + one worklog entry only).
Inputs: `audit/s39/triage-pending-companies.csv` (1,148 companies / 1,999 pending
rows) + `ingest/data/ui/roles-pm.json` (2,937 rows; pending = `sectorEvidence:""`
+ `sectorReason:no_sector_evidence`, 1,999 rows). Prior work built on, not
re-litigated: `audit/s38_rolecampaign/fp-wave2-adjudication.md` §1 N3.
Method: cluster extracted by exact company/companyKey match + two token scans
(bank/insurer/payments/asset-mgmt + a 130-name fintech list) over the CSV, then
every pending row's **title, location, source and JD text** (`desc` field;
adzuna rows carry ~500 chars, dice/gj up to 12k) read for the call. Web
verification (8 substantive fetches): citizen.com ✓, pave.finance ✓, peak6.com
✓; specialtycapital.com (429), boostpayment.com (domain parked), adzuna/DDG/
Google-search blocked from the sandbox — JD text in the JSON replaced those.
Cluster scope: **253 pending rows across 78 companies (86 companyKeys)**, plus
13 adjacent name-hazard rows adjudicated in §4. PNC/Wells Fargo/Regions/
KeyBank/Ally/Santander/Discover/Synchrony/M&T/City National/PayPal/Square/
Chime/Plaid have **0 pending rows** in this sweep (Synchrony/M&T/PayPal/Ally/
Square rows resolved via `sectorEvidence:jd` at ingest).

## §0 Verdict summary

| level | tech | bank | mixed | out-of-scope |
|---|---|---|---|---|
| companies | **33** | **9** | **36** | 12 (§4 hazards) |
| rows | 112 | 11 | 130 | 13 |

Row-level calls inside the cluster (JD-informed): **194 tech/TP** (112 guard-tech
+ 82 division-tech), **27 business-product (FP for a software-PM census)**,
**32 review**. The bank cluster is far more tech-heavy than the S38 wave-2
estimate suggested: JPMC 28 pending rows → 19 tech / 3 business / 6 review;
BNY 22 → 12 / 1 / 9; Citi+Citigroup 20 → 11 / 9 / 0; Capital One 6 → 4 / 1 / 1.

## §1 Company table

Division-allowlist keywords are the title tokens that mark genuine software-PM
rows at that company (step-2 rescue in the §2 rule). Confidence: high = verdict
backed by JD text or unambiguous company identity; med = title-pattern only;
low = 1–2 generic rows, no usable JD.

### tech — fintech / processor / market-infra software companies (never hit by the bank rule)

| companyKey | company | rows | conf | rationale |
|---|---|---|---|---|
| airwallex | Airwallex | 22 | high | global-payments fintech; all rows platform/PMM on software (embedded finance, card-schemes APIs, identity) |
| fiserv | Fiserv, Inc. | 14 | high | payments-software vendor (Clover, agentOS, On-Prem); sells software to banks — "GEO Card Present"/"Gift Card & Stored Value" are software products |
| coinbase | Coinbase | 8 | high | crypto exchange; FinHub/Money Movement/DevInfra/Compliance-Automation = software |
| okx | OKX | 6 | high | crypto exchange; Risk Platform/AI Infra = software |
| affirm | Affirm | 6 | high | BNPL fintech; "Senior Director, PM (Card)" is Affirm's card *software* product |
| visa | Visa | 7 | high | payments network = technology company; Token Services/Open USD/Accept are platform products |
| mastercard | Mastercard | 5 | high | payments network; rows are "-Technical" PM |
| bloomberg | Bloomberg | 7 | high | data/terminal software company; all rows "Technical PM … CTO Office" |
| webull | Webull | 4 | high | trading-platform fintech (API Solutions, Market Data, Prime Services) |
| mercury | Mercury | 3 | high | **fintech guard is load-bearing**: titles are pure bank tokens (see §3) |
| stripe | Stripe | 2 | high | payments infrastructure (Connect, Radar) |
| stash | Stash | 2 | high | consumer investing/banking app ("in-app experiences" per JD) |
| q2-software-inc | Q2 Software, Inc. | 2 | high | digital-banking *software vendor* to CUs/banks |
| altruist | Altruist | 3 | high | "AI platform for wealth professionals" per JD — advisor-custodian fintech |
| specialty-capital | Specialty Capital | 2 | med | revenue-based-finance fintech ("through technology, speed, data" per JD); generic titles |
| ripple | Ripple | 2 | high | on-chain payments infrastructure ("Lead PM, On-chain Payments") |
| adyen / payoneer / remitly / robinhood / nubank / blend / crypto-com / corpay / coins-ph / insurify / alinea-invest / citizen / pave-finance / boost-payment-solutions / coalition-inc / jack-henry-amp-associates / ai-fund | (1 row each) | 17 | high | single-row fintechs/insurtechs (citizen.com verified = safety app, NOT Citizens Bank; pave.finance = cashflow-API fintech; Payoneer row is literally "PAYO Digital Bank" — guard) |

(tech = 33 companies / 112 rows.)

### bank — business-product heavy (N3 rule applies, weak/no tech-division signal)

| companyKey | company | rows | conf | rationale |
|---|---|---|---|---|
| sterling-capital-management-llc | Sterling Capital Management LLC | 2 | med | asset manager; "Director, Product Marketing & Sales Enablement" = fund-product marketing → business |
| michigan-farm-bureau | Michigan Farm Bureau | 2 | med | "Product Owner – Core Business Transformation" = insurance process/BA role (JD: elicits requirements for core insurance processes) |
| golden-1-credit-union | Golden 1 Credit Union | 1 | high | "Marketing Senior PM – Deposit and Payment" (Marketing dept per JD) → deposits product line |
| corebridge-financial | Corebridge Financial | 1 | high | "VP, Group Retirement Product Management" → annuity/retirement product line |
| guardian-life | Guardian Life | 1 | high | "2027 Summer Intern, Group Benefits Product Management" → group-benefits line |
| blue-owl-capital-holdings | Blue Owl Capital Holdings | 1 | high | "Head of Credit Product Marketing" → credit-fund marketing |
| hyundai-capital-america | Hyundai Capital America | 1 | med | captive auto finance (Hyundai/Kia/Genesis financing); generic PO, business-lean |
| american-integrity-insurance-company | American Integrity Insurance | 1 | med | homeowners insurer; generic "Product Manager" = insurance product line |
| aaa | AAA | 1 | low | membership/insurance org; "Head of Product" JD = classic product-line P&L (acquisition/retention), not software |

(bank = 9 companies / 11 rows.)

### mixed — traditional bank/insurer/asset-manager WITH a software/digital division (rescue tokens below)

| companyKey(s) | company | rows | division-allowlist | conf | rationale |
|---|---|---|---|---|---|
| j-p-morgan, jpmorganchase, jpmorgan-chase, jpmorgan-chase-amp-co, jpmorgan-chase-bank-n-a | J.P. Morgan / JPMorgan Chase | 28 | technology, technical, digital, data, platform, ai, security, api, employee platforms, 55ip | high | huge tech org (Chase Digital Assistant, AI directors, data platforms) coexists with WM/CCB/business-banking product lines |
| bny | BNY | 22 | technical, ai, digital assets, ai hub, pom-technical, data, (People-Team digital: payroll, employee support) | high | S38 confirmed real digital product org; POM/AI-Hub/Digital-Assets rows are software, margin/deposit-enablement rows are business |
| citi, citigroup | Citi / Citigroup | 20 | technology, technical, digital, data, ai & intelligent data platforms | high | Controls-Technology division + AI/data-platform VPs vs USCC cards / lending / investment-solutions lines |
| capital-one | Capital One | 6 | data, risk data, technology, platform, payments, virtual cards | high | self-described tech-forward bank; Risk-Data/Enterprise-Payments/PMO rows tech, Card Acquisitions business |
| usaa | USAA | 4 | digital, technical, p&c digital commerce | high | 2 digital/technical rows tech; "Director PM – Bank/Credit Card" business |
| new-york-life-insurance-company, new-york-life-insurance-co | New York Life | 4 | digital, technical | high | Digital PO + TPM rows tech; Group-Benefits leads business |
| american-express | American Express | 2 | ai, technology (EDMP), verint | high | both rows tech per JD (AI PM in Technology org; Verint WFM PO) |
| barclays | Barclays | 3 | fraud idv, technology | med | Fraud-IDV platform row tech; 2 generic PO rows review |
| morgan-stanley | Morgan Stanley | 3 | technical, cyber, crypto | med | TPM-Cyber + crypto PO tech-lean; QNR trading product review |
| blackrock | BlackRock | 3 | aladdin, technical, data | high | Aladdin is "a $1BN technology business" per JD |
| vanguard | The Vanguard Group | 3 | technical, personalized indexing | med | VPI = fintech product per JD; TPM tech; generic PM review |
| allstate-insurance | Allstate Insurance Company | 2 | digital, platform, container, ciam | high | Container-Platform + CIAM rows = infrastructure software |
| charles-schwab | Charles Schwab | 2 | ai enablement, digital, platform | high | both rows digital/AI platform software |
| state-street-corporation | State Street Corporation | 2 | technical, cyber, data, analytics, ai | high | Cyber Product/Platforms/Engineering + IM Data/AI per JD |
| lpl-financial | LPL Financial | 2 | platform (advisor platform), digital | med | "Wealth Advisors Group PM" JD = *modernize the advisor platform* → tech-lean; Sr Product Analyst review |
| capital-group | Capital Group | 2 | data, ai measurement | high | Data PM + AI Measurement PM |
| sumitomo-mitsui-banking-corporation, sumitomo-mitsui-financial-group-inc | Sumitomo Mitsui | 2 | — (none found) | low | MBO/FICC PO + generic PO Director; internal-tech-at-bank, review |
| crc-insurance-services-inc, 100-crc-insurance-group-llc | CRC Insurance | 2 | data | med | "Data Product Owner" ×2 |
| truist | Truist | 1 | agile (weak) | low | generic "GPM II – Agile", JD boilerplate → review |
| western-alliance-bank | Western Alliance Bank | 1 | product technology | high | JD: "leads technology product strategy… for key banking capabilities" → TP (rescue case) |
| u-s-bank | U.S. Bank | 1 | technical, data platform | high | TPM (Data Platform, Analytics & Governance) |
| goldman-sachs-co | Goldman Sachs & Co. | 1 | core engineering, ai, enterprise platform | high | "AI PM, Core Engineering… enterprise platforms" per JD |
| nationwide-mutual-insurance-company | Nationwide Mutual | 1 | software engineering, data platform, technology | high | JD: Nationwide *Technology team*; annuity-data-platform row is a software role (rescue beats 'annuity') |
| london-stock-exchange-group | LSEG | 1 | enterprise ai, data | high | markets-infrastructure & data business; Enterprise-AI SPM |
| peak6-investments-llc | PEAK6 Investments | 1 | ai services, technology | med | tech-arm investment firm; "Product Lead – AI Services Rollup" |
| empower-annuity-insurance-company-of-america | Empower (Annuity) | 1 | technical, genai, decisioning | high | TPM for tech platforms incl. generative AI per JD |
| great-american-insurance-company / embrace-pet-insurance / utah-first-credit-union / credit-acceptance-corporation | (1 row each) | 4 | technical, data | high | Senior/IT TPM rows at insurer/CU/auto-lender = internal software PM |
| northern-trust / burke-herbert-bank-trust / us-tiger-securities-inc / fidelity-guaranty-life-insurance-company / h-r-block / berkshire-hathaway-guard-insurance-company | (1 row each) | 6 | platform, digital strategy, fintech platforms, technologies, digital/software (weak) | low | 1 generic row each; JDs show tech-lean delivery POs (Burke & Herbert "Product & Payments org/digital strategy"; US Tiger "brokerage and fintech platforms"; F&G "complex technologies") but company signal weak → review |

(mixed = 36 corporate entities / 44 companyKeys / 130 rows — JPMC spans 5 keys, Citi 2, NYL 2, Sumitomo 2, CRC 2.)

## §2 Title-pattern calibration (top banks)

### J.P. Morgan (28 pending rows: 19 tech / 3 business / 6 review)

**Tech bucket** (title or JD division evidence): Personalization PM – Data
Platform; Finance Data and Insights PM; Data PM (Employee Platforms) ×3 (incl.
jpmorgan-chase dups); PM – Global Security; PM, Chase Digital Assistant;
Digital Product Manager; Reference Data PO; Group AI Product Director; TPM –
Data Products; VP PM – Consumer Community Banking **Data & Analytics** (data
rescue); Private Bank **Digital** PM – Distribution in Kind; AWM-**55ip** PM
(JD: "intersection of finance and technology"); **WM PO for Investments Data**
(JD: "AI-ready data-products"); Asset Management PO (JD: "mission-critical
data product"); **Utilities PM** (JD: "Digital Utilities… end-to-end *platform*
product management"); PM – Senior Associate (JD: Amazon co-brand card *digital
experiences*); Personalization & Insights ED Product Delivery.

**Business bucket** (FP): WM PO – **Due Diligence** (JD: WM Solutions product
platform spanning investments/lending/banking); PM – Insurance (**Business
Banking**); Credit Portfolio Group – **Quantitative** PM (risk function, not
software).

**Review**: Payments PM VP; PM – Strategy; PM VP (generic); Claims & Disputes
(payments-ops platform?); Global Authorities (multi-LOB internal program);
Product Director – Head of Product Practices.

### BNY (22 rows: 12 tech / 1 business / 9 review)

**Tech**: Director TPM; Director AI Security PM; Director TPM – Digital Assets
(JD: wallet services/key management); VP POM Product Owner – **AI Hub** (JD:
AI/ML products across Client Platforms); SVP AI Employee Support PO; VP/SVP POM
**Technical** PM (Structured Debt); VP POM PO (JD: "vision, architecture,
execution of core product ecosystem"); Director PM Payroll (JD: **People
Team** "digital product vision for payroll experiences" — internal digital,
keep as TP-lean, NOT a bank line); + TP-leans above.

**Business**: Senior Specialist POM PO (Pittsburgh — JD is actually Loans
Modeling & Analytics / Corporate Trust Analytics quant role).

**Review**: generic POM PO/PM rows; PO (Margin Services) (JD: platform dev
for Markets Margin, business-liaison flavor); Director Product Solutions
Specialist (JD: **Deposit Enablement** within Liquidity & Margin *Platform* —
deposits token vs platform token, leave review).

### Citi + Citigroup (20 rows: 11 tech / 9 business / 0 review)

**Tech**: Technology PM Group Manager SVP ×4 (JD: Controls-Technology division,
"Risk and Control *technology platforms*"); VP PM – AI & Intelligent Data
Platforms; Digital PM Lead Analyst/Analyst ×3 (digital org analyst track);
Senior PM Digital Payments – Small Business ×2 (JD: "Citi's *Digital Payments*
product team… ACH originations, fraud mitigation" — digital rescue, then
small-business banking token must NOT fire); Citi Commerce Product Lead/PM ×3
(JD: merchant access "across Citi's *digital* properties" — digital commerce
platform, TP-lean).

**Business**: Senior PM – **Capital Management and Lending** ×3; Head of
Product Strategy… **U.S. Consumer Cards** ×3; **Investment Solutions
Oversight** PM SVP ×3.

### Capital One (6 rows: 4 tech / 1 business / 1 review)

**Tech**: Senior Director PM Risk Data; Director PM | Virtual Cards (B2B
payments software product — do NOT extend the card regex to bare `cards`);
Director PM Enterprise Payments; Head of PMO & Product Operations.
**Business**: Director, Product, **Card Acquisitions** (matches S38 regex
exactly). **Review**: Senior Director PM (generic).

### PNC — 0 pending rows in S39 (not in this sweep's corpus at all). Carry
S38: "Product Owner Senior – **Treasury Management** Receivables" ×6 → the
`\btreasur\w*\b` token catches them; nothing to recalibrate.

### Derived regex refinements (extends S38 §1 N3)

Proposed ordered rule (first match wins), applied only to companies in the
extended **bank/insurer/asset-manager seed** (§1 mixed+bank lists):

1. `company ∈ FINTECH_GUARD` (§3) → **tech** (skip everything below).
2. title ~ `\b(technic\w*|technolog\w*|digital|data|platform|api|\bai\b|\bml\b|software|cloud|infra\w*|engineer\w*|cyber|security|automation|developer|aladdin|verint)\b` → **tech-lean** (division rescue). This ordering is what correctly rescues: Western Alliance "Director **Product Technology**, Preferred and Small Business Banking"; JPM "VP PM – Consumer Community Banking **Data** & Analytics"; Citigroup "Senior PM, **Digital** Payments – Small Business"; Nationwide "Director, **Software Engineering** PM (Annuity **Data Platform**)".
3. title ~ `\b(deposits?|treasur\w*|wealth\s+management|commercial\s+banking|business\s+banking|consumer\s+community\s+banking|small\s+business\s+banking|lending|capital\s+management|mortgage|card\s+acquisitions?|consumer\s+cards?|credit\s+cards?|annuit\w*|group\s+benefits|group\s+retirement|investment\s+solutions|due\s+diligence|quantitative)\b` → **business (FP)**. **Additions vs S38**: `consumer cards?` (Citi USCC), `credit cards?` (USAA card director), `group benefits|group retirement` (NYL/Guardian/Corebridge insurers), `investment solutions` (Citi ISO), `capital management` (Citi lending row), `due diligence` (JPM WM), `quantitative` (JPM credit-portfolio — company-gated so fintech quant roles are safe).
4. else → **review** (JD spot-check before final call).

Tokens deliberately **NOT** in the business regex (verified FP-causing if added):
- `utilities` — JPM "Utilities PM" is *Digital Utilities* platform PM (JD-verified; **overturns the S38 wave-2 FP call** on this row).
- `wealth advisors group` — LPL row is advisor-*platform* modernization (JD-verified); keep only `wealth management` (which correctly FPs the JWM due-diligence row).
- bare `cards?` — would FP Capital One Virtual Cards, Fiserv GEO Card Present, Affirm Card, Remitly Global Card (all software products at guarded/tech companies anyway, but the token is useless at banks too: COF Virtual Cards is a payments product).
- `payments` — JPM/Citi payments rows are product-platform roles; S38 exclusion confirmed.
- `payroll` — BNY payroll is a People-Team *internal digital* product (not a bank line; and Mercury/PayOneer-style fintech payroll would be guarded anyway).
- `margin` — BNY Margin-Services PO is platform development (JD: "management and development of critical Margin…"); leave in review.
- `bank|banking` bare — only safe **company-gated and after step 2**: USAA "Director, PM – Bank" needs it; but Jack Henry "Digital Banking" (software vendor) and Mercury "Business/Personal Banking" (fintech) must survive, hence guards in step 1 + rescue-first ordering.

Measured effect on the cluster (title-regex only, no JD): JPMC 14/3/11,
BNY 8/0/14, Citi 9/7/4, CapOne 1/1/4 tech/business/review. JD text moves
+13 rows review→tech (mostly JPM data/55ip/Amazon-card, Citi Commerce) and
confirms every business call above; i.e. the title rule is conservative-safe
(0 known FPs of the FP-call itself) but under-calls tech by ~15% — acceptable
since review rows stay for JD triage.

## §3 Fintech guard list (companies that must NEVER be hit by the bank rule)

Guarded in this sweep's data (+ S38 carry-overs), with the reason each is
load-bearing:

| company | reason |
|---|---|
| **mercury** | all 3 pending titles are *pure bank-product tokens* ("Senior PM – Consumer **Credit Card**", "Head of Product – **Business Banking**", "Head of Product – **Personal Banking**") — without the company guard the title rule FPs 100% of Mercury's rows |
| **paypal** (S38) | "Product Manager, **Deposits** (PayPal Bank)" — deposits token + fintech chartered bank |
| **payoneer** | "Head of Product, **PAYO Digital Bank** – Stablecoin" — 'digital bank' phrasing will appear in any bank-token regex |
| **expedia** (S38) | "Senior PM Loyalty **Co-Brand Credit Card**" — travel co-brand card program ≠ bank |
| **affirm / remitly** | "Senior Director, PM (**Card**)" / "Head of Global Expansion (Remitly **Global Card**)" — card-software products at BNPL/remittance fintechs |
| **fiserv / jack-henry / q2-software / aci worldwide / fis / global payments** | bank-software **vendors**: their products ARE banking ("TPM II: **Digital Banking**", "GEO **Card Present**") — sector guard (software vendor), not title |
| **visa / mastercard** | payments networks; "Visa Accept", "Token Services" are platform products |
| **airwallex / stripe / adyen / ripple / okx / coinbase / crypto-com / corpay / coins-ph / boost** | payments/crypto infrastructure; titles like "Card Schemes", "Embedded Finance", "On-chain Payments" collide with bank vocabulary |
| **chime / robinhood / webull / stash / nubank / brex / dave / current / upgrade / sofi / mercury** | consumer fintechs whose products are deposits/cards/trading *software* |
| **altruist / blend / coalition / insurify / specialty-capital / pave-finance / ai-fund / citizen** | advisor-platform, mortgage-stack, cyber-insurtech, insurtech, revenue-based-finance, cashflow-API, venture-studio, safety-app — all tech-first |
| **h&r-block** | consumer tax software + retail; not a bank seed even though "bank"-adjacent products exist |

Guard implementation note: key the guard on companyKey/company-normalized
name (with the JPMC-family alias set), not on source rows; and add
**name-hazard exclusions** so corporate-name substring matching cannot pull
non-finance companies into the seed: `warner-bros-discovery` ("discovery"),
`thermofisher` ("fis"), `confisa` ("fis"), `redfish-recruiting` ("fis"),
`infotech-current-openings` ("current"), `exciting` ("citi"),
`morgan-morgan` (law firm — "morgan" ≠ Morgan Stanley),
`10x-national-security` / `social-security-administration` ("security").

## §4 Drop/keep calls for odd rows

| row | call | rationale |
|---|---|---|
| Constellation Brands — "Product Manager, **Revenue Growth Management**" ×2 | **DROP** (business, CPG) | beverage CPG pricing/promo analytics ("how companies and distributors work together"); no software signal. (S38 saw "IT PM – Treasury & Finance" there: also non-software-finance; treat Constellation as non-tech entirely) |
| BNY — "Director, Product Management, **Payroll**" | **KEEP (TP-lean)** | JD: People Team, "digital product vision for payroll experiences" — internal *digital* product, not a bank business line; S38's Review call resolved to tech-lean. Do not add `payroll` to the business regex |
| Walker & Dunlop (commercial-RE) | **DROP (carry S38)** | not present in the S39 pending corpus; S38 call stands — commercial-RE finance PM = business, not software |
| H&R Block — "Product Manager" (gj) | **KEEP as review** | JD text is a broken scrape (Google HTML, descLen 12k); company is mixed (tax software); single generic row → JD re-fetch needed |
| AAA — "Head of Product" | **REVIEW→business-lean** | JD is classic product-line P&L (acquisition/retention of membership/insurance products), not software |
| Hyundai Capital America — "Product Owner" | **REVIEW (business-lean)** | captive auto finance; generic PO |
| US Tiger Securities — "Product Management Intern" | **KEEP (TP-lean)** | JD: "operational and product improvements across our brokerage and fintech platforms" |
| Michigan Farm Bureau — "Product Owner / (Core Business Transformation)" ×2 | **DROP (business)** | JD: requirements/process analysis for core *insurance* processes |
| Specialty Capital — "Senior Product Manager" ×2 | **KEEP (tech-lean fintech)** | JD: revenue-based-finance fintech built on "technology, speed, data" |
| Sumitomo Mitsui (MBO/FICC PO; PO Director) ×2 | **REVIEW** | internal bank tech-adjacent, JD is a broken scrape (Google HTML) |
| Morgan & Morgan — "GPM – Risk and Compliance" | **OUT OF SCOPE** | law firm; name-hazard only |
| Warner Bros. Discovery / ThermoFisher / Confisa / Redfish / Infotech Current / Exciting | **OUT OF SCOPE** | substring name-hazards ("discovery", "fis", "current", "citi"); no finance relation |

## Hand-off (next actions)

1. Encode §2 rule (guard → tech-rescue → bank-product → review) as `N3B` in
   `ingest/jobsearch/rolefamilies.py` with the bank/insurer seed + fintech
   guard lists from §1/§3 (incl. JPMC-family key aliases and name-hazard
   exclusions).
2. Re-run over the 1,999 pending rows; expected cluster effect: ~27 business
   FPs auto-dropped, ~32 review rows queued for JD triage, ~194 kept.
3. Staffing/non-bank pending clusters are next per S38 priority order
   (banks → staffing → payers → industrial).
