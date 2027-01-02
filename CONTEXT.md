# CONTEXT.md — the operational context (user directives + environment)

> The one-place doc for standing context: what the USER wants, how the
> environment behaves, what is constant. Know-how → `.agents/SKILL.md`
> (+kb); tasks → `PLAN.md` / `HANDOFF.md`. Revised in place — no append.

## 1. The mission (the user's standing directives)

1. **Enumerate every live job board** (the ATS-maxxing track): all
   platforms (greenhouse/lever/ashby/smartrecruiters/workday/…) at
   slug scale; the DB is the product (`ingest/data/ats_directory.db`,
   65k+ live rows / 163k+ total).
2. **The tech-company directory track** (S61-): company-keyed —
   resolve each company's careers page to an ATS slug (fold into the
   ATS track) or a CUSTOM board (one-off adapter queue). Sources:
   tiers 1-3 curated, tier 4 Wikipedia unicorns, tier 5 public-tech
   wide-net (S64), tier 6 the Wikidata SPARQL enumeration (S65,
   905) + tier-6b small employers (S66), tier 7 videogame (S66),
   tier 8 technology-company (S67 — Google found MISSING from the
   curated set), tiers 9-13 the class waves (S68: vgdev/aerospace/
   dotcom/semiconductor/internet) → 3,645 companies across 13 tiers.
   Expand every round. The adapter stack (S66 fixed, flowing
   end-to-end): phenom / icims / avature / successfactors / eightfold
   / teamtailor + the GENERIC sitemap-jobs + amazon one-off (S67) —
   34.5k jobs (117MB, JD-backed since the S68 content=true enrichment).
   The fold-by-slug-probe (S67-S69): 96 boards folded via direct
   board-API probes (js-app + static-html + fetch_error +
   custom_unknown + error-class records). Amazon's full feed cracked
   (S69: 9,900 jobs — a CUSTOM_ADAPTERS shadow had capped it at 600).
3. **Collect the jobs** — THE S70 COVERAGE AUDIT: discovered 2.53M
   postings on 99k live boards vs ~2-4% fetched → the JOB-HARVEST lane
   (S70): self-chaining per-shard GHA legs over the live boards into
   `ingest/data/jobs/<ats>/*.jsonl.gz` (the public repo's free
   minutes; the gitignore exception + staged-path assertion are part
   of the lane's contract). Keep the engines running OPTIMALLY.
4. **The Netlify fleet (91 tokens / ~87 accounts)** is shared with the
   user's OTHER automation (aigc/fq/cndrama lanes — MZ08/dennysanpablo/
   dollartree/cafesoleil + the helpful-sprinkles loop). NEVER touch
   their sites. My compute: the edge proxies (free, CDN POP egress) +
   capped draft builds (billed at ACTUAL leg time on free accounts —
   see §3; the chain cap is a CODE hard ceiling at 12/day — the
   frozen zip env can no longer raise it). The S66-added PAT
   (starbucktowncenter-2) is the TWC account spare (wd-ap/wd-eu/
   jsr-grinder host).
5. **Audit everything**: meter deltas before self-blame; engine
   liveness; the attribution law (name burners with numbers).

## 2. The user's process rules (never break)

- **GIT IS DISK**: push every micro-step; /home/sync holds the
  tarballs + creds; GitLab is the second remote (snapshot-squash form,
  WAF retries in background). Never force push.
- **Code-residence**: every org-side edit lands in the private
  archive (strbtwc/job-sourcing-research) the same session.
- **The design process**: research → decide → sub-agent review rounds
  → implement → test → audit. PLAN = long horizon; HANDOFF = the next
  session's seam; SKILL+kb = the distilled laws; worklog = history.
- If compute-blocked, TELL the user (they will fix it in priority).

## 3. The environment truths (measured)

- **Sandbox egress**: `web.archive.org` + `index.commoncrawl.org`
  TCP-refused (those lanes run on GHA); Wikipedia 403s under load
  (route through the edge proxies); Amazon/Meta-class hyperscalers
  wall ALL datacenter egresses — the **edge proxy (Netlify CDN POP)**
  is the only passing egress (S63 law).
- **The edge proxies** (2 sites, ariellebridget3 + tonosuman293):
  `GET <site>/proxy?u=<url>[&m=POST]` — arrayBuffer relay (binary-
  safe); custom headers don't survive; UA is Deno/2. Free (edge
  invocations, not build minutes).
- **Netlify billing**: draft builds on FREE accounts bill ACTUAL build
  time (a 660s resolver leg = ~11 min — the S64 correction); CREDIT
  accounts (the 4 legacy) bill zero. The chain caps at 12 legs/day ×
  240s ≈ 48 min/day. The workhorse is the SESSION-side proxy passes
  (free compute); the chain is the cross-session continuity lane.
- **GHA**: the 5 self-chaining engines (chain-grind capped 90/day,
  ats-drain, cdx-harvest, slug-harvest, mirror-ship) + the techdir
  Netlify chain. Cron = keep-alive only; GITHUB_TOKEN dispatch = the
  engine. A lane that reports `complete` needs a re-light after new
  seeding (A27.4).
- **Concurrency law**: one local resolver/fetch/wd-worker at a time
  (they share report.json / the DB); pull+rebase before pushes; the
  conflict resolution = take origin's data file then re-run the
  idempotent seeders (the single-writer law).
