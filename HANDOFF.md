# HANDOFF — Session Continuity (job-sourcing-research)

> **What this is:** the bootstrap + recovery doc for the NEXT session. Kept
> SHORT on purpose — it is rewritten at every session close. It is NOT
> the plan, NOT the history, NOT the knowledge base.

> **Doc map (S13 separation — who owns what):**
> | Question | Doc |
> |---|---|
> | Where are we, what's next? | **`PLAN.md`** (the S56 round entry + the open queue at the very bottom) |
> | Why was X decided? | `DECISIONS.md` · `ingest/DECISIONS.md` |
> | How do I run a session? | `.agents/SKILL.md` (§A19 is the newest law) |
> | What happened? | `worklog.md` (bottom-up; the S56 entry is latest) |
> | The S56 audit | **`audit/s56_discovery_audit/AUDIT-S56.md`** |
> | The UI | github.com/strbtwc/job-explorer (`/roles` — auto-shipped by mirror-ship) |

> **State one-liner (2026-12-21, S56 close):** the Scenario-2
> tenant-discovery round shipped — Common Crawl S3-direct (8
> collections × 13 platforms: GH +1,363 verified-live / ashby +1,031 /
> lever +61 / 535 taleo pairs → 380 live), the Workable XML-feed
> census (4,887 companies / 153,040 postings — the complete tenant
> enumeration), the LCA name-derivation prober (4.5% live-hit rate),
> 3 new probe contracts + seed_s56(); the DB at 74,914 rows (+14,478);
> suite 2,765 green. The review hardening round caught the
> mass-kill class (probe-less pending pools dropped). AUDIT-S56.md
> has the four-front verdicts (crt.sh dead-by-wildcard; SERP
> dead-by-tooling; jobvite 96% dead; sapsf zero vendor-domain boards).

**⚠️ THE PAT SITUATION (read first):** the GH PAT is DEAD (both
`ghp_vPJuWz…` forms 401 on /user — rotated after Dec-17). This
session worked off the PUBLIC org repo (job-sourcing/pipeline —
reachable, lanes alive at HEAD 2b4745b) + the S55-close tarball.
**Ask the user for a fresh GH PAT** — everything PAT-gated (org
push, GHA dispatch, the private-archive pull) waits on it.

**The backup topology NOW:**
- **GitLab mirror = the backup channel of record:**
  `https://oauth2:glpat-Ns4uSEkd4WGDXFdzCosDn2M6MQpvOjEKdTpwNjQwOA8.01.1712mhghp@gitlab.com/ansgareutychisC/job-sourcing-research.git`
  (PRIVATE; user ansgareutychisC). Branch `main` = the living
  lineage (the S56 squash 6adce91 on the orphan-snapshot baseline
  c815566). WAF 403s ~1/3 — retry loops. **Push form (the
  shallow-update trap — verified):** the org-history branch is a
  SHALLOW clone and GitLab REJECTS shallow pushes; the working
  pattern is the snapshot-squash: `git checkout -b snap gl-snapshot
  && git checkout main -- . && git add -A && git commit && git push
  gitlab snap:main` — NEVER force.
- Local tree: /home/z/work/jsr (the org-history lineage; the GH
  remote is dead-weight until the PAT returns).
- /home/sync: the S56-close tarball + doc copies (PLAN/SKILL/HANDOFF).

**Pending live items (check FIRST):**
(a) **The derivation full run** — scripts/s56_name_derivation.py was
    running bg (41.5k/100k probes, 1,794 hits at close). If
    /tmp/s56/deriv_gh_full.json exists, harvest → a 4th seed file
    (verify+seed_s56 the new slugs); else rerun (seed=42 is
    deterministic, ~3.5h bg, then the lever/ashby variants).
(b) **The org push (PAT-gated)** — after the user re-mints: push
    main to the org repo, dispatch ats-drain, watch the first leg
    classify the 6,756 pending pool (the probe contracts: probe-less
    pools were DROPPED — see AUDIT-S56 §C).
(c) **The workable feed re-fetch** (~120MB tail; rerun
    scripts/s56_workable_census.py — writes the DICT form now).
