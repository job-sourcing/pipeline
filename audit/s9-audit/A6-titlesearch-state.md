# A6 — title_search state machine + li_index + signals integrity (S9-A4)

Scope: `nvidia_us_fulltime.title_search.jsonl` (790 rows) + `.title_search.meta.json`,
`li_index.jsonl` (1,465), `signals.jsonl` (1,465), the board list, and the code that
produced them: `scripts/board_dump.py::phase_title_search`, `ingest/jobsearch/
corroborate.py::search_title/join_population`, `ingest/scripts/s9_title_probe.py`
(probe), `ingest/scripts/s9_port_probe.py` (port). All numbers below recomputed from
the actual data with the actual library code (no re-fetching; READ-ONLY audit).

## OPEN QUESTION (b) — 770 → 790: FULLY ACCOUNTED, idempotence HELD

The state grew by exactly **20 NEW reqIds probed by a legitimate rerun of
`--phase titlesearch` after the Sep-15 board refresh**. No already-terminal req was
re-probed; no status was flipped; no duplicate probe lines exist.

### Probe → production accounting (status × reqId)

| status | probe 770 | production 790 | delta | composition of delta |
|---|---|---|---|---|
| hit_new | 481 | 490 | +9 | 9 NEW reqIds (rerun), 0 flips |
| no_card | 277 | 288 | +11 | 11 NEW reqIds (rerun), 0 flips |
| hit_indexed | 12 | 12 | 0 | all ported verbatim |
| **total** | **770** | **790** | **+20** | 20 NEW reqIds, 0 re-probes |

- production state = 790 lines, **790 unique reqIds** (0 duplicates), statuses only
  `hit_new|hit_indexed|no_card` — **zero** `blocked|blocked_empty|error` lines ever
  written (the retry/breaker paths exist in code but were never needed).
- the 20 rerun reqIds ⊆ the board's net-new rows (Sep-13 `1eb7325` list 1,395 →
  current 1,406 = **+22/−11 by reqId**; all 20 are among the +22). They were
  no_match-and-unprobed at rerun time, exactly what `todo` selects
  (board_dump.py:613-614).
- the probe itself was exhaustive over its source population: v2.1 CSV had exactly
  **770 no_match rows** and the probe file has 770 unique reqIds — a 1:1 cover.
- 6 probe-era reqIds have since departed the board (all in the −11 gone set; all
  `no_card`). Stale-but-harmless state lines (see P3-4).
- 770 shared reqIds: **0 status flips** between probe and production (ported
  verbatim by s9_port_probe.py:47-51).
- Rerun context reproduced exactly: simulating the last titlesearch invocation
  (a7c5aea-era details + the 1,009 list-era signals over the current 1,406 board,
  via the real `corroborate.join_population`) yields **population = 782, matching
  meta.json exactly**; todo = 782 − (770∩782=762) = 20. The 8 probe-era reqs outside
  the then-population had become title-matched after the board refresh — benign.

### li_index 441 → 456 titleSearch cards: FULLY ACCOUNTED

| source of cards | count | evidence |
|---|---|---|
| ported from probe (s9_port_probe.py) | **441** | probe's distinct not-already-indexed hit ids = 441; all 441 present in li_index, 0 missing |
| rerun of phase_title_search | **15** | the 9 new hit_new reqs' hits = 15 instances → 15 distinct cards, all appended with source=titleSearch |
| **total titleSearch** | **456** | + list-era 1,009 (no source field) = 1,465 |

