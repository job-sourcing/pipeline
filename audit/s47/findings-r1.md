# S47-R1 — Adversarial review of DESIGN-S47 (findings)

Reviewer: S47-R1 · 2026-10-24 · repo `/home/z/jsr/repo` (engine read-only; nothing
modified, nothing committed but this file). Evidence base: DESIGN-S47 + the a1/a2/a3
audit round · sibling B4/B3/B1/S44 docs · live recomputation of every headline number
against the org artifacts (`/home/z/org/repo/ingest/data/`), org git history
(91c80c2 → 16f4757), live engine runs (`classify_dmm` over the B4 100-title list;
`_select_targets`/`_resolved` replay against the live cache), one polite craigslist
egress probe from THIS box, one read-only fleet-credit check (4 keys, 5,106 credits
live). Severity: P0 data-loss/silent-wrong-results · P1 lane/coverage-killers ·
P2 measurement/efficiency · P3 polish. `[K]` = recalled, not re-verified.

---

## §0 Verdicts per design section

| Design § | Topic | Verdict | One-line reason |
|---|---|---|---|
| §0 | Verified state table | **REWORK** | The headline "4,409 rows post-restore" is **false against every live tree** (F1); three more §0 numbers are muddled (F12, F18) |
| §1 | T0/T1/T2 tier model | **SHIP** (amend prose) | Model matches B1 §0.10 / A2 §3 / B4 §1.1 evidence; craigslist row-format facts and the census-yield expectation need corrections (F15, F21) |
| §2 | DMM widening | **REWORK** | "No grammar work" is false (25/100 titles route `other`, F4); monthly-cron timeout/quota unsolved (F6); geo ladder unpriced (F7); sector policy under-specified (F14); pre-widening hygiene missing (F4b) |
| §3 | Craigslist lane | **AMEND** | Box-side/ToS posture honest and consistent with S44 W4; but the posted-date field doesn't exist in the live markup, the URL form is the redirect (not canonical), and pacing/wall-clock contradict B1 (F15) |
| §4 | Census bridge | **REWORK** | Numerator wrong by ~12× (3,964 = unique roles, not companies; CA-slice ≈ 317 companies, F8); "C-10 plumbing" is the wrong trade code (F10); the website-discovery step has NO existing machinery (F9); CSLB master is a cross-repo dependency (F11) |
| §5 | Transport matrix | **REWORK** | Two glassdoor bugs shipped-today (P0/P1: F3, F2); the fc_relay backlog is ~2,812 rows, not 923 (F5); "lane weekly thereafter" not wired (F16) |
| §6 | Industry P2 fixes | **SHIP** | All 7 items map 1:1 to A2 findings; one touches a pinned test and one re-keys the rollup metric (F19) |
| §7 | Full-fetch plan | **AMEND** | Local-first discipline is right; but item 1 assumes zip/gd wiring that doesn't exist (F17), item 4's budget/chunk math is wrong (F5), and the Nov-1 cron fires before any verification (F6) |
| §8 | Metadata doctrine | **AMEND** | Sound doctrine, but current artifacts would fail it today (query/geoTier/fetched_at absent) — §6.4 must land before §7.5's gate; scope it against §3's no-post-body rule (F20) |

---

## §1 Findings

### F1 — P0 · §0's headline restore does not exist; the shipped bundle is still the clobbered narrow artifact
**Evidence**: DESIGN-S47.md:21 ("4,409 rows post-restore (was 3,416 … 993 lane rows
re-admitted from org rev 91c80c2)") vs live: `/home/z/org/repo/ingest/data/ui/roles-dmm.json`
rows=**3,416**, `envelope.ran_at=2026-10-21T23:47:00Z`; jsr twin identical
(`/home/z/jsr/repo/ingest/data/ui/roles-dmm.json`, 3,416); `dmm_envelope.json` both repos
3,416/10-queries. Org git: the only roles-dmm.json revisions are `91c80c2` (3,823, the
17:54 lane) and `16f4757` (3,416, the mirror that clobbered it); **no rev anywhere has
4,409 rows**; `rg 4,?409` over jsr audit/worklog = 0 relevant hits. The drift ledger
tail is still 3,823 (`roles:dmm.runs.jsonl`, 17:54) and `drift_baseline.json roles:dmm`
still says 4,222 — monitoring describes neither the shipped 3,416 nor the claimed 4,409
(audit A1-A2 / A3-F7 unfixed).
**What breaks**: §7.5's verification ("envelope == bundle rows") passes against a
phantom baseline; the 993 lane rows (A1: l2 layer 674→1, jooble 942→327, findwork
52→39) remain lost; the next sweep's seed union reads the 3,416-row bundle
(role-sweep-dmm.yml:96), so the loss compounds.
**Amendment**: actually perform the union-restore (re-run the sweep with the 91c80c2
bundle as an extra seed input, or a one-shot union of the two revisions under the merge
ladder), commit it, stamp `run_origin` in the envelope, and add the drift cross-check
(bundle.rows vs ledger tail). Until then §0's first row must read "3,416 shipped /
3,823 lane-lost / restore pending".

