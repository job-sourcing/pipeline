# S54-B — the FULL collection-universe freshness audit

> Owner directive (2026-12-16): "on collection refresh, what you have
> mentioned seem like a subset of what we previously have covered? also
> if everything has been continuously refreshed by scheduled GHA then
> we don't necessarily have to refresh everything (but do audit
> everything to understand the latest and then decide what we should
> refresh vs. skip)."
>
> Instrument: `scripts/s54_collection_audit.py` (rerun anytime; walks
> every data family). This doc = the 2026-12-16 census + the decisions.

## 1. The verdict model

A collection is **fresh** when its owning lane is continuously
refreshing it — the DATA STAMP and the LANE'S LAST HEALTHY LEG are both
current. Old data with a fresh leg is a **dormant board** (no new
postings — correct, not staleness). Old data with a stale leg is a
**gap**. A **retired label** (state file kept, config entry removed) is
data residue, not a gap.

## 2. The inventory (2026-12-16 census)

| Collection family | Census | Latest stamp | Owning lane (cadence) | Verdict | Decision |
|---|---|---|---|---|---|
| board-watch universe | 309 state files | Dec-16 stamps | board-watch 6-shard daily + li daily + weekly satellites | **279 fresh / 8 quarantined / 5 quarterly / 18 retired-label residue** | **SKIP** — continuously refreshed; the quarantines are the S52 retirement-review class by design |
| role families (pm/dmm/gen/gtm) | 13,490 / 12,855 / 20,000 / 5,136 rows | Dec-16 | pm daily-t1, dmm/gen/gtm weekly sweeps | fresh (gtm run-1) | **SKIP** (gtm re-swept S54-C with the exhaustive cast) |
| JD cache (shards) | 26,875 rows, 80.8MB / 8 shards | Dec-16 | jd-refetch 6/day + Saturday fc_relay | fresh | **SKIP** — the autonomous drain continues |
| workday scrapes | 485 files | Dec-16 | board-watch detail legs | fresh | **SKIP** |
| genai_media industry | — | Dec-16 | industry-sweep (biweekly Fri) | fresh | **SKIP** |
| home_services_us/ba | — | Dec-12 | industry-sweep (weekly Fri) | fresh (next Fri Dec-18) | **SKIP** — on cadence |
| craigslist_home_services | 9,945 rows @ **Oct-26** | Oct-26 | **session-side only** (the S44 IP-reputation doctrine: never a GHA lane) | **STALE 7wk** | **REFRESHED S54-D** — all 30 cities, 8,352 rows, 30/30 ok verdicts, zero 403/captcha |
| ats_directory.db | 36,449 boards | probed Dec-09 | ats-drain (weekly Wed 05:07Z) + chained legs | fresh-ish | **SKIP** — the drain self-chains; snapshot export rides it |
| SMB name pools (cslb/dca/dre/fbn) | manifest Oct-28 | vendor lists | **none — owner-side re-vendor** | aging | **OWNER ITEM** — the re-vendor was due 2026-12-21; needs the sibling-repo vendor sources (not in this sandbox) |
| corpus facet view | 1,108 rows @ Sept-16 | Sept-16 | none (S20-era research artifact) | historical | **SKIP** — a research artifact, not a live collection |
| H-1B LCA extract | — | Oct-02 | h1b-extract (dispatch-only) | historical | **SKIP** — research lane, owner-taste |
| ui jobs/desc + csv exports | 8,745 rows | Dec-16 | csv-export 22:17Z + chained | fresh | **SKIP** |

## 3. The dead-lane sweep (the gaps that DID exist — closed S54-A)

| Lane | Symptom | Root cause | Fix | State |
|---|---|---|---|---|
| gj-board-watch | red since Nov-18 (4 weekly runs) | the gjobs adapter took the FIRST firecrawl key only — 17/18 fleet keys at 0 credits while a live key sat at index 6 | the FLEET rotation + the truncated-body shrink ladder | **GREEN** (runs 13/14; renogy 4 rows live) |
| gj-dormant-watch | red since Dec-2 | same single-key bug + firecrawl 500s on 2/4 dormant boards under the credit crunch | rotation shipped; the 2 failing boards ride the fleet credit reset (Dec 22-30: every key's billing period rolls → 1000 credits each) | **rides to green** — documented, the lane is monthly |
| cf-board-watch | red since Dec-8 | amcrest.com/careers > 32KB relay inline cap + the blob retrieval 401s fleet-wide (the kit redesign gap) | amcrest quarantine marker (evidence: direct-mode verified working; the S51 IP law forbids the direct route) | **GREEN** (run 13) |
| li-dormant-watch | "cancelled" Dec-15/16 (2×) | **the 40-min timeout wall** — GitHub marks timeout expiry as "cancelled"; the 39-board LI-guest probe needs ~41+ min | timeout 40 → 90; eveenergy li_variants + the punctuated entity form | re-dispatched on the new wall |
| jd-refetch run 326 | red 06:57Z | the gtm leg ran pre-guard code (the final mirror landed 08:29Z after the run started) — the missing-bundle guard + the landed bundle both live | none needed | **fixed by the S53 close** |

**The S54-A transport discovery underneath it all:** the netlify relay's
32KB inline cap + the fleet-wide blob-retrieval 401 (the 64 sites live on
other netlify accounts — no single PAT reads their blobs) meant every
firecrawl response over 32KB arrived as a prefix CUT MID-STRING, was
json.loads'd, and surfaced as an un-actionable "relay:bad-json". Fixed:
`relay:truncated-body` is now a distinct verdict; the gjobs adapter and
role_sweep `_fc_scrape` shrink with `onlyMainContent` on that verdict
(43KB → 10.6KB, cards intact — live-verified). This ALSO revives the
L3 google-jobs layer for all four role sweeps (~2 of dmm's 12,855 rows
were L3; the layer was quietly dead across families) and de-fakes the
usajobs relay verdicts.

## 4. The standing owner items (not actionable in this sandbox)

1. **The agent-fetch-kit blob redesign** — per-site blob read-back or a
   streaming function; would restore usajobs' relay leg + amcrest +
   the Saturday fc_relay long-page class (needs the netlify PATs).
2. **The SMB vendor re-vendor** (due 2026-12-21) — the cslb/dca/dre/fbn
   name lists; needs the sibling-repo vendor sources.
3. The firecrawl fleet credit crunch self-heals Dec 22-30 (17 keys at 0
   credits with billing periods rolling in that window; 578 credits on
   the one live key today — the weekly lanes' ~10-credit draw is safe).
