"""Tests for scripts/build_ats_directory.py (Step E tooling).

Covers the CodeRabbit round-2/round-3 hardening:
  - persisted attempts counter with a cap (an 'error' row must stop
    being re-claimed after _MAX_ATTEMPTS probes)
  - --retry-errors honors the --batch limit (--batch 1 claims 1 row)
  - pre-attempts databases are migrated in place (guarded ALTER)
"""
from __future__ import annotations

import importlib.util
import sqlite3
from pathlib import Path

import pytest

_INGEST = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "build_ats_directory", _INGEST / "scripts" / "build_ats_directory.py")
batd = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(batd)


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(batd, "DB_PATH", tmp_path / "ats.db")
    # isolate from a LIVE prober daemon's heartbeat (the race guard
    # would otherwise refuse every batch while the daemon drains)
    monkeypatch.setattr(batd, "HEARTBEAT", tmp_path / "no-heartbeat.txt")
    monkeypatch.setattr(batd, "install_dns_cache", lambda: None)
    conn = batd._connect()
    yield conn
    conn.close()


def _row(conn, ats, slug):
    return conn.execute(
        "SELECT status, attempts FROM directory WHERE ats=? AND slug=?",
        (ats, slug)).fetchone()


class TestAttemptsCounter:
    def test_probe_increments_attempts(self, db, monkeypatch):
        db.execute("INSERT INTO directory (ats, slug) VALUES ('lever', 'acme')")
        db.commit()
        monkeypatch.setitem(batd.PROBES, "lever",
                            lambda slug: ("live", 3, "Acme"))
        batd.run_batch(db, None, batch=5, sleep_s=0)
        assert _row(db, "lever", "acme") == ("live", 1)

    def test_unknown_ats_row_also_counts_and_goes_dead(self, db):
        # no probe fn for this ATS name → dead + attempts incremented
        db.execute("INSERT INTO directory (ats, slug) "
                   "VALUES ('notarealats', 'acme')")
        db.commit()
        batd.run_batch(db, None, batch=5, sleep_s=0)
        assert _row(db, "notarealats", "acme") == ("dead", 1)

    def test_error_rows_stop_being_retried_after_cap(self, db, monkeypatch):
        db.execute("INSERT INTO directory (ats, slug) VALUES ('lever', 'acme')")
        db.commit()
        monkeypatch.setitem(batd.PROBES, "lever", lambda slug: ("error", 0, ""))
        batd.run_batch(db, None, batch=5, sleep_s=0)          # attempt 1
        assert _row(db, "lever", "acme") == ("error", 1)
        # age the row past the 1h retry window, then retry → attempt 2
        db.execute("UPDATE directory SET last_probed_at = '2000-01-01T00:00:00'")
        db.commit()
        batd.run_batch(db, None, batch=5, sleep_s=0, retry_errors=True)
        assert _row(db, "lever", "acme") == ("error", 2)
        # aged again but attempts exhausted → never re-claimed
        db.execute("UPDATE directory SET last_probed_at = '2000-01-01T00:00:00'")
        db.commit()
        batd.run_batch(db, None, batch=5, sleep_s=0, retry_errors=True)
        assert _row(db, "lever", "acme") == ("error", 2)

    def test_fresh_error_rows_are_not_retried_immediately(self, db, monkeypatch):
        """The 1h age guard stands: a just-failed row is not re-claimed in
        the same drain loop (that would be a hot retry loop)."""
        db.execute("INSERT INTO directory (ats, slug) VALUES ('lever', 'acme')")
        db.commit()
        monkeypatch.setitem(batd.PROBES, "lever", lambda slug: ("error", 0, ""))
        batd.run_batch(db, None, batch=5, sleep_s=0)              # attempt 1
        batd.run_batch(db, None, batch=5, sleep_s=0, retry_errors=True)
        assert _row(db, "lever", "acme") == ("error", 1)

    def test_pending_rows_over_cap_are_not_claimed(self, db, monkeypatch):
        """Pending rows that already burned their attempts (e.g. status
        manually reset to pending) don't get claimed either — the cap
        applies to the pending query too."""
        db.execute("INSERT INTO directory (ats, slug, status, attempts) "
                   "VALUES ('lever', 'acme', 'pending', 2)")
        db.commit()
        monkeypatch.setitem(batd.PROBES, "lever", lambda slug: ("live", 1, ""))
        batd.run_batch(db, None, batch=5, sleep_s=0)
        assert _row(db, "lever", "acme") == ("pending", 2)


