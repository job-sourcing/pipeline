#!/usr/bin/env python3
"""S40-WAVE-BANK: adjudicate 159 bank/payer 'review' rows as TECH / BUSINESS / UNCLEAR.
Verdicts were human-graded row-by-row from companyKey+title+jd_digest (see slice-bankreview.csv).
Outputs /home/z/my-project/scripts/findings-bank.md
"""
import csv, collections

SRC = "/home/sync/s40/triage/slice-bankreview.csv"
OUT = "/home/z/my-project/scripts/findings-bank.md"

rows = list(csv.DictReader(open(SRC)))
assert len(rows) == 159, len(rows)

# (row_index, verdict, evidence)  — T=TECH, B=BUSINESS, U=UNCLEAR
V = [
 (0,"B","“PNC's Retail lending organization” — payments PO sits inside the lending line"),
 (1,"B","title “- Checking (US)” (deposit product); jd_digest is Google-SERP chrome"),
 (2,"T","title “Informatics” = data/analytics product; jd_digest is Google-SERP chrome"),
 (3,"B","title “Caremark Member Advocacy” = member service program; jd_digest is Google-SERP chrome"),
 (4,"T","title “Growth - Capital One Shopping” = consumer shopping app; jd_digest is Google-SERP chrome"),
 (5,"U","jd_digest is Google-SERP chrome; no role signal at all"),
 (6,"B","title “- Card Partnerships” (co-brand card); empty digest"),
 (7,"T","“modernize a platform … solutions that help financial advisors serve investors” (advisor platform)"),
 (8,"T","“innovative marketing technology solutions … MarTech capabilities”"),
 (9,"U","BNY culture boilerplate only (“20% of the world's investible assets”); no role detail"),
 (10,"B","“force multiplier for the Product & Payments organization … central integrator across business lines”"),
 (11,"B","title “Email Marketing” = marketing channel program; empty digest"),
 (12,"U","title “Fraud & Abuse” — FWA program vs FWA analytics undecidable; empty digest"),
 (13,"B","“Amazon Credit Card Partnership team … servicing enhancements across Amazon and Chase platfo[rms]”"),
 (14,"U","jd_digest is Google-SERP chrome; generic Product Owner title"),
 (15,"T","title “Group Product Manager II - Agile”; digest is Truist apply-flow boilerplate only"),
 (16,"U","empty digest; generic “Sr. Product Analyst”"),
 (17,"T","title “- AML Agentic Solutions” — agentic-AI AML tooling; empty digest"),
 (18,"B","title “Embedded Payments & Strategic Partnerships” — embedded-finance payments product; empty digest"),
 (19,"B","title “Spend Controls Lead (Business Cards & Payments)”; empty digest"),
 (20,"B","dup of Citi Commerce lead: “commerce offerings … merchants access to high value cardmembers”; empty digest"),
 (21,"T","title “SMB Accounting” = accounting-software line (Lumaris); empty digest"),
 (22,"T","“partner closely with business, technology, and design stakeholders” on customer-journey products"),
 (23,"U","title “Wealth Experience” — digital experience vs wealth product undecidable; empty digest"),
 (24,"B","title “Product Owner Sr, Global Payments”; empty digest"),
 (25,"T","title “- Agentic Commerce” — AI-agent commerce product build; empty digest"),
 (26,"B","title “- Card Team”; empty digest"),
 (27,"T","title “- Core Processing” — core card-processing systems; empty digest"),
 (28,"B","title “Revenue Cycle Management-Epic” — billing ops on the EHR; empty digest"),
 (29,"T","title “BlockWorks Online” — professional tax software; empty digest"),
 (30,"T","“clinical platforms, telephony, data systems, and enterprise architecture”"),
 (31,"T","title “Product Owner, Clinical Operations” (Humana POs run agile delivery); empty digest"),
 (32,"B","“Loans Modeling & Analytics … Corporate Trust Analytics Group … quantitative finance”"),
 (33,"T","title “Risk, Anti-Money Laundering” (Capital One builds in-house AML tech); empty digest"),
 (34,"B","“evolving its current commerce offerings … merchants access to high value cardmembers”"),
 (35,"B","“evolving its current commerce offerings … merchants” (same posting, dice)"),
 (36,"B","“Product Management - Auto” — auto-lending line; the tech talk is Capital One PM boilerplate"),
 (37,"T","title “Salesforce Product Manager Sr” — CRM platform; empty digest"),
 (38,"U","empty digest; generic “Product Manager III”"),
 (39,"B","title “- Business Cards & Payments”; empty digest"),
 (40,"B","title “- Business Strategy” — business-side strategy role; empty digest"),
 (41,"T","“turn enterprise data into trusted, reusable … data products … Product, Engineering, Data Governance”"),
 (42,"T","“Agile delivery team by defining user stories and prioritizing product backlog … technology outcomes”"),
 (43,"U","title “Middle & Back Office (MBO), FICC”; jd_digest is Google-SERP chrome"),
 (44,"T","“Governance, Risk and Compliance (GRC) technology capabilities … work closely with product teams, engi[neers]”"),
 (45,"U","title “Senior Partnership Lead”; empty digest; domain unknown"),
 (46,"B","“product strategy, market positioning, and portfolio execution for the Program” (state-gov program)"),
 (47,"T","“Associate Technology Experience (ATX) team … product discovery, roadmaps” (internal tools)"),
 (48,"T","“technologist-operator … transformation roadmap … software … like a technology company”"),
 (49,"T","“Capital One Shopping … use data to tell a story … define metrics”"),
 (50,"T","“roadmap, development … of agentic commerce and payments products. Partner with engineering”"),
 (51,"B","“industry strategy … policy positions, standards, value propositions, and product direction”"),
 (52,"T","“tokenization and account updater … Lead API-first platform development”"),
 (53,"B","title “Co Branded Card Product Manager”; jd_digest is Google-SERP chrome"),
 (54,"B","“Global Clearing Platform team … product strategy and development” — clearing service, not software"),
 (55,"T","“Applied AI Product Manager … cutting-edge AI and breakthrough technologies”"),
 (56,"B","“Corporate Trust – Escrow, Specialty, and Public Finance team”"),
 (57,"U","“Business Analyst/Product Owner … scalable business requirements” — no product domain given"),
 (58,"U","“product vision, strategy, and roadmap for learning and skills” — L&D product, software unclear"),
 (59,"T","“mobile- and AI-first … advisory platform … Product, Design, and UX organization”"),
 (60,"T","title “Capital One Travel” — travel-booking digital product; empty digest"),
 (61,"B","“development, improvement, and distribution of product line(s) … acquisition and rete[ntion]”"),
 (62,"T","“delivering the digital product vision for payroll experiences” (digital payroll product)"),
 (63,"B","“Commercial Bank Payments team … subject matter expert for the Government market segment”"),
 (64,"U","“defining and executing product strategies that drive innovation” — generic, no domain"),
 (65,"B","title “- Credit Card”; empty digest"),
 (66,"T","“collecting, analyzing, and monitoring firmwide risk-based intelligence” (Controls Room risk platform)"),
 (67,"T","“Corporate & Investment Banking Planning & Analysis Data Transformati[on]”"),
 (68,"T","“Personalization & Customer Insights Team” (data/ML personalization)"),
 (69,"B","“Merchant Services Platform team” — merchant-acquiring payments business"),
 (70,"T","“Enterprise Transformation … leverage AI, automation, and data-driven insights”"),
 (71,"T","title “Financial Core, Engine” — core financial systems engine; empty digest"),
 (72,"U","title “Capital Markets Product Owner”; empty digest"),
 (73,"T","“Delinea suite of products … privileged session management/recording” (PAM software)"),
 (74,"T","title “Privileged Secret Server Product Owner - Delinea”; empty digest"),
 (75,"B","“Head of Credit Product Marketing” — credit fund product marketing, not software"),
 (76,"T","“Digital Utilities … lead end-to-end platform product management”"),
 (77,"U","empty digest; generic “POM Product Management Manager”"),
 (78,"U","empty digest; generic “Product Owner - Director”"),
 (79,"B","“Deposit Enablement Group within the Liquidity & Margin Platform”"),
 (80,"U","BNY boilerplate mentioning AI; no role detail"),
 (81,"B","“International Payments FX and Next Gen Payments Products … FX Payments Products roadmap”"),
 (82,"U","SMFG company-profile boilerplate only; no role detail"),
 (83,"B","“Virtual Cards” — B2B virtual-card payments product; tech talk is PM boilerplate"),
 (84,"B","“investment advisory services through mutual funds, separately managed accounts” (product marketing)"),
 (85,"T","“Consumer & Community Banking Personalization and Insights … cross-product synergies” (data/ML org)"),
 (86,"U","AI-flavored culture boilerplate only; no role detail"),
 (87,"T","“future of the Control Management technology ecosystem … lead a team of Product Owners”"),
 (88,"T","“Capital One Shopping … data to tell a story, form a hypothesis and define metrics”"),
 (89,"U","“operating backbone for a complex, multi-team organization … how work flows” — org PMO, no product"),
 (90,"B","“product strategy, P&L and end to end product delivery … Trade & Working Capital”"),
 (91,"U","title “Go to Market Strategy & Execution”; empty digest"),
 (92,"U","title “AEP Enablement Services” (acronym unexpanded); empty digest"),
 (93,"B","title “- Bank” + “highly competitive products, exceptional service and trusted advice” (banking products)"),
 (94,"B","title “Core Cash Fraud Prevention … Payments” — fraud controls on cash product; empty digest"),
 (95,"U","title “XDLC Transformation” (acronym unexpanded); empty digest"),
 (96,"T","title “E*TRADE … Mobile Product Manager” — mobile app PM; empty digest"),
 (97,"T","“Applied AI Product Manager” (explicit in digest)"),
 (98,"B","title “Enterprise Payments” — payments business product; digest is PM boilerplate"),
 (99,"B","title “Director of Network Programs” — provider-network programs (Optum)"),
 (100,"T","dup of j-p-morgan Asset Mgmt PO: “mission-critical data product … AI-enabled automation”"),
 (101,"T","“build and scale a mission-critical data product … AI-enabled automation, Agentic AI readiness”"),
 (102,"T","dup of Utilities PM: “Digital Utilities … end-to-end platform product management”; empty digest"),
 (103,"T","title “Chase Offers Ad Server” — ad-serving tech; empty digest"),
 (104,"B","“real-time payments portfolio … Corporate Banking clients … end-to-end lifecycle management”"),
 (105,"B","“mutual funds, separately managed accounts” (product marketing & sales enablement)"),
 (106,"T","“AI Product Management Transformation in Product Operations within Infrastructure Platforms”"),
 (107,"T","“AI Product Management Transformation … Infrastructure Platforms” (same posting, indeed)"),
 (108,"B","dup of Structured Working Capital lead: “product strategy, P&L … Trade & Working Capital”; empty digest"),
 (109,"T","title “Product Management-CORE” — core-platform program; empty digest"),
 (110,"T","title “- Enterprise Collaboration” — internal collaboration tooling; empty digest"),
 (111,"U","Capital One PM boilerplate (“booming, vibrant craft”) only; no domain"),
 (112,"B","title “Embedded Payments” + “customer obsessed in driving product visioning” (payments product)"),
 (113,"B","“PNC's Retail Lending organization” (servicing PO in lending line)"),
 (114,"T","“The Digital Product Owner manages the product backlog … partners with business and technology”"),
 (115,"T","“product owner for the Personalization and Business Configurator product” (Advisor Experience)"),
 (116,"T","“Traditional Investment Products - Platforms … Product Owner supporting Agile squads”"),
 (117,"U","jd_digest is Google-SERP chrome; generic “Product Manager”"),
 (118,"U","jd_digest is Google-SERP chrome; generic “Product Owner II”"),
 (119,"U","title “Delivery Product Owner (Marketing)”; jd_digest is Google-SERP chrome"),
 (120,"U","P&C insurer boilerplate only; no role detail"),
 (121,"U","“sequences the product backlog … voice of the customer” — generic; product domain unknown"),
 (122,"U","title “Global Authorities”; empty digest; unexplained term"),
 (123,"B","“Product Manager in Claims and Disputes”"),
 (124,"T","“Personalization and Business Configurator product” (same role as row 115, indeed)"),
 (125,"T","title “Operations & Workflow Applications” — application software; empty digest"),
 (126,"U","empty digest; generic “Product Owner - AVP”"),
 (127,"T","title “Financial Crimes Product Owner – AML Monitoring” — monitoring-platform PO; empty digest"),
 (128,"T","“mobile product experience for Cash Plus Mobile … SDK integrations … partnering closely with engineering”"),
 (129,"B","“Business Banking Deposits and Cash Management”"),
 (130,"T","dup pattern of Hyundai digital PO (“manages the product backlog … partners with business and technology”); empty digest"),
 (131,"B","homeowners-insurer boilerplate; generic PM = insurance product line"),
 (132,"T","“Quotes & Research (QNR) … Wealth Management Platforms” (market-data platform)"),
 (133,"T","title “Enterprise Domains IT Product Owner” — IT product; empty digest"),
 (134,"B","“core insurance and business processes … elicits and documents requirements” (BA/transformation)"),
 (135,"B","title “(Core Business Transformation Projec[t])” — same role as row 134; empty digest"),
 (136,"B","“commerce offerings … merchants access to high value cardmembers” (Citi Commerce, adzuna)"),
 (137,"T","“Technical Product Manager on the AI Agents Platform … foundational developer platform that engineering”"),
 (138,"B","“commerce offerings … merchants” (same posting, dice)"),
 (139,"T","title “Agent Services Product Manager for Agent Builder” (same platform as row 137); empty digest"),
 (140,"B","title “- Consumer Card Servicing”; empty digest"),
 (141,"T","title “Appian Forward Deployed Product Owner” — low-code platform; empty digest"),
 (142,"T","title “Appian … (Bond Management)” — Appian workflow build; empty digest"),
 (143,"T","title “Product Manager- Voice IVR” — telephony self-service platform; empty digest"),
 (144,"U","empty digest; generic “Product Manager II”"),
 (145,"U","empty digest; generic “Product Manager”"),
 (146,"B","title “Installments” — installment-lending line; empty digest"),
 (147,"B","“business processes and workflow needs … integration with technology” (BA/transformation)"),
 (148,"U","title “- Partnerships”; empty digest; domain unknown"),
 (149,"T","title “Employee Knowledge Management & Content” — internal tools; empty digest"),
 (150,"T","“Voice Business Management Operations” — voice-channel platform (IVR-adjacent, cf. row 143)"),
 (151,"B","“digital transformation … digital-first trust and agency” (trust/agency services line)"),
 (152,"U","“Dash” product PO; generic backlog boilerplate; product itself unexplained"),
 (153,"U","dup of Dash Product Owner; empty digest"),
 (154,"B","title “Global Family Office” — wealth service line; empty digest"),
 (155,"T","“operational and product improvements across our brokerage and fintech platforms”"),
 (156,"T","dup of Controls Room PO (“Control Management technology ecosystem”, rows 66/87); empty digest"),
 (157,"T","dup of Controls Room PO - Associate; empty digest"),
 (158,"U","Northern Trust boilerplate only; no role detail"),
]
assert len(V) == 159, len(V)
verdict = {i: v for i, v, _ in V}
evid = {i: e for i, _, e in V}
assert set(verdict) == set(range(159))

