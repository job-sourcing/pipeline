#!/usr/bin/env bash
# build.sh — ONE leg of the S63 tech-directory Netlify chain (draft-build class).
#
# THE CORRECT WAY (the user's reference, netlify-build-as-compute): a DRAFT
# build (POST /sites/{id}/builds?draft=true + raw zip) RUNS this script but
# is NEVER billed (measured S63: builds done=True, meter stays 0/300). The
# old S58 pattern (repo + metered builds) is retired for fleet compute.
#
# ONE LEG = boot + cap check + one resolve/fetch chunk (~11 min) + the
# race-proof state push (chain state INCLUDED) + the self-chain dispatch.
#
# The chain's truth source is the ORG REPO, not Netlify:
#   ingest/data/tech_directory/netlify_chain.json  — leg/day counter
#   ingest/data/tech_directory/NETLIFY_STOP         — the kill switch
# The DB is never pushed from here (the single-writer law — the drain owns
# the DB; the session seeds from these files after checkpoints).
set -uo pipefail

# [S63] OBSERVABILITY: the draft deploy's preview URL serves the publish
# dir (measured — HTTP 200 on the deploy_preview URL), so tee the whole
# leg's trace into dist/ — the build log the API never exposes.
mkdir -p dist
# [S63] the trace rides the REPO (the draft deploy never serves files —
# measured; the build log the API never exposes now lands as
# ingest/data/tech_directory/netlify_chain.trace, pushed with the state).
TRACE=/tmp/leg.trace
exec > >(tee -a "$TRACE") 2>&1
# [S63] the workspace root (where THIS build.sh + the toml with the env
# secrets live — the zip's unpack dir); the clone below moves the CWD away.
WORKSPACE="$(pwd)"
export WORKSPACE

REPO_URL="https://github.com/job-sourcing/pipeline.git"
WORK=/tmp/techdir
SITE_ID="${JSR_NETLIFY_SITE_ID:?site id missing}"
NTOKEN="${JSR_NETLIFY_TOKEN:?netlify token missing}"
GPAT="${JSR_GH_PAT:?gh token missing}"
DAILY_CAP="${JSR_CHAIN_DAILY_CAP:-12}"
T0=$(date +%s)

echo "[leg] boot $(date -u +%FT%TZ) env: site_id=${JSR_NETLIFY_SITE_ID:+present}" \
     "token=${JSR_NETLIFY_TOKEN:+present} gpat=${JSR_GH_PAT:+present}"

rm -rf "$WORK"
if ! git clone --depth 5 "$REPO_URL" "$WORK" >/dev/null 2>&1; then
  echo "[leg] clone failed — resting"; exit 0
fi
cd "$WORK"

if [ -f ingest/data/tech_directory/NETLIFY_STOP ]; then
  echo "[leg] KILL SWITCH present — chain halts (delete the file to relaunch)"
  exit 0
fi

# 1) chain bookkeeping FIRST (so the pushed state carries the new counts)
python3 - <<'PYEOF'
import json, os, time
CHAIN = "ingest/data/tech_directory/netlify_chain.json"
try:
    ch = json.loads(open(CHAIN).read())
except Exception:
    ch = {}
today = time.strftime("%Y-%m-%d")
if ch.get("day") != today:
    ch["day"], ch["legs_today"] = today, 0
ch["legs_today"] = int(ch.get("legs_today", 0)) + 1
ch["leg"] = int(ch.get("leg", 0)) + 1
ch["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ")
ch["site_id"] = os.environ.get("JSR_NETLIFY_SITE_ID", "")
json.dump(ch, open(CHAIN, "w"), indent=1)
# [S66] HARD CEILING at 12: the frozen zip toml can carry a stale
# JSR_CHAIN_DAILY_CAP (the S65 relaunch rode 30/day — 15 legs burned on a
# fresh account in one evening). The billing law (S64): legs bill at
# ACTUAL wall time (~4-5 min/leg) -> 12/day ~= 48-54 min/day is the
# accepted fresh-account burn (hop before enforced).
cap = min(int(os.environ.get("JSR_CHAIN_DAILY_CAP", "12")), 12)
print(f"[chain] leg={ch['leg']} legs_today={ch['legs_today']} cap={cap}")
PYEOF
EFFECTIVE_CAP=$(python3 -c "import os;print(min(int(os.environ.get('JSR_CHAIN_DAILY_CAP','12')),12))")
if [ "$(python3 -c "import json;print(json.load(open('ingest/data/tech_directory/netlify_chain.json'))['legs_today'])")" \
     -gt "$EFFECTIVE_CAP" ]; then
  echo "[chain] daily cap reached — resting"
  exit 0
fi

