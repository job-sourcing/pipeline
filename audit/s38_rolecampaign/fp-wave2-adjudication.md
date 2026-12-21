# S38-C3 — Wave-2 adversarial FP adjudication (2,616-row re-sweep corpus)

Agent: fp-wave2 adversarial sub-agent (READ-ONLY on data; one findings file + one
worklog entry; verification script only).
Input: `audit/s38_rolecampaign/fp_rows_v2.csv` (2,616 rows; family pm 2,479 /
adjacent 137; sources adzuna 953 / dice 498 / indeed 332 / careerjet 286 /
board 193 / jooble 184 / findwork 98 / gj 35 / talent 19 / yc 8 / hn 2 /
jobicy 5 / remoteok 2 / arbeitnow 1; staffing='agency' 340; sectorEvidence
pending 1,846 / jd 756 / board 14). Wave-1 context: `fp-wave1-titles.md`,
`company_sectors.csv`.
Verification: `/home/z/my-project/scripts/s38c3_g1b_check.py`
(output `s38c3_g1b_out.txt`) applies the shipped G1B regexes from
`ingest/jobsearch/rolefamilies.py` to all 2,616 titles (PASS 1) and re-derives
near-miss forms (PASS 2). All other counts in this file are computed directly
from the CSV (scratch scripts in /tmp, reproducible statements included).

Method note: no JD text exists in the extract (descLen only, capped at 500 for
adzuna/dice/jooble/careerjet/gj; descLen=0 for all 193 board rows), so TP/FP
adjudication is title+company+source+wave-1-sector knowledge. "TP" = software /
digital PM; "FP" = physical-product or business-line/marketing PM; "Review" =
genuinely ambiguous, keep in a review bucket.

---

## 0. Executive summary

The re-sweep's gate stack (G1 + G1B + company seeds + staffing FLAG) is working:
**G1 and G1B each fire on 0 of 2,616 kept titles** (PASS 1, script-verified),
`is_staffing_company` reproduces the staffing column with 0 mismatches, and the
wave-1 hardware-KEPT judgment is applied consistently (NVIDIA 57 / Lenovo 11 /
Micron / Rachio / VeriFone / Luxer One rows kept; their "Product Line Manager"
variants are gone). What the new engines (dice 498, careerjet 286, findwork 98,
jooble+adzuna deep) bring is **a different noise profile**: agency skill-screen
postings, bare-PM query-provenance leaks, bank business-product PMs, industrial/
chemical/aerospace PMs at non-tech companies, a job-board-as-employer class, and
a large un-merged duplicate tail.

| # | new class (§1) | rows (strict FP) | proposed handling | blast radius |
|---|---|---|---|---|
| N1 | bare-PM qp leaks: role enumerations, "(PM)"=program mgr | 5 (4 FP, 1 TP-lean) | qp-rule guard | 0.2% |
| N2 | "Product Management + Analyst/Specialist/Trainer" support roles | 9 (all FP) | PM_CORE head guard | 0.3% |
| N3 | bank business-product PMs (deposits/treasury/wealth/cards) | 12 (9 FP, 3 TP-lean) + ~7 mixed | title∧bank-company seed | ~0.5% |
| N4 | industrial/chemical/aerospace/packaging PMs + industrial placements | 16 FP + 7 Review | G1B T1' + seeds | ~0.9% |
| N5 | medical-specialty device lines (cardiology/X-ray/PLM-regulatory) | 4 FP | G1B T2' | 0.15% |
| N6 | payer/pharma business products (Humana insurance lines, patient HUB) | 4 FP + 2 Review | T4'/T9' + payer seeds | 0.2% |
| N7 | agency skill-screen / multi-role combo titles | 25 (13 flagged + 12 unflagged) | title-shape rule → bucket | ~1.0% |
| N9 | job-board-as-employer (Jobgether, "US Government Jobs") | 19 | board seed → attribution flag | 0.7% |
| — | N8/N10 duplicate tail (un-merged exact dups + multi-agency pairs) | 103–221 rows | merge-key fix (review-r1 P0) | 4–8.5% |

Staffing packet verdict (§2): of 340 flagged rows, ≈325 are (a) reposts of real
client PM jobs (keep flagged — current behavior correct), **0 are (b) agency-own
PM roles** (the hypothesized "staffing-platform PM" class does not exist in this
corpus), 13 are (c) resume-fishing/skill-screen rows (drop-candidates), plus 6
multi-agency same-req double posts. G1B near-misses (§3): 65 surfaced, ~24 FP /
~19 TP / ~22 Review. Pending triage (§4): banks first (79 pending rows), then
staffing/consulting (203), payers (24), industrial (~31), Jobgether (17); the
big known-tech block (NVIDIA/Netflix/Google/…, all 193 board rows descLen=0) is
the lowest risk and should be allowlisted last. Invariants (§5): family,
seniority, source, staffing, anon, sectorEvidence all match the shipped
distributions exactly; **duplicate ids exist** (62 id values / 95 excess rows —
49 benign title_core collisions + 13 true-dup groups), and (companyKey,title)
exact-dup analysis bounds the un-merged duplicate tail at 103–221 rows.

---

## 1. New-corpus FP classes (not covered by G1 / G1B / company seeds)

