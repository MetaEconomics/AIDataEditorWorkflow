# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""Every double the R, MATLAB and Stata selftests compare with a reader's result is written as a whole
significand times a power of two (R and MATLAB `bits(M, e)` and `M * 2^e`; Stata `vfy_test_pow2, m() e()` /
`vfy_test_ldexp`), never as a decimal literal the engine parses: a decimal literal with a fraction or an exponent
standing as the other operand of a comparison with a reader's result would pin the module's reader against the
engine's own reader of decimal text, which is what the selftest measures. This test reads the three selftests
and asserts that no such literal stands there, printing the count.

A reader's result is, in the text of a comparison: a call of the module's readers (`vfy_nearest`,
`vfy_num_text`, `vfy_parse_token`, `vfy_read_*`) or of a `verify_*` function, a result field (`$val`, `.val`,
`r(val)`, `$parsed`, `.parsed`, `r(parsed)`, `r(x)`, `$reproduced`, `.reproduced`, `$se`, `$min`, `$max`,
`r(min)`, `r(max)`, `$ok`, `.ok`, `$dec`, `.dec`, a `<name>_num[...]` element) or the word `as_read`. A comparison
is `==`, `!=`, `~=`, `<`, `<=`, `>`, `>=`, `identical(a, b)`, `isequal(a, b)` or `abs(a - b)`. A string literal
(digits in quotes) is text handed to the reader, not a literal of the engine, and a comment is not code; both
are left out before the operands are read. An operand that is wholly a decimal literal with a point or an
exponent (`0.5`, `3.1e35`, `-1e-9`, `.25`) is the pinned form this test refuses; a whole number (`400`), a
power-of-two form and any other expression are not.

Run: python3 -m pytest -q tools/verify/tests/test_pin_literals.py
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))

SELFTESTS = (("R", os.path.join(HERE, "test_verify_lib.R")),
             ("m", os.path.join(HERE, "test_verify_lib.m")),
             ("do", os.path.join(HERE, "test_verify_lib.do")))

DECIMAL_LITERAL = re.compile(r"^[-+]?(?:\d+\.\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?|\d+[eE][-+]?\d+)$")
READER_RESULT = re.compile(r"\bvfy_(?:nearest|num_text|parse_token|read_\w+)\s*\(|\bverify_\w+\s*\("
                           r"|(?:\$|\.)(?:val|parsed|reproduced(?:_se)?|se|min|max|x|ok|dec)\b"
                           r"|\br\((?:val|parsed|x|min|max|se|ok|dec)\)|\b\w+_num\[|\bas_read\b")
OPERATOR = re.compile(r"==|!=|~=|<=|>=|<|>")
TWO_ARG = re.compile(r"\b(identical|isequal)\s*\(")
ABS_DIFF = re.compile(r"\babs\s*\(")
OPENERS, CLOSERS = "([{", ")]}"


def code_of(lang, line):
    """The line with its string literals blanked and its comment removed: what the engine reads as code."""
    if lang == "do":
        # Stata: "..." and `"..."' are strings; a line opening with * is a comment, // opens one anywhere
        code = re.sub(r'`"(?:[^"]|"(?!\'))*"\'|"[^"]*"', "''", line)
        if code.lstrip().startswith("*"):
            return ""
        return code.split("//")[0]
    code = re.sub(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'', "''", line)
    return code.split("#" if lang == "R" else "%")[0]


def left_operand(code, end):
    """The balanced expression that ends at `end` (exclusive): back over the text to an unmatched opener or a
    top-level separator."""
    depth = 0
    i = end
    while i > 0:
        c = code[i - 1]
        if c in CLOSERS:
            depth += 1
        elif c in OPENERS:
            if depth == 0:
                break
            depth -= 1
        elif depth == 0 and (c in ",;&|!" or (c in "<>=~" and not code[i - 2:i] == "<-")):
            break
        i -= 1
    return code[i:end].strip()


def right_operand(code, start):
    """The balanced expression that begins at `start`: forward to an unmatched closer or a top-level separator."""
    depth = 0
    i = start
    while i < len(code):
        c = code[i]
        if c in OPENERS:
            depth += 1
        elif c in CLOSERS:
            if depth == 0:
                break
            depth -= 1
        elif depth == 0 and (c in ",;&|!" or c in "<>=~"):
            break
        i += 1
    return code[start:i].strip()


