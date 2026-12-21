# S47-W2c — Wave 2, facet C: state plumbing, lanes, budgets, mirrors

Audit sub-agent: S47-W2c · 2026-10-26 · archive `/home/z/jsr/repo` (read-only) +
fresh read-only clones of `job-sourcing/pipeline` (org) and `job-sourcing/vault`
under `/tmp/w2c` (PAT from the mirror clone's remote, never echoed). No
full-suite runs, no sweeps, no commits, no pushes. Every claim verified with
file:line, live recomputation, or a fresh org/vault clone. Severity: P0
data-loss/inert-runtime · P1 lane/coverage-killing · P2 efficiency/measurement
· P3 polish. Inputs: worklog S47 entries, findings-a3-plumbing.md (round-1 —
re-verified), DESIGN-S47 §5/§7/§8 + v2 amendments.

---

## §0 Verified state (2026-10-26)

**The mirror gap (the headline).** Org `origin/main` HEAD = `5aec494`
"mirror sync from private archive @ **6636a702**" (2026-10-26 02:04:08Z);
archive HEAD = `26a81a33` (04:59Z) — **the org is 13 archive-commits behind**
(05c2c184…26a81a33, 02:16→04:59). Concretely the org tree does NOT carry:
the gen lane yml, the F6 `--query-window` CLI (+ the F6 checkout-loss
re-apply 34bc2b68), the dmm weekly-windowed restructure, the jd-refetch F16
Saturday fc_relay slot + `transport` dispatch input, the S47-B industry
engine (7 fixes), the zip/glassdoor t3 registration (05c2c184/8a1f5219),
`roles-gen.json` (org `ingest/data/ui/` has only index/jobs/roles-pm/roles-dmm),
the craigslist corpus, the census artifacts, and the +1,489 jd_cache entries
from today's fc_relay legs. The org DOES carry (verified in the clone): the
S46 fleet loader (`site_boards.py:9700`), `jd_refetch.py` fc_relay + the
S47-R1 F2 superset fix, the gen/dmm quartets + ui bundles as of 10-25, and
INGEST_ENV materialization in pm/dmm/industry/jd-refetch (**A3's F1 P0 and F2
P1 are FIXED org-side** — the 02:04 mirror run shipped them).

**Vault ↔ archive fleet.** `job-sourcing/vault` `ingest.env` (108 lines,
commit 8960506) carries `FIRECRAWL_KEYS` = **4 keys** — prefixes identical to
the archive's `ingest/.env` fleet (fc-0d079e/fc-c30f85/fc-004004/fc-26539c;
`FIRECRAWL_API_KEY` = fleet[0] on both sides). MATCH. Live `_fleet_credits()`
recomputed: **4,234 credits, status ok** (was 5,117 on 10-24 → 883 burned in
the 2-day §7 local wave; the brief's 4,364 predates today's legs).

**jd_cache / jd_refetch state.** Cache = **4,228 entries / 1,474 ok / 2,377
http-error:403 / 112 q:too_short** (sources: adzuna 2,965, jooble 954, dice
181, talent 59, careerjet 36); 1,356 rows fetched since 10-24 (the fc_relay
legs). pm state: remaining **0** (direct), targets_seen 1,119. dmm state:
transport **fc_relay**, remaining **1,088** (last leg 2026-10-26T04:57Z,
fetched 53), targets_seen 1,842. Live replay of `_select_targets` (cache
-adjusted): **pm fc_relay backlog 1,385 · dmm 1,170 ≈ 2,555 rows** (jooble
700, adzuna 1,337, careerjet 452, …).

**Lane hygiene.** All **24** archive workflow ymls parse (yaml.safe_load,
jobs present); **111** `run:` blocks pass `bash -n` (0 failures). SLOT→tier
(gen) and SLOT→transport (jd-refetch) mappings traced edge-by-edge — see §4.

