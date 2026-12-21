# FINDINGS — Job Recency / Days-on-Market / Repost Detection (S8-C, 2026-09-13)

> Research question (user): *"I want to check the job recency data — can we trust
> the official source (NVIDIA job board), or is there some way to check
> re-posting info elsewhere for the same role? Figure out the most we can do on
> job listing age — 'days on market' type info."*
>
> Data universe: NVIDIA US full-time board via official Workday CXS API —
> 1,360 reqIds dumped 2026-09-09 (`ingest/data/workday/nvidia_us_fulltime.*`),
> board-watch state at two git snapshots (2026-09-10, 2026-09-13).
> READ-ONLY research; no pipeline code changed. Probe scripts live outside the
> repo (`/home/z/my-project/scripts/s8c_*.py`).

---

## 0. TRUST VERDICT (the one-paragraph answer)

> **Can we trust NVIDIA's `startDate`? QUALIFIED — trust it as "date of the
> CURRENT posting epoch", NOT as "first posted".**
>
> - Within any single snapshot it is *internally perfect*: 1360/1360 rows carry
>   an ISO `startDate`, and the list-card `postedOn` label agrees with it
>   **100.0%** (1360/1360 exact bucket, incl. all 719 "30+ Days Ago" rows ≥31d).
>   Detail + label are reset *together*, so no single-shot audit can catch it.
> - Across time it is **rewritten routinely**: in a single 4-day observation
>   window (2026-09-09 → 09-13), **70 of 1,330 tracked reqIds (5.3%; 12.7% of
>   the 550 label-measurable rows) show posting-date resets**, incl. 9 roles
>   that went from "Posted 30+ Days Ago" to "Posted 2–4 Days Ago". **8/8 live
>   re-fetches of suspects confirmed the `startDate` field itself moved** — by
>   +4d up to **+244d** (JR2008226: 2026-01-09 → 2026-09-10). One control row
>   was unchanged.
> - External evidence agrees: of 478 LinkedIn-corroborated rows, **45 (9.4%)
>   have a LinkedIn posting date OLDER than Workday's `startDate`** (→ Workday
>   date was reset); 17 (3.6%) older by >7d. In the unbiased exact-reqId-join
>   subset (n=64), median divergence is **−1 day** (excellent) but 15/64
>   (23.4%) are LI-older and 10/64 (15.6%) by >7d — the worst by 94 days.
> - Repost history is even visible *inside* the official source: **151/1,360
>   rows (11.1%) carry a `-N` URL-slug suffix (max `-3`)** — Workday's own
>   slug-collision counter = number of prior postings of that requisition.

Practical consequence: "days on market" computed as `today − startDate` is a
**lower bound that is silently wrong ~1-in-8 postings at any moment**. The fix
is a reset detector (§7), which is cheap to build — the watch already collects
everything needed.

---

## 1. Detail payload field census (`nvidia_us_fulltime.details.jsonl`, 1,360 rows)

Script: `s8c_census.py`. Top-level keys: `reqId`, `info` (= raw
`jobPostingInfo`), `hiringOrg`, `similarJobsCount` — 100% each.

| field (under `info`) | % of rows | notes |
|---|---|---|
| id, title, jobDescription, location, postedOn, startDate, timeType, jobReqId, jobPostingId, jobPostingSiteId, country, canApply, posted, includeResumeParsing, jobRequisitionLocation, externalUrl, questionnaireId | **100%** (17 fields) | the known v2 set |
| additionalLocations | 37.4% (509) | only on multi-location jobs |
| **endDate** | **2.9% (39)** | ISO date, always in the future (2026-09-21…12-31) — application deadline |
| secondaryQuestionnaireId | 1.7% (23) | second questionnaire |

- **`startDate`: 1360/1360 = 100.0% coverage, always ISO `YYYY-MM-DD`** (no
  datetime, no timezone). Range **2026-01-09 … 2026-09-08** at the 09-09 dump.
