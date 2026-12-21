"""[S57] the second-pass discovery round's pins.

Covers the three new seams this round shipped:
  1. the five NEW probe contracts (personio / teamtailor / jazzhr /
     recruitee / pinpoint) — the RA16 unlock: a pool seeds only when a
     probe exists, and these five were the pools S56 had to drop;
  2. seed_s57 — the verified-live import (live + counted + stamped), the
     dead→live resurrection, the pending pools, and the probe-less drop;
  3. the CC extraction law (the path/sub modes the seek harvester uses).
"""
import importlib.util
import json
from pathlib import Path

import pytest

_INGEST = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "build_ats_directory", _INGEST / "scripts" / "build_ats_directory.py")
batd = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(batd)


class _Resp:
    """A requests.Response stand-in (status/text/url/content)."""

    def __init__(self, status_code=200, text="", url="https://x.example/",
                 content=None):
        self.status_code = status_code
        self.text = text
        self.url = url
        self.content = content if content is not None else text.encode()

    def json(self):
        import json as _json
        return _json.loads(self.text)


def _patch_requests(monkeypatch, resp_by_call):
    """Script THIS module's `requests` (each test file loads its own
    build_ats_directory instance — patching another module's would let
    the probes hit the live network)."""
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

    monkeypatch.setattr(batd, "requests", _FakeReq())
    return calls


# ── 1. the new probe contracts ─────────────────────────────────────────────

class TestPersonioProbe:
    """{slug}.jobs.personio.com/xml — the feed root is <workzag-jobs> and
    the postings are <position> elements carrying a <subcompany>."""

    XML = ("<?xml version='1.0'?><workzag-jobs>"
           "<position><id>1</id><subcompany>Acme GmbH</subcompany>"
           "<name>Engineer</name></position>"
           "<position><id>2</id><subcompany>Acme GmbH</subcompany>"
           "<name>Designer</name></position></workzag-jobs>")

    def test_live_counts_positions_and_company(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(text=self.XML)])
        assert batd.probe_personio("acme") == ("live", 2, "Acme GmbH")

    def test_zero_job_wrapper_is_live_zero(self, monkeypatch):
        # a real tenant with no open roles still serves the wrapper —
        # never dead (the census-as-probe law)
        _patch_requests(monkeypatch, [_Resp(
            text="<?xml version='1.0'?><workzag-jobs></workzag-jobs>")])
        assert batd.probe_personio("acme") == ("live", 0, "")

    def test_html_parking_page_is_dead(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(
            text="<!DOCTYPE html><html><head><title>404</title></head>")])
        assert batd.probe_personio("acme")[0] == "dead"

    def test_404_is_dead(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(status_code=404)])
        assert batd.probe_personio("acme") == ("dead", 0, "")

    def test_500_is_error_never_dead(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(status_code=500)])
        assert batd.probe_personio("acme")[0] == "error"


class TestTeamtailorProbe:
    """{slug}.teamtailor.com/jobs.json — a JSON FEED; postings = items[]."""

    def test_live_counts_items(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(text=json.dumps({
            "version": "https://jsonfeed.org/version/1.1",
            "title": "Edurio",
            "items": [{"id": 1}, {"id": 2}, {"id": 3}]}))])
        assert batd.probe_teamtailor("edurio") == ("live", 3, "Edurio")

    def test_empty_items_is_live_zero(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(text=json.dumps(
            {"title": "Edurio", "items": []}))])
        assert batd.probe_teamtailor("edurio") == ("live", 0, "Edurio")

    def test_html_answer_is_dead(self, monkeypatch):
        # no JSON at this host = no tenant
        _patch_requests(monkeypatch, [_Resp(text="<html>parking</html>")])
        assert batd.probe_teamtailor("edurio")[0] == "dead"

    def test_404_is_dead(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(status_code=404)])
        assert batd.probe_teamtailor("edurio") == ("dead", 0, "")


class TestJazzhrProbe:
    """{slug}.applytojob.com — an INACTIVE tenant serves a 200 page titled
    "JazzHR - Inactive Career Page" → shell, never live."""

    def test_inactive_page_is_shell(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(
            text="<title>JazzHR - Inactive Career Page</title>")])
        assert batd.probe_jazzhr("acme") == ("shell", 0, "")

    def test_active_page_counts_apply_links(self, monkeypatch):
        # a real JazzHR page carries the provider's own branding in the
        # markup — the parking-page gate keys on it
        body = ("<html><title>Acme - Career Page</title>"
                "<p>Powered by JazzHR</p>"
                + "".join(f'<a href="/apply/{i}">job</a>'
                          for i in range(5)) + "</html>")
        _patch_requests(monkeypatch, [_Resp(text=body)])
        assert batd.probe_jazzhr("acme") == ("live", 5, "")

    def test_provider_parking_page_is_dead(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(
            text="<html><title>Domain parked</title></html>")])
        assert batd.probe_jazzhr("acme")[0] == "dead"

    def test_404_is_dead(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(status_code=404)])
        assert batd.probe_jazzhr("acme") == ("dead", 0, "")


