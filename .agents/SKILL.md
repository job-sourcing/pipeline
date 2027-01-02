# SKILL.md — Job-Sourcing & Application Automation Research

> **Purpose:** generalized know-how for future agent sessions working on this
> repo (research, build, or operate). Two parts:
> **Part A — META-AGENT PROCESS SKILL** (§A1–§A7): how to RUN a session —
> the cross-session iteration loop, artifact maintenance, durable-state
> doctrine, sandbox survival, recovery playbooks, review workflow.
> **Part B — DOMAIN SKILL** (§1–§14): what is generally true about the
> job-data market, anti-bot defenses, ATS APIs, and failure modes of common
> approaches — distilled from 3+ rounds of hands-on research validated in a
> live sandbox.
>
> **Last validated:** 2026-08-30 (Part A added; Part B empirical claims
> re-verified through 2026-08-29). Re-verify claims marked ⚠️ if more than
> ~3 months have passed — anti-bot defenses evolve rapidly.

---

# PART A — META-AGENT PROCESS SKILL

*How the agent operates on this project across sessions. This is the
self-maintenance loop: each session reads state from GitHub artifacts,
advances the plan, and writes the state back so the next session (in a
completely fresh sandbox) resumes seamlessly.*

## A1. The cross-session iteration loop (session protocol)

