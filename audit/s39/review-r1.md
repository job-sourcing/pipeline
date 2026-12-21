# S39-R1 — adversarial design review of DESIGN-S39

Reviewer: design-review sub-agent S39-R1, fresh context, READ-ONLY (one review
file + one worklog entry; no git ops, no code changes, no network probes).
Every load-bearing claim below was verified by RUNNING the repo's own code
(`role_sweep._classify_loc`, `rolefamilies.sector_verdict/company_seed_key`,
merge-rule simulations against `ingest/data/ui/roles-pm.json` — 2,937 rows,
snapshot 2026-10-15) and by re-computing the triage files' arithmetic.

Inputs actually read: `DESIGN-S39.md`, `usgate-bug-measurement.txt` +
`s39_usgate_bug_measure.py`, `probe-relay.md`, `triage-banks.md` (T1),
`triage-bigtech-allowlist.md` (T3), `triage-payers-industrial.md` (T2a),
`triage-midtail.md` (T2b), `scripts/role_sweep.py` (1,651 lines),
`ingest/jobsearch/rolefamilies.py`, `audit/s38_rolecampaign/review-r1.md`
(format model), `.github/workflows/role-sweep-pm.yml`,
`scripts/build_public_mirror.sh`, `audit/s38_rolecampaign/COVERAGE.md`.

## What holds up (verified, not assumed)

- **The P0 bug is real and the case fix is correct.** Reproduced:
  `_classify_loc("New York, NY") → non_us`, `("Austin, TX") → non_us`
  (`_US_STATE_TOKENS` uppercase L93-96 vs the `t.lower()` compare L115);
  `{t.lower() for t in _US_STATE_TOKENS}` fixes it. The `[^a-z.]+` token
  split DOES keep `'u.s.'` intact (verified: toks `{'u.s.'}` intersects
  `_US_WORDS` → us), and no code path lowercases differently — there is
  exactly one case bug.
- **'Remote - Canada' → remote → KEPT is the A-prime doctrine, not a leak**
  (D-S35-1: "global but non-remote is noise… otherwise quite useful"; S36
  note 5: remote-foreign = signal, kept, `us_status=remote`). gj/talent rows
  need no behavior change ('United States' locs already classify us via
  `_US_WORDS`). The design should *cite* D-S35-1 in §A1 rather than imply it.
- **The measurement's own numbers are honest where they exist**: 671
  recoverable across the 7 re-fetched sources, jooble 654, startup layer 14,
  FIXED residual drops 40. Corpus histograms match every triage file's
  premise (1,999 pending / 925 jd / 13 board; 453 staffing-flagged; no
  careerjet rows — "dead on every Azure lane run" confirmed).
- **The probe evidence is solid and the design follows it**: firecrawl
  `headers` forwarding works (usajobs relay via `data.usajobs.gov`), BuiltIn
  `?search=` SSR verified, Himalayas keyless cursor firehose verified,
  careerjet firecrawl-RELAY-BROKEN (both variants) — the union doctrine is
  the right consequence. The mirror's newest-wins-by-`ran_at` logic exists
  (`build_public_mirror.sh` L152-179) as §A5 claims.
- **T4'/T6'/T9' extensions verified faithful on the corpus** (Humana
  "Insurance Products & Benefits" fires; P&C/Underwriting/Majesco rows do
  NOT; J&J product-group-engineering ×3; Neumeric patient-support-programs
  ×1). The T1' lookahead guard works as claimed: Photon's "Product Manager
  Loyalty - B2B Automotive Parts Platform" is protected; SHD's "Aerospace
  and Defense Product Manager" fires.
- TECH_SEED ∩ PHYSICAL_GOODS_SEED = ∅ today (computed, both sides
  normalized) — no live roster/deny collision in the *current* seed lists.

The findings below are where the design is wrong, unverified, or missing.

---

## Findings

### F1 — P0: the seed-envelope union's dedup story is false for its main component, and the seed input format does not exist

§A5 (L88-97) + risk register (L260-263): "merge by the existing rules (exact +
cross-layer core±1d + dateless-donor)… **rid-dedup** + the exact-merge rules
absorb re-seeded rows (**the seed rows carry their rids**)" and "source/layer/
query preserved, **rid preserved** for rid-dedup".

Attacked by simulation of the actual merge block (role_sweep L1296-1343) and
by reading every fetcher's rid:

