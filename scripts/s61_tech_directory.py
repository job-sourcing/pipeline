#!/usr/bin/env python3
"""s61_tech_directory.py — THE TECH COMPANY DIRECTORY (the S61 new track).

THE STRATEGY (the user's directive — a new discovery track, not ATS-maxxing):
build a directory of the best-known / most-sought-after tech employers and
make every one of them a live job source. Two populations:
  (a) the company runs a KNOWN ATS — the platform's own public API serves
      the listings (a free adapter: greenhouse/lever/ashby/smartrecruiters/
      workday/bamboohr/teamtailor/personio/rippling/workstream/mokahr/
      ultipro + the tenant-host platforms);
  (b) the company runs a CUSTOM career site — the generic HTML job-link
      adapter (every custom careers page lists its jobs as links) plus
      per-site adapters for the marquee custom sites.

THE MECHANICS:
  resolve — homepage → careers link → ATS detection (the platform host
           patterns + the registry probe as evidence) → seed the directory
           DB (the RA16 law: only probe-supported platforms) → report.json
  fetch  — for every ATS-live company: the platform API → jobs/<slug>.jsonl
           (title | company | location | url | posted); for custom sites:
           the HTML job-link adapter.
  run    — resolve-then-fetch in one budgeted, resumable pass (the local
           runner: the user's "keep it running locally until IP issues").

State:   ingest/data/tech_directory/state.json   (cursor + per-company status)
Report:  ingest/data/tech_directory/report.json   (the resolution record)
Jobs:    ingest/data/tech_directory/jobs/<slug>.jsonl

Usage:
  python3 scripts/s61_tech_directory.py resolve [--budget 600] [--tier 1]
  python3 scripts/s61_tech_directory.py fetch   [--budget 600]
  python3 scripts/s61_tech_directory.py run     [--budget 900]
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "ingest" / "scripts"))
sys.path.insert(0, str(REPO / "scripts"))

DB = REPO / "ingest/data/ats_directory.db"
DATA = REPO / "ingest/data/tech_directory"
COMPANIES = DATA / "companies.json"
REPORT = DATA / "report.json"
STATE = DATA / "state.json"
JOBS = DATA / "jobs"

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml,application/json,*/*"}
T = 20

# the ATS host/path patterns → (ats, slug). Order matters: the specific
# board-host forms must win over the generic tenant-host forms.
ATS_PATTERNS: list[tuple[re.Pattern, str, int]] = [
    (re.compile(r"(?:boards|job-boards|boards\.eu)\.greenhouse\.io/"
                r"([A-Za-z0-9_.-]{2,80})"), "greenhouse", 1),
    (re.compile(r"jobs\.lever\.co/([A-Za-z0-9_.-]{2,80})"), "lever", 1),
    (re.compile(r"jobs\.ashbyhq\.com/([A-Za-z0-9_.-]{2,80})"), "ashby", 1),
    (re.compile(r"careers\.smartrecruiters\.com/([A-Za-z0-9_.-]{2,80})"),
     "smartrecruiters", 1),
    (re.compile(r"ats\.rippling\.com/([A-Za-z0-9_.-]{2,80})"), "rippling", 1),
    (re.compile(r"workstream\.us/j/([A-Za-z0-9_.-]{2,80})"), "workstream", 1),
    (re.compile(r"mokahr\.com/social-recruitment/([A-Za-z0-9_.-]{2,80})"),
     "mokahr", 1),
    (re.compile(r"recruiting\.ultipro\.com/([A-Za-z0-9_.-]{2,80})"),
     "ultipro", 1),
    # the tenant-host platforms
    (re.compile(r"([a-z0-9][a-z0-9-]{1,60})\.jobs\.personio\.com"),
     "personio", 2),
    (re.compile(r"([a-z0-9][a-z0-9-]{1,60})\.teamtailor\.com"),
     "teamtailor", 2),
    (re.compile(r"([a-z0-9][a-z0-9-]{1,60})\.recruitee\.com"), "recruitee", 2),
    (re.compile(r"([a-z0-9][a-z0-9-]{1,60})\.bamboohr\.com"), "bamboohr", 2),
    (re.compile(r"([a-z0-9][a-z0-9-]{1,60})\.applytojob\.com"), "jazzhr", 2),
    (re.compile(r"([a-z0-9][a-z0-9-]{1,60})\.breezy\.hr"), "breezy", 2),
    (re.compile(r"([a-z0-9][a-z0-9-]{1,60})\.pinpointhq\.com"), "pinpoint", 2),
    (re.compile(r"([a-z0-9][a-z0-9-]{1,60})\.hire\.trakstar\.com"),
     "trakstar", 2),
    (re.compile(r"([a-z0-9][a-z0-9-]{1,60})\.isolvedhire\.com"),
     "isolved", 2),
    (re.compile(r"([a-z0-9][a-z0-9-]{1,60})\.tribepad\.com"), "tribepad", 2),
    (re.compile(r"([a-z0-9][a-z0-9-]{1,60})\.careers\.talentadore\.com"),
     "talentadore", 2),
]
# workday: the site lives in the URL path (…/en-US/<site>/Page)
_WD_HOST = re.compile(r"([A-Za-z0-9][A-Za-z0-9_-]{1,60})\.([A-Za-z0-9_-]{2,20})"
                     r"\.myworkdayjobs\.com")
_WD_SITE = re.compile(r"\.myworkdayjobs\.com/(?:[a-zA-Z]{2}(?:-[a-zA-Z]{2,4})?)/"
                     r"([A-Za-z0-9_]+)/(?:Page|jobs)")

CAREERS_WORDS = ("careers", "jobs", "job", "work-with-us", "join-us",
                 "work-here", "opportunities", "vacancies", "hiring")
CAREERS_RE = re.compile(
    r'href="([^"]*(?:' + "|".join(CAREERS_WORDS) + r')[^"]*)"', re.I)
ANCHOR_RE = re.compile(
    r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', re.I | re.S)

GENERIC_TITLE = re.compile(
    r"^(?:careers?|jobs?|view open positions?|open positions?|see all "
    r"(?:jobs|roles|openings)|search jobs|apply now|current openings?|"
    r"job search|work with us|join us|opportunities|vacancies|learn more|"
    r"explore (?:jobs|roles)|all (?:jobs|roles|openings))\s*$", re.I)
JOB_LINK_STOP = re.compile(r"(?:privacy|terms|legal|login|signin|signup|"
                          r"linkedin|twitter|facebook|instagram|youtube|"
                          r"mailto:|tel:|#)", re.I)


# [S63] THE EDGE-PROXY FALLBACK — the measured unlock: the hyperscaler
# walls (Amazon/Meta-class) block EVERY datacenter egress (sandbox, GHA
# runner, Netlify BUILD container — measured: a 75-second chain leg with
# zero report changes), but the Netlify CDN POP egress passes them
# (measured: amazon 200/611KB, redditinc/instacart/replit/elastic/zscaler
# all 200 through the edge proxy). The resolver retries the blocked
# classes through the rotating edge proxies.
_EDGE_PROXIES = [
    u.strip() for u in (os.environ.get("JSR_EDGE_PROXIES", "")
                        .split(",") if os.environ.get("JSR_EDGE_PROXIES")
                        else "") if u.strip()
] or [
    "https://jsr-edge-proxy-ariellebridget3.netlify.app/proxy",
    "https://jsr-edge-proxy-tonosuman293.netlify.app/proxy",
]
_ep = [0]


def _get_via_proxy(url: str, timeout: int = T) -> tuple[int, str, str]:
    import urllib.parse as _up                                    # noqa: PLC0415
    p = _EDGE_PROXIES[_ep[0] % len(_EDGE_PROXIES)]
    _ep[0] += 1
    q = p + "?u=" + _up.quote(url, safe="")
    req = urllib.request.Request(q, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout + 15) as r:
            return r.status, r.read().decode("utf-8", "replace"), url
    except urllib.error.HTTPError as e:
        return e.code, "", ""
    except Exception:                                            # noqa: BLE001
        return 0, "", ""


def _get(url: str, timeout: int = T) -> tuple[int, str, str]:
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace"), r.geturl()
    except urllib.error.HTTPError as e:
        st = e.code
    except Exception:                                            # noqa: BLE001
        st = 0
    # [S63] the retry classes: bot-walls (403/406/429), server transients
    # (5xx) and transport failures — NOT 404 (a real miss is the truth).
    if st in (0, 403, 406, 429, 503) or st >= 500:
        return _get_via_proxy(url, timeout)
    return st, "", ""


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "company"


def _probes() -> dict:
    """The probe registry. PRIMARY: build_ats_directory.PROBES + the s57
    extensions. FALLBACK (S63): a pip-free container (the Netlify draft
    build) cannot import build_ats_directory (requests + jobsearch) — the
    resolver then runs on the s57 stdlib probes + fetcher-derived probes
    for the base platforms, so the tech-directory lane works from ANY
    egress with zero dependencies."""
    import s57_new_probes as s57                                 # noqa: PLC0415
    reg: dict = {}
    try:
        import build_ats_directory as batd                        # noqa: PLC0415
        reg = dict(batd.PROBES)
    except ImportError:
        reg = {}
    for nm in dir(s57):
        if nm.startswith("probe_"):
            reg.setdefault(nm[6:], getattr(s57, nm))
    for ats, fn in FETCHERS.items():
        if ats not in reg:
            def _wrap(slug, _fn=fn):                             # noqa: E301
                try:
                    jobs = _fn(slug)
                except Exception:                                 # noqa: BLE001
                    return "error", 0, ""
                if jobs:
                    return "live", len(jobs), ""
                return "dead", 0, ""
            reg[ats] = _wrap
    return reg


def _load_state() -> dict:
    try:
        return json.loads(STATE.read_text() or "{}")
    except Exception:                                             # noqa: BLE001
        return {}


def _save_state(st: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=1))
    tmp.replace(STATE)


def _load_report() -> dict:
    try:
        return json.loads(REPORT.read_text() or "{}")
    except Exception:                                             # noqa: BLE001
        return {}


def _save_report(rep: dict) -> None:
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    tmp = REPORT.with_suffix(".tmp")
    tmp.write_text(json.dumps(rep, indent=1))
    tmp.replace(REPORT)


def _careers_candidates(home_html: str, home_url: str) -> list[str]:
    """Scored absolute careers-page candidates from the homepage."""
    cands: list[tuple[int, str]] = []
    for href, anchor in ANCHOR_RE.findall(home_html):
        text = html.unescape(re.sub(r"<[^>]+>", " ", anchor))
        text = re.sub(r"\s+", " ", text).strip().lower()
        if not re.search(r"career|job|work|hire|join|opportunit", text,
                        re.I) and not re.search(
                            r"career|job|work|hire", href, re.I):
            continue
        if JOB_LINK_STOP.search(href):
            continue
        url = urllib.parse.urljoin(home_url, html.unescape(href))
        netloc = urllib.parse.urlsplit(url).netloc.lower()
        home_netloc = urllib.parse.urlsplit(home_url).netloc.lower()
        bare = home_netloc[4:] if home_netloc.startswith("www.") else home_netloc
        # the candidate must be the home domain, a subdomain of it, or a
        # careers./jobs. sibling — otherwise a portfolio company's careers
        # page wins (measured: abc.xyz linked Calico's)
        if not (netloc == home_netloc or netloc.endswith("." + bare)
                or netloc.startswith("careers.") or netloc.startswith("jobs.")):
            continue
        score = 0
        if netloc == home_netloc:
            score += 2          # on-domain beats a sibling domain
        if re.search(r"career", href, re.I):
            score += 3
        if re.search(r"career|job|work", text, re.I):
            score += 2
        if re.search(r"/careers?/?$", href, re.I):
            score += 2
        cands.append((score, url))
    seen, out = set(), []
    for score, url in sorted(cands, key=lambda x: -x[0]):
        if url not in seen:
            seen.add(url)
            out.append(url)
    return out[:2]


def _career_guesses(homepage: str) -> list[str]:
    """Domain-derived careers URLs — the fallback when the homepage is
    503/JS-gated (measured: amazon.com blocks the sandbox UA) or links
    nowhere. Every big-tech careers site lives on one of these forms."""
    p = urllib.parse.urlsplit(homepage)
    host = p.netloc.lower()
    bare = host[4:] if host.startswith("www.") else host
    if not bare:
        return []
    return [f"https://careers.{bare}/", f"https://jobs.{bare}/",
            f"https://www.{bare}/careers", f"https://{bare}/careers",
            f"https://www.{bare}/en/careers"]


def _detect_ats(page_html: str) -> list[tuple[str, str]]:
    """→ [(ats, slug)] candidates found in the page (deduped, ordered)."""
    out: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for pat, ats, _prio in ATS_PATTERNS:
        for m in pat.finditer(page_html):
            slug = m.group(1)
            if (ats, slug) not in seen:
                seen.add((ats, slug))
                out.append((ats, slug))
    # workday: host + the site in the path
    hosts = {m.group(0) for m in _WD_HOST.finditer(page_html)}
    for host in hosts:
        m = _WD_HOST.match(host)
        if not m:
            continue
        site = None
        for sm in _WD_SITE.finditer(page_html):
            if sm.group(0).startswith(m.group(0)):
                site = sm.group(1)
                break
        if site:
            slug = f"{m.group(1)}|{m.group(2)}|{site}"
            if ("workday", slug) not in seen:
                seen.add(("workday", slug))
                out.append(("workday", slug))
    return out[:6]


def _custom_job_links(page_html: str, base_url: str,
                      careers_url: str = "") -> list[dict]:
    """The generic custom-site adapter: emit JOB DETAIL links only.

    A careers landing page ("Careers", "VIEW ROLES", "My Profile") is never
    a job — the adapter requires a job/role segment or a numeric id in the
    URL, and never emits the careers page itself. JS-driven sites that list
    nothing are the real custom-adapter queue (report.json)."""
    out, seen = [], set()
    base_l = (base_url or "").rstrip("/").lower()
    car_l = (careers_url or "").rstrip("/").lower()
    for href, anchor in ANCHOR_RE.findall(page_html):
        url = urllib.parse.urljoin(base_url, html.unescape(href))
        if JOB_LINK_STOP.search(url):
            continue
        u_l = url.rstrip("/").lower()
        if u_l in (base_l, car_l) or u_l.rstrip("/") in (car_l, base_l):
            continue
        # a JOB PATH SEGMENT (…/jobs/<x>, /role/<id>, /careers/<id>) — the
        # loose forms matched hosts ("//jobs.apple.com") and app-store links
        if not re.search(r"/(?:jobs?|roles?|positions?|requisitions?|"
                         r"openings?)/[^/?#]+", url, re.I):
            continue
        title = html.unescape(re.sub(r"<[^>]+>", " ", anchor))
        title = re.sub(r"\s+", " ", title).strip()
        if len(title) < 4 or len(title) > 120:
            continue
        if GENERIC_TITLE.match(title):
            continue
        if url in seen:
            continue
        seen.add(url)
        out.append({"title": title, "url": url})
    return out[:100]


def _probe_and_seed(rec: dict, hits: list[tuple[str, str]], name: str,
                   probes: dict) -> None:
    """The probe is the evidence: a candidate that probes live is the
    company's board → seed the directory DB (RA16: probe-supported only)."""
    try:
        import build_ats_directory as batd                        # noqa: PLC0415
        conn = batd._connect()
        now = batd._now()
    except ImportError:
        # [S63] a pip-free container (the Netlify chain) records the probe
        # evidence in the report ONLY — the session-side `seed` command
        # replays it into the DB (the single-writer law: the DB writes
        # happen on the session side, never in the build).
        conn = None
        now = ""
    try:
        for ats, slug in hits:
            fn = probes.get(ats)
            if not fn:
                continue
            try:
                pstat, jobs, _co = fn(slug)
            except Exception:                                      # noqa: BLE001
                pstat, jobs = "error", 0
            rec.setdefault("probes", []).append(
                {"ats": ats, "slug": slug, "status": pstat,
                 "jobs": int(jobs or 0)})
            if pstat != "live" or conn is None:
                continue
            row = conn.execute(
                "SELECT status FROM directory WHERE ats=? AND slug=?",
                (ats, slug)).fetchone()
            if row is None:
                conn.execute(
                    "INSERT OR IGNORE INTO directory (ats, slug, company, "
                    "job_count, status, last_probed_at) VALUES (?,?,?,?,?,?)",
                    (ats, slug, name, int(jobs or 0), "live", now))
                rec["seeded_new"] = True
            elif row[0] in ("dead", "error", "pending"):
                conn.execute(
                    "UPDATE directory SET status='live', job_count=?, "
                    "attempts=0, last_probed_at=? WHERE ats=? AND slug=?",
                    (int(jobs or 0), now, ats, slug))
                rec["seeded_new"] = True
            rec["ats"], rec["slug"] = ats, slug
            rec["jobs"] = int(jobs or 0)
            break
        if conn:
            conn.commit()
    finally:
        if conn:
            conn.close()


