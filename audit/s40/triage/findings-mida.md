# Findings — S40-WAVE-MIDA (slice-mid-a.csv)

Company-level employer-category verdicts for all 184 companies (448 pending PM rows, 2–4 each).
Buckets: TECH, STAFFING, BANK, PAYER, INDUSTRIAL, CONSULTING, HEALTH, GOV, PHYSICAL, UNKNOWN.
Method: company name + sample_titles + jd_digest; no web search.

Conventions and notes (aligned with WAVE-TAILA / WAVE-TAILB / WAVE-BANK where possible):
1. Insurers, asset managers, brokerages, captive finance → BANK (financial institutions).
2. Video-game software publishers (2K) → TECH; media/publishing/entertainment parents (Disney, Hearst) → PHYSICAL.
3. Hardware OEMs (Dell, HPE, HP, Epson, Apptronik, Formlabs) → INDUSTRIAL per this wave's strict "software-core" TECH definition. CONFLICT to reconcile at merge: WAVE-TAILA filed `dell-technologies` as TECH high.
4. Gov-services contractors (ICF, Cathexis, BryceTech, AxioLogic) → CONSULTING per this wave's GOV = "government agencies" definition. CONFLICT to reconcile: WAVE-TAILA filed defense/gov contractors (Lockheed, Maximus...) as GOV. Defense hardware makers (AV, Inc.) → INDUSTRIAL (matches WAVE-TAILB: neros-technologies).
5. Medtech device makers (Arthrex, Intuitive Surgical, Getinge) → HEALTH (matches WAVE-TAILA precedent: agilent-technologies → HEALTH).
6. Staffing/intermediary signals used: firm name (staffing/search/recruiting/talent), "our client" in digest, W-2/C2C/1099 contract with hourly pay range, titles that name the client's product. Scraper/aggregator keys (camwebdir) also filed STAFFING (they are not the employer).
7. UNKNOWN only where the entity is genuinely unidentifiable (embedding-vc, fitmatch, industry-mechanics-9rs-inc) — these are NOT used as seeds.

## All 184 verdicts

