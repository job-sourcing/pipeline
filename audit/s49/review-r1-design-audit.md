# S49-R1 — Design Audit of the Four D-Decisions (2026-10-29)

Reviewer: S49-R1 (design-review agent). Static reading only — no tests run,
no files modified outside this report. All measurements in here were
re-derived live from the working tree (corpus counts, gate pass-rates,
bundle sizes) so the orchestrator can implement directly from them.

Severity scale: **P0** = the design is wrong as written and would ship a
non-functioning or doctrine-breaking change; **P1** = must-fix before/at
implementation (silent data loss, test breaks, lane timeouts); **P2** =
should-fix (honest-record drift, perf, wiring details); **P3** = cosmetic.

---

## D1 — Transport tiering (the universal ladder)

### F1 (P1) — The linear ladder order is wrong for the `js_wall` class; make escalation status-routed, not linear

The proposed order (design-decisions.md:27): `direct curl_cffi (HK) →
netlify US-egress fetch → local playwright stealth → firecrawl → zenrows
(glassdoor)`.

- The netlify engine is a **plain HTTP fetch, no JS render** — "THIN edge
  proxy with NO real anti-bot bypass" (job_sourcing_methodology.md §4.7,
  lines 351-363; engines fetch/chrome_impersonate/puppeteer-queue-only at
  :136). It can therefore fix **only** the IP/geo-block class (403/401/
  406/429/5xx-from-HK), never `js_wall` (an SPA shell renders identically
  from Ohio).
- The probe's escalation trigger set already distinguishes the classes:
  `blocked_http{401,403,406,429}` / `error_http{code}` / `direct_fail:*`
  vs `js_wall` (board_probe_census.py:230-240, looks_js_walled :181-188).
  `fetch_page` escalates on ANY non-ok (:282-290).
