# Deep domain reference (moved verbatim from SKILL.md §11 — read on demand). — Environment notes (S8-era; verify freshness)

## 11. Environment Notes for Future Sessions

*(Cross-session process survival rules — timeouts, persistence, subagents —
live in §A4. This section keeps only the concrete environment facts.)*

### Python environment (refreshed 2026-08-30)

- Sandbox base: Python 3.12 with `requests`, `httpx`, `lxml`, `playwright`
  1.57 (+ Chromium at `/home/z/.cache/ms-playwright/`), `requests-cache`
  pre-installed. Everything else is EPHEMERAL — reinstall per session.
- Project bootstrap (authoritative copy in `HANDOFF.md` §2):
  ```bash
  cd <repo>/ingest
  pip install --break-system-packages -e ".[dev,jobspy]"   # or bash bootstrap.sh
  pip install --break-system-packages curl_cffi playwright-stealth
  python3 -m pytest -q        # suite count is pinned in HANDOFF §2
  ```
- Node ≥20 needed for the LLM seam (`ingest/llm/*.mjs`); the z-ai SDK is
  vendored at `ingest/vendor/z-ai-web-dev-sdk/` (no npm install).
- The jobspy PyPI gotcha: the package is `python-jobspy`, NOT `jobspy`
  (bare name = unrelated Redis job-queue package).

### Chrome binary location

Playwright Chromium at `/home/z/.cache/ms-playwright/chromium-{ver}/chrome-linux64/chrome`;
symlink to `/usr/local/bin/chromium` (and `/usr/local/bin/chrome`) for
SeleniumBase if needed.

### Z-AI CLI for web research

```bash
z-ai function -n web_search -a '{"query": "...", "num": 10}' -o out.json
z-ai function -n page_reader -a '{"url": "..."}' -o out.json
```
`page_reader` returns navigation noise for SPA sites (LinkedIn, Glassdoor)
— use `curl` on raw GitHub READMEs / API docs instead.
LLM calls from the sandbox hit 429 rate limits for hours at a time — the
pipeline's D3 degrade policy (fail-open, keep scanning) is the correct
posture; verify LLM features live only after a backoff window.
