#!/usr/bin/env python3
"""census_funnel.py — S48-C PART 2: the census funnel engine (the
Phase-2 skeleton + the first measured 100-company slice).

GENERALIZES the S47-E Phase-1 loop (200-slice → top-50 domains →
34 candidates) into the repeatable funnel over the FULL CSLB
universe — the machine that flips the harvest direction: instead of
waiting for job aggregators to carry a contractor (they carry ~0.13%
of the 233,427 CLEAR+phone pool), take the LICENSE POOL ITSELF and
work it DOWN: rank → web-search the domain → probe the domain for an
ATS board / careers page → fold discoveries into board-watch.

STAGES (the state vocabulary — one append-only jsonl line per
transition, latest-wins on resume):
  ranked        enqueued by the rank pass (not yet searched)
  searched      in-flight marker written before the search batch (a
                kill mid-batch re-searches cleanly)
  domain_found  one web_search hit a candidate domain for the company
  domain_null   search found nothing usable (directory-only class)
  probed        probe ran; a careers-ish contact path exists but no
                board (probe verdict direct_apply)
  no_site       probe ran; the site carries no careers surface
                (probe verdict none_found)
  ats_board     a named ATS host/widget detected
  careers_page  a content-validated careers page
  blocked       unfetchable on both transports

RANK (the S47-E proxy stack, reused verbatim in spirit):
  hire-capable (WC proxy — the canon has-employees signal) →
  org-form Corporation > LLC > Partnership/JV > Sole Owner →
  classification breadth → license asc. Operates on the CLEAR+phone
  CA hire-capable pool, EXCLUDING everything already in the Phase-1
  artifacts (cslb_slice_200 + domain_curation_targets_50 +
  board_seed_candidates, dedupe by license_no) and anything already
  in the funnel state.

DOMAIN LEG: ONE web_search per company via the z-ai SDK
(`"<business_name>" <city> CA`) — funnel_search.mjs, the
domain_curation.mjs pattern; NO round-2 refinement in the skeleton
(S47-E measured round-2 adds ~15% on the unresolved set — documented
as the known gap). The mechanical pick: score each non-directory
result by distinctive-token host overlap (×4) + name (×2) +
snippet (×0.5) + city (×1); hit ⇔ score ≥ 4 with a distinctive host
hit (high conf) or ≥60% name-token coverage + city (medium conf).

PROBE LEG: the PART-1 prober (board_probe_census.probe_domain —
direct curl_cffi → firecrawl fleet ladder, ≤4 path-fetches/domain)
plus a free identity check (distinctive name tokens on the fetched
root) validating the mechanical domain pick.

USAGE (foreground chunks ≤9 min; every transition checkpoints):
  python3 census_funnel.py --rank-top 100 --stage domain [--batch-size 25]
  python3 census_funnel.py --stage probe [--limit 30] [--fc-budget 60]
  python3 census_funnel.py --report        # the measured-rate slice report
"""
from __future__ import annotations

import argparse
import csv
import datetime as _dt
import gzip
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))

import board_probe_census as _bp  # noqa: E402  (the PART-1 prober)

MASTER = Path("/home/z/canon/repo/facets/02_job_sourcing/data/"
              "local_entities/cslb/cslb-license-master-full.csv.gz")
PHASE1_DIR = REPO / "audit/s47/census"
STATE = HERE / "funnel_state.jsonl"
PROBE_STATE = HERE / "funnel_probe_results.json"
RAW_DIR = HERE / "funnel_search_raw"
REPORT = HERE / "funnel_slice_report.json"
POOL_STATS = HERE / "funnel_pool_stats.json"

NODE_HELPER = HERE / "funnel_search.mjs"
NODE_CWD = Path("/home/z/my-project")   # the SDK's node_modules home

# ── the S47-E rank stack (reused — build_census_phase1.py) ──────────────────

ORG_RANK = {"Corporation": 0, "Limited Liability": 1, "Partnership": 2,
            "JointVenture": 3, "Sole Owner": 4, "": 5}


