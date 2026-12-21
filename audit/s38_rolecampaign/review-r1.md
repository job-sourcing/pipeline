# S38-R1 — adversarial design review of DESIGN-S38

Reviewer: design-review sub-agent, fresh context, READ-ONLY (one review file +
one worklog entry; no git ops, no code changes, no probes — every endpoint in
§1 was live-verified by the census agents this round; this review audits the
DESIGN's reasoning against the code it will land in).

Inputs actually read: `DESIGN-S38.md`, `scripts/role_sweep.py` (811 lines,
HEAD), `ingest/jobsearch/rolefamilies.py`, `fp-wave1-titles.md`,
`engine-census-r2.md`, `startup-census.md`, `.github/workflows/role-sweep-pm.yml`,
`DESIGN-S36.md` §2.4/§5, `job-explorer/src/components/roles/roles-view.tsx`
(the roles-pm.json consumer), `ingest/jobsearch/sources/hn_whos_hiring.py`,
committed `ingest/.env` key inventory (names only).

## What holds up (verified, not assumed)

- **The aggregator-check branch is properly closed.** Adzuna redirect-scan,
  Jooble jdp-internal scan, GJ via-histogram (startup-census §1) — "no
  aggregator indexes the startup directories → scrape the source" is a
  measured conclusion, and it is the directive's expected best branch.
- **Every engine add in §1 is endpoint-verified** (engine-census-r2 §0/§1);
  the walls (CF/DataDome/Akamai) are measured rejections with a documented
  no-re-probe list. The Dice RSC extraction spec and the YC Inertia contract
  are concrete enough to implement from.
- **The §3 FP numbers are script-measured and reproduce the wave doc
  exactly** (28/9-class G1B, 218/155 staffing, 63/58 company class, 335
  JD-less, 795 pending). The over-filter guard doctrine (hardware kept,
  judgment calls recorded) matches the owner's roster semantics.
- **No DESIGN-S36 §5 output/residence violation**: S38 adds no new artifact
  files (reuses `pm_*` + `roles-pm.json` + the `roles:pm` ledger), so the
  S35 triple-rule globs/checkpoint pathspecs stay valid as-is.
- **The UI consumer tolerates additive fields** (verified:
  `roles-view.tsx` `RoleRow` is an explicit interface over
  `bundle.jobs`; unknown row keys and unknown `envelope.counters` keys are
  ignored — a `staffingEvidence` field cannot break it).

The findings below are where the design is wrong, unverified, or missing.

---

## Findings

### F1 — P0: the `posted` contract for the six new fetchers is unspecified, and three of the sources break the merge key as designed

The normalized-row contract (`role_sweep.py` L117-118: "posted (ISO or '')")
is load-bearing: `_norm_day()` (L471-477) parses `%Y-%m-%d` strictly, the
exact dedup key includes `day` (L579-580), and the cross-layer `title_core`
merge **requires both days non-None and within ±1** (L588-592). The design's
§1 table specifies endpoints and row *fields* but never the posted mapping
per source, and the sources' actual conventions are:

| source | native date field | convention | `posted[:10]` outcome |
|---|---|---|---|
| dice | `postedDate` | ISO8601 | works |
| careerjet | `date` | **RFC2822** ("Fri, 17 Oct 2026 …") | **broken** → `_norm_day` None → dedup-ineligible |
| findwork | `date_posted` | ISO | works |
| muse | `publication_datetime` | ISO (assumed — see F8) | works |
| usajobs | `PublicationStartDate` | date (assumed) | works |
| yc (WaaS) | **none in the list row** | — (startup-census §2.1 row shape has no date field) | always `''` |
| yc.com/jobs | `createdAt` | format unstated in the census | unstated |
| wellfound | `liveStartAt` | **epoch seconds** ("1792063850") | **broken** |
| talent | JSON-LD `datePosted` | ISO | works |
| hn | `date_posted` = thread month | `YYYY-MM-01` | works (month-granular) |

Consequences as designed: careerjet + wellfound rows silently lose ALL dedup
eligibility; yc WaaS rows (25) can never merge with anything; yc WaaS↔yc.com
rows of the **same job id** (design L39: "same job-id space") land as two
kept rows — the sweep has no rid-based dedup at all (`rid` only feeds the UI
id fallback at L737-739), and the core-merge path additionally requires
*different* layers (L590), which WaaS and yc.com rows don't have (both l2).
Same-layer exact dedup also fails on the day mismatch (None vs X).

**Amendment (one table + two rules in §1/§2):**
1. Add a "posted mapping" column: careerjet `date` parsed RFC2822→ISO;
   wellfound `liveStartAt` epoch→ISO; yc WaaS `''` + yc.com `createdAt`→ISO
   (normalize both to the same convention); findwork/muse/usajobs/talent
   `[:10]`.
2. New intra-source rule: **rid-dedup** — when two rows share a non-empty
   `rid` and `source`, merge unconditionally (yc WaaS/yc.com; also
   protects dice id space). Amend DESIGN-S36 §2.4 explicitly (S38 is an
   amendment to S36; the merge contract is the thing being amended).
3. New dateless-donor rule for the merge: a donor with `day=None` may merge
   on **exact title equality** (not `title_core`) + `company_key` equality,
   counted in a dedicated envelope counter (`dedup_dateless`) so the audit
   can measure the false-merge rate instead of trusting it.

### F2 — P1: §3.4's yc/hn sector evidence is destroyed by the merge it precedes

Design L93-97 assigns `sector_evidence='division'`, reason `yc_startup` to
rows from source `yc`. In `sweep()` the gates run **before** dedup
(L557-573 → L575-639). The merge block transfers `posted`, `desc`, `loc`,
and provenance — it never transfers `sector_evidence`. A YC company's job
that also surfaces on adzuna (l1.5, rank 2) merges the yc row (l2, rank 4)
into the adzuna survivor, and the `yc_startup` evidence is **silently
dropped** — exactly the rows the amendment was written for end up back in
"pending". This also violates the spirit of S36 §2.4's merge table ("MERGE,
never drop" — evidence is mergeable state).

**Amendment:** add a merge rule — the survivor inherits the donor's
KEEP-side `sector_evidence` when its own is blank (earliest-evidence style,
like postedOn); OR apply the yc evidence **post-merge keyed on companyKey**
(a `YC_COMPANY_SEED` slug set), which additionally covers non-yc-sourced
rows of YC companies. The second option is strictly more valuable and
reuses the G3 seed machinery from §3.3. Also give the reason a home: kept
rows currently carry no `reason` field (only dropped rows do, L560-568; CSV
cols L771-775) — add a `sector_reason` column to inventory CSV + UI row or
the "documented, not silent" claim (L97) is unverifiable downstream.

### F3 — P1: G1B's routing claim contradicts the code it cites

Design L77-80: "Rows hit by G1B → the recoverable bucket (dropped CSV),
same as G1-family hits today." In `sweep()`, G1-family hits are the
**non-recoverable** class: `dropped.append({**r, "reason": "g1_title",
"recoverable": False})` (L558-562). The recoverable bucket (`recoverable:
True`) is the sector_verdict/G3 path (L563-568). The sentence is
self-contradictory and the implementer will guess.

**Amendment:** state it precisely: G1B fires at the title gate
(`role_sweep.py` L558, alongside `g1_fires(title)` — never on `loc`, never
on JD text, per fp-wave1 §2's caveat which the design correctly adopted);
hit rows → `pm_dropped.csv` with `reason="g1b_title"`, `recoverable=True`
(wave-2 re-adjudication, matching fp-wave1 §9.1's recommendation). Keep
`g1_fires`' JD application inside `sector_verdict` untouched — confirmed
G1B must NOT be merged into `G1` (fp-wave1 L118's "intended to be merged
into G1" is the dangerous version; the design's separate `g1b_fires` is the
right call — say so explicitly to prevent an implementer following the wave
doc).

### F4 — P1: §4.2's wave-2 scope ("NEW rows") contradicts §0's AUDITED definition and strands the round's own findings

§0 L21-24: "AUDITED when a sub-agent wave has adjudicated the **kept rows**
for FP classes." §4.2 L116-119: "Wave-2 sub-agent audit on the **NEW
rows**." These are different sets. The round's own evidence base lives
mostly in the *old* rows: 795 pending-sector rows, 45 rows with
`jd_g1_fires=1` kept (fp-wave1 §7: McLane/P&G absorbed by §3.3 seeds, but
**CAbi, Caraway, Ollie's, Radians are not in the seed list** — their
disposal is unspecified), 197 postedOn-empty rows, the 44 stale-family
board rows, the staffing adjudication (§3.2 defers "if the user wants them
gone"). If wave-2 only sees new-engine rows, none of these are adjudicated
and "AUDITED" is untrue by the design's own definition.

**Amendment:** define wave-2 scope = the **full post-re-sweep kept set**
(the inventory is rebuilt from scratch each run, so "new vs old" isn't even
a stable distinction after the re-sweep — the §4.2 phrasing should be
"re-derived corpus", with the delta-vs-last-snapshot flagged for priorit
ordering). Add an explicit disposal row for the 45 jd_g1_fires rows
(seed-absorbed vs wave-2 adjudicated vs kept-pending-by-doctrine).

### F5 — P1: no lane/budget arithmetic at all — the yml is absent from the design and its 40-minute timeout will not survive §1+§2

The design amends the sweep's fetch surface (10 engines + deeper
pagination + gj retries) but contains **no `.github/workflows/role-sweep-pm.yml`
section**. Measured against the lane as it exists
(`timeout-minutes: 40`, L32; comment "Runtime ~8-12 min", L13 — now stale):

- Weekly (core 7q): adzuna 70 req (10pg) + jooble 35 + dice 56 + careerjet
  35 + findwork 17 + muse 24 + usajobs 35 + indeed 7 jobspy calls + li 7
  (429 ladder up to 195s/q = **23 min worst**) + gj 7-21 firecrawl calls
  with 30-45s backoffs (**+10.5 min worst**) + yc/wellfound/hn/talent/wwr/
  trio ~11. Sequential sleeps alone: adzuna 69s + jooble 34s + indeed 14s +
  li 21s-23min + dice/careerjet/muse/usajobs (sleeps unspecified — F20) +
  gj 14s-10.5min. **Typical ≈ 15-20 min; worst ≈ 45-55 min > 40.**
- Monthly `--full` (14 queries): every query-fanout fetcher doubles →
  adzuna 140, jooble 70, dice 112, careerjet 70, usajobs 70, gj 14-42 →
  **typical ≈ 35-40 min (brushing the timeout), worst ≈ 90+ min.**
- Quota collisions the design doesn't tabulate: (a) the §4.1 **local** full
  re-sweep and the GHA lane can hit the same engine on the same day
  (adzuna 70×2, dice 56×2…); (b) the 1st-of-month `--full` and the
  Wednesday weekly cron fire **both** when the 1st is a Wednesday (~1-2×/yr
  — 880+ requests that day); (c) no per-source quota is *cited* anywhere —
  §0 promises a "documented politeness cap" but the design documents no
  quota source for adzuna (free-tier daily cap uncited), jooble (daily
  quota uncited), findwork (census §1.13's own caveat: "quota semantics
  still unknown… watch for a usage response header").
- Secrets: the design assumes env presence. Verified: `role_sweep._env()`
  (L78-84) reads `os.environ` then falls back to **committed**
  `ingest/.env`, which **is tracked at HEAD** and contains
  `USAJOBS_API_KEY`, `USAJOBS_USER_AGENT`, `CAREERJET_API_KEY`,
  `CAREERJET_REFERER`, `FINDWORK_API_KEY` — so the GHA checkout resolves
  the new keys via the .env fallback even though the yml env block (L46-51)
  only materializes the four S36 secrets. It works, but silently; Muse is
  keyless. (Hygiene note: live keys committed to the repo — deliberate per
  the repo's private-remote setup, but the design should state the reliance
  and the cleaner option: add the new keys to the yml `env:` block from
  repo secrets.)

**Amendment:** add a "§6 lane amendment" to the design: (1) raise
`timeout-minutes` to 90 (or 60 + trim the li ladder / gj retry ladder);
(2) the per-source request-budget table with quota citations and the
collision cases above; (3) state the key-materialization mechanism (yml env
block additions `CAREERJET_*`, `FINDWORK_API_KEY`, `USAJOBS_*` — or the
committed-.env fallback, explicitly); (4) update the lane's stale runtime
comment.

### F6 — P1: the adzuna depth fix is asserted, not measured — and it drops the sibling fetchers' freshness doctrine

§2 L61: "pages 1-10 (500/q) … 440→~2,000+ raw (pages verified full at 10;
sort=relevance default)". "Pages verified full" ≠ PM-dense: the startup
census measured adzuna PM-100 freshest at **7/100 PM-titled** (date sort);
relevance-sorted pages 1-10 density decay is **unmeasured**, and §0's own
standard is "measured, not asserted" (L27). Worse: the current adzuna
fetcher (L128-158) has **no freshness bound** — no `max_days_old`, no
`sort_by` — while every sibling has one (li `f_TPR=r2592000` 30d, indeed
`hours_old=24*30`). Deep relevance pages of an unbounded-date index are
precisely where stale and off-family rows concentrate. The family gate
catches the off-family ones, but the kept rows gain a stale tail the
inventory has no max-age gate to remove, and the request budget (70/run)
is spent on the lowest-density pages.

**Amendment:** (1) add `max_days_old=30-45` (matching the li/indeed
doctrine) to the adzuna deep pagination, and consider `sort_by=date` for
pages ≥2 (relevance for page 1, date for depth — or measure which is
denser); (2) make the VERIFIED step measure PM-family density at pages
1/5/10 before locking 10 pages as the cap — the §5 table's adzuna row
should report density-per-page, not just totals.

### F7 — P1: §0's "politeness cap = documented ceiling" framing is not honest at 0.2% against a fuzzy denominator

§0 L20-22 defines COLLECTED as "fetched **every** US PM-family row the
source can serve under its own limits, up to a documented politeness cap"
— "every" and "capped" cannot both hold, and the §5 ceiling% against
adzuna's raw keyword count (≈245K relevance / 157K date+45d measured in
startup-census §1) is 500/245K ≈ 0.2%: theater, because the claimed total
is a **fuzzy keyword count**, not a PM-family count. The residual-gap
explanation ("dedup overlap, non-PM noise, capped pages", L24-26) is the
right idea but the denominator needs to be reconciled, not just the gap.

**Amendment:** reframe the ceiling honestly: for each source report (a)
raw fetched, (b) kept, (c) source-claimed count, (d) **density-scaled
PM-family estimate** = claimed × measured family-pass-rate (measured per
F6, per query), (e) variant-overlap factor (7 queries return overlapping
sets — S36 §2.5 already measured this class), and ceiling% computed
against (d), with the gap decomposed into measured buckets:
family_other / usgate_non_us / dedup_merge / capped-pages / stale-tail.
Also fix the §0 sentence: "COLLECTED = fetched to the documented politeness
cap or source exhaustion, whichever comes first, with cap + claimed total
recorded" — drop "every".

### F8 — P2: The Muse and USAJOBS row shapes were never actually read — "endpoint-verified" is true, "row contract" is not

engine-census-r2 §1.7: "Could not read row content from this session
(Netlify blob-read leg 401s — §3); sizes/status are from the scrape-leg
metadata." §1.14: same transport for USAJOBS (794KB, hr+json — never
parsed). The design's §1 table lists fetch shapes as "(verified)" — for
Muse/USAJOBS the *endpoint, page size, and category slug* are verified but
the **field names in the row JSON are not** (Muse `publication_datetime`,
company object shape, job URL field; USAJOBS
`MatchedObjectDescriptor.{PositionTitle, OrganizationName,
PositionLocationDisplay, PositionURI, PublicationStartDate,
UserArea.Details.JobSummary}` are documented-shape assumptions, not probe
captures). Low risk (both APIs are publicly documented) but the design
should not imply otherwise.

**Amendment:** mark both rows "row-mapping unverified (transport blob-read
leg broken — census §3); implementer pins the field map from a first-page
dump on the first GHA run before wiring the gates" — or have the
implementation's first run capture one page to `audit/` as evidence. The
netlify blob-leg token issue is also an owner-action item worth carrying
into §4.4.