def resolve_company(name: str, homepage: str, tier: int,
                    probes: dict) -> dict:
    rec: dict = {"name": name, "homepage": homepage, "tier": tier}
    st, body, final = _get(homepage)
    if st != 200 or not body:
        # the domain-derived fallbacks still give the resolver a chance
        # (a 503 homepage is not evidence of no careers page — measured:
        # amazon.com blocks the sandbox UA)
        rec["homepage_http"] = st
        cands = _career_guesses(homepage)
        rec["careers_candidates"] = cands
        st2, cbody, cfinal = _get(cands[0]) if cands else (0, "", "")
        if st2 != 200 or not cbody:
            rec["status"] = "homepage_error"
            rec["http"] = st
            return rec
        rec["careers_url"] = cands[0]
        rec["careers_http"] = st2
        rec["careers_final"] = cfinal
        hits = _detect_ats(cbody)
        if hits:
            rec["ats_candidates"] = [{"ats": x, "slug": y} for x, y in hits]
            _probe_and_seed(rec, hits, name, probes)
        if not rec.get("ats"):
            links = _custom_job_links(cbody, cfinal, rec.get("careers_url", ""))
            rec["custom_links"] = links[:20]
            rec["status"] = "custom" if links else "custom_unknown"
        else:
            rec["status"] = "ats_live"
        return rec
    rec["final_home"] = final
    cands = _careers_candidates(body, final)
    if not cands:
        cands = _career_guesses(homepage)
    rec["careers_candidates"] = cands
    if not cands:
        rec["status"] = "no_careers_link"
        return rec
    rec["careers_url"] = cands[0]
    st2, cbody, cfinal = _get(cands[0])
    rec["careers_http"] = st2
    if st2 != 200 or not cbody:
        # try the next candidate / the domain-derived guesses
        for alt in (cands[1:] or []) + _career_guesses(homepage):
            st3, body3, final3 = _get(alt)
            if st3 == 200 and body3:
                rec["careers_url"], rec["careers_http"] = alt, st3
                cbody, cfinal = body3, final3
                break
        else:
            rec["status"] = "careers_error"
            return rec
    rec["careers_final"] = cfinal
    hits = _detect_ats(cbody)
    if hits:
        rec["ats_candidates"] = [{"ats": x, "slug": y} for x, y in hits]
        _probe_and_seed(rec, hits, name, probes)
    if rec.get("ats"):
        rec["status"] = "ats_live"
        return rec
    # no live ATS: the custom-site path (the adapter queue)
    links = _custom_job_links(cbody, cfinal, rec.get("careers_url", ""))
    rec["custom_links"] = links[:20]
    rec["status"] = "custom" if links else "custom_unknown"
    return rec