1. **Careerjet rows carry NO rid** (`fetch_careerjet` L613: `"rid": ""`), nor
   do jooble (L199), talent (L995), wwr (L318), arbeitnow (L375). The risk
   register's rid claim is false for the single biggest seed component
   (careerjet ~1,905 rows). gj's rid is query-derived (`gj:{q}:{title40}`,
   L447) so it doesn't dedup across queries either.
2. **Cross-engine same-layer duplicates mostly don't merge.** The exact rule
   (L1296-1307) keys on (title_norm, company_key, layer, day) — the seed's
   careerjet rows and the lane's fresh adzuna/dice/findwork rows are ALL
   l1.5, so the cross-layer ±1d `title_core` rule (L1324-1334, requires
   `cand._layer != r.layer`) can never fire, and the ±7d rule (L1313-1323)
   requires the SAME source. Simulated: identical title+company+day merges
   ('exact'); any title comma-tail ("Senior Product Manager" vs
   "Senior Product Manager, AWS"), company-string variant ("Amazon" vs
   "Amazon.com"), or ±1d day skew → **two kept rows**. Careerjet is an
   aggregator of the same ATS feeds adzuna/jooble/dice serve — this is the
   dominant overlap class, unmeasured.
3. **The dateless-donor rule is order-dependent**: a dateless seed row
   arriving BEFORE a dated fresh row never merges (simulated: 2 rows kept);
   arriving AFTER, it merges (1 row). §A5 never specifies where seed rows
   enter `all_rows`.
4. **No artifact satisfies the seed contract.** `roles-pm.json` rows are
   camelCase, carry `postedOn` (not `posted`), `id` (not `rid` — hash for
   non-rid rows), NO `query`, desc truncated to 4,000 (L1570-1584);
   `pm_inventory.csv` has rid+query but **drops desc entirely**
   (`_csv_bytes` L1603-1622, `out.pop("desc")`) — seeding from it loses all
   JD evidence and re-pends the 925 jd-resolved rows. The design must name
   the artifact and the field map.

**Amendment:** (a) spec the seed source + field mapping (extend the CSV
writer to carry desc, or map the UI row explicitly and accept desc[:4000]);
(b) spec arrival order — seed rows AFTER fresh rows (so dateless donors
merge); (c) replace the rid claim with the true mechanism (exact rule +
order), and add a dedicated counter (e.g. `seed_dup_absorbed` +
`seed_dup_residual`) so the double-count is measured, not assumed; (d) either
accept-and-pin the inflation or add one new merge semantic (intra-L1.5
cross-source `title_core`±1d) and drop the "No new merge semantics" sentence
— as written the design claims both. Re-derive the ~5,000 corpus pin from the
measured absorption.

### F2 — P1: the seed union silently converts the snapshot corpus into an accumulator with no staleness bound

§A5: "the lane's dispatch command seeds the archive's latest local envelope;
the local run seeds the lane's latest envelope… **Ledger stays cumulative**."
Today only the coverage ledger and drift series are cumulative — the
inventory/`roles-pm.json` is a per-run snapshot (rebuilt from `merged` in
`sweep()`). With mutual seeding, every prior union row re-enters every run:
rows whose postings have aged out of every live window (adzuna 45d, li/indeed
30d, the freshness doctrine the whole S38 corpus is built on) persist forever
via the seed; the "careerjet contribution carried via the seed" persists even
if careerjet later dies on HK too. The corpus stops being a freshness-bounded
snapshot and becomes a growing archive, which (i) invalidates the
family/seniority "distribution post-fold" pins as drift measures, (ii) defeats
the 45d re-harvest doctrine (A6), (iii) makes the corpus-doubling number
monotone-growing rather than ~5,000±500.

**Amendment:** bound the seed: only rows with `posted` ≥ N days (45-60, the
existing doctrine) are seed-eligible, and/or cap at the last K envelopes
(rather than "latest"), and state the corpus semantic explicitly
(union-of-bounded-snapshots). Pin the stale-row share (posted > 60d) at <5%.

### F3 — P1: the headline recovery number ~2,588 is not measured — the measurement artifact says 671, and the careerjet 1,905 is an extrapolation presented as measurement

