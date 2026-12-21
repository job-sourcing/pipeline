# Distillations S36 — the residence rule, the WAF-retry discipline, and the gitignore 4th member

> Source: session S36 (the role campaign + the P0 mirror incident +
> the GitLab recovery). Each pattern below is RECURRING (already had
> ≥1 prior occurrence in this repo's history when S36 hit it).

## D-S36-K1 — The residence rule (org-side commits are cache, the archive is the residence)

**Pattern**: a runtime file gets committed directly to the org/mirror
repo (e.g. by a lane, by an in-session org clone, or by hand) instead
of being authored in the private archive first. The next
archive→org forward rsync `--delete` WIPES it (S36-open: 2 lane
workflows + 178 manifests + drift wiring, recovered from org git
history). The S26 CSV back-sync comment documented this exact class
in S26 ("31 of 124 CSVs were org-only") — it recurs every time a new
artifact class appears.

**Rule**: every lane-written artifact needs FIVE registrations: (1)
workflow rescue globs, (2) mirror back-sync, (3) checkpoint git-add
pathspecs, (4) **the .gitignore whitelist** (`!ingest/data/<newdir>/`
— the S36 discovery: `git add -A` silently skips ignored files, and a
lane's explicit `git add <dir>` fails LOUDLY under `set -e` — check
BOTH failure modes), (5) a commit path back into the archive. Before
running any mirror sync: verify the archive is not behind the org
(`git log` on both), or you re-create the wipe.

**The tell**: a lane goes red at the CHECKPOINT step, not the work
step, with "The following paths are ignored by one of your
.gitignore files".

## D-S36-K2 — GitLab WAF: retry 5+ times before concluding auth failure

**Pattern**: the HK egress is blocked by GitLab's WAF on ~2/3 of
requests (403 with an HTML body). A single failed attempt looks like
auth failure; S35 concluded "PAT dead" from ~3 attempts and lost a
session of backup redundancy. S36's systematic matrix (10 attempts)
showed: 403-HTML = WAF (retry), 401-JSON = auth, 404 = wrong
namespace. The PAT was valid all along.

**Rule**: WAF-blocked hosts need ≥5 retries with sleep before any
auth conclusion; distinguish by RESPONSE BODY (HTML block page vs
JSON error), not by status code alone. API endpoints and git
transport hit the WAF independently.

## D-S36-K3 — GitHub Actions secrets are libsodium sealed boxes, not RSA

**Pattern**: encrypting a secret with RSA-OAEP against the repo's
public key returns HTTP 422 (Unprocessable Entity) with no useful
error body. The correct primitive: PyNaCl `public.SealedBox(
public.PublicKey(pk_b64))` → `encrypt(value)` → base64. (openssl
pkeyutl "succeeds" locally then 422s server-side — GitHub never
validates the RSA form, it just fails to unseal.)

**Rule**: use PyNaCl for programmatic secret upload; the 422 is the
signature of the wrong primitive, not a permissions problem.

## D-S36-K4 — The probe-census discipline: probe ALL owned keys before "source is thin"

**Pattern**: S36's first probe measured only the 4 free remote-API
aggregators (remoteok/jobicy/remotive/arbeitnow) → "the free tier is
thin" (10 rows). The R1 review probed the OWNED keys sitting in
.env: Adzuna US = 244,124 PM matches; Jooble = 48,640; jobspy-Indeed
live. The conclusion was an artifact of WHICH sources were probed,
not of the source landscape. (Also: remotive was DEAD — 15 fixed
rows — and the S35 assumption it was live was never re-probed.)

**Rule**: before any "source X is thin/dead" claim in a design doc,
enumerate every key in the project's secret store + every in-repo
source module, and probe each. "Thin" claims that drive architecture
need the full census as evidence.

## D-S36-K5 — Multi-line regex contracts: single r""" strings + re.VERBOSE, never implicit concat

**Pattern**: two defects in one module: (a) implicit string
concatenation across `r"""...` pieces mangled into broken Python
(open-string swallowing following lines); (b) multi-line regex
alternatives compile to almost-nothing without `re.VERBOSE` (the
newlines between alternatives are literal otherwise). R3's review
caught (b) mechanically — "naive compile: every alternative except
the last requires a trailing newline".

**Rule**: multi-line regexes = ONE triple-quoted string containing
real newlines, compiled with `re.I | re.VERBOSE`; pin the compile
flags IN THE TEST (patterns + flags travel together). Python-syntax
check every generated module before running its tests.

## D-S36-K6 — Repo normalizers erase punctuation: split BEFORE normalize

**Pattern**: `dedup.normalize_job_title` replaces ALL punctuation
with spaces (commas, dashes, em-dashes). R2's merge-key spec assumed
separator survival ("split specialization tail after the repo
normalizer") — unimplementable: the separators are gone. The test
suite caught it in 2 cases; the fix reorders (raw split → normalize).

**Rule**: before composing string transforms on top of an existing
normalizer, read the normalizer's actual behavior on the separator
characters you plan to split on. Test the composed pipeline on the
documented examples (the design doc's own R4 case).
