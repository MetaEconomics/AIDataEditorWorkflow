# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""nbrun: a .ipynb's code cells run in one namespace, the log in JSON lines.

The tests check, against synthetic notebooks they write (no article
content): (1) the four-cell notebook -- a cell defining a variable, a cell
printing it, a markdown cell, a cell raising -- yields a header record (the
file's sha256, the running python's version, nbformat 4, the cell count) and
one record per cell whose index, source sha256, stdout, stderr and exception
fields are what the hand-derived values say (6 * 7 prints 42;
ValueError('boom') carries ename / evalue / traceback); (2) a `%` / `%%` / `!`
cell is refused by name with its cell index before any cell runs; (3) an
nbformat-3 notebook (and a notebook without the key) is refused by name;
(4) the documented small set: `%matplotlib inline` ignored, `%time` /
`%%time` stripped, each with a note; (5) `source` as a list of lines joins
with '' (the nbformat page); (6) the last-expression result and the `;`
suppression; (7) `--cells`, `--cwd`, the default cwd, no `__file__`, stop /
continue on error, a SystemExit inside a cell, the exit codes and the
one-line summary through the CLI; (8) a kernel or language other
than python in the notebook metadata refused by name before any cell runs
(exit 2 on the command line, no log) and a notebook with no such metadata
running; a magic line inside a string literal kept byte for byte when the
cell's real magics are stripped, and a `%` on a bracket continuation line
left as python; a log destination that cannot be written refused by name;
a code cell without `source` refused; `code_index` counted over the whole
notebook under `--cells`; a SyntaxError naming its cell; the `%%time`
refusal naming the first-line form. Outside the tool's scope: any Jupyter kernel behaviour
(no kernel runs here; display / rich outputs, other magics, `?` help, `$`
expansion). Documented-standard (the nbformat and IPython pages cited in nbrun.py).
"""
import hashlib
import json
import re
import os
import subprocess
import sys

import pytest

from conftest import NBRUN_PY, code, markdown, read_log, write_nb


def cells_of(log):
    return [r for r in read_log(log) if r["record"] == "cell"]


def four_cell(d):
    return write_nb(os.path.join(d, "four.ipynb"), [
        code("x = 6 * 7\n"),
        code(["print(x)\n"]),
        markdown("# a heading\n\nprose\n"),
        code("raise ValueError('boom')\n"),
    ])


def test_four_cell_log_records(nbrun, tmp_path):
    nb = four_cell(str(tmp_path))
    log = str(tmp_path / "four.nbrun.log")
    assert nbrun.run_notebook(nb, log_path=log) == 1
    recs = read_log(log)
    head = recs[0]
    assert head["record"] == "header" and head["tool"] == "nbrun"
    with open(nb, "rb") as fh:
        assert head["notebook_sha256"] == hashlib.sha256(fh.read()).hexdigest()
    assert head["python"] == sys.version
    assert head["nbformat"] == 4 and head["nbformat_minor"] == 5
    assert head["cell_count"] == 4 and head["code_cell_count"] == 3
    assert head["timed_runs"] == 1
    cells = [r for r in recs if r["record"] == "cell"]
    assert [r["index"] for r in cells] == [0, 1, 2, 3]
    assert [r["cell_type"] for r in cells] == ["code", "code", "markdown", "code"]
    assert [r["status"] for r in cells] == ["ok", "ok", "skipped", "error"]
    assert cells[0]["stdout"] == "" and cells[0]["stderr"] == ""
    assert cells[0]["exception"] is None and cells[0]["result"] is None
    assert cells[0]["source_sha256"] == hashlib.sha256(b"x = 6 * 7\n").hexdigest()
    assert cells[1]["stdout"] == "42\n" and cells[1]["stderr"] == ""
    assert "wall_seconds" not in cells[2] and "stdout" not in cells[2]
    exc = cells[3]["exception"]
    assert exc["ename"] == "ValueError" and exc["evalue"] == "boom"
    assert isinstance(exc["traceback"], list)
    assert exc["traceback"][-1].rstrip("\n") == "ValueError: boom"
    joined = "".join(exc["traceback"])
    assert not re.search(r'File "/', joined) and "nbrun.py" not in joined, joined   # no absolute machine path in any File line; none of the runner's own frames

    assert "<cwd>" in joined or 'File "<cell' in joined or "<string>" in joined, joined
    for r in (cells[0], cells[1], cells[3]):
        assert isinstance(r["wall_seconds"], float) and r["wall_seconds"] >= 0.0
    tail = recs[-1]
    assert tail["record"] == "summary"
    assert (tail["cells_run"], tail["cells_ok"], tail["cells_failed"]) == (3, 2, 1)
    assert tail["exit_code"] == 1
    assert all(r["record"] in ("header", "cell", "summary") for r in recs)


def test_stop_on_error_default_and_continue(nbrun, tmp_path):
    nb = write_nb(str(tmp_path / "three.ipynb"), [
        code("a = 1\n"), code("raise RuntimeError('halt')\n"),
        code("print('after')\n")])
    log = str(tmp_path / "s.log")
    assert nbrun.run_notebook(nb, log_path=log) == 1
    assert [r["status"] for r in cells_of(log)] == ["ok", "error", "not_run"]
    log2 = str(tmp_path / "c.log")
    assert nbrun.run_notebook(nb, log_path=log2, stop_on_error=False) == 1
    cells = cells_of(log2)
    assert [r["status"] for r in cells] == ["ok", "error", "ok"]
    assert cells[2]["stdout"] == "after\n"


@pytest.mark.parametrize("src, name", [
    ("%%bash\necho hi\n", "%%bash"),
    ("%load_ext autoreload\n", "%load_ext"),
    ("!ls\n", "!ls"),
    ("y = 2\n%timeit y + 1\n", "%timeit"),
    ("%matplotlib notebook\n", "%matplotlib notebook"),
    ("  %run other.ipynb\n", "%run"),
])
def test_magic_refused_by_name_before_any_cell_runs(nbrun, tmp_path, src, name):
    marker = tmp_path / "ran.txt"
    nb = write_nb(str(tmp_path / "m.ipynb"), [
        code("open(%r, 'w').write('ran')\n" % str(marker)), code(src)])
    with pytest.raises(nbrun.NotebookRefused) as ei:
        nbrun.run_notebook(nb, log_path=str(tmp_path / "m.log"))
    assert name in str(ei.value) and "cell 1" in str(ei.value)
    assert not marker.exists()


def test_percent_inside_brackets_or_strings_is_python(nbrun, tmp_path):
    nb = write_nb(str(tmp_path / "pct.ipynb"), [
        code("a, b = 7, 4\nc = (a\n     % b)\nprint(c)\n"),
        code("s = '''\n%time not a magic\n'''\nprint(len(s.splitlines()))\n")])
    log = str(tmp_path / "pct.log")
    assert nbrun.run_notebook(nb, log_path=log) == 0
    cells = cells_of(log)
    assert cells[0]["stdout"] == "3\n" and cells[0]["notes"] == []
    assert cells[1]["stdout"] == "2\n" and cells[1]["notes"] == []


@pytest.mark.parametrize("nbf, extra, name", [
    (3, {"worksheets": []}, "nbformat 3"),
    (5, {}, "nbformat 5"),
    ("4", {}, "nbformat '4'"),
])
def test_other_nbformat_versions_refused_by_name(nbrun, tmp_path, nbf, extra, name):
    p = str(tmp_path / "v.ipynb")
    d = {"cells": [code("x = 1\n")], "metadata": {}, "nbformat": nbf,
         "nbformat_minor": 0}
    d.update(extra)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(d, fh)
    with pytest.raises(nbrun.NotebookRefused) as ei:
        nbrun.run_notebook(p, log_path=str(tmp_path / "v.log"))
    assert name in str(ei.value)


def test_missing_nbformat_key_and_non_json_refused(nbrun, tmp_path):
    p = str(tmp_path / "k.ipynb")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump({"cells": []}, fh)
    with pytest.raises(nbrun.NotebookRefused, match="nbformat"):
        nbrun.run_notebook(p, log_path=str(tmp_path / "k.log"))
    q = str(tmp_path / "q.ipynb")
    with open(q, "w", encoding="utf-8") as fh:
        fh.write("not json\n")
    with pytest.raises(nbrun.NotebookRefused, match="JSON"):
        nbrun.run_notebook(q, log_path=str(tmp_path / "q.log"))


def test_documented_magics_stripped_with_notes(nbrun, tmp_path):
    nb = write_nb(str(tmp_path / "d.ipynb"), [
        code("%matplotlib inline\nz = 5\n"),
        code("%time z = z + 1\n"),
        code("%%time\nprint(z)\n"),
    ])
    log = str(tmp_path / "d.log")
    assert nbrun.run_notebook(nb, log_path=log) == 0
    cells = cells_of(log)
    assert cells[0]["notes"] == [
        "line 1: '%matplotlib inline' ignored (no figure backend here)"]
    assert cells[1]["notes"] == [
        "line 1: '%time' stripped, the statement kept"]
    assert cells[2]["notes"] == [
        "line 1: '%%time' stripped (the record's wall_seconds is the timing)"]
    assert cells[2]["stdout"] == "6\n" and cells[1]["stdout"] == ""
    assert cells[0]["source_sha256"] == hashlib.sha256(
        b"%matplotlib inline\nz = 5\n").hexdigest()


def test_source_list_of_lines_joined_with_nothing(nbrun, tmp_path):
    nb = write_nb(str(tmp_path / "l.ipynb"), [
        code(["def f(n):\n", "    return n * 2\n"]), code(["print(f(21))"])])
    log = str(tmp_path / "l.log")
    assert nbrun.run_notebook(nb, log_path=log) == 0
    cells = cells_of(log)
    assert cells[1]["stdout"] == "42\n"
    assert cells[0]["source_sha256"] == hashlib.sha256(
        b"def f(n):\n    return n * 2\n").hexdigest()


def test_last_expression_result_and_semicolon(nbrun, tmp_path):
    nb = write_nb(str(tmp_path / "r.ipynb"), [
        code("w = [1, 2]\nw\n"), code("w;\n"), code("print('p')\nlen(w)\n"),
        code("w = 3\n"), code("None\n"), code("'text'  # a comment\n")])
    log = str(tmp_path / "r.log")
    assert nbrun.run_notebook(nb, log_path=log) == 0
    cells = cells_of(log)
    assert [r["result"] for r in cells] == [
        "[1, 2]", None, "2", None, None, "'text'"]
    assert cells[2]["stdout"] == "p\n"


def test_stderr_captured_separately(nbrun, tmp_path):
    nb = write_nb(str(tmp_path / "e.ipynb"), [
        code("import sys\nsys.stderr.write('warn\\n')\nprint('out')\n")])
    log = str(tmp_path / "e.log")
    assert nbrun.run_notebook(nb, log_path=log) == 0
    c = cells_of(log)[0]
    assert c["stdout"] == "out\n" and c["stderr"] == "warn\n"


def test_systemexit_in_a_cell_is_recorded_not_propagated(nbrun, tmp_path):
    nb = write_nb(str(tmp_path / "x.ipynb"), [
        code("raise SystemExit(3)\n"), code("print('never')\n")])
    log = str(tmp_path / "x.log")
    assert nbrun.run_notebook(nb, log_path=log) == 1
    cells = cells_of(log)
    assert cells[0]["exception"]["ename"] == "SystemExit"
    assert cells[1]["status"] == "not_run"


def test_cells_range_is_notebook_index(nbrun, tmp_path):
    nb = write_nb(str(tmp_path / "g.ipynb"), [
        code("q = 1\n"), markdown("m\n"), code("q = q + 10\n"),
        code("print(q)\n"), code("raise SystemExit(3)\n")])
    log = str(tmp_path / "g.log")
    assert nbrun.run_notebook(nb, log_path=log, cells=(0, 3)) == 0
    recs = read_log(log)
    assert recs[0]["cells_selected"] == "0-3" and recs[0]["cell_count"] == 5
    cells = [r for r in recs if r["record"] == "cell"]
    assert [r["index"] for r in cells] == [0, 1, 2, 3]
    assert cells[3]["stdout"] == "11\n"
    with pytest.raises(nbrun.NotebookRefused, match="cells"):
        nbrun.run_notebook(nb, log_path=log, cells=(3, 9))
    with pytest.raises(nbrun.NotebookRefused, match="cells"):
        nbrun.run_notebook(nb, log_path=log, cells=(2, 1))


def test_default_cwd_is_notebook_dir_and_no_file_name(nbrun, tmp_path, monkeypatch):
    sub = tmp_path / "nbdir"
    sub.mkdir()
    other = tmp_path / "elsewhere"
    other.mkdir()
    monkeypatch.chdir(str(other))
    nb = write_nb(str(sub / "c.ipynb"), [
        code("import os\nprint(os.path.basename(os.getcwd()))\n"
             "print('__file__' in globals())\nprint(__name__)\n"),
        code("open('made.txt', 'w').write('x')\n")])
    log = str(tmp_path / "c.log")
    assert nbrun.run_notebook(nb, log_path=log) == 0
    c = cells_of(log)[0]
    assert c["stdout"] == "nbdir\nFalse\n__main__\n"
    assert (sub / "made.txt").exists() and not (other / "made.txt").exists()
    assert os.path.basename(os.getcwd()) == "elsewhere"
    log2 = str(tmp_path / "c2.log")
    assert nbrun.run_notebook(nb, log_path=log2, cwd=str(other)) == 0
    assert (other / "made.txt").exists()
    assert cells_of(log2)[0]["stdout"].startswith("elsewhere\n")


def test_cli_summary_line_and_exit_codes(tmp_path):
    nb = four_cell(str(tmp_path))
    log = str(tmp_path / "cli.log")
    p = subprocess.run([sys.executable, NBRUN_PY, nb, "--log", log],
                       capture_output=True, text=True)
    assert p.returncode == 1
    lines = p.stdout.strip().splitlines()
    assert len(lines) == 1, p.stdout
    assert lines[0].startswith(
        "nbrun: four.ipynb cells=4 code=3 run=3 ok=2 failed=1 skipped=1")
    assert "exit=1" in lines[0] and os.path.exists(log)
    p = subprocess.run([sys.executable, NBRUN_PY, nb, "--log", log,
                        "--stop-on-error"], capture_output=True, text=True)
    assert p.returncode == 1
    bad = write_nb(str(tmp_path / "bad.ipynb"), [code("!pwd\n")])
    p = subprocess.run([sys.executable, NBRUN_PY, bad],
                       capture_output=True, text=True)
    assert p.returncode == 2 and "!pwd" in p.stderr and "cell 0" in p.stderr
    ok = write_nb(str(tmp_path / "ok.ipynb"), [code("print(1)\n")])
    p = subprocess.run([sys.executable, NBRUN_PY, ok, "--continue-on-error"],
                       capture_output=True, text=True)
    assert p.returncode == 0 and "exit=0" in p.stdout
    assert os.path.exists(str(tmp_path / "ok.nbrun.log"))
    p = subprocess.run([sys.executable, NBRUN_PY, ok, "--cells", "0-0",
                        "--cwd", str(tmp_path)], capture_output=True, text=True)
    assert p.returncode == 0
    p = subprocess.run([sys.executable, NBRUN_PY, str(tmp_path / "none.ipynb")],
                       capture_output=True, text=True)
    assert p.returncode == 2 and "none.ipynb" in p.stderr
    p = subprocess.run([sys.executable, NBRUN_PY], capture_output=True, text=True)
    assert p.returncode == 2


def test_library_raised_exception_names_no_machine_path(tmp_path):
    # a cell raising inside a library (json here: its frames sit under the interpreter's own tree) -- every File clause scrubbed
    nb = {"nbformat": 4, "nbformat_minor": 5, "metadata": {}, "cells": [
        {"cell_type": "code", "metadata": {}, "source": ["import json\n", "json.loads('{bad json')\n"], "outputs": [], "execution_count": None}]}
    p = tmp_path / "lib.ipynb"; p.write_text(json.dumps(nb)); log = tmp_path / "lib.log"
    rc = subprocess.run([sys.executable, NBRUN_PY, str(p), "--log", str(log)], capture_output=True, text=True).returncode
    assert rc != 0
    recs = [json.loads(l) for l in log.read_text().splitlines() if l.strip()]
    exc = [r for r in recs if r.get("exception")][0]["exception"]
    joined = "".join(exc["traceback"])
    assert "JSONDecodeError" in joined and 'File "<path>/' in joined and not re.search(r'File "/', joined), joined


# The kernel and language metadata below is synthetic, typed here; no notebook file of any deposit is read.

R_META = {"kernelspec": {"display_name": "R", "language": "R", "name": "ir"},
          "language_info": {"name": "R", "version": "4.3.1"}}


@pytest.mark.parametrize("meta, names", [
    (R_META, ("'R'", "'ir'")),
    ({"kernelspec": {"name": "julia-1.9", "display_name": "Julia 1.9"}},
     ("'julia-1.9'",)),
    ({"language_info": {"name": "R"}}, ("'R'", "language_info")),
    ({"kernelspec": {"name": "python3", "display_name": "Python 3",
                    "language": "python"}, "language_info": {"name": "q"}},
     ("'q'",)),
])
def test_non_python_kernel_refused_by_name_before_any_cell_runs(
        nbrun, tmp_path, meta, names):
    marker = tmp_path / "ran.txt"
    nb = write_nb(str(tmp_path / "k.ipynb"), [
        code("open(%r, 'w').write('ran')\n" % str(marker)),
        code("summary(cars)\n")], metadata=meta)
    log = tmp_path / "k.log"
    with pytest.raises(nbrun.NotebookRefused) as ei:
        nbrun.run_notebook(nb, log_path=str(log))
    for n in names:
        assert n in str(ei.value), str(ei.value)
    assert "python" in str(ei.value)
    assert not marker.exists() and not log.exists()


def test_r_kernel_notebook_exit_2_on_the_command_line_no_log(tmp_path):
    nb = write_nb(str(tmp_path / "r.ipynb"), [code("x <- 1\n")],
                  metadata=R_META)
    p = subprocess.run([sys.executable, NBRUN_PY, nb], capture_output=True,
                       text=True, cwd=str(tmp_path))
    assert p.returncode == 2, (p.returncode, p.stderr)
    assert "'ir'" in p.stderr and "'R'" in p.stderr
    assert "Traceback" not in p.stderr and p.stdout == ""
    assert not (tmp_path / "r.nbrun.log").exists()


@pytest.mark.parametrize("meta", [
    "absent", {},
    {"kernelspec": {"name": "python3", "display_name": "Python 3"}},
    {"kernelspec": {"name": "conda-env-work-py",
                    "display_name": "Python [conda env:work]"}},
])
def test_notebook_without_language_metadata_runs_as_python(nbrun, tmp_path, meta):
    nb = write_nb(str(tmp_path / "n.ipynb"), [code("print(2 + 2)\n")],
                  metadata=meta)
    with open(nb, encoding="utf-8") as fh:
        assert ("metadata" in json.load(fh)) == (meta != "absent")
    log = str(tmp_path / "n.log")
    assert nbrun.run_notebook(nb, log_path=log) == 0
    recs = read_log(log)
    assert recs[0]["language"] is None
    assert recs[0]["kernel"] == (meta.get("kernelspec", {}).get("name")
                                 if isinstance(meta, dict) else None)
    assert cells_of(log)[0]["stdout"] == "4\n"


def test_magic_line_inside_a_string_survives_when_the_cell_is_stripped(
        nbrun, tmp_path):
    # the cell does not parse (%time opens it), so the documented forms are
    # stripped -- but only on lines the tokenizer shows opening a logical
    # line: the '%matplotlib inline' line sits inside the triple-quoted
    # string and is text, kept byte for byte, with no note about it
    text = "\n%matplotlib inline\nthis is prose\n"
    nb = write_nb(str(tmp_path / "s.ipynb"), [
        code("%time n = 3\ns = '''" + text + "'''\ns\n"),
        code("print(len(s.splitlines()), n)\n")])
    log = str(tmp_path / "s.log")
    assert nbrun.run_notebook(nb, log_path=log) == 0
    cells = cells_of(log)
    assert cells[0]["result"] == repr(text)
    assert cells[0]["notes"] == ["line 1: '%time' stripped, the statement kept"]
    assert cells[1]["stdout"] == "3 3\n"
    recs = read_log(log)
    assert recs[0]["language"] == "python" and recs[0]["kernel"] == "python3"


def test_percent_on_a_bracket_continuation_line_is_python_not_a_magic(
        nbrun, tmp_path):
    # '%time' on a physical line that continues an open bracket does not open
    # a logical line: it is python (a SyntaxError, recorded), never stripped
    nb = write_nb(str(tmp_path / "b.ipynb"), [code("t = (1 +\n%time 2)\n")])
    log = str(tmp_path / "b.log")
    assert nbrun.run_notebook(nb, log_path=log) == 1
    c = cells_of(log)[0]
    assert c["status"] == "error" and c["notes"] == []
    assert c["exception"]["ename"] == "SyntaxError"


def test_log_under_a_missing_directory_refused_by_name_exit_2(nbrun, tmp_path):
    marker = tmp_path / "ran.txt"
    nb = write_nb(str(tmp_path / "w.ipynb"), [
        code("open(%r, 'w').write('ran')\n" % str(marker))])
    rel = os.path.join("logs", "original_run.log")   # logs/ does not exist yet
    p = subprocess.run([sys.executable, NBRUN_PY, "w.ipynb", "--log", rel],
                       capture_output=True, text=True, cwd=str(tmp_path))
    assert p.returncode == 2, (p.returncode, p.stderr)
    assert rel in p.stderr and "refused" in p.stderr
    assert "Traceback" not in p.stderr and str(tmp_path) not in p.stderr
    assert not marker.exists() and p.stdout == ""
    with pytest.raises(nbrun.NotebookRefused, match="original_run.log"):
        nbrun.run_notebook(nb, log_path=str(tmp_path / rel))
    assert not marker.exists()
    (tmp_path / "logs").mkdir()
    assert nbrun.run_notebook(nb, log_path=str(tmp_path / rel)) == 0
    assert marker.exists() and (tmp_path / rel).exists()


def test_code_cell_without_source_refused_by_name(nbrun, tmp_path):
    p = str(tmp_path / "ns.ipynb")
    bare = {"cell_type": "code", "metadata": {}, "outputs": [],
            "execution_count": None}
    with open(p, "w", encoding="utf-8") as fh:
        json.dump({"cells": [code("x = 1\n"), bare], "metadata": {},
                   "nbformat": 4, "nbformat_minor": 5}, fh)
    with pytest.raises(nbrun.NotebookRefused) as ei:
        nbrun.run_notebook(p, log_path=str(tmp_path / "ns.log"))
    assert "cell 1" in str(ei.value) and "source" in str(ei.value)
    assert not (tmp_path / "ns.log").exists()


def test_code_index_counts_the_whole_notebook_under_cells(nbrun, tmp_path):
    nb = write_nb(str(tmp_path / "ci.ipynb"), [
        code("a = 1\n"), markdown("m\n"), code("a = 2\n"), code("print(a)\n")])
    log = str(tmp_path / "ci.log")
    assert nbrun.run_notebook(nb, log_path=log, cells=(1, 3)) == 0
    cells = cells_of(log)
    assert [r["index"] for r in cells] == [1, 2, 3]
    assert [r["code_index"] for r in cells] == [None, 1, 2]
    assert cells[2]["stdout"] == "2\n"


def test_syntax_error_evalue_names_the_cell_not_unknown(nbrun, tmp_path):
    nb = write_nb(str(tmp_path / "se.ipynb"), [code("y = 1\n"), code("x = = 1\n")])
    log = str(tmp_path / "se.log")
    assert nbrun.run_notebook(nb, log_path=log) == 1
    exc = cells_of(log)[1]["exception"]
    assert exc["ename"] == "SyntaxError"
    assert "<cell 1>" in exc["evalue"] and "<unknown>" not in exc["evalue"]
    assert "<unknown>" not in "".join(exc["traceback"])


def test_cell_magic_time_off_the_first_line_refusal_says_first_line(
        nbrun, tmp_path):
    nb = write_nb(str(tmp_path / "tt.ipynb"), [code("x = 1\n%%time\ny = 2\n")])
    with pytest.raises(nbrun.NotebookRefused) as ei:
        nbrun.run_notebook(nb, log_path=str(tmp_path / "tt.log"))
    msg = str(ei.value)
    assert "'%%time'" in msg and "line 2" in msg and "first line" in msg


def test_cwd_directory_that_cannot_be_entered_refused_by_name_no_log(nbrun, tmp_path):
    """A --cwd directory that exists but cannot be entered (mode 000) is a
    refusal by name -- exit 2 on the command line, the directory as given
    and "refused" on stderr, no traceback, no machine path -- and no log
    file is created, because the log is opened only after the cwd moves;
    in-process the refusal is raised and the caller's cwd is unchanged.
    Skipped when the mode is not honoured (root, or a filesystem that
    ignores it), with the reason."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        pytest.skip("running as root: a mode-000 directory is enterable")
    locked = tmp_path / "locked"
    locked.mkdir()
    os.chmod(str(locked), 0)
    try:
        if os.access(str(locked), os.X_OK):
            pytest.skip("mode 000 not honoured here: the directory is still enterable")
        marker = tmp_path / "ran.txt"
        nb = write_nb(str(tmp_path / "w.ipynb"), [
            code("open(%r, 'w').write('ran')\n" % str(marker))])
        log_cli = "w_cli.log"                         # relative to the subprocess's cwd (tmp_path)
        p = subprocess.run([sys.executable, NBRUN_PY, "w.ipynb", "--cwd", "locked",
                            "--log", log_cli],
                           capture_output=True, text=True, cwd=str(tmp_path))
        assert p.returncode == 2, (p.returncode, p.stderr)
        assert "locked" in p.stderr and "refused" in p.stderr
        assert "Traceback" not in p.stderr and str(tmp_path) not in p.stderr
        assert not (tmp_path / log_cli).exists()      # opened after the chdir: nothing left behind
        assert not marker.exists() and p.stdout == ""
        before = os.getcwd()
        log_lib = tmp_path / "w_lib.log"
        with pytest.raises(nbrun.NotebookRefused, match="locked"):
            nbrun.run_notebook(nb, cwd=str(locked), log_path=str(log_lib))
        assert os.getcwd() == before
        assert not log_lib.exists() and not marker.exists()
    finally:
        os.chmod(str(locked), 0o700)                  # so pytest can remove its tmp_path