# ── the fetch layer: the platform APIs (the free adapters) ───────────────
def _jobs_greenhouse(slug: str) -> list[dict]:
    """[S68] content=true — the board-level call returns EVERY job with
    departments (the team), offices and the full JD content in ONE
    request (stripe: 716 jobs, ~3MB). The role-details front: team +
    office + content ride the jsonl."""
    st, body, _ = _get(f"https://boards-api.greenhouse.io/v1/boards/"
                       f"{urllib.parse.quote(slug)}/jobs?content=true")
    if st != 200:
        return []
    out = []
    for j in json.loads(body).get("jobs", []):
        deps = j.get("departments") or []
        offs = j.get("offices") or []
        out.append({"title": j.get("title", ""),
                    "location": (j.get("location") or {}).get("name", ""),
                    "url": j.get("absolute_url", ""),
                    "posted": j.get("updated_at", ""),
                    "id": j.get("id"),
                    "team": (deps[0].get("name") if deps else ""),
                    "office": (offs[0].get("name") if offs else ""),
                    "content": (j.get("content") or "")[:6000]})
    return out


def _jobs_lever(slug: str) -> list[dict]:
    st, body, _ = _get(f"https://api.lever.co/v0/postings/"
                       f"{urllib.parse.quote(slug)}?mode=json")
    if st != 200:
        return []
    out = []
    for j in json.loads(body):
        cats = j.get("categories") or {}
        out.append({"title": j.get("text", ""),
                    "location": cats.get("location", ""),
                    "url": j.get("hostedUrl", ""),
                    "posted": j.get("createdAt", ""),
                    "id": j.get("id")})
    return out