**Round-1 (A3) fix verification.** F1 ✓ FIXED (fleet org-side). F2 ✓ FIXED
(INGEST_ENV in all 4 org lanes + the new gen lane). F3 ✓ FIXED (the
ats_directory back-sync handler exists, mirror :281-292; no drain has fired
since — next Wed 10-28). F4 ✗ still open (industry has NO drift ledger;
industry consult half ✓ FIXED by S47-B Fix 5). F5 ✓ FIXED (fc_relay transport
shipped + drained ~205 rows today). F6 ✗→superseded (Wed overlap persists;
pm now sweeps DAILY 12:00Z so the drift_baseline.json whole-file copy race
window is daily, vs dmm Wed 13:00Z and gen Tue/Thu 13:00Z). F7 ✗ UNFIXED
(dmm ledger tail still 10-21/3,823, baseline len=1/4,222 vs bundle 3,802).
F8 ✓ FIXED (weekly windowed; monthly cron dead — but only archive-side, see
W2c-1). F9 ✗ open (mirror PYJD still `open(src,"w")` non-atomic, :231).
F10 ✗ open (archive ats-drain.yml still the stale pre-migration version).
F11 ✗ open (org still carries archive/track1-experiments/,
personal_52_gpts_2025.json, stealth_06_crawlee.json — wiped at the next
forward --delete, accepted). F12 ✗ half-open (`probe_result.json` still
unignored).

---

## §1 Findings

