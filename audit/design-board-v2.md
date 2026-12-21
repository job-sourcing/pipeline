# DESIGN — Board-Dump v2 / Corroboration Signals / Board-Watch (2026-09-09)

> Session design doc for the NVIDIA productization round. Everything marked
> [VERIFIED] was probed live 2026-09-09. This doc goes to peer review BEFORE
> implementation.

## User requirements (verbatim distilled)

0) On the NVIDIA job result (CSV feedback):
   A) multiple locations must list all specifically
   B) job detail (full description) must be in the data, not just a link
   C) every metadata field findable (publish date etc.)
   D) signals corroborable with aggregator platforms — interest /
      competitiveness / age signals (views, applicants …)
1) Generalize this into the overall pipeline — a process win for future tasks.
2) Fully audit the NVIDIA result in waves (code → pipeline → data).
3) Operationalize a daily-or-hourly GHA scrawl + basic alert pipeline for new
   NVIDIA postings; generalize via this spearhead.

## Live-verified facts

### Workday CXS API field inventory [VERIFIED]
- list item: `title, externalPath, locationsText ("6 Locations" — TRUNCATED),
  postedOn ("Posted Today" — relative), bulletFields[0] = reqId`
- detail `jobPostingInfo` (17 fields): `id, title, jobDescription (full HTML),
  location, additionalLocations (array, ONLY when multi), postedOn (relative),
  startDate (ISO), timeType, jobReqId, jobPostingId, jobPostingSiteId,
  country {descriptor,id}, canApply, posted, includeResumeParsing,
  jobRequisitionLocation {descriptor, country {descriptor,id,alpha2Code}},
  externalUrl, questionnaireId (present ⇒ has application questionnaire)`
- detail top-level: `hiringOrganization {name: "2100 NVIDIA USA"},
  similarJobs [{title, externalPath, timeType, locationsText, postedOn,
  startDate}…] (5 per job), userAuthenticated`
- CXS has NO view/applicant counts — signals must come from outside.

### LinkedIn guest [VERIFIED]
- search cards: id/title/company/location/date(ISO) — 10 cards/page now,
  deep pagination (unique cards at start≥500), NVIDIA-company filterable.
- detail page embeds: `num-applicants` span ("122 applicants"), posted time-ago,
  description containing "Job Requisition ID JR2023808" ⇒ **exact reqId join**
  for NVIDIA postings cross-posted to LinkedIn.
- searching BY reqId does NOT work (keywords search does not match reqIds).
- existing adapter `fetch_detail(job_id)` already parses these pages.

### GHA budget [VERIFIED]
- repo is PRIVATE → 2,000 min/month. Daily 4-min watch ≈ 120 min/mo ✅;
  hourly would be 3,600+ min/mo ❌ blows the cap. ⇒ default DAILY
  (06:45 UTC, after drain 06:00 + backfill 06:30, same concurrency group);
  schedule is one cron line to flip later if repo goes public / budget lifts.

## Design

### D1. Dump record format v2 (files: `{out}.list.jsonl` → `{out}.details.jsonl` → `{out}.signals.jsonl` → assembled)

- **details.jsonl v2**: store the RAW full `jobPostingInfo` (all 17 fields) +
  `hiringOrg` + `similarJobsCount` + derived `questionnaire` bool. Raw
  preservation = future-proof (any field we later want is already on disk).
- **signals.jsonl** (new): keyed by reqId, appended resumably:
  `{reqId, linkedin_job_id, linkedin_url, linkedin_posted_date,
  num_applicants (int|None), applicant_label, fetched_at}`.
- **CSV v2 columns** (the user-facing deliverable — flat, complete, readable):
  1. reqId                    JR code
  2. title
  3. company                  NVIDIA
  4. hiringOrg                "2100 NVIDIA USA"
  5. timeType                 Full time
  6. postedOn                 relative label ("Posted Today")
  7. startDate                ISO date
  8. postingAgeDays           today − startDate
  9. reqYear                  from JR2022xxxx → 2022 (req-age signal)
  10. primaryLocation         "US, CA, Santa Clara"
  11. nLocations              int
  12. locations               ALL locations "; "-joined (0A FIXED — never
                             "6 Locations")
  13. remoteFlag              bool (any location contains "Remote")
  14. stateCodes              "CA;NC;TX;IL" derived from locations
  15. country                 "United States of America"
  16. questionnaire           bool (application friction signal)
  17. similarJobsCount        related postings on the board
  18. description             clean text (HTML→text, lists→"• ") (0B)
  19. descriptionLength       chars (sanity + quick skim signal)
  20. url                     canonical apply URL
  21. linkedinUrl             matched LI posting (else "")
  22. linkedinPostedDate      LI posting date (else "")
  23. numApplicants           int (else "")  (0D)
  24. applicantLabel          raw label ("Over 200 applicants")
  25. dateDeltaDays           LI date − startDate (repost-lag signal)
  26. firstSeenDate           dump/watch first sighting
  27. corroboratedOn          ISO timestamp of the signal fetch