§0 (L19-21): "**Measured** recoverable: ~2,588 pm-family rows/sweep (careerjet
1,905 + jooble 666 + startup layer 14 + others 103)". The measurement
(`usgate-bug-measurement.txt` + `s39_usgate_bug_measure.py`, sources list
L97-105) ran **7 sources and no careerjet**; its totals line: "usgate drops
OLD 711 -> FIXED 40 (recoverable: **671**)"; jooble recovered **654** (not
666); "others" = findwork 2 + talent 1 = **3** (not 103 — which is
suspiciously exactly T2a's 103-row payer/industrial cluster count). No
artifact anywhere in `audit/s39/` or the worklogs contains a careerjet usgate
measurement; 1,905 ≈ 2,322 pm-family (probe §d) × jooble's 82% drop rate — a
reasonable extrapolation, but not "measured", and it carries the whole
corpus-doubling prediction (~5,000±500 in §4). The ±500 band does not cover
the unmeasured component plus the unmeasured dedup absorption of F1.

**Amendment:** one cheap local run with careerjet added to the measurement
script's sources (careerjet works from HK) → real numbers; fix the §0
breakdown; restate the corpus pin as "~5,000±800 (careerjet volume and
cross-engine dedup absorption unmeasured)" or keep ±500 only after the run.

### F4 — P1: §A1's city allowlist has live foreign collisions the "US-dominant" claim doesn't cover, and the case fix itself introduces new state-token collisions

§A1(b) (L38-47): "Risk accepted: ~40 ambiguous-name cities (Washington,
Boston, Denver…) — all US-dominant in job-loc practice"; "single-token cities
only with len>2 ('nyc' yes, 'la'/'sf' no — foreign-collision guard)". Verified
against the measurement script's actual list (the de facto spec): the
classifier returns **us** for `'Vienna, Austria'`, `'Newark, Nottingham, UK'`,
`'Washington, Tyne and Wear, UK'` — vienna/newark/sterling/washington are in
the list and len>2, so the guard excludes only la/sf. Vienna is not
US-dominant in any job-loc practice. Separately, the case fix itself turns
`'Chennai, TN'` (Tamil Nadu) and `'Perth, WA'` (Western Australia) into **us**
(verified: tn/wa are state tokens) — a NEW leak class the design's
"Non-US leak risk unchanged" sentence (L45-47) doesn't cover, and careerjet
(the unmeasured engine, global feed) is exactly the source that serves
India/Australia rows. Also the spec's "matched as substring" fails on
"St. Louis, MO" (the period blocks the `st louis` substring — verified; only
the 2-gram path on `re.sub(r"[^a-z ]"," ",l)` tokens handles it), so the
normalizer must be specified, not implied.

**Amendment:** (a) add a foreign-country/city deny pass BEFORE the state/city
checks (india|australia|austria|uk|england|canada|singapore|germany|… word
match → non_us); (b) pin the exact city list in the design (the script's list
is the spec — drop vienna/newark/sterling or country-gate them); (c) spec the
normalization for the substring/2-gram paths; (d) add Chennai-TN / Perth-WA
to the 17-case pin table so the new collision class is at least pinned.

### F5 — P1: the agency grade's coverage claim depends on 17 staffing-brand additions the design never specifies

§B1 (L120-123): "'agency' — staffing-flagged rows (**is_staffing_company**)"
and the pin "agency grade ≈ staffing count" (L242). T2b §2 measured the agency
class at **196 rows, of which 61 rows / 17 companies are UNFLAGGED** (photon,
synechron, incedo-inc, govcio, lumen-solutions-group-inc, inspyr-solutions,
system-one, yoh-a-day-zimmerman-company, manpowergroup, next-step-systems,
ltm, j-vers-llc, bc-forward, clearbridge-technology-group, blue-signal-search,
producto, raft — no STAFF_TOKENS/STAFF_BRANDS match; "technical"/"resources"
masquerade as tech). `is_staffing_company("Photon")` fires on nothing. As
designed, the agency grade covers only the ~133 flagged pending rows; T2b's
handoff explicitly expects "the flag applied at fold". The design's own pin
("agency ≈ staffing count") would fail — unless the STAFF_BRANDS additions
land, which §B2-B7 never mention. T2b's owner-review note (GovCIO/Raft/
Photon/Synechron/Incedo post direct-FTE roles; reconcile agency vs
nontech-services) is also unresolved.

**Amendment:** enumerate the 17 agency keys (STAFF_BRANDS additions or a new
AGENCY_SEED keyed on companyKey) + the flag application at fold; decide the
direct-FTE exception (recommend: agency grade anyway, per T2b, with the
caveat recorded); restate the pin as "agency-grade rows ≈ 196 ± drift".

