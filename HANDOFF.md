# HANDOFF — Session Continuity (job-sourcing-research)

> **What this is:** the bootstrap + recovery doc for the NEXT session. Kept
> SHORT on purpose — it is rewritten at every session close. It is NOT
> the plan, NOT the history, NOT the knowledge base.

> **Doc map (who owns what):**
> | Question | Doc |
> |---|---|
> | Where are we, what's next? | **`PLAN.md`** (the S61 entry at the bottom + the open queue) |
> | Why was X decided? | `DECISIONS.md` · `ingest/DECISIONS.md` |
> | How do I run a session? | `.agents/SKILL.md` (§A25 is the newest law) |
> | What happened? | `worklog.md` (bottom-up; the S61 entry is latest) |
> | The discovery map | `audit/s57_discovery_audit/AUDIT-S57.md` + `.agents/kb/domain-enumeration-ceiling.md` + **`.agents/kb/domain-wayback-cdx.md`** (new) |
> | The UI | github.com/strbtwc/job-explorer (`/roles` — auto-shipped by mirror-ship) |

> **State one-liner (2026-12-24, S61 close):** FIVE self-retriggering
> engines — chain-grind (cursor 4700/59,649, ~184 employers/leg), slug-
> harvest (the older CC collections, ~2.5 min each), ats-drain (16 legs/day
> on the pending queue), **cdx-harvest (the Wayback archive-union front +
> the wdx triple lane)**, mirror-ship. DB **157,271 rows / 61,004 live /
> 38,614 pending** (after re-applying the session's seedings on the drain's
> checkpoint base — see the single-writer law, §3.6). THREE new discovery fronts this round:
> the vendor customer-list front (+118 live), the CDX lane (first pools
> landed), and the NEW TRACK — **the tech-company directory** (210 curated
> employers → 70 ats_live, 34 job feeds / 2,701 listings, 74-company
> custom-adapter queue). THE LAW OF THE ROUND: code edits are archive-
> resident in the same session (the tripwire fails loudly otherwise).

**⚠️ READ FIRST — the credentials/backup situation:**
- **The GH PAT is LIVE** — `/home/sync/creds/gh_pat.txt` AND in the repo
  remote url and the `GH_SHIP_PAT` org secret. **Do not commit it** (the
  repo is public).
- **GitLab backup** is the snapshot-squash form (§2); /home/sync carries
  the tarball.
- The Netlify draft-deploy truth stands (file-upload class, never builds);
  the build chain resumes at the Jan 1 quota rollover.

**Pending live items (check FIRST):**
(a) **The engines** — chain-grind + slug-harvest + cdx-harvest must still
    self-chain (each run dispatches the next; the crons are dead-man
    switches). If a chain died, dispatch one leg by API and it re-lights.
(b) **The pending queue (42,092)** — the drain converts at 16 legs/day;
    seeding now outpaces conversion (7k+ pending per pool wave). Measure
    the live-count trajectory, then decide the leg cap (16→24?).
(c) **Harvest + seed each round — AND after every drain checkpoint:**
    `python3 scripts/s60_seed_pools.py` (reads CC + CDX pools) +
    `python3 scripts/s58_harvest_grinder.py --hits <hits.jsonl>` +
    `python3 scripts/s60_seed_wd_hits.py --hits <wd_hits.jsonl>` +
    `python3 scripts/s61_tech_directory.py seed` — then commit the DB
    (WAL-checkpoint first). THE SINGLE-WRITER LAW (§3.6): the drain's
    checkpoint commits ITS checkout-time DB over origin, so any session-side
    DB commit after that checkout is silently reverted — the seeders are
    idempotent, so re-running them after each checkpoint is the repair.
(d) **The tech directory** — `python3 scripts/s61_tech_directory.py run
    --budget 600` continues the resolve/fetch pass (resumable via
    `ingest/data/tech_directory/state.json`); the tier-4 second pass needs
    the Wikipedia-infobox homepages for the 98 homepage_error companies.
(e) **The wd proxy worker** — `python3 scripts/s62_wd_proxy_worker.py
    --budget 3600 --class errors,cdx,pairs,dead` continues the workday
    queues through the edge proxies (the hits file grows detached; the
    seeder picks it up idempotently). The proxies:
    /home/sync/netlify_edge_proxies.json (2 live, distinct egress IPs).
(e) **THE CODE-RESIDENCE LAW** — every org-side code edit gets pushed to
    the private archive (strbtwc/job-sourcing-research) IN THE SAME
    SESSION, or the mirror FAILS loudly (the tripwire) — never bypass it.

## 1. State of the world

| Repo | Role | HEAD |
|------|------|------|
| **job-sourcing/pipeline** (org, PUBLIC) | THE runtime + the GHA engine | the mirror heartbeat commit |
| **GitLab ansgareutychisC/job-sourcing-research** | redundant backup | re-push at close |
| **strbtwc/job-sourcing-research** (private) | THE ARCHIVE (residence!) | carries the whole S61 set |
| **strbtwc/jsr-grinder** (public) | the grinder chain's state (grind branch) | cursor 4700 / hits 635 |
| **strbtwc/job-explorer** (private) | THE UI | auto-shipped by mirror-ship |

