"""Generalized CUSTOM JOB SITE adapters (S13) — non-Workday ATS boards.

The multi-company dump/watch chain speaks ONE internal contract:

    list rows  {reqId, title, company, url, externalPath, locationsText,
                postedOn, timeType, ...}          (workday list-row shape)
    detail     {jobPostingInfo: {title, location, additionalLocations,
                jobDescription, timeType, startDate, externalUrl,
                jobReqId, country, ...},
                hiringOrganization: {name}, similarJobs: []}

This module maps public one-call board APIs onto that contract so the
WHOLE phase chain (list → details → countryfilter → tagfacets →
corroborate → titlesearch → finish → 49-col CSV) and the GHA watch run
unchanged for non-Workday sites. Adding a future site = one adapter
class here (~80 lines of mapping) — no phase changes anywhere.

Spec grammar (the dispatch seam):

    ats:greenhouse:{org}    e.g. ats:greenhouse:anthropic
    ats:ashby:{org}         e.g. ats:ashby:openai
    ats:lever:{org}         e.g. ats:lever:weride      (S16)
    ats:workable:{org}      e.g. ats:workable:tp-link-usa-corp  (S16)
    {tenant}|{instance}|{site}           workday (unchanged legacy form)

Adapter economics (vs workday): both APIs return the ENTIRE board with
full descriptions in ONE request (workday needs 1 page-request per 20
rows + 1 detail request per row). The adapter caches that single fetch
per process (60s TTL) — list, per-row details, and the watch's
enrichment all serve from it: ZERO extra network.

Country classification (the S13 lesson, applied by design): the
authoritative country comes from the payload itself — greenhouse
`offices[].location` ("San Francisco, California, United States"),
ashby `address.postalAddress.addressCountry` ("United States") — so
adapters classify AT LIST TIME (any-US-office semantics) and report
meta["country_client"]=False: no detail-fetch classification, no token
undercounts (the netflix lesson), no UK-poison (the tencent lesson).

postedOn: workday serves censored labels ("Posted 30+ Days Ago");
these APIs serve EXACT ISO timestamps (first_published / publishedAt).
The adapter emits BOTH: the workday-compatible label ("Posted N Days
 Ago", never artificially censored — the censor was a workday API
limitation) for the repost-detector/implied-date machinery, and the
raw ISO on the row (firstPublishedIso) for future absolute-basis work.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import http.cookiejar
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from html import unescape
from typing import Optional

from ..config import Config
from . import workday
from .base import USER_AGENT, fetch_json, fetch_text

_SPEC_RE = re.compile(
    r"^ats:(greenhouse|ashby|lever|workable|feishuhire|paylocity|adp|jazzhr|"
    r"teamtailor|radancy|rippling|breezy|jobvite|oraclehcm|bamboohr|j2w|"
    r"ultipro|talentadore|workstream|ttiproxy|sanity|wpjobboard|wuxibio|"
    r"smartrecruiters|trakstar|icims|paycom|"
    r"trinethire|mokahr|personio|isolved|tribepad|"
    r"cwsjobs|"
    r"antintl):([A-Za-z0-9_.\-|/]+)$")
# S14 registry-driven custom grammar: 'custom:{kind}' where kind ∈ _ADAPTERS
# (own-platform boards — the platform IS the company; adding one = a class
# + a registry entry, no grammar edit).
# S31: optional :key suffix — custom:ssrpage:{key} (one class,
# many contracts). Backward compatible: bare custom:kind keeps working.
_CUSTOM_RE = re.compile(
    r"^custom:([a-z0-9_]+)(?::([a-z0-9_.\-|/]+))?$")

# per-process one-fetch cache: {spec: (fetched_at, jobs_payload)}
_CACHE: dict[str, tuple[float, list[dict]]] = {}
_CACHE_TTL = 60.0
_TEXT_CACHE: dict[str, tuple[float, str]] = {}     # S21: html/portal pages
_TEXT_CACHE_TTL = 900.0


def _fetch_text_cached(url: str, spec: str, cfg: "Config") -> str:
    """One text fetch per process per spec (15-min TTL) — the S21
    multi-page adapters (radancy 26-page walk, jazzhr board html) must
    not re-walk their list on every detail call."""
    now = time.monotonic()
    hit = _TEXT_CACHE.get(url)
    if hit and now - hit[0] < _TEXT_CACHE_TTL:
        return hit[1]
    text = fetch_text(url, cfg=cfg)
    _TEXT_CACHE[url] = (time.monotonic(), text)
    return text


def _fetch_text_resilient(url: str, spec: str, cfg: "Config") -> str:
    """_fetch_text_cached + curl_cffi chrome131 fallback (S23).

    The static-page adapter class (greenland/autelenergy/aden…) hits
    TLS-fingerprint WAFs: requests→403 (adengroup.com) or persistent
    Shopify 429 (autelenergy.us) while an impersonated chrome131
    client serves the full page from the SAME egress IP. The fallback
    result enters the shared per-process cache so the details phase
    (a fresh subprocess) re-walks identically. curl_cffi is optional
    (fresh runners) — without it the ORIGINAL error propagates and the
    chain's existing failure contract reports it."""
    try:
        return _fetch_text_cached(url, spec, cfg)
    except Exception as exc:
        try:
            from curl_cffi import requests as cffi_requests
        except ImportError:
            raise exc from None
        try:
            r = cffi_requests.get(
                url, impersonate="chrome131",
                timeout=cfg.http_timeout_s,
                headers={"User-Agent": USER_AGENT})
            r.raise_for_status()
            text = r.text
        except Exception:
            raise exc from None       # original error = the contract
        _TEXT_CACHE[url] = (time.monotonic(), text)
        return text


def is_site_spec(spec: str) -> bool:
    """True when the board spec routes to a custom-site adapter."""
    if _SPEC_RE.match((spec or "").strip()):
        return True
    m = _CUSTOM_RE.match((spec or "").strip())
    return bool(m and m.group(1) in _ADAPTERS)


def parse_site(spec: str) -> tuple[str, str]:
    """'ats:ashby:openai' → ('ashby', 'openai'); 'custom:bytedance' →
    ('bytedance', ''). Raises ValueError with the registered kinds."""
    s = (spec or "").strip()
    m = _SPEC_RE.match(s)
    if m:
        return m.group(1), m.group(2)
    m = _CUSTOM_RE.match(s)
    if m and m.group(1) in _ADAPTERS:
        return m.group(1), m.group(2) or ""
    raise ValueError(
        f"not a site spec: {spec!r} (expected 'ats:kind:org' with kind in "
        f"greenhouse|ashby|lever|workable|feishuhire|paylocity|adp|"
        f"breezy|jobvite|oraclehcm|bamboohr|j2w|ultipro|talentadore|"
        f"workstream|ttiproxy|sanity|wpjobboard|wuxibio|antintl|"
        f"smartrecruiters|trakstar|icims|paycom|"
        f"greenland|jereh|autelenergy|aden|mandarinoriental|wuxiapptec|"
        f"blacksesame|ecovacsus|accutar|hitgen|insilico|orbbec|"
        f"visionnav|verisilicon|uniview, "
        f"or 'custom:kind' with kind in "
        f"{sorted(k for k in _ADAPTERS)})")


# ── dispatch seam (callers import THIS, not workday) ─────────────────────

# S25: adapter kinds whose list_board accepts include_remote (the
# remote-OK policy). Others ignore the flag (honest — no remote signal).
_ADAPTER_ACCEPTS_REMOTE = {"greenhouse": True, "ashby": True,
                           "lever": True, "workable": True,
                           # S30: SR location.remote flag;
                           # trakstar/icims/paycom remote
                           # tokens in location text
                           "smartrecruiters": True,
                           "trakstar": True, "icims": True,
                           "paycom": True}

# D-S28-2: the adapter classes that accept geo_scope="non_cn" (the
# exhaustive-collection scope). S27 shipped greenhouse/ashby/lever/
# workable; S28 extends to the feishuhire/adp/paylocity site classes
# + workday tenants (the site_boards dispatcher routes non-ats specs
# to workday.list_board with the gate). A kind NOT in this set IGNORES
# the flag (the S24 honesty convention — never guess a scope a class
# can't evidence).
_ADAPTER_GEO_SCOPE = {"greenhouse", "ashby", "lever", "workable",
                      "feishuhire", "adp", "paylocity",
                      # S30 RE wave: all four carry country
                      # evidence (SR ISO code; trakstar
                      # country span; icims loc-code prefix;
                      # paycom plain-loc + remoteType)
                      "smartrecruiters", "trakstar", "icims",
                      "paycom", "teamtailor",
                      # S31 wave: ssrpage contracts, moka,
                      # personio, tribepad, trinethire carry
                      # location evidence
                      "ssrpage", "mokahr", "personio",
                      "tribepad", "trinethire", "longi",
                      "infold", "j2w"}

# ── D-S27-2: the non_cn collection scope ─────────────────────────────────
# Row membership for geo_scope="non_cn" boards: keep iff the row's own
# location evidence does NOT say mainland China, OR the row says remote
# (remote-even-China-anchored rows are collected + flagged; the
# expat-oriented vs China-local filtering decision happens in the UI,
# per the user's "collect broad, filter later" directive). HK/TW/MO are
# deliberately NOT matched here — they get their own geo flags.
_CN_CITY_TOKENS = frozenset("""
beijing peking shanghai hangzhou shenzhen guangzhou canton chengdu suzhou
nanjing nanking wuhan hankou xiamen xian xianyang tianjin tientsin
chongqing chungking hefei feidong changsha zhuzhou qingdao tsingtao
dalian ningbo ningpo wuxi dongguan foshan zhuhai zhongshan huizhou
zhengzhou shenyang mukden harbin kunming guiyang fuzhou quanzhou jinan
xuzhou changchun shantou zibo yantai weifang
taiyuan hohhot lanzhou urumqi nanning guilin haikou sanya lhasa xining
yinchuan changzhou yangzhou taicang nantong jiaxing shaoxing wenzhou
zhangjiagang changshu cixi mianyang luzhou huzhou jiujiang xinxiang
luoyang kaifeng shijiazhuang tangshan baoding langfang datong anshan
fushun pudong nanshan futian baoan longgang huizhou
""".split())
_CN_PROV_TOKENS = frozenset("""
guangdong zhejiang jiangsu shandong sichuan hubei hunan anhui fujian
henan hebei shanxi shaanxi liaoning jilin heilongjiang yunnan guizhou
guangxi hainan gansu qinghai ningxia xinjiang tibet innermongolia
""".split())
_CN_CODES = frozenset({"cn", "chn", "prc"})
_CJK_LOC_RE = re.compile(r"[\u4e00-\u9fff]")


def _text_is_cn_sited(text: str) -> bool:
    """D-S27-2: does this location text say MAINLAND China? Token-level
    matching (city/province/ISO-code words or any CJK char); 'china' as
    a substring (covers 'Remote, China' / 'Shanghai, China' dialects).
    Known limits, accepted: kanji/kana Japanese locations false-positive
    as CN (rare on these boards); 'china' substrings like 'Chinatown'."""
    t = (text or "").strip().lower()
    if not t:
        return False
    if "china" in t or "中国" in t:
        return True
    if _CJK_LOC_RE.search(t):
        return True
    for seg in re.split(r"[,|·/]+", t):
        seg = seg.strip()
        if seg in _CN_CODES:
            return True
        toks = set(re.split(r"[\s\-()]+", seg))
        if toks & _CN_CITY_TOKENS or toks & _CN_PROV_TOKENS:
            return True
    return False


def list_board(spec: str, *, country: Optional[str] = None,
               time_type: Optional[str] = None,
               cfg: Optional[Config] = None, sleep_s: float = 0.2,
               progress_every: int = 0,
               progress_label: str = "list",
               client_filter: bool = True,
               include_remote: bool = False,
               geo_scope: Optional[str] = None,
               ) -> tuple[dict[str, dict], dict]:
    """workday.list_board's contract for ANY board spec. Routes to the
    matching adapter; a workday spec (no 'ats:' prefix) goes to the
    workday path unchanged (byte-identical behavior).

    S25 remote-OK policy: include_remote=True keeps rows whose own
    data says the role is remote-friendly even when the country does
    not match ("any remote-ok role is basically US-based" — D-S25-2).
    Opt-in per watch config; adapters without a remote signal ignore
    the flag (never guessed — the S24 honesty convention).

    S28 D-S28-2: geo_scope="non_cn" routes to every class in
    _ADAPTER_GEO_SCOPE (feishuhire/adp/paylocity join the S27 four)
    and to the workday tenant path (no country facet — the full board
    + a client-side non-CN gate)."""
    if is_site_spec(spec):
        kind, org = parse_site(spec)
        adapter = _ADAPTERS[kind](org, cfg or Config())
        kw = {}
        if _ADAPTER_ACCEPTS_REMOTE.get(kind):
            kw["include_remote"] = include_remote
        if geo_scope and kind in _ADAPTER_GEO_SCOPE:
            kw["geo_scope"] = geo_scope
        if kw:
            return adapter.list_board(country=country,
                                      time_type=time_type,
                                      progress_label=progress_label, **kw)
        return adapter.list_board(country=country, time_type=time_type,
                                  progress_label=progress_label)
    return workday.list_board(spec, country=country, time_type=time_type,
                              cfg=cfg, sleep_s=sleep_s,
                              progress_every=progress_every,
                              progress_label=progress_label,
                              client_filter=client_filter,
                              geo_scope=geo_scope)


def detail_payload(spec: str, external_path: str,
                   cfg: Optional[Config] = None,
                   country: Optional[str] = None,
                   time_type: Optional[str] = None) -> Optional[dict]:
    """workday.detail_payload's contract for ANY board spec: the raw
    payload for one posting, identified by its externalPath (adapters
    accept either the path form '/jobs/{id}' or the bare reqId).

    S15 seam threading (design §6): `country`/`time_type` are OPTIONAL
    and only the greenhouse adapter consults them — its list-time
    ladder verdict must also produce the detail payload's country
    descriptor so the two agree by construction. Adapters whose
    payloads carry authoritative structured fields (ashby
    addressCountry, custom boards' server-side filters) ignore the
    params: their detail payloads are already the source of truth."""
    if is_site_spec(spec):
        kind, org = parse_site(spec)
        adapter = _ADAPTERS[kind](org, cfg or Config())
        return adapter.detail_payload(external_path, country=country,
                                      time_type=time_type)
    return workday.detail_payload(workday.parse_board(spec), external_path,
                                  cfg or Config())


# ── shared helpers ───────────────────────────────────────────────────────

def _posted_label(iso: Optional[str]) -> tuple[str, str]:
    """ISO timestamp → (workday-style label, iso-normalized). The label
    drives the existing repost-detector / implied-post-date machinery;
    numeric labels are never artificially censored (the '30+' censor
    was a workday API limitation, not a property of these APIs)."""
    if not iso:
        return "", ""
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return "", ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    days = (date.today() - dt.astimezone(timezone.utc).date()).days
    if days < 0:
        days = 0
    label = "Posted Today" if days == 0 else f"Posted {days} Days Ago"
    return label, dt.date().isoformat()


def _fetch_cached(url: str, spec: str, cfg: Config) -> list[dict]:
    """One fetch per process per spec (TTL-bounded); returns the jobs
    list. Transport failures raise — the phase chain's existing B1
    fail-safe contract handles them exactly as workday's would.
    S16: lever's API serves a TOP-LEVEL LIST (not {jobs: []}) — both
    payload shapes accepted here."""
    now = time.monotonic()
    hit = _CACHE.get(spec)
    if hit and now - hit[0] < _CACHE_TTL:
        return hit[1]
    payload = fetch_json(url, cfg=cfg)
    if isinstance(payload, list):
        jobs = payload
    else:
        jobs = payload.get("jobs") or []
    if not isinstance(jobs, list):
        raise RuntimeError(f"{url}: unexpected payload (jobs not a list)")
    _CACHE[spec] = (now, jobs)
    return jobs


def _dedup_keep_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for x in items:
        if x and x not in seen:
            seen.add(x)
            out.append(x)
    return out


# ── greenhouse ───────────────────────────────────────────────────────────

# S15: hoisted module-level (was an AshbyAdapter class attr) so the
# greenhouse metadata timeType extractor shares ONE table — no drift
# between the two dialect normalizers.
_TT = {"fulltime": "Full time", "full-time": "Full time",
       "full time": "Full time",     # S30: paycom dialect
       "parttime": "Part time", "part-time": "Part time",
       "part time": "Part time",
       "contract": "Contract", "internship": "Internship",
       "temporary": "Temporary",
       # feishu recruit_type dialect (live-observed on minimax 2026-09)
       "outsourced": "Contract"}


class GreenhouseAdapter:
    """boards-api.greenhouse.io/v1/boards/{org}/jobs?content=true —
    the whole board (descriptions included) in one public call.

    Field map (live-pinned 2026-09-19 on anthropic, 609 jobs):
      reqId            requisition_id (falls back to the numeric id —
                       baidu serves NO requisition_id at all, the ashby
                       GUID precedent)
      url              absolute_url (job-boards.greenhouse.io/…)
      locationsText    location.name ("San Francisco, CA | Seattle, WA")
      postedOn         label from first_published (EXACT, never censored)
      departments      departments[].name → jobFamilyGroup tags
      questions        NOT in the public payload — the questionnaires
                       phase skips for adapters (questionnaireId blank)

    Country classification — S15 dialect ladder (`_job_in_country`,
    design docs/s15_greenhouse_dialects_design.md §4). The 2026-09-19
    office-last-segment classifier was pinned on anthropic and breaks
    on three of the four S15 boards (baidu default-office, byd
    malformed CA-zip offices, neteasegames empty offices + semicolon
    country tokens in location.name). The ladder, first hit wins:
      1. explicit target-country phrase in a location.name SEGMENT
         (per-segment country_str_matches; 'United States-Remote'
         matches — phrase tokens hyphen-split inside the segment)
      2. office-location segments — ONLY when the board's offices
         DISCRIMINATE (per-job office-id SETS vary; a board-wide
         single signature = company-HQ default office, DISQUALIFIED
         from every rung — baidu's id-1570-on-every-job-including-
         the-Toronto-rows). Null-E2 fallback: office channel
         disqualified AND location.name empty → offices still consulted
      3. US state-token fallback (United States only): any whitespace
         token of a location.name segment (+ office segments when
         discriminating) that is a US state abbreviation/name
         ('CA 95337' → 'CA'; 'Sunnyvale,CA'; 'Los Angels, CA')
      4. no hit → not in country (client_filtered count, loud)
    timeType: greenhouse serves no top-level field — honest blank —
    EXCEPT metadata[{name: 'Employment Type'}] when the board carries
    it (shein: Full-time/Part-time → _TT-normalized 'Full time'), per
    row, pass-through when the value is unmapped.
    """

    KIND = "greenhouse"

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg
        self.company = org  # display name override happens at CLI level

    @property
    def _url(self) -> str:
        return (f"https://boards-api.greenhouse.io/v1/boards/"
                f"{self.org}/jobs?content=true")

    def _jobs(self) -> list[dict]:
        return _fetch_cached(self._url, f"ats:greenhouse:{self.org}",
                             self.cfg)

    # ── S15 dialect ladder helpers ────────────────────────────────

    @staticmethod
    def _segments(text: Optional[str]) -> list[str]:
        """Location dialect string → non-empty segments. Splits on
        ';', '|' and ',' — covers anthropic's ';'-lists, the '|'
        groupings, neteasegames's 'Canada-Remote; …; United
        States-Remote', and comma'd office addresses."""
        if not isinstance(text, str) or not text.strip():
            return []
        return [s.strip() for s in re.split(r"[;|,]", text) if s.strip()]

    @staticmethod
    def _office_countries(job: dict) -> list[str]:
        """Pre-S15 helper, KEPT for the unthreaded detail path: office
        location last-segments (the 2026-09-19 classifier)."""
        out: list[str] = []
        for office in job.get("offices") or []:
            loc = (office or {}).get("location") or ""
            if not isinstance(loc, str) or not loc.strip():
                continue
            seg = loc.split(",")[-1].strip()
            if seg:
                out.append(seg)
        return _dedup_keep_order(out)

    @staticmethod
    def _offices_discriminate(jobs: list[dict]) -> bool:
        """Board-level: do offices vary per job? Each job's office-id
        SET is its signature; the channel discriminates iff more than
        one distinct NON-EMPTY signature exists. baidu: every
        office-bearing job is {1570} → one signature → default office
        (recruiter sloppiness — it stamps the Sunnyvale HQ on the
        Toronto rows too) → disqualified. anthropic (21 ids, varying
        sets) / byd (5) / shein (3) / neteasegames (15): vary."""
        signatures = set()
        for job in jobs:
            ids = frozenset(
                str((o or {}).get("id")) for o in (job.get("offices")
                                                   or [])
                if (o or {}).get("id") is not None)
            if ids:
                signatures.add(ids)
        return len(signatures) > 1

    def _job_in_country(self, job: dict, country: Optional[str],
                        offices_discriminate: bool) -> bool:
        """The ladder (§4 of the S15 design). country=None → True
        (no filter requested — caller never drops)."""
        if not country:
            return True
        loc_name = (job.get("location") or {}).get("name") or ""
        e2 = self._segments(loc_name)
        # rung 1 — explicit target-country phrase in an E2 segment
        for seg in e2:
            if workday.country_str_matches(seg, country):
                return True
        # rung 2 — office evidence, only when the channel discriminates
        e1: list[str] = []
        for office in job.get("offices") or []:
            e1.extend(self._segments((office or {}).get("location")))
        if offices_discriminate:
            for seg in e1:
                if workday.country_str_matches(seg, country):
                    return True
        # null-E2 fallback: disqualified offices AND empty free-text —
        # consulting the (uniform) office channel beats dropping every
        # row of a board that serves zero location free-text.
        if not offices_discriminate and not e2 and e1:
            for seg in e1:
                if workday.country_str_matches(seg, country):
                    return True
        # rung 3 — US state-token fallback (United States only):
        # E2 always; E1 ONLY when the channel discriminates (a
        # disqualified default office must contribute no state token —
        # baidu's Sunnyvale office would otherwise rescue the Toronto
        # rows via its 'CA' token). Tokens are whitespace-split
        # INSIDE segments ('CA 95337' → 'CA').
        if (country or "").strip().lower() in workday._US_COUNTRY_NAMES:
            segs = (e2 + e1) if offices_discriminate else e2
            for seg in segs:
                for tok in seg.split():
                    # S20 (genscript "Remote in Europe" lesson): a 2-letter
                    # state code must match CASE-SENSITIVELY — the lowercase
                    # English words 'in' (Indiana) / 'or' (Oregon) /
                    # 'me' (Maine) are not state tokens. Full state names
                    # ('california') stay case-insensitive.
                    t = tok.strip(",()")
                    if len(t) > 2:
                        if t.lower() in workday._US_STATE_TOKENS:
                            return True
                    elif t.isupper() and t.lower() in \
                            workday._US_STATE_TOKENS:
                        return True
        return False

    @staticmethod
    def _time_type_from_metadata(job: dict) -> str:
        """metadata[{name: 'Employment Type', value}] → _TT-normalized
        ('Full-time' → 'Full time'). '' when absent; unmapped values
        pass through as-served (the ashby precedent — honest)."""
        for m in (job.get("metadata") or []):
            if isinstance(m, dict) and m.get("name") == "Employment Type":
                v = str(m.get("value") or "").strip()
                if not v:
                    return ""
                return _TT.get(v.lower(), v)
        return ""

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        jobs = self._jobs()
        serves_tt = any(self._time_type_from_metadata(j) for j in jobs)
        if time_type and not serves_tt:
            print(f"[{progress_label}] NOTE: greenhouse serves no "
                  f"employment-type field — time filter {time_type!r} "
                  f"NOT applied (honest: no guessing)",
                  file=sys.stderr, flush=True)
        offices_discriminate = self._offices_discriminate(jobs)
        rows: dict[str, dict] = {}
        dropped_country = dropped_tt = kept_remote = 0
        for job in jobs:
            rid = str(job.get("requisition_id") or job.get("id") or "")
            if not rid:
                continue
            if rid in rows:
                continue                      # requisition_id duplicates
            tt = self._time_type_from_metadata(job)
            if time_type and serves_tt and tt \
                    and tt.lower() != time_type.lower():
                dropped_tt += 1
                continue
            loc_name = str((job.get("location") or {}).get("name")
                           or "")
            if geo_scope == "non_cn":
                # D-S27-2: keep iff not-mainland-China-sited OR remote.
                # E2 free-text is the primary signal; offices are the
                # fallback ONLY when E2 is empty (review P1-4: a US-
                # primary posting whose company also has a Beijing
                # office must NOT drop — offices are company-global, not
                # per-row evidence; mirrors the ladder's null-E2 rule).
                def _office_texts(o) -> list[str]:
                    out = [str((o or {}).get("name") or "")]
                    loc = (o or {}).get("location")
                    if isinstance(loc, dict):
                        out.append(str(loc.get("name") or ""))
                    elif loc:
                        out.append(str(loc))
                    return out
                cn_sited = _text_is_cn_sited(loc_name)
                if not loc_name.strip():
                    cn_sited = cn_sited or any(
                        _text_is_cn_sited(t)
                        for o in (job.get("offices") or [])
                        for t in _office_texts(o))
                if cn_sited and "remote" not in loc_name.lower():
                    dropped_country += 1
                    continue
            elif country and not self._job_in_country(
                    job, country, offices_discriminate):
                # S25 remote-OK policy: greenhouse has no structured
                # remote field — the location text saying 'Remote' is
                # the row's own evidence (D-S25-2; the S16 lesson kept:
                # never guess beyond what the row itself says)
                if include_remote and "remote" in loc_name.lower():
                    kept_remote += 1
                else:
                    dropped_country += 1
                    continue
            label, iso = _posted_label(job.get("first_published"))
            row = {
                "reqId": rid,
                "title": job.get("title") or "",
                "company": self.company,
                "url": job.get("absolute_url") or "",
                "externalPath": f"/jobs/{job.get('id')}",
                "locationsText": (job.get("location") or {}).get("name")
                                 or "",
                "postedOn": label,
                "timeType": tt,
                "bulletFields": [rid],
                "ats": "greenhouse",
                "firstPublishedIso": iso,
                "departments": _dedup_keep_order(
                    [str(d.get("name") or "") for d in
                     job.get("departments") or []]),
                "countries": [country] if (country and not geo_scope)
                             else [],
                "applicationDeadline": job.get("application_deadline")
                                        or "",
            }
            rows[rid] = row
        meta = {
            "complete": True, "total": len(jobs), "pages": 1,
            "country_client": False,   # classified at list time
            "client_filtered": dropped_country + dropped_tt,
            "client_filtered_country": dropped_country,
            "client_filtered_time": dropped_tt,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "",
            "offices_discriminate": offices_discriminate,
            "ats": "greenhouse",
        }
        drop_note = ""
        if country or time_type:
            parts = []
            if country:
                parts.append(f"{dropped_country} non-{country}")
            if time_type:
                parts.append(f"{dropped_tt} non-{time_type}")
            drop_note = f" ({' + '.join(parts)} dropped client-side"
            if kept_remote:
                drop_note += f", {kept_remote} remote-OK kept"
            drop_note += ")"
        print(f"[{progress_label}] greenhouse:{self.org}: {len(rows)} rows"
              + drop_note, file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        key = str(external_path or "").rsplit("/", 1)[-1].strip()
        for job in self._jobs():
            jid = str(job.get("id"))
            if jid == key or str(job.get("requisition_id")) == key:
                offices = job.get("offices") or []
                # S15 seam threading: when the caller threads the
                # country (dump details phase / watch enrich), the
                # SAME ladder verdict that admitted the list row
                # produces the detail's country descriptor — list and
                # detail agree by construction. Unthreaded (None):
                # the pre-S15 office-derived descriptor (back-compat
                # with the existing pin).
                if country:
                    verdict = self._job_in_country(
                        job, country, self._offices_discriminate(
                            self._jobs()))
                    countries = [country] if verdict else []
                else:
                    countries = self._office_countries(job)
                label, iso = _posted_label(job.get("first_published"))
                return {
                    "jobPostingInfo": {
                        "title": job.get("title") or "",
                        "location": (job.get("location") or {}).get("name")
                                    or "",
                        "additionalLocations": _dedup_keep_order(
                            [(o or {}).get("name") or ""
                             for o in offices[1:]]),
                        "jobDescription": job.get("content") or "",
                        "timeType": self._time_type_from_metadata(job),
                        "startDate": "",
                        "externalUrl": job.get("absolute_url") or "",
                        "jobReqId": str(job.get("requisition_id")
                                        or job.get("id") or ""),
                        "postedOn": label,
                        "country": ({"descriptor": countries[0]}
                                    if countries else None),
                    },
                    "hiringOrganization": {
                        "name": job.get("company_name") or self.company},
                    "similarJobs": [],
                    "firstPublishedIso": iso,
                    "applicationDeadline": job.get("application_deadline")
                                            or "",
                }
        return None


# ── ashby ────────────────────────────────────────────────────────────────

class AshbyAdapter:
    """api.ashbyhq.com/posting-api/job-board/{org} — the whole board
    (descriptions, compensation, employment type) in one public call.

    Field map (live-pinned 2026-09-19 on openai, 817 jobs):
      reqId            id (a GUID; ashby posts carry no requisition id)
      url              jobUrl (jobs.ashbyhq.com/{org}/{id})
      locationsText    location (city-only strings like 'San Francisco')
      country          address.postalAddress.addressCountry — STRUCTURED
                       and authoritative (the netflix lesson by design)
      timeType         employmentType ('FullTime' — normalized to the
                       workday dialect 'Full time')
      departments      department → jobFamilyGroup tags
      postedOn         label from publishedAt (EXACT, never censored)
      compensation     available on the payload (compensationTierSummary)
    """

    KIND = "ashby"

    # S15: _TT hoisted module-level (shared with the greenhouse
    # metadata extractor) — this class attribute removed to prevent
    # drift between the two normalizers.

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    @property
    def _url(self) -> str:
        return (f"https://api.ashbyhq.com/posting-api/job-board/"
                f"{self.org}")

    def _jobs(self) -> list[dict]:
        return _fetch_cached(self._url, f"ats:ashby:{self.org}", self.cfg)

    def _country(self, job: dict) -> str:
        pa = (job.get("address") or {}).get("postalAddress") or {}
        c = pa.get("addressCountry")
        return str(c).strip() if isinstance(c, str) else ""

    def _time_type(self, job: dict) -> str:
        tt = str(job.get("employmentType") or "").strip().lower()
        return _TT.get(tt, job.get("employmentType") or "")

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        jobs = self._jobs()
        rows: dict[str, dict] = {}
        dropped_country = dropped_tt = kept_remote = 0
        for job in jobs:
            rid = str(job.get("id") or "")
            if not rid or rid in rows:
                continue
            if not job.get("isListed", True):
                continue                    # ashby serves unlisted too
            tt = self._time_type(job)
            if time_type and tt and tt.lower() != time_type.lower():
                dropped_tt += 1
                continue
            c = self._country(job)
            if geo_scope == "non_cn":
                # D-S27-2: keep iff not-mainland-China-sited OR remote
                # (workplaceType is ashby's own remote evidence).
                if c:
                    cn_sited = (workday.country_str_matches(c, "china")
                                or c.strip().upper() in ("CN", "CHN"))
                else:
                    cn_sited = _text_is_cn_sited(
                        str(job.get("location") or ""))
                is_remote = str(
                    job.get("workplaceType") or "").lower() == "remote" \
                    or "remote" in str(job.get("location") or "").lower()
                if cn_sited and not is_remote:
                    dropped_country += 1
                    continue
            elif country:
                if not workday.country_str_matches(c, country):
                    # S25 remote-OK policy: ashby's workplaceType is the
                    # row's own remote evidence (D-S25-2)
                    if include_remote and str(
                            job.get("workplaceType") or "").lower() \
                            == "remote":
                        kept_remote += 1
                    else:
                        # location fallback only when absent
                        loc = str(job.get("location") or "")
                        last = loc.split(",")[-1].strip() if loc else ""
                        if not workday.country_str_matches(last, country):
                            dropped_country += 1
                            continue
            label, iso = _posted_label(job.get("publishedAt"))
            row = {
                "reqId": rid,
                "title": job.get("title") or "",
                "company": self.org,
                "url": job.get("jobUrl") or "",
                "externalPath": f"/{rid}",
                "locationsText": job.get("location") or "",
                "postedOn": label,
                "timeType": tt,
                "bulletFields": [rid],
                "ats": "ashby",
                "firstPublishedIso": iso,
                "departments": [job.get("department") or ""],
                "countries": [c] if c else [],
                "remoteType": ("Remote" if job.get("workplaceType")
                               in ("remote", "Remote") else ""),
            }
            rows[rid] = row
        meta = {
            "complete": True, "total": len(jobs), "pages": 1,
            "country_client": False,
            "client_filtered": dropped_country + dropped_tt,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "",
            "ats": "ashby",
        }
        print(f"[{progress_label}] ashby:{self.org}: {len(rows)} rows"
              + (f" ({dropped_country} non-{country} + {dropped_tt} "
                 f"non-{time_type} dropped client-side"
                 + (f", {kept_remote} remote-OK kept" if kept_remote
                    else "") + ")" if country or time_type else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        key = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        for job in self._jobs():
            if str(job.get("id")) == key:
                c = self._country(job)
                label, iso = _posted_label(job.get("publishedAt"))
                return {
                    "jobPostingInfo": {
                        "title": job.get("title") or "",
                        "location": job.get("location") or "",
                        "additionalLocations": _dedup_keep_order(
                            [str(x) for x in
                             (job.get("secondaryLocations") or [])]),
                        "jobDescription": job.get("descriptionHtml") or "",
                        "timeType": self._time_type(job),
                        "startDate": "",
                        "externalUrl": job.get("jobUrl") or "",
                        "jobReqId": str(job.get("id") or ""),
                        "postedOn": label,
                        "country": {"descriptor": c} if c else None,
                    },
                    "hiringOrganization": {"name": self.org},
                    "similarJobs": [],
                    "firstPublishedIso": iso,
                    "compensation": job.get("compensation") or None,
                }
        return None


_ADAPTERS_PLACEHOLDER = None  # real registry at module bottom (S14)


# ── S14: impersonated transport (Akamai/WAF boards) ─────────────────────
#
# ByteDance (Akamai 508/Access-Denied on plain requests — measured), and
# the Alibaba/Trip.com boards all need a chrome-impersonated POST. The
# helpers are module-level so tests monkeypatch them exactly like
# fetch_json. curl_cffi is a package dependency (pyproject, S14).

_IMP_SESSION = None


def _imp_session():
    """Lazily-built shared chrome-impersonated session (cookie jar kept —
    the alibaba XSRF-TOKEN flow relies on it)."""
    global _IMP_SESSION
    if _IMP_SESSION is None:
        from curl_cffi import requests as _cffi_requests  # lazy: py-level dep
        _IMP_SESSION = _cffi_requests.Session(impersonate="chrome")
    return _IMP_SESSION


def _imp_post_json(url: str, body: dict, headers: Optional[dict] = None,
                   timeout: float = 30.0) -> dict:
    """POST → parsed JSON. Non-200 raises RuntimeError (the B1 fail-safe
    contract: never partial-complete). Non-JSON bodies raise too."""
    r = _imp_session().post(url, json=body, headers=headers or {},
                            timeout=timeout)
    if r.status_code != 200:
        raise RuntimeError(f"{url}: HTTP {r.status_code} "
                           f"(impersonated POST)")
    try:
        return r.json()
    except Exception as e:  # XML/challenge page instead of JSON
        raise RuntimeError(f"{url}: non-JSON response ({e})") from e


def _imp_get(url: str, headers: Optional[dict] = None,
             timeout: float = 25.0):
    """GET via the impersonated session (cookie collection)."""
    return _imp_session().get(url, headers=headers or {}, timeout=timeout)


def _imp_post_json_retry(url: str, body: dict,
                         headers: Optional[dict] = None,
                         timeout: float = 30.0, attempts: int = 2,
                         backoff_s: float = 2.0) -> dict:
    """POST → parsed JSON with one retry. S14 run-#42 lesson: a single
    Akamai/CDN hiccup (curl-28 timeout, 0 bytes received — observed on
    GHA after 4 consecutive watch legs) must not fail a whole watch run.
    The page request is a pure idempotent query, so retrying it is
    safe; the session is RESET between attempts (a fresh TLS
    fingerprint — the dead connection does not poison the retry). A
    persistent outage still raises loudly after the last attempt (the
    watch's fail-safe contract stays intact)."""
    last: Exception = RuntimeError(f"{url}: no attempts made")
    for attempt in range(attempts):
        try:
            return _imp_post_json(url, body, headers=headers,
                                  timeout=timeout)
        except Exception as e:
            last = e
            if attempt + 1 < attempts:
                _imp_reset_session()
                time.sleep(backoff_s * (attempt + 1))
    raise last


def _imp_reset_session():
    """Test hook: drop the shared session (cross-test isolation)."""
    global _IMP_SESSION
    _IMP_SESSION = None


# ── bytedance (own platform: Feishu atsx-throne supplier API) ────────────

class ByteDanceAdapter:
    """jobs.bytedance.com/api/v1/public/supplier/search/job/posts — the
    INTERNATIONAL portal (header website-path: 'en'; the joinbytedance.com
    SPA fronts this API cross-origin; the zh portal serves China-only).

    Live-pinned 2026-09-19: full en board 1,413 rows / 594 US (443 Regular,
    147 Intern, 4 Third-party Associate). Pagination: limit=200, offset,
    NO total field → loop until a short page. Rows carry the COMPLETE
    posting (description + requirement + 2-level job_category + a 3-level
    city_info hierarchy) — details serve from the cached pages, zero extra
    network. NO dates anywhere (postedOn blank — honest; corroborated rows
    gain daysOnMarket from LI card dates, verified).

    Country classification (S13 rule, by design): each row's
    city_info.parent.parent.en_name is the AUTHORITATIVE country from the
    site's own structured field — classify AT LIST TIME. Unified unknown
    rule: blank/missing city_info → dropped + loudly counted
    (unresolved_dropped) — never claim US without evidence.

    reqId: the site's own `code` (e.g. 'A91359') — RAW, not namespaced
    (the corroborate join requires exact card↔row equality; namespacing
    kills every tier — review SEV-1).
    """

    KIND = "bytedance"
    _API = "https://jobs.bytedance.com/api/v1/public/supplier/search/job/posts"
    _HDRS = {"Content-Type": "application/json",
             "Referer": "https://joinbytedance.com/",
             "Origin": "https://joinbytedance.com",
             "website-path": "en"}
    _PAGE = 200
    _TT = {"regular": "Full time", "intern": "Internship",
           "third-party associate": "Contract",
           "full-time": "Full time", "part-time": "Part time"}

    def __init__(self, org: str, cfg: Config):
        self.org = org  # unused (custom: grammar) — kept for dispatch shape
        self.cfg = cfg
        self.company = "bytedance"

    def _fetch_pages(self) -> list[dict]:
        """Full en-portal board (all pages), cached per process."""
        spec = f"custom:{self.KIND}"
        now = time.monotonic()
        hit = _CACHE.get(spec)
        if hit and now - hit[0] < _CACHE_TTL:
            return hit[1]
        posts: list[dict] = []
        offset = 0
        first_empty = True
        while True:
            body = {"recruitment_id_list": [], "job_category_id_list": [],
                    "subject_id_list": [], "location_code_list": [],
                    "keyword": "", "limit": self._PAGE, "offset": offset}
            d = _imp_post_json_retry(self._API, body,
                                     headers=self._HDRS)
            data = d.get("data") or {}
            page = data.get("job_post_list") or []
            if not isinstance(page, list):
                raise RuntimeError(f"{self._API}: job_post_list not a list")
            if not page and offset == 0:
                if first_empty:
                    # SEV-5: one retry — an Akamai soft-block can serve an
                    # empty 200; a real empty board stays empty after retry.
                    first_empty = False
                    time.sleep(1.0)
                    continue
                print(f"[bytedance] WARNING: page 1 empty after retry — "
                      f"board reported empty (watch zero-row guard is the "
                      f"second defense)", file=sys.stderr, flush=True)
            posts.extend(page)
            if len(page) < self._PAGE:
                break
            offset += self._PAGE
            if offset > 20000:  # circuit breaker
                raise RuntimeError(f"{self._API}: pagination runaway")
        _CACHE[spec] = (time.monotonic(), posts)
        return posts

    def _row_country(self, post: dict) -> str:
        """Authoritative country from the row's own 3-level hierarchy."""
        ci = post.get("city_info") or {}
        parent = (ci or {}).get("parent") or {}
        country = ((parent or {}).get("parent") or {}).get("en_name") or ""
        if not country:
            country = ""
        return str(country).strip()

    def _time_type(self, post: dict) -> str:
        rt = ((post.get("recruit_type") or {}).get("en_name")) or ""
        tt = self._TT.get(str(rt).strip().lower(), str(rt).strip())
        return "" if tt.lower() in ("", "none") else tt

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        posts = self._fetch_pages()
        rows: dict[str, dict] = {}
        dropped_country = dropped_tt = unresolved = dupes = 0
        for post in posts:
            rid = str(post.get("code") or post.get("id") or "")
            if not rid or rid in rows:
                if rid:
                    dupes += 1
                continue
            c = self._row_country(post)
            if country:
                if not c:
                    unresolved += 1          # unified rule: drop + count
                    continue
                if not workday.country_str_matches(c, country):
                    dropped_country += 1
                    continue
            tt = self._time_type(post)
            if time_type and tt and tt.lower() != time_type.lower():
                dropped_tt += 1
                continue
            cat = post.get("job_category") or {}
            parent = (cat.get("parent") or {}).get("en_name") or ""
            label, _iso = _posted_label("")     # no dates on this API
            row = {
                "reqId": rid,
                "title": post.get("title") or "",
                "company": self.company,
                "url": f"https://joinbytedance.com/search/{post.get('id')}",
                "externalPath": f"/bytedance/{rid}",
                "locationsText": (post.get("city_info") or {}).get("en_name")
                                 or "",
                "postedOn": label,               # "" (honest)
                "timeType": tt,
                "bulletFields": [rid],
                "ats": "bytedance",
                "departments": _dedup_keep_order([parent,
                                                  cat.get("en_name") or ""]),
                "countries": [c] if c else [],
            }
            rows[rid] = row
        meta = {
            "complete": True, "total": len(posts),
            "pages": (len(posts) + self._PAGE - 1) // self._PAGE,
            "country_client": False,   # classified at list time
            "client_filtered": dropped_country + dropped_tt,
            "unresolved_dropped": unresolved,
            "duplicate_codes": dupes,
            "ats": "bytedance",
        }
        print(f"[{progress_label}] bytedance: {len(rows)} rows of "
              f"{len(posts)} en-portal posts"
              + (f" ({dropped_country} non-{country}, {dropped_tt} "
                 f"non-{time_type}, {unresolved} unresolved-location, "
                 f"{dupes} dupes dropped)" if country or time_type else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        key = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        for post in self._fetch_pages():
            if key in (str(post.get("code") or ""),
                       str(post.get("id") or "")):
                c = self._row_country(post)
                cat = post.get("job_category") or {}
                desc = post.get("description") or ""
                req = post.get("requirement") or ""
                return {
                    "jobPostingInfo": {
                        "title": post.get("title") or "",
                        "location": (post.get("city_info") or {})
                                    .get("en_name") or "",
                        "additionalLocations": [],
                        "jobDescription": (desc + "\n\n" + req).strip(),
                        "timeType": self._time_type(post),
                        "startDate": "",
                        "externalUrl": f"https://joinbytedance.com/search/{post.get('id')}",
                        "jobReqId": str(post.get("code")
                                        or post.get("id") or ""),
                        "postedOn": "",
                        "country": {"descriptor": c} if c else None,
                    },
                    "hiringOrganization": {"name": "ByteDance"},
                    "similarJobs": [],
                }
        return None


# ── alibaba (own platform: multi-host Lumos sweep) ───────────────────────

class AlibabaAdapter:
    """Alibaba's 'Lumos' careers platform — SAME channel API on per-BU
    hosts: POST {host}/position/search?_csrf={XSRF-TOKEN cookie} with
    channel 'group_overseas_official_site', language 'en' (cookie flow:
    GET /en/off-campus/position-list first). Multi-host sweep, one label:
    the US postings live on different BUs' boards.

    Host registry (live-pinned 2026-09-19; cloud host CORRECTED 2026-09-24:
    careers-alibabacloud.com went globally NXDOMAIN — Google+Cloudflare DNS
    both Status 3, not egress-local; the live host is careers.alibabacloud.com,
    SAME Lumos API + cookie flow, S16-census-measured 246 rows / 25 US.
    fail-soft retained: 3 attempts, then LOUD skip + complete=False —
    never mass-false-gone):
      aidc      aidc-jobs.alibaba.com            153 rows,   6 US
      cloud     careers.alibabacloud.com         246 rows,  25 US (S16 fix)
      holding   talent-holding.alibaba.com       AGH board,  0 US today
      tongyi    careers-tongyi.alibaba.com       Token Foundry, EMPTY

    Rows carry the complete posting (description, requirement, degree,
    experience, publishTime epoch-ms, workLocations city-level English).
    NO region filter vocabulary exists on the API → client-side country
    classification via a CURATED city→country map (the observed board
    vocabulary, ~45 cities; pinned by tests). Unified unknown rule:
    unknown city → dropped + loudly counted.

    reqId: the RAW site code (e.g. 'GP7000022511') — host provenance lives
    in externalPath '/{hostkey}/{code}'; cross-host duplicate codes dedup
    keep-first + loud count (one requisition must not ship two rows).
    """

    KIND = "alibaba"
    _CHANNEL = "group_overseas_official_site"
    _HOSTS = [
        ("aidc", "aidc-jobs.alibaba.com"),
        ("cloud", "careers.alibabacloud.com"),
        ("holding", "talent-holding.alibaba.com"),
        ("tongyi", "careers-tongyi.alibaba.com"),
    ]
    # S16: the NEW cloud host (careers.alibabacloud.com, after the old
    # hyphenated host went NXDOMAIN) REJECTS chrome-impersonated POSTs
    # (HTTP 405 whitelabel — live-measured 2026-09-24) but serves PLAIN
    # requests (200). Inverse of the other Lumos hosts (Akamai-gated,
    # impersonation required). Transport is per-hostkey.
    _PLAIN_HOSTS = {"cloud"}
    _PAGE = 50          # pageSize cap (measured)
    _ATTEMPTS = 3       # per-host fail-soft (DNS-volatile cloud host)
    # curated city→country map — the observed overseas-board vocabulary
    # (live-measured 2026-09-19 across all four hosts); unknown cities
    # fall to the loud unresolved_dropped path, never guessed.
    _CITY_COUNTRY = {
        # US
        "sunnyvale": "United States", "bellevue": "United States",
        "seattle": "United States", "pasadena": "United States",
        "washington d.c.": "United States", "atlanta": "United States",
        "san mateo": "United States", "santa clara": "United States",
        "san francisco": "United States", "los angeles": "United States",
        "new york": "United States", "san jose": "United States",
        "austin": "United States", "fremont": "United States",
        "palo alto": "United States", "boston": "United States",
        # non-US (observed vocabulary)
        "hangzhou": "China", "beijing": "China", "shanghai": "China",
        "shenzhen": "China", "guangzhou": "China", "chengdu": "China",
        "hong kong, china": "Hong Kong SAR", "macau, china": "Macau SAR",
        "kuala lumpur": "Malaysia", "johor bahru": "Malaysia",
        "singapore": "Singapore", "tokyo": "Japan", "seoul": "South Korea",
        "sydney": "Australia", "melbourne": "Australia",
        "london": "United Kingdom", "edinburgh": "United Kingdom",
        "dublin": "Ireland", "amsterdam": "Netherlands",
        "paris": "France", "munich": "Germany", "frankfurt": "Germany",
        "berlin": "Germany", "zurich": "Switzerland", "milano": "Italy",
        "madrid": "Spain", "warszawa": "Poland", "stockholm": "Sweden",
        "helsinki": "Finland", "dubai": "United Arab Emirates",
        "riyadh": "Saudi Arabia", "riyad": "Saudi Arabia",
        "johannesburg": "South Africa", "bangkok": "Thailand",
        "ho chi minh city": "Vietnam", "hanoi": "Vietnam",
        "jakarta": "Indonesia", "jakarta raya": "Indonesia",
        "daerah khusus ibukota jakarta": "Indonesia",
        "jawa barat": "Indonesia", "manila": "Philippines",
        "karachi": "Pakistan", "lahore": "Pakistan", "islamabad": "Pakistan",
        "multan": "Pakistan", "sargodha": "Pakistan", "dhaka": "Bangladesh",
        "delhi": "India", "mumbai": "India", "kathmandu": "Nepal",
        "colombo": "Sri Lanka", "bagmati": "Nepal",
        "mexico city": "Mexico", "queretaro": "Mexico",
        "sao paulo": "Brazil", "istanbul": "Turkey",
    }

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg
        self.company = "alibaba"

    # ── host sweep ───────────────────────────────────────────────────────

    def _host_rows(self, hostkey: str, host: str) -> tuple[list[dict], bool]:
        """All rows from one host. Returns (rows, ok); ok=False means the
        host was unreachable after retries (fail-soft, complete=False)."""
        base = f"https://{host}"
        last_err: Optional[Exception] = None
        for attempt in range(self._ATTEMPTS):
            try:
                if hostkey in self._PLAIN_HOSTS:
                    rows = self._host_rows_plain(base)
                else:
                    rows = self._host_rows_imp(base)
                return rows, True
            except Exception as e:            # DNS/WAF/shape — fail-soft
                last_err = e
                time.sleep(1.5 * (attempt + 1))
        print(f"[alibaba] WARNING: host {hostkey} ({host}) unreachable "
              f"after {self._ATTEMPTS} attempts ({last_err}) — SKIPPED, "
              f"sweep marked incomplete (complete=False so the watch "
              f"never computes false gones)", file=sys.stderr, flush=True)
        return [], False

    def _host_rows_plain(self, base: str) -> list[dict]:
        """The NEW cloud host's transport (S16): plain requests session;
        chrome-impersonation is 405-rejected here (live-measured)."""
        import requests as _plain
        s = _plain.Session()
        s.headers.update({"User-Agent":
                         "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                         "AppleWebKit/537.36"})
        r0 = s.get(base + "/en/off-campus/position-list?lang=en",
                   timeout=20)
        r0.raise_for_status()
        xsrf = next((c.value for c in s.cookies
                     if getattr(c, "name", "") == "XSRF-TOKEN"), None)
        if not xsrf:
            raise RuntimeError("no XSRF-TOKEN cookie served")
        out: list[dict] = []
        page = 1
        while True:
            body = {"channel": self._CHANNEL, "language": "en",
                    "pageIndex": page, "pageSize": self._PAGE}
            d = s.post(f"{base}/position/search?_csrf={xsrf}",
                       json=body, timeout=20).json()
            content = d.get("content") or {}
            datas = content.get("datas") or []
            if not isinstance(datas, list):
                raise RuntimeError("datas not a list")
            out.extend(datas)
            total = content.get("totalCount")
            if (len(datas) < self._PAGE
                    or (isinstance(total, int) and total
                        and len(out) >= total)):
                break
            page += 1
            if page > 60:  # circuit breaker
                raise RuntimeError("pagination runaway")
        return out

    def _host_rows_imp(self, base: str) -> list[dict]:
        """The Akamai-gated hosts' transport (S14): chrome-impersonated."""
        r0 = _imp_get(base + "/en/off-campus/position-list?lang=en")
        if r0.status_code != 200:
            raise RuntimeError(f"page HTTP {r0.status_code}")
        xsrf = None
        for c in _imp_session().cookies.jar:
            if getattr(c, "name", "") == "XSRF-TOKEN":
                xsrf = getattr(c, "value", None)
        if not xsrf:
            raise RuntimeError("no XSRF-TOKEN cookie served")
        out: list[dict] = []
        page = 1
        while True:
            body = {"channel": self._CHANNEL, "language": "en",
                    "batchId": "", "categories": "",
                    "deptCodes": [], "key": "",
                    "pageIndex": page, "pageSize": self._PAGE,
                    "regions": "", "subCategories": ""}
            d = _imp_post_json(
                f"{base}/position/search?_csrf={xsrf}", body,
                headers={"Content-Type": "application/json",
                         "Referer": base
                         + "/en/off-campus/position-list?lang=en"})
            content = d.get("content") or {}
            datas = content.get("datas") or []
            if not isinstance(datas, list):
                raise RuntimeError(f"datas not a list")
            out.extend(datas)
            total = content.get("totalCount")
            if (len(datas) < self._PAGE
                    or (isinstance(total, int) and total and
                        len(out) >= total)):
                break
            page += 1
            if page > 60:  # circuit breaker
                raise RuntimeError("pagination runaway")
        return out

    def _sweep(self) -> list[dict]:
        """All hosts' rows (cached); skipped hostkeys go to the
        _ALIBABA_SKIPPED side channel (set at cache-fill time)."""
        spec = f"custom:{self.KIND}"
        now = time.monotonic()
        hit = _CACHE.get(spec)
        if hit and now - hit[0] < _CACHE_TTL:
            return hit[1]
        allrows: list[dict] = []
        skipped: list[str] = []
        for hostkey, host in self._HOSTS:
            rows, ok = self._host_rows(hostkey, host)
            for r in rows:
                r["_hostkey"] = hostkey      # provenance (externalPath)
            allrows.extend(rows)
            if not ok:
                skipped.append(hostkey)
        _CACHE[spec] = (time.monotonic(), allrows)
        _ALIBABA_SKIPPED["v"] = skipped
        return allrows

    def _row_country(self, row: dict) -> str:
        """Client-side classification from workLocations (any-US
        semantics: a row with a US location among several is US)."""
        locs = row.get("workLocations") or []
        if not locs:
            return ""
        countries = []
        for loc in locs:
            c = self._CITY_COUNTRY.get(str(loc or "").strip().lower(), "")
            if c:
                countries.append(c)
        if not countries:
            return ""                        # unknown city vocabulary
        us = [c for c in countries
              if workday.country_str_matches(c, "United States")]
        return "United States" if us else countries[0]

    def _posted(self, row: dict) -> tuple[str, str]:
        pt = row.get("publishTime")
        if isinstance(pt, (int, float)) and pt > 0:
            dt = datetime.fromtimestamp(pt / 1000.0, tz=timezone.utc)
            return _posted_label(dt.date().isoformat())
        return "", ""

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        if time_type:
            print(f"[{progress_label}] NOTE: the alibaba overseas channel "
                  f"serves no employment-type field — time filter "
                  f"{time_type!r} NOT applied (honest: no guessing)",
                  file=sys.stderr, flush=True)
        allrows = self._sweep()
        skipped = list(_ALIBABA_SKIPPED["v"])
        rows: dict[str, dict] = {}
        dropped_country = unresolved = dupes = 0
        for row in allrows:
            rid = str(row.get("code") or row.get("id") or "")
            if not rid or rid in rows:
                if rid:
                    dupes += 1
                continue
            c = self._row_country(row)
            if country:
                if not c:
                    unresolved += 1
                    continue
                if not workday.country_str_matches(c, country):
                    dropped_country += 1
                    continue
            label, iso = self._posted(row)
            hostkey = row.get("_hostkey") or "alibaba"
            posurl = str(row.get("positionUrl") or "")
            host = dict(self._HOSTS).get(hostkey, "")
            row_out = {
                "reqId": rid,                  # RAW site code (SEV-1)
                "title": row.get("name") or "",
                "company": self.company,
                "url": (f"https://{host}{posurl}" if host and posurl
                        else f"https://{host}/en/off-campus/position-list"),
                "externalPath": f"/{hostkey}/{rid}",
                "locationsText": ", ".join(
                    str(x) for x in row.get("workLocations") or []),
                "postedOn": label,
                "timeType": "",
                "bulletFields": [rid],
                "ats": "alibaba",
                "firstPublishedIso": iso,
                "departments": _dedup_keep_order(
                    [str(x) for x in row.get("categories") or []]),
                "countries": [c] if c else [],
            }
            rows[rid] = row_out
        meta = {
            "complete": not skipped,          # SEV-2: partial ≠ complete
            "total": len(allrows),
            "pages": len(self._HOSTS),
            # False = rows in list.jsonl are ALREADY country-classified
            # (the greenhouse/ashby meaning; the curated map runs at list
            # time — NOT the netflix full-global-board + countryfilter
            # flow, which country_client=True would trigger).
            "country_client": False,
            "client_filtered": dropped_country,
            "unresolved_dropped": unresolved,
            "duplicate_codes": dupes,
            "hosts_skipped": skipped,
            "ats": "alibaba",
        }
        print(f"[{progress_label}] alibaba: {len(rows)} rows of "
              f"{len(allrows)} across {len(self._HOSTS)} hosts"
              + (f" ({dropped_country} non-{country} dropped, "
                 f"{unresolved} unresolved-location, {dupes} dupes)"
                 if country else "")
              + (f" — HOSTS SKIPPED: {skipped} (incomplete sweep)"
                 if skipped else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        key = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        for row in self._sweep():
            if key in (str(row.get("code") or ""), str(row.get("id") or "")):
                c = self._row_country(row)
                label, iso = self._posted(row)
                desc = row.get("description") or ""
                req = row.get("requirement") or ""
                return {
                    "jobPostingInfo": {
                        "title": row.get("name") or "",
                        "location": ", ".join(
                            str(x) for x in row.get("workLocations") or []),
                        "additionalLocations": [],
                        "jobDescription": (desc + "\n\n" + req).strip(),
                        "timeType": "",
                        "startDate": iso,   # exact publish date (UTC)
                        "externalUrl": row.get("positionUrl") or "",
                        "jobReqId": str(row.get("code")
                                        or row.get("id") or ""),
                        "postedOn": label,
                        "country": {"descriptor": c} if c else None,
                    },
                    "hiringOrganization": {"name": "Alibaba Group"},
                    "similarJobs": [],
                    "firstPublishedIso": iso,
                }
        return None


_ALIBABA_SKIPPED: dict = {"v": []}   # cache side-channel (host skips)


# ── tripcom (own platform: careers.trip.com oversea API) ────────────────

class TripComAdapter:
    """careers.trip.com/api/oversea/getOverseaJobAd — Trip.com Group's own
    board. SERVER-side country filter: condition.country takes ISO-alpha-3
    codes (taxonomy from /api/oversea/getLocation, type
    'OverseasCareersCountry'). Live-pinned 2026-09-19: 10 US postings.

    Transport trap (measured): without Accept: application/json the API
    serves XML — the guard is structural (the POST helper raises on
    non-JSON). Pager index/size are STRINGS. publishDate is an exact ISO
    date. fromId is the reqId ('MJ003945'); jobTitle embeds a trailing
    '(MJ…)' code artifact — stripped from the title (deterministic
    normalization; the code survives as reqId — the h1b house-title
    translation class), else the token-F1 verbatim join would fail on
    every row.
    """

    KIND = "tripcom"
    _API = "https://careers.trip.com/api/oversea/getOverseaJobAd"
    _LOC = "https://careers.trip.com/api/oversea/getLocation"
    _HDRS = {"Content-Type": "application/json",
             "Accept": "application/json",        # else XML comes back
             "Referer": "https://careers.trip.com/",
             "Origin": "https://careers.trip.com"}
    _PAGE = 50
    _MJ = re.compile(r"\s*\(MJ[0-9A-Za-z]+\)\s*$")
    _ISO3 = {"united states": "USA", "usa": "USA", "china": "CHN",
             "singapore": "SGP", "united kingdom": "GBR", "japan": "JPN"}
    # kindName dialect → workday timeType dialect (deterministic map,
    # the ashby FullTime→'Full time' class; unknown kinds pass through
    # raw — never guessed)
    _TT = {"regular": "Full time", "full-time": "Full time",
           "full time": "Full time", "intern": "Internship",
           "internship": "Internship", "part-time": "Part time",
           "part time": "Part time", "contract": "Contract",
           "temporary": "Temporary"}

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg
        self.company = "tripcom"

    def _country_codes(self) -> list[dict]:
        """Location taxonomy (name/code pairs) — cached per process."""
        spec = f"custom:{self.KIND}:locations"
        now = time.monotonic()
        hit = _CACHE.get(spec)
        if hit and now - hit[0] < _CACHE_TTL:
            return hit[1]
        d = _imp_post_json_retry(self._LOC, {"countryCode": "",
                                       "type": "OverseasCareersCountry",
                                       "head": {"language": "en-US"}},
                           headers=self._HDRS)
        entries = d.get("retValue") or []
        if not isinstance(entries, list):
            raise RuntimeError(f"{self._LOC}: retValue not a list")
        _CACHE[spec] = (time.monotonic(), entries)
        return entries

    def _iso3_for(self, country: Optional[str]) -> str:
        if not country:
            return ""
        want = country.strip().lower()
        for e in self._country_codes():
            if str(e.get("name") or "").strip().lower() == want:
                return str(e.get("code") or "")
        return self._ISO3.get(want, "")

    def _fetch_us(self, iso3: str) -> list[dict]:
        """All rows for the ISO-3 country (server-side filter), cached."""
        spec = f"custom:{self.KIND}:{iso3}"
        now = time.monotonic()
        hit = _CACHE.get(spec)
        if hit and now - hit[0] < _CACHE_TTL:
            return hit[1]
        out: list[dict] = []
        page = 1
        while True:
            body = {"condition": {"keyword": "", "jobId": [], "kind": [],
                                  "country": [iso3] if iso3 else [],
                                  "city": [], "bucode": [],
                                  "jobFamilyGroupCode": [],
                                  "jobFamilyCode": []},
                    "pager": {"index": str(page), "size": str(self._PAGE)},
                    "head": {"language": "en-US"}}
            d = _imp_post_json_retry(self._API, body,
                                     headers=self._HDRS)
            v = d.get("retValue") or {}
            jobs = v.get("recruitJobAdList") or []
            if not isinstance(jobs, list):
                raise RuntimeError(f"{self._API}: recruitJobAdList not a "
                                   f"list")
            out.extend(jobs)
            total = v.get("total")
            if (len(jobs) < self._PAGE
                    or (isinstance(total, int) and total
                        and len(out) >= total)):
                break
            page += 1
            if page > 40:
                raise RuntimeError(f"{self._API}: pagination runaway")
        _CACHE[spec] = (time.monotonic(), out)
        return out

    def _time_type(self, job: dict) -> str:
        k = str(job.get("kindName") or "").strip()
        tt = self._TT.get(k.lower(), k)
        return tt if tt else ""  # blank when absent — never guessed

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        iso3 = self._iso3_for(country)
        if country and not iso3:
            raise RuntimeError(f"tripcom: no ISO-3 code for country "
                               f"{country!r} in the site taxonomy")
        jobs = self._fetch_us(iso3)
        rows: dict[str, dict] = {}
        dropped_tt = dupes = 0
        for job in jobs:
            rid = str(job.get("fromId") or job.get("id") or "")
            if not rid or rid in rows:
                if rid:
                    dupes += 1
                continue
            tt = self._time_type(job)
            if time_type and tt and tt.lower() != time_type.lower():
                dropped_tt += 1
                continue
            title = self._MJ.sub("", str(job.get("jobTitle") or ""))
            label, iso = _posted_label(job.get("publishDate"))
            rows[rid] = {
                "reqId": rid,
                "title": title,
                "company": self.company,
                "url": (f"https://careers.trip.com/#/jobDetail?"
                        f"jobId={job.get('jobId')}"),
                "externalPath": f"/tripcom/{rid}",
                "locationsText": str(job.get("cityName") or ""),
                "postedOn": label,
                "timeType": tt,
                "bulletFields": [rid],
                "ats": "tripcom",
                "firstPublishedIso": iso,
                "departments": _dedup_keep_order(
                    [str(job.get("jobFamilyGroupName") or ""),
                     str(job.get("buName") or "")]),
                "countries": [country] if country else [],
            }
        meta = {
            "complete": True, "total": len(jobs), "pages": 1,
            "country_client": False,   # server-side filter (taxonomy ISO-3)
            "client_filtered": dropped_tt,
            "duplicate_codes": dupes,
            "ats": "tripcom",
        }
        print(f"[{progress_label}] tripcom: {len(rows)} rows "
              f"(server-side country={iso3!r}, {len(jobs)} served)"
              + (f" ({dropped_tt} non-{time_type} dropped)"
                 if time_type else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        key = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        for job in self._fetch_us(self._iso3_for(None) or "USA"):
            if key in (str(job.get("fromId") or ""), str(job.get("id") or "")):
                title = self._MJ.sub("", str(job.get("jobTitle") or ""))
                label, iso = _posted_label(job.get("publishDate"))
                desc = job.get("duty") or ""
                req = job.get("requirements") or ""
                return {
                    "jobPostingInfo": {
                        "title": title,
                        "location": str(job.get("cityName") or ""),
                        "additionalLocations": [],
                        "jobDescription": (desc + "\n\n" + req).strip(),
                        "timeType": self._time_type(job),
                        "startDate": iso,
                        "externalUrl": (f"https://careers.trip.com/#/"
                                        f"jobDetail?jobId={job.get('jobId')}"),
                        "jobReqId": str(job.get("fromId")
                                        or job.get("id") or ""),
                        "postedOn": label,
                        "country": {"descriptor": "United States"},
                    },
                    "hiringOrganization": {"name": "Trip.com Group"},
                    "similarJobs": [],
                    "firstPublishedIso": iso,
                }
        return None


# ── lever (S16: jobs.lever.co's own public listing API) ──────────────────

# ISO alpha-2 → the full names workday.country_str_matches compares
# against (live-observed on the weride board: US/AE/SG/CN). Unmapped
# codes pass through and fail the country match LOUDLY (never guessed).
_LEVER_CC = {
    "US": "United States", "CA": "Canada", "GB": "United Kingdom",
    "CN": "China", "SG": "Singapore", "AE": "United Arab Emirates",
    "DE": "Germany", "FR": "France", "NL": "Netherlands",
    "AU": "Australia", "JP": "Japan", "KR": "Korea, Republic of",
    "IN": "India", "BR": "Brazil", "MX": "Mexico", "TW": "Taiwan",
    "HK": "Hong Kong", "ES": "Spain", "IT": "Italy", "SE": "Sweden",
    "PL": "Poland", "IE": "Ireland", "CH": "Switzerland",
    "NZ": "New Zealand", "ZA": "South Africa", "ID": "Indonesia",
    "TH": "Thailand", "VN": "Vietnam", "MY": "Malaysia",
    "PH": "Philippines", "TR": "Turkey", "IL": "Israel",
    "SA": "Saudi Arabia", "AR": "Argentina", "CL": "Chile",
    "CO": "Colombia", "PE": "Peru", "PT": "Portugal", "DK": "Denmark",
    "FI": "Finland", "NO": "Norway", "AT": "Austria", "BE": "Belgium",
    "CZ": "Czechia", "RO": "Romania", "HU": "Hungary", "UA": "Ukraine",
}


class LeverAdapter:
    """api.lever.co/v0/postings/{org}?mode=json — the whole board in one
    public call (Lever's own job-boards API; descriptions included; the
    1,964 live lever boards in the ATS directory are this class).

    Field map (live-pinned 2026-09-24 on weride, 17 postings):
      reqId            id (a GUID — the ashby precedent: lever posts
                       carry no requisition id)
      url              hostedUrl (jobs.lever.co/{org}/{id})
      locationsText    categories.location ('San Jose, CA'), extras
                       appended from categories.allLocations
      country          the top-level 'country' field — STRUCTURED ISO
                       alpha-2 codes ('US','AE','SG','CN') — AUTHORITATIVE
                       (the S13 netflix lesson by design: never classify
                       from free text when a structured field exists).
                       Mapped through _LEVER_CC; unmapped passes through.
      timeType         categories.commitment ('Full-time' → the workday
                       dialect 'Full time' via the shared _TT table)
      departments      categories.team → jobFamilyGroup tags
      postedOn         label from createdAt (epoch-ms; EXACT, never
                       censored — the greenhouse/ashby contract)
      remoteType       workplaceType ('remote'/'hybrid'/'onsite')
    """

    KIND = "lever"

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    @property
    def _url(self) -> str:
        return f"https://api.lever.co/v0/postings/{self.org}?mode=json"

    def _jobs(self) -> list[dict]:
        return _fetch_cached(self._url, f"ats:lever:{self.org}", self.cfg)

    def _country(self, job: dict) -> str:
        c = str(job.get("country") or "").strip().upper()
        return _LEVER_CC.get(c, c)

    def _time_type(self, job: dict) -> str:
        tt = str((job.get("categories") or {}).get("commitment")
                 or "").strip().lower()
        return _TT.get(tt, (job.get("categories") or {}).get("commitment")
                       or "")

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        jobs = self._jobs()
        rows: dict[str, dict] = {}
        dropped_country = dropped_tt = kept_remote = 0
        for job in jobs:
            rid = str(job.get("id") or "")
            if not rid or rid in rows:
                continue
            tt = self._time_type(job)
            if time_type and tt and tt.lower() != time_type.lower():
                dropped_tt += 1
                continue
            c = self._country(job)
            if geo_scope == "non_cn":
                # D-S27-2: keep iff not-mainland-China-sited OR remote
                # (lever workplaceType + allLocations text evidence).
                cats0 = job.get("categories") or {}
                loc_txts = [str(x) for x in
                            (cats0.get("allLocations") or [])]
                if not loc_txts:
                    loc_txts = [str(cats0.get("location") or "")]
                if c:
                    cn_sited = (workday.country_str_matches(c, "china")
                                or c.strip().upper() in ("CN", "CHN"))
                else:
                    cn_sited = _text_is_cn_sited(" | ".join(loc_txts))
                is_remote = str(
                    job.get("workplaceType") or "").lower() == "remote" \
                    or any("remote" in t.lower() for t in loc_txts)
                if cn_sited and not is_remote:
                    dropped_country += 1
                    continue
            elif country and not workday.country_str_matches(c, country):
                # S25 remote-OK policy: lever's workplaceType is the
                # row's own remote evidence — a 'remote' role stays
                # when the watch opted in (D-S25-2)
                if include_remote and str(
                        job.get("workplaceType") or "").lower() == "remote":
                    kept_remote += 1
                else:
                    # location fallback ONLY when the structured code is
                    # absent (never override an authoritative mismatch)
                    if c:
                        dropped_country += 1
                        continue
                    loc = str((job.get("categories") or {}).get("location")
                              or "")
                    last = loc.split(",")[-1].strip() if loc else ""
                    if not workday.country_str_matches(last, country):
                        dropped_country += 1
                        continue
            cats = job.get("categories") or {}
            label, iso = _posted_label(_epoch_ms_to_iso(
                job.get("createdAt")))
            locs = _dedup_keep_order(
                [str(x) for x in (cats.get("allLocations") or [])]
                or [str(cats.get("location") or "")])
            row = {
                "reqId": rid,
                "title": job.get("text") or "",
                "company": self.org,
                "url": job.get("hostedUrl") or "",
                "externalPath": f"/{rid}",
                "locationsText": " | ".join(locs),
                "postedOn": label,
                "timeType": tt,
                "bulletFields": [rid],
                "ats": "lever",
                "firstPublishedIso": iso,
                "departments": [str(cats.get("team") or "")],
                "countries": [c] if c else [],
                "remoteType": str(job.get("workplaceType") or ""),
            }
            rows[rid] = row
        meta = {
            "complete": True, "total": len(jobs), "pages": 1,
            "country_client": False,
            "client_filtered": dropped_country + dropped_tt,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "",
            "ats": "lever",
        }
        print(f"[{progress_label}] lever:{self.org}: {len(rows)} rows"
              + (f" ({dropped_country} non-{country} + {dropped_tt} "
                 f"non-{time_type} dropped client-side"
                 + (f", {kept_remote} remote-OK kept" if kept_remote
                    else "") + ")" if country or time_type else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        key = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        for job in self._jobs():
            if str(job.get("id")) == key:
                c = self._country(job)
                cats = job.get("categories") or {}
                label, iso = _posted_label(_epoch_ms_to_iso(
                    job.get("createdAt")))
                return {
                    "jobPostingInfo": {
                        "title": job.get("text") or "",
                        "location": str(cats.get("location") or ""),
                        "additionalLocations": _dedup_keep_order(
                            [str(x) for x in
                             (cats.get("allLocations") or [])
                             if x != cats.get("location")]),
                        "jobDescription": job.get("descriptionBody")
                        or job.get("description") or "",
                        "timeType": self._time_type(job),
                        "startDate": "",
                        "externalUrl": job.get("hostedUrl") or "",
                        "jobReqId": str(job.get("id") or ""),
                        "postedOn": label,
                        "country": {"descriptor": c} if c else None,
                    },
                    "hiringOrganization": {"name": self.org},
                    "similarJobs": [],
                    "firstPublishedIso": iso,
                    "compensation": job.get("salaryRange") or None,
                }
        return None


def _epoch_ms_to_iso(epoch_ms) -> Optional[str]:
    """Lever's createdAt (epoch-ms) → ISO timestamp (None on garbage)."""
    try:
        val = int(epoch_ms)
        if val <= 0:
            return None
        return (datetime.fromtimestamp(val / 1000.0, tz=timezone.utc)
                .isoformat())
    except (TypeError, ValueError):
        return None


# ── workable (S16: apply.workable.com widget API) ─────────────────────────

class WorkableAdapter:
    """apply.workable.com/api/v1/widget/accounts/{domain}?details=true —
    the whole board in one public call (the widget companies embed in
    their careers pages; descriptions included in details mode).

    Field map (live-pinned 2026-09-24 on tp-link-usa-corp, 86 jobs):
      reqId            shortcode (the stable URL component: /j/{code})
      url              url (apply.workable.com/j/{shortcode})
      locationsText    'city, state' (+ telecommuting flag → Remote)
      country          top-level 'country' — STRUCTURED full names
                       ('United States') — AUTHORITATIVE, ashby-style
      timeType         employment_type ('Full-time' → _TT 'Full time')
      departments      department → jobFamilyGroup tags
      postedOn         label from published_on (ISO date; EXACT)
      remoteType       'Remote' when telecommuting is true
      experience/education/function: available, mapped to departments
      extra locations  locations[] (multi-site postings)
    """

    KIND = "workable"

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    @property
    def _url(self) -> str:
        return (f"https://apply.workable.com/api/v1/widget/accounts/"
                f"{self.org}?details=true")

    def _jobs(self) -> list[dict]:
        return _fetch_cached(self._url, f"ats:workable:{self.org}",
                             self.cfg)

    def _time_type(self, job: dict) -> str:
        tt = str(job.get("employment_type") or "").strip().lower()
        return _TT.get(tt, job.get("employment_type") or "")

    @staticmethod
    def _loc_text(job: dict) -> str:
        parts = [str(job.get("city") or ""), str(job.get("state") or "")]
        txt = ", ".join(p for p in parts if p)
        if job.get("telecommuting"):
            txt = (txt + " (Remote)").strip(", ")
        return txt

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        jobs = self._jobs()
        rows: dict[str, dict] = {}
        dropped_country = dropped_tt = kept_remote = 0
        for job in jobs:
            rid = str(job.get("shortcode") or "")
            if not rid or rid in rows:
                continue
            tt = self._time_type(job)
            if time_type and tt and tt.lower() != time_type.lower():
                dropped_tt += 1
                continue
            c = str(job.get("country") or "").strip()
            if geo_scope == "non_cn":
                # D-S27-2: workable's structured country code is the
                # cleanest evidence; locationsText token test only
                # when the code is absent. Remote = telecommuting.
                cn_sited = (c.upper() in ("CN", "CHN")
                            if c else _text_is_cn_sited(
                                self._loc_text(job)))
                if cn_sited and not job.get("telecommuting"):
                    dropped_country += 1
                    continue
            elif country and not workday.country_str_matches(c, country):
                # S25 remote-OK policy: workable's telecommuting flag is
                # the row's own remote evidence (D-S25-2)
                if include_remote and job.get("telecommuting"):
                    kept_remote += 1
                else:
                    dropped_country += 1
                    continue
            label, iso = _posted_label(job.get("published_on"))
            row = {
                "reqId": rid,
                "title": job.get("title") or "",
                "company": self.org,
                "url": job.get("url") or "",
                "externalPath": f"/j/{rid}",
                "locationsText": self._loc_text(job),
                "postedOn": label,
                "timeType": tt,
                "bulletFields": [rid],
                "ats": "workable",
                "firstPublishedIso": iso,
                "departments": _dedup_keep_order(
                    [str(job.get("department") or ""),
                     str(job.get("function") or ""),
                     str(job.get("experience") or "")]),
                "countries": [c] if c else [],
                "remoteType": "Remote" if job.get("telecommuting") else "",
            }
            # multi-site postings: extra locations[]
            extra = [str(x.get("city") or "") + (", " + str(x.get("state"))
                     if x.get("state") else "")
                     for x in (job.get("locations") or [])
                     if isinstance(x, dict) and x.get("city")]
            if extra:
                row["locationsText"] = " | ".join(
                    _dedup_keep_order([row["locationsText"]] + extra))
            rows[rid] = row
        meta = {
            "complete": True, "total": len(jobs), "pages": 1,
            "country_client": False,
            "client_filtered": dropped_country + dropped_tt,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "",
            "ats": "workable",
        }
        print(f"[{progress_label}] workable:{self.org}: {len(rows)} rows"
              + (f" ({dropped_country} non-{country} + {dropped_tt} "
                 f"non-{time_type} dropped client-side"
                 + (f", {kept_remote} remote-OK kept" if kept_remote
                    else "") + ")" if country or time_type else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        key = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        for job in self._jobs():
            if str(job.get("shortcode")) == key:
                c = str(job.get("country") or "").strip()
                label, iso = _posted_label(job.get("published_on"))
                return {
                    "jobPostingInfo": {
                        "title": job.get("title") or "",
                        "location": self._loc_text(job),
                        "additionalLocations": _dedup_keep_order(
                            [f"{x.get('city', '')}, {x.get('state', '')}"
                             .strip(", ")
                             for x in (job.get("locations") or [])
                             if isinstance(x, dict) and x.get("city")]),
                        "jobDescription": job.get("description") or "",
                        "timeType": self._time_type(job),
                        "startDate": "",
                        "externalUrl": job.get("url") or "",
                        "jobReqId": str(job.get("shortcode") or ""),
                        "postedOn": label,
                        "country": {"descriptor": c} if c else None,
                    },
                    "hiringOrganization": {"name": self.org},
                    "similarJobs": [],
                    "firstPublishedIso": iso,
                }
        return None


# ── feishuhire (S17: {portal}.jobs.feishu.cn throne portals) ─────────────

# The feishu city taxonomy is FLAT (city names, no country hierarchy — the
# detail's city_info_list_for_delivery is the same flat list). Country is
# classified from this curated map (alibaba precedent). Unknown city OR
# empty city_list → row unresolved (dropped + loudly counted,
# complete=False — the never-false-gone B1 contract: a US row may hide
# behind an unmapped name). 'lle-de-France': the API strips the Î
# diacritic (live-observed; same for 'Sao Paulo').
# AMBIGUOUS names stay UNMAPPED BY DESIGN (unresolved = loud, never
# guessed): 'Cambridge' (MA vs UK). 'San Jose' is a latent US/Costa Rica
# collision (diacritics stripped) — not on any wired board; if a portal
# ever serves LatAm 'San Jose' rows the fix is the row's mdm_code, not
# the map (MDCY codes are the disambiguation key, future work).
_FEISHU_CITY_COUNTRY = {
    # China
    "Beijing": "China", "Shanghai": "China", "Shenzhen": "China",
    "Hangzhou": "China", "Guangzhou": "China", "Chengdu": "China",
    "Chongqing": "China", "Wuhan": "China", "Xi'an": "China",
    "Nanjing": "China", "Tianjin": "China", "Hefei": "China",
    "Suzhou": "China", "Changsha": "China", "Zhengzhou": "China",
    "Qingdao": "China", "Xiamen": "China", "Jinan": "China",
    "Dalian": "China", "Shenyang": "China", "Harbin": "China",
    "Changchun": "China", "Kunming": "China", "Guiyang": "China",
    "Nanning": "China", "Fuzhou": "China", "Shijiazhuang": "China",
    "Taiyuan": "China", "Lanzhou": "China", "Urumqi": "China",
    "Hohhot": "China", "Yinchuan": "China", "Xining": "China",
    "Haikou": "China", "Sanya": "China", "Dongguan": "China",
    "Foshan": "China", "Ningbo": "China", "Wuxi": "China",
    "Langfang": "China", "Yulin": "China",  # S20 poizon
    # Hong Kong / Macau / Taiwan
    "Hong Kong (China)": "Hong Kong", "Hong Kong": "Hong Kong",
    "New Territories": "Hong Kong", "Kowloon": "Hong Kong",
    "Macau": "Macau", "Taipei": "Taiwan",
    # United States (pre-seeded with CN-tech US geos — finding 11:
    # high-likelihood satellites before future portals need them)
    "San Francisco": "United States", "New York": "United States",
    "Seattle": "United States", "Los Angeles": "United States",
    "San Jose": "United States", "Mountain View": "United States",
    "Palo Alto": "United States", "Boston": "United States",
    "Austin": "United States", "Chicago": "United States",
    "San Diego": "United States", "Irvine": "United States",
    "Santa Clara": "United States", "Cupertino": "United States",
    "Sunnyvale": "United States", "Redmond": "United States",
    "Bellevue": "United States", "Atlanta": "United States",
    "Dallas": "United States", "Houston": "United States",
    "Denver": "United States", "Miami": "United States",
    "Philadelphia": "United States", "Phoenix": "United States",
    "Portland": "United States", "Washington": "United States",
    # S23 (orionstar): "Washington D.C." is its own token, not "Washington"
    "Washington D.C.": "United States", "Washington DC": "United States",
    "Washington, D.C.": "United States",
    "San Mateo": "United States", "Menlo Park": "United States",
    "Redwood City": "United States", "Fremont": "United States",
    "Milpitas": "United States", "Santa Monica": "United States",
    "El Segundo": "United States", "Pasadena": "United States",
    "Waltham": "United States", "Burlington": "United States",
    "Arlington": "United States", "Reston": "United States",
    "Tysons": "United States", "Pittsburgh": "United States",
    "Ann Arbor": "United States", "Princeton": "United States",
    "Jersey City": "United States", "San Ramon": "United States",
    # S20 (poizon portal): US satellites beyond the pre-seed
    "Brooklyn": "United States", "Essex County": "United States",
    # S25 (mammotion/ecoflow feishu-US class): evidence cities from the
    # census board probes + the major-metro belt Chinese global cos
    # actually staff (SoCal distribution belt, NJ logistics, TX/AZ/GA
    # metros). Chino + Wildwood were LIVE undercount bugs (2-b census).
    "Chino": "United States", "Wildwood": "United States",
    "City of Industry": "United States",
    "Rancho Cucamonga": "United States", "Fontana": "United States",
    "Long Beach": "United States", "Torrance": "United States",
    "Anaheim": "United States", "Tustin": "United States",
    "Costa Mesa": "United States", "Garden Grove": "United States",
    "Riverside": "United States", "San Bernardino": "United States",
    "Riverside County": "United States", "Sacramento": "United States",
    "Oakland": "United States", "Foster City": "United States",
    "Newark": "United States", "Edison": "United States",
    "Piscataway": "United States",
    "Cranbury": "United States", "Robbinsville": "United States",
    "Linden": "United States", "Elizabeth": "United States",
    "Secaucus": "United States", "Carlstadt": "United States",
    "Las Vegas": "United States", "Salt Lake City": "United States",
    "Honolulu": "United States", "Anchorage": "United States",
    "Tucson": "United States", "Albuquerque": "United States",
    "Nashville": "United States", "Memphis": "United States",
    "Louisville": "United States", "Kansas City": "United States",
    "St. Louis": "United States", "Minneapolis": "United States",
    "Milwaukee": "United States", "Detroit": "United States",
    "Columbus": "United States", "Cleveland": "United States",
    "Indianapolis": "United States", "Oklahoma City": "United States",
    "Omaha": "United States", "Des Moines": "United States",
    "Madison": "United States", "Buffalo": "United States",
    "Rochester": "United States", "Hartford": "United States",
    "New Haven": "United States", "Providence": "United States",
    "Worcester": "United States",
    "Baltimore": "United States", "Columbia": "United States",
    "Rockville": "United States",
    "Raleigh": "United States", "Durham": "United States",
    "Charlotte": "United States", "Greensboro": "United States",
    "Savannah": "United States", "Charleston": "United States",
    "Jacksonville": "United States", "Orlando": "United States",
    "Tampa": "United States", "Fort Lauderdale": "United States",
    "West Palm Beach": "United States", "Boca Raton": "United States",
    # Other international (observed in live boards)
    "Singapore": "Singapore", "London": "United Kingdom",
    "Manchester": "United Kingdom", "Edinburgh": "United Kingdom",
    "Berlin": "Germany", "Munich": "Germany", "Madrid": "Spain",
    "Barcelona": "Spain", "Seoul": "Korea, Republic of",
    "Tokyo": "Japan", "Sapporo": "Japan", "Osaka": "Japan",
    "Dubai": "United Arab Emirates", "Abu Dhabi": "United Arab Emirates",
    "Mexico City": "Mexico", "Kuala Lumpur": "Malaysia",
    "Ile-de-France": "France", "lle-de-France": "France",
    "Paris": "France", "Sydney": "Australia", "Melbourne": "Australia",
    "Toronto": "Canada", "Vancouver": "Canada", "Montreal": "Canada",
    "Ottawa": "Canada", "Bangkok": "Thailand", "Jakarta": "Indonesia",
    "Ho Chi Minh City": "Vietnam", "Hanoi": "Vietnam",
    "Manila": "Philippines", "Mumbai": "India", "Bangalore": "India",
    "New Delhi": "India", "Hyderabad": "India", "Pune": "India",
    "Sao Paulo": "Brazil", "São Paulo": "Brazil",
    "Amsterdam": "Netherlands", "Milan": "Italy", "Rome": "Italy",
    "Stockholm": "Sweden", "Zurich": "Switzerland",
    "Warsaw": "Poland", "Istanbul": "Turkey", "Riyadh": "Saudi Arabia",
    "Doha": "Qatar", "Tel Aviv": "Israel", "Cairo": "Egypt",
    "Lagos": "Nigeria", "Nairobi": "Kenya",
    # S28 map growth (run #99's unmapped_cities, live 2026-10-07):
    # the CN-hardware portals carry REAL overseas roles — petkit's
    # Xuzhou made its board incomplete (0 rows + unresolved → the
    # fail-safe LIST FAILED); anker/mammotion/hesai/insta360's foreign
    # sites gate non_cn collection on these entries. Feishu's own
    # en_name spellings preserved verbatim (Lasa, Eerduosi, Masqat,
    # Toshkent, Grad Zagreb). Ambiguous names (Carterton, Balveren,
    # Van Reenen) stay UNMAPPED — never guess (the S24 convention).
    "Xuzhou": "China", "Zhuhai": "China", "Huizhou": "China",
    "Jiujiang": "China", "Anqing": "China", "Bengbu": "China",
    "Bozhou": "China", "Changde": "China", "Changzhou": "China",
    "Eerduosi": "China", "Fuyang": "China", "Jingzhou": "China",
    "Kaifeng": "China", "Kunshan": "China", "Lasa": "China",
    "Leshan": "China", "Lishui": "China", "Mianyang": "China",
    "Qingyuan": "China", "Quanzhou": "China", "Suqian": "China",
    "Yangjiang": "China", "Yangzhou": "China",
    "Zhangjiagang": "China", "Zhanjiang": "China",
    "Zhenjiang": "China", "Zhongshan": "China", "Zunyi": "China",
    "Samut Prakan": "Thailand", "Mueang Chonburi": "Thailand",
    "Phu Tho": "Vietnam",
    "Stuttgart": "Germany", "Frankfurt": "Germany",
    "Düsseldorf": "Germany", "Mönchengladbach": "Germany",
    "Rhein-Kreis Neuss": "Germany",
    "Yamato": "Japan", "Esashi": "Japan", "Chuo-ku": "Japan",
    "Brisbane": "Australia", "Birmingham": "United Kingdom",
    "Roma": "Italy", "Vienna": "Austria",
    "Astana": "Kazakhstan", "Almaty": "Kazakhstan",
    "Toshkent": "Uzbekistan", "Bengaluru": "India",
    "Bogotá": "Colombia", "Budapest": "Hungary",
    "Capital province (Kuwait)": "Kuwait", "Dublin": "Ireland",
    "Grad Zagreb": "Croatia", "Masqat": "Oman", "Mechelen": "Belgium",
    "Moscow": "Russia", "Rotterdam": "Netherlands",
    "Sundbyberg": "Sweden", "Taipei City": "Taiwan",
    "Zürich": "Switzerland", "Abha": "Saudi Arabia",
    "Basyoun": "Egypt",
}

# portal subdomain → display company for the row field (the CSV company
# comes from the CLI --company flag; this is the adapter-side fallback
# + the watch's alert text). Unlisted portals pass the code through.
# momenta + infinigence: live feishu portals confirmed by peer review
# (248/59 posts, 0 US today) — wire-ready when US roles appear.
_PORTAL_COMPANY = {
    "vrfi1sk8a0": "MiniMax", "shengshu": "Shengshu",
    "zhipu-ai": "Zhipu AI", "01ai": "01.AI", "sensetime": "SenseTime",
    "agirobot": "AgiBot", "nio": "NIO", "moonshot": "Moonshot AI",
    "momenta": "Momenta", "infinigence": "Infinigence",
    # S25 (census 2-b wire wave): the feishu-US class — CN HQs whose
    # feishu portals carry live US satellite roles
    "anker-in": "Anker", "bambulab": "Bambu Lab", "ecoflow": "EcoFlow",
    "makeblock": "Makeblock", "mammotion": "Mammotion",
}


class FeishuHireAdapter:
    """{portal}.jobs.feishu.cn/api/v1/search/job/posts — Feishu-Hire
    (Lark ATS, ByteDance's throne family) PUBLIC job-board API, the
    standard ATS for CN AI startups (S17 census: MiniMax, Zhipu, 01.AI,
    Baichuan, AgiBot, SenseTime, Shengshu, NIO, Momenta, Infinigence
    + 1000s more).

    Reverse-engineered live 2026-09-25 (browser network capture;
    peer-review-verified 2026-09-26):
      1. POST {base}/api/v1/csrf/token  → {"data":{"token":...}}
      2. POST {base}/api/v1/search/job/posts?...&portal_type=6&portal_entrance=1
         headers X-Csrf-Token + BODY {"offset": N, "limit": 200}
         → {"code": 0, "data": {"job_post_list": [...], "count": total}}
         ⚠ offset and limit BOTH work ONLY in the BODY (URL params are
         silently ignored → the naive probe sees 10 of N jobs — census
         undercount trap); body limit serves up to 200/call (live-proven:
         185/185 minimax in ONE request, 200/834 agirobot pages).
      3. GET {base}/api/v1/job/posts/{id}?portal_type=6&with_recommend=false
         → {"code": 0, "data": {"job_post_detail": {...description...}}}
         (search rows carry null description/requirement — details are
         per-id fetches; the workday details-phase contract unchanged).
      Plain urllib works — no impersonation, no signature (the URL
      _signature param is optional). The envelope's `code` MUST be 0
      (peer-review SEV-1: a 200-with-code≠0 mid-pagination is an ERROR,
      never an empty page — a silent short board is the false-gone hole).
      Detail GETs need NO cookie/token (cross-instance cache-hit safe).
      Job-page URLs 404 unless the request sends Accept: text/html —
      browsers always do (the CSV url is user-fine); plain-urllib
      validators must add the header (peer-review finding 9).

    Field map (live-pinned 2026-09-25, minimax 185 rows / shengshu 106):
      reqId            id (raw — the S14 join-safety decision)
      url              {base}/index/position/{id}/detail (universal path
                       — serves both /index/ and custom portal paths
                       like MiniMax's /379481/; see the Accept note above)
      locationsText    city_list[].en_name joined ' | '
      country          ANY city in the curated map mapping to the target
                       (MiniMax rows are 'Beijing/Shanghai/San Francisco'
                       multi-city — a US opening inside a CN-hybrid role
                       IS the user's target; netflix-class precedent).
                       A KNOWN US city + unmapped siblings → row KEPT
                       (provably US; siblings surface in unmapped_cities
                       — round-2 F2, the alibaba precedent). Empty
                       city_list or NO known target city → row
                       unresolved: dropped loudly + complete=False
                       (never false-gone). Ambiguous names (Cambridge)
                       stay UNMAPPED by design (loud, not guessed).
      timeType         recruit_type.en_name ('Full-time' → _TT 'Full
                       time'; 'Internship' stays; 'Consultant' and
                       'Outsourced' → Contract — the live-observed
                       vocabulary is {Full-time, Internship, Consultant,
                       Outsourced})
      departments      job_category.en_name + job_function.en_name
                       (job_function is null on minimax's 185 — single-
                       source in practice; job_category carries a real
                       depth-2 parent chain we do not walk)
      postedOn         publish_time epoch-ms → EXACT ISO date (the
                       alibaba publishTime contract)
      description      detail fetch (description + requirement joined)
    """

    KIND = "feishuhire"
    _SEARCH = ("/api/v1/search/job/posts?keyword=&limit=10&offset=0"
               "&job_category_id_list=&tag_id_list=&location_code_list="
               "&subject_id_list=&recruitment_id_list=&portal_type=6"
               "&job_function_id_list=&storefront_id_list="
               "&portal_entrance=1")
    _PAGE = 200         # body limit cap (live-verified 2026-09-26)
    _MAX_OFFSET = 5000  # circuit breaker (offset cap)

    def __init__(self, org: str, cfg: Config):
        self.org = org  # the portal subdomain
        self.cfg = cfg
        self.company = _PORTAL_COMPANY.get(org, org)
        self._jar = None
        self._opener = None
        self._token = ""

    # ── transport (plain urllib + cookie jar; token per process) ────────

    def _session(self):
        if self._opener is None:
            self._jar = http.cookiejar.CookieJar()
            self._opener = urllib.request.build_opener(
                urllib.request.HTTPCookieProcessor(self._jar))
        return self._opener

    def _post_json(self, path: str, body: dict,
                   token: bool = True) -> dict:
        base = f"https://{self.org}.jobs.feishu.cn"
        h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
             "Content-Type": "application/json",
             "Referer": f"{base}/", "Origin": base}
        if token and self._token:
            h["X-Csrf-Token"] = self._token
        req = urllib.request.Request(base + path,
                                     data=json.dumps(body).encode(),
                                     headers=h, method="POST")
        with self._session().open(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8", "replace"))

    def _get_json(self, path: str) -> dict:
        base = f"https://{self.org}.jobs.feishu.cn"
        req = urllib.request.Request(
            base + path, headers={"User-Agent": "Mozilla/5.0",
                                  "Referer": f"{base}/"})
        with self._session().open(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8", "replace"))

    def _token_refresh(self) -> str:
        d = self._post_json("/api/v1/csrf/token", {}, token=False)
        tok = ((d.get("data") or {}).get("token")) or ""
        if not tok:
            raise RuntimeError(f"feishuhire:{self.org}: no csrf token "
                               f"({str(d)[:120]})")
        self._token = tok
        return tok

    def _fetch_rows(self) -> list[dict]:
        """Full board (all pages), cached per process. The envelope's
        `code` MUST be 0 (peer-review SEV-1: a 200-with-code≠0 is an
        ERROR — treating it as an empty page silently truncates the
        board with complete=True = the false-gone hole). count is the
        authoritative total; pages end on a short page OR at count,
        and the distinct-id count is asserted against count before
        caching (a short/mid-pagination anomaly raises — never a
        silent partial). Cached posts are SHARED state: treat as
        immutable."""
        spec = f"ats:feishuhire:{self.org}"
        now = time.monotonic()
        hit = _CACHE.get(spec)
        if hit and now - hit[0] < _CACHE_TTL:
            return hit[1]
        self._token_refresh()
        posts: list[dict] = []
        offset = 0
        pages = 0
        while True:
            d = self._search_page(offset)
            code = d.get("code")
            if code not in (0, None):
                raise RuntimeError(
                    f"feishuhire:{self.org}: envelope code={code} at "
                    f"offset {offset} (message={str(d.get('message'))
                        [:120]}) — refusing to cache a short board")
            data = d.get("data") or {}
            page = data.get("job_post_list") or []
            if not isinstance(page, list):
                raise RuntimeError(f"feishuhire:{self.org}: "
                                   f"job_post_list not a list")
            total = data.get("count")
            if not page:
                if offset == 0:
                    # count==0 = genuine empty board (live-verified on a
                    # moonshot portal); count missing/not-int = shape
                    # anomaly — raise, never cache an ambiguous empty
                    if isinstance(total, int) and total == 0:
                        break
                    raise RuntimeError(
                        f"feishuhire:{self.org}: empty page 0 with "
                        f"count={total!r} — shape anomaly, not an empty "
                        f"board (nothing cached)")
                # short/empty page mid-board: trust count or raise
                if isinstance(total, int) and total == len(posts):
                    break
                raise RuntimeError(
                    f"feishuhire:{self.org}: empty page at offset "
                    f"{offset} with {len(posts)}/{total} collected — "
                    f"mid-pagination anomaly, refusing short board")
            posts.extend(page)
            pages += 1
            if (len(page) < self._PAGE
                    or (isinstance(total, int) and total
                        and len(posts) >= total)):
                break
            offset += self._PAGE
            if offset > self._MAX_OFFSET:
                raise RuntimeError(f"feishuhire:{self.org}: "
                                   f"pagination runaway")
        # SEV-1 (b): distinct ids vs count — catches body-offset drift
        # (the API ignoring our offset would dedup pages to ~1 page)
        ids = {str(p.get("id")) for p in posts}
        if isinstance(total, int) and total and len(ids) != total:
            raise RuntimeError(
                f"feishuhire:{self.org}: collected {len(ids)} distinct "
                f"ids but the board says count={total} — pagination "
                f"drift (short board), refusing to cache")
        self._pages_fetched = pages
        _CACHE[spec] = (time.monotonic(), posts)
        return posts

    def _search_page(self, offset: int) -> dict:
        """One search POST with one transport retry (peer-review SEV-2
        #5 — the S14 _imp_post_json_retry class: a single hiccup must
        not fail the run). Retry refreshes the CSRF token + cookie jar."""
        last: Optional[Exception] = None
        for attempt in (1, 2):
            try:
                return self._post_json(
                    self._SEARCH,
                    {"offset": offset, "limit": self._PAGE})
            except Exception as exc:  # transport errors only — HTTP
                # errors, timeouts, resets (envelope-code errors raise
                # in the caller)
                last = exc
                if attempt == 1:
                    # fresh token + fresh cookies, then retry once
                    self._opener = None
                    self._token = ""
                    try:
                        self._token_refresh()
                    except Exception:
                        pass
                    time.sleep(1.0)
        raise RuntimeError(f"feishuhire:{self.org}: search page at "
                           f"offset {offset} failed after retry: "
                           f"{type(last).__name__}: {last}")

    # ── classification helpers ──────────────────────────────────────────

    @staticmethod
    def _cities(job: dict) -> list[str]:
        out = []
        for c in (job.get("city_list") or []):
            name = str(c.get("en_name") or c.get("name") or "").strip()
            if name:
                out.append(name)
        return out

    def _time_type(self, job: dict) -> str:
        rt = str(((job.get("recruit_type") or {}).get("en_name"))
                 or "").strip()
        return _TT.get(rt.lower(), rt)

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        posts = self._fetch_rows()
        rows: dict[str, dict] = {}
        dropped_country = dropped_tt = unresolved = dupes = 0
        kept_remote = 0
        unmapped: set[str] = set()
        for post in posts:
            rid = str(post.get("id") or "")
            if not rid or rid in rows:
                if rid:
                    dupes += 1
                continue
            tt = self._time_type(post)
            if time_type and tt and tt.lower() != time_type.lower():
                dropped_tt += 1
                continue
            cities = self._cities(post)
            mapped = [_FEISHU_CITY_COUNTRY.get(c) for c in cities]
            if not cities:
                # empty city_list → unresolved (the unified blank-country
                # rule — bytedance/alibaba precedent: never guess, never
                # false-gone)
                unresolved += 1
                continue
            if geo_scope == "non_cn":
                # D-S28-2: keep iff any city maps non-mainland-CN (the
                # class's own ANY-city rule — 'Singapore | Beijing' has
                # a non-CN site), OR the row says remote (remote-even-CN
                # kept + flagged, D-S27-2). All-Cities-mapped-China →
                # dropped; unmapped-only → unresolved (honest — the
                # S24 never-guess convention, mirrors the US flow).
                remote = any(
                    "remote" in c.lower() or "远程" in c or "遠程" in c
                    for c in cities) or "远程" in str(
                        post.get("title") or "")
                non_cn = [m for m in mapped
                          if m and m != "China"]
                if non_cn:
                    pass
                elif remote:
                    kept_remote += 1
                elif all(m == "China" for m in mapped):
                    dropped_country += 1
                    continue
                else:
                    unresolved += 1
                    unmapped.update(c for c, m in zip(cities, mapped)
                                    if m is None)
                    continue
                c = (non_cn[0] if non_cn else "China")
                label, iso = _posted_label(_epoch_ms_to_iso(
                    post.get("publish_time")))
                jc = ((post.get("job_category") or {}).get("en_name")) or ""
                jf = ((post.get("job_function") or {}).get("en_name")) or ""
                rows[rid] = {
                    "reqId": rid,
                    "title": str(post.get("title") or ""),
                    "company": self.company,
                    "url": (f"https://{self.org}.jobs.feishu.cn"
                            f"/index/position/{rid}/detail"),
                    "externalPath": f"/index/position/{rid}",
                    "locationsText": " | ".join(cities),
                    "postedOn": label,
                    "timeType": tt,
                    "bulletFields": [rid],
                    "ats": "feishuhire",
                    "firstPublishedIso": iso,
                    "departments": _dedup_keep_order([jc, jf]),
                    "countries": [c] if c else [],
                    "remoteType": "Remote" if (remote and not non_cn) else "",
                }
                continue
            # round-2 F2 (SEV-2): a row with a KNOWN US city + unmapped
            # sibling cities is PROVABLY US — keep it (the ANY-city rule
            # the docstring already promises; the alibaba precedent —
            # unknown cities ignored, row kept when any known city hits).
            # Unmapped siblings still surface in unmapped_cities (map
            # growth); unresolved is reserved for rows with NO known
            # target city (their US-ness is the thing in doubt).
            any_target = any(m and workday.country_str_matches(m, country)
                             for m in mapped) if country else bool(mapped)
            if not any_target:
                if any(m is None for m in mapped) or not mapped:
                    unresolved += 1
                    unmapped.update(c for c, m in zip(cities, mapped)
                                    if m is None)
                    continue
                dropped_country += 1
                continue
            if any(m is None for m in mapped):
                unmapped.update(c for c, m in zip(cities, mapped)
                                if m is None)
            c = next((m for m in mapped
                      if m and workday.country_str_matches(m, "United States")), mapped[0] if mapped else "")
            label, iso = _posted_label(_epoch_ms_to_iso(
                post.get("publish_time")))
            jc = ((post.get("job_category") or {}).get("en_name")) or ""
            jf = ((post.get("job_function") or {}).get("en_name")) or ""
            rows[rid] = {
                "reqId": rid,
                "title": str(post.get("title") or ""),
                "company": self.company,
                "url": (f"https://{self.org}.jobs.feishu.cn"
                        f"/index/position/{rid}/detail"),
                # externalPath ends with the id (the detail_payload
                # last-segment contract — greenhouse '/jobs/{id}' form;
                # the real apply URL with the trailing /detail lives in
                # row['url'])
                "externalPath": f"/index/position/{rid}",
                "locationsText": " | ".join(cities),
                "postedOn": label,
                "timeType": tt,
                "bulletFields": [rid],
                "ats": "feishuhire",
                "firstPublishedIso": iso,
                "departments": _dedup_keep_order([jc, jf]),
                "countries": [c] if c else [],
            }
        meta = {
            # unknown/blank cities = possible hidden US rows → never
            # claim done (B1)
            "complete": unresolved == 0,
            "total": len(posts),
            "pages": getattr(self, "_pages_fetched", 1),
            "country_client": False,
            "client_filtered": dropped_country + dropped_tt + unresolved,
            "client_filtered_country": dropped_country,
            "client_filtered_time": dropped_tt,
            "duplicate_codes": dupes,
            "unresolved_dropped": unresolved,
            "unmapped_cities": sorted(unmapped),
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "",
            "ats": "feishuhire",
        }
        print(f"[{progress_label}] feishuhire:{self.org}: {len(rows)} "
              f"rows of {len(posts)} (count meta)"
              + (f" ({dropped_country} out-of-scope + {dropped_tt} "
                 f"non-{time_type} + {unresolved} unresolved dropped"
                 f" client-side; {kept_remote} remote-CN kept)"
                 if geo_scope or time_type or unresolved else "")
              + (f" UNMAPPED: {sorted(unmapped)}" if unmapped else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        for post in self._fetch_rows():
            if str(post.get("id")) != rid:
                continue
            cities = self._cities(post)
            mapped = [_FEISHU_CITY_COUNTRY.get(c) for c in cities]
            c = next((m for m in mapped
                      if m and workday.country_str_matches(
                          m, "United States")), mapped[0] if mapped else "")
            label, iso = _posted_label(_epoch_ms_to_iso(
                post.get("publish_time")))
            url = (f"https://{self.org}.jobs.feishu.cn"
                   f"/index/position/{rid}/detail")
            # search rows carry null description — fetch the real detail
            desc, req = "", ""
            try:
                d = self._get_json(f"/api/v1/job/posts/{rid}"
                                   f"?portal_type=6&with_recommend=false")
                if d.get("code") not in (0, None):
                    # 200-with-code≠0: error body, NOT an empty JD —
                    # warn loudly (peer-review finding 6); the row still
                    # serves with an empty description (B1: data loss ≠
                    # a degraded description)
                    print(f"[feishuhire:{self.org}] detail envelope "
                          f"code={d.get('code')} for {rid} — description "
                          f"served EMPTY (error body, not an empty JD)",
                          file=sys.stderr, flush=True)
                j = ((d.get("data") or {}).get("job_post_detail")) or {}
                desc = str(j.get("description") or "")
                req = str(j.get("requirement") or "")
                if self._cities(j):
                    # detail cities win; recompute the country from the
                    # SAME list the payload serves (consistency by
                    # construction — peer-review finding 6)
                    cities = self._cities(j)
                    mapped = [_FEISHU_CITY_COUNTRY.get(x) for x in cities]
                    c = next((m for m in mapped
                              if m and workday.country_str_matches(
                                  m, "United States")),
                             mapped[0] if mapped else "")
            except Exception as exc:  # transport failure ≠ data loss (B1)
                print(f"[feishuhire:{self.org}] detail fetch failed for "
                      f"{rid}: {exc}", file=sys.stderr, flush=True)
            jc = ((post.get("job_category") or {}).get("en_name")) or ""
            return {
                "jobPostingInfo": {
                    "title": str(post.get("title") or ""),
                    "location": cities[0] if cities else "",
                    "additionalLocations": cities[1:],
                    "jobDescription": (desc + "\n\n" + req).strip(),
                    "timeType": self._time_type(post),
                    "startDate": iso or "",
                    "externalUrl": url,
                    "jobReqId": rid,
                    "postedOn": label,
                    "country": {"descriptor": c} if c else None,
                },
                "hiringOrganization": {"name": self.company},
                "similarJobs": [],
                "firstPublishedIso": iso,
            }
        return None


def _post_json_urllib(url: str, body: dict,
                      headers: Optional[dict] = None,
                      attempts: int = 2, backoff_s: float = 2.0) -> dict:
    """Plain-urllib JSON POST (no impersonation, no session) — for
    endpoints that serve plain requests and REJECT chrome-impersonation
    (the alibaba-cloud inversion class; also xiaohongshu, live-verified
    2026-09-26). Raises on non-JSON bodies (structural guard — the
    tripcom XML-fallback trap).

    S18 (watch run #59): one transport retry with backoff — the GHA
    runner's transient Errno-101 (Network is unreachable) failed a
    whole xiaohongshu watch leg (and, by the loud-failure contract,
    the whole run). A single-blip retry is the feishuhire-transport
    precedent; a NON-JSON 200 body is still refused immediately (the
    structural guard is not retried — it is a verdict, not a blip)."""
    h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
         "Content-Type": "application/json",
         "Accept": "application/json"}
    if headers:
        h.update(headers)
    last_exc: Exception | None = None
    for attempt in range(max(1, attempts)):
        if attempt:
            time.sleep(backoff_s)
        req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                     headers=h, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            # HTTP verdicts are server answers, not blips — surface now
            raise
        except Exception as e:            # URLError/timeout/conn reset
            last_exc = e
            continue
        if not raw.lstrip().startswith(("{", "[")):
            raise RuntimeError(f"{url}: non-JSON response (first 60: "
                               f"{raw[:60]!r})")
        return json.loads(raw)
    raise last_exc


# ── xiaohongshu (own platform: job.xiaohongshu.com recruit API) ──────────

class XiaohongshuAdapter:
    """job.xiaohongshu.com/websiterecruit/position/pageQueryPosition —
    Xiaohongshu/RedNote's own board. SERVER-side workplace filter:
    `workplaces: ["840"]` = 美国 (United States) — the tripcom pattern
    (ANY-match: a '美国，新加坡，上海市，北京市' multi-site row IS in the
    US-filtered result — the netflix-class semantics).

    Reverse-engineered live 2026-09-26 (browser XHR capture + plain-urllib
    verification — NO anti-bot on this endpoint):
      POST body {positionName:"", pageNum:N, pageSize:30,
                 recruitType:"social", workplaces:["840"]}
      → {success:true, data:{total, totalPage, list:[...]}}
    Rows carry the COMPLETE posting (duty + qualification IN the list
    rows — one-call board, zero detail fetches), exact ISO publishTime,
    workplace names as a comma string ('美国，新加坡，上海市，北京市').

    Field map (live-pinned 2026-09-26, 20 US rows of the 863-position
    social board):
      reqId            positionId (int → str; RAW — S14 join-safety)
      title            positionName
      url              job.xiaohongshu.com/social/position/{id}
      locationsText    workplace (the site's own display string)
      postedOn         publishTime (exact ISO date; never censored)
      timeType         "" — the API carries no employment type (honest
                       blank; config sets time_type "")
      departments      directionName / subDirectionName / jobType
      description      duty + qualification (from the list row itself)
    country: server-side filter — country_client=False; all rows are
    US-workplace rows by construction.
    """

    KIND = "xiaohongshu"
    _API = ("https://job.xiaohongshu.com/websiterecruit/position/"
            "pageQueryPosition")
    _HDRS = {"Content-Type": "application/json",
             "Accept": "application/json",
             "Referer": "https://job.xiaohongshu.com/social/position",
             "Origin": "https://job.xiaohongshu.com"}
    _US_WORKPLACE = "840"     # 美国 — live-observed filter value
    _PAGE = 30
    _MAX_PAGES = 60           # circuit breaker

    def __init__(self, org: str, cfg: Config):
        self.org = org  # unused (custom: grammar)
        self.cfg = cfg
        self.company = "Xiaohongshu"

    def _fetch_pages(self, workplaces: list[str]) -> list[dict]:
        """Full filtered board (all pages), cached per process."""
        key = f"custom:xiaohongshu:{'+'.join(workplaces) or 'all'}"
        now = time.monotonic()
        hit = _CACHE.get(key)
        if hit and now - hit[0] < _CACHE_TTL:
            return hit[1]
        posts: list[dict] = []
        page_num = 1
        total: Optional[int] = None
        while True:
            body = {"positionName": "", "pageNum": page_num,
                    "pageSize": self._PAGE, "recruitType": "social",
                    "workplaces": workplaces}
            d = _post_json_urllib(self._API, body, self._HDRS)
            if d.get("success") is not True:
                raise RuntimeError(
                    f"{self._API}: success={d.get('success')} "
                    f"(errorMsg={str(d.get('errorMsg'))[:120]}) — refusing "
                    f"to serve an error body as a board")
            data = d.get("data") or {}
            page = data.get("list") or []
            if not isinstance(page, list):
                raise RuntimeError(f"{self._API}: list not a list")
            if total is None:
                total = data.get("total")
                if not isinstance(total, int):
                    raise RuntimeError(
                        f"{self._API}: count missing (total="
                        f"{total!r}) — refusing ambiguous board state")
            if not page and page_num == 1:
                if total == 0:
                    break      # genuine empty (server-filtered 0)
                raise RuntimeError(
                    f"{self._API}: empty page 1 with total={total} — "
                    f"shape anomaly, nothing cached")
            posts.extend(page)
            if len(posts) >= total or len(page) < self._PAGE:
                break
            page_num += 1
            if page_num > self._MAX_PAGES:
                raise RuntimeError(f"{self._API}: pagination runaway")
        if len({str(p.get("positionId")) for p in posts}) != len(posts) \
                or len(posts) != total:
            raise RuntimeError(
                f"{self._API}: collected {len(posts)} rows but "
                f"total={total} — pagination drift, refusing short board")
        _CACHE[key] = (time.monotonic(), posts)
        return posts

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        # SERVER-side US filter (the tripcom class): workplaces=["840"].
        # A non-US country param has no taxonomy code — refuse loudly
        # (never serve US rows under a foreign filter).
        workplaces = []
        if country:
            if not workday.country_str_matches("United States", country):
                raise RuntimeError(
                    "xiaohongshu: only the United States workplace filter "
                    "is mapped (taxonomy code 840); refusing to guess a "
                    f"code for {country!r}")
            workplaces = [self._US_WORKPLACE]
        # round-2 F1 (SEV-2): the API carries NO employment-type field
        # — a time filter is unanswerable, and silently dropping every
        # row with complete=True is the mass-false-gone trap the
        # board_dump --time-type 'Full time' DEFAULT would spring.
        # Refuse loudly BEFORE the fetch (round-3 nit: no wasted call).
        if time_type:
            raise RuntimeError(
                "xiaohongshu: the API serves no employment type — a "
                f"time_type filter ({time_type!r}) is unanswerable; use "
                "--time-type '' (the s17 dump-chain driver does)")
        jobs = self._fetch_pages(workplaces)
        rows: dict[str, dict] = {}
        dupes = 0
        for job in jobs:
            rid = str(job.get("positionId") or "")
            if not rid or rid in rows:
                if rid:
                    dupes += 1
                continue
            label, iso = _posted_label(str(job.get("publishTime") or ""))
            desc = str(job.get("duty") or "")
            qual = str(job.get("qualification") or "")
            rows[rid] = {
                "reqId": rid,
                "title": str(job.get("positionName") or ""),
                "company": self.company,
                "url": (f"https://job.xiaohongshu.com/social"
                        f"/position/{rid}"),
                "externalPath": f"/social/position/{rid}",
                "locationsText": str(job.get("workplace") or ""),
                "postedOn": label,
                "timeType": "",   # no field — honest blank
                "bulletFields": [rid],
                "ats": "xiaohongshu",
                "firstPublishedIso": iso,
                "departments": _dedup_keep_order(
                    [str(job.get("directionName") or ""),
                     str(job.get("subDirectionName") or ""),
                     str(job.get("jobType") or "")]),
                "countries": ["United States"] if country else [],
                "description": (desc + "\n\n" + qual).strip(),
            }
        meta = {
            "complete": True, "total": len(jobs), "pages": 1,
            "country_client": False,   # server-side workplace filter
            "client_filtered": 0,
            "duplicate_codes": dupes,
            "ats": "xiaohongshu",
        }
        print(f"[{progress_label}] xiaohongshu: {len(rows)} rows "
              f"(server-side workplaces={workplaces}, total={len(jobs)})",
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        # round-2 F4: the same refusal as list_board — never stamp US
        # under a foreign filter (defense in depth)
        if country and not workday.country_str_matches(
                "United States", country):
            raise RuntimeError(
                "xiaohongshu: only the United States workplace filter is "
                "mapped; refusing to serve a US payload under "
                f"{country!r}")
        for job in self._fetch_pages([self._US_WORKPLACE]
                                     if country else []):
            if str(job.get("positionId")) != rid:
                continue
            label, iso = _posted_label(str(job.get("publishTime") or ""))
            desc = str(job.get("duty") or "")
            qual = str(job.get("qualification") or "")
            workplace = str(job.get("workplace") or "")
            return {
                "jobPostingInfo": {
                    "title": str(job.get("positionName") or ""),
                    "location": workplace.split("，")[0] if workplace else "",
                    "additionalLocations": workplace.split("，")[1:],
                    "jobDescription": (desc + "\n\n" + qual).strip(),
                    "timeType": "",
                    "startDate": iso or "",
                    "externalUrl": (f"https://job.xiaohongshu.com"
                                    f"/social/position/{rid}"),
                    "jobReqId": rid,
                    "postedOn": label,
                    "country": {"descriptor": "United States"}
                    if country else None,
                },
                "hiringOrganization": {"name": self.company},
                "similarJobs": [],
                "firstPublishedIso": iso,
            }
        return None


# ── paylocity (recruiting.paylocity.com public boards) ────────────────────

class PaylocityAdapter:
    """ats:paylocity:{CompanyId} — the public board hosted at
    recruiting.paylocity.com/recruiting/jobs/All/{CompanyId}.

    S18 discovery (United Imaging North America, live-pinned
    2026-09-25, 41 jobs): the whole board is SERVER-RENDERED into the
    HTML as a single JS literal:

        window.pageData = {"ModuleTitle": ..., "ModuleId": ...,
                           "Jobs": [{"JobId": 4463447,
                                     "JobTitle": "...",
                                     "LocationName": "West Coast region",
                                     "ShouldDisplayLocation": true,
                                     "PublishedDate": "2026-09-22T15:54:27-05:00",
                                     "Description": "<110-char teaser>",
                                     "IsRemote": true,
                                     "IndeedRemoteType": "2",
                                     "HiringDepartment": null,
                                     "JobLocation": {"Country": "USA", ...}}],
                           "Departments": [...], "Locations": [...]}

    Field map (the workday dialect):
      reqId            JobId
      url              https://recruiting.paylocity.com/Recruiting/Jobs/Details/{JobId}
      locationsText    LocationName (fallback JobLocation.Name)
      country          JobLocation.Country — STRUCTURED, authoritative
                       ('USA' → 'United States'); the board is
                       entity-scoped (the US subsidiary's own module),
                       so every row carries the entity's country
      timeType         NONE — paylocity list rows serve no employment
                       type → a time_type filter is REFUSED (the XHS
                       class: refuse the unanswerable, never drop-all)
      postedOn         label from PublishedDate (EXACT, ISO with TZ)
      remoteType       IsRemote/IndeedRemoteType

    The list row's Description is a 110-char TEASER — full JD (+
    Requirements) is per-id detail HTML:
    /Recruiting/Jobs/Details/{JobId} with <div class="job-listing-
    header">Description</div>/<div>... and a Requirements sibling.

    One-call complete board: the page's "N of N Job Opportunities"
    count is computed client-side FROM this array (React + Immutable
    filter over the embedded list) — no pagination endpoint observed.
    B1 guards: pageData unparseable / Jobs not a list = refuse; a
    missing Jobs key on a page that says 'Job Opportunities' = shape
    anomaly, refuse (never an empty board).
    """

    KIND = "paylocity"
    _BASE = "https://recruiting.paylocity.com"
    _TT = {}  # no employment-type field — honest blanks

    def __init__(self, org: str, cfg: Config):
        # org = the CompanyId GUID (display-name suffix optional in URL)
        self.org = org
        self.cfg = cfg

    # -- board fetch ------------------------------------------------------

    def _board_html(self) -> str:
        key = f"ats:paylocity:{self.org}:html"
        now = time.monotonic()
        hit = _CACHE.get(key)
        if hit and now - hit[0] < _CACHE_TTL:
            return hit[1]
        url = f"{self._BASE}/recruiting/jobs/All/{self.org}"
        html = fetch_text(url, cfg=self.cfg)
        if not html or "window.pageData" not in html:
            raise RuntimeError(
                f"{url}: no window.pageData — not a paylocity jobs board "
                f"(company id wrong or board dead); refusing")
        _CACHE[key] = (time.monotonic(), html)
        return html

    @staticmethod
    def _extract_page_data(html: str) -> dict:
        """window.pageData = {…}; → dict. Brace-matched, JSON-first,
        tolerant fallback for single-quoted / Python-bool literals."""
        marker = "window.pageData = "
        i = html.find(marker)
        if i < 0:
            raise RuntimeError("pageData marker missing")
        seg = html[i + len(marker):]
        depth = 0
        end = -1
        in_str = False
        esc = False
        quote = ""
        for idx, ch in enumerate(seg):
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == quote:
                    in_str = False
                continue
            if ch in "\"'":
                in_str = True
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = idx + 1
                    break
        if end < 0:
            raise RuntimeError("pageData braces unmatched")
        raw = seg[:end]
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            fixed = (raw.replace("'", '"').replace(": True", ": true")
                        .replace(": False", ": false")
                        .replace(": None", ": null"))
            return json.loads(fixed)

    def _jobs(self) -> list[dict]:
        html = self._board_html()
        d = self._extract_page_data(html)
        # S18 review P3 4: the Jobs key is the BOARD CONTRACT — absent
        # means the payload shape changed (template rename, new page
        # type). Refuse UNCONDITIONALLY: a key-less page trusted as
        # empty would cache a complete=True 0-row board (mass-gone in
        # the next diff — the B1 contract's worst case).
        if "Jobs" not in d:
            raise RuntimeError(
                "pageData.Jobs key MISSING on the board page — payload "
                "shape change (template rename / page type), refusing "
                "(never an empty board)")
        jobs = d.get("Jobs")
        if not isinstance(jobs, list):
            raise RuntimeError(
                "pageData.Jobs is not a list — shape anomaly, refusing")
        self._module_title = str(d.get("ModuleTitle") or self.org)
        return jobs

    # -- classification ---------------------------------------------------

    def _country_of(self, job: dict) -> str:
        jl = job.get("JobLocation") or {}
        if isinstance(jl, str):       # pragma: no cover — defensive
            jl = {}
        c = str(jl.get("Country") or "").strip()
        if c.upper() in ("USA", "US", "UNITED STATES"):
            return "United States"
        return c

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        if time_type:
            raise RuntimeError(
                "paylocity: the board serves no employment type — a "
                f"time_type filter ({time_type!r}) is unanswerable; use "
                "--time-type '' (the s18 dump-chain driver does)")
        jobs = self._jobs()
        rows: dict[str, dict] = {}
        dropped_country = kept_remote = 0
        for job in jobs:
            rid = str(job.get("JobId") or "")
            if not rid or rid in rows:
                continue
            c = self._country_of(job)
            remote = bool(job.get("IsRemote"))
            if geo_scope == "non_cn":
                # D-S28-2: paylocity is the STRUCTURED class —
                # JobLocation.Country + IsRemote are both real fields.
                # Keep unless mainland-China-sited AND not remote.
                if (workday.country_str_matches(c or "", "China")
                        and not remote):
                    dropped_country += 1
                    continue
                if remote and workday.country_str_matches(c or "", "China"):
                    kept_remote += 1
            elif country and not workday.country_str_matches(c, country):
                dropped_country += 1
                continue
            label, iso = _posted_label(str(job.get("PublishedDate") or ""))
            loc = str(job.get("LocationName") or "").strip()
            if not loc:
                jl = job.get("JobLocation") or {}
                if isinstance(jl, dict):
                    loc = str(jl.get("Name") or "").strip()
            remote = bool(job.get("IsRemote"))
            rows[rid] = {
                "reqId": rid,
                "title": str(job.get("JobTitle") or ""),
                "company": self._module_title,
                "url": f"{self._BASE}/Recruiting/Jobs/Details/{rid}",
                "externalPath": f"/Recruiting/Jobs/Details/{rid}",
                "locationsText": loc,
                "postedOn": label,
                "timeType": "",   # no field — honest blank
                "bulletFields": [rid],
                "ats": "paylocity",
                "firstPublishedIso": iso,
                "departments": _dedup_keep_order(
                    [str(job.get("HiringDepartment") or "")]),
                "countries": [c] if c else [],
                "remoteType": "Remote" if remote else "",
                "description": str(job.get("Description") or "").strip(),
            }
        meta = {
            "complete": True, "total": len(jobs), "pages": 1,
            # country classification happens IN list_board from the
            # STRUCTURED JobLocation.Country (ashby-class: the listing
            # IS the {country} population — no detail-based
            # countryfilter phase needed; board_dump's country_client
            # flag means 'unfiltered global board', which this is NOT)
            "country_client": False,
            "client_filtered": dropped_country,
            "client_filtered_country": dropped_country,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "",
            "ats": "paylocity",
        }
        print(f"[{progress_label}] paylocity:{self.org}: {len(rows)} rows"
              + (f" ({dropped_country} out-of-scope dropped client-side; "
                 f"{kept_remote} remote-CN kept)"
                 if geo_scope else
                 f" ({dropped_country} non-{country} dropped client-side)"
                 if country else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    # -- detail -----------------------------------------------------------

    @staticmethod
    def _section_html(html: str, header: str) -> str:
        """Inner HTML of the <div> following the
        <div class="job-listing-header">{header}</div> marker.
        S18 review SEV-3 3: DIV-DEPTH BALANCED — the paylocity section
        body may nest <div>s (a JD with a nested layout div would be
        silently truncated by a naive non-greedy (.*?)</div>); walk to
        the closing tag at depth 0."""
        m = re.search(
            r'job-listing-header">\s*' + re.escape(header)
            + r'\s*</div>\s*<div([^>]*)>',
            html, re.S)
        if not m:
            return ""
        body_start = m.end()
        depth = 1
        i = body_start
        token = re.compile(r'<(/?)div\b[^>]*>', re.I)
        for t in token.finditer(html, body_start):
            depth += -1 if t.group(1) else 1
            if depth == 0:
                return html[body_start:t.start()].strip()
        # no balanced close found — fall back to the next </div>
        # (better a truncated body than an unbounded one)
        nxt = html.find("</div>", body_start)
        return html[body_start:nxt].strip() if nxt >= 0 else ""

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        if time_type:
            raise RuntimeError(
                "paylocity: no employment type on the board — a "
                f"time_type filter ({time_type!r}) is unanswerable")
        rid = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        job = None
        for j in self._jobs():
            if str(j.get("JobId")) == rid:
                job = j
                break
        if job is None:
            return None
        url = f"{self._BASE}/Recruiting/Jobs/Details/{rid}"
        html = fetch_text(url, cfg=self.cfg)
        desc_html = self._section_html(html, "Description")
        req_html = self._section_html(html, "Requirements")
        c = self._country_of(job)
        label, iso = _posted_label(str(job.get("PublishedDate") or ""))
        title = str(job.get("JobTitle") or "")
        tmatch = re.search(
            r'job-preview-title[^>]*>\s*<span>(.*?)</span>', html, re.S)
        if tmatch:
            title = unescape(tmatch.group(1)).strip() or title
        loc_line = ""
        lmatch = re.search(
            r'preview-location">\s*(.*?)</div>', html, re.S)
        if lmatch:
            loc_line = unescape(
                re.sub(r"<[^>]+>", " ", lmatch.group(1)))
            loc_line = re.sub(r"\s+", " ", loc_line).strip(" •")
        return {
            "jobPostingInfo": {
                "title": title,
                "location": loc_line or (job.get("LocationName") or ""),
                "additionalLocations": [],
                "jobDescription": (desc_html + "\n\n" + req_html).strip(),
                "timeType": "",
                "startDate": iso or "",
                "externalUrl": url,
                "jobReqId": rid,
                "postedOn": label,
                "country": ({"descriptor": c} if c and country else None),
            },
            "hiringOrganization": {"name": self._module_title},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }

def _plain_loc_in_country(loc: str, country: Optional[str]) -> bool:
    """A bare location string ('Auburn Hills, MI' / 'Ramos Arizpe,
    Coahuila de Zaragoza, Mexico') → in-country? Rungs mirror the S15
    greenhouse ladder minus the office channel (JazzHR serves no
    offices): (1) an explicit country phrase in any comma-segment,
    (2) the US state-token fallback — CASE-SENSITIVE 2-letter codes
    (the S20 'Remote in Europe'/'in'=Indiana lesson, pinned)."""
    if not country:
        return True
    if not isinstance(loc, str) or not loc.strip():
        return False
    segs = [s.strip() for s in loc.split(",") if s.strip()]
    for seg in segs:
        if workday.country_str_matches(seg, country):
            return True
    if (country or "").strip().lower() in workday._US_COUNTRY_NAMES:
        for seg in segs:
            for tok in seg.split():
                t = tok.strip(",()")
                if len(t) > 2:
                    if t.lower() in workday._US_STATE_TOKENS:
                        return True
                elif t.isupper() and t.lower() in \
                        workday._US_STATE_TOKENS:
                    return True
    return False


# ── adp workforcenow (mascsr public career-center REST) ────────────────────

class ADPWorkforceNowAdapter:
    """ats:adp:{cid} — the PUBLIC REST surface behind every
    workforcenow.adp.com/mascsr recruitment.html board.

    S21 discovery (Fuyao Glass America, live-pinned 2026-09-27, 180
    openings). The SPA (mdfLoader → recruitment.{hash}.js) resolves its
    API through a RAAS url-map: public access point
    /mascsr/default/careercenter/public + /events/staffing + the
    mapped path — so the list endpoint is

      GET .../events/staffing/v1/job-requisitions
              ?cid={cid}&lang=en_US&locale=en_US
              &$skip={s}&$top=20&userQuery=

    and the detail is the same path + /{itemID}. VERIFIED minimal: the
    cid ALONE authenticates (ccId/client/timeStamp all optional); $top
    is server-capped at 20. PAGINATION QUIRK (pinned live): page 0
    returns 19 rows while meta.startSequence advances 20-per-page —
    the walk MUST advance skip = startSequence + len(rows), and one
    itemID DUPLICATES across the page boundary (dedup, flagged).

    Row map (workday dialect):
      reqId            itemID
      title            requisitionTitle
      timeType         workLevelCode.shortName — STRUCTURED
                       ('Full Time'→Full time, 'Part Time'→Part time,
                       'Intern'→Internship; None → honest blank)
      postedOn         _posted_label(postDate) — ISO w/ TZ, exact
      locationsText    requisitionLocations[].nameCode.shortName
                       ('Moraine, OH, US' — city, state, ISO country)
      countries        trailing ISO segment ('US'→United States)
      url              getShareUrl shape (pinned from the bundle):
                       .../recruitment.html?cid=..&ccId=19000101_000001
                       &jobId={itemID}&lang=en_US

    Detail: requisitionDescription = the FULL HTML job description;
    B1 guards (not JSON / missing jobRequisitions / missing meta /
    > 40 pages) refuse — never an empty board.
    """

    KIND = "adp"
    _API = ("https://workforcenow.adp.com/mascsr/default/"
            "careercenter/public/events/staffing/v1/job-requisitions")
    _BOARD = ("https://workforcenow.adp.com/mascsr/default/mdf/"
              "recruitment/recruitment.html")
    _TT = {"full time": "Full time", "full-time": "Full time",
           "part time": "Part time", "part-time": "Part time",
           "intern": "Internship", "internship": "Internship",
           "temporary": "Temporary", "contract": "Contract"}
    _COUNTRY = {"US": "United States", "MX": "Mexico", "CN": "China",
                "CA": "Canada", "GB": "United Kingdom", "DE": "Germany",
                "JP": "Japan", "SG": "Singapore", "IN": "India"}

    def __init__(self, org: str, cfg: Config):
        # org = the board's cid GUID (the ?cid= query param)
        self.org = org
        self.cfg = cfg

    # -- list ------------------------------------------------------------

    def _pages(self):
        """Generate every list page. Advance rule is the pinned quirk:
        skip = startSequence + len(rows)."""
        seen: set[str] = set()
        dup = 0
        skip = 0
        pages = 0
        total = None
        while pages < 40:
            url = (f"{self._API}?cid={self.org}&lang=en_US"
                   f"&locale=en_US&$skip={skip}&$top=20&userQuery=")
            d = fetch_json(url, cfg=self.cfg)
            if not isinstance(d, dict) or "jobRequisitions" not in d \
                    or "meta" not in d:
                raise RuntimeError(
                    f"adp:{self.org}: unexpected list payload "
                    f"(no jobRequisitions/meta) — board dead or shape "
                    f"changed; refusing")
            m = d["meta"]
            total = int(m.get("totalNumber") or 0)
            rows = d["jobRequisitions"] or []
            if not rows:
                break
            for r in rows:
                rid = str(r.get("itemID") or "")
                if not rid:
                    continue
                if rid in seen:
                    dup += 1        # the pinned page-boundary duplicate
                    continue
                seen.add(rid)
                yield r
            pages += 1
            seq = int(m.get("startSequence") or skip)
            skip = seq + len(rows)
            if total and skip >= total:
                break
        self._dup_count = dup
        self._total = total

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped_country = dropped_tt = kept_remote = 0
        for job in self._pages():
            rid = str(job.get("itemID") or "")
            tt = self._time_type(job)
            if time_type and tt and tt.lower() != time_type.lower():
                dropped_tt += 1
                continue
            c = self._country_of(job)
            locs = [str((L.get("nameCode") or {}).get("shortName") or
                        "").strip()
                    for L in job.get("requisitionLocations") or []]
            locs = [x for x in locs if x]
            if geo_scope == "non_cn":
                # D-S28-2: ADP locations are 'Moraine, OH, US'-shaped —
                # _country_of returns the mapped trailing code. Keep
                # unless mainland-China-sited AND not remote (blank
                # country stays — unclassified ≠ foreign, the P0-3
                # convention).
                remote = any("remote" in l.lower() for l in locs)
                if (workday.country_str_matches(c or "", "China")
                        and not remote):
                    dropped_country += 1
                    continue
                if remote and workday.country_str_matches(c or "", "China"):
                    kept_remote += 1
            elif country and not workday.country_str_matches(c, country):
                dropped_country += 1
                continue
            label, iso = _posted_label(str(job.get("postDate") or ""))
            rows[rid] = {
                "reqId": rid,
                "title": str(job.get("requisitionTitle") or ""),
                "company": "",   # config company is the authority
                "url": (f"{self._BOARD}?cid={self.org}"
                        f"&ccId=19000101_000001&jobId={rid}&lang=en_US"),
                "externalPath": f"/{rid}",
                "locationsText": "; ".join(locs),
                "postedOn": label,
                "timeType": tt,
                "bulletFields": [rid, str(job.get("clientRequisitionID")
                                          or "")],
                "ats": "adp",
                "firstPublishedIso": iso,
                "departments": [],
                "countries": [c] if c else [],
                "remoteType": "Remote" if (
                    geo_scope == "non_cn" and remote
                    and workday.country_str_matches(c or "", "China")) else "",
            }
        meta = {
            "complete": True,
            "total": self._total if hasattr(self, "_total") else len(rows),
            "pages": getattr(self, "_pages_walked", 0) or None,
            "country_client": False,
            "client_filtered": dropped_country + dropped_tt,
            "client_filtered_country": dropped_country,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "",
            "ats": "adp",
            "duplicate_itemids": getattr(self, "_dup_count", 0),
        }
        print(f"[{progress_label}] adp:{self.org}: {len(rows)} rows"
              + (f" of {meta['total']} listed"
                 + (f" (+{meta['duplicate_itemids']} page-boundary dup)"
                    if meta["duplicate_itemids"] else ""))
              + (f" ({dropped_country} out-of-scope + {dropped_tt} "
                 f"non-{time_type} dropped client-side; "
                 f"{kept_remote} remote-CN kept)"
                 if geo_scope or time_type else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    # -- helpers ----------------------------------------------------------

    def _time_type(self, job: dict) -> str:
        raw = str(((job.get("workLevelCode") or {}).get("shortName"))
                  or "").strip()
        return self._TT.get(raw.lower(), raw) if raw else ""

    def _country_of(self, job: dict) -> str:
        locs = job.get("requisitionLocations") or []
        for L in locs:
            name = str((L.get("nameCode") or {}).get("shortName")
                       or "").strip()
            if not name:
                continue
            seg = [x.strip() for x in name.split(",")]
            code = seg[-1] if seg else ""
            if len(code) == 2 and code.isalpha():
                return self._COUNTRY.get(code.upper(), code)
        return ""

    # -- detail -----------------------------------------------------------

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        url = (f"{self._API}/{rid}?cid={self.org}&lang=en_US"
               f"&locale=en_US")
        d = fetch_json(url, cfg=self.cfg)
        if not isinstance(d, dict) or not d.get("itemID"):
            return None
        job = d
        tt = self._time_type(job)
        c = self._country_of(job)
        label, iso = _posted_label(str(job.get("postDate") or ""))
        locs = [str((L.get("nameCode") or {}).get("shortName") or
                    "").strip()
                for L in job.get("requisitionLocations") or []]
        locs = [x for x in locs if x]
        return {
            "jobPostingInfo": {
                "title": str(job.get("requisitionTitle") or ""),
                "location": locs[0] if locs else "",
                "additionalLocations": locs[1:],
                "jobDescription": str(job.get("requisitionDescription")
                                      or ""),
                "timeType": tt,
                "startDate": iso or "",
                "externalUrl": (f"{self._BOARD}?cid={self.org}"
                                f"&ccId=19000101_000001&jobId={rid}"
                                f"&lang=en_US"),
                "jobReqId": rid,
                "postedOn": label,
                "country": ({"descriptor": c} if c else None),
            },
            "hiringOrganization": {"name": ""},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }

# ── jazzhr (applytojob.com public boards) ─────────────────────────────────

class JazzHRAdapter:
    """ats:jazzhr:{slug} — the server-rendered public board at
    {slug}.applytojob.com (one-call complete — all jobs on the first
    page; no pagination endpoint observed on 172-job foxconnassemblyllc).

    S21 discovery (Sanhua International 34 jobs + Foxconn Industrial
    Internet / FII 172 jobs, live-pinned 2026-09-27). List rows:

        <li class="list-group-item">
          <h3 class='list-group-item-heading'>
            <a href="https://{slug}.applytojob.com/apply/{jobId}/{slug}">
              {title}</a></h3>
          <ul class='list-inline list-group-item-text'>
            <li><i class='fa fa-map-marker'></i>{location}</li>
            <li><i class='fa fa-sitemap'></i>{department}</li>

    Field map (workday dialect):
      reqId            {jobId} from the apply-URL path (stable)
      title            the anchor text
      locationsText    fa-map-marker li
      departments      fa-sitemap li
      timeType         NONE in the list — honest blank; the DETAIL's
                       JSON-LD employmentType fills it at detail time
      postedOn         detail JSON-LD datePosted (list serves none)

    Country: the S15 ladder minus the office channel — rung 1 explicit
    country phrase in a comma-segment ('…, Mexico'), rung 3 US
    state-token ('Auburn Hills, MI', bare 'NC' — CASE-sensitive codes).

    Detail: the /apply/{jobId}/ page carries a FULL JSON-LD
    JobPosting (title / datePosted / employmentType / description /
    jobLocation.address[locality|region] / hiringOrganization.name =
    the board's SELF-NAME / validThrough). B1: a 200 page whose HTML
    has neither list-group items nor a 'no jobs' marker = shape
    anomaly → refuse (never a silently-empty complete board).
    """

    KIND = "jazzhr"
    _TT_JSONLD = {"full_time": "Full time", "full-time": "Full time",
                  "part_time": "Part time", "part-time": "Part time",
                  "contract": "Contract", "internship": "Internship",
                  "temporary": "Temporary", "contractor": "Contract"}

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    # -- board fetch ------------------------------------------------------

    def _board_html(self) -> str:
        url = f"https://{self.org}.applytojob.com"
        html = _fetch_text_cached(url, f"ats:jazzhr:{self.org}", self.cfg)
        if not html or len(html) < 500:
            raise RuntimeError(
                f"{url}: empty/short body — board dead; refusing")
        return html

    @staticmethod
    def _parse_jobs(html: str) -> list[dict]:
        """One job per <li class="list-group-item"> — but the job li
        NESTS attr <li>s (map-marker/sitemap), so a non-greedy …</li>
        block ends at the FIRST nested close and silently loses the
        department. Split on the OPENERS instead: block = opener →
        next opener (or </ul>)."""
        jobs = []
        seen = set()
        opener = re.compile(
            r"""<li\s+class=['"]list-group-item['"]>""")
        hits = list(opener.finditer(html))
        for i, m in enumerate(hits):
            end = hits[i + 1].start() if i + 1 < len(hits) else \
                html.find("</ul>", m.end())
            if end < 0:
                end = len(html)
            block = html[m.end():end]
            a = re.search(
                r"""href=['"](https?://[^'"]+/apply/([A-Za-z0-9]+)/[^'"]*)['"][^>]*>\s*(.*?)\s*</a>""",
                block, re.S)
            if not a:
                continue
            url, jid, title = a.group(1), a.group(2), \
                re.sub(r"<[^>]+>", "", a.group(3)).strip()
            if jid in seen or not title:
                continue
            seen.add(jid)
            loc = ""
            dept = ""
            lm = re.search(
                r"""fa-map-marker['"]?\s*></i>([^<]+)""", block)
            if lm:
                loc = lm.group(1).strip()
            dm = re.search(r"""fa-sitemap['"]?\s*></i>([^<]+)""", block)
            if dm:
                dept = dm.group(1).strip()
            jobs.append({"reqId": jid, "title": title, "url": url,
                         "location": loc, "department": dept})
        return jobs

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        if time_type:
            raise RuntimeError(
                "jazzhr: the board LIST serves no employment type (it "
                "lives in the detail JSON-LD) — a time_type filter "
                f"({time_type!r}) is unanswerable at list time; use "
                "--time-type '' (the s19 driver does; the detail phase "
                "fills timeType)")
        html = self._board_html()
        jobs = self._parse_jobs(html)
        has_openings_heading = "Current Openings" in html
        if not jobs and not has_openings_heading:
            raise RuntimeError(
                f"jazzhr:{self.org}: 200 but no list-group items and no "
                f"openings heading — shape anomaly; refusing")
        rows: dict[str, dict] = {}
        dropped_country = 0
        for job in jobs:
            rid = job["reqId"]
            loc = job["location"]
            if country and not _plain_loc_in_country(loc, country):
                dropped_country += 1
                continue
            rows[rid] = {
                "reqId": rid,
                "title": job["title"],
                "company": "",
                "url": job["url"],
                "externalPath": f"/{rid}",
                "locationsText": loc,
                "postedOn": "",       # list serves none — detail fills
                "timeType": "",       # honest blank (detail JSON-LD)
                "bulletFields": [rid],
                "ats": "jazzhr",
                "firstPublishedIso": "",
                "departments": [job["department"]] if job["department"] else [],
                "countries": [],
                "remoteType": "",
            }
        meta = {
            "complete": True, "total": len(jobs), "pages": 1,
            "country_client": False,
            "client_filtered": dropped_country,
            "ats": "jazzhr",
        }
        print(f"[{progress_label}] jazzhr:{self.org}: {len(rows)} rows"
              + (f" of {len(jobs)} listed"
                 if len(rows) != len(jobs) else "")
              + (f" ({dropped_country} non-{country} dropped "
                 f"client-side)" if dropped_country else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    # -- detail -----------------------------------------------------------

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        # resolve URL from the cached list (the apply-URL's title slug
        # is not derivable from the id alone)
        html = self._board_html()
        url = None
        for job in self._parse_jobs(html):
            if job["reqId"] == rid:
                url = job["url"]
                break
        if not url:
            return None
        page = _fetch_text_cached(url, f"ats:jazzhr:{self.org}", self.cfg)
        ld = None
        for m in re.finditer(
                r'<script type="application/ld\+json">\s*(.*?)'
                r"\s*</script>", page, re.S):
            try:
                d = json.loads(m.group(1))
            except json.JSONDecodeError:
                continue
            if isinstance(d, dict) and d.get("@type") == "JobPosting":
                ld = d
                break
        if ld is None:
            # FALLBACK (pinned live: 4/9 sanhua rows — older postings
            # serve only the Organization ld+json): the page title is
            # '{job} - {org} - Career Page' and the FULL JD sits in
            # the #job-description div (balanced-depth walk — the body
            # nests <div>s; a naive first-</div> match truncates).
            return self._detail_from_html(page, url, rid)
        tt_raw = str(ld.get("employmentType") or "").strip()
        tt = self._TT_JSONLD.get(tt_raw.lower(), tt_raw) if tt_raw else ""
        loc = ld.get("jobLocation") or {}
        addr = (loc or {}).get("address") or {}
        loc_text = ", ".join(
            x for x in [str(addr.get("addressLocality") or ""),
                        str(addr.get("addressRegion") or "")] if x)
        org = (ld.get("hiringOrganization") or {}).get("name") or ""
        posted_iso = str(ld.get("datePosted") or "")
        label, iso = _posted_label(posted_iso)
        return {
            "jobPostingInfo": {
                "title": str(ld.get("title") or ""),
                "location": loc_text,
                "additionalLocations": [],
                "jobDescription": str(ld.get("description") or ""),
                "timeType": tt,
                "startDate": iso or "",
                "externalUrl": str(ld.get("url") or url),
                "jobReqId": str(ld.get("uniqueJobCode") or rid),
                "postedOn": label,
                "country": ({"descriptor": "United States"}
                            if _plain_loc_in_country(loc_text,
                                                     "United States")
                            else None),
                "validThrough": str(ld.get("validThrough") or ""),
            },
            "hiringOrganization": {"name": org},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }

    @staticmethod
    def _div_inner(html: str, marker_re: str) -> str:
        """Inner HTML of the <div> whose opening tag matches marker_re —
        DIV-DEPTH balanced (a nested layout div must not truncate the
        body — the paylocity _section_html lesson)."""
        m = re.search(marker_re, html)
        if not m:
            return ""
        start = m.end()
        depth = 1
        i = start
        token = re.compile(r"<(/?)div\b[^>]*>", re.I)
        for t in token.finditer(html, start):
            depth += -1 if t.group(1) else 1
            if depth == 0:
                return html[start:t.start()].strip()
        nxt = html.find("</div>", start)
        return html[start:nxt].strip() if nxt >= 0 else ""

    def _detail_from_html(self, page: str, url: str,
                          rid: str) -> Optional[dict]:
        """No-JobPosting-JSON-LD fallback: page <title> carries
        '{job} - {org} - Career Page'; the JD = #job-description div."""
        tm = re.search(r"<title>([^<]{0,200})</title>", page, re.I)
        title = org = ""
        if tm:
            parts = [" ".join(p.split()) for p in tm.group(1).split(" - ")]
            parts = [p for p in parts if p]
            if parts:
                title = parts[0]
                org = parts[1] if len(parts) > 2 else ""
        desc = self._div_inner(
            page, r'<div[^>]*id="job-description"[^>]*>')
        if not title and not desc:
            return None
        # location from the job-header attributes (fa-map-marker)
        loc = ""
        hm = re.search(
            r"""fa-map-marker['"]?\s*></i>([^<]+)""", page)
        if hm:
            loc = hm.group(1).strip()
        return {
            "jobPostingInfo": {
                "title": title,
                "location": loc,
                "additionalLocations": [],
                "jobDescription": desc,
                "timeType": "",          # honest — page serves none
                "startDate": "",
                "externalUrl": url,
                "jobReqId": rid,
                "postedOn": "",          # honest — page serves none
                "country": ({"descriptor": "United States"}
                            if _plain_loc_in_country(loc,
                                                     "United States")
                            else None),
                "validThrough": "",
            },
            "hiringOrganization": {"name": org},
            "similarJobs": [],
            "firstPublishedIso": "",
        }


# ── teamtailor ({slug}.teamtailor.com JSON feed) ───────────────────────────

class TeamtailorAdapter:
    """ats:teamtailor:{slug} — the JSON-Feed endpoint every Teamtailor
    careersite serves at {slug}.teamtailor.com/jobs.json.

    S21 discovery (Cainiao, live-pinned 2026-09-27: 48 jobs, 5 US).
    ONE CALL carries the complete board INCLUDING full JDs:

      {version: jsonfeed-1.1, items: [{
         title, url, date_published (ISO w/ TZ),
         content_html (the FULL JD),
         _jobposting: {          # schema.org JobPosting
           title, description, datePosted,
           hiringOrganization: {name: 'Cainiao'},   # the SELF-NAME
           jobLocation: [{address: {addressLocality,
                                    addressRegion,
                                    addressCountry: 'US'}}],
           identifier: {value: 8326489}}}]}

    Field map (workday dialect):
      reqId            identifier.value (fallback: the /jobs/{id}- URL)
      timeType         NONE served — honest blank
      postedOn         date_published (EXACT, ISO with TZ)
      countries        addressCountry ISO codes ('US' → United States;
                       unmapped 2-letter codes pass through, never
                       blank-claimed) — multi-location rows take the SET
      locationsText    locality + region, '; '-joined

    Detail: served from the SAME feed (description == content_html) —
    detail_payload re-reads the cached feed, zero extra network. B1:
    non-dict / items not a list / missing url → refuse.
    """

    KIND = "teamtailor"
    _TT = {}  # no employment-type field — honest blanks

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    def _feed(self) -> dict:
        url = f"https://{self.org}.teamtailor.com/jobs.json"
        d = fetch_json(url, cfg=self.cfg)
        if not isinstance(d, dict) or not isinstance(d.get("items"),
                                                     list):
            raise RuntimeError(
                f"teamtailor:{self.org}: {url} is not a JSON feed "
                f"(no items list) — board dead or shape changed; "
                f"refusing")
        return d

    @staticmethod
    def _rid(item: dict) -> str:
        jp = item.get("_jobposting") or {}
        ident = jp.get("identifier") or {}
        if ident.get("value") is not None:
            return str(ident["value"])
        u = str(item.get("url") or "")
        m = re.search(r"/jobs/(\d+)", u)
        return m.group(1) if m else ""

    @staticmethod
    def _locations(item: dict) -> list[dict]:
        jp = item.get("_jobposting") or {}
        locs = jp.get("jobLocation") or []
        if isinstance(locs, dict):
            locs = [locs]
        return [x for x in locs if isinstance(x, dict)]

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        if time_type:
            raise RuntimeError(
                "teamtailor: the feed serves no employment type — a "
                f"time_type filter ({time_type!r}) is unanswerable; "
                "use --time-type '' (the s19 driver does)")
        feed = self._feed()
        rows: dict[str, dict] = {}
        dropped_country = 0
        dropped_geo = 0
        for item in feed["items"]:
            if not item.get("url"):
                continue          # B1-adjacent: an item with no URL
            rid = self._rid(item)
            if not rid or rid in rows:
                continue
            locs = self._locations(item)
            countries = []
            loc_texts = []
            for L in locs:
                a = L.get("address") or {}
                code = str(a.get("addressCountry") or "").strip()
                if code:
                    countries.append(
                        ADPWorkforceNowAdapter._COUNTRY.get(
                            code.upper(), code.upper()))
                seg = [str(a.get("addressLocality") or ""),
                       str(a.get("addressRegion") or "")]
                seg = [s for s in seg if s and "United States" not in s]
                if seg:
                    loc_texts.append(", ".join(seg))
            countries = _dedup_keep_order(countries)
            if geo_scope == "non_cn":
                # S30 (the polestar wire): structured addressCountry is
                # authoritative; remote tokens kept (the S27-2 contract)
                loc_blob = "; ".join(loc_texts)
                is_remote = "remote" in (
                    loc_blob + " " + str(item.get("title") or "")).lower()
                cn_sited = any(
                    workday.country_str_matches(c, "china")
                    for c in countries) or _text_is_cn_sited(loc_blob)
                if cn_sited and not is_remote:
                    dropped_geo += 1
                    continue
            elif country:
                if not any(workday.country_str_matches(c, country)
                           for c in countries):
                    dropped_country += 1
                    continue
            label, iso = _posted_label(str(item.get("date_published")
                                           or ""))
            rows[rid] = {
                "reqId": rid,
                "title": str(item.get("title") or ""),
                "company": "",
                "url": str(item.get("url")),
                "externalPath": f"/{rid}",
                "locationsText": "; ".join(_dedup_keep_order(
                    loc_texts)),
                "postedOn": label,
                "timeType": "",   # honest — feed serves none
                "bulletFields": [rid],
                "ats": "teamtailor",
                "firstPublishedIso": iso,
                "departments": [],
                "countries": countries,
                "remoteType": (
                    "remote" if "remote" in (
                        "; ".join(loc_texts) + " "
                        + str(item.get("title") or "")).lower()
                    else ""),
            }
        meta = {
            "complete": True, "total": len(feed["items"]), "pages": 1,
            "country_client": False,
            "client_filtered": dropped_country + dropped_geo,
            "geo_scope": geo_scope or "",
            "ats": "teamtailor",
        }
        print(f"[{progress_label}] teamtailor:{self.org}: "
              f"{len(rows)} rows of {meta['total']} listed"
              + (f" ({dropped_country} non-{country} dropped "
                 f"client-side)" if dropped_country else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        feed = self._feed()
        for item in feed["items"]:
            if self._rid(item) != rid:
                continue
            jp = item.get("_jobposting") or {}
            locs = self._locations(item)
            loc_texts = []
            countries = []
            for L in locs:
                a = L.get("address") or {}
                code = str(a.get("addressCountry") or "").strip()
                if code:
                    countries.append(ADPWorkforceNowAdapter._COUNTRY.get(
                        code.upper(), code.upper()))
                seg = [str(a.get("addressLocality") or ""),
                       str(a.get("addressRegion") or "")]
                seg = [s for s in seg if s and "United States" not in s]
                if seg:
                    loc_texts.append(", ".join(seg))
            label, iso = _posted_label(str(item.get("date_published")
                                           or ""))
            org = (jp.get("hiringOrganization") or {}).get("name") or ""
            desc = str(item.get("content_html")
                       or jp.get("description") or "")
            return {
                "jobPostingInfo": {
                    "title": str(item.get("title") or ""),
                    "location": loc_texts[0] if loc_texts else "",
                    "additionalLocations": loc_texts[1:],
                    "jobDescription": desc,
                    "timeType": "",     # honest — feed serves none
                    "startDate": iso or "",
                    "externalUrl": str(item.get("url") or ""),
                    "jobReqId": rid,
                    "postedOn": label,
                    "country": ({"descriptor": countries[0]}
                                if countries else None),
                },
                "hiringOrganization": {"name": org},
                "similarJobs": [],
                "firstPublishedIso": iso,
            }
        return None

# ── radancy (tpt portal: SearchJobs pagination + JobDetail articles) ───────

class RadancyAdapter:
    """ats:radancy:{host} — the Radancy/TPT portal (jobs.{company}.com).

    S21 discovery (Lenovo jobs.lenovo.com, live-pinned 2026-09-27:
    1,010 global jobs, 255 matching 'United States'). List pages are
    SERVER-RENDERED at

      /en_US/careers/SearchJobs/?jobRecordsPerPage=10&jobOffset={n}
                                    [&search={term}]

    (jobRecordsPerPage is server-capped at 10; jobOffset advances
    cleanly). The free-text search param hits the LOCATION index —
    'United States' is a server-side prefilter (verified: all rows US;
    the client ladder still re-verifies each row loudly).

    Card map: the JobDetail/{Title-Slug}/{id} anchor (reqId = the URL
    id), span.paragraph = department, the article__header__text__subtitle
    spans = location then 'Req #: WD…' (Lenovo's own requisition id →
    bulletFields).

    Detail (JobDetail/{slug}/{id}): STRUCTURED field labels —
    Country/Region, State, City, Date ('Saturday, September 26, 2026'),
    Working time ('Full-time' — _TT-normalized) — plus the 'Description
    and Requirements' article's field__value HTML as the full JD. B1:
    a 200 page with no JobDetail cards and no empty-marker → refuse.
    """

    KIND = "radancy"
    _TT = {"full-time": "Full time", "full time": "Full time",
           "part-time": "Part time", "part time": "Part time",
           "contract": "Contract", "internship": "Internship",
           "temporary": "Temporary"}

    def __init__(self, org: str, cfg: Config):
        # org = the portal HOST (e.g. 'jobs.lenovo.com')
        self.org = org
        self.cfg = cfg

    @property
    def _base(self) -> str:
        return f"https://{self.org}"

    # -- list ------------------------------------------------------------

    def _search_page(self, offset: int, search: Optional[str]) -> str:
        q = f"{self._base}/en_US/careers/SearchJobs/"
        q += f"?jobRecordsPerPage=10&jobOffset={offset}"
        if search:
            from urllib.parse import quote
            q += f"&search={quote(search)}"
        return _fetch_text_cached(q, f"ats:radancy:{self.org}", self.cfg)

    @staticmethod
    def _parse_cards(html: str) -> list[dict]:
        cards = []
        seen = set()
        for m in re.finditer(
                r'href="([^"]*JobDetail/([A-Za-z0-9-]+)/(\d+))"',
                html):
            url, slug, jid = m.group(1), m.group(2), m.group(3)
            if jid in seen:
                continue
            seen.add(jid)
            # the card block around this link: title anchor text,
            # department, location, Req #
            i = m.start()
            block = html[i:html.find("</article>", i)]
            block = block[:6000] if len(block) > 6000 else block
            tm = re.search(
                r'JobDetail/[A-Za-z0-9-]+/\d+"[^>]*>\s*(.*?)\s*</a>',
                block, re.S)
            title = re.sub(r"<[^>]+>", "", tm.group(1)).strip() \
                if tm else ""
            dm = re.search(
                r'<span class="paragraph">\s*(.*?)\s*</span>', block, re.S)
            dept = re.sub(r"<[^>]+>", "", dm.group(1)).strip() \
                if dm else ""
            lm = re.search(
                r'article__header__text__subtitle">\s*<span>\s*(.*?)'
                r"\s*</span>", block, re.S)
            loc = re.sub(r"<[^>]+>", "", lm.group(1)).strip() \
                if lm else ""
            rm = re.search(r"Req #:?\s*([A-Z0-9]+)", block)
            req = rm.group(1) if rm else ""
            cards.append({"reqId": jid, "title": title, "url": url,
                          "department": dept, "location": loc,
                          "reqNo": req})
        return cards

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        if time_type:
            raise RuntimeError(
                "radancy: the list serves no employment type (it lives "
                "in the detail's 'Working time' field) — a time_type "
                f"filter ({time_type!r}) is unanswerable at list time; "
                "use --time-type '' (the s19 driver does)")
        # server-side location prefilter for the US case (the search
        # param hits the location index); other countries walk unfiltered
        search = None
        if (country or "").strip().lower() in workday._US_COUNTRY_NAMES:
            search = "United States"
        rows: dict[str, dict] = {}
        dropped_country = 0
        offset = 0
        pages = 0
        total_cards = 0
        while pages < 150:
            html = self._search_page(offset, search)
            if len(html) < 500:
                raise RuntimeError(
                    f"radancy:{self.org}: short/empty search page at "
                    f"offset {offset} — refusing")
            cards = self._parse_cards(html)
            if not cards:
                break
            for c in cards:
                if country and not _plain_loc_in_country(
                        c["location"], country):
                    dropped_country += 1
                    continue
                rows[c["reqId"]] = {
                    "reqId": c["reqId"],
                    "title": c["title"],
                    "company": "",
                    "url": c["url"] if c["url"].startswith("http")
                           else f"{self._base}{c['url']}",
                    "externalPath": f"/{c['reqId']}",
                    "locationsText": c["location"],
                    "postedOn": "",      # honest — detail fills
                    "timeType": "",      # honest — detail fills
                    "bulletFields": [x for x in (c["reqId"], c["reqNo"])
                                     if x],
                    "ats": "radancy",
                    "firstPublishedIso": "",
                    "departments": [c["department"]] if c["department"] else [],
                    "countries": [],
                    "remoteType": "",
                }
            total_cards += len(cards)
            pages += 1
            offset += len(cards)
            if pages % 5 == 0:
                print(f"[{progress_label}] radancy:{self.org} "
                      f"page {pages}: {len(rows)} rows kept "
                      f"({dropped_country} dropped)", file=sys.stderr,
                      flush=True)
        meta = {
            "complete": True, "total": total_cards, "pages": pages,
            "country_client": False,
            "client_filtered": dropped_country,
            "ats": "radancy",
            "server_prefilter": search,
        }
        print(f"[{progress_label}] radancy:{self.org}: {len(rows)} rows"
              + (f" of {total_cards} cards"
                 + (f" (server search={search!r})"
                    if search else ""))
              + (f" ({dropped_country} non-{country} dropped "
                 f"client-side)" if dropped_country else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    # -- detail -----------------------------------------------------------

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        # resolve the URL from the list (the title slug is not derivable)
        rows, _ = self.list_board(country=country)
        row = rows.get(rid)
        if not row:
            return None
        url = row["url"]
        page = _fetch_text_cached(url, f"ats:radancy:{self.org}", self.cfg)
        if len(page) < 500 or "JobDetail" not in url:
            return None
        # structured fields: label → value pairs
        fields: dict[str, str] = {}
        for m in re.finditer(
                r'article__content__view__field__label">\s*([^<]{2,40})'
                r'\s*</div>\s*'
                r'<div class="article__content__view__field__value">\s*'
                r'(.*?)\s*</div>', page, re.S):
            label = m.group(1).strip().rstrip(":")
            value = re.sub(r"<[^>]+>", " ", m.group(2))
            value = " ".join(value.split())
            fields[label] = value
        country_field = fields.get("Country/Region", "")
        state = fields.get("State", "")
        city = fields.get("City", "")
        loc_parts = [p for p in (city, state, country_field) if p]
        loc_text = ", ".join(loc_parts)
        tt_raw = fields.get("Working time", "")
        tt = self._TT.get(tt_raw.lower(), tt_raw) if tt_raw else ""
        date_raw = fields.get("Date", "")
        iso = ""
        if date_raw:
            try:
                dt = datetime.strptime(date_raw.replace(",", ""),
                                       "%A %B %d %Y")
                iso = dt.date().isoformat()
            except ValueError:
                pass
        label, iso = _posted_label(iso or "")
        # the JD: the 'Description and Requirements' article's values
        desc = ""
        i = page.find("Description and Requirements")
        if i > 0:
            seg = page[i:page.find("</article>", i)]
            vals = re.findall(
                r'article__content__view__field__value">\s*(.*?)'
                r"\s*</div>", seg, re.S)
            desc = "\n".join(v.strip() for v in vals if v.strip())
        # the portal page carries NO org self-name (og:title is the job
        # title) — the config company is the authority (honest blank)
        # normalize the country descriptor to the workday vocabulary
        cdesc = country_field
        if cdesc and cdesc.strip().lower() in workday._US_COUNTRY_NAMES:
            cdesc = "United States"
        return {
            "jobPostingInfo": {
                "title": row["title"],
                "location": loc_text or row["locationsText"],
                "additionalLocations": [],
                "jobDescription": desc,
                "timeType": tt,
                "startDate": iso or "",
                "externalUrl": url,
                "jobReqId": fields.get("Req #", "") or rid,
                "postedOn": label,
                "country": ({"descriptor": cdesc}
                            if cdesc else None),
                "validThrough": "",
            },
            "hiringOrganization": {"name": ""},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }

# ── rippling (ats.rippling.com Next.js boards) ─────────────────────────────

class RipplingAdapter:
    """ats:rippling:{slug} — the public board at
    ats.rippling.com/{slug}/jobs (a Next.js SSR app).

    S21 discovery (Webull, live-pinned 2026-09-27: 30 jobs / 2 pages).
    The jobs are NOT behind an API from plain fetch (the XHR layer sits
    behind Cloudflare's challenge platform) — but every page is
    SERVER-RENDERED with the full __NEXT_DATA__ payload:

      pageProps.dehydratedState.queries → queryKey
      ['board', {slug}, 'job-posts', …] → state.data
        {items, page, pageSize, totalItems, totalPages}
      item = {id (uuid), name, url, department: {name},
              locations: [{name, country: 'United States',
                           countryCode: 'US', state, stateCode, city,
                           workplaceType: ON_SITE|REMOTE|HYBRID}]}

    Pagination: ?page={n} (0-based, totalPages from the payload).

    Detail (/{slug}/jobs/{uuid}): apiData.jobPost = {name,
    companyName (the SELF-NAME), createdOn (ISO w/ TZ), employmentType
    {label: SALARIED_FT, id: 'Salaried, full-time'} → _TT, description
    {company, role} (both HTML), url}. timeType/postedOn are
    DETAIL-only fields — the list serves neither (honest blanks; a
    list-time_type filter is REFUSED, the paylocity class). B1: no
    __NEXT_DATA__ / no job-posts query / items not a list → refuse.
    """

    KIND = "rippling"
    _TT = {"salaried_ft": "Full time", "salaried, full-time": "Full time",
           "hourly_ft": "Full time", "hourly, full-time": "Full time",
           "salaried_pt": "Part time", "salaried, part-time": "Part time",
           "hourly_pt": "Part time", "hourly, part-time": "Part time",
           "contract": "Contract", "internship": "Internship",
           "temporary": "Temporary"}

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    @staticmethod
    def _next_data(html: str) -> dict:
        m = re.search(
            r'<script id="__NEXT_DATA__" type="application/json">'
            r"(.*?)</script>", html, re.S)
        if not m:
            raise RuntimeError(
                "rippling: no __NEXT_DATA__ — not a rippling board page")
        return json.loads(m.group(1))

    @classmethod
    def _job_posts_query(cls, html: str) -> dict:
        d = cls._next_data(html)
        dh = (d.get("props", {}).get("pageProps", {})
                .get("dehydratedState", {}))
        for q in dh.get("queries", []) or []:
            key = str(q.get("queryKey", ""))
            if "job-posts" in key:
                data = (q.get("state") or {}).get("data") or {}
                if isinstance(data, dict) and \
                        isinstance(data.get("items"), list):
                    return data
        raise RuntimeError(
            "rippling: no job-posts query in __NEXT_DATA__ — board dead "
            "or shape changed; refusing")

    def _page(self, n: int) -> dict:
        url = f"https://ats.rippling.com/{self.org}/jobs?page={n}"
        html = _fetch_text_cached(url, f"ats:rippling:{self.org}",
                                  self.cfg)
        if len(html) < 500:
            raise RuntimeError(
                f"rippling:{self.org}: short/empty board page {n} — "
                f"refusing")
        return self._job_posts_query(html)

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        if time_type:
            raise RuntimeError(
                "rippling: the board LIST serves no employment type (it "
                "lives in the detail's employmentType) — a time_type "
                f"filter ({time_type!r}) is unanswerable at list time; "
                "use --time-type '' (the s19 driver does)")
        rows: dict[str, dict] = {}
        dropped_country = 0
        total = None
        page = 0
        pages = 0
        while pages < 60:
            data = self._page(page)
            total = int(data.get("totalItems") or 0)
            totalPages = int(data.get("totalPages") or 1)
            items = data.get("items") or []
            if not items:
                break
            for it in items:
                rid = str(it.get("id") or "")
                if not rid or rid in rows:
                    continue
                locs = [L for L in (it.get("locations") or [])
                        if isinstance(L, dict)]
                countries = _dedup_keep_order(
                    [str(L.get("country") or "") for L in locs
                     if L.get("country")])
                if country and not any(
                        workday.country_str_matches(c, country)
                        for c in countries):
                    dropped_country += 1
                    continue
                loc_text = "; ".join(_dedup_keep_order(
                    [str(L.get("name") or "") for L in locs
                     if L.get("name")]))
                remote = any(str(L.get("workplaceType")).upper()
                             == "REMOTE" for L in locs)
                rows[rid] = {
                    "reqId": rid,
                    "title": str(it.get("name") or ""),
                    "company": "",
                    "url": str(it.get("url") or ""),
                    "externalPath": f"/{rid}",
                    "locationsText": loc_text,
                    "postedOn": "",      # honest — detail fills
                    "timeType": "",      # honest — detail fills
                    "bulletFields": [rid],
                    "ats": "rippling",
                    "firstPublishedIso": "",
                    "departments": [str((it.get("department") or {})
                                        .get("name") or "")]
                    if (it.get("department") or {}).get("name") else [],
                    "countries": countries,
                    "remoteType": "Remote" if remote else "",
                }
            pages += 1
            page += 1
            if page >= totalPages:
                break
        meta = {
            "complete": True, "total": total if total is not None
            else len(rows), "pages": pages,
            "country_client": False,
            "client_filtered": dropped_country,
            "ats": "rippling",
        }
        print(f"[{progress_label}] rippling:{self.org}: {len(rows)} rows"
              + (f" of {meta['total']} listed" if meta['total'] else "")
              + (f" ({dropped_country} non-{country} dropped "
                 f"client-side)" if dropped_country else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").rsplit("/", 1)[-1]
        # list rows carry the canonical url; fallback constructs it
        url = None
        rows, _ = self.list_board(country=country)
        row = rows.get(rid)
        if row:
            url = row["url"]
        if not url:
            url = f"https://ats.rippling.com/{self.org}/jobs/{rid}"
        page = _fetch_text_cached(url, f"ats:rippling:{self.org}",
                                  self.cfg)
        if len(page) < 500:
            return None
        d = self._next_data(page)
        api = d.get("props", {}).get("pageProps", {}).get("apiData") or {}
        jp = api.get("jobPost") or {}
        if not jp or str(jp.get("uuid") or rid) != rid and \
                not jp.get("name"):
            return None
        et = jp.get("employmentType") or {}
        tt_raw = str(et.get("id") or et.get("label") or "")
        tt = self._TT.get(tt_raw.lower(), tt_raw) if tt_raw else ""
        created = str(jp.get("createdOn") or "")
        label, iso = _posted_label(created)
        desc = jp.get("description") or {}
        full_desc = "\n".join(
            x for x in (str(desc.get("company") or ""),
                        str(desc.get("role") or "")) if x)
        wls = [str(x) for x in (jp.get("workLocations") or []) if x]
        return {
            "jobPostingInfo": {
                "title": str(jp.get("name") or ""),
                "location": wls[0] if wls else
                (rows.get(rid, {}).get("locationsText", "") if rows
                 else ""),
                "additionalLocations": wls[1:],
                "jobDescription": full_desc,
                "timeType": tt,
                "startDate": iso or "",
                "externalUrl": str(jp.get("url") or url),
                "jobReqId": rid,
                "postedOn": label,
                "country": ({"descriptor": "United States"}
                            if country and
                            workday.country_str_matches(
                                "United States", country) else None),
                "validThrough": "",
            },
            "hiringOrganization": {
                "name": str(jp.get("companyName") or "")},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }


# ══ S22 wave-3 platform classes ═══════════════════════════════════════════
# Contracts: ingest/data/ats_seed/s22_wave3/re_A.md / re_B.md (live-verified
# 2026-09-30). Each class follows the ADP/Rippling conventions: list_board
# returns (rows, meta) in the workday dialect; detail_payload(external_path)
# returns the workday-dialect jobPostingInfo envelope.


# ── breezy (S22: <org>.breezy.hr flat /json feed; detail = 2nd ld+json) ───
class BreezyAdapter:
    """bitdeer.breezy.hr/json — one call, whole board, no pagination, no
    auth (re_A.md §1). Rows: reqId=id, timeType=type.name map, country
    via locations[].country.id ISO-2. Detail = /p/<friendly_id> page →
    the JobPosting ld+json (2nd block; 1st is WebSite)."""

    KIND = "breezy"
    _TT = {"fulltime": "Full time", "full-time": "Full time",
           "full time": "Full time", "parttime": "Part time",
           "part-time": "Part time", "part time": "Part time",
           "contract": "Contract", "internship": "Internship",
           "temporary": "Temporary"}
    _COUNTRY = {"US": "United States", "CA": "Canada", "SG": "Singapore",
                "GB": "United Kingdom", "DE": "Germany", "JP": "Japan",
                "AU": "Australia", "MY": "Malaysia", "NO": "Norway"}

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    def _feed(self) -> list:
        url = f"https://{self.org}.breezy.hr/json"
        payload = _CACHE.get(url)
        if payload and time.monotonic() - payload[0] < _CACHE_TTL:
            return payload[1]
        d = fetch_json(url, cfg=self.cfg)
        if not isinstance(d, list) or not d:
            raise RuntimeError(
                f"breezy:{self.org}: /json payload is not a non-empty "
                f"list — board dead or shape changed; refusing")
        _CACHE[url] = (time.monotonic(), d)
        return d

    @staticmethod
    def _row_country(job: dict) -> str:
        """ANY-location rule (re_A.md §1.6): a row is US if ANY entry
        in locations[] carries country.id == 'US' (multi-loc rows list
        the non-US primary first — a first-only check under-counted
        bitdeer 46 → 41). Returns the first US country when one exists
        (else the first non-empty country)."""
        locs = ([job.get("location")] if job.get("location") else []) \
            + (job.get("locations") or [])
        first_any = ""
        for loc in locs:
            code = ((loc or {}).get("country") or {}).get("id") or ""
            if not code:
                continue
            name = BreezyAdapter._COUNTRY.get(code, code)
            if code == "US":
                return name
            if not first_any:
                first_any = name
        return first_any

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped_country = dropped_tt = 0
        feed = self._feed()
        for job in feed:
            rid = str(job.get("id") or "")
            if not rid:
                continue
            c = self._row_country(job)
            if country and not workday.country_str_matches(c, country):
                dropped_country += 1
                continue
            tt = self._TT.get(str(((job.get("type") or {}).get("name")
                                   or "")).strip().lower(), "")
            if time_type and tt and tt.lower() != time_type.lower():
                dropped_tt += 1
                continue
            locs = []
            for loc in (job.get("locations") or []) or []:
                name = str((loc or {}).get("name") or "").strip()
                if name and name not in locs:
                    locs.append(name)
            primary = str((job.get("location") or {}).get("name") or "")
            if primary and primary not in locs:
                locs.insert(0, primary)
            label, iso = _posted_label(str(job.get("published_date") or ""))
            rows[rid] = {
                "reqId": rid,
                "title": str(job.get("name") or ""),
                "company": str(((job.get("company") or {}).get("name"))
                               or ""),
                "url": str(job.get("url") or ""),
                "externalPath": f"/{job.get('friendly_id') or rid}",
                "locationsText": "; ".join(locs[:4]),
                "postedOn": label,
                "postedOnIso": iso,
                "timeType": tt,
                "bulletFields": [rid],
                "ats": "breezy",
            }
        meta = {"rows": len(rows), "total": len(feed), "complete": True,
                "pages": 1,
                "client_filtered": dropped_country + dropped_tt,
                "client_filtered_country": dropped_country,
                "client_filtered_time": dropped_tt}
        print(f"[{progress_label}] breezy:{self.org}: {len(rows)} rows of "
              f"{len(feed)} listed ({dropped_country} non-{country or '-'},"
              f" {dropped_tt} non-FT dropped client-side)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        fid = str(external_path or "").strip("/").split("/")[-1] or None
        if not fid:
            return None
        # find the feed row first (authoritative fields incl. locations)
        row = None
        for job in self._feed():
            if str(job.get("friendly_id") or "") == fid \
                    or str(job.get("id") or "") == fid:
                row = job
                break
        if row is None:
            return None
        url = str(row.get("url") or
                  f"https://{self.org}.breezy.hr/p/{fid}")
        html = _fetch_text_cached(url, f"ats:breezy:{self.org}:{fid}",
                                  self.cfg)
        desc = ""
        for block in re.findall(
                r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>'
                r'(.*?)</script>', html or "", re.S):
            try:
                d = json.loads(block)
            except (json.JSONDecodeError, ValueError):
                continue
            if isinstance(d, dict) and d.get("@type") == "JobPosting":
                desc = str(d.get("description") or "")
                break
        if not desc:
            # re_A.md §1.4 fallback: <div class="description"> holds the
            # same markup when the ld+json is absent (GTT pages)
            m = re.search(r'class="description">(.*?)</div>',
                          html or "", re.S)
            if m:
                desc = m.group(1).strip()
        locs = [str((l or {}).get("name") or "").strip()
                for l in (row.get("locations") or [])]
        tt = self._TT.get(str(((row.get("type") or {}).get("name") or "")
                              ).strip().lower(), "")
        return {
            "jobPostingInfo": {
                "title": str(row.get("name") or ""),
                "location": str((row.get("location") or {}).get("name")
                                or ""),
                "additionalLocations": [l for l in locs if l][1:],
                "jobDescription": desc,
                "timeType": tt,
                "startDate": str(row.get("published_date") or ""),
                "externalUrl": url,
                "jobReqId": str(row.get("id") or ""),
                "postedOn": "",
                "country": {"descriptor": self._row_country(row)},
            },
            "hiringOrganization": {
                "name": str(((row.get("company") or {}).get("name"))
                            or "")},
            "similarJobs": [],
        }


# ── jobvite (S22: jobs.jobvite.com SSR search; r=USA server filter) ────────
class JobviteAdapter:
    """jobs.jobvite.com/{org}/search?p=N — 50 rows/page SSR table; the
    region facet `r=USA` is server-side WHEN paired with p (re_A.md §3).
    reqId = /{org}/job/<EId> path segment. Detail = job page ld+json
    (jobLocation ARRAY — any US address makes the row US). Board home
    /{org} is INCOMPLETE (77/108) — always walk /search."""

    KIND = "jobvite"

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    def _page(self, p: int, region: str) -> tuple[list, int, str]:
        url = (f"https://jobs.jobvite.com/{self.org}/search"
               f"?p={p}" + (f"&r={region}" if region else ""))
        html = fetch_text(url, cfg=self.cfg)
        if not html or "jv-search-list" not in html:
            return [], 0, html or ""
        total = 0
        m = re.search(r'jv-pagination-text">\s*(\d+)\s*-\s*(\d+) of (\d+)',
                      html)
        if m:
            total = int(m.group(3))
        jobs = []
        for tr in re.findall(r'<tr>(.*?)</tr>', html, re.S):
            a = re.search(
                r'<a[^>]+href="(/' + re.escape(self.org) +
                r'/job/([A-Za-z0-9]+))"[^>]*>\s*(.*?)\s*</a>', tr, re.S)
            if not a:
                continue
            loc = re.search(
                r'jv-job-list-location">\s*(.*?)\s*</td>', tr, re.S)
            jobs.append({
                "href": a.group(1),
                "rid": a.group(2),
                "title": re.sub(r"<[^>]+>", "", a.group(3)).strip(),
                "loc": re.sub(r"<[^>]+>+", " ",
                              re.sub(r"<[^>]+>", "", loc.group(1)
                                     if loc else "")).strip(),
            })
        return jobs, total, html

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        region = "USA" if country else ""
        rows: dict[str, dict] = {}
        total = 0
        pages = 0
        p = 0
        while True:
            jobs, t, _html = self._page(p, region)
            if not jobs:
                break
            if t:
                total = t
            pages += 1
            for j in jobs:
                if j["rid"] in rows:
                    continue
                rows[j["rid"]] = {
                    "reqId": j["rid"],
                    "title": j["title"],
                    "company": "",
                    "url": f"https://jobs.jobvite.com{j['href']}",
                    "externalPath": f"/{j['rid']}",
                    "locationsText": j["loc"],
                    "postedOn": "",
                    "timeType": "",
                    "bulletFields": [j["rid"]],
                    "ats": "jobvite",
                }
            first, last = (p * 50) + 1, (p * 50) + len(jobs)
            if total and last >= total:
                break
            if len(jobs) < 50:
                break
            p += 1
            if pages > 30:
                break
        # guard: an ignored r-filter can silently 0-result — if the
        # region filter produced nothing, retry unfiltered (detail-side
        # classification will trim; the countryfilter phase handles it)
        if region and not rows:
            print(f"[{progress_label}] jobvite:{self.org}: r={region} "
                  f"produced 0 rows — retrying unfiltered")
            return self.list_board(country=None, time_type=time_type,
                                   progress_label=progress_label)
        meta = {"rows": len(rows), "total": total, "complete": True,
                "pages": pages, "client_filtered": 0,
                "client_filtered_country": 0, "client_filtered_time": 0}
        print(f"[{progress_label}] jobvite:{self.org}: {len(rows)} rows "
              f"(total {total}, {pages} pages"
              f"{' , r=USA server filter' if region else ''})")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("/")[-1]
        if not rid:
            return None
        html = _fetch_text_cached(
            f"https://jobs.jobvite.com/{self.org}/job/{rid}",
            f"ats:jobvite:{self.org}:{rid}", self.cfg)
        info = {}
        for block in re.findall(
                r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>'
                r'(.*?)</script>', html or "", re.S):
            try:
                d = json.loads(block)
            except (json.JSONDecodeError, ValueError):
                continue
            if isinstance(d, dict) and d.get("@type") == "JobPosting":
                info = d
                break
        desc = str(info.get("description") or "")
        # meta line: CATEGORY<sep>LOC1<sep>LOC2 (all locations as text)
        meta_m = re.search(
            r'jv-job-detail-meta">\s*(.*?)\s*</p>', html or "", re.S)
        locs = []
        is_us = False
        jl = info.get("jobLocation") or []
        if isinstance(jl, dict):
            jl = [jl]
        for place in jl:
            addr = (place or {}).get("address") or {}
            city = str(addr.get("addressLocality") or "")
            region_name = str(addr.get("addressRegion") or "")
            cc = str(addr.get("addressCountry") or "")
            if cc and "united states" in cc.lower():
                is_us = True
            locs.append(", ".join(x for x in (city, region_name) if x))
        if meta_m and not locs:
            locs = [re.sub(r"<[^>]+>", "", x).strip() for x in
                    re.split(r"jv-inline-separator", meta_m.group(1))][1:]
        tt = ""
        et = info.get("employmentType")
        if isinstance(et, list) and et:
            tt = {"FULL_TIME": "Full time", "PART_TIME": "Part time",
                  "CONTRACTOR": "Contract"}.get(str(et[0]).upper(), "")
        elif isinstance(et, str):
            tt = {"FULL_TIME": "Full time", "PART_TIME": "Part time",
                  "CONTRACTOR": "Contract"}.get(et.upper(), "")
        return {
            "jobPostingInfo": {
                "title": str(info.get("title") or ""),
                "location": locs[0] if locs else "",
                "additionalLocations": locs[1:],
                "jobDescription": desc,
                "timeType": tt,
                "startDate": str(info.get("datePosted") or ""),
                "externalUrl":
                    f"https://jobs.jobvite.com/{self.org}/job/{rid}",
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor":
                            "United States" if is_us else None},
            },
            "hiringOrganization": {"name": ""},
            "similarJobs": [],
        }


# ── oracle hcm CE (S22: hcmRestApi recruitingCEJobRequisitions) ────────────
class OracleHCMAdapter:
    """spec org = '<host>|<siteNumber>' (e.g.
    eidg.fa.us6.oraclecloud.com|CX_1). List = the findReqs finder with
    limit/offset; rows carry Id/Title/PrimaryLocation/
    PrimaryLocationCountry + secondaryLocations. Detail =
    recruitingCEJobRequisitionDetails finder=ById;Id="<reqId>" (the
    quotes are REQUIRED, URL-encoded %22). re_B.md §1."""

    KIND = "oraclehcm"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        parts = org.split("|")
        self.host = parts[0]
        self.site = parts[1] if len(parts) > 1 else "CX_1"
        self.cfg = cfg

    def _list_url(self, offset: int, limit: int = 100) -> str:
        return (f"https://{self.host}/hcmRestApi/resources/latest/"
                f"recruitingCEJobRequisitions?onlyData=true"
                f"&expand=requisitionList.secondaryLocations"
                f"&finder=findReqs;siteNumber={self.site},"
                f"limit={limit},offset={offset}")

    def _rows(self) -> list:
        key = f"oraclehcm:{self.host}:{self.site}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        out = []
        total = None
        offset = 0
        while True:
            d = fetch_json(self._list_url(offset), cfg=self.cfg)
            items = (d or {}).get("items") or []
            if not items or "requisitionList" not in items[0]:
                raise RuntimeError(
                    f"oraclehcm:{self.host}: unexpected list payload "
                    f"(no items[0].requisitionList) — refusing")
            reqs = items[0].get("requisitionList") or []
            total = int(items[0].get("TotalJobsCount") or 0)
            out.extend(reqs)
            offset += 100
            if not reqs or (total and offset >= total) or len(reqs) < 100:
                break
            if offset > 3000:
                break
        _CACHE[key] = (time.monotonic(), out)
        return out

    @staticmethod
    def _row_country(req: dict) -> str:
        if str(req.get("PrimaryLocationCountry") or "").upper() == "US":
            return OracleHCMAdapter._US
        for sec in req.get("secondaryLocations") or []:
            if str((sec or {}).get("CountryCode") or "").upper() == "US":
                return OracleHCMAdapter._US
        c = str(req.get("PrimaryLocationCountry") or "")
        return c or ""

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        if time_type:
            # S13 refuse-the-unanswerable (pinned S22): both live boards
            # serve WorkerType/JobSchedule/ContractType = null — a time
            # filter would be a silent lie
            raise RuntimeError(
                f"oraclehcm:{self.host}: the CE API serves no reliable "
                f"timeType (WorkerType null on both live boards) — a "
                f"time filter is unanswerable; refusing")
        rows: dict[str, dict] = {}
        dropped_country = 0
        reqs = self._rows()
        for req in reqs:
            rid = str(req.get("Id") or "")
            if not rid:
                continue
            c = self._row_country(req)
            if country and not workday.country_str_matches(c, country):
                dropped_country += 1
                continue
            label, iso = _posted_label(str(req.get("PostedDate") or ""))
            rows[rid] = {
                "reqId": rid,
                "title": str(req.get("Title") or ""),
                "company": "",
                "url": (f"https://{self.host}/hcmUI/CandidateExperience/"
                        f"en/sites/{self.site}/job/{rid}"),
                "externalPath": f"/{rid}",
                "locationsText": str(req.get("PrimaryLocation") or ""),
                "postedOn": label,
                "postedOnIso": iso,
                "timeType": "",
                "bulletFields": [rid],
                "ats": "oraclehcm",
            }
        meta = {"rows": len(rows), "total": len(reqs), "complete": True,
                "pages": 1, "client_filtered": dropped_country,
                "client_filtered_country": dropped_country,
                "client_filtered_time": 0}
        print(f"[{progress_label}] oraclehcm:{self.host}: {len(rows)} "
              f"rows of {len(reqs)} listed ({dropped_country} "
              f"non-{country or '-'} dropped client-side)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("/")[-1]
        if not rid:
            return None
        url = (f"https://{self.host}/hcmRestApi/resources/latest/"
               f"recruitingCEJobRequisitionDetails?expand=all"
               f"&onlyData=true&finder=ById;Id=%22{rid}%22,"
               f"siteNumber={self.site}")
        d = fetch_json(url, cfg=self.cfg)
        items = (d or {}).get("items") or []
        if not items:
            return None
        info = items[0]
        req = next((r for r in self._rows() if str(r.get("Id")) == rid),
                   {})
        desc = str(info.get("ExternalDescriptionStr") or "")
        qual = str(info.get("ExternalQualificationsStr") or "")
        resp = str(info.get("ExternalResponsibilitiesStr") or "")
        body = "\n".join(x for x in (desc, resp, qual) if x and x != "None")
        return {
            "jobPostingInfo": {
                "title": str(info.get("Title") or req.get("Title") or ""),
                "location": str(info.get("PrimaryLocation")
                                or req.get("PrimaryLocation") or ""),
                "additionalLocations": [
                    str((s or {}).get("Name") or "")
                    for s in (info.get("secondaryLocations")
                              or req.get("secondaryLocations") or [])],
                "jobDescription": body,
                "timeType": str(info.get("WorkerType") or ""),
                "startDate": str(info.get("ExternalPostedStartDate")
                                 or req.get("PostedDate") or ""),
                "externalUrl": (f"https://{self.host}/hcmUI/"
                                f"CandidateExperience/en/sites/"
                                f"{self.site}/job/{rid}"),
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor": self._row_country(req)},
            },
            "hiringOrganization": {"name": ""},
            "similarJobs": [],
        }


# ── talentadore (S22: ats.talentadore.com feed via the careers page) ───────
class TalentAdoreAdapter:
    """spec org = careers-page host (e.g. amersports.careers.talentadore
    .com). The page carries #ta-json-careers[data-url] = space-separated
    feed urls (one per business unit); each feed is a FULL unpaginated
    dump with descriptions inline (re_B.md §4)."""

    KIND = "talentadore"
    _TT = {"full time": "Full time", "full-time": "Full time",
           "part time": "Part time", "part-time": "Part time"}

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    def _feed_urls(self) -> list:
        html = _fetch_text_cached(f"https://{self.org}/",
                                  f"ats:talentadore:{self.org}",
                                  self.cfg)
        m = re.search(
            r'id=["\']ta-json-careers["\'][^>]*data-url=["\']([^"\']+)["\']',
            html or "")
        if not m:
            raise RuntimeError(
                f"talentadore:{self.org}: no #ta-json-careers[data-url] "
                f"on the careers page — engine changed; refusing")
        return [u for u in m.group(1).split() if u.startswith("http")]

    def _jobs(self) -> list:
        key = f"talentadore:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        jobs = []
        seen = set()
        for u in self._feed_urls():
            d = fetch_json(u, cfg=self.cfg)
            for j in (d or {}).get("jobs") or []:
                tok = str(j.get("job_token") or "")
                if tok and tok in seen:
                    continue
                if tok:
                    seen.add(tok)
                jobs.append(j)
        _CACHE[key] = (time.monotonic(), jobs)
        return jobs

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped_country = dropped_tt = 0
        jobs = self._jobs()
        for j in jobs:
            tok = str(j.get("job_token") or j.get("id") or "")
            if not tok:
                continue
            c = str(j.get("country") or "")
            if country and not workday.country_str_matches(c, country):
                dropped_country += 1
                continue
            tt = self._TT.get(str(j.get("employment_type") or
                                  "").strip().lower(), "")
            if time_type and tt and tt.lower() != time_type.lower():
                dropped_tt += 1
                continue
            label, iso = _posted_label(str(j.get("start_date") or ""))
            loc_bits = [str(j.get("city") or ""), str(j.get("location")
                                                      or "")]
            loc = " — ".join(x for x in loc_bits if x)
            rows[tok] = {
                "reqId": tok,
                "title": str(j.get("name") or ""),
                "company": str(j.get("business_unit_name") or ""),
                "url": str(j.get("link") or ""),
                "externalPath": f"/{tok}",
                "locationsText": loc,
                "postedOn": label,
                "postedOnIso": iso,
                "timeType": tt,
                "bulletFields": [tok],
                "ats": "talentadore",
            }
        meta = {"rows": len(rows), "total": len(jobs), "complete": True,
                "pages": len(self._feed_urls()),
                "client_filtered": dropped_country + dropped_tt,
                "client_filtered_country": dropped_country,
                "client_filtered_time": dropped_tt}
        print(f"[{progress_label}] talentadore:{self.org}: {len(rows)} "
              f"rows of {len(jobs)} listed ({dropped_country} "
              f"non-{country or '-'} dropped client-side)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        tok = str(external_path or "").strip("/").split("/")[-1]
        j = next((x for x in self._jobs()
                  if str(x.get("job_token")) == tok
                  or str(x.get("id")) == tok), None)
        if j is None:
            return None
        tt = self._TT.get(str(j.get("employment_type") or
                              "").strip().lower(), "")
        return {
            "jobPostingInfo": {
                "title": str(j.get("name") or ""),
                "location": str(j.get("city") or ""),
                "additionalLocations": [],
                "jobDescription": str(j.get("description_html") or
                                      j.get("description_text") or ""),
                "timeType": tt,
                "startDate": str(j.get("start_date") or ""),
                "externalUrl": str(j.get("link") or ""),
                "jobReqId": tok,
                "postedOn": "",
                "country": {"descriptor": str(j.get("country") or "")},
            },
            "hiringOrganization": {
                "name": str(j.get("business_unit_name") or "")},
            "similarJobs": [],
        }


# ── workstream (S22: workstream.us SSR HTML board; JSON-LD detail) ─────────
class WorkstreamAdapter:
    """spec org = the board short-id (fcc54c54 — the slug 301s to it).
    List = /j/{org}/positions?page=N (10/page; currentPage/totalPages
    inline JS; page>totalPages = 200-with-0-cards stop). reqId =
    trailing 8-hex of the detail-URL slug. Detail = the job page's
    single JobPosting ld+json (re_A.md §2). Employment-type tags are
    on the card only ~40% of the time — detail is authoritative."""

    KIND = "workstream"
    _TT = {"full-time": "Full time", "full time": "Full time",
           "part-time": "Part time", "part time": "Part time"}

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    def _page(self, p: int) -> tuple[list, int]:
        url = f"https://www.workstream.us/j/{self.org}/positions?page={p}"
        html = fetch_text(url, cfg=self.cfg)
        if not html or "position-card" not in (html or ""):
            return [], 0
        tp = 1
        m = re.search(r"totalPages\s*=\s*(\d+)", html)
        if m:
            tp = int(m.group(1))
        cards = re.findall(
            r'<div class="position-card[^"]*"[^>]*>(.*?)(?=<div class="position-card|<div class="pagination|$)',
            html, re.S)
        jobs = []
        for card in cards:
            href = re.search(
                r"""onclick="location\.href='([^']+)'""", card)
            a = re.search(
                r"""<a[^>]+href="([^"]+)"[^>]*>\s*(.*?)\s*</a>""", card,
                re.S)
            loc = re.search(
                r'position-address[^>]*>\s*(.*?)\s*</div>', card, re.S)
            tag = re.search(r'<span class="tag[^"]*">\s*(.*?)\s*</span>',
                            card, re.S)
            if not href and not a:
                continue
            link = (href.group(1) if href
                    else (a.group(1) if a else ""))
            m2 = re.search(r"-([0-9a-f]{8})(?:\?|$)", link or "")
            rid = m2.group(1) if m2 else link.rsplit("/", 1)[-1][:40]
            jobs.append({
                "rid": rid,
                "url": link,
                "title": re.sub(r"<[^>]+>", "",
                                (a.group(2) if a else "")).strip(),
                "loc": re.sub(r"<[^>]+>", "",
                              loc.group(1) if loc else "").strip(),
                "tt": re.sub(r"<[^>]+>", "",
                             tag.group(1) if tag else "").strip(),
            })
        return jobs, tp

    def _all_jobs(self) -> list:
        """The full page walk, in-process cached. BOTH list_board and
        detail_payload call this — the details phase runs in a FRESH
        process (board_dump subprocess), so a list-populated _CACHE is
        EMPTY there; the walk must be re-runnable on demand."""
        key = f"workstream:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        all_jobs = []
        total_pages = 1
        p = 1
        while p <= total_pages and p <= 40:
            jobs, tp = self._page(p)
            total_pages = max(total_pages, tp)
            if not jobs:
                break
            all_jobs.extend(jobs)
            p += 1
        _CACHE[key] = (time.monotonic(), all_jobs)
        return all_jobs

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped_country = 0
        all_jobs = self._all_jobs()
        for j in all_jobs:
            if j["rid"] in rows:
                continue
            # every workstream address ends ', USA' (re_A.md) —
            # country marker from the address suffix
            is_us = bool(re.search(
                r",\s*(?:USA|U\.S\.A\.?)\s*$", j["loc"])) or bool(
                re.search(r",\s*[A-Z]{2}\s+\d{5}(?:,|$)", j["loc"]))
            if country and not is_us:
                dropped_country += 1
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "",
                "url": j["url"],
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": "",
                "timeType": self._TT.get(j["tt"].lower(), ""),
                "bulletFields": [j["rid"]],
                "ats": "workstream",
            }
        meta = {"rows": len(rows), "total": len(rows), "complete": True,
                "pages": 1, "client_filtered": dropped_country,
                "client_filtered_country": dropped_country,
                "client_filtered_time": 0}
        print(f"[{progress_label}] workstream:{self.org}: {len(rows)} "
              f"rows of {len(all_jobs)} ({dropped_country} "
              f"non-{country or '-'} dropped client-side)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("/")[-1]
        if not rid:
            return None
        # resolve the detail URL via the on-demand page walk (the
        # details phase is a FRESH process — no list cache exists)
        row_url = next((r["url"] for r in self._all_jobs()
                        if r.get("rid") == rid
                        or (r.get("url") or "").endswith(rid)), "")
        if not row_url:
            return None
        html = _fetch_text_cached(
            row_url, f"ats:workstream:{self.org}:{rid}", self.cfg)
        info = {}
        for block in re.findall(
                r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>'
                r'(.*?)</script>', html or "", re.S):
            try:
                d = json.loads(block)
            except (json.JSONDecodeError, ValueError):
                continue
            if isinstance(d, dict) and d.get("@type") == "JobPosting":
                info = d
                break
        et = info.get("employmentType")
        tt = ""
        if isinstance(et, list) and et:
            tt = {"FULL_TIME": "Full time", "PART_TIME": "Part time",
                  "CONTRACTOR": "Contract"}.get(str(et[0]).upper(), "")
        elif isinstance(et, str):
            tt = {"FULL_TIME": "Full time", "PART_TIME": "Part time",
                  "CONTRACTOR": "Contract"}.get(et.upper(), "")
        addr = ((info.get("jobLocation") or {}).get("address") or {})
        loc = ", ".join(x for x in (str(addr.get("streetAddress") or ""),
                                    str(addr.get("addressLocality") or ""),
                                    str(addr.get("addressRegion") or ""))
                        if x)
        return {
            "jobPostingInfo": {
                "title": str(info.get("title") or ""),
                "location": loc,
                "additionalLocations": [],
                "jobDescription": str(info.get("description") or ""),
                "timeType": tt,
                "startDate": str(info.get("datePosted") or ""),
                "externalUrl": row_url,
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor":
                            str(addr.get("addressCountry") or "")},
            },
            "hiringOrganization": {
                "name": str(((info.get("hiringOrganization") or {})
                             .get("name")) or "")},
            "similarJobs": [],
        }

# ── bamboohr (S22: /jobs/embed2.php feed + /careers/<id>/detail JSON) ──────
class BambooHRAdapter:
    """spec org = the company subdomain (hisenseusacorporation). Listing
    = the embed2.php widget feed (departments[].positions[] — NO
    country field, dates only at detail); detail = /careers/<id>/detail
    with atsLocation.country + employmentStatusLabel + description
    (re_C.md §2). The country filter is therefore DETAIL-CLASSIFIED —
    boards on this platform are typically single-country, so the list
    phase ships all rows and the countryfilter phase trims."""

    KIND = "bamboohr"

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    def _feed(self) -> list:
        key = f"bamboohr:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        url = (f"https://{self.org}.bamboohr.com/jobs/embed2.php"
               f"?version=1.0.0&format=json")
        d = fetch_json(url, cfg=self.cfg)
        positions = []
        for dept in (d or {}).get("departments") or []:
            for pos in dept.get("positions") or []:
                if pos.get("id") is not None:
                    pos = dict(pos)
                    pos["_department"] = str(dept.get("label") or "")
                    positions.append(pos)
        if not positions:
            raise RuntimeError(
                f"bamboohr:{self.org}: embed2.php returned no positions "
                f"— board dead or shape changed; refusing")
        _CACHE[key] = (time.monotonic(), positions)
        return positions

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        positions = self._feed()
        for pos in positions:
            rid = str(pos.get("id") or "")
            if not rid:
                continue
            rows[rid] = {
                "reqId": rid,
                "title": str(pos.get("name") or ""),
                "company": "",
                "url": str(pos.get("url") or
                           f"https://{self.org}.bamboohr.com/careers/{rid}"),
                "externalPath": f"/{rid}",
                "locationsText": str(pos.get("location") or ""),
                "postedOn": "",
                "timeType": "",
                "bulletFields": [rid, pos.get("_department") or ""],
                "ats": "bamboohr",
                "department": pos.get("_department") or "",
            }
        # NOTE (S12/S13 honest contract): country cannot be filtered at
        # list time (no field) — the netflix-class countryfilter phase
        # classifies from details. single-country boards ship as-is.
        meta = {"rows": len(rows), "total": len(rows), "complete": True,
                "pages": 1, "client_filtered": 0,
                "client_filtered_country": 0, "client_filtered_time": 0,
                "country_filter_pending": bool(country)}
        print(f"[{progress_label}] bamboohr:{self.org}: {len(rows)} rows "
              f"listed (country {country!r} is detail-classified "
              f"client-side — S12/S13)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("/")[-1]
        if not rid:
            return None
        url = (f"https://{self.org}.bamboohr.com/careers/{rid}/detail")
        # the detail endpoint requires the XHR headers (re_C.md §2)
        d = _fetch_json_xhr(url, f"ats:bamboohr:{self.org}:{rid}",
                            self.cfg)
        if not d:
            return None
        opening = ((d or {}).get("result") or {}).get("jobOpening") or {}
        if not opening:
            return None
        ats_loc = opening.get("atsLocation") or {}
        tt = str(opening.get("employmentStatusLabel") or "")
        tt = {"full-time": "Full time", "full time": "Full time",
              "part-time": "Part time", "part time": "Part time",
              }.get(tt.strip().lower(), tt)
        city = str(ats_loc.get("city") or "")
        state = str(ats_loc.get("state") or "")
        pos = next((p for p in self._feed()
                    if str(p.get("id")) == rid), {})
        return {
            "jobPostingInfo": {
                "title": str(opening.get("jobOpeningName")
                             or pos.get("name") or ""),
                "location": ", ".join(x for x in (city, state) if x),
                "additionalLocations": [],
                "jobDescription": str(opening.get("description") or ""),
                "timeType": tt,
                "startDate": str(opening.get("datePosted") or ""),
                "externalUrl": str(opening.get("jobOpeningShareUrl")
                                   or pos.get("url") or ""),
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor":
                            str(ats_loc.get("country") or "")},
            },
            "hiringOrganization": {"name": ""},
            "similarJobs": [],
        }


# ── ultipro / UKG (S22: LoadSearchResults POST; silent-empty trap) ─────────
class UltiProAdapter:
    """spec org = '<tenant>|<boardHash>' (MEY1000MEYER|7a970c3d-…).
    List = POST JobBoardView/LoadSearchResults with a PASCALCASE body —
    ProximitySearchType:0 is REQUIRED (null → silent empty, the trap
    pinned in re_B.md §3). Detail = OpportunityDetail page; the model
    is inline JS `new US.Opportunity.CandidateOpportunityDetail({...})`
    — string-aware brace scan."""

    KIND = "ultipro"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        parts = org.split("|")
        self.tenant = parts[0]
        self.hash = parts[1] if len(parts) > 1 else ""
        self.cfg = cfg

    def _board_url(self) -> str:
        return (f"https://recruiting.ultipro.com/{self.tenant}/JobBoard/"
                f"{self.hash}")

    def _search(self, skip: int, top: int = 50) -> dict:
        import urllib.request
        url = (self._board_url() + "/JobBoardView/LoadSearchResults")
        body = json.dumps({"opportunitySearch": {
            "Top": top, "Skip": skip, "QueryString": "",
            "OrderBy": None, "OrderByKey": None, "Filters": [],
            "Coordinates": None, "Extent": None,
            "ProximitySearchType": 0}}).encode()
        req = urllib.request.Request(
            url, data=body, method="POST", headers={
                "Content-Type": "application/json; charset=utf-8",
                "Accept": "application/json",
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X "
                              "10_15_7) AppleWebKit/537.36"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8", "replace") or "{}")

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped_country = 0
        total = None
        skip = 0
        while True:
            d = self._search(skip)
            opps = d.get("opportunities") or []
            total = int(d.get("totalCount") or 0)
            if total == 0:
                raise RuntimeError(
                    f"ultipro:{self.tenant}: totalCount=0 — silent-empty "
                    f"trap (wrong body?) or dead board; refusing")
            for o in opps:
                rid = str(o.get("RequisitionNumber") or o.get("Id") or "")
                if not rid:
                    continue
                locs = []
                is_us = False
                for loc in o.get("Locations") or []:
                    addr = (loc or {}).get("Address") or {}
                    cc = str(((addr.get("Country") or {}).get("Code"))
                             or "")
                    if cc.upper() in ("USA", "US"):
                        is_us = True
                    piece = ", ".join(x for x in (
                        str(loc.get("LocalizedName") or ""),
                        str(((addr.get("State") or {}).get("Code")) or ""))
                        if x)
                    if piece and piece not in locs:
                        locs.append(piece)
                if country and not is_us:
                    dropped_country += 1
                    continue
                ft = o.get("FullTime")
                tt = "Full time" if ft else ("Part time" if ft is False
                                             else "")
                label, iso = _posted_label(str(o.get("PostedDate") or ""))
                rows[rid] = {
                    "reqId": rid,
                    "title": str(o.get("Title") or ""),
                    "company": "",
                    "url": (self._board_url()
                            + f"/OpportunityDetail?opportunityId="
                            f"{o.get('Id')}"),
                    "externalPath": f"/{rid}",
                    "locationsText": "; ".join(locs[:3]),
                    "postedOn": label,
                    "postedOnIso": iso,
                    "timeType": tt,
                    "bulletFields": [rid],
                    "ats": "ultipro",
                }
            skip += 50
            if skip >= total or not opps:
                break
            if skip > 5000:
                break
        meta = {"rows": len(rows), "total": total, "complete": True,
                "pages": (skip // 50), "client_filtered": dropped_country,
                "client_filtered_country": dropped_country,
                "client_filtered_time": 0}
        print(f"[{progress_label}] ultipro:{self.tenant}: {len(rows)} "
              f"rows of {total} listed ({dropped_country} "
              f"non-{country or '-'} dropped client-side)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("/")[-1]
        if not rid:
            return None
        row = None
        cached = _CACHE.get(f"ultipro:{self.tenant}")
        if cached:
            pass  # list cache stores rows dict; find via full re-search
        # resolve the GUID via one search call (rows carry RequisitionNumber)
        d = self._search(0, top=500)
        opp = next((o for o in (d.get("opportunities") or [])
                    if str(o.get("RequisitionNumber")) == rid
                    or str(o.get("Id")) == rid), None)
        if opp is None:
            return None
        url = (self._board_url()
               + f"/OpportunityDetail?opportunityId={opp.get('Id')}")
        html = _fetch_text_cached(url, f"ats:ultipro:{self.tenant}:{rid}",
                                  self.cfg)
        desc = ""
        m = re.search(r"new\s+US\.Opportunity\.CandidateOpportunity"
                      r"Detail\(", html or "")
        if m:
            model = _brace_scan(html, m.end())
            try:
                obj = json.loads(model)
                desc = str(obj.get("Description") or "")
            except (json.JSONDecodeError, ValueError):
                desc = ""
        if not desc:
            desc = str(opp.get("BriefDescription") or "")
        locs = []
        for loc in opp.get("Locations") or []:
            addr = (loc or {}).get("Address") or {}
            piece = ", ".join(x for x in (
                str(addr.get("City") or ""),
                str(((addr.get("State") or {}).get("Code")) or ""))
                if x)
            if piece:
                locs.append(piece)
        ft = opp.get("FullTime")
        tt = "Full time" if ft else ("Part time" if ft is False else "")
        return {
            "jobPostingInfo": {
                "title": str(opp.get("Title") or ""),
                "location": locs[0] if locs else "",
                "additionalLocations": locs[1:],
                "jobDescription": desc,
                "timeType": tt,
                "startDate": str(opp.get("PostedDate") or ""),
                "externalUrl": url,
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor": self._US},
            },
            "hiringOrganization": {"name": ""},
            "similarJobs": [],
        }


def _brace_scan(s: str, start: int) -> str:
    """Extract a balanced {…} JSON object starting AT `start` (string-
    aware: braces inside quoted strings don't count). For the UltiPro
    inline-JS model extraction (re_B.md §3.5)."""
    if start >= len(s) or s[start] != "{":
        return ""
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(s)):
        ch = s[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return s[start:i + 1]
    return ""


def _fetch_json_xhr(url: str, spec: str, cfg: "Config") -> Optional[dict]:
    """GET with X-Requested-With + Accept json (the BambooHR detail
    contract, re_C.md §2). Returns None on failure (callers decide)."""
    import urllib.request
    req = urllib.request.Request(url, headers={
        "Accept": "application/json",
        "X-Requested-With": "XMLHttpRequest",
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                      "AppleWebKit/537.36"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8", "replace")
    except Exception:
        return None
    try:
        return json.loads(body)
    except (json.JSONDecodeError, ValueError):
        return None


# ── j2w / SAP SuccessFactors RMK (S22: SSR 25-row pages + microdata) ───────
class J2WAdapter:
    """spec org = '<host>/<path>' (careers.joysonsafety.com/search;
    careers.cofcointernational.com/search-jobs). Server-rendered
    HTML: 25 rows/page via startrow=N; total from .paginationLabel.
    Rows: tr.data-row + a.jobTitle-link + span.jobLocation/jobDate.
    Detail = /job/<slug>/<reqId>/ with itemprop microdata (re_B.md
    §2). Country token = last comma-token (US/USA); multi-loc rows
    ('+1 more…') are detail-classified (netflix-class)."""

    KIND = "j2w"
    _US_TOKENS = {"us", "usa", "united states", "united states of america"}
    _DATE_FORMATS = ("%b %d, %Y", "%d %b %Y")

    def __init__(self, org: str, cfg: Config):
        self.org = org.rstrip("/")
        self.cfg = cfg

    def _page(self, startrow: int) -> tuple[list, int, str]:
        url = f"https://{self.org}?q=&sortColumn=referencedate&" \
              f"sortDirection=desc&startrow={startrow}"
        html = fetch_text(url, cfg=self.cfg)
        if not html or "searchresults" not in html:
            return [], 0, html or ""
        total = 0
        m = re.search(
            r'paginationLabel[^>]*>.*?of\s*<b>\s*(\d+)\s*</b>', html, re.S)
        if not m:
            m = re.search(r'Results\s*.*?of\s*<b>\s*(\d+)', html, re.S)
        if m:
            total = int(m.group(1))
        rows = []
        for tr in re.findall(r'<tr class="data-row">(.*?)</tr>',
                             html, re.S):
            a = re.search(
                r'<a[^>]+class="jobTitle-link"[^>]+href="([^"]+)"'
                r'[^>]*>\s*(.*?)\s*</a>', tr, re.S)
            if not a:
                continue
            loc = re.search(r'jobLocation[^>]*>\s*(.*?)\s*</span>',
                            tr, re.S)
            date = re.search(r'jobDate[^>]*>\s*(.*?)\s*</span>', tr, re.S)
            href = a.group(1)
            rid = href.strip("/").rsplit("/", 1)[-1]
            rows.append({
                "rid": rid,
                "href": href if href.startswith("http")
                        else f"https://{self.org.split('/')[0]}{href}",
                "title": re.sub(r"<[^>]+>", "", a.group(2)).strip(),
                "loc": re.sub(r"\s+", " ", re.sub(
                    r"<[^>]+>", " ", loc.group(1) if loc else "")).strip(),
                "date": re.sub(r"<[^>]+>", "", date.group(1)
                               if date else "").strip(),
            })
        return rows, total, html

    def _all_rows(self) -> list:
        """The full startrow walk, in-process cached. BOTH list_board and
        detail_payload call this — the details phase is a FRESH process
        (the list-populated _CACHE is empty there), so the walk must be
        re-runnable on demand."""
        key = f"j2w:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        all_rows: list = []
        total = 0
        startrow = 0
        pages = 0
        while True:
            page_rows, t, _html = self._page(startrow)
            if not page_rows:
                break
            if t:
                total = t
            pages += 1
            all_rows.extend(page_rows)
            # S31: page size varies per tenant (j2w boards
            # serve 25/page; CATL serves 20 — a fixed +25
            # would skip rows 21-25 on the 20/page dialect)
            startrow += max(len(page_rows), 1)
            if total and startrow >= total:
                break
            if pages == 1:
                page_size = max(len(page_rows), 1)
            # short page = end ONLY when the label-total is unknown
            # (a 20/page dialect's full page is 'short' vs the 25/page
            # default — the CATL case; with a parsed total the walk
            # stops via startrow >= total instead)
            if len(page_rows) < page_size and not total:
                break
            if pages > 60:
                break
        _CACHE[key] = (time.monotonic(), all_rows)
        return all_rows

    @staticmethod
    def _row_is_us(loc: str) -> bool:
        tokens = [t.strip().lower() for t in loc.split(",")]
        return bool(tokens) and tokens[-1] in J2WAdapter._US_TOKENS

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped_country = 0
        pending_detail = 0
        all_rows = self._all_rows()
        total = len(all_rows)
        for j in all_rows:
            if j["rid"] in rows:
                continue
            loc_clean = re.sub(r"\(\+?\s*\d*\s*more[^)]*\)", "",
                               j["loc"]).strip()
            multi = "more" in j["loc"]
            is_remote = "remote" in (j["loc"] + " " + j["title"]).lower()
            if geo_scope == "non_cn":
                # S31 (CATL: a 58-row DE/HU board, CN hiring runs on a
                # separate portal) — the non-CN gate, remote kept
                if _text_is_cn_sited(loc_clean) and not is_remote:
                    dropped_country += 1
                    continue
            elif country:
                if self._row_is_us(loc_clean) or multi:
                    if multi and not self._row_is_us(loc_clean):
                        pending_detail += 1
                else:
                    dropped_country += 1
                    continue
            # dates: 'Sep 24, 2026' (en_US) or '21 Sept 2026' (en_GB)
            iso = ""
            for fmt in self._DATE_FORMATS:
                try:
                    iso = datetime.strptime(j["date"], fmt).date() \
                        .isoformat()
                    break
                except ValueError:
                    continue
            label, iso = _posted_label(iso)
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "",
                "url": j["href"],
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": label,
                "postedOnIso": iso,
                "timeType": "",
                "bulletFields": [j["rid"]],
                "ats": "j2w",
            }
        meta = {"rows": len(rows), "total": total, "complete": True,
                "pages": 1, "client_filtered": dropped_country,
                "client_filtered_country": dropped_country,
                "client_filtered_time": 0,
                "detail_pending_country": pending_detail}
        print(f"[{progress_label}] j2w:{self.org}: {len(rows)} rows of "
              f"{total} ({dropped_country} non-{country or '-'} dropped,"
              f" {pending_detail} multi-loc → detail)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("/")[-1]
        if not rid:
            return None
        # resolve the detail URL via the on-demand page walk (the
        # details phase is a FRESH process — no list cache exists)
        row_url = next((r["href"] for r in self._all_rows()
                        if r.get("rid") == rid), "")
        if not row_url:
            return None
        html = _fetch_text_cached(row_url, f"ats:j2w:{self.org}:{rid}",
                                  self.cfg)
        if not html:
            return None
        title_m = re.search(
            r'itemprop="title"[^>]*>\s*(.*?)\s*</span>', html, re.S)
        desc = ""
        # the description span NESTS another span (19KB payload): a
        # naive non-greedy match stops at the inner </span> — require
        # the double close (re_B.md §2.4 + live-verified 2026-09-30)
        desc_m = re.search(
            r'itemprop="description".*?<span class="jobdescription">'
            r'(.*?)</span>\s*</span>', html, re.S)
        if desc_m:
            desc = desc_m.group(1)
        else:
            desc_m = re.search(
                r'<span[^>]*class="jobdescription">(.*?)</span>',
                html or "", re.S)
            if desc_m:
                desc = desc_m.group(1)
        locs = re.findall(r'jobGeoLocation[^>]*>\s*(.*?)\s*</span>',
                          html, re.S)
        date_m = re.search(
            r'itemprop="datePosted"[^>]+content="([^"]+)"', html)
        date_iso = ""
        if date_m:
            raw = date_m.group(1)
            try:
                date_iso = datetime.strptime(
                    raw, "%a %b %d %H:%M:%S %Z %Y").date().isoformat()
            except ValueError:
                date_iso = ""
        label, iso = _posted_label(date_iso)
        is_us = any(self._row_is_us(l) for l in locs) if locs else False
        return {
            "jobPostingInfo": {
                "title": re.sub(r"<[^>]+>", "",
                                title_m.group(1) if title_m else "").strip(),
                "location": locs[0] if locs else "",
                "additionalLocations": locs[1:],
                "jobDescription": desc,
                "timeType": "",
                "startDate": iso or date_iso,
                "externalUrl": row_url,
                "jobReqId": rid,
                "postedOn": label,
                "country": {"descriptor": "United States" if is_us
                            else None},
            },
            "hiringOrganization": {"name": ""},
            "similarJobs": [],
        }


# ── ttiproxy (S22: ttigroup.com Drupal Workday-proxy module) ───────────────
class TTIDrupalAdapter:
    """spec org = region ('US'). ttigroup.com/ttigroup/api/v1/workday/
    jobPostings?region={org}&page=1&take=1000 — unauthenticated JSON,
    full Workday-shaped rows under job_json_data INCLUDING the HTML
    description (single call for the whole region board; re_C.md §1).
    7/645 rows have primaryLocation=null (all-US by region — honest
    fallback to the jobSite descriptor)."""

    KIND = "ttiproxy"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        self.org = org or "US"
        self.cfg = cfg

    def _rows(self) -> list:
        key = f"ttiproxy:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        url = (f"https://www.ttigroup.com/ttigroup/api/v1/workday/"
               f"jobPostings?region={self.org}&page=1&take=1000"
               f"&ajax_wrapper=html")
        d = fetch_json(url, cfg=self.cfg)
        data = (d or {}).get("data")
        if not isinstance(data, list) or not data:
            raise RuntimeError(
                f"ttiproxy:{self.org}: jobPostings returned no data[] — "
                f"board dead or shape changed; refusing")
        _CACHE[key] = (time.monotonic(), data)
        return data

    @staticmethod
    def _row_country(row: dict) -> str:
        jd = (row.get("job_json_data") or {})
        loc = jd.get("primaryLocation") or {}
        a3 = str(((loc.get("country") or {}).get("alpha3Code")) or "")
        if a3.upper() == "USA":
            return TTIDrupalAdapter._US
        if a3:
            return a3
        # region=US boards: null primaryLocation rows are US jobs
        return TTIDrupalAdapter._US

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped_tt = 0
        data = self._rows()
        for row in data:
            jd = (row.get("job_json_data") or {})
            rid = str(jd.get("id") or row.get("workday_id") or "")
            if not rid:
                continue
            loc = jd.get("primaryLocation") or {}
            # null-primaryLocation fallback (7/645 rows): the jobSite
            # DESCRIPTOR (not the raw job_site id — pinned S22)
            loc_text = str(loc.get("descriptor") or
                           ((jd.get("jobSite") or {}).get("descriptor"))
                           or "")
            tt = str(((jd.get("timeType") or {}).get("descriptor"))
                     or "")
            if time_type and tt and tt.lower() != time_type.lower():
                dropped_tt += 1
                continue
            label, iso = _posted_label(str(jd.get("startDate") or ""))
            rows[rid] = {
                "reqId": rid,
                "title": str(jd.get("title") or row.get("title") or ""),
                "company": str(((jd.get("company") or {}).get("descriptor"))
                               or "Techtronic Industries"),
                "url": str(jd.get("url") or
                           (f"https://www.ttigroup.com/careers/"
                            f"career-opportunities/job-details"
                            f"?data_source=wd&job_id={rid}")),
                "externalPath": f"/{rid}",
                "locationsText": loc_text,
                "postedOn": label,
                "postedOnIso": iso,
                "timeType": tt,
                "bulletFields": [rid],
                "ats": "ttiproxy",
                "jobSite": str(((jd.get("jobSite") or {}).get("descriptor"))
                               or ""),
            }
        meta = {"rows": len(rows), "total": len(data), "complete": True,
                "pages": 1, "client_filtered": dropped_tt,
                "client_filtered_country": 0,
                "client_filtered_time": dropped_tt}
        print(f"[{progress_label}] ttiproxy:{self.org}: {len(rows)} rows "
              f"of {len(data)} listed ({dropped_tt} non-FT dropped "
              f"client-side)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("/")[-1]
        row = next((r for r in self._rows()
                    if str((r.get("job_json_data") or {}).get("id"))
                    == rid or str(r.get("workday_id")) == rid), None)
        if row is None:
            return None
        jd = row.get("job_json_data") or {}
        loc = jd.get("primaryLocation") or {}
        loc_text = str(loc.get("descriptor") or
                       ((jd.get("jobSite") or {}).get("descriptor"))
                       or "")
        sec = str(jd.get("jobDescription") or "")
        return {
            "jobPostingInfo": {
                "title": str(jd.get("title") or ""),
                "location": loc_text,
                "additionalLocations": [],
                "jobDescription": sec,
                "timeType": str(((jd.get("timeType") or {})
                                 .get("descriptor")) or ""),
                "startDate": str(jd.get("startDate") or ""),
                "externalUrl": str(jd.get("url") or ""),
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor": self._row_country(row)},
            },
            "hiringOrganization": {
                "name": str(((jd.get("company") or {}).get("descriptor"))
                            or "Techtronic Industries")},
            "similarJobs": [],
        }


# ── wuxibio (S22: WP static + /server.php AJAX mirror of SAP SF) ───────────
class WuXiBioAdapter:
    """spec org = host (www.wuxibiologics.com). POST /server.php with
    type=join_us_filterBy_sapsf (first 50 + postCount) then
    join_us_more_sapsf with cumulative postId until drained
    (re_C.md §3). country[] MUST be an array key. Detail = the WP page
    (div.applyD_right > div.text = full description)."""

    KIND = "wuxibio"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    def _post_form(self, params: list) -> Optional[dict]:
        import urllib.request
        import urllib.parse
        body = urllib.parse.urlencode(params).encode()
        req = urllib.request.Request(
            f"https://{self.org}/server.php", data=body, method="POST",
            headers={"Content-Type":
                     "application/x-www-form-urlencoded",
                     "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac "
                                   "OS X 10_15_7) AppleWebKit/537.36",
                     "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception:
            return None

    def _rows(self, country: str) -> list:
        key = f"wuxibio:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        d = self._post_form([
            ("catId", "30"), ("country[]", country),
            ("type", "join_us_filterBy_sapsf")])
        if not d or "result" not in d:
            raise RuntimeError(
                f"wuxibio:{self.org}: server.php filterBy failed — "
                f"board dead or shape changed; refusing")
        rows = list(d.get("result") or [])
        ids = [str(r.get("id")) for r in rows]
        total = int(d.get("postCount") or len(rows))
        guard = 0
        while len(rows) < total and guard < 40:
            guard += 1
            d2 = self._post_form([
                ("postId", ",".join(ids)), ("type", "join_us_more_sapsf"),
                ("catId", "30"), ("country[]", country),
                ("total", str(total))])
            if not d2:
                break
            more = list(d2.get("result") or [])
            if not more:
                break
            for r in more:
                if str(r.get("id")) not in ids:
                    ids.append(str(r.get("id")))
                    rows.append(r)
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        want = country or "all"
        rows: dict[str, dict] = {}
        data = self._rows(want)
        for r in data:
            rid = str(r.get("id") or "")
            if not rid:
                continue
            c = str(r.get("country") or "")
            if country and not workday.country_str_matches(c, country):
                continue
            label, iso = _posted_label(str(r.get("date") or ""))
            rows[rid] = {
                "reqId": rid,
                "title": str(r.get("title") or ""),
                "company": "WuXi Biologics",
                "url": str(r.get("href") or ""),
                "externalPath": f"/{rid}",
                "locationsText": c,
                "postedOn": label,
                "postedOnIso": iso,
                "timeType": "",
                "bulletFields": [rid],
                "ats": "wuxibio",
            }
        meta = {"rows": len(rows), "total": len(data), "complete": True,
                "pages": 1, "client_filtered": 0,
                "client_filtered_country": 0, "client_filtered_time": 0}
        print(f"[{progress_label}] wuxibio:{self.org}: {len(rows)} rows "
              f"of {len(data)} (country[] filter {want!r})")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("/")[-1]
        r = next((x for x in self._rows(country or "all")
                  if str(x.get("id")) == rid), None)
        if r is None:
            return None
        url = str(r.get("href") or "")
        html = _fetch_text_cached(url, f"ats:wuxibio:{self.org}:{rid}",
                                  self.cfg)
        desc = ""
        title = str(r.get("title") or "")
        m = re.search(
            r'<div class="title">([^<]*)</div>', html or "")
        if m:
            title = m.group(1).strip() or title
        m2 = re.search(r'applyD_right.*?<div class="text">(.*?)'
                       r'</div>\s*<', html or "", re.S)
        if m2:
            desc = m2.group(1)
        else:
            # broader: the .text div inside applyD_right
            m3 = re.search(
                r'<div class="applyD_right">(.*?)<div class="apply',
                html or "", re.S)
            if m3:
                seg = m3.group(1)
                m4 = re.search(r'<div class="text">(.*?)</div>\s*(?:<|$)',
                               seg, re.S)
                if m4:
                    desc = m4.group(1)
        return {
            "jobPostingInfo": {
                "title": title,
                "location": str(r.get("country") or ""),
                "additionalLocations": [],
                "jobDescription": desc,
                "timeType": "",
                "startDate": str(r.get("date") or ""),
                "externalUrl": url,
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor": str(r.get("country") or "")},
            },
            "hiringOrganization": {"name": "WuXi Biologics"},
            "similarJobs": [],
        }


# ── antintl (S22: hrcareersweb.antgroup.com social/position API) ───────────
class AntIntlAdapter:
    """spec org = bgCode ('M7892' = Ant International). POST
    hrcareersweb.antgroup.com/api/social/position/search — the US
    region filter is a HARDCODED city-code list (SUNNYVALE,USANYNYQEE,
    USADCDCWAS; country codes alone return 0), pageSize caps at 49
    (re_C.md §4). description+requirement are INLINE in rows."""

    KIND = "antintl"
    _US_REGIONS = "SUNNYVALE,USANYNYQEE,USADCDCWAS"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        self.org = org or "M7892"
        self.cfg = cfg

    def _search(self, page: int) -> dict:
        import urllib.request
        body = json.dumps({
            "language": "en", "channel": "group_official_site",
            "categories": "", "key": "",
            "regions": self._US_REGIONS, "subCategories": "",
            "pageIndex": page, "pageSize": 49,
            "bgCode": self.org}).encode()
        req = urllib.request.Request(
            "https://hrcareersweb.antgroup.com/api/social/position/search",
            data=body, method="POST", headers={
                "Content-Type": "application/json",
                "Origin": "https://www.ant-intl.com",
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X "
                              "10_15_7) AppleWebKit/537.36"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8", "replace") or "{}")

    def _rows(self) -> list:
        key = f"antintl:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        out = []
        total = None
        page = 1
        while True:
            d = self._search(page)
            if not d.get("success"):
                raise RuntimeError(
                    f"antintl:{self.org}: position/search success=false "
                    f"({d.get('errorCode')}) — refusing")
            rows = d.get("content") or []
            total = int(d.get("totalCount") or 0)
            out.extend(rows)
            if not rows or len(out) >= total or page > 20:
                break
            page += 1
        _CACHE[key] = (time.monotonic(), out)
        return out

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        data = self._rows()
        for j in data:
            rid = str(j.get("id") or "")
            if not rid:
                continue
            locs = ", ".join(str(x) for x in (j.get("workLocations")
                                              or []))
            label, iso = _posted_label(str(j.get("publishTime") or ""))
            rows[rid] = {
                "reqId": rid,
                "title": str(j.get("name") or ""),
                "company": "Ant International",
                "url": (f"https://talent.antgroup.com/off-campus-position"
                        f"?positionId={rid}&from=intl"),
                "externalPath": f"/{rid}",
                "locationsText": locs,
                "postedOn": label,
                "postedOnIso": iso,
                "timeType": "",
                "bulletFields": [rid],
                "ats": "antintl",
            }
        meta = {"rows": len(rows), "total": len(data), "complete": True,
                "pages": 1, "client_filtered": 0,
                "client_filtered_country": 0, "client_filtered_time": 0}
        print(f"[{progress_label}] antintl:{self.org}: {len(rows)} US "
              f"rows (regions filter server-side)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("/")[-1]
        j = next((x for x in self._rows() if str(x.get("id")) == rid),
                 None)
        if j is None:
            return None
        body = "\n\n".join(x for x in (
            str(j.get("description") or ""),
            str(j.get("requirement") or "")) if x)
        locs = ", ".join(str(x) for x in (j.get("workLocations") or []))
        return {
            "jobPostingInfo": {
                "title": str(j.get("name") or ""),
                "location": locs,
                "additionalLocations": [],
                "jobDescription": body,
                "timeType": "",
                "startDate": str(j.get("publishTime") or ""),
                "externalUrl": (f"https://talent.antgroup.com/"
                                f"off-campus-position?positionId={rid}"
                                f"&from=intl"),
                "jobReqId": str(j.get("code") or rid),
                "postedOn": "",
                "country": {"descriptor": self._US},
            },
            "hiringOrganization": {"name": "Ant International"},
            "similarJobs": [],
        }


# ── sanity (S22: public Content-Lake GROQ over the site's dataset) ─────────
class SanityAdapter:
    """spec org = '<projectId>/<dataset>|<slug>|<language>' (NIU:
    cd9iwvgl/production|Jobs|en-us). One GROQ fetch returns the whole
    Jobs page doc; jobs = pageBuilder textArea sections (h4 title,
    first normal block = region, rest = description, ctas[0] = PDF
    link — re_D.md §2). No reqIds exist — the PDF sha1 in the cta url
    is the stable row key."""

    KIND = "sanity"

    def __init__(self, org: str, cfg: Config):
        parts = org.split("|")
        pid_ds = parts[0].split("/")
        self.project = pid_ds[0]
        self.dataset = pid_ds[1] if len(pid_ds) > 1 else "production"
        self.slug = parts[1] if len(parts) > 1 else "Jobs"
        self.language = parts[2] if len(parts) > 2 else "en-us"
        self.cfg = cfg

    def _groq(self) -> Optional[dict]:
        key = f"sanity:{self.project}:{self.dataset}:{self.slug}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        q = (f'*[_type=="page" && slug.current=="{self.slug}" && '
             f'language=="{self.language}"][0]'
             f'{{pageBuilder, _updatedAt}}')
        import urllib.parse
        url = (f"https://{self.project}.api.sanity.io/v2024-07-15/data/"
               f"query/{self.dataset}?query="
               f"{urllib.parse.quote(q)}")
        d = fetch_json(url, cfg=self.cfg)
        result = ((d or {}).get("result") if isinstance(d, dict)
                  else None)
        if result is None:
            raise RuntimeError(
                f"sanity:{self.project}: query returned no result doc — "
                f"dataset/slug/language wrong or engine changed; "
                f"refusing")
        _CACHE[key] = (time.monotonic(), result)
        return result

    @staticmethod
    def _blocks_text(blocks: list) -> str:
        out = []
        for b in blocks or []:
            if not isinstance(b, dict):
                continue
            text = "".join(str(c.get("text") or "")
                           for c in b.get("children") or []
                           if isinstance(c, dict))
            if text:
                out.append(text)
        return "\n".join(out)

    def _sections(self) -> list:
        doc = self._groq() or {}
        out = []
        region = ""
        for section in doc.get("pageBuilder") or []:
            if not isinstance(section, dict):
                continue
            # NIU shape (re_D.md §2): the SECTION ITSELF is _type
            # 'textArea' with text[]/ctas at the section level (NOT
            # nested under a .textArea key). Region headers are the
            # textArea sections whose blocks carry an h2 but no h4.
            _type = str(section.get("_type") or "")
            ta = section if _type == "textArea" else (section.get(
                "textArea") or {})
            if not ta or not ta.get("text"):
                continue
            blocks = [b for b in (ta.get("text") or [])
                      if isinstance(b, dict)]
            h2s = [self._blocks_text([b]) for b in blocks
                   if b.get("style") == "h2"]
            h4s = [self._blocks_text([b]) for b in blocks
                   if b.get("style") == "h4"]
            normals = [self._blocks_text([b]) for b in blocks
                       if b.get("style") in (None, "normal")]
            if h2s and not h4s:
                region = h2s[0]
                continue
            if not h4s:
                continue
            title = h4s[0]
            subtitle = normals[0] if normals else ""
            desc = "\n".join(normals[1:])
            url = ""
            ctas = (ta.get("ctas") or [])
            if isinstance(ctas, dict):
                ctas = ctas.get("ctas") or []
            if ctas and isinstance(ctas[0], dict):
                url = str((((ctas[0].get("link") or {})
                            .get("url"))) or "")
            out.append({"title": title, "subtitle": subtitle,
                        "desc": desc, "url": url, "region": region,
                        "updatedAt": str(doc.get("_updatedAt") or "")})
        return out

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        sections = self._sections()
        for s in sections:
            # US rows: the section's region header or the row subtitle
            # carries the country (NIU: h2 'United States:' headers)
            blob = (s["region"] + " " + s["subtitle"]).lower()
            is_us = ("united states" in blob or "usa" in blob
                     or bool(re.search(r"\bUS\b", s["region"])))
            if country and not is_us:
                continue
            m = re.search(r"/([0-9a-f]{40})\.(?:pdf|PDF)", s["url"])
            rid = m.group(1) if m else (
                re.sub(r"\W+", "-", s["title"]).strip("-").lower())
            if rid in rows:
                continue
            rows[rid] = {
                "reqId": rid,
                "title": s["title"],
                "company": "",
                "url": s["url"],
                "externalPath": f"/{rid}",
                "locationsText": s["region"],
                "postedOn": "",
                "timeType": "",
                "bulletFields": [rid],
                "ats": "sanity",
                "region": s["region"],
            }
        meta = {"rows": len(rows), "total": len(sections),
                "complete": True, "pages": 1,
                "client_filtered": 0, "client_filtered_country": 0,
                "client_filtered_time": 0}
        print(f"[{progress_label}] sanity:{self.project}/{self.dataset}:"
              f" {len(rows)} rows of {len(sections)} sections")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("/")[-1]
        s = None
        for cand in self._sections():
            m = re.search(r"/([0-9a-f]{40})\.(?:pdf|PDF)", cand["url"])
            key = m.group(1) if m else (
                re.sub(r"\W+", "-", cand["title"]).strip("-").lower())
            if key == rid:
                s = cand
                break
        if s is None:
            return None
        return {
            "jobPostingInfo": {
                "title": s["title"],
                "location": s["region"],
                "additionalLocations": [],
                "jobDescription": (s["subtitle"] + "\n" + s["desc"]).strip(),
                "timeType": "",
                "startDate": s["updatedAt"],
                "externalUrl": s["url"],
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor": "United States"},
            },
            "hiringOrganization": {"name": ""},
            "similarJobs": [],
        }


# ── wpjobboard (S22: WordPress Simple Job Board plugin REST) ───────────────
class WPJobBoardAdapter:
    """spec org = host (www.ascentage.com). /wp-json/wp/v2/jobpost
    (public CPT) + jobpost_location taxonomy; US = the 'United States'
    term (ascentage term id 38 — resolved by NAME at runtime, not the
    id). content.rendered = full JD inline (re_D.md §4)."""

    KIND = "wpjobboard"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    def _taxonomy(self, tax: str) -> dict:
        key = f"wpjobboard:{self.org}:{tax}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        d = fetch_json(
            f"https://{self.org}/wp-json/wp/v2/{tax}?per_page=100",
            cfg=self.cfg)
        mapping = {}
        for t in d or []:
            mapping[int(t.get("id") or 0)] = str(t.get("name") or "")
        _CACHE[key] = (time.monotonic(), mapping)
        return mapping

    def _posts(self) -> list:
        key = f"wpjobboard:{self.org}:posts"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        d = fetch_json(
            f"https://{self.org}/wp-json/wp/v2/jobpost?per_page=100",
            cfg=self.cfg)
        if not isinstance(d, list):
            raise RuntimeError(
                f"wpjobboard:{self.org}: jobpost CPT not exposed — "
                f"engine changed; refusing")
        _CACHE[key] = (time.monotonic(), d)
        return d

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        locs = self._taxonomy("jobpost_location")
        cats = self._taxonomy("jobpost_category")
        posts = self._posts()
        rows: dict[str, dict] = {}
        dropped_country = 0
        for p in posts:
            rid = str(p.get("id") or "")
            if not rid:
                continue
            loc_names = [locs.get(int(t), "") for t in
                         p.get("jobpost_location") or []]
            cat_names = [cats.get(int(t), "") for t in
                         p.get("jobpost_category") or []]
            c = "; ".join(x for x in loc_names if x)
            is_us = any("united states" in x.lower()
                        for x in loc_names if x)
            if country and not is_us:
                dropped_country += 1
                continue
            title = re.sub(r"<[^>]+>", "",
                           str((p.get("title") or {}).get("rendered")
                               or "")).strip()
            label, iso = _posted_label(str(p.get("date") or ""))
            rows[rid] = {
                "reqId": rid,
                "title": title,
                "company": "",
                "url": str(p.get("link") or ""),
                "externalPath": f"/{rid}",
                "locationsText": c,
                "postedOn": label,
                "postedOnIso": iso,
                "timeType": "",
                "bulletFields": [rid],
                "ats": "wpjobboard",
                "department": "; ".join(x for x in cat_names if x),
            }
        meta = {"rows": len(rows), "total": len(posts), "complete": True,
                "pages": 1, "client_filtered": dropped_country,
                "client_filtered_country": dropped_country,
                "client_filtered_time": 0}
        print(f"[{progress_label}] wpjobboard:{self.org}: {len(rows)} "
              f"rows of {len(posts)} listed ({dropped_country} "
              f"non-{country or '-'} dropped client-side)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("/")[-1]
        p = next((x for x in self._posts()
                  if str(x.get("id")) == rid), None)
        if p is None:
            return None
        locs = self._taxonomy("jobpost_location")
        loc_names = [locs.get(int(t), "") for t in
                     p.get("jobpost_location") or []]
        c = "; ".join(x for x in loc_names if x)
        is_us = any("united states" in x.lower()
                    for x in loc_names if x)
        return {
            "jobPostingInfo": {
                "title": re.sub(r"<[^>]+>", "",
                                str((p.get("title") or {})
                                    .get("rendered") or "")).strip(),
                "location": c,
                "additionalLocations": [],
                "jobDescription": str((p.get("content") or {})
                                      .get("rendered") or ""),
                "timeType": "",
                "startDate": str(p.get("date") or ""),
                "externalUrl": str(p.get("link") or ""),
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor": self._US if is_us else None},
            },
            "hiringOrganization": {"name": ""},
            "similarJobs": [],
        }


def _slugify(text: str) -> str:
    """Stable rid for static boards that have NO server-side ids —
    the dedupe key is the (location, title) string itself (re_D.md
    Greenland/Aden/Autel class: 'dedupe by title')."""
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s[:80] or "row"


def _ld_jobposting(html: str) -> dict:
    """First schema.org JobPosting JSON-LD block in a page (the re_D
    Mandarin-Oriental / WuXi-AppTec detail contract). Returns {} when
    absent — callers treat as detail_unreachable."""
    for block in re.findall(
            r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>'
            r'(.*?)</script>', html or "", re.S):
        try:
            d = json.loads(block)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(d, dict) and d.get("@type") == "JobPosting":
            return d
    return {}


# ── greenland (S23: Drupal 7 static careers page — re_D.md §1) ─────────────
class GreenlandAdapter:
    """spec org = host (greenlandusa.com). ONE static page; jobs are a
    field-collection (per-location title lists) with NO ids, dates,
    links or descriptions. rid = slug(location|title). The dead ATS
    iframe (hrdepartment.com NXDOMAIN) is never touched."""

    KIND = "greenland"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        if not org:            # custom: grammar — host baked
            org = "greenlandusa.com"
        self.org = org
        self.cfg = cfg

    def _page(self) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/careers", f"ats:greenland:{self.org}",
            self.cfg)

    def _rows(self) -> list:
        key = f"greenland:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        html = self._page()
        rows: list[dict] = []
        blocks = re.split(
            r'class="[^"]*field-collection-item-field-current-openings',
            html)
        for block in blocks[1:]:
            lm = re.search(
                r'field-name-field-career-location.*?field-item'
                r'[^>]*>([^<]+)<', block, re.S)
            loc = (lm.group(1) if lm else "").strip()
            # ALL titles live in ONE field-items container (re_D §1:
            # 4 field-item divs per block) — scope to it, then finditer
            cm = re.search(
                r'field-name-field-position-title(.*)', block, re.S)
            titles_area = cm.group(1) if cm else ""
            for tm in re.finditer(
                    r'field-item[^>]*>([^<]+)<', titles_area):
                title = unescape(tm.group(1)).strip()
                if not (loc and title):
                    continue
                rid = _slugify(f"{loc}|{title}")
                rows.append({"rid": rid, "title": title, "loc": loc})
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        for j in self._rows():
            # greenlandusa.com = the US arm; every opening is US-side
            if country and not workday.country_str_matches(
                    "United States", country):
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "Greenland USA",
                "url": f"https://{self.org}/careers",
                "externalPath": f"/{j['rid']}",
                "locationsText": f"{j['loc']}, US",
                "postedOn": "",
                "timeType": "",
                "bulletFields": [j["rid"]],
                "ats": "greenland",
            }
        meta = {"rows": len(rows), "total": len(rows), "complete": True,
                "pages": 1, "client_filtered": 0,
                "client_filtered_country": 0,
                "client_filtered_time": 0}
        print(f"[{progress_label}] greenland:{self.org}: {len(rows)} rows "
              "(static field-collection)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        # Honest static-page contract: no per-job pages exist — the
        # description field is empty by DESIGN (titles-only board).
        return {
            "jobPostingInfo": {
                "title": r["title"],
                "location": f"{r['loc']}, US",
                "additionalLocations": [],
                "jobDescription": "",
                "timeType": "",
                "startDate": "",
                "externalUrl": f"https://{self.org}/careers",
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor": "US"},
            },
            "hiringOrganization": {"name": "Greenland USA"},
            "similarJobs": [],
        }


# ── jereh (S23: JSP board + AJAX detail fragments — re_D.md §3) ────────────
class JerehAdapter:
    """spec org = host (www.jereh-nag.com). Listing = careers.jsp static
    rows (li[data-id]); detail = GET /ext/ajax_job.jsp?flag=jobList&
    jobId=<id> HTML fragment. ALSO scrapes the sibling surface
    americanjereh.com (1 static row) for full coverage."""

    KIND = "jereh"
    _US = "United States"

    _SECONDARY = "https://www.americanjereh.com/en/service/Careers.htm"

    def __init__(self, org: str, cfg: Config):
        if not org:            # custom: grammar — host baked
            org = "www.jereh-nag.com"
        self.org = org
        self.cfg = cfg

    def _list_page(self) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/careers/careers.jsp",
            f"ats:jereh:{self.org}", self.cfg)

    def _rows(self) -> list:
        key = f"jereh:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        html = self._list_page()
        rows: list[dict] = []
        # scope to the jobs ul (nav menu <li>s ALSO carry data-id!)
        sec = re.search(
            r'<ul class="full-row"[^>]*>(.*?)</ul>', html, re.S)
        job_html = sec.group(1) if sec else html
        for m in re.finditer(
                r'<li[^>]*data-id="(\d+)"[^>]*>(.*?)</li>', job_html,
                re.S):
            rid, body = m.group(1), m.group(2)
            tm = re.search(
                r'<div class="title"[^>]*>(.*?)</div>', body, re.S)
            title = unescape(
                re.sub(r"<[^>]+>", "", tm.group(1) if tm else "")
            ).strip()
            ps = re.findall(r'<p[^>]*>(.*?)</p>', body, re.S)
            ps = [unescape(re.sub(r"<[^>]+>", "", p)).strip()
                  for p in ps]
            loc = next((p[10:].strip() for p in ps
                        if p.startswith("Location:")), "")
            loc = re.sub(r"^Jereh [^,]*( and Technologies)?,?\s*", "",
                         loc).strip() or loc
            posted = next((p[len("Release time:"):].strip() for p in ps
                           if p.startswith("Release time:")), "")
            # country from the location tail (re_D: Houston→US,
            # Remote→US-entity remote, Canada→Canada)
            tail = loc.split(",")[-1].strip().lower()
            if "canada" in tail:
                cc = "Canada"
            elif "remote" in tail or "usa" in tail:
                cc = "United States"
            else:
                cc = "United States"   # Houston, Texas default (US site)
            if "remote" in tail and "canada" not in tail:
                loc = "Remote (US)"
            rows.append({"rid": rid, "title": title, "loc": loc,
                         "posted": posted, "cc": cc})
        # secondary surface: americanjereh.com single static row
        try:
            sec = _fetch_text_resilient(
                self._SECONDARY, f"ats:jereh:americanjereh", self.cfg)
            sec_text = unescape(
                re.sub(r"<[^>]+>", " ", sec)).strip()
            if "Marketing Specialist" in sec_text:
                rows.append({"rid": "amj-cyl001",
                             "title": "Marketing Specialist",
                             "loc": "Houston, Texas",
                             "posted": "", "cc": "United States"})
        except Exception:
            pass                     # secondary surface is best-effort
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped = 0
        for j in self._rows():
            if country and not workday.country_str_matches(j["cc"], country):
                dropped += 1
                continue
            label, iso = _posted_label(
                _month_year_iso(j["posted"]))
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "Jereh Group",
                "url": (f"https://{self.org}/ext/ajax_job.jsp?"
                        f"flag=jobList&jobId={j['rid']}"
                        if j["rid"].isdigit() else self._SECONDARY),
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": label,
                "postedOnIso": iso,
                "timeType": "",
                "bulletFields": [j["rid"]],
                "ats": "jereh",
            }
        meta = {"rows": len(rows), "total": len(rows) + dropped,
                "complete": True, "pages": 1,
                "client_filtered": dropped,
                "client_filtered_country": dropped,
                "client_filtered_time": 0}
        print(f"[{progress_label}] jereh:{self.org}: {len(rows)} rows "
              f"({dropped} non-{country or '-'} dropped client-side)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        desc = ""
        if rid.isdigit():
            html = _fetch_text_resilient(
                f"https://{self.org}/ext/ajax_job.jsp?flag=jobList"
                f"&jobId={rid}", f"ats:jereh:{self.org}:{rid}", self.cfg)
            text = unescape(
                re.sub(r"<[^>]+>", "\n", html or ""))
            text = re.sub(r"\n{2,}", "\n", text).strip()
            m = re.search(r"Job Description[：:]\s*(.+)$", text, re.S)
            if m:
                desc = m.group(1).strip()
        else:                       # the americanjereh static row
            try:
                sec = _fetch_text_resilient(
                    self._SECONDARY, f"ats:jereh:americanjereh",
                    self.cfg)
                body = re.search(
                    r'(Marketing Specialist.*?)(?:</div>|$)',
                    sec or "", re.S)
                if body:
                    desc = unescape(re.sub(
                        r"<[^>]+>", " ", body.group(1)))
                    desc = re.sub(r"\s{2,}", " ", desc).strip()
            except Exception:
                pass
        return {
            "jobPostingInfo": {
                "title": r["title"],
                "location": r["loc"],
                "additionalLocations": [],
                "jobDescription": desc,
                "timeType": "",
                "startDate": _month_year_iso(r["posted"]),
                "externalUrl": (f"https://{self.org}/careers/careers.jsp"),
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor": "US"},
            },
            "hiringOrganization": {"name": "Jereh Group"},
            "similarJobs": [],
        }


def _month_year_iso(text: str) -> str:
    """"July, 2025" / "July 2025" → "2025-07-01" (month-year granularity,
    re_D Jereh class). Empty for unparseable."""
    m = re.search(r"([A-Za-z]+)\s*,?\s*(\d{4})", text or "")
    if not m:
        return ""
    months = {m_[:3].lower(): i for i, m_ in enumerate(
        ["January", "February", "March", "April", "May", "June", "July",
         "August", "September", "October", "November", "December"], 1)}
    mm = months.get(m.group(1)[:3].lower())
    if not mm:
        return ""
    return f"{int(m.group(2)):04d}-{mm:02d}-01"


# ── autelenergy (S23: Shopify PageFly accordion — re_D.md §5) ──────────────
class AutelEnergyAdapter:
    """spec org = host (autelenergy.us). Pure static PageFly accordion;
    jobs expand inline (title in Accordion.Header, full JD in
    Accordion.Content). No ids/dates/apply links — rid = slug(title)."""

    KIND = "autelenergy"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        if not org:            # custom: grammar — host baked
            org = "autelenergy.us"
        self.org = org
        self.cfg = cfg

    def _page(self) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/pages/careers",
            f"ats:autelenergy:{self.org}", self.cfg)

    def _rows(self) -> list:
        key = f"autelenergy:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        html = self._page()
        rows: list[dict] = []
        # accordion pairs in DOM order: header then content
        units = re.findall(
            r'data-pf-type="Accordion\.(?:Header|Content)"[^>]*>'
            r'(.*?)(?=data-pf-type="Accordion\.(?:Header|Content)"|'
            r'<script|\Z)', html, re.S)
        pend_title: Optional[str] = None
        for u in units:
            if pend_title is None:
                tm = re.search(r'<span[^>]*>(.*?)</span>', u, re.S)
                if tm:
                    pend_title = unescape(
                        re.sub(r"<[^>]+>", "", tm.group(1))).strip()
            else:
                body = unescape(
                    re.sub(r"<br\s*/?>", "\n", u))
                body = re.sub(r"<[^>]+>", " ", body)
                body = re.sub(r"[ \t]{2,}", " ", body).strip()
                lines = [x.strip() for x in body.split("\n")
                         if x.strip()]
                loc = next((ln for ln in lines
                            if re.search(r"–\s*United States", ln)), "")
                text = "\n".join(lines)
                rid = _slugify(pend_title)
                rows.append({"rid": rid, "title": pend_title,
                             "loc": loc or "North Carolina – United States",
                             "desc": text})
                pend_title = None
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        for j in self._rows():
            if country and not workday.country_str_matches(
                    "United States", country):
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "Autel Energy",
                "url": f"https://{self.org}/pages/careers",
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": "",
                "timeType": "",
                "bulletFields": [j["rid"]],
                "ats": "autelenergy",
            }
        meta = {"rows": len(rows), "total": len(rows), "complete": True,
                "pages": 1, "client_filtered": 0,
                "client_filtered_country": 0,
                "client_filtered_time": 0}
        print(f"[{progress_label}] autelenergy:{self.org}: {len(rows)} "
              "rows (static PageFly accordion)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        return {
            "jobPostingInfo": {
                "title": r["title"],
                "location": r["loc"],
                "additionalLocations": [],
                "jobDescription": r["desc"],
                "timeType": "",
                "startDate": "",
                "externalUrl": f"https://{self.org}/pages/careers",
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor": "US"},
            },
            "hiringOrganization": {"name": "Autel Energy"},
            "similarJobs": [],
        }


# ── aden (S23: WP hand-coded accordion — re_D.md §6) ───────────────────────
class AdenAdapter:
    """spec org = host (adengroup.com). FAQ-style accordion; the question
    string carries title+company+location ("Project Manager (PMO) -
    Akila, Remote, USA"); the answer div holds the full JD. rid =
    slug(question). US rule: USA / 'North American' → US."""

    KIND = "aden"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        if not org:            # custom: grammar — host baked
            org = "adengroup.com"
        self.org = org
        self.cfg = cfg

    def _page(self) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/career/", f"ats:aden:{self.org}",
            self.cfg)

    def _rows(self) -> list:
        key = f"aden:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        html = self._page()
        rows: list[dict] = []
        heads = re.findall(
            r'<div class="question-position"[^>]*>.*?'
            r'<p class=["\']?question-faq["\']?[^>]*>(.*?)</p>',
            html, re.S)
        answers = re.findall(
            r'<div[^>]*id="answer-(\d+)"[^>]*>(.*?)'
            r'(?:</div>\s*(?=<div class="question-position")|\Z)',
            html, re.S)
        # align by DOM order (answer N ↔ Nth question, re_D §6)
        for i, h in enumerate(heads):
            q = unescape(re.sub(r"<[^>]+>", "", h)).strip()
            body = next((a[1] for a in answers
                         if int(a[0]) == i), "")
            desc = unescape(re.sub(r"<[^>]+>", "\n", body))
            desc = re.sub(r"\n{2,}", "\n", desc).strip()
            cc = "United States" if re.search(
                r"\b(USA|U\.S\.A|North American)\b", q) else ""
            if re.search(r"\b(China|Vietnam|Shanghai|Wuxi|Hanoi)\b", q):
                cc = ""
            rows.append({"rid": _slugify(q), "title": q, "cc": cc,
                         "desc": desc})
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped = 0
        for j in self._rows():
            if country and not (j["cc"] and workday.country_str_matches(
                    j["cc"], country)):
                dropped += 1
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "Aden Group",
                "url": f"https://{self.org}/career/",
                "externalPath": f"/{j['rid']}",
                "locationsText": _aden_loc(j["title"]),
                "postedOn": "",
                "timeType": "",
                "bulletFields": [j["rid"]],
                "ats": "aden",
            }
        meta = {"rows": len(rows), "total": len(rows) + dropped,
                "complete": True, "pages": 1,
                "client_filtered": dropped,
                "client_filtered_country": dropped,
                "client_filtered_time": 0}
        print(f"[{progress_label}] aden:{self.org}: {len(rows)} rows "
              f"({dropped} non-{country or '-'} dropped client-side)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        return {
            "jobPostingInfo": {
                "title": r["title"],
                "location": _aden_loc(r["title"]),
                "additionalLocations": [],
                "jobDescription": r["desc"],
                "timeType": "",
                "startDate": "",
                "externalUrl": f"https://{self.org}/career/",
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor":
                            "US" if r["cc"] else None},
            },
            "hiringOrganization": {"name": "Aden Group"},
            "similarJobs": [],
        }


def _aden_loc(title_q: str) -> str:
    """Best-effort location from the Aden question string (the whole
    string IS the title — keep it, and surface the tail as location)."""
    m = re.search(r",\s*([A-Za-z .]+)$", title_q)
    return m.group(1).strip() if m else ""


# ── mandarinoriental (S23: Rails careers platform — re_D.md §7) ────────────
class MandarinOrientalAdapter:
    """spec org = host (careers.mandarinoriental.com). NO JSON list API;
    listing = GET /jobs/search?cities[]=<US city> ×4 (the dropdown's US
    set is exactly {Beverly Hills, Boston, Miami, New York} — 4 requests
    cover the whole US board); detail = /jobs/<slug> JSON-LD JobPosting.
    Two req-id formats (JR-xxxxx + plain integers). robots asks
    Crawl-delay 5 — the shared fetch path sleeps politely already; the
    4+29 requests per full chain stay well under budget."""

    KIND = "mandarinoriental"
    _US = "United States"
    _US_CITIES = ["New York", "Boston", "Miami", "Beverly Hills"]

    def __init__(self, org: str, cfg: Config):
        if not org:            # custom: grammar — host baked
            org = "careers.mandarinoriental.com"
        self.org = org
        self.cfg = cfg

    def _search_page(self, city: str) -> str:
        from urllib.parse import quote
        return _fetch_text_resilient(
            f"https://{self.org}/jobs/search?cities%5B%5D="
            f"{quote(city)}", f"ats:mo:{self.org}:{city}", self.cfg)

    def _rows(self) -> list:
        key = f"mandarinoriental:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        rows: list[dict] = []
        seen: set[str] = set()
        for i, city in enumerate(self._US_CITIES):
            if i:                      # robots Crawl-delay 5 — be polite
                time.sleep(1.2)        # (4 pages ≈ 4s, well under budget)
            html = self._search_page(city)
            # SILENT-EMPTY guard (re_D §7: the platform serves an
            # empty 202 anti-bot shell when throttled — raise_for_status
            # PASSES on 202). A real results page always carries the
            # "Displaying" marker; refuse to claim complete=0 rows.
            if "Displaying" not in (html or ""):
                raise RuntimeError(
                    f"mandarinoriental:{self.org}: {city} filter served "
                    "a challenge/empty shell (no 'Displaying' marker) — "
                    "board throttled or shape changed; refusing to "
                    "report 0 rows as complete")
            for m in re.finditer(
                    r'<article[^>]*job-search-results-card-col[^>]*>'
                    r'(.*?)</article>', html or "", re.S):
                card = m.group(1)
                rm = re.search(
                    r'job-component-requisition-identifier[^>]*>'
                    r'(?:\s*<[^>]+>)*\s*([^<]+)<', card)
                req = (rm.group(1) if rm else "").strip()
                tm = re.search(
                    r'<h3[^>]*job-search-results-card-title[^>]*>\s*'
                    r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', card, re.S)
                if not tm:
                    continue
                href, title = tm.group(1), unescape(
                    re.sub(r"<[^>]+>", "", tm.group(2))).strip()
                hm = re.search(
                    r'job-component-dropdown-field-2[^>]*>'
                    r'(?:\s*<[^>]+>)*\s*([^<]+)<', card)
                hotel = (hm.group(1) if hm else "").strip()
                em = re.search(
                    r'job-component-employment-type[^>]*>'
                    r'(?:\s*<[^>]+>)*\s*([^<]+)<', card)
                tt = (em.group(1) if em else "").strip()
                if not req or req in seen:
                    continue
                seen.add(req)
                url = href if href.startswith("http") \
                    else f"https://{self.org}{href}"
                rows.append({"rid": req, "title": title, "city": city,
                             "hotel": hotel, "tt": tt, "url": url})
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        n_filtered = 0
        for j in self._rows():
            if time_type and j["tt"] and j["tt"].lower() != \
                    time_type.lower():
                n_filtered += 1
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "Mandarin Oriental",
                "url": j["url"],
                "externalPath": f"/{j['rid']}",
                "locationsText": j["city"],
                "postedOn": "",
                "timeType": j["tt"],
                "bulletFields": [j["rid"]],
                "ats": "mandarinoriental",
            }
        meta = {"rows": len(rows), "total": len(rows) + n_filtered,
                "complete": True, "pages": len(self._US_CITIES),
                "client_filtered": n_filtered,
                "client_filtered_country": 0,
                "client_filtered_time": n_filtered}
        print(f"[{progress_label}] mandarinoriental:{self.org}: "
              f"{len(rows)} US rows via 4 city filters "
              f"({n_filtered} time-filtered)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        # per-row pacing: the platform's anti-bot escalates on bursts
        # (202 shells); the details phase's default sleep is too fast
        # for this board. ~0.9s/row ≈ 27s for the full 30-row board.
        time.sleep(0.9)
        html = _fetch_text_resilient(r["url"],
                                  f"ats:mo:{self.org}:{rid}", self.cfg)
        info = _ld_jobposting(html)
        if not info:
            return None
        et = info.get("employmentType")
        tt = {"FULL_TIME": "Full time", "PART_TIME": "Part time",
              "CONTRACTOR": "Contract"}.get(str(et).upper(), r["tt"])
        locs = []
        for jl in ([info.get("jobLocation")]
                   if isinstance(info.get("jobLocation"), dict)
                   else (info.get("jobLocation") or [])):
            a = ((jl or {}).get("address") or {})
            locs.append(", ".join(x for x in (
                str(a.get("addressLocality") or ""),
                str(a.get("addressRegion") or "")) if x))
        addr = (((info.get("jobLocation") or {})
                 .get("address") or {})
                if isinstance(info.get("jobLocation"), dict) else {})
        return {
            "jobPostingInfo": {
                "title": str(info.get("title") or r["title"]),
                "location": locs[0] if locs else r["city"],
                "additionalLocations": locs[1:],
                "jobDescription": str(info.get("description") or ""),
                "timeType": tt,
                "startDate": str(info.get("datePosted") or ""),
                "externalUrl": r["url"],
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor":
                            str(addr.get("addressCountry") or "US")},
            },
            "hiringOrganization": {
                "name": str(((info.get("hiringOrganization") or {})
                             .get("name")) or "Mandarin Oriental")},
            "similarJobs": [],
        }


# ── wuxiapptec (S23: Django mirror of the iCIMS board — re_D.md §8) ────────
class WuXiAppTecAdapter:
    """spec org = host (www.wuxiappteccareers.com). The mirror is the
    ONLY scrape-friendly surface (iCIMS itself serves a JS shell).
    Listing = GET /jobs/us/?page_jobs=N (20/page, 'Found N' total);
    rid = the iCIMS job id (dd after 'Job ID:'); detail = the mirror
    job page's JSON-LD. employmentType is always 'OTHER' — the Job Type
    dd (Remote/On-site/Hybrid) is the workplace type, mapped into
    locationsText."""

    KIND = "wuxiapptec"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        if not org:            # custom: grammar — host baked
            org = "www.wuxiappteccareers.com"
        self.org = org
        self.cfg = cfg

    def _page(self, n: int) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/jobs/us/?page_jobs={n}",
            f"ats:wuxiapptec:{self.org}:p{n}", self.cfg)

    def _rows(self) -> list:
        key = f"wuxiapptec:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        rows: list[dict] = []
        seen: set[str] = set()
        for n in range(1, 6):          # guard: 5 pages max (100 rows)
            html = self._page(n)
            if not html:
                break
            fm = re.search(r'Found\s*<strong>(\d+)</strong>', html)
            total = int(fm.group(1)) if fm else 0
            # the list = ul#job-list-section > li blocks (anchor + h3 +
            # a <dl> of Job ID/Category/Location/Job Type divs — the dl
            # sits BETWEEN </a> and </li>, so split li blocks, not tags)
            sec = re.search(
                r'id="job-list-section"[^>]*>(.*?)</ul>', html, re.S)
            blocks = re.split(r"<li>", sec.group(1))[1:] if sec else []
            got = 0
            for b in blocks:
                hm = re.search(r'<a href="(/job/[^"]+)"', b)
                if not hm:
                    continue
                href = hm.group(1)
                cm = re.search(r'/job/(\d+)/([^/]+)/?', href)
                site_id = cm.group(1) if cm else ""
                tm = re.search(r'<h3[^>]*>(.*?)</h3>', b, re.S)
                title = unescape(re.sub(
                    r"<[^>]+>", "", tm.group(1) if tm else "")).strip()
                jm = re.search(
                    r'<dt>Job ID:</dt>\s*<dd>([^<]+)<', b)
                job_id = (jm.group(1) if jm else "").strip()
                lm = re.search(
                    r'<dt>Location:</dt>\s*<dd>([^<]+)<', b)
                loc = (lm.group(1) if lm else "").strip()
                wm = re.search(
                    r'<dt>Job Type:</dt>\s*<dd>([^<]+)<', b)
                wtype = (wm.group(1) if wm else "").strip()
                rid = job_id or (f"site{site_id}" if site_id else "")
                if not rid or rid in seen:
                    continue
                seen.add(rid)
                rows.append({
                    "rid": rid, "site_id": site_id, "title": title,
                    "loc": loc or "United States", "wtype": wtype,
                    "url": f"https://{self.org}{href}"})
                got += 1
            if not got or (total and len(rows) >= total) or not fm:
                break
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        for j in self._rows():
            # /jobs/us/ is the US-filtered surface — every row is US
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "WuXi AppTec",
                "url": j["url"],
                "externalPath": f"/{j['rid']}",
                "locationsText":
                    f"{j['loc']} ({j['wtype']})" if j["wtype"] else j["loc"],
                "postedOn": "",
                "timeType": "",
                "bulletFields": [j["rid"]],
                "ats": "wuxiapptec",
            }
        meta = {"rows": len(rows), "total": len(rows), "complete": True,
                "pages": 1, "client_filtered": 0,
                "client_filtered_country": 0,
                "client_filtered_time": 0}
        print(f"[{progress_label}] wuxiapptec:{self.org}: {len(rows)} "
              "US rows (mirror of the iCIMS board)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        html = _fetch_text_resilient(r["url"],
                                  f"ats:wuxiapptec:{self.org}:{rid}",
                                  self.cfg)
        info = _ld_jobposting(html)
        if not info:
            return None
        jl = info.get("jobLocation")
        addr = ((jl or {}).get("address") or {}) \
            if isinstance(jl, dict) \
            else (((jl or [{}])[0] or {}).get("address") or {})
        loc = ", ".join(x for x in (
            str(addr.get("addressLocality") or ""),
            str(addr.get("addressRegion") or "")) if x) or r["loc"]
        return {
            "jobPostingInfo": {
                "title": str(info.get("title") or r["title"]),
                "location": loc,
                "additionalLocations": [],
                "jobDescription": str(info.get("description") or ""),
                "timeType": "",     # always 'OTHER' on this board
                "startDate": str(info.get("datePosted") or ""),
                "externalUrl": r["url"],
                "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor":
                            str(addr.get("addressCountry") or "US")},
            },
            "hiringOrganization": {
                "name": str(((info.get("hiringOrganization") or {})
                             .get("name")) or "WuXi AppTec")},
            "similarJobs": [],
        }


# ── blacksesame (S23: PbootCMS SSR cards — s23_ai_census/re_E.md §1) ───────
class BlackSesameAdapter:
    """spec org = host (www.blacksesame.com). One SSR page; job-card
    divs with data-department; detail = /en/join-us/<id>.html (numeric
    PbootCMS ids, unordered). div.job-type holds a DATE (misnamed).
    The Tencent WAF serves plain fetches; the resilient fallback
    covers any future escalation."""

    KIND = "blacksesame"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        if not org:
            org = "www.blacksesame.com"   # custom: grammar — host baked
        self.org = org
        self.cfg = cfg

    def _page(self) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/en/join-us/", f"ats:bs:{self.org}",
            self.cfg)

    def _rows(self) -> list:
        key = f"blacksesame:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        html = self._page()
        rows: list[dict] = []
        for m in re.finditer(
                r'<div class="job-card"[^>]*data-department="([^"]*)"'
                r'(.*?)</div>\s*(?=<div class="job-card|</div>\s*</div>'
                r'\s*</div>)', html, re.S):
            dept, body = m.group(1), m.group(2)
            tm = re.search(r'<h3 class="job-title"[^>]*>(.*?)</h3>',
                           body, re.S)
            lm = re.search(r'<div class="job-location"[^>]*>(.*?)</div>',
                           body, re.S)
            dm = re.search(
                r'<a[^>]*class="apply-btn"[^>]*href="([^"]+)"', body)
            dym = re.search(r'<div class="job-type"[^>]*>(.*?)</div>',
                            body, re.S)
            title = unescape(re.sub(r"<[^>]+>", "",
                                    tm.group(1) if tm else "")).strip()
            loc = unescape(re.sub(r"<[^>]+>", "",
                                  lm.group(1) if lm else "")).strip()
            href = dm.group(1) if dm else ""
            im = re.search(r"/(\d+)\.html", href)
            rid = im.group(1) if im else _slugify(title)
            posted = unescape(re.sub(r"<[^>]+>", "", dym.group(1)
                                     if dym else "")).strip()
            if not title:
                continue
            rows.append({
                "rid": rid, "title": title, "loc": loc, "dept": dept,
                "posted": posted if re.match(r"\d{4}-\d", posted) else "",
                "url": (f"https://{self.org}{href}" if href.startswith("/")
                        else href) or f"https://{self.org}/en/join-us/",
            })
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped = 0
        for j in self._rows():
            is_us = bool(re.search(r",\s*US\s*$", j["loc"]))
            if country and not is_us:
                dropped += 1
                continue
            label, iso = _posted_label(j["posted"] or "")
            rows[j["rid"]] = {
                "reqId": j["rid"], "title": j["title"],
                "company": "Black Sesame Technologies",
                "url": j["url"], "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"], "postedOn": label,
                "postedOnIso": iso, "timeType": "",
                "bulletFields": [j["rid"]], "ats": "blacksesame",
            }
        meta = {"rows": len(rows), "total": len(rows) + dropped,
                "complete": True, "pages": 1,
                "client_filtered": dropped,
                "client_filtered_country": dropped,
                "client_filtered_time": 0}
        print(f"[{progress_label}] blacksesame:{self.org}: {len(rows)} "
              f"rows ({dropped} non-{country or '-'} dropped)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        url = (f"https://{self.org}/en/join-us/{rid}.html"
               if rid.isdigit() else r["url"])
        html = _fetch_text_resilient(url, f"ats:bs:{self.org}:{rid}",
                                     self.cfg)
        desc = ""
        secs = re.findall(
            r'<div class="job-section"[^>]*>(.*?)</div>\s*</div>\s*'
            r'(?:<div class="job-section"|</div>)', html or "", re.S)
        for s_ in secs:
            dmm = re.search(r'<div class="job-description"[^>]*>'
                            r'(.*?)</div>', s_, re.S)
            if dmm:
                txt = unescape(re.sub(r"<[^>]+>", "\n", dmm.group(1)))
                desc += re.sub(r"\n{2,}", "\n", txt).strip() + "\n\n"
        if not desc:                     # fallback: the list snippet
            desc = ""
        return {
            "jobPostingInfo": {
                "title": r["title"], "location": r["loc"],
                "additionalLocations": [],
                "jobDescription": desc.strip(),
                "timeType": "", "startDate": r["posted"],
                "externalUrl": url, "jobReqId": rid, "postedOn": "",
                "country": {"descriptor":
                            "US" if re.search(r",\s*US\s*$", r["loc"])
                            else None},
            },
            "hiringOrganization": {
                "name": "Black Sesame Technologies"},
            "similarJobs": [],
        }


# ── ecovacsus (S23: Astro shell + Next.js data island — re_E.md §2) ────────
class EcovacsUSAdapter:
    """spec org = host (www.ecovacs.com). The /us/careers board is a
    Next SSR island inside an Astro shell: buildId is re-read from the
    HTML each run (drifts on redeploy), then
    /_next/data/<bid>/us/careers/job-list.json (+ ?page=N) lists and
    job-detail.json?id=<id> details. Detail JSON has a literal "type;"
    key (backend typo)."""

    KIND = "ecovacsus"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        if not org:
            org = "www.ecovacs.com"      # custom: grammar — host baked
        self.org = org
        self.cfg = cfg

    def _build_id(self) -> str:
        html = _fetch_text_resilient(
            f"https://{self.org}/us/careers/job-list",
            f"ats:ecovacs:{self.org}:html", self.cfg)
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)'
                      r'</script>', html or "", re.S)
        if not m:
            raise RuntimeError(
                f"ecovacsus:{self.org}: no __NEXT_DATA__ island — board "
                "shape changed; refusing")
        return str(json.loads(m.group(1)).get("buildId") or "")

    def _rows(self) -> list:
        key = f"ecovacsus:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        bid = self._build_id()
        rows: list[dict] = []
        page = 1
        while page < 10:
            url = (f"https://{self.org}/_next/data/{bid}/us/careers/"
                   f"job-list.json" + (f"?page={page}" if page > 1 else ""))
            d = fetch_json(url, cfg=self.cfg)
            # _next/data JSON root: pageProps DIRECTLY (no "props"
            # wrapper — re_E.md's path had a subtle error; live-verified)
            pd_ = ((d or {}).get("pageProps")
                   or (d or {}).get("props", {}).get("pageProps")
                   or {}).get("pageData", {})
            lst = pd_.get("list") or []
            for r in lst or []:
                rid = str(r.get("id") or "")
                if not rid:
                    continue
                rows.append({
                    "rid": rid,
                    "title": str(r.get("title") or "").strip(),
                    "tt": str(r.get("type") or "").strip(),
                    "loc": str(r.get("work_place") or "").strip(),
                    "bid": bid,
                })
            total_page = int(pd_.get("page_data", {}).get(
                "total_page", 1) or 1)
            if page >= total_page or not lst:
                break
            page += 1
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped = 0
        for j in self._rows():
            if country and not _plain_loc_in_country(
                    j["loc"], country):
                dropped += 1
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"], "title": j["title"],
                "company": "Ecovacs Robotics",
                "url": (f"https://{self.org}/us/careers/job-detail"
                        f"?id={j['rid']}"),
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"], "postedOn": "",
                "timeType": j["tt"], "bulletFields": [j["rid"]],
                "ats": "ecovacsus",
            }
        meta = {"rows": len(rows), "total": len(rows) + dropped,
                "complete": True, "pages": 1,
                "client_filtered": dropped,
                "client_filtered_country": dropped,
                "client_filtered_time": 0}
        print(f"[{progress_label}] ecovacsus:{self.org}: {len(rows)} "
              f"rows ({dropped} non-{country or '-'} dropped)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        bid = r["bid"]
        d = fetch_json(
            f"https://{self.org}/_next/data/{bid}/us/careers/"
            f"job-detail.json?id={rid}", cfg=self.cfg)
        career = (((d or {}).get("pageProps")
                   or (d or {}).get("props", {}).get("pageProps")
                   or {}).get("pageData", {})).get("career") or {}
        # NB: detail JSON uses "type;" (trailing semicolon) — backend
        # typo documented in re_E.md §2
        tt = str(career.get("type;") or career.get("type")
                 or r["tt"]).strip()
        parts = []
        for f in ("description", "responsibility",
                  "mini_qualification", "preferred_qualification"):
            v = career.get(f)
            if v:
                txt = unescape(re.sub(r"<[^>]+>", "\n", str(v)))
                txt = txt.replace("\xa0", " ")
                parts.append(re.sub(r"\n{2,}", "\n", txt).strip())
        desc = "\n\n".join(x for x in parts if x)
        loc = str(career.get("work_place") or r["loc"]).strip()
        return {
            "jobPostingInfo": {
                "title": str(career.get("title") or r["title"]).strip(),
                "location": loc, "additionalLocations": [],
                "jobDescription": desc, "timeType": tt,
                "startDate": "",
                "externalUrl": (f"https://{self.org}/us/careers/"
                                f"job-detail?id={rid}"),
                "jobReqId": rid, "postedOn": "",
                "country": {"descriptor":
                            "US" if _plain_loc_in_country(
                                loc, "United States") else None},
            },
            "hiringOrganization": {"name": "Ecovacs Robotics"},
            "similarJobs": [],
        }


# ── accutar (S23: WP page accordion, no REST CPT — re_E.md §3) ─────────────
class AccutarAdapter:
    """spec org = host (www.accutarbio.com). Jobs are PAGE CONTENT (WP
    blocks), not a CPT — no REST feed. Parse the mobile list for
    ids+links and the desktop accordion for full descriptions
    (index-aligned by data-category+data-index); locations derived
    from 3-address regexes (Cranbury/Mountain View/Bellevue)."""

    KIND = "accutar"
    _US = "United States"
    _LOCS = [
        (r"Cranbury[, ]+(?:New Jersey|NJ)", "Cranbury, NJ"),
        (r"Mountain View,? CA", "Mountain View, CA"),
        (r"Bellevue,? WA", "Bellevue, WA"),
    ]

    def __init__(self, org: str, cfg: Config):
        if not org:
            org = "www.accutarbio.com"   # custom: grammar — host baked
        self.org = org
        self.cfg = cfg

    def _page(self) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/careers/", f"ats:accutar:{self.org}",
            self.cfg)

    def _rows(self) -> list:
        key = f"accutar:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        html = self._page()
        rows: list[dict] = []
        # 1) mobile list: title -> career-detail id (mixed-quote attrs!)
        rid_by_title: dict[str, str] = {}
        for m in re.finditer(
                r"<div class=\"position-title\"[^>]*data-category=['\"]"
                r"([^'\"]*)['\"][^>]*data-index=['\"](\d+)['\"][^>]*>"
                r"\s*<a[^>]*href=\"[^\"]*career-detail\??id=(\d+)\"[^>]*>"
                r"(.*?)</a>", html, re.S):
            _cat, _idx, rid, title = m.groups()
            t = unescape(re.sub(r"<[^>]+>", "", title)).strip()
            if t:
                rid_by_title[t] = rid
        # 2) desktop cards: title + description TOGETHER in one card
        # (button.position-title + #collapse-<cat>-<n> body)
        for seg in re.split(r'<div class="card position ', html)[1:]:
            tm = re.search(
                r'<button[^>]*position-title[^>]*>(.*?)</button>',
                seg, re.S)
            title = unescape(re.sub(r"<[^>]+>", "",
                                    tm.group(1) if tm else "")).strip()
            if not title:
                continue
            dm = re.search(
                r'<div class="card-body position-requirement"[^>]*>'
                r'(.*?)</div>\s*</div>\s*</div>', seg, re.S)
            desc = ""
            if dm:
                d_ = unescape(re.sub(r"<!--.*?-->", "", dm.group(1)))
                desc = re.sub(r"<[^>]+>", "\n", d_)
                desc = re.sub(r"\n{2,}", "\n", desc).strip()
                desc = desc.replace("\xa0", " ")
            loc = ""
            # addresses line-wrap ("Bellevue,\nWA") — flatten first
            flat = re.sub(r"\s+", " ", desc or "")
            for pat, lbl in self._LOCS:
                if re.search(pat, flat):
                    loc = lbl
                    break
            rid = rid_by_title.get(title) or _slugify(title)
            rows.append({"rid": rid, "title": title,
                         "cat": "bio" if " bio" in seg[:60] else "com",
                         "desc": desc, "loc": loc})
        # 3) mobile-only rows (ids with no desktop twin) stay honest:
        # skipped — desktop carries the full text
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped = 0
        for j in self._rows():
            if country and not (j["loc"] and _plain_loc_in_country(
                    j["loc"], country)):
                dropped += 1
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"], "title": j["title"],
                "company": "Accutar Biotech",
                "url": f"https://{self.org}/career-detail/?id={j['rid']}",
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"] or "US (see description)",
                "postedOn": "", "timeType": "",
                "bulletFields": [j["rid"]], "ats": "accutar",
            }
        meta = {"rows": len(rows), "total": len(rows) + dropped,
                "complete": True, "pages": 1,
                "client_filtered": dropped,
                "client_filtered_country": dropped,
                "client_filtered_time": 0}
        print(f"[{progress_label}] accutar:{self.org}: {len(rows)} "
              f"rows ({dropped} non-{country or '-'} dropped)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        return {
            "jobPostingInfo": {
                "title": r["title"], "location": r["loc"],
                "additionalLocations": [],
                "jobDescription": r["desc"], "timeType": "",
                "startDate": "",
                "externalUrl": (f"https://{self.org}/career-detail/"
                                f"?id={rid}"),
                "jobReqId": rid, "postedOn": "",
                "country": {"descriptor":
                            "US" if r["loc"] else None},
            },
            "hiringOrganization": {"name": "Accutar Biotech"},
            "similarJobs": [],
        }


# ── hitgen (S23: ThinkPHP SSR + ?location=US filter — re_E.md §4) ──────────
class HitGenAdapter:
    """spec org = host (www.hitgen.com). No JSON; li[data-id] rows;
    detail popups at /en/careers-position-popup-<id>.html. US rule:
    rows under ?location=US (NEVER ?location=USA — dirty DB tagging,
    maps to a China row!) cross-checked against "Base in China"
    full-width-paren titles."""

    KIND = "hitgen"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        if not org:
            org = "www.hitgen.com"       # custom: grammar — host baked
        self.org = org
        self.cfg = cfg

    def _us_page(self) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/en/careers-position.html?location=US",
            f"ats:hitgen:{self.org}:us", self.cfg)

    def _all_page(self) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/en/careers-position.html",
            f"ats:hitgen:{self.org}:all", self.cfg)

    def _rows(self) -> list:
        key = f"hitgen:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        us_html = self._us_page()
        all_html = self._all_page()

        def _ids(html: str) -> set:
            return set(re.findall(
                r'<li[^>]*data-id="(\d+)"[^>]*>', html or ""))
        us_ids = _ids(us_html)
        rows: list[dict] = []
        for m in re.finditer(
                r'<li[^>]*data-id="(\d+)"[^>]*>(.*?)</li>', all_html,
                re.S):
            rid, body = m.group(1), m.group(2)
            tm = re.search(r'<div class="results-txt"[^>]*>(.*?)'
                           r'</div>', body, re.S)
            title = unescape(re.sub(r"<[^>]+>", "",
                                    tm.group(1) if tm else "")).strip()
            if not title:
                continue
            # the US filter result + the Base-in-China cross-check
            is_us = rid in us_ids and not re.search(
                r"Base in China", title)
            rows.append({"rid": rid, "title": title, "us": is_us})
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped = 0
        for j in self._rows():
            if country and not j["us"]:
                dropped += 1
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"], "title": j["title"],
                "company": "HitGen",
                "url": (f"https://{self.org}/en/careers-position-"
                        f"popup-{j['rid']}.html"),
                "externalPath": f"/{j['rid']}",
                "locationsText": "US" if j["us"] else "China",
                "postedOn": "", "timeType": "",
                "bulletFields": [j["rid"]], "ats": "hitgen",
            }
        meta = {"rows": len(rows), "total": len(rows) + dropped,
                "complete": True, "pages": 1,
                "client_filtered": dropped,
                "client_filtered_country": dropped,
                "client_filtered_time": 0}
        print(f"[{progress_label}] hitgen:{self.org}: {len(rows)} rows "
              f"({dropped} non-{country or '-'} dropped; "
              "location=US filter)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        html = _fetch_text_resilient(
            f"https://{self.org}/en/careers-position-popup-{rid}.html",
            f"ats:hitgen:{self.org}:{rid}", self.cfg)
        desc = ""
        dm = re.search(r'<div class="popup-dt"[^>]*>(.*?)</div>',
                       html or "", re.S)
        if dm:
            d_ = unescape(re.sub(r"<[^>]+>", "\n", dm.group(1)))
            desc = re.sub(r"\n{2,}", "\n", d_).strip()
        return {
            "jobPostingInfo": {
                "title": r["title"],
                "location": "US" if r["us"] else "China",
                "additionalLocations": [],
                "jobDescription": desc, "timeType": "",
                "startDate": "",
                "externalUrl": (f"https://{self.org}/en/"
                                f"careers-position.html?location=US"),
                "jobReqId": rid, "postedOn": "",
                "country": {"descriptor": "US" if r["us"] else None},
            },
            "hiringOrganization": {"name": "HitGen"},
            "similarJobs": [],
        }


# ── insilico (S23: Tilda SSR accordion — re_E.md §5) ───────────────────────
class InsilicoAdapter:
    """spec org = host (insilico.com). Tilda t849 accordion, fully
    server-rendered; scoped to the rec block (marketing noise
    elsewhere). US eligibility = the remote-global row (the mission's
    remote-friendly class); UAE rows drop under a US country filter."""

    KIND = "insilico"
    _US = "United States"
    _REC = "rec620788308"

    def __init__(self, org: str, cfg: Config):
        if not org:
            org = "insilico.com"         # custom: grammar — host baked
        self.org = org
        self.cfg = cfg

    def _page(self) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/careers", f"ats:insilico:{self.org}",
            self.cfg)

    def _rows(self) -> list:
        key = f"insilico:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        html = self._page()
        m = re.search(r'id="' + self._REC + r'"(.*?)<!--/ record -->'
                      r'|id="' + self._REC + r'"(.*)', html or "", re.S)
        scope = (m.group(1) or m.group(2)) if m else (html or "")
        rows: list[dict] = []
        for hm in re.finditer(
                r'<div class="t849__header\s*"[^>]*>(.*?)</div>\s*'
                r'<div class="t849__content"[^>]*>(.*?)(?=<div '
                r'class="t849__wrapper"|$)', scope, re.S):
            head, body = hm.group(1), hm.group(2)
            tm2 = re.search(
                r'<span class="t849__title[^"]*"[^>]*>(.*?)</span>',
                head, re.S)
            title = unescape(re.sub(
                r"<[^>]+>", "", tm2.group(1) if tm2 else head)).strip()
            title = re.sub(r"\s+", " ", title)
            dm = re.search(
                r'<div class="t849__text [^"]*"[^>]*>(.*?)'
                r'(?=</div>\s*</div>\s*<div|</div>\s*</div>\s*$)'
                r'|<div class="t849__text"[^>]*>(.*?)'
                r'(?=</div>\s*</div>\s*<div|</div>\s*$)',
                body, re.S)
            desc_raw = (dm.group(1) or dm.group(2)) if dm else ""
            desc = ""
            if dm:
                d_ = unescape(re.sub(r"<[^>]+>", "\n", desc_raw))
                desc = re.sub(r"\n{2,}", "\n", d_
                              ).strip().replace("\xa0", " ")
            pm = re.search(r"Place of work[:\s]*(.*?)(?:\n|\.|$)",
                           desc or "")
            place = (pm.group(1).strip() if pm else "")
            rid = _slugify(title)
            rows.append({"rid": rid, "title": title, "desc": desc,
                         "place": place})
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped = 0
        for j in self._rows():
            # US eligibility: remote-global rows (remote-friendly
            # mission class); explicit non-US places drop
            remote_global = re.search(
                r"remote,? open globally", j["place"], re.I)
            if country and not remote_global:
                dropped += 1
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"], "title": j["title"],
                "company": "Insilico Medicine",
                "url": f"https://{self.org}/careers",
                "externalPath": f"/{j['rid']}",
                "locationsText": j["place"] or "Remote (global)",
                "postedOn": "", "timeType": "",
                "bulletFields": [j["rid"]], "ats": "insilico",
            }
        meta = {"rows": len(rows), "total": len(rows) + dropped,
                "complete": True, "pages": 1,
                "client_filtered": dropped,
                "client_filtered_country": dropped,
                "client_filtered_time": 0}
        print(f"[{progress_label}] insilico:{self.org}: {len(rows)} "
              f"rows ({dropped} non-remote-global dropped)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        return {
            "jobPostingInfo": {
                "title": r["title"],
                "location": r["place"] or "Remote (global)",
                "additionalLocations": [],
                "jobDescription": r["desc"], "timeType": "",
                "startDate": "",
                "externalUrl": f"https://{self.org}/careers",
                "jobReqId": rid, "postedOn": "",
                "country": {"descriptor":
                            "Remote" if re.search(
                                r"remote,? open globally", r["place"],
                                re.I) else None},
            },
            "hiringOrganization": {"name": "Insilico Medicine"},
            "similarJobs": [],
        }


# ── orbbec (S23: Elementor inline-JD static page — the S21 catalog
#    class, upgraded to wire per the adj-5 evidence) ───────────────────
class OrbbecAdapter:
    """spec org = host (www.orbbec.com). Jobs are inline text-editor
    widgets: '<p><strong>TITLE</strong></p>' followed by Job
    Responsibilities/Requirements + a resume address. US evidence =
    the resume address (Troy MI — the LCA employer's address). No
    ids/dates; rid = slug(title)."""

    KIND = "orbbec"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        if not org:
            org = "www.orbbec.com"       # custom: grammar — host baked
        self.org = org
        self.cfg = cfg

    def _page(self) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/careers/", f"ats:orbbec:{self.org}",
            self.cfg)

    def _rows(self) -> list:
        key = f"orbbec:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        html = self._page()
        # strip scripts/styles FIRST — the last block would otherwise
        # absorb the page tail (CSS/JS noise, false US matches)
        html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.S)
        html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.S)
        rows: list[dict] = []
        # job blocks: <p><strong>Title</strong></p> then the body until
        # the next <p><strong> (Elementor wraps each job in its own
        # text-editor widget; titles are the bold-lead paragraphs)
        blocks = re.split(r'<p>\s*<strong>', html)
        cur: Optional[dict] = None
        for b in blocks[1:]:
            tm = re.match(r'([^<]{3,120})</strong>\s*</p>', b)
            head = unescape(tm.group(1)).strip() if tm else ""
            is_job_title = bool(re.search(
                r'(engineer|developer|manager|scientist|designer'
                r'|specialist|director|analyst|architect|intern|sales'
                r'|marketing|technician|consultant|lead)', head, re.I))
            txt = unescape(re.sub(r"<[^>]+>", "\n", b))
            txt = re.sub(r"\n{2,}", "\n", txt).strip()
            txt = txt.replace("\xa0", " ")
            if is_job_title and head:
                if cur:
                    rows.append(cur)
                cur = {"rid": _slugify(head), "title": head,
                       "desc": txt}
            elif cur is not None:
                # section blocks (Job Responsibilities:, requirements,
                # address) MERGE into the current job
                cur["desc"] += "\n" + txt
        if cur:
            rows.append(cur)
        # classify AFTER merging — trim the FOOTER first (the last
        # job's desc absorbs page-tail marketing/footer text where the
        # resume address repeats and would misclassify it)
        for r in rows:
            d = re.split(
                r"Terms and Conditions|Stay updated|粤ICP备|"
                r"Facebook-f\s*Linkedin|North America 2800",
                r["desc"])[0]
            r["desc"] = d.strip()
            r["us"] = bool(re.search(
                r"(?:Troy\s*,?\s*MI|Livernois|,\s*[A-Z]{2}\s+\d{5}"
                r"|United States)", d))
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped = 0
        for j in self._rows():
            if country and not j["us"]:
                dropped += 1
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"], "title": j["title"],
                "company": "Orbbec",
                "url": f"https://{self.org}/careers/",
                "externalPath": f"/{j['rid']}",
                "locationsText": "US" if j["us"] else "See description",
                "postedOn": "", "timeType": "",
                "bulletFields": [j["rid"]], "ats": "orbbec",
            }
        meta = {"rows": len(rows), "total": len(rows) + dropped,
                "complete": True, "pages": 1,
                "client_filtered": dropped,
                "client_filtered_country": dropped,
                "client_filtered_time": 0}
        print(f"[{progress_label}] orbbec:{self.org}: {len(rows)} rows "
              f"({dropped} non-{country or '-'} dropped; inline-JD "
              "address classification)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        return {
            "jobPostingInfo": {
                "title": r["title"],
                "location": "US" if r["us"] else "See description",
                "additionalLocations": [],
                "jobDescription": r["desc"], "timeType": "",
                "startDate": "",
                "externalUrl": f"https://{self.org}/careers/",
                "jobReqId": rid, "postedOn": "",
                "country": {"descriptor": "US" if r["us"] else None},
            },
            "hiringOrganization": {"name": "Orbbec"},
            "similarJobs": [],
        }


# ── visionnav (S23: SSR data.php list + detail pages — adj-6) ──────────────
class VisionNavAdapter:
    """spec org = host (www.visionnav.com). data.php = the SSR jobs
    list (19 recruiting-item cards: title h4 + 'Product | <loc> |
    Social Recruitment | <date>' meta + detail<N>.html links). US rule
    from the meta location token (North America / USA / Remote,US)."""

    KIND = "visionnav"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        if not org:
            org = "www.visionnav.com"     # custom: grammar — host baked
        self.org = org
        self.cfg = cfg

    def _page(self) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/about/data.php",
            f"ats:visionnav:{self.org}", self.cfg)

    def _rows(self) -> list:
        key = f"visionnav:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        html = self._page()
        rows: list[dict] = []
        for m in re.finditer(
                r'<div class="recruiting-item"[^>]*>\s*<a href="'
                r'(detail\d+\.html)"[^>]*>(.*?)</a>', html, re.S):
            href, body = m.groups()
            tm = re.search(r'<h4[^>]*>(.*?)</h4>', body, re.S)
            mm = re.search(r'<div class="text-2[^"]*"[^>]*>(.*?)'
                           r'</div>', body, re.S)
            title = unescape(re.sub(r"<[^>]+>", "",
                                    tm.group(1) if tm else "")).strip()
            meta = unescape(re.sub(r"<[^>]+>", " ",
                                   mm.group(1) if mm else "")).strip()
            parts = [p.strip() for p in meta.split("|")]
            loc = parts[1] if len(parts) >= 2 else ""
            posted = parts[-1] if parts and re.match(
                r"\d{4}\.", parts[-1]) else ""
            is_us = bool(re.search(
                r"North America|USA|Remote,\s*US\b|United States", loc))
            if not title:
                continue
            rows.append({"rid": href.replace(".html", ""),
                         "title": title, "loc": loc or "See meta",
                         "posted": posted, "us": is_us,
                         "url": f"https://{self.org}/about/{href}"})
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped = 0
        for j in self._rows():
            if country and not j["us"]:
                dropped += 1
                continue
            label, iso = _posted_label(_dotdate_iso(j["posted"]))
            rows[j["rid"]] = {
                "reqId": j["rid"], "title": j["title"],
                "company": "VisionNav Robotics",
                "url": j["url"], "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"], "postedOn": label,
                "postedOnIso": iso, "timeType": "",
                "bulletFields": [j["rid"]], "ats": "visionnav",
            }
        meta = {"rows": len(rows), "total": len(rows) + dropped,
                "complete": True, "pages": 1,
                "client_filtered": dropped,
                "client_filtered_country": dropped,
                "client_filtered_time": 0}
        print(f"[{progress_label}] visionnav:{self.org}: {len(rows)} "
              f"rows ({dropped} non-{country or '-'} dropped)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        html = _fetch_text_resilient(r["url"],
                                     f"ats:visionnav:{self.org}:{rid}",
                                     self.cfg)
        desc = ""
        dm = re.search(r'<div class="recruiting-detail[^"]*"'
                       r'[^>]*>(.*?)</div>\s*</div>', html or "", re.S)
        if not dm:
            dm = re.search(
                r'Position</[^>]+>(.*?)</div>\s*</div>', html or "",
                re.S)
        if dm:
            d_ = unescape(re.sub(r"<[^>]+>", "\n", dm.group(1)))
            desc = re.sub(r"\n{2,}", "\n", d_).strip()
        if not desc:               # whole-body fallback (scoped page)
            body = re.sub(r"<script[^>]*>.*?</script>", "",
                          html or "", flags=re.S)
            d_ = unescape(re.sub(r"<[^>]+>", "\n", body))
            desc = re.sub(r"\n{2,}", "\n", d_).strip()[:6000]
        return {
            "jobPostingInfo": {
                "title": r["title"], "location": r["loc"],
                "additionalLocations": [],
                "jobDescription": desc, "timeType": "",
                "startDate": _dotdate_iso(r["posted"]),
                "externalUrl": r["url"], "jobReqId": rid,
                "postedOn": "",
                "country": {"descriptor": "US" if r["us"] else None},
            },
            "hiringOrganization": {"name": "VisionNav Robotics"},
            "similarJobs": [],
        }


def _dotdate_iso(text: str) -> str:
    """"2026.03.31" → "2026-03-31" (the VisionNav dot-date format)."""
    m = re.search(r"(\d{4})\.(\d{1,2})\.(\d{1,2})", text or "")
    if not m:
        return ""
    return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-" \
           f"{int(m.group(3)):02d}"


# ── verisilicon (S23: Careers page divUSTabsItem h3 sections — adj-6) ─────
class VeriSiliconAdapter:
    """spec org = host (www.verisilicon.com). The Careers page's US tab
    (divUSTabsItem) renders jobs as careertabcont blocks: h3 title +
    opencareercont description; email apply (US.HR@). 2 live US roles
    (the adj note's 4 counted description bullets as roles)."""

    KIND = "verisilicon"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        if not org:
            org = "www.verisilicon.com"   # custom: grammar — host baked
        self.org = org
        self.cfg = cfg

    def _page(self) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/en/Careers", f"ats:vs:{self.org}",
            self.cfg)

    def _rows(self) -> list:
        key = f"verisilicon:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        html = self._page()
        i = html.find("divUSTabsItem")
        seg = html[i:] if i >= 0 else ""
        rows: list[dict] = []
        for m in re.finditer(
                r'<div class="careertabcont">(.*?)(?=<div class='
                r'"careertabcont">|</div>\s*</div>\s*</div>\s*</div>)',
                seg, re.S):
            blk = m.group(1)
            tm = re.search(r'<h3>([^<]+)</h3>', blk)
            title = unescape(tm.group(1)).strip() if tm else ""
            if not title:
                continue
            d_ = unescape(re.sub(r"<[^>]+>", "\n", blk))
            desc = re.sub(r"\n{2,}", "\n", d_).strip()
            desc = desc.replace("\xa0", " ")
            # drop the leading title echo in the description
            desc = re.sub(r"^\s*" + re.escape(title) + r"\s*", "", desc)
            rows.append({"rid": _slugify(title), "title": title,
                         "desc": desc})
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        for j in self._rows():      # the /en US tab IS the US board
            rows[j["rid"]] = {
                "reqId": j["rid"], "title": j["title"],
                "company": "VeriSilicon",
                "url": f"https://{self.org}/en/Careers",
                "externalPath": f"/{j['rid']}",
                "locationsText": "San Jose, CA",
                "postedOn": "", "timeType": "",
                "bulletFields": [j["rid"]], "ats": "verisilicon",
            }
        meta = {"rows": len(rows), "total": len(rows), "complete": True,
                "pages": 1, "client_filtered": 0,
                "client_filtered_country": 0,
                "client_filtered_time": 0}
        print(f"[{progress_label}] verisilicon:{self.org}: {len(rows)} "
              "US rows (en/Careers divUS tab)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        return {
            "jobPostingInfo": {
                "title": r["title"], "location": "San Jose, CA",
                "additionalLocations": [],
                "jobDescription": r["desc"], "timeType": "",
                "startDate": "",
                "externalUrl": f"https://{self.org}/en/Careers",
                "jobReqId": rid, "postedOn": "",
                "country": {"descriptor": "US"},
            },
            "hiringOrganization": {"name": "VeriSilicon"},
            "similarJobs": [],
        }


# ── uniview (S23: US careers page div.li blocks — adj-6) ───────────────────
class UniviewAdapter:
    """spec org = host (www.uniview.com). /us/About_Us/Career/ renders
    div.li blocks: div.tit-20 title ('Sales Engineer(Based in
    USA/Canada)') + body with description and 'Base in: USA/Canada'.
    US rule: 'Based in USA' / 'Base in: USA' in title or body."""

    KIND = "uniview"
    _US = "United States"

    def __init__(self, org: str, cfg: Config):
        if not org:
            org = "www.uniview.com"       # custom: grammar — host baked
        self.org = org
        self.cfg = cfg

    def _page(self) -> str:
        return _fetch_text_resilient(
            f"https://{self.org}/us/About_Us/Career/",
            f"ats:uniview:{self.org}", self.cfg)

    def _rows(self) -> list:
        key = f"uniview:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        html = self._page()
        rows: list[dict] = []
        # split on the li openers (nested divs make close-matching
        # unreliable; each segment runs to the next li or page end)
        for blk in re.split(r'<div class="li\w*">', html)[1:]:
            blk = blk.split('<div class="page')[0]
            tm = re.search(r'<div class="tit-20"[^>]*>(.*?)</div>',
                           blk, re.S)
            title = unescape(re.sub(r"<[^>]+>", "",
                                    tm.group(1) if tm else "")).strip()
            if not title:
                continue
            d_ = unescape(re.sub(r"<[^>]+>", "\n", blk))
            desc = re.sub(r"\n{2,}", "\n", d_).strip()
            desc = desc.replace("\xa0", " ")
            is_us = bool(re.search(r"Bas(?:e|ed) in[:\s]*USA",
                                   title + " " + desc))
            rows.append({"rid": _slugify(title), "title": title,
                         "desc": desc, "us": is_us})
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped = 0
        for j in self._rows():
            if country and not j["us"]:
                dropped += 1
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"], "title": j["title"],
                "company": "Uniview",
                "url": f"https://{self.org}/us/About_Us/Career/",
                "externalPath": f"/{j['rid']}",
                "locationsText": "USA/Canada" if j["us"]
                else "See description",
                "postedOn": "", "timeType": "",
                "bulletFields": [j["rid"]], "ats": "uniview",
            }
        meta = {"rows": len(rows), "total": len(rows) + dropped,
                "complete": True, "pages": 1,
                "client_filtered": dropped,
                "client_filtered_country": dropped,
                "client_filtered_time": 0}
        print(f"[{progress_label}] uniview:{self.org}: {len(rows)} rows "
              f"({dropped} non-{country or '-'} dropped)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        r = next((x for x in self._rows() if x["rid"] == rid), None)
        if r is None:
            return None
        return {
            "jobPostingInfo": {
                "title": r["title"],
                "location": "USA/Canada" if r["us"] else "See description",
                "additionalLocations": [],
                "jobDescription": r["desc"], "timeType": "",
                "startDate": "",
                "externalUrl": (f"https://{self.org}/us/About_Us/"
                                f"Career/"),
                "jobReqId": rid, "postedOn": "",
                "country": {"descriptor": "US" if r["us"] else None},
            },
            "hiringOrganization": {"name": "Uniview"},
            "similarJobs": [],
        }


class DifyAdapter:
    """spec org = the supabase project ref (join.dify.ai/roles.html embeds
    GET https://<ref>.supabase.co/functions/v1/public-jobs?lang=en — the
    S24 live-board contract). Jobs carry id/title/department/location/
    work_site/seniority/employment_type/content/benefits/created_at.
    Location dialect (the page's own getCountries()): ' / ' segments;
    if ANY segment has a comma those are 'Country, City', else each bare
    segment is a country; Remote/Hybrid segments never yield countries.
    US rule: country == 'USA'. Apply = mailto:joinus@dify.ai (no per-job
    detail page; externalUrl = the roles page)."""

    KIND = "dify"

    def __init__(self, org: str, cfg: Config):
        if not org:
            org = "qcnurokxgtyuimuixztr"      # custom: grammar — ref baked
        self.org = org
        self.cfg = cfg

    def _jobs(self) -> list:
        key = f"dify:{self.org}"
        cached = _CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _CACHE_TTL:
            return cached[1]
        url = (f"https://{self.org}.supabase.co/functions/v1/"
               "public-jobs?lang=en")
        import urllib.request
        req = urllib.request.Request(url, headers={
            "Accept": "application/json",
            "User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        jobs = data.get("jobs") if isinstance(data, dict) else data
        jobs = [j for j in (jobs or []) if isinstance(j, dict)]
        _CACHE[key] = (time.monotonic(), jobs)
        return jobs

    @staticmethod
    def _countries(loc: str) -> list:
        if not loc:
            return ["Other"]
        parts = [p.strip() for p in loc.split("/")]
        has_comma = any("," in p for p in parts)
        out: list = []
        for p in parts:
            if not p or re.match(r"^(remote|hybrid)$", p, re.I):
                continue
            country = (p.split(",")[0].strip() if (has_comma and "," in p)
                       else (p if not has_comma else None))
            if country and country not in out:
                out.append(country)
        return out or ["Other"]

    def _row_of(self, j: dict) -> dict:
        loc = str(j.get("location") or "")
        countries = self._countries(loc)
        is_us = any(c.upper() in ("USA", "UNITED STATES", "U.S.")
                    for c in countries)
        content = str(j.get("content") or "")
        desc = unescape(re.sub(r"<[^>]+>", "\n", content))
        desc = re.sub(r"\n{2,}", "\n", desc).strip() or "(see posting)"
        rid = str(j.get("id") or _slugify(str(j.get("title") or "")))
        return {"rid": rid, "title": str(j.get("title") or ""),
                "desc": desc, "us": is_us, "loc": loc,
                "dept": str(j.get("department") or ""),
                "work": str(j.get("employment_type") or
                            j.get("work_site") or "")}

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list"
                   ) -> tuple[dict[str, dict], dict]:
        rows: dict[str, dict] = {}
        dropped = 0
        for j in self._jobs():
            r = self._row_of(j)
            if country and not r["us"]:
                dropped += 1
                continue
            rows[r["rid"]] = {
                "reqId": r["rid"], "title": r["title"],
                "company": "Dify (LangGenius)",
                "url": f"https://join.dify.ai/roles.html",
                "externalPath": f"/{r['rid']}",
                "locationsText": r["loc"] or "See posting",
                "postedOn": str(j.get("created_at") or "")[:10],
                "timeType": r["work"],
                "bulletFields": [r["rid"]], "ats": "dify",
            }
        meta = {"rows": len(rows), "total": len(rows) + dropped,
                "complete": True, "pages": 1,
                "client_filtered": dropped,
                "client_filtered_country": dropped,
                "client_filtered_time": 0}
        print(f"[{progress_label}] dify:{self.org}: {len(rows)} rows "
              f"({dropped} non-{country or '-'} dropped)")
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._jobs()
                  if str(x.get("id")) == rid), None)
        if j is None:
            return None
        r = self._row_of(j)
        return {
            "jobPostingInfo": {
                "title": r["title"],
                "location": r["loc"] or "See posting",
                "additionalLocations": [],
                "jobDescription": r["desc"],
                "timeType": r["work"],
                "startDate": "",
                "externalUrl": "https://join.dify.ai/roles.html",
                "jobReqId": rid,
                "postedOn": str(j.get("created_at") or "")[:10],
                "country": {"descriptor": "US" if r["us"] else None},
            },
            "hiringOrganization": {"name": "Dify (LangGenius)"},
            "similarJobs": [],
        }


# ── S30 RE wave (5 new classes; contracts live-pinned 2026-10-10 —
#    audit/s30_fetchkit_probes.md + samples in audit/s30_fetchkit_samples/)


class SmartRecruitersAdapter:
    """ats:smartrecruiters:{org} — api.smartrecruiters.com/v1/companies/
    {org}/postings (public, no auth). The S29 count-artifact lesson: a
    200 with totalFound=0 means DEAD — titles are the only identity
    proof (the 'conflux' lorem-ipsum placeholder posting).

    Field map (live-pinned 2026-10-10 on ZaiLabUSLLC1, 14 postings):
      reqId            id (numeric string)
      title            name
      url              https://careers.smartrecruiters.com/{org}/{id}
      locationsText    location.fullLocation ('Cambridge, MA, United States')
      country          location.country — STRUCTURED ISO alpha-2 lowercase
                       ('us') — AUTHORITATIVE (the S13 lesson: never
                       classify from free text when a structured field
                       exists); upper-cased here.
      timeType         typeOfEmployment.label ('Full-time' → _TT)
      departments      department.label + function.label
      postedOn         releasedDate (EXACT ISO)
      remoteType       location.remote → 'remote'; location.hybrid →
                       'hybrid' (workplaceTypes is usually null)
    geo_scope non_cn: country != CN/CHN OR location.remote.
    Detail: jobAd.sections.{jobDescription,qualifications}.text.
    """

    KIND = "smartrecruiters"
    _BASE = "https://api.smartrecruiters.com/v1/companies"
    _PAGE = 50
    _MAX_PAGES = 40          # 2,000 postings — the board-size guard

    def __init__(self, org: str, cfg: Config):
        self.org = org
        self.cfg = cfg

    def _jobs(self) -> list[dict]:
        key = f"smartrecruiters:{self.org}"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        jobs: list[dict] = []
        offset = 0
        total = None
        for _page in range(self._MAX_PAGES):
            url = (f"{self._BASE}/{self.org}/postings"
                   f"?limit={self._PAGE}&offset={offset}")
            d = fetch_json(url, cfg=self.cfg)
            if not isinstance(d, dict) or not isinstance(
                    d.get("content"), list):
                raise RuntimeError(
                    f"smartrecruiters:{self.org}: {url}: unexpected "
                    f"payload (no content list)")
            batch = d["content"]
            jobs.extend(batch)
            total = d.get("totalFound") or total
            offset += self._PAGE
            if total is not None and offset >= int(total):
                break
            if not batch:
                break
        _CACHE[key] = (time.monotonic(), jobs)
        return jobs

    def _country(self, job: dict) -> str:
        return str((job.get("location") or {}).get("country")
                   or "").strip().upper()

    def _time_type(self, job: dict) -> str:
        v = str((job.get("typeOfEmployment") or {}).get("label")
                or "").strip()
        return _TT.get(v.lower(), v) if v else ""

    @staticmethod
    def _remote_flag(job: dict) -> bool:
        loc = job.get("location") or {}
        return bool(loc.get("remote")) or bool(loc.get("hybrid"))

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        jobs = self._jobs()
        rows: dict[str, dict] = {}
        dropped_country = dropped_tt = kept_remote = 0
        for job in jobs:
            rid = str(job.get("id") or "")
            if not rid or rid in rows:
                continue
            tt = self._time_type(job)
            if time_type and tt and tt.lower() != time_type.lower():
                dropped_tt += 1
                continue
            c = self._country(job)
            loc = job.get("location") or {}
            loc_text = str(loc.get("fullLocation") or "")
            is_remote = self._remote_flag(job)
            if geo_scope == "non_cn":
                # D-S27-2: structured ISO code authoritative; remote kept
                if c:
                    cn_sited = (c in ("CN", "CHN")
                                or workday.country_str_matches(c, "china"))
                else:
                    cn_sited = _text_is_cn_sited(loc_text)
                if cn_sited and not is_remote:
                    dropped_country += 1
                    continue
            elif country:
                match = (workday.country_str_matches(c, country)
                         if c else _plain_loc_in_country(loc_text, country))
                if not match:
                    if include_remote and is_remote:
                        kept_remote += 1
                    else:
                        dropped_country += 1
                        continue
            label, iso = _posted_label(job.get("releasedDate"))
            deps = [str(x.get("label") or "") for x in
                    (job.get("department"), job.get("function"))
                    if isinstance(x, dict) and x.get("label")]
            rt = ""
            if loc.get("remote"):
                rt = "remote"
            elif loc.get("hybrid"):
                rt = "hybrid"
            rows[rid] = {
                "reqId": rid,
                "title": job.get("name") or "",
                "company": self.org,
                "url": (f"https://careers.smartrecruiters.com/"
                        f"{self.org}/{rid}"),
                "externalPath": f"/{rid}",
                "locationsText": loc_text,
                "postedOn": label,
                "timeType": tt,
                "bulletFields": [rid],
                "ats": "smartrecruiters",
                "firstPublishedIso": iso,
                "departments": deps,
                "countries": [c] if c else [],
                "remoteType": rt,
            }
        meta = {
            "complete": True, "total": len(jobs),
            "pages": max(1, (len(jobs) + self._PAGE - 1) // self._PAGE),
            "country_client": False,
            "client_filtered": dropped_country + dropped_tt,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "",
            "ats": "smartrecruiters",
        }
        print(f"[{progress_label}] smartrecruiters:{self.org}: "
              f"{len(rows)} rows"
              + (f" ({dropped_country} non-{country} + {dropped_tt} "
                 f"non-{time_type} dropped client-side)"
                 if (country or time_type) else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        job = next((x for x in self._jobs()
                    if str(x.get("id")) == rid), None)
        if job is None:
            return None
        if time_type:
            tt0 = self._time_type(job)
            if tt0 and tt0.lower() != time_type.lower():
                return None
        try:
            d = fetch_json(f"{self._BASE}/{self.org}/postings/{rid}",
                           cfg=self.cfg)
        except Exception:
            d = {}
        if not isinstance(d, dict):
            d = {}
        sections = ((d.get("jobAd") or {}).get("sections") or {})
        desc = " ".join(
            str((sections.get(k) or {}).get("text") or "")
            for k in ("jobDescription", "qualifications",
                      "aboutTheCompany")) if sections else ""
        if not desc:
            desc = str(job.get("jobAdSnippet") or "")
        label, iso = _posted_label(job.get("releasedDate"))
        c = self._country(job)
        loc = job.get("location") or {}
        tt = self._time_type(job)
        return {
            "jobPostingInfo": {
                "title": job.get("name") or "",
                "location": str(loc.get("fullLocation") or ""),
                "additionalLocations": [],
                "jobDescription": desc,
                "timeType": tt,
                "startDate": "",
                "externalUrl": (f"https://careers.smartrecruiters.com/"
                                f"{self.org}/{rid}"),
                "jobReqId": rid,
                "postedOn": label,
                "country": {"descriptor": c} if c else None,
            },
            "hiringOrganization": {"name": self.org},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }


class TrakstarAdapter:
    """ats:trakstar:{host} — midea.hire.trakstar.com (Trakstar Hire,
    ex-Recruiterbox). Server-rendered HTML list + schema.org JobPosting
    ld+json on detail pages.

    Field map (live-pinned 2026-10-10 on midea, 49 postings):
      reqId            the /jobs/{rid}/ slug ('fk0zowq')
      title            h3.js-job-list-opening-name
      locationsText    meta-job-location-{city,state,country} spans →
                       'Dallas, Texas, United States'
      country          the country span — phrase text ('United States')
      timeType         js-job-list-opening-meta span ('Full-time' → _TT)
      postedOn         NOT SERVED on the list — honest ''; the detail
                       ld+json datePosted is EXACT ISO
    geo_scope non_cn: country-span/CJK classification + remote token.
    """

    KIND = "trakstar"

    def __init__(self, org: str, cfg: Config):
        self.org = org.rstrip("/")
        self.cfg = cfg

    def _html(self, page: int = 1) -> str:
        # S30 live-probe: the pager is ?p=N (page=2 is IGNORED by the
        # server — same first page; p=2 serves the next 25). Walk while
        # NEW rids appear (the 'Open' badge can exceed one page).
        url = f"https://{self.org}/"
        if page > 1:
            url += f"?p={page}"
        return _fetch_text_cached(
            url, f"ats:trakstar:{self.org}:p{page}", self.cfg)

    def _rows(self) -> list[dict]:
        key = f"trakstar:{self.org}"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        rows: list[dict] = []
        seen: set[str] = set()
        for page in range(1, 31):
            html = self._html(page)
            new_here = 0
            for m in re.finditer(
                    r'js-careers-page-job-list-item"[^>]*?'
                    r'data-href="(/jobs/([^/"]+)/)"(.*?)'
                    r'(?=js-careers-page-job-list-item|\Z)', html, re.S):
                href, rid, frag = m.groups()
                if rid in seen:
                    continue
                t = re.search(r'js-job-list-opening-name[^>]*>([^<]+)<',
                              frag)
                city = re.search(
                    r'meta-job-location-city[^>]*>\s*([^<]+?)\s*<', frag)
                state = re.search(
                    r'meta-job-location-state[^>]*>\s*([^<]+?)\s*<', frag)
                ctry = re.search(
                    r'meta-job-location-country[^>]*>\s*([^<]+?)\s*<',
                    frag)
                meta = re.search(
                    r'js-job-list-opening-meta[^>]*>\s*<span>\s*([^<]+?)'
                    r'\s*</span>', frag)
                title = unescape(t.group(1) if t else "").strip()
                if not title:
                    continue
                seen.add(rid)
                new_here += 1
                loc = ", ".join(x for x in (
                    (city.group(1) if city else "").strip(),
                    (state.group(1) if state else "").strip(),
                    (ctry.group(1) if ctry else "").strip()) if x)
                tt_raw = (meta.group(1) if meta else "").strip()
                rows.append({
                    "rid": rid,
                    "href": f"https://{self.org}{href}",
                    "title": title,
                    "loc": loc,
                    "country": (ctry.group(1) if ctry else "").strip(),
                    "tt": _TT.get(tt_raw.lower(), tt_raw),
                })
            if page > 1 and not new_here:
                break        # pager exhausted — no new rids on this page
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._rows()
        rows: dict[str, dict] = {}
        dropped_country = dropped_tt = kept_remote = 0
        for j in all_rows:
            if (time_type and j["tt"]
                    and j["tt"].lower() != time_type.lower()):
                dropped_tt += 1
                continue
            loc = j["loc"]
            is_remote = "remote" in (loc + " " + j["title"]).lower()
            if geo_scope == "non_cn":
                if _text_is_cn_sited(loc) and not is_remote:
                    dropped_country += 1
                    continue
            elif country:
                match = (workday.country_str_matches(j["country"], country)
                         if j["country"]
                         else _plain_loc_in_country(loc, country))
                if not match:
                    if include_remote and is_remote:
                        kept_remote += 1
                    else:
                        dropped_country += 1
                        continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": self.org.split(".")[0],
                "url": j["href"],
                "externalPath": f"/{j['rid']}",
                "locationsText": loc,
                "postedOn": "",
                "timeType": j["tt"],
                "bulletFields": [j["rid"]],
                "ats": "trakstar",
                "countries": [j["country"]] if j["country"] else [],
                "remoteType": "remote" if is_remote else "",
            }
        meta = {
            "complete": True, "total": len(all_rows), "pages": 1,
            "country_client": False,
            "client_filtered": dropped_country + dropped_tt,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "",
            "ats": "trakstar",
        }
        print(f"[{progress_label}] trakstar:{self.org}: {len(rows)} rows"
              + (f" ({dropped_country} non-{country} + {dropped_tt} "
                 f"non-{time_type} dropped client-side)"
                 if (country or time_type) else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._rows() if x["rid"] == rid), None)
        if j is None:
            return None
        html = _fetch_text_cached(
            j["href"], f"ats:trakstar:{self.org}:detail:{rid}", self.cfg)
        jp = None
        for m in re.finditer(
                r'<script type="application/ld\+json">\s*(.*?)'
                r'</script>', html, re.S):
            try:
                d = json.loads(m.group(1), strict=False)
            except Exception:
                continue
            if isinstance(d, dict) and d.get("@type") == "JobPosting":
                jp = d
                break
        desc = str((jp or {}).get("description") or "")
        date_posted = str((jp or {}).get("datePosted") or "")
        employment = str((jp or {}).get("employmentType") or "")
        label, iso = _posted_label(date_posted or None)
        tt = j["tt"]
        if employment:
            tt = _TT.get(employment.lower().replace("_", "-"),
                         employment.replace("_", " ").title())
        if time_type and tt and tt.lower() != time_type.lower():
            return None
        return {
            "jobPostingInfo": {
                "title": (jp or {}).get("title") or j["title"],
                "location": j["loc"] or "See posting",
                "additionalLocations": [],
                "jobDescription": desc,
                "timeType": tt,
                "startDate": "",
                "externalUrl": j["href"],
                "jobReqId": rid,
                "postedOn": label,
                "country": ({"descriptor": j["country"]}
                            if j["country"] else None),
            },
            "hiringOrganization": {"name": self.org.split(".")[0]},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }


class ICIMSAdapter:
    """ats:icims:{host} — careers-{company}.icims.com jobs/search SSR
    HTML (server-rendered table, 50 rows/page; 'Page 1 of N' pager).

    Field map (live-pinned 2026-10-10 on careers-miniso-us.icims.com,
    ~700 postings over 14 pages):
      reqId            the /jobs/{id}/ URL id ('3817'; the row's own ID
                       span '2026-3817' is a different key — kept as a
                       bulletField)
      title            a.iCIMS_Anchor (h3 text / title attr)
      locationsText    'US-UT-Farmington' (the sr-only Location span)
      country          the ISO-alpha-2 PREFIX of that code ('US') —
                       STRUCTURED, authoritative; unclassified rows
                       fail-open with '' (never guessed)
      timeType         the Position Type JobHeader span ('Part-Time')
      postedOn         NOT SERVED on the list — honest ''; the detail
                       page's ld+json JobPosting datePosted is EXACT ISO
    Detail: /jobs/{id}/{slug}/job — schema.org JobPosting ld+json with
    title/datePosted/employmentType/baseSalary/description/
    hiringOrganization ('MINISO USA' — the identity proof)/jobLocation.
    """

    KIND = "icims"
    _MAX_PAGES = 60

    def __init__(self, org: str, cfg: Config):
        self.org = org.rstrip("/")
        self.cfg = cfg

    def _page(self, page_no: int) -> list[dict]:
        # S30 live-probe: iCIMS pagination is ?pr={N-1} (pr = the PAGE
        # INDEX, not an offset — 'page=' is silently ignored, pr=50
        # without searchRelation serves 0 rows). The full canonical
        # query: ?pr={N-1}&in_iframe=1&searchRelation=keyword_all.
        url = (f"https://{self.org}/jobs/search?pr={page_no - 1}"
               f"&in_iframe=1&searchRelation=keyword_all")
        html = _fetch_text_cached(url, f"ats:icims:{self.org}:p{page_no}",
                                  self.cfg)
        rows: list[dict] = []
        for m in re.finditer(r'<li class="iCIMS_JobCardItem">(.*?)</li>',
                             html, re.S):
            frag = m.group(1)
            a = re.search(
                r'href="(https?://[^"]*/jobs/(\d+)/[^"]*)"', frag)
            if not a:
                continue
            url_, rid = a.groups()
            t = re.search(r'<h3[^>]*>\s*(.*?)\s*</h3>', frag, re.S)
            title = unescape(re.sub(r"<[^>]+>", "",
                                    t.group(1) if t else "")).strip()
            if not title:
                ta = re.search(r'title="([^"]+)"', a.group(0))
                title = unescape(ta.group(1)).strip() if ta else ""
            loc = re.search(
                r'field-label">Location</span>\s*<span[^>]*>\s*([^<]+?)'
                r'\s*<', frag)
            loc_text = unescape(loc.group(1)).strip() if loc else ""
            own_id = re.search(
                r'field-label">ID</span>\s*<span[^>]*>\s*([^<]+?)\s*<',
                frag)
            pt = re.search(
                r'JobHeaderField">Position Type</dt>\s*<dd[^>]*>\s*'
                r'<span[^>]*>\s*([^<]+?)\s*<', frag)
            cat = re.search(
                r'JobHeaderField">Category</dt>\s*<dd[^>]*>\s*'
                r'<span[^>]*>\s*([^<]+?)\s*<', frag)
            pt_raw = unescape(pt.group(1)).strip() if pt else ""
            rows.append({
                "rid": rid, "url": url_, "title": title,
                "loc": loc_text,
                "own_id": (unescape(own_id.group(1)).strip()
                           if own_id else ""),
                "tt": _TT.get(pt_raw.lower(), pt_raw),
                "cat": (unescape(cat.group(1)).strip()
                        if cat else ""),
            })
        return rows

    def _rows(self) -> list[dict]:
        key = f"icims:{self.org}"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        all_rows: list[dict] = []
        seen: set[str] = set()
        for page_no in range(1, self._MAX_PAGES + 1):
            page_rows = self._page(page_no)
            new = [r for r in page_rows if r["rid"] not in seen]
            if not new:
                break
            for r in new:
                seen.add(r["rid"])
            all_rows.extend(new)
            if len(page_rows) < 50:      # short page = last page
                break
        _CACHE[key] = (time.monotonic(), all_rows)
        return all_rows

    @staticmethod
    def _country_code(loc_text: str) -> str:
        m = re.match(r"^([A-Z]{2})\s*-", (loc_text or "").strip())
        return m.group(1) if m else ""

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._rows()
        rows: dict[str, dict] = {}
        dropped_country = dropped_tt = kept_remote = 0
        for j in all_rows:
            if (time_type and j["tt"]
                    and j["tt"].lower() != time_type.lower()):
                dropped_tt += 1
                continue
            c = self._country_code(j["loc"])
            is_remote = "remote" in j["loc"].lower()
            if geo_scope == "non_cn":
                if c:
                    cn_sited = (c in ("CN", "CHN")
                                or workday.country_str_matches(c, "china"))
                else:
                    cn_sited = _text_is_cn_sited(j["loc"])
                if cn_sited and not is_remote:
                    dropped_country += 1
                    continue
            elif country:
                match = (workday.country_str_matches(c, country)
                         if c else _plain_loc_in_country(j["loc"], country))
                if not match:
                    if include_remote and is_remote:
                        kept_remote += 1
                    else:
                        dropped_country += 1
                        continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": self.org.split(".")[0],
                "url": j["url"],
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": "",
                "timeType": j["tt"],
                "bulletFields": [j["rid"]] + ([j["own_id"]]
                                              if j["own_id"] else []),
                "ats": "icims",
                "departments": [j["cat"]] if j["cat"] else [],
                "countries": [c] if c else [],
                "remoteType": "remote" if is_remote else "",
            }
        meta = {
            "complete": True, "total": len(all_rows),
            "pages": max(1, (len(all_rows) + 49) // 50),
            "country_client": False,
            "client_filtered": dropped_country + dropped_tt,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "",
            "ats": "icims",
        }
        print(f"[{progress_label}] icims:{self.org}: {len(rows)} rows"
              + (f" ({dropped_country} non-{country} + {dropped_tt} "
                 f"non-{time_type} dropped client-side)"
                 if (country or time_type) else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._rows() if x["rid"] == rid), None)
        if j is None:
            return None
        html = _fetch_text_cached(
            j["url"], f"ats:icims:{self.org}:detail:{rid}", self.cfg)
        jp = None
        for m in re.finditer(
                r'<script type="application/ld\+json">\s*(.*?)'
                r'</script>', html, re.S):
            try:
                d = json.loads(m.group(1), strict=False)
            except Exception:
                continue
            if isinstance(d, dict) and d.get("@type") == "JobPosting":
                jp = d
                break
        desc = str((jp or {}).get("description") or "")
        date_posted = str((jp or {}).get("datePosted") or "")
        employment = str((jp or {}).get("employmentType") or "")
        org_name = str((((jp or {}).get("hiringOrganization") or {})
                        .get("name")) or "")
        tt = j["tt"]
        if employment:
            tt = _TT.get(employment.lower().replace("_", "-"),
                         employment.replace("_", " ").title())
        if time_type and tt and tt.lower() != time_type.lower():
            return None
        label, iso = _posted_label(date_posted or None)
        c = self._country_code(j["loc"])
        return {
            "jobPostingInfo": {
                "title": (jp or {}).get("title") or j["title"],
                "location": j["loc"] or "See posting",
                "additionalLocations": [],
                "jobDescription": desc,
                "timeType": tt,
                "startDate": "",
                "externalUrl": j["url"],
                "jobReqId": rid,
                "postedOn": label,
                "country": ({"descriptor": c} if c else None),
            },
            "hiringOrganization": {"name": org_name or self.org},
            "similarJobs": [],
            "firstPublishedIso": iso,
            "compensation": (jp or {}).get("baseSalary") or None,
        }


class PaycomAdapter:
    """ats:paycom:{region}/{portal-key} — Paycom's 'sprawl' career
    portal: a JS SPA whose data API is crackable WITHOUT a browser
    (S30 discovery, live-pinned on PSI 39DCF…F2 / clientcode 0NU75):

      1. GET the portal page — configsFromHost embeds a fresh
         sessionJWT (RS256, minted per view) + the mantle base URL.
      2. POST {base}api/ats/job-posting-previews/search
         headers: Authorization: <jwt>, Locale: en,
                  Translation-Highlights: 0
         body: {skip, take, filtersForQuery: {keywordSearchText,
         location, sortOption, filters}} — the sub-keys are MANDATORY
         (a bare filtersForQuery:{} silently returns 0 jobs).
      3. Response: {jobPostingPreviews: [{jobId, jobTitle,
         positionType, remoteType, locations, description,
         postedOn, isHotJob}], jobPostingPreviewsCount}.

    Field map (live-pinned 2026-10-10 on PSI, 45 postings):
      reqId            jobId ('383557')
      locationsText    locations ('WI Darien - Darien, WI 53114; …')
      country          NOT structured — plain-loc classification
                       (state tokens; the S20 case-sensitive rule)
      timeType         positionType ('Full Time' → _TT)
      postedOn         often '' on this portal — honest blank
      description      the search response's OWN preview field — HARD
                       server-side truncation at 153 chars (verified
                       live; the portal modal renders this same field
                       via dangerouslySetInnerHTML; no full-JD endpoint
                       exists in the public bundle routes). Shipped
                       as-served — honest, never padded.
    geo_scope non_cn: location-text CN-classification + remoteType.
    """

    KIND = "paycom"
    _PORTAL_TMPL = ("https://www.paycomonline.net/v4/ats/web.php/"
                    "portal/{key}/career-page")
    _MAX_ROWS = 500

    def __init__(self, org: str, cfg: Config):
        # org = '{region}/{portalkey}', e.g.
        # 'us-cent/39DCF574C16448FF09ADD3EF809F9EF2'
        parts = org.strip("/").split("/", 1)
        self.region = parts[0] if len(parts) == 2 else "us-cent"
        self.key = parts[-1]
        self.cfg = cfg
        self._company = ""

    @property
    def _base(self) -> str:
        return (f"https://portal-applicant-tracking.{self.region}"
                f".paycomonline.net/")

    @property
    def _portal_url(self) -> str:
        return self._PORTAL_TMPL.format(key=self.key)

    def _jobs(self) -> list[dict]:
        key = f"paycom:{self.region}/{self.key}"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        html = _fetch_text_cached(
            self._portal_url, f"ats:paycom:{self.key}", self.cfg)
        m = (re.search(r'sessionJWT\\":\\"([^"\\]+)\\"', html)
             or re.search(r'sessionJWT"\s*:\s*"([^"]+)"', html))
        if not m:
            raise RuntimeError(
                f"paycom:{self.key}: no sessionJWT in portal page — "
                f"portal dead or shape changed; refusing")
        jwt = m.group(1)
        mantle = re.search(
            r'atsPortalMantleServiceUrl\\":\\"([^"\\]+)\\"', html)
        base = (mantle.group(1).replace("\\/", "/") if mantle
                else self._base)
        if not base.endswith("/"):
            base += "/"
        jobs: list[dict] = []
        skip = 0
        while skip < self._MAX_ROWS:
            body = {"skip": skip, "take": 100,
                    "filtersForQuery": {"keywordSearchText": "",
                                        "location": "",
                                        "sortOption": "",
                                        "filters": []}}
            d = _post_json_urllib(
                f"{base}api/ats/job-posting-previews/search", body,
                headers={"Authorization": jwt, "Locale": "en",
                         "Translation-Highlights": "0"})
            batch = d.get("jobPostingPreviews") or []
            if not isinstance(batch, list):
                raise RuntimeError(
                    f"paycom:{self.key}: unexpected search payload "
                    f"(jobPostingPreviews not a list)")
            jobs.extend(batch)
            skip += 100
            if (len(batch) < 100
                    or skip >= int(d.get("jobPostingPreviewsCount") or 0)):
                break
        _CACHE[key] = (time.monotonic(), jobs)
        # company name (identity evidence; needs the SAME session JWT —
        # bare fetch_json gets 401; lazily + non-fatal)
        try:
            req = urllib.request.Request(
                f"{base}api/ats/company-name",
                headers={"Authorization": jwt, "Accept": "application/json",
                         "Locale": "en", "User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=20) as r:
                cn = json.loads(r.read().decode("utf-8", "replace"))
            if isinstance(cn, dict) and cn.get("companyName"):
                self._company = str(cn["companyName"])
        except Exception:
            pass
        return jobs

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        jobs = self._jobs()
        rows: dict[str, dict] = {}
        dropped_country = dropped_tt = kept_remote = 0
        for job in jobs:
            rid = str(job.get("jobId") or "")
            if not rid or rid in rows:
                continue
            tt_raw = str(job.get("positionType") or "").strip()
            tt = _TT.get(tt_raw.lower(), tt_raw)
            if time_type and tt and tt.lower() != time_type.lower():
                dropped_tt += 1
                continue
            loc = str(job.get("locations") or "")
            rt = str(job.get("remoteType") or "").lower()
            is_remote = "remote" in rt or "remote" in loc.lower()
            if geo_scope == "non_cn":
                if _text_is_cn_sited(loc) and not is_remote:
                    dropped_country += 1
                    continue
            elif country:
                segs = [s for s in loc.split(";") if s.strip()]
                match = any(
                    _plain_loc_in_country(
                        s.rsplit("-", 1)[-1].strip(), country)
                    for s in segs) if segs else False
                if not match:
                    if include_remote and is_remote:
                        kept_remote += 1
                    else:
                        dropped_country += 1
                        continue
            rows[rid] = {
                "reqId": rid,
                "title": str(job.get("jobTitle") or ""),
                "company": self._company or self.key[:8],
                "url": self._portal_url,
                "externalPath": f"/{rid}",
                "locationsText": loc,
                "postedOn": "",
                "timeType": tt,
                "bulletFields": [rid],
                "ats": "paycom",
                "countries": [],
                "remoteType": rt or ("remote" if is_remote else ""),
            }
        meta = {
            "complete": True, "total": len(jobs),
            "pages": max(1, (len(jobs) + 99) // 100),
            "country_client": False,
            "client_filtered": dropped_country + dropped_tt,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "",
            "ats": "paycom",
        }
        print(f"[{progress_label}] paycom:{self.key[:12]}…: "
              f"{len(rows)} rows"
              + (f" ({dropped_country} non-{country} + {dropped_tt} "
                 f"non-{time_type} dropped client-side)"
                 if (country or time_type) else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        job = next((x for x in self._jobs()
                    if str(x.get("jobId")) == rid), None)
        if job is None:
            return None
        tt_raw = str(job.get("positionType") or "").strip()
        tt = _TT.get(tt_raw.lower(), tt_raw)
        if time_type and tt and tt.lower() != time_type.lower():
            return None
        return {
            "jobPostingInfo": {
                "title": str(job.get("jobTitle") or ""),
                "location": (str(job.get("locations") or "")
                             or "See posting"),
                "additionalLocations": [],
                "jobDescription": str(job.get("description") or ""),
                "timeType": tt,
                "startDate": "",
                "externalUrl": self._portal_url,
                "jobReqId": rid,
                "postedOn": "",
                "country": None,
            },
            "hiringOrganization": {
                "name": self._company or self.key[:8]},
            "similarJobs": [],
        }


class A123Adapter:
    """custom:a123 — a123systems.com's ngc-CMS join_us pages (the
    /careers 403 is a dead path, NOT a dead board — S30 lesson: the
    homepage links /join_us.html which 200s from HK egress).

    Server-rendered ROWS WITH FULL JDs (the greenhouse economics: one
    page = complete data, no detail fetch):
      p_loopitem → cbox-24-0 title / -1 dept / -3 location
                   ('Novi, Michigan' | 'Hangzhou, China')
                   / -4 date ('09/02/2026' MM/DD/YYYY)
      the trailing e_richText divs carry the full JD (Job overview,
      Responsibilities, …) — concatenated as description.
    reqId = slugified title (the board serves no per-row id; the View
    button is a JS toggle with no href).
    US filter: _plain_loc_in_country (state tokens; 'michigan' keeps,
    'china' drops). geo_scope NOT accepted (custom honesty convention).
    """

    KIND = "a123"
    _DATE_FORMATS = ("%m/%d/%Y", "%m/%d/%y")

    def __init__(self, org: str, cfg: Config):
        if not org:
            org = "www.a123systems.com"   # custom: grammar — host baked
        self.org = org
        self.cfg = cfg

    def _pages(self) -> list[str]:
        pages = [f"https://{self.org}/join_us.html"]
        offset = 6
        for _ in range(30):              # 180 rows guard
            url = f"https://{self.org}/join_us/p-{offset}-6.html"
            html = _fetch_text_cached(
                url, f"ats:a123:{self.org}:p{offset}", self.cfg)
            if "p_loopitem" not in html:
                break
            pages.append(url)
            offset += 6
        return pages

    def _rows(self) -> list[dict]:
        key = f"a123:{self.org}"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        rows: list[dict] = []
        seen: set[str] = set()
        for page in self._pages():
            html = _fetch_text_cached(
                page, f"ats:a123:page:{page}", self.cfg)
            for m in re.finditer(
                    r'<div class="[^"]*p_loopitem[^"]*"[^>]*>(.*?)'
                    r'(?=<div class="[^"]*p_loopitem|\Z)', html, re.S):
                frag = m.group(1)

                def cell(idx: int) -> str:
                    mm = re.search(
                        r'cbox-24-{}\s+p_item[^>]*>\s*<p[^>]*>(.*?)'
                        r'</p>'.format(idx), frag, re.S)
                    if not mm:
                        return ""
                    return unescape(re.sub(
                        r"<[^>]+>", " ", mm.group(1))).strip()

                title = cell(0)
                if not title:
                    continue
                rid = re.sub(r"[^a-z0-9]+", "-",
                             title.lower()).strip("-")
                if not rid or rid in seen:
                    continue
                seen.add(rid)
                dept = cell(1)
                loc = cell(3)
                date_raw = cell(4)
                desc_parts = re.findall(
                    r'<div class="[^"]*e_richText[^"]*"[^>]*>(.*?)'
                    r'</div>', frag, re.S)
                desc = "\n".join(
                    re.sub(r"\n{2,}", "\n",
                           re.sub(r"<[^>]+>", "\n",
                                  unescape(x))).strip()
                    for x in desc_parts if x.strip())
                iso = ""
                for fmt in self._DATE_FORMATS:
                    try:
                        iso = datetime.strptime(
                            date_raw, fmt).date().isoformat()
                        break
                    except ValueError:
                        continue
                rows.append({"rid": rid, "title": title, "dept": dept,
                             "loc": loc, "date": iso, "desc": desc})
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._rows()
        rows: dict[str, dict] = {}
        dropped = 0
        for j in all_rows:
            if country and not _plain_loc_in_country(j["loc"], country):
                dropped += 1
                continue
            label, iso = _posted_label(j["date"] or None)
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "A123 Systems",
                "url": f"https://{self.org}/join_us.html#{j['rid']}",
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": label,
                "timeType": "",
                "bulletFields": [j["rid"]],
                "ats": "a123",
                "departments": [j["dept"]] if j["dept"] else [],
                "countries": [],
            }
        meta = {
            "complete": True, "total": len(all_rows),
            "pages": max(1, (len(all_rows) + 5) // 6),
            "country_client": False,
            "client_filtered": dropped,
            "geo_scope": "",
            "ats": "a123",
        }
        print(f"[{progress_label}] a123:{self.org}: {len(rows)} rows"
              + (f" ({dropped} non-{country} dropped)" if country else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._rows() if x["rid"] == rid), None)
        if j is None:
            return None
        label, iso = _posted_label(j["date"] or None)
        return {
            "jobPostingInfo": {
                "title": j["title"],
                "location": j["loc"] or "See posting",
                "additionalLocations": [],
                "jobDescription": j["desc"],
                "timeType": "",
                "startDate": "",
                "externalUrl": f"https://{self.org}/join_us.html"
                               f"#{j['rid']}",
                "jobReqId": rid,
                "postedOn": label,
                "country": None,
            },
            "hiringOrganization": {"name": "A123 Systems"},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }


# ═══════════════════════════════════════════════════════════════════════
# S31 WAVE (2026-10-11) — contracts: ingest/data/ats_seed/s31_wave/re_*.md
# 9 new classes + the generic SSRPage engine (16 boards). Grammar:
#   ats:trinethire:{companyIdSlug}      Adagene / Tineco
#   ats:mokahr:{host}|{orgId}|{siteId}  Tigermed (hire-r1 regional host)
#   ats:personio:{slug}                 Trina (public XML feed)
#   ats:isolved:{subdomain}|{domainId}  Pharmaron US
#   ats:tribepad:{host}                 Pharmaron global (SSR search)
#   ats:cwsjobs:{companyUuid}           Structure Therapeutics (findly
#                                       m-cloud JSONP; full JD inline)
#   custom:longi / custom:sfus / custom:infold (one-off JSON/CMS boards)
#   custom:ssrpage:{key}                the 16 static-SSR contracts
# ═══════════════════════════════════════════════════════════════════════


def _firecrawl_keys() -> list[str]:
    """[S46 fleet] ALL firecrawl keys in rotation order — the owner
    issued a key FLEET (2026-10-23) to expand scrape capacity: env
    FIRECRAWL_KEYS (comma/space separated) → env FIRECRAWL_API_KEY →
    ingest/.env lines (FIRECRAWL_KEYS= then FIRECRAWL_API_KEY=, in
    file order; multiple lines accumulate). Deduped, order-preserving."""
    keys: list[str] = []

    def _add(val: str) -> None:
        for k in re.split(r"[,\s]+", val or ""):
            k = k.strip()
            if k and k not in keys:
                keys.append(k)

    _add(os.environ.get("FIRECRAWL_KEYS", ""))
    _add(os.environ.get("FIRECRAWL_API_KEY", ""))
    try:
        envp = (Config._REPO_ROOT if hasattr(Config, "_REPO_ROOT")
                else None)
        from pathlib import Path
        p = Path(envp) if envp else Path(
            __file__).resolve().parent.parent.parent / ".env"
        if p.exists():
            for line in p.read_text().split("\n"):
                line = line.strip()
                if line.startswith("FIRECRAWL_KEYS="):
                    _add(line.partition("=")[2].strip())
                elif line.startswith("FIRECRAWL_API_KEY="):
                    _add(line.partition("=")[2].strip())
    except Exception:
        pass
    return keys


def _firecrawl_key() -> str:
    """FIRECRAWL_API_KEY from the process env, else ingest/.env (the
    GHA runtime materializes INGEST_ENV to that file; the key is not
    in Config's env_map because only the S31 CF boards use it).
    [S46 fleet] kept for back-compat: the FIRST key of the fleet."""
    keys = _firecrawl_keys()
    return keys[0] if keys else ""


def _fetch_text_laddered(url: str, spec: str, cfg: "Config",
                          wait_ms: int = 3000) -> str:
    """S31 ladder: requests → curl_cffi chrome131 → firecrawl stealth.

    The CF-domain-walled boards (gigacloud / medchemexpress / amcrest)
    403 EVERY datacenter egress (HK archive, Netlify AWS-US, GHA Azure
    — live-probed 2026-10-11, audit/s31_probe + the url-egress-probe
    run) and only a JS-rendering stealth fetch passes. Firecrawl spend
    is bounded by the weekly-cadence watches (WATCH_ONLY_TAGS=weekly,
    cf-board-watch.yml). Without a key / when every tier fails the
    ORIGINAL error propagates (fail-loudly contract)."""
    try:
        return _fetch_text_cached(url, spec, cfg)
    except Exception as exc0:
        text = ""
        try:
            from curl_cffi import requests as cffi_requests
            r = cffi_requests.get(
                url, impersonate="chrome131",
                timeout=cfg.http_timeout_s,
                headers={"User-Agent": USER_AGENT})
            r.raise_for_status()
            text = r.text
        except Exception:
            # [S46 fleet] every key gets a chance — a 401/402/429 on one
            # key falls through to the next (the fleet order is env-keys
            # first, then the ingest/.env lines in file order).
            # [S51] the calls ride the vendor RELAY when configured.
            from jobsearch.vendor_relay import fc_api  # noqa: PLC0415
            for key in _firecrawl_keys():
                try:
                    d, _st = fc_api("/v2/scrape", {
                        "url": url, "formats": ["html"],
                        "onlyMainContent": False,
                        "waitFor": wait_ms}, key, timeout=90)
                    text = ""
                    if d is not None:
                        text = str((d.get("data") or {}).get("html")
                                   or "")
                except Exception:
                    text = ""
                if text:
                    break
            if not text:
                raise exc0 from None
        _TEXT_CACHE[url] = (time.monotonic(), text)
        return text


def _strip_tags(fragment: str) -> str:
    return unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ",
                                                fragment))).replace(
        "\xa0", " ").strip()


def _block_text(fragment: str) -> str:
    """Inner HTML of an accordion/detail block → readable text
    (paragraph-per-line, tags stripped, entities unescaped)."""
    txt = re.sub(r"<br\s*/?>", "\n", fragment)
    txt = re.sub(r"</p>|</li>|</div>|</dd>|</tr>", "\n", txt)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = unescape(txt)
    txt = re.sub(r"[ \t]{2,}", " ", txt)
    txt = re.sub(r"\n{2,}", "\n", txt)
    return txt.strip()


class SSRPageAdapter:
    """custom:ssrpage:{key} — the S31 generic engine for one-page
    server-rendered careers boards (email-apply statics, accordions,
    labeled-field tables, region pages). One contract dict per board
    (SSR_CONTRACTS below); every regex live-pinned in the re_*.md
    evidence docs. Boards whose pages sit behind a Cloudflare domain
    wall set "cf": True → _fetch_text_laddered (the free tiers try
    first; firecrawl is the last resort).

    Contract semantics (all regexes run over the ROW fragment unless
    noted):
      pages          list-page URLs (multi-region boards = several)
      cf             bool — laddered fetch (firecrawl tier available)
      row_re         splits the page into row fragments (the fragment
                     INCLUDES its heading/anchor when the row starts
                     with one). If group(1) is a URL string it is the
                     detail href.
      href_re        (optional) detail href extractor (alternative to
                     the row_re group-1 convention)
      title          title extractor (required)
      loc / loc_literal   location extractor / fixed string
      dept / date / date_formats / tt   as in the A-class contracts
      jd_re          (optional; may be a LIST — matches joined) JD
                     extractor; when absent the WHOLE fragment
                     text is the JD (email-apply static boards)
      apply_re       (optional) apply-email extractor
      detail         (optional) per-row detail PAGE fetch:
                     {title_re, loc_re, jd_re} over the detail HTML
      detail_url     (optional) template for inline boards (the row
                     IS the detail); {rid} and {href} interpolate
      rid_from       "href" (default) | "title" — reqId derivation
    """

    KIND = "ssrpage"

    def __init__(self, org: str, cfg: Config):
        if org not in SSR_CONTRACTS:
            raise ValueError(
                f"ssrpage: unknown contract {org!r} (known: "
                f"{sorted(SSR_CONTRACTS)})")
        self.key = org
        self.c = SSR_CONTRACTS[org]
        self.company = self.c["company"]
        self.ats = self.c.get("ats", "ssrpage")
        self.cfg = cfg

    def _fetch(self, url: str) -> str:
        spec = f"custom:ssrpage:{self.key}:{url}"
        if self.c.get("cf"):
            return _fetch_text_laddered(url, spec, self.cfg)
        return _fetch_text_resilient(url, spec, self.cfg)

    def _rows(self) -> list[dict]:
        key = f"ssrpage:{self.key}"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        rows: list[dict] = []
        seen: set[str] = set()
        for page_url in self.c["pages"]:
            try:
                html = self._fetch(page_url)
            except Exception:
                raise
            for m in re.finditer(self.c["row_re"], html, re.S):
                frag = m.group(0)
                href = ""
                g1 = m.group(1) if m.lastindex and m.group(1) else ""
                if isinstance(g1, str) and g1.startswith(("http", "/")):
                    href = g1
                hx = self.c.get("href_re")
                if hx:
                    hm = re.search(hx, frag)
                    if hm:
                        href = hm.group(1)
                tm = re.search(self.c["title"], frag, re.S)
                if not tm:
                    continue
                title = _strip_tags(tm.group(1))
                if not title or len(title) < 2:
                    continue
                rid = ""
                if self.c.get("rid_from", "href") == "href" and href:
                    rid = re.sub(
                        r"[^a-zA-Z0-9]+", "-",
                        href.strip("/").rsplit("/", 1)[-1]
                        .split("?")[0]).strip("-").lower()
                if not rid:
                    rid = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
                if not rid or rid in seen:
                    continue
                seen.add(rid)

                def grab(field: str) -> str:
                    rx = self.c.get(field)
                    if not rx:
                        return ""
                    fm = re.search(rx, frag, re.S)
                    if not fm:
                        return ""
                    return _strip_tags(fm.group(1))

                loc = (grab("loc") or
                       (self.c.get("loc_literal") or ""))
                date_raw = grab("date")
                tt = _TT.get(grab("tt").lower(), grab("tt"))
                jrs = self.c.get("jd_re")
                jd = ""
                if jrs:
                    for jr in (jrs if isinstance(jrs, list)
                               else [jrs]):
                        jm = re.search(jr, frag, re.S)
                        if jm:
                            jd += ("\n" if jd else "") + \
                                _block_text(jm.group(1))
                if not jd and not self.c.get("jd_none"):
                    body = frag
                    cut = self.c.get("jd_cut_re")
                    if cut:
                        cm = re.search(cut, body)
                        if cm:
                            body = body[:cm.start()]
                    jd = _block_text(body)[:12000]
                apply_m = ""
                ar = self.c.get("apply_re")
                if ar:
                    am = re.search(ar, frag)
                    if am:
                        apply_m = am.group(1)
                detail = self.c.get("detail")
                d_url = ""
                if href:
                    if href.startswith("http"):
                        d_url = href
                    elif detail and detail.get("url_prefix"):
                        d_url = detail["url_prefix"] + href
                    else:
                        d_url = page_url
                elif self.c.get("detail_url"):
                    d_url = self.c["detail_url"].format(
                        rid=rid, href=href)
                else:
                    d_url = page_url
                iso = ""
                for fmt in self.c.get("date_formats", ()):
                    try:
                        iso = datetime.strptime(
                            date_raw, fmt).date().isoformat()
                        break
                    except ValueError:
                        continue
                rows.append({
                    "rid": rid, "title": title, "loc": loc,
                    "dept": grab("dept"), "iso": iso, "tt": tt, "jd": jd,
                    "url": d_url, "apply": apply_m, "page": page_url,
                })
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def _detail_from_row(self, j: dict) -> Optional[dict]:
        detail = self.c.get("detail")
        if not detail or not j["url"].startswith("http"):
            return None
        try:
            if self.c.get("cf"):
                html = _fetch_text_laddered(
                    j["url"],
                    f"custom:ssrpage:{self.key}:detail:{j['rid']}",
                    self.cfg)
            else:
                html = _fetch_text_resilient(
                    j["url"],
                    f"custom:ssrpage:{self.key}:detail:{j['rid']}",
                    self.cfg)
        except Exception:
            return None
        title = j["title"]
        tr = detail.get("title_re")
        if tr:
            tm = re.search(tr, html, re.S)
            if tm:
                title = _strip_tags(tm.group(1)) or title
        loc = j["loc"]
        lr = detail.get("loc_re")
        if lr:
            lm = re.search(lr, html, re.S)
            if lm:
                # trailing '">' artifacts from attribute-bounded captures
                loc = re.sub(r'["\>]\s*$', "", _strip_tags(
                    lm.group(1))) or loc
        jd = ""
        jr = detail.get("jd_re")
        if jr:
            jm = re.search(jr, html, re.S)
            if jm:
                jd = _block_text(jm.group(1))
        if not jd:
            jd = j["jd"]
        label, iso = _posted_label(j["iso"] or None)
        return {
            "jobPostingInfo": {
                "title": title,
                "location": loc or "See posting",
                "additionalLocations": [],
                "jobDescription": jd,
                "timeType": j["tt"],
                "startDate": "",
                "externalUrl": j["url"],
                "jobReqId": j["rid"],
                "postedOn": label,
                "country": None,
            },
            "hiringOrganization": {"name": self.company},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._rows()
        rows: dict[str, dict] = {}
        dropped = dropped_tt = kept_remote = 0
        for j in all_rows:
            if (time_type and j["tt"]
                    and j["tt"].lower() != time_type.lower()):
                dropped_tt += 1
                continue
            blob = (j["loc"] + " " + j["title"]).lower()
            is_remote = "remote" in blob
            if geo_scope == "non_cn":
                if _text_is_cn_sited(j["loc"]) and not is_remote:
                    dropped += 1
                    continue
            elif country:
                if not _plain_loc_in_country(j["loc"], country):
                    if include_remote and is_remote:
                        kept_remote += 1
                    else:
                        dropped += 1
                        continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": self.company,
                "url": j["url"],
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": _posted_label(j["iso"] or None)[0],
                "timeType": j["tt"],
                "bulletFields": [j["rid"]],
                "ats": self.ats,
                "departments": [j["dept"]] if j["dept"] else [],
                "countries": [],
                "remoteType": "remote" if is_remote else "",
                "applyEmail": j["apply"],
            }
        meta = {
            "complete": True, "total": len(all_rows),
            "pages": len(self.c["pages"]),
            "country_client": False,
            "client_filtered": dropped + dropped_tt,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "",
            "ats": self.ats,
        }
        print(f"[{progress_label}] ssrpage:{self.key}: {len(rows)} rows"
              + (f" ({dropped} scope-dropped, {dropped_tt} tt-dropped)"
                 if (dropped or dropped_tt) else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._rows() if x["rid"] == rid), None)
        if j is None:
            return None
        if time_type and j["tt"] and j["tt"].lower() != time_type.lower():
            return None
        payload = self._detail_from_row(j)
        if payload:
            return payload
        label, iso = _posted_label(j["iso"] or None)
        return {
            "jobPostingInfo": {
                "title": j["title"],
                "location": j["loc"] or "See posting",
                "additionalLocations": [],
                "jobDescription": j["jd"],
                "timeType": j["tt"],
                "startDate": "",
                "externalUrl": j["url"],
                "jobReqId": rid,
                "postedOn": label,
                "country": None,
            },
            "hiringOrganization": {"name": self.company},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }


# ── S31 SSR contracts (one dict per board; regexes live-pinned in the
#    re_*.md evidence docs under ingest/data/ats_seed/s31_wave/) ─────────
# Fragment convention: every row_re fragment INCLUDES its own heading /
# anchor so the field regexes can find title/href inside it.

SSR_CONTRACTS: dict[str, dict] = {
    # re_oncoc4 — labeled-field rows; modal JD; date %b %d, %Y
    "oncoc4": {
        "company": "OncoC4", "ats": "oncoc4",
        "pages": ["https://www.oncoc4.com/en/careers/job-opportunities/"],
        "row_re": r'<div class="job-opportunities__item" '
                  r'url-redirect="([^"]+)".*?(?=<div class='
                  r'"job-opportunities__item"|\Z)',
        "title": r'job-opportunities__label">\s*Position\s*</span>\s*'
                 r'<span[^>]*>\s*([^<]+)',
        "dept": r'job-opportunities__label">\s*Department\s*</span>\s*'
                r'<span[^>]*>\s*([^<]+)',
        "date": r'job-opportunities__label">\s*Posting Date\s*</span>\s*'
                r'<span[^>]*>\s*([^<]+)',
        "date_formats": ("%b %d, %Y",),
        "loc_literal": "United States",
        "jd_re": r'job-opportunities__responsibilities-text[^>]*>(.*?)'
                 r'</div>',
        "detail_url": "https://www.oncoc4.com{href}",
    },
    # re_burningrock — .item accordion rows; JD in .response/.skill
    "burningrock": {
        "company": "Burning Rock Biotech", "ats": "burningrock",
        "pages": ["https://www.brbiotech.com/careers.php"],
        "row_re": r'<div class="item[^"]*wow[^"]*"[^>]*>.*?(?=<div '
                  r'class="item[^"]*wow|\Z)',
        "title": r'<div class="jobs-name">([^<]+)</div>',
        "loc": r'<div class="location">\s*Location:\s*([^<]+)',
        "jd_re": [r'<div class="response[^"]*">.*?<div class="content">'
                  r'(.*?)</div>',
                  r'<div class="skill[^"]*">.*?<div class="content">'
                  r'(.*?)</div>'],
        "apply_re": r'href="mailto:([^"]+)"',
        "detail_url": "https://www.brbiotech.com/careers.php",
        "rid_from": "title",
    },
    # re_bioduro — c-list-expandable accordion; subline tt | dept (region)
    "bioduro": {
        "company": "BioDuro-Sundia", "ats": "bioduro",
        "pages": ["https://www.bioduro.com/open-positions/"],
        "row_re": r'<div class="c-list-expandable__item".*?(?=<div '
                  r'class="c-list-expandable__item|\Z)',
        "title": r'<h3 class="c-list-expandable__title[^"]*"[^>]*>'
                 r'\s*([^<]+)',
        # subline grammar varies live: 'Full time | Dept (EU)' /
        # 'U.S. (Drug Discovery)' / 'Full time | Beijing, China' — the
        # whole subline (tt-prefix stripped) IS the location evidence
        # (CN rows must be gate-droppable; EU/US rows carry their marker)
        "loc": r'c-list-expandable__subline">(?:(?:Full|Part) time'
               r'\s*\|\s*)?([^<]+)</div>',
        "dept": r'c-list-expandable__subline">\s*[^|]*\|\s*([^(]+)',
        "tt": r'c-list-expandable__subline">\s*(Full time|Part time)',
        "jd_re": r'c-list-expandable__content[^"]*"[^>]*>(.*?)'
                 r'(?=<div class="c-list-expandable__item|\Z)',
        "detail_url": "https://www.bioduro.com/open-positions/",
        "rid_from": "title",
    },
    # re_xcmg — one job card per REGION page (7 regions; non-CN gate
    # drops the CN-region rows)
    "xcmg": {
        "company": "XCMG", "ats": "xcmg",
        "pages": [
            "https://www.xcmgglobal.com/career/north-america-region/",
            "https://www.xcmgglobal.com/career/-europe-region/",
            "https://www.xcmgglobal.com/career/-oceania-region/",
            "https://www.xcmgglobal.com/career/indonesia-region/",
            "https://www.xcmgglobal.com/career/south-america-region/",
            "https://www.xcmgglobal.com/career/south-asia-region/",
            "https://www.xcmgglobal.com/career/"
            "west-asia-and-north-africa-region/",
        ],
        "row_re": r'<div class="infor">.*?(?=</div>\s*</div>\s*</div>'
                  r'\s*<div class="app_join|\Z)',
        "title": r'<div class="tit">\s*([^<]+)',
        "loc": r'<strong>Location:\s*</strong>\s*([^<]+)',
        "jd_re": r'<dd[^>]*>(.*?)</dd>',
        "detail_url": "https://www.xcmgglobal.com/career/"
                      "north-america-region/",
        "rid_from": "title",
    },
    # re_pingpong — Framer static export; anchor cards + detail pages
    "pingpong": {
        "company": "PingPong", "ats": "pingpong",
        "pages": ["https://www.pingpongx.com/global/career"],
        "row_re": r'<a class="framer-[^"]*" href="(\./career-detail/'
                  r'[^"]+)"[^>]*>.*?</a>',
        "title": r'<span class="framer-text[^"]*"[^>]*>\s*'
                r'([^<]+?)\s*</span>',
        "loc": r'framer-text[^>]*>\s*([A-Z][^<]{2,40}\s*\|\s*'
               r'[^<]{2,40})\s*</p>',
        "detail": {
            "url_prefix": "https://www.pingpongx.com/global/",
            "jd_re": r'WHAT.S THE CHALLENGE(.*?)APPLY',
        },
    },
    # re_emqx — Reka collapsible cards; region span + per-card mailto
    "emqx": {
        "company": "EMQ", "ats": "emqx",
        "pages": ["https://www.emqx.com/en/careers"],
        "row_re": r'<div class="rounded-xl border border-default '
                  r'bg-default overflow-hidden">.*?(?=<div class='
                  r'"rounded-xl border border-default|\Z)',
        "title": r'<h2 class="text-xl font-semibold text-highlighted">'
                 r'([^<]+)</h2>',
        "loc": r'<span class="text-sm text-icon">([^<]+)</span>',
        "jd_cut_re": r'href="mailto:',
        "apply_re": r'href="(mailto:[^"]+)"',
        "detail_url": "https://www.emqx.com/en/careers",
        "rid_from": "title",
    },
    # re_juicefs — Alpine accordion cards, div.py-5 id={slug}
    "juicefs": {
        "company": "JuiceFS", "ats": "juicefs",
        "pages": ["https://www.juicefs.com/en/careers"],
        "row_re": r'<div class="py-5" id="[^"]+">.*?(?=<div '
                  r'class="py-5"|\Z)',
        "title": r'<span class="text-2xl">([^<]+)</span>',
        "detail_url": "https://www.juicefs.com/en/careers",
        "rid_from": "title",
    },
    # re_greptime — VitePress role sections <h2 id>
    "greptime": {
        "company": "Greptime", "ats": "greptime",
        "pages": ["https://greptime.com/careers"],
        "row_re": r'<h2 id="[^"]+"[^>]*>.*?(?=<h2 id=|\Z)',
        "title": r'<h2 id="[^"]+"[^>]*>\s*([^<]+?)\s*<a class='
                 r'"header-anchor"',
        "loc": r'<p><strong>([^<]+)</strong></p>',
        "detail_url": "https://greptime.com/careers",
        "rid_from": "title",
    },
    # re_timecho — about-job-box cards
    "timecho": {
        "company": "Timecho", "ats": "timecho",
        "pages": ["https://www.timecho-global.com/aboutus"],
        "row_re": r'<div class="about-job-box">.*?(?=<div class='
                  r'"about-job-box"|\Z)',
        "title": r'<h4 class="about-job-title">([^<]+)</h4>',
        "loc": r'<p class="about-job-address">\s*\[([^]]+)\]',
        "detail_url": "https://www.timecho-global.com/aboutus",
        "rid_from": "title",
    },
    # re_sphereex — React/emotion Open-Positions region + mailto apply
    "sphereex": {
        "company": "SphereEx", "ats": "sphereex",
        "pages": ["https://www.sphere-ex.com/about/"],
        "row_re": r'component="View">\s*([^<]{3,60}?)\s*</span>'
                  r'(?:(?!mailto:hr@sphere-ex).)*?'
                  r'href="mailto:hr@sphere-ex\.com\?subject=Job '
                  r'Application: \1"',
        "title": r'component="View">\s*([^<]{3,60})\s*</span>',
        "apply_re": r'href="mailto:hr@sphere-ex\.com\?subject=Job '
                    r'Application: ([^"]+)"',
        "detail_url": "https://www.sphere-ex.com/about/",
        "rid_from": "title",
    },
    # re_ugreen — single pasted text blob (Shopify rte article)
    "ugreen": {
        "company": "Ugreen", "ats": "ugreen",
        "pages": ["https://us.ugreen.com/pages/join-us"],
        "row_re": r'<rte-formatter>.*?</rte-formatter>',
        "title": r'Job description:\s*([^.<\n]{10,120})',
        "loc_literal": "the United States",
        "apply_re": r'send resume to email:\s*([a-zA-Z0-9._-]+@ugreen'
                    r'\.com)',
        "detail_url": "https://us.ugreen.com/pages/join-us",
        "rid_from": "title",
    },
    # re_mce (CF domain wall) — static page, h2 jobs + description
    "mce": {
        "company": "MedChemExpress", "ats": "mce", "cf": True,
        "pages": ["https://www.medchemexpress.com/careers.html"],
        "row_re": r'<h2[^>]*>\s*[A-Z][^<]{5,120}\s*</h2>.*?(?=<h2[^>]*>|'
                  r'\Z)',
        "title": r'<h2[^>]*>\s*([^<]+)\s*</h2>',
        "loc": r'second-tree-title">Location based</span></div>\s*'
               r'<div class="pages_text[^"]*"[^>]*>\s*<p[^>]*>\s*'
               r'([^<]+)',
        "detail_url": "https://www.medchemexpress.com/careers.html",
        "rid_from": "title",
    },
    # re_amcrest (CF domain wall) — Magento jobposts + detail pages
    "amcrest": {
        "company": "Amcrest", "ats": "amcrest", "cf": True,
        "pages": ["https://amcrest.com/careers/"],
        "row_re": r'<li class="item">.*?</li>',
        "title": r'<h2[^>]*>\s*<a[^>]*>\s*([^<]+)',
        "href_re": r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"',
        "loc": r'<h3[^>]*>\s*([^<]+)',
        "detail": {
            "title_re": r'jobpost_details_left">\s*<h2>([^<]+)',
            "loc_re": r'jobpost_details_left">.*?<h4><span>Location'
                      r'</span>:\s*([^<]+)',
            "jd_re": r'jobpost_details_right">(.*?)</div>',
        },
    },
    # re_gigacloud (CF domain wall) — heading-span cards + LEARN-MORE
    "gigacloud": {
        "company": "GigaCloud Technology", "ats": "gigacloud",
        "cf": True,
        "pages": ["https://www.gigacloudtech.com/careers/"],
        "row_re": r'<span[^>]+role="heading"[^>]*>\s*[^<]+\s*</span>.*?'
                  r'(?=<span[^>]+role="heading"|\Z)',
        "title": r'<span[^>]+role="heading"[^>]*>\s*([^<]+)\s*</span>',
        "href_re": r'<a href="((?:https://www\.gigacloudtech\.com)?'
                   r'/careers/[a-z0-9-]+)"',
        "detail": {
            "url_prefix": "https://www.gigacloudtech.com",
            "loc_re": r'Work Location:?(?:&nbsp;|\s|</?[^>]+>)*'
                      r'([0-9A-Z][^<\n]{8,120})',
            "jd_re": r'Job Opening(.*?)(?:How to apply|APPLY)',
        },
        "rid_from": "title",
    },
    # re_medicilon — WP/Elementor career-post loop rows (the hardcoded
    # Indeed-linked static section = round-2 material, documented)
    "medicilon": {
        "company": "Medicilon", "ats": "medicilon",
        "cf": True, "cf_wait": 12000, "jd_none": True,
        "pages": ["https://www.medicilon.com/careers"],
        "row_re": r'<div data-elementor-type="loop-item".*?(?=<div '
                  r'data-elementor-type="loop-item|\Z)',
        "title": r'<h4 class="elementor-heading-title[^"]*"[^>]*>\s*'
                 r'<a[^>]*>\s*([^<]+)',
        "href_re": r'<h4 class="elementor-heading-title[^"]*"[^>]*>\s*'
                   r'<a[^>]+href="([^"]+)"',
        "dept": r'job-category-([a-z0-9\-]+)"',
        "detail": {
            "title_re": r'<h1[^>]*>\s*([^<]+)',
        },
    },
    # re_crrcma — WP job-plugin list + per-job WP detail (Paychex apply)
    "crrc": {
        "company": "CRRC MA", "ats": "crrc",
        "pages": ["https://www.crrcma.com/opportunities/"],
        "row_re": r'<div class="newsroom_info">.*?(?=<div class='
                  r'"newsroom_info"|\Z)',
        "title": r'<h3 class="newsroom_info_title">\s*([^<]+)',
        "href_re": r'<a href="([^"]+/job/[^"]+)"',
        "jd_re": r'newsroom_info_desc[^>]*>(.*?)</p>',
        "detail": {
            "title_re": r'<h1[^>]*>\s*([^<]+)',
            "loc_re": r'LOCATION\s*</td>\s*<td[^>]*>\s*([^<]+)',
            "jd_re": r'ABOUT THE ORGANIZATION(.*?)(?:Click here to apply|'
                     r'APPLY)',
        },
    },
}


class TrinethireAdapter:
    """ats:trinethire:{companyIdSlug} — TriNet Hire / Applicant Tracking
    SSR boards (re_adagene / re_tineco, live-pinned 2026-10-11).

    List: https://app.trinethire.com/companies/{cid}/jobs — anchors
    href='/companies/{cid}/jobs/{jid}-{slug}' carry the title as text
    (rows serve NO location — honest title-suffix derivation below).
    Detail = the job page (full SSR): og:title '{Company} | {title}',
    div.job-descr.content paragraphs = the complete JD, company name
    from the og:title prefix. No postedOn anywhere (honest blank).
    """

    KIND = "trinethire"
    _BASE = "https://app.trinethire.com"

    def __init__(self, org: str, cfg: Config):
        self.org = org.strip("/")
        self.cid = self.org
        self.cfg = cfg

    def _rows(self) -> list[dict]:
        key = f"trinethire:{self.org}"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        url = f"{self._BASE}/companies/{self.cid}/jobs"
        html = _fetch_text_resilient(
            url, f"ats:trinethire:{self.org}", self.cfg)
        rows: list[dict] = []
        seen: set[str] = set()
        pat = (rf'<a[^>]+href="(/companies/{re.escape(self.cid)}'
               r'/jobs/(\d+)-[^"]+)"[^>]*>\s*(.*?)\s*</a>')
        for m in re.finditer(pat, html, re.S):
            href, jid, title = m.group(1), m.group(2), m.group(3)
            title = _strip_tags(title)
            if not title or jid in seen:
                continue
            seen.add(jid)
            loc = ""
            pm = re.search(r'\(([^)]{3,60})\)\s*$', title)
            if pm and re.search(
                    r"remote|u\.?\s?s\.?|united states|canada|toronto",
                    pm.group(1), re.I):
                loc = pm.group(1)
            else:
                sm = re.search(r'[-–]\s*([A-Za-z][^–-]{3,60})$', title)
                if sm and not re.search(r"\d", sm.group(1)):
                    loc = sm.group(1).strip()
            # 'U.S. Remote' → the country ladder needs the spelled-out
            # phrase ('u.s.' is not a token the shared matcher knows)
            if re.match(r"^u\.?\s?s\.?(\s|$)", loc, re.I):
                loc = "United States " + re.sub(
                    r"^u\.?\s*s\.?\s*", "", loc, flags=re.I)
            rows.append({
                "rid": jid, "title": title, "loc": loc,
                "url": f"{self._BASE}{href}",
            })
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._rows()
        rows: dict[str, dict] = {}
        dropped = kept_remote = 0
        for j in all_rows:
            blob = (j["loc"] + " " + j["title"]).lower()
            is_remote = "remote" in blob
            if geo_scope == "non_cn":
                if _text_is_cn_sited(j["loc"]) and not is_remote:
                    dropped += 1
                    continue
            elif country:
                if not (_plain_loc_in_country(j["loc"], country)
                        or _plain_loc_in_country(j["title"], country)):
                    if include_remote and is_remote:
                        kept_remote += 1
                    else:
                        dropped += 1
                        continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "",
                "url": j["url"],
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": "",
                "timeType": "",
                "bulletFields": [j["rid"]],
                "ats": "trinethire",
                "countries": [],
                "remoteType": "remote" if is_remote else "",
            }
        meta = {
            "complete": True, "total": len(all_rows), "pages": 1,
            "country_client": False, "client_filtered": dropped,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "", "ats": "trinethire",
        }
        print(f"[{progress_label}] trinethire:{self.org}: {len(rows)} "
              f"rows" + (f" ({dropped} scope-dropped)" if dropped else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def _company_name(self) -> str:
        key = f"trinethire:{self.org}:company"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        name = ""
        if self._rows():
            html = _fetch_text_resilient(
                self._rows()[0]["url"],
                f"ats:trinethire:{self.org}:detail0", self.cfg)
            m = re.search(
                r'property="og:title" content="([^"|]+)\s*\|', html)
            if m:
                name = _strip_tags(m.group(1))
        _CACHE[key] = (time.monotonic(), name)
        return name

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._rows() if x["rid"] == rid), None)
        if j is None:
            return None
        html = _fetch_text_resilient(
            j["url"], f"ats:trinethire:{self.org}:detail:{rid}",
            self.cfg)
        m = re.search(
            r'<div class="job-descr content">(.*?)</div>\s*(?:<div '
            r'class="|</section|<footer)', html, re.S)
        jd = _block_text(m.group(1)) if m else ""
        company = self._company_name()
        return {
            "jobPostingInfo": {
                "title": j["title"],
                "location": j["loc"] or "See posting",
                "additionalLocations": [],
                "jobDescription": jd,
                "timeType": "",
                "startDate": "",
                "externalUrl": j["url"],
                "jobReqId": rid,
                "postedOn": "",
                "country": None,
            },
            "hiringOrganization": {"name": company},
            "similarJobs": [],
        }


class MokaHRAdapter:
    """ats:mokahr:{host}|{orgId}|{siteId} — MokaHR public boards
    (re: the S30 LianLian class + s31 Tigermed pin, 2026-10-11).

    List = the SPA shell's embedded init-data blob (HTML-entity JSON
    in <input id='init-data'>): jobs[] with id/title/locations/
    department/publishedAt. Detail = POST /api/outer/ats-apply/website/
    job {orgId, siteId, jobId, locale} — PLAINTEXT JSON on the
    regional hosts (hire-r1.mokahr.com; the app.mokahr.com variant
    AES-encrypts its LIST endpoint — details work either way):
    jobDescription (HTML), locations[].countryDescription,
    commitment, publishedAt. tigermed = 3 AU clinical rows today;
    LianLian/genetron variants confirmed CN-heavy (wired boards gate
    them honestly)."""
    # NB: the list blob has no JD; the detail API serves it — the
    # greenhouse-economics one-fetch per row DOES apply here (small
    # boards), cached per process.

    KIND = "mokahr"

    def __init__(self, org: str, cfg: Config):
        parts = [p for p in (org or "").split("|") if p]
        if len(parts) < 3:
            raise ValueError(
                "mokahr spec needs host|orgId|siteId (e.g. "
                "hire-r1.mokahr.com|tigermed|100004122)")
        self.host, self.org_id, self.site_id = parts[0], parts[1], parts[2]
        self.cfg = cfg

    def _list_url(self, mode: str) -> str:
        return (f"https://{self.host}/{mode}-recruitment/"
                f"{self.org_id}/{self.site_id}?locale=en-US")

    def _rows(self) -> list[dict]:
        key = f"mokahr:{self.host}:{self.org_id}:{self.site_id}"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        html = ""
        for mode in ("social", "campus"):
            try:
                html = _fetch_text_resilient(
                    self._list_url(mode), key, self.cfg)
                break
            except Exception:
                continue
        rows: list[dict] = []
        if html:
            m = re.search(
                r'<input[^>]+id="init-data"[^>]+value="([^"]+)"', html)
            if m:
                try:
                    d = json.loads(unescape(m.group(1)))
                except Exception:
                    d = {}
                for j in (d.get("jobs") or []):
                    rid = str(j.get("id") or "")
                    if not rid:
                        continue
                    locs = j.get("locations") or []
                    loc = "; ".join(
                        str(x.get("address") or x.get("country") or "")
                        for x in locs if x) or str(
                        (j.get("location") or {}).get("address") or "")
                    rows.append({
                        "rid": rid,
                        "title": str(j.get("title") or ""),
                        "loc": loc,
                        "dept": str((j.get("department") or {})
                                    .get("name") or ""),
                        "iso": (str(j.get("publishedAt") or "")
                                or str(j.get("openedAt") or "")),
                    })
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def _detail_json(self, rid: str) -> dict:
        url = f"https://{self.host}/api/outer/ats-apply/website/job"
        body = json.dumps({"orgId": self.org_id, "siteId":
                           int(self.site_id), "jobId": rid,
                           "locale": "en-US"}).encode()
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={"Content-Type": "application/json",
                     "User-Agent": USER_AGENT,
                     "Referer": self._list_url("social")})
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        if d.get("code") not in (0, None):
            raise RuntimeError(f"mokahr detail code={d.get('code')}")
        return d.get("data") or {}

    def _tt_from(self, commitment: str) -> str:
        s = (commitment or "").strip().lower()
        if not s:
            return ""
        if "全职" in s or "full" in s:
            return "Full time"
        if "兼职" in s or "part" in s:
            return "Part time"
        if "实习" in s or "intern" in s:
            return "Internship"
        return commitment

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._rows()
        rows: dict[str, dict] = {}
        dropped = kept_remote = 0
        for j in all_rows:
            is_remote = "remote" in j["loc"].lower()
            if geo_scope == "non_cn":
                if _text_is_cn_sited(j["loc"]) and not is_remote:
                    dropped += 1
                    continue
            elif country:
                if not _plain_loc_in_country(j["loc"], country):
                    if include_remote and is_remote:
                        kept_remote += 1
                    else:
                        dropped += 1
                        continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "",
                "url": f"{self._list_url('social')}#/job/{j['rid']}",
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": _posted_label(j["iso"] or None)[0],
                "timeType": "",
                "bulletFields": [j["rid"]],
                "ats": "mokahr",
                "departments": [j["dept"]] if j["dept"] else [],
                "countries": [],
                "remoteType": "remote" if is_remote else "",
            }
        meta = {
            "complete": True, "total": len(all_rows), "pages": 1,
            "country_client": False, "client_filtered": dropped,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "", "ats": "mokahr",
        }
        print(f"[{progress_label}] mokahr:{self.org_id}: {len(rows)} "
              f"rows" + (f" ({dropped} scope-dropped)" if dropped else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._rows() if x["rid"] == rid), None)
        if j is None:
            return None
        try:
            d = self._detail_json(rid)
        except Exception:
            d = {}
        desc = str(d.get("jobDescription") or "")
        desc = re.sub(r"<[^>]+>", " ", desc)
        desc = unescape(re.sub(r"[ \t]{2,}", " ", desc)).strip()
        locs = d.get("locations") or []
        loc = "; ".join(
            str(x.get("countryDescription") or x.get("country") or "")
            for x in locs if x) or j["loc"]
        iso = str(d.get("publishedAt") or j["iso"] or "")
        label, iso_n = _posted_label(iso or None)
        return {
            "jobPostingInfo": {
                "title": str(d.get("title") or j["title"]),
                "location": loc or "See posting",
                "additionalLocations": [],
                "jobDescription": desc,
                "timeType": self._tt_from(str(d.get("commitment") or "")),
                "startDate": "",
                "externalUrl": f"{self._list_url('social')}#/job/{rid}",
                "jobReqId": rid,
                "postedOn": label,
                "country": None,
            },
            "hiringOrganization": {
                "name": str((d.get("orgId") or self.org_id))},
            "similarJobs": [],
            "firstPublishedIso": iso_n,
        }


class PersonioAdapter:
    """ats:personio:{slug} — the PUBLIC Personio XML feed
    ({slug}.jobs.personio.com/xml; re_trina, live-pinned 2026-10-11 —
    no auth, no CF, tier-0 from every egress).

    One <position> per row: <name> title, <office> location,
    <subcompany> legal entity, <department>, <employmentType>,
    <schedule>, <createdAt> (ISO), <jobDescriptions> carrying the
    FULL JD sections inline (the greenhouse economics — no detail
    fetch). Detail URL = /job/{id} (SSR apply page)."""

    KIND = "personio"

    def __init__(self, org: str, cfg: Config):
        self.org = org.strip().rstrip(".")
        self.slug = self.org.replace(".jobs.personio.com", "")
        self.cfg = cfg

    def _rows(self) -> list[dict]:
        key = f"personio:{self.slug}"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        import xml.etree.ElementTree as ET
        url = f"https://{self.slug}.jobs.personio.com/xml"
        text = _fetch_text_resilient(url, key, self.cfg)
        root = ET.fromstring(text.encode("utf-8"))
        rows: list[dict] = []
        for pos in root.iter("position"):
            def tag(name: str) -> str:
                e = pos.find(name)
                return (e.text or "").strip() if e is not None else ""
            rid = tag("id")
            if not rid:
                continue
            jd_parts = []
            for jd in pos.iter("jobDescription"):
                nm = jd.find("name")
                val = jd.find("value")
                if nm is not None and val is not None and val.text:
                    jd_parts.append(f"{(nm.text or '').strip()}:\n"
                                    + _block_text(val.text))
            sub = tag("subcompany")
            office = tag("office")
            rows.append({
                "rid": rid, "title": tag("name"),
                "loc": ", ".join(x for x in (office, sub) if x),
                "dept": tag("department"),
                "iso": tag("createdAt"),
                "tt": tag("schedule"),
                "emp": tag("employmentType"),
                "jd": "\n\n".join(jd_parts),
            })
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._rows()
        rows: dict[str, dict] = {}
        dropped = dropped_tt = kept_remote = 0
        for j in all_rows:
            tt = _TT.get(j["tt"].lower(), j["tt"].title()
                         if j["tt"] else "")
            if (time_type and tt
                    and tt.lower() != time_type.lower()):
                dropped_tt += 1
                continue
            blob = (j["loc"] + " " + j["title"]).lower()
            is_remote = "remote" in blob or "home based" in blob
            if geo_scope == "non_cn":
                if _text_is_cn_sited(j["loc"]) and not is_remote:
                    dropped += 1
                    continue
            elif country:
                if not _plain_loc_in_country(j["loc"], country):
                    if include_remote and is_remote:
                        kept_remote += 1
                    else:
                        dropped += 1
                        continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "",
                "url": f"https://{self.slug}.jobs.personio.com/job/"
                       f"{j['rid']}",
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": _posted_label(j["iso"] or None)[0],
                "timeType": tt,
                "bulletFields": [j["rid"]],
                "ats": "personio",
                "departments": [j["dept"]] if j["dept"] else [],
                "countries": [],
                "remoteType": "remote" if is_remote else "",
            }
        meta = {
            "complete": True, "total": len(all_rows), "pages": 1,
            "country_client": False,
            "client_filtered": dropped + dropped_tt,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "", "ats": "personio",
        }
        print(f"[{progress_label}] personio:{self.slug}: {len(rows)} "
              f"rows" + (f" ({dropped + dropped_tt} dropped client-side)"
                         if (dropped + dropped_tt) else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._rows() if x["rid"] == rid), None)
        if j is None:
            return None
        tt = _TT.get(j["tt"].lower(), j["tt"].title() if j["tt"] else "")
        if time_type and tt and tt.lower() != time_type.lower():
            return None
        label, iso = _posted_label(j["iso"] or None)
        return {
            "jobPostingInfo": {
                "title": j["title"],
                "location": j["loc"] or "See posting",
                "additionalLocations": [],
                "jobDescription": j["jd"],
                "timeType": tt,
                "startDate": "",
                "externalUrl": f"https://{self.slug}.jobs.personio.com"
                               f"/job/{rid}",
                "jobReqId": rid,
                "postedOn": label,
                "country": None,
            },
            "hiringOrganization": {"name": ""},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }


class LongiAdapter:
    """custom:longi — LONGi's Strapi JSON API
    (website-console.longi.com/job-openings, re_longi live-pinned
    2026-10-11; the www site is a Nuxt SPA with NO static rows).

    Rows: title, city/country (structured), job_category,
    responsibilities + qualifications (HTML), published_at (ISO),
    job_id (the requisition = reqId), recruiter_email. NO per-job URL
    exists (cards expand inline; /us/jobs/{job_id} is 404) — the row
    IS the detail (email-apply class)."""

    KIND = "longi"
    _API = "https://website-console.longi.com/job-openings"

    def __init__(self, org: str, cfg: Config):
        self.cfg = cfg

    def _rows(self) -> list[dict]:
        key = "longi:rows"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        rows: list[dict] = []
        start = 0
        for _ in range(40):        # 40 × 50 = 2000-row guard
            url = (f"{self._API}?_limit=50&_start={start}"
                   f"&title_contains=&_sort=updated_at%3ADESC")
            page = fetch_json(url, cfg=self.cfg)
            if not isinstance(page, list) or not page:
                break
            for j in page:
                rid = str(j.get("job_id") or j.get("id") or "")
                if not rid:
                    continue
                city = str((j.get("city") or {}).get("name") or "")
                ctry = str((j.get("country") or {}).get("name") or "")
                desc = _block_text(str(j.get("responsibilities") or ""))
                qual = _block_text(str(j.get("qualifications") or ""))
                if qual:
                    desc += "\n\nQualifications:\n" + qual
                rows.append({
                    "rid": rid, "title": str(j.get("title") or ""),
                    "loc": ", ".join(x for x in (city, ctry) if x),
                    "dept": str((j.get("job_category") or {}).get("name")
                                or ""),
                    "iso": str(j.get("published_at") or ""),
                    "jd": desc,
                    "apply": str(j.get("recruiter_email") or ""),
                })
            if len(page) < 50:
                break
            start += 50
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._rows()
        rows: dict[str, dict] = {}
        dropped = kept_remote = 0
        for j in all_rows:
            is_remote = "remote" in (j["loc"] + j["title"]).lower()
            if geo_scope == "non_cn":
                if _text_is_cn_sited(j["loc"]) and not is_remote:
                    dropped += 1
                    continue
            elif country:
                if not _plain_loc_in_country(j["loc"], country):
                    if include_remote and is_remote:
                        kept_remote += 1
                    else:
                        dropped += 1
                        continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "LONGi",
                "url": "https://www.longi.com/us/jobs/",
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": _posted_label(j["iso"] or None)[0],
                "timeType": "",
                "bulletFields": [j["rid"]],
                "ats": "longi",
                "departments": [j["dept"]] if j["dept"] else [],
                "countries": [],
                "remoteType": "remote" if is_remote else "",
            }
        meta = {
            "complete": True, "total": len(all_rows), "pages": 1,
            "country_client": False, "client_filtered": dropped,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "", "ats": "longi",
        }
        print(f"[{progress_label}] longi: {len(rows)} rows"
              + (f" ({dropped} scope-dropped)" if dropped else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._rows() if x["rid"] == rid), None)
        if j is None:
            return None
        label, iso = _posted_label(j["iso"] or None)
        return {
            "jobPostingInfo": {
                "title": j["title"],
                "location": j["loc"] or "See posting",
                "additionalLocations": [],
                "jobDescription": j["jd"]
                + (f"\n\nApply: {j['apply']}" if j["apply"] else ""),
                "timeType": "",
                "startDate": "",
                "externalUrl": "https://www.longi.com/us/jobs/",
                "jobReqId": rid,
                "postedOn": label,
                "country": None,
            },
            "hiringOrganization": {"name": "LONGi"},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }


class SFUSAdapter:
    """custom:sfus — SF Express International's US careers page
    (re_sfus live-pinned 2026-10-11): SSR Nuxt page with a
    window.__NUXT__ island; the jobs are 【Title】 blocks inside
    data[0].result[0].content — a JS-escaped HTML string at ~810KB
    offset (truncating the fetch <850KB silently LOOKS like an empty
    SPA — the B1 trap). 6 US rows (Carson CA ×5, Springfield Garden
    NY), $74–79k salaries, apply-by-email @kex-sf.com."""

    KIND = "sfus"
    _URL = "https://www.sf-international.com/us/en/about/careers"

    def __init__(self, org: str, cfg: Config):
        self.cfg = cfg

    def _content_html(self) -> str:
        key = "sfus:content"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        html = _fetch_text_resilient(self._URL, "custom:sfus", self.cfg)
        m = re.search(r'name:\s*"Career"[^}]*?content:\s*"((?:[^"\\]|'
                      r'\\.)*)"', html)
        if not m:
            m = re.search(r'content:\s*"((?:[^"\\]|\\.){5000,})"', html)
        if not m:
            raise RuntimeError(
                "sfus: no Career content island in __NUXT__ (page "
                f"shape changed; len={len(html)})")
        raw = m.group(1)
        try:
            content = json.loads(f'"{raw}"')
        except Exception:
            content = raw.replace("\\n", "\n").replace(
                '\\"', '"').replace("\\\\", "\\")
        _CACHE[key] = (time.monotonic(), content)
        return content

    def _rows(self) -> list[dict]:
        key = "sfus:rows"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        content = self._content_html()
        rows: list[dict] = []
        blocks = re.split(r'(?=【[^】]+】)', content)
        for b in blocks:
            tm = re.search(r'【([^】]+)】', b)
            if not tm or "Send Resume" not in b:
                continue
            title = tm.group(1).strip()
            rid = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
            loc = ""
            lm = re.search(
                r'Location[：:]\s*(?:&nbsp;|\s)*(?:</?[^>]+>\s*)*'
                r'([^<\n]{2,60})', b)
            if lm:
                loc = _strip_tags(lm.group(1))
            sal = ""
            sm = re.search(r'Salary[：:]\s*(?:&nbsp;|\s)*(?:</?[^>]+>'
                           r'\s*)*(\$[0-9][^<\n]{0,20})', b)
            if sm:
                sal = _strip_tags(sm.group(1))
            jd = _block_text(b)
            if sal and sal not in jd:
                jd = f"Salary: {sal}\n" + jd
            emails = sorted(set(re.findall(
                r'[\w\.\-]+@kex-sf\.com', b)))
            if emails:
                jd += "\n\nSend resume to: " + "; ".join(emails)
            rows.append({"rid": rid, "title": title, "loc": loc,
                         "jd": jd})
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._rows()
        rows: dict[str, dict] = {}
        dropped = 0
        for j in all_rows:
            if country and not _plain_loc_in_country(j["loc"], country):
                dropped += 1
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "SF Express (US)",
                "url": self._URL,
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": "",
                "timeType": "",
                "bulletFields": [j["rid"]],
                "ats": "sfus",
                "countries": [],
            }
        meta = {
            "complete": True, "total": len(all_rows), "pages": 1,
            "country_client": False, "client_filtered": dropped,
            "geo_scope": geo_scope or "", "ats": "sfus",
        }
        print(f"[{progress_label}] sfus: {len(rows)} rows"
              + (f" ({dropped} dropped)" if dropped else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._rows() if x["rid"] == rid), None)
        if j is None:
            return None
        return {
            "jobPostingInfo": {
                "title": j["title"],
                "location": j["loc"] or "See posting",
                "additionalLocations": [],
                "jobDescription": j["jd"],
                "timeType": "",
                "startDate": "",
                "externalUrl": self._URL,
                "jobReqId": rid,
                "postedOn": "",
                "country": None,
            },
            "hiringOrganization": {"name": "SF Express (US)"},
            "similarJobs": [],
        }


class InfoldAdapter:
    """custom:infold — Infold Games' custom engine API
    (POST chaos.infoldgames.com/v2/engine, re_infold live-pinned
    2026-10-11; the /EN board is a React SPA whose data comes from
    this endpoint — no auth, no cookies).

    List body: {act_id:1803, flow_alias:"8924", website_id, page_size,
    page_token, ...}; rows = data.data.items[] with STRUCTURED
    address_list (country names), description+requirement (the full
    JD — no detail fetch), job_recruitment_type (tt), create_time
    (epoch-ms). Detail flow_alias "8926" exists but the list payload
    is already complete (page_token cursor + has_more)."""

    KIND = "infold"
    _ENGINE = "https://chaos.infoldgames.com/v2/engine"
    _WEBSITE_ID = "7224436604932475191"      # EN prod

    def __init__(self, org: str, cfg: Config):
        self.cfg = cfg

    def _rows(self) -> list[dict]:
        key = "infold:rows"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        rows: list[dict] = []
        page_token = ""
        for _ in range(50):
            body = json.dumps({
                "act_id": 1803, "flow_alias": "8924",
                "website_id": self._WEBSITE_ID,
                "page_size": 50, "page_token": page_token,
                "city_code_list": [], "job_function_id_list": [],
                "keyword": ""}).encode()
            req = urllib.request.Request(
                self._ENGINE, data=body, method="POST",
                headers={"Content-Type": "application/json",
                         "User-Agent": USER_AGENT,
                         "Referer": "https://career.infoldgames.com/EN"})
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.loads(r.read().decode("utf-8", "replace"))
            data = ((d.get("data") or {}).get("data")) or {}
            items = data.get("items") or []
            for it in items:
                rid = str(it.get("id") or "")
                if not rid:
                    continue
                locs = []
                for a in (it.get("address_list") or []):
                    ctry = ((a.get("country") or {}).get("name")
                            or {}).get("en_us") or ""
                    city = ((a.get("city") or {}).get("name")
                            or {}).get("en_us") or ""
                    locs.append(", ".join(x for x in (city, ctry) if x))
                jd = _block_text(str(it.get("description") or ""))
                req_ = _block_text(str(it.get("requirement") or ""))
                if req_:
                    jd += "\n\nRequirements:\n" + req_
                ct = str(it.get("create_time") or "")
                iso = ""
                if ct.isdigit():
                    iso = datetime.fromtimestamp(
                        int(ct) / 1000,
                        tz=timezone.utc).date().isoformat()
                rows.append({
                    "rid": rid, "title": str(it.get("title") or ""),
                    "loc": " | ".join(locs),
                    "dept": str(((it.get("job_department") or {})
                                 .get("name") or {}).get("en_us") or ""),
                    "tt": str(((it.get("job_recruitment_type") or {})
                               .get("name") or {}).get("en_us") or ""),
                    "iso": iso, "jd": jd,
                })
            if not data.get("has_more"):
                break
            page_token = str(data.get("page_token") or "")
            if not page_token:
                break
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._rows()
        rows: dict[str, dict] = {}
        dropped = kept_remote = 0
        for j in all_rows:
            tt = _TT.get(j["tt"].lower().replace("-", " "),
                         j["tt"]) if j["tt"] else ""
            if (time_type and tt
                    and tt.lower() != time_type.lower()):
                continue
            if country and not _plain_loc_in_country(j["loc"], country):
                if "remote" in j["loc"].lower():
                    kept_remote += 1
                else:
                    dropped += 1
                    continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "Infold Games",
                "url": f"https://career.infoldgames.com/EN/job/"
                       f"{j['rid']}",
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": _posted_label(j["iso"] or None)[0],
                "timeType": tt,
                "bulletFields": [j["rid"]],
                "ats": "infold",
                "departments": [j["dept"]] if j["dept"] else [],
                "countries": [],
            }
        meta = {
            "complete": True, "total": len(all_rows), "pages": 1,
            "country_client": False, "client_filtered": dropped,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "", "ats": "infold",
        }
        print(f"[{progress_label}] infold: {len(rows)} rows"
              + (f" ({dropped} dropped)" if dropped else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._rows() if x["rid"] == rid), None)
        if j is None:
            return None
        tt = _TT.get(j["tt"].lower().replace("-", " "),
                     j["tt"]) if j["tt"] else ""
        label, iso = _posted_label(j["iso"] or None)
        return {
            "jobPostingInfo": {
                "title": j["title"],
                "location": j["loc"] or "See posting",
                "additionalLocations": [],
                "jobDescription": j["jd"],
                "timeType": tt,
                "startDate": "",
                "externalUrl": f"https://career.infoldgames.com/EN/job/"
                               f"{rid}",
                "jobReqId": rid,
                "postedOn": label,
                "country": None,
            },
            "hiringOrganization": {"name": "Infold Games"},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }


class IsolvedAdapter:
    """ats:isolved:{subdomain}|{domainId} — isolved Hire
    ("Applicant Pro") core API (re_pharmaron_isolved live-pinned
    2026-10-11; discovered via the Vue JobListings chunk).

    List: GET https://{sub}.isolvedhire.com/core/jobs/{domainId}
    ?getParams=<url-encoded JSON> (the getParams MUST be present —
    without it the PHP controller 500s). data.jobs[] = the WHOLE
    board in one call (32/32 Pharmaron rows live-verified):
    id, title, jobLocation, iso3 (structured country),
    employmentType, startDateRef, orgTitle, jobCategory,
    minSalary/maxSalary, jobUrl.
    Detail = jobUrl (SSR) with a FULL JSON-LD JobPosting (datePosted
    EXACT, description, employmentType, baseSalary, geo)."""

    KIND = "isolved"

    def __init__(self, org: str, cfg: Config):
        parts = [p for p in (org or "").split("|") if p]
        if len(parts) < 2:
            raise ValueError(
                "isolved spec needs subdomain|domainId (e.g. "
                "pharmaron|5164)")
        self.sub, self.domain_id = parts[0], parts[1]
        self.cfg = cfg

    def _list_url(self) -> str:
        gp = json.dumps({
            "cityUrl": "", "countryAbbreviation": "",
            "stateAbbreviation": "", "isInternal": 0,
            "showLocation": 1, "showPayFrequency": 1,
            "showEmploymentType": 1})
        from urllib.parse import quote
        return (f"https://{self.sub}.isolvedhire.com/core/jobs/"
                f"{self.domain_id}?getParams={quote(gp)}")

    def _rows(self) -> list[dict]:
        key = f"isolved:{self.sub}:{self.domain_id}"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        try:
            d = fetch_json(self._list_url(), cfg=self.cfg)
        except Exception:
            # S31 (watch #120): isolvedhire.com 403s the GHA Azure
            # egress with an HTML challenge (fine from HK) — the
            # Netlify US inline transport passes (live-verified
            # 2026-10-11). Free tier, no credits.
            from ..transport import netlify_fetch_json
            d = netlify_fetch_json(self._list_url(), cfg=self.cfg)
        jobs = (d.get("data") or d).get("jobs") or []
        rows: list[dict] = []
        for j in jobs:
            rid = str(j.get("id") or "")
            if not rid:
                continue
            rows.append({
                "rid": rid,
                "title": str(j.get("title") or "").strip(),
                "loc": str(j.get("jobLocation") or ""),
                "dept": str(j.get("orgTitle") or
                            j.get("jobCategory") or ""),
                "iso": str(j.get("startDateRef") or ""),
                "tt": str(j.get("employmentType") or ""),
                "url": str(j.get("jobUrl") or ""),
                "salary": " ".join(x for x in (
                    str(j.get("minSalary") or ""),
                    str(j.get("maxSalary") or "")) if x and x != "0"),
            })
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def _detail(self, j: dict) -> dict:
        url = j["url"] or (f"https://{self.sub}.isolvedhire.com/jobs/"
                           f"{j['rid']}")
        html = _fetch_text_resilient(
            url, f"ats:isolved:{self.sub}:{j['rid']}", self.cfg)
        jp = None
        for m in re.finditer(
                r'<script[^>]+application/ld\+json[^>]*>\s*(.*?)'
                r'</script>', html, re.S):
            try:
                d = json.loads(m.group(1), strict=False)
            except Exception:
                continue
            if isinstance(d, dict) and d.get("@type") == "JobPosting":
                jp = d
                break
        if not jp:
            return {}
        loc = ""
        try:
            addr = ((jp.get("jobLocation") or {}).get("address") or {})
            loc = ", ".join(x for x in (
                str(addr.get("addressLocality") or ""),
                str(addr.get("addressRegion") or "")) if x)
        except Exception:
            loc = ""
        sal = ""
        try:
            bs = jp.get("baseSalary") or {}
            val = bs.get("value") or {}
            sal = f"{val.get('minValue', '')} - " \
                  f"{val.get('maxValue', '')} {bs.get('currency', '')}"
        except Exception:
            sal = ""
        return {"title": str(jp.get("title") or ""),
                "desc": str(jp.get("description") or ""),
                "date": str(jp.get("datePosted") or ""),
                "tt": str(jp.get("employmentType") or ""),
                "loc": loc, "salary": sal,
                "org": str(((jp.get("hiringOrganization") or {})
                            .get("name")) or "")}

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._rows()
        rows: dict[str, dict] = {}
        dropped = 0
        for j in all_rows:
            tt = _TT.get(j["tt"].lower(), j["tt"])
            if (time_type and tt
                    and tt.lower() != time_type.lower()):
                continue
            if country and not _plain_loc_in_country(j["loc"], country):
                dropped += 1
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "",
                "url": j["url"],
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": _posted_label(j["iso"] or None)[0],
                "timeType": tt,
                "bulletFields": [j["rid"]],
                "ats": "isolved",
                "departments": [j["dept"]] if j["dept"] else [],
                "countries": [],
            }
        meta = {
            "complete": True, "total": len(all_rows), "pages": 1,
            "country_client": False, "client_filtered": dropped,
            "geo_scope": geo_scope or "", "ats": "isolved",
        }
        print(f"[{progress_label}] isolved:{self.sub}: {len(rows)} rows"
              + (f" ({dropped} dropped)" if dropped else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._rows() if x["rid"] == rid), None)
        if j is None:
            return None
        d = self._detail(j)
        desc = d.get("desc") or ""
        if d.get("salary") and d["salary"] not in desc:
            desc = f"Salary: {d['salary']}\n\n" + desc
        label, iso = _posted_label(d.get("date") or j["iso"] or None)
        tt = _TT.get(d.get("tt", "").lower(), d.get("tt")
                     or _TT.get(j["tt"].lower(), j["tt"]))
        return {
            "jobPostingInfo": {
                "title": d.get("title") or j["title"],
                "location": d.get("loc") or j["loc"] or "See posting",
                "additionalLocations": [],
                "jobDescription": desc,
                "timeType": tt,
                "startDate": "",
                "externalUrl": j["url"],
                "jobReqId": rid,
                "postedOn": label,
                "country": None,
            },
            "hiringOrganization": {"name": d.get("org") or ""},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }


class TribepadAdapter:
    """ats:tribepad:{host} — Tribepad SSR search boards
    (re_pharmaron_tribepad live-pinned 2026-10-11 — NOT the Radancy
    dialect; server-rendered <li> rows + itemprop microdata).

    List: /jobs/search/{countryId}/{page} (countryId -1 = all;
    10 rows/page; the empty marker ends the walk). Rows carry
    job-list-title, itemprop address/employmentType/datePosted
    ("9 October, 2026"). Detail = the job URL with a full JSON-LD
    JobPosting (datePosted EXACT ISO, description, geo)."""

    KIND = "tribepad"

    def __init__(self, org: str, cfg: Config):
        self.host = org.strip("/")
        self.cfg = cfg

    def _page(self, page: int) -> tuple[list[dict], str]:
        url = f"https://{self.host}/jobs/search/-1/{page}"
        html = _fetch_text_cached(
            url, f"ats:tribepad:{self.host}:p{page}", self.cfg)
        rows: list[dict] = []
        for m in re.finditer(
                r'<li>\s*<a href="(https?://[^"]+/jobs/job/[^"]+)"'
                r'[^>]*>(.*?)</a>', html, re.S):
            href, frag = m.group(1), m.group(2)
            rid = href.rstrip("/").rsplit("/", 1)[-1]
            t = re.search(r'job-list-title[^>]*>\s*([^<]+)', frag)
            if not t:
                continue
            loc = re.search(r"itemprop='address'>([^<]+)<", frag)
            tt = re.search(
                r"itemprop='employmentType'>\s*<i[^>]*></i>\s*([^<]+)",
                frag)
            dt = re.search(r"datePosted'>\s*([^<]+?)\s*</span>", frag)
            rows.append({
                "rid": rid, "href": href,
                "title": _strip_tags(t.group(1)),
                "loc": _strip_tags(loc.group(1)) if loc else "",
                "tt": _strip_tags(tt.group(1)) if tt else "",
                "date": _strip_tags(dt.group(1)) if dt else "",
            })
        return rows, html

    def _rows(self) -> list[dict]:
        key = f"tribepad:{self.host}"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        all_rows: list[dict] = []
        seen: set[str] = set()
        for page in range(1, 51):        # 50-page guard
            rows, html = self._page(page)
            new = [r for r in rows if r["rid"] not in seen]
            if not new:
                break
            if "no jobs matching your search" in html.lower() and not rows:
                break
            for r in new:
                seen.add(r["rid"])
            all_rows.extend(new)
            if len(rows) < 10:
                break
        _CACHE[key] = (time.monotonic(), all_rows)
        return all_rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._rows()
        rows: dict[str, dict] = {}
        dropped = dropped_tt = kept_remote = 0
        for j in all_rows:
            tt = _TT.get(j["tt"].lower(), j["tt"])
            if (time_type and tt
                    and tt.lower() != time_type.lower()):
                dropped_tt += 1
                continue
            is_remote = "remote" in (j["loc"] + j["title"]).lower()
            if geo_scope == "non_cn":
                if _text_is_cn_sited(j["loc"]) and not is_remote:
                    dropped += 1
                    continue
            elif country:
                if not _plain_loc_in_country(j["loc"], country):
                    if include_remote and is_remote:
                        kept_remote += 1
                    else:
                        dropped += 1
                        continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": "",
                "url": j["href"],
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": "",
                "timeType": tt,
                "bulletFields": [j["rid"]],
                "ats": "tribepad",
                "countries": [],
                "remoteType": "remote" if is_remote else "",
            }
        meta = {
            "complete": True, "total": len(all_rows), "pages": 1,
            "country_client": False,
            "client_filtered": dropped + dropped_tt,
            "kept_remote": kept_remote,
            "geo_scope": geo_scope or "", "ats": "tribepad",
        }
        print(f"[{progress_label}] tribepad:{self.host}: {len(rows)} "
              f"rows" + (f" ({dropped + dropped_tt} dropped client-side)"
                         if (dropped + dropped_tt) else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._rows() if x["rid"] == rid), None)
        if j is None:
            return None
        html = _fetch_text_cached(
            j["href"], f"ats:tribepad:{self.host}:detail:{rid}",
            self.cfg)
        jp = None
        blob = ""
        for m in re.finditer(
                r'<script[^>]+application/ld\+json[^>]*>\s*(.*?)'
                r'</script>', html, re.S):
            try:
                d = json.loads(m.group(1), strict=False)
            except Exception:
                # Tribepad's own JSON-LD carries UNESCAPED quotes in
                # the description value (re_pharmaron_tribepad) —
                # fall through to the tolerant field scan below
                if '"JobPosting"' in m.group(1):
                    blob = m.group(1)
                continue
            if isinstance(d, dict) and d.get("@type") == "JobPosting":
                jp = d
                break
        desc = str((jp or {}).get("description") or "")
        if not desc and blob:
            dm = re.search(
                r'"description"\s*:\s*"(.*)"\s*,\s*"datePosted"',
                blob, re.S)
            if dm:
                raw = dm.group(1)
                out, i = [], 0
                while i < len(raw):
                    if raw[i] == "\\" and i + 1 < len(raw):
                        out.append({"n": "\n", "r": "\r", "t": "\t"}.get(
                            raw[i + 1], raw[i + 1]))
                        i += 2
                    else:
                        out.append(raw[i])
                        i += 1
                desc = "".join(out).strip()
            if not jp:
                tm = re.search(r'"title"\s*:\s*"([^"]+)"', blob)
                om = re.search(r'"hiringOrganization"\s*:\s*.*?'
                               r'"name"\s*:\s*"([^"]+)"', blob, re.S)
                dpm = re.search(r'"datePosted"\s*:\s*"([^"]+)"', blob)
                jp = {"title": tm.group(1) if tm else "",
                      "hiringOrganization": {"name": om.group(1)
                                             if om else ""},
                      "datePosted": dpm.group(1) if dpm else ""}
        if not desc:
            m = re.search(
                r'<div class="job-description[^"]*"[^>]*>(.*?)</div>',
                html, re.S)
            if m:
                desc = _block_text(m.group(1))
        loc = j["loc"]
        try:
            addr = (((jp or {}).get("jobLocation") or {})
                    .get("address") or {})
            cand = ", ".join(x for x in (
                str(addr.get("addressLocality") or ""),
                str(addr.get("addressRegion") or ""),
                str(addr.get("addressCountry") or "")) if x)
            if cand:
                loc = cand
        except Exception:
            pass
        label, iso = _posted_label(
            str((jp or {}).get("datePosted") or "") or None)
        return {
            "jobPostingInfo": {
                "title": str((jp or {}).get("title") or j["title"]),
                "location": loc or "See posting",
                "additionalLocations": [],
                "jobDescription": desc,
                "timeType": j["tt"],
                "startDate": "",
                "externalUrl": j["href"],
                "jobReqId": rid,
                "postedOn": label,
                "country": None,
            },
            "hiringOrganization": {
                "name": str((((jp or {}) .get("hiringOrganization")
                              or {}).get("name")) or "")},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }


class CWSJobsAdapter:
    """ats:cwsjobs:{companyUuid} — the Symphony Talent Findly
    "m-cloud" jobs API behind CWS-Jobs WordPress skins
    (re_structuretx live-pinned 2026-10-11).

    GET https://jobsapi-google.m-cloud.io/api/job/search
    ?callback=CWS.jobs.jobCallback&pageSize=10&offset=N
    &companyName=companies/{uuid}
    &customAttributeFilter=(primary_country="US" OR ...)
    &orderBy=posting_publish_time desc
    → JSONP wrapper; searchResults[].job with STRUCTURED
    primary_city/state/country, primary_category, open_date (EXACT
    ISO), salary, employment_type, url AND the full description HTML
    inline (no detail fetch — greenhouse economics). The US
    country filter is baked into the request (structuretx is a
    US-employer board; the census scope)."""

    KIND = "cwsjobs"
    _API = "https://jobsapi-google.m-cloud.io/api/job/search"

    def __init__(self, org: str, cfg: Config):
        self.uuid = org.strip("/")
        self.cfg = cfg

    def _rows(self) -> list[dict]:
        key = f"cwsjobs:{self.uuid}"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        from urllib.parse import quote
        rows: list[dict] = []
        offset = 0
        total = None
        for _ in range(60):        # 60 × 10 = 600-row guard
            url = (f"{self._API}?callback=CWS.jobs.jobCallback"
                   f"&pageSize=10&offset={offset}"
                   f"&companyName=companies%2F{quote(self.uuid)}"
                   f"&customAttributeFilter=(primary_country%3D%22US%22"
                   f"%20OR%20primary_country%3D%22United%20States%22)"
                   f"&orderBy=posting_publish_time%20desc")
            text = _fetch_text_resilient(url, key, self.cfg)
            m = re.search(
                r'^\s*CWS\.jobs\.jobCallback\((.*)\)\s*;?\s*$', text,
                re.S)
            payload = json.loads(m.group(1) if m else text)
            total = int(payload.get("totalHits") or total or 0)
            for sr in (payload.get("searchResults") or []):
                j = sr.get("job") or {}
                rid = str(j.get("id") or "")
                if not rid:
                    continue
                loc = ", ".join(x for x in (
                    str(j.get("primary_city") or ""),
                    str(j.get("primary_state") or ""),
                    str(j.get("primary_country") or "")) if x)
                rows.append({
                    "rid": rid,
                    "title": str(j.get("title") or ""),
                    "loc": loc,
                    "dept": str(j.get("primary_category") or ""),
                    "iso": str(j.get("open_date") or ""),
                    "tt": str(j.get("employment_type") or ""),
                    "salary": str(j.get("salary") or ""),
                    "url": str(j.get("url") or ""),
                    "jd": _block_text(str(j.get("description") or "")),
                    "org": str(j.get("company_name") or ""),
                })
            if not total or offset + 10 >= total:
                break
            offset += 10
        _CACHE[key] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._rows()
        rows: dict[str, dict] = {}
        dropped = 0
        for j in all_rows:
            if country and not _plain_loc_in_country(j["loc"], country):
                dropped += 1
                continue
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": j["org"],
                "url": j["url"],
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": _posted_label(j["iso"] or None)[0],
                "timeType": "",
                "bulletFields": [j["rid"]],
                "ats": "cwsjobs",
                "departments": [j["dept"]] if j["dept"] else [],
                "countries": [],
            }
        meta = {
            "complete": True, "total": len(all_rows), "pages": 1,
            "country_client": False, "client_filtered": dropped,
            "geo_scope": geo_scope or "", "ats": "cwsjobs",
        }
        print(f"[{progress_label}] cwsjobs:{self.uuid[:18]}: "
              f"{len(rows)} rows"
              + (f" ({dropped} dropped)" if dropped else ""),
              file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/")
        j = next((x for x in self._rows() if x["rid"] == rid), None)
        if j is None:
            return None
        label, iso = _posted_label(j["iso"] or None)
        jd = j["jd"]
        if j["salary"] and j["salary"] not in jd:
            jd = f"Salary: {j['salary']}\n\n" + jd
        return {
            "jobPostingInfo": {
                "title": j["title"],
                "location": j["loc"] or "See posting",
                "additionalLocations": [],
                "jobDescription": jd,
                "timeType": j["tt"],
                "startDate": "",
                "externalUrl": j["url"],
                "jobReqId": rid,
                "postedOn": label,
                "country": None,
            },
            "hiringOrganization": {"name": j["org"]},
            "similarJobs": [],
            "firstPublishedIso": iso,
        }


# ── S32: LinkedIn guest company feeds (custom:licompany:{key}) ──────────

class RateWalledError(RuntimeError):
    """S37-W1 (D-S37-1 R3b / review P1-1): the EGRESS-WALL family —
    LinkedIn guest feed HTTP 429 (rate-limit) or a 301/302 redirect
    verdict that carries a Location header (the authwall class — the
    guest session is redirected away from the feed). Raised by
    LinkedInCompanyAdapter._walk_entity after the 429 ladder;
    scripts/gha_board_watch.py catches it (AFTER _net_transient,
    BEFORE the terminal fail) and classifies the watch leg as
    'source_blocked' — loud-but-not-red: alerts.log + streak, state
    untouched, streak-capped escalation, auto-recovers when the
    egress re-serves. 403/5xx stay PLAIN RuntimeError: those are
    server-side VERDICTS, not egress walls."""


_LI_GUEST_SEARCH = ("https://www.linkedin.com/jobs-guest/jobs/api/"
                    "seeMoreJobPostings/search")
_LI_STUB_MAX_B = 100          # chromeless end-of-serving stub bound
_LI_429_LADDER = (45, 60, 90)  # S33: page-0 429 backoff ladder (deep
                               # pages use only the first rung)


class LinkedInCompanyAdapter:
    """custom:licompany:{key} — a LinkedIn-guest company feed as a board.

    Discovery (S32, measured): jobs-guest/api/typeaheadHands — the
    typeahead endpoint resolves company display names to numeric URNs
    without auth; the URN pins the f_C company facet on the GUEST
    search endpoint (the main-SPA f_C is authwalled — never probed
    pre-S32). ~10 cards/page, `start` true offset, f_TPR 30-day window
    (matching postings older than 30d are not served — a gone-mark on
    this board means "left the 30d window", documented D-S32-1).

    Contracts (LICOMPANY_CONTRACTS below): company / urn / li_variants
    (EXACT card company-strings, lowercased — equality, never substring:
    "firework" must not match "fireworks ai"). Multi-entity companies
    measured zero rows on non-primary entities (probe9) — v1 pins ONE
    urn per company; entity aliases are a future additive.

    Honesty guards (audit/s32_review_findings.md P0-2/P0-3):
      - f_C hard-asserted non-empty numeric on EVERY request (a dropped
        param serves the GLOBAL US feed under this company's name);
      - stub signature (non-empty, <_LI_STUB_MAX_B bytes, no card
        chrome) = genuine end-of-serving (also the 0-posting verdict);
      - 0 cards + any OTHER body shape = blocked_empty: complete=False
        (retryable, never terminal — the S9/A8 doctrine);
      - >0 cards + zero li_variant matches = ValueError (wrong or
        renamed entity — the Onyx-RIP/LeSportsac card shape);
      - HTTP != 200 raises (S37-W1: the wall family {429,
        302-with-Location authwall} raises the TYPED RateWalledError →
        the driver's source_blocked degrade; 403/5xx stay plain loud
        RuntimeError — server verdicts);
      - meta.complete False when ANY entity walk was blocked.
    """

    KIND = "licompany"

    def __init__(self, org: str, cfg: Config):
        if org not in LICOMPANY_CONTRACTS:
            raise ValueError(
                f"licompany: unknown contract {org!r} (known: "
                f"{sorted(LICOMPANY_CONTRACTS)})")
        self.key = org
        self.c = LICOMPANY_CONTRACTS[org]
        self.company = self.c["company"]
        self.ats = "licompany"
        self.cfg = cfg

    # -- transport: curl_cffi chrome131 primary (all S32 evidence was
    # gathered with it), plain requests fallback (fresh runners).
    def _get(self, url: str, params: dict) -> tuple[int, str, str]:
        last: Exception | None = None
        try:
            from curl_cffi import requests as cffi_requests
            r = cffi_requests.get(
                url, params=params, impersonate="chrome131",
                timeout=self.cfg.http_timeout_s,
                headers={"User-Agent": USER_AGENT},
                allow_redirects=False)
            return r.status_code, r.text, (r.headers.get("location") or "")
        except ImportError:
            pass
        except Exception as exc:            # network-class only — try plain
            last = exc
        import requests as _rq
        r = _rq.get(url, params=params, timeout=self.cfg.http_timeout_s,
                    headers={"User-Agent": USER_AGENT},
                    allow_redirects=False)
        return r.status_code, r.text, (r.headers.get("location") or "")

    @staticmethod
    def _parse_cards(html: str) -> list[dict]:
        out = []
        for m in re.finditer(
                r'data-entity-urn="urn:li:jobPosting:(\d+)"(.*?)</li>',
                html, re.DOTALL):
            jid, card = m.groups()
            t = re.search(r"base-search-card__title[^>]*>\s*(.*?)\s*"
                          r"</h3>", card, re.DOTALL)
            c = re.search(r"hidden-nested-link[^>]*>\s*(.*?)\s*</a>",
                          card, re.DOTALL)
            l = re.search(r"job-search-card__location[^>]*>\s*(.*?)"
                          r"\s*</span>", card, re.DOTALL)
            d = re.search(r'datetime="([^"]+)"', card)
            out.append({
                "rid": jid,
                "title": _strip_tags(t.group(1)) if t else "",
                "company": _strip_tags(c.group(1)) if c else "",
                "loc": _strip_tags(l.group(1)) if l else "",
                "iso": (d.group(1) or "")[:10] if d else "",
            })
        return out

    def _walk_entity(self, urn: str) -> tuple[list[dict], str]:
        """One entity's f_C feed. Returns (cards, status) where status
        is 'end' | 'tail' | 'blocked' (complete) or raises on hard
        failures (HTTP != 200, wrong-entity signature)."""
        if not (urn and str(urn).isdigit()):
            raise ValueError(
                f"licompany:{self.key}: URN {urn!r} is not a non-empty "
                f"numeric id — refusing to request an unscoped feed "
                f"(a dropped f_C serves the GLOBAL US feed)")
        rows: list[dict] = []
        offset = 0
        for _page in range(10):            # 10 pages x ~10 cards cap
            # S32 (li-watch #1): the GHA Azure day-one burst (~300
            # req/run-IP) tripped 429s on the LAST boards — a short
            # backoff + retry converts the transient burst-limit into
            # a delay instead of a failed board (state untouched was
            # the correct fail-safe, but retrying is cheaper than a
            # red run + manual re-dispatch).
            # S33 (li #4 + dormant #1, 10-12): the Azure 429 wall is
            # INTERMITTENT PER-REQUEST — boards SUCCEEDED between
            # 429-failed ones seconds apart, and one 45s retry was
            # too shallow (3+5 boards still red). Escalated ladder:
            # page-0 = 3 sleeps (45/60/90s, 4 attempts), deeper
            # pages = 1 (45s) — bounded, still fails loudly after
            # the ladder so state stays untouched on hard walls.
            params = {"f_C": str(urn), "location": self.c.get(
                "location", "United States"),
                "f_TPR": "r2592000", "sortBy": "DD", "start": str(offset)}
            ladder = list(_LI_429_LADDER) if offset == 0 else \
                list(_LI_429_LADDER[:1])
            # S37-W1 (D-S37-1 A4): the ladder-cut — the driver arms
            # LI_LADDER_CUT=1 for boards with an ACTIVE
            # source_blocked_streak (already known walled): probe with
            # the SINGLE 45s rung instead of the full 45/60/90 ladder —
            # 1/4 the full-wall cost while preserving auto-recovery
            # detection (a healthy 200 ends the walk; the driver's
            # healthy pass then resets the streak and the NEXT leg
            # re-arms the full ladder). Explicit env-var seam: this
            # adapter has no streak knowledge; the driver owns the
            # legs meta and sets/clears it per-watch around the list
            # fetch (gha_board_watch.run_watch).
            if os.environ.get("LI_LADDER_CUT") == "1":
                ladder = ladder[:1]
            code, body, loc_hdr = self._get(_LI_GUEST_SEARCH, params)
            for sleep_s in ladder:
                if code != 429:
                    break
                time.sleep(sleep_s)
                code, body, loc_hdr = self._get(
                    _LI_GUEST_SEARCH, params)
            if code != 200:
                hint = f" (302 -> {loc_hdr[:60]})" if code in (301, 302) \
                    else ""
                # S37-W1 (D-S37-1 R3b / A3): the WALL family {429,
                # 302-authwall} raises the TYPED RateWalledError (the
                # driver's source_blocked class); 403/5xx — and a
                # redirect with NO Location header (garden-variety
                # server oddity, not the authwall verdict) — stay
                # plain loud RuntimeError: server-side verdicts, not
                # egress walls.
                exc_type = RateWalledError if (
                    code == 429 or (code in (301, 302) and loc_hdr)) \
                    else RuntimeError
                raise exc_type(
                    f"licompany:{self.key}: LinkedIn guest feed HTTP "
                    f"{code}{hint} — wall/rate-limit, failing loudly")
            cards = self._parse_cards(body)
            if not cards:
                stub = (0 < len(body) < _LI_STUB_MAX_B
                        and "base-search-card" not in body)
                if stub:
                    return rows, "end"
                # 0 cards + any other shape: ambiguous soft wall —
                # retryable, NEVER terminal (S9/A8 blocked_empty).
                return rows, "blocked"
            matched = [c for c in cards
                       if c["company"].strip().lower() in self.c[
                           "li_variants"]]
            if not matched:
                raise ValueError(
                    f"licompany:{self.key}: feed page at start={offset} "
                    f"served {len(cards)} cards but NONE match the "
                    f"pinned li_variants {self.c['li_variants']} "
                    f"(companies seen: "
                    f"{sorted({c['company'] for c in cards})[:4]}) — "
                    f"wrong or renamed LinkedIn entity (URN drift)")
            rows.extend(matched)
            if len(cards) < 10:
                return rows, "tail"
            offset += len(cards)
            time.sleep(1.0)               # _PAGE_PAUSE politeness
        return rows, "end"

    def _rows(self) -> tuple[list[dict], bool]:
        key = f"licompany:{self.key}"
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL:
            return hit[1]
        complete = True
        agg: list[dict] = []
        seen: set[str] = set()
        for urn in [self.c["urn"]] + list(self.c.get("entity_ids", [])):
            cards, status = self._walk_entity(urn)
            for c in cards:
                if c["rid"] in seen:
                    continue
                seen.add(c["rid"])
                c["url"] = f"https://www.linkedin.com/jobs/view/{c['rid']}"
                agg.append(c)
            if status == "blocked":
                complete = False
        val = (agg, complete)
        _CACHE[key] = (time.monotonic(), val)
        return val

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        rows_raw, complete = self._rows()
        rows: dict[str, dict] = {}
        for j in rows_raw:
            rows[j["rid"]] = {
                "reqId": j["rid"],
                "title": j["title"],
                "company": self.company,
                "url": j["url"],
                "externalPath": f"/{j['rid']}",
                "locationsText": j["loc"],
                "postedOn": _posted_label(j["iso"] or None)[0],
                "timeType": "",
                "bulletFields": [j["rid"]],
                "ats": self.ats,
                "departments": [],
                "countries": [],
                "remoteType": "",
            }
        meta = {
            "complete": complete, "total": len(rows_raw), "pages": 1,
            "country_client": False,      # server-scoped (location facet)
            "client_filtered": 0, "kept_remote": 0,
            "geo_scope": "", "ats": self.ats,
        }
        if not complete:
            print(f"[{progress_label}] licompany:{self.key}: BLOCKED "
                  f"page shape (incomplete list; prior rows retained)",
                  file=sys.stderr, flush=True)
        print(f"[{progress_label}] licompany:{self.key}: {len(rows)} rows"
              f" (feed-scoped US)", file=sys.stderr, flush=True)
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("?")[0]
        if not rid.isdigit():
            return None
        code, body, _ = self._get(
            "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/"
            + rid, {})
        if code != 200:
            return None
        rows, _ = self._rows()
        j = next((x for x in rows if x["rid"] == rid), None)
        jd_m = re.search(
            r'show-more-less-html__markup[^>]*>(.*?)</div>', body,
            re.DOTALL)
        jd = _block_text(jd_m.group(1)) if jd_m else ""
        text = " ".join(jd.split())
        mode_m = re.search(r"\b(Remote|Hybrid|On-site)\b", text, re.I)
        mode = mode_m.group(1) if mode_m else ""
        caption = re.search(
            r"num-applicants__caption[^>]*>(.*?)</span>", body, re.DOTALL)
        applicants = (" ".join(_strip_tags(caption.group(1)).split())
                      if caption else "")[:80]
        closed = "no longer accepting applications" in text.lower()
        title = (j or {}).get("title", "")
        iso = (j or {}).get("iso", "")
        label, iso_n = _posted_label(iso or None)
        return {
            "jobPostingInfo": {
                "title": title,
                "location": ((j or {}).get("loc") or "See posting"),
                "additionalLocations": [],
                "jobDescription": jd[:12000],
                "timeType": "",
                "startDate": "",
                "externalUrl": f"https://www.linkedin.com/jobs/view/{rid}",
                "jobReqId": rid,
                "postedOn": label,
                "country": None,
            },
            "hiringOrganization": {"name": self.company},
            "similarJobs": [],
            "firstPublishedIso": iso_n,
            "workMode": mode,
            "numApplicants": applicants,
            "closed": closed,
        }


LICOMPANY_CONTRACTS: dict[str, dict] = {
    # ── daily lane (live US postings measured 2026-10-12, probe9) ──────
    "vesync": {"company": "VeSync", "urn": "3374179",
               "li_variants": ["vesync"]},
    "temu": {"company": "Temu", "urn": "90534028",
             "li_variants": ["temu"]},
    "otterai": {"company": "Otter.ai", "urn": "35593855",
                "li_variants": ["otter.ai"]},
    "heygen": {"company": "HeyGen", "urn": "82350899",
               "li_variants": ["heygen"]},
    "heytea": {"company": "HeyTea", "urn": "29502606",
               "li_variants": ["heytea"]},
    "uniuni": {"company": "UniUni", "urn": "19172866",
               "li_variants": ["uniuni"]},
    "opusclip": {"company": "OpusClip", "urn": "80267401",
                 "li_variants": ["opusclip"]},
    "wyze": {"company": "Wyze", "urn": "11286858",
             "li_variants": ["wyze"]},
    "renpho": {"company": "Renpho", "urn": "19105082",
               "li_variants": ["renpho"]},
    "shokz": {"company": "Shokz", "urn": "3038016",
              "li_variants": ["shokz"]},
    "zepp": {"company": "Zepp Health", "urn": "71672713",
             "li_variants": ["zepp health"]},
    "firework": {"company": "Firework", "urn": "18700473",
                 "li_variants": ["firework"]},
    "grubmarket": {"company": "GrubMarket", "urn": "4824711",
                   "li_variants": ["grubmarket inc.", "grubmarket"]},
    "olight": {"company": "Olight", "urn": "89798652",
               "li_variants": ["olight world", "olight"]},
    "aputure": {"company": "Aputure", "urn": "1215351",
                "li_variants": ["aputure"]},
    "creality": {"company": "Creality", "urn": "13719766",
                 "li_variants": ["creality"]},
    "mixue": {"company": "Mixue Group", "urn": "71363620",
              "li_variants": ["mixue group", "mixue"]},
    "gptzero": {"company": "GPTZero", "urn": "92972565",
                "li_variants": ["gptzero"]},
    # ── dormant lane (exact-name entities, 0 rows measured — the
    # weekly re-probe flips these to live the day they start posting) ──
    "govee": {"company": "Govee", "urn": "82532514",
              "li_variants": ["govee"]},
    "vava": {"company": "VAVA (Sunvalley Group)", "urn": "89680414",
             "li_variants": ["vava"]},
    "eveenergy": {"company": "EVE Energy", "urn": "3994381",
                  # [S54-A] LinkedIn serves the punctuated entity name
                  # ("EVE Energy Co.,Ltd." — the gj lane's g_variants
                  # already learned this form); the unpunctuated pin
                  # failed exact-match for 2 dormant runs (Dec-7 red).
                  "li_variants": ["eve energy co.,ltd.",
                                  "eve energy co,ltd", "eve energy"]},
    "jinkosolar": {"company": "JinkoSolar", "urn": "81503115",
                   "li_variants": ["jinkosolar co.", "jinkosolar"]},
    "renogy": {"company": "Renogy", "urn": "2039334",
               "li_variants": ["renogy"]},
    "jackery": {"company": "Jackery", "urn": "3586843",
                "li_variants": ["jackery"]},
    "tigergraph": {"company": "TigerGraph", "urn": "3693966",
                   "li_variants": ["tigergraph"]},
    "tdengine": {"company": "TDengine", "urn": "74276373",
                 "li_variants": ["tdengine"]},
    "centurygames": {"company": "Century Games", "urn": "14523383",
                     "li_variants": ["century games"]},
    "dreo": {"company": "Dreo", "urn": "96943605",
             "li_variants": ["dreo"]},
    "bluetti": {"company": "Bluetti", "urn": "74359099",
                "li_variants": ["bluetti"]},
    "zendure": {"company": "Zendure", "urn": "3280993",
                "li_variants": ["zendure"]},
    "hollyland": {"company": "Hollyland", "urn": "3652142",
                  "li_variants": ["hollyland technology", "hollyland"]},
    "xreal": {"company": "XREAL", "urn": "13368668",
              "li_variants": ["xreal"]},
    "anycubic": {"company": "Anycubic", "urn": "73793049",
                 "li_variants": ["anycubic"]},
    "elegoo": {"company": "Elegoo", "urn": "13756996",
               "li_variants": ["elegoo"]},
    "baseus": {"company": "Baseus", "urn": "7796164",
               "li_variants": ["baseus"]},
    "xtransfer": {"company": "XTransfer", "urn": "18215108",
                  "li_variants": ["xtransfer"]},
    "lianlian": {"company": "LianLian Global", "urn": "8448273",
                 "li_variants": ["lianlian"]},
    "skyworth": {"company": "Skyworth", "urn": "14573471",
                 "li_variants": ["skyworth"]},
    "bentoml": {"company": "BentoML", "urn": "18263037",
                "li_variants": ["bentoml (acquired by modular)",
                                "bentoml"]},
    "affine": {"company": "AFFiNE", "urn": "1827639",
               "li_variants": ["affine"]},
    "llamaindex": {"company": "LlamaIndex", "urn": "1500334",
                   "li_variants": ["llamaindex"]},
    "pixverse": {"company": "PixVerse", "urn": "99075429",
                 "li_variants": ["pixverse"]},
    "databend": {"company": "Databend", "urn": "79502817",
                 "li_variants": ["databend"]},
    "notta": {"company": "Notta", "urn": "96075985",
              "li_variants": ["notta"]},
    "polloai": {"company": "Pollo AI", "urn": "109632440",
                "li_variants": ["pollo ai"]},
    "vidnoz": {"company": "Vidnoz", "urn": "91115441",
               "li_variants": ["vidnoz"]},
    "fotor": {"company": "Fotor", "urn": "18128937",
              "li_variants": ["fotor"]},
    "bougerv": {"company": "BougeRV", "urn": "143534950",
                "li_variants": ["bougerv"]},
    "sengled": {"company": "Sengled", "urn": "2682145",
                "li_variants": ["sengled"]},
    "moondrop": {"company": "Moondrop", "urn": "105178785",
                 "li_variants": ["moondrop"]},
    "sharge": {"company": "Sharge", "urn": "10949919",
               "li_variants": ["sharge"]},
    "xgimi": {"company": "XGIMI", "urn": "31955044",
              "li_variants": ["xgimi technology", "xgimi"]},
    "torras": {"company": "Torras", "urn": "43183657",
               "li_variants": ["torras"]},
    "timekettle": {"company": "Timekettle", "urn": "13345480",
                   "li_variants": ["timekettle"]},
    "zhiyun": {"company": "Zhiyun", "urn": "10369569",
               "li_variants": ["zhiyun-tech", "zhiyun"]},
    "aqara": {"company": "Aqara", "urn": "13635222",
              "li_variants": ["aqara"]},
    "switchbot": {"company": "SwitchBot", "urn": "53500716",
                  "li_variants": ["switchbot"]},
    "petlibro": {"company": "Petlibro", "urn": "54363614",
                 "li_variants": ["petlibro"]},
    "merach": {"company": "Merach", "urn": "35947146",
               "li_variants": ["merach"]},
    # excluded with evidence (audit/s32_li/dormant_resolution.json):
    # onyx (entity 11120 is NOT Danswer), sider (SIDER = steel co),
    # miniso group / tims china / retell ai / finalround ai (no
    # typeahead entity at all — honest park, re-check quarterly).
}


# ── S33: Google Jobs gap-filler boards (custom:gjobs:{key}) ────────────
# D-S32-1 layer 2, productized per the S33 directive: not "one Renogy"
# but a REUSABLE lane for ANY company whose postings live only on niche
# aggregators (zero LinkedIn-guest cards + no own board — the S32 RCA).

_GJ_SEARCH_URL = ("https://www.google.com/search?q={query}"
                  "&ibp=htl;jobs&hl=en&gl=us")
_GJ_STUB_MAX_B = 3000    # cardless consent/shell pages (measured 908B)
_GJ_WINDOW_MAX_B = 30000
_GJ_JD_MAX = 12000
_GJ_TTL = 21600.0        # scrape cache: 1 firecrawl credit per RUN
_GJ_SCRAPE_CACHE: dict[str, tuple[float, str]] = {}

# locale-independent card anchors — TWO shapes, both live-measured
# (2026-10-13, audit/s33_gj/):
#   expanded:  title / company / "loc • via X" / share-junk / age / tt
#   compact:   title / "company · loc · via X" (\xa0-tolerant)
_GJ_ANCHOR_RE = re.compile(
    r"^(?P<title>[^\n•·]{3,140})\n+"
    r"(?P<company>[^\n•·]{2,80})\n+"
    r"(?P<loc>[^\n•]{2,80}) • via (?P<via>[^\n]{2,60})\n",
    re.MULTILINE)
_GJ_ANCHOR_COMPACT_RE = re.compile(
    r"^(?P<title>[^\n•·]{3,140})\n+"
    r"(?P<company>[^\n•·]{2,80})[ \xa0]*·[ \xa0]*"
    r"(?P<loc>[^\n•·]{2,80})[ \xa0]*·[ \xa0]*via (?P<via>[^\n]{2,60})\n",
    re.MULTILINE)
_GJ_AGE_RE = re.compile(
    r"^\s*(?P<age>\d+\+? (?:hour|day|week|month)s? ago|"
    r"\d+ minutes? ago|hours? ago|just now)\s*$", re.MULTILINE)
_GJ_TT_RE = re.compile(
    r"^\s*(?P<tt>Full[- ]time|Part[- ]time|Contract|Temporary|"
    r"Internship|Apprenticeship)\s*$", re.MULTILINE)
_GJ_TT_CANON = {
    "full-time": "Full time", "full time": "Full time",
    "part-time": "Part time", "part time": "Part time",
    "contract": "Contract", "temporary": "Temporary",
    "internship": "Internship", "apprenticeship": "Apprenticeship"}


def _gj_age_iso(age: str) -> str:
    """Relative card age → ISO date (the standard label machinery
    consumes ISO; 'just now'/'hours ago' → today). Unparseable → ''."""
    a = (age or "").strip().lower()
    if not a:
        return ""
    if "minute" in a or "hour" in a or a == "just now":
        return date.today().isoformat()
    m = re.match(r"(\d+)\+? (day|week|month)s? ago", a)
    if not m:
        return ""
    n = int(m.group(1))
    days = n * {"day": 1, "week": 7, "month": 30}[m.group(2)]
    return (date.today() - timedelta(days=days)).isoformat()


class GoogleJobsAdapter:
    """custom:gjobs:{key} — a Google-Jobs vertical scrape as a board.

    S33 (D-S33-1): the aggregator-of-aggregators as the LAST-MILE
    source for companies whose postings live ONLY on niche aggregators
    (Trabajo.org / Terra.do / BeBee / Talents By Vaia class) — zero
    LinkedIn-guest cards + no own board (the S32 RCA verdict). ONE
    firecrawl credit per company-run buys the WHOLE board: the jobs
    vertical markdown carries cards + full JD inline (detail enrichment
    is a cache hit — zero extra credits; _GJ_TTL outlives the run).

    Transport (measured 2026-10-13, audit/s33_gj/): direct
    requests/curl_cffi serve a cardless JS shell — firecrawl v2
    markdown (waitFor 4s) is the ONLY tier that renders the widget.
    hl=en&gl=us pins the locale: firecrawl egress locale varies PER
    REQUEST (one run served Govee EN and Renogy FR — "À plein temps",
    "États-Unis"; the S33 probe evidence). The parser is ALSO
    locale-tolerant (anchors carry no localizable strings; age/tt are
    best-effort scans, never structural).

    Honesty doctrine (the licompany grammar, ONE asymmetry):
      - firecrawl API/scrape failure raises (state untouched,
        fail-loudly; the driver's S33 deferred-retry pass covers
        transient 500s);
      - cardless body < _GJ_STUB_MAX_B = consent/shell → complete=False
        (retryable, never terminal — S9/A8);
      - anchors present + ZERO g_variant matches = a COMPLETE 0-row
        board: Google ALWAYS serves noise cards for thin companies
        (86 virtual-assistant homonyms for VAVA, 23 US-Government for
        Govee — measured) and the guard drops them all = the honest
        dormant verdict. (licompany RAISES in the equivalent case
        because a scoped LinkedIn feed has no noise class.);
      - variant match is EXACT lowercase equality, never substring
        ("US Government Jobs" must not match "govee");
      - postedOn from the card's relative age → ISO → standard label;
        missing age ships '' (the honest-blank class).
    """

    KIND = "gjobs"

    def __init__(self, org: str, cfg: Config):
        if org not in GJOBS_CONTRACTS:
            raise ValueError(
                f"gjobs: unknown contract {org!r} (known: "
                f"{sorted(GJOBS_CONTRACTS)})")
        self.key = org
        self.c = GJOBS_CONTRACTS[org]
        self.company = self.c["company"]
        self.ats = "gjobs"
        self.cfg = cfg

    def _scrape(self) -> str:
        # [S54-A] the FLEET rotates: a 402/401/429/transport class on
        # one key falls through to the next (the dead-first-key incident:
        # gj-board-watch + gj-dormant-watch ran RED for 4 weeks while
        # the first key sat at 0 credits and a live key (599 left) sat
        # at fleet index 6 — the old single-key seam never saw it).
        # Content verdicts (success=false / EMPTY markdown) stay loud on
        # the FIRST key that answers — a scrape-level answer is not a
        # key-health signal (no credit is burned rotating past a 402:
        # the payment check precedes the scrape).
        keys = _firecrawl_keys()
        if not keys:
            raise RuntimeError(
                f"gjobs:{self.key}: FIRECRAWL_API_KEY missing — this "
                f"tier is firecrawl-only (direct fetches serve a "
                f"cardless JS shell, measured S33)")
        url = _GJ_SEARCH_URL.format(
            query=urllib.parse.quote_plus(self.c["query"]))
        # [S51] vendor traffic rides the RELAY when configured (the
        # pooled accounts must never share one direct IP)
        from jobsearch.vendor_relay import fc_api  # noqa: PLC0415

        def _fc(key: str, only_main: bool) -> tuple[dict | None, str]:
            return fc_api("/v2/scrape", {
                "url": url, "formats": ["markdown"],
                "onlyMainContent": only_main,
                "waitFor": int(self.c.get("wait_ms", 4000))}, key,
                timeout=120)

        # [S54-A] the truncated-body shrink ladder: the relay's inline
        # cap (32KB) cut the full-page google-jobs markdown (43KB live)
        # and the blob retrieval is account-blocked (401 — the kit
        # redesign item). onlyMainContent=True keeps the job cards
        # (10.6KB live-verified: 8 anchors parse) — the pinned False
        # shape stays primary; the shrink retry fires ONLY on the
        # truncation verdict.
        last = ""
        verdicts: list[str] = []       # [S54-A] per-key triage log
        for key in keys:
            d, st = _fc(key, False)
            if d is None and st == "relay:truncated-body":
                d, st = _fc(key, True)
                if d is None:
                    st = f"{st}+shrunk"
            if d is None:               # key-health class — rotate
                last = st
                verdicts.append(f"{key[:5]}:{st}")
                continue
            if not d.get("success"):
                raise RuntimeError(
                    f"gjobs:{self.key}: firecrawl success=false "
                    f"({json.dumps(d)[:160]})")
            md = str((d.get("data") or {}).get("markdown") or "")
            if not md:
                raise RuntimeError(
                    f"gjobs:{self.key}: firecrawl returned EMPTY markdown")
            return md
        raise RuntimeError(
            f"gjobs:{self.key}: firecrawl scrape failed on all "
            f"{len(keys)} fleet keys (last: {last}) "
            f"[per-key: {', '.join(verdicts)}] — failing loudly, "
            f"state untouched")

    def _md(self) -> str:
        ck = f"gjobs:{self.key}"
        hit = _GJ_SCRAPE_CACHE.get(ck)
        if hit and time.monotonic() - hit[0] < _GJ_TTL:
            return hit[1]
        md = self._scrape()               # exactly ONE credit per run
        _GJ_SCRAPE_CACHE[ck] = (time.monotonic(), md)
        return md

    def _walk(self) -> tuple[list[dict], bool, int]:
        """(variant-matched cards, complete, noise_card_count)."""
        md = self._md()
        anchors = sorted(
            [(m.start(), m.end(), m.groupdict())
             for rx in (_GJ_ANCHOR_RE, _GJ_ANCHOR_COMPACT_RE)
             for m in rx.finditer(md)],
            key=lambda t: t[0])
        if not anchors:
            # cardless: consent/shell (small) or render failure —
            # retryable, NEVER terminal (the S9/A8 blocked doctrine)
            return [], False, 0

        def _k(g: dict) -> tuple:
            return (g["title"].strip(), g["loc"].strip(),
                    g["via"].strip())

        variants = {v.lower() for v in self.c["g_variants"]}
        cards: list[dict] = []
        seen_keys: set = set()
        seen_posting: set = set()   # (title, company, via) — S35: the
                                    # mirror-dupe collapse (one posting
                                    # served at 2 loc variants)
        n = len(anchors)
        noise = 0
        for i, (s, e, g) in enumerate(anchors):
            k = _k(g)
            if k in seen_keys:
                continue                    # same-card double print
            seen_keys.add(k)
            pk = (g["title"].strip().lower(),
                  g["company"].strip().lower(), g["via"].strip().lower())
            if pk in seen_posting:
                continue                    # mirrored posting (S35)
            seen_posting.add(pk)
            # window: this anchor → the NEXT DIFFERENT-card anchor
            # (skips the same card's compact double print; the JD
            # section sits AFTER it — S33 probe-position evidence)
            j = i + 1
            while j < n and _k(anchors[j][2]) == k:
                j += 1
            w_end = (anchors[j][0] if j < n
                     else min(e + _GJ_WINDOW_MAX_B, len(md)))
            window = md[e:min(w_end, e + _GJ_WINDOW_MAX_B)]
            comp = g["company"].strip().lower()
            if comp not in variants:
                noise += 1
                continue
            age_m = _GJ_AGE_RE.search(window)
            tt_m = _GJ_TT_RE.search(window)
            age = age_m.group("age") if age_m else ""
            iso = _gj_age_iso(age)
            label, iso_n = _posted_label(iso or None)
            tt = tt_m.group("tt") if tt_m else ""
            title = g["title"].strip()
            cards.append({
                "rid": hashlib.sha1(
                    f"{title}|{g['company'].strip()}|{g['loc'].strip()}"
                    f"|{g['via'].strip()}".encode(
                        "utf-8")).hexdigest()[:16],
                "title": title,
                "company": g["company"].strip(),
                "loc": g["loc"].strip(),
                "via": g["via"].strip(),
                "posted_label": label,
                "iso": iso_n,
                "tt_canon": _GJ_TT_CANON.get(
                    tt.strip().lower(), ""),
                "url": _GJ_SEARCH_URL.format(query=urllib.parse.quote_plus(
                    f"{title} {self.company}")),
                "_window": window,
            })
        return cards, True, noise

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        cards, complete, noise = self._walk()
        rows: dict[str, dict] = {}
        for c in cards:
            rows[c["rid"]] = {
                "reqId": c["rid"],
                "title": c["title"],
                "company": self.company,
                "url": c["url"],
                "externalPath": f"/{c['rid']}",
                "locationsText": c["loc"],
                "postedOn": c["posted_label"],
                "timeType": c["tt_canon"],
                "bulletFields": [c["rid"]],
                "ats": self.ats,
                "departments": [],
                "countries": [],
                "remoteType": "",
            }
        meta = {
            "complete": complete, "total": len(cards), "pages": 1,
            "country_client": False,   # query-scoped ("X jobs USA" + gl=us)
            "client_filtered": 0, "kept_remote": 0,
            "geo_scope": "", "ats": self.ats,
        }
        if not complete:
            print(f"[{progress_label}] gjobs:{self.key}: BLOCKED "
                  f"(cardless page; prior rows retained)",
                  file=sys.stderr, flush=True)
        print(f"[{progress_label}] gjobs:{self.key}: {len(rows)} rows "
              f"(variant-matched; {noise} noise cards dropped)",
              file=sys.stderr, flush=True)
        return rows, meta

    @staticmethod
    def _jd_text(card: dict) -> str:
        """The card window's JD body (heading line dropped, links
        flattened, markdown escapes cleaned, capped). Highlights-only
        cards fall back to the highlights section (still the posting's
        own text)."""
        w = card.get("_window", "")
        i = w.find("## Job description")
        if i < 0:
            i = w.find("### Job highlights")
        if i < 0:
            return ""
        seg = w[i:]
        m = re.search(r"\n## ", seg[1:])       # next h2 section
        if m:
            seg = seg[:m.start() + 1]
        lines = [re.sub(r"^#{1,6}\s*", "", ln).strip()
                 for ln in seg.split("\n")]
        lines = lines[1:] if lines and lines[0].lower() in (
            "job description", "job highlights") else lines
        txt = "\n".join(ln for ln in lines if ln)
        txt = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", txt)
        txt = re.sub(r"\\([.\-+_!()])", r"\1", txt)   # md escapes
        txt = re.sub(r"\n{2,}", "\n", txt).strip()
        return txt[:_GJ_JD_MAX]

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("?")[0]
        cards, _, _ = self._walk()            # cache hit — no credit
        j = next((x for x in cards if x["rid"] == rid), None)
        if j is None:
            return None
        jd = self._jd_text(j)
        text = " ".join(jd.split())
        mode_m = re.search(r"\b(Remote|Hybrid|On-site)\b", text, re.I)
        return {
            "jobPostingInfo": {
                "title": j["title"],
                "location": j["loc"] or "See posting",
                "additionalLocations": [],
                "jobDescription": jd[:12000],
                "timeType": j["tt_canon"],
                "startDate": "",
                "externalUrl": j["url"],
                "jobReqId": rid,
                "postedOn": j["posted_label"],
                "country": None,
            },
            "hiringOrganization": {"name": self.company},
            "similarJobs": [],
            "firstPublishedIso": j["iso"],
            "workMode": mode_m.group(1) if mode_m else "",
            "numApplicants": "",
            "closed": False,
        }


GJOBS_CONTRACTS: dict[str, dict] = {
    # ── weekly lane (live aggregator-only postings measured
    #    2026-10-13, audit/s32_li/probe2_*.md) ─────────────────────────
    "renogy": {
        "company": "Renogy",
        "query": "Renogy jobs USA",
        # observed card strings: "Renogy", "RENOGY"
        "g_variants": ["renogy"]},
    "jinkosolar": {
        "company": "JinkoSolar",
        "query": "JinkoSolar jobs USA",
        # observed: "JinkoSolar", "JINKO SOLAR U.S. INDUSTRIES, Inc.",
        # "JINKO SOLAR U.S. INDUSTRIES", "Jinko Solar Co." (multiple US
        # entities — ALL are Jinko; pinned exactly)
        "g_variants": ["jinkosolar", "jinko solar u.s. industries, inc.",
                       "jinko solar u.s. industries", "jinko solar co."]},
    "eveenergy": {
        "company": "EVE Energy",
        "query": "EVE Energy jobs USA",
        # observed: "EVE Energy Co.,Ltd." (Lake Forest / Orange CA)
        "g_variants": ["eve energy co.,ltd."]},
    "jackery": {
        "company": "Jackery",
        "query": "Jackery jobs USA",
        "g_variants": ["jackery"]},
    # ── monthly dormant probes (zero aggregator postings measured
    #    2026-10-13; 23/86 homonym noise cards = the honest-zero
    #    evidence — 0->k flip detection at 1 credit/month) ────────────
    "govee": {
        "company": "Govee",
        "query": "Govee jobs USA",
        "g_variants": ["govee"]},
    "vava": {
        "company": "VAVA",
        "query": "VAVA jobs USA",
        "g_variants": ["vava"]},
    # ── S35 expansion (2026-10-14 gap probe, 33 li-dormant companies,
    #    audit/s35_aggregator/gj_gap_probe.md) ──────────────────────────
    # monthly REAL tier (variant-matched cards live-probed; entities
    # verified — torras EXCLUDED: "Oliva Torras USA" is a different
    # entity, the railway-components firm, not the TORRAS brand):
    "centurygames": {
        "company": "Century Games",
        "query": "Century Games jobs USA",
        # probe: "Century Games" x2 (one posting mirrored Anywhere +
        # Remote,OR — the (title,company,via) collapse dedups it);
        # "Century Gaming"/"Century Gaming, Inc." = DIFFERENT company
        "g_variants": ["century games"]},
    "skyworth": {
        "company": "Skyworth",
        "query": "Skyworth jobs USA",
        # probe: 5 cards, Skyworth USA (Cypress CA = US HQ)
        "g_variants": ["skyworth", "skyworth usa",
                       "skyworth usa corporation"]},
    # quarterly NOISE-WALL tier (cards exist, none match — the honest
    # 0->k flip re-probe class, 1 credit/company/quarter):
    "baseus": {
        "company": "Baseus",
        "query": "Baseus jobs USA",
        "g_variants": ["baseus"]},
    "lianlian": {
        "company": "LianLian Global",
        "query": "LianLian Global jobs USA",
        "g_variants": ["lianlian global", "lianlian"]},
    "notta": {
        "company": "Notta",
        "query": "Notta jobs USA",
        "g_variants": ["notta"]},
    "timekettle": {
        "company": "Timekettle",
        "query": "Timekettle jobs USA",
        "g_variants": ["timekettle"]},
    "xgimi": {
        "company": "XGIMI",
        "query": "XGIMI jobs USA",
        "g_variants": ["xgimi"]},
}


# ── S35: remote-API aggregator sweep (custom:rasweep:{key}) ───────────
# D-S35-3 layer L2 (the sibling's remote-aggregator strategy applied):
# remoteok / jobicy / remotive / arbeitnow — free public APIs, ZERO
# firecrawl credits, remote-focused (the mission's own class). 4 HTTP
# requests TOTAL per run (the shared _RA_CACHE — every company filters
# the SAME fetches; the _GJ_SCRAPE_CACHE pattern). Measured yield
# 2026-10-14 (audit/s35_aggregator/probe_results.json, exact-variant
# matcher): ZERO US-geo rows for roster companies — the layer is free
# CLOSURE coverage + future-posting catch (the honest-zero doctrine,
# re-probed weekly for 4 requests). Contracts DERIVED from
# LICOMPANY_CONTRACTS (same keys = the same-entity owner rule; the
# li_variants ARE the company's aggregator name-strings).

_RA_SOURCES = {
    "remoteok": "https://remoteok.com/api",
    "jobicy": "https://jobicy.com/api/v2/remote-jobs?count=200",
    "remotive": "https://remotive.com/api/remote-jobs?limit=1000",
    "arbeitnow": "https://www.arbeitnow.com/api/job-board-api",
}
_RA_TTL = 21600.0                  # shared-run cache (like _GJ_TTL)
_RA_CACHE: dict[str, tuple[float, list[dict]]] = {}
_RA_DESC_MAX = 12000


def _ra_norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _ra_us_remote(loc: str) -> bool:
    """The mission filter: US-geo or remote. Non-US-geo rows are noise
    for the US-remote view (the A-prime rule at ingest time)."""
    l = (loc or "").lower()
    if not l.strip():
        return True                 # no signal — keep (honest)
    if "remote" in l:
        return True
    toks = set(re.split(r"[^a-z.]+", l))
    if {"us", "usa", "u.s.", "united", "states", "america"} & toks:
        return True
    from .workday import _US_STATE_TOKENS
    for t in re.split(r"[^A-Za-z]+", l):
        if (len(t) == 2 and t.upper() != t and t in _US_STATE_TOKENS) \
                or (len(t) == 2 and t.isupper()
                    and t.lower() in _US_STATE_TOKENS) \
                or t.lower() in _US_STATE_TOKENS:
            return True
    return False


class RemoteAggSweepAdapter:
    """custom:rasweep:{key} — the free remote-API aggregator sweep.

    Honesty doctrine: per-SOURCE fail-soft (the sibling's F-contract:
    rows are NEVER discarded on partial failure — a dead API is
    skipped, reported; ALL sources dead raises fail-loudly, state
    untouched). Matching is EXACT normalized equality (the gjobs
    doctrine — "Engine" must never match "TDengine", the round-1
    review's P0-5). US/remote rows only (client-side country filter);
    rid = sha1(title|company|loc|source).
    """

    KIND = "rasweep"

    def __init__(self, org: str, cfg: Config):
        base = LICOMPANY_CONTRACTS.get(org)
        if base is None:
            raise ValueError(
                f"rasweep: unknown contract {org!r} (derived from "
                f"LICOMPANY_CONTRACTS; known: "
                f"{sorted(LICOMPANY_CONTRACTS)})")
        self.key = org
        self.company = base["company"]
        self.variants = {v.lower() for v in
                         [base["company"], *base.get("li_variants", [])]}
        self.ats = "rasweep"
        self.cfg = cfg

    def _fetch_all(self) -> list[dict]:
        ck = "rasweep:sources"
        hit = _RA_CACHE.get(ck)
        if hit and time.monotonic() - hit[0] < _RA_TTL:
            return hit[1]
        rows: list[dict] = []
        dead: list[str] = []
        for name, url in _RA_SOURCES.items():
            try:
                req = urllib.request.Request(url, headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "application/json"})
                with urllib.request.urlopen(
                        req, timeout=45) as r:
                    d = json.loads(r.read().decode("utf-8", "replace"))
            except Exception as exc:
                print(f"[rasweep] source {name} FAILED "
                      f"({type(exc).__name__}: {exc}) — skipped",
                      file=sys.stderr, flush=True)
                dead.append(name)
                continue
            if name == "remoteok":
                src = [x for x in (d if isinstance(d, list) else [])
                       if isinstance(x, dict) and x.get("company")]
                for x in src:
                    rows.append({"source": name,
                                 "company": str(x.get("company") or ""),
                                 "title": str(x.get("position") or ""),
                                 "loc": str(x.get("location") or ""),
                                 "url": str(x.get("url") or ""),
                                 "type": str(x.get("job_type") or ""),
                                 "posted": str(x.get("date") or "")[:10],
                                 "desc": str(x.get("description") or "")})
            elif name == "jobicy":
                if not isinstance(d, dict):
                    continue
                for x in (d.get("jobs") or []):
                    rows.append({"source": name,
                                 "company": str(x.get("companyName") or ""),
                                 "title": str(x.get("jobTitle") or ""),
                                 "loc": str(x.get("jobGeo") or ""),
                                 "url": str(x.get("url") or ""),
                                 "type": str(x.get("jobType") or ""),
                                 "posted": str(x.get("pubDate") or "")[:10],
                                 "desc": str(x.get("jobDescription") or "")})
            elif name == "remotive":
                if not isinstance(d, dict):
                    continue
                for x in (d.get("jobs") or []):
                    rows.append({"source": name,
                                 "company": str(x.get("company") or ""),
                                 "title": str(x.get("title") or ""),
                                 "loc": str(
                                     x.get("candidate_required_location")
                                     or ""),
                                 "url": str(x.get("url") or ""),
                                 "type": str(x.get("job_type") or ""),
                                 "posted": str(
                                     x.get("publication_date") or "")[:10],
                                 "desc": str(x.get("description") or "")})
            elif name == "arbeitnow":
                if not isinstance(d, dict):
                    continue
                for x in (d.get("data") or []):
                    rows.append({"source": name,
                                 "company": str(x.get("company") or ""),
                                 "title": str(x.get("title") or ""),
                                 "loc": str(x.get("location") or ""),
                                 "url": str(x.get("url") or ""),
                                 "type": str(x.get("job_type") or ""),
                                 "posted": str(
                                     x.get("created_at") or "")[:10],
                                 "desc": str(x.get("description") or "")})
        if dead and not rows:
            raise RuntimeError(
                f"rasweep:{self.key}: ALL aggregator sources dead "
                f"({dead}) — failing loudly, state untouched")
        _RA_CACHE[ck] = (time.monotonic(), rows)
        return rows

    def list_board(self, *, country: Optional[str] = None,
                   time_type: Optional[str] = None,
                   progress_label: str = "list",
                   include_remote: bool = False,
                   geo_scope: Optional[str] = None,
                   ) -> tuple[dict[str, dict], dict]:
        all_rows = self._fetch_all()
        rows: dict[str, dict] = {}
        noise = 0
        for x in all_rows:
            if _ra_norm(x["company"]) not in \
                    {_ra_norm(v) for v in self.variants}:
                continue
            if not _ra_us_remote(x["loc"]):
                noise += 1
                continue
            rid = hashlib.sha1(
                f"{x['title']}|{x['company']}|{x['loc']}|"
                f"{x['source']}".encode("utf-8")).hexdigest()[:16]
            label, iso = _posted_label(x["posted"] or None)
            rows[rid] = {
                "reqId": rid,
                "title": x["title"],
                "company": self.company,
                "url": x["url"],
                "externalPath": f"/{rid}",
                "locationsText": x["loc"],
                "postedOn": label,
                "timeType": "Full time" if "full" in x["type"].lower()
                else (x["type"] or ""),
                "bulletFields": [rid],
                "ats": self.ats,
                "departments": [],
                "countries": [],
                "remoteType": "remote" if "remote" in x["loc"].lower()
                else "",
                "_ra_row": x,
            }
        print(f"[{progress_label}] rasweep:{self.key}: {len(rows)} rows "
              f"(exact-variant; {noise} non-US-geo dropped; sources "
              f"{len(_RA_SOURCES)})", file=sys.stderr, flush=True)
        meta = {
            "complete": True, "total": len(rows), "pages": 1,
            "country_client": True,     # US/remote filter applied here
            "client_filtered": noise, "kept_remote": 0,
            "geo_scope": "", "ats": self.ats,
        }
        return rows, meta

    def detail_payload(self, external_path: str,
                       country: Optional[str] = None,
                       time_type: Optional[str] = None
                       ) -> Optional[dict]:
        rid = str(external_path or "").strip("/").split("?")[0]
        rows, _ = self.list_board()
        j = next((r for k, r in rows.items() if k == rid), None)
        if j is None:
            return None
        x = j.get("_ra_row") or {}
        desc = re.sub(r"<[^>]+>", " ", x.get("desc") or "")
        desc = re.sub(r"\s+", " ", desc).strip()
        return {
            "jobPostingInfo": {
                "title": j["title"],
                "location": j["locationsText"] or "See posting",
                "additionalLocations": [],
                "jobDescription": desc[:_RA_DESC_MAX],
                "timeType": j["timeType"],
                "startDate": "",
                "externalUrl": j["url"],
                "jobReqId": rid,
                "postedOn": j["postedOn"],
                "country": None,
            },
            "hiringOrganization": {"name": self.company},
            "similarJobs": [],
            "firstPublishedIso": x.get("posted") or "",
            "workMode": "Remote" if "remote" in (
                x.get("loc") or "").lower() else "",
            "numApplicants": "",
            "closed": False,
        }


_ADAPTERS = {"greenhouse": GreenhouseAdapter, "ashby": AshbyAdapter,
             "lever": LeverAdapter, "workable": WorkableAdapter,
             "feishuhire": FeishuHireAdapter,
             "bytedance": ByteDanceAdapter, "alibaba": AlibabaAdapter,
             "tripcom": TripComAdapter, "xiaohongshu": XiaohongshuAdapter,
             "paylocity": PaylocityAdapter, "adp": ADPWorkforceNowAdapter,
             "jazzhr": JazzHRAdapter, "teamtailor": TeamtailorAdapter,
             "radancy": RadancyAdapter, "rippling": RipplingAdapter,
             # S22 wave-3 (13 new classes; contracts in
             # ingest/data/ats_seed/s22_wave3/re_*.md)
             "breezy": BreezyAdapter, "jobvite": JobviteAdapter,
             "oraclehcm": OracleHCMAdapter, "bamboohr": BambooHRAdapter,
             "j2w": J2WAdapter, "ultipro": UltiProAdapter,
             "talentadore": TalentAdoreAdapter,
             "workstream": WorkstreamAdapter,
             "ttiproxy": TTIDrupalAdapter, "sanity": SanityAdapter,
             "wpjobboard": WPJobBoardAdapter, "wuxibio": WuXiBioAdapter,
             "antintl": AntIntlAdapter,
             # S23 parked-wire customs (contracts in
             # ingest/data/ats_seed/s22_wave3/re_D.md)
             "greenland": GreenlandAdapter, "jereh": JerehAdapter,
             "autelenergy": AutelEnergyAdapter, "aden": AdenAdapter,
             "mandarinoriental": MandarinOrientalAdapter,
             "wuxiapptec": WuXiAppTecAdapter,
             # S23 AI-census customs (contracts in
             # ingest/data/ats_seed/s23_ai_census/re_E.md)
             "blacksesame": BlackSesameAdapter,
             "ecovacsus": EcovacsUSAdapter, "accutar": AccutarAdapter,
             "hitgen": HitGenAdapter, "insilico": InsilicoAdapter,
             "orbbec": OrbbecAdapter, "visionnav": VisionNavAdapter,
             "verisilicon": VeriSiliconAdapter, "uniview": UniviewAdapter,
             # S24 origin-policy wire (China-ops test passed; contract =
             # the join.dify.ai supabase public-jobs API)
             "dify": DifyAdapter,
             # S30 RE wave (contracts in audit/s30_fetchkit_probes.md)
             "smartrecruiters": SmartRecruitersAdapter,
             "trakstar": TrakstarAdapter,
             "icims": ICIMSAdapter,
             "paycom": PaycomAdapter,
             "a123": A123Adapter,
             # S31 wave (contracts in ingest/data/ats_seed/s31_wave/re_*.md)
             "ssrpage": SSRPageAdapter, "trinethire": TrinethireAdapter,
             "mokahr": MokaHRAdapter, "personio": PersonioAdapter,
             "longi": LongiAdapter, "sfus": SFUSAdapter,
             "infold": InfoldAdapter, "isolved": IsolvedAdapter,
             "tribepad": TribepadAdapter, "cwsjobs": CWSJobsAdapter,
             "licompany": LinkedInCompanyAdapter,
             # S33 wave (contracts + probe evidence: audit/s33_gj/)
             "gjobs": GoogleJobsAdapter,
             "rasweep": RemoteAggSweepAdapter}