### F6 — P1: the sector-grade machinery has no precedence rule, mixed key spaces, and a silently-weakened honesty cap

§B1/§B2 (L114-143). Four concrete defects, verified in code:

1. **Deny-wins-by-default contradicts the design's own conflict resolution.**
   `sector_verdict` (rolefamilies L484-495) evaluates the G3 deny path FIRST
   (grocery substring → `physical_goods_seed_hit` → DIVISION_ALLOWLIST keys).
   The design says "T2a's JD-verified tech-lean WINS over T3's provisional
   nontech listing" for CACI/HII — but T3 §3 lists `caci*` and
   `hii-mission-technologies` as nontech, and B2's NONTECH_SEED spec ("T3's
   (mcdonald-s… fanatics, circle-k, stanley-black-decker, J&J…**)") is an
   ellipsis, not a list — an implementer merging T3 §3 verbatim creates a
   live TECH_SEED∩NONTECH_SEED conflict (computed: the conflict exists in the
   union as spec'd) that resolves deny-wins (bucket), the opposite of the
   design's stated intent. No disjointness pin exists.
2. **The DIVISION_ALLOWLIST key match is substring-on-company-string today**
   (L491-495: `if comp in org`). The 75 new keys include `citi`, `bny`,
   `usaa`, `humana`, `cigna` — `'citi' in "citizens bank"` is True, so the
   citi entry would deny-match Citizens Bank (a different BANK_SEED member).
   Exact-companyKey matching is new code, not a dict swap — the same class
   S38's F12 flagged.
3. **Mixed key spaces.** TECH_SEED keys live in company_key space
   (variant-mapped slugs) but L0 rows set `company_key` straight from the
   bundle (`project_l0` L1065 — the variant map is NOT applied), while
   NONTECH_SEED/T2a's lists are in `company_seed_key` space ("mcdonald s",
   "the cigna"). B2/B7 never say which normalizer each set keys on.
4. **The honesty cap was silently re-denominated.** T3 §5's pin: roster ≤35%
   **of pending** (currently 32.1% — a tight tripwire). B1 writes "roster ≤
   35% of kept rows" — computed: 642/2,937 = 21.9% today, ~12.8% at 5,000
   kept. The cap becomes vacuous exactly when the roster grows.

**Amendment:** state the precedence (TECH_SEED membership overrides deny
seeds; deny wins only for NONTECH_SEED members not in TECH_SEED), ship the
FULL seed lists (no "…"), add the disjointness pin
(`TECH_SEED ∩ NONTECH_SEED = ∅`), spec exact-key matching for the new
DIVISION_ALLOWLIST entries, state each set's key space (and run L0 keys
through the variant map), restore "≤35% of pending" (or give both numbers).

### F7 — P1: the N3B bank rule drifts from T1's measured calibration, has no terminal state, and its JD override cannot reproduce T1's own cited rescues

§B3 (L145-174). Four defects:

