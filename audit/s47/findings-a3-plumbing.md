# S47-A3 — Cross-cutting state-plumbing + fleet audit (findings)

Audit agent: S47-A3 · 2026-10-24 · archive `/home/z/jsr/repo` + org runtime `/home/z/org/repo`
(read-only). Engine code NOT modified, nothing committed/pushed. All claims verified with
file:line or live recomputation. Severity: P0 data-loss/corruption · P1 lane/coverage-killing ·
P2 efficiency/measurement · P3 polish. Companion: `audit/s47/findings-a1-dmm.md` (A-wave refs).

---

## §0 Verified fleet + mirror state

**Mirror.** `scripts/build_public_mirror.sh` is byte-identical in both repos (`diff` clean).
The org repo's last mirror sync is commit `9672386` "mirror sync from private archive @
**228c357e**" (2026-10-22 00:49Z); the archive HEAD is `7578da98` (S46 firecrawl key FLEET,
2026-10-23 03:08Z) — **the S46 fleet commit has NOT been mirrored to the org yet**.

**Fleet wiring.** Archive `ingest/jobsearch/sources/site_boards.py:9700-9731` =
`_firecrawl_keys()` (env `FIRECRAWL_KEYS` → env `FIRECRAWL_API_KEY` → `ingest/.env` lines,
deduped, order-preserving); rotation in `_fetch_text_laddered` :9767-9790 (every key gets a
chance on 401/402/429); back-compat `_firecrawl_key()` :9734-9740 = fleet[0]. Archive
`ingest/.env:112` carries `FIRECRAWL_KEYS` = **4 keys** (counted live, values redacted);
`.env:100` `FIRECRAWL_API_KEY` shares fleet[0]'s prefix. **Org runtime**
`ingest/jobsearch/sources/site_boards.py:9700-9720` still has the OLD single-key
`_firecrawl_key()` — no `FIRECRAWL_KEYS` reader exists org-side. Org `ingest/.env` is
correctly uncommitted (org `.gitignore:35`; materialized at runtime from the `INGEST_ENV`
secret — e.g. board-watch.yml:106-110, cf-board-watch.yml:47-50). The org vault `INGEST_ENV`
carrying `FIRECRAWL_KEYS` (per brief, updated 2026-10-24) is therefore **inert org-side**
until the next mirror run ships `7578da98`.

**Empirical confirmation the single key is dead in the sweep path** (org, live
`scripts/drift_alert.py --dry-run`, read-only): `roles:pm: engine usajobs dead in 5
consecutive sweeps`; `roles:dmm: careerjet/usajobs/builtin/gj_role dead in 2 consecutive
sweeps` — the pm ledger (board_watch/roles:pm.runs.jsonl tails 10-22 + 10-23) shows
`sources_dead: ["usajobs"]` on complete verdicts; role_sweep.py reads
`_env("FIRECRAWL_API_KEY")` at :572 (gj), :906 (usajobs relay), :1294 (builtin) — single key,
no rotation (org copy verified).

**Back-sync handlers enumerated** (mirror script, archive=org): board_watch state :47
(no `--delete`, `config.json` excluded); h1b_lca extracts :59-63; board CSVs + linked views
:74-107 (config-membership pruned); export manifests :114-135; roles quartet per-family
newest-wins :140-178 (S41-R1 F15 per-family gates — logic verified sound: `d_ran >= s_ran`
back-syncs, else archive flows forward); adhoc dir :188-194; jd_cache **unconditional
union-merge** :201-240 (both-sided writer, newest `fetched_at` wins, no envelope gate —
correct); industry dir-wide :246-252; jd_refetch state/report glob twins :260-272; ui dir
:273-310 (roles-pm/dmm newest-wins :284-304 + `rsync -a --delete` org→archive with
roles-* excludes :305-306); workflows rescue-if-missing :317-329; watchdog ledger :336-342;
ats_seed probe verdict-merge :349-387. Forward rsync `-a --delete` archive→org at :393-411
(ats-drain.yml + ats-backfill.yml workflows excluded :404-405).

