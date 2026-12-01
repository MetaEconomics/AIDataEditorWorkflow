# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""verify_lib.py -- the verify library: the comparison legs of the README of the companion repository
MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase) as a verify
script calls them, and the VERIFY-CELL / VERIFY-NA / VERIFY-VERDICT lines it prints.

A verify script imports this module from the checkout VERIFY_LIB names, calls `verify_require()`, reads
a case's `ledger/ledger.json` with `verify_read_cells`, computes each cell's value with the case's own
code, and calls `verify_cell` once per cell (or `verify_na` where the cell has nothing to compute);
`verify_verdict` counts the lines at the end. No per-case helper and no table of cells is shipped
beside the script: the ledger is the record, this module is the rule.

This module is the one oracle of the legs: every leg is decided by calling the functions of
`tools/ledger/ledger_validate.py` (loaded on first use from the file beside this package in a checkout,
else from `$VERIFY_LIB/tools/ledger/ledger_validate.py`; absent both, a leg call stops by name,
VERIFY-LIBRARY-MISSING), never by a second arithmetic of its own, so a leg holds in a verify script
exactly when the validator says it holds on the ledger. The sibling modules `verify_lib.R`,
`matlab/+verify/` and `ado/` carry the same function names and print the same lines; where a leg needs
the bound reader, the ledger's JSON, a range-valued port value or a token their reader does not read
they call `python3 -m tools.verify @<argsfile>` and read its output back.

Functions
  verify_require(root=None, exit=True) -> root
      the gate: VERIFY_LIB (or root) names the checkout holding this library, this imported module is the
      one under it, the validator is there, a .PIN there (if any) reads as the full commit or `unpinned`
      under the one rule of every language (verify_pin); else the stop is printed by name
      (VERIFY-LIBRARY-MISSING, VERIFY-PIN-INVALID) and the process exits 97.
  verify_read_cells(ledger_path, ids=None, exhibit=None, section=None) -> [Cell]
      the ledger's values with their first appearance (exhibit, location, appearance_index); the
      file is validated first and a ledger failing the validator's structural checks S0 / S1 / S2 /
      S26 is refused by name (LedgerRefused), the values rows read with the validator's own field
      tables (an omitted field reads as empty, a numeric string as its number).
  verify_printed(port_value, printed_token, decimals=None, cls="plain") -> (ok, leg, detail)
      the numeric legs in the Database README's order: half-unit, relative-0.1pct, printed-truncation,
      prose-approx (the last on an approximate print only); a sign flip meets no leg. A port value (here
      and in every function below) is a Python int or float, another numbers.Real -- a numpy scalar such as
      np.float64, np.float32 or np.int64, read at the entry as the int or float it holds, a 0-d numpy array
      as its one element read so -- or a range {"min": a, "max": b} of such numbers; a bool (a 0-d bool
      array too), a decimal.Decimal, a string and None are not numbers (DIFFERS, `the port value ... is not
      a number`); `se` and `se_n` are read the same way. The detail every function returns
      is on one line: every run of whitespace in it (ASCII or TOKEN_WHITESPACE) is one space, as on the
      VERIFY-CELL line.
  verify_bound(port_value, printed_text) -> (ok | None, parsed, detail)
      the bound leg by the validator's read_bound and bound_holds; None where the reader reads no
      bound in the print (the verify script then declares NA, or records the bound as it reads it).
  verify_mc(port_value, printed_token, se, se_method, se_n=None) -> (ok, "port-mc-3se", detail)
      within three times the port's own resampling error; the `se_method` token must name the
      port's own error (the validator's se_method_port_own), the error be positive and below the
      magnitude of the print; `se_n` is the ledger's `reproduced_se_n`, the number of seeds,
      replications or runs behind the error (a whole number of one or more, a description, or empty:
      the Database README sets no minimum and nothing is refused on it), and the leg's detail names the
      count as every language's reader reads it -- the whole number (400, 400.0 and "400.0" alike; a string
      of digits as the whole number of its digits, a float as the whole number the double holds), a
      description's leading run of ASCII digits, or `count not stated`; the leg is the Database README's
      row, the port's own error alone (the validator's port_se_for_leg); where the method's `:<detail>`
      ends in the word `paper-n-<m>` (the validator's se_paper_count: the detail's one such word, ASCII digits,
      the last word with nothing after it; read from the article or the package's own documentation, never
      program code) the detail names the count: `, paper-n <m>`.
  verify_compare(port_value, printed_token, decimals=None, cls="plain", se=None, se_method=None, se_n=None)
      -> (status, leg, parsed, detail): the legs in the Database README's order -- half-unit,
      port-mc-3se, relative-0.1pct, printed-truncation, prose-approx, bound -- and the first met;
      DIFFERS with leg "-" when none is; a port value that is NaN, Inf or -Inf meets no leg (DIFFERS,
      never a stop); a range {"min": a, "max": b} is compared by the validator's range rule.
  verify_cell(value_id | Cell, port_value, printed_token, decimals, cls, se, se_method, out, se_n) -> status
      calls verify_compare and prints the VERIFY-CELL line (stdout, and `out` when given): PASS where
      the status is REPRODUCED, FAIL where DIFFERS, the status after the mark in `status=`.
  verify_na(value_id, reason, detail="", out=None) -> "NA"
      prints the VERIFY-NA line; the reason is one of the Database README's tokens or the call refuses.
  verify_verdict(lines_or_cells, out=None) -> (reproduced, differs, na)
      counts this library's VERIFY-CELL lines by status and the VERIFY-NA lines, a scaffold's pin lines
      under pin=, and prints the VERIFY-VERDICT line with the library's pin (verify_pin) and the clock's
      stamp.
  verify_pin(root=None) -> str
      the library's pin: the 40-hex output of `git -C <root> rev-parse HEAD` where the root is a git
      checkout, else the first line of `<root>/.PIN` when that file exists, read under the one rule of every
      language: ASCII spaces, tabs and carriage returns are stripped at both ends of the line (nothing else:
      not a form feed, a vertical tab, U+00A0, U+3000, a NUL or a byte order mark); an empty line after that
      reads as `unpinned`; what remains must be the full 40-hex commit or the word `unpinned`, and anything
      else raises PinInvalid, VERIFY-PIN-INVALID; else `unpinned`; the root is VERIFY_LIB when set, else this
      package's own repository root.
  verify_smoke(ledger_path, port_value=1.0, out=None, label=None) -> {refused, cells, reproduced, differs, na, stops}
      the row-feeding smoke: verify_read_cells, then verify_cell(cell, port_value) on every cell with the one
      stand-in value, every exception caught, named on a SMOKE-STOP line and counted, and the SMOKE line
      `SMOKE [<label> ]cells=<n> reproduced=<n> differs=<n> na=<n> stops=<n>` at the end; a refused ledger
      prints `REFUSED [<label> ]<why>`.
  verify_emit(out, line), verify_outfile(path), verify_utc(), vfy_rel(a, b), parse_verify_line(line),
  cell_line(...), smoke_line(counts, label=None).

Output lines (one grammar in every language):
  VERIFY-CELL <value_id> PASS|FAIL status=REPRODUCED|DIFFERS leg=<leg|-> port=<number> printed=<token|->
      parsed=<number|op+limit|-> decimals=<n|-> detail=<text>
  VERIFY-NA   <value_id> reason=<token> detail=<text>
  VERIFY-VERDICT reproduced=<n> differs=<n> na=<n> total=<n> [pin=<n>] lib=<sha|unpinned> at=<utc>
  One meaning per mark: PASS says the port's value meets the print (the status REPRODUCED), FAIL that
  it does not (DIFFERS). A scaffold's pin line carries the same fields with the marks CONFIRMED |
  CONTRADICTED and status=pin; parse_verify_line reads the two kinds apart (kind CELL / PIN) and
  verify_verdict counts the pin lines under pin= only. Every number on a line is the shortest decimal
  that reads back as the value, the digits alone on a whole number (45, never 45.0), NaN / Inf / -Inf,
  a range as min..max, a bound's parsed form as the operator glued to its limit (`<20`); a zero of either
  sign is `0`. A printed token is written bare only when every character is printable ASCII other than `"`
  and `\\` (so no space, no control character) or a non-ASCII character outside TOKEN_ESCAPED (the Unicode
  whitespace of the Basic Multilingual Plane and the format characters of the plane the table lists);
  otherwise it is written in double quotes in JSON string form -- `\\`, `\\"`, `\\t`, `\\n`, `\\r`, `\\b`, `\\f`,
  `\\u00XX` for the other control characters and DEL, `\\uXXXX` for every character of TOKEN_ESCAPED (U+0085,
  U+00A0, U+2002, U+2028, U+2029, U+202F and the rest), the other characters as they are; the table alone
  decides, and a format character outside it (the Arabic number signs U+0600-U+0605, U+06DD, U+070F, U+0890,
  U+0891, U+08E2; every one beyond the plane, the tag characters among them) stands bare -- so the line stays
  one line and the token reads back;
  `detail=` is the last field and runs to the end of the line.

