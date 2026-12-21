# distillations-s32 — the LinkedIn-guest company-surface know-how

> Generalized from S32 (2026-10-12). Recurring reference for any
> future agent touching LinkedIn (or any auth-walled aggregator with a
> guest surface), rate-limited hosts, or "the census says X-only"
> labels. Evidence: `audit/s32_li/` (12 probe scripts + JSONs),
> `audit/s32_strategy.md`, `audit/s32_review_findings.md`.

## S32-1. The guest-surface layering (what works vs what walls)

LinkedIn surfaces, measured repeatedly (S8→S32):
| Surface | Status | Notes |
|---|---|---|
| `jobs-guest/jobs/api/seeMoreJobPostings/search` (keyword) | ✅ alive | fuzzy; ~10 cards/page; true-offset `start`; ~500/query ceiling |
| **same endpoint + `f_C={urn}`** | ✅ **alive (S32 discovery)** | company-SCOPED feed; the main-SPA f_C is authwalled — the guest variant is not. Never assume facet parity between SPA and guest endpoints: PROBE the guest variant of any "authwalled" facet |
| `jobs-guest/api/typeaheadHits?query=X&type=company` | ✅ alive | **the no-auth URN discovery verb**; returns `[{id, displayName}]`, exact + fuzzy hits — exact-normalized-name selection ONLY (substring auto-picks pulled VavaCars / XGIMI-India / SIDER-steel / Fireworks-AI traps) |
| `jobs-guest/jobs/api/jobPosting/{id}` (detail) | ✅ alive | JD in `show-more-less-html__markup`; applicants in `num-applicants__caption` (authoritative); work-mode only by JD-text scan (weak) |
| `/jobs/{slug}-jobs` slug pages | ✅ 200 but USELESS | FUZZY keyword pages, not company-scoped (trinasolar-jobs → Trinity Solar) |
| MAIN SPA `/jobs/search/` (+f_C) | ❌ authwall | 200 + "Sign in" CTA; plain/stealth/ZenRows all wall |
| `facetCurrentCompany={id}` in detail HTML | ⚠️ unreliable | sometimes present (EVgo), usually not (VeSync) — never a discovery mechanism, typeahead is |

**The `f_C`-drop masquerade (P0-class bug):** a dropped/None/empty
f_C param does NOT error — the endpoint silently serves the GLOBAL US
feed (100 rows of Chipotle/Home Depot) under whatever the caller
thinks it asked for. ANY company-scoped fetch must hard-assert the
facet param is present and validate that returned rows actually
belong to the expected entity (exact card-string match; >0 cards + 0
matches = raise). This generalizes: **a scoped-API param that fails
open to "everything" is a data-poisoning bug, not an error.**

## S32-2. Response-shape discrimination (the stop-condition matrix)

Guest search pages come in exactly these shapes (f_C feeds and
keyword feeds alike):
| Shape | Meaning | Action |
|---|---|---|
| 200, >0 cards | data | advance `start` by cards RECEIVED; ~1s pause |
| 200, 0 cards, body <100B, no card chrome | **stub = genuine end** (also the 0-posting verdict at page 0) | stop, complete |
| 200, 0 cards, any other body | **blocked_empty** (soft wall) | complete=False / retryable — NEVER terminal, never "company gone" |
| 302 → authwall / 429 / 403 | the wall | fail loudly (page-0 429 may backoff-retry once: the burst limit is real) |
| 200, >0 cards, zero entity-matches | wrong/renamed entity | raise |

Check signatures BEFORE concluding: size+content signature, never
`if not cards: break` (the anti-pattern that made probe7/9's own
evidence ambiguous — the probes that GENERATED the doctrine must
themselves apply it).

## S32-3. Rate economics (measured, both egresses)

- Sandbox HK: ~800 requests/day before 429 (measured 2026-10-12; the
  S-era ~1-2k/IP/24h intel is roughly right, err low).
- GHA Azure: **~250-300 requests per RUN-IP** tripped 429 on the
  day-one burst (~300 = 18 list walks + ~214 details). Runner pool
  IPs are ephemeral AND shared — other tenants' LinkedIn traffic can
  pre-burn your IP; mitigation is fail-loudly + fresh IP next run,
  not volume tuning.
- Steady-state math wins: a company-scoped watch needs ~2-4
  list + ~5-10 detail requests per board per day. 18 boards ≈
  80-150/day — safe on one run-IP; the fleet (86 sites) would make
  it ~86× — port only when a lane outgrows GHA (deferred twice now,
  by measurement both times).
- Politeness posture that held: serial boards (the driver's
  for-loop), 1s page pauses, 10-page caps, page-0-only 429
  backoff-retry (45s, once).

## S32-4. "X-only" census labels are assumptions — measure them

The census said "~40 LinkedIn-only companies". Measured: only 21/68
had ANY live US LinkedIn postings; 47 had zero GLOBALLY (dormant
hiring: LCA filings are trailing evidence; agency-mediated or
retail-level hiring doesn't post on LinkedIn at all). The honest
treatment: a **dormant-liveness lane** (1 request/company/week —
the cheapest possible re-probe; a 0→k flip feeds the normal
diff/digest machinery, promotion = tag removal with state
continuity) instead of either wiring 0-row boards daily or parking
them with stale labels. Generalizes to any "the source is X"
census claim: probe the source's per-entity surface before wiring.

## S32-5. Aggregator verdict (recurring decision frame)

For company-scoped collection at $0: LinkedIn-guest (f_C) is the
strongest free surface — company-scoped, dated, JD-bearing, no auth,
no stealth. But it is a **walled subset, not an oracle**: companies
that don't post there are invisible (69% of our tail!), and
cross-posted-only-elsewhere niches (Renogy via Trabajo.org) are
missed. The meta-aggregator that catches both is Google Jobs (via a
JS-rendering scrape, ~1 credit/company-query, homonym-prone) — a
weekly watchlist sweep, NOT a daily lane. Paid aggregators
(Coresignal = the only one with LinkedIn depth) stay on the shelf
unless the free lane degrades. Decision rule: **measure what the
free lane misses BEFORE buying the gap-filler.**

## S32-6. Ops lessons (recurring patterns)

1. **The variant guard's owner semantics:** code-side contracts must
   claim entity names under the WATCH label that references them
   (self-agreement), not under a synthetic owner — else every board
   self-collides. Cross-claims (contract vs a DIFFERENT watch) must
   still fail at config load, both directions.
2. **The guard caught two contract typos at first run** ("apture"
   missing a u; "grubmarket inc" missing the period). Evidence-pinned
   exact strings + a hard-fail mismatch guard = the typo detector
   you didn't know you needed. Never soften that guard to a warning.
3. **A dedicated workflow per rate-limit domain** (li-board-watch vs
   the main chain): one external rate limit is a CORRELATED failure
   across all its boards — isolating the lane preserves the main
   chain's chained exports (the #98 lesson, now structural).
4. **Mirror-sync gaps:** a workflow file created directly in the
   mirror (not the archive) gets DELETED by the next sync (rsync
   --delete). Rule: the archive is the only source of truth — create
   every runtime file there first, sync after. (url-egress-probe.yml
   had to be resurrected from git history.)
5. **Private-repo cron residue:** after migrating runtime to the org
   repo, DISABLE the private copies via API (files stay for the
   mirror; enablement is per-repo). A stale private watchdog failing
   daily = billing noise + confusion.
6. **Transient-transport retries belong in the transport layer** (all
   consumers benefit), keyed on 5xx/429 only — permanent 4xx fails
   fast. One Netlify 503 had failed an entire 153-board run.
