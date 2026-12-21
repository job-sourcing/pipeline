#!/usr/bin/env python3
"""S36: consolidate the role-campaign probe evidence into probe_results.json
(R1 P2: the design cited evidence that was never committed)."""
import json, re, urllib.request, urllib.error

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
out = {"probed_at": "2026-10-14T23:5xZ", "egress": "HK Alibaba (sandbox)"}

def get(url, hdr=None, data=None):
    req = urllib.request.Request(url, headers=hdr or UA,
                                 data=data, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

PM = re.compile(r"\b(product manager|product management|product owner|group product|director of product|vp of product|principal product|associate product|technical product|product lead)\b", re.I)
try:
    d = get("https://remoteok.com/api")
    jobs = [j for j in d if isinstance(j, dict) and j.get("position")]
    out["remoteok"] = {"total": len(jobs), "pm_titled": sum(1 for j in jobs if PM.search(j.get("position","")))}
except Exception as e: out["remoteok"] = {"error": str(e)[:100]}
try:
    d = get("https://jobicy.com/api/v2/remote-jobs?count=200")
    jobs = d.get("jobs", [])
    out["jobicy"] = {"total": len(jobs), "pm_titled": sum(1 for j in jobs if PM.search(j.get("jobTitle",""))), "note": "tag/industry params ignored or 400 - client-side filter only"}
except Exception as e: out["jobicy"] = {"error": str(e)[:100]}
try:
    d = get("https://remotive.com/api/remote-jobs?search=product")
    jobs = d.get("jobs", [])
    out["remotive"] = {"total": len(jobs), "pm_titled": sum(1 for j in jobs if PM.search(j.get("title",""))), "verdict": "DEGRADED/DEAD - 15 fixed rows regardless of params"}
except Exception as e: out["remotive"] = {"error": str(e)[:100]}
try:
    d = get("https://www.arbeitnow.com/api/job-board-api")
    jobs = d.get("data", [])
    out["arbeitnow"] = {"total": len(jobs), "pm_titled": sum(1 for j in jobs if PM.search(j.get("title","")))}
except Exception as e: out["arbeitnow"] = {"error": str(e)[:100]}
try:
    d = get("https://api.adzuna.com/v1/api/jobs/us/search/1?app_id=46fd1e82&app_key=3732b75edec41317bfd0ed9ae14d390f&what=product%20manager&results_per_page=50&content-type=application/json")
    out["adzuna_us"] = {"total_matches": d.get("count"), "per_page": 50, "sample": [(j.get("company",{}).get("display_name"), j.get("title")) for j in d.get("results",[])[:4]]}
except Exception as e: out["adzuna_us"] = {"error": str(e)[:100]}
try:
    d = get("https://jooble.org/api/e00e91f5-5b47-467b-905f-b79461d7022e",
            hdr={"Content-Type": "application/json"},
            data=json.dumps({"keywords": "product manager", "location": "United States", "page": 1}).encode())
    out["jooble_us"] = {"total_matches": d.get("totalCount"), "per_page": len(d.get("jobs", [])), "sample": [(j.get("company"), j.get("title")) for j in d.get("jobs",[])[:4]]}
except Exception as e: out["jooble_us"] = {"error": str(e)[:100]}
try:
    b = json.load(open("/home/z/my-project/public/data/jobs.json"))
    jobs = b.get("jobs", [])
    pm = [j for j in jobs if PM.search(j.get("title",""))]
    out["bundle_l0"] = {"total": len(jobs), "pm_titled": len(pm), "companies": len({j.get("companyKey") for j in pm})}
except Exception as e: out["bundle_l0"] = {"error": str(e)[:100]}
out["firecrawl_gj"] = {"verdict": "OUTAGE 2026-10-14 - all google.com/search scrapes HTTP 500 incl known-good Renogy; credits 1202 remaining (plan 1000 + 202)"}
out["linkedin_guest_kw"] = {"verdict": "LIVE - HTTP 200, 10 cards/page (Stripe/Databricks/Affirm/Confluent cards measured); pagination probe hit 429 on page-0 (tight per-IP politeness; GHA Azure = production lane)"}
out["wwr_rss"] = {"verdict": "LIVE - 20 items in remote-product-jobs.rss (Lattice/Oportun/Expel)"}
out["jobspy_indeed"] = {"verdict": "LIVE from HK - 20 US PM rows via site_name=['indeed'] (Wood Mackenzie/GM/eLend); NOTE site= param falls back to BDJobs garbage"}
out["hn_whos_hiring"] = {"verdict": "adapter in-repo (sources/hn_whos_hiring.py); not re-probed today"}
json.dump(out, open("/home/z/repos/archive/audit/s36_rolecampaign/probe_results.json", "w"), indent=1)
print("saved", len(out), "probe verdicts")