- probe hit instances: 502 = 490 new + 12 already-indexed; 490 new instances → 441
  distinct (49 sibling collapses — the port's known_cards refresh worked).
- rerun: 15 instances → 15 distinct (no in-batch sibling collision arose; the
  in-batch `known_ids.add` refresh at board_dump.py:668 was available anyway).

## Findings

### [P1] Finish gate's `ts_done` shortcut ships an UNPROBED req as terminal `no_match` (reshuffle loser)
- File: scripts/board_dump.py:1073-1078 (`elif index_done and (not ts_started or ts_done or r["reqId"] in ts_terminal): sig = {"status": "no_match"}`); meta write at board_dump.py:685-696.
- Evidence: **JR2013322** ("Senior System Software Engineer - CUDA Chips") ships `no_match` in CSV v2.2 (a7c5aea) AND the current v2.3, but is **not in the 790-line title_search state — it was never probed**. Reconstruction: it was title-matched (v2.1 and at titlesearch time) to card 4451451918 ("…CPU SoC Boot Firmware"); the DESIGNED sequence titlesearch→corroborate→finish added 456 cards/signals to the greedy 1:1 pool between the `done:true` computation and finish; the reshuffle reassigned 4451451918 to JR2016558 ("…AV Platform"), dropping JR2013322 into no_match. The gate then labels it no_match because `ts_done` is true — the per-req `in ts_terminal` check is short-circuited away. Current no_match 311 = 310 probed + this 1 unprobed (recomputed from real data with the real join code).
- Why it matters: B5 contract violation — "no_match is only final when the title-search ran to completion over the no_match population" (design C2 §7, the review-round P0). The final population is never re-checked; any pool growth between done-computation and finish (which the designed sequence guarantees) can produce such rows. Blast radius here: 1 row of 1,406 (0.07%); the row demonstrably HAD a cross-post in v2.1, so the label "not cross-posted (within the checked window)" is factually wrong for it.
- Suggested fix (concrete): in phase_finish, when `ts_started`, require per-req membership: `elif index_done and (not ts_started or r["reqId"] in ts_terminal):` → no_match; the `ts_done` disjunct becomes report-only. Verified safe on this data: flips exactly JR2013322 to `not_checked`, leaves all 310 probed no_match rows and all 1,095 matched rows unchanged, and preserves pre-S9 semantics via `not ts_started`. (Better still: surface a "population drift since done" warning so the operator re-runs titlesearch, which would probe JR2013322.)

### [P2] 11 of 12 `hit_indexed` reqs still ship `no_match` — the matcher-miss class the round identified but did not close
- File: data ingest/data/workday/nvidia_us_fulltime.title_search.jsonl (12 hit_indexed rows) ↔ nvidia_us_fulltime.csv; design-s9-titlesearch.md §1 ("5/325 probe reqs had a verbatim card in-index all along — … the C3 tier and greedy pool growth close most of these").
- Evidence: the 12 hit_indexed reqs verbatim-hit 10 distinct cards that were ALREADY in the li_index (one card, 4451451918, is verbatim-hit by 3 sibling reqs); current CSV outcome: 1 matched (JR2005388), **11 no_match**. Their verbatim cards sit in the index but the greedy 1:1 join refuses assignment (pool contention / location-proximity ranking), and the C3 multiset tier produced 0 final matches (open question a).
- Why it matters: these rows are B5-honest (probed = checked) but the no_match label reads "never cross-posted" while a verbatim cross-post is in-index — misleading output, and the design's own justification for C3 ("predicate coherence") predicted these would mostly close. Worth a disclosure line in the coverage report and a check on why C3 yielded 0.
- Suggested fix: disclose the 11 in the v2.3 coverage report; if C3's zero-yield is confirmed buggy (other auditor's scope), re-run finish only.

### [P3] `li_index.meta.json` stale after port/rerun appends: cards=1009 vs actual 1,465
- File: ingest/data/workday/nvidia_us_fulltime.li_index.meta.json (`"cards": 1009, done: true, indexed_at 2026-09-13`); append sites s9_port_probe.py:70-72 and board_dump.py:667 never touch the meta.
- Benign today (done=true correctly prevents re-indexing; the corroborate signals sub-step picks up appended cards — evidenced by 456 signals fetched 2026-09-15), but any consumer of the meta's card count is misled. Fix: have phase_title_search/port bump `cards` (or add an `appended` counter) when appending.

### [P3] State-record schema drift between ported and native lines
- File: ingest/data/workday/nvidia_us_fulltime.title_search.jsonl — port-era `hits` objects carry 7 keys (`already_indexed`, `score` extra; 502 instances) vs phase-native 5-key hits (15 instances); s9_port_probe.py:49-50 copies probe `hits` verbatim.
- No production consumer reads `hits` (only reqId+status), so cosmetic. Fix (optional): strip to the 5-key shape in the port.

