# findings-tailb — S40-WAVE-TAILB (slice-tail-2, companies N-Z)

Task: classify 543 tail companies (exactly 1 pending PM row each) into employer-category buckets.
Method: company name + sample titles + jd_digest; no web search. Insurers mapped to BANK (financial institution);
marketplaces/software-first platforms -> TECH; consumer-electronics device brands -> PHYSICAL; edtech/healthtech
software -> TECH; tech-enabled care/RCM services -> HEALTH. Unsure -> UNKNOWN (honest misses over false seeds).

| companyKey | category | confidence | reason |
|---|---|---|---|
| napa-home-garden | PHYSICAL | high | Home & garden decor consumer goods brand |
| nash | TECH | med | Delivery/logistics orchestration software platform for commerce brands |
| nasscomm-inc | STAFFING | med | IT services posting for 'large wealth management client' |
| national-vision-inc | PHYSICAL | high | Large eyewear/eyecare retailer |
| nationsbenefits | PAYER | med | Supplemental benefits/engagement vendor to managed care plans |
| navistar | INDUSTRIAL | high | Truck manufacturer |
| nccer | INDUSTRIAL | low | Construction industry training/credentialing foundation (training products) |
| nebius | TECH | high | AI cloud infrastructure provider |
| neighbor | TECH | med | Self-storage marketplace platform (Neighbor.com) |
| neogov | TECH | high | Public sector HR SaaS |
| neros-technologies | INDUSTRIAL | med | Defense-tech maker of autonomous FPV drones |
| netline-technologies-llc | STAFFING | med | 'This requirement' contract-style posting for AI PM |
| new-york-life | BANK | med | Life insurer (financial institution) |
| nexhealth | TECH | high | Healthcare SaaS (patient experience platform) |
| nexstar | PHYSICAL | high | Broadcast TV station group (media) |
| next-level-business-services-inc | STAFFING | high | IT staffing firm (name + generic PO posting) |
| nextdeavor | STAFFING | high | Staffing/talent solutions firm (Insight Global arm) |
| nextera-energy-inc | INDUSTRIAL | high | Electric utility/renewables |
| nextera-energy-resources | INDUSTRIAL | high | Renewable energy utility arm |
| nextpath-workforce-solutions | STAFFING | high | Workforce/staffing agency |
| nice-systems | TECH | high | Enterprise software (NICE Actimize/CX) |
| nicely-co | UNKNOWN | low | opaque |
| nicolet-national-bank | BANK | high | Bank |
| nielsen | TECH | med | Data & analytics company (media measurement data products) |
| nimble-robotics | INDUSTRIAL | med | AI robotics/fulfillment hardware company |
| nisum | CONSULTING | high | Digital/IT consulting firm |
| niural-inc | TECH | high | Payroll/PEO fintech software platform |
| njstateofficeofinnovation | GOV | high | NJ state government office |
| noblesoft-technologies | STAFFING | high | 'W2 Contract only' staffing posting |
| nocd | TECH | med | Digital health app platform for OCD therapy |
| noma-security | TECH | high | AI security & governance platform |
| norfolk-southern | INDUSTRIAL | high | Class I railroad |
| normal-computing-corporation | TECH | high | AI/probabilistic computing startup |
| northbeam-llc | TECH | med | Marketing attribution/analytics SaaS |
| northwestern-medicine | HEALTH | high | Academic health system |
| northwestern-memorial-hospital | HEALTH | high | Hospital (duplicate of Northwestern Medicine) |
| notion | TECH | high | Productivity/collaboration SaaS |
| nova-credit | TECH | high | Credit-data fintech API platform |
| novartis | HEALTH | high | Pharma |
| novelis | INDUSTRIAL | high | Aluminum rolling manufacturer |
| novo-nordisk | HEALTH | high | Pharma |
| novo-nordisk-inc | HEALTH | high | Pharma (US arm) |
| novolex | INDUSTRIAL | high | Packaging manufacturer |
| novonesis | INDUSTRIAL | med | Industrial biosolutions/enzymes producer |
| novozymes | INDUSTRIAL | med | Industrial enzymes producer |
| nox-metals | INDUSTRIAL | high | Metals manufacturing (Detroit) |
| nrg | INDUSTRIAL | high | Retail energy/utility |
| nthrive | HEALTH | low | Healthcare revenue-cycle vendor (services+software) |
| nucleus-security | TECH | high | Vulnerability management SaaS |
| nucor | INDUSTRIAL | high | Steel manufacturer |
| nxp-semiconductors | INDUSTRIAL | high | Semiconductor maker |
| nyp-holdings-inc | PHYSICAL | high | New York Post publisher (media) |
| nyu-langone-health | HEALTH | high | Academic health system |
| o-reilly-auto-parts | PHYSICAL | high | Auto parts retail chain |
| oge-energy-corp | INDUSTRIAL | high | Electric utility |
| oligo-security | TECH | high | Runtime application security startup |
| ollie-s-bargain-outlet | PHYSICAL | high | Discount retail chain |
| olympus | HEALTH | med | Medical/surgical device maker |
| omada-health | TECH | med | Digital chronic-care health platform |
| omnivision | INDUSTRIAL | high | Image-sensor semiconductor maker |
| omron | INDUSTRIAL | high | Industrial automation/electronics maker |
| omron-automation | INDUSTRIAL | high | Industrial automation (robotics) |
| on-location-inc | PHYSICAL | med | Premium hospitality/experiences provider (events) |
| onto-innovation | INDUSTRIAL | high | Semiconductor metrology equipment |
| ooak-data | TECH | high | Turns company data into AI training data |
| openart-ai | TECH | high | GenAI creative platform |
| oportun | BANK | med | Consumer personal-loan lender (not software-first) |
| optionmetrics | TECH | med | Options market data & analytics products |
| optiveum | UNKNOWN | low | opaque |
| orasync-technologies-inc | STAFFING | low | Generic IT-services PO posting (staffing style) |
| origami-risk | TECH | high | Insurance risk-management SaaS |
| orkes | TECH | high | Workflow orchestration platform (Conductor) |
| ornn-com | TECH | high | Financial infrastructure for AI compute |
| osmo | TECH | med | AI olfaction / computational scent company |
| otr-solutions | BANK | med | Freight factoring/payments financial services |
| otsi | STAFFING | med | IT staffing/consulting firm |
| oura | TECH | low | Health wearable ring + data platform (device-led, commonly tech) |
| outfront-media | PHYSICAL | med | Out-of-home billboard advertising/media company |
| outreach | TECH | high | Sales engagement SaaS |
| owens-corning | INDUSTRIAL | high | Building materials manufacturer |
| ox-group-global | INDUSTRIAL | high | Professional hand-tools physical products maker |
| pacbio | HEALTH | med | Genomic sequencing instruments & data products |
| paessler-gmbh | TECH | high | Network monitoring software (PRTG) |
| pagerduty | TECH | high | Incident management SaaS |
| palni-inc | STAFFING | med | Posting for health-insurance client (Director Data PO) |
| panasonic | INDUSTRIAL | med | Diversified electronics/industrial conglomerate |
| parsons | GOV | med | Defense/infrastructure government contractor |
| partner-co | UNKNOWN | low | opaque |
| patterson-uti | INDUSTRIAL | high | Oil & gas drilling services |
| pax8 | TECH | high | Cloud/AI marketplace platform for SMBs |
| paxafe | TECH | high | Supply-chain visibility SaaS |
| peach-pilot | UNKNOWN | low | opaque (startup serving insurance agents) |
| peak6-investments-llc | BANK | high | Proprietary trading/investment firm |
| peaklnk-technologies-inc | STAFFING | med | Staffing-style PM posting (ecommerce catalog) |
| peerspace | TECH | med | Venue-rental marketplace platform |
| pegasys-information-technologies | STAFFING | med | IT vendor posting for Chase marketing platform team |
| pendo | TECH | high | Product analytics SaaS |
| penn-foster-group | UNKNOWN | med | opaque (online education provider; PM over program portfolio, not software) |
| peoplejoy | UNKNOWN | low | opaque |
| permitflow | TECH | high | AI permitting software for construction |
| perry-weather | TECH | med | Weather-safety monitoring platform |
| petco | PHYSICAL | high | Pet retail chain |
| pharos-systems-international-inc | TECH | med | Print/identity management software |
| philips | HEALTH | med | Healthcare technology/devices company |
| pico | TECH | low | Markets technology/infrastructure provider |
| pilot | TECH | med | Fintech bookkeeping/tax platform |
| pinnacle-search | STAFFING | high | Retained search: 'retained by a growing manufacturer of engineered products' |
| pitney-bowes | INDUSTRIAL | med | Shipping/mailing logistics & commerce services |
| plaud | PHYSICAL | med | Consumer AI hardware device (PLAUD recorder) |
| playstation | TECH | med | Gaming platform (subscriptions/software) |
| plymouth-rock-assurance | BANK | med | P&C insurer (financial institution) |
| pnc | BANK | high | Bank |
| pods-enterprises-llc | INDUSTRIAL | med | Moving/storage container logistics services |
| points-north | UNKNOWN | low | opaque |
| polymarket | TECH | med | Prediction-market online platform |
| populus-health-technologies | TECH | low | Virtual-care media/analytics healthtech |
| positron | TECH | low | AI inference compute startup (hardware+software) |
| posthog | TECH | high | Product analytics SaaS |
| power-factors | TECH | high | Renewable energy asset software |
| power-home-remodeling | PHYSICAL | low | Residential remodeling services company |
| powerschool-group-llc | TECH | high | Education software (SIS) |
| ppg-industries | INDUSTRIAL | high | Coatings manufacturer |
| prava-therapy | TECH | high | AI practice-management software for therapists |
| precision-econtrol | CONSULTING | low | Ecommerce channel-control solutions/services for brands |
| prefect | TECH | high | Data workflow orchestration software |
| preferred-hotels-resorts | PHYSICAL | high | Hotel brand/hospitality |
| premier-bankcard-llc | BANK | high | Credit card issuer |
| prenuvo | HEALTH | high | Whole-body MRI screening clinics |
| prescryptive-health-inc | TECH | med | Direct-to-patient pharmacy platform |
| pricewaterhousecoopers-llp | CONSULTING | high | Big-4 consultancy |
| primeorbit | UNKNOWN | low | opaque |
| pro-vision-solutions | INDUSTRIAL | low | MI vehicle-video/surveillance hardware maker (likely) |
| procore-cpa | UNKNOWN | low | opaque (construction software vs CPA firm ambiguity) |
| prodriven-global-brands | UNKNOWN | low | opaque (consumer/powersports brands) |
| product-pulse | TECH | med | B2B software bridging legacy ERPs (AP automation) |
| production-resource-group | PHYSICAL | high | Entertainment/event production services & equipment |
| proof | UNKNOWN | low | opaque |
| propharma-group | CONSULTING | high | Life-sciences regulatory consulting |
| prophet | CONSULTING | high | Strategy/brand consultancy (AI Foundry team) |
| pros | TECH | high | Pricing/CPQ SaaS |
| prosum | CONSULTING | med | IT services provider |
| protingent-inc | STAFFING | high | 'Protingent Staffing' contract posting |
| prysmian | INDUSTRIAL | high | Energy/telecom cable manufacturer |
| pseg | INDUSTRIAL | high | Utility |
| psomagen-inc | HEALTH | med | Genomics clinical laboratory services |
| publicis-media | CONSULTING | med | Agency/consulting (Publicis Sapient delivery PM) |
| pubmatic | TECH | high | Adtech platform |
| q1-technologies-inc | UNKNOWN | low | opaque |
| qad | TECH | high | Manufacturing ERP software |
| quadient | TECH | med | CXM/mail software + SaaS |
| qualio | TECH | high | Life-sciences QMS SaaS |
| quanata | TECH | low | Insurtech risk-analytics startup |
| quanex | INDUSTRIAL | high | Building products components manufacturer |
| quantum-technologies-llc | STAFFING | high | W2 contract posting, 'Client: To Be Discussed Later' |
| quilt-health | TECH | low | Health data/analytics for rare disease |
| quo | UNKNOWN | low | opaque |
| quora | TECH | high | Q&A internet platform |
| quorum-software | TECH | high | Energy software |
| r1-rcm | HEALTH | med | Healthcare revenue-cycle tech+services for hospitals |
| radical-ai-inc | TECH | med | AI startup (conversational AI agents) |
| ralph-lauren | PHYSICAL | high | Apparel brand |
| ramsey-solutions | PHYSICAL | med | Personal-finance media/education company |
| raycon-inc | PHYSICAL | high | Consumer electronics brand (earbuds); Director of Hardware |
| razr-marketing-inc | CONSULTING | low | Marketing/data agency |
| rbglobal | TECH | low | Auction marketplace platform (Ritchie Bros/IAA) |
| rcm-health-care-services | STAFFING | med | Healthcare staffing/services agency |
| realpage-inc | TECH | high | Property management SaaS |
| recidiviz | TECH | med | Criminal-justice data platform (nonprofit tech) |
| recoursehealth-com | TECH | med | AI platform for healthcare federal arbitration (IDR) |
| recurly | TECH | high | Subscription billing SaaS |
| reddit | TECH | high | Internet platform |
| reddit-inc | TECH | high | Internet platform |
| redis | TECH | high | Database software |
| redo | TECH | high | Ecommerce returns/AI platform |
| reflex-media-inc | TECH | med | Operates Seeking.com online platform |
| regal-voice | TECH | high | AI contact-center platform |
| regard | TECH | med | Clinical AI (EHR integration) software |
| regeneron-pharmaceutical | HEALTH | high | Biotech/pharma |
| rei | PHYSICAL | high | Outdoor retail co-op |
| relanto-inc | CONSULTING | med | IT/digital consulting firm |
| remote-worker-ltd | STAFFING | low | Remote job board (posts on behalf of employers) |
| renesas-electronics | INDUSTRIAL | high | Semiconductor maker |
| resound | HEALTH | med | Hearing-aid medical devices (GN) |
| resupply | HEALTH | low | Medical supplies refill/delivery startup |
| resurety | TECH | med | Renewable-energy data/analytics |
| retail-solutions-unlimited | INDUSTRIAL | med | Heavy-duty truck filtration products distributor |
| revel | TECH | med | Software for aerospace/robotics/energy systems |
| rhythm-energy | INDUSTRIAL | med | Retail electricity provider (renewables) |
| richardson | CONSULTING | low | Sales training/performance firm (likely) |
| rightway-healthcare | TECH | med | Healthcare navigation/PBM platform |
| riskmethods | TECH | high | Supply-chain risk SaaS |
| rm-education | TECH | med | Education technology provider |
| robots-pencils | CONSULTING | med | Digital product consultancy |
| rocket-money | TECH | high | Consumer fintech app |
| rockstar | UNKNOWN | low | opaque (products/services for college campuses) |
| roeing-it-solutions | CONSULTING | low | IT services firm |
| roku | TECH | high | Streaming platform |
| rootshell-enterprise-technologies-inc | STAFFING | high | 'IT Consulting services... for one of our client' |
| rosnet | TECH | med | Restaurant back-office analytics software |
| royal-caribbean-cruises | PHYSICAL | high | Cruise line (hospitality) |
| rts-corporation-inc | UNKNOWN | low | opaque |
| rtx | INDUSTRIAL | high | Aerospace & defense manufacturer |
| ruby-labs | TECH | med | Consumer tech/health app startup |
| rural-mutual-insurance | BANK | med | P&C insurer (financial institution) |
| russell-tobin-associates | STAFFING | high | Staffing agency (pay-rate/duration posting) |
| rux-software-llc | TECH | low | Name suggests software; little evidence |
| rxcloud | UNKNOWN | low | opaque |
| ryan-llc | CONSULTING | high | Tax services consultancy |
| ryder | INDUSTRIAL | high | Logistics/trucking services |
| ryder-system | INDUSTRIAL | high | Logistics/trucking services |
| rysun-labs-inc | CONSULTING | low | Data science/IT services firm |
| s-p-global | TECH | med | Financial data/ratings & analytics company |
| s-s-activewear | PHYSICAL | high | Apparel distributor |
| s-s-healthcare | UNKNOWN | low | opaque |
| sage-publications | PHYSICAL | high | Academic publisher (media) |
| sagesure | BANK | med | Catastrophe property insurer (insurtech-enabled) |
| salsify | TECH | high | PIM/ecommerce SaaS |
| salv | TECH | med | AML/compliance regtech software |
| samba-tv | TECH | med | TV viewership data/analytics company |
| sambanova | TECH | low | AI compute systems (chips+software) |
| samprasoft | STAFFING | low | IT staffing/consulting firm (likely) |
| samsara | TECH | high | IoT Connected Operations Cloud platform |
| sandboxaq | TECH | high | AI/quantum software company |
| sandisk | INDUSTRIAL | high | Flash memory/storage hardware maker |
| sanmina-sci | INDUSTRIAL | high | Electronics manufacturing services |
| sanofi-u-s | HEALTH | high | Pharma |
| sany-america-inc | INDUSTRIAL | high | Construction equipment manufacturer |
| sap | TECH | high | Enterprise software |
| sap-americas-inc | TECH | high | Enterprise software |
| sapience-ai-corporation | TECH | med | Collective-intelligence AI platform |
| saronic | INDUSTRIAL | med | Autonomous maritime vessels for defense |
| satcon-inc | STAFFING | med | Multi-location staffing-style PO posting |
| scale-ai | TECH | high | Data labeling/AI platform |
| scan-health-plan | PAYER | high | Medicare Advantage health plan |
| scientific-search | STAFFING | high | Recruiter posting for pharma client ('my client is expanding') |
| scout-global | STAFFING | high | 'Partnered with' AI cybersecurity vendor client |
| scrambly | TECH | med | Mobile-app advertising/growth platform |
| screenpipe | TECH | high | Open-source AI context software |
| scribd | TECH | high | Digital reading subscription platform |
| seacoastbank | BANK | high | Bank |
| seaglass-it | CONSULTING | low | IT services firm |
| second-nature | UNKNOWN | low | opaque (consumer home-services subscription) |
| securian-financial | BANK | med | Insurer/financial services |
| securitas | UNKNOWN | low | opaque (security guarding services; no matching bucket) |
| security-benefit-life-insurance-company | BANK | med | Annuities/insurer (financial institution) |
| sedgwick-claims-management-services-inc | CONSULTING | low | Claims administration TPA services |
| seen | UNKNOWN | low | opaque |
| seismic | TECH | high | Sales enablement SaaS |
| selby-jennings | STAFFING | high | Recruiter posting for P&C insurance client |
| select-minds-llc | UNKNOWN | low | opaque |
| selective-insurance | BANK | med | P&C insurer (financial institution) |
| selective-insurance-company-of-america | BANK | med | P&C insurer (financial institution) |
| sentrycs | INDUSTRIAL | high | Counter-drone detection hardware for defense |
| sentrycs-counter-drone-solutions-adapting-at-the-speed-of | INDUSTRIAL | high | Counter-drone defense hardware |
| sequencing | TECH | med | Consumer genomics/DNA data platform |
| servier | HEALTH | high | Pharma |
| sgic-cloud-technologies-inc | STAFFING | med | IT services posting (ARR-reporting PO for client) |
| shaarpro | UNKNOWN | low | opaque |
| sharp-performance | UNKNOWN | low | opaque |
| shelter-insurance-companies | BANK | med | P&C insurer (financial institution) |
| shield-ai | INDUSTRIAL | med | Defense tech (autonomy software + drones) |
| shrm | UNKNOWN | low | opaque (HR professional society; mixed product portfolio) |
| shutterfly | TECH | low | Consumer internet photo platform |
| shutterstock | TECH | high | Digital content marketplace/platform |
| sierra | TECH | high | AI agents platform |
| signalquest-llc | INDUSTRIAL | low | Navigation sensor hardware maker |
| signant-health | TECH | med | eClinical trials software |
| signin-solutions-inc | STAFFING | low | IT services firm posting (finance data PO) |
| silicon-valley-bank | BANK | high | Commercial bank |
| similarweb | TECH | high | Digital intelligence SaaS |
| simmons-bank | BANK | high | Bank |
| skechers | PHYSICAL | high | Footwear brand |
| skillable | TECH | high | IT skills assessment SaaS |
| skylo-technologies | TECH | med | Satellite NTN IoT connectivity platform |
| skyworth | PHYSICAL | low | Consumer electronics (TV) manufacturer |
| smart-ims-inc | STAFFING | med | IT staffing (6-month contract posting) |
| smartcat | TECH | high | AI translation/localization platform |
| smartleaf | TECH | med | Portfolio rebalancing financial software |
| smartrent | TECH | high | Rental-housing smart-home platform |
| smartz-inc | UNKNOWN | low | opaque |
| smiley-technologies-inc | UNKNOWN | low | opaque |
| snout | TECH | low | Pet healthcare payments/benefits startup |
| softratech-llc | STAFFING | med | Staffing-style posting (duration + ideal-candidate list) |
| software-resources | STAFFING | high | IT staffing agency |
| solera | TECH | high | Automotive claims/data software |
| solventum | HEALTH | high | Healthcare products company (3M spinoff) |
| somewhere | UNKNOWN | low | opaque |
| sonifi | PHYSICAL | med | Hotel in-room entertainment services |
| sonova | HEALTH | med | Hearing-aid devices maker |
| sony-interactive-entertainment-america | TECH | med | Gaming platform (PlayStation) |
| sony-interactive-entertainment-sie | TECH | med | Gaming platform (PlayStation) |
| sophos | TECH | high | Cybersecurity software |
| soprema-usa | INDUSTRIAL | high | Construction materials manufacturer |
| sourcegraph | TECH | high | Developer tools (code intelligence) |
| southern-california-edison | INDUSTRIAL | high | Electric utility |
| southstate-bank | BANK | high | Bank |
| southwest-business-corporation | BANK | med | Financial/insurance services for credit unions |
| speak | TECH | high | AI language-learning app |
| specialized | PHYSICAL | high | Bicycle brand |
| spectraforce | STAFFING | high | Staffing firm posting (rebate-automation PM) |
| speedcast | INDUSTRIAL | low | Satellite communications services provider |
| spencer-s | PHYSICAL | high | Specialty retail chain |
| speridian-technologies | CONSULTING | med | IT consulting firm |
| spiceorb | CONSULTING | low | Contract CX consulting posting |
| spoton | TECH | high | Restaurant POS software |
| sprout-social | TECH | high | Social media management SaaS |
| spx-cooling-technologies | INDUSTRIAL | high | Industrial cooling equipment |
| spx-corporation | INDUSTRIAL | high | Industrial equipment |
| spx-technologies | INDUSTRIAL | high | Industrial equipment |
| sradha-technologies-llc | STAFFING | med | 'The client will review' staffing posting |
| ss-c | TECH | high | Financial services software & services |
| ss-c-technologies | TECH | high | Financial services software |
| ssv-technologies-inc | STAFFING | med | 1-year contract staffing posting |
| starbridge | UNKNOWN | low | opaque |
| state-auto | BANK | med | P&C insurer (financial institution) |
| state-street | BANK | high | Custody bank/asset servicing |
| steel-dynamics | INDUSTRIAL | high | Steel manufacturer |
| steinhafels | PHYSICAL | high | Furniture retailer |
| stellantis | INDUSTRIAL | high | Automaker |
| stellus-rx-llc | HEALTH | med | Pharmacy care delivery services |
| stord | INDUSTRIAL | low | Tech-enabled fulfillment/logistics services |
| stream | TECH | med | Earned-wage-access financial wellbeing platform |
| striveworks | TECH | med | MLOps platform (defense customers) |
| sts-technical-services | STAFFING | high | Staffing for manufacturing client (Epicor PO) |
| stuut | TECH | high | AI order-to-cash software |
| substack | TECH | high | Publishing platform |
| subway | PHYSICAL | high | Restaurant chain |
| sumeru-solutions | CONSULTING | med | IT/consulting services firm |
| sumitomo-mitsui-financial-group-inc | BANK | high | Global banking group (SMBC) |
| sun-communities | PHYSICAL | low | REIT (residential communities) |
| sun-king | INDUSTRIAL | med | Off-grid solar products & financing |
| sunrise-medical | HEALTH | med | Medical devices (mobility products) |
| sunrise-systems-inc | STAFFING | high | IT staffing firm (12-month PM posting) |
| sunsource | INDUSTRIAL | med | Industrial supplies distributor |
| supplyhouse | PHYSICAL | med | Online plumbing supplies retailer |
| surecost | TECH | high | Pharmacy purchasing software |
| swbc | BANK | med | Financial/insurance services for credit unions |
| swift-hr-solutions-inc | STAFFING | high | Posting describes client Yambay's enterprise software |
| swingvision | TECH | high | AI tennis app |
| swipejobs | TECH | low | Shift-work labor marketplace platform |
| sycle-llc | TECH | med | Hearing-care practice SaaS |
| symetra-life-insurance-company | BANK | med | Insurer (financial institution) |
| synchrony | BANK | high | Consumer finance/credit card issuer |
| synchrony-financial | BANK | high | Consumer finance/credit card issuer |
| syniti | TECH | med | Data management software (Capgemini-owned) |
| synovus | BANK | high | Bank |
| sysco | PHYSICAL | high | Foodservice distributor |
| systemsaccountants | STAFFING | high | ERP staffing specialist placement |
| t-rowe-price | BANK | high | Asset manager |
| tactile-medical | HEALTH | med | Medical devices (lymphedema therapy) |
| tailored-brands | PHYSICAL | high | Menswear retail |
| takeda-pharmaceutical | HEALTH | high | Pharma |
| talentarchitect-com | STAFFING | high | Recruiter posting for outdoor-apparel client |
| talentify-io | TECH | low | Programmatic recruitment adtech platform |
| tandym-tech | STAFFING | high | 'A California-based entertainment company is seeking' (client) |
| tasc-technical-services | STAFFING | med | Staffing/contractor firm |
| td-bank | BANK | high | Bank |
| tdk-aisight | INDUSTRIAL | med | TDK subsidiary; AI glasses camera hardware |
| teachable | TECH | high | Course platform SaaS |
| tech-rakers | STAFFING | med | Staffing-style multi-city PO posting |
| tech-tammina | STAFFING | med | Staffing posting (eligibility/claims POs for payer client) |
| techdigital-group | STAFFING | high | IT staffing firm posting |
| technipfmc | INDUSTRIAL | high | Oil & gas engineering/services |
| technocraft-solutions | STAFFING | high | C2C contract staffing posting |
| tegna | PHYSICAL | high | Broadcast TV company (media) |
| tekcel8 | UNKNOWN | low | opaque |
| tekion-corp | TECH | high | Automotive retail cloud platform |
| tekmetric | TECH | high | Auto shop management SaaS |
| tekwissen-llc | STAFFING | high | 'Workforce management provider... our client is a global technology leader' |
| temporal-technologies | TECH | high | Workflow orchestration open-source company |
| tempus-ai | TECH | high | Precision medicine AI/data platform |
| tenable | TECH | high | Cybersecurity SaaS |
| tencent | TECH | high | Internet company (Tencent Cloud) |
| tenna | TECH | med | Construction equipment IoT platform |
| testingxperts-inc-dba-damcosoft | STAFFING | med | IT services firm posting (Workday PM) |
| texas-dow-employees-credit-union | BANK | high | Credit union |
| the-art-of-education | UNKNOWN | low | opaque (online educator PD provider, not software-first) |
| the-audio-programmer | TECH | low | Audio software company/community |
| the-blackstone-group-l-p | BANK | high | Private equity investment firm |
| the-clorox-company | PHYSICAL | high | Consumer goods |
| the-cypress-group | STAFFING | med | Recruiting firm posting for early-stage startup client |
| the-joint-commission | HEALTH | low | Healthcare accreditation nonprofit |
| the-nielsen-company | TECH | med | Data & analytics company |
| the-realreal | TECH | low | Luxury resale e-commerce platform |
| the-reserves-network-inc | STAFFING | high | Staffing agency |
| the-ritz-carlton-yacht-collection | PHYSICAL | high | Luxury cruise/hospitality |
| the-thomas-edwards-group | STAFFING | med | Recruiting firm posting |
| thermofisher-scientific | HEALTH | med | Life-science instruments & reagents |
| thorndale-partners | STAFFING | high | 'Our client is an early-stage' posting |
| thr-partners | STAFFING | low | Staffing-style posting (likely talent firm) |
| thrivent-financial-for-lutherans | BANK | med | Insurer/financial services |
| thunes | TECH | high | Cross-border payments network/platform |
| thyme-care | HEALTH | med | Cancer care navigation services |
| thyssenkrupp-materials-na-inc | INDUSTRIAL | high | Materials distribution |
| tier4-group | STAFFING | high | IT staffing firm (Snowflake PO posting) |
| tifin | TECH | high | AI platform for wealth management |
| tilt | UNKNOWN | low | opaque (leave-management software startup? |
| titl | TECH | high | AI title/property-records platform |
| tium-technology | STAFFING | low | IT services posting for GRC/RMIS client |
| tms | STAFFING | med | Staffing posting ('Product Management at Client') |
| tom-trese-networking-llc | STAFFING | low | Recruiting/consulting LLC posting for physical-goods client |
| topaz-labs | TECH | high | Photo AI software |
| toptal | TECH | low | Freelance talent network platform |
| torc-robotics | TECH | low | Autonomous-driving software company |
| tovala | PHYSICAL | high | Smart oven + meal delivery (food/hardware) |
| traba | TECH | med | Shift-work labor marketplace |
| trackman | TECH | low | Sports tracking radar/data products |
| trademark-global-llc | PHYSICAL | med | Ecommerce seller of physical products |
| trane-technologies | INDUSTRIAL | high | HVAC/climate manufacturer |
| transparent-search-group | STAFFING | high | 'Company: Confidential' recruiter posting |
| tranzeal | STAFFING | med | Recruiter-style posting ('I am specifically looking for') |
| tranzeal-inc | STAFFING | med | Recruiter posting (AI PM) |
| travel-leisure-co | PHYSICAL | high | Travel/hospitality company |
| trc-companies | CONSULTING | med | Engineering/consulting firm |
| tread | UNKNOWN | low | opaque |
| trellance-llc | TECH | med | Credit union data/analytics software |
| trex-company | INDUSTRIAL | high | Composite decking manufacturer |
| tripcom | TECH | med | Online travel platform (Trip.com) |
| triple-whale | TECH | high | Ecommerce analytics platform |
| trucordia | BANK | low | Insurance distribution/agency network |
| trueanomalyinc | INDUSTRIAL | med | Space-defense tech (spacecraft + software) |
| tubi-tv | TECH | med | Ad-supported streaming platform |
| tucuvi | TECH | med | Conversational AI for healthcare |
| tutor-intelligence | INDUSTRIAL | med | Factory robotics startup |
| twg-global-ai-twg-group-holdings-llc | BANK | low | Insurance/wealth group's AI venture |
| twin-health | TECH | low | Digital-twin health platform (tech+care) |
| tyler-technologies | TECH | high | Public sector software |
| u-s-renal-care | HEALTH | high | Dialysis provider |
| u-s-renal-care-inc | HEALTH | high | Dialysis provider |
| uare-ai | TECH | low | AI company (name indicates) |
| udt | CONSULTING | low | IT solutions/integration provider |
| ul-company | CONSULTING | low | Testing/inspection/certification services (UL) |
| ultimate-software | TECH | high | HR software (UKG) |
| uncommon-schools | UNKNOWN | med | opaque (charter school network; no education bucket) |
| undocked | CONSULTING | med | Ecommerce analytics/optimization services |
| uneek-global | UNKNOWN | low | opaque |
| unfi | PHYSICAL | high | Grocery wholesale distributor |
| unigroup | INDUSTRIAL | med | Moving/transportation services (United Van Lines) |
| union | UNKNOWN | low | opaque |
| united-imaging-north-america | HEALTH | med | Medical imaging equipment maker |
| united-states-government | GOV | high | Federal government (SSA Woodlawn posting) |
| universal-plant-services | INDUSTRIAL | med | Industrial plant maintenance services |
| ups | INDUSTRIAL | high | Logistics company |
| urbn | PHYSICAL | high | Apparel retail (Urban Outfitters) |
| urrly | UNKNOWN | low | opaque |
| us-bank | BANK | high | Bank |
| us-tiger-securities-inc | BANK | high | Broker-dealer (securities) |
| usg-corporation | INDUSTRIAL | high | Building materials (gypsum) |
| usic | INDUSTRIAL | med | Utility locating services |
| ust | CONSULTING | high | IT services/consulting |
| utica-national-insurance | BANK | med | P&C insurer (financial institution) |
| uvation | UNKNOWN | low | opaque |
| vaco-by-highspring | STAFFING | high | Talent solutions firm posting for healthcare client |
| valeris | UNKNOWN | low | opaque |
| vast | INDUSTRIAL | high | Space station/satellite developer |
| vast-ai | TECH | high | Decentralized GPU cloud platform |
| vast-space | INDUSTRIAL | high | Space infrastructure developer |
| ved-infotech-inc | STAFFING | low | IT services firm posting |
| veir | INDUSTRIAL | high | Superconducting power delivery systems maker |
| veracity-solutions | UNKNOWN | low | opaque |
| verifone | INDUSTRIAL | med | Payment terminal hardware maker |
| verisign | TECH | high | Internet DNS registry (.com) |
| verisk-analytics | TECH | med | Insurance data/analytics |
| veritas-search-group | STAFFING | high | Executive search firm |
| versant | UNKNOWN | low | opaque |
| vertex | TECH | low | Likely Vertex Inc tax software (vs pharma ambiguity) |
| vertex-pharmaceuticals | HEALTH | high | Biotech/pharma |
| vertex-solutions-inc | STAFFING | low | Services firm posting for underwriting client |
| vertiv | INDUSTRIAL | high | Data-center power/cooling equipment maker |
| vesync | PHYSICAL | med | Consumer smart-home device brand (Levoit/Cosori) |
| veterinary-emergency-group | HEALTH | med | Veterinary emergency clinic chain (own clinical software) |
| vf-corporation | PHYSICAL | high | Apparel company (Vans, The North Face) |
| viasat | INDUSTRIAL | high | Satellite communications company |
| videa-health | TECH | med | Dental AI software |
| virginia-jobs | GOV | high | State government jobs portal (SCC) |
| viseven | CONSULTING | low | MarTech services provider to pharma |
| vision-infotech-inc | STAFFING | high | Recruiter email-style posting |
| vision-square-inc | STAFFING | low | Services firm posting (muni-bonds PO) |
| vivint | PHYSICAL | low | Residential security/smart-home services + devices |
| vkore-solutions-llc | STAFFING | low | Staffing posting ('F2F interview') |
| vogo | UNKNOWN | low | opaque |
| voize | TECH | med | Voice AI for frontline work |
| vultr | TECH | high | Cloud infrastructure provider |
| waabi | TECH | low | Autonomous-vehicle software company |
| wand-corporation | TECH | low | QSR technology (digital menus/POS) |
| warner-music | PHYSICAL | high | Music label (media-entertainment) |
| washington-post | PHYSICAL | high | Newspaper/media company |
| wayward | TECH | med | AI marketing-tech startup |
| weatherford-international | INDUSTRIAL | high | Oilfield services |
| weave | TECH | high | Healthcare practice comms/payments SaaS |
| weaviate | TECH | high | Vector database software |
| weis-markets | PHYSICAL | high | Grocery chain |
| wellinks | TECH | low | COPD virtual-care platform |
| wellthy | HEALTH | low | Caregiving coordination services |
| western-governors-university | UNKNOWN | med | opaque (online university; no education bucket) |
| western-southern-financial-group | BANK | med | Insurer/financial group |
| western-states-cat | INDUSTRIAL | high | Caterpillar equipment dealer |
| whalen-search-group | STAFFING | high | Recruiter posting for automotive aftermarket client |
| whatnot | TECH | high | Live-shopping marketplace platform |
| wheel | TECH | low | Virtual-care platform/clinician network |
| whitecap-search | STAFFING | high | Search firm |
| wici-ai | TECH | low | AI devices/experience startup |
| wikimedia-foundation | TECH | med | Internet platforms (Wikipedia) nonprofit |
| willow-education | TECH | med | College/career readiness edtech platform |
| winsupply | INDUSTRIAL | med | Industrial/plumbing supplies distribution |
| wintermute | BANK | med | Digital-asset market maker/trading firm |
| wise-skulls-corp | STAFFING | low | Staffing-style posting |
| wiwynn-international-corporation | INDUSTRIAL | high | Server hardware manufacturer |
| wolters-kluwer-elm-solutions-inc | TECH | med | Legal-spend software (Wolters Kluwer) |
| wolters-kluwer-n-v | TECH | med | Information/software company (UpToDate) |
| workstream | TECH | high | Hourly-workforce HR platform |
| world-precision-instruments-llc | HEALTH | low | Laboratory instruments maker |
| world-wide-technology | CONSULTING | high | IT solutions provider/integrator |
| woven-by-toyota | TECH | low | Toyota automotive software subsidiary |
| writer | TECH | high | Generative AI platform |
| wss-associates | STAFFING | high | 'About the Client' confidential fintech posting |
| x-company | TECH | med | Alphabet X moonshot (Bellwether geo-ML) |
| x-energy | INDUSTRIAL | high | Nuclear reactor developer |
| xceptor | TECH | high | Financial data automation software |
| xoriant-corporation | CONSULTING | med | IT services/product engineering |
| xpandium-coberon-ltd | STAFFING | low | Recruiting firm posting (Coberon) |
| yamato-corporation | INDUSTRIAL | low | Japanese industrial machinery maker (weighing) |
| yardstik | TECH | med | Background screening SaaS |
| yibi-group-global-manufacturing-partner-for-luxury-jewelry-leather-goods-hardware | INDUSTRIAL | med | Luxury jewelry manufacturer (B2B) |
| yo-ai-labs | UNKNOWN | low | opaque |
| yochana-it-solutions | STAFFING | high | Contract posting (UKG WFM PM) |
| yum-brands | PHYSICAL | high | Restaurant company |
| zachary-piper-solutions | STAFFING | high | IT/gov staffing firm |
| zapier | TECH | high | Automation software |
| zayo | INDUSTRIAL | low | Fiber network bandwidth provider (infrastructure) |
| zebra-technologies-corporation | INDUSTRIAL | med | Enterprise tracking hardware + software |
| zeiss | INDUSTRIAL | high | Optics/optoelectronics manufacturer |
| zenith-mind-inc | UNKNOWN | low | opaque |
| zenox-global-llc | STAFFING | low | Staffing-style posting (financial services domain) |
| zicasso | TECH | low | Luxury travel marketplace platform |
| zinda-law-group | TECH | low | Law firm hiring PM for its Zlayt AI litigation software |
| zinnia | TECH | med | Life-insurance technology platform (SE2) |
| zions-bancorporation | BANK | high | Bank holding company |
| zions-bank | BANK | high | Bank |
| zip-co-limited | BANK | med | BNPL consumer lender (fintech lender, not software-first) |
| zipline | INDUSTRIAL | med | Autonomous drone delivery (aviation + logistics) |
| zipstaff | STAFFING | high | 'W2 through ZipStaff' staffing posting |
| zs-associates | CONSULTING | high | Sales/marketing analytics consultancy |

## summary

### per-category counts (n=543)

| category | count |
|---|---|
| TECH | 185 |
| STAFFING | 72 |
| BANK | 43 |
| PAYER | 2 |
| INDUSTRIAL | 85 |
| CONSULTING | 28 |
| HEALTH | 34 |
| GOV | 4 |
| PHYSICAL | 46 |
| UNKNOWN | 44 |
| TOTAL | 543 |

### confidence split

high = 267, med = 163, low = 113

### staffing catch list (72 companyKeys)

nasscomm-inc, netline-technologies-llc, next-level-business-services-inc, nextdeavor, nextpath-workforce-solutions, noblesoft-technologies, orasync-technologies-inc, otsi, palni-inc, peaklnk-technologies-inc, pegasys-information-technologies, pinnacle-search, protingent-inc, quantum-technologies-llc, rcm-health-care-services, remote-worker-ltd, rootshell-enterprise-technologies-inc, russell-tobin-associates, samprasoft, satcon-inc, scientific-search, scout-global, selby-jennings, sgic-cloud-technologies-inc, signin-solutions-inc, smart-ims-inc, softratech-llc, software-resources, spectraforce, sradha-technologies-llc, ssv-technologies-inc, sts-technical-services, sunrise-systems-inc, swift-hr-solutions-inc, systemsaccountants, talentarchitect-com, tandym-tech, tasc-technical-services, tech-rakers, tech-tammina, techdigital-group, technocraft-solutions, tekwissen-llc, testingxperts-inc-dba-damcosoft, the-cypress-group, the-reserves-network-inc, the-thomas-edwards-group, thorndale-partners, thr-partners, tier4-group, tium-technology, tms, tom-trese-networking-llc, transparent-search-group, tranzeal, tranzeal-inc, vaco-by-highspring, ved-infotech-inc, veritas-search-group, vertex-solutions-inc, vision-infotech-inc, vision-square-inc, vkore-solutions-llc, whalen-search-group, whitecap-search, wise-skulls-corp, wss-associates, xpandium-coberon-ltd, yochana-it-solutions, zachary-piper-solutions, zenox-global-llc, zipstaff

### tech catch list (185 companyKeys)

nash, nebius, neighbor, neogov, nexhealth, nice-systems, nielsen, niural-inc, nocd, noma-security, normal-computing-corporation, northbeam-llc, notion, nova-credit, nucleus-security, oligo-security, omada-health, ooak-data, openart-ai, optionmetrics, origami-risk, orkes, ornn-com, osmo, oura, outreach, paessler-gmbh, pagerduty, pax8, paxafe, peerspace, pendo, permitflow, perry-weather, pharos-systems-international-inc, pico, pilot, playstation, polymarket, populus-health-technologies, positron, posthog, power-factors, powerschool-group-llc, prava-therapy, prefect, prescryptive-health-inc, product-pulse, pros, pubmatic, qad, quadient, qualio, quanata, quilt-health, quora, quorum-software, radical-ai-inc, rbglobal, realpage-inc, recidiviz, recoursehealth-com, recurly, reddit, reddit-inc, redis, redo, reflex-media-inc, regal-voice, regard, resurety, revel, rightway-healthcare, riskmethods, rm-education, rocket-money, roku, rosnet, ruby-labs, rux-software-llc, s-p-global, salsify, salv, samba-tv, sambanova, samsara, sandboxaq, sap, sap-americas-inc, sapience-ai-corporation, scale-ai, scrambly, screenpipe, scribd, seismic, sequencing, shutterfly, shutterstock, sierra, signant-health, similarweb, skillable, skylo-technologies, smartcat, smartleaf, smartrent, snout, solera, sony-interactive-entertainment-america, sony-interactive-entertainment-sie, sophos, sourcegraph, speak, spoton, sprout-social, ss-c, ss-c-technologies, stream, striveworks, stuut, substack, surecost, swingvision, swipejobs, sycle-llc, syniti, talentify-io, teachable, tekion-corp, tekmetric, temporal-technologies, tempus-ai, tenable, tencent, tenna, the-audio-programmer, the-nielsen-company, the-realreal, thunes, tifin, titl, topaz-labs, toptal, torc-robotics, traba, trackman, trellance-llc, tripcom, triple-whale, tubi-tv, tucuvi, twin-health, tyler-technologies, uare-ai, ultimate-software, vast-ai, verisign, verisk-analytics, vertex, videa-health, voize, vultr, waabi, wand-corporation, wayward, weave, weaviate, wellinks, whatnot, wheel, wici-ai, wikimedia-foundation, willow-education, wolters-kluwer-elm-solutions-inc, wolters-kluwer-n-v, workstream, woven-by-toyota, writer, x-company, xceptor, yardstik, zapier, zicasso, zinda-law-group, zinnia

### notes
- Insurers (life/P&C, e.g. Selective, Shelter, SageSure, Thrivent, Plymouth Rock) mapped to BANK as 'financial institutions'.
- Duplicate-company pairs kept consistent: reddit/reddit-inc, sony/playstation entries, selective x2, synchrony x2, vast (space, INDUSTRIAL) vs vast-ai (GPU cloud, TECH), zions x2, U.S. Renal Care x2, Nielsen x2, SAP x2, SPX x3, NextEra x2, Ryder x2, Sentrycs x2, Tranzeal x2, SS&C x2.
- Judgement calls flagged low confidence: Oura/Plaud (device-first), rbglobal (auction marketplace), Shield AI/Saronic/Neros (defense tech -> INDUSTRIAL), SambaNova/TDK AIsight (AI hardware), Zinda Law Group (law firm hiring for its Zlayt AI software), second-take penn-foster/WGU/AoEU (education, no bucket -> UNKNOWN).