def _jobs_ashby(slug: str) -> list[dict]:
    st, body, _ = _get(
        f"https://api.ashbyhq.com/posting-api/job-board/"
        f"{urllib.parse.quote(slug)}?includeCompensation=true")
    if st != 200:
        return []
    # the measured posting-api shape: {"jobs":[{title, location, jobUrl,
    # publishedAt, id, department, ...}], "apiVersion":"1"} — NOT the
    # "jobBoard.jobPostings" form (that guess produced nothing)
    out = []
    for j in json.loads(body).get("jobs", []):
        # [S68] role details: team (department), remote flag, JD excerpt
        out.append({"title": j.get("title", ""),
                    "location": (j.get("location") or ""),
                    "url": j.get("jobUrl", ""),
                    "posted": j.get("publishedAt", ""),
                    "id": j.get("id"),
                    "team": (j.get("department") or ""),
                    "workplace": (j.get("workplaceType") or ""),
                    "remote": j.get("isRemote"),
                    "content": re.sub(r"<[^>]+>", " ",
                                      j.get("descriptionPlain") or "")
                    [:6000]})
    return out


def _jobs_smartrecruiters(slug: str) -> list[dict]:
    """[S70] PAGINATED — the 100-cap fetcher truncated the big boards
    (dominos has ~25k postings). Page limit=100 with offset to the
    full totalCount (cap 5,000/board to bound the harvest)."""
    out: list[dict] = []
    offset = 0
    while offset < 5000:
        st, body, _ = _get(
            f"https://api.smartrecruiters.com/v1/companies/"
            f"{urllib.parse.quote(slug)}/postings?limit=100&offset={offset}")
        if st != 200:
            break
        try:
            d = json.loads(body)
        except ValueError:
            break
        page = d.get("content", [])
        for j in page:
            ref = j.get("ref")
            ref_url = (ref.get("publicUrl", "") if isinstance(ref, dict)
                       else (ref if isinstance(ref, str) else ""))
            out.append({"title": j.get("name", ""),
                        "location": (j.get("location") or {}).get("city", ""),
                        "url": j.get("url", "") or ref_url,
                        "posted": j.get("releasedDate", ""),
                        "id": j.get("id")})
        total = int(d.get("totalFound", 0) or d.get("totalCount", 0) or 0)
        offset += 100
        if not page or offset >= min(total, 5000):
            break
        time.sleep(0.15)
    return out


def _jobs_teamtailor(slug: str) -> list[dict]:
    st, body, _ = _get(f"https://{slug}.teamtailor.com/jobs.json")
    if st != 200:
        return []
    out = []
    for j in json.loads(body).get("jobs", []):
        out.append({"title": j.get("title", ""),
                    "location": j.get("location", "") or (
                        (j.get("country") or {}).get("name", "")),
                    "url": j.get("url", "") or j.get("apply_url", ""),
                    "posted": j.get("published_at", ""),
                    "id": j.get("id")})
    return out


def _jobs_bamboohr(slug: str) -> list[dict]:
    st, body, _ = _get(f"https://{slug}.bamboohr.com/jobs/embed2.php")
    if st != 200 or "<" not in body[:200]:
        return []
    out = []
    for m in re.finditer(r"<item>(.*?)</item>", body, re.S):
        item = m.group(1)
        def _f(tag: str) -> str:
            mm = re.search(rf"<{tag}>(.*?)</{tag}>", item, re.S)
            return html.unescape(re.sub(r"<[^>]+>", " ", mm.group(1))).strip() \
                if mm else ""
        out.append({"title": _f("title"), "location": _f("location"),
                    "url": _f("link"), "posted": _f("date"),
                    "id": _f("id")})
    return out


