#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""Tests for the scaffold rules verify_scaffold.py audits and rewrites:

  R1  a receipt assert names a file the case tree ships, or a glob of its stem
      (class `unshipped_receipt`; `fix` rewrites it into the engine's glob form);
  R2  a rounded value is never compared exactly: `round(x, u) == lit` becomes
      `abs(round(x, u) - lit) < u/2` (class `exact_double_eq`; `fix` rewrites it);
  R3  the header is the not-executed header (WORKFLOW.md 4): `gen` emits a
      `NOT-EXECUTED:` line and the engine-version line, `check` reports the
      authored-not-run forms as `stale_header`, `fix` rewrites the two mechanical
      forms and refuses a narrative;
  and, past those, the version-line classes (C9: `version_field_narrative`,
  `version_field_requirement`, `version_field_edition`, `version_field_two_engines`,
  `header_engine_mismatch`), the display-before-assert rule (C10:
  `assert_before_display`, `display_reduced_precision`), the `fix` rewriter's file
  handling, the VERIFY-CELL line grammar (C3), the header lines `gen --header-line` writes (none
  by default), and the package README's stated selftest row.

Runs under pytest (`pytest tools/verify_scaffold/tests`) and standalone
(`python3 tools/verify_scaffold/tests/test_verify_scaffold_rules.py`), in which
case every test function is called in order (or only those named on the command
line) and the process exits 1 on the first failure; VERIFY_SCAFFOLD_PATH points the
tests at another copy of the tool. One test runs
the tool's own `selftest` as a subprocess and requires every check to pass.
Two tests (v1, v2) cover the receipts skeleton beside the tool,
`verify_receipts_template.py --verify`: the positive mode and the control in one invocation, the
three verdict lines, the exit table (VERIFY_RECEIPTS_PATH points them at another copy).
Fixture data are synthetic; a few literal numbers in them (for example -0.1058875 and
0.371642) match Database case results.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.environ.get("VERIFY_SCAFFOLD_PATH") or os.path.normpath(os.path.join(HERE, "..", "verify_scaffold.py"))


def _load():
    spec = importlib.util.spec_from_file_location("verify_scaffold", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


vs = _load()
ROOT_DO = "* Run from the case folder root (cases/case_tree/):  stata -b do original/verify.do\n"
ORIG_M = "% Run from original/ (cases/case_tree/original/):  matlab -batch verify\n"
ROOT_PY = "# Run from the case folder root (cases/case_tree/):  python3 original/verify.py\n"
ROOT_R = "# Run from the case folder root (cases/case_tree/):  Rscript original/verify.R\n"


def _case_tree(tmp):
    """A synthetic case: timestamped receipt names, one plain receipt, two stem families
    sharing a word, a deposit file under archive/ (never a receipt)."""
    ct = os.path.join(tmp, "case_tree")
    for d in ("logs", "port", "original", "archive"):
        os.makedirs(os.path.join(ct, d), exist_ok=True)
    for f in ("logs/tab1_20260101T000000Z.log", "logs/out_fig2_20260101T000000Z.log", "logs/present.log",
              "logs/alpha_note.log", "logs/beta_note.log", "port/run_all.py", "archive/dep.dta"):
        with open(os.path.join(ct, f), "w") as fh:
            fh.write("receipt 0.243\n")
    return ct


def _write(tmp, name, text):
    p = os.path.join(tmp, name)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)
    return p


def _counts(p, tree):
    return vs.check_scaffold(p, [], tree=tree)["counts"]


def _read(p):
    with open(p, encoding="utf-8") as fh:
        return fh.read()


def test_tree_candidates_and_families():
    with tempfile.TemporaryDirectory() as tmp:
        tree = vs.CaseTree.from_case_dir(_case_tree(tmp))
        assert "archive/dep.dta" not in tree.files and "logs/present.log" in tree.files
        assert tree.candidates("logs/out/fig2.json") == ["logs/out_fig2_20260101T000000Z.log"]
        assert vs._family(tree.candidates("logs/tab1.txt")) == ("logs", "tab1", ".log")
        assert vs._family(tree.candidates("logs/note.txt")) is None          # two families
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        assert vs.CaseTree.from_tree_list(tl, "case_tree").files == tree.files


def test_run_from_header_forms():
    assert vs.declared_cwd(ROOT_DO)[0][0] == ""
    assert vs.declared_cwd(ORIG_M)[0][0] == "original"
    assert vs.declared_cwd("* Run from cases/10.xxxx_yy/original/.\n")[0][0] == "original"
    assert vs.declared_cwd("* Run from the deposit root archive/deposit/\n")[0][0] == "archive/deposit"
    assert vs.declared_cwd("* no header\n")[1] is None


def test_unshipped_receipt_trips_in_four_engines():
    with tempfile.TemporaryDirectory() as tmp:
        tree = vs.CaseTree.from_case_dir(_case_tree(tmp))
        p = _write(tmp, "a.do", ROOT_DO + "confirm file \"logs/tab1.txt\"\ngen strL b = fileread(\"logs/tab1.txt\")\n"
                   "capture confirm file \"logs/out/fig2.json\"\nassert _rc == 0\n")
        assert _counts(p, tree)["unshipped_receipt"] == 3
        p = _write(tmp, "a.m", ORIG_M + "assert(exist('../logs/out/fig2.json', 'file') == 2);\n"
                   "txt = fileread('../logs/tab1.txt');\n")
        assert _counts(p, tree)["unshipped_receipt"] == 2
        p = _write(tmp, "a.py", ROOT_PY + "import os\nassert os.path.exists(\"logs/tab1.txt\")\n"
                   "txt = open(\"logs/tab1.txt\").read()\n")
        assert _counts(p, tree)["unshipped_receipt"] == 2
        p = _write(tmp, "a.R", ROOT_R + "stopifnot(file.exists(\"logs/tab1.txt\"))\ntxt <- readLines(\"logs/tab1.txt\")\n")
        assert _counts(p, tree)["unshipped_receipt"] == 2


def test_unshipped_receipt_controls_stay_clean():
    with tempfile.TemporaryDirectory() as tmp:
        tree = vs.CaseTree.from_case_dir(_case_tree(tmp))
        for name, text in [
            ("c.do", ROOT_DO + "local vs_files : dir \"logs\" files \"tab1*.log\", respectcase\n"
             "assert `: word count `vs_files'' >= 1\nconfirm file \"logs/present.log\"\n"
             "confirm file \"archive/dep.dta\"\nconfirm file \"archive/missing.dta\"\ndi \"see logs/tab1.txt\"\n"),
            ("c.m", ORIG_M + "vs_d = dir('../logs/out_fig2*.log'); assert(~isempty(vs_d));\n"
             "assert(exist('../logs/present.log', 'file') == 2);\n"),
            ("c.R", ROOT_R + "vs_files <- list.files(\"logs\", pattern = \"^tab1.*\\\\.log$\")\nstopifnot(length(vs_files) >= 1)\n"),
            ("c.py", ROOT_PY + "import glob\nvs_files = sorted(glob.glob(\"logs/tab1*.log\"))\nassert len(vs_files) >= 1\n"),
            ("noheader.do", "* no Run-from line\nconfirm file \"../logs/present.log\"\nconfirm file \"logs/present.log\"\n"),
        ]:
            assert _counts(_write(tmp, name, text), tree)["unshipped_receipt"] == 0, name
        p = _write(tmp, "contra.do", ROOT_DO + "confirm file \"../logs/present.log\"\n")
        r = vs.check_scaffold(p, [], tree=tree)
        assert r["counts"]["unshipped_receipt"] == 1 and "contradict" in r["hits"]["unshipped_receipt"][0][1]


def test_fix_glob_forms_clean_and_idempotent():
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        p = _write(tmp, "f.do", ROOT_DO + "confirm file \"logs/tab1.txt\"\ngen strL b = fileread(\"logs/tab1.txt\")\n"
                   "capture confirm file \"logs/out/fig2.json\"\nassert _rc == 0\n")
        text, rw, rf, _cwd = vs.fix_scaffold(p, tree)
        assert not rf and len(rw) == 3
        assert "local vs_files : dir \"logs\" files \"tab1*.log\", respectcase" in text
        assert "assert `: word count `vs_files'' >= 1" in text and "fileread(\"logs/`vs_f2'\")" in text
        assert "capture" not in text and "assert _rc == 0" not in text
        q = _write(tmp, "f_fixed.do", text)
        assert _counts(q, tree)["unshipped_receipt"] == 0
        text2, rw2, rf2, _c = vs.fix_scaffold(q, tree)
        assert text2 == text and not rw2 and not rf2
        p = _write(tmp, "f.py", ROOT_PY + "import os\nassert os.path.exists(\"logs/tab1.txt\")\n"
                   "with open(\"logs/tab1.txt\") as fh:\n    txt = fh.read()\nassert len(txt) >= 0\n")
        text, rw, rf, _cwd = vs.fix_scaffold(p, tree)
        assert not rf and "import glob" in text and "vs_files = sorted(glob.glob(\"logs/tab1*.log\"))" in text
        q = _write(tmp, "f_fixed.py", text)
        assert subprocess.run([sys.executable, q], cwd=ct).returncode == 0
        p = _write(tmp, "f.m", ORIG_M + "assert(exist('../logs/out/fig2.json', 'file') == 2);\ntxt = fileread('../logs/tab1.txt');\n")
        text, rw, rf, _cwd = vs.fix_scaffold(p, tree)
        assert "vs_d = dir('../logs/out_fig2*.log'); assert(~isempty(vs_d));" in text
        assert "fileread(fullfile(vs_d2(1).folder, vs_d2(1).name))" in text
        p = _write(tmp, "f.R", ROOT_R + "stopifnot(file.exists(\"logs/tab1.txt\"))\ntxt <- readLines(\"logs/tab1.txt\")\n")
        text, rw, rf, _cwd = vs.fix_scaffold(p, tree)
        assert "vs_files <- list.files(\"logs\", pattern = \"^tab1.*\\\\.log$\")" in text
        assert "readLines(file.path(\"logs\", vs_files[1]))" in text


def test_fix_refuses_ambiguous_receipt_hits():
    with tempfile.TemporaryDirectory() as tmp:
        tree = vs.CaseTree.from_case_dir(_case_tree(tmp))
        for name, text in [("none.do", ROOT_DO + "confirm file \"logs/nothing.txt\"\n"),
                           ("two.do", ROOT_DO + "confirm file \"logs/note.txt\"\n"),
                           ("contra.do", ROOT_DO + "confirm file \"../logs/present.log\"\n")]:
            p = _write(tmp, name, text)
            _t, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert rf and not rw, name
            r = subprocess.run([sys.executable, TOOL, "fix", p, "--case", os.path.join(tmp, "case_tree"),
                                "--out", p + ".out"], capture_output=True, text=True)
            assert r.returncode == 2 and "VERIFY-FIX-REFUSED" in r.stdout and not os.path.exists(p + ".out"), name


def test_round_equality_rewritten_in_four_engines():
    with tempfile.TemporaryDirectory() as tmp:
        tree = vs.CaseTree.from_case_dir(_case_tree(tmp))
        cases = [
            ("r.do", ROOT_DO + "scalar cost = 0.063*11.5\nassert round(cost, 0.1) == 0.7\nassert 0.725 == round(cost, 0.001)\n",
             ["assert abs(round(cost, 0.1) - 0.7) < 0.05", "assert abs(round(cost, 0.001) - 0.725) < 0.0005"]),
            ("r.m", ORIG_M + "x = 0.72875;\nassert(round(x*10)/10 == 0.7);\nassert(round(x, 2) == 0.73);\n",
             ["assert(abs(round(x*10)/10 - 0.7) < 0.05);", "assert(abs(round(x, 2) - 0.73) < 0.005);"]),
            ("r.R", ROOT_R + "x <- 0.3241\nstopifnot(round(x, 2) == 0.32)\n", ["stopifnot(abs(round(x, 2) - 0.32) < 0.005)"]),
            ("r.py", ROOT_PY + "x = 0.3241\nassert round(x, 2) == 0.32\n", ["assert abs(round(x, 2) - 0.32) < 0.005"]),
        ]
        for name, text, want in cases:
            p = _write(tmp, name, text)
            assert _counts(p, tree)["exact_double_eq"] == len(want), name
            new, rw, rf, _c = vs.fix_scaffold(p, tree)
            rw_r2 = [r for r in rw if r[0] == "exact_double_eq"]      # C10 displays each assertion's value ahead of it too
            assert not rf and len(rw_r2) == len(want) and all(w in new for w in want), (name, new)
            q = _write(tmp, "fixed_" + name, new)
            assert _counts(q, tree)["exact_double_eq"] == 0, name
            new2, rw2, _rf2, _c2 = vs.fix_scaffold(q, tree)
            assert new2 == new and not rw2, name
        assert subprocess.run([sys.executable, os.path.join(tmp, "fixed_r.py")]).returncode == 0
        p = _write(tmp, "macro.do", ROOT_DO + "local u = 0.1\nassert round(x, `u') == 0.7\n")
        _t, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert rf and not [r for r in rw if r[0] == "exact_double_eq"]      # C10 may still offer its display line


SELFTEST_CHECKS_FULL = 146         # with Octave and Rscript on PATH; each absent engine SKIPs 3


def _documented_selftest_count():
    """The count the tool's own docstring states (its `Selftest N checks with Octave and Rscript` sentence)."""
    with open(TOOL, encoding="utf-8") as fh:
        doc = fh.read().split('"""')[1]
    return int(re.findall(r"Selftest (\d+) checks with Octave and Rscript", doc)[-1])


def test_not_executed_header_gen_check_fix():
    """R3 (WORKFLOW.md 4): `gen` emits the not-executed header (two statements: a `NOT-EXECUTED:`
    line naming the engine, and the engine-version line); `check` reports the
    authored-not-run forms as `stale_header`; `fix` rewrites a generated block and the one-line
    prose form (engine and versions kept, the authoring source on a neutral `Written by` /
    `Written from` line, the basis line kept) and refuses a multi-line narrative."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        assert tok == "NOT-EXECUTED:" and lead.startswith("Engine version(s) it is written for")
        head = vs._header_lines("case_tree", "L1", "Stata", [], [], {"rd": "body", "nr": "none"}, "")
        assert head[0].startswith(tok + " this script has not been executed on Stata")
        assert head[1].startswith(lead) and not any(
            w in " ".join(head).lower() for w in ("authored-not-run", "generated by", "authored", "basis:"))
        old_block = ("* AUTHORED-NOT-RUN: generated by header_writer.py from ledger/ledger.json; this\n"
                     "* script has NOT been executed on the original engine -- no run was performed.\n"
                     "* Engine version(s) it is believed to verify on: Stata 16 (SE),\n"
                     "* basis: the deposit's README.\n" + ROOT_DO + "assert 1 == 1\n")
        p = _write(tmp, "old.do", old_block)
        assert _counts(p, tree)["stale_header"] == 1
        text, rw, rf, _cwd = vs.fix_scaffold(p, tree)
        assert not rf and [r[0] for r in rw] == ["stale_header"]
        assert text.startswith("* %s this script has not been executed on Stata.\n* %s Stata 16 SE.\n" % (tok, lead)
                               + "* Written by header_writer.py from ledger/ledger.json.\n* basis: the deposit's README.\n" + ROOT_DO)   # the generator clause stays
        assert "generated by" not in text and "AUTHORED" not in text
        q = _write(tmp, "old_fixed.do", text)
        assert _counts(q, tree)["stale_header"] == 0
        text2, rw2, rf2, _c = vs.fix_scaffold(q, tree)
        assert text2 == text and not rw2 and not rf2
        prose = ("# verify.py was authored from the published tables and has NOT been executed - no Python "
                 "runtime run performed here. We believe it verifies on genuine Python 3 (any 3.8+ suffices).\n"
                 + ROOT_PY + "import sys\nassert True\n")
        p = _write(tmp, "prose.py", prose)
        assert _counts(p, tree)["stale_header"] == 1
        text, rw, rf, _cwd = vs.fix_scaffold(p, tree)
        assert not rf and text.startswith("# %s this script has not been executed on python3.\n# %s Python 3.\n" % (tok, lead)
                                          + "# Written from the published tables.\n" + ROOT_PY)
        assert "authored" not in text.lower()
        assert subprocess.run([sys.executable, _write(tmp, "prose_fixed.py", text)], cwd=ct).returncode == 0
        narrative = ("* AUTHORED, NOT RUN: this script was authored from the published\n"
                     "* tables and has NOT been executed -- no run.\n" + ROOT_DO + "assert 1 == 1\n")
        p = _write(tmp, "narr.do", narrative)
        assert _counts(p, tree)["stale_header"] == 1
        text, rw, rf, _cwd = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and rf[0][0] == "stale_header"
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree", "--dry-run"],
                           capture_output=True, text=True)
        assert r.returncode == 2 and "VERIFY-FIX-REFUSED stale_header" in r.stdout, r.stdout[-300:]
        r = subprocess.run([sys.executable, TOOL, "check", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        assert r.returncode == 1 and "stale_header=1" in r.stdout and "class=stale_header" in r.stdout, r.stdout[-300:]


def test_header_block_comment_closer_engine_word_and_wrapped_basis():
    """A .wl / .c one-line prose header in a self-closed block comment is rewritten with the
    closer; a block comment whose closer sits mid-line (code after it) is refused and never a
    traceback. The word after "no" is the engine only when it is one -- five phrasings on a .do
    file all write "on Stata.", a .txt with no engine word is refused. A wrapped basis line
    stays with the basis line, as written."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        p = _write(tmp, "v.wl", "(* verify.wl was authored from the published tables and has NOT been executed - no "
                                "Mathematica run performed here. We believe it verifies on genuine Mathematica 13. *)\n"
                                "Print[1]\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)          # a self-closed (* *) prose header: rewritten, never a traceback
        assert not rf and text == "(* %s this script has not been executed on Mathematica. *)\n(* %s Mathematica 13. *)\n" \
            "(* Written from the published tables. *)\nPrint[1]\n" % (tok, lead)
        p = _write(tmp, "v.c", "/* verify.c was authored from the published tables and has NOT been executed - no C "
                               "compiler run performed here. We believe it verifies on genuine C (gcc 12). */\nint main(void) { return 0; }\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.startswith("/* %s this script has not been executed on C. */\n/* %s C. */\n" % (tok, lead))
        p = _write(tmp, "u.c", "/* verify.c was authored from the published tables and has NOT been executed - no C run. */ "
                               "int main(void) { return 0; }\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and "cannot re-emit" in rf[0][2]
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree", "--dry-run"],
                           capture_output=True, text=True)
        assert r.returncode == 2 and "Traceback" not in r.stdout + r.stderr, (r.returncode, r.stderr[-300:])
        for ph in ("no run was performed.", "no local install.", "no Stata 18 here.",
                   "no engine was available.", "no runtime available."):
            p = _write(tmp, "e.do", "* verify.do was authored from the published tables and has NOT been executed - %s\n"
                                    "assert 1 == 1\n" % ph)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.startswith("* %s this script has not been executed on Stata.\n" % tok), (ph, text[:80])
        p = _write(tmp, "e.txt", "# verify.txt was authored from the published tables and has NOT been executed - no run.\nx = 1\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and "names no engine" in rf[0][2]
        p = _write(tmp, "b.do", "* AUTHORED-NOT-RUN: generated by header_writer.py from ledger/ledger.json; this\n"
                                "* script has NOT been executed on the original engine -- no run was performed.\n"
                                "* Engine version(s) it is believed to verify on: Stata 17 (MP),\n"
                                "* basis: the deposit's README, whose install note\n"
                                "* which prints the same version string.\n" + ROOT_DO + "assert 1 == 1\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.startswith(
            "* %s this script has not been executed on Stata.\n* %s Stata 17 MP.\n" % (tok, lead)
            + "* Written by header_writer.py from ledger/ledger.json.\n* basis: the deposit's README, whose install note\n"
            "* which prints the same version string.\n" + ROOT_DO)
        q = _write(tmp, "b_fixed.do", text)
        assert _counts(q, tree)["stale_header"] == 0


def test_cpp_engine_word_and_header_agreement():
    """The `C++` engine word is reachable -- a .cpp prose header whose clause reads `no C++
    toolchain run performed here` writes `on C++.` (never `on C.` above a version line naming
    C++); `C++11` names neither C++ nor C; and every rewrite asserts that the engine on line 1
    equals the engine the version tokens name, refusing (exit 2, nothing written) when they
    differ -- the prose form and a generated block alike; a source clause naming another engine's
    leg inside the parenthetical is not a mismatch."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        p = _write(tmp, "v.cpp", "// verify.cpp was authored from the published tables and has NOT been executed - no C++ "
                                 "toolchain run performed here. We believe it verifies on genuine C++ (g++ 12).\nint main() { return 0; }\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and len(rw) == 1, rf
        assert text.split("\n")[:2] == ["// %s this script has not been executed on C++." % tok,
                                        "// %s C++." % lead], text[:160]
        assert vs._engine_word("no C++11 toolchain run") is None and vs._engine_word("no C compiler run") == "C"
        p = _write(tmp, "v11.cpp", "// verify.cpp was authored from the published tables and has NOT been executed - no C++11 "
                                   "toolchain run performed here. We believe it verifies on genuine C++ (any C++11 compiler).\nint main() { return 0; }\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)        # no vocabulary word: the extension decides
        assert not rf and text.startswith("// %s this script has not been executed on C++.\n" % tok), (text[:80], rf)
        # the invariant: line 1's engine must equal the engine the version tokens name
        mism = ("* verify.do was authored from the published tables and has NOT been executed - no Stata "
                "run here. We believe it verifies on genuine MATLAB R2020b.\nassert 1 == 1\n")
        p = _write(tmp, "mism.do", mism)
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and rf[0][0] == "stale_header" and "MATLAB" in rf[0][2] and "Stata" in rf[0][2], rf
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        with open(p, encoding="utf-8") as fh:
            after = fh.read()
        assert r.returncode == 2 and "VERIFY-FIX-REFUSED stale_header" in r.stdout and after == mism, (r.returncode, r.stdout[-300:])
        p = _write(tmp, "mism_block.m", "% AUTHORED-NOT-RUN: generated by header_writer.py from ledger/ledger.json; this\n"
                                        "% script has NOT been executed on the original engine -- no run was performed.\n"
                                        "% Engine version(s) it is believed to verify on: Stata 17 (MP),\n"
                                        "% basis: the deposit's README.\n" + ORIG_M + "assert(1 == 1);\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and "Stata" in rf[0][2] and "MATLAB / GNU Octave" in rf[0][2], rf
        # controls: the parenthetical may name another engine's leg; Octave and MATLAB are one engine
        # here; a version phrase naming no vocabulary engine asserts nothing
        for fname, ph, want in (
                ("ctl1.m", "no MATLAB run here. We believe it verifies on genuine MATLAB R2020b (the version the "
                           "package README declares; the reduced-form legs use Stata/MP 16.1).", "MATLAB / GNU Octave"),
                ("ctl2.m", "no MATLAB run here. We believe it verifies on genuine GNU Octave 8.4.",
                 "MATLAB / GNU Octave"),         # two versioned engines are class version_field_two_engines
                ("ctl3.f90", "no Fortran compiler run performed here. We believe it verifies on genuine gfortran 12.", "Fortran")):
            mark = "%" if fname.endswith(".m") else "!"
            p = _write(tmp, fname, "%s %s was authored from the published tables and has NOT been executed - %s\n"
                                   "%s body\n" % (mark, fname, ph, mark))
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.startswith("%s %s this script has not been executed on %s.\n" % (mark, tok, want)), (fname, rf, text[:90])


PRG_PROSE = ("' verify.prg was authored from the published tables and has NOT been executed - no EViews "
             "run performed here. We believe it verifies on genuine EViews (the deposit's exhibit "
             "language; version not pinned in the package README - any modern EViews suffices, scalars only).\n"
             "'\n' Case: a synthetic one.\n' Pure-scalar verification of the receipt pair table.\n"
             "scalar a = 1\nif a <> 1 then\n  @uiprompt(\"VERIFY-CELL x FAIL\")\nendif\n")


def test_eviews_apostrophe_mark_on_prg():
    """The EViews `'` is a comment mark on a .prg program, so the one-line prose header behind
    it reads stale_header=1 on the unrewritten original and `fix` rewrites it with the `'`
    re-emitted, the body byte-identical; `'` is a string delimiter on every other extension and
    stays no mark there."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        p = _write(tmp, "verify.prg", PRG_PROSE)
        res = vs.check_scaffold(p, [], tree=tree)
        assert res["counts"]["stale_header"] == 1, res["counts"]["stale_header"]
        assert res["hits"]["stale_header"][0][0] == 1 and "the one-line prose form" in res["hits"]["stale_header"][0][1]
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        r = subprocess.run([sys.executable, TOOL, "check", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        assert r.returncode == 1 and "stale_header=1" in r.stdout, r.stdout[-300:]
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and len(rw) == 1 and rw[0][0] == "stale_header", rf
        new = text.split("\n")
        assert new[0] == "' %s this script has not been executed on EViews." % tok, new[0]
        assert new[1] == "' %s EViews." % lead, new[1]
        assert new[2] == "' Written from the published tables.", new[2]
        assert new[3:] == PRG_PROSE.split("\n")[1:]
        q = _write(tmp, "verify_fixed.prg", text)
        assert _counts(q, tree)["stale_header"] == 0
        text2, rw2, rf2, _c = vs.fix_scaffold(q, tree)
        assert text2 == text and not rw2 and not rf2
        # control: the same line behind `'` on a .gss (generic marks) or a .do is no comment line
        for fname in ("ctl.gss", "ctl.do"):
            p = _write(tmp, fname, PRG_PROSE)
            assert _counts(p, tree)["stale_header"] == 0, fname


GSS_BARE_BLOCK = ("/*\nverify.gss was authored from the published tables and has NOT been executed - no GAUSS "
                  "run performed here. We believe it verifies on genuine GAUSS 3.3.32 (the release the "
                  "deposit readme names) or any later release.\nCase: a synthetic one.\nFinding: two contested cells.\n*/\n"
                  "a = 1;\nif a /= 1;\n  print \"VERIFY-CELL x FAIL\";\nendif;\n")


def test_open_block_body_lines_are_comment_text():
    """The body lines of an open block comment are comment text, so the prose header on an
    unmarked line under a bare `/*` (.gss; a Stata `/*` block alike) reads stale_header=1 on
    the unrewritten original although the line has no mark of its own. A line after the block
    has closed is code, not comment text (the same prose line there reads 0)."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        p = _write(tmp, "verify.gss", GSS_BARE_BLOCK)
        res = vs.check_scaffold(p, [], tree=tree)
        assert res["counts"]["stale_header"] == 1, res["counts"]["stale_header"]
        assert res["hits"]["stale_header"][0][0] == 2 and "the one-line prose form" in res["hits"]["stale_header"][0][1]
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        r = subprocess.run([sys.executable, TOOL, "check", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        assert r.returncode == 1 and "stale_header=1" in r.stdout and "line=2" in r.stdout, r.stdout[-300:]
        p = _write(tmp, "verify.do", "/*\n verify.do was authored from the published tables and has NOT been "
                                     "executed - no Stata run here.\n*/\n" + ROOT_DO + "assert 1 == 1\n")
        assert _counts(p, tree)["stale_header"] == 1
        # controls: the same line after a self-closed block is code; a `*`-led body line is
        # read by its own mark and counts once
        p = _write(tmp, "closed.gss", "/* a note */\n" + GSS_BARE_BLOCK.split("\n")[1] + "\na = 1;\n")
        assert _counts(p, tree)["stale_header"] == 0
        p = _write(tmp, "starred.gss", "/* a note\n** " + GSS_BARE_BLOCK.split("\n")[1] + "\n*/\na = 1;\n")
        assert _counts(p, tree)["stale_header"] == 1


def _prose(mark, fname, clause):
    return ("%s %s was authored from the published tables and has NOT been executed - %s\n%s body\nx = 1\n"
            % (mark, fname, clause, mark))


def test_engine_by_extension_prg_ox_sps():
    """.prg, .ox and .sps map to EViews, Ox and SPSS, so a prose line naming no engine on those
    files takes the extension's engine instead of a refusal; RATS is in the vocabulary, so the
    RATS .prg program states RATS, not the extension's EViews. `.run` maps to AMPL since the
    vocabulary carries it (test_ampl_in_the_vocabulary_and_run_maps_to_it)."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok = vs.NOT_EXECUTED_TOKEN
        for mark, fname, clause, want in (
                ("'", "verify.prg", "no run was performed.", "EViews"),
                ("//", "verify.ox", "no run was performed.", "Ox"),
                ("*", "verify.sps", "no run was performed.", "SPSS"),
                ("*", "rats.prg", "no RATS run performed here. We believe it verifies on genuine "
                                  "RATS 7 or later (the deposit is RATS code; no RATS version is pinned).", "RATS")):
            p = _write(tmp, fname, _prose(mark, fname, clause))
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.startswith("%s %s this script has not been executed on %s.\n" % (mark, tok, want)), (fname, rf, text[:90])
        assert "RATS 7 or later." in text and "(the deposit is RATS code" not in text
        p = _write(tmp, "verify.run", _prose("#", "verify.run", "no AMPL run performed here. We believe "
                                                                "it verifies on genuine AMPL (any modern AMPL)."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)      # AMPL is in the vocabulary and .run maps to it (see test_ampl_in_the_vocabulary_and_run_maps_to_it)
        assert not rf and text.startswith("# %s this script has not been executed on AMPL.\n" % tok), (rf, text[:80])


def test_engine_word_wins_over_extension():
    """The file's own engine word wins when it is in the vocabulary, else the extension
    decides: a .m file whose clause names Stata states Stata, a .prg whose clause names RATS
    states RATS, a .do whose clause names no engine states the extension's Stata, and a file
    with neither is refused."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok = vs.NOT_EXECUTED_TOKEN
        for mark, fname, clause, want in (
                ("%", "verify.m", "no Stata run here. We believe it verifies on genuine Stata 14.", "Stata"),
                ("*", "verify.prg", "no RATS run performed here.", "RATS"),
                ("*", "verify.do", "no run was performed.", "Stata"),
                ("*", "verify.do", "no Stata/MP run here. We believe it verifies on genuine Stata/MP 17.", "Stata")):
            p = _write(tmp, fname, _prose(mark, fname, clause))
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.startswith("%s %s this script has not been executed on %s.\n" % (mark, tok, want)), (fname, clause, rf, text[:90])
        p = _write(tmp, "verify.txt", _prose("#", "verify.txt", "no run was performed."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and "names no engine" in rf[0][2], rf


def _strip_blocks(text):
    return re.sub(r"/\*.*?\*/|\(\*.*?\*\)", "", text, flags=re.S)


def test_open_block_comment_rewritten_with_continuation_prefix():
    """A prose header in a block comment that stays open is rewritten with the file's own
    continuation prefix -- an opener line keeps its opener and the versions and authoring lines
    take the `*`-led prefix of the next line (bare when that line is bare), a bare line under a
    bare `/*` keeps its bare prefix, a line that closes the block keeps the closer last, on the
    authoring line only. Safety, asserted on every fixture: the text outside the replaced line
    is byte-identical, the code with every block comment stripped is identical before and after
    (the block opens and closes where it did), the result audits stale_header=0 and is a fixed
    point. A closer mid-line (code after it) is refused."""
    tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
    fx = {
        "a.gss": ("/* verify.gss was authored from the published tables and has NOT been executed - no GAUSS "
                  "run performed here. We believe it verifies on genuine GAUSS (any modern version; the "
                  "deposit pins no GAUSS version).\n**\n** Case: a synthetic one. Run from the case folder root.\n*/\na = 1;\n",
                  ["/* %s this script has not been executed on GAUSS." % tok,
                   "** %s GAUSS." % lead, "** Written from the published tables."]),
        "b.c": ("/* verify.c was authored from the published tables and has NOT been executed - no C compiler/runtime "
                "run performed here. We believe it verifies on genuine gcc (any C99 compiler).\n *\n * BUILD NOTE:  gcc -O2 "
                "-o verify verify.c -lm\n */\nint main(void) { return 0; }\n",
                ["/* %s this script has not been executed on C." % tok, " * %s C." % lead, " * Written from the published tables."]),
        "c.gss": (GSS_BARE_BLOCK,
                  ["%s this script has not been executed on GAUSS." % tok,
                   "%s GAUSS 3.3.32." % lead, "Written from the published tables."]),
        "d.wl": ("(*\n  verify.wl was authored from the published tables and has NOT been executed - no Mathematica "
                 "run here. We believe it verifies on genuine Mathematica 13. *)\nPrint[1]\n",
                 ["  %s this script has not been executed on Mathematica." % tok, "  %s Mathematica 13." % lead,
                  "  Written from the published tables. *)"]),
        "e.c": ("/* verify.c was authored from the published tables and has NOT been executed - no C run.\n*/\n"
                "int main(void) { return 0; }\n",
                ["/* %s this script has not been executed on C." % tok, "%s TODO(operator) <engine + version>." % lead,
                 "Written from the published tables."])}
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        for fname, (old, want) in fx.items():
            p = _write(tmp, fname, old)
            assert _counts(p, tree)["stale_header"] == 1, fname
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and len(rw) == 1 and rw[0][0] == "stale_header", (fname, rf)
            ln = rw[0][1]
            o, n = old.split("\n"), text.split("\n")
            assert n[ln - 1:ln + 2] == want, (fname, n[ln - 1:ln + 2])
            assert n[:ln - 1] == o[:ln - 1] and n[ln + 2:] == o[ln:], fname
            assert _strip_blocks(text) == _strip_blocks(old), fname
            assert text.count("/*") == old.count("/*") and text.count("*/") == old.count("*/"), fname
            q = _write(tmp, "fixed_" + fname, text)
            assert _counts(q, tree)["stale_header"] == 0, fname
            text2, rw2, rf2, _c = vs.fix_scaffold(q, tree)
            assert text2 == text and not rw2 and not rf2, fname
        for fname, old in (("mid1.c", "/* verify.c was authored from the published tables and has NOT been executed "
                                      "- no C run. */ int x;\nint main(void) { return 0; }\n"),
                           ("mid2.c", "/*\nverify.c was authored from the published tables and has NOT been executed "
                                      "- no C run. */ int main(void) { return 0; }\n")):
            p = _write(tmp, fname, old)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and len(rf) == 1 and "cannot re-emit" in rf[0][2], (fname, rf)


def test_version_line_settled_to_engine_and_version():
    """The version-line rule (WORKFLOW.md 4): the version line is an engine name and version
    only. `fix` keeps the leading tokens and drops the parenthetical -- on the one-line prose form
    and on an already-written header alike (a wrapped field joined while its parenthetical
    stays open, the block closer kept) -- prefers the script's own Stata `version` pin, and
    refuses (exit 2, nothing written) a phrase carrying a run claim or provenance pattern;
    `check` reports a written header's field under the class `version_field_narrative`. The
    operator placeholder and a bare field pass through."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        # the one-line prose form: the parenthetical goes, the pin wins, a run claim refuses
        p = _write(tmp, "p1.do", _prose("*", "verify.do", "no Stata run here. We believe it verifies on genuine "
                                        "Stata 13 or later (the deposit's README pins nothing).").replace("x = 1\n", "version 16\nassert 1 == 1\n"))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 16." % lead, (rf, text[:200])
        p = _write(tmp, "p2.do", _prose("*", "verify.do", "no Stata run here. We believe it verifies on genuine "
                                        "Stata 13 or later (the deposit's README pins nothing)."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 13 or later." % lead, (rf, text[:200])
        for clause in ("no Stata run here. We believe it verifies on genuine Stata 15 (the package README: \"The code was "
                       "run using Stata SE Version 15\").",
                       "no R run here. We believe it verifies on genuine R 3.x/4.x (an engine run: R 4.3.3 "
                       "ran the script, exit 0, 54 s).",
                       "no Stata run here. We believe it verifies on genuine Stata (per findings.md and the port/ receipts)."):
            p = _write(tmp, "p3.do", _prose("*", "verify.do", clause))
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and len(rf) == 1 and "run claim or provenance" in rf[0][2], (clause, rf)
        # a written header: the class fires, fix settles the line, the result is clean and a fixed point
        w1 = ("%% %s this script has not been executed on MATLAB / GNU Octave.\n%% %s MATLAB R2020b (the version the package "
              "README declares for the model layer).\n%%\n%% Run it from the case folder root.\nassert(1 == 1);\n"
              % (tok, lead))
        p = _write(tmp, "w1.m", w1)
        res = vs.check_scaffold(p, [], tree=tree)
        assert res["counts"]["version_field_narrative"] == 1 and res["hits"]["version_field_narrative"][0][0] == 2
        assert "settles it to 'MATLAB R2020b'" in res["hits"]["version_field_narrative"][0][1]
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and [r[0] for r in rw] == ["version_field_narrative"]
        assert text == w1.replace("MATLAB R2020b (the version the package README declares for the model layer).",
                                  "MATLAB R2020b."), text
        q = _write(tmp, "w1_fixed.m", text)
        assert _counts(q, tree)["version_field_narrative"] == 0 and vs.fix_scaffold(q, tree)[0] == text
        r = subprocess.run([sys.executable, TOOL, "check", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        assert r.returncode == 1 and "version_field_narrative=1" in r.stdout and "class=version_field_narrative" in r.stdout, r.stdout[-300:]
        # a wrapped field inside an open block comment: joined, settled, the closer kept where it was
        for fname, old, want in (
                ("w3.gss", "/* %s this script has not been executed on GAUSS.\n** %s GAUSS (any modern version; the deposit\n"
                           "** pins no GAUSS release).\n**\n** Run from the case folder root.\n*/\na = 1;\n" % (tok, lead),
                 "/* %s this script has not been executed on GAUSS.\n** %s GAUSS.\n**\n** Run from the case folder root.\n*/\na = 1;\n" % (tok, lead)),
                ("w4.wl", "(* %s this script has not been executed on Mathematica.\n   %s Mathematica 13 (the deposit\n   is a notebook). *)\nPrint[1]\n" % (tok, lead),
                 "(* %s this script has not been executed on Mathematica.\n   %s Mathematica 13. *)\nPrint[1]\n" % (tok, lead)),
                ("w5.do", "* %s this script has not been executed on Stata.\n* %s Stata 13 or later.\nversion 16\nassert 1 == 1\n" % (tok, lead),
                 "* %s this script has not been executed on Stata.\n* %s Stata 16.\nversion 16\nassert 1 == 1\n" % (tok, lead))):
            p = _write(tmp, fname, old)
            assert _counts(p, tree)["version_field_narrative"] == 1, fname
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text == want, (fname, rf, text)
            if fname.endswith((".gss", ".wl")):        # the block opens and closes where it did
                assert _strip_blocks(text) == _strip_blocks(old), fname
            q = _write(tmp, "fixed_" + fname, text)
            assert _counts(q, tree)["version_field_narrative"] == 0 and vs.fix_scaffold(q, tree)[0] == text, fname
        # a written run claim: reported, refused, nothing written
        w2 = ("# %s this script has not been executed on R.\n# %s R 3.x/4.x (an engine run: R 4.3.3 ran the "
              "script, exit 0, 54 s).\nstopifnot(TRUE)\n" % (tok, lead))
        p = _write(tmp, "w2.R", w2)
        res = vs.check_scaffold(p, [], tree=tree)
        assert res["counts"]["version_field_narrative"] == 1 and "refuses it" in res["hits"]["version_field_narrative"][0][1]
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        with open(p, encoding="utf-8") as fh:
            after = fh.read()
        assert r.returncode == 2 and "VERIFY-FIX-REFUSED version_field_narrative" in r.stdout and after == w2, (r.returncode, r.stdout[-300:])
        # controls: the placeholder and a bare field are no hit and no rewrite
        for fname, old in (("c1.do", "* %s this script has not been executed on Stata.\n* %s TODO(operator) <engine + version>.\nassert 1 == 1\n" % (tok, lead)),
                           ("c2.do", "* %s this script has not been executed on Stata.\n* %s Stata 16.\nversion 16\nassert 1 == 1\n" % (tok, lead)),
                           ("c3.f90", "! %s this script has not been executed on Fortran.\n! %s Fortran gfortran 12.\nprint *, 1\n" % (tok, lead))):
            p = _write(tmp, fname, old)
            assert _counts(p, tree)["version_field_narrative"] == 0, fname
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and not rf and text == old, fname


def test_version_line_readings_requirements_and_toolchains():
    """Readings of the version-line rule (WORKFLOW.md 4), which asks for the version the script's
    own `version` statement pins only where the script has one -- an engine name alone is
    compliant when nothing pins a version; a package or toolbox requirement welded to the
    tokens (`Stata 14 or later with reghdfe`, `MATLAB running Dynare`, `Python 3 with pandas`)
    is class `version_field_requirement`, refused to a hand rather than deleted; a compiler
    named instead of the engine settles to `<engine> <compiler> <version>`, while a BARE
    compiler name (no version) settles to the engine name alone -- `C gcc` would be two names
    and no version, neither form the rule allows; a source clause in the tokens is refused; a
    flavour suffix and an N.x/M.x range are clean."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        # the natural reading: engine alone passes, engine + version passes, a parenthetical fails
        for fname, field, want_hit in (("nat1.m", "MATLAB", 0), ("nat2.m", "MATLAB R2022b", 0),
                                       ("nat3.m", "MATLAB (any modern version; the deposit pins no release)", 1)):
            p = _write(tmp, fname, "%% %s this script has not been executed on MATLAB / GNU Octave.\n%% %s %s.\nassert(1 == 1);\n"
                       % (tok, lead, field))
            assert _counts(p, tree)["version_field_narrative"] == want_hit, (fname, _counts(p, tree))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "%% %s MATLAB." % lead, (rf, text[:160])
        p = _write(tmp, "nat4.m", _prose("%", "verify.m", "no MATLAB run here. We believe it verifies on genuine MATLAB "
                                         "(any modern version; the package README declares no release)."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "%% %s MATLAB." % lead, (rf, text[:160])
        # a welded requirement: its own class, refused, nothing written
        for fname, field in (("req1.do", "Stata 14 or later with reghdfe"), ("req2.m", "MATLAB running Dynare"),
                             ("req3.py", "Python 3 with pandas + numpy"), ("req4.do", "Stata 10 or later with ivreg2 (the deposit's own ado)")):
            mark = {"do": "*", "m": "%", "py": "#"}[fname.split(".")[1]]
            eng = {"do": "Stata", "m": "MATLAB / GNU Octave", "py": "python3"}[fname.split(".")[1]]
            old = "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark)
            p = _write(tmp, fname, old)
            c = _counts(p, tree)
            assert c["version_field_requirement"] == 1 and c["version_field_narrative"] == 0, (fname, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and len(rf) == 1 and rf[0][0] == "version_field_requirement", (fname, rf)
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        with open(p, encoding="utf-8") as fh:
            after = fh.read()
        assert r.returncode == 2 and "VERIFY-FIX-REFUSED version_field_requirement" in r.stdout and after == old, r.stdout[-300:]
        p = _write(tmp, "req5.do", _prose("*", "verify.do", "no Stata run here. We believe it verifies on genuine "
                                          "Stata 13 with Mata (the deposit's own programs)."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        # Mata is a Stata built-in, no requirement: the clause is refused as a clause, still a hand's
        assert not rw and len(rf) == 1 and "clause" in rf[0][2] and "requirement" not in rf[0][2], rf
        # a compiler named instead of the engine: <engine> <compiler> <version>
        for fname, mark, eng, field, want in (
                ("tc1.c", "//", "C", "gcc 13 (any C99 compiler)", "C gcc 13"),
                ("tc2.c", "//", "C", "g++ 13.3 / any C99 compiler (the deposit's solver is C++/GSL)", "C g++ 13.3"),
                ("tc3.c", "//", "C", "gcc", "C"),                    # a bare compiler is no version
                ("tc6.c", "//", "C", "gcc (any C99 compiler; the deposit pins none)", "C"),
                ("tc7.cpp", "//", "C++", "g++", "C++"),
                ("tc4.f90", "!", "Fortran", "gfortran 12 (the deposit pins no compiler)", "Fortran gfortran 12")):
            p = _write(tmp, fname, "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark))
            c = _counts(p, tree)
            assert c["version_field_narrative"] == 1 and c["header_engine_mismatch"] == 0, (fname, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.split("\n")[1] == "%s %s %s." % (mark, lead, want), (fname, rf, text[:160])
            q = _write(tmp, "fixed_" + fname, text)
            assert _counts(q, tree)["version_field_narrative"] == 0 and vs.fix_scaffold(q, tree)[0] == text, fname
        p = _write(tmp, "tc5.f90", _prose("!", "verify.f90", "no Fortran compiler run performed here. We believe it verifies "
                                          "on genuine gfortran 12 (the package pins no compiler release)."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "! %s Fortran gfortran 12." % lead, (rf, text[:160])
        # a source clause or a remark in the tokens is refused; a flavour suffix and a range are clean
        for fname, mark, eng, field in (("src1.f90", "!", "Fortran", "Fortran per the package README"),
                                        ("src2.do", "*", "Stata", "Stata 14 or later WITHOUT a global `version` line")):
            p = _write(tmp, fname, "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark))
            assert _counts(p, tree)["version_field_narrative"] == 1, fname
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and len(rf) == 1 and "source clause or a remark" in rf[0][2], (fname, rf)
        for fname, mark, eng, field in (("ok1.do", "*", "Stata", "Stata 18 SE"), ("ok2.R", "#", "R", "R 3.x/4.x"),
                                        ("ok3.m", "%", "MATLAB / GNU Octave", "MATLAB Release 2022b"), ("ok4.do", "*", "Stata", "Stata/MP 17")):
            p = _write(tmp, fname, "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark))
            c = _counts(p, tree)
            assert c["version_field_narrative"] == 0 and c["version_field_requirement"] == 0 and c["header_engine_mismatch"] == 0, (fname, c)
        p = _write(tmp, "ok5.do", _prose("*", "verify.do", "no Stata run here. We believe it verifies on genuine Stata 18 SE "
                                         "(the package README names it)."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 18 SE." % lead, (rf, text[:160])


def test_header_invariant_reads_the_settled_field():
    """The line-1 / line-2 invariant reads the SETTLED version field -- the tokens after the
    parenthetical is dropped -- so an engine named only inside a parenthetical never writes a
    disagreeing header and never counts as a mismatch: the mismatch check runs on the settled
    tokens. `the deposit's README (MATLAB R2020b)` on a .do is refused (no engine or version
    ahead of the parenthetical, so nothing writes `on Stata.` above that field); the welded
    `MATLAB R2020b (... ran Stata/MP 16.1)` is refused for its run claim while its no-run twin
    settles to `MATLAB R2020b` -- agreeing on a .m, refused as a mismatch on a .do; `Stata 14
    (MATLAB R2020b for the helper script)` settles to `Stata 14` in the prose form and on a
    written header alike, never flagged as a mismatch."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        p = _write(tmp, "paren_only.do", _prose("*", "verify.do", "no Stata run here. We believe it verifies on genuine "
                                         "the deposit's README (MATLAB R2020b)."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and "source clause or a remark" in rf[0][2], rf   # the refusal the tool gives
        welded = ("no MATLAB run here. We believe it verifies on genuine MATLAB R2020b (the version the package README "
                  "declares for the model layer; the reduced-form legs ran Stata/MP 16.1).")
        p = _write(tmp, "welded.m", _prose("%", "verify.m", welded))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and "run claim or provenance pattern ('ran')" in rf[0][2], rf
        twin = welded.replace("ran Stata/MP 16.1", "use Stata/MP 16.1")
        p = _write(tmp, "twin.m", _prose("%", "verify.m", twin))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[:2] == ["%% %s this script has not been executed on MATLAB / GNU Octave." % tok,
                                                   "%% %s MATLAB R2020b." % lead], (rf, text[:200])
        p = _write(tmp, "twin.do", _prose("*", "verify.do", twin.replace("no MATLAB run", "no Stata run")))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and "MATLAB / GNU Octave" in rf[0][2] and "Stata" in rf[0][2], rf
        # an engine named only inside the parenthetical counts neither as the header's engine nor as a mismatch
        p = _write(tmp, "inside.do", _prose("*", "verify.do", "no Stata run here. We believe it verifies on genuine "
                                            "Stata 14 (MATLAB R2020b for the helper script)."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 14." % lead, (rf, text[:200])
        # and on a written header the class reads the settled tokens too: the same .do field is
        # settled, never flagged as a mismatch
        p = _write(tmp, "written.do", "* %s this script has not been executed on Stata.\n* %s Stata 14 (MATLAB R2020b for the "
                                      "helper script).\nassert 1 == 1\n" % (tok, lead))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 14." % lead, (rf, text[:200])


def test_written_header_engine_mismatch_class():
    """`check` flags an already-written header whose line 1 engine is not the engine the version
    line names -- class `header_engine_mismatch`: `on C.` above `C++ (g++ 12).` is a hit, and a
    bare mismatched field with no parenthetical is this class alone, not `version_field_narrative`;
    `fix` refuses it (exit 2, nothing written). A header whose two lines agree, the MATLAB / Octave
    pair, python3 / Python and a toolchain field are no hit."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        bad = "// %s this script has not been executed on C.\n// %s C++ (g++ 12).\nint main() { return 0; }\n" % (tok, lead)
        p = _write(tmp, "bad.cpp", bad)
        res = vs.check_scaffold(p, [], tree=tree)
        assert res["counts"]["header_engine_mismatch"] == 1 and res["hits"]["header_engine_mismatch"][0][0] == 1
        assert "states C but the version line names C++" in res["hits"]["header_engine_mismatch"][0][1]
        assert res["counts"]["verdict"] == "VIOLATES"
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert any(r[0] == "header_engine_mismatch" for r in rf), rf
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        with open(p, encoding="utf-8") as fh:
            after = fh.read()
        assert r.returncode == 2 and "VERIFY-FIX-REFUSED header_engine_mismatch" in r.stdout and after == bad, (r.returncode, r.stdout[-300:])
        r = subprocess.run([sys.executable, TOOL, "check", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        assert r.returncode == 1 and "header_engine_mismatch=1" in r.stdout and "class=header_engine_mismatch" in r.stdout, r.stdout[-300:]
        # a bare mismatched field (no parenthetical) is the class alone, not version_field_narrative
        p = _write(tmp, "bare.cpp", "// %s this script has not been executed on C.\n// %s C++.\nint main() { return 0; }\n" % (tok, lead))
        c = _counts(p, tree)
        assert c["header_engine_mismatch"] == 1 and c["version_field_narrative"] == 0, c
        for fname, old in (("ok.cpp", "// %s this script has not been executed on C++.\n// %s C++.\nint main() { return 0; }\n" % (tok, lead)),
                           ("ok.m", "%% %s this script has not been executed on MATLAB / GNU Octave.\n%% %s GNU Octave 8.4.\nassert(1 == 1);\n" % (tok, lead)),
                           ("ok.py", "#!/usr/bin/env python3\n# %s this script has not been executed on python3.\n# %s Python 3.11.\nassert True\n" % (tok, lead)),
                           ("ok.f90", "! %s this script has not been executed on Fortran.\n! %s Fortran gfortran 12.\nprint *, 1\n" % (tok, lead)),
                           ("ok.do", "* %s this script has not been executed on Stata.\n* %s Stata 16.\nversion 16\nassert 1 == 1\n" % (tok, lead))):
            p = _write(tmp, fname, old)
            c = _counts(p, tree)
            assert c["header_engine_mismatch"] == 0 and c["version_field_narrative"] == 0, (fname, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and not rf and text == old, fname


def test_version_pin_follows_the_mismatch_gate():
    """The script's own Stata `version N` pin is applied only after the line-1 / version-line
    mismatch gate has passed on the PRE-pin tokens, and it keeps the edition token: a .do reading
    `on Stata.` above `MATLAB R2020b.` with a body `version 16` is refused as a mismatch (exit 2,
    nothing written), never pinned into `Stata 16.` -- an engine-and-version pair no line of the
    file states; `Stata 18 SE` + `version 16` settles to `Stata 16 SE` and `Stata/MP 17` to
    `Stata/MP 16`, a range (`Stata 13 or later`) collapses to the pin, and a floor the pin
    agrees with (`Stata 16 or later`, `Stata 16+`) is the field's own evidence and stays."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        bad = "* %s this script has not been executed on Stata.\n* %s MATLAB R2020b.\nversion 16\nassert 1 == 1\n" % (tok, lead)
        p = _write(tmp, "mism_pin.do", bad)
        c = _counts(p, tree)
        assert c["header_engine_mismatch"] == 1, c
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and any(r[0] == "header_engine_mismatch" for r in rf), (rw, rf)
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        with open(p, encoding="utf-8") as fh:
            after = fh.read()
        assert r.returncode == 2 and after == bad, (r.returncode, r.stdout[-300:])
        # the prose form on the same shape is refused as a mismatch, never pinned into agreement
        p = _write(tmp, "mism_prose.do", _prose("*", "verify.do", "no Stata run here. We believe it verifies on genuine "
                                                "MATLAB R2020b.").replace("x = 1\n", "version 16\n"))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and "MATLAB / GNU Octave" in rf[0][2] and "Stata" in rf[0][2], rf
        # the pin keeps the edition token and the slash form; a range collapses to the pin
        for fname, field, want in (("ed1.do", "Stata 18 SE", "Stata 16 SE"), ("ed2.do", "Stata/MP 17", "Stata/MP 16"),
                                   ("ed3.do", "Stata 13 or later", "Stata 16"), ("ed4.do", "Stata", "Stata 16"),
                                   ("ed5.do", "Stata MP", "Stata 16 MP"),
                                   # a floor the pin AGREES with is the field's own evidence and stays
                                   ("ed6.do", "Stata 16 or later", "Stata 16 or later"), ("ed7.do", "Stata 16+", "Stata 16+")):
            old = "* %s this script has not been executed on Stata.\n* %s %s.\nversion 16\nassert 1 == 1\n" % (tok, lead, field)
            p = _write(tmp, fname, old)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.split("\n")[1] == "* %s %s." % (lead, want), (fname, rf, text[:120])
            assert _counts(p, tree)["header_engine_mismatch"] == 0, fname
        p = _write(tmp, "ed6.do", _prose("*", "verify.do", "no Stata run here. We believe it verifies on genuine Stata 18 SE "
                                         "(the package README names it).").replace("x = 1\n", "version 16\n"))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 16 SE." % lead, (rf, text[:120])


def test_requirement_refused_whatever_the_separator():
    """A package or toolbox requirement is refused, never deleted, whatever separator carries it
    -- the pattern is read on the WHOLE phrase before the split on `(`, `;` and a dash: `Stata
    15 with estout`, `Stata 15, requires estout`, `Stata 15; requires estout`, `Stata 15 -
    requires estout`, `Stata 15 (requires estout)`, `MATLAB R2021a; requires the Statistics
    Toolbox` and `Stata 17 (MP) with reghdfe` are all `version_field_requirement`, never settled
    to the bare version with the requirement gone. A deposit-fact clause (`with no version pin`,
    `needs only exact-rational arithmetic`, a README quote `using Stata (Version 15 or higher)`) is no
    requirement and still settles. The class message names the execution record's `Original:` line
    (WORKFLOW.md 4)."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        shapes = ("Stata 15 with estout", "Stata 15, requires estout", "Stata 15; requires estout",
                  "Stata 15 - requires estout", "Stata 15 (requires estout)", "Stata 17 (MP) with reghdfe",
                  "Stata (any modern version with ivreg2 installed; the package declares no version)",
                  "Stata 13 or later (the pipeline needs ivreg2 from SSC)")
        for i, field in enumerate(shapes):
            old = "* %s this script has not been executed on Stata.\n* %s %s.\nassert 1 == 1\n" % (tok, lead, field)
            p = _write(tmp, "req%d.do" % i, old)
            c = _counts(p, tree)
            assert c["version_field_requirement"] == 1 and c["version_field_narrative"] == 0, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and len(rf) == 1 and rf[0][0] == "version_field_requirement" and "execution record's `Original:` line" in rf[0][2], (field, rf)
            assert text == old, field
        old = "%% %s this script has not been executed on MATLAB / GNU Octave.\n%% %s MATLAB R2021a; requires the Statistics Toolbox.\nassert(1 == 1);\n" % (tok, lead)
        p = _write(tmp, "req_m.m", old)
        assert _counts(p, tree)["version_field_requirement"] == 1
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and rf[0][0] == "version_field_requirement", rf
        # the prose form alike, on the parenthetical separator
        p = _write(tmp, "req_prose.do", _prose("*", "verify.do", "no Stata run here. We believe it verifies on genuine "
                                                "Stata 15 (requires estout)."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and "requirement" in rf[0][2], rf
        # controls: deposit-fact clauses settle
        for i, (field, want) in enumerate((("MATLAB (any modern version; the deposit is MATLAB/Octave with no version pin)", "MATLAB"),
                                           ("Stata 14 or later (this do-file needs only exact-rational arithmetic)", "Stata 14 or later"),
                                           ("Stata 15 or higher (the package README says \"using Stata (Version 15 or higher)\")", "Stata 15 or higher"))):
            mark, eng = ("%", "MATLAB / GNU Octave") if field.startswith("MATLAB") else ("*", "Stata")
            p = _write(tmp, "ctl%d.%s" % (i, "m" if mark == "%" else "do"),
                       "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark))
            c = _counts(p, tree)
            assert c["version_field_requirement"] == 0 and c["version_field_narrative"] == 1, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.split("\n")[1] == "%s %s %s." % (mark, lead, want), (field, rf, text[:140])


def test_wrap_join_bounded_never_deletes_an_unrelated_line():
    """The wrapped-field join reads only lines that continue the version line's parenthetical --
    it stops at a code line, a blank line, another header field in any case (`Case:`, `Claims:`,
    `Run`, `aea:` ...) or the wrap bound, and when the parenthetical has not closed by then it
    refuses (`does not close`) and deletes nothing: the unrelated lines under an unbalanced `(`
    are never swallowed, never deleted on rewrite, and never drive the classification (a
    following `ledger` line does not refuse the field for `ledger`). A real two- or three-line
    wrap still settles; five continuation lines is past the bound and refuses."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        bad = ("* %s this script has not been executed on Stata.\n* %s Stata 17 (MP.\n* Case: a synthetic one.\n"
               "* Claims: none booked.\n* pins the values the ledger carries.\nassert 1 == 1\n" % (tok, lead))
        p = _write(tmp, "unbalanced.do", bad)
        res = vs.check_scaffold(p, [], tree=tree)
        hit = res["hits"]["version_field_narrative"]
        assert len(hit) == 1 and hit[0][0] == 2 and "does not close" in hit[0][1] and "ledger" not in hit[0][1], hit
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and "does not close" in rf[0][2], (rw, rf)
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        with open(p, encoding="utf-8") as fh:
            after = fh.read()
        assert r.returncode == 2 and after == bad, (r.returncode, r.stdout[-300:])
        # an unbalanced `(` right before a code line, and one before a `Run from` line: the same
        for fname, old in (("code.do", "* %s this script has not been executed on Stata.\n* %s Stata 17 (MP.\nassert 1 == 1\n" % (tok, lead)),
                           ("run.do", "* %s this script has not been executed on Stata.\n* %s Stata 17 (MP.\n" % (tok, lead) + ROOT_DO + "assert 1 == 1\n")):
            p = _write(tmp, fname, old)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and len(rf) == 1 and "does not close" in rf[0][2] and text == old, (fname, rw, rf)
        # a real wrap settles: two lines, three lines; five continuation lines is past the bound
        two = ("* %s this script has not been executed on Stata.\n* %s Stata 14 (the version the deposit's README\n"
               "* declares for its do-files).\n* Case: a synthetic one.\nassert 1 == 1\n" % (tok, lead))
        p = _write(tmp, "two.do", two)
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text == "* %s this script has not been executed on Stata.\n* %s Stata 14.\n* Case: a synthetic one.\nassert 1 == 1\n" % (tok, lead), (rf, text)
        three = ("* %s this script has not been executed on Stata.\n* %s Stata 14 (the version the deposit's README\n"
                 "* declares for its do-files, which the package\n* ships alongside the data).\n* Case: a synthetic one.\nassert 1 == 1\n" % (tok, lead))
        p = _write(tmp, "three.do", three)
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1:3] == ["* %s Stata 14." % lead, "* Case: a synthetic one."], (rf, text)
        six = ("* %s this script has not been executed on Stata.\n* %s Stata 14 (a\n* b\n* c\n* d\n* e\n* f).\nassert 1 == 1\n" % (tok, lead))
        p = _write(tmp, "six.do", six)
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and "does not close" in rf[0][2] and text == six, (rw, rf)


def test_blank_line_inside_a_wrapped_parenthetical_refuses():
    """A blank comment line inside a wrapped parenthetical ends the join and, the parenthetical
    still open, the field is refused -- nothing settled, nothing orphaned (no `*   and the package
    requires it).` fragment is left behind for `check` to call clean); the refusal names the
    blank line. The same wrap without the blank line is a real continuation and settles."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        old = ("* %s this script has not been executed on Stata.\n* %s Stata 14 (the deposit's README names 14\n*\n"
               "*   and the package requires it).\nassert 1 == 1\n" % (tok, lead))
        p = _write(tmp, "blank.do", old)
        res = vs.check_scaffold(p, [], tree=tree)
        hit = res["hits"]["version_field_narrative"]
        assert len(hit) == 1 and "does not close before a blank line" in hit[0][1], hit
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and "before a blank line" in rf[0][2] and text == old, (rw, rf)
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        with open(p, encoding="utf-8") as fh:
            after = fh.read()
        assert r.returncode == 2 and after == old and "and the package requires it" in after, (r.returncode, r.stdout[-300:])
        # the same wrap without the blank line is a real continuation and settles
        good = old.replace("*\n*   and", "*   and")
        p = _write(tmp, "nonblank.do", good)
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text == "* %s this script has not been executed on Stata.\n* %s Stata 14.\nassert 1 == 1\n" % (tok, lead), (rf, text)


def test_editions_bare_engine_and_requirement_readings():
    """Three readings of the version line (WORKFLOW.md 4): (i) a bare engine name is compliant
    when nothing pins a version; (ii) a package requirement is a refusal and the message sends
    it to the execution record's `Original:` line; (iii) an edition token is part of the version and
    stays, written without parentheses -- `Stata 17 (MP)` settles to `Stata 17 MP` as a
    punctuation rewrite (`version_field_edition`), NOT a `version_field_narrative` hit and never
    to a bare `Stata 17`; `Stata 18 SE`, `Stata/MP 17` and `Stata 18 BE` are untouched; the pin
    keeps the edition (`Stata 17 (MP)` + `version 16` -> `Stata 16 MP`); an edition ahead of a
    real parenthetical is still the parenthetical's class, the edition kept out of it (`Stata 17
    (MP) (the package README names it)` -> `Stata 17 MP`)."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        # (i) the bare engine name
        p = _write(tmp, "bare.m", "%% %s this script has not been executed on MATLAB / GNU Octave.\n%% %s MATLAB.\nassert(1 == 1);\n" % (tok, lead))
        c = _counts(p, tree)
        assert c["version_field_narrative"] == 0 and c["version_field_requirement"] == 0 and c["header_engine_mismatch"] == 0, c
        # (ii) the requirement message names the execution record's `Original:` line
        p = _write(tmp, "req.do", "* %s this script has not been executed on Stata.\n* %s Stata 14 or later with reghdfe.\nassert 1 == 1\n" % (tok, lead))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and rf[0][0] == "version_field_requirement" and "execution record's `Original:` line" in rf[0][2] and "WORKFLOW.md 4" in rf[0][2], rf
        # (iii) editions
        old = "* %s this script has not been executed on Stata.\n* %s Stata 17 (MP).\nassert 1 == 1\n" % (tok, lead)
        p = _write(tmp, "ed_paren.do", old)
        c = _counts(p, tree)
        assert c["version_field_narrative"] == 0 and c["version_field_requirement"] == 0, c
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and [r[0] for r in rw] == ["version_field_edition"], (rw, rf)
        assert text == "* %s this script has not been executed on Stata.\n* %s Stata 17 MP.\nassert 1 == 1\n" % (tok, lead), text
        q = _write(tmp, "ed_fixed.do", text)
        assert _counts(q, tree)["version_field_narrative"] == 0 and vs.fix_scaffold(q, tree)[0] == text
        for fname, field in (("ed_se.do", "Stata 18 SE"), ("ed_slash.do", "Stata/MP 17"), ("ed_be.do", "Stata 18 BE")):
            old = "* %s this script has not been executed on Stata.\n* %s %s.\nassert 1 == 1\n" % (tok, lead, field)
            p = _write(tmp, fname, old)
            c = _counts(p, tree)
            assert c["version_field_narrative"] == 0 and c["version_field_requirement"] == 0, (fname, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and not rf and text == old, fname
        p = _write(tmp, "ed_pin.do", "* %s this script has not been executed on Stata.\n* %s Stata 17 (MP).\nversion 16\nassert 1 == 1\n" % (tok, lead))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 16 MP." % lead, (rf, text[:120])
        p = _write(tmp, "ed_prose.do", _prose("*", "verify.do", "no Stata run here. We believe it verifies on genuine Stata 17 (MP)."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 17 MP." % lead, (rf, text[:120])
        # an edition inside a real parenthetical is still the parenthetical's class, the edition kept out of it
        p = _write(tmp, "ed_mixed.do", "* %s this script has not been executed on Stata.\n* %s Stata 17 (MP) (the package README names it).\nassert 1 == 1\n" % (tok, lead))
        c = _counts(p, tree)
        assert c["version_field_narrative"] == 1, c
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 17 MP." % lead, (rf, text[:120])


def test_run_claim_vocabulary_adverb_tolerant():
    """The run-claim vocabulary tolerates an adverb between the auxiliary and `run` and covers the
    gerund and provenance forms -- `were originally run`, `has been successfully run`, `running
    it under 17 reproduces`, `verified on a second machine`, `the transcript is in logs/`,
    `code was last run with version 18` all refuse (`run claim or provenance`); a deposit-fact
    clause (`any Stata 14+ runs this file`, `the do-files are Stata-11-era`) still settles."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        for i, field in enumerate(("Stata 10 or later (the regressions were originally run in Stata 9.2)",
                                   "Stata 16 (the package README: the code has been successfully run under 16)",
                                   "Stata 17 (running it under 17 reproduces the tables)",
                                   "Stata 15 (verified on a second machine)",
                                   "Stata 15 (the transcript is in logs/)",
                                   "Stata 18 (the package README: 'code was last run with version 18')")):
            old = "* %s this script has not been executed on Stata.\n* %s %s.\nassert 1 == 1\n" % (tok, lead, field)
            p = _write(tmp, "rc%d.do" % i, old)
            c = _counts(p, tree)
            assert c["version_field_narrative"] == 1, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and len(rf) == 1 and "run claim or provenance" in rf[0][2] and text == old, (field, rw, rf)
        for i, (field, want) in enumerate((("Stata (the deposit is a Stata package; any Stata 14+ runs this file)", "Stata"),
                                           ("Stata (the do-files are Stata-11-era; no version is pinned)", "Stata"))):
            p = _write(tmp, "df%d.do" % i, "* %s this script has not been executed on Stata.\n* %s %s.\nassert 1 == 1\n" % (tok, lead, field))
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.split("\n")[1] == "* %s %s." % (lead, want), (field, rf, text[:120])


def test_compiler_under_an_unparseable_line_1_refuses():
    """A compiler named on the version line under a line 1 the tool cannot read an engine from
    (`NOT-EXECUTED: this script has not been executed here.`) is refused (`line 1 names no
    engine`) -- the field is never left as `gcc` and called settled. Under a readable line 1 the
    compiler settles (`gcc 13` -> `C gcc 13`, bare `gcc` -> `C`), and the prose form on an
    extension the tool maps takes the extension's engine (`gfortran` on a .f90 -> `Fortran`)."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        for i, field in enumerate(("gcc", "gcc 13 (any C99 compiler)")):
            old = "// %s this script has not been executed here.\n// %s %s.\nint main(void) { return 0; }\n" % (tok, lead, field)
            p = _write(tmp, "unparse%d.c" % i, old)
            c = _counts(p, tree)
            assert c["version_field_narrative"] == 1, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and len(rf) == 1 and "line 1 names no engine" in rf[0][2] and text == old, (field, rw, rf)
        p = _write(tmp, "parse.c", "// %s this script has not been executed on C.\n// %s gcc 13 (any C99 compiler).\nint main(void) { return 0; }\n" % (tok, lead))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "// %s C gcc 13." % lead, (rf, text[:120])
        # the prose form on an extension the tool maps takes the extension's engine: still settled
        p = _write(tmp, "prose.f90", _prose("!", "verify.f90", "no Fortran compiler run performed here. We believe it verifies "
                                            "on genuine gfortran (the package pins no compiler release)."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "! %s Fortran." % lead, (rf, text[:120])


def test_fix_summary_out_field_on_a_refused_run():
    """VERIFY-FIX-SUMMARY prints `out=refused` on a run that refused, never `out=<path>` when
    nothing was written -- also when one file carries a rewrite AND a refusal. A dry run says
    `out=dry-run`, a clean file `out=unchanged`, a written file its path."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        p = _write(tmp, "refused.do", "* %s this script has not been executed on Stata.\n* %s Stata 14 or later with reghdfe.\nassert 1 == 1\n" % (tok, lead))
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        summary = [l for l in r.stdout.splitlines() if l.startswith("VERIFY-FIX-SUMMARY")]
        assert r.returncode == 2 and summary and "out=refused" in summary[-1] and p not in summary[-1], (r.returncode, summary)
        # a rewrite AND a refusal in one file: nothing is written, so the summary says out=refused, never out=<path>
        both = ("* %s this script has not been executed on Stata.\n* %s Stata 14 or later with reghdfe.\n"
                "assert round(x, 0.01) == 1.23\n" % (tok, lead))      # a Stata rounding unit: the R2 rewrite applies
        p = _write(tmp, "both.do", both)
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        summary = [l for l in r.stdout.splitlines() if l.startswith("VERIFY-FIX-SUMMARY")]
        with open(p, encoding="utf-8") as fh:
            after = fh.read()
        assert r.returncode == 2 and after == both and "VERIFY-FIX exact_double_eq" in r.stdout, (r.returncode, r.stdout[-300:])
        assert "out=refused" in summary[-1] and p not in summary[-1], summary
        p = _write(tmp, "clean.do", "* %s this script has not been executed on Stata.\n* %s Stata 16.\nassert 1 == 1\n" % (tok, lead))
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        assert r.returncode == 0 and "out=unchanged" in r.stdout, r.stdout[-200:]
        p = _write(tmp, "settle.do", "* %s this script has not been executed on Stata.\n* %s Stata 16 (the README names it).\nassert 1 == 1\n" % (tok, lead))
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree", "--dry-run"],
                           capture_output=True, text=True)
        assert r.returncode == 0 and "out=dry-run" in r.stdout, r.stdout[-200:]
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        assert r.returncode == 0 and "out=%s" % p in r.stdout, r.stdout[-200:]


def test_platform_clause_is_no_requirement():
    """A platform or environment clause is not a package -- `R 4.1.0 (running under macOS)` and
    `Stata 17 (running on Windows)` settle to the bare version instead of being refused as
    `version_field_requirement`; so do `with Windows 11`, `using macOS 14`, `headless`, `64-bit`,
    `Unicode-capable`. A real requirement (`running Dynare`, `with reghdfe`, `requires estout`) is
    still refused."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        for i, (mark, eng, field, want) in enumerate((
                ("#", "R", "R 4.1.0 (running under macOS)", "R 4.1.0"),
                ("*", "Stata", "Stata 17 (running on Windows)", "Stata 17"),
                ("*", "Stata", "Stata 17 (with Windows 11; the package README names it)", "Stata 17"),
                ("%", "MATLAB / GNU Octave", "MATLAB R2022a (headless, 64-bit Linux; using macOS 14 for the figures)", "MATLAB R2022a"),
                ("*", "Stata", "Stata (any modern Unicode-capable version, 14 or later, for the Greek-letter variable names)", "Stata"))):
            ext = {"#": "R", "*": "do", "%": "m"}[mark]
            old = "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark)
            p = _write(tmp, "plat%d.%s" % (i, ext), old)
            c = _counts(p, tree)
            assert c["version_field_requirement"] == 0 and c["version_field_narrative"] == 1, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.split("\n")[1] == "%s %s %s." % (mark, lead, want), (field, rf, text[:140])
        for i, field in enumerate(("MATLAB running Dynare", "Stata 14 or later with reghdfe", "Stata 15 (requires estout)")):
            mark, eng, ext = ("%", "MATLAB / GNU Octave", "m") if field.startswith("MATLAB") else ("*", "Stata", "do")
            p = _write(tmp, "req%d.%s" % (i, ext), "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark))
            assert _counts(p, tree)["version_field_requirement"] == 1, field


def test_edition_class_makes_check_a_fixed_point_of_fix():
    """`version_field_edition` is a `check` class as well as a `fix` rewrite, so a file that passes `check`
    is a fixed point of `fix` -- `check` reports `Stata 17 (MP)` (never compliant under `check` while `fix`
    rewrites it), `fix` writes `Stata 17 MP`, and `check` on the result is clean. The class is not
    `version_field_narrative`; the invariant is check clean <=> fix is a no-op."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        old = "* %s this script has not been executed on Stata.\n* %s Stata 17 (MP).\nassert 1 == 1\n" % (tok, lead)
        p = _write(tmp, "ed.do", old)
        res = vs.check_scaffold(p, [], tree=tree)
        c = res["counts"]
        assert c["version_field_edition"] == 1 and c["version_field_narrative"] == 0 and c["verdict"] == "VIOLATES", c
        assert res["hits"]["version_field_edition"][0][0] == 2 and "Stata 17 MP" in res["hits"]["version_field_edition"][0][1]
        r = subprocess.run([sys.executable, TOOL, "check", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        assert r.returncode == 1 and "class=version_field_edition" in r.stdout and "version_field_edition=1" in r.stdout, r.stdout[-300:]
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and [x[0] for x in rw] == ["version_field_edition"], (rw, rf)
        q = _write(tmp, "ed_fixed.do", text)
        c2 = _counts(q, tree)
        assert c2["version_field_edition"] == 0 and c2["version_field_narrative"] == 0, c2
        assert vs.fix_scaffold(q, tree)[0] == text
        # the fixed-point property, stated as the invariant: check clean  <=>  fix is a no-op
        for fname, body in (("clean.do", "* %s this script has not been executed on Stata.\n* %s Stata 17 MP.\nassert 1 == 1\n" % (tok, lead)),
                            ("paren.do", "* %s this script has not been executed on Stata.\n* %s Stata 17 (MP).\nassert 1 == 1\n" % (tok, lead)),
                            ("narr.do", "* %s this script has not been executed on Stata.\n* %s Stata 17 (the README names it).\nassert 1 == 1\n" % (tok, lead))):
            p = _write(tmp, fname, body)
            cc = _counts(p, tree)
            header_clean = not (cc["version_field_edition"] or cc["version_field_narrative"] or cc["version_field_requirement"] or cc["header_engine_mismatch"] or cc["stale_header"])
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert header_clean == (not rw and not rf), (fname, cc, rw, rf)


def test_fix_summary_columns_sum_to_rewrites():
    """VERIFY-FIX-SUMMARY carries one column per rewrite class, so the class columns
    sum to `rewrites=`: on a file with an exact-double rewrite and an edition rewrite the columns
    `exact_double_eq=1` and `version_field_edition=1` are both present and the sum holds; on the
    prose form the one stale_header rewrite is the one column and `rewrites=1`."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        p = _write(tmp, "two.do", "* %s this script has not been executed on Stata.\n* %s Stata 17 (MP).\n"
                                  "assert round(x, 0.01) == 1.23\n" % (tok, lead))
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree", "--dry-run"],
                           capture_output=True, text=True)
        summary = [l for l in r.stdout.splitlines() if l.startswith("VERIFY-FIX-SUMMARY")][-1]
        cols = dict(kv.split("=", 1) for kv in summary.split()[1:] if "=" in kv)
        classes = ("unshipped_receipt", "exact_double_eq", "stale_header", "version_field_narrative",
                   "version_field_edition", "version_field_requirement", "header_engine_mismatch",
                   "version_field_two_engines", "assert_before_display")
        assert r.returncode == 0 and all(c in cols for c in classes), (r.returncode, summary)
        assert int(cols["rewrites"]) == sum(int(cols[c]) for c in classes), summary
        assert cols["exact_double_eq"] == "1" and cols["version_field_edition"] == "1", summary
        # the prose form: a stale_header rewrite is the one column
        p = _write(tmp, "prose.do", _prose("*", "verify.do", "no Stata run here. We believe it verifies on genuine Stata 16."))
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree", "--dry-run"],
                           capture_output=True, text=True)
        summary = [l for l in r.stdout.splitlines() if l.startswith("VERIFY-FIX-SUMMARY")][-1]
        cols = dict(kv.split("=", 1) for kv in summary.split()[1:] if "=" in kv)
        assert int(cols["rewrites"]) == 1 == sum(int(cols[c]) for c in classes) and cols["stale_header"] == "1", summary


def test_version_line_rule_cites_section_4_and_the_original_line():
    """The version-line rule's home is WORKFLOW.md section 4, and a package requirement's home is
    the execution record's `Original:` line: the refusal `fix` gives a welded requirement names both; the
    tool's own statement of the rule (the comment opening `# the version line (WORKFLOW.md 4)`)
    states the rule on content -- provenance, run claim and source out, edition tokens kept,
    requirements sent to the execution record; and the package README states the rule with the same
    citation."""
    with tempfile.TemporaryDirectory() as tmp:
        tree = vs.CaseTree.from_case_dir(_case_tree(tmp))
        p = _write(tmp, "req.do", "* %s this script has not been executed on Stata.\n* %s Stata 14 or later with reghdfe.\n"
                   "assert 1 == 1\n" % (vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD))
        _t, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and len(rf) == 1 and rf[0][0] == "version_field_requirement", (rw, rf)
        assert "execution record's `Original:` line" in rf[0][2] and "(WORKFLOW.md 4)" in rf[0][2], rf[0][2]
    with open(TOOL, encoding="utf-8") as fh:
        tool = fh.read()
    rule = [l for l in tool.split("\n") if l.startswith("# the version line (WORKFLOW.md 4)")]
    assert len(rule) == 1, rule
    stmt = tool[tool.index(rule[0]):tool.index(rule[0]) + 700].replace("\n# ", " ")   # the comment's own wrap
    assert "provenance" in stmt and "edition token" in stmt and "execution record's `Original:` line" in stmt, stmt[:300]
    readme = os.path.normpath(os.path.join(HERE, "..", "README.md"))
    if os.path.isfile(readme):
        with open(readme, encoding="utf-8") as fh:
            text = fh.read()
        assert re.search(r"an engine name\s+and version only \(WORKFLOW\.md 4\)", text) and "execution record's `Original:` line" in text


def test_matlab_update_level_is_part_of_the_version():
    """A MATLAB update level is a version detail, kept like an edition token -- `MATLAB R2021a
    (R2021a Update 3)` settles to `MATLAB R2021a Update 3` as a `version_field_edition` rewrite
    (never dropped as narrative, which would write `MATLAB R2021a`); `MATLAB R2021a (Update 3)`
    alike; `MATLAB R2021a Update 3` is clean; an update level inside a real parenthetical keeps the
    parenthetical's class, and the prose form settles to `MATLAB R2021a Update 3` too."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        for i, field in enumerate(("MATLAB R2021a (R2021a Update 3)", "MATLAB R2021a (Update 3)")):
            old = "%% %s this script has not been executed on MATLAB / GNU Octave.\n%% %s %s.\nassert(1 == 1);\n" % (tok, lead, field)
            p = _write(tmp, "upd%d.m" % i, old)
            c = _counts(p, tree)
            assert c["version_field_edition"] == 1 and c["version_field_narrative"] == 0, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and [x[0] for x in rw] == ["version_field_edition"], (field, rw, rf)
            assert text.split("\n")[1] == "%% %s MATLAB R2021a Update 3." % lead, (field, text[:120])
            q = _write(tmp, "upd%d_fixed.m" % i, text)
            assert _counts(q, tree)["version_field_edition"] == 0 and vs.fix_scaffold(q, tree)[0] == text
        p = _write(tmp, "clean.m", "%% %s this script has not been executed on MATLAB / GNU Octave.\n%% %s MATLAB R2021a Update 3.\nassert(1 == 1);\n" % (tok, lead))
        c = _counts(p, tree)
        assert c["version_field_edition"] == 0 and c["version_field_narrative"] == 0 and c["header_engine_mismatch"] == 0, c
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and not rf
        p = _write(tmp, "mixed.m", "%% %s this script has not been executed on MATLAB / GNU Octave.\n%% %s MATLAB R2021a (R2021a Update 3; the README names it).\nassert(1 == 1);\n" % (tok, lead))
        c = _counts(p, tree)
        assert c["version_field_narrative"] == 1 and c["version_field_edition"] == 0, c
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "%% %s MATLAB R2021a." % lead, (rf, text[:120])
        p = _write(tmp, "prose.m", _prose("%", "verify.m", "no MATLAB run here. We believe it verifies on genuine MATLAB R2021a (R2021a Update 3)."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "%% %s MATLAB R2021a Update 3." % lead, (rf, text[:120])


def test_version_prefix_command_is_no_pin():
    """A Stata `version N:` PREFIX command runs one command under that version's semantics and says
    nothing about the script's requirement: read as a pin, `version 8: reg ...` under a header
    stating `Stata 11 or later; the Table 5 IV command runs under version 8 control (...)` would
    settle to `Stata 8`, understating the requirement by three major versions. Only the statement
    form (`version N`, optionally `, user`, alone on its line) is a pin; a prefix command is
    neither a pin nor a floor, and the header settles to `Stata 11 or later`."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        assert vs._stata_version_pin([("version 16", 1)]) == "16"
        assert vs._stata_version_pin([("version 14.2, user", 1)]) == "14.2"
        assert vs._stata_version_pin([("version 8: reg y x", 1)]) is None
        assert vs._stata_version_pin([("version 8: reg y x", 1), ("version 12", 2)]) == "12"
        old = ("* %s this script has not been executed on Stata.\n* %s Stata 11 or later; the Table 5 IV command runs "
               "under version 8 control (the deposit's do-files set no version).\nassert 1 == 1\n"
               "version 8: reg y x\n" % (tok, lead))
        p = _write(tmp, "prefix.do", old)
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 11 or later." % lead, (rf, text[:160])
        p = _write(tmp, "stmt.do", old.replace("version 8: reg y x\n", "version 12\n"))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 12." % lead, (rf, text[:160])
        p = _write(tmp, "prose_prefix.do", _prose("*", "verify.do", "no Stata run here. We believe it verifies on genuine "
                                                  "Stata 11 or later.").replace("x = 1\n", "version 8: reg y x\n"))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 11 or later." % lead, (rf, text[:160])


def test_non_package_clauses_are_no_requirement():
    """Data, built-ins, options and compilers are not packages -- `with the rebuilt sample`, `with
    aweight/sureg conventions`, `ivregress with the small option`, `built with g++` settle; the
    article after the verb is a stop in its own right and the object is read whole before its tail
    is judged. A real package (`with reghdfe installed`, `with reghdfe/ftools installed`, `with
    haven + fixest`, `needs ivreg2 from SSC`) is refused (class `version_field_requirement`)."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        for i, (mark, eng, field, want) in enumerate((
                ("*", "Stata", "Stata 14 (with the rebuilt sample)", "Stata 14"),
                ("*", "Stata", "Stata 12 (the archive is Stata-11-era with aweight/sureg conventions)", "Stata 12"),
                ("*", "Stata", "Stata 11 or later (ivregress with the small option needs 10+)", "Stata 11 or later"),
                ("//", "C", "C (built with g++)", "C"))):
            ext = {"*": "do", "//": "c"}[mark]
            old = "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark)
            p = _write(tmp, "np%d.%s" % (i, ext), old)
            c = _counts(p, tree)
            assert c["version_field_requirement"] == 0 and c["version_field_narrative"] == 1, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.split("\n")[1] == "%s %s %s." % (mark, lead, want), (field, rf, text[:140])
        for i, field in enumerate(("Stata (any modern version with reghdfe installed)", "Stata (any modern version with reghdfe/ftools installed)",
                                   "R 4.1 (any modern R with haven + fixest)", "Stata (Table 5 needs ivreg2 from SSC)")):
            mark, eng, ext = ("#", "R", "R") if field.startswith("R ") else ("*", "Stata", "do")
            p = _write(tmp, "pk%d.%s" % (i, ext), "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark))
            assert _counts(p, tree)["version_field_requirement"] == 1, field


def test_ampl_in_the_vocabulary_and_run_maps_to_it():
    """AMPL is an engine word and `.run`, AMPL's command-script extension, maps to it. The prose
    form on a `.run` settles to `on AMPL.`; a written `on AMPL.` header with an `AMPL (...)` field
    settles and agrees; a clause naming another vocabulary engine on a `.run` wins over the
    extension."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        assert vs._engine_word("no AMPL run performed here") == "AMPL"
        p = _write(tmp, "verify.run", _prose("#", "verify.run", "no AMPL run performed here. We believe it "
                                             "verifies on genuine AMPL (the deposit's optimization layer is AMPL/Knitro; no AMPL "
                                             "version is pinned in the package README)."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[:2] == ["# %s this script has not been executed on AMPL." % tok, "# %s AMPL." % lead], (rf, text[:160])
        p = _write(tmp, "ext.run", _prose("#", "verify.run", "no run was performed."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.startswith("# %s this script has not been executed on AMPL.\n" % tok), (rf, text[:80])
        old = "# %s this script has not been executed on AMPL.\n# %s AMPL (the deposit's optimization layer is AMPL/Knitro).\nparam a := 1;\n" % (tok, lead)
        p = _write(tmp, "written.run", old)
        c = _counts(p, tree)
        assert c["header_engine_mismatch"] == 0 and c["version_field_narrative"] == 1, c
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "# %s AMPL." % lead, (rf, text[:120])
        p = _write(tmp, "other.run", _prose("#", "verify.run", "no Python runtime run performed here. We believe it verifies on genuine Python 3."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.startswith("# %s this script has not been executed on python3.\n" % tok), (rf, text[:80])


def test_two_engine_line_settles_to_the_slash_form():
    """The two-engine version line (WORKFLOW.md 4): a script that needs two engines names both on
    the version line, the engine that runs it first, separated by a slash -- `<engine> <version> /
    <engine> <version>`, minimum tokens. `fix` writes it from any separator and KEEPS each clause's
    version as written, floor included (`MATLAB 7.0 or above, GNU Octave 3.0 or above` -> `MATLAB
    7.0 or above / GNU Octave 3.0 or above`; a floor is the evidence the field carries, and the
    single-engine path keeps it too); `check` reports a two-engine line outside that form as
    `version_field_two_engines` (a rewrite), a line already in the form as clean, and a first
    engine that is not the engine line 1 names as `header_engine_mismatch` (never reordered)."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        for i, (mark, eng, field, want, ext) in enumerate((
                ("%", "MATLAB", "MATLAB 7.0 or above, GNU Octave 3.0 or above", "MATLAB 7.0 or above / GNU Octave 3.0 or above", "m"),
                ("%", "MATLAB / GNU Octave", "MATLAB 7.0; GNU Octave 3.0", "MATLAB 7.0 / GNU Octave 3.0", "m"),
                ("*", "Stata", "Stata 14; R 4.x", "Stata 14 / R 4.x", "do"),
                ("*", "Stata", "Stata 14 or later; R 4.x", "Stata 14 or later / R 4.x", "do"),
                ("%", "MATLAB", "MATLAB R2021a or GNU Octave 8", "MATLAB R2021a / GNU Octave 8", "m"))):
            old = "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark)
            p = _write(tmp, "two%d.%s" % (i, ext), old)
            c = _counts(p, tree)
            assert c["version_field_two_engines"] == 1 and c["version_field_narrative"] == 0 and c["header_engine_mismatch"] == 0, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and [x[0] for x in rw] == ["version_field_two_engines"], (field, rw, rf)
            assert text.split("\n")[1] == "%s %s %s." % (mark, lead, want), (field, text[:140])
            q = _write(tmp, "two%d_fixed.%s" % (i, ext), text)
            cq = _counts(q, tree)
            assert cq["version_field_two_engines"] == 0 and cq["header_engine_mismatch"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (field, cq)
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree", "--dry-run"],
                           capture_output=True, text=True)
        assert r.returncode == 0 and "VERIFY-FIX version_field_two_engines" in r.stdout and "version_field_two_engines=1" in r.stdout, r.stdout[-300:]
        # the slash form is clean; a first engine that is not line 1's is a mismatch, not a reorder
        for form in ("MATLAB 7.0 / GNU Octave 3.0", "MATLAB 7.0+ / GNU Octave 3.0+", "MATLAB 7.0 or above / GNU Octave 3.0 or above"):
            p = _write(tmp, "slash.m", "%% %s this script has not been executed on MATLAB.\n%% %s %s.\nx = 1;\n" % (tok, lead, form))
            c = _counts(p, tree)
            assert c["version_field_two_engines"] == 0 and c["header_engine_mismatch"] == 0, (form, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and not rf, (form, rw, rf)
        # single-engine floor fields are untouched by the two-engine settle
        for eng1, floor in (("Stata", "Stata 14 or later"), ("Stata", "Stata 13.1+"), ("Stata", "Stata 10 or higher"),
                            ("Stata", "Stata 9 and later"), ("R", "R 4.0.3 or later"), ("MATLAB / GNU Octave", "MATLAB R2013a or later")):
            mark, ext = ("#", "R") if eng1 == "R" else (("%", "m") if eng1.startswith("MATLAB") else ("*", "do"))
            p = _write(tmp, "floor.%s" % ext, "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng1, mark, lead, floor, mark))
            c = _counts(p, tree)
            assert c["version_field_two_engines"] == 0 and c["version_field_narrative"] == 0, (floor, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and not rf, (floor, rw, rf)
        p = _write(tmp, "slash.m", "%% %s this script has not been executed on MATLAB.\n%% %s MATLAB 7.0 / GNU Octave 3.0.\nx = 1;\n" % (tok, lead))
        c = _counts(p, tree)
        assert c["version_field_two_engines"] == 0 and c["header_engine_mismatch"] == 0, c
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rw and not rf
        p = _write(tmp, "swapped.m", "%% %s this script has not been executed on MATLAB.\n%% %s GNU Octave 3.0 or above, MATLAB 7.0 or above.\nx = 1;\n" % (tok, lead))
        c = _counts(p, tree)
        assert c["header_engine_mismatch"] == 1, c
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert any(x[0] == "header_engine_mismatch" for x in rf), rf
        # the prose form settles to the slash form too
        p = _write(tmp, "prose.m", _prose("%", "verify.m", "no MATLAB run here. We believe it verifies on genuine MATLAB 7.0 "
                                          "or above, GNU Octave 3.0 or above."))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "%% %s MATLAB 7.0 or above / GNU Octave 3.0 or above." % lead, (rf, text[:160])
        # not this class: the second engine inside a parenthetical, a single engine, a range (the bare
        # distinct pair IS this class: see test_one_engine_at_two_versions_is_not_two_engines)
        for i, (mark, eng, field, want, ext) in enumerate((
                ("%", "MATLAB / GNU Octave", "MATLAB (version 7.0 or above per the package README, which also allows Octave 3.0+)", "MATLAB", "m"),
                ("%", "MATLAB / GNU Octave", "MATLAB R2021a", "MATLAB R2021a", "m"),
                ("#", "R", "R 3.x/4.x", "R 3.x/4.x", "R"))):
            p = _write(tmp, "not%d.%s" % (i, ext), "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark))
            c = _counts(p, tree)
            assert c["version_field_two_engines"] == 0, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.split("\n")[1] == "%s %s %s." % (mark, lead, want), (field, rf, text[:120])


def _c10_fixture(engine, tok, lead):
    """A hand-written script per engine: one assertion over a realized value with no display
    (built by concatenation: the MATLAB and Stata run-from lines carry their own % and `)."""
    return {
        "stata": ("verify.do", "* " + tok + " this script has not been executed on Stata.\n* " + lead + " Stata 16.\n" + ROOT_DO
                  + "use data, clear\nreg y x\nscalar got = _b[x]\nassert abs(scalar(got) - 0.243) < 1e-3\n",
                  "display %21.17g scalar(got)   // VERIFY-VALUE scalar(got)"),
        "matlab": ("verify.m", "% " + tok + " this script has not been executed on MATLAB / GNU Octave.\n% " + lead + " MATLAB R2022a.\n" + ORIG_M
                   + "got = mean(x);\nassert(abs(got - 0.243) < 1e-3, 'cell 1');\n",
                   "fprintf('%.17g\\n', got);   % VERIFY-VALUE got"),
        "r": ("verify.R", "# " + tok + " this script has not been executed on R.\n# " + lead + " R 4.3.\n" + ROOT_R
              + "got <- mean(x)\nstopifnot(abs(got - 0.243) < 1e-3)\n",
              "cat(sprintf('%.17g\\n', got))   # VERIFY-VALUE got"),
        "python": ("verify.py", "#!/usr/bin/env python3\n# " + tok + " this script has not been executed on python3.\n# " + lead + " Python 3.11.\n" + ROOT_PY
                   + "got = sum(x) / len(x)\nassert abs(got - 0.243) < 1e-3, 'cell 1'\n",
                   "print(repr(got))   # VERIFY-VALUE got"),
    }[engine]


def _c10_probe(engine, gen_display, refuse_form):
    """C10 in one engine: `gen` displays every cell's realized value on its own line before the
    VERIFY-CELL verdict and before any hard-fail; `check` reports an undisplayed assertion as
    `assert_before_display`; `fix` inserts the display in the engine's idiom ahead of it (a
    plain identifier or the assertion's own left-hand side), the result clean and a fixed point;
    an assertion with no comparison is refused, byte-identical."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        fname, old, want_disp = _c10_fixture(engine, tok, lead)
        p = _write(tmp, fname, old)
        res = vs.check_scaffold(p, [], tree=tree)
        assert res["counts"]["assert_before_display"] == 1, res["counts"]
        ln = res["hits"]["assert_before_display"][0][0]
        assert "no display of its realized value" in res["hits"]["assert_before_display"][0][1]
        r = subprocess.run([sys.executable, TOOL, "check", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        assert r.returncode == 1 and "class=assert_before_display" in r.stdout and "assert_before_display=1" in r.stdout, r.stdout[-300:]
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and [x[0] for x in rw] == ["assert_before_display"], (rw, rf)
        new = text.split("\n")
        assert new[ln - 1] == want_disp and new[ln] == old.split("\n")[ln - 1], (new[ln - 1], new[ln])
        assert new[:ln - 1] == old.split("\n")[:ln - 1] and new[ln + 1:] == old.split("\n")[ln:]
        q = _write(tmp, "fixed_" + fname, text)
        assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text
        # an assertion with no comparison is refused, byte-identical
        p = _write(tmp, "refuse_" + fname, old.replace(old.split("\n")[ln - 1], refuse_form))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not [x for x in rw if x[0] == "assert_before_display"] and any(x[0] == "assert_before_display" for x in rf), (rw, rf)
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree"],
                           capture_output=True, text=True)
        with open(p, encoding="utf-8") as fh:
            after = fh.read()
        assert r.returncode == 2 and after == old.replace(old.split("\n")[ln - 1], refuse_form), r.stdout[-300:]
    # gen: the realized value is displayed on its own line ahead of the verdict, for every cell
    _gen_probe(engine, gen_display)


def _synthetic_case(tmp):
    """The tool's own synthetic case (ledger + card): claims rd=body, nr=appendix, three rd cells."""
    case = os.path.join(tmp, "case_synthetic")
    os.makedirs(os.path.join(case, "ledger"))
    os.makedirs(os.path.join(case, "card"))
    with open(os.path.join(case, "ledger", "ledger.json"), "w") as fh:
        json.dump(vs._SELFTEST_LEDGER, fh, indent=1)
    with open(os.path.join(case, "card", "database.md"), "w") as fh:
        fh.write(vs._SELFTEST_DB)
    return case


def _gen_probe(engine, gen_display):
    """The `gen` half of the C10 probe: `gen` runs on the tool's synthetic case with the valid claim
    `rd=body` (a claim that names no section would be refused, and nothing could be asserted on a
    refusal), and the probe looks for the engine's own display idiom (the Stata scaffold writes `di`,
    not `display`): every rd cell's realized value is displayed on its own VERIFY-VALUE line ahead
    of that cell's VERIFY-CELL verdict; the CLI `gen` exits 0 and writes the same text; the written
    scaffold audits clean on assert_before_display."""
    with tempfile.TemporaryDirectory() as tmp:
        case = _synthetic_case(tmp)
        claims = vs.resolve_claims(case, {"rd": "body"})
        assert claims == {"rd": "body", "nr": "appendix"}, claims
        plans, cells, _diag, uncovered = vs.plan_scaffolds(case, claims, [engine])
        assert len(plans) == 1 and not uncovered, (plans, uncovered)
        fname, eng, text = plans[0]
        assert eng == engine
        lines = text.split("\n")
        code = lambda l: not l.lstrip().startswith(("*", "%", "#", "//"))
        vals = [i for i, l in enumerate(lines) if "VERIFY-VALUE" in l and gen_display in l and code(l)]
        verd = [i for i, l in enumerate(lines) if "VERIFY-CELL" in l and code(l)]
        rd = [c for c in cells if c.claim == "rd"]           # the two body cells that fail to round (the se rounds to its print)
        assert {c.value_id for c in rd} == {"t1_c1_beta", "t1_c2_range"} and verd and vals, (fname, [c.value_id for c in rd], len(verd), len(vals))
        for c in rd:
            v = [i for i in vals if c.value_id in lines[i]]
            w = [i for i in verd if c.value_id in lines[i]]
            assert v and w and min(v) < min(w), (fname, c.value_id, v[:2], w[:2])
        assert all(any(v < w for v in vals) for w in verd), (fname, vals[:3], verd[:3])
        out = os.path.join(tmp, "out")
        r = subprocess.run([sys.executable, TOOL, "gen", case, "--engine", engine, "--claim", "rd=body", "--out", out],
                           capture_output=True, text=True)
        assert r.returncode == 0 and "VERIFY-GEN" in r.stdout and fname in r.stdout, (r.returncode, r.stdout[-300:], r.stderr[-300:])
        with open(os.path.join(out, fname), encoding="utf-8") as fh:
            written = fh.read()
        assert written == text
        assert vs.check_scaffold(os.path.join(out, fname), cells)["counts"]["assert_before_display"] == 0


def test_c10_stata_display_before_assert():
    """C10, Stata: `display %21.17g`."""
    _c10_probe("stata", 'di "VERIFY-VALUE', "assert !missing(scalar(got))")   # gen writes `di`, not `display`, so the probe matches on `di "VERIFY-VALUE`


def test_c10_matlab_display_before_assert():
    """C10, MATLAB: `fprintf('%.17g')`."""
    _c10_probe("matlab", "fprintf('VERIFY-VALUE", "assert(all(isfinite(got)));")


def test_c10_r_display_before_assert():
    """C10, R: `cat(sprintf('%.17g'))`."""
    _c10_probe("r", "cat(sprintf('VERIFY-VALUE", "stopifnot(isTRUE(all.equal(got, 0.243)))")


def test_c10_python_display_before_assert():
    """C10, python: `print(repr(...))`."""
    _c10_probe("python", "print('VERIFY-VALUE", "assert math.isfinite(got)")


def test_gen_header_lines_are_the_users_own():
    """`gen` writes no copyright or licence line of its own: by default every engine's scaffold opens with
    the not-executed header (after the python shebang). `--header-line TEXT` (repeatable;
    `plan_scaffolds(header_lines=...)`) writes each TEXT, in the order given, as a comment line in the
    engine's form ahead of that header; a TEXT holding a line break is refused (exit 2) and nothing is
    written."""
    with tempfile.TemporaryDirectory() as tmp:
        case = _synthetic_case(tmp)
        claims = vs.resolve_claims(case, {"rd": "body"})
        engines = ["matlab", "stata", "r", "python"]
        mark = {"matlab": "%", "stata": "*", "r": "#", "python": "#"}

        def opening(eng, text):
            lines = text.split("\n")
            if eng == "python":
                assert lines[0] == "#!/usr/bin/env python3", lines[:2]
                lines = lines[1:]
            return lines

        plans, _c, _d, _u = vs.plan_scaffolds(case, claims, engines)
        assert sorted(eng for _f, eng, _t in plans) == sorted(engines), [p[:2] for p in plans]
        for fname, eng, text in plans:
            first = opening(eng, text)[0]
            assert first.startswith(mark[eng] + " " + vs.NOT_EXECUTED_TOKEN), (fname, first)
            assert "SPDX-License-Identifier" not in text and "Copyright (c)" not in text, fname
        head = ["SPDX-License-Identifier: MIT", "Copyright (c) 2026 Example Research Group"]
        plans, _c, _d, _u = vs.plan_scaffolds(case, claims, engines, header_lines=head)
        for fname, eng, text in plans:
            lines = opening(eng, text)
            assert lines[:2] == [mark[eng] + " " + head[0], mark[eng] + " " + head[1]], (fname, lines[:3])
            assert lines[2].startswith(mark[eng] + " " + vs.NOT_EXECUTED_TOKEN), (fname, lines[2])
        out = os.path.join(tmp, "out")
        r = subprocess.run([sys.executable, TOOL, "gen", case, "--engine", "r", "--claim", "rd=body", "--out", out,
                            "--header-line", head[0], "--header-line", head[1]], capture_output=True, text=True)
        assert r.returncode == 0, (r.returncode, r.stderr[-300:])
        with open(os.path.join(out, "verify.R"), encoding="utf-8") as fh:
            assert fh.read().split("\n")[:2] == ["# " + head[0], "# " + head[1]]
        refused_out = os.path.join(tmp, "out_refused")
        r = subprocess.run([sys.executable, TOOL, "gen", case, "--engine", "r", "--claim", "rd=body", "--out",
                            refused_out, "--header-line", "one line\nand another"], capture_output=True, text=True)
        assert r.returncode == 2 and "REFUSED" in r.stderr and "--header-line" in r.stderr, (r.returncode, r.stderr[-300:])
        assert not os.path.exists(refused_out)


def test_requirement_decided_by_the_object():
    """The requirement is decided by the OBJECT, not by the noun after it -- a package the lexicon
    knows (`with reghdfe estimates`, `requires estout tables`, `with pandas data`) is a requirement
    whatever follows, while a built-in / option / data object settles with the parenthetical
    dropped (`with aweight/sureg conventions` -> `Stata 12`, `with the rebuilt sample` -> `Stata
    14`; the OBJECT alone decides, see test_unknown_requirement_object_never_settles); and a
    package name that begins with a stop word followed by `.`, `/` or `-` (`data.table`,
    `data-table`, `data.table/fixest`) is read as the package it starts, whatever noun follows
    (`with data.table tables`). `with base.table conventions` is a requirement by the same object
    rule: `base.table` is one object the lexicon does not know, and its noun settles nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        for i, (mark, eng, field, ext) in enumerate((("*", "Stata", "Stata 15 (with reghdfe estimates)", "do"),
                                                     ("*", "Stata", "Stata 15 (requires estout tables)", "do"),
                                                     ("#", "python3", "Python 3 (with pandas data)", "py"),
                                                     ("#", "R", "R 4.1 (with data.table)", "R"),
                                                     ("#", "R", "R 4.1 (requires data.table and fixest)", "R"),
                                                     # the `data.table`-style names: a stop word (`data`, `base`) followed by `.` / `-` / `/` is the
                                                     # package it starts, whatever noun follows (`with data.table tables` is a requirement).
                                                     # `base.table conventions` is a requirement by the object rule, not by its noun: `base.table`
                                                     # is one object the lexicon does not know, and an unknown object never settles
                                                     ("#", "R", "R 4.1 (with data.table tables)", "R"),
                                                     ("#", "R", "R 4.1 (with data-table)", "R"),
                                                     ("#", "R", "R 4.1 (with the data.table package)", "R"),
                                                     ("#", "R", "R 4.1 (requires data.table/fixest)", "R"),
                                                     ("#", "R", "R 4.2 (with base.table conventions)", "R"))):
            p = _write(tmp, "obj%d.%s" % (i, ext), "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark))
            c = _counts(p, tree)
            assert c["version_field_requirement"] == 1, (field, c)
        for i, (field, want) in enumerate((("Stata 12 (with aweight/sureg conventions)", "Stata 12"), ("Stata 14 (with the rebuilt sample)", "Stata 14"))):
            p = _write(tmp, "tail%d.do" % i, "* %s this script has not been executed on Stata.\n* %s %s.\nassert 1 == 1\n" % (tok, lead, field))
            c = _counts(p, tree)
            assert c["version_field_requirement"] == 0, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.split("\n")[1] == "* %s %s." % (lead, want), (field, rf, text[:120])


def test_delimit_semicolon_version_statement_pins():
    """Under `#delimit ;` a `version 13;` statement (or `version 13 ;`) is the statement
    form and pins -- a header stating `Stata 11 or later` settles to `Stata 13`; a `version 8: reg
    ...;` prefix command still pins nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        assert vs._stata_version_pin([("#delimit ;", 1), ("version 13;", 2)]) == "13"
        assert vs._stata_version_pin([("#delimit ;", 1), ("version 13 ;", 2)]) == "13"
        assert vs._stata_version_pin([("version 8: reg y x;", 1)]) is None
        old = "* %s this script has not been executed on Stata.\n* %s Stata 11 or later (the README names it).\n#delimit ;\nversion 13;\nassert 1 == 1;\n" % (tok, lead)
        p = _write(tmp, "delim.do", old)
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 13." % lead, (rf, text[:160])


def test_unparenthesised_clause_is_narrative():
    """An unparenthesised clause of a few words after the version tokens (`Stata 15 with the rebuilt
    sample`, `R 4.1 for the helper script`, `Stata 14 as shipped by the deposit`) is no requirement
    and no run claim, but section 4 is engine-and-version only -- it is a `version_field_narrative`
    refusal, never audited clean with the clause kept, and `fix` leaves the file byte-identical.
    `Stata 13 or later`, `MATLAB R2021a Update 3`, `MATLAB or GNU Octave` and `Stata 16 MP` are
    not clauses."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        for i, (mark, eng, field, ext) in enumerate((("*", "Stata", "Stata 15 with the rebuilt sample", "do"),
                                                     ("#", "R", "R 4.1 for the helper script", "R"),
                                                     ("*", "Stata", "Stata 14 as shipped by the deposit", "do"))):
            old = "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark)
            p = _write(tmp, "cl%d.%s" % (i, ext), old)
            c = _counts(p, tree)
            assert c["version_field_narrative"] == 1 and c["version_field_requirement"] == 0, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and len(rf) == 1 and rf[0][0] == "stale_header" or rf[0][0] == "version_field_narrative", (field, rw, rf)
            assert ("clause after the version tokens" in rf[0][2] or "source clause or a remark" in rf[0][2]) and text == old, (field, rf)
        for i, (mark, eng, field, ext) in enumerate((("*", "Stata", "Stata 13 or later", "do"), ("%", "MATLAB / GNU Octave", "MATLAB R2021a Update 3", "m"),
                                                     ("%", "MATLAB / GNU Octave", "MATLAB or GNU Octave", "m"), ("*", "Stata", "Stata 16 MP", "do"))):
            p = _write(tmp, "ok%d.%s" % (i, ext), "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark))
            c = _counts(p, tree)
            assert c["version_field_narrative"] == 0, (field, c)


def test_display_core_is_read_from_the_original_line():
    """`fix` reads the realized expression from the ORIGINAL line, not from the length-preserving
    string-blanked mask the structural reads run on: `assert d['beta'] == 0.243` gets
    `print(repr(d['beta']))` above it (never `print(repr(d['']))`, a KeyError before the
    assertion), the quoted key survives in every engine, and the inserted script runs."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        for fname, body, want in (
                ("k.py", ROOT_PY + "d = {'beta': 0.243}\nassert d['beta'] == 0.243\n", "print(repr(d['beta']))   # VERIFY-VALUE"),
                ("k.R", ROOT_R + "coefs <- c(beta = 0.243)\nstopifnot(abs(coefs['beta'] - 0.243) < 1e-3)\n", "cat(sprintf('%.17g\\n', coefs['beta']))   # VERIFY-VALUE"),
                ("k.do", ROOT_DO + "local nm \"beta\"\nassert strpos(\"`nm'\", \"beta\") > 0\n", "display %21.17g strpos(\"`nm'\", \"beta\")   // VERIFY-VALUE"),
                ("k.m", ORIG_M + "s = struct('beta', 0.243);\nassert(abs(s.('beta') - 0.243) < 1e-3);\n", "fprintf('%.17g\\n', s.('beta'));   % VERIFY-VALUE")):
            p = _write(tmp, fname, body)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            ins = [l for l in text.split("\n") if "VERIFY-VALUE" in l]
            assert not rf and len(ins) == 1 and ins[0].startswith(want), (fname, rf, ins)
            assert "''" not in ins[0] and '""' not in ins[0], ins
        assert subprocess.run([sys.executable, os.path.join(tmp, "k.py")], cwd=ct).returncode == 0   # the display runs, the assertion holds
        p = _write(tmp, "k_fixed.py", vs.fix_scaffold(os.path.join(tmp, "k.py"), tree)[0])
        assert subprocess.run([sys.executable, p], cwd=ct, capture_output=True, text=True).stdout.strip() == "0.243"


def test_display_idiom_follows_the_value_type():
    """The inserted display's idiom follows the type the assertion's literal side gives the value --
    the numeric format applied unconditionally would abort the run on a string cell ahead of the
    assertion (R "invalid format; use %s", a Stata type mismatch, MATLAB character codes): a
    quoted literal -> a string idiom; a numeric literal or an ordering comparison -> full
    precision; no literal and no ordering -> MATLAB `mat2str(x, 17)`, R `format(x, digits = 17)`,
    python `repr`, and a Stata refusal (no type-agnostic full-precision display)."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        for fname, body, want in (
                ("s.do", ROOT_DO + "local x = 4/1024\nassert trim(strofreal(`x', \"%6.4f\")) == \"0.0039\"\n", "display trim(strofreal(`x', \"%6.4f\"))   // VERIFY-VALUE"),
                ("s.m", ORIG_M + "nm = \"beta\";\nassert(nm == \"beta\");\n", "fprintf('%s\\n', nm);   % VERIFY-VALUE nm"),
                ("s.R", ROOT_R + "nm <- 'beta'\nstopifnot(nm == 'beta')\n", "cat(sprintf('%s\\n', nm))   # VERIFY-VALUE nm"),
                ("s.py", ROOT_PY + "nm = 'beta'\nassert nm == 'beta'\n", "print(repr(nm))   # VERIFY-VALUE nm"),
                ("u.m", ORIG_M + "a = 1; b = 1;\nassert(a == b);\n", "fprintf('%s\\n', mat2str(a, 17));   % VERIFY-VALUE a"),
                ("u.R", ROOT_R + "a <- 1; b <- 1\nstopifnot(a == b)\n", "cat(format(a, digits = 17), '\\n')   # VERIFY-VALUE a"),
                ("o.do", ROOT_DO + "scalar a = 1\nscalar b = 2\nassert scalar(a) < scalar(b)\n", "display %21.17g scalar(a)   // VERIFY-VALUE scalar(a)")):
            p = _write(tmp, fname, body)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            ins = [l.strip() for l in text.split("\n") if "VERIFY-VALUE" in l]
            # neither side a literal (u.m, u.R, o.do): both sides are realized values, both displayed
            assert not rf and len(ins) == (2 if fname in ("u.m", "u.R", "o.do") else 1) and ins[0].startswith(want), (fname, rf, ins)
            q = _write(tmp, "fixed_" + fname, text)
            assert _counts(q, tree)["assert_before_display"] == 0, fname
        # the string cells run to the assertion and past it (python here; the R idiom under Rscript when present)
        r = subprocess.run([sys.executable, os.path.join(tmp, "fixed_s.py")], cwd=ct, capture_output=True, text=True)
        assert r.returncode == 0 and r.stdout.strip() == "'beta'", r.stdout
        from shutil import which
        if which("Rscript"):
            r = subprocess.run(["Rscript", os.path.join(tmp, "fixed_s.R")], cwd=ct, capture_output=True, text=True)
            assert r.returncode == 0 and r.stdout.strip() == "beta", (r.returncode, r.stdout, r.stderr[-200:])
        # Stata has no type-agnostic full-precision display: an unreadable type is refused, byte-identical
        # (two plain identifiers; `scalar(a) == scalar(b)` reads as numeric: scalar() is a number)
        old = ROOT_DO + "scalar a = 1\nscalar b = 1\nassert a == b\n"
        p = _write(tmp, "u.do", old)
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not [x for x in rw if x[0] == "assert_before_display"] and any(x[0] == "assert_before_display" and "type cannot be read" in x[2] for x in rf), (rw, rf)
        assert text == old


def test_stata_display_terminated_under_delimit():
    """Under `#delimit ;` the inserted Stata display carries its own `;` -- otherwise the newline is
    whitespace and the assertion is swallowed into the display command (the `//` comment runs to
    end of line). Under the default delimiter no `;` is added; a `#delimit cr` restores it."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        old = ROOT_DO + "#delimit ;\nscalar got = 1;\nassert abs(scalar(got) - 0.243) < 1e-3;\n#delimit cr\nscalar two = 2\nassert scalar(two) < 3\n"
        p = _write(tmp, "d.do", old)
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        ins = [l for l in text.split("\n") if "VERIFY-VALUE" in l]
        assert not rf and len(ins) == 2, (rf, ins)
        assert ins[0] == "display %21.17g scalar(got);   // VERIFY-VALUE scalar(got)", ins[0]
        assert ins[1] == "display %21.17g scalar(two)   // VERIFY-VALUE scalar(two)", ins[1]
        lines = text.split("\n")
        assert lines[lines.index(ins[0]) + 1] == "assert abs(scalar(got) - 0.243) < 1e-3;"    # its own command, kept
        q = _write(tmp, "d_fixed.do", text)
        assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text


def test_display_inside_a_quietly_block_is_noisily():
    """A plain display inserted inside a Stata `quietly { }` block would be silenced, the class
    then reading clean while the value stays hidden -- the failure C10 exists to prevent. Inside
    such a block the tool inserts `noisily display`; outside it a plain `display`; a `capture
    assert` is still skipped. A `qui {` opener counts too; a block opened by `if {` does not."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        old = ROOT_DO + "scalar got = 1\nquietly {\n    scalar w = 2\n    assert abs(scalar(got) - 0.243) < 1e-3\n}\nassert scalar(w) > 1\ncapture assert scalar(w) > 5\n"
        p = _write(tmp, "q.do", old)
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        ins = [l for l in text.split("\n") if "VERIFY-VALUE" in l]
        assert not rf and len(ins) == 2, (rf, ins)
        assert ins[0] == "    noisily display %21.17g scalar(got)   // VERIFY-VALUE scalar(got)", ins[0]
        assert ins[1] == "display %21.17g scalar(w)   // VERIFY-VALUE scalar(w)", ins[1]
        q = _write(tmp, "q_fixed.do", text)
        assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text
        # a `qui {` opener counts too; a block opened by `if {` does not (a second
        # object there: one display serves every later assertion over the first, so `got` is shown once)
        old = ROOT_DO + "scalar got = 1\nscalar w = 2\nqui {\n    assert scalar(got) > 0\n}\nif 1 {\n    assert scalar(w) < 2\n}\n"
        p = _write(tmp, "q2.do", old)
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        ins = [l.strip() for l in text.split("\n") if "VERIFY-VALUE" in l]
        assert ins[0].startswith("noisily display") and ins[1].startswith("display %21.17g"), ins


def test_file_count_bound_on_an_earlier_line():
    """An identifier bound on an earlier line to a receipt's existence or a shipped-file count is
    that count, and an assertion over it is not this class (`assert_before_display`)
    -- `local n : word count `files'` then `assert `n' == 3`; `files = glob.glob(...)` then
    `assert len(files) == 3`; an R `length(list.files(...))` alike. An identifier later bound
    to a realized value is a realized value from that line on, and the class fires."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        for fname, body in (
                ("n.do", ROOT_DO + "local files : dir \"logs\" files \"tab1*.log\"\nlocal n : word count `files'\nassert `n' == 3\n"),
                ("n.py", ROOT_PY + "import glob\nfiles = glob.glob('logs/tab1*.log')\nassert len(files) == 3\n"),
                ("n.R", ROOT_R + "files <- list.files('logs', pattern = '^tab1')\nn <- length(files)\nstopifnot(n == 3)\n"),
                ("n.m", ORIG_M + "d = dir('../logs/tab1*.log');\nn = numel(d);\nassert(n == 3);\n")):
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == 0, fname
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not [x for x in rw if x[0] == "assert_before_display"] and not rf, (fname, rw, rf)
        # rebound to a realized value: the class fires again
        p = _write(tmp, "re.py", ROOT_PY + "import glob\nfiles = glob.glob('logs/tab1*.log')\nassert len(files) == 3\nn = sum(x)\nassert n == 3\n")
        res = vs.check_scaffold(p, [], tree=tree)
        assert res["counts"]["assert_before_display"] == 1 and res["hits"]["assert_before_display"][0][0] == 6, res["hits"]   # line 6: the run-from line is line 1


def test_one_engine_at_two_versions_is_not_two_engines():
    """`version_field_two_engines` counts DISTINCT engines. One engine at two versions (`R 4.1 or
    R 4.2`, `Stata 14 or Stata 15`, `Stata 16.1, Stata 17`) is not this class and settles as
    written -- no hit on any header class, `fix` leaves the line; two distinct engines settle to
    the slash form whether or not each carries a version (`MATLAB R2021a or GNU Octave` ->
    `MATLAB R2021a / GNU Octave`; the bare pair `MATLAB or GNU Octave` -> `MATLAB / GNU Octave`,
    the form line 1 itself uses). The same engine twice on a line whose first word is not line
    1's engine is still `header_engine_mismatch`."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        hdr = lambda mark, eng, field: "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark)
        for i, (mark, eng, field, ext) in enumerate((("#", "R", "R 4.1 or R 4.2", "R"), ("*", "Stata", "Stata 14 or Stata 15", "do"),
                                                     ("*", "Stata", "Stata 16.1, Stata 17", "do"), ("*", "Stata", "Stata 16.1; Stata 17", "do"))):
            p = _write(tmp, "same%d.%s" % (i, ext), hdr(mark, eng, field))
            c = _counts(p, tree)
            assert all(c[k] == 0 for k in ("version_field_two_engines", "version_field_narrative", "version_field_requirement",
                                           "header_engine_mismatch", "version_field_edition")), (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and not rf and text == _read(p), (field, rw, rf)
        for i, (mark, eng, field, want, ext) in enumerate((("%", "MATLAB", "MATLAB R2021a or GNU Octave", "MATLAB R2021a / GNU Octave", "m"),
                                                           ("%", "MATLAB", "MATLAB or GNU Octave", "MATLAB / GNU Octave", "m"),
                                                           ("*", "Stata", "Stata or R 4.2", "Stata / R 4.2", "do"))):
            p = _write(tmp, "distinct%d.%s" % (i, ext), hdr(mark, eng, field))
            c = _counts(p, tree)
            assert c["version_field_two_engines"] == 1 and c["header_engine_mismatch"] == 0 and c["version_field_narrative"] == 0, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and [x[0] for x in rw] == ["version_field_two_engines"] and text.split("\n")[1] == "%s %s %s." % (mark, lead, want), (field, rw, rf, text[:120])
        # the same engine twice on a line whose first word is not line 1's engine is still a mismatch
        p = _write(tmp, "mis.do", hdr("*", "Stata", "R 4.1 or R 4.2"))
        assert _counts(p, tree)["header_engine_mismatch"] == 1


def test_rule_numbers_c9_c10_are_unambiguous():
    """C9 is `version_field_narrative` and the display-before-assert rule is C10 -- every `check`
    message and the package README (its tool row and its prose) name each rule by its own number."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        p = _write(tmp, "d.do", ROOT_DO + "scalar x = 1\nassert x == 1\n")
        det = [d for _l, d in vs.check_scaffold(p, [], tree=tree)["hits"]["assert_before_display"]]
        assert det and all("C10" in d and "C9" not in d for d in det), det
        _t, _rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not [r for r in rf if "C9" in r[2]], rf
        p = _write(tmp, "n.do", "* %s this script has not been executed on Stata.\n* %s Stata 15 with the rebuilt sample.\nx\n" % (vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD))
        det = [d for _l, d in vs.check_scaffold(p, [], tree=tree)["hits"]["version_field_narrative"]]
        assert det and all("C9" in d and "C10" not in d for d in det), det
    with open(os.path.join(HERE, "..", "README.md"), encoding="utf-8") as fh:
        readme = fh.read()
    assert "(`assert_before_display`, C10:" in readme and "(`version_field_narrative`, C9:" in readme
    assert "(`assert_before_display`, C9" not in readme
    # the prose paragraph too: it opens the display rule with C10, and C9 names
    # the version-narrative rule only
    c9_lines = [l for l in readme.split("\n") if re.search(r"\bC9\b", l)]      # `C99` is a compiler, not the rule
    assert "stop the run\n(C10" in readme and "(C9, " not in readme, c9_lines
    assert c9_lines and all("version_field_narrative" in l for l in c9_lines), c9_lines
    rows = [l for l in readme.split("\n") if l.startswith("| `verify_scaffold.py` |")]
    assert len(rows) == 1 and "(`assert_before_display`, C10:" in rows[0] and "(`assert_before_display`, C9" not in rows[0], rows[:1]


def test_gen_displays_every_cell_value_in_four_engines():
    """The `gen` probe is exercised for all four engines (Stata, MATLAB, R, python; the scaffold is
    written and audited, no engine is executed): on the synthetic
    case every rd cell's realized value is displayed on its own VERIFY-VALUE line, in the engine's
    display idiom, ahead of that cell's VERIFY-CELL verdict, and the written scaffold audits clean
    on `assert_before_display`."""
    for engine, gen_display in (("stata", 'di "VERIFY-VALUE'), ("matlab", "fprintf('VERIFY-VALUE"), ("r", "cat(sprintf('VERIFY-VALUE"),
                                ("python", "print('VERIFY-VALUE")):
        _gen_probe(engine, gen_display)


def test_platform_and_compiler_tails_settle_and_builtins_are_no_package():
    """(a) Unparenthesised platform and compiler tails settle as written, as the verify_scaffold.py module docstring's version-line rules document
    (`Stata 15.1 for Windows`, `MATLAB R2019b on Windows 10`, `Stata 16 MP for Unix`, `C built with
    g++`) -- no hit on any header class, `fix` leaves the line -- while a data or option clause
    (`Stata 15 with the rebuilt sample`) is the narrative refusal; (b) the package lexicon lists no
    Stata built-in (`sem`, `tabi`, `cii`, `mata`, `ssc`, `center`): `Stata 17 with sem` is a clause
    (narrative), never `version_field_requirement`, and a real package (`Stata 17 with reghdfe`) is."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        hdr = lambda mark, eng, field: "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark)
        for i, (mark, eng, field, ext) in enumerate((("*", "Stata", "Stata 15.1 for Windows", "do"), ("%", "MATLAB", "MATLAB R2019b on Windows 10", "m"),
                                                     ("*", "Stata", "Stata 16 MP for Unix", "do"), ("//", "C", "C built with g++", "c"),
                                                     ("*", "Stata", "Stata 17 with Windows 11", "do"))):
            p = _write(tmp, "tail%d.%s" % (i, ext), hdr(mark, eng, field))
            c = _counts(p, tree)
            assert all(c[k] == 0 for k in ("version_field_narrative", "version_field_requirement", "header_engine_mismatch",
                                           "version_field_two_engines", "version_field_edition")), (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rw and not rf and text == _read(p), (field, rw, rf)
        for i, (field, cls) in enumerate((("Stata 15 with the rebuilt sample", "version_field_narrative"),
                                          ("Stata 17 with sem", "version_field_narrative"), ("Stata 17 with mata", "version_field_narrative"),
                                          ("Stata 17 with the center command", "version_field_narrative"),
                                          ("Stata 17 with reghdfe", "version_field_requirement"), ("Stata 17 with ivreg2", "version_field_requirement"))):
            p = _write(tmp, "cl%d.do" % i, hdr("*", "Stata", field))
            c = _counts(p, tree)
            assert c[cls] == 1 and c["version_field_requirement" if cls != "version_field_requirement" else "version_field_narrative"] == 0, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert [x[0] for x in rf] == [cls] and not rw, (field, rw, rf)
        for w in ("sem", "tabi", "cii", "mata", "ssc", "center"):
            assert not vs._PACKAGE_LEXICON.match(w), w


def test_display_scan_scope_duplicate_chain_tag():
    """The C10 scan: (a) the `shown` set is scoped -- a display inside a Stata program, a MATLAB
    local function, an R function or a python def shows nothing to an assertion outside it, and
    the enclosing scope's displays return when it closes; (b) an identifier asserted twice gets
    one display -- one display serves every later assertion (one hit, one insert, the result clean
    and a fixed point); (c) every clause of a chained condition has its realized expression
    displayed, not the first only (`a == 1 and b == 2`; R's `stopifnot(a == 1, b == 2)`); (d) the
    VERIFY-VALUE comment keeps the comma: `b(2,1)`, never `b(21)`."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        # (a) scope: the display inside the program / function / def is not the assertion's object
        for fname, body in (
                ("sc.do", ROOT_DO + "program define show\n    display %21.17g scalar(x)\nend\nscalar x = 1\nassert x == 1\n"),
                ("sc.m", ORIG_M + "function a()\nx = 1; fprintf('%.17g\\n', x);\nend\nfunction b()\nx = 2;\nassert(x == 1);\nend\n"),
                ("sc.py", ROOT_PY + "def show():\n    print(repr(x))\nx = 1\nassert x == 1\n"),
                ("sc.R", ROOT_R + "show <- function() {\n  cat(sprintf('%.17g\\n', x))\n}\nx <- 1\nstopifnot(x == 1)\n")):
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == 1, (fname, _counts(p, tree))
        # the enclosing scope's display returns after the inner scope closes
        for fname, body in (
                ("sc2.do", ROOT_DO + "scalar x = 1\ndisplay %21.17g scalar(x)\nprogram define show\n    scalar y = 2\nend\nassert x == 1\n"),
                ("sc2.py", ROOT_PY + "x = 1\nprint(repr(x))\ndef show():\n    y = 2\n    return y\nassert x == 1\n"),
                ("sc2.R", ROOT_R + "x <- 1\ncat(sprintf('%.17g\\n', x))\nshow <- function() {\n  y <- 2\n}\nstopifnot(x == 1)\n")):
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == 0, (fname, _counts(p, tree))
        # (b) one display for an identifier asserted twice
        p = _write(tmp, "dup.do", ROOT_DO + "scalar x = 1\nassert x == 1\nassert x < 2\n")
        res = vs.check_scaffold(p, [], tree=tree)
        assert res["counts"]["assert_before_display"] == 1, res["hits"]["assert_before_display"]
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and len([x for x in rw if x[0] == "assert_before_display"]) == 1 and text.count("VERIFY-VALUE") == 1, (rw, text)
        q = _write(tmp, "dup_fixed.do", text)
        assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text
        # (c) every clause of a chained condition is displayed
        for fname, body, wants in (
                ("ch.py", ROOT_PY + "a = 1\nb = 2\nassert a == 1 and b == 2\n", ("print(repr(a))", "print(repr(b))")),
                ("ch.R", ROOT_R + "a <- 1\nb <- 2\nstopifnot(a == 1, b == 2)\n", ("cat(sprintf('%.17g\\n', a))", "cat(sprintf('%.17g\\n', b))")),
                ("ch.do", ROOT_DO + "scalar a = 1\nscalar b = 2\nassert a == 1 & b == 2\n", ("display %21.17g a", "display %21.17g b")),
                ("ch.m", ORIG_M + "a = 1; b = 2;\nassert(a == 1 && b == 2);\n", ("fprintf('%.17g\\n', a);", "fprintf('%.17g\\n', b);"))):
            p = _write(tmp, fname, body)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and all(w in text for w in wants), (fname, rf, text)
            lines = text.split("\n")
            ia = [i for i, l in enumerate(lines) if l.startswith(wants[0])]
            ib = [i for i, l in enumerate(lines) if l.startswith(wants[1])]
            assert ia and ib and ia[0] < ib[0] < len(lines) - 2, (fname, text)
            q = _write(tmp, "fixed_" + fname, text)
            assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, fname
        # (d) the comment keeps the comma
        p = _write(tmp, "tag.m", ORIG_M + "b = ones(2);\nassert(abs(b(2,1) - 1) < 1e-3);\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and "% VERIFY-VALUE b(2,1)" in text and "b(21)" not in text, text


def test_nonrunnable_cells_follow_the_chain_function_class():
    """The NONRUNNABLE section books the chain function's earliest_nonrunnable members and no
    others: a NONRUNNABLE:<label> row the package declares non-runnable (declares_runnable = no)
    is a documented restriction and takes no cell, and an appearance that states no number (a
    caption, a qualitative claim) anchors no cell; a declared-runnable row with a numeric
    appearance in the claimed section keeps its cell."""
    with tempfile.TemporaryDirectory() as tmp:
        case = _synthetic_case(tmp)
        led = json.loads(json.dumps(vs._SELFTEST_LEDGER))
        led["values"].append({"value_id": "app_declared", "label": "synthetic declared restriction",
                              "status": "NONRUNNABLE:PACKAGE-DATA-ABSENT", "declares_runnable": "no",
                              "reproduced": None})
        led["values"].append({"value_id": "app_caption", "label": "synthetic caption claim",
                              "status": "NONRUNNABLE:PACKAGE-CODE-ABSENT", "declares_runnable": "yes",
                              "reproduced": None})
        led["appearances"].append({"appearance_id": "appendix_appendix_p45_1", "value_id": "app_declared",
                                   "doc": "appendix", "section": "appendix", "page": "45", "seq": 1,
                                   "element": "table", "location": "ta2_r1_c1", "detail": "declared", "published": "3,140",
                                   "inferential": []})
        led["appearances"].append({"appearance_id": "appendix_appendix_p45_2", "value_id": "app_caption",
                                   "doc": "appendix", "section": "appendix", "page": "45", "seq": 2,
                                   "element": "figure", "location": "fa1_1", "detail": "caption",
                                   "published": "the fitted curve rises over the sample", "inferential": []})
        with open(os.path.join(case, "ledger", "ledger.json"), "w") as fh:
            json.dump(led, fh, indent=1)
        claims = vs.resolve_claims(case, {})
        cells, diag = vs.claim_cells(case, claims)
        nr = sorted(c.value_id for c in cells if c.claim == "nr")
        assert nr == ["app_n_obs"], (nr, diag)
        assert diag["nr_class_total"] == 2, diag      # app_n_obs and app_caption; the declared restriction is no member


def test_project_limit_rows_are_no_nonrunnable_members():
    """A NONRUNNABLE row under a limit of this project (SOFTWARE-UNAVAILABLE:<name>,
    COMPUTE-TOO-HIGH) is never in the card's non-runnability class, declared runnable or not:
    it takes no cell and does not count toward nr_class_total, while a package-fact row
    (PACKAGE-CODE-ABSENT) declared runnable with a numeric appearance in the claimed section
    keeps its cell; nonrunnable_member reads the four labels and the declaration the same way."""
    with tempfile.TemporaryDirectory() as tmp:
        case = _synthetic_case(tmp)
        led = json.loads(json.dumps(vs._SELFTEST_LEDGER))
        for vid, status in (("app_compute", "NONRUNNABLE:COMPUTE-TOO-HIGH"),
                            ("app_software", "NONRUNNABLE:SOFTWARE-UNAVAILABLE:toysolver"),
                            ("app_code", "NONRUNNABLE:PACKAGE-CODE-ABSENT")):
            led["values"].append({"value_id": vid, "label": "synthetic " + vid, "status": status,
                                  "declares_runnable": "yes", "reproduced": None})
        for seq, vid in enumerate(("app_compute", "app_software", "app_code"), start=1):
            led["appearances"].append({"appearance_id": "appendix_appendix_p46_%d" % seq, "value_id": vid,
                                       "doc": "appendix", "section": "appendix", "page": "46", "seq": seq,
                                       "element": "table", "location": "ta3_r%d_c1" % seq, "detail": vid, "published": "2,%d10" % seq,
                                       "inferential": []})
        with open(os.path.join(case, "ledger", "ledger.json"), "w") as fh:
            json.dump(led, fh, indent=1)
        claims = vs.resolve_claims(case, {})
        cells, diag = vs.claim_cells(case, claims)
        nr = sorted(c.value_id for c in cells if c.claim == "nr")
        assert nr == ["app_code", "app_n_obs"], (nr, diag)
        assert diag["nr_class_total"] == 2, diag      # app_n_obs and app_code; the two project-limit rows are no members
    assert vs.nonrunnable_member({"status": "NONRUNNABLE:PACKAGE-DATA-ABSENT", "reproduced": None}) is True
    assert vs.nonrunnable_member({"status": "NONRUNNABLE:PACKAGE-CODE-ABSENT", "reproduced": None, "declares_runnable": "yes"}) is True
    assert vs.nonrunnable_member({"status": "NONRUNNABLE:COMPUTE-TOO-HIGH", "reproduced": None, "declares_runnable": "yes"}) is False
    assert vs.nonrunnable_member({"status": "NONRUNNABLE:SOFTWARE-UNAVAILABLE:gauss", "reproduced": None}) is False
    assert vs.nonrunnable_member({"status": "NONRUNNABLE:PACKAGE-DATA-ABSENT", "reproduced": None, "declares_runnable": "no"}) is False
    assert vs.nonrunnable_member({"status": "NONRUNNABLE:PACKAGE-DATA-ABSENT", "reproduced": 1.5}) is False
    assert vs.nonrunnable_member({"status": "IN-PROGRESS", "reproduced": None}) is False


def test_selftest_controls_strict_and_boolean_flag():
    """The selftest's legitimate-form controls are strict: a legitimate verify script displays its
    values, so the controls do, and every control audits CLEAN on every class (C10 included) with
    the synthetic case's cells; the Stata `gen` line for a nonrunnable cell's blocker flag prints
    the 0/1 flag through `%1.0f`, not a `%21.17g` cell format."""
    with tempfile.TemporaryDirectory() as tmp:
        case = _synthetic_case(tmp)
        claims = vs.resolve_claims(case, {})
        cells, _diag = vs.claim_cells(case, claims)
        for eng, fname, text in vs._VERIFY_COND_CONTROLS:
            p = _write(tmp, fname, text)
            k = vs.check_scaffold(p, cells)["counts"]
            other = {x: v for x, v in k.items() if isinstance(v, int) and v and x != "claim_cells"}
            assert not other, (fname, other)
        plans, _cells, _d, _u = vs.plan_scaffolds(case, claims, ["stata"])
        text = plans[0][2]
        flags = [l for l in text.split("\n") if "blocker_shown=" in l and "VERIFY-VALUE" in l]
        assert flags and all("%1.0f" in l and "%21.17g" not in l for l in flags), flags
    with open(TOOL, encoding="utf-8") as fh:
        src = fh.read()
    assert "stay CLEAN on every class (controls)" in src


def test_exponent_literal_both_sides_macro_data_carry_ssc():
    """(a) A numeric literal's exponent is no identifier (`1e3` is not `e3`): a literal-only
    comparison (`assert(2.48e-4/2.0e-8 > 1e3)`) realizes nothing -- no hit, no display inserted,
    a fixed point of `fix`; (b) neither side of `assert `c' >= `p'` a literal, BOTH are
    displayed, never the left side only (the fixtures use `assert c >= p`); (c) a Stata macro expanded inside a displayed string
    (`di "n = `n'"`) IS displayed; (d) an identifier bound to DATA read from a listed file
    (`d <- read.csv(vs_files[1])`) is not the file list: `nrow(d)` is a realized value, while an
    alias of the list or a size of it still carries existence; (e) `needs SSC biprobittreat`
    names the package after the SSC prefix: `SSC` is not the object (read as the object, SSC
    being no package, a real requirement would settle silently), and `with ssc` alone is
    narrative."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        # (a) literal-only comparisons: nothing realized, no display, a fixed point
        for fname, body in (("lit.m", ORIG_M + "assert(2.48e-4/2.0e-8 > 1e3);\nassert(abs(0.0024 - 0.0028341623418917228) > 1e5 * 2.8e-12);\n"),
                            ("lit.do", ROOT_DO + "assert 2.48e-4/2.0e-8 > 1e3\n"), ("lit.py", ROOT_PY + "assert 2.48e-4 / 2.0e-8 > 1e3\n")):
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == 0, (fname, _counts(p, tree))
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not [x for x in rw if x[0] == "assert_before_display"] and not rf, (fname, rw, rf)
        assert vs._assert_identifiers("2.48e-4/2.0e-8 > 1e3") == set() and vs._assert_identifiers("x1e3 + e3") == {"x1e3", "e3"}
        # (b) both sides displayed when neither is a literal; the fixed file is a fixed point
        for fname, body, wants in (("two.do", ROOT_DO + "scalar c = 1\nscalar p = 1\nassert c >= p\n", ("display %21.17g c", "display %21.17g p")),
                                   ("two.m", ORIG_M + "c = 1; p = 1;\nassert(c >= p);\n", ("fprintf('%.17g\\n', c);", "fprintf('%.17g\\n', p);")),
                                   ("two.py", ROOT_PY + "c = 1\np = 1\nassert c >= p\n", ("print(repr(c))", "print(repr(p))"))):
            p = _write(tmp, fname, body)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and all(w in text for w in wants), (fname, rf, text)
            q = _write(tmp, "fixed_" + fname, text)
            assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (fname, text)
        # (c) the macro inside a displayed string is displayed
        p = _write(tmp, "mac.do", ROOT_DO + "local n : word count a b c\ndi as txt \"[built] n = `n' dummies\"\nassert `n' == 3\n")
        assert _counts(p, tree)["assert_before_display"] == 0, _counts(p, tree)
        # (d) data read from a listed file is not the file list; an alias or a size still carries
        p = _write(tmp, "data.R", ROOT_R + "vs_files <- list.files('logs', pattern = '^tab1')\nd <- read.csv(file.path('logs', vs_files[1]))\nstopifnot(nrow(d) >= 26)\n")
        assert _counts(p, tree)["assert_before_display"] == 1, _counts(p, tree)
        p = _write(tmp, "alias.R", ROOT_R + "vs_files <- list.files('logs', pattern = '^tab1')\nf <- vs_files\nn <- length(f)\nstopifnot(n == 3)\n")
        assert _counts(p, tree)["assert_before_display"] == 0, _counts(p, tree)
        # (e) the SSC prefix
        for field, cls in (("Stata 14, needs SSC biprobittreat", "version_field_requirement"), ("Stata 14 with SSC reghdfe", "version_field_requirement"),
                           ("Stata 14 with ssc", "version_field_narrative")):
            p = _write(tmp, "ssc.do", "* %s this script has not been executed on Stata.\n* %s %s.\nx\n" % (vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD, field))
            c = _counts(p, tree)
            assert c[cls] == 1, (field, c)


def test_numeric_call_side_reads_as_numeric():
    """A literal-free comparison whose side is a call to a numeric function (`round(x, 0.01) == y`,
    `sign(`1') == sign(`2')`, `r(mean) == `2'`, `float(round(_b[x], 0.001)) == float(pub)`) is
    numeric: Stata displays both sides through `%21.17g` instead of refusing the type as
    unreadable; a literal-free comparison of two plain identifiers is still refused in Stata (the
    type is not readable)."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        for fname, line, wants in (("nc1.do", "assert round(cmp_se, 0.001) == float(pub_se)", ("display %21.17g round(cmp_se, 0.001)", "display %21.17g float(pub_se)")),
                                   ("nc2.do", "assert sign(`1') == sign(`2')", ("display %21.17g sign(`1')", "display %21.17g sign(`2')")),
                                   ("nc3.do", "assert r(mean) == `2'", ("display %21.17g r(mean)", "display %21.17g `2'"))):
            p = _write(tmp, fname, ROOT_DO + "scalar cmp_se = 1\nscalar pub_se = 1\n" + line + "\n")
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and all(w in text for w in wants), (fname, rf, text)
            q = _write(tmp, "fixed_" + fname, text)
            assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, fname
        p = _write(tmp, "plain.do", ROOT_DO + "scalar a = 1\nscalar b = 1\nassert a == b\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert [x[0] for x in rf] == ["assert_before_display"] and "type" in rf[0][2], rf


def test_pipe_separator_and_colon_floor():
    """`|` separates two engines -- `Stata 17 | MATLAB R2021a` is `version_field_two_engines` and
    settles to `Stata 17 / MATLAB R2021a`, `MATLAB | GNU Octave` to `MATLAB / GNU Octave`. A floor
    phrased `It is written for Stata 14 or later: <evidence>` inside the one-line prose
    not-executed sentence (`stale_header`; the identifiers on the line are a synthetic pair), with
    `version 14` in the script's code, settles to the floor `Stata 14 or later` (the pin equals
    the floor, so the floor stands), the evidence after the colon dropped; a pin that differs
    from the floor wins; the same colon clause on a written version line settles the same way;
    and an empty settled field is impossible: a written field with no tokens, or one whose tokens
    are all clause, is refused (`version_field_narrative`), never written empty."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        hdr = lambda mark, eng, field: "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark)
        # (b) the pipe
        for i, (mark, eng, field, want, ext) in enumerate((("*", "Stata", "Stata 17 | MATLAB R2021a", "Stata 17 / MATLAB R2021a", "do"),
                                                           ("%", "MATLAB", "MATLAB | GNU Octave", "MATLAB / GNU Octave", "m"),
                                                           ("%", "MATLAB", "MATLAB R2021a|GNU Octave 8", "MATLAB R2021a / GNU Octave 8", "m"))):
            p = _write(tmp, "pipe%d.%s" % (i, ext), hdr(mark, eng, field))
            c = _counts(p, tree)
            assert c["version_field_two_engines"] == 1 and c["header_engine_mismatch"] == 0 and c["version_field_narrative"] == 0, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and [x[0] for x in rw] == ["version_field_two_engines"] and text.split("\n")[1] == "%s %s %s." % (mark, lead, want), (field, rw, rf, text[:120])
            q = _write(tmp, "pipe%d_fixed.%s" % (i, ext), text)
            assert _counts(q, tree)["version_field_two_engines"] == 0 and vs.fix_scaffold(q, tree)[0] == text
        p = _write(tmp, "pipe_mis.do", hdr("*", "Stata", "MATLAB R2021a | Stata 17"))
        assert _counts(p, tree)["header_engine_mismatch"] == 1
        # (c) the unedited shape: a one-line prose header, the script's own `version 14`
        line1 = ("* verify.do was authored from the published tables and has NOT been executed end-to-end on Stata. "
                 "It is written for Stata 14 or later: the deposit's two data files are release-118 .dta files (the Stata 14+ format) "
                 "and the deposit's run script declares version 15.1.")
        old = line1 + "\n* deposit: none -- 10.0000/synthetic.0\n* Run from original/:  stata -b do verify.do\n\nversion 14\nclear all\nassert 1 == 1\n"   # a synthetic identifier
        p = _write(tmp, "floor_colon.do", old)
        c = _counts(p, tree)
        assert c["stale_header"] == 1, c
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and [x[0] for x in rw] == ["stale_header"], (rw, rf)
        new = text.split("\n")
        assert new[0] == "* %s this script has not been executed on Stata." % tok and new[1] == "* %s Stata 14 or later." % lead, new[:3]
        assert new[2] == "* Written from the published tables.", new[2]
        assert new[3:] == old.split("\n")[1:], new[3:6]      # the other header lines and the code untouched
        q = _write(tmp, "fc_fixed.do", text)
        cq = _counts(q, tree)
        assert all(cq[k] == 0 for k in ("stale_header", "version_field_narrative", "header_engine_mismatch")) and vs.fix_scaffold(q, tree)[0] == text, cq
        # the pin differs from the floor: the pin wins, through the same reader
        p = _write(tmp, "fc_pin.do", old.replace("version 14", "version 16"))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 16." % lead, text[:200]
        # the same colon clause on a WRITTEN version line settles to the floor
        p = _write(tmp, "written_colon.do", hdr("*", "Stata", "Stata 14 or later: the deposit's two data files are release-118 .dta files") + "version 14\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and text.split("\n")[1] == "* %s Stata 14 or later." % lead, (rf, text[:160])
        # an empty settled field is impossible: refused, never written empty
        for i, field in enumerate(("", ": the deposit's data files are release-118 .dta files", "(per the README)")):
            p = _write(tmp, "empty%d.do" % i, "* %s this script has not been executed on Stata.\n* %s %s\nversion 14\nassert 1 == 1\n" % (tok, lead, field))
            c = _counts(p, tree)
            assert c["version_field_narrative"] == 1, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert [x[0] for x in rf] == ["version_field_narrative"] and not rw and text == old_text(p), (field, rw, rf)
        for f in ("", "   ", ": evidence only", "(only a parenthetical)"):
            settled, why, cls = vs._settle_version_field(f, "Stata")
            assert settled is None and cls == "version_field_narrative", (f, settled, why)
        # the prose form with "It is written for" and nothing after it: refused, not written empty
        p = _write(tmp, "prose_empty.do", "* verify.do was authored from the published tables and has NOT been executed end-to-end on Stata. It is written for : the deposit pins nothing.\nversion 14\nassert 1 == 1\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert [x[0] for x in rf] == ["stale_header"] and not rw and lead not in text, (rw, rf)


def old_text(p):
    return _read(p)


def test_unknown_requirement_object_never_settles():
    """The requirement is decided by the OBJECT alone: an object the lexicon does not know is a
    requirement refusal (`version_field_requirement`) whatever noun follows it, no tail noun
    (`data`, `tables`, `figures`, `estimates`) suppressing it -- `Stata 14 requires barpkg data`
    never settles as written, `Stata 14 (with foopkg tables)` never settles to `Stata 14` with the
    parenthetical dropped (a real requirement would be gone without a class), and `Stata 14 with
    foo estimates` is this class too, not a clause (narrative) refusal. A clause whose object is a
    built-in, an option word or a data word settles: `with aweight/sureg
    conventions`, `with the small option`, `with the rebuilt sample`, `with robust conventions`."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        tok, lead = vs.NOT_EXECUTED_TOKEN, vs.VERSIONS_LEAD
        hdr = lambda mark, eng, field: "%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n" % (mark, tok, eng, mark, lead, field, mark)
        for i, (mark, eng, field, ext) in enumerate((("*", "Stata", "Stata 14 requires barpkg data", "do"), ("*", "Stata", "Stata 14 (with foopkg tables)", "do"),
                                                     ("*", "Stata", "Stata 14 with foo estimates", "do"), ("#", "R", "R 4.1 with dplyr tables", "R"),
                                                     ("#", "R", "R 4.1 (requires ggplot2 figures)", "R"), ("#", "python3", "Python 3 with polars data", "py"))):
            p = _write(tmp, "unk%d.%s" % (i, ext), hdr(mark, eng, field))
            c = _counts(p, tree)
            assert c["version_field_requirement"] == 1 and c["version_field_narrative"] == 0, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert [x[0] for x in rf] == ["version_field_requirement"] and not rw and text == _read(p), (field, rw, rf)
        for i, (field, want) in enumerate((("Stata 12 (with aweight/sureg conventions)", "Stata 12"), ("Stata 14 (with the rebuilt sample)", "Stata 14"),
                                           ("Stata 15 (with the small option)", "Stata 15"), ("Stata 15 (with robust conventions)", "Stata 15"),
                                           ("Stata 15 (with pweights)", "Stata 15"), ("Stata 15 (with the cluster option)", "Stata 15"))):
            p = _write(tmp, "obj%d.do" % i, hdr("*", "Stata", field))
            c = _counts(p, tree)
            assert c["version_field_requirement"] == 0, (field, c)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.split("\n")[1] == "* %s %s." % (lead, want), (field, rf, text[:120])


def test_refusal_guard_malformed_display_and_if_qualifier():
    """The refusal guard: `fix` never writes a display that would halt the run ahead of the assertion
    -- a composed display that is unbalanced or operator-terminated is refused and the file left
    byte-identical. (1) an `abs(A - B)` clause whose inner expression carries a unary minus is not
    split at that `-`: in `assert(abs(cb/mp) > 4 && abs(-20.0/-4.7) > 4)` the minus signs a literal,
    the clause `abs(-20.0/-4.7) > 4` realizes nothing and `cb/mp` alone is displayed -- never
    `fprintf('%.17g\\n', -20.0/)`, a parse error. (2) a Stata assertion's `if` qualifier is never
    carried into a `display` (`display %21.17g 1e-6 if !missing(...)` is one `display` rejects):
    over dataset variables `assert reldif(...) < 1e-6 if !missing(...)` is folded into the
    every-observation forms under its own qualifier, over no variable it is refused, and the `in`
    range qualifier reads the same way (`assert x > 0 in 1/10`). Further: a bracket inside a string
    literal is text and fixes, a Stata option tail stops the expression at the top-level comma, the
    refusal reason is well formed, and every message carries ONE citation -- WORKFLOW.md 4 with the
    tool's contract. Negative controls: a balanced `abs(a - b)` and an unqualified Stata assert fix,
    and no display the suite's fixtures produce is unbalanced or operator-terminated."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        # (1) the wrong split -- the unary minus is read as the sign of the literal: the clause `abs(-20.0/-4.7) > 4`
        # realizes nothing and `cb/mp` alone is displayed (no `-20.0/` display, no refusal); the guard's own shapes
        # are exercised on `_display_well_formed` below and on the Stata qualifier
        old = ORIG_M + "cb = 1; mp = 2;\nassert(abs(cb/mp) > 4 && abs(-20.0/-4.7) > 4);\n"
        p = _write(tmp, "split.m", old)
        res = vs.check_scaffold(p, [], tree=tree)
        assert res["counts"]["assert_before_display"] == 1 and "inserts `cb/mp` displayed" in res["hits"]["assert_before_display"][0][1], res["hits"]
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and [x[0] for x in rw] == ["assert_before_display"] and "fprintf('%.17g\\n', cb/mp);" in text and "-20.0/-4.7)" not in "\n".join(l for l in text.split("\n") if "VERIFY-VALUE" in l), (rw, rf, text)
        assert "-20.0/)" not in text
        q = _write(tmp, "fixed_split.m", text)
        assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text
        # (2) the Stata `if` qualifier
        # a qualified assertion over dataset variables is FOLDED into the every-observation forms under its own
        # qualifier (`summarize <vars> if (<q>)`, `list <vars> if (<q>) & !(<assertion>)`); a qualified assertion
        # over no variable is refused (the `qual2.do` / `why.do` shape below)
        old = ROOT_DO + "gen ltariff = 1\ngen tariff = 1\nassert reldif(ltariff, log(tariff + 1)) < 1e-6 if !missing(ltariff)\n"
        p = _write(tmp, "qual.do", old)
        res = vs.check_scaffold(p, [], tree=tree)
        assert res["counts"]["assert_before_display"] == 1 and "inserts `summarize ltariff tariff if (!missing(ltariff))`" in res["hits"]["assert_before_display"][0][1], res["hits"]
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and [x[0] for x in rw] == ["assert_before_display"] and "list ltariff tariff if (!missing(ltariff)) & !(reldif(ltariff, log(tariff + 1)) < 1e-6)" in text, (rw, rf, text)
        q = _write(tmp, "fixed_qual.do", text)
        assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text
        p = _write(tmp, "qual2.do", ROOT_DO + "summarize x\nscalar got = r(mean)\nassert got > 0 if _n == 1\n")
        res = vs.check_scaffold(p, [], tree=tree)
        assert res["counts"]["assert_before_display"] == 1 and "qualifier" in res["hits"]["assert_before_display"][0][1], res["hits"]
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert [x[0] for x in rf] == ["assert_before_display"] and not [x for x in rw if x[0] == "assert_before_display"], (rw, rf)
        # (2b) the `in` range qualifier reads the same way: over a generated variable it is folded
        # (`summarize x in 1/10`, `list x in 1/10 if !(x > 0)`); over a scalar it is refused, the file unchanged
        for fname, body, want in (("in1.do", ROOT_DO + "gen x = 1\nassert x > 0 in 1/10\n", "list x in 1/10 if !(x > 0)"),
                                  ("in2.do", ROOT_DO + "gen x = 1\nassert abs(x - 1) < 1e-6 in 5\n", "list x in 5 if !(abs(x - 1) < 1e-6)")):
            p = _write(tmp, fname, body)
            res = vs.check_scaffold(p, [], tree=tree)
            assert res["counts"]["assert_before_display"] == 1 and "qualifier" not in res["hits"]["assert_before_display"][0][1], (fname, res["hits"])
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and [x[0] for x in rw] == ["assert_before_display"] and want in text, (fname, rw, rf, text)
        for fname, body in (("in3.do", ROOT_DO + "summarize y\nscalar x = r(mean)\nassert x > 0 in 1/10\n"),):
            p = _write(tmp, fname, body)
            res = vs.check_scaffold(p, [], tree=tree)
            assert res["counts"]["assert_before_display"] == 1 and "qualifier" in res["hits"]["assert_before_display"][0][1], (fname, res["hits"])
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert [x[0] for x in rf] == ["assert_before_display"] and not [x for x in rw if x[0] == "assert_before_display"] and text == body, (fname, rw, rf)
        # negative controls: the ordinary shapes still fix, and the fixed file is clean and a fixed point
        for fname, body, want in (("bal.m", ORIG_M + "a = 1; b = 1;\nassert(abs(a - b) < 1e-3);\n", "fprintf('%.17g\\n', a);"),
                                  ("bal2.m", ORIG_M + "cb = 1; mp = 2;\nassert(abs(cb/mp - 0.5) < 1e-3);\n", "fprintf('%.17g\\n', cb/mp);"),
                                  ("unq.do", ROOT_DO + "gen ltariff = 1\ngen tariff = 1\nassert reldif(ltariff, log(tariff + 1)) < 1e-6\n", "list ltariff tariff if !(reldif(ltariff, log(tariff + 1)) < 1e-6)"),   # generated variables: the every-observation forms
                                  ("neg.py", ROOT_PY + "got = -0.2431\nassert abs(got - -0.243) < 1e-3\n", "print(repr(")):
            p = _write(tmp, fname, body)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and [x[0] for x in rw] == ["assert_before_display"] and want in text, (fname, rw, rf, text[:200])
            for l in text.split("\n"):
                if "VERIFY-VALUE" in l:                     # the tag names the displayed expression: it must be well formed
                    assert vs._display_well_formed(l.split("VERIFY-VALUE", 1)[1].strip()), (fname, l)
            q = _write(tmp, "fixed_" + fname, text)
            assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, fname
        assert vs._display_well_formed("cb/mp") and vs._display_well_formed("scalar(got)") and vs._display_well_formed("d(1).bytes")
        assert not vs._display_well_formed("-20.0/") and not vs._display_well_formed("abs(x") and not vs._display_well_formed("* x")
        # the guard's finer points: (1) a bracket inside a string literal is text, not an open bracket -- the
        # guard reads the masked core (string interiors blanked), so these FIX
        for fname, body, want in (("lit1.do", ROOT_DO + "gen name = \"x\"\nassert strpos(name, \"(\") == 0\n", 'list name if !(strpos(name, "(") == 0)'),   # a generated variable: the every-observation forms
                                  ("lit2.m", ORIG_M + "assert(strlen(\"a(\") > 1);\n", "fprintf('%.17g\\n', strlen(\"a(\"));"),
                                  ("lit3.py", ROOT_PY + "s = 'x'\nassert len(s + '(') > 0\n", "print(repr(len(s + '(')))")):
            p = _write(tmp, fname, body)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and [x[0] for x in rw] == ["assert_before_display"] and want in text, (fname, rf, rw, text[:200])
        # (2) a Stata option tail never reaches the display: the expression stops at the top-level comma
        for fname, body, want, never in (("opt1.do", ROOT_DO + "scalar a = 1\nscalar b = 1\nassert reldif(a, b) < 1e-6, fast\n", "display %21.17g reldif(a, b)", "1e-6, fast"),
                                         ("opt2.do", ROOT_DO + "scalar x = 1\nassert x == 1, rc0\n", "display %21.17g x", ", rc0")):
            p = _write(tmp, fname, body)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            ins = [l for l in text.split("\n") if "VERIFY-VALUE" in l]
            assert not rf and len(ins) == 1 and want in ins[0] and never not in ins[0], (fname, rf, ins)
        # (3) the refusal reason is well formed (its parentheses balance), and (4) every message carries ONE
        # citation -- WORKFLOW.md 4 with the tool's contract clause and the class name; the shape is a scalar
        # assertion with an `if` qualifier, which `fix` refuses (see (2))
        p = _write(tmp, "why.do", ROOT_DO + "summarize x\nscalar got = r(mean)\nassert got > 0 if _n == 1\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        why = rf[0][2]
        assert why.count("(") == why.count(")") and "(WORKFLOW.md 4; C10, verify_scaffold, class assert_before_display)" in why and why.endswith("class assert_before_display)"), why
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--tree-list", tl, "--case-token", "case_tree", "--dry-run"], capture_output=True, text=True)
        line = [l for l in r.stdout.split("\n") if "VERIFY-FIX-REFUSED assert_before_display" in l]
        assert line and "(WORKFLOW.md 4; C10, verify_scaffold, class assert_before_display)" in line[0] and line[0].count("(") == line[0].count(")"), r.stdout[-400:]
        hit = vs.check_scaffold(_write(tmp, "plain.do", ROOT_DO + "scalar got = 1\nassert got == 1\n"), [], tree=tree)["hits"]["assert_before_display"][0][1]
        assert "(WORKFLOW.md 4; C10, verify_scaffold, class assert_before_display)" in hit and hit.count("WORKFLOW.md") == 1, hit


def test_shown_set_is_structural():
    """What an earlier line DISPLAYS is read from its display call's own arguments, not from the names
    it mentions. (a) Seven type/shape/identity shapes fire -- `func2str(rnd)`, `class(got)`,
    `numel(got)`, python `type(got)` and `len(str(got))`, R `length(got)`, Stata `describe got` --
    and four shapes a naive name match would credit fire with them (a locally defined handle, a
    built-in inside its definition, a token inside a format string, a stdlib name). (b)
    Value-printing idioms count: `%.17g`, `repr`, `str`, `num2str(x, 17)`, `mat2str(x, 17)`,
    `format(x, digits = 17)`, `summarize`, a Stata display of the same expression, a macro expanded
    in a displayed string, a display of the whole object for an indexed element (`got` covers
    `got(2)`), a display of every realized INPUT for a function of them (`printed pub corrected cor`
    covers `reldif(round(cor, 0.001), pub)`), the raw side `abs(got - 0.243)`. (c) A display of
    another expression over the same name covers nothing: `nrow(y)` does not cover `y$mean`,
    `_se[x]` is not covered by `_b[x]`, `100*r(mean)` does not cover `r(mean)`. (d) `fix` is a fixed
    point: the first pass displays exactly what the structural reading credits on the second, and
    a display line the same pass rewrites for another class credits all the same (the sequencing
    shape). (e) No exemption comes from a comment: a hand-written `// VERIFY-VALUE x` on a line
    that displays nothing credits nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        want_hit = (
            ("f1.m", ORIG_M + "rnd = @(x, u) round(x/u)*u;\ngot = 0.2431;\nfprintf('%s\\n', func2str(rnd));\nassert(abs(rnd(got, 0.001) - 0.243) < 1e-6);\n"),
            ("f2.m", ORIG_M + "got = 0.2431;\nfprintf('%s\\n', class(got));\nassert(abs(got - 0.243) < 1e-3);\n"),
            ("f3.m", ORIG_M + "got = 0.2431;\nfprintf('%d\\n', numel(got));\nassert(abs(got - 0.243) < 1e-3);\n"),
            ("f4.py", ROOT_PY + "got = 0.2431\nprint(type(got))\nassert abs(got - 0.243) < 1e-3\n"),
            ("f5.py", ROOT_PY + "got = 0.2431\nprint(len(str(got)))\nassert abs(got - 0.243) < 1e-3\n"),
            ("f6.R", ROOT_R + "got <- 0.2431\ncat(length(got), '\\n')\nstopifnot(abs(got - 0.243) < 1e-3)\n"),
            ("f7.do", ROOT_DO + "scalar got = 0.2431\ndescribe got\nassert abs(scalar(got) - 0.243) < 1e-3\n"),
            ("f8.m", ORIG_M + "got = 0.2431;\nfprintf('chain(1) = %.17g\\n', 0.5);\nassert(abs(got - 0.243) < 1e-3);\n"),
            ("f9.py", ROOT_PY + "import math\ngot = 0.2431\nprint(math.pi)\nassert abs(got - 0.243) < 1e-3\n"),
            ("c1.R", ROOT_R + "y <- read.csv('x.csv')\ncat(sprintf('%.17g\\n', nrow(y)))\nstopifnot(abs(y$mean_x - 157.188) < 5e-3)\n"),
            ("c2.do", ROOT_DO + "regress y x\ndisplay %21.17g _b[x]\nassert abs(_se[x] - 0.0817) < 5e-4\n"),
            ("c3.do", ROOT_DO + "summarize x\ndisplay %21.17g 100*r(mean)\nassert abs(r(mean) - 0.475) < 1e-4\n"),
            ("e1.do", ROOT_DO + "scalar got = 0.2431\ndi \"nothing to see\"   // VERIFY-VALUE scalar(got)\nassert abs(scalar(got) - 0.243) < 1e-3\n"),
        )
        want_clean = (
            ("ok1.m", ORIG_M + "got = 0.2431;\nfprintf('%.17g\\n', got);\nassert(abs(got - 0.243) < 1e-3);\n"),
            ("ok2.m", ORIG_M + "got = 0.2431;\nfprintf('%s\\n', mat2str(got, 17));\nassert(abs(got - 0.243) < 1e-3);\n"),
            ("ok3.m", ORIG_M + "got = 0.2431;\ndisp(num2str(got, 17));\nassert(abs(got - 0.243) < 1e-3);\n"),
            ("ok4.py", ROOT_PY + "got = 0.2431\nprint(repr(got))\nassert abs(got - 0.243) < 1e-3\n"),
            ("ok5.py", ROOT_PY + "got = 0.2431\nprint(str(got))\nassert abs(got - 0.243) < 1e-3\n"),
            ("ok6.R", ROOT_R + "got <- 0.2431\ncat(format(got, digits = 17), '\\n')\nstopifnot(abs(got - 0.243) < 1e-3)\n"),
            ("ok7.do", ROOT_DO + "scalar got = 0.2431\ndisplay %21.17g scalar(got)\nassert abs(scalar(got) - 0.243) < 1e-3\n"),
            ("ok8.do", ROOT_DO + "scalar got = 0.2431\nsummarize got\nassert abs(scalar(got) - 0.243) < 1e-3\n"),
            ("ok9.do", ROOT_DO + "scalar got = 0.2431\ndi \"got = \" %21.17g got\nassert abs(scalar(got) - 0.243) < 1e-3\n"),
            ("ok10.m", ORIG_M + "got = [1 2];\nfprintf('%.17g\\n', got);\nassert(abs(got(2) - 2) < 1e-3);\n"),
            ("ok11.R", ROOT_R + "got <- 0.2431\ncat(sprintf('%.17g\\n', abs(got - 0.243)))\nstopifnot(abs(got - 0.243) < 1e-3)\n"),
            ("ok12.do", ROOT_DO + "scalar cor = 1\nscalar pub = 1\ndi as txt \"printed \" pub \" corrected \" cor\nassert reldif(round(cor, 0.001), pub) < 1e-9\n"),
            ("ok13.do", ROOT_DO + "local n : word count a b c\ndi as txt \"[built] n = `n' dummies\"\nassert `n' == 3\n"),
            ("ok14.do", ROOT_DO + "scalar qa_p = 1\nscalar qb_p1 = 0\ndisplay %21.17g qa_p - qb_p1\nassert qa_p - qb_p1 > .09\n"),
            ("ok15.do", ROOT_DO + "scalar pub = 1\nscalar corlo = 0\nscalar corhi = 2\ndi as txt \"printed \" pub \" band \" corlo \" \" corhi\nassert inrange(pub, corlo, corhi)\n"),
            ("ok16.m", ORIG_M + "hit = true;\nfprintf('found = %d\\n', hit);\nassert(hit);\n"),
            ("ok17.py", ROOT_PY + "assert rounds_to(1.2436706, .001, 1.244)\n"),
        )
        for fname, body in want_hit:
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] >= 1, (fname, _counts(p, tree))
        for fname, body in want_clean:
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == 0, (fname, _counts(p, tree))
        # (d) fixed point: the first pass displays what the second pass credits
        for fname, body, n_first in (("d1.R", ROOT_R + "y <- read.csv('x.csv')\nstopifnot(nrow(y) == 1)\nstopifnot(abs(y$mean_x - 157.188) < 5e-3)\n", 2),
                                     ("d2.m", ORIG_M + "zin = [0.20 0.27 0.29];\nfor i = 1:numel(zin)\nassert(zin(i) <= 0.3);\nend\n", 1),
                                     ("d3.do", ROOT_DO + "scalar qa_p = 1\nscalar qb_p1 = 0\nassert qa_p - qb_p1 > .09\n", 1),
                                     ("d4.m", ORIG_M + "assert(2.48e-4/2.0e-8 > 1e3);\nassert(abs(0.0024 - 0.0028341623418917228) > 1e5 * 2.8e-12);\n", 0),
                                     ("d5.do", ROOT_DO + "scalar x = 1\nassert x == 1\nassert x < 2\n", 1)):
            p = _write(tmp, fname, body)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            ins = [x for x in rw if x[0] == "assert_before_display"]
            assert not rf and len(ins) == n_first, (fname, rw, rf)
            q = _write(tmp, "fixed_" + fname, text)
            assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (fname, text)
        # the sequencing shape: the crediting display sits on a line another class rewrites on the same pass
        p = _write(tmp, "seq.do", ROOT_DO + 'gen strL b = fileread("logs/tab1.txt")\nscalar got = strpos(b, "0.243")\ndi %21.17g scalar(got)\nassert scalar(got) > 0\n')
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and not [x for x in rw if x[0] == "assert_before_display"] and "%21.17g scalar(got)" in text, (rw, rf)
        q = _write(tmp, "fixed_seq.do", text)
        assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text
        # the readers, directly
        assert vs._displayed_expressions('display %21.17g strpos(b, "0.243")', 'display %21.17g strpos(b, "0.243")', "stata") == ['strpos(b, "0.243")']
        assert vs._realized_leaves("reldif(round(cor, 0.001), pub)", "stata") == ["cor", "pub"]
        assert vs._realized_leaves("rnd(got, 0.001)", "matlab") == ["rnd(got, 0.001)", "got"]
        assert vs._realized_leaves("1e3", "matlab") == [] and vs._realized_leaves("`1'", "stata") == ["`1'"]


def _c10_displays(path, engine):
    """The display lines C10's fix composes for `path`, joined (a refusal is '')."""
    with open(path, encoding="utf-8") as fh:
        code = vs._code_lines(fh.read(), engine)
    return "\n".join(d or "" for _ln, _det, d, _ind in vs.assert_before_display_scan(code, engine))


def test_pinned_side_is_the_literal():
    """`abs(A - B)` displays EVERY computed side (WORKFLOW.md 4). A name bound to a literal alone
    (`scalar pub = 0.243`, `pub <- 0.243`, `pub = 0.243`, `local pub 0.243`) is that literal (the
    pinned bucket) on either side and is not displayed; the computed side is displayed whichever
    side it sits on; both sides are displayed when both are computed; a name rebound to a computed
    value counts as computed; an element of a pinned vector is pinned. Against a written literal or
    another pinned name a pinned name IS displayed (a display is dropped only in favour of a
    computed side). The same reading for the plain comparison `got == pub`."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        S = ROOT_DO + "summarize x\nscalar pub = 0.243\nscalar pub2 = 0.25\nscalar got = r(mean)\nscalar oth = r(sd)\n"
        R = ROOT_R + "x <- c(1, 2)\npub <- 0.243\ngot <- mean(x)\noth <- sd(x)\n"
        P = ROOT_PY + "x = [1, 2]\npub = 0.243\ngot = sum(x) / len(x)\noth = max(x)\n"
        M = ORIG_M + "x = [1 2];\npub = 0.243;\ngot = mean(x);\noth = std(x);\n"
        cases = (
            ("p1.do", S + "assert abs(got - pub) < 1e-3\n", ["got"], ["pub"]),                   # control: the computed side on the left
            ("p2.do", S + "assert abs(pub - got) < 1e-3\n", ["got"], ["pub"]),                   # never by position
            ("p3.do", S + "assert abs(got - oth) < 1e-3\n", ["got", "oth"], []),                 # both computed: both
            ("p4.do", S + "assert got == pub\n", ["got"], ["pub"]),
            ("p5.do", S + "scalar pub = r(sd)\nassert abs(got - pub) < 1e-3\n", ["got", "pub"], []),   # rebound: computed again
            ("p6.do", S + "assert abs(scalar(pub) - scalar(got)) < 1e-3\n", ["got"], ["pub"]),
            ("p7.do", ROOT_DO + "summarize x\nlocal pub 0.243\nscalar got = r(mean)\nassert abs(`pub' - got) < 1e-3\n", ["got"], ["pub"]),
            ("p8.R", R + "stopifnot(abs(pub - got) < 1e-3)\n", ["got"], ["pub"]),
            ("p9.R", R + "stopifnot(abs(got - oth) < 1e-3)\n", ["got", "oth"], []),
            ("p10.py", P + "assert abs(pub - got) < 1e-3\n", ["got"], ["pub"]),
            ("p11.py", P + "assert abs(got - oth) < 1e-3\n", ["got", "oth"], []),
            ("p12.m", M + "assert(abs(pub - got) < 1e-3);\n", ["got"], ["pub"]),
            ("p13.m", M + "assert(abs(got - oth) < 1e-3);\n", ["got", "oth"], []),
            ("p14.m", ORIG_M + "x = [1 2];\npub = [0.243 0.5];\ngot = x / 4;\nassert(abs(pub(2) - got(2)) < 1e-3);\n", ["got(2)"], ["pub(2)"]),
            ("p15.do", S + "assert abs(pub - pub2) < 1e-3\n", ["pub", "pub2"], []),            # two pinned names: both shown
            ("p16.do", S + "assert abs(pub - 0.243) < 1e-3\n", ["pub"], []),                   # pinned against a written literal: shown
            ("p17.do", S + "assert abs(pub - (-0.243)) < 1e-3\n", ["pub"], ["(-0.243)"]),     # a parenthesised literal is a literal
            ("p18.do", S + "assert abs(got - (-0.243)) < 1e-3\n", ["got"], ["(-0.243)"]),
            ("p19.m", M + "assert(abs((-0.243) - got) < 1e-3);\n", ["got"], ["(-0.243)"]),
        )
        for fname, body, want, forbid in cases:
            p = _write(tmp, fname, body)
            shown = _c10_displays(p, vs._ENGINE_BY_EXT[os.path.splitext(fname)[1].lower()])
            assert shown, (fname, "no display composed")
            for w in want:
                assert re.search(r"(?<![\w.])%s(?![\w(])" % re.escape(w), shown), (fname, w, shown)
            for f in forbid:
                assert not re.search(r"(?<![\w.])%s(?![\w(])" % re.escape(f), shown), (fname, f, shown)
            assert shown.count("VERIFY-VALUE") == len(want), (fname, shown)
        # the readers, directly
        assert vs._literal_rhs("0.243;   // note", "0.243;   // note") == "0.243"
        assert vs._literal_rhs(' "   "', ' "abc"') == '"abc"' and vs._literal_rhs("r(mean)", "r(mean)") is None
        assert vs._realized_expression("abs(pub - got) < 1e-3", pinned={"pub": "0.243"}) == ("got", "num")
        assert vs._realized_expression("abs(got - oth) < 1e-3") == (("got", "num"), ("oth", "num"))
        assert vs._realized_expression("abs(pub - (-0.243)) < 1e-3", pinned={"pub": "0.243"}) == ("pub", "num")
        assert vs._unparen("((-0.243))") == "-0.243" and vs._is_literal("(-0.243)") and not vs._is_literal("(a - 1)")


def test_stata_variables_read_every_observation():
    """A Stata assertion over a dataset variable runs on every observation, so its variables are
    displayed by forms that read every observation (WORKFLOW.md 4) -- `summarize <vars>`, `tabulate
    <v>, missing` for `_merge` and a variable compared with an integer, then `list <vars> if
    !(<assertion>)` (the rows that fail it); `display %21.17g` reads the first observation only and
    neither covers a variable nor is composed for one, except in a one-observation block (`set obs
    1`). A declared scalar, a tempname, r()/e(), a macro and an undeclared name before any data is
    loaded stay on `display`; a tempvar is a variable; `count [if]` displays r(N). The fix is a
    fixed point under the reading, under `#delimit ;` and inside `quietly { }` too."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        U = ROOT_DO + "use data.dta, clear\n"
        want = (
            ("v1.do", U + "assert abs(x - 0.243) < 1e-3\n", ["summarize x", "list x if !(abs(x - 0.243) < 1e-3)"], ["display"]),
            ("v2.do", U + "display %21.17g x\nassert abs(x - 0.243) < 1e-3\n", ["summarize x", "list x if !("], ["display %21.17g x   //"]),
            ("v4.do", ROOT_DO + "merge 1:1 id using b.dta\nassert _merge == 3\n", ["tabulate _merge, missing", "list _merge if !(_merge == 3)"], ["summarize", "display"]),
            ("v5.do", U + "gen flag = x > 0\nassert flag == 1\n", ["tabulate flag, missing", "list flag if !(flag == 1)"], ["summarize"]),
            ("v6.do", U + "assert x > y\n", ["summarize x y", "list x y if !(x > y)"], ["display"]),
            ("v7.do", ROOT_DO + "clear\nset obs 1\ngen x = 0.2431\nassert abs(x - 0.243) < 1e-3\n", ["display %21.17g x"], ["summarize", "list"]),
            ("v8.do", U + "summarize x\nscalar got = r(mean)\nassert abs(got - 0.243) < 1e-3\n", ["display %21.17g got"], ["summarize got", "list"]),
            ("v9.do", U + "tempvar t\ngen `t' = x*2\nassert `t' > 0\n", ["summarize `t'", "list `t' if !(`t' > 0)"], ["display"]),
            ("v10.do", ROOT_DO + "#delimit ;\nuse data.dta, clear;\nassert x > 0;\n", ["summarize x;", "list x if !(x > 0);"], ["display"]),
            ("v11.do", ROOT_DO + "quietly {\nuse data.dta, clear\nassert x > 0\n}\n", ["noisily summarize x", "noisily list x if !(x > 0)"], ["display"]),
            ("v12.do", U + "assert r(N) == 5\n", ["display %21.17g r(N)"], ["summarize", "list"]),
            ("v13.do", ROOT_DO + "assert got == 1\n", ["display %21.17g got"], ["summarize", "list"]),
            ("v14.do", U + "assert x > scalar(t)\n", ["summarize x", "list x if !(x > scalar(t))", "display %21.17g scalar(t)"], []),
            ("v15.do", U + "tempname T\nscalar `T' = r(mean)\nassert abs(`T' - 0.243) < 1e-3\n", ["display %21.17g `T'"], ["summarize", "list"]),
            # a loop declares scalars under macro-built names: m_kb is a scalar, never summarized (summarize would halt the run)
            ("v16.do", U + "foreach c in ka kb {\n    qui su `c'\n    scalar m_`c' = r(mean)\n}\nassert abs(m_kb - 0.4127) < 5e-4\n", ["display %21.17g m_kb"], ["summarize", "list"]),
            ("v17.do", U + "foreach y in 1990 1995 {\n    scalar sv`y' = r(r1)\n}\nassert sv1990 > sv1995\n", ["display %21.17g sv1990", "display %21.17g sv1995"], ["summarize", "list"]),
            ("v18.do", U + "local n got\nscalar `n' = r(mean)\nassert abs(got - 0.243) < 1e-3\n", ["display %21.17g got"], ["summarize", "list"]),   # a wholly macro name: every undeclared name reads as a scalar
            ("v19.do", ROOT_DO + "import excel using f.xls, clear\nrename (A B) (year share)\nassert share > 0\n", ["summarize share", "list share if !(share > 0)"], ["display"]),
            ("v20.do", U + "foreach c in ka kb {\n    gen m_`c' = x*2\n}\nassert m_kb > 0\n", ["summarize m_kb", "list m_kb if !(m_kb > 0)"], ["display"]),
            ("v21.do", ROOT_DO + "keep roi cost\nassert roi > 0\n", ["summarize roi", "list roi if !(roi > 0)"], ["display"]),   # used as a varlist: a variable, data load or not
            # a nested macro is one token that expands to a value: never the variable `want`
            ("v22.do", U + "local want1 = r(mean)\nlocal q 1\nsummarize x\nassert abs(r(mean) - `want`q'') < 0.0002\n", ["display %21.17g `want`q''"], ["summarize want", "list"]),
        )
        for fname, body, need, forbid in want:
            p = _write(tmp, fname, body)
            shown = _c10_displays(p, "stata")
            assert shown, (fname, "no display composed")
            for w in need:
                assert w in shown, (fname, w, shown)
            for f in forbid:
                assert f not in shown, (fname, f, shown)
        clean = (
            ("c1.do", U + "summarize x\nassert abs(x - 0.243) < 1e-3\n"),
            ("c2.do", U + "tabulate x, missing\nassert inlist(x, 1, 2)\n"),
            ("c4.do", U + "count if x > 0\nassert r(N) == 5\n"),
            ("c5.do", ROOT_DO + "clear\nset obs 1\ngen x = 0.2431\ndisplay %21.17g x\nassert abs(x - 0.243) < 1e-3\n"),
        )
        for fname, body in clean:
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == 0, (fname, _counts(p, tree))
        for fname, body in (("d1.do", U + "assert abs(x - 0.243) < 1e-3\nassert x > 0\n"), ("d2.do", ROOT_DO + "merge 1:1 id using b.dta\nassert _merge == 3\nassert x > y\n"),
                            ("d3.do", ROOT_DO + "#delimit ;\nuse data.dta, clear;\nassert x > 0;\nassert y > 0;\n"), ("d4.do", ROOT_DO + "quietly {\nuse data.dta, clear\nassert x > 0\n}\n")):
            p = _write(tmp, fname, body)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and [x for x in rw if x[0] == "assert_before_display"], (fname, rw, rf)
            q = _write(tmp, "fixed_" + fname, text)
            assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (fname, text)
        # the readers, directly
        assert vs._displayed_expressions("summarize x y", "summarize x y", "stata") == ["@obs:x", "@obs:y"]
        assert vs._displayed_expressions("list x if !(x > 0)", "list x if !(x > 0)", "stata") == ["@obs:x@if:!(x>0)"]   # qualified: the failing rows only
        assert vs._displayed_expressions("count if x > 0", "count if x > 0", "stata") == ["r(N)"]
        assert vs._realized_leaves("r(mean) - `want`q''", "stata") == ["r(mean)", "`want`q''"] and vs._realized_leaves("${g} + `=r(N)'", "stata") == ["${g}", "`=r(N)'"]
        assert vs._covers("x", "stata", {"x"}, lambda l: True) is False and vs._covers("x", "stata", {"@obs:x"}, lambda l: True)
        sd = vs._StataData()
        for line in ("scalar got = r(mean)", "use data.dta, clear", "tempvar t", "gen double y = x*2"):
            sd.read(line)
        assert sd.is_var("x") and sd.is_var("y") and sd.is_var("`t'") and not sd.is_var("got") and not sd.is_var("r(mean)") and not sd.is_var("_N")
        sd.read("scalar m_`c' = r(mean)"); sd.read("gen v`y' = 1"); sd.read("summ roi, meanonly")
        assert not sd.is_var("m_kb") and sd.is_var("v2001") and sd.is_var("roi") and sd.is_var("zzz")
        sd.read("scalar `n' = 1")
        assert not sd.is_var("zzz") and sd.is_var("roi")   # a wholly macro-built scalar name: undeclared names are scalars, used varlists stay variables


def test_negative_written_literal_is_a_literal():
    """A unary minus before a number after a binary operator is the sign of a literal, not a second
    operand -- `abs(got - -0.243)` displays `got` (never the whole difference `got - -0.243`), in
    MATLAB, python and Stata alike; `abs(-0.243 - got)` displays `got` too."""
    with tempfile.TemporaryDirectory() as tmp:
        _case_tree(tmp)
        for fname, body, want, forbid in (
            ("n1.m", ORIG_M + "x = [1 2];\ngot = -mean(x);\nassert(abs(got - -0.243) < 1e-9);\n", "fprintf('%.17g\\n', got);", "got - -0.243"),
            ("n2.py", ROOT_PY + "x = [1, 2]\ngot = -sum(x)\nassert abs(got - -0.243) < 1e-3\n", "print(repr(got))", "got - -0.243"),
            ("n3.do", ROOT_DO + "matrix b = J(1, 1, 0)\nassert abs(b[1,1] - -238.89) < 1e-6\n", "display %21.17g b[1,1]", "b[1,1] - -238.89"),
            ("n4.m", ORIG_M + "x = [1 2];\ngot = -mean(x);\nassert(abs(-0.243 - got) < 1e-9);\n", "fprintf('%.17g\\n', got);", "-0.243 - got"),
            ("n5.R", ROOT_R + "x <- c(1, 2)\ngot <- -mean(x)\nstopifnot(abs(got + -0.243) < 1e-9)\n", "cat(sprintf('%.17g\\n', got))", "got + -0.243"),
            # an expression of literals alone is a literal on either side (a `2*0.12` tolerance, a `388/816` target)
            ("n6.m", ORIG_M + "x = [1 2];\npub = mean(x);\ncer = std(x);\nassert(abs(pub - cer) < 2*0.12);\n", "fprintf('%.17g\\n', cer);", "abs(pub - cer)"),
            ("n7.do", ROOT_DO + "summarize x\nassert abs(r(mean) - 388/816) < 1e-4\n", "display %21.17g r(mean)", "388/816"),
            ("n8.R", ROOT_R + "pub <- 0.36\nstopifnot(abs(pub - (1 - 0.06 - 0.18 - 0.40)) < 1e-12)\n", "cat(sprintf('%.17g\\n', pub))", "(1 - 0.06"),
        ):
            p = _write(tmp, fname, body)
            shown = _c10_displays(p, vs._ENGINE_BY_EXT[os.path.splitext(fname)[1].lower()])
            assert want in shown and forbid not in shown, (fname, shown)
        assert vs._binary_positions("got - -0.243", "-") == [("-", 4)] and vs._binary_positions("-0.243 - got", "-") == [("-", 7)]
        assert vs._is_literal("2*0.12") and vs._is_literal("(1 - 0.06 - 0.18 - 0.40)") and vs._is_literal("388/816") and not vs._is_literal("2*x") and not vs._is_literal("")
        p = _write(tmp, "n6b.m", ORIG_M + "x = [1 2];\npub = mean(x);\ncer = std(x);\nassert(abs(pub - cer) < 2*0.12);\n")
        assert _c10_displays(p, "matlab").count("VERIFY-VALUE") == 2


def test_qualified_summary_reads_qualified_observations_only():
    """`summarize price if foreign == 1` reads the foreign observations only, so it does not cover
    `assert price > 0` over every observation (the varlist is tagged with its qualifier,
    `@obs:price@if:foreign==1`, never a bare `@obs:price`); the same for a qualified `list` and an
    `in` range. An unqualified `summarize price` covers it; a `list` of the failing rows written by
    hand (`list x y if x > y` before `assert x <= y`) is qualified and covers nothing -- the fix
    adds the unqualified summary and the negated list."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        U = ROOT_DO + "use data.dta, clear\n"
        for fname, body in (("q1.do", U + "summarize price if foreign == 1\nassert price > 0\n"),
                            ("q2.do", U + "list price if price <= 0\nassert price > 0\n"),
                            ("q3.do", U + "summarize price in 1/10\nassert price > 0\n"),
                            ("q4.do", U + "list x y if x > y\nassert x <= y\n")):
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == 1, (fname, _counts(p, tree))
            shown = _c10_displays(p, "stata")
            assert "summarize" in shown and "list " in shown and " if !(" in shown, (fname, shown)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            q = _write(tmp, "fixed_" + fname, text)
            assert not rf and _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (fname, text)
        p = _write(tmp, "q5.do", U + "summarize price\nassert price > 0\n")
        assert _counts(p, tree)["assert_before_display"] == 0, _counts(p, tree)
        assert vs._displayed_expressions("summarize price if foreign == 1", "summarize price if foreign == 1", "stata") == ["@obs:price@if:foreign==1"]
        assert vs._displayed_expressions("list x y in 1/10, clean", "list x y in 1/10, clean", "stata") == ["@obs:x@in:1/10", "@obs:y@in:1/10"]
        assert vs._displayed_expressions("summarize price", "summarize price", "stata") == ["@obs:price"]


def test_keep_marks_the_one_observation_block():
    """`keep in 1`, `keep in 1/1` and `keep if _n == 1` mark the one-observation block, where a
    dataset variable is displayed by `display %21.17g` -- a `keep` followed by `in` or `if` is the
    block's mark, never a varlist, so no every-observation form is composed there; `keep price cost`
    is a varlist and names variables (`summarize price`, `list price if !(price > 0)`)."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        U = ROOT_DO + "use data.dta, clear\n"
        for fname, body in (("k1.do", U + "keep in 1\nassert abs(x - 0.243) < 1e-3\n"), ("k2.do", U + "keep if _n == 1\nassert abs(x - 0.243) < 1e-3\n"),
                            ("k3.do", U + "keep in 1/1\nassert abs(x - 0.243) < 1e-3\n")):
            p = _write(tmp, fname, body)
            shown = _c10_displays(p, "stata")
            assert "display %21.17g x" in shown and "summarize" not in shown and "list " not in shown, (fname, shown)
        p = _write(tmp, "k4.do", ROOT_DO + "keep price cost\nassert price > 0\n")
        shown = _c10_displays(p, "stata")
        assert "summarize price" in shown and "list price if !(price > 0)" in shown, shown
        sd = vs._StataData(); sd.read("use data.dta, clear"); sd.read("keep in 1")
        assert sd.single and sd.loaded
        sd = vs._StataData(); sd.read("keep price cost")
        assert sd.is_var("price") and not sd.single


def test_time_series_operands_are_variables():
    """A Stata time-series operand -- `D.price`, `L.price`, `F2.x`, `S.x`, `L(1/4).x` -- is the
    variable it names and is displayed by the every-observation forms, never by `display %21.17g
    D.price` (that shows the first observation, where a difference is always missing); Stata's
    missing value `.` is a literal, and `_n` is no cell value: `assert D.price != . | _n == 1`
    displays D.price alone."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        U = ROOT_DO + "use data.dta, clear\ntsset t\n"
        for fname, body, want in (("t1.do", U + "assert D.price > 0\n", ("summarize D.price", "list D.price if !(D.price > 0)")),
                                  ("t2.do", U + "assert L.price > 0 & F2.x > 0\n", ("summarize L.price F2.x", "list L.price F2.x if !(L.price > 0 & F2.x > 0)")),
                                  ("t3.do", U + "assert L(1/4).x != .\n", ("summarize L(1/4).x", "list L(1/4).x if !(L(1/4).x != .)")),
                                  ("t4.do", U + "assert D.price != . | _n == 1\n", ("summarize D.price", "list D.price if !(D.price != . | _n == 1)"))):
            p = _write(tmp, fname, body)
            shown = _c10_displays(p, "stata")
            assert all(w in shown for w in want) and "display" not in shown, (fname, shown)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            q = _write(tmp, "fixed_" + fname, text)
            assert not rf and _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (fname, text)
        sd = vs._StataData(); sd.read("use data.dta, clear")
        assert sd.is_var("D.price") and sd.is_var("L(1/4).x") and sd.is_var("S12.y") and not sd.is_var("_n")
        assert vs._realized_leaves("D.price != . | _n == 1", "stata") == ["D.price"] and vs._is_literal(".") and vs._is_literal(".a")


def test_element_or_augmented_reassignment_unpins():
    """A name bound to a literal stops being the pinned bucket when an element of it or the name itself
    is reassigned by anything but a plain `name =` -- MATLAB `pub(2) = mean(z)`, python `pub += got`,
    `pub[0] = got`, R `pub[2] <- got`, Stata `matrix pub[1,1] = r(mean)` -- so both sides of the
    comparison are displayed, not the other side alone. A plain literal rebinding keeps the pin."""
    with tempfile.TemporaryDirectory() as tmp:
        _case_tree(tmp)
        for fname, body, want in (
            ("u1.m", ORIG_M + "z = [1 2];\ngot = mean(z);\npub = [0.243 0.5];\npub(2) = mean(z);\nassert(abs(pub(2) - got) < 1e-6);\n", ["pub(2)", "got"]),
            ("u2.py", ROOT_PY + "z = [1, 2]\ngot = sum(z)\npub = 0.243\npub += got\nassert abs(pub - got) < 1e-3\n", ["pub", "got"]),
            ("u3.py", ROOT_PY + "z = [1, 2]\ngot = sum(z)\npub = [0.243, 0.5]\npub[0] = got\nassert abs(pub[0] - got) < 1e-3\n", ["pub[0]", "got"]),
            ("u4.R", ROOT_R + "z <- c(1, 2)\ngot <- mean(z)\npub <- c(0.243, 0.5)\npub[2] <- got\nstopifnot(abs(pub[2] - got) < 1e-6)\n", ["pub[2]", "got"]),
            ("u5.do", ROOT_DO + "summarize x\nscalar got = r(mean)\nmatrix pub = (0.243, 0.5)\nmatrix pub[1,1] = r(mean)\nassert abs(pub[1,1] - got) < 1e-6\n", ["pub[1,1]", "got"]),
        ):
            p = _write(tmp, fname, body)
            shown = _c10_displays(p, vs._ENGINE_BY_EXT[os.path.splitext(fname)[1].lower()])
            for w in want:
                assert re.search(r"(?<![\w.])%s(?![\w(\[])" % re.escape(w), shown), (fname, w, shown)
            assert shown.count("VERIFY-VALUE") == len(want), (fname, shown)
        p = _write(tmp, "u6.py", ROOT_PY + "z = [1, 2]\ngot = sum(z)\npub = 0.243\npub = 0.25\nassert abs(pub - got) < 1e-3\n")
        shown = _c10_displays(p, "python")
        assert "got" in shown and "pub" not in shown and shown.count("VERIFY-VALUE") == 1, shown


def test_by_prefixed_assertion_is_read():
    """`by foreign: assert price > 0` (and `bysort id (t): assert ...`, `qui by g: assert ...`) is an
    assertion, for check and fix alike; the by-group is irrelevant to the display, so the
    every-observation forms are composed as for the plain assertion; a by-prefixed `summarize`
    covers, and a by-prefixed `gen` declares."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        U = ROOT_DO + "use data.dta, clear\nsort foreign\n"
        for fname, body, want in (("b1.do", U + "by foreign: assert price > 0\n", ("summarize price", "list price if !(price > 0)")),
                                  ("b2.do", U + "bysort id (t): assert price > 0\n", ("summarize price", "list price if !(price > 0)")),
                                  ("b3.do", U + "qui by foreign: assert price > 0\n", ("summarize price", "list price if !(price > 0)"))):
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == 1, (fname, _counts(p, tree))
            shown = _c10_displays(p, "stata")
            assert all(w in shown for w in want), (fname, shown)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            q = _write(tmp, "fixed_" + fname, text)
            assert not rf and _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (fname, text)
        p = _write(tmp, "b4.do", U + "by foreign: summarize price\nassert price > 0\n")
        assert _counts(p, tree)["assert_before_display"] == 0, _counts(p, tree)
        p = _write(tmp, "b5.do", ROOT_DO + "sort g\nby g: gen n = _N\nassert n > 0\n")
        assert "summarize n" in _c10_displays(p, "stata")
        assert vs._displayed_expressions("by foreign: summarize price", "by foreign: summarize price", "stata") == ["@obs:price"]


def test_qualified_assertion_over_variables_is_folded():
    """A per-row assertion under its own `if` / `in` qualifier is folded into the every-observation
    forms, the qualifier carried into each -- `assert flag == 1 if foreign == 1` gets `tabulate flag
    if (foreign == 1), missing` and `list flag if (foreign == 1) & !(flag == 1)`; `assert price > 0
    in 1/10` gets `summarize price in 1/10` and `list price in 1/10 if !(price > 0)`. A qualified
    assertion over no dataset variable is still refused (the hit says `qualifier over no dataset
    variable`). A same-qualified summary covers; an unqualified one too; a differently qualified one
    does not. Fixed point under the fold."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        U = ROOT_DO + "use data.dta, clear\n"
        for fname, body, want in (
            ("f1.do", U + "gen flag = x > 0\nassert flag == 1 if foreign == 1\n", ("tabulate flag if (foreign == 1), missing", "list flag if (foreign == 1) & !(flag == 1)")),
            ("f2.do", U + "assert price > 0 in 1/10\n", ("summarize price in 1/10", "list price in 1/10 if !(price > 0)")),
            ("f3.do", U + "assert price > cost if foreign == 1 & !missing(cost)\n", ("summarize price cost if (foreign == 1 & !missing(cost))", "list price cost if (foreign == 1 & !missing(cost)) & !(price > cost)")),
            ("f4.do", ROOT_DO + "#delimit ;\nuse data.dta, clear;\nassert price > 0 if foreign == 1;\n", ("summarize price if (foreign == 1);", "list price if (foreign == 1) & !(price > 0);")),
        ):
            p = _write(tmp, fname, body)
            shown = _c10_displays(p, "stata")
            assert all(w in shown for w in want) and "display" not in shown, (fname, shown)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            q = _write(tmp, "fixed_" + fname, text)
            assert not rf and _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (fname, text)
        for fname, body, n in (("c1.do", U + "summarize price if foreign == 1\nassert price > 0 if foreign == 1\n", 0),
                               ("c2.do", U + "summarize price\nassert price > 0 if foreign == 1\n", 0),
                               ("c3.do", U + "summarize price if foreign == 0\nassert price > 0 if foreign == 1\n", 1),
                               ("c4.do", U + "scalar got = r(mean)\nassert got > 0 if foreign == 1\n", 1)):
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == n, (fname, _counts(p, tree))
        res = vs.check_scaffold(p, [], tree=tree)
        assert "qualifier over no dataset variable" in res["hits"]["assert_before_display"][0][1]
        assert vs._stata_top_qualifier("cond(x, 1, 2) > 0 if y == 1") == (17, 21, "if") and vs._stata_top_qualifier("inlist(x, 1)") is None
        assert vs._displayed_expressions("tabulate flag if (foreign == 1), missing", "tabulate flag if (foreign == 1), missing", "stata") == ["@obs:flag@if:foreign==1"]


def test_string_variable_tabulated_and_drop_all_clears():
    """A variable declared as a string (`gen str name = ...`) is displayed by `tabulate <v>, missing`
    -- `summarize` prints no value for a string; and `drop _all` empties memory, so a bare name after
    it reads as a scalar (`display %21.17g got`), not as a dataset variable to summarize."""
    with tempfile.TemporaryDirectory() as tmp:
        _case_tree(tmp)
        p = _write(tmp, "s1.do", ROOT_DO + "use data.dta, clear\ngen str8 name = \"x\"\nassert strpos(name, \"(\") == 0\n")
        shown = _c10_displays(p, "stata")
        assert "tabulate name, missing" in shown and "summarize" not in shown, shown
        p = _write(tmp, "s2.do", ROOT_DO + "use data.dta, clear\ndrop _all\nscalar got = 1\nassert got == 1\n")
        shown = _c10_displays(p, "stata")
        assert "display %21.17g got" in shown and "summarize" not in shown, shown
        p = _write(tmp, "s3.do", ROOT_DO + "use data.dta, clear\ndrop _all\nassert got == 1\n")
        assert "display %21.17g got" in _c10_displays(p, "stata")
        sd = vs._StataData(); sd.read("gen strL body = fileread(f)"); assert "body" in sd.strvars and sd.is_var("body")


def test_equation_coefficient_is_one_leaf():
    """`[athrho]_cons`, `[y]x`, `[eq]_b[x]` are one coefficient accessor each, never the dataset variable
    the equation is named after -- the display is `display %21.17g [athrho]_cons`, never `summarize
    athrho` and the negated list (which would halt: no such variable), and fix reaches a fixed point.
    A shipped display of the whole difference `[athrho]_cons - -0.1058875` does not cover the
    coefficient; its own display covers."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        H = ROOT_DO + "use data.dta, clear\nheckman y x, select(z)\n"
        for fname, body, want in (("e1.do", H + "assert abs([athrho]_cons - -0.1058875) < 0.0001\n", "display %21.17g [athrho]_cons"),
                                  ("e2.do", ROOT_DO + "use data.dta, clear\nreg y x\nassert abs([y]x - 0.5) < 1e-4\n", "display %21.17g [y]x"),
                                  ("e3.do", H + "assert abs([athrho]_b[_cons] - -0.1058875) < 0.0001\n", "display %21.17g [athrho]_b[_cons]"),
                                  ("e4.do", H + "display %21.17g [athrho]_cons - -0.1058875   // VERIFY-VALUE [athrho]_cons - -0.1058875\nassert abs([athrho]_cons - -0.1058875) < 0.0001\n", "display %21.17g [athrho]_cons   //")):
            p = _write(tmp, fname, body)
            shown = _c10_displays(p, "stata")
            assert want in shown and "summarize" not in shown and "list " not in shown, (fname, shown)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            q = _write(tmp, "fixed_" + fname, text)
            assert not rf and _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (fname, text)
        p = _write(tmp, "e5.do", H + "display %21.17g [athrho]_cons\nassert abs([athrho]_cons - -0.1058875) < 0.0001\n")
        assert _counts(p, tree)["assert_before_display"] == 0, _counts(p, tree)
        assert vs._realized_leaves("[athrho]_cons - -0.1058875", "stata") == ["[athrho]_cons"] and vs._realized_leaves("[y]x + [y]_b[z]", "stata") == ["[y]x", "[y]_b[z]"]
        sd = vs._StataData(); sd.read("use data.dta, clear")
        assert not sd.is_var("[athrho]_cons") and not sd.is_var("[y]x") and sd.is_var("athrho")


def test_result_display_credits_until_rebound():
    """A display of e(N) / _b[x] / `ereturn list` credits assertions only until the next estimation
    command rebinds e(); a display of r(mean) / `return list` only until the next r-class command.
    Before the rebinding command the display still covers; a command outside the named lists rebinds
    nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        U = ROOT_DO + "use data.dta, clear\n"
        for fname, body, want in (
            ("r1.do", U + "reg y x\ndisplay %21.17g e(N)\nassert e(N) == 100\nreg y z, robust cluster(v)\nassert e(N) == 43404\n", "display %21.17g e(N)"),
            ("r2.do", U + "reg y x\ndisplay %21.17g _b[x]\nassert abs(_b[x] - 0.5) < 1e-4\nivregress 2sls y (x = z)\nassert abs(_b[x] - 0.4) < 1e-4\n", "display %21.17g _b[x]"),
            ("r3.do", U + "summarize x\ndisplay %21.17g r(mean)\nassert abs(r(mean) - 1) < 1e-6\nsummarize z\nassert abs(r(mean) - 2) < 1e-6\n", "display %21.17g r(mean)"),
            ("r4.do", U + "reg y x\nereturn list\nassert e(N) == 100\nqui reg y z\nassert e(N) == 200\n", "display %21.17g e(N)"),
            ("r5.do", U + "summarize x\nreturn list\nassert r(N) == 100\nsummarize z\nassert r(N) == 40\n", "display %21.17g r(N)"),   # (count itself prints r(N): covered, not this shape)
        ):
            p = _write(tmp, fname, body)
            res = vs.check_scaffold(p, [], tree=tree)
            assert res["counts"]["assert_before_display"] == 1 and res["hits"]["assert_before_display"][0][0] == body.count("\n"), (fname, res["hits"])
            assert want in _c10_displays(p, "stata"), (fname, _c10_displays(p, "stata"))
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            q = _write(tmp, "fixed_" + fname, text)
            assert not rf and _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (fname, text)
        for fname, body in (("k1.do", U + "reg y x\ndisplay %21.17g e(N)\nsummarize z\nassert e(N) == 100\n"),
                            ("k2.do", U + "summarize x\ndisplay %21.17g r(mean)\ngen w = x*2\nlabel var w \"w\"\nassert abs(r(mean) - 1) < 1e-6\n"),
                            ("k3.do", U + "reg y x\ndisplay %21.17g e(N)\nestimates store m1\nassert e(N) == 100\n")):
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == 0, (fname, _counts(p, tree))
        assert vs._rebound_entries({"e(N)", "_b[x]", "[athrho]_cons", "r(mean)", "e(*)", "got"}, "reg") == {"e(N)", "_b[x]", "[athrho]_cons", "e(*)"}
        assert vs._rebound_entries({"e(N)", "r(mean)", "r(*)", "@obs:x"}, "count") == {"r(mean)", "r(*)"} and vs._rebound_entries({"e(N)", "r(mean)"}, "gen") == set()
        assert vs._rebound_entries({"e(N)"}, "estimates", " store m1") == set() and vs._rebound_entries({"e(N)"}, "estimates", " restore m1") == {"e(N)"}


def test_no_duplicate_display():
    """A shipped display of the identical expression directly above credits the assertion -- a Stata
    display line's trailing `//` comment is not part of its last displayed run -- and where some
    realized expressions are already shown, fix writes displays for the uncovered ones only (the
    shipped display once, never twice). The VERIFY-VALUE tag keeps non-ASCII characters."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        U = ROOT_DO + "use data.dta, clear\n"
        p = _write(tmp, "d1.do", U + "local i 2\nlocal s 0.5\nscalar sh = r(mean)\nmatrix share = (0.1, 0.5)\ndisplay %21.17g round(share[`i'], 0.01)   // VERIFY-VALUE round(share[`i'], 0.01)\nassert abs(round(share[`i'], 0.01) - `s') < 1e-6\n")
        assert _counts(p, tree)["assert_before_display"] == 0, _counts(p, tree)
        for fname, body, want, forbid in (
            ("d2.do", U + "reg y x\ndisplay %21.17g _b[x]   // VERIFY-VALUE _b[x]\nassert abs(_b[x] - `3') < 0.0005\n", "display %21.17g `3'", "display %21.17g _b[x]"),
            ("d3.m", ORIG_M + "z = [1 2]; c = 3; s = 2;\nfprintf('%.17g\\n', c/s);   % VERIFY-VALUE c/s\nt = mean(z);\nassert(abs(c/s - t) < 1e-3);\n", "fprintf('%.17g\\n', t);", "fprintf('%.17g\\n', c/s);"),
        ):
            p = _write(tmp, fname, body)
            eng = vs._ENGINE_BY_EXT[os.path.splitext(fname)[1].lower()]
            shown = _c10_displays(p, eng)
            assert want in shown and shown.count("VERIFY-VALUE") == 1, (fname, shown)
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and text.count(forbid) == 1 and text.count("VERIFY-VALUE") == 2, (fname, text)   # the shipped display once, never twice
            q = _write(tmp, "fixed_" + fname, text)
            assert _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (fname, text)
        p = _write(tmp, "d4.do", U + "reg y x\nassert abs(_b[x_\u0394\u03c8] - 0.5823) < 0.0005\n")
        shown = _c10_displays(p, "stata")
        assert "VERIFY-VALUE _b[x_\u0394\u03c8]" in shown, shown
        assert vs._displayed_expressions("display %21.17g round(x, 0.01)   // VERIFY-VALUE round(x, 0.01)", "display %21.17g round(x, 0.01)   // VERIFY-VALUE round(x, 0.01)", "stata") == ["round(x, 0.01)", "x"]   # the `x` inside round() is credited too, as shown rounded


def test_colon_prefixes_do_not_hide_the_rebinding():
    """The Stata command word is read behind every leading prefix in its colon form -- `qui:`,
    `quietly:`, `cap:`, `capture:`, `noi:`, `noisily:`, `xi:`, `svy:`, `bootstrap, reps(50):`,
    `jackknife:`, `permute x, reps(10):`, `simulate, reps(5):`, `by g:`, `statsby:`, `version 14:`,
    `mi estimate:`, `nestreg:`, `stepwise, pr(.2):` -- and behind stacked prefixes (`qui xi:
    regress`, `cap noi: regress`), so a second estimation command behind them rebinds e() and the
    stale `_b[mpg]` display before it stops crediting; `qui: summarize` likewise rebinds r(mean). A
    colon-form `qui: assert` is read as an assertion; a colon-form `noi: display` credits, and a
    `qui: display` prints nothing and credits nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        U = ROOT_DO + "use data.dta, clear\nregress price mpg\ndisplay %21.17g _b[mpg]\n"
        prefixes = ("qui:", "quietly:", "cap:", "capture:", "noi:", "noisily:", "xi:", "svy:", "bootstrap, reps(50):", "jackknife:",
                    "permute mpg, reps(10):", "simulate, reps(5):", "by foreign:", "statsby:", "version 14:", "mi estimate:", "nestreg:",
                    "stepwise, pr(.2):", "qui xi:", "cap noi:", "quietly svy, subpop(x):")
        for k, pre in enumerate(prefixes):
            p = _write(tmp, "p%d.do" % k, U + "%s regress price weight\nassert abs(_b[mpg] - 1) < 1\n" % pre)
            res = vs.check_scaffold(p, [], tree=tree)
            assert res["counts"]["assert_before_display"] == 1 and "display %21.17g _b[mpg]" in _c10_displays(p, "stata"), (pre, res["hits"])
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            q = _write(tmp, "fixed_p%d.do" % k, text)
            assert not rf and _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (pre, text)
        p = _write(tmp, "r.do", ROOT_DO + "use data.dta, clear\nsummarize price\ndisplay %21.17g r(mean)\nqui: summarize weight\nassert abs(r(mean) - 1) < 1\n")
        assert _counts(p, tree)["assert_before_display"] == 1 and "display %21.17g r(mean)" in _c10_displays(p, "stata")
        p = _write(tmp, "a.do", ROOT_DO + "use data.dta, clear\nregress price mpg\nqui: assert abs(_b[mpg] - 1) < 1\n")
        assert _counts(p, tree)["assert_before_display"] == 1, _counts(p, tree)
        # (a quietly-prefixed display prints nothing and credits nothing; the noisily forms credit)
        p = _write(tmp, "c.do", ROOT_DO + "use data.dta, clear\nregress price mpg\nqui: display %21.17g _b[mpg]\nassert abs(_b[mpg] - 1) < 1\n")
        assert _counts(p, tree)["assert_before_display"] == 1, _counts(p, tree)
        p = _write(tmp, "c2.do", ROOT_DO + "use data.dta, clear\nregress price mpg\nnoi: display %21.17g _b[mpg]\nassert abs(_b[mpg] - 1) < 1\n")
        assert _counts(p, tree)["assert_before_display"] == 0, _counts(p, tree)
        assert vs._strip_stata_prefixes("qui xi: regress price weight") == "regress price weight" and vs._strip_stata_prefixes("capture noisily regress y x") == "regress y x"
        assert vs._strip_stata_prefixes("svy, subpop(x): regress y x") == "regress y x" and vs._strip_stata_prefixes("display x") == "display x"


def test_exponent_sign_silenced_statements_loop_macros_existence_guard():
    """(1) the sign of an exponent is not a binary operator -- `abs(_se[time] - 6.99e-05)` displays
    `_se[time]`; (2) a silenced Stata statement credits nothing: `quietly count if` does not cover
    r(N), `qui summarize x` does not cover `assert x > 0`, a display inside `quietly { }` credits
    nothing, a `qui noi display` does; (3) the macros a loop or `tokenize` binds to literals are
    pinned, and a nested macro over a wholly pinned family reads pinned -- the computed side alone is
    displayed; (4) a clause guarded by an existence test on its object is left undisplayed, a clause
    over another object is still displayed."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        U = ROOT_DO + "use data.dta, clear\n"
        # (1)
        for fname, body, want, forbid in (("x1.do", U + "reg y x\nassert abs(_se[time]     - 6.99e-05) < 1e-6\n", "display %21.17g _se[time]   //", "6.99e-05   //"),
                                          ("x2.m", ORIG_M + "z = [1 2];\ngot = mean(z);\nassert(abs(got - 1e-3) < 1e-9);\n", "fprintf('%.17g\\n', got);", "1e-3);   %"),
                                          ("x3.py", ROOT_PY + "z = [1, 2]\ngot = sum(z)\nassert abs(got + 2.5E+03) < 1e-3\n", "print(repr(got))", "2.5E+03))")):
            p = _write(tmp, fname, body); shown = _c10_displays(p, vs._ENGINE_BY_EXT[os.path.splitext(fname)[1].lower()])
            assert want in shown and forbid not in shown, (fname, shown)
        assert vs._binary_positions("_se[time]     - 6.99e-05", "-") == [("-", 14)] and vs._binary_positions("got + 2.5E+03", "+") == [("+", 4)]
        # (2)
        for fname, body, n in (("q1.do", U + "quietly count if x > 0\nassert r(N) == 5\n", 1), ("q2.do", U + "count if x > 0\nassert r(N) == 5\n", 0),
                               ("q3.do", U + "qui su x\nassert x > 0\n", 1), ("q4.do", U + "qui: su x\nassert x > 0\n", 1), ("q5.do", U + "su x\nassert x > 0\n", 0),
                               ("q6.do", U + "scalar got = r(mean)\nqui display %21.17g got\nassert got > 0\n", 1),
                               ("q7.do", U + "scalar got = r(mean)\nquietly {\ndisplay %21.17g got\n}\nassert got > 0\n", 1),
                               ("q8.do", U + "scalar got = r(mean)\nquietly {\nnoisily display %21.17g got\n}\nassert got > 0\n", 0),
                               ("q9.do", U + "scalar got = r(mean)\nqui noi display %21.17g got\nassert got > 0\n", 0),
                               ("q10.do", U + "scalar got = r(mean)\ncapture display %21.17g got\nassert got > 0\n", 1),     # capture suppresses output
                               ("q11.do", U + "scalar got = r(mean)\ncap noi display %21.17g got\nassert got > 0\n", 0),
                               ("q12.do", U + "scalar got = r(mean)\ncap display %21.17g got\nassert got > 0\n", 1),
                               ("q13.do", U + "scalar got = r(mean)\ncapture {\ndisplay %21.17g got\n}\nassert got > 0\n", 1),
                               ("q14.do", U + "scalar got = r(mean)\nquietly {\nnoisily {\ndisplay %21.17g got\n}\n}\nassert got > 0\n", 0),
                               ("q15.do", U + "scalar got = r(mean)\nquietly {\nnoisily {\nscalar k = 1\n}\ndisplay %21.17g got\n}\nassert got > 0\n", 1),
                               ("q16.do", U + "scalar got = r(mean)\nquietly {\nnoisily {\nif 1 {\ndisplay %21.17g got\n}\n}\n}\nassert got > 0\n", 0)):
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == n, (fname, _counts(p, tree))
        # inside a noisily block nested in quietly, the composed display is a plain `display`; fixed point
        p = _write(tmp, "q17.do", U + "scalar got = r(mean)\nquietly {\nnoisily {\nassert got > 0\n}\n}\n")
        shown = _c10_displays(p, "stata"); assert shown.startswith("display %21.17g got"), shown
        text, rw, rf, _c = vs.fix_scaffold(p, tree); q = _write(tmp, "fixed_q17.do", text)
        assert not rf and _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text
        assert vs._stata_silenced("capture display x") and not vs._stata_silenced("capture noisily display x") and vs._stata_silenced("qui cap noi display x") is False and vs._stata_silenced("cap qui display x")
        p = _write(tmp, "q1f.do", U + "quietly count if x > 0\nassert r(N) == 5\n")
        assert "display %21.17g r(N)" in _c10_displays(p, "stata")
        text, rw, rf, _c = vs.fix_scaffold(p, tree); q = _write(tmp, "fixed_q1f.do", text)
        assert not rf and _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text
        # (3)
        for fname, body in (("m1.do", U + "reg y x\ntokenize \"0.371642 0.05\"\nassert abs(_b[x] - `1') < 0.0005\n"),
                            ("m2.do", U + "reg y x\nforeach p in 0.25 0.5 {\nassert abs(_b[x] - `p') < 0.0005\n}\n"),
                            ("m3.do", U + "reg y x\nforeach k of numlist 1/3 {\nassert abs(_b[x] - `k') < 0.0005\n}\n"),
                            ("m4.do", U + "reg y x\nforvalues i = 1/2 {\nassert abs(_b[x] - `i') < 0.0005\n}\n"),
                            ("m5.do", U + "reg y x\nlocal pub1 0.25\nlocal pub2 0.5\nforvalues i = 1/2 {\nassert abs(round(_b[x], 0.0001) - `pub`i'') < 0.00005\n}\n")):
            p = _write(tmp, fname, body); shown = _c10_displays(p, "stata")
            assert "_b[x]" in shown and shown.count("VERIFY-VALUE") == 1, (fname, shown)
        p = _write(tmp, "m6.do", U + "reg y x\nsummarize z\nlocal pub1 = r(mean)\nlocal pub2 0.5\nforvalues i = 1/2 {\nassert abs(_b[x] - `pub`i'') < 0.0005\n}\n")
        assert _c10_displays(p, "stata").count("VERIFY-VALUE") == 2     # a family with a computed member is not pinned
        assert vs._stata_literal_macros('tokenize "0.25 0.05"', 'tokenize "0.25 0.05"') == [("1", "0.25"), ("2", "0.05")]
        assert vs._stata_literal_macros("foreach v of varlist a b {", "foreach v of varlist a b {") == [("v", None)]
        # (4)
        for fname, body, n in (("g1.m", ORIG_M + "d = dir('logs/*.txt');\nassert(~isempty(d) && d(1).bytes > 0);\n", 0),
                               ("g2.m", ORIG_M + "d = dir('logs/*.txt');\nassert(d(1).bytes > 0);\n", 1),
                               ("g3.py", ROOT_PY + "import os\np = 'x.txt'\nassert os.path.exists(p) and os.path.getsize(p) > 0\n", 0),
                               ("g4.m", ORIG_M + "d = dir('logs/*.txt'); z = [1 2]; got = mean(z);\nassert(~isempty(d) && abs(got - 1.5) < 1e-9);\n", 1),
                               ("g5.do", U + "assert x != . & x > 0\n", 1)):   # a missingness test guards nothing: the every-observation forms
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == n, (fname, _counts(p, tree))
        p = _write(tmp, "g4f.m", ORIG_M + "d = dir('logs/*.txt'); z = [1 2]; got = mean(z);\nassert(~isempty(d) && abs(got - 1.5) < 1e-9);\n")
        shown = _c10_displays(p, "matlab"); assert "fprintf('%.17g\\n', got);" in shown and "isempty" not in shown and "d(1)" not in shown, shown
        text, rw, rf, _c = vs.fix_scaffold(_write(tmp, "g1f.m", ORIG_M + "d = dir('logs/*.txt');\nassert(~isempty(d) && d(1).bytes > 0);\n"), tree)
        assert not rf and not [x for x in rw if x[0] == "assert_before_display"] and "VERIFY-VALUE" not in text


def test_reassignment_ends_the_credit():
    """A plain reassignment of a name between its display and the assertion ends the credit, in every
    engine -- R `v <- ...`, MATLAB / python `s = ...`, Stata `scalar got = ...` and `replace x = ...`,
    an element or augmented assignment -- so a loop-1 display does not cover the loop-2 value. A
    display after the reassignment covers; a binding of another name changes nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        for fname, body, want in (
            ("v1.R", ROOT_R + "x <- c(1, 2)\nv <- mean(x)\ncat(sprintf('%.17g\\n', v))\nv <- sd(x)\nstopifnot(abs(v - 0.5) < 1e-3)\n", "cat(sprintf('%.17g\\n', v))"),
            ("v2.m", ORIG_M + "x = [1 2];\ns = mean(x);\nfprintf('%.17g\\n', s);\ns = std(x);\nassert(abs(s - 0.5) < 1e-3);\n", "fprintf('%.17g\\n', s);"),
            ("v3.py", ROOT_PY + "x = [1, 2]\ns = sum(x)\nprint(repr(s))\ns = max(x)\nassert abs(s - 2) < 1e-3\n", "print(repr(s))"),
            ("v4.do", ROOT_DO + "summarize x\nscalar got = r(mean)\ndisplay %21.17g got\nscalar got = r(sd)\nassert abs(got - 0.5) < 1e-3\n", "display %21.17g got"),
            ("v5.do", ROOT_DO + "use data.dta, clear\nsummarize x\nreplace x = x*2\nassert x > 0\n", "summarize x"),
            ("v6.py", ROOT_PY + "v = [1, 2]\nprint(repr(v))\nv[0] = 5\nassert abs(v[0] - 5) < 1e-3\n", "print(repr(v[0]))"),
        ):
            p = _write(tmp, fname, body); eng = vs._ENGINE_BY_EXT[os.path.splitext(fname)[1].lower()]
            res = vs.check_scaffold(p, [], tree=tree)
            assert res["counts"]["assert_before_display"] == 1 and res["hits"]["assert_before_display"][0][0] == body.count("\n"), (fname, res["hits"])
            assert want in _c10_displays(p, eng), (fname, _c10_displays(p, eng))
            text, rw, rf, _c = vs.fix_scaffold(p, tree); q = _write(tmp, "fixed_" + fname, text)
            assert not rf and _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (fname, text)
        for fname, body in (("k1.R", ROOT_R + "x <- c(1, 2)\nv <- mean(x)\nv <- sd(x)\ncat(sprintf('%.17g\\n', v))\nstopifnot(abs(v - 0.5) < 1e-3)\n"),
                            ("k2.m", ORIG_M + "x = [1 2];\ns = mean(x);\nfprintf('%.17g\\n', s);\nt = std(x);\nassert(abs(s - 0.5) < 1e-3);\n")):
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == 0, (fname, _counts(p, tree))
        shown = {"v", "@obs:v", "v[1]", "v(2)", "w", "@obs:w@if:x==1", "vv"}
        vs._drop_shown(shown, "v", "r"); assert shown == {"w", "@obs:w@if:x==1", "vv"}


def _counts_full(path, tree):
    return vs.check_scaffold(path, [], tree=tree)["counts"]


def test_reduced_precision_display_does_not_credit():
    """A display of the realized value at REDUCED precision -- Stata `display %9.6f x` or a bare
    `display x`, MATLAB `fprintf('%6.3g')` / `disp(x)` / `num2str(x)`, R `sprintf('%.4f')` / `cat(x)` /
    `print(x)`, python `"%.3f" % x` / `f"{x:.4f}"` / `round(x, 3)` -- does not credit under C10: the
    rule's purpose is a failing leg showing its number, and a rounded print hides the digits a
    failure lives in. Such an assertion is class `display_reduced_precision`; `fix` inserts the
    full-precision display in the engine's idiom beside the reduced one (no deletion), a fixed
    point. Full-precision forms credit; a string comparison is credited by a plain display."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        S = ROOT_DO + "summarize x\nscalar got = r(mean)\n"
        M = ORIG_M + "z = [1 2];\ngot = mean(z);\n"
        R = ROOT_R + "z <- c(1, 2)\ngot <- mean(z)\n"
        P = ROOT_PY + "z = [1, 2]\ngot = sum(z) / len(z)\n"
        reduced = (
            ("r1.do", S + "display %9.6f got\nassert abs(got - 0.243) < 1e-3\n", "display %21.17g got"),
            ("r2.do", S + "display got\nassert abs(got - 0.243) < 1e-3\n", "display %21.17g got"),
            ("r3.do", S + "display \"got = \" got\nassert abs(got - 0.243) < 1e-3\n", "display %21.17g got"),
            ("r4.do", S + "display %21.17g round(got, 0.01)\nassert abs(got - 0.243) < 1e-3\n", "display %21.17g got"),
            ("r5.m", M + "fprintf('%6.3g\\n', got);\nassert(abs(got - 0.243) < 1e-3);\n", "fprintf('%.17g\\n', got);"),
            ("r6.m", M + "disp(got);\nassert(abs(got - 0.243) < 1e-3);\n", "fprintf('%.17g\\n', got);"),
            ("r7.m", M + "disp(num2str(got));\nassert(abs(got - 0.243) < 1e-3);\n", "fprintf('%.17g\\n', got);"),
            ("r8.R", R + "cat(sprintf('%.4f\\n', got))\nstopifnot(abs(got - 0.243) < 1e-3)\n", "cat(sprintf('%.17g\\n', got))"),
            ("r9.R", R + "print(got)\nstopifnot(abs(got - 0.243) < 1e-3)\n", "cat(sprintf('%.17g\\n', got))"),
            ("r10.R", R + "cat(got, '\\n')\nstopifnot(abs(got - 0.243) < 1e-3)\n", "cat(sprintf('%.17g\\n', got))"),
            ("r11.py", P + "print(\"%.3f\" % got)\nassert abs(got - 0.243) < 1e-3\n", "print(repr(got))"),
            ("r12.py", P + "print(f\"got = {got:.4f}\")\nassert abs(got - 0.243) < 1e-3\n", "print(repr(got))"),
            ("r13.py", P + "print(round(got, 3))\nassert abs(got - 0.243) < 1e-3\n", "print(repr(got))"),
        )
        for fname, body, want in reduced:
            p = _write(tmp, fname, body); eng = vs._ENGINE_BY_EXT[os.path.splitext(fname)[1].lower()]
            c = _counts_full(p, tree)
            assert c.get("display_reduced_precision", 0) == 1 and c["assert_before_display"] == 0, (fname, c)
            res = vs.check_scaffold(p, [], tree=tree)
            assert "class display_reduced_precision)" in res["hits"]["display_reduced_precision"][0][1], (fname, res["hits"])
            assert want in _c10_displays(p, eng), (fname, _c10_displays(p, eng))
            text, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and [x[0] for x in rw] == ["display_reduced_precision"] and want in text and body.split("\n")[-3] in text, (fname, rw, rf, text)
            q = _write(tmp, "fixed_" + fname, text)
            cq = _counts_full(q, tree)
            assert cq["assert_before_display"] == 0 and cq["display_reduced_precision"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (fname, text)
        full = (
            ("f1.do", S + "display %21.17g got\nassert abs(got - 0.243) < 1e-3\n"),
            ("f2.do", S + "display %21x got\nassert abs(got - 0.243) < 1e-3\n"),
            ("f3.m", M + "fprintf('%.17g\\n', got);\nassert(abs(got - 0.243) < 1e-3);\n"),
            ("f4.m", M + "disp(num2str(got, 17));\nassert(abs(got - 0.243) < 1e-3);\n"),
            ("f5.m", M + "n = numel(z);\nfprintf('%d\\n', n);\nassert(n == 2);\n"),
            ("f6.R", R + "cat(sprintf('%.17g\\n', got))\nstopifnot(abs(got - 0.243) < 1e-3)\n"),
            ("f7.R", R + "print(got, digits = 17)\nstopifnot(abs(got - 0.243) < 1e-3)\n"),
            ("f8.py", P + "print(got)\nassert abs(got - 0.243) < 1e-3\n"),
            ("f9.py", P + "print(f\"got = {got}\")\nassert abs(got - 0.243) < 1e-3\n"),
            ("f10.do", ROOT_DO + "local name = \"abc\"\nscalar s = 1\ndisplay \"`name'\"\nassert \"`name'\" == \"abc\"\n"),
            ("f11.do", ROOT_DO + "use data.dta, clear\nsummarize x\nassert x > 0\n"),
        )
        for fname, body in full:
            p = _write(tmp, fname, body); c = _counts_full(p, tree)
            assert c["assert_before_display"] == 0 and c.get("display_reduced_precision", 0) == 0, (fname, c)
        # the fixed point across kinds: a string assertion's bare display (reduced for numbers) followed by a
        # numeric assertion over the same element gets both displays on the first pass (the destring shape:
        # `assert year[1] == "1996"` ... `destring year, replace` ... `assert year[1] == 1996`)
        p = _write(tmp, "k1.do", ROOT_DO + "use data.dta, clear\nassert year[1] == \"1996\"\ndestring year, replace\nassert year[1] == 1996\n")
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and len([x for x in rw if x[0] in ("assert_before_display", "display_reduced_precision")]) == 2 and "display %21.17g year[1]" in text, (rw, text)
        q = _write(tmp, "fixed_k1.do", text); cq = _counts_full(q, tree)
        assert cq["assert_before_display"] == 0 and cq["display_reduced_precision"] == 0 and vs.fix_scaffold(q, tree)[0] == text, text
        # the readers directly
        assert vs._stata_fmt_full("%21.17g") and vs._stata_fmt_full("%21x") and not vs._stata_fmt_full("%9.6f") and not vs._stata_fmt_full("%10.0g")
        assert vs._displayed_expressions("fprintf('%6.3g %.17g\\n', a, b);", "fprintf('%6.3g %.17g\\n', a, b);", "matlab", with_precision=True) == [("a", False), ("b", True)]
        assert vs._displayed_expressions('print("%.3f" % x)', 'print("%.3f" % x)', "python", with_precision=True) == [("x", False)]
        assert vs._displayed_expressions('print(f"x = {x:.4f} y = {y}")', 'print(f"x = {x:.4f} y = {y}")', "python", with_precision=True) == [("x", False), ("y", True)]


def test_existence_per_clause_element_unpin_and_1e5():
    """(a) The existence exemption is per clause: `assert os.path.exists(p) and abs(other - 2.5) < 1e-9`
    displays `other` (a whole-assertion exemption would lose it), and an existence-only assertion is
    nothing realized; (b) an element reassignment forgets that element and the whole object and keeps
    the other elements' displays (`s(2) = ...` keeps `s(1)` credited; a plain `s = ...` forgets all);
    (c) an assertion against the unsigned `1.e5` displays the computed side, never the literal, in R,
    python and MATLAB alike."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        # (a)
        for fname, body, want in (("e1.py", ROOT_PY + "import os\np = 'x.txt'\nother = 2.5\nother = other * 1\nassert os.path.exists(p) and abs(other - 2.5) < 1e-9\n", "print(repr(other))"),
                                  ("e2.do", ROOT_DO + "summarize x\nscalar got = r(mean)\nassert fileexists(\"x.txt\") & abs(got - 1) < 1e-3\n", "display %21.17g got"),
                                  ("e3.m", ORIG_M + "z = [1 2]; got = mean(z);\nassert(exist('x.txt', 'file') == 2 && abs(got - 1.5) < 1e-9);\n", "fprintf('%.17g\\n', got);")):
            p = _write(tmp, fname, body); eng = vs._ENGINE_BY_EXT[os.path.splitext(fname)[1].lower()]
            assert _counts(p, tree)["assert_before_display"] == 1 and want in _c10_displays(p, eng), (fname, _c10_displays(p, eng))
            text, rw, rf, _c = vs.fix_scaffold(p, tree); q = _write(tmp, "fixed_" + fname, text)
            assert not rf and _counts(q, tree)["assert_before_display"] == 0 and vs.fix_scaffold(q, tree)[0] == text, (fname, text)
        for fname, body in (("e4.py", ROOT_PY + "import os\np = 'x.txt'\nassert os.path.exists(p)\n"), ("e5.do", ROOT_DO + "assert fileexists(\"x.txt\")\n"),
                            ("e6.py", ROOT_PY + "import glob\nfiles = glob.glob('logs/*.txt')\nassert len(files) == 3 and os.path.exists(files[0])\n")):
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == 0, (fname, _counts(p, tree))
        # (b)
        for fname, body, n in (("u1.m", ORIG_M + "z = [1 2];\ns = [mean(z) 0];\nfprintf('%.17g\\n', s(1));\ns(2) = 5;\nassert(abs(s(1) - 1.5) < 1e-9);\n", 0),
                               ("u2.m", ORIG_M + "z = [1 2];\ns = [mean(z) 0];\nfprintf('%.17g\\n', s(1));\ns = [0 0];\nassert(abs(s(1) - 1.5) < 1e-9);\n", 1),
                               ("u3.m", ORIG_M + "z = [1 2];\ns = [mean(z) 0];\nfprintf('%.17g\\n', s(1));\ns(1) = 5;\nassert(abs(s(1) - 1.5) < 1e-9);\n", 1),
                               ("u4.py", ROOT_PY + "z = [1, 2]\nv = [sum(z), 0]\nprint(repr(v[0]))\nv[1] = 5\nassert abs(v[0] - 3) < 1e-9\n", 0),
                               ("u5.R", ROOT_R + "z <- c(1, 2)\nv <- c(mean(z), 0)\ncat(sprintf('%.17g\\n', v[1]))\nv[2] <- 5\nstopifnot(abs(v[1] - 1.5) < 1e-9)\n", 0)):
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == n, (fname, _counts(p, tree))
        shown = {"s(1)", "s(2)", "s", "t(1)"}
        vs._drop_shown(shown, "s", "matlab", "s(2)"); assert shown == {"s(1)", "t(1)"}
        shown = {"s(1)", "s(2)", "s", "t(1)"}
        vs._drop_shown(shown, "s", "matlab"); assert shown == {"t(1)"}
        # (c)
        for fname, body, want in (("l1.R", ROOT_R + "z <- c(1, 2)\ngot <- mean(z)\nstopifnot(abs(got - 1.e5) < 1)\n", "cat(sprintf('%.17g\\n', got))"),
                                  ("l2.py", ROOT_PY + "z = [1, 2]\ngot = sum(z)\nassert abs(got - 1.e5) < 1\n", "print(repr(got))"),
                                  ("l3.m", ORIG_M + "z = [1 2]; got = mean(z);\nassert(got < 1.e5);\n", "fprintf('%.17g\\n', got);")):
            p = _write(tmp, fname, body); eng = vs._ENGINE_BY_EXT[os.path.splitext(fname)[1].lower()]
            assert want in _c10_displays(p, eng) and "1.e5" not in _c10_displays(p, eng), (fname, _c10_displays(p, eng))


def test_dynamic_index_reassignment_unpins_the_whole_object():
    """An element reassignment whose index is not an integer or string literal -- `v[i] = 5`, MATLAB
    `s(k) = 5`, a slice `v[1:3] = ...` -- may hit the displayed element, so it un-pins the whole object
    (a failing leg must not print a stale number); a literal index keeps the other elements' credit."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        for fname, body, n in (("d1.py", ROOT_PY + "z = [1, 2]\nv = [sum(z), 0]\ni = 0\nprint(repr(v[0]))\nv[i] = 5\nassert abs(v[0] - 3) < 1e-9\n", 1),
                               ("d2.m", ORIG_M + "z = [1 2];\ns = [mean(z) 0];\nk = 1;\nfprintf('%.17g\\n', s(1));\ns(k) = 5;\nassert(abs(s(1) - 1.5) < 1e-9);\n", 1),
                               ("d3.py", ROOT_PY + "z = [1, 2]\nv = [sum(z), 0, 0, 0]\nprint(repr(v[0]))\nv[1:3] = [7, 8]\nassert abs(v[0] - 3) < 1e-9\n", 1),
                               ("d4.R", ROOT_R + "z <- c(1, 2)\nv <- c(mean(z), 0)\nj <- 2\ncat(sprintf('%.17g\\n', v[1]))\nv[j] <- 5\nstopifnot(abs(v[1] - 1.5) < 1e-9)\n", 1),
                               ("d5.py", ROOT_PY + "z = [1, 2]\nv = [sum(z), 0]\nprint(repr(v[0]))\nv[1] = 5\nassert abs(v[0] - 3) < 1e-9\n", 0),
                               ("d6.m", ORIG_M + "z = [1 2];\ns = [mean(z) 0];\nfprintf('%.17g\\n', s(1));\ns(2) = 5;\nassert(abs(s(1) - 1.5) < 1e-9);\n", 0)):
            p = _write(tmp, fname, body)
            assert _counts(p, tree)["assert_before_display"] == n, (fname, _counts(p, tree))


def test_python_str_is_full_precision():
    """python `str(float)` is `repr(float)`, so `print(str(x))` is a full-precision display and
    credits; R's `str(x)` is a reduced display."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        p = _write(tmp, "s1.py", ROOT_PY + "z = [1, 2]\ngot = sum(z) / len(z)\nprint(str(got))\nassert abs(got - 0.243) < 1e-3\n")
        c = _counts_full(p, tree); assert c["assert_before_display"] == 0 and c["display_reduced_precision"] == 0, c
        p = _write(tmp, "s2.R", ROOT_R + "z <- c(1, 2)\ngot <- mean(z)\nstr(got)\nstopifnot(abs(got - 0.243) < 1e-3)\n")
        assert _counts_full(p, tree)["display_reduced_precision"] == 1, _counts_full(p, tree)
        assert vs._displayed_expressions("print(str(x))", "print(str(x))", "python", with_precision=True) == [("str(x)", True), ("x", True)]


def test_num2str_format_literal():
    """MATLAB `num2str(x, '%.17g')` is a full-precision display (the format literal's conversion
    decides, as fprintf's does); `num2str(x, '%6.3g')` is reduced; the integer-digits form
    `num2str(x, 17)` credits as full precision."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        M = ORIG_M + "z = [1 2];\ngot = mean(z);\n"
        for fname, body, n in (("n1.m", M + "disp(num2str(got, '%.17g'));\nassert(abs(got - 0.243) < 1e-3);\n", 0),
                               ("n2.m", M + "fprintf('%s\\n', num2str(got, '%.17g'));\nassert(abs(got - 0.243) < 1e-3);\n", 0),
                               ("n3.m", M + "disp(num2str(got, '%6.3g'));\nassert(abs(got - 0.243) < 1e-3);\n", 1),
                               ("n4.m", M + "disp(num2str(got, 17));\nassert(abs(got - 0.243) < 1e-3);\n", 0)):
            p = _write(tmp, fname, body); c = _counts_full(p, tree)
            assert c["display_reduced_precision"] == n and c["assert_before_display"] == 0, (fname, c)
        assert vs._displayed_expressions("disp(num2str(x, '%.17g'))", "disp(num2str(x, '%.17g'))", "matlab", with_precision=True) == [("num2str(x, '%.17g')", True), ("x", True)]


def test_stata_w0g_width_is_full():
    """Stata's `%w.0g` takes its significant digits from the width -- `display %20.0g x` (and wider)
    is the standard full-precision idiom and credits; `%10.0g` / `%9.0g` are reduced."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        S = ROOT_DO + "summarize x\nscalar got = r(mean)\n"
        for fname, body, n in (("w1.do", S + "display %20.0g got\nassert abs(got - 0.243) < 1e-3\n", 0), ("w2.do", S + "display %21.0g got\nassert abs(got - 0.243) < 1e-3\n", 0),
                               ("w3.do", S + "display %10.0g got\nassert abs(got - 0.243) < 1e-3\n", 1), ("w4.do", S + "display %9.0g got\nassert abs(got - 0.243) < 1e-3\n", 1)):
            p = _write(tmp, fname, body); c = _counts_full(p, tree)
            assert c["display_reduced_precision"] == n and c["assert_before_display"] == 0, (fname, c)
        assert vs._stata_fmt_full("%20.0g") and vs._stata_fmt_full("%-20.0g") and not vs._stata_fmt_full("%10.0g") and vs._stata_fmt_full("%21.17g") and not vs._stata_fmt_full("%20.6f")


def test_selftest_passes():
    from shutil import which
    r = subprocess.run([sys.executable, TOOL, "selftest"], capture_output=True, text=True, timeout=900)
    tail = [l for l in r.stdout.splitlines() if "checks pass" in l]
    assert r.returncode == 0 and tail, r.stdout[-2000:]
    n_ok, n_all = tail[-1].split()[1].split("/")
    expected = SELFTEST_CHECKS_FULL - 3 * (which("octave") is None) - 3 * (which("Rscript") is None)
    assert n_ok == n_all == str(expected), (tail[-1], expected)
    assert _documented_selftest_count() == SELFTEST_CHECKS_FULL


_SELFTEST_ROW = re.compile(r"(?m)^Selftest: (\d+) checks with Octave and Rscript on PATH; (\d+) with neither\b.*$")
_ROW_NAMES = ("unshipped_receipt", "stale_header", "`fix`")
_ROOT_ROW_LEADS = {"WORKFLOW.md": "| `tools/verify_scaffold/verify_scaffold.py` |", "README.md": "| `tools/verify_scaffold/` |"}


def _assert_readme_selftest_row(readme):
    """The stated-row rule, applied to the package README at `readme`: exactly one line opens
    `Selftest: N checks with Octave and Rscript on PATH; M with neither`; THAT LINE names the
    `unshipped_receipt` and `stale_header` classes and the `fix` subcommand (the prose naming
    them elsewhere in the file does not count); N is the count the tool documents and M is N less
    the six engine checks. Nothing but the one file is read. Returns the row."""
    text = _read(readme)
    rows = [m.group(0) for m in _SELFTEST_ROW.finditer(text)]
    assert len(rows) == 1, rows
    row = rows[0]
    assert all(name in row for name in _ROW_NAMES), row[:300]
    full, bare = (int(g) for g in _SELFTEST_ROW.match(row).groups())
    assert full == _documented_selftest_count() == SELFTEST_CHECKS_FULL and bare == SELFTEST_CHECKS_FULL - 6, (row[:120], SELFTEST_CHECKS_FULL)
    return row


def test_package_readme_states_the_selftest_count():
    """The package README (tools/verify_scaffold/README.md) carries the selftest count the tool
    documents as a stated row opening a line -- `Selftest: N checks with Octave and Rscript on
    PATH; M with neither, ... (...)` --, exactly one, and that row itself names the
    `unshipped_receipt` and `stale_header` classes and the `fix` subcommand. The repository's
    root tool index carries no count and is not read; the package README is the document a
    program reads."""
    _assert_readme_selftest_row(os.path.normpath(os.path.join(HERE, "..", "README.md")))


def _temp_tree(tmp, readme_text, root_rows):
    """Lay `tmp` out as a repository: tools/verify_scaffold/README.md holding `readme_text`, and a
    root README.md / WORKFLOW.md -- a copy of the repository's own when they sit three levels above
    this package (a vendored copy has none; then a heading only) -- with `root_rows(name, lines)`
    applied to each root file's lines. Returns the package README's path."""
    pkg = os.path.join(tmp, "tools", "verify_scaffold")
    os.makedirs(pkg)
    root = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
    for name in _ROOT_ROW_LEADS:
        src = os.path.join(root, name)
        lines = _read(src).split("\n") if os.path.isfile(src) else ["# " + name, ""]
        _write(tmp, name, "\n".join(root_rows(name, lines)) + "\n")
    return _write(pkg, "README.md", readme_text)


def _root_rows_naming_the_classes(name, lines):
    """The root file's lines with a verify_scaffold tool row that names the two classes, `fix` and
    the right count (appended unless one already does)."""
    lead = _ROOT_ROW_LEADS[name]
    if not any(l.startswith(lead) and all(n in l for n in _ROW_NAMES) for l in lines):
        lines = lines + ["%s `check` reports `unshipped_receipt` and `stale_header`; `fix` rewrites both | `selftest` "
                         "(%d checks with Octave and Rscript on PATH; %d with neither) |" % (lead, SELFTEST_CHECKS_FULL, SELFTEST_CHECKS_FULL - 6)]
    return lines


def _root_rows_wrong(name, lines):
    """The root file's lines with every verify_scaffold tool row stripped of the class names and of
    `fix` and given a wrong selftest count, and one more such row appended."""
    lead = _ROOT_ROW_LEADS[name]
    out = []
    for l in lines:
        if l.startswith(lead):
            for n in _ROW_NAMES:
                l = l.replace(n, "`rounded_pin`")
            l = re.sub(r"\d+ checks with Octave and Rscript on PATH; \d+ with neither", "1 checks with Octave and Rscript on PATH; 0 with neither", l)
        out.append(l)
    return out + ["%s `check`, and the rewriter | `selftest` (1 checks with Octave and Rscript on PATH; 0 with neither) |" % lead]


def test_package_readme_selftest_row_negative_control():
    """Negative control for the stated-row test, both directions. (a) Must trip: with one of
    `unshipped_receipt` / `stale_header` / `fix` dropped from the `Selftest:` row -- the README's
    prose still naming it, and the root tool rows beside the copy naming all three -- the
    row-scoped assertion fails. (b) Must hold: the root tool tables are not read -- with every
    verify_scaffold row of a temp copy of README.md and WORKFLOW.md stripped of the class names
    and carrying a wrong count, and again with the two files absent, the unchanged package README
    passes."""
    text = _read(os.path.normpath(os.path.join(HERE, "..", "README.md")))
    row = _SELFTEST_ROW.search(text).group(0)
    for name in _ROW_NAMES:                                                          # (a) must trip
        mutated = text.replace(row, row.replace(name, ""))
        assert mutated != text and name in mutated, name       # off the row, still in the prose: only a row-scoped check can trip
        with tempfile.TemporaryDirectory() as tmp:
            copy = _temp_tree(tmp, mutated, _root_rows_naming_the_classes)
            assert all(n in _read(os.path.join(tmp, "WORKFLOW.md")) for n in _ROW_NAMES)
            tripped = None
            try:
                _assert_readme_selftest_row(copy)
            except AssertionError as exc:
                tripped = str(exc)
            assert tripped is not None, "the row-scoped assertion held on a Selftest: row that lost %s" % name
    with tempfile.TemporaryDirectory() as tmp:                                      # (b) must hold
        copy = _temp_tree(tmp, text, _root_rows_wrong)
        for name, lead in _ROOT_ROW_LEADS.items():
            rows = [l for l in _read(os.path.join(tmp, name)).split("\n") if l.startswith(lead)]
            assert rows and not [l for l in rows if any(n in l for n in _ROW_NAMES)], (name, rows[-1][:200])
            assert any("(1 checks with Octave and Rscript on PATH; 0 with neither)" in l for l in rows), (name, rows[-1][:200])
        assert _assert_readme_selftest_row(copy) == row
        for name in _ROOT_ROW_LEADS:
            os.remove(os.path.join(tmp, name))
        assert _assert_readme_selftest_row(copy) == row


def test_fix_latin1_file_refused_or_bytes_kept():
    """A file that does not decode as UTF-8 is refused (exit 2, nothing written) or its untouched
    lines round-trip byte for byte -- never a U+FFFD on a line fix did not target."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        p = os.path.join(tmp, "latin1.do")
        untouched = 'label var y "Rev\xe9nu moyen"'
        with open(p, "wb") as fh:
            fh.write((ROOT_DO + 'confirm file "logs/tab1.txt"\n' + untouched + "\n").encode("latin-1"))
        refused, text = False, ""
        try:
            text, _rw, _rf, _c = vs.fix_scaffold(p, tree)
        except SystemExit:
            refused = True
        assert refused or (untouched in text and "\ufffd" not in text)
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--case", ct, "--out", p + ".out"],
                           capture_output=True, text=True)
        if r.returncode == 0:
            with open(p + ".out", "rb") as fh:
                assert untouched.encode("latin-1") in fh.read()
        else:
            assert r.returncode == 2 and not os.path.exists(p + ".out"), (r.returncode, r.stdout[-300:], r.stderr[-300:])


def test_fix_crlf_line_endings_preserved():
    """A CRLF file keeps CRLF on every untouched line; rewritten and inserted lines take the
    file's convention; the written file carries no bare LF."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        p = os.path.join(tmp, "crlf.do")
        body = (ROOT_DO + 'confirm file "logs/tab1.txt"\n' + 'display "untouched line"\n').replace("\n", "\r\n")
        with open(p, "wb") as fh:
            fh.write(body.encode("utf-8"))
        text, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert rw and not rf
        assert "\n" not in text.replace("\r\n", ""), repr(text[-120:])
        assert 'display "untouched line"\r\n' in text
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--case", ct, "--out", p + ".out"], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout[-300:]
        with open(p + ".out", "rb") as fh:
            data = fh.read()
        assert b"\r\r\n" not in data and b"\n" not in data.replace(b"\r\n", b"") and data.count(b"\r\n") == text.count("\r\n")


def test_fix_glob_never_widens_beyond_the_family():
    """With logs/tab1_<stamp>.log and logs/tab10_<stamp>.log shipped, a scaffold asserting
    logs/tab1.txt is rewritten to name tab1_<stamp>.log only -- never `tab1*.log`, which the
    engines would resolve to different files -- in the exists and read forms of all four
    engines; a directory line of a tree listing is no file entry."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        with open(os.path.join(ct, "logs", "tab10_20260101T000000Z.log"), "w") as fh:
            fh.write("other 0.999\n")
        tree = vs.CaseTree.from_case_dir(ct)
        exact, wide = "tab1_20260101T000000Z.log", "tab1*"
        for name, text in [
            ("g.do", ROOT_DO + 'confirm file "logs/tab1.txt"\ngen strL b = fileread("logs/tab1.txt")\n'),
            ("g.m", ORIG_M + "assert(exist('../logs/tab1.txt', 'file') == 2);\ntxt = fileread('../logs/tab1.txt');\n"),
            ("g.R", ROOT_R + 'stopifnot(file.exists("logs/tab1.txt"))\ntxt <- readLines("logs/tab1.txt")\n'),
            ("g.py", ROOT_PY + 'import os\nassert os.path.exists("logs/tab1.txt")\ntxt = open("logs/tab1.txt").read()\n'),
        ]:
            p = _write(tmp, name, text)
            new, rw, rf, _c = vs.fix_scaffold(p, tree)
            assert not rf and len(rw) == 2, (name, rf, rw)
            assert exact in new and wide not in new, (name, new)
            q = _write(tmp, "fixed_" + name, new)
            assert _counts(q, tree)["unshipped_receipt"] == 0, name
        tl = _write(tmp, "tree_dirs.txt", "cases/case_tree/logs/\ncases/case_tree/logs/present.log\ncases/case_tree/port/\n")
        t2 = vs.CaseTree.from_tree_list(tl, "case_tree")
        assert t2.files == {"logs/present.log"} and not t2.glob("logs/nothing*") and "logs/" not in t2.files


def test_fix_off_grid_literal_refused():
    """`round(share, 1) == 2.34` is unsatisfiable as written (2.34 is not on the 0.1 grid): fix
    refuses it (exit 2, nothing written) instead of turning it into a tolerance; an on-grid
    literal is still rewritten."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        p = _write(tmp, "offgrid.do", ROOT_DO + "scalar share = 2.31\nassert round(share, 1) == 2.34\n")
        _t, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert rf and not [r for r in rw if r[0] == "exact_double_eq"] and "grid" in rf[0][2], (rw, rf)   # C10 may offer its display
        r = subprocess.run([sys.executable, TOOL, "fix", p, "--case", ct, "--out", p + ".out"], capture_output=True, text=True)
        assert r.returncode == 2 and not os.path.exists(p + ".out") and "VERIFY-FIX-REFUSED" in r.stdout
        for name, text, want in [("ongrid.do", ROOT_DO + "scalar share = 2.31\nassert round(share, 0.1) == 2.3\n",
                                  "assert abs(round(share, 0.1) - 2.3) < 0.05"),
                                 ("ongrid.m", ORIG_M + "x = 0.72875;\nassert(round(x*10)/10 == 0.7);\n",
                                  "assert(abs(round(x*10)/10 - 0.7) < 0.05);"),
                                 ("ongrid.py", ROOT_PY + "x = 0.3241\nassert round(x, 2) == 0.32\n",
                                  "assert abs(round(x, 2) - 0.32) < 0.005")]:
            new, rw, rf, _c = vs.fix_scaffold(_write(tmp, name, text), tree)
            assert not rf and len([r for r in rw if r[0] == "exact_double_eq"]) == 1 and want in new, (name, rf, new)
        p = _write(tmp, "offgrid.m", ORIG_M + "x = 0.72875;\nassert(round(x*10)/10 == 0.73);\n")
        _t, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert rf and not [r for r in rw if r[0] == "exact_double_eq"]      # C10 may offer its display


def test_fix_import_glob_after_shebang_and_header():
    """A python scaffold with no import keeps its shebang on line 1 and its authored-not-run
    header block above the inserted `import glob`; the rewritten script executes."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        header = ("#!/usr/bin/env python3\n# verify.py was authored from the published tables and has NOT been executed.\n"
                  "# Run from the case folder root (cases/case_tree/):  python3 original/verify.py\n\n")
        p = _write(tmp, "noimport.py", header + 'txt = open("logs/tab1.txt").read()\nassert len(txt) >= 0\n')
        new, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf
        lines = new.split("\n")
        assert lines[0] == "#!/usr/bin/env python3", lines[:3]
        k = lines.index("import glob")
        assert k > 0 and all(l.startswith("#") or not l.strip() for l in lines[:k]), lines[:k + 1]
        assert "import glob" not in lines[0]
        q = _write(tmp, "noimport_fixed.py", new)
        assert subprocess.run([sys.executable, q], cwd=ct).returncode == 0


def test_power_tower_returns_promptly():
    """A `9^9^9` line must not hang the literal scan: check returns within 2 s (the power is
    bounded and the line is simply not literal-evaluable); in-bounds powers still evaluate."""
    with tempfile.TemporaryDirectory() as tmp:
        ct = _case_tree(tmp)
        tree = vs.CaseTree.from_case_dir(ct)
        p = _write(tmp, "tower.do", ROOT_DO + "assert 9^9^9 == 1.0\n")
        tl = _write(tmp, "tree.txt", "".join("cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        try:
            r = subprocess.run([sys.executable, TOOL, "check", p, "--tree-list", tl, "--case-token", "case_tree"],
                               capture_output=True, text=True, timeout=2)
        except subprocess.TimeoutExpired:
            assert False, "check hung on 9^9^9"
        assert r.returncode in (0, 1) and "VERIFY-CHECK-SUMMARY" in r.stdout and "Traceback" not in r.stdout + r.stderr, (
            r.returncode, r.stdout[-200:], r.stderr[-200:])
        p = _write(tmp, "pow.do", ROOT_DO + "assert 2^10 == 1024\nassert 2^10 == 1023\nassert 10^-2 == 0.01\n")
        res = vs.check_scaffold(p, [], tree=tree)
        assert res["counts"]["unsatisfiable"] == 1 and res["hits"]["unsatisfiable"][0][0] == 3, res["hits"]["unsatisfiable"]


def test_caret_is_xor_in_python_power_elsewhere():
    """python `(6 ^ 7) == 1` is true (exclusive or) and must not be reported; MATLAB / Stata / R
    `6^7 == 279936` (the power) stays CLEAN; the false forms in each reading still trip."""
    with tempfile.TemporaryDirectory() as tmp:
        tree = vs.CaseTree.from_case_dir(_case_tree(tmp))
        p = _write(tmp, "xor.py", ROOT_PY + "assert (6 ^ 7) == 1\nassert 6**7 == 279936\n")
        assert _counts(p, tree)["unsatisfiable"] == 0, vs.check_scaffold(p, [], tree=tree)["hits"]["unsatisfiable"]
        p = _write(tmp, "pow.m", ORIG_M + "assert(6^7 == 279936);\n")
        assert _counts(p, tree)["unsatisfiable"] == 0
        p = _write(tmp, "pow.do", ROOT_DO + "assert 6^7 == 279936\n")
        assert _counts(p, tree)["unsatisfiable"] == 0
        p = _write(tmp, "pow.R", ROOT_R + "stopifnot(6^7 == 279936)\n")
        assert _counts(p, tree)["unsatisfiable"] == 0
        p = _write(tmp, "xor_bad.py", ROOT_PY + "assert (6 ^ 7) == 279936\nassert 6**7 == 1\n")
        assert _counts(p, tree)["unsatisfiable"] == 2
        p = _write(tmp, "pow_bad.m", ORIG_M + "assert(6^7 == 1);\n")
        assert _counts(p, tree)["unsatisfiable"] == 1


def test_bare_mantissa_exponent_literal_trips():
    """`round(x, 2) == 1e-2` and `== 5e-3` are the same exact double equality as `== 0.01`:
    they trip exact_double_eq and fix rewrites them with the half-unit tolerance."""
    with tempfile.TemporaryDirectory() as tmp:
        tree = vs.CaseTree.from_case_dir(_case_tree(tmp))
        p = _write(tmp, "exp.py", ROOT_PY + "x = 0.0104\nassert round(x, 2) == 1e-2\nassert round(x, 3) == 1.0e-2\n"
                   "assert round(x, 3) == 5e-3 or True\n")
        res = vs.check_scaffold(p, [], tree=tree)
        assert res["counts"]["exact_double_eq"] == 3, res["hits"]["exact_double_eq"]
        new, rw, rf, _c = vs.fix_scaffold(p, tree)
        assert not rf and len([r for r in rw if r[0] == "exact_double_eq"]) == 3 and "abs(round(x, 2) - 1e-2) < 0.005" in new and "abs(round(x, 3) - 5e-3) < 0.0005" in new, new
        q = _write(tmp, "exp_fixed.py", new)
        assert _counts(q, tree)["exact_double_eq"] == 0
        p = _write(tmp, "exp.do", ROOT_DO + "assert round(x, 0.01) == 1e-2\n")
        assert _counts(p, tree)["exact_double_eq"] == 1


# ---- the receipts skeleton's --verify mode (WORKFLOW.md section 5: every verdict re-derives with one command;
# WORKFLOW.md section 5's two single-mode commands stay). The template sits beside the tool under test.
TEMPLATE = os.environ.get("VERIFY_RECEIPTS_PATH") or os.path.join(os.path.dirname(TOOL), "verify_receipts_template.py")


def _load_template():
    spec = importlib.util.spec_from_file_location("verify_receipts_template", TEMPLATE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_template(*args):
    return subprocess.run([sys.executable, TEMPLATE, "--selftest"] + list(args), capture_output=True, text=True, timeout=120)


def test_v1_receipts_template_verify_one_command():
    """`--selftest --verify` runs the positive mode and then the --negative control in one invocation:
    both modes' check lines, one verdict line per mode, one combined line, exit 0; the single-mode
    invocations exit 0 / 1 / 0 and print no VERIFY- line; `--verify` with `--negative` or
    `--emit-refs` is a usage error (2). A template that ignores the flag (exit 0, no verdict lines)
    does not pass."""
    r = _run_template("--verify")
    out = r.stdout.splitlines()
    assert r.returncode == 0 and "VERIFY-COMBINED PASS positive=PASS negative=TRIPPED exit=0" in out, (r.returncode, out[-6:])
    assert "VERIFY-POSITIVE PASS exit=0" in out and "VERIFY-NEGATIVE TRIPPED exit=1" in out, out[-6:]
    assert out.index("VERIFY-POSITIVE PASS exit=0") < out.index("VERIFY-NEGATIVE TRIPPED exit=1") < out.index("VERIFY-COMBINED PASS positive=PASS negative=TRIPPED exit=0")
    assert [l for l in out if l.startswith("RECEIPT-VERIFY toy_mean ")] == ["RECEIPT-VERIFY toy_mean PASS", "RECEIPT-VERIFY toy_mean FAIL"], out
    assert any(l.startswith("NEGATIVE-CONTROL TRIPPED as designed") for l in out), out
    heads = [l for l in out if l.startswith("==== verify:")]
    assert len(heads) == 3 and "positive" in heads[0] and "negative" in heads[1] and "verdicts" in heads[2], heads
    pos, neg, refs = _run_template(), _run_template("--negative"), _run_template("--emit-refs")
    assert pos.returncode == 0 and "VERIFY-" not in pos.stdout and pos.stdout.count("RECEIPT-VERIFY ") == 2, pos.stdout
    assert neg.returncode == 1 and "VERIFY-" not in neg.stdout and "NEGATIVE-CONTROL TRIPPED as designed" in neg.stdout, neg.stdout
    assert refs.returncode == 0 and json.loads(refs.stdout)["toy_n_even"] == 4, refs.stdout
    assert _run_template("--verify", "--negative").returncode == 2 and _run_template("--verify", "--emit-refs").returncode == 2


def test_v2_receipts_template_verify_fails_when_a_mode_fails():
    """In memory, on a loaded copy of the template: (i) NEGATIVE_MUST_TRIP emptied -> the control
    cannot trip as designed: VERIFY-NEGATIVE DEFECT, combined FAIL, exit 3; (ii) the must-trip set
    naming a check the mutation does not move -> DEFECT, exit 3; (iii) a reference value moved so the
    positive mode FAILs (the control still trips) -> combined FAIL, exit 1; (iv) the exit table of
    `combined_verdict` for the statuses a runner's child commands can return (2 = not staged wins over
    the rest; a control that exits 0 did not trip). The template must carry `run_verify`."""
    import contextlib
    import io
    mod = _load_template()
    assert hasattr(mod, "run_verify") and hasattr(mod, "combined_verdict"), "the template has no --verify mode (run_verify / combined_verdict absent)"
    archive = mod.load_archive_side(None, selftest=True)

    def verify():
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = mod.run_verify(archive)
        return rc, buf.getvalue().splitlines()

    rc, out = verify()
    assert rc == 0 and out[-1] == "VERIFY-COMBINED PASS positive=PASS negative=TRIPPED exit=0", (rc, out[-3:])
    keep = (set(mod.NEGATIVE_MUST_TRIP), dict(mod.REFS))
    try:
        mod.NEGATIVE_MUST_TRIP = set()                                              # (i)
        rc, out = verify()
        assert rc == 3 and "VERIFY-NEGATIVE DEFECT exit=3" in out and out[-1] == "VERIFY-COMBINED FAIL positive=PASS negative=DEFECT exit=3", (rc, out[-4:])
        assert any(l.startswith("NEGATIVE-CONTROL DEFECT: nothing declared to trip") for l in out), out
        mod.NEGATIVE_MUST_TRIP = {"toy_n_even"}                                     # (ii) the parity count ignores the shift
        rc, out = verify()
        assert rc == 3 and out[-1] == "VERIFY-COMBINED FAIL positive=PASS negative=DEFECT exit=3", (rc, out[-4:])
        mod.NEGATIVE_MUST_TRIP = set(keep[0])
        mod.REFS = dict(keep[1], toy_mean=keep[1]["toy_mean"] + 1.0)                # (iii)
        rc, out = verify()
        assert rc == 1 and "VERIFY-POSITIVE FAIL exit=1" in out and "VERIFY-NEGATIVE TRIPPED exit=1" in out \
            and out[-1] == "VERIFY-COMBINED FAIL positive=FAIL negative=TRIPPED exit=1", (rc, out[-4:])
    finally:
        mod.NEGATIVE_MUST_TRIP, mod.REFS = set(keep[0]), dict(keep[1])
    table = {(0, 1): (0, "PASS", "TRIPPED"), (0, 3): (3, "PASS", "DEFECT"), (0, 0): (3, "PASS", "DEFECT"), (1, 1): (1, "FAIL", "TRIPPED"),
             (1, 3): (1, "FAIL", "DEFECT"), (2, 1): (2, "NOT-STAGED", "TRIPPED"), (0, 2): (2, "PASS", "NOT-STAGED"), (2, 2): (2, "NOT-STAGED", "NOT-STAGED"),
             (1, 2): (2, "FAIL", "NOT-STAGED")}                                     # (iv)
    for (p, n), (code, pw, nw) in sorted(table.items()):
        got, lines = mod.combined_verdict(p, n)
        assert got == code and lines == ["VERIFY-POSITIVE %s exit=%d" % (pw, p), "VERIFY-NEGATIVE %s exit=%d" % (nw, n),
                                          "VERIFY-COMBINED %s positive=%s negative=%s exit=%d" % ("PASS" if code == 0 else "FAIL", pw, nw, code)], ((p, n), got, lines)


def test_v4_gen_emits_the_one_command_usage_and_the_runner_hook():
    """`gen` for matlab, stata, r and python emits the `--verify` usage block
    (the one command, the three verdict lines, the exit table, the two single modes kept) and the
    scaffold's runner hook line; the python scaffold reads `--negative` (every pin shifted past its
    tolerance in memory, every blocker flag cleared: every cell must FAIL) and `--verify` (both modes
    in one process, then VERIFY-POSITIVE / VERIFY-NEGATIVE / VERIFY-COMBINED off the receipts
    skeleton's combined_verdict, emitted byte for byte). `gen` must emit the usage line and the
    scaffold must read `--verify`."""
    vs = _load()
    tpl = _load_template()
    with tempfile.TemporaryDirectory() as tmp:
        case = os.path.join(tmp, "case_synthetic")
        os.makedirs(os.path.join(case, "ledger"))
        os.makedirs(os.path.join(case, "card"))
        _write(os.path.join(case, "ledger"), "ledger.json", json.dumps(vs._SELFTEST_LEDGER))
        _write(os.path.join(case, "card"), "database.md", vs._SELFTEST_DB)
        claims = vs.resolve_claims(case, {})
        marks = {"matlab": "% ", "stata": "* ", "r": "# ", "python": "# "}
        texts = {}
        for eng in ("matlab", "stata", "r", "python"):
            plans, cells, _d, _u = vs.plan_scaffolds(case, claims, [eng])
            texts[eng] = plans[0][2]
            lines = texts[eng].split("\n")
            m = marks[eng]
            assert m + "One command verifies the case folder (WORKFLOW.md 5): python3 port/run_all.py --verify" in lines, (eng, lines[:8])
            for verdict in ("VERIFY-POSITIVE PASS|FAIL|NOT-STAGED exit=<n>", "VERIFY-NEGATIVE TRIPPED|DEFECT|NOT-STAGED exit=<n>",
                            "VERIFY-COMBINED PASS|FAIL positive=<word> negative=<word> exit=<n>"):
                assert m + "  " + verdict in lines, (eng, verdict)
            assert any(l.startswith(m) and "python3 port/run_all.py and python3 port/run_all.py --negative stay" in l for l in lines), eng
            hook = [l for l in lines if l.startswith(m + "Runner hook:")]
            assert len(hook) == 1, (eng, hook)
            p = _write(tmp, "gen_verify." + {"matlab": "m", "stata": "do", "r": "R", "python": "py"}[eng], texts[eng])
            assert vs.check_scaffold(p, cells)["counts"]["verdict"] == "CLEAN", eng
        import inspect
        assert inspect.getsource(tpl.combined_verdict) in texts["python"]
        t = texts["python"].replace("got_c1 = float('nan')", "got_c1 = 0.24").replace("got_c2 = float('nan')", "got_c2 = 1.15").replace("shown_c3 = False", "shown_c3 = True")
        p = _write(tmp, "verify_filled.py", t)
        r = subprocess.run([sys.executable, p, "--verify"], capture_output=True, text=True, timeout=120)
        out = r.stdout.splitlines()
        assert r.returncode == 0 and out[-1] == "VERIFY-COMBINED PASS positive=PASS negative=TRIPPED exit=0", (r.returncode, out[-4:], r.stderr[-300:])
        assert "VERIFY-POSITIVE PASS exit=0" in out and "VERIFY-NEGATIVE TRIPPED exit=1" in out and "NEGATIVE-CONTROL TRIPPED as designed: 3 of 3 cells failed under the mutation" in out, out[-8:]
        r1 = subprocess.run([sys.executable, p], capture_output=True, text=True, timeout=120)
        r2 = subprocess.run([sys.executable, p, "--negative"], capture_output=True, text=True, timeout=120)
        assert r1.returncode == 0 and "VERIFY-OK" in r1.stdout and "VERIFY-COMBINED" not in r1.stdout, r1.stdout[-300:]
        assert r2.returncode == 1 and "NEGATIVE-CONTROL TRIPPED" in r2.stdout and " CONFIRMED " not in "".join(l for l in r2.stdout.splitlines() if l.startswith("VERIFY-CELL")), r2.stdout[-300:]
        r3 = subprocess.run([sys.executable, _write(tmp, "verify_unfilled.py", texts["python"]), "--verify"], capture_output=True, text=True, timeout=120)
        assert r3.returncode == 1 and r3.stdout.strip().splitlines()[-1] == "VERIFY-COMBINED FAIL positive=FAIL negative=TRIPPED exit=1", (r3.returncode, r3.stdout[-300:])


_CELL_LINE_RE = re.compile(r"^VERIFY-CELL (\S+) (CONFIRMED|CONTRADICTED) status=pin leg=pin:(differs|reproduces|nonrunnable) port=(\S+) "
                           r"printed=(\S+) parsed=(\S+) decimals=(\d+|-) detail=(.*)$")


def test_c3_verify_cell_line_is_the_one_grammar():
    """C3: every emitter prints the VERIFY-CELL line of the module's contract, the line grammar of
    `tools/verify/README.md` with the scaffold's own marks and the `status=` field after the mark:
    `CONFIRMED|CONTRADICTED status=pin leg=pin:<orientation> port=<value> printed=<print>
    parsed=<pin or interval> decimals=<d> detail=<key=value words>`, the fields in that order,
    `status=pin` on every line (the mark is the pin's: CONFIRMED = the engine's value confirms the
    recorded value in its orientation), never PASS or FAIL (the verify library's marks, where PASS
    means the port's value meets the print) and no `got=`, `want=` or `orientation=` field; the
    VERIFY-SUMMARY line counts `confirmed=` and `contradicted=`; the executed python scaffold's lines
    parse field by field: a computed cell carries the engine's value, the printed string at its
    decimals, the unrounded pin or the interval, and `tol= pin= print_same=` in detail; a nonrunnable
    cell carries `-` placeholders and `blocker_shown=` in detail; an engine value that formats to the
    published string reports `print_same=1` on a CONTRADICTED under `pin:differs`; an unfilled
    scaffold is CONTRADICTED on every cell."""
    with tempfile.TemporaryDirectory() as tmp:
        case = _synthetic_case(tmp)
        claims = vs.resolve_claims(case, {})
        order = (" status=pin ", " leg=pin:", " port=", " printed=", " parsed=", " decimals=", " detail=")
        texts = {}
        for eng in ("matlab", "stata", "r", "python"):
            plans, cells, _d, _u = vs.plan_scaffolds(case, claims, [eng])
            texts[eng] = plans[0][2]
            code = [l for l in texts[eng].split("\n") if "VERIFY-CELL " in l and not l.lstrip().startswith(("*", "%", "#"))]
            assert len(code) == 3, (eng, code)
            for l in code:
                pos = [l.find(w) for w in order]
                assert all(x > 0 for x in pos) and pos == sorted(pos), (eng, l)
                assert not re.search(r"\b(got|want|orientation)=", l), (eng, l)
                assert l.count(" detail=") == 1 and l.count(" leg=pin:") == 1 and l.count(" status=") == 1, (eng, l)
                assert re.search(r"\bstatus=pin leg=pin:", l) and not re.search(r"status=(REPRODUCED|DIFFERS)", l), (eng, l)
                assert not re.search(r"\b(PASS|FAIL)\b", l.split(" detail=")[0].replace("VERIFY-CELL", "")), (eng, l)
            summ = [l for l in texts[eng].split("\n") if "VERIFY-SUMMARY " in l and not l.lstrip().startswith(("*", "%", "#"))]
            assert len(summ) == 1 and " confirmed=" in summ[0] and " contradicted=" in summ[0] and " cells=" in summ[0] \
                and not re.search(r"\b(pass|fail)=", summ[0]), (eng, summ)
            nr = [l for l in code if "app_n_obs" in l]
            assert len(nr) == 1 and "status=pin leg=pin:nonrunnable port=- printed=- parsed=- decimals=- detail=blocker_shown=" in nr[0], (eng, nr)
            for vid in ("t1_c1_beta", "t1_c2_range"):
                l = [x for x in code if vid in x][0]
                assert " status=pin leg=pin:differs " in l and " decimals=2 " in l and " detail=tol=" in l and "pin=" in l and "print_same=" in l, (eng, l)
        t = texts["python"].replace("got_c1 = float('nan')", "got_c1 = 0.24").replace("got_c2 = float('nan')", "got_c2 = 1.15").replace("shown_c3 = False", "shown_c3 = True")
        r = subprocess.run([sys.executable, _write(tmp, "verify_fields.py", t)], capture_output=True, text=True, timeout=120)
        lines = [l for l in r.stdout.splitlines() if l.startswith("VERIFY-CELL ")]
        assert r.returncode == 0 and len(lines) == 3, (r.returncode, lines, r.stderr[-300:])
        got = {}
        for l in lines:
            m = _CELL_LINE_RE.match(l)
            assert m, l
            got[m.group(1)] = m.groups()
        assert got["t1_c1_beta"][1:] == ("CONFIRMED", "differs", "0.23999999999999999", "0.29", "0.24299999999999999", "2",
                                        "tol=0.005 pin=1 print_same=0"), got["t1_c1_beta"]
        assert got["t1_c2_range"][1:7] == ("CONFIRMED", "differs", "1.1499999999999999", "1.30", "[1.1200000000000001,1.1899999999999999]", "2") \
            and got["t1_c2_range"][7] == "tol=0.005 pin=1 print_same=0", got["t1_c2_range"]
        assert got["app_n_obs"][1:] == ("CONFIRMED", "nonrunnable", "-", "-", "-", "-", "blocker_shown=1"), got["app_n_obs"]
        for l in lines:
            words = _CELL_LINE_RE.match(l).group(8).split(" ")
            assert all(re.fullmatch(r"[a-z_]+=\S+", w) for w in words), l
        t2 = t.replace("vs_want = 0.243; vs_tol = 0.005", "vs_want = 0.291; vs_tol = 0.005").replace("got_c1 = 0.24", "got_c1 = 0.291")
        r2 = subprocess.run([sys.executable, _write(tmp, "verify_fields_same.py", t2)], capture_output=True, text=True, timeout=120)
        same = [l for l in r2.stdout.splitlines() if l.startswith("VERIFY-CELL t1_c1_beta ")]
        m2 = _CELL_LINE_RE.match(same[0]) if same else None
        assert r2.returncode != 0 and m2 and m2.group(2) == "CONTRADICTED" and m2.group(5) == "0.29" \
            and m2.group(8) == "tol=0.005 pin=1 print_same=1", (r2.returncode, same)
        r3 = subprocess.run([sys.executable, _write(tmp, "verify_fields_unfilled.py", texts["python"])], capture_output=True, text=True, timeout=120)
        unf = [_CELL_LINE_RE.match(l) for l in r3.stdout.splitlines() if l.startswith("VERIFY-CELL ")]
        assert r3.returncode != 0 and len(unf) == 3 and all(m and m.group(2) == "CONTRADICTED" for m in unf), (r3.returncode, r3.stdout[-400:])
        assert not any(re.search(r"\b(PASS|FAIL)\b", l) for l in r.stdout.splitlines() + r3.stdout.splitlines() if l.startswith("VERIFY-CELL ")), (r.stdout, r3.stdout)
        assert "VERIFY-SUMMARY case=case_synthetic leg=main confirmed=3 contradicted=0 cells=3" in r.stdout.splitlines() \
            and "VERIFY-SUMMARY case=case_synthetic leg=main confirmed=0 contradicted=3 cells=3" in r3.stdout.splitlines(), (r.stdout[-300:], r3.stdout[-300:])
        assert [m.group(4) for m in unf if m.group(1) == "t1_c1_beta"] == ["nan"], [m.group(0) for m in unf]


def test_coverage_refusal_names_each_validator_check_by_its_condition():
    """A booked claim with no cell in the ledger is refused (VERIFY-COVERAGE), and the refusal states the
    three ledger-validator checks that refuse such a card one clause each, as the validator fires them:
    C1 / C2 from the ledger alone (the booked section is not the earliest class member's; no member or
    one in another section), S21 against the chain function's derivation (`none` or the earliest member's
    section), S20 on a filled dependent cell only where the ledger holds no member at all, and S20 on the
    booked earliest cell itself with no S21 where the ledger holds no appearances at all (the chain then
    derives nothing, not `none`)."""
    with tempfile.TemporaryDirectory() as tmp:
        case = _synthetic_case(tmp)
        try:
            vs.plan_scaffolds(case, {"rd": "abstract", "nr": "none"}, ["python"])
            assert False, "a claim with no cell must be refused"
        except vs.Refusal as e:
            msg = str(e)
    assert msg.startswith("VERIFY-COVERAGE the booked claims (rd=abstract nr=none) have no cell in the ledger"), msg[:160]
    # the class counts are member rows, and the refusal says what C1 / C2 check of them: no appearance stating a
    # number in the booked section (a member row counted here can still be `no class member` to C1)
    assert "member rows in the ledger, none with an appearance stating a number in the booked section" in msg, msg[:400]
    assert "what C1 / C2 check" in msg and "in other sections" not in msg, msg[:400]
    clauses = [c.strip() for c in msg.split("three checks:", 1)[1].rstrip(")").split(";")]
    assert len(clauses) == 3, clauses
    c12, s21, s20 = clauses
    assert c12.startswith("C1 / C2 where") and "read from the ledger alone" in c12 and "no member, or the earliest in another section" in c12, c12
    assert s21.startswith("S21 where") and "chain function derives" in s21 and "`none` where it holds no member" in s21, s21
    assert s20.startswith("S20 where") and "holds no member at all" in s20 and "S21 names the derived value instead" in s20, s20
    assert "S20 on the booked earliest cell itself, with no S21, where the ledger holds no appearances at all" in s20, s20
    assert "not `none`" in s20, s20
    # the no-appearances clause against the sibling validator: a ledger with no appearances and a booked
    # earliest_rundifference draws S20 on that cell itself and no S21 (with appearances and a member in
    # another section, S21 names the derived section and no S20 fires on the cell)
    sib = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(TOOL))), "ledger")
    if os.path.exists(os.path.join(sib, "ledger_validate.py")):
        sys.path.insert(0, sib)
        try:
            import ledger_validate as lv
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as tmp:
            for strip_apps, want_s20, want_s21 in ((True, True, False), (False, False, True)):
                case = os.path.join(tmp, "case_%s" % ("noapp" if strip_apps else "apps"))
                os.makedirs(os.path.join(case, "ledger"))
                os.makedirs(os.path.join(case, "card"))
                led = json.loads(json.dumps(vs._SELFTEST_LEDGER))
                if strip_apps:
                    led["appearances"] = []
                with open(os.path.join(case, "ledger", "ledger.json"), "w") as fh:
                    json.dump(led, fh, indent=1)
                db = vs._SELFTEST_DB
                assert "| earliest_rundifference | body |" in db
                with open(os.path.join(case, "card", "database.md"), "w") as fh:
                    fh.write(db.replace("| earliest_rundifference | body |", "| earliest_rundifference | abstract |"))
                rep = lv.Report()
                lv.validate(case, rep)
                s20 = [e for e in rep.errors if e.startswith("S20 earliest_rundifference=")]
                s21 = [e for e in rep.errors if e.startswith("S21 earliest_rundifference booked")]
                assert bool(s20) is want_s20 and bool(s21) is want_s21, (strip_apps, s20, s21)


def test_print_kind_reads_the_sibling_readers_classifiers():
    """_print_kind names a refused bound print by the sibling validator's own classifiers -- its grammar
    for the phrase, its marker list for the negation -- and never by the stated-number rule, which reads
    `nothing above 5` as stating no number: a refused print that opens with a bound phrase and holds a
    marker of the sibling's list, or a bare `0` before the phrase, is `a negated bound print the reader
    refuses` (`nothing above 5`, `nowhere above 5`, `none exceed 5`, `0 estimates above 5`, and `nothing
    above five`, whose limit is a worded number); one refused for a word outside the sibling's after-word list or a second
    number is `a bound print the reader refuses` (`less than 1.2bn`, `less than 5 and twice that`, `less
    than 0.05 and 0.01`); `a number-word print` only when the sibling's stated-number rule classes the print
    a number word (`nine`); a bound the sibling reads is `a bound print`; an interval is `an interval print`."""
    if not vs.LEDGER_VALIDATE_SHARED:
        return                      # the sibling's classifiers are what the test reads
    for pub, kind in (("nothing above 5", "a negated bound print the reader refuses"),
                      ("nowhere above 5", "a negated bound print the reader refuses"),
                      ("none exceed 5", "a negated bound print the reader refuses"),
                      ("exceeds 5 in no case", "a negated bound print the reader refuses"),
                      # a bare `0` before the phrase is the sibling's marker too, and a worded limit is a limit
                      ("0 estimates above 5", "a negated bound print the reader refuses"),
                      ("nothing above five", "a negated bound print the reader refuses"),
                      ("none exceed nine", "a negated bound print the reader refuses"),
                      ("below nine", "a bound print the reader refuses"),
                      ("less than 1.2bn", "a bound print the reader refuses"),
                      ("below 1.7 bln", "a bound print the reader refuses"),
                      ("less than 5 and twice that", "a bound print the reader refuses"),
                      ("less than 0.05 and 0.01", "a bound print the reader refuses"),
                      ("<5 and 7", "a bound print the reader refuses"),
                      ("nine", "a number-word print"), ("two-thirds", "a number-word print"),
                      ("less than 0.05", "a bound print"), ("<0.05", "a bound print"),
                      ("between 10 and 20 percent", "an interval print"), ("(0.12, 0.34)", "an interval print"),
                      ("50 to 65", "an interval print")):
        assert vs._print_kind(pub) == kind, (pub, vs._print_kind(pub))


def test_coverage_refusal_names_a_bound_print_as_the_earliest_member():
    """When the earliest run-difference appearance in the booked section is a bound print (`less than
    0.05` beside a DIFFERS value), the class has a member there -- the chain function and the validator's
    C2 read a bound as a number stated, the card booking that section is consistent -- but the print reader
    reads no value to pin, so the coverage refusal says exactly that: a bound print at the named
    appearance, C1 / C2 holding as the validator states them (they refuse only where no class member
    states a number in the booked section), nothing to pin; it never says the ledger does not derive the
    claim. The member counts toward rd_class_total and is listed under rd_bound_prints; a number-word
    print and an interval print (`between 10 and 20 percent`, which is no bound) draw the same refusal,
    each under its own name, as do a negated bound print the reader refuses (`none exceed 5`: a bound
    phrase with a negation marker the grammar did not consume, never named an interval) and a bound print
    the reader refuses for a second limit (`less than 0.05 and 0.01`)."""
    sib = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(TOOL))), "ledger")
    for pub, kind in (("less than 0.05", "a bound print"), ("nine", "a number-word print"),
                      ("between 10 and 20 percent", "an interval print"),
                      ("none exceed 5", "a negated bound print the reader refuses"),
                      ("less than 0.05 and 0.01", "a bound print the reader refuses")):
        with tempfile.TemporaryDirectory() as tmp:
            case = _synthetic_case(tmp)
            led = json.loads(json.dumps(vs._SELFTEST_LEDGER))
            led["values"].insert(0, {"value_id": "abs_share", "label": "synthetic abstract share", "status": "DIFFERS",
                                     "vs_print_reason": "ALGORITHM", "reproduced": 0.07})
            led["appearances"].insert(0, {"appearance_id": "article_abstract_p1_1", "value_id": "abs_share",
                                          "doc": "article", "section": "abstract", "page": "1", "seq": 1,
                                          "element": "text", "location": "txt_p1_l1_n1", "detail": "the share", "published": pub, "inferential": []})
            with open(os.path.join(case, "ledger", "ledger.json"), "w") as fh:
                json.dump(led, fh, indent=1)
            claims = {"rd": "abstract", "nr": None}
            cells, diag = vs.claim_cells(case, claims)
            assert not [c for c in cells if c.claim == "rd"], cells
            assert diag["rd_class_total"] == 3, diag          # the two body members and the abstract's
            assert diag["rd_bound_prints"] == [("abs_share", "article_abstract_p1_1", pub)], diag
            try:
                vs.plan_scaffolds(case, claims, ["python"])
                assert False, "a claim grounded in a print with no value to pin must be refused"
            except vs.Refusal as e:
                msg = str(e)
            assert msg.startswith("VERIFY-COVERAGE the booked claims (rd=abstract nr=none) have no cell to pin"), msg[:200]
            assert ("the earliest run-difference appearance in the booked section is %s (value 'abs_share' at "
                    "'article_abstract_p1_1', published %r)" % (kind, pub)) in msg, msg[:400]
            assert "C1 / C2 hold and the ledger derives the booked section" in msg, msg
            assert "C1 / C2 refuse only where no class member states a number in the booked section" in msg, msg
            assert "the ledger does not derive the claim" not in msg, msg
            assert "nothing to scaffold" in msg, msg
            # the sibling validator agrees: the card booking the abstract draws no C2, S20 or S21 on the cell
            if os.path.exists(os.path.join(sib, "ledger_validate.py")):
                sys.path.insert(0, sib)
                try:
                    import ledger_validate as lv
                finally:
                    sys.path.pop(0)
                db = vs._SELFTEST_DB
                assert "| earliest_rundifference | body |" in db
                with open(os.path.join(case, "card", "database.md"), "w") as fh:
                    fh.write(db.replace("| earliest_rundifference | body |", "| earliest_rundifference | abstract |"))
                rep = lv.Report()
                lv.validate(case, rep)
                hits = [e for e in rep.errors if e.startswith(("C2 ", "S20 earliest_rundifference", "S21 earliest_rundifference"))]
                assert not hits, hits
    # a pinnable appearance beside the bound print in the booked section keeps its cell, and nothing is listed
    with tempfile.TemporaryDirectory() as tmp:
        case = _synthetic_case(tmp)
        led = json.loads(json.dumps(vs._SELFTEST_LEDGER))
        led["values"].insert(0, {"value_id": "abs_share", "label": "synthetic abstract share", "status": "DIFFERS",
                                 "vs_print_reason": "ALGORITHM", "reproduced": 0.07})
        led["appearances"].insert(0, {"appearance_id": "article_abstract_p1_1", "value_id": "abs_share",
                                      "doc": "article", "section": "abstract", "page": "1", "seq": 1,
                                      "element": "text", "location": "txt_p1_l1_n1", "detail": "the share", "published": "less than 0.05", "inferential": []})
        led["appearances"].insert(1, {"appearance_id": "article_abstract_p1_2", "value_id": "abs_share",
                                      "doc": "article", "section": "abstract", "page": "1", "seq": 2,
                                      "element": "text", "location": "txt_p1_l2_n1", "detail": "the share again", "published": "0.03", "inferential": []})
        with open(os.path.join(case, "ledger", "ledger.json"), "w") as fh:
            json.dump(led, fh, indent=1)
        cells, diag = vs.claim_cells(case, {"rd": "abstract", "nr": None})
        assert [c.value_id for c in cells if c.claim == "rd"] == ["abs_share"] and diag["rd_bound_prints"] == [], (cells, diag)


if __name__ == "__main__":
    names = [n for n in dir() if n.startswith("test_")]
    if sys.argv[1:]:
        names = [n for n in names if n in sys.argv[1:]]
        assert names, "no test named %s" % sys.argv[1:]
    for n in names:
        try:
            globals()[n]()
            print("TEST %-52s PASS" % n)
        except AssertionError as e:
            print("TEST %-52s FAIL -- %s" % (n, str(e)[:300]))
            sys.exit(1)
    print("TEST %d/%d pass" % (len(names), len(names)))