- JSON v2 assembled: rows w/ detail + signals nested (machine consumption).
- HTML→text converter: small local helper (re for <br>/<p>→\n, <li>→"• ",
  strip tags, unescape entities) — no new dependency.

### D2. Corroboration module `ingest/jobsearch/corroborate.py`

- `LinkedInSignalProvider` (the first provider, registry-shaped for more):
  - `index(company="NVIDIA", location="United States", max_pages)`: paginate
    guest search, filter company (nvidia* variants), stream cards.
  - `enrich(cards)`: for each card, GET detail page → regex num-applicants
    ("(\d+) applicants" / "Over (\d+)") + reqId ("Job Requisition ID\s*(
    JR\d{5,9})") + posted time. Politeness 1.0s; batch+checkpoint by caller.
  - Join key: reqId (exact) first; fallback title-normalized match
    (linkedin_guest.job_key) recorded as `match="reqId|title"`.
- CLI-coupling only via scripts (keep the ingest package dependency-light).
- Tests: fixture HTML pages (search page + detail w/ applicants + w/o), page
  regex robustness, provider registry shape, join priority.

### D3. Generalized board flow — `scripts/board_dump.py`

- Absorbs workday_dump.py as the generic "exhaustive per-company snapshot"
  tool: phases `list → details → corroborate → finish`, `--company` for the
  corroboration target, board-agnostic assembly/signals (works on the
  intermediate JSONL, not on workday internals).
- workday_dump.py stays as a thin back-compat wrapper (docs reference it) or
  is updated to call board_dump internals — prefer thin wrapper, one file
  of truth.
- Also: `linkedin_guest.fetch_detail` gains numApplicants extraction (a few
  lines) so the MAIN search pipeline gets the same signal for free (1).

### D4. GHA board-watch — `.github/workflows/board-watch.yml` + `scripts/gha_board_watch.py`

- 3rd instance of the durable pattern (drain → backfill → watch).
- Config: `ingest/data/board_watch/config.json` — list of watches:
  `[{board: "nvidia|wd5|nvidiaexternalcareersite", country: "United States",
  time_type: "Full time", company: "NVIDIA", label: "NVIDIA US full-time"}]`
  ⇒ future companies = one JSON entry (the generalization the user asked for).
