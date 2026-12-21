#!/usr/bin/env python3
"""s57_new_probes.py — the probe contracts for the platforms S56 could not
verify (the RA16 law: a pool seeds only when a PROBE exists).

The S56 review dropped ~4,000 discovered slugs (bamboohr/icims/workday/
ultipro/personio/workable-sub) because no probe contract existed — those
rows would have dead-classified evidence-free on the first drain leg. This
instrument closes that gap: one probe per platform, mirroring the PRODUCTION
adapter's endpoint (contract parity), returning the drain's
    (status, job_count, company)      status ∈ live | dead | error
and calibrated EMPIRICALLY against discovered pools (--calibrate N probes N
random slugs from each pool and prints the status distribution + markers).

Usage:
  python3 scripts/s57_new_probes.py --calibrate 25          # contract check
  python3 scripts/s57_new_probes.py --verify bamboohr --pool FILE --out OUT
"""
from __future__ import annotations
import argparse, json, os, random, re, sys, time
import urllib.error, urllib.parse, urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, "/home/z/work/jsr/ingest")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept": "application/json,application/xml,text/html,*/*"}
T = 30


def _get(url: str, timeout: float = T, headers: dict | None = None):
    h = dict(UA)
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace"), r.geturl()
    except urllib.error.HTTPError as e:
        try:
            return e.code, e.read().decode("utf-8", "replace"), ""
        except Exception:                            # noqa: BLE001
            return e.code, "", ""
    except Exception as e:                          # noqa: BLE001
        return None, "", f"{type(e).__name__}"


def _q(s: str) -> str:
    return urllib.parse.quote(s, safe="")


# ── the contracts (each mirrors its production adapter) ────────────────────

def probe_personio(slug: str):
    """{slug}.jobs.personio.com/xml (PersonioAdapter's feed form).
    [S57 calibrated] the feed's root is <workzag-jobs> and each posting is
    a <position> with a <subcompany> (the tenant's own company name); a
    0-job tenant still serves the wrapper → live:0, never dead."""
    st, body, _ = _get(f"https://{_q(slug)}.jobs.personio.com/xml")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    if "<" not in body[:200] or "workzag-jobs" not in body:
        return "dead", 0, ""            # an HTML parking page
    n = body.count("<position>")
    m = re.search(r"<subcompany>([^<]+)</subcompany>", body)
    return "live", n, (m.group(1).strip() if m else "")


def probe_teamtailor(slug: str):
    """{slug}.teamtailor.com/jobs.json (TeamtailorAdapter)."""
    st, body, _ = _get(f"https://{_q(slug)}.teamtailor.com/jobs.json")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    try:
        d = json.loads(body)
    except ValueError:
        return "dead", 0, ""            # HTML = no tenant
    if isinstance(d, list):
        return "live", len(d), ""
    if isinstance(d, dict):
        # [S57 calibrated] teamtailor serves a JSON FEED — the postings are
        # the "items" array (a 0-job tenant serves items: [] → live:0)
        items = d.get("items")
        if isinstance(items, list):
            return "live", len(items), (d.get("title") or "")
        return "live", int(d.get("total") or len(d.get("jobs") or []) or 0), ""
    return "error", 0, ""


def probe_jazzhr(slug: str):
    """{slug}.applytojob.com (JazzHRAdapter's host).
    [S57 calibrated] an INACTIVE tenant serves a 200 page titled
    "JazzHR - Inactive Career Page" — that is a shell, not a live board
    (the S56 census-as-probe law: absence ≠ departure). The live proof is
    an active career page carrying apply links; the count = apply links."""
    st, body, _ = _get(f"https://{_q(slug)}.applytojob.com")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    low = body.lower()
    if "inactive career page" in low:
        return "shell", 0, ""
    if "applytojob" not in low and "jazz" not in low:
        return "dead", 0, ""            # provider parking page
    n = len(re.findall(r"/apply/[0-9]+", body))
    return "live", n, ""


def probe_breezy(slug: str):
    """{slug}.breezy.hr/json (BreezyAdapter)."""
    st, body, _ = _get(f"https://{_q(slug)}.breezy.hr/json")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    try:
        d = json.loads(body)
    except ValueError:
        return "dead", 0, ""
    if isinstance(d, list):
        return "live", len(d), ""
    if isinstance(d, dict) and "positions" in d:
        return "live", len(d.get("positions") or []), ""
    return "error", 0, ""


def probe_trakstar(slug: str):
    """{slug}.hire.trakstar.com (the seed's tenant form). Live = HTML with
    job links; the JSON feed /jobs.json is the count source."""
    base = f"https://{_q(slug)}.hire.trakstar.com"
    st, body, _ = _get(base + "/jobs.json")
    if st == 200:
        try:
            d = json.loads(body)
            n = len(d) if isinstance(d, list) else len(
                (d or {}).get("jobs") or [])
            return "live", n, ""
        except ValueError:
            pass
    st, body, _ = _get(base + "/")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    if "trakstar" in body.lower() or "/job/" in body or "job-listing" in body:
        return "live", body.count("/job/"), ""
    return "dead", 0, ""


def probe_rippling(slug: str):
    """ats.rippling.com/{slug}/jobs (path-based — RipplingAdapter)."""
    st, body, _ = _get(f"https://ats.rippling.com/{_q(slug)}/jobs")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    if "rippling" not in body.lower():
        return "dead", 0, ""
    n = len(re.findall(r'"/jobs/[0-9]+"', body)) or body.count('"id":')
    return "live", n, ""


def probe_isolved(slug: str):
    """{slug}.isolvedhire.com/core/jobs/ (IsolvedAdapter)."""
    st, body, _ = _get(f"https://{_q(slug)}.isolvedhire.com/core/jobs/")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    try:
        d = json.loads(body)
    except ValueError:
        return "dead", 0, ""
    if isinstance(d, list):
        return "live", len(d), ""
    if isinstance(d, dict):
        for k in ("jobs", "data", "results"):
            if k in d:
                return "live", len(d[k] or []), ""
    return "error", 0, ""


def probe_tribepad(slug: str):
    """{slug}.tribepad.com/jobs/search/-1/1 (TribepadAdapter's page form)."""
    st, body, _ = _get(f"https://{_q(slug)}.tribepad.com/jobs/search/-1/1")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    if "tribepad" not in body.lower():
        return "dead", 0, ""
    return "live", len(re.findall(r'job-detail|/job/', body)), ""


def probe_talentadore(slug: str):
    """{slug}.careers.talentadore.com (TalentAdoreAdapter)."""
    st, body, _ = _get(f"https://{_q(slug)}.careers.talentadore.com/")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    if "talentadore" not in body.lower():
        return "dead", 0, ""
    return "live", len(re.findall(r'href="[^"]*/job', body)), ""


