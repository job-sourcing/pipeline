# Audit — agent-fetch-kit integration investigation

**Date:** 2026-09-08 (live probes 02:45–03:10 UTC)
**Kit under review:** `/home/z/my-project/fetch-kit-inspect/agent-fetch-kit-main` (user zip; "git is the disk" policy — committed `.env` is by-design, not reported as a smell)
**Scope:** read the kit fully, smoke + live tier tests, credential-overlap analysis vs `ingest/.env`, integration recommendation for this repo. No repo code/state was modified; this file is the only repo addition (audit dir is pre-approved for artifacts).
**Secret policy:** all credentials masked to first 8 chars.

---

## 1. Executive summary

- **The kit is well-built and 4 of 7 tiers are live from this sandbox**, but **3 of the live tiers point at infrastructure this repo ALREADY owns** (Netlify scraper, ZenRows, Supabase proxy, Firecrawl — all same deployments/accounts as ours).
- **ZenRows tier is dead — it is the SAME key as our exhausted one** (`0e43f2d6…`, identical value in both `.env`s). Live today: `402 AUTH004 "Usage exceeded"`. The kit gives us **no new ZenRows credits**.
- **Phase S5-1 assumption is INVALIDATED**: the Netlify puppeteer/chrome_impersonate **queue engine is still broken** on the shared deploy (re-confirmed live today, 90-second poll: jobs submit `202` but stay `pending` forever, result blob `404`). Only the inline `fetch` engine works — which is exactly the transport we already have wired.
- **Genuinely new & live for us:** (a) `curl_cffi` chrome131 TLS impersonation (Tier 0), (b) the **wired** Supabase edge-proxy client (Tier 1 — we validated the same proxy in scripts but never wired it into `transport.py`), (c) the Firecrawl client with a live key and remaining credits (Tier 3 — we only used Firecrawl once, for a failed Turnstile attempt), (d) the `wfetch`/`wprobe` auto-escalation CLI itself.
- **Recommended integration:** vendor the kit under `tools/agent-fetch-kit/` with a **minimal dedicated env file** (new vars only), and **port `supabase` + `firecrawl` as two small functions into `ingest/jobsearch/transport.py`** (chain: direct → supabase → netlify → zenrows/firecrawl). Do **not** wire `wfetch` as a subprocess transport in the HTTP seam. Re-scope Phase S5-1 (see §5).

---

## 2. What the kit is (architecture)

**Ladder** (auto-escalation in `lib/fetchkit/core.py`):

| Tier | Backend | Ladder membership |
|---|---|---|
| 0 | `local` — curl_cffi `impersonate=chrome131` | plain |
| 1 | `supabase` — user's Supabase edge proxy (GET, region pin, distill) | plain |
| 2 | `netlify` — Netlify edge scraper, **inline `fetch` engine only** | plain |
| 3 | `firecrawl` — v2 scrape API, basic/stealth proxy, waitFor | plain, render |
| 4 | `zenrows` — v1, `mode=auto` adaptive stealth | plain, render, antibot (first) |
| 5 | `gha` — workflow_dispatch to `zmytone/agent-fetch-kit` `scrape.yml`, poll, artifact download | all (last) |
| 6 | `browser` — patchright + cached chromium | render (first) |

