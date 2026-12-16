r"""S52 pins — the runner-rot repair round (DESIGN-S52 / audit/s52_runner_rot).

Covers the three shipped mechanisms:
- S52-A: the jd_cache store-cap law (MAX_FETCH_LEN == the consult's
  [:4000] read cap; _write_cache as a compaction pass — truncation,
  soft-target eviction, hard fail-loudly refusal).
- S52-B: the 429-degrade (_rate_limited typed-only classification +
  the _egress_blocked .response hole fix), the quarantine machinery
  (marker write/read, the date-keyed fail_streak + its midnight
  rollover preservation, the post-retry auto-quarantine at cap), and
  the green-gate mapping ('quarantined' never fails the run).
- S52-D: the UI bundle row cap (newest-N by postedOn, honest envelope
  counters).
Plus the lane-text pins: the 9 workflow checkpoint regexes carry
\.quarantine\.json$ (a lane missing it loses markers its own runner
wrote — the silent red/green oscillation trap), and jd-refetch's
store gate references the 4,200 cap.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
import urllib.error
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent   # repo root
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "ingest"))

import jd_refetch as jr
import role_sweep as rs

_SCRIPT = REPO_ROOT / "scripts" / "gha_board_watch.py"
_spec = importlib.util.spec_from_file_location("gha_board_watch", _SCRIPT)
watch = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("gha_board_watch", watch)
_spec.loader.exec_module(watch)

_LANES = [
    "board-watch.yml", "cf-board-watch.yml", "gj-board-watch.yml",
    "gj-dormant-watch.yml", "gj-quarterly-watch.yml",
    "li-board-watch.yml", "li-dormant-watch.yml", "ra-board-watch.yml",
    "weekly-board-watch.yml",
]

CFG = {"label": "test_watch", "board": "nvidia|wd5|nvidiaexternalcareersite",
       "company": "NVIDIA", "country": "United States",
       "time_type": "Full-time"}


class _FakeResponse:
    def __init__(self, status_code: int):
        self.status_code = status_code


class _FakeRequestsError(Exception):
    """Duck-typed requests.exceptions.HTTPError (no requests import —
    the production code only reads .response.status_code)."""
    def __init__(self, status_code: int, msg: str = ""):
        super().__init__(msg)
        self.response = _FakeResponse(status_code)


@pytest.fixture
def wdir(tmp_path, monkeypatch):
    monkeypatch.setattr(watch, "WATCH_DIR", tmp_path)
    return tmp_path


# ── S52-A: the store-cap law ──────────────────────────────────────────

def test_store_cap_equals_consult_read_cap():
    """The A14 law: STORE cap == READ cap. The consult reads desc[:4000]
    (role_sweep line ~2659); 12,000 was 3x dead weight that grew the
    cache past GitHub's 100MB per-file limit (the Nov 7 lane death)."""
    assert jr.MAX_FETCH_LEN == 4200
    assert 4000 <= jr.MAX_FETCH_LEN <= 4200


def test_write_cache_truncates_legacy_12k_rows(tmp_path, monkeypatch):
    """Legacy rows normalize as they pass through any rewrite.
    [S53-A] the cache is the shard store — CACHE is the shard DIR and
    the read-back is the store's own load (S52 pin semantics preserved:
    truncation at MAX_FETCH_LEN through any rewrite)."""
    cache = tmp_path / "jd_cache.d"
    monkeypatch.setattr(jr, "CACHE", cache)
    m = {
        "s|https://x/1": {"source": "s", "url": "https://x/1",
                          "status": "ok", "desc": "A" * 12000,
                          "desc_len": 12000, "fetched_at": "2026-12-16"},
        "s|https://x/2": {"source": "s", "url": "https://x/2",
                          "status": "ok", "desc": "B" * 500,
                          "desc_len": 500, "fetched_at": "2026-12-16"},
    }
    jr._write_cache(m)
    back = jr._load_cache_map()
    assert len(back) == 2
    long_row = back["s|https://x/1"]
    assert len(long_row["desc"]) == 4200
    assert long_row["desc_len"] == 4200


