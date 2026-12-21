# S48-C — the CSLB census funnel (Phase 2): the design + the first measured rates

Task: S48-C · resumed + completed 2026-10-27 · repo `/home/z/jsr/repo` (all
artifacts under `audit/s48/census/`; nothing committed; every leg chunked
foreground ≤8 min with per-company checkpointing — a killed run resumes
cleanly, by construction).

This phase inverts the harvest direction. Phase-1 (S47-E, `audit/s47/census/`)
measured that the job aggregators carry **~0.13%** of the CSLB CLEAR+phone
universe (313 of 233,427); the funnel takes the **LICENSE POOL ITSELF** and
works it down instead: rank → web-search the domain → probe the domain for a
careers/ATS surface → fold the discoveries into board-watch.

---

## 1. The funnel design (the state machine)

`census_funnel.py` — an append-only `funnel_state.jsonl` (one line per
transition, latest-wins on resume, `fsync` per append), so every chunk
boundary is safe and the raw evidence (`funnel_search_raw/batch_*.json`,
rewritten after EVERY query by the node helper) survives a timeout.

```
ranked ──search──► domain_found ──probe──► ats_board | careers_page | probed(direct_apply) | no_site
   │                                   └─(unfetchable on both transports)──► blocked
   └──────────────► domain_null
```

- **RANK** (the S47-E proxy stack, verbatim): hire-capable (WC proxy) →
  org-form `Corporation > LLC > Partnership/JV > Sole Owner` →
  classification breadth → license asc. Operates on the CLEAR+phone CA
  hire-capable pool, **excluding everything Phase-1 already curated** (the
  200-slice + the top-50 targets + the 34 candidates).
