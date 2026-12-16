r"""S53 pins — the never-100MB data layer + the GTM family
(DESIGN-S53 / audit/s53_data_layer).

Covers:
- S53-A: the shard store (jd_store.py) — shard_for determinism +
  distribution sanity, write→load roundtrip, the ALL-OR-NOTHING hard
  refusal, the legacy-union read window, migrate parity + verified
  monolith removal, the Class-B guard_bytes wall guard, the
  newposts rolling trim, the merge tool's both-sided union.
- S53-A seams: role_sweep._load_jd_cache reads the shard dir (and
  still reads a legacy monolith FILE — the migration window), the
  jd-refetch lane text carries the shard checkpoint paths.
- S53-D: the gtm family — registry entry (ui_file/quartet/
  drift_label/locks), the gate verdicts (the non-tech GTM deny is
  the family's identity), _B4_FAMILIES membership, jd_refetch's
  family paths, the gtm workflow's lane text.
"""
from __future__ import annotations

import json
import sys
import zlib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "ingest"))

import jd_store  # noqa: E402
import jd_refetch as jr  # noqa: E402
import role_sweep as rs  # noqa: E402
from jobsearch.rolefamilies import (  # noqa: E402
    FAMILIES, classify_gtm, family_spec)

GTM_YML = REPO_ROOT / ".github/workflows/role-sweep-gtm.yml"
REFETCH_YML = REPO_ROOT / ".github/workflows/jd-refetch.yml"
MIRROR_SH = REPO_ROOT / "scripts/build_public_mirror.sh"


# ── S53-A: the shard store ─────────────────────────────────────────────────

def _row(url: str, desc: str = "x" * 100, fetched: str = "2026-12-16",
         source: str = "s") -> dict:
    return {"source": source, "url": url, "id": "",
            "status": "ok", "desc": desc, "desc_len": len(desc),
            "transport": "direct", "fetched_at": fetched, "http": 200}


def test_shard_for_is_deterministic_and_stable():
    k = "adzuna|https://www.adzuna.com/details/123"
    assert jd_store.shard_for(k) == jd_store.shard_for(k)
    assert 0 <= jd_store.shard_for(k) < jd_store.SHARD_N
    # the crc32 signedness normalization (py2-era backends could return
    # signed — the & is the guard)
    assert jd_store.shard_for(k) == (
        zlib.crc32(k.encode()) & 0xFFFFFFFF) % jd_store.SHARD_N


def test_shard_distribution_is_bounded_over_real_key_shapes():
    """A synthetic key population spanning the real key shapes
    (source|url with api params, ids, query strings) must spread
    across the shards within 2.5x of even (the R1 measurement on the
    real 22,675-key population was 1.03 — the pin holds the shape)."""
    keys = []
    for i in range(400):
        keys.append(f"adzuna|https://x/details/{i}?utm_medium=api")
        keys.append(f"jooble|https://jooble.org/{i}-job-title")
        keys.append(f"gj|https://gj.com/j/{i}/abc{i % 7}")
    counts = [0] * jd_store.SHARD_N
    for k in keys:
        counts[jd_store.shard_for(k)] += 1
    assert all(c > 0 for c in counts)
    assert max(counts) / min(counts) < 2.5


def test_write_load_roundtrip(tmp_path):
    cd = tmp_path / "jd_cache.d"
    m = {f"s|https://x/{i}": _row(f"https://x/{i}") for i in range(23)}
    stats = jd_store.write_map(m, cd)
    assert stats["rows"] == 23
    assert stats["shards"] == jd_store.SHARD_N
    back = jd_store.load_map(cd)
    assert back == m                       # full fidelity roundtrip
    files = sorted(cd.glob("shard-*.jsonl"))
    assert len(files) == jd_store.SHARD_N
    assert not any(cd.glob("*.tmp"))       # atomic — no torn temp files


def test_write_truncates_overlong_descs(tmp_path):
    cd = tmp_path / "jd_cache.d"
    m = {"s|https://x/1": _row("https://x/1", "A" * 12_000)}
    jd_store.write_map(m, cd)
    back = jd_store.load_map(cd)
    assert len(back["s|https://x/1"]["desc"]) == jd_store.MAX_ROW