### N1 — Bare-PM query-provenance leaks (5 rows; 4 FP, 1 TP-lean)

The L1–L3 `query_is_pm` bare-PM rule (`_BARE_PM`, `\bPM\b`) was safe on the
wave-1 engine mix (0 rows). The new engines leak it:

| id | title | company | source | call |
|---|---|---|---|---|
| hn:…item?id=49980 | Sr/Staff Software Engineers, Data Scientist, FDE, PM | Oscilar (HN comment) | hn | **FP** (multi-role hiring-comment enumeration; not a PM posting) |
| fw:Mbx9w6n | Sr/Staff Software Engineers, Data Scientist, FDE, PM | Oscilar | findwork | **FP** (same comment, second engine — also a cross-engine dup) |
| dice:25da8edbc… | Global Program Manager (PM) | Sunrise Systems, Inc. | dice | **FP** ("(PM)" = program-manager abbreviation, not product) |
| fw:Q0p6GdQ | Product Engineer (PM) | Search Atlas | findwork | TP-lean (see sibling row) |
| fw:XWzxVEM | Product Engineer (Product Manager role, not a Full-stack role) | Search Atlas | findwork | **TP** (explicit "Product Manager role" — keep) |
| fw:n7zlm9X | Senior Product Engineer, Product Manager, Senior Sales Engineer, Solut… | Checkly | findwork | **FP** (enumeration; caught by PM_CORE, not qp) |

All 6 rows carry `family=pm` in the CSV but `classify_family()` (module) says
`other` for 4 of them — the extract's family column is stale vs the current
grammar (same drift class wave-1 measured at 44 rows, now down to 4).
**Proposed filter:** in the qp branch, (a) reject titles containing ≥2 distinct
role nouns from {engineer, scientist, analyst, architect, FDE, sales engineer}
*or* ≥2 comma/pipe-separated role phrases (enumeration); (b) reject `\(\s*PM\s*\)`
when preceded by `program`. Blast radius: 5 rows, no TP loss (Search Atlas
sibling survives via its explicit "Product Manager role" phrasing).

### N2 — "Product Management + support noun" (9 rows; all FP)

PM_CORE's first alternative `\bproduct\s*,?\s*(?:…|management|…)` matches **any**
"Product Management X" title with no head requirement, so support roles ship as
family=pm:

| id | title | company | source | call |
|---|---|---|---|---|
| adz:5892060871 | Product Management Analyst | Uline Inc. | adzuna | **FP** (industrial distributor; analyst) |
| adz:5920961527 | Product Management Analyst | Uline | adzuna | **FP** |
| adz:5922109500 | Product Management Analyst | Del Monte Corporation | adzuna | **FP** (CPG) |
| adz:5920510181 | Senior Technical Product Management Specialist | The Boeing Company | adzuna | **FP** (aerospace internal; specialist) |
| adz:5914039212 | Product Management Specialist | LS ELECTRIC America, Inc. | adzuna | **FP** (industrial electric) |
| exxonmobil:it product management spec… | IT Product Management Specialist – Associate – Product Owner | ExxonMobil | indeed | **FP** (oil&gas internal IT) |
| adz:5894662731 | Product Management Trainer | Motion Recruitment Partners | adzuna | **FP** (trainer ≠ PM; also staffing) |
| dice:5c2acc7e… | Product Management Trainer | Motion Recruitment Partners | dice | **FP** (dup of previous) |
| techbootcamp-com:head of product lea… | Head of Product / Lead Instructor | TechBootcamp.com | indeed | **FP** (training company; instructor) |

**Proposed filter:** add a support-noun negative lookahead to the
`product management` alternative: `product\s+management\b(?!\s+(?:analyst|specialist|trainer|consultant|coordinator|strategist))`. Blast radius: 9 rows (all FP — zero TP risk; the
8 S38 "product management & strategy" style software rows don't use these
nouns). Overlaps N4 via company (Uline/Del Monte/Boeing/LS ELECTRIC).

### N3 — Banking business-product PMs (12 core rows; 9 FP, 3 TP-lean)

The G1 retail gate's `retail banking` exception (correct for fintech) leaves
**bank product lines** (deposits, treasury, wealth, cards, lending) untouched,
and the new dice/careerjet engines surface them directly at banks. 12 rows
match bank-company ∧ bank-product-title; full-bank cluster = 79 pending rows /
24 companies:

