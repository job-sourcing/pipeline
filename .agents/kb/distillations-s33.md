# distillations-s33.md — S33 know-how

## 1. The productization lens (user directive, generalizable)

> "Everything we do is for the pipeline / tooling; these companies are
> stress tests. google-jobs-through-firecrawl being an example — the
> goal is not that one Renogy but a whole process we prove and
> solidify for future companies that fit this path."

The pattern that worked: **discover the path on ONE company, then
immediately generalize into (a) a generic adapter class + per-company
contract dicts, (b) a documented decision tree for WHO fits the path,
(c) a probe recipe script future sessions can run as-is, (d) a budget
discipline section, (e) hermetic tests pinning the contract grammar.**
The one-company work is never "done" until the REUSABLE form exists.
→ now codified: `.agents/kb/domain-google-jobs-firecrawl.md`.

## 2. Rate-limit walls are often INTERMITTENT, not persistent

The 10-12 LI failures looked like IP walls; the logs showed boards
SUCCEEDING seconds between 429-failures — per-request throttling, not
a per-IP block. Design response, in order of preference:
1. **Escalate the in-fetch ladder** (45/60/90s) — heals most cases.
2. **A deferred whole-board retry pass at END of run** (one cooldown,
   re-run only failed boards) — heals the rest AND covers non-429
   transients (firecrawl 500s).
3. Never mask: the retry keeps failures loud if the second attempt
   also fails. Fail-loudly is the invariant; retry is an
   optimization OF the loudness, not a replacement.

## 3. Third-party markdown is a MOVING locale-varying target

Firecrawl v1 vs v2 render the SAME Google page differently (v1 had a
compact card double-print, v2 doesn't always) AND egress locale flips
per request (EN + FR in one probe run). Pinning a parser on one
snapshot = guaranteed breakage. Robust recipe:
- force locale params (`hl=en&gl=us`) at the URL layer;
- anchor the parser ONLY on locale-independent structure;
- treat localizable fields (age, timeType) as best-effort, never
  structural — missing → honest blank, never a parse failure.

## 4. Same-entity multi-source boards share a namespace owner

When a company has both a licompany board and a gjobs board, a naive
"unique variant owner" guard false-collides (two watches claim
"renogy"). Fix: contract-board watches claim as `contract:{key}` —
two SOURCES of one entity self-agree; a different company claiming
the string still fails loudly. Key invariant: **the contract key must
be identical across kinds for the same company**.

## 5. GHA scheduler brownouts delay crons by HOURS

All 5 lanes on 2026-10-12 ran ~9.5h late (GitHub-side queue). This is
NORMAL and self-heals; do not "fix" cron times for it. The watchdog's
staleness checks must tolerate it (the 30h window does). Check
`created_at` vs the cron expression before diagnosing "missed runs".

## 6. Test wall-clock must not depend on backoff sleeps

A 429-backoff ladder made an existing hermetic test REALLY sleep 45s
(per the ladder: 195s). Any test touching retry/backoff code must
monkeypatch `time.sleep` — and when adding sleeps to production code,
grep existing tests for unpatched paths through that code.
