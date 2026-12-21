# DESIGN-S35 — three rollouts: country gate A′, aggregator layering, drift alerting

> Status: **v2 — post-review amendments applied** (round-1 review
> verdicts: all three APPROVE-WITH-AMENDMENTS; every P0/P1 folded).
> Facts re-measured 2026-10-14 by the reviewer + this session.
> v1's §1.1 numbers were wrong (case-sensitive matcher — the exact
> bug v1 claimed to fix); all predicted sets below are the corrected,
> case-insensitive measurements.

## 0. The user's product decisions (this round's inputs)

1. **Country gate**: "if it is global but non-remote it is noise but
   otherwise it is quite useful" → foreign-labeled rows are excluded
   unless remote-friendly (**A′** = Option A + remote exemption).
2. **Aggregators**: exhaust sources for non-direct companies — the
   sibling's layered strategy + gj catch-all.
3. **Alerting**: durable alerts for expected-vs-actual drift that
   cannot self-correct.
4. Full refresh of ALL companies (all 6 lanes dispatched, not waiting
   for crons) + audit all prior jobs.

## 1. Country gate A′ (the noise rule)

### 1.1 Measured facts (case-insensitive, reviewer-verified twice)

| class (country column × remoteFlag) | rows | A′ verdict |
|---|---|---|
| US-labeled (all 6 variant spellings) | 7,775 | keep (normalize ALL to "United States" — 3,229 non-canonical strings incl. survivors: "United States of America" 2,398, "US" 176, lowercase 655) |
| foreign + remoteFlag=true | **88** | **keep — the "quite useful" class** (sampled: Germany-Remote, UK-Remote, CA-Remote — genuine) |
| foreign + remoteFlag=false | **2,089** | **drop — the noise class** (mislabel rate 0/30 sampled; 100% on non_cn boards) |
| blank country | 191 | keep (unclassified ≠ foreign) |
| country="Remote" | 22 | keep (all remoteFlag=true ✓) |
| **total** | 10,165 | bundle → **8,076 (−20.6%)** |

