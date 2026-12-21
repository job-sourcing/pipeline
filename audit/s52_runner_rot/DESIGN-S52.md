# DESIGN-S52 — Runner-rot repair + the unattended-ops consolidation

> Session: S52 (2026-12-16). Trigger: "it's been a couple months — check
> if any scheduled runners have been keeping things updated; examine
> the latest and adjust/fix accordingly."
> Status: v1 draft for peer review (R1: fleet consolidation + ship
> lane; R2: dead-board quarantine semantics).

## 0. The audit findings (2026-12-16, live-verified via GHA API)

**Healthy (org, free minutes):** role sweeps pm/gen/dmm (green through
Dec 15), li-board-watch (green daily), ra/weekly board watches (green
through Dec 10), csv-export (green daily, org UI artifacts @ Dec 15),
refresh-watchdog, sector-probe (803+ runs green), industry-sweep
(incl. genai_media, green Dec 12), ats-drain (steady state: live
31,289 / dead 20,306 / error 8,841; 1,008,520 jobs on live boards;
only ~27 rows/day need work — the refresh cadence 30d has caught up).

**Broken:**
1. **jd-refetch (org) DEAD since Nov 7** — `ingest/data/roles/
   jd_cache.jsonl` crossed GitHub's 100MB per-file limit (committed
   copy 100.0MB; every append >100MB → push rejected → the checkpoint
   step exits 1 → 6 failed runs/day, zero JD fills for 5.5 weeks).
   Root: `jd_refetch.py` stores JDs capped at **12,000** chars while
   the consult reads `[:4000]` (the A14 store-cap law never reached
   the org-side script; the S51 compaction was local-spike-only).
2. **board-watch (org) RED since Nov 3** — 5-6 of 6 shards fail
   daily on persistent dead boards; the csv-export CHAIN from a
   completed watch leg is skipped (shard 0 red). The failing set:
   instant-fail classes with NO degrade path (workday 429: jd /
   nvidia / canadiansolar / gea; greenhouse 404: shein; next-data
   404: ecovacs; shape-anomaly: biomere; challenge-shell: mandarin
   oriental; LIST-FAILED: netflix; empty-anomaly: tplink) + one
   streak-cap-hit board still returning 'failed' every leg forever
   (greenland, unreach_streak=127).
3. **Private repo (archive) fleet DEAD since Dec 10 01:33Z** — the
   account's GHA minutes exhausted (0-step jobs = never picked up);
   the archive repo stopped receiving state (6 days stale at
   writing). Pattern: it will reset Jan 1, re-burn by mid-Jan, die
   again. The private repo runs a DUPLICATE fleet of the org lanes.
4. **UI (strbtwc/job-explorer) data STALE since Oct 29** — the ship
   (s49_ship_explorer.sh) is session-driven only; nothing scheduled
   ships data to the UI. The UI shows gen@Oct-29 (23,515 rows; the
   current corpus is 28,812).
5. **roles-gen.json 93.0MB (org) / 97.6MB (archive)** — the same
   100MB wall at +~5MB/month (bundle growth) → hits ~Feb 2027.
6. DB drift (documented, not this round): live 36,449→31,289,
   error 4,054→8,841 over 6 weeks — organic board churn + the
   workday-429 class; error reclaim is ~2 rows/day (the error-sweep
   claim order is deliberate but glacial). Needs an error-kind
   taxonomy (429-retryable vs dead) — S53 design.

## 1. S52-A — the jd_cache unstick (P0, implements SKILL §A14 verbatim)

Policy everywhere (the store-cap law):
- **STORE cap = READ cap**: desc stored at ≤4,200 chars (consult
  reads `[:4000]`; margin for overlap gates). `MAX_FETCH_LEN
  12000→4200`.
- **Merge-time compaction**: every rewrite of the cache truncates
  descs to 4,200 and enforces a size cap: >85MB estimate → evict
  oldest-fetched_at rows first until ≤80MB; >97MB after eviction →
  fail loudly (refuse to commit).
- **Referenced-filter (session/mirror-side compaction)**: rows keyed
  (source,url) not present in any current family bundle
  (roles-{pm,dmm,gen}.json jobs) are dead weight (14,256 of 31,001
  rows today; referenced+truncated = **57.6MB**). The mirror's
  union-merge gains the same truncation+filter+cap so a stale
  archive-side copy can never re-inflate the merged cache.
- Ships: jd_refetch.py `_write_cache` (runner-side guard), the
  mirror PYJD merge (session-side), a one-off compaction applied to
  BOTH repos' caches now (org first — the runtime; then the archive
  BEFORE the mirror round, else the merge resurrects orphans).

Measured outcomes: 100.0MB→~58MB both sides; headroom ≈ 40MB ≈
100+ days of natural growth (~0.4MB/day new keys) before the 85MB
guard even begins evicting.