- There is **no** `createDateTime` / `lastModified` / view-count field — CXS
  exposes exactly one date pair (`startDate`/`endDate`) plus the relative
  `postedOn` label. `posted` is a boolean (always true), not a date.
- **Age distribution at dump (ref 2026-09-09):** median 35d, mean 59.1d, max
  243d. Buckets: ≤3d: 63 · 4–7d: 139 · 8–14d: 192 · 15–30d: 247 · 31–60d: 262 ·
  61–90d: 137 · 91–180d: 217 · >180d: 103. (So ~8% of the board is >6 months
  old — the "stale postings" pool that periodically gets reset, see §4.)
- Bonus: **1337/1360 (98.3%) descriptions contain "applications … will be
  accepted at least until {Month D, YYYY}"** — a parseable application
  deadline; only 39 rows surface it as structured `endDate`. "Days left to
  apply" is derivable for ~all rows from text.

## 2. `postedOn` label × `startDate` cross-tab (list vs detail, same snapshot)

Script: `s8c_postedon_xtab.py`. List fetch 2026-09-09 07:24 UTC
(`list.jsonl`), details 09-09/09-10. Conservative parser
(Today=0, Yesterday=1, `N Days Ago`=N, `30+ Days Ago`=open ≥30).

- **Agreement: 1360/1360 = 100.0% exact-bucket** (and by construction ±1/±2d
  also 100%). **Zero mismatches beyond ±2 days.**
- The 719 open-bucket rows have actual ages min **31**, median **79**, max
  **243** — "30+ Days Ago" means ≥31d; no row violates it.
- Label semantics confirmed: `postedOn` = floor(age of `startDate`) computed
  against **Pacific Time calendar dates** (see §4 for the timezone proof).
- Label value gaps (no "Posted 25 Days Ago", only 2×"24 Days Ago", etc.) are
  posting-cadence artifacts, not parser issues.
- ⚠ The 100% figure is *within-snapshot* consistency — which is exactly what a
  reset preserves (label and date move together). Internal consistency is NOT
  evidence of first-posted truth; see §4.

## 3. LinkedIn cross-source divergence (`signals.jsonl` + CSV join)

Scripts: `s8c_linkedin_div.py`, `s8c_triangulate.py`.
752 LinkedIn cards indexed 2026-09-10 01:51 UTC (all `status=matched` at card
level), 1:1 greedy join → 478 reqIds matched (64 by exact reqId from the LI
description, 414 by title+date-proximity), 882 no_match.

Divergence = `LI_age − WD_age` at the 09-10 fetch (= `startDate −
linkedin_posted_date`; positive ⇒ LinkedIn OLDER ⇒ Workday reset).

| subset | n | median | \|div\|≤3 | LI older (>0) | LI older >7d |
|---|---|---|---|---|---|
| all matched | 478 | −20d | 159 (33.3%) | 45 (9.4%) | **17 (3.6%)** |
| **exact reqId join** | **64** | **−1d** | **52 (81.2%)** | **15 (23.4%)** | **10 (15.6%)** |
| title join | 414 | −23d | 107 (25.8%) | 30 (7.2%) | 7 (1.7%) |

- Negative divergence (LinkedIn younger) is the *normal* direction — NVIDIA
  cross-posts to LinkedIn after the Workday posting. The title-join tail
  (min −240d, 9 rows at exactly −240) is **match artifact**: fresh LI cards of
  high-volume titles (e.g. "Solutions Architect, Infrastructure") greedily
  assigned to old Workday reqs. Only the exact-reqId join is unbiased.
- The **repost-suspicious** headline cases (LI older by >7d, exact reqId join):
  JR1973423 (+136d), JR2019127 (+94d), JR2010985 (+84d), JR2021700 (+41d),
  JR2022446/JR2021465 (+28d), JR2022831 (+26d), JR2022377 (+25d), JR2014995
  (+14d), JR2020110 (+13d). All are senior/architect roles — the profile of
  evergreen requisitions that get refreshed.
