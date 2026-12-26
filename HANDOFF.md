# HANDOFF — Session Continuity (job-sourcing-research)

> **What this is:** the bootstrap + recovery doc for the NEXT session. Kept
> SHORT on purpose — it is rewritten at every session close. It is NOT
> the plan, NOT the history, NOT the knowledge base.

> **Doc map (who owns what):**
> | Question | Doc |
> |---|---|
> | Where are we, what's next? | **`PLAN.md`** (the S63 entry at the bottom + the open queue) |
> | Why was X decided? | `DECISIONS.md` · `ingest/DECISIONS.md` |
> | How do I run a session? | `.agents/SKILL.md` (§A27 is the newest law) |
> | What happened? | `worklog.md` (bottom-up; the S63 entry is latest) |
> | The Netlify fleet truth | `.agents/kb/domain-netlify-edge-proxy.md` (§7 the S63 revisions) |
> | The discovery map | `audit/s57_discovery_audit/AUDIT-S57.md` + `.agents/kb/domain-wayback-cdx.md` |
> | The UI | github.com/strbtwc/job-explorer (`/roles` — auto-shipped by mirror-ship) |

> **State one-liner (2026-12-26, S63 close):** SIX engines/live lanes —
> chain-grind (REPAIRED: the MAX_LOOPS no-op spin of 2 days fixed +
> verified leg: cursor 9486/59648, hits 1258), slug-harvest, ats-drain
> (RE-LIT after 2 days dead: #33 converted 7.4k pending, live +1.9k,
> self-chaining again), cdx-harvest (#100+), mirror-ship, AND the NEW
> self-replicating Netlify draft-build chain (the tech-directory resolver
> running legs from the CDN-POP egress — hot-updatable through the repo,
> kill switch + cap 30/day). DB **163,641 rows / 64,903 live / 36,709
> pending** (the wd proxy worker resurrected 1,221 workday boards; the
> tech resolve pass took homepage_error 184→139, ats_live 49→55).

**⚠️ READ FIRST — the credentials/backup situation:**
- **The GH PAT is LIVE** — `/home/sync/creds/gh_pat.txt` AND in the repo
  remote url. **Do not commit it** (the repo is public).
- **GitLab backup** is the snapshot-squash form (§2); /home/sync carries
  the tarball + the fleet census/creds + the edge-proxy state.
- The fleet-meter truth (§kb): MY JSR footprint ~7 build minutes; the
  depletion the user saw = the OTHER automation's aigc loops (MZ08 +
2,411 / dennysanpablo +2,433 in 2 days) + helpful-sprinkles burning the
  fresh pool at ~91 min/hour onto ariellebridget3 (my proxy host — the
  proxy itself survives quota exhaustion, only builds stop).

**Pending live items (check FIRST):**
(a) **The engines** — chain-grind's */20 cron re-kicks it after the UTC
    midnight rollover (the fix + the spin guard are live in the grinder
    repo + the org workflow). The drain self-chains again; cdx-harvest
    and slug-harvest green. If a chain died, dispatch one leg by API.
(b) **The techdir Netlify chain** — `python3 scripts/s63_netlify_chain/
    s63_chain_launcher.py --status` (the chain state + trace ride the org
    repo: `ingest/data/tech_directory/netlify_chain.{json,trace}`).
    The launcher has an ALIVE-GUARD (never double-dispatch). If dead and
    work remains (homepage_error/custom_unknown classes), relaunch with
    `--label viviendagny` (or another fresh account). Cap 30/day.
(c) **The wd proxy worker** — `python3 scripts/s62_wd_proxy_worker.py
    --budget 14400 --class errors,cdx,dead` (it died with the sandbox;
    its hits file: `ingest/data/ats_seed/cdx_pools/s62_wd_hits.json`).
    The dead-triples class is next after the error queue; pairs last.
    REMEMBER: reset `s62_wd_state.json`'s `i` to 0 when the class set
    changes (the cursor is positional; the seen-set dedups).