class TestRetryBatchLimit:
    def test_retry_honors_batch_limit(self, db, monkeypatch):
        """CodeRabbit round-3: '--batch 1 --retry-errors' must claim at
        most 1 error row (it used to claim 10 regardless)."""
        db.executemany(
            "INSERT INTO directory (ats, slug, status, attempts, "
            "last_probed_at) VALUES ('lever', ?, 'error', 1, "
            "'2000-01-01T00:00:00')",
            [(f"slug{i}",) for i in range(5)])
        db.commit()
        claimed: list[str] = []

        def fake_probe(slug):
            claimed.append(slug)
            return ("live", 1, "")

        monkeypatch.setitem(batd.PROBES, "lever", fake_probe)
        batd.run_batch(db, None, batch=1, sleep_s=0, retry_errors=True)
        assert len(claimed) == 1

    def test_retry_limit_never_negative(self, db, monkeypatch):
        """--batch 0 must claim nothing (not 10)."""
        db.executemany(
            "INSERT INTO directory (ats, slug, status, attempts, "
            "last_probed_at) VALUES ('lever', ?, 'error', 1, "
            "'2000-01-01T00:00:00')",
            [(f"slug{i}",) for i in range(5)])
        db.commit()
        monkeypatch.setitem(batd.PROBES, "lever", lambda slug: ("live", 1, ""))
        batd.run_batch(db, None, batch=0, sleep_s=0, retry_errors=True)
        assert _row(db, "lever", "slug0") == ("error", 1)


class TestLegacyMigration:
    def test_connect_migrates_pre_attempts_db(self, tmp_path, monkeypatch):
        """A database created by the pre-attempts schema is migrated in
        place (guarded ALTER), preserving rows with attempts=0."""
        monkeypatch.setattr(batd, "DB_PATH", tmp_path / "legacy.db")
        conn = sqlite3.connect(tmp_path / "legacy.db")
        conn.execute("""
            CREATE TABLE directory (
                ats TEXT NOT NULL,
                slug TEXT NOT NULL,
                company TEXT DEFAULT '',
                job_count INTEGER,
                status TEXT DEFAULT 'pending',
                last_probed_at TEXT,
                PRIMARY KEY (ats, slug)
            )""")
        conn.execute(
            "INSERT INTO directory (ats, slug, status) "
            "VALUES ('lever', 'acme', 'error')")
        conn.commit()
        conn.close()

        conn2 = batd._connect()          # runs the guarded ALTER
        try:
            cols = {r[1] for r in conn2.execute(
                "PRAGMA table_info(directory)")}
            assert "attempts" in cols
            assert conn2.execute(
                "SELECT attempts FROM directory "
                "WHERE ats='lever' AND slug='acme'").fetchone()[0] == 0
        finally:
            conn2.close()

        # idempotent: a second _connect() must not fail or duplicate
        conn3 = batd._connect()
        cols = {r[1] for r in conn3.execute("PRAGMA table_info(directory)")}
        assert "attempts" in cols
        conn3.close()


