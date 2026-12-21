# S16 Deep E2E Audit — 23 companies (2026-09-24)

> **The ask:** "check anything in flight ... close all the remaining gaps
> and issues ... check any other CN global companies that we haven't
> included but should, then fully audit all the current process again
> e2e from data collection, processing to enrichment, and check data
> quality issues, and make sure upstream you are not missing anything,
> and downstream you are not leaving data on the table for what can be
> potentially joined / enriched."
>
> **Driver:** `scripts/s16_deep_audit.py` (13 dimensions, live fetches).
> Result: **195/195 PASS.** (The first run showed 194/195 with a
> persistent-looking xpeng telemetry 404 — root cause was a driver bug:
> D9 iterated LABELS ('xpeng') where the greenhouse SLUG is
> 'xpengmotors'; D8 used the slug map and worked. Fixed: labels ≠
> slugs; D9 has its own map.)

## Summary

| Dimension | Scope | Result |
|---|---|---|
| D1 invariants | all 23 | GREEN ×23 |
| D2 chain spot-audit | 2 random rows × 23 | PASS ×23 |
| D3 LI join sanity | 23 | PASS (bands + small-n hand-verify) |
| D4 h1b band coverage | 23 | honest gates hold |
| D5 state convergence | 23 watches | state == dump == list.status for all 23 |
| D6 freshness | 23 | all < 8 days |
| D7 roster coherence | watch/h1b/artifacts | 23 / 23 / 23 |
| D8 dialect replay (LIVE) | 14 boards re-derived | PASS (±15% churn tolerance) |
| D9 office telemetry | 10 greenhouse boards | PASS ×10 (after the label≠slug fix) |
| D10 timeType columns | shein/weride/tplink/pony | PASS |
| D11 UPSTREAM live parity | gea + alibaba re-listed | PASS (gea 172 vs live 178; alibaba 47/47, all 4 hosts) |
| D12 DOWNSTREAM headroom | 23 | 67% card utilization; findings below |
| D13 column hygiene | 23 CSVs | 0 issues |

## The round's finds & fixes (audit-the-change)

1. **Alibaba Cloud careers host globally DEAD** — `careers-alibabacloud.com`
   NXDOMAIN at Google AND Cloudflare DNS (Status 3, not egress-local).
   The live host is `careers.alibabacloud.com` (same Lumos API + cookie
   flow). **AND it INVERTED the transport requirement**: the new host
   405-rejects chrome-impersonated POSTs but serves plain requests
   (the Akamai-gated hosts are the reverse). Fix: per-host transport
   selection (`_PLAIN_HOSTS`). Result: alibaba 10 → 47 US rows
   (+37 recovered), 4/4 hosts reached, complete=true.
2. **Netflix one-fetch convergence COMPLETE** — the S15 pending item
   resolved: scheduled run #51 shows **364 active, 0 pending** (the
   ~369 target minus board churn). JD continues the same bounded-rate
   drain (200 pending at leg caps — tomorrow's cron continues).
3. **`--li-variants` comma containment** — legal-name card strings
   ("GE Appliances, a Haier company") broke the comma-separated flag
   (0 cards silently). Fix: the space-rejoin split heuristic + pins.
   Live-caught on the GEA index: 0 → 77 cards.
4. **Empty-state files broke the chain on 0-LI-surface boards** —
   moonshot (0 cards): no signals.jsonl → titlesearch refused → INV-4
   failed. Fix: the signals file is STATE (corroborate creates it
   empty); the titlesearch precondition checks existence, not
   truthiness; s10_invariants tolerates legitimately-missing files.
5. **The h1b quarter-label footgun (my own)** — dispatched h1b with
   calendar-style quarters ("2025Q4") but the DOL files are
   FY-named → all four quarters soft-skipped (+0 rows, harmless
   no-op thanks to dedup). Re-dispatched with `recent=6` → GREEN,
   +252 filings (didi 42 / gotion 87 / weride 81 / pony 30 / tcl 4 /
   tplink 8; gea/xpeng/faradayfuture/moonshot honestly 0).
6. **Census undercount class** — Gotion looked like 1 US job under a
   crude token filter; the production ladder's US state-token rung
   correctly keeps 136 (Manteno IL plant hiring dominates). Lesson
   re-confirmed: census estimates are for triage; the ladder + pins
   are the truth.

## Downstream headroom (D12 — "data on the table")

- **Corpus join utilization: 2,409/3,581 cards (67%)**. hit_indexed
  total 212 (cards exist but greedy-1:1 consumed — cross-host duplicate
  roles, esp. alibaba's 34), no_card 1,573 (honest — the boards'
  postings genuinely absent from LI), blocked 4 (retry heals).
- **similarJobs edges: 10,125** total across the corpus (the free
  role-similarity graph — workday boards only; ATS boards carry none).
- **h1b: 1,286+ banded rows from 10,937 filings.** New-board bands:
  gotion 14/136, pony 7/9, weride 3/8, didi 1/9; tcl/tplink under the
  n≥3-pool gate (4/8 filings — honest). GEA's 0-filing extract is the
  one observation worth a P3 follow-up: GE Appliances is a large
  employer — the filing entity may not contain "GE APPLIANCES"
  (e.g. a different legal name); revisit the needle set at the next
  quarterly extract.
- **Questionnaires**: 8 definitions / 53 questions for GEA (the only
  new workday-class board); ATS boards carry none by platform design.

## Upstream completeness (D11)

- GEA live board 178 global vs dump 172 US rows (6 foreign classified
  via countryfilter — parity holds at the 85% churn floor).
- Alibaba 4/4 hosts reached (the DNS-dead era is over); 47/47 parity.
- All 14 dialect-replayed boards within ±15% of the pinned counts
  (shein 16 vs 17 = churn; boards live-move).

## The roster after this round (23 companies)

workday: nvidia · netflix · tencent · jd · **gea** —
greenhouse: anthropic · baidu · byd · neteasegames · shein · **xpeng** ·
**faradayfuture** · **didi** · **tcl** · **gotion** — ashby: openai ·
**moonshot** — lever: **weride** — workable: **tplink** · **pony** —
custom: bytedance · alibaba · tripcom.

New adapter classes (both public one-call JSON APIs, directory-scale
future coverage: 1,964 live lever boards + workable's surface):
**lever** (structured ISO country codes, categories.commitment
timeType, createdAt epoch-ms) and **workable** (structured full-name
country, employment_type, telecommuting flag, multi-site locations[]).

Census verdicts with evidence (excluded/probed list):
`ingest/data/ats_seed/s16_census/findings.md` — Xiaomi/Lenovo/DJI/
WuXi/NIO/Polestar are MEDIUM (JS apps or Phenom/iCIMS/Beisen — future
adapter candidates); Huawei NO-US-ish; HoYoverse's greenhouse board is
empty; the "honor" greenhouse board is a US home-care company (NOT the
phone maker).
