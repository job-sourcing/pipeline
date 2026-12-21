# Engagement-Signal Coverage — Why Not 100%? (Task S8-B)

Date: 2026-09-13 · Scope: NVIDIA US full-time v2 deliverable (`ingest/data/workday/nvidia_us_fulltime.*`) ·
Question: why does LinkedIn applicant-count coverage stop at ~35% of 1,360 reqs, what are the limits, are there
other public engagement sources, and what is the honest path to maximal coverage.

All numbers below were measured directly from the data files (scripts outside the repo) unless a probe is cited.
Network probes: 6 LinkedIn guest pages (3 s apart), 4 alternative-source pages (2 s apart), 1 JSearch call.

---

## (a) The funnel, quantified

| # | Funnel stage | Count | Notes / evidence |
|---|---|---|---|
| 1 | Workday CXS US full-time reqs (ground truth) | **1,360** | unique reqIds = rows; `nvidia_us_fulltime.report.txt` |
| 2 | NVIDIA cards in the LinkedIn guest index | **752** | `li_index.jsonl`: 752 lines, 752 distinct ids; meta: `offset 830, done=true, blocked=false` — the single query (keywords="NVIDIA", location="United States") exhausted what LinkedIn would *serve* for it |
| 3 | Cards whose detail fetch succeeded | 752 / 752 | `signals.jsonl`: 752 records, all `status=matched` (fetch-level), 0 closed |
| 4 | Cards with an applicant count | **752 / 752 (100%)** | every signal row has integer `num_applicants` — detail fetching is NOT the bottleneck |
| 5 | Cards with an embedded "Job Requisition ID" | **65 / 752 (8.6%)** | `job_req_id` non-empty; 1 orphan (JR2023143, not among the 1,360) → 64 usable |
| 6 | Reqs joined into CSV | **478 / 1,360 (35.1%)** | CSV `matchMethod`: reqId **64** + title **414**; 1:1 zero-fanout (S7-B2 verified, re-confirmed here) |
| 7 | Reqs with NO LinkedIn signal | **882 / 1,360 (64.9%)** | `corroborationStatus=no_match` (report.txt) |
| 8 | Cards consumed by the join | 478 / 752 (63.6%) | 274 NVIDIA cards matched no Workday req (non-FT / non-US / closed reqs like the JR2023143 orphan / no title twin) |

Correction to the dispatching brief: "612 reqs have no card" understates the gap — it assumed 748 cards were
consumed 1:1. The CSV-level truth is **478 rows matched / 882 no_match** (report.txt, CSV, S7-B2 all agree).
Likewise "join consumed 748/752 cards" is a signals-level statement; at the CSV level only 478 cards found a req.

Applicant-count quality (CSV, n=478): min 25, **median 31, mean 54, max 200**. The metric is a *censored
bucket*: "among first 25" floors at 25, "over 200 applicants" caps at 200 (`applicantLabel` column). LinkedIn
resets counts on repost. Treat it as an ordinal bucket, not a ratio variable.

**Where the loss actually happens** — three stacked gaps:
1. **Index gap** (1,360 reqs → 752 cards): the single guest query surfaces fewer cards than NVIDIA jobs
   that exist on LinkedIn (proven in §c).
2. **Join gap** (752 cards → 478 rows): only 8.6% of cards embed a reqId; the title fallback is greedy
   1:1 and 91 of 1,223 distinct Workday titles are duplicated (max 12× "Senior Mixed Signal Design Engineer").
3. **Lag gap** (rolling): fresh Workday postings appear on LinkedIn days later (§b).

## (b) Structural vs lag split (the 882 no-match reqs)

`postedOn` from `list.jsonl`/CSV, matched vs no-match:

| Posted age | matched (n=478) | no_match (n=882) |
|---|---|---|
| ≤1 day (Today/Yesterday) | 18 (3.8%) | 19 (2.2%) |
| 2–7 days | 71 (14.9%) | 94 (10.7%) |
| 8–29 days | 389 (81.4%) | 769 (87.2%) |
| 30+ days | 0 | 1 |

**Verdict: the gap is ~87% structural, ≤13% lag.** No-card reqs are *not* systematically younger — they are
slightly *older*-skewed (87.2% vs 81.4% in the 8–29d bucket). Only 113/882 (12.8%) of no-match reqs are ≤7
days old, i.e. plausible cross-post lag; the other ~769 reqs have been sitting on Workday for over a week
without ever being surfaced by our LinkedIn query. Coverage does **not** meaningfully "improve over time" for
them under the current single-query index.

