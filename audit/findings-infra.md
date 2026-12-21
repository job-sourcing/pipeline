# Infrastructure Audit — GHA drain, checkpoint pattern, recovery tooling, packaging

**Scope:** `.github/workflows/ats-drain.yml`, `scripts/gha_drain.py`, checkpoint
bash (in-workflow), `scripts/ats_prober_daemon.py`, `scripts/export_ats_directory.py`,
`ingest/scripts/build_ats_directory.py`, `scripts/careerjet_allowlist/*`,
`scripts/usajobs_reregister.py`, packaging (`ingest/pyproject.toml`,
`ingest/bootstrap.sh`), `.gitignore`.
**Repo state:** `3c88ba9` (main), clean tree. Read-only audit: `yaml.safe_load`,
`bash -n`, `python -m py_compile`, live import-chain probe, read-only sqlite
queries, `git show/log/ls-files/check-ignore` only. No pytest run, no state
changes.
**Date:** 2026-09-10 (auditor: infra sub-agent).

---

## Summary table

| # | Sev | Area | Finding (short) |
|---|-----|------|-----------------|
| F1 | **P1** | workflow checkpoint | Push failure after 3 attempts → job stays **green** (`::warning::` only) → silent per-leg loss, and under a *persistent* push failure the chain re-dispatches forever (~100 min/leg, zero progress) |
| F2 | **P2** | gha_drain.py | Unconditional `ATS_PROBER_DAEMON=1` bypasses the live-daemon heartbeat refusal → double-probe race for supported *local* gha_drain runs |
| F3 | **P2** | careerjet_allowlist/06 | Hardcoded live Firecrawl API key (`fc-…`) in committed code — violates the env-only-credentials doctrine |
| F4 | **P2** | gha_drain/build | `--retry-errors` sweep is **dead code in the drain context** — error rows never auto-retried; "complete" declared with reclaimable errors (bites the planned Workday S5-2 re-seed) |
| F5 | P3 | gha_drain.py | "always exits 0" contract false: unhandled exceptions skip `DRAIN_RESULT` emission → re-trigger skipped → ≤24 h stall until safety cron |
| F6 | P3 | gha_drain.py | Shrunk batch (25) can still exceed the 300 s subprocess timeout (25×15.3 s = 383 s) → counted as failure; 5 consecutive slow batches abort the leg |
| F7 | P3 | workflow checkpoint | WAL-checkpoint runs *before* the `/tmp` rescue copy; a stale snapshot is committed if the Export step failed |
| F8 | P3 | workflow gate | `if: env.DRAIN_PENDING != '0'` is true when unset (custom `if` replaces implicit `success()`) → gate failure cascades into drain/export/checkpoint; bad-DB clobber is only blocked by an *incidental* STATS subshell failure |
| F9 | P3 | workflow | `timeout-minutes` job kill may skip `if: always()` steps (timeout ≠ cancel) — UNCERTAIN; margin to 110 min is ~12 min worst-case |
| F10 | P3 | ats_prober_daemon.py | Double-timeout path `continue`s *before* `batches += 1` → 400-batch cap doesn't bound it; heartbeat goes stale during slow streaks while the daemon is still alive |
| F11 | P3 | usajobs_reregister.py | Unanchored hex-32 key fallback **still present** (prior-review P3), and the key poll doesn't filter by email subject |
| F12 | P3 | workflow comment | Comment claims Workable is probed; `PROBES` covers 4 ATSes (doc drift, "Big-5") |
| F13 | P3 | workflow schedule | GitHub disables scheduled workflows after 60 days of repo inactivity → the "auto-drain future re-seeds" guarantee silently expires |
| F14 | P3 | bootstrap.sh | Pre-existing-but-broken `.venv` passes the existence check → activate + pip fails under `set -e` → whole bootstrap aborts (fallback only covers creation failure) |
| F15 | P3 | build_ats_directory.py | "refusing to start" (daemon heartbeat) exits rc 0 → gha_drain would count it as an ok batch (defense-in-depth gap; currently unreachable on GHA) |

**Counts:** P0 = 0 · P1 = 1 · P2 = 3 · P3 = 11 (15 total).

---

## Verified-OK (explicit scope questions answered, no finding)

