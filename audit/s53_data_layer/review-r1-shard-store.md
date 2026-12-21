# Review R1 — DESIGN-S53 shard store (adversarial peer review)

Reviewer: data-infra peer review, session S53. Scope: DESIGN-S53.md (§1
S53-A store, §1.4 migration, §1.5 Class-B) against the live code.
Every claim re-verified in the repo; measurements run on the real
`ingest/data/roles/jd_cache.jsonl` (74.4MB, 22,675 rows, this sandbox
copy 2026-12-16).

**Verdict: SHIP-WITH-CHANGES.** The architecture is sound and
data-validated: crc32%8 is uniform on the real key space (1.051
max/min by keys, 1.030 by bytes), keys never move shards, per-shard
eviction is a faithful restriction of the existing global policy, and
the union-merge mirror semantics are the right healing primitive. The
blockers are all in the *wiring the design leaves unspecified* — and
three of them are exactly the repo's recurring failure classes (S35,
F6, S52).

---

## P0 — blockers (fix the design text before implementation)

### P0-1. The PYJD back-sync handler dies in steady state → org shard rows silently wiped by the forward rsync (S35-class, deterministic)

The design's consumer table (DESIGN-S53.md:82) re-specifies the PYJD
*semantics* ("load org (shards+legacy) ∪ archive (shards+legacy), write
shards archive-side") but never states the new **trigger** or the
**git-add pathspec**. The live handler:

- trigger: `if [ -e "$DEST/ingest/data/roles/jd_cache.jsonl" ]`
  (scripts/build_public_mirror.sh:256)
- commit: `git add ingest/data/roles/jd_cache.jsonl`
  (scripts/build_public_mirror.sh:297)
- forward rsync: no exclude for the shard dir
  (scripts/build_public_mirror.sh:582-600)

After the migration deletes the org monolith (DESIGN-S53.md:95-96),
the trigger is false from the **second** mirror round onward: no
handler runs, nothing back-syncs `ingest/data/roles/jd_cache.d/`
org→archive, and the forward rsync then ships the archive's *stale*
shards over the org's *fresh* ones every round. Org-side rows are lost
as a **content clobber** — zero deletions staged, so the deletion
tripwire (build_public_mirror.sh:677-684, which counts `D` status
entries only) is structurally blind to it. This is the 11th S35-class
incident, armed by the design itself; the repo's own standing rule is
"the handler must exist in the SAME change as the path"
(build_public_mirror.sh:301-305, the industry-handler comment).

**Fix (concrete, small):** trigger becomes
`[ -d "$DEST/ingest/data/roles/jd_cache.d" ] || [ -e "$DEST/ingest/data/roles/jd_cache.jsonl" ]`;
the commit adds `ingest/data/roles/jd_cache.d` (plus the legacy file
while it exists). Write both into the design's §1.3 PYJD row and §1.4
step 2.

### P0-2. jd-refetch.yml's checkpoint loop cannot roundtrip shard files — first post-migration leg loses its rows, red every leg

The design row says only "checkpoint FILES += the 8 shard paths
(legacy path stays existence-guarded)" (DESIGN-S53.md:83). The live
Checkpoint step:

- `mkdir -p /tmp/jd_state/ingest/data/roles`
  (.github/workflows/jd-refetch.yml:167) — creates the *legacy*
  parent only;
- rescue loop: `cp "$f" "/tmp/jd_state/$f"` under `set -e`
  (jd-refetch.yml:166, 172-174).

For `f=ingest/data/roles/jd_cache.d/shard-0.jsonl` the target
directory `/tmp/jd_state/ingest/data/roles/jd_cache.d` does not exist →
`cp` exits non-zero → `set -e` kills the step → the leg's fetched rows
are never rescued or committed, and the lane is red **every leg** post-
migration (the 2026-11-07 five-week lane death is the precedent for a
dead checkpoint — jd_refetch.py:33-36 documents the class).

The role-sweep lane already solved this exact shape: per-path
`mkdir -p "/tmp/sweep_state/$(dirname $p)"` before the copy
(.github/workflows/role-sweep-pm.yml:127).

**Fix:** `mkdir -p "/tmp/jd_state/$(dirname "$f")"` inside the rescue
loop (or one extra `mkdir -p /tmp/jd_state/ingest/data/roles/jd_cache.d`).
Note the copy-back side is fine: after `git reset --hard origin/main`
(jd-refetch.yml:180-185) the repo-side parent exists whenever
origin/main carries the shards, which the one-commit migration law
guarantees (DESIGN-S53.md:98-102).

### P0-3. "Fail-loudly per shard" permits a partial 7-of-8 commit — green lane, 1/8 of rows lost

DESIGN-S53.md:66-68. If a hard refusal on one shard is *localized* to
that shard, the other seven are written and the lane can exit 0: the
refusing shard's new rows are silently dropped while the rest commit.
The existing monolith semantics are all-or-nothing — the guard raises
*before* any bytes are written (scripts/jd_refetch.py:445-450; the tmp
write at :451-455 happens only after the guard passes).

**Fix:** specify that any shard crossing the hard bar aborts the
ENTIRE write_map (non-zero exit, no shard written), preserving the
fail-loudly law of jd_refetch.py:445-450.

---

## P1 — must-fix in the design text (S52-hermeticity / migration-window classes)

### P1-4. The store API's default-arg path capture is the S52 hermeticity trap, literally encoded in the design

DESIGN-S53.md:61-62:

```
def load_map(cache_dir=CACHE_DIR) -> dict[str, dict]
def write_map(m, cache_dir=CACHE_DIR) -> None
```

Python binds default args **at def time**. If `_set_family`
(scripts/jd_refetch.py:86-130 — which today rebinds CACHE at :105
precisely so the dir follows REPO) rebinds a store-level `CACHE_DIR`
global, the *defaults* stay pinned to the import-time value: any
delegation call that omits the argument silently bypasses the rebind.
That is exactly the class that made the s42 tests rewrite the REAL
100MB cache (documented at jd_refetch.py:98-104).

The seams that must keep driving the path (grep-verified in tests):

- `jr.CACHE` — ingest/tests/test_s41_jd_refetch.py:428;
  ingest/tests/test_s42_industry.py:389; ingest/tests/
  test_s52_runner_rot.py:88,109,138
- `jr.REPO` — ingest/tests/test_s42_industry.py:357,420
- `rs._JD_CACHE_PATH` + `rs._JD_CACHE` — ingest/tests/
  test_s41_jd_refetch.py:77-78,129-130,155-156,185-186,209-210;
  ingest/tests/test_s49_jd_fill.py:265-266; ingest/tests/
  test_s50_seed_board_skip.py:123-124; ingest/tests/
  test_s42_industry.py:759-760,806-807

**Fix:** `cache_dir=None` resolved *at call time* from the caller's
global (jd_refetch.CACHE / role_sweep._JD_CACHE_PATH); the role_sweep
wrapper must derive the shard dir from `_JD_CACHE_PATH`
(`_JD_CACHE_PATH.parent / "jd_cache.d"`) — the monkeypatched seam at
role_sweep.py:57 — never from jd_store's own `__file__`-derived
constant. Additionally: **jd_store.load_map must be stateless** (no
internal memo) — role_sweep's `_JD_CACHE` (role_sweep.py:58, 71-94)
stays the *only* memo, or `monkeypatch.setattr(rs, "_JD_CACHE", {})`
stops resetting anything and tests cross-contaminate silently. While
touching the loader docstring, fix its drift: role_sweep.py:72 claims
"tests reset via reload" but the live convention is
`monkeypatch.setattr`. (industry_sweep rides the same seam — one call
at scripts/industry_sweep.py:629; no change there, as the design says.)

### P1-5. The legacy fallback predicate ("shard dir absent") is too weak — an interrupted migration becomes a silent, *permanent* partial read

DESIGN-S53.md:69-71: "load_map reads shards; if the shard dir is
absent but the legacy monolith exists, reads the monolith." Consider
migrate() interrupted midway (3 of 8 shards written, monolith still
present — Ctrl-C, sandbox timeout, disk full): the dir *exists*, so
load_map returns a 3/8 map; a jd_refetch leg then runs on it and
`_write_cache`/write_map persists that map into **all 8 shards**
(jd_refetch.py:396-455 writes the whole map). The other 5/8 of the
rows now live only in the lingering monolith — which every subsequent
reader ignores forever.

**Fix:** union semantics at load — whenever the legacy file exists,
union-merge it into the shard map (newest `fetched_at` wins — the
exact PYJD loader shape at build_public_mirror.sh:262-277); optionally
fail loud if the shard dir exists with fewer than 8 shard files and no
legacy is present. Cost: one extra file parse, and only during the
transient migration window (the legacy file is deleted by the round
that completes the migration).

### P1-6. The deletion tripwire must grow the shard files as a protected class

build_public_mirror.sh:679 protects
`\.(state\.jsonl|newposts\.jsonl|export\.json|quarantine\.json)$`
only. DESIGN-S53.md:94-95 notes the regex doesn't match
`jd_cache.jsonl` as if that were fine — for the *intended* one-time
org-monolith deletion it is (1 deletion, under the 20-file bar at
build_public_mirror.sh:681). But the 8 shard files are **never
legitimately deletable**: any mirror round in which the archive side
fails to carry them (broken PYJD commit path, a missed `git add` of
the dir — the second half of P0-1) stages 8-9 deletions — under the
20-file bar *and* outside the protected class → the round pushes a
cache-less org silently.

**Fix:** add `|jd_cache\.d/shard-\d+\.jsonl` to the protected class.
Leave the monolith unprotected: org-monolith loss is recoverable from
the archive (the residence), shard loss with an archive that lacks
them is not.

### P1-7. The "complete list, grep-verified" consumer table (DESIGN-S53.md:73) misses the S51 spike scripts

`scripts/s51_spike_launch.py` and `scripts/s51_jd_spike.py` call the
jr seams directly — `jr._load_cache_map` (s51_spike_launch.py:141),
`jr._write_cache` (s51_spike_launch.py:182) — so they inherit the
store rewiring automatically, *but* the supervisor's checkpoint
hardcodes `git add ingest/data/roles/jd_cache.jsonl`
(s51_spike_launch.py:202-206, return codes ignored) → post-migration
that pathspec matches nothing and the checkpoint silently no-ops,
stranding merged rows in an uncommitted worktree. The spike is stopped
(STOP flag present in ingest/data/roles/jd_spike/) but the dir itself
(2.1MB of todo/work files) is committed inside the same roles/ tree.

**Fix:** retire the spike pair alongside s52_compact_jd_cache.py
(DESIGN-S53.md:81 retires only the compactor), or fix its git-add
pathspec; and note the jd_spike dir for a separate cleanup decision.

---

## P2 — fix before or at implementation

### P2-8. The newposts rolling trim must inherit the S13 split discipline and the atomic-write doctrine

DESIGN-S53.md:106-108 says "file > 24MB ⇒ keep the newest ~20MB of
complete lines" with no split discipline. `_load_jsonl` deliberately
uses `split("\n")`, **not** `splitlines()`, because U+2028/U+2029
inside CJK JSON strings are legal JSON and `splitlines()` shreds the
records (scripts/gha_board_watch.py:160-162). A trim implemented with
`readlines()`/`splitlines()` re-arms that bug on a 20MB rewrite.
Requirements to write into the design:

- split on `"\n"` only (the S13 law, gha_board_watch.py:160-162);
- rewrite via tmp+replace — the `_atomic_write` pattern
  (gha_board_watch.py:173-176);
- a torn tail line (crash mid-`_append_jsonl`, tolerated at reads by
  gha_board_watch.py:166-169) must not be counted as a complete line;
- placement: after `_append_jsonl` is right — the main append is
  gha_board_watch.py:1677, with two more growth sites (:1559 healed
  backlog, :1754 updates) — one trim at the end of the label's run
  covers all three.

Also: `{label}.reposts.jsonl` is append-only and unbounded
(gha_board_watch.py:1704) and is absent from the wall inventory —
either add it to the trim or to the inventory (slow growth, but
forever). And the "CSV exports are the permanent record" claim
(DESIGN-S53.md:108) needs a verification pin: the org→archive
back-sync is `rsync -a` (build_public_mirror.sh:70), so the trimmed
(newer-mtime) org file *replaces* the archive's longer copy — the
JSONL history is gone on **both** sides after the first mirror round;
confirm the CSV export actually covers the trimmed fields before
enabling.

### P2-9. The F6 checkpoint copy-back window — cheap to close now; state it

The checkpoint is still blind-overwrite: fetch → `git reset --hard
origin/main` → copy-back (jd-refetch.yml:178-185). A mid-leg mirror
push (mirror-ship.yml:39-40 runs 03:23Z/15:37Z; jd-refetch runs 14:15Z
plus up to 6 retriggered runs/day, jd-refetch.yml:46 — the 15:37Z
mirror round can land inside a retriggered leg) is clobbered by the
copy-back. Today this is self-healing *only because* the archive is
the residence and the next PYJD union re-merges — which makes the
healing entirely dependent on P0-1 being fixed. With shards it is now
cheap to make the copy-back a **per-shard union-merge** (keys never
move shards) instead of blind `cp`. At minimum the design must state
the window and its dependency on the PYJD handler.

### P2-10. Byte-guard numbers and placement pins

- DESIGN-S53.md:109: "fail-loudly at > 90MB, the 97%-of-wall
  doctrine" — 90MB is 90% of the wall, not 97%; the S52 guard is 97MB
  (jd_refetch.py:180-182). Pick one number and say which.
- The listed sites are real and unguarded today: industry_sweep.py
  writes `out_json.write_text(...)` with no guard
  (scripts/industry_sweep.py:798-799); the bundle write with its row
  cap is scripts/role_sweep.py:3281-3295; gha_board_watch's state/
  detail writes go through `_atomic_write` (gha_board_watch.py:991,
  1009, 1021, 1060, 1072, 1249, 1268, 1281, 1869, 1933, 2010);
  build_ui_bundle.py:347-368 and s49_build_ui_roles.py:106 are the UI
  writers.
- For **regen** files (industry JSONs), a hard refuse bricks the lane
  with *no* artifact at all; the row-cap doctrine (S52-D shape,
  role_sweep.py:3281-3289) is the primary bound, the byte guard the
  backstop — the design should say which artifact gets which.

---

## P3 — validated, no change required (evidence ledger)

1. **Shard function — measured on the real key space.** crc32%8 over
   the 22,675 unique keys:
   `{0:2840, 1:2770, 2:2830, 3:2910, 4:2792, 5:2859, 6:2840, 7:2834}`
   (max/min 1.051); per-shard bytes 8.7-8.9MB (spread 1.030).
   Python 3 `zlib.crc32` returns an unsigned value on all platforms
   (the signedness hazard is a Python-2 relic); the org lane pins
   3.12 (jd-refetch.yml:75). Determinism pre/post migration holds
   trivially (same key string → same crc → same shard). **Pin it:**
   a test with a fixed key→shard table so any future change of N or
   hash function is caught loudly.
2. **Key semantics — no cross-shard hazard in the real data.** 0 URLs
   appear under more than one source (a "same job in two shards"
   case is theoretical; and by design two entries for one URL under
   different sources is the existing monolith semantics — the consult
   contract is `source|url`, role_sweep.py:67-68). 0 URLs contain a
   literal `|` (no key ambiguity). Cache integrity: 22,675 unique
   keys, 0 dupes, 0 unparseable lines, 0 descs >4200 chars (the S52
   compaction verified on disk), file ends with a newline.
3. **Per-shard eviction is sound.** Oldest-`fetched_at` within shard,
   a faithful restriction of the global policy
   (jd_refetch.py:422-444) to the shard; the "at least one row
   survives" clause (jd_refetch.py:434) must be kept in the port.
   Because keys cannot move shards, a mid-write cross-shard torn read
   (8 sequential tmp+replace) is per-key consistent: each key is read
   old-or-new, never duplicated or missed.
4. **git attributes / push size — verified clean.** No `.gitattributes`
   exists (file absent; `git check-attr -a` on the monolith returns
   nothing) — no gzip/LFS/filter for .jsonl. The migration commit adds
   8 blobs of ~8.8MB each (under the 100MB per-blob wall); every
   later leg commits small deltas of sorted JSONL (write_map is a full
   sorted rewrite, jd_refetch.py:417-418, 451-455); the 74MB monolith
   blob stays in history — one-time. Pack is 933MB today
   (`git count-objects -vH`); the one-time +~70MB blob set is within
   normal bounds.
5. **Migration order is correct as sequenced.** PYJD
   (build_public_mirror.sh:256-300) runs before the forward rsync
   (:582), so the org monolith is union-merged *before* any deletion;
   org rows fetched between the archive migration snapshot and the
   mirror round are recovered by the union (:278-295). The remaining
   org-loss window — an old-code jd-refetch leg mid-flight during the
   migration round re-creates the monolith via the checkpoint
   copy-back (jd-refetch.yml:181-185) — heals next round *only if*
   PYJD reads org legacy as well as org shards, which the design says
   (DESIGN-S53.md:82) and P1-5's union rule makes structural. Same
   reasoning for the archive side: PYJD must read archive
   (shards+legacy) too, per DESIGN-S53.md:82.
6. **role_sweep / industry_sweep readers.** One loader, one memo:
   role_sweep.py:71-94, consulted at :2487 (seed admission) and
   :2649-2658 (desc upgrade); industry_sweep calls the same seam once
   per run (scripts/industry_sweep.py:629). The s49 patcher reads the
   same seam (scripts/s49_jd_cache_patch.py:43); s49_corpus_to_cache
   writes through the jr seam (scripts/s49_corpus_to_cache.py:145,
   :154) — both auto-covered if jd_refetch keeps
   `_load_cache_map`/`_write_cache` names delegating with an
   injected dir (P1-4).
7. **Mirror timing / F6 overlap.** mirror-ship runs 03:23Z/15:37Z
   (mirror-ship.yml:39-40) vs jd-refetch 14:15Z + retrigger cap 6/day
   (jd-refetch.yml:46, 140-161): overlap windows exist — see P2-9.
   The mirror's own pushes are FF-only with loud failure
   (build_public_mirror.sh:685-698; mirror-ship.yml:130-140) — the
   pre-existing doctrine holds.
8. **S53-B catch-up spikes.** The nohup'd 5,400s local spike writes
   the archive worktree while the mirror reads its own `--depth 1`
   clone (mirror-ship.yml:88-91) — no torn read; but the spike's final
   push must tolerate non-FF (mirror archive push fails loudly on
   mid-round advances). The S51 supervisor's soft-reset-retry
   (s51_spike_launch.py:217-223) is the pattern to reuse — state it
   in the design.

---

## Answers to the eight review questions (compact)

1. **Shard fn:** uniform on real keys (P3-1); Py3 unsigned — stable;
   migration-deterministic. Pin a fixed key→shard test. No change to
   the choice.
2. **Migration sequence:** order is correct (P3-5); the losses are not
   in the sequence but in the *unspecified wiring*: PYJD trigger death
   (P0-1), interrupted-migration partial reads (P1-5), and the
   old-code-leg window that heals only via org-legacy-aware PYJD
   (P3-5).
3. **Per-shard guards:** eviction semantics correct (P3-3); same-URL-
   different-source never occurs in the real data and is by-design
   anyway (P3-2); the all-or-nothing hard refusal must be specified
   (P0-3).
4. **Checkpoint FILES:** broken as specified — no mkdir for
   `/tmp/jd_state/ingest/data/roles/jd_cache.d` → `cp` fails under
   `set -e` → every post-migration leg loses its rows (P0-2). Fix is
   the role-sweep-pm.yml:127 pattern.
5. **Legacy fallback:** "dir absent" is too weak; union the legacy
   whenever it exists (P1-5). Double-read cost is transient-only.
6. **role_sweep loader:** memo + seam must stay `role_sweep._JD_CACHE`
   / `_JD_CACHE_PATH`; jd_store must be stateless; default-arg capture
   of CACHE_DIR is the S52 trap (P1-4).
7. **git/attributes:** no .gitattributes, no filters (P3-4); new
   commits are 8 small blobs + deltas; the 74MB monolith blob is
   one-time history — confirmed safe.
8. **newposts trim / byte guards:** placement after append is right;
   the trim must use the S13 `split("\n")` discipline + atomic
   replace; reposts.jsonl is unbounded and uncovered; the guard
   numbers are inconsistent (90MB vs 97%) (P2-8, P2-10).

---

## Next actions

1. Amend DESIGN-S53.md §1.3/§1.4 with: the PYJD trigger + git-add
   pathspec (P0-1); the checkpoint mkdir (P0-2); all-or-nothing hard
   refusal (P0-3).
2. Amend §1.2 API: no default-arg path capture; stateless `load_map`;
   caller-injected dirs; the seam-preservation list (P1-4); union
   fallback rule (P1-5).
3. Amend the tripwire protected class (P1-6); retire/fix the s51 pair
   (P1-7); add the S13/atomic-write requirements to §1.5 (P2-8); state
   the F6 window + union copy-back option (P2-9); reconcile guard
   numbers (P2-10).
4. Implement, then run the §1.6 gauntlet — the dispatched org leg is
   the designed tripwire for P0-2 (it fails loudly on the first leg if
   the fix slips), and the mirror-round union-merge log line
   (build_public_mirror.sh:294-295) is the designed tripwire for P0-1:
   assert it prints a merged-row count on the first TWO rounds after
   migration, not just the first.
