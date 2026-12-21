#!/usr/bin/env python3
import sys
sys.path.insert(0, '/home/z/work/jsr/audit/s51_genai/tools')
from bnews import bnews

QUERIES = [
    'Midjourney competitors AI image',
    'Recraft AI company',
    '"Playground AI"',
    '"NightCafe"',
    '"Leonardo AI" Canva',
    '"Scenario" AI game assets',
    '"Vizcom"',
    '"Flair AI" product photos',
    '"Magnific" upscaler Freepik',
    '"Topaz Labs"',
    '"fal.ai" OR "fal ai"',
    'Replicate image models company',
    '"Lightricks"',
    '"Photoroom" company',
    '"hotpot.ai"',
    '"OpenArt" AI',
    '"StarryAI" OR "Wombo"',
    '"Lensa" OR "Prisma Labs"',
    '"Picsart" generative',
    '"Runware"',
]

for q in QUERIES:
    print(f"\n########## QUERY: {q}")
    try:
        for t, l, s, d in bnews(q, 6):
            print(f"- [{s} {d[:11]}] {t[:110]}")
    except Exception as e:
        print("ERR", e)
