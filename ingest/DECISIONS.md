# BUILD DECISIONS — v2 FINAL (2026-08-23)

Status: **FINAL for Phase 5 build.** v1 was peer-reviewed (opus, `DECISIONS_REVIEW.md`).
All 8 verdicts processed: 2 ENDORSE, 3 ENDORSE-WITH-CHANGES, 3 MODIFY — every MODIFY
and change accepted below, none rejected. Changes are marked **[R#]** with the review
finding that motivated them.

Canonical feature count correction **[R-MASTER_PLAN §7.4]**: the journey has **201
features** (121 original A–M + 80 new from gap audit), not the stale "158" headline.
MASTER_PLAN.md is the canonical reference.

---

## D1. Build language: **Python core + Node subprocess for LLM calls** (amended)

Python for data/sourcing/storage/scoring/CLI. JS side runs under **Node, not Bun** **[R1]**:
verified fact — Bun 1.3.14 lacks `node:sqlite`, which career-ops `tracker.mjs` requires;
one runtime for all subprocesses avoids dual-runtime drift. (Bun stays as fallback if
z-ai SDK misbehaves under Node — verify on Day 0.)

**D1.1 Seam contract (load-bearing, build FIRST in Week 1)** **[R1,R2]**:
- Every `.mjs` LLM script prints ONE JSON envelope to stdout:
  `{"ok": true, "schema_version": "1", "data": {...}}` or
  `{"ok": false, "schema_version": "1", "error": {"code": "...", "message": "...", "retryable": bool}}`.
  Logs go to stderr only. Exit code 0 always when envelope is produced; nonzero = crash.
- Python passes payloads via temp file or stdin (argv overflows on resume+JD batches);
  whitelists env per child.
- Every subprocess call has `timeout=` + process-group kill; KeyboardInterrupt handler
  reaps children and cleans temp files (orphaned children holding DB locks otherwise).
- Payloads larger than argv limits go via temp files.

**D1.2 Malformed-LLM-JSON resilience spec** **[R2]** (the highest-probability failure
mode, currently untested in experiment code):
1. Salvage parse: fenced-block extraction → balanced-brace scan → first valid object.
2. Bounded retry: 2 retries with backoff on parse failure / retryable envelope errors.
3. Quarantine: failures land in a `quarantine` table with raw response; **sentinel
   scores NEVER enter rankings** (exp 02's `score:-1` pattern is banned).
4. Fixture corpus of malformed outputs (fenced, truncated, double-object, prose-wrapped)
   + a mock-SDK injection seam (`ZAI_MOCK=<fixture>` env var in `.mjs`) — all tested.

## D2. In-scope features: **skip J7; human-assist G1/G2; curl-cffi before proxies; no web UI** (endorsed, unchanged)

Details as v1. Additional framing **[R2]**: "E2E" claims about G-phase always carry the
"human reviews and submits" caveat in docs. Chrome-extension distribution is
out-of-scope for the container build; document install-from-source only.

## D3. Commercial API budget: **free tiers + $1 total** (amended)

As v1 (Hunter.io, Apollo.io, Adzuna, Affinda, Apify free tiers; pay only 2captcha $1;
skip Levels.fyi API / Bright Data). Amendments:
- **Quota-exhaustion behavior defined** **[R3]**: a source that 429s/exhausts quota
  degrades gracefully — mark source as `degraded` in run report, continue with other
  sources, never crash the pipeline. Quota state logged to telemetry.
- **Secrets policy resolved** **[R4]**: `.env` IS committed (git is our disk — no durable
  local disk exists). Documented explicitly in README so external reviewers' P0
  "secrets in git" findings can be waived with context. The GitHub PAT lives only in
  chat/session env, never in files.
- **RSSHub**: public instance only — Docker is not installed in the container **[R5]**.
  Fallback: feedparser directly against company PR/blog feeds.

## D4. CRM + tracker data model: **SQLite single source of truth, Python sole writer** (modified)

**[R6 — resolves the D4×D5 two-sources-of-truth conflict]**
- SQLite (WAL mode, `busy_timeout=5000` set on every connection, enabled at DB creation)
  is the SINGLE source of truth for applications/contacts/conversations.
- career-ops's markdown-as-truth + SQLite-as-derived-index architecture is NOT adopted;
  its tracker normalization LOGIC gets ported to Python (2–3 days, spread over Weeks 2–4).
- **Single-writer policy**: ALL writes go through Python. Node-side `.mjs` scripts open
  SQLite read-only (`mode=ro`) or receive data via the D1.1 envelope. career-ops's own
  derived-index DB (if used) stays a SEPARATE file.
- `pipeline-lock.mjs`'s ~70-LOC mkdir lock protocol gets ported to Python **[R7]** —
  cross-runtime file locking is dropped.

## D5. Career-ops integration: **Node subprocess for 5 files** (modified)

- `tracker.mjs`, `scan.mjs`, `scan-ats-full.mjs`, `verify-cv-facts.mjs` run under
  **Node v24** (verified: `node:sqlite` exists there, missing in Bun 1.3.14) **[R1]**.
- `pipeline-lock.mjs` is a library, not a CLI — its mkdir protocol is ported to Python
  instead of being shelled out to **[R7]**.
- `scan.mjs` needs `portals.yml` + data provisioning (~1 day hidden cost) — descope to
  "port logic to Python later" if provisioning exceeds half a day **[R8]**.
- Per-file smoke test in Week 1 test suite BEFORE any feature depends on it.

## D6. Repo structure + bootstrap (amended)

As v1 (`jobsearch/` package, `llm/` scripts, `tests/`, `pyproject.toml`, experiments/
frozen, third-party repos re-cloned to `/home/z/repos/`, provenance headers) plus:
- **Day-0 tasks**: re-clone the 4 Week-1 source repos (they are NOT in the GitHub
  backup); vendor the z-ai SDK into `vendor/` (global install is a recycle hazard) **[R9]**.
- **`bootstrap.sh`**: recreates environment after container recycle (venv, pip install
  -e, SDK symlink, runtime pins) **[R10]**.
- **CI policy**: pre-PR command = `pytest -m "not live"` all green; that's the gate **[R11]**.
- **Config management**: one loader (`jobsearch/config.py`) maps career-ops YAML
  (profile.yml/portals.yml), ResumeWing env config, ai-job-search markdown+CSV into a
  single config object — decided now to avoid Week-3 config tax **[R12]**.
- **Data layout**: `data/` (gitignored, runtime DBs + caches), `data/cache.db` (LLM cache
  doubles as telemetry store) **[R13]**.

## D7. Testing strategy (modified)

As v1 (pytest, HTTP mocked by default, `@pytest.mark.live` opt-in, lifted components
tested before dependencies) plus **[R2]**:
- Malformed-JSON fixture corpus + salvage/retry/quarantine path tests (D1.2).
- Mock seam: `ZAI_MOCK=fixture.json` env var in `.mjs` scripts bypasses the SDK for tests.
- Subprocess timeout-expiry, signal, KeyboardInterrupt-cleanup, and SQLite
  busy/conflict paths each get at least one test.
- One live smoke test deliberately eliciting a bad LLM response (proves resilience
  end-to-end).

## D8. LLM caching + rate limiting (modified)

As v1 (SQLite cache, pacing 10-batch/1s-gap) with corrections **[R14 — refuted by exp
02's own data]**:
- **Pre-filter is RELATIVE top-N, not absolute cutoff**: exp 02 TF-IDF scores ranged
  5–12/100 while LLM scores ranged 5–85 — an absolute 30% TF-IDF cutoff would have
  dropped every job the LLM ranked top. Rule: TF-IDF ranks the pool, LLM scores the
  top-N (default 20) by rank.
- **Cache key = hash(prompt + prompt_template_version)** — prevents stale-cache
  poisoning across 8 weeks of prompt edits **[R15]**.
- **429/backoff defined**: linear, 8s × (attempt+1) so attempts wait 8s, 16s
  (matches the GitHub backoff pattern documented in HANDOFF.md), max 2
  retries (3 total attempts: 1 try + 2 retries) then degrade (D3 quota
  behavior). NB: previously described as "exponential, max 3 retries"
  — corrected to match the actual `llm_max_retries=2` and
  `llm_retry_backoff_s * (attempt+1)` code paths in `jobsearch/config.py`
  and `jobsearch/llm.py` (PR_REVIEW_DOCS_v2 P1-5).

## D9–D13. New decisions from review Angle 4 (missing decisions)

- **D9 Error-handling policy**: the D1.1 envelope IS the error contract; batch
  operations tolerate per-item failure (partial results + quarantine, never all-or-nothing).
- **D10 Logging/telemetry**: `loguru` for structured logs; every LLM call logs latency,
  tokens, cache hit/miss, error class to `data/cache.db` telemetry tables **[R16]**.
- **D11 Prompt asset management**: prompts live in `jobsearch/prompts/` as versioned
  files; the version feeds the D8 cache key. Prompts are the core IP — treated as
  first-class assets, never inline strings **[R17]**.
- **D12 Schema migrations**: additive-only + version-stamp discipline (ai-job-search
  pattern, documented as a strength in exp 12) for the tracker DB across 8 weeks **[R18]**.
- **D13 Research debt register**: 6 features (P1–P4, F8, I9) never went through gap
  research — flagged ⚠️ provisional in MASTER_PLAN; re-research before building them **[R19]**.

## Build-plan rebalance **[R20]**

- **Generic template+LLM engine** (~1 day, Week 5): template pack + jurisdictional
  lookup table + LLM call via llm.py. The 11 true-gap features become content packs
  (~1–2h each) → ~20h instead of 41h.
- Packs spread across Weeks 5–7 (they depend only on llm.py + templates).
- Week 7 focuses on offer-analysis core (comp breakdown, negotiation, onboarding).
- Week 1 critical path = seam contract + tracker schema (D1.1 + D4) — both decided here.

---
*Sources: HANDOFF.md §5 (options), DECISIONS_REVIEW.md (verdicts R1–R20), MASTER_PLAN.md §7.4 (feature count), exp 02 data (D8 refutation), live runtime verification 2026-08-23 (D5 Bun/node:sqlite).*