class TestDaemonRaceGuard:
    def test_manual_batch_refuses_while_daemon_fresh(self, db, monkeypatch,
                                                     tmp_path):
        """R4-opus-review P2: a manual --batch racing the prober daemon
        double-probes rows — run_batch must refuse on a fresh heartbeat
        (unless invoked by the daemon via the env marker)."""
        hb = tmp_path / "heartbeat.txt"
        hb.write_text("2026-08-29T00:00:00 batch=1")
        monkeypatch.setattr(batd, "HEARTBEAT", hb)
        monkeypatch.delenv("ATS_PROBER_DAEMON", raising=False)
        db.execute("INSERT INTO directory (ats, slug) VALUES ('lever', 'x')")
        db.commit()
        monkeypatch.setitem(batd.PROBES, "lever", lambda slug: ("live", 1, ""))
        batd.run_batch(db, None, batch=5, sleep_s=0)
        # refused → row untouched
        assert _row(db, "lever", "x") == ("pending", 0)

    def test_daemon_child_runs_despite_fresh_heartbeat(self, db, monkeypatch,
                                                       tmp_path):
        hb = tmp_path / "heartbeat.txt"
        hb.write_text("2026-08-29T00:00:00 batch=1")
        monkeypatch.setattr(batd, "HEARTBEAT", hb)
        monkeypatch.setenv("ATS_PROBER_DAEMON", "1")
        db.execute("INSERT INTO directory (ats, slug) VALUES ('lever', 'x')")
        db.commit()
        monkeypatch.setitem(batd.PROBES, "lever", lambda slug: ("live", 1, ""))
        batd.run_batch(db, None, batch=5, sleep_s=0)
        assert _row(db, "lever", "x") == ("live", 1)

    def test_stale_heartbeat_allows_manual_run(self, db, monkeypatch,
                                               tmp_path):
        hb = tmp_path / "heartbeat.txt"
        hb.write_text("2026-08-29T00:00:00 batch=1")
        import os
        old = hb.stat().st_mtime - 7200      # 2h old
        os.utime(hb, (old, old))
        monkeypatch.setattr(batd, "HEARTBEAT", hb)
        monkeypatch.delenv("ATS_PROBER_DAEMON", raising=False)
        db.execute("INSERT INTO directory (ats, slug) VALUES ('lever', 'x')")
        db.commit()
        monkeypatch.setitem(batd.PROBES, "lever", lambda slug: ("live", 1, ""))
        batd.run_batch(db, None, batch=5, sleep_s=0)
        assert _row(db, "lever", "x") == ("live", 1)


# ── S50-T2: the four new probes + the refresh mode ─────────────────────
class _FakeResp:
    def __init__(self, status_code=200, text="", json_data=None,
                 exc=None):
        self.status_code = status_code
        self.text = text
        self._json = json_data
        self._exc = exc

    def json(self):
        if self._exc:
            raise self._exc
        return self._json


def _patch_requests(monkeypatch, resp_by_call):
    """Feed probe_x's requests.get/post a scripted response sequence."""
    import types
    calls = []

    class _FakeReq:
        RequestException = batd.requests.RequestException

        def get(self, url, **k):
            calls.append(("get", url, k))
            r = resp_by_call[len(calls) - 1] if len(calls) <= \
                len(resp_by_call) else resp_by_call[-1]
            if isinstance(r, Exception):
                raise r
            return r

        def post(self, url, **k):
            calls.append(("post", url, k))
            r = resp_by_call[len(calls) - 1] if len(calls) <= \
                len(resp_by_call) else resp_by_call[-1]
            if isinstance(r, Exception):
                raise r
            return r

    fake = _FakeReq()
    monkeypatch.setattr(batd, "requests", fake)
    return calls


