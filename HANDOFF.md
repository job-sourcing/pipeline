# HANDOFF — Session Continuity (job-sourcing-research)

> **What this is:** the bootstrap + recovery doc for the NEXT session. Kept
> SHORT on purpose — it is rewritten at every session close. It is NOT
> the plan, NOT the history, NOT the knowledge base.

> **Doc map (who owns what):**
> | Question | Doc |
> |---|---|
> | Where are we, what's next? | **`PLAN.md`** (the S64 entry at the bottom + the open queue) |
> | Why was X decided? | `DECISIONS.md` · `ingest/DECISIONS.md` |
> | How do I run a session? | `.agents/SKILL.md` (§A28 is the newest law) + `CONTEXT.md` (the standing context) |
> | What happened? | `worklog.md` (bottom-up; the S64 entry is latest) |
> | The Netlify fleet truth | `.agents/kb/domain-netlify-edge-proxy.md` (§8 the S64 billing correction) |
> | The tech-directory track | `.agents/kb/domain-tech-directory.md` (the S64 fold + adapter-queue section) |
> | The discovery map | `audit/s57_discovery_audit/AUDIT-S57.md` + `.agents/kb/domain-wayback-cdx.md` |
> | The UI | github.com/strbtwc/job-explorer (`/roles` — auto-shipped by mirror-ship) |

> **State one-liner (2026-12-26, S64 close):** all engines green —
> ats-drain #36+ self-chaining (pending ~30k), cdx-harvest #119+,
> chain-grind capped today (resumes UTC midnight), slug-harvest,
> mirror-ship (dispatched for the S64 archive residence). The wd proxy
> worker LIVE (i≈4k/10.3k, 141 new live this session). The techdir
> Netlify chain STOPPED at its cap (12/day after the billing fix — see
> below). The FOLD: 10 custom boards → ATS slugs; the adapter queue
> (294 boards fingerprinted); the phenom/teamtailor platform adapters
> live. DB **~163.7k rows / ~65.6k live / ~30k pending**.

**⚠️ READ FIRST — the billing truth (S64's headline):** free-account
draft builds bill the FULL leg wall-time (a 660s resolver leg ≈ 11 min;
the chain burned **187 min on viviendagny in one day**). Fix shipped:
240s legs + cap 12/day ≈ 48 min/day. **viviendagny is near-exhausted
for this period (ends 2027-01-01) — the next chain host MUST be a
fresh account.** The workhorse is the SESSION-side proxy passes (free
compute); the chain is the cross-session continuity lane only. The
user's other automation keeps burning (dennysanpablo +255 / MZ08 +266 /
dollartree +160 / cafesoleil +212 / ariellebridget3 +210 in 4.5h) —
not ours; never touch their sites.

**Pending live items (check FIRST):**
(a) **The engines** — dispatch one leg by API if any died: chain-grind
    (capped today, self-re-kicks after UTC midnight), ats-drain
    (self-chains; re-light after seeding per A27.4), cdx-harvest,
    slug-harvest, mirror-ship (daily 03:23/15:37 UTC).
(b) **The wd proxy worker** — dies with the sandbox; relaunch
    `python3 scripts/s62_wd_proxy_worker.py --budget 14400 --class
    errors,cdx,dead` (keep the same class set → keep `i`; reset `i`
    to 0 only when the class set changes). Hits →
    `s60_seed_wd_hits.py --hits ingest/data/ats_seed/cdx_pools/
    s62_wd_hits.json`.
(c) **The techdir chain** — `python3 scripts/s63_netlify_chain/
    s63_chain_launcher.py --status`. It stopped at the 12/day cap
    (state rides the repo). If work remains (homepage_error /
    custom_unknown classes) AND a fresh account exists, relaunch
    `--label <fresh>` (the alive-guard prevents double strands).
    NEVER relaunch on viviendagny this period.
(d) **Harvest + seed each round — AND after every drain checkpoint:**
    `s60_seed_pools.py` + `s60_seed_wd_hits.py --hits <wd_hits>` +
    `s61_tech_directory.py seed` + `s58_harvest_grinder.py --hits
    /tmp/hits.jsonl` (fetch the grinder hits with the PAT first — the
    anonymous raw fetch 403s). Then WAL-checkpoint + commit the DB.
    Report.json conflicts with the chain's legs: take ORIGIN's file
    then RE-RUN the fold (`s64_fold_hidden_ats.py`) + the resolve —
    the idempotent re-derivation IS the merge (A28.4).
