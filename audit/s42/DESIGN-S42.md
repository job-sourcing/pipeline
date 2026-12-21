# DESIGN-S42 — DMM coverage closure + the industry sweep v2 (all-US, local+remote)

Grounded in the 2026-10-21/22 measurements (envelope + bundle reads, live
probes from the HK sandbox, the Azure lane evidence). Every number below
was measured this session, not recalled.

## §0 — the inputs (measured 2026-10-21/22)

- **JD-refetch first flip (PM)**: the 17:03Z daily sweep (first with the
  consult hook) recorded `jd_cache_hits: 85` / `jd_seed_admitted: 259`;
  the live bundle carries 60 `descriptionSource: jd_cache` rows and
  **53/60 flipped to a sector verdict** (42 jd_strong_marker, 10 jd_weak_x2,
  1 bank_tech_division) — the cache→consult→re-grade loop is E2E-proven.
- **PM pending composition (5,962-row bundle)**: 1,555 pending (1,312
  no_sector_evidence + 230 bank_review + 13 payer_review) — grew from
  917 (lane #6) because the Wed-full sweep's tail queries pulled fresh
  companies. 1,147 pending rows have adequate JDs (≥1k or at-source-cap
  — the triage problem, NOT a fetch problem); 354 are thin (careerjet
  291 = hk_only-transport; indeed 23, talent 19, adzuna 14, himalayas 6,
  dice 1).
- **THICK_DESC_FLOOR (shipped this session)**: pending rows ≥1,000ch are
  never refetched (owner doctrine: already-fetched JDs aren't re-fetched
  unless the role is new AND thin).
- **DMM lane (17:54Z scheduled run)**: 3,823 rows (2,578 dmm + 1,245
  adjacent); 10 core queries ran; seed union carried 2,688/4,222 of run-2's
  full-query corpus. Sources: 9 ok (adzuna/dice/findwork/free_trio/
  indeed/jooble/li_keyword/wellfound/wwr_rss), careerjet DEAD on Azure
  (403, **0 DMM rows ever**), gj/builtin/usajobs firecrawl-dark
  (credits −1, renews Oct 24 02:03Z), 7 honest-locked (talent/muse/wwr/
  yc/hn/himalayas/l0_bundle — PM-query-hardcoded fetchers, F9).
  `jd_cache_hits: 0` — the refetch lane is PM-scoped (BUNDLE hardcoded).
- **careerjet from the HK sandbox: WORKS** (28 rows for one DMM query,
  live-probed this session; incl. home-services companies).
- **Industry sweep (13:14Z Azure run)**: 6,837 raw → 771 kept → 258
  head-lined. Sources ok: 14 wired. Dark: careerjet (403), gj/builtin
  (firecrawl). NOT WIRED at all: li_keyword, dice, usajobs, ziprecruiter.
  Multi-branch inflation measured: Atlas Trillo ×15 branches = 15
  head-lined rows for ONE role.
- **ziprecruiter via jobspy**: 403 "blocked: use a proxy" from the HK
  egress (live-probed). Datacenter-walled — wire attempt-and-record, do
  NOT assume; a transport (proxy/residential) is future work.
- **Firecrawl**: renews 2026-10-24 02:03Z (P0 owner note in HANDOFF).

## §1 — DMM full coverage: the matrix + closures

Coverage = every source channel either contributes, or its zero is
HONEST (declared dark/locked with a reason + a reopen path). Current:

| channel | state | closure |
|---|---|---|
| adzuna/dice/findwork/free_trio/indeed/jooble/li_keyword/wellfound/wwr_rss | LIVE (9) | — |
| careerjet | **0 rows — Azure-403, never HK-fetched for dmm** | §1.1 HK leg (now) |
| gj / builtin / usajobs | dark (firecrawl −1) | post-Oct-24 re-dispatch (full=true) |
| talent/muse/wwr/yc/hn/himalayas/l0_bundle | locked (PM-hardcoded queries, F9) | stay locked (documented); family-parameterization = S43 optional |
| JD depth (jd_cache) | 0 dmm hits (PM-scoped refetch) | §1.2 refetch --family |

### §1.1 The HK DMM leg (closes careerjet)

Run `role_sweep --family dmm` from the HK sandbox (careerjet live, gj/
builtin skipped — firecrawl-dark) with the current roles-dmm.json as the
seed envelope. The union is the sweep's existing semantics (staleness-
bounded carry). Commit + mirror → the org's next DMM run unions it in.
Evidence target: the dmm envelope's careerjet channel flips from
`error:...:HTTPError` to `ok:N`.

### §1.2 jd_refetch --family (the JD-depth gap)