| id | title | company | source | call |
|---|---|---|---|---|
| adz:5920547845 (+dice ×2 dups) | Senior PM-Capital Management and Lending | Citi | adzuna/dice | **FP** (bank lending product line) |
| city-national-bank:senior product manage… | Senior PM – Wealth Management | City National Bank | careerjet | **FP** (wealth business line) |
| pnc-financial-services:product owner sen… | Product Owner Senior – Treasury Management Receivables | PNC | careerjet | **FP** |
| adz:5889378648 | Product Manager – Insurance (Business Banking) | J.P. Morgan | adzuna | **FP** |
| adz:5904487336 / jpmorgan-chase:product manager | Utilities Product Manager, VP / PM, VP – Utilities | J.P. Morgan / JPMorgan Chase | adzuna/careerjet | **FP** (bank utilities coverage/lines, 2 rows) |
| synchrony:vp | VP, Treasury – Payment Hub Product Owner | Synchrony | careerjet | **FP** (treasury product) |
| capital-one:director | Director, Product, Card Acquisitions | Capital One | careerjet | **FP** (card business line) |
| capital-one:senior manager | Senior Manager, PM – Retail Bank Platform Enablement | Capital One | careerjet | **TP-lean** (platform software at tech-heavy bank) |
| dice:28633e89… | Director Product Technology, Preferred and Small Business Banking | Western Alliance Bank | dice | **TP-lean** (product *technology* director) |
| Mercury dice:b172b41a… | Senior PM – Consumer Credit Card | Mercury | dice | **TP** (fintech; guard!) |
| paypal:product manager | Product Manager, Deposits (PayPal Bank) | PayPal | careerjet | **TP** (fintech; guard!) |
| expedia:senior product manager loyalty c… | Senior PM Loyalty Co-Brand Credit Card | Expedia | careerjet | **TP** (fintech-adjacent; guard!) |

Adjacent mixed rows (Review, not auto-FP): M&T "Appian Forward Deployed PO" ×2
(careerjet, low-code consulting at bank), Walker-Dunlop "Product Manager" ×2
(commercial-RE finance), Santander "Product Owner (Spec IV)" ×2, BNY
"Director, PM, Payroll" / "VP, POM Product Management" ×4 (BNY runs a real
digital product org — wave-1 called banks' platform rows mixed), Constellation
Brands "IT PM – Treasury & Finance" ×2 (internal IT at beverage co).

**Proposed filter:** company-gated title rule —
`title ~ \b(?:deposits?|treasur\w*|wealth\s+management|commercial\s+banking|business\s+banking|lending|mortgage|card\s+acquisitions?|annuit\w*)\b`
∧ company ∈ new bank seed {j.p. morgan/jpmorgan chase, citi, city national
bank, pnc financial services, synchrony, capital one, western alliance bank,
m&t bank, banco santander, bny, bny mellon, wells fargo, truist, regions,
keybank, us bank, ally, american express, navy federal} with the
DIVISION_ALLOWLIST escape hatch (fintech Mercury/PayPal/Expedia/GM cards are
not in the seed and survive). Blast radius: 9–16 rows.

### N4 — Industrial / manufacturing / chemicals / aerospace / packaging (16 FP + 7 Review; TP-guards verified)

The new dice/careerjet/adzuna rows re-create the wave-1 §5 company class at
**new companies** and add staffing placements of industrial roles. Hardware at
tech companies stays KEPT (wave-1 owner decision, consistent — NVIDIA
"Industrial & Computational Engineering" PMM, Procore "Labor and Equipment",
Xometry DFM, Photon "B2B Automotive Parts Platform", T-Mobile broadband HW).

FP rows (company = industrial/CPG, or placement of an industrial role):

| id | title | company | call |
|---|---|---|---|
| hni-corporation:head of product | Head of Product, Textiles & Furniture 9 Locations | HNI Corporation | **FP** |
| adz:5902371222 | Manufacturing Product Manager | Kohler | **FP** |
| hellermanntyton:product manager | Product Manager – Automotive (2511) | HellermannTyton | **FP** |
| ironridge:product manager | Product Manager – Engineered Hardware | IronRidge | **FP** (solar racking mfr) |
| adz:5928246529 / adz:5928616293 | Aerospace and Defense Product Manager (×2) | SHD Composite Materials Inc | **FP** |
| adz:5925142601 | Associate PM – Packaging Products | Uline Inc. | **FP** (+N2 ×2) |
| adz:5914055885 | Product Manager — Automotive | Eagle Wireless | **FP** |
| adz:5921084898 | Automotive Product Manager | ClifyX | **FP** |
| michael-page:…chemical / …aviation | Senior PM – Speciality Chemical; Senior PM \| Aviation Chemicals \| MD | Michael Page (×2) | **FP** (industrial placements) |
| adz:5914095558 | Product Manager (Manufacturing) | Judge Direct Placement | **FP** |
| adz:5914046056 | Industrial Product Manager | Blue Signal Search | **FP** (search firm — *not* staffing-flagged: no brand/token match) |
| adz:5929001488 | Product Manager – Packaging | Cypress HCM | **FP** (staffing + packaging) |
| jobot:dice:e932f64d… / dice:8ac59513… | Sr. PM (Automotive F&I); PM – Electronics Hardware (Industrial Sensors) | Jobot (×2) | **FP** (staffing + industrial device roles) |
| southern-hobby-distribution:product owner | Product Owner (Sorted) | Southern Hobby Distribution | **FP** (physical distribution) |

Review (borderline, keep visible): Xenon arc "Technical PM (Chemical)" ×2
(chemical-commerce platform — wave-1 borderline), ThyssenKrupp Materials
"Enterprise PM – Industrial Optimization & Analytics" (internal analytics),
Sandalwood "PO, Manufacturing Vision & Quality Systems" (mfg-systems
integrator), Kohler-adjacent GE Aerospace "SAP Inventory TPM" ×2 + "Sr Staff
TPM – Data Product Marketplace, Defense & Sy" ×2 (mixed: data marketplace
TP-lean, SAP inventory FP-lean), Caterpillar "Technical PM" ×3 (internal
systems), Kohler/Del Monte/LS ELECTRIC via N2.