def short(t, n=55):
    t = t.strip()
    return t if len(t) <= n else t[:n-1].rstrip() + "…"

tally = collections.defaultdict(lambda: {"T": 0, "B": 0, "U": 0})
for i, r in enumerate(rows):
    tally[r["companyKey"]][verdict[i]] += 1

tot = collections.Counter(verdict.values())
L = []
L.append("# S40-WAVE-BANK — bank/payer PM-role adjudication (159 review rows)")
L.append("")
L.append("Source: `/home/sync/s40/triage/slice-bankreview.csv` (rows in CSV order).")
L.append("TECH = software product management (platform/API/data/engineering-facing, product built by engineers);")
L.append("BUSINESS = financial/healthcare service product (lending, deposits, cards, payments rail, wealth, claims);")
L.append("UNCLEAR = digest too thin/ambiguous (empty, Google-SERP junk, or company boilerplate).")
L.append("")
L.append("## row-by-row verdicts")
L.append("")
FULL = {"T": "TECH", "B": "BUSINESS", "U": "UNCLEAR"}
L.append("| companyKey | title (short) | verdict | deciding signals (quoted from jd_digest, or title where digest is empty/junk) |")
L.append("|---|---|---|---|")
for i, r in enumerate(rows):
    L.append(f"| {r['companyKey']} | {short(r['title'])} | {FULL[verdict[i]]} | {evid[i]} |")
