# D-S32-1 — The LinkedIn-Guest Front + Aggregator Strategy (the tail coverage decision)

> Session S32 (2026-10-12). The user directive: go as far as possible on the
> LinkedIn guest API; RCA why raw sources are missing for the tail; check the
> sibling repos for more advanced aggregator tech; form the best strategy
> (LinkedIn vs alternatives; how many companies we can cover; stealth/IP
> question). North star: **stress-testing the overall job sourcing pipeline**
> — the tail is the probe, the pipeline is the patient.

---

## 1. What was measured today (all live-probed, evidence in `audit/s32_li/`)

| Fact | Probe | Evidence |
|---|---|---|
| Guest search endpoint alive, no auth, curl_cffi chrome131 | ~550 requests today from ONE HK sandbox IP, 0×429/403 | probe1–11 |
| **`f_C` company facet WORKS on the guest endpoint** (never probed before S32; the MAIN SPA variant is authwalled) | `f_C=696485` (Trina) → exactly Trina's US postings; `f_C=1035` → all-Microsoft | probe3 |
| **URN discovery without auth: `jobs-guest/api/typeaheadHits?query=X&type=company`** returns JSON `[{id, displayName}]` | VeSync=3374179, Temu=90534028, HeyGen=82350899, MINISO USA=18219383, Govee=82532514 | probe6/7 |
| Detail pages: company URN sometimes rides in `facetCurrentCompany=` (unreliable); typeahead is the discovery verb | EVgo detail had it, VeSync detail didn't | probe6 |
| **Slug-based `jobs/{slug}-jobs` pages are FUZZY keyword pages, NOT company-scoped** (trinasolar-jobs → 60× Trinity Solar) | probe3/8 |
| f_C feeds: ~10 cards/page, `start` true offset, 26-byte chromeless stub = genuine end-of-serving (S9 doctrine holds on f_C feeds) | 80-request burst: 80×200, 42 stubs = legitimate ends | probe11 |
| Keyword search alone is fuzzy and under-counts (11/44 vs f_C 21/68) — exact card-string matching mandatory (S15/S17 doctrine) | probe5 vs probe9 |
| **GHA-Azure egress: 200 on all 3 guest endpoints** (search+f_C, typeahead, detail) — production transport = free GHA minutes, no fleet needed at current scale | url-egress-probe run #2 | GHA logs |
| Soft-block ceiling ~1–2k req/IP/24h (S-era intel, still consistent — 550+ today, no block) | probe11 |
| Multi-entity companies need entity aggregation (VeSync/EU/CN; JinkoSolar Co./Europe/Indo-Pacific; Renogy/X/Europe) + exact-name entity pick + homonym exclusion | probe9 |
| Homonym traps on this surface: Firework≠Fireworks AI (52→2 real rows), Onyx(Danswer)≠Onyx RIP, VAVA(Sunvalley)≠VaVa Virtual Assistants, Govee≠Govee.pk | probe9 + probe10 |

## 2. The RCA — why the tail has no raw source data (ANSWERED)

Census tail = 176 unwired companies; the "LinkedIn-only" class (~68 with
plausible US intent) splits by MEASUREMENT (probe9, all entities probed):

1. **~21/68 (31%) have live US postings on LinkedIn guest** (~198 rows):
   VeSync 28, Temu 28, Otter.ai 26, HeyGen 9, HeyTea 9, UniUni 8,
   PhoenixAI/StarRocks 7, OpusClip 5, Wyze 3, Renpho 3, Shokz 2, Zepp 2,
   Firework 2, + singles (GrubMarket, Olight, Aputure, Creality, Mixue,
   GPTZero, Century Games*, MINISO USA*…). For THESE the label was right.
2. **~47/68 (69%) have ZERO LinkedIn postings — globally, not just US**
   (Govee, Renogy, JinkoSolar, VAVA, EVE, Jackery, Bluetti, Zendure, Dreo,
   Baseus, Anycubic, Elegoo, XGIMI, Moondrop, Sharge, Aqara, SwitchBot,
   XTransfer, LianLian, Skyworth, TigerGraph, TDengine, Databend,
   LlamaIndex, GPTZero-class thin startups…). Cross-checks:
   - Indeed (firecrawl, Govee): fuzzy garbage, no real postings.
   - Own board: S31 census-probed negative (Jackery: 219-page sitemap, zero
     careers page; Renogy: parked; Govee: no board).
   - **Conclusion: no live public hiring surface AT ALL.** The census LCA
     signals (EVE 75 rows, VAVA 33, JinkoSolar active) are *trailing*
     evidence — filed-when-hired, not hiring-now. Agency-mediated or
     dormant. RCA verdict: **the tail is mostly dormant, not blocked.**
