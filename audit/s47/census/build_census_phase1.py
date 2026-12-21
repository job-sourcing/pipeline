#!/usr/bin/env python3
"""build_census_phase1.py — S47-E census bridge, Phase 1 (the measured
slice that proves the loop end-to-end). DESIGN-S47 §4 + v2 F8-F11.

Re-runnable, deterministic, NO network. Reads:
  · the sibling canon CSLB master (read-only — never modified):
    /home/z/sibling/repo/facets/02_job_sourcing/data/local_entities/
    cslb/cslb-license-master-full.csv.gz   (245,545 rows, 18MB gz)
  · the jsr industry harvest:
    ingest/data/industry/home_services_us.json

Writes (all in audit/s47/census/):
  · cslb_coverage_denominator.json   the coverage fractions (F8-rescoped)
  · cslb_slice_200.json              the vendored 200-company slice (F8/F11)
  · domain_curation_targets_50.json   the top-50-by-hiring-signal manifest
                                      (input for the bounded curation step)
  · board_seed_candidates.json        non-harvest-matching, domain-bearing
                                      companies (merges cslb_domains_50.json
                                      when that artifact exists)

Every headline number is RECOMPUTED here from the raw sources — the
canon B3 numbers (233,427 CLEAR+phone / 118,773 hire-capable) are the
cross-check, never the source of our own counts.

Method notes (the honesty ledger):
  · numerator = distinct CA-loc'd companies among the harvest's
    head-lined rolled set (3,964 unique roles), state extracted by the
    cslb-match.py `st()` regex (last 2-letter token, optional ', USA').
  · denominators = the canon's cuts, replicated exactly from
    enumerate_cslb.py (CLEAR + phone; WC-based hire-capable).
  · personnel_count is NOT a CSLB master field (the personnel file is
    a separate CSLB download, not harvested) — the field is emitted as
    null and the hiring-signal ranking substitutes (a) the WC
    hire-capable proxy (canon B3's has-employees signal), (b) org-form
    class (Corporation > LLC > Partnership/JV > Sole Owner), (c)
    classification breadth (S44-R2: the dual-class shop is the bigger
    shop). Documented, not silent.
  · top-10 counties = derived from the HARVEST's CA head-lined roles
    via a city→county majority map built from the CSLB master itself
    (the harvest carries city-level locs only); cross-checked against
    the CSLB's own top-10.
"""
from __future__ import annotations

import csv
import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]                     # /home/z/jsr/repo
MASTER = Path("/home/z/sibling/repo/facets/02_job_sourcing"
              "/data/local_entities/cslb/cslb-license-master-full.csv.gz")
HARVEST = REPO / "ingest/data/industry/home_services_us.json"

# the vendoring rules (F8/F11): the slice re-vendors whenever the canon
# master's own clock exceeds 60d — the canon master refresh cadence is
# the driver, the slice follows it
FRESHNESS_DAYS = 60

# ── the canon's exact cuts (replicated from enumerate_cslb.py) ──────────────

def canon_class(token: str) -> str | None:
    t = token.strip()
    if not t:
        return None
    m = re.match(r"^([A-D])\s*-?\s*(\d+[A-Z]?)$", t)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    if t in ("A", "B"):          # the digitless generals
        return t
    return None


def row_classes(raw: str) -> set[str]:
    # the file uses BOTH ',' and '|' separators ("C-36, C-10" and "B| C20")
    return {c for c in (canon_class(t) for t in re.split(r"[,|]", raw or "")) if c}


def hire_capable(wc: str) -> bool:
    return (wc or "").strip() not in (
        "Exempt", "License does not have current W/C", "")


def person_shaped(name: str, btype: str) -> bool:
    if (btype or "").strip() != "Sole Owner":
        return False
    toks = (name or "").split()
    return 2 <= len(toks) <= 4 and all(t.isalpha() for t in toks)


# ── the repo's company-name normalization (verbatim from
#    scripts/industry_sweep.py:223-239 — the S42-R1 F11 rollup norm;
#    the jsr-side name-join stack; imported by copy so this script
#    stays dependency-free/re-runnable in place) ─────────────────────────────

_DBA_PAT = re.compile(r"\bdba\b|\bd\.b\.a\.\b", re.I)
_CORP_SUFFIX = re.compile(
    r"\b(?:inc|llc|l\.l\.c\.?|co\b|corp|corporation|ltd|company|"
    r"plc|gp|lp)\b\.?$", re.I)


