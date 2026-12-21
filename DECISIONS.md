# DECISIONS — Strategic & Operational Log

> **What this is:** the durable *why* behind project-level choices — what we
> decided, when, and what would make us revisit. Engineering decisions for
> the `jobsearch` package itself (D1–D13: language split, storage, testing,
> caching, migrations) live in **`ingest/DECISIONS.md`** with its review in
> `ingest/DECISIONS_REVIEW.md`. This file covers the decisions ABOVE the
> package: repo strategy, operations, sourcing posture.
>
> Format: **S#** decisions are strategic/operational; newest at the bottom.
> Never delete an entry — supersede it with a new entry that references the old.

---

## S1 — Single go-forward repo (2026-08-27)
`job-sourcing-research` is the one home for the sourcing stream (methodology
+ `ingest/` pipeline); `ai-job-search-experiments` froze as the e2e research
archive. Rationale + full cross-walk: `CONSOLIDATION.md`.
*Revisit if:* the e2e product work (resume/interview/offer facets) resumes
and wants one monorepo.

## S2 — `.env` committed by policy (2026-08-27, carried from T1)
The container is disposable; git is the only durable storage, so keys live
in `ingest/.env` in-repo (private repo). External reviewers are asked to
waive the credential-in-git P0. Durable-copy rule: anything in a gitignored
`state.json` must have its durable copy in `.env` or docs.
*Revisit if:* the repo ever goes public or gains collaborators.

## S3 — Aggregator posture (2026-08-27, from methodology)
Aggregators are not licensed resellers — they scrape the same public ATS
APIs. Pay for dedup/normalization/freshness only at startup scale. Personal
scale = free ATS-direct + free boards + minimal paid scrape-layer
(ZenRows-class, and only while credits last). TheirStack/Coresignal parked.
*Revisit if:* SaaS pivot (Phase P4).

## S4 — Benchmark-only sources (2026-08-27)
JSearch (500 req/mo — "close to worthless" for daily use) and Jooble
(500-request LIFETIME cap) stay registered but out of daily rotation; used
for spot-checks/benchmarks only.

## S5 — Careerjet quality verdict (2026-08-29)
Careerjet stays LIVE for interactive search (massive US reach) but is
excluded from AI-training/bulk ingestion: 120-char description excerpts +
`jobviewtrack.com` redirect URLs. (Auth path = IP allowlist via
`scripts/careerjet_allowlist/`; Referer no longer bypasses the IP check.)

## S6 — Netlify transport as the free US-egress layer (2026-08-29)
Fallback chain for geo-blocked JSON APIs: **direct → Netlify → ZenRows**.
Born from the USAJobs recovery (old key dead, ZenRows exhausted); the
Netlify scraper's `fetch` engine forwards headers verbatim and is free.
Makes USAJobs-class sources resilient to transport burnout.
*Note:* does NOT render JS — ZipRecruiter/Glassdoor need the puppeteer
engine (Phase S5 item 1).

## S7 — Sector inference rides the LLM scoring pass (2026-08-29)
One extra output field on the existing top-N LLM pass (prompt v3,
19-value taxonomy, classifies the EMPLOYER's business) — preserves T2's
zero-LLM-for-scan posture; storage fills via COALESCE-style merge so a
later sector-less rescore never blanks values.

## S8 — Live-test skip policy (2026-08-29)
Auth/contract errors (bad key, 402 credits, schema drift) FAIL live tests;
only environmental causes (geo-block, provider outage, rate-limit) may skip.
Enforced by error-chaining in the USAJobs fallback chain.

## S9 — Ops pass runs on pre-dedup rows (2026-08-29)
`dedup_jobs` merges same-(company,title) sightings BEFORE storage, which
destroys multi-URL repost evidence. Repost/ghost signals are computed
pre-dedup and mapped onto surviving rows by link. (Found via a live Bjak
double-listing during CLI e2e testing.)

## S10 — PR #3 merged on reviewer silence (2026-08-30)
CodeRabbit was asked twice to re-review the Sprint-3 commits; both dispatches
were aborted by head-commit movement and it posted nothing for 24h+. Base
was review-converged (3 CodeRabbit rounds + 4 opus rounds, 0 P0/P1), 712
tests green → merged per user instruction ("if nothing new just merge it").
P3 backlog documented in worklog R4 section.

## S11 — Ashby partner-feed outreach ON HOLD (2026-08-30, user decision)
Nothing to apply with yet; the draft (`docs/ashby_partner_feed_email.md`)
waits until there's a real service. No clock running; zero action.

## S12 — Durable collection runs on GitHub Actions (2026-08-30)
**The local-daemon post-mortem:** the prober daemon died silently when the
sandbox slept >24h — 6,290 probes existed only inside a dead container
("if it's gone we know nothing and just wasted"). Policy: any process whose
*progress* matters runs as a GHA workflow that commits its state
(`.github/workflows/ats-drain.yml` + `scripts/gha_drain.py` are the
reference pattern: time-budgeted legs, self-retrigger, committed
checkpoint, daily safety cron that no-ops when done). Local daemons remain
acceptable only for interactive/throwaway work.
*Applies next to:* the search scheduler (Phase O1) — same treatment.

## S13 — Document separation (2026-08-30)
Context artifacts have owners, enforced each session (protocol:
`.agents/SKILL.md` §A2): **PLAN.md** = where we are / what's next (living);
**HANDOFF.md** = session continuity (bootstrap, recovery, current facts —
kept short, rewritten per session); **worklog.md** = append-only history;
**`.agents/SKILL.md`** = generalized know-how (meta-process + domain);
**DECISIONS.md** (this file) = the durable why;
**job_sourcing_methodology.md** = static strategy spec (§9 sprints are
historical now — the living roadmap is PLAN.md §4).

## S14 — agent-fetch-kit integrated as transport + ops toolkit (2026-09-08)
The user's fetch kit (vendored at `tools/agent-fetch-kit/`) was evaluated
live by a sub-agent: 4 of 7 ladder tiers work from this sandbox, but 3 of
those point at infrastructure we already own (Netlify deploy, the SAME
exhausted ZenRows account — zero new credits). Decision: (a) PORT the
supabase edge proxy into `ingest/jobsearch/transport.py` as the new
free fallback for plain-GET JSON APIs (chain direct → supabase → netlify
→ zenrows; GET-only, no custom-header forwarding — measured); (b) vendor
the kit whole (new-vars-only `.env`, integration notes + gotchas in
`tools/agent-fetch-kit/REPO-INTEGRATION.md`) for `wfetch`/`wprobe` as
manual ops tools; (c) do NOT wire wfetch into the pipeline seam (custom
headers + 402-terminal semantics would break the S8 live-test contract).
**Consequence:** Phase S5-1's Netlify-puppeteer-queue assumption is
INVALIDATED (queue engines never drain on our deploy) — ZipRecruiter/
Glassdoor revival re-scoped to Firecrawl-bridge / GHA-browser / patchright.

## S15 — Workday CXS is the 25th source; NVIDIA was the pilot (2026-09-08)
The user's exhaustive-NVIDIA test case (all US full-time roles) was
satisfied AND converted into the generic `sources/workday.py` adapter:
no-auth CXS POST JSON (works from HK egress), server-side facets for
country/timeType/remote, quirk-safe pagination (limit≤20, offset
wrap-around, near-end total=0), detail enrichment, site-ID discovery via
the board UI's `window.workday` config. Evidence: 1,428/1,428 US
full-time NVIDIA roles dumped with full details (`ingest/data/workday/`,
`scripts/workday_dump.py` — resumable batch+checkpoint design after the
2-min bash timeout killed one-shot background runs). Directory-grade
next step: probe the 7,617 cleaned seed tenants inside the drain chain.
*Corollary:* the 06:00 UTC drain cron + the new 06:30 backfill cron
(same concurrency group) cover future re-seeds automatically.

## S16 — Verbatim join predicate; fuzzy/LLM matching REJECTED (D-S9-1, 2026-09-15)
GT calibration (`ingest/scripts/s9_gt_calibration.py`, commit 7c5479f):
all **318 reqId-joined (req↔LinkedIn-card) pairs are verbatim** —
token-F1 = 1.0 for 99%, seniority-set equality 100%, location overlap
91% (~9% of TRUE pairs lack location overlap — a disclosed recall
ceiling on any location-constrained query), job_key equality 99.7%.
Cross-posted LinkedIn titles are copies of the Workday title. Therefore
the engagement join runs on the verbatim predicate (token-set F1 ≥ 0.95
+ seniority-set equality, `corroborate.py`); fuzzy/LLM title matching
was evaluated and REJECTED on direction — it invents matches between
different specializations (108/115 live F1-failures were different
requisitions per GT). Coverage is bought with DISCOVERY (S17), never
with looser matching.
*Revisit if:* GT pairs drift off verbatim (a source systematically
rewriting titles on cross-post).

## S17 — Targeted title-search is the discovery lever (D-S9-2, 2026-09-15)
The S8 verdict "~30–40% of reqs have no public engagement surface /
honest ceiling 60–70%" was wrong in an important way (design-s9 §1):
the gap was **index/discovery, not missing surfaces**. One
relevance-sorted guest page per no_match req (`provider.search_title`,
exact title) found a NEW verbatim card for **62.5% of probed reqs**
(203/325) — the partitioned index's 6 keyword suffixes never surface
non-engineering/niche titles. Shipped as `--phase titlesearch`
(terminal-only resume state, circuit breaker, finish gate: an incomplete
titlesearch ships unprobed reqs `not_checked`, never `no_match`) + the
watch C5 main-only fallback (run-level budget, live-verified GHA run #4,
2026-09-15: "+4 matches from 13 searches"). Result: matched 625→1,095
(44.8%→77.9%); li_index 1,009→1,465 cards.
*Revisit if:* hit rate on the no_match residue collapses (<~10%) — then
the residue really is never-cross-posted roles (silicon/hardware/
internal titles dominate it today).

## S18 — Cross-source timing floor semantics (D-S9-3, CSV v2.3 #42/#43, 2026-09-15)
Workday RESETS startDate on repost (S8-C), so startDate alone overstates
freshness. CSV #42 `earliestEvidenceDate` = min(startDate,
linkedinPostedDate) — the honest cross-source age floor; #43
`crossSourceRepostEvidence` = ""|reqId|title: a LinkedIn card date
PREDATING startDate is lower-bound evidence the req was on the market
before its (reset) startDate — **reqId-joins are CONFIRMED reposts**
(the card IS the same requisition), title-joins are suggestive.
`daysOnMarket` then measures from the earliest evidence and says so in
`daysOnMarketBasis` ("startDate+linkedin"). Evidence CLASS ≠ match
method: multiset-tier rows report `title` in #43 (their card was found
by title; the tier is provenance). Live: 144 evidence rows (82 reqId +
62 title). Column semantics: `docs/csv-v2-spec.md`.
*Revisit if:* a third source with independent posting dates joins the
dump (extend the min()).