- IP-reputation: both tiers are datacenter. Netlify = AWS us-east-2
  (Ohio) — the S30 plan's own §5.5 (audit/s30_netlify_compute_plan.md:129,
  :179) warns "boards that block AWS ASNs or need browser JA3 will still
  fail"; audit/s30_fetchkit_probes.md:27 records a live target
  (":"/careers → 403 异常访问") where **netlify 403'd identically to HK**.
  Local playwright = HK datacenter, which is the *worse* reputation region
  for US SMB sites but has a real browser. So: for the **blocked class**
  netlify-before-playwright is right (geo beats ASN for US SMB targets;
  netlify ~1s vs playwright ~5-10s); for the **js_wall class** playwright
  must come first (netlify is wasted spend), and for the **CF-challenge
  class** (`_WALL_PHRASES`: "just a moment"/"cf-challenge" — :128-133)
  firecrawl should be reached directly (playwright-from-HK on CF is a
  30s burn with no measured win).

**Amendment**: route by failure class, keep zenrows strictly glassdoor:
- direct non-ok of the `{blocked_http*, error_http*, direct_fail}` family
  → netlify fetch (US egress, ~1s, free);
- direct `js_wall` → local playwright stealth (render), skipping netlify;
- whatever still fails (incl. netlify `js_wall` and CF-class) → firecrawl
  (budgeted, last); zenrows unchanged (glassdoor only — note
  fetch_glassdoor_zenrows already runs firecrawl-first with zenrows as
  attempt-and-record fallback, role_sweep.py:3305-3369, so D1's zenrows
  line matches shipped code).
- Careerjet is the counterexample that proves the ladder is right as a
  *fallback* chain: it 403s Azure and works from HK (jd_refetch.py:149,
  roles-gen.json envelope `careerjet:California: error:...HTTPError`) —
  it never escalates past tier 0, so putting netlify before playwright
  cannot break it.

### F2 (P1) — The helper belongs in role_sweep.py; transport.py's engine is JSON-only and package-bound

- board_probe_census.py:62-63 does `sys.path.insert(REPO/"scripts")` +
  `import role_sweep as _rs` and already uses `_rs._fc_scrape` for the
  firecrawl leg (:252-261); census_funnel.py imports the prober
  (census_funnel.py:74-76). jd_refetch.py:72 does
  `from role_sweep import _fc_keys, _fc_scrape` (the `_fc_keys` alias is
  declared at role_sweep.py:304). **role_sweep.py is already the shared
  transport library** for all three call sites.
- transport.py's `netlify_fetch_json` (transport.py:228-292) is
  JSON-only — `_netlify_scrape_once` raises `RuntimeError` on non-JSON
  bodies (:349-355) and lives in the ingest package with
  `requests` + `Config` deps (:39-41). role_sweep is stdlib + optional
  curl_cffi by design.
- The design already mirrors this pattern for firecrawl
  (`_firecrawl_keys` "mirrors site_boards._firecrawl_keys (S46)",
  role_sweep.py:214-239).

**Amendment**: implement `netlify_fetch_html()` in **role_sweep.py**
(same job contract as transport.py:270-273 — `{"url", "engine": "fetch",
"result_mode": "inline", "headers"}` POST to `{NETLIFY_SCRAPER_URL}/api/scrape`
with Bearer `_env("NETLIFY_SCRAPER_TOKEN")`; read `results[0].status`
(passthrough ≥400 → surface the code), `inline_body` for HTML, blob
fallback mirroring transport.py:336-347; transient retries mirroring
`_netlify_transient` :358-373). All three call sites then get it via the
existing import edges, zero new dependency edges. Do NOT import
jobsearch.transport from role_sweep for this.

### F3 (P1) — Probe wiring: the ladder exists in TWO places and the verdict plumbing has hardcoded transport names

- The **root fetch bypasses `fetch_page`**: probe_domain's root loop
  calls `fetch_direct(ru, "/")` directly (board_probe_census.py:412-413)
  and only escalates root failures to firecrawl (:419-428). The careers
  paths use `fetch_page` (:487). A netlify/playwright middle tier wired
  only into `fetch_page` would leave the root (the highest-block path —
  the README's fc spend is root-dominated) on the two-tier ladder.
- `transport_summary` hardcodes `("direct", "firecrawl")`
  (board_probe_census.py:595-597) — new tiers silently undercount.
- Verdict semantics: `blocked` = zero ok pages after the whole ladder
  (:564-567). Adding middle tiers (i) reclassifies some previously
  `blocked` domains into real verdicts — good, and the funnel mapping
  `_VERDICT_TO_STAGE` (census_funnel.py:128-133) needs **no** change;
  (ii) changes "blocked" from "unfetchable on both transports"
  (board_probe_census.py:31) to "unfetchable on all N transports" —
  update that docstring + the census README semantics line in the same
  change; (iii) the census README §5 extrapolation (1.32 fc/probe,
  49/37 — README.md:104; "16/37 probes at 0 fc, the 1.32 average carried
  by the ~57% that need fc" — :201-203) must be **re-measured** after
  wiring; the design's "half of fc fetches displaced" is a hypothesis,
  not a measurement.
- Budget guard: netlify needs no ProbeBudget (free), but per-domain
  path-count discipline (≤4, PACING_S=3.0 — :67) must cap the new tier
  too, else worst-case path cost 3 tiers × 4 paths × (1s+5-10s) blows
  the 9-min foreground chunk. Concretely: netlify retry only the ROOT
  and at most the first blocked careers path per domain; playwright at
  most once per domain (the SPA-shell class repeats per path with no
  new information).

**Amendment**: wire the middle tier into BOTH the root loop and
`fetch_page`; extend the `transport_summary` tuple; keep verdict
vocabulary unchanged; re-run a ≥30-domain slice to re-measure
fc/probe before committing to the 20-25k-credit universe estimate.

### F4 (P2) — 120KB/10s: caller-overridable on the fleet, unverified inline ceiling on the scraper site; verify the blob leg before relying on it

- The js-fleet worker defaults are per-JOB overrides:
  `job.timeout_s || 10` and `job.max_bytes || 120000`
  (tools/fleet_worker/netlify/functions/fleet.mjs:17,:28). The response
  reports the FULL byte count (`out.bytes`) alongside the sliced body,
  so truncation is detectable. The 10s timeout is also the Netlify
  sync-function platform wall — do not raise it; raise `max_bytes`
  instead.
- Careers pages can be big: the scraper's `fetch` engine returned
  **283KB** of LinkedIn HTML inline (job_sourcing_methodology.md §4.7,
  :357-359), proving inline bodies ≥283KB; 120KB would truncate large
  boards (the probe's signal extraction — anchors/ATS markers — mostly
  lives in the first 100-200KB, but discovered-careers-link scanning
  loses tail links on truncation).
- **Amendment**: for probe/detail fetches pass `max_bytes ≥ 400000`
  (and record `bytes > max_bytes` as a truncation flag). Wire-time
  verify: (a) the /api/scrape inline ceiling for ~500KB pages (no
  repo-documented cap); (b) the blob fallback — the S38-A census
  recorded "the blob-read leg 401s on every URL/auth form (token lost
  blob scope) … the /api/scrape leg still works" (worklog.md:3939); if
  the scope is still broken, large-JSON/blob spills fail — the HTML
  inline path is unaffected, which is the probe's path.
- Careerjet detail fills via netlify (design D1 item (c)): careerjet is
  IP-allowlisted (www.careerjet.ip-allowlist.har; jd_refetch.py:149
  hk_only) — the AWS-Ohio netlify egress is NOT in the allowlist; expect
  403 and keep hk_only as the careerjet transport, netlify only as
  attempt-and-record. Adzuna `redirect_url` JD fills land on employer
  ATS pages (plausible for netlify); indeed.com detail pages will
  authwall the datacenter fetch (methodology §4.7: fetch → 401 on
  Indeed) — leave indeed on fc_relay.

### F5 (P3) — Bonus: the netlify tier also unblocks muse from HK

fetch_muse is GHA-only today because CloudFront 403s HK
(role_sweep.py:1058-1063, URL at :1067-1070). A working
`netlify_fetch_html`/`_json` gives the HK sandbox the same US-egress
muse path for free (the S38 census measured muse /api/public/jobs alive
from US egress). Optional D2 synergy, not a dependency.

---

## D2 — project_l0_gen (the gen all-roles expansion)

### F6 (P0) — classify_gen CANNOT deliver the all-roles projection: 158/8,161 rows pass (1.9%). The design's 8k-row claim is false as written.

Measured live over ingest/data/ui/jobs.json (8,161 rows, snapshot
2026-10-27):

| gate outcome | rows | share |
|---|---|---|
| classify_gen keep (GEN_CORE match) | **158** | 1.9% |
| GEN_DENY_* positional deny | 380 | 4.7% |
| "other" (no deny, no core) → dropped | **7,623** | 93.4% |

- `classify_gen` = deny-tail check + **GEN_CORE office-grammar keep**
  (rolefamilies.py:1171-1189; GEN_CORE :1130-1168 is
  office/admin/finance/coordination/HR/marketing phrases only).
- "Senior GPU Architect" → `other` (dropped). "Warehouse Associate" →
  caught by GEN_DENY_TRADES (:1091-1106). "销售经理" (CJK, one of 38 CJK
  titles in the corpus) → `other` (the ASCII grammar can never match).
  The design's "openai 633 / anthropic 471 / nvidia 1,412 rows flow into
  the all-roles bundle through the gen gate" is therefore wrong: nvidia
  (1,425 corpus rows), openai (622), anthropic (488) are engineering/
  research corpora that classify_gen rejects wholesale.
- The design as written produces a ~158-row l0 sliver, not the 8k-row
  all-roles ship the owner asked for.

**Amendment (decisive)**: l0 rows must NOT go through classify_gen.
Use the pm lane's own precedent — the sweep already bypasses the family
gate for l0 rows (`if r.get("layer") != "l0":` role_sweep.py:2216),
because project_l0 pre-gates them. Concretely:
1. `project_l0_gen()` runs the corpus WITHOUT the "product" prefilter
   and WITHOUT classify_gen/GEN_CORE; per row it keeps the **shared
   machinery only**: g1/g1b/screening + sector_verdict + usgate
   (see F7 for what those measured), and stamps
   `family="gen", family_evidence="l0_corpus"` (a distinct evidence tag
   so the UI facet and the family histogram can tell office-grammar
   rows from corpus rows without a schema change).
2. Decide the deny lists explicitly for l0 rows (documented either way):
   - **Recommended**: do NOT apply GEN_DENY_* to l0 rows. The denies
     encode gen's SMB-office scope doctrine (rolefamilies.py:1055-1062),
     not a corpus-quality doctrine; the owner's ask is ALL roles of the
     watched companies (miniso 833 rows are largely retail/store ops;
     fuyao 160 are production roles — the "all-roles" view wants them).
   - Alternative (if gen must stay office-shaped): apply the denies and
     accept a ~380-row cut — but then say so in the design; do not claim
     "all roles".
3. CJK policy: 38 CJK titles die at any ASCII grammar. Under the
   recommend-bypass amendment they survive (they hit no deny). Decide
   explicitly: keep with `family_evidence="l0_corpus"` (recommended —
   they are China-company rows, the whole point of the strategy) or
   drop with a documented reason.
4. Do NOT widen GEN_CORE itself to "all roles" — that would silently
   redefine the aggregator legs' fresh-row gate and the gen doctrine
   ("General Office & Admin (SMB)", rolefamilies.py:1306).

### F7 (P1) — What the shared machinery does to corpus rows (measured) — the sector "bucket" needs an l0-specific decision

Live-measured over the 8,161-row corpus (full descs attached from
ingest/data/ui/desc/{cid}.json):

- g1_fires(title): 200 rows; g1b_fires: 118; is_screening_post: 5 —
  these are PM/office-scope doctrines (G1 is the non-tech-PM exclusion,
  rolefamilies.py:229-240: grocery/retail/store-manager patterns). If
  F6's "all-roles" amendment is taken, g1/g1b/screening should ALSO be
  bypassed for l0 rows (they would amputate miniso/fuyao store-ops
  rows); if gen stays office-shaped, keep them.
- sector_verdict(title, company, full_desc, companyKey): keep 4,928 /
  pending 2,968 / **bucket 265** (bucketed companies: faraday-future 61,
  omnivision 58, united-imaging 34, genscript 30, vesync 26, mattson 25,
  hisense 17 …). "bucket" = dropped (role_sweep.py:2293-2296). For
  curated-corpus rows (the companies were *chosen* for watching),
  **recommend demoting `bucket` → keep-with-pending for l0 rows** (ship
  the row flagged ▲ via blank sectorEvidence, sectorReason preserved)
  — the corpus membership is itself the sector evidence, mirroring how
  pm's l0 rows already ride "board" as canonical. Otherwise 265 rows of
  real watched-company postings vanish.
- usgate: board rows get us_status from country/remoteFlag
  (role_sweep.py:1644-1647): 7,878 US + 927 remoteFlag pass; ~80
  non-US non-remote rows (UK 20, Canada 13, Germany 10, Spain 6, China
  6, …) drop as `non_us` (:2254-2257) — consistent with the product's
  US lens; keep as-is. 4 rows with empty country+primaryLocation land
  `ambiguous` (role_sweep.py:403-405), not dropped. Fine.

### F8 (P1) — The desc join is exact (verified) — and the board rows' posted dates are GARBAGE today; use earliestEvidenceDate

- desc shape verified: `ingest/data/ui/desc/{cid}.json` =
  `{"companyId": cid, "rows": {row_id: desc_string}}` where row_id IS the
  jobs.json row `id` == `"{companyId}:{reqId}"` (exact-match verified;
  8,134/8,161 rows = 99.7% coverage; median desc 4,514 chars, p10 2,191).
  27 rows have no desc — ship them descLen=0/descriptionSource "none",
  never crash.
- **Latent bug (live in the shipped pm bundle)**: project_l0's
  `posted = (j.get("firstPublishedIso") or (j.get("postedOn") or
  "")[-10:] or "")` (role_sweep.py:1653-1654) reads two fields the
  corpus doesn't carry: `firstPublishedIso` exists on **0** rows, and
  `postedOn` is a relative string ("Posted 38 Days Ago") whose `[-10:]`
  slice yields garbage ("8 Days Ago", " Days Ago", " Yesterday").
  Measured: the current roles-pm.json carries 196 board rows, **0 with
  ISO postedOn**, shapes like `"+ Days Ago" (33), " Yesterday" (31)`.
  Consequence for the merge ladder: every board row is day=None
  (dateless) → the cross-layer ±1-day rule (:2434-2443, requires BOTH
  days non-None) can NEVER fire for board rows, and the only cross-
  source path is the dateless-donor rule (:2444-2452: exact raw title +
  same company_key, donor any-day) — so aggregator doubles of board
  rows persist as residual dups.
- **Amendment**: `project_l0_gen` (and ideally a follow-up fix to
  project_l0 for pm) should source posted from `earliestEvidenceDate`
  (5,763 rows carry ISO dates there; min 2021-02-01, max 2026-10-27;
  2,398 rows carry none → keep those dateless honestly). Real dates
  (a) fix the garbage-postedOn UI bug, (b) arm the ±1-day cross-source
  merge so board rows dedup against indeed/adzuna doubles of the same
  posting.

### F9 (P2) — Merge-ladder cost: +8k rows roughly doubles-to-triples the O(n·m) dedup scans; measure or index before the Tuesday triple-leg

- The dedup rules are linear scans over `by_key` per rule per row
  (role_sweep.py:2358, :2365, :2374, :2394, :2434, :2446). The current
  gen run already merges ~15-26k rows; the S48 classify-cap law
  (".agents/SKILL.md" A11-1: a ~17k-row classify pass alone exceeds a
  9.5-min window) says the post-fetch CPU is the binding cost.
- Board rows enter `all_rows` FIRST (:1940), so every subsequent
  fetcher/seed row scans past them in every rule pass. The gen lane's
  Tuesday slot runs t3 (tail window) + t3 (core window) + t2 = three
  full sweep passes under a 90-min timeout (role-sweep-gen.yml:55,
  :106-115) — a ~2.5× growth in per-pass rows risks the timeout.
- `rows_kept` is NOT falsely inflated (board rows are distinct real
  rows; merges increment dedup counters, not rows_kept), but
  `gen_coverage.json`'s `cumulative_rows` inflates by ~8k/company-week —
  cosmetic, note it.
- **Amendment**: (a) land F8's dates first (they make board↔aggregator
  merges actually fire, shrinking the residual); (b) measure one t3
  pass with the projection on before scheduling; (c) if slow, index
  the `_exact`/`_core` lookups (both are hashable tuples — a
  dict-of-tuple→row index preserves the rules exactly; the S38-C4
  res7/xs rules can stay linear since they are source-scoped and rare).

### F10 (P2) — Staleness: fresh l0 rows bypass the 60d bound entirely; recommend no projection-side bound, with the dates visible

- The 60d cutoff applies ONLY to seed rows (role_sweep.py:2105-2136).
  project_l0 rows are fresh inputs with no bound — today's pm bundle
  ships dateless board rows of any age. With F8's dates: 2,148 corpus
  rows are >60d old at a 2026-08-30 cutoff, back to 2021-02.
- The board still listing a posting is the board's own liveness claim
  (that is the corpus's contract — jobs.json is the board-watch fold).
  **Recommendation**: do NOT apply a seed-style bound in
  project_l0_gen; stamp posted from earliestEvidenceDate and let the
  UI sort/flag stale rows. If the owner wants a bound, use ~120d, not
  60d (60d amputates 26% of the corpus including still-open roles).
- Note the seed side stays consistent without extra work: board rows
  never re-enter via --seed-envelope anyway (their bundle ids
  "nvidia:…" don't match the rid-prefix whitelist :2150-2155 → rid
  stripped → dateless → seed-ineligible; they are re-projected fresh
  every run), so no attrition interaction.

### F11 (P1) — Bundle schema: exactly which pre-fields project_l0_gen must set (the writer KeyErrors otherwise)

The UI writer reads `r["family"]`, `r["seniority"]`, `r["us_status"]`
directly (role_sweep.py:2763-2782) and fam_hist/sen_hist iterate
`r["family"]`/`r["seniority"]` unguarded (:2611-2613). The machinery
loop sets staffingEvidence/employerAnonymized/sectorEvidence for ALL
rows including l0 (:2280-2303 are outside the `layer != "l0"` guard),
but family/seniority/us/description_source must come from the
projection. Mirror project_l0 (:1648-1663) with gen semantics:

```
family="gen", family_evidence="l0_corpus",
seniority=pm_seniority(title)          # role-agnostic; CJK → "mid"
us_status="remote" if remoteFlag else _classify_loc(country or primaryLocation)
us_evidence="board_country"
description_source="board" if desc_joined else "none"
```

pm keeps project_l0/classify_family byte-identical (a NEW function;
D2 correctly does not touch the pm path — verified against
test_s41_family.py's pins, see F18).

### F12 (P1) — D2 move-2's "drop the client-side PM filter" is wrong for 3 of the 6 startup sources — the PM shape is in the URL/QUERY, not a filter

- **wwr_rss**: the feed IS the PM category —
  `weworkremotely.com/categories/remote-product-jobs.rss`
  (role_sweep.py:672-674). No client-side PM filter exists. Gen needs a
  per-family category-feed list (e.g. remote-{slug}-jobs.rss per family
  role slug), wire-verified.
- **muse**: the category is a query param —
  `category=Product%20Management` (role_sweep.py:1067-1070). Gen needs
  category per family (or the all-jobs firehose if the API supports
  omitting category — wire-time verify; hard page cap 25 today).
- **talent**: the QUERY is PM-shaped — `k=product+manager`
  (role_sweep.py:1406-1407). Gen needs k= per family (first core query).
- **himalayas**: TRUE all-roles already — the client-side PM filter is
  at :1584-1591; dropping it is the whole change (the API firehose has
  no query param).
- **yc**: the WaaS list leg + the 6 city pages are role-parameterizable
  — the yc.com role slugs are hardcoded `("product-manager",
  "product-manager/remote")` (:1270-1271); gen swaps in its slug set
  (WaaS taxonomy, per the design) + WaaS /jobs/l/{slug} pages. Keyless,
  curl_cffi-proven — fine.
- **hn**: "keeps ALL hiring comments (no PM filter)" — but the adapter
  is keyword-driven: `fetch(keywords, num_results=…)`
  (ingest/jobsearch/sources/hn_whos_hiring.py:104; called with
  ("Product Manager", "PM") at role_sweep.py:1456). "All comments"
  needs an unfiltered thread-walk mode in the adapter (keywords="" or a
  fetch-all mode) — verify adapter support before promising; the gate
  then classifies (gen office titles are rare on HN — expect small
  yield, which is fine and free).
- **Pollution guard**: the unlock MUST land in the same change as the
  parameterization — unlocked-but-unparameterized endpoints run PM feeds
  through gen's roster, and some PM rows DO pass classify_gen (the 158
  measured keeps include "Product Marketing Manager" rows from muse/
  wwr-category feeds) — wasted fetches plus mislabeled office rows.
- The roster/lock plumbing: gen's locked list is the registry entry
  (rolefamilies.py:1319-1320); role_sweep consumes it generically
  (:1921-1930, no duplicated list). Removing entries unlocks the t3
  roster registrations at :2005-2020 (already unconditional; the
  skip_set filter applies). `l0_bundle` stays in the lock until F6's
  dispatch lands.

### F13 (P2) — The l0 dispatch is hardcoded in sweep(); both files must change together

role_sweep.sweep() calls `project_l0()` unconditionally when l0 is not
skipped (role_sweep.py:1936-1937) — it is not family-aware. D2 needs:
(1) rolefamilies.py: remove `l0_bundle` from gen's locked_endpoints
(:1319-1320) and either flip `l0_bundle: True` or (cleaner) add a
registry key like `"l0_projection": "gen"`; (2) role_sweep.py: dispatch
`project_l0()` vs `project_l0_gen()` per family. The dmm lock stays
(the design keeps dmm scoped). See F18 for the test pin that must be
updated in the same change.

---

## D3 — The UI ship (family switcher)

### F14 (P1) — roles-view.tsx is ~90% data-driven; the switcher is small, but the PM hardcodes are enumerable

Data-driven (pointing at gen/dmm files "just works" for):
facet chips via `useFacetCounts` (roles-view.tsx:84-93; counts computed
from loaded rows :125-128, rendered :213-265), the table/pagination/
desc-expansion (all keyed off RoleRow; desc expansion :430-442), the
envelope stats panel (:288-305).

PM-specific hardcodes that must become family-aware:
- the fetch path `fetch('/data/roles-pm.json')` (:111);
- header "Tech PM Roles" (:192) + loader "Loading the PM sweep…" (:173)
  + error "Failed to load roles-pm.json" (:164);
- page metadata `title: 'Tech PM Roles — job-explorer'`
  (src/app/roles/page.tsx:3-6);
- `FAM_LABEL = {pm: 'Product Mgmt', adjacent: 'Adjacent'}` (:46-49) —
  gen's family value is `gen` (and per F6, corpus rows are also `gen`
  with familyEvidence `l0_corpus`); add labels for gen/dmm (+ optionally
  an evidence-based suffix), or the chips render raw slugs;
- RoleRow (:16-36) lacks `geoTier`, `smb_signal`, `salaryMin/Max` —
  gen/dmm rows carry geoTier/smb_signal today (role_sweep.py:2767,
  :2787-2789) and salary arrives with D4; extend the interface when
  those fields ship.

No drift risk to the pm bundle itself (the jsr-side artifact is
untouched; the UI file copy is a separate artifact). The "pinned PM
view" is a UI-repo concern — there are NO identity tests in jsr pinning
the UI rendering; the identity tests pin the jsr bundle bytes
(F18). Ship `family=pm` behavior-preserving by keeping the pm data
file + rendering identical when the switcher selects pm.

### F15 (P0 for the load pattern as designed) — roles-gen.json is 32MB; ship per-family files + an index, and cap UI desc; the repo's own two-tier pattern is the answer

Measured (jsr-side, 2026-10-27):
- roles-gen.json: **32.0MB**, 17,688 rows; desc = **63%** of the file
  (20.1MB of 32.0MB; 17,543 rows carry desc).
- roles-pm.json 12.8MB (the UI's shipped copy is the STALE 6.4MB S40
  fold — last data push 2026-10-19); roles-dmm.json 8.7MB; jobs.json
  11.3MB.
- Load pattern today: static client-side fetch at view time
  (roles-view.tsx:109-122), no preload, no code-split — a 32MB
  JSON.parse blocks the main thread for multiple seconds on mid-range
  hardware and allocates ~150-300MB of JS heap. That is not acceptable
  as the DEFAULT landing family (the design makes gen the default).

**Amendment (concrete, matches the repo's own precedent)**:
1. **Per-family files + a small families index** — `families.json`
   (`[{slug, label, uiFile, rows, snapshotDate}]`, ~1KB) fetched first;
   the active family's `roles-{family}.json` fetched lazily on switch;
   gen the default landing. One fetch per family, switcher instant.
2. **Cap the UI desc for gen/dmm at 2,000 chars** (roles-view slices at
   2,000 anyway, :437) → gen drops to ≈22MB; **or** adopt the
   two-tier pattern the repo already ships for the company view —
   jobs.json carries 240-char excerpts (scripts/build_ui_bundle.py:67,
   README "two-tier: index.json + jobs.json … desc/*.json full
   descriptions loaded lazily") → roles-{family}.json with excerpts
   (~12-13MB for gen) + a per-family desc store keyed by row id loaded
   on row-expand. The corpus board rows' descs ALREADY exist in the
   UI's public/data/desc/{cid}.json (row-id keyed — exact same id
   shape), so the l0 rows' lazy descs are nearly free.
   pm's 4,000-char bundle stays byte-identical (identity doctrine).
3. Ensure the host gzips static JSON (Vercel does by default) — measure
   the wire size after (1)+(2); target ≤8MB gzipped per family.
4. **The push step is not code** — flagged in F19: data lands in
   job-explorer via `build_ui_bundle.py --out public/data` + a manual
   copy of roles-*.json; D3's "rides the existing build_public_mirror.sh
   flow" is wrong as written (that script ends at the org repo).

---

## D4 — Adzuna de-emphasis

### F16 (P2) — Rotation mechanics: per-request round-robin + quota-state failover; the 410/429 contract is asserted, not recorded — verify at wire time

- Today: fetch_adzuna (role_sweep.py:457-524) has one key pair
  (:462), max_page=10 (:480), 1s sleep per full page (:523), breaks on
  <50 results (:521); ANY exception at page 1 returns a whole-source
  error verdict (:500-501 — with 410/429 that kills the source for the
  drift ledger), later pages break-keep-partial (:499-502).
- **Where rotation slots in**: per-REQUEST round-robin over
  `ADZUNA_KEYS="app_id:app_key,…"` (back-compat with the single
  ADZUNA_APP_ID/API_KEY pair), mirroring the `_firecrawl_keys`/
  `_fc_scrape` pattern (role_sweep.py:214-239, :266-300). On the
  cap-exceeded class: mark the key **dead-for-run** (a daily quota does
  not heal intra-run), rotate to the next key, retry the SAME page;
  all keys dead → return `(rows, "quota:all-keys:N")` so the envelope
  records it honestly (the drift dead-source logic :2700-2710 keys off
  error-prefixed verdicts + delivered==0; a mid-run quota wall WITH
  rows stays partial, correct). The page-1 early-return must not fire
  while a live key remains.
- **Contract evidence**: the repo has NO recorded adzuna quota status —
  worklog S38 says "per-key daily quota wall mid-run" without a code.
  The design's "410/429" is plausible (Adzuna's documented quota class)
  but unverified here. Code defensively for {410, 429, 4xx-with-
  quota-text} and log the status per key on first hit.
- Politeness: rotation lowers per-key request rate (the 1s sleep is
  global) — no change needed.

### F17 (P2) — Lane arithmetic: rotation breaks nothing; the windows become conservative; refresh the stale comments in the same change

- role-sweep-gen.yml:107-123 budgets the shared 250/day key: Tue t3
  window auto/3 (~100 req) + t2 (~75); Thu t1a (~120-180); Sat t1b+t4
  windowed (~220; "NEVER run t4 unwindowed on a single-key day").
  role-sweep-pm.yml:19 (adzuna 70 req weekly); role-sweep-dmm.yml:33
  (Wed dmm ~100 + pm 35 ≪ 250/day).
- With K keys the ceiling becomes K×250/day; all windows stay valid
  (they are ceilings, not floors); no lane assumes a single key's
  identity (rids are adzuna-global job ids `adz:{id}` :518; the URL's
  app_id is not identity-bearing downstream).
- **Amendment**: keep the windows unchanged in S49 (burst-only key
  doctrine — the design's own line), update the yml arithmetic
  comments when keys land, and surface per-key state in the envelope
  verdict (e.g. `ok:keys=4/5`) so drift_alert stays honest. The
  multi-key var rides the INGEST_ENV-materialized ingest/.env like
  FIRECRAWL_KEYS (role-sweep-pm.yml:63 note) — owner-side vault update.

### F18 (P0 if missed) — salary_min/salary_max: the exhaustive field-passage list — the seed re-entry map and merge inheritance are the silent-loss traps the design omits

The design says "the CSV/UI writers extend their field lists" — that
covers 2 of the 6 required seams. Enumerated exhaustively:

1. **fetch_adzuna row construction** — role_sweep.py:510-520: add
   `salary_min`/`salary_max` (adzuna results carry them as numbers;
   optionally salary_is_predicted).
2. **Merge survivor-inheritance** — role_sweep.py:2496-2521: postedOn/
   desc/loc/sector_evidence/url/staffing_evidence each have explicit
   inherit rules; salary has NONE — when an l0/board row (F6) or a
   cross-source row survives over an adzuna donor, the salary silently
   vanishes. Add inherit-when-blank (mirror the loc rule :2507-2509).
3. **CSV fieldnames** — role_sweep.py:2813-2820 (`cols` list) with
   `extrasaction="ignore"` (:2823): unknown keys are DROPPED silently
   from pm/gen/dmm inventory CSVs unless listed.
4. **UI bundle rows** — role_sweep.py:2763-2782: `ui_rows` is an
   explicit dict comprehension; add `salaryMin`/`salaryMax`.
5. **Seed-envelope field map** — role_sweep.py:2156-2174: seed rows
   re-enter carrying ONLY the listed fields. The bundle's salaryMin/
   salaryMax must map back (like postedOn→posted) or **every weekly
   seed round-trip strips salary from all 60d-fresh adzuna rows** —
   adzuna is 41% of gen (7,229/17,688), so the field would rot to
   board/zip-only coverage within one lane cycle. THIS is the highest
  -risk omission in D4.
6. **UI RoleRow + render** — job-explorer/src/components/roles/
   roles-view.tsx:16-36: add the fields + a Salary column (or the
   expanded-row panel).
7. industry_sweep (free rider): it reuses fetch_adzuna
   (industry_sweep.py:467) and dumps `kept` rows wholesale into
   {slug}.json (:765) — salary flows automatically; verify its emit
   doesn't strip keys if industry CSV consumers exist (out of scope).
8. Mirror/lanes: NO changes (whole-file registry-driven sync —
   build_public_mirror.sh:332-341/:363-368; same artifact paths).

**pm bit-identity decision (must be explicit)**: adding the keys
unconditionally puts salaryMin/Max on pm bundle rows too — the pm
identity doctrine pins the pm artifact
(test_s41_family.py:269-282). Follow the **smb_signal precedent**
(role_sweep.py:2787-2789: gen/dmm rows carry `smb_signal`, pm rows
carry no key): gate salary to gen/dmm (`family in _B4_FAMILIES`),
pm untouched. If the owner wants pm salary later, that's its own
doctrine-change session.

---

## Cross-cutting

### F19 (P1) — The identity pins D1/D2/D4 touch (test files + the same-change rule)

- **test_s41_family.py**: `test_default_pm_unchanged_paths` (:269-282 —
  pm envelope carries NO locked_endpoints record), `TestFamilyIsolation`
  (:207-257 — dmm writes dmm paths only; "locked_endpoints" recorded for
  dmm), `test_registry_has_both_families_and_distinct_paths`
  (:173-183 — pins **dmm's** locked list incl. l0_bundle; the gen unlock
  does not touch this pin, the dmm lock must stay).
- **test_s47_b4_catchall.py**: `test_gen_family_registry_entry`
  (:155-161) pins `spec["l0_bundle"] is False` for gen — **must be
  updated in the same change** as F13 (S47 F4b lesson: a yml/test pin
  that contradicts the registry is the restore-is-a-shotgun class);
  `test_adzuna_fetch_carries_category_and_remote_kwargs` (:232) — the
  rotation must keep the kwarg contract (rotation is orthogonal);
  `TestT3RosterReopenings` (:282-312) greps role_sweep's source for the
  zip/gd t3 wiring anchors — keep those blocks intact when editing the
  roster for the startup unlock.
- **test_s40_role_sweep.py**: ukey-identity merges (:54-261) — board
  rows share urls with aggregator doubles only in rare repost cases;
  the ukey rule (:2344-2363) is url+title+source-scoped, unaffected.
- **test_s41_jd_refetch.py**: SELECT_RULES pins (:242-301) — the
  transport-table changes for the netlify choice need pin updates.
- D1's probe/jd_refetch wiring touches no identity test (the audit
  tools are unpinned). D2's pm path is provably untouched (separate
  function + family-gated dispatch). D4's salary must be gen/dmm-gated
  (F18) to keep the pm pins green.
