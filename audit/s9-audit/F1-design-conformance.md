# S9 design-vs-implementation conformance (S9-F1, design-conformance auditor)

Independent read-only audit. Question: does the shipped code do what
`audit/design-s9-titlesearch.md` **v2** promises — and is every design
commitment implemented, explicitly deferred, or silently dropped? Scope:
C1–C5 normative statements, the v1→v2 changelog (16 findings), silent scope
cuts, code-deviation comments, cross-doc consistency vs design-board-v2.
Test pinning is E1's (9/14 scored) — referenced, not re-derived. Wave-A/A4
mechanisms are cross-referenced and adjudicated on the DESIGN side only.

Files/lines verified against the working tree at commit e779756-era HEAD:
`ingest/jobsearch/corroborate.py` (708 ln), `scripts/board_dump.py` (1,266),
`scripts/gha_board_watch.py` (1,163), `ingest/jobsearch/sources/linkedin_guest.py`
(269), plus the port script `ingest/scripts/s9_port_probe.py` and live state.

## The conformance table (primary deliverable)

Legend: **MATCH** = code does what the design says. **DRIFT** = implemented
but deviates from the design's letter/intent (direction noted). **DROPPED** =
design commitment absent from code with no disclosed deferral.

### C1 — canonical predicate API + `search_title()` (corroborate.py)