class TestRecruiteeProbe:
    """{slug}.recruitee.com — SSR HTML; the live proof is an offer link."""

    def test_live_counts_distinct_offer_ids(self, monkeypatch):
        body = ('<html>careers <a href="/job/1/x">a</a>'
                '<a href="/job/1/x">a</a><a href="/job/2/y">b</a></html>')
        _patch_requests(monkeypatch, [_Resp(text=body)])
        assert batd.probe_recruitee("acme") == ("live", 2, "")

    def test_no_markers_is_dead(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(
            text="<html><title>Buy this domain</title></html>")])
        assert batd.probe_recruitee("acme")[0] == "dead"

    def test_404_is_dead(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(status_code=404)])
        assert batd.probe_recruitee("acme") == ("dead", 0, "")


class TestPinpointProbe:
    """{slug}.pinpointhq.com — JSON at /api/jobs, SSR fallback."""

    def test_json_list_counts(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(
            text=json.dumps([{"id": 1}, {"id": 2}]))])
        assert batd.probe_pinpoint("acme") == ("live", 2, "")

    def test_dict_jobs_key_counts(self, monkeypatch):
        payload = json.dumps({"jobs": [{"id": 1}]})
        _patch_requests(monkeypatch, [_Resp(text=payload)])
        assert batd.probe_pinpoint("acme") == ("live", 1, "")

    def test_ssr_fallback_counts_links(self, monkeypatch):
        _patch_requests(monkeypatch, [
            _Resp(status_code=404),                       # /api/jobs
            _Resp(text='<html>pinpoint <a href="/job/9">x</a></html>')])
        assert batd.probe_pinpoint("acme") == ("live", 1, "")

    def test_404_is_dead(self, monkeypatch):
        _patch_requests(monkeypatch, [_Resp(status_code=404)])
        assert batd.probe_pinpoint("acme")[0] == "dead"


# ── 2. seed_s57 ─────────────────────────────────────────────────────────────