(e) **THE CODE-RESIDENCE LAW** — every org-side code edit lands in the
    archive (strbtwc/job-sourcing-research) the same session
    (mirror-ship dispatch does it).

## 1. State of the world

| Repo | Role | HEAD |
|------|------|------|
| **job-sourcing/pipeline** (org, PUBLIC) | THE runtime + the GHA engines + the chain state | the S64 commits |
| **GitLab ansgareutychisC/job-sourcing-research** | redundant backup | re-push at close (§2) |
| **strbtwc/job-sourcing-research** (private) | THE ARCHIVE (residence!) | mirror-ship carries the S64 set |
| **strbtwc/jsr-grinder** (public) | the grinder chain's code + state (grind branch) | cursor 9660 / hits 1287 |
| **strbtwc/job-explorer** (private) | THE UI | auto-shipped by mirror-ship |

**First files to read in a fresh session:** this file → `CONTEXT.md`
→ `PLAN.md` (S64 entry) → `worklog.md` bottom-up → `.agents/SKILL.md`
(§A28 newest) → `.agents/kb/domain-tech-directory.md` (the S64 section).

## 2. Bootstrap commands

```bash
cat /home/sync/creds/gh_pat.txt                    # the PAT (durable)
git clone https://github.com/job-sourcing/pipeline.git /home/z/work/jsr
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
C=$(git commit-tree $TREE -p $REMOTE_HEAD -m "S64 snapshot: …")
git update-ref refs/heads/gl-s64 $C && git push gitlab gl-s64:main
```

## 3. The S64 invariants (the newest — respect these)

1. **The actual-leg-time billing law (§A28.1):** legs/day ×
   leg-budget = the daily minutes on a free account; keep the chain
   legs SHORT and the cap LOW; the session-side proxy passes are the
   workhorse. The chain host for the next period = a FRESH account.
2. **The fingerprint-then-fold law (§A28.2):** custom boards →
   platform-fingerprint (the queue artifact) → fold the known-ATS
   hiders via proxy-backed probes (+ the DB-evidence fallback for the
   wd instance-flakiness class).
3. **The platform-adapter generality law (§A28.3):** one adapter per
   platform covers all its boards (phenom sitemap / teamtailor
   jsonfeed / icims sitemap; eightfold+avature+successfactors queued).
4. **The concurrent-report-writer law (§A28.4):** take origin's file +
   re-run the idempotent passes — that IS the merge.
5. **The earlier laws stand** (§A16–§A27: single-writer DB,
   cron-starvation, no-evidence-no-flip, code-residence,
   binary-relay, attribution-before-self-blame, ...).

## 4. Next session's first moves

1. The pending live items (a)-(d) — engines, the wd worker, the
   chain (fresh host only), the harvest+seed.
2. The tier-5 resolve convergence (the S64 re-derivation pass may
   still be mid-flight in report.json — check the tier-5 records'
   statuses; re-run `s61_tech_directory.py resolve --tier 5` if the
   classes are still missing).
3. The adapter queue's queued research: eightfold (session-gated),
   avature (search-jobs form), successfactors (SAP), the icims
   sitemap adapter (Arm's pattern), the js-app class (~50 boards).
4. The expansion frontier: the Wikidata/DBpedia SPARQL enumeration
   (the English list sources are saturated — A28.5).
5. The drain's workday rows → the proxy worker's lane (the GHA-side
   429 wall makes them dead weight in the drain).

**Env/hygiene notes:** `index.commoncrawl.org` and `web.archive.org`
are TCP-refused from the sandbox (CDX runs on GHA); Wikipedia 403s
under load (route through the proxies); Amazon/Meta-class walls
refuse ALL datacenter egresses (the edge proxy passes them); the
grinder hits' anonymous fetch 403s — send the PAT; careerjet stays
fail-soft. Proxy latency today was HIGH (a 90-account meter sweep
exceeded 15 min — audit the key accounts instead).
