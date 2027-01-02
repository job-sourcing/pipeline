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

> **State one-liner (2027-01-02 mid-morning, S69 close):** all engines
> green — cdx #393+ self-chaining, the techdir chain Jan-2 legs
> grinding on the new site (b3985d74), the wd worker ACTIVE
> (resurrection class: politico 26, polly 8), the drain complete
> (live 99,150; pools saturate — new slugs need new platform fronts).
> **A tier-targeted resolve chain (tiers 6-9) RUNS PAST THIS CLOSE —
> its report.json/state.json writes are LOCAL-ONLY until the next
> session commits them (snapshot-commit the report at arrival!).**
> The tech-directory: ats_live 173, ~45.8k jobs (Amazon's FULL feed
> cracked: 9,900 — an S58-era CUSTOM_ADAPTERS shadow had capped it at
> 600 for a week). The cdx platform fronts added (freshteam/jobsoid/
> softgarden/join/traffit/recruiterflow/jobvite — discovery, inert
> until probe contracts).

**⚠️ READ FIRST — the S69 audit finds:**
1. **THE ADAPTER-SHADOW LAW:** CUSTOM_ADAPTERS (per-company) SHADOW the
   platform adapters — when a fix "doesn't take", run the adapter
   standalone + check CUSTOM_ADAPTERS first (the Amazon 600-cap
   survived five fixes this way).
2. **THE RESOLVE-COVERAGE GAP:** the tier 1-5 error retries eat the
   resolve budget — expansion waves (tiers 6-13) sat UNRESOLVED. Run
   tier-targeted passes (`resolve --tier N`) after every wave.
3. **The tier chain's local-only state:** commit the in-flight
   report.json at the next session's arrival (it runs past this
   close).
4. **The Wayback-front saturation:** pools grow by re-crawls (0 fresh
   seeds) — new slug sources = new platform fronts (probe contracts
   next).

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

## 3. The S69 invariants (the newest — respect these)

1. **The adapter-shadow law (§A33.1):** CUSTOM_ADAPTERS shadow the
   platform adapters — check for shadows when fixes "don't take".
2. **The resolve-coverage law (§A33.2):** tier-targeted passes after
   every expansion wave (the waves sat unresolved otherwise).
3. **The Amazon feed contract (§A33.3):** `offset` + `sort=recent`;
   pace ~2.5s/page; the full feed ~9,900.
4. **The Wayback-front saturation (§A33.4):** pool growth ≠ progress;
   the seeder's "fresh=" is the signal.
5. **The earlier laws stand** (§A16–§A32: single-writer DB,
   code-residence, actual-leg-time billing, dispatch-key,
   strict-sitemap-filter, union-merge, frozen-env cap,
   sitemap-is-the-feed, silent-revert family, seeder read-path,
   fetch-condition, mirror-cron starvation, fold-all-classes,
   content=true enrichment, chain-launcher...).

## 4. Next session's first moves

1. **COMMIT THE IN-FLIGHT TIER-CHAIN STATE FIRST** (report.json/
   state.json — the chain runs past the S69 close; its writes are
   local-only. Snapshot-commit them at arrival before anything else).
2. The pending live items (a)-(e) — engines, the wd worker, the chain,
   the harvest+seed.
3. **Tiers 10-13 resolve passes** (the same tier-targeted pattern).
4. **The probe contracts for the new cdx fronts** (freshteam/jobsoid/
   softgarden/join/traffit/recruiterflow/jobvite) — measure ONE live
   tenant's board shape per platform when the pools land them.
5. **The remaining fold populations** (custom_unknown ~254 post-chain;
   re-probe after the tier chain lands).
6. **The js-app genuinely-custom class** (~30 boards) + the Amazon
   enrichment (team/JD — the search.json records carry them).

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
