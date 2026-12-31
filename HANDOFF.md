# HANDOFF — Session Continuity (job-sourcing-research)

> **What this is:** the bootstrap + recovery doc for the NEXT session. Kept
> SHORT on purpose — it is rewritten at every session close. It is NOT
> the plan, NOT the history, NOT the knowledge base.

> **Doc map (who owns what):**
> | Question | Doc |
> |---|---|
> | Where are we, what's next? | **`PLAN.md`** (the S65 entry at the bottom + the open queue) |
> | Why was X decided? | `DECISIONS.md` · `ingest/DECISIONS.md` |
> | How do I run a session? | `.agents/SKILL.md` (§A29 is the newest law) + `CONTEXT.md` (the standing context) |
> | What happened? | `worklog.md` (bottom-up; the S65 entry is latest) |
> | The tech-directory track | `.agents/kb/domain-tech-directory.md` (the S65 section — four adapters + the mirror-clobber recovery) |
> | The Netlify fleet truth | `.agents/kb/domain-netlify-edge-proxy.md` (§8 the billing correction) |
> | The discovery map | `audit/s57_discovery_audit/AUDIT-S57.md` + `.agents/kb/domain-wayback-cdx.md` |
> | The UI | github.com/strbtwc/job-explorer (`/roles` — auto-shipped by mirror-ship) |

> **State one-liner (2026-12-31, S65 close):** all engines green —
> cdx-harvest re-lit (#331→#332+ self-chaining after a 3h egress-timeout
> death), ats-drain grinding the 40,651 freshly-seeded pending (#48+;
> live was 74,479 at arrival after 5.5 unsupervised days, +533 grinder
> +415 wd in-session), slug-harvest #119, mirror-ship #49, the wd proxy
> worker LIVE (i≈3.2k+/10.2k, +415 live). The techdir Netlify chain
> RE-LAUNCHED on **srbuhiartur73** (fresh account — the viviendagny
> exhaustion law honored; leg-1 landed, state rides the repo). The
> resolver mid-flight on the 905-company set (the tier-6 SPARQL wave
> merged: 265 new). DB ~163.9k rows / ~75.7k live / ~40k pending
> (drain grinding).

**⚠️ READ FIRST — the S65 audit finds (the three things that broke
silently):**
1. **The seeder path bug:** cdx pools landed in `ats_seed/cdx_pools/`
   but the seeder globbed only `cc_pools/` — 10 days / 37k slugs
   unread. FIXED + seeded (40,651 pending). Audit for this class:
   a lane that keeps committing "+N" while its consumer shows zero
   fresh input.
2. **The mirror silent-revert:** tech_directory had NO mirror rule —
   the S64 tier-5 (640→510 companies) + the adapter queue were
   silently reverted/deleted. RECOVERED from git history
   (companies@26c551e6, report@pre-clobber, queue@92b7c220) + the
   back-sync rule added to build_public_mirror.sh. **After every
   mirror round, re-count the data families** (git diff the counts).
3. **The cdx-harvest death class:** a transient egress timeout
   hard-fails the leg and the success-only dispatch step kills the
   chain (3h dark). If cdx is idle >1h, check the last run's steps
   and dispatch a fresh leg.

**Pending live items (check FIRST):**
(a) **The engines** — drain (self-chains while pending>0; re-light
    after any seeding per A27.4), cdx (self-chains), slug-harvest,
    mirror-ship (03:23/15:37 UTC cron), chain-grind (resting — the
    grinder queue is exhausted until the pools feed it again).
(b) **The wd proxy worker** — dies with the sandbox; relaunch
    `python3 scripts/s62_wd_proxy_worker.py --budget 14400 --class
    errors,cdx,dead` (same class set keeps `i`). Hits →
    `s60_seed_wd_hits.py --hits ingest/data/ats_seed/cdx_pools/
    s62_wd_hits.json`.
(c) **The techdir chain** — `python3 scripts/s63_netlify_chain/
    s63_chain_launcher.py --status`. Host: srbuhiartur73 (fresh; the
    aigc sites on it are DORMANT — never touch the other automation's
    sites). Cap 12/day × 240s. Kill: NETLIFY_STOP in the repo.
