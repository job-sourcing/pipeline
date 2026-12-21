#!/usr/bin/env python3
"""board_probe_census.py — S48-C PART 1: the census-bridge board probe.

Input:  audit/s47/census/board_seed_candidates.json (34 companies with
        curated domains, NO probe yet — the Phase-1 hand-off).
Output: audit/s48/census/board_probe_results.json   (the checkpointed state)
        audit/s48/census/board_probe_summary.md     (human counts)
        audit/s48/census/board_watch_seeds.json     (--emit-seeds: the
                board-watch fold-in queue for verdict in
                {ats_board, careers_page})

For each candidate domain, frugal fetch ladder (≤4 path-fetches/domain,
3s pacing):
  paths:  the root page first (https → http fallback), then the common
          careers paths (/careers, /jobs, /careers.html, /about) — but
          careers links DISCOVERED in the fetched root outrank the
          static fallbacks (the site's own URL shape wins).
  transport: (a) DIRECT curl_cffi (chrome impersonation, 15s timeout);
          (b) [S49-D5] on bot/geo block, 5xx or conn-fail retry via the
          NETLIFY FLEET — six free draft-deployed workers at distinct
          Ohio IPs (0 credits; displaces the measured 18% blocked-class
          fc spend); (c) on block/js-wall/5xx/conn-fail retry via
          FIRECRAWL — the fleet loader imported from
          scripts/role_sweep.py (_firecrawl_keys / _fc_scrape, key
          rotation), ~1 credit/scrape, capped by --fc-budget.

Detection: named ATS hosts/widgets (greenhouse/lever/ashby/workday/
bamboohr/smartrecruiters/jobvite/adp/icims/paylocity/paycom/quickhire/
indeed-apply + the documented extended SMB set) plus GENERIC signals
(anchor text /career|jobs|join us|work with us|employment/ or an href
containing career|jobs|employment).

Verdicts (precedence): ats_board > careers_page > direct_apply >
none_found; all-fetches-blocked → blocked. State is checkpointed
AFTER EVERY DOMAIN (atomic tmp+os.replace) — a killed run loses
nothing; re-run resumes past the last domain.

Usage:
  python3 board_probe_census.py --limit 12            # next 12 unprobed
  python3 board_probe_census.py --only accoes.com,umec-ca.com
  python3 board_probe_census.py --emit-summary --emit-seeds
  python3 board_probe_census.py --selftest           # offline detection tests
"""
from __future__ import annotations

import argparse
import datetime as _dt
import html as _html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]        # /home/z/jsr/repo
HERE = Path(__file__).resolve().parent            # audit/s48/census

CANDIDATES_DEFAULT = REPO / "audit/s47/census/board_seed_candidates.json"
STATE_DEFAULT = HERE / "board_probe_results.json"
SUMMARY_DEFAULT = HERE / "board_probe_summary.md"
SEEDS_DEFAULT = HERE / "board_watch_seeds.json"

sys.path.insert(0, str(REPO / "scripts"))
import role_sweep as _rs  # noqa: E402  (the S47 firecrawl fleet loader)

# ── [S49-D5] the Netlify js-fleet tier (FREE US egress) ─────────────────────
# Six draft-deployed Netlify workers at distinct Ohio IPs
# (ingest/data/ats_seed/s21_fleet/sites.json — body-returning since the
# ArrayBuffer fix + the full redeploy). This tier displaces the
# blocked-class fc escalations: measured on the S48 37-probe slice, 18%
# of fc-served fetches were bot/geo blocks a plain US fetch lifts
# (iCIMS 403→200 measured); the fleet try is 0 credits, so it NEVER
# increases paid spend — it only displaces successes. Fail-soft: no
# registry / unreachable workers → the tier skips silently.
FLEET_REG = REPO / "ingest/data/ats_seed/s21_fleet/sites.json"


def _fleet_workers() -> list[str]:
    try:
        reg = json.loads(FLEET_REG.read_text())
        return [v.get("url") for v in reg.values()
                if isinstance(v, dict) and v.get("url")]
    except (OSError, ValueError):
        return []                                     # fail-soft, skip tier


_FLEET_STATE = {"n": 0}


def fetch_via_fleet(url: str, path: str) -> Page:    # noqa: F821 (fwd ref)
    """NETLIFY FLEET leg: plain fetch from a rotating US Ohio IP (0
    credits, ~1-2s). Same status vocabulary as the direct leg so the
    escalation gates read uniformly. No JS render here — a js_wall
    direct answer would just re-wall; that class skips this tier."""
    workers = _fleet_workers()
    if not workers:
        return Page(url, path, "fleet", "fleet_fail:no-registry",
                    note="fleet tier unavailable")
    i = _FLEET_STATE["n"] = (_FLEET_STATE["n"] + 1) % len(workers)
    try:
        req = urllib.request.Request(                     # noqa: F821
            workers[i],
            data=json.dumps({"op": "fetch", "url": url,
                             "timeout_s": 15,
                             "max_bytes": 400000}).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=25) as r:
            out = json.loads(r.read())
    except Exception as exc:  # noqa: BLE001
        return Page(url, path, "fleet",
                    f"fleet_fail:{type(exc).__name__}",
                    note=str(exc)[:120])
    status = out.get("status")
    if out.get("ok") and status == 200 and (out.get("body") or "").strip():
        body = str(out["body"])
        if looks_js_walled(body):                    # noqa: F821
            return Page(url, path, "fleet", "js_wall", body[:400], 200)
        return Page(url, path, "fleet", "ok", body, 200)
    if status in (401, 403, 406, 429):
        return Page(url, path, "fleet", f"blocked_http{status}",
                   str(out.get("body") or "")[:400], status)
    if isinstance(status, int) and 200 <= status < 300:
        return Page(url, path, "fleet", "fleet_fail:empty-body",
                   note=f"status {status} bytes={out.get('bytes')}",
                   http_code=status)
    return Page(url, path, "fleet", f"fleet_fail:status-{status}",
                note=str(out.get("final_url") or "")[:120])