### F2 — P1 · glassdoor refetch rows are unreachable under EVERY transport (SELECT_RULES superset bug)
**Evidence**: jd_refetch.py:140 (`"glassdoor": (None, "fc_relay")`) vs
jd_refetch.py:210-211 — `_ok = ({"direct","hk_only"} if transport_filter == "fc_relay"
else {transport_filter})`. On a direct leg, _ok={direct}: the fc_relay rule is skipped
(correct). On an **fc_relay** leg, _ok={direct,hk_only}: a row whose rule transport IS
`fc_relay` fails `if transport not in _ok: continue` (:222) — **glassdoor is never
selectable by any transport**. DESIGN-S47.md:137 claims "glassdoor rows jd-refetchable
via fc_relay" — false as shipped.
**Amendment**: `_ok = {"direct","hk_only","fc_relay"} if transport_filter == "fc_relay"
else {transport_filter}` (one line), + a test replaying a glassdoor row through both
legs.

### F3 — P0 · `fetch_glassdoor_zenrows` fetches exactly ONE query per run while reporting `ok:firecrawl`
**Evidence**: role_sweep.py:2617-2630 — `probed=False`; per iteration
`d, st = (_fc_scrape(...) if queries and not probed else (None, "skip")); probed=True` →
query 1 scrapes; every subsequent query gets `(None,"skip")` → `errors+=1` → with rows
non-empty the loop runs to the end and returns `rows, "ok:firecrawl"` (:2650-2651).
The ziprecruiter twin (:2471-2483) reuses the probe for `qi==0` and scrapes the rest —
the glassdoor port broke the pattern. Docstring says "1 page/query" (:2611) — the code
delivers 1 page/**run**.
**What breaks**: §7.2's industry re-runs would measure glassdoor at 1/45 (us) and 1/27
(ba) queries with an honest-looking verdict — silent-wrong coverage, the exact class
§0's "verified state" table exists to prevent.
**Amendment**: mirror the ziprecruiter qi==0 reuse (probe once, reuse for q[0], scrape
q[1:]); verify with a 2-query offline parse test.

### F4 — P1 · "only the query list changes, no grammar work" is false: 25 of the 100 B4 titles route `other`
**Evidence**: DESIGN-S47.md:66-70 vs live run of `classify_dmm` (rolefamilies.py:872)
over the exact B4 §3.2b 100-title list (s46-b4:268-367): **38 dmm / 37 adjacent /
25 other**. The `other` list: digital marketing associate · ad operations
specialist/manager/analyst · ad trafficking specialist · head of growth · vp of growth ·
user acquisition manager · organic search manager · social media analyst · content
manager · content writer · creative strategist · ad creative specialist · email
campaign manager · crm manager · retention specialist · marketing automation
specialist/manager · marketing technology specialist · martech specialist · marketing
analytics manager/specialist · marketing data analyst · affiliate manager. Mechanism:
DMM_TOKEN_HEADS `ad[\s-]?ops?` (rolefamilies.py:841-844) doesn't match the spelled-out
"ad operations" (no boundary after "op" in "operations"); DMM_DEMAND_CORE (:830-840)
requires growth+head-order, so "head of growth"/"vp of growth" miss; content/crm/
automation/analytics forms are absent from DMM_ADJACENT (:851-869). Note the CURRENT
`DMM_QUERY_TAIL` already contains "ad operations specialist" (rolefamilies.py:912) —
the Nov-1 monthly run would query a title the gate then drops.
**F4b — P1 (the audit-folded hygiene set is missing from the design)**: A5 wwr alias
still live (rolefamilies.py:962 locks `"wwr"`; the roster name is `"wwr_rss"`,
role_sweep.py:1671 → wwr RUNS for dmm while the envelope claims skipped — with widened
queries the PM feed's adjacent rows leak); A6 findwork runs `queries[0]` only
(role_sweep.py:916-917 → 19/20 new core queries never hit the full-JD source); A7
`--gj-only` probes `PM_QUERY_CORE[:2]` under any family (role_sweep.py:2399); A9
timeout (see F6).
**Amendment**: a grammar pass for the 25-title list (extend DMM_TOKEN_HEADS with
spelled-out `ad\s+operations`, add head/vp-of-growth + user-acquisition + automation/
martech/analytics/content-writer forms to DEMAND_CORE/ADJACENT as appropriate), pinned
by extending the 47-row DMM_CASES block (test_s41_family.py:54-111); land A5/A6/A7
before the widening, per A1's own §3 item 8.

### F5 — P1 · The fc_relay backlog is ~2,812 rows/credits, not 923; the chunk math violates the design's own 9-minute rule
**Evidence**: DESIGN-S47.md:141 ("923 rows (pm 16 + dmm 907) … ≈ 923 credits (18% of
fleet)") vs live replay of `_select_targets`+`_resolved` (jd_refetch.py:204-236,
376-387) against the org bundles + cache: dmm direct-todo **907** ✓, but dmm
**fc_relay-todo = 1,521** (jooble 284 + careerjet 146 + adzuna 1,066 + dice 24 + indeed
1) and pm **fc_relay-todo = 1,291** (jooble 521 + careerjet 287 + adzuna 431 + …) —
the pm "16" is stale (org `jd_refetch_state.json`: direct remaining **0**; the 16/1,028
was pre-drain per A3 §4). Total ≈ **2,812 credits ≈ 55% of the live 5,106-credit fleet**
(read-only `_fleet_credits()` run this review; §0's 5,117 already drifted by 11).
Pacing: `_fetch_one_fc` (jd_refetch.py:263-289) = waitFor 2.5s + scrape + 1.5s sleep ≈
5-9s/row → the default 480s leg binds at **~65 rows, not 150** → ~43 legs ≈ 6-7 h of
foreground; a "150/leg" chunk is 15-22 min > §7's own ≤9-min rule
(DESIGN-S47.md:162,174).
**Amendment**: restate §5 row 6 and §7.4 as: backlog ≈ 2,812 (55% of fleet), legs of
~65 rows/~8 min, ~43 chunks; probe-first (10 rows: 5 careerjet jobviewtrack + 5 jooble
detail URLs) before committing the fleet — firecrawl passing jooble/careerjet walls is
UNPROBED (the design says "probe" for careerjet only, §5 row 4).

### F6 — P1 · The monthly `--full` run (cron shipped today) will time out and breach adzuna's 250/day cap — a blind schedule contra §7's own doctrine
**Evidence**: role-sweep-dmm.yml:34 (`0 13 1 * *`) + :87 (FULL_SWEEP) shipped; timeout
stays **60** (:47) with the 20-query-era comment (:14). Worst case li alone: the 429
ladder sleeps 0/45/60/90 per variant (role_sweep.py:530) ≈ 195s+fetch × 100 queries ≈
5.5 h post-widening (A9 measured ~66 min at 20 queries); artifacts are written only at
sweep() END (:2175-2340) → a timeout loses the whole run including the drift append.
Adzuna: 100 queries × 10-page cap (role_sweep.py:411-441, break on <50/page) at the
measured v1 density (789 raw/query, B4 §3.8) ≈ 300-500 requests vs the **250/day free
key shared with pm + industry** (all lanes wire `secrets.ADZUNA_API_KEY`:
role-sweep-pm.yml:78-79 class, dmm:78-79, industry same); B4 §3.9's own answer is
"~350 **over 2 days**" — the shipped cron runs it in one. The 2026-11-01 cron fires the
never-run tail before §2's review+impl lands — "nothing is blind-scheduled"
(DESIGN-S47.md:163) is contradicted by §2's own shipped cron.
**Amendment**: (i) split the monthly rotation across 2-3 dispatches (a `--query-window`
flag or 3 cron slots), (ii) cap the li 429 ladder (skip rungs) or drop li from --full
mode, (iii) raise timeout to 90 (pm's precedent, role-sweep-pm.yml:51), (iv) verify ONE
local --full run before the cron's next fire — or comment the cron out until then.

### F7 — P1 · The geo ladder is folded into dmm without a budget line, and its merge semantics need more than "a preference"
**Evidence**: DESIGN-S47.md:72-75 puts `--geo-ladder` (B4 §3.3) in the DMM section, but
B4 §3.9 priced dmm at **T3-only** (~180 req/wk; s46-b4:538) — the ladder row belongs to
gen (~260, s46-b4:537). dmm core-20 × (T1a 4 metros + T2 + T3) = **120 adzuna
query-scopes ≈ 360-600 requests in one Wednesday run** — alone over the 250/day cap,
before pm-full (Wed 12:00Z, role-sweep-pm.yml:37) stacks ~42 more. Merge semantics:
survivor selection is LAYER_RANK-only (role_sweep.py:2073-2077) and `loc` merges
donor-fills-blanks (:2096-2099) — a "more-specific geoTier" preference must be an
explicit rank override inside the merge block (t1a>t1b>t2>t3>t4, taken from EITHER
survivor or donor), plus None-handling for seed rows (the ui seed bundle carries no
geoTier; industry precedent at industry_sweep.py:323-336 passes location per-source but
stamps nothing).
**Amendment**: price the ladder in §2 (or start dmm at T2+T3 only); spec the merge-block
override + seed-row None semantics; note rule ⑤ cross-source merges require same-layer
l1.5 + same company_key (:1991-2000) — metro rows merge via ④ res7 (same source ≤7d,
:1967-1983) — verify with a 2-row unit test.

### F8 — P1 · §4a's coverage numerator is wrong twice: 3,964 is unique ROLES (company×title), not companies — and it's US-wide against a CA denominator
**Evidence**: DESIGN-S47.md:113-119 ("3,964 companies ≈ X% of CA licensed contractors")
vs live: `headlined_unique=3,964` is the `_rollup` output (industry_sweep.py:251-265,
keyed `(_company_norm, _title_norm)`); distinct companies among rolled head = **3,028**;
CA-loc'd head rows = 397 → distinct CA companies = **317** (computed from
`/home/z/org/repo/ingest/data/industry/home_services_us.json`; A2-8: another 24.8% of
head is state-unattributed). "3,964 ≈ X% of 118,773" would overstate the CA numerator
~12×. The ~7% S44-R2 join ceiling (DESIGN-S44.md:113-120) and the person-name ~60%
cap flag are correct and necessary but don't fix the numerator.
**Amendment**: state the denominator work as: CA-slice numerator (≈317 + the
unattributed-state caveat), per-trade × per-county denominators (A2 §2-B6a's form, e.g.
C-20 HVAC hire-capable LA vs our LA hvac-office rows), join ceiling quoted as a range
with the person-name class (86,348 person-shaped per the census).

### F9 — P1 · §4b's "existing machinery: the repo's company-site probes" — the census→website step does not exist
**Evidence**: DESIGN-S47.md:123-126 vs repo: `ats_resolve.py` resolves a company SITE →
ATS (ingest/jobsearch/ats_resolve.py:45-107, narrow subdomain/path patterns);
`build_ats_directory.py` seeds from slug datasets (Ashby/Greenhouse/Lever/Workday slug
strings, :4-11, :109-137) and probes slugs — it takes no company names;
`board_probe.py` takes `--spec`/`--url` (scripts/board_probe.py:72-81). There is NO
name+address→domain machinery anywhere in jsr (grep serper/brave/domain discovery:
0 hits); S44 L3 gates website discovery on owner-provided free-tier keys
(DESIGN-S44.md:160-172); B3's Phase-1 stack is sibling-side research, not pipeline code.
**What breaks**: the census→website→ATS→board_probe loop assumes a step that must be
built (or key-gated) — Phase 1's "proves the loop end-to-end" cannot run as written.
**Amendment**: name the gap: Phase 1's middle is (a) a Serper one-shot (S44 L3,
owner-gated) or (b) a manual/LLM-assisted domain curation of the ~200-company slice;
then ats_resolve → board_probe consume it. CSLB rows carry phone/address, not URLs.

### F10 — P2 · §4's census-slice trade codes are wrong: "C-10 plumbing" — C-10 is ELECTRICAL; plumbing is C-36
**Evidence**: DESIGN-S47.md:120-121 vs the census itself
(sib `facets/02_job_sourcing/data/local_entities/cslb/enumerated-pool-full-census.json`):
by_trade `["C-10","Electrical",28103,13935]`, `["C-36","Plumbing",17591,8584]`;
S44's R2 explicitly corrected this label class (DESIGN-S44.md:6-7). "C-61 limited" is
close but the census keys the class as `D-*` (20,185 clear / 13,332 hire-capable).
**Amendment**: cut the slice on C-20 HVAC + **C-36** Plumbing + D-* limited (or C-61/D
per the master's own codes); a slice built on "C-10 plumbing" enumerates electricians.

### F11 — P2 · The CSLB master is a cross-repo dependency — Phase 1 must vendor a slice
**Evidence**: the master exists only in the sibling canon repo (4 files, ~18 MB:
cslb-license-master-full.csv.gz 18,123,096 B + enumerated-pool-full-census.json +
browser/match scripts; verified live). jsr has zero CSLB data (git is the disk — a fresh
jsr clone cannot run §4). DESIGN-S47.md:111-113 states the canon path as if it were
usable by "this session" — fine for one session, not durable.
**Amendment**: commit the Phase-1 slice jsr-side (a small JSON/CSV under
`ingest/data/industry/` or `research_data/` — the ~200-company candidate list + the
trade×county counts), citing the canon census file + its `generated: 2026-10-22` stamp;
note the S44-R2 freshness rule (master ≤60 days old before it seeds anything,
DESIGN-S44.md:265-268).

### F12 — P2 · §0's "13 of 18 verticals yield ≤2 head rows" is not supported — A2's own table shows ≤5
**Evidence**: DESIGN-S47.md:28 vs A2's §4 table (findings-a2-industry.md:131-163): rows
≤2 head are pool 0 · appliance 0 · junk 1 · moving 2 · cleaning 2 = **5 of 18**; my live
recompute (all-token title+company match over the 6,416 head rows) finds moving 2 ·
appliance 0 · junk 1 = 3 queries ≤2, and "pool service coordinator" = 24 rows by loose
token match (A2's strict-phrase method says 0 — method-dependent either way, never 13).
The T0 conclusion (a null/near-null vertical class lives off-aggregator) survives;
the "13 of 18" figure does not.
**Amendment**: restate as "4-5 of the 18 extra verticals are at/near zero at head
(pool/appliance/junk/moving)" with the method note; the number feeds §1's tier model,
so it should be defensible on recompute.

### F13 — P2 · §2.4 (category FILTER for dmm) contradicts §6.7 (never filter, for industry) — and the stamp would be clobbered by the sector gate anyway
**Evidence**: DESIGN-S47.md:76-78 (dmm: `category=pr-advertising-marketing-jobs` — the
param IS a filter) vs DESIGN-S47.md:157-158 ("never filter — the 1.8× cut amputates
admin-classified office rows"). The same amputation applies to dmm clusters 8/9/10/12:
content-writer (creative-design), email/CRM (admin), martech/analyst (it/engineering)
rows sit outside pr-advertising-marketing-jobs. Stamp mechanics: `sector_verdict`
overwrites `r["sector_evidence"]` unconditionally (role_sweep.py:1893-1901) → a
fetcher-stamped `sectorEvidence=adzuna_category` dies at the gate unless it is a
separate field (e.g. `adzuna_category`) or a gate input.
**Amendment**: stamp-don't-filter for dmm too (B4 §3.4's own "stamp it on EVERY adzuna
row" clause, s46-b4:396-398); persist the category as its own row field and let the
(grader) consult it as evidence.

### F14 — P2 · §2.5's sector policy is under-specified and the wrong mechanism for an "any sector" family
**Evidence**: DESIGN-S47.md:79-87 says dmm should "accept MARKETING-STACK evidence" but
never states what happens to dmm rows WITHOUT marketing tokens (a bank's "digital
marketing manager"): if pending → the 78.7%-pending machine keeps minting rows the
refetch lane cannot service (A1 §3.4: ~4k new pending/week at core-20); if bucket →
"any sector" (rolefamilies.py:797-799) is violated. The owner's cut is tag-shaped;
A1-A3's fix direction was `sector_mode="tag"` (grade as metadata, never gate/pending).
Signature facts: `sector_verdict(title, company_str, jd_text, company_key)` has NO
family param (rolefamilies.py:578-583); one call-site (role_sweep.py:1893); the 47-row
DMM_CASES grammar pin block (test_s41_family.py:54-111) is unaffected by sector policy
(different machinery) — pm stays bit-identical per the design's own pin clause.
**Amendment**: spec dmm as tag-mode: sector evidence is stamped (ranked:
adzuna_category > marketing-stack tokens > agency-employer class), the pending/bucket
actions are disabled for the family, `sectorReason=no_sector_evidence` never mints
refetch targets; pm unchanged. The marketing-stack vocabulary becomes the TAG ranking,
not the gate.

### F15 — P2 · §3's craigslist field/URL/pacing claims vs the live markup (probed from THIS box as the design itself requires)
**Evidence**: live probe (1 request, browser UA, 2026-10-24):
`https://newyork.craigslist.org/search/jjj?query=hvac` → 301 → **canonical**
`https://www.craigslist.org/search/area/newyork?cat=jjj&query=hvac` (B1:53's form),
HTTP 200, 45 server-rendered `<li class="cl-static-search-result">` rows carrying
`title` attr + `.title` div + canonical `/view/d/...` link + price + neighborhood —
**and NO `datetime` attribute** (grep of the payload: 0 hits). So:
(a) DESIGN-S47.md:92-95's URL form works only via a redirect hop — use B1's canonical
`www.craigslist.org/search/area/{city}?cat=jjj` (halves requests, avoids per-subdomain
301 drift);
(b) "posted date from the `datetime` attr" (DESIGN-S47.md:94) is **false for the
current markup** — every craigslist row would be dateless → §8's dateless marker + the
industry engine's 2-generation seed bound (industry_sweep.py:298-306) apply; do NOT
plan a per-post detail fetch to get dates (that multiplies fetches ×rows);
(c) no company field exists in search rows — the "company-mention ledger" is a
title-text extraction job;
(d) RSS is measured-blocked (B1:57) — the design's HTML-only lane is right, and the
`.rss` alternate should stay out;
(e) pacing: design says 1 rps/city (DESIGN-S47.md:101); B1:164 recommends 1 fetch/3s —
pick one and price it (see §2 arithmetic);
(f) the ggg board doubles the fetch surface with zero measured yield (B1 probed jjj
only) — probe before doubling.
The ToS posture itself is consistent: S44 W4 ("derived counts + per-company leads …
NEVER republished post text", DESIGN-S44.md:232) + B1:59 ("personal-scale, no
republication, 30-day decision-cache; 3taps as the boundary marker") + this repo's
private-research status; the design's "metadata + counts, never republished text"
(DESIGN-S47.md:94-95) is the same line — defensible, keep title/URL/dateless marker
(not bodies). The box-side re-homing is honestly encoded (no GHA lane claimed, and no
lane exists — industry-sweep.yml has no craigslist entry; a box-written artifact flows
to org via the mirror's industry handler, build_public_mirror.sh:246-252 + forward
rsync).

### F16 — P2 · §5's "lane weekly thereafter" is not wired: jd-refetch.yml hardcodes `--transport direct`
**Evidence**: jd-refetch.yml:83,93 (both legs `--transport direct`); jd_refetch.py
gained the fc_relay choice (:345-352) but the lane has no transport input — post-§7 the
fc_relay classes (jooble-403, careerjet-hk, legacy q:) revert to local-only forever.
**Amendment**: add a dispatch input + weekly fc_relay slot (or an input-matrix like the
industry lane), keep the 6/day direct cap for the drain class; fc_relay legs must
respect the same retrigger predicate.

### F17 — P1 · §7.1's "DMM widened sweep … + ziprecruiter/glassdoor (firecrawl)" assumes wiring that does not exist in role_sweep
**Evidence**: role_sweep's family roster (role_sweep.py:1657-1684) has NO ziprecruiter/
glassdoor entries — they exist only in the INDUSTRY roster (industry_sweep.py:346-349);
and both fetchers are defined AFTER the `if __name__ == "__main__": sys.exit(main())`
guard (role_sweep.py:2406-2407, defs at :2445/:2600) — as a script, roster registration
would NameError before the defs execute. DESIGN-S47.md:136-137's "fetcher ladder
shipped" is true for the industry lane only.
**Amendment**: move both defs above the guard, register them in the family fetchers
list (attempt-and-record; dmm's F9 honest-0 doctrine), and only then claim them for
§7.1. Also re-check §7.1's credit line: dmm core-20 zip+gd ≈ 40 credits/week, monthly
≈ 200 (at 1 credit/query, role_sweep.py:2455, 2611).

### F18 — P3 · §0's smaller numbers drift or mix classes
**Evidence**: fleet credits 5,117 (DESIGN-S47.md:27) vs live 5,106 (probes burned 11);
"907 transport-stuck rows of 1,810 (jooble 274 / careerjet 148 / adzuna ~166 / li 118)"
(DESIGN-S47.md:22) — the parenthetical sums to 706, mixes pending-class fates, and
"adzuna ~166" matches no audit number (A1 §0: adzuna 912 todo + 428 cache-ok + 188
terminal; live pending adzuna = 1,528); "pm 16" is pre-drain (org state: direct
remaining 0). The verified truths: dmm direct-todo 907 ✓, pending 2,685 ✓
(jooble 291 / adzuna 1,528 / indeed 546 / li 118 / careerjet 148 / dice 35 / findwork
18 / wellfound 1 — recomputed live).
**Amendment**: one fate-map line per class, recomputed at design-freeze time.

### F19 — P3 · §6 fixes: one touches a pinned test, one re-keys a published metric
**Evidence**: §6.1 (count DISTINCT locations) — test_s42_industry.py:218-220 pins
`g["n_locations"] == 2` behavior; safest fix is add `n_rows` + keep/repurpose
`n_locations` as distinct-count with the pin updated. §6.2 (strip title suffixes)
re-keys `_rollup` (industry_sweep.py:251-265) → `headlined_unique` shifts from 3,964 —
label it a metric re-derivation in the report (A2-5 found both inflation and deflation).
§6.3/6.4/6.5/6.6/6.7 verified against A2-6/A2-10/A2-11/A2-9/A2-B7 respectively —
accurate folds, no other re-keying.

### F20 — P3 · §8's completeness gate has no implementable target until §6.4 lands; scope it against §3's no-post-body rule
**Evidence**: current industry kept rows carry no `query`, `geoTier`, `fetched_at`,
`companyKey` (live schema: title/company/loc/url/posted/desc/source/region/affirmTier/
level/staffingBrand/srcMode/seed/seedGen/titleMatchedQuery — industry_sweep.py:457-469);
dmm ui rows carry no `query`, `geoTier`, `salary`, `postedOnSource`, `fetched_at`
(role_sweep.py:2313-2331; the query lives only in the inventory CSV). §7.5's
"field-completeness check (§8) before close" would fail every current artifact; and §8's
"any row that loses a field the source carried = a defect" read literally would demand
craigslist post bodies — contradicting §3.
**Amendment**: sequence §6.4 (+A1's §4 salary/geoTier/query fields) before §7.5, and
scope §8's "source-carried" to "source-carried AND doctrine-allowed (no post bodies,
no republished text)".

### F21 — P3 · §1 tier-model framing: mostly verified; two honesty notes
**Evidence**: T2 numbers all verified against canon/B3 (CSLB 233,427/118,773 ✓ census
json; DCA 3.8M ✓ B3 §0.1; DRE 427,313 ✓ §0.2; LA FBN 277,468 ✓ §0.3; LA Socrata
632,799 ✓ §0.4). "Our 283 watched boards" ✓ (org board_watch config watches = 283,
live count). "Tech/bank-shaped" ✓ (config.json watch labels are tech/bank corps). Two
notes: (a) B4 §1.1/§3.0's doctrine is that aggregator rows ARE the corpus for role
families (not merely delayed fishing) — §1's "partial and delayed" is fine as a
coverage claim, but the census→ATS loop's yield expectation for home-services SMBs is
unmeasured (most of 118k hire-capable licensees will have no discoverable ATS board;
staffing mediators dominate the visible T1 office-side — A2 §3); Phase 1's 200-company
cap is the right instrument, state the expectation honestly. (b) craigslist
"enumerable, no captcha" was HK-egress (B1:12); THIS box passes the egress check
(live probe 200/45 rows) — the design's own §3 "egress check first" is now green.

---

## §2 Budget arithmetic re-check (adzuna/day · firecrawl credits/run · wall-clock/chunks)

**Adzuna (one shared 250/day free key across pm+dmm+industry lanes):**
- pm lite daily (Sun-Tue/Thu-Sat 12:00Z, role-sweep-pm.yml:36): 7 queries ≈ 21-30 req.
- pm Wed full (:37): 14 queries ≈ 42-56 req. pm monthly (:38) same day as dmm monthly.
- dmm Wed today: 10 q ≈ 30 req; post-§2 core-20: ≈ 60-80 req. Wednesday total post-§2
  ≈ 100-140 — fits.
- dmm monthly post-widening: 100 q × 3-10 pg ≈ **300-500 req in one run > 250/day** —
  B4 §3.9's own answer ("~350 over 2 days", s46-b4:539) is not implemented by the
  single shipped cron (F6). When the 1st is a Wednesday, pm-full stacks on top.
- industry Fri (us 45 q ≈ 191 req measured: 9,526 raw/50; ba 27 q ≈ 25): **~215-240
  req — already near-cap; the B4 §3.9 table has NO industry row** (its "~450/wk ≈
  90/day" also mislabels 450/7≈64/day).
- §2.3's dmm geo ladder at T1a(4)+T2+T3: 120 scopes ≈ 360-600 req — alone over cap (F7).
**Firecrawl (fleet live = 4 keys, 5,106 credits):**
- §7.4 fc_relay backlog: **~2,812 credits (55%)**, not 923/18% (F5). Failures also burn
  ~1 credit/row on firecrawl v2 — budget the full todo, not the expected successes.
- industry zip+gd per us+ba run-pair: zip 72 ✓ (1 cr/query); gd **1** as shipped (F3
  bug), 72 intended. gj ≈ 45 (preflight ≥200 fleet-wide, role_sweep.py:666-692),
  builtin ≈ 12, usajobs relay ≤ 12 → ≈ 130-145/run-pair ≈ 2.8%/wk — sustainable.
- dmm zip+gd (once rostered): +40 weekly, +200 monthly (F17).
**Wall-clock/chunks:**
- craigslist: 30 metros × 2 boards × 10 q = 600 fetches → 10 min @1 rps (2 chunks ≤9min)
  or 30 min @B1's 1/3s (4 chunks); at 20 q: 1,200 → 20 min (3 chunks) / 60 min (7
  chunks). The design states none of this (F15).
- jd-refetch fc_relay: ~5-9 s/row → ~65 rows per ≤9-min chunk → 2,812 rows ≈ **43
  chunks ≈ 6-7 h foreground**; "150/leg" exceeds the 9-min rule 2× (F5).
- monthly --full runtime floor: adzuna 100 q×10pg ≈ 100 min + jooble 100×5 ≈ 25 min +
  careerjet 100×5×1.2s ≈ 10 min + indeed jobspy 100 q ≈ 45-100 min + li worst 5.5 h —
  the 60-min timeout is dead on arrival (F6).

## §3 Trace table (the three §5 traces)

| # | Trace | Steps (file:line) | Verdict |
|---|---|---|---|
| 1 | **jooble 403 row → fc_relay leg** | SELECT_RULES `jooble=(None,"direct")` jd_refetch.py:133 → fc_relay `_ok={direct,hk_only}` :210-211 → rule transport `direct` ∈ _ok → selected :222 → bar = THICK_DESC_FLOOR (min_len None) :230-232 → board-employer guard :224-226 → cache entry `status=http-error:403, transport=direct` → `_resolved` :376-387: `http-error:4` → `same_transport = (direct==fc_relay)=False` → **NOT resolved → re-attempted via `_fetch_one_fc`** :402-403 | ✅ **WORKS as the design claims** — the terminal-override semantics are correctly shipped (replayed live: dmm fc_relay todo includes jooble 284) |
| 2 | **glassdoor row → direct leg, then fc_relay leg** | rule `(None,"fc_relay")` jd_refetch.py:140. Direct leg: `_ok={direct}` :211 → `fc_relay ∉ _ok` → skipped (correct — direct can't pass CF). **fc_relay leg: `_ok={direct,hk_only}` → `fc_relay ∉ _ok` → ALSO SKIPPED** :222-223 | ❌ **BUG (F2)** — glassdoor is unreachable under every transport; §5's "jd-refetchable via fc_relay" is false as shipped. Fix: add `"fc_relay"` to the fc_relay leg's `_ok` |
| 3 | **careerjet row → the right relay form + the terminal override** | rule `(None,"hk_only")` :139 → direct leg skips (correct) → fc_relay leg: `hk_only ∈ {direct,hk_only}` → selected :222 → bar 1000 → cache legacy entries (pre-S47, no `transport` field) default `"direct"` ≠ `fc_relay` :381 → 4xx not resolved → re-attempted ✓ (replayed live: careerjet 146 in dmm fc_relay todo). **Form**: careerjet detail pages are `jobviewtrack` HTML redirects — the right transport is `_fetch_one_fc` (markdown scrape, :263-289), NOT the `_fc_relay_json` API-relay shape (role_sweep.py:990-1010 — that exists for usajobs' JSON API only) | ✅ selection/override correct; ⚠️ whether firecrawl passes careerjet's wall is UNPROBED — run the 5-row probe before the 146-row class (the design says "probe", §5 row 4 — make it a gating step of §7.4) |

## §4 Top-5 amendments (impact × likelihood)

1. **Re-land the dmm bundle restore for real, or restate §0** (F1, P0): both repos ship
   the 3,416-row clobbered artifact; the 4,409 claim matches no tree/commit; union the
   91c80c2 lane rows in, stamp `run_origin`, add the bundle-vs-ledger drift cross-check.
   Everything downstream (§7.5 verification, seed-union coverage) leans on this row.
2. **Fix the glassdoor pair before §7.2 runs** (F3 P0, F2 P1): the fetcher measures 1
   query/run as `ok:firecrawl`, and refetch rows are never selectable — two
   silent-wrong-result bugs shipped today, both one-line-class fixes + a replay test.
3. **Re-scope the fc_relay backlog to ~2,812 rows / ~43 chunks / 55% of fleet**
   (F5, F16): probe 10 rows first (careerjet + jooble), plan the leg cadence, wire a
   lane transport input before claiming "lane weekly thereafter".
4. **Add the grammar pass + pre-widening hygiene, and defuse the Nov-1 cron**
   (F4/F4b/F6/F7): 25/100 titles route `other`; wwr alias, findwork loop, gj-only
   family fix; split the monthly rotation + raise timeout + cap the li ladder — the
   shipped monthly cron is currently a blind schedule of an unverified run.
5. **Fix the census bridge's numbers and name its missing middle** (F8/F9/F10/F11):
   CA-slice numerator (~317 companies + caveat) against per-trade×county denominators;
   C-36 (not C-10) for plumbing; the website-discovery step is a NEW build (keys or
   manual curation), not "existing machinery"; vendor the CSLB slice jsr-side.

---

*— S47-R1 adversarial reviewer. All numbers recomputed live from the org artifacts,
org git history, live engine runs, one craigslist probe, and a read-only fleet-credit
check. Engine code untouched; nothing committed/pushed but this file.*