1. **Bootstrap** — clone the repo; read `HANDOFF.md` (bootstrap + recovery)
   → `PLAN.md` (where we are / what's next) → `worklog.md` **bottom-up**
   (latest session first, ~3 entries is usually enough) → this §A1.
   If context compaction is suspected: RE-READ the artifacts; never trust
   memory for state.
2. **Recover** — run the fresh-sandbox recovery checklist (`HANDOFF.md` §3:
   Careerjet allowlist for the new egress IPs, USAJobs key health) and
   confirm the test suite baseline (`python3 -m pytest -q` in `ingest/`;
   expect the count recorded in HANDOFF §2 — if it differs, diff against
   the last session commit BEFORE building anything).
3. **Orient** — check in-flight automation (GHA Actions tab: is the ATS
   drain chain still healthy? any checkpoint commits since last session?),
   then read `PLAN.md` §4 and pick the top open phase item.
4. **Work** — test-first; commit per milestone with a descriptive message;
   push at every milestone (**git is the disk**). One phase item per session
   is a good pace; two is a strong session.
5. **Close** — run the session-close checklist (§A7). The session is NOT
   done until state is fully written back to GitHub.

**Loop invariant:** at any moment, a brand-new sandbox must be able to
resume the work from GitHub alone. If any progress, decision, or know-how
exists only in a local file or in conversation memory, the loop is broken.

## A2. Artifact ownership & maintenance rules (S13 separation)

| Artifact | Owns | Update when | Never |
|---|---|---|---|
| `PLAN.md` | Where we are; what's next (phases + exit criteria) | Every session close; when a phase closes or opens | Session narratives (→ worklog) |
| `HANDOFF.md` | Bootstrap + recovery + current env facts | Every session close (rewrite, keep SHORT ~130 lines) | Let it accumulate session records or grow unbounded |
| `worklog.md` | Append-only session history (Task ID, work log, stage summary) | End of every session (append) | Edit/rewrite past entries |
| `.agents/SKILL.md` (this file) | Generalized, RECURRING know-how (process + domain) | When you learn something a future agent wouldn't know | One-off handoff notes, plan trackers, session logs |
| `DECISIONS.md` (+ `ingest/DECISIONS.md`) | The durable WHY (strategic / engineering) | When a decision is made or superseded | Delete entries — supersede with a reference |
| `job_sourcing_methodology.md` | Static strategy spec (WHERE/HOW/HOW MUCH/WHAT) | Rarely — it's the spec, not the tracker | Let it drift from reality (deltas go in SOURCE_AUDIT §7-style addenda) |
| `ingest/SOURCE_AUDIT.md` | Per-adapter live-verification matrix | When an adapter's status changes | — |

Diagnostic rule: if a doc feels like it belongs in two categories, it
probably contains two documents — split it. (This file itself was split into
Part A / Part B on 2026-08-30 for exactly that reason.)

## A3. Durable-state doctrine (S12 — the GHA-over-local policy)

**Nothing outside GitHub survives.** Not `/home/sync/`, not local DBs, not
daemons. Therefore:

- **Any process whose PROGRESS matters runs on GitHub Actions**, not a
  local daemon. Local daemons die silently with the sandbox — the 2026-08-30
  post-mortem: the ATS prober daemon died at batch 104 when the sandbox
  slept >24h; 6,290 probes existed only inside a dead container and were
  invisible until manually rescued. "If it's gone we know nothing and just
  wasted" — the user's words, and correct.
- **The durable-collection recipe** (reference implementation:
  `.github/workflows/ats-drain.yml` + `scripts/gha_drain.py`):
  1. State lives in a COMMITTED file (e.g. `ingest/data/ats_directory.db` —
     gitignore exception; the DB *is* the resume point). Checkpoint the WAL
     (`PRAGMA wal_checkpoint(TRUNCATE)`) before every commit — never commit
     a hot `-wal`.
  2. Workflow: `workflow_dispatch` + a daily safety cron that no-ops fast
     when there's nothing to do; `concurrency` group to serialize legs;
     `permissions: contents+actions write`; job `timeout-minutes` above the
     leg budget.
  3. Runner loop: time-budgeted legs (`DRAIN_BUDGET_SECONDS`, keep total
     under the timeout), subprocess batches with slow-batch shrink retry,
     N-consecutive-failure cutoff, machine-readable result via
     `$GITHUB_ENV` (`DRAIN_RESULT=pending|complete|failed`).
  4. Self-retrigger: on `pending`, dispatch the next leg via the GitHub API
     using the built-in `GITHUB_TOKEN`; the safety cron catches a failed
     dispatch.
  5. Checkpoint commit — the race-proof way (learned the hard way in drain
     run #1: a docs push landed mid-leg; the checkpoint push was rejected
     and `git pull --rebase` died on "unstaged changes", losing the ENTIRE
     leg's work): preserve the state files OUTSIDE the worktree
     (`cp` to /tmp), then loop up to 3×: `git fetch origin` →
     `git reset --hard origin/main` (clean tree, latest tip) → copy state
     back → `git add` → `git commit -m "…checkpoint… [skip ci]"` →
     `git push`; if the push is rejected again (main moved), the loop
     refetches and redoes it. Never `pull --rebase` from a CI runner —
     worktree dirt and shallow clones both break it. `checkout` needs
     `fetch-depth: 0` for the reset to land on a real tip.
  5b. Mark the checkpoint step `if: always()` — it rescued a partial leg
     when the job was cancelled mid-drain (the cancel SIGINT kills the
     drain step but `always()` steps still run and commit the partial
     state).
  6. **Billing awareness — THE 2026-09-09 BURN INCIDENT (the hard
     lesson):** private-repo minutes are metered (2,000 free min/month).
     The name-backfill chain self-retriggered 31 legs × 40-min budget
     over ~20 h on a broken gate (failed lookups never left the pending
     set → gate saw >0 forever) and exhausted the entire month's
     allowance; every workflow then failed to start ("spending limit")
     until Oct 1. Mandatory guards on EVERY self-retriggering chain:
     (a) a **daily leg cap** (date-keyed counter, e.g.
     `WATCH_LEGS_MAX_PER_DAY=6`; capped day reports complete-not-pending
     — work waits for the next cron, never loops); (b) **failed units
     must leave the pending set** (attempts counter with 3-strike —
     `name_attempts`; a unit that can NEVER succeed must not hold the
     gate open); (c) budget the whole month BEFORE adding a cron: daily
     4-min watch ≈ 120 min/mo ✓, hourly = 3,600 ✗; (d) CI on
     pull_request/dispatch ONLY (never push — a solo checkpoint-bot
     pushing ~10×/day turns a 3-min suite into 900 min/mo).
  7. Runner egress = Azure US: fine for public ATS APIs; NEVER point it at
     IP-allowlisted (Careerjet) or credentialed sources; keep secrets out
     unless the workflow genuinely needs them.
  8. **Fail-loudly + rescue-scope + retrigger `if: always()`:** a failed
     checkpoint must never look green (an `::error::` step gated on
     `RESULT == 'failed'`); retrigger steps need `if: always() &&`; a
     mid-leg rescue copies ONLY the explicit state-file patterns (never
     config-mixing dirs).
 10. **The public-org-repo unblock:** a PUBLIC org repo gets free
     unlimited standard-runner minutes when a personal account's GHA
     limit is exhausted — the runtime chain migrates there; the
     private repo stays the source-of-truth archive; secrets enter as
     ONE repo secret materialized to a file; the mirror is
     BIDIRECTIONAL; verify with a secret scanner on VALUES.
 11. **Sub-agent context-deadline failures may leave DONE-but-uncommitted
     work** — check the tree before re-dispatching a "failed" agent.
- **Live recipe instances** (copy the newest): drain
  (`ats-drain.yml`), name-backfill (`ats-backfill.yml`), board-watch
  (`board-watch.yml` — the reference). Local daemons stay fine for
  throwaway work; for anything >10 min of irreplaceable work, GHA wins.

## A4. Sandbox survival patterns

- **2-minute default bash timeout** — split long work into batches that
  checkpoint (the `--batch N` + commit pattern); save scripts to files
  FIRST and run them (never long inline `python -c` — a failure forces
  regenerating everything); use `timeout`/`&` with polling for daemons.
- **Egress IP rotates PER-REQUEST** (ifconfig shows one IP; the target API
  sees another). To learn what a target sees: read the 403 error body
  (Careerjet names the offending IP) or use an IP-echo service several
  times. Allowlist ALL observed IPs.
- **File-mode churn after sandbox restore:** 200+ files show 100644→100755
  diffs with zero content change — `git config core.fileMode false` and
  move on.
- **Display glitches when editing large files:** the file-reading layer can
  mangle/drop characters. Before concluding a file "contains a bug" from a
  visual read, verify the authoritative bytes via Python
  (`path.read_text()` + targeted checks). Write large doc patches as Python
  patch scripts with anchor assertions (unique-match asserts) instead of
  MultiEdit on huge blocks — and remember MultiEdit is atomic: a failed
  edit means NONE applied.
- **Tool-call timeouts:** after 2+ consecutive timeouts on the same task,
  stop retrying and tell the user to restart the session.
- **Subagents** don't inherit conversation context or skills — pass
  self-contained prompts; findings/outputs go to files in the repo (this
  repo's convention: `audit/findings-*.md`), NEVER to paths outside the
  repo (nothing there survives).
  The subagent API is flaky (503s, 60s deadlines); the underlying script
  may have completed even when the call "failed" — check outputs before
  retrying.
- **GitHub API from the sandbox hits anonymous rate limits fast** — always
  send `-H "Authorization: token $PAT"`.

## A5. Recovery playbooks (replayable, env-credentials-only)

1. **Careerjet (IP allowlist)** — observe BOTH egress IPs (§A4), then
   `python3 scripts/careerjet_allowlist/15_ip_submit.py <IP> <IP2…>`
   (partner creds in `ingest/.env`). Verify 8/8 API 200s. Referer-auth no
   longer bypasses the IP check (tightened 2026-08-29).
2. **USAJobs (key burn)** — 401 (vs 403 = geo-block, not key death) means
   re-register: `python3 scripts/usajobs_reregister.py` auto-picks the
   first unburned v3-mail alias (track burns; one alias per key request).
   Update `USAJOBS_API_KEY` + `USAJOBS_USER_AGENT` in `ingest/.env` with
   the printed values.
3. **ZenRows exhaustion** → the Netlify transport is the free US-egress
   fallback (chain: direct → Netlify → ZenRows, S6). JS-rendering boards
   need the puppeteer engine (queue=true) — still TODO.
4. **General principle:** recovery tooling is code, not instructions — every
   fragile credential has a replayable script; verify the script still runs
   env-only after touching it.

## A6. Review workflow (how code review works on this repo)

- **Branch-per-session** (`session-YYYY-MM-DD`) → PR to `main` → merge when
  converged. Keep merge commits (session history preserved).
- **CodeRabbit (incremental reviewer):** comment `@coderabbitai review` on
  the PR after pushes. Known quirk: head-commit movement ABORTS a pending
  re-review dispatch ("Action not completed — Head commit changed") and it
  does NOT re-fire on its own. Before concluding silence, check BOTH
  endpoints: `pulls/{n}/reviews` AND `pulls/{n}/comments`. Silence 24h+ on
  an already-converged base (0 P0/P1 from prior rounds) + green suite =
  merge (S10).
- **Opus peer-review rounds:** run a review-only agent pass (findings
  classified P0–P3) → main agent fixes P1/P2 + cheap P3s → append the
  findings + fixes to worklog. 4 rounds were run on PR #3; each round
  caught real bugs (ashby salary rule, daemon race, error-chaining).
- **Design-decision reviews (S34 pattern, kb §33):** for join-semantics
  / schema / policy changes: build the measured fact base FIRST →
  design doc with options + evidence → sub-agent peer review (fresh
  context, they re-derive measurements) → amend → round-2 verify →
  ONLY then implement + rollout behind ship-time gates (cell-diff,
  prediction-matched). A null verdict ("stay as-is, document") is a
  valid outcome — it CLOSED the S27 title-hop carry-forward.
- **Live tests:** auth/contract errors FAIL (S8) — only environmental
  causes (geo-block, provider outage, rate-limit) may skip.

## A7. Session-close checklist (the "hotel checkout")

Run IN ORDER, then push. The next session is a COMPLETELY fresh sandbox —
nothing local survives, not even `/home/sync/`.

1. `worklog.md`: append the session entry (Task ID, Work Log, Stage
   Summary).
2. `PLAN.md`: refresh the state snapshot (§2), tick/close phase items (§4),
   update "Last updated".
3. `HANDOFF.md`: REWRITE for the new state (short — bootstrap, recovery,
   current facts, state one-liner). Do not append; do not let it grow.
4. `.agents/SKILL.md`: distill NEW generalized/recurring know-how (this
   file). Skip if nothing generalizable was learned.
5. `DECISIONS.md`: append any durable decision (or supersede an old one by
   reference).
6. Commit + push. `git status` must be clean afterwards.
7. Sweep for local-only value: uncommitted DBs/scripts/logs? Is in-flight
   GHA automation healthy (or documented)? Any fact in conversation memory
   that a fresh sandbox would need?
8. Final self-check: could a stranger with repo access alone resume the
   work tomorrow? If not, something above was skipped.

## A8. Design heuristics (S10) → full text in `kb/meta-laws-A16-A23.md`
The ambiguity-first doctrine, terminal-choice heuristics, resume
variance — preserved in the law archive.

## The law archive — A16-A23 (FULL TEXT in `kb/meta-laws-A16-A23.md`)

Each law's one-line form (the full session narrative lives in the kb file):

- **A16 (S53):** the 100MB-wall doctrine — sharded caches + family run-order.
- **A17 (S54):** truncation-class doctrine + audit-then-refresh — measure
  the corpus's truth before blaming the lane.
- **A18 (S55):** the egress-block taxonomy + the source-exhaustion audit.
- **A19 (S56):** the tenant-discovery doctrine — crawl-paths-not-hosts,
  census-as-probe, probe-gated seeding (RA16: no contract, no seed).
- **A20 (S57):** the enumeration ceiling — the seek law (binary-search
  sorted indexes), the SURT-form audit, shape-vs-probe, the
  INSERT-OR-IGNORE trap, deploy-mortality.
- **A21 (S58):** the runner doctrine — GHA steady-refresh vs the
  Netlify spike; discovery-evidence rules (200+0 is not a hit;
  wildcard-DNS demo feeds rejected); counter-reset after fold-in.
- **A22 (S58-B):** the self-chain runner + IP-diversity doctrine —
  regional Netlify chains defeat 429 walls; the meter law; state hygiene.
- **A23 (S59):** the control-plane egress matrix (measure through a
  runner when the sandbox is blocked); the draft-deployment truth
  (file-upload drafts never run builds; BUILD triggers are metered);
  public/private repo minute split; the residence rule + the busy-repo
  FF race.

## A24. The S60 session laws — the cron starvation + the credential precedence + the no-evidence-flip ban (2026-12-24 — generalized, forward-worthy)

1. **The cron-starvation law:** GitHub THROTTLES high-frequency cron
   schedules on repos that also run many other scheduled workflows —
   measured: a */20 cron fired 3 runs in 16h; a */2h cron fired 3 in 17h
   (while every hourly lane ran). High-frequency crons are NOT engines;
   they are dead-man switches. The engine is the run dispatching its own
   next leg (workflow_dispatch via `secrets.GITHUB_TOKEN` + `actions:
   write` permission, a date-keyed daily cap as fast-fail insurance) —
   the ats-drain's self-retrigger pattern, generalized to every lane.
   Counting your own runs today needs `created=%3E%3D$TODAY` (a plain
   `>` excludes the whole of today — measured: 0 vs 3).
2. **The credential-precedence law (the extraheader class):**
   actions/checkout embeds the workflow's GITHUB_TOKEN as
   `http.<url>.extraheader` in the checked-out repo's local config, and
   that credential WINS over GIT_ASKPASS for that host. Every push made
   from the workspace silently rides the Actions GitHub App token
   (contents:write only — it CANNOT push workflow files, rejected with
   "refusing to allow a GitHub App to create or update workflow ...
   without workflows permission"). The bug stays INVISIBLE until the
   pushed tree happens to carry a workflow-file diff. Fix: `git config
   --local --unset http.https://github.com/.extraheader` in that repo
   (loop 3× — checkout writes multiple entries), then the askpass PAT
   serves fetch and push. Any OTHER step that pushed from the same
   workspace with no credential of its own also breaks when you unset —
   give it the askpass env explicitly.
3. **The no-evidence-no-flip law:** a batch processor that status-flips
   every claimed row MUST restrict its claims to the rows it can
   actually probe. The measured damage: a "no probe → mark dead"
   fallback branch + an unfiltered claim SQL dead-classified ~2,800
   boards with zero evidence in 3 daily legs, and the refresh arm would
   later have flipped LIVE rows of unprobed platforms as their stamps
   aged. The repair pattern: merge every existing probe contract into
   ONE runtime registry (base + the s57 extensions = 22 platforms);
   filter EVERY claim arm AND the completion predicate with the same
   in-list (an overcounting predicate = an infinite-pending illusion);
   label unprobeable rows 'noprobe' (outside every claim predicate);
   requeue the falsified deads to pending with attempts reset. The gate
   that counts work must be derived from the SAME registry the claims
   use — never a second copy.
4. **The code-residence law with teeth:** on a two-way mirror where code
   flows archive→runtime and only STATE back-syncs runtime→archive, any
   session that edits CODE runtime-side loses it at the next mirror
   round (silently — the forward rsync --delete just reverts/deletes).
   The 4th recurrence forced the real fix: (a) always push code changes
   to the archive in the SAME session; (b) the mirror now runs a
   code-residence TRIPWIRE that fails loudly, naming every runtime-side
   file that differs from the archive copy, with the remediation in the
   message. A standing intentional divergence (redaction!) is resolved
   by aligning the ARCHIVE to the public-safe form — never by shipping
   the private form forward.
5. **The failure-message honesty law:** when a script prints an
   assumption ("push failed = non-fast-forward") over an arbitrary
   failure, every later reader inherits the misdiagnosis (an S59 round
   read a workflows-permission rejection as the FF race and built a
   retry that could never heal it). Print the REAL error output, or at
   least label the message with every class the failure could be — the
   git rejection line above the message is what closed this round's
   four-defect stack.

## A25. The S61 session laws — the archive-union front, the client-list front, and the tech-directory track (2026-12-24 — generalized, forward-worthy)

1. **The archive-union law (Wayback CDX):** the urlkey index is a
   passive-DNS + crawl-union source no Common Crawl collection samples —
   every tenant host/path ever archived is a slug candidate with real
   evidence. For the tenant-host platforms the subdomain label IS the slug
   (measured: `tripadvisor.greenhouse.io` → a live greenhouse board);
   for the path platforms the first segment is the slug; an archived
   `/wday/cxs/<tenant>/<site>/` URL is a RESOLVED workday triple (the site
   in the path — the 429-throttled resolver is bypassed). The four CDX
   API facts that cost a round to learn: `showNumPages` answers a JSON
   array; `collapse=urlkey` applies AFTER pagination (the **resumeKey
   walk** is the correct enumeration); the json form carries the `fl`
   column name as a header row; a 503 is the server's transient class —
   rest and retry, never treat it as an egress death. Detail:
   `.agents/kb/domain-wayback-cdx.md`.
2. **The client-list law (the user's own strategy):** a company named on
   an ATS vendor's own customer page is a high-prior slug for THAT
   platform — probe it against its own vendor's contract. Measured: 10
   vendors' pages → 900+ candidates → 154 live / 118 NEW in ~2 min. The
   derivation hit rate is highest where the case-study URL carries the
   exact slug (smartrecruiters 36/36) and lower where the slug is not the
   concatenated name (ashby 41/386).
3. **The directory law (the new track):** a curated directory of
   best-known employers converts into live job sources through ONE rule —
   **the probe is the evidence**: detect the board from the platform host
   patterns, probe it live, and only then seed (RA16). Companies whose
   career sites are custom become the adapter queue (build the adapter for
   the marquee ones — the "we've done this before" class). The blocked-
   from-sandbox class (amazon/meta refuse the sandbox IP) resolves from a
   runner's egress — a lane-side pass, not a local one. Detail:
   `.agents/kb/domain-tech-directory.md`.
4. **The stale-output law:** when an adapter is tightened, it must REMOVE
   its earlier (looser) output — a stale file survives every later
   "improvement" round and silently keeps shipping the junk (three
   tightening rounds were needed before this was found). A fetch ERROR
   keeps the last good file; a fetch that legitimately finds nothing
   deletes it.
5. **The pipe-masking law:** `cmd | tail` in a workflow step returns the
   exit code of `tail` — a crashing harvester reported success for three
   consecutive runs. `set -o pipefail` on every piped step that must fail
   loudly.

## A26. The S62 session laws — the edge-proxy unlock + the fleet-opsec pattern (2026-12-24 — generalized, forward-worthy)

1. **The per-IP wall law (the workday unlock):** a 429 wall binds the
   EGRESS IP, not the target — the DB's whole workday ERROR class (4,876
   resolved triples) was the wall, not the boards; through a different
   egress (the Netlify edge proxy's CDN IPs) the same endpoint answers
   200 in ~1.4s indefinitely. When a mass of "error" rows accumulates
   against one endpoint, the first move is a DIFFERENT EGRESS, not more
   retries — and the rows' status never says which side of the wall the
   truth is on.
2. **The fleet-opsec law (the user's directive):** never one fixed IP →
   many accounts. Fleet-scale API interaction rides a proxy egress
   (an edge function site per the user's design — the target sees the CDN,
   not the caller). Detail: `.agents/kb/domain-netlify-edge-proxy.md`.
3. **The Netlify deploy-class law:** the digest deploy (file manifest +
   `PUT /deploys/{id}/files/{path}?size=N`, NO draft flag) is the FREE
   static class — zero build minutes — but it does NOT register functions
   or edge functions; those need the zip-BUILD (`POST /sites/{id}/builds`
   with a zip body, ~1 metered minute). The DRAFT flag is not the file-
   upload path (422 "no records matched"). Custom headers do NOT survive
   the edge — tokens ride query params. Netlify subdomains are globally
   unique.
4. **The proxy egress law:** each edge-proxy site egresses from a
   DISTINCT CDN IP (measured: 18.142.237.205 / 18.141.204.81) — N sites =
   N rotating egress IPs for the same target. The rules are per-ENDPOINT:
   workday's board-page HTML 406s through the proxy (the Cdn-Loop class)
   while its CXS API sails — measure both before concluding "blocked".

## A27. The S63 session laws — the fleet-billing truth + the self-replicating chain (2026-12-26)

1. **The draft-build fleet truth:** the 5,316-minute 2-day burn was
   ALL the user's other automation (never touch their sites); the
   JSR footprint was ~7 build minutes. Attribution BEFORE self-blame
   — meter-diff every account before concluding anything is yours.
2. **The re-light law (A27.4):** a lane that reports `complete` after
   a seeding pass needs a fresh dispatch — the self-chain only
   continues on `pending` (the #32 two-day silent death class).
3. **The self-replicating draft-build chain:** the launcher posts a
   zip (secrets in-memory only); each leg clones, runs one chunk,
   race-proof-pushes state, and POSTs the next leg re-packed from the
   CLONE (hot-updatable). Kill switch: NETLIFY_STOP in the repo;
   caps bound the burn. Details: kb/domain-netlify-edge-proxy.md.
4. **The CDN-POP unlock:** the Netlify BUILD container is a
   datacenter egress (walled by hyperscalers); the EDGE proxy's CDN
   POP egress PASSES them — the resolver's `_get` retries the blocked
   classes through the rotating proxies (binary-safe relay).

## A28. The S64 laws — compressed

1. **Actual-leg-time billing:** free accounts bill the FULL leg
   wall-time — short legs + low caps.
2. **Fingerprint-then-fold:** custom boards → platform fingerprint →
   fold known-ATS hiders via proxy probes.
3. **Platform-adapter generality + sitemap:** one adapter per platform;
   check the sitemap first (A29.1).
4. **Concurrent-report-writer:** superseded for report.json by the
   A30.3 union-merge.
5. **Dedupe-set saturation:** English lists are eaten — the yield
   lives in structured/platform-side sources (A29.4).

## A29. The S65 laws — compressed

1. **Sitemap-is-the-feed:** a board's /sitemap.xml is a full job feed
   on every major ATS — check BEFORE XHR research.
2. **Silent-revert family:** the mirror's rsync --delete reverts
   org-side paths the archive lacks — back-sync + post-mirror re-count.
3. **Seeder read-path law:** when a lane's write dir moves, re-verify
   every consumer's read glob.
4. **Rate-budgeted enumeration:** qlever pages + checkpoints + resume;
   paged SELECT only.
5. **Thin-pack catch-up:** fetch --filter=blob:none + merge; stash on
   live-writer trees is a trap — extract surgically.

## A30. The S66 laws — compressed

1. **Dispatch-key law:** adapter registries dispatch BY THEIR KEY;
   a fetch pass is proven end-to-end by the record's
   `fetch.adapter` — never by direct-call validation.
2. **Strict-sitemap filter:** job-URL heuristics over-match docs/blog/
   info pages — exclude + require slug-like tails (31/43 survived).
3. **Union-merge protocol:** two report writers = per-company union +
   FIELD-level merge (cursor=max); the A28.4 re-run stays for the DB.
4. **Frozen-env cap law:** caps live in code, never in the zip toml.
5. **COUNT-budget trap:** qlever COUNTs blow the budget — paged
   SELECT only.
6. **Rendered-bracket mirage:** tool output can drop `[` — verify at
   byte level first.

## A31. The S67 laws — compressed

1. **Fold-by-slug-probe** (pre-empt any custom-SPA research);
   **fetch-condition** (queued adapters must be reachable);
   **tripwire protocol** (org==archive before mirror rounds);
   **mirror-cron starvation** (dispatch manually when rounds go
   missing); **chain cap** (a capped chain needs the next-day
   re-light); **QID-age notability proxy** (low QID = notable).

## A32. The S68 laws — the fold extension + role details

1. **The fold-probe-ALL-classes law:** run the slug probe over EVERY
   unresolved population — the known-ATS hiders concentrate there
   (96 boards folded in three sessions for ~zero research cost).
2. **The content=true enrichment law (role details):** board-level job
   APIs return the FULL JD + team in the same request — never settle
   for content=false.
3. **The enumerator chain pattern:** a bash for-loop over class QIDs
   with the patient enumerator (ABSOLUTE script paths — cwd-relative
   ran a stale copy).
4. **The chain-launcher law:** NEVER hand-build the chain zip —
   `s63_chain_launcher.py --label <acct> --site-name <name>`.
5. **The wd resurrection class:** dead/error triples contain live
   boards (sjrmc 186) — early 0-yield is not exhaustion.

## A33. The S69 laws — the shadow + the resolve gap

1. **The adapter-shadow law:** a per-company CUSTOM_ADAPTERS entry
   SHADOWS the platform adapters (dispatch checks it first) — an old
   entry silently caps the board while every platform-adapter fix
   reads as ignored. Run the adapter standalone when a fix "doesn't
   take"; check CUSTOM_ADAPTERS for shadows first.
2. **The resolve-coverage law:** the resolve loop iterates in tier
   order — tier 1-5 error retries eat the budget before any NEW wave is
   reached. After an expansion wave, run TIER-TARGETED passes
   (`resolve --tier N`) or the wave sits unresolved (S69: ~3,000
   companies never touched).
3. **The Amazon feed contract:** paging = `offset` + `sort=recent`
   (`result_offset`/`page` ignored); pace ~2.5s/page; full feed ~9,900.
4. **The Wayback-front saturation:** cdx pools grow by RE-CRAWLS
   (101k slugs → 0 fresh seeds) — new slug sources = NEW PLATFORM
   FRONTS (S69: freshteam/jobsoid/softgarden/join/traffit/
   recruiterflow/jobvite); re-crawl growth is not progress.