## S19 — Unified join composition: the reqId tier reserves its cards (D-S9-4, 2026-09-16, S9-audit P0 fix)
The 26-agent S9 audit (A1/A2/C2) proved the join tiers were composed
INDEPENDENTLY: `join_by_title`'s used_cards started empty, so reqId-tier
cards were re-served to title-family siblings — 50 cards joined to 2
rows each, 54 provably-misattributed rows, ~35 reqs burned to no_match.
Decision: ONE `compose_join()` (`corroborate.py`, commit cd12bc3) —
reqId tier FIRST; its consumed cards are RESERVED and its served reqs
REMOVED from the title-tier pool; finish, `join_population` and the
corroborate-phase preview ALL go through it. Consequence: the on-disk
CSV (matched 1,095 / 77.9%) predates the fix and overstates honest
title matches — the regeneration (in flight this round) is the first
composed-join deliverable; do not cite 77.9% as final.
*Revisit if:* a use case wants fan-out (one card evidencing several
reqs) — that would be an explicit labeled change, never a side effect.

## S20 — Verbatim guard on the title tier: coverage traded for correctness (D-S9-5, 2026-09-16)
`job_key` suffix-stripping equated specializations ("Software Engineer"
↔ "Software Engineer - CUDA" share a key) and the GT showed those are
DIFFERENT requisitions. Decision: every job_key-tier candidate pair
must ALSO pass `verbatim_match` (S16); the multiset tier needs no guard
(multiset equality implies token-F1 = 1.0 — verified on the live
corpus). The guard knowingly DROPS coverage for correctness — per GT,
the pairs it drops were wrong matches, not lost recall.
*Revisit if:* GT surfaces a class of true pairs failing the guard (then
fix the predicate; never loosen the tier).

## S21 — S2 RE-ADJUDICATED: credential topology after the org migration (2026-09-16)
S2 (2026-08-27) waived the credential-in-git P0 on the premise "one
disposable container + one private repo." The 2026-09-13 org migration
eroded that scope: key material now lives in FOUR durable places —
(a) `ingest/.env` in this private repo (unchanged, by policy), (b) the
**GitLab backup remote, which verifiably carries the full private
history INCLUDING `.env`** (S9-audit D4), (c) the private
`job-sourcing/vault` repo, (d) the `INGEST_ENV` GHA secret on the
public runtime repo. The literal revisit triggers (public repo,
collaborators) never fired — the implicit scope did. Remediation
(2026-09-16): GitLab PAT moved OUT of the remote URL into the git
credential store (`credential.helper=store`; the gitlab remote URL is
now clean). STILL OPEN — rotate the GitLab PAT next session (it was
printed by routine `git remote -v` inside the 26-agent audit workspace,
D4 P1) and move the origin (GitHub) token out of the host-side
`.git/config` remote URL the same way. The public mirror stays
secret-scanner-verified clean; `.env` never goes to the mirror.
**New scope of the waiver: the private archive + the GitLab backup
ONLY.**
*Revisit if:* the archive gains collaborators, or a fifth durable
secret store appears.

## S24 — SANCTIONED ENTITIES ARE OUT OF SCOPE (2026-10-02, user directive)

**Decision:** US-sanctioned companies (BIS Entity List, OFAC SDN/NS-CMIC,
or comparable US sanctions) are excluded from the pipeline entirely — no
probing, no wiring, no tracking. The user ruled: "good call on sanctioned
let's skip them."

**Applied to the China-AI census** (24 entries, 21 distinct companies —
CloudWalk and 4Paradigm/Fourth-Paradigm are census duplicates): Huawei,
iFLYTEK, SenseTime, Megvii, Hikvision, Dahua, Sugon, Hygon, CloudMinds,
YITU, Zhipu AI, Cambricon, SOPHGO, Moore Threads, Biren, Inspur,
CloudWalk, Intellifusion, Qihoo 360, New H3C, 4Paradigm. Full evidence
table: `ingest/data/ats_seed/s23_ai_census/sanctions_sweep.md`; verdicts
in `sector_queue.json` tiers `sanctioned_skip` + evidence files
(`s24_verdict`). Nothing sanctioned was ever wired (verified — SOPHGO's
S23 successfactors wall had fortuitously deferred it).

**DJI = restricted_watch** (DoD 1260H "Chinese military companies" +
Commerce MEU, NOT Entity List): surface data collection allowed; any
wiring comes back to the user.