def _fleet_escalatable(status: str) -> bool:
    """Which direct-failure classes are worth the FREE US-egress retry:
    bot/geo blocks (the measured 18%), 5xx, conn-fails. NOT js_wall
    (no JS render in the worker — a re-fetch re-walls), NOT the
    definitive classes (404/400/410/429 never escalate at all)."""
    if status == "js_wall":
        return False
    return (status.startswith("blocked")
            or status.startswith("error_http5")
            or status.startswith("direct_fail"))

from curl_cffi import requests as _cf  # noqa: E402

PACING_S = 3.0
DIRECT_TIMEOUT_S = 15
FC_WAITFOR_MS = 3000
MAX_PATHS_DEFAULT = 4

FALLBACK_PATHS = ["/careers", "/jobs", "/careers.html", "/about"]

# ── detection ───────────────────────────────────────────────────────────────

# The task-named ATS set + the documented extended SMB set (all
# unambiguous ATS hostnames; only increases yield, never reclassifies).
ATS_PATTERNS: dict[str, str] = {
    # task-named
    "greenhouse": r"(?:boards|jobboards)\.greenhouse\.io|greenhouse\.io/embed|grnhse[_-]?sw|greenhouse\.io",
    "lever": r"jobs\.lever\.co|api\.lever\.co|lever\.co/jobs",
    "ashby": r"jobs\.ashbyhq\.com|ashbyhq\.com",
    "workday": r"myworkday(?:site)?\.com|workdayjobs|wd\d+\.myworkday",
    "bamboohr": r"bamboohr\.com|bamboo\.hr",
    "smartrecruiters": r"(?:jobs\.)?smartrecruiters\.com",
    "jobvite": r"jobvite\.com",
    "adp": r"recruiting\.adp\.com|workforcenow\.adp\.com",
    "icims": r"icims\.com",
    "paylocity": r"paylocity\.com",
    "paycom": r"paycomcareers?\.com|jobs\.paycom\.com|paycom\.com/careers",
    "quickhire": r"quickhire",
    "indeed_apply": r"indeed-apply|indeedapply|api\.indeed\.com/apply",
    # extended SMB set (documented — SMB construction shops skew here)
    "workable": r"(?:apply\.)?workable\.com",
    "teamtailor": r"teamtailor\.com",
    "recruitee": r"recruitee\.com",
    "jazzhr": r"jazzhr|resumator|apply2\.hr\.com",
    "breezyhr": r"breezyhr\.com|breezy\.hr",
    "zohorecruit": r"zohorecruit\.com",
    "hiringthing": r"hiringthing",
    "paycor": r"paycorrecruiting\.com|paycor\.com/careers",
    "appone": r"appone\.com",
    "ukg/ultipro": r"ultipro\.com|ukg(?:hcm)?\.(?:net|com)|my\.ukg",
    "taleo": r"taleo\.net",
    "brassring": r"brassring",
    "successfactors": r"successfactors",
    "dayforcehcm": r"dayforcehcm",
}
_ATS_RE = {k: re.compile(v, re.I) for k, v in ATS_PATTERNS.items()}

# generic careers signals
CAREERS_TEXT_RE = re.compile(
    r"\b(?:careers?|jobs?|join\s+(?:us|our\s+team)|work\s+(?:with|for)\s+us"
    r"|employment|open\s+positions?|now\s+hiring|job\s+openings?)\b", re.I)
CAREERS_HREF_RE = re.compile(
    r"career|jobs?|employment|openings|hiring|vacanc|opportunit", re.I)

_A_RE = re.compile(
    r"<a\b[^>]*?href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", re.I | re.S)
_MD_LINK_RE = re.compile(r"\[([^\]]{0,120})\]\]\(([^\s)]+)\)?|\[([^\]]{0,120})\]\(([^)\s]+)\)")
_MD_LINK_RE = re.compile(r"\[([^\]]{0,160})\]\(([^)\s]+)\)")
_MAILTO_RE = re.compile(r"mailto:([^\"'\s>)]+)", re.I)
_TEL_RE = re.compile(r"(?:tel|callto):(\+?[\d\s().-]{7,20})", re.I)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_TAG_RE = re.compile(r"<[^>]+>")

# JS-wall / anti-bot indicators (direct transport)
_WALL_PHRASES = (
    "just a moment", "checking your browser", "attention required",
    "enable javascript", "javascript is disabled", "cf-challenge",
    "ddos-guard", "access denied", "request unsuccessful",
    "incapsula", "perimeterx", "px-captcha", "verify you are human",
)


def _strip_tags(body: str) -> str:
    return _html.unescape(_TAG_RE.sub(" ", body))


def _fp(body: str) -> str:
    """visible-content fingerprint: the first 160 chars of collapsed
    stripped text — the homepage-for-everything / soft-404 guard."""
    return re.sub(r"\s+", " ", _strip_tags(body)).strip()[:160]


# trade-generic name tokens — they appear in thousands of CSLB names
# ("CONSTRUCTION", "MECHANICAL"…), so they CANNOT alone identify a
# company's own site; used for the host-match scoring + identity check
GENERIC_NAME_TOKENS = frozenset((
    "and the of inc incorporated corporation corp company llc l.l.c "
    "co ltd lp ggp limited enterprise enterprises group associates "
    "construction contracting contractors builder builders building "
    "engineering engineers mechanical electrical electric plumbing "
    "service services servicing solutions systems solution tech "
    "technology industries industrial commercial residential general "
    "contracting heating air conditioning solar energy power home "
    "improvement improvements remodeling restoration restorations "
    "install installation installations specialist specialists "
    "design designs development developments management maintenance "
    "supply supplies equipment rental rentals ca california state "
    "west east north south new first one"
).split())