def test_hard_refusal_is_all_or_nothing(tmp_path):
    """R1 P0#3: a shard past the hard bar aborts the WHOLE write —
    no partial 7-of-8 commit on a green lane."""
    cd = tmp_path / "jd_cache.d"
    m = {"s|https://x/1": _row("https://x/1", "F" * 300)}
    with pytest.raises(SystemExit, match="100MB per-file limit"):
        jd_store.write_map(m, cd, soft_mb=0.0002, target_mb=0.00019,
                          hard_mb=0.0002)
    # ALL-OR-NOTHING: nothing was written at all
    assert not cd.exists() or not any(cd.glob("shard-*.jsonl"))


def test_soft_eviction_drops_oldest_per_shard(tmp_path):
    """Per-shard eviction: newest-fetched_at survive, the oldest tail
    drops when the shard crosses soft (single-shard mode = the old
    global walk semantics)."""
    cd = tmp_path / "jd_cache.d"
    big = _row("https://x/big", "C" * 200, fetched="2026-11-01")
    r1 = _row("https://x/new", "D" * 30, fetched="2026-12-16")
    r2 = _row("https://x/new2", "E" * 30, fetched="2026-12-15")
    saved = jd_store.SHARD_N
    jd_store.SHARD_N = 1
    try:
        stats = jd_store.write_map(
            {"s|https://x/big": big, "s|https://x/new": r1,
             "s|https://x/new2": r2},
            cd, soft_mb=0.0004, target_mb=0.0004, hard_mb=0.001)
    finally:
        jd_store.SHARD_N = saved
    assert stats["evicted"] >= 1
    urls = {r["url"] for r in jd_store.load_map(cd).values()}
    assert "https://x/big" not in urls       # oldest evicted
    assert {"https://x/new", "https://x/new2"} <= urls


def test_load_map_reads_legacy_monolith_file(tmp_path):
    """The migration window: role_sweep's read seam may still point at
    a legacy FILE (load_map accepts file-or-dir)."""
    p = tmp_path / "jd_cache.jsonl"
    p.write_text(json.dumps(_row("https://x/1"), ensure_ascii=False) + "\n")
    m = jd_store.load_map(p)
    assert "s|https://x/1" in m


def test_load_map_unions_legacy_beside_shard_dir(tmp_path):
    """R1 P1#5: a dir read ALSO unions the monolith beside it — an
    interrupted migration (3-of-8 shards + the monolith) must never
    silently drop the un-migrated rows."""
    roles = tmp_path
    (roles / "jd_cache.d").mkdir()
    shard = roles / "jd_cache.d" / "shard-0.jsonl"
    shard.write_text(json.dumps(_row("https://x/1", fetched="2026-12-16"),
                                ensure_ascii=False) + "\n")
    mono = roles / "jd_cache.jsonl"
    mono.write_text(json.dumps(_row("https://x/2", fetched="2026-11-01"),
                               ensure_ascii=False) + "\n")
    m = jd_store.load_map(roles / "jd_cache.d")
    assert {"s|https://x/1", "s|https://x/2"} <= set(m)


def test_load_map_union_newest_wins(tmp_path):
    """The same key in both the shard and the legacy monolith —
    newest fetched_at wins (the union-merge law)."""
    roles = tmp_path
    (roles / "jd_cache.d").mkdir()
    (roles / "jd_cache.d" / "shard-0.jsonl").write_text(
        json.dumps(_row("https://x/1", desc="NEW", fetched="2026-12-16"),
                   ensure_ascii=False) + "\n")
    (roles / "jd_cache.jsonl").write_text(
        json.dumps(_row("https://x/1", desc="OLD", fetched="2026-11-01"),
                   ensure_ascii=False) + "\n")
    m = jd_store.load_map(roles / "jd_cache.d")
    assert m["s|https://x/1"]["desc"] == "NEW"


def test_migrate_verified_removal(tmp_path):
    roles = tmp_path
    mono = roles / "jd_cache.jsonl"
    m = {f"s|https://x/{i}": _row(f"https://x/{i}") for i in range(31)}
    mono.write_text("".join(
        json.dumps(d, ensure_ascii=False) + "\n" for d in m.values()))
    stats = jd_store.migrate(mono, roles / "jd_cache.d")
    assert stats["migrated"] and stats["rows"] == 31
    assert not mono.exists()                 # removed ONLY after verify
    assert jd_store.load_map(roles / "jd_cache.d") == m