def _company_norm(company: str) -> str:
    """The dba part wins ('Able General Engineering dba Able Plumbing'
    → 'able plumbing' — the BRAND is the business the role belongs
    to); strip punctuation + corporate suffixes."""
    s = (company or "").lower().strip()
    if _DBA_PAT.search(s):
        s = _DBA_PAT.split(s)[-1]
    s = re.sub(r"[^\w\s]", " ", s)
    s = _CORP_SUFFIX.sub("", s.strip())
    return re.sub(r"\s+", " ", s).strip()


def st(loc: str) -> str:
    """state from a loc string — the cslb-match.py regex (last 2-letter
    token, optional ', USA' suffix)."""
    m = re.search(r"\b([A-Z]{2})\b\s*(?:,\s*USA)?\s*$", (loc or "").strip())
    return m.group(1) if m else ""


# ── the hiring-signal ranking (the personnel_count substitute) ──────────────

ORG_RANK = {          # establishment-class order (coarse, documented)
    "Corporation": 0, "Limited Liability": 1, "Partnership": 2,
    "JointVenture": 3, "Sole Owner": 4, "": 5,
}
# trade quotas for the 200-slice: equal-thirds for board-seed trade
# diversity (C-20/C-36/D-*); the census proportions live in the
# coverage artifact instead
TRADE_QUOTA = {"C-20": 70, "C-36": 70, "D-*": 60}
TRADE_PRIORITY = ["C-20", "C-36", "D-*"]


def primary_trade(classes: set[str]) -> str | None:
    """C-20 > C-36 > D-* — a multi-class license counts toward its
    highest-priority quota only (no double-counting in the slice)."""
    if "C-20" in classes:
        return "C-20"
    if "C-36" in classes:
        return "C-36"
    if any(c.startswith("D") for c in classes):
        return "D-*"
    return None


def rank_key(cand: dict) -> tuple:
    """hire_capable desc → org-form rank → class breadth → license asc."""
    return (not cand["hire_capable"],          # False sorts first
            ORG_RANK.get(cand["business_type"], 5),
            -len(cand["classes"]),
            cand["license_no"])


# ── phase 1: the denominator (single streaming pass over the master) ───────

