# Per-session distillations S19–S23 (moved verbatim from SKILL.md §19–§22 + §26/S23). Includes the sector-expansion SOP.

## 19. S16 distillations — census rounds, transport inversions, state-file contracts

### 19.1 A host death is an opportunity to re-measure EVERYTHING about it
When careers-alibabacloud.com went NXDOMAIN (globally — Google AND
Cloudflare DNS, Status 3; not egress-local), the fix was not just the
replacement host (careers.alibabacloud.com, same Lumos API) — the
replacement INVERTED the transport requirement (405 on
chrome-impersonated POST, 200 on plain requests; the old host was
Akamai-gated the reverse way). Lesson: when a host moves, re-run the
transport matrix (plain vs impersonated) AND the payload-shape census
against the NEW host before assuming the old adapter code path still
applies. Transport selection is per-HOST, not per-platform.

### 19.2 Comma-containing values inside comma-separated CLI flags
Legal-name LI card strings ("GE Appliances, a Haier company",
"Baidu, Inc.") broke `--li-variants` (comma-split) — silently (0
cards matched, which looks like "no LI surface"). The fix: a
space-rejoin heuristic (a piece starting with whitespace re-joins its
predecessor; the flag convention has always been tight commas "A,B").
Generalized: any comma-separated CLI surface that can receive
organization names needs the same treatment or an array-style input;
the failure mode is SILENT (empty filter results), so pin it with
tests the moment the first comma-containing value appears.

### 19.3 Empty state files are still state — "file exists" vs "file truthy"
Boards with 0 LI surface (moonshot) broke the chain: no cards → no
signals.jsonl → titlesearch refused ("run corroborate first") →
INV-4 failed on unprobed no_match. The precondition conflated
"corroborate never ran" (file missing) with "corroborate ran and
found nothing" (file empty). Rule: for any file that acts as a
phase-chain interface, EMPTY is a valid state — preconditions check
existence, loaders tolerate missing-as-empty, and the producer always
writes the file. Same class as "flag, never drop": distinguish "no
data" from "no measurement".

### 19.4 Government data filenames are fiscal, not calendar (h1b)
Dispatching h1b-extract with `quarters="2025Q4,2026Q1,..."` (calendar
style) soft-skipped EVERY quarter (DOL files are FY2026_Q1-style =
fiscal years starting October). The run went green with +0 rows — a
green no-op that LOOKS like "no new filings". Use `recent=6` (the
published-quarter list) unless you have verified FY-quarter names;
treat a +0-rows extract as a smell and check the per-quarter
"downloading/NOT PUBLISHED" log lines, not just the exit code.

### 19.5 Census triage vs production classification: estimates lie low
The census's crude US-token filter said Gotion = 1 US job; the
production ladder (US state-token rung: "Manteno, Illinois") keeps
136. Any quick census estimate is a TRIAGE number — never a coverage
claim, never a pin. Wire the board, run the real classifier, and let
the pin record the production number. (The inverse also holds: my
"Honor" greenhouse find was a FALSE POSITIVE — the board belongs to a
US home-care company, not the phone maker. Company-name matches in
ATS directories need a title/location sanity read before wiring.)

### 19.6 The ATS directory is the census multiplier (and it grows)
The committed ats_directory.db (9,705 live boards) answered "which CN
global companies have accessible boards" in minutes (XPENG, Gotion,
DiDi, Moonshot-stale-slug, WeRide, TCL; plus the false-positive
"Honor"). Cross-check slug liveness — the directory's slug for
Moonshot was stale ("moonshot-ai" vs live "moonshot"). New adapter
classes multiply: adding lever + workable unlocked ~2,000 more boards
directory-wide, so a census round is also an adapter-class ROI
decision.

---

## 20. S17 distillations — Feishu-Hire reverse engineering, body-param pagination, peer-review cycles

### 20.1 The Feishu-Hire API class (the CN-AI-startup ATS)
`{portal}.jobs.feishu.cn` boards (the standard ATS for Chinese AI
startups — MiniMax, Zhipu, 01.AI, Baichuan, AgiBot, SenseTime, Shengshu,
NIO, Momenta…) serve a PUBLIC JSON API in ByteDance's throne family:
  1. `POST /api/v1/csrf/token` → `{"data":{"token":...}}`
  2. `POST /api/v1/search/job/posts?...&portal_type=6&portal_entrance=1`
     with header `X-Csrf-Token` and **BODY** `{"offset": N, "limit": 200}`
  3. `GET /api/v1/job/posts/{id}?portal_type=6` (details — search rows
     carry null description; detail GETs need NO cookie/token)