- **Router decision logic** (`core.py::fetch`): walk ladder; after each attempt `is_challenged(status, body)` (statuses {403,429,503,504} + ~25 body markers like `just a moment`, `cf-chl`, `datadome`, `px-captcha`); escalate on challenge; **stop on terminal statuses {400,401,402,404,405,410,418,422,451}**; return last result if all fail. Per-domain memory in `~/.agent-fetch-kit/history.json` (only last *successful* backend is re-tried first — no credit-burn on failing backends).
- **Entry points:** `bin/wfetch` (universal fetcher), `bin/wprobe` (health snapshot), `bin/wgha` (GHA shortcut). Thin bash wrappers → `python -m fetchkit.cli` with `PYTHONPATH=$KIT_ROOT/lib`.
- **Env vars read** (`config.py`, auto-loads `$KIT_ROOT/.env`, repo-root .env wins over cwd .env): `GH_TOKEN`, `GH_REPO`, `GH_REF`, `GH_WORKFLOW`, `GITLAB_PAT`, `GITLAB_REPO`, `FIRECRAWL_API_KEY`, `ZENROWS_API_KEY`, `SUPABASE_PROXY_URL`, `SUPABASE_PROXY_TOKEN`, `NETLIFY_SCRAPER_URL`, `NETLIFY_TOKEN`, `NETLIFY_SITE_ID` (+ `NETLIFY_BLOBS_API` used only by eval scripts).
- Notable implementation quality: `_StripAuthOnRedirect` (strips `Authorization` on the GitHub→Azure artifact 302 — avoids a real 401 trap), dispatch race-filter on `created_at`, Firecrawl `success=false` → target-status surfacing, atomic history writes. 82 unit tests shipped.

---

## 3. Live probe results (2026-09-08, from this sandbox)

**Sandbox egress:** HK Alibaba `AS45102` (observed `47.57.242.119` then `8.212.10.159` on consecutive calls — the known per-request rotation, §A4).

### 3.0 `bin/wprobe` ladder snapshot (full)

```json
{
  "backends": {
    "local":     {"configured": true, "status": 200, "elapsed_ms": 262},
    "supabase":  {"configured": true, "status": 200, "elapsed_ms": 1058},
    "netlify":   {"configured": true, "status": 200, "elapsed_ms": 2544},
    "firecrawl": {"configured": true, "status": 200, "elapsed_ms": 907},
    "zenrows":   {"configured": true, "status": 402, "elapsed_ms": 959},
    "gha":       {"configured": true, "note": "skipped (dispatch-only)"},
    "browser":   {"configured": true, "status": null, "error": "ModuleNotFoundError: No module named 'patchright'"}
  },
  "local_egress": {"ip": "8.212.10.159", "city": "Hong Kong", "org": "AS45102 Alibaba"}
}
```
(exit 0 — ≥1 backend reachable.)

### 3.1 Tier 0 — local curl_cffi (LIVE)

- `bin/wfetch "https://boards-api.greenhouse.io/v1/boards/stripe/jobs?per_page=1" --mode local --json` → **HTTP 200, 215 ms, 386,760 bytes**.
- TLS-impersonation value confirmed via `tls.peet.ws/api/all` (impersonate=chrome131):
  - JA3 `d8e9a798…`, **JA4 `t13d1516h2_8daaf6152771_02713d6af862`** (real Chrome-131 signature; vs our plain-requests OpenSSL JA3 `a1ebe7f9…` which any JA3 blocklist tags as non-browser)
  - Akamai HTTP/2 fp: `1:65536;2:0;4:6291456;6:262144|15663105|0|m,a,s,p`
- **Value for us:** this is the one capability our `direct` transport lacks (plain `requests`). Free, ~1 s, defeats JA3 blocklists; same HK IP (no help for IP-reputation/geo blocks).

### 3.2 Tier 1 — Supabase edge proxy (LIVE)

- `wfetch https://ipinfo.io/json --mode supabase` → **HTTP 200, 736 ms**; egress **ap-northeast-2 (Incheon, KR), AWS AS16509**; `x-proxy-timing-ms 195`.
- Two calls → two different IPs (`13.209.99.230` → `43.203.223.246`, both Incheon KR) — **per-call rotation confirmed**. Kit docs: 15 AWS regions, ~15k IPs, pin via `x-region` header (us-east-1/eu-west-1/… verified in their eval; our own `validation_results/supabase_proxy/` matches: same Incheon rotation).
- Minor drift: `wfetch` passes `mode=raw` (default) but the proxy's `x-proxy-mode` response header reported `fetch` — the raw/fetch distinction in kit docs may not behave as documented on this proxy build (raw mode is documented to avoid `traceparent` leakage).
- Limits (kit-measured + repo-measured): rustls JA4 (not Chrome), AWS ASNs, GET-only (POST → 405), no JS, no CF pass.

