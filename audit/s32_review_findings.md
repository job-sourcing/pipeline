# s32-r — Design Review: the `ats:licompany` adapter (S32 Layer 0) + strategy

> Task ID: s32-r (design-review sub-agent, READ-ONLY; this file + the
> worklog entry are the only writes). Date: 2026-10-12.
> Reviewed BEFORE implementation, per SKILL A6 (Opus peer-review round).
> Inputs read: `audit/s32_strategy.md` (the artifact), `audit/s32_li/`
> (probe scripts + JSON evidence), `audit/s32_sibling_tech_survey.md`,
> `.agents/SKILL.md` Part A + always-current rules, `.agents/kb/`
> distillations-s29/s31, `ingest/jobsearch/sources/linkedin_guest.py`,
> `ingest/jobsearch/sources/site_boards.py` (dispatcher, SSRPageAdapter,
> TrinethireAdapter, CWSJobsAdapter, `_fetch_text_laddered`, grammar
> regexes, registries), `ingest/jobsearch/corroborate.py`
> (`_paginate_query`), `scripts/gha_board_watch.py` (the watch driver),
> `.github/workflows/{board-watch,cf-board-watch,url-egress-probe}.yml`,
> `ingest/data/board_watch/config.json` (153 watches + state files).
>
> **VERDICT: NO-GO as specified — 4 P0s must be fixed first.** The core
> architecture (one class + per-company contract dicts, f_C feed walks,
> detail reuse, S9 stop-condition doctrine) is sound and repo-native;
> the measured evidence base is unusually good. But the wire list
> collides with the existing roster, one failure mode silently turns
> the company feed into the GLOBAL US feed, the stop-condition
> discrimination is specified at doctrine level but not at signature
> level, and the "re-resolve URN if feed empty" rule as written fires
> on walls. All four are cheap to fix at design level.

---

## P0 — must-fix before implementation

