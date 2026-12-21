# Board-Watch v2 — End-to-End Operational Pipeline Audit (GHA productization)

**Task ID:** S7-A3 (audit wave 1, pipeline focus) · **Mode:** READ-ONLY (no repo files modified; verification done via read-only Python snippets + a `/tmp`-side simulation of the runner, quoted inline)

**Scope:** `.github/workflows/board-watch.yml` + `scripts/gha_board_watch.py` + `ingest/data/board_watch/*` (config/state/newposts/alerts/legs) + seed lineage from `ingest/data/workday/nvidia_us_fulltime.list.jsonl` + integration with the existing GHA estate (`ats-drain.yml`, `ats-backfill.yml`, shared concurrency group, SKILL §A3 durable-state doctrine).

**Repo state:** `main` @ `c271b48` ("feat: GHA board-watch …"), clean tree, all 5 board_watch state files tracked (`git ls-files` verified: config.json, *.alerts.log, *.legs.json, *.newposts.jsonl, *.state.jsonl — the `.gitignore` negation `!ingest/data/board_watch/` works; no `*.log`/`*.jsonl` global ignores conflict).

**Severity taxonomy:** P0 = will break in normal daily operation · P1 = likely operational incident · P2 = robustness · P3 = nit.

**Context facts taken as given (verified consistent with repo):** GHA budget exhausted until Oct 1; drain/backfill `disabled_manually`, board-watch **ACTIVE** (new workflow, default-enabled on push); watch live-validated locally 2× (seed 1360 → +20/−17 → 0-delta); Telegram unconfigured (`grep -c TELEGRAM ingest/.env` = 0); all three workflows share concurrency group `ats-drain`, `cancel-in-progress: false`.

---

## Verdict

**NO-GO for unattended daily operation until P0-1 (backlog recovery is a no-op) and P1-1 (silent failure channel) are fixed.** The core daily loop — list → B1-guarded diff → bounded enrich → compact state rewrite → durable-first alert — is sound, matches SKILL §A3, and was live-validated. What is broken is everything *around* the happy path: the self-retrigger "recovery" mechanism never recovers anything (proven by simulation below), persistent failures run green with no summary and no email, and the shared concurrency group's pending-slot eviction will silently cancel daily runs of sibling workflows (and the watch itself) once the drain is re-enabled. None of this bites before Oct 1 (the 06:45 cron dies at the billing gate), so there is a clean 3-week window to land the fixes — that is the *right* use of the outage.

| Severity | Count | IDs |
|---|---|---|
| **P0** | 1 | P0-1 |
| **P1** | 3 | P1-1, P1-2, P1-3 |
| **P2** | 4 | P2-1 … P2-4 |
| **P3** | 7 | P3-1 … P3-7 |

---

# P0 — will break in normal daily operation

## P0-1. The backlog self-retrigger is a no-op: unenriched postings are *never* recovered, and legs 2–6 burn a full LIST pass each for nothing

**Files:** `scripts/gha_board_watch.py:387` (new vs *prior state*), `:403` (enriched appended), `:445-466` (state rewrite includes **all** current postings), `:475-483` (backlog verdict); workflow retrigger `.github/workflows/board-watch.yml:90-101`; docstring promise `gha_board_watch.py:31-34` ("excess work waits for tomorrow's cron").

**Evidence (simulated, real code path, network faked):** `DETAILS_MAX=2`, 5 new postings:

```
LEG1: result='backlog'   newposts.jsonl rows=2     (3 unenriched → retrigger)
LEG2: result='complete'  newposts.jsonl rows=2     (0 new — all 5 already in state)
LEG3: result='complete'  newposts.jsonl rows=2     (still 2 — never recovered)
```

**Mechanism:** leg 1 writes *all* current postings into state (`keep` = every current row, first_seen=today, regardless of enrichment), so leg 2's `new_rows = current − prior` is ∅; `enriched=[]`; `unenriched = 0 − 0 = 0` → `complete`. The unenriched postings are in state but **absent from newposts.jsonl forever** — nothing ever revisits them (the cross-post-lag pass only re-corroborates rows *already in* newposts.jsonl, `:410-443`). The retrigger mechanism the workflow trusts (`if: env.WATCH_RESULT == 'backlog'`) is thus a guaranteed no-op: each leg re-lists the board (~65–90 s of metered minutes × up to 5 wasted legs) and recovers nothing. Tests confirm the gap: `test_board_watch.py:216` (`test_backlog_verdict_only_with_new_and_legs`) exercises the *verdict*, never the *recovery across two runs*.

