# S47-W2b — Wave 2, facet B: industry fixes + craigslist T0 lane + census bridge (findings)

Audit agent: S47-W2b · 2026-10-26 · repo `/home/z/jsr/repo` (engine + artifacts,
READ-ONLY — nothing edited, nothing committed, no sweeps/fetches run; every number
below recomputed in python from the artifacts, the census JSONs, and — for the
denominators — the raw sibling CSLB master itself). Targeted tests only:
`test_s41_industry.py + test_s42_industry.py + test_s47_craigslist.py` =
**113 passed**.

Scope: (1) the S47-B 7-fix round in scripts/industry_sweep.py + NEW-bug hunt;
(2) the craigslist T0 lane (role_sweep.fetch_craigslist + craigslist_sweep.py +
the 2026-10-26 artifact); (3) the census bridge (audit/s47/census/); (4) the F9
vertical-coverage claim cross-checked against the craigslist rows; (5) the
industry artifacts' staleness.

Severity: P0 = data-loss/silent-wrong-results · P1 = lane-killing/coverage-killing ·
P2 = efficiency/measurement gaps · P3 = polish.

---

## §0 Verified sound (recomputed, not read from prose)

**The 7 S47-B fixes — each verified against its round-1 finding, on the shipped
us artifact, with NO new bugs found:**

1. **Fix 1 (A2-4, distinct rollups)** — `industry_sweep.py:352-372`: recomputed
   on the shipped artifact, **740/3,964 groups** have the old `n_locations` ≠
   `len(locations)` (exact reproduction of A2-4); The Staff Pad's roofing-sales
   group is `n_locations 72 / distinct 24` → the new print "· 72 rows ×24
   locations" is honest. Sort by `-n_rows` keeps the old row-count order.
