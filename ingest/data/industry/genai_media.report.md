# GenAI media production (image/video/audio/3D) × US-wide — industry sweep report

- ran: 2027-01-01T21:21:56Z | raw rows: 7122 | kept: 1595 | **head-lined raw: 53 | unique roles (company×title rollup): 37 | staffing-brand: 2**
- region: US-wide (gate: us | adzuna geo: US-wide)

## Sources (the exhaustion measurement)

- muse: skipped:pm-hardcoded
- talent: skipped:pm-hardcoded
- himalayas: skipped:pm-hardcoded
- wwr: skipped:pm-hardcoded
- adzuna: ok (raw 1724, kept 323)
- jooble: error:page1:generative A:HTTPError (raw 0, kept 239)
- indeed: ok (raw 765, kept 297)
- careerjet: error:generative A:HTTPError (raw 0, kept 0)
- ziprecruiter: blocked:x1 (raw 0, kept 0)
- glassdoor: blocked:zenrows (raw 0, kept 0)
- li_keyword: blocked:429:AIGC designe (raw 60, kept 55)
- dice: no-joblist:generative m (raw 2230, kept 675)
- usajobs: error:relay-error:relay:wrapper-http404 (raw 0, kept 0)
- findwork: ok (raw 2, kept 0)
- trio: ok (raw 500, kept 4)
- yc: ok (raw 199, kept 0)
- wellfound: ok (raw 48, kept 0)
- hn: ok (raw 126, kept 2)
- gj: preflight-fail:credits=0[fleet-exhausted] (raw 0, kept 0)
- builtin: error:AI filmmaker:relay:wrapper-http404 (raw 0, kept 0)
- seed_envelope: ok:1468
- jd_cache consult: ok:50146entries (14 desc upgrades (pre-gate) — S47-B §6.5, W2b-12)
- adzuna category: 323 stamped, 0 filtered (stamp-don't-filter — DESIGN-S47 §6.7)
- per-query yield: 71 source×query cells persisted (artifact per_query; columns — raw: fresh fetch yield only, kept: all kept rows incl. seed carries, seed: the kept portion re-entering from the prior artifact — [W2b-6] kept > raw is the carry, not an anomaly)

## Gate counters

- drop:dup_url: 1542
- drop:industry_no_affirm: 1794
- drop:level_licensed_professional: 61
- drop:region_other: 1984
- drop:stale_dice: 146
- kept:corp_office: 106
- kept:region_remote: 148
- kept:region_us: 1447
- kept:unclassified: 1489

## WHERE histogram (head-lined, per state)

- {"us": 44, "US": 4, "remote": 3, "NY": 1, "CA": 1}

## Head-lined roles (37 unique of 53 raw — n_rows × n_locations per role) — rollup keys suffix-stripped (trailing city/state + salary tails — DESIGN-S47 §6.2/F19; the rows' raw titles are unchanged)

- **Sr. Manager, AI Engineer (Gen AI Platform Services: Agentic AI, Guardrails, Evaluation)** — Capital One | McLean, Virginia, USA · 9 rows ×2 locations | us | dice | posted 2026-12-21
- **GenAI Python Systems Engineer -Senior Manager** — PwC | Washington, D.C., US · 4 rows | us | adzuna | posted 2026-11-22
- **Senior Technical Program Manager (TPM) | AI / GenAI** — Decision Six Inc. | San Jose, California, USA · 2 rows | us | dice | posted 2026-12-02
- **Principal Creative Director, AI Video** — Deel | United States · 2 rows | us | li | posted 2026-12-17
- **AI Video Creator & Social Media Manager** — LTX | San Francisco, CA, USA · 2 rows ×2 locations | us | indeed | posted 2026-11-26
- **Generative AI Platform Manager, Vice President** — State Street Corporation | Boston, Massachusetts, USA · 2 rows | us | dice | posted 2026-12-13
- **Field CTO (Director of Field Engineering) – Generative AI, Thomson.dev** — Thomson Reuters | US · 2 rows ×2 locations | us | adzuna | posted 2026-12-13
- **Content Automation and GenAI - Consulting and Delivery Manager** — Accenture LLP | New York, New York, USA | us | dice | posted 2026-12-05
- **AppleCare Technologies BPR Project Manager, Generative AI** — Apple, Inc. | Austin, Texas, USA | us | dice | posted 2026-12-17
- **Manager, Machine Learning (GenAI)** — Apple, Inc. | Cupertino, California, USA | us | dice | posted 2026-12-03
- **CIBO GenAI Planning and Strategy Senior Manager** — Apple, Inc. | Cupertino, California, USA | us | dice | posted 2026-12-11
- **IT Business Lead Analyst - Gen AI Tech Product Manager - Vice President** — Citi | Jersey City, New Jersey, USA | us | dice | posted 2026-12-08
- **Project Manager, AI Production** — CoCreativ | New York, NY | us | li | posted 2026-11-14
- **AI Video Producer & Digital Content Marketing Specialist** — DRIG Inc. | Salt Lake City, UT, USA | us | indeed | posted 2026-11-05
- **Senior Technical Program Manager, Generative Media, Video, DeepMind** — DeepMind | Mountain View, CA, USA | us | indeed | posted 2026-11-16
- **Associate Director, Generative AI** — Gilead Sciences, Inc. | Foster City, California, USA | us | dice | posted 2026-12-02
- **Group Product Manager, Generative AI, Google Cloud** — Google | New York, NY, USA | us | indeed | posted 2026-12-07
- **Senior Technical Program Manager, Generative Media, Video, DeepMind** — Google | Mountain View, CA | us | jooble | posted 
- **Product Manager II, Generative AI, Google Cloud** — Google | New York, NY, USA | us | indeed | posted 2026-11-16
- **Associate General Counsel, Procurement and Compute** — Higgsfield | US | us | adzuna | posted 2026-12-20
- **Brand Art Director** — Higgsfield | Los Angeles, CA, USA | us | indeed | posted 2026-12-15
- **Senior Public Relations Manager - Consumer, Influencer & Entertainment** — Higgsfield | San Francisco, CA, USA | us | indeed | posted 2026-11-24
- **Principal Creative Director, AI Video** — Jobgether | United States | us | li | posted 2026-11-04
- **Content Automation and GenAI - Consulting and Delivery Manager** — Logic, Inc. | New York, NY, USA | us | indeed | posted 2026-12-04
- **Group Product Manager, GenAI Creatives** — Moloco | Seattle, WA, USA | us | indeed | posted 2026-12-09
- **Technical Lead Manager, Applied Science & AI Evals - Games GenAI** — Netflix, Inc. | Los Angeles, California, USA | us | dice | posted 2026-11-21
- **(Multiple hires!) Fully Remote Worldwide - AI Video Director / Editor/ Film-maker- Cinematic mini-series - AI driven story telling - Fast growing  profitable AI scaleup** — Opus Recruitment Solutions [staffing] | US | remote | adzuna | posted 2026-11-11
- **AI Engineer - Agentic AI & Applied Generative AI- Manager** — PricewaterhouseCoopers LLP | Atlanta, Georgia, USA | us | dice | posted 2026-11-13
- **Product Manager with AWS & GenAI** — Purple Hires | Alameda, California, USA | us | dice | posted 2026-11-13
- **AI Engineer – Agentic AI & Applied Generative AI- Manager** — PwC | Atlanta, GA, USA | us | indeed | posted 2026-12-09
- **Social Media & AI Content Generation Manager** — Stockton Nissan | Stockton, CA, USA | us | indeed | posted 2026-12-08
- **Director Artificial Intelligence - GenAI Platform** — TEKsystems c/o Allegis Group | Kennesaw, Georgia, USA | us | dice | posted 2026-12-09
- **AI Enablement & Prompt Engineering Intern, Finance & Procurement** — Tait Towers Manufacturing LLC | Lititz, Pennsylvania, USA | us | dice | posted 2026-11-23
- **Technical Product Manager with AWS and GenAI** — Tech Observer [staffing] | Alameda, California, USA | us | dice | posted 2026-11-20
- **Field CTO (Director of Field Engineering) - Generative AI, Thomson.dev** — Thomson Reuters U.S. Inc. | New York, New York, USA | us | dice | posted 2026-12-13
- **Growth Marketing Manager, Generative AI** — Tiki AI | San Francisco, CA, USA | us | indeed | posted 2026-12-12
- **Principal Product Manager, GenAI Media Experiences** — Zillow | Remote, USA | remote | indeed | posted 2026-11-13