**P0-1. The wire list collides with the live roster (3 companies) and
would hard-fail config load.** EcoFlow, MINISO (US) and CelerData/
StarRocks are in the strategy's live-cohort list (`s32_strategy.md:36-37`,
:42 — "PhoenixAI/StarRocks 7", "MINISO USA*", and Ecoflow's 3 rows in
probe9) but are ALREADY wired, live watches: `ecoflowus_us_fulltime`
(`ats:feishuhire:ecoflow`, 31 state rows), `minisous_us_fulltime`
(`ats:icims:careers-miniso-us.icims.com`, 665 state rows),
`celerdata_us_fulltime` (`ats:rippling:celerdataopenroles`, 13 state
rows; its `li_variants` already claim "StarRocks" and "PhoenixAI") —
config.json + `ingest/data/board_watch/*.state.jsonl` verified. If the
new `licompany` watch entries declare `li_variants` (the design point
2), `_validate_variant_uniqueness` (`gha_board_watch.py:1009-1033`)
raises SystemExit AT CONFIG LOAD — killing the whole 153-watch daily
chain (the #98 failure mode amplified to every board). If they don't
declare variants, you get silent double-coverage of three companies.
Fix: reconcile the wire list against the roster (~18 wires, not ~21),
and decide the same-company multi-board policy (this is exactly the
parked Pharmaron-tribepad question, HANDOFF.md:108-109) BEFORE wiring.

**P0-2. A dropped/None `f_C` silently converts the company feed into
the global US feed — measured, not hypothetical.** probe6's URN
discovery via `facetCurrentCompany` returned `None` for VeSync
(`probe6_vesync_chain.json`: urn=None), the param then vanished from
the request, and the "VeSync feed" returned **100 rows of Chipotle /
Home Depot / McDonald's** (the unfiltered US search). The strategy
itself notes detail-URN discovery is unreliable
(`s32_strategy.md:19`) but does not state the consequence: one bad URN
resolution ⇒ garbage rows ingested under the company's name. The
adapter MUST (a) hard-assert the URN is a non-empty numeric string on
every request, (b) never use `facetCurrentCompany` as a fallback, and
(c) validate company-scoping of every response: if a page carries >0
cards but ZERO cards whose company string ∈ li_variants, that is a
hard fail (raise), never a silent 0-rows — that signature is "the URN
now points at the wrong/renamed entity".

**P0-3. Stop-condition discrimination must be signature-based, and the
adapter must model INCOMPLETENESS (blocked ≠ 0 rows).** The S9/A8
doctrine is stated in the strategy (`s32_strategy.md:95`,
"empty-200=blocked_empty retry doctrine") but the probe code that
generated the evidence conflates the classes: `probe7_feed.py:20-21`
and `probe9_cohort.py:35-36` stop on `if not cs: break` — ANY 0-card
page, whether stub, empty-200, or wall, looks identical. The
implementation must inherit `corroborate._paginate_query` verbatim
(`corroborate.py:476-502`): 0-card page + non-empty + tiny (<100B) +
no `base-search-card` chrome = STUB = genuine end; 0-card + any other
shape (empty body, full page) = blocked_empty = retryable, NEVER
terminal; short page (<10 cards) with cards = genuine tail; 302 =
authwall; 429/403 = rate-limit/block → fail loudly. This matters
double here because the existing adapters hardcode
`meta["complete"] = True` (site_boards.py:11781 CWS, :10448 Trinethire)
— copying that pattern would make a wall day report a complete 0-row
list. The watch layer's guards only catch part of it: EMPTY-LIST
ANOMALY fires at prior ≥ 10 postings (`gha_board_watch.py:1171-1177`)
— 16 of ~18 cohort boards have < 10 rows (probe9: most are 1-9). For
those boards the adapter's `complete` flag is the ONLY thing standing
between a soft wall and a silent mass-gone event. Blocked ⇒ raise (or
`complete=False`, which the driver handles correctly: no gone-marks,
prior rows retained, `gha_board_watch.py:1543-1545`).

**P0-4. "Re-resolve the URN if feed empty" (s32_strategy.md:94) fires
on walls as written.** A blocked_empty day looks exactly like an empty
feed to that rule; you would burn typeahead requests on every block
and potentially swap URNs on a wall day. Gate re-resolution strictly:
fire ONLY when the feed is *genuinely* empty by stub signature
(P0-3's discriminator) for N consecutive days AND typeahead
(`jobs-guest/api/typeaheadHits?query=X&type=company`) returns an
exact-normalized displayName match with a DIFFERENT id. If typeahead
itself is blocked/ambiguous (429/302/empty-JSON/no exact hit), the
adapter RAISES — the watch leg fails loudly — it never silently
reports 0 rows and never guesses a URN (probe9's substring-containment
entity pick, `probe9_cohort.py:55-56`, is exactly what must NOT run at
runtime: it is what pulled Fireworks AI into "Firework" and Wyzer into
"Wyze"). Note also: no stale-URN response shape was ever measured —
all probe URNs were freshly resolved — so the staleness story is
currently speculation; design it as an alert-first mechanism with a
strictly-gated auto-swap.

## P1 — should-fix

**P1-1. Skip the LinkedIn corroboration lane for licompany boards.**
`corroborate_new` runs for EVERY watch unconditionally when new
postings exist (`gha_board_watch.py:1381-1383`; empty-new-rows early
exit at :411-412). For a licompany board that means a LinkedIn keyword
index (up to `LI_INDEX_PAGES`=10 pages, `:107`) + title-search
fallbacks to corroborate LinkedIn rows against LinkedIn. It is
self-corroboration: pure request waste (doubles per-board LinkedIn
traffic on new-posting days) — the signals it fetches (applicants,
req-id) are already produced by the adapter's own `fetch_detail`
reuse. Needs a watch-config opt-out (e.g. `skip_li_corroboration`) or
a board-kind check in the driver.

**P1-2. Correct the request-budget math and plan day-one provisioning.**
"~4 requests/board/day ≈ 80 req/day" (`s32_strategy.md:97-98`) is
steady-state only. Day one: every current row is a candidate (no
state), enrichment backlog drains at DETAILS_MAX=40/leg × up to 6
legs/day (`gha_board_watch.py:104-106`) — ~198 detail fetches + 20
f_C walks ≈ 260 requests, plus P1-1's corroboration if not skipped.
Decide: either seed each board's state from the probe9 lists
(`--label X --seed-from`, the B3 path, `gha_board_watch.py:1593-1613`)
or accept ~1 day of bounded backlog drain (the MINISO 665-row
precedent used the drain, HANDOFF.md:79-82). Also note the budget
framing itself is per-RUN-IP, not per-day (see Q6).

**P1-3. Don't set `geo_scope` on licompany watches; don't register the
kind in `_ADAPTER_GEO_SCOPE`.** The feed is already server-scoped by
`location=United States` (a country facet, not a text token — probe7
VeSync/Temu/Otter rows all carry US city or "United States" locs), so
`geo_scope="non_cn"` is a dead flag on this kind — the exact S31 bug
class the worklog records cleaning up ("US-only boards dropped inert
geo flags", worklog s31-main:3495-3496; the honesty convention at
`site_boards.py:175-181` — a kind not in `_ADAPTER_GEO_SCOPE` ignores
the flag). Same for `include_remote` / `_ADAPTER_ACCEPTS_REMOTE`
(`site_boards.py:166-173`): the feed has no remote filter; leave it
out unless the adapter implements a real remote signal (it can —
`fetch_detail` gives work_mode).

**P1-4. Grammar: `ats:licompany:{name}` requires a `_SPEC_RE` edit;
prefer `custom:licompany:{key}`.** The ats: grammar's kind list is
hard-coded (`site_boards.py:64-71`) — adding `licompany` means editing
the regex (forgetting = the spec falls through to workday parsing and
fails loudly, but only after confusion). The `custom:` grammar already
takes an optional `:key` suffix (`_CUSTOM_RE`, site_boards.py:77-78,
the S31 ssrpage precedent) — zero grammar edit, and semantically more
honest (LinkedIn is an aggregator, not an ATS; `custom:` is the
own-platform/odd-surface namespace — custom:bytedance, custom:dify).

**P1-5. Put the 20 boards in their OWN daily workflow (staggered),
not the 06:45Z main watch.** Any LinkedIn 429/wall day ⇒
WATCH_RESULT=failed ⇒ the chained csv-export step is skipped
(`board-watch.yml:185` chains only on 'complete') ⇒ bundle staleness
for ALL boards — the #98 lesson ("a failed board blocks the chained
export", SKILL always-current rules:349-351). A LinkedIn-surface lane
is the one class of board whose failure is *correlated across all its
boards* (same external rate limit). A dedicated `li-board-watch.yml`
(own concurrency group, e.g. 07:45Z, the cf-board-watch.yml pattern
with its own state checkpoint) isolates the blast radius AND gives
LinkedIn traffic its own runner IP (see Q6). The race-proof checkpoint
recipe (board-watch.yml:107-149) already handles the staggered push.

**P1-6. The dormant-liveness lane (design point 7) should be a
tag-filtered watch lane, not new machinery.** See Q7 for the full
argument: `WATCH_ONLY_TAGS=li_dormant` weekly workflow, entries are
real watch entries (labels chosen once so promotion = tag removal,
state continuity preserved), 1 f_C request/board/week, flip detection
= the existing diff/digest machinery. A separate script would
duplicate state/alert/fail-loudly machinery for zero benefit.

## P2 — nice-to-have

**P2-1. The "~198 US rows" figure is inflated by ~57 homonym rows the
strategy itself excludes elsewhere.** probe9 raw totals include
Fireworks AI 50 (the Firework homonym), Wyzer 6 (the Wyze homonym),
Onyx-RIP→LeSportsac 1 — true measured total ≈ 141. Also Century Games
is listed among the live singles (`s32_strategy.md:37`) with an
unexplained asterisk but has **0 rows in probe9** (its entity was
never in the typeahead top-5) — apply the live-probe-before-wire rule
to it before including it.

**P2-2. Four dormant companies have NO measured entity URN** (Tims
China, Retell AI, FinalRound AI, MINISO Group — empty entity lists in
probe9). The dormant lane needs their URNs resolved once (or an
honest "no-entity-found" park verdict) before the weekly probe can
run; and 34/47 dormant companies have >1 candidate entity, so the
dormant list needs explicit URN pins (the probe9 substring picks are
not trustworthy for Sider-class names).

**P2-3. Document the 30-day recall bound.** `f_TPR=r2592000` hides
postings older than 30d even if still open (probe7 VeSync dates
09-22→10-11, all inside the window). Fine for a diff-watch (new
postings are always fresh) but the initial seed misses aged-still-open
postings, and the design should say so (it matches the corroborate
index window doctrine, so it is consistent — just document it).

**P2-4. Remote-evidence seam.** The exporter's non_cn/US gates read
`remoteType`/`telecommuting` from feed recs (the S27-REV2 P0 lesson —
enrich seams drop row fields unless pinned E2E). The adapter's detail
payload should populate work_mode→remote evidence in the row/detail
shape (as Trinethire does, site_boards.py:10446) so the gates have
something real to read.

**P2-5. Closed postings.** `linkedin_guest.fetch()` skips closed rows
(:266-268); `fetch_detail` reports a `closed` flag (:175). Decide the
adapter's policy explicitly (feed rows drop naturally when LinkedIn
delists; detail-level closed can mark error-status records). The
existing adapters don't model closed — do the simplest honest thing
and document it.

**P2-6. Pin per-company wire evidence in the S31 style** — one
`re_*.md`-shaped doc per wired company (URN(s), entity picks,
li_variants with the exact card strings observed, title-evidence
verdict). The ssrpage wave's discipline ("every regex live-pinned in
the re_*.md evidence docs", site_boards.py:9790-9792) is what made 31
boards auditable; this wave has the probe evidence already, it just
lives in scattered probe JSONs.

**P2-7. Use `_fetch_text_resilient` (requests→curl_cffi chrome131)
for the feed/detail fetches**, not plain `fetch_text` — the S23
pattern (site_boards.py:100-128) exists precisely for
TLS-fingerprint-sensitive hosts, and all S32 evidence was gathered
with curl_cffi chrome131.

---

## Q1 — Correctness risks (f_C semantics, aggregation, the S9 doctrine)

**f_C feed semantics — the four shapes and what to do on each:**

| Response shape | Meaning | Adapter action |
|---|---|---|
| 200, >0 cards | data | accumulate; advance `start` by cards RECEIVED (B2 fix, `linkedin_guest.py:252-254`); pause 1s (`_PAGE_PAUSE_S`) |
| 200, 0 cards, non-empty tiny body (<100B, no `base-search-card`) | **stub = genuine end-of-serving** | stop, `complete=True` (this is also what a 0-posting company's page 0 serves — see below) |
| 200, 0 cards, any other body (empty / full page) | **blocked_empty** (soft wall, ambiguous) | retryable, NEVER terminal (SKILL A8:273-284) → `complete=False` or raise |
| 302 → authwall full page / 429 / 403 | the wall / rate limit | fail loudly (raise; the driver's failure classes take over, `gha_board_watch.py:1108-1162`) |
| 200, >0 cards but 0 match li_variants | wrong/renamed entity (URN drift) | hard fail (raise) — P0-2 |

The empty-200/blocked_empty doctrine from S9 (SKILL A8) applies here
**in full and mostly verbatim**: the f_C feed IS the same endpoint
(`jobs-guest/jobs/api/seeMoreJobPostings/search`, `linkedin_guest.py:21`)
the keyword surface uses, so the shape doctrine transfers. What's
new vs the keyword surface: (a) the 0-posting company — the stub
appears at page 0 (probe11's URN set includes Renogy 2039334, a
0-row company; 42/80 responses were stubs, all HTTP 200) — so a stub
at offset 0 is a legitimate "dormant, 0 rows" verdict, and the
adapter must NOT treat page-0-stub as blocked; (b) the f_C-presence
hazard (P0-2) which has no keyword-surface analogue; (c) the short
page (<10 with cards) as tail, same as keyword.

**Entity aggregation correctness:** walk each `entity_id` separately
with per-entity stop conditions; dedup by job id across entities
(probe9's model, `probe9_cohort.py:64-67` — measured: no
cross-entity id dups in the cohort since dormant entities serve
stubs). Cross-entity `job_key` overlap (same role posted by VeSync
and VeSync-EU) is unmeasured — the id-level dedup plus the
ingest-level job_key dedup (`linkedin_guest.py:91-107`) cover it;
document as known-unknown. Aggregation must also keep per-entity row
counts in meta (so a wire's "complete" verdict can't be satisfied by
one entity's success masking another entity's block — a blocked
entity ⇒ the aggregate is incomplete).

**Other correctness notes:** `location=United States` is a real
country facet here (probe evidence: VeSync 28/28 Tustin+Anaheim CA;
Temu locs "United States") — meta should be `country_client: False`
(server-filtered, like the nvidia facet board). Rows carry card
`datetime` → `_posted_label(iso)` for postedOn (the repo's standard,
site_boards.py:320-337). The detail reuse (`linkedin_guest.fetch_detail`,
:164-180) gives description/work_mode/closed/applicants/req-id — wrap
in the jobPostingInfo shape like CWS/Trinethire do.

## Q2 — URN staleness, re-resolution, typeahead-blocked

URNs are stable-ish (LinkedIn company ids are persistent), but the
staleness failure mode is **unmeasured** — no probe ever observed a
stale URN. Design accordingly:

- **Trigger:** re-resolve only when the feed is genuinely empty BY
  STUB SIGNATURE (P0-3) for N consecutive days (suggest N ≥ 3 — one
  stub day is normal churn) AND the company's postings were nonzero
  before (a dormant company going quiet is not staleness). Never on
  blocked_empty — a wall day would trigger re-resolution storms and
  possibly URN swaps.
- **Acceptance:** the typeahead pick must be an EXACT
  normalized-displayName match (lower/strip). Multiple plausible
  candidates or a rename (same id, different displayName) → alert +
  human/agent adjudication, no auto-swap. Ambiguity is exactly the
  Firework/Fireworks-AI shape (probe9: "Firework" substring-matched
  into Fireworks AI's 50 rows).
- **If typeahead is blocked (429/302) or returns empty/non-JSON:**
  RAISE. The watch leg fails, alerts.log + job summary record it
  (`_fail_summary`, gha_board_watch.py:1095-1106), tomorrow retries.
  A typeahead empty-200 is itself ambiguous (could be a wall) — it
  must never be interpreted as "company gone" ⇒ 0 rows ⇒ complete.
- **Fail-loudly layering for "never silently 0 rows":** (1) adapter:
  f_C-presence assertion + signature discrimination + variant-match
  assertion (P0-2/P0-3); (2) `meta.complete=False` on ambiguity —
  the driver then keeps prior rows, marks no gones
  (gha_board_watch.py:1543-1545); (3) page-0 failure ⇒ "LIST FAILED —
  nothing to diff; state untouched" (:1165-1168); (4) EMPTY-LIST
  ANOMALY for ≥10-prior boards (:1171-1177) — covers VeSync/Temu/
  Otter only; (5) workflow red on WATCH_RESULT=failed
  (board-watch.yml:151-155). The known hole is boards with <10 prior
  rows — which is most of this cohort — hence the adapter-level
  honesty is P0, not P1.

## Q3 — Contract placement: code dict vs watch-config JSON

The ssrpage precedent (grammar `custom:ssrpage:{key}` → dict lookup,
`SSR_CONTRACTS` at site_boards.py:10100, class at :9787) is the right
*pattern* — one class, many data contracts, unknown-key = loud
ValueError (:9823-9826). For this wave I recommend a **code-side
`LICOMPANY_CONTRACTS` dict** (same file, same discipline), with these
deviations from a naive copy:

- **Why not watch-config JSON:** the adapter constructor receives only
  `(org, cfg)` (`site_boards.py:274`) — the dispatcher never passes
  watch-config fields to adapters. Moving contracts into config.json
  would require threading a new seam through
  `list_board`/`detail_payload` — a bigger contract change than the
  wave needs. (The watch config DOES already carry `li_variants` —
  but those feed the corroboration lane, `gha_board_watch.py:1084-1090`,
  which this wave should NOT use: P1-1. Keeping LinkedIn variants in
  the watch config would double-declare them and collide with the
  variant guard for the 3 overlapping companies — P0-1.)
- **Collision risk:** watch labels are `{name}_us_fulltime`;
  contract keys would be `{name}` — different namespaces, no direct
  collision. The REAL namespace collision is the variant guard
  (company + li_variants claims, `gha_board_watch.py:1009-1033`):
  if contracts live in code, the guard doesn't see them. Fix: extend
  `_validate_variant_uniqueness` to also claim the LICOMPANY_CONTRACTS
  display_names + li_variants (a 3-line loop) — then EcoFlow-class
  collisions fail at config load in BOTH directions, loudly.
- **Keys:** keep contract keys short slugs ("temu", "otterai" — note
  `_CUSTOM_RE` allows dots so "otter.ai" is legal, but slugs are
  safer for file-name-derived things); the `company` field in the
  watch entry carries the display name.
- **Fields:** {display_name (typeahead query), urn (pre-resolved,
  evidence-pinned), entity_ids (optional, explicit list — never
  re-derived at runtime), li_variants (exact card strings, probed
  live per entity — probe7/9 JSONs have them), location,
  excluded_entities? (optional documentation of rejected homonyms)}.
  **Drop `geo_scope` from the contract** — it's a dead flag on a
  US-facet feed (P1-3); the S31 lesson was precisely that dead flags
  accumulate on non-accepting kinds.

## Q4 — The 26-byte stub: does stub == end on f_C feeds?

**Yes, with one caveat about what was actually measured.** Evidence:
probe11 (80 requests, 8 rotating URNs, offsets 0→90) — 80×200, 42
responses < 1KB, min ≈ 26B (the strategy's table,
`s32_strategy.md:21`). The URN set deliberately includes 0-posting
companies (Renogy 2039334) and small boards (HeyGen 9 = 1 page), so
the 42 stubs include both past-end offsets AND page-0-of-dormant —
consistent with stub == end-of-serving == also "genuine zero".
Caveat: probe11 recorded **sizes only**, not body content; the 26B
value and the `<!DOCTYPE html>\n\n<!---->` shape come from the
keyword surface (corroborate.py:479-487, live-probed 2026-09-17 H3v).
Same endpoint ⇒ doctrine transfers, but the implementation should
use the full signature check (non-empty, <100B, no
`base-search-card`) rather than `len == 26`, and log the first
observed stub body per feed as evidence (the S10/A8 rule: enumerate
actual response shapes before trusting the discrimination).

**Stop-condition ordering (per entity):**
1. **HTTP status first** — non-200 never parsed: 429/403 = blocked
   (fail loudly); 302 = authwall (fail loudly); 5xx = transport
   error (the driver's failure classes handle: `_net_transient` /
   `_egress_blocked` only for network-class exceptions —
   gha_board_watch.py:1036-1070; HTTP verdicts always fail loudly).
2. **200 + >0 cards** — accumulate, advance by received, 1s pause;
   page cap 10/entity (`_MAX_PAGES`, linkedin_guest.py:29 — biggest
   measured board is 28 rows = 3 pages, so 10 is generous).
3. **200 + 0 cards + stub signature** — END, `complete=True`.
4. **200 + 0 cards + anything else** — blocked_empty: retryable,
   never terminal (`complete=False`/raise). Note the ordering rule:
   check the stub signature BEFORE concluding blocked, and never let
   a size-only or parse-only check decide (the probes' own `if not
   cs: break` is the anti-pattern).
5. **Short page (<10 cards, >0)** — genuine tail, END,
   `complete=True` (corroborate.py:511-516).

## Q5 — Homonym defense: is exact-string matching sufficient?

**Exact card-string matching is necessary AND load-bearing here —
but it is not sufficient alone, and it must never drop silently.**
Measured threat model from probe9:
- Entity-level traps (f_C picks the wrong company): Firework↔Fireworks
  AI (50 vs 2 rows — the strategy's exclusion list covers it);
  Wyze↔Wyzer (6 foreign rows); MINISO↔8 regional entities; the
  typeahead top-5 truncation artifact (MINISO USA and Century Games
  were FALSE zeros in probe9 because their entity wasn't in the top-5).
- Card-level trap (the decisive one): the **Onyx RIP entity's f_C
  feed served a card whose company string is "LeSportsac"**
  (probe9_cohort_results.json, Onyx: entity "Onyx RIP" 1 row,
  card-company "LeSportsac", "Designer - Bags", New York). So f_C
  feeds do NOT guarantee card-company == entity displayName —
  li_variants filtering is not redundant belt-and-braces; a keep-all
  policy on a mis-picked entity ingests foreign rows.
- Per-feed uniformity where the entity is right: VeSync 28/28
  "VeSync", Temu 28/28 "Temu", HeyGen 9/9 "HeyGen" (probe7) — so the
  exact-string filter costs nothing when the pick is correct.

**Minimal honest guard (in order of cost):**
1. Pre-pinned entity_ids + explicit exclusion list (in the design
   already) — with the wire-time evidence doc (P2-6).
2. Exact li_variants KEEP-filter at row level, with a **drop
   counter**: every off-variant drop logged; >0 drops on a wired
   entity = anomaly line in the watch log; a page with cards but 0
   variant matches = hard fail (P0-2). Never silently drop.
3. **ONE wire-time title-evidence verification per company** (the S29
   protocol, kb/distillations-s29.md:20-27 + §31.5:66-73): a human/
   agent confirms the top titles match the company's actual business
   (2 of 5 round-2 "live boards" in S29 were homonyms that title
   evidence killed). This is the guard that catches a Wire-time
   entity mis-pick BEFORE any row ships. Budget: 1 look/company.
4. NO runtime title classifier — overkill for an entity-scoped feed
   with exact strings + drop counters + wire-time verification. The
   S29 title-evidence protocol is a *wire-time* protocol, not a
   runtime one; porting it wholesale into the adapter would be
   over-engineering (and its per-req searches would blow the request
   budget).

## Q6 — Daily cadence + politeness on ONE GHA runner IP

**The strategy's arithmetic is roughly right but its framing is
wrong in a way that changes the risk model.** "80 req/day ≈ 5-8% of
one IP's soft-block budget (~1-2k/IP/24h)" assumes a persistent IP
with a daily accumulating budget. Azure-hosted GHA runners get an
**ephemeral pool IP per run**: (a) your yesterday traffic does NOT
count against today's IP — the number that matters is the **per-run
burst**, not a daily accumulation; (b) the pool is shared with every
other GitHub tenant, and **yes, other users' LinkedIn traffic can
pre-burn the IP you land on** — that risk is real, unmeasurable, and
not mitigable by your own volume. Practical consequences:

- **Steady state is safe**: ~80-150 LinkedIn requests per run (list
  walks + a few details), serialized, 1s page pauses. Even the
  day-one backlog (~260, P1-2) is comfortably under the ceiling, and
  the backlog-drain retriggers are separate runs = separate IPs.
- **The real risks are shape, not volume**: (1) unlucky pre-burned IP
  — mitigation is fail-loudly-and-stop, which the stack already does
  (blocked_empty never terminal; 429 → watch failed → **no same-day
  retrigger** — the driver retriggers only on 'backlog',
  gha_board_watch.py:1583-1586, and the workflow re-dispatches only
  on backlog, board-watch.yml:157-174; a failed run waits for
  tomorrow's fresh IP); (2) the SAME run's corroborate lanes for the
  other 133 boards add LinkedIn traffic at 06:45Z on the same IP —
  P1-1 (skip self-corroboration) and P1-5 (dedicated staggered
  workflow = separate runner = separate IP) both shrink this.
- **Politeness posture to keep**: serial boards (the driver's for-loop,
  gha_board_watch.py:1669-1674), `_PAGE_PAUSE_S=1.0`, page caps, and
  the Layer-3 fleet contingency (S32's own deferral is correct at
  this scale — don't port the fleet for 80 req/day).
- Also: re-run the url-egress-probe (workflow_dispatch,
  url-egress-probe.yml) the morning of the wave — "Azure egress
  verified 200 today" is a per-day fact, not a standing one (the
  isolvedhire 403-from-Azure surprise in S31 is the precedent for
  per-board egress variance).

## Q7 — Where the dormant liveness re-probe should live

**A tag-filtered watch lane in its own weekly workflow — not a
script, not the daily watch.** Reasoning against the three options:

- *Separate workflow + script*: new state format, new failure
  surface, no digest/alert integration, and the "flip to wire-ready"
  becomes a manual read of a JSON. It re-implements 20% of the watch
  driver for 47 requests/week. Fails the repo's "config is data, one
  JSON line per company" doctrine.
- *In the daily watch*: 47 boards × daily = 329 req/week of pure
  probe waste + 47 more failure points on the critical chain (Q6/#98).
- *Tag-filtered weekly lane (recommended)*: entries are REAL watch
  entries — `label: govee_us_fulltime` (chosen ONCE), `board:
  custom:licompany:govee`, company, country — tagged
  `["li_dormant"]`; a `li-dormant-watch.yml` (or a second job in
  cf-board-watch.yml's shape) runs weekly with
  `WATCH_ONLY_TAGS=li_dormant` (the S31 mechanism,
  gha_board_watch.py:1636-1650; cf-board-watch.yml:54). Dormant day:
  the f_C page-0 stub ⇒ 0 rows ⇒ complete, 1 request, silent. The
  0→k flip: rows become candidates ⇒ bounded enrichment ⇒
  digest/alert fires ⇒ **the watch machinery IS the wire-ready
  signal** — and promotion to daily cadence is `tags` removal (label
  unchanged ⇒ same state file ⇒ continuity). Fail-loudly is
  inherited for free (blocked feed ⇒ LIST FAILED ⇒ run red ⇒
  alerts.log). Budget: 47 req/week ≈ noise. Requirements: the 47
  entries need pre-resolved URNs (P2-2: 4 companies have none
  measured), and the wire-time entity pick must be evidence-pinned
  (Q5).

## Q8 — Contradictions with standing doctrines

Checked against SKILL always-current rules (:341-351), Part A
(fail-loudly A8, evidence ladders, honesty conventions), and the
worklog lessons:

1. **Roster/census-first violation (P0-1):** "census-first
   wire-second" — the 21-company live list was not reconciled against
   the wired roster; 3 companies are already covered. The
   "LinkedIn-only" census class boundary is stale for those three.
2. **Internal inconsistency in the counts (P2-1):** §2's "~198 rows"
   includes ~57 rows from homonyms §1's own table excludes. Honest
   number ≈ 141.
3. **The budget claim omits day-one + corroboration (P1-2):** the
   ~4 req/board/day math contradicts the driver's actual mechanics
   (backlog drain, unconditional corroborate lane).
4. **"Re-resolved if feed empty" (s32_strategy.md:94) contradicts the
   S9 doctrine as written (P0-4):** a blocked_empty day IS an empty
   feed to that rule. The strategy states the doctrine correctly one
   line earlier — the verb must be gated on the stub signature.
5. **The #98 lesson (failing watches block exports) is unaddressed
   (P1-5):** 20 LinkedIn-surface boards inside the ONE daily watch
   couples a correlated-failure external surface (one rate limit) to
   every other board's export freshness. Either the dedicated lane or
   an explicit "dispatch csv-export manually after any li-watch
   failure" runbook line must be in the design.
6. **Dead-flag risk (P1-3):** geo_scope in the contract contradicts
   the S31 cleanup lesson ("US-only boards dropped inert geo flags")
   and the S24 honesty convention (never claim a scope the class
   can't evidence — the feed is US-facet-scoped already).
7. **Consistent (no contradiction found):** the S9 stop-condition
   doctrine as stated in §5; live-probe-before-wire (probe9 exists,
   modulo the Century Games asterisk); the ToS posture (guest-only,
   no auth — matches the user's standing posture and the
   no-stealth-until-measured doctrine); the Google-Jobs deferral
   (firecrawl budget discipline, D-S31-1 posture); the fleet deferral
   (load-curve-gated); the honesty about "LinkedIn is a walled
   subset, not a superset" (§3 — the Renogy/Trabajo evidence).
8. **One process-rule note:** SKILL A4 — sub-agent findings go to
   repo files (this file) — followed; the worklog entry is appended
   per A7-style format; nothing committed (per task instructions).

---

## Strongest single recommendation

**Fix the four P0s at the design doc level (they are all
verb/guard-level changes, ~1 hour of doc edits), then implement the
adapter as a dedicated `custom:licompany` lane: own daily workflow
(staggered cron, own concurrency group), code-side
`LICOMPANY_CONTRACTS` with the variant guard extended, corroborate
lane skipped, and the dormant 47 as tag-filtered weekly watch
entries.** The architecture is right; the danger is all in the
honesty guards — this wave's boards are the smallest in the fleet
(1-9 rows), which means the layer that usually catches silent-zero
regressions (EMPTY-LIST ANOMALY at ≥10 prior postings) will NOT fire
for 16 of 18 boards. The adapter's stop-condition discrimination and
`complete` flag are the entire safety net for this cohort; make them
signature-based, wall-ambiguous-retryable, and loud.
