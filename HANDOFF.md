# HANDOFF — Session Continuity (job-sourcing-research)

> **What this is:** the bootstrap + recovery doc for the NEXT session. Kept
> SHORT on purpose — it is rewritten at every session close. It is NOT
> the plan, NOT the history, NOT the knowledge base.

> **Doc map (who owns what):**
> | Question | Doc |
> |---|---|
> | Where are we, what's next? | **`PLAN.md`** (the S60 entry at the bottom + the open queue) |
> | Why was X decided? | `DECISIONS.md` · `ingest/DECISIONS.md` |
> | How do I run a session? | `.agents/SKILL.md` (§A24 is the newest law) |
> | What happened? | `worklog.md` (bottom-up; the S60 entry is latest) |
> | The discovery map | `audit/s57_discovery_audit/AUDIT-S57.md` + `.agents/kb/domain-enumeration-ceiling.md` |
> | The UI | github.com/strbtwc/job-explorer (`/roles` — auto-shipped by mirror-ship) |

> **State one-liner (2026-12-24, S60 close):** all four engines are
> SELF-RETRIGGERING (GitHub throttles high-frequency crons — the */20 and
> */2h schedules fired only ~3 runs/day; each lane now dispatches its own
> next leg): chain-grind (cursor 3690/59,649, ~184 employers/leg),
> slug-harvest (the 77 remaining older collections in ~2 days),
> ats-drain (16 legs/day on a 12,906-pending queue with the 22-platform
> merged registry), mirror-ship (#30 green after 7 failures — 4 stacked
> defects, see §3). DB 119,101 rows / 57,835 live / 12,906 pending.
> THE LAW OF THE ROUND: org-side CODE edits MUST be pushed to the private
> archive in the SAME session — the mirror's code-residence tripwire now
> fails loudly on any drift instead of silently reverting it.

**⚠️ READ FIRST — the credentials/backup situation:**
- **The GH PAT is LIVE** — it lives in `/home/sync/creds/gh_pat.txt` AND
  (now verified workflow-scoped, org-push-capable) in the repo remote url
  and the `GH_SHIP_PAT` org-repo secret. **Do not commit it** (the repo
  is public).
- **GitLab backup is CURRENT** (the snapshot-squash form — §2).
- The Netlify draft-deploy trigger telemetry: meter 355/300 (no growth —
  the draft class is confirmed unmetered, file-upload class, never runs
  a build). The Netlify BUILD chain self-resumes at the Jan 1 quota
  rollover.

**Pending live items (check FIRST):**
(a) **The engines** — verify chain-grind + slug-harvest still self-chain
    (each run should dispatch the next; if a chain died, dispatch one leg
    by API and it re-lights; the */20 cron is only a dead-man switch).
(b) **The pending queue** — the drain should be converting the 12,906
    pending rows to live/dead with real probes (16 legs/day cap). Check
    `SELECT status, COUNT(*) FROM directory GROUP BY status` — the
    'noprobe' class (109) is the honest no-contract label.
(c) **Harvest + seed each round:** `python3 scripts/s58_harvest_grinder.py
    --hits <grind-branch hits.jsonl>` (pull the grinder repo first) +
    `python3 scripts/s60_seed_wd_hits.py --hits <wd_hits.jsonl>` +
    `python3 scripts/s60_seed_pools.py` (the RA16-compliant CC-pool
    seeder) — then commit the DB (WAL-checkpoint first).
(d) **The wd pair lane** — 8,325 `tenant|wdN` pairs wait on the slow wd
    resolver (5 live triples so far); the January Netlify rollover adds
    the regional build pool back.
(e) **THE CODE-RESIDENCE LAW** — every org-side code edit gets pushed to
    the private archive (strbtwc/job-sourcing-research) IN THE SAME
    SESSION, or the mirror FAILS loudly (the tripwire) — never ignore
    that failure; it is the only thing standing between a session's code
    and a silent revert.

## 1. State of the world

