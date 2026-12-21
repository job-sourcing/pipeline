# S38 distillations — the exhaustive-completion round

> Session: 2026-10-15. Directive: "DONE = ALL DATA COLLECTED,
> AUDITED, VERIFIED — don't just set up the process and call it
> done." Generalized patterns below; one-off details live in
> worklog/PLAN.

## 1. The "process-set-up ≠ done" audit pattern

A pipeline that runs green can still be at 10% of its accessible
ceiling: politeness caps (page 1-2 of a 100%-density index),
per-query failure with no retry (gj: 1/7 queries = 562 missing
cards), and measured-live engines never wired (6 of them). The
completeness audit that finds this is mechanical: for EVERY fetcher,
ask (a) what does the source CLAIM (count/hits/total — the fuzzy
denominator), (b) what's the measured PM-family density per page,
(c) what did we actually fetch, (d) why the gap (measured buckets:
family_other / usgate / dedup / capped-pages). The artifact is a
per-source coverage table — asserted numbers are theater; measured
density-scaled estimates are the honest version.

**The politeness-cap honesty rule**: "we fetched every row up to a
documented cap" and "we fetched everything" are different claims —
never write "every" when the cap is the binding constraint; report
cap + claimed + density instead.

## 2. Sort-order matters more than depth (the adzuna lesson)

Deep pagination under RELEVANCE sort held 100% PM-family density
through page 50; the same depth under DATE sort collapsed to 1/50
(the fuzzy keyword matches surface). When an API offers both,
measure the density-per-page per sort BEFORE choosing depth —
relevance ranking can act as the family filter, date sort can
un-filter it. Same lesson as the gj `via`-histogram: the ranking
layer is a data-quality instrument.

## 3. Transport-error retry ladders pay for themselves (firecrawl)

The firecrawl google-search tier 500s intermittently (~30-50% of
requests). One attempt per query = 1/7 captured; retry ×3 with
30/45s backoff = 7/7 (measured this round, twice). The distinction
that matters: retry on TRANSPORT errors, never on cardless shells
(a shell page shells again — it's a content state, not a transport
state). ~7 extra credits/week for +500 cards = the cheapest volume
in the stack.

## 4. The startup-directory doctrine (measured, not assumed)

"Is there an aggregator covering X?" is a MEASURABLE question:
scan the covered aggregators' redirect URLs for the source's domain
(Adzuna: 0 startup-board domains in the PM-100 freshest; Jooble:
internal jdp only; GJ: the via-histogram shows LinkedIn/Indeed/
Monster/Zip). No aggregator covers the startup dirs → scrape the
source, and the sources are keyless-SSR-scrapable (YC Work at a
Startup: Inertia `data-page` JSON with html.unescape; Wellfound:
`__NEXT_DATA__` apolloState nested under `['data']` with
`startup.__ref` company resolution).

**The generic extraction recipe for SSR job boards**: (1) find the
embedded JSON island (data-page / __NEXT_DATA__ / flight-RSC), (2)
locate the array by a sentinel field (companyName/jobTitle), (3)
resolve __ref pointers into the same state dict, (4) normalize
dates per source (RFC2822 via email.utils.parsedate_to_datetime,
epoch seconds vs millis by magnitude, ISO slice). Regexes on the
ESCAPED text (the dice flight-JSON bracket-walk) when the JSON
lives inside script strings.

## 5. FP-class discovery: cluster the ACTUAL data first, then
   adjudicate

The grocery filter was one example class; the real FP surface came
from clustering the kept rows (663 companies → sector table →
staffing 17.8% / consulting / hardware / banking...). Three
detector layers with different blast radii: title-level regex
(cheap, testable, guard-heavy), company-level seeds (exact-key
after legal-suffix stripping — substring matching kills Quest
Software), and FLAG-not-drop for attribution classes (staffing
reposts / board-employers: real employer unknown ≠ not a real
opening — flag + merge-exclude the shared key, never silently
drop).

**The over-filter guard discipline**: every new FP regex ships
with its TP-guard pin set in the same commit (the fintech/
insurtech/healthtech software PMs, "Devices & SaaS", software-PLM
context lookaheads). A filter that kills TPs is worse than the FPs
it removes.

## 6. Merge-key hygiene at 10+ engines

New failure modes at volume: (a) dateless sources can't merge
(jooble/gj/yc-WaaS) — add the dateless-donor rule (exact raw title
+ company key) and count it; (b) same rid across fetchers of the
same board (yc:1 == yc:1) — rid-dedup BEFORE the title rules;
(c) anonymized/board employers share one company_key across
unrelated jobs — salt the key, never merge; (d) the re-crawl class
(same source, same title, ≤7 days apart = the same posting
re-crawled on different crawl days); (e) synthetic ids
(companyId:title-core) collide when many rows share a title core —
row-hash the id basis. Each rule got its own envelope counter so
the audit measures merge behavior instead of trusting it.

## 7. Bidirectional-sync files need per-file conflict rules

The mirror's `rsync -a --delete` ui/ back-sync (org→archive)
clobbered the archive's fresh local-sweep output with the org's
stale lane copy. Files written on BOTH sides (roles-pm.json: the
GHA lane writes it Wednesdays, local full runs write it ad hoc)
need a per-file rule (newest-wins by embedded ran_at), not a
directory-level direction. Same session: the 3rd recurrence of the
org-only-workflow wipe → the mirror now rescues any org-only
.github/workflows/*.yml before the forward rsync. The general rule:
**every file that ANY lane can write needs (1) a mirror back-sync
entry, (2) a checkpoint git-add pathspec, (3) a gitignore
whitelist, (4) a residence decision (which side is canonical for
that file), and (5) for two-sided files, a conflict rule.**

## 8. Sub-agent wave design for corpus audits

The wave pattern that worked: wave-1 = mechanical pre-digestion
(build a compact CSV extract YOURSELF — no JD text, just flags —
so agents don't die on the 4MB JSON; sector-classify all
companies; title-pattern audit), wave-2 = adversarial adjudication
on the re-derived corpus (each cluster gets a TP/FP verdict with
evidence rows + a proposed filter + blast radius). Agents that
load the full JSON die (2 empty-response failures before the
extract pattern); agents on a 200KB CSV with explicit column
contracts deliver. The C2 title-pattern agent's output shape
(findings + TESTED regex + hit lists + guard results) is the
template — make the agent verify its own regex against the actual
CSV before proposing it.
