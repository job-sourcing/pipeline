# H1 — Join-composition P0 fix verification (independent reimplementation, REGENERATED CSV v2.4)

Assignment: S9-H1r (re-dispatch; the prior attempt was lost to a timeout —
`audit/s9-audit/H1-join-verify.md` did NOT exist, so the full scope was
executed). READ-ONLY. Scope: (1) independent reimplementation of the fixed
join vs the shipped CSV, (2) own recount of the three P0 symptoms, (3)
honesty of the 77.9%→74.7% coverage drop row-by-row, (4) adversarial hunt
for NEW flaws (guard/rank/compose edges).

Method: reimplemented the ENTIRE join from scratch in /tmp/h1r/reimpl.py
(own tokenizer, own `job_key`/`clean_html`, own greedy tiers — zero imports
of `jobsearch`), spec transcribed line-by-line from the shipped
`corroborate.py` (compose_join, join_by_req_id, join_by_title with verbatim
+ foreign-jr guards, multiset tier, _claimant_rank), `board_dump.py`
phase_finish (postings/req_dates/req_locations load, finish elif-chain,
per-req ts gate), `linkedin_guest.job_key`, `base.clean_html`. Raw inputs
only: list.jsonl (1,406), signals.jsonl (1,502, all `matched`), last-good
details view, li_index meta, title_search state. Pre-fix baseline =
`git show 4d33981^` (CSV 1,406×43, matched 1,095 / reqId 695 / title 400;
same list.jsonl board). Synthetic adversarial probes ran the SHIPPED
module under `ingest/`.

## Findings

### [P2] NEW (latent): blocked-tier twin records bypass both the cross-tier reservation and the foreign-jr guard — the duplicate-URL invariant can resurface as matched+blocked rows sharing one card
- Evidence (code): `corroborate.py:848-854` — `free_blocked` excludes only
  reqId-tier **consumed** cards; `blocked_join = join_by_title(free_blocked,
  unserved, …)` then runs an **independent greedy over the same `unserved`
  postings**, so a card that title-joined req A can simultaneously
  blocked-join req B. `corroborate.py:268-283` — `_blocked_record`
  hardcodes `"job_req_id": ""`, so the foreign-jr guard (`corroborate.py:
  743-745`) can NEVER fire on blocked records: a card whose matched record
  proves it belongs to req R still surfaces on any same-title req as
  `blocked`. Reachability is the designed recovery path, not a freak state:
  `board_dump.py:609-611` — `done_ids` excludes `blocked` records, so a
  card blocked in run 1 and successfully re-fetched in run 2 has TWO
  records in the append-only signals.jsonl (blocked twin + matched twin).
- Evidence (probes against the SHIPPED `compose_join`, /tmp/h1r/probes*.py):
  - P1c: cards X (dual records) and Z (blocked-only, better proximity for
    req A), reqs A/B same title → title tier X→A, blocked tier Z→A and
    X→B. With finish's real elif order (reqId > title > blocked,
    `board_dump.py:1380-1394`) the CSV ships **A matched with X's URL and
    B blocked with the SAME URL** — INV-1 (one card, one row) violated.
  - P1: X's matched twin has jr=R (R served by a better claimant) →
    matched twin serves nobody, but X's blocked twin (jr="") joins req M →
    M ships `blocked` + a URL that jr-evidence attributes to R.
  - Latent on current data: my recount = 1,502 signals, 1,502 unique card
    ids, 0 `blocked` — no dual records exist today.
- Why it matters: this is the same 1:1-contract class the P0 fix just
  removed, resurfacing through the blocked tier on any run that recovers
  from a 429 wall mid-corroborate (blocked-then-recovered cards are the
  normal shape; H2 separately confirmed the wall classes are live).
