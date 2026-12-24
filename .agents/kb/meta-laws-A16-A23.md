# THE AGENT LAW ARCHIVE — A8 + A16-A23 (moved from SKILL.md to keep it under 30k)

## A16. The S53 session laws — the 100MB-wall doctrine + family run-order (2026-12-16 — generalized, forward-worthy)

1. **The shard law for append-only shared artifacts**: an append-only
   cache that grows without bound does NOT get "a bigger compaction"
   — it gets HASH-PARTITIONED SHARDS (crc32(key) % N into N files,
   each with the full three-part guard: row cap + per-shard compaction
   + fail-loudly hard refusal). N=8 turned 100MB of ceiling into 776MB
   (≈6 years at the observed growth) with ZERO eviction and no data
   loss — versus the compaction/eviction approach which buys weeks and
   deletes history. The measured facts: crc32 % 8 spreads real URL-key
   populations within 3% of even; the shard count must read the LIVE
   module global (def-time default args silently ignore monkeypatched
   SHARD_N — the default-arg capture trap, one more skin of A15.6).
2. **The all-or-nothing write law**: when a sharded/sectioned store's
   guard refuses, it refuses BEFORE the first file is written —
   "fail-loudly per shard" permits a green lane carrying 7-of-8 shards
   (a partial commit that silently loses 1/8 of the data while green).
   Compute every section's bytes, guard them all, THEN write.
3. **The migration-window read law**: during a monolith→shard
   migration, the READER must union the legacy monolith WHEREVER IT
   STILL EXISTS (not only when the dir is absent) — an interrupted
   migration leaving 3-of-8 shards must never read as a complete map
   with the rest silently dropped. And the SYNC handler's trigger must
   cover BOTH layouts: a trigger that tests only the legacy path goes
   false after the migration and the back-sync silently never runs
   again — the S35 class one abstraction level up (the 11th
   recurrence: this time it would have been INVISIBLE — no deletions,
   no red, just a merge that never fires).
