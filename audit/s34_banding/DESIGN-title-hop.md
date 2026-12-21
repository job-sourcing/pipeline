# S34 Design Round — H-1B Banding: Shadowing Fix + the Title-Hop Residual Verdict

> Status: v2 (post S34-a peer review, amendments applied). Review
> verdicts: shadowing fix APPROVE; title-hop verdict APPROVE-
> WITH-AMENDMENTS (all applied in this v2).
> Evidence base: `audit/s34_banding/factbase.txt` + `factbase.json`
> (pre-fix measurement) + `scripts/s34_shadow_quant.py` (287-row
> shadow measurement incl. OpenAI) + live debug transcripts
> (bytedance pools) + S34-a review's independent pre→post diff
> (1,525 banded rows, 0 changed, +287 gains).
> Author: main agent (S34). Reviewer: sub-agent (S34-a).

## 0. Context (one screen)

The CSV v2 contract's #44–#49 columns band every US row with an
H-1B/LCA wage distribution from the company's own DOL filings
(`scripts/board_dump.py::_derive_h1b_columns`, pools built by
`_load_h1b_bands`). Matching is PRECISION-FIRST: token-subset pools
(`S ⊆ P`), role-block suppression, level-stripped pool keys (D-S26-3),
`n ≥ 3` gate, honest-empty on any miss. Carried since S27: a "title-hop
family" of companies (beone/canadiansolar/sungrow class) where LCA
titles are comma-phrases/different-role names and 0 rows band despite
LCA data existing — the S34 round was scoped to decide this.

## 1. What the fact base measured (pre-fix)

Run `python3 scripts/s34_banding_factbase.py` (evidence committed):

| Fact | Number |
|---|---|
| companies w/ US rows + LCA extract | 117 |
| 0-banded ("anomaly") companies | 53 |
| partially-banded companies | 35 |
| anomaly-company unbanded rows, class A (no subset candidate) | 826 |
| class B (candidates all below n≥3 gate) | 24 |
| class D (posting title < 2 tokens) | 42 |
| **shadowed rows (passable candidate exists, buggy best dies at gate)** | **287 across 12 companies** |
| class C (role-blocked candidates only) | 0 (measured) |
| R1 subset-swap relaxation yield | 0 rows |
| R2 one-token strong-pool relaxation yield | 0 rows |
| R3 crude role-family join yield | 64 rows (10 companies) — sample shows misattribution |
| R4 near-subset (≤1 pool-extra token) yield | 9 rows — **all measured examples are misattributions** |
| R5 posting-title scrub yield | 21 rows — reanalysis: the gain was the shadowing bug, not scrubbing |

### 1.1 The shadowing bug (found while building the fact base)

`_derive_h1b_columns` ranked candidates by domain conditioning BEFORE
the `n ≥ 3` gate. A hyper-specific 1-filing pool (e.g.
`{research, scientist, tech}` ×1, from the single LCA filing
"Research Scientist - Tech Lead") outranked the honest population
(`{research, scientist}` ×84) and then died at the gate → the row
shipped honest-empty. Live examples (bytedance):

- "Research Scientist (Seed Model - Speech)" — was empty; pool
  {research, scientist} ×84 existed all along
- "Software Engineer - Search & Vector Database Infrastructure" — was
  empty; {engineer, software} ×447 existed all along
- nvidia 99 rows, bytedance 132, netflix 29, anthropic 6, omnivision 7,
  fuyao 5, gotion 3, openai 2, + 4 singles = 287 (the 285→287 delta:
  OpenAI's 2 rows were invisible to the first measurement because it
  passed company="" — disabling the MTS house-title unwrap; fixed in
  the measurement scripts, S34-a finding 3)

### 1.2 The fix (implemented, tests green, pushed f4246945)

Rank only among **gate-passable** candidates (`all ≥ 3` OR
primary-state pool ≥ 3); same rank key; same state-hop. Proof of
strict additivity: for any currently-banded row, its `best` is
passable by definition, and removing non-passable candidates cannot
displace a max that remains in the set → all existing bands unchanged;
only shadowed-empty rows gain a band. Regression tests:
`test_shadowed_pool_no_longer_kills_the_band`,
`test_shadowing_fix_is_strictly_additive_for_banded_rows`,
`test_no_passable_candidate_stays_honestly_empty`,
`test_state_passable_pool_survives_all_state_below_gate`.