Drop leaders (true): jd 575/644, airwallex 349/470, tencent 184/226,
okx 152/245, popmart 100/170, beone 89/267, ankerus 68/95, reolink
56/77, chagee 53, riotgames 40. **NVIDIA and Anthropic: 0 drop rows**
(v1's 104/54 were case artifacts). Top countries: Singapore 440,
UK 255, Germany 254, HK 119, Australia 102. li/gj CSVs carry zero
foreign rows — the gate touches only the 101 non_cn direct boards.

**Honest-zero labels** (all rows drop; 8 labels, 96 rows): ambergroup
3, binance 33, lilith 1, onemore 2, pingcap 5, polestar 22, supercell
27, tigermed 3 — they keep 0-row company cards (existing behavior:
12 such cards in production today).

### 1.2 The mechanism (reviewer-corrected hook point)

- The noise enters through the **non_cn exhaustive-collection doctrine
  (D-S27-2)**, not `_feed_foreign` (never called on non_cn boards).
- **Hook**: a row-level filter in `refresh_one` AFTER
  `rows = survivors + new_rows` (line ~605) and BEFORE the re-derive/
  banding loop — its own stat `gate_dropped` (ghosts_dropped
  semantics untouched).
- **Re-entry guard**: gate-dropped state rids are pre-skipped in the
  state-assembly loop (lines 580-603) using the same predicate —
  else every export re-assembles ~2,089 rows as fake "new".
- **Normalization for survivors too** (not just new rows): country
  canonicalization at write for every emitted row (v1 only measured
  655; real surface 3,229 — survivor columns are chain-era-stale).
- `country="Remote"` (22) → keep as-is (facet's Remote bucket;
  remoteFlag already true).
- **State untouched** (raw evidence; the gate is a VIEW decision).
- **h1b bands**: unchanged; banded foreign+remote rows measured **0
  today** (v1's "≤32" was the pre-S34-fix population) — csv-v2-spec
  gains the by-design note anyway.
- remoteFlag exemption: measured 0/2,089 rows would be rescued (the
  flag is DERIVED from locations — structural), kept anyway: cheap,
  correct for future feeds, and it IS the keep-class rule.

### 1.3 The export manifest (one source of truth — new)

The exporter writes `ingest/data/workday/{label}.export.json` per
label: `{rows_kept, rows_new, ghosts_dropped, gate_dropped,
gate_excluded_rids?, state_rows}`. Consumers: the e2e audit (kills
the audit-logic-drift failure mode — v1's plan had the audit
re-implement the gate; the S34 lesson is exactly this), the drift
auditor, and the gate-diff ship gate. Stats stop being stdout-only.

### 1.4 Ship gate (row-population cell-diff)

`scripts/s35_gate_diff.py` (run pre/post on the same state):
- LOST rows == the manifest's gate_excluded set (exact per-company
  match, re-measured at rollout)
- CHANGED non-country cells on survivors = 0; GAINED = 0
- Bundle: 10,165 → 8,076 (−2,089 = the manifest sum); 8 labels
  → 0-row cards (list above); company count unchanged (174)
- US-normalization: 3,229 variant strings → "United States"

## 2. Aggregator layering (the sibling absorption)

### 2.1 The measured gap (unchanged from v1, verified)

218 watches = 153 direct + 59 li (20 live + 39 dormant) + 6 gj;
34 li-dormant companies with no gj contract, no direct board (VAVA
dupe → 33). S33's gj yield class proven (17 rows / 4 companies).

### 2.2 Layer design (L2 evidence corrected)

- **L0 own board**: 153 — source of truth.
- **L1 LinkedIn guest**: 59 (unchanged).
- **L2 remote-API aggregators (NEW, FREE)**: remoteok/jobicy/remotive/
  arbeitnow. **Corrected measured yield: ZERO US-geo rows for gap
  companies** (v1's TDengine hit was a substring false-positive —
  "Engine" ⊄ TDengine; the exact-variant matcher re-probe: remoteok
  0, jobicy 3 OKX all non-US-geo, remotive 0, arbeitnow 0). The
  layer is justified as FREE closure coverage (4 HTTP requests/run
  total — the shared-cache pattern) + future-posting catch; it is
  NOT justified by current yield. Note: these 4 sources already
  exist as pipeline modules (ingest/jobsearch/sources/remoteok.py
  etc. — the sibling-port heritage) — the adapter reuses their row
  shapes.
- **L3 gj catch-all (firecrawl)**: tiered expansion (§2.3).

**`custom:rasweep:{key}` adapter**: exact-variant company match (the
gjobs doctrine — NEVER substring), shared run cache (4 fetches/run),
rid = sha1(title|company|loc|source), contracts for the 59 li-class
companies, label `{key}_ra_us_fulltime` (suffix convention ✓).
**Cadence: WEEKLY** (reviewer Q4: feeds rotate on ~weekly horizons;
monthly sampling loses recall; cost ≈ 4 requests + ~1 GHA min —
effectively zero). **Contracts land archive-side** (config.json is
archive→org one-way; org-side edits get pruned by the mirror).
Adapter registration: `_CONTRACT_KINDS`/`_CONTRACT_BOARD_RE` +
variant-namespace validation in gha_board_watch.py + a new lane
workflow shipped by the mirror's forward sync.

### 2.3 gj tiering (final, entity-verified)

Probe (33 credits + Renogy transport validation):
- **REAL → monthly gj lane (2)**: centurygames (2 cards — one
  posting mirrored "Anywhere"+"Remote, OR" — see dedup rule below),
  skyworth (5 cards, Skyworth USA Cypress CA — solid).
- **torras EXCLUDED**: "Oliva Torras USA" (Fort Worth TX, railway
  components) ≠ the TORRAS consumer-electronics entity — the
  all-tokens matcher over-matched; entity verification is now a
  REQUIRED step in the wire recipe.
- **NOISE-WALL → quarterly (5)**: baseus, lianlian, notta, timekettle,
  xgimi.
- **Park (26)**: 25 EMPTY (honest zeros, transport-validated; the
  LCA-signal subset gets quarterly 0→k flip probes from the s34
  factbase cross-check) + torras (entity-excluded). 2+5+26 = 33 ✓.
- **Mirror-dupe dedup rule (gj adapter)**: within one run, collapse
  cards sharing (title, company, via) — the aggregator's posting
  identity; the loc string is its serving variant. (Century Games'
  "Anywhere"/"Remote, OR" mirror = 1 row, not 2.)
- **Budget**: ~405 credits left after this session's ~35; burn
  ≈ 4/wk (weekly lane) + 2/mo (REALs) + ~3/q (quarterly) ≈ 21/mo →
  >19 months runway.
- **Non-determinism**: lane cadence = the rid-union accumulator (a
  posting visible in 1-of-N samples lands and STAYS); second query
  variant deferred (4 weeks of lane data first).

### 2.4 Bundle company-keying (reviewer-corrected: no id migration)

- **Keep `uid = {cid}:{rid}` STABLE** (cid = label, as today) — the
  UI persists marks (localStorage `job-explorer-marks`, keyed by job
  id) and company-filter selections (companyId set); changing ids
  orphans all persisted user data (the P0-2 finding).
- **ADD `companyKey`** to bundle companies + rows: normalized company
  slug (config `company` lowercased, `\W+`→"-", parentheticals
  stripped: "VAVA (Sunvalley Group)" → "vava"). The UI gains an
  OPTIONAL grouping/filter dimension (companies facet can offer
  "group by companyKey") — no breaking change, ids stable.
- Dual-watched companies already exist (renogy/eve/govee/jackery/
  jinkosolar: li or gj + gj) — companyKey surfaces the merge without
  forcing it.
- Cross-source dupe check in the e2e audit: (title+company+loc)
  collisions across labels of one companyKey → counted; if >0
  materialize → a dedup rule next round (richest descriptionLength
  wins).

## 3. Drift alerting (the robustness directive)

### 3.1 The gap (validated by TODAY's live event)

LI #7 (the dispatched full-refresh): 3 boards hit 429 walls;
deferred-retry healed 2 (temu, zepp); **otterai failed both passes**
→ red run. The red icon scrolls away with the next green run — no
durable, cross-run alert exists. That's the class to cover.

### 3.2 Design — `scripts/drift_alert.py`

Runs as a step in csv-export.yml (already has workflow_dispatch),
**BEFORE the checkpoint step** (so baseline/manifest updates get
committed); **B2 (round-2)**: the checkpoint's /tmp RESCUE SET (not
just git pathspecs — the reset --hard wipes unrescued files) must
gain `ingest/data/board_watch/drift_baseline.json`,
`ingest/data/board_watch/*.runs.jsonl`, and
`ingest/data/workday/*.export.json`, re-applied after reset (the
build_public_mirror.sh:117-124 pattern). Manifest commit wiring
lands with rollout step 2, not step 3.