### [P3] Commit a7c5aea's board-churn claim "+93/-82" is not reproducible from committed artifacts
- Evidence: `git show 1eb7325:a7c5aea` list/CSV reqId-set diff = **+22/−11** (list 1,395→1,406; CSV v2.1→v2.2 same; details unique reqIds 1,445→1,466 = +21). No committed pair of artifacts diffs by +93/−82; the number presumably came from a transient/uncommitted mid-refresh dump (the watch's own Sep-15 view was "+14 new, −11 gone" vs its state).
- Misleading provenance for future archaeology. Fix: none possible post-hoc; note in worklog (done here).

### [P3] Stale state lines for departed reqIds + CONTEXT.md source-label nit
- 6 title_search lines (all `no_card`, probe-era) are for reqIds no longer on the board — the port (s9_port_probe.py:44-46) never checks current board membership. Harmless: `todo` intersects current rows (board_dump.py:613) and finish only emits CSV rows for board reqs. Also CONTEXT.md says "source: list=1,009" — the 1,009 list-era cards have NO `source` field at all (absent ≠ "list"); trivial doc nit.

## Verdict
P0×0, P1×1, P2×1, P3×4 — the state machine, port, and card/signal plumbing are
sound and the 770→790 / 441→456 deltas are fully and benignly accounted; the one
real defect is a narrow but systematic hole in the finish gate (unprobed reshuffle
loser shipped as no_match), plus a disclosed-class quality gap (11 hit_indexed
still no_match).

## What I checked and found CLEAN
- **State shape**: 790 lines / 790 unique reqIds / only the 3 terminal statuses; no blocked/blocked_empty/error lines anywhere (probe or production).
- **Resume semantics**: rerun probed only unprobed no_match reqs — 0 re-probes of terminal reqs, 0 duplicate lines, 0 status flips (770 shared reqIds identical probe→production).
- **done=true legitimacy at write time**: recomputed the code's done condition with a faithful reconstruction (a7c5aea details + 1,009 list-era signals over the 1,406 board via the real `join_population`): population 782, unprobed 0 — meta exactly matches; the meta recompute reads the state file after the batch (board_dump.py:685-690), so it includes the batch's own lines.
- **Board coverage**: every state reqId is a real board reqId (784 current + 6 in the −11 departed set, all v2.1-board reqs at probe time); every current-board req is either matched (1,095), terminally probed (310 of the 311 no_match), or the single P1 row.
- **hit_new → append integrity**: all 456 distinct hit_new card ids ARE in li_index with source=titleSearch (0 overlap with list-source ids); every rerun hit card present.
- **hit_indexed semantics**: the 12 rows' 10 distinct cards are all list-source, present exactly once (no duplication from the port — known_cards skip at s9_port_probe.py:53-55 works).
- **Port idempotence**: re-running the port is safe (ported_reqs from state + known_cards from index guard both appends); the only crash window (state written, cards not) causes card LOSS not double-append, and did not occur (441/441 present, 0 dups); no id appears under both source values; company=None trap fixed (0 empty-company titleSearch cards).
- **li_index integrity**: 1,465 cards, 1,465 unique ids, 0 duplicate lines; source split 1,009 list-era + 456 titleSearch; job_key collisions (disclosed-fine class): 219 keys with 2+ cards / 526 extra cards index-wide, 27 keys held by both a list and a titleSearch card, 26 extra titleSearch-internal collision cards.
- **signals ↔ li_index**: exact 1:1 by linkedin_job_id both directions (0 orphans each way); all 1,465 status=matched; **0 field drift** on title/company/linkedin_url/location between each signal and its card (no card was re-fetched-and-changed); fetched_at present 100% (list-era: 752@2026-09-10 + 257@2026-09-13; titleSearch: 456@2026-09-15, latest 05:07:48Z — 51s before the a7c5aea commit, timeline airtight).
- **search_title contract** (corroborate.py:343-383): one page, exact-title keywords, known_ids exclusion, verbatim_match + company-variant filter, exceptions-as-values, 200-empty ⇒ CorroborationBlocked('blocked_empty') — matches design C1; breaker TITLE_SEARCH_BREAKER=4 and PAUSE 1.5s are module constants as specified.
- **Cross-tab probed-status × current outcome** (on-board 784): hit_new 490 → 459 matched / 31 no_match; hit_indexed 12 → 1 matched / 11 no_match (the P2); no_card 288 → 268 no_match / 14 matched (looser job_key join to sibling cards) / 6 departed; sums reconcile to CSV matched=1,095 / no_match=311 exactly.
- **CSV/report consistency**: report.txt line "signals: matched=1095 no_match=311 blocked=0 not_checked=0" matches the CSV exactly (not_checked=0 confirmed — nothing is hiding in not_checked; the only B5 hole is the P1 row mislabeled no_match).