## 2. The design decision: the title-hop residual verdict

**D-S34-1 (proposed): stay precision-first for the title-hop class;
reject role-family bucketing on measured misattribution evidence;
keep the per-company house-title transform path open under a strict
evidence criterion.**

### 2.1 The argument (evidence-first)

1. **The yield is tiny and the wrongness is real.** The residual
   (~826 class-A rows) needs a JOIN RELAXATION to band. The measured
   relaxations yield: R1 0, R2 0, R3 64, R4 9. Inspecting R4's 9 rows:
   ALL are misattributions (Failure Analysis Engineer banded from the
   Software Engineer pool ×20; SRE Engineer from the Mechanical
   Engineer pool ×5). R3's 64 include "HR Business Partner" → 'data'
   family (via "business") and BD specialists → SWE pool ×30. A wrong
   wage band presented as DOL evidence is worse than an honest blank:
   the blank is auditable ("no join"), the misattribution is silent.
2. **The class-A population is structurally unrecoverable, not a bug.**
   The dominant sub-shapes: (a) employers whose US LCA footprint is
   1–2 filings per pool (pool never reaches n ≥ 3 — the gate is the
   honesty floor, D-S26-3); (b) employers whose LCA house titles are
   manager/director-level comma-phrases while postings are IC titles
   (anker "Key Account Manager" vs "Client Management Pre and Post
   Sales Director") — these are DIFFERENT populations, banding one
   from the other is exactly the misattribution class; (c) small US
   offices where the LCA extract has <3 pool-eligible filings at all.
3. **The role-family idea fails its own precision test.** For a family
   pool to be honest, the family must be a single wage population. At
   the anomaly companies the "family" pools are catch-alls (Anker's
   {engineer, software} ×20 as the bucket for Failure Analysis /
   System / Security Test engineers — three different comp
   populations). Cross-company evidence (bytedance) shows
   family-internal wage spread is large: Research Scientist ×84 vs
   Software Engineer ×447 have visibly different distributions — and
   they are the CLEAN case; the anomaly companies' pools are dirtier.
4. **The UI consumer.** The band's job (csv-v2 spec) is "the company's
   own certified-wage evidence for THIS posting's role." A family-band
   would answer a different question ("what does this company pay
   engineers-ish roles") — if that question is wanted, it should be a
   NEW explicit column with its own basis tag, not a silent loosening
   of h1bFilings/h1bWageP*.
5. **What remains honest and cheap:** the house-title transform path
   (`_H1B_HOUSE_TITLE_TRANSFORMS`, the OpenAI "Member of X Staff"
   pattern). Criterion for adding a company: a live-evidence artifact
   showing the LCA wrapper ⇄ posting-title mapping is a KNOWN
   translation (multiple filings + postings agreeing), same epistemic
   standard as the LinkedIn variants registry, PLUS a transform-
   coverage report (share of the company's LCA filings the regex
   actually matches — a partial wrapper silently fragments pools;
   S34-a review refinement). No current candidate passes the evidence
   bar: canadiansolar's pools are all 1-filing (gate blocks regardless);
   beone has ×4/×3 pools but they are a director/comma-phrase clinical
   population with no posting-agreeing translation (S34-a finding 7
   correction — beone is NOT <3-filing, it is no-known-translation).
   MEASUREMENT RULE (S34-a finding 3): any yield-measurement script
   must pass the watch-config company so house-title transforms
   apply.

### 2.2 What this decision changes

- `board_dump.py`: shadowing fix ONLY (already landed, §1.2).
- Documentation: csv-v2 spec §h1b + this file + DECISIONS entry —
  the title-hop class is declared MEASURED-and-CLOSED as honest-empty
  (not "TODO banding"), with the fact base as the audit artifact.
- The e2e audit's §7 anomaly note stays as a HEALTH metric (companies
  with LCA data but 0 banded rows should shrink by the shadow-fix
  cohort and then be stable — drifting UP = new house-title pattern
  worth investigating).
- Future rounds: any new banding capability must come with (a) a
  factbase-style measured yield, (b) a misattribution audit of the
  gained rows, (c) an explicit new basis tag if the join semantics
  change — never a silent loosening.

### 2.3 Rollout (D3) — amended per S34-a review

1. Suite green (1,717 baseline + 5 new = expected 1,722).
2. Mirror-sync the fixed `board_dump.py` to the org runtime repo
   (verified: the mirror runs the PRE-fix md5 — this is a real
   change).
3. Dispatch one csv-export run (the exporter re-bands ALL rows from
   local LCA extracts — D-S26-2) → the ~287 shadowed rows gain bands
   in CSVs (concentrated in PARTIAL-band companies: bytedance 132,
   nvidia 99, netflix 29, …).
4. **Cell-diff gate (S34-a P1 finding 2):** run
   `python3 scripts/s34_band_diff.py 'git:<pre-export-rev>'
   /home/z/pipeline-mirror/ingest/data/workday --floor 280` — MUST
   report CHANGED=0, LOST=0, GAINED≥280; artifact committed to
   `audit/s34_banding/band_diff.txt`. FAIL = stop and diagnose.
5. Re-run `s26_e2e_audit.py` — expect **§7 anomalies 53 → 52**
   (joyson flips to banded; the other gains land in partial companies
   and do NOT flip anomaly status — S34-a finding 1 corrected
   expectation), 0 violations elsewhere; bundle row count unchanged
   (bands fill cells, add no rows).
6. `scripts/s34_shadow_quant.py` post-export invariant = 0 shadowed.
7. UI refresh (bundle rsync + job-explorer commit).
8. HANDOFF/PLAN/DECISIONS/worklog updates + backup tarball.

## 3. Alternatives considered and rejected

- **B (guarded family tier):** new matchBasis "family" for
  unambiguous single-family postings. Rejected: yield after the
  ambiguity guard ≈ 30–40 rows globally; complexity (a second pool
  universe, new spec enums, UI filtering semantics) is disproportionate;
  and the family pools at exactly the target companies are the
  catch-all-shaped ones (point 2.1-3).
- **C (aggregate cross-company family bands):** band from the
  cross-company LCA pool for the SOC family. Rejected: violates the
  "company's own filings" contract basis; SOC-level data already
  exists publicly (BLS OES) — different product, not this column.
- **D (drop the n≥3 gate for state pools):** rejected — 1–2-filing
  "bands" are single wages, not distributions (INV-10's rationale);
  the gate is the honesty floor.

## 4. Review questions (S34-a — answered)

1. Additivity: PROVEN (analytic + 1,525-row empirical diff, 0 changed).
2. Taxonomy: near-exhaustive; shadow class was folded into B's
   "else"; state-hop-only misses cannot exist (states ⊆ all by
   loader construction).
3. Role-family rejection: CONFIRMED — reviewer's independent guarded
   variant yields 42 rows, samples still misattributed.
4. House-title criterion: right bar + coverage-report refinement
   (applied §2.1-5).
5. Rollout hazards: wrong 44±2 expectation corrected (§2.3-5);
   cell-diff gate added (§2.3-4).
6. Test gaps: state-passable phantom fixed (hand-built pools dict),
   role-block × passable test added, suite 1,722.

v1's §4 review questions are retained above (answered); the design
content is final pending the post-rollout verification artifacts.

## 5. Known residuals (pre-existing, out of S34 scope — recorded for
future rounds)

- 32 non-US rows currently carry H-1B bands while the spec says the
  columns describe US postings' bands (S34-a finding 8) — decide: drop
  or spec-amend.
- The exporter re-bands from the CSV title while `board_dump` finish
  re-bands from the DETAIL title — a seam that can disagree on
  drifted rows (1 observed at nvidia; additivity verified on BOTH
  views, so no correctness issue for the S34 fix itself).