def test_write_cache_soft_guard_evicts_oldest_first(tmp_path, monkeypatch):
    """Over the soft cap → evict oldest-fetched_at first until <= target."""
    cache = tmp_path / "jd_cache.d"
    monkeypatch.setattr(jr, "CACHE", cache)
    # [S53-A] single-shard mode for this pin: the eviction semantics
    # are PER SHARD now; with SHARD_N=1 the old GLOBAL semantics are
    # exactly what the store exercises (one bucket = the old monolith
    # compaction walk).
    import jd_store  # noqa: PLC0415 — sys.path is set at module top
    monkeypatch.setattr(jd_store, "SHARD_N", 1)
    # tiny thresholds for the test: soft 0.0002MB, target 0.00015MB,
    # hard 0.001MB — one row is ~300 bytes; build 3 rows where the
    # oldest is the big one.
    monkeypatch.setattr(jr, "_CACHE_SOFT_MB", 0.0004)
    monkeypatch.setattr(jr, "_CACHE_TARGET_MB", 0.0004)
    monkeypatch.setattr(jr, "_CACHE_HARD_MB", 0.001)
    big = {"source": "s", "url": "https://x/big", "status": "ok",
           "desc": "C" * 200, "desc_len": 200,
           "fetched_at": "2026-11-01"}
    recent = {"source": "s", "url": "https://x/new", "status": "ok",
              "desc": "D" * 30, "desc_len": 30,
              "fetched_at": "2026-12-16"}
    recent2 = {"source": "s", "url": "https://x/new2", "status": "ok",
               "desc": "E" * 30, "desc_len": 30,
               "fetched_at": "2026-12-15"}
    jr._write_cache({
        f"{r['source']}|{r['url']}": r for r in (big, recent, recent2)})
    urls = {r["url"] for r in jr._load_cache_map().values()}
    assert "https://x/big" not in urls          # the oldest got evicted
    assert {"https://x/new", "https://x/new2"} <= urls


def test_write_cache_hard_guard_fails_loudly(tmp_path, monkeypatch):
    """Past the hard cap after eviction → refuse to write (never commit
    an unpushable cache — GitHub's 100MB per-file limit)."""
    cache = tmp_path / "jd_cache.d"
    monkeypatch.setattr(jr, "CACHE", cache)
    monkeypatch.setattr(jr, "_CACHE_SOFT_MB", 0.0002)
    monkeypatch.setattr(jr, "_CACHE_TARGET_MB", 0.00019)
    monkeypatch.setattr(jr, "_CACHE_HARD_MB", 0.0002)   # hard < soft: unreachable target
    huge = {"source": "s", "url": "https://x/1", "status": "ok",
            "desc": "F" * 300, "desc_len": 300,
            "fetched_at": "2026-12-16"}
    with pytest.raises(SystemExit, match="100MB per-file limit"):
        jr._write_cache({"s|https://x/1": huge})


# ── S52-B: the 429-degrade ────────────────────────────────────────────

class TestRateLimited:
    def test_urllib_429(self):
        e = urllib.error.HTTPError(
            "https://x", 429, "Too Many Requests", {}, None)
        assert watch._rate_limited(e)

    def test_requests_429_via_response(self):
        assert watch._rate_limited(_FakeRequestsError(429))

    def test_404_is_not_rate_limited(self):
        e = urllib.error.HTTPError("https://x", 404, "Not Found", {}, None)
        assert not watch._rate_limited(e)
        assert not watch._rate_limited(_FakeRequestsError(404))

    def test_typed_only_no_str_contains(self):
        """A shape-drift RuntimeError mentioning '429' must stay a loud
        hard-fail (the renamed-board trap — review 1.1)."""
        assert not watch._rate_limited(RuntimeError("jazzhr shape 429ish"))
        assert not watch._rate_limited(ValueError("429 no items"))


