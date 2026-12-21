# S30 / Task 3 — Netlify compute-as-build LEG-1: end-to-end experiment report

**Date:** 2026-10-11 (00:09–00:24 UTC) · **Agent:** netlify-leg1-builder (sub-agent 3, session S30)
**Mission:** minimal end-to-end zip-build experiment per `audit/s30_netlify_compute_plan.md` §3 — payload → remote build on Netlify infra → 0-credit branch deploy → harvest results from HK.
**Nothing under `ingest/` was modified.** All new files: `scripts/s30_netlify_leg1_*` + `audit/s30_netlify_leg1_*`.

---

## 1. VERDICT: **WORKS**

The plan's §2.2 primary path — **`POST /api/v1/sites/{site_id}/builds` with a raw source-zip body + `?branch=<non-main>`** — runs a real remote build on Git-less, API-created free-tier fleet sites, lands a **`context: "branch-deploy"` (0 credits)**, publishes results to the branch deploy URL, harvestable from HK with plain HTTPS (no auth needed). All five plan-§3 exit criteria met (see §5). One caveat discovered: **queue latency on shared accounts is minutes-scale** (see §7).

---

## 2. Exact API sequence (reproducible, tokens redacted)

Key loading discipline (never echoed):

```bash
KEY1=$(awk 'NR==5{print $1}' /home/z/research/ingest/.netlify_fleet_keys)   # key idx 1 → @cafesoleil319
SITE1=43b83851-4eed-46b9-8596-16b0cc70f592                                  # js-fleet-01 (from GET /sites)
```

### 2.1 Site discovery (read-only)

```bash
curl -sS -H "Authorization: Bearer $KEY1" \
  "https://api.netlify.com/api/v1/sites?filter=all"        # HTTP 200, array of site records
```
Response shape (trimmed): `{"id": "43b83851-…", "name": "js-fleet-01", "state": "current", "account_id": "69ae1ab836f88fde72351c78", "account_slug": "cafesoleil319", "default_branch": null, "build_settings": {}, …}`
→ `default_branch: null` confirms Git-less; build lane check `GET /sites/{id}/builds` → `[]` (idle).

### 2.2 Trigger (the money call)

```bash
curl -sS -X POST \
  "https://api.netlify.com/api/v1/sites/$SITE1/builds?branch=leg1&title=s30-netlify-leg1-task3" \
  -H "Authorization: Bearer $KEY1" -H "Content-Type: application/zip" \
  --data-binary @/tmp/leg1.zip
```
- **Request:** raw zip bytes (3,967 B; NOT multipart/form-data — raw body works, as plan P6/swagger said).
- **Response `HTTP 200`:**
  `{"id": "6acad3b6ad3673b9749cabd8", "deploy_id": "6acad3b6ad3673b9749cabda", "sha": null, "done": false, "error": null, "created_at": "2026-10-11T00:09:26.388Z", "deploy_state": "new", "deploy_pending_review_reason": "", "strict_contributor_verification_failure": false}`
- Rate-limit headers on every call: `x-ratelimit-limit: 500`, `x-ratelimit-remaining: 496`.

### 2.3 Context guard (ran 1 s after trigger — CRITICAL)

```bash
curl -sS -H "Authorization: Bearer $KEY1" "https://api.netlify.com/api/v1/deploys/$DEPLOY_ID"
```
Response (trimmed): `{"id": "6acad3b6ad3673b9749cabda", "state": "new", "context": "branch-deploy", "branch": "leg1", "title": "s30-netlify-leg1-task3", "deploy_source": "api", "build_id": "6acad3b6ad3673b9749cabd8", "has_source_zip": true, …}`
→ **context = `branch-deploy`** (0-credit class). If it had said `production`, the driver would immediately `POST /deploys/{id}/cancel` and stop (hard rule; never needed — guard re-asserted every poll too).

### 2.4 Poll to completion

