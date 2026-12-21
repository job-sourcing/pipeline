#!/usr/bin/env python3
"""S40 reconciliation: parse the 6 triage-wave findings files, merge into
fold-ready seed lists with confidence gating + cross-wave conflict
detection + overlap checks vs the live seed lists.

Outputs audit/s40/fold-ready.json — the DESIGN-S40 implementation basis.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "/home/z/jsr/ingest")
from jobsearch import company_seeds as _seeds  # noqa: E402

TRIAGE = Path("/home/z/jsr/audit/s40/triage")
OUT = Path("/home/z/jsr/audit/s40/fold-ready.json")

# ── parse the company-verdict tables ─────────────────────────────────
FILES = {
    "TAIL-A": ("findings-taila.md", 4),   # |key|category|confidence|reason|
    "TAIL-B": ("findings-tailb.md", 4),
    "MIDA":   ("findings-mida.md", 5),    # |key|company|category|confidence|reason|
    "MIDB1":  ("findings-midb1.md", 5),
    "MIDB2":  ("findings-midb2.md", 5),
}
CATS = {"TECH", "STAFFING", "BANK", "PAYER", "INDUSTRIAL", "CONSULTING",
        "HEALTH", "GOV", "PHYSICAL", "UNKNOWN"}
verdicts: dict[str, dict] = {}
conflicts: list[dict] = []

for wave, (fn, ncols) in FILES.items():
    txt = (TRIAGE / fn).read_text()
    rows = 0
    for line in txt.splitlines():
        m = re.match(r"^\| ([a-z0-9][a-z0-9-]*) \|", line)
        if not m:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        try:
            if ncols == 4:
                key, cat, conf = cells[0], cells[1].upper(), cells[2].lower()
            else:
                key, cat, conf = cells[0], cells[2].upper(), cells[3].lower()
        except IndexError:
            continue
        if cat not in CATS or conf not in ("high", "med", "medium", "low"):
            continue
        conf = "med" if conf == "medium" else conf
        rows += 1
        prev = verdicts.get(key)
        if prev and prev["category"] != cat:
            conflicts.append({"companyKey": key, "waves": [prev["wave"], wave],
                              "verdicts": [prev["category"], cat],
                              "confidences": [prev["confidence"], conf]})
        if not prev or conf == "high" and prev["confidence"] != "high":
            verdicts[key] = {"category": cat, "confidence": conf, "wave": wave}
    print(f"{wave}: {rows} verdicts parsed")

print(f"unique companies: {len(verdicts)} | cross-wave conflicts: {len(conflicts)}")

# ── confidence gate: high+med fold; low + UNKNOWN stay pending ───────
gated = {k: v for k, v in verdicts.items()
         if v["category"] != "UNKNOWN" and v["confidence"] != "low"}
skipped = {k: v for k, v in verdicts.items()
           if v["category"] == "UNKNOWN" or v["confidence"] == "low"}
print(f"fold-eligible (high+med): {len(gated)} | skipped (low/UNKNOWN): {len(skipped)}")

# ── overlap vs the LIVE seed lists ──────────────────────────────────
from jobsearch import rolefamilies as _rf  # noqa: E402

_staff_brands = set(_rf.STAFF_BRANDS_ADD) if hasattr(_rf, "STAFF_BRANDS_ADD") else set()
try:  # the compiled brand regex's source patterns
    _staff_brands = _staff_brands | set(
        getattr(_rf.STAFF_BRANDS, "pattern", "").split("|"))
except Exception:
    pass

live = {
    "TECH_SEED": _seeds.TECH_KEYS,
    "BANK_SEED": _seeds.BANK_KEYS,
    "PAYER_SEED": _seeds.PAYER_KEYS,
    "NONTECH_SEED": _seeds.NONTECH_KEYS,
    "FINTECH_GUARD": _seeds.FINTECH_KEYS,
    "STAFF_BRANDS": _staff_brands,
}
overlap = defaultdict(list)
for k, v in verdicts.items():
    for lst, keys in live.items():
        if k in keys:
            overlap[k].append({"companyKey": k, "verdict": v["category"],
                               "conf": v["confidence"]})

# ── build the fold lists (category → target seed list) ───────────────
# TECH→TECH_SEED, STAFFING→STAFF_BRANDS, BANK→BANK_SEED, PAYER→PAYER_SEED,
# INDUSTRIAL/PHYSICAL/HEALTH/CONSULTING/GOV→NONTECH_SEED.
# Safety rules:
#  - never demote a live TECH_SEED company via a NONTECH verdict (precedence 0
#    in sector_verdict makes the TECH_SEED win anyway — but do NOT seed the
#    nontech key either; flag for review instead)
#  - BANK verdicts on companies in FINTECH_GUARD are skipped (N3B's guard
#    clause; they grade via the fintech-software conventions instead)
fold = defaultdict(list)
blocked = []
for k, v in sorted(gated.items()):
    cat = v["category"]
    if cat == "TECH":
        target = "TECH_SEED"
    elif cat == "STAFFING":
        target = "STAFF_BRANDS"
    elif cat == "BANK":
        target = "BANK_SEED"
    elif cat == "PAYER":
        target = "PAYER_SEED"
    else:
        target = "NONTECH_SEED"
    if k in live["TECH_SEED"] and target == "NONTECH_SEED":
        blocked.append({"companyKey": k, "verdict": cat,
                       "issue": "nontech verdict on live TECH_SEED — DO NOT seed"})
        continue
    if k in live["FINTECH_GUARD"] and target == "BANK_SEED":
        blocked.append({"companyKey": k, "verdict": cat,
                       "issue": "bank verdict on FINTECH_GUARD — skipped (guard clause)"})
        continue
    if k in live[target] and target != "TECH_SEED":
        continue  # already seeded in the target list
    if k in live[target]:
        continue
    fold[target].append({"companyKey": k, "conf": v["confidence"],
                         "wave": v["wave"], "reason_cat": cat})

for t in fold:
    print(f"fold {t}: +{len(fold[t])}")

# ── impact estimate on the pending queue (rows that leave ▲) ─────────
bundle = json.load(open("/home/z/jsr/ingest/data/ui/roles-pm.json"))
jobs = bundle["jobs"]
seed_cat = {}
for t in fold:
    for e in fold[t]:
        seed_cat[e["companyKey"]] = t
impact = Counter()
for j in jobs:
    if j.get("sectorEvidence"):
        continue
    ck = j.get("companyKey") or ""
    t = seed_cat.get(ck)
    impact[t or "still_pending"] += 1
print("\npending-queue impact (rows leaving ▲ by fold list):")
for t, n in impact.most_common():
    print(f"  {t}: {n}")

OUT.write_text(json.dumps({
    "fold": {t: [e["companyKey"] for e in v] for t, v in fold.items()},
    "fold_meta": dict(fold),
    "conflicts": conflicts,
    "overlap": {k: v for k, v in overlap.items()},
    "blocked": blocked,
    "skipped_low_or_unknown": {k: v["category"] for k, v in skipped.items()},
    "impact_rows": dict(impact),
}, indent=1))
print(f"\nwrote {OUT}")