**Proposed filter:** G1B T1 extension
`\b(?:furnitur\w*|textil\w*|packag\w*|chemical\w*|automotive|aerospace|composites?|engineered\s+hardware)\b(?!.{0,60}\b(?:platform|software|saas|marketplace|cloud|api|data)\b)`
(same guard style as T6 — protects Photon/NVIDIA/GE-Aero-marketplace), plus
exact-key seeds {kohler, hni corporation, uline, del monte corporation,
hellermannntyton, ironridge, shd composite materials inc, abc supply co inc,
southern hobby distribution, ls electric america, exxonmobil,
thyssenkrupp materials na}. Blast radius ≈ 16 FP + ~10 pending-sector rows.

### N5 — Medical-specialty device lines (4 FP)

G1B T2 covers {crown&bridge, CT, instrumentation, ophthalm-, orthodont-,
surgical, dental, medical device}; the corpus carries specialty variants:

| id | title | company | call |
|---|---|---|---|
| adz:5914084812 | Sr. Product Manager – Cardiology | Terumo Medical Corporation | **FP** (cardiology device line) |
| philips:service product manager | Service Product Manager, Diagnostic X-ray (North America) | Philips | **FP** (imaging equipment service line) |
| dice:2a15fb27… | Manager, Product Group Engineering, PLM | Johnson & Johnson | **FP** (device PLM engineering) |
| adz:5927379259 | Manager, Product Group Engineering Regulatory | J&J Family of Companies | **FP** (device regulatory) |

TP guards that must survive: TP-Link "Device API Integration", Okta "Device
Access", Netflix "TV Platform and Device Technologies", GE Vernova
"GridBeats Device Management", Cedar "Patient Data Platform", argenx "Medical
Affairs" (digital tech at pharma).
**Proposed filter:** T2' add
`\b(?:cardiolog\w*|oncolog\w*|radiolog\w*|diagnostic\s+(?:x-?ray|imaging)|x-?ray|ultrasound|orthoped\w*|implant\w*)\b`
and T6' add `\bproduct\s+group\s+engineering\b` — do NOT add bare "device".
Blast radius: 4 rows.

### N6 — Payer / pharma business-product rows (4 FP + 2 Review)

| id | title | company | call |
|---|---|---|---|
| adz:5927680090 / adz:5928912845 | Senior Technical PM – Insurance Products & Benefits (×2) | Humana | **FP** (payer plan lines, not software — "Products & Benefits" = Medicare lines) |
| dice:6a5d09f4… | Product Owner (Patient Support Programs / HUB Services) | Neumeric Technologies Corp | **FP** (pharma patient-HUB services line) |
| viseven:product owner | Product Owner (with pharma background) | Viseven | **FP-lean** (pharma-content agency + N7 combo) |
| adz:5914025447 | Product Manager, Insurance | U.S. News & World Report | Review (media insurance vertical) |
| dice:2cdad3b9… | ConvergeHEALTH Life Sciences – PM & Strategy Manager | Deloitte | Review (consulting health product) |

**Proposed filter:** T4' extend `\binsurance\s+products?\b` (plural head —
Majesco/Zip "P&C Insurance *Technology*"/"Underwriting Platform" don't fire);
payer seeds {humana, unitedhealth group, cvs health, aetna, cigna, allstate,
elevance} with division allowlist for Optum/UHC Digital. Guards: Majesco ×2,
Zip, USAA, NTT DATA, Nationwide "Annuity Data Platform" all stay (insurtech
software). Blast radius: 4 rows.

### N7 — Agency skill-screen / multi-role combo titles (25 rows: 13 staffing-flagged + 12 unflagged)

The dice engine's dominant new noise: titles that are a **skill list**, not a
role. Tight detector (regex in scratch, reproduced here):

```
\b(?:product (?:owner|manager)|po|pm)\s*[/&-]\s*(?:business analyst|project manager|scrum master|ba)
| \b(?:business analyst|scrum master)\s*(?:and\s*|/)\s*(?:senior\s+)?product (?:owner|manager)
| \bwith\s+[^,|]{3,50}\b(?:experience|skills?|background)\b | \b(?:experience|background)\s+required\b
| \(\s*\d+\+?\s*(?:years|yrs|yoe)\s+only\s*\) | \(3-5\+\s*yoe\) | \bproduct manager - product manager\b
| \bproduct owner,\s*3\s+senior\b | \bw2\s+only\b
```