- **DOMAIN** (the search leg): one `web_search` per company
  (`"BUSINESS NAME" CITY CA`, the skeleton's single-query budget), via the
  z-ai SDK (`funnel_search.mjs`, ~3.4 s/company incl. pacing — **no
  firecrawl credits on this leg**). The mechanical pick scores every
  non-directory result: distinctive-token host overlap ×4 + name ×2 +
  snippet ×0.5 + city ×1; **hit ⇔ score ≥ 4 with a host-token hit (high
  conf)** or ≥60% name coverage + city (medium conf). Directory/aggregator/
  social/gov/ATS hosts (a 60-entry denylist) never count as a company site.
- **PROBE** (the PART-1 ladder, `board_probe_census.probe_domain`): direct
  curl_cffi (chrome impersonation) → firecrawl fleet fallback
  (`scripts/role_sweep._firecrawl_keys` rotation, ~1 credit/scrape,
  budget-capped), ≤4 path-fetches/domain, 3 s pacing, discovered careers
  links outrank the static fallbacks. A **free identity check** validates
  every mechanical pick: ≥half the distinctive name tokens on the fetched
  root text.
- **FOLD**: verdicts `{ats_board, careers_page}` are the board-watch
  seed class; `direct_apply` = an email/tel apply path on the site;
  `no_site`/`none_found` = no careers surface; `blocked` = unfetchable
  both ways.

Resume/extension: `python3 census_funnel.py --rank-top N --stage domain
[--limit k]` → `--stage probe [--limit k --fc-budget 60]` → `--stage report`.

## 2. The pool (one streaming pass over the 245,545-row master)

| cut | n |
|---|---|
| master rows | 245,545 |
| CLEAR | 233,668 |
| CLEAR + phone | 233,427 |
| **CA hire-capable WITH classifications (the funnel pool)** | **113,432** |
| — Corporation | 73,227 |
| — Sole Owner | 31,475 |
| — LLC | 7,272 |
| — Partnership | 1,303 |
| — JointVenture | 153 |
| — blank | 2 |

**The coverable universe ≈ 81,957** (non-sole-owner hire-capable). The
31,475 sole-owner class is the **phone-only class** — person-shaped
records (S44-R2: 37% of CLEAR+phone are sole-owner person records); they
essentially never carry a company site, so they are EXCLUDED from the
board-funnel cost math and reserved as a direct-outreach (call-list) class.

## 3. PART 1 — the 34 curated-candidate probe (the Phase-1 hand-off)

`board_probe_results.json` / `board_probe_summary.md` / `board_watch_seeds.json`
(complete; NOT redone in the resume). Curated domains (Phase-1's 2-round
search + human verification), so this measures the **probe leg only**:

- 34/34 probed, **0 blocked** (0%)
- verdicts: 1 ats_board (icims) · 23 careers_page · 3 direct_apply · 7 none_found
- **board/careers yield 24/34 = 71%** on curated ground
- firecrawl spend: **40** (per-record; 1.18/company)

## 4. PART 2 — the first measured slice (rank-top 100)

n = **102 searched** (the rank-top-100 fresh pool + the 2 companies the
timed-out pre-resume smoke run had already worked; all 102 are
Corporation-form, ≥8 license classes — the rank stack works exactly as
designed). Raw evidence: 8 `funnel_search_raw/batch_*.json`.

| rate | measured | n |
|---|---|---|
| search hit (domain_found / searched) | **36.3%** | 37/102 |
| blocked rate (probe leg) | **0.0%** | 0/37 |
| probe yield — raw boards | **64.9%** | 24/37 |
| probe yield — identity-validated boards | **51.4%** | 19/37 |
| identity match on found domains | **64.9%** | 24/37 (13 mismatched) |
| end-to-end: boards / searched | 23.5% raw · **18.6% validated** | 24, 19 / 102 |
| firecrawl per probe | **1.32 credits** | 49/37 |
| runtime per company | ~3.4 s search · ~22 s probe | 102, 37 |

Probe verdict split (37 found): 5 ats_board (adp, bamboohr, ukg/ultipro,
workable, workday) · 19 careers_page · 3 direct_apply · 10 no_site. One
shared domain (diedeconstruction.com — DIEDE CONSTRUCTION + DIEDE HOMES;
the engine reuses the first probe record, fc charged once).

### 4a. The directory-domination measurement (real, kept, not fought)

Of the 65 domain_null rows: **5** searches returned nothing at all,
**5** returned only denylist (directory/aggregator) pages, and **55
(85%)** returned some non-denylist candidate that scored below the pick
threshold. That 55-class is NOT a pick bug — the surviving non-denylist
results are news/legal/gov/industry pages (`local.yahoo.com`,
`compliancenews.com`, `movecars.com`, `projects.constructconnect.com`,
`dpw.lacounty.gov`, UK companies-house…), i.e. the #1 page for a
contractor's legal name is genuinely dominated by non-site noise. The
rank-1 company is the canonical example: GRANITE CONSTRUCTION COMPANY's
top-8 yields one scorable non-denylist host (an enrichment-data vendor,
score 3.5 < 4) → honestly `domain_null`. **63.7% of the slice's first
pages carry no usable company-site candidate** — this is the measured
ceiling the single-query search hits.

### 4b. The pick's confidence classes — the medium class is worthless

| pick class | n | raw boards | identity-validated | wrong-site boards |
|---|---|---|---|---|
| high (host-token match) | 26 | 20 | **19 (73%)** | 1 |
| medium (name+city only) | 11 | 4 | **0 (0%)** | 4 |

All 11 medium picks mismatched identity; all 4 boards they produced are
wrong sites (a newspaper careers page ×2, carrier.com's ATS, a car-ship
marketplace). The high class alone reproduces Phase-1's curated 71-73%
quality. The 2 high-class mismatches: cityofmarina.org (a city-gov site
that matched the "marina" host token — the host-token heuristic's known
name-collision weakness) and beniciaplumbers.com (plausibly the right
site whose root text just didn't carry the name tokens — identity
mismatch ≠ wrong-site, and the check errs honest).

## 5. The extrapolation table (full-universe cost at the measured rates)

All rates from §4 (n=102/37); per-unit costs: 1 search/company (z-ai
SDK — **free of firecrawl credits**), 1 probe/found, 1.32 fc
credits/probe, ~3.4 s/search, ~22 s/probe.

| scale | searches | domain_found | probes | **firecrawl credits** | raw boards | validated boards |
|---|---|---|---|---|---|---|
| per 1,000 companies | 1,000 | 363 | 363 | 480 | 235 | 186 |
| per 10,000 | 10,000 | 3,627 | 3,627 | 4,804 | 2,353 | 1,863 |
| **full coverable (81,957)** | 81,957 | 29,730 | 29,730 | **39,372** | 19,284 | **15,266 (18.6%)** |
| full coverable, refined (§6) | 204,892 (2.5 q/company) | 37,564 (45.8%) | 37,564 | 49,746 | — | **~27,400 (33.5%)** |

Runtime at the measured rates: round-1-only full pass ≈ **77 h search
+ 179 h probe ≈ 256 foreground hours ≈ 32 eight-hour chunked sessions**;
the refined flow ≈ 194 h of search alone (searches are cheap in credits,
expensive in wall-clock).

The sole-owner 31,475: **excluded from this table** (phone-only class —
a call-list asset, not a board-funnel input; see §2).

## 6. The honest ceilings + the scaling recommendation

1. **The ~60% trade-name ceiling (S44-R2, inherited)**: 37% of CLEAR+phone
   records are person-shaped sole-owner entries that can never join a
   trade-name search — the funnel's pool cut (hire-capable +
   non-sole-owner) already removes most of this class; what remains is
   contractors whose CSLB `business_name` is a legal/trade name their own
   website never uses. The identity check measured the residual directly:
   13/37 found domains do not carry the CSLB name on their root.
