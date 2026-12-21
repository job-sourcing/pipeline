# domain-google-jobs-firecrawl.md — the aggregator gap-filler process

> **What this is:** the REUSABLE, productized process for covering
> companies whose US postings live ONLY on niche aggregators (the
> "Renogy class"). Proven end-to-end S33 (2026-10-13): adapter,
> contracts, weekly lane, monthly dormant probes, tests, live GHA run.
> **The goal was never one Renogy — it is this recipe.**

## 1. When a company fits this path (the decision tree)

Wire a `custom:gjobs:{key}` board when ALL of these hold:

1. **Zero LinkedIn-guest cards** — measured via the licompany dormant
   lane (the f_C feed returns a stub, not blocked) OR a one-off probe.
2. **No own job board** — the census probe found no reachable board
   (census `board_url` empty / parked / dead).
3. **Google Jobs serves real cards for the company query** — probe
   below; at least one card whose company-string matches the company.
4. **Budget justifies it** — 1 firecrawl credit per company-run
   (weekly if live, monthly if dormant-probe).

If (3) fails with a NOISE WALL (cards exist but none match the
company), the company is **dormant on aggregators too** → wire a
monthly `gj_dormant` probe (0→k flip detection) or park honestly.
Govee (23 noise cards) and VAVA (86 homonym cards) are the measured
examples — zero everywhere is a VERDICT, not a failure.

## 2. The probe recipe (2 scrapes, ~2 credits)

```bash
python3 audit/s33_gj/probe2_locale.py "Company Name"   # 1 credit
```

- URL: `google.com/search?q={Company}+jobs+USA&ibp=htl;jobs&hl=en&gl=us`
- firecrawl v2, `formats: ["markdown"]`, `waitFor: 4000`,
  `onlyMainContent: false`.
- Read the output table: `[card-company] title | loc | via SOURCE`.
- **Evidence to pin:** every distinct card company-string for the
  REAL entity (multi-entity companies serve several — JinkoSolar has
  4: "JinkoSolar", "JINKO SOLAR U.S. INDUSTRIES, Inc.", …).

### Measured facts that shape the design (2026-10-13)

| Fact | Consequence |
|---|---|
| Direct requests/curl_cffi → cardless JS shell | firecrawl is the ONLY tier; no ladder |
| firecrawl egress locale varies PER REQUEST (EN + FR in one run) | `hl=en&gl=us` mandatory + locale-tolerant parser |
| Two card shapes: v2 expanded / v1 compact (\xa0·\xa0) | parse BOTH; dedupe on (title, loc, via) |
| JD is INLINE after the card's compact double-print | 1 credit = whole board incl. JD; detail = cache hit |
| Thin companies get NOISE walls (related-jobs) | exact-match g_variants guard is the identity defense |
| Apply links are Google-redirect tokens (unstable) | row URL = a stable per-title search URL |
| Cards carry RELATIVE ages only | age→ISO→ standard postedOn label machinery |

## 3. The wire recipe (per company, ~30 min)

1. **Contract** — add to `GJOBS_CONTRACTS` (site_boards.py):
   `{"company", "query" ("X jobs USA"), "g_variants": [<exact
   lowercase card company-strings>]}`. Key MUST equal the licompany
   contract key when one exists (the same-entity owner rule).
2. **Config** — `ingest/data/board_watch/config.json`:
   `{"label": "{key}_gj_us", "board": "custom:gjobs:{key}",
   "company", "country": "United States", "tags": ["gj"]
   | ["gj_dormant"], "skip_li_corroboration": true}`.
3. **Tests** — pin the variants exactly (see
   `test_jinko_multi_entity_variants_pinned_exactly`), a noise-wall
   honest-zero case, and bump the roster pin.
4. **Local verify** — `WATCH_ONLY_TAGS=gj python3
   scripts/gha_board_watch.py` (REAL driver, ~1 credit/company);
   check state + newposts have JDs before dispatching.
5. **Dispatch** — mirror-sync, then workflow_dispatch
   gj-board-watch.yml. The weekly cron (Wed 10:25Z) takes over.

## 4. Budget discipline

- ~460 credits at S33 open; ~9 cr/wk total (4 gj + ~3 CF lane + ~2
  slack) ≈ 1 year runway. Dormant probes are MONTHLY (2 cr/month).
- ONE scrape per company-run is a HARD invariant: `_GJ_TTL=6h`
  outlives any run; list + all detail enrichments = 1 credit.
- If credits tighten: drop dormant probes first, then weekly→biweekly.

## 5. Failure modes (live-observed)

| Symptom | Meaning | Action |
|---|---|---|
| `success=false` / HTTP 500 from firecrawl | transient API error | driver's deferred-retry pass (120s) heals |
| cardless page < 3KB | consent/shell or render failure | complete=False — retryable, never terminal |
| 0 variant matches + noise cards | honest dormant zero | nothing (the verdict); or check entity strings |
| sudden 0 cards where rows existed | query drift or shape change | re-probe; re-pin anchors/variants |
| localized fields (À plein temps) | hl=en failed on that egress | fields ship blank (honest); anchors still parse |

## 6. The honest-zero asymmetry (vs licompany)

licompany: scoped LinkedIn feed has NO noise class → cards-but-no-
match = ValueError (wrong entity). gjobs: Google ALWAYS serves
related-jobs noise → cards-but-no-match = the NORMAL dormant state →
COMPLETE 0 rows. This asymmetry is deliberate and documented in both
adapters — do not "fix" it into symmetry.
