# nbrun -- a jupyter-free notebook runner

`python3 tools/nbrun/nbrun.py <notebook.ipynb> [--cwd DIR] [--log FILE]
[--stop-on-error | --continue-on-error] [--cells a-b]` runs an nbformat-4
notebook's code cells in document order, in one shared namespace, under the
python that runs the command, and records each cell in a JSON-lines log. It
is for the host form in which the notebook engine (jupyter) is absent: a case
whose deposit is a notebook runs it with `nbrun` under the case's python
environment and books its values from the log.

## What it is, and is not

* Python only. The notebook's language is read from its own metadata
  (`metadata.language_info.name`, `metadata.kernelspec.language`; every
  notebook-level metadata field is optional in the format): a notebook that
  declares R, Julia, Stata or any language but python is refused by name,
  with its kernel's name, before any cell runs (exit 2, no log) -- run it
  under its own engine or port the cells; a kernelspec that declares no
  language runs when its name or display name says python and is refused
  otherwise; a notebook with no such metadata runs as python.
* A runner, not a kernel. The file is read as JSON with the standard library
  (no jupyter, ipykernel, nbformat or IPython package at run time; `json`, `tokenize` and
  `ast` do the work); markdown and raw cells are skipped and recorded as such;
  every code cell is `exec`'d in a fresh module globals (`__name__` is
  `__main__`, there is no `__file__`) that persists from cell to cell.
