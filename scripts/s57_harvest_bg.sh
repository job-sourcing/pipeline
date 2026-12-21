#!/usr/bin/env bash
# S57: the broad multi-collection harvest — all 26 vendor-domain ATS
# namespaces × the newest collections (idx downloaded, 113MB each, deleted
# after). Runs in background; per-collection checkpoint JSON so a restart
# resumes. Logs to /tmp/s57/harvest.log.
set -u
OUT=/tmp/s57/seek
mkdir -p "$OUT"
cd /home/z/work/jsr
COLS="CC-MAIN-2026-51 CC-MAIN-2026-47 CC-MAIN-2026-43 CC-MAIN-2026-39 \
CC-MAIN-2025-51 CC-MAIN-2025-47 CC-MAIN-2025-43 CC-MAIN-2025-39 \
CC-MAIN-2025-35 CC-MAIN-2025-30 CC-MAIN-2025-26 CC-MAIN-2025-21 \
CC-MAIN-2025-17 CC-MAIN-2025-12 CC-MAIN-2025-08 CC-MAIN-2024-51"
for c in $COLS; do
  [ -f "$OUT/seek_$c.json" ] && { echo "[skip] $c"; continue; }
  echo "=== $c $(date -u +%H:%M:%S)"
  python3 scripts/s57_cc_seek.py --col "$c" --out "$OUT" --download 2>&1 | tail -30
  echo "--- done $c $(date -u +%H:%M:%S) slugs=$(python3 -c "
import json,sys
try:
    d=json.load(open('$OUT/seek_$c.json')); print(sum(len(v) for v in d.values()))
except Exception: print('FAIL')")"
done
echo "=== HARVEST COMPLETE $(date -u +%H:%M:%S)"
python3 - <<'EOF'
import json, glob
from collections import defaultdict
u = defaultdict(set)
for p in sorted(glob.glob('/tmp/s57/seek/seek_*.json')):
    for n, v in json.load(open(p)).items():
        u[n].update(v)
json.dump({n: sorted(v) for n, v in u.items()}, open('/tmp/s57/seek/UNION.json', 'w'))
print("UNION:", {n: len(v) for n, v in sorted(u.items(), key=lambda x: -len(x[1]))})
print("total:", sum(len(v) for v in u.values()))
EOF