(d) **Harvest + seed each round AND after every drain checkpoint:**
    the grinder hits (fetch with the PAT!) → `s58_harvest_grinder.py
    --hits /tmp/hits.jsonl`; `s60_seed_pools.py` (now reads BOTH pool
    dirs — the S65 fix); `s60_seed_wd_hits.py --hits <wd_hits>`;
    `s61_tech_directory.py seed`. Then WAL-checkpoint + commit + push.
    report.json conflicts with the chain's legs: take ORIGIN's file +
    re-run the resolve/fold — the idempotent re-derivation IS the
    merge (A28.4).
(e) **THE CODE-RESIDENCE LAW** — every org-side code edit lands in
    the archive the same session:
    `python3 scripts/s65_residence_push.py <files>` (the API pusher).

## 1. State of the world

| Repo | Role | HEAD |
|------|------|------|
| **job-sourcing/pipeline** (org, PUBLIC) | THE runtime + the GHA engines + the chain state | the S65 commits |
| **GitLab ansgareutychisC/job-sourcing-research** | redundant backup | re-push at close (§2) |
| **strbtwc/job-sourcing-research** (private) | THE ARCHIVE (residence!) | the S65 code + tech_directory back-synced |
| **strbtwc/jsr-grinder** (public) | the grinder chain's code + state (grind branch) | cursor 59649 / hits 5999 (queue exhausted) |
| **strbtwc/job-explorer** (private) | THE UI | auto-shipped by mirror-ship |

**First files to read in a fresh session:** this file → `CONTEXT.md`
→ `PLAN.md` (S65 entry) → `worklog.md` bottom-up → `.agents/SKILL.md`
(§A29 newest) → `.agents/kb/domain-tech-directory.md` (S65 section).

## 2. Bootstrap commands

```bash
cat /home/sync/creds/gh_pat.txt                    # the PAT (durable)
# repo restore: the s65close tarball (fast) — OR the clone path
cd /home/z/work && tar xzf /home/sync/jsr-repo-git-s65close.tar.gz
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
C=$(git commit-tree $TREE -p $REMOTE_HEAD -m "S65 snapshot: …")
git update-ref refs/heads/gl-s65 $C && git push gitlab gl-s65:main
```

## 3. The S65 invariants (the newest — respect these)

1. **The sitemap-is-the-feed law (§A29.1):** check a board's
   /sitemap.xml (or /careers/sitemap.xml) BEFORE researching its
   XHR/API — six platforms already ride it (phenom/icims/avature/
   successfactors/eightfold/teamtailor).
2. **The silent-revert family (§A29.2):** the mirror's whole-tree
   forward rsync --delete reverts any org-side family the archive
   lacks — the back-sync rule + the post-mirror re-count are mandatory.
3. **The seeder read-path law (§A29.3):** when a lane's write dir
   moves, re-verify every consumer's read glob the same session.
4. **The rate-budgeted enumeration pattern (§A29.4):** qlever pages
   + checkpoints + resumes from the cache file.
5. **The earlier laws stand** (§A16–§A28: single-writer DB,
   cron-starvation, no-evidence-no-flip, code-residence,
   binary-relay, attribution-before-self-blame,
   actual-leg-time billing, fingerprint-then-fold, ...).

## 4. Next session's first moves

1. The pending live items (a)-(e) — engines, the wd worker, the chain,
   the harvest+seed.
2. The tier-6 resolve convergence (905 companies; the resolver +
   the chain grind the 265 new records + the homepage_error/
   custom_unknown classes).
3. The tier-6b waves from `wikidata_raw.json` (the enumerator
   resumes from the cache; emp>0-with-website is the next slice).
4. The js-app adapter research (~50 boards) + the fetch_error
   re-fingerprint at a quieter hour.
5. The drain's workday rows → the proxy worker's lane (the GHA-side
   429 wall class).

**Env/hygiene notes:** `index.commoncrawl.org` and `web.archive.org`
are TCP-refused from the sandbox (CDX runs on GHA); query.wikidata.org
walls BOTH the sandbox and the CDN POP — qlever.dev is the reachable
replica (rate-budgeted); Wikipedia 403s under load (route through the
proxies); the grinder hits' anonymous fetch 403s — send the PAT.
NEVER relaunch the chain on viviendagny; the chain host account's
other sites are the user's automation (dormant — leave untouched).
