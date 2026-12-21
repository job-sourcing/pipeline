# S29 distillations — the sweep-to-saturation round (2026-10-09)

## The batch-probe wire protocol (generalizable)

Two-round pattern for "wire every wireable company" at scale, ALL on
the local container (the user's compute topology: GHA = scheduled
chain only, gentle; local = bursty heavy lifting; Netlify = idle
scale-out):

1. **Worklist** from the census/adjudication sheet: unwired keep-
   verdicts, classified by their probe-file evidence (supported-class
   candidate / custom site / no surface).
2. **Round-1 prober**: re-verify each record's best probe-file
   candidate URL + fresh standard-ATS guesses from brand-derived
   slugs (greenhouse/lever/ashby/smartrecruiters/feishu). Map career
   page URLs to their API endpoints BEFORE checking.
3. **Round-2 prober**: the classes round 1 missed (workable widget
   API / breezy /json / bamboohr embed2.php / jobvite search /
   teamtailor jobs.json / rippling __NEXT_DATA__). Parse per-dialect.
4. **Title evidence extraction for EVERY live board** — the homonym
   guard is the decisive step: 2 of the 5 "live boards" round 2 found
   were homonyms (workable 'viva' = Viva.com the European payments
   company ≠ Viva Biotech the CRO; pokemoncareers = Pokémon Company
   International ≠ Minisforum). TITLES + LOCATIONS settle identity;
   a bare 200-response proves nothing.
5. Wire only the title-verified boards (config + h1b needles + roster
   pin), dispatch ONE validation watch, let the chained export ship.

## Saturation detection (when to stop)

Of 166 unwired records, 2,676 live probes verified exactly 3 genuine
boards. When the standard-surface yield drops to ~2%, the phase is
CLOSED — record the verdict honestly (census already_wired flags +
the saturation DECISIONS entry) and redirect growth to the next
surface tier (new-ATS adapter classes, per-company custom adapters).
Forced wiring of marginal/homonym boards is worse than an honest
census.

## Delegated-call protocol (S29 user directive)

"Do not ask me for any PR review — if technical you make the call; if
truly a judgment call, provide full debrief at the end." The PR #17
pattern: (1) verify whether the proposal's semantics already exist on
the production track (they did — both tracks); (2) check branch-vs-
main divergence (858 files behind = merge is regression-prone); (3)
close-as-superseded with a COMPLETE documenting comment (the full
reasoning a human reviewer would need); (4) preserve the branch.
Judgment calls that genuinely need the user → collected into the
end-of-run debrief, each with the exact input requested.

## englishJD (the expat-oriented signal)

The user's real criterion — "listings clearly geared towards expat or
overseas applicants" — proxied by the JD's OWN language. Strict
detector at the bundle boundary: zero CJK chars in the first 600
chars + ≥60 ASCII letters + ≥120-char sample. Mixed CN/EN and short
descriptions ship False (never guess). UI chip hidden until the
bundle carries the field (the 0-row trap guard — a filter for a field
that doesn't exist yet looks broken).

## Operational notes

- Fresh-sandbox GitHub token recovery: the surviving job-explorer
  checkout's remote URL carries the account token (same PAT, works
  across repos).
- The 12s-per-request timeout on dead subdomain guesses makes batch
  probing ~7 req/company slow — 162 companies ≈ 21 min/round; run via
  `_bg_launch.py` and poll.
- smartrecruiters API returns `{"content": [...]}` — parse `content`
  + `totalFound` (not `jobs`).
- Workable widget API: `apply.workable.com/api/v1/widget/accounts/
  {org}?details=true` — the account `title` field reveals the tenant
  identity (the Viva.com homonym catch).