**Gitignore.** Archive `.gitignore:5-15` (`ingest/data/*` + 11 `!` exceptions incl.
`!ats_directory.db`, `!roles/`, `!industry/`, `!adhoc/`, `!ui/`, `!board_watch/`, `!workday/`,
`!ats_seed/`) covers every lane-committed artifact class; org `.gitignore` = archive + the 9
mirror-appended guard lines (`ingest/.env`, `research_data/`, `audit/`, `*.har`, … at
:33-41). `*.tmp` ignored (:17) — covers jd_cache's `.jsonl.tmp` atomic-write scratch.

---

## §1 Findings table

| ID | Sev | Where (file:line) | Finding | Fix |
|---|---|---|---|---|
| F1 | **P0** | org site_boards.py:9700-9720 vs jsr :9700-9740; org commit 9672386 (@228c357e, 2026-10-22) vs archive HEAD 7578da98 (S46, 2026-10-23) | **The firecrawl FLEET is not on the org runtime.** The org vault's `FIRECRAWL_KEYS` (INGEST_ENV updated today) cannot be read by org code — org `site_boards.py` has only the old single-key `_firecrawl_key()`. Every firecrawl-consuming lane (incl. the 4 that DO materialize INGEST_ENV) runs one key org-side; the Oct-24 re-arm delivers nothing until the mirror ships. Empirically: usajobs relay dead 5 consecutive pm sweeps (drift dry-run). | Run `scripts/build_public_mirror.sh` (ships 7578da98), then re-verify a gj/cf leg rotates keys. |
| F2 | **P1** | role-sweep-pm.yml:69, role-sweep-dmm.yml:60, industry-sweep.yml:71 (all org+jsr identical) | **All three stress lanes are vault-blind**: they wire only `secrets.FIRECRAWL_API_KEY`, never materialize `INGEST_ENV`→`ingest/.env` (0 grep hits). Even after F1 ships, pm/dmm/industry burn gj (7-21 cr), builtin (~12 cr), usajobs-relay (~12 cr) on ONE key — the A1 finding, extended: it is 3 lanes, not just dmm. industry_sweep.py:363-367 registers gj+builtin ("firecrawl-dependent (credits exhausted until the Oct-24 renewal)"). | Copy the cf-board-watch.yml:47-50 4-line step into all three lanes; port `_firecrawl_keys` into role_sweep/jd_refetch (A1's B8). |
| F3 | **P1** | ats-drain.yml:131 (writes `ingest/data/ats_directory.db` + `ats_directory_snapshot.json`); build_public_mirror.sh — no handler exists; forward rsync :393-411 has no exclusion for either file | **6th S35-class recurrence, latent**: the ats-drain lane's DB + snapshot are org-written with NO back-sync handler. Both files exist archive-side (stale at jsr commit 2e677df8), so the next post-drain mirror run's forward `--delete` rsync will clobber the org's newer DB (weekly drain + self-retrigger chain, next leg Wed 10-28) — drain progress reverts, legs redo work (ping-pong). org history shows no ats-drain checkpoint since the 10-21 org reset, so it has not fired yet. | Add a back-sync handler (db is a 2-sided writer like jd_cache — union is not trivial for SQLite: newest-mtime or `git log`-based copy-back) before 10-28. |
| F4 | **P2** | industry_sweep.py (0 grep hits for `runs.jsonl`/`jd_cache`/`drift`); drift_alert.py:339 (globs only `roles:*.runs.jsonl`), :405-409 (labels from board config.json) | **Industry sweeps have zero drift coverage AND zero jd-cache enrichment.** No ledger is written, no baseline entry exists (industry labels aren't config.json watches), so an envelope regression (e.g. a budget-guard zero-yield) is silent. And industry rows never consult jd_cache.jsonl — same-class rows that refetch grades for pm/dmm stay thin forever in the industry corpus. | Emit `industry:<slug>.runs.jsonl` + extend `detect_sweep` glob to `*:*runs.jsonl`; add the `_load_jd_cache` consult hook to industry_sweep's row loop. |
| F5 | **P2** | jd_refetch.py:322-323, 347-348 (comments promise "the firecrawl relay (post-Oct-24) overrides via newer fetched_at") vs :324-327 (`_resolved`), :301 (`choices=["direct","hk_only"]`) | **The promised firecrawl-relay refetch transport does not exist.** `_resolved()` filters ok/q:/http-error:4xx rows BEFORE any fetch — no transport-aware bypass, so a relay leg would still skip the 1,615 terminal-4xx cache rows (jooble 850 + adzuna 833 counted live). HANDOFF item (c)'s "PM careerjet-relay refetch leg" and A1's B1/B7 remain unimplemented (A14-adjacent: the "auto-reopens when a transport clears" doctrine is comment, not mechanism). | Implement `--transport fc_relay` with a 4xx-terminal bypass keyed on transport; wire FIRECRAWL_KEYS (F2). |
| F6 | **P2** | role-sweep-pm.yml:37+51 (Wed 12:00Z full, timeout 90m) vs role-sweep-dmm.yml:29 (Wed 13:00Z); both checkpoint `ingest/data/board_watch/drift_baseline.json` + `roles:*runs.jsonl` (pm:108,133; dmm:88,109) with whole-file last-writer-wins copies | **Wednesday overlap race on the shared drift baseline.** A Wed-full PM sweep running past 13:00Z (li ladder worst ~66min; A9) overlaps the DMM lane; each lane's rescue→reset→copy-back checkpoint can overwrite the other's `drift_baseline.json` appends (the one shared mutable both lanes rewrite whole-file). Low probability, same class as the F6/S32 races the per-lane checkpoint already fixed for per-label state. | Merge-on-checkpoint (append-only rescue of baseline + ledger lines) or stagger dmm to 14:00Z. |
| F7 | **P2** | dmm bundle/envelope both repos: ran 2026-10-21T23:47Z, 3,416 rows (narrow archive-local run, A2); ledger tail 17:54 = 3,823; drift_baseline `roles:dmm` series len 1 = 4,222 | **A2 unfixed: monitoring still misdescribes the shipped dmm artifact** (4,222/3,823 vs shipped 3,416); the baseline fold recorded only the first dmm run and no run since 10-21 13:20 has appended it. pm side is consistent (baseline 10-23 = 6,492 = envelope = bundle = ledger). | A1's A2 fix set (run_origin stamp; drift cross-check bundle vs ledger tail); regenerate dmm from a lane run once F1/F2 restore gj/builtin. |
| F8 | **P2** | role-sweep-dmm.yml:28-29 — only `cron: "0 13 * * 3"` | **A4 CONFIRMED unfixed: no monthly `--full` cron for dmm** (PM has `0 12 1 * *` at role-sweep-pm.yml:38; dmm's `--full` exists only via dispatch input :66). Both dmm envelopes recorded n_queries 10 — DMM_QUERY_TAIL has never run. | Add `- cron: "0 13 1 * 3"` (or PM's 1st-of-month slot). |
| F9 | **P3** | build_public_mirror.sh:231-233 (`open(src,"w")` rewrite of archive jd_cache) vs jd_refetch.py:281-291 (temp+`os.replace`) | **Mirror's union-merge rewrites the archive cache non-atomically** — a concurrently-consulting local sweep can read a torn file (the F15 class the lane already fixed for its own writes). | temp+`os.replace` in the handler's `PYJD` block. |
| F10 | **P3** | jsr ats-drain.yml (pre-migration version) vs org ats-drain.yml (S37-W3); mirror :317-329 rescues only MISSING workflows, :404 excludes it from forward sync | **Archive holds a stale ats-drain.yml** — org is canonical for this lane but a rebuild-from-archive would regress it to the dead jsr-side version (residence-rule exception, undocumented for the changed-file case). | Back-port the S37-W3 yml to the archive (it is excluded from the forward rsync, so no surprise-chain risk). |
| F11 | **P3** | org repo root: `archive/track1-experiments/`, `personal_52_gpts_2025.json`; mirror excludes :393-411 cover neither | **Stale org-side mirror remnants**: files that exist org-side but not archive-side (and are not excluded) will be silently deleted by the next forward `--delete`; until then they are stale public content that was never intentionally published. | Accept the deletion (next mirror run), or add exclusions if any of it must persist. |
| F12 | **P3** | board-probe.yml:47-49 (`tee probe_result.json`), .gitignore (no entry); ci.yml:8-14 (PR/dispatch only, no push trigger) vs test_s42_industry.py:279-305 (the `bash -n` pin, identical both repos) | Cosmetic: `probe_result.json` is untracked+unignored runner scratch; and the fi-typo `bash -n` pin never gates org pushes automatically (mirror pushes to main; CI only runs on PR/dispatch) — it protects only whoever runs pytest locally. | Add `probe_result.json` to .gitignore; consider a post-mirror CI dispatch. |
| F13 | ✓ | jd-refetch.yml:84 + jd_refetch.py:397-402 | **Non-finding, verified sound**: per-family retrigger keys `JD_REFETCH_PM/DMM` written via `$GITHUB_ENV`, lane's `if:` ORs both — the F1 stall class is fixed; pm cannot stall behind dmm (verified live: pm remaining=0 while dmm=907 and the chain kept running). | — |

Also verified sound (no finding): per-family newest-wins envelope gates (:147-174) and ui
roles-* gates (:284-304) — logic checked both directions incl. missing-file cases; jd_cache
union-merge unconditional and both-sided (:201-240); lane-side cache writes atomic
(jd_refetch.py:281-291); consult hook strictly-longer + status-ok + overlap-gated
(role_sweep.py:1770-1777, `_jd_overlap_ok` :94-107) with `descriptionSource` exported
(:2251); THICK_DESC_FLOOR=1000 bar (jd_refetch.py:123, :215); 4xx-terminal semantics as
designed (:324-327); 6/day cap counts whole runs (both families per run — jd-refetch.yml:88-96,
6 checkpoints 10-23 = cap hit exactly).

---

## §2 Lane-by-lane fleet-visibility matrix (22 org lanes)

| Lane (org .github/workflows/) | Firecrawl use | INGEST_ENV→.env | Fix needed |
|---|---|---|---|
| board-watch.yml | No — `WATCH_SKIP_TAGS: weekly,li,…,gj*` :134 skips all fc classes | ✓ :106-110 | — |
| cf-board-watch.yml | **Yes** (CF ladder, site_boards `_fetch_text_laddered`) | ✓ :47-50 | none after F1 ships |
| li-board-watch.yml | No (guest endpoints, Azure-clean) | ✓ :52-55 | — |
| gj-board-watch.yml | **Yes** (1 credit/company-run) | ✓ :50-53 | none after F1 |
| gj-quarterly-watch.yml | **Yes** (1 cr/company/quarter) | ✓ :37-39 | none after F1 |
| gj-dormant-watch.yml | **Yes** (gj dormant probes) | ✓ :37-40 | none after F1 |
| li-dormant-watch.yml | No | ✓ :40-43 | — |
| h1b-extract.yml | No (DOL download) | ✓ :51-54 | — |
| role-sweep-pm.yml | **Yes** (gj 7-21 + builtin ~12 + usajobs relay) | **✗** :69 secrets-only | **F2 — fleet-blind** |
| role-sweep-dmm.yml | **Yes** (same engine) | **✗** :60 | **F2 — fleet-blind** |
| industry-sweep.yml | **Yes** (gj+builtin registered :363-367; ziprecruiter/glassdoor future) | **✗** :71 | **F2 — fleet-blind** |
| jd-refetch.yml | No today (`--transport direct` :67,77) — but the S43 relay legs (F5) will need the fleet | ✗ (not needed yet) | wire env when F5 lands |
| csv-export.yml | No (all-local) | ✗ (not needed) | — |
| ats-drain.yml | No (public ATS APIs, credential-free) | ✗ (not needed) | — |
| refresh-watchdog.yml | No | ✗ (not needed) | — |
| weekly-board-watch.yml | No ("standard transport, zero credits" :17-19) | ✗ (not needed) | — |
| ra-board-watch.yml | No (free APIs) | ✗ (not needed) | — |
| adhoc-company-test.yml | No (aggregators + Phenom) | ✗ (degraded alerts acceptable) | — |
| board-probe.yml | No (requests) | ✗ | — |
| sector-probe.yml | No (US-egress probes) | ✗ | — |
| url-egress-probe.yml | No | ✗ | — |
| ci.yml | No (pytest gate) | ✗ | F12 (trigger note) |

Net: 7 firecrawl-consuming lanes; 4 fleet-capable at the vault level, **3 fleet-blind**
(pm/dmm/industry sweeps) — and **0 can actually use the fleet today** because org code
pre-dates S46 (F1). Lanes missing from the INGEST_ENV grep that genuinely don't need it were
verified by their documented transport (cited per row).

## §3 S35-class path coverage (org-written path | yml FILES | gitignore | mirror handler | verdict)

| Org-written path | yml checkpoint `git add` | .gitignore exception | Mirror back-sync handler | Verdict |
|---|---|---|---|---|
| `ingest/data/board_watch/**` (9 watch lanes + drift ledgers `roles:pm/dmm.runs.jsonl`, `drift_baseline.json`) | each lane `git add ingest/data/board_watch` (board-watch:173, cf:90, li:95, gj:92, gjq:76, lidor:83, gjd:76, ra:74, weekly:106; csv-export:107-108) | `!ingest/data/board_watch/` jsr .gitignore:10 | :47 (no `--delete`, config.json excluded) | ✓ |
| `workday/*.h1b_lca.jsonl` (130 files) | h1b-extract:98 | `!workday/` :9 | :59-63 | ✓ |
| `workday/*_us_fulltime.csv` + linked `.h1b_lca.csv` (177) | csv-export:77,103 | :9 | :74-107 (membership-pruned) | ✓ |
| `workday/*.export.json` (177) | csv-export:78,94 | :9 | :114-135 (membership-pruned) | ✓ |
| `roles/{pm,dmm}_{inventory,dropped,envelope,coverage}` | role-sweep-pm:133 / dmm:109 | `!roles/` :13 | :140-178 per-family newest-wins | ✓ |
| `roles/jd_cache.jsonl` | jd-refetch:109,124 | :13 | :201-240 unconditional union-merge | ✓ |
| `roles/jd_refetch[_dmm]_{state.json,report.md}` | jd-refetch:109,124 | :13 | :260-272 glob twins | ✓ |
| `ui/roles-pm.json`, `ui/roles-dmm.json` | role-sweep lanes | `!ui/` :12 | :284-304 newest-wins + :305 rsync excludes | ✓ |
| `ui/{index,jobs}.json`, `ui/desc/` (bundle) | csv-export:103 | :12 | :273-310 | ✓ |
| `industry/<slug>.json` + `.report.md` | industry-sweep:103-104 | `!industry/` :15 | :246-252 dir-wide | ✓ |
| `adhoc/<company>.json` + `.report.md` | adhoc:85 | `!adhoc/` :14 | :188-194 | ✓ |
| `ats_seed/<census>/probe/*.json` | sector-probe:144 | `!ats_seed/` :8 | :349-387 (verdict-merge) | ✓ |
| `logs/refresh_watchdog.jsonl` | refresh-watchdog:123 | tracked (no ignore needed) | :336-342 | ✓ |
| **`ingest/data/ats_directory.db` + `ats_directory_snapshot.json`** | ats-drain:131 | `!` :6-7 | **NONE** | **✗ F3 (P1 latent — 6th S35-class)** |
| `.github/workflows/*.yml` (org-side lane edits) | — | — | :317-329 rescue-if-missing only | partial — F10 |

## §4 Refetch/cache cross-family state (live, org 2026-10-24)

- Cache `jd_cache.jsonl`: **2,739 entries / 908 ok / 1,744 http-error / 87 q-rejected** (counted).
- pm leg: last 2026-10-23T19:09:48Z, fetched 110, **remaining 0**, targets_seen 1,146 (the
  brief's "16/1,028" was pre-drain; pm hit 0 on run 6 of 10-23). dmm leg: last
  2026-10-23T19:14:08Z, fetched 150, **remaining 907 of 1,810** — matches the brief.
- Cap semantics: shared 6 runs/day per WORKFLOW (each run = both family legs,
  jd-refetch.yml:88-96) → effective 900 rows/family/day; 6 checkpoints landed 10-23 (cap hit
  exactly, chain stopped as designed). Retrigger predicate per-family OR (yml :84; env keys
  jd_refetch.py:397-402) — **no pm stall possible** (F13).
- Consult hook: strictly-longer (`desc_len > len(row.desc)`, role_sweep.py:1772) ∧ status ok
  (:1771) ∧ token-overlap (:1773, def :94-107); stamps `description_source="jd_cache"` :1776,
  exported as `descriptionSource` :2251. **Industry sweeps consult nothing** (F4).
- Write atomicity: lane-side temp+`os.replace` (jd_refetch.py:281-291) ✓; mirror-side
  archive rewrite non-atomic (F9).
- THICK_DESC_FLOOR=1000 (:123) applies to bar=None sources via :215; explicit bars stay
  (indeed 200, findwork/gj 300 :130-132).
- 4xx-terminal: `_resolved` :324-327 — terminal rows never retried under ANY transport
  today (F5: the "firecrawl overrides via newer fetched_at" comment has no code path).

## §5 HANDOFF pending-live-items verification (HANDOFF.md:26-42)

| Item | Verdict |
|---|---|
| (a) industry-us corpus back-sync + refetch chain | **PARTIAL**: first back-sync landed (jsr 198a7f4d; archive us.json ran 2026-10-22T00:37Z, kept 11,902) BUT the 10-23 matrix run is org-only (org ran_at 18:21Z, us kept **14,877**, ba 1,057 vs archive 771; md5s differ) — **one mirror run still needed**. Refetch chain: verified stopped at exactly 6 runs on 10-23, last checkpoint 19:14:11Z landed. |
| (b) two-family jd-refetch retrigger | **VERIFIED**: per-family env keys + OR predicate wired; twins committed; pm remaining=0 / dmm 907 — no stall (F13). |
| (c) firecrawl re-arm Oct 24 | **BLOCKED IN PRACTICE**: vault keys present (per brief) but org code pre-S46 (F1, P0) and the three stress lanes never read the vault anyway (F2, P1). usajobs relay dead 5 consecutive pm sweeps (drift dry-run) — gj/builtin/usajobs cannot re-open until F1+F2 ship; the "PM careerjet-relay refetch leg" has no transport implementation (F5). |
| (d) amcrest 403 ×2 | **VERIFIED**: alerts.log 10-13 + 10-20 403s (`amcrest_us_fulltime.alerts.log`), runs ledger 1 failed line (10-20) — drift board-fail-streak fires at ≥2 ledger lines; next weekly run Tue 10-27 = the escalation probe. |
| (e) parallel-session pushes | Stood down in this audit: jsr worktree carries only egg-info noise + this audit's files; `git pull --rebase` discipline unchanged. |
| (f) GitLab storage FULL | **UNVERIFIABLE** from this sandbox (no push attempts permitted); remains owner-action. |

---

*— S47-A3 audit sub-agent. Method: full mirror-script + 22-lane read, live recomputation of
cache/state/envelopes/ledgers (python, read-only), `drift_alert.py --dry-run`, git history of
both repos, md5 parity checks. Nothing committed, nothing pushed.*
