# FINDINGS — Whole-Stack Architecture Audit (S7-B1, wave 2)

Task: broad architecture review of the job-sourcing stack at HEAD (f337cb1):
module boundaries, layering, dead code, data contracts, the 25-source adapter
estate, transport chain, storage schemas, the CLI, and how the NEW
board-dump/watch/corroborate layer integrates with (or duplicates) the
existing stack. READ-ONLY — no files changed by this audit.

Scope read: all 5 new-layer files (board_dump.py, gha_board_watch.py,
corroborate.py, htmltext.py, linkedin_guest.py), workday.py, transport.py,
base.py, config.py, sources/__init__.py, cli.py, models.py, storage.py (v1-v5
header), alerts.py, ats_resolve.py, workday_dump.py (v1), gha_drain.py,
gha_name_backfill.py, export_ats_directory.py, all 3 workflows,
design-board-v2.md, gitignore, live data artifacts (list.status,
li_index.meta.json, config.json, seed counts). Tests: 829 collected (21 live
deselected); the new-layer five files re-run green (91/91).

---

## VERDICT

**SOLID CORE, DRIFTING EDGES — fix the listing-primitive duplication and the
JSONL-growth path now, before the next feature-cluster lands on them.**

The pre-existing stack is genuinely well-layered: the ingest package is
fetch/parse-only with zero code imports of `scripts/` (verified by grep —
docstring mentions only); the 25-adapter registry + Source/SourceResult/Job
contract + D3 failure isolation is uniform; storage v5 migrations are
additive-only; the durable GHA pattern (drain → backfill → watch) is a real,
validated pattern with budget guards. The NEW dump/watch/corroborate layer
(3 sessions old) is functionally strong — but it was built by **copying its
central primitive four times** and by **standing up a second persistence
paradigm** (committed JSONL) with no compaction or graduation path. Both are
exactly the "calcify before the next session" class the mission asked about,
and the copy-drift has already produced one P1 production bug (watch
timeType facet, fixed d43651d) with three more divergence points latent.

Severity counts: **P0 = 0, P1 = 3, P2 = 5, P3 = 4** (12 findings).
No P0: wave-1 P0s are fixed at HEAD; nothing currently corrupts data or
blocks the single-company reality. The P1s are structural debt whose cost
scales with the user's stated growth direction (more boards, tenant drain,
more providers).

---

## FINDINGS

