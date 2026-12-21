# S47-A1 — DMM pipeline deep audit (findings)

Audit agent: S47-A1 · 2026-10-24 · repo `/home/z/jsr/repo` (engine), data verified against the
fresher org copy `/home/z/org/repo` (+ git history), strategy intel from
`/home/z/sib/ai-job-search-experiments` (s46-b4-aggregator-catchall.md, DESIGN-S44).
Engine code NOT modified; tests run read-only (430 relevant tests, all pass:
`test_s41_family.py`+`test_rolefamilies.py`+`test_s41_jd_refetch.py` = 168;
`test_s38/39/40_role_sweep.py` = 262).

Severity scale: P0 = data-loss/corruption/silent-wrong-results · P1 = lane-killing/
coverage-killing · P2 = efficiency/measurement gaps · P3 = polish.
`[K]` = known/recalled, not re-verified this audit.

---

## §0 Executive state (all numbers verified)

**Engine.** `classify_dmm` grammar is sound and deterministic: re-running the gate over all
3,416 shipped titles → **0 mismatches**. FP probes confirm the deny chain works
("Adoption Specialist", "Office Manager, Digital Marketing Agency", "Receptionist
(Digital Marketing)", "Digital Marketing Sales Executive" → all `other`; "SEM Analyst",
"PPC Specialist, Remote", "Director of Digital Marketing" → `dmm`). Family plumbing
(`--family`, registry paths, per-family ledger `roles:dmm.runs.jsonl`, drift glob
`roles:*.runs.jsonl`) is wired. One registry mismatch found (A5, wwr).

**Lane.** `role-sweep-dmm.yml` identical in jsr/org. Wed 13:00Z, timeout 60m, bash blocks
`bash -n` clean, checkpoint is existence-guarded + 3-attempt race protocol (sound). Last
lane run **2026-10-21T17:54:58Z**: 3,823 rows kept, verdict complete, dead =
`careerjet`(Azure 403), `usajobs`(firecrawl relay HTTPError), `builtin`(HTTPError),
`gj_role`(`preflight-fail:credits=-1` — the then-exhausted single firecrawl key).

**The shipped bundle is NOT the lane's product.** The current
`ingest/data/ui/roles-dmm.json` + `dmm_envelope.json` (both repos, 3,416 rows,
`ran_at 2026-10-21T23:47Z`) came from an **archive-local narrow-roster run** — live
sources recorded = `adzuna, dice, indeed, jooble` + seed `ok:3015/3068` only — committed by
the 23:56Z "mirror sync" and overwriting the lane's wider 17:54Z bundle. The drift ledger's
last entry is 17:54 (3,823) and the baseline fold still says 4,222 (the 13:20 first run):
**monitoring no longer describes the shipped artifact**. Coverage cost of the overwrite:
jooble 942→327, findwork 52→39, indeed 764→819 (re-crawl), l2 layer 674→1;
careerjet 168 rows survive only via the archive seed chain.

**Corpus (3,416 rows).** by_source: adzuna **1,827** (53%), indeed 819, jooble 327,
careerjet 168, li 133, dice 102, findwork 39, wellfound 1. family: dmm 2,119 / adjacent
1,297. seniority: mid 2,423 / senior 544 / director+ 375 / junior 74. usStatus: us 3,289 /
remote 68 / ambiguous 59. descLen median **500** (the adzuna/dice API cap), ≥1,000ch 923
(27%), 0ch 133 (li). Queries: **10 core only** — the tail has never run (A4).

**Sector grading.** pending **2,685 (78.7%)** (no_evidence 2,673 + bank_review 12); graded
731 (jd 383 / agency 186 / roster 134 / division 28). Dropped 389, of which **229 dmm-family
rows died on PM-inherited non-tech deny seeds** (g3_deny:pearson 104, g3_deny:monks 55 —
Media.Monks is an *ad agency*, core dmm population; also Prenuvo, Formlabs, P&G, Allegion,
Arthrex, NBCUniversal — all textbook "any sector" dmm employers). 541 of the 546 pending
indeed rows already carry ≥1,000ch JDs (median 4,000) and still sit `no_sector_evidence`.