class TestNewProbes:
    """[S50-T2] each probe's live/dead/error contract, pinned to the
    live-measured shapes (DESIGN-S50 §0, measured 2026-10-30)."""

    def test_workday_live_and_company_is_tenant(self, monkeypatch):
        _patch_requests(monkeypatch, [_FakeResp(
            json_data={"total": 1135})])
        assert batd.probe_workday("santander|wd3|santandercareers") == \
            ("live", 1135, "santander")

    def test_workday_404_and_422_are_dead(self, monkeypatch):
        _patch_requests(monkeypatch, [_FakeResp(status_code=422)])
        assert batd.probe_workday("zz|wd1|zz")[0] == "dead"
        _patch_requests(monkeypatch, [_FakeResp(status_code=404)])
        assert batd.probe_workday("zz|wd1|zz")[0] == "dead"

    def test_workday_connection_error_is_error_never_dead(self,
                                                          monkeypatch):
        # [RA5] a DNS blip must not freeze a live board terminal-dead
        _patch_requests(monkeypatch, [
            batd.requests.RequestException("dns blip")])
        assert batd.probe_workday("nvidia|wd5|ext")[0] == "error"

    def test_bamboohr_live_counts_positions(self, monkeypatch):
        _patch_requests(monkeypatch, [_FakeResp(json_data={
            "departments": [
                {"positions": [{"id": 1}, {"id": 2}]},
                {"positions": [{"id": 3}]},
                {"no": "positions key"},
            ]})])
        assert batd.probe_bamboohr("100percentgroup") == \
            ("live", 3, "")

    def test_bamboohr_blankstate_is_live_zero(self, monkeypatch):
        # the live-with-0-jobs semantics (risk #1): never dead
        _patch_requests(monkeypatch, [_FakeResp(json_data={
            "departments": []})])
        assert batd.probe_bamboohr("somelive") == ("live", 0, "")

    def test_bamboohr_200_empty_is_dead(self, monkeypatch):
        # the wildcard-DNS unknown-tenant answer (live-measured)
        _patch_requests(monkeypatch, [_FakeResp(
            json_data=None,
            exc=ValueError("no body") if None else None)])
        # ValueError from r.json() = the 200-empty shape
        _patch_requests(monkeypatch, [_FakeResp(
            text="", json_data=None)])
        class _JErr(_FakeResp):
            def json(self):
                raise ValueError("Expecting value")
        _patch_requests(monkeypatch, [_JErr()])
        assert batd.probe_bamboohr("zznosuchtenant") == ("dead", 0, "")

    def test_icims_live_with_markers_and_pager(self, monkeypatch):
        html = ('<li class="iCIMS_JobCardItem">x</li>' * 33
                + "<span>Page 1 of 3</span>")
        _patch_requests(monkeypatch, [_FakeResp(text=html)])
        st, count, company = batd.probe_icims("careers-gbrx")
        assert st == "live"
        assert count == 33 + 2 * 50          # the cap-bounded estimate
        assert company == "gbrx"              # careers- prefix stripped

    def test_icims_200_without_markers_is_error(self, monkeypatch):
        # the parking-page guard (a redirect to a marketing page)
        _patch_requests(monkeypatch, [_FakeResp(
            text="<html><body>we moved!</body></html>")])
        assert batd.probe_icims("zz") == ("error", 0, "")

    def test_icims_dead_on_404(self, monkeypatch):
        _patch_requests(monkeypatch, [_FakeResp(status_code=404)])
        assert batd.probe_icims("zz")[0] == "dead"

    def test_paylocity_live_via_pagedata(self, monkeypatch):
        html = ('<script>window.pageData = {"ModuleTitle": "x", '
                '"Jobs": [{"JobId": 1}, {"JobId": 2}]}</script>')
        _patch_requests(monkeypatch, [_FakeResp(text=html)])
        assert batd.probe_paylocity("some-guid") == ("live", 2, "")

    def test_paylocity_200_without_pagedata_is_error(self, monkeypatch):
        # [RA9] the adapter's refuse-case — never live, never dead
        _patch_requests(monkeypatch, [_FakeResp(
            text="<html><body>careers portal moved</body></html>")])
        assert batd.probe_paylocity("wrong-guid") == ("error", 0, "")

    def test_paylocity_pagedata_without_jobs_is_error(self, monkeypatch):
        html = '<script>window.pageData = {"ModuleTitle": "x"}</script>'
        _patch_requests(monkeypatch, [_FakeResp(text=html)])
        assert batd.probe_paylocity("g") == ("error", 0, "")

    def test_paylocity_dead_on_404(self, monkeypatch):
        _patch_requests(monkeypatch, [_FakeResp(status_code=404)])
        assert batd.probe_paylocity("g")[0] == "dead"

    def test_pagedata_extractor_handles_nested_braces(self):
        html = ('window.pageData = {"a": {"b": "}"}, '
                '"Jobs": [1, 2, 3]}')
        assert batd._page_data_jobs(html) == 3