Staffing-flagged hits (13): Apex Systems ×3 ("Product Manager (3-5+ YOE)",
"Product Manager - Product Manager" ×2 — one via talent.com), Eliassen ×2
("Senior ML PO / Business Analyst", "Business Analyst and Project Manager,
Product Owner", + "AdTech PO / BA" ×2 counted below), Compri, Robert Half
("Product Owner, 3 Senior"), Software Guidance ("Senior BA / PO – WealthTech"),
Accion Labs ("Hybrid: Pittsburgh PA – senior PO (12+ years only)"), Jobot
("(Automotive F&I Experience Required)"), ServIT ("PO with SQL Skills – W2
Only"), Genesis10 ("Business Analyst/Product Owner"), Talent Groups ("PO / BA
with Healthcare Payer, Appian").
Unflagged hits (12) — IT-services/consulting firms without staffing tokens:
Coforge ("Senior PO with Scrum Master experience – Wealth Management"), Viseven,
Sincera Technologies, Prominent Technology, Perficient ("PO with Insurance
Industry experience"), FSTONE Technologies, Informatic Technologies, Netserv
Applications, Hexaware ("PO with Payments experience"), IRIS Software, Reuben
Cooley, Cosmic-I LLC.
Also in the neighborhood but NOT FP: Motion's "Senior PM / Payments & Agentic
Commerce / NYC" style (level/domain slashes = repost of a real job, bucket (a))
and "Principal/Senior PM" level ranges.

**Proposed filter:** title-shape rule (company-independent — catches the
unflagged consulting rows), routed to a `screening-post` review bucket, not a
silent drop. Blast radius: 25 rows (~1.0%).

### N9 — Job-board / aggregator as employer (19 rows)

| company | rows | source | call |
|---|---|---|---|
| Jobgether | 21 (17 pending) | jooble | **attribution FP** — remote-jobs board rehosting real PM jobs (GRC, Audience Lifecycle, Integrations — real tech roles, wrong employer field) |
| US Government Jobs - Other Agencies | 1 | talent | **attribution FP** (board name as employer) |
| Social Security Administration | 1 | talent | Review (could be a genuine SSA posting) |

**Proposed filter:** add to STAFF_BRANDS/seeds: {jobgether, us government
jobs} → same `staffing='agency'` attribution flag (real employer unknown).
Blast radius: 19 rows.

### N8 — Multi-agency same-req double posts (6 pairs / 12 rows, ~6 excess)

Adzuna carries the *same underlying client req* posted by two different
agencies, distinguishable by the identical title pair "Senior Product Manager"
+ "Senior Product Manager (City)" at identical geo-coded locations:
MMD Services, Alined Consulting, STEPS Talent, Zaddy Solutions, iSpace (×2
spellings), Hudson Talent Solutions — all "New York/Grand Central" or
"Chicago/Schiller Park" pairs. The same "(City)"-suffix variant duplicates a
real employer row once (Luxer One "Senior PM, Hardware" + "(Las Vegas)").
**Proposed filter:** dedup key = (title_core after stripping trailing
`\((?:city|state)\)` and loc city token, staffing-company-agnostic) at the
adzuna layer; or cross-company same (city, title_core) merge for
staffing-flagged rows. Blast radius: ~7 excess rows.

---

## 2. Staffing adjudication — the owner decision packet (340 rows / 136 companies)

Question: are the 340 `staffing='agency'` rows (a) reposts of real PM jobs at
client companies (current behavior: keep, flagged), (b) the agency's OWN PM
roles (TP — keep), or (c) pure resume-fishing/talent-pool postings (should
drop)?

**Context:** 94% of the class is adzuna (167) + dice (153); top firms Kforce
28, Motion Recruitment 27+3, Apex Systems 21, Randstad Digital 16, Eliassen 15,
Robert Half 8, Insight Global 8, Judge Group 8, Jobot 6, Genesis10 6. 137/340
(40%) have JD strong tech markers (jd_strong ≥1) — direct evidence the
underlying roles are real software PM jobs. The flag is 100% consistent with
`is_staffing_company()` (0 mismatches).

**Bucket (b) — agency's own PM role: 0 of 340.** I checked every one of the
340 titles for own-product/platform/recruiting-domain hints; the 7
"platform"-mentioning candidates all resolve to *client* contexts (e.g.
VDart "Salesforce Platform Product Owner", Prestige "Manager – Power Platform
+ Product Owner", Kforce "PO – Life Insurance Platform", Motion "Senior
Technical Platform PM – Payments Infrastructure"). The hypothesized
"Product Manager, Staffing Platform at a staffing firm" class does not
materialize in this corpus. (The nearest real case is adjacent: BOLD Limited /
ZipRecruiter-style job-board product rows, which are *not* staffing-flagged
and are genuine software PMs of job-search products — they should stay
un-flagged.)

**Bucket (c) — resume-fishing / skill-screen: 13 rows** (N7 detector, list in
§1; plus 12 same-shape rows at unflagged consulting/IT-services firms). These
are postings whose "title" enumerates skills or multiple roles, carries YOE
parentheticals, or is garbled ("Product Manager - Product Manager"). They
advertise no discrete PM opening; they screen resumes for a staffing bench.

**Bucket (a) — reposts of real client PM jobs: ≈325 rows (96%).** Stratified
sample across 36 companies (titles cited; client-domain hints bolded in the
call column):

| company | title (sample) | source | call |
|---|---|---|---|
| Kforce | Senior Technical PM **Observability** | dice | (a) client PM |
| Kforce | Senior ServiceNow Product Manager | dice | (a) client PM |
| Kforce | Product Manager **Salesforce Revenue Cloud** | dice | (a) |
| Kforce | Product Manager – **Store Systems** (Irving TX) | adzuna | (a), retail-lean client |
| Kforce | Product Owner / **Crew Labor Management** | dice | (a), physical-ops-lean |
| Motion | Senior PM / **Payments & Agentic Commerce** / NYC | adzuna+dice | (a) fintech client (also an adzuna↔dice dup) |
| Motion | Founding PM / Startup / NYC | dice | (a) startup client |
| Motion | Product Management Trainer | adzuna+dice | **FP (N2)** — not a PM role |
| Apex | Sr. PM, **Personalization** | dice | (a) |
| Apex | Product Manager (3-5+ YOE) | dice | **(c)** |
| Apex | Product Manager - Product Manager | adzuna+talent | **(c)** garbled |
| Randstad | Principal PM – **Rail Operations & Service Recovery** | dice | (a) transit client |
| Randstad | Product Owner **Atlassian Jira/Confluence** | dice | (a) |
| Randstad | **Agentforce** Product Manager | adzuna+dice | (a) Salesforce-ecosystem client |
| Randstad | Product Owner – **SharePoint/OneDrive Initiative** | dice | (a) |
| Eliassen | Senior ML PO / Business Analyst | dice | **(c)** |
| Eliassen | Technology PM – **ERP Transformation** | dice | (a) |
| Eliassen | Product Manager – **Tracker Governance & Marketing Preferences** | dice | (a) |
| Robert Half | Director of Product Management (Richardson TX ×2) | adzuna+dice | (a) (cross-engine dup) |
| Robert Half | Product Owner, 3 Senior | dice | **(c)** |
| Insight Global | AI Product Manager (Stamford CT) | adzuna | (a) |
| Judge Group | AI Product Owner/Manager | dice | (a) |
| Jobot | Sr. PM (Automotive F&I Experience Required) | dice | **(c)+FP-lean** (N4) |
| Genesis10 | Product Owner – Onsite | careerjet | (a) |
| Michael Page | Senior PM – **Semiconductor** | adzuna+careerjet+dice | (a) (3-engine dup of one placement) |
| Michael Page | Senior PM – **Speciality Chemical** | careerjet | **FP (N4)** — industrial placement |
| Software Guidance | Technical PM – AI Systems | dice | (a) |
| PTR Global | Product Owner – **TV+ Publicity & Marketing** | gj | (a) (client: TV+ platform) |
| Horizontal Talent | Sr. PM, **Web Experience & Growth** | dice | (a) |
| Mitchell Martin | Senior Product Manager (Leawood KS) | adzuna | (a) |
| iSpace | Senior PM – SaaS | adzuna | (a) (pair dup, N8) |
| Mindlance | Product Owner – **Vendavo** | dice | (a) (client product named) |
| Talently | Senior PM, **Payments & Platform** | adzuna | (a) |
| VDart | Salesforce Platform Product Owner | dice | (a) |
| Aptara | Sr. Technical PM \| **Quote-to-Cash** | adzuna | (a) |
| Cephas Consultancy | Senior PM, **GPU Products** | jooble | (a) (client GPU product) |
| Brooksource / Cypress HCM / Prestige / … | Product Owner (generic) | dice | (a) low-information reposts |

**Recommendation (counts per bucket):**
1. **Keep current behavior for bucket (a): ≈325 rows, flag-only.** The evidence
   (40% JD-strong; client product names in titles — Vendavo, TV+, Agentforce,
   ServiceNow) says these are real PM openings with broken *employer
   attribution*, exactly what F11 intended. 6 rows of them are
   industry-FP reposts (Michael Page chemicals, Jobot automotive/industrial,
   Judge manufacturing, Cypress packaging) — handle via N4, not via the
   staffing flag.
2. **Bucket (b): 0 rows** — no change needed; do not special-case.
3. **Bucket (c): 13 flagged rows (drop-candidates → recoverable review
   bucket), plus 12 unflagged same-shape rows at consulting firms** — apply
   the N7 title-shape rule company-independently, since only 52% of the
   combo rows carry the staffing flag.
4. **Dedup the 6 multi-agency same-req pairs** (N8) and the adzuna↔dice /
   careerjet↔adzuna cross-engine repost dups (e.g. Kforce "Senior Product
   Manager" St. Louis ×2, Michael Page "Semiconductor" ×3) before computing
   per-company counts — the staffing class over-counts by ≥8% from repost
   duplication alone.

---

## 3. G1B precision re-read (F13) — script-verified

**PASS 1 (consistency):** the shipped G1B (all 9 sub-patterns decomposed from
`rolefamilies.py`, plus the module-level `g1b_fires()`) fires on **0 of 2,616**
kept titles — the extract is exactly the complement of the G1B gate; no
sweep-vs-module drift.

**PASS 2 (near-misses):** 65 rows carry near forms (full listing in
`s38c3_g1b_out.txt`). Adjudication (TP/FP/Review per row, de-duplicated):

- **T1n industrial/chemicals/packaging — 25 rows:** 16 FP / 5 Review / 4 TP
  (detail in §1 N4; TPs: NVIDIA, Procore, Xometry, Photon).
- **T2n medical specialties — 3 rows:** Terumo **FP**, Philips **FP**, argenx
  TP-lean.
- **T3n life-science variants — 5 rows:** SpotMe TP, NVIDIA TP, OpenAI
  "Rosalind" TP, Deloitte ConvergeHEALTH Review, Info Dinamica **FP** (N7
  combo + pharma supply).
- **T4n insurance variants — 14 rows:** Humana ×2 **FP**, JPMC Business
  Banking **FP**; TP/TP-lean: Majesco ×2, Okta "- Policies" (**content
  policies, not insurance** — guard!), NTT DATA, Nationwide, Peak6 Review;
  staffing reposts Review (GG Tech, Kforce, Motion, Cyber Sphere, Perficient);
  U.S. News Review.
- **T5n energy/power — 9 rows:** GM "Residential Energy **Software**" TP
  (wave-1 guard holds), Siemens "Grid Planning" TP-lean; JPMC "Utilities" ×2
  **FP**; Copeland "Lead Product **Engineer**" **FP** (grammar N1-adjacent);
  Prestige/Confisa/LVI/Swift Review (staffing/unknown).
- **T6n product-line variants — 5 rows:** PTC "Director of Product Marketing,
  **PLM**" **TP** (PTC *sells* PLM software — the strongest argument for the
  T6 software guard); NetStrive "Director, Product **Line Lead**, Finance
  (SAP)" **FP**; J&J "Manager, Product Group Engineering, PLM" + "…Regulatory"
  **FP** ×2; ABC Supply "IT Product Portfolio Manager" FP-lean (roofing
  distributor internal IT — better as company seed).
- **T7n product-control variants — 0 rows** ("product controller" absent —
  no amendment needed).
- **T8n talent variants — 1 row:** CoAd "Senior PM – HR / Talent" TP-lean
  (likely HR-software suite; company unverifiable from extract).
- **T9n patient variants — 3 rows:** Cedar TP, nThrive TP, Neumeric
  "Patient Support Programs / HUB" **FP**-lean.

**Net: ~24 FP / ~19 TP / ~22 Review of 65.** Proposed G1B amendments (each
guarded, wave-1 test style): T1' furniture/textiles/packaging/chemicals/
automotive/aerospace/composites (+software-context lookahead), T2'
cardiology/oncology/radiology/diagnostic-imaging/x-ray/ultrasound/orthopedics/
implants, T4' `insurance products?` plural head, T6' `product group
engineering` + noun-first `manager, product line`, T7' `product control\w*`,
T9' `patient (?:support|engagement) programs`. All are TITLE-ONLY gates per
the wave-1 JD-unsafety caveat. Exact-key company seeds for the non-tech
industrials (§1 N4) absorb the bare-title rows.

---

## 4. Sector-pending prioritization (1,846 rows / 1,035 companies)

1,846 pending = 70.6% of the corpus. 194 have descLen=0 (all 193 board rows +
arbeitnow) — the board layer is structurally evidence-less, not mis-gated.
1,773 pending rows have jd_strong=0. Cluster sizes (pending rows, my sector
knowledge + wave-1 `company_sectors.csv` join where available — 247 companies
overlap):

| priority | cluster | pending rows | why first |
|---|---|---|---|
| 1 | **Banks/financial-services** | 79 (JPMC 15+10 variants, BNY 13, Citi 9, Capital One 7, PNC 6, +Santander/Truist/M&T/Morgan Stanley/…) | the biggest *business-product* FP concentration (N3); mixed with genuine bank-platform software roles → needs per-row calls, not a blanket drop |
| 2 | **Staffing/consulting reposts** | 203 (Motion 19, Apex 15, Kforce 12, Randstad 8, Robert Half 6, +131 firms) | employer attribution broken; absorb the §2 packet decisions |
| 3 | **Payers/providers** | 24 (UHG 5, CVS 4, Humana 4, Allstate 6, Cigna, Kaiser, NY Life) + provider rows (HCA 2, Penn Medicine, Intermountain 2) | N6 business-product risk; must keep healthtech vendors (athenahealth 6, NextGen, Cedar) |
| 4 | **Industrial/physical-goods** | ~31 (GE Aerospace 4, Uline 4, SHD 2, Caterpillar 2, Kohler, HNI, Terumo, IronRidge, ABC Supply, LS ELECTRIC, ExxonMobil, Southern Hobby…) | N4; wave-1 seeds don't cover these new companies |
| 5 | **Board-as-employer** | 19 (Jobgether 17, US Gov Jobs 1, SSA 1) | N9 attribution |
| 6 | **Known big tech** | ~600+ (NVIDIA 57, Netflix 30, Google 30, Amazon 23, Anthropic 23, OpenAI 16, Microsoft 22, Oracle 11, …) | LOWEST risk — triage last / company allowlist; all board rows are descLen=0-pending by design |

**Top-20 pending companies by row count (with call):**

| # | companyKey | rows | call (tech/non-tech) | risk |
|---|---|---|---|---|
| 1 | nvidia | 57 | tech (HW+SW) — TP | none |
| 2 | netflix | 30 | tech — TP | none |
| 3 | google | 30 | tech — TP | none |
| 4 | amazon | 23 | **mixed** (retail business PM vs AWS) — needs wave-1-style division split | med |
| 5 | anthropic | 23 | tech — TP | none |
| 6 | airwallex | 21 | fintech — TP | low |
| 7 | motion-recruitment-partners-llc | 19 | **staffing repost** | high |
| 8 | jobgether | 17 | **job board, not employer** | high |
| 9 | openai | 16 | tech — TP | none |
| 10 | bjak | 15 | insurtech — TP (real employer; 12 same-core-title posts = multi-req, verify dup logic) | low-med |
| 11 | apex-systems | 15 | staffing repost | high |
| 12 | microsoft-corporation (+microsoft 7) | 15 (22) | tech — TP | none |
| 13 | j-p-morgan | 15 | **bank — business-product risk** | highest |
| 14 | coinbase | 14 | crypto — TP | low |
| 15 | bny | 13 | **bank — mixed** (digital product org + bank lines) | high |
| 16 | kforce-technology-staffing | 12 | staffing repost | high |
| 17 | lenovo | 11 | hardware tech — KEPT per wave-1 owner call (consistency verified) | low |
| 18 | oracle | 11 | tech — TP | none |
| 19 | instacart | 10 | marketplace tech — TP | low |
| 20 | affirm / okx / fiserv / citi (9 each) | 9 ×4 | affirm/okx TP; fiserv TP-lean; **citi = bank risk** | citi high |

---

## 5. Invariant checks

- **family ∈ {pm, adjacent}:** PASS — pm 2,479 / adjacent 137, no 'other' leak.
  4 rows (all §1 N1) carry family=pm where the current `classify_family` says
  'other' — extract staleness, direction = over-include (FP-lean), re-derive
  on next build. Zero csv=adjacent-vs-module=pm drift this round (wave-1 had
  44).
- **seniority:** PASS — senior 1,078 / director+ 333 / mid 1,163 / junior 42,
  exactly the shipped distribution. Cross-source sanity: dice skews mid
  (280/498), careerjet skews senior (146/286) — consistent with agency
  repost style, no anomaly.
- **source:** PASS — all 14 values and counts match the task brief exactly
  (adzuna 953 / dice 498 / indeed 332 / careerjet 286 / board 193 / jooble
  184 / findwork 98 / gj 35 / talent 19 / yc 8 / hn 2 / jobicy 5 / remoteok 2
  / arbeitnow 1).
- **duplicate ids:** **FAIL (expected finding)** — 62 id values are duplicated
  (95 excess rows). Decomposition: 49 groups are *id-space collisions* (the id
  is `companyKey:title_core`, and title_core strips specialization tails —
  e.g. okta:senior product manager carries 5 distinct jobs "Auth0 / UI
  Platform / Policies / Device Access / for AI Agents") — benign but the id is
  NOT a row key; **13 groups (14 excess rows) are true duplicate rows** with
  identical full titles — 5 same-source (careerjet ×4: govcio, seismic ×2,
  consilio, avenu; jooble ×1: unknown:product director) and 8 cross-source
  (indeed↔jooble/careerjet — the
  merge-ineligible pair classes review-r1 flagged as the P0 posted-date
  contract). Beyond ids, exact (companyKey, full-title) analysis finds
  **180 groups / 221 excess rows** (85 cross-source / 103 excess — the real
  un-merged duplicate tail ≈ 4.0–8.4% of the corpus; upper bound since bare
  "Product Manager" staffing rows may be distinct reqs). Worst offenders:
  bjak "Technical Product Manager" (19 rows/2 engines), govcio "Senior PM
  (Remote)" ×6, anthropic "Product Manager" ×15 (board+careerjet), coinbase
  GPM ×14, instacart SPM ×8 (3 engines).
- **staffing:** 340 rows, 100% consistent with `is_staffing_company()`
  (re-derived, 0 mismatches).
- **anon:** 4 rows (Confidential ×2, Stealth Startup ×2) — matches
  `is_anonymized_employer()`.
- **sectorEvidence:** pending 1,846 / jd 756 / board 14 — matches the brief.
- **descLen:** 1,441 rows at the 500-char cap; 194 at 0 (all 193 board rows +
  arbeitnow) — board-layer rows can never earn JD evidence, which is why they
  stay pending; documented, not a bug.

---

## 6. Recommended next actions (owner packet)

1. **Adopt the §1 title-shape + grammar guards (N1, N2, N7)** — 39 rows, all
   FP or drop-candidates, zero TP loss demonstrated.
2. **Adopt the G1B extensions + industrial seeds (N4, N5, N6, T-classes §3)**
   — ~24 strict FP rows, guards pinned (PTC-PLM, Photon parts-platform,
   NVIDIA-industrial, GM-energy-software, Mercury/PayPal/Expedia cards,
   Majesco/Zip insurtech, Okta-policies).
3. **Bank cluster (N3):** company-gated bank-product-title rule with fintech
   guard; per-row review of the ~79 pending bank rows (BNY/M&T/Santander
   mixed).
4. **Staffing:** keep flag-not-drop (§2); route the 13 (c) rows to a
   screening-post bucket via the company-independent title-shape rule; dedup
   multi-agency pairs.
5. **Fix the merge key before the next sweep** (review-r1 P0 confirmation):
   dateless/RFC2822-date sources are currently merge-ineligible — 103–221
   duplicate rows ride into every downstream count; also make the CSV id
   unique (append a row hash, not title_core alone).
6. **Pending triage order:** banks → staffing → payers → industrial →
   Jobgether → allowlist the known-tech block last (it is 100% descLen-0
   board rows + engine rows at obvious tech employers).

No repo code changed; no git operations. Deliverables: this file, the
verification script `/home/z/my-project/scripts/s38c3_g1b_check.py` (+ captured
output `s38c3_g1b_out.txt`), and the worklog entry.
