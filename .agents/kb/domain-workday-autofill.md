# Deep domain reference (moved verbatim from SKILL.md §7 — read on demand). — Workday application autofill

## 7. Application Autofill — The Workday Problem

The single biggest unsolved gap in personal job-search automation is **Workday multi-page auto-completion**.

### Why it's hard
- Workday applications have 5+ pages with screening questions
- Each page is a React SPA — fields are dynamically rendered
- Screening questions are company-specific (yes/no, multiple choice, free text)
- No commercial tool (Simplify, JobWizard, Huntr, LoopCV, etc.) reliably completes Workday flows end-to-end

### The build opportunity

Indie developers are building local-LLM Chrome extensions (Reddit r/buildinpublic, Mar 2026):
1. Chrome extension detects Workday application page
2. Local LLM (Qwen 2.5 7B/14B via Ollama) reads page HTML
3. LLM fills fields based on user's resume + screening question patterns
4. User clicks "Next" to advance
5. LLM continues until submission

**Stack recommendation:**
- Chrome Extension Manifest V3
- Ollama + Qwen 2.5 7B Instruct (runs locally, no cloud API costs)
- Playwright for local testing
- SQLite for saving common answers per company

**Build time:** 2-4 weeks for a working personal version.

### For other ATSs

| ATS | Autofill status | Best tool |
|-----|----------------|-----------|
| Greenhouse | ✅ Solved | Simplify Copilot (free, 4.9★/3,700 reviews) |
| Lever | ✅ Solved | Simplify Copilot |
| iCIMS | ✅ Solved | Simplify Copilot |
| Taleo | ✅ Solved | Simplify Copilot |
| Ashby | ✅ Solved | Simplify Copilot |
| SmartRecruiters | ✅ Solved | Simplify Copilot |
| Workday | ❌ **Unsolved** | Build it (gap) |

---