**Why "normal daily operation":** (a) any day with >40 new postings (NVIDIA did +20 on a quiet live day; Monday catch-up / hiring surges exceed 40 routinely); (b) **guaranteed on Oct 1** — the 3-week budget outage means the first live run diffs ~21 days of churn: expect on the order of +100–300 new (run 1 after a 1-day gap was +20). Exactly 40 will ever get v2 enrichment; the rest permanently lack description/locations/LinkedIn signals in the feed — the product's core data asset (`newposts.jsonl`) silently loses its headline feature on its first real day. The printed promise "`{n}` unenriched but leg cap reached — tomorrow's cron continues" (`:481-482`) is false for the same reason.

**Fix (any of):**
1. **Recovery query:** at the top of `run_watch`, before the diff, compute `backlog_rows` = state rows with `first_seen == today` that have **no** record in `{label}.newposts.jsonl` (or records with `error`), and feed `new_rows = diff_new + backlog_rows` into `enrich_new` (digest must only report the diff part, to avoid re-alerting). This also makes "tomorrow's cron continues" true.
2. **Don't admit unenriched postings to state** until enriched (delayed state admission, seed-like): more invasive, changes diff semantics.
3. Minimal stopgap: enrich in leg 1 until backlog is empty by raising `WATCH_DETAILS_MAX` for the restart run and accepting one long leg (budget guard still bounds it).

Recommend (1) + a regression test that runs two consecutive `run_watch` calls and asserts the second enriches the leftovers.

---

# P1 — likely operational incident

## P1-1. `WATCH_RESULT=failed` is consumed by nothing: persistent failures run GREEN, empty summary, no email — the exact "dies silently" failure SKILL §A3 exists to prevent

**Files:** runner always exits 0 (`gha_board_watch.py:549-550`, by design); failure paths `:374-386` (LIST FAILED / empty-list anomaly) and `:537-540` (per-watch exception catch); `WATCH_RESULT` aggregation `:542-548` (also: 1 failed + 1 complete watch ⇒ overall `complete`); workflow has **no step** keyed on `failed` (`board-watch.yml` — only `:91` `if: env.WATCH_RESULT == 'backlog'`); alerts/summary written only when `new_rows or gone_rows` (`gha_board_watch.py:470-471`).

**Evidence:** a renamed board / removed country facet (config drift) or a hard page-0 API failure raises out of `current_postings` (first `_page` call at `:134` is *not* inside the try at `:174`) → caught at `:537` → `failed` → step exits 0 → job green. Result: zero GITHUB_STEP_SUMMARY content, zero alert, zero email, state untouched (fail-safe — good), indefinitely. The only trace is a stderr line in the log. The "1 failure email/day" the user is braced for comes from the *billing gate*; once budget exists, the pipeline can fail for weeks with green checks. This inverts the drain's doctrine (ats-drain.yml:123-130 — failed checkpoint push is deliberately RED).

**Fix:** add a final workflow step `if: env.WATCH_RESULT == 'failed'` that emits `::error::board-watch failed — see log` (red job → email) + a summary note; and always write a one-line run status to the summary (see P3-3). Also make the aggregation `failed`-preferring (any `failed` ⇒ `failed`).

## P1-2. Telegram delivery is wired but will silently fail on first use: digest is NOT HTML-escaped before `<pre>` wrapping (parse_mode=HTML)

**Files:** `gha_board_watch.py:344-346` (`f"<pre>{digest[i:i+3500]}</pre>"` — no `html.escape`); `ingest/jobsearch/alerts.py:90-109` (`parse_mode: "HTML"`, returns `False` on HTTP 400, never raises — and `_send_alerts` ignores the return value).

