# Distillations S34 — the banding design round (2026-10-14)

> Generalized know-how from the S34 round: the shadowing bug, the
> measurement-first design protocol, and the ship-time gates. Domain
> specifics live in D-S34-1 + audit/s34_banding/.

## §31. Rank-before-gate is an anti-pattern (the shadowing bug class)

Any selection pipeline of the shape "rank candidates by quality
metric → pick best → validate/gate the winner" silently fails when a
HIGH-RANKED candidate cannot pass the gate: it shadows a
lower-ranked-but-valid candidate and the whole row ships empty. This
bit `_derive_h1b_columns` for months (287 rows across 12 companies
shipped honest-empty while 84-filing pools sat unused — the ranking
key preferred a 3-token 1-filing pool over the 2-token 84-filing
pool, then the n≥3 gate killed it).

**The fix pattern:** filter candidates to gate-PASSABLE first, THEN
rank — same rank key, same downstream logic. This is provably
strictly-additive when (a) the gate is monotone in the candidate (no
candidate passes under one context and fails under another), and (b)
a currently-succeeding row's winner is passable by construction (it
succeeded). State the additivity argument in the docstring; prove it
empirically with a pre/post diff.

**Detection heuristic:** when a matcher/selector ships honest-empty
at scale, run a "phantom candidate" audit before blaming the data:
for each empty row, recompute ALL candidates and check whether ANY
would have passed the final gate. 287/1,812 banded-class rows had a
passable candidate all along — that measurement is one loop, and it
found the bug the "title-hop" design round was about to mis-classify
as an irreducible data problem. (The S27–S33 carry-forward framed
these rows as a design question; measurement reframed 287 of them as
a correctness bug. MEASURE BEFORE DESIGNING.)

## §32. Measurement scripts must mirror production plumbing exactly

The shadow count was 285 in the first measurement and 287 in the
reviewer's — the delta was OpenAI's 2 rows, invisible because the
measurement script called `_load_h1b_bands(company="")` while
production passes the watch-config company (the "" disabled the MTS
house-title unwrap). Any script that measures a production join must
construct the join's inputs EXACTLY as production does (config-sourced
parameters, transforms, normalization) — otherwise it silently
under/over-counts and the error only surfaces when a reviewer
re-derives with different plumbing. Rule: measurement scripts import
the production loader AND the production's parameter-sourcing, or
they measure a fiction.

## §33. The design-round protocol that worked (fact base → verdict)

For "should we relax join X" questions, the sequence that converted
opinion into arithmetic:

1. **Decompose the failure into causal classes** (A no-candidate /
   B below-gate / C blocked / D input-too-generic) — per ROW, not per
   company; companies mix classes.
2. **Measure each candidate relaxation's yield** (R1–R5) on the real
   data — including the ones expected to yield 0 (a measured 0 is
   evidence; a guessed 0 is nothing).
3. **Audit the GAINED rows for misattribution** — the yield number is
   meaningless without reading a sample. (R4 yielded 9 rows; all 9
   were wrong bands. R3's 64 were mostly wrong. The verdict wrote
   itself.)
4. **A null result is a legitimate design outcome** — "stay
   precision-first, document the residual as honest" CLOSED a
   7-session carry-forward. Design rounds do not owe a feature.
5. **Peer-review the decision, not just the code** — the fresh-context
   reviewer re-derived the measurements, caught the wrong rollout
   expectation (the 44±2 that would have read as failure), the
   OpenAI blind spot, and a factual error in the evidence doc. Two
   rounds (review → amend → verify) cost ~2h and de-risked a
   production re-band of 10k rows.

## §34. Ship-time gates for "strictly additive" claims

An analytic additivity proof is necessary but not sufficient — the
rollout must include an EMPIRICAL gate on the real artifacts:

- **Cell-diff gate** (`s34_band_diff.py` pattern): materialize the
  pre-change state (git archive of the data dir), diff only the
  affected columns, assert CHANGED=0, LOST=0, GAINED ≥ predicted
  floor, exit non-zero otherwise, commit the artifact.
- **Prediction discipline:** the gate is only meaningful if the
  expected numbers were written down BEFORE the rollout (per-company
  distribution included — 287 with exact company split matched the
  export to the row).
- **Invariant probe after:** the quant script re-run post-rollout
  must report 0 (the bug class it detects is now structurally
  impossible; any non-zero = regression or staleness).
- Gate the gate: gone-row failures should only fire for rows that
  carried data (ghost-dropped empty rows are the exporter's
  legitimate class — know your downstream's normal behaviors before
  writing a hard gate).

## §35. Mutation-test your tests (phantom-branch detection)

A test named for a branch production can never reach is decoration:
`test_state_passable_pool…` originally built pools via the loader —
which guarantees states ⊆ all — so the state-passable branch of the
fix was UNREACHABLE and the test passed with or without it. The
reviewer caught it by asking "would the test fail if the branch were
deleted?" For defensive branches: hand-build the degenerate input
(states > all) so the branch is genuinely exercised, and verify by
deleting the branch in a /tmp copy that the test fails. Generalized:
for every new test, state the mutation it detects; a test with no
detectable mutation is a phantom.
