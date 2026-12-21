# Docs Accuracy Audit (S9-F4) — operator-facing docs vs post-S9 reality

Scope: README.md, PLAN.md, HANDOFF.md, DECISIONS.md, CONSOLIDATION.md,
job_sourcing_methodology.md (repo root) + audit/design-*.md headers + artifact
schema documentation. Reality baseline: post-S9 code (29e0f47), data snapshot
re-verified live for this audit (CSV 43 cols / 1,406 rows; matchMethod
reqId=695 / title=400 / ''=311; li_index 1,465 = 1,009 list + 456
titleSearch; title_search state 790 + meta done=true; similar_edges 6,644;
reposts.jsonl 14; pytest 1,055 passed / 21 deselected; REGISTRY 25 sources /
23 default).

Root cause umbrella: **the last commit touching any root doc is 82cee75 (S8
session-close, 2026-09-13). The entire S9 round (10 commits, f13269e→29e0f47)
shipped zero operator-doc updates** — the S13 session-close checklist
("update PLAN → rewrite HANDOFF → distill SKILL → record DECISIONS") was not
executed. Every staleness finding below is a consequence.

## Findings

### [P2] HANDOFF.md ends at S8 — misstates the pipeline shape, the data state, AND the refresh procedure
- File:line evidence:
  - HANDOFF.md:19-33 (state one-liner, dated 2026-09-13): "CSV v2.1 (41 cols,
    1,395 rows … 625 engagement-matched rows (44.8%) … partitioned LinkedIn
    index 752→1,009 cards … honest ceiling ~60–70% — ~30–40% of reqs have no
    public engagement surface at all … 1,013 tests green." Reality: CSV v2.3,
    **43** cols, **1,406** rows, **1,095** matched (**77.9%**), li_index
    **1,465**, tests **1,055**. The "no public engagement surface / 60–70%
    ceiling" verdict was explicitly REFUTED by the S9 GT calibration
    (design-s9-titlesearch.md §1: "that verdict was wrong in an important
    way" — the gap was index/discovery, not missing surfaces).
  - HANDOFF.md:69-72 (manual refresh): `--phase list → details → tagfacets →
    corroborate --corroborate-index --index-mode partitioned → finish`.
    **`--phase titlesearch` is missing entirely.** Reality: it is a mandatory
    phase between corroborate and finish (board_dump.py:565-567 "Run AFTER
    --phase corroborate … repeat until 'done: true', then --phase corroborate
    again … then --phase finish"; choices at board_dump.py:1213-1215). A fresh
    session following HANDOFF verbatim ships unprobed reqs as `not_checked`
    (the S9 finish gate saves them from `no_match` — f13269e — but the
    deliverable has ~311 empty-matchMethod rows and none of the 400 title
    matches: a materially degraded CSV presented as "the deliverable").
  - HANDOFF.md:66-68: "NVIDIA v2.1 deliverable (committed at
    ingest/data/workday/, **copied to `download/`**)" — `download/` contains
    ZERO nvidia files (7 tracked files, all 2026-08-25/29 research artifacts;
    verified `ls download/ | grep -ci nvidia` = 0). The "copied to download/"
    claim is false. Phase-JSONL list omits `title_search.jsonl` +
    `title_search.meta.json` (new S9 state files, 790 rows / done=true).
  - HANDOFF.md:52 "expect: S8 commits on top" (reality: 6 S9 commits);
    :57 "MUST be 1013 passed" (reality 1,055 — the doc's own ≠1013
    diff-before-building tripwire fires on a healthy tree);
    :30-33 "Next levers: … similarJobs backfill" — DONE in S9 (e779756,
    6,644 edges, 1,406/1,406 rows carry the list); "repost detector live —
    first real detections expected" — 14 events already in reposts.jsonl.
- Why it matters: HANDOFF is THE doc a fresh session reads first (its own
  header). Every number, the refresh procedure, the deliverable inventory,
  and the "what's next" list are one full feature-round wrong; the tracked
  worklog.md also ends at S8 (82cee75), so ALL bootstrap docs agree on the
  wrong state — only the git log and audit/design-s9 carry S9.
- Suggested fix: rewrite HANDOFF per the S13 protocol: state one-liner
  (v2.3/43/1,406/77.9%/1,055), refresh chain list → details → corroborate →
  **titlesearch (repeat to done) → corroborate → tagfacets → finish**,
  deliverable list += title_search.{jsonl,meta.json}, drop the download/
  claim (or actually copy), next levers = S8-F minus similarJobs + the S9
  audit fix wave.

### [P2] DECISIONS.md: S2 credential waiver never re-adjudicated after the org migration eroded its premises
- File:line evidence: DECISIONS.md:22-27 (S2, 2026-08-27): "The container is
  disposable; git is the only durable storage, so keys live in ingest/.env
  in-repo (private repo). External reviewers are asked to waive the
  credential-in-git P0 … *Revisit if:* the repo ever goes public or gains
  collaborators." No S16+ exists (file ends at S15, 2026-09-08; verified —
  zero entries dated ≥2026-09-14 in either DECISIONS file).