2. **Directory domination (measured here, §4a)**: 63.7% of first pages
   yield no usable company-site candidate — versus Phase-1's curated
   2-round flow, which found domains for 35/50 top candidates (70%).
   The gap is the refinement headroom, not a pool limit.
3. **The single-query automated pick's medium class is 0%-validated
   (§4b)** — the skeleton's medium threshold (name+city without a
   host-token match) must never be trusted for folding. The **scaling
   fix**: the 2-3 query + verification refinement, exactly Phase-1's
   loop — (a) 2-3 query variants per company (`"<name>" <city> CA`,
   `"<name>" construction`, `"<name>" <city>`), (b) round-2 only on the
   unresolved set (S47-E measured +15% there), (c) **drop-or-verify the
   medium class** (never auto-fold it), (d) keep the free identity check
   as the fold gate. At S47-E's +15% and the Phase-1 board anchor, the
   refined flow's hit rate ≈ 45.8% and its validated-board share rises
   toward the high-class 73% — the extrapolation's refined row (§5).
   Cost: 2.5× searches (credits-free, wall-clock-bound) and ~26% more
   firecrawl than round-1-only, for ~79% more validated boards.

## 7. The compute path (what full coverage actually takes)

- **The firecrawl fleet is the binding constraint**: the fleet holds
  **4,002 credits** live (measured after this run) and burns ~420-500/wk
  on the existing lanes (W2c-8); a full round-1 pass needs **39,372** —
  ~10 fleets. Options, in order: (a) confirm the fleet's renewal
  semantics (the standing owner-question — if the ~5,100/month renewal
  holds, a full pass is ~8 renewal cycles of pure funnel burn, best
  spread across months); (b) more firecrawl keys; (c) shrink the probe
  budget — the direct-first ladder already kept 16/37 probes at **0**
  fc credits (the fleet only pays for blocked/JS-walled roots), so the
  1.32/probe average is carried by the ~57% that need fc at all.
- **The search leg is wall-clock-bound, not credit-bound**: 77-194 h of
  foreground at 3.4 s/query. The GitLab rail (post-verification) or
  additional sessions chunk through it; the node helper already
  checkpoints per query, so N parallel sessions can shard the state file
  by license range with zero loss.
- **The fold is the point**: at the measured rates, a full refined pass
  ends with **~15k-27k identity-validated careers/ATS boards** (18.6%
  measured single-query floor, 33.5% refined estimate) — versus the 313
  CA companies the harvest-side flow reaches today (Phase-1's 0.13%
  measurement). Even the floor row (15,266 validated boards) is a ~49×
  expansion of the board-watch surface.

## 8. Artifact inventory (audit/s48/census/)

| file | what |
|---|---|
| `board_probe_census.py` | the PART-1 probe ladder + identity check (resumable, selftest-able) |
| `board_probe_results.json` / `board_probe_summary.md` | PART-1 state + summary (34/34) |
| `board_watch_seeds.json` | the fold-in queue (24 board/careers candidates, verdict pending) |
| `census_funnel.py` | the funnel engine (rank/search/pick/probe/report, append-only state) |
| `funnel_search.mjs` | the z-ai SDK search helper (per-query checkpoint) |
| `funnel_pool_stats.json` | the §2 pool numbers |
| `funnel_state.jsonl` | the append-only stage ledger (102 companies, latest-wins) |
| `funnel_search_raw/batch_*.json` | the raw web_search evidence (8 batches, 102 queries) |
| `funnel_probe_results.json` | the 37-domain probe state (fc spend, identity, verdicts, shared domains) |
| `funnel_slice_report.json` | the §4 measured-rate report (regenerable: `--stage report`) |

