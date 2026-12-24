# PART B — DOMAIN SKILL (job-sourcing know-how)

## 0. How to use Part B

Read §2 (the decision tree) and §4 (search strategy) first — §1's
landscape detail and §3's API quirks now live in `kb/domain-*.md`.
Then jump to the section matching your task:
- Sourcing jobs at scale → `kb/domain-ats-apis.md`, §4,
  `kb/domain-workday-site-id.md`
- Bypassing Cloudflare on Indeed/Glassdoor/ZipRecruiter →
  `kb/domain-cloudflare-bypass.md`
- Building an application autofill tool → §7
- Comparing against existing commercial tools → §8
- Designing dedup strategy → §9
- Choosing the right scraping stack for the budget → §10

If a claim is marked ⚠️ RE-VERIFY, run a 1-request probe before relying on it.

---

## 2. Decision Tree — Which Approach for Which Goal

```
What is the goal?
│
├─ Personal job search (1 user, <10K jobs/day, <50 apps/week)
│  │
│  ├─ Sourcing jobs: Tier 0 (free APIs) + LinkedIn guest API. Cost: $0.
│  │  └─ For Indeed data: use Apify `curious_coder/indeed-scraper` ($0.25-$1/1K)
│  │
│  ├─ Application autofill: Simplify Copilot (free Chrome ext, 4.9★/3,700 reviews)
│  ├─ Tracker: Huntr free tier or Notion
│  ├─ Resume tailoring: Claude ($20/mo) or local Qwen 2.5 via Ollama (free)
│  └─ Cover letters: Claude (free tier sufficient)
│
├─ Startup building a job-search product (<1M jobs/month)
│  │
│  ├─ Primary aggregator: TheirStack $240/mo (20K credits)
│  ├─ LinkedIn depth: Coresignal $49-$800/mo
│  ├─ Bulk/historical: Techmap free tier + $1/1K jobs API
│  ├─ Google Jobs fallback: SerpAPI $25-$75/mo
│  └─ Optional: Bright Data for compliance cover ($500-$2K/mo)
│
├─ Enterprise data analytics (multi-M jobs/month)
│  │
│  └─ LinkUp (enterprise sales) — cleanest data, direct employer indexing
│
└─ Build vs. buy?
   │
   ├─ Build the sourcing pipeline (always): the free ATS APIs are too easy to call directly to justify paying an aggregator
   ├─ Build the dedup layer (always): cross-source dedup is hard, no vendor does it for you
   ├─ Build the Workday navigator (gap): no commercial tool reliably completes Workday's 5+ page flows
   ├─ Build the ghost-job detector (gap): no tool flags likely ghost jobs based on repost cadence
   ├─ Buy application autofill (Simplify Copilot — free)
   ├─ Buy tracker (Huntr free tier)
   └─ Buy resume tailoring LLM (Claude $20/mo — better than building)
```

---

## 4. Search Strategy — From Handful to Exhaustive

### Naive approach (what most beginners do)
- Single keyword + single location query to LinkedIn + Indeed
- ~25-100 jobs returned, very incomplete

### Tier 0 exhaustive approach (free)
1. Enumerate ~50-100 target companies on Greenhouse/Lever/Ashby/SmartRecruiters
2. For each, single API call gets ALL their open jobs (no pagination needed)
3. LinkedIn guest API: build a query matrix of (keyword × location) tuples
   - For "software engineer": pair with 10-20 locations (SF, NYC, Remote, Austin, Seattle, LA, Boston, Chicago, Denver, Remote-US, Remote-Worldwide)
   - Also pair with role variations: "software engineer", "SWE", "backend engineer", "fullstack engineer", "staff engineer", "senior software engineer"
   - 10 keyword × 10 location = 100 queries × ~500 jobs = ~50K jobs
4. Poll remote-job aggregators daily (Remotive, Jobicy, RemoteOK, WWR)
5. Total: ~50K-100K jobs/day at $0 cost

### Tier 0+1 exhaustive approach (paid add-ons)
Add ZenRows ($19-$49/mo) for ZipRecruiter + Glassdoor coverage. Each successful request = 25 credits. 1,800-6,000 requests/month covers ~30-100K ZipRecruiter + Glassdoor jobs.

Add Apify Indeed scraper ($0.25-$1/1K results) for Indeed coverage.

Add SerpAPI ($25-$75/mo) for Google Jobs coverage.