def probe_workstream(slug: str):
    """www.workstream.us/j/{slug}/positions (WorkstreamAdapter)."""
    st, body, _ = _get(
        f"https://www.workstream.us/j/{_q(slug)}/positions?page=1")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    if "workstream" not in body.lower():
        return "dead", 0, ""
    return "live", body.count("/j/"), ""


def probe_mokahr(slug: str):
    """app.mokahr.com/social-recruitment/{slug} (MokaHRAdapter's path form)."""
    st, body, _ = _get(
        f"https://app.mokahr.com/social-recruitment/{_q(slug)}/1")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    if "mokahr" not in body.lower():
        return "dead", 0, ""
    return "live", body.count("job"), ""


def probe_recruitee(slug: str):
    """{slug}.recruitee.com — Recruitee career sites serve a JSON feed at
    /api/jobs? live = JSON with a jobs array."""
    base = f"https://{_q(slug)}.recruitee.com"
    for path in ("/api/jobs?limit=1", "/jobs.json"):
        st, body, _ = _get(base + path)
        if st == 200:
            try:
                d = json.loads(body)
            except ValueError:
                continue
            if isinstance(d, list):
                return "live", len(d), ""
            if isinstance(d, dict) and any(
                    k in d for k in ("jobs", "data", "offers")):
                return "live", len(d.get("jobs") or d.get("data") or []), ""
    st, body, _ = _get(base + "/")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    # [S57 calibrated] recruitee career sites are SSR HTML (no JSON feed);
    # the live proof is a job-offer link; the count = distinct offer ids
    if "recruitee" in body.lower() or "/job/" in body:
        return "live", len(set(re.findall(r"/job/([0-9]+)", body))), ""
    return "dead", 0, ""