| Repo | Role | HEAD |
|------|------|------|
| **job-sourcing/pipeline** (org, PUBLIC) | THE runtime + the GHA engine | the mirror heartbeat commit |
| **GitLab ansgareutychisC/job-sourcing-research** | redundant backup | re-push at close |
| **strbtwc/job-sourcing-research** (private) | THE ARCHIVE (residence!) | carries the whole S60 set |
| **strbtwc/jsr-grinder** (public) | the grinder chain's state (grind branch) | cursor 3690 / hits 502 |
| **strbtwc/job-explorer** (private) | THE UI | auto-shipped by mirror-ship |

**First files to read in a fresh session:** this file → `PLAN.md` (S60
entry at the bottom) → `worklog.md` bottom-up → `.agents/SKILL.md` (§A24
newest) → `.agents/kb/domain-enumeration-ceiling.md`.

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
leg via `secrets.GITHUB_TOKEN` + `actions: write`; the daily caps (90 /
100 / 16) are the only bounds. The drain gate: `python3 scripts/gha_drain.py
--counts` (the five-term predicate is probe-support-filtered now).

**GitLab push (the snapshot-squash form — NEVER force):**
```bash
TREE=$(git rev-parse main^{tree})
REMOTE_HEAD=$(git ls-remote gitlab refs/heads/main | cut -f1)   # verify first!
C=$(git commit-tree $TREE -p $REMOTE_HEAD -m "S60 snapshot: …")
git update-ref refs/heads/gl-s60 $C
git push gitlab gl-s60:main        # retry on WAF 403 (~1/3 block rate)
```
**Never trust a push loop's grep** — verify with
`git ls-remote gitlab refs/heads/main`.

## 3. The S60 invariants (the newest — respect these)

1. **The cron-starvation law (§A24.1):** GitHub throttles high-frequency
   crons on busy repos (measured: */20 and */2h → ~3 runs/day). The cron
   is a dead-man switch; the engine = the run self-dispatching the next
   leg (GITHUB_TOKEN + actions: write + a daily cap).
2. **The extraheader law (§A24.2):** actions/checkout embeds GITHUB_TOKEN
   as http.extraheader in the workspace config and it WINS over
   GIT_ASKPASS — pushes from the workspace silently ride the Actions App
   token (contents:write, CANNOT push workflow files). Unset it when a
   PAT must serve the push.
3. **The no-evidence-no-flip law (§A24.3):** a row with no probe contract
   is never claimed, never counted, never status-flipped ('noprobe' is
   the honest label). The drain's registry is the MERGED 22-platform set
   (batd.PROBES + scripts/s57_new_probes.py) — extend it THERE, never by
   seeding pendings of unregistered platforms.
4. **The code-residence law, with teeth (§A24.4):** org-side code edits
   are cache until made resident in the private archive — the mirror's
   tripwire now FAILS the round (naming every drifted file) instead of
   silently reverting. Never bypass it; align the archive instead.
5. **The earlier laws stand** (§A16-A23: the shard law, the egress
   matrix, the exhaustion instruments, the audit-then-refresh doctrine,
   the CC S3-direct law, the crawl-paths-not-hosts law, the
   census-as-probe pattern, the probe-gated seeding, the deploy-mortality
   class, the seek law, the SURT-form audit, the shape-vs-probe law, the
   INSERT-OR-IGNORE trap, the draft-deployment truth).

## 4. Next session's first moves

1. The pending live items (a)-(b): the engines + the pending-queue
   trajectory (the drain's live-count conversion rate is THE metric).
2. Harvest + seed (item (c)) — the grinder keeps landing hits, the pools
   keep landing slugs; the DB commit is the round's yield.
3. The S57/S55 queue tails that still stand: the name-derivation
   completion rides the grinder; the post-credit-reset round
   (CareerBuilder + Monster/SimplyHired); the state-bank custom watches.
4. If the mirror trips the code-residence tripwire: read its drift list,
   align the ARCHIVE (never force, never "fix" by reverting org code).

**Env/hygiene notes:** `index.commoncrawl.org` and `web.archive.org` are
TCP-refused from the sandbox but reachable through the relay;
`api.netlify.com` unreachable from the sandbox (fleet redeploy needs a
runner). The egress-matrix law: route blocked measurements through a
tiny org-repo diagnostic workflow. careerjet stays fail-soft. The CC
frontier: no collections exist beyond 2026-51 (checked 2026-12-23); the
discovery push = the older-collection back-catalogue + the LCA grinder.
