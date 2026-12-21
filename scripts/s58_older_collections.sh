#!/usr/bin/env bash
# S58: the older-collection harvest — the 4x slug-headroom lane.
# S57 scanned the 16 newest collections (2024-51 → 2026-51). The remaining
# ~12 years of CC collections each hold a DIFFERENT sample of the web: every
# tenant whose career page was crawled in 2017-2023 and is still live today
# is a long-tail slug the newest crawls never saw.
#
# The seek harvester makes each collection ~3 min (binary search over the
# sorted cluster.idx), so the whole back-catalogue is affordable.
set -u
OUT=${OUT:-/tmp/s58/seek}
mkdir -p "$OUT"
cd /home/z/work/jsr

echo "=== enumerate candidate collections (HEAD on cluster.idx) ==="
CANDIDATES=""
for y in 2024 2023 2022 2021 2020 2019 2018 2017 2016; do
  for w in $(seq 1 53); do
    printf "CC-MAIN-%s-%02d\n" "$y" "$w"
  done
done > /tmp/s58_candidates.txt
n=0
while read -r col; do
  code=$(timeout 12 curl -s -o /dev/null -w "%{http_code}" -r 0-0 \
    "https://data.commoncrawl.org/cc-index/collections/$col/indexes/cluster.idx")
  if [ "$code" = "206" ]; then echo "$col LIVE"; CANDIDATES="$CANDIDATES $col"; n=$((n+1)); fi
done < /tmp/s58_candidates.txt
echo "=== $n live older collections ==="
echo "$CANDIDATES" | tr ' ' '\n' | grep -v '^$' > "$OUT/older_collections.txt"
cat "$OUT/older_collections.txt" | wc -l

echo "=== harvest ==="
for c in $CANDIDATES; do
  [ -f "$OUT/seek_$c.json" ] && { echo "[skip] $c"; continue; }
  echo "=== $c $(date -u +%H:%M:%S)"
  python3 scripts/s57_cc_seek.py --col "$c" --out "$OUT" --download 2>&1 | tail -3
  echo "--- done $c $(date -u +%H:%M:%S)"
done
echo "=== OLDER HARVEST COMPLETE $(date -u +%H:%M:%S)"
python3 - <<'EOF'
import json, glob
from collections import defaultdict
u = defaultdict(set)
for p in sorted(glob.glob('/tmp/s58/seek/seek_*.json')):
    for n, v in json.load(open(p)).items():
        u[n].update(v)
json.dump({n: sorted(v) for n, v in u.items()},
          open('/tmp/s58/seek/UNION_OLDER.json', 'w'))
print("UNION:", {n: len(v) for n, v in
                 sorted(u.items(), key=lambda x: -len(x[1]))})
print("total:", sum(len(v) for v in u.values()))
EOF
