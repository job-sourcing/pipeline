# Curious Refuge jobs board — the S51 verdict (2026-10-30)

**Source:** curiousrefuge.com/ai-jobs-board (via the ariellebridget/curious-refuge-archive GitHub repo).

**What it is:** a Squarespace marketing shell + HubSpot submit-form + an
Elfsight widget. The archive's own scraper docstring is explicit: actual
job listings live in the MEMBERS-ONLY Circle portal spaces (Job Board /
DNA Premium Jobs — free-tier login required). The two Notion links on the
public page are JS shells (19KB, "Notion" title; content loads via the
internal API) and appear to be submit-a-job pages, not the board.

**What the archive contains:** community metadata (15k+ member profile
files, contactable_members.jsonl 420KB, ad library, digests) — NOT job
listings. No jobs_board/*.json carries rows (only page metadata:
elfsight_widgets, notion_links, pricing_tiers).

**Pipeline verdict:**
- The board itself: LOGIN-WALLED for listings (the free-tier community
  account is the unlock — an owner ask; with a login the Circle API
  spaces are scrapable, the archive's api_dump shows the internal API
  shape: /api/v1/community/... with member auth).
- The archive's REAL near-term value: (a) the member directory = a
  who's-who of AI-filmmaking practitioners (companies/agencies in
  disguise — cross-referenceable for the production-company discovery),
  (b) the AI_Tools_Index / AI_Tool_Mentions_By_Post digests = GenAI
  tool discovery signal (aggregator-class company names).
- Follow-up: mine download/AI_Tools_Index.md + contactable_members.jsonl
  for company names; defer the authenticated board scrape to an owner
  decision (a throwaway free login).