Plain urllib works (no impersonation). The taxonomy is a FLAT city list
(no country field) → curated city→country map; the `mdm_code` (MDCY…) on
each city is the future disambiguation key for name collisions
('Cambridge', LatAm 'San Jose' after diacritic stripping).

### 20.2 Body-param pagination trap (generalizes)
On this API family, **URL query params are silently ignored — offset AND
limit live only in the request body**. A naive probe (body={}) sees 10 of
N jobs and the count field is the only tell. THREE lessons: (a) when a
paginated API ignores your paging params, compare `len(results)` to the
response's own total field; (b) pin the request BODY shape in tests, not
just the URL; (c) reverse-engineer pagination by patching fetch/XHR in
the browser and CAPTURING what the SPA actually sends (agent-browser +
`window.fetch`/`XMLHttpRequest.prototype.send` monkey-patch + filter
toggle — the fastest path to a request contract).

### 20.3 200-with-error-envelope = the silent-truncation hole (B1 class)
A JSON API that wraps payloads in `{code, data}` can serve HTTP 200 with
`code≠0, data=null` (token expiry, soft-block, drift). Treating that as
"empty page" → short-page break → board cached complete=True → the watch
reports every row past the break as gone. The defense stack: (a) raise on
envelope-code≠0; (b) assert collected distinct-ids == the API's own count
BEFORE caching; (c) split "count==0" (genuine empty) from "count
missing" (shape anomaly → raise); (d) one transport retry with token
refresh. This is the same false-gone class as the alibaba DNS-death —
guard every new adapter with it from day one.

### 20.4 Peer-review cycles converge (run them, don't skip)
Three sub-agent rounds with fresh context: R1 found a SEV-1 (20.3's hole
— which live smoke tests had NOT caught because the happy path works),
plus the census gap (Xiaohongshu — 20 US jobs the census missed); R2 found
2 SEV-2s (a time-filter drop-all one CLI default from live; a
mixed-city false-drop); R3 verified and declared CONVERGED. Each round's
prompt must be SELF-CONTAINED (the subagent sees nothing of your session:
paste the code + decisions + what round N-1 found) and demand live
verification (the R1 reviewer re-ran board sweeps and found the
limit=200 mis-measurement). Cost: ~30 min/round; the subagent backend
can be DOWN (S16) — retry next session rather than skipping the review.

### 20.5 Refuse-the-unanswerable beats honest-blank filtering
When an API carries NO field a filter needs (xiaohongshu has no
employment type), a time_type filter is UNANSWERABLE: dropping rows
silently (or blank-labeled "N non-Full time dropped") produces 0 rows +
complete=True — the mass-false-gone trap, one CLI-default away
(board_dump defaults `--time-type "Full time"`). The doctrine: REFUSE
loudly at the adapter ("unanswerable; use --time-type ''"), the same way
the country filter refuses unmapped taxonomy codes. Blank-field rows are
kept (workable precedent) only when NO filter was requested.

### 20.6 Provably-target rows survive unknown siblings (classification rule)
A row with [San Francisco, Pleasantville] is PROVABLY US — an unmapped
sibling city must not drop it (the alibaba precedent: unknown cities are
ignored when a known city hits). Unresolved is reserved for rows whose
target-country-ness is genuinely in doubt (NO known target city / empty
city list). Surface the unmapped NAMES in meta (one-edit map growth) —
a count alone forces the operator to re-probe.

## 21. S18 distillations — census discovery surfaces, board-underlay leaks, egress classes, join namespaces

### 21.1 ATS-underlay discovery: custom career sites leak their real ATS
A custom company careers site that MIRRORS an ATS almost always leaks
the underlay in structured metadata: PlusAI's plus.ai/careers GUID
pages carry schema.org JobPosting JSON-LD whose `"url"` field is
`https://jobs.lever.co/plus-2/{id}` — the lever board that makes the
company a CONFIG-ONLY wire. Census order of attack for any "no
structured board" company: (1) the careers page HTML → JSON-LD
JobPosting blocks → the apply/url field; (2) the SPA's network calls
(browser network capture); (3) only THEN build a custom adapter. This
one trick converted a 41-row custom-site scrape into a lever config.

