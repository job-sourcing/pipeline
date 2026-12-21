# Pipeline Code Audit — `ingest/jobsearch/`

**Scope:** sources/*.py (pagination, date parsing, error translation, retries), storage.py, dedup.py, scoring.py + llm/* (incl. Node seam), categorize.py, reposts.py, ats_resolve.py, alerts.py, scheduler, cli/config plumbing, time-bomb patterns, test-coverage gaps.

**Method:** full end-to-end read of every production module under `ingest/jobsearch/` + `ingest/llm/`; claims verified where possible with read-only Python snippets (results quoted inline); no files modified, no state-changing git commands, no pytest run (712 passed / 21 deselected taken as given).

**Repo state:** `main` @ `3c88ba9`, clean.

**Severity taxonomy:** P0 = correctness/data-loss/security · P1 = bug likely to bite in production · P2 = robustness/maintainability hazard · P3 = polish.

---

## Summary

| Severity | Count | Finding IDs |
|---|---|---|
| **P0** | 0 | — |
| **P1** | 1 | P1-1 |
| **P2** | 8 | P2-1 … P2-8 |
| **P3** | 12 | P3-1 … P3-12 |
| **Test-coverage gaps** | 6 | T-1 … T-6 |

**Time-bomb sweep: CLEAN.** No hardcoded calendar dates in production code (`ingest/jobsearch/**`, `ingest/llm/**`). All windows are relative (Adzuna `max_days_old=45`, repost window 90d, ghost 30d, alert score 75, WTTJ cred TTL 24h). The two test fixtures fixed earlier today have no production-code counterparts. Only "calendar-adjacent" hardcodes are credential/provenance constants (WTTJ fallback Algolia key, Netlify scraper URL + blob-store UUID) — flagged as P3 polish, already on the P3 backlog.

---

# P1 — bug likely to bite in production

## P1-1. Ghost-job §708 heuristic never recognizes own-ATS sightings (dotted source names) → false ghost flags

**File:** `ingest/jobsearch/reposts.py:417-419, 458-462` vs `ingest/jobsearch/sources/greenhouse.py:159` (same pattern: `ashby.py:170`, `smartrecruiters.py:206`, `lever.py:165`, `personio.py:139,169`)

```python
ATS_DIRECT_SOURCES = frozenset({
    "Greenhouse", "Lever", "SmartRecruiters", "Ashby", "Personio", "Workable",
})
...
sources = {(getattr(r, "source", "") or "").strip() for r in group}
...
has_own_ats = bool(sources & ats_sources)
```

But every ATS-direct adapter tags jobs with a **dotted** source: `source=f"Greenhouse.{board}"` (greenhouse.py:159), `f"Ashby.{org}"`, `f"SmartRecruiters.{slug}"`, `f"Lever.{slug}"`, `f"Personio.{slug}"`. `"Greenhouse.stripe" in ATS_DIRECT_SOURCES` is False, so:

- `has_own_ats` can only ever be True for plain `"Workable"` — the only non-dotted ATS-direct source.
- A job that IS on the company's own ATS still gets flagged `ghost_candidate=1` when 2+ aggregators also carry it and it is >30d old — the exact false positive §708 exists to prevent.
- The dotted ATS source is additionally reported *as one of the aggregators* in `GhostCandidate.sources` (visible in the CLI ghost report).

**Verified by execution** (read-only snippet, synthetic rows, 60d-old cluster seen on `Greenhouse.acme` + `Adzuna` + `Jooble`):

```
ghosts found: [('Acme', 'Senior Software Engineer', ['Adzuna', 'Greenhouse.acme', 'Jooble'])]
=> own-ATS sighting source 'Greenhouse.acme' in ATS_DIRECT_SOURCES? False
```

**Impact:** systematic false ghost flags for exactly the postings that are *least* likely to be ghosts (live on the employer's own board); ghosts are excluded from alerts (`alerts.py:68`) and shown as ghost candidates in the CLI — misleading trust signal, and alerts silently suppressed for real jobs.

**Fix:** normalize before the set test, e.g.
```python
def _is_ats_direct(source: str) -> bool:
    key = (source or "").split(" + ")[0].strip().lower()
    head = key.split(".")[0]
    return head in {s.lower() for s in ats_sources}
```
(or `startswith` over the frozen set of names + keep the join-split). Add a regression test with a dotted source (see gap T-1).

---

# P2 — robustness / correctness hazards

## P2-1. Re-running the same search duplicates linkless jobs (violates the stated upsert invariant)

**File:** `ingest/jobsearch/storage.py:253` (+ unique index at storage.py:57)

```python
if job.link:
    row = self.conn.execute("SELECT id, ... FROM jobs WHERE link = ?", ...)
```

Jobs with `link=""`/`None` skip the existence lookup and always take the INSERT branch (253-315); the partial unique index (`WHERE link IS NOT NULL AND link != ''`) deliberately doesn't collide them. In-run dedup only merges within the current batch, so nothing cross-run prevents re-insertion.

**Verified by execution** (temp DB in `/tmp`): same `Job(link="")` upserted twice → `(1, 0)` both times → `SELECT COUNT(*)` = **2 rows**.

Sources that can emit linkless jobs: `glassdoor.py` (JSON-LD items may carry no `url`), `ashby.py` (`link = f"..." if job_id else ""`), `ziprecruiter.py` (`url_m` may miss), `greenhouse.py` (`absolute_url` may be empty). Frequency is low but nonzero, and the scheduler re-runs the same query every 4h forever — each linkless job accumulates one row per cycle until the `jobs_by_query` 500-row window fills with duplicates.

**Fix:** for linkless jobs, fall back to a fingerprint lookup before INSERT, e.g. `SELECT id FROM jobs WHERE source=? AND title=? AND company=?` (or the Phase-Q1 fingerprint key), treating a hit as a merge. At minimum, dedupe `(source, title, company, location)` rows with `link=''` via a second partial unique index.

## P2-2. Cross-source duplicates across runs create permanent duplicate rows that then masquerade as "repost clusters"

**Files:** `ingest/jobsearch/cli.py:115-122` (dedup runs in-memory per run only), `ingest/jobsearch/storage.py:253-315` (DB identity = link only)

Dedup is strictly in-run: the merged survivor keeps the highest-ladder link (dedup.py:192-216), the other sighting's link is discarded. On the *next* run, the same job from a different source arrives with its own link, finds no row with that link, and is INSERTed — leaving two permanent rows (company/title-identical, different links). From run 3 on, both links match and merely merge. Worse, `reposts.detect_reposts` (reposts.py:255-277) groups by company + fuzzy title with **2+ distinct links** → these cross-ATS duplicates are reported as repost clusters (inflated `repost_count`, shown in the CLI as "N listings over Xd").

This is the known, planned **Phase Q1 "cross-ATS fingerprint dedup"** gap (PLAN.md §4) — reported here because its concrete symptom is live today: duplicate rows + false repost signals, both feeding the ops pass and the alert-exclusion logic.

**Fix:** port the T2 merge-tracker/fingerprint (company,title,location)-based identity as a DB-level fallback lookup in `upsert_jobs` (largest-count/highest-ladder board wins), and exclude same-window cross-source dupes from `detect_reposts` (or consume them as merge evidence instead of repost evidence).

## P2-3. Truncation family: several sources silently cap below `num_results` / never exhaust the source

The mission bar is "exhaust every possible source"; these adapters do not paginate to the requested depth and do not surface the shortfall:

| Source | File:line | Behavior |
|---|---|---|
| WTTJ | `wttj.py:225-227` | `hits_per_page=min(max(num*3,20),50)` and **`page=0` only** — despite docstring noting "9,895 hits, nbPages 500 × 20". After client-side remote/date filters, frequently returns < num_results even at default `--num 20`. |
| Workable | `workable.py:149-156` | `limit=min(num_results, 20)`, first page only ("pagination is available via nextPageToken — for now we fetch just the first page"). Remote filtering happens *after* fetch, so a default Remote search returns only the remote fraction of 20 rows. |
| LinkedIn Guest | `linkedin_guest.py:80, 97` | `max_pages: int = 1` — one page = 25 cards; `num_results>25` silently unmet; no further pages despite `f_TPR`/`start` plumbing existing. |
| Jooble | `jooble.py:54-55` | `"count": min(num_results, 20)` — single POST, `page: 1`; `totalCount` ignored; num>20 unmet. |
| Careerjet | `careerjet.py:94, 99-100` | `page_size=min(num*2,100)`, `"page": 1` hardcoded — no follow-up pages; response's `totalFound`/pages not used. |
| SmartRecruiters | `smartrecruiters.py:90, 134-137` | `per_slug = ceil(num/len(slugs))` spread, single request, `totalFound` ignored (averydennison ~400 postings → only `per_slug` newest-ish rows seen). |

Contrast with the *correct* pagers: USAJobs (usajobs.py:90-117, paced, capped at 5 pages, breaks on short page) and JSearch (jsearch.py:88-89, ceil(num/10) pages) — both directly unit-tested.

**Fix (per source):** loop `page` while `len(jobs) < num_results` and the API signals more (WTTJ `nbPages`/`page+1`, Workable `nextPageToken`, LinkedIn `start += 25`, Careerjet `page+1` until `totalFound` consumed, SmartRecruiters `offset += limit` until `totalFound`, Jooble `page+1`); keep polite pacing and page caps, and log/return the shortfall in `SourceResult` (flag, never drop). At minimum, document the caps in the CLI `--num` help so users know 20 is the practical max for these boards.

## P2-4. Location semantics inconsistent; Glassdoor fabricates location/remote from the search string

- **SmartRecruiters** (`smartrecruiters.py:124-141`): `_fetch_one(slug, keywords, per_slug, cfg)` — `location` is never passed anywhere; a "Remote" search stores onsite jobs; a city search returns all-locations jobs.
- **The Muse** (`themuse.py:20-21`): `params={"page": page, "take": 50}` — the `location` argument is entirely unused (matching is title/locs/cats only).
- **Arbeitnow / Personio**: no remote-only filter for "Remote" searches (arbeitnow.py:25-49 has no location handling; personio.py:222-224 filters only for non-remote locations) — DACH onsite jobs flow into remote searches.
- **Glassdoor** (`glassdoor.py:85-92`):
  ```python
  location=location if location and location.lower() != "remote" else "United States",
  ...
  remote="remote" in location.lower() if location else False,
  ```
  JSON-LD items carry no location, so the code *copies the search string into every job's location* ("Austin" searches get `location="Austin"` on jobs that may be anywhere; "Remote" searches flag every job `remote=True`). This contradicts the module's own docstring ("leave the rest empty rather than guessing") and poisons downstream location filters / work-mode categorization.

**Fix:** mirror the greenhouse/ashby pattern: client-side filter (skip non-remote rows for Remote searches; substring match for city searches) or store `location=""`/`remote=None` when the source provides no signal. For Glassdoor, set `location=""` and `remote=False` unless the URL slug carries a location marker.

## P2-5. `requests.Timeout` (ReadTimeout) escapes the best-effort guards — isolation granularity broken in 3 adapters

`requests.exceptions.ReadTimeout` is **not** a subclass of `requests.exceptions.ConnectionError` (verified: `Timeout.__mro__ = [Timeout, RequestException, OSError, Exception]`), so every `except (HTTPError, ConnectionError)` misses it:

- **greenhouse.py:199-204** — the detail fetch is documented "keep the title-only Job we already have", but a ReadTimeout during one of the ≤2 detail GETs propagates out of `_fetch_one_board`, discarding **all of that board's already-collected matches** (the outer per-board `except Exception` then isolates the board, but its rows are lost).
- **ashby.py:237-242** — the futures loop catches **only** `RuntimeError`; a ReadTimeout on `jobs.ashbyhq.com/{org}` (309 KB page for openai) escapes `fetch()` entirely and degrades the **whole Ashby source** even when 4 other orgs succeeded — inconsistent with the Greenhouse/Lever/SmartRecruiters family that catches `Exception` per board.
- **personio.py:180-196** — `_fetch_slug` catches `(HTTPError, ConnectionError)`; a ReadTimeout escapes into the serial loop (`personio.py:213-214`, no try) and kills the whole Personio source, discarding already-fetched tenants.

**Fix:** catch `requests.RequestException` (or add `Timeout`) in those guards: greenhouse detail loop `except (HTTPError, ConnectionError, Timeout): continue`; ashby futures loop `except Exception as e:` (mirroring greenhouse.py:81); personio loop wrap `_fetch_slug` or broaden its handlers. Add a unit test injecting a ReadTimeout.

## P2-6. `score_jobs.mjs` retryable-error classifier is narrower than runner.mjs / llm.py — SDK 5xx/fetch errors get quarantined instead of retried

**Files:** `ingest/llm/score_jobs.mjs:92` vs `ingest/llm/lib/runner.mjs:88` and `ingest/jobsearch/llm.py:43-45`

```js
// score_jobs.mjs:92 — PER-ITEM classifier
const RETRYABLE_RE = /429|rate|timeout|ECONNRESET|ETIMEDOUT|temporar/i;
```

runner.mjs and llm.py additionally match `ECONNREFUSED|EPIPE|fetch failed|status 5\d\d`. The runner comment explicitly says the SDK's real 503 format is `"API request failed with status 503"` — which does **not** match the per-item regex. So a transient 503/fetch-failure inside `scoreOne` becomes `parseError: "sdk_error: ..."` → `ok:false` → quarantined (llm.py:205-207), never retried in-run, and the whole batch's affected jobs finish the run unscored (they do self-heal on the *next* run since failures aren't cached — but the scheduler cadence means hours of missing LLM scores, plus quarantine noise that is supposed to mean "malformed model output").

**Fix:** make score_jobs.mjs import/share one regex constant with runner.mjs (e.g. export `RETRYABLE_RE` from `lib/runner.mjs` and use it at line 92), keeping the three definitions from drifting again.

## P2-7. `net.py` Retry-After / backoff primitives are dead code in the fetch path

**Files:** `ingest/jobsearch/net.py:42-83` (helpers + tests exist) — grep shows **zero non-test importers**; `sources/base.py:177-200` (`fetch_json`/`fetch_text`) performs no retry, no Retry-After handling, no backoff on 429/5xx.

Consequences visible in adapters: Personio handles 429 by returning a `"rate_limited"` note and giving up for the run (personio.py:192-193); JSearch turns 429 into a hard source error (jsearch.py:99-102); WTTJ is the only source with a cred-refresh retry. The Step-D port shipped the primitives but never wired them into the one seam every source shares.

**Fix:** wire a bounded retry into `fetch_json`/`fetch_text` (attempt 2 on 429/5xx + `parse_retry_after_ms(response.headers.get("Retry-After"))` or `backoff_delay_ms(attempt)`, max 2 retries, keep it mockable so existing fixtures stay single-call by default).

## P2-8. Ashby/Personio zero-match fallback returns the *entire* board (noise pollution)

**Files:** `ingest/jobsearch/sources/ashby.py:249-259`, `ingest/jobsearch/sources/personio.py:227-231`

```python
# If the filter is too aggressive (0 hits on a populated board),
# fall back to unfiltered ...
all_jobs = kept or all_jobs
```

For any query whose terms don't appear in title/team (Ashby's HTML path has *no description* — `description=" ".join(desc_bits)` is team/employment only), the fallback returns up to `num_results` **completely unrelated** jobs (e.g. a "golang" query returns 20 arbitrary OpenAI postings). They are stored under the query, occupy the `jobs_by_query` window, get TF-IDF-ranked near-zero, and (since description is thin) can even reach the LLM top-N on sparse boards. Documented as a deliberate tradeoff, but it directly degrades query purity and the coverage metric, and interacts badly with P2-3 (the fallback also caps at `num_results` of *unfiltered* rows, displacing potential real matches from other orgs).

**Fix:** drop the fallback for multi-term/narrow queries, or keep only rows sharing ≥1 token with the query and mark the source result degraded ("0 keyword matches on N boards") so the run report reflects the truth. At minimum exclude fallback rows from the LLM top-N selection.

---

# P3 — polish

## P3-1. `is_within_days` boundary is off-by-one (a job posted exactly N days ago fails an N-day filter)

**File:** `ingest/jobsearch/sources/base.py:160-174`
```python
posted = datetime.strptime(date_str[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
cutoff = datetime.now(tz=timezone.utc) - timedelta(days=days)
return posted >= cutoff
```
`posted` is midnight; `cutoff` carries the current time-of-day, so a date exactly N days old is excluded. **Verified:** `is_within_days((today-7d).isoformat(), 7) → False`. Affects every client-side date filter (careerjet, findwork, jooble, workable, wellfound, wttj). Fix: truncate the cutoff to midnight (`cutoff.replace(hour=0, minute=0, second=0, microsecond=0)`).

## P3-2. Local-time vs UTC date inconsistencies

**Files:** `ziprecruiter.py:44-55, 143` (`date.today()`), `wttj.py:278-285` (`date.today()`), `reposts.py:448` (`today or date.today()`) — while `base.py` uses `datetime.now(timezone.utc)`. On the HK (UTC+8) container, "today/yesterday"-derived dates and ghost `days_old` can be off by one day vs. the rest of the pipeline. Fix: `datetime.now(timezone.utc).date()` everywhere.

## P3-3. `normalize_date` has no epoch-milliseconds guard (contrast `_lever_date`)

**File:** `ingest/jobsearch/sources/base.py:112-113` — `datetime.fromtimestamp(value, tz=utc)` treats any int/float as **seconds**; an API returning ms (the common variant) silently yields far-future dates (year 56xxx). `_lever_date` (lever.py:175-191) has the correct `abs(value) > 10**11` heuristic. Currently no source sends ms, so this is hardening: port the heuristic into `normalize_date`.

## P3-4. `date_filter` / `job_type` are unreachable from the CLI; freshness defaults are inconsistent

**File:** `ingest/jobsearch/cli.py:99` — `search_all_sources(keywords, location, source_list, num, cfg)` never passes `date_filter`/`job_type`; every adapter's date/job-type params are dead in production. Only Adzuna applies a default freshness window (`adzuna.py:62`, `effective_date_filter = 45`), so all other sources store arbitrarily stale postings while Adzuna silently excludes >45d ones — inconsistent freshness semantics. Fix: add `--days N` to the CLI and pass it through (default e.g. 30d), or drop the unused params.

## P3-5. Merged rows keep the first-seen `search_query`

**File:** `ingest/jobsearch/storage.py:263-306` — the merge branch never updates `search_query` (identity fields fixed). A job first stored under query A and re-found under query B is invisible to `jobs_by_query(B)` (report/scoring/export for B miss it). Acceptable modeling choice, but worth a comment or a `queries` many-to-many when multi-query tracking matters.

## P3-6. `jobs_by_query(limit=500)` window: tail rows are never re-scored

**Files:** `cli.py:125, 138`, `scoring.py:74-77` — scoring operates only on the top-500 stored rows for the query (ordered by existing score); rows beyond 500 keep stale TF-IDF/LLM scores forever and are excluded from reports. With the 4h scheduler and ~440 deduped rows/run, a query crosses 500 within days. Fix: paginate scoring or re-rank by `scraped_at` recency + score.

## P3-7. Six adapters crash if called without `cfg` (no `cfg or Config()` default)

**Files:** `arbeitnow.py:22-25`, `themuse.py:16-18`, `remotive.py:13-15`, `remoteok.py:24-27`, `jobicy.py:20-23`, `linkedin_guest.py:79` — they forward `cfg` straight into `fetch_json`/`fetch_text`, which dereference `cfg.http_timeout_s` → `AttributeError` on `cfg=None`. The registry always passes cfg, so prod is safe; the missing default breaks the documented "thin adapter" calling convention every other adapter honors (19 of 25 have it). Fix: add `cfg = cfg or Config()` (and drop the now-unused local `Config` imports where applicable).

## P3-8. Telegram digest has no length guard (4096-char API limit)

**File:** `ingest/jobsearch/alerts.py:74-87` — 10 jobs × title+company+link can exceed Telegram's 4096-char cap with long URLs (LinkedIn/Greenhouse redirect URLs with query params); the API then returns 400, `send_telegram` returns False, and the same oversized digest retries (and fails) every cycle — alerts silently dead while "pending". Fix: chunk the digest into ≤4000-char messages or truncate links (send loop until all chunks succeed; mark only after full success).

## P3-9. Scheduler's 280s subprocess timeout can kill healthy cycles

**File:** `scripts/search_scheduler.py:66` — `subprocess.run(cmd, timeout=280)` while a default 22-source run includes Personio's mandated ≥25s-per-request pacing (≥50s for 2 tenants), USAJobs 1s page pacing, Wellfound's Playwright launch (~10-30s), and 2 LLM batches (each up to `subprocess_timeout_s=120`). A slow-but-healthy cycle is SIGKILLed mid-run: the run row stays unfinished, alerts for that cycle never fire (next cycle mostly cache-hits, so it recovers). Fix: raise the timeout (e.g. 600s) or make it env-configurable (`JOBSEARCH_SCHED_CYCLE_TIMEOUT`).

## P3-10. WTTJ job links hardcode the `/fr/` locale

**File:** `ingest/jobsearch/sources/wttj.py:149-150` — `link = f"{_WTTJ}/fr/companies/{org_slug}/jobs/{job_slug}"`. English-locale consumers get French pages (works via redirect, but inconsistent with an `en` search index `wttj_jobs_production_en`). Fix: `/en/`.

## P3-11. LinkedIn Guest hardcodes `work_type="2"` (remote) for every search

**File:** `ingest/jobsearch/sources/linkedin_guest.py:80, 93` — a city search ("Austin") is silently constrained to `f_WT=2` (remote-only work type), under-filtering city searches; a `work_type` param exists but the registry can't reach it (positional signature). Fix: derive work_type from the location (remote search → "2", else omit `f_WT`), or expose it via cfg.

## P3-12. Minor hygiene

- `sources/__init__.py:118` + `:130` — duplicate `from .. import trust as trust_mod` (dead first import).
- `adzuna.py:106-111` — dead `if job:` re-check after `continue` on `not job`.
- `storage.py:339-355` — `export_jsonl` whole-DB path silently caps at `limit=5000` rows (documented in docstring, but no log/warning when hit).
- `transport.py:45-47` — hardcoded Netlify blob-store UUID + `config.py:84-85` hardcoded Netlify site URL (already on the P3 backlog as "Netlify site-ID 3-place hardcoding").
- `config.py:236` — `os.environ.get(env_key) or file_values.get(env_key)`: an empty-string process-env override silently falls back to the file value (can't override a key "off"); also `_load_env_file` doesn't handle `export KEY=...` prefixes.
- `models.py:82` — `__import__("json")` inside `to_dict` (works, but import at module top for clarity).

---

# Test-coverage gaps (critical paths lacking direct tests)

## T-1. Ghost own-ATS test uses bare `"Greenhouse"` — masks P1-1
`tests/test_reposts.py:201-216` (`test_ghost_not_flagged_when_own_ats_sighting`) constructs `source="Greenhouse"`, but production emits `source="Greenhouse.stripe"`. The test passes while production behavior diverges. **Add a dotted-source case** (e.g. `source="Greenhouse.acme"`) — this single test would have caught P1-1.

## T-2. No test for linkless re-run duplication (P2-1)
`tests/test_storage.py:142` (`test_empty_links_are_not_indexed`) only checks the unique index doesn't reject empty links — nothing asserts the invariant "re-running the same search must not duplicate jobs" for `link=""` rows. Add: upsert same linkless job twice → expect 1 row / (0 new, 1 merged).

## T-3. Migration chain only partially covered
`tests/test_storage_v3.py:28-55` covers a simulated v2→v5 regression; `test_storage.py:40-58` covers double-init idempotency. Missing: (a) **v1→v2** upgrade (trust columns on a v1-shaped DB), (b) the **half-applied migration guard** (storage.py:209-214 — simulate a crash between ALTERs by pre-adding e.g. `trust_score` without stamping v2, then reopen), (c) `alert_log` upgrade from a genuine v4 DB.

## T-4. No truncation-semantics tests for the P2-3 sources
USAJobs and JSearch pagination are tested (`test_sources_freekey.py:291`, `test_sources.py:186`), but nothing pins the fetch-depth contract for WTTJ (page 0 only), Workable (limit 20, first page), LinkedIn Guest (`max_pages=1` ⇒ ≤25 cards), Jooble (`count≤20`), Careerjet (page 1). Even if the caps are accepted policy, tests should assert "num_results above the cap returns ≤ cap without error" so any future pagination work is intentional.

## T-5. No cross-run dedup↔storage interplay test (P2-2)
No test runs dedup+upsert twice with the same job arriving from two different sources across runs — the scenario that produces permanent duplicate rows and false repost clusters. Add an integration test at the `cli._run_pipeline` level (mocked sources) asserting one stored row and no repost cluster for a cross-source duplicate.

## T-6. Node retryable-classification mismatch untested (P2-6)
All LLM seam tests mock at the Python/`ZAI_MOCK` level; no test drives `score_jobs.mjs` with an SDK error message like `"API request failed with status 503"` and asserts it propagates as retryable (the runner-level regex is tested, the per-item one is not).

---

# Areas audited and found sound (negative results, for the record)

- **Migrations v1→v5** (storage.py:180-221): additive-only, per-migration `BEGIN IMMEDIATE` transactions with rollback, duplicate-column guard for half-applied ALTERs, one row per version — no data-loss path found; idempotent re-init tested.
- **Upsert merge semantics** (storage.py:263-306): fill-only (never overwrites), booleans only ratchet upward, trust/categorization fill-NULL-only, sector never blanked (tested in test_storage_v3.py:159). WAL + busy_timeout=5000 + readonly URI mode all correct and tested.
- **Dedup identity** (dedup.py): thresholds (title>90 AND employer>85) reviewed for false-positive folding — the containment shortcut requires ≥90% length ratio, so "Software Engineer" vs "Software Engineer II" (85) and plural-only variants (94, same posting) behave correctly; ladder-identity swap + first-non-null merge + deterministic source join are sound. Residual risk is the *known* cross-run/cross-source gap (P2-2), not in-run folding.
- **Scoring math** (scoring.py, llm.py:55-58): deterministic weighted overall (0.30/0.25/0.15/0.30), bands consistent with `ALERT_MIN_LLM_SCORE=75`, dims validated Node-side (bad_dim_*), quarantined failures never enter rankings, per-job cache keyed by filled-prompt+version (correct invalidation on prompt v3), `_fill` uses single-pass `re.sub` (no re-substitution bug).
- **Alerts** (alerts.py): mark-only-after-200, unconfigured channel leaves jobs pending, ghost/skipped exclusions — logic correct (digest length is the only gap, P3-8).
- **Pipeline lock** (pipeline_lock.py): mkdir-atomic, PID-liveness + age reclaim, recover-guard TOCTOU serialization, correct lock-dir cleanup — sound.
- **CLI/config plumbing**: `--num/--top-n/--db/--sources/--alerts/--jsonl` all correctly wired; `--db` override post-`load_config` works; unknown-source validation exits 2; process-env-over-.env precedence correct.
- **Time-bomb sweep**: clean (see summary).
- **HN parser, categorize, ats_resolve, trust**: reviewed end-to-end; no defects found beyond those already on the documented P3 backlog (unanchored hex fallback, dedup alias false-positives, unknown-ATS classification, Netlify hardcoding).

---

*Audit performed read-only; all "verified by execution" claims reproduced with throwaway `/tmp` databases and pure-function calls — no repo state was modified.*
