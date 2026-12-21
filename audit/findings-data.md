# Data Audit — ATS Directory (drain of 2026-08-30)

Auditor: read-only data-audit sub-agent · Repo: `job-sourcing-research` @ `3c88ba9` (main, clean)
Scope: `ingest/data/ats_directory.db`, `ats_directory_snapshot.json`, `ats_seed/*.json`, `tracker.db`, resolver code path (`jobsearch.ats_resolve`).
Method: Python + `sqlite3.connect('file:...?mode=ro', uri=True)` everywhere; no repo files modified; no pytest; no git state changes. The DB was additionally verified byte-identical to the committed blob (`git hash-object` == `git rev-parse HEAD:ingest/data/ats_directory.db` → `e3c6bc9d…`; snapshot likewise → `31a1f60d…`).

---

## 1. Integrity — ALL OK

| Check | Result |
|---|---|
| `PRAGMA integrity_check` | **ok** (single row) |
| Sidecars | `ats_directory.db-wal` **present but 0 bytes**; `ats_directory.db-shm` present, 32,768 B |
| WAL semantics | `journal_mode=wal` (persisted). `PRAGMA wal_checkpoint(PASSIVE)` on the ro connection → **(0, 0, 0)** = not busy, 0 WAL frames, 0 checkpointed → **fully checkpointed; nothing unmerged**. The workflow's `wal_checkpoint(TRUNCATE)` semantics held (WAL truncated to empty). The lingering `-shm` is a stale shared-memory index (git-ignored via `ingest/data/*`); harmless with a 0-byte WAL, safe to delete. |
| Tables | 1 table `directory` (+ autoindex for PK) |
| Schema | `directory(ats TEXT NOT NULL, slug TEXT NOT NULL, company TEXT DEFAULT '', job_count INTEGER, status TEXT DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0, last_probed_at TEXT, PRIMARY KEY(ats, slug))` — matches `ingest/scripts/build_ats_directory.py` exactly |
| Row count | **15,872** |
| DB size | 363 pages × 4096 B ≈ 1.42 MiB |
| `last_probed_at` | 2026-08-29T09:49:32 → 2026-08-30T11:07:53 (6,290 rows on 08-29 via local daemon; 9,582 on 08-30 via GitHub Actions `ats-drain.yml`); 0 NULLs |

`tracker.db`: exists, `integrity_check` ok, WAL-less, 9 tables.

## 2. Headline numbers vs ground truth — EXACT MATCH, zero drift

Reproduced straight from the DB (`SELECT status, COUNT(*)…`):

| Metric | Ground truth (2026-08-30 drain) | DB (measured) | Verdict |
|---|---|---|---|
| Total slugs probed | 15,872 | **15,872** | ✅ |
| Live boards | 9,694 | **9,694** | ✅ |
| Dead | 6,164 | **6,164** | ✅ |
| Error | 14 | **14** (11 greenhouse + 3 lever) | ✅ |
| Pending | 0 | **0** | ✅ |
| Jobs on live boards | 264,781 | **264,781** (`SUM(job_count)` where live) | ✅ |

Live rate 61.1% (9,694/15,872). Jobs on non-live rows: 0 (clean). All 14 error rows: `attempts=1`, `job_count=0`, `company=''`, probed 08-29/08-30 — transient errors never retried (below the `_MAX_ATTEMPTS=2` cap; the CI gate only re-kicks on `pending>0`, so they are permanently parked for manual triage).

## 3. Snapshot vs DB — PERFECT consistency

`ats_directory_snapshot.json` (1.26 MB, committed; exported 2026-08-30T11:07:53Z from the CI runner — `source_db=/home/runner/work/…`):

- Boards: **9,694 = 9,694** DB live rows; (platform, slug) sets identical **both directions** (0 snapshot-only, 0 DB-only).
- `job_count`: **0 mismatches**. `company`: **0 mismatches**. No duplicate board entries; no empty `board_url`.
- `counts` block = DB status counts exactly: `dead 6164, error 14, live 9694, live_exported 9694, total_jobs_on_live_boards 264781`.
- Field asymmetry (by design, not drift): snapshot carries derived `board_url`; it omits `status/attempts/last_probed_at` (live-only export). Board fields present in all 9,694 entries: `platform, slug, company, job_count, board_url`.
- Cross-backend resolver check (DB path hidden → snapshot backend): identical resolutions for stripe/openai/anthropic/nvidia; snapshot `stats()` = `{'live': 9694, 'live_exported': 9694}`.