- Suggested fix (concrete): in `compose_join`, drop from `free_blocked`
  every card that has ANY matched record —
  `matched_ids = {_card_id(s) for s in matched}; free_blocked = [s for s
  in blocked if _card_id(s) not in consumed and _card_id(s) not in
  matched_ids]`. The matched twin carries strictly more information (real
  jr, applicants) and already title-joins; a card with a matched record
  never legitimately makes a req read `blocked`. Optionally also pass
  `title_join`'s used_cards/served reqs into the blocked call for defense
  in depth. Pin with a RED test: dual-record card + blocked-only rival →
  assert no URL on 2 rows and no blocked row carrying a jr-attributed
  card.

### [P3] `_claimant_rank` compares `fetched_at` at DAY granularity ("freshest fetch" is really "freshest fetch DAY")
- Evidence: `corroborate.py:631-635` — `_ord` slices `str(d)[:10]` before
  `fromisoformat`, so two claimants fetched the same day at different
  times tie on the fetch dimension and fall through to posted-date, then
  insertion order. Deterministic (probe P3: full tie → file order, stable),
  so not a correctness bug — but the docstring's "freshest fetch" promise
  is coarser than it reads. Cosmetic; note or fix by parsing the full ISO
  timestamp (fallback to date on parse failure).
- Also verified the adjacent edges are correct: missing/blank `fetched_at`
  ranks LAST (ord 0), `closed` claimants rank behind open ones, malformed
  dates rank last in both `_claimant_rank` and `_proximity`.

### [P3] Multiset tier zero-yield re-adjudicated on POST-FIX data: legitimately empty (22 reachable candidate pairs, all lose to job_key-tier card consumption)
- Evidence: funnel over the real inputs (/tmp/h1r/probes3.py): 653
  multiset-equal (req, card) pairs among unserved-reqs × free-cards → 628
  already job_key-tier candidate pairs, 3 foreign-jr, **22 pass every
  multiset guard** — and every one of the 22 loses because its CARD was
  consumed by the job_key tier for a dash/punctuation twin (e.g. ten
  'Senior Mixed Signal Design Engineer' reqs vs card 4395483256 'Senior
  Mixed-Signal Design Engineer', whose lossy job_key "senior mixed" joins
  it to JR2013975 first). The tier's addressable corner (req unmatched AND
  card unconsumed AND multiset-equal AND seniority-equal AND jr-clean) is
  empty — 0 `titleMultiset` rows is correct, confirming A4's pre-fix
  adjudication on post-fix composition. Recommend correcting the design
  doc's ~0.3% expectation (A4 already recommended; still open).

## Verdict
P0 ×0, P1 ×0, P2 ×1, P3 ×2. The P0 join-composition fix is REAL and
EXACT: my from-scratch reimplementation reproduces the shipped CSV v2.4
with **0 discrepancies** on all 1,406 rows (status, matchMethod,
linkedinUrl, linkedinPostedDate, numApplicants), all three P0 symptoms
recount to 0/0/0, and every one of the 62 coverage losses and 17 gains is
individually correct. One NEW latent P2 (blocked-tier twin records can
re-violate the 1:1 URL contract / bypass the foreign-jr guard) + two P3s.

## What I checked and found CLEAN
- **Reimplementation diff (scope 1)**: own tokenizer/keys/ranks/tiers from
  raw inputs → matched set 1,050, reqId 722 / title 328 / titleMultiset 0,
  no_match 356, not_checked 0 — **bit-identical** to the CSV on every
  row, including per-row linkedinUrl, linkedinPostedDate and
  numApplicants. The fixed join is deterministic and exactly reproducible.
- **P0 symptom recount (scope 2, MY OWN)**: (a) duplicate linkedinUrls:
  1,050 matched URLs, 1,050 unique, **0 dups** (was 50 URLs on 2 rows
  each); (b) foreign-jr title rows: **0** of 328 (URL→signal→job_req_id
  trace; was 54 provably misattributed rows); (c) verbatim failures on
  title rows: **0** of 328 (own F1+seniority predicate; was 115/400).
  Recount agrees on both the CSV and my independent join output.