**Refetch.** State: last leg **2026-10-23T19:14:08Z** (direct), fetched 150, **remaining
907 of 1,810 targets**; pending snapshot 2,685. Latest leg: adzuna 118 ok / 14×403 / 16×404,
dice 1 ok / 1×410. Recomputed today against the live bundle: targets 1,817 / todo 914
(adzuna 874, dice 22, jooble 17, indeed 1); **0 THICK (≥1,000ch) rows targeted** — the
THICK_DESC_FLOOR bar works as designed. Cache: 2,739 entries / **908 ok** (adzuna 752,
dice 116, talent 40 — talent serves pm); 1,615 terminal 4xx (jooble 850, adzuna 833);
`hk_only` transport: only **8 attempts ever, all errors**. Cache-hit potential today:
**441 bundle rows would consult-upgrade at the next sweep** (adzuna 430, dice 11) — but the
23:47 sweep saw only 3 hits (the cache was near-empty pre-refetch), and dmm sweeps weekly
while refetch runs daily → upgrades land ≤7 days late.

**Pending fate map (2,685 rows):** adzuna 912 todo (draining ~150/leg) + 428 cache-ok
(upgradable) + 188 terminal/q-rejected; indeed 546 pending-with-full-JD (grader-side, not
refetchable); jooble 274 terminal-403 + 17 todo (+327 dateless rows = seed-ineligible
attrition class); careerjet 148 `hk_only` unserviced; li 118 + wellfound 1 skip-transport.
**Net: ~630 pending rows have NO evidence path under current transports.**

---

## §1 Findings table

