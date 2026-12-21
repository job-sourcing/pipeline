#!/usr/bin/env python3
import sys
sys.path.insert(0, '/home/z/work/jsr/audit/s51_genai/tools')
from bnews import bnews

QUERIES = [
    'Reve image generation shutdown OpenAI',
    'WIRED 70-person AI image startup',
    '"Underdog" image generation privacy startup',
    'AI image editing loneliness startup signal',
    'Higgsfield image generation company',
    '"Black Forest Labs" careers OR hiring OR team',
    'responsible copyright AI image generator startup',
]

for q in QUERIES:
    print(f"\n########## QUERY: {q}")
    try:
        for t, l, s, d in bnews(q, 5):
            print(f"- [{s} {d[:11]}] {t[:100]}\n    {l[:130]}")
    except Exception as e:
        print("ERR", e)
