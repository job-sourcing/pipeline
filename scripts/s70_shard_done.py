#!/usr/bin/env python3
"""s70_shard_done.py — print 1 if the harvest shard's state reports
done, else 0. Usage: s70_shard_done.py <shard> <shards>"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
p = REPO / "ingest/data/jobs/_state" / f"shard{sys.argv[1]}of{sys.argv[2]}.json"
try:
    s = json.loads(p.read_text())
except Exception:                                            # noqa: BLE001
    print("0")
    raise SystemExit(0)
print("1" if s.get("done") else "0")
