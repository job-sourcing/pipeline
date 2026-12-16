# GenAI media production (image/video/audio/3D) × US-wide — industry sweep report

- ran: 2026-12-16T06:06:08Z | raw rows: 7258 | kept: 1514 | **head-lined raw: 54 | unique roles (company×title rollup): 43 | staffing-brand: 5**
- region: US-wide (gate: us | adzuna geo: US-wide)

## Sources (the exhaustion measurement)

- muse: skipped:pm-hardcoded
- talent: skipped:pm-hardcoded
- himalayas: skipped:pm-hardcoded
- wwr: skipped:pm-hardcoded
- adzuna: error:page1:generative A:HTTP503 (raw 0, kept 224)
- jooble: error:page1:AIGC designe:HTTPError (raw 1949, kept 239)
- indeed: ok (raw 832, kept 289)
- careerjet: error:generative A:HTTPError (raw 0, kept 0)
- ziprecruiter: blocked:x1 (raw 0, kept 0)
- glassdoor: blocked:zenrows (raw 0, kept 53)
- li_keyword: blocked:429:AIGC designe (raw 120, kept 52)
- dice: no-joblist:generative m (raw 2236, kept 649)
- usajobs: ok:relay (raw 0, kept 0)
- findwork: ok (raw 2, kept 0)
- trio: ok (raw 500, kept 5)
- yc: ok (raw 198, kept 0)
- wellfound: ok (raw 50, kept 0)
- hn: ok (raw 129, kept 3)
- gj: preflight-fail:credits=0[fleet-exhausted] (raw 0, kept 0)
- builtin: ok (raw 0, kept 0)
- seed_envelope: ok:1242
- jd_cache consult: ok:23851entries (2 desc upgrades (pre-gate) — S47-B §6.5, W2b-12)
- adzuna category: 224 stamped, 0 filtered (stamp-don't-filter — DESIGN-S47 §6.7)
- per-query yield: 85 source×query cells persisted (artifact per_query; columns — raw: fresh fetch yield only, kept: all kept rows incl. seed carries, seed: the kept portion re-entering from the prior artifact — [W2b-6] kept > raw is the carry, not an anomaly)

## Gate counters

- drop:dup_url: 1778
- drop:industry_no_affirm: 3069
- drop:level_licensed_professional: 40
- drop:region_other: 731
- drop:stale_dice: 126
- kept:corp_office: 113
- kept:region_remote: 139
- kept:region_us: 1375
- kept:unclassified: 1401

## WHERE histogram (head-lined, per state)

- {"us": 47, "remote": 3, "US": 2, "NY": 1, "CA": 1}

## Head-lined roles (43 unique of 54 raw — n_rows × n_locations per role) — rollup keys suffix-stripped (trailing city/state + salary tails — DESIGN-S47 §6.2/F19; the rows' raw titles are unchanged)

- **Sr. Manager, AI Engineer (Gen AI Platform Services: Agentic AI, Guardrails, Evaluation)** — Capital One | McLean, Virginia, USA · 8 rows ×2 locations | us | dice | posted 2026-12-14
- **Senior Technical Program Manager (TPM) | AI / GenAI** — Decision Six Inc. | San Jose, California, USA · 2 rows | us | dice | posted 2026-12-02
- **Principal Creative Director, AI Video** — Deel | United States · 2 rows | us | li | posted 2026-11-25
- **GenAI Python Systems Engineer -Senior Manager** — PwC | Washington, D.C., US · 2 rows | us | adzuna | posted 2026-11-22
- **Generative AI Platform Manager, Vice President** — State Street Corporation | Boston, Massachusetts, USA · 2 rows | us | dice | posted 2026-12-13
- **Social Media & AI Content Generation Manager** —  | United States | us | glassdoor | posted 
- **AI Video Creator & Social Media Manager** —  | United States | us | glassdoor | posted 
- **Senior Technical Program Manager, Generative Media, Video, DeepMind** —  | United States | us | glassdoor | posted 
- **AI Content Transformation Manager - Life Sciences** — Accenture LLP | New York, New York, USA | us | dice | posted 2026-10-24
- **Content Automation and GenAI - Consulting and Delivery Manager** — Accenture LLP | New York, New York, USA | us | dice | posted 2026-12-05
- **CIBO GenAI Planning and Strategy Senior Manager** — Apple, Inc. | Cupertino, California, USA | us | dice | posted 2026-12-11
- **Project Manager, AI Production** — CoCreativ | New York, NY | us | li | posted 2026-11-14
- **AI Video Producer & Digital Content Marketing Specialist** — DRIG Inc. | Salt Lake City, UT, USA | us | indeed | posted 2026-11-05
- **Senior Technical Program Manager, Generative Media, Video, DeepMind** — DeepMind | Mountain View, CA, USA | us | indeed | posted 2026-11-16
- **Sr. Manager, GenAI Media & Creative Innovation** — Gap Inc. | West Hollywood, CA, USA | us | indeed | posted 2026-10-24
- **Associate Director, Generative AI** — Gilead Sciences, Inc. | Foster City, California, USA | us | dice | posted 2026-12-02
- **Senior Technical Program Manager, Generative Media, Video, DeepMind** — Google | Mountain View, CA | us | jooble | posted 
- **Group Product Manager, Generative AI, Google Cloud** — Google | New York, NY, USA | us | indeed | posted 2026-12-07
- **Product Manager II, Generative AI, Google Cloud** — Google | New York, NY, USA | us | indeed | posted 2026-11-16
- **Senior Public Relations Manager - Consumer, Influencer & Entertainment** — Higgsfield | San Francisco, CA, USA | us | indeed | posted 2026-11-24
- **Brand Art Director (Bilingual Russian/English)** — Higgsfield | Los Angeles, CA, USA | us | indeed | posted 2026-12-15
- **Manager, Generative AI Engineer** — Horizontal Talent [staffing] | Boston, Massachusetts, USA | us | dice | posted 2026-10-27
- **Senior Manager, Generative AI Engineer** — Horizontal Talent [staffing] | Boston, Massachusetts, USA | us | dice | posted 2026-10-27
- **AI Content Licensing Product Manager** — IEEE | Piscataway, New Jersey, USA | us | dice | posted 2026-10-29
- **Principal Creative Director, AI Video** — Jobgether | United States | us | li | posted 2026-11-04
- **GenAI Project Manager (RAI)** — Kforce Technology Staffing [staffing] | Chicago, Illinois, USA | us | dice | posted 2026-10-27
- **AI Video Creator & Social Media Manager** — LTX | San Francisco, CA, USA | us | indeed | posted 2026-11-26
- **HIRING: GENERATIVE AI VIDEO TECHNICAL DIRECTOR / AI FILM PIPELINE ENGINEER** — Law office of Joseph G. Cavallo | Remote, USA | remote | indeed | posted 2026-10-23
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
- **Field CTO (Director of Field Engineering) – Generative AI, Thomson.dev** — Thomson Reuters | New York, NY, USA | us | indeed | posted 2026-12-12
- **Field CTO (Director of Field Engineering) - Generative AI, Thomson.dev** — Thomson Reuters U.S. Inc. | New York, New York, USA | us | dice | posted 2026-12-13
- **Growth Marketing Manager, Generative AI** — Tiki AI | San Francisco, CA, USA | us | indeed | posted 2026-12-12
- **Principal Product Manager, GenAI Media Experiences** — Zillow | Remote, USA | remote | indeed | posted 2026-11-13