### 21.2 Stale boards are a census verdict class of their own
A live HTTP 200 board with dead rows is NOT a wire: HoYoverse's
smartrecruiters board serves 7 US rows ALL released 2023-02 (the
company moved to ashby; the greenhouse board is empty; the live ashby
board is even absent from the drained directory snapshot). Census
protocol: check releasedDate/publishedAt FRESHNESS before counting a
board's rows, and probe ALL of a company's historical boards (they
often have one dead + one live surface across ATS migrations).

### 21.3 Feishu portal slugs are not guessable — career-page links are the surface
The generalized sweep (s18_feishu_sweep.py) proved it: 77 slug guesses
→ 63 no-portal (MiniMax uses an opaque id `vrfi1sk8a0`; only
dictionary-word names like `nio`, `sensetime` resolve). The census
discovery surface for feishu-hire boards is the company's careers PAGE
(a `*.jobs.feishu.cn` link/embed) found via web search — never slug
enumeration. Keep the sweep for KNOWN-name verification (it reproduces
the control group exactly), not discovery.

### 21.4 The join namespace must follow the CARD brand, not the board name
Xiaohongshu's 0% LI join had TWO stacked causes: bilingual titles AND
the company namespace — the board param was 'Xiaohongshu' but the
cards live under 'rednote' (LinkedIn company names follow the US
consumer brand). The fix generalizes: join_by_title/multiset key the
POSTINGS under the board company AND its registered card-variant
companies (the COMPANY_VARIANTS registry = the probed li_variants).
Boards whose card brand differs from the board name (WeRide Inc.,
TP-Link Systems Inc.) previously joined only by first-token luck.
Guard: config-load validation that no variant/company is claimed by
TWO watches (one wrong declaration silently cross-joins companies).

### 21.5 GHA egress geo-blocks are a BOARD ATTRIBUTE, not a failure
job.xiaohongshu.com TLS-handshake-blocks GitHub's US runners while
serving the HK archive egress 200 — a watch on such a board red-fails
every daily run with DIFFERENT network-class errors (Errno 101, read
timeout, SSL handshake). The mechanism that keeps both contracts
(loud-but-green + never-green-a-dead-board): DECLARE
`egress_restricted: "gha_us"` on the watch; network-class failures →
`egress_blocked` (alerts.log, state untouched, auto-recovers); HTTP
verdicts (404/406/5xx) and undeclared boards still FAIL; a
cross-date streak counter escalates egress_blocked → failed after 14
legs (a domain-level death never runs green forever). The generic
dispatchable probe (board_probe.py + board-probe.yml) is how you
CLASSIFY a board's egress reachability before declaring anything.

### 21.6 Server-rendered pageData boards: one call, but verify the KEY contract
Paylocity boards embed the whole jobs array in the HTML
(`window.pageData.Jobs`) — a one-call complete board (the UI's "N of N"
is computed client-side FROM the array). The B1 contract for this
class: the `Jobs` KEY is the board contract — absent = payload shape
change = REFUSE unconditionally (never trust a key-less page as an
empty complete board). Never key shape guards on human-readable UI
strings ("Job Opportunities") — templates get localized/renamed; the
parsed structure is the only stable contract.

### 21.7 Surgical port diffs: scope every span to its owner class
Porting hunks between codebases by marker-span surgery is safe ONLY
when every start marker is scoped AFTER the owning class's `class X:`
line — method names like `_jobs` recur in every adapter class and the
FIRST match can swallow half the file (an S22-VG2 lesson: a span from
Greenhouse's `_jobs` to Paylocity's `# -- classification` deleted 6
classes silently). Always assert the class inventory + registry count
after the surgery, and write the file only after the assertion passes.

## 22. S19 distillations — root-path WAFs, detail-title drift, config-driven refresh, UI bundle tiers

