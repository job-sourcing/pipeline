# S47-W2a — Wave 2, facet A: the roles-family pipeline (findings)

Audit agent: S47-W2a · 2026-10-26 · repo `/home/z/jsr/repo` (READ-ONLY — code not
modified, nothing committed, no sweeps/fetches, no full suite). Every artifact
number below recomputed in python from `ingest/data/roles/{gen,dmm,pm}_*` +
`ingest/data/ui/roles-{gen,dmm,pm}.json` + git history (23fde4ae, 0b0786c9,
63b6bcc0, 34bc2b68, 05c2c184, 8a1f5219, ddc95d8b, 79fd7429). Targeted tests
only, one file at a time: `test_s47_b4_catchall.py` (154) + `test_s41_family.py`
(54) + `test_rolefamilies.py` (88) + `test_s40_role_sweep.py` (33) — **329
passed, 0 failed**.

Scope: the roles-family pipeline end-to-end (pm/dmm/gen) — the B4 port
(classify_gen, geo ladder, adzuna categories, sector tag-mode), F4 grammar
pass, F4b hygiene, F6 windowing, F17 zip/gd registration, the three lanes, the
artifacts, the incident classes (mirror handler, checkout-loss,
dead-code-after-`__main__`), and pm bit-identity.

Severity: P0 = data-loss/silent-wrong-results/broken lane · P1 = coverage- or
correctness-killing · P2 = should fix soon · P3 = minor.

---

## §0 Verified fixed / verified sound (recomputed, not read from prose)

1. **F17 zip/gd registration — exactly ONE, correctly placed.**
   `role_sweep.py:1855-1859` (the single `fetchers.append` pair, post-`gj_role`,
   inside the t3 block, BEFORE the skip filter at :1860-1861 — `--skip
   ziprecruiter,glassdoor` disables them like any roster member); family-gated
   `if family in _B4_FAMILIES` (:164 `_B4_FAMILIES = ("gen","dmm")`); both defs
   ABOVE the `__main__` guard (`fetch_ziprecruiter` :2710,
   `fetch_glassdoor_zenrows` :2964, guard :3048 — the dead-code class is dead).
   Repo-wide grep: no second registration (industry_sweep.py:478-480 is the
   separate industry lane, by design). Pinned: `test_s47_b4_catchall.py:282-308`
   + `test_s41_family.py:49-50` (the roster mock — a live sweep test can't fire
   fleet calls). The ddc95d8b seam-fix dedup is real, not cosmetic.
