#!/usr/bin/env python3
"""S66: re-validate the sitemap-cracked boards with a STRICT job-URL filter
(the loose probe over-matched docs/blog/info pages) and queue the survivors
with sitemap_path + platform=sitemap-jobs."""
import json
import re
import urllib.parse
import urllib.request

REPO = "/home/z/work/jsr"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
PROXIES = ["https://jsr-edge-proxy-ariellebridget3.netlify.app/proxy",
           "https://jsr-edge-proxy-tonosuman293.netlify.app/proxy"]
_ep = [0]

def get(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        st = e.code
    except Exception:                                        # noqa: BLE001
        st = 0
    if st in (0, 403, 406, 429, 503) or st >= 500:
        p = PROXIES[_ep[0] % 2]; _ep[0] += 1
        q = p + "?u=" + urllib.parse.quote(url, safe="")
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(q, headers=UA),
                    timeout=timeout + 15) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except Exception:                                    # noqa: BLE001
            return 0, ""
    return st, ""

JOB_URL_RE = re.compile(
    r"/(job|jobs|careers?/|position|role|vacanc|opening)", re.I)
STRICT_EXCLUDE = re.compile(
    r"/(blog|news|docs?|sdk|reference|support|help|community|resources|"
    r"events?|stories|insights?|about|diversity|benefits?|how-we-hire|"
    r"interview|joining|living|tips|students?|graduates?|university|"
    r"apply/?$|talent-solution|similar-search|gcloud)", re.I)
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f-]{20,}$", re.I)


def strict_job(u: str) -> bool:
    low = u.lower()
    if STRICT_EXCLUDE.search(low):
        return False
    if low.rstrip("/").endswith(("/jobs", "/careers")):
        return False
    if not JOB_URL_RE.search(low):
        return False
    tail = low.rstrip("/").split("/")[-1]
    if len(tail) < 6:
        return False
    if UUID_RE.match(tail):
        return True
    return bool("-" in tail or tail.isdigit() or len(tail) >= 10)


def main():
    cracked = json.load(open("/tmp/s66_sitemap_cracked.json"))
    q = json.load(open(REPO + "/ingest/data/tech_directory/adapter_queue.json"))
    boards = q["boards"]
    queued = 0
    stats = []
    for name, v in sorted(cracked.items(),
                          key=lambda x: -x[1]["job_urls"]):
        probe = v.get("probe", {})
        best_path = None
        for path, info in probe.items():
            if info.get("job_urls", 0) >= 5:
                best_path = path
                break
        if not best_path:
            continue
        b = boards.get(name)
        if not b:
            continue
        root = re.match(r"(https?://[^/]+)",
                        (b.get("url") or "").split("/careers")[0]).group(1)
        st, body = get(root + best_path)
        locs = re.findall(r"<loc>\s*([^<]+)</loc>", body or "")
        if "<sitemapindex" in (body or ""):
            for ch in [u for u in locs if u.endswith(".xml")][:3]:
                st2, b2 = get(ch)
                if st2 == 200 and b2:
                    locs += re.findall(r"<loc>\s*([^<]+)</loc>", b2)
        strict = [u for u in locs if strict_job(u)]
        stats.append((name, v["job_urls"], len(strict)))
        if len(strict) >= 5:
            b["platform"] = "sitemap-jobs"
            b["sitemap_path"] = best_path
            b["adapter"] = "FETCHERS:sitemap-jobs"
            b["queue_note"] = (
                f"[S66] sitemap-jobs generic adapter: {best_path} "
                f"carries {len(strict)} strict job urls (of {len(locs)})")
            queued += 1
    json.dump(q, open(REPO + "/ingest/data/tech_directory/adapter_queue.json",
                      "w"), indent=1)
    print(f"[queue] sitemap-jobs queued: {queued}")
    print("[reval] name loose -> strict:")
    for name, loose, strict in stats:
        mark = " QUEUED" if strict >= 5 else " dropped"
        print(f"  {name}: {loose} -> {strict}{mark}")


if __name__ == "__main__":
    main()
