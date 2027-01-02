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

> **State one-liner (2027-01-02 early, S68 close):** all engines
> re-lit — drain completed (live 99,137, +7.8k; pools CONSUMED — 0
> fresh slugs; the drain needs the cdx to find new ones), cdx #386+
> self-chaining on the fresh-day cap, slug #123, mirror needs a round
> for the S68 state, the techdir Netlify chain re-launched for Jan 2
> (b3985d74 via the launcher — NEVER hand-build the zip), the wd
> proxy worker ACTIVE (resurrection class: sjrmc 186, rockwool 26;
> 889 live hits this session). The tech-directory: **3,645 companies
> across 13 tiers, ats_live 153, 34.5k jobs (117MB JD-backed)** —
> the 78-board fold day (SpaceX/OpenAI/Anthropic/Stripe/Rocket Lab/
> Lucid/Waymo/Datadog... greenhouse+ashby via direct slug probes) +
> the content=true role-details enrichment.

**⚠️ READ FIRST — the S68 audit finds:**
1. **THE FOLD-PROBE-ALL-CLASSES LAW:** run the slug probe (s67_ats_
   slug_probe.py + s67_fold_slug_hits.py) over EVERY unresolved
   population — js-app, static-html, fetch_error, custom_unknown,
   and NEXT: the homepage_error/careers_error records (the board may
   still be on a known ATS even when the careers page errored).
2. **The chain-launcher law:** NEVER hand-build the chain zip —
   `s63_chain_launcher.py --label <acct> --site-name <name>` (the
   real toml: `bash build.sh` + publish=dist; a wrong toml = exit-2).
3. **The tripwire protocol (still live):** residence-push ALL session
   code BEFORE any mirror round (s61 + the s67 scripts were edited
   this session).
4. **The pools are CONSUMED:** the cdx is the only slug source
   running — the platform-front expansion (freshteam/jobsoid/
   softgarden/join/traffit/recruiterflow/jobvite/icims) needs measured
   probe contracts (RA16) before seeding.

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

## 3. The S68 invariants (the newest — respect these)

1. **The fold-probe-ALL-classes law (§A32.1):** run the slug probe over
   every unresolved population (78 boards folded in two sessions).
2. **The content=true enrichment (§A32.2):** board-level job APIs
   return full JD + team in the same call — never settle for
   content=false.
3. **The chain-launcher law (§A32.4):** always
   `s63_chain_launcher.py --label <acct> --site-name <name>`.
4. **The tripwire protocol (§A31.3):** org==archive on all code before
   a mirror round; read the drift line; fix both directions.
5. **The earlier laws stand** (§A16–§A31: single-writer DB,
   code-residence, actual-leg-time billing, dispatch-key,
   strict-sitemap-filter, union-merge, frozen-env cap,
   sitemap-is-the-feed, silent-revert family, seeder read-path,
   fetch-condition, mirror-cron starvation...).

## 4. Next session's first moves

1. The pending live items (a)-(e) — engines, the wd worker, the chain,
   the harvest+seed (pools are CONSUMED — seed only after the cdx
   finds fresh slugs).
2. **The mirror round for the S68 state** — residence-push all
   session code first (s61 + s67 scripts), then dispatch, then
   re-count (A29.2).
3. **The homepage_error/careers_error slug-probe** (the next fold
   population — ~215 records whose boards may still be on known ATS).
4. **The cdx platform-front expansion** (measure one live tenant per
   platform: freshteam/jobsoid/softgarden/join/traffit/recruiterflow/
   jobvite/icims; add probe contracts + QUERIES entries).
5. **The deeper tier slices** (raw2 holds vgdev 6,500/aerospace 682/
   dotcom 952 — only QID-age slices merged) + the Amazon deep
   re-fetch + the sitemap-jobs 60-cap raise.
6. **The js-app genuinely-custom class** (~30 boards: Klarna, Confluent,
   Broadcom — XHR probes missed; network-inspection research needed).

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