2. **F4b hygiene — all three landed.** A5: `rolefamilies.py:1250/1270/1290` say
   `wwr_rss` (was `"wwr"`) matching the roster name (:1834) — the lock now
   fires; the gen envelope records `skipped:talent,muse,wwr_rss,yc,hn,himalayas,
   l0_bundle` (the dmm envelope's `wwr` is the stale pre-fix 10-24 artifact).
   A6: `fetch_findwork(queries, all_queries)` (:1001-1053) wired
   `[queries, family in _B4_FAMILIES]` (:1786-1787) — pm keeps single-search +
   17 pages bit-identical. A7: `--gj-only` probes `spec["queries_core"][:2]`
   (:2667).
3. **F6 windowing — shipped and complete.** `--query-window N/M` (default M=4,
   `auto` = `(ISOweek-1)%M+1`, :2633-2662), `--tail-only` (:2586, :2641-2647),
   core-windowing without `--full` (the local 9-min-chunk rule, :2656-2662), the
   li 429-ladder 25q cap (`queries if len(queries) <= 30 else queries[:25]`,
   :1822-1829 — pm's 7/14 untouched), dmm yml weekly-windowed with `auto/4`
   (:96-98) and timeout 60→90 (:48). Window arithmetic verified: dmm tail-80/M=4
   tiles exactly (20×4); gen tail-25/M=2 → 13+12; gen core-30/M=3 → 10×3.
4. **The checkout-loss class — clean.** Every flag referenced by any lane yml
   exists in the CLI: gen (`--family gen --geo-ladder t3|t2|t1a --full
   --query-window auto/2 --seed-envelope`), dmm (`--full --query-window auto/4
   --seed-envelope`), pm (`--full --skip --seed-envelope`), jd-refetch
   (`--family --transport --budget-seconds --max-rows` all present at
   jd_refetch.py:348-361). The 34bc2b68 re-apply did land the CLI.
5. **The ui-roles mirror handler — registry-driven.**
   `build_public_mirror.sh:309-316` derives `fam_files` from
   `jobsearch.rolefamilies.FAMILIES` + the rsync excludes derive from the same
   registry (:338-341). (See W2a-5/W2a-19 for the TWO places the hardcoding
   survived.)
6. **pm bit-identity — clean.** t3 roster identical to pre-B4 (findwork
   single-search, no zip/gd, `--geo-ladder` non-t3 rejected with exit 2 at
   :2616-2620, li 7/14 under the 30-cap, `spec["gate"](title, query_is_pm=True)`
   unchanged); all `_B4_FAMILIES` gates evaluate false for pm; 54+33 identity
   pins pass. The only pm-path deltas are additive (`geoTier:""` on ui rows +
   a CSV column — the shipped 10-25 pm bundle predates the code sync and
   carries no geoTier key at all).
7. **The tier-union law — holds.** Both catch-all lanes pass
   `--seed-envelope ingest/data/ui/roles-{gen,dmm}.json` on EVERY leg
   (role-sweep-gen.yml:86, role-sweep-dmm.yml:103-104); seed rows keep their own
   geoTier (:1991-1992, a setdefault stamp :1879); the equal-layer merge
   preference `GEO_TIER_RANK` :2270-2277. Verified in the shipped bundle: gen
   geoTier t3 3,514 + t1a 2,846 + t2 2,632 = 8,992 (the maiden t1a/t2 rows
   survived two union round-trips with their tiers intact).
8. **envelope == bundle** — all three families exact: gen 8,992/8,992/8,992
   (ran 10-26T04:27Z), dmm 3,802 (10-24T13:14Z), pm 6,679 (10-25T15:11Z).
9. **§8 core fields** — url 100% present (0 no-url rows in either bundle),
   sectorReason 100%, company ≥97.8%, loc ≥98.3%; dateless is low (gen 1.6%,
   dmm 4.9%). The seed-envelope contract holds (desc read from `desc`, the S40
   fix, :1980-1981).
10. **The geo ladder itself** — config (:167-198), scoped dispatch (:1798-1819:
    only the 4 location-aware fetchers per scope; t4 adzuna `what_and=remote`
    not `where=Remote`), tier stamps, `GEO_TIER_RANK` order, CLI pm-reject —
    all pinned and passing (TestGeoTierConfig/TestGeoLadderCli/
    TestGeoTierMergePreference/TestSeedTierPreservation).
11. **classify_gen** — shipped (rolefamilies.py:1144-1226): positional head-noun
    denies, GEN_CORE 30 + TAIL 25; all 55 gen queries route `gen` (live
    reclass, 0 `other`); 88 rolefamilies pins pass.

---

## §1 Findings

| ID | Sev | Where (file:line) | Finding | Fix |
|---|---|---|---|---|
| W2a-1 | **P1** | rolefamilies.py:830-844, 851-869, 899-1009; DESIGN-S47.md:209-216 | **The F4 grammar pass never landed.** 25 of the 100 dmm queries still route `other` at the family gate (live reclass over the shipped CORE-20+TAIL-80: spelled-out `ad operations`, `head/vp of growth`, `user acquisition`, `organic search manager`, `social media analyst`, `content manager/writer`, `creative strategist`, `ad creative`, `email campaign`, `crm`, `retention`, `marketing automation/technology`, `martech`, `marketing analytics`, `marketing data analyst`, `affiliate manager`, `digital marketing associate`). **`ad operations specialist` is in the weekly CORE-20** — every weekly run fetches a query whose eponymous rows die at the gate. Production impact: the 10-24 refresh dropped **7,264 family_other** rows (23fde4ae envelope) and 895 at the sector/gate layer. R1-F4 was a required PRE-widening P1; the query lists were widened without the grammar. | The v2 amendments verbatim (DMM_TOKEN_HEADS += `ad operations`; DEMAND_CORE += head/vp-of-growth, user-acquisition; the 13 ADJACENT additions; `associate` in DMM_ROLE_HEAD) + pin via DMM_CASES + a `queries all route != other` sweep-level pin. |
| W2a-2 | **P1** | role-sweep-gen.yml:5-9, 32-33, 94-99; role_sweep.py:478-520; commit 63b6bcc0 | **The gen Tuesday lane's adzuna arithmetic is refuted by the repo's own measurement.** The yml claims "Tue t3+t2 ≈ 183 req… with headroom" vs the 250/day shared key, but the t3 leg runs `--full --query-window auto/2` = core-30 + tail-13 = **43 US-wide queries** and the §7.1 leg measured exactly the opposite: "US-wide queries cap-bind at 10pg = **300 req/full-t3 > the 250/day key limit**" (5,000 rows = 10 queries × 10 pages × 50). Tuesday = 430 (t3) + up to 300 (t2, California, 30 core queries, no category at t2 for gen) ≈ **up to 730 req on a 250/day key**. `fetch_adzuna`'s page-1 error return (:498-499) kills the whole source at the first 429 — every Tuesday the t3 leg loses its tail queries mid-run AND the chained t2 leg starts with adzuna already dead. Fail-soft, so the lane exits green while systematically under-delivering its designed coverage (the R1-F6 "blind schedule" class, now with a wrong number instead of no number). | Window the t3 leg's CORE too on the lane (e.g. `--query-window auto/3` without `--full` — the local rule), or move t2 to its own day, or cap `max_page` at t3; then re-derive the yml's request arithmetic from the measured cap-bind, not the early-break hope. |
| W2a-3 | **P1** | jd_refetch.py:356 (`choices=["pm","dmm"]`), :108 (`_set_family` raises for gen); jd-refetch.yml:91-116 (pm+dmm legs only) | **jd_refetch has no gen support.** The gen bundle is **92% pending** (8,260/8,992 `no_sector_evidence`/`bank_review`), its 110 dateless glassdoor + thin-desc rows' only seed-survival path is a cached JD, and no lane can ever write one: the CLI rejects `--family gen`, `_set_family` SystemExits, and the yml has no gen leg (nor a JD_REFETCH_GEN retrigger var). Every future gen run mints more pending rows nothing services. | gen twins (`jd_refetch_gen_state.json`/`_report.md`) + a `--family gen` branch + a lane leg + the retrigger predicate; ~20 lines following the S42-R1 pattern. |
| W2a-4 | **P1** | role_sweep.py:1880-1882 (stamp), :2094 (overwrite), :2515-2534 (ui rows), :2556-2563 (CSV cols), :1969-1992 (seed reader) | **The adzuna_category sectorEvidence stamp is dead on arrival.** The fetch loop stamps `sector_evidence = "adzuna_category:<tag>"` (setdefault), then the gate loop's unconditional `r["sector_evidence"] = sev` overwrites it for EVERY row (`""` when pending; jd/roster/division when graded). Verified in the shipped bundles: **0** `adzuna_category` entries across 4,590 adzuna rows (gen 2,466 + dmm 2,124). The tag is also absent from the ui row contract, the CSV columns, and the seed round-trip — it exists only in memory. B4 §3.4 ("stamp sectorEvidence on every adzuna row") and F13/F14's ranked-evidence tier #1 never reach any artifact. | `r["sector_evidence"] = sev or r.get("sector_evidence", "")` (or stamp AFTER the verdict), persist `adzuna_category` as its own ui/CSV field, and carry it through the seed reader (like geoTier). |
| W2a-5 | **P1** | build_public_mirror.sh:166 (`for prefix in ("pm", "dmm"):`), :156-183 | **The roles-QUARTET mirror handler's family tuple is still hardcoded (pm, dmm) — gen has no newest-wins protection.** The S47-R2 fix made the ui-file handler registry-driven (:309-316) but the quartet handler (gen_inventory/dropped/envelope/coverage) still iterates the two-family tuple. gen is now a TWO-SIDED writer (local §7.1 window legs archive-side; the Tuesday/Thursday lane org-side) with no `ran_at` gate: the org's lane-written quartet never back-syncs deterministically, and a later local leg's archive quartet (newer mtime after the reset-checkout) flows forward through the rsync and clobbers the lane product org-side — the exact 7th-incident (S35/A2) class, latent again, scheduled to arm at the first Tuesday lane run. | Derive the tuple from FAMILIES (`quartet_prefix`) exactly as the ui-file handler does; add the mirror-handler pin for gen. |
| W2a-6 | **P2** | rolefamilies.py:578-583; role_sweep.py:2087-2093; 23fde4ae dmm_dropped.csv | **F13/F14 sector TAG-MODE not implemented.** `sector_verdict` takes no family param and the call site passes none; `act=="bucket"` still drops B4 rows on PM-inherited deny seeds. The 10-24 dmm refresh dropped **895** rows — g3_deny maximus 229, **pearson 206, monks 92** (an ad agency and a publisher — textbook any-sector dmm employers), amazon 39, advance local 12, intuitive surgical 12, allegion 10, bank_business_product 11…; gen's last leg dropped office-manager rows on the grocery seeds (land o lakes 2, mclane 1 — gen's cut is explicitly any-sector SMB office). The pending mass (dmm 4,694 / gen 8,260) ships flagged, and for gen nothing services it (W2a-3). | The v2 design: `sector_policy="tag"` in FAMILIES for gen/dmm — grade as metadata (ranked adzuna_category > marketing-stack > agency), never bucket/pending; pm bit-identical. |
| W2a-7 | **P2** | role_sweep.py:1780-1793 vs :183-198; role-sweep-dmm.yml:30-33 | **dmm's t3 adzuna category param never fires.** `_geo_tier_config("t3","dmm")` returns `pr-advertising-marketing-jobs` ("at every tier — the 5.1× measured cut", per its own docstring) but the t3 dispatch branch calls `fetch_adzuna([queries])` with no category — the config is dead at the ONLY tier the weekly lane runs. The dmm yml's arithmetic note ("Wed = dmm 40q ≈ 100 req") rests on the category's page-cut; unfiltered it runs 2-4× deeper (still under 250/day with pm's 7q — but the headroom claim is unearned). Present since da37a2e0 (not a checkout-loss regression — it shipped this way). | Pass `geo_cfg["category"]` in the t3 branch for B4 families (one args-list change), or document t3 as deliberately unfiltered and fix the config + yml comment. |
| W2a-8 | **P2** | role_sweep.py:1932-1941 (`_SRC_LAYER`), :1963-1967 (rid whitelist), :141 (LAYER_RANK) | **The seed-envelope reconstruction misses the two NEW sources.** `_SRC_LAYER` has no `ziprecruiter`/`glassdoor` → their seed rows re-enter as `layer="l2"` (they are l1.5; layer is a merge-priority input and a ui field — wrong data after one round-trip, 161 gen rows on the next union); the rid-prefix whitelist lacks both → their rids are stripped at seed time (rid-dedup, the strongest identity rule, disabled; glassdoor survives via unique jl-URLs, ziprecruiter via title+co-URL). | Add both to `_SRC_LAYER` ("l1.5") and the whitelist ("zp"/"gd" prefixes), or key the whitelist on the actual rid-emitting fetchers. |
| W2a-9 | **P2** | role_sweep.py:2486-2488; drift_baseline.json | **The drift baseline's same-day fold keeps the FIRST leg's rows.** The three same-day gen legs wrote 5,519 → 9,880 → 8,992; the fold appends only when the day changed, so `roles:gen` = `[{d:10-26, rows:5519}]` while the shipped bundle is 8,992 — the A2/A12 monitoring-misreports-artifact class, now live. Compounding: the archive's `roles:dmm` ledger/baseline still end 10-21 (3,823/4,222) vs the shipped 10-24 bundle (3,802) — the 10-24 runs' entries never reached this tree (see W2a-10). | Update `rows` when `series[-1]["d"] == today`; run a mirror; add the round-1-recommended ledger-tail vs bundle.rows cross-check. |
| W2a-10 | **P2** | build_public_mirror.sh:26-55 | **Locally-appended drift ledgers are clobberable by the mirror's mtime race.** The board_watch back-sync is a plain org→archive rsync; after `git reset --hard origin/main` any org-changed file carries mtime=now and overwrites the archive's ledger — archive-local run entries are lost whenever a lane runs between a local leg and the next mirror. The gen 10-26 entries (3 legs) are exposed exactly this way to the Tuesday lane; the dmm 10-24 entries are already absent from this tree. | Union-merge the `roles:*.runs.jsonl` ledgers (the jd_cache precedent) instead of rsync-overwrite, or gate on the last-entry ts. |
| W2a-11 | **P2** | ingest/tests/ (grep: 0 hits) | **No regression pins for the F6 windowing, the li cap, or findwork's all_queries.** The F6 fix was LOST once to a checkout-loss and re-applied (34bc2b68) with zero pins — the exact silent-loss class that already fired. No test references `query_window`/`tail_only`/`queries[:25]`/`all_queries`. | Pin: the window tiling (auto/4 covers the tail exactly, no overlap/gap), the li boundary (30→25), the core-window-without-full mode, and the findwork wiring (B4 multi-query vs pm single). |
| W2a-12 | **P2** | role_sweep.py:2515-2534; gen_inventory.csv; DESIGN-S47.md §8 (:179-187) | **§8 per-row metadata gaps persist in the roles artifacts.** No `query` in ui rows — after ONE union round-trip the inventory shows `query=seed` on **8,831/8,992** rows (98%), so the cluster-coverage KPI for the 100-title rotation is unrecoverable without git archaeology; no per-row `fetched_at` (a seed row's generation is indistinguishable from a fresh one). F20 landed query-per-row for industry (S47-B fix 4); the roles path never got it (the round-1 A1 §4 gap, still open). | Carry `query` + `fetched_at` on ui rows; preserve the original query through the seed reader instead of the `"seed"` placeholder. |
| W2a-13 | **P3** | gen_envelope.json `sources` | Multi-leg window runs record only the LAST leg's source verdicts (the gen envelope lists locked/l0/ziprecruiter/glassdoor/seed only — the findwork/wellfound/free_trio and careerjet/jooble/indeed legs' verdicts survive only as ledger row counts 5,519/9,880; the 9,880-row intermediate bundle itself was never committed). Reconstruction from git works at WINDOW granularity, not LEG granularity. | Accumulate a `legs[]` array in the envelope or commit the envelope per leg during local multi-leg sequences. |
| W2a-14 | **P3** | role_sweep.py:2599 | `--family` help text says "pm, dmm" — gen missing (works fine; `family_spec` accepts it). | One string. |
| W2a-15 | **P3** | rolefamilies.py:1250 | pm's spec declares `locked_endpoints` (talent/muse/wwr_rss/yc/hn/himalayas) that can never fire for pm (the lock applies `family != "pm"`, role_sweep.py:1748) — dead, misleading declaration. | Empty pm's list or comment the asymmetry. |
| W2a-16 | **P3** | role_sweep.py:2424-2437; gen_coverage.json | A12 unfixed: coverage entries carry `cumulative_pm_rows` for gen/dmm and `max_consecutive` never updates (always 0) — verified in gen_coverage.json (6,944 entries). | Rename + maintain, or drop the fields. |
| W2a-17 | **P3** | roles-dmm.json | 914 legacy dmm rows (pre-B4 seed survivors: adzuna 341, indeed 397…) have `geoTier:""` — the §8 field is blank on 24% of the dmm bundle forever (the seed reader only carries present tiers). Honest-ish (unknown tier) but a one-time `t3_legacy` stamp would complete the field. | Stamp legacy seed rows at t3-run time. |
| W2a-18 | **P3** | role-sweep-dmm.yml:92-99 | The manual dispatch `full=true` runs the WHOLE 100-query tail with no window ("deliberate, watched") — contradicts the F6 amendment's "NO single 100-query run ever fires"; adzuna arithmetic unbounded (100q × up to 10pg). Li is capped at 25 so the timeout survives. | Accept (documented escape hatch) or window the dispatch too. |
| W2a-19 | **P3** | build_public_mirror.sh:316, 341 | The registry-driven ui-file handler's FALLBACK tuples hardcode (pm,dmm) — if the rolefamilies import ever fails, gen's ui file is rsync-deleted again (the 7th-incident class recurs under import failure). Low likelihood; defensive fallback. | Include gen in the fallback or fail loudly instead. |