| ID | Sev | Where | Finding | Fix |
|---|---|---|---|---|
| W2c-1 | **P0** | org HEAD 5aec494 (@6636a702, 10-26 02:04Z) vs archive HEAD 26a81a33 (04:59Z) | **The org runtime is 13 commits behind — the whole S47 lane set is org-invisible.** No `role-sweep-gen.yml` org-side (the Tue 10-27 13:00Z first slot silently will not fire); the org dmm lane is still the pre-F6 monthly-blind `--full` version (fires 11-01 with timeout 60 vs the R1-F6 arithmetic that killed it); org jd-refetch.yml has no Saturday fc_relay slot, no `transport` input (`--transport direct` hardcoded :83/:93); org industry_sweep.py is pre-S47-B; zip/glassdoor are dead code after the `__main__` guard org-side. Every S47 scheduled behavior is gated on ONE mirror run. | Run `scripts/build_public_mirror.sh` before Tue 10-27 13:00Z (and re-run after the remaining §7 legs — the archive will keep moving). |
| W2c-2 | **P1** | build_public_mirror.sh:154 `for prefix in ("pm", "dmm")` | **The 8th S35-class latent recurrence: the roles-QUARTET handler's prefix tuple predates the gen family.** The ui-roles handler was made registry-driven in the 7th-incident fix, but PYROLE (per-family newest-wins gates for `{prefix}_{inventory,dropped,envelope,coverage}`) still hardcodes pm/dmm. The gen quartet is committed on BOTH sides (archive 10-26 04:31 > org 10-24 13:10 today — harmless now), but after the first Tuesday gen lane run the org quartet becomes newer and the NEXT mirror's forward rsync --delete clobbers it with the archive's stale local-run copy (the S40/S41-R1 F15 class, no deletion but regression). The registry even carries `quartet_prefix` for all three families. | Derive the prefix tuple from `FAMILIES` (same pattern as the ui fix; the `quartet_prefix` field already exists); add a TestMirrorS35Handlers pin. |
| W2c-3 | **P1** | role-sweep-gen.yml:5-9 (comment "Tue t3+t2 ≈ 183 req") vs the measured cap-bind (63b6bcc0: "US-wide queries cap-bind at 10pg = 300 req/full-t3 > the 250/day key limit") | **The gen Tuesday slot's adzuna arithmetic is dishonest vs the measured reality.** Tuesday = t3 `--full --query-window auto/2` (core-30 + 13 tail = 43 queries; t3 = US-wide, NO category for gen) → 43 × 10pg = **430 req**; + t2 California core-30 (California queries also cap-bind — 5,103 rows measured for one query) ≈ **300**; + pm daily lite ~35. **Tuesday ≈ 730-765 req ≈ 3× the shared 250/day key.** Fail-soft truncation mid-t3 (adzuna dies ~60% through the leg), the t2 leg's adzuna dead. Friday is also at the cap (industry 216 + pm lite 35 ≈ 251). Wed (~170) and Thu t1a (~180-215, the 4-metro × admin-jobs 5.1× cut holds pages down) have headroom. The B4 §3.9 numbers (183) assumed non-cap-bind averages; the local wave already re-sequenced into core windows for exactly this reason — the lane did not. | Either window the t3 core for the lane too (`--query-window auto/3` without `--full` = 10 core/wk, like the §7.1 local chunks), or add an adzuna request budget guard to `fetch_adzuna`, or lower `max_page` for scheduled t3 runs — and fix the comment to the measured arithmetic. |
| W2c-4 | **P1** | jd-refetch.yml:49 (Sat "20 12 * * 6", 1 run × 2 legs × 480s) vs live backlog 2,555 | **The Saturday fc_relay drain is under-scheduled ~2-4× vs the design.** Live cache-adjusted backlog: pm 1,385 + dmm 1,170 = 2,555 rows; the slot delivers ~65 rows/leg × 2 legs = **~130/wk → ~20 weeks** (the v2 amendment assumed "≤300 credits/week"; even that = 8.5 wks). The Saturday-only classes (jooble-403 700 + careerjet-hk 452 ≈ 1,152 rows) alone = ~9 weeks. The lane uses 16 of its 30 timeout minutes (2 × 480s + install + checkpoint ≈ 20); `--max-rows 150` never binds — the 480s budget does. | Raise `--budget-seconds` to ~800-900/leg (fits the 30-min timeout), and/or add a second fc_relay dispatch Saturday; alternatively keep the local-wave legs running weekly until the backlog < 500. |
| W2c-5 | **P2** | build_public_mirror.sh:340-341 (`_uiexcl` fallback `--exclude=roles-pm.json --exclude=roles-dmm.json`), :299-302 (PYEOF `os.environ.get("MIRROR_SRC",".")`) | **The 7th-incident fix re-arms when the registry import fails.** The heredoc and `_uiexcl` read the `MIRROR_SRC` ENV var with a `"."` fallback (CWD-relative), while `SRC` defaults to `/home/z/jsr` — correct only for the runtime layout (HANDOFF §2 clones the repo TO /home/z/jsr; THIS sandbox has it at /home/z/jsr/repo and needs `MIRROR_SRC=/home/z/jsr/repo`, verified working). If the mirror is run from any CWD ≠ repo root without `MIRROR_SRC` exported, the import silently fails (`2>/dev/null \|\| true`) and the fallback tuple excludes only pm/dmm — the ui back-sync rsync --delete (org→archive) then deletes the archive's `roles-gen.json` AGAIN (the org still does not carry it). The documented invocation (HANDOFF §2: `GITHUB_PAT=$TOKEN bash scripts/build_public_mirror.sh` from the repo root, no MIRROR_SRC) is safe only by CWD coincidence. | `export MIRROR_SRC="$SRC"` right after the SRC assignment (or pass `"$SRC"` as argv like PYROLE/PYJD do); make the fallback tuple registry-derived or fail loudly. |
| W2c-6 | **P2** | roles:dmm ledger tail 10-21T17:54Z (3,823) · baseline `roles:dmm` len=1 (10-21, 4,222) · bundle 3,802 | **A3 F7 still unfixed: dmm monitoring still misdescribes the artifact** (ledger 3,823 / baseline 4,222 / bundle 3,802); neither the 10-24 B4 union run nor today's fc_relay legs appended the ledger/baseline (they append at sweep time, not refetch time). Self-heals only at the next dmm sweep (Wed 10-28, post-mirror — W2c-1 gates it). | None needed beyond W2c-1 + letting Wednesday's run fold; if you want it sooner, dispatch one dmm sweep after the mirror. |
| W2c-7 | **P2** | scripts/industry_sweep.py (0 hits for `runs.jsonl`/drift) — A3 F4 first half | **Industry sweeps still have zero drift coverage** (no `industry:<slug>.runs.jsonl`, no baseline entries; drift_alert.py:339 globs `roles:*.runs.jsonl` only). An envelope regression in the Friday lane remains silent. (The consult half of F4 IS fixed — S47-B Fix 5 wired the jd_cache consult.) | Emit `industry:<slug>.runs.jsonl` + extend the drift glob to `*:*runs.jsonl` (A3's fix, still open). |
| W2c-8 | **P2** | firecrawl budget: fleet 4,234 live (5,117 on 10-24) | **Steady-state fleet burn with the new roster ≈ 420-500 credits/wk — the brief's "~115/wk lanes" is the pre-gen/pre-zip estimate.** New line items: zip 1cr/query × gen-Tue-t3 43 + dmm-Wed 40 = 83/wk; pm DAILY usajobs relay ~12 × 7 sweeps ≈ 84/wk; pm/dmm/gen Wed-Tue gj+builtin ≈ 60-90; industry Fri gj+builtin ≈ 60-120; Saturday refetch ≈ 130. Total ≈ 420-500/wk ≈ **1,800-2,150/month vs 4,234 remaining**. If the fleet renews monthly (~5,100, the Oct-24 "renewal" language) this is ~40% — sustainable; if the credits are one-time, the fleet dies in **~8-9 weeks**. The renewal semantics are unverified. | Owner: confirm the firecrawl plan's renewal cycle. If one-time, cap zip (the newest consumer) or drop dmm-t3 zip to a biweekly window. |
| W2c-9 | **P3** | build_public_mirror.sh:231 `with open(src, "w")` | A3 F9 still open: the jd_cache union-merge rewrites the archive cache non-atomically (a concurrently-consulting sweep can read a torn file; the lane fixed its own writes with temp+os.replace). | temp + `os.replace` in the PYJD block. |
| W2c-10 | **P3** | archive .github/workflows/ats-drain.yml ≠ org's | A3 F10 still open: the archive's ats-drain.yml is the stale pre-migration version (comment block + body differ from the org's S37-W3 copy); excluded from forward sync, so a rebuild-from-archive regresses the lane. | Back-port the org yml to the archive. |
| W2c-11 | **P3** | .gitignore (no `probe_result.json` entry); board-probe.yml:47-49 | A3 F12 half-open: `probe_result.json` is still untracked+unignored runner scratch. | Add to .gitignore. |
| W2c-12 | **P3** | role-sweep-pm.yml:149 (`git add` of 7 fixed paths, no existence guard) | The pm lane's checkpoint `git add` is not existence-guarded (dmm :138, gen :135, industry :119-120 all apply the F7 guard); a legitimately-missing path exits 128 under set -e and kills the checkpoint. All 7 paths exist today, so this is latent-only. | Copy the `if [ -e "$f" ]` guard from the dmm lane. |
| W2c-13 | **P3** | HANDOFF.md (S42-1 close, 10-22) · PLAN.md ("Last updated 2026-10-15", zero S47 entries) · worklog tail | **Docs staleness.** HANDOFF's state one-liner + pending-live-items (a)-(c) are all done/stale (the industry corpus mirror run landed — us/ba md5 parity org↔archive verified; the re-arm shipped; item (d) amcrest still live); its doc map calls S42 "latest". PLAN.md has no S47 section — the S43 open list is superseded by DESIGN-S47. The worklog DOES carry S47-A1/A3/A2/R1/B/E ✓ but the §7.x local-wave execution round (craigslist T0, gen t3 windows, the fc_relay wave, the S49 seam, the F6 checkout-loss incident) exists only in commit messages, not worklog entries. Runlogs ARE tracked (audit/s47/runlogs/, 8 logs) ✓. | Rewrite HANDOFF at session close (per its own protocol); add the S47 section to PLAN.md; append a worklog entry for the §7 execution round. |
| W2c-14 | **P3** | org tree: archive/track1-experiments/, personal_52_gpts_2025.json, stealth_06_crawlee.json | A3 F11 still open (org-side stale mirror remnants) — deleted automatically at the next forward --delete; noting only so the deletion in the W2c-1 mirror run is not mistaken for data loss. | Accept (per A3). |

---

## §2 The mirror handlers vs TODAY's artifact classes (scope-1 sweep)

| Artifact class (writer) | Gitignore exception | Mirror handler | Verdict |
|---|---|---|---|
| `ui/roles-{pm,dmm,gen}.json` (lanes + local) | `!ingest/data/ui/` ✓ | registry-driven newest-wins (:299-337) + registry-driven rsync excludes (:340-343) — **verified live under `MIRROR_SRC=/home/z/jsr/repo`**: import resolves all 3 families, gen included | ✓ (W2c-5 = the import-failure fallback trap) |
| `roles/{pm,dmm,gen}_quartet` (lanes + local) | `!ingest/data/roles/` ✓ | PYROLE per-family gates :147-174 — **prefix tuple (pm,dmm) hardcoded** | **✗ gen gap — W2c-2 (P1)** |
| `roles/jd_refetch*_state/report` | ✓ | glob twins :260-272 (family-generic — covers a future `jd_refetch_gen_*`) | ✓ |
| `roles/jd_cache.jsonl` (both-sided writer) | ✓ | unconditional union-merge :201-240 | ✓ (W2c-9 atomicity) |
| `board_watch/**` incl. `roles:{pm,dmm,gen}.runs.jsonl` + `drift_baseline.json` | ✓ | dir-wide rsync -a, no --delete :47 | ✓ |
| `ingest/data/industry/*.json+.report.md` (lanes) | `!ingest/data/industry/` ✓ | dir-wide rsync -a :246-252 | ✓ |
| `ingest/data/industry/craigslist_home_services.*` (BOX-side driver, NO-YML doctrine — never a GHA lane) | ✓ (verified tracked: 8,245 unique rows) | archive-only writer → flows forward on the plain rsync; the industry handler copies org→archive so no back-sync needed | ✓ (no S35 exposure by design) |
| `audit/s47/census/*` + `audit/s47/runlogs/*` (archive-side research) | tracked (git ls-files ✓); `audit/` mirror-EXCLUDED (:436) | archive-only, never org-written | ✓ (no handler needed) |
| `ingest/data/ats_directory.db` + snapshot (ats-drain lane) | `!` :6-7 ✓ | copy-back handler :281-292 (S47-A3 6th check, pre-Wed-10-28) | ✓ |
| workflows (org-only new lanes) | — | rescue-if-missing :354-366 | ✓ |

## §3 Budget arithmetic (scope 5)

**Adzuna 250/day (shared key, all lanes + local runs).**

| Day | Lanes on the shared key | Worst-case req | Verdict |
|---|---|---|---|
| Tue | pm lite ~35 + **gen t3 (43q × 10pg cap-bind = 430)** + gen t2 (30q CA, cap-binding ≈ 300) | **~765** | **3× OVER — W2c-3** |
| Wed | pm full ~70 + dmm (40q × ~2.5pg w/ category cut ≈ 100) | ~170 | ✓ headroom |
| Thu | pm lite ~35 + gen t1a (4 metros × 30q × ~1.5pg w/ admin-jobs 5.1× cut ≈ 180) | ~215 | ✓ tight |
| Fri | pm lite ~35 + industry (45+27q × ~3pg ≈ 216) | **~251** | at the cap |
| 1st of month | pm --full (14q ≈ 70) | ~70 | ✓ |

The measured anchor: the §7.1 local w1 leg fetched 5,000 adzuna rows on 10
queries = 100% cap-bind at 10 pages; "300 req/full-t3" (core-30) is the
measured per-full-core number the gen lane comment (183) contradicts. The
pm/dmm/t1a/Friday numbers hold ONLY because their queries are narrower
(category cut / metro scope / fewer queries).

**Firecrawl fleet:** see W2c-8 (4,234 live; ~420-500/wk steady-state with the
new roster; renewal semantics unverified — owner action).

## §4 Lane-by-lane verification (scope 2) — sound unless listed in §1

- **role-sweep-gen.yml (NEW)**: YAML ✓ bash -n ✓. SLOT→tier: `SLOT` from
  `github.event.schedule`; Tue `0 13 * * 2` → t3 (`--full --query-window
  auto/2`) then t2; Thu `0 13 * * 4` → t1a; unknown slot → loud `exit 1` ✓;
  dispatch `inputs.tier` (choice, default t3+t2) overrides; dispatch on any
  day never trips the SLOT branches (empty `github.event.schedule`) ✓. The
  tier-union seed chaining: `$SEED` on every leg; the t2 leg re-reads the
  bundle the t3 leg just wrote (two python invocations, one checkpoint at the
  end — single writer) ✓; the first GHA run unions the archive's 8,992-row
  bundle the mirror ships ✓. Checkpoint paths cover the quartet + ui bundle +
  ledger + baseline, all existence-guarded ✓. INGEST_ENV materialization ✓.
  Timeout 90 holds only because the F6 li cap (25q at >30 queries) bounds the
  t3 ladder (~40 min worst) — verified at :1821-1828.
- **role-sweep-dmm.yml (restructured)**: weekly Wed `--full --query-window
  auto/4` (core-20 + 20-of-80 tail), timeout 60→90 ✓, monthly blind cron DEAD
  ✓ (archive-side; the ORG still has the old version — W2c-1). The
  `if [ "${{ github.event.schedule }}" = ... ]` guard correctly limits the
  window to the scheduled leg (a manual `--full` dispatch runs the whole tail,
  deliberate + documented) ✓.
- **jd-refetch.yml (F16)**: Saturday `20 12 * * 6` → `T="fc_relay"` override;
  dispatch `inputs.transport` (choice direct|fc_relay) — **the mapping cannot
  misfire**: scheduled non-Saturday crons get direct, dispatches get exactly
  the input (the Saturday override keys on `github.event.schedule`, empty for
  dispatch), and a failing `[ ... ]` test never trips errexit ✓. Per-family
  legs sequential in one job ✓; retrigger OR-predicate on JD_REFETCH_PM/DMM
  with the 6/day API-count cap ✓ (the Saturday run's direct-descendant chain
  counts toward the same cap — no double-drain).
- **industry-sweep.yml**: NO changes needed ✓ — artifact paths unchanged
  (`ingest/data/industry/<slug>.json` + `.report.md`), the S47-B engine's new
  fields (per_query, n_rows, jd_cache counters) ride the same files, the
  mirror handler is dir-wide, the gitignore exception holds. The ORG runs the
  pre-S47-B engine until W2c-1's mirror run (Friday 10-30 14:15Z deadline).
- **Fleet helpers (role_sweep.py:212-298)**: `_firecrawl_keys` (env →
  env → .env lines, deduped order-preserving), `_fleet_credits` (per-key
  credit-usage sum, dead keys tolerated, honest `fleet-exhausted`), `_fc_scrape`
  (rotation on 401/402/403 + payment/credit/quota API errors; non-key errors
  return to the caller's retry) — semantics verified sound. 429 is NOT a
  rotation trigger (returns `http429` to the caller's retry ladder) —
  deliberate, noted.

## §5 Docs state (scope 6)

See W2c-13. Summary: worklog current through S47-E ✓ (missing only the §7.x
execution narrative); runlogs tracked ✓; HANDOFF.md 4 days / one full
session-round stale (its own protocol says rewrite at session close); PLAN.md
11+ days stale with zero S47 content.

---

**Counts: 14 findings — 1×P0, 3×P1, 4×P2, 6×P3. Round-1 (A3) re-verification:
5 FIXED (F1/F2/F3/F5/F8), 1 half (F4), 7 still open (F6/F7/F9/F10/F11/F12 +
the F12 trigger note).**

**VERDICT: PLUMBING AMBER — the vault/fleet/SLOT-mappings/consult-hooks are
verified sound and the round-1 P0/P1s did land, but everything is gated on
ONE mirror run that has not happened (13 commits, 13 hours): the gen lane's
first Tuesday slot is tomorrow; the gen QUARTET mirror handler still
hardcodes (pm,dmm) — the 8th S35-class recurrence, one line from firing; and
the gen Tuesday adzuna arithmetic is 3-4× understated vs the measured 10pg
cap-bind.**

---

*— S47-W2c audit sub-agent. Method: fresh read-only clones of org + vault
(PAT from the mirror clone's remote, never echoed), live recomputation of
fleet credits / jd_cache / fc_relay backlogs / PYROLE gate simulation,
yaml+bash -n over all 24 lanes, md5 parity checks org↔archive. Nothing
committed, nothing pushed.*
