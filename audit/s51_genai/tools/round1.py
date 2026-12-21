#!/usr/bin/env python3
"""Run several Google News RSS queries, print compact results."""
import sys
sys.path.insert(0, '/home/z/work/jsr/audit/s51_genai/tools')
from gnews import gnews

QUERIES = [
    '"text-to-image" startup funding',
    '"AI image" startup Series A',
    'AI image generator startup launch',
    '"Midjourney alternative"',
    'AI upscaler startup funding',
    '"AI image editing" startup',
]

for q in QUERIES:
    print(f"\n########## QUERY: {q}")
    try:
        for t, l, s, d in gnews(q, 15):
            print(f"- [{s}] {t} ({d[:11]})")
    except Exception as e:
        print("ERR", e)