**Evidence:** today's live `alerts.log` already contains titles like `Principal EDA R&D Engineer` — `&` is invalid raw HTML → Telegram returns 400 "can't parse entities" → `send_telegram` returns `False` → **the entire digest is silently dropped** on the channel (no exception, no log line, no retry; contrast `alerts.py:74-87`, the *other* `format_digest`, which does `html.escape` every field). Titles with `<`/`>`/`&` are routine in job titles ("R&D", "C++ & CUDA", "QA & Test"). Dormant today (no token — verified), becomes a live incident the day `TELEGRAM_BOT_TOKEN`/`CHAT_ID` land in `ingest/.env`, which is the stated plan ("wired but dormant").

**Fix:** `import html; … send_telegram(f"<pre>{html.escape(chunk)}</pre>", cfg)` — but escape *after* chunking (`html.escape(digest[i:i+3500])`, escape expands `&`→`&amp;` and could push a chunk past 4096 if escaped first); splitting on newline boundaries avoids cutting URLs/titles mid-entity. Log a `::warning::` when `send_telegram` returns False while a token is configured.

## P1-3. Shared concurrency group `ats-drain` evicts *pending* runs: the 06:45 watch cancels the 06:30 backfill, and a drain re-trigger cancels the pending watch — daily runs silently skipped

**Files:** `board-watch.yml:35-37`, `ats-drain.yml:28-30`, `ats-backfill.yml:23-25` (all `group: ats-drain`, `cancel-in-progress: false`); comment claim `board-watch.yml:14-15` ("same concurrency group so they serialize, never overlap").

**Evidence (GitHub concurrency semantics):** a group holds **at most one pending run**; a newly queued run *cancels* the existing pending one ("serialize" is true only for RUNNING jobs). With drain re-enabled: drain leg (06:00, up to 80 min per ats-drain.yml:13) is running when backfill (06:30) queues → pending; the watch (06:45) queues → **cancels the pending backfill**; when the drain leg's retrigger step (ats-drain.yml:134-145, dispatched *while the leg still holds the group*) queues the next drain leg, it **cancels the pending watch** — on active-drain days the watch's daily run is cancelled before it starts, with no retry until the next 06:45 cron. The estate has never seen this because the drain's 31-leg burn (2026-09-09) ran with the other two workflows' crons not colliding mid-leg. Also answers the timeout question: queued time does NOT count against `timeout-minutes: 20` (the clock starts at job start), so an 08:40 start after two 80-min chains is fine — *if* the run survives the queue at all.

**Fix:** give board-watch its **own** concurrency group (`group: board-watch`). It shares no state with drain/backfill (board_watch/ vs ats_directory.db — disjoint paths); its race-proof checkpoint (fetch→reset→restore→re-commit ×3) already handles git-push contention with concurrent chains, which is the only real coupling. Alternatively stagger crons far apart (watch 09:00), but eviction can still bite on all-day drain chains — own group is the correct fix. (Drain↔backfill legitimately share the DB, so their shared group stays.)

---

# P2 — robustness

## P2-1. Checkpoint restores `config.json` from the runner snapshot — a config edit pushed mid-run is silently reverted

**Files:** `board-watch.yml:64` (rescue `cp -r ingest/data/board_watch/. /tmp/watch_state/` — includes config.json), `:72` (wholesale restore over post-reset tree), `:73` (`git add ingest/data/board_watch` — whole dir).