| ID | Sev | Where (file:line) | Finding | Fix direction |
|---|---|---|---|---|
| A1 | **P1** | role-sweep-dmm.yml:60; role_sweep.py:572,906,1294; site_boards.py:9700-9740 | **Firecrawl fleet invisible to the DMM lane.** Lane wires only `secrets.FIRECRAWL_API_KEY` (single key); role_sweep reads `_env("FIRECRAWL_API_KEY")` at all 3 call sites; the 4-key fleet loader (`_firecrawl_keys`, rotation in `_fetch_text_laddered`) lives in site_boards.py and is never called by role_sweep/jd_refetch. The lane does not materialize `INGEST_ENV` into `ingest/.env` (cf-board-watch.yml:47-50 does). Measured effect at 17:54Z: gj/builtin/usajobs all dead on one exhausted key; **no key rotation anywhere in the sweep path**. | Materialize `INGEST_ENV`→`ingest/.env` in the lane (copy the cf-board-watch 4-line step); port `_firecrawl_keys` into role_sweep/jd_refetch and rotate on 401/402/429 per call (S). |
| A2 | **P1** | org git: 91c80c2 (17:54 lane, 3,823) vs 16f4757 (23:47 mirror, 3,416); drift_baseline.json `roles:dmm`=4,222; roles:dmm.runs.jsonl last=17:54 | **The shipped dmm bundle is a narrow local run that overwrote the lane product.** No ledger/baseline entry describes the shipped 3,416; monitoring now misreports (4,222/3,823 vs shipped 3,416). Careerjet's only production path is the seed — local narrow runs ratchet its contribution down. Silent-wrong-results at the *measurement* layer. | (i) Mirror rule: never overwrite lane roles-* artifacts from non-lane runs (S35 handler pattern); (ii) stamp `run_origin`/full args in the envelope; (iii) drift_alert cross-check `bundle.rows` vs ledger tail. |
| A3 | **P1** | role_sweep.py:1814-1834; rolefamilies.py:578-718 (sector_verdict, no family param), 797-799 (owner cut "any sector") | **Sector gate is family-unaware.** The PM "tech-evidence-required" doctrine runs on dmm rows: 78.7% pending, 229 dmm-family rows dropped via `g3_deny` non-tech seeds, 541 full-JD rows still `no_sector_evidence`. The refetch lane's entire 907-row backlog is spent hunting evidence a family defined as "any sector" doesn't require. | Make sector policy family-aware (FAMILIES spec key, e.g. `sector_mode="tag"` for dmm: grade as metadata, never gate/pending). Owner call needed: tag-vs-gate. |
| A4 | **P1** | role-sweep-dmm.yml:28-29 (Wed cron only) vs role-sweep-pm.yml:38 (`0 12 1 * *`) | **DMM_QUERY_TAIL never runs.** No monthly `--full` cron for dmm; both recorded runs used 10 queries (envelope `n_queries:10`). 10 of 20 query variants permanently idle. | Add the monthly cron line (dispatch input `full` already exists); consider pm's Wed-full split too. |
| A5 | **P2** | rolefamilies.py:962 (`locked_endpoints` has `"wwr"`) vs role_sweep.py:1592 (roster name `"wwr_rss"`), 1606-1607 (exact-name skip filter), 478 (PM category feed hardcoded) | **wwr runs for dmm while the envelope claims it skipped.** Verified in the 17:54 envelope: `wwr_rss: ok` *and* `locked_endpoints: skipped:...wwr...`. PM-feed rows leak into the dmm pipeline (gate filters them today — 0 wwr rows kept — but adjacent-class rows e.g. "Product Marketing Manager" would be kept); the F9 "honest 0" doctrine is violated. | Rename the locked entry to `wwr_rss` (or add an alias map). Trivial. |
| A6 | **P2** | role_sweep.py:826-827 | **findwork runs ONE query for dmm** (`queries[0]` = "performance marketing manager"; PM fallback default). Full-JD source under-contributes (39 rows). | Loop queries (with a page budget). |
| A7 | **P2** | role_sweep.py:2320 | `--gj-only` probe uses `PM_QUERY_CORE[:2]` even under `--family dmm` — the firecrawl recovery probe measures the wrong family. | `spec["queries_core"][:2]`. |
| A8 | **P2** | jd-refetch.yml:37 (daily) vs role-sweep-dmm.yml:29 (weekly) | **Refetch→verdict loop has weekly latency for dmm** (pm applies daily): 441 upgradable rows wait ≤7 days for the consult; pending flip-rate is the loop's KPI and it's throttled by cadence, not budget. | Owner call: accept (weekly) or add a mid-week mini-sweep/consult-only pass. |
| A9 | **P2** | role-sweep-dmm.yml:42 (timeout 60) + role_sweep.py:436 (li 429 ladder 45/60/90) | **--full timeout arithmetic is fragile**: worst case li ladder alone = 20 queries × 198s ≈ 66 min > 60 (jobspy indeed 10-20 min, adzuna 10, merge O(n²) on ~10k rows). Weekly core-10 ≈ 33 min li-alone worst case — borderline. | Cap the 429 ladder in --full mode (skip rungs) or raise dispatch timeout to 90. |
| A10 | **P2** | jd_refetch.py:324-327 (4xx-terminal); cache: 850 jooble + 833 adzuna http-4xx | **Terminal-403 class silently strands ~274 jooble + ~166 adzuna pending rows forever** — no attrition verdict, no relay attempt; they linger in the bundle as permanent pending. | Firecrawl relay leg for detail fetches (B7) or an explicit `closed_unreachable` verdict after N legs. |
| A11 | **P2** | jd_refetch.py:133 (`careerjet: hk_only`); jd-refetch.yml:67,77 (lane hardcodes `--transport direct`) | **Careerjet refetch targets are accounted for in the matrix but unserviced by any lane** — 148 dmm rows wait on a manual HK leg; only 8 hk_only attempts ever recorded (all errors). | Automate the HK leg or add a firecrawl-relay transport (B1). |
| A12 | **P3** | role_sweep.py:2147,2152 (`cumulative_pm_rows` in dmm coverage), 2205 (same-day fold suppress) | Coverage file carries a PM-named field for dmm; baseline fold shows 4,222 while shipped=3,416; `max_consecutive` never updated (always 0). | Rename to `cumulative_rows`; add the ledger/bundle cross-check. |
| A13 | **P3** | rolefamilies.py:820-828 vs probes | FP class: "Account Manager, Digital Marketing" → `dmm` (deny covers `account coordinator` but not account manager/executive — agency client-service rows head-line as dmm). | Owner call: add the deny or accept agencies' account layer. |
| A14 | **P3** | role_sweep.py:2331-2413 | `fetch_ziprecruiter`/`fetch_glassdoor_zenrows` are dead code (defined after `sys.exit(main())`, never registered in the roster) — the "auto-reopens the day a transport clears" comment (2338-2341) is doctrine, **not mechanism**. | Register attempt-and-record once a firecrawl transport exists (B2). |
| A15 | **P3** | role_sweep.py:1618-1619 | `env["layers"]` bookkeeping keyed off `rows[0]` only (displays `?` for zero-row sources). | Cosmetic fix. |
| A16 | **P3** | role_sweep.py:962-963 (dmm `locked_endpoints` includes `"l0_bundle"` — a flag, not an endpoint) | Handled by the special case at 1558-1561; cosmetic registry wart. | Comment or split the field. |