class TestRefreshMode:
    """[S50-T2/RA3] the claim order + the attempts reset + the
    resurrection + the company-preserving UPDATE."""

    def _stamp(self, conn, days_ago=None):
        import datetime as _dt
        if days_ago is None:
            return None
        return (_dt.datetime.now()
                - _dt.timedelta(days=days_ago)).strftime(
                    "%Y-%m-%dT%H:%M:%S")

    def test_pending_outranks_refresh(self, db, monkeypatch):
        db.execute("INSERT INTO directory (ats, slug) "
                   "VALUES ('lever', 'fresh_pending')")
        db.execute(
            "INSERT INTO directory (ats, slug, status, last_probed_at) "
            "VALUES ('greenhouse', 'stale_live', 'live', ?)",
            (self._stamp(db, 50),))
        db.commit()
        got: list = []
        monkeypatch.setattr(batd, "PROBES", {
            "lever": lambda s: (got.append(s), ("live", 1, ""))[1],
            "greenhouse": lambda s: (
                got.append(s), ("live", 1, ""))[1]})
        batd.run_batch(db, None, 10, 0, refresh_days=30,
                       dead_refresh_days=95)
        assert got == ["fresh_pending"]      # pending first, batch=10

    def test_stale_live_claimed_when_no_pending(self, db, monkeypatch):
        db.execute(
            "INSERT INTO directory (ats, slug, status, last_probed_at) "
            "VALUES ('greenhouse', 'stale_live', 'live', ?)",
            (self._stamp(db, 50),))
        db.execute(
            "INSERT INTO directory (ats, slug, status, last_probed_at) "
            "VALUES ('greenhouse', 'fresh_live', 'live', ?)",
            (self._stamp(db, 1),))
        db.commit()
        got: list = []
        monkeypatch.setattr(batd, "PROBES", {"greenhouse": lambda s: (
            got.append(s), ("live", 5, ""))[1]})
        batd.run_batch(db, None, 10, 0, refresh_days=30,
                       dead_refresh_days=95)
        assert got == ["stale_live"]          # only the stale row claims

    def test_dead_resurrection_flips_live(self, db, monkeypatch):
        db.execute(
            "INSERT INTO directory (ats, slug, status, last_probed_at, "
            "attempts) VALUES ('lever', 'backfromdead', 'dead', ?, 3)",
            (self._stamp(db, 100),))
        db.commit()
        monkeypatch.setattr(batd, "PROBES", {"lever": lambda s: ("live", 7, "")})
        batd.run_batch(db, None, 10, 0, refresh_days=30,
                       dead_refresh_days=95)
        row = db.execute(
            "SELECT status, job_count, attempts FROM directory "
            "WHERE slug='backfromdead'").fetchone()
        assert row[0] == "live" and row[1] == 7
        assert row[2] == 1                    # reset at claim, +1 probe

    def test_error_rollover_reclaims_capped_errors(self, db,
                                                   monkeypatch):
        # [RA6] the iCIMS parking-page class: attempts=2 error rows
        # aged past the window re-enter via the rollover
        db.execute(
            "INSERT INTO directory (ats, slug, status, last_probed_at, "
            "attempts) VALUES ('icims', 'parked', 'error', ?, 2)",
            (self._stamp(db, 100),))
        db.commit()
        got: list = []
        monkeypatch.setattr(batd, "PROBES", {"icims": lambda s: (
            got.append(s), ("dead", 0, ""))[1]})
        batd.run_batch(db, None, 10, 0, refresh_days=30,
                       dead_refresh_days=95)
        assert got == ["parked"]

    def test_company_never_clobbered_by_empty_probe(self, db,
                                                     monkeypatch):
        # [RA4] the probe returns '' — the learned name survives
        db.execute(
            "INSERT INTO directory (ats, slug, company, status, "
            "last_probed_at) VALUES ('paylocity', 'guid1', "
            "'Mesa County Public Library District', 'live', ?)",
            (self._stamp(db, 50),))
        db.commit()
        monkeypatch.setattr(batd, "PROBES", {"paylocity": lambda s: ("live", 4, "")})
        batd.run_batch(db, None, 10, 0, refresh_days=30,
                       dead_refresh_days=95)
        row = db.execute(
            "SELECT company FROM directory WHERE slug='guid1'").fetchone()
        assert row[0] == "Mesa County Public Library District"

    def test_company_updated_when_probe_returns_a_name(self, db,
                                                       monkeypatch):
        db.execute(
            "INSERT INTO directory (ats, slug, company, status, "
            "last_probed_at) VALUES ('greenhouse', 'gh1', '', "
            "'live', ?)", (self._stamp(db, 50),))
        db.commit()
        monkeypatch.setattr(batd, "PROBES", {"greenhouse": lambda s: ("live", 4, "Acme Inc")})
        batd.run_batch(db, None, 10, 0, refresh_days=30,
                       dead_refresh_days=95)
        row = db.execute(
            "SELECT company FROM directory WHERE slug='gh1'").fetchone()
        assert row[0] == "Acme Inc"

    def test_seeded_ats_subset_of_probes_pin(self):
        # [RA16] a deploy skew would mass-kill a platform's rows
        for ats, fname, _ in [
                ("ashby", "ashby_companies.json", None),
                ("greenhouse", "greenhouse_companies.json", None),
                ("lever", "lever_companies.json", None),
                ("bamboohr", "bamboohr_companies.json", None),
                ("icims", "icims_companies.json", None),
                ("paylocity", "paylocity_companies_clean.json", "name"),
                ("workday", "workday_companies.json", None)]:
            assert ats in batd.PROBES, \
                f"{ats} is seeded but has no probe (mass-kill risk)"