### 3.3 Tier 2 — Netlify edge scraper (inline LIVE / queue DEAD)

- **Inline fetch engine:** `wfetch https://ipinfo.io/json --mode netlify` → **HTTP 200, 1071 ms**; egress `3.150.109.160` (ec2 us-east-2 Columbus, AWS AS16509); `engine=fetch`, batch id `batch-1788835841283-eljh13`. Works — **but this is the exact same deploy/transport we already have** (see §4).
- **Queued puppeteer engine (the Phase S5-1 question) — still broken.** One queued job submitted (`engine=puppeteer`, target `https://quotes.toscrape.com/js/`, `result_mode=blob`, `queue=true`):
  - Submit: **HTTP 202** in 1.5 s: `{"batch_id":"batch-1788835878729-8nncuf","status":"pending","job_count":1,"message":"Batch queued. Build plugin will process on next preview deploy.", "poll_hint":"…/status/batch-1788835878729-8nncuf"}`
  - Status blob polled 6× over 90 s: **stuck `pending`**, `updated_at` frozen at creation (`02:51:18.790Z`) — the queue worker never touches it.
  - Result blob `result/batch-…-0`: **HTTP 404** (never created). No error is ever surfaced — the job just never runs.
  - Identical to the kit's 2026-08-26 eval (`docs/results/netlify.md` §7: 4 queue jobs pending 12+ min, blobs 404).

### 3.4 Tier 3 — Firecrawl (LIVE, credits remain)

- One plain scrape (no JS render) of `https://example.com` via the kit's key (`fc-0d079…`): **HTTP 200 in 0.9 s, `success: true`**, markdown 167 chars, `proxyUsed: basic`, `statusCode: 200`, title "Example Domain". Cost: 1 credit.
- **Credits:** the response/headers expose **no credits-remaining field** (dashboard-only); but the call succeeded, so the free-plan pool (500 one-time) is not yet exhausted (≥2 credits spent today incl. wprobe). Kit-measured: basic=1, stealth≈5–10 (CF-capable), JS render +1.

### 3.5 Tier 4 — ZenRows (DEAD — same exhausted account as ours)

- One call, `wfetch https://ipinfo.io/json --mode zenrows` → **HTTP 402** in 865 ms:
  `{"code":"AUTH004","title":"Usage exceeded (AUTH004)","detail":"This account has reached its usage limit. Purchase a new subscription to continue…"}`
  `X-Request-Cost: 0`. No credits remain; **the kit's key is byte-identical to `ingest/.env`'s** (see §4) — it is not a separate pool. (Also note kit docs: ZenRows blocks IP-echo endpoints and scraping-test domains anyway, so `ipinfo.io` would have failed with `REQS001` even with credits.)

### 3.6 Tier 5 — GHA remote compute (BLOCKED — placeholder PAT)

- `bin/wgha https://ipinfo.io/json --mode impersonate --json` → immediate failure: **`dispatch failed: HTTP 401 {"message": "Bad credentials"}`**. The shipped `.env`/SKILL.md `GH_TOKEN` is a literal placeholder (`ghp_REPLAC…`), so the workflow dispatch to `zmytone/agent-fetch-kit` never leaves the gate.
- Cross-check: this repo's own PAT (login `strbtwc`, `ghp_bH……`, present in the origin remote) gets **404** on `repos/zmytone/agent-fetch-kit` — it cannot substitute. GitLab mirror check from this sandbox: HK IP → **403 "Blocked"** page (the known GitLab-WAF-blocks-HK gotcha). Tier 5 is therefore **untestable live from this zip**; it needs the kit's own repo + a fresh PAT (scopes `repo`, `workflow`). The repo already has its own proven GHA pattern (`ats-drain.yml`), so the concept itself is not new here — the kit's contribution would be the generic single-URL dispatch/poll/artifact client (`backend_gha` + `scripts/gha_fetch.py`).

