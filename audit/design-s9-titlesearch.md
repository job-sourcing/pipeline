# S9 Design — Targeted Title-Search Corroboration (the engagement gap closer)

> Status: v2 AMENDED (2026-09-15) — incorporates design-review round 1
> (16 findings: P0 finish-gate, P1 resume/status/watch-double-search,
> P1 C3 re-spec, P2×7, P3×4). Verdict was approve-with-changes.
> Evidence base: `ingest/scripts/s9_gt_calibration.py`,
> `s9_verbatim_wins.py`, `s9_title_probe.py` (+325/770 reqs probed,
> 62.5% hit rate, 192 distinct new cards), `audit/findings-engagement-
> coverage.md` (S8-B). v1→v2 change log at the bottom.

## 1. Problem

CSV v2.1: 625/1,395 rows engagement-matched (44.8%). The S8-B research
framed the remaining ~30-40% as "no public engagement surface" — that
verdict was wrong in an important way. New evidence (2026-09-15):

- **GT calibration**: 318 reqId-joined (req↔card) pairs are VERBATIM —
  token-F1 = 1.0 for 99%, seniority-set equality 100%, location overlap
  91% (so ~9% of true pairs lack location overlap — a known recall
  ceiling on any location-constrained query, disclosed not hidden),
  job_key equality 99.7% (1 whitespace edge). Cross-posted LinkedIn
  titles are copies of the Workday title.
- **Index exhaustion**: of 404 unmatched cards, 316 are title-dups and
  67 are second-postings of already-matched reqs. Matcher misses exist
  but are rare (5/325 probe reqs had a verbatim card in-index all
  along — broad dash-stripped keys losing the 1:1; the C3 tier and
  greedy pool growth close most of these).
- **Discovery gap**: targeted exact-title guest search (1 page per req)
  finds a NEW verbatim card for **62.5% of probed no_match reqs**
  (203/325). The partitioned index's 6 keyword suffixes never surface
  non-engineering and niche titles — the real cause of the gap.

**Honest coverage estimate (discounted, per reviewer math):** 192
distinct new cards per 203 hit reqs; 18/208 (8.7%) are second-postings
keyed to already-matched reqs (no new row); 8 sibling collisions; 1
non-joining key; plus the unprobed residue's lower hit rate.
**Projected: ~73-76% coverage** (from 44.8%). The true no-card residue
(~25%) is dominated by roles NVIDIA never cross-posts (silicon/
hardware/internal titles). The v2.2 coverage report MUST disclose:
discount breakdown + expected assignment reshuffle on previously
matched rows (adding ~190 cards to the greedy pool can flip
linkedinUrl/numApplicants on some of the 377 title-joined rows).

## 2. Change set

### C1 — `corroborate.py`: canonical predicate API + `search_title()`

ONE canonical tokenizer/predicate module-level API (forbidding the
script-local copies that already drifted 3-4 ways):

```python
TOKEN_STOPWORDS = frozenset({...})          # ONE canonical set
SENIORITY_TOKENS = frozenset({...})

def title_tokens(title: str) -> list[str]   # canonical tokenizer
def token_multiset_key(title: str, company: str) -> tuple  # sorted token MULTISET
def verbatim_match(req_title: str, card_title: str) -> bool
    # token-set F1 >= 0.95 AND seniority-set equality
def li_location(primary_location: str) -> str
    # "US, CA, Santa Clara" -> "Santa Clara, California"; unparsable -> "United States"
```

```python
def search_title(self, req_title: str, location: str,
                 known_ids: set[str]) -> tuple[list[dict], Optional[Exception]]
```
- ONE guest page (start=0, relevance sort), `keywords=<exact req title>`.
- Returns NVIDIA-company cards passing `verbatim_match`, excluding ids
  in `known_ids`. **The caller refreshes `known_ids` with every accepted
  card WITHIN the batch** (8/192 new cards are verbatim hits for
  multiple sibling reqs — stale known_ids double-appends).
- Exceptions are RETURNED AS VALUES, never propagated (same shape as
  `_paginate_query`; v1 prose was wrong, signature was right).
