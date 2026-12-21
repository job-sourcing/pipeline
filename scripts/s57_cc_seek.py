#!/usr/bin/env python3
"""s57_cc_seek.py — the binary-search Common Crawl harvester (S57).

THE PROBLEM: the S56 driver downloads each collection's cluster.idx in full
(300-600MB × 131 collections = ~50GB — impossible on this disk, and 10x the
bytes that matter).

THE INSIGHT: cluster.idx is PLAIN TEXT sorted by SURT urlkey, one line per
cdx.gz block:  `{urlkey} {timestamp}\\t{filename}\\t{offset}\\t{length}\\t{n}`.
Because it is sorted, the entries for one platform's SURT prefix form ONE
contiguous byte range — which a binary search over Range requests locates in
~17 small reads (a 500MB file → log2(500MB/32KB) ≈ 14 probes). Then only the
cdx.gz blocks those entries name are fetched. Per (collection, platform) the
cost is ~20 × 32KB + the platform's own slice — a ~1000x reduction.

Usage:
  python3 scripts/s57_cc_seek.py --col CC-MAIN-2026-51 --out /tmp/s57/seek
  python3 scripts/s57_cc_seek.py --list-collections
"""
from __future__ import annotations
import argparse, gzip, json, os, re, sys, time, zlib, urllib.request
from collections import defaultdict

IDX = ("https://data.commoncrawl.org/cc-index/collections/"
       "{col}/indexes/cluster.idx")
SEG = ("https://data.commoncrawl.org/cc-index/collections/"
       "{col}/indexes/{seg}")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
WINDOW = 32768

# ── platform spec ───────────────────────────────────────────────────────────
# (name, [(surt-prefix, mode)])  modes:
#   path   → slug = path component 1 (boards.greenhouse.io/{slug})
#   path2  → slug = path component 2 (…/v1/boards/{slug})
#   path3  → slug = path component 3 (…/posting-api/job-board/{slug})
#   sub    → slug = the first host label after the platform domain
#   sub-wd → workday: the tenant label, skipping wd\d+ instance labels
PLATFORMS = [
    ("greenhouse", [("io,greenhouse,boards)", "path"),
                    ("io,greenhouse,job-boards)", "path"),
                    ("eu,greenhouse,boards)", "path"),
                    ("eu,greenhouse,job-boards)", "path"),
                    ("io,greenhouse,boards-api)", "path2")]),
    ("lever", [("co,lever,jobs)", "path"), ("eu,lever,jobs)", "path"),
               ("co,lever,api)", "path2")]),
    ("ashby", [("com,ashbyhq,jobs)", "path"),
               ("com,ashbyhq,api)", "path3")]),
    ("workable", [("com,workable,apply)", "path"),
                  ("com,workable,", "sub")]),
    ("bamboohr", [("com,bamboohr,", "sub")]),
    ("icims", [("com,icims,", "sub")]),
    ("workday", [("com,myworkdayjobs,", "sub-wd")]),
    # the PAIR form: 'tenant|wdN' — the instance is IN the crawl, which is
    # the whole wdN-resolution problem solved at harvest time (the bare
    # tenant needs 12 guesses; the pair needs one request)
    ("workday_pair", [("com,myworkdayjobs,", "sub-wd-pair")]),
    ("ultipro", [("com,ultipro,", "sub"), ("com,ukghc,", "sub")]),
    ("taleo", [("net,taleo,", "sub")]),
    ("sapsf", [("com,sapsf,", "sub")]),
    ("smartrecruiters", [("com,smartrecruiters,jobs)", "path"),
                         ("com,smartrecruiters,api)", "path3"),
                         ("com,smartrecruiters,", "sub")]),
    # personio's real shape: {slug}.jobs.personio.de (the 2026 form)
    ("personio", [("de,personio,jobs,", "sub3"),
                  ("com,personio,jobs,", "sub3"),
                  ("de,personio,", "sub")]),
    ("teamtailor", [("com,teamtailor,", "sub")]),
    # JazzHR moved to {slug}.applytojob.com
    ("jazzhr", [("com,applytojob,", "sub")]),
    ("breezy", [("com,breezy,", "sub")]),
    ("recruitee", [("com,recruitee,", "sub")]),
    ("pinpoint", [("com,pinpointhq,", "sub")]),
    ("trakstar", [("com,trakstar,hire,", "sub3")]),
    # rippling: ats.rippling.com/{org}/jobs
    ("rippling", [("com,rippling,ats)", "path")]),
    # mokahr (China): app.mokahr.com/social-recruitment/{org}/…
    ("mokahr", [("com,mokahr,app)", "path2")]),
    ("isolved", [("com,isolvedhire,", "sub")]),
    ("tribepad", [("com,tribepad,", "sub")]),
    ("talentadore", [("com,talentadore,careers,", "sub3")]),
    ("jobvite", [("com,jobvite,", "sub")]),
    ("successfactors", [("com,successfactors,", "sub")]),
]

INFRA = frozenset("""
www api app apply admin blog cdn static assets docs help support status
staging dev test mail smtp autodiscover ns1 ns2 vpn sso login auth dashboard
remote webmail ftp git jenkins jira wiki redirect go links careers news
jobs job boards board embed v0 v1 v2 posting-api job-board company companies
robots.txt sitemap.xml favicon.ico
""".split())