**Evidence:** the advertised evolution path ("config is data — a new company is ONE JSON line", `board-watch.yml:6-8`) races any in-flight run: human pushes a config.json edit at 06:50; the 06:52 checkpoint does `fetch → reset --hard origin/main` (brings the human's config) → `cp -r /tmp/watch_state/.` overwrites it with the run-start snapshot → commit **reverts the human's edit**. State files are correctly runner-authoritative; config.json is human-authoritative and must not be. (Conversely verified safe: *new untracked files* created by the run — e.g. a second label's state files — survive `reset --hard` (untracked files are untouched by reset) and are picked up by `git add <dir>`; the answer to audit-check 1's "does add include new files after reset" is **yes**.)

**Fix:** restore only state files — `cp /tmp/watch_state/*.{state,newposts}.jsonl /tmp/watch_state/*.alerts.log /tmp/watch_state/*.legs.json ingest/data/board_watch/ 2>/dev/null || true` — or after the restore do `git checkout origin/main -- ingest/data/board_watch/config.json` (also handles the "config added mid-run" question in the *opposite* direction: mid-run config additions by humans are then preserved, and this run's loop already read the old config — the new watch simply runs tomorrow).

## P2-2. Budget/timeout arithmetic is per-watch, not per-run — a 3rd watch breaches the 20-min job timeout

**Files:** `gha_board_watch.py:396` (deadline = `now + BUDGET_SECONDS` **inside** `run_watch`, re-armed per watch), workflow `timeout-minutes: 20` (`board-watch.yml:42`).

**Evidence:** per watch ≈ list 65–90 s + 240 s enrich budget + corroborate overrun (~60–120 s; `fetch_signals` is only deadline-checked at entry, `:251-254`, not per card — bounded by `DETAILS_MAX` so survivable) + checkpoint ≈ 5–6.5 min; plus checkout/setup/pip ≈ 1.5–2.5 min. One watch ≈ 8–10 min (headroom OK — audit-check 1 answer). Two watches ≈ 13–16 min. Three ≈ 20+ min → timeout kills mid-run: the `if: always()` checkpoint rescues state, but `WATCH_RESULT` is never written (GITHUB_ENV write is the last statement, `:542-548`) → no retrigger, no summary, red job. Each re-trigger leg also re-lists *all* watches, not just the backlogged one.

**Fix:** compute one global deadline in `main()` and thread it through `run_watch`; scale `BUDGET_SECONDS /= len(watches)`; or raise `timeout-minutes` with the watch count. Document a 2-watch ceiling at current settings.

## P2-3. Repo/state growth: ~37 MB/yr newposts + a full 270 KB state rewrite committed daily, under `fetch-depth: 0`

**Files:** `ingest/data/board_watch/nvidia_us_fulltime.{newposts.jsonl,state.jsonl}`; `board-watch.yml:46` (`fetch-depth: 0`).

**Evidence (measured):** newposts avg **5,059 B/record** (max 8,482 — full job descriptions), 21 records today; at +20/day ⇒ **~37 MB/yr** (the context's 20 MB estimate is low by ~2×). state.jsonl = 270 KB, fully rewritten daily (every row's `last_seen` changes ⇒ weak git deltas) ⇒ ~99 MB/yr of blobs pre-delta compression. alerts.log ~6.5 KB/2 runs ⇒ ~1–2 MB/yr (fine). With full-history checkout, clone time and repo weight grow accordingly; the gitignore negation correctly commits `.log`/`.json`/`.jsonl` (all 5 files tracked — audit-check 7 answer: yes, everything actually committed).

**Fix:** quarterly rotation — `gzip` newposts tails into `archive/{label}-{YYYYQ}.jsonl.gz` + re-seed state from a fresh list (the `--seed-from` machinery already exists, `gha_board_watch.py:486-506`); optionally `fetch-depth: 1` for the watch (the fetch+`reset --hard origin/main` checkpoint works on a shallow tip; SKILL §A3's fetch-depth-0 note was for the rebase variant).

## P2-4. Missed-day semantics: gap-era postings alert as NEW with wrong `first_seen`, and short-lived gap postings are never seen at all

**Files:** `gha_board_watch.py:387-393` (diff vs last committed state), `:451-466` (first_seen = prior's or *today*).

**Evidence:** after the 3-week outage, the Oct 1 run diffs Sep-10 state vs Oct-1 board: postings that went live Sep 11–30 and survive are alerted as NEW with `first_seen=2026-10-01` (metadata says "new" for 3-week-old postings; digest does show their true `startDate`, which mitigates); postings that appeared *and* closed inside the gap are never alerted (inherent to a daily diff with no catch-up source — acceptable, but the runbook must set expectations for the big Oct 1 digest so it isn't read as a malfunction).

**Fix (light):** on the restart run only, or generally, prefer `min(startDate, today)` as first_seen when startDate parses; document the missed-posting caveat. Non-urgent.

---

# P3 — nits

- **P3-1. Checkpoint commit message: wrong counter, hardcoded label.** `board-watch.yml:79-80` — `NEW` = **cumulative** line count of `nvidia_us_fulltime.newposts.jsonl` (today it would say "+21 new postings" on a 0-delta day; after a year "+7000"), and the filename is hardcoded to one label (multi-watch ⇒ misleading). Fix: have the runner write `{label}.run.json` (per-run +new/−gone) into the state dir and read that in the checkpoint.
- **P3-2. Stale self-description vs reality: workflow is ACTIVE, comment says disabled.** `board-watch.yml:21-24` claims "sits disabled-by-API until then — re-enable: gh api …" but the workflow is active (new workflows default-enable on push; context-verified). Consequence: one billing-gate failure email per day until Oct 1. Decide: actually run that `PUT …/enable`-inverse (`/disable`) now, or keep it as a budget sentinel. The runbook (below) assumes active.
- **P3-3. Quiet/failed days write nothing to GITHUB_STEP_SUMMARY.** `gha_board_watch.py:470-471` — alert only on `new_rows or gone_rows`; a 0-delta day and a failed day both produce an empty summary, indistinguishable in the UI (compounds P1-1). Fix: always append one status line ("watch ran: +0/−0, 1363 active, result=complete").
- **P3-4. `--seed-from` seeds *every* watch from one file.** `gha_board_watch.py:531-534` — with 2+ watches, one `--seed-from` seeds all labels from the same list (today OK: one watch). Fix: require `--label` with `--seed-from`.
- **P3-5. Dead field: `last_startDate` never populated.** `gha_board_watch.py:460` — always `""` (listing rows carry no startDate; enrichment goes to newposts, not state). Drop it or fill from enrich.
- **P3-6. Unbounded list pagination edge.** `gha_board_watch.py:157-183` — if the first page ever reports `total=0` while returning postings, neither break condition fires (total falsy; postings non-empty) ⇒ infinite loop until the 20-min job timeout (checkpoint `if: always()` still commits legs.json only). Pathological for Workday CXS, but the LIST is the only un-budgeted phase (BUDGET_SECONDS starts after the diff, `:396`). Fix: cap pages (e.g. 400) or break when `rows` stops growing.
- **P3-7. No pip cache.** `board-watch.yml:48-50` — `setup-python@v5` without `cache: pip` re-installs requests/click every run (~30–60 s/day of metered minutes). Add `cache: pip` + `cache-dependency-path: ingest/pyproject.toml`.

---

# Operational runbook — Oct 1 (re-)enable

**One line:** *Before Oct 1, land P0-1 + P1-1 (+P1-3 if the drain will be re-enabled); on Oct 1 do nothing (the 06:45 UTC cron self-starts when budget exists) — expect ONE large digest (~3 weeks of churn, only the first 40 postings v2-enriched until P0-1 is fixed), then verify: green run → `board-watch checkpoint` commit on main → new alerts.log entry → state line count ≈ live board size → legs.json `{"legs":1}`.*

Expanded:

1. **Now → Sep 30 (zero-cost window, budget already burned):**
   - Fix P0-1 (backlog recovery — otherwise the restart day permanently under-enriches the feed), P1-1 (`failed` → red job + summary), P1-2 (`html.escape` before Telegram ever gets a token), P1-3 only if drain/backfill will be re-enabled the same morning (else defer).
   - Optional: `gh api -X PUT repos/strbtwc/job-sourcing-research/actions/workflows/board-watch.yml/disable` to stop the 1-a-day billing-gate emails; then re-enable with the same call on Oct 1 (its `/enable` form is already documented at `board-watch.yml:24`).
2. **Oct 1, 06:45 UTC (no action needed if left active):** budget gate passes → run fires. If drain/backfill are re-enabled the same day and have queued work: the watch may be evicted (P1-3) or start as late as ~08:40 — either is fine for the 20-min timeout (queue time doesn't count); if evicted, `workflow_dispatch` the watch manually once the chains are quiet.
3. **Expect on the first run:** +N new where N ≈ 3 weeks of churn (order 100–300), −M gone; digest lands in alerts.log + job summary; `first_seen` for gap-era postings reads Oct 1 (P2-4 — cosmetic); enrichment covers the first 40 until P0-1's fix is in.
4. **Post-run verification (5 min):** Actions run green with non-empty summary · `git log -- ingest/data/board_watch/` shows one checkpoint commit (message count is cosmetic, P3-1) · `wc -l state.jsonl` ≈ live board total (sanity: 1363 ± churn) · newposts.jsonl grew by ≤ 40 records · legs.json = `{"date":"2026-10-01","legs":1}` (or up to 6 if backlog retriggers actually fire — with P0-1 fixed, legs 2+ should show *enrichment* progress, not 0-new no-ops).
5. **If Telegram is wanted:** add `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID` to `ingest/.env` **only after P1-2's escape fix**, then `workflow_dispatch` once and confirm the bot message renders (titles with `&` are the canary — "Principal EDA R&D Engineer" is in today's live digest and *will* 400 an unescaped send).
6. **Standing watch (first week):** one manual `workflow_dispatch` mid-week to confirm manual runs share the date-keyed leg cap (they do — legs are date-keyed in `{label}.legs.json`, not reset by dispatch; audit-check 3 answer: correct by construction).

---

# Audit-check answers (condensed cross-reference)

1. **Workflow correctness:** checkpoint preserves all state files *including* new untracked ones (reset doesn't touch untracked; `git add <dir>` stages them) — but reverts mid-run **config.json** edits (P2-1). `WATCH_RESULT` propagation via `$GITHUB_ENV` → later-step `env.` read is correct; implicit `success()` on the retrigger step is a proper second guard (runner crash ⇒ no retrigger). Double-guard (runner leg cap AND workflow if) confirmed — the cap logic itself is what's broken (P0-1). Timeout headroom: ~8–10 min used of 20 for one watch (OK); per-watch budget scaling breaks at 3 watches (P2-2).
2. **Race window:** push-rejected handled by the 3× fetch→reset→restore→commit loop (correct, SKILL §A3 recipe); state-deleted-on-reset then restored from /tmp — correct; commit-message NEW var is nvidia-hardcoded and cumulative (P3-1).
3. **State lifecycle:** missed days ⇒ gap-era alerts with first_seen=restart-day (P2-4); second watch ⇒ per-label state/legs fine, but budget/timeout/re-list-all-watches per leg (P2-2) and aggregated WATCH_RESULT masks a failed watch (P1-1); manual dispatch mid-day ⇒ legs NOT reset, cap shared (correct).
4. **Alert delivery:** alerts.log ~1–2 MB/yr (fine); newposts ~37 MB/yr (P2-3); GITHUB_STEP_SUMMARY correct on eventful days, empty on quiet/failed (P3-3); Telegram 3500-char chunking OK but unescaped HTML ⇒ silent 400 (P1-2).
5. **Failure modes:** LIST failed ⇒ state untouched, legs.json-only commit (harmless), **green job, no signal** (P1-1); install fail ⇒ red job, checkpoint no-op, retried next cron (OK); checkout fetch-depth 0 ⇒ fine (P2-3 growth note).
6. **Cross-workflow:** queued time doesn't consume timeout (OK at an 08:40 start), but pending-slot eviction cancels sibling runs (P1-3); no deadlock (jobs always end; group always drains), but daily-run cancellation is the starvation mode.
7. **Repo hygiene:** all 5 state file types tracked (verified via `git ls-files`); growth figures measured — see P2-3.
8. **Security:** digests carry no secrets; `GITHUB_TOKEN` scoped `contents:write` (push) + `actions:write` (dispatch) — minimal for the design; `.env` committed by policy, Telegram keys absent (verified). Out-of-scope hygiene note: the *local* `gitlab` remote URL embeds a live-looking PAT in `.git/config` (not committed to the repo, but visible to any local reader/terminal echo) — consider moving to a credential helper.

**Simulation artifact:** `/tmp/a3sim/sim2.py` (5 postings, DETAILS_MAX=2, real `run_watch`/`enrich_new` with only the HTTP layer faked) — reproducible evidence for P0-1. No repo files were modified by this audit.
