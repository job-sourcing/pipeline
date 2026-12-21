# HANDOFF — Session Continuity (job-sourcing-research)

> **What this is:** the bootstrap + recovery doc for the NEXT session. Kept
> SHORT on purpose — it is rewritten at every session close. It is NOT
> the plan, NOT the history, NOT the knowledge base.

> **Doc map (who owns what):**
> | Question | Doc |
> |---|---|
> | Where are we, what's next? | **`PLAN.md`** (the S57 round entry + the open queue at the very bottom) |
> | Why was X decided? | `DECISIONS.md` · `ingest/DECISIONS.md` |
> | How do I run a session? | `.agents/SKILL.md` (§A20 is the newest law) |
> | What happened? | `worklog.md` (bottom-up; the S57 entry is latest) |
> | The discovery map | **`audit/s57_discovery_audit/AUDIT-S57.md`** + `.agents/kb/domain-enumeration-ceiling.md` |
> | The UI | github.com/strbtwc/job-explorer (`/roles` — auto-shipped by mirror-ship) |

> **State one-liner (2026-12-21, S57 close):** the second-pass discovery
> round — the relay outage repaired (the whole Netlify fleet was dead;
> the production site url + a second bearer revived it), the CC seek
> harvester built (binary search over the sorted cluster.idx — 26
> platforms × 16 collections = 75,756 slugs), 5 new probe contracts
> (personio/teamtailor/jazzhr/recruitee/pinpoint), **seed_s57() live**:
> the directory is at **108,272 rows / 51,751 live boards / 1.62M jobs**
> (from 74,914 / 39,012 / 1.24M). Suite **2,801 green**. AUDIT-S57.md has
> the measured live rates and the enumeration ceiling.

**⚠️ READ FIRST — the credentials/backup situation:**
- **The GH PAT is LIVE** (re-minted by the user this session). It lives in
  `/home/sync/creds/gh_pat.txt` AND in the git remote url. **Do not commit
  it** (the repo is public). If a fresh session 401s, read that file.
- **GitLab backup is CURRENT** (the `snapshot-squash` form — see §2).
- The relay is ALIVE again but on a **single point of failure**: the
  production site url (`fetchkit-fleet.netlify.app`) is the only live
  route; `api.netlify.com` is unreachable from the sandbox, so the fleet
  cannot be redeployed from here — that needs a runner egress.

**Pending live items (check FIRST):**
(a) **The drain on the 22,176 pending rows** — dispatched at close; the
    6,891 icims rows will dead-classify (measured NXDOMAIN), 7,873
    workable shells, and jazzhr/rippling/mokahr/pinpoint/taleo are
    unverified. `scripts/gha_drain.py --counts` for the read-only gate.
(b) **The remaining verification queue** — `python3 scripts/s57_verify_pools.py
    --ats {lever,taleo,jazzhr,rippling,recruitee,pinpoint,trakstar,isolved}
    --pools /tmp/s57/seek/UNION.json --out /tmp/s57/verify/full_$p.json`
    (the UNION.json is ephemeral — re-harvest with
    `scripts/s57_harvest_bg.sh` if /tmp is gone; ~3 min/collection).
(c) **The S55 post-credit-reset round** (the firecrawl window is OPEN) —
    the CareerBuilder adapter + Monster/SimplyHired probes. Untouched two
    rounds running; the discovery work was keyless by design.
(d) The state/local job-bank class (CalCareers + NYC as `custom:` board
    watches) — still standing from S55.

## 1. State of the world

| Repo | Role | HEAD |
|------|------|------|
| **job-sourcing/pipeline** (org, PUBLIC) | THE source-of-truth + the GHA runtime | `f6cd93f` (S57-E) |
| **GitLab ansgareutychisC/job-sourcing-research** | redundant backup | current at the S57-B snapshot; re-push after the last commit |
| **strbtwc/job-explorer** (private) | THE UI | auto-shipped by mirror-ship (org-side, alive) |

**First files to read in a fresh session:** this file → `PLAN.md` (S57
entry at the bottom) → `worklog.md` bottom-up → `.agents/SKILL.md` (§A20
newest) → `audit/s57_discovery_audit/AUDIT-S57.md` →
`.agents/kb/domain-enumeration-ceiling.md` (the per-platform discovery map).