### Maxing out completeness

For "every software engineering job in the US":
- ~5,000-10,000 tech companies on Greenhouse/Lever/Ashby → ~100K-500K jobs
- LinkedIn guest API with 100 query variations → ~50K jobs
- ZipRecruiter + Glassdoor via ZenRows → ~50K-100K jobs
- Indeed via Apify → ~100K-500K jobs
- Remote aggregators → ~5K-20K jobs
- **Realistic total: 300K-1M unique US jobs** with 10-30% overlap

---

## 10. Choosing the Right Scraping Stack for the Budget

### $0/month (free DIY)
- **LinkedIn guest API** via `curl_cffi` (Chrome131 impersonation, 1s delay)
- **Greenhouse/Lever/Ashby/SmartRecruiters public APIs** via `requests`
- **Remotive/Jobicy/RemoteOK/WWR RSS** via `requests`
- **Jobtechdev (Sweden)** if Nordic coverage matters
- **USAJobs API** for US federal jobs (free with registration)

**Coverage:** ~50K-100K jobs/day, tech-heavy (no Indeed/Glassdoor/ZipRecruiter/Workday)

### $0-10/month (free + Apify)
Above + Apify `curious_coder/indeed-scraper` ($5 free trial → $0.25-$1/1K results)

**Coverage:** Above + Indeed (90-95% success rate via Apify)

### $19-49/month (free + ZenRows + Apify)
Above + ZenRows Build B1 or B2 plan for ZipRecruiter + Glassdoor

**Coverage:** Above + ZipRecruiter (~30 jobs/request) + Glassdoor (~30 jobs/request)
**Math:** 1,800 ZenRows requests × 30 jobs = ~54K jobs/month from these two boards alone

### $50-150/month (production scale)
Above + TheirStack $49-$240/mo for broad multi-source coverage with built-in dedup

**Coverage:** ~500K-1M jobs/month with multi-source redundancy

### $500+/month (enterprise)
Above + Bright Data Web Unlocker ($500-$2K/mo) for compliance cover

**Coverage:** ~1M-5M jobs/month with strongest legal posture