Caveats: (i) Workday `postedOn` labels are themselves unreliable — S8-D measured ~12.7% of postings having
their dates reset within 4 days, so the buckets are approximate; (ii) "structural" here means *not surfaced by
our query* — §c shows part of that structural share is recoverable by better indexing, the rest is genuine
non-cross-posting.

## (c) LinkedIn index-ceiling experiment (6 guest pages, 3 s apart)

Method: plain guest GET `https://www.linkedin.com/jobs/search/?keywords=…&location=…` with the repo's Chrome
UA (no f_WT/f_TPR/sortBy — default relevance order). The full search page embeds **60 cards/page** (vs 10 for
the `seeMoreJobPostings` API the adapter uses). Card ids diffed against the 752-id index; "pre-index" = card
`datetime` ≤ 2026-09-10 (the index date).

| Probe | Query | HTTP | cards | known | NEW ids | of which pre-index |
|---|---|---|---|---|---|---|
| A baseline | NVIDIA / United States | 200 | 60 | 38 | **22** | 12 (e.g. 4422081173 dated 08-23, 4449328459 08-27) |
| B keyword slice | NVIDIA software / United States | 200 | 60 | 27 | **33** | 30 |
| C location slice | NVIDIA / Santa Clara, California | 200 | 60 | 23 | **37** | 31 |

- Union of new ids across the 3 pages: **78 distinct** (pairwise overlap A∩B=1, A∩C=9, B∩C=4) → the index
  would grow 752 → **830 (+10.4%)** from three single pages.
- **All 78 new cards are company=NVIDIA** (0 non-NVIDIA among new cards on every page).
- 61/78 new ids carry posting dates **before** the 2026-09-10 index date → they existed when the index was
  built but the single query never served them. Only 17 were genuinely fresh (posted after 09-10).
- LinkedIn's own header claims **"10,000+ results"** for keywords=NVIDIA/US (that universe includes
  third-party jobs mentioning NVIDIA); guest pagination serves at most ~1,000 results per query.

**Ceiling verdict: YES — partitioning works.** The 752-card index is not "all NVIDIA jobs on LinkedIn"; it is
"what one relevance-ranked query served". Slicing by keyword/location surfaces new NVIDIA cards at a rate of
20–37 per 60-card page. The single-query exhaustion (meta `done=true` at offset 830) is a *query-serving*
ceiling, not a population ceiling.

## (d) Other public engagement sources — matrix

| Source | NVIDIA jobs? | Engagement metric exposed | Joinable by reqId? | Evidence | Verdict |
|---|---|---|---|---|---|
| **LinkedIn guest** | yes — 752 cards indexed, more behind slices (§c) | applicant bucket (25-floor/200-cap censored) | 8.6% of cards embed "Job Requisition ID"; title fallback for the rest | li_index/signals/CSV + probes A/B/C | **the only public applicant-count surface** |
| ZipRecruiter guest | unknown | historically "X people applied" on cards — **unverified here** | unknown | probe: HTTP **403** (bot challenge, 6 KB page) | blocked from this egress; needs headless transport (the S5/Netlify-puppeteer plan) — retest there |
| Glassdoor guest | — | applicant counts are login-walled | — | probe: HTTP **403** (Cloudflare, 241 KB challenge; S8-D hit the same) | dead from sandbox |
| HiringCafe | claims to mirror ATS boards w/ first-seen dates (recency oracle, **not** applicant counts) | no applicant metric | by ATS URL/reqId in principle | probes: hiring.cafe **308**→hiringcafe.com **403**, `/api/search`, `/api/jobs`, `/search` all 403; S8-D also 403 | blocked twice across two sessions — treat as dead for us |
| Indeed | yes (historically) | **none** — public applicant counts removed industry-wide | — | probe: HTTP **401** auth wall | no metric |
| Workday CXS itself | yes — system of record (1,360) | **none** | n/a | `details.jsonl` row = `{reqId, hiringOrg, info(jobPostingInfo), similarJobsCount}`; S8-D enumerated all 19 info fields — no viewCount/applyCount anywhere | no engagement data exists at the source |
| JSearch (RapidAPI) | — | — | — | `/search` 404s (S8-D, 5 calls); this task's 1 call to `/job-details` → **400 "Missing Job Id. The 'job_id' parameter is required"** (contract drift; job_ids were only discoverable via the dead /search) | **dead** — endpoint drift, unfixable without rediscovery |
| bebee / DOL H-1B (S8-D, no new calls) | bebee mirrors NVIDIA postings w/ dates; DOL = wage bands | neither measures engagement | bebee by URL; DOL by employer+title+state | S8-D probe ledger | useful *recency/wage* joins, not engagement |

