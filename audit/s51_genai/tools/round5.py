#!/usr/bin/env python3
import sys
sys.path.insert(0, '/home/z/work/jsr/audit/s51_genai/tools')
from bnews import bnews

QUERIES = [
    '"Invoke" Stable Diffusion company',
    '"Glif" AI apps',
    '"Segmind"',
    '"getimg.ai" OR "getimg"',
    '"Lexica" image',
    '"Claid" OR "Let\'s Enhance" AI',
    '"TensorPix"',
    '"Deep-Image" upscaler',
    '"Pebblely"',
    '"Caspa AI"',
    '"Booth AI" OR "Booth.ai"',
    '"Mokker"',
    '"Presti" AI furniture',
    '"Botika"',
    '"Spyne" AI photography',
    '"Pixelcut"',
    '"Alpaca" AI Photoshop artists',
    '"Immersity AI"',
    '"NovelAI"',
    '"Yodayo"',
    '"Wonder" AI art app Codeway',
    '"HeadshotPro" OR "Aragon AI"',
    '"PhotoAI" Pieter Levels',
    '"Try It On AI" OR "Secta"',
    '"Kittl" AI design',
    '"Visual Electric"',
    '"Vectorizer.ai"',
    '"Spawning" AI',
    '"ComfyUI" company OR funding',
    '"Novita" OR "DeepAI" OR "Modelslab" image API',
    'site:startupfortune.com image startups',
    'site:techcrunch.com AI image startup 2026',
]

for q in QUERIES:
    print(f"\n########## QUERY: {q}")
    try:
        for t, l, s, d in bnews(q, 4):
            print(f"- [{s} {d[:11]}] {t[:100]}\n    {l[:130]}")
    except Exception as e:
        print("ERR", e)
