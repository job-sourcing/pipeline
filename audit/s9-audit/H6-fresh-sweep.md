# H6 — Fresh-eyes adversarial sweep (tight re-dispatch)
Wave H, 2026-09-16. Unanchored re-read of the round's changed surface
(`cd12bc3..HEAD`: corroborate.py compose_join/guards/_claimant_rank/
search_title/li_location, board_dump.py finish gate/_load_details_state/
_repair_jsonl_tail/phases/CSV v2.4, gha_board_watch.py backlog+C5,
sources/{linkedin_guest,workday,base}.py). Every claim below was verified
against the SHIPPED code and, where data-dependent, against the live
artifacts; synthetic proofs ran the real modules from /tmp (READ-ONLY
repo — nothing outside this file touched).

## Findings

### [P1] NEW: `phase_finish` CRASHES (TypeError) on any never-settled details row — the 16982ae fix re-opened a crash on the exact row class it surfaced
- File:line evidence: `scripts/board_dump.py:1506` —
  `loc_sum = sum(r["nLocations"] for r in csv_rows)`. `nLocations` is
  `""` (str) on every detail-error row (`_derive_csv_row`
  `board_dump.py:1107-1112`: `n_locations = ""` when `detail_error and
  not info`), and since 16982ae never-settled rows (all-ERROR records)
  keep their `detailError` marker in the payload view
  (`_load_details_state` board_dump.py:331-335) — so the FIRST such row
  makes `int + str` raise. Reproduced with the real module
  (/tmp/h6_check6.py): details.jsonl = one `{"reqId","error":
  "detail_unreachable","attempts":1}` record → `phase_finish` →
  `TypeError: unsupported operand type(s) for +: 'int' and 'str'` at
  board_dump.py:1506.
- Why it matters / how reachable: the crash is AFTER the CSV/JSON/edges
  writes (1464-1490) but BEFORE `report.txt` (1537) — the phase dies
  with a traceback and the PREVIOUS run's report.txt stays on disk
  (stale = misleading; on a first run it is absent). Reachable in
  normal operation, and the green path makes it MORE likely: three
  transient detail failures on one req → the 3-strike valve excludes it
  from `todo` → `phase_details` exits **rc 0** printing "ALL N rows
  enriched" (the struck row never settled) → operator finishes → crash.
  H2's sim of the never-settled case ran the PRE-16982ae code (row
  vanished → `nLocations=1` → no crash), and 16982ae's two pins test
  `_load_details_state` directly, never a full `phase_finish` — that is
  exactly why the suite (1,117 green) cannot see it. Live today: 0
  detailError rows in the CSV (verified) — latent until the next wall.
- Suggested fix (concrete): `loc_sum = sum(r["nLocations"] for r in
  csv_rows if isinstance(r["nLocations"], int))` (unknown rows are
  excluded from the sum, matching the honest-unknown doctrine) — plus a
  RED pin running full `phase_finish` over a never-settled row (the
  missing test class). Also worth surfacing the count of unknown-
  nLocations rows in the report instead of silently dropping them.

### [P2] ALREADY-KNOWN (C2 P2, still OPEN at HEAD) — re-verified end-to-end and sharpened: hit_new terminal + unsignaled card ⇒ false `no_match`, with DEFAULT-KNOB arithmetic making the skip likely
- File:line evidence: `board_dump.py:1413-1422` — a hit_new req whose
  card never got a signal record is absent from all three joins, is in
  `ts_terminal` (hit_new ∈ the terminal set, `board_dump.py:1356-1358`),
  index done → ships `{"status": "no_match"}`. Reproduced end-to-end
  with the real `phase_finish` (/tmp/h6_check4.py): li_index carries the
  titleSearch-appended verbatim card, ts state says hit_new with the hit
  recorded, no signals → JR2 ships `corroborationStatus=no_match`,
  `linkedinUrl=''`.
