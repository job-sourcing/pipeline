# S30 / Task 2-a — Netlify compute-as-build: assessment + concrete design

**Date:** 2026-10-10 · **Agent:** netlify-compute-assessor (sub-agent 2-a, session S30)
**Scope:** design only — no ingest/pipeline/fleet files modified, nothing created/modified/deleted on Netlify. All probes read-only (GET /sites, /deploys, /builds-list, /blobs list, worker GET, one `op:"ip"` invoke, key sweep). Keys referenced **by file path only** (`ingest/.netlify_fleet_keys` — PRIVATE, mirror-scrubbed).
**Sources:** live API probes (below) + `scripts/s21_netlify_fleet.mjs` + `tools/agent-fetch-kit/` (SKILL.md, decision-matrix, netlify eval) + `audit/findings-fetchkit.md` §5 + `.agents/kb/distillations-s19-s23.md` §24 + the user's netlify-free-tier-maxxing facts (credit rules, budgets).

---

## 0. Empirical findings from today's read-only probes (2026-10-10 ~22:35 UTC)

| # | Finding | Evidence |
|---|---|---|
| P1 | **api.netlify.com is reachable from the HK sandbox** (no WAF today) | every API call 200/401-class, none 403 |
| P2 | **All 6 fleet sites exist, `state=current`, alive** — but only via **per-deploy URLs** | GET `https://<deployId>--js-fleet-<n>.netlify.app/fleet` → `{"ok":true,"worker":"js-fleet v1"}` for 00–05 (site 0's registry `url` field is recorded in the site-level form = 404; its per-deploy form works) |
| P3 | Worker US egress still live | `op:"ip"` → `18.222.150.62` (AWS us-east-2 Ohio) |
| P4 | **Fleet sites are NOT Git-connected, no build command, no plugins** | site records: `build_settings.repo_id` absent, `build_cmd=null`; created via `POST /sites` 2026-09-29 |
| P5 | **CLI draft deploys do NOT run remote builds** (correction to the brief) | deploy records: `deploy_source="cli"`, **`build_id=null`**, `plugin_state="none"`, `context="deploy-preview"`, `GET /sites/{id}/builds → []`, `deploy_time=7`s. Consistent with the S21 fleet-script comment "build+bundling on THIS machine". CLI drafts are *file-upload* deploys → "API deploys skip the build process" applies to them too. The only CLI "build" is `--build` = **local** `netlify build`. |
| P6 | **The remote-build API exists and takes a source zip** (OpenAPI swagger, fetched from `raw.githubusercontent.com/netlify/open-api/master/swagger.yml`) | `POST /api/v1/sites/{site_id}/builds` — query `branch` ("…doesn't match the main branch → it is a branch deploy"), formData/raw-body **`zip`: "A zip file containing the site files to build"** (Content-Type `application/zip`, raw body). Deploy model carries `has_source_zip`, `build_id`, `plugin_state`, `function_schedules`. |
| P7 | **Blobs REST read/list works from HK with a fleet PAT** | `GET /api/v1/blobs/{site_id}/site:compute-results` → `200 {"blobs":[],"directories":[]}` (same for `site:scraper-results`); value reads via `GET …/site:{store}/{key}` already proven by `ingest/jobsearch/transport.py` + kit evals. Deploy record: `blobs_region="us-east-2"`, `functions_region="cmh"`. |
| P8 | **API rate limit = 500 req/window** | response headers `x-ratelimit-limit: 500`, `x-ratelimit-remaining: 494`, `x-ratelimit-reset` (short window; matches the documented 500/min). |
| P9 | **Key health: 90 keys, 83 reachable, 7 dead** | `node scripts/s21_netlify_fleet.mjs sweep` (read-only `/accounts` per key) — same 83 as S21 |
| P10 | **The shared accounts already carry Git-connected foreign sites** (6/6/6/1/1/3 on keys 0–5) → the Netlify GitHub App is already authorized on those accounts; our sites are the API-created exceptions | `/sites?filter=all` counts (names not recorded) |
| P11 | a123systems.com CN-WAF-403 is **stale** — currently `HTTP 200` (214 KB) from HK | live curl of `/join_us.html` today; re-triage before routing that workload |

---

## 1. Fleet inventory

| Item | Value |
|---|---|
| Key pool | **90 `nfp_` PATs** in `ingest/.netlify_fleet_keys` (git-is-disk, mirror-scrubbed); **83 live** (P9). Keys are **shared** with other automations — each account also hosts 4–15 foreign sites (namespace discipline: only ever touch `js-fleet-*`). |
| Deployed fleet sites | **6**: `js-fleet-00` … `js-fleet-05`, one per key 0–5, on accounts `@dollartree1994, @cafesoleil319, @dennysanpablo, @zmfile09, @zm.gologin.01, @kasulty` |
| Site IDs / URLs | registry: `ingest/data/ats_seed/s21_fleet/sites.json` (siteId + deployId per site). **Only per-deploy URLs work**: `https://<deployId>--js-fleet-<n>.netlify.app/fleet` (P2). |
| Git-connected? | **No** (P4) — all created via `POST /sites`, `deploy_source="cli"`, no repo, no build command, no plugins |
| Runtime | Netlify **Functions v2** (Node, worker = single `fleet.mjs`, `config.path='/fleet'`), region **`cmh`** (AWS us-east-2 Ohio; 6 distinct Ohio IPs measured in S21). **Blobs** region `us-east-2`. Sync functions are **30s-hard-killed on draft deploys** (fleet-script header; kb §24.1). |
| Credit pool | 300 cr/mo per free account (per S21/fleet header); draft deploys 0 cr (context `deploy-preview`, P5) |
| Status | idle, intact, healthy (P2/P3/P9). The old REST-zip function path is a dead end (kb §24.1) — irrelevant now. |

---

## 2. Recommended compute-as-build design

### 2.0 One correction that reshapes the design (important)

The brief says "CLI draft deploys DO run builds." **Empirically false for remote builds** (P5): the CLI draft deploy is an upload-only deploy (`build_id=null`, no `/builds` records, `plugin_state="none"`); its optional `--build` flag runs the build **locally on the trigger machine**. The S21 fleet itself documented this ("build+bundling on THIS machine"). So the free remote compute is **not** reachable by "cron → CLI draft" alone. What IS reachable, per the OpenAPI spec (P6):

- **`POST /api/v1/sites/{site_id}/builds` with a raw source-zip body** (`Content-Type: application/zip`, query `branch=<non-main>&title=…`) → Netlify's build infra downloads nothing, unpacks the zip, **runs the build (netlify.toml command) on their US/AWS machines**, minutes unmetered, and the deploy lands as a **branch deploy = 0 credits** (per the branch-param semantics + the user's credit rules). This works for our **Git-less API-created sites** — no GitHub App, no repo, no UI login.
- Fallback remote-build path if zip-builds turn out restricted: **Git-connected branch deploys** (accounts already have the GitHub App authorized, P10; `build_hooks` API exists: `POST /sites/{id}/build_hooks` with `{title, branch}`; hook POST `?branch=…` triggers a remote build; branch deploys need "branch deploys: all" enabled once via `PUT /sites/{id}`).

