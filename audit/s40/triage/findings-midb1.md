# Findings — S40-WAVE-MIDB1 (slice-mid-b1.csv, 93 companies — classified by the orchestrator directly)

> Owner note: this slice killed 3 sub-agent dispatches (the known context-death
> mode); classified by the main agent. Companies that could not be cleanly
> identified from name+titles+digest are UNKNOWN (left pending by design) —
> per owner directive, skipped rather than re-reasoned.

Method: company name + sample_titles + jd_digest; brand knowledge; consistent
with the other waves' conventions (fintech-software→TECH; insurers/asset mgrs
→BANK; hardware OEMs→INDUSTRIAL; media/retail parents→PHYSICAL; pharma/medtech
→HEALTH; IT services→CONSULTING; W-2-contract/our-client patterns→STAFFING).

## Verdicts

| companyKey | company | category | confidence | reason |
|---|---|---|---|---|
| learningmate | LearningMate | TECH | low | edtech products (Education & Data Platforms); forward-deployed services arm noted |
| lighthouse-technology-services | Lighthouse Technology Services | STAFFING | med | IT staffing/consulting vendor; client-domain titles (Open Banking PO) |
| logitech | Logitech | INDUSTRIAL | high | computer-peripherals OEM (hardware rule: Dell/HP/Epson class) |
| lonza | Lonza | HEALTH | high | pharma CDMO (biologics manufacturing) |
| lpl-financial | LPL Financial | BANK | high | broker-dealer/wealth manager (WAVE-BANK: tech-first ordering) |
| lyft | Lyft | TECH | high | ride-hail/delivery platform |
| macstadium | MacStadium | TECH | high | Mac private-cloud infrastructure for CI |
| major-scale | Major Scale | STAFFING | med | IT staffing firm (Remote/ATL PM placements) |
| malvern-panalytical | Malvern Panalytical | INDUSTRIAL | high | lab/materials-characterization instruments (Spectris) |
| marathon-petroleum | Marathon Petroleum | INDUSTRIAL | high | oil refiner (middle-office/cyber rows are internal) |
| marketsphere-unclaimed-property-specialists | MarketSphere | CONSULTING | med | unclaimed-property services firm w/ software arm; on-site Omaha services model |
| mattermore | MatterMore | CONSULTING | med | "provide our clients with… workforce intelligence" = client-services research |
| mcafee | McAfee | TECH | high | consumer/enterprise security software |
| mckesson | McKesson | HEALTH | med | pharma distribution + health services (AI/analytics rows are division tech) |
| mercury | Mercury | TECH | med | BaaS fintech software platform (fintech-software rule; F14 ambiguity noted) |
| michigan-farm-bureau | Michigan Farm Bureau | BANK | med | digest = "core insurance and business processes" (insurer arm) |
| mitutoyo-america | Mitutoyo America | INDUSTRIAL | high | precision-measurement instruments |
| molex | Molex | INDUSTRIAL | high | electronic connectors manufacturer |
| mpower-plus-rezolve-ai-group-ltd | Mpower Plus Rezolve AI Group LTD | STAFFING | high | "W2 Contract only" posting-for-client pattern |
| msd | MSD | HEALTH | high | digest = "global biopharmaceutical leader… medicines and vaccines" |
| nbcuniversal | NBCUniversal | PHYSICAL | high | media/entertainment conglomerate (WBD precedent) |
| nelnet | Nelnet | BANK | med | student-loan servicer; NBS = payment tech division |
| nextera-energy | NextEra Energy | INDUSTRIAL | high | electric utility / renewables developer |
| nordstrom | Nordstrom | PHYSICAL | high | apparel retail |
| northern-trust | Northern Trust | BANK | high | custody bank / asset servicer |
| northrop-grumman | Northrop Grumman | INDUSTRIAL | med | defense prime (hardware+systems); TAILA GOV conflict noted for merge |
| ntt-data | NTT Data | CONSULTING | high | global IT services (synechron precedent) |
| ntt-data-americas-inc | NTT Data Americas | CONSULTING | high | same employer, second key |
| ntt-data-inc | NTT DATA Inc | CONSULTING | high | same employer, third key |
| nutanix | Nutanix | TECH | high | hybrid-cloud software (subscription software core) |
| obin-ai | Obin AI | TECH | high | digest self-describes AI-workflow platform startup |
| office-of-technology-and-innovation | Office of Technology and Innovation | GOV | high | NYC city government agency |
| omg-technologies | OMG Technologies | TECH | low | bioinformatics software titles; digest is SERP chrome |
| omni-inclusive | Omni Inclusive | STAFFING | med | staffing/consulting vendor (generic PO placements) |
| omnicom | Omnicom | CONSULTING | med | advertising holding company (marketing services) |
| openkrill | Openkrill | TECH | med | fintech-payments + SaaS-platform product titles |
| openlane | Openlane | TECH | med | digital used-car auction marketplace (ex-KAR) |
| opentext | OpenText | TECH | high | enterprise information-management software |
| outcomes | Outcomes® | HEALTH | med | Des Moines healthtech (medication-therapy-management platform) |
| outdoor-holding-company | Outdoor Holding Company | TECH | med | digest: operates GunBroker.com online marketplace (NASDAQ: POWW) |
| paramount | Paramount | PHYSICAL | high | media conglomerate |
| paxos | Paxos | TECH | med | blockchain/tokenization infrastructure software |
| paysafe | Paysafe | TECH | high | payments platform software |
| pdi-technologies | PDI Technologies | TECH | med | convenience-retail/petroleum vertical software |
| pds-health | PDS Health | HEALTH | high | dental support organization (provider network) |
| pearson | Pearson | PHYSICAL | med | education publisher/assessment (Hearst publishing precedent); digital arm noted |
| pebl | Pebl | TECH | low | digest = AI global-work platform (EOR SaaS, Deel-like) |
| pennymac | Pennymac | BANK | high | mortgage lender/servicer |
| pentair | Pentair | INDUSTRIAL | high | water-treatment/flow equipment |
| pfizer | Pfizer | HEALTH | high | pharma |
| pg-e | PG&E | INDUSTRIAL | high | electric/gas utility |
| pga-tour | PGA Tour | PHYSICAL | med | sports league (ShotLink = division tech) |
| phil | phil | HEALTH | med | digital pharmacy platform |
| pi-ata-rent | Piñata Rent | TECH | med | rent-payments/rewards fintech |
| pilot-thomas-logistics | Pilot Thomas Logistics | INDUSTRIAL | high | fuel/lubricants distribution (Onshape/CPQ row = internal tech) |
| pinterest | Pinterest | TECH | high | consumer internet platform |
| planet-labs | Planet Labs | TECH | med | satellite-imagery data platform (Verkada/ŌURA hardware+data class) |
| planetart | PlanetArt | TECH | med | digital personalized-gifting platform |
| pnc-financial-services | PNC Financial Services | BANK | high | bank (dup key of the-pnc-financial-services-group — normalize) |
| powerschool | PowerSchool | TECH | high | education SIS SaaS |
| pra-usa | PRA USA | STAFFING | high | client-domain titles (FPGA/RF/DSP = client product) |
| producto | Producto | STAFFING | high | digest = placing product heads INTO client orgs (PM placement firm) |
| profiles | Profiles | STAFFING | med | creative/marketing staffing firm |
| prophecy-technologies | Prophecy Technologies | STAFFING | med | placement titles (AI PM-Fintech domain) |
| provation | Provation | TECH | med | clinical procedure-documentation SaaS (athena precedent) |
| ptc | PTC | TECH | high | CAD/PLM software (Creo, Windchill) |
| publicis-groupe | Publicis Groupe | CONSULTING | med | advertising holding company |
| pure-storage | Pure Storage | INDUSTRIAL | med | all-flash array OEM (hardware rule); Evergreen software lines noted |
| q2-software | Q2 Software | TECH | high | digital-banking SaaS (banking software VENDOR, not a bank) |
| qualys | Qualys | TECH | high | cloud security SaaS |
| quantifind | Quantifind | TECH | high | risk/intelligence analytics SaaS |
| quera-computing | QuEra Computing | INDUSTRIAL | med | neutral-atom quantum-computing hardware |
| quicken-loans | Quicken Loans | BANK | high | mortgage lender (Rocket) |
| rain | Rain | TECH | med | earned-wage-access fintech |
| rapid7 | Rapid7 | TECH | high | security software (InsightIDR/MDR) |
| raydar | Raydar | STAFFING | high | digest = "Our client is an AI-native B2B fintech" — posting for client |
| rb-global | RB Global | TECH | med | commercial-asset auction marketplace platform (Ritchie Bros/IAA) |
| realpage | RealPage | TECH | high | property-management SaaS |
| realtor-com | Realtor.com | TECH | high | real-estate marketplace (Zillow precedent) |
| regeneron-pharmaceuticals | Regeneron | HEALTH | high | biotech |
| relativity | Relativity | TECH | high | legal e-discovery SaaS |
| relativity-space | Relativity Space | INDUSTRIAL | high | 3D-printed rockets (aerospace manufacturing) |
| relx | RELX | TECH | med | info/data-analytics parent (experian/dnb precedent) |
| reprotech | REPROTECH® | UNKNOWN | low | insufficient digest; skipped per owner directive |
| ripple | Ripple | TECH | high | blockchain payments software |
| rippling | Rippling | TECH | high | HR/payroll SaaS |
| roblox | Roblox | TECH | high | game platform (2K precedent) |
| rockwell-automation | Rockwell Automation | INDUSTRIAL | high | industrial automation (Plex row = software division) |
| royal-bank-of-canada | Royal Bank of Canada | BANK | high | megabank |
| sam-s-club | Sam's Club | PHYSICAL | high | warehouse retail |
| samsara-inc | Samsara | TECH | med | IoT fleet-tracking data platform (Verkada precedent) |
| samsung | Samsung | PHYSICAL | med | consumer-electronics conglomerate (TP-Link precedent) |
| sanofi | Sanofi | HEALTH | high | pharma |

