# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""The selftest of tools/verify's Python module: the legs against the fixture table (tests/leg_fixtures.tsv,
which this test asserts equals the table the module writes from its own calls to the ledger validator), every
row's whole VERIFY-CELL line, the line grammar and its parse, the NA reasons, the verdict count, the pin and its
refusals, verify_require, the site-packages layout, the ledger reader and its refusals, and the command line.

Run: python3 -m pytest -q tools/verify/tests
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools.verify import verify_lib as V  # noqa: E402

FIXTURES = os.path.join(HERE, "leg_fixtures.tsv")
LEDGER_OK = os.path.join(ROOT, "tools", "ledger", "summary_fixtures", "resampling", "ledger", "ledger.json")
CASE_OK = os.path.join(HERE, "fixtures", "case_ok", "ledger", "ledger.json")


def _rows():
    return V.read_leg_fixtures(FIXTURES)


def test_oracle_is_the_ledger_validator():
    assert os.path.samefile(V.lv.__file__, os.path.join(ROOT, "tools", "ledger", "ledger_validate.py"))
    for name in ("leg_holds", "rounds_to", "truncates_to", "read_bound", "bound_holds", "parse_published",
                 "print_readings", "se_method_port_own", "port_se_for_leg", "se_sweep_count", "se_paper_count", "validate",
                 "appearance_order"):
        assert callable(getattr(V.lv, name))


def test_fixture_table_equals_the_oracles_rows(tmp_path):
    """The shipped table is what the module writes: a change of the validator's legs shows here first."""
    out = tmp_path / "leg_fixtures.tsv"
    n = V.write_leg_fixtures(str(out))
    assert n == len(V.LEG_FIXTURE_INPUTS) == 133
    assert V.read_leg_fixtures(str(out)) == _rows()
    text = open(FIXTURES, encoding="utf-8").read()
    assert text.startswith("# SPDX-License-Identifier: MIT\n")
    assert text == open(str(out), encoding="utf-8").read()


@pytest.mark.parametrize("row", _rows(), ids=[r["note"] for r in _rows()])
def test_compare_returns_the_fixture_row(row, capsys):
    """Every row: the status, leg, parsed form and detail of verify_compare, and the whole VERIFY-CELL line of
    verify_cell (its mark, status, leg, port, printed, parsed, decimals and detail), as the table pins them."""
    dec = int(row["decimals"]) if row["decimals"] else None
    se = float(row["se"]) if row["se"] else None
    status, leg, parsed, detail = V.verify_compare(float(row["port"]), row["token"], dec, row["class"], se,
                                                   row["se_method"] or None, row["se_n"] or None)
    assert (status, leg, parsed) == (row["status"], row["leg"], row["parsed"]), detail
    assert V._one_line(detail) == row["detail"]
    assert status in V.STATUSES[:2]
    assert V.verify_cell(V.FIXTURE_VALUE_ID, float(row["port"]), row["token"], dec, row["class"], se,
                         row["se_method"] or None, None, row["se_n"] or None) == status
    assert capsys.readouterr().out.splitlines()[-1] == row["line"]
    p = V.parse_verify_line(row["line"])
    assert (p["status"], p["leg"], p["parsed"], p["detail"]) == (status, leg, parsed, row["detail"])
    assert p["mark"] == V.LINE_MARKS[status]


_SWEEP_ROWS = [r for r in _rows() if r["se_n"]]
_SWEEP_DETAIL = "port-mc-3se: |0.41 - 0.414| <= 3 x 0.002 (reproduced_se_n %s)"
_ALONE_DETAIL = "port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n %s)"
_PAPER_DETAIL = "port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n %s, paper-n %s)"


def test_sweep_rows_name_the_count():
    """The se_n rows: every one at the port's error 0.002 meets port-mc-3se (the README sets no minimum on the
    count) and its detail names the count as the validator reads it -- the integer, a description's leading
    whole number, or `count not stated`; at 0.001 the port's error alone misses whatever the method's detail
    states: the leg is the row of the README of the companion repository MetaEconomics/AIDataEditorDatabase
    (https://github.com/MetaEconomics/AIDataEditorDatabase), and a `paper-n-<m>` word is named on the line as `, paper-n <m>`
    where it is ASCII digits and nothing follows it; `paper-n-1.5`, `paper-n-1_000` and `paper-n-2.5e3` name none."""
    assert len(_SWEEP_ROWS) == 32
    by_n = {(r["se_n"], r["se_method"]): r for r in _SWEEP_ROWS}
    assert len(by_n) == 32
    for key, status, leg, detail in ((("400", "mc-se"), "DIFFERS", "-", _ALONE_DETAIL % "400"),
                                     (("400", "mc-se:paper-n-100"), "DIFFERS", "-", _PAPER_DETAIL % ("400", "100")),
                                     (("400", "mc-se:paper-n-many"), "DIFFERS", "-", _ALONE_DETAIL % "400"),
                                     (("400", "mc-sd:batch-means.paper-n-100"), "DIFFERS", "-", _PAPER_DETAIL % ("400", "100")),
                                     (("400", "mc-se:paper-n-1.5"), "DIFFERS", "-", _ALONE_DETAIL % "400"),
                                     (("400", "mc-se:paper-n-1_000"), "DIFFERS", "-", _ALONE_DETAIL % "400"),
                                     (("400", "mc-se:paper-n-2.5e3"), "DIFFERS", "-", _ALONE_DETAIL % "400"),
                                     (("400", "mc-se:paper-n-007"), "DIFFERS", "-", _PAPER_DETAIL % ("400", "7")),
                                     (("400", "mc-se:paper-n-000100"), "DIFFERS", "-", _PAPER_DETAIL % ("400", "100")),
                                     (("400", "mc-se:paper-n-000"), "DIFFERS", "-", _PAPER_DETAIL % ("400", "0"))):
        row = by_n[key]
        assert (row["status"], row["leg"]) == (status, leg), key
        assert "; " + detail + "; " in "; " + row["detail"] + "; ", key   # the paper-n line carries a `; ` of its own
    assert sum(1 for r in _SWEEP_ROWS if (r["status"], r["leg"]) == ("REPRODUCED", "port-mc-3se")) == 20
    # the ends of the method head and of the count stripped of the whitespace table, as every language's reader strips them
    for key in (("400", "\u00a0mc-se"), ("\u00a012", "mc-se"), ("\v12", "mc-se"), ("\u300012 seeds", "mc-se")):
        assert (by_n[key]["status"], by_n[key]["leg"]) == ("REPRODUCED", "port-mc-3se"), key
        assert by_n[key]["detail"] == _SWEEP_DETAIL % ("400" if key[1] != "mc-se" else "12"), key
    no_count = [r for r in _rows() if r["se_method"] == "mc-se:paper-n-100" and not r["se_n"]]
    assert len(no_count) == 1 and (no_count[0]["status"], no_count[0]["leg"]) == ("DIFFERS", "-")
    assert "; " + _PAPER_DETAIL % ("count not stated", "100") + "; " in "; " + no_count[0]["detail"] + "; "
    assert [r["note"] for r in _rows() if "paper-n" in r["note"] and r["se"] == "0.001"] == [
        "port-mc-3se: the port's error alone misses, no paper-n word",
        "port-mc-3se: paper-n 100 named, the port's error alone misses",
        "port-mc-3se: paper-n 100 named beside a count not stated, the port's error alone",
        "port-mc-3se: paper-n not a whole number is not named, the port's error alone",
        "port-mc-3se: paper-n 100 as a later word of the detail is named, the port's error alone",
        "port-mc-3se: paper-n-1.5 is not a whole-digits word and is not named, the port's error alone",
        "port-mc-3se: paper-n-1_000 is not a whole-digits word and is not named, the port's error alone",
        "port-mc-3se: paper-n-2.5e3 is not a whole-digits word and is not named, the port's error alone",
        "port-mc-3se: two paper-n words name no count",
        "port-mc-3se: a paper-n word in digits that are not ASCII names no count",
        "port-mc-3se: paper-n-007 names 7, the whole number its digits spell",
        "port-mc-3se: paper-n-000100 names 100, the digits without their leading zeros",
        "port-mc-3se: paper-n-000 names 0"]
    assert V.lv.se_paper_count("mc-se:paper-n-007") == 7 and V.lv.se_paper_count("mc-se:paper-n-000100") == 100 and V.lv.se_paper_count("mc-se:paper-n-000") == 0
    assert V.lv.se_paper_count("mc-se:paper-n-100") == 100 and V.lv.se_paper_count("mc-sd:batch-means.paper-n-100") == 100
    assert V.lv.se_paper_count("mc-se:paper-n-many") is None and V.lv.se_paper_count("mc-se") is None
    assert V.lv.se_paper_count("mc-se:paper-n-100.batch-means") is None and V.lv.se_paper_count("mc-se:x_paper-n-7") == 7
    # the one rule of every language's paper-n reader: exactly one `paper-n-<ASCII digits>` word, the last word of the
    # detail, nothing after it -- two words, digits that are not ASCII and a line break after the digits name none
    assert V.lv.se_paper_count("mc-se:paper-n-5.paper-n-7") is None and V.lv.se_paper_count("mc-se:paper-n-\u0663") is None
    assert V.lv.se_paper_count("mc-se:paper-n-100\n") is None and V.lv.se_paper_count("mc-se:paper-n-9007199254740993") == 9007199254740993
    for word, count in (("paper-n-5.paper-n-7", "400"), ("paper-n-\u0663", "400"), ("paper-n-100\n", "400")):
        assert (by_n[("400", "mc-se:" + word)]["detail"] if word in ("paper-n-5.paper-n-7", "paper-n-\u0663")
                else V.verify_compare(0.41, "0.414", None, "plain", 0.001, "mc-se:" + word, 400)[3]).startswith(
            "half-unit at 3 decimal(s) against 0.414; " + _ALONE_DETAIL % count + "; "), word
    # a count above 2^53: a string of digits is carried as its digits, a float as the whole number the double holds
    assert V._se_n_as_read("9007199254740993") == 9007199254740993 and V._se_n_as_read(9007199254740993.0) == 9007199254740992
    assert V._se_n_as_read(9007199254740993) == 9007199254740993 and V._se_n_as_read("0400") == 400 and V._se_n_as_read("1e16") == 10 ** 16
    assert by_n[("9007199254740993", "mc-se")]["detail"] == _SWEEP_DETAIL % "9007199254740993"
    assert by_n[("9007199254740992", "mc-se")]["detail"] == _SWEEP_DETAIL % "9007199254740992"
    assert V.verify_mc(0.41, "0.414", 0.002, "mc-se", 9007199254740993.0)[2] == _SWEEP_DETAIL % "9007199254740992"
    assert V.verify_mc(0.41, "0.414", 0.002, "mc-se", "9007199254740993")[2] == _SWEEP_DETAIL % "9007199254740993"
    for key, count in ((("3", "mc-se"), "3"), (("5", "mc-se"), "5"), (("12", "mc-se"), "12"),
                       (("3 seeds", "mc-se"), "3"), (("the bootstrap draws", "bootstrap-se"), "count not stated"),
                       (("1", "mc-sd-over-runs"), "1"), (("7 runs", "mc-sd-over-seeds:batch-means"), "7"),
                       (("400", "monte-carlo"), "400"), (("400.0", "mc-se"), "400"), (("-5", "mc-se"), "count not stated"),
                       (("\u0663 seeds", "mc-se"), "count not stated")):
        row = by_n[key]
        assert (row["status"], row["leg"], row["detail"]) == ("REPRODUCED", "port-mc-3se", _SWEEP_DETAIL % count), key
    assert V.lv.se_sweep_count("3 seeds") == 3 and V.lv.se_sweep_count("the bootstrap draws") is None
    assert V.lv.se_sweep_count(V._se_n_as_read("3")) == 3 and V._se_n_as_read("") is None
    assert V._se_n_as_read(3.0) == 3 and V._se_n_as_read("3 seeds") == "3 seeds"
    # the count reader of every language: a whole number of one or more (as a number or as ASCII digits, 400.0
    # and "400.0" alike) is the count; a negative, a zero, a fraction, a digit run that is not ASCII, and a
    # description opening with such a run read as no count
    assert V._se_n_as_read(400.0) == 400 and V._se_n_as_read("400.0") == 400 and V._se_n_as_read("400") == 400
    assert V._se_n_as_read(-5) is None and V._se_n_as_read("-5") is None and V._se_n_as_read(0) is None
    assert V._se_n_as_read(2.5) is None and V._se_n_as_read("2.5") is None and V._se_n_as_read(float("nan")) is None
    assert V._se_n_as_read("\u0663") is None and V._se_n_as_read("\u0663 seeds") is None
    assert V._se_n_as_read("the \u0663 seeds") == "the \u0663 seeds" and V._se_n_as_read(True) is None
    for se_n in (400.0, "400.0", "400", 400):
        assert V.verify_mc(0.41, "0.414", 0.002, "mc-se", se_n)[2] == _SWEEP_DETAIL % "400", se_n
    for se_n in (-5, "-5", 0, "0", 2.5, "\u0663", "\u0663 seeds"):
        assert V.verify_mc(0.41, "0.414", 0.002, "mc-se", se_n)[2] == _SWEEP_DETAIL % "count not stated", se_n
    empty = [r for r in _rows() if r["se_method"] == "mc-se" and not r["se_n"]
             and "empty sweep count" in r["note"]]
    assert len(empty) == 1 and (empty[0]["status"], empty[0]["leg"]) == ("REPRODUCED", "port-mc-3se")
    assert empty[0]["detail"] == _SWEEP_DETAIL % "count not stated"
    assert len([r for r in _rows() if "reproduced_se_n" in r["detail"]]) == len(_SWEEP_ROWS) + 5