def probe_pinpoint(slug: str):
    """{slug}.pinpointhq.com — Pinpoint serves a JSON jobs feed."""
    base = f"https://{_q(slug)}.pinpointhq.com"
    for path in ("/api/jobs", "/jobs.json"):
        st, body, _ = _get(base + path)
        if st == 200:
            try:
                d = json.loads(body)
            except ValueError:
                continue
            if isinstance(d, list):
                return "live", len(d), ""
            if isinstance(d, dict):
                for k in ("jobs", "data", "results"):
                    if k in d:
                        return "live", len(d[k] or []), ""
    st, body, _ = _get(base + "/")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    if "pinpoint" in body.lower() or "/job/" in body:
        return "live", body.count("/job/"), ""
    return "dead", 0, ""


def probe_ultipro(slug: str):
    """recruiting.ultipro.com/{slug}/JobBoard/ — the UltiProAdapter form
    (PATH-based: the {slug}.ultipro.com subdomain is the legacy UKG form)."""
    st, body, _ = _get(
        f"https://recruiting.ultipro.com/{_q(slug)}/JobBoard/"
        "?requisition=0&type=2&clickaction=searchbutton")
    if st == 404:
        return "dead", 0, ""
    if st != 200:
        return "error", 0, ""
    if "ultipro" not in body.lower() and "job" not in body.lower():
        return "dead", 0, ""
    return "live", body.count("requisition"), ""


PROBES = {
    "personio": probe_personio, "teamtailor": probe_teamtailor,
    "jazzhr": probe_jazzhr, "breezy": probe_breezy,
    "trakstar": probe_trakstar, "rippling": probe_rippling,
    "isolved": probe_isolved, "tribepad": probe_tribepad,
    "talentadore": probe_talentadore, "workstream": probe_workstream,
    "mokahr": probe_mokahr, "recruitee": probe_recruitee,
    "pinpoint": probe_pinpoint, "ultipro": probe_ultipro,
}


def verify_one(ats: str, slug: str):
    fn = PROBES.get(ats)
    if not fn:
        return ats, slug, "noprobe", 0, ""
    try:
        st, n, co = fn(slug)
        return ats, slug, st, n, co
    except Exception as e:                          # noqa: BLE001
        return ats, slug, "error", 0, f"{type(e).__name__}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", type=int, default=0,
                    help="N random slugs per pool → status distribution")
    ap.add_argument("--verify", default="", help="platform name")
    ap.add_argument("--pool", default="", help="pool JSON (list or dict)")
    ap.add_argument("--out", default="")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--pools", default="/tmp/s57/seek/UNION.json")
    a = ap.parse_args()

    pools: dict[str, list] = {}
    if os.path.exists(a.pools):
        pools = json.load(open(a.pools))

    if a.calibrate:
        rnd = random.Random(a.seed)
        for ats, slugs in sorted(pools.items()):
            if ats not in PROBES or not slugs:
                continue
            sample = rnd.sample(list(slugs), min(a.calibrate, len(slugs)))
            dist: Counter = Counter()
            examples: dict[str, list] = defaultdict(list)
            with ThreadPoolExecutor(max_workers=a.workers) as ex:
                for _a, slug, st, n, co in ex.map(
                        lambda s: verify_one(ats, s), sample):
                    dist[st] += 1
                    if len(examples[st]) < 3:
                        examples[st].append(f"{slug}:{n}")
            print(f"{ats:<14} n={len(slugs):>5} "
                  f"{dict(dist)}  e.g. {dict(examples)}", flush=True)
        return 0

    if a.verify:
        slugs = pools.get(a.verify) or []
        if a.pool:
            d = json.load(open(a.pool))
            slugs = list(d) if isinstance(d, dict) else list(d)
        if a.limit:
            slugs = slugs[:a.limit]
        out: dict[str, dict] = {}
        stats: Counter = Counter()
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            for _a, slug, st, n, co in ex.map(
                    lambda s: verify_one(a.verify, s), slugs):
                stats[st] += 1
                if st == "live":
                    out[slug] = {"jobs": n, "company": co}
        print(f"{a.verify}: {len(slugs)} probed → {dict(stats)} "
              f"in {time.time()-t0:.0f}s", flush=True)
        if a.out:
            json.dump(out, open(a.out, "w"))
            print(f"wrote {len(out)} live → {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