def test_migrate_noop_when_already_sharded(tmp_path):
    roles = tmp_path
    cd = roles / "jd_cache.d"
    jd_store.write_map({"s|https://x/1": _row("https://x/1")}, cd)
    stats = jd_store.migrate(roles / "jd_cache.jsonl", cd)
    assert stats["already"] and not stats["migrated"]


# ── S53-A: the Class-B guards ───────────────────────────────────────────────

def test_guard_bytes_refuses_the_wall():
    with pytest.raises(SystemExit, match="100MB per-file limit"):
        jd_store.guard_bytes("x" * (91 * 1048576), "test.json")
    jd_store.guard_bytes("x" * 100, "test.json")     # small passes


def test_trim_rolling_jsonl_keeps_newest_tail(tmp_path):
    import gha_board_watch as watch  # noqa: PLC0415

    p = tmp_path / "nvidia_us_fulltime.newposts.jsonl"
    # 30 lines x ~343B each: over a tiny soft bar, keep the newest
    # two within the target budget
    lines = [json.dumps({"reqId": f"r{i}", "t": "x" * 300,
                         "seen": f"2026-12-{i % 9 + 10:02d}"})
             for i in range(30)]
    p.write_text("\n".join(lines) + "\n")
    trimmed = watch._trim_rolling_jsonl(
        p, soft_mb=0.001, target_mb=0.0008)
    assert trimmed
    kept = [json.loads(l) for l in
            p.read_text(encoding="utf-8").split("\n") if l.strip()]
    kept_ids = [r["reqId"] for r in kept]
    assert kept_ids == ["r28", "r29"]       # the NEWEST tail kept
    assert p.read_text(encoding="utf-8").endswith("\n")


def test_trim_is_a_noop_under_the_soft_bar(tmp_path):
    import gha_board_watch as watch  # noqa: PLC0415

    p = tmp_path / "x.newposts.jsonl"
    p.write_text(json.dumps({"a": 1}) + "\n")
    assert not watch._trim_rolling_jsonl(p)
    assert p.read_text() == json.dumps({"a": 1}) + "\n"


# ── S53-A: the seams ────────────────────────────────────────────────────────

def test_role_sweep_consult_reads_shard_dir(tmp_path, monkeypatch):
    cd = tmp_path / "jd_cache.d"
    jd_store.write_map({"s|https://x/1": _row("https://x/1")}, cd)
    monkeypatch.setattr(rs, "_JD_CACHE", {})
    monkeypatch.setattr(rs, "_JD_CACHE_PATH", cd)
    m = rs._load_jd_cache()
    assert "s|https://x/1" in m
    # the module memo: second call does not re-read (idempotent seam)
    assert rs._load_jd_cache() is m


def test_role_sweep_consult_still_reads_legacy_file(tmp_path,
                                                    monkeypatch):
    p = tmp_path / "jd_cache.jsonl"
    p.write_text(json.dumps(_row("https://x/9"), ensure_ascii=False)
                 + "\n")
    monkeypatch.setattr(rs, "_JD_CACHE", {})
    monkeypatch.setattr(rs, "_JD_CACHE_PATH", p)
    assert "s|https://x/9" in rs._load_jd_cache()