| companyKey | company | category | confidence | one-line reason |
|---|---|---|---|---|
| 2k | 2K | TECH | med | video-game software publisher (NBA 2K, BioShock) — games are software products (matches TAILA: 2k-games → TECH) |
| 3m | 3M | INDUSTRIAL | high | diversified manufacturer (interconnect, advanced materials); eCommerce PO is internal tooling |
| 7-eleven | 7-Eleven | PHYSICAL | high | convenience-retail giant; "Group Digital Product Management" is the retailer's digital arm |
| a-vinyl-bar-in-shibuya | a vinyl bar in shibuya | TECH | low | digest self-describes a "music (software) label" shipping music software products; scraped name is misleading |
| abbvie | AbbVie | HEALTH | high | pharma (CRM product owner, content solutions) |
| accenture | Accenture | CONSULTING | high | global consultancy incl. Accenture Federal Services (Veeva, AI TPM client delivery) |
| adecco | Adecco | STAFFING | high | staffing giant — "Adecco is currently assisting a local Customer" = posts on behalf of clients |
| adecco-us-inc | Adecco US, Inc. | STAFFING | high | Adecco US arm, same client-posting pattern |
| agileengine | AgileEngine | CONSULTING | med | outsourced software development services — dedicated client-delivery teams |
| akamai | Akamai | TECH | high | cloud/edge compute and security software |
| allvue | Allvue | TECH | high | investment-management software (PE/credit SaaS) for alternative investments |
| alpaca | Alpaca | TECH | high | trading-API / brokerage-infrastructure fintech platform |
| alphasense | AlphaSense | TECH | high | market-intelligence search SaaS |
| alternative-payments | Alternative Payments | TECH | med | payments-tech provider inferred from name + PM/Head-of-Product titles; thin evidence |
| alteryx | Alteryx | TECH | high | data-analytics software |
| ameriprise | Ameriprise | BANK | med | asset manager (Columbia Threadneedle) — multi-asset/cash investment products |
| ameriprise-financial | Ameriprise Financial | BANK | med | same firm, duplicate key; AUM products plus advisor tech |
| analog-devices | Analog Devices | INDUSTRIAL | high | semiconductor manufacturer (Enterprise AI PM is an internal role) |
| apollo-professional-solutions | Apollo Professional Solutions | STAFFING | med | professional staffing firm posting generic numbered client PO reqs |
| applied-materials | Applied Materials | INDUSTRIAL | high | semiconductor equipment manufacturer |
| apptronik | Apptronik | INDUSTRIAL | med | humanoid-robotics hardware maker (matches TAILA: 1x → INDUSTRIAL); software PM roles but core is robots |
| aramark | Aramark | PHYSICAL | high | food-services and facilities/hospitality company |
| arthrex | Arthrex | HEALTH | med | surgical-device (medtech) manufacturer — healthcare sector, non-payer |
| ascend-learning | Ascend Learning | TECH | high | edtech SaaS group (certification, training and workforce platforms) |
| assetmark | AssetMark | TECH | med | wealth-management technology platform (TAMP) — software platform core |
| athena-health | Athena Health | TECH | high | cloud EHR / practice-management SaaS for providers |
| atrium | Atrium | TECH | med | "AIR" incubator / venture studio building software products |
| autonation | AutoNation | PHYSICAL | med | auto-dealership retail group |
| autozone | AutoZone | PHYSICAL | high | auto-parts retail; "Product Owner Digital - B2c Search" is e-commerce arm |
| av-inc | AV, Inc. | INDUSTRIAL | high | defense tech (C-UAS / Layered Defense hardware fielded by US and allied forces) |
| avis-budget-group | Avis Budget Group | PHYSICAL | med | car-rental/travel services; Web and AI PMs are the digital arm |
| axiologic-solutions | AxioLogic Solutions | CONSULTING | med | contractor delivering PMs to the NGA AI/ML program (gov-services consultancy) |
| axon | Axon | TECH | med | public-safety tech — software and services (Evidence.com SaaS) now the largest revenue line, though TASER/sensor hardware remains |
| babylist | Babylist | TECH | high | baby-registry e-commerce and content platform |
| bain-company | Bain & Company | CONSULTING | high | strategy consultancy (TSG product and data-platform roles are internal/client tech) |
| banfield-pet-hospital | Banfield Pet Hospital | HEALTH | high | veterinary hospital chain (Mars Petcare) |
| bank-of-america | Bank of America | BANK | high | money-center bank (payments, Document AI POs are internal tech) |
| barclays | Barclays | BANK | high | global bank (bank_review flag; hackajob posting wrapper) |
| bcforward | BCforward | STAFFING | med | IT consulting/staffing firm posting a 12-month W-2 contract (Microsoft 365) on behalf of a client |
| best-buy | Best Buy | PHYSICAL | high | electronics retail (Connected TV / subscriptions PMs are retail-media arm) |
| bold | BOLD Limited | TECH | high | career/job-seeker SaaS (subscription growth, search and match, job ingestion products) |
| bosch | Bosch | INDUSTRIAL | high | engineering conglomerate (auto parts, appliances, power tools) |
| braze | Braze | TECH | high | customer-engagement / marketing SaaS |
| brex | Brex | TECH | high | spend-management and corporate-card fintech software |
| bridgenext | Bridgenext | CONSULTING | med | digital-transformation / IT services consultancy (technical PO client roles) |
| bristol-myers-squibb | Bristol-Myers Squibb | HEALTH | high | pharma |
| broadridge | Broadridge | TECH | high | fintech software and processing platforms (custom policy engine, private-credit products) |
| brycetech | BryceTech | CONSULTING | med | aerospace/biosecurity/defense analytics and engineering services firm |
| builders-at-gigs | Builders at Gigs | TECH | high | Gigs — connectivity-as-a-service platform ("operating system for mobile services") |
| caesars-entertainment | Caesars Entertainment | PHYSICAL | med | casino/hospitality operator; "Senior PM, Poker" sits in its Caesars Digital online arm |
| cambia-health-solutions | Cambia Health Solutions | PAYER | high | health plan (Regence) — actuarial/pharmacy/care-management products |
| camwebdir | CamWebDir | STAFFING | low | web-directory scraper reposting a security vendor's jobs (Cortex Exposure Management, User Identity); not the employer |
| canary-technologies | Canary Technologies | TECH | high | hotel and guest-management SaaS ("agentic AI platform for hotel and guest management") |
| capgemini | Capgemini | CONSULTING | high | global IT consultancy |
| cathexis | CATHEXIS | CONSULTING | med | gov-services contractor (clearance-required "Product Owner req-###" postings) |
| cayuse-holdings-llc | Cayuse Holdings, LLC | STAFFING | med | intermediary posting a C2C/1099 12-month contract for client Regrello ("AI Product Owner / PM") |
| cengage-group | Cengage Group | TECH | med | digital courseware / edtech subscriptions (publishing roots) |
| centerwell | CenterWell | PAYER | high | Humana's pharmacy / senior primary-care arm (payer parent) |
| central-bank | Central Bank | BANK | high | regional bank (digital banking, payments products) |
| charles-river-laboratories | Charles River Laboratories | HEALTH | high | CRO — drug discovery, development and manufacturing services |
| cinch-home-services | Cinch Home Services | BANK | low | home-warranty / service-contract (insurance-adjacent) products; bucket uncertain |
| citi | Citi | BANK | high | global bank (Citi Commerce cardmember-merchant products) |
| citigroup | Citigroup | BANK | high | global bank — duplicate key of citi |
| city-of-new-york | City of New York | GOV | high | municipal government agency postings |
| clarivate | Clarivate | TECH | med | data/analytics/intelligence subscriptions (Web of Science, IP data) |
| clean-harbors | Clean Harbors | INDUSTRIAL | high | environmental/industrial services company (internal MIS/mobile POs) |
| clera | Clera | TECH | med | fintech software startup (banking + SMB platform product lines) |
| clindcast | ClinDCast | CONSULTING | med | healthcare-IT consulting (ServiceNow PO / TPM client roles) |
| cogitativo | Cogitativo | TECH | high | Berkeley healthcare-AI and data-science platform (clinical vision platform) |
| cognizant | Cognizant | CONSULTING | high | IT services major (healthcare consulting POs) |
| cohesity | Cohesity | TECH | high | data-security and backup SaaS |
| communitycare | CommunityCare | PAYER | high | Tulsa health plan ("scaling product management across core health plan value streams") |
| compsych | ComPsych Corporation | HEALTH | low | organizational mental-health/EAP and absence-management services — provider-ish, bucket ambiguous |
| confisa-international-group | Confisa International Group | STAFFING | med | recruiter posting a Grid Solutions (energy-tech) role — "Our client is world's best engineering and tech" |
| confiz | Confiz | CONSULTING | med | software services firm — "collaborate with clients to understand their needs" (client-delivery PMs) |
| consilio | Consilio | CONSULTING | med | legal e-discovery and managed services (Aurora platform) |
| consortia | Consortia | STAFFING | high | tech-recruitment agency placing an adtech client's PM roles |
| constellation-brands | Constellation Brands | PHYSICAL | high | beverage-alcohol (beer/wine) consumer goods |
| construction-specialties | Construction Specialties | INDUSTRIAL | high | building-products manufacturer (Acrovyn door systems) |
| costar-group | CoStar Group | TECH | high | CRE information/analytics and marketplace platforms (CoStar, Apartments.com, Matterport) |
| crc-group | CRC Group | BANK | med | non-standard auto insurance product management (underwriter/MGA) |
| cricut | Cricut | PHYSICAL | med | consumer cutting machines (hardware) plus companion design software |
| crum-forster | Crum & Forster | BANK | high | specialty insurer and reinsurer |
| crum-forster-insurance | Crum & Forster Insurance | BANK | high | same insurer — duplicate key |
| cvs-health | CVS Health | PAYER | high | pharmacy benefits + health insurer (payer_review flag) |
| cybercoders | CyberCoders | STAFFING | high | recruiting firm posting client product roles ("Director of Product - Hybrid - Fintech - B2B") |
| cyberobotix | Cyberobotix | STAFFING | low | contract-style TPO posting for a retail/e-commerce client; the entity itself is opaque |
| cynet-systems | Cynet Systems | STAFFING | med | IT staffing/services firm — hourly-rate postings (UKG WFM, AI platform) for clients |
| deepmind | DeepMind | TECH | high | Google DeepMind — AI research and products (Gemini) |
| delinea | Delinea | TECH | high | privileged-access management security software |
| dell | Dell | INDUSTRIAL | med | PC/server hardware OEM — not software-core per strict rule (see exceptions; TAILA filed dell-technologies TECH) |
| disney-interactive | Disney Interactive | PHYSICAL | med | Disney media conglomerate's digital arm (ESPN/Entertainment Product & Technology) |
| diverse-lynx | Diverse Lynx | STAFFING | high | IT staffing firm (payments PO, workforce-management PM client roles) |
| dover-corporation | Dover Corporation | INDUSTRIAL | high | industrial products conglomerate |
| dun-bradstreet | Dun & Bradstreet | TECH | high | commercial credit data and analytics — data is the product |
| ebsco | EBSCO | TECH | med | research-database / information-services subscriptions |
| ecolab | Ecolab | INDUSTRIAL | high | water, hygiene and infection-prevention services (internal ServiceNow POs) |
| edward-jones | Edward Jones | BANK | high | retail brokerage / financial advisory |
| elsevier | Elsevier | TECH | low | digitized scientific publisher with data platforms (Scopus, Digital Commons, analytics) — borderline |
| embedding-vc | Embedding VC | UNKNOWN | low | VC entity posting via Wellfound — roles likely for portfolio startups; actual employer unclear |
| ensemble-health-partners | Ensemble Health Partners | HEALTH | med | tech-enabled revenue-cycle-management services for health systems (provider side) |
| entegris | Entegris | INDUSTRIAL | high | semiconductor materials and equipment |
| epson | Epson | INDUSTRIAL | med | printer/imaging hardware manufacturer (subscription programs attach to hardware) |
| etsy | Etsy | TECH | high | e-commerce marketplace platform |
| experian | Experian | TECH | high | "global data and technology company" — credit data and analytics (matches TAILA: equifax TECH) |
| f5 | F5 | TECH | high | application delivery and security software |
| fastly | Fastly | TECH | high | edge-cloud platform |
| fictiv | Fictiv | TECH | med | digital-manufacturing platform (software marketplace core) |
| fidelity-investments-careers | Fidelity Investments Careers | BANK | high | brokerage / asset management |
| fieldguide | Fieldguide | TECH | high | audit and risk-advisory automation SaaS |
| fifth-third-bank | Fifth Third Bank | BANK | high | regional bank (AML monitoring, enterprise-domains POs) |
| first-american | First American | BANK | med | title insurance and settlement services |
| fitch-group | Fitch Group | BANK | med | credit-ratings agency plus financial data (Fitch Solutions) |
| fitmatch | FitMatch | UNKNOWN | low | unidentifiable fitness/health venture; no sector evidence |
| flex | Flex | TECH | low | likely the Flex rent-payment fintech (PO Growth / Payments and Infrastructure titles); collides with Flex the EMS manufacturer |
| flexport | Flexport | TECH | med | digital freight-forwarding platform (logistics software core) |
| foreflight | ForeFlight | TECH | high | aviation flight-planning SaaS (Boeing-owned but a pure software product) |
| formlabs | Formlabs | INDUSTRIAL | med | 3D-printer hardware manufacturer (has a software product division) |
| fortive | Fortive | INDUSTRIAL | high | industrial-tech conglomerate (Fluke, Tektronix) |
| gables-search-group | Gables Search Group | STAFFING | high | named search firm placing FPGA/RF/DSP and advanced-technology PMs |
| geico | GEICO | BANK | high | auto insurer (large digital org, but insurance core) |
| gen-digital | Gen Digital | TECH | high | consumer cyber-safety software (Norton, Avast, LifeLock, MoneyLion) |
| general-motors-financial | General Motors Financial | BANK | high | captive auto-finance lender |
| generis-tek-inc | Generis Tek Inc | STAFFING | high | staffing/IT-services firm — contract PO roles with recruiter contact in digest |
| georgia-pacific | Georgia-Pacific | INDUSTRIAL | high | pulp/paper manufacturer (internal MES and persona-app POs) |
| getinge | Getinge | HEALTH | med | medtech manufacturer (sterilization, cardiac surgery; ACT digital solutions) |
| ghx | GHX | TECH | high | healthcare supply-chain SaaS network |
| glocomms | Glocomms | STAFFING | high | tech-recruitment agency — "About Our Client: a market-leading technology organization" |
| golden1-credit-union | Golden1 Credit Union | BANK | high | credit union (deposit/payments products) |
| graco | Graco | INDUSTRIAL | high | fluid-handling equipment manufacturer ("we pump peanut butter into your jar") |
| gusto | Gusto | TECH | high | payroll, benefits and HR SaaS |
| h-r-block | H&R Block | BANK | med | consumer tax-prep services plus DIY software (bank_review flag; TAILB bank wave graded BlockWorks/Lumaris rows TECH) |
| harbourvest-partners | HarbourVest Partners | BANK | med | PE/secondaries investment firm — "product capabilities technology" is internal tech |
| hard-rock-international | Hard Rock International | PHYSICAL | med | casino/hospitality brand; digest describes its Hard Rock Digital online-sportsbook arm |
| hays | Hays | STAFFING | high | recruitment giant — hourly contract Lead PM posting |
| hca-healthcare | HCA Healthcare | HEALTH | high | hospital operator |
| hd-supply | HD Supply | INDUSTRIAL | low | MRO / facilities-supplies distributor (B2B physical goods) |
| healerz | healerz | TECH | med | early-stage healthcare-AI clinical decision-tools startup |
| hearst | Hearst | PHYSICAL | high | media and publishing conglomerate |
| heidi | Heidi | TECH | med | AI medical-scribe software startup (product-marketing roles) |
| hewlett-packard-enterprise | Hewlett Packard Enterprise | INDUSTRIAL | med | server/storage/hybrid-cloud hardware OEM — not software-core per strict rule |
| highlevel | HighLevel | TECH | high | white-label CRM/marketing SaaS for agencies and SMBs |
| hilton | Hilton | PHYSICAL | high | hospitality (payments and mobile digital arms) |
| hinge-health | Hinge Health | HEALTH | med | digital MSK care-delivery program (app plus clinicians) — tech-enabled care, not pure software |
| holman | Holman | PHYSICAL | med | family-owned automotive services and retail group |
| hp | HP | INDUSTRIAL | med | PC/printer hardware OEM (docks/displays; HPS software roles are divisions) |
| hug | HUG | STAFFING | med | recruiter-style ad — "Technical PM, AI Native Fintech, up to $250K + Equity" for a client |
| humac-inc | HUMAC INC. | STAFFING | med | contract intermediary — "Independent Only" telecom PM contract roles |
| hungerrush | HungerRush | TECH | high | restaurant POS and digital-ordering SaaS |
| huntington-national-bank | Huntington National Bank | BANK | high | regional bank (embedded payments, installments; bank_review flag) |
| husqvarna-group | Husqvarna Group | INDUSTRIAL | med | outdoor power equipment (forest and garden) manufacturer |
| hyundai-capital-america | Hyundai Capital America | BANK | high | captive auto-finance company (bank_review flag) |
| iboss | iBoss | TECH | high | zero-trust / SASE network security software |
| icf-international | ICF International, Inc. | CONSULTING | high | government and professional consulting (Digital Modernization division) |
| imprivata | Imprivata | TECH | high | healthcare identity and access security software |
| independence-pet-group | Independence Pet Group | BANK | med | pet-insurance group (insurance core; "pet insurance tech" arm) |
| industry-mechanics-9rs-inc | Industry mechanics / 9rs inc | UNKNOWN | low | unidentifiable entity; no usable evidence |
| info-dinamica-inc | Info Dinamica Inc | STAFFING | med | contract intermediary — "Only W2" posting pattern |
| infosys | Infosys | CONSULTING | high | IT services major (domain-consultant roles) |
| inkitt | Inkitt | TECH | med | consumer fiction app/platform (serialized storytelling, "Disney of the 21st century") |
| inovalon | Inovalon | TECH | high | healthcare data and analytics platform |
| intapp | Intapp | TECH | high | vertical SaaS for legal and professional services |
| integrichain | IntegriChain | TECH | high | life-sciences market-access data and applications |
| internet-brands | Internet Brands | TECH | med | digital media and vertical internet/SaaS properties |
| intersources | InterSources | CONSULTING | med | software services firm — client-delivery PM/PO roles |
| intuitive-surgical | Intuitive Surgical | HEALTH | med | robotic surgical systems medtech (downstream software, Ion instruments) |
| iqvia | IQVIA | HEALTH | med | CRO plus healthcare data (IQVIA Digital media products) — pharma-services core |
| jack-henry-associates | Jack Henry & Associates | TECH | high | core-banking / credit-union software vendor — fintech SaaS, not a bank |
| jerry-ai | Jerry.ai | TECH | high | AI car-insurance shopping app (insurtech consumer software) |
| jobsrus | JobsRUs | STAFFING | high | staffing agency (data privacy/governance PO client roles) |
| joveo-inc | Joveo Inc | TECH | high | programmatic job-advertising SaaS |
| juno-search-partners | Juno Search Partners | STAFFING | high | recruiting firm placing HIMS Group PM roles |
| justworks | Justworks | TECH | high | payroll/benefits/HR platform SaaS |
| kds-strategic-search-group | KDS Strategic Search Group | STAFFING | high | executive search firm (Director Product Strategy placements) |
| keenfinity | Keenfinity | INDUSTRIAL | low | digest describes Electro-Voice Dynacord pro-audio hardware; relationship of "Keenfinity" entity unclear |
| keybank | KeyBank | BANK | high | regional bank |
| klein-tools | Klein Tools | INDUSTRIAL | high | hand-tools manufacturer |
| kone | Kone | INDUSTRIAL | high | elevator/escalator manufacturer |
| kpmg-us | KPMG US | CONSULTING | high | Big-4 consultancy (Claude Enterprise product management) |
| kunai | Kunai | CONSULTING | med | fintech product-engineering consultancy for banks, credit and payments networks |
| kyndryl | Kyndryl | CONSULTING | med | IT infrastructure / managed services (IBM spinoff) |
| labcorp | Labcorp | HEALTH | high | clinical laboratory services |
| ladders | Ladders | TECH | med | job-search platform (software company); note: this digest shows a "for our client" posting pattern |
| lancesoft | LanceSoft | STAFFING | high | IT staffing firm |