def phase_denominator():
    n = clear = phone = cwp = hc = psh = 0
    by_trade_all: Counter = Counter()
    by_trade_hire: Counter = Counter()
    by_county: Counter = Counter()
    max_update: date | None = None
    city_tally: dict[str, Counter] = defaultdict(Counter)
    candidates: list[dict] = []

    with gzip.open(MASTER, mode="rt", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            n += 1
            ps = (r.get("PrimaryStatus") or "").strip().upper()
            ph = (r.get("BusinessPhone") or "").strip()
            wc = (r.get("WorkersCompCoverageType") or "").strip()
            btype = (r.get("BusinessType") or "").strip()
            county = (r.get("County") or "").strip()
            city = (r.get("City") or "").strip().upper()
            if city and county:
                city_tally[city][county] += 1
            lu = (r.get("LastUpdate") or "").strip()
            try:
                d = datetime.strptime(lu, "%m/%d/%Y").date()
                if max_update is None or d > max_update:
                    max_update = d
            except ValueError:
                pass
            if ps == "CLEAR":
                clear += 1
            if ph:
                phone += 1
            if ps != "CLEAR" or not ph:
                continue
            # below: the CLEAR+phone pool (the canon denominator base)
            cwp += 1
            hc_flag = hire_capable(wc)
            if hc_flag:
                hc += 1
            if person_shaped(r.get("BusinessName") or "", btype):
                psh += 1
            classes = row_classes(r.get("Classifications(s)", ""))
            for c in classes:
                by_trade_all[c] += 1
                if hc_flag:
                    by_trade_hire[c] += 1
            if county:
                by_county[county] += 1
            pt = primary_trade(classes)
            if pt and (r.get("State") or "").strip() == "CA":
                candidates.append({
                    "license_no": (r.get("LicenseNo") or "").strip(),
                    "business_name": (r.get("BusinessName") or "").strip(),
                    "personnel_count": None,   # NOT a CSLB master field
                                                       # (the personnel file is a
                                                       # separate CSLB download,
                                                       # not harvested) — the WC
                                                       # hire-capable proxy
                                                       # substitutes; see the
                                                       # artifact's note
                    "city": (r.get("City") or "").strip(),
                    "county": county,
                    "state": (r.get("State") or "").strip(),
                    "zip": (r.get("ZIPCode") or "").strip(),
                    "phone": ph,
                    "classes": sorted(classes),
                    "license_class": pt,
                    "hire_capable": hc_flag,
                    "business_type": btype,
                    "wc_type": wc,
                    "status": ps,
                })

    d_all = sum(v for k, v in by_trade_all.items() if k.startswith("D"))
    d_hire = sum(v for k, v in by_trade_hire.items() if k.startswith("D"))
    city2county = {c: t.most_common(1)[0][0] for c, t in city_tally.items()}
    return {
        "rows_total": n,
        "clear_status": clear,
        "phone_bearing": phone,
        "clear_with_phone": cwp,
        "hire_capable": hc,
        "person_shaped": psh,
        "by_trade_membership": {
            "C-20": [by_trade_all.get("C-20", 0), by_trade_hire.get("C-20", 0)],
            "C-36": [by_trade_all.get("C-36", 0), by_trade_hire.get("C-36", 0)],
            "D-*": [d_all, d_hire],
        },
        "by_county_top12": by_county.most_common(12),
        "master_last_update_max": max_update.isoformat() if max_update else None,
        "city2county_map_size": len(city2county),
    }, city2county, candidates


# ── phase 2: the numerator (the harvest's CA slice) ────────────────────────

def phase_numerator(city2county: dict[str, str]):
    d = json.loads(HARVEST.read_text())
    rolled = d["headlined_rolled"]
    jobs = d["jobs"]

    # recompute the engine's head-lining gate from the kept rows (the
    # artifact's own numbers are the cross-check)
    head = [k for k in jobs if k["level"] == "corp_office"
            and k["region"] in ("us", "remote")
            and k["affirmTier"] in ("company", "title")]

    ca_rows = [r for r in rolled if st(r.get("loc") or "") == "CA"]
    ca_companies = {_company_norm(r["company"]) for r in ca_rows}
    # the any-location variant (a rolled row's locations list may carry
    # a CA sighting under a non-CA first-seen loc) — the upper bracket
    ca_any = [r for r in rolled
              if any(st(l) == "CA" for l in (r.get("locations")
                                             or [r.get("loc")]))]
    ca_any_companies = {_company_norm(r["company"]) for r in ca_any}

    # counties: bridge the CA rows' cities via the master's own
    # City→County majority map
    county_rows: Counter = Counter()
    unmapped: Counter = Counter()
    for r in ca_rows:
        loc = (r.get("loc") or "").strip()
        m = re.match(r"^(.+?),\s*CA(?:,\s*USA)?$", loc)
        city = m.group(1).strip().upper() if m else ""
        if city.endswith(" COUNTY"):
            city = city[:-7].strip()
        c = city2county.get(city) if city else None
        if c:
            county_rows[c] += 1
        else:
            unmapped["<no city>" if not city else city] += 1
    top10 = [c for c, _ in county_rows.most_common(10)]

    return {
        "harvest_ran_at": d.get("ran_at"),
        "kept_rows": d.get("kept"),
        "headlined_raw_recomputed": len(head),
        "headlined_raw_artifact": d.get("headlined_raw"),
        "headlined_unique_recomputed": len(rolled),
        "headlined_unique_artifact": d.get("headlined_unique"),
        "distinct_companies_normalized": len(
            {_company_norm(r["company"]) for r in rolled}),
        "distinct_companies_raw_strings": len(
            {(r["company"] or "").strip() for r in rolled}),
        "ca_rows_first_loc": len(ca_rows),
        "ca_companies_first_loc": len(ca_companies),
        "ca_rows_any_loc": len(ca_any),
        "ca_companies_any_loc": len(ca_any_companies),
        "state_unattributed_rows": sum(
            1 for r in rolled if not st(r.get("loc") or "")),
        "ca_county_rows_mapped": sum(county_rows.values()),
        "ca_rows_unmapped_county": sum(unmapped.values()),
        "ca_rows_unmapped_detail": unmapped.most_common(8),
        "ca_county_distribution": county_rows.most_common(),
    }, top10, rolled


# ── phase 3: the vendored 200-company slice ─────────────────────────────────

def phase_slice(candidates: list[dict], top10: list[str],
                county_rows: Counter):
    pool = [c for c in candidates if c["county"] in top10]
    for c in pool:
        c["_rank"] = rank_key(c)
    # county quotas: proportional to the harvest's CA head-role shares
    # (largest-remainder rounding; deterministic)
    total_rows = sum(county_rows[c] for c in top10)

    def quotas(total: int) -> dict[str, int]:
        raw = {c: total * county_rows[c] / total_rows for c in top10}
        q = {c: int(v) for c, v in raw.items()}
        rem = total - sum(q.values())
        for c in sorted(raw, key=lambda c: (-(raw[c] - q[c]), c))[:rem]:
            q[c] += 1
        return q

    selected: list[dict] = []
    picked_licenses: set[str] = set()
    quota_report: dict[str, dict] = {}
    for trade in TRADE_PRIORITY:
        tpool = sorted((c for c in pool if c["license_class"] == trade),
                       key=lambda c: c["_rank"])
        cq = quotas(TRADE_QUOTA[trade])
        chosen: list[dict] = []
        for county in top10:
            take = [c for c in tpool
                    if c["county"] == county and c["license_no"] not in picked_licenses][:cq[county]]
            chosen.extend(take)
            picked_licenses.update(c["license_no"] for c in take)
        # phase-2 fill: any unfilled trade quota takes the globally
        # top-ranked unfilled candidates (any of the 10 counties)
        if len(chosen) < TRADE_QUOTA[trade]:
            extra = [c for c in tpool
                     if c["license_no"] not in picked_licenses][
                        :TRADE_QUOTA[trade] - len(chosen)]
            chosen.extend(extra)
            picked_licenses.update(c["license_no"] for c in extra)
        selected.extend(chosen)
        quota_report[trade] = {
            "quota": TRADE_QUOTA[trade],
            "filled": len(chosen),
            "hire_capable": sum(1 for c in chosen if c["hire_capable"]),
            "counties": dict(Counter(c["county"] for c in chosen)),
            "pool_in_top10_counties": sum(
                1 for c in pool if c["license_class"] == trade),
        }
    return selected, quota_report, len(pool)


# ── phase 4: the harvest cross-match (the smbSignal seam, B4 §4) ────────────

def phase_crossmatch(slice_rows: list[dict], rolled: list[dict]):
    harvest_raw = {(r["company"] or "").strip().lower() for r in rolled}
    harvest_norm = {_company_norm(r["company"]) for r in rolled}
    out = {"harvest_companies_raw": len(harvest_raw),
           "harvest_companies_normalized": len(harvest_norm),
           "matches": []}
    t1 = t2 = 0
    for c in slice_rows:
        raw = c["business_name"].strip().lower()
        n = _company_norm(c["business_name"])
        exact = raw in harvest_raw
        normed = n in harvest_norm
        t1 += exact
        t2 += normed
        out["matches"].append({
            "license_no": c["license_no"],
            "business_name": c["business_name"],
            "exact_string_match": exact,
            "normalized_match": normed,
        })
    out["exact_string_matches"] = t1
    out["normalized_matches"] = t2
    out["normalized_union"] = len({m["license_no"] for m in out["matches"]
                                   if m["exact_string_match"]
                                   or m["normalized_match"]})
    return out


# ── phase 5: board-seed candidates (merge the curated domains) ─────────────

def phase_board_seeds(slice_rows: list[dict], cross: dict,
                      domains_path: Path):
    if not domains_path.exists():
        return None
    domains = json.loads(domains_path.read_text())
    xmap = {m["license_no"]: m for m in cross["matches"]}
    out = []
    for c in slice_rows:
        dm = domains.get(c["license_no"])
        if not dm or not dm.get("domain"):
            continue                      # domain-bearing only
        x = xmap.get(c["license_no"], {})
        if x.get("exact_string_match") or x.get("normalized_match"):
            continue                      # already in the harvest — not a seed
        out.append({
            "license_no": c["license_no"],
            "business_name": c["business_name"],
            "domain": dm["domain"],
            "confidence": dm.get("confidence"),
            "evidence": dm.get("evidence"),
            "city": c["city"], "county": c["county"],
            "license_class": c["license_class"],
            "hire_capable": c["hire_capable"],
            "phone": c["phone"],
        })
    return out


# ── main ───────────────────────────────────────────────────────────────────

def main() -> int:
    print("[1/5] streaming the CSLB master (single pass)…",
          file=sys.stderr)
    denom, city2county, candidates = phase_denominator()
    canon_check = {
        "canon_clear_with_phone": 233427,
        "canon_hire_capable": 118773,
        "recomputed_clear_with_phone": denom["clear_with_phone"],
        "recomputed_hire_capable": denom["hire_capable"],
        "canon_match": (denom["clear_with_phone"] == 233427
                        and denom["hire_capable"] == 118773),
    }
    print(f"      rows={denom['rows_total']:,} CLEAR={denom['clear_status']:,} "
          f"phone={denom['phone_bearing']:,} CLEAR+phone="
          f"{denom['clear_with_phone']:,} hire-capable="
          f"{denom['hire_capable']:,} person-shaped={denom['person_shaped']:,}",
          file=sys.stderr)
    print(f"      canon cross-check: {'OK' if canon_check['canon_match'] else 'MISMATCH'}",
          file=sys.stderr)

    print("[2/5] the harvest numerator…", file=sys.stderr)
    numer, top10, rolled = phase_numerator(city2county)
    print(f"      rolled={numer['headlined_unique_recomputed']} "
          f"companies(norm)={numer['distinct_companies_normalized']} "
          f"CA rows={numer['ca_rows_first_loc']} "
          f"CA companies={numer['ca_companies_first_loc']}",
          file=sys.stderr)
    print(f"      top-10 counties (harvest-bridged): {top10}",
          file=sys.stderr)

    print("[3/5] the vendored 200-slice…", file=sys.stderr)
    slice_rows, quota_report, pool_size = phase_slice(
        candidates, top10, Counter(dict(numer["ca_county_distribution"])))
    print(f"      candidate pool in top-10 counties: {pool_size:,} → "
          f"selected {len(slice_rows)}", file=sys.stderr)
    for t, q in quota_report.items():
        print(f"      {t}: {q['filled']}/{q['quota']} "
              f"(hire-capable {q['hire_capable']})", file=sys.stderr)

    print("[4/5] the harvest cross-match…", file=sys.stderr)
    cross = phase_crossmatch(slice_rows, rolled)
    print(f"      exact={cross['exact_string_matches']} "
          f"normalized={cross['normalized_matches']} "
          f"union={cross['normalized_union']} of {len(slice_rows)}",
          file=sys.stderr)

    vendored = date.today().isoformat()
    master_stamp = denom["master_last_update_max"]
    revendor_by = (datetime.fromisoformat(master_stamp).date()
                   + timedelta(days=FRESHNESS_DAYS)).isoformat()

    # cslb_coverage_denominator.json
    (HERE / "cslb_coverage_denominator.json").write_text(json.dumps({
        "task": "S47-E census bridge Phase 1 — coverage denominator",
        "generated": vendored,
        "method": {
            "numerator": "distinct CA-loc'd companies among the harvest's "
                         "head-lined rolled set (state via the cslb-match.py "
                         "st() regex; first-seen loc — the any-location "
                         "variant is the upper bracket)",
            "denominator": "the canon enumerate_cslb.py cuts, replicated "
                           "bit-for-bit and cross-checked",
            "name_join_caveat": "the join is a WEAK instrument — S44-R2 "
                                "measured the harvest↔CSLB name-join at ~7%; "
                                "trade-name ↔ person-name licensing caps "
                                "matching at ~60% (86,348 of 233,427 = 37% "
                                "person-shaped sole-owner licenses can never "
                                "match a harvest trade name)",
        },
        "numerator": {k: v for k, v in numer.items()
                      if k != "ca_county_distribution"},
        "numerator_ca_county_distribution_top12":
            numer["ca_county_distribution"][:12],
        "denominator": denom,
        "coverage": {
            "ca_companies_first_loc": numer["ca_companies_first_loc"],
            "vs_clear_status": round(
                100 * numer["ca_companies_first_loc"]
                / denom["clear_status"], 3),
            "vs_clear_with_phone": round(
                100 * numer["ca_companies_first_loc"]
                / denom["clear_with_phone"], 3),
            "vs_hire_capable": round(
                100 * numer["ca_companies_first_loc"]
                / denom["hire_capable"], 3),
            "upper_bracket_any_loc": numer["ca_companies_any_loc"],
        },
        "canon_cross_check": canon_check,
        "harvest_crossmatch": cross,
        "top10_counties_harvest_bridged": top10,
        "top10_counties_cslb_own": [c for c, _ in denom["by_county_top12"][:10]],
    }, indent=1) + "\n")

    # cslb_slice_200.json
    (HERE / "cslb_slice_200.json").write_text(json.dumps({
        "task": "S47-E census bridge Phase 1 — vendored board-seed slice",
        "vendored": vendored,
        "provenance": {
            "source_file": "cslb-license-master-full.csv.gz",
            "source_repo": "/home/z/sibling/repo (canon, read-only)",
            "master_last_update_max": master_stamp,
            "canon_census_generated": "2026-10-22",
        },
        "freshness_rule": {
            "max_age_days": FRESHNESS_DAYS,
            "re_vendor_by": revendor_by,
            "cadence": "re-vendor on every canon master refresh (the canon "
                       "refresh is the driver; the hard bound is 60d from "
                       "the master's own LastUpdate max)",
        },
        "selection": {
            "trades": "C-20 (HVAC) + C-36 (Plumbing) + D-* (limited "
                      "specialty, any bare-D code — the S44-R2 catch)",
            "counties": top10,
            "county_source": "the harvest's CA head-lined roles, city→county "
                             "bridged via the CSLB master's own majority map",
            "filter": "PrimaryStatus==CLEAR + BusinessPhone + State==CA + "
                      "county ∈ top-10 + primary trade ∈ {C-20, C-36, D-*}",
            "ranking": "hire_capable (WC proxy — the canon's has-employees "
                       "signal) → org-form (Corporation > LLC > Partnership/"
                       "JV > Sole Owner) → classification breadth → license_no",
            "personnel_count_note": "NOT a CSLB master field — the personnel "
                                    "file is a separate CSLB download, not "
                                    "harvested; emitted null, the WC "
                                    "hire-capable proxy substitutes",
            "allocation": {"trade_quotas": TRADE_QUOTA,
                           "county_quotas": "proportional to harvest "
                                            "CA head-role shares "
                                            "(largest-remainder)"},
            "trade_fill_report": quota_report,
            "candidate_pool_in_top10_counties": pool_size,
        },
        "personnel_count": None,
        "rows": sorted(
            ({k: v for k, v in c.items() if not k.startswith("_")}
             for c in slice_rows),
            key=lambda c: (c["license_class"], c["county"], c["license_no"])),
    }, indent=1) + "\n")

    # domain_curation_targets_50.json (input manifest for the bounded
    # curation step — top 50 by the same hiring-signal ranking)
    top50 = sorted(
        ({k: v for k, v in c.items() if not k.startswith("_")}
         for c in slice_rows), key=lambda c: rank_key(c))[:50]
    (HERE / "domain_curation_targets_50.json").write_text(json.dumps({
        "task": "S47-E domain-curation targets (top 50 of the 200-slice by "
                "the hiring-signal ranking)",
        "generated": vendored,
        "ranking": "hire_capable → org-form → class breadth → license_no",
        "targets": top50,
    }, indent=1) + "\n")

    # board_seed_candidates.json (merges the curated domains when present)
    seeds = phase_board_seeds(
        slice_rows, cross, HERE / "cslb_domains_50.json")
    if seeds is not None:
        (HERE / "board_seed_candidates.json").write_text(json.dumps({
            "task": "S47-E board-seed candidates — the non-harvest-matching, "
                    "domain-bearing companies (the ats_directory/"
                    "board_probe discovery queue; the probe itself is NOT "
                    "run in Phase 1)",
            "generated": vendored,
            "rule": "in the 50-company curated set AND domain found AND NOT "
                    "already in the harvest (name-join: exact + "
                    "industry_sweep._company_norm)",
            "count": len(seeds),
            "candidates": seeds,
        }, indent=1) + "\n")
        print(f"[5/5] board-seed candidates: {len(seeds)}",
              file=sys.stderr)
    else:
        print("[5/5] cslb_domains_50.json not present — board_seed_"
              "candidates.json deferred (run the curation step, then re-run)",
              file=sys.stderr)

    print("done: cslb_coverage_denominator.json, cslb_slice_200.json, "
          "domain_curation_targets_50.json written", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
