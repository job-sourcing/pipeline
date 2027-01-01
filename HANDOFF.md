# HANDOFF — Session Continuity (job-sourcing-research)

> **What this is:** the bootstrap + recovery doc for the NEXT session. Kept
> **SHORT** on purpose — rewritten at every session close. NOT the plan,
> NOT the history, NOT the knowledge base.

> **Doc map (who owns what):**
> | Question | Doc |
> |---|---|
> | Where are we, what's next? | **`PLAN.md`** (the S66 entry at the bottom + the open queue) |
> | Why was X decided? | `DECISIONS.md` · `ingest/DECISIONS.md` |
> | How do I run a session? | `.agents/SKILL.md` (§A30 is the newest law) + `CONTEXT.md` (the standing context) |
> | What happened? | `worklog.md` (bottom-up; the S66 entry is latest) |
> | The tech-directory track | `.agents/kb/domain-tech-directory.md` (the S66 section — the dispatch-key fix + the sitemap-jobs adapter) |
> | The Netlify fleet truth | `.agents/kb/domain-netlify-edge-proxy.md` (§8 the billing correction) |
> | The discovery map | `audit/s57_discovery_audit/AUDIT-S57.md` + `.agents/kb/domain-wayback-cdx.md` |
> | The UI | github.com/strbtwc/job-explorer (`/roles` — auto-shipped by mirror-ship) |