L.append("")
L.append("## per-bank tally")
L.append("")
L.append("companyKey → n_tech / n_business / n_unclear (rows in slice)")
L.append("")
for k, t in sorted(tally.items(), key=lambda kv: -(sum(kv[1].values()))):
    L.append(f"- {k} → {t['T']} / {t['B']} / {t['U']}  (n={sum(t.values())})")
L.append("")

def merged(*keys):
    m = {"T": 0, "B": 0, "U": 0}
    for k in keys:
        for kk in m: m[kk] += tally[k][kk]
    return m

jpm = merged("j-p-morgan", "jpmorgan-chase", "jpmorganchase")
pncf = merged("pnc", "pnc-financial-services", "the-pnc-financial-services-group")
citif = merged("citi", "citigroup")

L.append("## bank overrides")
L.append("")
L.append("Override criterion used: ≥3 decided rows and ≥80% one flavor. (Decided = TECH or BUSINESS.)")
L.append("")
L.append("BANK_OVERRIDE: humana → tech-first — 5/5 decided rows TECH (agile squads, user stories/backlog, ATX internal-tech experience, clinical-platform integrations); this payer's PM craft is software-delivery-shaped, so business tokens rarely fire.")
L.append("BANK_OVERRIDE: citi → business-first — 4/4 decided BUSINESS (Citi Commerce = merchant-facing commerce/card product growth); merge variant key citigroup (merged citi+citigroup: 5/0 business decided).")
L.append("BANK_OVERRIDE: michigan-farm-bureau → business-first — 3/3 BUSINESS; here “Product Owner” is a BA/business-transformation title (requirements, workflows), not an agile software PO — title token misfires.")
L.append("BANK_OVERRIDE: lpl-financial → tech-first — 3/3 decided TECH; the “products” are advisor-workstation software (Personalization & Business Configurator, platform modernization). Thin sample (n=3 decided).")
L.append("BANK_OVERRIDE: h-r-block → tech-first — 2/0 decided TECH (BlockWorks Online tax software, SMB Accounting software line). Thin sample (n=2 decided); direction consistent with Block's software pivot.")
L.append("")
L.append("No override despite prior expectations:")
L.append("- capital-one: 9/7/3 — NOT overwhelmingly tech. The “software company in disguise” prior only holds for digital-product rows (Shopping, Travel, Core Processing, CORE, Enterprise Collaboration); Card/BCP/Virtual Cards/Auto/Enterprise Payments are genuine business product lines. Keep token-first ordering for this bank.")
L.append(f"- JPMorgan family (j-p-morgan + jpmorgan-chase + jpmorganchase, merged {jpm['T']}/{jpm['B']}/{jpm['U']}): tech-leaning (67% of decided) but not ≥80%. First fix the companyKey split (3 keys, same bank); its TECH rows cluster on tech-org anchors (Controls Room, Infrastructure Platforms, Agent Builder, Digital Utilities, Asset-Mgmt data products) that token rules can catch without an override.")
L.append(f"- bny: 5/5/7 — split down the middle, and 7/17 UNCLEAR trace to hackajob/adzuna boilerplate digests, not real ambiguity. Fix digest extraction before any override.")
L.append(f"- pnc family (pnc + pnc-financial-services + the-pnc-financial-services-group, merged {pncf['T']}/{pncf['B']}/{pncf['U']}): business-lean regional-bank pattern, below threshold.")
L.append("- Leans below threshold (n_decided<3): usaa 0/2, unitedhealth-group 0/2, sterling-capital-management 0/2, td-bank 0/1, us-bank 0/1, aaa 0/1, burke-herbert 0/1, american-integrity 0/1, blue-owl 0/1, charles-schwab 0/1, northern-trust 0/1 (all business-lean); hyundai-capital-america 2/0 and fifth-third-bank 2/0 (tech-lean, driven by vendor-tool titles).")
L.append("")
L.append("## rule refinement notes")
L.append("")
L.append("1. **Google-SERP junk treated as digest content.** `gj` rows carry Google search-page chrome (“Skip to main content [Accessibility help] … Google apps …”) as the digest (rows 1–5, 14, 43, 53, 117–119). Token scoring sees nothing → auto-review. Detect `“Skip to main content [Accessibility help]”` / `google.com/websearch` prefixes, treat digest as EMPTY, and fall back to title tokens (or re-scrape). Title tokens alone resolved 6 of those 10 rows.")
L.append("2. **Empty digests are the #1 review driver.** ~30 careerjet rows and 1 li row have blank jd_digest; several more (dice/jooble/muse) carry only company profiles. 15 of the 36 UNCLEAR rows are empty-digest generics (e.g. “Product Manager III”, “Product Owner - AVP”, “AEP Enablement Services”, “XDLC Transformation”, “Global Authorities”, “Dash”). Recommend a title-token pass + re-fetch queue for empty digests rather than human review.")
L.append("3. **Company boilerplate false-fires tech tokens.** BNY's culture blurb (“teams harness cutting-edge AI and breakthrough technologies…”) is in nearly every BNY posting — an “AI” token would wrongly grade rows 80/86 TECH (they are boilerplate-only → UNCLEAR). Same for hackajob prefixes and Citi's “219,000 dedicated people” intro. Strip leading boilerplate (hackajob/culture/company-profile sentences) before token scoring; require tokens from the role/ responsibilities section.")
L.append("4. **“platform” misfires on financial platforms.** “Global Clearing Platform”, “Liquidity & Margin Platform”, “Global Payments and Trade Client Platform”, “Wealth Management Platforms”, “Merchant Services Platform” are all business-service platforms (graded BUSINESS/TECH on other signals). “platform” should only count as TECH with a co-token: API, developer, engineering, SDK, digital utilities, data. Countervailing win: “API-first platform development” was the JPM tokenization row's TECH decider.")
L.append("5. **New TECH tokens worth adding (proved decisive):** Appian, Salesforce, Delinea/PAM, “Ad Server”, IVR, Epic (as tool), SDK, “developer platform”, “API-first”, “data product(s)”, “Applied AI”, “Technical Product Manager”, “Agile squads/user stories/backlog” (agile-craft phrases), “Digital Utilities”. Also title-domain tokens: Informatics, Mobile Product Manager, IT Product Owner.")
L.append("6. **New BUSINESS tokens worth adding:** P&L (ownership), “go to market”, “market positioning”, “industry strategy”, “policy positions”, “value propositions”, “product marketing”, installments, co-branded/co branded, “virtual cards”, “embedded payments”, checking (as product), “trade & working capital”, FX, ACH, “trust and agency”, “corporate trust”, escrow, “global family office”, “deposits and cash management”, “retail lending organization”, “claims and disputes”, “commerce offerings”, “cardmembers”, “product line(s)”, “acquisition and retention”. Also “Product Owner” used as a BA title (Michigan Farm Bureau pattern: “elicits and documents requirements”).")
L.append("7. **AML / fraud / risk rows split by framing — needs token pairs.** TECH when framed as systems: “AML Agentic Solutions”, “AML Monitoring” PO, Controls Room “technology ecosystem”, GRC “technology capabilities” (engagement with dev/engineering). BUSINESS when attached to a product line: “Core Cash Fraud Prevention - Payments”, government-market expansion for Commercial Bank Payments. Pair AML/financial-crimes/fraud with (platform|monitoring|solutions|technology|engineering) → tech; with (payments|cash|card|lending|market) → business.")
L.append("8. **Agentic/AI splits both ways.** “AI Agents Platform … foundational developer platform that engineering” → TECH; “agentic commerce and payments products … partner with engineering” → TECH; but “agentic commerce industry strategy … policy positions, standards” → BUSINESS. Require agentic/AI tokens to co-occur with build/engineering/platform tokens to count as TECH.")
L.append("9. **Dedupe before adjudication.** Same posting arrives under 3 JPM companyKey variants and across sources with different digest quality (e.g. jpmorgan-chase “Asset Management - Product Owner” empty vs j-p-morgan rich; Citi Commerce ×5; Controls Room ×4; Head of Product Practices ×2). Normalize companyKey variants (j-p-morgan/jpmorgan-chase/jpmorganchase; citi/citigroup; pnc/pnc-financial-services/the-pnc-financial-services-group; synchrony/synchrony-financial) and dedupe on normalized title — 12+ rows here are pure duplicates that each cost a review.")
L.append("10. **New gray zone — internal-ops “products”.** Payroll digital experience (graded TECH on “digital product vision”), Learning & Skills (UNCLEAR), Employee Knowledge Management (TECH on internal-tools reading), Email Marketing (BUSINESS), PMO/Product Operations (UNCLEAR). Neither financial product nor clearly engineer-built software; consider an explicit internal-ops bucket or default-review with a narrow whitelist (“digital product vision”, “internal tools”).")
L.append("")
L.append("## count summary")
L.append("")
L.append(f"- total rows adjudicated: 159")
L.append(f"- TECH: {tot['T']} ({tot['T']/159:.1%})")
L.append(f"- BUSINESS: {tot['B']} ({tot['B']/159:.1%})")
L.append(f"- UNCLEAR: {tot['U']} ({tot['U']/159:.1%})")
L.append(f"- of decided rows ({tot['T']+tot['B']}): {tot['T']/(tot['T']+tot['B']):.0%} TECH / {tot['B']/(tot['T']+tot['B']):.0%} BUSINESS")
L.append(f"- UNCLEAR causes (approx): 15 empty-digest generics (careerjet/li) + 6 Google-SERP junk (gj) + 12 company-boilerplate-only (adzuna/hackajob/dice/jooble) + 3 genuinely ambiguous digests (BNY BA/PO hybrid, Capital One PMO org role, M&T “Dash”). ≈33/36 are digest-extraction failures, not true role ambiguity — a re-scrape pass would resolve most.")
L.append(f"- company keys: {len(tally)} raw ({' + '.join(k for k in ['j-p-morgan','jpmorgan-chase','jpmorganchase'])} and pnc/citi variants are the same employers)")

open(OUT, "w").write("\n".join(L) + "\n")
print("wrote", OUT)
print("TOTALS  T/B/U:", dict(tot))
print("banks:", len(tally))
for k, t in sorted(tally.items(), key=lambda kv: -sum(kv[1].values())):
    print(f"  {k:45s} T{t['T']} B{t['B']} U{t['U']}")
