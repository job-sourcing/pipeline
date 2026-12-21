# HANDOFF — Session Continuity (job-sourcing-research)

> **What this is:** the bootstrap + recovery doc for the NEXT session. Kept
> SHORT on purpose — it is rewritten at every session close. It is NOT the
> plan, NOT the history, NOT the knowledge base.

> **Doc map (S13 separation — who owns what):**
> | Question | Doc |
> |---|---|
> | Where are we, what's next? | **`PLAN.md`** (the S55 round entry + the open queue is at the bottom) |
> | Why was X decided? | `DECISIONS.md` · `ingest/DECISIONS.md` |
> | How do I run a session? | `.agents/SKILL.md` (§A18 is the newest law) |
> | What happened? | `worklog.md` (bottom-up; the S55 entry is latest) |
> | The S55 audit | **`audit/s55_pipeline_audit/AUDIT-S55.md`** |
> | The UI | github.com/strbtwc/job-explorer (`/roles` — auto-shipped by mirror-ship) |

> **State one-liner (2026-12-17, S55 close):** the FULL pipeline +
> sourcing-strategy + collection audit shipped (AUDIT-S55.md — the
> per-class exhaustion matrix + the two reusable instruments
> scripts/s55_source_health.py / s55_gap_probes.py); three in-session
> fixes live and verified on the runner (fetch_jooble's zenrows POST
> fallback for the Azure-egress block — dmm's 2,723 rows were decaying
> to zero; fetch_wn the WorkingNomads keyless feed — the Aug audit's
> never-built long tail #1; the pm l0 date fix — 62 garbage-dated rows,
> F8's twin). PM sweep run 67 verified live: jooble ok, wn ok (new
> source in production), 0 garbage dates in the bundle, li/gj/adzuna
> green in that window. Suite 2,741. Overnight cycles all green
> (jd-refetch 328, mirror-ship 3, all four sweeps, board watches).

**Pending live items (check FIRST):**
(a) **The post-credit-reset round (Dec 22-30)** — the firecrawl fleet's
    billing periods roll (1000 credits/key): build the CareerBuilder
    firecrawl adapter (VERIFIED 4.2KB SERP — the probe evidence is in
    AUDIT-S55 §B.2), probe Monster (needs JS-render tuning; 141B shell)
    + SimplyHired (CF-challenged), verify the gj L3 harvest, check
    jooble pages-2+ restoration, probe muse via firecrawl.
(b) **The Saturday 12:20Z fc_relay slot (Dec 19)** — the jooble
    detail-page class + the shrink ladder drain check.
(c) **gj-dormant-watch re-dispatch after Dec 22** (rides the credit
    reset; 2/4 boards 500/truncated under the crunch — documented).
(d) **The gen/gtm sweeps' wn harvest check** — pm's family gate keeps
    0 of the all-roles feed by design; gen (Thu) / gtm (Mon) should
    retain wn rows (verify the first bundle with wn-source rows).
(e) **The state/local job-bank build (next session)** — CalCareers +
    NYC probed keyless (AUDIT-S55 §B.2); the `custom:` board-watch
    lane is the design.

## 1. State of the world

| Repo | Role | HEAD |
|------|------|------|
| **this repo** (private archive) | THE source-of-truth | S55 close, pushed |
| **job-sourcing/pipeline** (org, PUBLIC) | THE GHA runtime (sole) | mirror `0f3311319`+ (S55 code live; pm run 67 verified) |
| **strbtwc/job-explorer** (private) | THE UI | auto-shipped by mirror-ship |
| **GitLab** | redundant backup | **RESTORED (S55 close)** — push verified HEAD=7808ac10; the auth form is `https://oauth2:GLPAT@gitlab.com/...` (the bare-token form fails as an auth-flavored 404 — the "project not found" was the AUTH, not the project) |

**First files to read in a fresh session:** this file → `PLAN.md`
(S55 entry at the bottom) → `worklog.md` bottom-up → `.agents/SKILL.md`
(§A18 newest) → `audit/s55_pipeline_audit/AUDIT-S55.md`.

## 2. Bootstrap commands

```bash
TOKEN=$(grep -oP 'https://\K[^@]+(?=@github.com)' /home/z/my-project/.git/config)
git clone https://$TOKEN@github.com/strbtwc/job-sourcing-research.git /home/z/work/jsr
cd /home/z/work/jsr/ingest && python3 -m pip install --break-system-packages -q -e ".[dev,jobspy]" \
  && python3 -m pip install --break-system-packages -q curl_cffi playwright-stealth pynacl
python3 -m pytest -q          # MUST be 2,741 passed (~3 min)
```
Mirror (session-side; the ORG's mirror-ship lane does this daily):
`GITHUB_PAT=$TOKEN MIRROR_SRC=/home/z/work/jsr MIRROR_DEST=<org-clone> bash scripts/build_public_mirror.sh`
(the clones live under /home/z/work/ — NEVER /home/z/my-project, the
watchdog path; NOTE: /home/z/my-project holds a parked job-explorer
clone — always `git -C /home/z/work/jsr`).
Lane status: `GITHUB_PAT=$TOKEN python3 scripts/lane_check.py [substring]`.
The drain gate (read-only): `python3 scripts/gha_drain.py --counts`.
**The cache is SHARDED** — the store: `scripts/jd_store.py`; the merge
tool: `scripts/jd_cache_merge.py`; NEVER resurrect a monolith.

## 3. The S55 invariants (new pins — respect these)

1. **The egress-block matrix (§A18.1):** a source's reachability is a
   matrix (source × egress), never a boolean — careerjet is
   session-side-only (blocked on ALL cloud egresses); jooble's
   Azure block has the zenrows POST fallback (page-1, 25-call/run
   budget); probe every egress before declaring a source dead.
2. **The exhaustion instruments (§A18.2):** s55_source_health.py +
   s55_gap_probes.py are reusable — re-run them on any future "are we
   exhausting X" ask; the coverage verdict is per-class, never a %.
3. **The A16/A17 invariants unchanged:** the shard law, the
   all-or-nothing write, the family run-order, the truncation-class
   verdicts, the audit-then-refresh law.

## 4. Next session's first moves

1. The pending live items above (the post-reset build round is the
   big one — the queue with probe evidence is AUDIT-S55 §E).
2. The standing owner items: the agent-fetch-kit blob redesign
   (restores usajobs/builtin/muse + the long-page class), the SMB
   re-vendor (due Dec-21, the sibling-repo sources), the M1 quarantine
   re-probe lane, the error-kind taxonomy. (GitLab = RESOLVED S55 —
   keep the oauth2: form in future closes.)
3. The state/local job-bank class (CalCareers + NYC as `custom:`
   board watches) + JustRemote/DailyRemote adapters (SSR probes done).

**Env/hygiene notes:** the firecrawl fleet self-heals Dec 22-30 (17/18
keys at 0 credits; the live key had 578). The amcrest quarantine
marker carries direct-mode evidence — delete only after the kit relay
gains a long-body route. careerjet stays fail-soft on the runner
(session-side-only source). The zenrows pool = 11 trial keys, the
jooble fallback burns ≤25 calls/run.