class TestSeedS57:
    """The second-pass import: verified rows land live + counted + stamped;
    dead/error rows resurrect; pending pools land pending; a probe-less
    pool is dropped (the RA16 law); idempotent."""

    def _write_s57(self, tmp_path, files):
        s57 = tmp_path / "s57"
        s57.mkdir(exist_ok=True)
        for name, data in files.items():
            (s57 / name).write_text(json.dumps(data))
        return s57

    def _conn(self, tmp_path):
        # _connect() reads the module-level DB_PATH — point it at a scratch
        # DB so the pins never touch the production directory
        batd.DB_PATH = tmp_path / "dir.db"
        return batd._connect()

    def test_verified_rows_land_live_counted(self, monkeypatch, tmp_path):
        self._write_s57(tmp_path, {
            "bamboohr_verified.json": {"acme": {"jobs": 12, "company": "Acme"}}})
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        conn = self._conn(tmp_path)
        try:
            batd.seed_s57(conn)
            row = conn.execute(
                "SELECT status, job_count, company FROM directory "
                "WHERE ats='bamboohr' AND slug='acme'").fetchone()
            assert row == ("live", 12, "Acme")
        finally:
            conn.close()

    def test_dead_row_resurrects_on_new_evidence(self, monkeypatch, tmp_path):
        self._write_s57(tmp_path, {
            "personio_verified.json": {"acme": {"jobs": 4, "company": ""}}})
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        conn = self._conn(tmp_path)
        try:
            conn.execute(
                "INSERT INTO directory (ats, slug, status, job_count) "
                "VALUES ('personio','acme','dead',0)")
            conn.commit()
            batd.seed_s57(conn)
            row = conn.execute(
                "SELECT status, job_count FROM directory "
                "WHERE ats='personio' AND slug='acme'").fetchone()
            assert row == ("live", 4)
        finally:
            conn.close()

    def test_probe_less_pool_is_dropped(self, monkeypatch, tmp_path, capsys):
        # the RA16 law: a pool with no probe contract must NOT seed —
        # otherwise the drain dead-classifies it evidence-free
        self._write_s57(tmp_path, {
            "pending_cc.json": {"mokahr": ["a", "b"],
                                "personio": ["c"]}})   # personio HAS a probe
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        conn = self._conn(tmp_path)
        try:
            batd.seed_s57(conn)
            n_mok = conn.execute(
                "SELECT COUNT(*) FROM directory WHERE ats='mokahr'"
            ).fetchone()[0]
            n_per = conn.execute(
                "SELECT COUNT(*) FROM directory WHERE ats='personio'"
            ).fetchone()[0]
            assert (n_mok, n_per) == (0, 1)
            out = capsys.readouterr().out
            assert "probe-less" in out
        finally:
            conn.close()

    def test_pending_row_is_upgraded_by_verified_evidence(self, monkeypatch,
                                                          tmp_path):
        # the S57 re-seed finding: INSERT OR IGNORE silently drops the
        # verified counts when the row arrived as PENDING — the UPDATE's
        # pending arm is what saves the drain the re-probe
        self._write_s57(tmp_path, {
            "teamtailor_verified.json": {"acme": {"jobs": 7, "company": "Acme"}}})
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        conn = self._conn(tmp_path)
        try:
            conn.execute(
                "INSERT INTO directory (ats, slug, status) "
                "VALUES ('teamtailor','acme','pending')")
            conn.commit()
            batd.seed_s57(conn)
            row = conn.execute(
                "SELECT status, job_count, company FROM directory "
                "WHERE ats='teamtailor' AND slug='acme'").fetchone()
            assert row == ("live", 7, "Acme")
        finally:
            conn.close()

    def test_live_row_with_empty_count_is_filled(self, monkeypatch, tmp_path):
        self._write_s57(tmp_path, {
            "ashby_verified.json": {"acme": {"jobs": 9, "company": ""}}})
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        conn = self._conn(tmp_path)
        try:
            conn.execute(
                "INSERT INTO directory (ats, slug, status, job_count) "
                "VALUES ('ashby','acme','live',0)")
            conn.commit()
            batd.seed_s57(conn)
            n = conn.execute(
                "SELECT job_count FROM directory "
                "WHERE ats='ashby' AND slug='acme'").fetchone()[0]
            assert n == 9
        finally:
            conn.close()

    def test_import_is_idempotent(self, monkeypatch, tmp_path):
        files = {"ashby_verified.json": {"acme": {"jobs": 3, "company": ""}}}
        self._write_s57(tmp_path, files)
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path)
        conn = self._conn(tmp_path)
        try:
            batd.seed_s57(conn)
            batd.seed_s57(conn)
            n = conn.execute(
                "SELECT COUNT(*) FROM directory WHERE ats='ashby'"
            ).fetchone()[0]
            assert n == 1
        finally:
            conn.close()

    def test_missing_dir_is_a_noop(self, monkeypatch, tmp_path):
        monkeypatch.setattr(batd, "SEED_DIR", tmp_path / "nope")
        conn = self._conn(tmp_path)
        try:
            batd.seed_s57(conn)          # must not raise
        finally:
            conn.close()


# ── 3. the extraction law ───────────────────────────────────────────────────

class TestSeekExtraction:
    """The seek harvester's slug extraction: pathN takes path component N,
    subN skips N host labels, and the slug charset gate keeps junk out."""

    @pytest.fixture(scope="class")
    def seek(self):
        import sys
        sys.path.insert(0, "/home/z/work/jsr/scripts")
        import s57_cc_seek
        return s57_cc_seek

    def test_path_modes(self, seek):
        assert seek.slug_of("io,greenhouse,boards)/acme", "path") == "acme"
        assert seek.slug_of("io,greenhouse,boards)/acme/jobs/1", "path") == \
            "acme"
        assert seek.slug_of(
            "io,greenhouse,boards-api)/v1/boards/acme", "path3") == "acme"
        assert seek.slug_of(
            "com,ashbyhq,api)/posting-api/job-board/acme", "path3") == "acme"

    def test_sub_modes(self, seek):
        assert seek.slug_of("com,bamboohr,acme)", "sub") == "acme"
        assert seek.slug_of("com,trakstar,hire,acme)", "sub3") == "acme"
        assert seek.slug_of("de,personio,jobs,acme)", "sub3") == "acme"
        assert seek.slug_of("com,myworkdayjobs,acme)", "sub-wd") == "acme"

    def test_infra_and_junk_are_rejected(self, seek):
        assert seek.slug_of("com,bamboohr,www)", "sub") is None
        assert seek.slug_of("com,bamboohr,api)", "sub") is None
        assert seek.slug_of("com,myworkdayjobs,wd1)", "sub-wd") is None
        assert seek.slug_of("io,greenhouse,boards)/robots.txt", "path") is None
        # the charset gate: a 63+ char path is not a slug, neither is an
        # uppercase blob or an empty component
        assert seek.slug_of("io,greenhouse,boards)/" + "a" * 70, "path") is None
        assert seek.slug_of("io,greenhouse,boards)/Acme", "path") is None

    def test_query_and_fragment_stripped(self, seek):
        assert seek.slug_of(
            "com,rippling,ats)/acme?x=1", "path") == "acme"