## TECH seed list

2k, a-vinyl-bar-in-shibuya, akamai, allvue, alpaca, alphasense, alternative-payments, alteryx, ascend-learning, assetmark, athena-health, atrium, axon, babylist, bold, braze, brex, broadridge, builders-at-gigs, canary-technologies, cengage-group, clarivate, clera, cogitativo, cohesity, costar-group, deepmind, delinea, dun-bradstreet, ebsco, elsevier, etsy, experian, f5, fastly, fictiv, fieldguide, flex, flexport, foreflight, gen-digital, ghx, gusto, healerz, heidi, highlevel, hungerrush, iboss, imprivata, inkitt, inovalon, intapp, integrichain, internet-brands, jack-henry-associates, jerry-ai, joveo-inc, justworks, ladders

## STAFFING list

adecco, adecco-us-inc, apollo-professional-solutions, bcforward, camwebdir, cayuse-holdings-llc, confisa-international-group, consortia, cybercoders, cyberobotix, cynet-systems, diverse-lynx, gables-search-group, generis-tek-inc, glocomms, hays, hug, humac-inc, info-dinamica-inc, jobsrus, juno-search-partners, kds-strategic-search-group, lancesoft

## BANK list

ameriprise, ameriprise-financial, bank-of-america, barclays, central-bank, cinch-home-services, citi, citigroup, crc-group, crum-forster, crum-forster-insurance, edward-jones, fidelity-investments-careers, fifth-third-bank, first-american, fitch-group, geico, general-motors-financial, golden1-credit-union, h-r-block, harbourvest-partners, huntington-national-bank, hyundai-capital-america, independence-pet-group, keybank