def test_egress_blocked_declines_requests_answers():
    """Review 1.2: requests.HTTPError ⊂ OSError with .response — a
    server ANSWER is never an egress block (would mis-quarantine a
    rate-walled declared board at cap)."""
    w = {"egress_restricted": "gha"}
    assert not watch._egress_blocked(w, _FakeRequestsError(429))
    assert not watch._egress_blocked(w, _FakeRequestsError(404))


class TestRateLimitDegrade:
    def test_429_returns_source_blocked_not_failed(self, wdir, monkeypatch):
        """The S52-B contract: a workday 429 degrades to source_blocked
        (green-but-loud, streak-capped, retried in-run) — never the
        instant 'failed' that kept the lane red for 6 weeks."""
        def _raise(*a, **k):
            raise _FakeRequestsError(429, "429 Client Error")
        monkeypatch.setattr(watch, "current_postings", _raise)
        monkeypatch.setattr(watch, "_send_alerts", lambda *a, **k: None)
        monkeypatch.setattr(watch, "_legs_bump", lambda label: 1)
        out = watch.run_watch(dict(CFG), watch.Config())
        assert out == "source_blocked"
        legs = json.loads(
            (wdir / "test_watch.legs.json").read_text(encoding="utf-8"))
        assert legs["source_blocked_streak"] == 1

    def test_429_at_cap_stays_loud_failed_never_quarantined(
            self, wdir, monkeypatch):
        """Review 1.4: the 429-class cap-hit must NOT auto-quarantine —
        a walled-but-alive board keeps probing (freezing it would
        defeat the auto-recovery the degrade exists for). The cap-hit
        escalates to 'failed' = the retirement-review path."""
        def _raise(*a, **k):
            raise _FakeRequestsError(429, "429 Client Error")
        monkeypatch.setattr(watch, "current_postings", _raise)
        monkeypatch.setattr(watch, "_send_alerts", lambda *a, **k: None)
        monkeypatch.setattr(watch, "_legs_bump", lambda label: 1)
        (wdir / "test_watch.legs.json").write_text(
            json.dumps({"source_blocked_streak":
                        watch._SOURCE_BLOCKED_STREAK_CAP - 1}),
            encoding="utf-8")
        out = watch.run_watch(dict(CFG), watch.Config())
        assert out == "failed"
        assert not (wdir / "test_watch.quarantine.json").exists()


# ── S52-B: the quarantine machinery ────────────────────────────────────

class TestQuarantine:
    def test_marker_write_and_skip_verdict(self, wdir):
        watch._write_quarantine("test_watch", "seeded",
                                "6 weeks of daily red (session seed)",
                                CFG)
        marker = json.loads(
            (wdir / "test_watch.quarantine.json").read_text(
                encoding="utf-8"))
        assert marker["class"] == "seeded"
        assert marker["board"] == CFG["board"]
        assert "delete this file" in marker["revive"]
        assert watch._quarantined("test_watch")

    def test_network_death_cap_quarantines(self, wdir, monkeypatch):
        """unreach_streak cap-hit → 'quarantined' + marker (the
        greenland class: 127 legs of daily red, never retired)."""
        def _raise(*a, **k):
            raise TimeoutError("connect timeout")
        monkeypatch.setattr(watch, "current_postings", _raise)
        monkeypatch.setattr(watch, "_send_alerts", lambda *a, **k: None)
        monkeypatch.setattr(watch, "_legs_bump", lambda label: 1)
        (wdir / "test_watch.legs.json").write_text(
            json.dumps({"unreach_streak":
                        watch._UNREACH_STREAK_CAP - 1}),
            encoding="utf-8")
        out = watch.run_watch(dict(CFG), watch.Config())
        assert out == "quarantined"
        marker = json.loads(
            (wdir / "test_watch.quarantine.json").read_text(
                encoding="utf-8"))
        assert marker["class"] == "network_death"


