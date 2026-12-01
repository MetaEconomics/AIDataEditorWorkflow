# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""python3 -m tools.verify -- the command line the R, MATLAB/Octave and Stata modules call for what they
do not compute themselves (the ledger's JSON, the bound reader, a token or a port value their reader does
not read), and the fixture writer.

  python3 -m tools.verify read-cells <ledger.json> [--ids ID ...] [--exhibit E] [--section S] --tsv <out>
      the Cells of verify_read_cells as a tab-separated table at <out>; prints `CELLS n=<k> tsv=<out>`;
      a refused ledger prints `REFUSED <why>` and exits 2
  python3 -m tools.verify smoke <ledger.json> [--port <v>] [--out <log>] [--label <name>]
      the row-feeding smoke (verify_smoke): every cell of the ledger through verify_cell with the stand-in
      port value (1.0 unless `--port` gives one), the VERIFY-CELL lines written (and appended to <log> when
      given), every exception caught, printed as `SMOKE-STOP <value_id> <name>: <text>` and counted, then
      `SMOKE [<name> ]cells=<n> reproduced=<n> differs=<n> na=<n> stops=<n>`; exits 1 when a stop was
      counted; a refused ledger prints `REFUSED [<name> ]<why>` and exits 2
  python3 -m tools.verify bound <port_value> "<print>"
      prints `BOUND ok=<true|false|none> parsed=<op+limit|-> detail=<text>`
  python3 -m tools.verify printed <port_value> "<token>" [--decimals n] [--class c]
      prints `PRINTED ok=<true|false> leg=<leg|-> detail=<text>` (verify_printed)
  python3 -m tools.verify mc <port_value> "<token>" --se x --se-method m [--se-n n]
      prints `MC ok=<true|false> leg=port-mc-3se detail=<text>` (verify_mc)
  python3 -m tools.verify compare <port_value> "<token>" [--decimals n] [--class c] [--se x --se-method m [--se-n n]]
      prints `COMPARE status=<..> leg=<..> parsed=<..> decimals=<n|-> detail=<text>`; `--se` is a number or
      the word pending; `--se-n` is the ledger's reproduced_se_n (a count, or a description) behind the error
  python3 -m tools.verify utc
      prints the clock's stamp (verify_utc)
  python3 -m tools.verify repr <x> [<x> ...]
      one line per argument, `REPR <x> repr=<repr(float(x))> num=<the number as this module writes it>`: the
      shortest decimal that reads back as the double, the R and MATLAB selftests' pin of their own vfy_repr
  python3 -m tools.verify escaped
      prints `ESCAPED unicodedata=<version> n=<k> ranges=<start>-<end>,<start>-<end>,...`: the inclusive ranges,
      in lower-case hex, of the code points 0..U+10FFFF whose `str.isprintable()` is false in this Python -- the
      characters its repr of a str escapes -- under the version of its `unicodedata`; the R, MATLAB/Octave and
      Stata modules read the line once a session (vfy_pyrepr)
  python3 -m tools.verify fixtures --tsv <out>
      writes the leg fixture table every language's selftest reads (tests/leg_fixtures.tsv)
  python3 -m tools.verify @<file>
      the arguments read from <file>, one per line (UTF-8; within a line `\\n`, `\\r` and `\\\\` stand for a
      newline, a carriage return and a backslash, nothing else is interpreted): the form the R, MATLAB/Octave
      and Stata modules use, so no token passes through a shell

