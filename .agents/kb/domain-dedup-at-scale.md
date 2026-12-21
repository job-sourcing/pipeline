# Deep domain reference (moved verbatim from SKILL.md §9 — read on demand). — Deduplication strategy at scale

## 9. Deduplication Strategy at Scale

### Why dedup matters more as you scale

At 1,140 jobs (the integrated run in this research), naive title+company dedup removed 56 entries (~5%). At 100K jobs across LinkedIn + Indeed + Glassdoor + ATS APIs, expect 30-50% duplication because:
- Same job posted on LinkedIn + Indeed + Glassdoor simultaneously
- Same job reposted by company every 30 days (ghost jobs)
- Same job scraped by aggregators from multiple sources

### Dedup strategies (in order of robustness)

**Level 1 — Exact match on (title_lower, company_lower)**
```python
key = (title.strip().lower(), company.strip().lower())
```
- Catches: same job reposted by same company on same board
- Misses: same job on different boards with slight title variation
- At 1,140 jobs: removed 56 dupes (5%)

**Level 2 — URL-based dedup**
```python
# Normalize URL: strip query params, trailing slash, lowercase host
url = url.split('?')[0].rstrip('/').lower()
```
- Catches: same job URL scraped from multiple sources
- Misses: same job with different URLs (LinkedIn URL vs Indeed URL)
- At 1,140 jobs: 1 duplicate URL group found

**Level 3 — Fuzzy title + company matching**
```python
# Use rapidfuzz or similar
from rapidfuzz import fuzz
# similarity > 85 on title AND exact company match
```
- Catches: "Senior Software Engineer" vs "Sr. Software Engineer"
- False positive risk: high — test on your data

**Level 4 — Job content fingerprinting**
```python
# Hash of (company, normalized title, location, salary_range_if_present)
# This is what commercial aggregators (TheirStack, Coresignal) do internally
import hashlib
fingerprint = hashlib.md5(f"{company}|{normalized_title}|{location}|{salary}".encode()).hexdigest()
```
- Catches: same job reposted across boards with different titles but same location + salary
- Most robust but requires normalization of all fields first

**Level 5 — LLM-based semantic dedup (advanced)**
- Use Claude/GPT to ask "are these two job postings the same role?"
- Useful for catching reposts where everything except the description is different
- Cost: ~$0.01 per comparison at Claude Sonnet pricing
- Use only for high-value pairs where Level 1-4 disagree

### Recommended dedup pipeline

1. **First pass:** Level 1 (exact title+company) — removes obvious dupes
2. **Second pass:** Level 2 (URL normalization) — removes cross-source URL dupes
3. **Third pass:** Level 4 (content fingerprint) — catches reposts with slight variations
4. **Manual review queue:** for Level 3 (fuzzy) disagreements, surface to user

### Cross-source identity at scale

At 100K+ jobs across 10+ sources, you'll need a job identity service:
- Maintain a `jobs` table with `source`, `source_id`, `title`, `company`, `location`, `salary`, `posted_date`, `url`
- Maintain a `job_identities` table mapping (source, source_id) → canonical_job_id
- When ingesting a new job, check if any existing job has matching fingerprint (Level 4) within ±7 days posted_date
- If match, link to existing canonical_job_id
- If no match, create new canonical_job_id

This is what TheirStack, Coresignal, and other aggregators do internally. It's a 4-8 week engineering project to build correctly.

---