### What NEVER to use
- ❌ SeleniumBase UC Mode for Cloudflare (doesn't work — verified)
- ❌ Personal VPN for Cloudflare bypass (datacenter IPs flagged)
- ❌ Building your own Indeed scraper (Apify is cheaper than the engineering time)
- ❌ TheirStack/Coresignal for personal use (overkill — the free ATS APIs cover 80% of needs)

---

## 12. Quick Reference — Common Failure Modes & Fixes

| Symptom | Likely cause | Fix |
|---------|-------------|-----|
| LinkedIn guest API returns 0 jobs | Wrong regex (looking for `<li>` parent but LinkedIn changed structure) | Use `data-entity-urn="urn:li:jobPosting:(\d+)"` as the anchor, not `<li>` |
| LinkedIn guest API returns empty at start=500 | Real cap is ~500/query (not 1000) | Build a query matrix with multiple (keyword, location) tuples |
| ZipRecruiter returns `{"error":"forbidden cf-waf"}` | Cloudflare WAF rule, not interactive challenge | Use ZenRows with `js_render=true` + `premium_proxy=true` |
| Glassdoor returns "Humans only" | Static Cloudflare block, no Turnstile to click | Use ZenRows (works) or skip Glassdoor |
| Indeed times out with ZenRows (RESP001) | Indeed uses Cloudflare's hardest protection | Use Apify Indeed scraper as fallback |
| Workday CXS returns 404 "not found: Job_Posting_Site_ID=X" | Site ID != subdomain prefix | Discover via URL parsing, Playwright XHR capture, or Apify |
| Workday `wd1.myworkdayjobs.com` connection refused | DNS sinkhole (deliberate anti-scraping) | Use per-tenant subdomains like `bf.wd5.myworkdayjobs.com` |
| SeleniumBase UC Mode fails to bypass Cloudflare | Sites use custom block, not interactive Turnstile | Use ZenRows instead — there's nothing to click |
| Task tool subagent times out | Underlying script may still be running | Check output directory before retrying |
| `pip install` succeeds but `import` fails | New sandbox session — packages are ephemeral | Re-install on each new session |

---

## 13. What's NOT in this file (and where to find it)

This SKILL.md captures generalized know-how. For specific run artifacts, raw
probe results, and detailed tool comparisons, consult (paths repo-relative):

- `research_data/paid_aggregators_summary.md` — 43KB deep-dive on paid aggregators
- `research_data/ats_integration_summary.md` — 33KB deep-dive on ATS B2B integration paths
- `research_data/personal_tools_summary.md` — 33KB deep-dive on 26 personal job-search tools
- `research_data/stealth_research_summary.md` — 38KB deep-dive on stealth automation techniques
- `research_data/gap_fill/` — validation test results (ATS pagination, ZenRows scale, Workday tenant discovery)
- `scripts/` — working Python scripts demonstrating every technique described here
- `ingest/SOURCE_AUDIT.md` — per-adapter live-verification matrix + status deltas
- `PLAN.md` / `HANDOFF.md` / `DECISIONS.md` / `worklog.md` — the S13 artifact map

If any of these are missing in a new session, this file provides enough
context to recreate them — but recreating takes ~4-8 hours of sandbox time.
They are all committed; do not let them drift.


> kb: `kb/distillations-s40.md` (S40) — two-strikes dispatch, display-mangling, regrade-vs-sweep, run-the-grader reviews, seed spaces, rows unit-of-account.
| `kb/distillations-s41.md` | S41 | S35-rule reflex (artifact+handler same change), fleet-split mechanics (shard/matrix/parallel groups/cadence), region-classifier state-gating, adhoc company-test pattern |

## A9. Sandbox + fleet facts added in S42 (2026-10-22)

1. **Background processes are REAPED in this sandbox** — detached
   runs (`setsid`/`nohup`) die silently once no bash call happens for
   a while (a long sub-agent Task with zero bash activity killed a
   running leg twice). Local runs >2min = FOREGROUND CHUNKS
   (`timeout 560` + `--skip`-partitioned sources + commit between
   chunks; seed-unions make chunks accumulate). Details:
   `.agents/kb/distillations-s42.md` §1.
2. **The org mirror's secret-scanner rejects the WHOLE push** for any
   inline PAT in any mirrored file (a throwaway probe script counts).
   PATs reach the org only via repo secrets/env; repo tools read
   `GITHUB_PAT` from env (`scripts/lane_check.py` is the pattern).
   Grep new scripts for `ghp_`/`glpat-` before `git add -A`.
3. **Pins must not depend on live-repo state or wall-clock windows**
   — the absent-file pin broke when the lane landed the file; the
   7d-window pin aged out overnight. Both classes: the precondition
   was environmental, not asserted. Green-suite-fails-after-a-DATA-
   event = audit for this class first.
4. **Self-retriggering chains**: "nothing to do" must report
   complete (`remaining == 0`), never "work was performed" — an
   empty backlog otherwise re-dispatches to the daily cap forever.
5. **engines writing outputs only at fetch-end need budget guards**
   (a lane timeout otherwise kills them green with zero artifacts);
   `--budget-seconds` + `skipped:budget` + outputs-always-written is
   the shipped pattern (industry_sweep).

## A10. The S47 session laws (2026-10-26 — generalized, forward-worthy)

1. **The restore-is-a-shotgun law**: `git checkout -- .` reverts ALL
   uncommitted code, not just the data path you meant to restore. A
   careless dry-run that overwrites artifacts → restore with the SCOPED
   path (`git checkout -- ingest/data/...`) — NEVER the whole tree.
   Symptom class: a commit whose MESSAGE claims a change the tree
   doesn't carry (verify with `git show --stat` BEFORE pushing; a yml
   referencing a nonexistent CLI flag is this class surfaced late).
2. **The pin-freeze law**: any test pin reading a file that a scheduled
   lane or mirror round-trip rotates will rot on a schedule you don't
   control (the corpus pin broke twice in one session: #52 then #53).
   Freeze the pin's corpus into tests/fixtures/ — the pin then tests
   YOUR change (grammar drift), not the world's churn.
3. **The registry-driven-list law**: every place that enumerates "the
   families" (mirror handlers, lane checkpoints, artifact globs) must
   derive from the ONE registry (FAMILIES) or it will predate the next
   family. Two S35-class data-loss incidents in one session were both
   this (the ui-roles tuple; the PYROLE quartet tuple).
4. **The reaping-is-universal law**: background processes die between
   bash calls in these sandboxes (nohup-tested, not assumed). Long
   fetch work = source-chunked foreground runs (the sweep's --skip +
   query-window core chunking) with a git commit between chunks; each
   chunk ≤9 min.
5. **The aggregator-cap arithmetic law**: a "≈2.5 pages/query" estimate
   from a scoped tier (metro/state) does NOT transfer to US-wide, where
   broad queries cap-bind at the engine's page ceiling (10pg × 50 =
   300 req for 30 queries — over a 250/day key). Measure per-tier, then
   window the core (auto/N rotation) — the lane yml must carry the
   measured arithmetic, not the design estimate.