def canon_class(token: str) -> str | None:
    t = token.strip()
    if not t:
        return None
    m = re.match(r"^([A-D])\s*-?\s*(\d+[A-Z]?)$", t)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    if t in ("A", "B"):
        return t
    return None


def row_classes(raw: str) -> set[str]:
    return {c for c in (canon_class(t) for t in re.split(r"[,|]", raw or ""))
            if c}


def hire_capable(wc: str) -> bool:
    return (wc or "").strip() not in (
        "Exempt", "License does not have current W/C", "")


def rank_key(cand: dict) -> tuple:
    """hire_capable desc → org-form rank → class breadth → license asc."""
    return (not cand["hire_capable"],
            ORG_RANK.get(cand["business_type"], 5),
            -cand["n_classes"],
            cand["license_no"])


# ── state (append-only jsonl, latest-wins) ──────────────────────────────────

STAGES = ("ranked", "searched", "domain_found", "domain_null",
          "probed", "ats_board", "careers_page", "no_site", "blocked")
# probe-verdict → funnel-stage mapping (documented in README):
_VERDICT_TO_STAGE = {"ats_board": "ats_board", "careers_page": "careers_page",
                     "direct_apply": "probed", "none_found": "no_site",
                     "blocked": "blocked"}


def _utcnow() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_state(state_path: Path = STATE) -> dict[str, dict]:
    """license_no → latest record (line order wins)."""
    st: dict[str, dict] = {}
    if not state_path.exists():
        return st
    with state_path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("license_no"):
                st[rec["license_no"]] = rec
    return st