_DBA_PAT = re.compile(r"\bdba\b|\bd\.b\.a\.\b", re.I)


def _distinctive_tokens(business_name: str) -> list[str]:
    """name tokens ≥4 chars that are NOT trade-generic — the tokens
    that can actually identify a company's own site."""
    s = business_name.lower()
    s = _DBA_PAT.split(s)[-1] if _DBA_PAT.search(s) else s
    s = re.sub(r"[^a-z0-9]+", " ", s)
    toks = []
    for t in s.split():
        if len(t) >= 4 and t not in GENERIC_NAME_TOKENS and t not in toks:
            toks.append(t)
    return toks


def looks_js_walled(body: str) -> bool:
    low = body.lower()
    if any(p in low for p in _WALL_PHRASES):
        return True
    visible = _strip_tags(body)
    # SPA shell: almost no server-rendered text but script present →
    # the markers would only exist after JS render → firecrawl leg.
    return len(visible.strip()) < 400 and "<script" in low


def _reg_domain(host: str) -> str:
    """coarse registered-domain: last two labels (multi-part public
    suffixes like co.uk would over-split — accept the rare miss)."""
    host = (host or "").lower().strip(".")
    labels = host.split(".")
    if len(labels) >= 3 and labels[-2] in ("co", "com", "org", "gov", "net") \
            and labels[-1] in ("uk", "au", "ca", "in", "nz"):
        return ".".join(labels[-3:])
    return ".".join(labels[-2:]) if len(labels) >= 2 else host


class Page:
    """one fetched path's outcome (transport-agnostic)."""

    def __init__(self, url: str, path: str, transport: str, status: str,
                 body: str = "", http_code: int | None = None,
                 note: str = ""):
        self.url, self.path = url, path
        self.transport, self.status = transport, status
        self.body, self.http_code, self.note = body, http_code, note

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    def meta(self) -> dict:
        return {"url": self.url, "path": self.path,
                "transport": self.transport, "status": self.status,
                "http_code": self.http_code, "note": self.note,
                "bytes": len(self.body)}


def fetch_direct(url: str, path: str) -> Page:
    """DIRECT leg: curl_cffi chrome impersonation, 15s timeout."""
    try:
        r = _cf.get(url, impersonate="chrome", timeout=DIRECT_TIMEOUT_S,
                   verify=False, allow_redirects=True)
        body = r.text or ""
        code = r.status_code
        if code in (401, 403, 406, 429):
            return Page(url, path, "direct", f"blocked_http{code}",
                        body[:400], code)
        if 200 <= code < 300:
            if looks_js_walled(body):
                return Page(url, path, "direct", "js_wall", body[:400], code)
            return Page(url, path, "direct", "ok", body, code)
        return Page(url, path, "direct", f"error_http{code}", body[:400], code)
    except Exception as exc:  # noqa: BLE001
        return Page(url, path, "direct", f"direct_fail:{type(exc).__name__}",
                   note=str(exc)[:120])


class ProbeBudget:
    def __init__(self, fc_budget: int):
        self.fc_budget = fc_budget
        self.fc_used = 0

    @property
    def fc_left(self) -> int:
        return self.fc_budget - self.fc_used

    def fc_scrape(self, url: str) -> tuple[dict | None, str]:
        """firecrawl fleet scrape with the spend guard."""
        if self.fc_left <= 0:
            return None, "budget-capped"
        d, st = _rs._fc_scrape({"url": url,
                                "formats": ["markdown", "html"],
                                "waitFor": FC_WAITFOR_MS})
        if d is not None and st == "ok":
            self.fc_used += 1
        return d, st


def fetch_via_firecrawl(url: str, path: str, budget: ProbeBudget) -> Page:
    """FIRECRAWL fallback leg (JS render + CF bypass), ~1 credit."""
    d, st = budget.fc_scrape(url)
    if d is None:
        return Page(url, path, "firecrawl", f"fc_fail:{st}",
                    note=f"fleet status {st}")
    data = d.get("data") or {}
    body = str(data.get("html") or "") or str(data.get("markdown") or "")
    md = str(data.get("markdown") or "")
    if len(md) > len(body):
        body = body + "\n" + md            # html for script-srcs, md for links
    if not body.strip():
        return Page(url, path, "firecrawl", "fc_empty", note="no content")
    if looks_js_walled(body):
        return Page(url, path, "firecrawl", "fc_walled", body[:400])
    return Page(url, path, "firecrawl", "ok", body)


def _fc_escalatable(status: str) -> bool:
    """[S49 transport economy] is a direct-tier failure WORTH a paid
    retry? Measured on the S48 37-probe slice (50 fc-served fetches
    re-probed direct): 40% of the firecrawl spend was 404/400-class
    escalations — a 404 from curl_cffi-chrome is a definitive answer
    from ANY transport; paying a credit to re-discover it is pure
    waste. Escalate ONLY on: the bot/geo block class (blocked_http401/
    403/406), the CF/js-wall class, server 5xx (transient-by-nature),
    and connection failures (a US egress may simply reach what the
    local egress cannot). NEVER on 404/400/405/410/429 (429 = the
    source is rate-limiting; a different IP rarely lifts it and the
    measurement showed the same 429 from AWS Ohio)."""
    if status in ("error_http404", "error_http400", "error_http405",
                  "error_http410", "error_http414", "error_http422",
                  "blocked_http429"):
        return False
    return (status.startswith("blocked")
            or status == "js_wall"
            or status.startswith("error_http5")
            or status.startswith("direct_fail"))