SLUG_OK = re.compile(r"^[a-z0-9][a-z0-9._-]{1,62}$")


def _req(url: str, *, rng: str | None = None, timeout: float = 90,
         tries: int = 3) -> bytes:
    for a in range(tries):
        try:
            h = dict(UA)
            if rng:
                h["Range"] = f"bytes={rng}"
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:                      # noqa: BLE001
            if a == tries - 1:
                raise
            time.sleep(2 + 2 * a)
    return b""


def idx_size(col: str) -> int:
    """cluster.idx byte size (a 1-byte Range at the end → Content-Range)."""
    local = _LOCAL.get(col)
    if local:
        return os.path.getsize(local)
    url = IDX.format(col=col)
    h = dict(UA)
    h["Range"] = "bytes=0-0"
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=60) as r:
        cr = r.headers.get("Content-Range") or ""
        if "/" in cr:
            return int(cr.rsplit("/", 1)[1])
        body = r.read()
        return len(body)          # no Range support: whole file came back


# a locally-downloaded idx (the broad multi-platform scan path: one 113MB
# sequential download beats ~35s/prefix of network binary searching)
_LOCAL: dict[str, str] = {}


def use_local_idx(col: str, path: str) -> None:
    _LOCAL[col] = path


def download_idx(col: str, path: str, tries: int = 3) -> int:
    """Stream the whole cluster.idx to `path`. Returns bytes written."""
    url = IDX.format(col=col)
    for a in range(tries):
        try:
            req = urllib.request.Request(url, headers=dict(UA))
            n = 0
            with urllib.request.urlopen(req, timeout=600) as r, \
                    open(path, "wb") as f:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
                    n += len(chunk)
            return n
        except Exception as e:                      # noqa: BLE001
            if a == tries - 1:
                raise
            time.sleep(5 + 5 * a)
    return 0


def _read_window(col: str, off: int, n: int = WINDOW) -> bytes:
    off = max(0, off)
    local = _LOCAL.get(col)
    if local:
        with open(local, "rb") as f:
            f.seek(off)
            return f.read(n)
    return _req(IDX.format(col=col), rng=f"{off}-{off+n-1}", timeout=60)


def _first_line_after(buf: bytes, pos: int) -> tuple[int, str] | None:
    """First COMPLETE line starting at/after pos in buf → (end_offset, urlkey)."""
    i = buf.find(b"\n", pos)
    if i < 0:
        return None
    j = buf.find(b"\n", i + 1)
    if j < 0:
        return None
    line = buf[i + 1:j].decode("utf-8", "replace")
    if not line:
        return None
    return j, line.split(" ", 1)[0]


def _key_at(col: str, off: int) -> str:
    """The urlkey of the first complete line at/after byte offset `off`."""
    buf = _read_window(col, off)
    if not buf:
        return "\xff" * 4          # past EOF → sorts last
    got = _first_line_after(buf, 0)
    if got is None:
        # a single long line: widen the window
        buf = _read_window(col, off, WINDOW * 4)
        got = _first_line_after(buf, 0)
    return got[1] if got else "\xff" * 4


def bisect_prefix(col: str, prefix: str, size: int) -> int:
    """Smallest byte offset whose line's urlkey >= prefix."""
    lo, hi = 0, size
    for _ in range(60):
        if hi - lo <= 1:
            break
        mid = (lo + hi) // 2
        k = _key_at(col, mid)
        if k < prefix:
            lo = mid
        else:
            hi = mid
    return hi


def seek_range(col: str, prefix: str, size: int) -> tuple[int, int]:
    nxt = prefix[:-1] + chr(ord(prefix[-1]) + 1)
    return bisect_prefix(col, prefix, size), bisect_prefix(col, nxt, size)


IDX_RE = re.compile(r"^(\S+)\s+(\d{14})\t(\S+)\t(\d+)\t(\d+)")


def idx_entries(col: str, lo: int, hi: int) -> list[tuple[str, int, int]]:
    out: list[tuple[str, int, int]] = []
    if hi <= lo:
        return out
    local = _LOCAL.get(col)
    step = 4 << 20
    for off in range(lo, hi, step):
        end = min(off + step, hi) - 1
        if local:
            with open(local, "rb") as f:
                f.seek(off)
                blob = f.read(end - off + 1)
        else:
            blob = _req(IDX.format(col=col), rng=f"{off}-{end}",
                        timeout=120)
        for line in blob.decode("utf-8", "replace").splitlines():
            m = IDX_RE.match(line)
            if m:
                out.append((m.group(3), int(m.group(4)), int(m.group(5))))
    return out


def gunzip_members(blob: bytes) -> list[bytes]:
    out, pos = [], 0
    while pos < len(blob):
        d = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            out.append(d.decompress(blob[pos:]))
        except zlib.error:
            break
        unused = d.unused_data
        if not unused:
            break
        pos = len(blob) - len(unused)
    return out


