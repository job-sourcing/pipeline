# S30 distillations — the RE-wave round (2026-10-11)

## The adapter-class discovery recipe (generalizable)

The repeatable sequence that produced 5 classes in one session:

1. **Census hints → live API probes.** Round the candidates'
   surfaces with plain urllib (status + title evidence). A 200 with
   0 real postings means DEAD (smartrecruiters returns 200 for ANY
   slug — totalFound=0 is the tell; the 'conflux' placeholder had a
   2019 lorem-ipsum posting with title == company name).
2. **HTML-first for JS portals.** Before reaching for a browser,
   fetch the page and grep for: ld+json JobPosting blocks (iCIMS +
   Trakstar detail pages carry FULL structured postings incl.
   datePosted/employmentType/baseSalary), SSR'd list markup, and
   JS-config JSON islands (Paycom's configsFromHost embeds the
   sessionJWT; MokaHR's `<input id="init-data">` holds the whole
   first page of jobs).
3. **Pagination dialects must be probed, never assumed.** This
   round's live lessons: iCIMS ignores `page=` and pages via
   `?pr={N-1}` (page INDEX, and needs `searchRelation=keyword_all`
   — `pr` alone serves 0 rows); Trakstar ignores `page=` and pages
   via `?p=N`; Lever/Greenhouse are single-call. VERIFY page 2
   returns DISJOINT rows before writing the walker.
4. **ld+json needs `strict=False`.** Schema.org blocks in the wild
   contain raw `\n`/`\t` control characters inside JSON strings —
   `json.loads(s)` raises; `json.loads(s, strict=False)` parses.
5. **Dead-path vs dead-board.** A 403 on /careers can be a decoy:
   A123's /careers 403s (CN WAF) but /join_us.html (the homepage's
   actual link) 200s from the SAME egress with full SSR data. Find
   the homepage's own careers link before declaring a board dead.

## The Paycom "sprawl" crack (no browser needed)

The new Paycom career portals (portal-applicant-tracking.{region}
.paycomonline.net) are systematically crackable statically:
1. GET the portal page → regex `sessionJWT` out of the embedded
   configsFromHost (minted per view; RS256).
2. POST {base}api/ats/job-posting-previews/search with headers
   Authorization/Locale/Translation-Highlights and body
   `{skip, take, filtersForQuery:{keywordSearchText, location,
   sortOption, filters}}` — the sub-keys are MANDATORY (bare
   filtersForQuery silently returns 0 jobs).
3. Descriptions are HARD-truncated server-side (~153 chars) — no
   full-JD endpoint exists in the bundle routes. Ship the preview
   as-served (honest); the englishJD detector still classifies.

## GHA retrigger chains: make dispatch inputs propagate

When a workflow self-retriggers via the API, the retrigger payload
`-d '{"ref":"main"}'` DROPS the original dispatch inputs — a
heavy-drain dispatch only converted ONE leg. Fix: read the current
run's `github.event.inputs.*` (with defaults) into shell vars and
include them in the retrigger's inputs JSON. Then one heavy
dispatch converts the whole chain. Also: GitHub concurrency groups
cancel older PENDING runs when a newer dispatch queues — a manual
dispatch racing a self-retrigger LOSES; land it when the chain goes
idle (e.g. at the daily leg cap).

## Netlify compute-as-build (the verified mechanics)

- CLI draft deploys do NOT run remote builds (deploy records:
  build_id=null). The 0-credit remote-compute trigger is
  `POST /api/v1/sites/{site_id}/builds` with a RAW zip body +
  `?branch=<name>` → context "branch-deploy" (verify the context
  field after landing — production = 15 credits).
- Builds run on AWS us-east-2 (US egress); ~3,000 fetches/build in
  a 10-12 min envelope; results return via the branch deploy URL
  (`https://<branch>--<site>.netlify.app/results.json`) — no Blobs
  needed for small payloads.
- The real cost is QUEUE LATENCY (the free tier's single build lane
  is shared with foreign automations — measured 13.5 min wait), not
  compute. Stagger sites ≥5 min; trigger from GHA cron (never a
  local daemon — the A3 durable-state doctrine).

## Map-gap bugs surface at the gate, pins catch regressions

The hangzhou gap in `_CN_CITY_TOKENS` sat silent for three sessions
(no board had shipped a CN row through the plain-text gate until
the paycom "CN Hangzhou - Hangzhou" fixture). When adding a city,
the edit can silently DISPLACE a neighbor (shanghai was briefly
replaced by hangzhou) — the pinned geo tests caught it in the next
suite run. Lesson: token-map edits get a same-suite verify, always.
