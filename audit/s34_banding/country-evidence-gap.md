# S34 finding (open for S35) — the country-evidence gap: foreign-labeled rows ship in the US-scoped bundle

> Status: MEASURED FACTS + framed decision, NOT yet decided. This is
> the S35 design-round input. Discovered while closing the S34 review
> residual "32 non-US banded rows" (which decomposed into this much
> larger population). Numbers from export #42 state (2026-10-14).

## 1. The measured facts

- **2,177 foreign-labeled rows** (21.4% of the 10,165-row bundle) ship
  in `*_us_fulltime.csv` with non-US country labels:
  Singapore 444, Germany 254, UK 250, HK 112, Australia 97, NL 82,
  Japan 79, France 78, South Korea 71, Malaysia 67, Spain 59, …
  By company: jd 575 (89% of its rows), airwallex 351, tencent 184,
  okx 168, beone 121, popmart 100, ankerus 68, canadiansolar 67.
- Plus 184 "US"-format rows (US rows, short-form country string —
  normalization only), 191 blank-country rows (unclassified), 22
  "Remote"-label rows.
- Only 32 of the foreign-labeled rows carry h1b bands (the S34
  review's residual — a subset of this population).

## 2. Why they ship (the mechanism)

The export country gate (D-S26-5, s26_export_refresh.py
`_feed_foreign`) excludes a row ONLY when its LAST FEED record
carries an explicit non-matching country. These 2,177 rows' feed
records are COUNTRY-SILENT (the feed country field is blank — jd's
Lumos feed, airwallex's ashby feed, etc.); the CSV `country` column
is derived from LOCATIONS (Singapore/Germany/…) via the D-S28-1
evidence chain. The gate's doctrine "unclassified ≠ foreign" treats
feed-silence as unclassified → the row ships; the column then labels
it foreign. **The gate and the column use different evidence
sources and disagree.**

## 3. The contradiction with stated policy

D-S25-2: "explicitly-foreign-SITED rows stay out (the user can
re-loosen if they want Singapore-remote too)". The bundle is named
`*_us_fulltime`. Yet 21% of it is foreign-labeled — and the UI
country facet deliberately labels them (D-S28-1's facet map). Seven
e2e audits did not flag this (the audit's unexported check uses the
same feed-evidence logic as the gate — consistent blind spot).

## 4. The decision to make (S35 design round)

- **Option A — tighten (policy-conformant):** the gate treats the
  country COLUMN (or any explicit country evidence in the record's
  chain) as exclusion evidence when the feed is silent. ~2,177 rows
  drop from the CSVs/bundle; bundle → ~7,988 US-labeled rows. UI
  country facet loses the foreign slices. Risk: over-exclusion where
  the locations-derived label is wrong (a US-remote row mislabeled
  from a stale location string) — needs a mislabel audit first
  (sample the rows' location strings).
- **Option B — spec-amend (practice-conformant):** declare the bundle
  "US-anchored, foreign-labeled rows visible by design" — the UI
  facet is the filter; the name `*_us_fulltime` describes the WATCH's
  scope, not the row filter. The h1b-band-on-foreign-row question
  then resolves per-row (bands describe the company's US LCA
  population — keep, with the audit string).
- **Option C — split:** keep foreign rows in the CSVs but flag
  `countryScope=foreign` so the UI defaults to US-only with an
  opt-in toggle.
- Each option needs: row-level mislabel audit (sample 50), UI
  behavior check (what the facet actually shows today), and the
  user's product intent ("US remote-friendly jobs at Chinese global
  companies" — is a Singapore office row at JD noise or signal?).

## 5. Sub-decisions riding along

1. **h1b bands on non-US rows** (32 rows): whichever option wins,
  either drop (A) or document (B/C) — never silent.
2. **"US"-format normalization** (184 rows): canonicalize to
  "United States" at export — uncontroversial, do regardless.
3. **Blank-country rows** (191): psi/catl/okx class — the D-S28-1
  fallback chain already handles these for the facet; decide whether
  the gate should treat "locations give no country signal" as
  unclassified-keep (current) — keep, most are US boards.

**Process note:** apply the S34 protocol (kb §33): fact base is this
file → design doc with options → sub-agent review → decide → rollout
behind a cell-diff-style gate (the row-population change in Option A
needs its own diff gate: expected drops = 2,177±mislabel).
