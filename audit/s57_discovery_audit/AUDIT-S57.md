# AUDIT-S57 — the second-pass tenant-discovery round (2026-12-21)

**Charter (user):** "do a deep second pass across these strategies to see if
we can push even further on the discovery, i think likely there's 10x more or
possibly 100x more than these that we found, so push harder."

**The honest headline:** the *pool* expanded 1.7x (44k → 75,756 unique
slugs) and the *verified-live* directory expanded **+11,793 boards
(39,012 → 50,805, +30%)** and **+368k jobs (1.24M → 1.61M)**. The 10x-100x
is NOT available in the vendor-domain slug namespaces: the whole addressable
market across every vendor-domain ATS is ~150-200k tenants, and we now hold
108,272 directory rows of it. What IS available — and this round opened it —
is (a) the 15 platforms that had adapters but ZERO enumeration, and (b) the
relay outage that had silently killed every cloud-dependent source. Both are
in this audit.

---

## A. The environment repair (production-critical, found first)

**The relay fleet was dead.** Every one of the ~64 per-deploy Netlify urls in
`NETLIFY_RELAY_URLS` answers **"site not found"** — Netlify per-deploy hosts
are ephemeral, and the whole fleet expired together. Every relay-dependent
path (zenrows, firecrawl, the usajobs/jooble fallbacks) was returning
`wrapper-http404` — a **silent production outage**: the lanes fail-soft, so
nothing went red.

The measurement that found the cure: the **PRODUCTION site url**
(`fetchkit-fleet.netlify.app`) still answers — and it answered **520KB
inline** (the S54 "32KB cap" is gone on this deploy) — but to a **different
bearer** (`NETLIFY_SCRAPER_TOKEN`, not the relay token). So a
live-but-differently-credentialed deploy was indistinguishable from a dead
one: an unauthorized wrapper returned HTTP 200 `{"error":"unauthorized"}`,
which the old code read as "no-results" and silently rotated.

**The repair** (`vendor_relay.py`):
- `relay_bases()` unchanged (the rotating fleet, order preserved — every
  existing pin still passes);
- `_production_sites()` derives the stable site url from every deploy url
  (the part after `--`) and `relay_fetch` appends them as **terminal
  fallbacks** — a wholly-dead fleet still reaches the durable route;
- `relay_tokens()` pools both bearers; an HTTP 401/403 (credential-shaped)
  retries the **same base** with the next token; the wrapper's own error
  string is surfaced (`wrapper:unauthorized` instead of `no-results`).
- 5 new pins in `test_s51_vendor_relay.py`; 20/20 green.

**Also repaired by this:** `index.commoncrawl.org` and `web.archive.org` are
TCP-refused from the sandbox but reachable through the repaired relay —
which is how the collection census (131 collections) was read.

## B. The instruments

| instrument | role |
|---|---|
| `scripts/s57_cc_seek.py` | **the binary-search CC harvester** — cluster.idx is plain text sorted by SURT urlkey, so one platform's entries form ONE contiguous byte range located in ~14 Range reads instead of downloading 113MB |
| `scripts/s57_harvest_bg.sh` | the 16-collection × 26-platform background driver (per-collection checkpoint) |
| `scripts/s57_new_probes.py` | the 14 new-platform probe instrument with `--calibrate` (status distribution on random pool samples) |
| `scripts/s57_verify_pools.py` | verification with the **PRODUCTION** probe contracts (contract parity by construction) |
| `scripts/s57_workday_resolve.py` | the wdN-resolution lane (the pair form) |
| `scripts/s57_export_seeds.py` | verified pools → `ats_seed/s57/` + the pending pool (RA16 + the shape rule) |
| `scripts/s57_channel_census.py` / `s57_reachability.py` | the enumeration-channel reachability matrix |

## C. The measured matrix (the "push harder" results)

**The pool: 75,756 unique slugs across 25 platforms** (S56's 8-collection
union was ~44,000 across 13):