(d) **The S55 queue's post-credit-reset round (Dec 22-30)** — the
    firecrawl fleet resets (CareerBuilder adapter + Monster/
    SimplyHired probes + jooble pages-2+ + the muse probe + the gj
    L3 harvest check). UNTOUCHED by S56 (the discovery charter was
    keyless by design). The credit window is OPEN by next session.
(e) The state/local job-bank class (CalCareers + NYC as custom:
    board watches) — the S55 next-session item still standing.

## 1. State of the world

| Repo | Role | HEAD |
|------|------|------|
| **this repo** (local + GitLab `s56` branch) | THE source-of-truth | S56 close, pushed to GitLab |
| **job-sourcing/pipeline** (org, PUBLIC) | THE GHA runtime (sole) | org 2b4745b (Dec-21 lanes alive; PAT-blocked for pushes) |
| **strbtwc/job-explorer** (private) | THE UI | auto-shipped by mirror-ship (org-side, alive) |
| **GitLab ansgareutychisC/job-sourcing-research** | redundant backup (NOW PRIMARY while GH PAT dead) | s56 branch current |

**First files to read in a fresh session:** this file → `PLAN.md`
(S56 entry at the bottom) → `worklog.md` bottom-up → `.agents/SKILL.md`
(§A19 newest) → `audit/s56_discovery_audit/AUDIT-S56.md`.

## 2. Bootstrap commands

```bash
GLPAT='glpat-Ns4uSEkd4WGDXFdzCosDn2M6MQpvOjEKdTpwNjQwOA8.01.1712mhghp'
git clone "https://oauth2:${GLPAT}@gitlab.com/ansgareutychisC/job-sourcing-research.git" /home/z/work/jsr
# (retry on WAF 403s — ~1/3 block rate; the orphan-snapshot baseline
#  is branch main if s56 is missing)
cd /home/z/work/jsr/ingest && python3 -m pip install --break-system-packages -q -e ".[dev,jobspy]" \
  && python3 -m pip install --break-system-packages -q curl_cffi playwright-stealth pynacl
python3 -m pytest -q          # MUST be 2,765 passed (~3 min)
```
Lane status: `GITHUB_PAT=$TOKEN python3 scripts/lane_check.py [substring]`
(needs a live PAT — dead until re-minted; the org's public runs are
readable unauthenticated via api.github.com at 60req/hr).
The drain gate (read-only): `python3 scripts/gha_drain.py --counts`.
**The cache is SHARDED** — the store: `scripts/jd_store.py`; the merge
tool: `scripts/jd_cache_merge.py`; NEVER resurrect a monolith.

## 3. The S56 invariants (new pins — respect these)

1. **The probe-gated seeding law (§A19.4):** pending pools seed only
   ATSes in the PROBES registry; test_s56_pool_probe_pin enforces.
2. **The census-as-probe pattern (§A19.3):** missing-from-census is
   'shell' never 'dead'; feeder/reader shape pinned; name-slugs get
   normalization-tolerant lookup + the board_url hostname guard.
3. **The shell status** is now vocabulary: live/dead/error/pending/
   shell — the refresh:dead class covers it (95-day), drain telemetry
   + needs_work mirror it, and gha_drain's stats_line prints it.
4. **§A16-A18 laws unchanged** (the shard law, the egress matrix, the
   exhaustion instruments, the audit-then-refresh doctrine).

## 4. Next session's first moves

1. The pending live items above (a)-(c); the PAT ask FIRST.
2. The S55 open queue items that still stand: the post-reset build
   round (credit window now open), the state-bank custom: watches,
   the kit blob redesign + SMB re-vendor owner items.
3. The S56 queue in PLAN's tail: the workday wdN-resolution lane,
   the personio/ultipro probe contracts, the taleo alias-pair export
   dedup, the derivation lever/ashby variants.

**Env/hygiene notes:** the firecrawl credit window IS open (Dec 22-30
resets) — the post-reset build round is live next session. The
workable JSON API hard-429s past ~1,160 pages (limit=20) — the feed
is the census surface. index.commoncrawl.org stays TCP-refused
(S3-direct is the doctrine, §A19.1). The amcrest quarantine marker
carries direct-mode evidence; delete only after the kit relay gains
a long-body route. careerjet stays fail-soft session-side-only.