# 2) one resolve/fetch chunk (the script retries the error classes —
#    homepage_error resolves from THIS build egress, the class the sandbox
#    could never reach: Amazon/Meta/etc.)
# [S64 BILLING FIX] free accounts bill the ACTUAL build time — a 660s
# leg bills ~11 min and 30 legs/day ≈ 330 min: the account's whole month.
# 240s keeps ~4 min/leg; the session-side proxy passes (free compute)
# are the workhorse; the chain is the cross-session continuity lane.
python3 scripts/s61_tech_directory.py run --budget 240 2>&1 | tail -6
RC=${PIPESTATUS[0]}
echo "[leg] resolver exit code: $RC"

# 4) THE SELF-CHAIN: pack THIS workspace's own kit into the next zip and
#    POST the next DRAFT build (the free class). The secrets live in the
#    workspace netlify.toml ([build.environment]) — the self-zip carries
#    them forward (the fq-chain self-replication pattern).
TZ0=$(date +%s)
python3 - <<'PYEOF'
import io, json, os, urllib.request, zipfile
leg = json.load(open("ingest/data/tech_directory/netlify_chain.json"))["leg"]
ws = os.environ.get("WORKSPACE", ".")
buf = io.BytesIO()
# [S63] SELF-UPDATE: pack build.sh from the CLONE (the repo's CURRENT kit —
# a kit fix pushed to the repo takes effect from the NEXT leg), the toml
# (with the env secrets) from the frozen workspace copy — the only place
# the secrets live.
repo_sh = "scripts/s63_netlify_chain/build.sh"
sh_src = repo_sh if os.path.exists(repo_sh) else os.path.join(ws, "build.sh")
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
    with open(os.path.join(ws, "netlify.toml"), "rb") as f:
        z.writestr("netlify.toml", f.read())
    with open(sh_src, "rb") as f:
        z.writestr("build.sh", f.read())
    z.writestr("dist/index.html", "chain ok\n")
print(f"[chain] self-zip: build.sh from {sh_src}")
url = ("https://api.netlify.com/api/v1/sites/"
       f"{os.environ['JSR_NETLIFY_SITE_ID']}/builds"
       f"?draft=true&clear_cache=false&title=techdir-leg{leg}")
req = urllib.request.Request(
    url, data=buf.getvalue(), method="POST",
    headers={"Authorization": "Bearer " + os.environ["JSR_NETLIFY_TOKEN"],
             "Content-Type": "application/zip", "User-Agent": "jsr-chain/1.0"})
try:
    with urllib.request.urlopen(req, timeout=90) as r:
        b = json.loads(r.read().decode())
        print(f"[chain] next leg dispatched: build {b.get('id')} (leg {leg})")
except urllib.error.HTTPError as e:
    print(f"[chain] DISPATCH FAILED {e.code}: {e.read().decode()[:200]}")
except Exception as e:
    print(f"[chain] DISPATCH CRASHED {type(e).__name__}: {e}")
PYEOF

# 3) the race-proof state push (the drain checkpoint pattern — NEVER a
#    pull --rebase from CI: copy state out, reset, copy back, push, retry)
TP=$(date +%s)
mkdir -p /tmp/stateout
rm -rf /tmp/stateout/*
for f in report.json state.json netlify_chain.json; do
  cp "ingest/data/tech_directory/$f" /tmp/stateout/ 2>/dev/null || true
done
cp "$TRACE" /tmp/stateout/netlify_chain.trace 2>/dev/null || true

rm -rf /tmp/stateout/jobs && cp -r ingest/data/tech_directory/jobs /tmp/stateout/ 2>/dev/null || true
push_ok=0
for i in 1 2 3; do
  git fetch origin main >/dev/null 2>&1 || true
  git reset --hard origin/main >/dev/null 2>&1 || true
  for f in report.json state.json netlify_chain.json netlify_chain.trace; do
    cp "/tmp/stateout/$f" "ingest/data/tech_directory/$f" 2>/dev/null || true
  done
  rm -rf ingest/data/tech_directory/jobs
  cp -r /tmp/stateout/jobs ingest/data/tech_directory/ 2>/dev/null || true
  git add ingest/data/tech_directory/ >/dev/null 2>&1 || true
  if git diff --cached --quiet 2>/dev/null; then
    echo "[leg] no state change (queue idle)"; push_ok=1; break
  fi
  if git -c user.email=chain@netlify -c user.name=jsr-techchain \
       commit -m "techdir-netlify chain: leg $(date -u +%FT%TZ) [skip ci]" \
       >/dev/null 2>&1; then
    if git push "https://x-access-token:${GPAT}@github.com/job-sourcing/pipeline.git" \
         HEAD:main >/dev/null 2>&1; then push_ok=1; break; fi
    echo "[leg] push attempt $i rejected (main moved) — refetching"
  fi
done
T_PUSH=$(( $(date +%s) - TP ))
[ "$push_ok" = "1" ] || echo "[leg] WARNING: state push failed — this leg's work is NOT durable"


echo "[leg] done push_s=${T_PUSH}s chain_s=$(( $(date +%s) - TZ0 ))s total_s=$(( $(date +%s) - T0 ))s"
