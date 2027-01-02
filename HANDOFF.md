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

> **State one-liner (2027-01-02 midday, S70 close):** THE JOB-HARVEST
> SCALE-OUT IS LIVE — 4 parallel self-chaining GHA shards over the
> 99k live boards (the public repo's free minutes), harvesting the
> 2.53M discovered postings into `ingest/data/jobs/<ats>/*.jsonl.gz`
> (the first real leg measured: 8,946 boards / 81,823 jobs in 55
> min). **The gitignore trap is FIXED on origin** (`!ingest/data/jobs/`
> — every earlier leg's work was silently dropped). The wd worker
> productive (usc 646, sky 295); the tier-resolve chain grinding (6-9);
> cdx self-chaining + the new platform fronts discovering tenants
> (traffit landed); DB live 99,150; report 715+ records.

**⚠️ READ FIRST — the S70 audit finds:**
1. **THE COVERAGE-ACCOUNTING LAW:** discovered (2.53M probe counts) ≠
   collected (~2-4% had records). The harvest lane closes the gap —
   VERIFY its commits land (the shard states + gz shards on origin).
2. **THE GITIGNORE-STORE TRAP:** `ingest/data/*` silently dropped
   every harvest leg's shards (8,946 boards/81k jobs per leg LOST)
   until the `!ingest/data/jobs/` exception. New data families need
   their exception in the SAME commit as the writer + a staged-path
   assertion in commit steps.
3. **THE PAGINATION-CAP LAW:** the smr/workday fetchers' 100/20 caps
   silently truncated the biggest boards (Dominos 25k → 100) — paged
   to the API totals now.
4. **The tier chain's local-only state:** commit in-flight report
   changes at arrival (the chain dies with the sandbox).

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

## 3. The S70 invariants (the newest — respect these)

1. **The coverage-accounting law (§A34.1):** measure discovered-vs-
   fetched per family; a probe count is metadata, not data.
2. **The gitignore-store trap (§A34.2):** new data families ship
   their .gitignore exception with the writer; commit steps ASSERT
   staged paths.
3. **The pagination-cap law (§A34.3):** page to the API's own total;
   audit page-cap × the biggest board.
4. **The YAML-block-scalar trap (§A34.4):** multi-line logic goes in
   script files, not `run: |` blocks.
5. **The GHA scale-out pattern (§A34.5):** self-chaining per-shard
   workflows on the public repo = the free compute.
6. **The earlier laws stand** (§A16–§A33).

## 4. Next session's first moves

1. **VERIFY THE HARVEST COMMITS FIRST** — the shard states
   (`ingest/data/jobs/_state/shard<k>of4.json`) + the gz shards on
   origin; if the commit step failed, read its log (the staged-path
   assertion) and fix. Then let the self-chain run to done.
2. Commit the in-flight tier-chain report state at arrival.
3. The pending live items (a)-(e) — engines, the wd worker, the
   chain, the harvest+seed.
4. **The workable API research** (236k jobs — the census-name slug
   trap; measure the real XHR shape).
5. **Wire the jobs store downstream** — the mirror back-sync family
   for `ingest/data/jobs/` + the role-sweep/UI consumers.
6. **The codespace durable-worker host** (a fresh codespace with a
   devcontainer on the pipeline repo).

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