---

## §2 The P1s in detail

### W2a-1 — the grammar gap is measured, not theoretical

Live reclassification of the shipped query lists over the current grammar:

```
dmm queries routing 'other' (25): ad operations specialist, digital marketing
  associate, ad operations manager, ad operations analyst, ad trafficking
  specialist, head of growth, vp of growth, user acquisition manager,
  organic search manager, social media analyst, content manager, content
  writer, creative strategist, ad creative specialist, email campaign manager,
  crm manager, retention specialist, marketing automation specialist,
  marketing automation manager, marketing technology specialist, martech
  specialist, marketing analytics manager, marketing analytics specialist,
  marketing data analyst, affiliate manager
gen queries routing 'other' (0)
```

The 10-24 dmm refresh envelope (23fde4ae) recorded `family_other: 7,264` against
3,448 kept — the gate is doing the dropping the R1 review said the grammar pass
must prevent. `ad operations specialist` sits in DMM_QUERY_CORE (rolefamilies
.py:917), so the WEEKLY rotation burns one of its 20 slots on a query whose
eponymous rows die.

### W2a-2 — the lane arithmetic vs. the repo's own measurement

| Slot | Queries | Adzuna requests (measured cap-bind 10pg) | Yml claim |
|---|---|---|---|
| Tue t3 (`--full --query-window auto/2`) | 30 core + 13 tail = 43 | up to 430 | — |
| Tue t2 (core-30, no category for gen at t2) | 30 | up to 300 | "Tue t3+t2 ≈ 183 req" |
| Thu t1a (4 metros × 30, admin-jobs cut) | 120 query-runs | ~120-240 | "≈ 180 req" |
| Wed dmm (40q) + pm (7q) | 47 | ~100-195 | "40q ≈ 100 + pm 35 ≪ 250" |