Classes of a printed token (`cls`): `plain` (the validator's plain reader: a sign, a currency
mark, grouping commas, a decimal fraction or a leading-dot fraction, plain scientific notation,
a percent sign, significance marks, a wrapper of brackets), `sign-glyph` (the print's leading
non-digit glyph run read as the minus sign; the validator's `jpe-sign-glyph`), `leading-zero` (a
dropped leading zero restored before a bare decimal point; the validator's print_glyph_normal,
then the plain reader), `prose-approx` (a leading hedge -- about, roughly, around, approximately,
nearly -- dropped, the prose-approx leg admitted); a token that opens with such a hedge under
`plain` is read as `prose-approx`. The validator's own class names (`en-dash`, `en-dash-minus`,
`jpe-sign-glyph`, `percent-as-fraction`, `unit-word-stripped`) are accepted as well. The decimals
of the half-unit are the token's own unless `decimals` is given.
"""
from __future__ import annotations

import importlib.util
import json
import math
import numbers
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

__all__ = ["Cell", "LedgerRefused", "PinInvalid", "verify_require", "verify_read_cells", "verify_printed",
           "verify_bound", "verify_mc", "verify_compare", "verify_cell", "verify_na", "verify_verdict", "verify_pin",
           "verify_emit", "verify_outfile", "verify_utc", "vfy_rel", "parse_verify_line", "cell_line",
           "leg_fixture_rows", "write_leg_fixtures", "write_cells_tsv", "verify_smoke", "smoke_line", "STATUSES",
           "LINE_MARKS", "NA_REASONS",
           "COMPARE_LEGS", "NUMERIC_LEGS", "CLASS_ALIASES", "LIBRARY_MISSING", "PIN_INVALID", "REQUIRE_EXIT",
           "PIN_MARKS", "PIN_STATUS", "PIN_STRIP", "TOKEN_ESCAPED", "TOKEN_WHITESPACE"]

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.normpath(os.path.join(_HERE, "..", ".."))
_LV_PATH = os.path.normpath(os.path.join(_HERE, "..", "ledger", "ledger_validate.py"))
# the stop names a verify script and this module print before anything else runs
LIBRARY_MISSING = "VERIFY-LIBRARY-MISSING"
PIN_INVALID = "VERIFY-PIN-INVALID"
REQUIRE_EXIT = 97


def _validator_path():
    """The ledger validator's file: beside this package in a checkout, else under VERIFY_LIB."""
    if os.path.isfile(_LV_PATH):
        return _LV_PATH
    root = os.environ.get("VERIFY_LIB") or ""
    cand = os.path.normpath(os.path.join(root, "tools", "ledger", "ledger_validate.py"))
    return cand if root and os.path.isfile(cand) else None


