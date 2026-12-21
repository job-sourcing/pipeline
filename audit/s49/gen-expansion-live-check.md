# S49-B: the gen all-roles expansion — fetcher-level live check

Run: `python3 audit/s49/gen_expansion_live_check.py` — every gen-mode fetcher called directly (per-call 90s alarm, one pass), the original S49-B agent never ran these.

| source | rows | verdict | sample titles | notes |
|---|---|---|---|---|
| yc | 879 | ok | Rust Engineer, Distributed Systems<br>Staff Software Engineer, Product Innovation | gen: 19-role yc.com slug set through the live WaasJobListingsPage data-page island + the 6 WaaS city pages (pre-stamped); the pm /jobs/l/product-manager leg is skipped for gen |
| hn | 261 | ok | Full-Stack Software Engineer<br>lead | gen: the UNFILTERED who-is-hiring thread-walk (keywords='', num_results=1000, pre-stamped) |
| wwr_rss | 95 | ok | AI Data Quality Specialist - AI Trainer<br>Front-End Developer | gen: the all-jobs main feed /remote-jobs.rss |
| muse | 0 | error:HTTPError | — | gen: category dropped — the all-jobs US firehose, 24-page cap. **Not a gen regression:** pm-mode `fetch_muse()` returns the identical `error:HTTPError` from this host — the documented CloudFront HK geo-block (403, fail-soft locally, live from the Azure/GHA lane) |
| talent | 119 | ok | Engineer<br>Structural Engineer / Design Engineer | gen: the 6-query all-roles sweep (engineer/designer/data/sales/marketing/operations), rid=tal:{view-id} |
| himalayas | 600 | ok | Data Analyst Internship<br>Senior Solutions Engineer, Enterprise (Canada) | gen: the client-side PM filter OFF — every titled row of the 30-page firehose |
| l0_gen | 8161 | ok:jd=8134/8161 | Field Customer Quality & Warranty Engineer - Energy Storage <br>Senior Technical Specialist – Embedded Cybersecurity & Diagn | local: the all-roles board-corpus projection with corpus JDs (desc store join) — no network |

## project_l0_gen desc coverage (the F-check)

- rows: 8161
- description_source=corpus: 8134 (99.67%)
- description_source=none: 27
- verdict: PASS (>=95%)

Timing: pre-optimization the merge ladder on this input (seed 15,717 staleness-bounded + l0 8,161) exceeded the 300s harness cap; post the by_key dict-indexing (audit/s49/merge_ladder_timing.py) the full pipeline runs ~20s (budget ~120s).