- What changed since (from D4-gha-mirror + F2-git-lineage, corroborated):
  (a) org migration created a THIRD remote — GitLab ansgareutychisO/… — that
  verifiably carries the full private history including `.env`; (b) a **live
  GitLab PAT is embedded in the archive's `.git/config` remote URL** (D4 P1,
  printed by routine `git remote -v` — in what is now a 50+-agent
  multi-auditor workspace); (c) the public mirror + vault repo + INGEST_ENV
  GHA secret mean the key material now lives in 4 places, not 1; (d)
  build_public_mirror.sh embeds GITHUB_PAT into the mirror clone's remote
  URL the same way. The literal revisit triggers (public repo,
  collaborators) have NOT fired — but the waiver's implicit scope ("one
  disposable container + one private repo") no longer describes reality.
- Why it matters: S2 is the project's standing answer to the
  credential-in-git P0; with premises half-voided and no re-adjudication
  entry, every future reviewer/agent re-litigates it from scratch (three
  separate S9 auditors — D4, F2, now F4 — have had to).
- Suggested fix: add S16 re-adjudicating S2 for the org-migration topology:
  rotate the GitLab PAT, move credentials out of remote URLs (credential
  helper), decide .env policy per-remote (archive yes / others no), or
  explicitly re-affirm with the new exposure inventory recorded.

### [P3] README.md: two stale counts (892 tests, 24-vs-25 sources) and zero coverage of the S9 user-facing surface
- File:line evidence:
  - README.md:24 "**892 passing tests**" and :51 "# 892 tests, offline by
    default" — reality **1,055** (re-run: 1055 collected/21 deselected).
    Also internally inconsistent with HANDOFF's 1013 — three docs, two
    numbers, both wrong.
  - README.md:14-15 "25 registered source adapters (23 default + 2 opt-in …)"
    vs README.md:57 "**24 registered sources**: 7 no-key + 6 free-key + 6
    ATS-direct + WTTJ + Wellfound + 2 opt-in ZenRows boards + 1 aggregator
    wrapper" — the :57 bullet enumerates 24 because it omits **Workday**
    (added 2026-09-08; the intro even announces it). Code reality:
    REGISTRY=25, DEFAULT_SOURCES=23 (verified by import).
  - No mention anywhere of: the CSV deliverable (columns/version/coverage —
    a reader cannot learn the CSV exists as a 43-column artifact, or that it
    is v2.3), the org mirror/public runtime (README "Repository state"
    :90-94 stops at the 2026-08-30 PR — the daily watch actually runs on
    job-sourcing/pipeline since 2026-09-13, documented only in
    HANDOFF/PLAN), or the S9 user-facing flags `--phase titlesearch` /
    `--refetch-similar` (grep: zero hits for titlesearch/refetch across all
    six root docs + SKILL.md).
- Why it matters: README is the front door; the quickstart commands
  themselves are all still valid (search-jobs flags, paths, validators/8,
    careerjet_allowlist/, track1-experiments/6 — all verified to exist), so
  this is staleness, not breakage.
