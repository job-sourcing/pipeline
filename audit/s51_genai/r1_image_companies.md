# R1: GenAI IMAGE-Generation Company Discovery (Global, ex-China)

> Research agent task: exhaustive list of companies whose CORE product is generative AI for image generation
> (text-to-image, image editing/upscaling/inpainting). Model labs + application layer + API providers.
> Excluding China-HQ companies (covered by CN agent).
>
> STATUS: Round 1-2 complete (news-search based). Verification round pending.

## Seed companies (given by mission, all confirmed active via news)
Black Forest Lab, Midjourney, Ideogram, Recraft, Stability AI, Playground AI, Leonardo.ai

---

## Candidate pool (accumulating; verification pending)

**Confirmed active via 2025-2026 news:**
- Black Forest Labs — Freiburg, DE — FLUX models; $300M @ $3.25B (Dec 2025); Flux 3 + API (Oct 2026)
- Stability AI — London, UK — Stable Diffusion; $76M fresh funding (Aug 2026)
- Ideogram — Toronto, CA — t2i; Ideogram 4.0 (2026), Canvas editor
- Krea — krea.ai — Krea 2 Raw/Turbo, Krea 3 Ultra (Oct 2026)
- Higgsfield — US — image/video genAI; Nvidia+TCV investment (Oct 2026)
- BRIA — Tel Aviv, IL — licensed/ethical visual genAI; $24M Series A (Getty-backed)
- Photoroom — Paris, FR — AI photo editing; raising at $500-600M valuation
- Runware — US — image inference API; $50M (Dec 2025)
- Midjourney — SF, US — AI image editor launch (Oct 2026)
- Canva — Sydney, AU — first-party image model (Oct 2026) [BORDERLINE: design platform w/ genAI line]
- Pixflux.AI — new AI image editing platform for ecommerce (Oct 2026)
- BioRender — Toronto, CA — AI agent for scientific research images [BORDERLINE]

**Dead/acquired (from news):**
- Reve — SF, US — image gen (Reve 2.0, Mar 2026) — SHUT DOWN after OpenAI investment (2026) → acquired/acqui-hired by OpenAI

**From Zapier 2026 listicle:** bfl.ai, ideogram.ai, leonardo.ai, lumalabs.ai, krea.ai, midjourney.com, recraft.ai, reve.com (dead), grok.com/xAI, meta.ai, openai.com (platforms)

## (verification table comes after all rounds)

## Discovery Trail

### Working search mechanisms (sandbox constraints)
- Google News RSS: WORKS (primary; headline search over news media)
- Bing News RSS: WORKS (direct article URLs; use mkt=en-US)
- Direct curl of content sites: MOSTLY WORKS (Zapier OK; Cloudflare-protected: demandsage, nerdschalk, wikiwand, alternativeto 403)
- Wikipedia API: RATE-LIMITED (429, shared IP) — retry with backoff
- BLOCKED/broken: Google web search (CAPTCHA), Bing web search (cross-contaminated results from shared egress IP — serves OTHER agents' queries!), DDG (network blocked), Brave (captcha), Qwant (403), Ecosia (Cloudflare), Mojeek/Yahoo (network blocked), searx.be (Anubis JS challenge stuck), r.jina.ai (IP reputation block)
- agent-browser (isolated session): works for JS pages; shared daemon needs --session flag

### Round 1 queries (Google News RSS)
1. "AI image generation startup raises" — 20+ hits: Stability, BFL, BRIA, Ideogram, Reve, Runware, Jasper, Luma, PixVerse(video-excl), Pangram(detection-excl)
2. "text-to-image" startup funding — Reve, Jasper, BRIA, Ideogram, Stability
3. "AI image" startup Series A — BFL, Reve, Runware, Ideogram + WIRED "70-person AI image startup" (likely Midjourney)
4. AI image generator startup launch — Canva model, Pixflux.AI, Pollo AI (video-excl)
5. "Midjourney alternative" — listicles: DemandSage(14), Beebom(12), Recraft V4, Leonardo
6. AI upscaler startup funding — ALL HITS = "Upscale AI" (AI networking co — NOT image; exclude, name collision)
7. "AI image editing" startup — ImagenAI ($30M), Krea, Pixflux.AI, Midjourney editor

### Round 2 queries (Google News RSS, regional)
8. Germany/Berlin — BFL only
9. London/UK — nothing new (BFL spillover)
10. Israel — BRIA, Pomvom (recognition, not gen — excl), PetaPixel "New AI Image Generator Startup Takes 'Responsible' Approach to Copyright" (Sep 2025 — likely BRIA or similar; chase)
11. France/Paris — Photoroom funding, LeCun startup (not image)
12. Canada/Toronto — Ideogram (4.0, Canvas), BioRender
13. Korea/Japan — nothing image-gen specific
14. YC image generation — nothing specific
15. "image generation" API startup — BFL API, xAI API (platform), Canva model, Reve 2.0
16. "AI photo" startup raises — Photoroom
17. "AI headshots" startup — listicles only, no co names in headlines
18. "AI product photography" — listicles
19. "AI game assets/textures" — Tripo (3D, CN — cross-ref)
