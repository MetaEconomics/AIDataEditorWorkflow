#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""log_grader.py -- the verdict-by-log runner contract for engine legs (Stata, MATLAB, Octave, R,
Python, Julia, Fortran/C, generic). The verdict comes from the engine log and the leg's outputs;
the exit code is advisory. One stdlib file. Where it is loaded from: a `port/run_all.py` written to this
workflow's rule (WORKFLOW.md phase 3 item 7) loads the file env `LOG_GRADER` names,
else `port/log_grader.py` beside the runner. Plain `python3`,
3.9 or later (the repository floor; PYTHON_FLOOR is enforced at import).

VERDICTS
========
  PASS      every rule holds.
  FAIL      a rule fails; the verdict lists its reasons.
  UNGRADED  no verdict: the contract has nothing to judge the run by. `grade_stage()` returns
            ok=False for it, so a runner treats a stage with no verdict as not passed until its
            contract declares the engine or supplies completion evidence.

RULES -- the id every cause names
=================================
  L1  the engine log exists, is non-empty (whitespace-only counts as empty) and, when the launch
      time is known, was written at or after the launch. A `generic` leg is exempt: with no
      engine grammar, a missing and an existing-but-empty log read alike.
  L2  the engine's own error grammar is clean. Patterns are matched with `re.match` at the start
      of an engine-output line, never inside a line and never on an echoed command line; a log
      is read as `utf-8-sig`; content a Stata `type` / `list` echoes verbatim is excluded.
      Launcher-failure lines join every engine's vocabulary. Under `generic` a last-resort
      hit is a FAIL and no hit gives no verdict (`UNGRADED`), never PASS. `log_grader.py grammar [--engine E]`
      prints the vocabulary as compiled.
  L3  no sentinel fires. A sentinel is a regex matched at the start of a non-echoed line, so
      text quoted in a comment or a `display` cannot fire one; `end_marker` is matched the same
      way.
  L4  runtime sanity: when `est_min` is known and at least `min_runtime_floor_min` (default 60),
      the leg ran for at least `min_runtime_frac` (default 0.05) of it. Shorter estimates are
      exempt; a rerun that is legitimately faster fails L4 until `est_min` is corrected.
  L5  every expected output exists, is non-empty and has an mtime inside the leg window
      [launched_at - 2 s, finished_at + 2 s].
  L6  no executed statement (Stata only): a grammar-clean log carrying its completion footer but
      no command echo after the log's own opener -- the `. do FILE` line a batch run writes as
      its first non-blank command echo -- fails with cause `L6 no executed statement`, count
      `statements`. `. run FILE` is a statement wherever it stands and never the opener. An
      engine error is L2 and a sentinel hit is L3; neither is relabelled L6.
  E1  the exit code. (a) rc != 0 fails under the default `exit_policy="strict"`;
      `exit_policy="ignore"` overrides only when the log carries completion evidence on top of a
      clean grammar. (b) rc == 0 alone is neither a FAIL nor a PASS. The status is recorded as
      `shell_status` whichever way the verdict goes.
  E2  no exit status and no completion evidence: with `shell_status=None` a grammar-clean log is
      a PASS only when it carries completion evidence; without it there is no verdict
      (`UNGRADED`), never a PASS. On the runner path rc == 0 is that evidence and rc != 0 is E1.
  N1  nested engine: a python driver stage that names an inner engine, or whose transcript
      carries an inner engine's opener beside an inner log it names on a line, is judged twice --
      the driver transcript by the python grammar, the inner log by its own engine's grammar
      under the whole contract -- and passes only if both do. The record carries `driver`,
      `driver_log`, `driver_verdict`, `driver_cause`, `driver_log_grade`, `inner_engine`,
      `inner_log`, `inner_verdict` and `nested_by`; a record that is not nested carries none of
      them. Each path is ONE reading, never a search: a declared `inner_log` resolves or the leg
      is refused (cause `N1 REFUSED: ...`, field `refused`); a path the driver printed is read
      against the stage's cwd.

COMPLETION EVIDENCE is Stata's `end of do-file` footer or the self-closed class, and for every
other engine an `end_marker` the log satisfies. `grade_by_exit=True` (`--grade-by-exit`) is the
explicit opt-out: the verdict becomes `exit status == 0`, the log check's result stays as advisory,
and with no exit status supplied there is no verdict (`UNGRADED`).

KNOWN LIMITATIONS. The log check reads a transcript, so program-printed text shaped like Stata's
own grammar moves the verdict both ways. A do-file that `type`s or `list`s a file holding a line
that starts `r(601);` would be a FALSE FAIL; that route is mitigated (`R_VERBATIM_ECHO`), the
same content reaching the log through `file read` + `display` is not. A do-file whose last
statement is `display "end of do-file"` before Stata dies with no further output is a FALSE PASS
and is not mitigated. The `KNOWNLIMIT_*` selftest fixtures pin both verdicts.

THE VERDICT LINE
================
The verdict is one `LEG-VERDICT:` line and a dict. A case runner parses the line with
`^LEG-VERDICT: (PASS|FAIL|UNGRADED) .*?rcode=(\\S+) .*?cause=(.*)$`; a nested reading names its
fields ahead of `grader_sha256=`. The dict's `log_grade` sub-result carries `complete` (the
completion evidence E1(a) and E2 rely on) and `grammar` (the vocabulary the log was judged by).
Record and line both carry `grader_sha256`, the sha256 of the bytes of the file the interpreter
loaded this module from (`__file__`), read once at module load and bound there: a verdict record names
the tool text that produced it, and a file replaced on disk after the import never reaches
one. The `grader` version string beside it is a label, never evidence. Under a bytecode-only
invocation `__file__` is the compiled file and the digest names the `.pyc`'s bytes.

`R_ANCHORED` here and `tools/stata_runner_contract.py`'s `RCODE_RE` express the same
line-anchored `r(NNN);` grammar; change them together or the two tools disagree about what
counts as an anchored r() line.