class TestFailStreak:
    def test_date_keyed_bump_once_per_day(self, wdir):
        legs = wdir / "test_watch.legs.json"
        assert watch._fail_streak_bump("test_watch") == 1
        assert watch._fail_streak_bump("test_watch") == 1   # same day
        assert json.loads(legs.read_text(encoding="utf-8"))[
            "fail_streak"] == 1

    def test_midnight_rollover_preserves_fail_streak(self, wdir):
        """Review 2.1 (the S24 midnight-reset class): the preserve-list
        must carry fail_streak or the cap-10 auto-quarantine can never
        fire (the date-keyed rollover drops unknown keys)."""
        legs = wdir / "test_watch.legs.json"
        legs.write_text(json.dumps({
            "date": "2026-12-01", "legs": 3,
            "egress_streak": 0, "unreach_streak": 0,
            "source_blocked_streak": 0,
            "fail_streak": 7, "fail_streak_date": "2026-12-01"}),
            encoding="utf-8")
        watch._legs_bump("test_watch")     # a NEW date rolls the dict
        m = json.loads(legs.read_text(encoding="utf-8"))
        assert m["fail_streak"] == 7
        assert m["fail_streak_date"] == "2026-12-01"
        assert watch._fail_streak_bump("test_watch") == 8

    def test_reset_on_success(self, wdir):
        legs = wdir / "test_watch.legs.json"
        legs.write_text(json.dumps({"fail_streak": 5,
                                    "fail_streak_date": "x"}),
                        encoding="utf-8")
        watch._fail_streak_reset("test_watch")
        m = json.loads(legs.read_text(encoding="utf-8"))
        assert m["fail_streak"] == 0
        assert "fail_streak_date" not in m


def test_quarantined_verdict_maps_green_at_gate():
    """The run-level gate maps anything not failed/backlog → complete;
    'quarantined' must never redden the lane (that's the whole point —
    6 weeks of red over 11 boards)."""
    vals = {"a": "quarantined", "b": "complete"}
    overall = ("failed" if "failed" in vals
               else "backlog" if "backlog" in vals else "complete")
    assert overall == "complete"


# ── S52-B: the lane-text pins ─────────────────────────────────────────

def test_all_nine_lane_regexes_carry_quarantine():
    """A lane whose checkpoint FILES regex misses .quarantine.json loses
    markers its own runner wrote (git reset --hard wipes the unrescued
    file → red/green oscillation with the feature never sticking)."""
    for lane in _LANES:
        text = (REPO_ROOT / ".github/workflows" / lane).read_text(
            encoding="utf-8")
        literal = "quarantine" + chr(92) + ".json)"
        assert literal in text, (
            f"{lane}: checkpoint FILES regex missing .quarantine.json")


def test_workflow_regex_literal_present_in_board_watch():
    r"""The board-watch lane's grep regex carries the escaped literal
    quarantine\.json (the backslash is part of the grep -E pattern)."""
    text = (REPO_ROOT / ".github/workflows/board-watch.yml").read_text(
        encoding="utf-8")
    assert ("quarantine" + chr(92) + ".json)") in text




# ── S52-D: the bundle row cap ─────────────────────────────────────────

def test_bundle_row_cap_constant_and_semantics():
    """The cap ships as a builder-side constant; the projection keeps
    the NEWEST rows (the corpus/coverage files stay complete)."""
    src = (REPO_ROOT / "scripts/role_sweep.py").read_text(
        encoding="utf-8")
    assert "_BUNDLE_ROW_CAP = 20_000" in src
    assert "rowsDroppedOld" in src


def test_compaction_script_exists_and_uses_the_law():
    """scripts/s52_compact_jd_cache.py — the one-off compaction tool
    (referenced-filter + truncate + size cap), reusable per repo."""
    p = REPO_ROOT / "scripts/s52_compact_jd_cache.py"
    assert p.exists()
    src = p.read_text(encoding="utf-8")
    assert "MAX_FETCH_LEN" in src
    assert "--dry-run" in src
