# Review R2 — DESIGN-S53 §1.5/2/3/4: the GTM family + the catch-up/collection wiring

Reviewer: peer review R2 (adversarial, engine-wiring scope). Verdict at the
end. Every claim carries file:line. The GTM query words are owner-taste —
NOT reviewed; the gate *shape* and the engine wiring are.

Scope read: DESIGN-S53.md §1.5/2/3/4; `ingest/jobsearch/rolefamilies.py`;
`scripts/role_sweep.py`; `scripts/jd_refetch.py`;
`scripts/build_public_mirror.sh`; `scripts/s49_build_ui_roles.py`;
`scripts/gha_board_watch.py`; `scripts/industry_sweep.py`; all
`.github/workflows/*.yml` crons; `job-explorer/src/components/roles/
roles-view.tsx` + `public/data/roles-families.json`; the registry pins in
`ingest/tests/test_s41_family.py` / `test_s42_industry.py`.

---

## Verdict: **SHIP-WITH-CHANGES**

The architecture is sound — the FAMILIES registry genuinely carries the
sweep/jd_refetch/mirror/drift seams, the trim design is safe where it is
placed correctly, and the shard-store plan (R1 scope) is not re-litigated
here. But §4 "clones the dmm wiring" is **under-specified against the real
dmm wiring**: three P0s (a provably-colliding cron slot, a workflow timeout
that cannot fit a 4th leg, and the `_B4_FAMILIES` seam the design never
mentions) plus four P1 seams. All are design-doc amendments, not
architecture rework.

---

# P0 blockers

### P0-1. Thursday 13:00Z is TAKEN — the "lane-collision-free" claim is false

DESIGN-S53.md:174-175 says the gtm workflow is "the dmm clone — Thu
13:00Z; dmm holds Wed 13:00Z — lane-collision-free". The cron inventory
says otherwise:

- `role-sweep-gen.yml:41` — `cron: "0 13 * * 4"` — **Thursdays 13:00Z
  is the gen t1a slot** (4 CA-metro legs, adzuna category=admin-jobs).
- dmm holds Wed 13:00Z (`role-sweep-dmm.yml:29`), pm daily 12:00Z
  (`role-sweep-pm.yml:36-37`), gen Tue/Thu/Sat 13:00Z
  (`role-sweep-gen.yml:40-42`).

Concrete collision costs, not style:

1. **Concurrent adzuna key burn.** The fleet's own arithmetic budgets the
   shared 250/day adzuna key per-day across lanes (`role-sweep-gen.yml:5-17`
   documents Thu t1a ≈ 180 req; dmm core-20 ≈ 200 req). gen-t1a + gtm at
   the same minute ≈ 380 req > 250/day ⇒ mid-run 403s / soft-fail on one or
   BOTH lanes — exactly the class the tier comments exist to prevent.
2. **Shared-file checkpoint clobber.** Both lanes checkpoint
   `ingest/data/board_watch/drift_baseline.json` through the reset+copy SOP
   (`role-sweep-dmm.yml:128,140-145`; `role-sweep-gen.yml:139,152-156`):
   the loser's retry loop copies its /tmp-rescued (older) baseline over the
   winner's fresh push — the drift fold series for one family silently
   loses a day-point. Different `concurrency.group`s mean GitHub will NOT
   serialize them for you.
3. The design's own justification for the slot ("lane-collision-free") is
   the load-bearing claim, and it is factually wrong against the tree.

**Fix:** pick a free 13:00Z slot — Monday or Friday (grep of all 27 cron
expressions shows Mon/Fri 13:00Z unoccupied; Friday's only adzuna consumer
is industry-sweep at 14:15Z, sequential not concurrent). Keep
`cancel-in-progress: false` + a distinct `group: role-sweep-gtm`.

### P0-2. jd-refetch.yml cannot fit a fourth leg inside `timeout-minutes: 30`