**No alternative public source exposes applicant counts for NVIDIA reqs.** LinkedIn guest is a singleton.

## (e) The honest 100%-coverage verdict

Arithmetic:

- **Today: 478/1,360 = 35.1%** of reqs carry a LinkedIn applicant bucket.
- **+Partitioned indexing:** 3 probe pages → +78 cards (+10.4% index). A real slice matrix (≈6 keywords ×
  ≈8 locations, paginated toward the ~1,000/query guest cap) plausibly lands the index at ~900–1,100 cards;
  at the current 63.6% card→req consumption that is ~580–700 matched rows → **~43–51%**.
- **+Join-key fix** (reqId regex variants + location-aware title matching): card consumption 63.6% → ~75–80%
  → **+80–200 rows → ~50–59%**.
- **+Lag harvesting** (daily rolling re-index): converts ≤13% of the current 882-req gap (113 ≤7d-old reqs,
  plus churn ≈ +35 postings/3d per S8-D) over a rolling week → overlaps the above, adds maybe +50–110 rows.
- **Realistic ceiling: ~60–70% of reqs with a public engagement signal.**
- **The residual ~30–40% (≥400 reqs) is structurally unverifiable**: NVIDIA does not surface them on LinkedIn
  guest search (never cross-posted, or beyond guest serving limits), and no other public source exposes
  applicant counts for them. **100% coverage of *engagement* is impossible on public data.** 100% row coverage
  is only achievable by carrying a *different* signal family for the residual (DOL H-1B wage bands, Workday
  `similarJobsCount` — already captured, first-seen recency) — none of which measure applicant engagement.

## (f) Ranked recommendations (max 4)

1. **Partitioned LinkedIn re-index** in the li_index build (corroborate pass): replace the single
   `keywords="NVIDIA", location="United States"` pass with a slice matrix — keywords ∈ {NVIDIA, NVIDIA
   software, NVIDIA hardware, NVIDIA engineer, NVIDIA senior, NVIDIA intern} × locations ∈ {United States,
   Santa Clara CA, Austin TX, Seattle WA, Hillsboro OR, Durham NC, Westford MA, Redmond WA} (the card-location
   top-8 from li_index), ≤10 pages/slice, 3 s politeness, dedupe by `linkedin_job_id`, hard cap ~150
   requests/run. Evidence: §c (+78 ids / 3 pages, 61 pre-index). Est. impact: **478 → ~580–730 rows**.
2. **Daily rolling re-index on the board-watch cadence** (baseline slice × 10 pages/day + weekly full matrix):
   harvests the lag component (113 ≤7d no-match reqs + churn) *and* snapshots applicant counts over time
   (a curve per req, not one point — also pins LinkedIn repost resets per S8-D R3). Est: **+50–110 rows within
   7 days**, plus longitudinal signal at near-zero new infra.
3. **Join-key upgrades**: (a) in `linkedin_guest.py::_parse_req_id`, add variants — "Req ID:", "Requisition
   Number:", and a bare `\bJR\d{7,8}\b` token match (NVIDIA's req shape makes it high-precision) — to lift the
   8.6% reqId hit-rate; (b) in the corroborate title pass, make the greedy fallback location-aware (match card
   city against req `stateCodes`/`locations` before falling back) to safely consume cards for the 91 duplicated
   titles. Est: converts much of the 414 title matches to exact, card consumption 63.6% → ~75% → **+80–150 rows**.
4. **Metric honesty in CSV/docs**: keep `applicantLabel`, add an `applicantCensored` flag (floor "among first
   25" / cap "over 200"), never report mean applicant counts without the censoring note (median 31 vs mean 54
   is cap-skewed), and state coverage as "478/1,360 rows carry an LI applicant *bucket* (35.1%); realistic
   ceiling ~60–70%; residual structurally unverifiable" in report.txt/HANDOFF so downstream analysis doesn't
   treat 35.1% as a data-quality defect rather than a source-limit.

---
*Probe ledger: 6× LinkedIn guest search pages (A×2 for count/date extraction, B×2, C×2) — all HTTP 200, no
backoffs needed; ZipRecruiter 403; Glassdoor 403; hiring.cafe 308→403 (+3 endpoint 403s); Indeed 401; JSearch
/job-details 400 (1 call, key never printed). Offline analysis: li_index.jsonl, signals.jsonl, list.jsonl,
details.jsonl row 1, nvidia_us_fulltime.csv/report.txt — scripts kept outside the repo at
/home/z/my-project/scripts/ (s8b_*.py).*