## 4. Sanity distributions

**Per-ATS (all statuses / live):**

| ATS | seeded | live | live % | dead | error | live jobs | avg jobs/board |
|---|---|---|---|---|---|---|---|
| greenhouse | 8,333 | 5,285 | 63.4% | 3,037 | 11 | **162,699** (61.4%) | 30.8 |
| lever | 4,368 | 1,962 | 44.9% | 2,403 | 3 | 57,930 | 29.5 |
| ashby | 3,161 | 2,437 | 77.1% | 724 | 0 | 43,143 | 17.7 |
| smartrecruiters | 10 (curated, in-code) | 10 | 100% | 0 | 0 | 1,009 | 100.9 |
| workday | 12,884 seed entries | **0** | — | — | — | — | not drained (by design, Phase-2) |
| **workable** | — | **0** | — | — | — | — | **see DRIFT-1** |

- Greenhouse dominates company count (5,285 = 54.5% of live) **and** job total — as expected.
- "Ashby boards carry huge job counts" is **not supported**: ashby avg 17.7 jobs/board (lowest); only one ashby board in the overall top-10 (`bjakcareer` #7). Ashby does hold notable single boards (openai 758, airwallex 608, snowflake 389).

**Top 10 live boards by job_count** (max = 4,981; **no absurd values** — nothing > 10k, no 1M-class, no negatives, no NULLs among live):

| # | ATS | slug | company | jobs |
|---|---|---|---|---|
| 1 | greenhouse | svetness | (empty) | 4,981 |
| 2 | lever | tsmg | (empty) | 4,167 |
| 3 | lever | jobgether | (empty) | 4,081 |
| 4 | lever | boxlunch | (empty) | 3,642 |
| 5 | greenhouse | pulse | (empty) | 2,649 |
| 6 | greenhouse | bayada | (empty) | 2,576 |
| 7 | ashby | bjakcareer | "Bjak " | 2,569 |
| 8 | greenhouse | spacex | (empty) | 2,236 |
| 9 | greenhouse | andurilindustries | (empty) | 2,176 |
| 10 | lever | globalelitecareers | (empty) | 1,997 |

Top-10 sum = 31,074 jobs (11.7% of total) — healthy concentration, no monopoly outlier.

**Live boards with 0 jobs: 1,249 (12.9% of live)** — ashby 196, greenhouse 667, lever 383, smartrecruiters 3 (`Nvidia`, `Visa`, `Ubisoft`).
Classification: **plausible, not a data bug** — a 200-OK board with an empty jobs array is a real state (hiring freeze / tiny company). 199 of them carry learned company names (Abe, Aclima, Alpha, Artemis, Astral, Atomic Industries, Beacons, Billie, …), i.e. genuine boards with no open postings. No NULL/NULL-adjacent counts anywhere. Caveat: ashby's probe counts `"title":` markers in server-rendered HTML — a client-side-rendered board could read 0; spot-re-probe before canonizing any single 0.

**Duplicates:**
- Same (ats, slug) twice: **0** (PK enforced; 15,872 distinct pairs = row count). No bug.
- Same slug live under ≥2 ATSes: **83** — fine per spec (e.g. `glide` live on ashby+greenhouse+lever; `aiwyn`, `aleph`, `anyscale`, `brightwheel`, `caribou`, …). The resolver handles multi-platform results by job_count ranking.

## 5. Company-name quality

- **7,247 / 9,694 (74.8%) live rows have empty company**: *all* 5,285 greenhouse rows and *all* 1,962 lever rows. Lever is a documented limitation (name absent from the postings response). **Greenhouse is a data bug** → see DATA-BUG-1.
- Only ashby (2,437, learned from HTML `organization` name) and smartrecruiters (10, company=slug by design) carry names: 2,447 named boards (25.2%).
- **30 ashby names with trailing whitespace** (`"Bjak "`, `"AMBOSS "`, `"Dovetail "`, `"Flowhub "`) — HTML-regex extraction artifact → QUALITY-1.
- No error-payload names: 0 rows with HTML tags, `{`, newlines, `error/404/not found/null`, > 100 chars (longest = 44). No name set on dead/error rows (probe overwrites with '' — clean state machine).
- 50 live rows where company == slug (10 smartrecruiters by design + 40 ashby where org name equals slug).

## 6. Resolver spot checks (real code path, `PYTHONPATH=ingest`, `jobsearch.ats_resolve`)

`AtsDirectory()` → `mode='db'` (DB backend preferred, snapshot fallback intact). `stats()` returns the full per-ATS/status map (totals match §2).

| Query | Result | Verdict |
|---|---|---|
| `resolve('stripe')` | greenhouse/stripe, 573 jobs, `https://boards.greenhouse.io/stripe` | ✅ (captured payload `api_17_greenhouse_stripe.json` showed 578 — normal live drift) |
| `resolve('openai')` | ashby/openai, 758 jobs, company "OpenAI" | ✅ (no greenhouse/lever openai board — correct) |
| `resolve('anthropic')` | greenhouse/anthropic, 571 jobs | ✅ |
| `resolve('nvidia')` / `resolve('NVIDIA')` | **[] — no resolution** | ❌ → DATA-BUG-2 |
| `resolve('Nvidia')` | smartrecruiters/**Nvidia**, live, **0 jobs** | the only NVIDIA row in the DB |
| `resolve_slug('smartrecruiters','nvidia')` | None; `('smartrecruiters','Nvidia')` → the 0-job board | case-sensitivity demonstrated |
| `resolve('Dovetail')` / `resolve('Snowflake')` | ashby boards (5 / 389 jobs) via slug pass | ✅ name pass works for ashby names |

### The NVIDIA question (feeds the current NVIDIA sourcing workstream)

1. **NVIDIA appears in the DB exactly once**: `ats=smartrecruiters, slug='Nvidia'` (capital N), `status=live`, `job_count=0`, `company='Nvidia'` — a live SmartRecruiters company entity with **zero postings**. **No greenhouse board** (no `nvidia` slug under greenhouse/lever/ashby). So the drained directory currently contributes **0 NVIDIA jobs**.
2. **Resolver cannot find it**: `resolve('nvidia')` and `resolve('NVIDIA')` return `[]` because `company_slug_candidates()` always lowercases while the directory lookups are BINARY-collation exact matches against the mixed-case slug `'Nvidia'` (and the name pass compares `'NVIDIA'` ≠ `'Nvidia'` case-sensitively too). Only the exact string "Nvidia" resolves. → DATA-BUG-2.
3. **Where NVIDIA's jobs actually live (per this repo's own data)**: Workday. The seed `workday_companies.json` contains `nvidia|wd5|nvidiaexternalcareersite` and `nvidia|wd5|nvidiaexternalcareersitehardware` (plus two junk-shaped near-duplicates `wd5|wd1|…` — see QUALITY-3). The repo's research already established the path: `nvidia.wd5.myworkdayjobs.com` per-tenant subdomain resolves (only the bare `wd1/wd3/wd5` parents are DNS-sinkholed), CXS JSON via POST with browser-ish headers. **Recommendation: for the NVIDIA workstream, go Workday-CXS-direct (or run the planned Workday drain) — the ATS directory will not source NVIDIA jobs as-is, and even the resolver needs the case fix to see the (empty) SmartRecruiters board.**

## 7. Seeds

Files in `ingest/data/ats_seed/`: `ashby_companies.json` (3,161), `greenhouse_companies.json` (8,333), `lever_companies.json` (4,368), `workday_companies.json` (12,884). All pure JSON **arrays of strings** (no per-entry metadata fields), all lowercase, no intra-file duplicates, no empty strings.

- Seed→DB fidelity: for ashby/greenhouse/lever the DB slug sets equal the seed sets **exactly** (0 diff either direction). No smartrecruiters seed file — its 10 slugs are hard-coded in `build_ats_directory.py` (4 of them mixed-case → DATA-BUG-2).
- **Pending queue: 0** (drain complete; the daily 06:00 UTC cron now no-ops at the gate).
- **Workday seed for the planned drain**: 12,884 entries (docs say ~12,886 → DRIFT-2), each a pipe-triple `tenant|instance|board`, e.g. `21cf|wd1|domestic`, `23andme|wd5|23`. Distinct tenants: **3,614**; distinct (tenant, instance) pairs: 3,781; 1,170 tenants have >1 board; 15 distinct instances (wd1 8,841 / wd5 1,652 / wd3 1,521 / wd12 276 / wd103 128 / wd501 122 / wd503 95 / wd108 92 / wd10 65 / wd105 52 / wd115 17 / wd102 8 / wd502 13 / wd504 1 / wd107 1). All entries have exactly 2 pipes; all lowercase (note: repo research found Workday site IDs can be case-sensitive, e.g. PayPal needed `PayPal` — lowercased board names may need case restoration).
- **⚠ Seed-shape anomaly (matters for the Workday drain)**: **6,055 entries (47%) have a first part that itself starts with `wd`** (e.g. `wd102|wd1|biteracareers`, `wd103|wd1|accenturecareers`) and **2,480 have part1 == part2** (`wd1|wd1|160over90us`, …). These cannot be naively reconstructed as `{tenant}.{instance}.myworkdayjobs.com` (that would yield `wd1.wd1.myworkdayjobs.com` — nonsense). They appear to encode instance-only hosts (e.g. `wd103.myworkdayjobs.com`) under a second dataset convention — and at least some are near-duplicates of well-formed entries (NVIDIA: `nvidia|wd5|nvidiaexternalcareersite` **and** `wd5|wd1|nvidiaexternalcareersite`). The Workday drain design must branch on this shape and dedupe first; otherwise ~half the probes would hit invalid hosts. → QUALITY-3.

## 8. tracker.db (search pipeline, read-only)

Exists (`ingest/data/tracker.db`, 660 KB), integrity ok. Tables: schema_version, jobs, sqlite_sequence, llm_cache, quarantine, telemetry, runs, source_stats, alert_log. **`jobs`: 166 rows** (130 distinct companies) across 22 sources — incl. `Workable` (4+1 jobs, its global endpoint) and per-board sources (`Greenhouse.coinbase`, `Ashby.linear`, `SmartRecruiters.averydennison`, `Personio.kiwigrid`, …). Note: Workable shows up **here** (as a source adapter fed by the global search endpoint) but not in the ATS directory — see DRIFT-1.

---

# Classified findings

## DATA-BUG (2)

1. **Greenhouse company names were never captured.** `probe_greenhouse()` reads `meta.company_name` from `boards-api.greenhouse.io/v1/boards/{slug}/jobs`, but real captured payloads (repo's own `research_data/api_17_greenhouse_stripe.json`: `meta={'total': 578}`; `api_07_greenhouse.json`: `meta={'total': 196}`) show the jobs endpoint's `meta` carries only `total` — no company_name. Result: **all 5,285 greenhouse live rows have company=''**; with lever's by-design gap, 74.8% of live boards are unnamed, and the resolver's name-corroboration pass only covers ashby/smartrecruiters (2,447 boards). Fix: fetch `/v1/boards/{slug}` (board detail, returns `"name"`) or a one-shot backfill pass.
2. **Mixed-case curated slugs break resolver lookups.** 4 smartrecruiters slugs are stored with capitals (`ServiceNow`, `Visa`, `Nvidia`, `Ubisoft`); `company_slug_candidates()` always lowercases, and `_live_by_slug`/`_live_by_company_name`/`resolve_slug` use case-sensitive (BINARY) equality — violating the module's own "Directory slugs are lowercase" invariant. Demonstrated: `resolve('nvidia')` → `[]` while `resolve('Nvidia')` → the board. Fix: store these 4 lowercase (SmartRecruiters API is case-insensitive for company ids) or use `COLLATE NOCASE`/normalized comparisons in the resolver.

## DRIFT (4)

1. **"Workable" is not a directory surface.** worklog.md:734 claims the final directory spans "ashby/greenhouse/lever/smartrecruiters/**workable**" (the ats-drain.yml comment also lists Workable), but the DB contains **zero workable rows** — the prober has no workable probe and no workable seed. Actual surfaces: greenhouse, lever, ashby, smartrecruiters (Workable jobs flow through the search pipeline's global endpoint instead). Any doc/plan counting 5 directory surfaces is off by one.
2. **Workday seed count**: 12,884 entries measured vs "~12,886" documented (PLAN.md:141; build-script docstring says 12.9k). Trivial, but the plan quotes the number twice.
3. **Stale docstrings about gitignore policy**: `jobsearch/ats_resolve.py` ("the DB is gitignored data") and `scripts/export_ats_directory.py` ("gitignored data that dies with the container") — the `.gitignore` force-includes both DB and snapshot (`!ingest/data/ats_directory.db`) and they are committed (policy adopted after the sandbox data-loss incident, worklog.md:585).
4. **Live-rate framing**: worklog.md:720 says "~25% of slugs live"; measured live rate is **61.1%** (was already ~61% mid-drain). Understated ~2.4×. (Related minor expectation drift: "ashby boards carry huge job counts" — greenhouse dominates both counts and totals; ashby has the *lowest* avg jobs/board of the three big surfaces.)

## QUALITY (4)

1. **30 ashby company names with trailing whitespace** (`"Bjak "`, `"AMBOSS "`, `"Dovetail "`, `"Flowhub "`, `"EngFlow "`, …) — regex extraction artifact; one-line TRIM cleanup.
2. **1,249 live boards with job_count=0** (ashby 196 / greenhouse 667 / lever 383 / smartrecruiters 3). Classified plausible (live board, no open postings; 199 have learned company names of real tiny companies). Not a bug — but treat 0 as "unverified-empty" if used for ranking/filters; no NULLs or negatives anywhere.
3. **Workday seed anomalies for the planned drain**: 47% of entries have `wd*` as the tenant part and 2,480 have tenant==instance (`wd1|wd1|board`) — a second (buggy or differently-conventioned) dataset shape that also creates near-duplicate boards (NVIDIA ×2 conventions). Needs dedupe + shape validation before probing; also note all-lowercase board names vs Workday's case-sensitive site IDs (repo's own PayPal finding). Also mislabeled in docs as "tenant slugs" — they are board-level triples (3,614 actual tenants).
4. **14 parked error rows** (11 greenhouse, 3 lever; all attempts=1): transient errors that will never auto-retry (CI gate keys on `pending>0` only). One `--retry-errors` sweep would likely clear most. Plus stale local artifacts: heartbeat frozen 2026-08-29T11:15:53, prober log covers only the 104 local batches (the finish ran in GitHub Actions on 08-30); harmless but misleading when reading the data dir.

## OK-BUT-NOTE (5)

1. Stale `-wal` (0 bytes) / `-shm` (32 KB) sidecars sit next to the committed DB — fully checkpointed, nothing unmerged, git-ignored; the `-shm` can be deleted anytime.
2. 83 slugs are live on 2+ ATSes (`glide` on 3) — legitimate; the resolver ranks multi-platform hits by job_count. Zero same-(ats,slug) duplicates (PK holds).
3. Snapshot provenance: exported from the GitHub Actions runner (`source_db=/home/runner/work/…`), 2026-08-30T11:07:53Z — the DB's last write (11:14) post-dates the export by ~7 min (final checkpoint commit), but all measured live values agree exactly, so the committed pair is coherent.
4. Top board is 4,981 jobs (svetness/greenhouse) — no 1M-class absurdities; top-10 hold 11.7% of all jobs.
5. tracker.db is small but healthy: 166 jobs, 130 companies, 22 sources, integrity ok — the search pipeline DB is unrelated in size/scope to the directory (by design: the directory maps boards, it does not store jobs).

---

## Verification commands (all read-only)

```bash
sqlite3 'file:ingest/data/ats_directory.db?mode=ro' 'PRAGMA integrity_check; SELECT status, COUNT(*) FROM directory GROUP BY status; SELECT SUM(job_count) FROM directory WHERE status="live";'
PYTHONPATH=ingest python3 -c "from jobsearch.ats_resolve import AtsDirectory; d=AtsDirectory(); print(d.mode, d.stats()); print(d.resolve('stripe'), d.resolve('nvidia'))"
```

## Recommended next actions (priority order)

1. **NVIDIA workstream**: source NVIDIA jobs via Workday CXS directly (`nvidia.wd5.myworkdayjobs.com`, boards `nvidiaexternalcareersite` + `…hardware`) — the directory has no NVIDIA jobs, and the resolver can't see its one row without the case fix.
2. Fix DATA-BUG-2 (lowercase the 4 curated smartrecruiters slugs or NOCASE the resolver lookups) — tiny change, unblocks name→board resolution for ServiceNow/Visa/Nvidia/Ubisoft.
3. Backfill greenhouse company names (board-detail endpoint) → turns on name-corroboration for 54% of live boards.
4. Before the Workday drain: dedupe + shape-validate the 12,884 seed entries (the 47% `wd*`-tenant subset and the 2,480 `wd1|wd1|…` rows), and re-check board-name casing against case-sensitive site IDs.
5. Optional hygiene: TRIM the 30 ashby names; one `--retry-errors` sweep for the 14 parked errors; refresh the stale heartbeat/prober-log artifacts; correct worklog.md:734 (drop "workable") and the two stale "gitignored" docstrings.