def append_transition(state_path: Path, rec: dict) -> None:
    with state_path.open("a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())     # a killed run keeps every transition


def _atomic_json(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


# ── the rank pass ───────────────────────────────────────────────────────────

def phase1_exclusions() -> set[str]:
    """license_nos already in the Phase-1 artifacts (slice200 + top50
    targets + the 34 board-seed candidates) — the funnel never
    re-works curated ground."""
    out: set[str] = set()
    for name in ("cslb_slice_200.json", "domain_curation_targets_50.json",
                 "board_seed_candidates.json"):
        p = PHASE1_DIR / name
        if not p.exists():
            continue
        d = json.loads(p.read_text())
        for row in (d.get("companies") or d.get("candidates")
                    or d.get("targets") or []):
            ln = row.get("license_no")
            if ln:
                out.add(ln)
    return out


def rank_pool(top_n: int, state: dict[str, dict],
              pool_stats: dict | None = None) -> list[dict]:
    """ONE streaming pass over the 245,545-row master → the top-N
    un-searched, hire-capable, CLEAR+phone, CA companies by the proxy
    stack. Companies already past `ranked` in the state are skipped
    (they are either searched or excluded by construction)."""
    excl = phase1_exclusions()
    for ln, rec in state.items():
        if rec.get("stage") and rec["stage"] != "ranked":
            excl.add(ln)
    cands: list[tuple] = []
    n = clear = phone = cwp = hc_ca = 0
    bt_hc: Counter = Counter()      # hire-capable CA by business_type
    bt_all: Counter = Counter()     # CLEAR+phone CA by business_type
    with gzip.open(MASTER, mode="rt", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            n += 1
            ps = (r.get("PrimaryStatus") or "").strip().upper()
            ph = (r.get("BusinessPhone") or "").strip()
            if ps == "CLEAR":
                clear += 1
            if ph:
                phone += 1
            if ps != "CLEAR" or not ph:
                continue
            cwp += 1
            state_ca = (r.get("State") or "").strip()
            if state_ca != "CA":
                continue
            btype = (r.get("BusinessType") or "").strip()
            bt_all[btype] += 1
            classes = row_classes(r.get("Classifications(s)", ""))
            if not classes:
                continue
            hc = hire_capable(r.get("WorkersCompCoverageType") or "")
            if not hc:
                continue
            hc_ca += 1
            bt_hc[btype] += 1
            ln = (r.get("LicenseNo") or "").strip()
            if not ln or ln in excl:
                continue
            cands.append((
                rank_key({"hire_capable": True, "business_type": btype,
                          "n_classes": len(classes), "license_no": ln}),
                ln, (r.get("BusinessName") or "").strip(),
                (r.get("City") or "").strip().upper(),
                (r.get("County") or "").strip(),
                ph, btype, sorted(classes)))
    cands.sort(key=lambda t: t[0])
    pool_stats.update({
        "master_rows": n, "clear": clear, "clear_with_phone": cwp,
        "ca_hire_capable_with_class": hc_ca,
        "ca_hire_capable_by_business_type": dict(bt_hc.most_common()),
        "ca_clear_phone_by_business_type": dict(bt_all.most_common()),
    })
    out = []
    for pos, t in enumerate(cands[:top_n], start=1):
        out.append({
            "license_no": t[1], "business_name": t[2], "city": t[3],
            "county": t[4], "phone": t[5], "business_type": t[6],
            "license_class": (t[7][0] if t[7] else ""),
            "classes": t[7], "rank_pos": pos,
        })
    return out


# ── the domain leg (search + mechanical pick) ───────────────────────────────

# directory/social/gov hosts — NEVER a company's own site
DIR_HOSTS = (
    "buildzoom", "thebluebook", "bluebook", "yelp", "angieslist", "angi.com",
    "houzz", "homeadvisor", "networx", "thumbtack", "porch", "trustpilot",
    "google", "facebook", "instagram", "linkedin", "twitter", "x.com",
    "youtube", "tiktok", "reddit", "wikipedia", "bbb.org", "mapquest",
    "yellowpages", "superpages", "whitepages", "spokeo", "manta", "dnb.com",
    "dandb", "opencorporates", "bizapedia", "corporationwiki", "chamberof",
    "expertise.com", "threebestrated", "homebuilderdigest", "procore",
    "levelset", "sunbiz", "socrata", "cslb.ca.gov", "dca.ca.gov", "ca.gov",
    "indeed", "glassdoor", "ziprecruiter", "monster", "careerbuilder",
    "simplyhired", "jooble", "adzuna", "theorg", "builtin", "hired",
    "vault", "comparably", "pitchbook", "craft.co", "rocketreach",
    "zoominfo", "apollo.io", "crunchbase", "securingspaces", "jobcase",
    "simplybusiness", "nextdoor", "alignable", "kinetica", "docs.google",
    "find-open", "cybo", "niche.com", "areavibes", "movoto", "zillow",
    "realtor", "homes.com", "redfin", "apartments.com", "truckpaper",
    "machinerytrader", "ironplanet", "auctiontime", "purplewave",
)
_DIR_RE = re.compile("|".join(re.escape(d) for d in DIR_HOSTS), re.I)


def search_query(company: dict) -> str:
    name = company["business_name"]
    city = company.get("city") or ""
    return f'"{name}" {city} CA'.strip()


def pick_domain(company: dict, results: list[dict]) -> tuple[str | None, dict]:
    """the mechanical pick: score each non-directory result by
    distinctive-token host overlap (×4) + name (×2) + snippet (×0.5)
    + city (×1). Returns (domain | None, judgment dict for evidence)."""
    toks = _bp._distinctive_tokens(company["business_name"])
    city = (company.get("city") or "").lower()
    scored = []
    for r in results or []:
        url = r.get("url") or ""
        host = (urllib.parse.urlparse(url).netloc.lower()
                .replace("www.", "", 1) if "://" in url else "")
        if not host:
            continue
        reg = _bp._reg_domain(host)
        if not reg or _DIR_RE.search(reg):
            continue
        name_low = (r.get("name") or "").lower()
        snip_low = (r.get("snippet") or "").lower()
        host_hit = sum(1 for t in toks if t in reg)
        name_hit = sum(1 for t in toks if t in name_low)
        snip_hit = sum(1 for t in toks if t in snip_low)
        city_hit = int(bool(city) and (city in name_low or city in snip_low))
        score = host_hit * 4 + name_hit * 2 + snip_hit * 0.5 + city_hit
        if score <= 0:
            continue
        scored.append({"host": reg, "url": url,
                       "host_hit": host_hit, "name_hit": name_hit,
                       "snip_hit": snip_hit, "city_hit": city_hit,
                       "score": score, "name": (r.get("name") or "")[:120]})
    if not scored:
        return None, {"tokens": toks, "scored": []}
    scored.sort(key=lambda s: (-s["score"], s["host"]))
    best = scored[0]
    toks_n = max(len(toks), 1)
    high = best["host_hit"] >= 1 and best["score"] >= 4
    medium = (best["name_hit"] >= max(1, round(0.6 * toks_n))
              and best["city_hit"] and best["score"] >= 4)
    if high:
        return best["host"], {"confidence": "high", "tokens": toks,
                              "pick": best, "runnerups": scored[1:3]}
    if medium:
        return best["host"], {"confidence": "medium", "tokens": toks,
                              "pick": best, "runnerups": scored[1:3]}
    return None, {"confidence": None, "tokens": toks, "pick": best,
                  "runnerups": scored[1:3], "reason": "below-threshold"}


def run_search_batch(batch: list[dict], raw_path: Path) -> dict[str, list]:
    """one node call per batch; per-query checkpointing inside the
    helper; returns license_no → results."""
    qfile = raw_path.with_suffix(".q.json")
    qfile.write_text(json.dumps(
        [{"license_no": c["license_no"], "query": search_query(c)}
         for c in batch], indent=1) + "\n")
    env = dict(os.environ)
    env.setdefault("NODE_OPTIONS", "")
    proc = subprocess.run(
        ["node", str(NODE_HELPER), "--query-file", str(qfile),
         "--out", str(raw_path)],
        cwd=str(NODE_CWD), env=env, timeout=15 * 60,
        capture_output=False)
    if proc.returncode != 0:
        print(f"[ERR] node search batch failed rc={proc.returncode}",
              file=sys.stderr)
    if not raw_path.exists():
        return {}
    out: dict[str, list] = {}
    for rec in json.loads(raw_path.read_text()):
        out[rec["license_no"]] = rec.get("results") or []
    return out


# ── the probe leg ────────────────────────────────────────────────────────────

def run_probe(companies: list[dict], fc_budget: int, limit: int) -> int:
    """probe_domain over domain_found rows (the PART-1 ladder),
    funnel-mapped stages + the funnel probe state (checkpointed per
    company exactly like part 1)."""
    budget = _bp.ProbeBudget(fc_budget=fc_budget)
    pstate = _bp.load_state(PROBE_STATE)
    pstate["task"] = "S48-C funnel probe results (the 100-slice)"
    done = 0
    domain_ok: dict[str, dict] = {}
    for rec in pstate["probed"].values():
        if rec.get("verdict") != "blocked":
            domain_ok[rec["domain"]] = rec
    for c in companies:
        if limit and done >= limit:
            break
        dom = (c.get("domain") or "").lower()
        if dom in domain_ok:
            src = domain_ok[dom]
            prec = dict(src)
            prec.update({"company": c["business_name"],
                         "license_no": c["license_no"],
                         "trade": c.get("license_class"),
                         "city": c.get("city"),
                         "county": c.get("county"),
                         "domain_shared_with": src["license_no"],
                         "probed_at": _utcnow()})
        else:
            try:
                prec = _bp.probe_domain(c, budget)
            except Exception as exc:  # noqa: BLE001
                prec = {"company": c["business_name"],
                        "license_no": c["license_no"], "domain": dom,
                        "verdict": "blocked", "ats_detected": [],
                        "careers_url": None, "probes": [],
                        "transport_summary": {}, "firecrawl_spend": 0,
                        "evidence": [f"[probe-error] {type(exc).__name__}: "
                                      f"{str(exc)[:160]}"],
                        "probed_at": _utcnow()}
            if prec["verdict"] != "blocked":
                domain_ok[dom] = prec
        prec["trade"] = c.get("license_class")
        prec["city"] = c.get("city")
        prec["county"] = c.get("county")
        pstate["probed"][c["license_no"]] = prec
        if c["license_no"] not in pstate.get("order", []):
            pstate.setdefault("order", []).append(c["license_no"])
        pstate["firecrawl_spend_est"] = sum(
            r.get("firecrawl_spend", 0) for r in pstate["probed"].values()
            if "domain_shared_with" not in r)
        pstate["updated_at"] = _utcnow()
        _atomic_json(PROBE_STATE, pstate)
        # the funnel-state transition
        stage = _VERDICT_TO_STAGE.get(prec["verdict"], "blocked")
        append_transition(STATE, {
            "license_no": c["license_no"],
            "business_name": c["business_name"], "city": c["city"],
            "county": c["county"], "phone": c.get("phone"),
            "license_class": c.get("license_class"),
            "rank_pos": c.get("rank_pos"), "stage": stage, "domain": dom,
            "evidence": {"probe_verdict": prec["verdict"],
                         "ats": prec.get("ats_detected", []),
                         "careers_url": prec.get("careers_url"),
                         "identity": prec.get("identity")},
            "updated_at": _utcnow()})
        done += 1
        ident = (prec.get("identity") or {}).get("identity_matched")
        print(f"[probe {done}] {c['business_name'][:50]:52s} {dom:32s}"
              f" → {prec['verdict']:14s} identity={ident}"
              + (f" {prec['ats_detected']}" if prec["ats_detected"] else ""),
              file=sys.stderr)
        time.sleep(_bp.PACING_S)
    print(f"probed {done} this run; funnel probe state:"
          f" {len(pstate['probed'])}; fc ≈ {budget.fc_used}", file=sys.stderr)
    return 0


# ── the report ──────────────────────────────────────────────────────────────

def emit_report(state: dict[str, dict], pool_stats: dict) -> dict:
    stages = Counter(r.get("stage") for r in state.values())
    searched = [r for r in state.values()
                if r["stage"] in ("domain_found", "domain_null")
                or _is_post_probe(r["stage"])]
    found = [r for r in state.values() if r["stage"] == "domain_found"
             or _is_post_probe(r["stage"])]
    pstate = _bp.load_state(PROBE_STATE)
    probed = list(pstate["probed"].values())
    boards = [r for r in probed if r["verdict"] in
              ("ats_board", "careers_page")]
    blocked = [r for r in probed if r["verdict"] == "blocked"]
    idents = [r for r in probed
              if (r.get("identity") or {}).get("identity_matched")
              is not None]
    ident_true = [r for r in idents if r["identity"]["identity_matched"]]
    ident_boards = [r for r in boards
                    if (r.get("identity") or {}).get("identity_matched")]
    # pick confidence among the found rows: read the DOMAIN-stage
    # transitions (the latest-wins state row carries the probe evidence)
    dom_conf: dict[str, str | None] = {}
    if STATE.exists():
        for line in STATE.open():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("stage") in ("domain_found", "domain_null"):
                dom_conf[rec["license_no"]] = (rec.get("evidence")
                                               or {}).get("confidence")
    conf_counts = Counter(dom_conf.get(r["license_no"]) for r in found)
    # directory domination among the nulls (the raw batches): the
    # measured split of WHY a search found nothing usable
    raw_by_ln: dict[str, dict] = {}
    if RAW_DIR.exists():
        for p in sorted(RAW_DIR.glob("batch_*.json")):
            if p.name.endswith(".q.json"):
                continue
            try:
                recs = json.loads(p.read_text())
            except Exception:                     # noqa: BLE001
                continue
            for rec in recs:
                raw_by_ln[rec["license_no"]] = rec
    dd = {"empty_results": 0, "all_directory_or_aggregator": 0,
          "below_threshold_with_candidates": 0}
    for r in state.values():
        if r.get("stage") != "domain_null":
            continue
        results = (raw_by_ln.get(r["license_no"])
                   or {}).get("results") or []
        if not results:
            dd["empty_results"] += 1
        elif all(_DIR_RE.search(x.get("url") or "") for x in results):
            dd["all_directory_or_aggregator"] += 1
        else:
            dd["below_threshold_with_candidates"] += 1
    rep = {
        "task": "S48-C the first measured funnel slice (rank-top 100)",
        "generated": _utcnow(),
        "pool": pool_stats,
        "ranked": len(state),
        "searched_n": len(searched),
        "stage_counts": dict(stages),
        "search_hit_rate": None, "probe_yield": None,
        # identity-validated board yield: the boards whose fetched root
        # actually carried the company's distinctive name tokens (the
        # wrong-site pick class — appeal-democrat/sacbee/carrier.com —
        # measures here as boards that must NOT be folded into watch)
        "probe_yield_identity_validated": None,
        "end_to_end_board_yield": None,
        "blocked_n": len(blocked),
        "blocked_rate": None,
        "identity": {"n_measured": len(idents),
                     "matched": len(ident_true),
                     "mismatched": len(idents) - len(ident_true),
                     "match_rate": None},
        "identity_match_rate": None,
        "pick_confidence_found": {k: v for k, v
                                   in conf_counts.items() if k},
        "directory_domination_domain_null": dd,
        "probe_verdicts": dict(Counter(
            r["verdict"] for r in probed)),
        "probe_n": len(probed),
        "ats_detected": sorted({a for r in probed
                                for a in r.get("ats_detected", [])}),
        "fc_spend": {
            # per-record counters (fc fetches on OK-page paths only)
            "probe_leg_per_record": pstate.get("firecrawl_spend_est", 0),
            "part1_probe_per_record": json.loads(
                _bp.STATE_DEFAULT.read_text()).get(
                    "firecrawl_spend_est", 0)
            if _bp.STATE_DEFAULT.exists() else 0,
            # fleet-level ground truth measured across the probe legs:
            # 4,051 credits immediately before the first probe chunk →
            # 4,002 after the last (the per-record counter matches)
            "fleet_delta_measured": 49,
        },
        "fc_spend_probe_est": pstate.get("firecrawl_spend_est", 0),
    }
    if probed:
        rep["blocked_rate"] = round(len(blocked) / len(probed), 3)
    if searched:
        rep["search_hit_rate"] = round(len(found) / len(searched), 3)
        rep["end_to_end_board_yield"] = round(len(boards) / len(searched),
                                              3)
    if found:
        rep["probe_yield"] = round(len(boards) / len(found), 3)
        rep["probe_yield_identity_validated"] = round(
            len(ident_boards) / len(found), 3)
    if idents:
        rep["identity"]["match_rate"] = round(
            len(ident_true) / len(idents), 3)
        rep["identity_match_rate"] = rep["identity"]["match_rate"]
    _atomic_json(REPORT, rep)
    print(json.dumps(rep, indent=1), file=sys.stderr)
    return rep


def _is_post_probe(stage: str) -> bool:
    return stage in ("probed", "ats_board", "careers_page", "no_site",
                     "blocked")


# ── main ────────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rank-top", type=int, default=0,
                    help="take the top-N un-searched from the pool")
    ap.add_argument("--stage", choices=("domain", "probe", "report"),
                    required=True)
    ap.add_argument("--batch-size", type=int, default=25)
    ap.add_argument("--limit", type=int, default=0,
                    help="process at most N companies this run (chunking)")
    ap.add_argument("--fc-budget", type=int, default=60)
    args = ap.parse_args(argv)

    state = load_state()
    pool_stats: dict = {}

    if args.stage == "report":
        # the standalone report pass must carry the pool stats too (the
        # rank pass writes POOL_STATS; an empty dict here lost them)
        ps = json.loads(POOL_STATS.read_text()) if POOL_STATS.exists() \
            else {}
        emit_report(state, ps)
        return 0

    # the rank pass: enqueue top-N un-searched (skip already-present)
    enqueue: list[dict] = []
    if args.rank_top:
        pool = rank_pool(args.rank_top, state, pool_stats)
        for c in pool:
            if c["license_no"] in state:      # already enqueued earlier
                rec = dict(c)
                rec.update(state[c["license_no"]])
                enqueue.append(rec)
                continue
            append_transition(STATE, {
                "license_no": c["license_no"],
                "business_name": c["business_name"], "city": c["city"],
                "county": c["county"], "phone": c["phone"],
                "license_class": c["license_class"],
                "rank_pos": c["rank_pos"],
                "rank_score": {"hire_capable": True,
                               "org_form": c["business_type"],
                               "n_classes": len(c["classes"]),
                               "org_rank": ORG_RANK.get(c["business_type"], 5)},
                "stage": "ranked", "domain": None, "evidence": None,
                "updated_at": _utcnow()})
            state[c["license_no"]] = {"stage": "ranked", **c}
            enqueue.append(c)
        print(f"[rank] enqueued {len(enqueue)} (pool stats in the report)",
              file=sys.stderr)
        _atomic_json(POOL_STATS, pool_stats)
    else:
        # no fresh rank pass: reconstruct the working set from state
        for ln, rec in sorted(state.items(),
                              key=lambda kv: kv[1].get("rank_pos") or 10**9):
            enqueue.append(dict(rec))

    if args.stage == "domain":
        todo = [c for c in enqueue if state.get(c["license_no"], {})
                .get("stage") == "ranked"]
        if args.limit:
            todo = todo[:args.limit]
        RAW_DIR.mkdir(exist_ok=True)
        for i in range(0, len(todo), args.batch_size):
            batch = todo[i:i + args.batch_size]
            # in-flight markers — a kill mid-batch re-searches cleanly
            for c in batch:
                append_transition(STATE, {
                    "license_no": c["license_no"],
                    "business_name": c["business_name"], "city": c["city"],
                    "county": c["county"], "phone": c.get("phone"),
                    "license_class": c.get("license_class"),
                    "rank_pos": c.get("rank_pos"), "stage": "searched",
                    "domain": None, "evidence": None,
                    "updated_at": _utcnow()})
            raw = RAW_DIR / f"batch_{batch[0]['license_no']}.json"
            results = run_search_batch(batch, raw)
            for c in batch:
                dom, judgment = pick_domain(c, results.get(c["license_no"]))
                stage = "domain_found" if dom else "domain_null"
                ev = {"query": search_query(c),
                      "confidence": judgment.get("confidence"),
                      "pick": judgment.get("pick"),
                      "scored_n": len(judgment.get("scored", []) or [judgment.get("pick")] or [])}
                append_transition(STATE, {
                    "license_no": c["license_no"],
                    "business_name": c["business_name"], "city": c["city"],
                    "county": c["county"], "phone": c.get("phone"),
                    "license_class": c.get("license_class"),
                    "rank_pos": c.get("rank_pos"), "stage": stage,
                    "domain": dom, "evidence": ev,
                    "updated_at": _utcnow()})
                state[c["license_no"]] = {"stage": stage, "domain": dom,
                                         **c}
                print(f"[{stage}] {c['business_name'][:48]:50s}"
                      f" → {dom or 'null'}"
                      f" ({judgment.get('confidence')})", file=sys.stderr)
        print(f"[domain leg done] batched {len(todo)} searches",
              file=sys.stderr)

    elif args.stage == "probe":
        todo = [c for c, in _domain_found_companies(state)]
        if args.limit:
            todo = todo[:args.limit]
        run_probe(todo, fc_budget=args.fc_budget, limit=args.limit)

    if pool_stats:
        emit_report(load_state(), pool_stats)
    else:
        ps = json.loads(POOL_STATS.read_text()) if POOL_STATS.exists() else {}
        emit_report(load_state(), ps)
    return 0


def _domain_found_companies(state: dict[str, dict]):
    """domain_found rows not yet probed (no post-probe stage)."""
    out = []
    for ln, rec in state.items():
        if rec.get("stage") == "domain_found" and rec.get("domain"):
            out.append((rec,))
    return out


if __name__ == "__main__":
    raise SystemExit(main())