- Suggested fix: bump counts (1,055; 25 sources incl. Workday in the :57
  bullet), add one "NVIDIA board-dump deliverable" bullet (CSV v2.3, 43
  cols, where it lives, the phase chain) + one "public mirror runtime"
  line in Repository state.

### [P3] PLAN.md: roadmap ends at S8-F; a DONE item is listed as pending; no S9 phase exists
- File:line evidence:
  - PLAN.md:10-12 "Last updated: 2026-09-13" — nothing for S9; the newest
    roadmap entry is Phase S8-F (:241-252).
  - PLAN.md:246-247 (S8-F item 2): "similarJobs full backfill — re-fetch
    details for ~1,350 rows lacking the field (~35 min network) → complete
    the role-similarity graph. (S)" — **DONE** (e779756: 6,644 edges was
    293; 1,406/1,406 rows carry the list; F2 verified the commit's numeric
    claims exact). A fresh session re-queues 35 min of network work.
  - PLAN.md:242-245 (S8-F item 1): "matches new postings against the full
    ~1,009-card universe" — reality 1,465 cards (and the watch now also has
    the C5 title-search fallback, unmentioned).
  - PLAN.md:43-44 "**892 tests green**" (stale even for its own 09-13
    update date — the S8 close was 1,013; reality 1,055); :200-204 S5 item
    2 still cites "NVIDIA v2.1 dump: 41-col CSV, 1,395 rows, 625
    engagement-matched" (reality v2.3/43/1,406/1,095).
  - Dispatch check "are H-1B join + watch partition re-index listed?": YES
    (S8-F items 1 and 3) — those two next-steps remain accurate; what's
    missing is the S9 round itself (titlesearch done, CSV v2.3, C5 fallback,
    and the S9 audit-round fix wave as the actual top of the queue).
- Suggested fix: add an S9 section (or Phase S9 entry: DONE — titlesearch,
  CSV v2.3, C5, backfill) + renumber next steps to put the S9-audit fix
  wave first; fix the three stale counts.

### [P3] DECISIONS.md records ZERO S9-era decisions — the "durable why" registry stops at 2026-09-08
- File:line evidence: DECISIONS.md ends at S15 (2026-09-08, :120-133);
  ingest/DECISIONS.md ends at D13. The round's strategic decisions exist
  only in audit/design-s9-titlesearch.md (which does record the
  verbatim-over-fuzzy rejection at :150-152) and the un-pushed live
  worklog: (1) verbatim predicate over fuzzy/LLM matching (GT calibration:
  F1=1.0 on 318 pairs); (2) one-page exact-title guest search +
  blocked_empty-as-retryable doctrine; (3) the third multiset join tier;
  (4) CSV v2.3 cross-source timing floor (earliestEvidenceDate /
  crossSourceRepostEvidence); (5) titlesearch terminal-only state machine
  + finish gate; (6) watch C5 main-only fallback with TITLE_SEARCH_MAX.
- Why it matters: DECISIONS.md's own header promises "the durable why …
  newest at the bottom; supersede, never delete" — a future session asking
  "why don't we fuzzy-match?" finds nothing.
- Suggested fix: append S16 (verbatim-predicate doctrine, citing the GT
  calibration + design-s9 §3) and optionally S17 (timing-floor semantics)
  at round close.

