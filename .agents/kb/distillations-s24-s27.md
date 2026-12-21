# Per-session distillations S24–S27 (moved verbatim from SKILL.md §27–§30). Origin policy, the non_cn scope, removal mechanics, GHA daily-chain lessons.

## 27. S24 distillations — sanctions policy, the origin bar, unreachable boards, search-engine junk

### 27.1 Sanctions screening is a sweep, not a checklist (the SOP amendment to §26)
The sanctioned set is NOT the flagged-obvious list. The S24 sweep
found 21 sanctioned companies where the flagged set was 12: the
cross-check against master lists caught New H3C (Entity-Listed via
"New H3C Semiconductor Technologies"), 4Paradigm (= "Fourth Paradigm",
a census DUPLICATE), Moore Threads/Biren/Inspur (2023-2025 additions
post-dating common knowledge). The protocol: (1) verify every flagged
candidate individually (sanctionschecklist.com + sanctions-finder +
federalregister.gov — all reachable via kit search); (2) run 2-3
master-list queries and cross-reference the WHOLE census; (3) dedupe
census aliases (CloudWalk ×2, 4Paradigm/Fourth-Paradigm,
Curacloud→Keya-Medical rebrand); (4) record per-company evidence
(sanctions_sweep.md) + apply verdicts programmatically
(scripts/s24_apply_sanctions.py — idempotent; new tiers
sanctioned_skip/restricted_watch); (5) verify NOTHING sanctioned was
ever wired (grep the watch config). Boundary class: 1260H/MEU-only
companies (DJI) = restricted_watch — data collection allowed, wiring
needs a user call. Entity List/OFAC = out of scope entirely.