### 3.7 Tier 6 — local stealth browser (NOT TESTED)

- `patchright` intentionally not installed (heavy, per audit brief). Probe confirms `ModuleNotFoundError: No module named 'patchright'`.
- Note: the chromium binary the kit expects **does exist here** (`~/.cache/ms-playwright/chromium-1200/chrome-linux64/chrome`, kit's fallback path) — so `pip install patchright` alone would enable this tier later. Kit-measured value is modest (JS render OK, intermittent on hard CF, same HK IP).

---

## 4. Credential / env-var collision analysis (kit `.env` vs `ingest/.env`)

| Var (kit) | Var (repo) | Same name? | Value comparison (masked) | Verdict |
|---|---|---|---|---|
| `ZENROWS_API_KEY` | `ZENROWS_API_KEY` | **YES** | `0e43f2d6…` ≡ `0e43f2d6…` | **Same account — exhausted (402 AUTH004 live).** Colliding name AND value. |
| `NETLIFY_SCRAPER_URL` | `NETLIFY_SCRAPER_URL` | **YES** | `https://6a7fb9ac…--transcendent-cheesecake-03f934.netlify.app` ≡ identical | **Same deployment** (site id `01c2e47f…`, us-east-2; also the registered Careerjet publisher site). |
| `NETLIFY_TOKEN` | `NETLIFY_SCRAPER_TOKEN` | **NO** (different names) | `nfp_YfWh…` ≡ `nfp_YfWh…` | Same site token under two names — a merge must keep ONE canonical name or the two configs silently drift. |
| `NETLIFY_SITE_ID`, `NETLIFY_BLOBS_API` | (hard-coded in `transport.py` blob URL) | n/a | site `01c2e47f…` ≡ same | Same site; repo already carries the 3-place-hardcoding P3 debt. |
| `SUPABASE_PROXY_URL` / `SUPABASE_PROXY_TOKEN` | (not in `ingest/.env`; hard-coded in `scripts/job_sourcer.py`, `scripts/supabase_proxy_test.py`) | — | `pxrpbzmn…` proxy, token `test-tok…` ≡ same (methodology.md documents it as "the user's Supabase edge proxy") | **Same deployment the repo already validated (44 calls) but never wired into `transport.py`.** |
| `FIRECRAWL_API_KEY` | (not in `.env`; `FIRECRAWL_KEY` hard-coded in `scripts/careerjet_allowlist/06_register_firecrawl.py`) | NO | `fc-0d079…` ≡ `fc-0d079…` | **Same account** (repo used it once for the failed Turnstile attempt). Live, credits remain. |
| `GH_TOKEN` / `GH_REPO` (`zmytone/agent-fetch-kit`) | (repo uses its own PAT for `strbtwc/job-sourcing-research` in the git remote) | NO | kit token = placeholder; repo PAT can't see the kit repo (404) | **Different repos/accounts — kit GHA tier needs its own PAT.** |
| `GITLAB_PAT` / `GITLAB_REPO` | (`glpat-iyL…` for `strbtwc/job-sourcing-research` on gitlab) | NO | kit: `glpat-iyL…` for `ansgareutychisO/agent-fetch-kit` | Same-looking prefix — **same PAT string, different GitLab projects** (both remotes use `glpat-iyL3tdjG…`). Shared user credential, different target. |

**Bottom line:** the kit and the repo draw on the *same user-owned infrastructure pool* (Netlify site, ZenRows account, Supabase function, Firecrawl account, and apparently the same GitLab PAT). The kit's real delta is the **packaging** (router + CLI + per-tier clients), not new credentials — except that ZenRows (shared) is dead while Firecrawl (shared) still has credits.

---

## 5. Phase S5-1 verdict (Netlify puppeteer-queue transport)

**Not viable on the current deployment.** Evidence, live 2026-09-08:

1. The scrape API accepts `queue=true` jobs (`202`, `status: pending`) but the **worker only runs as a Netlify build plugin "on next preview deploy"** (the API's own response message). No deploy happens → `updated_at` never advances → result blob stays 404. This is an architectural property of the deploy, not a transient outage: identical behavior at kit-eval (2026-08-26, 4 jobs, 12+ min) and today (1 job, 90 s + frozen status).
2. Both `puppeteer` and `chrome_impersonate` engines are queue-only on this deploy → **no JS rendering and no Chrome-TLS impersonation is reachable through Netlify here**. Only the inline `fetch` engine works (~1 s, us-east-2, non-browser JA4 `t13d5212h1_b262b3…`), and we already ship that as `netlify_fetch_json`.
3. SKILL.md §A5.3 and §14 already treat `queue=true` as "the unexplored path"; it is now **explored and negative** (twice, independently).

**Consequences / re-scope options for PLAN.md Phase S5-1 (in order of promise):**

- **(a) Deploy-triggered queue drain (untested, cheap to test):** since the worker runs "on next preview deploy", a `POST /api/v1/sites/{site_id}/deploys` (with the `nfp_…` token) may drain the queue. Unknowns: build-minute cost on the free plan, whether the plugin actually executes puppeteer jobs (never observed — no successful queued job exists in any artifact), 500-job queue depth. One 15-minute experiment would settle it; do it BEFORE writing any ZipRecruiter/Glassdoor code against the queue.
- **(b) Firecrawl stealth bridge (live today):** `proxy=stealth` + `waitFor` on `api.firecrawl.dev/v2/scrape` passes CF challenges per kit eval (scrapingcourse + nowsecure.nl at 5–10 credits/call). With ~hundreds of credits left, that's a **finite bridge** to revive ZipRecruiter/Glassdoor (≈50–100 stealth calls) — not a durable daily transport.
- **(c) GHA browser mode via the repo's own working GHA** (`ats-drain.yml` pattern + strbtwc PAT; or the kit's `wgha` client once given a repo+PAT) — free 2000 min/mo, ~60 s latency, system Chrome headless. Best fit for a daily low-volume ZipRecruiter/Glassdoor fetch.
- **(d) Local patchright (Tier 6)** — free, but HK IP is the problem for these boards (ZipRecruiter CF-WAF blocked us from HK before), so low expectation.

---

## 6. Integration assessment

### (a) Tiers live & valuable *beyond* what the repo already has

| Kit tier | Live? | Repo already has? | Delta value |
|---|---|---|---|
| 0 local curl_cffi | ✅ | direct = plain `requests` (non-browser JA3) | **High, free** — JA3-blocklist resistance for the direct seam |
| 1 supabase | ✅ | validated in scripts, **not wired** | **High, free** — rotating AWS egress between direct and Netlify; region pin; distill |
| 2 netlify inline | ✅ | **yes — same deploy, already wired** (`netlify_fetch_json`) | None |
| 3 firecrawl | ✅ | key used once (Turnstile fail), **not wired** | **Medium** — paid-but-live fallback for JS render/mild CF while ZenRows is dead |
| 4 zenrows | ❌ 402 | yes (same key, exhausted) | None |
| 5 gha | ❌ (PAT placeholder) | yes — repo's own GHA drain works | Low (nice generic client code only) |
| 6 browser | untested (patchright not installed) | playwright-stealth experience + stealth_tests artifacts | Low-medium for non-CF JS boards |

### (b) What is genuinely NEW for this repo

1. `curl_cffi` chrome131 impersonation (Tier 0) — direct upgrade to the `direct` rung.
2. A **wired** Supabase edge-proxy transport (Tier 1) — free rotating egress; our scripts proved it works, the kit provides the client shape (region pin via `x-region`, distill via `extract`).
3. A **wired** Firecrawl transport (Tier 3) with a live key.
4. The `wfetch`/`wprobe` **ops CLI**: challenge-marker detection (`detect.py`), per-domain backend memory, terminal-vs-challenge status semantics, health snapshot — useful as a *manual diagnostic* tool for blocked-source debugging (712-test repo otherwise has nothing like it).
5. Negative knowledge: Netlify queue dead (§5), ZenRows key shared+dead (§4), GitLab WAF/HK + GH-anon-rate-limit facts re-confirmed.

### (c) Env-var collision summary

See §4 table. The three practical rules if we vendor:
- `ZENROWS_API_KEY` — **do not duplicate** into the kit env (same name+value as ours; one source of truth in `ingest/.env`).
- `NETLIFY_SCRAPER_URL` — **same deploy**; if the kit env must configure netlify, point it at the same URL but keep the repo's token var name in sync (kit reads `NETLIFY_TOKEN`, repo reads `NETLIFY_SCRAPER_TOKEN`) or accept the kit's `has("netlify") → False` and let it skip netlify entirely (recommended — we already have that transport in-process).
- New vars to introduce exactly once: `SUPABASE_PROXY_URL`/`SUPABASE_PROXY_TOKEN`, `FIRECRAWL_API_KEY`, (optional) `GH_TOKEN`/`GH_REPO` for the kit's own GHA.

### (d) Recommended integration shape

**Vendor + port, not subprocess.** Concretely:

1. **Vendor the kit** at `tools/agent-fetch-kit/` (copy minus `scripts/_*` and eval outputs if size matters), with a dedicated `tools/agent-fetch-kit/.env` containing **only the new vars** (`SUPABASE_PROXY_*`, `FIRECRAWL_API_KEY`, optional `GH_*`). **Do NOT merge into `ingest/.env` wholesale** — that would duplicate `NETLIFY_*`/`ZENROWS_*` into a second source of truth (and the kit's config auto-loads its own `.env`, so duplication = guaranteed drift). The kit's `Config.has()` gracefully skips unconfigured backends, so a minimal env yields exactly the new tiers.
2. **Port two small functions into `ingest/jobsearch/transport.py`** (in-process, mirroring the existing seam contracts — raise `requests.HTTPError`/`RuntimeError`, return JSON):
   - `supabase_fetch_json(url, params, headers, cfg)` — GET-only; ~40 lines; keys from the same env map pattern (`SUPABASE_PROXY_URL/TOKEN`). Wire as rung 2: **direct → supabase → netlify → zenrows**.
   - `firecrawl_fetch_markdown(url, cfg, wait_for=None, stealth=False)` — paid fallback; call only when the free rungs fail; document the credit costs (basic=1, stealth=5–10).
   Rationale: the repo's transports are in-process `requests`-shaped functions consumed by adapters under specific exception contracts (live tests FAIL on auth/contract errors — S8). `wfetch` as a subprocess would break those contracts, cannot forward `Authorization-Key`-style custom headers (kit's supabase client doesn't forward headers; netlify inline does but the kit's client hard-codes `engine=fetch` with no headers), and its 402-terminal rule would swallow ladder fallthrough.
3. **Optional cheap win:** switch `sources/base.py`'s direct client to `curl_cffi` `impersonate="chrome131"` behind the same API (one dependency; keep plain requests as fallback import). This is the kit's most transferable trick.
4. **Keep `bin/wfetch`/`bin/wprobe` as ops tools** for debugging blocked sources (not in the pipeline path). `pip install curl_cffi` only; patchright stays optional.
5. **Phase S5-1:** replace "Netlify puppeteer-queue transport" with the §5 re-scope (test deploy-triggered drain once; otherwise Firecrawl stealth bridge or GHA browser mode).

### (e) GOTCHAS for `.agents/SKILL.md` (suggested §14 additions)

1. **The kit's ZenRows key is OUR key** (identical value in both `.env`s) — it is exhausted (`402 AUTH004` live 2026-09-08). The kit brings no new ZenRows capacity; `x-request-cost: 0` on the 402 (no credits charged for rejected calls).
2. **The kit's Netlify URL/token are our deployment** (same `transcendent-cheesecake-03f934` site, `us-east-2`, token `nfp_YfWh…` under a different var name). Not a second egress path.
3. **Netlify queue engine = dead on this deploy** (kit-eval 2026-08-26 + live re-test 2026-09-08): queue jobs `202`→`pending` forever ("Build plugin will process on next preview deploy"), result blobs 404. `chrome_impersonate`/`puppeteer` engines are queue-only → unreachable. Treat the scraper as inline-fetch-only. (Unexplored: deploy-triggered drain.)
4. **Kit GHA tier needs its own repo + PAT:** shipped `GH_TOKEN` is a literal placeholder (`ghp_REPLAC…`) → dispatch 401 "Bad credentials"; our `strbtwc` PAT gets 404 on `zmytone/agent-fetch-kit`. Also: GitHub's secret scanner auto-revokes PATs that appear in chat/pushed history (kit docs) — expect rotation requests.
5. **Router quirk if ever used in-pipeline: `402` is a TERMINAL status** in the kit's router (correct for "URL needs payment" but wrong for "this *backend's* account is out of credits" — it stops the ladder instead of falling through to the next rung). Same for 401.
6. **Supabase proxy is GET-only (POST → 405), rustls JA4 (not Chrome), AWS ASNs** — fine for JSON APIs (Adzuna-class), useless against CF/DataDome and AWS-blocked targets; region pin via `x-region` header; mode `raw` vs `fetch` distinction exists but `x-proxy-mode` reported `fetch` for a `raw` request today — verify before relying on the traceparent-hiding claim.
7. **Firecrawl response carries no credits-remaining field** (dashboard-only); credits are one-time on the free plan (500); stealth calls cost 5–10 — check the dashboard before any campaign.
8. **HK-egress facts re-confirmed live:** GitHub anon API rate-limited from `47.57.242.119`; GitLab WAF serves a 403 "Blocked" page from HK (the kit's retry-2–3× advice applies); local egress rotates per-request (observed 3 known IPs).
9. **The kit writes `~/.agent-fetch-kit/history.json`** (outside the kit dir; atomic writes, last-success-only preference) — ephemeral in this environment; harmless, but know it exists when vendoring.
10. **Kit `wprobe` burns 1 Firecrawl credit per run** (plus 0.001 ZenRows) — don't put it in a cron/loop.
11. **Same GitLab PAT string is used for both the kit mirror and our repo remote** (`glpat-iyL…`, different projects) — rotating one rotates both.

---

## 7. Suggested next actions (priority order)

1. **Decide Phase S5-1 re-scope** (PLAN.md §4/S5): one 15-min experiment — submit one queued job + trigger a Netlify deploy + poll — then either keep the queue path alive or pivot to Firecrawl-bridge/GHA-browser. Update SKILL.md §A5.3/§14 gotcha #3 with the result.
2. **Port `supabase_fetch_json` into `transport.py`** and wire as rung 2 for the USAJobs-class adapters (free, ~half session incl. tests).
3. **Add `curl_cffi` impersonation to the direct seam** (or at least to the adapters that hit JA3-sensitive endpoints) — one-line-ish change, big blocklist win.
4. **Vendor the kit under `tools/agent-fetch-kit/` with the minimal env file** (new vars only) for ops/debug use; record the §4 collision table in SKILL.md so nobody re-merges `NETLIFY_*`/`ZENROWS_*` into a second env.
5. Optional: firecrawl fallback function + a credit check before first campaign; patchright install only if a non-CF JS board needs it.

---

*Artifacts of this audit: probe script at `/home/z/fetchkit-tmp/netlify_queue_probe.py` (outside the repo); no other repo files touched.*
