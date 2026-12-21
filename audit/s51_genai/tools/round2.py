#!/usr/bin/env python3
import sys
sys.path.insert(0, '/home/z/work/jsr/audit/s51_genai/tools')
from gnews import gnews

QUERIES = [
    '"AI image" startup Germany OR Berlin',
    '"AI image" startup London OR UK',
    '"AI image" startup Israel',
    '"AI image" startup France OR Paris',
    '"AI image" startup Canada OR Toronto',
    '"AI image" startup Korea OR Japan',
    'Y Combinator "image generation" OR "image generator"',
    '"image generation" API startup',
    '"AI photo" startup raises',
    '"AI headshots" startup',
    '"AI product photography" startup',
    '"AI game assets" OR "AI textures" startup',
]

for q in QUERIES:
    print(f"\n########## QUERY: {q}")
    try:
        for t, l, s, d in gnews(q, 12):
            print(f"- [{s}] {t} ({d[:11]})")
    except Exception as e:
        print("ERR", e)
