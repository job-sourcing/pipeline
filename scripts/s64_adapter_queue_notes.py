#!/usr/bin/env python3
"""s64_adapter_queue_notes.py — merge the S64 adapter-research findings
into adapter_queue.json (the one-off adapter queue's research layer).

The findings (measured this round):
  phenom  — /sitemap.xml lists every posting (snowflake 400, adobe 278,
            cisco 1225 via a sitemapINDEX with 3 children; king only 2
            /job/ URLs; niantic's sitemap serves an empty shell) → the
            phenom-sitemap adapter IS implemented (fetcher-side).
  icims   — careers.arm.com/sitemap.xml: 382 /job/ + 141 /employment/
            pages (the icims-sitemap pattern); booking.com's sitemap has
            no job URLs; the rest queued for per-site sitemap checks.
  eightfold — /api/apply/v2/jobs → 400 "reload", /api/search/jobs → 401
            (session-gated); the boards are micron.eightfold.ai /
            qualcomm domains — queued for the XHR-with-session research.
  avature — careers.servicenow.com/synopsys: the /search-jobs form —
            queued for the form API research.
  successfactors (SAP) — queued.
"""
import json
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
QUEUE = REPO / "ingest/data/tech_directory/adapter_queue.json"

NOTES = {
    "phenom": {
        "adapter": "phenom-sitemap (IMPLEMENTED in s61_tech_directory.py)",
        "verified": {"Snowflake": 400, "Adobe": 278, "Cisco": 1225},
        "partial": {"King": 2, "Niantic": 0},
        "method": "GET /sitemap.xml (+ children when sitemapindex); "
                  "one /job/ URL per posting, title rides the path",
    },
    "icims": {
        "adapter": "icims-sitemap (pattern measured on Arm — implement "
                   "the same sitemap walk as a fetcher)",
        "verified": {"Arm": 382 + 141},
        "queued": ["AMD", "Atlassian", "Booking.com", "Loom"],
        "method": "GET /sitemap.xml; count /job/ + /employment/ URLs",
    },
    "eightfold": {
        "adapter": "QUEUED — the API is session-gated",
        "measured": "POST /api/apply/v2/jobs → 400 'reload'; "
                    "/api/search/jobs → 401 (micron.eightfold.ai)",
        "queued": ["Micron", "Qualcomm"],
        "next": "the XHR-with-session research (the spa-shell carries "
                "the CSRF/token material — needs a browser-like fetch "
                "chain or the sitemap form on the eightfold domains)",
    },
    "avature": {
        "adapter": "QUEUED — the /search-jobs form API",
        "measured": "careers.servicenow.com is avature-hosted "
                    "(avature.net/talentcommunity links)",
        "queued": ["ServiceNow", "Synopsys"],
        "next": "the avature search POST form (site-specific; probe the "
                "network tab shapes)",
    },
    "successfactors": {
        "adapter": "QUEUED — SAP careers (careers.sap.com)",
        "next": "the SuccessFactors API/ODATA probe",
    },
    "teamtailor-custom": {
        "adapter": "teamtailor JSON-feed (IMPLEMENTED pattern: "
                   "GET https://<custom-domain>/jobs.json — jsonfeed 1.1)",
        "verified": {"Blackwall": "200 jsonfeed"},
        "partial": {"ManoMano": "SPA shell on /jobs.json — the SPA "
                                "variant needs the internal API"},
        "queued": ["Mynt", "Spendesk", "Voi"],
    },
}


def main() -> int:
    q = json.loads(QUEUE.read_text())
    boards = q.setdefault("boards", {})
    # annotate each board with its platform's research note
    plat_of = {}
    for name, v in boards.items():
        plat_of.setdefault(v.get("platform", ""), []).append(name)
    for plat, note in NOTES.items():
        for name in note.get("queued", []) + list(
                note.get("verified", {})) + list(note.get("partial", {})):
            if name in boards:
                boards[name]["queue_note"] = (
                    f"[S64] platform={plat}: {note['adapter']}")
    q["_research"] = {"updated": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                               time.gmtime()),
                      "platforms": NOTES}
    QUEUE.write_text(json.dumps(q, indent=1))
    print(f"[notes] merged the S64 research into {QUEUE} "
          f"({len(boards)} boards, {len(NOTES)} platform notes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
