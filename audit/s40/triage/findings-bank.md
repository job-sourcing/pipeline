# S40-WAVE-BANK — bank/payer PM-role adjudication (159 review rows)

Source: `/home/sync/s40/triage/slice-bankreview.csv` (rows in CSV order).
TECH = software product management (platform/API/data/engineering-facing, product built by engineers);
BUSINESS = financial/healthcare service product (lending, deposits, cards, payments rail, wealth, claims);
UNCLEAR = digest too thin/ambiguous (empty, Google-SERP junk, or company boilerplate).

## row-by-row verdicts

| companyKey | title (short) | verdict | deciding signals (quoted from jd_digest, or title where digest is empty/junk) |
|---|---|---|---|
| the-pnc-financial-services-group | Product Owner III- Payments | BUSINESS | “PNC's Retail lending organization” — payments PO sits inside the lending line |
| td-bank | Senior Product Manager - Checking (US) | BUSINESS | title “- Checking (US)” (deposit product); jd_digest is Google-SERP chrome |
| cvs-health | Senior Product Manager- Informatics (IC) | TECH | title “Informatics” = data/analytics product; jd_digest is Google-SERP chrome |
| cvs-health | Senior Product Manager, Caremark Member Advocacy | BUSINESS | title “Caremark Member Advocacy” = member service program; jd_digest is Google-SERP chrome |
| capital-one | Senior Product Manager, Growth - Capital One Shopping… | TECH | title “Growth - Capital One Shopping” = consumer shopping app; jd_digest is Google-SERP chrome |
| vanguard | Senior Product Owner Consultant | UNCLEAR | jd_digest is Google-SERP chrome; no role signal at all |
| capital-one | Senior Product Manager - Card Partnerships | BUSINESS | title “- Card Partnerships” (co-brand card); empty digest |
| lpl-financial | AVP, Wealth Advisors Group Product Manager | TECH | “modernize a platform … solutions that help financial advisors serve investors” (advisor platform) |
| barclays | Senior Product Owner | TECH | “innovative marketing technology solutions … MarTech capabilities” |
| bny | Senior Specialist, POM Product Owner | UNCLEAR | BNY culture boilerplate only (“20% of the world's investible assets”); no role detail |
| burke-herbert-bank-trust | Senior Product Manager | BUSINESS | “force multiplier for the Product & Payments organization … central integrator across business lines” |
| truist | Senior Product Manager, Email Marketing | BUSINESS | title “Email Marketing” = marketing channel program; empty digest |
| cvs-health | Senior Product Manager, Fraud & Abuse | UNCLEAR | title “Fraud & Abuse” — FWA program vs FWA analytics undecidable; empty digest |
| j-p-morgan | Product Manager - Senior Associate | BUSINESS | “Amazon Credit Card Partnership team … servicing enhancements across Amazon and Chase platfo[rms]” |
| humana | Senior Product Owner | UNCLEAR | jd_digest is Google-SERP chrome; generic Product Owner title |
| truist | Group Product Manager II - Agile | TECH | title “Group Product Manager II - Agile”; digest is Truist apply-flow boilerplate only |
| lpl-financial | Sr. Product Analyst | UNCLEAR | empty digest; generic “Sr. Product Analyst” |
| pnc-financial-services | Product Owner III - AML Agentic Solutions | TECH | title “- AML Agentic Solutions” — agentic-AI AML tooling; empty digest |
| huntington-national-bank | Senior Product Manager, Embedded Payments & Strategic… | BUSINESS | title “Embedded Payments & Strategic Partnerships” — embedded-finance payments product; empty digest |
| capital-one | Senior Manager, Product Manager- Spend Controls Lead (… | BUSINESS | title “Spend Controls Lead (Business Cards & Payments)”; empty digest |
| citigroup | Citi Commerce, Product Lead | BUSINESS | dup of Citi Commerce lead: “commerce offerings … merchants access to high value cardmembers”; empty digest |
| h-r-block | Group Product Manager, SMB Accounting | TECH | title “SMB Accounting” = accounting-software line (Lumaris); empty digest |
| humana | Senior Product Manager | TECH | “partner closely with business, technology, and design stakeholders” on customer-journey products |
| new-york-life | Senior Associate, Product Owner Weath Experience | UNCLEAR | title “Wealth Experience” — digital experience vs wealth product undecidable; empty digest |
| pnc-financial-services | Product Owner Sr, Global Payments | BUSINESS | title “Product Owner Sr, Global Payments”; empty digest |
| american-express | Senior Product Manager - Agentic Commerce | TECH | title “- Agentic Commerce” — AI-agent commerce product build; empty digest |
| capital-one | Senior Product Manager - Card Team | BUSINESS | title “- Card Team”; empty digest |
| capital-one | Senior Product Manager - Core Processing | TECH | title “- Core Processing” — core card-processing systems; empty digest |
| cvs-health | Senior Product Manager-Revenue Cycle Management-Epic | BUSINESS | title “Revenue Cycle Management-Epic” — billing ops on the EHR; empty digest |
| h-r-block | Senior Product Manager, BlockWorks Online | TECH | title “BlockWorks Online” — professional tax software; empty digest |
| humana | Senior Product Manager | TECH | “clinical platforms, telephony, data systems, and enterprise architecture” |
| humana | Senior Product Owner, Clinical Operations | TECH | title “Product Owner, Clinical Operations” (Humana POs run agile delivery); empty digest |
| bny | Senior Specialist, POM Product Owner | BUSINESS | “Loans Modeling & Analytics … Corporate Trust Analytics Group … quantitative finance” |
| capital-one | Senior Manager, Product Manager-Risk, Anti-Money Laund… | TECH | title “Risk, Anti-Money Laundering” (Capital One builds in-house AML tech); empty digest |
| citi | Citi Commerce, Product Lead - Citi | BUSINESS | “evolving its current commerce offerings … merchants access to high value cardmembers” |
| citi | Citi Commerce, Product Lead | BUSINESS | “evolving its current commerce offerings … merchants” (same posting, dice) |
| capital-one | Sr. Associate, Product Management - Auto | BUSINESS | “Product Management - Auto” — auto-lending line; the tech talk is Capital One PM boilerplate |
| huntington-national-bank | Salesforce Product Manager Sr | TECH | title “Salesforce Product Manager Sr” — CRM platform; empty digest |
| keybank | Product Manager III | UNCLEAR | empty digest; generic “Product Manager III” |
| capital-one | Senior Associate, Product Manager - Business Cards & P… | BUSINESS | title “- Business Cards & Payments”; empty digest |
| charles-schwab | Senior Product Manager - Business Strategy | BUSINESS | title “- Business Strategy” — business-side strategy role; empty digest |
| bny | Senior Specialist, Product Owner | TECH | “turn enterprise data into trusted, reusable … data products … Product, Engineering, Data Governance” |
| humana | Senior Product Owner | TECH | “Agile delivery team by defining user stories and prioritizing product backlog … technology outcomes” |
| sumitomo-mitsui-banking-corporation | Senior Product Owner - Middle & Back Office (MBO), FICC | UNCLEAR | title “Middle & Back Office (MBO), FICC”; jd_digest is Google-SERP chrome |
| barclays | Senior Product Manager / Product Owner | TECH | “Governance, Risk and Compliance (GRC) technology capabilities … work closely with product teams, engi[neers]” |
| keybank | Product Manager: Senior Partnership Lead | UNCLEAR | title “Senior Partnership Lead”; empty digest; domain unknown |
| unitedhealth-group | Sr Director of Product Management - State Gov Program… | BUSINESS | “product strategy, market positioning, and portfolio execution for the Program” (state-gov program) |
| humana | Senior Director of Product Management | TECH | “Associate Technology Experience (ATX) team … product discovery, roadmaps” (internal tools) |
| peak6-investments-llc | Head of Product | TECH | “technologist-operator … transformation roadmap … software … like a technology company” |
| capital-one | Director of Product: Capital One Shopping (Remote - El… | TECH | “Capital One Shopping … use data to tell a story … define metrics” |
| jpmorganchase | Product Manager, Agentic Commerce & Payments-Vice Pres… | TECH | “roadmap, development … of agentic commerce and payments products. Partner with engineering” |
| jpmorganchase | Product Manager, Agentic Commerce Industry Strategy-Pa… | BUSINESS | “industry strategy … policy positions, standards, value propositions, and product direction” |
| jpmorganchase | Payments Value Added Services Product Manager - Vice P… | TECH | “tokenization and account updater … Lead API-first platform development” |
| jpmorganchase | Co Branded Card Product Manager - Vice President | BUSINESS | title “Co Branded Card Product Manager”; jd_digest is Google-SERP chrome |
| bny | Vice President, POM Product Management | BUSINESS | “Global Clearing Platform team … product strategy and development” — clearing service, not software |
| bny | Senior Vice President, Product Management | TECH | “Applied AI Product Manager … cutting-edge AI and breakthrough technologies” |
| bny | Senior Vice President, POM Product Management | BUSINESS | “Corporate Trust – Escrow, Specialty, and Public Finance team” |
| bny | Vice President, POM Product Owner | UNCLEAR | “Business Analyst/Product Owner … scalable business requirements” — no product domain given |
| bny | Senior Vice President, Learning & Skills Product Owner | UNCLEAR | “product vision, strategy, and roadmap for learning and skills” — L&D product, software unclear |
| state-street | Head of Product and User Experience, MD | TECH | “mobile- and AI-first … advisory platform … Product, Design, and UX organization” |
| capital-one | Director of Product Management, Capital One Travel | TECH | title “Capital One Travel” — travel-booking digital product; empty digest |
| aaa | Head of Product | BUSINESS | “development, improvement, and distribution of product line(s) … acquisition and rete[ntion]” |
| bny | Director, Product Management, Payroll | TECH | “delivering the digital product vision for payroll experiences” (digital payroll product) |
| j-p-morgan | Product Director - Government Market and Product Expan… | BUSINESS | “Commercial Bank Payments team … subject matter expert for the Government market segment” |
| bny | Vice President, POM Product Owner | UNCLEAR | “defining and executing product strategies that drive innovation” — generic, no domain |
| usaa | Director, Product Management - Credit Card | BUSINESS | title “- Credit Card”; empty digest |
| j-p-morgan | Controls Room - Product Owner - Vice President | TECH | “collecting, analyzing, and monitoring firmwide risk-based intelligence” (Controls Room risk platform) |
| j-p-morgan | Product Manager, Vice President | TECH | “Corporate & Investment Banking Planning & Analysis Data Transformati[on]” |
| j-p-morgan | Personalization Product Manager - Vice President | TECH | “Personalization & Customer Insights Team” (data/ML personalization) |
| j-p-morgan | Payments Product Manager - Vice President | BUSINESS | “Merchant Services Platform team” — merchant-acquiring payments business |
| bny | Director, POM Product Management | TECH | “Enterprise Transformation … leverage AI, automation, and data-driven insights” |
| capital-one | Director, Product Management, Financial Core, Engine | TECH | title “Financial Core, Engine” — core financial systems engine; empty digest |
| morgan-stanley | Capital Markets Product Owner - Assistant Vice Preside… | UNCLEAR | title “Capital Markets Product Owner”; empty digest |
| synchrony-financial | VP, Privileged Secret Server Product Owner - Delinea | TECH | “Delinea suite of products … privileged session management/recording” (PAM software) |
| synchrony | VP, Privileged Secret Server Product Owner - Delinea | TECH | title “Privileged Secret Server Product Owner - Delinea”; empty digest |
| blue-owl-capital-holdings | Head of Credit Product Marketing, Principal | BUSINESS | “Head of Credit Product Marketing” — credit fund product marketing, not software |
| j-p-morgan | Utilities Product Manager, Vice President | TECH | “Digital Utilities … lead end-to-end platform product management” |
| bny | Senior Director, POM Product Management Manager | UNCLEAR | empty digest; generic “POM Product Management Manager” |
| sumitomo-mitsui-banking-corporation | Product Owner - Director | UNCLEAR | empty digest; generic “Product Owner - Director” |
| bny | Director, Product Solutions Specialist | BUSINESS | “Deposit Enablement Group within the Liquidity & Margin Platform” |
| bny | Vice President, Product Management | UNCLEAR | BNY boilerplate mentioning AI; no role detail |
| bny | Senior Director, FX Product Management Manager | BUSINESS | “International Payments FX and Next Gen Payments Products … FX Payments Products roadmap” |
| sumitomo-mitsui-financial-group-inc | Product Owner - Director | UNCLEAR | SMFG company-profile boilerplate only; no role detail |
| capital-one | Director, Product Management | Virtual Cards | BUSINESS | “Virtual Cards” — B2B virtual-card payments product; tech talk is PM boilerplate |
| sterling-capital-management-llc | Director, Product Marketing & Sales Enablement | BUSINESS | “investment advisory services through mutual funds, separately managed accounts” (product marketing) |
| j-p-morgan | Personalization & Insights, Executive Director, Produc… | TECH | “Consumer & Community Banking Personalization and Insights … cross-product synergies” (data/ML org) |
| bny | Vice President, POM Product Owner | UNCLEAR | AI-flavored culture boilerplate only; no role detail |
| j-p-morgan | Controls Room - Product Owner - Vice President | TECH | “future of the Control Management technology ecosystem … lead a team of Product Owners” |
| capital-one | Sr. Director of Product: Capital One Shopping (Remote… | TECH | “Capital One Shopping … data to tell a story, form a hypothesis and define metrics” |
| capital-one | Head of PMO & Product Operations | UNCLEAR | “operating backbone for a complex, multi-team organization … how work flows” — org PMO, no product |
| jpmorganchase | Structured Working Capital Global Product Lead - Payme… | BUSINESS | “product strategy, P&L and end to end product delivery … Trade & Working Capital” |
| jpmorgan-chase | Product Manager Vice President - Go to Market Strategy… | UNCLEAR | title “Go to Market Strategy & Execution”; empty digest |
| jpmorgan-chase | Product Manager, Vice President - AEP Enablement Servi… | UNCLEAR | title “AEP Enablement Services” (acronym unexpanded); empty digest |
| usaa | Director, Product Management - Bank | BUSINESS | title “- Bank” + “highly competitive products, exceptional service and trusted advice” (banking products) |
| jpmorgan-chase | Core Cash Fraud Prevention Product Manager - Payments… | BUSINESS | title “Core Cash Fraud Prevention … Payments” — fraud controls on cash product; empty digest |
| jpmorgan-chase | Payments- XDLC Transformation- Product Manager- Vice P… | UNCLEAR | title “XDLC Transformation” (acronym unexpanded); empty digest |
| morgan-stanley | E*TRADE by Morgan Stanley Mobile Product Manager, Assi… | TECH | title “E*TRADE … Mobile Product Manager” — mobile app PM; empty digest |
| bny | Vice President, POM Product Management | TECH | “Applied AI Product Manager” (explicit in digest) |
| capital-one | Director, Product Management, Enterprise Payments | BUSINESS | title “Enterprise Payments” — payments business product; digest is PM boilerplate |
| unitedhealth-group | Director of Network Programs (Sr. Product Manager) - R… | BUSINESS | title “Director of Network Programs” — provider-network programs (Optum) |
| jpmorgan-chase | Asset Management - Product Owner - Vice President | TECH | dup of j-p-morgan Asset Mgmt PO: “mission-critical data product … AI-enabled automation” |
| j-p-morgan | Asset Management - Product Owner - Vice President | TECH | “build and scale a mission-critical data product … AI-enabled automation, Agentic AI readiness” |
| jpmorgan-chase | Product Manager, Vice President - Utilities | TECH | dup of Utilities PM: “Digital Utilities … end-to-end platform product management”; empty digest |
| jpmorgan-chase | Vice President, Product Manager - Chase Offers Ad Serv… | TECH | title “Chase Offers Ad Server” — ad-serving tech; empty digest |
| barclays | VP - ACH Product Manager | BUSINESS | “real-time payments portfolio … Corporate Banking clients … end-to-end lifecycle management” |
| sterling-capital-management-llc | Director, Product Marketing & Sales Enablement (Charlo… | BUSINESS | “mutual funds, separately managed accounts” (product marketing & sales enablement) |
| jpmorgan-chase | Product Director - Head of Product Practices | TECH | “AI Product Management Transformation in Product Operations within Infrastructure Platforms” |
| jpmorganchase | Product Director - Head of Product Practices | TECH | “AI Product Management Transformation … Infrastructure Platforms” (same posting, indeed) |
| jpmorgan-chase | Structured Working Capital Product Manager – Payments… | BUSINESS | dup of Structured Working Capital lead: “product strategy, P&L … Trade & Working Capital”; empty digest |
| capital-one | Director, Product Management-CORE | TECH | title “Product Management-CORE” — core-platform program; empty digest |
| capital-one | Director, Product Management - Enterprise Collaboration | TECH | title “- Enterprise Collaboration” — internal collaboration tooling; empty digest |
| capital-one | Senior Director, Product Management | UNCLEAR | Capital One PM boilerplate (“booming, vibrant craft”) only; no domain |
| us-bank | Team Product Manager Embedded Payments | BUSINESS | title “Embedded Payments” + “customer obsessed in driving product visioning” (payments product) |
| the-pnc-financial-services-group | Product Owner II- Servicing | BUSINESS | “PNC's Retail Lending organization” (servicing PO in lending line) |
| hyundai-capital-america | Product Owner | TECH | “The Digital Product Owner manages the product backlog … partners with business and technology” |
| lpl-financial | AVP, Product Owner | TECH | “product owner for the Personalization and Business Configurator product” (Advisor Experience) |
| morgan-stanley | Product Owner - AVP | TECH | “Traditional Investment Products - Platforms … Product Owner supporting Agile squads” |
| h-r-block | Product Manager | UNCLEAR | jd_digest is Google-SERP chrome; generic “Product Manager” |
| pnc | Product Owner II | UNCLEAR | jd_digest is Google-SERP chrome; generic “Product Owner II” |
| zions-bancorporation | Delivery Product Owner (Marketing) | UNCLEAR | title “Delivery Product Owner (Marketing)”; jd_digest is Google-SERP chrome |
| berkshire-hathaway-guard-insurance-company | Product Owner | UNCLEAR | P&C insurer boilerplate only; no role detail |
| m-t-bank | Product Owner II | UNCLEAR | “sequences the product backlog … voice of the customer” — generic; product domain unknown |
| j-p-morgan | Global Authorities Product Manager | UNCLEAR | title “Global Authorities”; empty digest; unexplained term |
| j-p-morgan | Product Manager- Claims & Disputes | BUSINESS | “Product Manager in Claims and Disputes” |
| lpl-financial | AVP, Product Owner | TECH | “Personalization and Business Configurator product” (same role as row 115, indeed) |
| truist | Product Owner - Operations & Workflow Applications | TECH | title “Operations & Workflow Applications” — application software; empty digest |
| morgan-stanley | Product Owner - AVP | UNCLEAR | empty digest; generic “Product Owner - AVP” |
| fifth-third-bank | Financial Crimes Product Owner – AML Monitoring | TECH | title “Financial Crimes Product Owner – AML Monitoring” — monitoring-platform PO; empty digest |
| vanguard | Product Manager, Specialist | TECH | “mobile product experience for Cash Plus Mobile … SDK integrations … partnering closely with engineering” |
| j-p-morgan | Product Manager - Strategy | BUSINESS | “Business Banking Deposits and Cash Management” |
| hyundai-capital-america | Product Owner | TECH | dup pattern of Hyundai digital PO (“manages the product backlog … partners with business and technology”); empty digest |
| american-integrity-insurance-company | Product Manager | BUSINESS | homeowners-insurer boilerplate; generic PM = insurance product line |
| morgan-stanley | Product Owner, Quotes & Research (QNR) - AVP | TECH | “Quotes & Research (QNR) … Wealth Management Platforms” (market-data platform) |
| fifth-third-bank | Enterprise Domains IT Product Owner | TECH | title “Enterprise Domains IT Product Owner” — IT product; empty digest |
| michigan-farm-bureau | Product Owner | BUSINESS | “core insurance and business processes … elicits and documents requirements” (BA/transformation) |
| michigan-farm-bureau | Product Owner (Core Business Transformation Projec | BUSINESS | title “(Core Business Transformation Projec[t])” — same role as row 134; empty digest |
| citi | Citi Commerce, Product Manager - Citi | BUSINESS | “commerce offerings … merchants access to high value cardmembers” (Citi Commerce, adzuna) |
| jpmorgan-chase | Agent Core Product Manager for Agent Builder | TECH | “Technical Product Manager on the AI Agents Platform … foundational developer platform that engineering” |
| citi | Citi Commerce, Product Manager | BUSINESS | “commerce offerings … merchants” (same posting, dice) |
| jpmorgan-chase | Agent Services Product Manager for Agent Builder | TECH | title “Agent Services Product Manager for Agent Builder” (same platform as row 137); empty digest |
| pnc-financial-services | Product Manager II- Consumer Card Servicing | BUSINESS | title “- Consumer Card Servicing”; empty digest |
| m-t-bank | Appian Forward Deployed Product Owner | TECH | title “Appian Forward Deployed Product Owner” — low-code platform; empty digest |
| m-t-bank | Appian Forward Deployed Product Owner (Bond Management) | TECH | title “Appian … (Bond Management)” — Appian workflow build; empty digest |
| jpmorgan-chase | Product Manager- Voice IVR | TECH | title “Product Manager- Voice IVR” — telephony self-service platform; empty digest |
| pnc-financial-services | Product Manager II | UNCLEAR | empty digest; generic “Product Manager II” |
| citigroup | Product Manager | UNCLEAR | empty digest; generic “Product Manager” |
| huntington-national-bank | Installments Product Manager | BUSINESS | title “Installments” — installment-lending line; empty digest |
| michigan-farm-bureau | Product Owner (Core Business Transformation Projec | BUSINESS | “business processes and workflow needs … integration with technology” (BA/transformation) |
| capital-one | Product Manager - Partnerships | UNCLEAR | title “- Partnerships”; empty digest; domain unknown |
| m-t-bank | Forward Deployed Product Owner - Employee Knowledge Ma… | TECH | title “Employee Knowledge Management & Content” — internal tools; empty digest |
| j-p-morgan | Product Manager- Voice | TECH | “Voice Business Management Operations” — voice-channel platform (IVR-adjacent, cf. row 143) |
| m-t-bank | Product Owner II (Institutional Services) | BUSINESS | “digital transformation … digital-first trust and agency” (trust/agency services line) |
| m-t-bank | Dash Product Owner I (Hybrid - Buffalo, NY) | UNCLEAR | “Dash” product PO; generic backlog boilerplate; product itself unexplained |
| m-t-bank | Dash Product Owner I (Hybrid - Buffalo, NY) | UNCLEAR | dup of Dash Product Owner; empty digest |
| northern-trust | Associate Product Manager, Global Family Office | BUSINESS | title “Global Family Office” — wealth service line; empty digest |
| us-tiger-securities-inc | Product Management Intern | TECH | “operational and product improvements across our brokerage and fintech platforms” |
| jpmorgan-chase | Controls Room - Product Owner - Associate | TECH | dup of Controls Room PO (“Control Management technology ecosystem”, rows 66/87); empty digest |
| jpmorganchase | Controls Room - Product Owner - Associate | TECH | dup of Controls Room PO - Associate; empty digest |
| northern-trust | Associate Product Manager | UNCLEAR | Northern Trust boilerplate only; no role detail |

## per-bank tally

companyKey → n_tech / n_business / n_unclear (rows in slice)

- capital-one → 9 / 7 / 3  (n=19)
- bny → 5 / 5 / 7  (n=17)
- j-p-morgan → 8 / 5 / 1  (n=14)
- jpmorgan-chase → 8 / 2 / 3  (n=13)
- jpmorganchase → 4 / 3 / 0  (n=7)
- m-t-bank → 3 / 1 / 3  (n=7)
- humana → 5 / 0 / 1  (n=6)
- morgan-stanley → 3 / 0 / 2  (n=5)
- cvs-health → 1 / 2 / 1  (n=4)
- lpl-financial → 3 / 0 / 1  (n=4)
- pnc-financial-services → 1 / 2 / 1  (n=4)
- citi → 0 / 4 / 0  (n=4)
- barclays → 2 / 1 / 0  (n=3)
- truist → 2 / 1 / 0  (n=3)
- huntington-national-bank → 1 / 2 / 0  (n=3)
- h-r-block → 2 / 0 / 1  (n=3)
- michigan-farm-bureau → 0 / 3 / 0  (n=3)
- the-pnc-financial-services-group → 0 / 2 / 0  (n=2)
- vanguard → 1 / 0 / 1  (n=2)
- citigroup → 0 / 1 / 1  (n=2)
- keybank → 0 / 0 / 2  (n=2)
- sumitomo-mitsui-banking-corporation → 0 / 0 / 2  (n=2)
- unitedhealth-group → 0 / 2 / 0  (n=2)
- usaa → 0 / 2 / 0  (n=2)
- sterling-capital-management-llc → 0 / 2 / 0  (n=2)
- hyundai-capital-america → 2 / 0 / 0  (n=2)
- fifth-third-bank → 2 / 0 / 0  (n=2)
- northern-trust → 0 / 1 / 1  (n=2)
- td-bank → 0 / 1 / 0  (n=1)
- burke-herbert-bank-trust → 0 / 1 / 0  (n=1)
- new-york-life → 0 / 0 / 1  (n=1)
- american-express → 1 / 0 / 0  (n=1)
- charles-schwab → 0 / 1 / 0  (n=1)
- peak6-investments-llc → 1 / 0 / 0  (n=1)
- state-street → 1 / 0 / 0  (n=1)
- aaa → 0 / 1 / 0  (n=1)
- synchrony-financial → 1 / 0 / 0  (n=1)
- synchrony → 1 / 0 / 0  (n=1)
- blue-owl-capital-holdings → 0 / 1 / 0  (n=1)
- sumitomo-mitsui-financial-group-inc → 0 / 0 / 1  (n=1)
- us-bank → 0 / 1 / 0  (n=1)
- pnc → 0 / 0 / 1  (n=1)
- zions-bancorporation → 0 / 0 / 1  (n=1)
- berkshire-hathaway-guard-insurance-company → 0 / 0 / 1  (n=1)
- american-integrity-insurance-company → 0 / 1 / 0  (n=1)
- us-tiger-securities-inc → 1 / 0 / 0  (n=1)

## bank overrides

Override criterion used: ≥3 decided rows and ≥80% one flavor. (Decided = TECH or BUSINESS.)

BANK_OVERRIDE: humana → tech-first — 5/5 decided rows TECH (agile squads, user stories/backlog, ATX internal-tech experience, clinical-platform integrations); this payer's PM craft is software-delivery-shaped, so business tokens rarely fire.
BANK_OVERRIDE: citi → business-first — 4/4 decided BUSINESS (Citi Commerce = merchant-facing commerce/card product growth); merge variant key citigroup (merged citi+citigroup: 5/0 business decided).
BANK_OVERRIDE: michigan-farm-bureau → business-first — 3/3 BUSINESS; here “Product Owner” is a BA/business-transformation title (requirements, workflows), not an agile software PO — title token misfires.
BANK_OVERRIDE: lpl-financial → tech-first — 3/3 decided TECH; the “products” are advisor-workstation software (Personalization & Business Configurator, platform modernization). Thin sample (n=3 decided).
BANK_OVERRIDE: h-r-block → tech-first — 2/0 decided TECH (BlockWorks Online tax software, SMB Accounting software line). Thin sample (n=2 decided); direction consistent with Block's software pivot.

No override despite prior expectations:
- capital-one: 9/7/3 — NOT overwhelmingly tech. The “software company in disguise” prior only holds for digital-product rows (Shopping, Travel, Core Processing, CORE, Enterprise Collaboration); Card/BCP/Virtual Cards/Auto/Enterprise Payments are genuine business product lines. Keep token-first ordering for this bank.
- JPMorgan family (j-p-morgan + jpmorgan-chase + jpmorganchase, merged 20/10/4): tech-leaning (67% of decided) but not ≥80%. First fix the companyKey split (3 keys, same bank); its TECH rows cluster on tech-org anchors (Controls Room, Infrastructure Platforms, Agent Builder, Digital Utilities, Asset-Mgmt data products) that token rules can catch without an override.
- bny: 5/5/7 — split down the middle, and 7/17 UNCLEAR trace to hackajob/adzuna boilerplate digests, not real ambiguity. Fix digest extraction before any override.
- pnc family (pnc + pnc-financial-services + the-pnc-financial-services-group, merged 1/4/2): business-lean regional-bank pattern, below threshold.
- Leans below threshold (n_decided<3): usaa 0/2, unitedhealth-group 0/2, sterling-capital-management 0/2, td-bank 0/1, us-bank 0/1, aaa 0/1, burke-herbert 0/1, american-integrity 0/1, blue-owl 0/1, charles-schwab 0/1, northern-trust 0/1 (all business-lean); hyundai-capital-america 2/0 and fifth-third-bank 2/0 (tech-lean, driven by vendor-tool titles).

## rule refinement notes

1. **Google-SERP junk treated as digest content.** `gj` rows carry Google search-page chrome (“Skip to main content [Accessibility help] … Google apps …”) as the digest (rows 1–5, 14, 43, 53, 117–119). Token scoring sees nothing → auto-review. Detect `“Skip to main content [Accessibility help]”` / `google.com/websearch` prefixes, treat digest as EMPTY, and fall back to title tokens (or re-scrape). Title tokens alone resolved 6 of those 10 rows.
2. **Empty digests are the #1 review driver.** ~30 careerjet rows and 1 li row have blank jd_digest; several more (dice/jooble/muse) carry only company profiles. 15 of the 36 UNCLEAR rows are empty-digest generics (e.g. “Product Manager III”, “Product Owner - AVP”, “AEP Enablement Services”, “XDLC Transformation”, “Global Authorities”, “Dash”). Recommend a title-token pass + re-fetch queue for empty digests rather than human review.
3. **Company boilerplate false-fires tech tokens.** BNY's culture blurb (“teams harness cutting-edge AI and breakthrough technologies…”) is in nearly every BNY posting — an “AI” token would wrongly grade rows 80/86 TECH (they are boilerplate-only → UNCLEAR). Same for hackajob prefixes and Citi's “219,000 dedicated people” intro. Strip leading boilerplate (hackajob/culture/company-profile sentences) before token scoring; require tokens from the role/ responsibilities section.
4. **“platform” misfires on financial platforms.** “Global Clearing Platform”, “Liquidity & Margin Platform”, “Global Payments and Trade Client Platform”, “Wealth Management Platforms”, “Merchant Services Platform” are all business-service platforms (graded BUSINESS/TECH on other signals). “platform” should only count as TECH with a co-token: API, developer, engineering, SDK, digital utilities, data. Countervailing win: “API-first platform development” was the JPM tokenization row's TECH decider.
5. **New TECH tokens worth adding (proved decisive):** Appian, Salesforce, Delinea/PAM, “Ad Server”, IVR, Epic (as tool), SDK, “developer platform”, “API-first”, “data product(s)”, “Applied AI”, “Technical Product Manager”, “Agile squads/user stories/backlog” (agile-craft phrases), “Digital Utilities”. Also title-domain tokens: Informatics, Mobile Product Manager, IT Product Owner.
6. **New BUSINESS tokens worth adding:** P&L (ownership), “go to market”, “market positioning”, “industry strategy”, “policy positions”, “value propositions”, “product marketing”, installments, co-branded/co branded, “virtual cards”, “embedded payments”, checking (as product), “trade & working capital”, FX, ACH, “trust and agency”, “corporate trust”, escrow, “global family office”, “deposits and cash management”, “retail lending organization”, “claims and disputes”, “commerce offerings”, “cardmembers”, “product line(s)”, “acquisition and retention”. Also “Product Owner” used as a BA title (Michigan Farm Bureau pattern: “elicits and documents requirements”).
7. **AML / fraud / risk rows split by framing — needs token pairs.** TECH when framed as systems: “AML Agentic Solutions”, “AML Monitoring” PO, Controls Room “technology ecosystem”, GRC “technology capabilities” (engagement with dev/engineering). BUSINESS when attached to a product line: “Core Cash Fraud Prevention - Payments”, government-market expansion for Commercial Bank Payments. Pair AML/financial-crimes/fraud with (platform|monitoring|solutions|technology|engineering) → tech; with (payments|cash|card|lending|market) → business.
8. **Agentic/AI splits both ways.** “AI Agents Platform … foundational developer platform that engineering” → TECH; “agentic commerce and payments products … partner with engineering” → TECH; but “agentic commerce industry strategy … policy positions, standards” → BUSINESS. Require agentic/AI tokens to co-occur with build/engineering/platform tokens to count as TECH.
9. **Dedupe before adjudication.** Same posting arrives under 3 JPM companyKey variants and across sources with different digest quality (e.g. jpmorgan-chase “Asset Management - Product Owner” empty vs j-p-morgan rich; Citi Commerce ×5; Controls Room ×4; Head of Product Practices ×2). Normalize companyKey variants (j-p-morgan/jpmorgan-chase/jpmorganchase; citi/citigroup; pnc/pnc-financial-services/the-pnc-financial-services-group; synchrony/synchrony-financial) and dedupe on normalized title — 12+ rows here are pure duplicates that each cost a review.
10. **New gray zone — internal-ops “products”.** Payroll digital experience (graded TECH on “digital product vision”), Learning & Skills (UNCLEAR), Employee Knowledge Management (TECH on internal-tools reading), Email Marketing (BUSINESS), PMO/Product Operations (UNCLEAR). Neither financial product nor clearly engineer-built software; consider an explicit internal-ops bucket or default-review with a narrow whitelist (“digital product vision”, “internal tools”).

## count summary

- total rows adjudicated: 159
- TECH: 68 (42.8%)
- BUSINESS: 55 (34.6%)
- UNCLEAR: 36 (22.6%)
- of decided rows (123): 55% TECH / 45% BUSINESS
- UNCLEAR causes (approx): 15 empty-digest generics (careerjet/li) + 6 Google-SERP junk (gj) + 12 company-boilerplate-only (adzuna/hackajob/dice/jooble) + 3 genuinely ambiguous digests (BNY BA/PO hybrid, Capital One PMO org role, M&T “Dash”). ≈33/36 are digest-extraction failures, not true role ambiguity — a re-scrape pass would resolve most.
- company keys: 46 raw (j-p-morgan + jpmorgan-chase + jpmorganchase and pnc/citi variants are the same employers)
