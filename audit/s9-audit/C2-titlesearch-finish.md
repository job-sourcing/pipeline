# C2 — board_dump phase_title_search + phase_finish (S9 audit round)

Auditor: S9-C2 (independent, read-only). Scope: `scripts/board_dump.py`
phase_title_search (545-705), phase_finish (964-1196), _derive_csv_row
(813-961), CSV_COLUMNS (97-155), the finish gate (1009-1084); corroborate.py
join call sites as consumed by these two phases. Evidence: code reading +
live-data recomputation + two behavioral simulations (gate drift case,
breaker re-burn) + edge-case probes of _derive_csv_row in /tmp. Tests:
test_s9_titlesearch.py (39) + test_board_dump.py (74) re-run green.

## Findings

### [P0] Cross-tier 1:1 violation at the finish join call sites (Wave-A confirmed; mechanism verified; +2 distinct call-site issues)
- File:line evidence: `scripts/board_dump.py:1042-1046` — `sig_by_req =
  corroborate.join_by_req_id(matched, req_ids)` then `title_join =
  corroborate.join_by_title(matched, …)` passes **ALL** matched signals;
  `ingest/jobsearch/corroborate.py:591-598` builds `by_key` from every
  signal (no reqId-consumed filtering) and `:619` starts `used_cards`
  empty — a card that already served a req via its embedded `job_req_id`
  is re-assignable by the title tier to a different req. Same hole in the
  C3 multiset tier (`corroborate.py:636-643`, filters only
  `used_cards` — the title tier's own set).
- Data cross-ref from this audit's scope: 1,095 matched rows carry 1,045
  distinct linkedinUrls (50 URLs × 2 rows); **31 hit_new reqs — reqs for
  which phase_title_search DISCOVERED a verbatim card — ship no_match**
  because the finish join gave their card away (the discovery phase's own
  yield is sabotaged by the finish join; no_match breakdown today:
  268 no_card + 31 hit_new + 11 hit_indexed + 1 unprobed = 311).
- ADDITIONAL distinct issues at the same call sites (not in the Wave-A
  digest):
  1. `corroborate.join_population` (`corroborate.py:684-691`) — the
     population source for titlesearch — composes the tiers the SAME
     leaky way, so the no_match population (and meta `population`) is
     computed under the leak. Direction of error is benign-to-useful
     (over-probing), but any fix must land in the shared helper or
     titlesearch/finish parity (design review finding 8) breaks again.
  2. `board_dump.py:1048-1050` — `blocked_join` is called WITHOUT
     `req_locations` (the matched title_join passes it): a blocked card
     can be assigned to the wrong same-title req in the wrong city.
     Impact today: status-only (blocked), 0 blocked records in
     signals.jsonl — latent.
- Why it matters / how reachable: every `--phase finish` run; 54 rows
  carry a foreign requisition's URL/applicants/dates (Wave A), ~35 rows
  wrongly no_match.
- Suggested fix (concrete, = A2's simulation): reserve reqId-claimant
  cards and drop reqId-served reqs from the title-tier postings pool at
  BOTH finish call sites and inside `join_population` (or pass
  `used_cards`/served-reqs into `join_by_title`); regen via
  `--phase finish` (no re-fetch).

### [P1] Finish done-gate `ts_done` shortcut ships terminal no_match for never-probed reqs (A4 confirmed at code level; general class TODAY = 1 row)
- File:line evidence: `scripts/board_dump.py:1073-1078` —
  `elif index_done and (not ts_started or ts_done or r["reqId"] in
  ts_terminal): sig = {"status": "no_match"}`. With `ts_done=True`, ANY
  req absent from every join ships no_match regardless of `ts_terminal`.
  `ts_done` is a SNAPSHOT: written only by phase_title_search
  (`board_dump.py:691-696`) against that run's join population, and the
  meta's `population`/`unprobed` fields are **never read by finish**
  (only `done` is, line 1015-1016).
- General class, counted TODAY: **1 row** — JR2013322 (no ts state line,
  ships no_match; 311 no_match = 310 probed + 1 unprobed). Verified by
  CSV×state join; mechanism reproduced by simulation (unprobed req +
  ts_meta done=true → `no_match`; should be `not_checked`).
- THREE reachability paths (all live):
  1. Join-population drift between titlesearch and finish — details
     refetch (`--refetch-similar` rewrote 1,300 records with shifted
     startDates → greedy re-ranking) can demote a matched req to
     no_match after it was skipped as "matched" at probe time. This
     drift vector demonstrably fired in S9 (A1's JR2024968 flipped the
     other direction and was legitimately re-probed by the post-port
     rerun — the re-probe path works; the in-between window does not).
  2. Board refresh adds new no_match reqs after done=true; meta stays
     done=true until someone re-runs titlesearch, and nothing prompts
     that (done=true reads as "nothing to do").
  3. A titlesearch re-run that crashes (2-min sandbox kill) before the
     meta rewrite leaves the STALE done=true next to new unprobed reqs.
- Why it matters: B5 contract — "checked" verdicts for unchecked reqs;
  the exact class the design's P0 review said must never happen
  ("an interrupted titlesearch must not mislabel 300+ reqs").
- Suggested fix (concrete, = A4's): make the gate per-req —
  `elif index_done and (not ts_started or r["reqId"] in ts_terminal)`
  → no_match; else not_checked. `ts_done` stays informational (or is
  replaced by a finish-time recomputation of unprobed, which finish can
  do for free since it already computes the join). Verified safe on real
  data: flips exactly JR2013322 to not_checked.

### [P2] Circuit breaker is per-run, unpersisted, and head-of-line: a persistent wall re-burns 4 requests every run and permanently starves the reqs behind it
- File:line evidence: `scripts/board_dump.py:625`
  (`consecutive_blocked = 0` at every invocation), `:646-655` (trip at
  `corroborate.TITLE_SEARCH_BREAKER`=4), `:657` (reset on any success).
  Nothing in `title_search.jsonl`/`.meta.json` persists block history;
  blocked reqs keep their list position (`todo` = list order,
  `:613-614`, sliced `:623`).
- Simulation (this audit): persistent 403 wall, 8 reqs → run 1/2/3 each
  burn exactly 4 searches on JR1-JR4 (12 requests total, 12 state
  lines for 4 reqs); **JR5-JR8 are never probed in any run** and meta
  stays done=false forever. State file grows 4 blocked lines per run,
  unboundedly (no compaction, no attempts cap — contrast
  phase_details' 3-strike `attempts` counter, `board_dump.py:340-342`).
- Why it matters / how reachable: any soft wall (IP block) or any ≥4
  consecutive genuinely-empty result pages (`blocked_empty`
  misclassification of true no-results — the design's accepted
  ambiguity) wedges the phase permanently: done never becomes true,
  finish then correctly ships not_checked (B5 holds) but coverage
  silently stalls, and every retry hammers the walled endpoint.
- Suggested fix (concrete): persist a per-req `attempts` count in the
  state line (like details' 3-strike) and/or a run-level
  `consecutive_blocked` seed in the meta; on resume, order `todo`
  failed-last (or skip reqs at strike cap) so the batch moves past a
  blocked prefix.

### [P2] Crash-window flush order can orphan a terminal hit_new line from its cards — permanent wrong no_match, card unrecoverable
- File:line evidence: `scripts/board_dump.py:664-678` — per hit: card
  written to `ix` (buffered, `:667`), then state record written to `tf`
  and **`tf.flush()` runs BEFORE `ix.flush()`** (`:676-678`). A hard
  kill (SIGKILL — the repo's own "2-min bash limit" doctrine) in the
  window between the two flushes leaves the hit_new state line durable
  while its card(s) are still in the lost Python buffer.
- Consequence: the req is terminally probed (never re-probed), the card
  never enters li_index → no signal is ever fetched → finish ships
  no_match for a req we KNOW has a verbatim cross-post. The card data
  survives in the state record's `hits` list, but no code reconciles
  it (finish never reads `hits`; no rebuild path).
- Why it matters: worst-case outcome of the anticipated failure mode
  (timeout kill), silent, permanent.
- Suggested fix (concrete): flush `ix` BEFORE `tf` (card-first
  durability — a surviving card without a state line is benign: the
  re-probe re-searches, excludes the known id, and the join can still
  match the card), and/or on phase start, reconcile hit_new lines whose
  recorded hit ids are missing from li_index by re-appending from
  `rec["hits"]`.

### [P2] hit_new terminal + missing signals ⇒ no_match, with no guard for the skipped corroborate re-run
- File:line evidence: `board_dump.py:1069-1078` — a hit_new req whose
  card never got a signal (corroborate not re-run after titlesearch) is
  absent from all three joins, is in `ts_terminal`, and ships
  no_match. The required operator sequence lives only in the
  docstring (`:566-567` "then --phase corroborate (new cards'
  signals), then finish") and the phase-exit print (`:701-704`) —
  nothing at finish detects it.
- Why it matters / how reachable: "no_match" asserts not-cross-posted
  while titlesearch PROVED a verbatim card exists for the req (it
  appended it). Reachable by running finish one step early (or by the
  P2 crash above). TODAY: 0 occurrences — all 456 titleSearch cards
  have signals (verified: 0 recorded hit ids without signals) —
  purely latent.
- Suggested fix (concrete): at finish, for reqs whose only verdict is
  the gate, check the ts state `hits` ids against signals/li_index;
  ship not_checked (and warn loudly) when a hit card was never
  fetched.

### [P2] Test gaps on the critical paths of these two phases
- File:line evidence:
  - `test_s9_titlesearch.py:436-466` — `test_sibling_double_append_
    prevented`'s fake provider overrides `search_title` and IGNORES
    `known_ids` (returns `[]` for the 2nd call unconditionally), so the
    phase-level in-batch refresh (`board_dump.py:668`) is UNPINNED:
    deleting that line still passes. The `known_ids_seen` collection
    (`:450`) is dead (never asserted). Only the provider-level
    exclusion is pinned (`test_known_ids_excluded`).
  - No test for the P1: `ts_done=true` + unprobed req → expected
    not_checked (would fail today). `TestFinishTitleSearchGate` covers
    done=false+unprobed, done=true+probed, absent-state only.
  - No test for the P0 composition: `TestFinishJoin` uses disjoint
    cards per tier; no case where a reqId-served card is also a title
    candidate for another req.
  - No breaker-persistence / head-of-line / re-burn test (the breaker
    test covers a single run's stop only).
  - No v2.3 edge tests: titleMultiset evidence tag, missing-startDate
    + li-date basis, same-day boundary (only card-predates /
    card-newer / unmatched are covered, `test_board_dump.py:1081-1113`).
  - No drift-reprobe test (population recomputed per run — the
    designed JR2024968 behavior).
- Suggested fix (concrete): a fake provider that consults known_ids
  (real `search_title` against a canned page, as TestSearchTitle does)
  for the sibling test; the gate test with done=true + unprobed;
  a finish-level cross-tier fixture; the rest as listed.

### [P3] crossSourceRepostEvidence can emit "titleMultiset" — outside the documented ""|reqId|title enum
- File:line evidence: `board_dump.py:886` — `repost_evidence =
  (sig or {}).get("match_method") or "title"`; match_method is set to
  "titleMultiset" at `:1066-1068` when `match_tier == "multiset"`. CSV
  column #43 doc (`:150-154`) says ""|reqId|title. Probe confirmed: a
  multiset-matched row with card date < startDate emits
  `crossSourceRepostEvidence='titleMultiset'`.
- Why it matters: latent contract drift (0 multiset rows today, so 0
  CSV rows affected); fires the moment the C3 tier yields.
- Suggested fix: map tier explicitly — `"titleMultiset" → "title"`
  (suggestive), or extend the documented enum deliberately.

### [P3] Missing startDate + linkedin date labels the basis "startDate+linkedin" with no startDate present; CSV_COLUMNS #34 comment stale
- File:line evidence: `board_dump.py:887-895` — `elif li_date and not
  start: earliest = li_date[:10]` then the shared block sets
  `dom_basis = "startDate+linkedin"`. Probe confirmed: start="" +
  li_date → basis "startDate+linkedin", dom=143, evidence "" (evidence
  correctly empty). Column doc (`:134-136`) still says basis is
  "startDate" | "" and mentions watch-fed growth only — the S9
  linkedin-fed growth (144 rows of "startDate+linkedin") and the
  li-only case were never documented.
- Why it matters: 0 li-only rows today (A3 branch census) — latent
  label lie + doc drift.
- Suggested fix: emit "linkedin" for the li-only branch; update the
  column comment to the v2.3 enum actually produced.

### [P3] Module docstring stale for S9: titlesearch missing from flow/usage; "41 columns"/"v2.1" vs 43/v2.3; matchMethod comment omits titleMultiset
- File:line evidence: `board_dump.py:2` ("board-dump v2.1"), `:7`
  (flow "list → details → [corroborate] → [tagfacets] → finish" — no
  titlesearch), `:28-29` ("41 columns"), `:68-74` (usage block without
  titlesearch), `:126` (`"matchMethod", # 27 reqId|title|""` — omits
  titleMultiset which `:1066` emits). Also two conflicting column
  numbering schemes (docstring block vs CSV_COLUMNS comments).
- Suggested fix: one doc pass over the header (add titlesearch to flow
  + usage, 43 columns, v2.3, matchMethod enum, kill the duplicate
  numbering).

### [P3] phase_title_search never emits hit_indexed — no_card conflates "no card found" with "verbatim card in-index but join refuses"; terminal set duplicated at finish
- File:line evidence: statuses emitted are only hit_new/no_card/
  blocked/blocked_empty/error (`board_dump.py:640-675`); "hit_indexed"
  appears only in `_TS_TERMINAL` (`:542`) and finish's hardcoded tuple
  (`:1022-1023`) — the 12 hit_indexed lines are port artifacts
  (s9_port_probe.py). A req whose verbatim card is already in the
  index (excluded by known_ids) records no_card. The finish gate
  re-hardcodes the terminal tuple instead of referencing _TS_TERMINAL
  (DRY hazard if the set ever grows).
- Why it matters: diagnostic loss (the 11/12 hit_indexed-ship-no_match
  class — A4 P2 — is invisible in fresh state), plus divergence risk.
- Suggested fix: detect "hits excluded only by known_ids" (search
  without exclusion, diff) and emit hit_indexed; finish should import
  the frozenset.

### [P3] title_search meta: "probed"=="terminal" (design's probed/terminal distinction unimplemented); "population"/"unprobed" written but never consumed
- File:line evidence: `board_dump.py:692-696` writes probed and
  terminal both = len(all_probed); design C2 spec'd {done, probed,
  terminal} as distinct (probed = all state lines?). Finish reads only
  `done` (`:1015-1016`); population/unprobed are dead fields for
  finish (useful for humans only).
- Suggested fix: either implement probed = all lines (incl. retryable)
  or drop the field; make the P1 fix consume unprobed-at-finish-time.

### [P3] Breaker counts `error` statuses toward the trip (design says blocked/blocked_empty); exception classification is string-matching
- File:line evidence: `board_dump.py:639-647` — any `exc is not None`
  increments `consecutive_blocked` (including status "error" from
  non-403/non-blocked exceptions like timeouts); design C1/C2 say
  "breaker on 4 consecutive blocked/blocked_empty". Classification
  itself is substring matching on str(exc) (`:640-643`) — a 429 reads
  "error", a proxy "blocked by policy" message reads "blocked".
  Conservative direction (trips earlier), disclosed.
- Suggested fix: trip only on blocked/blocked_empty (or document the
  broader trip set); classify on exception type, not text.

### [P3] Finish edge derivation iterates ALL details reqIds (incl. departed) — off-board edges are one board-refresh away
- File:line evidence: `board_dump.py:1110-1118` — `for rid, det in
  details.items()` with no board-membership filter. TODAY: 0 off-board
  edges (all 60 departed details reqIds carry empty similarJobs —
  verified), but any future refresh that departs reqs WITH lists emits
  edges whose source reqId is off-board (A5 found 2 dangling TARGETS
  already).
- Suggested fix: filter `if rid in req_ids`.

### [P3] No cross-invocation locking — two concurrent titlesearch runs double-append cards
- File:line evidence: known_ids is per-process (`board_dump.py:621`);
  state/index appends have no lock (the package's pipeline_lock is
  unused by board_dump). Pre-existing doctrine assumption (serial CLI
  operator), latent for every phase, S9 added the highest-value
  append path.
- Suggested fix: adopt the existing pipeline lock or document the
  serial-invocation contract at the CLI.

## Verdict
P0×1 (confirmed, mechanism + 2 additional call-site issues) / P1×1
(confirmed, general class = 1 row today, 3 live reachability paths) /
P2×4 / P3×8 — the two S9 phases are structurally sound (terminal-only
resume, in-batch dedup, meta recompute, B5 gate direction, fresh join
recompute all verified), but the finish join composition is the known
P0, the done-gate has a systematically-reachable unprobed-no_match hole,
and both robustness gaps around the breaker and the crash window can
silently wedge or corrupt terminal state.

## What I checked and found CLEAN
- Resume semantics: `probed` counts ONLY _TS_TERMINAL lines
  (board_dump.py:608-614); blocked/blocked_empty/error retried; last
  terminal line wins per req; state 790/790 unique+terminal, 0 dups, 0
  flips (matches A4).
- Population parity titlesearch↔finish: both load list+details
  (last-wins)+signals identically, pass req_dates (filtered) +
  req_locations, and use the same join functions (join_population vs
  the manual two-step at 1042-1046 — same membership; design review
  finding 8 honored).
- Population recomputed per run from CURRENT signals/details —
  matched-then-unmatched reqs are probed next run (designed; proven
  live by JR2024968's no_card state after its drift).
- known_ids: built str-normalized from the full index (621), refreshed
  after EVERY accepted card (668), str-consistent with
  search_title's exclusion (corroborate.py:375-377); li_index 1,465
  unique ids, 0 dup lines, 456 source=titleSearch stamps, 0
  company-empty (company None guard at corroborate.py:378 verified);
  all 466 distinct state-recorded hit ids present in the index.
- Breaker wiring: TITLE_SEARCH_BREAKER=4, PAUSE_S=1.5 as designed;
  aborted run forces done=false; aborted line is itself retryable.
- Meta recompute: done recomputed from state ∩ THIS run's population
  after the batch (685-696) — reflects the batch's own appends; crash
  before the first state write leaves state-empty + meta-absent ⇒
  finish ships not_checked (B5-safe direction); corrupt meta ⇒
  ts_done=false (B5-safe).
- Finish recomputes the join FRESH from li_index-derivable signals +
  list + details every run — no stale join artifact exists (the
  corroborate-phase "join preview" is print-only).
- Gate B5 ordering: matched (reqId) → title → blocked → gate; a
  blocked-join req never ships no_match/not_checked; blocked_join
  path intact after S9 (test_blocked_card_surfaces_blocked_status
  green; synthetic no_match/not_checked sigs derive empty
  link-columns correctly).
- _derive_csv_row v2.3 rules: earliest=min(start, li) with
  strict `li_date < start[:10]` (same-day not evidence — verified 30
  same-day rows untagged via A3, code-confirmed); dom = snapshot −
  earliest; basis "startDate+linkedin" only when li moved the floor;
  postingAgeDays=dumpDate−start; dateDelta guarded; A3's full-
  population 0-mismatch recomputation corroborated at code level.
- CSV write: utf-8-sig + newline="" + DictWriter(CSV_COLUMNS,
  extrasaction="ignore"); row dicts carry exactly the 43 keys; header
  byte-exact (A1); report.txt and {out}.json counts recomputed from
  the same csv_rows (matched 1,095 / no_match 311 / edges 6,644 /
  facet-tagged 1,406 — all reconcile).
- CLI surface: --phase choices include titlesearch; --title-search-
  batch default 50 matches design; --refetch-similar wired only into
  phase_details and its help text matches the actual predicate
  ("settled rows whose last-wins record lacks the similarJobs key" —
  modern records always carry the key, even for empty lists).
- Tests re-run green: test_s9_titlesearch.py 39/39, test_board_dump.py
  74/74.
- Cross-refs verified, not re-filed: firstSeenDate=dumpDate,
  applicantCensored dropped (A1 P2s — code-confirmed at 1055/928-937);
  11/12 hit_indexed ship no_match (A4 P2); li_index.meta cards=1009
  stale (A4 P3); port/native state schema drift (A4 P3); failed
  refetch-similar error record shadows good record at finish (A5 P2 —
  latent, 0 error records).