* Per cell: stdout, stderr, the last bare expression's `repr` (the `result`
  field; a `;` ending the cell's last non-blank line suppresses it, as in a
  notebook -- read as text, not tokens, so `x  # done;` suppresses and
  `x;  # done` does not) and any exception
  with its traceback (`ename`, `evalue`, `traceback` -- the nbformat error
  output's field names). `SystemExit` inside a cell is an exception like any
  other; `KeyboardInterrupt` propagates.
* IPython magics and shell escapes are IPython's, not python's. A cell that
  carries one is refused by name with its cell index before any cell runs
  (`%%bash`, `%run`, `%load_ext`, `%timeit`, `!cmd`, `%matplotlib notebook`,
  ...): port that cell by hand. Three forms are handled, each with a note in
  the cell's record: `%matplotlib inline` is ignored; `%time <statement>`
  is stripped and the statement kept; `%%time` on the first line is
  stripped. No timing report is printed for them -- the record's
  `wall_seconds` is the timing.
* Not captured, by design: figures (no figure backend; a plotting call does
  whatever the installed library does without a display), rich MIME outputs
  (HTML, PNG, LaTeX, widgets), `display()` (a NameError unless the notebook
  defines it), `get_ipython` and the output-history names `_`, `__`, `___`,
  `_N`, `Out` and `In` (a NameError likewise: a cell's last-expression value
  is in its record's `result`, never bound to a name), IPython's `?` help
  and `$var` shell expansion (a SyntaxError, recorded), and anything a
  subprocess writes straight to file descriptors 1 and 2 (only python-level
  streams are redirected).
* No bounds of its own: a cell's stdout and stderr are held in memory and
  written whole into that cell's one record (a cell printing megabytes makes
  a log line that long), and no cell is timed out -- a cell that never
  returns holds the run. Bound the run in the recipe when a case needs it
  (`timeout 2h python3 .../nbrun.py ...` -- GNU coreutils' `timeout`, the
  Linux form; a coreutils install on macOS provides it as `gtimeout`); the
  wrapper is optional, and without it the run is unbounded.

## The reading, with where

The runner follows the documentation pages cited in `nbrun.py`'s docstring,
restated there and here in this tool's own words: the nbformat format
description page
(https://nbformat.readthedocs.io/en/latest/format_description.html) for
the top-level keys (a notebook is a dictionary whose few keys are metadata,
a dict, nbformat and nbformat_minor, integers, and cells, a list), the cell
fields (every cell carries cell_type, metadata and source, the source one
string or a list of strings), the on-disk list form (a multi-line string may
be stored split into a list of strings, and a reader joins the pieces with
no separator), the three cell types and the code cell's
`execution_count` / `outputs`, and the error and stream output fields; the
IPython tutorial (https://ipython.readthedocs.io/en/stable/interactive/tutorial.html)
for what `%`, `%%` and `!` are; the magics page
(https://ipython.readthedocs.io/en/stable/interactive/magics.html) for
`%matplotlib inline`, `%time` and `%%time`; and the terminal options page
(https://ipython.readthedocs.io/en/stable/config/options/terminal.html) for
`ast_node_interactivity` = `'last_expr'`, the rule behind the `result`
field. The format description page documents nbformat 4; `nbformat` 3, 5 or
a non-integer is refused by name, as is a file that is not JSON, has no
`nbformat` key or no `cells` list.

## The log form

A `.log` whose content is JSON lines (the logs contract: machine-readable,
every value recorded, and no machine path of the runner's own making: the header names the notebook by
basename and writes `cwd` relative to the notebook's directory, and a traceback writes the run directory
as `<cwd>`, the runner's own directory as `<nbrun>` and any other absolute path in a `File` clause as
`<path>/<basename>`; a cell's own stdout, stderr and last-expression `result` are recorded verbatim, so a
notebook that prints an absolute path puts that path in the log, and a case port checks the log for one
before keeping it). `--log FILE` names it;
a case names it by the logs contract, `logs/port_<UTCstamp>.log` (run
products under `logs/` as `<step>_<UTCstamp>.log`, never beside the
exercise's code; nbrun is launched from the case's `port/` recipe, so the
step is `port`; `original_<UTCstamp>.log` is the original-engine run of
the case's `original/` verification script). Without `--log` the default is `<notebook>.nbrun.log`
beside the notebook -- a convenience for a bare run, not the contract's
name. The log's directory must exist (nbrun creates none); a destination
that cannot be opened is refused by name, exit 2.

| record | fields |
|---|---|
| `header` (first line) | `tool`, `version`, `notebook` (basename), `notebook_sha256`, `python` (`sys.version`), `nbformat`, `nbformat_minor`, `kernel` and `language` (as read from the metadata; null when absent), `cell_count`, `code_cell_count`, `cells_selected` (`a-b` or null), `cwd` (relative to the notebook's directory), `stop_on_error`, `timed_runs` (1: each `wall_seconds` value comes from one run), `started_utc` |
| `cell` (one per cell in the range, in order) | `index` (0-based position in `cells`, every type counted), `code_index` (ordinal among the code cells of the whole notebook, which `--cells` never renumbers; null for others), `cell_type`, `source_sha256` (of the source as joined, before any magic stripping), `status` (`ok`, `error`, `not_run` after a stop, `skipped` for markdown / raw); for a run cell also `wall_seconds`, `stdout`, `stderr`, `result`, `exception` (`ename`, `evalue`, `traceback` as a list of lines, the run directory's prefix written as `<cwd>`) and `notes` |
| `summary` (last line) | `cells_run`, `cells_ok`, `cells_failed`, `cells_skipped`, `cells_not_run`, `wall_seconds_total`, `exit_code` |

Exit codes: 0 every run cell clean; 1 a run cell raised (the log says
which); 2 a refusal before any cell ran (the file, its version, a kernel or
language that is not python, a cell without `cell_type` or `source`, a
magic, the range, the `--cwd` directory (absent or not enterable; the log
is opened only after it is entered), the log destination) -- the reason
by name on stderr, no traceback, no log. The one-line summary on stdout:
`nbrun: <notebook> cells=<n> code=<n> run=<n> ok=<n> failed=<n> skipped=<n>
not_run=<n> wall=<s>s log=<path> exit=<rc>`; the cells' own stdout never
reaches the terminal, it is in the log.

## Port choices (not pinned by the pages)

* The process cwd is the notebook's directory unless `--cwd`, restored after
  the run; that directory is `sys.path[0]` during the run (a kernel started
  there imports modules beside the notebook) and removed after; `sys.argv`
  is `[notebook path]` during the run.
* Magic detection: a cell whose source parses as python is python; a cell
  that does not parse has the documented forms stripped and is parsed
  again, the strip and the search confined to the lines the standard
  library's tokenizer shows opening a logical line -- a line that begins
  inside a string literal (a `%matplotlib inline` line inside a
  triple-quoted string), a continuation line inside brackets or one after
  a line-joining backslash is python text, never a magic, and is never
  rewritten; if the cell still fails, the first such line whose first
  non-blank character is `%` or `!` names the refusal; otherwise the
  SyntaxError, naming `<cell N>`, is the cell's recorded exception. Where
  the tokenizer itself gives up (an unterminated quote: the cell is not
  python whatever is stripped) the later lines are judged by their first
  character, except the body of an unterminated multi-line string.
* `--cells a-b` (or `a`): 0-based, inclusive, the same numbers as the
  records' `index`; a range outside the notebook is refused; `code_index`
  counts code cells over the whole notebook, so a record keeps its number
  under any range.
* The language rule's spellings: a declared language is python when it
  begins `python` or `ipython` in any letter case; a kernelspec with no
  language field anywhere is judged by whether its `name` or
  `display_name` begins so (the stock `python3` kernel and the usual
  environment display names do).
* Stop at the first raising cell by default (`--stop-on-error` says so
  explicitly); `--continue-on-error` runs the later cells and still exits 1.

## A case port

Run the deposit's notebook under the case's python environment from the
case's `port/` recipe, the log named by the logs contract: `mkdir -p logs &&
python3 <workflow-clone>/tools/nbrun/nbrun.py <notebook>.ipynb --log
logs/port_$(date -u +%Y%m%dT%H%M%SZ).log`; the values the notebook
prints (`stdout`) or leaves as a cell's last expression (`result`) are read
from the log and booked, the log itself is kept under `logs/` (the runner's own fields name no machine:
the notebook by basename, `cwd` relative to it, `<cwd>` / `<nbrun>` / `<path>/<basename>` in a traceback; a cell's
stdout, stderr and `result` are recorded verbatim, so the port checks the log for a path the notebook itself
prints before keeping it). A refusal names the cell whose magic or shell escape the port
replaces by hand (a `%%bash` cell becomes a `subprocess` call or a step of
the recipe; a `%run` becomes an `exec` of that file). Figures are not the
runner's: a notebook whose value is a figure is read from the file the
notebook saves, not from the log.

## Tests

With `pytest` importable by `python3` (the tests' one prerequisite; the runner itself needs nothing outside
the standard library), from the repository root:
`cd tools/nbrun && python3 -m pytest tests -q` -- tests on synthetic
notebooks the tests write into their tmp_path (no article content): the
four-cell notebook's log records against hand-derived values, six magic /
shell-escape refusals by name, `%` inside brackets and strings left as
python, nbformat 3 / 5 / `'4'` / a missing key / non-JSON refused by name,
the three documented forms with their notes, the list-of-lines source, the
last-expression result and `;`, stderr, `SystemExit`, `--cells`, the
default cwd and `--cwd`, the CLI's summary line and exit codes, a
notebook declaring R, Julia or another language (synthetic metadata typed
in the test) refused by name at exit 2 with no log while one with no
metadata runs, a `%matplotlib inline` line inside a triple-quoted string
kept byte for byte when the cell's `%time` is stripped, a `%` on a bracket
continuation line left as python, a log under a missing directory refused
by name, a code cell without `source` refused, `code_index` under
`--cells`, a SyntaxError naming its cell, and the `%%time` refusal wording.
Basis: runs Python itself (documented-standard
against the pages above). Runs on Python 3.9 or later (the repository floor).

## License

MIT License. Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
Third-party components keep their own licenses (THIRD_PARTY.md).
