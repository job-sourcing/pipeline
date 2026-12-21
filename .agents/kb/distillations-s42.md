# distillations-s42 — know-how from the S42 round (2026-10-22)

> Round scope: the JD-refetch flip verification + family
> parameterization, the DMM coverage closure (HK careerjet legs), and
> the industry all-US sweep v2. Generalized, recurring-value items
> only — session specifics live in worklog/PLAN.

## 1. This sandbox REAPS background processes between idle windows

Detached processes (`setsid`/`nohup`/double-fork) die silently when no
bash call happens for a while (a long sub-agent Task call with zero
bash activity killed a running leg twice; even `&`-launched wrappers
vanish with empty logs). **The reliable protocol for any local run
longer than ~2 minutes: FOREGROUND CHUNKS.** For sweeps:
`--skip <everything-but-this-chunk>` → `timeout 560 python3 …` (under
the 10-min bash ceiling) → commit → next chunk. The seed-union
semantics (role_sweep `--seed-envelope`; the industry `_seed_prior`)
make chunks ACCUMULATE — each chunk reads the last chunk's artifact as
input, so a chunked leg converges to the same result as one long run.
Never assume a killed process left evidence: PYTHONUNBUFFERED=1 +
a wrapper that echoes `$?` distinguishes "reaped" (no exit line) from
"crashed" (exit line + traceback).

## 2. HK-only transports need a SEED-UNION CARRIER in their engine

careerjet IP-allowlists only the HK sandbox egress; every GHA/Azure
re-run 403s it. Any engine whose artifact gets REGENERATED (RMW) by
another egress will WIPE the HK rows on each cycle — the artifact is
only as durable as its most-restricted transport. Fix pattern (now in
BOTH the role families and the industry engine): union the prior
artifact's kept rows as inputs before dedupe, staleness-bounded (60d),
with a GENERATION bound for dateless rows (≤2 carries — a museum row
must be re-sighted to re-enter) and identity fields persisted in the
kept schema (`srcMode` — re-classification must not silently change a
row's fetcher origin). Evidence: the Azure-sim leg kept 3,654 careerjet
rows via seed that a plain re-run would have zeroed.

## 3. Fixtures must not depend on live-repo state or wall-clock windows

Two pins rotted in 24h for the same root cause — the precondition was
ENVIRONMENTAL, not asserted:
- the absent-seed pin pointed at the real `roles-dmm.json` (absent when
  written; the lane landed it the next day) → pins must CREATE their
  absent state (point at the tmp env).
- the row-collapse pin hardcoded dates inside a 7d rolling window
  (aged out overnight) → date-window pins generate dates RELATIVE to
  today.
Audit for this class whenever a green suite fails after a *data* event
(a lane landing, a date rollover) rather than a code change.

## 4. The org mirror's secret-scanner is a HARD push gate

Any file with an inline GitHub PAT (even a throwaway `tmp_*.py` probe
script committed by accident) rejects the whole mirror push
(`remote rejected … repository rule violations`). The org must receive
PATs only via repo SECRETS/env. Pattern: repo-checking tools read
`GITHUB_PAT` from env/.env (see `scripts/lane_check.py`) — and grep any
new script for `ghp_`/`glpat-` before `git add -A`.

## 5. Testing code whose main() REBINDS module globals

`jd_refetch.main()` calls `_set_family()` first thing, which rebinds
BUNDLE/STATE/REPORT — monkeypatching those globals in a test is
silently clobbered; the test then loads the REAL bundle and starts
LIVE HTTP fetches (looks like a hang). Pattern: stub at the level the
code rebuilds FROM (monkeypatch `jr.REPO` to a fake tree with the
paths laid out) — the pin then exercises the real main() end-to-end.
Related: family switches must rebind EXPLICITLY (idempotent +
reversible) — an `elif family != "pm": raise` leaves dmm paths sticky.

## 6. A zero-yield on a walled source is a BLOCK, never "ok:0"

jobspy swallows HTTP 403s and returns an EMPTY dataframe — the fetcher
looks successful. For sources with a MEASURED wall (ziprecruiter:
403 'use a proxy'; glassdoor: ZenRows 402), a zero-yield verdict must
say `blocked:no-yield(403)` — "ok:0" reads as "no jobs exist on this
source", a false measurement. Same doctrine as
`skipped:pm-hardcoded`: the verdict string IS the instrument's
honesty. These verdicts auto-reopen the channel the day a transport
clears (firecrawl re-arm, ZenRows credits) with zero code changes.

## 7. Self-retrigger predicates: "nothing to do" = complete

`done = fetched and remaining == 0` made an EMPTY todo report
'pending' (fetched=0 falsifies `and`) — the lane re-dispatched to the
daily cap forever on a drained queue. Any backlog-driven chain must
define done as "the queue is empty" (`remaining == 0`), not "work was
performed" — and the pin must DRIVE the real main() (red-checked:
with the old semantics it fails).

## 8. The 45-min yml timeout is a GREEN-ZERO trap for big fetch runs

An engine that writes outputs ONLY at the end + a lane timeout = the
run dies mid-fetch with zero artifacts and reports GREEN (nothing to
fail). Any lane whose fetch budget can exceed its timeout needs (a)
a `--budget-seconds` guard that stops fetching and still writes
(`skipped:budget` verdicts — outputs ALWAYS written), and (b) per-run
timeout headroom sized to the budget, not the happy path. Design-stage
review question: "what does the artifact look like if this run takes
2× the expected time?"

## 9. YAML-lint ≠ bash-lint: `bash -n` every lane run block

A `done` mistyped as `fi` inside a checkpoint loop shipped GREEN
through yaml.safe_load validation, the full pin battery, and the mirror
— and killed the lane at runtime (bash parse error at the git-add
loop; the leg's fetch work rescued only in runner-ephemeral /tmp =
lost). **bash -n parses any run block in milliseconds without
executing it** — the shipped pin lints EVERY workflow's run block
(test_s42_industry.py::test_all_lane_yml_run_blocks_are_valid_bash).
Any new lane or hand-edited yml gets this for free at test time.
Corollary: a checkpoint step's rescue scope is /tmp on the runner —
work not pushed to git within the run is GONE; treat a red checkpoint
as data loss, not a build failure.

## 10. The S35 rule, 5th occurrence — the one I caused while documenting it

Run 10 committed the NEW dmm state/report twins to the org; my next
mirror's forward `rsync --delete` WIPED them within the hour — the
archive tree never carried the paths, so "the round-trip preserves
them" was false reasoning: **the mirror preserves only what the
ARCHIVE side carries at rsync time.** The reviewer's F2 said exactly
this ("deleted org-side by the forward rsync --delete on the first
mirror run") and I folded only the FILES-list half, mentally
dismissing the mirror half. The rule, restated for the 5th time:

> ANY new lane-written artifact path needs, IN THE SAME CHANGE: the
> lane checkpoint FILES entry, the .gitignore exception, AND the
> mirror back-sync handler (glob-shaped so family/pattern twins are
> covered automatically).

The shipped fix is family-generic (glob `jd_refetch*_{state,report}`),
so the 6th occurrence would require an entirely new path class. The
handler-committed files make the archive carry the paths → the round
trip becomes truly preserving.
