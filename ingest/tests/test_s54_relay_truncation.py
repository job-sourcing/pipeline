"""test_s54_relay_truncation.py — [S54-A] the truncated-body wall pins.

The live incident (probed 2026-12-16): the netlify relay's inline_body
caps at 32KB; the blob retrieval 401s across the whole 64-base fleet
(the sites live on OTHER netlify accounts — no single PAT reads their
blobs; the agent-fetch-kit redesign is the durable fix, an owner item).
Every firecrawl response larger than the cap arrived as a 32KB prefix
CUT MID-STRING — fc_api json.loads'd it and reported an un-actionable
"relay:bad-json". Three consumers were quietly degraded by this wall:

  * the gj lanes (gj-board-watch + gj-dormant-watch, red since Nov-18:
    ALSO the dead-first-key bug — 17/18 fleet keys at 0 credits while
    a live key sat at index 6; the gjobs adapter took key[0] only)
  * role_sweep's L3 google-jobs layer (fetch_gj_role: ~2 rows of dmm's
    12,855 — the layer has been effectively dead across ALL FOUR role
    families)
  * usajobs' relay leg (relay:bad-json per sweep envelope)

Pins here (all mock-level, no network):
  1. fc_api's distinct verdict: relay:truncated-body (test_s51 twins
     cover the blob-success path)
  2. the gjobs adapter's key rotation + shrink ladder (test_s33 twins)
  3. role_sweep._fc_scrape's shrink ladder — the L3 revival seam
  4. the eveenergy li_variants punctuation fix (the dormant-lane
     variant-mismatch red of Dec-7)
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jobsearch import vendor_relay as vr  # noqa: E402
from jobsearch.config import Config  # noqa: E402
from jobsearch.sources import site_boards  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent
                        / "scripts"))
import role_sweep as rs  # noqa: E402


# ── 3. role_sweep._fc_scrape: the shrink ladder ─────────────────────────────

class TestGtmExhaustiveness:
    """[S54-C] the DMM-pattern audit round: the missing role classes
    (the owner's "did we miss any roles, e.g. solution architect?" —
    the architect was already CORE; the audit found the cloud-vendor
    pre-sales namings + the renewal/tooling spine missing)."""

    def test_solution_architect_is_core(self):
        """The owner's named example — pinned: it was NEVER missing
        (CORE #3); the exhaustive round keeps it verifiable."""
        from jobsearch.rolefamilies import GTM_QUERY_CORE
        assert "solutions architect" in GTM_QUERY_CORE

    def test_the_new_tail_classes_present(self):
        from jobsearch.rolefamilies import GTM_QUERY_TAIL
        for q in ("customer engineer", "value engineer",
                  "renewals manager", "customer success architect",
                  "salesforce administrator", "crm administrator",
                  "hubspot administrator", "presales manager",
                  "technical program manager", "partner engineer",
                  "marketing operations manager",
                  "professional services manager"):
            assert q in GTM_QUERY_TAIL, q

    def test_new_gate_classes(self):
        from jobsearch.rolefamilies import classify_gtm
        for title, want in (("Customer Engineer", "gtm"),
                            ("Value Engineer", "gtm"),
                            ("Renewals Manager", "gtm"),
                            ("Salesforce Administrator", "gtm"),
                            ("Customer Success Architect", "gtm")):
            fam, _ = classify_gtm(title)
            assert fam == want, f"{title!r} → {fam}"

    def test_nontech_deny_still_kills_the_new_classes(self):
        from jobsearch.rolefamilies import classify_gtm
        for title in ("Insurance Renewals Manager",
                      "Real Estate Account Manager",
                      "Pharmaceutical Sales Engineer"):
            assert classify_gtm(title)[0] == "other", title

    def test_query_gate_consistency_no_dead_queries(self):
        """Every tail query must pass its own gate on its canonical
        title (a query whose rows all die at the gate is wasted
        spend — the DMM audit lesson)."""
        from jobsearch.rolefamilies import classify_gtm
        for q in GTTM_TAIL_CANONICAL:
            fam, _ = classify_gtm(q.title())
            assert fam in ("gtm", "adjacent"), (
                f"{q!r} → {fam} (the query would never keep a row)")

    def test_total_query_count(self):
        from jobsearch.rolefamilies import (GTM_QUERY_CORE,
                                            GTM_QUERY_TAIL)
        assert len(GTM_QUERY_CORE) == 20
        assert len(GTM_QUERY_TAIL) == 94
        assert len(GTM_QUERY_CORE + GTM_QUERY_TAIL) == 114


GTTM_TAIL_CANONICAL = [
    "customer engineer", "technical solutions engineer",
    "value engineer", "renewals manager", "customer success architect",
    "salesforce administrator", "salesforce business analyst",
    "crm administrator", "hubspot administrator", "presales manager",
    "account manager saas", "business development manager saas",
    "marketing operations manager", "professional services manager",
    "growth marketing manager", "technical program manager",
    "deal desk manager", "revops manager",
    "customer success operations analyst", "partner engineer",
]



class TestRoleSweepShrinkLadder:
    def test_truncated_retry_with_only_main_content(self, monkeypatch):
        """The L3 google-jobs layer revival: the full-page markdown
        truncates → the SAME key is retried with onlyMainContent=True
        (live-verified: 43KB → 10.6KB, cards intact)."""
        calls: list = []

        def fake_fc(path, payload, key, timeout=120):
            calls.append((key, payload.get("onlyMainContent")))
            if not payload.get("onlyMainContent"):   # absent or False
                return None, "relay:truncated-body"
            return {"success": True,
                    "data": {"markdown": "# cards"}}, "ok"

        monkeypatch.setattr(vr, "fc_api", fake_fc)
        monkeypatch.setattr(rs, "_firecrawl_keys",
                            lambda: ["k-live"])
        d, st = rs._fc_scrape({"url": "u", "formats": ["markdown"],
                               "waitFor": 5000})
        assert st == "ok" and d is not None
        assert calls == [("k-live", None), ("k-live", True)]

    def test_shrink_not_fired_when_caller_pinned_true(self, monkeypatch):
        """A caller that already pinned onlyMainContent=True (e.g. the
        usajobs relay JSON leg pattern) gets the honest truncated
        verdict — no double-shrink, no silent second call."""
        calls: list = []

        def fake_fc(path, payload, key, timeout=120):
            calls.append(payload.get("onlyMainContent"))
            return None, "relay:truncated-body"

        monkeypatch.setattr(vr, "fc_api", fake_fc)
        monkeypatch.setattr(rs, "_firecrawl_keys", lambda: ["k1"])
        d, st = rs._fc_scrape({"url": "u", "formats": ["markdown"],
                               "onlyMainContent": True})
        assert d is None and st == "relay:truncated-body"
        assert calls == [True]

    def test_truncation_is_not_a_key_rotation_signal(self, monkeypatch):
        """The truncation verdict retries the SHRINK on the same key;
        an http402 still rotates to the next key. The two classes must
        not be conflated: a truncated body on key1 → shrink retry on
        key1, NOT key2."""
        calls: list = []

        def fake_fc(path, payload, key, timeout=120):
            calls.append((key, payload.get("onlyMainContent")))
            if not payload.get("onlyMainContent"):
                return None, "relay:truncated-body"
            return None, "http402"          # the shrunk call still 402s

        monkeypatch.setattr(vr, "fc_api", fake_fc)
        monkeypatch.setattr(rs, "_firecrawl_keys",
                            lambda: ["k1", "k2"])
        d, st = rs._fc_scrape({"url": "u", "formats": ["markdown"]})
        assert d is None
        assert st in ("http402", "relay:truncated-body",
                      "fleet:http402")
        # k1 gets the pinned call + the shrink retry; k2 rotates in
        assert ("k1", None) in calls and ("k1", True) in calls
        assert ("k2", None) in calls


# ── 4. the eveenergy li_variants punctuation fix ───────────────────────────

class TestEveenergyVariants:
    def test_punctuated_entity_matches(self):
        """LinkedIn serves the entity as 'EVE Energy Co.,Ltd.' (the gj
        lane's g_variants already learned the punctuated form) — the
        licompany exact-match must accept it. The Dec-7 li-dormant red
        was ONE character class of drift."""
        c = site_boards.LICOMPANY_CONTRACTS["eveenergy"]
        served = "EVE Energy Co.,Ltd."
        assert served.strip().lower() in c["li_variants"]

    def test_unpunctuated_variants_still_pinned(self):
        c = site_boards.LICOMPANY_CONTRACTS["eveenergy"]
        assert "eve energy co,ltd" in c["li_variants"]
        assert "eve energy" in c["li_variants"]

    def test_gjobs_g_variants_alignment(self):
        """The gj lane's g_variants and the li lane's li_variants for
        eveenergy must cover the SAME entity surface (the LinkedIn
        normalizer lowercases but does not strip punctuation)."""
        g = site_boards.GJOBS_CONTRACTS["eveenergy"]["g_variants"]
        li = site_boards.LICOMPANY_CONTRACTS["eveenergy"]["li_variants"]
        assert any(v in li for v in g)


# ── the credit preflight seam (the L3 revival's other half) ─────────────────

class TestFcCreditUsage:
    """[S54-A] the v1 endpoint went 410 GONE and the v2 body is
    camelCase — the preflight read credits=0 for every key while the
    live key sat at 578 (the L3 layer skipped on a phantom zero)."""

    def test_v2_url_and_camel_case_parse(self, monkeypatch):
        import urllib.request
        monkeypatch.setenv("FC_RELAY_MODE", "direct")
        monkeypatch.setattr(vr, "_envfile_vals", lambda: {})
        body = json.dumps({"success": True, "data": {
            "remainingCredits": 517, "planCredits": 1000}}).encode()

        class _Resp:
            status = 200
            def read(self):
                return body
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False

        seen: list = []
        orig = urllib.request.urlopen

        def fake(req, timeout=None):
            seen.append(req.full_url)
            return _Resp()

        monkeypatch.setattr(urllib.request, "urlopen", fake)
        assert vr.fc_credit_usage("k") == 517
        assert seen == ["https://api.firecrawl.dev/v2/team/credit-usage"]

    def test_snake_case_fallback(self, monkeypatch):
        import urllib.request
        monkeypatch.setenv("FC_RELAY_MODE", "direct")
        monkeypatch.setattr(vr, "_envfile_vals", lambda: {})
        body = json.dumps({"data": {"remaining_credits": 42}}).encode()

        class _Resp:
            status = 200
            def read(self):
                return body
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False

        monkeypatch.setattr(urllib.request, "urlopen",
                            lambda req, timeout=None: _Resp())
        assert vr.fc_credit_usage("k") == 42


import json  # noqa: E402  (used by the class above)



class TestFcApiVerdict:
    def test_truncated_prefix_never_parsed_as_answer(self, monkeypatch):
        """A cut-mid-string prefix classified as transport failure —
        the guard that keeps the S13 silent-truncation law at the
        vendor-relay layer."""
        _env = {
            "NETLIFY_RELAY_URLS": "https://a.example",
            "NETLIFY_RELAY_TOKEN": "tok",
        }
        for k, v in _env.items():
            monkeypatch.setenv(k, v)
        monkeypatch.setattr(vr, "_envfile_vals", lambda: {})
        monkeypatch.setattr(vr, "_blob_fetch", lambda *a, **kw: None)

        import json as _json
        import urllib.request

        wrapper = _json.dumps({"results": [{
            "status": 200,
            "inline_body": '{"success": true, "data": {"markdown": "# jo',
            "inline_body_truncated": True,
            "blob_key": "k1"}]}).encode()

        class _Resp:
            status = 200
            def read(self):
                return wrapper
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False

        monkeypatch.setattr(urllib.request, "urlopen",
                            lambda req, timeout=None: _Resp())
        vr._CUR["i"] = 0
        d, st = vr.fc_api("/v2/scrape", {"url": "x"}, "fc-key")
        assert d is None
        assert st == "relay:truncated-body"
