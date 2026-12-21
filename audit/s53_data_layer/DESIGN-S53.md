# DESIGN-S53 — the never-100MB data layer + the GTM family

> Session S53 (2026-12-16). Owner directive: "compacting may be just a
> temp workaround, may need to fundamentally change how we store these
> data (shard it, etc.) so it won't ever cause 100MB limit. same on any
> artifacts that are subject to reaching this 100mb-cap and address all
> these accordingly (and ensure all e2e data validation all pass still
> after these data refactoring)." + the one-time catch-up + the
> collection refresh priorities + a new GTM role-based wild-cast lane.

## 0. The wall inventory (measured 2026-12-16, git-tracked files)

| Artifact | Size | Growth | Wall ETA | Fix class |
|---|---|---|---|---|
| `roles/jd_cache.jsonl` (org) | 57.6MB (was 100.4) | +~13MB/6wk (4.2k cap) | ~4-5 mo | **SHARD** |
| `ui/roles-gen.json` | 93.0MB (archive) | +5MB/mo | ~6 wk (capped 20k → 64MB at next sweep) | row cap SHIPPED (S52-D) |
| `ui/roles-dmm.json` | 40.7MB | rows 3.8k→7.9k in 1wk | ~2-3 mo at current rate | row cap BINDS (S52-D is family-generic) |
| `ui/roles-pm.json` | 29.1MB | slow | years | row cap binds |
| `industry/home_services_us.json` | 33.1MB | regen/week | regen tracks universe | byte guard |
| `board_watch/{label}.newposts.jsonl` | 13.9MB max | append-only, forever | ~1-2 yr (biggest labels) | rolling trim |
| `workday/{label}.details.jsonl` | 19.1MB max | regen per watch leg | tracks board size | byte guard |
| `ui/jobs.json` + `ui/desc/*.json` | 11.6 / 7.4MB max | regen | slow | byte guard |

The two structural classes:
- **Class A — append-only, ever-growing, shared** (jd_cache): shard
  it. Hash-partition the key space into N files; each file carries its
  own three-part guard. Capacity becomes N × ~90MB with NO data loss
  (no eviction until a shard itself crosses the soft bar).
- **Class B — regenerated projections / per-entity outputs** (bundles,
  industry JSONs, newposts logs, workday dumps): bound them at the
  writer with caps (row caps — S52-D generalizes), rolling trims
  (append logs), and fail-loudly byte guards. A regen file cannot
  cross a wall its writer refuses to write.

## 1. S53-A: the shard store (`scripts/jd_store.py`)

### 1.1 Layout

```
ingest/data/roles/jd_cache.d/
  shard-0.jsonl … shard-7.jsonl     (N=8, crc32(key) % 8)
```

- Key = `f"{source}|{url}"` (unchanged — the consult/refetch contract).
- `shard_for(key) = zlib.crc32(key.encode()) % 8`. crc32: stable
  across Pythons/platforms, cheap, ~uniform for URL keys.
- 8 shards × 97MB hard guard = 776MB capacity; observed growth
  (~2.2MB/wk with the 4.2k cap) ⇒ **~6 years of append headroom with
  zero eviction**; the per-shard compaction still exists for the
  pathological case.

### 1.2 The API (one module, every consumer through it)

```python
CACHE_DIR = REPO / "ingest/data/roles/jd_cache.d"
LEGACY    = REPO / "ingest/data/roles/jd_cache.jsonl"   # migration only
MAX_ROW   = 4200          # the A14 store cap (unchanged law)
SOFT_MB, TARGET_MB, HARD_MB = 85, 80, 97   # per SHARD now

def shard_for(key) -> int
def load_map(cache_dir=CACHE_DIR) -> dict[str, dict]     # shards + legacy fallback
def write_map(m, cache_dir=CACHE_DIR) -> None            # per-shard atomic + guards
def migrate(repo) -> None                                  # monolith → shards, verified
```

- `write_map` = per-shard: normalize descs > 4,200, sort rows, atomic
  tmp+replace per shard, per-shard soft-evict(oldest fetched_at)→
  target, hard-refuse. **Fail-loudly per shard.**
- `load_map` reads shards; if the shard dir is absent but the legacy
  monolith exists, reads the monolith (the migration window is
  read-compatible both ways).

### 1.3 Consumer rewiring (the complete list, grep-verified)