### F9 — P2: layer/rank assignments create avoidable merge-priority wrongness

`LAYER_RANK = {"l0":0, "l3":1, "l1.5":2, "l1":3, "l2":4}` (L72). The
design assigns: dice/careerjet/findwork → l1.5 (fine — same tier as
adzuna/jooble/indeed); **muse + usajobs → l2**. Consequences:

- USAJOBS is a **keyed** source in the **l2 keyless-closure** tier —
  inconsistent with S36 §3's taxonomy ("L1.5 keyed volume"). Muse and
  USAJOBS both carry **full JDs** yet rank *below* li's JD-less cards
  (l1, rank 3) and below every l1.5 snippet row — in a cross-layer merge
  the li card's title/company survive over the Muse row's. Mitigated
  partially by desc-longest-wins (L624-626), but display title, URL and
  canonical company come from the priority layer.
- findwork (full JD, l1.5) vs adzuna (full JD, l1.5): fine — but on
  exact-key ties the survivor is decided by `LAYER_RANK <` (strict, L606)
  → equal ranks keep the **first-seen** row, i.e. the fetcher-list order
  (L491-503). The design never specifies the fetcher order, so the
  canonical company/title within l1.5 is an accident of registration
  order.

**Amendment:** either document the muse/usajobs l2 placement as deliberate
(closure-tier semantics: "not part of the weekly commercial mix") and
accept the rank consequence, or introduce the JD-aware sub-rank the S36
comment already gestures at ("boards canonical, JD-carrying layers
outrank JD-less", L70-71) — e.g. rank muse/usajobs/findwork above li.
Specify the fetcher registration order in §1 and state that intra-l1.5
ties resolve to the first-registered source (put the cleanest
company-name source first).

### F10 — P2: cross-source duplicate inflation — the dedup key can't unify what the new engines will double-serve

Dice/careerjet/findwork serve the **same underlying ATS postings** as
adzuna/jooble/indeed/li/gj (careerjet samples: AWS, AMD, Morgan Stanley).
Same-layer exact dedup requires identical `re.sub(r"\W","",title.lower())`
**and identical `company_key` and identical day** (L579-580). `company_key`
is a slug of the source's own company string (L462-468) — "Advanced Micro
Devices" vs "AMD", "Amazon" vs "Amazon Web Services" produce different
keys, so most cross-engine duplicates **will not merge** and will land in
`rows_kept` as separate rows. The S36 §6 acknowledgment (variant map grows
from triage) was survivable at 4 engines/~1K rows; at ~10 engines with
~3× depth it materially falsifies the §5 coverage table (kept counts and
"ceiling %" both inflate). Compounding: jooble rows are dateless (L182),
gj rows are dateless (L413) — with F1 unfixed they can't merge with
anything dated.

**Amendment:** (1) land F1 first (posted normalization + dateless rule);
(2) add an envelope counter/measurement for cross-source residual
duplication (e.g., a post-merge audit pass: rows sharing
`(title_core, loc-prefix)` across sources, reported in §5 as a measured
gap bucket rather than silently kept); (3) grow the companyKey variant map
with the measured collisions from that audit (the S36 triage doctrine —
but the design should schedule it, not hope).

### F11 — P2: the new row flags have no specified output homes (CSV, UI bundle, envelope, job-explorer)

§3.2 (`staffing_evidence='agency'` + `staffing_repost` counter) and §3.6
(`employer_anonymized`) add row fields, but: the inventory CSV writer uses
an explicit `cols` list with `extrasaction="ignore"` (L771-778) —
**silently drops** unmapped fields; the UI bundle builds an explicit dict
(L737-749) — same; the `counters` dict is fixed-key (L523-524). And "the
UI surfaces the flag" (L85) is a job-explorer code change the design never
enumerates (additive-safe per the consumer check above, but a change
nonetheless: `RoleRow.staffingEvidence?` + a badge/chip + a stats line).

**Amendment:** enumerate the output diff in §3: CSV cols +=
`staffing_evidence`, `employer_anonymized`, `sector_reason`; UI bundle row
+= the same; `counters` += `staffing_repost`; job-explorer: interface
field + visual treatment + `envelope.counters.staffing_repost` in the
stats row; where the staffing detector runs (row-level, pre-merge, on
`company`) — and note the detector regex is **^-anchored** (fp-wave1
L182-210), so "Randstad Digital" matches but "Digital by Randstad" would
not; record that as a known limitation for wave-2.

### F12 — P2: G3 exact-key seed semantics — slug equality is stricter than the data

§3.3 (L87-92): "matched by normalized full-name equality (companyKey
exact), never substring" — the instinct ("quest" must not kill Quest
Software) is right, but `company_key` is the raw-company slug with legal
suffixes intact: "Waters Corporation" → `waters-corporation`,
"Waters" → `waters`; "Hubbell" vs "Hubbell Incorporated"; "A.O. Smith" vs
"A. O. Smith Corporation". Exact equality on the observed slugs works only
for the exact strings already seen (the 63-row evidence list gives one
form per row, per source); a new engine rendering "Waters Corp" slips the
seed. The current G3 deny loop is substring-on-`org` (rolefamilies L274-281)
— switching to exact-key is new code, not a seed-list swap.