USAGE
=====
  log_grader.py grade --engine stata|matlab|octave|r|python|julia|fortran|c|generic --log FILE [--shell-status N]
        [--launched-at EPOCH] [--finished-at EPOCH] [--est-min M] [--output PATH ...]
        [--sentinel REGEX ...] [--dofile FILE] [--end-marker REGEX] [--exit-policy strict|ignore]
        [--min-runtime-frac F] [--min-runtime-floor-min M] [--grade-by-exit] [--json-out FILE]
        [--driver-log FILE [--driver python|...]]   (N1: FILE is the transcript of the driver
        that launched --engine's --log; without --shell-status a footerless engine log is E2)
  log_grader.py run --engine ... --log FILE [same options] -- <launcher argv...>
  log_grader.py selftest [--fixtures-dir DIR] [--update-fixtures]
        Regenerates the synthetic fixtures in a tempdir, grades each, asserts the expected
        verdicts, and compares the regenerated `*.verdict.json` against the committed ones under
        DIR (default: `log_grader_selftest/fixtures` next to this script) with the per-run
        fields excluded (`launched_at`, `finished_at`, `grader`, `grader_sha256` -- the RULE
        checks pin the digest instead). DIR is left untouched. `--update-fixtures` rewrites the
        committed fixtures from the regenerated ones, without the per-run fields, after a
        grammar change.
  log_grader.py grammar [--engine E]
        Prints the per-engine error vocabulary as compiled.
  Exit status: 0 when the verdict is PASS, 1 otherwise; for `selftest`, 0 when every assertion
  holds and no fixture drifted.

RUNNER INTEGRATION
==================
`grade_stage(st, rc, stage_log, t0, argv, case_dir, root=None, cwd=None, grade_by_exit=False,
t1=None)` is the one call a `port/run_all.py` makes after a stage finishes; it returns
`(ok, cause, verdict_dict)`. It infers the engine and the engine log from the stage's argv
(`--stata NAME --cwd REL --root ROOT` gives ROOT/REL/<log> and the runner's
`logs/run_all/stata/<log>` copy; a direct `stata -b do X.do` gives cwd/<log>; an `--<engine>
NAME` flag names the other engines, aliases `--rscript`, `--matlab-eval`, `--octave-eval` and
`--native`, else the interpreter's name or the script's suffix on a direct argv; an argv naming
no engine is a `generic` leg), and reads these stage keys when present: `est_min`, `outputs`,
`sentinels`, `end_marker`, `exit_policy`, and `inner_engine` / `inner_log` for N1 (a path is
`{CASE}`-relative, with `{CASE}` / `{ROOT}` placeholders and an absolute path taken as is).
`est_min` comes from the stage's own key, else from `port/est_min.json` (a JSON object keyed
by stage name).
`t0` / `t1` (like `grade()`'s `launched_at` / `finished_at`) may be an epoch, a numeric string
or a datetime; anything else is dropped with an advisory, never raised.

STATA LOG LOOKUP
================
A Stata leg's log is looked up under the do-file's own name, `<stem>.log` (`X.do` -> `X.log`;
the batch-mode example of Stata's Getting Started manuals: `stata -b do bigjob` logs to
`bigjob.log`), in the candidate directories, and under no other name: the grader predicts no
truncated or otherwise derived name, so a log written under another name is not found and the
leg fails L1 (engine log missing) with the paths it looked at. `stata_batch_log_basenames()`
gives that name, and every Stata log lookup here goes through it; `grade_stage` passes the
do-file itself to `grade()` (recorded as `dofile`) rather than letting it be guessed from the
log stem. When the do-file and the leg name differ, the do-file's log comes first and the leg
name's second: the first basename with an existing (and, when the launch time is known, fresh)
file wins; mtime decides only among same-named files in different candidate directories, never
across basenames, and a stale first candidate yields to a fresh second one.
"""

import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

__version__ = "0.1.0"


def _loaded_file_sha256():
    """sha256 hex of the bytes of the file this module was loaded from (`__file__`). Called ONCE,
    just below, while the module body executes, so the digest is bound at load time: it names the
    text the interpreter loaded, and no later call re-reads the file, so a file replaced on disk
    afterwards never reaches a verdict record. Under a bytecode-only invocation `__file__` is the
    compiled file and the digest names the `.pyc`'s bytes -- the object that ran."""
    with open(os.path.abspath(__file__), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


# The digest rule: bound here, at module load -- a module-level assignment, read once, so a
# verdict names the tool text that produced it. The version string beside it is a label.
_GRADER_SHA256 = _loaded_file_sha256()


def grader_sha256():
    """The load-time digest every verdict record and LEG-VERDICT line carries as `grader_sha256`
    (see `_loaded_file_sha256`); never re-read after the module loaded."""
    return _GRADER_SHA256

# Interpreter floor, enforced at import: the repository's one floor (root pyproject.toml,
# WORKFLOW.md), the oldest interpreter the documented checks are run on. Nothing here needs a
# newer construct; an older interpreter stops on one line instead of failing somewhere inside a leg.
PYTHON_FLOOR = (3, 9)
if sys.version_info[:2] < PYTHON_FLOOR:
    sys.exit("log_grader.py needs python >= %d.%d (this is %d.%d)" % (PYTHON_FLOOR + tuple(sys.version_info[:2])))

# --------------------------------------------------------------------------- Stata grammar
# Same line-anchored `r(NNN);` grammar as `tools/stata_runner_contract.py`'s RCODE_RE; the two
# change together, or the two tools disagree about what counts as an anchored Stata error.
R_ANCHORED = re.compile(r"^r\((\d+)\);")
R_WRAPPED = re.compile(r"r\((\d+)\);\s*(t=.*)?$")   # end of line, optional rmsg suffix
R_RMSG = re.compile(r"^r; t=")                       # `set rmsg on` trailer line
END_OF_DO = "end of do-file"
CLOSED_ON = " closed on:"
R_LOG_CLOSE = re.compile(r"^((quietly|qui|capture|cap|noisily|noi)\s+)*log\s+close(\s|$)")
# A `type` or `list` command's echoed line (optionally prefixed `quietly`/`capture`/`noisily`,
# stacked in any order). A `type`/`list` block is arbitrary file or data content, never Stata's
# diagnostic stream, so the un-echoed lines it produces -- up to the next command echo -- are
# excluded from the anchored/wrapped-r() and sentinel checks. The exclusion covers this route
# only: the same content reaching the log through `display` of `file read` is not covered (see
# KNOWN LIMITATIONS in the module docstring).
R_VERBATIM_ECHO = re.compile(r"^\.\s+(?:(?:quietly|qui|capture|cap|noisily|noi)\s+)*(?:type|list)\b")
# The log's own opener (L6): a batch run (`stata -b do FILE`) writes `. do FILE` as the FIRST
# command echo of the log; that line launched the leg, it is not a statement the leg executed.
# Only the first NON-BLANK command echo of a log can be the opener, and only when it is a `do`: a
# blank `.` echo ahead of it does not take its slot, and `. run FILE` is never the opener -- a child
# that `run` executed (its own lines are not echoed) is an executed statement of the parent.
R_OPENER = re.compile(r"^\.\s+do\b")

# --------------------------------------------------------------------------- per-engine error vocabulary
# One table. Every pattern is matched with re.match at the START of an engine-output line
# (never inside a line, never on an echoed command line -- see _echoed), so a script that prints
# the word "error" mid-sentence cannot fire, and a comment quoting an error line cannot either.
# Each entry is (compiled regex, short label); the label lands in the verdict's cause, so a
# reader sees WHICH vocabulary item decided the leg's verdict. A pattern here is unmistakable engine output:
# a shape that a program could print on purpose is left out and handled by a per-leg sentinel.
def _rx(*pats):
    return [(re.compile(p), lab) for p, lab in pats]


_MATLAB_VOCAB = _rx(
    (r"^Error using\b", "Error using"),
    (r"^Error in\b", "Error in"),
    (r"^error: ", "error:"),
    (r"^\?\?\? ", "??? (pre-R2012 error prefix)"),
    (r"^Undefined (function|variable|command)\b", "Undefined function/variable"),
    (r"^Unrecognized (function|variable|method|property)\b", "Unrecognized function/variable"),
    (r"^Out of memory\b", "Out of memory"),
    (r"^Index exceeds\b", "Index exceeds"),
    (r"^Unable to perform assignment\b", "Unable to perform assignment"),
    (r"^MATLAB:", "MATLAB: identifier line"),
    (r"^License checkout failed\b", "License checkout failed"),
    (r"^Segmentation violation\b", "Segmentation violation"),
)
_OCTAVE_VOCAB = _MATLAB_VOCAB + _rx(
    (r"^parse error\b", "parse error"),
    (r"^panic: ", "panic:"),
    (r"^fatal: caught signal\b", "fatal: caught signal"),
    (r"^octave exited with signal\b", "octave exited with signal"),
    (r"^error: '[^']+' undefined\b", "error: 'x' undefined"),
)
# Not in the Octave vocabulary: `octave: X11 DISPLAY environment variable not set` and
# `octave: disabling GUI features` are start-up notices every headless run prints; a `^octave: `
# pattern would false-FAIL every such log (fixture `octave_x11_notice_clean` pins the two notices
# as clean).
_R_VOCAB = _rx(
    (r"^Error in\b", "Error in"),
    (r"^Error: ", "Error:"),
    (r"^Error during wrapup\b", "Error during wrapup"),
    (r"^Fatal error\b", "Fatal error"),
    (r"^Execution halted\b", "Execution halted"),
    (r"^Killed\s*$", "Killed"),
)
_PY_VOCAB = _rx(
    (r"^Traceback \(most recent call last\):", "Traceback"),
    (r"^[A-Za-z_][A-Za-z0-9_.]*(Error|Exception|Interrupt|Exit)(: |$)", "terminal exception line"),
    (r"^MemoryError\b", "MemoryError"),
    (r"^Segmentation fault\b", "Segmentation fault"),
    (r"^Killed\s*$", "Killed"),
)
_JULIA_VOCAB = _rx(
    (r"^ERROR: ", "ERROR:"),
    (r"^(LoadError|UndefVarError|MethodError|BoundsError|ArgumentError|KeyError|DomainError|"
     r"DimensionMismatch|InexactError|OutOfMemoryError|StackOverflowError|SystemError|TypeError|"
     r"ErrorException|AssertionError|InterruptException|ProcessFailedException|TaskFailedException|"
     r"CompositeException|SingularException|PosDefException|LinearAlgebra\.\w+Exception)\b", "exception-class line"),
    (r"^Stacktrace:", "Stacktrace: (exception stack)"),
    (r"^caused by: ", "caused by:"),
    (r"^signal \(\d+\): ", "signal (N): fatal signal"),
    (r"^Segmentation fault\b", "Segmentation fault"),
    (r"^Killed\s*$", "Killed"),
)
_NATIVE_VOCAB = _rx(   # Fortran and C/C++ executables: runtime-library and OS-level fatal lines
    (r"^forrtl: (severe|error)\b", "forrtl: severe/error"),
    (r"^Fortran runtime error\b", "Fortran runtime error"),
    (r"^At line \d+ of file\b", "At line N of file (gfortran runtime error header)"),
    (r"^ERROR STOP\b", "ERROR STOP"),
    (r"^\s*STOP\s+(?!0\s*$)\S", "STOP <nonzero code or message>"),
    (r"^Error termination\b", "Error termination"),
    (r"^Program received signal\b", "Program received signal"),
    (r"^Segmentation fault\b", "Segmentation fault"),
    (r"^Bus error\b", "Bus error"),
    (r"^Floating[- ]point exception\b", "Floating point exception"),
    (r"^Aborted(\s*\(core dumped\))?\s*$", "Aborted"),
    (r"^Killed\s*$", "Killed"),
    (r"^Assertion .* failed", "Assertion failed"),
    (r"^\*\*\* glibc detected\b", "*** glibc detected"),
    (r"^\*\*\* stack smashing detected\b", "*** stack smashing detected"),
    (r"^double free or corruption\b", "double free or corruption"),
    (r"^terminate called after throwing\b", "terminate called (uncaught C++ exception)"),
)
# LAUNCHER-FAILURE lines (rule L2 under EVERY engine). A launcher that cannot start the leg's
# program writes ONE line and no engine output at all, so each engine grammar above reads such a
# transcript as clean on its own. The failure is the launcher's rather than the engine's, so
# these patterns join every vocabulary (GRAMMAR below adds them to each engine; grade_stata_text
# reads them on non-echoed lines). Each is the message format of the program that prints it --
# a shell, `env`, a coreutils launcher, the Windows shell, PowerShell, csh, CPython, the R front
# end, Julia, or a Python wrapper whose subprocess could not execute the engine binary -- with
# each pattern's own label naming that program. A command a shell reports missing counts only
# when it is engine-shaped (an interpreter or engine name, a path, or a script suffix): a Windows
# shell built-in invoked by the graded script on Linux (`sh: 1: del: not found`) is not a launcher failure.
# ANCHORING: every pattern confines its FIRST word to the printing program's name -- an optional
# path ending in `/` then the interpreter (`^(?:\S*/)?python...`), never a free `\S*` / `\S+`
# run -- so a program line that merely CONTAINS the launcher text (`example(python3: can't open
# file x)`, or that text echoed back from a program's own print statement) is not read as a
# launcher line. The
# two shell forms whose first word is a script or command NAME (`<script>: line N: <cmd>: command
# not found`, PowerShell's `<cmd> : The term ...`) take a name free of quotes and parentheses.
_ENGINE_CMD = (r"(?:(?:[^\s:/]*/)*(?:python[0-9.]*|Rscript|R|julia|matlab|octave(?:-cli)?|stata(?:-mp|-se|mp|se)?|StataMP|StataSE|"
               r"xstata(?:-mp|-se)?|gfortran|sas|bash|sh)(?:\.exe)?|[^\s:]*/[^\s:]*|[^\s:/]+\.(?:py|R|r|jl|m|do|sh|bash|bat|cmd|exe|out))")
_NOSTART = r"(?:No such file or directory|Permission denied|Is a directory|cannot execute\b.*|Exec format error|not found|Text file busy)"
# an interpreter / engine binary by name, optionally path-qualified (the word the no-shell-prefix forms anchor on)
_INTERP_CMD = (r"(?:\S*/)?(?:python[0-9.]*|Rscript|R|julia|matlab|octave(?:-cli)?|stata(?:-mp|-se|mp|se)?|StataMP|StataSE|"
               r"xstata(?:-mp|-se)?|gfortran|sas)(?:\.exe)?")
_NAME_WORD = r"""[^\s'"()]+"""   # a script / command name as a shell prints it: no quote, no parenthesis
_LAUNCH_VOCAB = _rx(
    (r"^(?:\S*/)?python[0-9.]*(?:\.exe)?: can't open file ", "launcher: python can't open file (the script was not found / not readable)"),
    (r"^(?:\S*/)?python[0-9.]*(?:\.exe)?: (?:No module named |Error while finding module specification for )", "launcher: python -m: no such module"),
    (r"^(?:FileNotFoundError|PermissionError): \[Errno \d+\] (?:No such file or directory|Permission denied): ", "launcher: Python wrapper OSError on the engine binary (FileNotFoundError / PermissionError)"),
    (r"^(?:\S*/)?(?:ba|z|k|da|c|tc)?sh(?:\.exe)?: (?:line \d+: )?%s: command not found\s*$" % _ENGINE_CMD, "launcher: command not found (shell)"),
    (r"^%s: line \d+: %s: command not found\s*$" % (_NAME_WORD, _ENGINE_CMD), "launcher: command not found (shell script line)"),
    (r"^%s: [Cc]ommand not found\.?\s*$" % _INTERP_CMD, "launcher: command not found, no shell prefix (bash command_not_found_handle / csh / tcsh)"),
    (r"^zsh(?:\.exe)?: command not found: %s\s*$" % _ENGINE_CMD, "launcher: command not found (zsh)"),
    (r"^(?:\S*/)?(?:da)?sh: \d+: %s: %s\s*$" % (_ENGINE_CMD, _NOSTART), "launcher: not found / cannot start (sh)"),
    (r"^(?:\S*/)?(?:ba|z|k|da|c|tc)?sh(?:\.exe)?: (?:line \d+: )?%s: %s\s*$" % (_ENGINE_CMD, _NOSTART), "launcher: the program cannot be executed (shell)"),
    (r"^(?:/usr)?(?:/bin/)?env: ['\u2018]?[^'\u2019:\s]+['\u2019]?: (?:No such file or directory|Permission denied)\s*$", "launcher: /usr/bin/env could not find / execute the interpreter"),
    (r"^(?:nohup|timeout|nice|xargs|chroot|stdbuf|setsid|flock): (?:failed to run command |cannot run command |failed to execute )?['\u2018]?[^'\u2019:]+['\u2019]?: (?:No such file or directory|Permission denied)\s*$", "launcher: coreutils launcher failure (nohup / timeout / nice / xargs)"),
    (r"^'[^']+' is not recognized as an internal or external command", "launcher: not recognized as a command (Windows cmd)"),
    (r"^%s : The term\b[^\n]*\bnot recognized as the name of a cmdlet" % _NAME_WORD, "launcher: not recognized (PowerShell)"),
    (r"^The system cannot find the path specified\.\s*$", "launcher: path not found (Windows cmd)"),
    (r"^Fatal error: cannot open file\b", "launcher: Rscript cannot open the script"),
    (r"^Error: cannot open file '", "launcher: R cannot open the script (Error: form)"),
    (r"^ERROR: (?:SystemError: opening file |could not open file )", "launcher: julia cannot open the script"),
    (r"^(?:julia(?:\.exe)?: (?:error: )?(?:unknown|invalid|unrecognized|unhandled) option\b|ERROR: unknown option `-)", "launcher: julia rejected a command-line option (the script never ran)"),
)

# LAST-RESORT grammar for a `generic` leg: the union of the lines above that no program prints on
# purpose. A hit is a FAIL; no hit gives no verdict (UNGRADED), not PASS (see the contract, L2 `generic`).
_LAST_RESORT_VOCAB = _rx(
    (r"^r\(\d+\);", "Stata r(NNN);"),
    (r"^Traceback \(most recent call last\):", "Python traceback"),
    (r"^[A-Za-z_][A-Za-z0-9_.]*(Error|Exception)(: |$)", "terminal exception line"),
    (r"^ERROR: (LoadError|UndefVarError|MethodError|BoundsError|ArgumentError|KeyError|DomainError|"
     r"DimensionMismatch|OutOfMemoryError|StackOverflowError|SystemError|TypeError)\b", "Julia ERROR: <class>"),
    (r"^Stacktrace:", "Julia Stacktrace:"),
    (r"^Error using\b", "MATLAB Error using"),
    (r"^Error in\b", "MATLAB/R Error in"),
    (r"^error: ", "Octave error:"),
    (r"^Undefined (function|variable)\b", "Undefined function/variable"),
    (r"^Execution halted\b", "R Execution halted"),
    (r"^forrtl: (severe|error)\b", "forrtl:"),
    (r"^Fortran runtime error\b", "Fortran runtime error"),
    (r"^ERROR STOP\b", "ERROR STOP"),
    (r"^Segmentation fault\b", "Segmentation fault"),
    (r"^Bus error\b", "Bus error"),
    (r"^Floating[- ]point exception\b", "Floating point exception"),
    (r"^Out of memory\b", "Out of memory"),
    (r"^MemoryError\b", "MemoryError"),
    (r"^Aborted(\s*\(core dumped\))?\s*$", "Aborted"),
    (r"^Killed\s*$", "Killed"),
    (r"^\*\*\* (glibc detected|stack smashing detected)\b", "glibc fatal"),
)

# engine -> vocabulary. `stata` has its own grammar (grade_stata_text, which reads _LAUNCH_VOCAB too); `generic`
# uses the last resort. Every engine's table ends with the launcher-failure lines: a launcher that could not
# start the program is a FAIL under every grammar.
GRAMMAR = {
    "matlab": _MATLAB_VOCAB + _LAUNCH_VOCAB, "octave": _OCTAVE_VOCAB + _LAUNCH_VOCAB, "r": _R_VOCAB + _LAUNCH_VOCAB,
    "python": _PY_VOCAB + _LAUNCH_VOCAB, "julia": _JULIA_VOCAB + _LAUNCH_VOCAB, "fortran": _NATIVE_VOCAB + _LAUNCH_VOCAB,
    "c": _NATIVE_VOCAB + _LAUNCH_VOCAB, "generic": _LAST_RESORT_VOCAB + _LAUNCH_VOCAB,
}
# importable one-regex aliases of the MATLAB / R / Python vocabularies; the table above is the grammar
MATLAB_ERR = re.compile("|".join("(?:%s)" % rx.pattern for rx, _ in _MATLAB_VOCAB))
R_ERR = re.compile("|".join("(?:%s)" % rx.pattern for rx, _ in _R_VOCAB))
PY_ERR = re.compile("|".join("(?:%s)" % rx.pattern for rx, _ in _PY_VOCAB))

# --------------------------------------------------------------------------- sentinels
# (regex matched at the START of an engine-output line, cause). No engine carries a default
# sentinel: sentinels are per-leg configuration (`st["sentinels"]` in grade_stage, or --sentinel on
# the CLI), set by the operator of a case whose own log shows a silent-failure line, quoting that log.
# A do-file that quotes a sentinel's text in a comment has it echoed back on a `. *` line; that
# line is an echo, not engine output, and does not fire -- an unanchored substring match would fail
# every clean leg that echoes the comment.
DEFAULT_SENTINELS = {
    "stata": [], "matlab": [], "octave": [], "r": [], "python": [], "julia": [], "fortran": [], "c": [],
    "generic": [],
}

ENGINES = ("stata", "matlab", "octave", "r", "python", "julia", "fortran", "c", "generic")
# engines whose completion evidence is their own footer (Stata); every other engine needs an
# `end_marker` to prove completion (used by E1(a), the rc != 0 override rule)
_R_PROMPT = re.compile(r"^> ")
_OCTAVE_PROMPT = re.compile(r"^(>> |octave(:\d+)?> )")
_SH_XTRACE = re.compile(r"^\++ ")   # `set -x` / `bash -x` command trace (PS4 `+ `, nested `++ `)


def _echoed(engine, s):
    """True for a line that echoes a command rather than engine output. For a `generic` leg the
    only echo class is a shell xtrace line (`+ echo DONE`): a command being traced is not
    the command's output, so neither the last-resort grammar nor an `end_marker` reads it."""
    if engine == "stata":
        return s.startswith(". ") or s == "." or s.startswith("> ")
    if engine in ("matlab", "octave"):
        return bool(_OCTAVE_PROMPT.match(s))
    if engine == "r":
        return bool(_R_PROMPT.match(s))       # `R CMD BATCH` transcripts echo commands as `> cmd`
    if engine == "julia":
        return s.startswith("julia> ")
    if engine == "generic":
        return bool(_SH_XTRACE.match(s))
    return False


def last_dofile_command(dofile):
    """Last non-comment, non-blank line of a Stata do-file (/* */ blocks, // and * comments
    stripped); None when the file cannot be read."""
    try:
        with open(dofile, encoding="utf-8", errors="replace") as f:
            txt = f.read()
    except OSError:
        return None
    txt = re.sub(r"/\*.*?\*/", "", txt, flags=re.S)
    last = None
    for ln in txt.splitlines():
        ln = re.sub(r"//.*$", "", ln.rstrip("\r"))
        st = ln.strip()
        if not st or st.startswith("*"):
            continue
        last = st
    return last


def _read_lines(path):
    # utf-8-sig: a byte-order mark on line 1 is not content; read raw it would hide a line-1 pattern
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for i, ln in enumerate(f, 1):
            yield i, ln.rstrip("\n").rstrip("\r")


def _log_is_blank(path):
    """True when `path` is missing, empty, or holds nothing but whitespace (and a BOM). L1 treats
    the three identically: a "\\n"-only transcript is no more evidence than a 0-byte one."""
    if not path or not os.path.isfile(path):
        return True
    try:
        if os.path.getsize(path) == 0:
            return True
        with open(path, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    return True
                if chunk.replace(b"\xef\xbb\xbf", b"").strip():
                    return False
    except OSError:
        return True


def _as_epoch(t):
    """Seconds since the epoch from an int/float, a numeric string or a datetime; None otherwise."""
    if t is None or isinstance(t, bool):
        return None
    if isinstance(t, (int, float)):
        return float(t)
    if hasattr(t, "timestamp"):
        try:
            return float(t.timestamp())
        except (TypeError, ValueError, OverflowError, OSError):
            return None
    try:
        return float(str(t).strip())
    except (TypeError, ValueError):
        return None


def grade_stata_text(path, dofile=None, sentinels=None):
    """Stata log grammar (anchored / wrapped `r(NNN);`, the completion footer or the self-closed
    class, sentinels, launcher lines, L6). Returns a dict with keys verdict,
    rcode, line, anchored, wrapped, end_of_do_file, eod_count, eod_last_line, tail_line,
    self_closed, cause, hits, sentinel_hits."""
    g = {"verdict": "FAIL", "rcode": None, "line": 0, "anchored": 0, "wrapped": 0,
         "end_of_do_file": False, "eod_count": 0, "eod_last_line": 0, "tail_line": 0,
         "self_closed": False, "cause": "", "hits": [], "sentinel_hits": [], "complete": False,
         "grammar": "stata", "statements": 0}
    sentinels = list(DEFAULT_SENTINELS["stata"]) if sentinels is None else list(sentinels)
    anchored, wrapped, silent, launch = [], [], [], []
    last_nb = collections.deque(maxlen=6)
    verbatim_active = False   # inside a `type`/`list` block's un-echoed content (see R_VERBATIM_ECHO)
    n_stmt, opener_line, first_cmd_seen = 0, 0, False   # L6: executed statements after the opener
    for i, s in _read_lines(path):
        if s.strip():
            last_nb.append((i, s))
        fresh_cmd = s.startswith(". ") or s == "."   # a NEW command echo (not a "> " continuation)
        if fresh_cmd:
            verbatim_active = bool(R_VERBATIM_ECHO.match(s))
            # L6: an executed statement is a fresh command echo that is neither blank nor a comment;
            # the log's first NON-BLANK command echo, when it is the batch run's `. do FILE`, is the
            # opener and launched the leg rather than being executed by it (a later `. do child.do`
            # counts, and `. run child.do` counts wherever it stands). A blank echo does not consume
            # opener recognition.
            body = s[2:].strip()
            if body and not first_cmd_seen:
                first_cmd_seen = True
                if R_OPENER.match(s):
                    opener_line, body = i, ""
            if body and not body.startswith("*") and not body.startswith("//"):
                n_stmt += 1
        # suppressed: an un-echoed content line inside an active type/list block -- arbitrary
        # file/data content by definition, never Stata's diagnostic stream.
        suppressed = verbatim_active and not fresh_cmd and not s.startswith("> ")
        m = None if suppressed else R_ANCHORED.match(s)
        if m:
            anchored.append((i, s, int(m.group(1))))
            continue
        echoed = _echoed("stata", s)
        if not echoed and not suppressed:
            m = R_WRAPPED.search(s)
            if m:
                wrapped.append((i, s, int(m.group(1))))
        if END_OF_DO in s:
            g["eod_count"] += 1
            g["eod_last_line"] = i
        if not echoed and not suppressed:
            for rx, cause in sentinels:
                if re.match(rx, s):
                    silent.append((i, s, cause))
            # L2 launcher lines: a `shell`/`!` child of the do-file whose launcher could not start it
            # (`sh: 1: python3: not found`) wrote this line into Stata's log; Stata never propagates the status.
            for rx, label in _LAUNCH_VOCAB:
                if rx.match(s):
                    launch.append((i, s, label))
                    break
    g["anchored"], g["wrapped"] = len(anchored), len(wrapped)
    g["hits"] = [(i, s) for i, s, _ in anchored + wrapped]
    g["sentinel_hits"] = [(i, s, c) for i, s, c in silent]
    tail = list(last_nb)
    g["tail_line"] = tail[-1][0] if tail else 0
    lt = tail[-1][1].strip() if tail else ""
    pt = tail[-2][1].strip() if len(tail) > 1 else ""
    g["end_of_do_file"] = lt == END_OF_DO or (bool(R_RMSG.match(lt)) and pt == END_OF_DO)
    closed_at = [i for i, s in tail if CLOSED_ON in s]

    complete = g["end_of_do_file"]
    incomplete_cause = ""
    if not complete:
        if closed_at:
            # the do-file beside the log: `<log stem>.do`
            dof = dofile or _guess_dofile_beside_log(path) or os.path.join(
                os.path.dirname(path) or ".", os.path.splitext(os.path.basename(path))[0] + ".do")
            lastcmd = last_dofile_command(dof) if os.path.isfile(dof) else None
            if lastcmd is not None and R_LOG_CLOSE.match(lastcmd):
                complete = True
                g["self_closed"] = True
            elif lastcmd is None:
                incomplete_cause = ("no 'end of do-file' at the tail; ' closed on:' footer at log line %d "
                                    "but no do-file beside the log to confirm a self-closed log (looked for %s)"
                                    % (closed_at[-1], os.path.basename(dof)))
            else:
                incomplete_cause = ("no 'end of do-file' at the tail; ' closed on:' footer at log line %d "
                                    "but the do-file's last command is not `log close`" % closed_at[-1])
        elif g["eod_count"] > 0:
            incomplete_cause = ("truncated after a completed child: %d 'end of do-file' marker(s) (last at "
                                "log line %d) but the log's last non-blank line %d is not the footer "
                                "(killed or truncated run)" % (g["eod_count"], g["eod_last_line"], g["tail_line"]))
        else:
            incomplete_cause = "no 'end of do-file' line (killed or truncated run)"

    g["complete"] = bool(complete)   # the completion evidence E1(a) accepts as a log-based override
    g["statements"] = n_stmt          # L6: executed statements echoed after the opener
    if anchored:
        g["rcode"] = "r(%d)" % anchored[-1][2]
        g["line"] = anchored[-1][0]
        g["cause"] = "anchored %s at log line %d" % (g["rcode"], g["line"])
    elif wrapped:
        g["rcode"] = "r(%d)" % wrapped[-1][2]
        g["line"] = wrapped[-1][0]
        g["cause"] = ("wrapped %s at log line %d (end-of-line error code on a non-echoed line)"
                      % (g["rcode"], g["line"]))
    elif launch:
        g["rcode"] = "launcher-line"
        g["line"] = launch[0][0]
        g["hits"] = [(i, s) for i, s, _ in launch]
        g["cause"] = ("%d launcher-failure line(s) [%s], first at log line %d: %s"
                      % (len(launch), launch[0][2], launch[0][0], launch[0][1][:120]))
    elif not complete:
        g["line"] = g["tail_line"]
        g["cause"] = incomplete_cause
    elif silent:
        g["line"] = silent[0][0]
        g["cause"] = "sentinel: %s (%d hit(s), first at log line %d)" % (silent[0][2], len(silent), silent[0][0])
    elif n_stmt == 0:
        # L6 NO EXECUTED STATEMENT: clean grammar (L2 and L3: no r() line, no sentinel -- both
        # checked above) and a completion footer, but nothing was echoed after the opener -- the leg
        # executed nothing, so it verified nothing. Never PASS.
        g["line"] = opener_line or g["tail_line"]
        g["cause"] = ("L6 no executed statement: the grammar is clean and the completion footer is present "
                      "(log line %d) but no command line was echoed after the log's opener%s; a leg that "
                      "executed nothing verified nothing"
                      % (g["tail_line"], " (`. do` at log line %d)" % opener_line if opener_line else ""))
    elif g["self_closed"]:
        g["verdict"] = "PASS"
        g["cause"] = ("NO-EOD-SELF-CLOSED: 0 anchored + 0 wrapped r() lines, no sentinel; no footer because "
                      "the do-file's last command is `log close` on its own same-named log (' closed on:' "
                      "at log line %d)" % closed_at[-1])
    else:
        g["verdict"] = "PASS"
        g["cause"] = "0 anchored + 0 wrapped r() lines, end of do-file at the tail, no sentinel"
    return g


def grade_engine_text(engine, path, sentinels=None, end_marker=None):
    """Per-engine error vocabulary (GRAMMAR[engine]) over an engine log or captured stdout; for
    `generic` the last-resort grammar, whose clean result is no verdict (UNGRADED), not PASS. The `end_marker`
    is ANCHORED like a sentinel: `re.match` at the start of a
    non-echoed line, so a marker quoted mid-line (`note: DONE is printed when ...`) or inside a
    shell trace (`+ echo DONE`) is not completion evidence; a marker that legitimately sits
    mid-line needs an explicit `.*` prefix. Returns a dict with keys verdict, rcode, line, cause,
    hits, sentinel_hits, end_marker, complete, grammar."""
    vocab = GRAMMAR.get(engine, _LAST_RESORT_VOCAB)
    sentinels = list(DEFAULT_SENTINELS.get(engine, [])) if sentinels is None else list(sentinels)
    end_rx = re.compile(end_marker) if end_marker else None
    g = {"verdict": "FAIL", "rcode": None, "line": 0, "cause": "", "hits": [], "sentinel_hits": [],
         "end_marker": None if end_rx is None else False, "complete": None,
         "grammar": "last-resort" if engine == "generic" else engine}
    errs, silent, last_nb = [], [], None
    for i, s in _read_lines(path):
        if s.strip():
            last_nb = (i, s)
        if _echoed(engine, s):
            continue
        for rx, label in vocab:
            if rx.match(s):
                errs.append((i, s, label))
                break
        for rx, cause in sentinels:
            if re.match(rx, s):
                silent.append((i, s, cause))
        if end_rx is not None and end_rx.match(s):   # anchored at the line start, never searched
            g["end_marker"] = True
    g["hits"] = [(i, s) for i, s, _ in errs]
    g["sentinel_hits"] = silent
    # completion evidence for a non-Stata engine is the supplied end marker (None = none supplied)
    g["complete"] = None if end_rx is None else bool(g["end_marker"])
    if errs:
        g["line"] = errs[0][0]
        g["rcode"] = "error-line"
        g["cause"] = ("%d %s error line(s) [%s], first at log line %d: %s"
                      % (len(errs), g["grammar"], errs[0][2], errs[0][0], errs[0][1][:120]))
    elif end_rx is not None and not g["end_marker"]:
        g["line"] = last_nb[0] if last_nb else 0
        g["cause"] = "end marker %r not found in the log (killed or truncated run)" % end_marker
    elif silent:
        g["line"] = silent[0][0]
        g["cause"] = "sentinel: %s (%d hit(s), first at log line %d)" % (silent[0][2], len(silent), silent[0][0])
    elif engine == "generic" and end_rx is None:
        g["verdict"] = "UNGRADED"
        g["cause"] = ("no verdict: no engine vocabulary for a generic leg and no end_marker supplied; "
                      "no last-resort pattern fired, no sentinel -- not a PASS (declare the engine or "
                      "an end_marker so this leg can be judged from its log)")
    else:
        g["verdict"] = "PASS"
        g["cause"] = ("no %s error line, no sentinel%s"
                      % (g["grammar"], ", end marker present" if end_rx else ""))
    return g


def grade_generic_text(engine, path, sentinels=None, end_marker=None):
    """Importable alias of grade_engine_text (same arguments, same result)."""
    return grade_engine_text(engine, path, sentinels=sentinels, end_marker=end_marker)


# --------------------------------------------------------------------------- the contract
def grade(engine, log, shell_status=None, launched_at=None, finished_at=None, est_min=None,
          outputs=(), sentinels=None, dofile=None, end_marker=None, exit_policy="strict",
          min_runtime_frac=0.05, min_runtime_floor_min=60, grade_by_exit=False, name=None,
          driver_log=None, driver="python", nested_by=None):
    """Apply the contract. Returns a dict with verdict PASS|FAIL|UNGRADED, reasons, advisory, and
    the engine-grammar sub-result under 'log_grade'. NESTED ENGINE (rule N1): when `driver_log`
    is given, `engine`/`log` are the INNER engine and its log (judged by the whole contract) and
    `driver_log` is the transcript of the `driver` (default python) that launched it, judged by the
    driver's grammar; the leg is PASS only if both readings pass, and the record carries both
    (`driver`, `driver_log`, `driver_verdict`, `driver_cause`, `driver_log_grade`, `inner_engine`,
    `inner_log`, `inner_verdict`, `nested_by`)."""
    if engine not in ENGINES:
        raise ValueError("engine must be one of %s" % (ENGINES,))
    reasons, advisory = [], []
    now = time.time()
    # the leg window may arrive as an epoch, a numeric string or a datetime (the runner's
    # own `t0`); anything else is dropped -- with a note -- rather than raised
    for _nm, _val in (("launched_at", launched_at), ("finished_at", finished_at)):
        if _val is not None and _as_epoch(_val) is None:
            advisory.append("%s=%r is not a time; ignored (no runtime / freshness checks)" % (_nm, _val))
    launched_at, finished_at = _as_epoch(launched_at), _as_epoch(finished_at)
    fin = finished_at if finished_at is not None else now
    runtime = (fin - launched_at) if launched_at is not None else None
    lg = None
    log_ok = None
    ungraded = None   # set to the no-verdict (UNGRADED) cause when the contract has nothing to judge the run by

    # L1 -- log present and fresh. A `generic` leg has no engine grammar to judge against, so a
    # missing log and an existing-but-empty log are treated IDENTICALLY here (both exempt from
    # L1); with nothing to read, such a leg gets no verdict unless the exit code fails it (E1) or the
    # caller supplied an end_marker (which an absent log cannot satisfy -> FAIL). "Empty" includes
    # whitespace-only.
    if engine == "generic" and _log_is_blank(log):
        log_ok = None  # generic legs need not write a log
        if end_marker:
            reasons.append("L2: end marker %r cannot be found: the generic leg wrote no log (%s)"
                           % (end_marker, log or "<none>"))
        else:
            ungraded = ("no verdict: generic leg with no log to judge (%s) and no end_marker; the exit "
                        "status alone is not a verdict" % (log or "<none>"))
    elif _log_is_blank(log):
        reasons.append("L1: engine log missing or empty: %s" % (log or "<none>"))
        log_ok = False
    elif launched_at is not None and os.path.getmtime(log) < launched_at - 2:
        reasons.append("L1: stale log: mtime %s predates this launch %s (the engine never wrote one this run)"
                       % (_iso(os.path.getmtime(log)), _iso(launched_at)))
        log_ok = False
    else:
        # L2 + L3 -- grammar and sentinels
        if engine == "stata":
            lg = grade_stata_text(log, dofile=dofile, sentinels=sentinels)
        else:
            lg = grade_engine_text(engine, log, sentinels=sentinels, end_marker=end_marker)
        log_ok = lg["verdict"] == "PASS"
        if lg["verdict"] == "UNGRADED":
            ungraded = lg["cause"]
        elif not log_ok:
            # an L6 cause carries its own label; every other log-grammar cause is L2/L3
            reasons.append(lg["cause"] if lg["cause"].startswith("L6 ") else "L2/L3: %s" % lg["cause"])

    # L4 -- runtime sanity
    if est_min is not None and runtime is not None:
        try:
            em = float(est_min)
        except (TypeError, ValueError):
            em = None
        if em is not None and em >= float(min_runtime_floor_min):
            need = float(min_runtime_frac) * em * 60.0
            if runtime < need:
                reasons.append("L4: RUNTIME-SANITY: ran %.0f s but the estimate is %.0f min (needs >= %.0f s = %.0f%% "
                               "of it); a clean-looking log after an implausibly short run is not a completion"
                               % (runtime, em, need, 100.0 * float(min_runtime_frac)))

    # L5 -- outputs inside the leg window
    missing, stale = [], []
    for p in outputs or ():
        if not os.path.isfile(p) or os.path.getsize(p) == 0:
            missing.append(p)
        elif launched_at is not None:
            mt = os.path.getmtime(p)
            if mt < launched_at - 2 or mt > fin + 2:
                stale.append("%s (mtime %s, window %s..%s)" % (p, _iso(mt), _iso(launched_at), _iso(fin)))
    if missing:
        reasons.append("L5: expected output missing/empty: %s" % missing)
    if stale:
        reasons.append("L5: expected output not refreshed inside the leg window: %s" % stale)

    # E1 -- the exit code check: (a) never PASS on rc != 0 without a log-based override,
    # (b) never FAIL -- or PASS -- on rc == 0 alone. `exit_policy="ignore"` is an override only
    # when the log carries positive completion evidence on top of a clean grammar: Stata's footer
    # or self-closed class, or an end_marker the log satisfies (`log_grade["complete"]`).
    if shell_status is not None and shell_status != 0:
        msg = "E1: exit status %s != 0" % shell_status
        if exit_policy != "ignore":
            reasons.append(msg)
        elif lg is not None and log_ok and lg.get("complete"):
            advisory.append(msg + " (recorded; exit_policy=ignore honoured: the log is clean and carries "
                            "completion evidence -- %s)" % ("the Stata footer / self-closed class" if engine == "stata"
                                                            else "the end_marker was found"))
        else:
            what = ("the log grammar is not clean" if lg is not None and not log_ok and not ungraded else
                    "no log was read" if lg is None else
                    "the leg has no verdict" if ungraded else
                    "no completion evidence in the log (%s)" % ("no Stata footer" if engine == "stata"
                                                                  else "no end_marker supplied or found"))
            reasons.append(msg + " and no log-based override: exit_policy=ignore needs a clean log WITH "
                           "completion evidence, but %s" % what)
    if engine == "generic" and log_ok is None and shell_status is None and ungraded:
        ungraded += "; no exit status either"
    # E2 -- NO EXIT STATUS AND NO COMPLETION EVIDENCE (the generic leg's rule for every engine). With no
    # exit status supplied at all (a post-hoc read of a surviving log; the CLI without --shell-status) a
    # grammar-clean log is a PASS only when it carries POSITIVE completion evidence: Stata's footer or the
    # self-closed class, or an `end_marker` the log satisfies (`log_grade["complete"]`). Without it nothing
    # says the run reached its end -- a launcher that never started it can leave a transcript with no
    # error line in it -- so there is no verdict (UNGRADED), never a PASS. rc == 0 is that evidence on the runner path
    # (the process started and exited normally); rc != 0 is E1.
    if (shell_status is None and not grade_by_exit and lg is not None and log_ok and not lg.get("complete")
            and not reasons and not ungraded):
        ungraded = ("E2 no verdict: no exit status was supplied and the %s log carries no completion evidence (%s) -- "
                    "a clean grammar alone cannot tell a finished run from one that never started; not a PASS "
                    "(supply the exit status, or an end_marker the log satisfies)"
                    % (engine, "no end_marker supplied" if lg.get("complete") is None else "the end_marker was not found"))

    # N1 -- NESTED ENGINE: the driver's own transcript, read by the driver's grammar (its error vocabulary,
    # the launcher lines, its sentinels). No completion requirement and no L1 on it: the inner engine's log carries
    # the leg's completion evidence, and a silent driver is normal. An error line there fails the leg whatever the
    # inner log says (a driver that raised after -- or instead of -- launching the engine did not complete the leg).
    dg, driver_verdict = None, None
    if driver_log is not None:
        if driver not in GRAMMAR:
            raise ValueError("driver must be one of %s" % (tuple(GRAMMAR),))
        if _log_is_blank(driver_log):
            driver_verdict = "-"
            advisory.append("N1: the %s driver transcript is empty or absent (%s); only the inner %s log was read"
                            % (driver, driver_log, engine))
        else:
            dg = grade_engine_text(driver, driver_log)
            driver_verdict = "PASS" if dg["verdict"] in ("PASS", "UNGRADED") else "FAIL"
            if driver_verdict == "FAIL":
                reasons.append("N1: the %s driver's transcript is not clean: %s" % (driver, dg["cause"]))
    inner_verdict = "FAIL" if [r for r in reasons if not r.startswith("N1: ")] else ("UNGRADED" if ungraded else "PASS")

    if reasons:
        verdict = "FAIL"
    elif ungraded:
        verdict = "UNGRADED"
    else:
        verdict = "PASS"
    if grade_by_exit:
        # explicit opt-out: the exit code IS the verdict; everything above becomes advisory. With
        # no exit status at all there is nothing to judge by: no verdict (UNGRADED), not FAIL (an absent
        # status is not a nonzero status, so `None` is tested apart from `!= 0`).
        if shell_status is None:
            exit_verdict = "UNGRADED"
        else:
            exit_verdict = "PASS" if shell_status == 0 else "FAIL"
        if verdict != exit_verdict:
            advisory.append("--grade-by-exit opt-out in force: log-based verdict would be %s (%s)"
                            % (verdict, "; ".join(reasons) if reasons else (ungraded or "clean")))
        reasons = [] if shell_status in (0, None) else ["exit status %s != 0 (--grade-by-exit)" % shell_status]
        verdict = exit_verdict
        ungraded = ("no verdict: --grade-by-exit opt-out in force but no exit status was supplied "
                    "(nothing to judge by)") if shell_status is None else None

    cause = "; ".join(reasons) if reasons else (
        (ungraded if ungraded else (lg["cause"] if lg else "exit status %s (--grade-by-exit)" % shell_status))
        + ("" if runtime is None else "; ran %.0f s" % runtime)
        + ("" if not outputs else "; %d output(s) fresh" % len(outputs)))
    rcode = (lg or {}).get("rcode") or "none"
    v = {
        "name": name, "engine": engine, "log": log, "verdict": verdict, "rcode": rcode, "cause": cause,
        "reasons": reasons, "advisory": advisory, "shell_status": shell_status,
        "graded_by": "exit code (opt-out)" if grade_by_exit else "log content + runtime + outputs; exit code advisory",
        "runtime_s": None if runtime is None else round(runtime, 1), "est_min": est_min,
        "launched_at": launched_at, "finished_at": fin if launched_at is not None else None,
        "outputs": list(outputs or ()), "log_grade": lg, "exit_policy": exit_policy,
        "grader": "log_grader.py %s" % __version__, "grader_sha256": grader_sha256(),
    }
    if driver_log is not None:
        # the nested record (N1): both readings, named as the runner contract documents them
        v.update({"driver": driver, "driver_log": driver_log, "driver_verdict": driver_verdict,
                  "driver_cause": dg["cause"] if dg else "driver transcript empty or absent",
                  "driver_log_grade": dg, "inner_engine": engine, "inner_log": log,
                  "inner_verdict": inner_verdict, "nested_by": nested_by or "caller"})
    return v


def _iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def verdict_line(v):
    """One `LEG-VERDICT:` line; parseable by the case-runner regex in the module docstring."""
    lg = v.get("log_grade") or {}
    # a nested record (N1) names both readings ahead of grader_sha256; a plain record's line carries none of them
    nested = ("" if "driver_verdict" not in v else
              "nested=%s>%s driver_verdict=%s inner_verdict=%s " % (v.get("driver"), v.get("inner_engine"),
                                                                    v.get("driver_verdict"), v.get("inner_verdict")))
    return ("LEG-VERDICT: %s engine=%s name=%s rcode=%s anchored=%s wrapped=%s end_of_do_file=%s statements=%s "
            "runtime_s=%s exit=%s graded_by=%s %sgrader_sha256=%s cause=%s"
            % (v["verdict"], v["engine"], v.get("name") or "-", v["rcode"], lg.get("anchored", "-"),
               lg.get("wrapped", "-"), "yes" if lg.get("end_of_do_file") else ("-" if "end_of_do_file" not in lg else "no"),
               lg.get("statements", "-"),
               v.get("runtime_s") if v.get("runtime_s") is not None else "-", v.get("shell_status"),
               "exit-optout" if v["graded_by"].startswith("exit") else "log", nested, v.get("grader_sha256", "-"),
               v["cause"]))


# --------------------------------------------------------------------------- runner integration
def infer_engine(argv):
    """(engine, leg_name, cwd_rel, root, dofile_rel) from a stage argv."""
    toks = list(argv or [])
    engine, name, cwd, root, dof = None, None, None, None, None
    for i, a in enumerate(toks):
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if a == "--stata" and nxt:
            engine, name = "stata", nxt
        elif a in ("--matlab", "--matlab-eval") and nxt:
            engine, name = "matlab", (nxt if a == "--matlab" else "matlab_eval")
        elif a in ("--octave", "--octave-eval") and nxt:
            engine, name = "octave", (nxt if a == "--octave" else "octave_eval")
        elif a in ("--rscript", "--r") and nxt:
            engine, name = "r", os.path.splitext(os.path.basename(nxt))[0]
        elif a == "--python" and nxt:
            engine, name = "python", "python"
        elif a == "--julia" and nxt:
            engine, name = "julia", os.path.splitext(os.path.basename(nxt))[0]
        elif a in ("--fortran", "--native", "--c") and nxt:
            engine, name = ("c" if a == "--c" else "fortran"), os.path.basename(nxt)
        elif a == "--cwd" and nxt:
            cwd = nxt
        elif a == "--root" and nxt:
            root = nxt
    if engine is None:
        base = os.path.basename(toks[0]).lower() if toks else ""
        low = [t.lower() for t in toks]
        if base.startswith("stata") or any(t.endswith(".do") for t in low):
            engine = "stata"
            for t in toks:
                if t.lower().endswith(".do"):
                    dof = t
                    name = os.path.splitext(os.path.basename(t))[0]
        elif base in ("octave", "octave-cli", "octave-gui"):
            engine, name = "octave", "octave"
        elif base == "matlab" or "-batch" in low:
            engine, name = "matlab", "matlab"
        elif base == "rscript" or any(t.lower().endswith(".r") for t in low):
            engine, name = "r", "r"
        elif base == "julia" or any(t.lower().endswith(".jl") for t in low):
            engine = "julia"
            jl = next((t for t in toks if t.lower().endswith(".jl")), None)
            name = os.path.splitext(os.path.basename(jl))[0] if jl else "julia"
        elif base.startswith("python") or any(t.endswith(".py") for t in toks):
            engine, name = "python", (os.path.splitext(os.path.basename(next(t for t in toks if t.endswith(".py"))))[0]
                                      if any(t.endswith(".py") for t in toks) else "python")
        else:
            engine, name = "generic", base or "stage"
    return engine, name, cwd, root, dof


def _est_min_lookup(st, case_dir):
    if st.get("est_min") is not None:
        return st["est_min"], "stage plan"
    name = st.get("name")
    p = os.path.join(case_dir, "port", "est_min.json")
    if os.path.isfile(p):
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            if name in d:
                return d[name], "port/est_min.json"
        except (OSError, ValueError):
            pass
    return None, None


def stata_batch_log_basenames(dofile_or_name):
    """The batch-log basename for a do-file: the do-file's own name with `.log` (`X.do` -> `X.log`;
    the batch-mode example of Stata's Getting Started manuals: `stata -b do bigjob` logs to
    `bigjob.log`). No truncated or otherwise derived name is predicted: a log written under another
    name is not found (L1), never guessed. Returned as a one-element list (find_engine_log() appends
    the leg name's basename when it differs). Accepts `NAME`, `NAME.do` or a path."""
    b = os.path.basename(dofile_or_name or "")
    if b.lower().endswith(".do"):
        b = b[:-3]
    return [b + ".log"]


def _guess_dofile_beside_log(log):
    """The do-file that produced `log`, read from the log's directory: `<log stem>.do` when it
    exists, else None (no other name is guessed)."""
    d = os.path.dirname(log) or "."
    stem = os.path.splitext(os.path.basename(log))[0]
    exact = os.path.join(d, stem + ".do")
    if os.path.isfile(exact):
        return exact
    return None


def find_engine_log(engine, name, cwd_rel, root, dof, case_dir, stage_log, launched_at, stage_cwd=None):
    """Candidate engine-log paths for a stage and the one to read. For Stata the log basename is
    the do-file's own name (stata_batch_log_basenames()), followed by the leg name's when the two
    differ, and the CANDIDATE ORDER decides: the first basename with an existing (fresh, when the
    launch time is known) file wins; mtime only decides among files with the SAME basename in
    different candidate directories, never across basenames: a clean `build_step.log` beside a
    newer, unrelated `tables.log` carrying `r(601);` is judged on `build_step.log` when the do-file
    is `build_step.do`, not on the newest file among all candidates.
    A stale first candidate (older than the launch) yields to a fresh second one: a log the
    engine did not write this run is not evidence (L1). `launched_at` may be an epoch, a numeric
    string or a datetime (the runner's own `t0`), as in grade()."""
    cands = []
    if engine == "stata" and name:
        launched_at = _as_epoch(launched_at)
        bases = stata_batch_log_basenames(dof or name)
        if dof and name and not os.path.basename(dof).startswith(name):
            for b in stata_batch_log_basenames(name):
                if b not in bases:
                    bases.append(b)
        dirs = []
        if root:
            r = root if os.path.isabs(root) else os.path.join(case_dir, root)
            dirs.append(os.path.join(r, cwd_rel or "."))
        if dof:
            d = dof if os.path.isabs(dof) else os.path.join(stage_cwd or case_dir, dof)
            dirs.append(os.path.dirname(d))
            dirs.append(stage_cwd or case_dir)
        dirs.append(os.path.join(case_dir, "logs", "run_all", "stata"))
        dirs.append(os.path.join(case_dir, "local", "run_leg"))
        # [(basename, [paths in directory order])], de-duplicated, the do-file's name first
        by_base = [(base, list(dict.fromkeys(os.path.normpath(os.path.join(d, base)) for d in dirs)))
                   for base in bases]
        cands = list(dict.fromkeys(p for _, paths in by_base for p in paths))

        def pick(accept):
            for _base, paths in by_base:
                have = [p for p in paths if os.path.isfile(p) and accept(p)]
                if have:
                    return max(have, key=os.path.getmtime)   # mtime decides only within one basename
            return None

        if launched_at is not None:
            got = pick(lambda p: os.path.getmtime(p) >= launched_at - 2)
            if got is not None:
                return got, cands
        return pick(lambda p: True), cands
    return stage_log, [stage_log]


# --------------------------------------------------------------------------- nested engine (N1)
# A python DRIVER stage (argv `python3 <driver>.py --leg main`: argv[0] is python or a .py
# argument, no engine flag) is a python leg to infer_engine, on its own transcript; judged as one
# alone, the Stata / MATLAB / R log the driver launched goes unread. The nested rule reads what
# the stage dict and the transcript already carry; it has no argv form of its own:
#   stage dict   `inner_engine`: the engine the driver launches; `inner_log` (optional): its log,
#                relative to case_dir, `{CASE}`/`{ROOT}` honoured like `outputs`; or the
#                equivalent spelling `driver: "python"` beside `engine: <inner>`;
#   transcript   an inner engine's OPENER in the driver's transcript (a Stata `. do FILE` /
#                `. run FILE` echo or its `end of do-file` footer or banner; the MATLAB
#                `< M A T L A B (R) >` banner; Octave's `GNU Octave, version`; R's
#                `R version N.N.N (` banner; a `julia> ` prompt) together with an inner log the
#                driver NAMES on a line (`log=<path>` or `-> <path>`, a `.log` / `.Rout` path).
#                An opener with no resolvable log, or a named log whose engine cannot be told,
#                changes nothing: the stage is judged as a python leg, with an advisory.
# ONE READING PER PATH, NO SEARCH. A DECLARED `inner_log` is read exactly like `outputs` --
# `{CASE}` / `{ROOT}` placeholders, an absolute path as is, a relative one against the CASE
# folder -- and either that one file exists or the leg is REFUSED (FAIL, the L1 missing-log
# class, cause `N1 REFUSED: ...` naming the one path). A path the driver PRINTED (`log=<path>` /
# `-> <path>`) is read against the folder the driver ran in: the stage's working directory
# (`cwd` as the runner passes it to grade_stage, else the case folder). The transcript's own
# folder is where the runner writes its capture, not where the driver ran, so it is not read,
# and neither is the case folder as a fallback.
# When either route holds the stage is judged TWICE -- the driver transcript by the python
# grammar, the inner log by its own engine's grammar with the whole contract (footer, L6, L4,
# L5, E1, E2) -- and is PASS only if both pass (see grade(), `driver_log`).
_R_INNER_LOG_TOKENS = (re.compile(r"""(?:^|[\s(,;])log=["']?([^\s"',;)]+)"""), re.compile(r"""(?:^|\s)->\s+["']?([^\s"',;)]+)\s*$"""))
_INNER_LOG_SUFFIXES = (".log", ".rout")
_INNER_OPENERS = (
    ("stata", lambda s: bool(R_OPENER.match(s) or re.match(r"^\.\s+run\b", s) or s.strip() == END_OF_DO
                                or "Statistics and Data Science" in s or s.strip().startswith("___  ____  ____  ____  ____"))),
    ("matlab", lambda s: "< M A T L A B (R) >" in s or "< M A T L A B >" in s),
    ("octave", lambda s: s.startswith("GNU Octave, version")),
    ("r", lambda s: bool(re.match(r"^R version \d+\.\d+\.\d+ \(", s)) or s.startswith("Type 'q()' to quit R")),
    ("julia", lambda s: s.startswith("julia> ")),
)


def _engine_opener_in(lines):
    """The first inner-engine opener class found in `lines` (an iterable of str), or None."""
    for s in lines:
        for eng, test in _INNER_OPENERS:
            if test(s):
                return eng
    return None


def inner_from_transcript(stage_log, max_lines=20000):
    """(opener_engine|None, [named log paths in order of appearance]) read from a driver transcript (N1)."""
    if not stage_log or not os.path.isfile(stage_log):
        return None, []
    opener, paths = None, []
    try:
        for n, (_i, s) in enumerate(_read_lines(stage_log)):
            if n >= max_lines:
                break
            if opener is None:
                opener = _engine_opener_in([s])
            for rx in _R_INNER_LOG_TOKENS:
                for m in rx.finditer(s):
                    pth = m.group(1).rstrip(".") if not m.group(1).lower().endswith(_INNER_LOG_SUFFIXES) else m.group(1)
                    if pth.lower().endswith(_INNER_LOG_SUFFIXES) and pth not in paths:
                        paths.append(pth)
    except OSError:
        pass
    return opener, paths


def _sniff_log_engine(path, max_lines=60):
    """The engine whose opener / banner / prompt the head of `path` carries (a Stata log's `. cmd` echo counts), or None."""
    try:
        head = []
        for n, (_i, s) in enumerate(_read_lines(path)):
            if n >= max_lines:
                break
            head.append(s)
    except OSError:
        return None
    eng = _engine_opener_in(head)
    if eng is None and any(s.startswith(". ") for s in head) and any("log:" in s or s.startswith(". ") for s in head[:5]):
        eng = "stata"
    if eng is None and any(_OCTAVE_PROMPT.match(s) for s in head):
        eng = "matlab"
    return eng


def _resolve_inner_log(pth, case_dir, cwd, stage_log, root_eff=None, declared=False):
    """ONE reading of an inner-log path, no search across folders. Returns (the path when that
    one file exists else None, [the one path read]). A DECLARED path (`st["inner_log"]`, declared=True) is read
    like `outputs`: `{CASE}` / `{ROOT}` placeholders, absolute as is, relative against the CASE folder. A path
    the driver PRINTED in its transcript (declared=False) is read against the folder the driver ran in: the
    stage's working directory `cwd` (the runner's cwd for the stage), else the case folder -- not the
    transcript's own folder (where the runner writes its capture, not where the driver ran).
    `stage_log` takes no part in the reading."""
    pth = pth.replace("{CASE}", case_dir)
    if root_eff:
        pth = pth.replace("{ROOT}", root_eff if os.path.isabs(root_eff) else os.path.join(case_dir, root_eff))
    if os.path.isabs(pth):
        one = pth
    elif declared:
        one = os.path.join(case_dir, pth)
    else:
        one = os.path.join(cwd or case_dir, pth)
    one = os.path.normpath(one)
    return (one if os.path.isfile(one) else None), [one]


def nested_inner(st, argv, stage_log, case_dir, cwd=None, root_eff=None, t0=None):
    """The nested-engine reading of a stage (N1): (inner_engine, inner_log|None, candidates, nested_by, advisory)
    or None when the stage is not nested. See the block comment above for the two routes."""
    inferred, name, cwd_rel, _root_arg, _dof = infer_engine(argv)
    declared = st.get("inner_engine")
    if not declared and st.get("driver") == "python" and st.get("engine") in ENGINES and st.get("engine") != "python":
        declared = st["engine"]
    if declared:
        if declared not in ENGINES:
            raise ValueError("inner_engine must be one of %s (got %r)" % (ENGINES, declared))
        inner_log, cands = None, []
        if st.get("inner_log"):
            # the declared path: one {CASE}-relative reading; it resolves or the leg is refused (grade_stage words it)
            inner_log, cands = _resolve_inner_log(st["inner_log"], case_dir, cwd, stage_log, root_eff, declared=True)
        else:
            _op, paths = inner_from_transcript(stage_log)
            for pth in reversed(paths):   # the driver's LAST named log is the leg's
                inner_log, c2 = _resolve_inner_log(pth, case_dir, cwd, stage_log, root_eff)
                cands += c2
                if inner_log:
                    break
            if inner_log is None and declared == "stata":
                # the do-file name rule (stata_batch_log_basenames) on the leg name: <name>.log in the stage cwd (argv `--cwd REL` under
                # `--root`, else the runner's cwd or case_dir) plus the runner's logs/run_all/stata copy
                leg = st.get("name") or name
                inner_log, c3 = find_engine_log("stata", leg, cwd_rel, root_eff, (leg + ".do") if leg else None,
                                                case_dir, None, t0, stage_cwd=cwd)
                cands += c3
        return declared, inner_log, list(dict.fromkeys(cands)), "stage plan (inner_engine=%s%s)" % (
            declared, ", inner_log" if st.get("inner_log") else ""), None
    if inferred != "python" or st.get("engine", "python") != "python":
        return None
    opener, paths = inner_from_transcript(stage_log)
    if not paths:
        if opener:
            return (None, None, [], None, "N1: the driver transcript carries a %s opener but names no inner log "
                    "(`log=<path>` / `-> <path>`); judged as a python leg only -- declare inner_engine / inner_log "
                    "so the %s log is read" % (opener, opener))
        return None
    cands, inner_log, named = [], None, None
    for pth in reversed(paths):
        got, c2 = _resolve_inner_log(pth, case_dir, cwd, stage_log, root_eff)
        cands += c2
        if got:
            inner_log, named = got, pth
            break
    if inner_log is None:
        return (None, None, cands, None, "N1: the driver transcript names inner log(s) %s but none exists at %s; judged "
                "as a python leg only" % (paths[-3:], ", ".join(cands[:4])))
    eng = opener or _sniff_log_engine(inner_log)
    if eng is None:
        return (None, None, cands, None, "N1: the driver transcript names the inner log %s but neither the transcript "
                "nor the log's head carries an engine opener; judged as a python leg only -- declare inner_engine"
                % named)
    return eng, inner_log, list(dict.fromkeys(cands)), "transcript (%s; log named on a driver line: %s)" % (
        "%s opener in the transcript" % opener if opener else "%s opener in the named log" % eng, named), None


def grade_stage(st, rc, stage_log, t0, argv, case_dir, root=None, cwd=None, grade_by_exit=False, t1=None,
                print_line=True):
    """Runner hook. Returns (ok, cause, verdict_dict). A python driver stage that names an inner engine (stage dict
    `inner_engine` [/ `inner_log`], or an opener + a named log in its transcript) is judged by the nested rule N1."""
    t1 = t1 if t1 is not None else time.time()
    engine, name, cwd_rel, root_arg, dof = infer_engine(argv)
    root_eff = root_arg or root
    nested = nested_inner(st, argv, stage_log, case_dir, cwd=cwd, root_eff=root_eff, t0=t0)
    nested_advisory = None
    if nested and nested[0] is None:
        nested, nested_advisory = None, nested[4]
    driver = engine if engine in GRAMMAR else "generic"
    engine = st.get("engine", engine)
    if nested:
        engine, log, cands, nested_by = nested[0], nested[1], nested[2], nested[3]
        name, dof, cwd_rel = st.get("name") or name, None, None
    else:
        log, cands = find_engine_log(engine, name, cwd_rel, root_eff, dof, case_dir, stage_log, t0, stage_cwd=cwd)
    est_min, est_src = _est_min_lookup(st, case_dir)
    outputs = []
    for o in st.get("outputs") or []:
        o = o.replace("{CASE}", case_dir)
        if root_eff:
            o = o.replace("{ROOT}", root_eff if os.path.isabs(root_eff) else os.path.join(case_dir, root_eff))
        outputs.append(o if os.path.isabs(o) else os.path.join(case_dir, o))
    sentinels = None
    if st.get("sentinels"):
        sentinels = list(DEFAULT_SENTINELS.get(engine, [])) + [tuple(x) for x in st["sentinels"]]
    # the do-file itself (for the self-closed-log class): the argv's X.do, else ROOT/REL/NAME.do --
    # never guessed from the log's stem alone
    dofile = None
    if engine == "stata":
        dcands = []
        if dof:
            dcands.append(dof if os.path.isabs(dof) else os.path.join(cwd or case_dir, dof))
        if name and root_eff:
            r = root_eff if os.path.isabs(root_eff) else os.path.join(case_dir, root_eff)
            dcands.append(os.path.join(r, cwd_rel or ".", name + ".do"))
        if name and cwd:
            dcands.append(os.path.join(cwd, name + ".do"))
        dofile = next((os.path.normpath(p) for p in dcands if os.path.isfile(p)), None)
    nested_kw = dict(driver_log=stage_log, driver=driver, nested_by=nested_by) if nested else {}
    v = grade(engine, log, shell_status=rc, launched_at=t0, finished_at=t1, est_min=est_min, outputs=outputs,
              sentinels=sentinels, dofile=dofile, end_marker=st.get("end_marker"),
              exit_policy=st.get("exit_policy", "strict"), grade_by_exit=grade_by_exit, name=st.get("name") or name,
              **nested_kw)
    v["engine_log_candidates"] = cands
    v["dofile"] = dofile
    v["est_min_source"] = est_src
    if nested_advisory:
        v["advisory"].append(nested_advisory)
    if nested and log is None and st.get("inner_log"):
        # a declared inner_log is ONE reading ({CASE}-relative like `outputs`); absent = REFUSED. The class is the
        # absent-declared-log rejection: FAIL through L1 (engine log missing), never a search of other folders.
        v["cause"] = ("N1 REFUSED: the declared inner_log %r is not a file at its one reading %s ({CASE}-relative, as "
                      "`outputs`; absolute and {CASE} / {ROOT} forms honoured; no other folder is searched); %s"
                      % (st["inner_log"], cands[0] if cands else "-", v["cause"]))
        v["refused"] = "declared inner_log absent: %s" % (cands[0] if cands else st["inner_log"])
    elif nested and log is None:
        v["cause"] = "no %s log found for the nested leg %s (looked at: %s); %s" % (
            engine, name, ", ".join(cands) or "<no inner_log declared, none named in the transcript>", v["cause"])
    elif engine == "stata" and log is None:
        v["cause"] = "no Stata log found for leg %s (looked at: %s); %s" % (name, ", ".join(cands), v["cause"])
    if print_line:
        # quote the engine log tail so the runner's stage log carries the evidence
        if log and log != stage_log and os.path.isfile(log):
            try:
                with open(log, encoding="utf-8", errors="replace") as f:
                    lines = f.readlines()
                print("---- last %d lines of %s ----" % (min(25, len(lines)), os.path.relpath(log, case_dir)))
                for ln in lines[-25:]:
                    sys.stdout.write("   | " + ln)
                print("---- end of log tail ----")
            except OSError:
                pass
        for a in v["advisory"]:
            print("   advisory: " + a)
        print(verdict_line(v))
    return v["verdict"] == "PASS", v["cause"], v


# --------------------------------------------------------------------------- CLI
def _common(ap):
    ap.add_argument("--engine", required=True, choices=ENGINES)
    ap.add_argument("--log", required=True)
    ap.add_argument("--shell-status", type=int, default=None)
    ap.add_argument("--launched-at", type=float, default=None)
    ap.add_argument("--finished-at", type=float, default=None)
    ap.add_argument("--est-min", type=float, default=None)
    ap.add_argument("--output", action="append", default=[])
    ap.add_argument("--sentinel", action="append", default=[], help="REGEX or REGEX::cause")
    ap.add_argument("--dofile", default=None)
    ap.add_argument("--end-marker", default=None)
    ap.add_argument("--exit-policy", choices=("strict", "ignore"), default="strict")
    ap.add_argument("--min-runtime-frac", type=float, default=0.05)
    ap.add_argument("--min-runtime-floor-min", type=float, default=60)
    ap.add_argument("--grade-by-exit", action="store_true", help="explicit opt-out: exit status is the verdict")
    ap.add_argument("--name", default=None)
    ap.add_argument("--driver-log", default=None,
                    help="nested leg (N1): the transcript of the driver that launched --engine's --log; judged by --driver's grammar")
    ap.add_argument("--driver", default="python", choices=[e for e in ENGINES if e != "stata"])
    ap.add_argument("--json-out", default=None)


def _sentinels_from_args(engine, items):
    if not items:
        return None
    out = list(DEFAULT_SENTINELS.get(engine, []))
    for it in items:
        rx, _, cause = it.partition("::")
        out.append((rx, cause or "sentinel %r" % rx))
    return out


def cmd_grade(args):
    v = grade(args.engine, args.log, shell_status=args.shell_status, launched_at=args.launched_at,
              finished_at=args.finished_at, est_min=args.est_min, outputs=args.output,
              sentinels=_sentinels_from_args(args.engine, args.sentinel), dofile=args.dofile,
              end_marker=args.end_marker, exit_policy=args.exit_policy, min_runtime_frac=args.min_runtime_frac,
              min_runtime_floor_min=args.min_runtime_floor_min, grade_by_exit=args.grade_by_exit, name=args.name,
              driver_log=args.driver_log, driver=args.driver, nested_by="cli (--driver-log)" if args.driver_log else None)
    print(json.dumps(v, indent=2, default=str))
    print(verdict_line(v))
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(v, f, indent=2, default=str)
            f.write("\n")
    return 0 if v["verdict"] == "PASS" else 1


def cmd_run(args):
    args.launched_at = time.time()
    proc = subprocess.run(args.command)
    args.shell_status = proc.returncode
    args.finished_at = time.time()
    return cmd_grade(args)


# --------------------------------------------------------------------------- selftest fixtures
# Synthetic, one per log shape the contract judges, written from the documented log grammar of each
# engine (for Stata: the `. ` command echo and its `> ` continuation, the `r(#);` return-code line
# and messages of the documented forms -- [U] 8, Error messages and return codes -- and the
# `end of do-file` marker) with invented commands, data, file and variable names. No fixture
# carries a case identifier, a host name or an absolute path.

FIX_S1_FIGURE_LEG_R601 = """\
. do "figure_leg.do"
. capture cd "work"
. use "inputs/figure_data", clear
file inputs/figure_data.dta not found
r(601);

end of do-file
r(601);
"""
# S1: a Stata figure leg's batch log -- anchored r(601) with exit code 0, the shape an
# exit-code verdict books PASS.

FIX_S1B_TABLE_LEG_R199 = """\
. do "table_leg.do"
. use "inputs/table_data", clear
. nosuchcmd y x
command nosuchcmd is unrecognized
r(199);

end of do-file
r(199);
"""
# S1b: a Stata table leg's batch log -- anchored r(199), an unrecognized (invented) command.

FIX_S2_EARLY_COMPLETION = """\
. do "main.do"
. global rscript "Rscript"
. cd "step_a"
. shell "${rscript}" --vanilla prepare_inputs.R > prepare_log.txt 2>&1

. do "clean_inputs.do"
. use "../inputs/raw_inputs.dta", clear
. save "../inputs/clean_inputs.dta", replace
file ../inputs/clean_inputs.dta saved

end of do-file

. cd ".."
.
end of do-file
"""
# S2: a master Stata log whose grammar is clean because a child launched through `shell` failed
# and Stata propagates no status for it. The fixture row sets an 18-minute launch window
# against est_min 1560, so the verdict is L4 runtime sanity.

FIX_S3_RC0_DEATH = """\
. do "analysis/master.do"
. do "setup.do"
. global setup_dir "setup"
. local n_steps 3
. nosuchinstaller, update
command nosuchinstaller is unrecognized
r(199);

end of do-file
r(199);

end of do-file
r(199);
"""
# S3: a leg that dies in its own installer step -- anchored r(199), footer present, exit code 0.
# The fixture row sets a 3-second launch window against est_min 24480, so both L2 and L4 fire.

# S4: a per-leg sentinel (no engine has a default one). The pair below is judged with the invented
# sentinel SENTINEL_FIXTURE: a leg whose program prints a silent-failure line and exits with no r() line.
SENTINEL_FIXTURE = [(r"^SILENT-NOOP-MARKER\b",
                     "per-leg sentinel (invented for the selftest): the leg's program printed its silent no-op marker")]

FIX_SENTINEL_ECHOED_COMMENT_CLEAN = """\
. do "resample_leg.do"
. * The next lines quote this leg's sentinel text in a comment, so the engine echoes it
. *     back on `. *` lines (an echo, not engine output):
. *         "SILENT-NOOP-MARKER: the estimation step returned without estimating"
. *     an anchored sentinel must not fire on these lines.
. use "Data/panel.dta", clear
. regress y x, vce(cluster region)
. estimates save "results/resample_leg", replace
file results/resample_leg.ster saved

end of do-file
"""
# S4a: the sentinel text appears ONLY on echoed comment lines (`. *` prefix), so the leg is
# clean and must PASS. An unanchored substring sentinel would fail it on the echo.

FIX_SENTINEL_ENGINE_OUTPUT_FAIL = """\
. do "resample_leg2.do"
. use "Data/panel.dta", clear
. display "SILENT-NOOP-MARKER: the estimation step returned" ///
>     " without estimating"
SILENT-NOOP-MARKER: the estimation step returned without estimating

end of do-file
"""
# S4b: an engine-output line (the display output, not its `. ` echo or its `> ` continuation) starts
# with the sentinel text, so the leg FAILs (L3) -- the program exited without an r() line, having
# computed nothing.

FIX_CLEAN = """\
. do "table1.do"
. use "Data/analysis", clear
. areg y x, absorb(unit) cluster(group)
. outreg2 using "Output/table1.xls", replace

end of do-file
"""

FIX_MATLAB_ERR = """\
matlab leg: simulations.m (cwd=code/matlab)
Error using load_moments (line 4)
Input file not found.
Error in simulations (line 12)
"""

FIX_R_ERR = """\
Loading required package: tidyverse
Error in library(sf) : there is no package called 'sf'
Execution halted
"""

# --- per-engine synthetic fixtures (clean + error per engine; shapes only, no case content) ---------

FIX_JULIA_CLEAN = """\
julia leg: main.jl (cwd=code/julia)
  Activating project at `code/julia`
solving model ... done in 12.3 s
wrote output/moments.csv
"""
FIX_JULIA_LOADERROR = """\
julia leg: main.jl (cwd=code/julia)
ERROR: LoadError: UndefVarError: `solve_model` not defined in `Main`
Stacktrace:
 [1] top-level scope
   @ code/julia/main.jl:14
in expression starting at code/julia/main.jl:14
"""
FIX_JULIA_METHODERROR_TAIL = """\
julia leg: sim.jl (cwd=code/julia)
MethodError: no method matching +(::Vector{Float64}, ::Float64)
Closest candidates are:
  +(::Any, ::Any, ::Any, ::Any...)
Stacktrace:
 [1] simulate(n::Int64)
"""
# a subprocess's exception tail can reach the captured log without the `ERROR:` header (a subprocess
# or a thread that printed only the class line and the stack)
FIX_JULIA_PROMPT_ECHO_CLEAN = """\
julia> # the string "ERROR: LoadError" in this echoed comment is not engine output
julia> include("main.jl")
solving model ... done
"""

FIX_PY_CLEAN = """\
python leg: build_panel.py
reading inputs ... 12,000 rows
wrote data/processed/panel.csv
"""
FIX_PY_TRACEBACK = """\
python leg: build_panel.py
Traceback (most recent call last):
  File "build_panel.py", line 8, in <module>
    import geopandas
ModuleNotFoundError: No module named 'geopandas'
"""
FIX_PY_TERMINAL_LINE_ONLY = """\
python leg: run_child.py
child process exited
ValueError: could not convert string to float: 'NA'
"""
# a child's traceback tail forwarded by a parent that swallowed the header: the terminal
# `<Name>Error:` line alone must still fail the leg
FIX_PY_ERROR_WORD_MIDLINE_CLEAN = """\
python leg: fit.py
standard error: 0.031 (robust)
Error rate: 0.05 is the target; fit converged
done
"""
# "Error rate:" at the start of a line is printed program text, not a Python exception class line
# (the pattern needs `<Name>Error:` with no space before "Error") -- must PASS

FIX_R_CLEAN = """\
R leg: estimate.R
Loading required package: fixest
estimation done; table written to output/table1.tex
"""
FIX_R_ERROR_COLON = """\
R leg: estimate.R
Error: object 'panel' not found
Execution halted
"""
FIX_R_BATCH_ECHO_CLEAN = """\
> # R CMD BATCH echoes commands with a `> ` prefix; this echoed comment contains the words Error in
> x <- 1
> print(x)
[1] 1
> proc.time()
   user  system elapsed
  0.201   0.030   0.229
"""
FIX_R_ERROR_RATE_CLEAN = """\
R leg: cv.R
Error rate: 0.0512
cross-validation done
"""
# the R grammar has no unanchored `Error\b.*:` clause: a printed `Error rate:` line is program text
# and this log is clean

FIX_OCTAVE_CLEAN = """\
octave leg: solve.m (cwd=code/matlab)
warning: function ./shims/round.m shadows a core library function
iteration 40: residual 1.2e-09
wrote output/solution.mat
"""
FIX_OCTAVE_X11_NOTICE_CLEAN = """\
octave: X11 DISPLAY environment variable not set
octave: disabling GUI features
octave leg: solve.m (cwd=code/matlab)
iteration 40: residual 1.2e-09
wrote output/solution.mat
"""
# every headless Octave run prints the two start-up notices; they are not errors, so the Octave
# vocabulary carries no `^octave: ` pattern (this fixture pins the two notices as clean)

FIX_OCTAVE_UNDEFINED = """\
octave leg: solve.m (cwd=code/matlab)
error: 'fmincon' undefined
error: called from
    solve at line 21 column 5
"""
FIX_MATLAB_LEGACY_QQQ = """\
??? Undefined function or variable 'readtable'.

Error in ==> simulations at 12
"""
FIX_MATLAB_PROMPT_ECHO_CLEAN = """\
>> % the string "Error using" in this echoed comment is not engine output
>> run('simulations.m')
done
"""

FIX_FORTRAN_CLEAN = """\
native leg: ./model (cwd=code/fortran)
 reading parameters
 solving ... converged after 23 iterations
STOP 0
"""
FIX_FORTRAN_FORRTL = """\
native leg: ./model (cwd=code/fortran)
 reading parameters
forrtl: severe (24): end-of-file during read, unit 10, file params.dat
Image              PC                Routine            Line        Source
model              0000000000403A2B  Unknown               Unknown  Unknown
"""
FIX_FORTRAN_STOP_MESSAGE = """\
native leg: ./model (cwd=code/fortran)
 reading parameters
STOP matrix not positive definite
"""
FIX_C_SEGFAULT = """\
native leg: ./solver (cwd=code/c)
allocating grid 4000 x 4000
Segmentation fault (core dumped)
"""
FIX_C_ASSERT = """\
native leg: ./solver (cwd=code/c)
solver: grid.c:88: build_grid: Assertion `n > 0' failed.
Aborted (core dumped)
"""

FIX_GENERIC_CLEAN = """\
unpacking archive ... 214 files
copying inputs to work/
"""
FIX_GENERIC_KILLED = """\
unpacking archive ... 214 files
Killed
"""
FIX_GENERIC_TRACEBACK = """\
running helper
Traceback (most recent call last):
  File "helper.py", line 3, in <module>
KeyError: 'inputs'
"""
FIX_GENERIC_WITH_MARKER = """\
unpacking archive ... 214 files
copying inputs to work/
STAGE-COMPLETE staged=214
"""
# --- the end marker is anchored and a shell trace is an echo ------------------------------------
FIX_GENERIC_XTRACE_ECHO_ONLY = """\
+ echo STAGE-COMPLETE
+ ./stage --inputs work/
running stage
"""
# a `set -x` wrapper traces the command that WOULD print the marker; the leg was cut before it did
FIX_GENERIC_MARKER_MIDLINE = """\
note: STAGE-COMPLETE is printed when the stage finishes
running stage
"""
FIX_GENERIC_XTRACE_THEN_MARKER = """\
+ ./stage --inputs work/
running stage
+ echo STAGE-COMPLETE
STAGE-COMPLETE
"""
# --- rule L6, no executed statement (Stata) -----------------------------------------------------------
FIX_STATA_NO_EXECUTED_STATEMENT = """\
. do "empty_leg.do"

end of do-file
"""
# a do-file that holds nothing Stata executes (empty, or every line stripped by a preprocessing
# step): the batch run writes its opener, executes no statement and writes the footer. The grammar
# is clean (`0 anchored + 0 wrapped r() lines, end of do-file at the tail`) but nothing ran, so
# nothing was verified -> L6 FAIL. The opener `. do "empty_leg.do"` launched the leg and is not a
# statement of it.
FIX_STATA_COMMENTS_ONLY = """\
. do "notes_only.do"
. * every command of this leg was commented out; only these notes remain
. // display "nothing runs here"
.
end of do-file
"""
# echoed comment lines (`. *`, `. //`) and a blank echo (`.`) are not statements: still zero executed.
FIX_STATA_ERROR_BEFORE_FIRST_STATEMENT = """\
. do "absent_leg.do"
file absent_leg.do not found
r(601);
"""
# the do-file itself was not found: an anchored r(601) with no statement executed and no footer.
# This is an L2 FAIL (anchored r(601)) and must be reported as such -- the anchored error, not the
# zero statement count, is the cause; L6 never relabels an anchored or wrapped engine error, nor a
# sentinel hit (L3 is checked first; a zero-statement log that trips a sentinel reports the sentinel).
# --- L6 opener recognition: `run` is a statement, never the opener; a blank echo ahead of the
# opener does not take its place ----------------------------------------------------------------------
FIX_STATA_RUN_ONLY_STATEMENT = """\
. run "child_leg.do"
child_leg.do: 3 specifications estimated, estimates written to results/child_leg.csv
      name:  <unnamed>
       log:  L6_run_only_pass.log
  log type:  text
 closed on:  11 Sep 2026, 12:00:00
-------------------------------------------------------------------------------
"""
FIX_STATA_RUN_ONLY_DOFILE = (
    # lines 1-2: the header the committed fixture carries (Stata comments)
    "* SPDX-License-Identifier: MIT\n"
    "* Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by "
    "Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.\n") + """\
* parent leg (the do-file beside the log): its one statement runs the child, whose lines `run` does not echo
run "child_leg.do"
capture log close
"""
# a self-closed log (' closed on:' footer; the parent do-file beside it ends in
# `capture log close`) whose ONLY echo is `. run "child_leg.do"`, followed by the child's output.
# `run` executes the child without echoing its lines, so the child that executed IS the parent's
# executed statement: statements=1 and PASS (NO-EOD-SELF-CLOSED). A first-echo `. run` is never
# taken for the opener (that would read this log FAIL L6 with statements=0).
FIX_STATA_BLANK_ECHO_BEFORE_OPENER = """\
.
. do "parent_leg.do"

end of do-file
"""
# a blank `.` echo ahead of the batch run's `. do FILE` must not consume
# opener recognition. The opener is the first NON-BLANK command echo -- here `. do "parent_leg.do"`
# at log line 2 -- and nothing is echoed after it: statements=0, FAIL L6. Were the blank echo to
# take the opener's slot, the `. do` line would count as a statement and this log would PASS.

# --- launcher-failure lines (L2, every engine), rule E2, nested rule N1 --------------------------------------------
# Launcher-failure lines (an interpreter that never started never reads PASS): each
# transcript below is the ONE line a launcher writes when it cannot start the leg's program (shapes of the programs' own messages; the
# paths and names are generic). Read with NO exit status (a post-hoc read): the vocabulary of the engine each is
# judged under has no line of its own for it, so without `_LAUNCH_VOCAB` each would read clean; with it each is a FAIL.
FIX_LAUNCH_PY_CANT_OPEN = """\
python3: can't open file 'port/run_case.py': [Errno 2] No such file or directory
"""
FIX_LAUNCH_PY_DASH_M = """\
/usr/bin/python3: No module named port.run_leg
"""
FIX_LAUNCH_ENV_RSCRIPT = """\
R leg: estimate.R
/usr/bin/env: 'Rscript': No such file or directory
"""
FIX_LAUNCH_BASH_MATLAB = """\
matlab leg: simulations.m (cwd=code/matlab)
bash: matlab: command not found
"""
FIX_LAUNCH_SH_OCTAVE = """\
octave leg: solve.m (cwd=code/matlab)
sh: 1: octave-cli: not found
"""
FIX_LAUNCH_NOHUP_JULIA = """\
julia leg: main.jl (cwd=code/julia)
nohup: failed to run command 'julia': No such file or directory
"""
FIX_LAUNCH_BASH_EXEC_FORMAT = """\
native leg: ./model (cwd=code/fortran)
bash: ./model: cannot execute binary file: Exec format error
"""
FIX_LAUNCH_BASH_PERMISSION = """\
native leg: ./solver (cwd=code/c)
bash: ./solver: Permission denied
"""
FIX_LAUNCH_CMD_NOT_RECOGNIZED = """\
'stata-mp' is not recognized as an internal or external command,
operable program or batch file.
"""
FIX_LAUNCH_WRAPPER_FILENOTFOUND = """\
matlab leg: simulations.m (cwd=code/matlab)
FileNotFoundError: [Errno 2] No such file or directory: 'matlab'
"""
# a Python wrapper's `subprocess` could not execute the engine binary: the OSError line reaches the captured stage log,
# which is judged as a MATLAB leg (the wrapper's --matlab flag), whose own vocabulary has no line for it (the launcher
# list supplies it)
FIX_LAUNCH_STATA_SHELL_CHILD = """\
. do "build_inputs.do"
. shell python3 prepare_inputs.py
sh: 1: python3: not found
. !del temp_inputs.dta
sh: 1: del: not found
. use "Data/analysis", clear
. save "Data/inputs", replace
file Data/inputs.dta saved

end of do-file
"""
# a do-file's `shell` child whose launcher could not start it writes the shell's line into Stata's log and Stata
# never propagates the status (the S2 class seen from the log): the `python3` line is a launcher failure; the `del`
# line two commands later is a Windows shell built-in the graded script invokes for cleanup, absent on Linux -- not engine-
# shaped, so not a launcher failure (the cause names ONE line, log line 3)
FIX_LAUNCH_STATA_WINDOWS_BUILTIN = """\
. do "cleanup_leg.do"
. !del temp_inputs.dta
sh: 1: del: not found
. use "Data/analysis", clear
. erase "Data/temp_panel.dta"

end of do-file
"""
# control: the built-in's `not found` line alone never fails a leg
FIX_MATLAB_CLEAN = """\
matlab leg: simulations.m (cwd=code/matlab)
solving the model on 40 grid points ... converged
wrote output/moments.csv
"""
FIX_C_CLEAN = """\
native leg: ./solver (cwd=code/c)
allocating grid 400 x 400
solver finished: residual below tolerance
"""
# Nested rule N1 (a `_leg` stage driven by python is not a python leg alone; judged as one, its Stata log would go
# unread): a python DRIVER's transcript (the stage log) and the INNER engine log it names. The transcript route: the driver names the log on a
# line (`log=<path>`); the stage-plan route: the stage dict declares `inner_engine` / `inner_log`.
FIX_N1_DRIVER_CLEAN = """\
run_leg: leg main_leg -> stata -b do main_leg.do (cwd=analysis)
run_leg: the engine exited 0; log=%s
run_leg: 2 output(s) listed in the plan are present
"""
FIX_N1_DRIVER_TRACEBACK = """\
run_leg: leg main_leg -> stata -b do main_leg.do (cwd=analysis)
run_leg: the engine exited 0; log=%s
Traceback (most recent call last):
  File "port/run_leg.py", line 88, in <module>
    copy_outputs(plan["outputs"])
KeyError: 'outputs'
"""
FIX_N1_DRIVER_NO_INNER = """\
run_leg: leg figures -> rendering 4 figures from results/estimates.csv
run_leg: wrote results/figure1.pdf results/figure2.pdf results/figure3.pdf results/figure4.pdf
"""
FIX_N1_DRIVER_DECLARED = """\
run_leg: leg main_leg -> launching the engine (cwd=analysis)
run_leg: the engine exited 0
"""
FIX_N1_INNER_STATA_R601 = """\
. do "main_leg.do"
. use "Data/xqpanel", clear
file Data/xqpanel.dta not found
r(601);

end of do-file
r(601);
"""
FIX_N1_INNER_STATA_CLEAN = """\
. do "main_leg.do"
. use "Data/analysis", clear
. regress y x, vce(cluster unit)
. estimates save "results/main_leg", replace
file results/main_leg.ster saved

end of do-file
"""
FIX_N1_INNER_MATLAB_ERROR = """\
Error using load
Unable to find file or directory 'data/moments.mat'.
Error in simulations (line 9)
"""
# --- launcher-line anchoring; the prefix-less / csh / Windows-path / julia-option / R cannot-open launcher
# lines; one reading of a declared inner_log
# anchoring: program output that merely CONTAINS the CPython launcher text is not a launcher line (status 0 -> PASS; a
# pattern opening with a free non-space run before `python` would FAIL both transcripts)
FIX_LAUNCH_PY_TEXT_IN_PROGRAM_OUTPUT = """\
stage tables: reading 3 input files
example(python3: can't open file x)
wrote results/table1.csv results/table2.csv
"""
FIX_LAUNCH_PY_TEXT_IN_ECHOED_PRINT = """\
stage checks: echoing the two guard strings this stage tests for
print("python3: can't open file x")
print("python3: No module named port")
checks done: 2 guard strings echoed
"""
# the prefix-less, csh, Windows-path, julia-option and R cannot-open launcher lines, one transcript per line (read
# with no exit status: FAIL; without its list entry each would be E2, no verdict), and two inside an otherwise complete
# Stata log (a `shell` child's line; status 0)
FIX_LAUNCH_BARE_PYTHON_NOT_FOUND = """\
python leg: port/run_case.py (cwd=code)
python: command not found
"""
FIX_LAUNCH_BARE_RSCRIPT_NOT_FOUND = """\
R leg: estimate.R
Rscript: command not found
"""
FIX_LAUNCH_CSH_MATLAB_NOT_FOUND = """\
matlab leg: simulations.m (cwd=code/matlab)
matlab: Command not found.
"""
FIX_LAUNCH_CMD_PATH_NOT_FOUND = """\
native leg: model.exe (cwd=code/fortran)
The system cannot find the path specified.
"""
FIX_LAUNCH_JULIA_UNKNOWN_OPTION = """\
julia leg: main.jl (cwd=code/julia)
julia: error: unknown option
"""
FIX_LAUNCH_R_ERROR_CANNOT_OPEN = """\
R leg through a python wrapper: estimate.R
Error: cannot open file 'run_estimates': No such file or directory
"""
FIX_LAUNCH_R_FATAL_CANNOT_OPEN_BARE = """\
R leg through a shell wrapper: estimate.R
Fatal error: cannot open file
"""
FIX_LAUNCH_STATA_SHELL_BARE_NOT_FOUND = """\
. do "build_inputs.do"
. shell python prepare_inputs.py
python: command not found
. use "Data/analysis", clear
. save "Data/inputs", replace
file Data/inputs.dta saved

end of do-file
"""
FIX_LAUNCH_STATA_SHELL_CMD_PATH = """\
. do "export_leg.do"
. shell julia export_tables.jl
The system cannot find the path specified.
. use "Data/analysis", clear
. save "Data/export_inputs", replace
file Data/export_inputs.dta saved

end of do-file
"""
# declared inner_log: a DECLARED inner_log is ONE {CASE}-relative reading (like `outputs`); the stage rows below lay two folders out
# -- the case folder and a stage cwd `<name>_cwd/` under it -- through `_grade_fixture`'s `cwd` key (see `_declared_inner_log_stage`)


def _n1_stage(argv_leg, inner_name, inner_text, st=None):
    """kw for a nested (N1) fixture row: judged through grade_stage with a python-driver argv; the inner engine's log
    `inner_name` is written beside the driver transcript by `_fixture_cases`."""
    return {"stage": {"argv": ["python3", "port/run_leg.py", "--leg", argv_leg], "st": dict(st or {}),
                      "files": {inner_name: inner_text}}}


def _declared_inner_log_stage(name, at_case=None, at_cwd=None):
    """kw for a declared-inner_log row: inner_engine=stata + inner_log=`<name>.inner.log` DECLARED; the stage cwd is the
    subfolder `<name>_cwd` of the case folder; `at_case` / `at_cwd` are the inner-log texts placed at the case folder
    and in the stage cwd (None = no file there)."""
    files = {}
    if at_case is not None:
        files["%s.inner.log" % name] = at_case
    if at_cwd is not None:
        files["%s_cwd/%s.inner.log" % (name, name)] = at_cwd
    return {"stage": {"argv": ["python3", "port/run_leg.py", "--leg", "main_leg"],
                      "st": {"inner_engine": "stata", "inner_log": "%s.inner.log" % name},
                      "cwd": "%s_cwd" % name, "files": files}}


# --- type/list mitigation and the two KNOWN LIMITATIONS -----------------------------------------

FIX_TYPE_BLOCK_R601_MITIGATED = """\
. do "type_demo.do"
. type "readme_snippet.txt"
NOTE: the sample error-code strings below are verbatim file content, not Stata output.
r(601);
end of note
. display "type block done"
type block done

end of do-file
"""
# mitigation target: `type` writes a text file's bytes into the log verbatim; the file's content
# happens to contain a line starting `r(601);`. That line is inside the type block (between the
# `. type ...` echo and the next command echo) and must be excluded from the anchored-r() check.

FIX_TYPE_BLOCK_THEN_REAL_ERROR = """\
. do "type_demo2.do"
. type "readme_snippet.txt"
NOTE: the sample error-code strings below are verbatim file content, not Stata output.
r(601);
end of note
. use "Data/missing_dataset", clear
file Data/missing_dataset.dta not found
r(111);

end of do-file
r(111);
"""
# the type block's own r(601) is excluded (as above), but a REAL anchored error on the very next
# command (outside the block) must still FAIL -- the mitigation must not blind the log check to
# genuine errors that happen to follow a type/list block.

FIX_KNOWNLIMIT_DISPLAY_FILEREAD_R601 = """\
. do "display_fileread.do"
. file open fh using "readme_snippet.txt", read text
. file read fh line
. display "`line'"
r(601);
. file close fh

end of do-file
"""
# KNOWN LIMITATION, unmitigated: the same verbatim content reaches the log through `file read` +
# `display` instead of `type`/`list`. R_VERBATIM_ECHO recognizes type/list command echoes only,
# so this line is read as a genuine anchored r(601) -- a false FAIL. The fixture pins that
# verdict (see KNOWN LIMITATIONS in the module docstring).

FIX_KNOWNLIMIT_DISPLAY_ENDOFDO_CRASH = """\
. do "crash_demo.do"
. use "Data/analysis", clear
. display "end of do-file"
end of do-file
"""
# KNOWN LIMITATION, unmitigated: the do-file's own `display "end of do-file"` is immediately
# followed by Stata dying with no further output logged. The completion check cannot tell this
# printed string apart from Stata's real footer -- a false PASS. The fixture pins that verdict.

KNOWN_LIMITATION_FIXTURES = {
    "KNOWNLIMIT_display_fileread_r601",
    "KNOWNLIMIT_display_endofdo_crash",
}


def _fixture_cases(fdir):
    """(name, engine, text|None, shell_status, kwargs, expected, note). Runtime fixtures use a
    synthetic launch window: launched_at = now - runtime, finished_at = now."""
    now = time.time()
    out_missing = os.path.join(fdir, "absent_output.csv")
    if os.path.exists(out_missing):
        os.remove(out_missing)
    # the self-closed L6 fixture (`L6_run_only_pass`) carries its parent do-file beside the log:
    # the NO-EOD-SELF-CLOSED class is confirmed from that do-file's last command (`log close`)
    run_only_do = os.path.join(fdir, "L6_run_only_pass.do")
    with open(run_only_do, "w", encoding="utf-8") as f:
        f.write(FIX_STATA_RUN_ONLY_DOFILE)
    # the nested (N1) fixtures carry the inner engine's log beside the driver transcript (`<name>.inner.log`);
    # a `stage` row names it and `_grade_fixture` writes it before the stage is judged
    n1 = {
        "N1_driver_clean_inner_stata_r601_fail": ("N1_driver_clean_inner_stata_r601_fail.inner.log", FIX_N1_INNER_STATA_R601),
        "N1_driver_clean_inner_stata_clean_pass": ("N1_driver_clean_inner_stata_clean_pass.inner.log", FIX_N1_INNER_STATA_CLEAN),
        "N1_driver_traceback_inner_clean_fail": ("N1_driver_traceback_inner_clean_fail.inner.log", FIX_N1_INNER_STATA_CLEAN),
        "N1_declared_inner_stata_r601_fail": ("N1_declared_inner_stata_r601_fail.inner.log", FIX_N1_INNER_STATA_R601),
        "N1_declared_inner_matlab_error_fail": ("N1_declared_inner_matlab_error_fail.inner.log", FIX_N1_INNER_MATLAB_ERROR),
    }
    for _nm, (_inner, _txt) in n1.items():
        with open(os.path.join(fdir, _inner), "w", encoding="utf-8") as f:
            f.write(_txt)
    # the declared-inner_log rows lay TWO folders out when judged (`_grade_fixture`, key `cwd`):
    # the case folder (this directory) and the stage cwd `<name>_cwd/` below it. The case-folder copy is committed as
    # `<name>.inner.log`; the stage cwd's copy is committed flat, for the record, as `<name>.stage_cwd.inner.log`
    declared_inner_rows = {
        "N1_declared_inner_log_case_relative_r601_fail": (FIX_N1_INNER_STATA_R601, FIX_N1_INNER_STATA_CLEAN),
        "N1_declared_inner_log_case_relative_clean_pass": (FIX_N1_INNER_STATA_CLEAN, None),
        "N1_declared_inner_log_absent_at_case_refused_fail": (None, FIX_N1_INNER_STATA_CLEAN),
    }
    for _nm, (_at_case, _at_cwd) in declared_inner_rows.items():
        for _suffix, _txt in ((".inner.log", _at_case), (".stage_cwd.inner.log", _at_cwd)):
            if _txt is not None:
                with open(os.path.join(fdir, _nm + _suffix), "w", encoding="utf-8") as f:
                    f.write(_txt)
    return [
        # --- the four false-verdict shapes (S1-S4) -------------------------------------------------
        ("S1_figure_leg_r601_exit0", "stata", FIX_S1_FIGURE_LEG_R601, 0, {}, "FAIL",
         "fixture S1: a Stata leg that dies on an anchored r(601) with exit code 0 (the shape an exit-code runner books PASS) -> FAIL"),
        ("S1b_table_leg_r199_exit0", "stata", FIX_S1B_TABLE_LEG_R199, 0, {}, "FAIL",
         "fixture S1b (second leg): an unrecognized command, anchored r(199), exit 0"),
        ("S2_early_completion_runtime_floor", "stata", FIX_S2_EARLY_COMPLETION, 0,
         {"launched_at": now - 18 * 60, "finished_at": now, "est_min": 1560}, "FAIL",
         "fixture S2: an early \"completion\" -- a clean-looking master log after a run far shorter than its estimate -> L4 runtime sanity"),
        ("S2b_missing_output", "stata", FIX_S2_EARLY_COMPLETION, 0,
         {"launched_at": now - 18 * 60, "finished_at": now, "outputs": [out_missing]}, "FAIL",
         "fixture S2b (outputs leg): the products of the chain were never written -> L5"),
        ("S3_installer_abort_rc0", "stata", FIX_S3_RC0_DEATH, 0,
         {"launched_at": now - 3, "finished_at": now, "est_min": 24480}, "FAIL",
         "fixture S3: a master that dies seconds after launch with exit 0 after its installer aborts (r(199)), far short of its estimate -> L2 + L4"),
        ("S4a_sentinel_echoed_comment_is_clean", "stata", FIX_SENTINEL_ECHOED_COMMENT_CLEAN, 0,
         {"sentinels": SENTINEL_FIXTURE}, "PASS",
         "fixture S4a, direction 2: a per-leg sentinel's text only on echoed `. *` comment lines -> no false FAIL"),
        ("S4b_sentinel_engine_output_fail", "stata", FIX_SENTINEL_ENGINE_OUTPUT_FAIL, 0,
         {"sentinels": SENTINEL_FIXTURE}, "FAIL",
         "fixture S4b, direction 1: an engine-output line starts with the per-leg sentinel's text (its echo and `> ` continuation do not fire) -> FAIL (L3)"),
        # --- the opt-out and the core contract cases (L1, L2, L4, E1) -------------------------
        ("optout_grade_by_exit_flips_S1", "stata", FIX_S1_FIGURE_LEG_R601, 0, {"grade_by_exit": True}, "PASS",
         "--grade-by-exit opt-out: exit 0 = PASS again (the log check's verdict is reported as advisory)"),
        ("clean_exit0", "stata", FIX_CLEAN, 0, {}, "PASS", "clean run"),
        ("clean_log_exit1_strict", "stata", FIX_CLEAN, 1, {}, "FAIL", "E1 strict: nonzero exit fails a clean log"),
        ("clean_log_exit1_ignore", "stata", FIX_CLEAN, 1, {"exit_policy": "ignore"}, "PASS",
         "E1 ignore: nonzero exit recorded as advisory only"),
        ("missing_log", "stata", None, 0, {}, "FAIL", "L1: absent log is failure, not success"),
        ("truncated_no_footer", "stata", FIX_CLEAN.replace("\nend of do-file\n", ""), 0, {}, "FAIL",
         "L2: no `end of do-file` at the tail (killed run)"),
        ("short_estimate_exempt", "stata", FIX_CLEAN, 0,
         {"launched_at": now - 5, "finished_at": now, "est_min": 10}, "PASS",
         "L4 exemption: estimates under the floor (60 min) are not sanity-checked"),
        ("matlab_error_lines", "matlab", FIX_MATLAB_ERR, 0, {}, "FAIL", "MATLAB grammar: Error using / Error in"),
        ("r_execution_halted", "r", FIX_R_ERR, 0, {}, "FAIL", "R grammar: Error in / Execution halted"),
        ("generic_exit0", "generic", None, 0, {}, "UNGRADED",
         "generic leg, no log, exit 0: no verdict -- exit 0 alone is not a verdict"),
        ("generic_exit2", "generic", None, 2, {}, "FAIL", "generic leg, no log, exit 2: FAIL (E1: rc != 0 and no log-based override)"),
        ("generic_empty_log_exit0", "generic", "", 0, {}, "UNGRADED",
         "generic leg L1: an existing-but-empty log is exempt just like a missing log -> no verdict"),
        # --- the generic routes -------------------------------------------------------------
        ("generic_clean_log_exit0_UNGRADED", "generic", FIX_GENERIC_CLEAN, 0, {}, "UNGRADED",
         "generic leg with a clean log and exit 0: no vocabulary, no end_marker -> no verdict, never PASS"),
        ("generic_end_marker_pass", "generic", FIX_GENERIC_WITH_MARKER, 0, {"end_marker": r"^STAGE-COMPLETE\b"}, "PASS",
         "the supported generic route: an end_marker the log satisfies is completion evidence -> PASS"),
        ("generic_end_marker_absent_fail", "generic", FIX_GENERIC_CLEAN, 0, {"end_marker": r"^STAGE-COMPLETE\b"}, "FAIL",
         "an end_marker was promised and the log does not carry it -> FAIL (killed or truncated run)"),
        ("generic_lastresort_killed_fail", "generic", FIX_GENERIC_KILLED, 0, {}, "FAIL",
         "last-resort grammar: an OOM `Killed` line fails a generic leg whatever the exit code"),
        ("generic_lastresort_traceback_fail", "generic", FIX_GENERIC_TRACEBACK, 0, {}, "FAIL",
         "last-resort grammar: a Python traceback in an undeclared leg's log is a FAIL"),
        ("generic_optout_exit0_pass", "generic", FIX_GENERIC_CLEAN, 0, {"grade_by_exit": True}, "PASS",
         "the explicit opt-out is the only way exit 0 alone passes a generic leg"),
        # --- the anchored end marker, the xtrace echo, the opt-out with no exit status ----------
        ("generic_xtrace_echo_marker_fail", "generic", FIX_GENERIC_XTRACE_ECHO_ONLY, 0, {"end_marker": "STAGE-COMPLETE"}, "FAIL",
         "a marker inside a `set -x` trace line (`+ echo STAGE-COMPLETE`) is a command echo, not completion evidence -> FAIL"),
        ("generic_marker_midline_fail", "generic", FIX_GENERIC_MARKER_MIDLINE, 0, {"end_marker": "STAGE-COMPLETE"}, "FAIL",
         "the end_marker is anchored at the line start like a sentinel; a marker quoted mid-line is not evidence -> FAIL"),
        ("generic_xtrace_then_real_marker_pass", "generic", FIX_GENERIC_XTRACE_THEN_MARKER, 0, {"end_marker": "STAGE-COMPLETE"}, "PASS",
         "the traced `echo` is skipped and the marker line it printed is the evidence -> PASS"),
        ("optout_no_exit_status_UNGRADED", "python", FIX_PY_CLEAN, None, {"grade_by_exit": True}, "UNGRADED",
         "--grade-by-exit with no exit status at all has nothing to judge by -> no verdict, not FAIL"),
        # --- rule L6 (Stata), no executed statement --------------------------------------------
        ("stata_no_executed_statement_fail", "stata", FIX_STATA_NO_EXECUTED_STATEMENT, 0, {}, "FAIL",
         "L6: opener + footer and zero echoed statements -> FAIL: a leg that executed nothing verified nothing"),
        ("stata_comments_only_no_statement_fail", "stata", FIX_STATA_COMMENTS_ONLY, 0, {}, "FAIL",
         "L6: echoed comment lines and a blank echo are not statements -> zero executed -> FAIL"),
        ("stata_error_before_first_statement_fail", "stata", FIX_STATA_ERROR_BEFORE_FIRST_STATEMENT, 0, {}, "FAIL",
         "an anchored r(601) before any statement (the do-file itself was not found) is an L2 FAIL reported as anchored r(601), never as L6"),
        ("L6_run_only_pass", "stata", FIX_STATA_RUN_ONLY_STATEMENT, 0, {"dofile": run_only_do}, "PASS",
         "L6: a self-closed log whose only echo is `. run child` + the child's output: `run` is an executed statement, never the opener -> statements=1, PASS"),
        ("stata_blank_echo_before_opener_fail", "stata", FIX_STATA_BLANK_ECHO_BEFORE_OPENER, 0, {}, "FAIL",
         "L6: a blank `.` echo before `. do FILE` does not consume opener recognition -> the `. do` line is the opener, statements=0, FAIL"),
        # --- the rc check, both directions ---------------------------------------------------
        ("rc_nonzero_ignore_no_completion_fail", "python", FIX_PY_CLEAN, 1, {"exit_policy": "ignore"}, "FAIL",
         "E1(a): rc 1 + exit_policy=ignore + clean log WITHOUT completion evidence -> FAIL (no log-based override)"),
        ("rc_nonzero_ignore_with_marker_pass", "python", FIX_PY_CLEAN + "PORT-DONE\n", 1,
         {"exit_policy": "ignore", "end_marker": r"^PORT-DONE$"}, "PASS",
         "E1(a): rc 1 + exit_policy=ignore + clean log WITH the end_marker -> PASS (a log-based override)"),
        ("rc_nonzero_strict_with_marker_fail", "python", FIX_PY_CLEAN + "PORT-DONE\n", 1,
         {"end_marker": r"^PORT-DONE$"}, "FAIL",
         "E1(a): under the default strict policy rc 1 still fails a clean, complete log"),
        ("rc_zero_error_log_fail", "python", FIX_PY_TRACEBACK, 0, {}, "FAIL",
         "E1(b): rc 0 never passes a log with an error line"),
        # --- whitespace-only log, byte-order mark --------------------------------------------
        ("python_whitespace_only_log_fail", "python", "\n\n   \n", 0, {}, "FAIL",
         "L1: a whitespace-only transcript is as empty as a 0-byte one -> L1 FAIL, not PASS"),
        ("python_bom_first_line_fail", "python", "﻿Killed\n", 0, {}, "FAIL",
         "a byte-order mark on line 1 does not hide a line-anchored pattern"),
        # --- per-engine vocabulary, clean and error per engine -------------------------------
        ("julia_clean", "julia", FIX_JULIA_CLEAN, 0, {}, "PASS", "Julia: clean log"),
        ("julia_loaderror_fail", "julia", FIX_JULIA_LOADERROR, 0, {}, "FAIL", "Julia: ERROR: LoadError + Stacktrace"),
        ("julia_methoderror_tail_fail", "julia", FIX_JULIA_METHODERROR_TAIL, 0, {}, "FAIL",
         "Julia: a bare exception-class line + Stacktrace without the ERROR: header still fails"),
        ("julia_prompt_echo_clean", "julia", FIX_JULIA_PROMPT_ECHO_CLEAN, 0, {}, "PASS",
         "Julia: `julia> ` prompt lines are echoes; quoted error words there do not fire"),
        ("python_clean", "python", FIX_PY_CLEAN, 0, {}, "PASS", "Python: clean log"),
        ("python_traceback_fail", "python", FIX_PY_TRACEBACK, 0, {}, "FAIL", "Python: Traceback + ModuleNotFoundError"),
        ("python_terminal_line_only_fail", "python", FIX_PY_TERMINAL_LINE_ONLY, 0, {}, "FAIL",
         "Python: a forwarded terminal `<Name>Error:` line without its Traceback header still fails"),
        ("python_error_word_midline_clean", "python", FIX_PY_ERROR_WORD_MIDLINE_CLEAN, 0, {}, "PASS",
         "Python: `standard error:` / `Error rate:` are program text, not an exception class line"),
        ("r_clean", "r", FIX_R_CLEAN, 0, {}, "PASS", "R: clean log"),
        ("r_error_colon_fail", "r", FIX_R_ERROR_COLON, 0, {}, "FAIL", "R: `Error: object not found` + Execution halted"),
        ("r_batch_echo_clean", "r", FIX_R_BATCH_ECHO_CLEAN, 0, {}, "PASS",
         "R: `> `-prefixed R CMD BATCH echoes never fire even when they quote `Error in`"),
        ("r_error_rate_clean", "r", FIX_R_ERROR_RATE_CLEAN, 0, {}, "PASS",
         "R: a printed `Error rate: 0.05` is not an engine error (the R grammar has no unanchored `Error...:` clause)"),
        ("octave_clean", "octave", FIX_OCTAVE_CLEAN, 0, {}, "PASS", "Octave: warnings are not errors"),
        ("octave_undefined_fail", "octave", FIX_OCTAVE_UNDEFINED, 0, {}, "FAIL", "Octave: error: 'x' undefined + called from"),
        ("octave_x11_notice_clean", "octave", FIX_OCTAVE_X11_NOTICE_CLEAN, 0, {}, "PASS",
         "Octave: the headless start-up notices (`octave: X11 DISPLAY ...`, `octave: disabling GUI features`) are not errors"),
        ("matlab_legacy_qqq_fail", "matlab", FIX_MATLAB_LEGACY_QQQ, 0, {}, "FAIL", "MATLAB: pre-R2012 `??? Undefined function` prefix"),
        ("matlab_prompt_echo_clean", "matlab", FIX_MATLAB_PROMPT_ECHO_CLEAN, 0, {}, "PASS",
         "MATLAB: `>> ` prompt lines are echoes; quoted error words there do not fire"),
        ("fortran_clean_stop0", "fortran", FIX_FORTRAN_CLEAN, 0, {}, "PASS", "Fortran: `STOP 0` is normal termination"),
        ("fortran_forrtl_fail", "fortran", FIX_FORTRAN_FORRTL, 0, {}, "FAIL", "Fortran: forrtl: severe (24)"),
        ("fortran_stop_message_fail", "fortran", FIX_FORTRAN_STOP_MESSAGE, 0, {}, "FAIL", "Fortran: `STOP <message>` is an abnormal stop"),
        ("c_segfault_fail", "c", FIX_C_SEGFAULT, 0, {}, "FAIL", "C: Segmentation fault (core dumped)"),
        ("c_assert_fail", "c", FIX_C_ASSERT, 0, {}, "FAIL", "C: Assertion failed + Aborted"),
        # --- L4 PASS side (a legitimately faster rerun can still fail L4 by design; see the docstring) --
        ("L4_pass_above_floor_and_frac", "stata", FIX_CLEAN, 0,
         {"launched_at": now - 600, "finished_at": now, "est_min": 120}, "PASS",
         "L4 PASS side: est_min 120 min clears the 60-min floor; runtime 600 s clears 0.05*120*60=360 s -> PASS"),
        # --- type/list mitigation -------------------------------------------------------------
        ("TYPE_BLOCK_false_r601_mitigated", "stata", FIX_TYPE_BLOCK_R601_MITIGATED, 0, {}, "PASS",
         "mitigation: a `type`d file's verbatim content containing an r(601)-shaped line is excluded from the anchored-r() check"),
        ("TYPE_BLOCK_then_real_error", "stata", FIX_TYPE_BLOCK_THEN_REAL_ERROR, 0, {}, "FAIL",
         "mitigation is scoped: a REAL anchored error right after the type block still FAILs"),
        # --- KNOWN LIMITATIONS, pinned --------------------------
        ("KNOWNLIMIT_display_fileread_r601", "stata", FIX_KNOWNLIMIT_DISPLAY_FILEREAD_R601, 0, {}, "FAIL",
         "KNOWN LIMITATION (unmitigated route): `file read` + `display` of the same verbatim content reads FAIL though nothing failed"),
        ("KNOWNLIMIT_display_endofdo_crash", "stata", FIX_KNOWNLIMIT_DISPLAY_ENDOFDO_CRASH, 0, {}, "PASS",
         "KNOWN LIMITATION (unmitigated): `display \"end of do-file\"` right before Stata dies reads PASS"),
        # --- launcher-failure lines are L2 error lines under EVERY engine (no exit status supplied) -------------------
        ("launch_python_cant_open_file_fail", "python", FIX_LAUNCH_PY_CANT_OPEN, None, {}, "FAIL",
         "L2 launcher line: the interpreter could not open the runner file; no Traceback, no exit status -> FAIL"),
        ("launch_python_cant_open_file_exit2_fail", "python", FIX_LAUNCH_PY_CANT_OPEN, 2, {}, "FAIL",
         "control: the same line with its exit status 2 -> FAIL (E1 and L2)"),
        ("launch_python_dash_m_no_module_fail", "python", FIX_LAUNCH_PY_DASH_M, None, {}, "FAIL",
         "L2 launcher line: `python3 -m`, no such module -> FAIL"),
        ("launch_env_no_interpreter_r_fail", "r", FIX_LAUNCH_ENV_RSCRIPT, None, {}, "FAIL",
         "L2 launcher line under r: `/usr/bin/env`: no such interpreter -> FAIL"),
        ("launch_bash_command_not_found_matlab_fail", "matlab", FIX_LAUNCH_BASH_MATLAB, None, {}, "FAIL",
         "L2 launcher line under matlab: `bash: matlab: command not found` -> FAIL"),
        ("launch_sh_not_found_octave_fail", "octave", FIX_LAUNCH_SH_OCTAVE, None, {}, "FAIL",
         "L2 launcher line under octave: dash's `sh: 1: octave-cli: not found` -> FAIL"),
        ("launch_nohup_no_command_julia_fail", "julia", FIX_LAUNCH_NOHUP_JULIA, None, {}, "FAIL",
         "L2 launcher line under julia: `nohup: failed to run command` -> FAIL"),
        ("launch_bash_exec_format_fortran_fail", "fortran", FIX_LAUNCH_BASH_EXEC_FORMAT, None, {}, "FAIL",
         "L2 launcher line under fortran: `cannot execute binary file: Exec format error` -> FAIL"),
        ("launch_bash_permission_denied_c_fail", "c", FIX_LAUNCH_BASH_PERMISSION, None, {}, "FAIL",
         "L2 launcher line under c: `bash: ./solver: Permission denied` -> FAIL"),
        ("launch_cmd_not_recognized_generic_fail", "generic", FIX_LAUNCH_CMD_NOT_RECOGNIZED, None, {}, "FAIL",
         "L2 launcher line under generic: the Windows shell's `is not recognized as an internal or external command` -> FAIL rather than no verdict"),
        ("launch_wrapper_filenotfound_matlab_fail", "matlab", FIX_LAUNCH_WRAPPER_FILENOTFOUND, None, {}, "FAIL",
         "L2 launcher line under matlab: a Python wrapper's `FileNotFoundError: [Errno 2]` on the engine binary -> FAIL"),
        ("launch_stata_shell_child_not_found_fail", "stata", FIX_LAUNCH_STATA_SHELL_CHILD, 0, {}, "FAIL",
         "L2 launcher line in a Stata log: a `shell` child's `sh: 1: python3: not found` (status never propagated) -> FAIL; the `del` built-in line is not counted"),
        ("launch_stata_windows_builtin_clean", "stata", FIX_LAUNCH_STATA_WINDOWS_BUILTIN, 0, {}, "PASS",
         "control: a Windows shell built-in absent on Linux (`sh: 1: del: not found`) is not engine-shaped -> no launcher failure, PASS"),
        # --- rule E2 -- no exit status + no completion evidence = no verdict (UNGRADED), never PASS ------------------
        ("E2_python_clean_no_status_UNGRADED", "python", FIX_PY_CLEAN, None, {}, "UNGRADED",
         "E2: a clean python transcript read with no exit status and no end_marker proves no completion -> no verdict, never PASS"),
        ("E2_r_clean_no_status_UNGRADED", "r", FIX_R_CLEAN, None, {}, "UNGRADED", "E2 under r -> no verdict"),
        ("E2_matlab_clean_no_status_UNGRADED", "matlab", FIX_MATLAB_CLEAN, None, {}, "UNGRADED", "E2 under matlab -> no verdict"),
        ("E2_octave_clean_no_status_UNGRADED", "octave", FIX_OCTAVE_CLEAN, None, {}, "UNGRADED", "E2 under octave -> no verdict"),
        ("E2_julia_clean_no_status_UNGRADED", "julia", FIX_JULIA_CLEAN, None, {}, "UNGRADED", "E2 under julia -> no verdict"),
        ("E2_fortran_clean_no_status_UNGRADED", "fortran", FIX_FORTRAN_CLEAN, None, {}, "UNGRADED",
         "E2 under fortran -> no verdict (`STOP 0` is not a footer the log check reads)"),
        ("E2_c_clean_no_status_UNGRADED", "c", FIX_C_CLEAN, None, {}, "UNGRADED", "E2 under c -> no verdict"),
        ("E2_stata_footer_no_status_pass", "stata", FIX_CLEAN, None, {}, "PASS",
         "control: the Stata completion footer IS the evidence -> PASS with no exit status (completion evidence present: E2 does not apply)"),
        ("E2_python_marker_no_status_pass", "python", FIX_PY_CLEAN + "PORT-DONE\n", None, {"end_marker": r"^PORT-DONE$"}, "PASS",
         "control: an end_marker the log satisfies is completion evidence -> PASS with no exit status (E2 does not apply)"),
        ("E2_generic_marker_no_status_pass", "generic", FIX_GENERIC_WITH_MARKER, None, {"end_marker": r"^STAGE-COMPLETE\b"}, "PASS",
         "control: the generic route with its marker and no exit status -> PASS (E2 does not apply)"),
        # --- rule N1 -- a python driver stage that names an inner engine is judged on BOTH logs --------------------
        ("N1_driver_clean_inner_stata_r601_fail", "python", FIX_N1_DRIVER_CLEAN % "N1_driver_clean_inner_stata_r601_fail.inner.log", 0,
         _n1_stage("main_leg", "N1_driver_clean_inner_stata_r601_fail.inner.log", FIX_N1_INNER_STATA_R601), "FAIL",
         "N1, transcript route: a clean python driver transcript naming its Stata log (`log=<path>`); the inner log dies on r(601) -> FAIL (the driver transcript alone would PASS)"),
        ("N1_driver_clean_inner_stata_clean_pass", "python", FIX_N1_DRIVER_CLEAN % "N1_driver_clean_inner_stata_clean_pass.inner.log", 0,
         _n1_stage("main_leg", "N1_driver_clean_inner_stata_clean_pass.inner.log", FIX_N1_INNER_STATA_CLEAN), "PASS",
         "N1 mirror: clean driver + clean inner Stata log (footer, 3 statements) -> PASS"),
        ("N1_driver_traceback_inner_clean_fail", "python", FIX_N1_DRIVER_TRACEBACK % "N1_driver_traceback_inner_clean_fail.inner.log", 0,
         _n1_stage("main_leg", "N1_driver_traceback_inner_clean_fail.inner.log", FIX_N1_INNER_STATA_CLEAN), "FAIL",
         "N1: the driver raised after the engine returned (Traceback) while the inner log is clean -> FAIL (driver_verdict FAIL)"),
        ("N1_driver_no_inner_named_python_only_pass", "python", FIX_N1_DRIVER_NO_INNER, 0,
         {"stage": {"argv": ["python3", "port/run_leg.py", "--leg", "figures"], "st": {}, "files": {}}}, "PASS",
         "N1 scope: a python driver that names no inner log and carries no opener is judged as a plain python leg"),
        ("N1_declared_inner_stata_r601_fail", "python", FIX_N1_DRIVER_DECLARED, 0,
         _n1_stage("main_leg", "N1_declared_inner_stata_r601_fail.inner.log", FIX_N1_INNER_STATA_R601,
                   {"inner_engine": "stata", "inner_log": "N1_declared_inner_stata_r601_fail.inner.log"}), "FAIL",
         "N1, stage-plan route: the stage dict declares inner_engine=stata + inner_log; the inner log dies on r(601) -> FAIL (the driver transcript alone is clean)"),
        ("N1_declared_inner_matlab_error_fail", "python", FIX_N1_DRIVER_DECLARED, 0,
         _n1_stage("simulations", "N1_declared_inner_matlab_error_fail.inner.log", FIX_N1_INNER_MATLAB_ERROR,
                   {"inner_engine": "matlab", "inner_log": "N1_declared_inner_matlab_error_fail.inner.log"}), "FAIL",
         "N1, stage-plan route, a non-Stata inner engine: inner_engine=matlab, the log carries `Error using` -> FAIL"),
        # --- launcher-line anchoring: program output carrying the launcher TEXT is not a launcher line ----------------
        ("launch_python_text_in_program_output_clean", "python", FIX_LAUNCH_PY_TEXT_IN_PROGRAM_OUTPUT, 0, {}, "PASS",
         "anchoring: a program line that merely contains `python3: can't open file` (`example(...)`) is not a launcher line; status 0 -> PASS"),
        ("launch_python_text_in_echoed_print_clean", "python", FIX_LAUNCH_PY_TEXT_IN_ECHOED_PRINT, 0, {}, "PASS",
         "anchoring: echoed `print(...)` lines carrying the can't-open-file and the no-module texts are not launcher lines; status 0 -> PASS"),
        # --- the prefix-less, csh, Windows-path, julia-option and R cannot-open launcher lines, each under an engine
        # whose own vocabulary has no line for it
        ("launch_bare_python_command_not_found_fail", "python", FIX_LAUNCH_BARE_PYTHON_NOT_FOUND, None, {}, "FAIL",
         "launcher line: `python: command not found` with no shell prefix (bash through a command_not_found_handle) -> FAIL rather than no verdict"),
        ("launch_bare_rscript_command_not_found_r_fail", "r", FIX_LAUNCH_BARE_RSCRIPT_NOT_FOUND, None, {}, "FAIL",
         "launcher line: `Rscript: command not found`, no shell prefix, under r -> FAIL rather than no verdict"),
        ("launch_csh_matlab_command_not_found_fail", "matlab", FIX_LAUNCH_CSH_MATLAB_NOT_FOUND, None, {}, "FAIL",
         "launcher line: csh / tcsh `matlab: Command not found.` under matlab -> FAIL rather than no verdict"),
        ("launch_cmd_path_not_found_fortran_fail", "fortran", FIX_LAUNCH_CMD_PATH_NOT_FOUND, None, {}, "FAIL",
         "launcher line: the Windows shell's `The system cannot find the path specified.` under fortran -> FAIL rather than no verdict"),
        ("launch_julia_unknown_option_fail", "julia", FIX_LAUNCH_JULIA_UNKNOWN_OPTION, None, {}, "FAIL",
         "launcher line: `julia: error: unknown option` (the script never ran; no `ERROR:` prefix, so julia's own vocabulary has no line for it) -> FAIL"),
        ("launch_r_error_cannot_open_file_python_fail", "python", FIX_LAUNCH_R_ERROR_CANNOT_OPEN, None, {}, "FAIL",
         "launcher line: R's `Error: cannot open file '<script>'` under a non-R engine (python) -> FAIL (a launcher line under every engine, not only r)"),
        ("launch_r_fatal_cannot_open_file_bare_matlab_fail", "matlab", FIX_LAUNCH_R_FATAL_CANNOT_OPEN_BARE, None, {}, "FAIL",
         "launcher line: the bare `Fatal error: cannot open file` under a non-R engine (matlab) -> FAIL (no quoted script name is needed after it)"),
        ("launch_stata_shell_child_bare_not_found_fail", "stata", FIX_LAUNCH_STATA_SHELL_BARE_NOT_FOUND, 0, {}, "FAIL",
         "launcher line in a Stata log: a `shell` child's prefix-less `python: command not found` inside an otherwise complete log, status 0 -> FAIL, not PASS"),
        ("launch_stata_shell_child_cmd_path_fail", "stata", FIX_LAUNCH_STATA_SHELL_CMD_PATH, 0, {}, "FAIL",
         "launcher line in a Stata log: the Windows shell's `The system cannot find the path specified.` after a `shell` line, complete log, status 0 -> FAIL, not PASS"),
        # --- a declared inner_log is ONE {CASE}-relative reading; it resolves or the leg is refused ---------------------
        ("N1_declared_inner_log_case_relative_r601_fail", "python", FIX_N1_DRIVER_DECLARED, 0,
         _declared_inner_log_stage("N1_declared_inner_log_case_relative_r601_fail", at_case=FIX_N1_INNER_STATA_R601, at_cwd=FIX_N1_INNER_STATA_CLEAN), "FAIL",
         "declared inner_log: an r(601) log at the case folder and a clean same-named log in the stage cwd: the one {CASE}-relative reading is the r(601) log -> FAIL (the stage cwd's clean copy is never read)"),
        ("N1_declared_inner_log_case_relative_clean_pass", "python", FIX_N1_DRIVER_DECLARED, 0,
         _declared_inner_log_stage("N1_declared_inner_log_case_relative_clean_pass", at_case=FIX_N1_INNER_STATA_CLEAN), "PASS",
         "control: the declared log present at the case folder and clean, the stage cwd a different folder -> PASS"),
        ("N1_declared_inner_log_absent_at_case_refused_fail", "python", FIX_N1_DRIVER_DECLARED, 0,
         _declared_inner_log_stage("N1_declared_inner_log_absent_at_case_refused_fail", at_cwd=FIX_N1_INNER_STATA_CLEAN), "FAIL",
         "declared inner_log: the declared log absent at its one {CASE}-relative reading (a clean copy sits in the stage cwd only) -> REFUSED: FAIL, cause `N1 REFUSED: ...` (the stage cwd's copy is never read)"),
    ]


def _grade_fixture(workdir, name, engine, log_path, shell, kw):
    """grade() for a plain fixture row; grade_stage() for a `stage` row (N1): kw["stage"] = {"argv": [...],
    "st": {...}, "files": {relative name: text}[, "cwd": relative folder]} -- the row's own `.log` is the driver
    transcript (the stage log), `files` are written under `workdir` (the inner engine's log; a name with a folder
    part is placed in that subfolder) and the stage is judged with `workdir` as the case folder, `workdir/<cwd>`
    (default `workdir` itself) as the stage's cwd, the exit status as the stage's rc and no launch time."""
    kw = dict(kw)
    stage = kw.pop("stage", None)
    if stage is None:
        return grade(engine, log_path, shell_status=shell, name=name, **kw)
    for rel, text in (stage.get("files") or {}).items():
        dst = os.path.join(workdir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8") as f:
            f.write(text)
    st = dict(stage.get("st") or {})
    st.setdefault("name", name)
    stage_cwd = os.path.join(workdir, stage["cwd"]) if stage.get("cwd") else workdir
    os.makedirs(stage_cwd, exist_ok=True)
    _ok, _cause, v = grade_stage(st, shell, log_path, None, list(stage["argv"]), workdir, cwd=stage_cwd,
                                 print_line=False, **kw)
    return v


def _strip_prefix(o, prefix):
    """Copy of a verdict with `prefix` removed from every string (fixture files carry no absolute path)."""
    if isinstance(o, str):
        return o.replace(prefix, "")
    if isinstance(o, list):
        return [_strip_prefix(x, prefix) for x in o]
    if isinstance(o, tuple):
        return tuple(_strip_prefix(x, prefix) for x in o)
    if isinstance(o, dict):
        return {k: _strip_prefix(x, prefix) for k, x in o.items()}
    return o


# Fields on a `grade()` verdict dict that vary run-to-run (or with the tool version or text) rather
# than with the fixture's own content; left out of the `*.verdict.json` fixtures `--update-fixtures`
# writes, and excluded when comparing a freshly regenerated verdict against a committed fixture, so a
# passing selftest never needs to touch the fixture.
# `grader_sha256` is pinned at test time instead (RULE_record_grader_sha256_every_engine).
_VERDICT_RUNTIME_FIELDS = ("launched_at", "finished_at", "grader", "grader_sha256")


def _verdict_fixture_diff(regenerated, committed_path):
    """None if `regenerated` matches the committed fixture at `committed_path` (per-run fields
    excluded from both sides); otherwise a short human-readable description of the mismatch."""
    if not os.path.isfile(committed_path):
        return "no committed fixture at %s (run with a --fixtures-dir that has one, or add it)" % committed_path
    with open(committed_path, "r", encoding="utf-8") as f:
        try:
            committed = json.load(f)
        except json.JSONDecodeError as e:
            return "committed fixture is not valid JSON: %s" % e
    # Round-trip through JSON first: `regenerated` is still a live Python dict (tuples etc.) while
    # `committed` came back from json.load (lists only) -- compare like-for-like.
    regenerated = json.loads(json.dumps(regenerated, default=str))
    a = {k: v for k, v in regenerated.items() if k not in _VERDICT_RUNTIME_FIELDS}
    b = {k: v for k, v in committed.items() if k not in _VERDICT_RUNTIME_FIELDS}
    if a == b:
        return None
    keys = sorted(set(a) | set(b))
    diffs = ["%s: regenerated=%r committed=%r" % (k, a.get(k), b.get(k)) for k in keys if a.get(k) != b.get(k)]
    return "; ".join(diffs)


def _rule_checks(workdir):
    """RULE checks: the Stata log lookup (the do-file's own name, `<stem>.log`; no derived name is
    predicted) and the verdict digest, exercised in a tempdir (no fixture file, so the committed
    fixture set is untouched). Returns a list of (name, ok, detail)."""
    out = []
    got = stata_batch_log_basenames("sample.build.step1.do")
    out.append(("RULE_batch_log_name_full_stem", got == ["sample.build.step1.log"],
                "stata_batch_log_basenames('sample.build.step1.do') -> %r" % (got,)))
    got = stata_batch_log_basenames("table1")
    out.append(("RULE_batch_log_name_plain_stem", got == ["table1.log"],
                "stata_batch_log_basenames('table1') -> %r" % (got,)))
    # a do-file whose name holds periods: only its own name is looked up -- a `sample.log` beside it is
    # not the leg's log and is never read (no truncated name is predicted), so the leg fails L1
    d = os.path.join(workdir, "rule_dotted")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "sample.build.step1.do"), "w", encoding="utf-8") as f:
        f.write('clear all\nimport delimited "in.csv"\nexport delimited "out.csv", replace\n')
    with open(os.path.join(d, "sample.log"), "w", encoding="utf-8") as f:
        f.write(FIX_CLEAN.replace('. do "table1.do"', '. do "sample.build.step1.do"'))
    log, cands = find_engine_log("stata", "sample.build.step1", None, None,
                                 os.path.join(d, "sample.build.step1.do"), d, None, None, stage_cwd=d)
    ok = log is None and bool(cands) and all(os.path.basename(c) == "sample.build.step1.log" for c in cands)
    out.append(("RULE_no_derived_log_name_is_predicted", ok,
                "find_engine_log(sample.build.step1.do, only sample.log present) -> %r; candidate basenames: %s"
                % (log, ", ".join(sorted({os.path.basename(c) for c in cands})))))
    _ok, _cause, v = grade_stage({"name": "sample.build.step1"}, 0, None, None,
                                 ["stata", "-b", "do", "sample.build.step1.do"], d, cwd=d, print_line=False)
    out.append(("RULE_leg_without_its_own_log_fails_L1",
                v["verdict"] == "FAIL" and any(r.startswith("L1:") for r in v["reasons"]),
                "grade_stage(sample.build.step1.do, only sample.log present) -> %s (%s)"
                % (v["verdict"], "; ".join(v["reasons"])[:80])))
    # the do-file beside a log is `<log stem>.do` and nothing else: absent, nothing is guessed
    g = _guess_dofile_beside_log(os.path.join(d, "sample.log"))
    with open(os.path.join(d, "sample.do"), "w", encoding="utf-8") as f:
        f.write('use "Data/analysis", clear\n')
    g2 = _guess_dofile_beside_log(os.path.join(d, "sample.log"))
    out.append(("RULE_guess_dofile_beside_log_is_the_exact_stem",
                g is None and g2 is not None and os.path.basename(g2) == "sample.do",
                "_guess_dofile_beside_log(sample.log): beside sample.build.step1.do only -> %r; with sample.do -> %r"
                % (g, os.path.basename(g2) if g2 else None)))
    # the full-stem name resolves for a do-file whose name holds a period
    d2 = os.path.join(workdir, "rule_fullstem")
    os.makedirs(d2, exist_ok=True)
    with open(os.path.join(d2, "a.b.log"), "w", encoding="utf-8") as f:
        f.write(FIX_CLEAN)
    log2, _ = find_engine_log("stata", "a.b", None, None, os.path.join(d2, "a.b.do"), d2, None, None, stage_cwd=d2)
    out.append(("RULE_full_stem_log_still_resolves", log2 is not None and os.path.basename(log2) == "a.b.log",
                "find_engine_log('a.b', only a.b.log present) -> %r" % (log2,)))
    # --- two basenames (the do-file's and the leg name's) -- candidate order beats mtime ------------
    # do-file build_step.do, leg name `tables`: the do-file's clean build_step.log beside a NEWER,
    # unrelated tables.log that carries r(601): the do-file's log comes first and is the one read
    now = time.time()
    d3 = os.path.join(workdir, "rule_two_basenames")
    os.makedirs(os.path.join(d3, "logs", "run_all", "stata"), exist_ok=True)
    dof3 = os.path.join(d3, "build_step.do")
    with open(dof3, "w", encoding="utf-8") as f:
        f.write('use "Data/analysis", clear\nexport delimited "out.csv", replace\n')
    first, second = os.path.join(d3, "build_step.log"), os.path.join(d3, "tables.log")
    with open(first, "w", encoding="utf-8") as f:
        f.write(FIX_CLEAN.replace('. do "table1.do"', '. do "build_step.do"'))
    with open(second, "w", encoding="utf-8") as f:
        f.write(FIX_S1_FIGURE_LEG_R601)
    os.utime(first, (now - 120, now - 120))
    os.utime(second, (now - 10, now - 10))          # the unrelated leg-name log is the NEWER file
    log3, cands3 = find_engine_log("stata", "tables", None, None, dof3, d3, None, now - 300, stage_cwd=d3)
    out.append(("RULE_candidate_order_beats_mtime", log3 is not None and os.path.basename(log3) == "build_step.log",
                "both basenames present, the leg-name log newer -> %r (candidates: %s)"
                % (os.path.basename(log3) if log3 else None,
                   ", ".join(dict.fromkeys(os.path.basename(c) for c in cands3)))))
    _ok, _cause, v3 = grade_stage({"name": "tables"}, 0, None, now - 300, ["stata", "-b", "do", "build_step.do"],
                                  d3, cwd=d3, print_line=False)
    out.append(("RULE_grade_stage_reads_the_dofile_named_log", v3["verdict"] == "PASS" and v3["log"] == log3,
                "grade_stage(build_step.do, a newer unrelated tables.log beside it) -> %s on %s"
                % (v3["verdict"], os.path.basename(v3["log"] or "-"))))
    # mtime decides only WITHIN one basename: a second `build_step.log` in another candidate directory
    # (the runner's logs/run_all/stata copy), newer and carrying the error, wins over the older copy
    copy = os.path.join(d3, "logs", "run_all", "stata", "build_step.log")
    with open(copy, "w", encoding="utf-8") as f:
        f.write(FIX_S1_FIGURE_LEG_R601)
    os.utime(copy, (now - 5, now - 5))
    log4, _ = find_engine_log("stata", "tables", None, None, dof3, d3, None, now - 300, stage_cwd=d3)
    out.append(("RULE_mtime_decides_within_one_basename", log4 is not None and os.path.normpath(log4) == os.path.normpath(copy),
                "two build_step.log copies, the newer in logs/run_all/stata -> %r"
                % (os.path.relpath(log4, d3) if log4 else None)))
    os.remove(copy)
    # a STALE first candidate (older than the launch) yields to a fresh second one: the engine did
    # not write build_step.log this run, so the fresh leg-name log is the only evidence
    os.utime(first, (now - 900, now - 900))
    log5, _ = find_engine_log("stata", "tables", None, None, dof3, d3, None, now - 300, stage_cwd=d3)
    out.append(("RULE_stale_first_candidate_yields_to_fresh_second",
                log5 is not None and os.path.basename(log5) == "tables.log",
                "build_step.log predates the launch, tables.log is fresh -> %r"
                % (os.path.basename(log5) if log5 else None)))
    # the runner's own t0 may be a datetime: find_engine_log must coerce it like grade() does
    # (an uncoerced datetime would raise TypeError in the freshness filter on a Stata leg)
    import datetime as _dt
    t0_dt = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(seconds=300)
    os.utime(first, (now - 120, now - 120))
    try:
        _ok, _cause, v6 = grade_stage({"name": "build_step"}, 0, None, t0_dt, ["stata", "-b", "do", "build_step.do"],
                                      d3, cwd=d3, print_line=False)
        ok6, detail6 = v6["verdict"] == "PASS", "grade_stage(datetime t0) -> %s" % v6["verdict"]
    except Exception as e:  # pragma: no cover - the assertion is that this does not happen
        ok6, detail6 = False, "grade_stage(datetime t0) raised %s: %s" % (type(e).__name__, e)
    out.append(("RULE_datetime_t0_reaches_find_engine_log", ok6, detail6))
    # the digest rule: every verdict
    # names the tool TEXT that produced it -- `grader_sha256` on the verdict record and
    # `grader_sha256=<hex>` on the LEG-VERDICT line, for EVERY engine, equal to the sha256 of
    # this file's bytes hashed here at test time (never a stored constant); the runner's
    # documented parser regex matches the line.
    with open(os.path.abspath(__file__), "rb") as f:
        want7 = hashlib.sha256(f.read()).hexdigest()
    runner_re = re.compile(r"^LEG-VERDICT: (PASS|FAIL|UNGRADED) .*?rcode=(\S+) .*?cause=(.*)$")
    bad7 = []
    for eng in ENGINES:
        p7 = os.path.join(workdir, "record_%s.log" % eng)
        with open(p7, "w", encoding="utf-8") as f:
            f.write("sample log: one clean output line of a %s leg\n" % eng)
        v7 = grade(eng, p7, shell_status=0, name="record_" + eng)
        line7 = verdict_line(v7)
        on_record = v7.get("grader_sha256") == want7
        on_line = ("grader_sha256=%s " % want7) in line7 and runner_re.match(line7) is not None
        if not (on_record and on_line):
            bad7.append("%s: record %s, line %s" % (eng, "ok" if on_record else "missing", "ok" if on_line else "missing"))
    out.append(("RULE_record_grader_sha256_every_engine", not bad7,
                "grade() on %d engines: grader_sha256 == sha256(%s bytes) = %s.. on the verdict record and the "
                "LEG-VERDICT line%s" % (len(ENGINES), os.path.basename(os.path.abspath(__file__)), want7[:16],
                                        "" if not bad7 else " -- " + "; ".join(bad7))))
    # the load-time binding: the digest names the text the
    # interpreter LOADED, not whatever sits at the path later. Import a copy of this file as a
    # module, REPLACE the copy on disk, judge one log with the imported module: the verdict's
    # digest must equal the sha256 of the bytes that were imported (hashed here from the copy
    # before the replacement) and not the replacement's -- red against a tool that hashes its
    # file lazily on the first grade() call.
    import importlib.util as _ilu
    d8 = os.path.join(workdir, "rule_record_loadtime")
    shutil.rmtree(d8, ignore_errors=True)
    os.makedirs(d8)
    copy8 = os.path.join(d8, "log_grader_loaded_copy.py")
    shutil.copyfile(os.path.abspath(__file__), copy8)
    with open(copy8, "rb") as f:
        loaded8 = hashlib.sha256(f.read()).hexdigest()
    spec8 = _ilu.spec_from_file_location("log_grader_loaded_copy_rule8", copy8)
    got8, replaced8 = None, None
    try:
        mod8 = _ilu.module_from_spec(spec8)
        spec8.loader.exec_module(mod8)
        with open(copy8, "ab") as f:
            f.write(b"\n# replaced on disk after the import: no verdict record may name these bytes\n")
        with open(copy8, "rb") as f:
            replaced8 = hashlib.sha256(f.read()).hexdigest()
        p8 = os.path.join(d8, "record_after_replace.log")
        with open(p8, "w", encoding="utf-8") as f:
            f.write("sample log: judged after the tool's file was replaced on disk\n")
        v8 = mod8.grade("generic", p8, shell_status=0, name="record_after_replace")
        got8 = v8.get("grader_sha256")
        ok8 = got8 == loaded8 and got8 != replaced8 and ("grader_sha256=%s " % loaded8) in mod8.verdict_line(v8)
        which8 = "the loaded text" if ok8 else ("the REPLACED file" if got8 == replaced8 else "neither")
        detail8 = ("import a copy (sha256 %s..), replace it on disk (sha256 %s..), grade(): the verdict record names "
                   "%s.. = %s" % (loaded8[:16], (replaced8 or "-")[:16], (got8 or "-")[:16], which8))
    except Exception as e:  # pragma: no cover - the assertion is that this does not happen
        ok8, detail8 = False, "import/replace/verdict of the copy raised %s: %s" % (type(e).__name__, e)
    finally:
        sys.modules.pop(spec8.name, None)
    out.append(("RULE_record_digest_bound_at_module_load", ok8, detail8))
    # the digest rule on the launcher-line, E2 and nested paths: a launcher-line FAIL, an E2 no-verdict read and a
    # nested (N1) stage all carry grader_sha256 == sha256(this file) at record level and on the LEG-VERDICT line
    d9 = os.path.join(workdir, "rule_record_launcher_e2_nested")
    os.makedirs(d9, exist_ok=True)
    p9a, p9b, p9c, p9i = (os.path.join(d9, n) for n in ("launch.log", "e2.log", "n1_driver.log", "n1_inner.log"))
    with open(p9a, "w", encoding="utf-8") as f:
        f.write(FIX_LAUNCH_PY_CANT_OPEN)
    with open(p9b, "w", encoding="utf-8") as f:
        f.write(FIX_PY_CLEAN)
    with open(p9c, "w", encoding="utf-8") as f:
        f.write(FIX_N1_DRIVER_DECLARED)
    with open(p9i, "w", encoding="utf-8") as f:
        f.write(FIX_N1_INNER_STATA_CLEAN)
    v9 = [grade("python", p9a, shell_status=None, name="record_launch"), grade("python", p9b, shell_status=None, name="record_e2"),
          grade_stage({"name": "record_n1", "inner_engine": "stata", "inner_log": "n1_inner.log"}, 0, p9c, None,
                      ["python3", "port/run_leg.py", "--leg", "main_leg"], d9, cwd=d9, print_line=False)[2]]
    bad9 = ["%s: record %s, line %s" % (v.get("name"), v.get("grader_sha256", "-")[:12], "ok" if ("grader_sha256=%s " % want7) in verdict_line(v) else "missing")
            for v in v9 if not (v.get("grader_sha256") == want7 and ("grader_sha256=%s " % want7) in verdict_line(v)
                                and runner_re.match(verdict_line(v)))]
    out.append(("RULE_record_grader_sha256_launcher_e2_nested", not bad9,
                "launcher-line / E2 / nested verdicts (%s): grader_sha256 == sha256(this file), record-level + line-level, "
                "runner regex matches%s" % ("/".join(v["verdict"] for v in v9), "" if not bad9 else " -- " + "; ".join(bad9))))
    return out


def _default_fixtures_dir():
    """The committed fixtures directory: `<here>/log_grader_selftest/fixtures` next to this
    script (returned whether or not it exists; `--update-fixtures` creates it). Resolved from this
    file's location, never from the caller's cwd, so there is one canonical fixtures directory
    per tree."""
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "log_grader_selftest", "fixtures")


def cmd_selftest(args):
    # The committed fixtures directory is read-only here: a passing selftest must never modify a
    # tracked file. Fresh `.log` / `.verdict.json` fixtures are written into a tempdir instead and
    # the regenerated verdicts are diffed against the committed ones (per-run fields excluded).
    fdir = os.path.abspath(args.fixtures_dir)
    workdir = tempfile.mkdtemp(prefix="log_grader_selftest_")
    try:
        cases = _fixture_cases(workdir)
        failures = 0
        rule_fail = 0
        for name, ok, detail in _rule_checks(workdir):
            rule_fail += (not ok)
            print("%-40s %-8s %5s %-8s %-8s %s   # %s" % (name, "rule", "-", "ok", "ok" if ok else "FAIL",
                                                         "ok" if ok else "ASSERTION FAILED", detail))
        known_limitations = 0
        fixture_drift = []
        print("log_grader selftest %s -- regenerating fixtures under %s (compared against the "
              "committed fixtures under %s, which are left untouched)" % (__version__, workdir, fdir))
        print("%-40s %-8s %5s %-8s %-8s result" % ("case", "engine", "exit", "expected", "got"))
        for name, engine, text, shell, kw, expected, note in cases:
            log_path = os.path.join(workdir, name + ".log")
            if text is None:
                if os.path.exists(log_path):
                    os.remove(log_path)
            else:
                with open(log_path, "w", encoding="utf-8") as f:
                    f.write(text)
            v = _grade_fixture(workdir, name, engine, log_path, shell, kw)
            ok = v["verdict"] == expected
            failures += (not ok)
            is_known_limit = name in KNOWN_LIMITATION_FIXTURES
            known_limitations += is_known_limit
            # KNOWNLIMIT_* fixtures pin a verdict that is WRONG by design (see KNOWN LIMITATIONS in the module
            # docstring): report them distinctly so "ok" never reads as "this behavior is correct".
            if is_known_limit:
                result = "KNOWNLIMIT-PINNED (wrong verdict, by design)" if ok else "ASSERTION FAILED (limitation fixture drifted)"
            else:
                result = "ok" if ok else "ASSERTION FAILED"
            print("%-40s %-8s %5s %-8s %-8s %s   # %s" % (name, engine, "-" if shell is None else shell, expected,
                                                         v["verdict"], result, note))
            for r in v["reasons"]:
                print("    reason: %s" % r)
            for a in v["advisory"]:
                print("    advisory: %s" % a)
            # fixture verdicts are committed with paths relative to the fixtures dir, never absolute,
            # and without the per-run fields (_VERDICT_RUNTIME_FIELDS)
            regenerated = _strip_prefix(v, workdir + os.sep)
            with open(os.path.join(workdir, name + ".verdict.json"), "w", encoding="utf-8") as f:
                json.dump({k: x for k, x in regenerated.items() if k not in _VERDICT_RUNTIME_FIELDS},
                          f, indent=2, default=str)
                f.write("\n")
            diff = _verdict_fixture_diff(regenerated, os.path.join(fdir, name + ".verdict.json"))
            if diff:
                fixture_drift.append((name, diff))
        n_rules = len(_rule_checks(workdir))
        vocab_fail = 0
        for name, ok, detail in _vocab_checks():
            vocab_fail += (not ok)
            print("%-40s %-8s %5s %-8s %-8s %s   # %s" % (name, "vocab", "-", "ok", "ok" if ok else "FAIL",
                                                         "ok" if ok else "ASSERTION FAILED", detail))
        n_vocab = len(_vocab_checks())
        print("selftest: %d/%d assertions passed (%d known-limitation, pinned); RULE checks %d/%d passed; "
              "VOCAB checks %d/%d passed"
              % (len(cases) - failures, len(cases), known_limitations, n_rules - rule_fail, n_rules,
                 n_vocab - vocab_fail, n_vocab))
        if fixture_drift:
            print("selftest: %d committed fixture(s) drifted from the regenerated verdict "
                  "(run-time fields excluded):" % len(fixture_drift))
            for name, diff in fixture_drift:
                print("    %s: %s" % (name, diff))
        if getattr(args, "update_fixtures", False):
            # the explicit, deliberate action after a grammar change: the committed
            # fixtures become the regenerated ones (the diff is the record of what flipped)
            os.makedirs(fdir, exist_ok=True)
            stale = [n for n in os.listdir(fdir) if n.endswith((".log", ".verdict.json"))
                     and not any(n.startswith(c[0] + ".") for c in cases)]
            for n in stale:
                os.remove(os.path.join(fdir, n))
            n_copied = 0
            for name, _e, text, _s, _k, _x, _n in cases:
                for suffix in (".log", ".verdict.json"):
                    src = os.path.join(workdir, name + suffix)
                    dst = os.path.join(fdir, name + suffix)
                    if os.path.isfile(src):
                        shutil.copyfile(src, dst)
                        n_copied += 1
                    elif os.path.isfile(dst):
                        os.remove(dst)   # a fixture whose log is deliberately absent keeps no stale .log
            print("selftest: --update-fixtures wrote %d file(s) into %s (%d stale removed); rerun selftest to confirm"
                  % (n_copied, fdir, len(stale)))
            fixture_drift = []
        if failures or fixture_drift or rule_fail or vocab_fail:
            print("selftest: FAIL")
            return 1
        print("selftest: PASS")
        return 0
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def _vocab_checks():
    """VOCAB checks: the per-engine vocabulary table is well-formed and every engine in
    ENGINES resolves to a grammar; the last resort is a subset of the union (nothing fires under
    `generic` that would not fire under some declared engine). Returns [(name, ok, detail)]."""
    out = []
    missing = [e for e in ENGINES if e != "stata" and e not in GRAMMAR]
    out.append(("VOCAB_every_engine_has_a_grammar", not missing, "missing: %r" % (missing,) if missing else "all engines resolve"))
    anchored = all(rx.pattern.startswith("^") for vocab in GRAMMAR.values() for rx, _ in vocab)
    out.append(("VOCAB_every_pattern_is_line_anchored", anchored, "every regex starts with ^"))
    labelled = all(isinstance(lab, str) and lab for vocab in GRAMMAR.values() for _, lab in vocab)
    out.append(("VOCAB_every_pattern_is_labelled", labelled, "every (regex, label) pair carries a label"))
    # a sample line per last-resort pattern must fire under generic AND under at least one engine
    probes = ["r(601);", "Traceback (most recent call last):", "KeyError: 'x'", "ERROR: LoadError: boom",
              "Stacktrace:", "Error using readmatrix (line 1)", "Error in library(x) : nope", "error: 'f' undefined",
              "Undefined function 'f'", "Execution halted", "forrtl: severe (24): eof", "Fortran runtime error: x",
              "ERROR STOP 2", "Segmentation fault (core dumped)", "Bus error", "Floating point exception",
              "Out of memory.", "MemoryError", "Aborted (core dumped)", "Killed", "*** glibc detected *** x"]
    bad = []
    for p in probes:
        under_generic = any(rx.match(p) for rx, _ in _LAST_RESORT_VOCAB)
        under_engine = any(rx.match(p) for e, vocab in GRAMMAR.items() if e != "generic" for rx, _ in vocab)
        if not (under_generic and (under_engine or p.startswith("r("))):
            bad.append(p)
    out.append(("VOCAB_last_resort_probes_fire", not bad, "probes not caught: %r" % (bad,) if bad else "%d/%d probes fire" % (len(probes), len(probes))))
    # lines a program prints on purpose must NOT fire under any engine
    benign = ["standard error: 0.031", "Error rate: 0.05", "warning: shadowed function", "STOP 0", "  STOP 0",
              "no errors found", "Errors: 0", "julia> ERROR: echoed", ">> Error using echoed", "> Error in echoed",
              ". display \"r(601);\" echoed", "octave: X11 DISPLAY environment variable not set",
              "octave: disabling GUI features", "Killed 3 outliers", "Aborted 2 draws (retrying)",
              "+ echo Killed", "++ grep Traceback log.txt"]   # shell xtrace lines are echoes for a generic leg
    fired = []
    for e, vocab in GRAMMAR.items():
        for b in benign:
            if _echoed(e, b):
                continue
            if any(rx.match(b) for rx, _ in vocab):
                fired.append((e, b))
    # the echo-prefixed probes are engine-specific: only count a hit when that engine treats the
    # line as engine output (the loop above skips echoed lines per engine)
    out.append(("VOCAB_benign_lines_do_not_fire", not fired, "fired: %r" % (fired,) if fired else "%d benign lines clean under every grammar" % len(benign)))
    # a launcher that could not start the program writes one of these lines; each must fire under EVERY
    # engine's grammar (the failure is the launcher's, not the engine's)
    launch_probes = ["python3: can't open file 'port/run_case.py': [Errno 2] No such file or directory",
                     "/usr/bin/python3: No module named port.run_leg", "/usr/bin/env: 'python3': No such file or directory",
                     "env: Rscript: Permission denied", "bash: stata-mp: command not found", "bash: line 3: julia: command not found",
                     "./run.sh: line 12: Rscript: command not found", "zsh: command not found: matlab", "sh: 1: octave-cli: not found",
                     "/bin/sh: 1: ./model: Permission denied", "bash: ./run_stage.sh: Permission denied",
                     "bash: ./model: cannot execute binary file: Exec format error", "bash: code/run.sh: No such file or directory",
                     "nohup: failed to run command 'julia': No such file or directory", "timeout: failed to run command './solver': Permission denied",
                     "xargs: Rscript: No such file or directory", "'stata-mp' is not recognized as an internal or external command,",
                     "julia : The term 'julia' is not recognized as the name of a cmdlet", "Fatal error: cannot open file 'run_estimates': No such file or directory",
                     "ERROR: SystemError: opening file \"main.jl\": No such file or directory",
                     "FileNotFoundError: [Errno 2] No such file or directory: 'matlab'", "PermissionError: [Errno 13] Permission denied: './model'"]
    missed = [(e, p) for e, vocab in GRAMMAR.items() for p in launch_probes if not any(rx.match(p) for rx, _ in vocab)]
    out.append(("VOCAB_launcher_lines_fire_under_every_engine", not missed,
                "not caught: %r" % (missed[:6],) if missed else "%d launcher lines x %d grammars fire" % (len(launch_probes), len(GRAMMAR))))
    # ... and a shell built-in or file utility the graded script invokes (a Windows `del` on Linux, an `rm` of a file that is
    # not there, a locale warning) is not a launcher failure of the leg: none fires under any grammar
    shell_benign = ["sh: 1: del: not found", "/bin/sh: 1: copy: not found", "bash: md: command not found", "sh: 1: pause: not found",
                    "rm: cannot remove 'old.log': No such file or directory", "cp: cannot stat 'zz_scratch_copy': No such file or directory",
                    "ls: cannot access 'zz_scratch_dir': No such file or directory", "mkdir: cannot create directory 'out': File exists",
                    "bash: warning: setlocale: LC_ALL: cannot change locale (en_US.UTF-8)", "which: no matlab in (/usr/bin)",
                    "note: bash: foo: command not found was printed by an earlier step"]
    fired2 = [(e, b) for e, vocab in GRAMMAR.items() for b in shell_benign if not _echoed(e, b) and any(rx.match(b) for rx, _ in vocab)]
    out.append(("VOCAB_shell_builtins_and_file_utilities_do_not_fire", not fired2,
                "fired: %r" % (fired2[:6],) if fired2 else "%d benign shell lines clean under every grammar" % len(shell_benign)))
    # the prefix-less, csh, Windows-path, julia-option and R cannot-open launcher lines fire under EVERY grammar AND
    # inside an otherwise complete Stata log (grade_stata_text reads the same list on non-echoed lines) ...
    launcher_lines3 = ["python: command not found", "Rscript: command not found", "/usr/local/bin/python3.11: command not found",
                  "matlab: Command not found.", "The system cannot find the path specified.", "julia: error: unknown option",
                  "ERROR: unknown option `--startup-file=no`", "Error: cannot open file 'run_estimates': No such file or directory",
                  "Fatal error: cannot open file", "Fatal error: cannot open file 'run_estimates': No such file or directory"]
    missed3 = [(e, p) for e, vocab in GRAMMAR.items() for p in launcher_lines3 if not any(rx.match(p) for rx, _ in vocab)]
    d3 = tempfile.mkdtemp(prefix="log_grader_vocab_")
    stata_clean3 = []
    try:
        for k, p in enumerate(launcher_lines3):
            lp = os.path.join(d3, "v%d.log" % k)
            with open(lp, "w", encoding="utf-8") as f:
                f.write('. do "leg.do"\n. shell run_child\n%s\n. use "Data/analysis", clear\n. save "Data/out", replace\n'
                        '\nend of do-file\n' % p)
            g3 = grade_stata_text(lp)
            if not (g3["verdict"] == "FAIL" and g3["rcode"] == "launcher-line"):
                stata_clean3.append(p)
    finally:
        shutil.rmtree(d3, ignore_errors=True)
    out.append(("VOCAB_prefixless_launcher_lines_fire_under_every_grammar_and_in_a_stata_log", not missed3 and not stata_clean3,
                "not caught: %r; clean inside a Stata log: %r" % (missed3[:6], stata_clean3[:6]) if (missed3 or stata_clean3)
                else "%d lines x %d grammars fire, and each FAILs a complete Stata log" % (len(launcher_lines3), len(GRAMMAR))))
    # ... and program output that merely CONTAINS a launcher text -- a call-like line, an echoed print(...), a
    # note quoting it -- fires under no grammar (the first word is not the printing program's)
    clean3 = ["example(python3: can't open file x)", 'print("python3: can\'t open file x")', 'print("python3: No module named port")',
              'print("julia : The term \'julia\' is not recognized as the name of a cmdlet")',
              'print("./run.sh: line 3: Rscript: command not found")', "note(run.sh: line 3: Rscript: command not found",
              "log(matlab: Command not found.)", "which: no matlab in (/usr/bin)", "seen earlier: python: command not found",
              "checked: The system cannot find the path specified. was not printed", "stderr had: Fatal error: cannot open file"]
    fired3 = [(e, b) for e, vocab in GRAMMAR.items() for b in clean3 if not _echoed(e, b) and any(rx.match(b) for rx, _ in vocab)]
    out.append(("VOCAB_program_output_carrying_launcher_text_is_clean", not fired3,
                "fired: %r" % (fired3[:6],) if fired3 else "%d program lines carrying a launcher text clean under every grammar" % len(clean3)))
    # the module docstring states where the file is loaded from as one fact and nothing more: the case
    # runner's (env LOG_GRADER, else port/log_grader.py beside the runner); no search order is added to it.
    # This check reads the docstring only: it reads no other file.
    doc = " ".join((__doc__ or "").split())
    states_runner = ("loads the file env `LOG_GRADER` names, else `port/log_grader.py` beside the runner" in doc)
    no_chain = "loads the first of these it finds" not in doc and "then this repository's `tools/log_grader.py`" not in doc
    out.append(("DOC_loader_sentence_is_the_runner_rule", states_runner and no_chain,
                "runner rule stated: %s; no search-order chain: %s"
                % (states_runner, no_chain)))
    return out


def cmd_grammar(args):
    """Print the per-engine error vocabulary as compiled (the table a reviewer diffs against a log)."""
    engines = [args.engine] if args.engine else [e for e in ENGINES if e != "stata"]
    print("log_grader %s -- per-engine error vocabulary (re.match at the start of a non-echoed line)" % __version__)
    for e in engines:
        if e == "stata":
            print("stata: anchored `^r(NNN);` / wrapped `r(NNN);$` on non-echoed lines; completion = `end of do-file` "
                  "footer or the self-closed class; type/list blocks excluded; L6: zero echoed statements after "
                  "the opener = FAIL; the launcher-failure lines below on non-echoed lines (see grade_stata_text)")
            for rx, lab in _LAUNCH_VOCAB:
                print("    %-45s %s" % (lab[:45], rx.pattern))
            continue
        print("%s%s:" % (e, " (last-resort grammar; clean = no verdict (UNGRADED), never PASS)" if e == "generic" else ""))
        for rx, lab in GRAMMAR[e]:
            print("    %-45s %s" % (lab, rx.pattern))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("grade", help="judge an existing log from its content (+ optional exit status, window, outputs)")
    _common(g)
    r = sub.add_parser("run", help="spawn a launcher, then judge its log")
    _common(r)
    r.add_argument("command", nargs=argparse.REMAINDER, help="launcher argv after --")
    s = sub.add_parser("selftest", help="regenerate the synthetic fixtures in a tempdir and assert the verdicts")
    # Resolved from this script's location, not the caller's cwd (see _default_fixtures_dir)
    s.add_argument("--fixtures-dir", default=_default_fixtures_dir())
    s.add_argument("--update-fixtures", action="store_true",
                   help="explicit, deliberate action after a grammar change: copy the regenerated fixtures over the committed ones")
    gr = sub.add_parser("grammar", help="print the per-engine error vocabulary as compiled")
    gr.add_argument("--engine", choices=ENGINES, default=None)
    args = ap.parse_args()
    if args.cmd == "grade":
        sys.exit(cmd_grade(args))
    if args.cmd == "run":
        if args.command and args.command[0] == "--":
            args.command = args.command[1:]
        if not args.command:
            sys.exit("ERROR: run mode needs a launcher command after --")
        sys.exit(cmd_run(args))
    if args.cmd == "grammar":
        sys.exit(cmd_grammar(args))
    sys.exit(cmd_selftest(args))


if __name__ == "__main__":
    main()