def fetch_page(url: str, path: str, budget: ProbeBudget) -> Page:
    """the transport ladder for ONE path: direct → fleet → firecrawl.

    [S49] the fc escalation is now class-gated (_fc_escalatable): a
    definitive direct answer (404/400/410/429) is returned as-is — the
    firecrawl leg is a PAID transport and only carries the classes it
    can plausibly lift (bot/geo blocks, js walls, 5xx, conn-fails).
    [S49-D5] the FREE Netlify US-egress tier sits between: it takes
    the fleet-escalatable slice (bot/geo blocks, 5xx, conn-fails —
    NOT js_wall: no JS render) and lifts what a plain US IP lifts;
    whatever it misses falls through to firecrawl UNCHANGED (the
    fleet try can only displace paid successes, never add spend)."""
    p = fetch_direct(url, path)
    if p.ok:
        return p
    if _fleet_escalatable(p.status):
        pf = fetch_via_fleet(url, path)
        if pf.ok:
            pf.note = f"direct={p.status}; fleet-lifted".strip("; ")
            return pf
        p.note = f"direct={p.status}; fleet={pf.status}; {p.note}".strip("; ")
    if not _fc_escalatable(p.status):
        p.note = f"no-fc-escalate({p.status}); {p.note}".strip("; ")
        return p
    p2 = fetch_via_firecrawl(url, path, budget)
    # keep both attempts in the note for the honest transport record
    p2.note = (f"direct={p.status}; {p2.note}").strip("; ")
    return p2 if p2.status != "fc_fail:budget-capped" else p


# ── marker extraction ───────────────────────────────────────────────────────

def _snip(text: str, at: int, marker: str, width: int = 90) -> str:
    s = max(0, at - width)
    frag = _TAG_RE.sub(" ", text[s:at + width + len(marker)])
    frag = _html.unescape(re.sub(r"\s+", " ", frag)).strip()
    return frag[:200]


def extract_signals(page: Page, base_domain: str) -> dict:
    """ATS + generic + contact markers on ONE fetched page."""
    body = page.body
    low = body.lower()
    ats: list[str] = []
    ats_urls: dict[str, str] = {}
    for name, rx in _ATS_RE.items():
        m = rx.search(body)
        if m:
            ats.append(name)
            ats_urls[name] = _snip(body, m.start(), m.group(0))
            # the ATS *link* (an href), when present, is the better
            # careers_url candidate — pull the full href for the match
            h = re.search(r"href=[\"']([^\"']*?[^\"']*)[\"'][^>]*>[^<]{0,40}"
                          + rx.pattern, body, re.I)
            if h:
                ats_urls[name + ":href"] = h.group(1)

    internal: dict[str, int] = {}        # abs internal careers link → score
    external: dict[str, int] = {}         # external careers/ATS links
    for href, anchor in _A_RE.findall(body):
        href = href.strip()
        if not href or href.startswith(("javascript:", "data:", "#")):
            continue
        a_low = (anchor or "").lower()
        href_low = href.lower()
        if CAREERS_TEXT_RE.search(a_low) or CAREERS_HREF_RE.search(href_low):
            if href.startswith("/"):
                absu = urllib.parse.urljoin(page.url, href)
            else:
                absu = href if re.match(r"^https?://", href) \
                    else urllib.parse.urljoin(page.url, href)
            host = urllib.parse.urlparse(absu).netloc.lower()
            score = 0
            if "career" in href_low or "career" in a_low:
                score += 3
            if re.search(r"jobs?\b", href_low) or "job" in a_low:
                score += 2
            if re.search(r"join|employment|openings|opportunit|hiring",
                         href_low + " " + a_low):
                score += 1
            if _reg_domain(host) == base_domain:
                internal[absu] = max(internal.get(absu, 0), score + 1)
            elif host:
                external[absu] = max(external.get(absu, 0), score)
    # markdown links (firecrawl markdown carries [text](url))
    for anchor, href in _MD_LINK_RE.findall(body):
        href = href.strip()
        a_low, href_low = anchor.lower(), href.lower()
        if CAREERS_TEXT_RE.search(a_low) or CAREERS_HREF_RE.search(href_low):
            if href.startswith("/"):
                absu = urllib.parse.urljoin(page.url, href)
            elif re.match(r"^https?://", href):
                absu = href
            else:
                continue
            host = urllib.parse.urlparse(absu).netloc.lower()
            sc = (3 if "career" in href_low or "career" in a_low else 2)
            if _reg_domain(host) == base_domain:
                internal[absu] = max(internal.get(absu, 0), sc + 1)
            elif host:
                external[absu] = max(external.get(absu, 0), sc)

    generic_text = bool(CAREERS_TEXT_RE.search(_strip_tags(body)))

    mailtos = [m for m in _MAILTO_RE.findall(body)[:5]]
    tels = [t.strip() for t in _TEL_RE.findall(body)[:5]]
    raw_emails = _EMAIL_RE.findall(_strip_tags(body))
    # junk-email filter: template placeholders, CMS monitoring
    # artifacts (wix sentry), and 32-hex auto-generated locals are not
    # apply paths — honesty over volume
    _junk = re.compile(
        r"(?:@|\.)?(?:domain\.com|example\.(?:com|org)|email\.com|"
        r"test\.com|yourdomain\.com|sentry\.(?:wixpress\.com|io)|"
        r"wixpress\.com)$", re.I)
    emails = [e for e in raw_emails[:8]
              if not _junk.search(e) and not re.match(r"^[0-9a-f]{32}@",
                                                      e, re.I)][:5]
    apply_email = list({*mailtos, *emails})

    # contact signals only count as apply-path on a careers-ish page
    path_low = urllib.parse.urlparse(page.url).path.lower()
    page_is_careersish = bool(CAREERS_HREF_RE.search(path_low) or path_low == "/"
                              and generic_text)
    direct_apply = bool((apply_email or tels)
                        and (page_is_careersish or generic_text))
    return {"ats": ats, "ats_urls": ats_urls,
            "internal_careers": internal, "external_careers": external,
            "generic_text": generic_text,
            "apply_email": apply_email, "apply_tel": tels,
            "direct_apply": direct_apply}