1. **YAML validity** — `yaml.safe_load` passes; triggers, permissions,
   concurrency, timeout, 8 steps parse as expected. All bash `run:` blocks pass
   `bash -n`. All five Python scripts pass `python -m py_compile`.
2. **Permissions** (`ats-drain.yml:23-25`) — `contents: write` (push) +
   `actions: write` (workflow-dispatch API) are each *minimal-necessary*; not
   over-broad. No `secrets.*` besides the built-in `GITHUB_TOKEN`.
3. **Concurrency** (`:27-29`) — static group `ats-drain`,
   `cancel-in-progress: false`: legs are serialized; a cron/manual dispatch
   landing mid-leg queues (never cancels the running leg). GitHub's
   queued-run-replacement (only 1 pending run per group) is safe here because
   every queued run does equivalent drain work. **Cross-leg checkpoint push
   races are impossible by construction** — verified.
4. **Budget math** — worst case: loop enters at t≈4799 s; one batch timeout
   (300 s) + one shrink retry timeout (300 s) = ≤600 s overshoot → drain ≤
   5400 s (90 min). + checkout (13 MiB repo, 47 commits — full clone is
   seconds; consistent with the ~0.2 min no-op claim) + setup-python + `pip
   install -e` + export + checkpoint ≈ 5–8 min ⇒ **≤ ~98 min < 110 min
   timeout**. Sound, margin ~12 min (see F9).
5. **Pending gate false-negative/false-positive** — no false-negative found:
   the committed DB is ground truth at trigger time; `status='pending'` rows
   always have `attempts=0` (attempts only increments together with a status
   change — `build_ats_directory.py:312-317`), so they are always claimable.
   False-positive requires a schema violation (unreachable in current code).
   No-op cost = checkout + gate only. Sound.
6. **`[skip ci]`** (`:101`) — correct: in the HEAD commit of the push; only
   suppresses *push*-triggered workflows (none exist); does **not** affect
   `schedule`/`workflow_dispatch`, so the safety cron keeps firing. Verified
   live: `git log` shows checkpoint commits with the marker on main.
7. **`fetch-depth: 0`** (`:38`) — required for the reset-to-latest-tip
   semantics of the race-proof loop; cost negligible for this repo size.
8. **Egress / secrets on the runner** — drain path hits only
   `boards-api.greenhouse.io`, `api.lever.co`, `jobs.ashbyhq.com`,
   `api.smartrecruiters.com` (public, unauthenticated, custom UA —
   `build_ats_directory.py:150-235`). Import chain verified live:
   `jobsearch.net` / `jobsearch.ats_resolve` / `jobsearch.dedup` are
   stdlib-only and never load `ingest/.env` (no `load_config()` anywhere in
   the drain path). **No Careerjet/USAJobs/allowlist-bound/credentialed
   endpoints.** (Caveat noted under F3/observations: `.env` is committed by
   policy S2 and rides along on every runner checkout.)
9. **Git identity** — `user.name`/`user.email` set before the commit loop
   (`:86-87`); commit failure aborts via `set -e` (red, surfaced).
10. **`$GITHUB_ENV` emission** — `DRAIN_RESULT` and `DRAIN_PENDING` are
    bare-word / integer values; no quoting or multiline hazards. (The
    `STATS` dict repr used in the *commit message* is also safe inside the
    double-quoted bash string — verified against actual pushed commits.)
11. **.gitignore doctrine** (`git check-ignore -v`, read-only) —
    `ingest/data/ats_directory.db` + `ats_directory_snapshot.json` +
    `ats_seed/*` **tracked** (negations lines 6–8; seed children not ignored —
    `workday_companies.json` committed as proof); `-wal`/`-shm`/heartbeat/
    `prober.log`/`signup_artifacts/**` **ignored** via `ingest/data/*`.
    Matches SKILL §A3 exactly.
12. **Packaging** — base deps (`requests`, `click`) are sufficient for the
    whole drain+export path (verified by importing the exact chain with only
    stdlib+requests available in scope); `python-jobspy` is imported lazily
    behind an importability check (`jobspy_source.py:97-103`), so the
    `jobspy` extra is correctly optional — no missing deps.
13. **Checkpoint race fix (37803b3)** — verified present in the live file and
    identical to the committed diff; the loop handles fetch-failure
    (`|| true` → stale tip → push rejected → retry), re-fetch + `reset
    --hard` + re-apply state, and a no-change early-exit
    (`git diff --cached --quiet`). Battle-validated by run #3 per PLAN D1.