`GET /api/v1/builds/{build_id}` and `GET /api/v1/deploys/{deploy_id}` every 6 s:

| t (UTC) | event |
|---|---|
| 00:09:26 | build created (queued: shared-account 1-build lane busy with foreign automation builds) |
| 00:22:57 | deploy `state: new → building` (queue drained after ~13.5 min) |
| 00:23:11 | deploy `state: ready` — **actual build+deploy compute ≈ 14 s** (`deploy_time: 9`) |

### 2.5 Harvest (no auth — public branch-deploy URL)

```bash
curl -sS "https://leg1--js-fleet-01.netlify.app/results.json" \
  -o /home/z/research/audit/s30_netlify_leg1_results.json   # HTTP 200, 11,917 B, 0.62 s from HK
```
Deploy record fields used: `deploy_ssl_url: "https://leg1--js-fleet-01.netlify.app"` (branch URL); `ssl_url` is the production-context site root — untouched (404). Blobs REST fallback (`GET /api/v1/blobs/{site_id}/site:compute-results`) not needed — store still `{"blobs":[],"directories":[]}`.

### 2.6 Total API consumption
~40 requests incl. polling — trivial vs 500/min. 1 build, 1 deploy (limit 3/min).

---

## 3. The payload (what ran on Netlify US egress)

`/tmp/leg1.zip` = `netlify.toml` + `probe.cjs` + `manifest.json` + `out/index.html` (persisted as `scripts/s30_netlify_leg1_{netlify.toml,probe.cjs,manifest.json,index.html}`).

- `netlify.toml`: `command = "node probe.cjs"`, `publish = "out"`, `NODE_VERSION = "20"`.
- `probe.cjs` (CommonJS, **zero npm deps** — global fetch on Node 20): reads manifest, 12 s/fetch timeout, concurrency 5, Chrome UA, records status/final_url/bytes/content-type/ms/first-200-chars, **prints ONE line per event** (never one huge stdout write), writes `/tmp/leg1-results/results.json` + copies `results.json` into publish dir (belt and braces), 600 s self-kill writes partials.
- `manifest.json`: 20 URLs — the 7 fixed by the brief (ipify witness, a123 join_us, ZaiLab SmartRecruiters, polestar teamtailor jobs.json, miniso iCIMS, midea trakstar, PSI Paycom career-page) + 13 from `ats:` boards in `ingest/data/board_watch/config.json` (workday `|` specs skipped): greenhouse:anthropic, greenhouse:shein, lever:binance, lever:nio-usa, ashby:openai, workable:1more, teamtailor:cainiao, breezy:bitdeer, jazzhr:sanhua, paylocity:d527…, adp:0fad…, rippling:webull, radancy:jobs.lenovo.com.

### 3.1 Build-log evidence

Build logs are UI-only (`GET /api/v1/builds/{id}/log` → 404, as plan risk 9 predicted), so the worker's own JSON is the log. Worker stdout format (one line each, ~22 lines total):
`[start] s30-netlify-leg1 node=v20.20.2 targets=20 concurrency=5` → `[i/20] <label> status=200 bytes=N ms=M` → `[witness] {"ip":"77.113.76.211"}` → `[out] wrote out/results.json bytes=11917` → `[done] attempted=20 ok200=20 wall_ms=…`.

In-build env capture (from Netlify build env — proves it ran on their infra):
`{"node": "v20.20.2", "site_name": "js-fleet-01", "deploy_id": "6acad3b6ad3673b9749cabda", "build_id": "6acad3b6ad3673b9749cabd8", "branch": "leg1", "context": "branch-deploy"}`

### 3.2 Egress witness (US egress PROVEN)