No P0 found: the bundle rows themselves are a legitimate (narrow) sweep product — no
corruption, no fabricated rows, the gate is deterministic, the checkpoint/lane protocols
are sound, tests pass.

---

## §2 Hard blockers × strategy matrix

| # | Channel | Verified state | Unblock path (concrete steps) | Effort | Robustness |
|---|---|---|---|---|---|
| B1 | **careerjet** (Azure 403; API is HK-live; 168 prod rows via seed only) | role_sweep.py:754-809 (HK-only), seed doctrine 1649-1656; jd_refetch.py:133 (`hk_only`) | Ranked: **(1) firecrawl relay for detail-JD refetch** — add a `--transport fc_relay` leg in jd_refetch (scrape the jobviewtrack URL via firecrawl `/v2/scrape` markdown; reuse B8 loader). Serves the 148 pending rows from the lane with zero HK dependency. **(2)** keep seed-envelope for discovery (already working — the lane unions the bundle; no code change). **(3) Azure allowlist** (`scripts/careerjet_allowlist/15_ip_submit.py --auto`) — fragile: Azure egress IPs rotate; B4 §1.3 says the Referer IS the auth, not the IP, but Azure still 403s — treat allowlist as last resort. | S-M | relay ≥ seed ≫ allowlist |
| B2 | **ziprecruiter** (403 jobspy-direct) + **glassdoor** (402 ZenRows) | fetchers exist but dead code (A14); **no firecrawl scrape path exists for either** — only jobspy/ZenRows transports; B4 §1.3 names the fleet as the "re-open candidate" assuming a path that is not implemented | (1) Port the fleet loader (B8) and wire `INGEST_ENV` (A1). (2) Implement `fetch_ziprecruiter_fc`: firecrawl-scrape `ziprecruiter.com/jobs-search?search=<q>&location=United%20States` (markdown → card regex, the builtin precedent role_sweep.py:1287-1366); ~1 credit/query-page. (3) `fetch_glassdoor_fc` similarly on the GD SERP [K: firecrawl passes CF per the builtin precedent — verify with one probe]. (4) Probe ONE query attempt-and-record; only register in the roster when a leg yields (the F12 doctrine, role_sweep.py:2375-2378). Budget: fleet 4×~1,275 credits vs B4 §3.9 plan (zip/gd = 0 baseline, probe-first). | M | medium (parse fragility, CF rotation) |
| B3 | **usajobs** (Azure Akamai 403; relay exists) | role_sweep.py:928-997: direct→`_fc_relay_json`(:900-925) fallback on data.usajobs.gov, RPP=25. Dead at 17:54Z **only because the single firecrawl key was exhausted** (`relay-error:HTTPError`) | Zero code change: fix A1 (lane env sees a funded key) → the relay leg auto-reopens. Residual: single-key, no rotation → do B8 too. | S | high (relay already live-probed in S39) |
| B4 | **gj** (google-jobs) + **builtin** | role_sweep.py:566-633 (gj behind `CREDIT_PREFLIGHT_MIN=200` preflight :141,579); 1287-1366 (builtin, queries[:3], ~12 credits). Both died on the exhausted key at 17:54Z | Same as B3: A1 wiring + B8 rotation. gj preflight gate stays as the credit guard. | S | high |
| B5 | **jsearch** (200 req/month tier) | Absent from the roster entirely (grep: 0 hits in role_sweep.py); B4 §1.3 verdict "spot-check/benchmark only" | **Verdict: keep out of rotation.** No action. | none | — |
| B6 | **7 PM-hardlocked endpoints** (talent/muse/wwr/yc/hn/himalayas + l0) | rolefamilies.py:962-963; F9 doctrine (role_sweep.py:1554-1563). Query-parameterizable surfaces verified in code: `fetch_hn(kw)` takes arbitrary keywords (1262-1264); muse `category=` param (hardcoded "Product Management" :868-869; a Marketing category exists on the Muse API [K]); talent `k=` param (:1212-1213); himalayas client-side keyword list (:1397-1401); wwr category RSS path (:478; a marketing feed exists [K]); yc role slugs (:1069,1076-1077 [K]) | Parameterize per family via a spec-level `endpoint_map` (family → per-source params/paths), keeping the F9 honest-0 record. Each is an S; all six = M. Gate on the owner's widening priorities — these are l2 closure-tier, B4 §2 keeps them quiescent. NOTE: fix A5 (wwr alias) first regardless. | S-each / M-all | medium |
| B7 | **jooble/adzuna detail 403 wall** (~274+166 stranded pending rows) | cache: 850 jooble + 833 adzuna terminal 4xx; jd_refetch has no relay transport (comments at :323,348 promise "the firecrawl relay (post-Oct-24)" — **it is documented, not implemented**) | Implement the `fc_relay` transport in jd_refetch (same helper as B1): on 4xx-terminal rows, re-attempt via firecrawl; newer `fetched_at` overrides the terminal status per the existing union-merge. | S-M | medium-high |
| B8 | **fleet rotation for sweep+refetch generally** | `_firecrawl_keys` + per-key fallthrough exist only in site_boards.py:9700-9740, 9767-9788 | Port a `role_sweep._fc_keys()` + keyed-scrape helper; rotate on 401/402/429 (the site_boards precedent). gj/builtin/usajobs-relay + any new B1/B2/B7 legs all inherit it. | S | high |

