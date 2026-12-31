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
   wide-net (S64), tier 6 the Wikidata SPARQL enumeration (S65:
   905 companies). The six platform adapters (phenom/icims/avature/
   successfactors/eightfold/teamtailor — the sitemap-is-the-feed law)
   cover the custom boards. Expand every round.
3. **Collect the jobs** (the fetch passes → `jobs/*.jsonl`); keep the
   engines (5 GHA chains + the Netlify chain) running OPTIMALLY.
4. **The Netlify fleet (90 accounts)** is shared with the user's OTHER
   automation (aigc/fq/cndrama lanes — MZ08/dennysanpablo/dollartree/
   cafesoleil + the helpful-sprinkles loop). NEVER touch their sites.
   My compute: the edge proxies (free, CDN POP egress) + capped draft
   builds (billed at ACTUAL leg time on free accounts — see §3).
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
- **The mirror is a whole-tree rsync --delete**: ANY org-side data
  family the archive doesn't carry gets silently reverted/deleted on
  the next mirror round (the S64 tier-5 + adapter-queue + CONTEXT.md
  losses). After adding a new data family, add its back-sync rule to
  build_public_mirror.sh the SAME session, and re-count after every
  mirror round. Code must be archive-resident (the tripwire fires
  otherwise; s65_residence_push.py is the pusher).