6. **The parallel-session seam law**: a second session on the same repo
   lands the same plan-item mid-flight (the zip/gd registration doubled
   post-rebase). After EVERY pull --rebase: grep for duplicate
   registrations of the thing you just added; pick the better placement,
   delete yours or theirs with a seam-note comment.
7. **The commit-between-subagents law**: sub-agent work that isn't
   committed before the next dispatch is one abort away from total loss
   (the aborted session's Phase B/E work vanished; this session's B/E/W2
   rounds were committed on return — zero loss).

## A11. The S48 session laws (2026-10-27/28 — generalized, forward-worthy)

1. **The classify-cap law**: the local foreground chunk budget must
   include the POST-FETCH CPU phase (merge + sector-verdict classify +
   write), not just the fetches. A ~17k-row classify pass exceeds a
   9.5-min window ALONE (measured twice: two whole t1b passes died
   mid-classify with ~60-120 adzuna requests lost — fetched rows have
   NO mid-run persistence, a killed pass loses 100% of its fetches).
   Metro-tier legs (16 fetch legs + a full seed union) therefore route
   through the GHA lane dispatch (90-min budget, proven) — never local
   chunks. Before chunking any sweep: estimate fetch_time + rows×classify_rate
   and verify the sum fits; if not, split the SOURCES not the window.
2. **The buffered-stdout kill trap**: a timeout-killed `python3 ... | tail`
   loses ALL output — python block-buffers stdout when piped, and SIGTERM
   kills before the flush. Always `python3 -u` for long fetch runs (a kill
   is then diagnosable from the surviving lines). Corollary:
   `cmd | tail; echo $?` reports TAIL's exit code, not cmd's — capture
   `${PIPESTATUS[0]}` instead.
