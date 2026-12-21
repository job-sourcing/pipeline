# S41 Distillations — fleet acceleration + the adhoc company-test pattern

*From the 2026-10-21 session (the 4th fresh sandbox in 3 days; restored
from git each time — the loop works).*

## D-S41-1: The S35 new-artifact rule is now 3x-recurring — make it a reflex

The org repo's runtime lanes write artifact files org-side. The mirror's
forward rsync `--delete` wipes ANY org-side path the archive lacks,
unless a copy-back handler exists BEFORE the rsync. Three recurrences:
S35 (2 lanes), S37 (a workflow), S38 (export manifests), and now S41
(the adhoc results — wiped ~10 min after landing, caught only because I
probed the contents API right after the mirror).

**The rule to encode as reflex**: a new lane's output path and its mirror
back-sync handler ship in the SAME change — the lane is not "landed"
until `build_public_mirror.sh` has a `[ -d "$DEST/<path>" ]` handler for
it. When writing a new lane, write the artifact-path line and the mirror
handler line together. Cheap verification after any mirror that follows
a first-of-its-kind lane run: `curl contents/<path>` immediately.

## D-S41-2: The fleet-split pattern (matrix shards over serial loops)

The S12 doctrine ("ONE run processes ALL watches — the loop lives in the
script") was right at 9 watches and silently degraded at 283: a 19-37min
serial lane burning 1 of 20 free concurrent runners while 19 sat idle.
The user's directive — "queue slow / cross-day unacceptable / leverage
every compute + IP" — is answerable with GHA mechanics alone:

1. `--shard I/N` on the runner script: filter the work list by
   `index % N == I` AFTER the existing tag filters (before --label).
   Parse via a fail-loud `_parse_shard` helper (a typo'd dispatch input
   must exit 2, never silently run a wrong subset).
2. A tiny setup job emits the matrix JSON (`outputs.matrix`), so cron
   fans out to all N while a manual dispatch with `shard_index` re-runs
   (or re-triggers) exactly one.
3. `concurrency.group` MUST move to job level and include
   `${{ matrix.shard }}` — the old workflow-level single group would
   serialize the matrix siblings and you'd get 6 jobs running one after
   another (the exact bug class that defeats the split).
4. Self-retrigger steps must propagate the shard input (a backlog leg
   re-dispatches its OWN shard, not the whole fan-out).
5. Chained follow-on lanes (csv-export etc.): gate to `matrix.shard == '0'`.
6. Push races across shards: the touch-only + fetch-reset-cp-push×3
   checkpoint pattern holds (shards write DISJOINT files by
   construction); artifacts+collector is the cleaner alternative if
   shards ever share files.
7. IP diversification is free: each matrix job = its own ephemeral Azure
   runner IP. N shards = N distinct egress IPs concurrently — the
   per-IP rate-limit pressure DROPS as you scale out, the opposite of
   threading inside one runner.

Same doctrine, second application: cadence. A weekly lane with a
seed-envelope union mechanism becomes a DAILY lane by adding crons with
`--skip <burners>` (firecrawl-gated sources) — freshness 7d → 1d at ~0
credit cost. The union dedups; the runtime headroom absorbs it.

## D-S41-3: Region/level classifiers — gate on state context, never city names

The adhoc region classifier tagged Antioch TN, Dublin OH, Newark NJ,
Brentwood TN, Richmond KY as "SF Bay Area" — every Bay Area city name
collides with out-of-state cities. Two lessons:

1. A city-name match is NOT region evidence without state context: gate
   on CA/California in the same loc string, EXCEPT a short list of
   US-unambiguous names (san jose, palo alto, silicon valley...). The
   collision names (dublin, richmond, newark, antioch, brentwood,
   lafayette) stay CA-gated forever.
2. Brand-in-title ≠ employer: licensed-store postings ("Starbucks
   Supervisor at Target/Safeway/EKU") carry the brand in the title but
   the host retailer is the employer — bucket them with the hourly tier
   (supervisor/team leader/team member/food service), and gate the
   company-match on the company FIELD first, title only as fallback.

## D-S41-4: The adhoc company-test pattern (reusable)

A parameterized single-company probe lane (dispatch `?company=`): N
aggregator adapters with the company as keyword (US-wide, client-side
region filter) + an ATS-direct probe matrix (endpoint candidates tried
in order, HTTP codes recorded as evidence — Phenom self-serve endpoints
are widget-auth-gated A:403/B:401/C:404; the direct read needs the site's
refNum/session, future work). Output: `<company>.json` + report.md with
the user's cut head-lined (corp ∧ (region ∨ remote)), composition
tables, per-source coverage (including the geo-blocks: careerjet 403s
on Azure US egress — an expected, documented lane failure), and an
honest interpretation section. The first run's value is as much the
coverage measurement as the rows themselves.

## S41-2 additions (2026-10-21 — the refetch + two-engine session)

**The multi-writer state-plumbing doctrine (the F6/F7 class — the
session's biggest catch).** Before adding ANY concurrent writer to a
git-committed artifact directory, audit the two state machines that
touch it: (a) every lane's checkpoint step — a dir-level
snapshot→reset-hard→restore DELETES whatever other lanes pushed during
the run (file-level PATHS + existence-guarded `git add` loops are the
fix; `git add` on a run-1-legit-missing pathspec exits 128 under
set -e and kills the checkpoint); (b) the mirror script — a
newest-wins gate keyed on ONE file's ran_at silently skips the whole
copy loop while the forward `rsync --delete` wipes the org side
(unconditional union-merge by stable key is the fix for both-sided
append writers). This class has now fired 4× in repo history; the
reviewer caught it BEFORE it churned this time — adversarial review of
state plumbing > review of the clever parts.

**Key selection for cross-run caches**: never key on anything with a
mutable basis (row-hash ids embedding `posted`; auto-increment ids).
(source, url) — the row's transport-independent identity — is the
stable key for refetch caches; keep the unstable id as a secondary
alias. Verify empirically: "zero target rows lack the key" was the
test that settled it.

**4xx-terminal vs 5xx-transient cache semantics**: a recorded 403/404/
410/418 is an ANSWER (mark terminal, never re-attempt from that
transport); only network/5xx errors retry. Without this the leg budget
re-burns on every 403 wall every run (measured: 130 jooble 403s/leg).
A newer-transport retry (e.g. a paid relay later) overrides via a
newer `fetched_at`.

**The registry pattern for sweep engines** (the standardization that
made the two stress strategies cheap): an engine is
registry-configurable when a NEW corpus dimension = a data entry
(queries + gate patterns + artifact slugs + locked-endpoint
declarations) + a pins battery — zero engine-code changes, and the
default family stays bit-identical (pinned). Honest-0 measurement
beats silent parameterization: endpoints hardcoded to family-A URLs
get DECLARED `locked_endpoint` and skipped for family B, so "0 rows
from muse" is a fact about muse, not a misconfiguration.

**Evidence-tiered classification for head-lining**: when a filter has
tiers of evidence (company∨title vs desc-substring), the WEAKEST tier
always leaks ("isn't just plumbing" metaphors; "SaaS serving
construction verticals") — keep weak-tier hits as labeled evidence,
gate the head-line on the strong tiers only. Also: boundary-match
(\b) kills the lexical FP class (Doordash/Windows); semantic FPs
(a product literally named Paint) are irreducible lexically — label
and review.

**Geo filters are per-API dialects**: adzuna's `where=` geocoder is
CITY-shaped (region strings return 0); jooble/careerjet/indeed take
region forms; the remote/index sources need client-side gates. Probe
first, then encode the dialect as a per-source override in the
registry — never one location string for all sources.

**The consult-hook pattern for enriching a production pipeline**:
don't write a bundle-surgery regrade script for evidence enrichment —
write an append-only cache + a read-only consult at the natural
re-processing point (the daily sweep's seed union re-runs the archive
rows anyway). The bundle stays single-writer; the queue closes by
VERDICT, continuously, with an audit tag (descriptionSource) for every
enriched row.