The refetch hardcodes `BUNDLE = roles-pm.json`. Parameterize:
`--family pm|dmm` → bundle path + report/state file per family
(`jd_refetch_{family}_state.json`), the CACHE stays SHARED (keyed
(source,url) — a dmm row and a pm row with the same url are the same JD;
no family contamination). The consult hook is already family-generic
(the dmm envelope carries the counters). The lane gains a `family`
dispatch input (default pm; the 14:15Z cron runs pm; a second step runs
dmm after it — same lane, sequential steps, one runner).
Selection rules unchanged (incl. THICK_DESC_FLOOR).

### §1.3 The post-Oct-24 DMM re-dispatch

After firecrawl renews (Oct 24 02:03Z): dispatch DMM full=true (gj +
builtin + usajobs resume). Queued in PLAN as an owner checklist item —
NOT this session's code.

## §2 — Industry v2: local + remote, ALL-US-wide

The user's read: 258 Bay-Area head-lined "seems quite small — the stress
test should push there; may indicate low coverage; find more robust
ways." The measured truth: 6 of ~18 plausible channels are dark/absent,
geo is BA-only, and multi-branch dupes inflate the head count. v2:

### §2.1 Geo modes (registry data, not code)

INDUSTRIES entries get a `geo_modes` map; the engine takes `--geo`:

```
"home_services": { ..., "geo_modes": {
    "ba": {"location": "San Francisco Bay Area, CA",
            "adzuna_location": "San Francisco, CA",
            "region_gate": "bay_area"},
    "us": {"location": None, "adzuna_location": None,
            "region_gate": "us"}}}
```

- slug = f"{industry}_{geo}" → `home_services_ba` (unchanged slug — the
  existing lane/results keep working) + `home_services_us` (new).
- **us mode**: all location-aware fetchers get None (US-wide defaults —
  the F14 pins: None = bit-identical US-wide, already the PM behavior).
- **us_region_tag (new, in geo_levels — shared)**: returns
  `us | remote | other`. us = ", ST" with ST ∈ USPS states+DC, or
  US-anchored markers ("United States", "USA", "US-Remote"); remote =
  the existing REMOTE_PAT (VDC-denied) — remote rows from US-locale
  fetchers are US-remote by construction; other = everything else
  (the wide boards' non-US rows: London/ON/Canada classes). Pins: the
  VA/OH name-collision cities resolve by state code (Richmond VA = us);
  "London, ON" = other; "Remote" = remote.
- Head-lining per mode: corp_office ∧ region∈gate ∧ affirm∈{company,
  title} — identical tiers, the region set is the only delta.

### §2.2 Source exhaustion (the "be robust" prong)

Wire the 4 absent channels into the roster (all parameterized fetchers,
imported from role_sweep — the adhoc-proven pattern):
- **li_keyword** (guest cards; 131 dmm rows prove the channel works)
- **dice** (US-wide default)
- **usajobs** (queries-param; federal construction/home-services roles
  are real — USACE/NAVFAC/GSA; firecrawl-relay-dark until Oct 24, wire
  records the error honestly like gj/builtin today)
- **ziprecruiter** (NEW `fetch_ziprecruiter` — jobspy site wrapper, same
  shape as fetch_jobspy_indeed; measured 403-proxy-walled from HK; the
  wire records the verdict per-run; NOT added to the family roster until
  a transport exists — a permanent error line in every sweep envelope
  is noise, an industry-lane honest-zero is a measurement)

### §2.3 Query expansion (the verticals prong)

The current 27 queries cover construction/plumbing/HVAC/roofing/
landscape/remodel/electrical. Missing verticals for the us mode (~18
new, role-first×industry, same form): cleaning service, moving company,
handyman, appliance repair, garage door, gutter, insulation, septic,
pool service, painting company, tree service, junk removal, paving,
countertop, kitchen/bath, fencing, security systems, water restoration.
The ba query set stays as-is (measured); the us entry carries the union
(ba's 27 + the 18) — volume measured by the local leg BEFORE the lane
ships.

### §2.4 Multi-branch rollup (the ×15 lesson)

Post-gate: group by (company_norm, title_norm) — company lower/strip
punct/strip Inc-LLC-Co suffixes; title lower/strip trailing location
parentheticals. Report: `headlined_unique` + `headlined_raw` + the
report prints "×N locations" per role (Atlas Trillo ×15 → ONE row with
15 locations). The kept rows stay in the JSON (all locations preserved
— the bundle is the instrument; the rollup is the ANSWER).

### §2.5 The lane

industry-sweep.yml: matrix {ba, us} on the weekly cron + `?industry=`,
`?geo=` dispatch inputs. Public repo = unlimited minutes. The ba run is
unchanged; the us run's budget measured first by the local leg.

## §3 — What this session does NOT do (recorded decisions)

- ziprecruiter transport (proxy/residential pool) — future work; the 403
  is recorded, not worked around (no scraping-arms-race spend without an
  owner decision).
- Family-parameterizing the locked-7 (muse/yc/hn/himalayas/talent) —
  real work, deferred to S43 with the dmm yield question open.
- The home-services ATS-board corpus (283 watched boards are tech/bank-
  shaped; enumerating home-services ATS boards via the ats_directory =
  a dedicated S43 project).
- gj/builtin/cf-tier resume — blocked on the Oct 24 firecrawl renewal
  (owner checklist).

## §4 — The measurement plan (what "coverage is low" becomes)

After v2 ships: the us-mode run's envelope answers the user's question
with numbers — per-source raw/kept/headlined, the new channels' first
yield, unique-vs-raw role counts, and the pending-vs-headlined gap. If
the US-wide head-lined count lands in the low thousands (vs 258 BA), the
coverage hypothesis is confirmed with a per-source attribution table.

---

# v2 — the S42-R1 review amendments (2026-10-22, reviewer verdict: AMEND ×2)

Reviewer: 16 findings (0 P0, 6 P1, 7 P2, 3 P3), all folded below. The
review re-derived every §0 number (and caught the jd_cache mid-growth:
the 23:13Z mirror union landed the org's 19:11Z leg — 979 entries /
216 ok at review time).

## §1.2 amendments (jd_refetch --family)

- **A1 (F1)**: per-family env keys — the two sequential lane steps
  (pm, then dmm) each write their OWN `$GITHUB_ENV` key
  (`JD_REFETCH_PM_PENDING` / `JD_REFETCH_DMM_PENDING`); the retrigger
  predicate checks its own family's key. (v1's shared `JD_REFETCH` key
  would have stalled the pm backlog at 1 leg/day.)
- **A2 (F2)**: pm keeps its existing files (backward-compat with the
  org state: `jd_refetch_state.json` / `jd_refetch_report.md`); dmm
  gets twins (`jd_refetch_dmm_state.json` / `jd_refetch_dmm_report.md`)
  AND the dmm step's FILES list includes them (v1 would have left the
  dmm attrition ledger runner-ephemeral). State files are org-lane-only
  writers (local legs never run jd_refetch) → no two-sided union
  handler needed; the mirror's pull-then-push round-trip preserves
  them. Pinned: the yml FILES check.
