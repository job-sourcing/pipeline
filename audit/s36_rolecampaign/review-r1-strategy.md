# REVIEW R1 (STRATEGY) — DESIGN-S36 Role-Keyed Sweep: Tech Product Management

> **Reviewer**: S36-R1 (adversarial, STRATEGY focus — regex/taxonomy
> details deliberately left to the R2 reviewer).
> **Verdict**: **ANOTHER-ROUND** — the architecture (role-keyed
> inversion, free-first layers, separate envelope, L4 narrowing,
> dropped-verdict audit trail) is sound and doctrinally aligned with the
> sibling's layered-source doctrine. But the evidence base contains one
> fabricated premise (P0: G2's sector signal does not exist) and a
> non-exhaustive source census (P1-1: 6+ live role-searchable engines
> missed, two of them larger than every designed layer combined) — and
> those two items change the answer to exactly the questions the owner
> asked to get right (layer order, budget, primary engine). v2 with the
> amendment list below, then a focused round-2 verify.

## 0. Verification log (all live-measured 2026-10-14, HK egress unless noted)

Everything re-measured by this reviewer; nothing taken from the design
on faith where a cheap re-measure existed.

| Claim in DESIGN-S36 | Re-measured | Result |
|---|---|---|
| L2 aggregator numbers (remoteok 99/5, jobicy 200 tag-ignored, remotive 15-fixed, arbeitnow 300/9) | re-ran `probe_aggregators.py` | **reproduced exactly** (remotive: 15 rows, 0 PM-titled) |
| bundle PM floor 169 rows / 20 companies | same probe | **168/20** (regex delta; immaterial) — but the probe reads the LOCAL UI copy `jobs.json` = **8,083 rows, stale vs canonical 8,088×178** (export #44). Evidence pulled from a stale mirror, not the manifest. |
| firecrawl credits "1,202 remaining (not ~405)" | free `GET /v2/team/credit-usage` | **CONFIRMED: remainingCredits=1202, planCredits=1000, period 2026-09-24→10-24**. HANDOFF's ~405 is stale — the design is right, the HANDOFF needs the refresh. |
| "the 284-watch roster … are pre-vetted tech/global-tech employers" (G2-b) | read `ingest/data/board_watch/config.json` (284 watches, 213 distinct companies) | **FALSE — see P0-1.** Zero watches carry a sector field; the roster includes Haidilao, Pop Mart, MINISO, Mixue, HeyTea, Chagee, GE Appliances, Midea America, Skyworth, TCL, Hisense, SHEIN, Temu, JD.com, COFCO International, Weee!, GrubMarket, Fuyao Glass, CRRC, SANY, Weichai, Mandarin Oriental, GrubMarket, WuXi/Pharmaron-class CROs. |
| "roster carries census sectors" (G2-a) | same config | **the field does not exist** (0/284). The design conflates the SIBLING's `roster.json` (Wikidata gaming census, carries sectors) with the ARCHIVE's watch config (carries label/board/company/country/li_variants/slice_locations only). |
| L2 = the free-aggregator layer, "~5-10 US-PM rows total" | new probes below | **the verdict is an artifact of probing only the ra adapter's 4 APIs** — see P1-1. |
| new-source liveness (the design has no rows for these) | one call each, keyless or already-owned keys | HN Algolia: **LIVE keyless** (Oct 2026 thread `49922569`: 266 top-level comments, **15 PM-family**; 513-LOC adapter already in-repo). WeWorkRemotely `/categories/remote-product-jobs.rss`: **LIVE keyless** (200, 20 items, **9 PM-titled**: Lattice Lead PM, Oportun Principal PM, Expel PM, Wrike GPM, Smartsheet GPM). Workable global `?query=product manager`: **LIVE keyless** (20/20 PM, global-heavy: Paris/Bengaluru/London/Singapore). jobspy→**Indeed guest** `search="product manager"`, US, 30d: **LIVE keyless, 10/10 US PM rows** (DoorDash, BILL, Penn Medicine, RocketRez…). **Jooble** (stored `JOOBLE_API_KEY`): 200, **totalCount=69,191** US matches, 14/20 PM on page 1 (Akamai Principal PM, 1Password Director of Product, Disney Director of Product). **Adzuna US** (stored keys): **count=130,182** for `what="product manager"`, `max_days_old=30`, 50/50 PM page 1. **Findwork** (stored key): 200, 100 rows, 4 PM-titled (`search` param weak → client-side filter). **Careerjet**: 403 from HK even with Referer (keyed; previously live — re-verify from GHA or via the allowlist script). **USAJOBS**: 403 direct (keyed, Akamai geo-block; ZenRows fallback exists — marginal for tech PM). **The Muse** public API: 403 from HK (keyless — re-verify from GHA before any verdict). |
| separate envelope won't collide with the 284-watch machinery | read `build_ui_bundle.py` (globs `workday/*_us_fulltime.csv` + board_watch config only) and `drift_alert.py` (reads `board_watch/{label}.runs.jsonl` + `drift_baseline.json`) | **CONFIRMED**: `ingest/data/roles/` cannot leak into the company bundle or the drift labels. The no-watch-state call is mechanically sound — but see P2-1 for the path-level gaps. |
| role-sweep Wed 12:00Z slot | checked lane crons + concurrency groups | **clear**: gj 10:25Z (+30m timeout), ra 11:23Z (+20m), export 22:17Z; each lane its own group (the S32 #98 class avoided). |
| mirror safety of the audit-dir probe scripts | read `build_public_mirror.sh` | `audit/` is excluded from the mirror — the hardcoded firecrawl key in `probe_gj_role.py` does NOT reach the org repo (it does live in the private repo — P3-4 hygiene). |

---

## 1. P0 findings

### P0-1 — G2's sector-evidence premise is false: the "tech-employer census" does not exist, and the roster is not one

**Evidence** (all direct, this session):
- `ingest/data/board_watch/config.json`: 284 watches, **0** carry any
  sector field. G2's priority (a) — "the company's existing roster
  sector" — is a no-op on this pipeline.
- The roster's 213 distinct companies include Haidilao (restaurants),
  Pop Mart / MINISO / Mixue / HeyTea (retail/consumer), GE Appliances /
  Midea America / Skyworth / TCL / Hisense / Tineco / VeSync
  (appliances/CE), SHEIN / Temu / JD.com (retail e-commerce), COFCO
  International / Weee! / GrubMarket (grocery supply chain!), Fuyao /
  CRRC / SANY / Weichai (manufacturing), Mandarin Oriental
  (hospitality), and a WuXi/Pharmaron/GenScript/Medicilon CRO block.
- The design's own L0 floor: the bundle's PM-titled rows include
  `haier`, `midea`, `genscript`, `jd-com`, `skyworth` — the exact
  non-tech-PM class the owner asked to filter ("retail/grocery class").

**Why it's P0**: the grocery filter is the owner's #1 hard requirement
("robustly filtered out"), and the design declares its load-bearing
gate on a signal that (a) does not exist and (b) would actively
auto-PASS appliance/grocery/retail conglomerates if it did (G2-b:
"roster + bundle = pre-vetted tech employers"). A Haier-US "Product
Manager, Refrigeration" row merges into the role inventory clean.
This is the same finding class as S34's case-sensitivity bug and S35's
true-drop-2,089: a measured premise that turns out false, changing the
shipped behavior.

**Amendment proposal** (concrete, minimal):
1. **Invert G2 from "known-tech ALLOW" to "tech-EVIDENCE-REQUIRED"**:
   a PM row ships with `sector_evidence ∈ {tech, jd, roster_neutral,
   ambiguous}` where roster membership is explicitly NEUTRAL (no
   signal either direction), and the positive tech signal is (i)
   JD-content markers (existing list is fine, extend beyond retail —
   see below), (ii) company-level tech evidence: tech-division markers
   in title/company text ("Target Tech", "Roundel", "84.51°", "Walmart
   Global Tech", "GM Digital/Ultifi"), (iii) for recurring unknowns,
   the repo's OWN sector machinery — `s23_sector_census.py` +
   `sector-probe.yml` + `ats_seed/` census dirs (the SKILL §26.1
   sector-expansion flow) — instead of a fabricated roster field.
2. Record the ambiguity class honestly: `sector_evidence=ambiguous`
   rows are UI-visible but flagged (the design already surfaces
   `sector_evidence` — keep that, add the neutral/ambiguous values).
3. Pin the L0 disposition explicitly: L0 PM rows at haier/midea/
   genscript-class companies are dropped-with-verdict (owner's filter)
   or kept-as-flagged — an owner decision recorded in DECISIONS.md,
   not a silent default.
4. Extend the non-tech exclusion beyond retail/grocery: the design's
   own L1 probe evidence (GM; Veeva is healthtech-fine, GM is not) and
   my Indeed probe (Penn Medicine "Lead Product Manager") show the
   industrial/healthcare-admin/finance PM class leaks through a
   retail-only marker list. The owner asked for "non-tech PMs
   (retail/grocery class)" — the *class* is non-tech-PM, retail is the
   example. Make that an explicit policy decision with the
   tech-evidence-required gate as the recommended default.

---

## 2. P1 findings

### P1-1 — The source census is not exhaustive: 6+ live role-searchable engines missed; the strategy's "two volume engines" framing and the "aggregators are thin" verdict are artifacts of probing only the pipeline's existing 4 free APIs

**Evidence** (one call each, this session, per §0):
- **Adzuna US** (keys already stored + verified live):
  `count=130,182` postings matching "product manager" in the US with
  `max_days_old=30`; server-side role+geo+recency filters; 250 req/day
  free tier; description field present (G2 JD markers can fire).
- **Jooble** (key already stored + verified live): totalCount **69,191**
  US matches; page 1 = 14/20 PM-titled with real quality (Akamai
  Principal PM, 1Password Director of Product, Disney Director of
  Product).
- **jobspy→Indeed guest** (keyless, repo integration already built and
  live-verified in SOURCE_AUDIT): 10/10 US PM rows in one call; Indeed
  is ~30-40% of US job volume per the repo's own audit — this is the
  single biggest free role-searchable US engine, and the design has
  zero rows for it.
- **WeWorkRemotely** product-category RSS (keyless): 9 PM-titled of 20
  items, US/remote, high quality — a role-keyed feed that costs 1
  request/week.
- **HN Who-is-Hiring** (keyless): 15 PM-family postings in the current
  month's thread; a 513-LOC adapter already exists in
  `jobsearch/sources/hn_whos_hiring.py`; the sibling's design pinned it
  live with "defer v1.5 (thread+comment parse cost)" — the parse cost
  is already paid for in this repo.
- **Workable global search** (keyless): PM-queryable, global-heavy (thin
  US slice, but free).
- Careerjet (keyed, 403 from HK today — re-verify from GHA), The Muse
  (keyless, 403 from HK — re-verify from GHA): both plausible, both
  unmeasurable from this egress; the design has no rows for them
  either.

**Why it matters strategically**: the design's §1 concludes
"free-aggregator total US-PM yield: ~5-10 rows … LinkedIn-guest +
Google-Jobs as the two volume engines, free aggregators as closure."
That verdict generalizes from the ra adapter's 4 remote-only APIs
(universes of 100-300 rows). The measured truth: the free/owned-key
role-searchable tier yields **hundreds to thousands of US PM rows per
week** (adzuna 250 req/day × 50/page alone), which flips the layer
order and the credit budget: **gj becomes the paid differentiator (the
aggregator-of-aggregators view + inline JD), not a volume necessity.**
The root cause is a skipped census step: the design never inventoried
the repo's own 25-source registry (`ingest/SOURCE_AUDIT.md`, 19+
adapters with live-verification history) or the `.env` key inventory
(adzuna/careerjet/findwork/jooble/usajobs all present). The
north-star doctrine is census-FIRST; this campaign's source census was
inherited, not performed.

**Amendment proposal**:
1. Insert an **L1.5 "keyed free-tier aggregators" layer** (keys already
   owned + verified): adzuna (primary: server-side role+US+recency,
   description present), jooble (volume; needs snippet-only JD → G2
   falls back to title/company evidence), findwork (client-side PM
   filter). Budget: ~20-40 requests/week total, 0 credits.
2. Add to **L2**: WWR product-category RSS (1 req/wk), HN who-is-hiring
   (2 req/month, adapter exists), Workable global query (1-2 req/wk,
   usgate required). Keep the existing trio as-is.
3. Add **jobspy→Indeed** as an L1-class engine (guest-scrape class —
   same acceptance as linkedin-guest; measure its GHA-Azure wall
   characteristics in week 1 before promoting it past politeness floor;
   Indeed's wall class is unknown from Azure egress).
4. Re-rank the engines in §0: free tier (L1.5+L2+jobspy-Indeed) = the
   volume floor; **L3 gj = the paid differentiator** (inline JD + the
   LinkedIn/Indeed syndication view); L1 li-guest = the
   politeness-capped, JD-less depth layer (secondary, see P1-4).
5. Careerjet + The Muse: one GHA-lane probe each in week 1 (both 403
   from HK today); add if live.
6. Amend the §1 "honest strategy" paragraph: the free tier is not thin;
   what IS thin is the remote-only trio. The correct one-liner: "the
   free keyed tier is the volume floor, Google-Jobs is the
   aggregator-of-aggregators differentiator, LinkedIn-guest is
   depth, direct boards are canonical."

### P1-2 — No usgate contract for the role inventory (and L0's merge source is unpinned)

**Evidence**: the design pins family/seniority/source/remote facets and
a dedup key, but no `us_status`/`us_evidence` column anywhere (§2.4,
§4). Meanwhile: arbeitnow is EU-heavy (its own probe sample: Munich,
Exeter, Paris-class rows), Workable is global (probe sample: Paris,
Bengaluru, London, Singapore), WWR/HN are global-remote, jooble
`location=usa` still leaks. The sibling's doctrine pins exactly this
(usgate L6, per-source priors, `us_evidence` "no silent defaults"), and
the archive's own D-S35-1 A-prime gate is the live precedent (foreign +
non-remote = noise; remote-foreign = kept).
Also unpinned: the L0 merge reads "the existing bundle (8,083)" — the
LOCAL stale UI copy; the canonical is the gated export #44 = 8,088×178
via the manifests. Which one the inventory merges from decides whether
L0 inherits the A-prime gate or not.

**Amendment proposal**: adopt the sibling's usgate contract verbatim
(per-source priors: li location=US + f_TPR → us; adzuna us-endpoint →
us; WWR/HN "remote" → us_status=remote (kept per D-S35-1 semantics);
arbeitnow/Workable → client-side classify with us_evidence); merge L0
from the gated export manifests, and record the
remote-foreign-keep-carryover as a DECISIONS.md entry (D-S35-1
semantics extended to the role envelope) rather than leaving the
divergence silent.

### P1-3 — G3's hard company-deny contradicts the sibling's learned doctrine and over-filters legit tech PMs; the seed also contradicts the design's own seeding rule

**Evidence**:
- The sibling's vertical-sweep design (its §L5 gambling exclusion)
  learned the exact lesson: *"Konami-class ambiguity resolved at TITLE
  level (KDE game roles stay; Konami Gaming casino roles go)"* —
  company-level blanket exclusion was explicitly rejected in favor of
  title-level resolution with the company list as fallback.
- The concrete S36 cases: **Target** (Target Tech / Roundel employ
  real tech PMs), **Walmart** (Walmart Global Tech / Walmart Connect),
  **Kroger** (84.51° — Kroger's data-and-tech subsidiary, a genuine
  tech employer), **Nike** (Nike Digital). A blanket G3 company deny
  drops every one of these; the owner's own tracked roster already
  contains retail/consumer companies (Pop Mart, SHEIN, Temu), so
  "company = retail" is demonstrably not "role = non-tech-PM".
- Internal contradiction: G3 says "**Seeded from the G1-hit triage, not
  guessed**" — and then names ~17 guessed companies in the same
  paragraph.

**Amendment proposal**: G3 fires on (company-in-deny-list AND
no-tech-division evidence) → the row routes to
`dropped-by-nontech.csv` with `reason=g3_deny, recoverable=true` and is
UI-hidden-by-default but toggleable — a review bucket, not a delete.
Add a tech-division allowlist inside denied companies (the four cases
above as the seed). Ship G3's company seed EMPTY (or minimal:
pure-grocery chains only) in v1 and grow it from week-1 G1-hit triage
per the design's own rule. ~30 as a steady-state size is fine; ~30 as
a v1 pre-guess is the wrong direction of the doctrine.

### P1-4 — The L1 budget line is internally incoherent, and the "co-equal volume engines" designation overrates LinkedIn-guest

**Evidence**: §3's L1 row reads "14 variants × 10 pages × 10 cards =
1400 req-cap, politeness-capped: 100-200 cards/run". Both cannot be
true; under the measured 429 wall (page-0 429 after 2 same-IP hits,
HK; GHA intermittent), the operative budget is ~100-200 cards = page-0
of each variant, i.e. **L1 is a page-0-per-variant layer** — "10
pages" is fiction. Second: L1 cards carry no JD (probe + adapter
confirm: title/company/location/date/applicants only), which means
G2's JD-marker path — the strongest sector signal — **cannot fire on
L1 rows at unknown companies**; those rows ship with
`sector_evidence` blank under the current design. Meanwhile gj cards
carry the JD inline (S33 adapter), and the new L1.5 adzuna rows carry
descriptions. So the layer the design lists first is simultaneously
the most rate-limited AND the most sector-blind.

**Amendment proposal**:
1. Rewrite the L1 budget line honestly: "14 variants × page-0 (10
   cards) ≈ 140 cards/run; depth pages only for the top 2-3 variants;
   no page-depth under a 429 response" (the S33 ladder governs).
2. **Tier the variant census** (§2.4): 6-7 core variants weekly
   (`product manager`, `senior product manager`, `technical product
   manager`, `group product manager`, `director of product`, `head of
   product`, `product owner`), the remaining 7-8 (VP/principal/
   associate/junior/PMM/TPM/program-manager-technical) monthly-rotating
   — variant overlap on relevance-sorted page-0s is high (the
   multi-query lesson was for COMPANY queries where entities differ);
   tiering frees ~half the gj credits for runway and matches the
   overlap reality.
3. Declare the engine order explicitly (see P1-1 amendment 4).
4. Add a **free firecrawl credit-usage preflight** to the
   role-sweep lane (this reviewer verified the endpoint is free and
   accurate: 1,202 today) — fail-loudly below a threshold; also pin the
   budget arithmetic fleet-wide (existing gj lanes ≈ 21/mo + role 14/wk
   ≈ 60/mo → ~81/mo total; "~86 weekly runs of runway" counts only the
   role lane and ignores both the fleet burn and the unknown
   refill semantics of the 1000-plan).

---

## 3. P2 findings

### P2-1 — Envelope integration: the no-watch-state call is RIGHT, but three path-level gaps would re-create the S36-open P0 incident class

**Evidence**: this session's own worklog (S36-open) is the exact risk
precedent: S35's new artifacts committed org-side only → forward-rsync
`--delete` wiped them. The design names the triple rule but does not
pin paths.
**Amendments**:
1. Put `pm_sweep.runs.jsonl` + the sweep's drift baseline series
   INSIDE `ingest/data/board_watch/` — that directory is already
   mirror-safe, already back-synced, and already drift_alert's
   WATCH_DIR (zero new mirror rules for the ledger; sweep-mode in
   `drift_alert.py` reads it like any label series, namespaced
   `roles:pm`).
2. The envelope CSVs (`ingest/data/roles/*`) get the full triple rule
   (workflow rescue globs + mirror back-sync + git-add pathspecs) —
   enumerate them in the design, not "the S35 pattern" by reference.
3. `roles-pm.json` should be built INTO `ingest/data/ui/` (rides the
   existing ui/ mirror sync) + the S33 dual-copy durability step
   (`/home/z/my-project/public/data/` AND the job-explorer clone +
   commit). The design's §4 mentions the UI surface but not the
   durability step that S33 added for exactly this.

### P2-2 — Closure tracking: the ≥2-postings L4 trigger never accumulates under query-replace; class names are muddled; the join key is unpinned

**Evidence**: §0 pins the envelope as query-replace (correct for
aggregator search); §3's L4 rule triggers at "≥2 PM postings
discovered" — but a company posting 1 PM job/week for 4 weeks never
reaches 2 in any single snapshot. §5's three classes
(`roster_board | aggregator_only | uncovered`) overlap: an
`aggregator_only` company IS uncovered pre-onboarding; "uncovered"
is unmeasurable as stated (you cannot enumerate companies that did
not surface).
**Amendments**: make the closure ledger **cumulative and durable**
(company → first_seen, last_seen, weeks_present, max_consecutive,
cumulative_pm_rows) — the trigger fires on cumulative count ≥2 over a
rolling 8-week window; rename the classes to
`onboarded_board | aggregator_only | deferred_queue`; join on the
S35 companyKey/company_norm (uid-stable) — the design's title+company
dedup does not survive "Anker (US)" vs "Anker Innovations" vs the
roster's li_variants; and pin the L4 onboarding guard: new companies'
li_variants must pass `_validate_variant_uniqueness` (the
EcoFlow/MINISO/CelerData collision class fails loudly at config load —
good, but the design should say the onboarding step must run that
check, since role-discovered companies will collide with existing
licompany contract variants more often than board-watch discoveries
did).

### P2-3 — L4 v1 "report-only" is half-right; make it probe-and-report (slug-probing is free and the machinery exists)

**Evidence**: the design defers L4 to "a report, not code, for v1" —
but its own L4 rule already calls for board-discovery probes, the
sibling D25 doctrine is "slug-probing PRIMARY (404s are cheap)", and
this repo has `board_probe.py`, the ats_directory machinery, and
greenhouse/lever/ashby adapters live. A report of unprobed names
transfers the campaign's last mile to the owner manually.
**Amendment**: v1 L4 = report PLUS an automated slug-probe pass over
the closure queue (greenhouse/lever/ashby/boardsGreenhouse guesses from
company_norm; 0 credits, keyless; ~20-40 probes/week is nothing) —
the report then arrives with probe verdicts and ready onboarding
candidates. Human review stays for the wire decision only.

### P2-4 — Per-layer JD/description coverage is unpinned; L1 rows will ship as JD-less lead-records

**Evidence**: L1 cards have no description (adapter: date, applicants,
req-id, location only); L2 trio thin; adzuna has descriptions; gj has
inline JD; WWR RSS carries descriptions; HN carries the comment body.
The envelope schema (§4) has no `description_source` and the UI
"same table/filter stack" implies a jobs-like surface with empty
bodies for L1/L2 rows.
**Amendment**: pin `description_source` per row in the envelope; for
senior-tier rows at unknown companies (where G2 needs JD markers
most), a keyless detail-fetch enrichment pass (the existing
`_fetch_text_cached` machinery) — bounded (e.g. ≤50 fetches/week) —
turns the grocery filter from title-only to JD-evidenced exactly where
the risk is highest.

### P2-5 — Evidence hygiene: the cited evidence file does not exist; probe outputs are ephemeral stdout

**Evidence**: DESIGN-S36's header cites
`audit/s36_rolecampaign/probe_results.json` — **the file does not
exist** (only the two .py probes + the design). `probe_gj_role.py`
would write `gj_probe_*.json` but none exist (consistent with the
firecrawl outage — the probe never succeeded). The bundle figure came
from the stale local UI copy (8,083 vs 8,088 canonical).
**Amendment**: commit probe outputs as evidence files (the S33/S35
pattern — `audit/s35_aggregator/probe_results.json` exists; this
campaign's doesn't); pin the L0 read to the export manifest; a 10-line
"re-run probes, save JSON, commit" step in the implementation plan
(git-as-disk doctrine).

### P2-6 — The "doubles as a pipeline stress test" framing overstates what is actually stressed

**Evidence**: what the campaign actually exercises: the new-artifact
triple rule (good — the S36-open incident class), a new lane +
drift sweep-mode, a UI bundle surface, and two adapter query modes
(li keyword, gj role). What it does NOT stress — by its own explicit
design choice (no watch state): the newposts/state incremental
machinery, the enrichment chain, the h1b lane, the export manifest
consumers, the CSV v2 contract, the A-prime gate (which the role
envelope silently diverges from — see P1-2). A campaign that
carefully avoids touching the state machinery is a PARALLEL pipeline
build, not a stress test of the existing one.
**Amendment**: either reframe the claim honestly ("stress-tests the
artifact/mirror/drift layer + adapter query modes") — or, better, make
it true with one cheap addition: have the role envelope's US gate
consume the A-prime gate's manifest logic as a second consumer (the
S35 doctrine says "the audit consumes manifests, never re-implements
gate logic" — the role envelope re-implementing a country gate would
violate it; consuming it would genuinely stress it).

---

## 4. P3 findings

- **P3-1** R4 dedup priority `L4>L1>L3>L2` puts the JD-less layer
  (li) above the JD-carrying layer (gj) for conflict resolution.
  Field-aware merge (prefer the copy carrying the field) or
  `L4>L3>L1>L2`. Minor.
- **P3-2** HANDOFF's firecrawl figure (~405) is stale vs the verified
  1,202 — refresh at S36 close (the design is right; the doc is wrong).
- **P3-3** Remotive's death also degrades the live ra lane (it is 1 of
  that lane's 4 APIs) — the design's coverage ledger should carry the
  cross-lane note, and the ra lane's remotive leg retirement is the
  same decision as the role layer's.
- **P3-4** The firecrawl key is hardcoded in the committed
  `probe_gj_role.py` (mirror-excluded, so no org-repo leak — verified —
  but it lives in the private repo's history). Read from
  `ingest/.env`/env-var in probe scripts.
- **P3-5** The L0 PM count 168 vs 169 (probe regex delta) — immaterial;
  note it in the envelope so the number is reproducible.
- **P3-6** The Muse + Careerjet are both 403 from HK — if either is
  added, the GHA lane (US egress) is the only place they can be
  measured; do it in week 1, not from the sandbox.

---

## 5. Direct answers to the seven review questions

1. **Layer order/budget right?** Architecture yes, order no. The
   primary-engine designation is wrong twice over: (a) li-guest is
   page-0-per-variant, JD-less, and politeness-crippled — a depth
   layer, not a volume engine; (b) the measured free keyed tier
   (adzuna 130k matches, jooble 69k, jobspy-Indeed live) was never
   censused. 14 variants is the right census size but the wrong
   uniform budget — tier 6-7 core weekly + 7-8 monthly-rotating (P1-4).
   gj at 14 credits/wk is affordable (1,202 verified) but should be
   the paid differentiator, and needs the free credit-usage preflight.
2. **Missed live role-searchable sources?** Yes — measured this
   session: HN Algolia (keyless, 15 PM/mo, adapter in-repo), WWR
   product RSS (keyless, 9 PM/wk quality US-remote), jobspy→Indeed
   (keyless, 10/10 PM US page-1), Adzuna US (keyed-owned, 130,182
   matches/30d), Jooble (keyed-owned, 69,191), Workable (keyless,
   global), Findwork (keyed-owned, thin). Walled-from-HK-but-plausible:
   The Muse (keyless), Careerjet (keyed). Key-walled: USAJOBS
   (verified 403), findwork/careerjet/jooble without keys (401/401/403
   — all measured). (P1-1.)
3. **Separate envelope vs watch roster?** Separate envelope is RIGHT —
   verified mechanically (bundle builder + drift reader cannot see
   `ingest/data/roles/`; the query-replace cadence genuinely doesn't
   fit the newposts incremental machinery; the `*_us_fulltime` label
   convention stays load-bearing and untouched). The ra-lane precedent
   (company-keyed → watch state) doesn't transfer to query-keyed
   contracts. The break-risk is not the watch machinery — it is the
   S36-open incident class (new artifacts + mirror wipe), fixed by
   P2-1's path pinning.
4. **G3 seed ~30?** Size fine, MODE wrong: blanket company deny drops
   Target Tech/Roundel, Walmart Global Tech/Connect, Kroger 84.51°,
   Nike Digital tech PMs, and contradicts the sibling's learned
   Konami doctrine (title-level resolution, company list as fallback).
   Ship the seed empty/minimal grown from G1-hit triage (the design's
   own rule), route G3 hits to a recoverable review bucket, keep a
   tech-division allowlist. (P1-3.)
5. **L4 report-only?** Half-right — scope control is sound, but
   slug-probing is free and the machinery exists; make v1
   probe-and-report so the queue arrives pre-verified. (P2-3.)
6. **Closure tracking realistic?** Close — with the cumulative-ledger
   fix (query-replace + snapshot threshold = silent under-onboarding),
   class renaming, and the companyKey join. (P2-2.)
7. **What does the stress framing NOT stress?** Everything the
   no-watch-state choice avoids: state machinery, enrichment, h1b,
   manifest consumers, the A-prime gate (silently divergent — P1-2).
   It DOES genuinely stress the artifact/mirror/drift layer — the
   honest framing is that, or add one manifest-consuming gate to make
   the claim true. (P2-6.)

## 6. Required v2 delta list (for the round-2 reviewer to verify)

1. G2 rewritten to tech-evidence-required + roster-neutral (P0-1) +
   the non-tech-class policy decision recorded.
2. Source layer rewritten: +L1.5 keyed free tier (adzuna/jooble/
   findwork), +L2 members (WWR/HN/Workable), +jobspy-Indeed, engine
   order re-ranked, careerjet/themuse GHA week-1 probes (P1-1).
3. usgate contract + L0-from-manifest + D-S35-1 carryover decision
   (P1-2).
4. G3 mode + seeding rule + tech-division allowlist (P1-3).
5. L1 budget line honest + variant tiering + credit preflight (P1-4).
6. Ledger/baseline paths in board_watch/, triple-rule enumeration,
   UI dual-copy (P2-1).
7. Cumulative closure ledger + companyKey join + class renames (P2-2).
8. L4 probe-and-report (P2-3).
9. `description_source` + bounded enrichment for senior-tier
   unknowns (P2-4).
10. Evidence files committed; L0 pinned to the manifest count (P2-5).

**Verdict: ANOTHER-ROUND.** The strategy skeleton survives contact
with the evidence; the load-bearing gates and the engine order do
not. The owner asked for exactly this round: "spend as many rounds as
needed to refine the strategy that ultimately matters the result."