> **State one-liner (2027-01-01, S66 close):** all engines green — drain
> #50+ grinding 28,437 pending (live 81,200), cdx #339 self-chaining,
> slug #120, mirror #52, jd-refetch #413, the wd proxy worker LIVE
> (i=5.2k+/9.4k), the techdir Netlify chain at leg 39+ on srbuhiartur73
> **now under the 12/day hard ceiling** (the S65 relaunch rode the frozen
> 30/day — 15 legs burned one evening; build.sh now min()s the env).
> The tech-directory: **1,060 companies, the adapter stack FINALLY
> flowing end-to-end — 15,493 jobs** (S65's dispatch-key bug found+fixed:
> every platform board had fallen to html-links; now eightfold 2,984,
> phenom 1,888, avature 1,742, icims 523, sitemap-jobs 301,
> successfactors 301, teamtailor 125 + ATS 7,422). The tier-6b merge
> (+155 small employers) landed; the tier-7 class enumeration is built
> but qlever-rate-blocked (the COUNT storm — resume when the window
> clears). The fleet at 91 tokens (the new TWC PAT added — the
> wd/grinder account's spare).

**⚠️ READ FIRST — the S66 audit finds:**
1. **THE DISPATCH-KEY BUG (S65's silent failure):** the platform
   adapters were validated by DIRECT calls but the fetch dispatch
   (`name in PLATFORM_ADAPTERS`) never fired — a full day of
   html-links junk (Arm 523→3, SAP 304→0). FIXED + re-fetched.
   **Audit law: a fetch pass is proven END-TO-END only when the
   record's `fetch.adapter` reads the platform adapter.**
2. **The frozen-env cap law:** the chain zip's toml carries launch-time
   env FOREVER; a stale cap burned 15 legs on a fresh account.
   Caps live in code-resident build.sh (now hard-ceiling 12).
3. **The union-merge protocol:** two report writers (session resolve +
   chain legs) merge via `s66_report_union_merge.py` — per-company
   union + status-rank + FIELD-level merge (a tie must not drop the
   other side's fetch metadata). Use it on every report.json rebase
   conflict (cheaper + exact vs the A28.4 re-run, which stays for the DB).

**Pending live items (check FIRST):**
(a) **The engines** — drain (self-chains while pending>0; re-light
    after seeding per A27.4), cdx (self-chains; fail-soft since S65),
    slug-harvest, mirror-ship (03:23/15:37 UTC cron), chain-grind
    (resting — grinder queue exhausted), jd-refetch (self-chains).
(b) **The wd proxy worker** — dies with the sandbox; relaunch
    `python3 scripts/s62_wd_proxy_worker.py --budget 14400 --class
    errors,cdx,dead` (same class set keeps `i`). Hits →
    `s60_seed_wd_hits.py --hits ingest/data/ats_seed/cdx_pools/
    s62_wd_hits.json`.
(c) **The techdir chain** — `python3 scripts/s63_netlify_chain/
    s63_chain_launcher.py --status`. Host: srbuhiartur73 (fresh; the
    aigc sites on it are DORMANT — never touch the other automation's
    sites). Cap 12/day × 240s (the build.sh hard ceiling — the frozen
    env can no longer raise it). Kill: NETLIFY_STOP in the repo.
(d) **Harvest + seed each round AND after every drain checkpoint:**
    the grinder hits (fetch with the PAT, follow redirects!) →
    `s58_harvest_grinder.py --hits /tmp/hits.jsonl`; `s60_seed_pools.py`
    (reads BOTH pool dirs); `s60_seed_wd_hits.py --hits <wd_hits>`;
    `s61_tech_directory.py seed`. Then WAL-checkpoint + commit + push.
    On report.json/state.json rebase conflicts: run the UNION MERGE
    (`git show :2: > ours; git show :3: > theirs; s66_report_union_merge.py
    ours theirs out`), NOT the old take-origin-and-re-run.
(e) **THE CODE-RESIDENCE LAW** — every org-side edit lands in the
    archive the same session: `python3 scripts/s65_residence_push.py
    <files>` (the API pusher; root docs included).

## 1. State of the world

| Repo | Role | HEAD |
|------|------|------|
| **job-sourcing/pipeline** (org, PUBLIC) | THE runtime + the GHA engines + the chain state | the S66 commits |
| **GitLab ansgareutychisC/job-sourcing-research** | redundant backup | re-push at close (§2) |
| **strbtwc/job-sourcing-research** (private) | THE ARCHIVE (residence!) | the S66 code + tech_directory back-synced |
| **strbtwc/jsr-grinder** (public) | the grinder chain's code + state (grind branch) | cursor 59649 / hits 5999 (queue exhausted) |
| **strbtwc/job-explorer** (private) | THE UI | auto-shipped by mirror-ship |

**First files to read in a fresh session:** this file → `CONTEXT.md`
→ `PLAN.md` (S66 entry) → `worklog.md` bottom-up → `.agents/SKILL.md`
(§A30 newest) → `.agents/kb/domain-tech-directory.md` (S66 section).

## 2. Bootstrap commands

```bash
cat /home/sync/creds/gh_pat.txt                    # the PAT (durable)
cat /home/sync/creds/netlify_fleet2.json           # 91 Netlify PATs
# repo restore: the s66close tarball (fast) — OR the clone path
cd /home/z/work && tar xzf /home/sync/jsr-repo-git-s66close.tar.gz
# IF catching up >100 commits: git fetch --filter=blob:none origin main
#   then merge (the thin-pack mega-fetch fails "unresolved deltas" —
#   the A29.5 law; lazy blob fetches are retryable)
cd /home/z/work/jsr/ingest && python3 -m pip install --break-system-packages -q \
  -e ".[dev,jobspy]" && python3 -m pip install --break-system-packages -q \
  curl_cffi playwright-stealth pynacl
python3 -m pytest -q          # MUST pass fully (~3 min)
```
Lane status: `GITHUB_PAT=$TOKEN python3 scripts/lane_check.py [substring]`
Engine re-light: one `POST /actions/workflows/<lane>.yml/dispatches`
with `{"ref":"main"}` (§A27.4 — the re-light-after-seeding law).
**GitLab push (the snapshot-squash form — NEVER force):**
```bash
TREE=$(git rev-parse main^{tree})
REMOTE_HEAD=$(git ls-remote gitlab refs/heads/main | cut -f1)   # verify first!
C=$(git commit-tree $TREE -p $REMOTE_HEAD -m "S66 snapshot: …")
git update-ref refs/heads/gl-s66 $C && git push gitlab gl-s66:main
```

## 3. The S66 invariants (the newest — respect these)

1. **The dispatch-key law (§A30.1):** adapter registries dispatch BY
   THEIR KEY; a fetch pass is proven end-to-end by the record's
   `fetch.adapter` field, never by direct-call validation.
2. **The strict-sitemap-filter law (§A30.2):** sitemap job-URL
   heuristics over-match docs/blog/info pages — exclude + require
   slug-like tails (31 of 43 loose cracks survived).
3. **The union-merge protocol (§A30.3):** report.json conflicts =
   per-company union + field merge (s66_report_union_merge.py).
4. **The frozen-env cap law (§A30.4):** caps live in code-resident
   scripts, not the zip's frozen toml env.
5. **The COUNT-budget trap (§A30.5):** qlever class-instance COUNTs
   blow the 30s-per-60s budget into multi-hour 429 blocks — paged
   SELECT only (the s65/s66 enumerators; Retry-After-compliant).
6. **The earlier laws stand** (§A16–§A29: single-writer DB,
   cron-starvation, no-evidence-no-flip, code-residence,
   binary-relay, attribution-before-self-blame,
   actual-leg-time billing, fingerprint-then-fold, sitemap-is-the-feed,
   silent-revert family, seeder read-path...).

## 4. Next session's first moves

1. The pending live items (a)-(e) — engines, the wd worker, the chain,
   the harvest+seed.
2. **The tier-7 class enumeration** — the patient enumerator
   (s66_wikidata_expansion2.py, qlever Retry-After-compliant) is
   built; resume the videogame class + the candidates (developer,
   publisher, semiconductor, aerospace, technology-company,
   internet, dot-com) when the rate window clears.
3. **The 25 remaining fetch records** (Plaid, NextSilicon, ElevenLabs,
   Temporal, Aurora, Lovable, Corgi... — sitemap-jobs queued, fetch
   records cleared) — one `fetch --budget 1500` pass converges them.
4. **The js-app deep-research class** (~19 of 50 the sitemap doesn't
   crack: Amazon, Airbnb, Brex, Broadcom, Coinbase — the session-gated
   SPAs).
5. **The fetch_error class (15)** re-fingerprint at a quieter hour;
   AMD's icims variant (jobs.amd.com sitemap path, the 502 class).
6. **The drain's workday rows** → the proxy worker's lane (the GHA
   429 wall class).

**Env/hygiene notes:** `index.commoncrawl.org` and `web.archive.org`
are TCP-refused from the sandbox (CDX runs on GHA); query.wikidata.org
walls BOTH the sandbox and the CDN POP — qlever.dev is the reachable
replica (rate-budgeted: 30s-per-60s; COUNTs blow it — paged SELECT
only); Wikipedia 403s under load (route through the proxies); the
grinder hits' anonymous fetch 403s — send the PAT + FOLLOW REDIRECTS
(raw.githubusercontent 302s to a CDN). NEVER relaunch the chain on
viviendagny or any account with `usages_exceeded` enforced; the chain
host account's other sites are the user's automation (dormant — leave
untouched). The TWC account (starbucktowncenter, 689…b1b) hosts
wd-ap/wd-eu/jsr-grinder — its spare PAT is in the fleet
(`starbucktowncenter-2`).