- **`page_cards == 0` ⇒ the exception-path record `blocked_empty`,
  retryable — NEVER terminal no_card** (HTTP-200-empty is
  indistinguishable from a soft wall; the LinkedIn analog of the CXS
  empty-page quirk).
- Module constants (test-pinnable): `TITLE_SEARCH_PAUSE_S = 1.5`,
  `TITLE_SEARCH_BREAKER = 4` (consecutive blocked/blocked_empty).

### C2 — `board_dump.py`: `--phase titlesearch`

Runs AFTER corroborate (needs signals + index + details):

1. Load list.jsonl, details.jsonl, signals.jsonl, li_index.jsonl —
   the no_match population via the SHARED join helper (C1a below), the
   same functions finish uses (`req_dates`/`req_locations` included —
   v1 omitted details.jsonl and would have drifted from finish).
2. State: `{out}.title_search.jsonl` — one JSONL line per probed reqId
   (probe schema). **`probed` = terminal statuses ONLY
   (`hit_new|hit_indexed|no_card|blocked_empty`) is NOT terminal —
   `blocked|error` lines are retried on the next invocation** (v1
   inherited the probe script's permanently-marked-broken bug).
3. For each unprobed terminal-status req: `search_title()` → append
   hit cards to li_index.jsonl, each card gets `source: "titleSearch"`.
4. Batch knob `--title-search-batch` (default 50); circuit breaker on
   4 consecutive blocked/blocked_empty; politeness 1.5 s.
5. **Completion meta `{out}.title_search.meta.json` (`{done: bool,
   probed: N, terminal: N}`)** — updated every invocation; `done: true`
   only when every no_match req has a terminal status.
6. Next `--phase corroborate` fetches signals for new cards (sub-step 2
   already covers cards-without-signals — pinned by a regression test,
   not assumed).
7. `--phase finish` consumes the completion meta:
   **no_match requires titlesearch done; otherwise unprobed reqs ship
   as `not_checked`** (B5 — the S7-A2-D class of bug the P0 review
   caught: an interrupted titlesearch must not mislabel 300+ reqs as
   never-cross-posted).

### C1a — `corroborate.py`: `no_match_population()` join helper
One function computing the current join (reqId + title tiers, with
req_dates/req_locations) returning matched/no_match/not_checked sets —
used by board_dump (titlesearch + finish) AND the watch. Kills the
join-implementation drift (3 copies today: finish, corroborate preview,
watch inline).

### C3 — `join_by_title`: order-variant tier (re-specified)
Second greedy pass keyed on **`token_multiset_key` — the sorted token
MULTISET (no stopword removal) + company** with seniority-set equality
guard. NOT the stop-set variant (which conflates 28 live titles in 14
collision groups). The multiset key joins 213/213 probe hit pairs and
conflates nothing. Re-justified: this is the join-side half of the
`search_title` acceptance predicate — without it the provider finds
cards (F1≥0.95 is looser than job_key equality; measured: 1/213 hit
pairs — "…Engineer - Tegra" ↔ "…Engineer, Tegra" — fails job_key today)
that the join then refuses to assign. Predicate coherence, not "3 rows."

### C4 — `job_key` whitespace collapse
`re.sub(r"\s+", " ", ...)` in `sources/linkedin_guest.py` — fixes the 1
GT double-space miss. SIDE EFFECT (disclosed): job_key is also the
`fetch()` dedup key, so ingestion dedup now collapses whitespace
variants (benign, directionally correct). Existing equality pins in
test_sources.py survive.

### C5 — watch (`gha_board_watch.py`): title-search fallback, corrected
- **The watch feed has NO corroborationStatus field** (verified:
  newposts.jsonl, 145 rows, 9 with signals) — v1's "not_checked stays
  honest" described a nonexistent mechanism. No state changes made;
  signal-less rows are already retried by the lag pass.
- **`corroborate_new` runs TWICE per watch run (main + cross-post lag
  pass)** — a stateless fallback would double-search misses daily.
  Resolution: title-search fallback runs ONLY in the MAIN invocation;
  the lag pass never title-searches. `TITLE_SEARCH_MAX` (default 40)
  is a run-level cap enforced by a shared counter passed through.
- **Unify the watch's inline matcher on `corroborate.join_by_title`**
  (today it's a third private implementation, test-pinned separately);
  scripts reduce to state orchestration per the repo split.

## 3. Non-goals / explicitly rejected

- **LLM fuzzy matching for sub-0.95 pairs** — rejected on direction
  (GT pairs verbatim; 1:1 greedy join punishes ambiguity; programmatic
  discovery provably sufficient at 62.5%), with the honest caveat that
  the untested residue (9% location-non-overlap pairs, page-2 cards)
  has no evidence either way. LLM stays out of this path.
- **Deeper pagination for misses** (page 2+) — deferred: 1 page covers
  62.5%; page-2 sweep on ~280 misses ≈ +280 requests for maybe +5-8%
  (near-miss cards on page 1 were genuinely different roles — seniority
  variants, different families). Revisit only if the residue surprises.
- **More index slices** — superseded by targeted search (strictly
  better precision per request).

## 4. Risks & mitigations (amended)

| Risk | Mitigation |
|---|---|
| Rate-limiting / IP wall (770 requests) | 1.5 s politeness (named constant), breaker on 4 consecutive blocked/blocked_empty, resumable state with terminal-only semantics. 325 requests so far: 0 walls. |
| Silent soft wall (HTTP-200-empty) | page_cards==0 ⇒ blocked_empty (retryable), never terminal no_card. |
| Sibling-requisition misattribution (identical titles, different cities) | seniority-set equality + reqId-in-description override (extracted at signal fetch; reqId join outranks) + location tiebreak in the greedy join + 1:1 assignment. Residual exposure identical to the existing title join (documented S7-V1) — disclosed, accepted. |
| Duplicate card appends | id-dedup on append + known_ids refreshed per accepted card within the batch. |
| Interrupted titlesearch mislabeling | finish gate on title_search.meta done; unprobed ⇒ not_checked. |
| Watch double-search drift | run-level TITLE_SEARCH_MAX shared counter; lag pass excluded. |
| v2.2 assignment reshuffle on old matched rows | greedy pool grows ~190 cards; coverage report discloses flipped assignments as a quality-improvement note. |

## 5. Test plan (amended — the full phase-doctrine matrix)

Unit: li_location table; verbatim_match positives (punctuation/order/
whitespace variants) + negatives (seniority mismatch, 0.9-F1 near-miss);
token_multiset_key non-conflation against the 28-title collision corpus;
job_key whitespace regression (incl. ingestion dedup pin).
Phase-level (the repo's non-negotiables for any stateful phase):
titlesearch resume (terminal-only retry of blocked/error); mid-batch
crash recovery; duplicate-append prevention (in-batch known_ids
refresh); circuit-breaker stop; **finish gate: partial titlesearch ⇒
not_checked (the P0)**; corroborate picks up source:"titleSearch" cards
(pins the "no changes needed" claim); no_match_population parity
between finish and titlesearch; watch: title-search fallback bound +
lag pass never title-searches; port-migration test (terminal lines +
cards materialized atomically).
Suite: existing 1,013 tests stay green (join tiers additive).

## v1 → v2 change log

1. P0: title_search.meta.json completion flag + finish gate (unprobed ⇒
   not_checked). 2. P1: probed = terminal statuses only. 3. P1: watch
   C5 corrected (no corroborationStatus field exists; main-only
   fallback; run-level cap). 4. P1: C3 re-specified as no-stopword
   token MULTISET key + predicate-coherence justification. 5. P2:
   page_cards==0 ⇒ blocked_empty. 6. P2: in-batch known_ids refresh.
   7. P2: honest 73-76% projection + reshuffle disclosure. 8. P2:
   shared no_match_population helper (+details.jsonl load). 9. P2:
   port migration as discrete tested step. 10. P2: canonical tokenizer
   API (no script-local copies). 11. P2: watch inline matcher unified
   on join_by_title. 12. P3: C1 prose fixed (exceptions as values).
   13. P3: C4 dedup side effect disclosed. 14. P3: named constants.
   15. P3: claims softened (9% location ceiling disclosed). 16. P1:
   full test matrix added.