**Durable evidence sources (reviewer-corrected):**
- **Per-board run verdicts**: `run_watch` appends one line per run to
  `ingest/data/board_watch/{label}.runs.jsonl` ({ts, verdict}) —
  **B1 (round-2)**: the lane workflows' checkpoint rescue globs
  (`.state.jsonl|.newposts.jsonl|.alerts.log|.legs.json|.reposts.jsonl`)
  MUST gain `|.runs.jsonl` in ALL ~6 lane workflows, else reset --hard
  discards the ledger append after the first commit (the durability
  failure this design exists to prevent). WATCH_RESULTS_JSON
  (GITHUB_ENV only) becomes redundant for audits.
- **Row counts**: state files + the new export manifests.
- **Freshness**: state `max(last_seen)` (the e2e audit's instrument;
  legs.json has no last-success field — its `date` is attempt-day).
- **Cadence classes**: from config tags (li/weekly/gj/gj_dormant) —
  the ×2 scaling derived, not hardcoded.

**Drift classes (thresholds amended):**

| class | expected | actual | alert when |
|---|---|---|---|
| `board-fail-streak` | verdict complete | runs.jsonl | ≥2 consecutive failed runs (retry already failed once) |
| `row-collapse` | rolling baseline | current rows | drop >60% AND ≥3 rows in one refresh |
| `row-zero` | baseline >0 | 0 | any 0-from-positive |
| `window-decline` | 4-week series | series tail | −50% over 4 weeks (the slow-collapse blind spot) |
| `stale-board` | last_seen < cadence×2 | state last_seen | exceeded |
| `unexported-drift` | manifest identity | manifest + e2e | state_rows ≠ kept + gate_dropped + ghosts |