- Verdict: **none of D1/D2/D4 inherently violates the pm bit-identity
  doctrine** — provided F18's gating and F13's pin update land with the
  changes.

### F20 (P2) — S35/S36 artifact rule: no NEW lane-written artifacts except the optional families index; the real gap is the job-explorer push step being outside any scripted flow

The rule (.agents/kb/distillations-s35.md §2: "adding a lane-written
artifact = grep every workflow's rescue globs + the mirror's back-sync
rsync list + the checkpoint `git add` pathspecs. Three seams, all must
agree"; S36's 5-member form incl. the .gitignore whitelist —
.agents/kb/distillations-s36.md D-S36-K1) applied to the designs:

- **D1**: no new artifacts. jd_cache.jsonl / jd_refetch state+report
  are already 5-member-registered (mirror union-merge
  build_public_mirror.sh:212-253; state back-sync :281-290; gitignore
  whitelist `!ingest/data/roles/` .gitignore:12; lane checkpoints in
  jd-refetch.yml). The census probe state files live in audit/s48/
  (ad-hoc research tree, not lane-written).
- **D2**: no new artifacts (the gen quartet + roles-gen.json are
  registry-covered: build_public_mirror.sh:147-185 quartet newest-wins,
  :332-341 ui files, role-sweep-gen.yml:139 checkpoint PATHS).