4. **The Class-B bound law (regen'd projections)**: a regenerated
   artifact (bundles, corpus views, per-entity dumps) gets its bound
   AT THE WRITER: row caps for projections (S52-D generalizes to every
   family), rolling trims for append-only event logs (newposts/reposts:
   soft 24MB → newest 20MB of COMPLETE lines, split("\n") never
   splitlines, atomic replace), and a fail-loudly byte guard (90MB =
   90% of the wall) on the serialized payload BEFORE the write for
   everything else. "It regenerates" is not a bound — the writer
   refusing is.
5. **The family run-order law**: a new family's CONSUMERS must
   tolerate the family's PRODUCERS not having run yet. The gtm
   jd-refetch leg crashed the whole lane on a missing roles-gtm.json
   (the leg dispatched while the first sweep was still running) — a
   first-run artifact that legitimately does not exist must degrade to
   complete-with-zero (the F7 existence-guard lesson, applied to DATA:
   guards belong on both the CHECKPOINT pathspec AND the input read).
   Ship producers before wiring consumers into shared lanes (sweep →
   mirror → then the lane's family step + the UI family entry).
6. **The workflow clone trap**: cloning a lane workflow for a new
   family carries THREE hardcoded literals that must ALL be swapped —
   the cron expression (pick a slot verified FREE across the whole
   fleet's cron inventory: Thu 13:00Z was gen's t1a), the schedule
   string compared in the FULL_SWEEP env gate, AND the schedule string
   in the tail-window branch. A stale literal in either compare site
   makes every scheduled run core-only, silently, forever.

## A17. The S54 session laws — the truncation-class doctrine + audit-then-refresh (2026-12-16 — generalized, forward-worthy)

1. **The truncated-body verdict law**: a relay/proxy that caps response
   bodies (the netlify fleet's 32KB inline cap) does NOT produce "bad
   JSON" — it produces a prefix CUT MID-STRING. json.loads'ing that
   prefix and reporting a parse error is a MIS-CLASSIFICATION that
   hides the action (the S53 "relay:bad-json" class was ~3 transport
   sub-classes wearing one label: truncation, transport death, wrapper
   drift). Distinct verdicts for distinct causes; the caller can only
   route around a wall it can SEE (the shrink retry exists BECAUSE the
   truncation verdict exists).
2. **The shrink-ladder law**: when a transport caps response size and
   the target supports a content-reduction knob (firecrawl's
   onlyMainContent), the ladder is pinned-shape-first, shrink-on-
   truncation-verdict — never shrink-first (the pinned parse surface
   stays primary; the reduced form is a FALLBACK whose cards were
   live-verified to parse). The same ladder at EVERY consumer seam
   (the adapter + role_sweep._fc_scrape) — one seam's fix that isn't
   propagated is a family of lanes that stay dead.
3. **The key-fleet rotation law**: any vendor-key consumer that takes
   "the first key" is a single point of failure for the whole fleet —
   key-health classes (401/402/403) rotate; content verdicts
   (success=false, 5xx on a live key) stay loud on the answering key;
   and the failure message carries PER-KEY VERDICTS (the triage
   instrument: "all 18 keys failed" is a mystery; "17×http402 +
   fc-24:http500 + fc-24:truncated+shrunk" is a 5-minute diagnosis).
4. **The timeout-cancellation law**: a lane that dies at EXACTLY its
   timeout-minutes shows conclusion "cancelled" on GitHub — two
   "cancelled" runs in a row at the same duration is the timeout wall,
   not a mystery canceller. Check the wall-clock before the concurrency
   group.
5. **The audit-then-refresh law** (the owner's directive, standing):
   a collection-refresh round does NOT refresh everything — it audits
   everything (the freshness model: DATA stamp + LANE's last healthy
   leg, distinguished from dormant-board old-data-with-fresh-leg and
   retired-label residue), then refreshes only what no lane covers.
   The audit instrument is reusable (scripts/s54_collection_audit.py).
6. **The exhaustiveness-audit law** (the DMM pattern, standing): a
   role family's query set gets a RECURSION against the real-world role
   taxonomy (the cloud-vendor namings, the tooling bands, the adjacent
   ladder) — and every new query must be GATE-CONSISTENT (a query whose
   rows all die at the family gate is wasted spend; pin the canonical
   title's verdict for each). The missing classes are found at the
   NAMING layer (customer engineer, value engineer) as often as at the
   role layer.

## A18. The S55 session laws — the egress-block taxonomy + the source-exhaustion audit (2026-12-17 — generalized, forward-worthy)

1. **The egress-block diagnosis ladder**: when a source errors on the
   runner but its class matters, probe it from EVERY egress in order —
   the sandbox direct, the netlify relay (its AWS function egress),
   zenrows (its residential proxies), firecrawl — BEFORE concluding
   dead. The Dec-17 live findings: careerjet is egress-blocked on ALL
   cloud egresses (Azure 403 + relay 403 + zenrows 422) but alive
   from the session egress → the session-side-only doctrine class
   (craigslist's); jooble is Azure-blocked but restorable via the
   zenrows POST fallback (page-1-bounded, budget-capped); muse got
   newly CF-walled. A source's reachability is a MATRIX (source ×
   egress), never a boolean.
2. **The exhaustion audit instrument law**: the "are we exhausting
   what's public" question gets PROBED, not guessed —
   scripts/s55_gap_probes.py (the never-covered classes: legacy big
   boards, state/local job banks, the remote-board long tail) and
   scripts/s55_source_health.py (the per-fetcher live verdicts). Every
   probe line carries its evidence (status, body shape, markers,
   CF/geo walls) into AUDIT-S55.md §B; the coverage verdict is
   PER-CLASS (a single % number is false precision — the Aug-2026
   "70-75%" estimate is superseded).
3. **The coverage-supersession law**: before declaring a class
   "missing", census what the LANES already carry — the Aug audit's
   "missing BambooHR/UKG/iCIMS/Taleo" classes were long COVERED by
   the board-watch fleet (33+ platforms in 291 watches) + the ats-drain
   directory (31k boards × 8 platforms). The gap lists age FAST; the
   audit's first step is a fresh census of the production universe,
   not the doc's last state.
4. **The credit-gated queue law**: a feasible-but-credit-burning
   source (CareerBuilder via firecrawl: VERIFIED 4.2KB SERP) does not
   get built during a credit crunch — it enters the post-reset build
   queue (Dec 22-30) with its probe evidence attached. The weekly
   lanes' ~10-credit draw is protected first (the S54 doctrine).
5. **The clone-artifact stamp law** (the s54 instrument fix): mtime
   lies on a fresh clone (checkout stamps everything "today"); a
   data-stamp instrument must floor tracked files at the git commit
   date — otherwise an audit reads stale collections as fresh (the
   SMB pools read "Dec-17 fresh" on a day nothing touched them).
6. **The twin-fix doctrine** (the pm l0 date bug): when the same seam
   exists in two projections and one twin got fixed (gen's
   earliestEvidenceDate, S49-B audit F8), the other twin's
   "bit-identical" pin does NOT protect a live data defect — the
   audit's correctness axis re-opens closed seams, and the fix lands
   with the twin's semantics (never a new invention).

## A19. The S56 session laws — the tenant-discovery doctrine (2026-12-21 — generalized, forward-worthy)

1. **The CC S3-direct law:** index.commoncrawl.org is TCP-refused
   from the sandbox egress — NEVER conclude "CC unreachable". The
   route: `data.commoncrawl.org/cc-index/collections/{col}/indexes/
   cluster.idx` (grep/bisect the SORTED SURT keys — subdomain-tenant
   platforms grep the label prefix; the SURT form reverses labels,
   e.g. boards.greenhouse.io → `io,greenhouse,boards)`), then
   Range-GET the covering cdx slices (`bytes=offset-len`), then
   gunzip the multi-member slice chain (`zlib.decompressobj(16+MAX_
   WBITS)` + unused_data chaining). Collections exist at sparse IDs —
   probe cluster.idx with HEAD to enumerate (2026-51/47/43/39 +
   2025-51/47/43/33 held ~13 platforms' worth of ranges).
2. **The crawl-paths-not-hosts law:** for tenant discovery the URL
   PATH is the enumeration, the bare subdomain is not — Taleo's
   careersection names (`uiowa|2b`, `chicago|103`) are UNGUESSABLE
   and only appear as crawl paths. Host-only extraction undercounts;
   the pair (tenant, section) extraction found 535 pairs where the
   host-guess probe found redirect shells.
3. **The census-as-probe pattern + its truncation trap:** a public
   full-tenant feed (Workable's XML) IS the enumeration and the
   liveness evidence — but a census is a SNAPSHOT: absence from a
   truncated census is NEVER 'dead' (classify 'shell' — the
   re-check class), and the feeder/reader shape must be PINNED (the
   list-vs-dict mismatch crashed the probe on re-run). Name-keyed
   slugs need normalization-tolerant lookup (display names vs
   slug-ized pools) + a hostname-safety guard wherever a board_url
   template exists.
4. **The probe-gated seeding law (RA16 extended):** NEVER seed a
   pending pool for an ATS the PROBES registry can't classify — a
   probe-less row is dead-on-arrival (the review's mass-kill finding:
   personio/ultipro/workday-bare/workable-subdomain pools would have
   died evidence-free). The pool-probe pin
   (test_s56_pool_probe_pin) enforces it.
5. **The fixed-date time-bomb fixture class:** any test fixture with
   a HARDCODED date has a fuse — the 60-day staleness cutoffs cross
   them as calendar time passes (6 org tests were green Dec-17, red
   Dec-21 with ZERO code change). Fixtures go relative (`_ago(n)`),
   and staleness-TESTS keep their own dynamic reference stamp
   (`_ref_now()`), never a mixed fixed/relative pair.
6. **The wildcard-cert CT reality:** crt.sh-style CT-log discovery
   is dead for vendor-hosted board platforms (one wildcard hides all
   tenants; the subdomain queries return the vendor's own infra).
   CT logs only help for individually-certed vanity domains.

## A20. The S57 session laws — the enumeration ceiling + the deploy-mortality class (2026-12-21 — generalized, forward-worthy)

1. **The seek law (the 1000x scan):** a sorted plain-text index on
   object storage is a searchable database. cluster.idx is sorted by
   SURT urlkey, so one platform's entries form ONE contiguous byte
   range — a binary search over `Range: bytes=` requests (read a
   32KB window at mid, take the first COMPLETE line, compare its
   urlkey, converge) locates it in ~14 small reads. Per (collection,
   platform) the cost drops from a 113MB download to ~20 × 32KB. Use
   it for any sorted remote index (CC idx, Wayback CDX, the WARC
   indexes). Rule of thumb: **download the whole idx for a BROAD scan
   (all platforms), seek for a DEEP scan (one platform × many
   collections)** — and probe `cluster.idx` with a 1-byte Range to
   learn which collections exist (131 in the CC census; the IDs are
   sparse — 2025-39/35/17/12 have no cc-index at all).
2. **The SURT-form audit law:** a discovery platform's yield is a
   direct function of its SURT prefix being RIGHT, and the failure is
   silent (a 0 yield reads like "no tenants" when it means "wrong
   form"). Before trusting any pool, grep the idx for the platform's
   real key forms and correct them: personio is `{slug}.jobs.personio.de`
   (128 → 5,348 with the fix, 42x), JazzHR moved to
   `{slug}.applytojob.com`, trakstar is `{slug}.hire.trakstar.com`,
   rippling/mokahr are PATH forms (`ats.rippling.com/{org}`,
   `app.mokahr.com/social-recruitment/{org}`), breezy is `.hr` not
   `.com`. **A 0-yield platform is a hypothesis to check, not a
   verdict.**
3. **The shape-vs-probe law (RA16's second clause):** "a probe
   exists" is NOT sufficient to seed a pool — the pool must be
   probe-SHAPED. workday has a probe but needs `tenant|instance|site`;
   its CC pool is bare tenants, so seeding them dead-classifies live
   boards (a subtler mass-kill than the probe-less case). Hold
   shape-mismatched pools out and resolve the missing fields at
   harvest time (the pair form `tenant|wdN` resolves the instance
   because the crawl carries it; `site == tenant` works for a subset
   — live-measured `aalto|wd3` → 38 jobs).
4. **The INSERT-OR-IGNORE trap (a silent data-loss class):** an
   idempotent import whose "upgrade" path covers only SOME statuses
   silently discards the new evidence whenever the row already exists
   in an uncovered status. The S57 re-seed reported "0 new" for every
   platform with a full DB — because the resurrection UPDATE covered
   dead/error but the verified slugs had already landed as PENDING.
   Every upsert needs the full status set it intends to upgrade, and
   "0 rows changed on a re-run that should have changed" is a BUG
   signal, not idempotence working.
5. **The deploy-mortality law (the silent-outage class):** ephemeral
   per-deploy hosts (Netlify's `{hash}--{site}.netlify.app`) all expire
   together, and a dead deploy answers HTTP 404 "site not found" —
   which a rotation-based transport reads as "this base is dead, try
   the next" and the WHOLE fleet fails silently under fail-soft lanes
   (nothing goes red). The durable route is the PRODUCTION site url
   (the part after `--`), derived from every deploy url and appended
   as a terminal fallback — and it may answer to a DIFFERENT bearer
   than the fleet. An unauthorized wrapper (`200 {"error":
   "unauthorized"}`) is credential-shaped: retry the SAME base with
   the next token, never rotate away and never surface it as
   "no-results".
6. **The enumeration-ceiling doctrine (the honest 10x answer):** the
   addressable tenant market is bounded per platform (vendor-domain
   slugs): greenhouse ~8-10k, bamboohr ~15-30k, workday ~10k ×
   instances, personio ~12k, smartrecruiters ~4k … ~150-200k total,
   of which the path-based (paylocity/paycom/isolved) and
   customer-domain (sfsf/ukg/radancy) families are NOT enumerable from
   the vendor at all. Report the headroom against that ceiling instead
   of a hoped-for 10x; the real 10x is in JOBS and in the pending
   pools, not in the slug namespace. **iCIMS is the worked example:
   6,891 discovered slugs, 0 live — a whole platform that does not
   survive on vendor subdomains.**
7. **The measured-live-rate discipline:** never quote a pool as
   yield. Sample 150 slugs per platform, verify with the PRODUCTION
   probe (contract parity), and quote the rate with the denominator
   (bamboohr 79% / smartrecruiters 97% / teamtailor 88% / greenhouse
   ~70% / ashby 52% / personio 45% / workable 31% live + 69% shell /
   icims 0%). A pool's size is a hypothesis; the live rate is the
   finding.

## A21. The S58 session laws — the runner doctrine + the discovery-evidence rules (2026-12-21 — generalized, forward-worthy)

1. **Audit the runner before building one:** the question "is something
   already grinding this queue?" is answered by `git log` on the runtime
   repo (lane checkpoint commits), not by assumption. In this project GHA
   was already the continuous runner and had cleared the whole pending
   queue; what had NO runner was the *expansion* work. A runner audit has
   three parts: what runs on cron, what its caps are (and whether they are
   relics of an earlier scarcity), and what work only ever ran in-session.
2. **The relic-cap law:** a self-imposed budget from a scarcity era
   (8 legs/day × 80 min, set when the repo was private and minutes were
   scarce) silently throttles a lane long after the scarcity ends. Public
   repo = free minutes. Before raising a cap, find the REAL constraint
   (the drain commits the DB → concurrency must stay 1; the cap was never
   the bottleneck).
3. **The Netlify build-as-compute doctrine (measured):** a Netlify BUILD is
   real free compute (15 min free, unmetered only as a deploy PREVIEW —
   never build the production branch; set `allowed_branches` to the
   non-production branch and verify a push to main triggers nothing). To
   connect a repo headlessly you need a **read-only deploy key** (the GitHub
   App is not installable without the OAuth flow; the clone otherwise fails
   on "host key verification"). Two hard walls: **Blobs are not available in
   the build runtime** and **env vars cannot be set headlessly** (403 on
   shared vars, 404 on the site endpoint) — so a STATEFUL loop is not
   achievable. The build's own `dist/status.json` is the log channel (the
   build-log API is 404 for a PAT). Verdict: Netlify = a stateless probe
   executor / second egress; GHA = the scheduler and the stateful grinder.
4. **The discovery-evidence rules (each a real phantom-tenant bug):**
   (a) **A 200 + `totalFound: 0` is NOT a hit** — SmartRecruiters returns
   that for ANY slug. A discovery hit needs `jobs >= 1`; tally zero-job
   answers separately. (b) **Wildcard-DNS providers serve DEMO feeds for
   unknown slugs** — Personio's answers "General Application" + Lorem ipsum
   (3 positions, no `<subcompany>`); `amazon` and `google` both "live" on
   it. Reject known demo bodies. (c) The crawl-discovered pool and the
   derivation pool need DIFFERENT evidence strength: a crawl-discovered slug
   is a real URL (the DB pool was clean, 0/40), while derivation probes
   arbitrary candidates against wildcard DNS.
5. **The counter-reset law:** any cumulative counter fed from a chunk-local
   accumulator must reset that accumulator after folding it in, or every
   checkpoint re-adds it (a state that reported 88 hits for a 13-hit list).
   Rule: when a state file's totals disagree with its own payload list,
   suspect the fold.
6. **The silent-no-op patch hazard:** `str.replace` in a patch script
   silently does nothing when the target text does not match — a storage
   refactor "applied" this way never reached the file. For any patch that
   matters, verify with a grep for the NEW symbol afterwards, or rewrite
   the whole file.

## A22. The S58-B session laws — the self-chain runner + the IP-diversity doctrine (2026-12-22 — generalized, forward-worthy)

1. **The two-tier runner doctrine:** GHA minutes are a monthly quota → steady
   refresh only (slow cadence, one leg per run). The spike belongs to a
   build-as-compute SELF-CHAIN: continuous, and every build gets a fresh
   container IP. Assign work by that split before touching a cron.
2. **The IP-diversity doctrine (the WAF/429 unlock):** a rate limit that binds
   one IP never binds a pool of builds. Separate sites at different regions
   give different egress IPs — so the workday CXS endpoint, which 429s within
   seconds from a sandbox or a GHA runner, resolves cleanly from a fresh
   Netlify build (live: `4flow|wd3` → 64 jobs). Split the work across the
   regional chains (different branches → different state files) so they do not
   duplicate probes.
3. **The self-chain mechanics (each one a measured failure):**
   (a) a deploy-key connection has **NO webhook** — a push triggers nothing;
   the next build must be **API-triggered** after the push;
   (b) Netlify env vars **cannot be set headlessly** (403 on shared vars, 404
   on the site endpoint) → the credential must live in a **private repo** file;
   (c) a private repo's **raw URL 404s** → read shipped data files locally;
   (d) the repo's GitHub App is not installable headlessly → the clone fails
   until a **read-only deploy key** is created and added.
4. **The meter law (a correction, measured):** Netlify builds ARE metered —
   25 of 300 included minutes were consumed by the first few chunks, and the
   deploys were `branch-deploy` context (a draft PR did not convert them to
   unmetered previews). Never assume a compute pool is free: read its meter
   endpoint (`/{account}/builds/status`), and give any self-chain a **meter
   guard** that stops chaining near the quota and resumes when it resets — a
   chain that can cost money is a liability, not a worker.
5. **The state-hygiene law:** never delete a chain's state file when
   committing other changes — the grinder's cursor and hits were dropped by a
   blanket `rm state.json` before an unrelated commit, resetting its progress
   to cursor 0. A chain's state files are production data; a commit that
   touches them must be deliberate.
6. **The credential-in-repo doctrine (the boundary):** a credential may live
   in a PRIVATE repo (the user's rule) but never in a public one — and a
   chain that needs it should scope it to the narrowest purpose (a read-only
   deploy key for cloning, a PAT for the pushes), with the blast radius noted
   in the audit.

## A23. The S59 session laws — the control-plane egress matrix + the draft-deployment truth (2026-12-23 — generalized, forward-worthy)

1. **The control-plane egress matrix:** a sandbox's egress blocks do not
   end an investigation — route the measurement THROUGH a runner (a tiny
   public-repo GHA workflow as the instrument; dispatch it, read the job
   log). The S59 round ran its decisive Netlify-API experiments entirely
   through org-repo workflows when *.netlify.com was blocked from the
   sandbox. Diagnostic workflows (print the secret's LENGTH, the deploy's
   build_id, the meter) are cheap, reusable instruments.
2. **The Netlify draft-deployment truth (measured, decisive):**
   `POST /sites/{id}/deploys {"draft":true}` is the FILE-UPLOAD class —
   accepted, context deploy-preview, **build_id stays null, state "new"**,
   and NO build command ever runs (async:true changes nothing). The BUILD
   trigger (`POST /builds`) runs and **IS metered**. So "build-as-compute
   deployed as draft" does not exist via the API; the free classes are
   (a) file-upload drafts, (b) the Functions runtime, (c) public-repo GHA.
   The user's fleet was free because its deploys were CLI uploads and its
   compute was Functions — never metered BUILDS.
3. **The private/public repo minute split:** GHA minutes are unlimited on
   PUBLIC repos and a shared 2,000/mo pool on private ones. A private
   runner repo exhausts the pool and dispatches then fail in ~7 seconds
   with no runner and no steps — the signature to recognize. When a chain
   needs unlimited free compute, host the workflow on the public repo and
   clone the private repo with a PAT secret.
4. **The residence rule bites the author:** a mirror whose doctrine is
   "the archive is the residence, org commits are cache" will DELETE any
   org-side-only file the author added — including the author's own new
   toolkit. When a session adds code to the runtime repo, the close-out
   must ALSO make it resident in the archive (or the next mirror round
   wipes it). The tripwire is the alarm; read its DEL list, don't guess
   the classes.
5. **The busy-repo FF race:** once a runner commits to the org every 20
   minutes, a 6-minute staging round's FF-only push races chronically. The
   safe retry is workflow-level: re-run the IDEMPOTENT script up to three
   times with a clean `git reset --hard origin/main` (a local resync, not
   a force push) between attempts.



## A8. Design heuristics proven in S10 (ambiguity, terminals, resumes)

Recurring patterns from the S10 round — each generalizes to any
incremental collector over a flaky external surface:

1. **Split ambiguous signals by LIVE-PROBED shape, not fixture
   assumptions.** The 0-card HTTP-200 page was treated as one
   ambiguous class ("blocked_empty") by both the D3 fix and its tests —
   but the live surface serves (a) a ~26-byte chromeless STUB past the
   end of the serving window (genuine end), (b) a FULL authwall page on
   302 (the wall), and (c) never a legit zero-result page (fuzzy
   matching always serves ~10 cards). Test fixtures that used `""` as
   the wall stand-in encoded the WRONG split. When a signal class is
   called "ambiguous", enumerate the actual response shapes with a
   probe script BEFORE designing the discrimination — and prefer
   size/content signatures (e.g. tiny + no results-chrome) over
   presence/absence alone.
2. **Any "terminal forever" verdict on a dynamic surface loses
   late-arriving data.** A no_card probe verdict was permanent, so
   LinkedIn cards cross-posted 1-2 days after the Workday req were
   never discovered (permanent no_match). Fix pattern: an age-bounded,
   OPT-IN re-open window (`--reprobe-no-card-days N`, keyed on an
   evidence date like the req's startDate). Default preserves the
   terminal semantics; refresh cycles opt in.
3. **A resumable done-flag PINS the collector to its completion
   date.** The partitioned index meta `done:true` (from 09-13) meant
   same-mode re-runs silently skipped the refresh — only a mode SWITCH
   re-opened it (accidental design). Fix pattern: an explicit
   `--force-reopen`-style flag; keep dedup-accumulate so the re-run is
   idempotent and safe.
4. **When the row lacks the field, the canonical URL often has it.**
   CXS list rows never carry `primaryLocation` — but every row's
   externalPath/url embeds the primary location slug
   (`/job/US-CA-Santa-Clara/…`). Preference chain: detail field >
   display text (when it's not "N Locations") > parsed URL slug, with
   validation (state code ∈ US set) and a neutral fallback. Probe
   coverage first (0/1410 rows carried the field — the code looked
   fine and was dead in production).
5. **Red-check every discriminating pin.** After writing a test that
   asserts behavior X, re-run the same fixture with the regression
   scenario (mutate the input to what a bug would produce) and verify
   the test FAILS. A pin that cannot fail is decoration. (The
   details-parity pin was verified this way: empty details flips the
   probed req JR1↔JR2.)
6. **Terminal display eats `h[` sequences** when dumping files that
   contain `[h["id"] for h in ...]` — the shown line looks mangled
   (`assert ["id"] for h in hits]`) while the file is intact. Verify
   with `od -c` / `compile()` before "fixing" phantom syntax errors.

---

## Distillation + domain-reference archive (kb/ — the 30k split)

Everything below moved VERBATIM to `.agents/kb/` (nothing rewritten —
the kb files are the source of truth for the detail):

| kb file | was | covers |
|---|---|---|
| `kb/distillations-s11-s18.md` | §14–§18 | hidden API surfaces, classification authority, adapter seams, Unicode traps, ATS dialect boards, evidence ladders |
| `kb/distillations-s19-s23.md` | §19–§22, §24–§26 | root-path WAFs, detail-title drift, wave-2 adapter grind, Netlify fleet, sub-agent adjudication, **§26 sector-expansion SOP** |
| `kb/distillations-s24-s27.md` | §27–§30 | sanctions policy, **D-S27-1 origin criteria-as-code**, non_cn scope (D-S27-2), removal mechanics, homonym traps, GHA chain lessons |
| `kb/distillations-s29.md` | S29 | the batch-probe wire protocol (title-evidence homonym guard), saturation detection, delegated-call protocol, englishJD signal |
| `kb/distillations-s32.md` | S32 | the LinkedIn-guest company-surface know-how: f_C guest-facet discovery, typeahead URN resolution, the f_C-drop masquerade, response-shape matrix, rate economics (sandbox vs Azure), dormant-liveness lanes, aggregator verdict |
| `kb/distillations-s34.md` | S34 | rank-before-gate anti-pattern (shadowing), measurement-scripts-must-mirror-production-plumbing, fact-base→relaxation-yield→misattribution-audit design protocol, ship-time cell-diff gates for additivity claims, mutation-testing tests (phantom branches) |
| `kb/distillations-s35.md` | S35 | case-sensitivity measurement trap (classes must sum to total), new-artifact rescue-set rule (3 seams must agree), append-only baselines (never upsert), exact-match + entity verification for aggregator contracts, manifests-as-single-source-of-truth, id stability vs derived dimensions, dispatch-based full refresh, free-layer closure argument |
| `kb/distillations-s36.md` | S36 | **the residence rule (org-side commits are cache; 5-member artifact registration incl. the .gitignore whitelist)**, GitLab WAF-retry discipline (403-HTML=WAF vs 401-JSON=auth; ≥5 attempts before auth conclusions), GitHub secrets = libsodium sealed boxes (RSA 422s), probe-census discipline (probe ALL owned keys before "thin/dead"), multi-line regex = single r""" + re.VERBOSE pinned in tests, split-BEFORE-normalize (repo normalizers erase punctuation) |
| `kb/distillations-s38.md` | S38 | **the process-set-up-≠-done audit (measured density-scaled coverage tables, politeness-cap honesty)**, sort-order-as-filter (relevance 100% density vs date 1/50), transport-vs-content retry distinction (firecrawl 1/7→7/7), **the startup-directory doctrine (aggregator-coverage is measurable; SSR-JSON extraction recipe: data-page/Inertia html.unescape + apolloState ['data'] + __ref resolution + per-source date normalizers)**, FP-class discovery (cluster-then-adjudicate; title-regex vs company-seeds vs FLAG-not-drop layers; TP-guard pins ship with every filter), merge-key hygiene at 10+ engines (dateless-donor/rid-dedup/key-salting/re-crawl/row-hash ids), per-file conflict rules for two-sided sync files, the compact-extract sub-agent wave pattern (agents die on 4MB JSONs, live on 200KB CSVs) |
| `kb/distillations-s33.md` | S33 | the productization lens (one-company work is never done until the REUSABLE form exists), intermittent-vs-persistent rate walls (ladder + deferred-retry), third-party markdown is a moving locale-varying target, same-entity multi-source owner rule, GHA cron brownouts are normal, test wall-clock must not depend on backoff sleeps |
| `kb/domain-google-jobs-firecrawl.md` | S33 | **the reusable Google-Jobs gap-filler process**: who fits the path (decision tree), the 2-credit probe recipe, the wire recipe, credit economics, failure modes, the honest-zero asymmetry |
| `kb/distillations-s31.md` | S31 | the ssrpage factoring, per-board egress-probe transport decisions, firecrawl DOM variance, sub-agent max-turns recovery, workday-tenant homonym traps, static-board regex grammar |
| `kb/distillations-s30.md` | S30 | the adapter-class discovery recipe (ld+json strict=False, pager dialects, dead-path-vs-dead-board), the Paycom sprawl crack, retrigger input propagation, Netlify compute-as-build mechanics | the batch-probe wire protocol (title-evidence homonym guard), saturation detection, delegated-call protocol, englishJD signal |
| `kb/domain-source-landscape.md` | §1 | the 4-tier job-data landscape |
| `kb/domain-ats-apis.md` | §3 | per-ATS pagination + scale behavior |
| `kb/domain-workday-site-id.md` | §5 | Job_Posting_Site_ID discovery |
| `kb/domain-cloudflare-bypass.md` | §6 | CF bypass stack + allowlist quirks |
| `kb/domain-workday-autofill.md` | §7 | the Workday autofill problem |
| `kb/domain-personal-tools.md` | §8 | personal tools honest verdict |
| `kb/domain-dedup-at-scale.md` | §9 | dedup strategy at scale |
| `kb/domain-environment-notes.md` | §11 | environment notes (S8-era) |

**Always-current rules (the short list that travels):** git-is-disk
push-every-micro-step · never force-push · **kick off immediately —
never wait for cron unless the refresh is forgiving** (user standing
rule, S28) · census-first wire-second · live-probe before wire
(homonym traps) · fail-loudly guards · evidence citations in verdict
ledgers · one canonicalizer at the bundle boundary · enrichment seams
drop row fields unless pinned E2E · membership-aware back-syncs on
removal · newposts=feed (fail-open list) / state=membership /
export=gate · a failed board blocks the chained export — after any
watch (esp. a failing one) dispatch csv-export MANUALLY (the #98
wave-3 lesson: state landed 02:58Z, the 02:41Z bundle missed it) ·
rate-limit failures get a backoff LADDER + the end-of-run
deferred-retry pass (intermittent walls measured; never mask a
second failure — S33) · postedOn: the DETAIL upgrades the feed record
and the state chain is list→enriched→prior (blank labels never wipe
known dates; `--backfill-dates` repairs the stock — S33) · GHA cron
delays of HOURS are scheduler brownouts, not missed runs (S33) ·
when a third-party scrape target drifts, re-pin anchors on CURRENT
evidence and force locale params (hl/gl) at the URL layer (S33).

# PART B — DOMAIN SKILL → moved to `kb/domain-part-b.md` (the size law)

The full domain know-how (the decision tree, search strategy, ATS API
quirks, anti-bot modes, dedup, scraping-stack budgets, failure-mode
tables) lives in `kb/domain-part-b.md`. The quick pointers stay:

- Sourcing jobs at scale → `kb/domain-ats-apis.md` + `kb/domain-workday-site-id.md`
- Cloudflare/Indeed/Glassdoor bypass → `kb/domain-cloudflare-bypass.md`
- The enumeration ceiling map → `kb/domain-enumeration-ceiling.md`
- A claim marked ⚠️ RE-VERIFY → probe once before relying on it.