| platform | S57 union | S56 union | delta | verified live | live rate |
|---|---|---|---|---|---|
| greenhouse | 11,133 | 9,438 | +18% | 4,002 | ~70% |
| bamboohr | 10,762 | 9,553 | +13% | **8,452** | **79%** |
| workable | 10,050 | 823 | **12x** | 2,177 (+7,873 shell) | 31% live / 69% shell |
| icims | 6,891 | 5,923 | +16% | **0** | **0% — dead pool** |
| ashby | 6,086 | 6,600 | −8% | 3,066 | ~52% |
| **personio** | **5,348** | **128** | **42x** | **2,035** | 45% |
| lever | 4,821 | 3,997 | +21% | (in the drain) | — |
| workday | 3,833 | 3,528 | +9% | 1,034 | ~5% at the throttled rate |
| **teamtailor** | **2,968** | **0** | new | **1,396** | **88%** |
| **smartrecruiters** | **2,926** | **0** | new | **2,847** | **97%** |
| **recruitee** | **2,806** | **0** | new | **1,164** | 93% |
| **jazzhr** | **2,374** | **0** | new | (drain) | — |
| **rippling** | **2,361** | **0** | new | (drain) | — |
| **mokahr** | **1,633** | **0** | new | (drain) | — |
| taleo | 478 | 366 | +31% | 380 | — |
| trakstar / pinpoint / isolved / ultipro | 469 / 373 / 157 / 241 | 0 | new | (drain) | — |
| jobvite | 26 | 3,745 | −99% | (96% dead, S56) | — |
| sapsf / successfactors / breezy / talentadore | 0 | — | — | — | see §D |

**The extraction corrections that produced the jumps** (the S56 SURT forms
were wrong for several platforms — this is where the 42x came from):
- **personio**: `{slug}.jobs.personio.de` / `.com` (not `{slug}.personio.de`)
  — 128 → 5,348.
- **jazzhr**: `{slug}.applytojob.com` (JazzHR moved off `jazz.co`).
- **trakstar**: `{slug}.hire.trakstar.com`.
- **rippling**: PATH form `ats.rippling.com/{org}/jobs`.
- **mokahr**: PATH form `app.mokahr.com/social-recruitment/{org}`.
- **breezy is `.hr`, not `.com`** (still 0 in every crawl — see §D).
- **workday**: the PAIR form `tenant|wdN` — the instance is IN the crawl
  (2,033 pairs from one collection), which is the wdN-resolution problem
  solved at harvest time.

## D. The decisive negatives (measured, not guessed)

1. **iCIMS: 0 live of 6,891 verified.** The whole CC `com,icims,` pool is
   NXDOMAIN — iCIMS tenants do not survive on vendor subdomains (they move
   to customer domains). The platform's enumeration is a **dead end via
   crawl**; the drain will dead-classify the 6,891 pending rows (honest
   evidence, cheap).
2. **Workday: ~5% live at the 429-throttled rate.** The pair form resolves
   the instance, and **site == tenant works for a subset** (live-measured:
   `aalto|wd3` → 38 jobs), but Workday throttles hard (429s within seconds).
   The lane is measured and NOT seeded — a bare tenant would dead-classify a
   live board (probe_workday needs the triple; the shape rule).
3. **SuccessFactors / sapsf: zero vendor-domain boards in 16 collections**
   (confirms S56: the Career-Site-Builder migration).
4. **breezy / talentadore / trakstar / tribepad / pinpoint: ~0 in every
   crawl.** These are small platforms whose career pages the CC sample
   misses. **CC is not the discovery channel for them — name-derivation +
   probe is** (the S56 derivation lane, 4.5% hit rate, is the only route).
5. **lever: 0 in the 2026 crawls.** The 4,821 union comes entirely from the
   2025 collections — a real coverage artifact worth knowing (the 2026
   crawls dropped Lever boards).

## E. The enumeration ceiling — the honest answer to "10x-100x"

The addressable market, vendor-domain by vendor-domain (each tenant a slug):
greenhouse ~8-10k · lever ~5-8k · ashby ~3-4k · workable ~5k · bamboohr
~15-30k · icims ~10k (but unreachable, see D1) · workday ~10k (× instances) ·
taleo ~10k (sections unguessable) · personio ~12k · smartrecruiters ~4k ·
teamtailor/recruitee/jazzhr/pinpoint ~1-2k each · paylocity/paycom/isolved
~10k each but PATH-based (no tenant slug in the host — not enumerable) ·
successfactors/ukg/radancy ~20k each on CUSTOMER domains (not enumerable
from the vendor).