### [P3] CSV v2.3 (43-column) schema is documented NOWHERE operator-facing — the design trail stops at 31 columns
- File:line evidence: audit/design-board-v2.md:219 "CSV v2 shipped at **31
  columns**" (2026-09-10 outcome addendum — the newest column list in any
  design doc). The v2.1 41-col and v2.3 43-col extensions exist only as
  commit messages (1eb7325, 79d1f27) and code (CSV_COLUMNS in
  board_dump.py). `earliestEvidenceDate`/`crossSourceRepostEvidence`/
  `titleMultiset`/`daysOnMarketBasis` enums: grep across README/PLAN/
  HANDOFF/DECISIONS/SKILL/design-board-v2 = zero hits (only
  audit/s9-audit/* and CONTEXT.md). HANDOFF cites "41 cols" (now wrong);
  no doc says 43.
- Why it matters: the CSV is THE user-facing deliverable; an operator
  cannot learn what #42/#43 mean, that matchMethod has a third enum value,
  or the basis-enum semantics without reading source. (Corroborates F1's
  next-action #7: design-board-v2 needs a v2.3 addendum.)
- Suggested fix: v2.3 addendum in design-board-v2 (or a CSV_SCHEMA section
  in README/HANDOFF) listing all 43 columns + enums; note the
  multiset→evidence-class mapping decision F1 flagged as open.

### [P3] Round-added artifacts: similar_edges.jsonl schema undocumented; reposts.jsonl's only schema doc doesn't match the shipped fields
- File:line evidence:
  - similar_edges.jsonl actual line: `{reqId, similar_reqId, similar_title,
    rank}` (verified from live file). Referenced by name ONLY in HANDOFF:68
    (phase-JSONL list); findings-nvidia-completeness.md:224/257 proposed
    "emit an edges file" but never specced fields; both design docs: zero
    hits. UNDOCUMENTED.
  - reposts.jsonl: the only schema documentation,
    findings-recency.md:250-254, specifies `{reqId, detected_at, kind,
    old_post_date, new_post_date, magnitude_days, evidence:
    [label|detail|linkedin|slug], confirmed: bool}`. Shipped line (live
    file): `{reqId, title, detected_at, prev_postedOn, new_postedOn,
    prev_implied, new_implied, prev_startDate, confidence, new_startDate}` —
    only reqId+detected_at match; `kind`→`confidence`, `old/new_post_date`
    →`prev/new_implied`, and `magnitude_days`/`evidence[]`/`confirmed` were
    never implemented. An operator querying the documented fields gets
    nothing.
  - Probe scripts: s9_title_probe/gt_calibration/verbatim_wins are cited in
    the design-s9 header (:6-8) ✓; **s9_port_probe.py** (the sole writer of
    hit_indexed rows — F1's dead-status finding) and **s9_fuzzy_probe.py**
    have zero doc references anywhere.
  - title_search state/meta: properly documented in design-s9 :89-98
    (schema + status ladder) — meta's actual extras (`population`,
    `unprobed`) are additive drift beyond the documented
    `{done, probed, terminal}` (benign; F1 corroborates).
- Suggested fix: one "artifact schemas" block (design-board-v2 addendum or
  HANDOFF appendix) with the 5 live schemas as shipped.

### [P3] design-s9-titlesearch.md v2 is accurate for C1–C5 but predates the CSV v2.3 timing floor and --refetch-similar that shipped 3 commits later
- File:line evidence: design-s9 header dated 2026-09-15 (v2); commits
  79d1f27 (CSV v2.3 timing floor + --refetch-similar) and 8297b12
  (staleness keyed on the similarJobs LIST) landed after it with no design
  addendum — grep for earliestEvidence/crossSourceRepost/v2.3/refetch in
  design-s9 = zero hits. §5 still says "existing 1,013 tests stay green"
  (pre-round count). The doc's C1–C5 content itself matches reality
  (constants, statuses, state machine — F1's 47-row table: 33 MATCH).
- Suggested fix: append a §6 "post-v2 additions" noting the timing-floor
  columns, the refetch predicate, and the test-count delta.

## Verdict

| Doc | One-line verdict |
|---|---|
| README.md | **STALE (P3)** — quickstart commands all valid, but 892→1,055 tests, "24 sources" bullet contradicts both its own intro (25) and code (25/23); no CSV/mirror/titlesearch content at all |
| PLAN.md | **STALE (P3)** — roadmap ends at S8-F; done backfill listed pending (~35 min wasted); 1,009-card/892-test/v2.1 numbers stale; H-1B + re-index next-steps still accurate |
| HANDOFF.md | **WRONG (P2)** — S8-era state everywhere: v2.1/41/1,395/625/44.8%/1,013/1,009 vs v2.3/43/1,406/1,095/77.9%/1,055/1,465; refresh chain OMITS the mandatory `--phase titlesearch`; "copied to download/" false; refuted 60–70% ceiling presented as fact |
| DECISIONS.md | **STALE + AT-RISK (P2)** — ends at S15; zero S9 decisions recorded; S2 waiver's premises eroded by org migration/GitLab/PAT-in-URL, never re-adjudicated |
| CONSOLIDATION.md | **CLEAN** — frozen 2026-08-27 merge record; every claim accurate for its date; nothing operator-facing is wrong |
| job_sourcing_methodology.md | **CLEAN-as-static-spec (P3 nits)** — "19 adapters/435 tests" counts are stale but confined to S13-declared-historical sections; NO doc describes fuzzy matching as an engagement-corroboration option (the rejection is recorded in design-s9 §3) — its "fuzzy" mentions are T2's repost-detection feature, a different mechanism |
| audit/design-s9-titlesearch.md | **ACCURATE for C1–C5 (P3 gap)** — v2 header current, predicate/state/budget/C5 match code; missing only the later v2.3-timing-floor/refetch-similar additions |
| audit/design-board-v2.md | **HISTORICAL (P3)** — accurate 2026-09-09/10 record incl. honest self-correction; but it holds the LAST column list (31) → CSV schema trail dead-ends here |
| ingest/README | N/A — does not exist (only DECISIONS/SOURCE_AUDIT/DEVELOPMENT docs) |

**Counts: P0×0 / P1×0 / P2×2 / P3×6.** Overall: no doc tells an operator to
run a nonexistent command, but the session-continuity layer (HANDOFF +
PLAN + DECISIONS + tracked worklog, all ending at S8) collectively
misstates the pipeline shape and data state by one full feature round —
exactly the failure mode the S13 doc-separation protocol was supposed to
prevent, caused by skipping the session-close checklist for S9.

## What I checked and found CLEAN
- README quickstart commands: every cited path/flag exists and works —
  `search-jobs` entry point, `--sources/--no-score/--jsonl/--num` (verified
  via `--help`), `scripts/validators/` (8 scripts ✓), `careerjet_allowlist/`
  ✓, `ingest/scripts/build_ats_directory.py` + `scripts/export_ats_directory.py`
  ✓, `archive/track1-experiments/` (6 summaries ✓), `.env.example` ✓,
  `.agents/SKILL.md` ✓, `audit/findings-{pipeline,infra,docs,data,fetchkit}`
  all exist ✓.
- HANDOFF bootstrap block otherwise: pip/playwright extras, clone URL,
  "23 default sources fire" (registry: 23 default ✓), JSearch-dead-404 note,
  ZenRows-exhausted note, GitLab WAF note — all still true.
- HANDOFF §3 recovery checklist: mirror-script documentation is GOOD
  (location, bidirectional semantics, full exclusion list, rebuild recipe —
  and the S8 worklog entry it points to is in the TRACKED worklog);
  old-repo chains disabled_manually ✓ (matches D4r's live check); watch
  curl verification command valid.
- Data snapshot in CONTEXT.md re-verified byte-for-byte against the live
  files (CSV 43/1,406; matchMethod 695/400/311; li_index 1,465 = 1,009 +
  456; title_search 790; meta done; similar_edges 6,644; reposts 14) —
  CONTEXT is an accurate mirror of reality.
- CONSOLIDATION.md: no operator-facing false claims (frozen record; the
  "19 sources/435 tests" figures are inside the dated merge record).
- Methodology: no claim anywhere that fuzzy/LLM matching is (or should be)
  used for engagement corroboration — the GT-calibration rejection is
  properly recorded in design-s9 §3 ("LLM fuzzy matching … rejected on
  direction"); methodology's fuzzy references are T2's 90-day repost
  detector, an unrelated mechanism, described as T2's feature (accurate).
- Cross-doc link integrity: HANDOFF doc-map targets all exist
  (findings-engagement/recency/nvidia-completeness, design-board-v2,
  REPO-INTEGRATION, SKILL §A1/A5); PLAN cross-refs to DECISIONS/HANDOFF/
  methodology consistent with S13 ownership.
- design-s9-titlesearch.md v2: status header, evidence base, C1–C5
  normative content, and the 16-item changelog all describe reality
  (cross-checked against F1's conformance table; no false operator claims).