3. **The exceptions — postings exist but NOT on LinkedIn**: Renogy posts
   via Trabajo.org (surfaced by Google Jobs: "Technical Support Engineer ·
   Renogy · Ontario, CA · via Trabajo.org"); Renogy LinkedIn = 0. LinkedIn
   is a walled subset of the market, not a superset.

## 3. Is LinkedIn the best aggregator? (the even-bigger question)

| Surface | Coverage of our tail | Cost/auth | Verdict |
|---|---|---|---|
| **LinkedIn guest (f_C)** | 21/68, company-scoped, dates + JD + applicant counts + req-ids | free, no auth, no stealth needed at current scale | **THE primary tail collector** — no competitor at $0 |
| **Google Jobs (via firecrawl scrape)** | meta-aggregator (indexes own boards + LinkedIn + Indeed + Trabajo.org-class niches) — found Renogy where LinkedIn had 0; caught the VAVA homonym trap | ~1 credit/company-query; client-rendered widget (waitFor 3–4s); needs exact-entity discipline | **The gap-filler sweep** — weekly watchlist cadence, ~15–20 cr/wk |
| Indeed (guest/firecrawl) | retail/warehouse-class hiring (the consumer-brand cohort) | CF-walled; degraded from datacenter; firecrawl-able | secondary; spot-use only |
| JobSpy | Indeed ✅, Google 429-intermittent, Glassdoor/Zip 403 | free | already integrated; keep |
| Glassdoor / JSearch | dead / dead | — | prune (matches survey R3) |
| Coresignal / Techmap / TheirStack | LinkedIn depth (Coresignal 399M) | $49+/mo | **shelf only** — the free lane is measured-sufficient; methodology verdict stands |

**LinkedIn blind spots, measured:** (a) companies that don't post there
(69% of our tail), (b) cross-posted-only-elsewhere niches (Renogy/Trabajo),
(c) fuzzy keyword noise on generic queries (f_C fixes this — the S32 find).
**LinkedIn is the best free aggregator for company-scoped collection; it is
NOT a complete market oracle.** The architecture answer is a layered one.

## 4. The sibling-repo check (what's more advanced)

Full survey: `audit/s32_sibling_tech_survey.md` (s32-a). Headlines:
- **The canon repo's 91-site Netlify WORKER FLEET** (86 live, per-domain
  rate scheduler, target-vs-platform cooldowns, batch lane) is the single
  biggest capability the main repo lacks (93 keys owned, 6 sites deployed,
  no fleet rung in `transport.py`). It is the designated SCALE LEVER.
- Niche-vertical budgeted sweeps (hitmarker sitemap+details 750/day,
  workwithindies RSS, gamesjobsdirect SSR) — the per-source budget
  discipline is canon-ahead; the sitemap+JSON-LD pattern generalizes.
- `custom:googlecareers` / `ats:avature` / `ats:phenomsitemap` adapter
  kinds exist canon-side only (candidates for future census waves).
- Job-ops Levenshtein cross-source dedup: recommended, never ported.
- The LinkedIn guest client + corroborate machinery: byte-identical both
  sides (jsr-led).

## 5. THE STRATEGY (the decision)