_MET_ROWS = [r for r in _rows() if r["leg"] not in ("-", "bound", "port-mc-3se") and r["class"] != "prose-approx"]


@pytest.mark.parametrize("row", _MET_ROWS, ids=[r["note"] for r in _MET_ROWS])
def test_the_leg_is_one_the_validator_reads_as_met(row):
    """The leg verify_compare names is among the legs the validator's legs_met reads as met on the same row
    (legs_met admits prose-approx from a hedge in the print only, so the class-declared row is left out)."""
    t, c = V._class_of(row["token"], row["class"])
    v = {"reproduced": float(row["port"]), "printed": t, "comparison_class": c, "printed_parsed": "",
         "printed_decimals": int(row["decimals"]) if row["decimals"] else None,
         "reproduced_se": None, "reproduced_se_method": ""}
    if row["class"] in ("sign-glyph",):
        v["printed_parsed"] = V.lv.fmt_num(float(row["parsed"]))
    met, _ = V.lv.legs_met(v)
    assert row["leg"] in met


def test_printed_legs_in_order():
    """verify_printed names the legs in the Database README's order, the same order verify_compare walks
    (half-unit, relative-0.1pct, printed-truncation, prose-approx): 1234.9 against 1234 meets both the
    relative leg and the truncation, and the order names relative-0.1pct in both functions."""
    assert V.NUMERIC_LEGS == tuple(l for l in V.COMPARE_LEGS if l not in ("port-mc-3se", "bound"))
    assert V.verify_printed(0.4137, "0.414")[:2] == (True, "half-unit")
    assert V.verify_printed(0.1175, "0.118")[:2] == (True, "half-unit")          # the decimal tie, inclusive
    assert V.verify_printed(0.1189, "0.118")[:2] == (True, "printed-truncation")  # relative-0.1pct not met
    assert V.verify_printed(1234.9, "1234")[:2] == (True, "relative-0.1pct")
    assert V.verify_compare(1234.9, "1234")[:2] == ("REPRODUCED", "relative-0.1pct")
    assert V.verify_printed(1233.4, "1234")[:2] == (True, "relative-0.1pct")
    assert V.verify_printed(0.05, "5%", cls="percent-as-fraction")[:2] == (True, "half-unit")
    assert V.verify_printed(0.95, "1.0")[:2] == (True, "half-unit")
    assert V.verify_printed(0.949, "1.0")[:2] == (False, None)
    assert V.verify_printed(49, "1e2")[:2] == (False, None)
    assert V.verify_printed(0.005, "0.00")[:2] == (True, "half-unit")
    for x in (float("inf"), float("-inf"), float("nan")):
        ok, leg, detail = V.verify_printed(x, "0.414")
        assert (ok, leg) == (False, None) and V.verify_compare(x, "0.414")[:2] == ("DIFFERS", "-"), x
    assert V.verify_printed(0.42, "about 0.5")[:2] == (True, "prose-approx")
    assert V.verify_printed(0.42, "0.5", None, "prose-approx")[:2] == (True, "prose-approx")
    ok, leg, detail = V.verify_printed(0.42, "0.5")
    assert (ok, leg) == (False, None) and "prose-approx" not in detail
    ok, leg, detail = V.verify_printed(-0.414, "0.414")
    assert (ok, leg) == (False, None) and "sign flip" in detail
    ok, leg, detail = V.verify_printed(0.4137, "n.s.")
    assert (ok, leg) == (False, None) and "no numeric reading" in detail
    ok, leg, detail = V.verify_printed("0.41", "0.414")
    assert (ok, leg) == (False, None) and "not a number" in detail
    assert V.verify_printed(0.4137, "0.414", 2)[:2] == (True, "half-unit")
    assert V.verify_printed(0.4151, "0.414", 2)[:2] == (True, "half-unit")       # at two decimals both print 0.42
    assert V.verify_printed(0.4151, "0.414")[:2] == (False, None)
    assert V.verify_printed({"min": 0.41, "max": 0.42}, "0.414")[:2] == (True, "half-unit")


def test_bound():
    assert V.verify_bound(12.5, "less than 20 percent") == (True, "<20", "bound: 12.5 <20")
    assert V.verify_bound(25.0, "less than 20 percent")[:2] == (False, "<20")
    assert V.verify_bound(0.5, "at least 0.5")[:2] == (True, ">=0.5")
    assert V.verify_bound(0.5, ">0.5")[:2] == (False, ">0.5")
    ok, parsed, detail = V.verify_bound(0.5, "0.5")
    assert (ok, parsed) == (None, "-") and "reads no bound" in detail
    assert V.verify_bound("x", "at most 3")[0] is False