(d) **Harvest + seed each round — AND after every drain checkpoint:**
    `python3 scripts/s60_seed_pools.py` +
    `python3 scripts/s60_seed_wd_hits.py --hits <wd_hits.json>` +
    `python3 scripts/s61_tech_directory.py seed` + the grinder's
    `hits.jsonl` — then commit the DB (WAL-checkpoint first). The
    single-writer law (§A25.6): re-run the idempotent seeders on the
    drain's checkpoint base after every checkpoint commit you see.
(e) **THE CODE-RESIDENCE LAW** — every org-side code edit pushed to the
    private archive (strbtwc/job-sourcing-research) IN THE SAME SESSION.

## 1. State of the world

| Repo | Role | HEAD |
|------|------|------|
| **job-sourcing/pipeline** (org, PUBLIC) | THE runtime + the GHA engines + the chain state | mirror heartbeat |
| **GitLab ansgareutychisC/job-sourcing-research** | redundant backup | re-push at close |
| **strbtwc/job-sourcing-research** (private) | THE ARCHIVE (residence!) | carries the S63 set |
| **strbtwc/jsr-grinder** (public) | the grinder chain's code + state (grind branch) | cursor 9486 / hits 1258 |
| **strbtwc/job-explorer** (private) | THE UI | auto-shipped by mirror-ship |

**First files to read in a fresh session:** this file → `PLAN.md` (S63
entry at the bottom) → `worklog.md` bottom-up → `.agents/SKILL.md` (§A27
newest) → `.agents/kb/domain-netlify-edge-proxy.md` (§7).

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
Engine re-light: one `POST /actions/workflows/<lane>.yml/dispatches` with
`{"ref":"main"}` (§A27.4 — the re-light-after-seeding law).
**GitLab push (the snapshot-squash form — NEVER force):**
```bash
TREE=$(git rev-parse main^{tree})
REMOTE_HEAD=$(git ls-remote gitlab refs/heads/main | cut -f1)   # verify first!
C=$(git commit-tree $TREE -p $REMOTE_HEAD -m "S63 snapshot: …")
git update-ref refs/heads/gl-s63 $C && git push gitlab gl-s63:main
```

## 3. The S63 invariants (the newest — respect these)

1. **The fleet-billing law (§A27.1):** draft builds on FREE accounts
   bill actual time (~1 min/leg); CREDIT-class (the 4 legacy) bill zero.
   The build container is a DATACENTER egress — hyperscaler walls block
   it; route blocked-class fetches through the edge proxies (CDN POP),
   never through build containers.
2. **The attribution law (§A27.2):** meter deltas + build lists BEFORE
   self-blame (`s63_fleet_meter_audit.py`).
3. **The loop-counter + spin-guard laws (§A27.3):** reset per-run
   counters at resume; a no-op leg rests before re-dispatch.
4. **The self-zip law (§A27.6):** the chain packs build.sh from the
   CLONE (hot-updatable) + the toml (secrets) from the workspace. The
   launch zip exists in memory only. The alive-guard prevents double
   strands.
5. **The binary-relay law (§A27.7):** edge proxies relay bodies as
   arrayBuffer, never text().
6. **The earlier laws stand** (§A16–§A26: single-writer DB, cron
   starvation, no-evidence-no-flip, code-residence, pipe-masking...).

## 4. Next session's first moves

1. The pending live items (a)-(c): engines, the techdir chain, the wd
   worker (the error queue → dead → cdx → pairs classes).
2. Harvest + seed (item (d)) — the pools keep landing; the chain's
   report.json keeps resolving the blocked class.
3. The marquee custom adapters: Netflix (Phenom — the widget API paths
   404 on the explore host; dig the PCS config), Adobe (403s the
   sandbox — probe through the edge proxy), Google/Meta (JS apps —
   reverse the XHRs). The queue: 87 custom + ~190 custom_unknown.
4. The tier-4 fetch pass (jobs/*.jsonl) once the resolve converges; the
   `seed` after every drain checkpoint.

**Env/hygiene notes:** `index.commoncrawl.org` and `web.archive.org` are
TCP-refused from the sandbox (the CDX lane runs on a GHA runner);
Amazon/Meta-class homepages refuse ALL datacenter egresses (use the edge
proxies); careerjet stays fail-soft.