### 22.1 A root-page WAF verdict is NOT a board verdict
Kwai's workday board 406s the ROOT page from every egress (HK-local,
HK-real-Chromium, AWS-supabase, GHA-US) while serving DEEP paths and
even the CXS POST API 200 from local HK — a path-scoped rule, not a
board block. The S18 "406 from both egresses, definitively closed"
verdict was measured on the root only and was wrong about the
mechanism. Probe protocol for any "blocked board": test the API path
separately from the page path and record `root_blocked_api_open` as a
distinct class. Also: Workday serves a 233-byte
`community.workday.com/invalid-url` redirect for ANY bad site slug — a
clean slug VALIDATOR (a valid slug serves the SPA shell); and the SPA
fallback echoes your path into `urlWID`, which is NOT the site id.

### 22.2 Boards edit posting titles between fetches — the detail/list title drift class
A detail payload fetched days ago can carry a title the board has since
edited. The verbatim join matches cards against the FRESH list title
while finish ships the STALE detail title → INV-3 verbatim failures at
validation (bytedance edited 32 titles in a week). Fix stack: (1) the
details phase re-fetches settled rows whose detail title ≠ the current
list title, gated by a `listTitleChecked` marker on the appended record
(a SYSTEMATIC list-vs-detail difference re-checks once and never
churns); (2) the finish-side fallback — a detail whose marker EQUALS
the current list title is a verified-persistent divergence, and finish
ships the LIST title (join-consistent by construction). Never let a
re-fetch tier run ungated: a board with stable per-endpoint title
differences would re-fetch forever.

### 22.3 The refresh driver reads the watch config, not hard-coded flags
`s19_refresh.py` derives every per-company flag (board/company/
li_variants/slice_locations/time_type) from the SAME watch-config
registry the watch uses — zero hard-coding, so a roster change is a
config edit, not a script edit. Two hard-won gates: (1) the
netflix-class countryfilter decision must read `list.status` FRESH
AFTER the re-list (a re-list re-marks `country_filter_pending` — the
pre-chain status lies); (2) `phase_details` returns rc 0 with rows
still remaining (batch-capped) — a refresh driver MUST drain it in a
loop and run finish with `--require-details`, or a >200-row churn wave
silently ships detail-less rows that no invariant catches. Same for
titlesearch (`done=true` is the phase's own contract).

### 22.4 UI data bundles: two tiers, honest unknowns
4k rows × full JDs ≈ 25MB — too heavy for one payload. Two tiers:
`jobs.json` (every filter/sort field + a 240-char excerpt, ~5.7MB) +
per-company `desc/{cid}.json` lazy-loaded on detail-open or when
description-search turns on (progressive — results refine as files
land). Honesty rules that matter at UI time: `age: null` (no startDate
— every non-Workday adapter row) is UNKNOWN, not "90d+" — buckets must
exclude nulls and numeric sorts must sink them last in BOTH directions;
`nLocations` unknown ships null, never 1. Persist user marks (flags/
statuses/notes) in localStorage via zustand persist with
`skipHydration: true` + rehydrate-after-mount (persist v5 rehydrates
synchronously otherwise → hydration mismatch on non-default state), a
`version` field for future migrations, and merge-by-id on import
(replace-all destroys newer marks).

### 22.5 The escalation-ladder kit: bytes, not status codes
The vendored agent-fetch-kit (wfetch) backend matrix: local curl_cffi →
supabase rotating AWS → firecrawl → zenrows → GHA remote compute →
patchright stealth browser. Three traps: `--json` output NEVER includes
the body (use `--out` + the `bytes` field); firecrawl's "200" can carry
0 bytes (a block dressed as success — always check bytes > 0); and the
zenrows `--render` flag combination is broken in this build (REQS004).
The kit's real value for census work is CLASSIFICATION: it maps which
egress class a target refuses (HK vs AWS vs Azure vs residential), and
the "no careers page" verdict class (Genspark: fully reachable, the SPA
router just 404s — a missing route is not a block).

### 22.6 Sibling reconciliation: swap semantics, keep local wins — as a PR
When two codebases implement the same adapter with different semantics
(canon's location-tail lever vs upstream's structured-code lever), the
reconciliation PR should: ground every choice in LIVE evidence (the
weride multi-country board is the decisive case for the structured
code), swap the LOSING semantics wholesale, but KEEP the local
conventions that measurably win (canon's team+department union —
plusai live-carries 8 department values upstream drops; the stateCodes
harvest re-anchored on the new country verdict), re-derive the loser's
pins, and carry the drift-contract bookkeeping (ledger row + sha
regeneration) inside the PR so their process stays coherent. Fixtures
pinned from hermetic guesses get corrected against live shapes along
the way (workplaceType is TOP-LEVEL on lever, not in categories).

### 23. S20 — at-scale company discovery: the verified-join stack

#### 23.1 The LLM-as-classifier trust ladder
An LLM batch-verifying "is X a Chinese company with a US arm" produces
three distinct error classes, and only some are prompt-fixable:
- **Over-acceptance on board validity** (SOHO China→Soho House UK,
  Paradox-Interactive-owned-by-Tencent-16%): PROMPT-FIXABLE with hard
  criteria (majority ownership, board self-name must match brand).
- **Brand hallucination** (Noah Holdings rebranded to "Noah Medical"):
  NOT reliably promptable — gate it STRUCTURALLY: the verdict's brand
  must share a token with the census name or its family (the
  brand-consistency gate caught 4 of 4 real cases).
- **Origin hallucination** (confirming a US eldercare startup as
  "Chinese-origin Honor"): NOT promptable at all — the reliable origin
  axis is external (wiki category, LCA worksite geography) or the live
  board identity. Budget a human adjudication pass; record every manual
  verdict IN the evidence file (`manual_adjudication` field) so the
  queue feedback loop can consume it.

#### 23.2 Surface identity: the self-name is the authority
Discovering a careers surface is worthless without identity: brand-name
slugs on ATS platforms are a homonym minefield (ashby "lens" = an LA
startup, not 蓝思科技; greenhouse "honor" = US eldercare, not the phone
brand; "bdainc" = WA merchandise, not Beijing advisory). The ladder:
1. The platform's SELF-REPORTED name (ashby companyName, greenhouse
   board title, smartrecruiters company API) — always fetch it.
