#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""nbrun -- run a Jupyter notebook's code cells in order under the current
python, without jupyter, and record what each cell did in a JSON-lines log.

    python3 nbrun.py <notebook.ipynb> [--cwd DIR] [--log FILE]
                     [--stop-on-error | --continue-on-error] [--cells a-b]

A runner, not a kernel. The notebook file is read as JSON with the standard
library alone (no jupyter, ipykernel, nbformat or IPython package at run time);
the code cells are executed in document order in ONE shared namespace by
`exec` with a fresh module globals (`__name__` = "__main__", no `__file__`);
stdout, stderr, the last expression's repr and any exception are captured per
cell; the log is JSON lines (one header record, one record per cell in the
selected range, one summary record). Nothing of a kernel's display machinery
exists here: no rich MIME outputs, no figures, no widgets, and no IPython magic
beyond the three documented forms below.

The reading, with where
-----------------------
* The notebook file: the format description page of the nbformat
  documentation (the page headed The Notebook file format,
  https://nbformat.readthedocs.io/en/latest/format_description.html), whose
  rules this item restates in this module's own words, section by section.
  Top-level structure (that section of the page): a notebook is a dictionary
  whose few keys are metadata (a dict), nbformat and nbformat_minor
  (integers) and cells (a list). Cell types (that section): every cell
  carries cell_type, metadata and source, the source being one string or a
  list of strings; a markdown cell holds body text written in markdown; a
  raw cell holds content that nbconvert is to pass through unmodified; a
  code cell -- the page calls code cells the notebook's primary content --
  holds source in the language of the notebook's kernel together with the
  list of outputs that running it produced, plus an execution_count that is
  an integer or null. Multi-line strings (the same section): on disk such a
  string may be stored split into a list of strings, and a reader joins the
  pieces with no separator. The page's error output carries ename (the
  exception's name, a string), evalue (its value, a string) and traceback
  (a list), and its stream output a name (stdout or stderr) and the text:
  this log's exception and stream fields take those names. The page
  documents nbformat 4 (the nbformat value of its top-level example); every
  other value is refused by name.
* Magics and shell escapes, per the IPython tutorial page
  (https://ipython.readthedocs.io/en/stable/interactive/tutorial.html),
  the three prefixes it describes: one % opens a line magic, an IPython
  command of its own rather than Python; %% opens a cell magic, which
  takes the whole cell; ! opens a shell command, the rest of the line
  going to the operating system. They are
  IPython's, not python's: a cell carrying one is refused by name with its
  cell index, before any cell runs, except the three forms next.
* The documented small set, each restated from its entry on the IPython
  built-in magics page
  (https://ipython.readthedocs.io/en/stable/interactive/magics.html):
  `%matplotlib inline` (the page's %matplotlib entry: the form that turns on
  the inline figure backend inside the notebook) is ignored with a note --
  there is no figure backend here, and a later plotting call does whatever
  the installed library does without a display; `%time` (the page's %time
  entry: it times the execution of one Python statement or expression) is
  stripped and the statement kept; `%%time` (the same entry: in cell mode
  the cell body is what gets timed) is stripped from the first line; each
  with a note and no timing report (the record's wall_seconds is the
  timing).
* The last expression: IPython's `InteractiveShell.ast_node_interactivity`,
  which the IPython terminal options page
  (https://ipython.readthedocs.io/en/stable/config/options/terminal.html)
  documents as the setting naming which nodes of a cell are run
  interactively, i.e. get their expression output displayed -- one of all,
  last, last_expr, none or last_expr_or_assign, last_expr by default. When a
  cell's last statement is a bare
  expression it is evaluated on its own and `repr(value)` is the record's
  `result` (null for None); a cell whose last non-blank line, stripped of
  its surrounding whitespace, ends with the character `;` records null, the
  notebook convention for suppressing the display. The test is on that
  line's text, not on its tokens, so a trailing comment counts: `x  # done;` and a
  comment-only last line ending in `;` suppress the result here, `x;  # done`
  does not. This is
  repr(), not a display formatter's text/plain, and no other MIME type
  exists.

Port choices (not pinned by the pages; recorded here and tested)
----------------------------------------------------------------
* Python only, read from the notebook's own metadata. The format description
  page's notebook-level metadata is all optional; it carries a language_info
  dict whose `name` is the kernel's programming language and a kernelspec
  dict (the kernel's `name` and `display_name`, and the `language` Jupyter
  copies from the kernel spec -- the field the Jupyter client documentation's
  kernel-spec section, https://jupyter-client.readthedocs.io/en/stable/kernels.html,
  gives for matching a notebook to a kernel when kernel names differ across
  machines). nbrun reads `metadata.language_info.name` and
  `metadata.kernelspec.language`: a declared language other than python (any
  spelling beginning "python" or "ipython", case not significant) is refused
  by name, with the kernel's name, before any cell runs -- exit 2, no log; a
  kernelspec that declares no language anywhere runs when its name or display
  name says python and is refused by name otherwise, since the runner cannot
  tell; a notebook with no such metadata runs as python. The header records
  `kernel` and `language` as read (null when absent).
* Magic detection: a cell whose source parses as python is python; a cell
  that does not parse has the documented forms stripped and is parsed again,
  the strip and the search both confined to the lines the standard library's
  tokenizer (`tokenize`) shows opening a logical line -- a line that begins
  inside a string literal (a `%matplotlib inline` line inside a triple-quoted
  string), a continuation line inside brackets or one after a line-joining
  backslash is python text, never a magic, and is never rewritten; if the
  cell still fails, the first such line whose first non-blank character is
  `%` or `!` names the refusal; otherwise the SyntaxError is the cell's
  recorded exception (the stripped text runs, with its notes, when a
  documented form was found, so the error names the real line). When the
  tokenizer itself gives up part-way (an unterminated quote, a tab error: the
  cell is not python whatever is stripped) the lines from that point on are
  judged by their first character, except the body of an unterminated
  multi-line string, which is text.
* The process cwd is the notebook's directory unless --cwd, restored after
  the run; that directory is sys.path[0] during the run (a kernel started
  there imports modules beside the notebook) and removed after; sys.argv is
  [notebook path] during the run. Only python-level streams are captured: a
  subprocess writing to file descriptor 1 or 2 is not.
* `--cells a-b`: 0-based inclusive positions in the notebook's `cells` list,
  every cell type counted -- the same numbers as the records' `index`; a
  record's `code_index` is the cell's ordinal among the code cells of the
  whole notebook, which `--cells` never renumbers.
* A cell that raises (SystemExit included; KeyboardInterrupt propagates)
  records the exception; unless told to continue, the later cells are
  recorded `not_run`. Exit code 1 when any run cell raised; 2 for a refusal
  before any cell runs (the file, its version, a kernel or language that is
  not python, a cell without `cell_type` or `source`, a magic, the range,
  the --cwd directory (absent or not enterable; the log is opened only
  after it is entered), a log destination that cannot be opened), each by
  name on stderr with no log and no traceback; 0 otherwise. Non-code cells
  are `skipped`. A SyntaxError names its cell as `<cell N>`, like any other
  exception's traceback.
* Not provided, so a cell that uses one records a NameError: IPython's
  `display` and `get_ipython`, and the output-history names `_`, `__`,
  `___`, `_N`, `Out` and `In` (a cell's last-expression value is in its
  record's `result`, never bound to a name). No bound of the runner's own,
  either: a cell's stdout and stderr are held in memory and written whole
  into its one record (a cell printing megabytes makes a log line that
  long), and no cell is timed out -- a cell that never returns holds the
  run; bound it in the recipe when a case needs that (`timeout 2h python3
  nbrun.py ...`: GNU coreutils' `timeout`, the Linux form -- a coreutils
  install on macOS provides it as `gtimeout`; the wrapper is optional, and
  without it the run is unbounded).
* The log (the logs contract: machine-readable, every value recorded; only
  the paths of the runner's own making are kept machine-free -- the notebook
  is written by basename, `cwd` relative to the notebook's directory, and in
  a traceback the run directory as `<cwd>`, the runner's directory as
  `<nbrun>` and any other absolute `File` path as `<path>/<basename>`; what a
  cell itself prints to stdout or stderr or returns as its last expression is
  recorded verbatim, so a notebook that prints an absolute path puts that
  path in the log, and a case port checks the log before keeping it): header {record, tool, version, notebook
  (basename), notebook_sha256, python, nbformat, nbformat_minor,
  kernel, language (as read from the metadata; null when absent),
  cell_count, code_cell_count, cells_selected, cwd (relative to the
  notebook's directory), stop_on_error, timed_runs (1: each wall figure is
  a single run), started_utc}; cell {record, index, code_index, cell_type,
  source_sha256 (of the source as joined, before any stripping), status
  ok|error|not_run|skipped, wall_seconds, stdout, stderr, result, exception
  {ename, evalue, traceback (a list of lines; the run directory's prefix
  written as <cwd>)}, notes}; summary {record, cells_run, cells_ok,
  cells_failed, cells_skipped, cells_not_run, wall_seconds_total,
  exit_code}. The default log path is the notebook's with `.ipynb`
  replaced by `.nbrun.log`, beside the notebook -- a convenience for a bare
  run and NOT the logs contract's name: a case recipe passes
  `--log logs/port_<UTCstamp>.log` (run products under `logs/`, named
  `<step>_<UTCstamp>.log`, never beside the exercise's code); the log's
  directory must exist, nbrun creates none.

Provenance: written from the nbformat and IPython documentation
pages named above; it imports none of jupyter, ipykernel, nbclient,
nbconvert or IPython. Documented-standard.
"""
import argparse
import ast
import builtins
import contextlib
import hashlib
import io
import json
import os
import sys
import time
import tokenize
import re
import traceback
from datetime import datetime, timezone

VERSION = "0.1"
SUPPORTED_NBFORMAT = 4


class NotebookRefused(Exception):
    """The notebook, a cell or the request is refused by name; no cell ran."""



_FILE_RE = re.compile(r'File "([^"]+)"')


def _scrub_paths(line, run_dir):
    """A traceback line, its paths rewritten: the run directory becomes <cwd>, the runner's own directory <nbrun>, and any other
    absolute directory in a `File "..."` clause (a library under a site-packages tree, the interpreter's own files) is written as
    <path>/<basename> -- files named by their names, not by where a machine keeps them. Other text on the line (an
    exception message quoting some other absolute path) is left as it is."""
    line = line.replace(run_dir, "<cwd>").replace(os.path.dirname(os.path.abspath(__file__)), "<nbrun>")
    def _one(m):
        f = m.group(1)
        if f.startswith("<") or not os.path.isabs(f):
            return m.group(0)
        return 'File "<path>/%s"' % os.path.basename(f)
    return _FILE_RE.sub(_one, line)

def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def cell_source(cell):
    """The cell's source as one string: a list of strings is joined with no
    separator -- the reading-back rule the nbformat format description page's
    Cell types section gives for the on-disk list form."""
    src = cell.get("source", "")
    if isinstance(src, list):
        if not all(isinstance(s, str) for s in src):
            raise NotebookRefused("a cell's source list holds a non-string")
        return "".join(src)
    if isinstance(src, str):
        return src
    raise NotebookRefused("a cell's source is neither a string nor a list")


def load_notebook(path):
    """(notebook dict, raw bytes); nbformat 4 only, by name."""
    name = os.path.basename(path)
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        raise NotebookRefused("cannot read %s: %s" % (path, exc.strerror))
    try:
        nb = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise NotebookRefused("%s is not a JSON notebook: %s" % (name, exc))
    if not isinstance(nb, dict) or "nbformat" not in nb:
        raise NotebookRefused(
            "%s has no top-level nbformat key (nbformat 4 only)" % name)
    version = nb["nbformat"]
    if isinstance(version, bool) or not isinstance(version, int) \
            or version != SUPPORTED_NBFORMAT:
        raise NotebookRefused(
            "%s: nbformat %r is not supported (nbformat %d only)"
            % (name, version, SUPPORTED_NBFORMAT))
    if not isinstance(nb.get("cells"), list):
        raise NotebookRefused("%s has no cells list" % name)
    for i, cell in enumerate(nb["cells"]):
        if not isinstance(cell, dict) or "cell_type" not in cell:
            raise NotebookRefused("cell %d has no cell_type" % i)
        if "source" not in cell:
            raise NotebookRefused("cell %d (%s) has no source key (the format "
                                  "makes source part of every cell)"
                                  % (i, cell["cell_type"]))
    notebook_language(nb, name)
    return nb, raw


def _is_python(text):
    word = text.strip().lower()
    return word.startswith("python") or word.startswith("ipython")


def _str(d, key):
    v = d.get(key) if isinstance(d, dict) else None
    return v if isinstance(v, str) and v.strip() else None


def notebook_language(nb, name="the notebook"):
    """(kernel name or None, declared language or None) from the notebook-level
    metadata; NotebookRefused, naming the kernel, when a declared language is
    not python, or when a kernelspec declares no language anywhere and its
    name / display_name do not say python. No metadata at all: (None, None),
    and the notebook runs."""
    meta = nb.get("metadata") if isinstance(nb.get("metadata"), dict) else {}
    ks, li = meta.get("kernelspec"), meta.get("language_info")
    kname, kdisp = _str(ks, "name"), _str(ks, "display_name")
    kernel = " for kernel %r" % kname if kname else ""
    if kname and kdisp:
        kernel += " (%r)" % kdisp
    declared = [(v, where) for v, where in (
        (_str(li, "name"), "metadata.language_info.name"),
        (_str(ks, "language"), "metadata.kernelspec.language")) if v]
    for lang, where in declared:
        if not _is_python(lang):
            raise NotebookRefused(
                "%s declares language %r (%s)%s: nbrun runs python cells "
                "only -- run it under its own engine or port the cells by hand"
                % (name, lang, where, kernel))
    if not declared and (kname or kdisp) and not any(
            _is_python(x) for x in (kname, kdisp) if x):
        raise NotebookRefused(
            "%s names%s and declares no language (no "
            "metadata.language_info.name, no metadata.kernelspec.language): "
            "nbrun runs python only; this kernel's language is undeclared, "
            "so if the cells are python say so in metadata.language_info.name"
            % (name, kernel.replace(" for kernel", " kernel", 1)
               if kname else " kernel display_name %r" % kdisp))
    return kname or kdisp, (declared[0][0] if declared else None)


def default_log_path(path):
    stem = path[:-len(".ipynb")] if path.endswith(".ipynb") else path
    return stem + ".nbrun.log"


def parses(src):
    try:
        ast.parse(src)
        return True
    except SyntaxError:
        return False


def magic_lines(src):
    """The 1-based numbers of the lines that can carry a magic or a shell
    escape: the lines the tokenizer (the standard library's `tokenize`) shows
    opening a logical line -- so never a line that begins inside a string
    literal, and never a continuation line inside brackets or after a
    backslash. When the tokenizer gives up part-way (an unterminated quote, a
    tab error: the cell is not python whatever is stripped) the lines from
    that point on are judged by their first character, except after an
    unterminated multi-line string, whose remaining lines are text."""
    lines, fresh = set(), True
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type in (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT):
                fresh = True
            elif tok.type in (tokenize.NL, tokenize.COMMENT, tokenize.ENDMARKER):
                continue
            elif fresh:
                lines.add(tok.start[0])
                fresh = False
    except Exception as exc:              # tokenize.TokenError, IndentationError
        msg = str(exc.args[0]) if exc.args else ""
        pos = exc.args[1] if len(exc.args) > 1 else None
        at = getattr(exc, "lineno", None)
        if at is None and isinstance(pos, tuple) and pos and isinstance(pos[0], int):
            at = pos[0]
        if at is not None and not msg.startswith("EOF in multi-line"):
            lines.update(range(max(at, 1), len(src.splitlines()) + 1))
    return lines


def strip_documented_magics(src, candidates=None):
    """(source with the documented forms removed, notes); line numbers kept.
    Only the 1-based lines in `candidates` (magic_lines(); None = every line)
    are looked at: a line inside a string literal is text and stays as it is."""
    out, notes = [], []
    for i, line in enumerate(src.splitlines(True)):
        body = line.strip()
        nl = "\n" if line.endswith("\n") else ""
        indent = line[:len(line) - len(line.lstrip())]
        if candidates is not None and i + 1 not in candidates:
            out.append(line)
        elif body == "%matplotlib inline":
            notes.append("line %d: '%%matplotlib inline' ignored "
                         "(no figure backend here)" % (i + 1))
            out.append(nl)
        elif i == 0 and body == "%%time":
            notes.append("line 1: '%%time' stripped "
                         "(the record's wall_seconds is the timing)")
            out.append(nl)
        elif body == "%time" or body.startswith("%time "):
            notes.append("line %d: '%%time' stripped, the statement kept"
                         % (i + 1))
            out.append(indent + body[len("%time"):].lstrip() + nl)
        else:
            out.append(line)
    return "".join(out), notes


def find_magic(src, candidates=None):
    """(line number, token) of the first candidate line opening with % or !,
    or None; a line inside a string literal is never named."""
    for i, line in enumerate(src.splitlines()):
        body = line.strip()
        if candidates is not None and i + 1 not in candidates:
            continue
        if body.startswith("%") or body.startswith("!"):
            words = body.split()
            token = words[0]
            if token == "%matplotlib" and len(words) > 1:
                token = " ".join(words[:2])
            return i + 1, token
    return None


def prepare_cell(src, index):
    """(python source to run, notes); NotebookRefused on a magic."""
    if parses(src):
        return src, []
    candidates = magic_lines(src)
    stripped, notes = strip_documented_magics(src, candidates)
    if notes and parses(stripped):
        return stripped, notes
    hit = find_magic(stripped if notes else src, candidates)
    if hit is not None:
        raise NotebookRefused(
            "cell %d line %d: IPython magic or shell escape %r refused "
            "(nbrun runs plain python; it handles only '%%matplotlib inline', "
            "'%%time <statement>' and '%%%%time' as a cell's first line)"
            % (index, hit[0], hit[1]))
    return (stripped, notes) if notes else (src, [])


def suppressed(src):
    lines = [ln.strip() for ln in src.splitlines() if ln.strip()]
    return bool(lines) and lines[-1].endswith(";")


def split_last_expr(src, fname="<cell>"):
    """(module without its last statement, that statement's expression) when
    the cell ends in a bare expression; else (module, None). May raise
    SyntaxError, which the caller records as the cell's exception."""
    tree = ast.parse(src, filename=fname)
    if not tree.body or not isinstance(tree.body[-1], ast.Expr):
        return tree, None
    body = ast.Module(body=tree.body[:-1], type_ignores=[])
    expr = ast.Expression(body=tree.body[-1].value)
    return body, expr


def safe_repr(value):
    try:
        return repr(value)
    except Exception as exc:  # a repr that raises is still a result
        return "<repr failed: %s: %s>" % (type(exc).__name__, exc)


def exec_cell(src, glb, index, run_dir):
    """Run one prepared cell in glb; (status, wall, stdout, stderr, result,
    exception)."""
    out, err = io.StringIO(), io.StringIO()
    result, exception = None, None
    fname = "<cell %d>" % index
    quiet = suppressed(src)
    t0 = time.perf_counter()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            body, expr = split_last_expr(src, fname)
            exec(compile(body, fname, "exec"), glb)
            if expr is not None:
                value = eval(compile(expr, fname, "eval"), glb)
                if value is not None and not quiet:
                    result = safe_repr(value)
        except KeyboardInterrupt:
            raise
        except BaseException as exc:
            tb = exc.__traceback__
            while tb is not None and tb.tb_frame.f_code.co_filename == __file__:
                tb = tb.tb_next                              # drop the runner's own frames from the traceback
            lines = traceback.format_exception(type(exc), exc, tb)
            lines = [_scrub_paths(ln, run_dir) for ln in lines]
            exception = {"ename": type(exc).__name__, "evalue": str(exc),
                         "traceback": lines}
    wall = time.perf_counter() - t0
    status = "error" if exception is not None else "ok"
    return status, wall, out.getvalue(), err.getvalue(), result, exception


def parse_cells(text):
    """'a-b' or 'a' -> (a, b); 0-based inclusive."""
    if text is None:
        return None
    parts = text.split("-")
    try:
        if len(parts) == 1:
            lo = hi = int(parts[0])
        elif len(parts) == 2:
            lo, hi = int(parts[0]), int(parts[1])
        else:
            raise ValueError(text)
    except ValueError:
        raise NotebookRefused("--cells must be a-b or a (0-based), not %r"
                              % text)
    return lo, hi


def run(path, cwd=None, log_path=None, stop_on_error=True, cells=None):
    """Run the notebook; (exit code, summary dict). NotebookRefused before
    any cell runs when the file, its version, its declared language, a cell's
    keys, a magic, the range, the cwd or the log destination is off."""
    path = os.path.abspath(path)
    nb, raw = load_notebook(path)
    all_cells = nb["cells"]
    count = len(all_cells)
    if cells is None:
        lo, hi = 0, count - 1
    else:
        lo, hi = cells
        if not (0 <= lo <= hi < count):
            raise NotebookRefused(
                "--cells %d-%d is outside the notebook's %d cells "
                "(0-based, inclusive)" % (lo, hi, count))
    log_name = log_path or default_log_path(os.path.basename(path))
    log_path = os.path.abspath(log_path or default_log_path(path))
    nb_dir = os.path.dirname(path)
    run_dir = os.path.abspath(cwd) if cwd else nb_dir
    run_name = cwd if cwd else (nb_dir or ".")   # the directory as given: a refusal names no path of the runner's making
    if not os.path.isdir(run_dir):
        raise NotebookRefused("--cwd %s is not a directory" % run_name)
    prepared = {}
    for i in range(lo, hi + 1):
        if all_cells[i]["cell_type"] == "code":
            prepared[i] = prepare_cell(cell_source(all_cells[i]), i)
    ordinal = {}                     # notebook position -> ordinal among ALL code cells (unchanged under --cells)
    for j, c in enumerate(all_cells):
        if c["cell_type"] == "code":
            ordinal[j] = len(ordinal)
    code_total = len(ordinal)
    kernel, language = notebook_language(nb, os.path.basename(path))
    header = {
        "record": "header", "tool": "nbrun", "version": VERSION,
        "notebook": os.path.basename(path), "notebook_sha256": sha256_bytes(raw),
        "python": sys.version,
        "nbformat": nb["nbformat"], "nbformat_minor": nb.get("nbformat_minor"),
        "kernel": kernel, "language": language,
        "cell_count": count, "code_cell_count": code_total,
        "cells_selected": None if cells is None else "%d-%d" % (lo, hi),
        "cwd": os.path.relpath(run_dir, nb_dir), "stop_on_error": bool(stop_on_error),
        "timed_runs": 1, "started_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    glb = {"__name__": "__main__", "__builtins__": builtins}
    tally = {"cells_run": 0, "cells_ok": 0, "cells_failed": 0,
             "cells_skipped": 0, "cells_not_run": 0}
    old_cwd, old_argv = os.getcwd(), sys.argv
    try:                             # before any cell runs: a directory that exists but cannot be entered is a refusal, not a crash
        os.chdir(run_dir)
    except OSError as exc:
        raise NotebookRefused("--cwd %s cannot be entered: %s"
                              % (run_name, exc.strerror))
    try:                             # opened after the cwd moves (log_path is absolute), so a refused --cwd leaves no empty log behind
        log = open(log_path, "w", encoding="utf-8")
    except OSError as exc:
        os.chdir(old_cwd)            # a refusal leaves the caller's cwd as it was
        hint = (" (the directory must exist; nbrun does not create it)"
                if not os.path.isdir(os.path.dirname(log_path)) else "")
        raise NotebookRefused("cannot write the log %s: %s%s"
                              % (log_name, exc.strerror, hint))
    sys.path.insert(0, run_dir)
    sys.argv = [path]
    t_start = time.perf_counter()
    stopped = False
    try:
        with log:
            log.write(json.dumps(header) + "\n")
            for i in range(lo, hi + 1):
                cell = all_cells[i]
                rec = {"record": "cell", "index": i, "code_index": None,
                       "cell_type": cell["cell_type"],
                       "source_sha256": sha256_bytes(cell_source(cell).encode("utf-8"))}
                if cell["cell_type"] != "code":
                    rec["status"] = "skipped"
                    tally["cells_skipped"] += 1
                elif stopped:
                    rec["code_index"] = ordinal[i]
                    rec["status"] = "not_run"
                    tally["cells_not_run"] += 1
                else:
                    rec["code_index"] = ordinal[i]
                    src, notes = prepared[i]
                    status, wall, so, se, res, exc = exec_cell(src, glb, i, run_dir)
                    rec.update({"status": status, "wall_seconds": wall,
                                "stdout": so, "stderr": se, "result": res,
                                "exception": exc, "notes": notes})
                    tally["cells_run"] += 1
                    tally["cells_ok" if status == "ok" else "cells_failed"] += 1
                    if status == "error" and stop_on_error:
                        stopped = True
                log.write(json.dumps(rec) + "\n")
                log.flush()
            rc = 1 if tally["cells_failed"] else 0
            summary = dict(record="summary", **tally)
            summary["wall_seconds_total"] = time.perf_counter() - t_start
            summary["exit_code"] = rc
            log.write(json.dumps(summary) + "\n")
    finally:
        os.chdir(old_cwd)
        sys.argv = old_argv
        if sys.path and sys.path[0] == run_dir:
            del sys.path[0]
    summary["notebook"] = header["notebook"]
    summary["cell_count"] = count
    summary["code_cell_count"] = code_total
    summary["log"] = log_path
    return rc, summary


def run_notebook(path, cwd=None, log_path=None, stop_on_error=True,
                 cells=None):
    """The library entry: the exit code (0 clean, 1 a cell raised); the log
    is the record. NotebookRefused is raised, not caught."""
    return run(path, cwd=cwd, log_path=log_path, stop_on_error=stop_on_error,
               cells=cells)[0]


def summary_line(summary):
    return ("nbrun: %s cells=%d code=%d run=%d ok=%d failed=%d skipped=%d "
            "not_run=%d wall=%.3fs log=%s exit=%d" % (
                summary["notebook"], summary["cell_count"],
                summary["code_cell_count"], summary["cells_run"],
                summary["cells_ok"], summary["cells_failed"],
                summary["cells_skipped"], summary["cells_not_run"],
                summary["wall_seconds_total"], summary["log"],
                summary["exit_code"]))


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="nbrun", description="Run a .ipynb's code cells in order under "
        "this python (no jupyter) and log each cell as JSON lines.")
    ap.add_argument("notebook", help="an nbformat-4 .ipynb file")
    ap.add_argument("--cwd", help="run directory (default: the notebook's)")
    ap.add_argument("--log", help="log path (default: <notebook>.nbrun.log "
                    "beside the notebook; a case recipe names "
                    "logs/port_<UTCstamp>.log, whose directory must exist)")
    grp = ap.add_mutually_exclusive_group()
    grp.add_argument("--stop-on-error", dest="stop_on_error",
                     action="store_true", default=True,
                     help="stop at the first raising cell (the default)")
    grp.add_argument("--continue-on-error", dest="stop_on_error",
                     action="store_false", help="run the later cells too")
    ap.add_argument("--cells", help="a-b (or a): 0-based inclusive positions "
                    "in the cells list, every cell type counted")
    args = ap.parse_args(argv)
    try:
        rc, summary = run(args.notebook, cwd=args.cwd, log_path=args.log,
                          stop_on_error=args.stop_on_error,
                          cells=parse_cells(args.cells))
    except NotebookRefused as exc:
        print("nbrun: refused: %s" % exc, file=sys.stderr)
        return 2
    print(summary_line(summary))
    return rc


if __name__ == "__main__":
    sys.exit(main())