**Amendment:** specify the matcher: normalize company → strip a legal-
suffix tail (inc|corp|corporation|llc|ltd|co|company|usa|americas…) →
slug → equality against seed slugs; derive the seed slug set from the
observed 63-row list **per variant form** (P&G *and* Procter & Gamble —
the design already carries both, good); pin in `test_rolefamilies.py`
(positive: the 58 companies' observed forms; negative: quest software,
quest diagnostics — wait, Quest Diagnostics IS a seed — the negative pin
is "Quest Software" surviving while "Quest Diagnostics" buckets).

### F13 — P2: G1B class precision on the *new* corpus is asserted by analogy, not by test — T6 is the risky class

The 28-row/9-class G1B was tested against the **wave-1 corpus only**
(1,043 rows, current engines). The new corpus is ~3× and differently
distributed (dice 1,230-row depth, careerjet relevance-sorted, findwork
full-text). T6's `\bproduct\s+(?:line|segment)\s+manager\b` fires on
"Product Line Manager" — a title that **software** companies (cloud/infra
portfolio organizations) genuinely use for software product lines; wave-1's
6 T6 rows were all hardware, but that's an artifact of who surfaced in
wave 1, not a property of the title. Same for T2's `instrumentation` and
T1's `appliance\w*` ("security appliance" PMs are software-adjacent).
The design's §4.2 does schedule "G1B blast-radius re-verification" — but
as a count, not a precision re-test.