2. Token-match rules with teeth: dedupe tokens (double-word brands
   double-count), generic-word brands (Group 1 "AUTOMOTIVE") need the
   full-brand host, 2-letter brands match host-only (title matches are
   homonyms), multi-token brands need 2-of-N.
3. When neither side self-identifies, the JOB CONTENT adjudicates
   (locations + role titles reveal the true company) — human-grade.
4. NEVER build a fake-host identity check (a slug-derived host always
   contains the slug — it auto-passes; found live in review).

#### 23.3 The deterministic-first discovery order
Web-search quality fluctuates per call AND rate-limits hard at scale
(70+ files blanked by 429s in one wave). The stable order: (1) platform
API slug dictionary attack (greenhouse/ashby/lever/smartrecruiters/
feishu serve definitive 404-vs-200 identity — the feishu-sweep pattern
generalized), (2) URL-pattern guessing with a POST-REDIRECT brand check
(careers.csc.com → DXC is a merger-redirect collision, not a surface),
(3) search as the last layer with an aggregator blocklist (short hosts
like x.com need host-equality, not substring — substring eats
careers.cox.com). Evidence files per brand, resumable, retry only
non-terminal verdicts.

#### 23.4 Feishu portal census traps
{slug}.jobs.feishu.cn serves the SPA shell for LIVE portals only — but
a live portal can have 0 public posts (camel/hisense/jac/robosense/
xtalpi: "portals-exist-0-posts", verified live) and the search API
405s under rapid pagination (WAF flakiness — spacing + Origin/Referer
headers fix it; an isolated 405 is NOT a dead portal). Unmapped cities
drop rows unresolved with complete=False (the honest state) — extend
the curated map when a real board surfaces them (Brooklyn/Essex County
from poizon; pin the growth).

