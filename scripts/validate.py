#!/usr/bin/env python3
"""validate.py — validate every JSON under a directory (the ship lane's
last gate before the public UI). Mirrors s49_ship_explorer.sh's inline
validation block so the workflow can carry it as a file (heredoc-free).
"""
import json
import pathlib
import sys

data = pathlib.Path(sys.argv[1])
checked = 0
for p in sorted(data.glob("*.json")) + sorted((data / "desc").glob("*.json")):
    json.loads(p.read_text(encoding="utf-8"))
    checked += 1
print(f"validated {checked} JSON files under {data}")