### 27.2 The origin bar for US-inc Chinese-founder companies
"Chinese founders" is NOT the test — "major mainland-China operations"
is (the user's bar: companies that "likely favor chinese nationals in
US-based roles"). Evidence hierarchy: a China-registered entity with
substance (Dify's 苏州语灵 with Alibaba shareholder; AutoX's
Shenzhen-global-HQ; Akool's 3 Shanghai entities; Zilliz's 上海赜睿 +
3 offices) beats offices-claims beats news coverage. A systematic
China-remote workforce WITHOUT an entity (MyShell/Creatify via
Zhihu/V2EX hiring rounds) = gray zone, default skip. Census hints can
be WRONG — Sonauto's founders turned out to be two Cornell Americans
(flag corrected); verify founders before adjudicating origin.

### 27.3 Network-class LIST failures ≠ contract failures (unreachable)
Run 36872298267: ONE blacksesame ConnectTimeout failed a 76-complete
83-board run. The taxonomy that matters: (a) HTTP verdicts (404/406/
5xx) = the server ANSWERED — hard-fail (the renamed-board trap);
(b) parse-level empties (200 with 0 rows) = hard-fail (silent-empty
guard); (c) network-class exceptions (timeout/reset/DNS/TLS) on
DECLARED boards = egress_blocked (S18); (d) network-class exceptions
on UNDECLARED boards = 'unreachable' (S24): loud alerts.log, state
untouched (a network failure writes NO state — no silent-empty risk),
unreach_streak with 14-leg cap → failed (a dead board never runs
green forever). One transient NEVER reds a daily run. Pins:
test_s24_unreachable_classification.py.

### 27.4 Search-engine junk is a first-class failure mode (Bing class)
From Alibaba-HK egress: DDG = TCP-dead; Bing = 200 + REAL title echo
+ UNRELATED results ("Ulta Stuart FL" for a Zhipu query). Gates, in
the order they pay off: (1) persistent circuit breaker
(engine_health.json — dead engines stop burning 3×45s); (2) unwrap
Bing /ck/a redirects (&u=a1<urlsafe-b64>); (3) parse b_algo li blocks
with <p> snippets; (4) RELEVANCE GATE — reject a SERP whose results
share neither the longest query term NOR 2 distinct terms (a single
generic term like "list" passes — require longest-or-2); (5) the
FLEET FALLBACK — POST the DDG scrape to the Netlify US-Ohio workers
(733ms, real results). Also: never cache empty results at the long
TTL (10-min negative cache). All live in scripts/s20_kit_search.mjs.

### 27.5 WAF 403 ≠ auth 401 — classify push failures before blaming infra
GitLab push failures from this sandbox are TWO layers: the WAF 403
("Blocked - GitLab" HTML — ~40% of requests, patient-retry-curable)
AND the genuine pass-through 401 (GitLab's own "token was incorrect,
expired, or improperly scoped" — curable ONLY by re-minting). Test
both separately before concluding: hit /info/refs?service=git-receive-pack
with curl in a loop and read the BODY (server text = real verdict;
HTML block page = WAF). The retry daemon (scripts/gitlab_retry_daemon.py)
grinds the transient layer; it cannot cure a dead PAT. Same discipline
for any "flaky remote": classify, then act.

## 28. S25 distillations — the loosened-bar census, remote-OK rows, probe-wave plumbing

### 28.1 Census sub-agents MUST write incrementally — the timeout math
5 census sub-agents dispatched in parallel; 2 timed out mid-run ("context
deadline exceeded" — the result never returns). The files survived
BECAUSE the brief mandated incremental JSONL saves every ~15 records
(SKILL §26.1 already said this — S25 proves it again: 32+45 partial
records were recoverable, zero lost work). Continuation agents with
"here's what's already in the file, append only" briefs finished the
segments. Never dispatch a census agent without the incremental-write
clause + never let it rewrite existing lines (append-only; the
orchestrator patches ats_hint surgically).

### 28.2 The config-level wire: census ats_hint probes ARE the discovery
When a sub-agent PROBES a board (HTTP 200 + parseable jobs), the
ats_hint it records (e.g. "ashby:airwallex") converts directly into a
watch-config entry if the adapter class exists. S25 wired 33 boards
with ZERO custom adapters this way. The workflow: census agent probes
→ queue wire_now → config entry (label/board/company/li_variants/
slice_locations; NO time_type on site specs) → h1b needle → chain →
mirror. Custom-adapter engineering is only for boards WITHOUT an
existing class (the S26 RE wave: SmartRecruiters/iCIMS/Trakstar/
MokaHR/Paycom).

### 28.3 h1bdata.info is the LCA-needle oracle — with homonym traps
Before adding an h1b needle, query `h1bdata.info/index.php?em={q}`
(parse the first <td> of each <tr>) — it returns the EXACT legal
employer strings + filing counts. DOL raw names differ from brands
(FIREWORKSAI INC not "Fireworks AI"; TOGETHER COMPUTER INC not
"Together AI"; WEEE! INC). Single-brand needles must exclude
homonyms: "FIREWORKS" alone also matches FIREWORKS GALLERIES LLC;
"COGNITION" matches COGNITION FINANCIAL; "SUNDAY" matches SUNDAY APP
INC PBC; "PIKA" matches PIKACARD/PIKA INTERNATIONAL. Zero-LCA
companies (pika) still get the needle — honest-0 banding.

### 28.4 The probe-wave plumbing trio (all three failed in sequence)
A NEW census dir breaks the GHA sector-probe in three compounding
ways, each of which S25 hit live: (1) **ENOENT** — fresh checkouts
lack probe/ (s23 had it committed; s25 didn't) → mkdirSync recursive
BEFORE writes; (2) **evidence-eating checkpoint** — the checkpoint's
rm-then-restore dance STAGES DELETIONS when the leg produced nothing
→ guard: only restore when /tmp state exists; (3) **drain deadlock** —
`list.slice(0, limit)` + `--retry` re-probes the same first-N failed
records forever (the queue never advances) → slice over UNRESOLVED
records (exists+good → skip; exists+failed+older-than-20h → retry;
else probe) and log the unresolved count. Symptom to remember: "N of
M un-probed" stays constant across legs while checkpoints commit.

### 28.5 Evidence flows ONE direction: GHA → archive
Local probe writes into a census probe/ dir FIGHT the GHA checkpoint
(the mirror's forward rsync pushes local evidence; the next GHA
checkpoint's working-tree state then deletes it — 2 files lost, then
self-healed by the retry-gate). Rule: never probe locally into a
census the GHA wave owns; probe into /tmp or a scratch dir if needed.

### 28.6 Feishu big boards = the watch-drain class (chains red on day 1
is CORRECT)
An 850-job feishu board pages 10/req with politeness sleeps and rate
backoffs — one chain run cannot complete it (fail-safe INCOMPLETE,
rc=1, no CSV). The daily watch drains these over days (the S24
insta360/liauto/hesai precedent: all green by day 3). Do NOT retry
loops in-session; wire them, let the watch work, ship rows on the
next bundle. US rows already LIST (27/8/2/7 on the four S25 boards)
but finish ships only complete lists.

### 28.7 Remote-OK rows: only the row's OWN evidence, opt-in per watch
D-S25-2 ("any remote-ok role is basically US-based") implemented as a
per-watch `include_remote: true` flag threaded config→driver→dispatch
→adapter→CLI→chain. Each adapter keeps a row ONLY when its OWN field
says remote (lever workplaceType='remote' / ashby workplaceType /
workable telecommuting / greenhouse location-text 'Remote') — never
inferred from absence of location. Adapters without a remote signal
ignore the flag (_ADAPTER_ACCEPTS_REMOTE registry). meta.kept_remote
counts the saves (honest logging). Pins: test_s25_remote_ok.py.

### 28.8 The one-of-many cofounder class goes to origin_review, never auto-wired
The loose bar's slippery slope: Databricks/Scale AI/Notion have a
Chinese-descent cofounder among non-Chinese cofounders (or US-born).
These are NOT the user's target class (Chinese-founder-led companies
that favor Chinese nationals in US roles) — but they also aren't
clearly OUT. The S24 convention holds: surface them in origin_review
with an honest note; the user decides. Wire only Chinese-founder-LED
companies (majority-Chinese founding team or Chinese lead founder).

---

# §29 — GHA workflow YAML + daily-pipeline lessons (S26)

**When this applies:** writing or debugging GitHub Actions workflows
(any repo), and any "daily refresh" pipeline built on GHA schedules.

1. **A YAML block scalar (`run: |`) can NEVER dedent mid-script.**
   A multi-line `python3 -c "..."` whose continuation lines start at
   column 1 silently ends the block → the workflow file fails to
   parse → GitHub creates a red run named after the FILE PATH with
   event "push" on the very next push. Symptom: `runs list` shows
   `.github/workflows/foo.yml … failure … push` with no jobs inside.
   Fix: keep inline python SINGLE-LINE (semicolons), or write a real
   script file into scripts/ and call it.
2. **Validate locally before pushing:** `python3 -c "import yaml;
   yaml.safe_load(open(f))"` for every touched workflow file. 30
   seconds, saves a live red run.
3. **Any workflow step that runs git commands needs
   `actions/checkout@v4` first.** "fatal: not in a git directory"
   (exit 128) otherwise. Checkout-less steps are fine for pure
   curl/python.
4. **Relative-path joins on glob'd Path objects DOUBLE the path**:
   `(out/"desc") / glob_result` where the glob result is already
   `out/desc/x.json` (relative) yields `out/desc/out/desc/x.json`.
   Only fires with a RELATIVE `--out` (absolute default paths mask
   it). Iterate the glob directly: `sum(f.stat().st_size for f in
   (out/"desc").glob("*.json"))`.
5. **GHA schedules systematically run 5–7h late at 06:45Z** (observed
   every day for 3 weeks; GitHub advises off-peak odd minutes — it
   still delays). Design consequence: a single daily cron is NOT a
   daily guarantee. The watchdog pattern (this repo's
   refresh-watchdog.yml): two off-peak slots, morning = "no success
   in 30h" (yesterday's late run shouldn't trigger), evening = "no
   successful/active run TODAY" (a failed red run is NOT coverage),
   mode chosen by the ACTUAL UTC hour at execution (delayed slots
   still land in the right mode), plus a committed heartbeat ledger.
6. **The mirror forward-rsync (--delete) deletes ANY org-side file
   the archive lacks.** Every artifact class the GHA runtime commits
   needs its own org→archive back-sync block BEFORE the forward sync
   (watch state, LCA extracts, board CSVs, ui bundle, watchdog
   ledger, probe evidence — each one was a live deletion bug at some
   point). When adding a new GHA-committed artifact, add the
   back-sync block in the same commit.
7. **A checkpoint step's `git reset --hard origin/main` throws away
   UNCOMMITTED work — including work written by EARLIER steps of the
   same job.** The rescue-to-/tmp-then-re-apply-after-reset pattern
   (board-watch's /tmp/watch_state, the watchdog's /tmp/heartbeat_new)
   is mandatory for anything written before the commit loop.
8. **State trusts must be gated by the row's OWN country evidence.**
   A board list filtered by `include_remote` (or a seed-imported
   board_dump list) carries foreign rows; "the watch state says it's
   a member" is not US-eligibility. Gate exports on the last feed
   record's explicit country: unclassified stays (fail-open for
   DATA), explicit-foreign drops.
9. **Idempotency trick for daily exports:** stamping
   `dumpDate = date.today()` on every row makes a same-day re-run
   byte-identical → the chained dispatch + the safety slot can both
   fire without double commits (`git diff --cached --quiet` no-ops).
10. **Atomic CSV writes are cheap insurance:** tmp file + `os.replace`
    — a timed-out/killed runner can never leave a truncated CSV for
    an `if: always()` checkpoint to rescue-and-commit.
11. **The U+2028 JSONL gotcha has a test-side twin:** `str.splitlines()`
    splits on U+2028/U+2029 — JSONL readers must split ONLY on `\n`
    (python's `path.read_text().split("\n")`), or rows silently
    vanish/multiply.
12. **Read a workflow's dispatch-ability from the run list**: a run
    named after the file path with event `push` = parse failure;
    empty jobs + "Set up job" only = git-ops without checkout; step
    exit 128 = git in a non-repo. Diagnose from the jobs API's step
    conclusions before reading logs.

## 30. S27 distillations — origin criteria as CODE, the non_cn scope, removal mechanics, homonym traps

1. **User criteria drift is a CONTRACT change, not a re-run.** When the
   user re-tightens/re-loosens the bar (S24 major-ops → S25
   founder-evidence → S27 china-based/owned/operated), the roster
   change must be: (a) evidence-cited per company (sub-agent research
   files, live URLs), (b) scripted + idempotent (`--apply` gate), (c)
   recorded in a verdict ledger + surgical census annotations, (d)
   REVERSIBLE (state files + LCA extracts stay archived; only config +
   CSVs go). Never hand-edit 20 config entries — the script IS the
   audit trail.
2. **"Chinese-descent founders" ≠ "Chinese-operated"** — and the
   distinction is CURRENT-state evidence, not founding story: HeyGen
   deregistered its Shenzhen entity 2023-12 (founder-descent only →
   OUT); Weee! runs a 251-employee WFOE via @sayweee.com (china_ops →
   IN); PlusAI SOLD its China ops to 满帮 2025-07 (moved OUT). Verify
   entity status on qcc/aiqicha + SEC 20-F voting-power tables — a
   deregistered entity + a PE acquisition are both OUT-signals that
   founder lore hides.
3. **The enrichment seam is where row-level evidence dies.** The
   watch's newposts records only carried what the enrich step copied —
   `remoteType`/`telecommuting` were dropped, so the exporter's gate
   (which reads them) silently contradicted the collector. LESSON:
   every new row-level field must be pinned END-TO-END (collection →
   feed record → exporter gate), or the two ends drift with tests
   passing on fabricated fixtures (the fixture wrote remoteFlag; the
   seam never did).
4. **Removal needs membership-aware syncs.** Deleting an artifact
   (CSV/state) does not survive an org→archive back-sync: the runtime
   copy resurrects it, the forward rsync re-ships it, the bundle keeps
   the ghost. ANY back-sync step must filter by config membership
   (prune org-side non-member files BEFORE copying). Symptom to watch
   for: file counts growing after a removal + "bundle − CSV delta ≠ 0".
5. **Auto-extracted wire specs are homonym minefields.** The probe's
   URL→org regex grabs plausible-but-wrong orgs: pokemoncareers for
   Minisforum, databento for Databend, aptura (medical-AI) for
   Aputure, cubic (Cubic Corp) for Anycubic, lifetime (Lifetime
   Products) for LiTime, cobot (robotics) for Cobo. NEVER wire on URL
   evidence alone — one live list_board call showing 3 titles +
   locations kills 90% of these (the titles/locations expose the real
   employer instantly).
6. **The shared-module predicate pattern scales geo semantics.** One
   `_text_is_cn_sited(text)` helper + per-adapter thin wrappers (each
   consults ITS OWN structured country field first, text fallback
   second) beats 4 bespoke filters. But keep the evidence hierarchy
   per-adapter EXPLICIT (structured code > E2 text > offices) — and
   offices are COMPANY-global, not row evidence (only consult them in
   the null-E2 case, mirroring the ladder's fallback rule).
7. **Token-level country matching needs case-sensitive 2-letter rules
   + whole-token short keys.** 'us' as substring matches 'Kyushu';
   'CA' matches Canada (Toronto, CA) when lowercased; 'u.s.' dies
   unless the tokenizer keeps dots. The greenhouse rung-3 conventions
   (isupper() 2-letter, full names lowercase, whole-token short keys)
   are the accumulated answers — reuse them, don't relearn.
8. **Bundle display facets need one canonicalizer.** The country
   column arrives as 'United States of America' (workday descriptors),
   'united states' (feed fields), 'US' (codes), 'Singapore' vs
   'singapore'. Normalize at the bundle-builder boundary (one
   norm_country) — normalizing at every producer multiplies the
   dialects you must chase.
9. **A backlog-classified watch run does NOT chain the export** (the
   drain design defers to the next leg + the safety slot). After a
   mid-day config change, manually dispatch csv-export — the state is
   already fresh; idempotency makes it free.
10. **GitLab 401s: check the PAT transcription FIRST.** The "genuine
    401" (S24-S26) was an Ej→Oj typo in the stored remote URL; the
    server's 401 text was genuine-looking. Two-remote redundancy
    works once the token is byte-identical — WAF 403s remain
    probabilistic (retry, don't diagnose).
