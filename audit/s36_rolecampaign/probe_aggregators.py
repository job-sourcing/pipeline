#!/usr/bin/env python3
"""S36 role-campaign probe: measure PM-family yield on the free
aggregators + the existing bundle. Live evidence, no credits."""
import json, re, sys, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}

def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

# PM-family title patterns (probe stage — broad; the design pins taxonomy)
PM_PAT = re.compile(r"\b(product manager|product management|product owner|group product|director of product|vp of product|product lead|principal product|associate product|technical product)\b", re.I)

out = {}

# 1. remoteok — full feed, client-side
try:
    d = get("https://remoteok.com/api")
    jobs = [j for j in d if isinstance(j, dict) and j.get("position")]
    pm = [j for j in jobs if PM_PAT.search(j.get("position","") + " " + (j.get("description") or "")[:0])]
    out["remoteok"] = {"total": len(jobs), "pm_titles": len(pm),
                       "sample": [(j.get("company"), j.get("position"), j.get("location")) for j in pm[:8]]}
except Exception as e:
    out["remoteok"] = {"error": str(e)[:120]}

# 2. jobicy — v2 search param?
try:
    d = get("https://jobicy.com/api/v2/remote-jobs?count=200&tag=product%20manager")
    jobs = d.get("jobs", [])
    out["jobicy"] = {"total": len(jobs), "tag_pm": len(jobs),
                     "sample": [(j.get("companyName"), j.get("jobTitle"), j.get("jobGeo")) for j in jobs[:6]]}
except Exception as e:
    out["jobicy"] = {"error": str(e)[:120]}

# 3. remotive — search param
try:
    d = get("https://remotive.com/api/remote-jobs?search=product%20manager&limit=100")
    jobs = d.get("jobs", [])
    pm = [j for j in jobs if PM_PAT.search(j.get("title",""))]
    out["remotive"] = {"total_returned": len(jobs), "pm_titles": len(pm),
                       "sample": [(j.get("company_name"), j.get("title"), j.get("candidate_required_location")) for j in pm[:6]]}
except Exception as e:
    out["remotive"] = {"error": str(e)[:120]}

# 4. arbeitnow — client-side
try:
    d = get("https://www.arbeitnow.com/api/job-board-api")
    jobs = d.get("data", [])
    pm = [j for j in jobs if PM_PAT.search(j.get("title",""))]
    out["arbeitnow"] = {"total": len(jobs), "pm_titles": len(pm),
                        "sample": [(j.get("company_name"), j.get("title"), j.get("location")) for j in pm[:5]]}
except Exception as e:
    out["arbeitnow"] = {"error": str(e)[:120]}

# 5. existing bundle PM yield
try:
    b = json.load(open("/home/z/my-project/public/data/jobs.json"))
    jobs = b.get("jobs", [])
    pm = [j for j in jobs if PM_PAT.search(j.get("title",""))]
    out["bundle"] = {"total": len(jobs), "pm_titles": len(pm),
                     "companies": sorted({j.get("companyKey","?") for j in pm})[:20]}
except Exception as e:
    out["bundle"] = {"error": str(e)[:120]}

print(json.dumps(out, indent=1, default=str))