`jd-refetch.yml:67` — job-level `timeout-minutes: 30`. Current legs: pm
480s (`:105`), dmm 480s daily / 800s Saturday (`:117-118`), gen 480s
(`:137`), plus checkout + `pip install -e "ingest[jobspy]"` + checkpoint.
Adding the gtm leg (480s, per design §4 "jd-refetch.yml FILES += gtm twins
+ a gtm step"):

- daily: 3×480 + 480 = 1,920s = **32.0 min** of pure fetch, before the
  ~2-3 min install + checkpoint ⇒ over 30.
- Saturday slot (fc_relay): 480 + 800 + 480 + 480 = **37.3 min** ⇒
  definitively killed at 30.

When the job dies at timeout, the `if: always()` cache checkpoint
(`jd-refetch.yml:163-195`) is cancelled mid-flight — an entire leg's
fetched JDs are runner-ephemeral and LOST (the cache only reaches git via
that checkpoint). The design's §4 wiring list adds the step but not the
timeout. Also stale after the 4th leg: the "2 legs + install + checkpoint"
comment (`:20-22`) and the retrigger-cap arithmetic "capped 6 runs/day
(each run covers both families)" (`:21-22,140-156`).

**Fix:** raise `timeout-minutes` to ~45 when the gtm step lands; update
the budget comment + cap math.

### P0-3. `_B4_FAMILIES` is the seam the design never mentions — 5 dmm behaviors silently change for gtm

`role_sweep.py:166` — `_B4_FAMILIES = ("gen", "dmm")` gates five
behaviors that the design's "clones the dmm family wiring" implies but
never decides:

| Behavior | Gate | What gtm loses if NOT a member |
|---|---|---|
| findwork multi-query | `role_sweep.py:2315` → `fetch_findwork(queries, all_queries)` (`:1107-1121`) | only `queries[0]` hits the full-JD source — the S47-F17 regression ("19/20 widened core queries never hit the full-JD source", `:2309-2312`) |
| ziprecruiter + glassdoor roster | `:2387-2391` | 2 measured-high-yield sources (zip 591 rows/query, gd 4,557 rows/query, `:2383-2385`) — dmm has them, gtm wouldn't |
| geoTier row stamps (+ seed legacy tier) | `:2403-2411`, `:2575-2590` | no `geoTier` on rows/bundle (merge-safe — unknown ranks 9 at `:2934-2935` — but the field is empty forever) |
| adzuna salary bands (fetch-time + seed round-trip + bundle + CSV cols) | `:596-606`, `:2561-2569`, `:2960-2966`, `:3263-3272`, `:3325-3329` | salaryMin/Max silently dropped from every gtm row and the CSV export |
| smb_signal census stamp + histogram | `:3048-3056`, `:3263-3265` | no SMB signal — arguably irrelevant for GTM tech roles, but it rides the SAME tuple |

**Recommendation: gtm joins `_B4_FAMILIES`** (rename to something honest,
e.g. `_CATCHALL_FAMILIES`, since "B4" is now a 4-family lie). findwork
multi-query, zip/gd, salary, geoTier are all family-generic and are exactly
what "clone the dmm wiring" means operationally. If the owner wants gtm
WITHOUT the SMB census (defensible — GTM ≠ the home-services pivot), split
smb_signal onto its own tuple rather than dropping all five. A census-style
test pin should assert gtm's membership so the tuple can't rot silently.

---

# P1 findings

### P1-4. The FULL_SWEEP / query-window schedule-literal clone trap

`role-sweep-dmm.yml:88` — `FULL_SWEEP: ${{ github.event.schedule == '0 13
* * 3' || (workflow_dispatch && inputs.full) }}`; `:94` — `if [
"${{ github.event.schedule }}" = "0 13 * * 3" ]` (selects `--query-window
auto/4`). The gtm clone must swap BOTH literals to the new cron string;
leaving the dmm string (the natural copy-paste error) makes every
scheduled run non-full ⇒ core-only, the auto/4 tail rotation
(`role_sweep.py:3400-3429`) never fires, and the ~60-80 GTM_QUERY_TAIL
silently never runs — a green lane with half its breadth missing. This is
the same clone-rot class as the F9 `'wwr'` vs `'wwr_rss'` lock-name bug
(pinned at `test_s41_family.py:180-184`). Add a workflow-literal test pin
(the repo already pins mirror literals — `test_s42_industry.py:440-447`).

### P1-5. The mirror "registry law" has a known hole: the fallback tuples

DESIGN-S53.md:180-181 claims "mirror registry (FAMILIES-driven handlers
pick it up automatically — the registry law)". True for the primary path —
quartet prefixes (`build_public_mirror.sh:204-215`), ui newest-wins
(`:460-469`), `_uiexcl` rsync excludes (`:492-493`) all derive from
FAMILIES; the jd_refetch state twins are glob-based (`:347-356`,
`jd_refetch*_state.json`) — gtm twins ride free. **But** three
import-failure fallbacks hardcode the 3-family set:

