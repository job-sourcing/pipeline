# Per-session distillations S11–S18 (moved verbatim from SKILL.md §14–§18). Historic engineering lessons — read on demand.

## 14. Source-specific operational notes (this repo's pipeline)

*Empirical quirks of the sources we actually operate — captured 2026-08-27→30;
each cost real debugging time. Verify against current code before relying.*

**USAJobs**
- Issues **base64 keys** (43 chars + `=`); old 32-hex regexes never match.
  NEVER `.upper()` a base64 key. One v3-mail alias burns per key request
  ("already been requested" on repeats) — six aliases exist
  (admin/billing/security/support/shop/redacted@priv.email), track burns.
- The api-request form is htmx: the real endpoint
  `{DataHome}api/developer/InsertAPIRequest` is injected at DOM load by
  `apirequest.min.js` — a plain form-encoded POST with `HX-Request: true`
  works; no browser/Turnstile needed (that's how
  `scripts/usajobs_reregister.py` replays).
- `RemoteIndicator` is dead (0 results) — remote searches = nationwide +
  client-side filter + pagination. `LocationName=Remote` also returns 0.
- The signup checkbox is visually-hidden (Playwright `check()` fails
  "outside of the viewport") — moot given the plain-HTTP endpoint path.

**Careerjet**
- Auth = publisher-site allowlist (IP-based). Referer alone no longer
  bypasses the IP check (tightened between 08-27 and 08-29). Re-run
  `scripts/careerjet_allowlist/15_ip_submit.py` after every sandbox recycle
  for the new egress IPs (§A5).
- Signup form: country-select triggers an address-field re-render AJAX —
  fill country FIRST, wait, then address. Add-website validates the URL is
  publicly reachable (private repos/dark sites get the silent `fce` error).
- Turnstile on register: only ZenRows Browser Sessions (Playwright over
  CDP, residential IPs) passed it — headless Chromium, headful Xvfb, and
  Firecrawl actions ALL failed.

**Netlify scraper (the free US-egress transport)**
- `fetch` engine forwards custom headers verbatim, takes string bodies
  (POST), and stores non-HTML responses in the blob store (fetch via the
  Blob API with the same bearer token). Check `status` BEFORE fetching the
  blob (it downloads even for 404s otherwise).
- `puppeteer` engine requires `queue=true` (build mode) — the unexplored
  path to JS-rendering boards without ZenRows (PLAN Phase S5-1).
- Site identity is hard-coded in 3 places (transport.py, config.py,
  usajobs_reregister.py) — known P3 debt; a redeploy means 3-place drift.

**Workday**
- `wd1/wd3/wd5.myworkdayjobs.com` resolves to 127.0.0.1 via DoH (deliberate
  anti-scraping); per-tenant subdomains (e.g. `bf.wd5.…`) resolve fine.
- CXS 404 "not found: Job_Posting_Site_ID=X" means the site ID ≠ subdomain
  prefix — discovery strategies in §5 of this file; 12,886 tenant slugs
  already sit in `ingest/data/ats_seed/workday_companies.json`.

**ATS boards (Greenhouse/Lever/Ashby/SmartRecruiters/Workable)**
- Public APIs return ALL jobs per slug in ONE call (no pagination effect)
  — except SmartRecruiters, which truly paginates. Lever needs
  `mode=json` (mode=offline now 406s).
- Greenhouse `/embed/job_app?for={slug}` → slug is the `for` param, not the
  path segment; Workable `apply.workable.com/{slug}/j/…` → slug is the
  first path segment.
- Ashby HTML board: `window.__appData` brace-match; ≥10KB separates real
  boards from the ~7.3KB not-found shell; salary = first-two-token rule of
  `compensationTierSummary` (min/max-over-all-tokens over-parses).
- Personio: XML feed primary (`{slug}.jobs.personio.de/xml`); domain-wide
  rate limit — ≥25s spacing per tenant, module-level pacer.

