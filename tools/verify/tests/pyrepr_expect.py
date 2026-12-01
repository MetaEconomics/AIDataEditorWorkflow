# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""The expected repr of a token set, printed from the Python in use.

  python3 tools/verify/tests/pyrepr_expect.py [--expect <path>]

writes, with no option, the file beside this script:

  tools/verify/tests/pyrepr_expect.tsv   one row per token of TOKENS: the token's code points in hex, space
                                    separated (empty for the empty token), `repr(token)` verbatim, and a note,
                                    under a version line -- the first line after the legal header (two lines:
                                    the SPDX line and the copyright line), opening `# tokens` -- naming the
                                    `unicodedata.unidata_version` and the Python version the rows were printed
                                    from. The selftest of every language builds each token from its code points,
                                    runs its vfy_pyrepr and asserts the repr column; the Python selftest asserts
                                    the column is `repr` of the running Python and the file is what this script
                                    prints, where that Python's version line equals the file's.

The file: the legal header, the version line, comment lines opening `#`, the header row, the rows. A reader of the
version line takes the first line opening `# tokens`, not line 1. Prints `PYREPR-EXPECT rows=<n> expect=<path>`.
"""
import argparse
import os
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
EXPECT_PATH = os.path.join(HERE, "pyrepr_expect.tsv")
LEGAL = ("# SPDX-License-Identifier: MIT\n"
         "# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by "
         "Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.\n")


EXPECT_OPEN = "# tokens and Python's repr of each; "


def versions():
    """The Unicode database and the Python the rows are printed from, as the version line of the file names them."""
    return "unicodedata %s, Python %s" % (unicodedata.unidata_version, "%d.%d.%d" % sys.version_info[:3])


def expect_line():
    """The version line of the expect file, the first line after the legal header: what its rows are and the
    versions they were printed from."""
    return EXPECT_OPEN + versions()


def first_unassigned_above(cp0):
    """The first code point above cp0 whose category is Cn in the Unicode database of this Python."""
    cp = cp0 + 1
    while unicodedata.category(chr(cp)) != "Cn":
        cp += 1
    return cp


def tokens():
    """The token set every language's selftest pins its vfy_pyrepr on: one token per category Python escapes
    (a control, DEL, a C1 control, a format character inside and outside the whitespace-and-format table of
    the token rule, a private-use code point, an unassigned code point, the line and paragraph separators,
    a space separator, a tag character) and per character the quoting rule turns on (a backslash, each quote,
    both, a tab, a line feed, a carriage return), the printable characters that stay as they are (a space,
    ASCII, a middle dot, the minus sign, a supplementary-plane emoji), the empty token, and the refused
    `reproduced_se_method` tokens of the fixture table and the selftests."""
    cn = first_unassigned_above(0x0800)
    rows = [
        ("", "the empty token"),
        ("printed-se", "a refused method token of ASCII letters and a hyphen"),
        ("-x", "a refused method token opening with a hyphen"),
        ("printed-se:it's", "a single quote and no double quote: double quotes around the token"),
        ('printed-se:"x"', "a double quote and no single quote: single quotes around the token"),
        ("it's \"x\"", "both quotes: single quotes around the token, the single quote as \\'"),
        ("printed\\se", "a backslash doubled"),
        ("printed-se:$S_DATE", "a dollar sign, printable: as it is (a refused method token of the fixture table)"),
        ("a\tb", "a tab as \\t"),
        ("a\nb", "a line feed as \\n"),
        ("a\rb", "a carriage return as \\r"),
        ("a b", "a space U+0020 stays as it is"),
        ("mc\x01se", "U+0001, a control (Cc): \\x01"),
        ("a\x1fb", "U+001F, the last C0 control: \\x1f"),
        ("a\x7fb", "DEL U+007F (Cc): \\x7f"),
        ("a\x80b", "U+0080, the first C1 control: \\x80"),
        ("a\x85b", "U+0085 NEXT LINE (Cc): \\x85"),
        ("a\x9fb", "U+009F, the last C1 control: \\x9f"),
        ("mc se", "U+00A0 NO-BREAK SPACE (Zs): \\xa0"),
        ("a­b", "U+00AD SOFT HYPHEN (Cf): \\xad"),
        ("a·b", "U+00B7 MIDDLE DOT, printable: as it is"),
        ("a؀b", "U+0600 ARABIC NUMBER SIGN (Cf), outside the token rule's table: \\u0600"),
        ("mc؀se", "U+0600 inside a method head (a refused method token of the fixture table): \\u0600"),
        ("a؜b", "U+061C ARABIC LETTER MARK (Cf): \\u061c"),
        ("a b", "U+1680 OGHAM SPACE MARK (Zs): \\u1680"),
        ("a b", "U+2009 THIN SPACE (Zs): \\u2009"),
        ("a​b", "U+200B ZERO WIDTH SPACE (Cf): \\u200b"),
        ("a b", "U+2028 LINE SEPARATOR (Zl): \\u2028"),
        ("a b", "U+2029 PARAGRAPH SEPARATOR (Zp): \\u2029"),
        ("a b", "U+202F NARROW NO-BREAK SPACE (Zs): \\u202f"),
        ("a−b", "U+2212 MINUS SIGN, printable: as it is"),
        ("a　b", "U+3000 IDEOGRAPHIC SPACE (Zs): \\u3000"),
        ("ab", "U+E000, a private-use code point (Co): \\ue000"),
        ("mcse", "U+E000 inside a method head (a refused method token of the fixture table): \\ue000"),
        ("a﻿b", "U+FEFF ZERO WIDTH NO-BREAK SPACE (Cf): \\ufeff"),
        ("a￹b", "U+FFF9 INTERLINEAR ANNOTATION ANCHOR (Cf): \\ufff9"),
        ("a%sb" % chr(cn), "U+%04X, the first unassigned code point above U+0800 (Cn): \\u%04x" % (cn, cn)),
        ("a\U0001f600b", "U+1F600, a supplementary-plane emoji, printable: as it is"),
        ("a\U000e0001b", "U+E0001 LANGUAGE TAG (Cf): \\U000e0001"),
        ("a\U000e0000b", "U+E0000, unassigned beyond the plane (Cn): \\U000e0000"),
        ("a\U000f0000b", "U+F0000, the first code point of a supplementary private-use plane (Co): \\U000f0000"),
        ("a\U0010ffffb", "U+10FFFF, the last code point (Cn): \\U0010ffff"),
        ("mc؀se:it's\\x", "a format character, a single quote and a backslash together"),
        ("؀ \x01", "escaped characters alone, no printable one"),
    ]
    return rows


def write_expect(path):
    rows = tokens()
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(LEGAL)
        fh.write(expect_line() + "\n")
        fh.write("# One row per token: its code points in hex, space separated (empty for the empty token), repr(token)\n"
                 "# as the Python named on the version line above writes it, and a note. Written by\n"
                 "# tools/verify/tests/pyrepr_expect.py; the selftest of every language builds each token from its code\n"
                 "# points and asserts its vfy_pyrepr returns the repr column. Lines opening with # are comments; the\n"
                 "# first other line is the header row.\n")
        fh.write("codepoints\trepr\tnote\n")
        for tok, note in rows:
            r = repr(tok)
            assert "\t" not in r and "\n" not in r and r.isprintable()
            fh.write("%s\t%s\t%s\n" % (" ".join("%04x" % ord(ch) for ch in tok), r, note))
    return len(rows)


def read_expect(path):
    """The rows of an expect file as a list of (token, repr, note) and its version line (the first line opening
    EXPECT_OPEN; the empty string where there is none)."""
    rows = []
    first = ""
    with open(path, encoding="utf-8") as fh:
        header = None
        for ln in fh:
            ln = ln.rstrip("\n")
            if not first and ln.startswith(EXPECT_OPEN):
                first = ln
            if not ln or ln.startswith("#"):
                continue
            if header is None:
                header = ln
                continue
            cps, r, note = ln.split("\t")
            rows.append(("".join(chr(int(h, 16)) for h in cps.split()), r, note))
    return first, rows


def main(argv=None):
    p = argparse.ArgumentParser(description="the expected repr of the token set, printed from the Python in use")
    p.add_argument("--expect", default=None, help="write the expected reprs here (default: tools/verify/tests/pyrepr_expect.tsv)")
    a = p.parse_args(argv)
    expect = a.expect or EXPECT_PATH
    print("PYREPR-EXPECT rows=%d expect=%s" % (write_expect(expect), expect))
    return 0


if __name__ == "__main__":
    sys.exit(main())