**First files to read in a fresh session:** this file → `PLAN.md` (S61
entry at the bottom) → `worklog.md` bottom-up → `.agents/SKILL.md` (§A25
newest) → `.agents/kb/domain-wayback-cdx.md`.

## 2. Bootstrap commands

```bash
# 0) the PAT (durable, /home/sync survives)
cat /home/sync/creds/gh_pat.txt
# 1) the repo — clone or the /home/sync tarball
git clone https://github.com/job-sourcing/pipeline.git /home/z/work/jsr
# 2) deps + the baseline suite
cd /home/z/work/jsr/ingest && python3 -m pip install --break-system-packages -q -e ".[dev,jobspy]" \
  && python3 -m pip install --break-system-packages -q curl_cffi playwright-stealth pynacl
python3 -m pytest -q          # MUST pass fully (~3 min)
```
Lane status: `GITHUB_PAT=$TOKEN python3 scripts/lane_check.py [substring]`
**The self-retrigger law:** every engine run ends by dispatching the next
leg via `secrets.GITHUB_TOKEN` + `actions: write`; the daily caps are the
only bounds. The drain gate: `python3 scripts/gha_drain.py --counts`.

**GitLab push (the snapshot-squash form — NEVER force):**
```bash
TREE=$(git rev-parse main^{tree})
REMOTE_HEAD=$(git ls-remote gitlab refs/heads/main | cut -f1)   # verify first!
C=$(git commit-tree $TREE -p $REMOTE_HEAD -m "S61 snapshot: …")
git update-ref refs/heads/gl-s61 $C
git push gitlab gl-s61:main        # retry on WAF 403 (~1/3 block rate)
```
**Never trust a push loop's grep** — verify with `git ls-remote gitlab refs/heads/main`.

## 3. The S61 invariants (the newest — respect these)

1. **The CDX laws (§A25.1):** the Wayback CDX API — `showNumPages` answers
   a JSON array (not an int); `collapse=urlkey` applies AFTER pagination (a
   page-based walk yields collapsed empty pages — use the **resumeKey
   walk**); the json form carries the `fl` column name as a header row
   (strip "original"/"urlkey"); a 503/429 is the server's transient class —
   rest and retry, never treat it as an egress death (a real egress failure
   sets CDX_DONE and stops the chain).
2. **The tenant-host law (§A25.2):** for the tenant-host platforms the
   subdomain label IS the slug (greenhouse `X.greenhouse.io` measured live:
   tripadvisor/agoda/d2l/axiom); for the path platforms the first segment
   is the slug; an archived `/wday/cxs/<tenant>/<site>/` URL is a RESOLVED
   workday triple — the site is in the path, so the 429-throttled resolver
   is bypassed.
3. **The vendor-customer law (§A25.3):** a company named on an ATS
   vendor's own customer page is a high-prior slug for THAT platform — probe
   it against its own vendor (2 min of work, 118 new live boards measured).
4. **The tech-directory laws (§A25.4):** the probe is the evidence (a
   detected board must probe live before it seeds); the custom-site adapter
   emits JOB PATH SEGMENTS only (the loose forms matched `//jobs.apple.com`
   and app-store links); a tightened adapter that finds nothing must REMOVE
   its stale output; a fetch error keeps the last good file.
5. **The single-writer DB law (§A25.6):** the DB is a single-writer
   resource and the drain is the writer. Its checkpoint commits the
   checkout-time DB over origin — a session's DB commits made after that
   checkout are silently reverted (measured this round: 155k rows /
   59,511 live reverted to 119k / 60,829; the drain's own probes were
   kept, the session's seedings lost). The repair: the seeders are
   idempotent — re-run them on the checkpoint base (pools + grinder + wd +
   tech seed + vendor) and commit; never treat a local DB as authoritative.
6. **The earlier laws stand** (§A16-A24: the cron-starvation law, the
   extraheader law, the no-evidence-no-flip law, the code-residence law
   with teeth, the failure-message honesty law, and the rest).

## 4. Next session's first moves

1. The pending live items (a)-(b): the engines + the drain trajectory
   (the live-count is THE metric; the pending queue is growing — decide the
   leg cap from data).
2. Harvest + seed (item (c)) — the pools keep landing (CC + CDX), the
   grinder keeps landing hits.
3. The tech directory continuation (item (d)) + the custom-adapter queue
   (Apple/Netflix/Adobe/Google/Amazon/Meta first — their career-site APIs
   are the marquee builds; the 36 homepage_error companies need a
   runner-egress resolve pass).
4. If the mirror trips the code-residence tripwire: read its drift list,
   align the ARCHIVE (never force, never "fix" by reverting org code).

**Env/hygiene notes:** `index.commoncrawl.org` and `web.archive.org` are
TCP-refused from the sandbox (the CDX lane runs on a GHA runner); relay
routes are dead (site-not-found). Amazon/Meta/others refuse the sandbox IP
(the tech directory's homepage_error class). careerjet stays fail-soft.
The CC frontier: no collections beyond 2026-51; the discovery push is the
older-collection back-catalogue + the Wayback CDX lane + the vendor front
+ the LCA grinder.