def slug_of(urlkey: str, mode: str) -> str | None:
    host, _, path = urlkey.partition(")")
    labels = host.split(",")
    if mode == "sub-wd-pair":
        rest = labels[2:]
        if not rest:
            return None
        cand = rest[-1].strip()
        if re.fullmatch(r"wd\d+", cand) or cand in INFRA:
            return None
        # the instance label(s) precede the tenant: com,myworkdayjobs,wd3,tenant)
        inst = next((x for x in rest[:-1] if re.fullmatch(r"wd\d+", x)), "")
        return f"{cand}|{inst}" if inst else None
    if mode == "sub-wd":
        rest = labels[2:]
        if not rest:
            return None
        cand = rest[-1].strip()
        if re.fullmatch(r"wd\d+", cand) or cand in INFRA:
            return None
        return cand
    if mode.startswith("sub"):
        # 'sub' skips com/tld + the platform label(s); 'subN' skips N labels
        # (com,trakstar,hire,{tenant} → sub3; de,personio,jobs,{tenant} → sub3)
        skip = int(mode[3:]) if len(mode) > 3 else 2
        rest = labels[skip:]
        if not rest:
            return None
        cand = rest[0].strip()
        if not cand or cand in INFRA:
            return None
        return cand
    # path modes: 'path' = component 1, 'pathN' = component N
    parts = path.lstrip("/").split("/")
    idx = int(mode[4:]) - 1 if mode.startswith("path") and len(mode) > 4 else 0
    if len(parts) <= idx:
        return None
    s = parts[idx].split("?")[0].split("#")[0].strip().rstrip("/")
    if not s or s in INFRA or not SLUG_OK.match(s):
        return None
    return s


def harvest(col: str, platforms=None, verbose=True) -> dict[str, set[str]]:
    size = idx_size(col)
    res: dict[str, set[str]] = defaultdict(set)
    for name, specs in PLATFORMS:
        if platforms and name not in platforms:
            continue
        for prefix, mode in specs:
            try:
                lo, hi = seek_range(col, prefix, size)
            except Exception as e:                  # noqa: BLE001
                print(f"[{col}] {name}/{prefix}: seek failed {e}",
                      file=sys.stderr)
                continue
            if hi <= lo:
                continue
            entries = idx_entries(col, lo, hi)
            seen: set[tuple[str, int, int]] = set()
            for seg, off, ln in entries:
                key = (seg, off, ln)
                if key in seen:
                    continue
                seen.add(key)
                try:
                    blob = _req(SEG.format(col=col, seg=seg),
                               rng=f"{off}-{off+ln-1}", timeout=120)
                except Exception as e:              # noqa: BLE001
                    print(f"[{col}] seg {seg}@{off}: {e}", file=sys.stderr)
                    continue
                for text in gunzip_members(blob):
                    for line in text.decode("utf-8", "replace").splitlines():
                        uk = line.split(" ", 1)[0]
                        if ")" not in uk:
                            continue
                        s = slug_of(uk, mode)
                        if s:
                            res[name].add(s)
        if verbose:
            print(f"[{col}] {name}: {len(res[name])}", file=sys.stderr,
                  flush=True)
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--col", default="")
    ap.add_argument("--out", default="/tmp/s57/seek")
    ap.add_argument("--list-collections", action="store_true")
    ap.add_argument("--platforms", default="")
    ap.add_argument("--collections-file", default="/tmp/s57/cc_collections.json")
    ap.add_argument("--download", action="store_true",
                    help="download each collection's cluster.idx locally "
                         "(113MB) before harvesting — the broad multi-"
                         "platform path")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    plats = set(a.platforms.split(",")) if a.platforms else None

    if a.list_collections:
        ids = json.load(open(a.collections_file))
        live = []
        for c in ids:
            try:
                n = idx_size(c)
                live.append((c, n))
                print(f"{c}: {n/1e6:.0f}MB", flush=True)
            except Exception as e:                  # noqa: BLE001
                print(f"{c}: DEAD ({type(e).__name__})", flush=True)
        json.dump(live, open(f"{a.out}/live_collections.json", "w"))
        print(f"\n{len(live)}/{len(ids)} collections reachable")
        return 0

    cols = [a.col] if a.col else [c for c, _ in json.load(
        open(f"{a.out}/live_collections.json"))]
    for col in cols:
        outp = os.path.join(a.out, f"seek_{col}.json")
        if os.path.exists(outp):
            print(f"[skip] {col} done", flush=True)
            continue
        t0 = time.time()
        local = None
        if a.download:
            local = os.path.join(a.out, f"idx_{col}.txt")
            if not os.path.exists(local):
                n = download_idx(col, local)
                print(f"[{col}] idx {n/1e6:.0f}MB downloaded", flush=True)
            use_local_idx(col, local)
        try:
            res = harvest(col, plats)
        finally:
            _LOCAL.pop(col, None)
            if local and os.path.exists(local):
                os.remove(local)          # the idx is 113MB — not worth keeping
        with open(outp, "w") as f:
            json.dump({n: sorted(v) for n, v in res.items()}, f)
        print(f"[{col}] {sum(len(v) for v in res.values())} slugs "
              f"in {time.time()-t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