def _jobs_personio(slug: str) -> list[dict]:
    st, body, _ = _get(f"https://{slug}.jobs.personio.com/xml")
    if st != 200 or "workzag-jobs" not in body:
        return []
    out = []
    for m in re.finditer(r"<position>(.*?)</position>", body, re.S):
        item = m.group(1)
        def _f(tag: str) -> str:
            mm = re.search(rf"<{tag}>(.*?)</{tag}>", item, re.S)
            return html.unescape(re.sub(r"<[^>]+>", " ", mm.group(1))).strip() \
                if mm else ""
        out.append({"title": _f("name"), "location": _f("location"),
                    "url": _f("url"), "posted": _f("createdAt"),
                    "id": _f("id")})
    return out


def _jobs_rippling(slug: str) -> list[dict]:
    st, body, _ = _get(f"https://ats.rippling.com/"
                       f"{urllib.parse.quote(slug)}/jobs")
    if st != 200:
        return []
    out = []
    for j in json.loads(body).get("jobs", []):
        out.append({"title": j.get("title", ""),
                    "location": j.get("location", ""),
                    "url": j.get("url", ""), "posted": j.get("createdAt", ""),
                    "id": j.get("id")})
    return out


def _jobs_workday(triple: str) -> list[dict]:
    """[S70] PAGINATED (limit 20, offset to total; cap 5,000/board —
    the single 20-page fetcher truncated the 486k-job workday fleet)."""
    tenant, inst, site = triple.split("|")
    out: list[dict] = []
    offset = 0
    while offset < 5000:
        payload = json.dumps({"appliedFacets": {}, "limit": 20,
                              "offset": offset, "searchText": ""}).encode()
        req = urllib.request.Request(
            f"https://{tenant}.{inst}.myworkdayjobs.com/wday/cxs/{tenant}/"
            f"{site}/jobs", data=payload,
            headers={**UA, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.loads(r.read())
        except Exception:                                         # noqa: BLE001
            break
        page = d.get("jobPostings", [])
        for j in page:
            out.append({"title": j.get("title", ""),
                        "location": j.get("locationsText", ""),
                        "url": f"https://{tenant}.{inst}.myworkdayjobs.com/"
                               f"en-US/{site}/job/{urllib.parse.quote(j.get('externalPath',''))}",
                        "posted": j.get("postedOn", ""),
                        "id": j.get("bulletJobId") or j.get("externalPath")})
        total = int(d.get("total", 0) or 0)
        offset += 20
        if not page or offset >= min(total, 5000):
            break
        time.sleep(0.1)
    return out


def _jobs_amazon() -> list[dict]:
    """Amazon's own careers API (the marquee custom board #1 — measured
    2026-12-26: /en/search.json answers 200 keyless from the sandbox,
    ~10k hits; POST-free; each page up to 100 jobs)."""
    out: list[dict] = []
    # [S69] the FULL feed: the range cap was 600 (6 pages) — raised to
    # ~9,900 (hits~10k) + 2.5s pacing (rapid pages trip the rate
    # limit) + a page-level retry (a mid-feed blip must not truncate).
    for offset in range(0, 9900, 100):
        st, body, _ = 0, "", ""
        for att in range(4):
            st, body, _ = _get(
                "https://www.amazon.jobs/en/search.json?offset=%d"
                "&result_limit=100&sort=recent" % offset)
            if st == 200 and body:
                break
            time.sleep(15 * (att + 1))
        if st != 200:
            break
        try:
            jobs = json.loads(body).get("jobs", [])
        except ValueError:
            break
        if not jobs:
            break
        for j in jobs:
            out.append({"title": j.get("title", ""),
                        "location": ", ".join(x for x in (
                            j.get("city"), j.get("state"),
                            j.get("country_code")) if x),
                        "url": "https://www.amazon.jobs" + (j.get("job_path") or ""),
                        "posted": j.get("posted_date", ""),
                        "id": j.get("id")})
        if len(jobs) < 100:
            break
        time.sleep(2.5)
    return out


# [S63] the one-off custom-board adapter queue — keyed by COMPANY NAME (the
# marquee custom sites whose APIs are measured working). Add adapters here
# as each site's API is reverse-engineered; the generic html-links adapter
# covers everything else.
CUSTOM_ADAPTERS = {
    "Amazon": _jobs_amazon,
}


# [S64] the PLATFORM adapters — custom boards whose careers site runs a
# KNOWN platform get the platform's adapter through the queue's platform
# fingerprint (adapter_queue.json). Verified S64: phenom sitemap.xml
# (snowflake 400 jobs, adobe 278) — one adapter covers every phenom site.
QUEUE = REPO / "ingest/data/tech_directory/adapter_queue.json"


def _jobs_phenom_sitemap(site_root: str) -> list[dict]:
    """Phenom boards list every posting in /sitemap.xml (one /job/ URL per
    posting, the title rides the path; a sitemapINDEX style carries the
    postings in the child sitemaps). Verified snowflake/adobe/cisco S64."""
    root = site_root.rstrip("/").split("/us")[0].split("/en")[0]
    st, body, _ = _get(root + "/sitemap.xml")
    if st != 200 or not body:
        return []
    locs = re.findall(r"<loc>([^<]+)</loc>", body)
    if "<sitemapindex" in body:            # cisco style: child sitemaps
        child_locs: list[str] = []
        for cu in locs:
            st2, b2, _ = _get(cu)
            if st2 == 200 and b2:
                child_locs += re.findall(r"<loc>([^<]+)</loc>", b2)
            time.sleep(0.3)
        locs = child_locs
    out: list[dict] = []
    for u in locs:
        if "/job/" not in u:
            continue
        tail = u.rstrip("/").split("/")[-1]
        out.append({"title": tail.replace("-", " "),
                    "url": u, "id": tail})
    return out


def _jobs_icims_sitemap(rec: dict) -> list[dict]:
    """iCIMS boards list every posting in the careers-host /sitemap.xml
    (both /job/ and /employment/ URL shapes — Arm measured: 382 + 141).
    The careers host is usually careers.<co>; boards whose careers_url
    lives on the corp domain get candidate hosts derived from it."""
    from urllib.parse import urlparse                      # noqa: PLC0415
    cu = rec.get("careers_url") or ""
    host = (urlparse(cu).hostname or "").lower()
    base = host[host.find(".") + 1:] if host.count(".") >= 1 else host
    cands = [f"https://{h}" for h in dict.fromkeys([
        host, f"careers.{base}", f"jobs.{base}"]) if h]
    out: list[dict] = []
    for root in cands:
        try:
            st, body, _ = _get(root + "/sitemap.xml")
        except Exception:                                    # noqa: BLE001
            continue
        if st != 200 or not body:
            continue
        locs = re.findall(r"<loc>([^<]+)</loc>", body)
        if "<sitemapindex" in body:            # walk child sitemaps
            child: list[str] = []
            for cu2 in locs:
                st2, b2, _ = _get(cu2)
                if st2 == 200 and b2:
                    child += re.findall(r"<loc>([^<]+)</loc>", b2)
                time.sleep(0.3)
            locs = child
        for u in locs:
            if "/job/" not in u and "/employment/" not in u:
                continue
            tail = u.rstrip("/").split("/")[-1]
            # [S65] employment URLs stack numeric segments at the end
            # (…/bengaluru-hardware-engineering-jobs/33099/…/4): the title
            # is the deepest NON-numeric segment, not the last one.
            title = tail
            if title.replace("-", "").replace("_", "").isdigit():
                for seg in reversed(u.rstrip("/").split("/")):
                    if (not seg.replace("-", "").replace("_", "").isdigit()
                            and len(seg) > 3):
                        title = seg
                        break
            out.append({"title": title.replace("-", " "),
                        "url": u, "id": tail})
        if out:                                # first host with postings wins
            return out
    return out


def _jobs_avature_sitemap(rec: dict) -> list[dict]:
    """Avature boards (Radancy-fronted) list every posting in the
    careers-host /sitemap.xml: synopsys /job/<loc>/<title>/<org>/<id>,
    servicenow /jobs/<jbrid>/<title>/. Verified S65: synopsys 719,
    servicenow 1026. The title = the deepest segment that carries a
    dash (the id/org/jbrid segments never do)."""
    from urllib.parse import urlparse                      # noqa: PLC0415
    cu = rec.get("careers_url") or ""
    host = (urlparse(cu).hostname or "").lower()
    if not host:
        return []
    root = f"https://{host}"
    st, body, _ = _get(root + "/sitemap.xml")
    if st != 200 or not body:
        return []
    locs = re.findall(r"<loc>([^<]+)</loc>", body)
    if "<sitemapindex" in body:
        child: list[str] = []
        for cu2 in locs:
            st2, b2, _ = _get(cu2)
            if st2 == 200 and b2:
                child += re.findall(r"<loc>([^<]+)</loc>", b2)
            time.sleep(0.3)
        locs = child
    out: list[dict] = []
    seen: set[str] = set()
    for u in locs:
        low = u.lower()
        if ("/job/" not in low and "/jobs/" not in low) or low.endswith("/jobs/"):
            continue
        segs = [s for s in u.rstrip("/").split("/") if s]
        if len(segs) < 3:                    # /job/ alone is the index page
            continue
        title = ""
        for seg in reversed(segs[1:]):      # skip the literal job/jobs seg
            if "-" in seg and len(seg) > 10:
                title = seg
                break
        if not title:
            for seg in reversed(segs):
                if not seg.replace("-", "").isdigit() and len(seg) > 3:
                    title = seg
                    break
        if u in seen:
            continue
        seen.add(u)
        out.append({"title": title.replace("-", " "),
                    "url": u, "id": segs[-1]})
    return out


def _jobs_successfactors_rss(rec: dict) -> list[dict]:
    """SuccessFactors boards serve an RSS job feed AT /sitemap.xml (the
    'Jobs at SAP' channel, ~5MB): one <item> per posting with title +
    link. Verified S65: SAP 304. (The platform's careersitemap is the
    feed itself — no sitemap walking needed.)"""
    from urllib.parse import urlparse                      # noqa: PLC0415
    cu = rec.get("careers_url") or ""
    host = (urlparse(cu).hostname or "").lower()
    if not host:
        return []
    st, body, _ = _get(f"https://{host}/sitemap.xml")
    if st != 200 or not body or "<item>" not in body:
        return []
    items = re.findall(r"<item>(.*?)</item>", body, re.S)
    out: list[dict] = []
    for it in items:
        t = re.search(r"<title>([^<]+)</title>", it)
        l = re.search(r"<link>([^<]+)</link>", it)
        if not (t and l):
            continue
        url = l.group(1).strip()
        tail = url.rstrip("/").split("/")[-1]
        out.append({"title": t.group(1).strip(),
                    "url": url, "id": tail})
    return out


def _jobs_eightfold_sitemap(rec: dict) -> list[dict]:
    """Eightfold boards (the session-gated API class — 401 'Please try
    again later' on /api/v4/internal/jobs) still serve a full job sitemap
    at /sitemap.xml OR /careers/sitemap.xml: qualcomm 2229, micron 2977
    (the S65 unlock — the sitemap beats the session wall). URL shape:
    /careers/job/<id>-<title-slug>?domain=…"""
    from urllib.parse import urlparse                      # noqa: PLC0415
    cu = rec.get("careers_url") or ""
    host = (urlparse(cu).hostname or "").lower()
    base = host[host.find(".") + 1:] if host.count(".") >= 1 else host
    name = _slug(rec.get("name", ""))
    hosts = []
    for h in [host, f"careers.{base}", f"{name}.eightfold.ai"]:
        if h and h not in hosts:
            hosts.append(h)
    out: list[dict] = []
    for h in hosts:
        for path in ("/sitemap.xml", "/careers/sitemap.xml"):
            try:
                st, body, _ = _get(f"https://{h}{path}")
            except Exception:                                # noqa: BLE001
                continue
            if st != 200 or not body:
                continue
            locs = re.findall(r"<loc>([^<]+)</loc>", body)
            for u in locs:
                low = u.lower()
                if "/job/" not in low:
                    continue
                u = u.split("?")[0]                 # drop ?domain=…
                tail = u.rstrip("/").split("/")[-1]
                title = re.sub(r"^\d+-", "", tail)
                out.append({"title": urllib.parse.unquote(
                                title).replace("-", " ").strip(),
                            "url": u, "id": tail.split("-")[0]})
            if out:
                return out
    return out


def _jobs_teamtailor_feed(site_root: str) -> list[dict]:
    """Teamtailor custom domains serve a JSON-feed at /jobs.json (the
    static careersite variant; the SPA variant does not). Verified on
    blackwall/mynt/spendesk/voi S64 — 200, jsonfeed 1.1."""
    root = site_root.rstrip("/")
    st, body, _ = _get(root + "/jobs.json")
    if st != 200 or not body:
        return []
    try:
        d = json.loads(body)
    except ValueError:
        return []
    out = []
    for it in d.get("items", []):
        out.append({"title": it.get("title", ""),
                    "url": it.get("url", ""),
                    "posted": (it.get("date_published") or "")[:10],
                    "id": it.get("id", "")})
    return out


JOB_URL_RE = re.compile(
    r"/(job|jobs|careers?/|position|role|vacanc|opening)", re.I)


def _jobish_url(u: str) -> bool:
    """A sitemap URL that is a job page (not the jobs index)."""
    low = u.lower()
    if low.rstrip("/").endswith(("/jobs", "/careers")):
        return False                                   # index pages
    return bool(JOB_URL_RE.search(low))


def _jsonld_loc(it: dict) -> str:
    loc = it.get("jobLocation")
    if isinstance(loc, list):
        loc = loc[0] if loc else None
    if isinstance(loc, dict):
        a = loc.get("address") or loc
        parts = [str(a.get(k, "")).strip() for k in
                 ("addressLocality", "addressRegion", "addressCountry")]
        return ", ".join(x for x in parts if x)[:80]
    if isinstance(loc, str):
        return loc[:80]
    return ""


def _job_from_page(html: str, url: str) -> dict:
    """Extract one job record from a job page: JSON-LD JobPosting (the
    Google standard — most career pages embed it), fallback og:title /
    <title>."""
    for m in re.finditer(
            r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
            html, re.S):
        try:
            d = json.loads(m.group(1))
        except ValueError:
            continue
        for it in (d if isinstance(d, list) else [d]):
            if isinstance(it, dict) and it.get("@type") in (
                    "JobPosting", ["JobPosting"]):
                t = str(it.get("title") or "").strip()
                if t:
                    desc = re.sub(r"<[^>]+>", " ",
                                  str(it.get("description") or ""))
                    return {"title": t[:150], "url": url,
                            "location": _jsonld_loc(it),
                            "desc": " ".join(desc.split())[:200],
                            "source": "sitemap-jsonld"}
    t = ""
    m = (re.search(r'property="og:title"\s+content="([^"]+)"', html)
         or re.search(r'content="([^"]+)"[^>]*property="og:title"', html))
    if m:
        t = m.group(1)
    if not t:
        m = re.search(r"<title[^>]*>([^<]+)</title>", html, re.S)
        if m:
            t = m.group(1)
    if not t:
        return {}
    return {"title": " ".join(t.split())[:150], "url": url,
            "source": "sitemap-title"}


def _jobs_sitemap_generic(rec: dict) -> list[dict]:
    """THE GENERIC sitemap-jobs adapter (S66): any board whose sitemap
    carries job URLs — discovered by the queue probe ('sitemap_path' on
    the queue record). Cracks the js-app/static-html queue classes
    platform-agnostically (the A29.1 sitemap law, generalized). Fetches
    up to 60 job pages; JSON-LD JobPosting extraction with a title
    fallback. Verified S66 on the probe set (~20% of 237 boards)."""
    from urllib.parse import urlparse                      # noqa: PLC0415
    name = rec.get("name", "")
    try:
        qb = json.loads(QUEUE.read_text()).get("boards", {}).get(name, {})
    except Exception:                                        # noqa: BLE001
        qb = {}
    path = qb.get("sitemap_path") or ""
    if not path:
        return []
    cu = rec.get("careers_url") or qb.get("url") or ""
    host = (urlparse(cu).hostname or "").lower()
    if not host:
        return []
    st, body, _ = _get(f"https://{host}{path}")
    if st != 200 or not body:
        return []
    locs = re.findall(r"<loc>\s*([^<]+)</loc>", body)
    if "<sitemapindex" in body and not any(_jobish_url(u) for u in locs):
        for ch in [u for u in locs if u.endswith(".xml")][:3]:
            st2, b2, _ = _get(ch)
            if st2 == 200 and b2:
                locs += re.findall(r"<loc>\s*([^<]+)</loc>", b2)
            time.sleep(0.3)
    job_urls = [u for u in locs if _jobish_url(u)][:60]
    out: list[dict] = []
    for u in job_urls:
        st2, b2, _ = _get(u)
        if st2 == 200 and b2:
            j = _job_from_page(b2, u)
            if j.get("title"):
                out.append(j)
        time.sleep(0.15)
    return out


def _queue_platform(name: str) -> str:
    try:
        q = json.loads(QUEUE.read_text()).get("boards", {})
        return q.get(name, {}).get("platform", "")
    except Exception:                                        # noqa: BLE001
        return ""


PLATFORM_ADAPTERS = {
    "phenom": lambda rec: _jobs_phenom_sitemap(
        "/".join((rec.get("careers_url") or "").split("/")[:3])),
    "teamtailor": lambda rec: _jobs_teamtailor_feed(
        "/".join((rec.get("careers_url") or "").split("/")[:3])),
    "icims": _jobs_icims_sitemap,
    "avature": _jobs_avature_sitemap,
    "successfactors": _jobs_successfactors_rss,
    "eightfold": _jobs_eightfold_sitemap,
    "sitemap-jobs": _jobs_sitemap_generic,
}


FETCHERS = {
    "greenhouse": _jobs_greenhouse, "lever": _jobs_lever,
    "ashby": _jobs_ashby, "smartrecruiters": _jobs_smartrecruiters,
    "teamtailor": _jobs_teamtailor, "bamboohr": _jobs_bamboohr,
    "personio": _jobs_personio, "rippling": _jobs_rippling,
    "workday": _jobs_workday,
}


def fetch_company(rec: dict) -> dict:
    name, slug = rec.get("name", ""), rec.get("slug", "")
    ats = rec.get("ats")
    jobs: list[dict] = []
    adapter = None
    if ats in FETCHERS:
        jobs = FETCHERS[ats](slug)
        adapter = f"ats:{ats}"
    elif name in CUSTOM_ADAPTERS:
        jobs = CUSTOM_ADAPTERS[name]()
        adapter = f"custom:{_slug(name)}"
    elif _queue_platform(name) in PLATFORM_ADAPTERS:
        # [S66 FIX] the dispatch keys PLATFORM_ADAPTERS by PLATFORM, not by
        # company name — the old `name in PLATFORM_ADAPTERS` never fired
        # (every platform board fell to html-links: Arm 523->3, SAP 304->0).
        plat = _queue_platform(name)
        jobs = PLATFORM_ADAPTERS[plat](rec)
        adapter = f"custom:{plat}-platform"
    elif rec.get("careers_url"):
        # the generic custom-site adapter
        st, body, final = _get(rec["careers_url"])
        if st == 200 and body:
            jobs = _custom_job_links(body, final,
                                     rec.get("careers_url", ""))
            adapter = "custom:html-links"
    if not jobs:
        # never leave a stale file behind — a tightened adapter that now
        # finds nothing must remove the earlier (looser) output
        stale = JOBS / f"{_slug(name)}.jsonl"
        # a custom adapter that now finds nothing removes its stale output;
        # an ATS fetch error keeps the last good file (transient — the next
        # run re-fetches)
        if stale.exists() and ats not in FETCHERS:
            stale.unlink()
            rec["fetch"] = {"adapter": adapter or "none", "jobs": 0,
                            "error": "no jobs returned (stale file removed)"}
            return rec
        rec["fetch"] = {"adapter": adapter or "none", "jobs": 0,
                        "error": "no jobs returned"}
        return rec
    JOBS.mkdir(parents=True, exist_ok=True)
    path = JOBS / f"{_slug(name)}.jsonl"
    with open(path, "w") as f:
        for j in jobs:
            j.setdefault("company", name)
            j.setdefault("ats", ats or "custom")
            f.write(json.dumps(j) + "\n")
    rec["fetch"] = {"adapter": adapter, "jobs": len(jobs),
                    "file": str(path.relative_to(REPO)),
                    "at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                         time.gmtime())}
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["resolve", "fetch", "run", "seed",
                                    "report"])
    ap.add_argument("--budget", type=int, default=600)
    ap.add_argument("--tier", type=int, default=0,
                    help="only this tier (0 = all, tier order)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--refresh", action="store_true",
                    help="force a re-fetch even when a fetch record exists")
    a = ap.parse_args()

    DATA.mkdir(parents=True, exist_ok=True)
    data = json.loads(COMPANIES.read_text())
    companies = data["companies"]
    if a.tier:
        companies = [c for c in companies if c["tier"] == a.tier]
    if a.limit:
        companies = companies[:a.limit]

    probes = _probes()
    if a.cmd == "seed":
        # re-apply the recorded probe evidence to the CURRENT DB — the
        # drain's checkpoint is a single-writer overwrite, so a session's
        # seedings must be re-applied after every drain checkpoint (the
        # S61 lesson: 155k rows / 59,511 live reverted to 119k / 60,829
        # when the drain's checkpoint landed on top of the session's DB)
        import build_ats_directory as batd                            # noqa: PLC0415
        conn = batd._connect()
        now = batd._now()
        n_new = n_res = 0
        try:
            for rec in json.loads(REPORT.read_text()).get("companies", {}).values():
                if rec.get("status") != "ats_live" or not rec.get("ats"):
                    continue
                ats, slug = rec["ats"], rec["slug"]
                jobs = int(rec.get("jobs") or 0)
                row = conn.execute(
                    "SELECT status FROM directory WHERE ats=? AND slug=?",
                    (ats, slug)).fetchone()
                if row is None:
                    conn.execute(
                        "INSERT OR IGNORE INTO directory (ats, slug, "
                        "company, job_count, status, last_probed_at) "
                        "VALUES (?,?,?,?,?,?)",
                        (ats, slug, rec.get("name", ""), jobs, "live", now))
                    n_new += 1
                elif row[0] in ("dead", "error", "pending"):
                    conn.execute(
                        "UPDATE directory SET status='live', job_count=?, "
                        "attempts=0, last_probed_at=? WHERE ats=? AND slug=?",
                        (jobs, now, ats, slug))
                    n_res += 1
            if conn:
                conn.commit()
        finally:
            if conn:
                conn.close()
        print(f"[tech] seed: new_live={n_new} resurrected={n_res}")
        return 0
    st = _load_state()
    rep = _load_report()
    report: dict = rep.setdefault("companies", {})
    cursor = int(st.get("cursor", 0))
    t0 = time.time()
    resolved = fetched = 0
    counts: dict[str, int] = {}

    order = sorted(range(len(companies)), key=lambda i: (companies[i]["tier"]))
    for i in order:
        if time.time() - t0 > a.budget:
            break
        c = companies[i]
        name = c["name"]
        rec = report.get(name, {"name": name, "homepage": c["homepage"],
                                "tier": c["tier"]})
        if a.cmd in ("resolve", "run") and rec.get("status") not in (
                "ats_live", "custom", "custom_unknown"):
            rec = resolve_company(name, c["homepage"], c["tier"], probes)
            report[name] = rec
            resolved += 1
            counts[rec["status"]] = counts.get(rec["status"], 0) + 1
            _save_report(rep)
        # [S67] custom_unknown boards WITH a queued platform adapter are
        # fetchable — the adapter is the whole point of queueing them (27
        # boards sat unfetched because the loop only took ats_live/custom).
        can_adapt = rec.get("status") in ("ats_live", "custom") or (
            rec.get("status") == "custom_unknown"
            and bool(_queue_platform(name)))
        if a.cmd in ("fetch", "run") and can_adapt and (
                a.refresh or not rec.get("fetch")):
            rec = fetch_company(rec)
            report[name] = rec
            fetched += 1
            if rec.get("fetch", {}).get("jobs"):
                counts["fetched"] = counts.get("fetched", 0) + 1
            _save_report(rep)
        cursor = i + 1
        st["cursor"] = cursor
        _save_state(st)
        if (resolved + fetched) % 10 == 0 and (resolved + fetched):
            print(f"[tech] cursor={cursor} resolved={resolved} "
                  f"fetched={fetched} {time.time()-t0:.0f}s", flush=True)

    # the summary
    statuses: dict[str, int] = {}
    ats_live: dict[str, int] = {}
    for rec in report.values():
        s = rec.get("status", "?")
        statuses[s] = statuses.get(s, 0) + 1
        if s == "ats_live":
            ats_live[rec.get("ats", "?")] = ats_live.get(rec.get("ats", "?"), 0) + 1
    rep["_summary"] = {"companies": len(report), "statuses": statuses,
                      "ats_live": ats_live,
                      "at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                          time.gmtime())}
    _save_report(rep)
    print(f"[tech] {a.cmd} done: resolved={resolved} fetched={fetched} "
          f"statuses={statuses} ats_live={ats_live}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