## PAYER list

cambia-health-solutions, centerwell, communitycare, cvs-health

## division-worthy exceptions

Title/digest patterns that should override the company-level category at ROW grading time:

1. **Client product named in title at staffing/intermediary firms** — reassign the row to the client's sector, not the poster's: "Senior Technical PM – Microsoft 365" (bcforward → Microsoft, TECH); "AI Product Owner / PM – Regrello" (cayuse-holdings); "UKG WFM Product Manager" (cynet-systems); "Oracle CPQ Product Owner" (glocomms); "Technical PM, AI Native Fintech, $250K" (hug); "HIMS Group Product Manager" (juno-search-partners → health-IT client); "FPGA, RF and DSP PM" (gables-search-group → defense/semis client).
2. **"our client" / "for our client" / "assisting a local Customer" in jd_digest** — treat the row as client-side work (confisa, glocomms, consortia, ladders, adecco/adecco-us-inc). The W-2/C2C/1099 + hourly "Pay Range" pattern (bcforward, cynet, hays, cayuse, humac, info-dinamica) means the same.
3. **Security-clearance and "req-###" titles at consultancies** (axiologic "with Security Clearance", brycetech, cathexis "Product Owner (req-295)") — gov-program delivery; note WAVE-TAILA files such contractors as GOV while this wave files them CONSULTING (reconcile at merge).
4. **Bank/payer internal software lines stay company-BANK/PAYER but rows can be TECH** (per WAVE-BANK row adjudication): "Salesforce Product Manager Sr" (huntington), "Informatics", "Fraud & Abuse" analytics (cvs-health), "BlockWorks Online" / "SMB Accounting" (h-r-block software lines), "Agile Product Owner – Document AI", "GRC/MarTech capabilities". WAVE-BANK overrides already recorded: humana tech-first, citi business-first, h-r-block tech-first, lpl-financial tech-first.
5. **Online-gaming/digital arms of entertainment parents** — company PHYSICAL, but the rows are genuine software/gaming products and TAILA graded pure online-gaming companies (DraftKings) TECH: "Senior PM, Poker" (caesars-entertainment), "Product Manager / Game Producer – Casino Games" (hard-rock-international), all disney-interactive rows.
6. **Software PM titles at hardware-OEM INDUSTRIAL companies** — company verdict stays INDUSTRIAL per "software-core" rule, but these rows are software product roles and may deserve division-level grading: dell "Senior PM – AI Engineering" / "AI Development & Agent Ops", hewlett-packard-enterprise "TPM – Kubernetes & Containers", hp "Software Product Manager – HP Solutions", epson "Group PM – Subscription Programs", apptronik "Director of Product Management, Software", formlabs "Head of Software Product Management". Cross-wave conflict: TAILA seeded dell-technologies as TECH.
7. **Medtech device software lines** — company HEALTH, rows are device/digital-solution PMs, not classic software PMs: intuitive-surgical "Downstream Software", getinge "ACT Digital Solutions", arthrex digital-marketing PMs.
8. **Information/data services mapped TECH** — experian, dun-bradstreet, clarivate, ebsco, elsevier. Boundary case to watch: fitch-group kept BANK (financial-instrument data) per TAILA's msci → BANK; if the grader treats credit/data bureaus as financial, experian/dun-bradstreet flip to BANK.

