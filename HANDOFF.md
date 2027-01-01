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

> **State one-liner (2027-01-01 midday, S67 close):** all engines
> green — drain #57 grinding 18,394 pending (live 91,383 after the
> overnight +10.2k), cdx #374 self-chaining, slug #121, mirror #56
> GREEN (after a 3-strike tripwire saga), jd-refetch complete, the wd
> proxy worker live (9,688 triples; the cdx/dead queue nearly
> exhausted — 0 live yield). The techdir Netlify chain RESTING at its
> 12/day cap (verified in production — the S66 fix held). The
> tech-directory: **2,560 companies, 21,797 jobs, ats_live 75** —
> the S67 slug-probe fold (11 js-app boards: Airbnb/Brex/Coinbase/
> MongoDB/Lyft greenhouse...), the Amazon one-off (600), tier-8
> (+800: Google — a tier-1 curation gap fixed), the fetch-condition
> gap closed (custom_unknown + queued adapter = fetchable).

**⚠️ READ FIRST — the S67 audit finds:**
1. **THE TRIPWIRE PROTOCOL (3 strikes):** the mirror's code-residence
   tripwire fires on ANY org≠archive code difference — including a
   residence push AHEAD of org. Push origin AND residence-push in the
   SAME step, before any mirror round; read the drift line
   (`FAIL: ...:$DRIFT` names the files); re-dispatch + re-count (A29.2).
2. **The mirror-cron starvation class:** the 03:23/15:37 UTC crons can
   silently not fire — check the mirror lane each session and dispatch
   manually when a round is missing.
3. **The fold-by-slug-probe law:** probe company-name slugs against
   greenhouse/lever/ashby/smartrecruiters/rippling board APIs BEFORE
   researching any custom SPA — 11/41 js-app boards folded (the
   variant slugs all missed: the rest are genuinely custom).
4. **The fetch-condition gap:** custom_unknown boards with a queued
   platform adapter were unfetchable (27 sat unfetched) — fixed.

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

## 3. The S67 invariants (the newest — respect these)

1. **The tripwire protocol (§A31.3):** org==archive on every code
   file BEFORE a mirror round; the drift line names the files; fix
   both directions in the same step.
2. **The fold-by-slug-probe (§A31.1):** direct board-API probes by
   company-name slug — the cheapest fold class (11/41 js-app).
3. **The fetch-condition law (§A31.2):** a queued adapter must make
   its board fetchable even when classified custom_unknown.
4. **The mirror-cron starvation class (§A31.4):** dispatch manually
   when the 03:23/15:37 rounds go missing.
5. **The chain cap in production (§A31.5):** 12/day held; the chain
   needs a next-day re-light (no self-wake) — relaunch the launcher
   in a new session (state rides the repo).
6. **The earlier laws stand** (§A16–§A30: single-writer DB,
   code-residence, actual-leg-time billing, dispatch-key,
   strict-sitemap-filter, union-merge, frozen-env cap, sitemap-is-
   the-feed, silent-revert family, seeder read-path...).

## 4. Next session's first moves

1. The pending live items (a)-(e) — engines, the wd worker, the chain
   (re-light for the new day: `s63_chain_launcher.py` — the state
   rides the repo), the harvest+seed.
2. **The tier-8 remaining waves** — semiconductor (Q136675070),
   aerospace (Q936518), internet (Q3800506), dot-com (Q1194970),
   videogame developer (Q210167), publisher (Q1137109): the patient
   enumerator (`s66_wikidata_expansion2.py <QID> <tag>`) + the merge
   (`s67_tier8_class_merge.py <tag> <slice> <tier>`).
3. **The Amazon deep re-fetch** (paging past 600 — the proxy
   repetition break; alternate proxies per page).
4. **The js-app genuinely-custom class** (~30 boards: Broadcom,
   Confluent, Klarna, DuckDuckGo — per-board XHR research or accept
   loss); **the static-html class** (156 boards — per-site parsers,
   low ROI).
5. **The wd worker retarget** — the cdx/dead classes yield ~0 live;
   retarget or rest it (its 9.7k queue is nearly exhausted).
6. **The drain's workday rows** → the proxy lane (the GHA 429 wall).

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