- 3 of the top-10 (JR2019127, JR2022831, JR2022377) were independently
  confirmed by the watch time-series in §4 — different mechanism, same rows.

## 4. Watch time-series (git history of `board_watch/nvidia_us_fulltime.state.jsonl`)

Snapshots reconstructed via `git show <ref>:…` (script `s8c_watch_ts.py`):

| snapshot | commit | rows | labels basis (PT) |
|---|---|---|---|
| seed+legs 1–2 | c271b48 (09-10 02:34Z) | 1,363 | 09-09 |
| leg 3 | f337cb1 (09-10 03:12Z) | 1,362 | 09-09 |
| today's round | c99d632 (09-13 10:35Z) | 1,395 | 09-13 |

1,330 reqIds present in both f337cb1 and c99d632 (65 added, 32 removed).

**Label movement over the window (4 label-days, PT):**
- 516 exact-bucket rows advanced **+4** (the expected value — proof the labels
  are computed against *Pacific* dates: 03:12Z run = PT 09-09, 10:35Z run = PT
  09-13; a UTC assumption would mispredict +3 and flag 516 normal rows).
- 760 rows stayed "30+ Days Ago" (open bucket — correct).
- **28 rows DECREASED** (e.g. "Posted 23 Days Ago" → "Posted 2 Days Ago";
  "Posted 30+ Days Ago" → "Posted 3 Days Ago" ×8; worst: −21 bucket).
- **25 rows STALLED** (delta 0 over 4 label-days — their posting date moved
  forward by exactly the window).
- 1 row advanced +1 (partial reset / boundary).

**Combined vs the 09-09 dump baseline (implied posting date vs `startDate`,
script `s8c_final_stats.py`): 70 reqIds with reset evidence** — 60
exact-bucket resets (implied date ≥ startDate+4d), 9 "30+→fresh", 1
label-regress. Magnitudes: +4d…+244d (top: JR2008226 +244, JR2011649 +232,
JR2016696 +141, JR2017169 +132, JR2019791 +81, JR2020429 +69, JR2020916 +42).
Of the 550 seed rows whose 09-13 label is an exact bucket (measurable),
**12.7% reset in 4 days**; the 760 rows still in the 30+ bucket are censored
(unmeasurable by labels — the detector's known blind spot).
9 of the 70 are independently corroborated by LinkedIn-older (§3); 10 carry a
slug suffix (§4b).

**LIVE VERIFICATION (10 CXS detail GETs, 2026-09-13 10:45–10:47Z, 2s apart,
script `s8c_live_verify.py`):**

| reqId | old startDate | new startDate | move | also evidenced by |
|---|---|---|---|---|
| JR2019127 | 2026-09-08 | **2026-09-12** | +4d | LI +94d; label stall |
| JR2008226 | 2026-01-09 | **2026-09-10** | **+244d** | 30+→3d label |
| JR2016696 | 2026-04-22 | 2026-09-10 | +141d | 30+→3d label |
| JR2017846 | 2026-08-17 | 2026-09-11 | +25d | 23d→2d label; bebee mirror dated Sep 3 |
| JR2020321 | 2026-09-06 | 2026-09-12 | +6d | LI +7d |
| JR2019010 | 2026-09-06 | 2026-09-12 | +6d | LI +11d |
| JR1997186 | 2026-09-08 | 2026-09-12 | +4d | label stall; LI +2d |
| JR2019870 | 2026-09-06 | 2026-09-12 | +6d | 3d→Yesterday label |
| JR2023969 (control) | 2026-09-08 | **2026-09-08** | **0** | clean +4 label advance |

8/8 suspects confirmed, control clean. Reset events cluster on 09-09…09-12 —
NVIDIA (or its Workday admins) refresh postings in batches, roughly weekly
(shift histogram: +6/+7 dominate, plus a bulk "30+→fresh" batch).

### 4b. Bonus discovery — the URL-slug repost counter (official source, zero cost)

`externalPath` sometimes ends `…_JR####-N`: Workday appends `-1, -2, -3…` when
a requisition's slug collides — i.e. **when the same requisition is re-posted**
(slug reused). In the 09-09 list: **151/1,360 rows (11.1%)** carry a suffix
(148×`-1`, 2×`-2`, 1×`-3` — `Applied-AI-Engineer_JR2018179-3`, 4th posting).
The list-card `reqId` stays clean (`JR2018179`), so the watch's join key is
stable — only the URL betrays history. Rate is flat ~10–13% across
requisition-number cohorts (slightly higher 21–22% for the newest cohorts);
suffix rows skew young-ish (median age 30d vs 35d; 21% ≤7d vs 14%) — they are
the recently-refreshed population. Mild enrichment in the evidence sets
(label-reset rows: 14% suffixed vs 11.1% base) → an *independent, weakly
correlated* signal that catches pre-window history the label detector can't.
Caveat: it's a conservative lower bound (reposts with a changed title get a
different slug, no suffix). 4 of the 65 new-on-09-13 postings arrived with
suffixes (`JR2018178-3` etc.) — fresh reposts on day one of observation.

