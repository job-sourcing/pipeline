# CONSOLIDATION — Two Job-Sourcing Streams → One Repo (2026-08-27)

> **Decision**: `strbtwc/job-sourcing-research` (this repo) is the **single go-forward home**
> for the job-sourcing stream. `strbtwc/ai-job-search-experiments` becomes the **frozen e2e
> research archive** for the wider job-search journey (resume / interview / networking /
> offer facets beyond sourcing).
>
> **Provenance**: everything below moved from `ai-job-search-experiments` @ commit
> **`7e97855`** (= `main` after merging PR #1, which contained the full Week-1 build:
> 12 commits, 124 files, 435 tests @ 92% coverage, two opus peer-review rounds + CodeRabbit
> pass). Nothing was cherry-picked from unmerged branches; the source repo's `main` is the
> complete, self-contained archive.

---

## 1. Why this direction

| Consideration | Verdict |
|---|---|
| User instinct | "job-sourcing one may be more focused and less noisy" — confirmed by inventory: 569 files here are ~all sourcing-relevant; track1-h's 411 files are ~2/3 wider-journey research |
| Methodology position | `job_sourcing_methodology.md` already synthesizes T1+T2+T3; the natural next step (its §9 + HANDOFF Aspect 2) was always "build the ingest pipeline in this repo" |
| Code maturity | The working pipeline (jobsearch package) is a *component*, not a repo-scale product — it slots cleanly under `ingest/` |
| History | track1-h is NOT deleted; its `main` holds the complete archive + all research packets; a banner (added 2026-08-27) points sourcing work here |
| Scope hygiene | Keeping e2e research (FEATURE_MAP's 201 features: resume tailoring, cover letters, interview prep…) OUT of this repo preserves the focus that made this repo the keeper |

## 2. What moved INTO this repo (complete list)

### 2.1 `ingest/` — the working pipeline (verbatim from track1-h root)

| Path (new) | Was (track1-h) | Contents | Verification |
|---|---|---|---|
| `ingest/jobsearch/` | `jobsearch/` | Python package, 5,086 LOC: `cli.py`, `config.py`, `dedup.py`, `llm.py`, `models.py`, `pipeline_lock.py`, `prompts.py`, `prompts/score_jobs.md`, `scoring.py`, `storage.py`, `__init__.py` + `sources/` **21 modules** (adzuna, arbeitnow, ashby(stub), base, careerjet, findwork, greenhouse, hn_whos_hiring, jobicy, jobspy_source, jooble, jsearch, lever, linkedin_guest, remoteok, remotive, smartrecruiters, themuse, usajobs, wellfound, workable, `__init__`) — 19 sources registered in default search | 435 tests pass post-move; live E2E (Remotive+Arbeitnow → 10 jobs) |
| `ingest/tests/` | `tests/` | 22 test files, 411 test functions (435 w/ parametrize), `conftest.py`, `fixtures/{llm,sources}` | full suite green in new location (10.4s) |
| `ingest/llm/` | `llm/` | Node LLM seam: `score_jobs.mjs`, `lib/envelope.mjs`, `lib/runner.mjs` (SDK resolved relative to `llm/../..` — preserved) | unit tests + `ZAI_MOCK` replay seam |
| `ingest/vendor/z-ai-web-dev-sdk/` | `vendor/` | Vendored SDK (ISC) — survives container recycles, no npm install | `node -e import(...)` OK |
| `ingest/scripts/signup/` | `scripts/signup/` | Signup automation (12 files): `lib/{__init__,stealth_browser,v3mail,mailtm,email_unified,email_poll,state}.py` + per-service `{adzuna,findwork,usajobs,jsearch,careerjet}.py` (Jooble's key was user-provided — no signup script needed). **Edited during move**: `lib/state.py`/`stealth_browser.py`/`v3mail.py` absolute container paths → repo-relative `ingest/data/signup_artifacts/` (override: `SIGNUP_ARTIFACTS_DIR`); signup form URLs updated to the go-forward repo | used to activate Adzuna+Findwork keys 2026-08-26
| `ingest/docs/DEVELOPMENT.md` | `docs/DEVELOPMENT.md` | Dev guide (adding sources/LLM scripts/migrations) | — |
| `ingest/.env` | `.env` | 6 API keys + provenance comments. **Edited during move**: stale unused `DATABASE_URL` line removed (real knob = `JOBSEARCH_DB`); JSearch block updated per user (subscribed; free=500 req/mo; benchmark-only verdict; dev-site pay-as-you-go acceptable). Committed deliberately — git IS the disk (no durable local storage); external reviewers: waive the credential-in-git P0 | Adzuna+Findwork+Jooble verified live 2026-08-26 |
| `ingest/pyproject.toml` | `pyproject.toml` | pkg `jobsearch` v0.1.0, entry point `search-jobs`, pytest live-marker config | `pip install -e ingest/` (PEP 668 note in README) |
| `ingest/package.json` | `package.json` | Node ≥20 contract for `llm/*.mjs` | — |
| `ingest/bootstrap.sh` | `bootstrap.sh` | venv/bootstrap + smoke (path-relative; relocatable) | — |
| `ingest/SOURCE_AUDIT.md` | `SOURCE_AUDIT.md` | Live-verification matrix per adapter (167→203 lines: added consolidation note + §7 status deltas) | — |
| `ingest/DECISIONS.md` | `DECISIONS.md` | Engineering decisions D1–D13 (Python core + Node LLM seam, SQLite single-writer WAL, .env-committed policy, testing strategy, caching) | peer-reviewed (DECISIONS_REVIEW.md) |
| `ingest/DECISIONS_REVIEW.md` | `DECISIONS_REVIEW.md` | The opus review of D1–D13 (kept: it documents *why*) | — |
| `ingest/LICENSE` | `LICENSE` | MIT + lifted-code provenance (**note: job-ops dedup port is AGPL-3.0 + Commons Clause — verify before any redistribution**) | — |

### 2.2 `archive/track1-experiments/` — sourcing-relevant research summaries

| Path | Why kept |
|---|---|
| `07_autopilot_jobhunt/` (SUMMARY.md + validation.json) | Telegram-bot alert path (validated) — the alerts primitive for B13 |
| `09_linkedin_job_scraper/` (SUMMARY.md + dedup_test_result.json + discovered_jobs.json) | LinkedIn Guest API first confirmation + detail-page parse patterns |
| `10_career_ops_deep/` (SUMMARY.md) | T2 portability/coverage audit (the T1↔T2 relationship map) |
| `12_ai_job_search_deep/` (SUMMARY.md) | python-jobspy recommendation, rate-limit verifications, salary-parse patterns, 403 protocol |
| `13_job_ops_extractors/` (SUMMARY.md) | Seniority/salary extractor patterns (job-ops, AGPL provenance) |
| `22_gap_infra_ops/` (SUMMARY.md + findings.json) | Verified rate limits (Adzuna 25/min…, JSearch tiers, Levels.fyi free MCP endpoint, O*NET/EDGAR…) |

## 3. What STAYED in `ai-job-search-experiments` (and why)

The full inventory of what did NOT move (all still on its `main` @ `7e97855`, repo now
banner-marked as the frozen e2e archive):

| Item | Disposition rationale |
|---|---|
| `MASTER_PLAN.md`, `FEATURE_MAP.md` (1834 L), `REPORT.md`, `FINDINGS.md`, `GAP_AUDIT.md`, `GAP_RESOLUTIONS.md/.json` | **e2e journey scope** (201 features across resume/cover-letter/interview/networking/offer/upskill) — not sourcing. This repo's methodology §2 already extracts the sourcing-relevant wisdom with citations. If a later session builds the e2e product, that archive is the bootstrap. |
| `HANDOFF.md` (884 L) | Superseded for sourcing by this repo's `HANDOFF.md`; still authoritative for e2e history. Its §4 8-week plan (Weeks 2–8) remains the plan-of-record for the *other* facets. |
| Experiment dirs `01, 02, 04, 08, 11, 14, 15, 16, 17, 18, 19, 20, 21` (raw research packets, ~260 files) | Non-sourcing facets (resume-wing APIs, ATS scoring, hr-breaker, resume markdown, company-research agent, skill packs, salary gap, company intel, team research, LinkedIn networking, resume profile, interview upskill, offer/post-offer). Raw data noise for a sourcing repo. |
| `PR_REVIEW_*.md` (9 files) | Process artifacts of PR #1 — historical; the PR itself + merge commit carry the record. |
| `22_gap_infra_ops/` raw files beyond SUMMARY+findings | Kept SUMMARY + findings.json (the distilled result); raw searches stay in archive. |
| `.gitignore`, stale `README.md` quickstart | Replaced here by root `README.md` (rewritten) — track1-h README gets the consolidation banner instead. |

## 4. What was ALREADY here (unchanged by the merge)

`job_sourcing_methodology.md` (951→969 L, edited per §5 below) · `.agents/SKILL.md` (699 L) ·
`scripts/` (29 files: 21 probes + 8 validators incl. `gap_fill_post_p0_v2.py`) ·
`scripts/job_sourcer.py` (678 L standalone integrated sourcer — **has the ZenRows + Supabase
transports the jobsearch package lacks**; fold-in candidate, see HANDOFF) ·
`validation_results/` (16 files, 8 subdirs) · `research_data/` (493 files) · `download/` (7) ·
`worklog.md` (appended) · `HANDOFF.md` (rewritten for the consolidated state) ·
`.env.example` (kept; `ingest/.env` is now the live key store).

## 5. Reconciliation deltas applied (the "reconciliating dive")

Ten substantive conflicts between the two streams were found and reconciled. Full table:
**`ingest/SOURCE_AUDIT.md` §7**. Summary:

1. **JSearch** — user subscribed (free=500 req/mo, near-worthless) → benchmark-only; dev-site pay-as-you-go acceptable if needed. (`§8.1` + `.env` + §7)
2. **Jooble** — keyed API verifiably WORKS (T1) vs "CF blocks everything" (T3): reconciled — T3's block was the website surface; 500-LIFETIME cap verdict stands → skip-by-default, adapter kept.
3. **Careerjet** — keyed API + IP-allowlist (T1) vs "reclassify/drop" (T3): both recorded; drop-for-quality verdict (120-char excerpts) kept in trust ladder.
4. **Ashby** — adapter stub says "401 everywhere"; T3 verified the **HTML board works no-auth** → stub is superseded; rebuild as HTML-board adapter (next step).
5. **Wellfound** — T1 built Playwright+stealth; T3 verified plain curl-cffi Chrome131 works → curl-cffi first, Playwright fallback.
6. **Workable** — T1's global search endpoint (~170k jobs, all customers) vs T3's per-slug surfaces → global endpoint is the winner path; per-slug = supplement/fallback.
7. **HN Who's Hiring** — methodology open-question #12 → RESOLVED (built, 513-LOC adapter).
8. **Free-key post-activation validation** (§8.1) → DONE for Adzuna/Findwork/Jooble via the pipeline; USAJobs/Careerjet IP-blocked (keys stored).
9. **SmartRecruiters** — endpoints independently verified identical (no change needed).
10. **Sprint-1 "thin orchestrator"** → superseded by the relocated `jobsearch` package (§9 annotated).

## 6. Post-merge verification (2026-08-27)

- `cd ingest && python3 -m pytest -q` → **435 passed, 16 deselected (live), 10.4s** — identical to pre-merge.
- `python3 -m jobsearch.cli "python developer" --sources Remotive,Arbeitnow --num 5 --no-score` → 10 real jobs through fetch→dedup→SQLite→rank. `.env` loaded from package root.
- `node` vendored-SDK import OK (`ingest/vendor` resolution intact).
- `git ls-files` count: 569 → 692 (tracked adds: ingest 112 files + archive 10 + root docs = net +123).

## 7. Repository map after consolidation

```
job-sourcing-research/
├── job_sourcing_methodology.md   # THE strategy spec (WHERE/HOW/HOW MUCH/WHAT)
├── CONSOLIDATION.md              # this file — merge record + full cross-walk
├── HANDOFF.md                    # consolidated handoff + next steps (read 2nd)
├── README.md                     # repo guide (rewritten)
├── ingest/                       # ← the working pipeline (from track1-h)
│   ├── jobsearch/                #   19-source Python package + CLI (search-jobs)
│   ├── tests/                    #   435 tests, fixtures
│   ├── llm/ + vendor/            #   Node LLM scoring seam + vendored SDK
│   ├── scripts/signup/           #   signup automation (v3mail, stealth browser)
│   ├── .env                      #   live keys (committed by policy)
│   ├── SOURCE_AUDIT.md           #   per-adapter live-verification matrix + §7 deltas
│   ├── DECISIONS.md(+_REVIEW)    #   engineering decisions D1–D13
│   ├── docs/DEVELOPMENT.md       #   dev guide
│   └── pyproject.toml / package.json / bootstrap.sh / LICENSE
├── archive/track1-experiments/   # 6 sourcing-relevant experiment summaries
├── scripts/                      # 29 probe/validator scripts (incl. job_sourcer.py)
├── validation_results/           # probe outputs (8 subdirs)
├── research_data/                # 493 raw research artifacts
├── .agents/SKILL.md              # 699-L generalized know-how
├── download/                     # research PDFs/MD + sample outputs
└── worklog.md                    # multi-session log (appended)
```