**Amendment:** make the wave-2 G1B re-verification a **class-precision
re-adjudication** (re-read every G1B hit in the new corpus, per class;
expected outcome: T6 splits into industrial-PLM vs software-PLM with a
guard for the latter, e.g. negative lookahead for
`(?:platform|cloud|software|saas|api)` in the title/company context);
add fp-wave1's 15 TP guards + the 6 G1_TABLE negatives to
`test_rolefamilies.py` when merging (§9.1 of the wave doc — the design's
"pinned in tests" claim at L105-109 has no test-plan section behind it).

### F14 — P2: anonymized-employer rows collide in the dedup key

§3.6 flags Confidential/stealth rows but doesn't touch the merge: their
`company_key` is `confidential` / `stealth-startup` etc. — a **shared**
key across unrelated employers. Two different companies' "Senior Product
Manager" rows, same day, same layer → exact-key **false merge** (L579-580
requires only title+company_key+layer+day). Wave-1 has 4 Confidential rows
(2 same-title "senior product manager" at different days — lucky); with
careerjet/jooble the anonymized class grows (aggregators carry
"Confidential" / "Company Confidential" constantly).

**Amendment:** exclude generic/anonymized company_keys
(`confidential`, `stealth*`, `unknown`, the §3.6 mangled-name class) from
merge eligibility (or salt the key with source+rid); pair with §3.6's
`employer_anonymized` flag so the UI can badge them.