Also noted (P3, adjacent): CSV column `reqYear` (JR2022xxxx→"2022") is a
mislabel — requisition numbers JR1966xxx…JR2025xxx are a sequential counter
(~60k span), not calendar years. Fine as a monotone age proxy, wrong as a year.

## 5. Wayback Machine probe — verdict: UNREACHABLE from this sandbox (unresolved)

- `http(s)://web.archive.org/cdx/search/cdx?url=nvidia.wd5.myworkdayjobs.com*…`
  and the availability API: **TCP connect timeout** on all 4 attempts (15–25s
  each, 2–10s backoffs; archive.org resolves 207.241.224.2 but no SYN-ACK).
  This is sandbox egress, not a Wayback property — Google/Bing/CXS all work.
- Search-engine workaround (`site:web.archive.org nvidia.wd5.myworkdayjobs.com`,
  via the z-ai web_search backend): **zero indexed archive snapshots** of the
  Workday host (and no useful `nvidia.com jobs` snapshots either).
- **Expected value if reachable: LOW-to-MODERATE.** The board is a JS SPA
  (myworkdayjobs.com serves an app shell; per-job content comes from
  POST/JSON CXS calls that crawlers don't archive), so even present snapshots
  would mostly be empty shells. The *checkable* targets would be
  `jobs.nvidia.com` job pages (server-rendered mirror, §6) and
  `careers.nvidia.com` redirects. **Action: re-run the CDX probe from the GHA
  runner** (different egress) as a one-off ≤50-request job before investing
  further; treat Wayback as "nice-to-have oracle", not a dependency.

## 6. Additional external age evidence (probes, all with ≥2–4s sleeps)

| probe | method | result | verdict |
|---|---|---|---|
| Google-style index (z-ai web_search backend, 9 queries, 1×429 → backed off 10s) | `site:nvidia.wd5.myworkdayjobs.com JR#####` | **WORKS.** Indexed job pages with per-result dates: JR2019127 → "Sep 3, 2026"; JR2023969 → "Sep 8, 2026" + snippet leaks the live `postedOn` label ("5 days ago"). Reveals mirror hosts (jobs.nvidia.com, bebee.com). | Usable as a *weak* oracle: index date = crawl date (upper bound on existence — JR2019127 existed Sep 3, before its reset startDate of Sep 12). No first-seen guarantee; snippet labels only sometimes present. |
| Bing direct | `curl` + browser UA | Geo-junk SERP (Chinese bilibili results, site: ignored) — sandbox egress/geo problem | **NOT usable from sandbox** |
| `jobs.nvidia.com` | curl | LIVE (200, "Careers at NVIDIA Corporation"), SEO mirror of postings; job pages indexed by search engines; apply/login links point back to `nvidia.wd5.myworkdayjobs.com`; **no `/sitemap.xml`** (404) → no lastmod oracle | Mirror without first-seen dates; its indexed pages do feed the search-date oracle above. A deeper probe (its search API) is future work. |
| HiringCafe | curl | **403 bot-blocked** | Not assessable from sandbox |
| bebee.com (aggregator) | via search results | Mirrors NVIDIA postings **with mirror dates**: JR2017846 shown as "Sep 3, 2026 — US, MA, Westford. Full time. JR 2017846" — 8 days *before* its reset startDate 2026-09-11 | Aggregator mirrors + their dates = another weak "existed-before" oracle; no API probed (scope) |

Net: the best external oracles available today are **(1) LinkedIn posted dates
(already pipelined, reqId-join), (2) search-index dates** (Google-style backend,
per-reqId, cheap), (3) URL-slug suffix (official, free). Wayback pending
network; aggregators are scrape-heavy for marginal gain.

---

## 7. DESIGN — maximal days-on-market + repost system (rules ready to implement)

No code changed in this task; everything below is specified against the current
`gha_board_watch.py` / `board_dump.py` / state-schema shapes.

### 7.1 Where days-on-market lives

- **CSV (user-facing, board_dump finish phase):** keep `postingAgeDays`
  (current-epoch age = `dumpDate − startDate`) and ADD:
  - `daysOnMarket` — best estimate of true listing age (7.2)
  - `daysOnMarketBasis` — `startDate | startDate+history | linkedin | slugSuffix | mixed`
  - `censored` — bool: true when the only lower-bound evidence is watch start
    or an already-reset startDate (i.e. role may be older)
  - `repostCount` — slug suffix N + observed resets (7.3)
  - `lastResetDate` — most recent observed posting-date reset
  - `applicationDeadline` / `daysLeftToApply` — parse "accepted at least
    until {date}" (98.3% coverage) or structured `endDate` (39 rows)
- **Watch state (per reqId):** ADD `implied_post_date` (date; computed at run
  time — kills all timezone ambiguity, §7.4), `prev_startDate`,
  `startDate_first` (earliest ever seen), `repost_count`, `last_reset`. All
  additive → old state files remain readable (last-line-wins rewrite handles it).
- **New event log `ingest/data/board_watch/{label}.reposts.jsonl`**
  (append-only, one line per detected/confirmed event):
  `{reqId, detected_at, kind, old_post_date, new_post_date, magnitude_days,
  evidence: [label|detail|linkedin|slug], confirmed: bool}`. Appending an
  event log instead of only mutating state keeps the time series queryable
  without git archaeology (and survives the compaction rewrite).

### 7.2 daysOnMarket computation

```
earliest_evidence(reqId) = min(
    all startDate values ever observed for reqId   # state.startDate_first + history
  , linkedin_posted_date                            # ONLY if matchMethod == "reqId"
  , first_seen − 1                                  # watch start lower bound
)
daysOnMarket  = snapshot_date − earliest_evidence
censored      = (no pre-watch evidence) OR (startDate was already reset before
                first observation and no LI/slug evidence exists)
```
- Roles first seen at the 2026-09-09 seed have `first_seen=2026-09-09` as a
  **LOWER bound only** (documented boundary; all 1,360 seed rows carry a
  startDate, but any of them may already have been reset pre-watch — the slug
  suffix shows 11.1% certainly were, at least once).
- LinkedIn title-join dates must NOT feed `earliest_evidence` (match artifacts
  §3); reqId-join only.

### 7.3 Repost detector — exact rules

**R1. Label-implied posting-date regression (primary; list-only, $0 cost).**
At each watch run, for every reqId, compute
`implied_post_date = PT_date_of_run − bucket(last_postedOn)` where
`PT_date_of_run = run_ts.astimezone(ZoneInfo("America/Los_Angeles")).date()`
and bucket = conservative parse (Today=0 / Yesterday=1 / `N Days Ago`=N /
`30+ Days Ago` = OPEN, no number). Compare with previous run's stored
`implied_post_date`:
- **Flag when new_implied > old_implied + 1 day** (the +1 absorbs boundary
  rounding). Never compare raw label strings.
- Conservative parser requirements (FP guards):
  - `"Posted 30 Days Ago" → "Posted 30+ Days Ago"` is NORMAL AGING (bucket
    30 closed → open ≥30) — never a regression; only the *implied date* moves
    (+0). Conversely `30+ → exact ≤30` is a **regression by definition**
    (implied date jumps forward ≥1d) — the 9 headline cases.
  - Open bucket contributes no numeric comparison; rows in `30+` are *censored*
    for R1 (760/1,330 today) — their resets are caught by R2/R3/R4 or when
    they exit the bucket downward (impossible without a reset).
  - Unparseable label ⇒ skip row, never guess.
- Expected yield (measured): ~1.5–3 flags/day at current churn (70 flags over
  4 days incl. the censored-batch day; steady-state is the +4/+6/+7 weekly
  refresh tail).

**R2. `startDate` movement on detail refresh (confirmation + measurement).**
For R1-flagged reqIds (and for the `enrich_new` set), fetch detail (bounded,
reuse existing 40/run cap):
- `new_startDate > stored startDate` ⇒ **confirmed repost event**; magnitude =
  delta. Record old→new in `reposts.jsonl`, update `prev_startDate`,
  `startDate_first` stays, `last_reset = run date`.
- `new_startDate < stored` ⇒ should never happen (data bug — log loudly).
- This is the *only* rule that measures magnitude exactly; R1 only bounds it
  from below by the inter-run gap.

**R3. LinkedIn divergence heuristic (corroboration layer).**
During `corroborate_new` / lag-pass re-corroboration, when a card joins by
exact reqId:
- `linkedin_posted_date < current startDate − 7d` ⇒ flag
  `kind=linkedin_older` (role advertised elsewhere before Workday's current
  epoch; empirically 15.6% of reqId-joined rows).
- `linkedin_posted_date ≥ startDate` (younger or equal) ⇒ normal cross-post
  lag — record but do not flag.
- Title-join divergences: **never flag** (artifact-contaminated §3) — at most
  a weak secondary vote when the same reqId is already R1-flagged.

**R4. Slug-suffix counter (historical, free).**
On every list fetch, extract `_(JR\d+)(?:-(\d+))?$` from `externalPath`:
- suffix appears or increases across runs ⇒ repost event (kind=slug, magnitude
  unknown);
- suffix ≥1 on a "new" reqId ⇒ not genuinely first-posted — mark
  `repost_count ≥ N`, set `censored=true` for daysOnMarket purposes (the true
  first post predates the watch).
- Note: watch's `new` detection is unaffected (join key is the clean reqId) —
  only semantics of "new" change in the digest ("NEW (3rd posting)" badge).

**Alert integration** (existing digest + `alerts.log`): add a `REPOSTED`
section after NEW/GONE: `REPOSTED Senior Embedded Software Engineer, DPU
(JR2017846) — was 23d on market, startDate reset 2026-08-17 → 2026-09-11 (+25d,
confirmed)`. Dedupe on (reqId, new startDate). R1-only (unconfirmed) events
reported as `SUSPECTED REPOST` until R2 confirms; cap the section at ~10
lines + "… and N more (reposts.jsonl)" like the NEW section. Existing
fail-loudly/concurrency/budget guards untouched — R2 reuses the enrich budget
pool, R1/R4 are pure list post-processing (no extra requests).

### 7.4 Timezone rule (the subtle one — verified empirically)

`postedOn` labels are computed by Workday against **Pacific calendar dates**
(proof: 516/516 normal rows advanced exactly +4 buckets over a 3.31-day UTC gap
between a 03:12Z run (PT 09-09) and a 10:35Z run (PT 09-13); live 10:45Z
re-fetch of the control matched PT-date arithmetic). The production cron runs
06:45Z — *always before PT midnight rollover* — so `run_date(UTC) − label` is
off by exactly 1 day every single day. Therefore: **never derive implied dates
from UTC run dates or commit dates; convert run_ts to America/Los_Angeles
first** (stdlib `zoneinfo`, no new dep), or better — store
`implied_post_date` computed once at run time (7.1) so downstream analysis
never re-derives it.

### 7.5 Censoring & semantics documentation (to be mirrored into SKILL/§14 when implemented)

- `postingAgeDays` = age of the *current posting epoch* (what the board claims).
- `daysOnMarket` = best-estimate true age from all evidence; `censored=true`
  means "at least this old".
- Watch start 2026-09-09 is a hard lower bound for all seed rows; resets that
  happened before it are invisible except via slug suffix (certain, un-dated)
  and LinkedIn reqId-join dates (dated, partial coverage).
- 30+ open bucket rows are label-censored for R1 between resets.

---

## 8. Ranked implementation list

1. **P1 — R1 label-regression detector in the watch** (+ `implied_post_date`
   in state, + `reposts.jsonl`, + REPOSTED alert section). Pure list-data
   post-processing, no new requests, catches the 12.7%-per-4-days reset class
   the day it happens. ~60–80 lines + tests (fixtures: the exact strings from
   §4, incl. the 30→30+ non-regression and the −21 regression).
2. **P1 — R2 confirmation fetch + state schema extension** (bounded detail
   re-fetch for flagged rows; `prev_startDate`, `startDate_first`,
   `repost_count`, `last_reset`). Converts suspicions into measured events
   (magnitudes like +244d) and gives daysOnMarket its history backbone.
3. **P2 — CSV v2.1 columns** (`daysOnMarket`, `daysOnMarketBasis`, `censored`,
   `repostCount`, `lastResetDate`, `applicationDeadline`, `daysLeftToApply`).
   User-visible payoff; deadline parsing covers 98.3% of rows from description
   text + 39 structured `endDate`.
4. **P2 — R3 LinkedIn reqId-join divergence flag** in corroborate (one
   comparison + status field; data already flows through the join).
5. **P3 — R4 slug-suffix counter** (regex on `externalPath`, state field,
   "Nth posting" badge in the NEW digest).
6. **P3 — Wayback CDX probe from the GHA runner** (workflow_dispatch one-off,
   ≤50 requests, sleep 2s): density check on `jobs.nvidia.com/*` and
   `careers.nvidia.com/*`; only escalate to a real oracle if density is
   non-trivial. Do NOT build on it until measured.
7. **P3 — git-history analyzer** (`scripts/analyze_reposts.py`, read-only):
   walk `git log -p --follow` of the state file to backfill events from
   pre-detector history (the manual method used in §4, generalized).
8. **P3 — docs**: fix `reqYear` mislabel (sequential counter, not years);
   document the PT timezone label rule and censoring boundaries in SKILL §14.

---

## 9. Evidence & reproduction

- Local analyses (scripts outside the repo): `s8c_census.py`,
  `s8c_postedon_xtab.py`, `s8c_linkedin_div.py`, `s8c_watch_ts.py`,
  `s8c_triangulate.py`, `s8c_slug_suffix.py`, `s8c_suffix.py`,
  `s8c_final_stats.py` in `/home/z/my-project/scripts/`.
- Live network probes: 10 CXS detail GETs (2026-09-13 10:45Z, official API,
  read-only, 2s spacing) — results in `/home/z/my-project/scripts/s8c_live_verify.json`;
  9 web-search queries via z-ai backend; 4 Wayback attempts (all TCP-timeout);
  direct curls to bing.com / jobs.nvidia.com / hiringcafe.com / bebee search
  result. No credentials used or exposed.
- Primary data cited: `ingest/data/workday/nvidia_us_fulltime.{list,details,
  signals}.jsonl`, `nvidia_us_fulltime.csv` (31 cols), `li_index.meta.json`,
  `ingest/data/board_watch/nvidia_us_fulltime.{state.jsonl,alerts.log,
  newposts.jsonl}`, git refs c271b48 / f337cb1 / c99d632.