- **A3 (F15)**: `_write_cache` becomes atomic (temp + os.replace) — a
  torn read during the mirror's union-merge silently dropped the
  newest entry.
- **A4 (F13)**: scope statement — the dmm refetch "closes the JD-depth
  CHANNEL, not the queue": week-1 mostly banks 403s (adzuna 1,489 thin
  targets are partial-403; jooble 811 = 100% wall). The walled classes
  reopen on the Oct-24 firecrawl re-arm (owner checklist).
- **A5 (F5)**: §0's adequate/thin split was measured under a wrong
  mental bar. The shipped policy: bar=None sources select BELOW the
  1,000ch floor (the at-cap 500ch rows DO benefit: detail pages carry
  4,000ch JDs); explicit-bar sources select below their bar. True PM
  queue state at v2 time: ~1,135 thin-selected direct + 291 hk-only +
  ~950 terminally-403-walled + 429+284 unresolved + 54 skip-class
  (1,555 total). "NOT a fetch problem" applies only to the ≥1k class.

## §2 amendments (industry v2)

- **B1 (F3)**: NO registry re-key. `home_services_ba` stays verbatim
  (queries/paths/yml-default untouched); a NEW entry
  `home_services_us` carries the expanded set + `location: None` +
  `region_gate: "us"`. Entries may declare `region_gate`
  (`"bay_area"` default when absent — backward compat). Slug = entry
  key (unchanged); the yml just gets a new dispatch default option.
- **B2 (F4)**: `--budget-seconds` (default 2400): elapsed check BEFORE
  each source; past budget → `skipped:budget` verdict, gates run on
  what was fetched, outputs always written. Lane matrix:
  `{slug: home_services_ba, timeout: 45}` / `{slug: home_services_us,
  timeout: 90}` — the 45-min yml timeout would otherwise kill the us
  run mid-fetch with ZERO artifacts written (v1's run() writes at the
  end) and burn green-zero every Friday.
- **B3 (F7)**: `us_region_tag(loc, title, origin)` in geo_levels:
  NON_US_DENY first (provinces: , ON/, BC/, QC/, AB; countries: UK/
  England/Canada/Australia/Germany/India…; the name-collision standard
  from F13), then ", ST" (ST ∈ USPS 50 + DC + PR — PR INCLUDED, a US
  territory with usajobs coverage) at string end, then "United States/
  USA" markers. Returns us | remote | other.