- **D4**: no new artifacts (salary rides existing files).
- **D3**: (a) if `families.json` is **lane-written** under
  ingest/data/ui/, it is NOT registry-covered (the mirror handlers
  derive from FAMILIES ui_file only) — it would need the checkpoint
  PATHS + a mirror back-sync handler + (gitignore already whitelists
  the ui/ tree) in the same change. **Recommended**: do NOT lane-write
  it — derive it client-side from the three bundles' headers, or write
  it in the job-explorer repo at push time. (b) **The job-explorer
  data push itself is a manual/owner step outside
  build_public_mirror.sh** (that script syncs archive↔org only; the
  UI repo gets data via `build_ui_bundle.py --out public/data`
  + the roles-*.json copies — README + scripts/build_ui_bundle.py:229).
  D3's "the org pipeline repo sync rides the existing
  build_public_mirror.sh flow" is true for the org repo but the
  job-explorer push must be named as a runbook step or scripted
  (copy roles-{pm,gen,dmm}.json + jobs.json + index.json + desc/ →
  public/data, commit, push) — otherwise the mirror goes stale again
  exactly as it did on 2026-10-19.

### F21 (P3) — Cosmetic/consistency notes

- The census funnel `blocked` docstring + README semantics (F3) and the
  gen yml arithmetic comments (F17) should be refreshed in the same
  commits.
