# Git history & data-lineage integrity — "GIT IS THE DISK" doctrine compliance (S9-F2)

Scope: doctrine compliance now (status/hygiene), push state (origin + gitlab),
commit-message honesty (15-commit walk, 11 numeric claims spot-verified), data
artifact provenance (mtime vs last-commit for all 22 tracked artifacts),
history shape (force-push/merge/ordering), and the 2,766-record details.jsonl
duplicate census. Read-only; scratch in /tmp/f2-scratch.

## Findings

### [P1] The S9 round's own provenance record is 0% in pushed git: 21 worklog entries + 19 findings files exist only on the disposable container
- File:line evidence: archive `worklog.md` (927 lines, tracked, clean, mtime
  2026-09-13 12:34 == commit 82cee75) — `git log --follow -- worklog.md` shows
  NO commit after 82cee75 ("session-close S8"), i.e. the tracked copy ends at
  S8 and its final line claims "All three remotes current". The LIVE worklog
  agents append to is `/home/z/my-project/worklog.md` (586 lines, 130,139 B,
  mtime 2026-09-16 04:01) — OUTSIDE the archive repo. It holds the S7 tail +
  all 21 S9 entries (S9-ORCH … S9-E1r); diff vs the tracked copy = 430 lines
  that exist in NO archive commit. That file is tracked only in the parent
  workspace repo `/home/z/my-project` (`git status`: `M worklog.md`, +430
  uncommitted), which has **zero remotes** and whose last auto-commit
  (99cff45, UUID message) is 2026-09-13 12:37:49 — so the whole S9 narrative
  (including 10 code/data commits' explanations) is uncommitted AND unpushed.
  Meanwhile `audit/s9-audit/` has 19 untracked findings files (expected
  in-progress) while the wave-A DIGEST is already committed (29e0f47) —
  digest in git, evidence not.
- Why it matters / how reachable: this is the exact doctrine under audit.
  DECISIONS.md S2's own rationale — "the container is disposable; git is the
  only durable storage" — makes the exposure concrete: one container recycle
  (a normal event in this project's history, cf. "fresh-sandbox recovery"
  commit 3235ef2) destroys the entire S9 audit trail, and a cloner of
  origin/gitlab gets a worklog that never mentions S9 at all.
- Suggested fix (concrete): at round close, sync the live worklog into the
  archive (`cp /home/z/my-project/worklog.md` → append S9 entries after the
  S8 close, or replace the tracked file wholesale), `git add
  audit/s9-audit/*.md worklog.md`, commit "audit: S9 round close — findings +
  worklog", push to origin AND gitlab. Structural fix: make the archive's
  worklog.md the single append target (agents append in-repo; the parent-dir
  copy is a host artifact).

### [P2] a7c5aea carries a SECOND dishonest claim beyond "+93/−82": the "time-bomb test" fix is not in this commit
- File:line evidence: `git show --stat a7c5aea` = 15 data files +
  `ingest/scripts/s9_port_probe.py` (+77) — **zero test files**; grep
  `time.?bomb` over the a7c5aea diff matches only the commit message itself.
  The time-bomb fix it claims (postingAgeDays date-independent assertion) is
  f13269e's hunk at `ingest/tests/test_board_dump.py:1053-1062`, committed
  25 minutes earlier. Independent re-derivation of the known claim: reqId-set
  diff of list.jsonl f13269e→a7c5aea = **+22/−11** (1,395→1,406), matching
  C1/A4/A5/C3 and contradicting the message's "+93/-82".
- Why it matters: a7c5aea is the single most load-bearing data commit of S9
  (the v2.2 regen); two independent message-vs-diff contradictions (one
  numeric, one attribution) in it erode message-as-provenance for exactly the
  commit future archaeologists will lean on.
- Suggested fix: adopt machine-emitted diff numbers (phase_list already
  computes reqId-set new/gone — persist to `.list.status` per C1's
  recommendation) and a message rule "claim only files this commit touches".
  Optional `docs:` follow-up correcting the a7c5aea message.

### [P2] Credential blast radius grew past DECISIONS S2's waiver without re-adjudication
- File:line evidence: `ingest/.env` is TRACKED (un-ignored via `.gitignore`
  line 4 `!ingest/.env`; last touched df0d056) and carries ~17 live
  secrets incl. CAREERJET_PARTNER_PASSWORD, V3MAIL_ADMIN_PASSWORD,
  ZENROWS/FIRECRAWL/SUPABASE keys. Verified this round: gitlab/main ==
  29e0f47, so the full credentialed history now sits on a second host
  (gitlab.com), fetched via the PAT embedded in the remote URL — D4's P1
  ("Live GitLab PAT embedded in .git/config", still open, re-confirmed live
  during my fetch attempts). DECISIONS.md:22-27 (S2, 2026-08-27) grants the
  waiver with revisit trigger "if the repo ever goes public or gains
  collaborators" — written BEFORE the S8 org migration added the public
  mirror sibling + the gitlab backup; the trigger event never formally fires,
  yet the topology it guarded against materially arrived.
- Why it matters: lineage angle — the "git is the disk" doctrine now forces
  every push to replicate live credentials to 2 private remotes, with the
  only barrier to a public leak being the mirror build's redaction script
  (D4r: scanner-verified today, but script is host-side and untracked).
- Suggested fix: re-adjudicate S2 post-org-migration: rotate the GitLab PAT,
  move credentials to a helper (D4's next-action #1), consider SOPS/git-crypt
  for .env, and promote the mirror secret-scanner to a CI gate.

### [P3] `ingest/.coverage` untracked and not covered by .gitignore
- File:line evidence: `git status` → `?? ingest/.coverage` (143,360 B, mtime
  2026-09-16 03:12:28 — written by this round's pytest/coverage runs).
  `.gitignore` covers `*.pyc`, `__pycache__/`, `.pytest_cache/`, `*.tmp` but
  not `.coverage`.
- Why it matters: the next `git add -A` round-close (see P1 fix) would commit
  a test artifact.
- Suggested fix: add `.coverage` and `.coverage.*` to .gitignore.

### [P3] D4r's "mirror strays" are ARCHIVE-tracked files — the root cause lives here, not in the mirror build
- File:line evidence: `git ls-files`: `ingest/jobsearch.egg-info/*` (6 build
  files, tracked since 947af69 2026-08-29), `download/jobs_20260825_114340.json`,
  `download/linkedin_jobs_20260825_113917.json` + 4 research docs (tracked
  since 06ee3df/0f45605, 2026-08-25/26), `ingest/data/workday/
  s9_title_probe{,_log}.jsonl` (probe state — INTENTIONAL under the doctrine,
  and fully traceable: 770 lines = 70d5fac +325 / f13269e +90 / a7c5aea +355).
- Why it matters: mirror excludes can hide the symptom, but the archive
  itself carries build metadata and ad-hoc scraped JSONs as first-class
  tracked files; `s9_title_probe.py` (the script) is legitimately tracked,
  the egg-info is not legitimate anywhere.
- Suggested fix: `git rm -r --cached ingest/jobsearch.egg-info` + ignore
  `*.egg-info/`; move or ignore the download/ scraped JSONs (research docs
  can stay); keep probe state tracked (doctrine) but give probe scratch its
  own ignored dir if future probes are meant to be disposable.

### [P3] Stale leftover worktree `/tmp/s8e1/wt` (detached at 3a5e19d, prunable)
- File:line evidence: `git worktree list` shows a second worktree at
  /tmp/s8e1/wt, detached HEAD 3a5e19d (an ancestor of main — no unique
  commits, no dirty state tracked).
- Why it matters: cosmetic; "prunable" metadata noise; /tmp is disposable so
  no data risk.
- Suggested fix: `git worktree prune` (or remove /tmp/s8e1/wt).

## Verdict
P1×1, P2×2, P3×3. The PIPELINE data lineage itself is exemplary — 100% of
current artifact bytes are traceable to pushed commits, push state is fully
clean on both remotes, no force-push evidence, and all 1,300 details.jsonl
duplicates map to legitimate regeneration commits with zero orphan writes.
The doctrine failure is concentrated exactly where the round wasn't looking:
its OWN record (worklog + findings, P1) and one commit's message honesty
(a7c5aea, P2).

## What I checked and found CLEAN
- **Push state (both remotes)**: `git fetch origin` → `main...origin/main` =
  0/0 (nothing unpushed, nothing remote-only); `git ls-remote gitlab
  refs/heads/main` = 29e0f47 == local HEAD (needed 3 attempts — WAF 403×2
  then success, exactly the predicted 1/3 flake rate). gitlab carries ONLY
  main (no other branches), but `git merge-base --is-ancestor` shows
  session-2026-08-27, archive/pre-gap-fill-20260826 and
  consolidation/track1-merge are ALL ancestors of main → zero unique commits
  exist anywhere outside origin-main ∪ gitlab-main. The public mirror
  (script-built, not a remote of this repo): `ls-remote` HEAD = 299bc68,
  unchanged since D4r's check → D4r's P2 "mirror one feature-wave behind"
  still open (archive is 5 commits ahead: 79d1f27, 8297b12, e779756 code+
  data, 22c6fce/29e0f47 audit-context).
- **No force-push evidence**: `git reflog show origin/main` (30 entries) is
  strictly forward "update by push"; the 3 local history rewrites (amend
  df0d056 11:08, amend 39b7610 11:05, `reset: moving to HEAD~1` 11:04 — all
  2026-09-13) each PREDATE their push (df0d056 pushed 11:11), i.e. the
  originals (dangling commits 0cc1356, d3d213a, 28182c9, c7195d4 per
  `git fsck --no-reflogs`) were never pushed. No non-fast-forward markers.
- **History shape**: linear since 47325f2 (only 2 merge commits in the whole
  repo, both Aug-era PR merges; none where linear was expected). Micro-commit
  convention held across S9: 10 commits Sep-15/16, each atomic and honest in
  file scope — f13269e = code+tests only; 8297b12 = 8-line code-only fix;
  e779756 = pure-append data (+1,300/−0 on details.jsonl); 79d1f27 = code +
  tests + its own CSV regen together; 92669a3 = watch state back-sync
  (mtimes == commit second). Data commits interleave with code commits but
  each commit is a COMPLETE code+data snapshot, so any checkout reproduces
  exactly — bisectable under the repo's data+code-in-one-tree model. (The
  B2r caveat — join output depends on details.jsonl vintage, so data commits
  can flip behavior without code change — is inherent to the convention, not
  a violation of it.)
- **Artifact provenance — ZERO uncommitted regeneration**: all 22 tracked
  data artifacts have mtime ≤ last-commit-touching-them (worktree == HEAD
  byte-for-byte; `git status` clean apart from the expected untracked audit
  files). Tightest margins: signals.jsonl 05:07:48 → a7c5aea 05:08:39 (51 s);
  e779756's five files 08:01:51-53 → commit 08:02:01 (8-10 s); board_watch
  state 03:43:50 == 92669a3 commit second. Last-writer per artifact: CSV /
  details / .json / report / similar_edges → e779756; signals / li_index /
  list / list.status / facets / facet_tags / title_search + meta / probe
  state → a7c5aea; board_watch/* → 92669a3; li_index.meta.json → 1eb7325
  (the stale cards=1009 is A6r's P3 — content staleness, lineage clean);
  board_watch/config.json → c271b48 with benign mtime drift (Sep-15 03:43:50,
  idempotent back-sync rewrite, identical content).
- **details.jsonl (2,766 lines, 1,300 duplicate reqIds, last-wins)**: only 6
  commits ever touched it (6e59320, 0ef4e1d, f337cb1, 1eb7325, a7c5aea,
  e779756); per-req distribution {1:166, 2:1300} reproduces A2's census
  exactly; e779756 is a pure append (+1,300/−0) so EVERY duplicate pair =
  (original vintage ≤a7c5aea, e779756 backfill refetch) — mechanically
  complete, not just sampled. 3 reqIds traced in depth via `git log -S` +
  per-vintage record census: JR2023969 (0ef4e1d original 09-08 vintage →
  e779756 backfill with similarJobs), JR2013322 (6e59320 original startDate
  2026-08-31 → e779756 backfill startDate 2026-09-14 — precisely the
  last-wins drift behind A4/C2's P1 no_match row), JR2024968 (NOT a
  duplicate: single a7c5aea record, already carries similarJobs since the
  post-8297b12 fetch path). **No vintage appears without a corresponding
  commit (zero orphan writes).**
- **Commit-message numeric claims — 11 spot-verified, 9 exact**: VERIFIED:
  70d5fac "probe state 325/770" (325 lines at that commit); a7c5aea "matched
  625→1095 (44.8%→77.9%)", "reqId-exact 248→695", "title 377→400" (CSV
  vintages 1eb7325 vs a7c5aea: 625/1395=44.8% → 1,095/1,406=77.9%;
  matchMethod 248/377 → 695/400); a7c5aea "li_index 1009→1465 cards"
  (1,009→1,465 lines); 79d1f27 "55 reqId-confirmed + 47 title-suggestive
  reposts" + "daysOnMarket basis startDate+linkedin on 102 rows" (CSV@79d1f27:
  crossSourceRepostEvidence exactly 55 'reqId' + 47 'title' = 102; basis
  startDate+linkedin = 102); 8297b12 "1,406 records had count but only 60
  the list" (board-scoped @79d1f27: 1,406/1,406 with count, 60 with a
  similarJobs list, all 60 current); e779756 "6,644 edges (was 293)"
  (293→6,644 lines) and "1,406/1,406 rows carry the list" (similarJobs key
  present on exactly 1,406 board records; nuance: 59 are EMPTY lists —
  accurate under the predicate's own semantics, board_dump.py:352-354 keys
  staleness on field PRESENCE, and empty = terminal-fresh "0 similar jobs");
  f13269e "+39 tests" (exactly 39 `def test_` additions). FAILED (2, both in
  a7c5aea): "+93/-82" → actual +22/−11 (known, C1-confirmed) and "time-bomb
  test" → lives in f13269e (new P2 above).
- **Hygiene**: no `*.tmp`, `*.pyc`, `__pycache__/`, `tool-results/` tracked
  (the S8-A ignore line holds; `git ls-files | grep` = 0 for all); no
  stashes; no submodules; no tags; `.env.example` tracked at root only;
  alerts.log tracked intentionally (watch-state evidence per doctrine); the
  biggest tracked blobs are the pipeline data artifacts + the T1/T2-era
  research_data corpus (intentional research record).
- **Doctrine compliance of the pipeline surface itself**: every phase's state
  transitions during S9 (probe 325→415→770; title_search 790; watch
  back-syncs) land in a commit within minutes of the write that produced
  them — the "every micro-step pushed" discipline was followed for
  everything the PIPELINE wrote; only the HUMAN/AUDIT layer (worklog,
  findings, one commit message) broke it.