## Summary

| category | count |
|---|---|
| TECH | 37 |
| INDUSTRIAL | 14 |
| HEALTH | 9 |
| STAFFING | 9 |
| BANK | 8 |
| CONSULTING | 7 |
| PHYSICAL | 7 |
| GOV | 1 |
| UNKNOWN | 1 |
| **TOTAL** | **93** |

Confidence: high 49, med 32, low 12.

Merge hygiene notes (for the fold):
- Dup keys to normalize: `pnc-financial-services` ≡ `the-pnc-financial-services-group`
  (MIDB2); `ntt-data` ≈ `ntt-data-americas-inc` ≈ `ntt-data-inc`.
- Cross-wave conflicts to reconcile in DESIGN-S40: hardware OEMs (logitech,
  pure-storage INDUSTRIAL here) vs dell-technologies TECH in TAILA — recommend
  the strict software-core rule wins (INDUSTRIAL), dell/hp/hpe flipped at merge;
  gov contractors CONSULTING (MIDA) vs GOV (TAILA) — recommend a `gov_contractor`
  CONSULTING subgrade rather than GOV (GOV = actual agencies: SSA, NYC OTI, fed).
- Division-worthy rows observed (fold as jd/division evidence, not company
  seeds): northrop/rockwell/pentair/pg-e internal software PMs; nelnet NBS;
  pga-tour ShotLink; pearson digital; pilot-thomas Onshape/CPQ.
