#!/usr/bin/env python3
"""s67_fold_slug_hits.py — apply the direct ATS-slug probe hits to the
tech_directory report (status=ats_live, ats=<platform>, slug=<slug>)
and the adapter queue (platform=<ats>). The DB seeding happens via
`s61_tech_directory.py seed` (the RA16 law: recorded probe evidence
re-applies to the DB after every drain checkpoint)."""
import json
from pathlib import Path

REPO = Path("/home/z/work/jsr")
DATA = REPO / "ingest/data/tech_directory"

hits = json.load(open("/tmp/s67_ats_slug_hits.json"))
rep = json.load(open(DATA / "report.json"))
q = json.load(open(DATA / "adapter_queue.json"))
folded = 0
for name, info in hits.items():
    plat, n = info["hits"][0]
    slug = info["slug"]
    rec = rep["companies"].get(name)
    if not rec:
        rec = {"name": name, "homepage": "", "tier": 0}
        rep["companies"][name] = rec
    rec["status"] = "ats_live"
    rec["ats"] = plat
    rec["slug"] = slug
    rec["probe_evidence"] = {"ats": plat, "slug": slug, "jobs": n,
                             "at": "2027-01-01T09:20:00Z", "by": "s67-slug-probe"}
    b = q["boards"].get(name)
    if b:
        b["platform"] = plat
        b["adapter"] = f"FETCHERS:{plat}"
        b["queue_note"] = (f"[S67] FOLDED via direct slug probe: "
                           f"{plat}/{slug} ({n} jobs)")
    folded += 1
# recompute the summary
statuses = {}
ats_live = {}
for r in rep["companies"].values():
    s = r.get("status", "?")
    statuses[s] = statuses.get(s, 0) + 1
    if s == "ats_live":
        k = r.get("ats", "?")
        ats_live[k] = ats_live.get(k, 0) + 1
rep["_summary"] = {"companies": len(rep["companies"]), "statuses": statuses,
                   "ats_live": ats_live}
json.dump(rep, open(DATA / "report.json", "w"), indent=1, ensure_ascii=False)
json.dump(q, open(DATA / "adapter_queue.json", "w"), indent=1)
print(f"[fold] {folded} boards -> ats_live; statuses={statuses}")
print(f"[fold] ats_live={ats_live}")
