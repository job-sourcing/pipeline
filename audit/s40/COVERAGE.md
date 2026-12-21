# S40 COVERAGE — the fold-regraded envelope

> Regenerated 2026-10-19T22:51:29Z by scripts/s40_regrade.py from the lane #5 bundle (ran_at 2026-10-15T19:22:20Z, original rows_kept 5026). Offline fold — lane #6 validates the same grading on live fetches.

## Headline

- rows_kept: 5,026 → **4256** (nontech-bucketed 770 — every drop recorded in pm_dropped.csv, recoverable, and re-evaluated by lane #6 with restored JDs)
- ▲ pending: 2,556 → **749** (17% of the envelope)
- grades now live: `tech_seed` 1482, `jd_strong_marker` 658, `agency:repost` 639, `no_sector_evidence` 556, `bank_tech_division` 249, `jd_weak_x2` 179, `bank_review` 178, `tech_seed_jd_strong` 53, `division:technical` 52, `g3_jd_override` 29, `payer_tech_lean` 28, `division:aws` 20, `payer_review` 15, `yc_startup` 13

## Per-source kept rows

| source | kept |
|---|---|
| adzuna | 1369 |
| careerjet | 1004 |
| jooble | 496 |
| indeed | 423 |
| dice | 268 |
| gj | 237 |
| board | 189 |
| findwork | 97 |
| li | 54 |
| muse | 46 |
| builtin | 17 |
| talent | 16 |
| himalayas | 15 |
| yc | 12 |
| jobicy | 4 |
| wellfound | 4 |
| hn | 3 |
| remoteok | 1 |
| arbeitnow | 1 |

## The ▲ residual queue

749 rows stay pending by design: 104 UNKNOWN (opaque keys), low-confidence triage verdicts (291 companies gated), and bank/payer review re-pends. The next iteration surface: JD re-fetch (Fix A restores seed JDs) + the 338 long-desc rows the lane grades on full text.