A <port_value> is a number (`0.4137`, `NaN`, `Inf`, `-Inf`) or a range `min..max` (`0.41..0.42`).
Run from the repository root (`tools` is found on the path there), or with the root on PYTHONPATH, as
`python3 -m verify` where the package is installed under that name, or as `python3 <root>/tools/verify/__main__.py ...`
(the file puts the root on the path itself). The program name the help prints follows the form invoked.
"""
import argparse
import os
import sys
import unicodedata

if __package__ in (None, ""):  # run as a file: the repository root onto the path, then the package
    sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
    from tools.verify import verify_lib as V
    PROG = "python3 %s" % os.path.join("tools", "verify", "__main__.py")
else:
    from . import verify_lib as V
    PROG = "python3 -m %s" % __package__


def _num(s):
    """A port value from its text: a number (NaN, Inf and -Inf included) or a range `min..max`."""
    try:
        if ".." in s:
            lo, hi = s.split("..", 1)
            r = {"min": float(lo), "max": float(hi)}
            if not V.lv.is_range(r):
                raise ValueError(s)
            return r
        return float(s)
    except ValueError:
        sys.stdout.write("REFUSED %r is not a number or a range min..max\n" % (s,))
        sys.exit(2)


def _flag(ok):
    return "none" if ok is None else ("true" if ok else "false")


def _unescape_arg(line):
    """One line of an argsfile as the argument it carries: `\\n`, `\\r` and `\\\\` read as a newline, a
    carriage return and a backslash (the three escapes that let an argument hold a line break); every other
    character stands for itself."""
    out, i = [], 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and i + 1 < len(line) and line[i + 1] in "nr\\":
            out.append({"n": "\n", "r": "\r", "\\": "\\"}[line[i + 1]])
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _argv(argv):
    """The arguments, with `@<file>` expanded to the file's lines: one argument per line (UTF-8), the final
    newline of each line dropped, the escapes of _unescape_arg read, nothing else interpreted."""
    out = []
    for a in argv:
        if a.startswith("@") and len(a) > 1:
            with open(a[1:], encoding="utf-8", newline="\n") as fh:
                out.extend(_unescape_arg(ln[:-1] if ln.endswith("\n") else ln) for ln in fh)
        else:
            out.append(a)
    return out


def escaped_ranges():
    """The inclusive ranges (start, end) of the code points 0..0x10FFFF whose str.isprintable() is false in the
    running Python: the characters its repr of a str escapes."""
    ranges = []
    start = None
    for cp in range(0x110000):
        if not chr(cp).isprintable():
            if start is None:
                start = cp
        elif start is not None:
            ranges.append((start, cp - 1))
            start = None
    if start is not None:
        ranges.append((start, 0x10FFFF))
    return ranges


GLUED = ("--port", "--se", "--se-n", "--se-method", "--class", "--decimals", "--exhibit", "--section", "--tsv",
         "--out", "--label")


def glue_values(argv, names=GLUED):
    """The arguments with the value after each of `names` -- every option of the command line that takes one
    value -- joined to it as `--name=value`, so that a value opening with a dash (`--port -2e-5`, `--se-n -1`,
    `--se-method -x`, `--class -`, `--label -a`) is the option's value and never read as an option by argparse:
    the two forms `--port -2e-5` and `--port=-2e-5` are one. `--ids`, which takes a list, is not glued."""
    out = []
    i = 0
    while i < len(argv):
        if argv[i] in names and i + 1 < len(argv):
            out.append("%s=%s" % (argv[i], argv[i + 1]))
            i += 2
        else:
            out.append(argv[i])
            i += 1
    return out


def main(argv=None):
    argv = _argv(sys.argv[1:] if argv is None else list(argv))
    ap = argparse.ArgumentParser(prog=PROG, description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    rc = sub.add_parser("read-cells")
    rc.add_argument("ledger")
    rc.add_argument("--ids", nargs="*", default=None)
    rc.add_argument("--exhibit", default=None)
    rc.add_argument("--section", default=None)
    rc.add_argument("--tsv", required=True)
    sm = sub.add_parser("smoke")
    sm.add_argument("ledger")
    sm.add_argument("--port", default="1.0")
    sm.add_argument("--out", default=None)
    sm.add_argument("--label", default=None)
    # the two values after bound / printed / mc / compare are taken as they stand (a port value `-Inf` or
    # `-0.5..0.5`, a token opening with a dash), never read as options
    sub.add_parser("bound", usage="%(prog)s <port_value> \"<print>\"")
    pr = sub.add_parser("printed", usage="%(prog)s <port_value> \"<token>\" [--decimals n] [--class c]")
    pr.add_argument("--decimals", type=int, default=None)
    pr.add_argument("--class", dest="cls", default="plain")
    mc = sub.add_parser("mc", usage="%(prog)s <port_value> \"<token>\" --se x --se-method m [--se-n n]")
    mc.add_argument("--se", required=True)
    mc.add_argument("--se-method", dest="se_method", default=None)
    mc.add_argument("--se-n", dest="se_n", default=None)
    c = sub.add_parser("compare", usage="%(prog)s <port_value> \"<token>\" [--decimals n] [--class c] "
                                        "[--se x --se-method m [--se-n n]]")
    c.add_argument("--decimals", type=int, default=None)
    c.add_argument("--class", dest="cls", default="plain")
    c.add_argument("--se", default=None)
    c.add_argument("--se-method", dest="se_method", default=None)
    c.add_argument("--se-n", dest="se_n", default=None)
    sub.add_parser("utc")
    sub.add_parser("repr", usage="%(prog)s <x> [<x> ...]")
    sub.add_parser("escaped")
    f = sub.add_parser("fixtures")
    f.add_argument("--tsv", required=True)
    two = argv[0] in ("bound", "printed", "mc", "compare") if argv else False
    if two and len(argv) < 3:
        ap.error("%s takes a port value and a printed token" % argv[0])
    # the values after repr are taken as they stand too (a negative number opens with a dash)
    many = argv[0] == "repr" if argv else False
    if many and len(argv) < 2:
        ap.error("repr takes one value or more")
    args = ap.parse_args(glue_values([argv[0]] + argv[3:] if two else ([argv[0]] if many else argv)))
    if two:
        args.port_value, args.token = argv[1], argv[2]
    if many:
        args.values = argv[1:]
    if args.cmd == "read-cells":
        try:
            cells = V.verify_read_cells(args.ledger, ids=args.ids, exhibit=args.exhibit, section=args.section)
        except V.LedgerRefused as e:
            sys.stdout.write("REFUSED %s\n" % e)
            return 2
        V.write_cells_tsv(cells, args.tsv)
        sys.stdout.write("CELLS n=%d tsv=%s\n" % (len(cells), args.tsv))
        return 0
    if args.cmd == "smoke":
        counts = V.verify_smoke(args.ledger, _num(args.port), out=args.out, label=args.label)
        return 2 if counts["refused"] else (1 if counts["stops"] else 0)
    if args.cmd == "bound":
        ok, parsed, detail = V.verify_bound(_num(args.port_value), args.token)
        sys.stdout.write("BOUND ok=%s parsed=%s detail=%s\n" % (_flag(ok), parsed, V._one_line(detail)))
        return 0
    if args.cmd == "printed":
        ok, leg, detail = V.verify_printed(_num(args.port_value), args.token, args.decimals, args.cls)
        sys.stdout.write("PRINTED ok=%s leg=%s detail=%s\n" % (_flag(ok), leg or "-", V._one_line(detail)))
        return 0
    if args.cmd == "mc":
        se = args.se if args.se == "pending" else _num(args.se)
        ok, leg, detail = V.verify_mc(_num(args.port_value), args.token, se, args.se_method, args.se_n)
        sys.stdout.write("MC ok=%s leg=%s detail=%s\n" % (_flag(ok), leg, V._one_line(detail)))
        return 0
    if args.cmd == "compare":
        se = args.se if args.se in (None, "pending") else _num(args.se)
        status, leg, parsed, detail = V.verify_compare(_num(args.port_value), args.token, args.decimals, args.cls,
                                                       se, args.se_method, args.se_n)
        d = V._decimals_of(V._readings(args.token, args.cls), args.decimals)
        sys.stdout.write("COMPARE status=%s leg=%s parsed=%s decimals=%s detail=%s\n"
                         % (status, leg, parsed, "-" if d is None else d, V._one_line(detail)))
        return 0
    if args.cmd == "utc":
        sys.stdout.write(V.verify_utc() + "\n")
        return 0
    if args.cmd == "repr":
        for v in args.values:
            x = float(v)
            sys.stdout.write("REPR %s repr=%s num=%s\n" % (v, repr(x), V._num_repr(x)))
        return 0
    if args.cmd == "escaped":
        ranges = escaped_ranges()
        sys.stdout.write("ESCAPED unicodedata=%s n=%d ranges=%s\n"
                         % (unicodedata.unidata_version, len(ranges), ",".join("%04x-%04x" % r for r in ranges)))
        return 0
    if args.cmd == "fixtures":
        n = V.write_leg_fixtures(args.tsv)
        sys.stdout.write("FIXTURES n=%d tsv=%s\n" % (n, args.tsv))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