**Layer 0 — wire `ats:licompany` pseudo-boards (the S32 implementation).**
A new adapter kind in `site_boards.py`: per-company config = {display name,
typeahead URN, exact card-company strings (li_variants), entity aliases
(EU/CN/US variants worth including), geo scope}. Verbs: typeahead→URN
(cached in config, re-resolved if feed empty), f_C feed pages (stub=end,
empty-200=blocked_empty retry doctrine), detail fetch (reuse the
linkedin_guest machinery: JD, work-mode, applicants, posted-time-ago).
~20 wires on the daily GHA watch (Azure egress — measured 200; ~4 requests
per board = ~80 req/day ≈ 5–8% of one IP's soft-block budget). Honest
dedup: `job_key` + URN id. Homonym defense: exact displayName match +
manual exclusion list (Fireworks AI, Onyx RIP, VaVa Virtual Assistants).

**Layer 1 — the dormant-tail re-probe loop (the cheapest census instrument
ever built).** For the 47 zero-companies: one f_C request per company per
week detects the moment they START posting (0→k rows). No detail cost, no
keyword noise. This replaces the stale "LinkedIn-only" census label with a
measured liveness signal. Park them honestly as `dormant-linkedin`.

**Layer 2 — Google-Jobs gap-filler sweep (weekly, firecrawl, budgeted).**
A small watchlist (companies with trailing LCA signal + zero LinkedIn:
Govee, VAVA, EVE, JinkoSolar, Renogy, Jackery…) swept weekly via the jobs
vertical. ~15–20 credits/week ≈ 6 months runway on the ~470 balance.
Catches the Trabajo.org-class stragglers. DEFER the build if credits get
tight — the value is concentrated in a handful of companies.

**Layer 3 — the scale ladder (contingency, not current need).**
Current load: ~80 LinkedIn req/day on GHA = trivial. If the lane grows
(census waves, more companies, 429s appear): (a) split across GHA runners
(every leg = fresh Azure IP), (b) port canon's fleet_transport into
`transport.py` (86 sites ≈ 86× the per-IP ceiling ≈ 170k req/day theoretical),
(c) firecrawl for anything CF-hard. The fleet port is the pre-planned
answer to the user's "netlify can help scale" — validated by the survey,
deliberately deferred until the load curve demands it (D-S31-1 posture).

**The stress-test framing (north star):** this wave stress-tests exactly
what the pipeline needs for ANY new source class: a discovery verb
(typeahead), a scoped collection verb (f_C), an honesty doctrine (stub vs
blocked vs empty), a rate budget, a transport decision (measured per
egress), and a homonym defense. The pipeline passed: the adapter-wave
machinery (S31's contracts + watch driver + weekly tags) extends to a
non-ATS source class with zero new infrastructure. That is the pipeline
answer the user is stress-testing for.

## 6. What we deliberately do NOT do

- No stealth/patchright for LinkedIn (guest needs none — measured).
- No paid aggregator (Coresignal/Techmap) — the free lane is
  measured-sufficient for the tail's live portion.
- No fleet port now — GHA egress is 200-verified with 20× headroom.
- No LinkedIn account/ToS surface — guest-only, no auth, no personal data
  beyond public postings (the user's ToS posture: guest = no account risk).

---

## 7. POST-REVIEW AMENDMENTS (s32-r peer-review incorporated, 2026-10-12)

The review (`audit/s32_review_findings.md`, NO-GO-as-specified →
GO-with-amendments) corrected these before implementation:

1. **Roster reconciliation (P0-1):** EcoFlow, MINISO (US) and
   CelerData/StarRocks are ALREADY wired (ecoflowus / minisous /
   celerdata watches) — excluded from the LinkedIn wire list. The
   variant guard now claims code-side contracts under the referencing
   watch's label (self-agreement, not self-collision) and cross-fails
   loudly against any other owner.
2. **f_C-drop masquerade (P0-2):** a None/empty URN silently serves
   the GLOBAL US feed under the company's name (measured, probe6) —
   the adapter hard-asserts the URN and a page with cards but zero
   li_variant matches RAISES (the Onyx-RIP/LeSportsac card shape
   proves f_C feeds don't guarantee card-company == entity).
3. **Signature-based stop conditions (P0-3):** stub (<100B, no card
   chrome) = end (also the dormant-zero verdict); 0-cards-other-shape
   = blocked_empty, complete=False, retryable never terminal; short
   page = tail; HTTP != 200 raises. meta.complete is NEVER hardcoded
   True — 16 of 18 cohort boards sit below the ≥10-row EMPTY-LIST
   ANOMALY guard, so the adapter's honesty IS the safety net.
4. **No runtime URN re-resolution (P0-4):** alert-first, never
   auto-swap; a stub day is churn, not staleness.
5. **Honest counts (P2-1):** ~141 real US rows (the raw 198 included
   ~57 homonym rows: Fireworks AI 50, Wyzer 6, LeSportsac 1).
6. **Grammar (P1-4):** `custom:licompany:{key}` (not ats:) — zero
   grammar edit, honest namespace (aggregator, not ATS).
7. **Budget framing (Q6):** per-RUN-IP (Azure pools are ephemeral and
   shared), not per-day accumulation; steady state ~80-150 req/run.
   Day-one detail drain bounded by DETAILS_MAX/leg.
8. **30-day recall bound (P2-3, accepted):** f_TPR=r2592000 — a
   gone-mark means "left the 30d serving window", matching the
   corroborate index doctrine.