## 2. Bootstrap commands

```bash
# 0) the PAT (durable, /home/sync survives; the repo does not carry it)
cat /home/sync/creds/gh_pat.txt
# 1) the repo — clone or restore from the /home/sync tarball
git clone https://github.com/job-sourcing/pipeline.git /home/z/work/jsr
# 2) deps
cd /home/z/work/jsr/ingest && python3 -m pip install --break-system-packages -q -e ".[dev,jobspy]" \
  && python3 -m pip install --break-system-packages -q curl_cffi playwright-stealth pynacl
python3 -m pytest -q          # MUST be 2,801 passed (~3 min)
```
Lane status: `GITHUB_PAT=$TOKEN python3 scripts/lane_check.py [substring]`
The drain gate (read-only): `python3 scripts/gha_drain.py --counts`
**The cache is SHARDED** — the store: `scripts/jd_store.py`; the merge
tool: `scripts/jd_cache_merge.py`; NEVER resurrect a monolith.

**GitLab push (the working form — NEVER force, and a direct push is
REJECTED "shallow update not allowed" because the local clone is shallow):**
```bash
# the snapshot-squash: one commit whose parent is the CURRENT remote head
TREE=$(git rev-parse main^{tree})
REMOTE_HEAD=$(git ls-remote gitlab refs/heads/main | cut -f1)   # verify first!
C=$(git commit-tree $TREE -p $REMOTE_HEAD -m "S57 snapshot: …")
git update-ref refs/heads/gl-s57 $C
git push gitlab gl-s57:main        # retry on WAF 403 (~1/3 block rate)
```
**Never trust a push loop's grep** — "main -> s57" can match a REJECTION
line. Verify with `git ls-remote gitlab refs/heads/main`.

## 3. The S57 invariants (new pins — respect these)

1. **The seek law (§A20.1):** a sorted plain-text index on object storage is
   a searchable database — binary-search it with Range reads. Broad scan →
   download the idx; deep scan → seek.
2. **The SURT-form audit law (§A20.2):** a 0-yield platform is a hypothesis
   to check, not a verdict (personio 128 → 5,348 was a wrong TLD path form).
3. **The shape-vs-probe law (§A20.3):** a pool must be probe-SHAPED, not
   merely probe-covered — workday is held out (bare tenants vs the triple).
4. **The INSERT-OR-IGNORE trap (§A20.4):** every upsert must cover the full
   status set it upgrades; "0 new on a re-run that should have changed" is a
   bug signal (seed_s57's pending arm).
5. **The deploy-mortality law (§A20.5):** ephemeral per-deploy hosts die
   together and fail SOFT; the production site url is the durable route and
   may take a different bearer.
6. **§A16-A19 laws unchanged** (the shard law, the egress matrix, the
   exhaustion instruments, the audit-then-refresh doctrine, the CC S3-direct
   law, the crawl-paths-not-hosts law, the census-as-probe pattern, the
   probe-gated seeding law, the fixed-date time-bomb class).

## 4. Next session's first moves

1. The pending live items (a)-(c); the drain first (it is already running).
2. The S57 queue in PLAN's tail: the remaining verification queue, the
   workday triple lane, the name-derivation run (the only route for the
   platforms CC misses), the 12 older CC collections, the relay redeploy.
3. The S55 open queue items that still stand: the post-reset build round,
   the state-bank `custom:` watches, the kit blob redesign + SMB re-vendor.

**Env/hygiene notes:** `index.commoncrawl.org` and `web.archive.org` are
TCP-refused from the sandbox but reachable through the repaired relay;
`api.netlify.com` is unreachable from the sandbox (the fleet cannot be
redeployed here). Wayback CDX works with `matchType=prefix` (the `domain`
form times out) and 503s under load — an opportunistic lane only. The
workday CXS endpoint 429s within seconds from the sandbox — the drain's own
cadence is the right place for it. careerjet stays fail-soft
session-side-only. The amcrest quarantine marker carries direct-mode
evidence; delete only after the kit relay gains a long-body route.
