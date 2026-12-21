"""[S49-B verify] the gen-expansion fetcher-level live check.

The original S49-B agent parameterized six fetchers + project_l0_gen but
never ran them live. This harness calls each gen-mode fetcher DIRECTLY
(per-call 90s alarm, try/except — a crash is a fixable regression, a
verdict is recorded honestly), prints rows + a 2-title sample + the
verdict string, computes the project_l0_gen desc coverage (>=95%
required), and writes audit/s49/gen-expansion-live-check.md.

Keyless curl_cffi fetchers; politeness sleeps are inside the fetchers.
One pass only. Usage: python3 audit/s49/gen_expansion_live_check.py
"""
import signal
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO / "ingest"))
sys.path.insert(0, str(REPO / "scripts"))

import role_sweep as rs  # noqa: E402

CALLS = [
    ("yc", lambda: rs.fetch_yc(family="gen")),
    ("hn", lambda: rs.fetch_hn(family="gen")),
    ("wwr_rss", lambda: rs.fetch_wwr(family="gen")),
    ("muse", lambda: rs.fetch_muse(family="gen")),
    ("talent", lambda: rs.fetch_talent(family="gen")),
    ("himalayas", lambda: rs.fetch_himalayas(family="gen")),
    ("l0_gen", rs.project_l0_gen),
]

NOTES = {
    "yc": ("gen: 19-role yc.com slug set through the live "
           "WaasJobListingsPage data-page island + the 6 WaaS city "
           "pages (pre-stamped); the pm /jobs/l/product-manager leg is "
           "skipped for gen"),
    "hn": ("gen: the UNFILTERED who-is-hiring thread-walk "
           "(keywords='', num_results=1000, pre-stamped)"),
    "wwr_rss": "gen: the all-jobs main feed /remote-jobs.rss",
    "muse": ("gen: category dropped — the all-jobs US firehose, "
             "24-page cap. NOT a gen regression: pm-mode fetch_muse() "
             "returns the identical error:HTTPError from this host — "
             "the documented CloudFront HK geo-block (fail-soft "
             "locally, live from the Azure/GHA lane)"),
    "talent": ("gen: the 6-query all-roles sweep (engineer/designer/"
               "data/sales/marketing/operations), rid=tal:{view-id}"),
    "himalayas": ("gen: the client-side PM filter OFF — every titled "
                  "row of the 30-page firehose"),
    "l0_gen": ("local: the all-roles board-corpus projection with "
               "corpus JDs (desc store join) — no network"),
}


class CallTimeout(Exception):
    pass


def _alarm(sig, frame):  # noqa: ARG001
    raise CallTimeout("90s per-call guard")


signal.signal(signal.SIGALRM, _alarm)

results = []
for name, fn in CALLS:
    t0 = time.time()
    signal.alarm(90)
    try:
        rows, verdict = fn()
        err = ""
    except CallTimeout as exc:
        rows, verdict, err = [], "timeout", str(exc)
    except Exception as exc:                        # noqa: BLE001
        rows, verdict, err = [], "crash", f"{type(exc).__name__}: {exc}"
    finally:
        signal.alarm(0)
    dt = time.time() - t0
    titles = [r.get("title", "")[:60] for r in (rows or [])[:2]]
    results.append((name, rows or [], verdict, titles, dt, err))
    print(f"[live] {name:10s} rows={len(rows or []):>5} "
          f"verdict={verdict!r} ({dt:.1f}s)"
          + (f" ERR={err}" if err else "")
          + (f" sample={titles}" if rows else ""))

# desc coverage (step 6): corpus rows whose id is present in the desc
# store — what fraction got description_source="corpus"
l0_rows = next(r for name, r, *_ in results if name == "l0_gen")
n_corpus = sum(1 for r in l0_rows if r.get("description_source") == "corpus")
n_none = sum(1 for r in l0_rows if r.get("description_source") == "none")
cov_pct = (100.0 * n_corpus / len(l0_rows)) if l0_rows else 0.0
print(f"\n[live] project_l0_gen rows={len(l0_rows)} "
      f"desc=corpus {n_corpus} ({cov_pct:.2f}%) | desc=none {n_none}")

md = ["# S49-B: the gen all-roles expansion — fetcher-level live check",
      "",
      "Run: `python3 audit/s49/gen_expansion_live_check.py` — every "
      "gen-mode fetcher called directly (per-call 90s alarm, one pass), "
      "the original S49-B agent never ran these.",
      "",
      "| source | rows | verdict | sample titles | notes |",
      "|---|---|---|---|---|"]
for name, rows, verdict, titles, dt, err in results:
    samp = "<br>".join(t.replace("|", "/") for t in titles) or "—"
    note = NOTES.get(name, "")
    if err:
        note += f" **ERR: {err}**"
    md.append(f"| {name} | {len(rows)} | {verdict} | {samp} | {note} |")
md += ["",
       f"## project_l0_gen desc coverage (the F-check)",
       "",
       f"- rows: {len(l0_rows)}",
       f"- description_source=corpus: {n_corpus} "
       f"({cov_pct:.2f}%)",
       f"- description_source=none: {n_none}",
       f"- verdict: {'PASS (>=95%)' if cov_pct >= 95 else 'FAIL (<95%)'}",
       "",
       "Timing: pre-optimization the merge ladder on this input "
       "(seed 15,717 staleness-bounded + l0 8,161) exceeded the 300s "
       "harness cap; post the by_key dict-indexing "
       "(audit/s49/merge_ladder_timing.py) the full pipeline runs "
       "~20s (budget ~120s).",
       ""]
out = REPO / "audit/s49/gen-expansion-live-check.md"
out.write_text("\n".join(md), encoding="utf-8")
print(f"\n[live] wrote {out}")