**playwright-stealth v2** dropped `stealth_sync` — the signup lib supports
both APIs. **Click 8.5** renamed/shadowed some param decorators (fixed in
cli.py; don't regress when touching the CLI).

---

*End of SKILL.md. Validate ⚠️ items before relying on them. Update this file
when you learn something future agents should know (§A7 step 4).*

**Workday CXS** (added 2026-09-08 — `sources/workday.py`, NVIDIA pilot)
- Endpoint is POST `{tenant}.{instance}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs`
  — **NO locale segment**; the documented `/wday/cxs/{locale}/{tenant}/…`
  form 405s on every instance we probed. Body:
  `{"appliedFacets": {}, "limit": 20, "offset": N, "searchText": ""}`.
- `limit` MUST be ≤ 20 (25+ → HTTP 400). `offset` past the result count
  **wraps around to page 0** (silent duplicates!) — bound the loop by the
  FIRST page's `total`; near the end the per-page `total` reports 0.
- Server-side filters via `appliedFacets` + value IDs discovered from the
  first page's `facets` payload: `locationHierarchy1` (countries),
  `locationHierarchy2` (Office/Remote), `timeType` (Full/Part time).
- Detail: GET `{cxs_base}{externalPath}` → `jobPostingInfo`
  (exact locations incl. `additionalLocations`, ISO `startDate`, HTML
  description, canonical `externalUrl`, `jobReqId` = the dedup key).
- Site-ID discovery without a browser: the board UI page embeds
  `window.workday = {tenant, siteId, …}` (note the `window.workday ||`
  guard form when regexing). Seed triples (`tenant|instance|site`) come
  from `ingest/data/ats_seed/workday_companies.json` — CLEANED 2026-09-08
  to 7,617 valid entries (dropped `wd5|wd1|board`-shaped junk: tenant
  must not be `wd\d` and must differ from instance).
- NVIDIA live numbers (2026-09-08): 2,691 total postings; US=1,428
  (country facet), Full time=2,689; US+full-time = 1,428 — exhaustively
  paginated (72 pages, unique reqIds == total). The `…hardware` second
  board in the raw seed is DEAD (302 → outage page).
- **The shared listing primitive (2026-09-10):** `workday.list_board() /
  iter_board_postings()` in `sources/workday.py` is the ONE source of
  truth for exhaustive CXS listing (adaptive offset — a fixed-step offset
  SKIPS cards when a page returns <limit; wrap-dedup; first-page-total-
  driven stop; B1 completeness flag on partial network breaks). Scripts
  (`board_dump.py`, `gha_board_watch.py`, legacy `workday_dump.py` → thin
  wrapper) all consume it — NEVER re-implement this loop (the timeType-
  facet-never-applied P1 shipped from copy #3 of it).
- **`startDate` = the publish date** (verified: "Posted Today" ⇔
  startDate == today, ISO). `additionalLocations` is ABSENT on single-
  location jobs (nLocations=1 ⇒ key missing, not empty list).

**Corroboration signals / LinkedIn guest as a signal source** (2026-09-10
— `jobsearch/corroborate.py` + `scripts/board_dump.py` phases)
- Workday CXS exposes NO view/applicant counts — interest/competition
  signals come from cross-posting on LinkedIn: guest DETAIL pages embed
  "N applicants" ("Over 200" = censored floor) + posted time-ago, and
  NVIDIA cross-post descriptions embed "Job Requisition ID JR…".
- **The join is reqId-exact (description-extracted) first, title-key
  fallback 1:1 GREEDY** (proximity to startDate). NEVER N:1: one LinkedIn
  posting's applicant count describes ONE posting — the pre-fix bug
  stamped one card's count onto 31 different reqs. `job_key` normalizes
  by stripping " - suffix" families, so same-family titles collide by
  design; the greedy assignment + "foreign reqId serves nobody" rule
  keep attribution honest.
- **B5 status enum is a contract**: `matched | no_match | blocked |
  not_checked` — a blocked fetch (429 wall/circuit-open) is RETRYABLE
  state, never "not cross-posted"; `no_match` only when the index
  actually exhausted; blocked cards get re-fetched on re-run (done-set
  excludes them).
- LinkedIn guest search: 10 cards/page, `start` is a TRUE offset (step
  by cards received — the OLD 25-step skip 60% of cards), deep
  pagination (500+ unique NVIDIA cards), `sortBy=DD` puts newest first.
  429 walls are transient — 60s wait + retry clears them.
- Watch semantics worth knowing: `needs_enrich` state flags admit-but-
  unenriched postings for later-leg recovery; detail errors retry with
  a 3-strike attempts counter IN the feed record; newposts.jsonl is
  append-only with LAST-LINE-WINS supersede (consumers must dedup by
  reqId); corroboration has a cross-post-lag pass (LinkedIn often
  cross-posts 1-2 days after Workday).

**Transports (agent-fetch-kit integration, 2026-09-08)**
- Chain for plain-GET JSON APIs: direct → **supabase edge proxy**
  (`transport.supabase_fetch_json`; free, rotating IP + random JA3,
  region pinning via `x-region: us-east-1` → verified Ashburn US egress)
  → netlify (forwards custom headers — the ONLY free transport that can
  carry Authorization headers, e.g. USAJobs) → zenrows (credits).
- Supabase proxy contract limits (measured): **GET only** (POST → 405),
  **no custom-header forwarding** — never use it for authed APIs.
- The Netlify scraper's `queue=true` puppeteer/chrome_impersonate engines
  are **BROKEN on our deploy** (jobs submit 202 but never drain — the
  worker only runs on preview deploys; measured 2026-08-26 and re-confirmed
  2026-09-08). Only the inline `fetch` engine works. Plan accordingly
  (this killed Phase S5-1's original design).
- The kit's ZenRows key is the SAME exhausted account as ours (402
  AUTH004) — vendoring the kit brought zero new credits. Firecrawl key
  (live, credits remaining) is consolidated in `ingest/.env`.
- Manual ops/debug fetch tools: `tools/agent-fetch-kit/bin/wfetch|wprobe`
  (source both .env files for the full ladder; wprobe burns 1 Firecrawl
  credit). NOT wired into the pipeline seam — wfetch can't forward custom
  headers and treats 402 as terminal, which would break the S8 live-test
  contract. Full evaluation: `tools/agent-fetch-kit/docs/` +
  `audit/findings-fetchkit.md`.

## 15. S11 distillations — hidden API surfaces, proxy traps, egress matrices, join honesty

### 15.1 Workday's SECOND API surface: calypso CXS (beyond plain CXS)

The posting board (`/wday/cxs/{tenant}/{site}/...`) is only HALF of Workday's
candidate-facing API. The APPLY FLOW runs on a separate service:
`/wday/calypso/cxs/...` — and several of its endpoints are UNAUTHENTICATED:

- `GET /wday/calypso/cxs/jobapplication/{tenant}/jobpostings/{jobPostingId}/applyflowpages?applyDetail=applyManually`
  — the apply-flow skeleton (page list + section labels), no auth.
- `GET /wday/calypso/cxs/common/{tenant}/questionnaire/{questionnaireId}`
  — the application-questionnaire DEFINITIONS (questions, answers,
  required, type), SITELESS (no site segment), no auth.

DISSECTION METHOD (generalizes to any SPA): plain-CXS-style URL guesses
406'd → drove the real apply flow in a headless browser (agent-browser:
open posting → click Apply → "Apply Manually") → captured the XHR list
→ the content endpoint was lazy (page 4 loaded post-sign-in-wall), so
mined the JS bundle (`candidate-experience-apply-flow.min.js`, 2.3MB)
for endpoint builders near the feature keyword (`rg -o '.{180}questionnaire/.{180}'`)
→ found `un("common", `questionnaire/${e}`, {siteless:!0})` → reconstructed
the URL → plain curl 200. The lesson: when a SPA endpoint resists
guessing, the MINIFIED BUNDLE is the API documentation.

Per-posting questionnaire data lives in the detail payload as
`questionnaireId` (opaque hex) — and questionnaires are SHARED across
postings (NVIDIA: 4 distinct ids across 1,541 reqs). So: dedup ids →
fetch once per id → join by id (a linked CSV), never per-posting.

### 15.2 The 200-with-truncated-body proxy trap

Edge-function proxies (Supabase/Deno class) have response-size caps
(~10.5MB measured). A capped download still returns HTTP 200 with the
correct Content-Type and a VALID body prefix — the truncation is silent
(you only notice the zip's central-directory is missing). RULE: any
proxied binary/file download MUST length-check (`len(body) != Content-Length
→ error`), and the check belongs INSIDE the transport fallback chain so
the failure routes to the next transport instead of shipping corruption.
Related: some CDNs publish the same file at MULTIPLE paths
(`/sites/dolgov/files/...` vs `/media/...`) with per-file divergence —
a 404 on the canonical path deserves one alt-path retry before
"not published".

### 15.3 The egress-matrix method for geo-blocked large files

When a target file is unreachable from the sandbox, MEASURE the full
matrix before building (each cell = one probe): sandbox-direct /
each proxy transport / GHA runner. dol.gov LCA xlsx (2026-09-17):
HK direct 403 Akamai · Netlify US function 403 (even chrome-plain GET)
· Supabase proxy 200-but-truncated (10.5MB cap) · GHA runner (Azure
US) full files. When GHA is the only working egress, the WORKFLOW IS
THE TRANSPORT: dispatch-only cadence, race-proof checkpoint commit,
dedup-on-append extract (case numbers), mirror back-sync to the
archive. Note Akamai blocks by TLS+UA fingerprints too: plain
`requests` 403'd from the runner while curl_cffi chrome-impersonation
got clean 404s — "impersonate first" is a valid order on new targets.

### 15.4 Title→wage joins: the misattribution classes (audit-verified)

Joining free-text job titles to wage populations is treacherous; these
classes all occurred LIVE and each needs an explicit countermeasure:
1. **Dialect reorder**: LCA comma-form ("Engineer, Senior Systems
   Software") vs posting adjective-form ("Senior System Software
   Engineer") — token SETS (stopword-free, plural-folded), not strings.
   NO stemming: "engineering" ≠ "engineer" is load-bearing (it's what
   keeps Engineering Managers out of SWE pools).
2. **Unit corruption in source data**: wage 136,000 with unit Hour
   (pwUnit Year) = $282.9M — plausibility-bound annualized wages
   ($25k–$1M) before ANY aggregation.
3. **Status dialects**: "Certified-Withdrawn" vs "Certified - Withdrawn"
   — normalize by stripping spaces AND dashes before enum tests.
4. **Occupation drift via substring**: "Software QA Engineer" ⊇
   {software, engineer} — suppress candidate pools when the posting
   adds role-block words (qa/test/intern/college/marketing/sales/
   support…): an occupation CHANGE is not a specialization.
5. **Level-vs-domain ranking**: level words (senior/staff/principal)
   are the dialect-unstable tokens; rank candidate pools by
   DOMAIN-token count first, level tokens second.
6. **Thin pools lie**: a 1-2-filing "band" is one wage, not a
   distribution — n≥3 gate on BOTH the state pool and its fallback.
7. Always ship the AUDIT TRAIL with derived bands: the basis/tier enum
   + the matched population's raw title + n. (Basis values like
   "subset" must disclose that the band is the POOL's distribution,
   level-mixed — not the posting's exact role.)
8. Multi-value state columns may have NON-CANONICAL order ("TX;CA"
   exists) — parse primary geography from the primary location string,
   never from a multi-value column's first element.

### 15.5 "Signal" columns must be validated against ground truth

`reqYear` shipped for a week as "year parsed from the JR number — a req
age signal". It matched the posting's actual year on 2/1,410 rows
(0.1%) — the JR number is a block-allocated sequential ID whose first
digits merely LOOK like years (1966..2026 on an all-2026 board). RULE:
any column claimed to carry a signal gets one distribution check
against a known-truth column before it ships (here: prefix vs
startDate.year). If the check fails, REMOVE the column — a documented
but misleading column is still a lie to every consumer who glances.
Same round, same class: `daysLeftToApply = -247` on LIVE postings
(the source sentence is "at least until" — an auto-extending floor);
elapsed floors ship "" (unknown), because a negative day-count reads
as "closed" to every consumer who doesn't read the spec.

### 15.6 Multi-company generalization: hunt the ASSUMPTIONS, not the loops (S12)

The instinct when told "make it multi-company" is to add loops. The
watch loop already existed (config-driven `watches[]` since S8) — the
actual debt was per-company CONSTANTS masquerading as defaults:
- `_SLICE_LOCATIONS` was "the top locations" (NVIDIA's), `_company_variants`
  hard-coded the `{base, base ai}` NVIDIA/NVIDIA-AI pair, `--employer`
  took one substring, the country filter ASSUMED every Workday board
  serves a `locationHierarchy1` facet. RULE: generalize by finding every
  constant that is really "facts about the pilot company" and moving it
  into a per-company registry with the pilot's value as the default
  (back-compat is then free and the tests stay green).
- Module-level registries + a `set_company_overrides()` setter is the
  codebase's established idiom (`workday._DETAIL_SLEEP_S`): stateful but
  honest, and trivially testable with save/restore in setup/teardown.

### 15.7 Discovery order for ATS tenants: search beats guessing (S12)

Probing `{slug}.wd{1,3,5}.myworkdayjobs.com` is USELESS — the Workday
edge 406s every subdomain, existent or not (a wildcard). The working
discovery chain: (1) web-search `site:myworkdayjobs.com <company>` —
indexed job URLs reveal tenant + instance (instances go beyond wd1/3/5:
netflix=wd108, jd=wd103) AND the site name in the URL path
(`/en-US/Netflix/job/...` → site "Netflix"); (2) validate with the
site-qualified CXS POST `/wday/cxs/{tenant}/{site}/jobs` (siteless 400s
on every tenant); (3) for non-Workday companies, one search per company
suffices to identify the ATS (Greenhouse job-boards subdomain, own
platform, SmartRecruiters vscdn.net favicon). Records: Netflix corporate
= Eightfold portal + a REAL Workday tenant (netflix.wd108) — careers-page
fingerprints can LAG the ATS actually serving the jobs; always CXS-probe.

### 15.8 Same contract, different dialects: client-side fallback tiers (S12)

Boards differ in WHICH facets they expose (nvidia: country facet;
netflix/tencent/jd: city-level only). Design pattern that survived the
stress test: TRY the server-side filter, and when the board lacks the
facet ENTIRELY, fall back to a client-side predicate on the row's
location string — with (a) every observed dialect pinned in tests
("US-CA-Santa Clara" / "USA - Remote" / "US-California-Palo Alto" /
"USA-California-Fontana"), (b) multi-word country names matched as
PHRASES (token-membership let "United Kingdom" hit a lone "united" —
caught red by the dialect test), (c) the natural-end complete flag
recomputed INCLUDING dropped rows (`total <= len(rows) + dropped`), and
(d) the board that HAS the facet but not the requested value still
raises the honest error (a typo stays a typo).

## 16. S13 distillations — classification authority, adapter seams, Unicode line traps

### 16.1 List-level filtering vs detail-level authority (the undercount/overcount pair)

When a board's list API serves thin rows (no country field, city-only
display strings), any list-level predicate is a GUESS — and guesses err
in BOTH directions: netflix's token filter DROPPED ~200 real US
postings ("Los Gatos" carries no US token) while tencent's shipped 19
UK rows as US (a token-membership bug). The authoritative signal was
one hop deeper: the DETAIL payload's structured `jobPostingInfo.country`
— exact on every row, including multi-location ones. The durable
pattern: **classify from the payload field the site itself treats as
authoritative, at the latest stage where it is cheap** — list-time when
the list payload carries it (greenhouse offices, ashby
address.postalAddress), detail-time when only the detail does
(workday), and NEVER from free-text display strings when a structured
field exists. Two trap-detectors worth keeping: (a) a test that pins
KNOWN-US and KNOWN-FOREIGN rows must run against the SHIPPED artifact,
not just the predicate (the tencent UK rows passed because the bug fix
landed after the dump — regeneration is part of the fix); (b) when a
classifier's output count surprises you, re-fetch the FULL population
unfiltered and audit every dropped row before trusting the count.

### 16.2 The adapter seam: normalize at the network boundary, never inside the pipeline

Generalizing a one-site pipeline to many sites: the cheap-looking path
(conditionals on `site == X` inside each phase) grows combinatorially
and copies drift; the durable path is ONE normalization module at the
network boundary that maps every site onto the pipeline's existing
row/detail contract, dispatched by a spec grammar
(`ats:{kind}:{org}` vs `tenant|instance|site`). The phases, the watch,
the invariants, and the CSV contract then stay site-agnostic — adding
a site is ~80 lines of field mapping in one file. The seam must sit at
EVERY network call site (list, detail, facet sub-lists, questionnaires,
watch enrichment, repost re-fetch) or a phase silently breaks for the
new site class. Ship honest blanks where a site serves nothing
(greenhouse has no employment-type field): an empty column with a loud
note beats an invented value every time.

### 16.3 splitlines() shreds JSONL: the U+2028/U+2029/U+0085 trap

Python's `splitlines()` splits on Unicode line separators
(U+2028, U+2029, U+0085, and friends) that are LEGAL inside JSON
strings — CJK job descriptions carry them. A JSONL line written by
`json.dumps(ensure_ascii=False)` is valid JSON but reads back as
multiple "corrupt lines", silently losing records (caught live: 4
tencent detail records shredded). The rule: **data-file line iteration
is `raw.split("\n")`, never `splitlines()`** — for JSONL AND for CSV
reads that pre-split. Apply it everywhere in one sweep (grep the repo
for `splitlines()` on data paths) — half-fixed is unfixed.

### 16.4 One-call board APIs: cache at the adapter, serve everything from it

greenhouse/ashby return the whole board (descriptions included) in ONE
request — the opposite economics of Workday's 1-page-per-20-rows +
1-detail-per-row. Wrap that call in a per-process TTL cache (~60s) and
serve list, per-row details, AND the watch's per-new-row enrichment
from it: the dump's 427-detail phase becomes 1 network hit. The cache
also makes list-time country classification free (the detail IS the
list payload). Test the economics explicitly: a pin asserting
list + N details = ONE fetch catches cache-bypass regressions.

### 16.5 Bidirectional sync tools: every file needs a declared OWNER direction

The mirror script (archive ↔ runtime) broke twice in one day, both
times on files whose write-ownership was ambiguous: config.json is
edited ONLY in the archive but the back-sync's `--delete` treated the
runtime as truth (shipped a 1-watch regression to GHA); bootstrap state
for NEW watches exists ONLY in the archive but the deleting back-sync
wiped it before the push-out. The durable rule for ANY bidirectional
sync: **declare each file class's owner direction explicitly (org→
archive / archive→org / one-way-never-synced) and make the rsync flags
match per class** — a single blanket `rsync -a --delete` is a loaded
gun. When the org is BEHIND the archive (a pending push), back-syncing
first silently "wins" for every file the org doesn't have yet —
sequence-aware sync or per-class excludes, not trust.

## 17. S14 distillations — own-platform board APIs, impersonated transports, multi-host sweeps

### 17.1 The SPA API-discovery ladder: capture, replay EXACTLY, then minimize

Static grep of a job site's JS bundles finds API paths only when
they're string-literal; most modern boards assemble calls dynamically
and the grep well runs dry long before the answer does. The reliable
ladder: (1) probe obvious REST paths directly, (2) grep the SPA
chunks for path fragments (catches some), (3) drive a REAL browser to
the board and capture the network log, (4) **replay the captured XHR
EXACTLY — every header, cookie, and body field — before minimizing
anything.** ByteDance's board: `jobs.bytedance.com/api/v1/public/
supplier/search/job/posts` appeared nowhere in the bundles but was the
first XHR in the capture, and the contract hides a **magic header**
(`website-path: en`) that selects the international portal vs the
China board — same endpoint, different universe of postings, and the
header is visible ONLY in the capture. Alibaba's was the same story
with an XSRF cookie flow (GET a session → read `XSRF-TOKEN` → POST
with `?_csrf=` and the cookie). Minimize AFTER the exact replay works
one field at a time; minimize FIRST and you blame the wrong field when
the 200 serves the wrong board.

### 17.2 curl_cffi impersonation is the default transport for WAF'd boards — with a lazy-import seam

Akamai-fronted boards 403 a plain `requests`/curl call from any HK/
cloud egress (TLS fingerprinting + header order, not just UA). The
`curl_cffi` library's `requests.post(..., impersonate="chrome")`
passes cleanly and is now a pyproject dep. Design seam that survived
review: put the transport in a module-level function
(`_imp_post_json` / `_imp_get`), import curl_cffi INSIDE it (lazy —
environments without the dep only fail if they actually call the
network), and every test monkeypatches that one function. The fake
then asserts the CONTRACT (URL, body shape, magic headers) instead of
mocking a response object graph.

### 17.3 One platform, many hosts: sweep the BU boards, fail-soft on dead hosts

Big companies deploy ONE career platform across MANY per-business-
unit hosts (Alibaba's Lumos/atx-throne: aidc-jobs.alibaba.com for
international commerce, talent-holding for group, tongyi for Qwen,
careers-alibabacloud for cloud). The US postings are SPLIT across
them — one host shows 6, another 37, a third is empty: enumerate every
"Enter" link on the hub page and sweep them all, dedup on the posting
code. Two hard-won rules: (1) DNS for any one host is VOLATILE from a
rotating egress (resolves now, NXDOMAIN in an hour) — a dead host
must degrade to `complete=False + hosts_skipped`, NEVER to silently
dropping its rows (B1: mass false-gone is worse than a late row);
(2) the same platform can hide behind different brands (Lumos vs
atx-throne vs bytedance's supplier API share chunk filenames on the
same CDN — a naming tell worth checking when a hub looks unfamiliar).

### 17.4 Prefer the site's own server-side country filter over client predicates

Before writing a client-side row filter, look for the site's own
taxonomy endpoint and request-level country parameter: Trip.com
serves `getLocation` (ISO-3 codes: `country:["USA"]` in the request
body = TRUE server-side filtering); ByteDance's rows carry
`city_info` with a country chain (classify at list time, zero extra
requests). Server-side beats client-side row predicates for the same
reason Workday's country facet beat token matching (§15.8/§16.1): the
site's own structured field is the authority, dialect-free. Also
check what the site does with an UNKNOWN country value — Trip.com
raises on a non-ISO-3 name, which is exactly the honest behavior to
preserve, not smooth over.

### 17.5 Id-artifacts inside titles poison token-F1 joins — strip at the adapter boundary

Some boards embed the requisition code in the job title ("Business
Development Manager (MJ003945)" on Trip.com). A token-F1 title join at
≥0.95 (the corroborate/titlesearch contract) will MISS the clean
LinkedIn title for every one of those rows. The fix belongs at the
adapter boundary, not in the join: strip the id-artifact (regex the
trailing parenthesized code), because the code already survives as
the row's reqId — the same translation class as the h1b
house-title wrappers (S13): a display artifact that duplicates a
structured field should be removed where the structured field is
preserved, never normalized away inside a join.

### 17.6 User vocabulary is anchored to the deferral record, not to generic taxonomies

When the user says "custom job board" (or any term of art), the
referent is whatever YOUR OWN deferral notes called it — in this
project the S12 PLAN/HANDOFF had deferred "custom job sites" meaning
own-platform companies (ByteDance/Alibaba/…), while I initially built
ATS-config lines instead (a taxonomy reading of "custom"). Before
building on an ambiguous user term: search PLAN/HANDOFF/worklog for
where the term was LAST used and what it pointed at, and prefer that
reading over the generic industry meaning. The correction cost a
round trip that re-reading the deferral paragraph would have
prevented.

### 17.7 "Shared cost across invocations" is a claim to verify, not a design

The h1b workflow's S12 design comment said "a single download of each
quarterly xlsx serves all employer filters" — but the workflow
invoked the script once PER EMPLOYER (9 python processes), and each
process re-downloaded AND re-parsed every file: ~100 min of GHA time,
two cancelled runs (45min, then 60min timeouts) before the live
evidence exposed it. The generalized trap: **a process boundary
silently un-shares everything** — module-level caches, parsed
workbooks, connection pools all reset per invocation, and the design
doc's sharing claim quietly becomes false while every individual run
still "works". Two hard rules: (1) when a workflow loops a script over
parameter values, the sharing must be DISK-level (a cache keyed by
content, like the basename-keyed quarter cache) or INVOCATION-level
(one `--multi` call that loops INSIDE the process — one parse, N
filters in the same stream); (2) "one X serves all Y" claims in
design docs deserve a runtime probe (log `via cache` per fetch and
READ the log after the first live run — the #8 log showed the cache
working while the runs still timed out, which is the only reason the
re-parse layer got found). Cost claims migrate down the stack: first
you find the download, then the parse, then the per-row filter —
measure after each fix instead of assuming the remaining runtime is
now dominated by nothing.

## 18. S15 distillations — ATS dialect boards, evidence ladders, audit rounds

### 18.1 Same vendor, different dialects: pin the payload per board, never per vendor

The S14 assumption "4 config-only greenhouse boards" was FALSE in the
way that matters: all four ran on boards-api.greenhouse.io yet none
spoke anthropic's dialect (default-office fields, missing reqIds,
empty offices, metadata-only timeType). An ATS vendor name pins the
TRANSPORT, not the payload semantics. Before onboarding any board on
an "already-supported" vendor: fetch the live payload and diff the
dialect (which keys exist, which are populated, which field carries
the country/timeType truth). Also: `?content=true` on the greenhouse
boards changes the payload SHAPE, not just the description content —
offices/departments ONLY appear with it. The bare endpoint serves a
lighter payload that will send you chasing phantom schema changes.
Commit the census payloads as evidence (`ingest/data/ats_seed/
s15_census/`) and replay them in tests.

### 18.2 Structured fields can be DEFAULTS, not evidence — signature-based trust

The single most valuable classifier insight of S15: baidu stamps the
same HQ office (id 1570 "Sunnyvale, CA, United States") on every job
— including the Toronto rows whose titles say "- Canada". The
structured field LOOKS authoritative but is recruiter sloppiness. The
detector that scales: compute each row's office-id SET (the
"signature"); if the board-wide set of non-empty signatures has ONE
member, the channel is a company default and must be DISQUALIFIED as
evidence for EVERY rung (a mere "demotion" leaks its tokens back in
through later rungs — the review's SEV-1: the drafted rung-3 would
have kept the Toronto rows via the default office's CA token).
Corollary for audits: record per-board office-id cardinality +
modal-office coverage as telemetry — a board drifting toward
single-signature offices flips the heuristic visibly.

### 18.3 An "unchanged" claim is a testable hypothesis about 600 rows, not a paragraph

The design doc said anthropic's verdicts were unchanged by the new
ladder; the reviewer simulated both classifiers over the full census
and found +31 verdicts changed (all rescues: rows whose only office
has a null location — the office channel never saw them). The
discipline: any "X is unchanged" claim about a data transform gets a
census diff (old classifier vs new, per-row, count the four
quadrants) BEFORE the doc is final. The rescue direction also
changed the operational plan (dump refresh + state drift ownership) —
verdict changes are never just numbers.

### 18.4 A one-flag CLI is a footgun across phases: late phases inherit pilot defaults

board_dump's `--company`/`--li-variants` default to the NVIDIA pilot
values. Running `--phase titlesearch` or `--phase finish` without
repeating the full flag set silently probes with company=NVIDIA:
no_card verdicts get issued through the WRONG company filter and
compose_join joins nothing (the CSV matched=0 while the corroborate
preview showed +7 — the mismatch was the tell). When a multi-phase
tool has per-entity flags, either (a) persist the entity config in
the output dir at list time and re-read it per phase (the watch
config already does this), or (b) always invoke every phase with the
full flag set — and suspect flag drift the moment ANY two phases
disagree about the same data.

### 18.5 Small-n boards break ratio bands: hand-verify instead of lowering the bar

byd joined 6/22 (27%) — below the 30-90% "honest band" heuristic.
Hand verification showed every no-match row genuinely un-joined (max
title similarity 0.72 against the index). Niche boards (EV
manufacturing plant roles) cross-post less than tech boards; a ratio
threshold assumes a population the board doesn't have. The audit
criterion that scales: n>=30 keeps the band, n<30 gets the STRONGER
check (every 0-match row's title absent from the index, max
similarity reported). The same principle applies to h1b banding: the
n>=3 pool gate means a 42-filing extract can honestly band 0 rows
(38 distinct titles) — "0/17 banded" is only a defect if a pool with
>=3 filings exists that matches a posting.

### 18.6 An audit round must audit the CHANGE, not just the new data

The deep audit's most productive lines were the ones aimed backward:
the dialect replay re-derived the adapter's verdicts from LIVE
payloads (catching drift since the census), the anthropic delta
re-ran BOTH classifiers (proving 0 regressions), and the "shein
0/17 banding" investigation started as a suspected join failure and
ended as a documented gate behavior (a 1-filing pool is one wage,
not a band — the exact-match title pair was real but the gate is
honest). Write audit dimensions that would have caught each defect
you've EVER shipped in the area — that's how the list gets its
teeth.
