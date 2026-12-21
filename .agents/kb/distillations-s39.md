# SKILL distillations — S39 (the double-the-corpus round)

> Generalized, recurring know-how from S39. Not session history (that's
> worklog.md), not the tracker (PLAN.md).

1. **Case-mismatch set lookups are silent killers** (the usgate P0):
   a set built from UPPERCASE literals + a `.lower()` membership test
   NEVER matches — no exception, no warning, just a gate that
   silently eats ~35% of the corpus for 3 sessions. Generalize: any
   normalization boundary (case, entity-unescape, suffix-strip) needs a
   pin that runs BOTH sides of the boundary through the same pipeline
   on day one. The symptom pattern that exposes it: "engine X always
   flaky on the lane" + "layer Y yields implausibly low" — measure the
   DROP reasons per source before blaming transport.

2. **The reviewer's "headline number is extrapolated" finding (F3)**:
   my bash-console measurement WAS real but lived only in the console —
   the review agent couldn't see it. Generalize: every load-bearing
   number gets captured into a repo artifact (even 12 lines of txt)
   BEFORE it enters a design doc, or it didn't happen.

3. **Adversarial review ROI is highest on the MERGE/DATA-flow claims**:
   the F1 seed-envelope finding (rid claim false, no artifact satisfies
   the field contract, dateless-donor ordering) was only findable by an
   agent that RAN the merge simulation. Reviews that only read the
   design miss exactly the claims that sound most reasonable.

4. **Compile-contract pins for regexes** (F8): whitespace-sensitive
   patterns pasted into re.VERBOSE blocks compile to a 3× undercount
   with zero errors. Every hand-copied regex needs an explicit compile
   contract comment + a pin on its measured fire-count. Same class:
   docstrings with `\b` escapes (SyntaxWarning → make them raw).

5. **The union-of-bounded-snapshots doctrine (F2)**: any "merge prior
   results in" design MUST state the staleness bound and the accumulator
   semantics, or the corpus stops being a freshness-bounded snapshot and
   becomes an unbounded archive (defeating every distribution pin).
   The seed-eligible test (parseable date ≥ now-60d) is the minimal
   honest bound.

6. **Field-mapping beats format-invention for cross-artifact dataflow
   (F1 amendment (a))**: the prior envelope's rows (camelCase, postedOn,
   4k-truncated desc) re-entered via an explicit per-field map + layer
   reconstruction from source + a rid-prefix whitelist. Reuse existing
   artifacts with documented mappings; don't invent a new format that
   nothing writes.

7. **Triage waves on PRE-DIGESTED extracts** (S38 lesson, refined):
   the second T2 dispatch died empty on the raw CSV; splitting into two
   lighter agents with pre-sliced cluster CSVs (payer/industrial/board/
   midtail) both returned rich results. The slice files cost ~5 min and
   double the wave success rate.

8. **Per-domain token orderings are data, not style**: banks rescue
   tech-tokens FIRST (the Western Alliance "Product Technology, Small
   Business Banking" case); payers fire business-tokens FIRST (Humana
   "Senior Technical PM – Insurance Products"). Both orderings are
   MEASURED; folding them into one "sensible" order would flip one of
   the load-bearing cases. When two domains disagree, encode both and
   pin the disagreement.

9. **The display-glitch class has a new member**: `del by_key[merge_into]`
   renders as `del by_keyerge_into]` in tool output — the traceback
   echo showed the SAME mangling, which initially looked like corrupted
   source. Always `ast.parse` / grep the actual file before believing a
   "syntax bug" seen only through a log echo.

10. **Live E2E runs find what unit tests can't**: the stale-by_rid
    KeyError and the builtin pairing bug both shipped through 2,120
    green tests — the merge-block state machine and the card-pairing
    direction only break on real multi-source volume. The first full
    sweep after any merge-rule change IS the test.