- `env["sources"]` verdict strings for netlify-tier legs should carry
  the transport name (e.g. `ok:netlify`) so drift records stay
  diagnosable.
- roles-view FAM_LABEL additions (F14) and the h1/metadata
  parameterization.

---

## Amendment shortlist (the orchestrator's checklist)

1. **D2 (P0)**: l0 rows bypass classify_gen entirely — shared-machinery
   gate only (F6/F7); deny-lists and g1/g1b/screening OFF for l0 rows
   (all-roles doctrine) or ON (office doctrine) — pick and document;
   `bucket` demoted to pending for l0 rows; family_evidence="l0_corpus".
2. **D2 (P1)**: posted from `earliestEvidenceDate` (F8) — fixes the
   live garbage-postedOn bug AND arms cross-source merges; measure the
   merge cost, index `_exact`/`_core` if the Tuesday triple-leg nears
   90 min (F9); no 60d projection-side staleness bound (F10).
3. **D2 (P1)**: wwr/muse/talent parameterization is URL/QUERY-level,
   not filter-level (F12); hn needs an unfiltered adapter mode.
4. **D1 (P1)**: status-routed ladder (blocked→netlify, js_wall→
   playwright, CF→firecrawl) (F1); helper in role_sweep.py (F2); wire
   BOTH the root loop and fetch_page; extend transport_summary;
   re-measure fc/probe (F3); max_bytes ≥400k on fleet jobs; verify
   blob scope + inline ceiling at wire time (F4).
5. **D4 (P0-if-missed)**: six-seam salary passage list (F18) — the
   seed-envelope map (#5) and merge inheritance (#2) are the silent-
   loss traps; gate salary to gen/dmm (smb_signal precedent) to keep
   the pm pins green.
6. **D3 (P0-for-load)**: families index + lazy per-family fetch +
   2,000-char UI desc cap for gen/dmm (or two-tier excerpts) (F15);
   parameterize the five PM hardcodes in roles-view.tsx + page.tsx
   (F14); name/script the job-explorer push step (F20b).
7. **Same-change rule**: test_s47_b4_catchall.py:160 l0_bundle pin,
   test_s41_jd_refetch SELECT_RULES pins, yml arithmetic comments
   (F17/F19).