def test_jd_cache_merge_unions_both_sides_mixed_layouts(tmp_path):
    """The mirror's merge tool: org monolith + archive shards (and
    vice versa) union into the archive-side shards — the S53 migration
    round's exact shape."""
    import jd_cache_merge as merge  # noqa: PLC0415

    org = tmp_path / "org"
    arch = tmp_path / "arch"
    (org / "ingest/data/roles").mkdir(parents=True)
    (arch / "ingest/data/roles").mkdir(parents=True)
    # org: legacy monolith with 2 rows (one fresher than archive's)
    (org / "ingest/data/roles/jd_cache.jsonl").write_text(
        json.dumps(_row("https://x/1", fetched="2026-12-16"),
                   ensure_ascii=False) + "\n"
        + json.dumps(_row("https://x/2", fetched="2026-12-15"),
                     ensure_ascii=False) + "\n")
    # archive: already sharded, x/1 older + x/3 org-absent
    jd_store.write_map({
        "s|https://x/1": _row("https://x/1", fetched="2026-11-01"),
        "s|https://x/3": _row("https://x/3"),
    }, arch / "ingest/data/roles/jd_cache.d")
    saved_argv = sys.argv
    sys.argv = ["jd_cache_merge.py", "--dest", str(org),
                "--src", str(arch)]
    try:
        rc = merge.main()
    finally:
        sys.argv = saved_argv
    assert rc == 0
    merged = jd_store.load_map(arch / "ingest/data/roles/jd_cache.d")
    assert set(merged) == {"s|https://x/1", "s|https://x/2",
                           "s|https://x/3"}
    assert merged["s|https://x/1"]["fetched_at"] == "2026-12-16"  # newest
    assert not (arch / "ingest/data/roles/jd_cache.jsonl").exists()


# ── S53-A: the lane texts (the S52 pin convention) ─────────────────────────

def test_jd_refetch_lane_checkpoints_the_shard_paths():
    yml = REFETCH_YML.read_text()
    assert "ingest/data/roles/jd_cache.d/shard-0.jsonl" in yml
    assert "ingest/data/roles/jd_cache.d/shard-7.jsonl" in yml
    # R1 P0#2: the per-path mkdir fix must be present (the shard files
    # live a dir deeper than the flat roles/ mkdir)
    assert 'mkdir -p "/tmp/jd_state/$(dirname "$f")"' in yml
    # the legacy path stays existence-guarded (the migration round)
    assert "ingest/data/roles/jd_cache.jsonl" in yml


def test_mirror_uses_the_merge_tool_and_the_dir_trigger():
    sh = MIRROR_SH.read_text()
    # R1 P0#1: the trigger must cover the shard DIR, not only the
    # legacy monolith (a monolith-only trigger goes false after the
    # migration and the back-sync silently never runs again)
    assert '[ -d "$DEST/ingest/data/roles/jd_cache.d" ]' in sh
    assert "jd_cache_merge.py" in sh
    # the tripwire protects the shard files (deletion class)
    assert "jd_cache\\.d/shard-[0-9]+\\.jsonl$" in sh


def test_bundle_writer_carries_the_wall_guard():
    sweep = (REPO_ROOT / "scripts/role_sweep.py").read_text()
    assert "REFUSING to write" in sweep
    assert "90 * 1048576" in sweep


# ── S53-D: the GTM family ──────────────────────────────────────────────────

def test_gtm_registry_entry():
    spec = family_spec("gtm")
    assert spec["ui_file"] == "roles-gtm.json"
    assert spec["quartet_prefix"] == "gtm"
    assert spec["drift_label"] == "roles:gtm"
    assert spec["l0_bundle"] is False
    assert spec["locked_endpoints"] == ("talent", "muse", "wwr_rss",
                                        "yc", "hn", "himalayas",
                                        "l0_bundle")
    assert len(spec["queries_core"]) == 20
    assert 74 <= len(spec["queries_tail"]) <= 110  # [S54-C] 94 after the exhaustiveness round
    assert "gtm" in FAMILIES