class _S56Resp:
    """A requests.Response stand-in with url/content (the redirect-aware
    probes read those; the base _FakeResp carries neither)."""

    def __init__(self, status_code=200, text="", url="https://jobs.jobvite.com/x",
                 content=None):
        self.status_code = status_code
        self.text = text
        self.url = url
        self.content = content if content is not None else text.encode()


class TestS56DiscoveryProbes:
    """[S56] the Scenario-2 discovery contracts, pinned to the
    live-measured shapes (AUDIT-S56 §B, measured 2026-12-21)."""

    def test_jobvite_invalid_redirect_is_dead(self, monkeypatch):
        # the verified dead-marker: unknown tenants land on the support
        # page with invalid=1 (200-redirect, NOT a 404)
        _patch_requests(monkeypatch, [_S56Resp(
            url="https://www.jobvite.com/support/job-seeker-support"
                "?invalid=1")])
        assert batd.probe_jobvite("not-a-tenant")[0] == "dead"

    def test_jobvite_board_with_markers_is_live(self, monkeypatch):
        body = "x" * 6000 + ' "jobId" '
        _patch_requests(monkeypatch, [_S56Resp(text=body)])
        assert batd.probe_jobvite("hunterdouglas") == ("live", 0, "")

    def test_jobvite_parked_shell_is_dead(self, monkeypatch):
        _patch_requests(monkeypatch, [_S56Resp(text="x" * 300)])
        assert batd.probe_jobvite("parked")[0] == "dead"

    def test_jobvite_markerless_board_is_shell(self, monkeypatch):
        _patch_requests(monkeypatch, [_S56Resp(text="y" * 7000)])
        assert batd.probe_jobvite("empty-board") == ("shell", 0, "")

    def test_jobvite_request_error_is_error(self, monkeypatch):
        _patch_requests(monkeypatch, [
            batd.requests.RequestException("net")])
        assert batd.probe_jobvite("x")[0] == "error"

    def test_taleo_live_with_jobs_marker(self, monkeypatch):
        body = "z" * 25000 + "Showing 30 jobs"
        _patch_requests(monkeypatch, [_S56Resp(text=body)])
        assert batd.probe_taleo("encompasshealth|ext_all") == \
            ("live", 30, "")

    def test_taleo_redirect_shell_is_shell(self, monkeypatch):
        _patch_requests(monkeypatch, [_S56Resp(text="htmlredirection")])
        assert batd.probe_taleo("nexcom|nex") == ("shell", 0, "")

    def test_taleo_404_is_dead(self, monkeypatch):
        _patch_requests(monkeypatch, [_S56Resp(status_code=404)])
        assert batd.probe_taleo("gone|sec")[0] == "dead"

    def test_taleo_missing_pipe_is_error_never_dead(self, monkeypatch):
        # malformed seed row: error, not dead (never terminal on shape)
        _patch_requests(monkeypatch, [_S56Resp(text="z" * 30000)])
        assert batd.probe_taleo("nopipe") == ("error", 0, "")

    def test_workable_census_live_and_counts(self, monkeypatch, tmp_path):
        s56 = tmp_path / "s56"
        s56.mkdir()
        (s56 / "workable_feed.json").write_text(
            '{"Dawn Aerospace": 12, "Tech Firefly": 3}')
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        # company echoes the slug (the name IS the identity on the
        # feed platform — the [RA4] name-preservation pattern)
        assert batd.probe_workable("Dawn Aerospace") == \
            ("live", 12, "Dawn Aerospace")
        assert batd.probe_workable("Tech Firefly") == \
            ("live", 3, "Tech Firefly")

    def test_workable_missing_company_is_shell_not_dead(self, monkeypatch,
                                                       tmp_path):
        # [S56r] absence-from-census is NOT departure evidence (the
        # census re-runs; the feed fetch can truncate) — re-check class
        s56 = tmp_path / "s56"
        s56.mkdir()
        (s56 / "workable_feed.json").write_text('{"A": 1}')
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        assert batd.probe_workable("Departed Co")[0] == "shell"

    def test_workable_lookup_is_normalization_tolerant(self, monkeypatch,
                                                        tmp_path):
        # [S56r] 'blueground' must find 'Blueground' (the census keys
        # are display names; the pending pools arrive slug-ized)
        s56 = tmp_path / "s56"
        s56.mkdir()
        (s56 / "workable_feed.json").write_text('{"Blueground": 7}')
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        assert batd.probe_workable("blueground") == ("live", 7, "Blueground")

    def test_workable_wrong_shape_file_is_error(self, monkeypatch, tmp_path):
        s56 = tmp_path / "s56"
        s56.mkdir()
        (s56 / "workable_feed.json").write_text('[{"company": "A"}]')
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        assert batd.probe_workable("A")[0] == "error"

    def test_taleo_count_is_comma_safe(self, monkeypatch):
        body = "z" * 25000 + "Showing 1,864 jobs"
        _patch_requests(monkeypatch, [_S56Resp(text=body)])
        assert batd.probe_taleo("encompasshealth|ext_all") == \
            ("live", 1864, "")

    def test_workable_missing_census_file_is_error(self, monkeypatch,
                                                   tmp_path):
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        assert batd.probe_workable("Anyone")[0] == "error"


