#!/usr/bin/env python3
"""build_ui_bundle.py — the CSV corpus → UI data bundle exporter (S19).

Reads the 30-company csv-v2 corpus (ingest/data/workday/*.csv) + the
watch config (board/adapter metadata) and emits the two-tier bundle the
job-explorer UI serves:

  index.json   — companies meta + corpus facets + snapshot date (tiny)
  jobs.json    — ALL rows, every filter/sort field, a 240-char
                 description excerpt, NO full descriptions (~4-5MB)
  desc/{cid}.json — per-company full descriptions (lazy-loaded by the
                 UI only when a row detail opens or desc-search turns on)

Also mirrors the bundle into ingest/data/ui/ (durable, git-tracked).

Usage:
  python3 scripts/build_ui_bundle.py [--out /home/z/my-project/public/data]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jd_store  # noqa: E402 — [S53-A] the wall-guard helper

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "ingest" / "data" / "workday"
CFG = REPO / "ingest" / "data" / "board_watch" / "config.json"

ADAPTER_LABEL = {
    "workday": "Workday", "greenhouse": "Greenhouse", "ashby": "Ashby",
    "lever": "Lever", "workable": "Workable", "feishuhire": "Feishu Hire",
    "paylocity": "Paylocity", "smartrecruiters": "SmartRecruiters",
    "rippling": "Rippling", "adp": "ADP Workforce Now",
    "bytedance": "ByteDance (custom)", "alibaba": "Alibaba (custom)",
    "tripcom": "Trip.com (custom)", "xiaohongshu": "Xiaohongshu (custom)",
}

STATUS_COLORS = {  # for the UI badge palette
    "matched": "green", "no_match": "gray", "blocked": "red",
    "not_checked": "amber",
}


def adapter_class(board_spec: str) -> str:
    if board_spec.startswith("ats:"):
        return board_spec.split(":")[1]
    if board_spec.startswith("custom:"):
        return board_spec.split(":")[1]
    # workday tenant|instance|site
    return "workday"


def city_of(primary: str) -> str:
    """'US, CA, Santa Clara' → 'Santa Clara, CA' (display form)."""
    if not primary:
        return ""
    parts = [p.strip() for p in primary.split(",")]
    if len(parts) >= 3 and parts[0].upper() in ("US", "USA", "UNITED STATES"):
        return f"{parts[-1]}, {parts[-2]}"
    if len(parts) == 2:
        return f"{parts[0]}, {parts[1]}"
    return primary


def clean_excerpt(desc: str, limit: int = 240) -> str:
    if not desc:
        return ""
    txt = re.sub(r"<[^>]+>", " ", desc)
    txt = re.sub(r"&[a-z]+;", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt[:limit] + ("…" if len(txt) > limit else "")


def jd_is_english(desc: str) -> bool:
    """D-S27-2 refinement (S29): the expat-oriented signal — the JD's
    OWN language, per the user's criterion ("the job listing should be
    clearly geared towards expat or overseas applicant"). A Chinese-
    language JD targets the domestic market even when the row is
    remote-CN (collected + flagged, D-S27-2); an English JD is the
    overseas-applicant signal. STRICT: zero CJK chars + enough ASCII
    letters in the first 600 chars — mixed CN/EN ships False (never
    guess). Short/empty descriptions ship False (honest)."""
    if not desc:
        return False
    sample = re.sub(r"<[^>]+>", " ", desc)[:600]
    if len(sample.strip()) < 120:
        return False
    cjk = sum(1 for ch in sample if "\u4e00" <= ch <= "\u9fff")
    if cjk:
        return False
    letters = sum(1 for ch in sample if ch.isascii() and ch.isalpha())
    return letters >= 60


_GEO_CANON = {
    "united states": "United States",
    "united states of america": "United States",
    "usa": "United States", "us": "United States", "u.s.": "United States",
    "singapore": "Singapore", "china": "China", "hong kong": "Hong Kong SAR",
    "hong kong sar": "Hong Kong SAR", "macau": "Macau SAR",
    "taiwan": "Taiwan", "japan": "Japan", "south korea": "South Korea",
    "korea": "South Korea", "india": "India",
    "united kingdom": "United Kingdom", "uk": "United Kingdom",
    "england": "United Kingdom", "germany": "Germany", "france": "France",
    "netherlands": "Netherlands", "spain": "Spain", "italy": "Italy",
    "canada": "Canada", "australia": "Australia", "ireland": "Ireland",
    "poland": "Poland", "sweden": "Sweden", "switzerland": "Switzerland",
    "united arab emirates": "United Arab Emirates",
    "dubai": "United Arab Emirates", "malaysia": "Malaysia",
    "thailand": "Thailand", "vietnam": "Vietnam",
    "philippines": "Philippines", "indonesia": "Indonesia",
    "brazil": "Brazil", "mexico": "Mexico", "remote": "Remote",
    # D-S28-1 backstop: adapter-stamped codes/aliases the exporter now
    # canonicalizes upstream; kept here so historical CSV values (and
    # any other producer) normalize at the bundle boundary too. Only
    # NON-US-state-colliding codes (kz/pk/sg/hk/jp/kr/de/fr…) appear —
    # ca/in/il/ar/co/ge/la are state codes and stay unmapped.
    "kz": "Kazakhstan", "kazakhstan": "Kazakhstan",
    "pk": "Pakistan", "pakistan": "Pakistan",
    "israel": "Israel", "europe": "Europe",
    "turkey": "Turkey", "turkiye": "Turkey",
    "russia": "Russia", "south africa": "South Africa",
    "new zealand": "New Zealand", "saudi arabia": "Saudi Arabia",
    "qatar": "Qatar", "nigeria": "Nigeria", "kenya": "Kenya",
    "egypt": "Egypt", "argentina": "Argentina",
    "czech republic": "Czech Republic",
    "sg": "Singapore", "hk": "Hong Kong SAR", "jp": "Japan",
    "kr": "South Korea", "de": "Germany", "fr": "France",
    "nl": "Netherlands", "es": "Spain", "ae": "United Arab Emirates",
    "au": "Australia", "my": "Malaysia", "th": "Thailand",
    "vn": "Vietnam", "br": "Brazil", "mx": "Mexico", "tr": "Turkey",
    "SE": "Sweden", "se": "Sweden",
    "BE": "Belgium", "be": "Belgium",
    "NO": "Norway", "no": "Norway",
    "AT": "Austria", "at": "Austria",
    "DK": "Denmark", "dk": "Denmark",
}


# W6-a (P3-1, research-review-s37-d1.md): row-level companyKey
# duplicate-identity aliases. Census of the 2026-10-15 live bundle
# (8,083 rows / 392 row-level keys / 177 index companies): 12 boards
# carry rows whose per-row company NAME column splits ONE company
# across two companyKeys — every variant key rides exactly ONE
# companyId (verified: no cross-board collision; the only multi-cid
# row key is `jackery`, the intended D-S35-3 li+gj merge). The
# canonical side is company_key(watch company name) — the index
# card's key — so rows group under the card the index advertises.
# Measured pairs (variant rows + canonical rows, mass on BOTH sides):
#   riotgames 65 + riot-games 18                 cid riotgames (greenhouse)
#   alibaba 42 + alibaba-group 7                 cid alibaba (alibaba)
#   beigene 111 + beone-medicines 72             cid beone (rebrand)
#   haier 117 + ge-appliances 40                 cid gea (parent brand)
#   legendcareers 47 + legend-biotech 20         cid legendbiotech
#   bitdeer-technologies-group 39 + bitdeer 5    cid bitdeer
#   canadiansolar 88 + canadian-solar 49         cid canadiansolar
#   faradayfuture 70 + faraday-future 9          cid faradayfuture
#   popmart 58 + pop-mart 17                     cid popmart (workday)
#   power-solutions-international-inc 42 +
#     power-solutions-international 3            cid psi (paycom)
#   bosonai 4 + boson-ai 1                       cid bosonai (lever)
#   moonshot 3 + moonshot-ai 2                   cid moonshot
# Row ids are companyId-prefixed and UNTOUCHED (id == f"{companyId}:
# {reqId}" verified on all 8,083 rows). Known out-of-scope residue:
# tti's company column carries DEPARTMENT names (222 junk keys over
# ~501 rows) — an upstream CSV emission bug, not slug residue; fix at
# the adapter, never here.
_COMPANY_KEY_ALIAS = {
    "riotgames": "riot-games",
    "neteasegames": "netease-games",   # [S53] the S38 census catch: the
    # greenhouse board label slugged 'neteasegames' vs the multi-source
    # 'netease-games' — concatenation-equivalent keys in the corpus view
    "alibaba": "alibaba-group",
    "beigene": "beone-medicines",
    "haier": "ge-appliances",
    "legendcareers": "legend-biotech",
    "bitdeer-technologies-group": "bitdeer",
    "canadiansolar": "canadian-solar",
    "faradayfuture": "faraday-future",
    "popmart": "pop-mart",
    "power-solutions-international-inc":
        "power-solutions-international",
    "bosonai": "boson-ai",
    "moonshot": "moonshot-ai",
    # [S56] the live-census pair caught by the s38 test: 'NIO USA'
    # slugged to nio-usa and shipped alongside 'nio' (5 rows in the
    # Dec-21 csv-export state-merge bundle — the corporate-suffix gap)
    "nio-usa": "nio",
}


def company_key(name: str) -> str:
    """D-S35-3: the company grouping key — stable ids stay untouched
    (persisted marks/filters key by id); companyKey lets the UI group
    multi-source companies (li + gj + ra lanes of one entity). Slug:
    lowercase, parentheticals stripped, non-alnum -> '-'. W6-a: the
    slug then resolves through _COMPANY_KEY_ALIAS — deterministic
    order, exact-match alias FIRST, then the raw slug (no fuzzy/prefix
    matching; unlisted slugs ship as themselves)."""
    import re as _re
    s = _re.sub(r"\s*\(.*?\)\s*$", "", (name or "").strip())
    s = _re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return _COMPANY_KEY_ALIAS.get(s, s)


def norm_country(c: str) -> str:
    """Canonical geo label (S27: the facet was fragmenting — CSV
    country columns carry 'United States of America' (workday detail
    descriptors), 'united states' (feed fields), 'US' (codes)…)."""
    if not c:
        return ""
    k = c.strip().lower()
    if k in _GEO_CANON:
        return _GEO_CANON[k]
    if "united states" in k:
        return "United States"
    if "remote" in k:
        return "Remote"
    return c.strip().title() if c.strip().islower() else c.strip()


def num(v: str):
    if v is None or v == "":
        return None
    try:
        f = float(v)
        return int(f) if f == int(f) else f
    except (TypeError, ValueError):
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/home/z/my-project/public/data")
    args = ap.parse_args()

    watches = {}
    if CFG.exists():
        cfg = json.loads(CFG.read_text(encoding="utf-8"))
        for w in cfg.get("watches", []):
            watches[w["label"].removesuffix("_us_fulltime")] = w

    jobs: list[dict] = []
    companies: list[dict] = []
    descs: dict[str, dict[str, str]] = {}
    facets: dict[str, set] = {
        "jobFamilyGroup": set(), "corroborationStatus": set(),
        "timeType": set(), "remoteFlag": set(), "workerSubType": set(),
        "stateCodes": set(), "matchMethod": set(), "country": set(),
    }
    snapshot = ""

    for p in sorted(DATA.glob("*_us_fulltime.csv")):
        cid = p.name.removesuffix("_us_fulltime.csv")
        w = watches.get(cid, {})
        with open(p, encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        n_li = 0
        dump_date = ""
        for r in rows:
            rid = r.get("reqId") or ""
            uid = f"{cid}:{rid}"
            status = r.get("corroborationStatus") or "not_checked"
            if status == "matched":
                n_li += 1
            states = [s for s in (r.get("stateCodes") or "").split(";") if s]
            job = {
                "id": uid,
                "reqId": rid,
                "companyId": cid,
                "companyKey": company_key(
                    r.get("company") or w.get("company") or cid),
                "company": r.get("company") or w.get("company") or cid,
                "hiringOrg": r.get("hiringOrg") or "",
                "title": r.get("title") or "",
                "timeType": r.get("timeType") or "",
                "postedOn": r.get("postedOn") or "",
                "startDate": r.get("startDate") or "",
                "age": num(r.get("postingAgeDays")),
                "primaryLocation": r.get("primaryLocation") or "",
                "city": city_of(r.get("primaryLocation") or ""),
                "nLocations": num(r.get("nLocations")),
                "remoteFlag": (r.get("remoteFlag") or "").lower() == "true",
                "country": norm_country(r.get("country") or ""),
                "states": states,
                "status": status,
                "matchMethod": r.get("matchMethod") or "",
                "linkedinUrl": r.get("linkedinUrl") or "",
                "linkedinPostedDate": r.get("linkedinPostedDate") or "",
                "numApplicants": num(r.get("numApplicants")),
                "applicantLabel": r.get("applicantLabel") or "",
                "dateDeltaDays": num(r.get("dateDeltaDays")),
                "daysOnMarket": num(r.get("daysOnMarket")),
                "repostCount": num(r.get("repostCount")) or 0,
                "lastResetDate": r.get("lastResetDate") or "",
                "applicationDeadline": r.get("applicationDeadline") or "",
                "daysLeftToApply": num(r.get("daysLeftToApply")),
                "workerSubType": r.get("workerSubType") or "",
                "jobFamilyGroup": r.get("jobFamilyGroup") or "",
                "earliestEvidenceDate": r.get("earliestEvidenceDate") or "",
                "crossSourceRepostEvidence":
                    r.get("crossSourceRepostEvidence") or "",
                "h1bFilings": num(r.get("h1bFilings")),
                "h1bWageP25": num(r.get("h1bWageP25")),
                "h1bWageP50": num(r.get("h1bWageP50")),
                "h1bWageP75": num(r.get("h1bWageP75")),
                "h1bMatchBasis": r.get("h1bMatchBasis") or "",
                "url": r.get("url") or "",
                "excerpt": clean_excerpt(r.get("description") or ""),
                "descLen": num(r.get("descriptionLength")) or 0,
                "englishJD": jd_is_english(r.get("description") or ""),
                "detailError": r.get("detailError") or "",
            }
            jobs.append(job)
            descs.setdefault(cid, {})[uid] = r.get("description") or ""
            for k in ("jobFamilyGroup", "corroborationStatus", "timeType",
                      "workerSubType", "matchMethod"):
                if job.get(k if k != "corroborationStatus" else "status"):
                    facets[k].add(job[k if k != "corroborationStatus"
                                       else "status"])
            facets["remoteFlag"].add(job["remoteFlag"])
            if job.get("country"):
                facets["country"].add(job["country"])
            for s in states:
                facets["stateCodes"].add(s)
            dump_date = max(dump_date, r.get("dumpDate") or "")
            snapshot = max(snapshot, r.get("dumpDate") or "")

        board = w.get("board", "")
        companies.append({
            "id": cid,
            "companyKey": company_key(
                w.get("company") or (rows and rows[0].get("company"))
                or cid),
            "name": w.get("company") or (rows and rows[0].get("company")) or cid,
            "board": board,
            "adapter": adapter_class(board),
            "adapterLabel": ADAPTER_LABEL.get(adapter_class(board),
                                              adapter_class(board)),
            "rows": len(rows),
            "liMatched": n_li,
        })

    out = Path(args.out)
    (out / "desc").mkdir(parents=True, exist_ok=True)
    index = {
        "snapshotDate": snapshot or dump_date,
        "totalRows": len(jobs),
        "companies": sorted(companies, key=lambda c: -c["rows"]),
        "facets": {k: sorted(v) for k, v in facets.items()},
    }

    # [S53-A Class B] the wall-guards: jobs.json and every per-company
    # desc/{cid}.json are regen'd projections — guard each serialized
    # payload BEFORE the write (the explorer side ships these files
    # too; a >100MB file would brick the UI repo's pushes). 90MB with
    # honest margin (atomic full writes, no mid-write append).
    _jobs_payload = json.dumps(
        {"snapshotDate": index["snapshotDate"], "jobs": jobs},
        ensure_ascii=False)
    jd_store.guard_bytes(_jobs_payload, "jobs.json")
    (out / "index.json").write_text(
        json.dumps(index, ensure_ascii=False), encoding="utf-8")
    (out / "jobs.json").write_text(_jobs_payload, encoding="utf-8")
    _desc_payloads: list[tuple[Path, str]] = []
    for cid, rows in descs.items():
        _dp = json.dumps({"companyId": cid, "rows": rows},
                         ensure_ascii=False)
        jd_store.guard_bytes(_dp, f"desc/{cid}.json")
        _desc_payloads.append((out / "desc" / f"{cid}.json", _dp))
    for p, _dp in _desc_payloads:
        p.write_text(_dp, encoding="utf-8")

    # durable mirror into the research repo
    ui_dir = REPO / "ingest" / "data" / "ui"
    ui_dir.mkdir(parents=True, exist_ok=True)
    (ui_dir / "index.json").write_text(
        json.dumps(index, ensure_ascii=False), encoding="utf-8")
    (ui_dir / "jobs.json").write_text(_jobs_payload, encoding="utf-8")
    (ui_dir / "desc").mkdir(exist_ok=True)
    for p, _dp in _desc_payloads:
        (ui_dir / p.name).write_text(_dp, encoding="utf-8")
    # review P2-6: desc orphans for vanished companies accumulate
    # forever — prune to the current corpus ids
    for f in (ui_dir / "desc").glob("*.json"):
        if f.stem not in descs:
            f.unlink()
    for f in (out / "desc").glob("*.json"):
        if f.stem not in descs:
            f.unlink()

    mb = (out / "jobs.json").stat().st_size / 1e6
    # the glob yields PATH objects — join NOTHING onto them (a relative
    # --out used to double the path: 'out/desc/out/desc/x.json')
    dmb = sum(f.stat().st_size
              for f in (out / "desc").glob("*.json")) / 1e6
    print(f"bundle: {len(jobs)} rows, {len(companies)} companies, "
          f"jobs.json {mb:.1f}MB, desc/ {dmb:.1f}MB, snapshot "
          f"{index['snapshotDate']}")
    print(f"output: {out}  + durable mirror at ingest/data/ui/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