def _load_validator():
    """The ledger validator as a module (the one oracle), loaded from the file beside this package in a
    checkout, else from `$VERIFY_LIB/tools/ledger/ledger_validate.py`; an already imported copy under its own
    name is reused. Raises ImportError by name (VERIFY-LIBRARY-MISSING) where neither file exists: the
    module runs from a checkout named by VERIFY_LIB, not from a site-packages copy alone."""
    mod = sys.modules.get("ledger_validate")
    if mod is not None and callable(getattr(mod, "leg_holds", None)):
        return mod
    path = _validator_path()
    if path is None:
        raise ImportError("%s the ledger validator tools/ledger/ledger_validate.py is neither beside this package "
                          "(%s) nor under VERIFY_LIB (%r); set VERIFY_LIB to the Workflow checkout root"
                          % (LIBRARY_MISSING, _HERE, os.environ.get("VERIFY_LIB")))
    spec = importlib.util.spec_from_file_location("ledger_validate", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ledger_validate"] = mod
    spec.loader.exec_module(mod)
    return mod


class _Oracle:
    """`lv`: the validator module, loaded on first use so that `import verify` succeeds without it (the
    clock, the log writer, the pin and verify_require need no oracle) and every leg call stops by name
    when it is absent."""

    def __getattr__(self, name):
        mod = _load_validator()
        object.__setattr__(self, "__dict__", mod.__dict__)
        return getattr(mod, name)


lv = _Oracle()

STATUSES = ("REPRODUCED", "DIFFERS", "NA")
# the mark of this library's VERIFY-CELL line for each status verify_compare returns: PASS where the port's value
# meets the print, FAIL where it does not; a scaffold's pin line carries CONFIRMED | CONTRADICTED with status=pin
LINE_MARKS = {"REPRODUCED": "PASS", "DIFFERS": "FAIL"}
PIN_MARKS = ("CONFIRMED", "CONTRADICTED")
PIN_STATUS = "pin"
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
NUMERIC_LEGS = ("half-unit", "relative-0.1pct", "printed-truncation", "prose-approx")
COMPARE_LEGS = ("half-unit", "port-mc-3se", "relative-0.1pct", "printed-truncation", "prose-approx", "bound")
_ASCII_NUM_RE = re.compile(r"^[-+]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][-+]?[0-9]+)?$")
_ASCII_DIGITS_RE = re.compile(r"^[0-9]+$")
# the Unicode whitespace characters outside ASCII (the Basic Multilingual Plane's: NEL, no-break space, the
# Ogham space mark, the en quad to the hair space, the line and paragraph separators, the narrow no-break
# space, the medium mathematical space, the ideographic space): a run of them is one space in a detail, as a
# run of ASCII whitespace is (str.split), and a printed token that carries one is quoted with `\uXXXX`
TOKEN_WHITESPACE = (0x0085, 0x00A0, 0x1680, (0x2000, 0x200A), 0x2028, 0x2029, 0x202F, 0x205F, 0x3000)
# every character a bare token may not carry beyond the control characters, `"`, `\` and DEL: the whitespace
# above and the format characters of the Basic Multilingual Plane listed here (the soft hyphen, the Arabic
# letter mark, the Mongolian vowel separator, the zero-width and directional marks, the word joiner and its
# neighbours, the byte order mark, the interlinear annotation characters), each written `\uXXXX` inside a
# quoted token; the plane's other format characters (the Arabic number signs U+0600-U+0605, U+06DD, U+070F,
# U+0890, U+0891, U+08E2) and every character beyond the plane, the tag characters among them, are outside the
# table and stand bare
TOKEN_ESCAPED = TOKEN_WHITESPACE + (0x00AD, 0x061C, 0x180E, (0x200B, 0x200F), (0x202A, 0x202E),
                                    (0x2060, 0x2064), (0x2066, 0x206F), 0xFEFF, (0xFFF9, 0xFFFB))


def _in_table(cp, table):
    return any(cp == r if isinstance(r, int) else r[0] <= cp <= r[1] for r in table)


def __getattr__(name):
    # NA_REASONS reads the validator's vocabulary; it is built when first asked for, not at import
    if name == "NA_REASONS":
        return tuple(lv.VOCABULARY["status_reason"]) + ("NONRUNNABLE:<label>",)
    raise AttributeError("module %r has no attribute %r" % (__name__, name))
# this module's class names mapped onto the validator's
CLASS_ALIASES = {"sign-glyph": "jpe-sign-glyph", "leading-zero": "plain", "": "plain"}
_STRUCTURAL = ("S0", "S1", "S2", "S26")
_TINY = sys.float_info.min
CELL_FIELDS = ("value_id", "printed", "printed_parsed", "printed_decimals", "comparison_class", "reproduced",
               "reproduced_se", "reproduced_se_method", "se_n", "status", "exhibit", "location", "appearance_index")


class LedgerRefused(ValueError):
    """A ledger the validator's structural checks refuse; the message names the checks."""


class Cell:
    """One values row of the ledger with its first appearance: `value_id`, `printed`, `printed_parsed`,
    `printed_decimals`, `comparison_class`, `reproduced`, `reproduced_se`, `reproduced_se_method`, `se_n` (the
    ledger's `reproduced_se_n`: the seeds, replications or runs behind the error), `status` (the ledger's status), `exhibit` (the first appearance's `element`), `location`
    (`<doc>:<section>:p<page>` of that appearance) and `appearance_index` (that appearance's place in the
    ledger's reading order, from 1; 0 where the value has no appearance)."""

    __slots__ = CELL_FIELDS

    def __init__(self, **kw):
        for k in CELL_FIELDS:
            setattr(self, k, kw.get(k))

    def as_dict(self):
        return {k: getattr(self, k) for k in CELL_FIELDS}

    def __repr__(self):
        return "Cell(%s)" % ", ".join("%s=%r" % (k, getattr(self, k)) for k in CELL_FIELDS)


# --------------------------------------------------------------------------
# the clock, the relative difference, the log writer
# --------------------------------------------------------------------------

def verify_utc():
    """The stamp `YYYY-MM-DDTHH:MM:SSZ` from the clock."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def vfy_rel(a, b):
    """|a - b| / max(|b|, tiny): the relative difference the detail fields print (tiny is the smallest
    positive normal double, so a zero `b` divides by that and never by zero)."""
    return abs(float(a) - float(b)) / max(abs(float(b)), _TINY)


def verify_outfile(path):
    """The log file the caller names: its directory is created, the file opened for append once (so
    it exists even when nothing is written) and the path returned for `verify_emit`."""
    path = os.path.abspath(path)
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "a", encoding="utf-8"):
        pass
    return path


def verify_emit(out, line):
    """Append one line to `out` (a path, or an object with `write`); UTF-8; a newline is added. With
    `out` None the line goes to stdout."""
    text = str(line).rstrip("\n") + "\n"
    if out is None:
        sys.stdout.write(text)
    elif hasattr(out, "write"):
        out.write(text)
    else:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(text)


# --------------------------------------------------------------------------
# reading a printed token
# --------------------------------------------------------------------------

def _hedged(token):
    return bool(lv._HEDGE_RE.match(str(token or "").strip()))


def _class_of(token, cls):
    """(the text the validator reads, the validator's class) for a token under this module's class."""
    cls = cls or "plain"
    t = str(token if token is not None else "")
    if cls == "leading-zero":
        t = lv.print_glyph_normal(t)
    c = CLASS_ALIASES.get(cls, cls)
    if c == "plain" and _hedged(t):
        c = "prose-approx"
    return t, c


def _readings(token, cls):
    """The validator's readings of the token under the class, or None."""
    t, c = _class_of(token, cls)
    return lv.print_readings(t, c)


def _row(port_value, token, decimals, cls, se=None, se_method=None, se_n=None):
    """A values row the validator's leg_holds reads: the print as the token under the class, or --
    where `decimals` is given -- the first reading recorded as `printed_parsed` at those decimals (the
    validator then compares against the recorded number at `printed_decimals`); `se_n` is the row's
    `reproduced_se_n`, the count the port-mc-3se leg line names. None where the token yields no numeric
    reading."""
    readings = _readings(token, cls)
    if not readings:
        return None
    t, c = _class_of(token, cls)
    v = {"reproduced": _as_num(port_value), "printed": t, "comparison_class": c, "printed_parsed": "",
         "printed_decimals": None, "reproduced_se": _as_num(se), "reproduced_se_method": se_method or "",
         "reproduced_se_n": _se_n_as_read(se_n)}
    if decimals is not None:
        val, dec, _ = readings[0]
        v["printed_parsed"] = lv.fixed(dec, val)
        v["printed_decimals"] = int(decimals)
    return v


def _entry_num(x):
    """A number as a verify script hands it, read at the entry of every leg function: a Python int or float as
    it is; any other numbers.Real -- a numpy scalar (np.float64, np.float32, np.int64), a Fraction -- as the
    Python int it holds where it is Integral, else as float(x), so that the oracle's is_num admits it and the
    line writes its digits (`port=0.4137`, never a repr such as `np.float64(0.4137)`); a 0-d array (a numpy array
    of shape (), `np.array(0.4137)`) as its one element read the same way, where that element is a numbers.Real
    and not a bool; a 0-d masked array (numpy.ma) whose one element is masked -- `np.ma.masked_array(0.4137,
    mask=True)`, the constant `np.ma.masked` -- holds no value and is returned as it is, refused by its repr
    (`the port value masked_array(data=--, ...) is not a number`), never read through the mask to the data
    under it; a masked array whose element is not masked reads as that element; a bool stays a bool and is
    refused; a decimal.Decimal is not a numbers.Real and is refused as it is (the script hands
    float(d) where that is what it means); a range {"min": a, "max": b} has both ends read so; anything else is
    returned as it is."""
    if isinstance(x, bool):
        return x
    if type(x) is int or type(x) is float:
        return x
    if isinstance(x, numbers.Integral):
        return int(x)
    if isinstance(x, numbers.Real):
        return float(x)
    if getattr(x, "shape", None) == () and callable(getattr(x, "item", None)):
        mask = getattr(x, "mask", None)                    # numpy.ma: a masked element holds no value
        if mask is not None:
            try:
                if bool(mask):
                    return x
            except (TypeError, ValueError):
                return x
        v = x.item()
        if isinstance(v, numbers.Real) and not isinstance(v, bool):
            return _entry_num(v)
        return x
    if isinstance(x, dict) and set(x.keys()) == {"min", "max"}:
        return {"min": _entry_num(x["min"]), "max": _entry_num(x["max"])}
    return x


def _as_num(x):
    """A number as this module hands it to the oracle and writes it: a float that is a whole number below
    1e16 in magnitude becomes that integer (so its shortest decimal is the digits alone, `45` and never `45.0`,
    in every language); NaN and the infinities stay floats (written `NaN`, `Inf`, `-Inf`); a range has both
    ends read so."""
    x = _entry_num(x)
    if isinstance(x, float) and math.isfinite(x) and x == int(x) and abs(x) < 1e16:
        return int(x)
    if lv.is_range(x):
        return {"min": _as_num(x["min"]), "max": _as_num(x["max"])}
    return x


def _port_ok(port_value):
    port_value = _entry_num(port_value)
    return lv.is_num(port_value) or lv.is_range(port_value)


def _se_n_as_read(se_n):
    """A `reproduced_se_n` as the count readers of every language read it: None for an empty value, a whole
    number of one or more as that integer -- a string of ASCII digits is carried as the whole number of its
    digits (`9007199254740993` names 9007199254740993, above 2^53 too), a float or a numeric string with a
    fraction or an exponent (`400.0`, `4e2`) as the whole number the double holds -- a description as the text
    it is. A negative or zero count, a count that is not whole, a numeric string in digits that are not ASCII,
    and a description whose first word is such a digit run read as no count (None): the validator admits a
    positive integer or a description only."""
    se_n = _entry_num(se_n)
    if se_n is None or isinstance(se_n, bool):
        return None
    if isinstance(se_n, (int, float)):
        if isinstance(se_n, float) and not (math.isfinite(se_n) and se_n.is_integer()):
            return None
        return int(se_n) if se_n >= 1 else None
    if isinstance(se_n, str):
        s = se_n.strip()
        if not s:
            return None
        if _ASCII_DIGITS_RE.match(s):
            return int(s) if int(s) >= 1 else None          # the digits of the field, whole (above 2^53 too)
        if _ASCII_NUM_RE.match(s):
            num = float(s)
            return int(num) if num.is_integer() and num >= 1 else None
        first = s.split(" ", 1)[0]
        if first.isdigit() and not _ASCII_DIGITS_RE.match(first):
            return None
        return s
    return None


def _num_repr(x):
    """The one serialisation of a number on every line: the shortest decimal that reads back as the value,
    with no trailing `.0` on a whole number (`45`, `1000`, `0`), `NaN`, `Inf` and `-Inf` for the non-finite
    doubles, and a range as `min..max`."""
    if lv.is_range(x):
        return "%s..%s" % (_num_repr(x["min"]), _num_repr(x["max"]))
    if lv.is_num(x):
        return lv.fmt_num(_as_num(x))
    return "-"


def _port_repr(x):
    return _num_repr(x) if _port_ok(x) else "-"


def _parsed_of(readings, bound):
    if readings:
        return _num_repr(readings[0][0])
    if bound is not None:
        return "%s%s" % (bound[0], _num_repr(bound[1]))
    return "-"


def _decimals_of(readings, decimals):
    if decimals is not None:
        return int(decimals)
    if readings:
        return readings[0][1]
    return None


# --------------------------------------------------------------------------
# the legs
# --------------------------------------------------------------------------

def verify_printed(port_value, printed_token, decimals=None, cls="plain"):
    """The numeric legs in the Database README's order -- half-unit, relative-0.1pct, printed-truncation,
    prose-approx (an approximate print only) -- each by the validator's leg_holds -> (ok, leg, detail):
    (True, the leg, its detail) at the first met, else (False, None, the details joined). A sign flip
    meets no leg (the validator's rule); a token with no numeric reading under the class, or a port
    value that is neither a number nor a range, is (False, None, why)."""
    if not _port_ok(port_value):
        return False, None, _one_line("the port value %r is not a number" % (port_value,))
    port_value = _entry_num(port_value)
    row = _row(port_value, printed_token, decimals, cls)
    if row is None:
        return False, None, _one_line("the print %r yields no numeric reading under class %r" % (printed_token, cls))
    t, c = _class_of(printed_token, cls)
    details = []
    for leg in NUMERIC_LEGS:
        if leg == "prose-approx" and c != "prose-approx":
            continue
        ok, detail = lv.leg_holds(dict(row, comparison_leg=leg))
        if ok is True:
            return True, leg, _one_line(detail)
        details.append(detail)
    return False, None, _one_line("; ".join(details))


def verify_bound(port_value, printed_text):
    """The bound leg by the validator's read_bound and bound_holds -> (ok, parsed, detail): `parsed`
    is the operator glued to its limit (`<20.0`); ok is None where the reader reads no bound in the
    print (parsed `-`), False where the port value is not a number."""
    bound = lv.read_bound(str(printed_text if printed_text is not None else ""))
    if bound is None:
        return None, "-", _one_line("bound: the reader reads no bound in %r" % (printed_text,))
    parsed = "%s%s" % (bound[0], _num_repr(bound[1]))
    port_value = _entry_num(port_value)
    if not lv.is_num(port_value):
        return False, parsed, _one_line("bound: the port value %r is not a number" % (port_value,))
    return lv.bound_holds(port_value, bound), parsed, "bound: %s %s" % (_num_repr(port_value), parsed)


def verify_mc(port_value, printed_token, se, se_method, se_n=None):
    """The port-mc-3se leg by the validator's leg_holds (its port_se_for_leg reads the error: a number
    above zero, below the magnitude of the print, under a token naming the port's own resampling error;
    `se_n` -- the ledger's `reproduced_se_n`, an integer, a description, or empty -- is the count of
    seeds, replications or runs behind the error, named in the detail as the validator's se_sweep_count
    reads it, `count not stated` where it reads none; the error compared against is the port's own alone,
    the Database README's row; where `se_method`'s detail states the article's own count as `paper-n-<m>`
    (the validator's se_paper_count) the detail names the count, `, paper-n <m>`, and nothing else)
    -> (ok, "port-mc-3se", detail)."""
    if not _port_ok(port_value):
        return False, "port-mc-3se", _one_line("the port value %r is not a number" % (port_value,))
    port_value = _entry_num(port_value)
    row = _row(port_value, printed_token, None, "plain", se=se, se_method=se_method, se_n=se_n)
    if row is None:
        return False, "port-mc-3se", _one_line("the print %r yields no numeric reading" % (printed_token,))
    ok, detail = lv.leg_holds(dict(row, comparison_leg="port-mc-3se"))
    return ok is True, "port-mc-3se", _one_line(detail)


def verify_compare(port_value, printed_token, decimals=None, cls="plain", se=None, se_method=None, se_n=None):
    """The legs in the Database README's order -- half-unit, port-mc-3se (where `se` is given; `se_n` the sweep
    count behind the error, verify_mc), relative-0.1pct, printed-truncation, prose-approx (an approximate
    print), bound (where the print states one) -- and the first met -> (status, leg, parsed, detail):
    ("REPRODUCED", leg, parsed, detail) or ("DIFFERS", "-", parsed, details joined). `parsed` is the
    number read from the token (the first reading under the class), the bound's operator and limit, or
    `-` where neither is read: the status is then DIFFERS with the detail saying so, and the verify
    script decides whether the cell is NA. The port value, `se` and `se_n` are read at the entry (_entry_num:
    a numpy scalar as the number it holds); the detail is on one line (_one_line), as it stands on the
    VERIFY-CELL line."""
    if not _port_ok(port_value):
        return "DIFFERS", "-", "-", _one_line("the port value %r is not a number" % (port_value,))
    port_value = _entry_num(port_value)
    readings = _readings(printed_token, cls)
    t, c = _class_of(printed_token, cls)
    bound = lv.read_bound(str(printed_token if printed_token is not None else ""))
    parsed = _parsed_of(readings, bound)
    if not readings and bound is None:
        return "DIFFERS", "-", "-", _one_line("the print %r yields no numeric reading under class %r and states no bound"
                                              % (printed_token, cls))
    row = _row(port_value, printed_token, decimals, cls, se=se, se_method=se_method, se_n=se_n) if readings else None
    details = []
    for leg in COMPARE_LEGS:
        if leg == "bound":
            if bound is None:
                continue
            ok, _p, detail = verify_bound(port_value, printed_token)
        elif row is None:
            continue
        elif leg == "port-mc-3se":
            if se is None:
                continue
            ok, detail = lv.leg_holds(dict(row, comparison_leg=leg))
        elif leg == "prose-approx":
            if c != "prose-approx":
                continue
            ok, detail = lv.leg_holds(dict(row, comparison_leg=leg))
        else:
            ok, detail = lv.leg_holds(dict(row, comparison_leg=leg))
        if ok is True:
            return "REPRODUCED", leg, parsed, _one_line(detail)
        details.append(detail)
    return "DIFFERS", "-", parsed, _one_line("; ".join(details))


# --------------------------------------------------------------------------
# the lines
# --------------------------------------------------------------------------

_JSON_NAMED = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\t": "\\t", "\r": "\\r", "\b": "\\b", "\f": "\\f"}


def _tok_bare_char(ch):
    """True when a bare token may carry the character: printable ASCII other than `"` and `\\`, or a
    non-ASCII character outside TOKEN_ESCAPED (the table alone decides: a format character it does not list
    stands bare)."""
    cp = ord(ch)
    if cp < 128:
        return 32 < cp < 127 and ch not in '"\\'
    return not _in_table(cp, TOKEN_ESCAPED)


def _json_string(s):
    """The token in double quotes in JSON string form: `\\`, `\\"`, `\\n`, `\\t`, `\\r`, `\\b`, `\\f` by name,
    the other control characters and DEL as `\\u00XX`, every character of TOKEN_ESCAPED as `\\uXXXX`, every
    other character as it is."""
    out = []
    for ch in s:
        cp = ord(ch)
        if ch in _JSON_NAMED:
            out.append(_JSON_NAMED[ch])
        elif cp < 32 or cp == 127 or _in_table(cp, TOKEN_ESCAPED):
            out.append("\\u%04x" % cp)
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def _tok(s):
    """A token field of a line: `-` when empty; bare when every character may stand bare (_tok_bare_char: no
    space, no control character, no `"`, no `\\`, no DEL, no character of TOKEN_ESCAPED); in
    double quotes in JSON string form (_json_string) otherwise -- the one rule of every language's serialiser,
    so the line stays one line and the token reads back."""
    if s is None or s == "":
        return "-"
    s = str(s)
    if all(_tok_bare_char(ch) for ch in s):
        return s
    return _json_string(s)


def _one_line(text):
    """The text on one line: every run of whitespace -- ASCII whitespace and the Unicode whitespace of
    TOKEN_WHITESPACE (str.split's set) -- is one space, the ends trimmed."""
    return " ".join(str(text if text is not None else "").split())


def _cell_args(first, port_value, printed_token, decimals, cls, se, se_method, se_n):
    """The arguments of verify_cell when a Cell stands first: the token is the recorded `printed_parsed`
    where it holds a number (the validator's rule: the legs are checked against it, at
    `printed_decimals`), read under `plain` -- or under `prose-approx` where the cell's class is that --
    else the print under the cell's class; the error, its method and its sweep count are the cell's
    where none is given."""
    if not isinstance(first, Cell):
        return first, printed_token, decimals, cls, se, se_method, se_n
    c = first
    pp = c.printed_parsed if isinstance(c.printed_parsed, str) else ""
    ccls = c.comparison_class or "plain"
    if lv.parse_published(pp) is not None:
        token = pp
        kls = "prose-approx" if ccls == "prose-approx" else "plain"
    else:
        token = pp if lv.read_bound(pp) is not None else (c.printed or "")
        kls = "plain" if ccls in ("bound", "token-reading", "two-step-rounding") else ccls
    if printed_token is not None:
        token, kls = printed_token, (cls or "plain")
    if decimals is None and isinstance(c.printed_decimals, int) and not isinstance(c.printed_decimals, bool):
        decimals = c.printed_decimals
    if se is None and lv.is_num(c.reproduced_se):
        se, se_method = c.reproduced_se, (se_method or c.reproduced_se_method)
        if se_n is None:
            se_n = c.se_n
    return c.value_id, token, decimals, kls, se, se_method, se_n


def cell_line(value_id, status, leg, port_value, token, parsed, decimals, detail):
    """The VERIFY-CELL line from its fields (the one grammar every language prints): the mark is PASS where the
    status is REPRODUCED (the port's value meets the print) and FAIL where it is DIFFERS, the status itself in
    `status=` after it."""
    return "VERIFY-CELL %s %s status=%s leg=%s port=%s printed=%s parsed=%s decimals=%s detail=%s" % (
        value_id, LINE_MARKS[status], status, leg or "-", _port_repr(port_value), _tok(token), parsed,
        "-" if decimals is None else decimals, _one_line(detail))


def verify_cell(value_id, port_value, printed_token=None, decimals=None, cls="plain", se=None, se_method=None,
                out=None, se_n=None):
    """verify_compare, then the VERIFY-CELL line to stdout (and to `out` when given) -> the status. The
    line's mark is PASS where the status is REPRODUCED (the port's value meets the print) and FAIL where it
    is DIFFERS, with or without a Cell; `status=` carries the status after the mark. A Cell from
    verify_read_cells may stand first in place of (value_id, printed_token, decimals, cls): its recorded
    `printed_parsed` and `printed_decimals` are then the number of record, its `reproduced_se`,
    `reproduced_se_method` and `se_n` the error where none is given (_cell_args); its recorded `status` is
    not compared."""
    vid, token, decimals, cls, se, se_method, se_n = _cell_args(value_id, port_value, printed_token, decimals,
                                                                 cls, se, se_method, se_n)
    port_value = _entry_num(port_value)
    status, leg, parsed, detail = verify_compare(port_value, token, decimals, cls, se, se_method, se_n)
    readings = _readings(token, cls)
    d = _decimals_of(readings, decimals)
    line = cell_line(vid, status, leg, port_value, token, parsed, d, detail)
    print(line)
    if out is not None:
        verify_emit(out, line)
    return status


def _na_reason_ok(reason):
    if not isinstance(reason, str):
        return False
    if reason in lv.VOCABULARY["status_reason"]:
        return True
    return reason.startswith("NONRUNNABLE:") and lv.runnability_label_ok(reason[len("NONRUNNABLE:"):])


def verify_na(value_id, reason, detail="", out=None):
    """The VERIFY-NA line -> "NA". The reason is one of the Database README's tokens -- NOT-A-CALCULATION,
    NO-PRODUCING-CODE, OUT-OF-SCOPE, NEEDS-ORIGINAL-SOFTWARE, or NONRUNNABLE:<label> with a runnability label
    (PACKAGE-DATA-ABSENT, PACKAGE-CODE-ABSENT, COMPUTE-TOO-HIGH, SOFTWARE-UNAVAILABLE:<name>) -- else the
    call refuses by name (ValueError)."""
    if not _na_reason_ok(reason):
        raise ValueError("verify_na: reason %r is not a token of the Database README: one of %s"
                         % (reason, ", ".join(__getattr__("NA_REASONS"))))
    line = "VERIFY-NA %s reason=%s detail=%s" % (value_id, reason, _one_line(detail))
    print(line)
    if out is not None:
        verify_emit(out, line)
    return "NA"


_CELL_KEYS = ("status", "leg", "port", "printed", "parsed", "decimals", "detail")


def parse_verify_line(line):
    """A VERIFY-CELL or VERIFY-NA line as a dict ({kind, value_id, mark, status, ...fields}), or None when
    the line is neither. This library's cell line (kind CELL) carries PASS | FAIL with `status=REPRODUCED |
    DIFFERS` (the mark is the status: the port's value meets the print or does not); a scaffold's pin line
    (kind PIN) carries CONFIRMED | CONTRADICTED with `status=pin`; a mark beside the other kind's status is
    no line of either. The fields are read in their fixed order; `detail` runs to the end of the line; a
    quoted `printed` token is decoded."""
    s = str(line).rstrip("\n")
    parts = s.split(" ", 2)
    if len(parts) < 3:
        return None
    head, vid, rest = parts
    if head == "VERIFY-NA":
        if not rest.startswith("reason="):
            return None
        reason, _, detail = rest[len("reason="):].partition(" detail=")
        return {"kind": "NA", "value_id": vid, "status": "NA", "mark": None, "reason": reason, "detail": detail}
    if head != "VERIFY-CELL":
        return None
    mark, _, rest = rest.partition(" ")
    if mark in LINE_MARKS.values():
        out = {"kind": "CELL", "value_id": vid, "mark": mark}
    elif mark in PIN_MARKS:
        out = {"kind": "PIN", "value_id": vid, "mark": mark}
    else:
        return None
    for i, k in enumerate(_CELL_KEYS):
        if not rest.startswith(k + "="):
            return None
        rest = rest[len(k) + 1:]
        if k == "detail":
            out[k] = rest
            break
        nxt = " " + _CELL_KEYS[i + 1] + "="
        if k == "printed" and rest.startswith('"'):
            try:
                val, end = json.JSONDecoder().raw_decode(rest)
            except ValueError:
                return None
            out[k], rest = val, rest[end:]
            if not rest.startswith(nxt):
                return None
            rest = rest[1:]
            continue
        val, sep, tail = rest.partition(nxt)
        if not sep:
            return None
        out[k], rest = val, nxt[1:] + tail
    if out["kind"] == "CELL" and LINE_MARKS.get(out["status"]) != out["mark"]:
        return None
    if out["kind"] == "PIN" and out["status"] != PIN_STATUS:
        return None
    return out


class PinInvalid(ValueError):
    """A `.PIN` file whose first line, read under the rule of _read_pin_file, is neither the full 40-hex commit
    nor the word `unpinned`; the message opens with VERIFY-PIN-INVALID."""


# the bytes stripped at both ends of the .PIN file's first line: the ASCII space, tab and carriage return, and
# nothing else (not a form feed, a vertical tab, U+00A0, U+3000, a NUL or a byte order mark) -- the one rule of the
# four readers, so the same file reads the same in every language and every locale
PIN_STRIP = b" \t\r"


def _read_pin_file(root):
    """The first line of `<root>/.PIN` when the file exists, read as bytes up to the first line feed with the
    ASCII spaces, tabs and carriage returns stripped at both ends (PIN_STRIP, nothing else), validated: the full
    40-hex commit or the word `unpinned` -> that text; None where the file is absent or the line is empty after
    the strip; PinInvalid (VERIFY-PIN-INVALID) on any other line -- a short form, upper case, a version tag, a
    line opening with a form feed, a vertical tab, U+00A0, a NUL or a byte order mark among them."""
    pin = os.path.join(root, ".PIN")
    if not os.path.isfile(pin):
        return None
    with open(pin, "rb") as fh:
        raw = fh.readline()
    if raw.endswith(b"\n"):
        raw = raw[:-1]
    first = raw.strip(PIN_STRIP)
    if not first:
        return None
    text = first.decode("utf-8", errors="backslashreplace")
    if text == "unpinned" or _SHA_RE.match(text):
        return text
    raise PinInvalid("%s the first line of %s is %r, neither the full 40-hex commit nor the word unpinned "
                     "(ASCII spaces, tabs and carriage returns stripped at both ends, nothing else)"
                     % (PIN_INVALID, pin, text))


def verify_pin(root=None):
    """The library's pin for the VERIFY-VERDICT line: the 40-hex output of `git -C <root> rev-parse HEAD`
    (10 s) where the root is a git checkout, else the first line of the file `<root>/.PIN` when it exists,
    read under the one rule of every language (_read_pin_file: ASCII spaces, tabs and carriage returns stripped
    at both ends, nothing else; an empty line after that is `unpinned`; the full 40-hex commit or the word
    `unpinned` is the pin; any other line stops by name, PinInvalid: VERIFY-PIN-INVALID), else the word
    `unpinned`. The root is the argument, else VERIFY_LIB when set, else this package's own repository root."""
    root = root or os.environ.get("VERIFY_LIB") or _ROOT
    try:
        p = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
        sha = p.stdout.strip()
        if p.returncode == 0 and _SHA_RE.match(sha):
            return sha
    except (OSError, subprocess.SubprocessError):
        pass
    return _read_pin_file(root) or "unpinned"


def verify_require(root=None, exit=True):
    """The gate a verify script runs before anything else: VERIFY_LIB (or `root`) names the Workflow checkout
    that holds this library, and this imported module is the one under it. Returns the root. Otherwise the
    stop is printed by name and the process exits 97 (`exit=False` raises instead: SystemExit carrying
    the name): VERIFY-LIBRARY-MISSING where VERIFY_LIB is unset, names no directory, holds no
    tools/verify/verify_lib.py or no tools/ledger/ledger_validate.py, or where the module imported is a
    different copy (a site-packages install: this library runs from the checkout, never from a copy
    installed beside the interpreter); VERIFY-PIN-INVALID where `<root>/.PIN` exists and its first line, read
    under the rule of _read_pin_file (ASCII spaces, tabs and carriage returns stripped at both ends, nothing
    else), is neither empty, the full 40-hex commit nor the word `unpinned`."""
    root = root if root is not None else os.environ.get("VERIFY_LIB")
    why = None
    if not root:
        why = "%s VERIFY_LIB is not set: it names the Workflow checkout root that holds tools/verify" % LIBRARY_MISSING
    elif not os.path.isdir(root):
        why = "%s VERIFY_LIB=%r is not a directory" % (LIBRARY_MISSING, root)
    else:
        lib = os.path.join(root, "tools", "verify", "verify_lib.py")
        val = os.path.join(root, "tools", "ledger", "ledger_validate.py")
        if not os.path.isfile(lib):
            why = "%s %s is not a file" % (LIBRARY_MISSING, lib)
        elif not os.path.isfile(val):
            why = "%s %s is not a file" % (LIBRARY_MISSING, val)
        elif not os.path.samefile(lib, os.path.abspath(__file__)):
            why = ("%s the module imported is %s, not the library under VERIFY_LIB (%s): import it from the "
                   "checkout, not from a copy installed beside the interpreter" % (LIBRARY_MISSING, os.path.abspath(__file__), lib))
        else:
            try:
                _read_pin_file(root)
            except PinInvalid as e:
                why = str(e)
    if why is None:
        return root
    print(why)
    sys.stdout.flush()
    if exit:
        sys.exit(REQUIRE_EXIT)
    raise SystemExit(why)


def verify_verdict(lines_or_cells, out=None):
    """Counts the VERIFY-CELL / VERIFY-NA lines -> (reproduced, differs, na) and prints the VERIFY-VERDICT
    line with the library's pin (verify_pin) and the clock's stamp (stdout, and `out` when given):
    `reproduced=` and `differs=` count this library's cell lines by their status, `na=` the NA lines; a
    scaffold's pin line (CONFIRMED | CONTRADICTED, status=pin) is neither and is counted under `pin=<n>`,
    written only when such lines are present. The argument is an iterable of lines (strings) or of statuses
    as verify_cell / verify_na return them ("REPRODUCED", "DIFFERS", "NA"), or the path of a log file whose
    lines are read."""
    if isinstance(lines_or_cells, str):
        with open(lines_or_cells, encoding="utf-8") as fh:
            items = [ln.rstrip("\n") for ln in fh]
    else:
        items = list(lines_or_cells)
    n = {"REPRODUCED": 0, "DIFFERS": 0, "NA": 0}
    pins = 0
    for it in items:
        s = str(it)
        if s in n:
            n[s] += 1
            continue
        p = parse_verify_line(s)
        if p is None:
            continue
        if p["kind"] == "PIN":
            pins += 1
        elif p["status"] in n:
            n[p["status"]] += 1
    line = "VERIFY-VERDICT reproduced=%d differs=%d na=%d total=%d%s lib=%s at=%s" % (
        n["REPRODUCED"], n["DIFFERS"], n["NA"], n["REPRODUCED"] + n["DIFFERS"] + n["NA"],
        " pin=%d" % pins if pins else "", verify_pin(), verify_utc())
    print(line)
    if out is not None:
        verify_emit(out, line)
    return n["REPRODUCED"], n["DIFFERS"], n["NA"]


# --------------------------------------------------------------------------
# the ledger
# --------------------------------------------------------------------------

def _validate_ledger_file(ledger_path):
    """The validator's structural verdict on one ledger file: the file is staged as `<tmp>/ledger/ledger.json`
    and validated there (the ledger alone, apart from the case folder's other files) -> the S0 / S1 / S2 /
    S26 errors."""
    tmp = tempfile.mkdtemp(prefix="verify_lib_")
    try:
        os.makedirs(os.path.join(tmp, "ledger"))
        shutil.copyfile(ledger_path, os.path.join(tmp, "ledger", "ledger.json"))
        rep = lv.Report()
        lv.validate(tmp, rep)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return [e for e in rep.errors if e.split(" ", 1)[0] in _STRUCTURAL]


def _values_as_read(values):
    """The values rows as the validator reads them (its field tables): an omitted field reads as empty
    (null in a numeric field), the numeric fields written as numeric strings read as numbers."""
    rows = []
    for r in values:
        v = {}
        for k in lv.VALUE_FIELDS:
            x = r.get(k)
            if x is None or (x == "" and k in lv.VALUE_NULL_FIELDS):
                x = None if k in lv.VALUE_NULL_FIELDS else ""
            if k in lv.STRING_NUMERIC_FIELDS and isinstance(x, str) and x.strip() and \
                    lv.parse_numeric_string(x) is not None:
                x = lv.parse_numeric_string(x)
            if k == "reproduced_se_n":
                x = _se_n_as_read(x)
            v[k] = x
        rows.append(v)
    return rows


def verify_read_cells(ledger_path, ids=None, exhibit=None, section=None):
    """The ledger's values as Cells, in the ledger's order, each with its first appearance in the
    validator's reading order (appearance_order: doc, section, page, seq). The file is validated first:
    a ledger the validator's structural checks refuse (S0 unreadable, S1 top level, S2 fields, S26
    enumeration) raises LedgerRefused naming them. `ids` keeps the named value_ids; `exhibit` keeps the
    values one of whose appearances has that `element`; `section` keeps the values one of whose
    appearances is in that section (abstract, introduction, body, appendix)."""
    ledger_path = os.path.abspath(ledger_path)
    if not os.path.exists(ledger_path):
        raise LedgerRefused("S0 ledger %s missing" % ledger_path)
    errors = _validate_ledger_file(ledger_path)
    if errors:
        raise LedgerRefused("the ledger validator refuses %s: %s" % (ledger_path, "; ".join(errors)))
    with open(ledger_path, encoding="utf-8") as fh:
        ledger = json.load(fh)
    apps = [a for a in ledger.get("appearances", []) if isinstance(a, dict)]
    order = sorted(range(len(apps)), key=lambda i: lv.appearance_order(apps[i]))
    first, by_value = {}, {}
    for rank, i in enumerate(order, 1):
        a = apps[i]
        by_value.setdefault(a.get("value_id"), []).append(a)
        first.setdefault(a.get("value_id"), (rank, a))
    want = set(ids) if ids else None
    cells = []
    for v in _values_as_read([r for r in ledger.get("values", []) if isinstance(r, dict)]):
        vid = v.get("value_id")
        if want is not None and vid not in want:
            continue
        mine = by_value.get(vid, [])
        if exhibit is not None and not any(a.get("element") == exhibit for a in mine):
            continue
        if section is not None and not any(a.get("section") == section for a in mine):
            continue
        rank, a = first.get(vid, (0, None))
        cells.append(Cell(
            value_id=vid, printed=v.get("printed"), printed_parsed=v.get("printed_parsed"),
            printed_decimals=v.get("printed_decimals"), comparison_class=v.get("comparison_class"),
            reproduced=v.get("reproduced"), reproduced_se=v.get("reproduced_se"),
            reproduced_se_method=v.get("reproduced_se_method"), se_n=v.get("reproduced_se_n"),
            status=v.get("status"),
            exhibit=(a.get("element") if a else ""),
            location=("%s:%s:p%s" % (a.get("doc"), a.get("section"), a.get("page")) if a else ""),
            appearance_index=rank))
    return cells


def _tsv_field(x):
    if x is None:
        return ""
    if lv.is_range(x):
        return json.dumps({"min": x["min"], "max": x["max"]})
    if lv.is_num(x):
        return _num_repr(x)
    return " ".join(str(x).split("\t")).replace("\n", " ")


def write_cells_tsv(cells, path):
    """The Cells as a tab-separated table (the fields of CELL_FIELDS, a header row, a range written as
    its JSON object, an empty cell as the empty string): what the R, MATLAB and Stata modules read back
    from `python3 -m tools.verify read-cells`."""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\t".join(CELL_FIELDS) + "\n")
        for c in cells:
            fh.write("\t".join(_tsv_field(getattr(c, k)) for k in CELL_FIELDS) + "\n")
    return path


def smoke_line(counts, label=None):
    """The SMOKE line from its counts (the one grammar every language prints): `SMOKE [<label> ]cells=<n>
    reproduced=<n> differs=<n> na=<n> stops=<n>`."""
    return "SMOKE %scells=%d reproduced=%d differs=%d na=%d stops=%d" % (
        ("%s " % label) if label else "", counts["cells"], counts["reproduced"], counts["differs"], counts["na"],
        counts["stops"])


def verify_smoke(ledger_path, port_value=1.0, out=None, label=None):
    """Every cell of a ledger through verify_cell with one stand-in port value (1.0 unless given): the
    ledger is read with verify_read_cells -- a refused ledger prints `REFUSED [<label> ]<why>` and returns
    {"refused": True, "cells": 0, ...} -- then verify_cell(cell, port_value, out=out) runs on each cell in the
    ledger's order, every exception caught, printed as one line `SMOKE-STOP <value_id> <ExceptionName>:
    <message>` (to stdout, and `out` when given) and counted, and the SMOKE line closes the run:
    `SMOKE [<label> ]cells=<n> reproduced=<n> differs=<n> na=<n> stops=<n>` (smoke_line). The counts are
    the statuses verify_cell returned (`na=` counts the NA statuses, none from verify_cell) -> the dict
    {refused, cells, reproduced, differs, na, stops}; a reader failing on a ledger the validator does not
    refuse is one stop under the value_id `-`, and the SMOKE line follows with cells=0. A library in order gives stops=0 on every ledger the
    validator accepts: the smoke is the test of that, the statuses on a stand-in value carry no verdict."""
    counts = {"refused": False, "cells": 0, "reproduced": 0, "differs": 0, "na": 0, "stops": 0}
    try:
        cells = verify_read_cells(ledger_path)
    except LedgerRefused as e:
        line = "REFUSED %s%s" % (("%s " % label) if label else "", _one_line(str(e)))
        print(line)
        if out is not None:
            verify_emit(out, line)
        counts["refused"] = True
        return counts
    except Exception as e:  # noqa: BLE001 -- a reader failing on an accepted ledger is a stop, named and counted
        cells = []
        line = "SMOKE-STOP - %s: %s" % (type(e).__name__, _one_line(str(e)))
        print(line)
        if out is not None:
            verify_emit(out, line)
        counts["stops"] += 1
    counts["cells"] = len(cells)
    for c in cells:
        try:
            status = verify_cell(c, port_value, out=out)
        except Exception as e:  # noqa: BLE001 -- the smoke names and counts every stop
            line = "SMOKE-STOP %s %s: %s" % (c.value_id, type(e).__name__, _one_line(str(e)))
            print(line)
            if out is not None:
                verify_emit(out, line)
            counts["stops"] += 1
            continue
        key = {"REPRODUCED": "reproduced", "DIFFERS": "differs", "NA": "na"}.get(status)
        if key is not None:
            counts[key] += 1
    line = smoke_line(counts, label)
    print(line)
    if out is not None:
        verify_emit(out, line)
    return counts


# --------------------------------------------------------------------------
# the leg fixtures: one table, every language pinned to this oracle
# --------------------------------------------------------------------------

# (port value, token, decimals, class, se, se_method, se_n, note): synthetic magnitudes, the test's own
LEG_FIXTURE_INPUTS = (
    (0.4137, "0.414", None, "plain", None, None, None, "half-unit within"),
    (0.1175, "0.118", None, "plain", None, None, None, "half-unit: an exact decimal tie, the bound inclusive"),
    (-0.1175, "-0.118", None, "plain", None, None, None, "half-unit: the tie on a negative print"),
    (0.1185, "0.118", None, "plain", None, None, None, "half-unit: the tie from above"),
    (0.004, "0.00", None, "plain", None, None, None, "half-unit around a printed zero"),
    (0.0, "0", None, "plain", None, None, None, "half-unit: zero against zero"),
    (1000.4, "1,000", None, "plain", None, None, None, "half-unit with grouping commas"),
    (0.123, "(0.123)", None, "plain", None, None, None, "half-unit through a bracket wrapper"),
    (45.0, "45%", None, "plain", None, None, None, "half-unit through a percent sign"),
    (2.26e-05, "2.26E-05", None, "plain", None, None, None, "half-unit on scientific notation"),
    (0.228, ".228", None, "plain", None, None, None, "half-unit on a leading-dot print"),
    (0.228, ".228", None, "leading-zero", None, None, None, "leading-zero class"),
    (0.4137, "0.414", 2, "plain", None, None, None, "half-unit at the given decimals"),
    (-0.25, "–0.25", None, "sign-glyph", None, None, None, "sign-glyph: an en dash read as the minus"),
    (-0.25, "–0.25", None, "plain", None, None, None, "plain: an en dash is not read"),
    (0.1194, "0.118", None, "plain", None, None, None, "no leg: outside the half unit, not a truncation"),
    (-0.414, "0.414", None, "plain", None, None, None, "a sign flip meets no leg"),
    (1234.9, "1234", None, "plain", None, None, None, "relative-0.1pct before printed-truncation: both met, the order names the leg"),
    (0.1189, "0.118", None, "plain", None, None, None, "printed-truncation: the relative leg before it is not met"),
    (-1.4591, "-1.45", None, "plain", None, None, None, "printed-truncation toward zero"),
    (0.42, "about 0.5", None, "plain", None, None, None, "prose-approx from the hedge"),
    (0.42, "0.5", None, "prose-approx", None, None, None, "prose-approx from the class"),
    (0.42, "0.5", None, "plain", None, None, None, "no hedge, no prose-approx"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", None, "port-mc-3se"),
    (0.41, "0.414", None, "plain", 0.002, "printed-se", None, "port-mc-3se refused: not the port's own error"),
    (0.41, "0.414", None, "plain", 0.001, "bootstrap-se", None, "port-mc-3se: beyond three errors"),
    (0.41, "0.414", None, "plain", 0.0, "mc-se", None, "port-mc-3se refused: a zero error"),
    (0.4142, "0.414", None, "plain", 0.002, "mc-sd:batch-means", None, "half-unit before port-mc-3se"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", 3, "port-mc-3se: a sweep of 3, the count named"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", 5, "port-mc-3se: a sweep of 5"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", 12, "port-mc-3se: a sweep of 12"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", "", "port-mc-3se: an empty sweep count, the count not stated"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", "3 seeds", "port-mc-3se: a sweep count stated in words names its leading number"),
    (0.41, "0.414", None, "plain", 0.002, "bootstrap-se", "the bootstrap draws", "port-mc-3se: a description without a leading number, the count not stated"),
    (0.41, "0.414", None, "plain", 0.002, "mc-sd-over-runs", 1, "port-mc-3se: a sweep of 1"),
    (0.41, "0.414", None, "plain", 0.002, "mc-sd-over-seeds:batch-means", "7 runs", "port-mc-3se: a count in words under a token with a detail"),
    (0.41, "0.414", None, "plain", 0.002, "monte-carlo", 400, "port-mc-3se: a sweep of 400"),
    (0.41, "0.414", None, "plain", 0.001, "mc-se", 400, "port-mc-3se: the port's error alone misses, no paper-n word"),
    (0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-100", 400, "port-mc-3se: paper-n 100 named, the port's error alone misses"),
    (0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-100", "", "port-mc-3se: paper-n 100 named beside a count not stated, the port's error alone"),
    (0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-many", 400, "port-mc-3se: paper-n not a whole number is not named, the port's error alone"),
    (0.41, "0.414", None, "plain", 0.001, "mc-sd:batch-means.paper-n-100", 400, "port-mc-3se: paper-n 100 as a later word of the detail is named, the port's error alone"),
    (0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-1.5", 400, "port-mc-3se: paper-n-1.5 is not a whole-digits word and is not named, the port's error alone"),
    (0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-1_000", 400, "port-mc-3se: paper-n-1_000 is not a whole-digits word and is not named, the port's error alone"),
    (0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-2.5e3", 400, "port-mc-3se: paper-n-2.5e3 is not a whole-digits word and is not named, the port's error alone"),
    (12.5, "less than 20 percent", None, "plain", None, None, None, "bound: words"),
    (25.0, "less than 20 percent", None, "plain", None, None, None, "bound not met"),
    (0.5, "at least 0.5", None, "plain", None, None, None, "bound: inclusive"),
    (3.0, "at most 3", None, "plain", None, None, None, "bound: at most"),
    (0.7, "not less than 0.5", None, "plain", None, None, None, "bound: a negated phrase"),
    (0.03, "<=0.05", None, "plain", None, None, None, "bound: the symbol form"),
    (-0.03, "<0.05", None, "plain", None, None, None, "bound: met whatever the sign"),
    (1.0, "n.s.", None, "plain", None, None, None, "no reading, no bound"),
    (0.95, "1.0", None, "plain", None, None, None, "half-unit: the tie at one decimal, the digit strings padded"),
    (0.949, "1.0", None, "plain", None, None, None, "no leg: below the tie at one decimal"),
    (49, "1e2", None, "plain", None, None, None, "no leg: a whole port value against an exponent print"),
    (0.005, "0.00", None, "plain", None, None, None, "half-unit: the tie at a printed zero"),
    (45.0, "44.9", None, "plain", None, None, None, "a whole port value written as its digits alone, the leg relative-0.1pct"),
    (1000.0, "1,001", None, "plain", None, None, None, "a whole port value of four digits, the leg relative-0.1pct"),
    (0.0, "0.001", None, "plain", None, None, None, "a port value of zero written 0, no leg"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", "400.0", "port-mc-3se: a count given as the numeric text 400.0 names 400"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", "-5", "port-mc-3se: a negative count is no count, the count not stated"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", "\u0663 seeds", "port-mc-3se: a count in digits that are not ASCII is no count, the count not stated"),
    (0.41, "0.414", None, "plain", 0.002, "\u00a0mc-se", 400, "port-mc-3se: a method token with a no-break space U+00A0 before its head is read at the head, the ends of the head stripped of the whitespace table"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", "\u00a012", "port-mc-3se: a count with a no-break space U+00A0 before its digits names 12, the ends of the field stripped of the whitespace table"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", "\v12", "port-mc-3se: a count with a vertical tab before its digits names 12"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", "\u300012 seeds", "port-mc-3se: a description with an ideographic space U+3000 before its leading count names 12"),
    (-0.189, "\u20130.189", None, "sign glyph", None, None, None, "the class name is read as written, no alias or fold applied: sign glyph with an inner space is no class of the module, and the en dash under an unknown class reads plainly"),
    (-0.189, "\u20130.189", None, " sign-glyph ", None, None, None, "the class name is read as written, its outer blanks kept: sign-glyph with a space at either end is no class of the module, and the en dash under it reads plainly (the Stata module takes class() as typed, class(\" sign-glyph \"), and drops one pair of outer double quotes)"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se:paper-n-100 ", 400, "port-mc-3se: the method's :<detail> is read as written, its trailing blank kept, so paper-n-100 followed by a blank is not a whole-digits word and names no count; the port's count alone (the Stata module takes semethod() as typed, semethod(\"mc-se:paper-n-100 \"), and drops one pair of outer double quotes)"),
    (-0.189, "\u22120.189", None, "plain", None, None, None, "plain: the minus sign U+2212 read as the minus, the glyph kept in the line"),
    (-0.189, "\u2212.189", None, "plain", None, None, None, "plain: the minus sign U+2212 before a dropped leading zero"),
    (-0.189, "\u20130.189", None, "sign-glyph", None, None, None, "sign-glyph: an en dash U+2013 read as the minus"),
    (-0.189, "\u20120.189", None, "sign-glyph", None, None, None, "sign-glyph: a figure dash U+2012 read as the minus"),
    (-0.189, "\u2012.189", None, "leading-zero", None, None, None, "leading-zero: a figure dash read as the minus, the leading zero restored"),
    (-0.189, "\u20120.189", None, "plain", None, None, None, "plain: a figure dash is not read"),
    (8500000100000000, "8e15", None, "plain", None, None, None, "printed-truncation at a negative decimal: the print 8e15 at the place -15, the port value truncated there"),
    (8.5e15, "8e15", None, "plain", None, None, None, "half-unit at a negative decimal: the exact tie on an exponent print"),
    (8.5e15, "9e15", None, "plain", None, None, None, "half-unit at a negative decimal: the tie from below"),
    (1.2300001e20, "1.23e20", None, "plain", None, None, None, "half-unit on an exponent print with a two-digit mantissa"),
    (-0.0, "0", None, "plain", None, None, None, "a zero of either sign is written 0"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", 9007199254740993, "port-mc-3se: a count above 2^53 given as digits is named as its digits"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", 9007199254740993.0, "port-mc-3se: a count above 2^53 given as a float is named as the whole number the double holds"),
    (0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-5.paper-n-7", 400, "port-mc-3se: two paper-n words name no count"),
    (0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-\u0663", 400, "port-mc-3se: a paper-n word in digits that are not ASCII names no count"),
    (0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-007", 400, "port-mc-3se: paper-n-007 names 7, the whole number its digits spell"),
    (0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-000100", 400, "port-mc-3se: paper-n-000100 names 100, the digits without their leading zeros"),
    (0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-000", 400, "port-mc-3se: paper-n-000 names 0"),
    (float("nan"), "0.5", None, "plain", None, None, None, "a port value that is not a number meets no numeric leg and is named so (no sign flip)"),
    (1000.4, "1\u00a0000", None, "plain", None, None, None, "a token with a no-break space U+00A0 is written in quotes with the escape"),
    (1000.4, "1\u2009000", None, "plain", None, None, None, "a token with a thin space U+2009 is written in quotes with the escape"),
    (1000.4, "1\u202f000", None, "plain", None, None, None, "a token with a narrow no-break space U+202F is written in quotes with the escape"),
    (0.4137, "0.414\u0085", None, "plain", None, None, None, "a token with a next line U+0085 is written in quotes with the escape"),
    (0.4137, "0.414\u2002", None, "plain", None, None, None, "a token with an en space U+2002 is written in quotes with the escape"),
    (0.4137, "0.414\u2028", None, "plain", None, None, None, "a token with a line separator U+2028 is written in quotes with the escape"),
    (0.4137, "0.414\u2029", None, "plain", None, None, None, "a token with a paragraph separator U+2029 is written in quotes with the escape"),
    (0.4137, "0.414\u007f", None, "plain", None, None, None, "a token with DEL is written in quotes with the escape"),
    (0.4137, "0.414\\", None, "plain", None, None, None, "a token with a backslash is written in quotes with the escape"),
    (0.4137, "0.414\u00b7", None, "plain", None, None, None, "a token with a middle dot is written bare: a non-ASCII character that is neither whitespace nor format"),
    (4.375e30, "437e28", None, "plain", None, None, None, "half-unit at a negative decimal: the exact tie on an exponent print at 10^28, the token read as the nearest double"),
    (3.5e23, "3e23", None, "plain", None, None, None, "half-unit at a negative decimal: the tie at 10^23 on the shortest digits, the double itself above it"),
    (2.0 ** -1048, "0.000", None, "plain", None, None, None, "half-unit around a printed zero on a subnormal port value, written in its shortest form"),
    (1.1451142445049154e-299, "0.000", None, "plain", None, None, None, "half-unit around a printed zero on a p-value of the order of 1e-299"),
    (0.635, "\u20020.635", None, "sign-glyph", None, None, None, "sign-glyph: an en space U+2002 before the digits is stripped at the end of the token, not read as the minus"),
    (0.635, "\u00a00.635", None, "sign-glyph", None, None, None, "sign-glyph: a no-break space U+00A0 before the digits is stripped, not read as the minus"),
    (0.635, "\u30000.635", None, "sign-glyph", None, None, None, "sign-glyph: an ideographic space U+3000 before the digits is stripped, not read as the minus"),
    (0.635, "\f0.635", None, "sign-glyph", None, None, None, "sign-glyph: a form feed before the digits is stripped, not read as the minus"),
    (0.635, "\v0.635", None, "sign-glyph", None, None, None, "sign-glyph: a vertical tab before the digits is stripped, not read as the minus"),
    (0.635, "\u20020.635\u00a0", None, "plain", None, None, None, "plain: whitespace of the table at both ends of the token is stripped"),
    (0.635, "0.635", None, "token-reading", None, None, None, "token-reading: the value of record is the recorded printed_parsed, never the print; a bare call records none and reads DIFFERS"),
    (1.0, "3.1e+35", None, "plain", None, None, None, "a port far below a large positive-exponent print meets no leg (half-unit at -34 decimals, relative, truncation)"),
    (3.1e35, "1", None, "plain", None, None, None, "a port far above a small print meets no leg"),
    (3.1e35, "3.1e+35", None, "plain", None, None, None, "a large positive-exponent print met by its own value at -34 decimals"),
    (0.5, "<1", None, "sign-glyph", None, None, None, "sign-glyph: the leading glyph run `<` reads as the minus (parsed -1), the numeric legs miss, and the bound the print states is met: the bound leg"),
    (0.5, "less than 1", None, "sign-glyph", None, None, None, "sign-glyph: the words before the digits read as the minus (parsed -1); the bound leg is met"),
    (2, "<1", None, "sign-glyph", None, None, None, "sign-glyph: a sign flip against -1 meets no numeric leg and the bound <1 is not met: DIFFERS, the bound's detail last"),
    (0.5, "<1", None, "plain", None, None, None, "plain: `<1` yields no numeric reading; the bound alone, met"),
    (0.5, "less than 1", None, "plain", None, None, None, "plain: the bound in words, met"),
    (2, "<1", None, "plain", None, None, None, "plain: the bound alone, not met"),
    (0.41, "0.414", None, "plain", 0.002, "printed-se:it's", None, "a refused method token holding a single quote is quoted in double quotes, as Python's repr writes it"),
    (0.41, "0.414", None, "plain", 0.002, "printed\\se", None, "a refused method token holding a backslash: the backslash doubled"),
    (0.41, "0.414", None, "plain", 0.002, "mc\u00a0se", None, "a refused method token holding a no-break space U+00A0: written \\xa0"),
    (0.41, "0.414", None, "plain", 0.002, "mc\x01se", None, "a refused method token holding a control character U+0001: written \\x01"),
    (0.41, "0.414", None, "plain", 0.002, "mc\u0600se", None, "a refused method token holding an Arabic number sign U+0600, a format character: written \\u0600"),
    (0.41, "0.414", None, "plain", 0.002, "mc\ue000se", None, "a refused method token holding a private-use code point U+E000: written \\ue000"),
    (0.41, "0.414", None, "plain", 0.002, 'printed-se:"x"', None, "a refused method token whose last character is a double quote: the repr in single quotes ends in a double quote followed by a single quote, and the detail carries it in every language"),
    (0.41, "0.414", None, "plain", 0.002, "it's \"x\"", None, "a refused method token holding a single quote and double quotes: in single quotes, the single quote escaped, the double quotes kept"),
    (-0.189, "\u20130.189", None, '"plain"', None, None, None, "a class written with its own double quotes is no class of the module: the name is read as written, the quotes its characters, and the en dash is not read"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", '"3" seeds', "a count whose leading word is in double quotes names no count: the word is not a run of digits"),
    (0.41, "0.414", None, "plain", 0.002, "printed-se:$S_DATE", None, "a refused method token holding a dollar sign and a name: read as written, never as a macro, and quoted as Python's repr writes it"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se`", None, "a method token ending in a backtick: read as written in every language; its head is port-own"),
    (0.41, "0.414", None, "plain", 0.002, "mc-se", "a \"x\"' b", "a count holding a double quote followed by a single quote: read as written in every language, and names no count"),
    (-0.189, "\u20130.189", None, "sign-glyph\"'", None, None, None, "a class ending in a double quote and a single quote is no class of the module: read as written, the en dash not read"),
)
LEG_FIXTURE_FIELDS = ("port", "token", "decimals", "class", "se", "se_method", "se_n", "status", "leg", "parsed",
                      "detail", "line", "note")
FIXTURE_VALUE_ID = "fx"


def leg_fixture_rows():
    """The fixture table: every input of LEG_FIXTURE_INPUTS with the status, leg, parsed form and detail this
    oracle returns for it (`se_n` written as the number or the text given, empty where none) and `line`, the
    VERIFY-CELL line verify_cell prints for the row under the value_id `fx` (the one line every language's
    selftest compares whole: mark, status, leg, port, printed, parsed, decimals, detail)."""
    rows = []
    for port, token, dec, cls, se, sem, se_n, note in LEG_FIXTURE_INPUTS:
        status, leg, parsed, detail = verify_compare(port, token, dec, cls, se, sem, se_n)
        d = _decimals_of(_readings(token, cls), dec)
        line = cell_line(FIXTURE_VALUE_ID, status, leg, port, token, parsed, d, detail)
        rows.append({"port": _num_repr(port), "token": token, "decimals": "" if dec is None else str(dec),
                     "class": cls, "se": "" if se is None else _num_repr(se), "se_method": sem or "",
                     "se_n": "" if se_n is None else (_num_repr(se_n) if lv.is_num(se_n) else str(se_n)),
                     "status": status, "leg": leg, "parsed": parsed, "detail": _one_line(detail), "line": line,
                     "note": note})
    return rows


FIXTURE_HEADER = (
    "# SPDX-License-Identifier: MIT\n"
    "# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by "
    "Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.\n"
    "# The leg fixtures of tools/verify: written by `python3 -m tools.verify fixtures --tsv <path>` from\n"
    "# verify_lib.py's own calls to the ledger validator; the selftest of every language reads this table\n"
    "# and asserts its verify_compare returns the status, leg, parsed form and detail of each row and its\n"
    "# verify_cell prints the row's line whole (the column `line`, under the value_id fx). Lines opening with #\n"
    "# are comments; the first other line is the header row.\n")


def write_leg_fixtures(path):
    rows = leg_fixture_rows()
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(FIXTURE_HEADER)
        fh.write("\t".join(LEG_FIXTURE_FIELDS) + "\n")
        for r in rows:
            fh.write("\t".join(r[k] for k in LEG_FIXTURE_FIELDS) + "\n")
    return len(rows)


def read_leg_fixtures(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        header = None
        for ln in fh:
            ln = ln.rstrip("\n")
            if not ln or ln.startswith("#"):
                continue
            if header is None:
                header = ln.split("\t")
                continue
            rows.append(dict(zip(header, ln.split("\t"))))
    return rows