| ID | Sev | Location | Finding & evidence | Fix (with target arch) |
|----|-----|----------|--------------------|------------------------|
| SA-1 | **P1** | `scripts/workday_dump.py:53-114`, `scripts/board_dump.py:122-196`, `scripts/gha_board_watch.py:136-201`, `ingest/jobsearch/sources/workday.py:409-480` | **Four copies of the exhaustive CXS listing loop, already diverged.** v1 `phase_list` (offset+=20, no guards), v2 `phase_list` (offset+=`_PAGE_LIMIT`, +`.list.status` honest-status), watch `current_postings` (offset+=len(postings) — short-page-safe, +B1 exception guard, +facet bugs of its own), and `workday.dump_board` in the PACKAGE (production-dead: grep shows only tests call it; the docstring "Used by scripts/workday_dump.py" is FALSE — v1 has its own loop). Drift has already bitten: watch's `facets["timeType"]` was never assigned (S7-A2 P1-A, fixed d43651d — a pure copy-omission); stop conditions differ (`offset >= total` vs `offset + len(postings) >= total`); error handling differs (B1 partial-list guard exists only in watch). | Land **one primitive in the package**: `workday.iter_board_postings(board, facets, cfg, on_page=None) -> (rows, complete)` (generator + completion flag; owns facet resolution, wrap guard, total-bound loop, B1 exception→complete=False). All three scripts consume it; `dump_board` becomes a thin wrapper (its 3 tests stay green). This kills the 4-way drift at the root and is the prerequisite for the S5-2 tenant drain (7,617 triples) which needs exactly this primitive, package-side. |
| SA-2 | **P1** | `scripts/workday_dump.py` (263 lines), vs `audit/design-board-v2.md:114-117` | **D3's "thin wrapper" for v1 never happened — a live footgun, not just dead code.** Design D3: "workday_dump.py stays as a thin back-compat wrapper … prefer thin wrapper, one file of truth." Reality: full parallel implementation with the OLD details.jsonl record shape (`{reqId, title, location, …}` vs v2 `{reqId, info, hiringOrg, similarJobsCount}`), no 3-strike retry, no list.status — **and the same default output path as board_dump** (`ingest/data/workday/nvidia_us_fulltime`). Running v1 phases over a v2 dataset appends incompatible detail records (v2 reads them as error rows → silent re-fetch) and `--phase finish` would overwrite the 31-col deliverable with the 10-col v1 CSV. Also contains dead `_page_state()` (lines 48-50). | Delete v1 (the v1 data is already archived in `workday_v1_archive/`, 18MB untracked) or reduce it to a ~20-line wrapper delegating to `board_dump` phases. One file of truth, as designed. |
| SA-3 | **P1** | `ingest/data/board_watch/*.state.jsonl` rewrite `gha_board_watch.py:527-528`; `ingest/data/workday/` 25MB committed; `.git` 39MB | **The JSONL persistence paradigm has no compaction or graduation path — silent, compounding repo growth.** state.jsonl is fully rewritten daily (every commit stores a new full blob: ~99MB/yr git growth per watch at today's 270KB); newposts.jsonl appends ~37MB/yr per watch (S7-A3 measurements). `ingest/data/workday/` already commits 25MB of one-shot dump artifacts (CSV 6.6MB + details 8.5MB + json 9.7MB) that will be REGENERATED per future dump per company. At 10 companies ≈ 1GB+/yr of git history, and `fetch-depth: 0` (board-watch.yml:48) amplifies every runner's checkout. Design Q3 chose JSONL over SQLite for self-containment — reasonable for ONE watch, never revisited for N. | Define the graduation rule NOW, before consumers multiply: (a) dump artifacts (CSV/JSON/report) move to latest-only or a releases/ tag — never accumulate in git; (b) watch state+newposts graduate to a `board_watch.db` (SQLite, same race-proof commit recipe) at >3 watches or >1MB state; alerts.log + config.json stay human-inspectable files. Write the threshold into design-board-v2 or a new storage doc. |
| SA-4 | P2 | `corroborate.py:45-49` importing `_parse_search_results` | **corroborate ↔ linkedin_guest seam: right direction, leaky membrane, duplicated pager.** No import cycle (corroborate → linkedin_guest one-way; `sources/__init__` never imports corroborate — verified). But corroborate imports the underscore-PRIVATE `_parse_search_results`, and there are TWO pagers over the same guest-search endpoint: `linkedin_guest.fetch` (seen_keys dedup, f_TPR 30-day filter, closed-skip, Job view) vs `LinkedInSignalProvider.index_cards` (company-variant filter, card view, resume offset). Both step by len(page_cards) (B2 fix landed in both — the drift hasn't bitten YET), but they will drift independently — the CXS story (SA-1) repeating one layer up. | Promote a public `iter_search_cards(company, location, cfg, start_offset) -> (cards, next_offset, exhausted)` in linkedin_guest; `fetch()` (search view) and `index_cards()` (corroborate view) both consume it. Rename `_parse_search_results` → public. |
| SA-5 | P2 | `corroborate.py:128` (`fetch_text`), `sources/base.py:195-200` (plain requests), `transport.py:165` (supabase dead) | **The new modules sit outside the transport story; the documented fallback chain doesn't exist as code.** corroborate fetches via bare `fetch_text` (no retry, no proxy fallback — a LinkedIn wall degrades the whole layer to `blocked`; honest but no resilience). workday's `fetch_json` likewise direct (fine — CXS has no anti-bot). `transport.supabase_fetch_json` is defined AND tested but used by ZERO adapters (grep: only a config comment) — dead export. Composition policy is per-adapter folklore: usajobs composes netlify→zenrows (usajobs.py:143,152); ziprecruiter/glassdoor hardwire zenrows; the "chain direct → supabase → netlify → zenrows" named in transport.py:187 exists nowhere. | Cheapest honest fix: document the deliberate policy (corroborate = direct-only; the circuit breaker IS the resilience; ZenRows fallback would burn credits on every 429). If resilience is wanted, add `fetch_text_chain()` implementing the chain with an explicit credit guard. Either wire supabase_fetch_json into one adapter or delete it. |
| SA-6 | P2 | `scripts/board_dump.py:124,227` `Config()`; `corroborate.py:104` default; `scripts/gha_board_watch.py:605` `load_config()` | **Config-loading split brain — the cfg=None bug class is still open.** The wave already produced one live crash (db134f3: provider defaulted cfg=None). Today: watch reads the committed `ingest/.env` (the repo's stated "git is our disk" config store, S2) via load_config(); board_dump + corroborate's default construct raw `Config()` — process env ONLY. A future key added to .env (e.g. a LinkedIn proxy knob) works in watch, silently not in dump. | Standardize: all scripts call `load_config()`; corroborate's provider default becomes `cfg or load_config()`; board_dump passes cfg into `get_provider(args.provider, cfg)`. One paragraph in DEVELOPMENT.md: "scripts always load_config(); package code takes cfg as a parameter, never constructs." |
| SA-7 | P2 | `sources/__init__.py:113` (`s.fetch(keywords, location, num_per_source, cfg=cfg)`); adapters' `date_filter` params | **The Source.fetch contract grew params the aggregator never passes — freshness policy is per-adapter folklore.** ~18/25 adapters implement `date_filter` (server-side: adzuna defaults to 45d when unset — adzuna.py:62; jooble SearchPeriod; jsearch date_posted map; client-side: workday, workable, careerjet, wttj, wellfound); linkedin_guest hardcodes f_TPR=30d; the rest unbounded. The aggregator passes neither date_filter nor job_type, and cli.py exposes no flag → the whole filtering surface is test-only dead capability, and "how fresh is a result" differs silently per source with no user control. | Pick one: (a) wire it — `--days` CLI flag → aggregator pass-through (one line each in cli.py + search_all_sources + a Source.fetch call-site), making the per-adapter work real; or (b) delete the params. (a) is ~30 minutes and makes 18 adapters' code honest. |
| SA-8 | P2 | `scripts/gha_board_watch.py:273` (`location="United States"` hardcoded), `corroborate.py:88-92` (`_company_variants` → `"{base} ai"` NVIDIA-specific) | **Growth blockers in the corroboration path for non-NVIDIA companies.** corroborate_new always scopes the LinkedIn index to the US; a non-US company added to board_watch config gets wrong-scoped corroboration forever. Company variants hardcode NVIDIA's sub-brand pattern. | Config gains `corroborate_location` (default "United States" for back-compat); `_company_variants` moves to provider config / per-company suffix list in watch config. |
| SA-9 | P3 | `audit/design-board-v2.md:53-60` vs `board_dump.py:330`, `board_dump.py:54-87` | **Doc drift on the data contracts.** Design D1: "signals.jsonl keyed by reqId" — actual records key on `linkedin_job_id` with `job_req_id` inside (join happens at read time). CSV_COLUMNS = 31 (incl. detailError/matchMethod/dumpDate from review addenda) vs D1's 27 — the addenda never folded back into the doc; column-numbering comments drift (two "22"s at board_dump.py:77-78). The task's own MAP also drifted: `pipeline.py`/`sector.py` don't exist (pipeline lives in cli.py `_run_pipeline`; sector is a Job field + prompts/scoring concern). | One maintenance pass on design-board-v2.md D1 (actual keys, actual 31 cols, supersede semantics per file: details=append+last-wins-on-read, signals=append+filter-on-status, newposts=append+last-line-per-reqId, state=compacted-rewrite). This becomes the JSONL schema doc SA-3 needs. |
| SA-10 | P3 | `scripts/gha_drain.py:39` (subprocess to `ingest/scripts/build_ats_directory.py`), `scripts/gha_name_backfill.py:31` (raw `urllib.request`), `scripts/gha_board_watch.py:66` (sys.path hack); checkpoint bash ×3 (ats-drain.yml:84-132, ats-backfill.yml:70-100, board-watch.yml:60-90) | **Durable-pattern family inconsistency (3 instances, 3 styles).** One shells into a package-internal script, one uses raw urllib (bypassing cfg/UA/timeout doctrine), one imports the package via sys.path hack. The race-proof checkpoint recipe is copy-pasted bash in all three workflows and WILL be copied a 4th time for the Workday tenant drain. | Normalize the family: gha_*.py all import jobsearch (sys.path hack is fine — workflows also `pip install -e ingest`, belt-and-braces); HTTP through the package's fetch seam (urllib bypass in name_backfill is historical, acceptable); extract the checkpoint recipe into a composite action `.github/actions/checkpoint-state` (inputs: dir, rescue-path, commit-prefix) before the 4th copy. |
| SA-11 | P3 | `transport.py:165`, `workday.py:409-419`, `scripts/ats_prober_daemon.py`, `scripts/search_scheduler.py`, `ingest/data/*heartbeat*`, `ingest/data/workday_v1_archive/` (18MB) | **Dead/drift inventory.** (a) supabase transport dead (SA-5); (b) `dump_board` production-dead with a stale docstring (SA-1); (c) local-daemon era artifacts still in tree: ats_prober_daemon (explicitly "replaced" by gha_drain per its own docstring) + search_scheduler + their stale heartbeat files (mtimes Aug 29) — 2 weeks stale, the GHA-durable doctrine superseded them; (d) 18MB of untracked v1 archive data sitting in ingest/data/; (e) egress-probe.yml deleted (25566f3) — no orphaned code paths reference it (clean deletion); (f) scripts/ mixes one-off research probes (zenrows_test*, stealth_*, turnstile_*) with production GHA drivers. | Move daemons to archive/ or delete (keep the heartbeat-auth compatibility in gha_drain until then); prune workday_v1_archive from the disk (untracked, 18MB); optionally split scripts/ into `scripts/ops/` (GHA drivers) vs `scripts/research/` — or at least name-gate: gha_*.py = production. |
| SA-12 | P3 | `scripts/board_dump.py:380` (`Optional[dict]` w/o import — saved only by `from __future__ import annotations` at line 33); print-based logging; error taxonomy | **Hygiene.** `Optional` referenced in an annotation but never imported (latent NameError if the future-import is ever dropped). Logging is print()-only — right call for GHA stdout, but there are no levels and no single "where do I add structured logging" answer. Error taxonomy is 3-paradigm (status enums in signals / error-record+attempts in details / file-level list.status) — each locally well-chosen and documented; fine at this scale, worth one "conventions" doc paragraph as it grows. | Add the typing import; leave print (GHA doctrine); write the conventions paragraph as part of the SA-9 doc pass. |

---

## TARGET ARCHITECTURE SKETCH — dump/watch/corroborate estate

Where the shared primitives should live (package = fetch/parse only;
scripts = state + orchestration — the repo's existing doctrine, finally
enforced by construction rather than by discipline):

```
ingest/jobsearch/                    ← package: fetch/parse ONLY, no state files
  sources/workday.py
    parse_board, _page, _facet_id, detail_payload          (exists today)
    iter_board_postings(board, facets, cfg, on_page=None)
        → (rows, complete)                                ★ NEW: THE listing primitive
    dump_board = thin wrapper over iter_board_postings     (tests stay green)
  sources/linkedin_guest.py
    iter_search_cards(company, location, cfg, start=0)
        → (cards, next_offset, exhausted)                  ★ NEW: THE guest-index primitive
    fetch()            = search view over iter_search_cards (Job, closed-skip)
    parse_search_results  (public rename of _parse_search_results)
  corroborate.py
    LinkedInSignalProvider.index_cards = company-filter over iter_search_cards
    PROVIDERS registry + provider cfg (location, variants)  (SA-8)
    join_by_req_id / join_by_title                          (already provider-agnostic — keep)
  transport.py
    documented policy OR fetch_chain(); supabase wired-or-deleted (SA-5)

scripts/                             ← state + orchestration; load_config() ALWAYS (SA-6)
  board_dump.py        phases list→details→corroborate→finish (imports iter_board_postings;
                       still owns JSONL checkpointing, CSV contract, .list.status)
  workday_dump.py      DELETED, or 20-line wrapper → board_dump (SA-2)
  gha_board_watch.py   current_postings = iter_board_postings (in-memory);
                       its real job = diff / bounded enrich / state / alert
  gha_drain.py, gha_name_backfill.py, [future] gha_workday_drain.py
                       one import style, one HTTP seam (SA-10)

.github/workflows/
  board-watch.yml      matrix fan-out when watches > 2 (20-min job fits ~2-3)
  actions/checkpoint-state/  ← composite action, deduplicating the 3× bash recipe

ingest/data/
  workday/<label>.*    dump artifacts — latest-only or release-tagged (SA-3a)
  board_watch/         config.json + <label>.alerts.log   (small, human)
  board_watch.db       ← graduation target for state+newposts (SA-3b), same commit recipe
```

Two seams deliberately NOT built yet, named so they aren't confused with the
above: a **BoardProvider abstraction** (board_dump's list phase is workday-
only; details/corroborate/finish already operate purely on JSONL — the seam
is exactly one function, `iter_board_postings`, away) and a **multi-provider
signal join** (CSV carries one signal set; adding glassdoor means a provider
column, not a redesign).

## GROWTH-PATH READINESS

| Direction | Ready? | Blocker |
|-----------|--------|---------|
| More companies in board_watch config (one JSON line each) | **Partly** | Config-as-data works (verified: one entry, `--label` selection, seed-from). Four blockers: (1) GHA budget — each watch ≈ 8-10 min inside one 20-min job; >2-3 watches breach → needs matrix fan-out; (2) corroborate hardcodes US location (SA-8); (3) JSONL git growth ×N (SA-3); (4) 5 files per label × N companies flat in board_watch/ (fine ≤10, messy after). |
| Workday tenant drain (S5-2, 7,617 triples seeded) | **Mostly ready** | Seed committed (ats_seed/workday_companies.json: 7,617), CXS facts verified, detect_platform already recognizes workday links. Missing: the package-side listing primitive (SA-1) — a drain is precisely `iter_board_postings` + the existing drain pattern; and the 4th copy of the checkpoint recipe (SA-10) will land unless the composite action exists. |
| Corroboration providers beyond LinkedIn (glassdoor …) | **Ready at the seam, blocked at the edges** | PROVIDERS registry + provider protocol (index_cards/fetch_signals/status contract) is genuinely well-shaped; the join layer is provider-agnostic. Edge blockers: `_company_variants` NVIDIA-specific (SA-8); corroborate has no transport resilience while glassdoor NEEDS zenrows (credits — needs the SA-5 cost-guard decision); CSV single-signal columns need one schema bump. |
| 25-source adapter estate growth | **Ready** | Uniform fetch signature + SourceResult isolation; only wart is the never-wired date_filter/job_type contract (SA-7) — resolve before source #26 copies the ambiguity. |

**The single most valuable structural improvement:** land
`workday.iter_board_postings()` and make all three scripts (and `dump_board`)
consume it. It kills the 4-way pagination drift that already produced one P1
bug, it is the direct prerequisite for both the tenant drain and
watch-at-scale, and it converts the package's dead 5th copy into the wrapper
it was meant to be — one ~80-line refactor that every stated growth
direction benefits from.
