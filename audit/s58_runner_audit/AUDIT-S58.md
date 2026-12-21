# AUDIT-S58 — the runner audit + the e2e validation (2026-12-21)

**Charter (user):** (a) push the 4x slug headroom, (b) check whether a runner
is already grinding the queue continuously and if not set one up (the
Netlify build-as-compute trick as an option, with a fresh PAT), (c) "fully
audit / validate the current process e2e".

---

## A. The runner audit — answered by measurement

**There WAS already a continuous runner: GitHub Actions.** The org repo's
lanes run with no session alive: in the last day 4 `ats-drain` legs, 18
`board-watch` checkpoints, 2 `refresh-watchdog` heartbeats, 2 `jd-refetch`
and the four role sweeps. The drain cleared **all 22,176 pending rows**
(pending 0, live 57,220, jobs 1,639,218). Its cap — 8 legs/day × 80 min — is a
**relic of the private-repo minute-scarcity era**: on a public repo GHA
minutes are free, so the cap can be raised (the lane is not the bottleneck).

**What had NO runner at all: the slug-expansion work.** Harvest/verify/
derive only ever ran inside a live session. That is the gap this round
closed, two lanes:

1. **`strbtwc/jsr-grinder`** — a GHA cron (every 20 min) that grinds the LCA
   derivation queue in 12-min chunks. Its first real chunk: **10,383
   probes, 13 real hits** (cursor 128 of 59,649 employers). State + hits
   are committed to its `grind` branch, so progress is durable and
   harvestable. `scripts/s58_harvest_grinder.py` pulls the hits into the org
   directory (live + counted + resurrecting) — 8 new live boards on the
   first harvest.
2. **`slug-harvest.yml`** (org repo) — the older-collection front as a lane:
   one Common Crawl collection per run, resumable, pools committed to
   `ingest/data/ats_seed/cc_pools/`. The 84 live 2016-2024 collections each
   hold a DIFFERENT web sample — a tenant crawled in 2019 and live today is a
   slug the 2026 crawls never saw. First run: **committed one pool**.

**The Netlify build-as-compute front — measured honestly.** It WORKS as
compute: the site is connected to the repo through a **read-only deploy key**
(no GitHub credential in Netlify at all), builds run, and the build's own
`dist/status.json` is a **readable log channel** (the build-log API is 404
for a PAT). But two hard walls make a *stateful* loop impossible there:
- **Netlify Blobs are not available in the build runtime** (`blobs
  unavailable in this runtime`) — and the blob REST API rejects a PAT
  (`Access Denied: user does not have access`).
- **Env vars cannot be set headlessly**: 403 on shared vars ("Upgrade your
  Netlify account"), 404 on the site endpoint.

So the Netlify site is kept as a **stateless probe executor** (a second
egress, 15-min chunks, free as a deploy preview — the production branch
`main` is never built after setup: `allowed_branches: ["grind"]`, verified —
a push to main triggered no build). The scheduler is GHA, which is strictly
better for this workload (30-min jobs, git storage, free minutes).

## B. The e2e validation

**DB drift (`scripts/s58_e2e_audit.py`)** — 45 randomly sampled live rows
re-probed with the SAME production contracts the drain uses: **0.0% drift,
45/45 still live**; count deltas mean −0 (the floor-vs-estimate probes
explain the positive class; worst negative −7 is ordinary job churn). The
drain's 30-day refresh is doing its job.

**The export stage** — `ats_directory_snapshot.json` carries exactly
**57,220 boards / 1,639,218 jobs on live boards**, exported 2026-12-21T18:11
from the runner — identical to the DB. Consumers traced: `ats_resolve.py`
(resolves a company → its board) and the ats-backfill / jd-refetch lanes
that turn boards into the job rows the UI bundles carry (166 per-company
bundles, 20,000-row `roles-gen.json`).

**Three evidence bugs found by the grinder's calibration** (each a real
defect in a discovery channel, not a hypothetical):
1. **A 200 + `totalFound: 0` is not a hit** — SmartRecruiters returns that for
   ANY slug (`amazoncomservices`, `amazon-com` both "live:0"). Counting them
   would seed thousands of phantom tenants. Rule: a discovery hit needs
   `jobs >= 1`; zero-job answers are tallied separately (397 in the first
   chunk).
2. **Personio's wildcard DNS serves a DEMO feed** ("General Application" +
   Lorem ipsum, 3 positions, no `<subcompany>`) for unknown slugs — `amazon`
   and `google` both "live" on it. Rejected. **The crawl-discovered DB pool is
   clean** (0/40 sampled) — this class only bites the derivation channel,
   which probes arbitrary candidates.
3. **The grinder's checkpoint counters double-counted** (a state that
   reported 88 hits for a 13-hit list): the chunk-local accumulators must be
   reset after each checkpoint. Fixed; the hits LIST was always correct.

## C. Where the 4x headroom stands

| platform | live | addressable | headroom |
|---|---|---|---|
| bamboohr | 10,506 | ~15-30k | 1.5-3x |
| workday | 1,034 | ~10k × instances | **~10x** (the triple lane) |
| personio | 3,321 | ~12k | **~3.6x** |
| lever | 1,881 | ~5-8k | **~3-4x** |
| greenhouse | 6,604 | ~8-10k | 1.2-1.5x |
| smartrecruiters | 2,857 | ~4k | 1.4x |
| icims | 2,544 | ~10k | unreachable via crawl (0/6,891) |
| taleo | 380 | ~10k | ~26x (needs crawl-path sections) |
| **total** | **57,220 live** | **~150-200k** | **~2-4x** |

**The lanes that grind it:** the drain (the DB queue, capped but raisable),
`slug-harvest` (the 84 older collections), `jsr-grinder` (the LCA
derivation long tail). All three now run with no session alive.

## D. The open queue

1. **Raise the drain's leg cap** (8/day → higher) — the minutes are free on a
   public repo; the cap is a relic. Measure the DB-write race first (the
   drain commits the DB, so concurrency must stay 1).
2. **The workday triple lane** — the pair form `tenant|wdN` resolves the
   instance (2,033/collection) and `site == tenant` works for a subset
   (live-measured `aalto|wd3` → 38 jobs); the 429 throttle is the blocker,
   and the drain's own cadence is the right place for it.
3. **The older-collection verification + seed** — the pools are landing in
   `ingest/data/ats_seed/cc_pools/`; they need the s57 verify → seed pass
   (a session or a weekly lane).
4. **The derivation long tail** — the grinder is at cursor 128/59,649 after
   one chunk; it needs days. A harvest lane (cron) should follow the grind
   so hits land without a session.
5. **The relay's own redeploy** (`api.netlify.com` is now reachable from the
   sandbox — this round patched the live route: the production site url + a
   second bearer; a fresh deploy fleet would restore redundancy).