| # | Design claim (§2 C1) | Code reality | Verdict |
|---|---|---|---|
| C1.1 | `TOKEN_STOPWORDS` / `SENIORITY_TOKENS` ONE canonical module-level frozensets | corroborate.py:115-124, module-level, single definition; no production script-local copies (probe scripts retain historical copies — research artifacts) | MATCH |
| C1.2 | `title_tokens(title) -> list[str]` canonical tokenizer | corroborate.py:127-131 (lowercase alnum runs ≥2 minus stopwords) | MATCH |
| C1.3 | `token_multiset_key(title, company) -> tuple`, sorted token MULTISET | corroborate.py:140-147 — `tuple(sorted(findall))` (multiset, stopwords KEPT) + company | MATCH |
| C1.4 | `verbatim_match` = token-set F1 ≥ 0.95 AND seniority-set equality | corroborate.py:150-165, exactly (empty-set + no-intersection guards included) | MATCH |
| C1.5 | `li_location`: "US, CA, Santa Clara" → "Santa Clara, California"; unparsable → "United States" | corroborate.py:189-196 (+_US_STATES table 170-186); remote/country-level fall through to "United States" | MATCH |
| C1.6 | `search_title(self, req_title, location, known_ids) -> tuple[list[dict], Optional[Exception]]` | corroborate.py:343-345 — signature is `(+ company: str = "NVIDIA")`, an additive default kwarg | DRIFT (benign, additive; design signature stale — every caller passes `company=`) |
| C1.7 | ONE guest page (start=0, relevance sort), `keywords=<exact req title>` | corroborate.py:359-361 — single `fetch_text`, `start: 0`, `keywords=(req_title).strip()`, NO `sortBy` (server default = relevance; `_paginate_query` explicitly passes `sortBy=DD` so the omission is deliberate). No pagination loop anywhere in `search_title` | MATCH |
| C1.8 | Returns NVIDIA-company cards passing `verbatim_match`, excluding `known_ids` | corroborate.py:372-382 — company-variant filter (`nvidia`, `nvidia ai`), known_ids filter, verbatim filter, in that order | MATCH |
| C1.9 | Caller refreshes `known_ids` per accepted card WITHIN the batch (sibling double-append) | board_dump.py:668 `known_ids.add(...)` per appended card — MATCH for the dump. Watch fallback (gha_board_watch.py:382-383) rebuilds `{c["id"] for c in cards}` per req and never refreshes: a sibling hit is re-searched and re-detail-fetched, then dropped by `served_cards` (line 400) — redundant fetch, not double-assign | DRIFT (watch path; P3-7) |
| C1.10 | Exceptions RETURNED AS VALUES, never propagated (`_paginate_query` shape) | corroborate.py:364-365 `return [], exc` | MATCH |
| C1.11 | `page_cards == 0` ⇒ `blocked_empty`, retryable — NEVER terminal no_card | corroborate.py:366-371 raises `CorroborationBlocked("blocked_empty: …")`; board_dump.py:640 maps it to `rec["status"]="blocked_empty"`; not in `_TS_TERMINAL` (542) → retried | MATCH (classification itself is substring-sniffing on `str(exc)` — fragile, P3-3) |
| C1.12 | `TITLE_SEARCH_PAUSE_S = 1.5`, `TITLE_SEARCH_BREAKER = 4` | corroborate.py:108-109, literal | MATCH |
| C1.13 | Breaker on 4 consecutive **blocked/blocked_empty** | board_dump.py:639-647 and gha_board_watch.py:386-388 increment `consecutive_blocked` on ANY exception value — transport `error` statuses count too | DRIFT (broader than design, conservative direction; P3-2) |
| C1.14 | Politeness 1.5 s (risk-table mitigation #1) | board_dump.py:681 sleeps after EVERY probe (all outcomes) — MATCH. Watch fallback: the sleep at gha_board_watch.py:415 is bypassed by all six `continue` paths (exc 387-388, no-hits 390-391, fetch-exception 397-398, not-s/served 400-401, foreign-jr 411) — the most common outcomes (no-hits ≈37.5%+) search back-to-back with zero pause | DRIFT (watch path; **P2-2, new**) |

### C1a — `no_match_population()` join helper

| # | Design claim | Code reality | Verdict |
|---|---|---|---|
| C1a.1 | Helper named `no_match_population()` returning matched/no_match/**not_checked** sets | corroborate.py:672-691 — named `join_population`, returns a **2-tuple** `(matched, unmatched)`; no not_checked component (finish derives it via the index/ts gates) | DRIFT (name + return shape; P3-1) |
| C1a.2 | "used by board_dump (titlesearch **+ finish**) AND the watch" | Used by titlesearch ONLY (board_dump.py:597). finish re-composes `join_by_req_id` + `join_by_title` + `blocked_join` inline (board_dump.py:1042-1050); the watch never calls it (gha_board_watch.py has zero references) | **DROPPED** for 2 of 3 named callers (P2-4) |
| C1a.3 | Kills the 3-copy join drift: "finish, corroborate preview, watch inline" | finish: same functions + same req_dates/req_locations inputs → parity today, but composition is a private copy. **corroborate preview: still drifted** — phase_corroborate (board_dump.py:527-530) calls `join_by_title` with NO req_dates/req_locations, exactly the drift review finding 8 named; its printed "join preview" numbers can disagree with finish. Watch: still a private matcher (see C5.4) | **DROPPED** (the preview drift the changelog claims to fix is still live; P2-4) |
| C1a.4 | req_dates/req_locations included (finding 8) | titlesearch builds both (board_dump.py:587-596) and passes them (601) — but the 10-line construction block is copy-pasted between titlesearch (587-596) and finish (1032-1041) | MATCH (inputs), DRIFT (duplicated construction — the drift class C1a existed to kill) |

### C2 — `--phase titlesearch` (board_dump.py)

| # | Design claim | Code reality | Verdict |
|---|---|---|---|
| C2.1 | Runs AFTER corroborate; loads list+details+signals+li_index; population via the SHARED helper with dates+locations | board_dump.py:569-601; hard-requires list+signals (rc 2), soft-tolerates absent details/index (dates/locations silently degrade to empty — parity preserved only because finish would degrade identically) | MATCH (guard strength softer than "needs details" wording) |
| C2.2 | State `{out}.title_search.jsonl`, one line per probed reqId; append-only | board_dump.py:606, 628-676 | MATCH |
| C2.3 | `probed` = terminal ONLY (`hit_new\|hit_indexed\|no_card`); `blocked\|blocked_empty\|error` retried | `_TS_TERMINAL` board_dump.py:542; resume filter 608-614 keeps only terminal reqIds → non-terminal lines retried | MATCH |
| C2.4 | Status name `hit_indexed` is a producible terminal status | **Never written by production code.** phase_title_search can only emit `hit_new` (670) or `no_card` (674) because `search_title` excludes `known_ids` upstream — a req whose verbatim card is ALREADY indexed (but unjoined) reads `no_card`. The only writer of `hit_indexed` is the research probe script `ingest/scripts/s9_title_probe.py:110`; the 12 live rows are ported state | **DRIFT** — status dead in production, `no_card` silently narrowed to "no NEW card" (**P2-1**) |
| C2.5 | Hit cards appended to li_index with `source: "titleSearch"` | board_dump.py:664-667 | MATCH |
| C2.6 | `--title-search-batch` default 50 | argparse board_dump.py:1239-1241, `default=50`; batch slice 623 | MATCH |
| C2.7 | Circuit breaker 4 consecutive blocked/blocked_empty | board_dump.py:646-655, threshold `corroborate.TITLE_SEARCH_BREAKER`(=4), abort line stamped `aborted: true`, batch stops | MATCH (breadth drift per C1.13) |
| C2.8 | Completion meta `{done, probed, terminal}` updated EVERY invocation | board_dump.py:683-696 — recomputed from the state file each run, schema `{done, probed, terminal, population, unprobed}` | MATCH (+extras; `probed` ≡ `terminal` always both `len(all_probed)` — the design's two fields are degenerate as implemented, P3-4) |
| C2.9 | `done: true` only when **every no_match req** has a terminal status | board_dump.py:689-691 evaluates `unprobed` against `population_now` = THIS run's join population. Live meta: `population=782, terminal=790, unprobed=0, done=true` — 8 terminal reqs already left the population (population drift is real in production), and JR2013322 entered finish's no_match population with NO terminal line yet ships `no_match` (verified: sole such CSV row) | **DRIFT** — the design's quantifier has no temporal anchor; this is the design-spec root of A4's confirmed P1 (**P1-adj**) |
| C2.10 | Next `--phase corroborate` fetches new cards' signals (sub-step 2) | phase_corroborate board_dump.py:494-523 picks up index cards lacking settled signals | MATCH |
| C2.11 | Finish consumes the meta: no_match requires titlesearch done; unprobed ⇒ `not_checked` | board_dump.py:1073-1084 truth table: (a) ts done=false + req terminal → no_match ✓; (b) ts done=false + unprobed → not_checked ✓; (c) index not done → not_checked (sig=None) ✓; (d) ts done=true → no_match for ALL unmatched, per-req `ts_terminal` short-circuited by `or ts_done` — the letter of the design, and the A4 hole; (e) **ts never started → no_match allowed** (code-authored pre-S9 compat policy, board_dump.py:1006-1008 comment) — a truth-table row the design never states | **DRIFT** — design's truth table missing rows (d)-reconciliation and (e); amendment required (P1-adj / docs) |
| C2.12 | CSV v2.3 #42 `earliestEvidenceDate` = min(startDate, linkedinPostedDate); #43 `crossSourceRepostEvidence` = ""\|reqId\|title | board_dump.py:147-155 (columns), 875-895 + 958-960 (derivation). #42 exact. #43 = `sig.match_method or "title"` (line 886) — a `titleMultiset` match would stamp `titleMultiset`, outside the documented enum (0 live rows; C4 cataloged). These columns have NO design home — design-s9 §2 never specs them, design-board-v2 stops at 31 columns | MATCH (mechanics) / DRIFT (enum + no design doc owns them; P3-6) |

### C3 — `join_by_title` multiset tier

| # | Design claim | Code reality | Verdict |
|---|---|---|---|
| C3.1 | Second greedy pass keyed on token MULTISET (no stopword removal) + company | corroborate.py:628-666; `token_multiset_key` keeps stopwords (146) | MATCH |
| C3.2 | Seniority-set equality guard | corroborate.py:650-652 present | MATCH (vacuous in logic — equal token multisets imply equal seniority sets, E3-verified; design should note it's dead weight) |
| C3.3 | Same greedy 1:1 + location/proximity ranking | corroborate.py:644-666 mirrors the job_key tier's ranking/assignment | MATCH |
| C3.4 | Only over pairs the job_key tier did NOT consume | corroborate.py:634 (`remaining_reqs`), 637-640 (skips `used_cards`) — true WITHIN join_by_title | MATCH |
| C3.5 | Risk table: "reqId join outranks" + "1:1 assignment" (absolute) | Req-level: yes (finish board_dump.py:1058-1068 serves reqId tier first). Card-level: NO — join_by_title's `used_cards` starts empty (corroborate.py:619) because finish passes ALL matched signals (1042-1046) without reserving reqId-tier cards → 50 dup URLs, 54 misattributions (Wave-A P0, B2-confirmed). The design's absolute 1:1 claim is delivered per-tier only | **DRIFT** — design under-specifies cross-tier composition; the docs-side root of the round's confirmed P0 (**P0-adj**) |
| C3.6 | `match_tier: 'multiset'` stamp → matchMethod `titleMultiset` | corroborate.py:665 stamps; finish maps at board_dump.py:1066-1068. Live: 0 rows (orchestrator question a — tier reachable per B2's unit tests, empty on this data) | MATCH (outcome discrepancy vs the design's "1/213 pairs" justification is a data question, not conformance) |

### C4 — `job_key` whitespace collapse

| # | Design claim | Code reality | Verdict |
|---|---|---|---|
| C4.1 | `re.sub(r"\s+", " ", …)` in `sources/linkedin_guest.py` | linkedin_guest.py:97, inside job_key's normalize step (title and company) | MATCH |
| C4.2 | Side effect disclosed: job_key is also the `fetch()` ingestion dedup key | linkedin_guest.py:230-234 (`seen_keys`), docstring 88-93 cites design finding 13 | MATCH |

### C5 — watch title-search fallback

| # | Design claim | Code reality | Verdict |
|---|---|---|---|
| C5.1 | Watch feed has NO corroborationStatus field; no state changes; signal-less rows retried by the lag pass | Feed rows carry `signals` only (gha_board_watch.py:913-916); lag pass retries signal-less rows (956-994) — but only within `RECORROBORATE_DAYS=2` (963), and post-C5 the retry is WINDOW-match only (never title search), so a title-search miss is never re-searched by anything | MATCH (mechanics) / DRIFT (the "already retried" sentence is now misleading — undisclosed 2-day bound + no title-search retry; P3-4) |
| C5.2 | Fallback runs ONLY in the MAIN invocation; lag pass NEVER title-searches | Main call passes `title_search_budget=[TITLE_SEARCH_MAX]` (911-912); lag call passes nothing (976-977) → `title_search_budget is None` → early return (360-361). Verified: exactly two `corroborate_new` call sites | MATCH |
| C5.3 | `TITLE_SEARCH_MAX` (default 40), run-level cap via shared counter | gha_board_watch.py:113 (env-overridable, default 40), cell created per run (912), decremented per search (384), checked (363, 368) | MATCH |
| C5.4 | "Unify the watch's inline matcher on `corroborate.join_by_title` … scripts reduce to state orchestration" | `_window_match` (gha_board_watch.py:252-309) is still a private implementation: its own job_key bucketing, its own greedy 1:1, its own reqId-exact/foreign-serves-nobody policy; never calls `join_by_title` or `join_population`. The S9 refactor moved it from inline-in-`corroborate_new` to a helper — not unification | **SILENTLY-DROPPED** (changelog item 11; P2-4) |

### v1→v2 changelog walk (16 review findings)

| # | Finding (design's claim of absorption) | Code reality | Verdict |
|---|---|---|---|
| 1 | P0 completion meta + finish gate (unprobed ⇒ not_checked) | Implemented (C2.8/9/11) — with the temporal-quantifier gap (C2.9) and the absent-state row (C2.11e) the design never specified | ABSORBED, spec incomplete |
| 2 | P1 probed = terminal only | C2.3 | ABSORBED |
| 3 | P1 watch C5 corrected | C5.1-3 | ABSORBED |
| 4 | P1 C3 re-specified (multiset + predicate coherence) | C3.1-4; justification carried in code comment corroborate.py:628-633 | ABSORBED |
| 5 | P2 blocked_empty | C1.11 | ABSORBED |
| 6 | P2 in-batch known_ids refresh | Dump: C1.9 ✓; watch: no refresh (C1.9 drift) | PARTIALLY ABSORBED |
| 7 | P2 honest 73-76% projection **+ reshuffle disclosure in "the v2.2 coverage report"** | Projection lives in design §1 only. NO shipped artifact discloses the discount breakdown or the assignment reshuffle: report.txt (board_dump.py:1147-1189) has none; repo-wide grep for reshuffle/discount/coverage-report in .py = zero hits. MUST-commitment unfulfilled | **SILENTLY-DROPPED** (P2-3) |
| 8 | P2 shared no_match_population helper (+details load) | C1a.1-4: helper exists, adopted by 1 of 3 callers; the preview drift it names is still live | PARTIALLY ABSORBED |
| 9 | P2 port migration as discrete **tested** step | `ingest/scripts/s9_port_probe.py` exists (docstring cites finding 9) and ran (790-line state). But its "Atomicity" claim is false in the crash window: state lines and cards are two separate appends (67-72); a kill between them permanently skips those reqs' cards on re-run (ported_reqs read from TS, line 29-32). Test: zero (E1's missing-test finding) | PARTIALLY ABSORBED (P3-5) |
| 10 | P2 canonical tokenizer API (no script-local copies) | corroborate.py:111-165; production paths clean (C1.1) | ABSORBED |
| 11 | P2 watch matcher unified on join_by_title | C5.4 | **SILENTLY-DROPPED** |
| 12 | P3 exceptions as values | C1.10 | ABSORBED |
| 13 | P3 C4 dedup side effect disclosed | C4.2 | ABSORBED |
| 14 | P3 named constants | C1.12 + TITLE_SEARCH_MAX | ABSORBED |
| 15 | P3 claims softened (9% location ceiling) | Doc-internal; nothing to verify in code | N/A (doc) |
| 16 | P1 full test matrix (§5) | E1 scored 9/14 pinned, 2 missing (mid-batch crash, port migration) | E1's scope — cross-ref |

### Scope-cut checks (non-goals respected?)

| Check | Result |
|---|---|
| Lag pass never title-searches | VERIFIED CLEAN (C5.2) |
| titlesearch probes ONE page only, no pagination leaked | VERIFIED CLEAN — `search_title` is a single fetch, `start=0` hardcoded, no loop; watch fallback and dump phase both call it directly |
| Multiset tier only over unconsumed pairs | VERIFIED within-tier (C3.4); cross-tier reservation is the Wave-A P0 (C3.5) — the non-goal was "don't fan out", not "reserve cards", so this is a spec gap, not a scope cut |
| No LLM fuzzy matching | CLEAN — no LLM imports/calls in the four files |
| No deeper pagination for misses (page 2+) | CLEAN — nothing page-2 anywhere in the titlesearch path |
| No new index slices | CLEAN — `default_index_slices` unchanged from S8-E1 (6 kw × 5 loc) |
| Half-implemented deferred features | Two, both inherited from design-board-v2's "grows to…" promises: (a) `firstSeenDate` "dump/watch first sighting" — the watch records `first_seen`/`startDate_first` in state, the dump's finish ignores them and writes dumpDate for all 1,406 rows (C4's P2); (b) `daysOnMarketBasis` "grows to startDate+history\|linkedin\|slugSuffix" — the linkedin half landed via #42/#43, history/slugSuffix and the watch-feed consumption did not. The watch now PRODUCES the evidence (startDate_first) that the deferred half was waiting for, and nothing consumes it |

## Findings

### [P0-adj] Design risk-table "reqId join outranks + 1:1 assignment" is delivered per-tier only — the docs-side root of the Wave-A cross-tier P0
- File:line evidence: design-s9 §4 risk row 3 ("reqId join outranks … + 1:1 assignment"); corroborate.py:619 (`used_cards` starts empty), 634, 637-640; board_dump.py:1042-1046 (ALL matched signals + ALL postings passed, no reqId-card reservation).
- Why it matters: the design asserts an absolute 1:1 mitigation; the shipped join satisfies it only within each tier, producing the confirmed 50 dup-URL / 54 misattribution P0 (A1/A2/B2 own the mechanism — this filing is the design adjudication).
- Suggested fix (doc): amend design-s9 §4 + C3 to state the cross-tier contract explicitly: "cards consumed by the reqId tier are reserved; reqs served by reqId are removed from the title-tier posting pool" (A2's simulated fix direction). Design-board-v2's D2 sketch ("match=reqId|title") is the stale origin — same amendment.

### [P1-adj] Finish-gate truth table is incomplete in the design — the temporal quantifier and two rows are missing (A4's P1 is the shipped consequence)
- File:line evidence: design-s9 C2 item 7; board_dump.py:689-691 (`done` vs `population_now`), 1073-1074 (`or ts_done` short-circuits the per-req check), 1006-1008 (absent-state policy invented in a code comment, absent from the design). Live proof: meta `population=782, terminal=790, done=true`; CSV row JR2013322 ships `no_match` with no terminal probe line (the sole such row, verified).
- Why it matters: the design's P0 fix ("unprobed ⇒ not_checked") is textually implemented and still fails in the done=true + population-drift case, because "every no_match req" was never pinned to WHEN the population is evaluated, and the absent-state (titlesearch never ran) row was left to the implementer.
- Suggested fix (doc + code direction, owned by A4): amend C2 item 7 to the full table — {ts absent → pre-S9 no_match (disclosed compat); ts done=false + unprobed → not_checked; ts done=false + terminal → no_match; ts done=true + unprobed → **not_checked** (meta-state reconciliation, i.e. drop the `or ts_done` shortcut and check `ts_terminal` per-req, recomputing the population at finish)}.

### [P2] `hit_indexed` is unproducible in production code — `no_card` silently narrowed to "no NEW card"
- File:line evidence: board_dump.py:542 (reads hit_indexed), 669-675 (writes only `hit_new`/`no_card`); corroborate.py:376-377 (known_ids exclusion upstream makes "verbatim card exists but already indexed" indistinguishable from "no card"); sole writer is the research script `ingest/scripts/s9_title_probe.py:110`. Live: 12 ported `hit_indexed` rows — 11 ship `no_match`, 1 matched.
- Why it matters: a no_match req whose card IS in the index but didn't join (blocked signal, join loss) now terminates as `no_card` and ships `no_match` — "not cross-posted" for a req that demonstrably is. The design's three-way terminal enum collapses to two ways without disclosure. This is the design-side root of the wave-digest item "11/12 hit_indexed ship no_match".
- Suggested fix: either (a) make `search_title` return already-indexed verbatim hits under a separate flag so the phase can emit `hit_indexed` (restores the design's enum), or (b) amend the design to drop `hit_indexed` and redefine `no_card` as "no card new to the index", disclosing the conflation. (a) is more honest; it also gives finish a signal to re-examine why an indexed card didn't join.

### [P2] Watch title-search fallback: the 1.5 s politeness pause is unreachable on most paths
- File:line evidence: gha_board_watch.py:415 — `time.sleep(corroborate.TITLE_SEARCH_PAUSE_S)` sits at loop-body level and is bypassed by every `continue`: exc (387-388), **no hits (390-391)**, fetch exception (397-398), not-served (400-401), foreign reqId (411). Raw-indentation verified.
- Why it matters: the design's #1 risk mitigation is "1.5 s politeness" (risk table; C2 item 4). The no-hits path is the most common outcome (probe hit rate 62.5% ⇒ ~37.5%+ no-hits, plus all blocked/transport-error paths) — those searches run back-to-back with zero pause, bounded only by TITLE_SEARCH_MAX=40. The live-validated run ("+4 matches from 13 searches") necessarily included pause-less searches. board_dump's phase is correct (681 sleeps after every probe) — only the watch drifted.
- Suggested fix: move the sleep to the top of the loop body (or before each `continue` that follows an actual search), i.e. pause per SEARCH rather than per assignment. One-line move; pin with the constants test E1 already requested.

### [P2] Changelog item 7's MUST-disclosure never shipped: no discount breakdown, no reshuffle note in any artifact
- File:line evidence: design-s9 §1 ("The v2.2 coverage report MUST disclose: discount breakdown + expected assignment reshuffle on previously matched rows"); board_dump.py:1147-1189 (report.txt content: counts only); repo-wide grep `reshuffle|discount breakdown|coverage report` in .py = 0 hits.
- Why it matters: the design committed (MUST) to disclose the honest-coverage math and the fact that ~190 new cards reshuffle greedy assignments on previously matched rows. The shipped report.txt and CSV carry neither — a consumer cannot distinguish "73-76% honest ceiling" from "77.9% achieved, trust it". The reshuffle is not hypothetical: the Wave-A P0 shows assignments flipping in both directions.
- Suggested fix: add to phase_finish's report (or a `{out}.coverage.json`): matched/no_match/not_checked split, probe funnel (probed/hit_new/hit_indexed/no_card), the sibling/second-posting discount lines from design §1, and a reshuffle note. Also amend the design to name the artifact (the "v2.2 coverage report" is referenced but never defined — v2.2 itself never existed as a shipped artifact name).

### [P2] C1a/C5 anti-drift commitments silently dropped: helper adopted by 1 of 3 callers, the corroborate preview still drifted, the watch matcher still private
- File:line evidence: corroborate.py:672-691 (helper; its own docstring claims to be the fix for the preview drift); board_dump.py:597 (titlesearch ✓), 527-530 (preview: `join_by_title` with NO req_dates/req_locations — the exact drift finding 8 described), 1042-1050 (finish: inline composition, not the helper); gha_board_watch.py:252-309 (`_window_match` private; design C5's "Unify … on corroborate.join_by_title" not done, no comment discloses the deferral).
- Why it matters: the design's changelog items 8 and 11 claim these drifts were killed. The preview's printed numbers ("join preview: N by reqId, +M by title") can disagree with finish because its ranking inputs differ (no dates/locations → no tiebreak). Parity between finish and titlesearch holds today only because both copy-paste the same 10-line input construction (587-596 ≡ 1032-1041) — precisely the duplication class C1a existed to eliminate.
- Suggested fix: EITHER migrate finish + preview onto `join_population` (and fold the req_dates/req_locations construction into it), OR amend the design to record the deliberate non-adoption. Adjudication on C5.4: do NOT unify the watch on join_by_title as written — the window path's policy (jr∈input, foreign-reqId-serves-nobody) is the composed semantics the Wave-A fix wants for the dump; the design should be amended to say the unification direction is reversed (join_by_title should grow the watch's policy), not silently abandoned.

### [P3] Signature/name drifts between design text and shipped API
- File:line evidence: `search_title` gained `company="NVIDIA"` (corroborate.py:344 vs design §2 C1 signature); helper named `join_population` returning 2 sets (672-691) vs design's `no_match_population()` returning matched/no_match/not_checked.
- Why it matters: docs-as-artifact — the design's API signatures are quoted as contracts; three independent auditors have now had to reconcile them by hand.
- Suggested fix: amend design C1/C1a signatures to the shipped shapes (or align the code); note that not_checked is finish-gate-derived, not a helper output.

### [P3] Breaker counts transport `error` statuses toward the 4-consecutive threshold (both files)
- File:line evidence: board_dump.py:639-647; gha_board_watch.py:386-388 — any exception value increments `consecutive_blocked`, design says "consecutive blocked/blocked_empty".
- Why it matters: conservative direction (a network outage trips the breaker too — arguably desirable), but it is a deviation from the stated mitigation and changes retry semantics for transient transport errors (a 4-timeout run aborts the batch and marks the run not-done).
- Suggested fix: amend the design to "4 consecutive non-successful probes" (preferred — keep the code), or narrow the code to blocked/blocked_empty only.

### [P3] `blocked_empty` classification is substring-sniffing on `str(exc)`
- File:line evidence: board_dump.py:640-643 (`"blocked_empty" in str(exc)`, then `"403" in str(exc) or "blocked" in str(exc).lower()`, else `error`).
- Why it matters: the provider raises exactly one typed exception with a stable message prefix today, so it works; but the status code name — a design-level contract — hangs on message text. A future `CorroborationBlocked` raised for a different reason, or a transport error whose text contains "blocked", misfiles the status (retryable either way, so B5 holds, but the code name lies).
- Suggested fix: give `CorroborationBlocked` a `.code` attribute (or subclass) and switch on type, not text.

### [P3] Port-migration step overclaims atomicity; crash window breaks its own idempotence
- File:line evidence: `ingest/scripts/s9_port_probe.py:10-11` ("Atomicity: state lines and cards are written in one script") vs 67-72 (two separate append loops) and 28-32 (re-run skips reqIds already in TS).
- Why it matters: a kill between the two writes leaves terminal state lines whose cards were never appended; the re-run then skips those reqIds forever — a `hit_new` req whose card never reaches li_index and can ship `no_match`. The design's §5 matrix explicitly expected "terminal lines + cards materialized atomically"; the script's one-script framing is not transactional, and the pinning test doesn't exist (E1). Already ran once successfully, so this is future-ports risk only.
- Suggested fix: write cards FIRST and state lines second (state lines without cards are the unrecoverable direction; cards without state lines are re-skippable harmlessly), or single-pass interleave with per-line card-then-state ordering; add the missing test.

### [P3] Watch fallback omits the in-batch known_ids refresh (C1 caller contract) — sibling redundant fetches
- File:line evidence: gha_board_watch.py:382-383 (fresh set built per req from the window cards only), 400 (served_cards is the only guard).
- Why it matters: 8/192 dump hits were sibling collisions — in the watch each one costs an extra search + detail fetch per sibling per run (no data corruption: served_cards prevents double-assign). With the run cap at 40 searches, sibling collisions quietly eat the budget.
- Suggested fix: accumulate accepted card ids into the passed set (mirroring board_dump.py:668), skipping re-search/re-fetch of already-served cards.

### [P3] Cross-doc CSV contract: the v2.3 layer has no design home and the enums are stale in BOTH docs
- File:line evidence: design-board-v2.md D1 (27 cols) + addendum (31 cols, line 219-221) — no v2.1/v2.3 addendum; design-s9 §2 never specs #42/#43; board_dump.py:28-29 declares "CSV_COLUMNS is the single source of truth" while its own comments are stale: #27 `matchMethod` "reqId|title|\"\"" (line 126) vs the `titleMultiset` stamp path (1066-1068); #43 comment "\"\"|reqId|title" (150) vs the `match_method or "title"` pass-through (886) which emits `titleMultiset` for multiset rows; #34 basis comment "startDate | \"\"" vs live `startDate+linkedin` (144 rows) — and the no-startDate+li-date corner would label a linkedin-only basis "startDate+linkedin" (0 live rows, verified).
- Why it matters: the dispatch asked which doc is authoritative. Per the repo's own doctrine, **code (CSV_COLUMNS) is authoritative for the column list** — but a column contract whose semantics live only in code comments that already disagree with the code is not a contract. C4's catalog (6 doc-mismatch columns) is the symptom; the root is that S8 and S9 both extended the CSV without touching any design doc.
- Suggested fix (amendment): add a v2.3 addendum to design-board-v2.md (it owns the CSV contract): (1) columns #42/#43 with the shipped semantics; (2) matchMethod enum → `reqId|title|titleMultiset|""`; (3) #43 enum → either map `titleMultiset`→`title` at derivation (my recommendation: evidence class, not match method — repost evidence from any title-family join is "suggestive") or document the four-valued enum; (4) #34 basis enum → `startDate|startDate+linkedin|""` plus a decision for the linkedin-only corner (suggest `linkedin`); (5) declare CSV_COLUMNS the living contract and delete the duplicated column list from the doc, or commit to amending the doc every bump (the D4r mirror finding shows doc-code divergence already ships publicly).

## Verdict

P0×1 (adjudication of Wave-A's confirmed P0 — design-side root, not re-counted as a
new mechanism) · P1×1 (adjudication of A4's confirmed P1 — design-spec root) ·
P2×4 (hit_indexed dead / watch politeness pause / dropped MUST-disclosure /
dropped C1a-C5 anti-drift commitments) · P3×6.

Conformance-table totals across 47 scored rows: **33 MATCH · 11 DRIFT · 3
SILENTLY-DROPPED** (changelog item 7 disclosure, changelog item 11 watch
unification, C1a adoption-by-finish-and-watch). The S9 core — predicate API,
search_title contract, state machine, breaker/batch/politeness in the DUMP
path, multiset tier mechanics, C4, C5 budget/lag-exclusion — genuinely matches
the v2 design. The drift concentrates where the design made claims about
*other* code (anti-drift unifications, disclosures, enum completeness) rather
than the new code itself: the design is a good spec for what S9 built and a
poor spec for what S9 promised to clean up.

## What I checked and found CLEAN

- Lag pass NEVER title-searches — verified both call sites (budget cell only
  on the main call; `None` → early return), no third call site exists.
- One-page-only title search — no pagination loop in `search_title`; `start=0`
  hardcoded; relevance sort via deliberate `sortBy` omission (contrast:
  `_paginate_query` passes `sortBy=DD`).
- Non-goals respected: no LLM matching, no page-2 sweep, no new index slices.
- `blocked_empty` code name, retryable-never-terminal semantics, and the
  exception-as-value contract all match the design letter (corroborate.py:
  351-371).
- Constants exact: PAUSE_S=1.5, BREAKER=4, batch default 50, TITLE_SEARCH_MAX
  default 40 (env-overridable — the design didn't forbid env knobs).
- Terminal-only resume semantics: non-terminal lines ignored on reload
  (board_dump.py:608-614); breaker abort stamps a retryable line and forces
  done=false.
- `source: "titleSearch"` stamp on appended cards; corroborate sub-step 2
  picks them up (design C2 item 6 flow works end-to-end — live index shows
  456 titleSearch cards, all signal-fetched).
- C3 within-tier isolation: multiset tier sees only reqs and cards the job_key
  tier left unconsumed (corroborate.py:634, 637-640).
- C4 whitespace folding + disclosed dedup side effect, exactly as designed.
- Finish-gate rows that ARE specified (done=false+terminal → no_match;
  done=false+unprobed → not_checked; index-not-done → not_checked) all match;
  blocked_join precedence keeps B5 for walled cards ahead of the gate.
- #42 semantics exact (min of the two dates; li-only when no startDate; live
  144/1,262 basis split consistent); #43 reqId/title split (82/62) consistent
  with CONTEXT; no live `titleMultiset` leak into #43 (0 multiset rows).
- No undisclosed code-vs-design workaround comments beyond the absent-state
  policy at board_dump.py:1006-1008 (filed above as the missing truth-table
  row); all other design citations in code (findings 3/5/6/8/9/13) are
  accurate.
- Live state reconciliation: 790 terminal lines vs meta population 782 — the
  8-line excess is reqs that left the no_match population post-probe (matched
  via new cards), i.e. benign direction of the population drift; the malignant
  direction is exactly one row (JR2013322, A4's).