def test_gtm_gate_verdicts():
    cases = {
        # non-tech GTM → other (the family's identity)
        "Real Estate Sales Agent": "other",
        "Insurance Sales Representative": "other",
        "Loan Officer": "other",
        "Retail Sales Associate": "other",
        "Pharmaceutical Sales Representative": "other",
        "Car Sales Executive": "other",
        "Territory Sales Manager": "other",
        "Cashier": "other",
        # core → gtm
        "Senior Solutions Engineer": "gtm",
        "Sales Engineer, SaaS Platform": "gtm",
        "Technical Account Manager": "gtm",
        "RevOps Manager": "gtm",
        "Revenue Operations Analyst": "gtm",
        "GTM Engineer": "gtm",
        "Pre Sales Engineer": "gtm",
        "Customer Success Manager": "gtm",
        "Support Engineer (Enterprise)": "gtm",
        "Partnerships Manager": "gtm",
        "Demand Generation Manager": "gtm",
        "Sales Development Representative": "gtm",
        "Implementation Engineer": "gtm",
        # [S54-C] the exhaustiveness round — the cloud-vendor
        # pre-sales namings + the renewal/tooling spine
        "Customer Engineer, Google Cloud": "gtm",
        "Technical Solutions Engineer": "gtm",
        "Value Engineer": "gtm",
        "Renewals Manager": "gtm",
        "Customer Success Architect": "gtm",
        "Salesforce Administrator": "gtm",
        "HubSpot Administrator": "gtm",
        "CRM Business Analyst": "gtm",
        "Partner Engineer": "gtm",
        "Presales Manager": "gtm",
        # adjacent band
        "Product Marketing Manager": "adjacent",
        "Marketing Operations Manager": "adjacent",
        "Developer Advocate": "adjacent",
        "Technical Program Manager": "adjacent",
        "Growth Marketing Manager": "adjacent",
        "Professional Services Manager": "adjacent",
    }
    for title, expected in cases.items():
        fam, _ev = classify_gtm(title)
        assert fam == expected, f"{title!r} → {fam} (want {expected})"


def test_gtm_bare_form_needs_a_tech_marker():
    _, ev = classify_gtm("Account Executive, SaaS")
    assert _ == "gtm"
    assert classify_gtm("Account Executive - Insurance")[0] == "other"


def test_gtm_joins_the_b4_families():
    assert "gtm" in rs._B4_FAMILIES


def test_jd_refetch_family_gtm_paths():
    jr._set_family("gtm")
    try:
        assert jr.BUNDLE.name == "roles-gtm.json"
        assert jr.STATE.name == "jd_refetch_gtm_state.json"
        assert jr.REPORT.name == "jd_refetch_gtm_report.md"
        assert jr.CACHE.name == "jd_cache.d"
    finally:
        jr._set_family("pm")


def test_gtm_workflow_lane_text():
    yml = GTM_YML.read_text()
    assert '"0 13 * * 1"' in yml                     # Monday 13:00Z
    assert "--family gtm" in yml
    assert "roles-gtm.json" in yml
    assert "roles:gtm.runs.jsonl" in yml
    assert "role-sweep-gtm" in yml                    # concurrency group
    # R2 P1#4: the cron literal must match in BOTH schedule-compare
    # sites (a stale dmm literal = core-only forever, silently)
    assert yml.count("0 13 * * 1") == 3      # cron + FULL_SWEEP + window


def test_jd_refetch_lane_carries_gtm():
    yml = REFETCH_YML.read_text()
    assert "family=gtm" in yml
    assert "JD_REFETCH_GTM == 'pending'" in yml
    assert "jd_refetch_gtm_state.json" in yml
    assert "timeout-minutes: 45" in yml


def test_mirror_fallbacks_carry_gtm():
    sh = MIRROR_SH.read_text()
    assert '"gtm"' in sh and "roles-gtm.json" in sh


def test_jd_refetch_missing_bundle_guard(tmp_path, monkeypatch, capsys):
    """[S53-D] a family leg before the family's first sweep lands its
    bundle reports COMPLETE-with-zero, never crashes (the gtm run-1
    case: the lane's gtm step fired while role-sweep-gtm run 1 was
    still in flight — the F7 first-run-artifact class).
    [S54 pin refresh] the ORIGINAL form monkeypatched BUNDLE directly —
    but _set_family() (called first in main()) rebinds BUNDLE from REPO,
    clobbering it; the test passed only while the archive had NO
    roles-gtm.json (the guard fired on the real path). Once the bundle
    landed (back-sync 07:16 Dec-16), the guard passed and main() ran
    REAL legs — a network hang. The hermetic seam is REPO (the S42
    pattern): every family path derives from it."""
    import sys as _sys
    monkeypatch.setattr(jr, "REPO", tmp_path)
    saved_argv = _sys.argv
    _sys.argv = ["jd_refetch.py", "--family", "gtm"]
    try:
        rc = jr.main()
    finally:
        _sys.argv = saved_argv
    assert rc == 0
    assert "nothing to do" in capsys.readouterr().out