def test_mc():
    assert V.verify_mc(0.41, "0.414", 0.002, "mc-se")[:2] == (True, "port-mc-3se")
    assert V.verify_mc(0.41, "0.414", 0.001, "mc-se")[0] is False
    ok, leg, detail = V.verify_mc(0.41, "0.414", 0.002, "printed-se")
    assert (ok, leg) == (False, "port-mc-3se") and "not the port's own" in detail
    assert "zero" in V.verify_mc(0.41, "0.414", 0.0, "mc-se")[2]
    assert "pending" in V.verify_mc(0.41, "0.414", "pending", "mc-se")[2]
    assert "magnitude" in V.verify_mc(0.41, "0.414", 0.5, "mc-se")[2]
    assert V.verify_mc(0.41, "0.414", 0.002, "mc-sd-over-seeds")[0] is True
    assert V.verify_mc(0.41, "0.414", 0.002, "bootstrap:cluster")[0] is True
    assert V.verify_mc(0.41, "0.414", 0.002, "bootstrap-cluster")[0] is False
    for se_n, count in ((None, "count not stated"), ("", "count not stated"), (1, "1"), (3, "3"), (5, "5"),
                        (3.0, "3"), ("12", "12"), ("3 seeds", "3"), ("the seeds", "count not stated"),
                        (2.5, "count not stated")):
        ok, leg, detail = V.verify_mc(0.41, "0.414", 0.002, "mc-se", se_n)
        assert (ok, leg, detail) == (True, "port-mc-3se", _SWEEP_DETAIL % count), se_n
    ok, leg, detail = V.verify_mc(0.41, "0.414", 0.001, "mc-se", 3)
    assert (ok, leg, detail) == (False, "port-mc-3se", "port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n 3)")
    assert V.verify_compare(0.41, "0.414", None, "plain", 0.002, "mc-se", 3)[:2] == ("REPRODUCED", "port-mc-3se")
    assert V.verify_compare(0.41, "0.414", None, "plain", 0.002, "mc-se", "3 seeds")[3] == _SWEEP_DETAIL % "3"
    assert V.verify_cell("x", 0.41, "0.414", None, "plain", 0.002, "mc-se", None, 3) == "REPRODUCED"
    assert V.verify_cell("x", 0.41, "0.414", None, "plain", 0.001, "mc-se", se_n=12) == "DIFFERS"
    # the article's own count in the method's detail is named on the line; the leg is the Database README's row
    assert V.verify_mc(0.41, "0.414", 0.001, "mc-se", 400) == (False, "port-mc-3se", _ALONE_DETAIL % "400")
    assert V.verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-100", 400) == (False, "port-mc-3se", _PAPER_DETAIL % ("400", "100"))
    assert V.verify_mc(0.41, "0.414", 0.001, "mc-sd:batch-means.paper-n-100", "400 runs") == (False, "port-mc-3se", _PAPER_DETAIL % ("400", "100"))
    assert V.verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-100", None) == (False, "port-mc-3se", _PAPER_DETAIL % ("count not stated", "100"))
    assert V.verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-100", "the runs") == (False, "port-mc-3se", _PAPER_DETAIL % ("count not stated", "100"))
    assert V.verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-many", 400) == (False, "port-mc-3se", _ALONE_DETAIL % "400")
    assert V.verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-0", 400) == (False, "port-mc-3se", _PAPER_DETAIL % ("400", "0"))
    assert V.verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-1600", 400) == (False, "port-mc-3se", _PAPER_DETAIL % ("400", "1600"))
    assert V.verify_mc(0.41, "0.414", 0.003, "mc-se:paper-n-100", 400) == (True, "port-mc-3se", "port-mc-3se: |0.41 - 0.414| <= 3 x 0.003 (reproduced_se_n 400, paper-n 100)")
    for word in ("paper-n-1.5", "paper-n-1_000", "paper-n-2.5e3"):
        assert V.verify_mc(0.41, "0.414", 0.001, "mc-se:" + word, 400) == (False, "port-mc-3se", _ALONE_DETAIL % "400"), word
    assert V.verify_mc(0.41, "0.414", 0.001, "printed-se:paper-n-100", 400)[2].startswith("port-mc-3se refused: ")
    # the detail is the validator's own leg line, not a second arithmetic; the port's own error alone is compared
    row = V._row(0.41, "0.414", None, "plain", se=0.001, se_method="mc-se:paper-n-100", se_n=400)
    assert V.lv.leg_holds(dict(row, comparison_leg="port-mc-3se")) == (False, _PAPER_DETAIL % ("400", "100"))
    assert V.lv.port_se_for_leg(row, 0.414) == (0.001, None)
    assert V.verify_compare(0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-100", 400) == ("DIFFERS", "-", "0.414", "half-unit at 3 decimal(s) against 0.414; " + _PAPER_DETAIL % ("400", "100") + "; relative-0.1pct: |0.41 - 0.414| / |0.414|; printed-truncation at 3 decimal(s) against 0.414")
    assert V.verify_compare(0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-100", "")[:2] == ("DIFFERS", "-")
    assert V.verify_cell("x", 0.41, "0.414", None, "plain", 0.001, "mc-se:paper-n-100", se_n=400) == "DIFFERS"
    assert V.verify_cell("x", 0.41, "0.414", None, "plain", 0.003, "mc-se:paper-n-100", se_n=400) == "REPRODUCED"


def test_cell_line_and_its_parse(tmp_path, capsys):
    out = V.verify_outfile(str(tmp_path / "logs" / "verify.log"))
    assert os.path.exists(out)
    assert V.verify_cell("x1", 0.4137, "0.414", out=out) == "REPRODUCED"
    assert V.verify_cell("x2", 12.5, "less than 20 percent", out=out) == "REPRODUCED"
    assert V.verify_cell("x3", {"min": 0.41, "max": 0.42}, "0.414", out=out) == "REPRODUCED"
    assert V.verify_cell("x4", 0.1194, "0.118", out=out) == "DIFFERS"
    assert V.verify_cell("x5", 1.0, "n.s.", out=out) == "DIFFERS"
    assert V.verify_cell("x6", -0.25, "–0.25", None, "sign-glyph", out=out) == "REPRODUCED"
    assert V.verify_na("x7", "NONRUNNABLE:SOFTWARE-UNAVAILABLE:toolname", "the routine's software", out=out) == "NA"
    assert V.verify_cell("x8", 45.0, "45%", out=out) == "REPRODUCED"
    assert V.verify_cell("x9", 1000.0, "1,000", out=out) == "REPRODUCED"
    assert V.verify_cell("x10", 0.0, "0", out=out) == "REPRODUCED"
    assert V.verify_cell("x11", float("nan"), "0.414", out=out) == "DIFFERS"
    assert V.verify_cell("x12", float("inf"), "0.414", out=out) == "DIFFERS"
    assert V.verify_cell("x13", float("-inf"), "0.414", out=out) == "DIFFERS"
    assert V.verify_cell("x14", 0.4137, "0.414\t(a)\n\"b\" \\c", out=out) == "DIFFERS"
    assert V.verify_cell("x15", -0.0, "0", out=out) == "REPRODUCED"
    lines = open(out, encoding="utf-8").read().splitlines()
    shown = capsys.readouterr().out.splitlines()
    assert lines == shown
    assert lines[0] == ("VERIFY-CELL x1 PASS status=REPRODUCED leg=half-unit port=0.4137 printed=0.414 parsed=0.414 "
                        "decimals=3 detail=half-unit at 3 decimal(s) against 0.414")
    assert lines[1].startswith('VERIFY-CELL x2 PASS status=REPRODUCED leg=bound port=12.5 printed="less than 20 percent" '
                               "parsed=<20 decimals=- detail=")
    assert lines[2].startswith("VERIFY-CELL x3 PASS status=REPRODUCED leg=half-unit port=0.41..0.42 printed=0.414 ")
    assert lines[3].startswith("VERIFY-CELL x4 FAIL status=DIFFERS leg=- port=0.1194 printed=0.118 parsed=0.118 decimals=3 detail=")
    assert lines[4].startswith("VERIFY-CELL x5 FAIL status=DIFFERS leg=- port=1 printed=n.s. parsed=- decimals=- detail=")
    assert lines[6] == "VERIFY-NA x7 reason=NONRUNNABLE:SOFTWARE-UNAVAILABLE:toolname detail=the routine's software"
    # one serialisation of a number on every line: the digits alone on a whole value, NaN / Inf / -Inf
    assert lines[7].startswith("VERIFY-CELL x8 PASS status=REPRODUCED leg=half-unit port=45 printed=45% parsed=45 decimals=0 ")
    assert lines[8].startswith("VERIFY-CELL x9 PASS status=REPRODUCED leg=half-unit port=1000 printed=1,000 parsed=1000 decimals=0 ")
    assert lines[9].startswith("VERIFY-CELL x10 PASS status=REPRODUCED leg=half-unit port=0 printed=0 parsed=0 decimals=0 ")
    assert lines[10].startswith("VERIFY-CELL x11 FAIL status=DIFFERS leg=- port=NaN printed=0.414 parsed=0.414 decimals=3 ")
    assert lines[11].startswith("VERIFY-CELL x12 FAIL status=DIFFERS leg=- port=Inf printed=0.414 parsed=0.414 decimals=3 detail=half-unit at 3 decimal(s) against 0.414; relative-0.1pct: |Inf - 0.414| / |0.414|; printed-truncation")
    assert lines[12].startswith("VERIFY-CELL x13 FAIL status=DIFFERS leg=- port=-Inf printed=0.414 ")
    # a token with control characters is written in JSON string form, so the line stays one line and reads back
    assert lines[13].startswith('VERIFY-CELL x14 FAIL status=DIFFERS leg=- port=0.4137 printed="0.414\\t(a)\\n\\"b\\" \\\\c" parsed=- ')
    assert all(ln.count("\n") == 0 and "\t" not in ln for ln in lines)
    assert all(" REPRODUCED " not in ln and " DIFFERS " not in ln for ln in lines)
    # a zero of either sign is written 0
    assert lines[14].startswith("VERIFY-CELL x15 PASS status=REPRODUCED leg=half-unit port=0 printed=0 parsed=0 decimals=0 ")
    p = [V.parse_verify_line(ln) for ln in lines]
    assert [x["status"] for x in p] == ["REPRODUCED"] * 3 + ["DIFFERS"] * 2 + ["REPRODUCED", "NA"] + ["REPRODUCED"] * 3 + ["DIFFERS"] * 4 + ["REPRODUCED"]
    assert [x.get("mark") for x in p] == ["PASS"] * 3 + ["FAIL"] * 2 + ["PASS", None] + ["PASS"] * 3 + ["FAIL"] * 4 + ["PASS"]
    assert p[1]["printed"] == "less than 20 percent" and p[1]["parsed"] == "<20" and p[1]["leg"] == "bound"
    assert p[5]["printed"] == "–0.25" and p[5]["port"] == "-0.25"
    assert p[6]["reason"] == "NONRUNNABLE:SOFTWARE-UNAVAILABLE:toolname"
    assert p[13]["printed"] == "0.414\t(a)\n\"b\" \\c" and p[13]["port"] == "0.4137"
    assert V.parse_verify_line("RUN something") is None
    assert V.parse_verify_line("VERIFY-CELL x1 MAYBE status=REPRODUCED leg=-") is None
    assert V.parse_verify_line("VERIFY-CELL x1 PASS leg=- port=1 printed=- parsed=- decimals=- detail=") is None
    assert V.parse_verify_line("VERIFY-CELL x1 REPRODUCED status=REPRODUCED leg=- port=1 printed=- parsed=- decimals=- detail=") is None
    # a scaffold's pin line carries the same fields with its own marks, CONFIRMED | CONTRADICTED, and status=pin;
    # a mark of one kind beside the status of the other is no line of either
    q = V.parse_verify_line("VERIFY-CELL t1 CONFIRMED status=pin leg=pin:differs port=0.36 printed=0.414 parsed=0.36 decimals=3 detail=tol=0.0005 pin=1")
    assert (q["kind"], q["mark"], q["status"], q["leg"], q["detail"]) == ("PIN", "CONFIRMED", "pin", "pin:differs", "tol=0.0005 pin=1")
    assert V.parse_verify_line("VERIFY-CELL t1 CONTRADICTED status=pin leg=pin:differs port=0.5 printed=0.414 parsed=0.36 decimals=3 detail=pin=0")["mark"] == "CONTRADICTED"
    assert V.parse_verify_line("VERIFY-CELL t1 PASS status=pin leg=pin:differs port=0.36 printed=0.414 parsed=0.36 decimals=3 detail=pin=1") is None
    assert V.parse_verify_line("VERIFY-CELL t1 CONFIRMED status=REPRODUCED leg=half-unit port=0.4137 printed=0.414 parsed=0.414 decimals=3 detail=x") is None
    assert V.parse_verify_line("VERIFY-CELL t1 PASS status=DIFFERS leg=- port=0.5 printed=0.414 parsed=0.414 decimals=3 detail=x") is None


def test_token_rule_and_one_line():
    """The one rule of every language's serialiser: a token is bare only when every character is printable ASCII
    other than `"` and `\\` (so no space, no control character, no DEL) or a non-ASCII character that is neither a
    Unicode whitespace nor a format character (TOKEN_ESCAPED); otherwise JSON string form, with \\uXXXX for every
    such character and for DEL, the other characters as they are. A run of whitespace -- ASCII or TOKEN_WHITESPACE
    -- is one space in a detail."""
    assert V._tok("0.414") == "0.414" and V._tok("") == "-" and V._tok(None) == "-" and V._tok("less than 20") == '"less than 20"'
    assert V._tok("\u20130.25") == "\u20130.25" and V._tok("0.414\u00b7") == "0.414\u00b7" and V._tok("\u22120.189") == "\u22120.189"
    for cp in (0x85, 0xA0, 0x2002, 0x2009, 0x2028, 0x2029, 0x202F, 0x200B, 0xFEFF, 0x3000, 0xAD):
        assert V._tok("a%sb" % chr(cp)) == '"a\\u%04xb"' % cp, hex(cp)
    assert V._tok("a\x7fb") == '"a\\u007fb"' and V._tok("a\\b") == '"a\\\\b"' and V._tok('a"b') == '"a\\"b"'
    assert V._tok("a\tb\n\r\b\f") == '"a\\tb\\n\\r\\b\\f"' and V._tok("a\x01b") == '"a\\u0001b"' and V._tok("a b") == '"a b"'
    for cp in (0x85, 0xA0, 0x2002, 0x2009, 0x2028, 0x2029, 0x202F, 0x3000):
        assert V.parse_verify_line(V.cell_line("x", "DIFFERS", "-", 1.0, "a%sb" % chr(cp), "-", None, "d"))["printed"] == "a%sb" % chr(cp)
    assert V._one_line("  a\u00a0\u2028b \t c  ") == "a b c" and V._one_line("a\u200bb") == "a\u200bb" and V._one_line("   ") == ""
    assert sorted(V.TOKEN_WHITESPACE, key=lambda r: r if isinstance(r, int) else r[0]) == list(V.TOKEN_WHITESPACE)
    assert all(V._in_table(cp, V.TOKEN_WHITESPACE) == chr(cp).isspace() for cp in range(0x80, 0x10000)
               if cp not in (0x1C, 0x1D, 0x1E, 0x1F))      # the table is str.split's whitespace outside ASCII


def _pyrepr_expect_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("pyrepr_expect", os.path.join(HERE, "pyrepr_expect.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_pyrepr_expect_is_what_the_running_python_prints(tmp_path):
    """The line of `python3 -m tools.verify escaped` carries the ranges of the code points whose str.isprintable()
    is false in the running Python (what its repr of a str escapes: the ranges the R, MATLAB/Octave and Stata
    modules read), and tests/pyrepr_expect.tsv (a token set with repr of each) is what tests/pyrepr_expect.py
    prints from the Python in use, byte for byte, where that Python's version line equals the file's version line
    (the first line opening `# tokens`, after the legal header); under another Unicode database or Python the
    file is read and its rows checked against the running repr, and the byte comparison is skipped by name."""
    T = _pyrepr_expect_module()
    rc, out = _cli("escaped")
    assert rc == 0 and out.startswith("ESCAPED unicodedata=%s n=" % T.unicodedata.unidata_version)
    ranges = [tuple(int(h, 16) for h in r.split("-")) for r in out.split(" ranges=", 1)[1].split(",")]
    assert " n=%d ranges=" % len(ranges) in out
    assert ranges and all(a <= b for a, b in ranges) and all(ranges[i][1] < ranges[i + 1][0] for i in range(len(ranges) - 1))
    assert ranges[0] == (0, 0x1F) and ranges[-1][1] == 0x10FFFF
    escaped = set()
    for a, b in ranges:
        escaped.update(range(a, b + 1))
    assert all((cp in escaped) == (not chr(cp).isprintable()) for cp in range(0x110000))
    efirst, rows = T.read_expect(T.EXPECT_PATH)
    assert efirst.startswith("# tokens and Python's repr of each; unicodedata ")
    # the quoting rule and the escape forms on the token set, against the running repr
    for tok, r, note in rows:
        assert repr(tok) == r, note
    assert any(tok == "a\u0600b" for tok, r, note in rows) and any(tok == "a\ue000b" for tok, r, note in rows)
    assert any("\\U000e0001" in r for tok, r, note in rows) and any(tok == "a\U0001f600b" and r == "'a\U0001f600b'" for tok, r, note in rows)
    if not efirst.endswith(T.versions()):
        pytest.skip("the expect file was printed from another Python (%s): the byte comparison is not run here" % efirst)
    expect = tmp_path / "pyrepr_expect.tsv"
    assert T.main(["--expect", str(expect)]) == 0
    assert expect.read_bytes() == open(T.EXPECT_PATH, "rb").read()
    # the fixture rows that quote a refused method token carry the running repr of the token
    for row in _rows():
        if "reproduced_se_method " in row["detail"]:
            assert "reproduced_se_method %s is not" % repr(row["se_method"]) in row["detail"], row["note"]


def test_detail_is_one_line():
    """The detail every leg function returns is on one line, as it stands on the VERIFY-CELL line: a run of
    whitespace in it, ASCII or TOKEN_WHITESPACE, is one space (the four readers do one thing in the detail). A
    token with a thin space U+2009 before its percent sign is read by the plain reader and named in the detail
    with one ASCII space in its place."""
    status, leg, parsed, detail = V.verify_compare(1000.2, "45\u2009%")
    assert (status, leg, parsed) == ("DIFFERS", "-", "45")
    assert detail == ("half-unit at 0 decimal(s) against 45 %; relative-0.1pct: |1000.2 - 45 %| / |45 %|; "
                      "printed-truncation at 0 decimal(s) against 45 %")
    assert V.verify_compare(45.2, "45\u00a0%")[3] == "half-unit at 0 decimal(s) against 45 %"
    assert V.verify_printed(45.2, "45\u2009%")[2] == "half-unit at 0 decimal(s) against 45 %"
    assert "\u2009" not in V.verify_mc(45.2, "45\u2009%", 0.1, "mc-se")[2]
    assert V.verify_bound(19, "less\u2009than\u00a020")[2] == "bound: the reader reads no bound in 'less\\u2009than\\xa020'"
    for fn in (V.verify_compare, V.verify_printed, lambda x, t: V.verify_mc(x, t, 0.1, "mc-se")):
        for d in (fn(1.0, "1\u2009000")[-1], fn(1.0, "1 \t 000")[-1], fn(45.2, "45\u2009%")[-1]):
            assert all(not ch.isspace() or ch == " " for ch in d) and "  " not in d, d


def test_numpy_scalar_port_values(capsys):
    """A port value, an error or a count a verify script hands as a numpy scalar (np.float64, np.float32, np.int64)
    is a number: read at the entry as the int or float it holds, so the oracle's is_num admits it and the line
    writes its digits (`port=0.4137`, never `np.float64(0.4137)`); a numpy bool, like a Python bool, is not a
    number. The validator's is_num admits a Python int or float alone: the read happens here, where the value
    enters, and the validator reads ledgers (JSON) in which no numpy scalar can occur."""
    np = pytest.importorskip("numpy")
    assert V._entry_num(np.float64(0.4137)) == 0.4137 and type(V._entry_num(np.float64(0.4137))) is float
    assert V._entry_num(np.int64(45)) == 45 and type(V._entry_num(np.int64(45))) is int
    assert type(V._entry_num(np.float32(0.5))) is float and V._entry_num(np.float32(0.5)) == 0.5
    assert V._entry_num(True) is True and V._entry_num("0.41") == "0.41" and V._entry_num(None) is None
    assert V.verify_compare(np.float64(0.4137), "0.414") == ("REPRODUCED", "half-unit", "0.414", "half-unit at 3 decimal(s) against 0.414")
    assert V.verify_compare(np.int64(45), "45")[:2] == ("REPRODUCED", "half-unit")
    assert V.verify_compare(np.float32(0.5), "0.50")[:2] == ("REPRODUCED", "half-unit")
    assert V.verify_compare(np.int64(2) ** 60, "1.152921504606847e18")[:2] == ("REPRODUCED", "half-unit")
    # the refusal names the value by its repr, which numpy 2 writes `np.True_` and numpy 1 `True`: pinned on the
    # repr the installed numpy gives, not on either string
    assert V.verify_compare(np.bool_(True), "1") == ("DIFFERS", "-", "-", "the port value %s is not a number" % (repr(np.bool_(True)),))
    assert V.verify_compare(np.bool_(True), "1")[3].endswith(" is not a number")
    assert V.verify_printed(np.float64(0.4137), "0.414")[:2] == (True, "half-unit")
    assert V.verify_bound(np.int64(19), "<20") == (True, "<20", "bound: 19 <20")
    ok, leg, detail = V.verify_mc(np.float64(0.41), "0.414", np.float64(0.002), "mc-se", np.int64(400))
    assert (ok, leg, detail) == (True, "port-mc-3se", "port-mc-3se: |0.41 - 0.414| <= 3 x 0.002 (reproduced_se_n 400)")
    assert V.verify_compare({"min": np.float64(0.41), "max": np.float32(0.5)}, "0.414")[:2] == ("REPRODUCED", "half-unit")
    assert V._se_n_as_read(np.int64(400)) == 400 and V._se_n_as_read(np.float64(400.0)) == 400 and V._se_n_as_read(np.int64(0)) is None
    assert V.verify_cell("t1", np.float64(0.4137), "0.414") == "REPRODUCED"
    assert V.verify_cell("t2", np.int64(45), "45") == "REPRODUCED"
    assert V.verify_cell("t3", np.float32(0.4137), "0.414") == "REPRODUCED"
    text = capsys.readouterr().out
    lines = text.splitlines()
    assert lines[0] == "VERIFY-CELL t1 PASS status=REPRODUCED leg=half-unit port=0.4137 printed=0.414 parsed=0.414 decimals=3 detail=half-unit at 3 decimal(s) against 0.414"
    assert lines[1].startswith("VERIFY-CELL t2 PASS status=REPRODUCED leg=half-unit port=45 printed=45 ")
    assert lines[2].startswith("VERIFY-CELL t3 PASS status=REPRODUCED leg=half-unit port=0.41370001435279846 ") and "np." not in text
    assert V.lv.is_num(np.int64(1)) is False and V.lv.is_num(np.float32(1)) is False      # the validator's own rule: int and float alone


def test_a_0d_array_and_a_decimal_port_value(capsys):
    """A 0-d numpy array (shape ()) is read at the entry as its one element, an int or a float as a numpy scalar
    is; a 0-d bool array, a 1-element 1-d array and a decimal.Decimal are not numbers and are refused as they are
    (DIFFERS, named by their repr), never a stop."""
    import decimal
    np = pytest.importorskip("numpy")
    assert V._entry_num(np.array(0.4137)) == 0.4137 and type(V._entry_num(np.array(0.4137))) is float
    assert V._entry_num(np.array(45)) == 45 and type(V._entry_num(np.array(45))) is int
    assert type(V._entry_num(np.array(0.5, dtype=np.float32))) is float
    assert V.verify_compare(np.array(0.4137), "0.414") == ("REPRODUCED", "half-unit", "0.414", "half-unit at 3 decimal(s) against 0.414")
    assert V.verify_compare(np.array(45), "45")[:2] == ("REPRODUCED", "half-unit")
    assert V.verify_compare({"min": np.array(0.41), "max": np.array(0.42)}, "0.414")[:2] == ("REPRODUCED", "half-unit")
    ok, leg, detail = V.verify_mc(np.array(0.41), "0.414", np.array(0.002), "mc-se", np.array(400))
    assert ok and leg == "port-mc-3se" and detail.endswith("(reproduced_se_n 400)")
    assert V.verify_cell("z0", np.array(0.4137), "0.414") == "REPRODUCED"
    assert capsys.readouterr().out.startswith("VERIFY-CELL z0 PASS status=REPRODUCED leg=half-unit port=0.4137 printed=0.414 ")
    for bad in (np.array(True), np.array([0.4137]), decimal.Decimal("0.4137")):
        assert V._entry_num(bad) is bad
        assert V.verify_compare(bad, "0.414") == ("DIFFERS", "-", "-", "the port value %s is not a number" % (repr(bad),))
        assert V.verify_cell("zb", bad, "0.414") == "DIFFERS"
    assert V.verify_compare(float(decimal.Decimal("0.4137")), "0.414")[:2] == ("REPRODUCED", "half-unit")


def test_a_masked_0d_array_port_value(capsys):
    """A 0-d masked array (numpy.ma) whose one element is masked holds no value: it is refused as it is, named by
    its repr, never read through the mask to the data under it (so a masked 0.414 against the print 0.414 is
    DIFFERS, not REPRODUCED); the constant np.ma.masked the same; a masked array whose element is not masked
    reads as that element; a masked `se` leaves the port-mc-3se leg refused as not a number."""
    np = pytest.importorskip("numpy")
    hidden = np.ma.masked_array(0.414, mask=True)
    assert V._entry_num(hidden) is hidden
    assert V.verify_compare(hidden, "0.414") == ("DIFFERS", "-", "-", V._one_line("the port value %s is not a number" % (repr(hidden),)))
    assert "data=--" in repr(hidden)                       # the repr names the element masked; the detail is one line
    assert V.verify_compare(np.ma.masked, "0.414") == ("DIFFERS", "-", "-", "the port value masked is not a number")
    assert V.verify_compare(np.ma.masked_array(45, mask=True), "45")[0] == "DIFFERS"
    assert V.verify_compare(np.ma.masked_array(0.414, mask=False), "0.414") == ("REPRODUCED", "half-unit", "0.414", "half-unit at 3 decimal(s) against 0.414")
    assert V.verify_cell("zm", hidden, "0.414") == "DIFFERS"
    out = capsys.readouterr().out
    assert out.startswith("VERIFY-CELL zm FAIL status=DIFFERS leg=- port=- printed=0.414 parsed=- ") and out.count("\n") == 1
    ok, leg, detail = V.verify_mc(0.41, "0.414", hidden, "mc-se", 400)
    assert ok is False and "reproduced_se is not a number" in detail


def test_fixed_at_a_negative_decimal():
    """The validator's fixed() at the place of the last digit of an exponent print (8e15 at -15): Python's round(x, -k)
    rounds the double's exact decimal value half to even and "%.0f" prints the nearest double's digits; the printed-
    truncation leg holds for 8500000100000000 against 8e15 and the exact tie 8.5e15 meets the half-unit leg."""
    assert V.lv.fixed(-15, 8e15) == "8000000000000000" and V.lv.fixed(-15, 8500000100000000) == "9000000000000000"
    assert V.lv.fixed(-15, 8.5e15) == "8000000000000000" and V.lv.fixed(-15, 9.5e15) == "10000000000000000"
    assert V.lv.fixed(-21, 5.25e22) == "52999999999999997902848" and V.lv.fixed(-15, -4e14) == "0"
    assert V.verify_compare(8500000100000000, "8e15") == ("REPRODUCED", "printed-truncation", "8000000000000000",
                                                           "printed-truncation at -15 decimal(s) against 8e15")
    assert V.verify_compare(8.5e15, "8e15")[:2] == ("REPRODUCED", "half-unit") and V.verify_compare(8.5e15, "9e15")[:2] == ("REPRODUCED", "half-unit")
    assert V.verify_compare(9600000000000000, "8e15")[:2] == ("DIFFERS", "-") and V.verify_compare(1.2300001e20, "1.23e20")[:2] == ("REPRODUCED", "half-unit")


def test_the_mark_is_the_status(tmp_path):
    """One meaning per mark: PASS where the port's value meets the print (status REPRODUCED), FAIL where it
    does not (DIFFERS), with or without a Cell; a Cell's recorded status is not compared."""
    rep = V.Cell(value_id="c1", printed="0.414", printed_parsed="0.414", printed_decimals=3, comparison_class="plain",
                 reproduced=0.4137, reproduced_se=None, reproduced_se_method="", se_n=None, status="REPRODUCED",
                 exhibit="Table 1", location="article:body:p4", appearance_index=1)
    dif = V.Cell(**dict(rep.as_dict(), value_id="c2", status="DIFFERS"))
    out = str(tmp_path / "marks.log")
    assert V.verify_cell(rep, 0.4137, out=out) == "REPRODUCED"
    assert V.verify_cell(rep, 0.5, out=out) == "DIFFERS"
    assert V.verify_cell(dif, 0.5, out=out) == "DIFFERS"
    assert V.verify_cell(dif, 0.4137, out=out) == "REPRODUCED"
    assert V.verify_cell("c4", 0.5, "0.414", out=out) == "DIFFERS"
    lines = open(out, encoding="utf-8").read().splitlines()
    got = [(x["value_id"], x["mark"], x["status"], x["kind"]) for x in map(V.parse_verify_line, lines)]
    assert got == [("c1", "PASS", "REPRODUCED", "CELL"), ("c1", "FAIL", "DIFFERS", "CELL"), ("c2", "FAIL", "DIFFERS", "CELL"),
                   ("c2", "PASS", "REPRODUCED", "CELL"), ("c4", "FAIL", "DIFFERS", "CELL")]
    assert V.verify_verdict(lines) == (2, 3, 0)
    assert V.LINE_MARKS == {"REPRODUCED": "PASS", "DIFFERS": "FAIL"} and V.PIN_MARKS == ("CONFIRMED", "CONTRADICTED")


def test_na_reasons():
    assert V.NA_REASONS == tuple(V.lv.VOCABULARY["status_reason"]) + ("NONRUNNABLE:<label>",)
    import tools.verify as pkg
    assert pkg.NA_REASONS == V.NA_REASONS
    for r in ("NOT-A-CALCULATION", "NO-PRODUCING-CODE", "OUT-OF-SCOPE", "NEEDS-ORIGINAL-SOFTWARE",
              "NONRUNNABLE:PACKAGE-DATA-ABSENT", "NONRUNNABLE:COMPUTE-TOO-HIGH"):
        assert V.verify_na("x", r) == "NA"
    for r in ("NONRUNNABLE", "NONRUNNABLE:Other", "DIFFERS", "", None, "NONRUNNABLE:SOFTWARE-UNAVAILABLE:Upper", "UNLISTED-REASON"):
        with pytest.raises(ValueError, match="not a token of the Database README"):
            V.verify_na("x", r)


def test_verdict_counts(tmp_path, capsys):
    out = str(tmp_path / "v.log")
    statuses = [V.verify_cell("a", 0.4137, "0.414", out=out), V.verify_cell("b", 0.1194, "0.118", out=out),
                V.verify_na("c", "OUT-OF-SCOPE", out=out), V.verify_cell("d", 12.5, "less than 20 percent", out=out)]
    assert V.verify_verdict(statuses) == (2, 1, 1)
    assert V.verify_verdict(out, out=out) == (2, 1, 1)
    assert V.verify_verdict(open(out, encoding="utf-8").read().splitlines()) == (2, 1, 1)
    lines = open(out, encoding="utf-8").read().splitlines()
    last = lines[-1]
    assert last.startswith("VERIFY-VERDICT reproduced=2 differs=1 na=1 total=4 lib=") and last.endswith("Z")
    assert re.fullmatch(r"VERIFY-VERDICT reproduced=2 differs=1 na=1 total=4 lib=([0-9a-f]{40}|unpinned) "
                        r"at=\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", last)
    assert last.split("lib=")[1].split(" ")[0] == V.verify_pin()
    # a scaffold's pin lines (CONFIRMED | CONTRADICTED, status=pin) count in none of the three and are counted
    # under pin=, written only when such lines are present
    capsys.readouterr()
    pins = ["VERIFY-CELL t1 CONFIRMED status=pin leg=pin:differs port=0.36 printed=0.414 parsed=0.36 decimals=3 detail=pin=1",
            "VERIFY-CELL t2 CONTRADICTED status=pin leg=pin:reproduced port=0.5 printed=0.414 parsed=0.414 decimals=3 detail=pin=0"]
    assert V.verify_verdict(lines[:4] + pins) == (2, 1, 1)
    assert "reproduced=2 differs=1 na=1 total=4 pin=2 lib=" in capsys.readouterr().out.splitlines()[-1]


def test_pin(tmp_path, monkeypatch):
    sha = V.verify_pin(ROOT)
    git = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True)
    if git.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", git.stdout.strip()):
        assert sha == git.stdout.strip()
    else:
        assert sha == "unpinned" or os.path.isfile(os.path.join(ROOT, ".PIN"))
    plain = tmp_path / "lib"
    plain.mkdir()
    assert V.verify_pin(str(plain)) == "unpinned"
    full = "0123456789abcdef0123456789abcdef01234567"
    (plain / ".PIN").write_text(full + "\nsecond line\n", encoding="utf-8")
    assert V.verify_pin(str(plain)) == full
    monkeypatch.setenv("VERIFY_LIB", str(plain))
    assert V.verify_pin() == full
    assert V.verify_verdict([]) == (0, 0, 0)
    (plain / ".PIN").write_text("unpinned\n", encoding="utf-8")
    assert V.verify_pin() == "unpinned"
    (plain / ".PIN").write_text("", encoding="utf-8")
    assert V.verify_pin() == "unpinned"
    # the one rule of the four readers: ASCII spaces, tabs and carriage returns are stripped at both ends of the first
    # line and nothing else; an empty line after that reads as unpinned
    assert V.PIN_STRIP == b" \t\r"
    for raw, want in ((b" " + full.encode() + b" \t\n", full), (full.encode() + b"\r\n", full), (full.encode(), full),
                      (b"\t\t\n", "unpinned"), (b"\r\n", "unpinned"), (b" \t \r\n", "unpinned"),
                      (b" unpinned\n", "unpinned"), (b"unpinned \t\r\n", "unpinned")):
        (plain / ".PIN").write_bytes(raw)
        assert V.verify_pin() == want, raw
    # a .PIN that is neither the full 40-hex commit nor the word unpinned is refused by name: a short form, upper
    # case, a version tag, and a line opening with a character outside the stripped set -- a form feed, a vertical
    # tab, U+00A0, U+3000, a NUL, a byte order mark
    for bad in ("abc", "v1.2.3", full[:12], full.upper(), full + "0", "\f" + full, "\x0b" + full, "\u00a0" + full,
                "\u3000" + full, "\ufeff" + full, "\x00" + full, "\u00a0unpinned", "\funpinned", "\f", "\x0b",
                "\u00a0", "\u3000", "\x00", "\ufeff"):
        (plain / ".PIN").write_text(bad + "\n", encoding="utf-8")
        with pytest.raises(V.PinInvalid, match="^VERIFY-PIN-INVALID "):
            V.verify_pin()
        with pytest.raises(V.PinInvalid):
            V.verify_verdict([])
    monkeypatch.delenv("VERIFY_LIB")
    assert V.verify_pin() == sha


def _require(env, *code):
    """verify_require run in a fresh interpreter under `env` -> (exit code, stdout)."""
    src = "import os, sys; sys.path.insert(0, os.environ['VLIB_PATH']); " + "; ".join(code)
    p = subprocess.run([sys.executable, "-c", src], env=dict(os.environ, **env), capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


def test_verify_require(tmp_path):
    """The gate: VERIFY_LIB names the checkout, the module imported is the one under it, the validator is
    there, the .PIN (if present) is the full commit or unpinned; otherwise the stop is printed by name and
    the process exits 97."""
    imp = "import tools.verify as v; print(v.verify_require())"
    env = {"VLIB_PATH": ROOT}
    assert _require(dict(env, VERIFY_LIB=ROOT), imp) == (0, ROOT)
    rc, out = _require(dict(env, VERIFY_LIB=""), imp)
    assert rc == 97 and out.startswith("VERIFY-LIBRARY-MISSING VERIFY_LIB is not set")
    rc, out = _require(dict(env, VERIFY_LIB=str(tmp_path / "none")), imp)
    assert rc == 97 and out.startswith("VERIFY-LIBRARY-MISSING ") and "not a directory" in out
    rc, out = _require(dict(env, VERIFY_LIB=str(tmp_path)), imp)
    assert rc == 97 and out.startswith("VERIFY-LIBRARY-MISSING ") and "verify_lib.py is not a file" in out
    # an unset variable with no default: the script stops before anything else runs
    p = subprocess.run([sys.executable, "-c", "import os, sys; sys.path.insert(0, %r); import tools.verify as v; "
                        "v.verify_require(); print('reached')" % ROOT],
                       env={k: x for k, x in os.environ.items() if k != "VERIFY_LIB"}, capture_output=True, text=True)
    assert p.returncode == 97 and p.stdout.startswith("VERIFY-LIBRARY-MISSING") and "reached" not in p.stdout
    # exit=False raises SystemExit carrying the name, for a caller that logs before it stops
    with pytest.raises(SystemExit, match="^VERIFY-LIBRARY-MISSING "):
        V.verify_require(str(tmp_path), exit=False)
    assert V.verify_require(ROOT, exit=False) == ROOT
    # a .PIN that is not the full commit stops by name
    lib = tmp_path / "co"
    shutil.copytree(os.path.join(ROOT, "tools", "verify"), str(lib / "tools" / "verify"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    os.makedirs(str(lib / "tools" / "ledger"))
    shutil.copyfile(os.path.join(ROOT, "tools", "ledger", "ledger_validate.py"), str(lib / "tools" / "ledger" / "ledger_validate.py"))
    env2 = {"VLIB_PATH": str(lib), "VERIFY_LIB": str(lib)}
    assert _require(env2, imp) == (0, str(lib))
    (lib / ".PIN").write_text("v1.2.3\n", encoding="utf-8")
    rc, out = _require(env2, imp)
    assert rc == 97 and out.startswith("VERIFY-PIN-INVALID ") and "'v1.2.3'" in out
    (lib / ".PIN").write_text("abc\n", encoding="utf-8")
    rc, out = _require(env2, imp)
    assert rc == 97 and out.startswith("VERIFY-PIN-INVALID ")
    (lib / ".PIN").write_text("unpinned\n", encoding="utf-8")
    assert _require(env2, imp) == (0, str(lib))
    (lib / ".PIN").write_bytes(b"\t\t\n")                      # whitespace of the stripped set alone: unpinned
    assert _require(env2, imp) == (0, str(lib))
    (lib / ".PIN").write_bytes(b"\xef\xbb\xbfunpinned\n")       # a byte order mark before the word: refused
    rc, out = _require(env2, imp)
    assert rc == 97 and out.startswith("VERIFY-PIN-INVALID ")
    # the module imported from one checkout while VERIFY_LIB names another is refused: a verify script imports
    # the library from under VERIFY_LIB and nothing else
    rc, out = _require({"VLIB_PATH": ROOT, "VERIFY_LIB": str(lib)}, imp)
    assert rc == 97 and out.startswith("VERIFY-LIBRARY-MISSING the module imported is ")


def test_site_packages_layout(tmp_path):
    """The package installed under the name `verify` beside an interpreter (the layout of `pip install .`:
    tools/verify as site-packages/verify, with its R, MATLAB, ado and tests files): `import verify` and the clock
    work without the validator; a leg call loads the validator from the checkout VERIFY_LIB names and stops by
    name where VERIFY_LIB names none; `python -m verify` is the command line with that program name; and
    verify_require refuses the installed copy by name, since the library runs from the checkout."""
    site = tmp_path / "site"
    shutil.copytree(os.path.join(ROOT, "tools", "verify"), str(site / "verify"), ignore=shutil.ignore_patterns("__pycache__"))
    for sub in ("verify_lib.R", os.path.join("matlab", "verify_lib.m"), os.path.join("ado", "verify_cell.ado"),
                os.path.join("tests", "leg_fixtures.tsv"), os.path.join("tests", "pyrepr_expect.tsv")):
        assert os.path.isfile(str(site / "verify" / sub))
    base = {k: x for k, x in os.environ.items() if k != "VERIFY_LIB"}
    base["PYTHONPATH"] = str(site)

    def run(code, **env):
        p = subprocess.run([sys.executable, "-c", code], env=dict(base, **env), cwd=str(tmp_path),
                           capture_output=True, text=True)
        return p.returncode, p.stdout.strip(), p.stderr.strip()

    rc, out, _ = run("import verify; print(verify.__file__); print(verify.verify_utc())")
    assert rc == 0 and out.splitlines()[0].startswith(str(site / "verify")) and out.splitlines()[1].endswith("Z")
    rc, out, err = run("import verify; verify.verify_compare(0.4137, '0.414')")
    assert rc != 0 and "VERIFY-LIBRARY-MISSING" in err and "ledger_validate.py" in err
    rc, out, _ = run("import verify; print(verify.verify_compare(0.4137, '0.414')[:2])", VERIFY_LIB=ROOT)
    assert (rc, out) == (0, "('REPRODUCED', 'half-unit')")
    rc, out, _ = run("import verify; verify.verify_require()", VERIFY_LIB=ROOT)
    assert rc == 97 and out.startswith("VERIFY-LIBRARY-MISSING the module imported is ") and "installed beside the interpreter" in out
    p = subprocess.run([sys.executable, "-m", "verify", "--help"], env=base, cwd=str(tmp_path), capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.startswith("usage: python3 -m verify ")
    p = subprocess.run([sys.executable, "-m", "verify", "compare", "0.4137", "0.414"], env=dict(base, VERIFY_LIB=ROOT),
                       cwd=str(tmp_path), capture_output=True, text=True)
    assert p.stdout.startswith("COMPARE status=REPRODUCED leg=half-unit parsed=0.414 decimals=3 ")
    p = subprocess.run([sys.executable, "-m", "verify", "utc"], env=base, cwd=str(tmp_path), capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.strip().endswith("Z")
    assert "verify" in open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8").read()
    assert 'verify = ["verify_lib.R", "README.md", "matlab/**", "ado/**", "tests/**"]' in open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8").read()


def test_utc_and_rel():
    s = V.verify_utc()
    assert len(s) == 20 and s[4] == s[7] == "-" and s[10] == "T" and s[13] == s[16] == ":" and s[-1] == "Z"
    assert V.vfy_rel(1.001, 1.0) == pytest.approx(0.001)
    assert V.vfy_rel(2, -4) == 1.5
    assert V.vfy_rel(0, 0) == 0.0
    assert V.vfy_rel(1, 0) > 1e300


def test_read_cells_from_the_validators_fixture():
    cells = V.verify_read_cells(LEDGER_OK)
    assert [c.value_id for c in cells][:2] == ["tab1_exact", "tab1_mc"]
    c = cells[0]
    assert (c.printed, c.printed_parsed, c.printed_decimals, c.comparison_class) == ("0.414", "0.414", 3, "plain")
    assert c.reproduced == 0.4137 and c.status == "REPRODUCED"
    assert (c.exhibit, c.location, c.appearance_index) == ("Table 1", "article:body:p4", 1)
    assert [c.value_id for c in V.verify_read_cells(LEDGER_OK, ids=["tab1_mc"])] == ["tab1_mc"]
    assert V.verify_read_cells(LEDGER_OK, exhibit="Table 1") and not V.verify_read_cells(LEDGER_OK, exhibit="Table 9")
    assert V.verify_read_cells(LEDGER_OK, section="body") and not V.verify_read_cells(LEDGER_OK, section="appendix")
    assert V.verify_cell(cells[0], 0.4137) == "REPRODUCED"
    assert V.verify_cell(cells[1], 0.4137) == "REPRODUCED"      # the cell's own mc error serves port-mc-3se
    assert cells[0].se_n is None and cells[1].se_n == 400
    assert V.verify_cell(cells[1], 0.4137, se_n=3) == "REPRODUCED"
    assert V.verify_compare(0.41, "0.414", None, "plain", cells[1].reproduced_se, cells[1].reproduced_se_method,
                            cells[1].se_n)[3].endswith("(reproduced_se_n 400)")
    assert cells[1].reproduced_se == 0.004
    assert V.verify_compare(0.41, "0.414", None, "plain", cells[1].reproduced_se, cells[1].reproduced_se_method,
                            cells[1].se_n)[:2] == ("REPRODUCED", "port-mc-3se")


CASE_OK_IDS = ["t1_c1", "t1_c2", "txt_share", "t2_c1", "fig_a", "t3_c1", "t3_c2", "t3_c3", "t3_txt", "t3_c4",
               "t4_c1", "t4_c2"]
# the statuses of the shipped case fixture's rows under the smoke's stand-in port value 1: the bound `<20.0` holds,
# every other row differs (the empty print and the prose print yield no reading; the two U+2212 prints read as their
# negative numbers; `1,013` reads as 1013 under the flag class; the print `"0.25"` with its quotes yields no
# reading)
CASE_OK_SMOKE = [("t1_c1", "DIFFERS", "0.414"), ("t1_c2", "DIFFERS", "0.414"), ("txt_share", "REPRODUCED", "<20"),
                 ("t2_c1", "DIFFERS", "1.23"), ("fig_a", "DIFFERS", "0.5"), ("t3_c1", "DIFFERS", "1013"),
                 ("t3_c2", "DIFFERS", "-0.189"), ("t3_c3", "DIFFERS", "-"), ("t3_txt", "DIFFERS", "-"),
                 ("t3_c4", "DIFFERS", "-0.25"), ("t4_c1", "DIFFERS", "0.52"), ("t4_c2", "DIFFERS", "-")]
FIXTURE_LEDGERS = sorted(os.path.join(ROOT, "tools", "ledger", "summary_fixtures", d, "ledger", "ledger.json")
                         for d in os.listdir(os.path.join(ROOT, "tools", "ledger", "summary_fixtures"))
                         if os.path.isfile(os.path.join(ROOT, "tools", "ledger", "summary_fixtures", d, "ledger", "ledger.json")))


def test_read_cells_from_the_shipped_case_fixture():
    cells = V.verify_read_cells(CASE_OK)
    assert [c.value_id for c in cells] == CASE_OK_IDS
    assert [c.exhibit for c in cells] == ["Table 1", "Table 1", "text", "Table 2", "Figure 1", "Table 3", "Table 3",
                                          "Table 3", "text", "Table 3", "Table 4", "Table 4"]
    assert [c.appearance_index for c in cells] == [1, 2, 3, 4, 12, 5, 6, 7, 8, 9, 10, 11]   # the appendix page reads last
    assert cells[2].location == "article:body:p5" and cells[4].location == "article:appendix:p12"
    assert cells[1].reproduced == {"min": 0.41, "max": 0.42}
    assert cells[3].printed_decimals == 2 and cells[3].reproduced == 1.23     # numeric strings read as numbers
    assert V.verify_cell(cells[0], 0.4137) == "REPRODUCED"
    assert V.verify_cell(cells[1], {"min": 0.41, "max": 0.42}) == "REPRODUCED"
    assert V.verify_cell(cells[2], 12.5) == "REPRODUCED"
    assert V.verify_cell(cells[3], 1.2349) == "REPRODUCED"
    assert V.verify_cell(cells[4], 0.42) == "REPRODUCED"
    assert V.verify_cell(cells[0], 0.5) == "DIFFERS"
    # the rows with an empty printed_parsed read their print: `1,013` as 1013 (the flag class), the U+2212
    # print as its negative number; the empty print and the prose print yield no reading (DIFFERS, never a stop);
    # the NOT-REPRODUCIBLE row and the DIFFERS rows carry a null or a number in `reproduced` and compare all the same
    assert (cells[5].printed, cells[5].printed_parsed, cells[5].comparison_class) == ("1,013", "", "flag:convention-reading")
    assert V.verify_cell(cells[5], 1013) == "REPRODUCED" and V.verify_cell(cells[5], 1.0) == "DIFFERS"
    assert (cells[6].printed, cells[6].printed_parsed) == ("\u22120.189", "-0.189")
    assert V.verify_cell(cells[6], -0.189) == "REPRODUCED" and V.verify_cell(cells[6], 0.189) == "DIFFERS"
    assert (cells[7].printed, cells[7].printed_parsed, cells[7].status) == ("", "", "DIFFERS")
    assert V.verify_cell(cells[7], 0.3) == "DIFFERS"
    assert (cells[8].printed_parsed, cells[8].status, cells[8].reproduced) == ("", "NOT-REPRODUCIBLE", None)
    assert V.verify_cell(cells[8], 0.33) == "DIFFERS"
    assert (cells[9].printed, cells[9].printed_parsed) == ("\u22120.25", "")
    assert V.verify_cell(cells[9], -0.25) == "REPRODUCED" and V.verify_cell(cells[9], 0.31) == "DIFFERS"
    # the two rows whose texts carry double quotes are read as written (the Python reader loads the ledger itself;
    # the tab-separated file the other readers take carries every text raw and unquoted): the count `"3" seeds` names no count where `3 seeds` would name 3; the print `"0.25"` with
    # its quotes yields no reading where `0.25` would read; the count `a "x"' b` (an odd quote, the pair "') is
    # carried as written
    assert [c.se_n for c in cells[:10]] == [None] * 10
    assert (cells[10].printed, cells[10].printed_parsed, cells[10].reproduced_se, cells[10].reproduced_se_method,
            cells[10].se_n) == ("0.520", "0.520", 0.002, "mc-se", '"3" seeds')
    assert V.verify_cell(cells[10], 0.5213) == "REPRODUCED" and V.verify_cell(cells[10], 1.0) == "DIFFERS"
    assert V.verify_compare(0.5213, cells[10].printed_parsed, 3, "plain", 0.002, "mc-se", cells[10].se_n)[3].endswith("(reproduced_se_n count not stated)")
    assert V.verify_compare(0.5213, cells[10].printed_parsed, 3, "plain", 0.002, "mc-se", "3 seeds")[3].endswith("(reproduced_se_n 3)")
    assert (cells[11].printed, cells[11].printed_parsed, cells[11].status, cells[11].se_n) == ('"0.25"', "", "DIFFERS", 'a "x"\' b')
    assert V.verify_cell(cells[11], 0.25) == "DIFFERS" and V.verify_cell(cells[11], 0.31) == "DIFFERS"
    assert V.verify_compare(0.25, cells[11].printed)[0] == "DIFFERS" and V.verify_compare(0.25, "0.25")[0] == "REPRODUCED"


def _smoke_rows(text):
    """(value_id, status, parsed) of every VERIFY-CELL line of a smoke's output."""
    rows = []
    for ln in text.splitlines():
        p = V.parse_verify_line(ln)
        if p is not None and p["kind"] == "CELL":
            rows.append((p["value_id"], p["status"], p["parsed"]))
    return rows


def test_smoke_over_the_shipped_case_fixture(tmp_path, capsys):
    """Every row of case_ok through verify_cell with the stand-in value: no stop, the statuses and parsed forms
    as pinned, the lines in the log as on stdout, the SMOKE line last."""
    log = str(tmp_path / "smoke.log")
    n = V.verify_smoke(CASE_OK, 1.0, out=log, label="case_ok")
    assert n == {"refused": False, "cells": 12, "reproduced": 1, "differs": 11, "na": 0, "stops": 0}
    out = capsys.readouterr().out
    assert _smoke_rows(out) == CASE_OK_SMOKE
    assert out.splitlines()[-1] == "SMOKE case_ok cells=12 reproduced=1 differs=11 na=0 stops=0"
    assert V.smoke_line(n) == "SMOKE cells=12 reproduced=1 differs=11 na=0 stops=0"
    logged = open(log, encoding="utf-8").read()
    assert logged == out
    assert "printed=\u22120.25 parsed=-0.25" in out and "printed=1,013 parsed=1013 decimals=0" in out
    # the quoted texts on the lines: the print with its quotes (written in quotes with the escape, the token rule),
    # the count text named as not stated
    assert 'printed="\\"0.25\\"" parsed=- decimals=- detail=the print \'"0.25"\' yields no numeric reading' in out
    assert "<= 3 x 0.002 (reproduced_se_n count not stated)" in out
    # a refused ledger: the REFUSED line, no SMOKE line, refused in the counts
    n = V.verify_smoke(os.path.join(HERE, "fixtures", "case_no_notice", "ledger", "ledger.json"), 1.0, label="nn")
    out = capsys.readouterr().out
    assert n["refused"] and n["cells"] == 0 and out.startswith("REFUSED nn the ledger validator refuses ") and "SMOKE " not in out


@pytest.mark.parametrize("ledger", FIXTURE_LEDGERS, ids=[os.path.basename(os.path.dirname(os.path.dirname(f))) for f in FIXTURE_LEDGERS])
def test_smoke_over_every_fixture_ledger_of_the_validator(ledger, capsys):
    """verify_cell raises on no row of a ledger the validator accepts: every fixture ledger, stops=0 and one
    VERIFY-CELL line per cell."""
    n = V.verify_smoke(ledger, 1.0)
    out = capsys.readouterr().out
    assert n["stops"] == 0 and not n["refused"]
    assert n["cells"] == len(V.verify_read_cells(ledger)) == len(_smoke_rows(out)) == n["reproduced"] + n["differs"] + n["na"]
    assert out.splitlines()[-1] == V.smoke_line(n)


def test_smoke_counts_and_names_a_stop(monkeypatch, capsys):
    """A stop in verify_cell is caught, named on a SMOKE-STOP line and counted; the loop goes on."""
    real = V.verify_cell

    def failing(cell, port_value, *a, **kw):
        if cell.value_id == "t2_c1":
            raise ValueError("a stop\nnamed on one line")
        return real(cell, port_value, *a, **kw)
    monkeypatch.setattr(V, "verify_cell", failing)
    n = V.verify_smoke(CASE_OK, 1.0)
    out = capsys.readouterr().out
    assert n == {"refused": False, "cells": 12, "reproduced": 1, "differs": 10, "na": 0, "stops": 1}
    assert "SMOKE-STOP t2_c1 ValueError: a stop named on one line\n" in out
    assert out.splitlines()[-1] == "SMOKE cells=12 reproduced=1 differs=10 na=0 stops=1"
    assert [r[0] for r in _smoke_rows(out)] == [i for i in CASE_OK_IDS if i != "t2_c1"]


def test_smoke_command_line_and_the_ledger_list_script(tmp_path):
    """`python3 -m tools.verify smoke` (rc 0, 1 on a stop, 2 on a refusal) and tests/smoke_ledgers.py over a list."""
    log = str(tmp_path / "smoke.log")
    rc, out = _cli("smoke", CASE_OK, "--out", log, "--label", "case_ok")
    assert rc == 0 and out.splitlines()[-1] == "SMOKE case_ok cells=12 reproduced=1 differs=11 na=0 stops=0"
    assert _smoke_rows(out) == CASE_OK_SMOKE
    assert open(log, encoding="utf-8").read().splitlines() == out.splitlines()
    rc, out = _cli("smoke", CASE_OK, "--port", "1013")       # the count row meets its print, the bound does not hold
    assert rc == 0 and out.splitlines()[-1] == "SMOKE cells=12 reproduced=1 differs=11 na=0 stops=0"
    assert [r[1] for r in _smoke_rows(out) if r[0] in ("txt_share", "t3_c1")] == ["DIFFERS", "REPRODUCED"]
    rc, out = _cli("smoke", CASE_OK, "--port", "0.41..0.42")
    assert rc == 0 and out.splitlines()[-1].startswith("SMOKE cells=12 ")
    rc, out = _cli("smoke", os.path.join(HERE, "fixtures", "case_no_notice", "ledger", "ledger.json"))
    assert rc == 2 and out.startswith("REFUSED the ledger validator refuses ") and "\n" not in out
    rc, out = _cli("smoke", str(tmp_path / "none.json"))
    assert rc == 2 and out.startswith("REFUSED S0 ")
    rc, out = _cli("smoke", CASE_OK, "--port", "abc")
    assert rc == 2 and out.startswith("REFUSED ")
    # the test set: a list of (case, ledger) lines, a relative path against the list's directory, a comment, a refusal
    lst = tmp_path / "ledgers.tsv"
    lines = ["# case\tledger", "case_ok\t%s" % os.path.relpath(CASE_OK, str(tmp_path)), "",
             "no_notice\t%s" % os.path.join(HERE, "fixtures", "case_no_notice", "ledger", "ledger.json")]
    lines += ["%s\t%s" % (os.path.basename(os.path.dirname(os.path.dirname(f))), f) for f in FIXTURE_LEDGERS]
    lst.write_text("\n".join(lines) + "\n", encoding="utf-8")
    list_log = str(tmp_path / "list.log")
    p = subprocess.run([sys.executable, os.path.join(HERE, "smoke_ledgers.py"), str(lst), "--out", list_log],
                       cwd=str(tmp_path), capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=ROOT))
    out = p.stdout.strip().splitlines()
    assert p.returncode == 0, p.stdout + p.stderr
    heads = [ln for ln in out if ln.startswith(("SMOKE ", "REFUSED ", "SMOKE-ALL "))]
    assert heads[0] == "SMOKE case_ok cells=12 reproduced=1 differs=11 na=0 stops=0"
    assert heads[1].startswith("REFUSED no_notice the ledger validator refuses ")
    assert len(heads) == 2 + len(FIXTURE_LEDGERS) + 1
    assert all(re.match(r"^SMOKE \S+ cells=\d+ reproduced=\d+ differs=\d+ na=\d+ stops=0$", h) for h in heads[2:-1])
    assert heads[-1] == "SMOKE-ALL ledgers=%d stops=0 refused=1" % (2 + len(FIXTURE_LEDGERS))
    assert open(list_log, encoding="utf-8").read().splitlines() == out
    # a port value opening with a dash: `--port -2e-5` and `--port=-2e-5` are one form, in the test set and in the
    # module's `smoke`; the lines carry the value's digits
    one = tmp_path / "one.tsv"
    one.write_text("case_ok\t%s\n" % CASE_OK, encoding="utf-8")
    outs = []
    for port_args in (["--port", "-2e-5"], ["--port=-2e-5"]):
        p = subprocess.run([sys.executable, os.path.join(HERE, "smoke_ledgers.py"), str(one)] + port_args,
                           cwd=str(tmp_path), capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=ROOT))
        assert p.returncode == 0 and p.stdout.strip().splitlines()[-1] == "SMOKE-ALL ledgers=1 stops=0 refused=0", p.stdout + p.stderr
        outs.append(p.stdout)
    assert outs[0] == outs[1] and outs[0].count(" port=-2e-05 ") == 12
    rc, out = _cli("smoke", CASE_OK, "--port", "-2e-5")
    assert rc == 0 and out.splitlines()[-1] == "SMOKE cells=12 reproduced=1 differs=11 na=0 stops=0" and out.count(" port=-2e-05 ") == 12
    assert _cli("compare", "0.41", "0.414", "--se", "0.002", "--se-method", "mc-se", "--se-n", "-1")[1].endswith("(reproduced_se_n count not stated)")
    # every option that takes one value is glued the same: a value opening with a dash after --se-method,
    # --class, --decimals, --label is the value, never an option (exit 0, not argparse's 2)
    from tools.verify.__main__ import glue_values, GLUED
    assert set(("--port", "--se", "--se-n", "--se-method", "--class", "--decimals", "--out", "--label", "--exhibit", "--section", "--tsv")) <= set(GLUED)
    assert glue_values(["compare", "--se-method", "-x", "--class", "-", "--ids", "a", "b"]) == ["compare", "--se-method=-x", "--class=-", "--ids", "a", "b"]
    rc, out = _cli("compare", "0.41", "0.414", "--se", "0.002", "--se-method", "-x")
    assert rc == 0 and "reproduced_se_method '-x' is not the port's own resampling error" in out
    assert _cli("compare", "0.41", "0.414", "--se", "0.002", "--se-method=-x") == (rc, out)
    rc, out = _cli("printed", "0.41", "0.414", "--class", "-x")
    assert rc == 0 and out.startswith("PRINTED ok=false leg=- detail=half-unit at 3 decimal(s) against 0.414")
    rc, out = _cli("compare", "0.41", "0.414", "--decimals", "-1")
    assert rc == 0 and out.startswith("COMPARE status=REPRODUCED leg=half-unit parsed=0.414 decimals=-1 ")
    rc, out = _cli("smoke", CASE_OK, "--label", "-lab")
    assert rc == 0 and out.splitlines()[-1] == "SMOKE -lab cells=12 reproduced=1 differs=11 na=0 stops=0"


def test_an_empty_print_and_a_thousands_comma():
    # an empty print yields no reading and the cell is DIFFERS on the line (the leg goes on); a print with a
    # thousands comma reads
    assert V.verify_cell("x", 1013.0, printed_token="", out=None) == "DIFFERS"
    assert V.verify_compare(1013.0, "")[0] == "DIFFERS"
    assert V.verify_compare(1013.0, "1,013")[:2] == ("REPRODUCED", "half-unit")
    assert V.verify_cell("y", 1013.0, printed_token="1,013", out=None) == "REPRODUCED"


def test_read_cells_refuses_by_name(tmp_path):
    with pytest.raises(V.LedgerRefused, match="S0"):
        V.verify_read_cells(str(tmp_path / "none.json"))
    bad = tmp_path / "bad.json"
    bad.write_text("not json", encoding="utf-8")
    with pytest.raises(V.LedgerRefused, match="S0"):
        V.verify_read_cells(str(bad))
    ledger = json.load(open(CASE_OK, encoding="utf-8"))
    top = dict(ledger)
    top["extra"] = []
    bad.write_text(json.dumps(top), encoding="utf-8")
    with pytest.raises(V.LedgerRefused, match="S1"):
        V.verify_read_cells(str(bad))
    # the shipped no-notice fixture: S2's refusal names `notice` in backquotes (the text every language's reader
    # must carry to its error unexpanded)
    with pytest.raises(V.LedgerRefused, match="S2 top-level `notice` missing"):
        V.verify_read_cells(os.path.join(os.path.dirname(CASE_OK), "..", "..", "case_no_notice", "ledger", "ledger.json"))
    fld = json.loads(json.dumps(ledger))
    fld["values"][0]["engine_run_id"] = "x"
    bad.write_text(json.dumps(fld), encoding="utf-8")
    with pytest.raises(V.LedgerRefused, match="S2 .*engine_run_id"):
        V.verify_read_cells(str(bad))
    enum = json.loads(json.dumps(ledger))
    enum["enumeration"] = [{"location": "p1"}]
    bad.write_text(json.dumps(enum), encoding="utf-8")
    with pytest.raises(V.LedgerRefused, match="S26"):
        V.verify_read_cells(str(bad))


def _cli(*args):
    env = dict(os.environ, PYTHONPATH=ROOT)
    p = subprocess.run([sys.executable, "-m", "tools.verify"] + list(args), cwd=ROOT, env=env,
                       capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


def test_command_line(tmp_path):
    assert _cli("bound", "12.5", "less than 20 percent") == (0, "BOUND ok=true parsed=<20 detail=bound: 12.5 <20")
    assert _cli("bound", "25", "less than 20 percent")[1].startswith("BOUND ok=false parsed=<20")
    assert _cli("printed", "0.05", "5%", "--class", "percent-as-fraction") == (0, "PRINTED ok=true leg=half-unit detail=half-unit at 2 decimal(s) against 5%")
    assert _cli("printed", "1234.9", "1234")[1].startswith("PRINTED ok=true leg=relative-0.1pct ")
    assert _cli("printed", "0.42", "0.5")[1].startswith("PRINTED ok=false leg=- detail=")
    assert _cli("mc", "0.41", "0.414", "--se", "0.002", "--se-method", "mc-se", "--se-n", "3 seeds") == (
        0, "MC ok=true leg=port-mc-3se detail=" + _SWEEP_DETAIL % "3")
    assert _cli("mc", "0.41", "0.414", "--se", "pending", "--se-method", "mc-se")[1].startswith("MC ok=false leg=port-mc-3se detail=port-mc-3se refused: reproduced_se is pending")
    assert _cli("compare", "0.41", "0.414", "--se", "pending", "--se-method", "mc-se")[1].startswith("COMPARE status=DIFFERS leg=- parsed=0.414 decimals=3 detail=half-unit at 3 decimal(s) against 0.414; port-mc-3se refused: reproduced_se is pending; ")
    assert _cli("compare", "0.41", "0.414", "--se", "x", "--se-method", "mc-se") == (2, "REFUSED 'x' is not a number or a range min..max")
    # a range port value, NaN and the infinities, on every subcommand that takes a port value
    assert _cli("compare", "0.41..0.42", "0.414")[1].startswith("COMPARE status=REPRODUCED leg=half-unit parsed=0.414 decimals=3 ")
    assert _cli("printed", "0.41..0.42", "0.414")[1].startswith("PRINTED ok=true leg=half-unit ")
    assert _cli("compare", "0.42..0.41", "0.414") == (2, "REFUSED '0.42..0.41' is not a number or a range min..max")
    assert _cli("compare", "x", "0.414") == (2, "REFUSED 'x' is not a number or a range min..max")
    assert _cli("compare", "Inf", "0.414")[1].startswith("COMPARE status=DIFFERS leg=- parsed=0.414 decimals=3 detail=half-unit at 3 decimal(s) against 0.414; relative-0.1pct: |Inf - 0.414| / |0.414|; ")
    assert _cli("compare", "-Inf", "0.414")[1].startswith("COMPARE status=DIFFERS leg=- parsed=0.414 decimals=3 detail=half-unit: the port value -Inf is of the opposite sign")
    assert _cli("compare", "NaN", "0.414")[1].startswith("COMPARE status=DIFFERS leg=- parsed=0.414 decimals=3 detail=half-unit: the port value NaN is not a number and meets no numeric leg")
    assert _cli("compare", "45", "45%")[1].startswith("COMPARE status=REPRODUCED leg=half-unit parsed=45 decimals=0 ")
    assert _cli("compare", "1000.0", "1,001")[1] == "COMPARE status=REPRODUCED leg=relative-0.1pct parsed=1001 decimals=0 detail=relative-0.1pct: |1000 - 1,001| / |1,001|"
    # the arguments from a file, one per line, no shell quoting: a token with a tab and a quote reads whole
    af = tmp_path / "args.txt"
    af.write_text("compare\n0.4137\n0.414\t\"x\n--class\nplain\n", encoding="utf-8")
    rc, out = _cli("@" + str(af))
    assert (rc, out) == (0, "COMPARE status=DIFFERS leg=- parsed=- decimals=- detail=the print '0.414\\t\"x' yields no numeric reading under class 'plain' and states no bound")
    af.write_text("compare\n0.4137\n0.414\n", encoding="utf-8")
    assert _cli("@" + str(af))[1].startswith("COMPARE status=REPRODUCED leg=half-unit parsed=0.414 decimals=3 ")
    af.write_text("utc\n", encoding="utf-8")
    assert _cli("@" + str(af))[1].endswith("Z")
    af.write_text("mc\n0.41\n0.414\n--se\n0.002\n--se-method\nmc-se\n--se-n\n\u0663 seeds\n", encoding="utf-8")
    assert _cli("@" + str(af)) == (0, "MC ok=true leg=port-mc-3se detail=" + _SWEEP_DETAIL % "count not stated")
    assert _cli("bound", "25", "0.5")[1].startswith("BOUND ok=none parsed=- ")
    rc, out = _cli("compare", "0.41", "0.414", "--se", "0.002", "--se-method", "mc-se")
    assert rc == 0 and out.startswith("COMPARE status=REPRODUCED leg=port-mc-3se parsed=0.414 decimals=3 detail=")
    rc, out = _cli("compare", "0.41", "0.414", "--se", "0.002", "--se-method", "mc-se", "--se-n", "12")
    assert rc == 0 and out.startswith("COMPARE status=REPRODUCED leg=port-mc-3se parsed=0.414 decimals=3 detail=")
    rc, out = _cli("compare", "0.41", "0.414", "--se", "0.002", "--se-method", "mc-se", "--se-n", "3 seeds")
    assert (rc, out) == (0, "COMPARE status=REPRODUCED leg=port-mc-3se parsed=0.414 decimals=3 detail=" + _SWEEP_DETAIL % "3")
    rc, out = _cli("compare", "0.41", "0.414", "--se", "0.002", "--se-method", "mc-se", "--se-n", "the draws")
    assert (rc, out) == (0, "COMPARE status=REPRODUCED leg=port-mc-3se parsed=0.414 decimals=3 detail="
                         + _SWEEP_DETAIL % "count not stated")
    rc, out = _cli("compare", "0.4137", "0.414", "--decimals", "2")
    assert out.startswith("COMPARE status=REPRODUCED leg=half-unit parsed=0.414 decimals=2 ")
    rc, out = _cli("compare", "-0.25", "–0.25", "--class", "sign-glyph")
    assert out.startswith("COMPARE status=REPRODUCED leg=half-unit parsed=-0.25 decimals=2 ")
    rc, out = _cli("compare", "1", "n.s.")
    assert out.startswith("COMPARE status=DIFFERS leg=- parsed=- decimals=- ")
    rc, out = _cli("utc")
    assert rc == 0 and len(out) == 20 and out.endswith("Z")
    tsv = str(tmp_path / "cells.tsv")
    rc, out = _cli("read-cells", CASE_OK, "--tsv", tsv, "--ids", "t1_c1", "txt_share")
    assert (rc, out) == (0, "CELLS n=2 tsv=%s" % tsv)
    lines = open(tsv, encoding="utf-8").read().splitlines()
    assert lines[0] == "\t".join(V.CELL_FIELDS)
    assert lines[1].split("\t")[:6] == ["t1_c1", "0.414", "0.414", "3", "plain", "0.4137"]
    assert lines[2].split("\t")[0] == "txt_share"
    assert lines[1].split("\t")[V.CELL_FIELDS.index("se_n")] == ""
    rc, out = _cli("read-cells", LEDGER_OK, "--tsv", tsv, "--ids", "tab1_mc")
    assert out == "CELLS n=1 tsv=%s" % tsv
    row = dict(zip(V.CELL_FIELDS, open(tsv, encoding="utf-8").read().splitlines()[1].split("\t")))
    assert (row["se_n"], row["reproduced_se_method"]) == ("400", "mc-se")
    rc, out = _cli("read-cells", CASE_OK, "--tsv", tsv, "--exhibit", "Table 2")
    assert out == "CELLS n=1 tsv=%s" % tsv
    rc, out = _cli("read-cells", str(tmp_path / "none.json"), "--tsv", tsv)
    assert rc == 2 and out.startswith("REFUSED S0")
    rc, out = _cli("fixtures", "--tsv", str(tmp_path / "f.tsv"))
    assert (rc, out) == (0, "FIXTURES n=133 tsv=%s" % str(tmp_path / "f.tsv"))
    # the repr subcommand: one line per argument, repr(float(x)) and the number as this module writes it
    rc, out = _cli("repr", "0.1", "1e16", "-0.0", "9007199254740993", "1.5e-7", "0.30000000000000004")
    assert rc == 0 and out.splitlines() == ["REPR 0.1 repr=0.1 num=0.1", "REPR 1e16 repr=1e+16 num=1e+16", "REPR -0.0 repr=-0.0 num=0",
                                            "REPR 9007199254740993 repr=9007199254740992.0 num=9007199254740992",
                                            "REPR 1.5e-7 repr=1.5e-07 num=1.5e-07", "REPR 0.30000000000000004 repr=0.30000000000000004 num=0.30000000000000004"]
    p = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "verify", "__main__.py"), "utc"],
                       cwd=str(tmp_path), capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.strip().endswith("Z")
    p = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "verify", "__main__.py"), "--help"],
                       cwd=str(tmp_path), capture_output=True, text=True)
    assert p.stdout.startswith("usage: python3 tools/verify/__main__.py ")
    assert _cli("--help")[1].startswith("usage: python3 -m tools.verify ")
