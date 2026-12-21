# S31 distillation — the custom-adapter wave at scale

## §31.1 The one-class-many-contracts factoring (ssrpage)

Sixteen one-off static careers boards (email-apply statics, accordions,
labeled-field tables, region pages) were shipped as ONE engine class
(`SSRPageAdapter`, grammar `custom:ssrpage:{key}`) + a contracts table
(SSR_CONTRACTS) instead of 16 × 100-line adapter copies. When a wave
lands many structurally-similar-but-not-identical boards, factor the
boilerplate (fetch/cache/gates/meta/detail contract) into the class and
keep per-board regexes as DATA. Adding a future one-off SSR board =
one ~25-line dict, no class, no grammar edit (the custom: grammar takes
an optional `:key` suffix — backward compatible).

Contract conventions that survived live contact:
- Every row_re fragment INCLUDES its own heading/anchor (field regexes
  find title/href inside the fragment).
- href_re as a separate extractor — never rely on row_re group(1)
  being the href (backtracking makes position unstable).
- jd_re may be a LIST (matches joined); when ABSENT the whole fragment
  is the JD; `jd_none: True` = honestly blank (psi-precedent).
- cf_wait per contract (firecrawl CF challenges need 8-12s; 3s serves
  the challenge page).

## §31.2 Transport decisions are PER-BOARD, live-probed

Before choosing an escalation, PROBE the actual egress matrix
(url-egress-probe.yml — a 20-line workflow_dispatch that curl_cffi's a
URL list from the Azure runner): the same Cloudflare wall blocked
gigacloud/mce/amcrest from HK AND Netlify-US AND GHA-Azure (→
firecrawl tier + weekly cadence) while medicilon/crrc 403'd HK but
200'd from GHA (→ plain daily fetch on the runner, zero cost). Netlify
US egress ≠ GHA Azure egress ≠ firecrawl stealth — three different
defense classes. Never assume which tier a site needs; probe it.

Cadence economics: firecrawl boards at daily cadence = 18 credits/day
(= dead key in a month); at weekly = 3/week (years of runway). The
WATCH_ONLY_TAGS/WATCH_SKIP_TAGS driver filter is the mechanism — tag
the firecrawl-only watches "weekly", give them their own weekly
workflow, and the daily cron skips them.

## §31.3 Firecrawl DOM variance (the stealth-fetch contract hazard)

The SAME firecrawl URL returns DIFFERENT DOM shapes across runs
(gigacloud: absolute href one run, relative the next; aria-label-
wrapped text another). Contract regexes must tolerate ALL observed
shapes: `href="((?:https://host)?/path/[a-z0-9-]+)"` + a
url_prefix in the detail contract for the relative case; loc regexes
that skip `&nbsp;` padding and trim trailing `">` artifacts
(attribute-bounded captures). Re-verify after ANY firecrawl-dependent
change — a passing test once is not a passing contract.

## §31.4 Sub-agent max-turns: the work survives, the commit doesn't

Both s31-b and s31-d hit the 200-turn harness limit AFTER writing all
their evidence files but BEFORE git-committing (the SKILL A4 rule
materialized again). Recovery = check the tree (`git status` +
re_*.md verdicts) BEFORE re-dispatching; commit the orphaned files
yourself. Cost of the alternative (re-dispatch) = a full duplicate
agent run + possible double edits.

## §31.5 Homonym traps at the workday-tenant level

Workday tenant names are MEANINGLESS STRINGS (mymoose = Rapid7, cubic
= Cubic Corp) — a census hint like "wire:workday:careers" is NOT
identity evidence. The title-evidence guard must run on the BOARD
CONTENT (job titles must match the company's actual business:
Rapid7's "Enterprise Account Executive" ≠ API7's APISIX engineering).
Same for ashby slugs (aptura = a medical-AI company ≠ Aputure) and
plain domains (zeekr.com = an affiliate marketer's landing page ≠
Zeekr EV). Budget one identity verification per candidate wire — it
killed 4 of this wave's 31 candidates before they could pollute the
corpus.

## §31.6 Static-board regex grammar (the accumulated dialect traps)

- SAP RMK/j2w pagination: `startrow` is the ONLY pager; the page SIZE
  varies per tenant (25 vs 20) — increment by observed page size and
  stop on empty-page (when the label-total parses, the walk stops via
  total; a short page is end ONLY when total is unknown).
- Tribepad JSON-LD carries UNESCAPED quotes in description values —
  json.loads fails; scan fields with anchored regexes
  (`"description"\s*:\s*"(.*)"\s*,\s*"datePosted"`) + a manual
  escape-decoder.
- NUXT __NUXT__ islands: `name:"Career"` → the following
  `content:"..."` is a JS-escaped HTML string — decode via
  json.loads('"'+raw+'"') with a manual fallback; the page must be
  fetched FULL (~900KB; a 300KB truncation looks like an empty SPA).
- MokaHR: list = the init-data SSR blob (HTML-entity JSON); detail =
  POST /api/outer/ats-apply/website/job {orgId, siteId, jobId, locale}
  — PLAINTEXT on regional hosts (hire-r1.mokahr.com) though the
  app.mokahr.com LIST endpoint AES-encrypts. commitment "全职" → Full
  time.
- isolved Hire: the core/jobs/{domainId} endpoint REQUIRES
  ?getParams=<url-encoded JSON> (empty JSON object ok; missing = PHP
  500); one call returns the whole board.
- CWS-Jobs/Findly (m-cloud): JSONP wrapper (strip
  `CWS.jobs.jobCallback(...)`), searchResults[].job carries the FULL
  description HTML inline — greenhouse economics.
