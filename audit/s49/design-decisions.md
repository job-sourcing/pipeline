# S49 Design Decisions — the four owner follow-ups (2026-10-29)

The owner's four questions (evidence-first, each with the fix design):

1. Can scraping run on Netlify compute / local IP + stealth browser instead of burning firecrawl/zenrows credits?
2. Why does job-explorer not reflect the earlier sourcing strategies (YC/HN startups, China companies, AI companies — ALL roles)?
3. Why are full JDs almost universally empty (even on company's own boards)?
4. What relies on Adzuna (250/day), what data is unique, and what are the alternatives?

## The evidence base (all measured this session)

- The job-explorer mirror is STALE: last data push 2026-10-19 (S40 fold). The /roles UI reads roles-pm.json ONLY (title "Tech PM Roles"); roles-gen.json (17,688 all-roles rows) was NEVER shipped to the UI repo.
- The UI's shipped roles-pm.json: 4,256 rows, **1,441 (34%) with an empty desc** — it predates the JD-refetch machinery (built S42-1, 2026-10-22).
- The current jsr-side roles-pm.json: 1,284/7,220 (17.8%) `descriptionSource:none` (careerjet 863 / board 184 / li 114 / indeed 71 / adzuna 34 / himalayas 10 / dice 6 / talent 2). gen: 145/17,688 (0.8%). dmm: 153/3,802 (4%).
- `project_l0()` (role_sweep.py:1628) projects the board corpus (the 30 CN/AI-company ATS boards — the China + AI strategy corpus) with `if "product" not in title.lower(): continue` and **`"desc": ""` hardcoded** — every non-PM role from every watched company board is DROPPED at this projection, and the rows that survive ship JD-less even though the corpus holds full JDs (desc/*.json, median 4,507 chars, 97% ≥1k).
- The startup sources (yc / hn / wwr_rss / muse / talent / himalayas) are in the t3 roster but **locked out of the gen/dmm families** (`locked_endpoints: skipped:talent,muse,wwr_rss,yc,hn,himalayas,l0_bundle` in the gen envelope) — they are PM-hardcoded fetchers (F9 doctrine) and were locked rather than parameterized. gen's startup coverage: wellfound 2 rows (via seed), everything else zero.
- The census funnel probe: 47.6% of path-fetches (50/105) went to firecrawl; 1.32 fc credits/probe; `none_found` verdicts alone burned 23/49 credits. The search leg is already free (z-ai SDK).
- Transports available TODAY: local curl_cffi chrome131 (free), **Netlify edge scraper (free US egress — live-verified this session, target status 200; the USAJobs adapter has used it in production since S29)**, the js-fleet workers (6 distinct AWS Ohio IPs, 83 live PATs of 90 — `op:fetch` 10s/120KB + `op:search` free DDG SERP), local playwright + chromium (installed), firecrawl fleet (**3,969 credits**, monthly-renewing plan periods Oct-22→Nov-22), zenrows (glassdoor only; ~25 credits/request — the most expensive transport we own).
- Netlify remote zip-builds: free compute, ~3,000 fetches per 10-12-min build (the S30 compute plan §2.1 — census live-probe sweeps rated "core fit").
- Adzuna: single key (ADZUNA_APP_ID/API_KEY), no rotation. It supplies 41% of gen rows (7,229), 35% of pm, 49% of dmm. Fetch row DROPS salary_min/salary_max (unique data discarded at construction). The metro geo ladder's day-arithmetic is built around the 250/day cap.
- The lane fire's careerjet leg errored (`careerjet:California: error:HTTPError`) — the GHA runner egress IP is not in the Careerjet partner allowlist (HK sandbox IPs are).

## D1 — The transport tiering (Q1)

The universal ladder, per fetch:

    direct curl_cffi (HK) → netlify US-egress fetch (free) → local playwright stealth (free) → firecrawl (paid, last) → zenrows (glassdoor-class only)

- **netlify tier**: a `netlify_fetch_html()` helper in role_sweep.py (the scraper site /api/scrape, engine fetch, blob fallback) — the same contract transport.py has used since S29/S32 (retries included). Wired into (a) the census funnel probe ladder, (b) jd_refetch as a transport option before fc_relay, (c) the careerjet detail-page JD fill, (d) adzuna/indeed redirect JD fills.
- **stealth tier** (local playwright + stealth): for the `js_wall` class the funnel probe measured (sites needing JS render). Local, free, bounded by the 9-min foreground window → runs as a lane step or netlify-build batch for scale.
- **firecrawl demoted to last resort**: reserved for Cloudflare-challenge-class targets (ziprecruiter HTML board, builtin) and the probe's final fallback. Expected displacement: ~half of the probe's fc fetches (the blocked-but-not-CF class + the none_found early-exit saves), i.e. full-universe estimate drops from ~40-50k toward ~20-25k credits; with the netlify-build batch engine doing the bulk, the residual fc need is the CF-walled slice only.
- **zenrows**: keep ONLY as the glassdoor transport (its measured working class); no new zenrows usage anywhere.
- **Netlify compute** (the zip-build engine): adopted as the scale-out lane for census probe batches when the funnel resumes (design already written in audit/s30_netlify_compute_plan.md §2.1; ~3,000 fetches/build, free, no 30s function kill).
- **the js-fleet workers** (6 distinct Ohio IPs): the IP-diversity pool for rate-limit shimming (e.g. DDG SERP via `op:search`, per-domain politeness spread). 84 spare accounts remain deployable if we ever need more distinct IPs.

## D2 — The gen all-roles expansion (Q2 + Q3's board half)

Four moves, ALL gen-side (pm keeps the bit-identity doctrine untouched):

1. **project_l0_gen()**: the board corpus (30 CN/AI-company ATS boards) projected WITHOUT the "product" prefilter — every row classified through the gen gate (classify_gen + the sector machinery), with the FULL JD attached from the corpus desc files (keyed by row id). This is where "China-based companies" and "AI-based companies" (openai 633 rows, anthropic 471, nvidia 1,412, bytedance 447, xiaohongshu…) flow into the all-roles bundle WITH full JDs — no credits, the data is already in hand.
2. **Startup parameterization**: fetch_yc(gen) sweeps ycombinator.com/jobs/role/{slug} for the gen role-slug set (live-discovered from the WaaS taxonomy) on top of the existing 6 city pages (already all-roles); fetch_hn(gen) keeps ALL hiring comments (no PM filter — the gate classifies); wwr_rss/muse/talent/himalayas gen-mode drop the client-side PM filter (the feeds are all-roles already). Unlock them from gen's locked_endpoints. YC/HN/wellfound are keyless curl_cffi-proven (S38) — zero credits.
3. **The geo-ladder aggregator legs stay as-is** (adzuna/careerjet/jooble/indeed/dice/li/findwork/zip/gd/usajobs).
4. **dmm stays locked** (its scope doctrine is demand-side ads roles; the catch-all expansion is gen's job).

## D3 — The UI ship (Q2)

- job-explorer data refresh: roles-gen.json + roles-dmm.json + refreshed roles-pm.json + refreshed jobs.json/index.json/desc (the corpus export).
- /roles gains a family switcher (pm / gen / dmm) over a small families index; gen (the all-roles product view) becomes the default landing family; the PM view's behavior is preserved for family=pm.
- Mirror round pushes to job-explorer (GitHub) + the GitLab backup; the org pipeline repo sync rides the existing build_public_mirror.sh flow.

## D4 — Adzuna de-emphasis (Q4)

- **Multi-key rotation**: ADZUNA_KEYS="app_id:app_key,…" — round-robin per request, 429-aware failover (the FIRECRAWL_KEYS pattern). The single ADZUNA_APP_ID/API_KEY pair remains supported (back-compat).
- **Salary preservation**: fetch rows keep salary_min/salary_max (additive bundle fields; the CSV/UI writers extend their field lists).
- **Honest unique-value map** (what adzuna gives that the free sources don't): salary bands on rows; the server-side category taxonomy (the adzuna_category sector evidence the industry legs stamp); where=+distance= geo-radius precision; inline full descriptions without a second fetch. Volume is NOT unique (indeed 4,043 / careerjet 3,700 / jooble 2,349 in the same bundle).
- **De-emphasis plan**: the metro ladder keeps adzuna for geo-radius + salary legs; volume shifts to the free trio (indeed/careerjet/jooble budgets) + the D2 expansion (boards + startups carry all-roles volume that adzuna never had). New keys are burst-only: the full ladder ≈ 1,100 req — 5 keys/day bursts the whole schedule; 100 keys would only matter for multi-sweep-per-day bursting, which the freshness cadence (weekly refresh IS the product) doesn't need.

## The audit asks (for the review agent)

1. Is the D1 ladder order right? (zenrows-last vs firecrawl-last; where does the stealth tier belong relative to netlify?)
2. Does project_l0_gen risk polluting the gen bundle (8k board rows incl. overseas/contractor noise — what gates apply)? What's the dedup/merge interaction with the seed envelope?
3. Family switcher in the UI: any drift risk to the pinned PM view (the identity tests)?
4. Adzuna rotation: any 429-contract or lane-arithmetic regressions (the tier ladder counts requests)?
5. Anything in the four designs that breaks a lane, an identity test, or an S35 artifact-path rule?