`api.ipify.org` from inside the build → `{"ip":"77.113.76.211"}` → ipinfo: **hostname `ec2-77-113-76-211.us-east-2.compute.amazonaws.com`, AWS AS16509, Columbus, Ohio, us-east-2** — same region family as the fleet functions (cmh) but a different IP from the functions lane (18.222.150.62 in 2-a's probe). The compute-as-build lane has its own AWS egress.

### 3.3 Probe results (20/20 HTTP 200 from Netlify US)

Every URL returned 200, including the heavy classes: paycom career-page (197 KB HTML), iCIMS miniso, trakstar, radancy lenovo, adp requisitions JSON, ashby openai (13.6 MB). Full per-URL detail: `audit/s30_netlify_leg1_results.json`. Honest caveat: **all 20 were also 200 from the HK sandbox baseline** (`audit/s30_netlify_leg1_hk_baseline.json`, 20/20, 5.4 s wall) — this run proves the *mechanism*, not an HK-unblock delta (a123/miniso are not HK-blocked today, consistent with plan P11). Leg-2 must route **live-verified HK-blocked targets only**.

---

## 4. Deploy context + credit evidence (credits spent: **0**)

1. Deploy record: `context: "branch-deploy"`, `deploy_source: "api"`, `has_source_zip: true`, `build_id` non-null, `branch: "leg1"`, `title: "s30-netlify-leg1-task3"` — branch deploys are the **0-credit** class (plan §2.4); only `production` costs 15 cr.
2. **Production context untouched:** `https://js-fleet-01.netlify.app/` and `/results.json` → 404 before and after (the branch deploy lives only at `leg1--js-fleet-01.netlify.app`).
3. Site deploy list after the run: exactly 2 deploys — my `branch-deploy` + the Sept 29 `deploy-preview` CLI draft. No new production deploy, ever.
4. `GET /api/v1/accounts/69ae1ab836f88fde72351c78/audit` → `[]` (empty — no deploy/build events billed; free-account audit API exposes nothing, so the context field + untouched prod URL is the evidence of record).
5. Build minutes: unmetered (free tier); actual compute ≈ 14 s.

---

## 5. Plan §3 exit criteria — all five PASS

| # | Criterion | Evidence |
|---|---|---|
| a | `context=branch-deploy`, `deploy_source≠cli`, `build_id` non-null | §2.3/§2.4 deploy record |
| b | result harvested from HK | §2.5, 11,917 B via plain HTTPS |
| c | egress witness = AWS US IP | §3.2, ec2 us-east-2 Ohio |
| d | no production-deploy credit event | §4 |
| e | 0 changes under `ingest/` / fleet script | only `scripts/s30_netlify_leg1_*` + `audit/s30_netlify_leg1_*` written |

Bonus: a **foreign, pre-existing "s30-leg1" zip-build on js-fleet-00** (someone else following the same plan, created 23:57 UTC) also finished `ready / branch-deploy / deploy_time=9` during my run — independent replication of the mechanism on a different shared account.

---

## 6. What actually took time: **queue latency, not compute**

- Trigger → building: **13.5 min** (00:09:26 → 00:22:57). The shared account's single build lane was occupied by foreign automations (observed live: `aigc-watchdog-d` `state:building` from 00:01, `aigc-lane-mesh-meshy2` queued at 00:06 — **they use the same zip-build API pattern**, `deploy_source:"api"`, `context:"branch-deploy"`).
- Building → ready: **14 s** for 20 fetches (the work itself is nearly free; even 3,000 fetches ≈ 5–10 min inside the 15-min cap).
- The js-fleet-00 foreign build queued ~16 min for the same reason.
- Implication (leg-2 doctrine): trigger-and-walk-away; poll at 30–60 s; treat 20-min queue as normal on busy shared accounts; fail over to another fleet key only after ~25 min; **stagger the 6 sites by ≥5 min** so one shared account's lane never sees two of our builds queued behind each other.

---

## 7. Leg-2 scale-out recipe (6 sites × probe workloads + harvesting loop)

**Artifacts to build (1 day):** `tools/netlify_compute/` per plan §2 — `make_zip.py` (manifest → zip), `trigger.py` (this driver, generalized), `harvest.py`, `runs.py` registry. Reuse leg-1 payload verbatim as the template.

1. **Manifest-in-zip payload** (plan §2.2): same skeleton as `probe.cjs` but parameterized: reads `manifest.json` `{targets: [{label, url, method, headers, expect}], run_id, self_kill_s}`. Keep zero-dep CommonJS (no `npm install` → 14-s builds). Concurrency 16, 12 s timeout, per-line stdout, 12-min self-kill for full runs.
2. **Routing rule (plan §2.1):** only **live-verified HK-blocked or Azure-blocked** boards (re-probe from HK same day first — P11 discipline; my 20/20-from-HK baseline shows why). Include `api.ipify.org` witness as target #1 in every manifest.
3. **Trigger loop (6 sites):** for `n in 0..5`: key = fleet key line `4+n`, site = `js-fleet-0n`; `POST /sites/{id}/builds?branch=probe&title=<run_id>`; record `{run_id, site, build_id, deploy_id}` to a runs registry JSON on disk. **Stagger ≥5 min between triggers** (lane contention §6). One in-flight build per site, ever.
4. **Guard at trigger + every poll** (non-negotiable): deploy `context` must be `branch-deploy`/`deploy-preview`; if `production` → `POST /deploys/{id}/cancel` + kill the cron + audit.
5. **Polling/harvesting loop:** single background python (via `scripts/_bg_launch.py`), 30–60 s interval per pending run, 25-min timeout → failover marks run `lane-busy` (retry next site, never re-queue same site). On `ready`: fetch `https://<branch>--js-fleet-0n.netlify.app/results.json` (no auth) → append to `audit/netlify_runs/`; verify `counts` + witness IP is AWS us-east-2; on `error`: record deploy state + retry once with next key.
6. **Results via deploy URL, not Blobs** (leg-1 lesson): publish-dir `results.json` is simpler, public, zero-auth, and survives as long as the deploy does. Keep Blobs (`site:compute-results`) as the **archive** path only if we later need >1 result per branch: write from build via `@netlify/blobs` (needs `npm i` — fine), keys `run/<utc-ts>-<label>.json` + `status/<run>.json` per plan §2.3. Rotation: each run overwrites `results.json` on its own branch (use `branch=probe-<run_id>` to keep distinct deploy URLs).
7. **GHA wiring** (S12 doctrine — never a local daemon): hourly cron workflow in the public repo → 1–2 sites staggered → commit harvested JSONs back via the existing ingest watch chain (or write to blobs for pickup). Keep ≤3 builds/day/site until a week of clean `context=branch-deploy` audits.
8. **Budget envelope** (plan §2.4): 12-min self-kill, ≤3,000 fetches/build, 24 builds/day/site ceiling, 0 credits enforced by the context guard.

---

## 8. Deviations / notes for the record

- **Site: js-fleet-01 (key idx 1), not js-fleet-00 (plan §3 default).** js-fleet-00's lane already had a foreign in-flight "s30-leg1" build queued 12+ min at mission start; plan §2.5 doctrine ("queued >5 min → next key") applied. All fleet discipline maintained (`js-fleet-*` only, branch≠main, never `--prod`).
- `POST /builds` accepted `Content-Type: application/zip` raw body; no fallbacks (build_hooks / git-connect) were needed.
- Build logs are not API-readable (404) — in-build stdout → results.json is the log substitute (plan risk 9 confirmed).
- Fleet key health unchanged (no key usage issues; ~40 API calls total).

**Artifacts:** `scripts/s30_netlify_leg1_{netlify.toml,probe.cjs,manifest.json,index.html,trigger.py}` (driver: `python3 scripts/s30_netlify_leg1_trigger.py --key-line 5 --site <id> --zip /tmp/leg1.zip --branch leg1`), `audit/s30_netlify_leg1_{results.json,hk_baseline.json,driver.log,deploy_record.json,report.md}`.
