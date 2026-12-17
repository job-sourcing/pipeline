"""test_s55_source_health.py — [S55] the source-health audit pins.

The S55 full-pipeline + sourcing-strategy audit (AUDIT-S55.md) found
three fixable seams, pinned here (all hermetic, no network):

  1. the pm l0 date bug (the F8 twin): project_l0's posted fallback
     sliced the relative 'postedOn' garbage ('6 Days Ago'[-10:],
     'sted Today') while gen fixed the same seam in S49-B — 62 pm
     bundle rows shipped garbage dates.
  2. fetch_jooble's zenrows fallback: the Azure-egress block (jooble
     403s the GHA runner; the dmm bundle's 2,723 rows decaying to
     zero) — page 1 rides zenrows POST, budget-bounded per run,
     verdict discloses the transport.
  3. fetch_wn (WorkingNomads): the never-built long-tail class, keyless
     feed, row shape + honest verdicts.
  4. the s54 audit instrument's clone-artifact stamp fix (git commit
     date floors the mtime for tracked files).
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "scripts"))

import role_sweep as rs  # noqa: E402


# ── 1. the pm l0 date fix (F8's twin) ──────────────────────────────────────

def test_pm_l0_posted_uses_earliest_evidence(monkeypatch, tmp_path):
    bundle = tmp_path / "jobs.json"
    bundle.write_text('{"jobs": ['
                      '{"title": "Product Manager", "company": "Acme",'
                      ' "earliestEvidenceDate": "2026-11-11",'
                      ' "postedOn": "Posted 5 Days Ago"},'
                      '{"title": "Product Lead", "company": "Beta",'
                      ' "postedOn": "Posted 30+ Days Ago"},'
                      '{"title": "Product Analyst", "company": "Gamma",'
                      ' "firstPublishedIso": "",'
                      ' "earliestEvidenceDate": "",'
                      ' "postedOn": "Posted Today"}]}')
    monkeypatch.setattr(rs, "BUNDLE", bundle)
    rows, v = rs.project_l0()
    assert v == "ok"
    by_company = {r["company"]: r.get("posted", "") for r in rows}
    assert by_company["Acme"] == "2026-11-11"      # the ISO evidence wins
    assert by_company["Beta"] == ""                 # honestly dateless
    assert by_company["Gamma"] == ""                # never the garbage slice
    for p in by_company.values():
        assert "Ago" not in p and "Today" not in p and "sted" not in p


# ── 2. the jooble zenrows fallback ────────────────────────────────────────

class _HttpErr(Exception):
    pass


def test_jooble_zenrows_fallback(monkeypatch):
    monkeypatch.setattr(rs, "_env",
                        lambda n: "K" if n == "JOOBLE_API_KEY" else "")
    seen = {"http": 0, "zr": 0}

    def fake_http(url, data=None, headers=None, timeout=30):
        seen["http"] += 1
        raise _HttpErr("azure-blocked")

    def fake_zr(url, *, json_body=None, method=None, **kw):
        seen["zr"] += 1
        assert "jooble.org/api/" in url
        assert method == "POST" and json_body["page"] == 1
        return {"jobs": [{"title": "PM", "company": "C",
                          "location": "NY", "link": "https://j/1",
                          "snippet": "s"}]}
    monkeypatch.setattr(rs, "_http_json", fake_http)
    import jobsearch.transport as t
    monkeypatch.setattr(t, "zenrows_fetch_json", fake_zr)
    rows, v = rs.fetch_jooble(["product manager"])
    assert rows and rows[0]["source"] == "jooble"
    assert v == "ok:zenrows"                     # transport disclosed
    assert seen["zr"] == 1                        # page 1 only


def test_jooble_zenrows_budget_bounded(monkeypatch):
    monkeypatch.setattr(rs, "_env",
                        lambda n: "K" if n == "JOOBLE_API_KEY" else "")
    monkeypatch.setattr(rs, "_http_json",
                        lambda *a, **kw: (_ for _ in ()).throw(
                            _HttpErr("blocked")))
    import jobsearch.transport as t
    def fake_zr(url, *, json_body=None, method=None, **kw):
        return {"jobs": []}
    monkeypatch.setattr(t, "zenrows_fetch_json", fake_zr)
    rows, v = rs.fetch_jooble(["q%d" % i for i in range(30)])
    # budget exhausted at the 26th query: the honest error verdict
    assert v == "error:page1:q25:_HttpErr"


def test_jooble_direct_ok_no_zenrows(monkeypatch):
    monkeypatch.setattr(rs, "_env",
                        lambda n: "K" if n == "JOOBLE_API_KEY" else "")
    monkeypatch.setattr(rs, "_http_json",
                        lambda url, data=None, headers=None, timeout=30:
                        {"jobs": []})             # direct answers
    import jobsearch.transport as t
    def no_zr(*a, **kw):
        raise AssertionError("zenrows must not fire when direct works")
    monkeypatch.setattr(t, "zenrows_fetch_json", no_zr)
    rows, v = rs.fetch_jooble(["product manager"])
    assert v == "ok"


# ── 3. fetch_wn row shape ────────────────────────────────────────────────

def test_fetch_wn_shape(monkeypatch):
    feed = [{"title": "Remote PM", "company_name": "Acme",
             "location": "Worldwide", "url":
             "https://www.workingnomads.com/job/go/2101778/",
             "pub_date": "2026-12-16T02:51:56-05:00",
             "description": "full JD text"},
            {"title": "", "company_name": "skipme"},
            {"title": "Another", "company_name": "B"}]
    monkeypatch.setattr(rs, "_http_json",
                        lambda url, **kw: feed)
    rows, v = rs.fetch_wn()
    assert v == "ok" and len(rows) == 2
    r = rows[0]
    assert r["source"] == "wn" and r["layer"] == "l2"
    assert r["posted"] == "2026-12-16"
    assert r["rid"] == "2101778"
    assert r["desc"] == "full JD text"


def test_fetch_wn_dead_fail_soft(monkeypatch):
    monkeypatch.setattr(rs, "_http_json",
                        lambda url, **kw: (_ for _ in ()).throw(
                            _HttpErr("net")))
    rows, v = rs.fetch_wn()
    assert rows == [] and v == "error:_HttpErr"


# ── 4. the audit instrument's clone-artifact stamp ────────────────────────

def test_data_stamp_prefers_git_date():
    import s54_collection_audit as s54
    import subprocess
    p = s54.REPO / "ingest/data/census/smb_lookup_manifest.json"
    stamp = s54._data_stamp(p)
    g = subprocess.run(
        ["git", "log", "-1", "--format=%cs", "--", str(p)],
        cwd=str(s54.REPO), capture_output=True, text=True,
        timeout=15).stdout.strip()
    assert g and stamp == min(
        datetime.fromtimestamp(p.stat().st_mtime,
                               timezone.utc).date().isoformat(), g)