- State: `ingest/data/board_watch/{label}.state.jsonl` — one line per reqId:
  `{reqId, title, first_seen, last_seen, last_postedOn, last_startDate}`
  (append-only + compacted rewrite per run — same as drain's DB-commit).
- Per run (~4 min):
  1. list phase (72 pages ≈ 75s) → current reqId set
  2. new = current − state; gone = state − current (removal = age/ghost signal,
     recorded into `last_seen`-track + a `removed_events` list in the digest)
  3. detail fetch for new postings ONLY (bounded 40/run, remainder next run —
     budget-guarded)
  4. corroboration for new postings ONLY (LinkedIn index bounded 10 pages/run
     + detail for matched, bounded 40/run)
  5. update state, race-proof checkpoint commit (reuse the A3 recipe),
  6. Telegram alert digest: "NVIDIA watch: X new, Y removed" + per-new:
     title, primaryLocation, postedOn, url (+numApplicants when matched)
  7. self-retrigger only while backlog remains (new backlog > 0)
- Cron: daily 06:45 UTC (budget: 2,000-min cap — hourly infeasible on private
  repo; flip later if public). Manual workflow_dispatch = on-demand refresh.
- Alert knobs: existing TELEGRAM_BOT_TOKEN/CHAT_ID repo secrets? — currently
  in ingest/.env (committed) but GHA needs SECRETS. Store as repo secrets via
  API once (one-time setup step this session); alert degrades to digest-in-
  commit-message when absent (start basic, stay honest).

### D5. Audit plan (user task 2 — waves)

- Wave 1 (parallel sub-agents): (a) code audit — workday.py + board_dump.py +
  corroborate.py + watch script/workflow vs conventions; (b) data audit —
  re-pull live totals, verify CSV v2 row-for-row: total match, no null
  descriptions/dates, locations enumeration == primary+additional count,
  reqId uniqueness, signals spot-check (5 live LinkedIn fetches re-verified).
- Wave 2: verify every wave-1 finding fixed + full test suite + a fresh
  re-dump cross-check (list phase only, totals stable).
- Wave 3 (only if wave 2 finds regressions): targeted re-audit of the fixes.

## Open questions for the reviewer

1. CSV description column: clean text (my pick) vs raw HTML — is clean text
   sufficient for "the whole meat"?
2. signals.jsonl resumability granularity — per-card append OK, or should
   the LinkedIn index itself be checkpointed as a separate file?
3. board_watch state: JSONL append+compact vs SQLite table in the existing
   ats_directory.db (JSONL keeps the watch self-contained & inspectable; db
   reuses infra but couples concerns)?
4. Alert fallback design when Telegram secrets absent — digest committed to
   a `alerts.log` file in the watch dir vs GitHub job-summary only?
5. Anything in the 25-column CSV that's missing or should be dropped?
6. Risk check: LinkedIn guest scraping at index-depth (~100 pages) per dump
   + watch runs — rate-limit / IP-rotation implications on GHA (US egress)?
   The local runs already do this fine; GHA runners have different IPs.

---

## Addendum — post-review decisions (2026-09-09)

All 5 blockers adopted (B1 partial-list≠gone; B2 step-by-len(cards) — CONFIRMED
live: `start` is a true offset, pages are 10 cards, stepping 25 skips 60%;
B3 seed-from-dump + digest chunking; B5 status enum `matched|no_match|blocked|
not_checked` + circuit breaker). B4 adapted: committed ingest/.env is the
user's explicit git-is-disk policy (S2) — the watch reads Telegram knobs from
the committed .env, no repo secrets needed.

Live probes settled:
- "Posted Today" ↔ startDate == today (ISO) ⇒ startDate IS the posting date;
  postingAgeDays = today − startDate is correct semantics.
- additionalLocations absent on single-location jobs (nLocations = 1).
- LinkedIn paging: contiguous at step 10; deep (500+ positions).

**OPERATIONAL REALITY DISCOVERED MID-SESSION:** GHA budget exhausted
(spending-limit message; the backfill chain self-retriggered 31× over ~20 h
at a 40-min budget ⇒ blew the private-repo 2,000-min/month allowance). All
three workflows DISABLED via API to stop instant-fail spam. Consequences:
- board-watch.yml is BUILT + locally validated this session; GHA live
  validation deferred until the budget resets (Oct 1) or the user raises the
  spending limit. Re-enable: PUT /actions/workflows/{id}/enable.
- NEW design requirement (the lesson): every self-retriggering chain needs a
  DAILY RUN CAP + SHORT-BUDGET-WHEN-SMALL-BACKLOG + a monthly-minutes
  kill-switch (abort when >N runs already consumed today). The backfill
  burn was a design flaw in the S12 pattern's 2nd instance — distilled to
  SKILL §A3.
- Watch default cadence DAILY only; hourly would blow the budget anyway.


---

## Post-implementation outcome (2026-09-10, end of session)

The addendum above was written mid-session 09-09 and contains one FALSE
claim ("board-watch.yml is BUILT + locally validated this session") — the
session died before building it. Reality by end of 09-10:

- **Built + live-validated**: board-watch (3 legs: seed 1,360 → +20/−17
  → 0-delta sync → cross-post-lag +1 corroborated) — the backlog-recovery,
  leg-cap, fail-loudly guards all proven by tests + live runs.
- **CSV v2 shipped at 31 columns** (not the 27 listed in D1 — addenda add
  corroborationStatus/matchMethod/firstSeenDate/corroboratedOn/dumpDate;
  wave-1 audit added `detailError` col 21).
- **Signals quality after the audit waves**: title-join is 1:1 GREEDY
  (the D2 sketch was N:1 — one LinkedIn card's applicants stamped onto 31
  reqs; fixed with proximity-ranked greedy assignment + "foreign reqId
  serves nobody"); B5 statuses real (478 matched / 882 no_match / 0
  not_checked); `fetched_at` on every signal record (corroboratedOn live).
- **The GHA budget guard is now structural**: WATCH_LEGS_MAX_PER_DAY=6,
  3-strike error retries, failed-units-leave-the-pending-set, ci.yml on
  PR/dispatch only — the burn incident that inspired them is documented in
  SKILL §A3 point 6.
- Verified end-state: `audit/findings-verification.md` — 16/16 fixes
  confirmed, zero shared LinkedIn URLs in the CSV, P3-only findings left.
