#!/usr/bin/env python3
"""S40: build the pending-queue triage extract.

The ▲ pending queue: 2,556 rows / 1,749 companies (51% of the 5,026
production envelope). This script pre-digests them into compact
per-company cluster records for the sub-agent triage waves:

  - slice-midtail.csv   companies with 2-4 pending rows (company calls)
  - slice-tail-1.csv    1-row companies A-M
  - slice-tail-2.csv    1-row companies N-Z + digits
  - slice-bankreview.csv  the 147 bank_review + 12 payer_review rows
                         with JD digests (per-row adjudication)

Each record: companyKey, company, n_rows, sample titles, loc sample,
source mix, jd coverage. The agents classify: TECH / STAFFING /
BANK / PAYER / INDUSTRIAL / PHYSICAL / HEALTH-PROVIDER / GOV /
UNKNOWN with a one-line reason. Company-level calls must survive the
re-sweep (they fold into company_seeds, not jd rules).
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

REPO = Path("/home/sync/s40/pipeline")
OUT = Path("/home/sync/s40/triage")
OUT.mkdir(parents=True, exist_ok=True)

d = json.load(open(REPO / "ingest/data/ui/roles-pm.json"))
jobs = d["jobs"]

# ── company clusters over pending rows ───────────────────────────────
clusters: dict[str, dict] = defaultdict(lambda: {
    "company": "", "rows": 0, "titles": [], "locs": set(),
    "sources": set(), "jd": 0, "reasons": set(), "descs": [],
})
for j in jobs:
    if j.get("sectorEvidence"):
        continue
    ck = j.get("companyKey") or "unknown"
    c = clusters[ck]
    c["company"] = j.get("company") or ""
    c["rows"] += 1
    if len(c["titles"]) < 4:
        c["titles"].append((j.get("title") or "")[:70])
    c["locs"].add((j.get("loc") or "")[:28])
    c["sources"].add(j["source"])
    if (j.get("descLen") or 0) >= 200:
        c["jd"] += 1
    c["reasons"].add(j.get("sectorReason") or "")
    if len(c["descs"]) < 2 and (j.get("descLen") or 0) >= 300:
        c["descs"].append((j.get("desc") or "")[:280].replace("\n", " "))

print(f"pending companies: {len(clusters)}")
mid = {k: v for k, v in clusters.items() if 2 <= v["rows"] <= 4}
tail = {k: v for k, v in clusters.items() if v["rows"] == 1}
head = {k: v for k, v in clusters.items() if v["rows"] >= 5}
print(f"head (>=5): {len(head)} | mid (2-4): {len(mid)} | tail (1): {len(tail)}")


def rec_row(ck, v):
    return {
        "companyKey": ck,
        "company": v["company"][:40],
        "n_rows": v["rows"],
        "sample_titles": " || ".join(v["titles"][:3]),
        "loc_sample": "; ".join(sorted(v["locs"])[:2]),
        "sources": ",".join(sorted(v["sources"])),
        "jd_frac": f"{v['jd']}/{v['rows']}",
        "reasons": ";".join(sorted(v["reasons"])),
        "jd_digest": (v["descs"][0][:240] if v["descs"] else ""),
    }


def write_csv(name, rows):
    if not rows:
        return 0
    with open(OUT / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return len(rows)


n1 = write_csv("slice-midtail.csv",
               [rec_row(k, v) for k, v in sorted(mid.items())])
t1 = {k: v for k, v in tail.items() if (v["company"] or k)[0].lower() < "n"}
t2 = {k: v for k, v in tail.items() if (v["company"] or k)[0].lower() >= "n"}
n2 = write_csv("slice-tail-1.csv", [rec_row(k, v) for k, v in sorted(t1.items())])
n3 = write_csv("slice-tail-2.csv", [rec_row(k, v) for k, v in sorted(t2.items())])
n4 = write_csv("slice-head.csv", [rec_row(k, v) for k, v in sorted(head.items())])

# ── bank_review / payer_review rows with JD digests ─────────────────
bank_rows = []
for j in jobs:
    if j.get("sectorReason") in ("bank_review", "payer_review"):
        bank_rows.append({
            "companyKey": j.get("companyKey"),
            "company": (j.get("company") or "")[:40],
            "title": (j.get("title") or "")[:80],
            "grade_reason": j.get("sectorReason"),
            "loc": (j.get("loc") or "")[:30],
            "source": j["source"],
            "posted": j.get("postedOn") or "",
            "jd_digest": ((j.get("desc") or "")[:700].replace("\n", " ")),
        })
n5 = write_csv("slice-bankreview.csv", bank_rows)

# ── the resume-fishing owner-call rows (S38 C3 packet) ──────────────
fish = [j for j in jobs if "3-5" in (j.get("title") or "")
        and (j.get("company") or "").lower().startswith("apex")]
n6 = write_csv("slice-resume-fishing.csv", [{
    "company": j.get("company"), "title": j.get("title"),
    "source": j["source"], "url": (j.get("url") or "")[:90],
    "loc": (j.get("loc") or "")[:30],
} for j in fish])

print(f"wrote: midtail={n1} tail1={n2} tail2={n3} head={n4} "
      f"bankreview={n5} resume-fishing={n6}")
print(f"out dir: {OUT}")