| Consumer | Change |
|---|---|
| `scripts/jd_refetch.py` | `_load_cache_map`/`_write_cache`/`CACHE` → store; `_set_family` keeps rebinding (the S52 hermeticity law — the dir follows REPO) |
| `scripts/role_sweep.py` | `_load_jd_cache` guts → `jd_store.load_map()` (module-global memo + reset semantics preserved — industry_sweep calls this seam) |
| `scripts/industry_sweep.py` | no change (rides role_sweep's loader) |
| `scripts/s49_corpus_to_cache.py` | writes via store |
| `scripts/s52_compact_jd_cache.py` | superseded — retired to `archive/tools_retired/` (history preserves it) |
| `build_public_mirror.sh` PYJD handler | shard-aware union-merge: load org (shards+legacy) ∪ archive (shards+legacy), write shards archive-side; legacy monolith deleted when both sides migrated |
| `.github/workflows/jd-refetch.yml` | checkpoint FILES += the 8 shard paths (legacy path stays existence-guarded) |
| tests (s41/s42/s49/s50/s52) | path fixtures → shard dirs; new pins (below) |

### 1.4 Migration (both sides, one ship)

1. Archive: run `jd_store.migrate()` locally — monolith → shards,
   verify (row count + key-set parity + re-read roundtrip), `git rm`
   the monolith.
2. The mirror round: PYJD merges ORG monolith (fresher rows) into the
   archive shards FIRST (union-merge), then the forward rsync ships
   the shards to the org and `--delete`s the org monolith (1 deletion
   — under the tripwire's 20-file bar; the protected-class regex
   doesn't match `jd_cache.jsonl`).
3. Post-ship: the org's next jd-refetch leg runs on shards (verified
   by a dispatched leg).

Migration safety: the runner checks out whatever HEAD ships; the
shard-store code and the shard files land in the SAME commit (one
mirror round — never ship shards without the reader, never the reader
without the shards).

### 1.5 Class-B fixes (the "same on any artifacts" directive)

1. **newposts rolling trim** (gha_board_watch, after `_append_jsonl`):
   file > 24MB ⇒ keep the newest ~20MB of complete lines (the
   daily-history window; the CSV exports are the permanent record).
2. **writer byte guards** (fail-loudly at > 90MB, the 97%-of-wall
   doctrine): role_sweep bundle write, industry_sweep out_json,
   gha_board_watch listing/details writes, build_ui_bundle jobs/desc
   writes, s49_build_ui_roles out. One shared helper where the
   module lives, inline checks otherwise.
3. **Bundle row caps**: S52-D's `_BUNDLE_ROW_CAP = 20_000` already
   binds all families (verify + pin). The gen sweep (S53-C) lands the
   capped 93MB file → ~64MB.

### 1.6 e2e validation (the user's explicit ask)

1. Suite green (2,685 + new S53 pins) — hermetic (the S52 lesson:
   every fixture writes through a REPO-stubbed store).
2. Local shard-store roundtrip on the real cache (migrate → consult →
   write → re-read parity).
3. Live lanes: jd-refetch dispatched leg on shards (green + cache
   shards committed org-side); board-watch round; mirror-ship round
   (union-merge on shards verified in the run log); gen sweep (row
   cap lands).

## 2. S53-B: the one-time catch-up (all three repaired lanes)

- **jd-refetch**: the org lane is self-chaining but 150-rows/leg (the
  backlog is ~5.2k rows across families). One-time LOCAL catch-up
  spikes per family (the S51 pattern): `jd_refetch.py --family X
  --max-rows 5000 --budget-seconds 5400`, nohup'd, direct transport
  from the HK sandbox + one fc_relay leg for the transport-stuck class
  (jooble-403/careerjet — the Saturday-slot backlog, ~800 credits).
  Contribute via push; the org lane's next leg sees remaining≈small.
- **board-watch**: one full 6-shard dispatch round (all shards green).
- **mirror-ship**: one round after the shard migration (ships shards
  + lands the union-merge).

## 3. S53-C: the collection refresh (priority order)

Owner priority: **(1) top targets** (nvidia, netflix, jd, tencent,
the dedicated-board class) → **(2) major AI companies** (anthropic,
openai + the 8 genai boards + genai_media sweep) → **(3) CN-based
companies** (the geo_scope non_cn set — 109 boards) → **the rest**
(dmm sweep, gen/SMB sweep, home-services industry sweeps).

Mechanics: board-watch full round covers (1)+(2)+(3) label watches;
gen sweep refreshes the AI-company corpus + the row-capped bundle;
genai_media industry sweep refreshes the AI master list; dmm sweep
refreshes the DMM collection. Each verified by artifact stamp (CSV
mtimes org-side, envelope ran_at, bundle snapshotDate).

## 4. S53-D: the GTM family (`gtm` — role-based wild cast)

The DMM pattern, family #4 — go-to-market TECH/SOFTWARE roles:

- `GTM_QUERY_CORE` (~20): solutions engineer, sales engineer,
  solutions architect, technical account manager, customer success
  engineer, support engineer, RevOps, sales ops, GTM engineer (the
  2025-born role class), partner manager, alliances manager, demand
  gen, growth ops, technical pre-sales…
- `GTM_QUERY_TAIL` (~60-80): the breadth (SDR/BDR-tech, AE-tech
  SaaS, onboarding/implementation, CS ops, enablement, channel,
  marketplace ops, PMM-tech…).
- `classify_gtm(title)` — the DMM gate shape: TECH deny (non-tech
  GTM: real-estate broker, insurance sales, retail sales → other),
  core+role-head require, token-heads, adjacent band.
- FAMILIES["gtm"]: ui_file `roles-gtm.json`, drift_label
  `roles:gtm`, locked_endpoints = the dmm set (the six startup
  sources + l0 stay gen/pm territory), l0_bundle False.
- Wiring: `role_sweep --family gtm`; workflow `role-sweep-gtm.yml`
  (weekly, the dmm clone — Thu 13:00Z; dmm holds Wed 13:00Z —
  lane-collision-free); jd_refetch `--family gtm` (choices + _set_family
  branch + state/report twins); jd-refetch.yml FILES += gtm twins + a
  gtm step; the retrigger predicate
  `|| env.JD_REFETCH_GTM == 'pending'`; UI: FAMILY_META + the
  explorer family switcher entry; mirror registry (FAMILIES-driven
  handlers pick it up automatically — the registry law).

## 5. Order of work

A (store + guards + tests) → migrate archive → D (gtm family + tests)
→ mirror round (ships everything) → B (catch-up spikes) → C
(collection dispatches + verifications) → wrap-up.