def split_top(text, sep):
    """`text` split at its top-level occurrences of the one-character `sep` (a leading sign is not a split)."""
    parts, depth, last = [], 0, 0
    for i, c in enumerate(text):
        if c in OPENERS:
            depth += 1
        elif c in CLOSERS:
            depth -= 1
        elif c == sep and depth == 0 and i > last and text[last:i].strip():
            parts.append(text[last:i])
            last = i + 1
    parts.append(text[last:])
    return [p.strip() for p in parts]


def balanced_args(code, start):
    """The text inside the parenthesis that opens at `start`."""
    depth = 0
    for i in range(start, len(code)):
        if code[i] in OPENERS:
            depth += 1
        elif code[i] in CLOSERS:
            depth -= 1
            if depth == 0:
                return code[start + 1:i]
    return code[start + 1:]


def comparisons(code):
    """Every (left, right) operand pair of a comparison on the line of code."""
    pairs = []
    for m in OPERATOR.finditer(code):
        if code[m.start() - 1:m.end() + 1] in ("<-", "->") or code[m.start():m.end() + 1] == "<-":
            continue  # R's assignment arrow is no comparison
        pairs.append((left_operand(code, m.start()), right_operand(code, m.end())))
    for m in TWO_ARG.finditer(code):
        args = split_top(balanced_args(code, m.end() - 1), ",")
        if len(args) >= 2:
            pairs.append((args[0], args[1]))
    for m in ABS_DIFF.finditer(code):
        terms = split_top(balanced_args(code, m.end() - 1), "-")
        if len(terms) == 2:
            pairs.append((terms[0], terms[1]))
    return pairs


def pinned_literals(lang, text):
    """Every (line number, literal, operand) where a decimal literal is compared with a reader's result, and
    the number of comparisons that involve a reader's result at all (so the scan is seen to read something)."""
    hits, n_reader = [], 0
    for ln, line in enumerate(text.split("\n"), 1):
        code = code_of(lang, line)
        for a, b in comparisons(code):
            for x, y in ((a, b), (b, a)):
                if READER_RESULT.search(x):
                    n_reader += 1
                    if DECIMAL_LITERAL.match(y):
                        hits.append((ln, y, x))
    return hits, n_reader


def test_the_scan_sees_a_pinned_literal_and_passes_a_power_of_two_form():
    probe = ("check(vfy_nearest('1.5') == 1.5, 'a')\n"            # a pin: refused
             "check(identical(x$val, -2.5e3), 'b')\n"               # a pin, under identical(): refused
             "ok <- abs(r(x) - 3.1e35) < 1e-20\n"                   # two pins: inside abs() and the tolerance
             "check(vfy_nearest('437e28') == bits(7762679388179095, 49), 'c')\n"   # a power of two: passes
             "check(vfy_nearest('1e2') == 100, 'd')\n"              # a whole number: passes
             "x <- verify_mc(0.41, '0.41', 0.002, 'mc-se'); check(x$ok == TRUE, 'e')\n"  # inputs, not compared doubles
             "# check(vfy_nearest('0.5') == 0.5)\n"                 # a comment: not code
             "check(vfy_repr(vfy_nearest('0.5')) == '0.5', 'f')\n")  # a string: text, not a literal
    hits, n_reader = pinned_literals("R", probe)
    assert sorted((ln, lit) for ln, lit, _ in hits) == [(1, "1.5"), (2, "-2.5e3"), (3, "1e-20"), (3, "3.1e35")]
    assert n_reader >= 6
    hits_do, _ = pinned_literals("do", "chk (r(x) == 3.1e35) \"g\"\n* chk (r(x) == 0.5)\nscalar `pw' = r(x)\n")
    assert [(ln, lit) for ln, lit, _ in hits_do] == [(1, "3.1e35")]


def test_no_decimal_literal_is_compared_with_a_readers_result_in_the_three_selftests():
    total, found = 0, []
    for lang, path in SELFTESTS:
        with open(path, encoding="utf-8") as f:
            hits, n_reader = pinned_literals(lang, f.read())
        assert n_reader > 0, "%s: no comparison with a reader's result was read" % os.path.basename(path)
        print("%s: %d comparisons with a reader's result, %d decimal literals compared" % (os.path.basename(path), n_reader, len(hits)))
        total += len(hits)
        found += ["%s:%d %s (against %s)" % (os.path.basename(path), ln, lit, x) for ln, lit, x in hits]
    print("decimal literals compared with a reader's result in the R, MATLAB and Stata selftests: %d" % total)
    assert total == 0, "\n".join(found)