class TestSeedS56:
    """[S56] the discovery import: verified-live rows land live+counted,
    dead rows get resurrected (the S54 craigslist-refresh class), the
    pending pools land pending, and the import is idempotent."""

    def _write_s56(self, tmp_path):
        s56 = tmp_path / "s56"
        s56.mkdir(exist_ok=True)
        (s56 / "gh_cc_verified.json").write_text(
            '{"newboard": {"jobs": 9, "company": "NewBoard Inc"}, '
            '"olddead": {"jobs": 4, "company": ""}}')
        (s56 / "lever_cc_verified.json").write_text(
            '{"levernew": {"jobs": 2, "company": ""}}')
        (s56 / "ashby_cc_verified.json").write_text('{}')
        (s56 / "taleo_verified.json").write_text(
            '{"uiowa|2b": 767}')
        (s56 / "workable_feed.json").write_text('{"Acme Feed Co": 5}')
        (s56 / "pending_cc.json").write_text(
            '{"icims": ["p1", "p2"], "bamboohr": ["b1"]}')
        return s56

    def test_verified_live_lands_live_with_count(self, db, monkeypatch,
                                                 tmp_path):
        self._write_s56(tmp_path)
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        batd.seed_s56(db)
        row = db.execute("SELECT status, job_count, company, "
                         "last_probed_at FROM directory WHERE "
                         "ats='greenhouse' AND slug='newboard'").fetchone()
        assert row[0] == "live" and row[1] == 9 and row[2] == "NewBoard Inc"
        assert row[3]  # stamped

    def test_dead_row_resurrects_to_live(self, db, monkeypatch, tmp_path):
        db.execute("INSERT INTO directory (ats, slug, status) "
                   "VALUES ('greenhouse', 'olddead', 'dead')")
        db.commit()
        self._write_s56(tmp_path)
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        batd.seed_s56(db)
        row = db.execute("SELECT status, job_count FROM directory "
                         "WHERE ats='greenhouse' AND slug='olddead'"
                         ).fetchone()
        assert row == ("live", 4)

    def test_pending_pool_lands_pending(self, db, monkeypatch, tmp_path):
        self._write_s56(tmp_path)
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        batd.seed_s56(db)
        rows = db.execute("SELECT status FROM directory WHERE "
                          "ats='icims' AND slug IN ('p1','p2')"
                          ).fetchall()
        assert [r[0] for r in rows] == ["pending", "pending"]

    def test_workable_rows_land_live_from_feed(self, db, monkeypatch,
                                               tmp_path):
        self._write_s56(tmp_path)
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        batd.seed_s56(db)
        row = db.execute("SELECT status, job_count FROM directory "
                          "WHERE ats='workable' AND "
                          "slug='Acme Feed Co'").fetchone()
        assert row == ("live", 5)

    def test_taleo_pair_lands_live(self, db, monkeypatch, tmp_path):
        self._write_s56(tmp_path)
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        batd.seed_s56(db)
        row = db.execute("SELECT status, job_count FROM directory "
                          "WHERE ats='taleo' AND slug='uiowa|2b'"
                         ).fetchone()
        assert row == ("live", 767)

    def test_idempotent_rerun(self, db, monkeypatch, tmp_path):
        self._write_s56(tmp_path)
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        batd.seed_s56(db)
        n1 = db.execute("SELECT COUNT(*) FROM directory").fetchone()[0]
        batd.seed_s56(db)
        n2 = db.execute("SELECT COUNT(*) FROM directory").fetchone()[0]
        assert n1 == n2

    def test_live_rows_not_downgraded_by_rerun(self, db, monkeypatch,
                                               tmp_path):
        # a row already live must stay live (no dead-flip on re-import)
        self._write_s56(tmp_path)
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        batd.seed_s56(db)
        db.execute("UPDATE directory SET job_count=99 WHERE "
                   "ats='greenhouse' AND slug='newboard'")
        db.commit()
        batd.seed_s56(db)
        row = db.execute("SELECT status, job_count FROM directory "
                         "WHERE ats='greenhouse' AND slug='newboard'"
                         ).fetchone()
        assert row[0] == "live"


class TestS56PoolProbePin:
    """[S56r] the RA16 law for the s56 pools: NEVER seed an ATS the
    PROBES registry can't classify — a probe-less pending row is a
    dead-on-arrival row (the review's mass-kill finding)."""

    def test_pending_pools_covered_by_probes(self, tmp_path):
        import json as _json
        pc = (_INGEST / "data" / "ats_seed" / "s56" /
              "pending_cc.json")
        if not pc.exists():
            pytest.skip("pending pool file not shipped")
        pools = _json.loads(pc.read_text())
        missing = [a for a in pools if a not in batd.PROBES]
        assert not missing, f"probe-less pools seeded: {missing}"

    def test_verified_seed_platforms_covered_by_probes(self, tmp_path):
        import json as _json
        s56 = _INGEST / "data" / "ats_seed" / "s56"
        for fname, ats in (("gh_cc_verified.json", "greenhouse"),
                           ("lever_cc_verified.json", "lever"),
                           ("ashby_cc_verified.json", "ashby"),
                           ("taleo_verified.json", "taleo"),
                           ("workable_feed.json", "workable")):
            p = s56 / fname
            if not p.exists():
                continue
            assert ats in batd.PROBES, f"{fname} seeds unprobed {ats}"
