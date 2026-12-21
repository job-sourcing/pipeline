# Distillations — S40 (the fold round; 3 sessions, 2 aborted)

## 1. The two-strikes dispatch rule (the sub-agent context-death endgame)

MIDB1 (93 midtail companies) killed 3 dispatches despite the S38/S39
lessons (pre-digested slices, one slice per agent). The fix was not a
4th dispatch: **classify the slice yourself**. You already hold the
wave conventions, the digest context, and the merge-hygiene notes — the
dispatch overhead buys nothing on a slice that dense/ambiguous.

- 2 deaths → re-split ONE more time (S38/S39 pattern, works on big
  slices). 3 deaths → stop dispatching, do it yourself. The per-agent
  briefing cost is real; after 2 failed attempts you've paid it twice
  for zero output.
- Owner-call rule from this round: when the orchestrator's analysis of
  a specific company keeps getting interrupted (watchdog on certain
  names), SKIP it per owner directive — mark UNKNOWN, keep moving.
  One company is never worth the session.

## 2. The display-mangling trap (tool output is not the file)

The Bash tool's display **eats `[m`-style sequences** — a file can be
byte-perfect (`del by_key[merge_into]`) while the displayed line shows
`del by_keyerge_into]`. Copying "what you saw" into a replace pattern
then FAILS, and worse: you may patch a phantom bug into the file.

- Before any pattern-replace against displayed text, re-read the exact
  source (Read tool / python one-liner) — never trust a copied string
  that contains `[` + a letter.
- Prefer line-number surgery (python file edit) when the swap text is
  display-suspect.

## 3. The regrade-vs-sweep doctrine (offline folds)

When a rules change (new seeds/tokens) must reach production and a
full re-sweep is expensive: **regrade the existing bundle offline**,
then let the next scheduled lane validate E2E. This delivered the S40
fold's production value same-session (5,026 → 4,256 / pending 54% →
17.6%) with zero quota burn.

Hard-won sub-rules:
- **Preserve `ran_at`, add `regenerated_at`.** Every newest-wins sync
  guard compares timestamps; if the regrade bumps ran_at it lies about
  provenance, and if it preserves ran_at the stale org copy TIES and
  clobbers. The mirror guards must take max(ran_at, regenerated_at).
- **Never "regenerate" cumulative artifacts.** Drop-CSVs are
  read+append; closure ledgers (first_seen/weeks_present) carry
  verbatim; process counters (dedup_merges) are underivable — carry
  them. "Regenerate from current rows" silently destroys history.
- **Declare the lane the authority.** The bundle desc is truncated
  (4,000); the sweep grades full text — long rows may grade differently
  live. State the delta surface (338 rows) instead of pretending
  equivalence.

## 4. Adversarial reviews must RUN the grader, not read the design

The S40-R1 review's most material findings came from in-memory
simulations (run the amended sector_verdict over the actual 2,556
pending rows): the bank rules reproduced only 13% of the wave's
verdicts because they never read the JD evidence the wave used; a
spec'd pin was unimplementable; the STAFF regex matched 77/234 rows.
**Prose review found none of these.** Instructions to reviewers: verify
claimed outcomes by executing the changed code against real data, and
report a fidelity number (measured X/Y rows reproduce).

## 5. Seed-space semantics (slug vs display vs normalized)

Three identity spaces for the same employer and they do NOT
inter-operate:
- bundle companyKey slugs (`teksystems`) — what seed sets must match
  via an identity function (`seed_hit`, both-forms);
- display names ("TEKsystems, Inc") — what brand REGEXES see;
- `company_seed_key` normalization (strips legal suffixes: "Zip Co
  Limited" → `zip`) — creates cross-variant precedence: a variant key
  can silently inherit another list's verdict.
Conflict detection must run on the NORMALIZED equivalence (zip ≡
zip-co-limited), not exact keys. Identical titles under two variant
keys must never grade oppositely (tp-link vs tp-link-usa-corp) —
resolve variants to one verdict before folding.

## 6. Rows are the unit of account (the OEM doctrine)

Company-level sector calls conflicted across waves (dell TECH vs
INDUSTRIAL) because waves used different company definitions. The
corpus-consistent rule: **grade by the observed row evidence** — an
OEM whose posted PM rows are software roles seeds TECH (its
physical-goods rows are still caught by the title gates upstream —
double safety), an OEM whose rows are physical/brand PM seeds NONTECH
with division rescues for observed software lines. Same principle for
"hardware vs software": what matters is what the ROWS are.

## 7. Sandbox-reset economics (git is the disk, proven again)

3 resets in 2 days; ZERO work lost because: every artifact committed
at the moment of creation (the triage findings lived in the UI repo
before the sandbox died with them), the extract inputs re-derivable
from committed data (the slice re-generated in minutes from the
bundle + the two committed findings files), and the blobless clone is
the ONLY viable restore path for a >10GiB-history repo (full clone
times out). Commit wave artifacts to BOTH repos immediately — the
surviving copy is whichever repo you weren't standing in when the
sandbox died.