- Sharpening (new evidence, same finding): the hole is not just "ran
  finish one step early" — the DEFAULT knobs make under-fetching the
  expected outcome of the documented sequence: `--title-search-batch 50`
  appends up to ~50+ cards per round while `--signals-batch 40` fetches
  at most 40 per corroborate invocation, `phase_corroborate` ALWAYS
  exits rc 0 (cards remaining only surfaced in a print,
  `board_dump.py:649-652`), and the ts meta says `done: true` the whole
  time. Any refresh round with >40 new cards (or any blocked fetches
  consuming the batch) leaves hit_new cards unsignaled exactly when the
  operator follows the docstring ("then --phase corroborate again, then
  finish" — board_dump.py:720-721). Live today: 0 unsignaled cards /
  532 recorded hit ids all signaled (re-verified) — latent.
- Suggested fix (C2's, endorsed + extended): at finish, for reqs whose
  only verdict is the gate, cross-check the ts state `hits` ids (or the
  li_index titleSearch cards) against signals; ship `not_checked` +
  loud warning when a hit card was never fetched. Cheaper variant:
  titlesearch's meta only reports done=true when every hit_new card id
  has a non-blocked signal record (a "corroborate-since" watermark).

### [P2] ALREADY-KNOWN (H1 P2) — NOT closed by 098ab5c: the blocked-twin foreign-jr guard bypass still reproduces at HEAD (both variants)
- File:line evidence: `_blocked_record` hardcodes `"job_req_id": ""`
  (`corroborate.py:278`), so the foreign-jr guard
  (`corroborate.py:743-745`, `:794-796`) can never fire on blocked
  records. 098ab5c added only the `title_served` filter
  (`corroborate.py:857-859`) — it closes the card-CONSUMPTION variant
  (matched twin served by a title tier) but not the guard-bypass
  variant (matched twin serves NOBODY, so it is in neither `consumed`
  nor `title_served`).
- Proof at HEAD (real `compose_join`, /tmp/h6_check2.py + check3.py):
  (a) card X1 with a matched record naming JR1 (departed, off-board) +
  a blocked twin → matched twin blocked by the foreign-jr guard, X1's
  BLOCKED twin serves JR2 → `blocked_join = {'JR2': …}` with
  `linkedin_url` = X1's URL — a card jr-evidence attributes to another
  requisition, violating the INV-2 doctrine ("a foreign-reqId card
  serves NOBODY by title"); (b) same with JR1 ON-board but X1 a
  reqId-tier LOSER to a next-day-fresher twin: winner consumed, X1
  unconsumed, blocked twin serves JR2 (`blocked: ['JR2']`,
  URL https://li/X1). Row JR2 then ships `corroborationStatus=blocked`
  + the foreign card's linkedinUrl.
- Why it matters: the 098ab5c commit MESSAGE itself names the blindness
  ("_blocked_record hardcodes job_req_id:'' so the foreign-jr guard
  can't see through it") but the shipped fix only covers the
  consumption half; the added pin (`test_blocked_twin_never_double_
  serves`) uses jr-LESS records, so the guard-bypass variant stays
  unpinned. Latent live (0 blocked signals, 0 dual-record cards —
  re-verified). Suggested fix (H1's, still the right one): in
  `compose_join`, drop from `free_blocked` every card that has ANY
  matched record (`matched_ids = {_card_id(s) for s in matched}`) — a
  card with a matched twin never legitimately makes a req read
  `blocked`; pin with a RED test using a jr-carrying matched twin.

### [P3] ALREADY-KNOWN (H2 P3) — live-quantified: hit_indexed state lines with ZERO verbatim evidence = 17/33
- File:line evidence: `corroborate.py:447-454` — the `mark_indexed=True`
  branch appends known cards BEFORE (bypassing) the company-variant and
  `verbatim_match` filters, so ANY already-indexed card on the relevance
  page flags the req `hit_indexed` ("a verbatim card EXISTS but is
  already indexed" — board_dump.py:848-851) even when NO card on the
  page is a verbatim match for this req's title.
- Live recount (title_search.jsonl × list.jsonl, real
  `verbatim_match`): 17 of the 33 hit_indexed lines carry hits where
  NOT ONE passes `verbatim_match` — e.g. JR2025588 "Senior Software
  Engineer - Embedded Platform" → only hit "…Embedded Platform
  Middleware — Automotive and Robotics"; JR2018101 (DGX Cloud
  Production Engineering) → only "…Containers and Kubernetes";
  JR1997214 (GPU Performance) → only "…Vulkan Performance". These 17
  are really `no_card`; the recorded evidence class is wrong (the CSV
  outcome coincidentally matches — both statuses gate `no_match`
  identically at finish and neither is ever re-probed).
- Confirms H2's "diagnostic-only" severity call; the number matters for
  anyone consuming the state/stats ("21 hit_indexed emitted" is really
  ~4 true + 17 false). Fix unchanged: apply company+verbatim to known
  cards too before flagging `indexed`.

### Minor notes (all already known — listed for the record, no re-file)
- `ts_done` parsed but unused at finish (H4 P3; board_dump.py:1346-1352).
- Strike-capped reqs keep meta done=false forever → "re-run until
  done=true" is unreachable while any capped req remains in the
  population (H2 P3 / C2 P2 residual; finish's per-req gate stays
  B5-safe — verified 0 capped live).
- Detail-error rows ship definitive `questionnaire="false"` /
  `similarJobsCount=0` / `remoteFlag` from locationsText — the
  unknown-as-value class C4 P3 flagged (nLocations got the ""
  treatment; these siblings did not). 0 live rows.
- `applicantCensored="false"` on no-signal rows (H4 P3; its suggested
  fix — `""` when `num_applicants is None` — would also cover BLOCKED
  rows, which today recompute "false" from `None`).
- Gone-and-returned reqIds reset `first_seen` to the comeback date (D2
  P3 — now user-visible via CSV #29); similar_edges retains departed
  reqIds' edges after a −M refresh (A7; `details.items()` at
  board_dump.py:1455 — 0 stale live, verified 1,347/1,347 sources
  on-board).

## Verdict
P0×0 · P1×1 (NEW — finish crash on never-settled rows, introduced by the
H2-P1 fix) · P2×2 (both ALREADY-KNOWN, re-verified STILL OPEN at HEAD —
one sharpened with default-knob reachability, one proven only
half-fixed by 098ab5c) · P3×1 re-quantified live (17/33) + 6 known
residuals. Overall: the join composition and the per-req gate are as
sound as the fix-wave digest claims; the fresh damage sits in the
interaction between the newest fixes — 16982ae's honest `nLocations=""`
trips a latent type error in finish's report, and 098ab5c's blocked-twin
filter covers only half of H1's leak.

## What I checked and found CLEAN
- `compose_join` (corroborate.py:822-863): reqId-first ordering, card
  reservation (`consumed`), unserved-req pool, blocked-tier filtering by
  `consumed` + `title_served` — no matched-path double-serve; synthetic
  probes + live CSV (0 dup URLs re-confirmed via signals 1,502 unique
  ids / 0 mixed-status cards).
- `join_by_title` guard stack: verbatim × foreign-jr ordering (skip
  either way), own-jr blocked cards still join, seniority guard on the
  multiset tier, `used_cards` id-space consistent with `_card_id`
  (str ids everywhere live; `id(rec)` fallback unreachable for
  fetch_signals output). Multiset rows stamped, not mutating inputs;
  finish maps `titleMultiset` → `matchMethod` and → `"title"`
  crossSourceRepostEvidence class correctly (board_dump.py:1149-1153,
  1403-1408).
- C3 open question (multiset yield 0): REACHABLE and honestly empty —
  multiset-equality implies token-set equality implies F1=1.0, so every
  multiset pair also passes `verbatim_match`; it reaches tier 3 only
  when `job_key` differs (punctuation variants), which tier 1's
  suffix-stripping mostly absorbs. No ordering/stamp loss (unit-pinned;
  live 0 is legitimate).
- `join_population` ↔ finish parity: matched-only input ≡
  compose_join's internal status filter; blocked-served reqs land in
  `unmatched` (probed) and in `blocked_join` at finish (B5 before the
  gate) — consistent both sides.
- Finish per-req gate ordering (reqId > title > blocked > index_done ×
  ts_terminal): no unprobed no_match (re-verified 356/356 no_match reqs
  have terminal lines; not_checked=0); absent-state back-compat;
  done=true-but-drifted → not_checked pinned.
- `_load_details_state`: good-record preference, strike accounting
  across all records, never-settled error fallback (the marker works —
  the NEW P1 is strictly in the report aggregation downstream);
  `--refetch-similar` stale predicate (settled ∧ missing similarJobs ∧
  strikes<3) correct.
- `_repair_jsonl_tail`: atomic r+b+truncate; called by every appending
  phase (details/corroborate-signals/titlesearch idx+state/facet_tags/
  _append_jsonl); load-then-repair ordering safe (loader is
  corrupt-tail tolerant; repair guards the append).
- titlesearch phase mechanics: in-batch `known_ids` refresh, flush
  order (idx durable before state), breaker, strike-cap exclusion,
  meta recomputed from the state file, `population_now` snapshot.
- tagfacets rebase: legacy on-disk artifact (0 facetPop records, 21
  facetDone, 2,812 row lines — verified live) rebases correctly on the
  next run (stored_digest None ≠ current digest → markers superseded →
  lazy facetPop write before the first row line; early page-0 failure
  leaves state intact; finish's tag folding skips facetPop/facetDone).
- Watch: `_recoverable`/backlog crash windows self-heal (crash before
  the state rewrite leaves the row unseen → re-alerts as new);
  enrich_input cap + new-rows-first ordering; C5 budget cell shared by
  the main call only, lag pass never title-searches; `served_cards`
  1:1 across window+fallback paths; drop-known semantics in the watch
  deliberate (81a9757 commit + D1 verification). The verbatim-but-not-
  job_key window card is invisible to the fallback (known_ids) —
  known design trade-off, conservative direction, watch-feed only.
- `search_title`/`li_location`/`_parse_num_applicants`/
  `_paginate_query` soft-wall doctrine, `detail_payload` None-on-zombie,
  `clean_html` strip-then-unescape (double-unescape in title_tokens is
  idempotent for realistic input): read clean, no new flaws beyond
  H3's filed set.
- Live invariants re-derived from artifacts (not copied): li_index
  1,502 = 1,009 list + 493 titleSearch, 0 dup ids; signals 1,502 all
  matched, 0 blocked, 0 cards lacking non-blocked signals; ts state 852
  terminal (516 hit_new / 33 hit_indexed / 303 no_card), meta done=true
  probed=terminal=852 population=356 unprobed=0; CSV 1,406 × 44, 0
  detailError rows, 0 empty nLocations (the P1's latent status), 0
  blocked rows.
