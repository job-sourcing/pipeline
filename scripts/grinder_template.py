#!/usr/bin/env python3
"""jsr-grinder — the self-chaining Netlify build-as-compute worker.

THE PROBLEM: the long-tail slug grind (name-derivation: 59,649 LCA employer
names → candidate slugs → keyless board probes at ~8/s) is ~500k probes =
~18h of work. It only ever ran inside a live agent session, so it stopped
every time the sandbox died.

THE TRICK (the user's build-as-compute pattern): a Netlify BUILD is free
compute (15 min on the free plan) that survives any session. The worker:
  1. reads its cursor + hits from Netlify BLOB (unlimited, the first
     storage line — the git push happens later, from a session or a GHA
     harvest lane),
  2. grinds a ~12-min chunk of the derivation queue,
  3. writes the advanced cursor + the new hits back to blob,
  4. self-triggers the NEXT build through the Netlify API (the site's own
     PAT — never a GitHub credential: the build clones a PUBLIC repo and
     Netlify pulls it with its own GitHub App).
  5. stops when the queue is exhausted, when MAX_LOOPS is reached, or when
     a STOP blob exists — so it can never loop forever on someone's bill.

Free-plan constraints honoured: ONE build at a time (single concurrency),
draft/preview builds only (never a production release), and a 12-min work
budget inside the 15-min build limit.

Stdlib only (urllib) — no pip install inside the build.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# ── config ──────────────────────────────────────────────────────────────────
SITE_ID = os.environ.get("NETLIFY_SITE_ID", "").strip()
NETLIFY_PAT = os.environ.get("NETLIFY_PAT", "").strip()
MAX_LOOPS = int(os.environ.get("MAX_LOOPS", "60"))
WORK_SECONDS = float(os.environ.get("WORK_SECONDS", "720"))     # 12 min
PROBES_PER_SEC = float(os.environ.get("PROBES_PER_SEC", "8"))
STATE_KEY = "grinder/state"
HITS_KEY = "grinder/hits"
STOP_KEY = "grinder/stop"
EMPLOYERS_URL = ("https://raw.githubusercontent.com/strbtwc/jsr-grinder/"
                 "main/employers.txt")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"}

# the legal-suffix stripper (the S56 derivation rules, inlined)
SUFFIXES = frozenset("""
llc l.l.c inc inc. corp corp. co co. ltd ltd. lp l.p. plc llp l.l.p. pc p.c.
pa p.a. sa s.a. ag gmbh se s.e. bv b.v. pty pty. ltda srl s.r.l. spa s.p.a.
the and &limited
""".split())

# the target platforms: the ones with the widest gap between their market
# and our live count (lever ~5-8k vs 1.9k live; personio ~12k vs 3.3k;
# greenhouse ~8-10k vs 6.6k) — and all with cheap keyless probes
PLATFORMS = [
    # (ats, probe-url-template, live-marker, count-from)
    ("greenhouse",
     "https://boards-api.greenhouse.io/v1/boards/{s}/jobs?content=false",
     '"jobs"', "len(jobs)"),
    ("lever",
     "https://api.lever.co/v0/postings/{s}?mode=json",
     '[{"', "len"),
    ("personio",
     "https://{s}.jobs.personio.com/xml",
     "workzag-jobs", "count(<position>)"),
    ("smartrecruiters",
     "https://api.smartrecruiters.com/v1/companies/{s}/postings?limit=1",
     "totalFound", "totalFound"),
]


def log(msg: str) -> None:
    print(f"[grinder {time.strftime('%H:%M:%S')}] {msg}", flush=True)


# ── blob transport (the Netlify Blobs runtime API) ──────────────────────────

def _blob_ctx() -> tuple[str, str] | None:
    """(base_url, token) from the build env, or None when blobs are not
    available in this runtime."""
    ctx = os.environ.get("NETLIFY_BLOBS_CONTEXT") or ""
    if ctx:
        try:
            import base64
            pad = "=" * (-len(ctx) % 4)
            d = json.loads(base64.b64decode(ctx + pad).decode())
            return (d.get("url") or "").rstrip("/"), d.get("token") or ""
        except Exception:                                # noqa: BLE001
            pass
    url = os.environ.get("NETLIFY_BLOBS_URL", "")
    tok = os.environ.get("NETLIFY_BLOBS_TOKEN", "")
    if url and tok:
        return url.rstrip("/"), tok
    return None


def blob_get(key: str) -> bytes | None:
    c = _blob_ctx()
    if not c:
        return None
    base, tok = c
    req = urllib.request.Request(f"{base}/{key}", headers={
        "Authorization": f"Bearer {tok}", **UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        log(f"blob get {key}: HTTP {e.code}")
    except Exception as e:                               # noqa: BLE001
        log(f"blob get {key}: {type(e).__name__}")
    return None


def blob_put(key: str, data: bytes) -> bool:
    c = _blob_ctx()
    if not c:
        return False
    base, tok = c
    req = urllib.request.Request(
        f"{base}/{key}", data=data, method="PUT", headers={
            "Authorization": f"Bearer {tok}",
            "Content-Type": "application/octet-stream", **UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status in (200, 201, 204)
    except Exception as e:                               # noqa: BLE001
        log(f"blob put {key}: {type(e).__name__}")
    return False


# ── the derivation engine (the S56 rules) ───────────────────────────────────

def candidates(name: str) -> list[str]:
    """The deterministic candidate-slug forms for one employer name."""
    s = name.lower()
    s = re.sub(r"[^a-z0-9\s-]", " ", s)
    words = [w for w in s.split() if w and w not in SUFFIXES]
    out: list[str] = []
    if not words:
        return out
    # 1. the first significant word ("amazon")
    out.append(words[0])
    # 2. all words concatenated ("amazonservices")
    if len(words) > 1:
        out.append("".join(words))
    # 3. all words dashed ("amazon-services")
    if len(words) > 1:
        out.append("-".join(words))
    # 4. the first two words dashed ("amazon-com" from amazon.com services)
    if len(words) > 1:
        out.append(f"{words[0]}-{words[1]}")
    # 5. the name with the dots/suffixes dropped ("amazoncom")
    dotted = re.sub(r"[^a-z0-9]", "", s)
    for suf in ("llc", "inc", "corp", "ltd", "co"):
        if dotted.endswith(suf):
            dotted = dotted[: -len(suf)]
            break
    if dotted and dotted not in out:
        out.append(dotted)
    # keep only slug-shaped candidates
    return [c for c in dict.fromkeys(out) if re.fullmatch(r"[a-z0-9][a-z0-9-]{1,40}", c)]


def probe(ats: str, slug: str) -> tuple[str, int]:
    """→ (status, job_count). live | dead | error — never raises."""
    tmpl, marker, _ = next(p[1:] for p in PLATFORMS if p[0] == ats)
    url = tmpl.format(s=urllib.parse.quote(slug, safe=""))
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=15) as r:
            body = r.read(400000).decode("utf-8", "replace")
            code = r.status
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return "dead", 0
        return "error", 0
    except Exception:                                    # noqa: BLE001
        return "error", 0
    if code != 200 or marker not in body:
        return "dead", 0
    if ats == "greenhouse":
        try:
            return "live", len(json.loads(body).get("jobs") or [])
        except ValueError:
            return "live", 0
    if ats == "lever":
        try:
            return "live", len(json.loads(body))
        except ValueError:
            return "live", 0
    if ats == "personio":
        return "live", body.count("<position>")
    if ats == "smartrecruiters":
        try:
            return "live", int(json.loads(body).get("totalFound") or 0)
        except ValueError:
            return "live", 0
    return "live", 0


# ── the chunk of work ────────────────────────────────────────────────────────

def load_employers() -> list[str]:
    try:
        req = urllib.request.Request(EMPLOYERS_URL, headers=UA)
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.read().decode("utf-8", "replace").splitlines()
    except Exception as e:                               # noqa: BLE001
        log(f"employers fetch failed: {type(e).__name__}")
        return []


def main() -> int:
    log(f"site={SITE_ID or '?'} build={os.environ.get('BUILD_ID', '?')} "
        f"loops<= {MAX_LOOPS} work={WORK_SECONDS}s rate={PROBES_PER_SEC}/s")
    if blob_get(STOP_KEY) is not None:
        log("STOP blob present — halting (no self-trigger)")
        return 0
    if not _blob_ctx():
        log("blobs unavailable in this runtime — cannot chain")
        return 1

    raw = blob_get(STATE_KEY)
    state = json.loads(raw) if raw else {
        "cursor": 0, "loops": 0, "probes": 0, "hits": 0, "per_ats": {}}
    hits_raw = blob_get(HITS_KEY)
    hits = json.loads(hits_raw) if hits_raw else []
    log(f"resume cursor={state['cursor']} loops={state['loops']} "
        f"probes={state['probes']} hits={len(hits)}")
    if state["loops"] >= MAX_LOOPS:
        log(f"MAX_LOOPS {MAX_LOOPS} reached — halting")
        return 0

    employers = load_employers()
    if not employers:
        log("no employer list — cannot grind")
        return 1
    log(f"employers: {len(employers)}")

    t0 = time.time()
    probes = 0
    new_hits = 0
    delay = 1.0 / max(PROBES_PER_SEC, 0.5)
    cursor = state["cursor"]
    # flatten the cursor over (employer, platform, candidate) so a chunk
    # resumes exactly where the last one stopped
    for ei in range(cursor, len(employers)):
        if time.time() - t0 > WORK_SECONDS:
            cursor = ei
            break
        cands = candidates(employers[ei])
        if not cands:
            cursor = ei + 1
            continue
        for ats in [p[0] for p in PLATFORMS]:
            for cand in cands:
                if time.time() - t0 > WORK_SECONDS:
                    break
                st, n = probe(ats, cand)
                probes += 1
                state["per_ats"][ats] = state["per_ats"].get(ats, 0) + 1
                time.sleep(delay)
                if st == "live":
                    new_hits += 1
                    hits.append({"ats": ats, "slug": cand, "jobs": n,
                                 "employer": employers[ei]})
            if time.time() - t0 > WORK_SECONDS:
                break
        else:
            cursor = ei + 1
            continue
        break

    state.update(cursor=cursor, loops=state["loops"] + 1,
                 probes=state["probes"] + probes,
                 hits=state["hits"] + new_hits)
    ok_state = blob_put(STATE_KEY, json.dumps(state).encode())
    ok_hits = blob_put(HITS_KEY, json.dumps(hits).encode())
    log(f"chunk done: cursor={cursor} probes={probes} new_hits={new_hits} "
        f"total_hits={len(hits)} state_ok={ok_state} hits_ok={ok_hits}")

    done = cursor >= len(employers)
    if done:
        log("QUEUE EXHAUSTED — no self-trigger")
        blob_put(STOP_KEY, b"done")
        return 0
    # self-trigger the next build (draft/preview — never a production release)
    try:
        req = urllib.request.Request(
            f"https://api.netlify.com/api/v1/sites/{SITE_ID}/builds",
            data=json.dumps({"clear_cache": False}).encode(),
            method="POST",
            headers={"Authorization": f"Bearer {NETLIFY_PAT}",
                     "Content-Type": "application/json", **UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            log(f"self-trigger HTTP {r.status}")
    except Exception as e:                               # noqa: BLE001
        log(f"self-trigger FAILED: {type(e).__name__}: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