14. **Committed HAR** (`www.careerjet.ip-allowlist.har`) — scanned all 9
    entries: no `Authorization`/`Cookie`/`Set-Cookie` headers or request
    cookies. Clean.
15. **DB/snapshot consistency** — read-only query: DB totals
    `{dead: 6164, error: 14, live: 9694}` = snapshot `counts` (9,694 boards,
    264,781 jobs, exported 2026-08-30T11:07:53Z). Consistent with PLAN D1.

---

## Finding details

### F1 (P1) — Checkpoint push failure keeps the job GREEN; persistent push failure burns the whole monthly budget silently

**File:** `.github/workflows/ats-drain.yml:106-108`
```yaml
          if [ "$push_ok" != "1" ]; then
            echo "::warning::push failed after 3 attempts — this leg's progress is lost; next leg resumes from the last committed checkpoint"
          fi
```
The 3-retry race loop itself is sound (verified above), but exhausting it
only emits a **warning annotation** — the step succeeds and the **run
conclusion is success**. Consequences:

- *Transient case* (run-#1 shape): one leg's ~80 min of probing is dropped,
  the chain self-heals (DRAIN_RESULT=pending → re-dispatch / cron). Bounded
  waste, but invisible to anyone filtering for red runs — exactly the
  "silent loss" the incident post-mortem objected to.
- *Persistent case* (branch protection enabled on main, `GITHUB_TOKEN`
  permission regression, required reviews): **every** push fails, every leg
  re-probes from the stale checkpoint, `DRAIN_RESULT=pending` re-dispatches
  the next leg — an unbounded all-green loop at ~100 min/leg that exhausts
  the 2,000 min/month free tier in ~1 day with zero progress and zero red
  runs.

**Fix** (concrete, verified feasible): escalate and fail —
```yaml
          if [ "$push_ok" != "1" ]; then
            echo "::error::push failed after 3 attempts — this leg's progress is lost"
            exit 1
          fi
```
The "Re-trigger next drain leg" step still runs after a failed checkpoint
step because its explicit `if: env.DRAIN_RESULT == 'pending'` **replaces**
the implicit `success()` gate (verified semantics), so the chain keeps
self-healing *while* the run shows red. Optionally also add a no-progress
tripwire (compare this leg's `STATS` pending count with the previous
checkpoint commit's) to stop the persistent case from re-dispatching.

---

### F2 (P2) — `ATS_PROBER_DAEMON=1` marker defeats the live-daemon heartbeat refusal for local runs

**File:** `scripts/gha_drain.py:96-99`
```python
    env = dict(os.environ)
    # Authorized-child marker: we ARE the daemon-equivalent here, and this
    # makes us immune to any stale heartbeat file committed by accident.
    env["ATS_PROBER_DAEMON"] = "1"
```
and `ingest/scripts/build_ats_directory.py:244-250`:
```python
    if os.environ.get(_DAEMON_ENV) == "1":
        return False            # we ARE the daemon's child
```
The marker is the right call on GHA (belt-and-braces vs a heartbeat file
accidentally committed — heartbeat is gitignored, so it's doubly redundant
there). But `run_batch` sets it **unconditionally**, and HANDOFF.md §4
explicitly supports *local* runs (`DRAIN_BUDGET_SECONDS=120 python3
scripts/gha_drain.py`). A local `gha_drain.py` started while
`ats_prober_daemon.py` is live (fresh heartbeat) is **not refused** by
`build_ats_directory` — both processes probe concurrently: double-probed
rows and double-incremented `attempts`, which the R4-opus heartbeat check
exists precisely to prevent.

**Fix:** set the marker only under CI, and refuse locally when the heartbeat
is fresh:
```python
    if os.environ.get("GITHUB_ACTIONS") == "true":
        env["ATS_PROBER_DAEMON"] = "1"   # GHA: immune to stale heartbeats
    # else: local run — let build_ats_directory's heartbeat check apply
```
(stronger alternative: take an exclusive advisory lock in
`build_ats_directory.run_batch` using the existing `pipeline_lock.py`
primitive, replacing the env-marker/heartbeat heuristic entirely.)

---

### F3 (P2) — Hardcoded live Firecrawl API key in committed code

**File:** `scripts/careerjet_allowlist/06_register_firecrawl.py:24`
```python
FIRECRAWL_KEY = "${FIRECRAWL_API_KEY}"
```
The recovery tooling doctrine (HANDOFF §3/§4, this audit's scope) is
**env-only credentials**: `15_ip_submit.py` and `usajobs_reregister.py` both
fall back to `ingest/.env` — but this script bakes a live key into source.
It's documented in HANDOFF §4 ("Firecrawl token … fails Turnstile"), so it's
a known-but-unfixed inconsistency with the repo's own convention: a code
constant cannot be rotated by editing `.env`, and it's baked into git
history (private repo today; any future visibility change or fork leaks it).

**Fix:** move to `ingest/.env` as `FIRECRAWL_API_KEY`, read via
`os.environ.get(..., env.get(...))` like the other tools, and rotate the
exposed key (its Turnstile failure means it is unused anyway). Same pattern
already proven in `usajobs_reregister.netlify_scrape` (env-first, .env
fallback).

---

### F4 (P2) — `--retry-errors` is dead code in the GHA drain; "complete" ships reclaimable error rows

**Files:** `scripts/gha_drain.py:135-139` + `ingest/scripts/build_ats_directory.py:279-292`

The drain passes `--retry-errors` on **every** batch (`gha_drain.py:103`) —
clear intent to sweep transient errors. But the sweep only triggers when a
batch finds **no pending rows**:
```python
    rows = conn.execute(query, args).fetchall()
    if not rows and retry_errors:
        # nothing pending — sweep up transient errors aged ≥1h ...
```
while gha_drain only calls `run_batch` while `pending_count() > 0`
(`:135-137`):
```python
    while time.monotonic() - start < BUDGET:
        if pending_count() == 0:
            result = "complete"
            break
```
So within a leg: pending > 0 ⇒ sweep unreachable; pending == 0 ⇒ the loop
breaks *before* the next `run_batch`. The error sweep can never execute in
the drain chain (today's 14 errors were also capped at `_MAX_ATTEMPTS=2`,
making them terminal — consistent with the shipped state, but a fresh re-seed
would strand one-attempt `error` rows forever, which matters for the planned
Phase S5-2 Workday re-seed of 12,886 slugs with flaky tenants).

**Fix:** after the `pending_count() == 0` check, run one final sweep batch
before declaring completion:
```python
        if pending_count() == 0:
            ok, tail = run_batch(BATCH)   # no pending rows → --retry-errors sweeps errors
            if not ok or "retrying" not in tail and "nothing pending" in tail:
                pass
            result = "pending" if pending_count() > 0 or _reclaimable_errors() else "complete"
            break
```
or simpler: extend the completion check to
`pending == 0 AND no error rows with attempts < _MAX_ATTEMPTS and
last_probed_at < now-1h`.

---

### F5 (P3) — "always exits 0" contract is false; unhandled exceptions skip `DRAIN_RESULT` emission

**File:** `scripts/gha_drain.py:22-25, 42, 49-73, 115-165`

The docstring promises "always exits 0 (the workflow branches on
DRAIN_RESULT, not on rc)". Paths that violate it:
- `BUDGET = int(os.environ.get("DRAIN_BUDGET_SECONDS", "4800"))` (`:42`) — a
  malformed override raises at import, before any emission;
- `pending_count()` / `stats_line()` open the DB read-only — a
  `sqlite3.DatabaseError` (corrupt DB, locked) propagates uncaught;
- `KeyboardInterrupt` on job cancellation (rc≠0; the `if: always()`
  checkpoint still rescues state — verified — but no re-trigger).

Consequence: `DRAIN_RESULT` never written → the re-trigger step's
`if: env.DRAIN_RESULT == 'pending'` is false → the chain stalls until the
06:00 UTC safety cron (≤24 h). Bounded and red-surfaced, hence P3.

**Fix:** wrap `main()`'s body in `try/except Exception` → `emit_result("failed")`
+ `return 0`, and parse env knobs defensively (`try: int(...) except ValueError:
default`). Keep `emit_result` in a `finally`-style guarantee for the loop path.

---

### F6 (P3) — Slow-batch shrink (60→25) can still exceed the 300 s subprocess timeout

**File:** `scripts/gha_drain.py:46, 101-107, 142-143`

Worst-case math (read-only probe): a batch of N with every probe hitting the
15 s request timeout + 0.3 s sleep:
- batch 60 → 918 s vs 300 s budget → times out (expected, shrink kicks in);
- **batch 25 → 382 s vs 300 s → still times out** → the shrunk retry itself
  fails and counts as a *failure*, not slowness.

5 consecutive such iterations (batches dominated by hanging boards —
`ORDER BY RANDOM()` makes clustering random, so consecutive all-slow batches
are unlikely but possible) → `result = "failed"` → no re-trigger → ≤24 h
stall until cron. Transient *per-probe* API errors do **not** cause this
(they are absorbed as `error` rows, rc 0 — the scope question is answered:
transient API errors cannot abort the drain; only child-process
crashes/timeouts can).

**Fix:** scale the subprocess timeout to the batch size
(`SUBPROC_TIMEOUT = size*17 + 30`), add a third shrink level (10), or don't
count a pure-timeout toward the 5-consecutive cutoff (retry the remainder
instead).

---

### F7 (P3) — Checkpoint step: WAL-checkpoint ordered before the /tmp rescue copy; stale-snapshot commit if Export failed

**File:** `.github/workflows/ats-drain.yml:78-85`
```yaml
          set -e
          # never commit a hot WAL — the runner checkpoints too, this is belt-and-braces
          python3 -c "import sqlite3; sqlite3.connect('ingest/data/ats_directory.db').execute('PRAGMA wal_checkpoint(TRUNCATE)')"
          cp ingest/data/ats_directory.db /tmp/state.db
          cp ingest/data/ats_directory_snapshot.json /tmp/state_snapshot.json
```
Two robustness nits in ordering:
1. If the WAL one-liner fails (locked/corrupt DB — rare; the drain already
   checkpointed), `set -e` aborts **before** `cp` → this leg's state is never
   even rescued to `/tmp` (still red-surfaced; next leg resumes from the last
   checkpoint).
2. The step has `if: always()`, so it also runs when the **Export step
   failed** — then `ats_directory_snapshot.json` in the worktree is the stale
   checkout version and gets committed next to the *fresh* DB (inconsistent
   pair; the resolver's working set lags one leg).

**Fix:** `cp` to `/tmp` first, then `python3 -c "…" || true` (the comment
itself says the runner already checkpoints — belt-and-braces only); for the
snapshot, either skip committing it when the export step failed
(`job.status`/step outcome via an output) or re-run the export inside the
checkpoint step.

---

### F8 (P3) — Gate failure cascades (unset `DRAIN_PENDING` passes `!= '0'`); bad-DB clobber is blocked only incidentally

**File:** `.github/workflows/ats-drain.yml:59, 64, 68, 72, 76`

A custom `if:` **replaces** the implicit `success()` gate, and
`env.DRAIN_PENDING != '0'` evaluates **true when the variable is unset**. If
the "Check pending slugs" gate fails *before* writing `DRAIN_PENDING`
(missing DB, corrupt DB, sqlite error), setup-python/install/drain/export/
checkpoint all *run*. Traced the dangerous branch: gate fails on a
missing/0-byte DB → drain emits `failed` → export fails (no DB) → checkpoint
step's `sqlite3.connect(...)` **creates an empty DB file**, the `cp`s
succeed, `git add` stages a 0-byte DB… and the only thing that stops a
destructive commit is that the `STATS=$(python3 … SELECT status …)` subshell
(`:100`) happens to fail on a table-less DB under `set -e`. That guard is
incidental, not designed.

**Fix:** make unset ≠ run — `if: env.DRAIN_PENDING && env.DRAIN_PENDING != '0'`
— or have the gate write `DRAIN_PENDING=0` before any failure exit; and/or
make the checkpoint step's first line an explicit DB sanity check
(`PRAGMA integrity_check` / `SELECT COUNT(*)` guarded) rather than relying on
the STATS query.

---

### F9 (P3, UNCERTAIN) — Job timeout may skip the `if: always()` checkpoint; worst-case margin to 110 min is ~12 min

**File:** `.github/workflows/ats-drain.yml:34, 76`

SKILL §A3 5b documents that `if: always()` rescued a partial leg on **job
cancellation** (verified semantics). Whether `if: always()` steps also run
when `timeout-minutes` **kills the job** is not something I could verify from
the repo — GitHub runner behavior on timeout is documented inconsistently;
community reports suggest remaining steps are skipped on timeout. Marking
UNCERTAIN deliberately.

Budget math says the timeout should never fire (worst-case ≈ 98 min < 110),
but the margin is ~12 min on a bad runner day (slow pip, slow checkout).

**Fix:** widen the margin so the question is moot — either
`DRAIN_BUDGET_SECONDS: 4200` on the drain step (70 min legs) or
`timeout-minutes: 120`. Cheap insurance either way.

---

### F10 (P3) — ats_prober_daemon.py (reference): double-timeout path bypasses the 400-batch cap and starves the heartbeat

**File:** `scripts/ats_prober_daemon.py:71-78`
```python
            except subprocess.TimeoutExpired:
                ...
                time.sleep(30)
                continue          # ← skips the `batches += 1` below

        batches += 1
```
Two defects in the retired-but-reference double-fork daemon:
1. The double-timeout `continue` jumps *before* `batches += 1` — the
   `while batches < 400` cap cannot bound a streak of double-timeouts
   (possible unbounded loop if batches are persistently slow).
2. The heartbeat is refreshed **only after a successful batch** (`:93-94`,
   deliberate per the "failed child must not masquerade" comment) — during a
   slow streak the heartbeat goes stale (>600 s) while the daemon is still
   alive, which is exactly the condition under which
   `build_ats_directory._daemon_is_draining()` stops refusing racing manual
   batches.

**Fix:** count the attempt before `continue` (or use a wall-clock deadline),
and refresh the heartbeat on the timeout path with a distinct marker (e.g.
`batch={n} slow`) so liveness and progress stay separable.

---

### F11 (P3) — usajobs_reregister.py: unanchored hex-32 fallback still present, and the key poll doesn't filter by subject

**File:** `scripts/usajobs_reregister.py:222-223, 230-232`
```python
            km = (re.search(r"Your API key is:\s*([A-Za-z0-9+/]{43}=)", blob)
                  or re.search(r"\b([A-Fa-f0-9]{32})\b", blob))
```
The prior-review P3 is **still present**, twice. Unlike the Careerjet
counterpart (`cj_session.py:59-76`), which reports an `anchored=False` flag
so the operator verifies before use, this fallback silently accepts *any*
32-hex token. Aggravating factor: the step-4 poll (`:217-228`) iterates all
emails for the alias **without a subject filter** (step 3 filtered
`"Developer API Key"`, step 4 doesn't) — any email containing a 32-hex token
(unsubscribe hash, tracking id, a UUID with dashes stripped) can be captured,
upper-cased (`:236-237`), written into `signup_artifacts/usajobs/state.json`
and printed as `USAJOBS_API_KEY=` — a misleading "successful" recovery that
401s on first use.

**Fix:** filter `full.get("subject") == "Your API Key"` (or the observed
subject) inside the step-4 loop, and either drop the hex fallback or gate it
behind a loud warning (mirror `extract_api_key`'s `anchored` discipline).

---

### F12 (P3) — Workflow comment claims Workable is probed; it isn't (doc drift)

**File:** `.github/workflows/ats-drain.yml:8-9`
```yaml
# SmartRecruiters/Workable) — no allowlist needed, and it never touches
```
`PROBES` (`build_ats_directory.py:230-235`) covers greenhouse / lever /
ashby / smartrecruiters — **4** ATSes; the committed DB confirms exactly
these 4 platforms (9,694 live). PLAN.md says "Big-5". Cosmetic, but the
comment is the egress-safety contract for future editors.

**Fix:** correct the comment to the actual probe set (or add the Workable
probe if that was the intent — no `probe_workable` exists).

---

### F13 (P3) — Safety-cron auto-disable after 60 days of repo inactivity

**File:** `.github/workflows/ats-drain.yml:20-21`

GitHub's documented policy: scheduled workflows are disabled after 60 days
of no repository activity. The deliberate design ("auto-drains any future
re-seed", PLAN D1) silently expires if the repo goes quiet for two months.
The HANDOFF "verified healthy through 2026-09-07" cadence implies regular
commits — fine while active, but the guarantee is conditional and
undocumented.

**Fix:** one line in HANDOFF §4 noting the 60-day rule; if unattended
longevity matters, a trivial monthly keepalive (any commit re-arms the
timer) or a reminder.

---

### F14 (P3) — bootstrap.sh: a pre-existing *broken* `.venv` aborts the whole bootstrap

**File:** `ingest/bootstrap.sh:10-16`
```bash
if [ ! -d .venv ] && ! python3 -m venv .venv 2>/dev/null; then USE_VENV=0; fi
```
The existence check only guards the *creation* path. A half-created `.venv`
(e.g. disk-full during a previous bootstrap, or a venv built by a different
python minor version after an upgrade) passes `[ ! -d .venv ]` → `USE_VENV=1`
→ `source .venv/bin/activate` + `pip install` fails under `set -euo
pipefail` → **entire bootstrap aborts**; the documented user-site fallback
never engages. Everything else in bootstrap.sh is correct (node check
guarded, smoke failure is a loud warning by design D6/R10).

**Fix:** sanity-check the venv before committing to it:
```bash
if [ ! -d .venv ] || ! .venv/bin/python -c 'import sys; sys.exit(0)' 2>/dev/null; then
  rm -rf .venv
  python3 -m venv .venv 2>/dev/null || USE_VENV=0
fi
```

---

### F15 (P3) — build_ats_directory "refusing to start" exits 0 → gha_drain would count it as a successful batch

**File:** `ingest/scripts/build_ats_directory.py:264-268`
```python
    if _daemon_is_draining():
        print("[batch] refusing to start: the prober daemon is draining ...")
        return
```
`run_batch` (gha_drain) treats rc 0 + that tail as `ok=True` → the loop
would spin for the full 80-minute budget doing nothing, then emit
`DRAIN_RESULT=pending` and re-dispatch — an all-green billing burn. **Not
currently reachable on GHA**: the heartbeat file is gitignored (never in the
worktree) *and* gha_drain sets the `ATS_PROBER_DAEMON=1` marker — two
independent guards. This is a defense-in-depth gap, not a live bug (it
interacts with F2's marker semantics if the marker is ever made conditional).

**Fix:** `sys.exit(2)` on refusal in `build_ats_directory.main()`; plus a
no-progress tripwire in gha_drain (break/dispatch-stop if `pending_count()`
is unchanged after N consecutive batches) as a billing guard.

---

## Observations (not filed as findings)

- **`ingest/.env` committed by policy (S2)** rides on every GHA runner
  checkout. The drain path provably never reads it (verified import chain —
  no `load_config()` call; probes use no auth), so the workflow honors the
  "no credentialed sources on the runner" rule today. Latent risk only: any
  future change that imports `jobsearch.config` into the drain path would
  silently pull credentials onto an un-allowlisted egress. Cheap guard:
  assert in gha_drain that no `*.env` was loaded, or set a
  `JOBSEARCH_NO_ENV_FILE=1`-style knob when implementing that.
- `scripts/job_sourcer.py:62` — `SUPABASE_TOKEN` defaults to
  `${SUPABASE_PROXY_TOKEN}` (env-first with a placeholder default; out of audit
  scope, noted for completeness). The Careerjet publisher **site id**
  hardcoded in `15_ip_submit.py:27` is an account identifier, not a
  credential (page requires login).
- `export_ats_directory.py` — CLI contract (`--db/--out/--pretty`) and
  read-only URI connect are correct; `board_url` template `.format()` is
  safe against brace-injection from slug values; rc=1 on missing DB is
  surfaced (step red).
- The workflow's "Re-trigger" step running even after a *failed* checkpoint
  step (explicit `if:` replaces implicit `success()`) is actually the
  desired self-healing behavior — verified, and load-bearing for F1's fix.

## Method note

Read-only probes used: `yaml.safe_load` (workflow), `bash -n` (all `run:`
blocks), `python -m py_compile` (five scripts), live import of the exact
drain import chain, read-only sqlite queries against
`ingest/data/ats_directory.db` + snapshot JSON diff, `git show 37803b3 /
1bd23bb` (race-fix provenance), `git ls-files` / `git check-ignore -v`
(gitignore doctrine), HAR header scan. No files modified except this report;
working tree clean at `3c88ba9` throughout (only `audit/` untracked).