**Origin policy (same directive):** US-incorporated Chinese-founder
companies count as China-backed ONLY with major mainland-China
operations (engineering offices, China entities with substance) —
"chinese founder yes but confirm if they have major operation in
china (so likely favor chinese nationals in US-based roles) that's
ultimately the key." Research verdicts:
`ingest/data/ats_seed/s23_ai_census/origin_research_b1.md` + `_b2.md`.
Wire: Dify, AutoX, Akool, Curacloud/Keya Medical, Lightelligence,
Zilliz. Gray zone (China-remote workforce, no CN entity): MyShell,
Creatify. Skip (us_only): Fireworks, Together, Cognition, LMArena,
Genspark, Hyperbolic, Sunday Robotics, Aizip, CAMEL-AI, Haiper, Pika,
Sonauto (founders not even Chinese — census flag wrong), World Labs.

*Revisit if:* sanctions lists change (new additions/removals — re-run
`scripts/s24_apply_sanctions.py` + a fresh sweep), or the user changes
the origin bar.

## D-S25 — the loosened origin bar + remote-OK eligibility (2026-10-02)

**Directive:** "MyShell/Creatify … these are actually the best if they
have roles then do include. any 'remote ok' roles are basically
US-based (as i can still do it, in a different timezone, or whatever i
can try to overlap). now go back and collect the other ones, yes i
think i can loose up the standard and also ensure you include more
companies too we again need an exhaustive list."

**D-S25-1 — Origin bar loosened (supersedes D-S24's major-CN-ops
gate):** Chinese-founder origin ALONE now qualifies a company for
inclusion, with or without mainland-China operations. Rationale
(unchanged from the user's framing): Chinese-founded companies are
likely to favor Chinese nationals in US-based roles — that is the
point of the tracker. Companies failing even the loose bar
(non-Chinese founders: LMArena, Sonauto) stay out; Nexa AI stays out
(acquired by Qualcomm).

**D-S25-2 — Remote-OK rows are US-eligible:** a role whose location is
remote-friendly counts as usable-by-the-user regardless of the
anchored geography ("i can still do it, in a different timezone").
China-office-bound roles do NOT qualify; US-located and remote-OK do.
The MyShell-class (systematic China-remote workforces) is per the user
"the best" — when such companies expose a board, wire it; the
CN-remote rows are the product, not noise.

**Applied (the go-back-and-collect wave, 2026-10-02):** 9 boards
wired — creatify, pika, worldlabs, fireworks, togetherai, cognition,
genspark, hyperbolic, sunday (labels + h1b needles in
`scripts/s25_apply_loose_bar.py` outputs; LCA legal names
needle-verified against h1bdata.info + homonym-excluded:
FIREWORKS GALLERIES, COGNITION FINANCIAL, SUNDAY APP, PIKACARD, plus
the mainfunc.cn Xi'an mining homonym). Parked honestly: MyShell (NO
live board — greenhouse link stale-404, DNS-dead; hiring runs via
Zhihu/V2EX CN-remote rounds; recheck monthly), Aizip/Haiper/CAMEL-AI
(no board), AutoX (consider board live-but-empty), Akool/CuraCloud
(LinkedIn-only).

**D-S25-3 — Exhaustive-list mandate:** the census re-opens beyond the
AI sector (see the S25 sector sweeps). The standard remains
SKILL §26: probe → evidence → adjudicate → wire, sanctioned-skip
STANDING (D-S24), restricted_watch = DJI standing.

*Revisit if:* MyShell-class companies surface boards; sanctioned lists
change; the user re-tightens the bar.

## S26 — daily-refresh guarantee + the e2e audit fixes (2026-10-03)

**D-S26-1 — The daily-refresh guarantee = watchdog, not more crons.**
Evidence: the 06:45Z board-watch cron systematically fires 5–7h LATE
(GitHub scheduler load — every schedule event 2026-09-14→10-03 landed
11:34–14:30Z); Oct-2's delayed run was cancelled mid-queue-cleanup; a
true drop leaves the day uncovered. Design: (a) keep the 06:45Z
primary; (b) NEW `refresh-watchdog.yml` — two off-peak odd-minute
slots (10:33Z + 21:33Z, mode by actual UTC hour): morning slot
dispatches board-watch iff no success in 30h (heals a failed
yesterday); evening slot dispatches iff no run created today (the
daily guarantee); (c) both slots append a heartbeat ledger
`logs/refresh_watchdog.jsonl` (committed — the audit's freshness
instrument). Watchdog failure to dispatch = red run (fail-loudly).

**D-S26-2 — CSV/bundle freshness = daily state-merge export.** The
S26 audit found the daily watch refreshes STATE only; CSVs freeze at
chain-time (audit: 420 US rows in state but in NO CSV; 391 ghost rows
in CSVs gone from boards; 5 feishu boards' US rows in NO artifact at
all; 31 CSVs org-only — the back-sync hole). Design: NEW
`scripts/s26_export_refresh.py` + `csv-export.yml` (dispatched after
each completed board-watch leg + a 22:17Z safety slot): for each of
the 129 watches, CSV := rows for reqIds ∈ state (ghosts dropped),
existing CSV rows keep detail-derived fields with dates RE-DERIVED
against today's snapshot, new rows assembled from the enriched
newposts feed records (49-col contract), ALL rows re-banded from the
local LCA extract; the 5 feishu boards get CSVs built from
newposts∩state; then build_ui_bundle.py runs and the bundle is
committed to the org repo (`ingest/data/ui/`). Honest limits: detail
drift (endDate/description updates on OLD rows) still needs the chain
rotation — planned S27; pending-enrichment state rows wait for the
next leg (exported once enriched).

**D-S26-3 — LCA banding: level-stripped pools.** Audit: 61/124 boards
had US rows + LCA filings but 0 banded rows. Two causes: (a)
sequencing (wave-2 chains finished before the extracts landed) —
fixed by D-S26-2 re-banding; (b) pool fragmentation — level tokens
(II/III/Senior/…) split filings into pools that never reach the
honest ≥3-filings gate (riot: 39 pools, all <3). Change:
`_load_h1b_bands` now strips `_H1B_LEVEL_TOKENS` from POOL KEYS
(posting-side matching unchanged; raw titles stay the audit string).
Measured lift: riot 0→22, togetherai 4→7. Honest residual (beone/
canadiansolar/sungrow class — comma-phrase LCA titles the token-nest
cannot join) = the known title-hop family, S27 design round
(role-family bucketing vs precision-first), NOT silently banded.

**D-S26-4 — include_remote extended (D-S25-2 policy gap):** live
probe found pingcap ("Remote - Bay Area, Seattle, or Pacific") and
streamnative ("Remote") carrying remote-only US-eligible rows that
the strict country filter drops. Both watches now carry
`include_remote: true`. The full 129-board include_remote sweep =
S27 probe wave (evidence-listed, not blanket-flagged).

*Revisit if:* GitHub scheduler reliability changes (then drop the
watchdog); the title-hop design round lands (then re-band historical
CSVs); a full-chain rotation replaces the state-merge export.

**D-S26-5 — Review round amendments (sub-agent critique, 2026-10-03):**
the P0/P1 findings all fixed same-session: (a) the watchdog heartbeat
ledger was structurally un-persistable (mirror forward-rsync deleted
it; its own `reset --hard` discarded appends #2+) — ledger back-sync
block + /tmp heartbeat rescue added; (b) **the country gate**: state
membership is no longer blindly trusted in the export — a state row
whose LAST feed record carries an explicit non-matching country never
ships in `*_us_fulltime` (the binance seed-import class: 262 state
rows, 260 feed-classified Singapore/HK/Taiwan/Dubai, shipped in the
first S26 bundle — purged, bundle 7,330→7,071; anthropic 1 row same
class). Documented interpretation of D-S25-2: remote-OK = US-anchored
or unspecified-remote rows; explicitly-foreign-SITED rows stay out
(the user can re-loosen if they want Singapore-remote too). The
STATE-level pollution (include_remote keeps foreign remote rows in
`current`, they re-enter state daily) is cosmetic while the gate
holds — the watch-side expulsion is S27; (c) 3-strike terminal error
rows now export honestly with `detailError` instead of pending
forever; (d) CSV writes are atomic (tmp + os.replace — a killed run
can never leave a truncated CSV for the checkpoint to commit); (e)
per-board export errors exit non-zero (fail-loudly, checkpoint still
commits the healthy boards); (f) the evening watchdog slot retries a
day whose only run FAILED (a red run is not coverage); (g) sr/jr
level tokens join the pool strip.

## S27 — origin recalibration + the non_cn exhaustive-collection scope (2026-10-07)

**D-S27-1 — Origin criteria recalibrated (SUPERSEDES D-S25-1's loose
bar).** The user's clarified criteria (verbatim): "founder of chinese
descent means nothing i don't care, it should be a china-based company
or one that will be biased towards hiring chinese because the
operation heavily gravitate towards china / chinese owned / chinese
operated." Qualifying classes: `china_hq` (HQ/main base mainland
China) | `cn_owned` (majority Chinese ownership/control — Riot↔Tencent,
Webull 79.2% voting, OKX/Binance/Amber) | `china_ops` (current China
entity/offices/R&D at material scale — Airwallex Shanghai hub, Weee!
WFOE 251 CN employees, Dify 苏州语灵, PingCAP/Alluxio/RisingWave/
StreamNative) | `china_hq`-via-HK (Mandarin Oriental, Amber HK).
Chinese-descent founders ALONE = OUT.

**Applied (evidence: `ingest/data/ats_seed/s23_ai_census/
origin_research_s27_{a,b1,b2}.md` — live-researched 2026-10-07 by
sub-agents S27-R1/R3/R4; verdict ledger
`ingest/data/ats_seed/s27_recalibration.jsonl`):**
- **21 boards REMOVED** (us_only): HeyGen (CN entity deregistered
  2023-12, CN VCs forced out), TigerGraph (WFOE deregistered, US PE
  acquisition 2025-07), PlusAI (CN ops sold to 满帮 2025-07), Wyze,
  GrubMarket, UniUni, Creatify (V2EX RMB rounds 2024-historic), the
  S24 us_only set (Fireworks/Together/Cognition/Genspark/Hyperbolic/
  Sunday), and the founder-evidence-only set (Pika/WorldLabs/GPTZero/
  LlamaIndex/Onyx/OpusClip/Retell/Otter).
- **Kept gray-zone boards** with fresh evidence: OKX, Binance, Webull,
  Amber, Weee!, Dify, Airwallex, PingCAP, Alluxio, RisingWave,
  StreamNative, Lightelligence (曦智 HKEX parent), CelerData (镜舟),
  riotgames/gea/amersports (cn_owned), canadiansolar, mandarinoriental.
- **Reference anchors kept** (origin criteria N/A): nvidia/netflix/
  openai/anthropic — the S15 pilot + H-1B comp-comparison boards.
- Roster 129 → 107 (+1 dead zingage removed: Ashby 404 live-verified).
- Census wave: `scripts/s27_census_adjudicate.py` (rule-based, cited,
  reversible) → 234 records adjudicated (153 china_hq / 5 china_ops /
  9 gray_review / 28 us_only_out); verdicts surgically annotated into
  companies.jsonl + the 186 drained probe files; live-verified
  wave-3 wires (frontage 95 US rows / weichai 6 / luyepharma 4 +
  laifen/rokid/petkit feishu honest-0) → roster 113. Homonym traps
  REJECTED with evidence: aptura≠Aputure, cobot≠Cobo, cubic≠Anycubic,
  lifetime≠LiTime, mymoose≠API7, pokemoncareers≠Minisforum,
  databento≠Databend, pictsweet≠PicWish.

**D-S27-2 — The non_cn collection scope (exhaustive collection,
filter later).** The user: "remote oversea are all welcome and should
include… the key is non-china based roles global basically and any
remote even china-based but i don't want to compete with local." Row
membership for `geo_scope: "non_cn"` watches: keep iff NOT
mainland-China-sited OR remote (remote-even-CN-anchored rows are
COLLECTED + flagged; the expat-vs-China-local judgment is deferred to
the UI filters — the collect-broad doctrine). HK/TW/MO deliberately
NOT mainland (own geo labels). Implementation:
- `site_boards._text_is_cn_sited` (shared CN-siting test: 'china'
  substring + CJK + city/province/ISO-code tokens) + `geo_scope`
  threaded dispatch → greenhouse/ashby/lever/workable (the 4
  remote-accepting classes) → `board_dump --geo-scope` → watch config
  `geo_scope` → `s19_refresh` chain flag. 40 boards flagged (39
  rolled out + luyepharma).
- Exporter: non_cn boards gate on `_row_is_cn_local` (CN-sited AND not
  remote → never ships) instead of the US feed-country gate; new rows
  carry `_classify_geo` labels (the bundle's `country` facet: US/CN/
  HK SAR/Taiwan/Singapore/…/Remote); US-scope boards byte-identical
  behavior (regression-pinned).
- Bundle + UI: `country` per row + facets.country; filter-rail
  "Country / geo" section; use-filtered-jobs countrySet predicate.
- NOT yet broadened (honest, S28): workday/feishuhire/paylocity/adp/
  jazzhr/custom classes (their own location dialects) — those boards
  keep the US scope until each class gets its own non-CN predicate.
- Known accepted limits: kanji Japanese locations false-positive as
  CN (rare on these boards); "Georgia" state/country ambiguity in
  _classify_geo display labels; state-code collisions (Perth WA).
- The binance D-S26-5 interpretation is amended: explicitly-foreign-
  SITED rows now SHIP on non_cn boards (they are the product); the
  US gate remains for us-scope boards. The `_us_fulltime` label
  suffix is a HISTORICAL STABLE ID (renaming = contract churn);
  semantics documented here.

**D-S27-3 — membership-aware mirror back-sync (the resurrection
bug).** Removing a board's CSV does not survive the old back-sync:
the org-side copy resurrects it into the archive, the forward rsync
keeps it, the bundle keeps the company. Fix: the mirror script's CSV
back-sync now PRUNES org-side CSVs whose label ∉ config.json before
copying (zingage + the 21 removals came back once — caught by the
post-change e2e audit; pruned both sides + guard pinned).

## D-S28-1 — country-column canonicalization at the export seam

**Context (live audit 2026-10-07, the 7,446-row bundle):** the country
facet carried lever's ISO-ish codes ('Kz' ×9, 'Pk' ×5 —
adapter-stamped feed values passed verbatim), 22 blank-country US rows
(Hisense/bamboohr 'City, ST'; Haidilao/workstream street addresses —
the classifier was only invoked for non_cn boards), and GenScript
'Israel'/'Europe' locations classifying blank (no keywords).