- quartet-prefix fallback `("pm", "dmm", "gen")` (~`:215`),
- ui fam_files fallback `("roles-pm.json", "roles-dmm.json",
  "roles-gen.json")` (~`:467-468`),
- `_uiexcl` fallback `--exclude=roles-pm/dmm/gen.json` (~`:493`).

On a registry import failure (missing ingest/jobsearch on a runner), the
`_uiexcl` fallback lacking `roles-gtm.json` lets the forward
`rsync -a --delete` (~`:575-598`) delete the archive's roles-gtm.json —
the 7th S35 incident re-armed verbatim. The repo's own test
(`test_s42_industry.py:484-503`,
`test_import_failure_fallbacks_carry_full_family_set`) will go RED the
moment FAMILIES gains gtm — good — but the design must list the three
fallback-tuple edits as required work, because "automatically" is false
on the degraded path.

### P1-6. FAMILY_META is outside the registry law + first-ship ordering

`s49_build_ui_roles.py:55-59` — `FAMILY_META = [("gen",…), ("pm",…),
("dmm",…)]` is a hardcoded list, NOT registry-driven. Two hazards:

1. `build_family` fails LOUD on a missing source bundle (`:69-72`) and
   `main()` iterates FAMILY_META (`:160-163`) — adding `("gtm", …)`
   BEFORE the first gtm sweep has written `ingest/data/ui/roles-gtm.json`
   bricks the WHOLE UI ship (pm/gen/dmm copies stop shipping too).
   Sequence: gtm sweep run 1 (local-first) → mirror round → then
   FAMILY_META += gtm. Pin this in the design's order-of-work §5.
2. The design's §1.5.2 byte guard ("s49_build_ui_roles out") is absent
   today — the write at `:104-106` is a plain non-atomic
   `json.dump`/`open(...,"w")`; add the >90MB refuse + tmp+replace at
   that seam.

Explorer side is genuinely dynamic — no code change required:
`roles-view.tsx:169-186` fetches `roles-families.json` first, the
switcher chips render from the index (`:328-334`), the bundle URL
resolves via the index's `file` field with a per-family fallback
(`:207-208, 290-293`). The hardcoded display maps degrade gracefully
(`FAM_LABEL` `:73-78`, `FAMILY_HEAD` `:87-91`, `FAMILY_LOAD` `:92-96` —
`?? rawId`), so gtm renders with a raw-id chip/label until strings are
added (cosmetic). `FALLBACK_FAMILIES` (`:100-111`) is pm-only and only
fires when the index fetch fails — acceptable.

### P1-7. §2 catch-up arithmetic: the 5,000-row spike is budget-bound at ~2,000 rows

`jd_refetch.py` main loop bounds at loop top (`if fetched >= args.max_rows
or time.time() - t0 > args.budget_seconds: break`, ~`:560`), with a 1.5s
politeness sleep per row (~`:575`) plus fetch latency (12s timeout ×2
attempts). At ~2.5s/row, `--budget-seconds 5400` buys **~1,800-2,200
rows**, never 5,000 — `--max-rows 5000` is decorative. The design's "5.2k
backlog, one-time spike per family" (DESIGN-S53.md:132-136) is off by
~2.5×: plan 2-3 legs per family or raise the budget to ~4h. Also:

