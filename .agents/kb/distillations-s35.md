# distillations-s35.md — S35 know-how (recurring patterns)

> **Session:** S35 (2026-10-14) — the product-decision round: country
> gate, drift alerting, layered aggregators. The generalized lessons
> that will recur.

## 1. The case-sensitivity measurement trap (country/enum classes)

Measuring "how many rows have country=X" with case-SENSITIVE matching
silently misclassifies variant spellings as the complement class —
S35's v1 design measured 2,652 "foreign" rows that were really 2,089
+ 655 lowercase-US variants, and the error was EXACTLY the bug the
design claimed to have fixed in the S34 fact file. The round-1 review
caught it by re-running the measurement with an alias-aware matcher
and checking the table SUMMED to the total (v1's classes summed to
10,715 vs a 10,165 bundle — a one-line invariant that exposes any
classification bug). **Rule: any class-table measurement must (a) use
the production alias matcher, (b) assert sum(classes) == total, (c)
be independently re-runnable by a reviewer.**

## 2. New runtime artifacts must join EVERY rescue set (the reset-hard wipe)

GHA lane workflows checkpoint with: rescue files to /tmp → `git
reset --hard origin/main` → re-apply → commit. Any NEW file class the
lanes write (S35: `{label}.runs.jsonl`, `drift_baseline.json`,
`{label}_us_fulltime.export.json`) is INVISIBLE to the existing rescue
globs and gets silently discarded from run 2 onward — the artifact
exists in run 1's commit, then "mysteriously" stops updating. The
round-2 review caught exactly this for the drift ledger (B1) and the
baseline/manifests (B2). **Rule: adding a lane-written artifact =
grep every workflow's rescue globs + the mirror's back-sync rsync
list + the checkpoint `git add` pathspecs. Three seams, all must
agree. Also: `logs/` is WIPED by the forward mirror rsync — new
durable artifacts live in `ingest/data/board_watch/` (back-synced) or
another protected tree.**

## 3. Baselines are append-only series, never upserted scalars

A "rolling baseline" stored as a mutable current-value ratchets down
with each degraded-but-green run, hiding slow collapses (−30%/week for
a month = invisible). And a same-day UPSERT is worse: it erases the
day's own max mid-collapse. S35's drift baseline = append-only
[{date, rows}] series; window math (7d-max, 28d-head) reads the
history. **Rule: drift/health baselines are event logs; the analyzer
derives windows, the writer never rewrites history.**

## 4. Entity verification before wiring aggregator contracts

An aggregator card whose company-string CONTAINS the target's name is
not the target: "Engine" ⊄ "TDengine" (substring false positive,
S35's round-1 P0-5) and "Oliva Torras USA" (Fort Worth, railway
components) ≠ the TORRAS consumer-electronics brand (all-tokens
match, S35 round-1 P1-9). **Rule: matcher is EXACT normalized
equality, always; and a human-level entity check (HQ location, business
line, LCA filings) is a REQUIRED wire-recipe step — match mechanics
alone will wire wrong companies.**

## 5. One source of truth for gate logic (manifests beat re-implementation)

The e2e audit re-implemented the export gate with different string
logic (substring vs alias) — the S34 blind-spot class repeating.
S35's fix: the exporter writes per-label manifests
(`{label}_us_fulltime.export.json`) with counts that satisfy a
verifiable identity (state_rows = kept + gate_dropped_survivors +
ghosts_in_state + new + gate_dropped_new + pending +
feed_excluded_state), and every consumer (audit, drift auditor, ship
gate) reads the manifest — nobody re-derives the classification. **Rule:
when two components must agree on a classification, one of them
WRITES it down and the others READ it; shared logic drifts apart,
shared artifacts don't.**

## 6. Id stability vs. derived dimensions (persisted-user-data safety)

The bundle's job `id = {label}:{rid}` is load-bearing for the UI's
localStorage marks and saved filters. Wanting company-level grouping
(company merged from li+gj+ra lanes) by changing the id scheme would
silently orphan every user-saved flag/note/filter. S35's pattern: keep
the id byte-stable, ADD a derived dimension (`companyKey`) the UI may
consume later. **Rule: persisted-user-data keys are frozen contracts;
new analytical dimensions are additive fields, never re-keys.**

## 7. The dispatch-based full refresh (crons are not freshness)

A "daily" cron that brownout-delays 5-9h is not a freshness guarantee.
When the user asks for a full refresh NOW: dispatch every lane via
workflow_dispatch (each lane's own concurrency group serializes
same-lane runs; different lanes run in parallel), and expect the
dispatch itself to surface latent bugs (S35: the CF lane shared the
main group — the queued run got cancelled when the retrigger fired;
the #98 lesson from S32 repeating). **Rule: dispatchability of every
lane is part of the product; each lane owns its concurrency group.**

## 8. Free-API aggregator layering (the zero-cost closure argument)

A source layer with MEASURED zero yield is still worth wiring when
it's free and shared-fetch (4 requests/run total for 59 companies):
it converts "we don't know if postings appear there" into "we know,
weekly, at zero cost" — closure coverage as a product property
(honest-zero doctrine). But the wire decision must state the evidence
basis honestly (zero yield measured) and carry a retirement trigger
(e.g. zero after a quarter → drop cadence). **Rule: wire free layers
for closure, paid layers only for measured yield, and always pin the
re-evaluation date.**