**Decision.** ONE `_row_country()` at the row-build seam, evidence-
ordered: (1) the record's explicit country field, canonicalized
through `_COUNTRY_ALIAS` (ISO-2 codes + aliases; codes colliding with
US state abbreviations deliberately unmapped — ca/in/il/ar/co/ge/la…
the location classifier resolves those from context); (2) the location
classifier. US-scope boards only ever GAIN 'United States'/'Remote'
from classification — foreign labels flow via non_cn boards only
(scope-consistent). 15 new `_GEO_KEYWORDS` (kazakhstan/pakistan/israel/
europe/turkey/south africa/…). `build_ui_bundle.norm_country` mirrors
the same aliases as a boundary backstop. The old D-S27-2 branch (non_cn
classify / US-scope verbatim) is subsumed.

**Alternatives rejected:** normalizing in every adapter (N producers
to keep consistent — the S27 'one canonicalizer' lesson); classifying
US-scope rows to arbitrary foreign labels (would put foreign rows on
US-scope boards — membership is the exporter gate's job, not the label
column's).

**Pins:** `test_s28_geo_canon.py` (11) — lever 'Kz' e2e, Hisense
'City, ST' fill, US-scope never-gains-foreign, honest unknown full
names, bundle backstop.

## D-S28-2 — geo_scope=non_cn on every remaining evidence-capable class

**Context:** D-S27-2 shipped greenhouse/ashby/lever/workable only.
The census recalc + user directive ("remote oversea all welcome;
collect broad, filter later") left feishuhire (16 boards), adp (4),
paylocity (2), and the 7 CN-company workday tenants on the US scope
while their portals demonstrably carry overseas roles (live probes:
jd tenant 644 postings vs 61 US; tencent 292/41; popmart 356/65;
frontage feed 95/40; anker/mammotion/hesai portals with Stuttgart/
Brisbane/Frankfurt sites).

**Decision.** (a) `_ADAPTER_GEO_SCOPE` dispatch set (7 site classes;
non-accepting kinds ignore the flag — honesty convention, pinned).
(b) feishuhire: ANY-city non-CN rule (the class's own US semantics —
'Singapore | Beijing' has a non-CN site), 远程/remote text evidence +
remoteType stamp, unmapped-only → unresolved. (c) adp: trailing-ISO
country gate, blank stays (fail-open). (d) paylocity: STRUCTURED
JobLocation.Country + IsRemote (the cleanest class). (e) workday
tenants: NO country facet under non_cn (full board — every CN tenant
is < the 2,000 cap) + client-side `_text_is_cn_sited` gate; the
country_client detail-classification path is deliberately NOT engaged
(it de-queues feed-foreign rows — US-scope machinery; with
country_client=False the watch's membership = set(current): every
gated row enters state). (f) US-COMPANY anchors unflagged
(anthropic/openai — reference boards, foreign rows are mission noise;
riotgames STAYS flagged: Tencent-owned). 67 non_cn boards total.

**Map growth (same commit):** run #99's unmapped_cities — Xuzhou
(petkit's factory city) made that board 0-rows + incomplete → the
fail-safe LIST FAILED twice; 29 CN cities + 34 intl sites mapped
(feishu en_name spellings verbatim — Lasa/Eerduosi/Masqat/Toshkent);
ambiguous (Carterton/Balveren/Van Reenen) stay unmapped.

**Pins:** `test_s28_geo_spread.py` (14) + 2 S27 shipped-config pins
evolved (acceptance set + anchor exception). 1,622 total.

**Known accepted limits:** workday full-board listing cost (longer
watches on big tenants); feishu unmapped-city backlog-classified runs
(safety-slot export covers); D-S27-2's kanji/Georgia/WA-collision
limits inherited.

## D-S29-1 — the board-surface sweep verdict: standard-ATS saturation

**Context:** 166 unwired keep-verdict census records (the S28 handoff's
"142" grew as verdicts closed). The user directive: massive local-
container progress, get to the finish line.

**Method.** Two batch live-probe rounds from the local container
(1,343 + 1,333 requests, ~40 min total, polite 0.15s spacing):
round 1 = probe-file candidate re-verification + greenhouse/lever/
ashby/smartrecruiters/feishu guesses; round 2 = the missed supported
classes (workable/breezy/bamboohr/jobvite/teamtailor/rippling) +
smartrecruiters re-parse. Title evidence extracted for every live
board (the S27 homonym-guard protocol).

**Findings (the honest saturation math):**
- **3 genuine wires**: Reolink (greenhouse, 73 postings — SG 27/KL 17/
  DE 6/LA 2, the global-distribution network IS the product under
  non_cn), Sany America (greenhouse, 3), 1MORE (workable, 2).
- **2 homonyms rejected with evidence**: workable 'viva' = Viva.com
  (European payments — AML/Client-Rel roles ≠ Viva Biotech the CRO);
  pokemoncareers (Bellevue/London/Redmond merchandise roles) =
  The Pokémon Company International ≠ Minisforum (re-confirmed).
- conflux/urbanic on smartrecruiters = 1 posting each — real but the
  class has NO adapter in this pipeline yet (the RE wave).
- The remaining ~160: custom career sites (111) / no surface (38+) —
  NOT wireable with existing classes. Growth now requires (a) the
  new-ATS RE wave (SmartRecruiters/iCIMS/MokaHR/Paycom/Trakstar), or
  (b) per-company custom adapters for high-value targets.

**Decision.** Ship the 3 wires (config 113→116, needles, roster pin
updated); the census `already_wired` flags marked; the sweep result
recorded. The RE wave + custom adapters are the S30+ growth path —
the census-side "wire everything wireable" phase is CLOSED at 116
boards + 8 zero-row portals.

## D-S29-2 — the expat-oriented signal (englishJD) at the bundle boundary

The user's standing criterion: "the job listing should be clearly
geared towards expat or overseas applicant." Proxy = the JD's own
language. `jd_is_english()` in build_ui_bundle: STRICT (zero CJK in
the first 600 chars + ≥60 ASCII letters + ≥120 chars sample) — mixed
CN/EN and short/empty descriptions ship False (never guess). The UI
gets an "English JD" chip in the Country/geo section, HIDDEN until
the bundle carries the field (the 0-row trap guard). Filtering stays
client-side (collect-broad-filter-later doctrine, D-S27-2).

## PR #17 — closed as superseded (the delegated technical call)

The user delegated all PR calls ("if it is technical you make the
call"). PR strbtwc/ai-job-search-experiments#17 (lever-reconciliation
swap): its core semantics (structured-code country via _LEVER_CC,
raw workplaceType remoteType, allLocations join) were ALREADY
absorbed on BOTH tracks before review; the branch sat 858 files /
1.13M lines behind sibling-main. Merging = regression-prone rebase
for zero semantic delta. Closed with a full documenting comment; the
branch is preserved for reference.

## D-S30-1 — the RE wave: five adapter classes + six wires, evidence-first

**Where:** S30 (2026-10-10/11), per the user's directive "(a) first
then (b)" — the new-ATS adapter wave before custom adapters.

**The five classes** (all live-pinned, contracts + samples in
`audit/s30_fetchkit_probes.md` + `audit/s30_fetchkit_samples/`):
1. `smartrecruiters` — public JSON API (offset pagination;
   totalFound=0 = DEAD — the S29 count-artifact lesson, titles are
   the only identity proof). Structured ISO country + remote/hybrid
   flags. Wire: **Zai Lab** (ZaiLabUSLLC1, 14 US pharma rows).
   REFUTED during verification: I-Mab/A123/AFFiNE (0 postings),
   conflux (a 2019 lorem-ipsum placeholder), urbanic (dormant since
   2021).
2. `trakstar` — SSR HTML list (the pager is `?p=N` — `page=` is
   server-ignored; the 'Open' badge exceeds page 1) + schema.org
   ld+json detail (raw control chars inside JSON strings →
   `json.loads(..., strict=False)`). Wire: **Midea America** (49
   rows, 24 US).
3. `icims` — SSR HTML search (the pager is `?pr={N-1}` = page INDEX;
   `page=` silently ignored, `pr` without `searchRelation` serves 0
   rows) + ld+json detail. The `US-XX-City` location code's ISO
   prefix is STRUCTURED country evidence. Wire: **MINISO (US)**
   (665 rows, 14 pages — the largest single wire since S13).
4. `paycom` — the "sprawl" portal cracked browserlessly: portal HTML
   embeds a fresh sessionJWT in configsFromHost → POST
   {mantle}api/ats/job-posting-previews/search with MANDATORY
   filtersForQuery sub-keys (bare = silent 0 jobs); descriptions are
   HARD server-side 153-char previews (no full-JD endpoint exists in
   the bundle's public routes — shipped as-served, documented).
   Wire: **PSI/Power Solutions International** (45 US rows — Weichai
   America's engine business).
5. `a123` (custom) — the ngc-CMS join_us pages: the /careers 403 is
   a dead path, NOT a dead board (homepage links /join_us.html which
   200s from HK). Full JDs inline server-side. Wire: **A123
   Systems** (11 rows, 5 US; one US row ships when their CMS fills
   its empty location cells — honest, never guessed).
6. teamtailor (EXISTING class, new wire): **Polestar** — the wd3
   workday tenant is EMPTY (total=0, CXS-verified), jobs.polestar.com
   is DNS-dead; the live board is polestar.teamtailor.com (22 rows,
   all EU/CA/KR — honest-zero US, the petkit class). teamtailor
   gained the geo_scope non_cn gate (structured addressCountry).

**Also decided (honest negatives):** MokaHR class unlocked (SSR
init-data blob > AES-encrypted API) but LianLian itself is CN-only —
NO wire (the S29 saturation doctrine: forced wiring of marginal
boards is worse than an honest census). A123's Paycor secondary
surface not pursued (the CMS pages carry everything).

**CN-city token map gap found + fixed:** "hangzhou" was MISSING from
`_CN_CITY_TOKENS` (S27-era) — live-caught when the paycom non_cn gate
failed to drop "CN Hangzhou - Hangzhou" in tests; shanghai was
briefly displaced by the fix (the pinned tests caught it in one
suite run). Added: hangzhou, xuzhou, changchun, shantou, zibo,
yantai, weifang.

**Verification:** suite 1,645 green (23 new S30 pins + 4 evolved
roster/set pins); all 6 boards locally dumped through the FULL chain
(list → details → finish) BEFORE the GHA dispatch ("verify the run
locally first" — the user's directive). Watch #111 tripped the
cross-company li_variants guard (psi vs weichai — removed the
overlap, now pinned locally); #112 re-dispatched clean.

## D-S30-2 — Netlify compute-as-build: operational (leg 1 verified)

Per the user's directive to "leverage netlify compute-as-build":
sub-agent 2-a's assessment (audit/s30_netlify_compute_plan.md)
corrected a key belief — **CLI draft deploys do NOT run remote
builds** (fleet deploy records: build_id=null) — and found the real
0-credit remote-compute trigger: **`POST /api/v1/sites/{id}/builds`
with a raw source-zip body + `?branch=<name>`** → lands as
`context:"branch-deploy"`. Leg 1 (sub-agent 3) proved it end-to-end:
a zero-dep Node worker ran on Netlify's AWS-Ohio US egress, probed
20 board URLs (all 200), results harvested from the branch deploy
URL — **0 credits spent** (context guard + account audit). Fleet:
6 sites, 1 concurrent build each; the real cost is queue latency
(13.5 min behind foreign automations), not compute. Leg-2 recipe
banked in audit/s30_netlify_leg1_report.md §7: manifest-in-zip,
staggered sites, GHA-hourly cron trigger (never a local daemon —
the A3 durable-state doctrine), ≤3,000 fetches/build,
context-guard non-negotiable. Role: a US-egress probe lane + extra
parallelism BESIDE GHA (which stays primary).

## D-S31-1 — the custom-adapter wave: 31 wires, evidence-first at scale

Per the user's directive ("finish all these data collection... operate
at scale, one way or the other" — the goal is collection completion,
not fleet completion): the 150 unwired in-scope census companies were
mass-probed in ONE sitting — 80 curated board URLs through the
curl_cffi→netlify ladder (audit/s31_probe), 4 parallel sub-agents
(s31-a/b/c/d) pinning per-board contracts into
ingest/data/ats_seed/s31_wave/re_*.md (62 files, all live-probed with
title-evidence homonym guards), and an 11th-hour GHA-egress probe
(url-egress-probe.yml) deciding the transport per CF-walled board.

**Homonyms refuted with evidence (the live-probe discipline paid):**
aptura (ashby) = a medical-AI company ≠ Aputure; mymoose (workday) =
Rapid7 ≠ API7; cubic (workday) = Cubic Corp ≠ Anycubic; viva workable
= Viva.com ≠ Viva Biotech (re-confirmed); zeekr.com = an affiliate
marketer ≠ Zeekr (the real board: careers.zeekr.eu on Teamtailor).

**The wave shipped:** 7 existing-class wires (j2w/jazzhr/feishuhire/
ashby/teamtailor/ultipro + personio XML is new), 9 new classes
(trinethire, mokahr — the plaintext detail-API crack on hire-r1 hosts,
personio, longi, sfus, infold, isolved, tribepad, cwsjobs), and ONE
generic `ssrpage` engine carrying 16 per-board contract dicts
(oncoc4/burningrock/bioduro/xcmg/pingpong/emqx/juicefs/greptime/
timecho/sphereex/ugreen/mce/amcrest/gigacloud/medicilon/crrc) — the
one-class-many-contracts factoring replaces 16 × 100-line copies.
Roster: 122 → 153 watches.

**The transport decision (per the situation, as directed):**
gigacloud/mce/amcrest 403 from EVERY datacenter egress (HK, Netlify
US, GHA Azure — all live-probed); only JS-rendering stealth passes →
their adapters escalate requests→curl_cffi→firecrawl (the S31
_fetch_text_laddered; FIRECRAWL key read from env or ingest/.env),
and they run on a WEEKLY cadence (cf-board-watch.yml, ~3 credits/week
by design) via the new WATCH_ONLY_TAGS/WATCH_SKIP_TAGS filter — the
daily watch skips them. medicilon/crrc 403 from HK but 200 from GHA
Azure → plain daily fetch on the runner (verified by the egress
probe). Pharmaron-tribepad parked: the class is pinned (44 UK rows)
but same-company multi-board wiring would trip the li_variants
uniqueness guard; the isolved US board (32 rows) carries the wire.

**Honest-gap notes:** medicilon's career-post detail pages are
template shells (BIOJAPAN sidebar, no JD text) → jd_none contract
(psi-precedent blank-JD); tigermed serves 3 AU rows (thin but real);
several boards carry no postedOn (burningrock/mce/amcrest/ugreen/
sfus) — honest blanks, the export's date re-derivation handles.

---

## D-S32-1 — The LinkedIn-guest front: company-scoped feeds + the measured aggregator verdict (2026-10-12)

**Context.** The census tail's growth frontier was "~40 LinkedIn-only
companies". User directive: go as far as possible on the LinkedIn
guest API (ToS not a concern — no accounts); RCA why raw sources are
missing; check the sibling repos for more advanced aggregator tech;
form the best strategy. North star: stress-testing the pipeline.

**Findings (all live-measured, `audit/s32_li/`).**
1. **The S32 discovery: `f_C` (company facet) works on the GUEST
   endpoint** (never probed pre-S32; the main-SPA variant is
   authwalled). URN discovery without auth:
   `jobs-guest/api/typeaheadHits?query=X&type=company` → numeric ids.
   This converts LinkedIn-guest from a fuzzy keyword surface into a
   **company-scoped feed** — the exact shape a census watch needs.
2. **RCA answer: the tail is mostly DORMANT, not blocked.** 21/68
   tail companies have live US LinkedIn postings (~141 honest rows
   after homonym exclusions); 47 have ZERO LinkedIn postings GLOBALLY
   (Govee, Renogy, JinkoSolar, VAVA…), no Indeed presence (Govee
   spot-checked), no own board (S31 census evidence). The LCA signals
   are trailing, not leading. Exception class: postings live on OTHER
   aggregators only (Renogy posts via Trabajo.org — found by Google
   Jobs; LinkedIn has 0).
3. **LinkedIn is the best FREE aggregator for company-scoped
   collection but NOT a market oracle** (walled subset: no postings
   from companies that don't use it + cross-posted-only-elsewhere
   niches). Google-Jobs-via-firecrawl is the gap-filler (weekly
   watchlist sweep, ~15-20 cr/wk — deferred, D-S31-1 posture). No
   paid aggregator justified (Coresignal/Techmap stay on the shelf).
4. **Scale answer: ~80-150 requests/day covers the whole live
   cohort on ONE IP** (soft-block ceiling ~1-2k/IP/24h; measured 429
   after ~800 in one day from the sandbox). GHA Azure serves 200 on
   all three guest endpoints (url-egress-probe verified). The canon
   repo's 91-site Netlify worker fleet (86 live, per-domain rate
   scheduler) is the designated scale lever — ported only when the
   lane outgrows GHA egress (deferred AGAIN, by measurement).

**Decision.** Wire `custom:licompany:{key}` (the ssrpage factoring):
59 contracts (18 daily-lane boards — VeSync 28 rows, Temu 28, Otter.ai
26, HeyGen 9, HeyTea 9, UniUni 8, PhoenixAI→excluded (celerdata owns
it), singles…; 41 dormant-lane liveness probes). Honesty guards per
review `audit/s32_review_findings.md` (P0-2 f_C hard-assert — a
dropped URN silently serves the GLOBAL US feed, measured; P0-3
signature-based stop conditions — stub=end / other-0-cards=blocked
retryable / variant-mismatch=raise; P1-1 skip_li_corroboration — the
source IS LinkedIn; P1-5 dedicated `li-board-watch.yml` daily 07:45Z +
`li-dormant-watch.yml` weekly Mon 09:15Z — correlated LinkedIn rate
limits must not block the main chain's exports, the #98 lesson).
Roster 153→212. **The variant guard caught two contract typos at
first run (aputure spelling, grubmarket trailing period) — the
evidence-pinning discipline pays for itself.**

**Dormant-lane semantics.** A page-0 stub = still dormant (complete,
silent); a 0→k flip feeds the normal diff/enrich/digest machinery —
promotion to daily = tag removal, state continuity preserved. The
companies with no typeahead entity (MINISO Group, Tims China, Retell
AI, FinalRound AI) park honestly; Onyx/Sider entities are homonym
traps (excluded with evidence).

## D-S33-1 — The Google-Jobs gap-filler productized as a reusable lane (2026-10-13)

**Context:** S32's verdict left one measured gap — companies whose
postings live ONLY on niche aggregators (Renogy via Trabajo.org /
Terra.do; LinkedIn + own-board both zero). The S33 directive: the goal
is not one Renogy — build the reusable process and finish the
remaining gaps.

**Decision:**
1. **`custom:gjobs:{key}` adapter class + 6 contracts** (the
   productized form): 4 weekly (renogy/jinkosolar/eveenergy/jackery —
   17 live rows measured 2026-10-13) + 2 monthly dormant probes
   (govee/vava — zero-with-noise-walls, the honest verdict). The
   process recipe is codified for future companies:
   `.agents/kb/domain-google-jobs-firecrawl.md` (decision tree,
   probe script, wire recipe, budget discipline, failure modes).
2. **Transport: firecrawl-only, no ladder** — direct fetches serve a
   cardless JS shell (measured); v2 markdown + waitFor 4s renders the
   widget. `hl=en&gl=us` pins the locale (firecrawl egress locale
   flips per request — one run served Govee EN + Renogy FR); the
   parser is locale-tolerant by construction (anchors carry no
   localizable strings; age/tt best-effort → honest blanks).
3. **Credit economics: ONE scrape per company-run buys the whole
   board including JDs** (inline in the vertical markdown; detail
   enrichment is a 6h-TTL cache hit). ~9 cr/wk total ≈ 1 year runway
   on ~460 credits. The lane is weekly (Wed 10:25Z) + monthly dormant
   (1st 10:55Z); the main daily watch skips both tags.
4. **The honest-zero asymmetry (deliberate):** Google ALWAYS serves
   related-jobs noise for thin companies (86 homonym cards for VAVA,
   23 for Govee) — anchors + zero g_variant matches = a COMPLETE
   0-row board (the dormant verdict). licompany raises in the same
   shape because a scoped LinkedIn feed has no noise class. Both
   behaviors are correct; do not symmetrize.
5. **Same-entity owner rule for the variant namespace:** a company's
   licompany board and gjobs board claim as `contract:{key}` (same
   key across kinds by convention) — two sources of one entity
   self-agree; cross-company claims still fail loudly (the psi/weichai
   class stays guarded).

**Also this round (robustness):** the LI 429 wall measured as
INTERMITTENT per-request (boards succeeded between failed ones) →
escalated backoff ladder (45/60/90s page-0; 45s deep pages) + a
driver-level deferred-retry pass (one 120s cooldown, re-run only
failed boards; WATCH_RETRY_COOLDOWN_S=0 disables; failures stay loud
if the retry fails). Hermetic tests must patch time.sleep (the S32
429 test really slept 45s — the ladder would sleep 195s).

*Revisit if:* firecrawl credits drop below ~150 (drop dormant probes,
   then stretch cadence); Google Jobs shape drifts (re-probe + re-pin);
   a third source class needs the same-entity owner rule (extend
   _CONTRACT_KINDS).

## D-S34-1 — H-1B banding: shadowing fix + title-hop closed as honest-empty (2026-10-14)

**Context.** The S27-carried "title-hop design round" (role-family
bucketing vs precision-first for the 53-company 0-banded anomaly
class). S34 built the fact base first (`audit/s34_banding/`,
`s34_banding_factbase.py`): 826 anomaly rows have NO subset
candidate; 24 below-gate; 42 generic-titled; and — found while
measuring — **287 rows across 12 companies were SHADOWED by a bug**:
`_derive_h1b_columns` ranked candidates by domain conditioning
BEFORE the n≥3 gate, so a hyper-specific 1-filing pool
({research,scientist,tech} ×1) shadowed the honest population
({research,scientist} ×84) and died at the gate → honest-empty
despite a banded population (bytedance 132, nvidia 99, netflix 29 …).

**The fix (sub-agent-reviewed, 2 rounds, FINAL-APPROVE):** rank only
among GATE-PASSABLE candidates (all-state ≥3, state ≥3 — the state
branch is defensive-only since states ⊆ all by loader construction).
Strictly additive: a banded row's best is passable by definition and
cannot be displaced by the filter. Proven analytically + empirically
(1,525/1,525 banded rows byte-identical pre→post) + SHIP-TIME gate
(`s34_band_diff.py`: CHANGED=0, LOST=0, GAINED=287 = exact
prediction, per-company distribution identical). Production:
export #42 folded it; e2e audit 54→53 anomalies (joyson out, nothing
in), bundle 10,165×174, banded 1,525→1,812, 0 violations.

**The verdict (the S27 question, answered):** STAY precision-first;
role-family bucketing REJECTED on measured misattribution evidence
(the crude-family yield 64 rows / guarded variant 42 rows — samples
are wrong bands: Key Account Manager ← 4-filing director pool,
Failure Analysis Engineer ← SWE pool ×20, SRE ← Mechanical ×5; a
silent wrong band is worse than an auditable blank). The residual
826-row class-A population is structurally unrecoverable, not a bug:
1–2-filing pools (the n≥3 gate is the honesty floor), genuinely
different LCA populations (manager/director comma-phrases), small
US footprints. Future banding capabilities require: measured yield +
misattribution audit + explicit new basis tag — never a silent
loosening. The house-title transform path stays open under a stricter
criterion (KNOWN-translation live evidence + transform-coverage
report + company-aware measurement scripts — the OpenAI 2-row
blind spot class).

**Process artifact (reusable):** the factbase→design→peer-review→
amend→review→rollout→cell-diff-gate loop IS the template for any
future join-semantics change (see SKILL kb). Recorded residuals for
S35+: 32 non-US rows carry bands (spec decision), exporter re-bands
from CSV title vs finish from detail title (seam, 1 observed drift).

## D-S35-1 — The A-prime country gate: foreign + non-remote = noise (2026-10-14)

**Decision (USER product call, this session):** "if it is global but
non-remote it is noise but otherwise it is quite useful" — the
country-evidence-gap question (S34's open design round) resolved as
Option-A-with-remote-exemption. The CSV `country` column
(locations-derived, D-S28-1) is EXCLUSION evidence when the row is
not remote-friendly; foreign+remote rows are signal and stay.

**Measured rollout (behind the s35_gate_diff ship gate):** 2,087
foreign-non-remote rows dropped (26.1% of the pre-gate 10,165→ the
mislabel rate sampled 0/30; 100% on non_cn boards), 88
remote-foreign kept, 3,153 US-variant spellings canonicalized,
bundle 10,165 → 8,082 (later 8,088 with the day's gj REALs). GATE:
LOST/CHANGED/GAINED all exactly attributed, cell-changes 0. The v1
design's 2,652/180 numbers were a case-sensitivity bug (the exact
class the design claimed to fix) — caught by the round-1 review;
**never measure country classes case-sensitively**.

**Mechanism:** row-level filter in `refresh_one` AFTER assembly,
BEFORE re-derive/banding, own stat (gate_dropped; ghosts semantics
untouched; state untouched — the gate is a VIEW decision,
re-loosening = re-export). Per-label export manifests
(`{label}_us_fulltime.export.json`) = the ONE source of truth the
e2e audit and drift auditor consume (stdout-only stats were the S34
blind-spot class). h1b bands on foreign rows: 0 exist today; spec
note added.

*Revisit if:* the user wants a global-remote view separate from the
US-anchored one (the state retains everything; a second gate class
is an export-time switch).

## D-S35-2 — Durable drift alerting (GitHub issues) for unhealable drift (2026-10-14)

**Decision (USER directive):** "alerting in place for any expected
vs. actual drift that cannot self-correct — important for the
robustness of the whole process". The gap was validated LIVE the same
day: LI #7's otterai failed both the initial pass AND the deferred
retry (429 wall) — the red run scrolled away with the next green
run; Board Watch #126/#127's niu failed on a Sanity CMS engine
migration (the Jobs type emptied — board moved to page-embedded
HTML). Nothing durable tracked either.

**Design (2 sub-agent review rounds, FINAL-APPROVE):** `drift_alert.py`
runs post-export pre-checkpoint in csv-export.yml: classes
board-fail-streak (≥2 consecutive failed verdicts from the NEW
per-run `{label}.runs.jsonl` ledger — WATCH_RESULTS_JSON was
GITHUB_ENV-only), row-collapse (<40% of 7d-max AND ≥3 lost),
row-zero, window-decline (−50% over 4 weeks — the slow-collapse
blind spot), stale-board (state last_seen > cadence×2, never-yielded
exempt), unexported-drift (manifest identity). Baseline =
append-only series in `board_watch/drift_baseline.json`
(**mirror-safe path** — logs/ gets wiped by the forward rsync; a
same-day downsert would hide a collapse — append-only, never
upsert). Sink: GitHub issues (needs `issues: write`), one per
(class × label), comment on recurrence, auto-close on heal.
Fail-loudly if the sink breaks. **18 tests.**

**The two round-2 blockers (B1/B2):** new lane-committed artifacts
MUST join the checkpoint RESCUE sets (runs.jsonl in all 6 lane
globs; baseline+manifests in csv-export's /tmp rescue) — reset
--hard silently discards unrescued appends after the first commit.
First live run (export #44): 284 watches, 0 findings, sink armed.

*Revisit if:* issue volume becomes noise (calibrate thresholds after
2 weeks of ledger history; niu is the first live streak candidate).

## D-S35-3 — The layered aggregator strategy (sibling absorbed) + gj catch-all tiered (2026-10-14)

**Decision (USER directive):** exhaust sources for non-direct
companies — the sibling's layered strategy applied + gj "as far as
you can" through the non-deterministic results.

**Layers (L0 own-board 153 / L1 LinkedIn-guest 59 / L2 NEW remote-API
sweep 59 / L3 gj catch-all 13):**
- **L2 `custom:rasweep:{key}`** (remoteok/jobicy/remotive/arbeitnow —
  free, zero credits): contracts DERIVED from LICOMPANY_CONTRACTS
  (same keys = same-entity owner rule; li_variants are the
  aggregator name-strings). Exact-variant matching ONLY (round-1
  P0-5: the probe's "TDengine hit" was an "Engine" substring false
  positive — corrected measured yield: ZERO US-geo rows; the layer
  is free closure coverage + future-posting catch, re-probed weekly
  for 4 HTTP requests). Fail-soft per source; ALL dead raises.
- **L3 gj tiering** (33-company gap probe, ~34 credits, transport
  validated on Renogy): 2 monthly REAL (centurygames — 1 row via the
  new (title,company,via) mirror-dupe collapse; skyworth — 5 rows),
  5 quarterly NOISE-WALL (baseus/lianlian/notta/timekettle/xgimi),
  26 parked honest-zeros. **torras EXCLUDED — "Oliva Torras USA" is
  a different entity (entity verification is now a wire-recipe
  step).** Budget ~21 cr/mo → >19 months runway. Cadence = the
  rid-union accumulator (the non-determinism strategy).
- **Bundle companyKey** (uid STABLE — persisted marks/filters key by
  id; companyKey is the additive grouping dimension; jackery =
  the first live multi-source company).
- Roster 218 → 284 (59 ra + 7 gj); 3 new lanes (ra weekly, gj
  quarterly, gj-monthly folded into dormant); all first runs GREEN.
- CF lane bug fixed en route: it shared the board-watch concurrency
  group (the dispatched full-refresh got cancelled — own group now,
  the S32 #98 lesson repeated).

*Revisit if:* L2 yield stays zero after a quarter (retire to
monthly), or firecrawl budget pressure (the quarterly class is the
first trim).

---

## D-S36-1 — The role-campaign architecture: role-keyed envelope, engine census, and the inverted G2 (2026-10-15)

**Context**: the S36 campaign is role-keyed (tech PM) after company/geo/sector
campaigns. Three review rounds (R1 strategy, R2 taxonomy, R3 verify) on
`audit/s36_rolecampaign/DESIGN-S36.md` (v2.1 FINAL-APPROVED).

**Decisions**:
1. **Separate envelope, no watch state** — the role inventory lives in
   `ingest/data/roles/` + a UI bundle surface; the `*_us_fulltime`
   watch-label convention stays company-keyed and untouched (R1 Q3:
   query-replace cadence doesn't fit the newposts incremental machinery).
2. **Engine order from the measured census**: free keyed tier (Adzuna
   244K / Jooble 48K / jobspy-Indeed) = volume floor; Google-Jobs =
   differentiator (JD inline); LinkedIn-guest = depth (JD-less,
   politeness-capped); free keyless (WWR/HN/trio) = closure; remotive
   DEAD (retired — same decision pending for the ra lane's remotive leg).
3. **G2 inverted: tech-evidence-REQUIRED, roster-neutral** — the roster
   carries zero sector fields and includes Haidilao/PopMart/SHEIN; company
   membership is NOT tech evidence. Evidence chain: division-allowlist >
   JD strong-markers > pending-review flag. **Policy**: retail/CPG PM
   noise filtered; fintech/bank PMs kept (tech-adjacent).
4. **G3 is a recoverable review bucket** (pure-grocery seed only, grown
   from triage) — never a silent delete; Walmart Global Tech / Target
   Roundel / Kroger 84.51°-class divisions admitted via the allowlist.
5. **D-S35-1 semantics extend to the role envelope**: remote-foreign =
   signal (kept, `us_status=remote`); the usgate consumes the A-prime
   country normalizer (a second manifest-driven consumer — no
   re-implementation).
6. Seniority = `categorize.classify_tier` + a documented PM overlay
   (director+/senior/mid/junior; GPM→senior, GM→director+, numerals
   pinned) — no silent fork of `experience_level` semantics.

**Triggers**: owner S36 directive (role campaign); R1 P0-1 (fabricated
G2 premise); R2 P0-1..P0-4 (taxonomy contract defects, corpus-tested
amendments adopted verbatim).