- **Coverage-drop honesty (scope 3)**: pre-fix (4d33981^, 1,095 matched =
  77.88%→"77.9%") vs current (1,050 = 74.68%→"74.7%"; report.txt's
  matched=1050/no_match=356 line matches). Board identical (1,406 reqIds,
  same titles). Transitions: 62 matched→no_match (all title), 17
  no_match→matched (all title), 27 title→reqId, nothing else. **All 62
  losses correct**: 36 carried a foreign-jr card (34 of them also
  cross-tier dups of the card's true reqId row; the card now serves its
  TRUE req or nobody), 26 were pure non-verbatim specialization
  confusions (spot-checked: 'Datacenter Compute Server'↔'CSP Engagements'
  F1=0.62, 'Embedded Platform'↔'GPU Local AI Platforms' F1=0.50, …);
  no loss is unexplained. **All 17 gains correct**: verbatim + jr-clean
  (0 failures), 15 held cards the OLD join wasted on other rows (freed by
  the reservation), 2 were unassigned in the old CSV. The 98 kept-match
  card swaps are all verbatim+jr-clean, 63 of them moved AWAY from a
  provably-wrong old card. The 27 new reqId rows ride cards that are NEW
  in the index (in_old_signals=False — data refresh, not join drift); no
  old reqId row lost reqId status.
- **Guard edges (scope 4)**: all-stopword titles ('New Team II') cannot
  join the job_key tier (verbatim False on empty token set) but correctly
  join via the multiset tier (stopwords kept there — probes P2); identical
  single-token titles join; 'R&D Engineer'↔'AI&ML Engineer' correctly
  rejected; empty titles rejected everywhere (join_key "||nvidia"
  non-empty but verbatim/multiset guards both drop it). Live confusable
  scan: 104 token-set collision groups on the board are ALL
  word-order/punctuation variants (15 "genuinely different" by raw string
  are reorder pairs like 'Senior Security Software Engineer' ↔ 'Senior
  Software Engineer, Security') — inherent ambiguity resolved by the
  location/proximity ranking, no 1-char-token collapse pairs exist on this
  board.
- **Rank edges**: closed>open, missing dates last, same-day fetched_at →
  posted-date → insertion order (deterministic, probe-verified); the B2r
  best-claimant fix is LIVE and effective — 23 of 64 multi-claimant reqIds
  now pick a claimant other than file order (fresher 09-13 fetches beat
  09-10 ones), and no stale-winner inversions remain among the 64.
- **Compose edges**: loser reqId claimants (jr=rid, rank-lost) serve
  NOBODY in title tiers (foreign-jr guard) — probe P4; off-board-jr cards
  serve nobody (INV-2 policy, probe); reqId-consumed cards are excluded
  from BOTH title and blocked pools; used_cards is shared between the
  job_key and multiset tiers inside one join_by_title call; blocked cards
  never reserve (join_by_req_id skips status=blocked — moot today, 0
  blocked signals).
- **Finish composition + gate**: elif order reqId > title > blocked >
  gate reproduced; my OWN ts_terminal recount: all 356 no_match reqIds
  have terminal title_search lines (hit_new|hit_indexed|no_card) → 0
  unprobed no_match, not_checked=0; 490 matched rows also carry terminal
  lines (probed while no_match, matched after the discovered cards were
  fetched — the designed loop, benign); ts state 852 terminal matches the
  digest.
- **join_population parity**: both call sites (corroborate preview
  `board_dump.py:657-660`, titlesearch population `board_dump.py:732-736`)
  go through compose_join WITH req_dates+req_locations; the titlesearch
  call's pre-filtered matched-only signal list is idempotent under
  compose_join's own status filters (blocked_join is the only divergent
  output and join_population ignores it).
- Signals/li_index hygiene: 1,502 signals = 1,502 unique card ids, all
  with title/company/location/fetched_at; every title-row URL traces to
  exactly one signal record (0 untraced).

Reproduction: /tmp/h1r/{reimpl.py,transition.py,probes.py,probes2.py,
probes3.py,old_csv.csv,old_signals.jsonl,myjoin.json}.
