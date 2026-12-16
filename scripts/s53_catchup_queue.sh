#!/bin/bash
# s53_catchup_queue.sh — the SERIALIZED catch-up queue (the F6 law:
# ONE writer on the shared cache at a time — the parallel-spike
# clobber class caught live; parallel legs on one working copy drop
# each other's rows via read-modify-write races).
# Durable legs; the cache commits between phases (git-is-disk).
set -u
cd /home/z/work/jsr-tmp
run_leg() {
  local fam="$1" legs="$2" tport="${3:-direct}"
  for i in $(seq 1 "$legs"); do
    echo "=== $tport leg $i/$legs family=$fam $(date -u +%FT%TZ) ==="
    timeout 660 python3 scripts/jd_refetch.py \
      --family "$fam" --transport "$tport" \
      --max-rows 400 --budget-seconds 540 || echo "leg rc=$?"
    sleep 15
  done
}
run_leg pm 3 direct
run_leg dmm 4 direct
run_leg gen 2 direct
git add ingest/data/roles/jd_cache.d ingest/data/roles/jd_refetch_*.json \
    ingest/data/roles/jd_refetch*.md 2>/dev/null || true
git -c user.name="session-s53" -c user.email="s53@session" commit -q -m "S53-B catch-up: direct legs (serialized — the F6 single-writer law) [skip ci]" || true
TOKEN=$(cat /home/z/work/.token)
git push -q origin main 2>&1 | tail -1
# the transport-stuck class: the fc relay legs (1 per family)
run_leg pm 1 fc_relay
run_leg dmm 1 fc_relay
run_leg gen 1 fc_relay
git add ingest/data/roles/jd_cache.d ingest/data/roles/jd_refetch_*.json \
    ingest/data/roles/jd_refetch*.md 2>/dev/null || true
git -c user.name="session-s53" -c user.email="s53@session" commit -q -m "S53-B catch-up: fc_relay legs (the transport-stuck class) [skip ci]" || true
git push -q origin main 2>&1 | tail -1
echo "=== queue done $(date -u +%FT%TZ) ==="