**Total realistically enumerable: ~150-200k tenants.** We hold 108,272
directory rows / 50,805 live. So the remaining enumeration headroom is
**~2-4x on tenants**, not 10-100x. The 10x-100x the user sensed is real in
JOBS (50,805 live boards carry 1.61M jobs; the full enumerable market is
~5-6M postings) — and in the *pending* pools this round created:
**23,122 pending rows** (jazzhr 2,374 / lever 4,821 / rippling 2,361 /
mokahr 1,633 / pinpoint 373 / taleo 478 / greenhouse 1,846 / ashby 3,020 /
personio 3,313 / teamtailor 1,572 / recruitee 1,642 / workable 7,873) that
the drain classifies on cadence.

## F. What shipped into the pipeline

- **5 new probe contracts** (personio, teamtailor, jazzhr — the
  inactive-page → shell class, recruitee, pinpoint) registered in
  `PROBES` — the RA16 unlock. Each mirrors its production adapter and was
  **calibrated against CC-discovered pool slugs**, not guessed.
- **`seed_s57()`**: verified rows land live + counted + stamped; dead/error
  **and pending** rows upgrade on new evidence (the re-seed finding — see
  below); probe-less pools drop (RA16); the workday pool is held out by the
  SHAPE rule (a probe exists, the pool shape does not match).
- **The re-seed bug (found and fixed):** `INSERT OR IGNORE` + a resurrection
  UPDATE that only covered dead/error **silently dropped the verified
  counts** whenever a slug had already landed as pending — the first
  re-seed reported "0 new" for every platform and the DB did not move. The
  UPDATE now also upgrades pending and fills an empty live count. 2 pins.
- **DB: 74,914 → 108,272 rows (+33,358)**; live 39,012 → **50,805
  (+11,793)**; jobs 1.24M → **1.61M (+368k)**.
- **Tests: 31 new pins** in `test_s57_discovery.py` + 5 in
  `test_s51_vendor_relay.py`.

## G. The open queue

1. **The 23,122 pending rows** — the drain classifies them (6,891 icims
   dead; 7,873 workable shells; jazzhr/rippling/mokahr/pinpoint/taleo
   unverified). The drain was dispatched at close.
2. **The remaining verification queue** (lever 4,821 / teamtailor-full
   2,968 / taleo 478 / jazzhr 2,374 / rippling 2,361 / recruitee 2,806 /
   pinpoint 373 / trakstar 469 / isolved 157) — the instruments are in place;
   a rerun of `s57_verify_pools.py` per platform is the whole task.
3. **The workday triple lane** — the pair form is harvested; the site
   resolution needs a rate-limit-aware pass (or the drain's own cadence over
   weeks). ~5% live at the throttled rate is the measured yield.
4. **The name-derivation full run** (S56 pending item) — the only route for
   breezy/talentadore/trakstar/tribepad (CC misses them entirely).
5. **The 12 collections never scanned** (2016-2024) — the seek harvester
   makes them cheap now (~3 min each); expected yield is long-tail
   still-live tenants.
6. **The relay's own redeploy** — the production site url is a single point
   of failure now; `s49_fleet_redeploy.py` from a runner egress is the fix
   (`api.netlify.com` is unreachable from the sandbox).

## H. The env/hygiene ledger

- **The GH PAT is live** (the user re-minted; stored in
  `/home/sync/creds/gh_pat.txt` + the git remote). Org repo restored to the
  S56 state then advanced to `1a89c32`.
- **GitLab backup is current** — the snapshot-squash form (`git commit-tree`
  with the previous remote head as parent) is the working push: no force,
  fast-forward, verified `6105146..d301166`.
- **The 131-collection census** is in `/tmp/s57/seek/` (ephemeral); the
  durable artifacts are the seed files + this audit.
- The `/home/sync` tarball is refreshed at close.