## 2. S52-B — board-watch green-again (P0)

Two mechanisms, both following EXISTING contracts:

**B1 — the 429-degrade**: a workday/greenhouse HTTP 429 on the list
fetch is a SOURCE rate-wall — the exact S37-W1 `source_blocked`
contract (LinkedIn invented it; workday gets it too): state
untouched, alerts.log + summary loud, `source_blocked_streak`
bump (14-cap), verdict 'source_blocked' maps GREEN at the run gate,
in-run deferred-retry still applies, auto-recovers when the egress
re-serves. Classification point: run_watch's exception chain, a
duck-typed `_rate_limited(exc)` check (urllib `.code == 429`,
requests `response.status_code == 429`, str-contains fallback).

**B2 — the dead-board quarantine**: the retirement-review path
productized. A `.quarantine.json` marker per board (data-side state
the runner can write; flows via the checkpoint FILES pattern which
gains `\.quarantine\.json$`). Three triggers:
1. streak caps hit (egress/unreach/source_blocked/429): cap-hit now
   WRITES the marker instead of returning 'failed' forever;
2. NEW hard-fail streak: a 'failed' verdict bumps `fail_streak` in
   legs.json (reset on success); at cap 10 → marker + verdict
   'quarantined';
3. session-side seeding: boards with 6 weeks of daily red get
   markers NOW (the lane is red today; waiting 10 more days of red
   before the auto-quarantine binds is pointless).
main() skips quarantined watches (summary note, zero fetch cost,
verdict 'quarantined' — NOT failed; the results JSON carries it).
Revive = delete the marker (session-side; a dormant-lane auto-revive
is a future refinement, documented in PLAN).

Seed set (from the Dec 16 shard logs + 6-week run history):
quarantine shein, ecovacsus, biomere, mandarinoriental, netflix,
tplink, greenland (7). Degrade-only: jd, nvidia, canadiansolar, gea.
CHECKPOINT-FILES regex updated in board-watch.yml + the gj/li/cf/ra/
weekly/dormant variants.

Expected outcome: all 6 shards GREEN day-1; the 4 429-boards
degrade-and-retry daily (workday walls are intermittent); the 7 dead
boards frozen (state intact) pending session-side revive/retire.

## 3. S52-C — the unattended-ops consolidation (R1 review)

The architecture completes the S50 "org = THE GHA runtime" doctrine:
- ALL scheduled runtime lives on the org repo (public = free,
  unlimited minutes).
- ONE new org workflow **`mirror-ship.yml`** (cron 2x/day, ~15 min
  budget, concurrency-serialized): runs `build_public_mirror.sh`
  (SRC = a PAT-clone of the private archive, DEST = the workflow's
  own checkout of the org) → the full 9-incident-hardened two-way
  sync; then `s49_ship_explorer.sh`-equivalent ships the UI bundles
  to strbtwc/job-explorer. Pushes: archive + explorer via GH_PAT,
  org via PAT/GITHUB_TOKEN.
- The vault (ingest/.env) gains `GH_PAT` (the account PAT; rides
  INGEST_ENV to the org secret — the same secret-injection pattern
  the vendor keys already use; the public repo NEVER commits it).
- The private repo's DUPLICATE schedules get **disabled** via API
  (`PUT .../actions/workflows/{id}/disable` for every workflow with
  a schedule; workflow_dispatch stays available for adhoc). Rationale:
  2,000 min/mo burned to mid-month death + 3 weeks/month of dark
  archive vs ZERO private minutes under the consolidation.
- Fallback: if the ship lane fails, the mirror is still
  session-runnable (the current mechanism, unchanged).

Risks addressed in the design: the mirror script's path assumptions
(MIRROR_SRC env — already parameterized; the DEST is the workflow's
own checkout; secrets never enter the public repo — the mirror's
exclusion list already covers ingest/.env); GHA runner disk (the
private clone is ~1.8GB — depth-1 clone keeps it ~500MB; the runner
has 14GB free); WAF-free (all github.com pushes).

## 4. S52-D — the roles-gen bundle cap (P1)

`role_sweep.py`'s bundle builder emits ALL merged rows (28,812 gen →
93MB). Cap: keep the NEWEST `postedOn` N=20,000 rows per family
(pm/dmm never bind; gen → ~64MB stable forever). The corpus and
coverage files (the system of record) are untouched — the bundle is
a UI/exchange projection. The envelope keeps honest counters
(`rowsKept`, `rowsDroppedOld`). Pin test: bundle ≤ 75MB post-build.

## 5. Sequencing

A (cache) → B (watch) → tests → mirror round → verify org lanes →
C (mirror-ship lane + private fleet disable) → D (bundle cap) →
close-out. Every step pushed immediately (git-is-disk); /home/sync
tarball at close.