The §7.1 commit's own note — "US-wide queries cap-bind at 10pg = 300
req/full-t3 > the 250/day key limit" — was written the day BEFORE the lane yml
asserted 183. Tuesday is the broken slot (Thursday and Wednesday hold). The
lane exits green because `fetch_adzuna`'s page-1 HTTPError returns a partial
`error:` verdict (fail-soft), so this degrades silently every week: the t3 tail
queries after the ~25th and the entire t2 adzuna leg are dead on arrival.

### W2a-5 — the clobber window is real and scheduled

The gen artifacts are written on both sides TODAY: the §7.1 local legs (windows
2-3 + w1-adzuna-redo are queued in 63b6bcc0's message) write the archive
quartet; the Tuesday 13:00Z lane writes the org quartet. The quartet handler
gates pm/dmm by `ran_at`; for gen the winner is decided by rsync mtime across
two machines — and a `git reset --hard` checkout stamps org files with
checkout-time mtimes. Sequence: local leg (Wed) → lane (Tue) → mirror = the
archive's local-run quartet flows forward over the lane's product. That is the
A2 incident (the round-1 finding: "a narrow local run overwrote the lane
product"), re-armed.

---

## §3 Artifact state (the seed-union shrink, reconstructed)

- **gen**: maiden t1a+t2 (10-24, 5,501 rows) → §7.1 t3 window 1/3 legs
  (10-26): findwork+wellfound+trio → 5,519; +careerjet/jooble/indeed → 9,880;
  +zip 96+gd 300 → **8,992** (seed `ok:8852/9880` — the 60d bound + the
  dateless-requires-cache rule shrank ~1,028; `jd_seed_admitted: 3`). The
  envelope==bundle==inventory==ledger all agree at 8,992; the drift ledger
  carries the three leg counts (the only surviving trace of the two
  intermediates). by_source: careerjet 3,770 (HK-leg, seed-carried — the Azure
  lane's careerjet is dead by design), indeed 2,563, adzuna 2,466 (all from the
  t1a/t2 maiden runs — the t3 adzuna w1 leg was timeout-killed and is queued
  for redo), glassdoor 110, ziprecruiter 51.
- **dmm**: widened refresh (10-24, 3,448 fresh, 11 live sources) ∪ restored
  3,416 bundle = **3,802** (`ok:6188/7857` seed, 2,386 merges). dmm has NO
  zip/gd rows yet (the family's t3 refresh predated the F17 registration;
  Wednesday's lane will add them). 914 rows are pre-B4 legacy (geoTier "").
- **pm**: 6,679 (10-25), untouched by the B4 wave (verified §0.6).

---

## §4 Method notes

Artifacts read with python json/csv (counts recomputed, never trusted from
prose); envelopes cross-checked against bundles and ledgers; the 25-title
grammar check run live against the shipped `classify_dmm`; git history used for
the pre-override envelope/dropped states (23fde4ae, 0b0786c9). The org runtime
tree (`/home/z/org/repo`) is absent from this sandbox — org-side ledger state
could not be read directly; the dmm-ledger staleness finding is stated against
this tree only.

---

**P0: 0 P1: 5 P2: 7 P3: 7**