1. **Token-list drift.** T1's step-2 tech-division list is
   `technic*|technolog*|digital|data|platform|api|ai|ml|software|cloud|
   infra*|engineer*|cyber|security|automation|developer|aladdin|verint`; the
   design's is `technical|digital|data|platform|ai|ml|engineering|cyber|
   aladdin|technology` — **drops software, cloud, api, security, automation,
   infra, developer, verint**. JPM "PM – Global Security" (T1 tech), AmEx
   "Verint WFM PO" (T1 tech) silently stop rescuing. The bank-product list
   also drops T1's `consumer community banking` and `small business banking`.
2. **No terminal state.** T1's rule ends "4. else → **review**"; the design's
   rule has no else. If the mixed companies are encoded via
   DIVISION_ALLOWLIST, the current code's terminal is **bucket** (dropped,
   L505-511) — the ~32 review rows (JPM "Payments PM VP", BNY "PO (Margin
   Services)"…) get auto-bucketed instead of riding pending for JD triage,
   and T1's "~27 business FPs auto-dropped, ~32 review rows queued for JD
   triage" expectation doesn't materialize. The design also never says where
   N3B lives (sector_verdict? a new gate before it?).
3. **The jd_strong override is inert on the design's own example.** Verified
   on the shipped bundle: JPM "Utilities Product Manager, Vice President"
   (adzuna) carries a 500-char hackajoy stub — `_JD_STRONG` = False, weak=1;
   the "Digital Utilities… platform product management" text T1 read is not
   in the shipped desc. Same for the P&G "Sr Technical Product Manager –
   Walmart Customer Team" row (JD_STRONG=False; T2a's "JD has roadmap" does
   not reproduce) and BNY payroll (JD_STRONG=False). Adzuna descs are ~500
   chars — T1/T2a's JD-informed calls were made on text the pipeline
   demonstrably does not carry, so the fold will land at T1's *title-regex*
   numbers (JPMC 14/3/11, BNY 8/0/14, −15% tech, 0 known FPs), not the
   JD-informed ones the design quotes.
4. **BANK_SEED is an unacknowledged subset of T1's mixed list** — Morgan
   Stanley, BlackRock, Goldman, State Street, LPL, Capital Group, LSEG,
   PEAK6, Empower, Northern Trust… are absent, so their business-side rows
   never reach the rule at all. State the scope decision.

**Amendment:** carry T1's token lists verbatim; spec the terminal
(`pending`, reason `bank_review`) and the rule's home (inside
`sector_verdict`, before the pending return, after the deny path); for the
JD-dependent rescues either (a) add division-allowlist entries for the
JD-verified cases (jpm `digital utilities`, p&g `information technology`, …),
(b) spec a JD re-fetch queue for the 32 review rows (T1's handoff), or (c)
accept the title-only outcome and say so — currently the design implies
rescues its mechanism cannot deliver.

### F8 — P1: the B5 screening-post regex, as written, compiles to a 3× undercount — and the design's "13+12" claim needs a rewrite to hold

§B5 (L188-200) reproduces the wave-2 regex "verbatim" as a multi-line block.
Verified: compiled with `re.I | re.VERBOSE` (the repo's standard, and the
only way the block's line structure compiles), whitespace-stripping kills
every space-sensitive compound arm — it fires **10** corpus rows; compiled
properly as a single-line alternation it fires **30** (the wave-2 25-row
class + 5 adjacent). The repo's own doctrine pins exactly this hazard
(rolefamilies docstring L21-23; the S36 review's "unstated re.VERBOSE
requirement… would break the test suite as written"). Even properly compiled
it misses ≥2 of the wave-2's own 25 targets ("Business Analyst and Project
Manager, Product Owner" — the 2nd arm wants "business analyst AND product
owner" directly; "Senior BA / PO – WealthTech" — 'BA' abbreviation not
covered by arm 2), and arm 1's bare `ba` alternative has no trailing `\b`
("PM/Banking", "PO/Backup" would fire; 0 hits in today's corpus, latent for
the agency-dense careerjet/jooble recovery). The guard class is safe
(verified: Motion's "Senior Product Manager / Payments & Agentic Commerce /
NYC", "Principal/Senior PM", "Lead PM / Head of Product" all do NOT fire),
and the `with X experience` arm's 7 current fires are all consultancy/staffing
rows — defensible, but the mix changes when the corpus doubles.

**Amendment:** rewrite as a single-line alternation (or `\s+` forms +
re.VERBOSE), state the compile contract explicitly, add `\b` after the `ba`
alternative, add the two missed targets to the pin battery, and re-measure
the FP surface on the post-fix corpus (the 12-row unflagged consulting class
stays owner-review, as designed).

### F9 — P1: §A2's host switch would change the DIRECT leg to a host never tested direct

§A2 (L60-63): "fetch_usajobs: **switch host to data.usajobs.gov**, route
through firecrawl… when direct urllib 403s; the Azure lane tries direct
first, falls back to firecrawl." The probe verified `data.usajobs.gov` only
**through firecrawl**; the S38 census verified the key from US egress on
**api.usajobs.gov** (the current direct host). If "switch host" applies to
the direct leg, the Azure lane's working path is replaced with an untested
one (and `ResultsPerPage=50` is unverified on the data host — the probe used
10). The design should not silently change the host for the direct path.

**Amendment:** api.usajobs.gov remains the direct-lane URL;
data.usajobs.gov appears only inside the firecrawl relay URL; pin
ResultsPerPage behavior on the first relay run.

### F10 — P2: measured G1B' FPs and latent guards — 'Co-Packaged Optics' is a false positive today; bare `x-?ray` is a latent software FP

§B4 (L176-186). Corpus-tested: T1' fires **12** rows — 11 intended
(HNI/SHD/Uline/HellermannTyton/Xenon ×2/IronRidge/Cypress/ClifyX/Eagle/Jobot)
plus **'Business Unit Leader for Co-Packaged Optics (CPO)' @ Advanced
Technology Search — a false positive** (`packag\w*` matches "Co-Packaged";
co-packaged optics is silicon photonics, not physical-goods packaging).
T2' `\bx-?ray\b` fires 0 current rows but fires on "Product Manager, AWS
X-Ray" and "Senior PM – Xray Security Scanning" (AWS X-Ray is a tracing
service) — the recovered corpus will surface AWS product rows. T7'
(`product\s+control\w*`) is an amendment of the EXISTING G1B T7
(rolefamilies L273 `\bproduct\s+control\b`), not a new rule — the design
doesn't note it, and `control\w*` newly catches "Product Controller" bank
titles (probably intended — say so). The T1' guard's false-negative side is
acceptable (rescue-first): "Aerospace and Defense PM, Mission Systems" is
guarded out.

**Amendment:** guard `packag\w*` against optics/CPO (`(?!.{0,30}\boptics\b)`
or exclude "co-packaged"); gate bare `x-?ray` on medical context
(imaging|diagnostic|radiolog) or drop the bare token; add both rows to the
pin battery; note T7' amends G1B T7.

### F11 — P2: the new fetchers have no SRC_US priors, no loc-form spec, and no rid — the S38-F21 "no silent defaults" class, plus a BuiltIn drop-leak

SRC_US (role_sweep L1198-1204) has no entry for `builtin` or `himalayas` →
silent client-side default, exactly what S38 F21 made the design fix on
paper for the last batch. BuiltIn cards render "N Locations" for multi-loc
roles (probe §b) — `_classify_loc("3 Locations")` → non_us → **dropped**
(verified classification; no loc-word match). Himalayas rows carry
`locationRestrictions[]` ("United States" / "Worldwide" / "North America") —
"North America" classifies us via the 'america' token (includes
Canada/Mexico), "Worldwide" → non_us, and no rid spec exists (the API's
`guid` is the obvious rid; without it, weekly re-walks rely on the ±7d
same-source rule only).

**Amendment:** extend the prior table for both sources; rule "N Locations"
→ ambiguous (kept, flagged) rather than non_us; spec the himalayas
loc→`loc` mapping (join locationRestrictions) and rid=`him:{guid}`; state
the politeness sleep (30 pages vs the trio's 3 requests — 10× the trio
pattern for ~20 PM rows; fine, but say why and sleep ≥1s).

### F12 — P2: the verification plan's pending arithmetic doesn't reproduce, and two load-bearing pins are missing

§4 (L242-243) / §B1 (L124-126): "pending count drops from 1,999 to **~600**
expected (banks 66 + mixed business-side 61 + unknown mid-tail + board rows)"
and §3: "the **~600-row unknown mid-tail (685 companies × 1.28 rows)** stays
pending". The parenthetical computes to **877**, not 600 (T3 §4: unknown
mid-tail = 878 rows / 685 companies); banks 66 + mixed 61 + unknown 878 +
board 3 ≈ **1,008**, not 600 — the design's own cited inputs don't reach its
own number. There is also an untracked **~84-row double-count** between T1's
253-row bank cluster and T2b's mixed table (bny 22 + jpm 20+3 + citi 14+6 +
capone 6 + usaa 4 + jpmorgan-chase 3 + blackrock 3 + barclays 3 + nyl 3 —
T2b's slice claims "none in the T1 banks slice" yet lists them). Expected
post-fold pending is ~850-1,050 by the inputs' arithmetic. Missing pins:
(a) **usgate_non_us post-fix ≈ 40±30** (the counter that proves the fix
landed without over-inclusion — a collapse to ~0 means the city list
over-fires; ~700 means the fix didn't land); (b) a seed-union dup counter
(F1); (c) residual-dup **re-decomposition** on the doubled corpus — the
"93% non-dup" (COVERAGE.md L45) was measured without careerjet.

**Amendment:** show the pending T-account (roster 660 − agency 196 −
T2a/T1/T2b resolutions + the 84-row overlap correction), fix the 685×1.28
line, widen the pin to the honest range, add pins (a)-(c).

### F13 — P2: no credit/runway or lane arithmetic for the three new firecrawl consumers

Probe accounting: 1,157 credits remaining. Per run: usajobs 12 + builtin 12 +
gj 7-21 (retry ladder) = **31-45**; weekly cadence ≈ 135-195/month + monthly
`--full` extras → **runway ~5-8 months**. The design asserts "~12
credits/run" for usajobs only and never states the fleet rate or runway (the
S38-F17 class). The yml is untouched: the dispatch command needs the
`--seed-envelope` flag, the runtime grows ~8-12 min (builtin waitFor 3000 ×12
+ himalayas 30 pages + the seed re-gate of ~3,000 rows) — the 90-minute
timeout holds, but the design should say so (and the S38 F5 discipline was:
show the arithmetic).

**Amendment:** one budget paragraph: per-run credits, monthly fleet,
runway vs 1,157, preflight implications (`CREDIT_PREFLIGHT_MIN=200` now
guards ~4 runs of headroom), yml diff list (dispatch flag + env + runtime
comment).

### F14 — P2: Mercury's T1-vs-T2b owner-call conflict is silently resolved

§B3's FINTECH_GUARD contains mercury (T1: guard-keep, all 3 rows). T2b's
unknown table: mercury 3 rows = **owner call** (identity mercury.com vs
Mercury Financial unresolved; "the 'Consumer Credit Card' row fits Mercury
Financial" — a lender, i.e. a literal bank-product title). The design takes
T1's side without recording the decision. Given the titles are literal
bank-product tokens at an entity whose charter identity is unresolved,
guard-keeping is NOT the safe default the design assumes. Payoneer's
guard-keep is defensible per T1's calibration (payments-platform company;
"PAYO Digital Bank" is its fintech product line).

**Amendment:** route mercury's 3 rows to pending with a D-entry (or record
the owner call explicitly); keep Payoneer guarded with its pin.

### F15 — P3: assorted small gaps

- §A1 tests: "the 17-case table from the measurement script" — the script's
  sanity line has **7** cases; the 17-case table needs to be written (and
  should include the F4 collision cases).
- §A6 wellfound: "drop rows with empty titles early (they inflate raw
  counts, **75/80 rows**)" — the measurement says 80 raw / 5 pm-family; the
  empty-title subset is unverified (75 conflates non-PM-family with empty).
- §B6 (multi-agency pair dedup): sound and conservative (adzuna-only,
  staffing-flagged, loc-prefix-matched), but it IS a new merge semantic —
  reconcile with §A5's "No new merge semantics" sentence; also state that
  the city-suffix strip applies to the merge key only, never the shipped
  title.
- §B2 DIVISION_ALLOWLIST haystack: the design extends to company+title
  (T3's requirement) but T2a's calibration used company+title+**JD** (HCA
  "ITG", Boeing "Mission System Software", Penn "PennDnA" live in the JD
  only) — those ~3-8 rows won't rescue under company+title; either accept
  (they stay pending) or spec the JD leg with its boilerplate risk.
- §B7: verified reproductions of T2a's normalization gaps
  (`'procter &amp gamble'`, `'the cigna'`, `'stanley black &amp decker'`) —
  and one more the triage missed: `'The Vanguard Group' → 'the vanguard'`,
  and **vanguard is in the design's own BANK_SEED** — the leading-the strip
  is load-bearing beyond Cigna.

---

## Verdict

**AMEND** — fix before implementation; no new research round is needed
(F3's careerjet measurement is one cheap local run, not a probe round).

The design's foundation is genuinely measured where it counts: the usgate P0
is real, the case fix is correct, the transport probes are live-verified,
the triage evidence base is row-level and reproducible, and the G1B'
extension battery mostly survives adversarial corpus-testing. But as written
it would ship: a seed-envelope union whose dedup claims are false for its
main component (F1) and which silently converts the corpus into an
unbounded accumulator (F2); a headline recovery number that is an
extrapolation presented as measurement (F3); a city allowlist with live
foreign collisions plus new state-token collisions the fix itself
introduces (F4); an agency grade whose coverage claim fails its own pin
(F5); a sector-grade machinery with no precedence rule, mixed key spaces,
and a silently-weakened honesty cap (F6); a bank rule that drifts from its
measured calibration and whose JD override is inert on its own cited
example (F7); a screening-post regex that compiles to a 3× undercount (F8);
and a host switch that would break the one working direct path (F9).

Required before implementation: F1-F9 (P0+P1). Strongly recommended this
round: F10-F14. Next round: F15.
