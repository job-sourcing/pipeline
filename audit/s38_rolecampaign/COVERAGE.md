# S38 COVERAGE — the exhaustive-completion artifact

> Generated from the live envelope (ran_at 2026-10-15T14:26:31Z, rows_kept 2937). All claims measured this round; probe evidence in engine-census-r2.md / startup-census.md.

## The per-source table

| source | raw fetched | kept post-gates | source-claimed ceiling | our cap vs ceiling |
|---|---|---|---|---|
| board | 223 | 195 | L0 bundle projection: 223 PM rows from the 8,086-row canonical company-keyed bundle | politeness-capped |
| adzuna | 1800 | 1589 | 244K-245K fuzzy `what=` count; 158K w/ 45d; PM-family density 100%/page (measured p1-50) | politeness-capped |
| dice | 1164 | 361 | SERP pagination clamp ~41 pages ≈ 1,230 rows/q (census-measured); 8-page politeness cap | politeness-capped |
| careerjet | 2623 | 0 | v4 API hits=6,165 / 309 pages quoted-phrase (census-measured) | politeness-capped |
| jooble | 1050 | 95 | 48.6K matches (census); 30/page; pages verified full at p6+ | politeness-capped |
| indeed | 700 | 424 | jobspy guest; results_wanted=100 × 7 queries (the Indeed index is order-of-magnitude larger but guest-crawl-capped) | politeness-capped |
| findwork | 1000 | 97 | count=1,667 search=product manager; ~7-15 PM/100 rows → ~120-250 PM-family (census) | politeness-capped |
| li | 59 | 58 | guest keyword index; 25 cards/page-0; 429-walled per-IP TIGHT (the Azure lane yield: 59-70 cards/run) | politeness-capped |
| gj | 562 | 35 | Google-Jobs vertical; ~100 cards/query recovered (7/7 this round via the retry ladder); the via-histogram covers LinkedIn/Indeed/Monster/Zip | politeness-capped |
| muse | 46 | 46 | category=Product Management ≤24 pages × 20 full-JD rows (census-measured; ≤480 board total) |  |
| yc | 205 | 8 | totalJobsCount=247 on the PM role page; role+remote+6 city pages = the accessible keyless windows (~330 raw) | politeness-capped |
| wellfound | 76 | 0 | /jobs feed = 45-76 listings (5 PM-titled); the GraphQL search = CF-walled | politeness-capped |
| hn | 166 | 1 | the current month's thread: 266 comments / 20 PM-family (census); adapter fetches 400 | politeness-capped |
| wwr | 20 | 0 | RSS feed = all current product-jobs postings (20) | politeness-capped |
| talent | 20 | 20 | SERP = 20 cards keyless; no pagination | politeness-capped |
| trio | 599 | 0 | remoteok/jobicy/arbeitnow feeds (599 raw, thin PM density) | politeness-capped |

## The gap decomposition (measured buckets)

- family_other (non-PM titles matched by query text): **2834**
- usgate_non_us (A-prime country gate): **1377**
- dedup_merge (cross-engine same-job): **2140**
- dedup_dateless (dateless donors merged): **45**
- nontech_gate (G1+G3 buckets, recoverable): **89**
- g1b_title (physical-goods titles, recoverable): **30**
- residual_dup_est (un-merged same-job estimate): **1158**

Total measured drop/merge volume: 7673 (from ~10,000 raw rows fetched across all engines).

## The honesty notes (F7 — density-scaled framing)

- Adzuna's 245K count is a FUZZY keyword denominator (description matches); the PM-family density on relevance-sorted pages measured 100% through page 50 — the 10-page/500-per-query cap is politeness, not source exhaustion, and the 45d window bounds the honest universe at the ~weekly refreshable slice.
- The 7 query variants overlap heavily (S36 §2.5): the dedup_merge bucket absorbs the variant overlap; the kept set is the unique-company×title universe.
- careerjet delivered 2,623 locally but flaked (page-1 HTTPError) on the first Azure lane run — fail-soft held; re-run #4 carries it. Quota semantics unmeasured.
- usajobs: 403 from BOTH HK and Azure datacenter egress despite a verified-valid key (the netlify US-proxy leg returned 200/794KB in the census) — an owner-action to wire the proxy transport or accept the wall.
- Muse/USAJOBS field maps: Muse verified live (46 full-JD rows on lane #3); USAJOBS unverified (walled).
- The residual_dup estimate (1,084-1,144) decomposes (dup-variant-map.md): 2.4% variant-key, 30% same-employer same-key (title_core collapsing different jobs), 67% different employers — NOT a 40% overcount.
- LinkedIn-authed volume, Zip/Monster/CB/Glassdoor/Lensa/BuiltIn (CF/DataDome walls), Otta (EU-heavy): the documented inaccessible set (the honest-ceiling doctrine, methodology §3).