**Spend ledger for the whole S48-C run**: PART-1 probe 40 + PART-2 probe
49 = **89 firecrawl credits per-record** (the PART-2 49 verified at fleet
level: 4,051 → 4,002 across the probe legs, exact match). The search legs
(z-ai SDK `web_search`) carry no firecrawl cost.

*— S48-C. Every rate above is measured against the artifacts in this
directory; nothing committed, nothing pushed.*

---

# S48-B — the smbSignal join (the B4 design §4's remaining half)

The B4 catch-all design's last seam (`s46-b4-aggregator-catchall.md`
§3.6 join-② + §4; `s47-b3-synthesis.md` §4.3): classify every gen/dmm
bundle row's company against the LOCAL-LICENSED company pools — the
census universe — so the harvest can tell "CSLB/DCA/DRE-licensed local
company / an FBN-new business / a known harvest company / a national
chain / an unknown local". **The jsr-side deliverable is the data
field** (`smb_signal`, a plain string on every gen/dmm bundle row,
emitted by `role_sweep.py` at bundle-emit time, riding the envelope's
counters + the sweep report line); **the canon session's S50 queue
carries their-side surface** (the `/roles?family=gen` smbSignal filter
chips — the seam is theirs to render, the field is ours to emit).

## The lookup sets (the pools)

`build_smb_lookup_sets.py` streams each canon pool (READ-ONLY), normalizes
the company-name column with ONE shared normalizer, and vendors
SHA-256 hex digests — sorted, one per line, `.gz`, byte-deterministic
(mtime=0, no embedded filename) — under `ingest/data/census/`:

