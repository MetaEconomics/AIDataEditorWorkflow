# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""smoke_ledgers.py -- the row-feeding smoke over a list of ledgers (the Python part of a test set that runs over a list
of ledgers where Python is present): for every line `<case><TAB><ledger path>` of the list file, verify_smoke(ledger, port,
out, label=case) prints the VERIFY-CELL lines and one `SMOKE <case> cells=<n> reproduced=<n> differs=<n> na=<n>
stops=<n>` line (a refused ledger `REFUSED <case> <why>`), then `SMOKE-ALL ledgers=<n> stops=<n> refused=<n>`
closes the run; the exit status is 1 where a stop was counted, else 0.

Run from the repository root (or with VERIFY_LIB naming it):
    python3 tools/verify/tests/smoke_ledgers.py <list.tsv> [--port <v>] [--out <log>]
A relative ledger path in the list is read against the list file's directory. Blank lines and lines opening
with `#` are skipped. The port value is the argument after `--port` whatever it opens with (`--port -2e-5` and
`--port=-2e-5` are one form: the value is glued to the option before argparse reads it).
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("VERIFY_LIB") or os.path.normpath(os.path.join(HERE, "..", "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools.verify import verify_lib as V  # noqa: E402
from tools.verify.__main__ import glue_values  # noqa: E402


def read_list(path):
    """The (case, ledger path) pairs of the list file, a relative path read against the file's directory."""
    base = os.path.dirname(os.path.abspath(path))
    rows = []
    with open(path, encoding="utf-8") as fh:
        for ln in fh:
            ln = ln.rstrip("\r\n")
            if not ln.strip() or ln.lstrip().startswith("#"):
                continue
            parts = ln.split("\t")
            if len(parts) < 2:
                raise SystemExit("smoke_ledgers: a list line is `<case><TAB><ledger path>`, not %r" % ln)
            case, ledger = parts[0].strip(), parts[1].strip()
            if not os.path.isabs(ledger):
                ledger = os.path.normpath(os.path.join(base, ledger))
            rows.append((case, ledger))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python3 tools/verify/tests/smoke_ledgers.py", description=__doc__.split("\n")[0])
    ap.add_argument("list_file")
    ap.add_argument("--port", default="1.0")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(glue_values(sys.argv[1:] if argv is None else list(argv), ("--port",)))
    port = float(args.port)
    rows = read_list(args.list_file)
    stops = refused = 0
    for case, ledger in rows:
        n = V.verify_smoke(ledger, port, out=args.out, label=case)
        stops += n["stops"]
        refused += 1 if n["refused"] else 0
    line = "SMOKE-ALL ledgers=%d stops=%d refused=%d" % (len(rows), stops, refused)
    print(line)
    if args.out is not None:
        V.verify_emit(args.out, line)
    return 1 if stops else 0


if __name__ == "__main__":
    sys.exit(main())