### F15 — P2: the 44-row board_family demotion (S36 behavior) is silently inherited and contradicts §3's own hardware judgment

`project_l0()` demotes family pm→adjacent when `jobFamilyGroup` lacks
"product" (L434-436). fp-wave1 §7 measured the fallout: 44 rows where the
shipped CSV says adjacent but the current classifier says pm —
NVIDIA/riotgames/genscript/webull/openai/anthropic/tripcom/xiaohongshu
board rows. §3's over-filter guard deliberately **keeps** hardware/semi
PM rows as PM-family supply ("owner's existing roster treats hardware cos
as tech", L105-109), yet the L0 demotion keeps relabeling NVIDIA PM rows
as "Adjacent" — the same judgment applied inconsistently at a different
gate. The design never mentions it.

**Amendment:** decide in the design: (a) drop the board_family demotion
(trust `classify_family`, which the C2 wave already hardened); (b) widen
the demotion test's jobFamilyGroup allowlist; or (c) keep and document it
as intended. Any of the three — silence is the wrong option, and the
re-sweep's fresh CSV will otherwise re-derive the same 44-row stale-label
class C2 flagged ("worth re-deriving on next build").

### F16 — P2: the monthly `--full` interplay is unspecified

`--full` adds the 7 tail variants (L796-801, rolefamilies L329-333) — it
does **not** change depth today. After §2, the monthly run doubles every
query-fanout fetcher (adzuna 140 req, dice 112, careerjet 70, usajobs 70,
gj 14-42 credits, li 14 ladder slots) on top of the depth increase —
tripling the monthly runtime/quota vs S36 while the design never says
whether that's intended or whether `--full` should trade depth for breadth
(e.g. keep weekly 10-page depth for core queries, but cap tail queries at
2-3 pages — the tail variants' overlap on relevance-sorted page-0s is
already documented high in S36 §2.5).

**Amendment:** a one-paragraph §2 addendum: what `--full` does under S38
(query set × page depth matrix per source, monthly request total, quota
and timeout budget — feeds F5's table).

### F17 — P2: the firecrawl credit budget is stale — the retry ladder triples gj burn

S36 §3 budgeted gj at "7/wk core, +7 monthly tail ≈ 38/mo; fleet total ≈
59/mo vs 1,202 banked (~20mo)". §2's retry ×3 makes worst-case 21 credits
per weekly run (7×3) and the preflight threshold (200,
`CREDIT_PREFLIGHT_MIN`, L73) doesn't distinguish 1× vs 3× burn. New fleet
rate ≈ 90-130/mo → runway ≈ 9-13 months — fine, but the design asserts no
number and S36's is now wrong.

**Amendment:** one line in §2: worst-case credits/run (21 weekly, 42
monthly), monthly fleet estimate, revised runway vs the 1,202 banked, and
whether retry attempt #2/#3 should skip when attempt #1 returned a
*cardless shell* (S33 stub class, L403-404) rather than an error —
retries are only proven to help on transport failures, and a shell page
will shell again.

### F18 — P2: the yc layer's own coverage ceiling (~25% of the board) is accepted silently

The design captures ~68 raw rows (25 WaaS + 34 yc.com + 9 remote) against
`totalJobsCount=247` — a ~25-40% ceiling the §5 table will have to show,
but the census already measured the cheap fix: fetch C, the six city pages
(50 rows each, keyless, ~6 requests — startup-census §3.2), which with
client-side family filtering materially closes the gap. §1 row 6 says "1
page (no anonymous pagination — auth-walled beyond)" — true for
*pagination*, but the city pages are additional **fixed windows**, not
pagination, and the design's own exhaustiveness doctrine (§0) argues for
taking them.

**Amendment:** either add fetch C to §1 (6 requests, filter client-side,
dedup by job id per F1) or add a §5 gap-explanation line documenting the
accepted residual (~150 unlisted PM rows) as "auth-walled deep
pagination; city-page depth declined for politeness" — the honest version
of the ceiling.

### F19 — P3: 'yc_startup' as division-grade KEEP evidence — sound with caveats, and mislabeled

YC-backed = tech is a strong prior (YC selects venture-scale software-
heavy startups; board-curated), and HN Who's Hiring is a tech-community
thread by norm. Known counterexample classes, none fatal: YC has funded
hardware, biotech, climate, and consumer/CPG companies (a bare "Product
Manager" at a YC physical-goods company would be division-evidence-KRAFT-
kept where the same row at a non-YC CPG company gets G1B/G3-bucketed —
an inconsistency wave-2 will see); HN threads carry the occasional
non-tech employer. The label is the issue: `sector_evidence='division'`
asserts company-division evidence (the Walmart-Global-Tech class,
rolefamilies L241-247) — YC batch membership is *board* evidence, a
different (weaker but still KEEP-side) grade.

**Amendment:** keep the KEEP decision, rename the evidence grade
(`sector_evidence='board'`, reason `yc_startup`/`hn_whihiring`) so the
coverage/audit can distinguish measured division strings from
board-membership inference; wave-2 re-adjudicates the yc-sourced rows like
everything else (which F4 already requires).

### F20 — P3: politeness sleeps for the new fetchers are unspecified (dice is the exposure)

Existing fetchers sleep 1-3s between requests (adzuna L157, jooble L189,
indeed L220, li L274, gj L417). §1's fetch shapes for dice (56 RSC page
fetches of ~387KB), careerjet (35), muse (24), usajobs (35), findwork (17)
specify no inter-request sleep. Dice is keyless commercial scraping with
the round's biggest new request count — back-to-back hammering is the
fastest way to turn a measured-200 into a measured-403.

**Amendment:** one politeness column in §1's table (1-2s per source;
dice ≥1s), plus the findwork usage-header watch (census §1.13's caveat)
as a run-1 TODO.

### F21 — P3: assorted small gaps

- **SRC_US priors for the 10 new sources are absent** — the client-side
  default (`SRC_US.get(source) → None` → `_classify_loc`) happens to work
  for all of them (dice "…, FL"; yc "US / Remote (US)"→remote; muse
  "United States"; findwork null→ambiguous-kept), but §4's per-source
  prior table (S36 §4 doctrine: "no silent defaults") should be extended
  on paper — dice/careerjet leak 1-2/30 non-US rows by census measurement
  and client-side catches them; record that as the decision.
- **Local-vs-GHA fetch routing has no mechanism**: §4.1 implies local runs
  skip li/gj/muse/usajobs, but `main()` exposes no skip flags (`--gj-only`
  only; `sweep(skip_gj, skip_li)` is unreachable from CLI, L794-806). Add
  `--skip` args or accept muse/usajobs 403 verdicts as local-run noise
  (fail-soft, envelope-reported — but the §4.1 local re-sweep's envelope
  will show 2 dead sources, which the drift lane treats as signal).
- **The grammar fix's placement is implementable but unstated**: the
  noun-first `,\s*product\s+program` head-deny (L98-100) must land in
  `REDIRECT` (rolefamilies L38-54, which runs at classify step 2, *before*
  PM_CORE at step 6) — anywhere later and PM_CORE's noun-first branch
  (L79-80) short-circuits it exactly as it does today (the anthropic
  PIP-267864 row). Also note it fixes one of the 44 stale-family rows —
  the rest need F15.
- **HN month-granularity**: the adapter pins every row to the thread month
  (`YYYY-MM-01`, hn_whos_hiring L143) — fine for the ±1-day merge against
  dated rows only in the first days of a month; consider fetching the
  previous month's thread too (2 extra calls) for continuity, per
  census §2.5's Sept=392-comments measurement.
- **Wellfound adapter staleness**: census §3.4 — the in-repo
  `wellfound.py` role URLs 404; role_sweep needs a NEW fetcher (the
  design implies this but should say "new fetcher, do not reuse the
  registry adapter's role branch").

---

## Verdict

**AMEND** — fix before implementation, no new research round needed.

The design's evidence base is genuinely measured (engine census, startup
census, FP waves — all reproducible, all with probe logs), the aggregator
question is properly closed, and the filter amendments are well-tested
with guards. But as written it would ship: a merge key silently broken
for three new sources (F1), sector evidence destroyed by the merge it
feeds (F2), a mis-specified G1B routing (F3), a wave-2 scope that leaves
the round's own findings unadjudicated (F4), a GHA lane whose timeout and
secrets story were never re-derived (F5), an adzuna depth fix that
violates the design's own measured-not-asserted doctrine (F6/F7), and a
coverage table whose denominator and dedup foundations would make the
"ALL DATA COLLECTED" artifact overstate coverage (F7/F10). Every fix is a
design-doc amendment plus small, local implementation specs — none
requires re-probing (the only unverified items, Muse/USAJOBS row maps,
are pinnable from the first GHA run's page dump).

Required before implementation: F1-F7 (P0+P1). Strongly recommended this
round: F8-F18. Next round: F19-F21.