| pool file | source (canon, read-only) | the cut | cut rows | unique digests |
|---|---|---|---|---|
| `smb_cslb_names.sha256.gz` | `cslb/cslb-license-master-full.csv.gz` | `PrimaryStatus==CLEAR` + `BusinessPhone` (the S47-E denominator base) | **233,427** (canon match) | 217,668 |
| `smb_dca_names.sha256.gz` | the 33 VERIFIED `dca/*_Data00.tsv.gz` board masters | `Indiv/Org=='O'` + `License Status ∈ {Active, Current}` — enumerate_dca.py's exact active-org cut | **203,228** (canon match) | 164,231 |
| `smb_dre_names.sha256.gz` | `dre/CurrList-master.csv.gz` | `lic_type=='Corporation'` (both Licensed + Licensed NBA stay in) | **24,172** (canon match) | 24,132 |
| `smb_fbn_names.sha256.gz` | `la_rolls/fbn-la-org-master.tsv.gz` | all org FBN statements (the fetch's org cut already applied) | **93,551** (canon match) | 80,700 |

The DCA pool is built by parsing the 33 board masters directly with the
enumerator's own filter — the canon pools are RUNTIME-ONLY and
`enumerate_dca.py` writes into canon paths only, so per the brief its
source was read and replicated (no canon writes, no 140MB temp
materialization). `smb_lookup_manifest.json` carries per-pool rows /
names / unique digests / generated_at / the normalizer id, with the
canon counts as the cross-check (all four MATCH).

## The normalizer decision (the one choice that can silently break the join)

**`industry_sweep._company_norm`** — lower + dba-split (the BRAND side
wins) + punctuation strip + corporate-suffix strip
("Able General Engineering dba Able Plumbing" → `able plumbing`;
"Able Plumbing, Inc." → `able plumbing`). NOT `role_sweep._company_key`
— that is the bundle identity SLUG space (`able-plumbing`, the
49-pair COMPANY_KEY_VARIANTS map): identity for dedupe, not name
matching; the registries carry no slug space. `_company_norm` is also
the instrument the census cross-match already measured (S47-E Phase 1).
The builder AND the emit side import the SAME function (the emit side
lazily — `industry_sweep` imports `role_sweep` at module level, so a
module-level back-import would be circular); a mismatch between the two
sides would silently match nothing, which is why the pin battery
cross-checks the digests both ways.

## The enum (canon B4 §4 + B3 §4.3, followed exactly)

`cslb_match` → `dca_match` → `dre_match` → `fbn_new` (the pools,
first-hit precedence) → `harvest_dict` (the industry-harvest companies:
home_services_us/ba + craigslist, the SAME normalizer) → `national_known`
(the curated brand seeds — TECH ∪ NONTECH ∪ BANK ∪ FINTECH ∪ PAYER,
matched via the existing `seed_hit` both-forms machinery; staffing seeds
deliberately NOT here — an agency is not the employer) → `unknown_local`
(a CA/metro-coded row hitting NO known pool — the freshest SMB leads) →
`unknown`. The spec is silent on the last two fills: `no_lookup` is the
fail-soft class when the digest sets are absent entirely (a fresh clone
runs the lane BEFORE the builder ever runs — every row still gets
stamped, honestly, and the sweep never crashes). An anonymized employer
shell classifies `unknown`, never a pool guess. The CA-coding
instrument is the geoTier FIRST (t1a/t1b/t2 = the CA-scoped lanes by
construction) + a CA-suffix loc regex; one known residual, measured:
adzuna's 4-level area strings echo county names without a state
("Los Angeles County") — the CA-county-tailed t3 rows (~92 of 17,688,
0.5%) fall to `unknown` (the tier rule already covers the 2,594
county-tailed rows inside the CA-scoped tiers; a 58-county name list
was judged not worth the FL/TX "Orange County" false-positive class
for 0.5%).

## The measured rates (the CURRENT bundles, 2026-10-27/24 snapshots)

`measure_smb_rates.py` runs the emit-side classifier over the shipped
bundles offline (re-runnable; the ratios are the finding, the counts
rotate with the lanes):

**gen (17,688 rows):** unknown 42.8% · unknown_local 34.5% ·
harvest_dict 9.9% · dca_match 4.7% · cslb_match 3.6% · national_known
2.8% · fbn_new 1.3% · dre_match 0.4% — pool classes total **1,772 rows
(10.0%)**.

**dmm (3,802 rows):** unknown 83.5% · harvest_dict 5.4% ·
national_known 4.4% · unknown_local 2.4% · dca_match 2.0% · fbn_new
1.2% · cslb_match 0.9% · dre_match 0.1% — pool classes total 160 rows
(4.2%); dmm is the remote-heavy family, its CA-local share is the
honest 2.4%.

The gen lane's pool-hit rate (10.0%) sits right at the B4 §4 doctrine's
SMB-shaped read; `unknown_local` at 34.5% of gen confirms the design's
"the unknown_local new-employer rate ≈ 20–40%/run in the first month"
prediction — and each such row is a W5 outreach-wave lead.

## The ceilings (S44-R2, carried — never hidden)

The name-join is a WEAK instrument: (a) the **~60% trade-name ceiling
class** — 40% of the CSLB universe licenses under a PERSON name
(s43-r1: 15,251 Sole Owner rows; no name matcher derives "A-1 Plumbing
of Chatsworth" from "RANDALL MARK DOCKERY"), and trade-name vs
legal-name mismatch adds more on every board; (b) the **~7% observed
harvest-join** (s43-r2 §5: the CSLB pool ↔ harvest dictionary join "hits
~7%"); the S47-E slice measured **4 of 200** exact matches (2%, the
largest mechanical GCs — Swinerton et al.). The signal's value is the
CONFIRMATIONS it lights (a cslb_match/dca_match row is a verified
local-licensed employer), never the absence of a match — a row reading
`unknown_local` is a LEAD, not a negative. One real artifact of the
precedence order: an FBN statement filed under a franchise name
("McDonald's") classifies `fbn_new` before `national_known` fires —
arguably correct (that FBN IS a locally-filed new business) and per the
instructed precedence either way.

## Files

| file | what |
|---|---|
| `audit/s48/census/build_smb_lookup_sets.py` | the re-runnable builder (no network; the 4 pools + manifest; canon-count cross-checks) |
| `audit/s48/census/measure_smb_rates.py` | the offline measurement (the emit-side classifier over the current bundles) |
| `ingest/data/census/smb_{cslb,dca,dre,fbn}_names.sha256.gz` | the vendored digest sets (public-record names, sha256'd — not reversible PII) |
| `ingest/data/census/smb_lookup_manifest.json` | the per-pool stats receipt |
| `ingest/tests/test_s48_smb_signal.py` | the pin battery (8): roundtrip, precedence, fail-soft, partial lookup, gen emit end-to-end, pm no-field |