# ── the domain probe ────────────────────────────────────────────────────────

def _root_urls(domain: str) -> list[str]:
    return [f"https://{domain}/", f"http://{domain}/"]


def probe_domain(company: dict, budget: ProbeBudget,
                  max_paths: int = MAX_PATHS_DEFAULT) -> dict:
    """≤ max_paths path-fetches for one domain → the per-company record."""
    domain = (company.get("domain") or "").strip().lower()
    base_reg = _reg_domain(urllib.parse.urlparse(f"https://{domain}/").netloc)
    started = _utcnow()
    fetched: list[tuple[Page, dict]] = []   # (page, signals) — signals
    fc_before = budget.fc_used               # only for OK pages

    # path 0: the root (https → http fallback inside the ladder)
    root_page = None
    for ru in _root_urls(domain):
        root_page = fetch_direct(ru, "/")
        if root_page.ok or root_page.status.startswith("blocked"):
            break
        if root_page.status.startswith("direct_fail"):
            root_page = None
            continue
    if root_page is None:
        # https AND http both conn-fail → [S49-D5] the FREE fleet tier
        # first (a US egress may simply reach what the local cannot),
        # firecrawl only if it misses
        pf = fetch_via_fleet(f"https://{domain}/", "/")
        if pf.ok:
            pf.note = "direct=conn_fail(https+http); fleet-lifted"
            root_page = pf
        else:
            root_page = fetch_via_firecrawl(f"https://{domain}/", "/",
                                            budget)
            root_page.note = ("direct=conn_fail(https+http); "
                              f"fleet={pf.status}; {root_page.note}")
    elif not root_page.ok:
        # blocked / js_wall / 5xx / conn-flake → [S49-D5] the fleet
        # retry of the SAME path first when the class is
        # fleet-escalatable, then the firecrawl retry — [S49] the PAID
        # leg only when the class is fc-escalatable (a root 404/429
        # stays a definitive direct answer; no credit).
        if _fleet_escalatable(root_page.status):
            pf = fetch_via_fleet(root_page.url, "/")
            if pf.ok:
                pf.note = (f"direct={root_page.status}; "
                           "fleet-lifted").strip("; ")
                root_page = pf
            else:
                root_page.note = (f"direct={root_page.status}; "
                                  f"fleet={pf.status}; "
                                  f"{root_page.note}").strip("; ")
        if (not root_page.ok) and _fc_escalatable(root_page.status):
            p2 = fetch_via_firecrawl(root_page.url, "/", budget)
            p2.note = f"direct={root_page.status}; {p2.note}".strip("; ")
            if p2.ok or not p2.status.startswith("fc_fail"):
                root_page = p2
        elif not root_page.ok:
            root_page.note = (f"no-fc-escalate({root_page.status}); "
                             f"{root_page.note}").strip("; ")
    if root_page.ok:
        fetched.append((root_page, extract_signals(root_page, base_reg)))

    # identity check on the root visible text: distinctive name tokens
    # + city/zip present? (the funnel's domain guesses get validated
    # here for free — no extra fetch; part-1 candidates already curated)
    identity = {"name_tokens_hit": [], "city_hit": False,
                "identity_matched": None}
    if root_page.ok:
        vis = _strip_tags(root_page.body).lower()
        name_toks = _distinctive_tokens(company.get("business_name") or "")
        identity["name_tokens_hit"] = [t for t in name_toks if t in vis]
        city = (company.get("city") or "").lower()
        identity["city_hit"] = bool(city) and city in vis
        need = max(1, len(name_toks) // 2) if name_toks else 0
        identity["identity_matched"] = (len(identity["name_tokens_hit"])
                                        >= need)

    # the scheme that WORKED for the root governs the careers paths
    # (http-only SMB sites stay http)
    scheme = urllib.parse.urlparse(root_page.url).scheme if root_page.ok \
        else "https"

    # discovered internal careers links from the root, best first
    discovered: list[str] = []
    if fetched:
        merged: dict[str, int] = {}
        for _, s in fetched:
            for u, sc in s["internal_careers"].items():
                merged[u] = max(merged.get(u, 0), sc)
        discovered = [u for u, _ in sorted(merged.items(),
                                           key=lambda kv: -kv[1])]

    # the fetch plan: discovered first, then static fallbacks, deduped
    plan: list[str] = []
    for u in discovered:
        pu = urllib.parse.urlparse(u)
        cand = f"{pu.scheme}://{pu.netloc}{pu.path or '/'}"
        if cand not in plan:
            plan.append(cand)
    for fb in FALLBACK_PATHS:
        cand = f"{scheme}://{domain}{fb}"
        if cand not in plan:
            plan.append(cand)

    # walk the plan until budget/decisive
    for url in plan:
        if len(fetched) >= max_paths:
            break
        latest = fetched[-1][1] if fetched else {}
        if latest.get("ats"):                    # decisive — stop
            break
        if (latest.get("internal_careers") and fetched
                and any(CAREERS_HREF_RE.search(
                    urllib.parse.urlparse(p.url).path.lower())
                    for p, _ in fetched)):
            break   # a fetched careers-shaped page already carried markers
        pu = urllib.parse.urlparse(url)
        page = fetch_page(url, pu.path or "/", budget)
        fetched.append((page, extract_signals(page, base_reg)
                        if page.ok else {}))   # blocks recorded honestly
        time.sleep(PACING_S)

    # ── verdict fold ────────────────────────────────────────────────────
    ats_all: list[str] = []
    ats_snips: dict[str, str] = {}
    external_all: dict[str, int] = {}
    internal_all: dict[str, int] = {}
    for _, s in fetched:
        for a in s.get("ats", []):
            if a not in ats_all:
                ats_all.append(a)
                ats_snips[a] = s["ats_urls"].get(a, "")
        for u, sc in s.get("external_careers", {}).items():
            external_all[u] = max(external_all.get(u, 0), sc)
        for u, sc in s.get("internal_careers", {}).items():
            internal_all[u] = max(internal_all.get(u, 0), sc)

    ok = [(p, s) for p, s in fetched if p.ok and s]
    ok_pages = [p for p, _ in ok]
    # content-validated careers pages: a /careers-shaped URL whose
    # fetched page CARRIES careers content (ATS marker, job links, a
    # careers phrase, or apply contacts) and is NOT the homepage
    # served for every path (fingerprint guard) — soft-404 stubs and
    # identical-bytes-for-all-paths CMS patterns don't count.
    root_fp = _fp(root_page.body) if root_page.ok else ""

    def _valid_careers(p: Page, s: dict) -> bool:
        if not (s.get("ats") or s.get("internal_careers")
                or s.get("generic_text") or s.get("direct_apply")):
            return False
        fp = _fp(p.body)
        return not (root_fp and fp and fp == root_fp)

    careers_path_pages = [p for p, s in ok
                          if CAREERS_HREF_RE.search(
                              urllib.parse.urlparse(p.url).path.lower())
                          and _valid_careers(p, s)]
    generic_ok = [(p, s) for p, s in ok if s["generic_text"]]

    # best-guess careers_url precedence:
    #   careers-path page > discovered internal link > generic-text page
    #   > external careers/ATS link
    careers_url = None
    if careers_path_pages:
        careers_url = careers_path_pages[0].url
    elif internal_all:
        careers_url = max(internal_all, key=internal_all.get)
    elif generic_ok:
        careers_url = generic_ok[0][0].url
    elif external_all:
        careers_url = max(external_all, key=external_all.get)

    direct_apply = any(s["direct_apply"] for _, s in ok)
    apply_email, apply_tel = [], []
    for _, s in ok:
        apply_email += [e for e in s["apply_email"] if e not in apply_email]
        apply_tel += [t for t in s["apply_tel"] if t not in apply_tel]

    if ats_all:
        verdict = "ats_board"
        # the ATS host link (an href captured at detection time) is the
        # best careers_url — but ONLY when captured; else the internal
        # careers page already chosen above stands
        for a in ats_all:
            href = ats_snips.get(a + ":href", "")
            if re.match(r"^https?://", href):
                careers_url = href
                break
    elif careers_path_pages or (internal_all and ok_pages):
        verdict = "careers_page"
    elif ok_pages and direct_apply:
        # contacts on a careers-ish/generic-text page → the apply path
        # IS the email/tel (no page-based application)
        verdict = "direct_apply"
    elif ok_pages:
        verdict = "none_found"
    else:
        verdict = "blocked"

    evidence: list[str] = []
    for a in ats_all:
        sn = re.sub(r"\s+", " ", ats_snips.get(a, "")).strip()
        if sn:
            evidence.append(f"[ats:{a}] {sn[:200]}")
    for u in list(internal_all)[:2]:
        evidence.append(f"[careers-link] {u[:200]}")
    for u in list(external_all)[:2]:
        evidence.append(f"[external] {u[:200]}")
    if direct_apply:
        evidence.append(f"[apply] email={apply_email[:2]} tel={apply_tel[:2]}")
    if not evidence and ok_pages:
        evidence.append(f"[root-ok] {ok_pages[0].url[:120]} "
                        f"({ok_pages[0].transport}, "
                        f"{len(ok_pages[0].body)}B, no markers)")

    return {
        "company": company.get("business_name"),
        "license_no": company.get("license_no"),
        "domain": domain,
        "verdict": verdict,
        "ats_detected": ats_all,
        "careers_url": careers_url,
        "direct_apply_contacts": {"email": apply_email[:3],
                                  "tel": apply_tel[:3]},
        "probes": [p.meta() for p, _ in fetched],
        "transport_summary": {
            n: sum(1 for p, _ in fetched if p.transport == n)
            for n in ("direct", "firecrawl")},
        "firecrawl_spend": budget.fc_used - fc_before,
        "evidence": evidence[:6],
        "identity": identity,
        "probed_at": started,
    }


# ── state / CLI ─────────────────────────────────────────────────────────────

def _utcnow() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _atomic_json(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def load_state(path: Path) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError:
            corrupt = path.with_suffix(path.suffix + ".corrupt")
            os.replace(path, corrupt)
            print(f"[guard] corrupt state → {corrupt.name}; starting fresh",
                  file=sys.stderr)
    return {"task": "S48-C board probe (34-candidate queue)",
            "candidates_file": str(CANDIDATES_DEFAULT),
            "probed": {}, "order": [],
            "firecrawl_spend_est": 0, "updated_at": _utcnow()}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--candidates", default=str(CANDIDATES_DEFAULT))
    ap.add_argument("--state", default=str(STATE_DEFAULT))
    ap.add_argument("--summary", default=str(SUMMARY_DEFAULT))
    ap.add_argument("--seeds", default=str(SEEDS_DEFAULT))
    ap.add_argument("--limit", type=int, default=0, help="probe first N unprobed")
    ap.add_argument("--only", default="", help="comma domain substrings to probe")
    ap.add_argument("--max-paths", type=int, default=MAX_PATHS_DEFAULT)
    ap.add_argument("--fc-budget", type=int, default=120,
                    help="firecrawl spend cap for THIS run")
    ap.add_argument("--rescan", default="",
                    help="comma domain substrings to re-probe (drop records)")
    ap.add_argument("--emit-summary", action="store_true")
    ap.add_argument("--emit-seeds", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    cands = json.loads(Path(args.candidates).read_text())["candidates"]
    state_path = Path(args.state)
    state = load_state(state_path)

    if args.rescan:
        keys = [k.strip().lower() for k in args.rescan.split(",") if k.strip()]
        drop = [ln for ln, rec in state["probed"].items()
                if any(k in (rec.get("domain") or "") for k in keys)]
        for ln in drop:
            state["probed"].pop(ln, None)
            print(f"[rescan] dropped {ln}", file=sys.stderr)

    budget = ProbeBudget(fc_budget=args.fc_budget)

    # queue: unprobed candidates (domain dedupe: probe each DOMAIN once —
    # shared-domain companies inherit the verdict with domain_shared_with)
    queue = [c for c in cands
             if c["license_no"] not in state["probed"]]
    if args.only:
        keys = [k.strip().lower() for k in args.only.split(",") if k.strip()]
        queue = [c for c in queue
                 if any(k in (c.get("domain") or "").lower() for k in keys)]
    if args.limit:
        queue = queue[:args.limit]

    # domain → a successfully-probed record (this run OR earlier state)
    domain_ok: dict[str, dict] = {}
    for rec in state["probed"].values():
        if rec.get("verdict") and rec["verdict"] != "blocked":
            domain_ok[rec["domain"]] = rec

    done = 0
    for c in queue:
        dom = (c.get("domain") or "").lower()
        if not dom:
            rec = {"company": c.get("business_name"),
                   "license_no": c["license_no"], "domain": None,
                   "verdict": "blocked",
                   "ats_detected": [], "careers_url": None,
                   "probes": [], "transport_summary": {},
                   "firecrawl_spend": 0,
                   "evidence": ["[null-domain] no curated domain"],
                   "probed_at": _utcnow()}
        elif dom in domain_ok:
            src = domain_ok[dom]
            rec = dict(src)
            rec.update({"company": c.get("business_name"),
                        "license_no": c["license_no"],
                        "domain_shared_with": src["license_no"],
                        "probed_at": _utcnow()})
        else:
            try:
                rec = probe_domain(c, budget, max_paths=args.max_paths)
            except Exception as exc:  # noqa: BLE001 — record, never die
                rec = {"company": c.get("business_name"),
                       "license_no": c["license_no"], "domain": dom,
                       "verdict": "blocked", "ats_detected": [],
                       "careers_url": None, "probes": [],
                       "transport_summary": {}, "firecrawl_spend": 0,
                       "evidence": [f"[probe-error] {type(exc).__name__}: "
                                    f"{str(exc)[:160]}"],
                       "probed_at": _utcnow()}
            if rec["verdict"] != "blocked":
                domain_ok[dom] = rec
        rec["trade"] = c.get("license_class")
        rec["city"] = c.get("city")
        rec["county"] = c.get("county")
        state["probed"][c["license_no"]] = rec
        if c["license_no"] not in state["order"]:
            state["order"].append(c["license_no"])
        state["firecrawl_spend_est"] = sum(
            r.get("firecrawl_spend", 0) for r in state["probed"].values()
            if "domain_shared_with" not in r)   # shared-domain records
        state["updated_at"] = _utcnow()        # inherit — don't double-count
        _atomic_json(state_path, state)      # CHECKPOINT every domain
        done += 1
        print(f"[{done}/{len(queue)}] {c.get('business_name', '?'):55s}"
              f" {dom:35s} → {rec['verdict']}"
              + (f" {rec['ats_detected']}" if rec["ats_detected"] else ""),
              file=sys.stderr)

    if args.emit_summary:
        emit_summary(state, cands, Path(args.summary))
    if args.emit_seeds:
        emit_seeds(state, Path(args.seeds))
    print(f"probed {done} this run; state has {len(state['probed'])} records;"
          f" firecrawl this run ≈ {budget.fc_used}", file=sys.stderr)
    return 0


# ── the artifacts ───────────────────────────────────────────────────────────

VERDICT_CLASSES = ("ats_board", "careers_page", "direct_apply",
                   "none_found", "blocked")


def emit_summary(state: dict, cands: list[dict], out: Path) -> None:
    recs = list(state["probed"].values())
    counts = {v: sum(1 for r in recs if r["verdict"] == v)
              for v in VERDICT_CLASSES}
    ats = sorted({a for r in recs for a in r.get("ats_detected", [])})
    by_trade: dict[str, dict[str, int]] = {}
    trade = {c["license_no"]: c.get("license_class") for c in cands}
    for r in recs:
        t = trade.get(r.get("license_no"), "?")
        by_trade.setdefault(t, {})
        by_trade[t][r["verdict"]] = by_trade[t].get(r["verdict"], 0) + 1
    n = max(len(recs), 1)
    lines = [
        "# S48-C board probe — the 34-candidate queue (Phase-1 hand-off)",
        "",
        f"Probed {len(recs)} of {len(cands)} candidates "
        f"(updated {state.get('updated_at')}).",
        "",
        "## Verdict counts",
        "",
        "| verdict | n | % |",
        "|---|---|---|",
    ]
    for v in VERDICT_CLASSES:
        lines.append(f"| {v} | {counts[v]} | {100*counts[v]/n:.0f}% |")
    lines += [
        "",
        "## ATS platforms detected",
        "",
        (", ".join(ats) if ats else "_none_") or "_none_",
        "",
        "## Yield rates",
        "",
        f"- board/careers yield (ats_board + careers_page): "
        f"{counts['ats_board'] + counts['careers_page']}/{len(recs)}"
        f" = {100*(counts['ats_board']+counts['careers_page'])/n:.0f}%",
        f"- direct_apply (email/tel apply path): "
        f"{counts['direct_apply']}/{len(recs)}",
        f"- firecrawl spend: {state.get('firecrawl_spend_est', 0)} "
        f"per-record count (successful scrapes; blocked-path failures "
        f"charge too — fleet-level ground truth in the README)",
        "",
        "## Per-company verdicts",
        "",
        "| company | domain | verdict | ATS | careers_url |",
        "|---|---|---|---|---|",
    ]
    order = state.get("order") or list(state["probed"])
    for ln in order:
        r = state["probed"].get(ln)
        if not r:
            continue
        cu = r.get("careers_url") or ""
        cu = (cu[:60] + "…") if len(cu) > 61 else cu
        lines.append(f"| {r.get('company')} | {r.get('domain')} "
                     f"| **{r['verdict']}** "
                     f"| {', '.join(r.get('ats_detected', [])) or '—'} "
                     f"| {cu} |")
    lines += ["", "## Verdict-by-trade", "", "| trade | " + " | ".join(
        VERDICT_CLASSES) + " |", "|---|" + "---|" * len(VERDICT_CLASSES)]
    for t, d in sorted(by_trade.items()):
        lines.append(f"| {t} | " + " | ".join(
            str(d.get(v, 0)) for v in VERDICT_CLASSES) + " |")
    out.write_text("\n".join(lines) + "\n")
    print(f"[emit] {out}", file=sys.stderr)


def emit_seeds(state: dict, out: Path, source: str = "s47_phase1_candidates"
               ) -> list[dict]:
    """the board-watch fold-in queue (ats_board + careers_page)."""
    # backfill trade/city/county from the candidates file for records
    # probed before the enrichment landed
    cand_file = Path(state.get("candidates_file") or CANDIDATES_DEFAULT)
    cmap = {}
    if cand_file.exists():
        for c in json.loads(cand_file.read_text())["candidates"]:
            cmap[c["license_no"]] = c
    seeds = []
    order = state.get("order") or list(state["probed"])
    for ln in order:
        r = state["probed"].get(ln)
        if not r or r["verdict"] not in ("ats_board", "careers_page"):
            continue
        c = cmap.get(ln, {})
        seeds.append({
            "company": r.get("company"),
            "domain": r.get("domain"),
            "careers_url": r.get("careers_url"),
            "ats_detected": r.get("ats_detected", []),
            "license_no": r.get("license_no"),
            "trade": r.get("trade") or c.get("license_class"),
            "city": r.get("city") or c.get("city"),
            "county": r.get("county") or c.get("county"),
            "verdict": r["verdict"],
            "source": source,
        })
    prior: list[dict] = []
    if out.exists():
        try:
            prior = json.loads(out.read_text()).get("seeds", [])
        except json.JSONDecodeError:
            prior = []
    # replace same (license, source) entries; keep other sources' seeds
    key = lambda s: (s.get("license_no"), s.get("source"))  # noqa: E731
    merged = {key(s): s for s in prior}
    for s in seeds:
        merged[key(s)] = s
    seeds = list(merged.values())
    _atomic_json(out, {"task": "S48-C board-watch fold-in queue "
                               "(census-discovered boards — probe verdicts "
                               "ats_board|careers_page)",
                       "generated": _utcnow(), "count": len(seeds),
                       "seeds": seeds})
    print(f"[emit] {out} ({len(seeds)} seeds)", file=sys.stderr)
    return seeds


# ── offline self-test ───────────────────────────────────────────────────────

def selftest() -> int:
    fake_at_ats = "<a href='https://boards.greenhouse.io/acme'>Join our team</a>"
    page = Page("https://acme.example/", "/", "direct", "ok", fake_at_ats)
    s = extract_signals(page, "example")
    assert "greenhouse" in s["ats"], s["ats"]
    assert "https://boards.greenhouse.io/acme" in s["external_careers"], s
    page2 = Page("https://acme.example/careers", "/careers", "direct", "ok",
                 "<a href='/careers/jobs'>Current Openings</a>"
                 "<a href='mailto:jobs@acme.example'>Apply by email</a>")
    s2 = extract_signals(page2, "acme.example")
    assert s2["internal_careers"], s2
    assert s2["direct_apply"] and "jobs@acme.example" in s2["apply_email"], s2
    assert looks_js_walled("<html><body>Just a moment..."
                           "<script>cf()</script></body></html>")
    assert looks_js_walled('<div id="root"></div><script src=x.js></script>')
    assert not looks_js_walled("<p>" + "welcome to acme, a mechanical "
                               "contractor in pasadena. " * 5 + "</p>")
    assert _reg_domain("www.accoes.com") == "accoes.com"
    assert _reg_domain("jobs.lever.co") == "lever.co"
    budget = ProbeBudget(0)
    p, st = budget.fc_scrape("https://x.example/")
    assert p is None and st == "budget-capped"
    print("selftest OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
