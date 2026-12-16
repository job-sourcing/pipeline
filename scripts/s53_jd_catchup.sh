#!/bin/bash
# s53_jd_catchup.sh — the one-time JD-cache catch-up spike (S53-B).
# Repeated durable legs per family (400 rows / 9 min each — every leg
# writes through the shard store + a full state file, so a sandbox
# death loses at most one leg). Direct transport from the HK sandbox
# (the org lane's direct transport works from here — same class).
# Usage: nohup bash scripts/s53_jd_catchup.sh <family> <legs> >> /tmp/s53_catchup_<family>.log 2>&1 &
set -u
FAM="${1:?family (pm|dmm|gen)}"
LEGS="${2:?leg count}"
cd /home/z/work/jsr-tmp
for i in $(seq 1 "$LEGS"); do
  echo "=== leg $i/$LEGS family=$FAM $(date -u +%FT%TZ) ==="
  timeout 660 python3 scripts/jd_refetch.py \
    --family "$FAM" --transport direct \
    --max-rows 400 --budget-seconds 540 || echo "leg rc=$? (continuing)"
  # politeness between legs (the 1.5s/row sleep is inside; a beat
  # between legs keeps the source-side rate flat)
  sleep 20
done
echo "=== catchup done family=$FAM $(date -u +%FT%TZ) ==="