Fleet facts verified: `ingest/.env` `FIRECRAWL_KEYS` = 4 keys;
`FIRECRAWL_API_KEY` == fleet[0] (so a stale single-secret = fleet[0]-only). The org vault
`INGEST_ENV` is consumed by the board-watch lanes, **not** by role-sweep-dmm.yml (grep: 0
INGEST_ENV references in that workflow, both repos identical).

---

## §3 DMM widening 10→100 — readiness checklist (B4 §3.2b/§3.7/§6 mapped)

**rolefamilies.py**
1. `DMM_QUERY_CORE` 10→20: promote the current CORE+TAIL 20 (they ARE B4's ● carry-overs —
   all 20 verified present in the 100-title list).
2. `DMM_QUERY_TAIL` 10→80: the 80 new titles from B4 §3.2b (clusters below).
3. `classify_dmm`: **no change needed** — verified: all 100 titles route (clusters 1-2+5+9
   via DMM_DEMAND_CORE, 3-4 via DMM_TOKEN_HEADS, 6-8+12 via DMM_ADJACENT; B4:369-372
   confirmed against rolefamilies.py:830-869).
4. STRONGLY RECOMMENDED with the widening: family-aware sector policy (A3) — at B4's
   estimated yield (~5-6k kept/week core-20), the current 79% pending rate would mint ~4k
   new pending rows/week the refetch lane cannot service (907-row backlog already exceeds
   the 6×150/day drain at the 10-query scale).
5. Optional spec keys for §4 fields: `salary=True`, `category_tag=True`.

**role_sweep.py**
6. `--geo-ladder` flag: add main() arg + sweep() param → pass `location` to
   fetch_adzuna/careerjet/jooble/indeed (all already take the kwarg: 305-306, 754-755,
   352-353, 389-390); add `geoTier` row stamp + the merge-preference line (B4 §3.3/§3.6;
   the industry_sweep.py precedent cited by B4 §6③).
7. Adzuna `category=pr-advertising-marketing-jobs` param + `sectorEvidence=adzuna_category`
   per-row stamp (B4 §3.4; one params line near :323).
