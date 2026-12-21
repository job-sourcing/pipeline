#!/usr/bin/env python3
"""build_smb_lookup_sets.py — S48-B the smbSignal lookup-set builder.

The B4 design §4's remaining half (the canon's s46-b4-aggregator-
catchall.md §3.6 join-② + §4; s47-b3-synthesis.md §4.3): classify every
gen-family bundle row's company against the LOCAL-LICENSED company
pools — the census universe — so the catch-all's harvest can tell
"CSLB/DCA/DRE-licensed local company / an FBN-new business / a known
harvest company / a national chain / an unknown local".

THE MECHANISM: every pool's company-name column is normalized by ONE
shared normalizer and hashed (SHA-256 hex) into a vendored, sorted,
gzipped, one-digest-per-line set under ingest/data/census/. The emit
side (role_sweep.py's smbSignal join) computes sha256(norm(company))
per row and does set membership — the SAME normalizer on both sides
(the builder and the emit-side lookup MUST agree or the join silently
matches nothing).

THE NORMALIZER (the decision, S48-B): industry_sweep._company_norm —
lower + dba-split (the BRAND side wins) + punctuation strip + corporate
suffix strip ("Able General Engineering dba Able Plumbing" →
"able plumbing"; "Able Plumbing, Inc." → "able plumbing"). Why NOT
role_sweep's _company_key: that one is the build_ui_bundle identity
SLUG space ("able-plumbing", the 49-pair COMPANY_KEY_VARIANTS map) —
identity for dedupe, not name matching; the registries carry no slug
space and the variant map has no registry-side equivalent. _company_norm
is also the instrument the census cross-match already measured (the
S47-E Phase-1 builder: 4 of the 200 vendored CSLB companies appear in
the harvest by exact _company_norm match — the big mechanical GCs only;
Swinerton the one top-50).

THE CEILING (S44-R2, carried, never hidden): the name-join is a WEAK
instrument. (a) ~40% of the CSLB universe licenses under a PERSON name
(s43-r1: 15,251 Sole Owner rows; DCA pre-excludes the person-name tier
via Indiv/Org=='O'; DRE is corporations-only) — and trade-name vs
legal-name mismatch adds more: the ~60% trade-name ceiling class.
(b) The observed harvest-join: the CSLB pool ↔ harvest dictionary join
hits ~7% (s43-r2 §5 — "by construction NOT in it"); the S47-E slice
measured 4/200 (2%) exact matches, all top mechanical GCs. The signal's
value is the cslb/dca/dre/fbn CONFIRMATIONS it does light up, never the
absence of a match.

THE POOLS (canon sources, READ-ONLY — never modified):
  smb_cslb_names.sha256.gz  cslb-license-master-full.csv.gz
     PrimaryStatus==CLEAR + BusinessPhone (the S47-E denominator base,
     233,427) — column BusinessName
  smb_dca_names.sha256.gz   the 33 verified DCA board masters
     (enumerate_dca.py's exact active-org cut, replicated: Indiv/Org=='O'
     + License Status in {Active, Current}, 203,228) — column
     "Org/Last Name". The canon pools are RUNTIME-ONLY and
     enumerate_dca.py has no output-path CLI (writes into canon only) —
     so per the brief the 33 .tsv.gz masters are parsed directly, the
     same filter the enumerator uses (source-read, not run).
  smb_dre_names.sha256.gz   CurrList-master.csv.gz
     lic_type=='Corporation' (24,172; both statuses stay in — the canon
     enumerator's cut; NBA = non-brokerage-attribute corp, still an
     operating licensed entity) — column lastname_primary (the DRE
     master stores the corporation name in the primary-name field)
  smb_fbn_names.sha256.gz   fbn-la-org-master.tsv.gz
     all 93,551 org FBN statements (the fetch's org cut is already
     applied; every row is FilingType "FBN Statement") — column
     BusinessName (the canon fetch_fbn receipt layout)

Plus ingest/data/census/smb_lookup_manifest.json — per pool: source
file, rows read, names hashed, unique digests, generated_at, the
normalizer id. Re-runnable + deterministic (sorted digests, gzip
mtime=0 — byte-identical reruns on unchanged sources).

Usage:
  python3 audit/s48/census/build_smb_lookup_sets.py            # all 4
  python3 audit/s48/census/build_smb_lookup_sets.py --only cslb,dre
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]                     # /home/z/jsr/repo
CANON = Path("/home/z/sibling/repo/facets/02_job_sourcing")
OUT_DIR = REPO / "ingest/data/census"

sys.path.insert(0, str(REPO / "ingest"))
sys.path.insert(0, str(REPO / "scripts"))
import industry_sweep as _isw              # noqa: E402

# THE shared normalizer — single definition point for builder + emit
# side (role_sweep imports THIS module attribute; the id rides the
# manifest so a future normalizer change is diffable at a glance)
company_norm = _isw._company_norm
NORMALIZER_ID = "industry_sweep._company_norm"

# the canon's own cuts — the cross-checks, never our source of truth
CANON_COUNTS = {"cslb": 233427, "dca": 203228, "dre": 24172, "fbn": 93551}


def digest_name(name: str) -> str:
    """sha256(_company_norm(name)) — the pool-membership digest."""
    return hashlib.sha256(
        company_norm(name).encode("utf-8")).hexdigest()


def digest_set(names) -> set:
    """Fixture/test surface: an iterable of raw names → the digest set
    (the same transform the pools get)."""
    out = set()
    for n in names:
        if company_norm(n):
            out.add(digest_name(n))
    return out


def _write_digests(path: Path, digests: set) -> None:
    """Sorted, one hex per line, gzipped, mtime=0 + NO embedded
    filename in the gzip header (filename="" — the header FNAME field
    would otherwise embed the output path and break byte-determinism).
    """
    data = ("\n".join(sorted(digests)) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        with gzip.GzipFile(filename="", mode="wb",
                           fileobj=f, mtime=0) as gz:
            gz.write(data)


# ── the pool streamers ─────────────────────────────────────────────────────

def _stream_cslb() -> tuple[set, dict]:
    """CLEAR + BusinessPhone (the S47-E [1/5] cut, 233,427) — the
    streaming pattern is build_census_phase1.py's phase_denominator."""
    path = CANON / "data/local_entities/cslb/cslb-license-master-full.csv.gz"
    digests, rows, cut, names = set(), 0, 0, 0
    with gzip.open(path, mode="rt", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            rows += 1
            if (r.get("PrimaryStatus") or "").strip().upper() != "CLEAR":
                continue
            if not (r.get("BusinessPhone") or "").strip():
                continue
            cut += 1                          # the canon 233,427 basis
            nm = r.get("BusinessName") or ""
            if not company_norm(nm):
                continue                    # blank/degenerate names
            names += 1
            digests.add(digest_name(nm))
    return digests, {"rows": rows, "cut": cut, "names": names}


def _stream_dre() -> tuple[set, dict]:
    """lic_type=='Corporation' — the canon enumerate_dre.py cut (both
    Licensed + Licensed NBA stay in). The master carries a few
    non-UTF-8 bytes: errors='replace' (the canon enumerator's own
    handling)."""
    path = CANON / "data/local_entities/dre/CurrList-master.csv.gz"
    digests, rows, cut, names = set(), 0, 0, 0
    with gzip.open(path, "rt", encoding="utf-8", errors="replace",
                   newline="") as f:
        for r in csv.DictReader(f):
            rows += 1
            if (r.get("lic_type") or "").strip() != "Corporation":
                continue
            cut += 1                          # the canon 24,172 basis
            nm = r.get("lastname_primary") or ""   # the corp-name field
            if not company_norm(nm):
                continue
            names += 1
            digests.add(digest_name(nm))
    return digests, {"rows": rows, "cut": cut, "names": names}


def _stream_fbn() -> tuple[set, dict]:
    """All 93,551 org FBN statements (the fetch's org cut is already
    applied; every row is FilingType 'FBN Statement') — BusinessName
    per the canon fetch_fbn receipt layout."""
    path = (CANON / "data/local_entities/la_rolls/"
            "fbn-la-org-master.tsv.gz")
    digests, rows, cut, names = set(), 0, 0, 0
    with gzip.open(path, "rt", encoding="utf-8", errors="replace",
                   newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            rows += 1
            cut += 1                          # the canon 93,551 basis
            nm = r.get("BusinessName") or ""
            if not company_norm(nm):
                continue
            names += 1
            digests.add(digest_name(nm))
    return digests, {"rows": rows, "cut": cut, "names": names}


def _stream_dca() -> tuple[set, dict]:
    """The active-org cut, 203,228 — enumerate_dca.py's exact filter
    replicated over the 33 VERIFIED board masters (verified is not
    True → REFUSED, the truncation doctrine; skipped → not read).
    The canon pools are RUNTIME-ONLY and its enumerator writes into
    canon paths only, so the masters are parsed directly here —
    READ-ONLY, no canon writes, no temp materialization."""
    receipt_path = (CANON / "data/local_entities/dca/"
                    "dca-fetch-receipt.json")
    fetch = json.loads(receipt_path.read_text())
    digests, rows, cut, names = set(), 0, 0, 0
    boards_used = 0
    for b in fetch.get("boards", []):
        if b.get("skipped") or b.get("verified") is not True:
            continue                         # the truncation doctrine
        gz = (CANON / "data/local_entities/dca" /
              f"{b['board']}_Data00.tsv.gz")
        boards_used += 1
        with gzip.open(gz, "rt", encoding="utf-8", errors="replace",
                       newline="") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                rows += 1
                if (r.get("Indiv/Org") or "").strip().upper() != "O":
                    continue
                if (r.get("License Status") or "").strip() \
                        not in ("Active", "Current"):
                    continue
                cut += 1                      # the canon 203,228 basis
                nm = r.get("Org/Last Name") or ""
                if not company_norm(nm):
                    continue
                names += 1
                digests.add(digest_name(nm))
    return digests, {"rows": rows, "cut": cut, "names": names,
                     "boards": boards_used}


POOLS = {                                   # pool key → (file, streamer)
    "cslb": ("smb_cslb_names.sha256.gz", _stream_cslb),
    "dca": ("smb_dca_names.sha256.gz", _stream_dca),
    "dre": ("smb_dre_names.sha256.gz", _stream_dre),
    "fbn": ("smb_fbn_names.sha256.gz", _stream_fbn),
}


def build(only: str = "", out_dir: Path = OUT_DIR) -> dict:
    """Stream → hash → write every requested pool + the manifest.
    Returns the manifest dict (the caller/test may pass out_dir)."""
    keys = [k for k in POOLS if not only or k in
            {s.strip() for s in only.split(",") if s.strip()}]
    manifest = {
        "generated_at": datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"),
        "normalizer": NORMALIZER_ID,
        "pools": {},
    }
    for key in keys:
        fname, streamer = POOLS[key]
        src = {                        # the source file, for the manifest
            "cslb": "cslb/cslb-license-master-full.csv.gz",
            "dre": "dre/CurrList-master.csv.gz",
            "fbn": "la_rolls/fbn-la-org-master.tsv.gz",
            "dca": "dca/<33 verified boards>_Data00.tsv.gz",
        }[key]
        digests, stats = streamer()
        _write_digests(out_dir / fname, digests)
        entry = {
            "source_file": f"canon facets/02_job_sourcing/data/"
                           f"local_entities/{src}",
            "out_file": fname,
            "rows_read": stats["rows"],
            "cut_rows": stats["cut"],
            "names_hashed": stats["names"],
            "unique_digests": len(digests),
        }
        if stats.get("boards"):
            entry["boards"] = stats["boards"]
        canon_n = CANON_COUNTS.get(key)
        if canon_n is not None:
            entry["canon_expected"] = canon_n
            entry["canon_match"] = (stats["cut"] == canon_n)
        manifest["pools"][key] = entry
        print(f"[smb-sets] {key}: rows={stats['rows']:,} "
              f"cut={stats['cut']:,} names={stats['names']:,} "
              f"unique={len(digests):,}"
              + (f" (canon {CANON_COUNTS[key]:,} "
                 f"{'MATCH' if stats['cut'] == canon_n else 'DRIFT'})"
                 if canon_n else ""))
    (out_dir / "smb_lookup_manifest.json").write_text(
        json.dumps(manifest, indent=1) + "\n")
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", default="",
                    help="comma-separated pool keys (cslb,dca,dre,fbn)")
    args = ap.parse_args()
    m = build(only=args.only)
    bad = [k for k, v in m["pools"].items()
           if v.get("canon_expected") and not v.get("canon_match")]
    if bad:
        print(f"[smb-sets] WARNING: canon-count drift on {bad} — "
              "re-check the filter before trusting the join")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