## summary

Per-category company counts (all 184 companies; 448 pending rows):

- TECH: 59
- STAFFING: 23
- BANK: 25
- PAYER: 4
- INDUSTRIAL: 24
- CONSULTING: 18
- HEALTH: 13
- GOV: 1
- PHYSICAL: 14
- UNKNOWN: 3
- total: 184

Confidence mix: high 109, med 63, low 12 (low-confidence and UNKNOWN rows should not be used as seeds without review).

Pending-row coverage (of 448 rows, by company verdict): TECH 139 (31%), STAFFING/intermediaries 53 (12%) — these rows should mostly be re-attributed to the staffing firm's client, BANK+PAYER 77 (17%), INDUSTRIAL 58, CONSULTING 45, HEALTH 32, PHYSICAL 36, GOV 2, UNKNOWN 6 (1%) — rows stay pending: embedding-vc, fitmatch, industry-mechanics-9rs-inc.

Merge hygiene:

- Duplicate companyKeys for the same employer — normalize before seeding: ameriprise ≈ ameriprise-financial; crum-forster ≈ crum-forster-insurance; citi ≈ citigroup; adecco ≈ adecco-us-inc.
- Cross-wave conflicts to reconcile: dell/hp/hpe INDUSTRIAL here vs dell-technologies TECH in TAILA; gov contractors CONSULTING here vs GOV in TAILA; defense hardware INDUSTRIAL here (matches TAILB).
- Scraper/aggregator keys that are not real employers: camwebdir (reposts a security vendor's Cortex jobs), and "a vinyl bar in shibuya" (scraped name; digest reveals a music-software studio) — kept out of TECH seeds only where evidence is low (the latter stayed TECH low on digest evidence).
- Digest quality: many `gj`-source rows carry Google-SERP chrome instead of a real digest; jd_frac is 0 for ~45% of companies — company-level verdicts here lean on brand knowledge, which is why confidence is `low` wherever the entity is not identifiable.