8. PRE-widening hygiene (must land first): A5 wwr alias, A6 findwork loop, A7 --gj-only
   family fix, A1/A9 lane env+timeout.
9. Fleet loader port (B8) so the 20/100-query volume doesn't sit on one key.

**role-sweep-dmm.yml**
10. Add the monthly `--full` cron (A4) — after CORE 10→20, weekly runs 20; monthly runs 100.
11. Add the `INGEST_ENV`→`ingest/.env` materialization step (A1; copy cf-board-watch.yml:47-50).
12. Re-derive `timeout-minutes` for the 100-query monthly mode (adzuna 100 q × 10 pg vs the
    250 req/day free cap — B4 §3.9 says spread monthly rotations over 2 days; the monthly
    run likely needs query-set splitting or 2 dispatches, not a bigger timeout).
13. Post-widening, re-scale the refetch budget (907-row backlog today ⇒ ~2.5× under core-20;
    the 6×150/day drain holds only if A3 stops minting pending rows).

**Cluster coverage of the current 20 queries vs the B4 100** (computed): clusters 1-5
partially covered (20/47 titles: c1 7/10, c2 7/15, c3 1/3, c4 3/8, c5 2/11); clusters
6-12 = **0/53 titles** — SEO (6), social (7), content (8), email/CRM/lifecycle (9 — despite
"lifecycle marketing" already matching DMM_DEMAND_CORE, so the gate is ready),
martech/ops (10), affiliate/ecommerce (11), brand/PMM (12) are entirely unqueried today.
B4 §3.8 yield estimates for the widened lane: core-20 weekly ~5-6k kept (~12-16k raw);
tail-80 monthly rotation ~8-10k/month; T4-remote monthly ~1-2k (dmm-only).

---

## §4 Metadata completeness gaps

Verified per-row fields in `roles-dmm.json` (the ui contract, role_sweep.py:2234-2252):
id, title, company, companyKey, loc, url, postedOn, family, familyEvidence, seniority,
usStatus, sectorEvidence, sectorReason, staffingEvidence, employerAnonymized, source,
layer, descLen, desc (≤4,000ch cap at :2247), descriptionSource. Missing:

| Field | Evidence | Cost to add |
|---|---|---|
| **salary** | adzuna returns salary_min/max+currency and careerjet/jooble salary strings (B4 §2:152, live-probed) — all discarded by the fetchers (fetch_adzuna:336-345, careerjet:796-805, jooble:373-382). High user value for dmm. | S: fetcher field → row contract → merge rule (max-specificity survivor) → ui field |
| **geoTier** | absent; required by the B4 geo ladder (§3.3) | S (with §3 item 6) |
| **adzuna category tag** | absent; B4 §3.4: "stamp it on EVERY adzuna row" (free sector evidence, 5.1× cut measured) | S |
| **postedOnSource** | set at merge time (role_sweep.py:2010-2012) but never serialized into ui rows | S (one field in the ui_rows dict) |
| **provenance** (merge members) | kept in-memory (:2033-2035), dropped at emit — cross-source corroboration is invisible downstream | S-M (size; cap the list) |
| **query** | in the inventory CSV but not in ui rows — with the 100-title rotation, per-row query provenance is the cluster-coverage KPI | S |
| **companyKey variants for the dmm population** | COMPANY_KEY_VARIANTS is PM-corpus-measured (49 pairs, :1484-1519); agencies/SMBs underrepresented; `residual_dup_est` 683 in the 23:47 run is the growth signal | M (triage-driven, same doctrine) |

Not gaps (verified fine): family/seniority/usStatus/sector/staffing flags all present and
correctly populated; `descriptionSource` audit tag present (jd_cache/source/none split);
desc 4,000ch bundle cap vs 12,000 fetch cap is deliberate (merge-value doctrine).

---

*— S47-A1 audit sub-agent. Evidence: org git history (91c80c2, 16f4757, 4178591), live
recomputation of bundle/cache/state with python, engine read at cited lines, 430 tests
green, bash -n clean on both lane blocks. Nothing committed, nothing pushed.*