This also retro-explains the "dead Netlify queue" (findings-fetchkit §5): the scraper site's job queue is drained by a **build plugin on the next preview deploy** — deploys stopped happening, so jobs stayed `pending`. Compute-as-build isn't a hack around Netlify; it's the platform's own plugin model.

### 2.1 Which workloads run on Netlify builds

| Workload | Verdict | Why |
|---|---|---|
| **HK-blocked board probes (US egress)** | ✅ **core fit** | S29-proven class (iCIMS 405-from-HK → 200-from-Ohio, kb §24.2). A build = one 10–12-min container, ~3,000 fetches. |
| **Census live-probe sweeps** (S29's 2,676-req rounds) | ✅ core fit | exactly 1 build per round; manifest in, JSON out; no 30s function kill, no per-invocation orchestration |
| **Detail-page enrichment (a123-class geo-blocked ATSes)** | ⚠️ **re-triage first** | a123systems.com is currently 200-from-HK (P11) — route only boards that are *live*-verified HK-blocked; else it's wasted builds |
| **Board health checks** | ◻️ secondary | GHA watch already does this; use Netlify for a weekly US-egress deep health pass on the HK-blocked subset only |
| **Paycom JS-rendered portals** | ◻️ possible, low priority | builds can `npm i puppeteer` (works in the 15-min envelope for ~dozens of pages); GHA does the same free — Netlify's delta is only AWS-IP + extra lane. Do it only if a specific Paycom portal proves Azure-blocked |

Rule of thumb: **route by egress class, not by volume** — GHA (Azure) is free and unlimited; Netlify builds earn their keep only when (a) the target blocks/rate-limits the *Azure* IP class or HK, or (b) we're already at GHA's 20-job concurrency ceiling.

### 2.2 Code + payload path (the ONE primary): **source-zip build via `POST /builds`**

**Pick: source-zip remote build** (`POST /api/v1/sites/{site_id}/builds`, `Content-Type: application/zip`, `?branch=probe&title=<run>`).

- **Why not "site repo" (Git-connected) as primary:** needs a GitHub App connect flow per account (UI logins we don't have credentials for — we hold only API PATs), a repo per leg (or branch juggling), and webhook/repo drift on **shared, disposable accounts**. It stays the **fallback** and the scale-out path (P10 shows the App is already authorized on keys 0–2, so a user-assisted 2-minute UI connect is viable later).
- **Why not CLI draft with local build:** the "build" runs on the trigger machine (HK sandbox or GHA) — no US egress, no Netlify compute; it's just packaging. The CLI remains the right tool only for the **functions** lane (S21 path).
- **Why not REST `POST /deploys` (deployFiles):** that's the file-upload deploy — "API deploys skip the build process" (and P5 confirms the CLI does the same under the hood). Functions-only.
- **Payload-in:** embed the run manifest **inside the zip** (`manifest.json` next to `netlify.toml`). One artifact = one atomic run; no blob-write presign race; manifest stays tiny (URLs + headers + timeouts). Zip is rebuilt per run (seconds). For payloads >~10 MB or pre-staged job queues, the variant is: write jobs to the `site:jobs` store via the REST 2-PUT presign, build drains it — only adopt if zips ever become a limit.

### 2.3 Results back: **Blobs REST read with a fleet PAT** (the pick)

- **Blobs, not GitHub-commits-from-build:** a build-side commit needs a GH PAT in build env (secret sprawl + push-race with our own watch chain — the exact class that ate drain run #1) and violates the "nothing outside GitHub survives" separation by mixing run output into `main`'s history.
- **Blobs, not form submissions:** forms (`GET /forms/{id}/submissions`) work but are schema-less, spam-filtered, and clunkier than a keyed store.
- **Blobs REST shape (validated pieces + documented pieces):**
  - store namespace: `site:{name}` (e.g. `site:compute-results`) scoped to the site id;
  - **read (validated today, P7):** `GET https://api.netlify.com/api/v1/blobs/{site_id}/site:{store}/{key}` → 200 raw body, `Bearer` PAT;
  - **list (validated today):** `GET …/api/v1/blobs/{site_id}/site:{store}` → `{"blobs":[{key,…" }],"directories":[]}`;
  - **write from outside (per Netlify docs; verify in bootstrap — "2-PUT presign, TTL 30s"):** compute `sha256` of the body → `GET …/site:{store}/{key}?digest=sha256:<hex>` → 200 with **two presigned URLs** (`upload` + `copy`), **expire in ~30s** → `PUT` raw body to the upload URL, then `PUT` to the copy URL to finalize. Re-presign on 410/expiry.
  - **write from inside the build (preferred):** `@netlify/blobs` `getStore('compute-results')` — the build env auto-provisions the Blobs context (site record `blobs_region="us-east-2"`); this is the exact mechanism the user's scraper site already uses from its build plugin.
- **Key hygiene:** result keys `run/<utc-ts>-<label>.json` + a `status/<run>.json` summary blob (counts, duration, egress IP, deploy id) so harvest = list → read status → read result.

### 2.4 0-credit budget analysis

| Deploy type | Credits | Trigger | We use? |
|---|---|---|---|
| Production deploy (default branch) | **15 cr each** | push to main, zip-build w/o branch, scheduled builds | **NEVER** (fleet rule; 20 runs would burn a whole 300-cr month) |
| Branch deploy (non-default branch) | **0** | zip-build with `?branch=` ≠ main; git push to branch; build hook `?branch=` | ✅ primary |
| Deploy preview (PR) | **0** | PR against main | ◻️ possible (PR-from-branch = same compute, slightly heavier setup) |
| CLI draft upload | 0 | `netlify deploy --draft` | ✅ functions lane only (no remote build — P5) |
| Functions compute | 10 cr/GB-hour (~0.0006–0.167 cr/invocation) | every invoke | keep for interactive single-fetches only; **not** the batch lane |
| Build minutes | **unmetered** on free tier | — | the whole point |
| Blobs | free, no meter documented | — | keep payloads small (JSON, prune old runs) as insurance |

- **Envelope:** ~15-min build cap (build-image timeout) → budget **10–12 min** wall-clock inside the worker (self-kill at 12 min so the lane always frees); **~3,000 fetches/build** realistic at 16-way concurrency (~250–300 ms avg each, retry-inclusive).
- **Cadence:** hourly cron = 24 builds/day/site — safe (user's validated figure). 6 sites × 24 × 3,000 ≈ **430k fetches/day ceiling**, but realistic steady-state for us: 2–6 builds/day across 1–2 sites during probe waves.
- **Hard guard:** after every run, `GET /sites/{id}/deploys` and assert the new deploy's `context` ∈ {`branch-deploy`, `deploy-preview`}. If `production` appears → kill the cron, `POST /deploys/{id}/cancel`, audit `GET /accounts/{id}/audit`, and stop until understood.

### 2.5 Concurrency

- **1 concurrent build per free team** × **6 live fleet accounts** = **up to 6 parallel builds** (keys 0–5). Shared accounts: foreign automations can occupy the lane at any moment → the trigger orchestrator must treat "build queued >5 min" as a signal to try the next key, and only ever have 1 in-flight build per site.
- Compare: GHA free = 20 concurrent jobs on the public org repo (unlimited minutes). Netlify's 6 lanes are a *supplement* for IP-diversity workloads, not a replacement.
- The 500 req/min API limit (P8) binds only trigger+harvest (a handful of calls/run), never the in-build fetching (outbound to job boards, not api.netlify.com).

---

## 3. Bootstrap checklist — the FIRST working leg (probe ~50 URLs → blob JSON → harvest locally)

Target: one `js-fleet-00` (key index 0) build, 0 credits, US egress, results in `site:compute-results`. ~2–3 hours incl. the verification detours. **Nothing below modifies the ingest pipeline; all new files live under `tools/netlify_compute/` (or /tmp for the first dry run).**

```bash
cd /home/z/research
KEY=$(awk 'NR==4{print $1}' ingest/.netlify_fleet_keys)      # key 0 — NEVER echo it
SITE=9ec81787-ba99-488d-b50c-63836c66a75e                   # js-fleet-00 (registry)

# ---- 1. build the worker project (zip = code + payload) ----
mkdir -p /tmp/s30leg1/out && cd /tmp/s30leg1
cat > netlify.toml <<'EOF'
[build]
  command = "npm install --no-audit --no-fund && node probe.mjs"
  publish = "out"
[build.environment]
  NODE_VERSION = "20"
EOF
cat > package.json <<'EOF'
{ "name": "s30-probe-leg", "private": true,
  "dependencies": { "@netlify/blobs": "^8.4.0", "p-limit": "^6.0.0" } }
EOF
# probe.mjs: reads manifest.json, 16-way concurrency, 12s/fetch, 12-min self-kill,
#   chrome UA, records status/final_url/bytes/body-sha256 (+ first 2 KB for triage),
#   writes out/index.html stub + results via (await getStore('compute-results')).set(...)
printf '<!doctype html>ok' > out/index.html
# manifest: ~50 URLs (start with the S29 HK-blocked hits + a few controls incl.
#   https://ipinfo.io/json as the egress witness — the FIRST run must prove US egress)
zip -r /tmp/s30leg1.zip netlify.toml package.json probe.mjs manifest.json out/

# ---- 2. verify the store + write path is sane (read-only + one harmless probe) ----
curl -s -H "Authorization: Bearer $KEY" \
  "https://api.netlify.com/api/v1/blobs/$SITE/site:compute-results"        # expect {"blobs":[],...}

# ---- 3. TRIGGER the remote build (0-credit branch deploy) ----
curl -s -X POST "https://api.netlify.com/api/v1/sites/$SITE/builds?branch=probe&title=s30-leg1" \
  -H "Authorization: Bearer $KEY" -H "Content-Type: application/zip" \
  --data-binary @/tmp/s30leg1.zip        # → { "id": <build_id>, "deploy_id": … }
#   IF this 4xx's on a Git-less site → fallback: git-connect one site (P10 says the App
#   is authorized on the account; 2-min UI flow) then same trigger via
#   POST /sites/{id}/build_hooks + curl -X POST "https://api.netlify.com/build_hooks/<id>?branch=probe"

# ---- 4. poll to completion (≤15 min; ~10 s interval) ----
curl -s -H "Authorization: Bearer $KEY" \
  "https://api.netlify.com/api/v1/sites/$SITE/deploys" | jq '.[0] | {id,state,context,deploy_source,created_at}'
#   ASSERT state=ready AND context="branch-deploy" (NOT "production" — that's the 15-cr kill switch)

# ---- 5. harvest results ----
curl -s -H "Authorization: Bearer $KEY" \
  "https://api.netlify.com/api/v1/blobs/$SITE/site:compute-results" | jq -r '.blobs[].key'
curl -s -H "Authorization: Bearer $KEY" \
  "https://api.netlify.com/api/v1/blobs/$SITE/site:compute-results/run/<ts>-leg1.json" \
  -o /home/z/research/audit/s30_netlify_leg1_results.json
#   verify: results[0].ipinfo.ip is AWS us-east-2; count 200s vs HK-probe deltas

# ---- 6. credit + hygiene audit ----
curl -s -H "Authorization: Bearer $KEY" "https://api.netlify.com/api/v1/accounts/<account_id>/audit" | jq '.[] | select(.type|test("deploy|build")) | {type,created_at}' | tail -5
node /home/z/research/scripts/s21_netlify_fleet.mjs sweep   # key health unchanged (83 live)?
```

**Leg-1 exit criteria:** (a) deploy `context=branch-deploy`, `deploy_source` ≠ `cli`-upload-only, `build_id` non-null (proves a real remote build); (b) result blob harvested from HK; (c) egress witness = AWS US IP; (d) audit shows no production-deploy credit event; (e) 0 changes under `ingest/` or `scripts/s21_netlify_fleet.mjs`. Only after all five: wire the trigger into a tiny GHA workflow (cron hourly, 1 site, staggered) — **never** a local daemon (S12 doctrine).

---

## 4. Risks + failure modes

1. **Zip-build may be restricted or billed as production (the #1 unknown).** `POST /builds` + zip is in the OpenAPI spec (P6) but unverified on a Git-less free site; and a build that lands `context=production` costs **15 cr**. *Mitigation:* leg-1 exists to settle this; post-run context assert (§2.4); `deploy cancel` + cron kill switch; per-account audit check; keep ≤3 builds/day until the pattern is proven over a week.
2. **Shared, disposable accounts.** Keys die silently (7/90 already dead); other automations occupy the 1-build lane and could take over sites. *Mitigation:* `sweep` before every campaign; strict `js-fleet-*` namespace; never `--prod`; keys only ever referenced from `ingest/.netlify_fleet_keys`.
3. **HK egress WAF on api.netlify.com.** Fine today (P1) — but GitLab already 403s HK ~40% of requests; Netlify could follow. *Mitigation:* trigger+harvest are 3–6 plain HTTPS calls — trivially relocatable to GHA (Azure) if the sandbox gets blocked; the compute itself never depends on HK.
4. **Token scopes.** The `nfp_` PATs have served sites/deploys/blobs reads; **blobs REST write (presign) is unverified** — if 403, fall back to zip-embedded payloads (which we prefer anyway) and in-build SDK writes.
5. **Build egress IP class.** AWS US (us-east-2 family) — boards that block AWS ASNs or need browser JA3 will still fail (Node fetch JA4 `t13d5212h1…`, kit-measured). *Mitigation:* treat "200 + 0 bytes" as JS-challenge (kb §24.2 discipline); puppeteer-in-build for the few JS-rendered targets; Netlify is a *lane*, not a universal bypass.
6. **Rate limits.** 500 req/min on api.netlify.com (P8) — binds trigger/harvest only. Outbound fetch volume inside builds is not Netlify-API-metered; per-target board rate limits still apply (keep ≤3,000/build, space retries).
7. **Blobs pricing is undocumented** ("no meter documented" per the user's research). *Mitigation:* JSON-only results (no full HTML hoarding), `run/<ts>` key rotation, periodic prune of keys older than 30 days.
8. **15-min cap + 1-build lane per team.** A wedged build blocks the site's lane for the full timeout. *Mitigation:* 12-min self-kill inside the worker; queue-detect-and-failover to the next key.
9. **Silent-failure observability.** Build logs are UI-only (no public GET-logs API; `POST /builds/{id}/log` is build-side). *Mitigation:* the `status/<run>.json` summary blob IS our log; deploy `state` + `deploy_time` from the API are the coarse health signals.
10. **Stale intel trap:** a123systems.com is 200-from-HK *today* (P11). Always re-probe before assigning geo-block workloads — otherwise we spend free compute re-proving things GHA/HK already can do.

---

## 5. Verdict vs GHA — honest assessment

**GHA (public org repo) already covers ~90% of this project's compute needs for free:** unlimited minutes, 20-way concurrency, Azure-US egress (clean for most boards), arbitrary tooling incl. browsers. The chain must stay on GHA (S12/S29 doctrine: scheduled chain = GHA only).

**What GHA cannot give us, and Netlify builds can:**
1. **Egress-IP diversity** — AWS us-east-2 build infra + the 6 distinct Ohio function IPs vs Azure runners. For boards that 403/429 the Azure class (or rate-limit per-ASN), this is the only free lane we have since Supabase died and ZenRows is exhausted.
2. **+6 parallel build lanes** beyond GHA's 20-job ceiling (matters only in burst waves like the S29 sweeps).
3. **A cheap standing probe lane for HK-blocked boards** without burning a GHA job or sub-agent context.

**Is it worth building? Yes — as a narrow, guard-railed probe lane, not a runtime.** Expected payoff for the S30 deep-discovery/RE wave: the HK-blocked board population (iCIMS-class, some SmartRecruiters/Paycom variants) becomes reachable in bulk; the census sweep cadence drops from "2 sub-agent rounds" to "N 12-minute builds." Expected cost: ~2–3 h bootstrap (leg 1), ~1 h wiring the GHA cron trigger, then near-zero marginal. The single make-or-break fact — zip-builds on Git-less sites at 0 credits — is a 15-minute experiment (§3 steps 3–6) that should run **before** any further investment; if it fails, the Git-connect fallback (P10 makes it plausible) or the existing functions lane (fine for ≤ a few hundred interactive fetches/day at ~0.0006 cr each) still leaves the fleet useful, just less magical.

**Recommendation:** run leg 1 this session; if the five exit criteria pass, wire the hourly GHA trigger for ONE site and put the Netlify lane into the S30 probe toolkit as the default route for live-verified HK-blocked targets; revisit 6-site scale-out only when a real wave saturates GHA concurrency.

---

*Artifacts: probes `/tmp/s30_probe*.mjs` (ephemeral, outside repo); OpenAPI spec `/tmp/nt4.json`; this file is the only repo addition. No ingest/, no fleet-script, no Netlify-side mutations.*