- **B4 (F8)**: origin-aware remote — `origin="wide"` rows (the global
  firehoses) only tag remote when a US marker is in the blob (global
  "Remote, Berlin" rows are NOT US-remote); geo-fetcher rows
  (adzuna/jooble/careerjet/indeed = US-locale APIs) are US by
  construction.
- **B5 (F9)**: +13 affirm tokens: gutter, insulation, septic, pool
  service, tree service, junk removal, paving, countertop, kitchen
  bath, security system, cleaning service, moving company, appliance
  repair (without these the 18 new verticals' rows die at
  industry_no_affirm — v1 shipped queries their tokens don't match).
- **B6 (F10)**: roster surgery, honest channels only:
  * DROP muse/talent/himalayas/wwr — PM-hardcoded feeds (category=
    Product Management / PM SERP / PM-token client filter / PM
    category RSS); recorded `skipped:pm-hardcoded` (the F9 doctrine —
    declare, never silently skip). v1's "muse: ok / wwr: ok" were
    honest verdicts over an irrelevant channel.
  * ADD li_keyword (parameterized, 131-row dmm evidence), dice,
    usajobs (parameterized; federal construction/home-services roles
    are real; direct-API works from Azure), ziprecruiter (jobspy
    direct → 403 measured; ZenRows chain → 402 payment-required
    measured — recorded per-run, auto-reopens on the Oct-24 firecrawl
    re-arm or ZenRows credits), glassdoor (ZenRows → 402 measured).
  * KEEP adzuna/jooble/careerjet/indeed/findwork/free_trio/wellfound/
    yc/hn (all query-keyed or global-firehose-honest) + gj/builtin
    (firecrawl-dark until Oct 24).
- **B7 (F11)**: staffing-brand tag on kept rows (STAFF_BRANDS from
  rolefamilies — Jobot/gpac staffing rows were 18% of the ba answer);
  rollup `headlined_unique` on (company_norm, title_norm) where
  company_norm takes the dba part when present ("Able General
  Engineering dba Able Plumbing" → "able plumbing"); report prints
  "×N locations" per role. Measured ba baseline: 258 raw → ~190
  unique → ~138 companies.
- **B8 (F12)**: envelope gains `per_source_raw` + `by_source_kept`
  (v1's by_source_kept was dead code) + `headlined_staffing_split`;
  the report prints ALL head-lined rows (≤300) + a per-state WHERE
  histogram for the us mode (the "and where?" answer).
- **B9 (F14)**: the local us-leg measurement carries an egress caveat
  (HK careerjet adds time Azure won't spend); the lane's own envelope
  is the authoritative Azure measurement — budget-guarded so the
  first Azure run cannot zero out.

## The HK DMM leg (§1.1) — DONE during the review round

Executed in foreground chunks (background processes are reaped by this
sandbox — chunk-0 li/wellfound/wwr/trio, chunk-A careerjet+findwork
--full, chunk-B adzuna/dice/jooble/indeed), each chunk committed +
pushed; the org's roles-dmm.json verified at 3,416 rows post-mirror
(the contents-API check F6 asked for). The dmm careerjet channel:
`error:…HTTPError` → `ok` (405 rows, core+tail). The seed basis was
the post-back-sync 3,823-row corpus (fresh), the grammar shedding
(-407) is the same convergence the org's own next run would produce.

---

# v2.1 — the post-review amendment (2026-10-22, found in live evidence)

The first us-mode leg exposed a gap no review could see: **careerjet is
the single biggest industry source** (2,781 raw / 2,160 kept rows
US-wide) and its only working transport is the HK sandbox — every
Azure re-run would have WIPED those rows from the artifact (the
industry engine had no seed mechanism). Amendment (the families' F1
doctrine applied to this engine):

- `_seed_prior(slug)`: the prior artifact's kept rows re-enter as
  inputs before the url-dedupe; staleness-bounded 60d; **dateless rows
  carry at most 2 generations** (seedGen counter — the museum bound),
  then must be re-fetched to re-enter.
- `srcMode` persists in the kept schema: a careerjet seed row re-enters
  with its ORIGINAL fetcher origin — re-classifying as 'wide' would
  drop its remote rows at the us gate (F8's origin-aware remote).
- `--no-seed` disables (tests / fresh-measurement runs).

E2E proof (local, same session): full leg kept 5,880 / head 662
unique; an Azure-simulation leg (--skip careerjet) still kept 3,719
with **3,654 careerjet rows carried via seed** — the fix works.

Also fixed while wiring the two-family refetch lane (found by me, not
the review): `done = fetched and remaining == 0` made an EMPTY backlog
report 'pending' — the lane would re-dispatch to the daily cap forever
on a drained queue. Now `done = remaining == 0` (red-checked with a
real-main() drive pin).