#### 23.5 Small-facet adapter bugs surface at new boards
The S15 greenhouse state-token ladder classified "Remote in Europe" as
United States for a year (Indiana's 'in' is a lowercase English word)
— no board exercised the path until genscript. Lesson: when a NEW board
produces label violations (non-US locations in a US file, non-FT rows),
suspect the shared-facet classifier BEFORE the board; fix case rules
(2-letter codes case-sensitive, full names insensitive); pin both the
failing and the still-passing shapes; re-dump the affected boards and
update the spec-row numbers honestly (53→48 with the drop reasons).

#### 23.6 Workflow files flow archive→org only
The public-mirror rsync is one-way for `.github/workflows/`: an edit
made in the ORG clone gets silently overwritten by the next mirror
sync (live incident: the h1b 35-needle edit was reverted, the dispatched
run used the old 30-label spec, and the run "succeeded" — the failure
only surfaced because no new-label lines appeared in the logs). Rule:
amend workflow files in the PRIVATE archive repo, re-run the mirror,
THEN dispatch; verify the run's head_sha carries the amendment.

## 24. S21 distillations — the wave-2 adapter grind, the Netlify fleet, mirror-secret containment

### 24.1 The Netlify fleet: REST-zip deploys are a dead end, CLI drafts are the path
Deploying functions to a Netlify site via the REST API
(`POST /sites/{id}/deploys` + `PUT /deploys/{id}/files`) registers the
file tree but NOT the function (404s; a raw-zip `PUT
/deploys/{id}/functions/{name}` 500s with "no function bundle with ID"
— the API expects a pre-registered bundle the public API does not
expose). The validated 0-credit path is `netlify deploy --draft
--site <id> --dir <pub> --functions <dir>` with `NETLIFY_AUTH_TOKEN`:
build+bundling runs on the trigger machine, functions register, 0
credits burned. Functions with `export const config = { path: '/x' }`
serve at `/x`, NOT at `/.netlify/functions/<name>`; draft deploys do
NOT publish the site-level URL — invoke the PER-DEPLOY URL
(`https://<deploy-id>--<site>.netlify.app/x`). Sync functions die at
30s on draft deploys — design workers around one fast fetch/search and
stream small payloads. Keys shared with other automations: namespace
sites strictly (`js-fleet-<n>`), never touch foreign sites on the
account, and treat the keys file as a `.env`-class credential
(committed in the private archive, scrubbed from the public mirror —
see 24.5).

### 24.2 Fleet egress reality: IP-reputation and JS-challenges are SEPARATE walls
A fresh US-Lambda IP gets past IP-reputation walls that hard-403/405
the HK egress (live-proven: iCIMS 405-from-HK → 200-from-Ohio). But a
200 with a 0-byte body is NOT success — JS-challenge boards
(iCIMS/PerimeterX class) serve empty bodies to plain `fetch()` no
matter the IP. Read `bytes`, never `status` alone (the S19 firecrawl
lesson, now on the fleet too). The documented v2 for the JS wall:
`tls-impersonate` (Chrome TLS fingerprint, pure-JS, Lambda-safe —
unlike curl-cffi-node which fails on Lambda's old glibc) with
`allowScripts` in the functions package.json.

### 24.3 The homonym long-tail theorem (search-retry waves converge to collisions)
As a surface-probe retry wave exhausts its queue, the new "finds"
converge to brand-token collisions on foreign boards: Ilitch Sports
("Little Sheep"), General Mills ("Generation Essentials"), Fortescue
("Shanghai Forte"), General Galactic ("Galactic Energy"), Eurasia
Group ("Eurasia Aviation"), Council on Foreign Relations ("World
Affairs Press"), Oriental Trading ("Oriental Wrestling"). The
marginal value of more search iterations decays to zero — the gate
that matters is identity adjudication, and the FASTEST identity axis
is the target's own home/about page text (the careers page says
"El Segundo" for both companies; the homepage says "General Galactic
is building a railroad to Mars" — refutation in one fetch). Record
every adjudication in the evidence file (an `adjudication` field with
verdict+note+ts) so the queue feedback loop closes it permanently.

### 24.4 Mirror-secret containment: the 3-step incident response for derived repos
When a credential file leaks to a derived PUBLIC mirror (the mirror is
a scrubbed copy with its own history, fully reconstructible from the
private archive): (1) containment — push a deletion commit first
(minutes matter more than cleanliness); (2) surgical history purge —
`git filter-branch --prune-empty --index-filter 'git rm -r --cached
--ignore-unmatch <path>' -- <last-clean-sha>..HEAD`, then
`push --force-with-lease` (the one sanctioned exception to the
no-force-push rule: remote HEAD itself IS the incident, the
source-of-truth archive is verified intact, and the mirror is
derivable); verify via raw.githubusercontent 404 + the remote commit
list. (3) prevention — the scrub exclusion must land BEFORE the next
sync, and the sync script's guard set should cover the credential
CLASS (ingest/.env + ingest/.netlify_fleet_keys + any future key
file). Root cause class: the sync is a fire-and-forget copier — any
new secret-bearing file created mid-session WILL be swept on the next
sync unless excluded first. Flag the exposure window to the user;
rotation is their call.

### 24.5 Any-clone path discipline FAILS AGAIN on fresh instruments
Every new multi-file instrument re-bakes absolute clone paths (the S19
s10_invariants lesson, now the S20 queue/probe/search trio — third
recurrence). The recurrence-proof pattern for repo scripts:
`const REPO = join(dirname(dirname(fileURLToPath(import.meta.url))), '')`
— COUNT THE LEVELS per location (scripts/foo.mjs = 2 dirname calls;
scripts/sub/foo.mjs = 3) and self-load `ingest/.env` at module load
(kit tools read `$KIT_ROOT/.env` which is never committed — env must
come from the repo's own .env, sourced into process.env if missing).
Test from a FRESH clone path before running waves. Same for the
daemonizer: chdir from `realpath(__file__)`, never a literal path.

## 25. S22 distillations — sub-agent adjudication at scale, the details-phase subprocess, second-gen workday shapes

### 25.1 Sub-agents replace quota'd LLM APIs for processing work
The S22 pattern: any "LLM-ish" processing (identity adjudication,
reverse-engineering, pin-writing, auditing) goes to Task-tool sub-agents
— they are free, parallel, and carry fresh context. Three rules learned
the hard way: (1) sub-agent RESPONSES get lost (3 of 14 died with empty
returns) — make them WRITE their deliverable to a file INCREMENTALLY and
reply with only a pointer; (2) batch ~20-25 items per agent (the
adjudication sweet spot: enough for momentum, small enough to finish);
(3) write-back protocols must be surgical (python json edit preserving
existing fields — never regenerate files).

### 25.2 The details phase is a SUBPROCESS — adapter detail paths must be self-sufficient
board_dump.py runs each chain phase as a fresh subprocess. An adapter
whose detail_payload resolves URLs from a list-phase _CACHE works in the
smoke test and FAILS 100% in the real chain (j2w/workstream: every
detail errored). The fix pattern: an on-demand, in-process-cached page
walk (`_all_rows()`) that BOTH list_board and detail_payload call. Test
detail paths in a FRESH process (the smoke script does this implicitly
— run it with --detail).

### 25.3 Workday has a SECOND-GENERATION list shape
New workday tenants (beigene class) serve bulletFields =
[workerType, country, reqId] with SEO externalPaths
(/job/Remote-US/Title_R34730-1) — bulletFields[0] is NOT the reqId. A
naive reader collapses 272 rows to one reqId. Shape-aware resolver:
first bulletField matching the req-id regex, else the path's _R\d+(-1)?
suffix. ALSO: some boards lack the timeType facet entirely (beigene) —
config must drop time_type (the refusal is the protection); the detail
payload still serves timeType='Full time'.

### 25.4 RE-contract notes are the adapter assembly line
Before writing ANY new adapter, produce a re_*.md contract note (a
sub-agent does the reverse-engineering live): endpoint, pagination,
row-shape field map, detail path, US-detection rule, quirks, live US
counts. Commit the notes (they ARE durable engineering artifacts), then
build the adapter from the note, then a pins sub-agent pins it against
captured fixtures. The pin round WILL find real bugs (S22: 3 in one
batch) — budget the fix round. Platforms discovered this way multiply:
one RE pass surfaced Sanity CMS, WP Simple Job Board, BambooHR,
TalentAdore, Workstream, Jobvite, Oracle CE, UKG UltiPro, Jobs2Web,
Breezy, plus a Drupal-Workday proxy.

### 25.5 GHA egress is a first-class rescue path for CF-walled boards
Careers sites that CF-challenge the HK sandbox AND plain fleet fetch
(200/0-byte) can serve full pages to the GHA runner's US egress with a
browser UA (Trina: 58KB real page). Extend probes with a raw-URL mode
(http-prefixed specs auto-route) + SPA triage (script-src follow +
api-hint grep) rather than fighting the wall locally. Read the wp-json/
route index FIRST for WordPress boards — it enumerates every custom
post type/API route.

## 26. S23 distillations — the standardized sector-expansion SOP (the China-AI beachhead)

### 26.1 The SOP: any sector → wired boards, the same instrumented flow
The S23 directive ("use this more as a beachhead for standardized
process, don't do this purely as adhoc") is now a 3-layer standard:

  **LAYER 1 — this SOP** (the agent procedure):
  1. SLICE the sector into 2-4 segments (parallel sub-agents, 40-70
     companies each — the batch size that finishes). LLM/GenAI,
     vision/chips, robotics/verticals worked for AI.
  2. CENSUS: each agent writes `seg_*.jsonl` INCREMENTALLY (partial
     saves every ~15 records — sub-agent responses die; files don't).
     Record schema: name/cn/aliases/segment/hq/domain/careers_hint/
     ats_hint/us_signal/lca/origin/already_wired/status/confidence.
     Cross-ref the LCA census file (US-hiring evidence) + cap kit
     searches ~30/agent ("{company} careers", "{company} USA jobs" —
     read the greenhouse/lever/ashby slugs straight from results).
  3. MERGE+TRIAGE: `python3 scripts/s23_sector_census.py --sector
     <dir> --merge --triage` → companies.jsonl + sector_queue.json
     (the s20_queue record shape, so all existing probe instruments
     run unchanged via `--dir <dir> --queue sector_queue.json`).
  4. PROBE: the surface wave (kit engine = quota-free) over probe_A;
     identity mode over wire_now (ATS-slug hints).
  5. ADJUDICATE: sub-agent batches of ~20-25 evidence files, verdicts
     written INTO the probe json (surgical, never regenerate).
  6. WIRE: the S22 assembly line — re_*.md contract → adapter → pins
     → chains → watch config (labels = `{short}_us_fulltime` to match
     the h1b needle convention!) → h1b needles → bundle regen.

  **LAYER 2 — tooling**: `scripts/s23_sector_census.py`
  (merge/triage/report; origin_review tier for the US-incorporated
  Chinese-founder class — surfaced for the USER's policy call, never
  silently wired) + the generalized probe (`--dir`/`--queue`).

  **LAYER 3 — programmatic**: the probe/queue steps run on GHA (the
  board-probe workflow + the identity/surface scripts run with the
  runner's US egress; kit engine works there). The census slice step
  is sub-agent work by design (fresh context per segment).

### 26.2 Static-page board classes need an impersonated transport
Two S23 parked boards were walled against python-requests from the
SAME IP that curl_cffi chrome131 passed: adengroup.com (403 =
TLS-fingerprint WAF; plain curl with a browser UA also passes) and
autelenergy.us (429 = Shopify rate wall; ONLY impersonation passed).
The generalized answer: `_fetch_text_resilient()` (site_boards) =
`_fetch_text_cached` + curl_cffi chrome131 fallback, result re-cached,
original error preserved when curl_cffi is absent (fresh runners).
curl_cffi is a bootstrap dependency (HANDOFF install line) — GHA
workflows that run adapters must `pip install curl_cffi`.

### 26.3 Silent-empty boards: verify a POSITIVE liveness marker
The Mandarin Oriental platform serves an empty 202 anti-bot shell
when throttled — `raise_for_status` PASSES on 202 and the adapter
would report `complete: True, rows: 0` (the renamed-board-fails-GREEN
trap). Every HTML-scraping adapter must verify a marker that ONLY a
real results page carries ("Displaying", a results-container class)
and RAISE when it's absent. Fail loudly, let the next leg retry.

### 26.4 Transient 429s escape "best-effort" contracts without two guards
The 09-30 haidilao failure: ONE workstream 429 detail fetch crashed a
whole 62-board watch leg. Two layers, both pinned
(test_s23_transient_resilience.py): (1) bounded 429/503 retry with
backoff INSIDE base.fetch_text/fetch_json (2-4s, 2 retries — mock-safe
because tests never serve 429); (2) try/except around EVERY
detail_payload call site in the watch driver — an exception becomes
an error-status record (3-strike) / 'label'-confidence repost event,
never a crashed leg. When writing new call sites, wrap them.

### 26.5 WordPress route-index triage (the Trina class, closed)
For WP careers sites: read /wp-json/ from GHA egress (board_probe
--url now parses the route table and surfaces job-named routes —
`wp_routes_total`/`wp_job_routes`). Trina's verdict: 137 routes, ZERO
job-named → jobs are NOT a WP post type (theme-rendered another way;
likely hardcoded/iframe/JS). That single probe closes the hypothesis
tree: don't guess custom post types — check the route index first.