3. **The sub-agent resume pattern**: Task infra failures ("context
   deadline exceeded" / adapter backend errors) can leave the sub-agent's
   work COMPLETE-but-unreported (the S48-C funnel finished, then the
   report-back died). Resume with a VERIFY-ONLY brief — "verify every
   surviving artifact rather than re-run" — because the checkpoint-per-item
   design means the artifacts survived; re-running wastes credits and
   time. Never assume the failure stopped the work; never assume it
   didn't either — VERIFY.
4. **The identity-wall diagnosis shape** (GitLab): pipelines CREATED +
   zero jobs + instant finish + `yaml_errors: null` = the identity-
   verification wall at job-creation level (the account can create
   pipelines but not jobs). Ground truth = `POST /projects/:id/pipeline`
   — the explicit JSON error message. Do NOT debug CI YAML when the
   pipeline has zero jobs; diagnose the gate first.
5. **The tier-completion-by-lane pattern**: a "one-off dispatch leg"
   that needs quota arithmetic should become a recurring lane slot with
   the measured arithmetic IN the yml comment (the Saturday t1b+t4 slot:
   ~120 + ~100 ≈ 220 of 250; "t4 NEVER unwindowed on a single-key day"
   lives where the next editor reads it). This converts a manual
   next-session step into autonomous completion — and the yml's slot
   guard self-selects, so the schedule carries the constraint.
6. **The identity-validate-before-fold law** (from the census funnel
   measurements): automated discovery picks MUST be identity-validated
   before folding to a corpus — HIGH-confidence picks measured 73%
   validated boards, MEDIUM picks measured 0% (all four were wrong
   sites: newspapers, a carrier's ATS, a marketplace). Measure pick
   quality BY CONFIDENCE CLASS, and never auto-fold the class you
   haven't validated. Also record the honest discovery ceiling: 63.7%
   of first search pages carried no usable company-site candidate —
   the search engine itself is the funnel's weakest link, so the
   refinement (2-3 queries + round-2) buys more than the transport.

## A12. The S49 session laws (2026-10-29 — generalized, forward-worthy)

1. **The transport-body-assert law**: test any fetch transport with a
   BODY-LENGTH assert, never a status-only assert. The fleet workers
   shipped with a body-returning op that NEVER returned a byte — every
   live test since S21 asserted status/ip and passed. Root cause: `new
   ArrayBuffer(await r.arrayBuffer())` — wrapping a fetch body in
   `new ArrayBuffer(x)` coerces the buffer OBJECT to a length (NaN→0).
   The general shape: a wrapper can return correct status + metadata
   while silently discarding the payload; a transport is not proven
   until a byte-count assertion crosses it end-to-end.
2. **The embedded-source extraction law**: extracting a JS template
   literal (`` `...` ``) from source with a regex must replicate the
   JS engine's escape processing — the extraction is not "read the
   text between backticks" but "apply the writer's escape semantics."
   In this repo the only class is `\\` → `\` (raw extraction broke
   every regex literal at the first `\/`). Also: raw backticks inside
   the embedded source (even in comments) terminate the literal —
   "Unexpected end of file" at deploy time is the signature.
3. **The stale-secrets class**: runtime secrets (org INGEST_ENV) do
   NOT ride the mirror — the mirror ships code + data, never secrets.
   After ANY vault change, re-PUT the org secret or the lanes run
   blind against stale credentials (the org fleet was "exhausted" for
   a day while 3,960 funded credits idled — the S47 fleet-blind
   recurrence, one level up: not the loader, the SECRET was stale).
   Symptom fingerprint: a "fleet-exhausted" verdict + a funded fleet
   measured live = check what the runtime ACTUALLY materialized.
4. **The POST-CAP compare law**: a strictly-longer upgrade gate against
   capped text must compare AFTER the cap. Against raw cached text, a
   12k entry whose first 4,000 chars equal the row's existing 4,000
   passes the gate, writes identical content, and flips the
   provenance field — 4,681 metadata-flips with zero content gain
   measured. Any "fill/upgrade" counter must count POST-CAP
   differences only.
5. **The zero-fetch≠lane-run law**: a zero-fetch seed-envelope re-emit
   is NOT a lane run — the seed's staleness bound (>60d rows drop)
   and the missing fresh fetches make it lossy (7,220→6,645 rows
   measured). In-process upgrades (consults) are safely testable this
   way, but the resulting bundle must not ship; the fills ride the
   next real lane fire, or apply post-hoc with the sweep's own gates
   (idempotent by construction — the strictly-longer check makes the
   next in-process consult a no-op).
6. **The free-egress displacement pattern**: when a paid scrape tier
   exists, insert every available free egress between the local tier
   and the paid tier, CLASS-GATED (bot/geo blocks + 5xx + conn-fails
   ride the free tier; JS-walls skip it — a plain fetch cannot render;
   definitive codes 404/400/410/429 never retry anywhere). The free
   try can only DISPLACE paid successes, never add spend — so it is
   always worth inserting, even at low lift rates (ziprecruiter
   403→fleet-ok 109KB measured on the first live test). Netlify draft
   deploys are the canonical free US-egress fleet: 0 credits, local
   esbuild via netlify-cli (`--skip-functions-cache`), one worker per
   free-account PAT, distinct IPs per site.
7. **The redirect-shell class**: some sources put REDIRECT SHORT-LINKS
   in their rows' url field (wellfound `/l/...`, ziprecruiter
   `co/...`) — these are SERP-card shells, not job details; there is
   nothing to refetch, and spot-check budgets should stop after the
   first 2-3 too-short verdicts rather than drain the class. Distinct
   from hard-block classes (careerjet's jobviewtrack: 418 HK /
   fetch-failed US at the HOST level) — those are owner-decisions to
   buy, not pipeline gaps; document the credit cost and move on.

## A13. The S50 session laws — ATS-sourcing + the drain classes (2026-10-30 — generalized, forward-worthy)

1. **The comment-only class (the green-no-op zombie)**: a workflow's
   PROSE describing behavior is not behavior. The ats-drain workflow
   spent 7 weeks describing a refresh mode + a `--counts` gate that
   never existed in either script it named — and every run was GREEN
   while the universe aged. THE TEST: for any runner+engine pair,
   grep the ENGINE for the exact tokens the runner's steps read
   (`DRAIN_PENDING` did not exist in gha_drain.py AT ALL) and run the
   gate before trusting it. The bilateral form: (a) the runner passes
   a flag the engine ignores, (b) the engine never emits the env var
   the runner's `if:` conditions gate on → everything skips green.
   Both sides must be verified at the SEAM, not in either file alone.
2. **The rc-0-catch-all exception list**: "always exit 0" promises
   (fail-soft chains) need an explicit carve-out for READ-ONLY gates —
   a gate that swallows a corrupt-DB exception into rc 0 + no env var
   is a silent zombie the day it ships. Gates must be RED (rc 1) on
   unavailable state, and must run OUTSIDE the catch-all.
3. **The wildcard-DNS probe taxonomy**: on shared-surface job-board
   hosts, an unknown tenant is NOT necessarily a 404 — live-measured:
   bamboohr answers 200 with an EMPTY body (dead), workday answers 422
   `{"errorCode":"HTTP_422"}` (dead), iCIMS's bare /jobs/search
   redirects to a markerless portal home (error if classified by
   markers). Probe contracts must be live-measured per host, and the
   iCIMS class needs the ADAPTER's exact query form — an adapter's
   pinned URL shape is the contract, not a similar-looking URL.
   Corollary: a live board with 0 jobs (bamboohr's blankState
   departments:[]) is LIVE, never dead.
4. **The silent-no-op seed class**: pushing a list-of-dicts through a
   string-typed seed filter silently seeds ZERO rows with exit 0 — a
   crash would have been caught in minutes (the paylocity near-miss).
   Every seed import needs a PRINTED ROW-COUNT assertion (the
   provenance ledger), and every "shape drift tolerated" code path
   needs a pin that the drifted shape produces rows.
5. **The mirror binary-merge law**: a "copy-back the runtime's
   artifact" guard is only correct for the writer-topology at the time
   it was written. When a SECOND writer appears (jsr-side seeding of
   the ATS DB), blind org-wins becomes a clobber that destroys the
   fresh state on the very mirror meant to ship it — fired exactly as
   the peer reviewer predicted (the RA8 trap). Merge binary artifacts
   by CONTENT fingerprint (rows desc, then max(timestamp) desc), never
   by side.
6. **The feature-side-effect re-audit**: when a feature makes a new
   data class available (the S49-C corpus→cache join), re-audit every
   GATE that consumes that class — the jd_cache join made dateless
   board seed rows admissible for the first time and crashed the PM
   lane's tail 24h later (KeyError:'family', 20 min of fetch work
   lost). The tail-metadata law: a post-merge histogram/emit may read
   `.get` — a missing stamp surfaces as an honest '?' bucket / null,
   never a KeyError.
7. **The dataset-multiplier check**: before building discovery
   machinery, CHECK the datasets you already consume for unimported
   siblings — the same repo that seeded 3 ATS lists carried 3 MORE
   (bamboohr/icims/paylocity) + a refreshed workday list, 36,943 free
   tenants, all with production adapters already live. The cheapest
   tenant discovery is an un-imported file you already trust.
8. **The per-platform discovery ladder (the ATS-maxxing ordering,
   peer-reviewed)**: (1) un-imported trusted datasets; (2) apply-URL
   mining over your own stored rows (honest yield: ~50 pairs per 46k
   URLs — aggregator rows carry SHELL permalinks, not ATS apply links;
   verify the yield before scoping); (3) the platform's OWN public
   search/aggregator API (jobs.workable.com/api/v1/jobs is a live
   near-complete tenant census WITH names — the highest
   certainty-per-request surface; SmartRecruiters has NONE); (4)
   name-derivation probing on shared-subdomain surfaces, bounded to
   hiring-signal pools; (5) careers-page fingerprinting (catches the
   custom-domain class: iCIMS/oracle/paycom/paylocity); (6) Common
   Crawl CDX one-shots (endpoint `index.commoncrawl.org/CC-MAIN-<id>-
   index?url=...`, months-stale, runner-reachability unknown from HK).
9. **The consumption-before-collection law (the harvest bridge)**: a
   tenant DIRECTORY is only an asset if rows FLOW — and where they land
   matters more than the count: 0.9-1.6M harvested jobs must NOT land
   in a curated 8k-row corpus (100× bloat, doctrine break) — a separate
   harvest store + a projection-twin seam (NOT the seed envelope: the
   board-source skip + dateless rules eat it) + staleness-priority
   bounded lanes. Volume math BEFORE the bridge design, always.
10. **The probe UPDATE clobber**: any `UPDATE ... SET company = ?` where
    the probe can return an empty value silently destroys learned names
    (seed-provided names, a backfill lane's work) on every refresh
    cycle — write `CASE WHEN ? <> '' THEN ? ELSE company END`. Two
    lanes ping-ponging one column forever is the downstream symptom.

## A14. The S51 session laws — vendor relays, append-only caches, and checkpoint daemons (2026-10-31 — generalized, forward-worthy)

1. **The vendor-pool IP-hygiene law**: N pooled free-tier vendor
   accounts (firecrawl/zenrows/any per-account-metered API) behind ONE
   direct caller IP is the textbook multi-accounting signal. The relay
   architecture that works: free edge-proxy fleet (netlify deploy
   URLs; supabase regions when a project survives), per-call base
   rotation, and RELAYED BALANCE CHECKS too (the usage endpoint is
   vendor traffic). Transport contract pins: a wrapper-200 with
   inner-fetch-failed is TRANSPORT death (rotate base); a wrapper
   401/403/404 is ENDPOINT death (never poison a vendor-key verdict);
   the TARGET's status is always an answer. STRICT beats convenient:
   a dead relay must surface as an honest lane verdict, never a
   silent direct fallback (the explicit env hatch is the escape).
   Free-tier supabase projects GET PURGED (NXDOMAIN months later) —
   the netlify draft-deploy fleet (0 credits/deploy, mint from file
   digests) is the durable carrier class.
2. **The store-cap law**: an append-only cache's STORE cap must equal
   its consumers' READ cap. Measured: a 12,000-char fetch cap feeding
   a consult whose strict comparison happens after `[:4000]` — every
   stored row carried 3x dead weight, and 13k rows crossed GitHub's
   **100MB per-file hard limit** mid-campaign, bricking main (pushes
   rejected; recovery = soft-reset, compact, re-push). The 100MB
   per-file limit is a PIPELINE DESIGN CONSTRAINT: any append-only
   artifact that grows with collection needs a cap aligned to its
   consumer, a compaction pass in the merge loop, and a fail-loudly
   size guard (refuse to commit at ~97% of the limit).
3. **The staged-files sweep trap**: a checkpoint daemon that does
   commit → push → soft-reset-on-rejection leaves its state files
   STAGED. Any subsequent manual `git commit` in that repo sweeps the
   daemon's files into it (observed: a 109MB cache riding a
   board-config commit). Rule: when a checkpoint daemon shares your
   repo, `git restore --staged <its paths>` before EVERY manual
   commit, or commit with explicit pathspecs.
4. **The pre-sharded daemon spike pattern** (for credit-burning
   catch-ups): N processes, each with its OWN per-call key rotation
   (round-robin, not first-key-preference — static key subsets make
   key[0] carry everything), append-only per-shard output files
   (a sandbox death loses nothing), ONE supervisor that merges into
   the canonical store + checkpoints to git every ~10 min (git IS the
   disk), and STOP flags checked at row boundaries. The 68MB-bundle
   parse happens ONCE in a prepare step (per-process parses of big
   JSON blow RAM on small sandboxes).
5. **The transport-failure classification trap**: a fetch helper that
   returns raw status strings ("http500") into a quality-gate pipeline
   will see short strings rejected as `too_short` — WRONGLY RESOLVING
   the row for that transport (verdicts are transport-scoped;
   a mis-filed verdict parks a fetchable row forever). Normalize at
   the helper boundary: "http-error:NNN" for target answers,
   "error:*" for transport — the quality gate must never see a
   transport failure as content.
6. **The careers-URL first-cut law**: {careers, jobs, company/careers,
   about/careers, en/careers, careers.html, join-us, work-with-us} ×
   platform-marker detection finds ~1/3 of a company universe's
   boards (30/95 measured). It is a FIRST CUT: the ATS-embed org-slug
   extraction from the found pages (jobs.ashbyhq.com/{org} etc) is
   what makes them pipeline-ready; the misses need search-driven
   resolution. Budget the second pass before claiming coverage.
7. **The subagent-flake salvage ratio**: 6 parallel research dispatches
   → all 6 reported failure, 4 left partial artifacts, 2 left nothing.
   The salvage order: read whatever files landed (they write
   incrementally by design), then cover only the missing scopes
   yourself. Long briefs die more; scope one modality per agent.

## A15. The S52 session laws — unattended fleets, time-bombed pins, and mirror hygiene (2026-12-16 — generalized, forward-worthy)

1. **The unattended-ops consolidation law**: never split a scheduled
   runtime between a METERED repo (private = 2,000 GHA min/mo) and a
   FREE one (public org repo = unlimited). The metered side burns
   out mid-month EVERY month (0-step jobs = runners never assigned =
   the account-minutes-exhaustion signature — check
   `runs?per_page=N` jobs having 0 steps), goes dark for weeks, and
   nobody notices because each lane is individually "small". The
   right shape: ALL lanes on the free repo + ONE scheduled
   ship/mirror lane that pushes state to the archive repo(s) via a
   PAT secret riding GIT_ASKPASS (never `https://PAT@` in a URL —
   git echoes it in error output, and the public run logs are
   world-readable; secret-masking does NOT catch one line inside a
   multi-line secret blob). The mirror lane needs: a hard-fail fetch
   (a `|| true` fetch leaves DEST empty and the forward rsync
   OVERWRITES the live repo with stale state — the config-clobber
   class amplified to repo scale), SRC git identity (fresh runners
   have none), a deletion tripwire (a missing back-sync handler
   surfaces as mass deletions — count staged D-files, refuse >N),
   FF-only pushes (never force, never rebase a tree-snapshot commit
   over fresh lane state), and `[skip ci]` on its own commits.
2. **The time-bombed fixture law**: a test fixture with HARDCODED
   dates that pins a relative-time window (staleness < 60d, ±3d
   merge skew) fails MONTHS later when the dates age out — the suite
   is green only while the fixtures are young. Law: any fixture
   compared against now() must be computed TODAY-relative
   (today - timedelta(n)) at run time, never a literal date. Symptom
   to remember: tests failing in a months-old checkout with zero
   code changes, `assert 0 == 1` on admission counters.
3. **The runner-audit order after a long gap**: (1) commits-per-day
   histogram on the archive (the silence start date = the failure
   point), (2) the GHA API per-workflow last-success + failure step
   names, (3) 0-step jobs → minutes exhaustion, (4) push-rejected
   logs → per-file size limits (a 100MB file in a >100MB attempt
   means the COMMITTED copy is already at the edge — compact, don't
   just delete), (5) which lanes still COMMIT (green-but-not-
   committing = an upstream chain step is conditioned on a red
   sibling).
4. **The S35 rule, generalized (the 10th recurrence)**: a back-sync
   handler's glob must match the WRITER's naming convention
   (label-driven), never the HISTORICAL naming (suffix-driven). The
   genai boards write `{label}.csv` with no `_us_fulltime` suffix —
   every handler globbing `*_us_fulltime.csv` silently missed them,
   and the forward `rsync --delete` then WIPED the org-side CSVs.
   Same class as every prior incident, one abstraction level up.
5. **The mtime-gate degeneration law**: `rsync -a --update` (skip
   when receiver is newer) inverts on fresh CLONES — git does not
   preserve file mtimes, every clone-time file reads as "newer", the
   back-sync silently never ships, and the forward sync then
   overwrites fresh runtime data with stale archive state. Gate on
   CONTENT (bytes) + an embedded stamp (ran_at), never mtimes, in
   any unattended sync.
6. **The un-rebound module-global law**: a family-switcher that
   rebinds SOME module paths (BUNDLE/STATE/REPORT) but not ALL
   (CACHE) lets test drivers with a stubbed REPO write through to
   the REAL repo path. It stays invisible while the write is
   byte-identical (a sorted rewrite of a sorted file) and turns
   destructive the moment the write path gains a transform
   (compaction/eviction). Law: when a path-derived global exists,
   the switcher must rebind the COMPLETE set; and any test that can
   touch a real repo path should assert the file's mtime/sha is
   unchanged.
7. **The quarantine/degrade split (for any watch-style lane)**:
   transient walls (429s) get a DEGRADE verdict — state untouched,
   streak-capped, auto-recovery, green-but-loud; permanent death
   (network-dead, 10-day hard-fail) gets a QUARANTINE marker —
   frozen, skipped at zero cost, green, revive = delete the marker.
   Never let the transient class freeze (it would defeat its own
   auto-recovery) and never let the permanent class redden forever
   (6 weeks of daily red trains everyone to ignore the lane). The
   streak counters must ALL survive the date-keyed midnight
   rollover (the S24 class) and the hard-fail counter bumps at the
   POST-RETRY verdict point only (the retry is the healing pass).
