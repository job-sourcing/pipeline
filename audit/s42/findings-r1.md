# S42-R1 — adversarial design review of DESIGN-S42 (DMM closure + industry v2)

Reviewer: fresh context (S42-R1), per the S34/S41 protocol. Every number
below was re-derived this session against the live artifacts (python3
against the envelopes/bundles/cache; code read at HEAD 26abdf81).
Context: worklog S41-2 / S41-2-close read; DESIGN-S41 §1/§3 + v2 (F1-F17)
read; kb/distillations-s41.md does NOT exist (checked — nothing to restore
from). The DMM HK leg is in flight in the background of this session.

**Verified-correct in §0** (re-derived, not trusted): jd_cache_hits 85 /
jd_seed_admitted 259 (pm_envelope.json counters); 60 `descriptionSource:
jd_cache` rows, 53/60 flipped (42 jd_strong_marker + 10 jd_weak_x2 + 1
bank_tech_division; 7 still no_sector_evidence); pending 1,555 = 1,312 +
230 + 13; dmm bundle 3,823 = 2,578 + 1,245, seed 2,688/4,222, 9 ok
sources, locked-7, `jd_cache_hits: 0` (measured dmm∩cache = only 2 keys,
both 'ok' but not strictly-longer — the hook IS family-generic, the
design's attribution is right); industry raw 6,837 → 771 kept → 258
head-lined (recomputed exactly; adzuna 150 + indeed 107 + jooble 1;
256 bay_area + 2 remote); li dmm rows = 131; THICK_DESC_FLOOR shipped
(jd_refetch.py:93) with pins (test_s41_jd_refetch.py:250-271).

**One caveat on the live artifacts**: the jd_cache grew DURING this
review (the mirror back-sync at 23:13Z union-merged the org's 19:11Z leg;
cache now 979 entries / 216 ok — not the 609/105 the review brief
expected). All cache-derived numbers below are the 23:2xZ state and are
reproducible from the one-liners cited.

---

## Findings

### F1 (P1, §1.2) — two refetch steps in one lane collide on the
### retrigger env var; the pm backlog can silently stall

Evidence: jd_refetch.py:352-356 writes `JD_REFETCH` / `JD_REFETCH_REMAINING`
to `$GITHUB_ENV`; jd-refetch.yml:65 re-triggers `if: env.JD_REFETCH ==
'pending'`. The design ("a second step runs dmm after it — same lane,
sequential steps") adds a second jd_refetch invocation in the same job.
`$GITHUB_ENV` writes accumulate per-job and the dmm step OVERWRITES the
pm step's keys.

Failure scenario: pm leg returns `pending` (429 direct rows remain
unresolved today — measured), dmm leg returns `complete` → the lane's
retrigger step sees `complete` → no re-dispatch → the pm queue drains at
one leg/day (150 rows) instead of six; with the 2,337-row dmm queue
(F5) the collision reverses (dmm=pending retriggers, pm rides along
harmlessly — the asymmetric case is the silent one).

Amendment: per-family env keys (`JD_REFETCH_PM`, `JD_REFETCH_DMM`,
`JD_REFETCH_REMAINING` per family) and a retrigger predicate of
`pm=='pending' || dmm=='pending'`; keep the date-keyed 6-run cap as-is
(each run now drains 150+150). Pin: a yml-text assertion that both
family env keys are emitted and consumed.

### F2 (P1, §1.2) — the new per-family state/report files have NO
### checkpoint coverage and NO mirror handler: the F6/F7 class again

Evidence: jd-refetch.yml:92 hardcodes
`FILES="... jd_cache.jsonl jd_refetch_state.json jd_refetch_report.md"`;
scripts/build_public_mirror.sh:201-240 back-syncs **only**
`jd_cache.jsonl` (the F6 union-merge); no handler exists for
`jd_refetch_*state.json` / `*_report.md`. The design introduces
`jd_refetch_{family}_state.json` without touching either surface.

Failure scenario (two modes, both broken): (a) if the yml FILES list is
not extended, the dmm state/report are runner-ephemeral — never committed
org-side, so the F1 attrition ledger (jd_refetch.py:344-350) runs with
`prev_state = {}` forever for dmm: `pending attrition` is silently
`None` every leg; (b) if the FILES list IS extended but the mirror is
not, the file is committed org-side and the next mirror's forward
`rsync --delete` (build_public_mirror.sh:373-391) deletes it from the org
(the archive has no copy) — the exact F6 mechanism, 5th recurrence of
the S35 class. Note the pin test_s41_jd_refetch.py:345-358 only asserts
file-level-ness, not membership — it will NOT catch either mode.

Amendment: in the SAME change — (1) yml FILES= gains both
`jd_refetch_pm_state.json` + `jd_refetch_dmm_state.json` + both reports
(pick `jd_refetch_{family}_state.json` naming and migrate pm off the
un-suffixed name, or keep pm's legacy name + add dmm's), (2) the F6
handler block extends to copy back the state/report files (they're
small; dir-copy `"$DEST"/ingest/data/roles/jd_refetch*` org→archive is
sufficient — no gate needed, newest content wins by construction), (3) a
pin: mirror-script text must contain the state-file back-sync.

### F3 (P1, §2.1) — the registry re-key breaks the existing lane and
### two pins; "the existing lane/results keep working" is false as
### designed

Evidence: industry_sweep.py:69-70 keys the registry
`INDUSTRIES["home_services_ba"]` with top-level `location`/`queries`;
the design's §2.1 restructures to `"home_services": { ..., "geo_modes":
{...} }` (location/queries move inside `geo_modes`). Pins that index
the old shape: test_s41_industry.py:163 (`INDUSTRIES["home_services_ba"]`),
:230-231 (`entry["location"] == "San Francisco Bay Area, CA"`,
`entry["queries"]`). Lane: industry-sweep.yml:27,67,73 — the dispatch
default and the checkpoint's `SLUG` are the literal
`home_services_ba`; run() does `INDUSTRIES.get(industry_slug)` and
`return 2` on a miss (industry_sweep.py:162-166).

Failure scenario: v2 ships → the Friday 14:15Z cron dispatches with
`inputs.industry` empty → `|| 'home_services_ba'` → registry miss →
exit 2 before any fetch → the `if: always()` checkpoint finds no files,
exits 0 → **the weekly ba lane is silently green and dead, forever**.
The design's own sentence claims the opposite ("unchanged slug — the
existing lane/results keep working"): the artifact SLUG is unchanged,
but the registry KEY, the CLI surface, and the yml default are not.

Amendment: keep `home_services` as the registry key AND accept the
compound slug at `run()` (parse a trailing `_(ba|us)` as the geo mode;
bare `home_services` defaults to ba), OR keep `home_services_ba` as a
legacy alias entry pointing at the restructured data. Update the yml
default + the two test pins in the same change. Pin: `run("home_services_ba")`
resolves and writes `home_services_ba.json` bit-identical in shape.

### F4 (P1, §2.5/§2 engine) — all-or-nothing output write + the 45-min
### lane timeout + the us mode's volume: a likely zero-evidence,
### silent-green run

Evidence: industry_sweep.py writes ALL outputs only after the last
fetch + gates (lines 282-313); no per-source or incremental write.
industry-sweep.yml:43 `timeout-minutes: 45`. The us mode per the design
= 45 queries (27 ba + 18 new) × the 15-source roster + the 4 new
channels. Volume/latency, re-derived from the shipped fetchers:
adzuna 10 pages × 50/query × 45 queries × 1s sleep (role_sweep.py:317-348,
US-wide = no `where=` narrowing → full page depth) ≈ 8-15 min;
jooble 5 pages × 45 × 1s (:358-385) ≈ 4-6 min; jobspy-indeed 100
rows/query × 45 × (scrape 10-20s + 2s) (:396-417) ≈ 10-17 min;
dice 8 pages × 30/query × 45 × 1.2s (:684-722) ≈ 8-15 min;
**li_keyword 45 queries with the 429 ladder sleeping 45/60/90s per
blocked query** (:436-447) — the PM lane uses 7 queries and still ladders;
45 back-to-back guest searches will ladder repeatedly ⇒ 20-90 min
ALONE; the 8 wide whole-index boards ≈ 5-15 min. Total realistic:
45-120+ min vs the 45-min timeout.

Failure scenario: the us leg dies mid-fetch at 45 min → no envelope, no
report, no partial evidence (the run() write never happens) → the
`if: always()` checkpoint existence-guards over nothing and exits 0 →
the weekly matrix run is green with zero artifacts → the next weekly
attempt re-burns every query from scratch (adzuna/jooble/indeed QPS
politeness budgets re-spent; LI guest reputation re-damaged for
nothing).

Amendment (any two of three, all cheap): (1) incremental envelope —
write `{slug}.partial.json` (sources-so-far + rows-so-far) after each
source completes, rename at the end; the checkpoint step already
copies whatever exists; (2) budget knobs in the engine
(`--max-seconds`, `--skip` already exists — extend to per-source
budget) + the jd-refetch DRAIN/self-retrigger pattern; (3) raise the
lane timeout for the us leg (public repo = unlimited minutes) and keep
45 only for ba. ALSO: the design's mitigation "the us run's budget
measured first by the local leg" measures the WRONG egress — from HK,
careerjet is LIVE and adds 45 queries × 5 pages × 99 × 1.2s ≈ 10-20
min of fetching Azure will never do, masking the real li/dice/adzuna
burn; state that the local measurement is an upper bound minus careerjet.

### F5 (P1, §0/§1.2) — the pending-JD-depth split is mislabeled:
### "1,147 adequate" are mostly snippet-capped rows the lane itself
### declared fetch-gaps; the design's numbers don't reproduce under
### its own stated rule

Evidence: DESIGN-S42 §0 claims "1,147 pending rows have adequate JDs
(≥1k or at-source-cap — the triage problem, NOT a fetch problem); 354
are thin (careerjet 291; indeed 23, talent 19, adzuna 14, himalayas 6,
dice 1)". Re-derived: the design's cut is actually
`descLen ≥ per-source typical max` (adzuna 14 = <500, dice 1 = <500,
jooble 0 = all ≤390, careerjet 291 = all 0) + 54 silently unaccounted
skip-class rows (li 25, gj 11, wellfound 8, board 4, jobicy 3, findwork
2, yc 1 — 1,147+354+54 = 1,555 ✓). But "at-cap = adequate" contradicts
the lane's own doctrine: jd_refetch.py:80-83 ("the at-cap rows —
adzuna/dice 500ch snippets — DO benefit: the detail page carries the
full 4,000ch JD") and the pin test_s41_jd_refetch.py:242-248 ("adzuna's
500ch cap IS the gap"). The REAL state (measured at 23:2xZ): thin-selected
direct targets = **1,135** (adzuna 684, jooble 342, dice 61, indeed 23,
talent 19, himalayas 6) + 291 careerjet (hk) — of which the cache has
already terminally walled **adzuna 403 ×347, jooble 403 ×357 (0/357 ok —
100% walled), dice 410/404 ×12**; jooble's 297ch snippets are provably
the ceiling under the 4xx-terminal doctrine; unresolved today: 429
direct + 284 hk.

Failure scenario: §0's "NOT a fetch problem" conclusion hides that
~950 of the 1,147 "adequate" rows are 297-500ch snippets that the
direct lane has PROVEN unfetchable (terminal 403s) — the only reopen
path is the post-Oct-24 firecrawl relay overriding via newer
`fetched_at`, which neither §1.2 nor §1.3 re-arms for those rows. The
design's own header claim ("every number below was measured, not
recalled") fails on this item: the numbers are the jd_refetch ledger's
`targets seen: 1147` / `remaining: 359` (jd_refetch_report.md:7, at the
19:11Z leg) relabeled with a rule that does not reproduce them.

Amendment: rewrite §0's pending-composition with the three true
buckets and their derivation rule — (a) fetched-ok (216, 60 in-bundle
flipped), (b) terminally-walled at-cap snippets (jooble 343 = 100%
walled, adzuna ~490, dice ~30 — reopen = post-Oct-24 firecrawl leg,
name it as §1.3's second deliverable), (c) still-fetchable (429 direct
+ 284 hk), (d) skip-class 54 (unchanged, li/board/wellfound/gj/etc.).
Pin: a test that recomputes the buckets from the live bundle + cache
and asserts the design-doc numbers (or drop the doc numbers entirely).

### F6 (P1, §1.1) — the HK DMM leg SOP is unguarded: stale-seed RMW can
### silently drop the org's freshest rows; the evidence target describes
### a transient artifact

Evidence: the mirror back-sync for the dmm quartet + ui bundle is gated
per-family on `regenerated_at or ran_at` (build_public_mirror.sh:150-174,
262-284) and ran at 23:13Z tonight (commits 2b72c802/ad144fd3), landing
the org's 17:54Z 3,823-row bundle into the archive. role_sweep.sweep()
seeds from `--seed-envelope ingest/data/ui/roles-dmm.json` at leg start
(role_sweep.py:1657-1661) and writes the bundle/quartet with plain RMW
at completion (:2096-2118, :2256). The design's SOP: "Run role_sweep
--family dmm from the HK sandbox ... with the current roles-dmm.json as
the seed envelope. Commit + mirror → the org's next DMM run unions it
in." No pre-leg freshness step, no in-flight-lane check, no
post-push verification.

Failure scenario (live, this session): if the background leg READ its
seed before the 23:13Z back-sync (i.e., the 13:31Z 4,222-row run-2
corpus), its completion write drops the org's 17:54Z-fresh rows (up to
1,135 = 3,823 − 2,688 carried) — they are in neither the local seed nor
the local fetch — and the commit+mirror then pushes the regressed
bundle forward; the F15 ran_at gate can't help (the local ran_at is
newer by construction). Recurring class: any local family leg run
while an org lane (Wed 13:00Z cron + 4-5h GHA backlog — it ran 17:54Z
today) is in flight or between lane-landing and back-sync.

Second defect: the design's evidence target ("the dmm envelope's
careerjet channel flips from `error:...:HTTPError` to `ok:N`") is
transient — the org's next Wed run OVERWRITES the envelope's
`sources.careerjet` with `error:...` again (Azure 403). The durable
evidence is the seed-union rows (`seed_envelope ok:N/...` carrying
careerjet rows with real descs) — the design should say so.

Amendment: make the leg a 4-step SOP and pin it in the design: (1) run
the mirror back-sync (or lane_check) immediately before the leg so the
seed is the org's latest; (2) assert no dmm lane run is in-flight
(org API check — the lane_check.py tool exists for this); (3) run the
leg; (4) after commit+mirror, verify the ORG's `ui/roles-dmm.json`
contains careerjet rows (contents-API probe — the adhoc pattern) AND
that the pushed envelope's `seed_envelope` count implies the org's
prior rows carried (`seed_rows_in` ≥ the prior org bundle's kept −
staleness bound). **Time-sensitive check for the orchestrator: when
tonight's leg completes, read its `dmm_envelope.json`
`sources.seed_envelope` — if it reads `ok:N/4222` the seed was STALE
(pre-23:13Z) and the org's 17:54Z rows must be re-unioned (re-run the
org DMM lane or merge) before the mirror push ships the regression.**

### F7 (P2, §2.1) — us_region_tag: the ", ST" rule collides with ISO
### country suffixes; the pin list misses the class the repo's own F13
### standard demands

Evidence: the design's rule — `us = ", ST"` with ST ∈ USPS states+DC, or
US-anchored markers; pins demanded: Richmond VA = us, "London, ON" =
other, "Remote" = remote (DESIGN-S42 §2.1). geo_levels.py:52 shows the
repo's own collision standard (CA_PAT + UNAMBIG_BAY for exactly this
class). Missed collisions, concretely: `", DE"` (Germany → Delaware —
"Munich, DE"), `", IN"` (India → Indiana — "Chennai, IN"), `", PA"`
(Panama → Pennsylvania), `", MA"` (Morocco → Massachusetts), `", MO"`
(Macau → Missouri), `", SC"` (Seychelles → South Carolina), `", SD"`
(Sudan → South Dakota), `", VA"` (Vatican → Virginia), `", MD"` /
`", AL"` / `", GA"` / `", CY"`... — the 8 wide boards (muse/talent/
himalayas/wwr/trio/yc/wellfound/hn) and adzuna/jooble US-wide all emit
international rows ("City, CC" suffix is the common wide-board form).
Also undecided: US territories — "states+DC" excludes PR/GU/VI/AS
("San Juan, PR" = other) while §2.2 wires usajobs for federal
construction roles (USACE/NAVFAC have PR/GU postings).

Amendment: (1) the tagger takes the FULL USPS set but pins the ISO
collision battery: `"Munich, DE"`→other, `"Chennai, IN"`→other,
`"Panama City, PA"`→other, `"Victoria, MA"`→other (a US city can share
the code — the tagger cannot distinguish; pick a documented tie-break,
e.g., ISO-country codes in the suffix position are 'other' unless the
loc also carries a US marker), `"London, ON"`→other, `"Washington, DC"`→us,
`"San Juan, PR"`→decide + pin; (2) decide territories explicitly
(either add PR/GU/VI/AS/MP with a pin, or document the exclusion).

### F8 (P2, §2.1) — "remote = US-remote by construction" is false for
### the wide boards; the us gate will head-line global-remote rows

Evidence: the design: "remote rows from US-locale fetchers are US-remote
by construction; other = everything else (the wide boards' non-US rows)".
But `us_region_tag(loc, title)` has no source parameter — the engine
calls the tagger uniformly (industry_sweep.py:244 pattern). The wide
fetchers return worldwide remote rows (wwr/yc/hn are global boards; the
ba run already head-lined 2 remote rows; REMOTE_PAT at geo_levels.py:54
fires on bare "Remote" locs with no anchor). In the us mode every
global-remote corp row that passes the affirm gate lands in the head
set with no US evidence.

Amendment: pass `_src_mode` (the engine already stamps it —
industry_sweep.py:221) into the tagger: geo-mode rows → remote counts
in-gate; wide rows → remote requires a US anchor ("US", "USA", "United
States" in the loc/title) else `other`. Pin: wwr row "Remote — global"
→ other; adzuna row "Remote" → remote.

### F9 (P2, §2.3) — the 18 new verticals' queries have no affirm
### tokens: their yield dies at the industry_no_affirm gate

Evidence: affirm_tokens (industry_sweep.py:112-125) contains no
tokens for: gutter, insulation, septic, pool, tree service, junk
removal, paving, countertop, kitchen/bath, security systems, cleaning
service, moving company, appliance repair. (Covered already: handyman,
restoration, fence, door/window, painting, solar.) The affirm gate drops
any row whose company/title/desc-500ch misses the set
(industry_sweep.py:249-253) — a "pool service office manager" query
that returns a real pool company's office-manager row with company
"Crystal Clear Pools" and desc "...pool service company..." matches
NOTHING (bare "pool" is not in the tokens) → drop:industry_no_affirm.

Amendment: §2.3 must ship the token extension with the query
extension — one new token (or boundary regex) per vertical, each with
a boundary pin (e.g., `\bpools?\b` vs "pool table" — decide the
metaphor class explicitly, the F12 way). Assert in the registry test:
every query's head noun appears in affirm_tokens (a coverage pin the
design should name).

### F10 (P2, §2.2) — exhaustiveness gaps: the repo's own adapters the
### design doesn't mention; the wwr channel is a PM-shaped feed counted
### as an industry "ok"

Evidence: the repo has ingest/jobsearch/sources/ adapters the industry
roster never wires and §2.2 never mentions: **ziprecruiter.py + glassdoor.py**
(ZenRows-transport, opt-in, test_sources_zenrows.py — the design proposes
building a NEW jobspy `fetch_ziprecruiter` instead of referencing the
existing adapter: wire-or-record should say "existing ZenRows adapter,
unconfigured; new jobspy wrapper attempted per-run"), **jsearch.py**,
personio.py, workable.py, wttj.py, remotive (dead), the ATS-direct
boards (ashby/lever/greenhouse/smartrecruiters/workday/site_boards —
arguably §3's recorded decision, but §2.2 has no table). Also measured:
the industry roster's "wwr" entry calls `fetch_wwr` whose feed is the
hardcoded PM category `remote-product-jobs.rss` (role_sweep.py:478) —
a PM-shaped feed that reports "ok" in the industry envelope and
contributes PM-product remote rows to the us head-lining class (ties
to F8).

Amendment: apply §1's own coverage doctrine to §2.2 — a one-table
exhaustion census of ALL repo adapters (wired / dark-with-reason /
not-shaped / S43-deferred), and either drop wwr from the industry
roster or record it expected-zero (PM-category feed) so a "wwr: ok"
line can't be misread as industry coverage.

### F11 (P2, §2.4/§4) — the rollup key under-counts the measured
### inflation; staffing-agency dupes are 18% of the current answer

Evidence (all re-derived from home_services_ba.json): head-lined 258 →
**190 unique (company,title)** → 138 unique companies. Atlas Trillo's
flagship role fragments across ≥4 title strings ('Lead Generator' ×30,
'HVAC Inside Sales Lead Generator' ×26+2, 'Sales Lead Generator' ×12,
'Retail HVAC Lead Generation Representative' ×17 — one company, 32
head-lined rows), so `(company_norm, title_norm)` still splits one
role into several rows. **Jobot (26) + gpac (20) = 46/258 = 18% of the
head-lined answer are staffing-agency rows** (rolefamilies.is_staffing_company
exists; industry_sweep has no staffing concept) — the same underlying
role posted by employer + agencies will not group under any
(company,title) key. The design's dba case is real in the corpus
('Able General Engineering Inc. dba Able Plumbing Sewer & Drain' —
report line 42): naive Inc/LLC/Co suffix-strip groups by legal name,
not the trading name everyone else posts under.

Amendment: (1) title normalization coarser than "strip trailing
parentheticals" — reuse `title_core`-style head extraction or ALSO
report a per-company census (rows per company: Atlas Trillo 109/771
kept = 14% of the corpus from one company); (2) flag staffing rows
(`is_staffing_company` import) with an `agency_share` counter and
either exclude them from `headlined_unique` or group them
(title_norm + loc); (3) dba handling: group by the post-dba trading
name when present. State the known residual (title-variant splits)
as a labeled counter, F11-style.

### F12 (P2, §4) — the measurement plan's promised numbers are not
### producible by the engine as-is; the answer artifact truncates at 60

Evidence: §4 promises "per-source raw/kept/headlined" — the envelope
records only status STRINGS per source (industry_sweep.py:219);
`by_source_kept` is computed at :269 and **never emitted** (dead
code); per-source RAW counts are never recorded at all. The report
prints `head[:60]` of 258 (industry_sweep.py:309) — 198 of 258
head-lined roles are invisible in the user-facing artifact (and at
US-wide scale the visible fraction shrinks further).

Amendment (engine changes the design must name): per-source
raw/kept/headlined counters into the envelope + report; print ALL
head-lined-unique roles (or top-N + a `<slug>.headlined.csv` sidecar
with its own gitignore exception + mirror ride-along on the existing
dir-wide handler — verified: build_public_mirror.sh:246-252 copies
the whole industry dir, so new files in that dir are covered);
add the WHERE answer — a per-state (and per-metro) head-lined
histogram from the rollup's location lists, plus the unique-company
census and the agency share (F11). Without the per-state histogram
§4 cannot answer "is coverage low, AND WHERE".

### F13 (P2, §1.2) — §1.2 ships with no dmm queue sizing; the honest
### expectation is mostly walls, not JDs

Evidence (measured against the live dmm bundle): dmm pending = 3,028;
thin-selected direct targets = **2,337** (adzuna 1,489, jooble 811,
dice 34, indeed 1), 2,335 unresolved; 0 careerjet (until the HK leg
lands rows). The cache's measured wall rates on the pm corpus:
adzuna 31% ok, **jooble 0% ok (357/357 403)**, dice 82%, talent 89%.
At 150 rows/leg the dmm queue needs ~16 legs; sharing the 6/day cap
with pm ≈ 8+ days, and the expected yield is ~30% of adzuna (≈450
rows), 0% of jooble (≈811 rows burn to terminal 403).

Amendment: put these numbers in §1.2 and scope the claim: §1.2 closes
the DMM JD-depth CHANNEL (the lane can run dmm), not the dmm queue —
the jooble 811 rows need the post-Oct-24 firecrawl relay (same as
F5(b)); consider excluding jooble from the dmm step's direct targets
until a working transport exists (a `SELECT_RULES` transport flip) so
the first week's legs don't spend 100% of the dmm budget banking 403s.

### F14 (P3, §1.1) — internal wording/consistency nits

(a) §0 says careerjet "WORKS (28 rows for one DMM query, live-probed
this session)" while the §1 table says careerjet is "never
HK-fetched for dmm" — the table means "no full HK leg"; say that.
(b) The design omits the leg's query mode: the running leg uses
`--full` (20 queries) while the weekly lane is core-only (10) — the
weekly lane will not refresh the 10 tail-query rows; they carry by
staleness bound (≤60d) and attrit. Record the asymmetry. (c) §0
"Sources ok: 14 wired" vs the report's 15 lines (12 ok + 3 dark) —
immaterial, but the "measured" header invites exactness.

### F15 (P3, §1.2) — jd_refetch._write_cache is a non-atomic full
### rewrite; a concurrent mirror union-merge can silently drop the
### newest entry

Evidence: jd_refetch.py:253 `open(CACHE, "w")` rewrites the whole file
(no temp+rename); build_public_mirror.sh:203-236 union-merges by
reading the archive file line-by-line and skipping malformed lines.
A torn last line (local leg writing while the mirror reads) is
silently skipped and then absent from the merged rewrite. Low
probability (seconds-wide window), one-line fix, and §1.2 touches
this file anyway: use role_sweep's `_write_atomic` pattern
(role_sweep.py:2293).

### F16 (P3, cross-cutting) — two latent writer-vs-writer classes the
### design should at least record

(a) The org's csv-export lane does a whole-ui-dir stale-restore
(`cp -r /tmp/export_ui/ui` after `git reset --hard origin/main` —
csv-export.yml:86,100) — the F7 dir-level class, explicitly out of the
F7 pin's scope by its own comment (test_s41_jd_refetch.py:353-355); a
mirror push of the HK dmm bundle landing inside a csv-export retry
window gets reverted by the restore. Rare; the F6 post-push
contents-API verification (F6 amendment step 4) covers it — say so in
the SOP. (b) The mirror's per-family loops + rsync excludes hardcode
`("pm", "dmm")` (build_public_mirror.sh:154,264,285) — fine for this
design, but the "family = a data entry" doctrine wants a
registry-driven loop before family #3 (S43 note).

---

## Summary verdict

**No P0s.** The twice-P0 state-plumbing class (silent artifact wipes)
appears twice in embryo — F2 (the new state files have no checkpoint
coverage and no mirror handler: guaranteed never-persisted or
deleted-on-first-mirror) and F3 (the registry re-key silently kills the
existing weekly lane while the design asserts it "keeps working") —
both are concrete, one-change fixes with pins, hence P1s, but they are
the first two must-land amendments and exactly the class the S41
review already burned twice.

- **§1 (DMM coverage closure): AMEND.** The architecture is sound and
  verified (family-generic consult hook, shared (source,url) cache, the
  HK-leg concept, the post-Oct-24 re-dispatch). Must-fix before ship:
  F1 (env-var split), F2 (state-file plumbing, same change), F6 (the
  HK-leg SOP guards — time-sensitive THIS session), F13 (dmm queue
  sizing + the jooble-wall honesty), F5 (§0 rewritten with true
  buckets). F14/F15/F16 recorded.
- **§2 (industry v2): AMEND** — heavier. The direction (us geo mode,
  channel exhaustion, rollup, honest-zeros) is right and the
  us-wide hypothesis is worth measuring, but as written it ships with
  a dead lane (F3), a likely 45-minute zero-evidence timeout (F4), a
  gate that drops its own new queries' yield (F9), and a measurement
  plan the engine cannot produce (F12). Must-fix before ship: F3, F4,
  F7 (tagger collision battery), F8 (remote anchoring), F9 (tokens with
  queries), F12 (per-source counters + full report + WHERE histogram).
  F10/F11 should-fix.

Next actions for the implementer: (1) the F6 time-sensitive check on
the in-flight HK leg's seed (read its `dmm_envelope.json`
`sources.seed_envelope` denominator at completion: 4222 = stale seed,
re-union before mirror push; 3823 = fresh); (2) land F1+F2 with §1.2;
(3) land F3+F4+F9 together with §2.1-§2.3 so the first v2 run is not
the failure that teaches them; (4) add the F5/F13 counters to §0/§1.2
so the S42 close-out measures the true JD-depth state.