2. **Fix 2 (A2-5, suffix-stripped keys)** — `:251-349`: **774/14,877** kept
   titles re-key (exact match to S47-B's claim); head unique **3,964 → 3,922**
   (**42** key-splits healed — exact). Strip classes: 272 city-ST tails,
   322 salary tails, 40 city/paren, 140 other (all inspected: `| nyc`,
   `- miami`, `(seattle)`, `…starting at 65k` — every sampled strip is a
   genuine city/salary tail). **Over-strip hunt: CLEAN** — 0 empty keys, the 3
   bare-number strips (200k ×2, 65k ×1) are real salary tails, "Manager in
   Training"/"(Experience Required)"/"Estimator 2" guards hold, `US_STATES` is
   lowercase so `_CITY_ST_TAIL` fires on the lowercased key (the S42 `_LOC_PAREN`
   dead-code class is NOT repeated), and all five patterns require non-empty
   matches → the innermost-out while-loop provably converges.
3. **Fix 3 (A2-6, kept-counter alias)** — `:381-385, :780-782`: report lines
   now print li_keyword 227 / trio 2 / wellfound 0 (honest zero) against the
   artifact's `by_source_kept` — no source dropped: `_SRC_ALIAS` covers exactly
   the trio subsources that exist in code (`arbeitnow|jobicy|remoteok`,
   role_sweep.py:723,737,751) + `li` (:661); ziprecruiter/dice/etc. tag their
   own roster names directly. The muse/wwr seed-carried rows (A2-16) stay
   invisible-but-labeled — pre-existing, not regressed.
4. **Fix 4 (A2-10/F20, per_query)** — `:509-542, :696-714`: the persisted
   table is capped at `max(len(queries), 8)` per source (45 us) — **no
   unbounded growth** (only the capped table lands in the artifact); every
   fetcher tags a `query` (feed pseudo-queries included, acknowledged).
5. **Fix 5 (A2-11, jd_cache consult)** — `:577-582, :626-635`: semantics
   verbatim to role_sweep.py:2041-2049 (status ok + `desc_len` strictly-longer +
   `_jd_overlap_ok`); fail-soft on absent cache; recomputed overlap with the
   shipped us artifact = **exactly 1** kept row upgradable (cache 4,228 entries)
   — matches S47-B's measurement. Cache entries always carry `desc`/`desc_len`
   (jd_refetch.py:417-434) → the `_cinfo["desc"]` access cannot KeyError.
6. **Fix 6 (A2-9, dice 60d)** — `:606-611`: labeled drop before the region
   gate; the gate-sums-to-raw invariant is test-pinned; dateless never drops;
   seed dice rows are pre-bounded by `_seed_prior` (no double effect).
7. **Fix 7 (A2-B7, adzuna stamp)** — `:666-676`: stamp-only; fetch_adzuna
   stamps `adzuna_category` on every row (role_sweep.py:503-517) — the report
   line "N stamped, 0 filtered" is structurally incapable of filtering.

**The craigslist T0 artifact (2026-10-26, 9,945 rows / 30 metros / 12 queries)
— every structural claim verified:**
- Ledger↔rows EXACT: all 30 `cities_run` row-counts match the row contents;
  the per-query verdict counts match the rows (all 360 city×query cells).
- Row metadata §8: title/loc/url/rid/source/query present on **9,945/9,945**;
  dateless stamped everywhere (`posted:""`, `dateless:true`); company honestly
  empty (title-text doctrine); rid↔url tail 1:1.
- `unique_posts` gate: 8,245 unique rids / 1,700 cross-query dupes (1,245 rids
  under >1 query, max multiplicity 6) — recompute == `gates` exactly.
- Pacing: `time.sleep(3.0)` per fetch (role_sweep.py:2909); ledger timestamps
  03:01:34→03:25:35 ≈ 24 min for 360 fetches — consistent with 3s pacing.
- Doctrines in code: canonical `www.craigslist.org/search/area/{city}?cat=jjj`
  URL; **no yml exists** (grep + the `test_no_github_lane_exists` pin);
  captcha → the city pauses, no bypass; 1 page per (city,query) — no per-post
  fetches; dateless rows, no dates recovered.
- Fresh-sweep-wins filter: **no off-by-one and no wrong-prefix class** — the 30
  city slugs are pairwise non-prefix (the trailing `:` also guards); window
  math is ceil-division with safe slice bounds (30/3 → [0:10][10:20][20:30]).
- No parser cross-row bleed: all 9,945 locs are "in-city (metro)" form; the 170
  odd locs are poster-authored text ("Just $19.95/Mo! (Limited Beta Launch)"),
  not regex bleed.
- Report twin honest: totals table == artifact recompute exactly.

**The census bridge — every README number recomputed from the JSONs, and the
denominators re-derived bit-for-bit from the raw sibling master** (single
streaming pass, read-only): rows 245,545 / CLEAR 233,668 / phone 245,291 /
**CLEAR+phone 233,427** / **hire-capable 118,773** / person-shaped 86,348;
C-20 11,644/11,632 · C-36 17,591/8,584 · D-* 20,185/13,332 — all EXACT.
Numerator: 313 CA companies (of 2,955 normed / 400 CA rows; any-loc bracket
320; 74 unattributed). Coverage: 313/233,427 = **0.134%**, 313/118,773 =
**0.264%** — README's 0.13%/0.26% ✓. Slice: 70/70/60, all CLEAR+phone+
hire-capable+Corporation, county spread exact, personnel_count null
+ documented proxy stack; pools 7,321+9,857+10,135 = **27,313** ✓.
Domains: **35/50** (30 HIGH + 5 MEDIUM), 15 null, C-20 22/27 · C-36 3/9 ·
D-* 10/14 ✓; the 2 verification-rejected domains are honestly null with notes.
Board seeds: **34** (29 HIGH + 5 MEDIUM; C-20 22 / D-* 9 / C-36 3; 8 counties)
= the 35 domain-found minus Swinerton (the 1 harvest match in the top 50) ✓.
**PII: clean** — slice fields are public CSLB license record fields only (no
street address, no owner names; all 200 are Corporation-form so even
business_names are trade names). **Freshness: exact** — master LastUpdate true
max 2026-10-22 (date-parsed, not string-compared) → vendored 10-26 → re-vendor
by **2026-12-21** = the 60d bound ✓. `build_census_phase1.py` is re-runnable,
deterministic, no network; evidence trail complete (q1 50 + q2 14 queries,
r1/r2.json raw evidence, verify_domains.sh + 37-entry verify list = 35
accepted + 2 rejected).

**The F9 vertical claim cross-checked (see §2)** — pool/appliance/junk/moving
yield 67/122/41/228 unique T0 posts vs 0/0/1/2 aggregator head rows: the
round-1 "they live at T0" conclusion is CONFIRMED (with a relevance caveat,
finding W2B-2).

**Industry artifacts**: both `home_services_us.json` (ran_at
2026-10-23T18:21:25Z) and `home_services_ba.json` (18:21:36Z) are the pre-§6
Oct-23 runs — no `per_query`, no row-level `query`, no jd_cache/adzuna stamp
counters (expected; the Friday lane mints the v2.2 artifacts — see §3).

---

## §1 Findings

| ID | Sev | Where (file:line / artifact) | Finding | Fix |
|---|---|---|---|---|
| W2B-1 | **P1** | craigslist_sweep.py:85-97 (run_window) | **A blocked/partial sweep CLOBBERS the prior complete city sweep.** The fresh-sweep-wins replace runs unconditionally after `fetch_craigslist` returns — including when the verdict is `blocked:captcha` (rows from queries before the captcha, rest skipped) or `blocked` (0 rows, all queries errored). The lane's own doctrine says a captcha'd city "pauses until the next window" — but the code deletes that city's accumulated rows and installs the partial/empty set. Silent cross-window data regression; the artifact is the only store (rows are dateless and un-re derivable without a re-fetch). Same class: a full-http-error city sweep (`blocked`) zeroes it. Sub-note: the filter's `or` fallback (`r.get("query") or f"cl:{city}:"`) DROPS query-less rows rather than keeping them — a no-op today (all rows carry query) but backwards for a defensive default. | Replace only on a verdict starting `ok`; on blocked/error keep the prior rows and record `blocked:captcha (prior N rows kept)`; pin it (the current test only pins the ok-path replace). Make the fallback keep, not drop. |
| W2B-2 | **P2** | craigslist_sweep.py:71-78 (per-query totals); artifact | **The report presents fetch-yield as vertical yield; the office/moving queries are heavily contaminated.** "moving: 3211" — 1,215 of those titles are CDL/owner-operator/OTR **trucking** posts (38%), only 228 are mover-class (7%), and the rest is generic noise (chefs, DevOps…); office-manager query rows are 21% office-token-relevant, dispatcher 16% (craigslist search relevance is loose). The F9 conclusion survives on title-token counting (§2) but the per-query table overstates vertical presence 2-14×. | Add a title-token relevance column (or a per-vertical token table like §2 below) to the report; consider splitting "moving" into "movers" + "moving company" and a trucking deny. |
| W2B-3 | **P2** | artifact rows (20); build_public_mirror.sh:246-251 | **20 titles carry personal phone numbers ("Houston O/O \| Home Weekends \| Tina 713-493-2288" ×4, "CDL-A Owner Operators … Tina …" ×several) and the industry mirror handler rsyncs `ingest/data/industry/` wholesale** — the craigslist artifact (republished post-title text) rides the mirror verbatim. The B5 ToS posture said "derived counts + per-company leads only, NEVER republished post text"; the implemented scope keeps full titles (S47-B's framing: title text IS the T0 signal). The phone numbers are poster-published, but redaction is cheap and reconciles the two doctrines. | `re.sub` digit-runs ≥7 out of titles at ingest (or a documented exemption note); confirm the mirror posture for title text once, in the runbook. |
| W2B-4 | **P2** | audit/s47/census/* + README vs home_services_us.json (ran_at 2026-10-23T18:21:25Z) | **The census bridge's headline numbers are pinned to the pre-§6 Oct-23 artifact.** All numbers verify today (§0), but the numerator side (313 CA companies / 2,955 / 400 / the county distribution feeding the top-10 and the 200-slice quotas) derives from the harvest the Friday lane replaces (3,922 keys after the suffix heal, ~279 careerjet seed rows aging out, ~14 stale dice rows dropping, possibly different live sources). Nothing fails loudly when the harvest moves — the README's "0.13% of the licensed universe" silently drifts. | Re-run `build_census_phase1.py` (no network, ~1 pass) immediately after the Friday regeneration + re-verify the README numbers; add the re-run to the lane's post-run checklist. |
| W2B-5 | **P2** | craigslist_sweep.py:39-46 (_load) | **A corrupt-artifact read silently resets to the empty skeleton.** `_load` catches ALL exceptions → returns `{"rows": [], …}`; `run_window` then overwrites the artifact with only the new window's cities — every other city's rows silently gone. Trigger is unlikely under the atomic tmp+replace write (`_save` is correct), but a partial disk write or a manual edit is total loss, silent. | Fail loud on JSONDecodeError (or stash the corrupt file as `.bad` and refuse to clobber); same class exists pre-existing in `industry_sweep._seed_prior` (corrupt → no seed, honestly labeled `ok:skipped`). |
| W2B-6 | **P3** | industry_sweep.py:532-542 (per_q_raw) vs :679-682 (per_q_kept) | **per_query asymmetry: seeds count in `kept` but never in `raw`.** Raw is counted only in the fetch loop; kept is counted for any kept row carrying a query — and seeds re-enter with `query` fields once the prior artifact is a v2.2 one. The first post-fix run is honest (current seeds lack query); from run 2 on, careerjet can show raw 0 / kept thousands. | Count seed rows into per_q_raw (labeled) or persist a `seed:true` flag per cell; document the column semantics in the report line. |
| W2B-7 | **P3** | craigslist_sweep.py:70 | **The report's city-verdict column is truncated at 80 chars** — every city row loses its moving/office-manager/dispatcher counts (the three biggest queries) in the twin; only the aggregate per-query table compensates. | Widen the column, or print the verdict ledger counts from `cities_run` instead of the raw verdict string. |
| W2B-8 | **P3** | role_sweep.py:2887-2895 (row build); artifact | **945 titles (9.5%) carry undecoded HTML entities** (`&amp;`, `&#39;`, `&nbsp;`) — degrades the title-token signal (the only T0 signal; my token scans under-counted slightly because of it). | `html.unescape(title)` at ingest; re-key nothing (rids/urls unaffected). |
| W2B-9 | **P3** | role_sweep.py:2894-2906 (row shape) | **§8 gaps on craigslist rows: no per-row `fetched_at` and no geo/geoTier tag.** The F15/F20 amendments make the field scope (title/loc/url/rid/source/query + dateless) doctrine-allowed; the run timestamp lives only in the city ledger, and a T0 census would benefit from a `region_tag` stamp for city-side aggregation. | Add `fetched_at` (or document the ledger as the authority) + a geo tag pass at driver level; S. |
| W2B-10 | **P3** | role_sweep.py:2883 | **The captcha heuristic is a substring check** — `"unavailable" in html.lower()[:2000]` — a results page legitimately containing "unavailable" early (JS/ARIA text) false-positives the city into `blocked:captcha` (and via W2B-1, clobbers its prior rows). No city hit it in this run (30/30 ok). | Anchor on a title/status marker; keep the honest-blocked doctrine. |
| W2B-11 | **P3** | industry_sweep.py:251-320 (documented residuals) | **The S47-B-documented `_title_norm` residuals stand** (non-city parentheticals like "(Experience Required)"; non-city "in <X>" tails; no-comma "Dallas TX" state tails). Independently confirmed; no NEW over-strip found (§0.2). | Accept as documented, or extend the paren set conservatively; low value. |
| W2B-12 | **P3** | industry_sweep.py:633-635 | **`jd_cache_hits` increments at upgrade time — before the affirm/level gates** — so the counter includes desc upgrades on rows subsequently dropped. The report label "N desc upgrades" is accurate, but a reader will read it as "kept rows enriched". | Move the increment next to the kept append (or relabel "desc upgrades (pre-gate)"). |

---

## §2 The F9 vertical cross-check (round-1 claim vs the craigslist rows)

Round-1 (findings-a2 §4): 13 of 18 verticals yield ≤2 head rows on aggregators;
pool/appliance = 0. Cross-check on the craigslist artifact — **title-token
matching over unique post ids** (query-bucket yields overstate: W2B-2):

| Vertical | Aggregator HEAD rows (round-1) | craigslist T0 unique posts (title-token) | Verdict |
|---|---|---|---|
| pool service | **0** | **67** | yields at T0 ✓ |
| appliance repair | **0** | **122** | yields at T0 ✓ |
| junk removal | 1 | **41** | yields at T0 ✓ |
| moving | 2 | **228** (238 rows, 32 trucking-contaminated) | yields at T0 ✓ |
| hvac | 731 | 316 | both carry it |
| plumbing | 410 | 386 | both carry it |
| roofing | 414 | 281 | both carry it |
| electrician | 338 | 415 | both carry it |
| landscaping | 283 | 304 | both carry it |
| handyman | 26 | 310 | T0-heavy ✓ |
| office/admin (query "office manager") | — | 334 | T0-heavy |
| dispatcher (query) | — | 141 | T0-heavy |

**Conclusion: the round-1 T0 thesis is CONFIRMED** — the zero-aggregator
verticals exist in volume at T0 (67-228 unique posts), and the office-side
queries show the T0 lane's complementary strength. The caveats: craigslist's
search relevance is loose (the per-query fetch buckets contain 50-84%
off-token rows; W2B-2), and the numbers above are title-token lower bounds
(W2B-8 entities under-count ~9.5% of titles).

---

## §3 Post-regeneration MUST-verify list (the Friday industry lane, scope 5)

Both shipped industry artifacts are the pre-§6 Oct-23 runs. After the lane
regenerates them (v2.2), re-verify:

1. **The 7 fixes' first live numbers**: `headlined_unique` 3,964 → ~3,922 (42
   healed keys), the report's kept lines (li_keyword 227-class numbers), the
   FULL head list (no [:300] cap), `per_query` + per-row `query` present,
   `adzuna_category_stamped` > 0, `jd_cache consult: ok:Nentries` line, and
   `drop:stale_dice` ≈ 14 with gate sums still equal to raw.
2. **The census re-run** (W2B-4): `build_census_phase1.py` over the new
   artifact + README refresh — 313/2,955/county distribution will shift.
3. **The careerjet decay curve** (A2-2, unfixed by design): expect kept to
   drop ~279 rows on the first post-fix run; confirm the seed union carries
   the rest and `seed_envelope` stays `ok:N`.
4. **Run 2+ per_query semantics** (W2B-6): the kept>raw asymmetry materializes
   when the v2.2 artifact becomes the seed source.
5. **The craigslist artifact** is independent of the lane (fresh, 2026-10-26)
   — no re-verification needed there; the next weekly T0 sweep should pair
   with the W2B-1/W2B-8 ingest fixes.

---

*— S47-W2b audit sub-agent. Evidence: all numbers recomputed in python from
the artifacts/census JSONs + a single read-only streaming pass over the raw
CSLB master; 113 targeted tests green; no code edited, nothing committed.*

**P0: 0 P1: 1 P2: 4 P3: 7**