- **Transport-aware skip blocks the HK direct leg from retrying
  Azure-measured 403s** (`_resolved`, ~`:545-556`: a terminal 4xx with
  `transport == args.transport` is resolved). The jooble-403 class recorded
  by Azure `direct` legs will NOT retry on the HK `direct` spike — only
  the fc_relay leg re-attempts it (different transport). The design
  accounts for this (§2 "one fc_relay leg for the transport-stuck class,
  ~800 credits") — keep that leg in the plan; it is load-bearing, not
  optional.
- **Crash durability:** `_write_cache` runs at END of leg only (~`:560`)
  — the whole map (57.6MB cache + leg fetches) is RAM-only; a kill 89 min
  into a 90-min nohup leg loses every fetched row. Consider chunked
  re-writes every ~500 rows for the spikes, or accept and document. The
  one-big-rewrite itself is fine: atomic tmp+replace (`_write_cache`,
  ~`:570-575`), RAM is a non-issue.
- GITHUB_ENV emission (~`:582-590`): no `GITHUB_ENV` locally ⇒ no emission,
  no retrigger — correct for the local spike; contribution rides the
  push + the mirror PYJD union-merge (`build_public_mirror.sh:250-299`).
- `_load_bundle` json-loads the whole family bundle — for gen that is the
  93MB roles-gen.json (~1-2GB peak RAM) — check the sandbox box before
  the gen spike.

---

# P2 findings / verified-sound notes

### P2-8. GTM gate shape — the deny polarity is inverted vs dmm (pin it)

The design (§4, DESIGN-S53.md:166-170) says classify_gtm = "the DMM gate
shape: TECH deny (non-tech GTM: real-estate broker, insurance sales, retail
sales → other)". The adversarial edge: **dmm's deny classes would kill
gtm's own core**. `DMM_SALES_ADMIN_DENY` (`rolefamilies.py:832-840`) denies
`\bsales\s+(associate|representative|rep|executive|...)\b`; `DMM_SUPPLY_DENY`
(`:827-831`) denies `(adtech…)\b... \b(engineer|developer...)\b`. GTM's
CORE includes *sales engineer* and *solutions engineer* — so a gtm deny
must be **industry-scoped** (real-estate/insurance/retail/auto sales), not
a bare sales-head deny, and must NOT deny `engineer` the way
DMM_SUPPLY_DENY does. The precedence itself (denies → core+role-head →
token-heads → adjacent → other, `rolefamilies.py:899-923`) clones
correctly. Mandatory: clone the census test (`test_s41_family.py:156-171`:
zero `other` over CORE+TAIL, ≥40/≥40 split) — the design lists the gate
but not the census pin; without it a deny-grammar slip re-arms the W2a-1
class ("`ad operations specialist` sat in the weekly CORE-20 while its
eponymous rows died at the gate", `rolefamilies.py:815-825`).

### P2-9. What a new family MUST define (the full seam enumeration, verified)

Registry keys consumed today (the FAMILIES entry at
`rolefamilies.py:1262-1333`): `slug, display, gate, queries_core,
queries_tail, quartet_prefix, ui_file, drift_label, l0_bundle,
locked_endpoints` (+ `seniority: None` placeholder). Readers, verified:

- `role_sweep.py:2257` `family_spec` (fail-loud on unknown,
  `rolefamilies.py:1336-1341`); `:2258` prefix → quartet CSVs
  (`:3060-3063`); `:2269-2276` locked_endpoints → skip_set (fires only
  `family != "pm"`); `:2285-2291` l0 dispatch (gen special-cased; gtm
  locks `l0_bundle` ⇒ `project_l0` never runs for it — REQUIRED, else
  un-gated l0 rows would flow); `:2622` `spec["gate"](title,
  query_is_pm=True)` — the gtm gate lambda must use the dmm kwarg-adapter
  pattern (`:1288-1289`); `:3191` drift_label ledger; `:3206-3209`
  baseline fold; `:3295` ui_file bundle write.
- `--family` argparse (`role_sweep.py:3364-3366`) has NO choices
  constraint — the registry raises ⇒ fail-loud, no edit needed.
- `jd_refetch.py`: `--family` choices=["pm","dmm","gen"] (~`:448`) +
  `_set_family` hardcoded branches, else `SystemExit("unknown family:
  (pm, dmm, gen)")` (~`:105`) — both must gain gtm (the design lists them,
  DESIGN-S53.md:176-177); `fam = args.family.upper()` (~`:460`) makes the
  env key `JD_REFETCH_GTM` automatic.
- Mirror: registry-driven handlers + the three fallback tuples (P1-5).
- `drift_alert.py:340-346` globs `roles:*.runs.jsonl` — gtm rides free.
- **Outside the registry law (manual edits):** `_B4_FAMILIES` (P0-3),
  `_geo_tier_config` categories (`role_sweep.py:185-199` — gtm gets
  category=None at every tier; only dmm/gen carry adzuna categories),
  s49 FAMILY_META (P1-6), jd_refetch choices/_set_family, every workflow
  yml literal (checkpoint PATHS at `role-sweep-dmm.yml:128,149`; the gtm
  clone needs gtm_* files + `roles:gtm.runs.jsonl`), the mirror fallbacks.
- The geo-ladder CLI rejects only pm (`role_sweep.py:3383-3387`), so a gtm
  lane MAY pass `--geo-ladder t4` — rows would carry geoTier "" (merge-safe
  at `:2934-2935`) but the tier field stays empty; decide the tiered-geo
  question (and an adzuna sales-ish category) consciously, or keep gtm at
  the t3 default like dmm's workflow does.
- Seed envelope: first run has no roles-gtm.json ⇒ `ok:skipped` for
  non-pm (`role_sweep.py:2594-2602`) — correct, run-1-safe.

### P2-10. §1.5.1 newposts rolling trim — placement + ordering constraints

The design says "after `_append_jsonl`" (DESIGN-S53.md:106-108). Verified
safe where it must go, with constraints the design should state:

1. **Place at END of run_watch's feed writes** — after the enriched append
   (`gha_board_watch.py:1677`), the url-heal append (`:1559`), the
   reposts append (`:1704`), AND the lag-pass updates append
   (`:1754`). The lag pass re-reads the feed back (`:1725`) and only
   looks at rows first-seen within `RECORROBORATE_DAYS = 2` (`:120`) — a
   newest-20MB trim keeps weeks of history for even the biggest label
   (13.9MB max today, DESIGN-S53.md:20) so the "unfed enriched" re-read
   loop cannot be starved. Trimming earlier (between `:1677` and
   `:1725`) is content-safe too (newest kept), but end-of-leg is the only
   placement where today's rows are guaranteed inside the kept window
   when the bytes are counted.
2. **Complete-lines only + atomic** (tmp+replace, the `_atomic_write`
   shape at `gha_board_watch.py:164-167`) — never a mid-line cut;
   `_load_jsonl`'s corrupt-tail tolerance (`:152-164`) would absorb it,
   but atomicity is the house law.
3. **"Last line wins per reqId"** (`:1477` comment) — the trim keeps the
   newest bytes, so a reqId's newest duplicate line survives; pin it.
4. **Next-leg safety:** the feed map is loaded once per leg (`:1476`); a
   reqId whose only record was trimmed shows as never-enriched, but
   `_recoverable` (`:1512-1516`) requires `needs_enrich` or
   `first_seen == today` — old state rows carry neither ⇒ no refetch
   storm. Verified safe; pin with a test.
5. **Mirror:** the shrunk file flows org→archive via the board_watch
   back-sync (`build_public_mirror.sh:72`, `rsync -a --exclude=config.json
   $DEST/... $SRC/...`) as a content UPDATE — the deletion tripwire
   (protected-class regex `.newposts.jsonl$`, `:675-679`) fires only on
   file DELETIONS, not shrinks. Correct — but never trim archive-side
   independently (it's overwritten by the back-sync anyway).
6. The checkpoint's NEW-count reads unique reqIds over all newposts files
   (`board-watch.yml:179-182`) — trim changes the commit-message numbers
   only (cosmetic).

### P2-11. §1.5.2 industry_sweep byte guard — placement matters

`industry_sweep.py:799` — `out_json.write_text(json.dumps({...}))`: plain,
non-atomic, no guard. The guard belongs on the SERIALIZED string BEFORE
`write_text` (serialize once → refuse at >90MB → else write the same
string): checking after the write leaves the oversized file on disk, which
violates the refuse-to-write doctrine. While there, the write is not
atomic — inconsistent with `_write_atomic` (`role_sweep.py:3342-3345`);
add tmp+replace. Same seam class for the remaining §1.5.2 guards (the
bundle write at `role_sweep.py:3295` is already `_write_atomic` and
row-capped at `:3281-3288` — gtm binds at 20k rows automatically since
the cap is family-generic).

### P2-12. §3 board-watch full round — sound; one config-level fail-loud to pre-validate

6-shard semantics verified: the setup job emits the matrix
(`board-watch.yml:53-66` — empty dispatch input ⇒ `["0".."5"]`, shard
input ⇒ exactly one), per-shard `concurrency: board-watch-{shard}`
(`:78-80`) serializes same-shard retrigger legs while siblings run
parallel; membership = `index % 6` on the POST-TAG-FILTER list
(`gha_board_watch.py:2132-2141`), disjoint by construction;
`_parse_shard` (`:2056-2070`) fail-louds (exit 2) on a malformed spec.
A "full 6-shard round" = one empty-input dispatch; all shards green =
the round. Quarantine-skip (S52) cannot fail-loud on fresh dispatch:
`_quarantined` reads the marker exception-safely (`:2178-2196`, corrupt
marker ⇒ '?-fields note, not a crash), verdict `quarantined` ≠ failed,
and the workflow's fail-loud step fires only on `WATCH_RESULT == failed`
(`board-watch.yml:193-197`). The auto-quarantine writes the marker in-run
at the streak cap (`:2263-2275`). ONE genuine config-level fail-loud:
`_validate_variant_uniqueness` (`:1093-1107`) raises SystemExit at
config-load on duplicate variant claims — with §3 adding ~109 geo_scope
boards, pre-validate config.json before dispatching the round. Also note
the round covers only the daily lane's tag set (`WATCH_SKIP_TAGS`,
`board-watch.yml:134`) — "(1)+(2)+(3)" priorities that live on the li/gj/
ra/cf-tagged lanes need those lanes dispatched too if "full" is meant
literally.

---

# Required-changes checklist (the ship gate)

1. **[P0-1]** Move the gtm cron off Thu 13:00Z (Mon or Fri 13:00Z);
   re-verify the adzuna per-day arithmetic in the workflow comment.
2. **[P0-2]** jd-refetch.yml: `timeout-minutes` 30 → ~45 + stale
   comments/cap math, in the same change as the gtm step.
3. **[P0-3]** Decide `_B4_FAMILIES` membership in the design (recommend:
   gtm joins; optionally split smb_signal onto its own tuple) + a census
   pin asserting it.
4. **[P1-4]** The gtm workflow's FULL_SWEEP + query-window schedule
   literals must reference the GTM cron string (both places), + a
   workflow-literal test pin.
5. **[P1-5]** The three mirror fallback tuples gain gtm (enforced by
   `test_s42_industry.py:484-503` — will go red until fixed).
6. **[P1-6]** FAMILY_META += gtm only AFTER the first gtm sweep + mirror
   round (order-of-work amendment); add the s49 output byte guard +
   atomic write.
7. **[P1-7]** Fix the §2 catch-up math (~2,000 rows/5,400s leg; 2-3 legs
   per family or a bigger budget); keep the fc_relay leg (it is the only
   path for the jooble-403 class); consider chunked cache writes for the
   long spikes.
8. **[P2-8]** Add the gtm census test (zero-other + ≥40/≥40) to the
   design's test list; state the deny-polarity rule (industry-scoped
   denies; never deny `engineer`).
9. §1.5.1/§1.5.2 implementation notes above (trim placement, guard
   placement) folded into the design text.

Everything else — the FAMILIES registry carrying sweep/jd_refetch/mirror/
drift, the glob-driven drift ledger, the jd_refetch state-twin glob, the
20k row cap binding all families, the explorer's dynamic family switcher
— verified sound as designed.

— Review R2, complete.