**Baseline store**: `ingest/data/board_watch/drift_baseline.json`
(mirror-safe: the board_watch tree flows org→archive in the
back-sync — NOT logs/ which the forward rsync --delete wipes).
Append-only per-label series (label → [{date, rows}]) — the
ratchet-down risk is structurally closed (history is retained;
window-decline reads the series, not a mutable scalar). Never-seeded
for never-yielded labels (44 today: 39 li_dormant + 2 gj_dormant
(govee, vava) + 3 untagged (laifen, petkit, rokid) — "no CSV" ≠
drift).

**Alert sink**: GitHub issues (needs `issues: write` on
csv-export.yml — P0-4). One issue per (class × label):
`[drift:{class}] {label}`; dedup via open-issue search; recurrence =
comment append; auto-close on healed measurements. First live run
EXPECTED to surface li-dormant staleness (weekly cadence, last_seen
lag) — calibrate before treating findings as noise. A red drift step
does NOT block the checkpoint (`if: always()`) — the red run + issue
are joint signals.

### 3.3 Acceptance

- Synthetic fixture: fail-streak + row-collapse + heal → issues
  created/deduped/closed (mocked API, hermetic).
- Pins for: verdict-ledger append, threshold math (incl. the 4→1
  ≥3 edge), baseline series append, window-decline.
- The live first run's findings get triaged in the session close.

## 4. Rollout order (behind ship gates)

1. **Refresh fleet** — dispatched (DONE-in-flight; otterai's
   double-fail predates the runs.jsonl ledger — the fail-streak
   class gets its first REAL test on the next occurrence; the
   staleness/row classes work day-1).
2. **A′ gate** — manifest + row filter + normalization → tests →
   local re-export → `s35_gate_diff.py` PASS → gate-aware e2e → UI.
3. **Drift alerting** — runs.jsonl ledger (driver change) +
   drift_alert.py + workflow wiring (issues: write, step order,
   checkpoint pathspecs) → tests → first live audit.
4. **Aggregators** — rasweep adapter (exact matcher) + 59 contracts
   (archive-side) + weekly lane; gj contracts (2 REAL monthly + 3
   quarterly + LCA-subset quarterly) + mirror-dupe dedup → local
   verification → mirror → GHA → bundle companyKey → export →
   audit → UI.
5. Final: e2e, suite, docs (DECISIONS, KB, HANDOFF, PLAN), backups.

## 5. Round-2 review questions

1. Is the runs.jsonl + manifest + baseline-series trio sufficient as
   the drift data model, or is a 4th artifact needed?
2. The A′ gate pre-skip: any interaction with the ghosts/pending
   accounting that would corrupt the manifest identity?
3. companyKey slug rule (`\W+`→"-", parenthetical strip, lowercase):
   collisions expected? (e.g. "Anker (US)" → "anker" vs a future
   plain "Anker" — fine, that's the merge; "BeOne Medicines" vs
   "BeOne"?)
4. gj quarterly lane: a new workflow (gj-quarterly-watch.yml, cron
   "55 10 1 */3 *") vs folding into the dormant monthly lane with
   tag-driven cadence — which is cleaner given the 6-lane
   concurrency design?
