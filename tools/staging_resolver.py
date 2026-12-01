#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""staging_resolver.py -- resolve a deposit's data roots from the code's OWN use/load targets, not
from the archive's top level, and propose the case-side staging that makes the shipped code run.

A deposit's master script declares a data root -- a Stata `global
datapath "..."`, an R `root <- "..."`, a MATLAB `direc = '...'` -- and every other script reads its
inputs relative to that root (`cd "$datapath"` then `use panel`). When the port stages the root at
the archive's top level, or at the literal the authors shipped, and the files the code actually
opens live one directory deeper (or elsewhere in the tree), the chain dies at its first `use`.
The root has to be derived from the references
themselves: for every `use`/`load`/`read.csv` target the code names, find the archive directories
under which that target exists, and take the root that satisfies the references. The tool
reads scripts and directory listings only.

WHAT IT SCANS (per engine; every reference carries file:line evidence)
=====================================================================
  stata    use / use ... using / merge|append|joinby|cross ... using / insheet|infile|infix using /
           import delimited|excel|sas|spss|dbase [using] / do|run|include / cd / save|saveold /
           export delimited|excel / outsheet using / log using / graph export / adopath ++|+ /
           sysdir set / copy / confirm file, plus `global NAME "path"` / `local NAME "path"` with
           `$NAME` / `${NAME}` / `NAME' expansion (chained definitions expand recursively),
           `#delimit ;`, `///` continuations, comments, and foreach/forvalues macro enumeration
           (a `use "data_`i'.dta"` inside `forvalues i = 1/3` becomes three references).
  r        read.csv/read.table/read.delim/read_csv/read_tsv/read_delim/fread/read_dta/read_sav/
           read_sas/read.dta/read.dta13/read_excel/read.xlsx/readRDS/load/readLines/scan/
           read_feather/read_parquet/source/sys.source/setwd/dir.create + write.csv/saveRDS/save/
           write_dta/ggsave/pdf/png/sink; roots from `name <- "..."` / `name = "..."` and the
           path builders file.path() / paste0() / paste(sep=) / here() / sprintf() / glue();
           `here()` and `dirname(rstudioapi ... $path)` / `sys.frame(1)$ofile` resolve to the
           script's own directory.
  python   pandas.read_* / open / np.load|loadtxt|genfromtxt|fromfile / json.load(open(...)) /
           pickle.load / xr.open_dataset / os.chdir / sys.path.append; path builders os.path.join,
           pathlib `/`, `+`, f-strings, `%` and .format(); roots from `NAME = "..."`; `__file__`
           resolves to the script's own directory. The `ast` module is used when the file parses
           (Python 3); a line-based fallback reads Python 2 code, recorded as a `scan-degraded`
           gap (the line scanner can prove a reference unresolved, never clear the script).
  matlab   load / csvread / dlmread / xlsread / readtable / readmatrix / importdata / textread /
           imread / fopen / addpath / genpath / cd / run / exist(...,'file') + save / csvwrite /
           dlmwrite / xlswrite / writetable / saveas / print; both call form (`load('f')`) and
           command form (`load f`); path builders fullfile(), strcat(), [a 'b'], sprintf();
           `pwd` and `fileparts(mfilename('fullpath'))` resolve to cwd / the script's directory.
  julia    CSV.read / CSV.File / readdlm / load / JLD2.load / open / readlines / include / cd /
           XLSX.readxlsx + CSV.write / writedlm / save / savefig; joinpath(), `*`, "$a/b" and
           "$(a)/b" interpolation; `@__DIR__` resolves to the script's directory.
  fortran  open(unit=.., file='...') with status/action deciding input vs output; include 'f'.
  c        fopen("f", mode) (mode decides input vs output); ifstream/ofstream; #include "f".

WHAT IT RESOLVES
================
  Every reference is expanded (variables substituted from the definitions in scope, the cwd
  tracked through `cd`/setwd/chdir, `do`/source/include/run chains followed from each entry
  script in execution order) and looked up in the archive index:
    resolved            the expanded path exists under archive/
    resolved-case       exists up to letter case (a rename / symlink is proposed)
    resolved-ext        exists with the engine's implied extension added or a different one
    misrooted           does not exist where the code says, but the same relative tail exists
                        under another archive directory (the ROOT OFFSET class; a root proposal)
    produced            not shipped, but some scanned script writes a file of that name
    dynamic             the path still carries an unknown variable / a wildcard; the fixed part
                        matched zero archive members (matched patterns count as resolved)
    external            a URL, a device, or an absolute path outside the archive with no tail
                        match (true non-public data, not a staging defect)
    unresolved          none of the above
  For each ROOT VARIABLE (a global/local/name the references hang on, plus each entry script's
  implicit cwd) the tool computes the archive directory that satisfies the most references under
  it -- the PROPOSED root -- and compares it with the DECLARED root (the literal the authors
  shipped, after placeholder detection: `...`, `<path>`, `PATH_TO`, `/path/to`, an absent
  definition). `offset` is set when the two differ: `short` when the proposed root lies below
  the declared one, `long` when above, `elsewhere` otherwise, `undeclared` when the code never
  defines the variable. References that resolve only outside the proposed root become
  per-file symlink proposals; case / extension mismatches become rename proposals; output
  directories the code writes into but the archive does not ship become mkdir proposals.

INTERFACE
=========
  staging_resolver.py <case_dir> [--archive DIR] [--scripts DIR] [--index FILE] [--json OUT]
                      [--tsv OUT] [--max-depth N] [--engines a,b] [--quiet]
      resolve and print the plan (and write it with --json / --tsv)
  staging_resolver.py <case_dir> --check [...]
      exit 0 only when every script was read to the end AND every input reference resolves
      (including via proposals); 2 = inputs not staged (archive/ absent, or the list of every
      unresolved / dynamic-unmatched reference on stdout -- the entrypoint's inputs-not-staged
      status); 1 = the scan is incomplete (a SCAN-GAP line per cause: a script over
      MAX_SCRIPT_BYTES, no script recognised, a scanner exception, a script the index names
      but the tree holds no readable file for, a walk stopped at --max-depth, a directory the
      walk could not list, a python script the parser rejected and the line scanner read instead,
      events past MAX_EVENTS_PER_FILE, a loop enumeration past MAX_ENUM), so nothing is confirmed.
  staging_resolver.py <case_dir> --apply [...]
      write the plan into <case_dir>/port/staging/: staging.json, roots/<engine>.<name> ->
      the proposed archive directory (relative symlink), cwd/<script id> -> the proposed cwd,
      links/<path under the proposed root> -> the archive member it must resolve to, and
      APPLY.json (what was written). archive/ is never opened for writing; a plan whose
      write target resolves into archive/ is refused.
  staging_resolver.py selftest [--keep]
      synthetic fixture trees (Stata, R, MATLAB, plus python / julia / fortran / c specimens)
      built in a temporary directory; every class above has a positive and a must-fail check.
  --index FILE: an archive listing (one relative path per line, or a TSV whose first column is
  the path -- a sha256 manifest) used INSTEAD of walking archive/; --max-depth caps the walk.

  Library: resolve(case_dir, ...) -> Plan; Plan.unresolved(); Plan.scan_gaps(); Plan.blockers();
  Plan.to_dict(); apply(plan). A case run_all.py calls `plan = staging_resolver.resolve(CASE)`
  before its first step and refuses (exit 2, its inputs-not-staged status) on `plan.blockers()`
  -- the same shape as the package preflight.

Caps: candidate roots per reference, wildcard hits, script size, loop enumeration and
accumulator macros; SyntaxWarnings from deposit code (invalid escape sequences) are suppressed.
A plan the tool did not read to the end establishes nothing -- every cap that shortens the
scan (script over MAX_SCRIPT_BYTES, no script recognised, a scanner exception, events past
MAX_EVENTS_PER_FILE, a loop past MAX_ENUM) is a SCAN-GAP that fails --check and refuses --apply
(`--partial` / partial=True stages what resolves and records the rest in APPLY.json); exit codes
0 / 1 (scan incomplete) / 2 (inputs not staged), the EXIT_* constants.
Further SCAN-GAPs: a script the archive index names but the tree holds no readable file
for (an --index manifest ahead of the staged tree, a dangling symlink: `missing-script`), a walk stopped at
--max-depth through the archive or a --scripts directory (`walk-truncated`, the directories named, --check
failing; summary.walk_truncated), and a notebook the tool cannot read (`scan-error`, never a clean script
that references nothing); nbformat 3 notebooks are read.
A python script the parser rejects (Python 2, a syntax error, pathological nesting) is a
`scan-degraded` gap naming it and the parser error: the line scanner that reads it instead cannot see an
input in a call split across lines, so its events can prove a reference unresolved but never clear the
script; summary.degraded_scripts. The archive/ write guard is a path-component test: a staging dir under a
sibling whose name merely extends archive/ (archive_copy/) is written, not refused.
A directory the archive walk or a --scripts walk cannot list (permission denied, an I/O
error; the scripts and members below it are unknown) is a `walk-error` gap naming it; summary.walk_errors.
apply() guards every write, the links included: a `mkdirs -> archive/` symlink planted in the staging tree
(through which os.makedirs would create a directory inside archive/) and a planted `staging.json` /
`APPLY.json` symlink to an archive file (through which the write would overwrite it) are both refused, so
APPLY.json's archive_touched=false always holds.
"""
from __future__ import annotations

import argparse
import ast
import datetime
import fnmatch
import json
import os
import posixpath
import re
import shutil
import sys
import tempfile
import warnings

VERSION = "0.1.0"

ENGINE_EXTS = {
    "stata": (".do", ".ado", ".mata"),
    "r": (".r", ".rmd", ".rnw"),
    "python": (".py", ".ipynb"),
    "matlab": (".m",),
    "julia": (".jl",),
    "fortran": (".f", ".f90", ".f95", ".f03", ".f08", ".for", ".ftn", ".fpp"),
    "c": (".c", ".cc", ".cpp", ".cxx", ".h", ".hpp"),
}
ENGINES = tuple(ENGINE_EXTS)

# Engine-implied extensions for a reference written without one.
IMPLIED_EXT = {
    ("stata", "use"): ".dta", ("stata", "using"): ".dta", ("stata", "save"): ".dta",
    ("stata", "saveold"): ".dta", ("stata", "do"): ".do", ("stata", "run"): ".do",
    ("stata", "include"): ".do", ("stata", "insheet"): ".raw", ("stata", "infile"): ".raw",
    ("stata", "infix"): ".raw", ("stata", "outsheet"): ".out", ("stata", "log"): ".smcl",
    ("stata", "import delimited"): ".csv", ("stata", "import excel"): ".xlsx",
    ("stata", "export delimited"): ".csv", ("stata", "export excel"): ".xlsx",
    ("matlab", "load"): ".mat", ("matlab", "save"): ".mat", ("matlab", "run"): ".m", ("matlab", "call"): ".m",
    ("julia", "include"): ".jl",
}
ALT_EXTS = {
    ".dta": (".DTA",), ".xlsx": (".xls", ".XLSX", ".XLS"), ".xls": (".xlsx",),
    ".raw": (".txt", ".csv", ".dat"), ".csv": (".CSV", ".txt"), ".mat": (".MAT",),
    ".do": (".DO",), ".txt": (".TXT", ".csv"), ".dat": (".DAT", ".txt"),
}

PLACEHOLDER_RE = re.compile(
    r"(?i)(?:\.\.\.|<[^>]*>|\bpath[_ ]?to\b|/path/to\b|\bYOUR[_ ]|\bINSERT\b|\bXXX+\b"
    r"|\bchange[_ ]?me\b|\bset[_ ]?this\b|\bTODO\b|^\s*$)")
URL_RE = re.compile(r"(?i)^(?:https?|ftp|s3|gs)://")
WIN_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")
UNC_RE = re.compile(r"^\\\\")
OS_JUNK = ("__MACOSX", ".DS_Store", "Thumbs.db", ".git", ".svn")
# Trees that are never deposit payload: a python virtual environment or package tree, a node tree,
# byte-code caches, an RStudio project cache, an renv library. A directory holding pyvenv.cfg is a
# virtual environment whatever its name.
SKIP_TREES = ("site-packages", "dist-packages", "node_modules", "__pycache__", ".Rproj.user", ".ipynb_checkpoints",
              ".venv", "venv", ".pytest_cache", ".mypy_cache", ".tox")
MAX_ENUM = 64           # foreach/forvalues values enumerated per reference
MAX_CANDIDATES = 48     # candidate roots kept per reference (shallowest first; the script's own tree first)
MAX_PATTERN_HITS = 400  # archive members a wildcard reference may match
MAX_SCRIPT_BYTES = 4 << 20   # a "script" larger than this is generated text or data, not code: skipped, listed
MAX_EVENTS_PER_FILE = 20000  # references kept per script
MAX_TEMPLATE_LEN = 2048      # an expanded template longer than this is an accumulator macro, not a path
MAX_EXPAND_DEPTH = 8    # chained variable definitions
MAX_CHAIN_DEPTH = 12    # do/source/include recursion

# CLI exit status (WORKFLOW.md phase 3, the entrypoint contract: 2 = inputs-not-staged).
EXIT_OK = 0                  # every script read to the end, every input reference resolves
EXIT_SCAN_INCOMPLETE = 1     # a scan gap (script skipped / none recognised / scanner error / missing / walk or scan truncated / capped)
EXIT_INPUTS_NOT_STAGED = 2   # archive/ absent, or an input reference the archive does not satisfy


def _utcnow():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_text(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    for enc in ("utf-8", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _oserr(e):
    """An OSError as `Type: reason`, without the path the message would carry."""
    return "%s: %s" % (type(e).__name__, getattr(e, "strerror", None) or str(e)[:120])


def _posix(p):
    return p.replace("\\", "/")


def _norm_rel(p):
    """Normalise a relative path: forward slashes, no leading ./, no doubled slashes, .. folded."""
    p = _posix(p).strip()
    while p.startswith("./"):
        p = p[2:]
    p = re.sub(r"/{2,}", "/", p)
    p = posixpath.normpath(p) if p else p
    if p == ".":
        p = ""
    return p.strip("/")


def _engine_of(path):
    ext = os.path.splitext(path)[1].lower()
    for eng, exts in ENGINE_EXTS.items():
        if ext in exts:
            return eng
    return None


def _script_id(rel):
    return re.sub(r"[^A-Za-z0-9._-]+", "__", rel)


# ----------------------------------------------------------------------------------------------
# Archive index
# ----------------------------------------------------------------------------------------------
class ArchiveIndex:
    """The set of relative paths under archive/ (files and directories), with case-insensitive
    and tail lookups. Built from a listing (never walks) or from a depth-capped walk."""

    def __init__(self, root, paths=None, max_depth=10):
        self.root = os.path.abspath(root)
        self.files = set()
        self.dirs = set([""])
        self.walk_truncated = False
        self.truncated_dirs = []       # directories at max_depth that were NOT descended into (a scan gap)
        self.walk_errors = []          # (rel, error): what the walk could not read -- a directory it could not list, an
        self.skipped_trees = []        #   entry whose type it could not tell; scripts and members below are unknown (a scan gap)
        if paths is not None:
            for p in paths:
                self._add(p)
        else:
            self._walk(max_depth)
        self._lower = {}
        for p in self.files:
            self._lower.setdefault(p.lower(), p)
        for d in self.dirs:
            self._lower.setdefault(d.lower(), d)
        self._by_base = {}
        for p in self.files:
            self._by_base.setdefault(posixpath.basename(p).lower(), []).append(p)
        self._dirs_by_base = {}
        for d in self.dirs:
            if d:
                self._dirs_by_base.setdefault(posixpath.basename(d).lower(), []).append(d)

    def _add(self, p):
        p = _norm_rel(p)
        if not p or any(seg in OS_JUNK or seg in SKIP_TREES for seg in p.split("/")):
            return
        self.files.add(p)
        d = posixpath.dirname(p)
        while d:
            self.dirs.add(d)
            d = posixpath.dirname(d)

    def _walk(self, max_depth):
        stack = [(self.root, 0)]
        while stack:
            d, depth = stack.pop()
            try:
                entries = list(os.scandir(d))
            except OSError as err:
                # a directory the walk cannot list (permission denied, an I/O error): the scripts and members below
                # it are UNKNOWN -- a scan gap, never a directory silently left out of the index (--check fails
                # on it whatever the rest of the tree holds)
                self.walk_errors.append((_norm_rel(os.path.relpath(d, self.root)) or ".", _oserr(err)))
                continue
            if any(e.name == "pyvenv.cfg" for e in entries) and depth > 0:
                self.skipped_trees.append(_norm_rel(os.path.relpath(d, self.root)))
                continue
            for e in entries:
                if e.name in OS_JUNK:
                    continue
                rel = _norm_rel(os.path.relpath(e.path, self.root))
                try:
                    is_dir = e.is_dir(follow_symlinks=False)
                except OSError as err:
                    self.walk_errors.append((rel, _oserr(err)))   # an entry whose type cannot be read: the same gap
                    continue
                if e.name in SKIP_TREES and is_dir:
                    self.skipped_trees.append(rel)
                    continue
                if is_dir:
                    self.dirs.add(rel)
                    if depth + 1 < max_depth:
                        stack.append((e.path, depth + 1))
                    else:
                        self.walk_truncated = True
                        self.truncated_dirs.append(rel)
                else:
                    self.files.add(rel)

    @classmethod
    def from_listing(cls, root, listing_path):
        paths = []
        with open(listing_path, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.rstrip("\n")
                if not line or line.startswith("#"):
                    continue
                col = line.split("\t")[0].strip()
                if col.lower() in ("path", "file", "relpath", "name"):
                    continue
                if re.fullmatch(r"[0-9a-fA-F]{64}", col) and "\t" in line:
                    col = line.split("\t")[1].strip()
                if col.startswith("archive/"):
                    col = col[len("archive/"):]
                paths.append(col)
        return cls(root, paths=paths)

    def is_file(self, rel):
        return rel in self.files

    def is_dir(self, rel):
        return rel in self.dirs

    def exists(self, rel):
        return rel in self.files or rel in self.dirs

    def ci(self, rel):
        """The actual path that equals `rel` up to letter case, or None."""
        return self._lower.get(rel.lower())

    def dirs_containing(self, rel):
        """Archive directories D such that D/rel is a file (tail match), longest-tail first."""
        base = posixpath.basename(rel).lower()
        out = []
        for p in self._by_base.get(base, []):
            if p.lower().endswith(rel.lower()) and (len(p) == len(rel) or p[-len(rel) - 1] == "/"):
                out.append(p[:-len(rel)].rstrip("/"))
        return sorted(set(out), key=lambda d: (d.count("/"), d))

    def dirs_containing_dir(self, rel):
        base = posixpath.basename(rel).lower()
        out = []
        for d in self._dirs_by_base.get(base, []):
            if d.lower().endswith(rel.lower()) and (len(d) == len(rel) or d[-len(rel) - 1] == "/"):
                out.append(d[:-len(rel)].rstrip("/"))
        return sorted(set(out), key=lambda d: (d.count("/"), d))

    def glob(self, pattern):
        pat = pattern.lower()
        out = []
        for p in self.files:
            if fnmatch.fnmatchcase(p.lower(), pat):
                out.append(p)
                if len(out) >= MAX_PATTERN_HITS * 4:
                    break
        return sorted(out)


# ----------------------------------------------------------------------------------------------
# Events: what a scanner emits per script
# ----------------------------------------------------------------------------------------------
class Ev:
    """One scanner event. kind: ref | define | cd | loop | endloop.
    ref:    cmd, kind2 (input|output|script|dir|io), tmpl (path template: literal text with
            {name} variable slots), raw
    define: name, scope (global|local), tmpl
    cd:     tmpl
    loop:   name, values (list) ; endloop
    """
    __slots__ = ("kind", "line", "cmd", "kind2", "tmpl", "raw", "name", "scope", "values", "n_values")

    def __init__(self, kind, line, cmd=None, kind2=None, tmpl=None, raw=None, name=None,
                 scope=None, values=None, n_values=None):
        self.kind, self.line, self.cmd, self.kind2 = kind, line, cmd, kind2
        self.tmpl, self.raw, self.name, self.scope, self.values = tmpl, raw, name, scope, values
        self.n_values = n_values      # loop: how many values the source enumerates (values holds at most MAX_ENUM)


VAR_RE = re.compile(r"\{([A-Za-z_][^{}]*)\}")   # a slot: a variable name or a root key (cwd@..., cd@...)
SPECIAL_VARS = ("__cwd__", "__scriptdir__")


def _tmpl_vars(t):
    return VAR_RE.findall(t or "")


def _strip_quotes(s):
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    if s.startswith('`"') and s.endswith('"\''):
        return s[2:-2]
    return s


# ----------------------------------------------------------------------------------------------
# Stata scanner
# ----------------------------------------------------------------------------------------------
STATA_PREFIXES = re.compile(
    r"^(?:(?:qui(?:etly)?|cap(?:ture)?|noi(?:sily)?|n(?:oisily)?)\s+)+|^(?:by(?:sort)?\s+[^:]+:\s*)"
    r"|^(?:xi|svy|bootstrap|jackknife|permute|simulate|statsby|rolling|mi\s+estimate)\b[^:]*:\s*")
STATA_MACRO_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)|`([A-Za-z_][A-Za-z0-9_]*)'")
STATA_USING_CMDS = ("merge", "append", "joinby", "cross", "insheet", "infile", "infix", "outsheet",
                    "mmerge", "fmerge", "reclink", "nearmrg", "mkmat", "cfout")
STATA_OUTPUT_CMDS = ("save", "saveold", "outsheet", "export", "log", "graph export", "putexcel",
                     "esttab", "estout", "outreg2", "outreg", "texdoc", "file open", "gzsave",
                     "putdocx", "putpdf", "copy", "erase", "rm", "mkdir", "cmdlog", "translate",
                     "xml_tab", "logout", "estadd", "tabout", "listtab", "table1", "fs", "dir")


def stata_logical_lines(text):
    """Yield (line_no, logical_line) with comments removed, /// and #delimit ; joined."""
    out = []
    lines = text.splitlines()
    i, n = 0, len(lines)
    delim_semi = False
    in_block = False
    buf, buf_line = [], None
    while i < n:
        raw = lines[i]
        lineno = i + 1
        i += 1
        s = raw
        # block comments (may span lines)
        j = 0
        cleaned = []
        while j < len(s):
            if in_block:
                k = s.find("*/", j)
                if k < 0:
                    j = len(s)
                    break
                in_block = False
                j = k + 2
                continue
            k = s.find("/*", j)
            if k >= 0:
                cleaned.append(s[j:k])
                in_block = True
                j = k + 2
                continue
            cleaned.append(s[j:])
            break
        s = "".join(cleaned)
        st = s.strip()
        if not delim_semi:
            if st.startswith("*") and not st.startswith("*!"):
                continue
            # // comment (not inside quotes -- a URL "http://" inside quotes is kept)
            s = _strip_double_slash(s)
            st = s.strip()
            if re.match(r"#delimit\s*;", st):
                delim_semi = True
                continue
            if st.endswith("///"):
                buf.append(st[:-3])
                if buf_line is None:
                    buf_line = lineno
                continue
            if buf:
                buf.append(st)
                out.append((buf_line, " ".join(buf)))
                buf, buf_line = [], None
            elif st:
                out.append((lineno, st))
        else:
            s = _strip_double_slash(s)
            st = s.strip()
            if not st:
                continue
            if buf_line is None:
                buf_line = lineno
            if re.match(r"#delimit\s+cr", st):
                delim_semi = False
                buf, buf_line = [], None
                continue
            if st.startswith("*") and not buf:
                # a comment statement under #delimit ; runs to the ';'
                if ";" in st:
                    continue
                # multi-line comment: swallow until ;
                while i < n and ";" not in lines[i]:
                    i += 1
                i += 1
                buf_line = None
                continue
            buf.append(st)
            if ";" in st:
                joined = " ".join(buf)
                for piece in joined.split(";"):
                    piece = piece.strip()
                    if piece:
                        out.append((buf_line, piece))
                buf, buf_line = [], None
    if buf:
        out.append((buf_line, " ".join(buf)))
    return out


def _strip_double_slash(s):
    out, q, i = [], None, 0
    while i < len(s):
        c = s[i]
        if q:
            out.append(c)
            if c == q:
                q = None
        elif c in "\"'" and (c == '"' or (i > 0 and s[i - 1] == "`")):
            q = '"' if c == '"' else "'"
            out.append(c)
        elif c == "/" and s.startswith("//", i) and (i == 0 or s[i - 1].isspace()):
            break
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _stata_first_arg(rest):
    """The first path token of a Stata command line: a quoted string or a bare token up to
    whitespace / comma."""
    rest = rest.strip()
    if not rest:
        return None, ""
    if rest.startswith('`"'):
        k = rest.find('"\'', 2)
        if k > 0:
            return rest[2:k], rest[k + 2:]
    if rest.startswith('"'):
        k = rest.find('"', 1)
        if k > 0:
            return rest[1:k], rest[k + 1:]
    m = re.match(r"([^\s,]+)", rest)
    return m.group(1), rest[m.end():]


def _stata_tmpl(s):
    """Stata text with $name / ${name} / `name' macros -> template with {name} slots."""
    def rep(m):
        return "{%s}" % (m.group(1) or m.group(2) or m.group(3))
    return STATA_MACRO_RE.sub(rep, s)


def scan_stata(text):
    evs = []
    for lineno, ll in stata_logical_lines(text):
        line = STATA_PREFIXES.sub("", ll.strip())
        if not line:
            continue
        low = line.lower()
        m = re.match(r"(global|gl|glo|glob|globa|local|loc|loca|tempfile)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(.*)$", line)
        if m:
            kw, name, val = m.group(1).lower(), m.group(2), m.group(3).strip()
            scope = "global" if kw.startswith("gl") else "local"
            if kw == "tempfile":
                continue
            if val.startswith("="):
                val = val[1:].strip()
            tok, _ = _stata_first_arg(val) if val else (None, "")
            if tok is not None and val.startswith(("\"", "`\"")) or (tok is not None and re.fullmatch(r"[^\s()]+", val or "")):
                evs.append(Ev("define", lineno, name=name, scope=scope, tmpl=_stata_tmpl(_strip_quotes(tok))))
            continue
        m = re.match(r"cd\s+(.+)$", line)
        if m:
            tok, _ = _stata_first_arg(m.group(1))
            if tok:
                evs.append(Ev("cd", lineno, tmpl=_stata_tmpl(tok), raw=ll.strip()))
            continue
        # foreach / forvalues
        m = re.match(r"foreach\s+([A-Za-z_]\w*)\s+(?:in|of\s+(?:local|global|numlist|varlist|newlist))\s+(.*?)\s*\{?\s*$", line)
        if m:
            name, lst = m.group(1), m.group(2).strip()
            if re.match(r"foreach\s+\w+\s+of\s+local", line):
                evs.append(Ev("loop", lineno, name=name, values=None, tmpl="{%s}" % lst.strip("`'")))
            elif re.match(r"foreach\s+\w+\s+of\s+global", line):
                evs.append(Ev("loop", lineno, name=name, values=None, tmpl="{%s}" % lst.strip("$")))
            else:
                if re.match(r"foreach\s+\w+\s+of\s+numlist", line):
                    vals, total = _stata_numlist(lst)
                else:
                    vals = [_strip_quotes(v) for v in re.findall(r"\"[^\"]*\"|`\"[^\"]*\"'|\S+", lst)]
                    total = len(vals)
                evs.append(Ev("loop", lineno, name=name, values=vals[:MAX_ENUM], n_values=total))
            continue
        m = re.match(r"forv(?:alues|alue|alu|al|a)?\s+([A-Za-z_]\w*)\s*=\s*(.*?)\s*\{?\s*$", line)
        if m:
            vals, total = _stata_numlist(m.group(2))
            evs.append(Ev("loop", lineno, name=m.group(1), values=vals[:MAX_ENUM], n_values=total))
            continue
        if line.startswith("}"):
            evs.append(Ev("endloop", lineno))
            continue
        # use [varlist] using file | use file
        m = re.match(r"(u|us|use)\s+(.*)$", line)
        if m:
            rest = m.group(2)
            mu = re.search(r"\busing\s+(.*)$", rest)
            tok, _ = _stata_first_arg(mu.group(1) if mu else rest)
            if tok and not tok.startswith("http"):
                evs.append(Ev("ref", lineno, cmd="use", kind2="input", tmpl=_stata_tmpl(tok), raw=ll.strip()))
            elif tok:
                evs.append(Ev("ref", lineno, cmd="use", kind2="input", tmpl=tok, raw=ll.strip()))
            continue
        m = re.match(r"(do|ru|run|include)\s+(.*)$", line)
        if m and m.group(1) in ("do", "ru", "run", "include"):
            tok, _ = _stata_first_arg(m.group(2))
            if tok:
                cmd = "run" if m.group(1) == "ru" else m.group(1)
                evs.append(Ev("ref", lineno, cmd=cmd, kind2="script", tmpl=_stata_tmpl(tok), raw=ll.strip()))
            continue
        m = re.match(r"(sa|sav|save|saveold|gzsave)\s+(.*)$", line)
        if m:
            tok, _ = _stata_first_arg(m.group(2))
            if tok and not tok.startswith(","):
                evs.append(Ev("ref", lineno, cmd="save", kind2="output", tmpl=_stata_tmpl(tok), raw=ll.strip()))
            continue
        m = re.match(r"(import|export)\s+(delimited|excel|sas|spss|dbase|haver|fred|sasxport5|sasxport8)\s+(.*)$", line)
        if m:
            io, what, rest = m.group(1), m.group(2), m.group(3)
            if what in ("haver", "fred"):
                continue
            mu = re.search(r"\busing\s+(.*)$", rest)
            tok, _ = _stata_first_arg(mu.group(1) if mu else rest)
            if tok and not tok.startswith(","):
                evs.append(Ev("ref", lineno, cmd="%s %s" % (io, what),
                              kind2="input" if io == "import" else "output",
                              tmpl=_stata_tmpl(tok), raw=ll.strip()))
            continue
        m = re.match(r"(log|cmdlog)\s+using\s+(.*)$", line)
        if m:
            tok, _ = _stata_first_arg(m.group(2))
            if tok:
                evs.append(Ev("ref", lineno, cmd="log", kind2="output", tmpl=_stata_tmpl(tok), raw=ll.strip()))
            continue
        m = re.match(r"(adopath\s*\+\+?|sysdir\s+set\s+\w+)\s+(.*)$", line)
        if m:
            tok, _ = _stata_first_arg(m.group(2))
            if tok:
                evs.append(Ev("ref", lineno, cmd="adopath", kind2="dir", tmpl=_stata_tmpl(tok), raw=ll.strip()))
            continue
        m = re.match(r"(confirm\s+(?:new\s+)?file)\s+(.*)$", line)
        if m:
            tok, _ = _stata_first_arg(m.group(2))
            if tok:
                evs.append(Ev("ref", lineno, cmd="confirm file", kind2="input", tmpl=_stata_tmpl(tok), raw=ll.strip()))
            continue
        m = re.match(r"(graph\s+export|putexcel\s+set|texdoc\s+init|file\s+open\s+\w+)\s+(.*)$", line)
        if m:
            rest = m.group(2)
            mu = re.search(r"\busing\s+(.*)$", rest)
            tok, _ = _stata_first_arg(mu.group(1) if mu else rest)
            if tok and not tok.startswith(","):
                k2 = "io" if m.group(1).startswith("file") else "output"
                evs.append(Ev("ref", lineno, cmd=m.group(1).split()[0], kind2=k2, tmpl=_stata_tmpl(tok), raw=ll.strip()))
            continue
        m = re.match(r"copy\s+(.*)$", line)
        if m:
            a, rest = _stata_first_arg(m.group(1))
            b, _ = _stata_first_arg(rest)
            if a and not a.startswith("http"):
                evs.append(Ev("ref", lineno, cmd="copy", kind2="input", tmpl=_stata_tmpl(a), raw=ll.strip()))
            if b:
                evs.append(Ev("ref", lineno, cmd="copy", kind2="output", tmpl=_stata_tmpl(b), raw=ll.strip()))
            continue
        # generic `... using file` (merge/append/joinby/insheet/infile/infix/outsheet/estout/...)
        mu = re.search(r"\busing\s+(.*)$", line)
        if mu:
            first = re.match(r"([A-Za-z_][A-Za-z0-9_]*)", line)
            cmd = first.group(1).lower() if first else "using"
            tok, _ = _stata_first_arg(mu.group(1))
            if tok and not tok.startswith(","):
                if cmd in ("outsheet", "esttab", "estout", "outreg2", "outreg", "tabout", "listtab",
                           "xml_tab", "logout", "table1", "putdocx", "putpdf", "mat2txt", "texsave",
                           "graph", "log", "cmdlog", "translate", "sutex", "corrtex", "estpost",
                           "frmttable", "regsave", "parmest", "svmat2txt", "dataout", "latab"):
                    k2 = "output"
                elif cmd in ("file",):
                    k2 = "io"
                else:
                    k2 = "input"
                c = cmd if cmd in STATA_USING_CMDS or k2 != "input" else "using"
                evs.append(Ev("ref", lineno, cmd=c, kind2=k2, tmpl=_stata_tmpl(tok), raw=ll.strip()))
            continue
    return evs


def _stata_numlist(s):
    """-> (values, total): at most MAX_ENUM values, and how many the numlist enumerates in full
    (`1/100` is 100 values; the cap is recorded on every reference the loop variable reaches)."""
    s = s.strip().rstrip("{").strip()
    vals, total = [], 0
    for part in s.split():
        m = re.fullmatch(r"(-?\d+)\s*(?:/|\(\s*(-?\d+)\s*\))\s*(-?\d+)", part) or \
            re.fullmatch(r"(-?\d+)/(-?\d+)", part)
        if m:
            g = m.groups()
            a, b = int(g[0]), int(g[-1])
            step = int(g[1]) if len(g) == 3 and g[1] else 1
            if step == 0 or (b - a) * step < 0:
                continue
            rng = range(a, b + (1 if step > 0 else -1), step)
            total += len(rng)
            if len(vals) < MAX_ENUM:
                vals.extend(str(x) for x in rng[:MAX_ENUM - len(vals)])
        else:
            total += 1
            if len(vals) < MAX_ENUM:
                vals.append(part)
    return vals[:MAX_ENUM], total


# ----------------------------------------------------------------------------------------------
# Shared expression -> template helpers (R / python fallback / MATLAB / julia)
# ----------------------------------------------------------------------------------------------
def _split_args(s):
    """Split a call's argument text on top-level commas (quotes and brackets respected)."""
    out, depth, q, cur, i = [], 0, None, [], 0
    while i < len(s):
        c = s[i]
        if q:
            cur.append(c)
            if c == "\\" and i + 1 < len(s):
                cur.append(s[i + 1])
                i += 2
                continue
            if c == q:
                q = None
        elif c in "\"'":
            q = c
            cur.append(c)
        elif c in "([{":
            depth += 1
            cur.append(c)
        elif c in ")]}":
            depth -= 1
            cur.append(c)
        elif c == "," and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    if "".join(cur).strip():
        out.append("".join(cur).strip())
    return out


def _balanced(s, start):
    """Text of the balanced parenthesised group starting at s[start] == '(' (without parens)."""
    depth, q, i = 0, None, start
    while i < len(s):
        c = s[i]
        if q:
            if c == "\\":
                i += 2
                continue
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return s[start + 1:i], i
        i += 1
    return s[start + 1:], len(s)


class ExprToTemplate:
    """Turn a path-building expression of one engine into a template string, or None when the
    expression is not path-like (a number, a function call the engine does not use for paths)."""

    def __init__(self, engine):
        self.engine = engine

    def convert(self, expr, depth=0):
        e = expr.strip().rstrip(";").strip()
        if not e or depth > 12:
            return None
        # string literal
        m = re.fullmatch(r"([rRfFuUbB]{0,2})(\"\"\"|'''|\"|')(.*)\2", e, re.S)
        if m:
            s = m.group(3)
            if self.engine == "julia" or (self.engine == "python" and "f" in m.group(1).lower()):
                s = self._interp(s)
            return s
        if re.fullmatch(r"\d+", e):
            return e
        # parenthesised
        if e.startswith("(") and _balanced(e, 0)[1] == len(e) - 1:
            return self.convert(e[1:-1], depth + 1)
        # known builders
        m = re.match(r"([A-Za-z_][\w.:]*)\s*\(", e)
        if m:
            fn = m.group(1)
            inner, end = _balanced(e, m.end() - 1)
            if end == len(e) - 1:
                return self._call(fn, _split_args(inner), depth)
        # MATLAB [a 'b'] concatenation
        if self.engine == "matlab" and e.startswith("[") and e.endswith("]"):
            parts = _split_args(e[1:-1].replace("' '", "','"))
            if len(parts) == 1:
                parts = re.findall(r"'(?:[^']|'')*'|\"[^\"]*\"|[A-Za-z_][\w.()]*", e[1:-1])
            return self._join_pieces(parts, depth, sep="")
        # binary concatenation: python/R `+`, julia `*`, R paste is a call
        for op in (" + ", "+", " * ", "*") if self.engine in ("python", "julia") else ():
            if op.strip() == "*" and self.engine != "julia":
                continue
            if op.strip() == "+" and self.engine != "python":
                continue
            pieces = self._split_top(e, op.strip())
            if len(pieces) > 1:
                return self._join_pieces(pieces, depth, sep="")
        # python `%` formatting, .format()
        if self.engine == "python":
            m = re.fullmatch(r"(.+?)\s*%\s*(\(.*\)|[A-Za-z_][\w.]*)", e, re.S)
            if m and re.fullmatch(r"[rRuUfFbB]{0,2}(\"|').*\1", m.group(1).strip(), re.S):
                fmt = self.convert(m.group(1), depth + 1)
                args = _split_args(m.group(2).strip("()")) if m.group(2).startswith("(") else [m.group(2)]
                return self._fill(fmt, args, "%s", depth)
            m = re.fullmatch(r"(.+?)\.format\((.*)\)", e, re.S)
            if m:
                fmt = self.convert(m.group(1), depth + 1)
                return self._fill(fmt, _split_args(m.group(2)), "{}", depth)
            m = re.fullmatch(r"(?:pathlib\.)?Path\((.*)\)\s*((?:/\s*.+)+)", e, re.S)
        # pathlib: a / "b" / c
        if self.engine == "python" and " / " in e:
            pieces = self._split_top(e, "/")
            if len(pieces) > 1:
                return self._join_pieces(pieces, depth, sep="/")
        # attribute forms that mean 'the script's own directory'
        if self.engine == "python" and re.search(r"__file__", e):
            if re.search(r"dirname|parent|resolve", e):
                return "{__scriptdir__}"
            return "{__scriptdir__}/__self__"
        if self.engine == "julia" and re.fullmatch(r"@__DIR__", e):
            return "{__scriptdir__}"
        if self.engine == "julia" and re.fullmatch(r"@__FILE__", e):
            return "{__scriptdir__}/__self__"
        if self.engine == "matlab" and re.fullmatch(r"pwd", e):
            return "{__cwd__}"
        if self.engine == "r" and re.fullmatch(r"getwd\(\)", e):
            return "{__cwd__}"
        if self.engine == "python" and re.fullmatch(r"os\.getcwd\(\)", e):
            return "{__cwd__}"
        if self.engine == "julia" and re.fullmatch(r"pwd\(\)", e):
            return "{__cwd__}"
        # a bare name
        if re.fullmatch(r"[A-Za-z_][\w.]*", e) and not re.fullmatch(r"\d+", e):
            if self.engine == "r" and e in ("T", "F", "TRUE", "FALSE", "NULL", "NA"):
                return None
            return "{%s}" % e
        # a name with an index (params$dir, cfg['dir'], opts.dir)
        m = re.fullmatch(r"([A-Za-z_][\w.]*)\s*(?:\$|\[\[?|\.)\s*['\"]?([A-Za-z_]\w*)['\"]?\]?\]?", e)
        if m:
            return "{%s.%s}" % (m.group(1), m.group(2))
        return None

    def _interp(self, s):
        # julia "$a/b" and "$(a)/b"; python f"{a}/b"
        if self.engine == "julia":
            s = re.sub(r"\$\(([A-Za-z_][\w.]*)\)", r"{\1}", s)
            s = re.sub(r"\$([A-Za-z_][\w.]*)", r"{\1}", s)
            return s
        return re.sub(r"\{([A-Za-z_][\w.]*)(?:\[[^\]]*\])?(?:![rsa])?(?::[^}]*)?\}", r"{\1}", s)

    def _split_top(self, e, op):
        out, depth, q, cur, i = [], 0, None, [], 0
        while i < len(e):
            c = e[i]
            if q:
                cur.append(c)
                if c == "\\":
                    cur.append(e[i + 1] if i + 1 < len(e) else "")
                    i += 2
                    continue
                if c == q:
                    q = None
            elif c in "\"'":
                q = c
                cur.append(c)
            elif c in "([{":
                depth += 1
                cur.append(c)
            elif c in ")]}":
                depth -= 1
                cur.append(c)
            elif depth == 0 and e.startswith(op, i) and (op != "/" or (e[i - 1:i] == " " and e[i + 1:i + 2] == " ")):
                out.append("".join(cur))
                cur = []
                i += len(op)
                continue
            else:
                cur.append(c)
            i += 1
        out.append("".join(cur))
        return [p for p in out if p.strip()]

    def _join_pieces(self, pieces, depth, sep):
        parts = []
        for p in pieces:
            t = self.convert(p, depth + 1)
            if t is None:
                return None
            parts.append(t)
        if sep == "/":
            return "/".join(x.strip("/") if i else x.rstrip("/") for i, x in enumerate(parts))
        return "".join(parts)

    def _fill(self, fmt, args, marker, depth):
        if fmt is None:
            return None
        out = fmt
        for a in args:
            t = self.convert(a, depth + 1)
            if t is None:
                t = "*"
            if marker == "%s":
                out = re.sub(r"%[sd0-9.]*[sd]", lambda m: t, out, count=1)
            else:
                out = re.sub(r"\{[^{}]*\}", lambda m: t, out, count=1)
        return out

    def _call(self, fn, args, depth):
        f = fn.lower()
        kw = {}
        pos = []
        for a in args:
            m = re.match(r"([A-Za-z_][\w.]*)\s*=(?!=)\s*(.*)$", a, re.S)
            if m and self.engine in ("r", "python"):
                kw[m.group(1)] = m.group(2)
            else:
                pos.append(a)
        eng = self.engine
        if eng == "r":
            if f in ("file.path", "here", "here::here", "fs::path", "path", "normalizepath"):
                if f in ("here", "here::here"):
                    return self._join_pieces(["'{__here__}'"] + pos, depth, "/") if pos else "{__here__}"
                if f == "normalizepath":
                    return self.convert(pos[0], depth + 1) if pos else None
                return self._join_pieces(pos, depth, "/")
            if f in ("paste0", "paste", "stringr::str_c", "str_c"):
                sep = _strip_quotes(kw.get("sep", "''")) if f in ("paste", "str_c", "stringr::str_c") and "sep" in kw else ("" if f != "paste" else " ")
                pieces = []
                for i, p in enumerate(pos):
                    t = self.convert(p, depth + 1)
                    if t is None:
                        t = "*"
                    pieces.append(t)
                return sep.join(pieces)
            if f in ("sprintf", "glue", "glue::glue", "gsub", "sub"):
                if f in ("sprintf",):
                    return self._fill(self.convert(pos[0], depth + 1), pos[1:], "%s", depth) if pos else None
                if f in ("glue", "glue::glue"):
                    t = self.convert(pos[0], depth + 1) if pos else None
                    return t
                return self.convert(pos[-1], depth + 1) if pos else None
            if f in ("dirname",):
                t = self.convert(pos[0], depth + 1) if pos else None
                return posixpath.dirname(t) if t else None
            if f in ("getwd",):
                return "{__cwd__}"
            if f in ("sys.frame", "rstudioapi::getsourceeditorcontext", "getsourceeditorcontext",
                     "rstudioapi::getactivedocumentcontext", "this.path", "this.path::this.path",
                     "here::here_root", "rprojroot::find_root", "find_rstudio_root_file"):
                return "{__scriptdir__}"
            if f in ("as.character", "trimws", "tolower", "toupper", "basename", "path.expand",
                     "file", "gzfile", "url", "unz", "bzfile", "xzfile"):
                return self.convert(pos[0], depth + 1) if pos else None
            return None
        if eng == "python":
            if f in ("os.path.join", "path.join", "join", "posixpath.join", "op.join", "osp.join"):
                return self._join_pieces(pos, depth, "/")
            if f in ("os.path.dirname", "path.dirname", "dirname", "os.path.abspath", "os.path.realpath",
                     "os.path.expanduser", "os.path.normpath", "str", "pathlib.path", "path", "os.fspath",
                     "os.path.expandvars", "abspath", "realpath", "normpath"):
                t = self.convert(pos[0], depth + 1) if pos else None
                if t and f.endswith("dirname"):
                    return "{__scriptdir__}" if t.endswith("__self__") else posixpath.dirname(t)
                return t
            if f in ("os.getcwd", "getcwd"):
                return "{__cwd__}"
            if f in ("os.environ.get", "os.getenv", "environ.get"):
                return "{env.%s}" % _strip_quotes(pos[0]) if pos else None
            return None
        if eng == "matlab":
            if f in ("fullfile",):
                return self._join_pieces(pos, depth, "/")
            if f in ("strcat", "horzcat", "cat"):
                return self._join_pieces(pos, depth, "")
            if f in ("sprintf",):
                return self._fill(self.convert(pos[0], depth + 1), pos[1:], "%s", depth) if pos else None
            if f in ("fileparts",):
                t = self.convert(pos[0], depth + 1) if pos else None
                return "{__scriptdir__}" if t and t.endswith("__self__") else (posixpath.dirname(t) if t else None)
            if f in ("mfilename",):
                return "{__scriptdir__}/__self__"
            if f in ("pwd", "cd"):
                return "{__cwd__}"
            if f in ("char", "string", "strtrim", "lower", "upper", "genpath", "strrep", "regexprep"):
                return self.convert(pos[0], depth + 1) if pos else None
            if f in ("getenv",):
                return "{env.%s}" % _strip_quotes(pos[0]) if pos else None
            return None
        if eng == "julia":
            if f in ("joinpath", "normpath", "abspath"):
                return self._join_pieces(pos, depth, "/") if f == "joinpath" else (self.convert(pos[0], depth + 1) if pos else None)
            if f in ("string",):
                return self._join_pieces(pos, depth, "")
            if f in ("dirname",):
                t = self.convert(pos[0], depth + 1) if pos else None
                return "{__scriptdir__}" if t and t.endswith("__self__") else (posixpath.dirname(t) if t else None)
            if f in ("pwd",):
                return "{__cwd__}"
            if f in ("expanduser", "homedir"):
                return self.convert(pos[0], depth + 1) if pos else "{env.HOME}"
            return None
        return None


# ----------------------------------------------------------------------------------------------
# R scanner
# ----------------------------------------------------------------------------------------------
R_INPUT_FNS = ("read.csv", "read.csv2", "read.table", "read.delim", "read.delim2", "read_csv", "read_csv2",
               "read_tsv", "read_delim", "read_table", "read_fwf", "fread", "read_dta", "read_sav",
               "read_sas", "read_spss", "read_stata", "read.dta", "read.dta13", "read_excel", "read_xlsx",
               "read_xls", "read.xlsx", "read.xls", "readRDS", "read_rds", "load", "readLines", "scan",
               "read_feather", "read_parquet", "read.spss", "read_ods", "readMat", "readmat", "read.ssd",
               "read_lines", "readtext", "fromJSON", "read_json", "read.xport", "read_xpt", "nc_open",
               "raster", "st_read", "readOGR", "readShapePoly", "shapefile", "read_sf", "readxl::read_excel",
               "haven::read_dta", "haven::read_sav", "haven::read_sas", "data.table::fread",
               "readr::read_csv", "foreign::read.dta", "readstata13::read.dta13", "openxlsx::read.xlsx",
               "jsonlite::fromJSON", "arrow::read_parquet", "readRDS", "file.exists", "list.files",
               "dir", "read.csv.zip", "unzip", "untar", "gzfile", "readBin", "readChar", "read_html", "readxl::read_xlsx")
R_OUTPUT_FNS = ("write.csv", "write.csv2", "write.table", "write_csv", "write_tsv", "write_delim", "fwrite",
                "write_dta", "write_sav", "write_sas", "write.dta", "write_xlsx", "write.xlsx", "saveRDS",
                "write_rds", "save", "save.image", "writeLines", "ggsave", "pdf", "png", "jpeg", "svg",
                "cairo_pdf", "tikz", "sink", "write_feather", "write_parquet", "stargazer", "texreg",
                "dev.copy", "dev.print", "write", "cat", "file.create", "dir.create", "tikzDevice::tikz",
                "haven::write_dta", "readr::write_csv", "data.table::fwrite", "openxlsx::write.xlsx", "print.xtable",
                "write.foreign", "write_json", "writeRaster", "st_write", "writeOGR", "capture.output")
# position of the path argument for output calls whose FIRST positional is the object written
R_OUTPUT_PATH_POS = {"write.csv": 1, "write.csv2": 1, "write.table": 1, "write_csv": 1, "write_tsv": 1,
                     "write_delim": 1, "fwrite": 1, "write_dta": 1, "write_sav": 1, "write_sas": 1, "write.dta": 1,
                     "write_xlsx": 1, "write.xlsx": 1, "saveRDS": 1, "write_rds": 1, "writeLines": 1,
                     "write_feather": 1, "write_parquet": 1, "writeRaster": 1, "st_write": 1, "writeOGR": 1,
                     "write.foreign": 1, "write_json": 1, "dev.copy": 1, "write": 1}
R_SCRIPT_FNS = ("source", "sys.source", "rmarkdown::render", "render", "knit", "knitr::knit", "Rscript")
R_FILE_KW = ("file", "path", "input", "filename", "dsn", "con", "description", "data", "x")
R_COMMENT_RE = re.compile(r"#.*$")


def _r_strip_comment(line):
    out, q, i = [], None, 0
    while i < len(line):
        c = line[i]
        if q:
            out.append(c)
            if c == "\\" and i + 1 < len(line):
                out.append(line[i + 1])
                i += 2
                continue
            if c == q:
                q = None
        elif c in "\"'":
            q = c
            out.append(c)
        elif c == "#":
            break
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _r_statements(text):
    """Join lines whose parentheses are unbalanced (a call spanning lines) -> (line_no, text)."""
    out, buf, buf_line, depth = [], [], None, 0
    in_chunk = None
    for i, raw in enumerate(text.splitlines(), 1):
        s = _r_strip_comment(raw)
        if in_chunk is not None:
            pass
        st = s.strip()
        if not st and not buf:
            continue
        if buf_line is None:
            buf_line = i
        buf.append(s)
        depth += s.count("(") + s.count("[") + s.count("{") - s.count(")") - s.count("]") - s.count("}")
        if depth <= 0 or len(buf) > 40:
            out.append((buf_line, " ".join(x.strip() for x in buf)))
            buf, buf_line, depth = [], None, 0
    if buf:
        out.append((buf_line, " ".join(x.strip() for x in buf)))
    return out


def _first_path_arg(args, kws=R_FILE_KW, engine="r"):
    """The argument that carries the path: the named one first, else the first positional."""
    conv = ExprToTemplate(engine)
    named, pos = {}, []
    for a in args:
        m = re.match(r"([A-Za-z_.][\w.]*)\s*=(?!=)\s*(.*)$", a, re.S)
        if m and engine in ("r", "python"):
            named[m.group(1)] = m.group(2)
        else:
            pos.append(a)
    for k in kws:
        if k in named:
            return conv.convert(named[k]), named[k]
    if pos:
        return conv.convert(pos[0]), pos[0]
    return None, None


def _calls(stmt, names):
    """Yield (fn, args_text) for every call of a name in `names` inside `stmt`."""
    for m in re.finditer(r"(?<![\w.$@])([A-Za-z_.][\w.]*(?:::[\w.]+)?)\s*\(", stmt):
        fn = m.group(1)
        base = fn.split("::")[-1]
        if fn in names or base in names:
            inner, _ = _balanced(stmt, m.end() - 1)
            yield base, _split_args(inner)


def scan_r(text):
    evs = []
    is_rmd = bool(re.search(r"^```\{r", text, re.M))
    body = text
    if is_rmd:
        chunks = re.findall(r"^```\{r[^\n]*\}\n(.*?)^```", text, re.M | re.S)
        body = "\n".join(chunks)
    for lineno, st in _r_statements(body):
        s = st.strip()
        if not s:
            continue
        m = re.match(r"([A-Za-z_.][\w.]*)\s*(<-|=|<<-)\s*(.+)$", s)
        if m and not re.match(r"(if|for|while|function)\b", s):
            name, rhs = m.group(1), m.group(3).strip()
            t = ExprToTemplate("r").convert(rhs)
            if t is not None and not re.fullmatch(r"\{[A-Za-z_.][\w.]*\}", t) or (t is not None and re.search(r"[/\\.]", t)):
                evs.append(Ev("define", lineno, name=name, scope="local", tmpl=t))
                # `x <- read.csv(...)` also carries a reference; fall through
        for fn, args in _calls(s, ("setwd",)):
            t, raw = _first_path_arg(args, ("dir",))
            if t is not None:
                evs.append(Ev("cd", lineno, tmpl=t, raw=s))
        for fn, args in _calls(s, R_SCRIPT_FNS):
            t, raw = _first_path_arg(args, ("file", "input"))
            if t is not None:
                evs.append(Ev("ref", lineno, cmd=fn, kind2="script", tmpl=t, raw=s))
        for fn, args in _calls(s, R_INPUT_FNS):
            t, raw = _first_path_arg(args)
            if t is not None:
                k2 = "dir" if fn in ("list.files", "dir") else "input"
                evs.append(Ev("ref", lineno, cmd=fn, kind2=k2, tmpl=t, raw=s))
        for fn, args in _calls(s, R_OUTPUT_FNS):
            kws = ("file", "path", "filename", "con", "out", "dsn", "output")
            if fn in ("ggsave",):
                kws = ("filename", "file", "path")
            pos_idx = R_OUTPUT_PATH_POS.get(fn, 0)
            named = [a for a in args if re.match(r"[A-Za-z_.][\w.]*\s*=(?!=)", a)]
            positional = [a for a in args if a not in named]
            if named and any(re.match(r"(%s)\s*=" % "|".join(kws), a) for a in named):
                t, raw = _first_path_arg(args, kws)
            elif len(positional) > pos_idx:
                t, raw = ExprToTemplate("r").convert(positional[pos_idx]), positional[pos_idx]
            else:
                t, raw = None, None
            if fn in ("save", "cat", "print.xtable", "write", "stargazer", "texreg", "capture.output", "save.image") and not any(re.match(r"(file|out)\s*=", a) for a in named):
                m2 = re.search(r"\b(?:file|out)\s*=\s*([^,)]+(?:\([^)]*\))?)", " ".join(args))
                if not m2:
                    continue
                t = ExprToTemplate("r").convert(m2.group(1))
            if fn == "dir.create":
                k2 = "outdir"
            else:
                k2 = "output"
            if t is not None:
                evs.append(Ev("ref", lineno, cmd=fn, kind2=k2, tmpl=t, raw=s))
    return evs


# ----------------------------------------------------------------------------------------------
# Python scanner (ast when it parses; line fallback otherwise)
# ----------------------------------------------------------------------------------------------
PY_INPUT_FNS = ("read_csv", "read_table", "read_excel", "read_stata", "read_sas", "read_spss", "read_pickle",
                "read_parquet", "read_feather", "read_hdf", "read_json", "read_fwf", "read_html", "read_dta",
                "load", "loadtxt", "genfromtxt", "fromfile", "loadmat", "open_dataset", "open_mfdataset",
                "read_file", "imread", "load_workbook", "open_workbook", "ExcelFile", "Dataset", "netcdf_file",
                "read_sql", "connect", "np.load", "read", "readlines", "listdir", "exists", "isfile", "glob",
                "iglob", "walk", "scandir", "unpack_archive", "ZipFile", "TarFile", "mmread", "read_shp",
                "read_geojson", "load_npz", "read_npz", "gpd.read_file", "xr.open_dataset", "sio.loadmat")
PY_OUTPUT_FNS = ("to_csv", "to_excel", "to_stata", "to_pickle", "to_parquet", "to_feather", "to_hdf", "to_json",
                 "to_latex", "savetxt", "save", "savez", "savez_compressed", "savemat", "savefig", "dump",
                 "to_netcdf", "write", "writelines", "to_file", "makedirs", "mkdir", "to_sql", "imsave", "imwrite")
PY_FILE_KW = ("filepath_or_buffer", "path", "file", "fname", "filename", "io", "path_or_buf", "name",
              "filename_or_obj", "excel_writer", "fp", "f", "filepath")


def _py_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _py_name(node.value)
        return (base + "." if base else "") + node.attr
    if isinstance(node, ast.Call):
        return _py_name(node.func)
    return None


class _PyTmpl:
    """ast node -> template."""

    def conv(self, node, depth=0):
        if depth > 12 or node is None:
            return None
        if isinstance(node, ast.Constant):
            return node.value if isinstance(node.value, str) else None
        if isinstance(node, ast.JoinedStr):
            out = []
            for v in node.values:
                if isinstance(v, ast.Constant):
                    out.append(str(v.value))
                elif isinstance(v, ast.FormattedValue):
                    t = self.conv(v.value, depth + 1)
                    out.append(t if t is not None else "*")
            return "".join(out)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            a, b = self.conv(node.left, depth + 1), self.conv(node.right, depth + 1)
            return None if a is None or b is None else a + b
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            a, b = self.conv(node.left, depth + 1), self.conv(node.right, depth + 1)
            return None if a is None or b is None else a.rstrip("/") + "/" + b.lstrip("/")
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            fmt = self.conv(node.left, depth + 1)
            if fmt is None:
                return None
            args = list(node.right.elts) if isinstance(node.right, ast.Tuple) else [node.right]
            for a in args:
                t = self.conv(a, depth + 1)
                fmt = re.sub(r"%[-0-9.]*[sdif]", lambda m: t if t is not None else "*", fmt, count=1)
            return fmt
        if isinstance(node, ast.Name):
            if node.id == "__file__":
                return "{__scriptdir__}/__self__"
            return "{%s}" % node.id
        if isinstance(node, ast.Attribute):
            base = self.conv(node.value, depth + 1)
            if node.attr in ("parent", "parents") and base is not None:
                return "{__scriptdir__}" if base.endswith("__self__") else posixpath.dirname(base)
            if base is not None and node.attr in ("resolve", "absolute", "expanduser"):
                return base
            nm = _py_name(node)
            return "{%s}" % nm if nm else None
        if isinstance(node, ast.Subscript):
            base = _py_name(node.value)
            key = node.slice
            if isinstance(key, ast.Constant) and base:
                return "{%s.%s}" % (base, key.value)
            if isinstance(key, ast.Index) and base:  # py<3.9
                return "{%s.*}" % base
            return "{%s.*}" % base if base else None
        if isinstance(node, ast.Call):
            fn = _py_name(node.func) or ""
            f = fn.split(".")[-1]
            args = node.args
            if f == "join" and (fn.endswith("path.join") or fn in ("join", "osp.join", "op.join")):
                parts = []
                for a in args:
                    t = self.conv(a, depth + 1)
                    if t is None:
                        return None
                    parts.append(t)
                if parts and isinstance(args[0], ast.Starred):
                    return None
                return "/".join(p.strip("/") if i else p.rstrip("/") for i, p in enumerate(parts))
            if f in ("dirname",) and args:
                t = self.conv(args[0], depth + 1)
                return None if t is None else ("{__scriptdir__}" if t.endswith("__self__") else posixpath.dirname(t))
            if f in ("abspath", "realpath", "expanduser", "normpath", "expandvars", "str", "Path", "PurePath",
                     "PosixPath", "WindowsPath", "fspath", "resolve", "absolute") and args:
                return self.conv(args[0], depth + 1)
            if f in ("resolve", "absolute", "expanduser") and not args and isinstance(node.func, ast.Attribute):
                return self.conv(node.func.value, depth + 1)
            if f == "getcwd":
                return "{__cwd__}"
            if f in ("getenv",) and args and isinstance(args[0], ast.Constant):
                return "{env.%s}" % args[0].value
            if f == "get" and fn.startswith("os.environ") and args and isinstance(args[0], ast.Constant):
                return "{env.%s}" % args[0].value
            if f == "format" and isinstance(node.func, ast.Attribute):
                fmt = self.conv(node.func.value, depth + 1)
                if fmt is None:
                    return None
                for a in args:
                    t = self.conv(a, depth + 1)
                    fmt = re.sub(r"\{[^{}]*\}", lambda m: t if t is not None else "*", fmt, count=1)
                return fmt
            if f in ("glob", "iglob") and args:
                return self.conv(args[0], depth + 1)
            return None
        return None


def scan_python_ast(text):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")      # suppress SyntaxWarning from deposit code (invalid escape sequences)
        tree = ast.parse(text)
    evs = []
    conv = _PyTmpl()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            val = node.value
            if val is None:
                continue
            t = conv.conv(val)
            if t is None:
                continue
            for tg in targets:
                nm = _py_name(tg)
                if nm and (re.search(r"[/\\.]", t) or "{" in t or not re.fullmatch(r"\{[\w.]+\}", t)):
                    evs.append(Ev("define", node.lineno, name=nm, scope="local", tmpl=t))
        elif isinstance(node, ast.Call):
            fn = _py_name(node.func) or ""
            f = fn.split(".")[-1]
            if f == "chdir":
                t = conv.conv(node.args[0]) if node.args else None
                if t is not None:
                    evs.append(Ev("cd", node.lineno, tmpl=t, raw=fn))
            elif fn in ("sys.path.append", "sys.path.insert", "path.append", "path.insert"):
                a = node.args[-1] if node.args else None
                t = conv.conv(a) if a is not None else None
                if t is not None:
                    evs.append(Ev("ref", node.lineno, cmd="sys.path", kind2="dir", tmpl=t, raw=fn))
            elif f == "open" and (fn in ("open", "io.open", "codecs.open", "gzip.open", "bz2.open", "lzma.open")):
                mode = None
                if len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                    mode = node.args[1].value
                for kw in node.keywords:
                    if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
                        mode = kw.value.value
                t = conv.conv(node.args[0]) if node.args else None
                if t is None:
                    for kw in node.keywords:
                        if kw.arg in ("file", "filename"):
                            t = conv.conv(kw.value)
                if t is not None:
                    k2 = "output" if mode and any(c in str(mode) for c in "wax") else "input"
                    evs.append(Ev("ref", node.lineno, cmd="open", kind2=k2, tmpl=t, raw=fn))
            elif f in PY_INPUT_FNS or fn in PY_INPUT_FNS:
                if f in ("load", "read", "readlines", "connect", "Dataset") and not (fn.startswith(("np.", "numpy.", "json.", "pickle.", "joblib.", "sio.", "scipy.", "torch.", "yaml.", "nc.", "netCDF4.", "xr.", "sqlite3."))):
                    if f not in ("load",) or fn != "load":
                        continue
                arg = node.args[0] if node.args else None
                if arg is None:
                    for kw in node.keywords:
                        if kw.arg in PY_FILE_KW:
                            arg = kw.value
                t = conv.conv(arg) if arg is not None else None
                if t is not None:
                    k2 = "dir" if f in ("listdir", "walk", "scandir", "glob", "iglob") else "input"
                    if f in ("glob", "iglob"):
                        k2 = "input"
                    evs.append(Ev("ref", node.lineno, cmd=f, kind2=k2, tmpl=t, raw=fn))
            elif f in PY_OUTPUT_FNS:
                if f in ("write", "writelines", "dump", "save") and not fn.startswith(("np.", "numpy.", "json.", "pickle.", "joblib.", "sio.", "scipy.", "plt.", "torch.", "yaml.")):
                    if f in ("write", "writelines", "dump"):
                        continue
                arg = node.args[0] if node.args else None
                if f == "dump" and len(node.args) > 1:
                    arg = node.args[1]
                if arg is None:
                    for kw in node.keywords:
                        if kw.arg in PY_FILE_KW:
                            arg = kw.value
                t = conv.conv(arg) if arg is not None else None
                if t is not None:
                    k2 = "outdir" if f in ("makedirs", "mkdir") else "output"
                    evs.append(Ev("ref", node.lineno, cmd=f, kind2=k2, tmpl=t, raw=fn))
    evs.sort(key=lambda e: e.line)
    return evs


def scan_python_lines(text):
    """Fallback for code the ast cannot parse (Python 2): regex over lines."""
    evs = []
    conv = ExprToTemplate("python")
    for lineno, raw in enumerate(text.splitlines(), 1):
        s = raw.split("#", 1)[0].strip() if not re.search(r"[\"'][^\"']*#", raw) else raw.strip()
        if not s:
            continue
        m = re.match(r"([A-Za-z_]\w*)\s*=(?!=)\s*(.+)$", s)
        if m:
            t = conv.convert(m.group(2))
            if t is not None and (re.search(r"[/\\.]", t) or "{" in t):
                evs.append(Ev("define", lineno, name=m.group(1), scope="local", tmpl=t))
        for fn, args in _calls(s, ("chdir",)):
            t, _ = _first_path_arg(args, (), "python")
            if t is not None:
                evs.append(Ev("cd", lineno, tmpl=t, raw=s))
        for fn, args in _calls(s, tuple(PY_INPUT_FNS) + ("open",)):
            if fn in ("load", "read", "readlines", "connect", "Dataset", "open") and not re.search(r"(np|numpy|json|pickle|joblib|sio|scipy|io|codecs|gzip)\.%s\(" % fn, s) and fn != "open":
                continue
            t, raw = _first_path_arg(args, PY_FILE_KW, "python")
            if t is not None:
                k2 = "input"
                if fn == "open" and len(args) > 1 and re.search(r"['\"][wax]", args[1]):
                    k2 = "output"
                evs.append(Ev("ref", lineno, cmd=fn, kind2=k2, tmpl=t, raw=s))
        for fn, args in _calls(s, PY_OUTPUT_FNS):
            if fn in ("write", "writelines", "dump"):
                continue
            t, raw = _first_path_arg(args, PY_FILE_KW, "python")
            if t is not None:
                evs.append(Ev("ref", lineno, cmd=fn, kind2="output", tmpl=t, raw=s))
    return evs


class DegradedScan(list):
    """The events of a script that was NOT read by the engine's parser: python source the ast rejected
    (Python 2, a syntax error, a null byte, pathological nesting), read by the regex line scanner
    instead. `reason` is the parser's error. The caller records it as a scan-degraded gap: a line scan
    misses what the parser would have seen (a call split across lines, a path built in an expression),
    so it can prove a reference unresolved but never clear the script."""

    def __init__(self, evs, reason):
        super().__init__(evs)
        self.reason = reason


def scan_python(text):
    try:
        return scan_python_ast(text)
    except (SyntaxError, ValueError, RecursionError) as e:
        return DegradedScan(scan_python_lines(text), "%s: %s" % (type(e).__name__, str(e)[:160]))


def _ipynb_code(path):
    """The code cells of a notebook, nbformat 4 (`cells`) or 3 (`worksheets[].cells`, code under `input`).
    A file that is not a notebook -- malformed JSON, no cell list -- RAISES ValueError so the caller records
    a scan-error gap; returning "" here would read as a notebook that references nothing, i.e. a clean one."""
    nb = json.loads(_read_text(path))       # json.JSONDecodeError is a ValueError: it propagates
    if not isinstance(nb, dict):
        raise ValueError("not a notebook: top level is %s" % type(nb).__name__)
    if isinstance(nb.get("cells"), list):
        raw_cells = nb["cells"]
    elif isinstance(nb.get("worksheets"), list):
        raw_cells = [c for ws in nb["worksheets"] if isinstance(ws, dict) for c in ws.get("cells", [])]
    else:
        raise ValueError("not a notebook: no cells / worksheets list")
    cells = []
    for c in raw_cells:
        if isinstance(c, dict) and c.get("cell_type") == "code":
            src = c.get("source", c.get("input", []))
            src = "".join(src) if isinstance(src, list) else src
            src = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith(("%", "!")))
            cells.append(src)
    return "\n".join(cells)


# ----------------------------------------------------------------------------------------------
# MATLAB / Octave scanner
# ----------------------------------------------------------------------------------------------
M_INPUT_FNS = ("load", "csvread", "dlmread", "xlsread", "readtable", "readmatrix", "readcell", "readvars",
               "importdata", "textread", "imread", "fopen", "readtimetable", "tdfread", "datastore",
               "audioread", "jsondecode", "fileread", "readstruct", "importfile", "xml_read", "exist",
               "dir", "ls", "h5read", "ncread", "shaperead", "geotiffread", "matfile", "run", "open")
M_OUTPUT_FNS = ("save", "csvwrite", "dlmwrite", "xlswrite", "writetable", "writematrix", "writecell",
                "saveas", "print", "imwrite", "exportgraphics", "export_fig", "hgexport", "diary",
                "writetimetable", "mkdir", "fprintf")
M_STR_RE = r"'(?:[^']|'')*'|\"(?:[^\"\\]|\\.)*\""


def _m_strip_comment(line):
    out, q, i = [], None, 0
    while i < len(line):
        c = line[i]
        if q:
            out.append(c)
            if c == q:
                q = None
        elif c == "'" and (i == 0 or not (line[i - 1].isalnum() or line[i - 1] in "_)]}'\"")):
            q = "'"
            out.append(c)
        elif c == '"':
            q = '"'
            out.append(c)
        elif c == "%" or (c == "#" and (i == 0 or line[i - 1].isspace())):
            break
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _m_statements(text):
    out, buf, buf_line = [], [], None
    in_block = False
    for i, raw in enumerate(text.splitlines(), 1):
        st = raw.strip()
        if st.startswith("%{"):
            in_block = True
            continue
        if in_block:
            if st.startswith("%}"):
                in_block = False
            continue
        s = _m_strip_comment(raw)
        if "..." in s:
            k = s.find("...")
            buf.append(s[:k])
            if buf_line is None:
                buf_line = i
            continue
        if buf:
            buf.append(s)
            joined = " ".join(x.strip() for x in buf)
            buf, ln = [], buf_line
            buf_line = None
        else:
            joined, ln = s, i
        for piece in re.split(r"(?<!['\"]);|(?<!['\"]),(?=\s*[A-Za-z_]\w*\s*(?:=|\())", joined) if False else [joined]:
            for stmt in _m_split_semicolons(piece):
                if stmt.strip():
                    out.append((ln, stmt.strip()))
    return out


def _m_split_semicolons(s):
    out, q, depth, cur, i = [], None, 0, [], 0
    while i < len(s):
        c = s[i]
        if q:
            cur.append(c)
            if c == q:
                q = None
        elif c == "'" and (i == 0 or not (s[i - 1].isalnum() or s[i - 1] in "_)]}'\"")):
            q = "'"
            cur.append(c)
        elif c == '"':
            q = '"'
            cur.append(c)
        elif c in "([{":
            depth += 1
            cur.append(c)
        elif c in ")]}":
            depth -= 1
            cur.append(c)
        elif c == ";" and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(c)
        i += 1
    out.append("".join(cur))
    return out


def scan_matlab(text):
    evs = []
    conv = ExprToTemplate("matlab")
    for lineno, s in _m_statements(text):
        if not s or s.startswith(("function", "end", "if ", "for ", "while ", "switch", "case", "else", "try", "catch", "return")):
            if not s.startswith(("if ", "for ", "while ")):
                continue
        # command form: load f / cd f / addpath f / run f / save f
        m = re.match(r"(load|cd|addpath|run|save|diary|type|edit|open)\s+([^\s=(]\S*)\s*$", s)
        if m and not re.match(r"[=(]", s[len(m.group(1)):].strip()[:1] or "x"):
            cmd, tok = m.group(1), m.group(2).strip().rstrip(";")
            if tok.startswith("-"):
                continue
            t = _strip_quotes(tok)
            if cmd == "cd":
                evs.append(Ev("cd", lineno, tmpl=t, raw=s))
            elif cmd == "addpath":
                evs.append(Ev("ref", lineno, cmd="addpath", kind2="dir", tmpl=t, raw=s))
            elif cmd in ("load", "run", "type", "open"):
                evs.append(Ev("ref", lineno, cmd=cmd, kind2="script" if cmd == "run" else "input", tmpl=t, raw=s))
            elif cmd in ("save", "diary"):
                evs.append(Ev("ref", lineno, cmd=cmd, kind2="output", tmpl=t, raw=s))
            continue
        m = re.fullmatch(r"([A-Za-z_]\w*)\s*;?", s)
        if m and m.group(1) not in ("end", "return", "break", "continue", "clc", "clear", "close", "hold", "figure", "clf", "tic", "toc", "pause", "drawnow", "else", "try", "catch", "keyboard", "dbstop", "warning", "beep", "more", "format", "shg", "cla", "grid", "box", "axis", "colorbar", "legend", "diary", "pkg", "disp"):
            evs.append(Ev("ref", lineno, cmd="call", kind2="script", tmpl=m.group(1) + ".m", raw=s))
            continue
        m = re.match(r"([A-Za-z_]\w*)\s*=\s*(.+)$", s)
        if m and not re.match(r"(if|for|while|switch)\b", s):
            name, rhs = m.group(1), m.group(2).strip().rstrip(";").strip()
            t = conv.convert(rhs)
            if t is not None and (re.search(r"[/\\.]", t) or "{" in t):
                if not re.fullmatch(r"\{[A-Za-z_][\w.]*\}", t) or re.search(r"[/\\.]", t):
                    evs.append(Ev("define", lineno, name=name, scope="local", tmpl=t))
        for fn, args in _calls(s, ("cd",)):
            if args:
                t = conv.convert(args[0])
                if t is not None:
                    evs.append(Ev("cd", lineno, tmpl=t, raw=s))
        for fn, args in _calls(s, ("addpath", "genpath", "rmpath", "path")):
            for a in args:
                t = conv.convert(a)
                if t is not None and not re.fullmatch(r"'-\w+'", a):
                    evs.append(Ev("ref", lineno, cmd="addpath", kind2="dir", tmpl=t, raw=s))
        for fn, args in _calls(s, M_INPUT_FNS):
            if not args:
                continue
            if fn == "exist" and not (len(args) > 1 and re.search(r"'(file|dir)'", args[1])):
                continue
            if fn == "fopen" and len(args) > 1 and re.search(r"'[waAW]", args[1]):
                t = conv.convert(args[0])
                if t is not None:
                    evs.append(Ev("ref", lineno, cmd="fopen", kind2="output", tmpl=t, raw=s))
                continue
            t = conv.convert(args[0])
            if t is None:
                continue
            k2 = "script" if fn == "run" else ("dir" if fn in ("dir", "ls") or (fn == "exist" and "'dir'" in (args[1] if len(args) > 1 else "")) else "input")
            evs.append(Ev("ref", lineno, cmd=fn, kind2=k2, tmpl=t, raw=s))
        for fn, args in _calls(s, M_OUTPUT_FNS):
            if not args:
                continue
            if fn == "fprintf":
                continue
            if fn == "print":
                pa = [a for a in args if not re.match(r"['\"]-", a) and not re.match(r"[A-Za-z_]\w*$", a)]
                if not pa:
                    continue
                t = conv.convert(pa[-1])
            elif fn == "saveas" and len(args) > 1:
                t = conv.convert(args[1])
            elif fn in ("exportgraphics", "writetable", "writematrix", "writecell", "imwrite", "hgexport", "writetimetable") and len(args) > 1:
                t = conv.convert(args[1])
            else:
                t = conv.convert(args[0])
            if t is not None:
                evs.append(Ev("ref", lineno, cmd=fn, kind2="outdir" if fn == "mkdir" else "output", tmpl=t, raw=s))
    return evs


# ----------------------------------------------------------------------------------------------
# Julia scanner
# ----------------------------------------------------------------------------------------------
JL_INPUT_FNS = ("CSV.read", "CSV.File", "read", "readdlm", "load", "JLD2.load", "JLD.load", "FileIO.load",
                "open", "readlines", "readtable", "XLSX.readxlsx", "XLSX.readtable", "XLSX.readdata",
                "DelimitedFiles.readdlm", "readdir", "isfile", "isdir", "ispath", "StatFiles.load",
                "Feather.read", "Parquet.read_parquet", "JSON.parsefile", "TOML.parsefile", "MAT.matread",
                "matread", "NPZ.npzread", "npzread", "readxlsx", "readtable", "deserialize", "Serialization.deserialize",
                "DataFrame")
JL_OUTPUT_FNS = ("CSV.write", "writedlm", "save", "JLD2.save", "FileIO.save", "savefig", "write", "mkpath",
                 "mkdir", "serialize", "XLSX.writetable", "matwrite", "npzwrite", "Plots.savefig", "PyPlot.savefig", "jldsave")


def scan_julia(text):
    evs = []
    conv = ExprToTemplate("julia")
    body = re.sub(r"#=.*?=#", "", text, flags=re.S)
    for lineno, raw in enumerate(body.splitlines(), 1):
        s = _r_strip_comment(raw).strip()
        if not s:
            continue
        m = re.match(r"(?:const\s+|global\s+)?([A-Za-z_]\w*)\s*=(?!=)\s*(.+)$", s)
        if m and not re.match(r"(if|for|while|function)\b", s):
            t = conv.convert(m.group(2))
            if t is not None and (re.search(r"[/\\.]", t) or "{" in t) and not re.fullmatch(r"\{[\w.]+\}", t):
                evs.append(Ev("define", lineno, name=m.group(1), scope="local", tmpl=t))
        for fn, args in _calls(s, ("cd",)):
            if args:
                t = conv.convert(args[0])
                if t is not None:
                    evs.append(Ev("cd", lineno, tmpl=t, raw=s))
        for fn, args in _calls(s, ("include",)):
            if args:
                t = conv.convert(args[0])
                if t is not None:
                    if not (t.startswith("{") or _is_abs_external(t)):
                        t = "{__scriptdir__}/" + t
                    evs.append(Ev("ref", lineno, cmd="include", kind2="script", tmpl=t, raw=s))
        for m2 in re.finditer(r"(?<![\w.])([A-Za-z_][\w.]*)\s*\(", s):
            fn = m2.group(1)
            base = fn.split(".")[-1]
            if fn in JL_INPUT_FNS or (base in JL_INPUT_FNS and base not in ("read", "load", "open", "write", "save", "DataFrame")) or fn in JL_OUTPUT_FNS or (base in JL_OUTPUT_FNS and base not in ("write", "save")):
                inner, _ = _balanced(s, m2.end() - 1)
                args = _split_args(inner)
                if not args:
                    continue
                if fn == "DataFrame":
                    continue
                t = conv.convert(args[-1] if base == "savefig" else args[0])
                if t is None:
                    continue
                if fn in JL_OUTPUT_FNS or base in JL_OUTPUT_FNS:
                    k2 = "outdir" if base in ("mkpath", "mkdir") else "output"
                elif base in ("readdir", "isdir"):
                    k2 = "dir"
                else:
                    k2 = "input"
                if base == "open" and len(args) > 1 and re.search(r"\"[wa]", args[1]):
                    k2 = "output"
                evs.append(Ev("ref", lineno, cmd=fn, kind2=k2, tmpl=t, raw=s))
            elif fn in ("load", "read", "open") and base == fn:
                inner, _ = _balanced(s, m2.end() - 1)
                args = _split_args(inner)
                if args:
                    t = conv.convert(args[0])
                    if t is not None and (re.search(r"[/.]", t) or "{" in t):
                        k2 = "output" if fn == "open" and len(args) > 1 and re.search(r"\"[wa]", args[1]) else "input"
                        evs.append(Ev("ref", lineno, cmd=fn, kind2=k2, tmpl=t, raw=s))
    return evs


# ----------------------------------------------------------------------------------------------
# Fortran / C scanners
# ----------------------------------------------------------------------------------------------
def scan_fortran(text):
    evs = []
    lines = text.splitlines()
    joined, i = [], 0
    while i < len(lines):
        raw = lines[i]
        ln = i + 1
        s = raw.split("!", 1)[0] if not re.search(r"['\"][^'\"]*!", raw) else raw
        st = s.strip()
        i += 1
        if not st or st.startswith(("c", "C", "*")) and len(raw) > 0 and raw[0] in "cC*":
            continue
        while st.endswith("&") and i < len(lines):
            nxt = lines[i].split("!", 1)[0].strip().lstrip("&")
            st = st[:-1] + nxt
            i += 1
        joined.append((ln, st))
    for ln, st in joined:
        m = re.search(r"(?i)\bopen\s*\(", st)
        if m:
            inner, _ = _balanced(st, m.end() - 1)
            args = _split_args(inner)
            fpath, status, action = None, "", ""
            for a in args:
                ma = re.match(r"(?i)\s*(file|status|action)\s*=\s*(.+)$", a)
                if ma:
                    v = ma.group(2).strip()
                    if ma.group(1).lower() == "file":
                        fpath = v
                    elif ma.group(1).lower() == "status":
                        status = _strip_quotes(v).lower()
                    else:
                        action = _strip_quotes(v).lower()
            if fpath is not None:
                t = ExprToTemplate("julia").convert(fpath.replace("//", "*").replace("trim(", "(").replace("adjustl(", "("))
                if t is None:
                    t = "{%s}" % fpath if re.fullmatch(r"[A-Za-z_]\w*", fpath) else None
                if t is not None:
                    if status in ("new", "replace", "scratch") or action == "write":
                        k2 = "output"
                    elif status == "old" or action == "read":
                        k2 = "input"
                    else:
                        k2 = "io"
                    evs.append(Ev("ref", ln, cmd="open", kind2=k2, tmpl=t, raw=st))
            continue
        m = re.match(r"(?i)\s*include\s+['\"]([^'\"]+)['\"]", st)
        if m:
            evs.append(Ev("ref", ln, cmd="include", kind2="script", tmpl="{__scriptdir__}/" + m.group(1), raw=st))
            continue
        m = re.match(r"(?i)\s*(?:character[^:]*::\s*)?([A-Za-z_]\w*)\s*=\s*(['\"][^'\"]*['\"])\s*$", st)
        if m:
            t = _strip_quotes(m.group(2))
            if re.search(r"[/\\.]", t):
                evs.append(Ev("define", ln, name=m.group(1), scope="local", tmpl=t))
    return evs


def scan_c(text):
    evs = []
    body = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    for ln, raw in enumerate(body.splitlines(), 1):
        s = raw.split("//", 1)[0].strip()
        if not s:
            continue
        m = re.match(r"#\s*include\s+\"([^\"]+)\"", s)
        if m:
            evs.append(Ev("ref", ln, cmd="include", kind2="script", tmpl="{__scriptdir__}/" + m.group(1), raw=s))
            continue
        for m in re.finditer(r"\bfopen(?:_s)?\s*\(", s):
            inner, _ = _balanced(s, m.end() - 1)
            args = _split_args(inner)
            if len(args) >= 2:
                path_arg = args[1] if "fopen_s" in m.group(0) else args[0]
                mode_arg = args[2] if "fopen_s" in m.group(0) else args[1]
                t = ExprToTemplate("python").convert(path_arg)
                if t is None and re.fullmatch(r"[A-Za-z_]\w*", path_arg.strip()):
                    t = "{%s}" % path_arg.strip()
                if t is not None:
                    k2 = "output" if re.search(r"\"[wa]", mode_arg) else "input"
                    evs.append(Ev("ref", ln, cmd="fopen", kind2=k2, tmpl=t, raw=s))
        for m in re.finditer(r"\b(ifstream|ofstream|fstream)\s+\w+\s*\(", s):
            inner, _ = _balanced(s, m.end() - 1)
            args = _split_args(inner)
            if args:
                t = ExprToTemplate("python").convert(args[0])
                if t is None and re.fullmatch(r"[A-Za-z_]\w*", args[0].strip()):
                    t = "{%s}" % args[0].strip()
                if t is not None:
                    evs.append(Ev("ref", ln, cmd=m.group(1), kind2="output" if m.group(1) == "ofstream" else "input", tmpl=t, raw=s))
        m = re.match(r"(?:const\s+)?(?:char|std::string|string)\s*\*?\s*([A-Za-z_]\w*)(?:\[\d*\])?\s*=\s*\"([^\"]*)\"", s)
        if m and re.search(r"[/\\.]", m.group(2)):
            evs.append(Ev("define", ln, name=m.group(1), scope="local", tmpl=m.group(2)))
    return evs


SCANNERS = {"stata": scan_stata, "r": scan_r, "python": scan_python, "matlab": scan_matlab,
            "julia": scan_julia, "fortran": scan_fortran, "c": scan_c}


def scan_file(path, engine):
    """Scan one script. A scanner exception -- RecursionError included -- PROPAGATES: the caller
    records it as a scan-error gap. Returning [] here would read as a script that references nothing,
    i.e. a clean one."""
    if engine == "python" and path.lower().endswith(".ipynb"):
        text = _ipynb_code(path)
    else:
        text = _read_text(path)
    return SCANNERS[engine](text)


# ----------------------------------------------------------------------------------------------
# Resolution
# ----------------------------------------------------------------------------------------------
class Ref:
    __slots__ = ("file", "line", "engine", "cmd", "kind", "raw", "tmpl", "expanded", "status",
                 "resolved", "candidates", "cand_files", "root_var", "root_rel", "note", "entry", "n_matched",
                 "enum_capped")

    def __init__(self, file, line, engine, cmd, kind, raw, tmpl, entry):
        self.file, self.line, self.engine, self.cmd, self.kind, self.raw = file, line, engine, cmd, kind, raw
        self.tmpl, self.entry = tmpl, entry
        self.enum_capped = False      # a loop the template enumerates had more values than MAX_ENUM
        self.expanded = None
        self.status = None
        self.resolved = None
        self.candidates = []
        self.cand_files = {}
        self.root_var = None
        self.root_rel = None
        self.note = ""
        self.n_matched = 0

    def loc(self):
        return "%s:%d" % (self.file, self.line)

    def is_input(self):
        return self.kind in ("input", "script", "dir", "io")

    def to_dict(self):
        return {"file": self.file, "line": self.line, "engine": self.engine, "cmd": self.cmd,
                "kind": self.kind, "raw": self.raw, "template": self.tmpl, "expanded": self.expanded,
                "status": self.status, "resolved": self.resolved, "candidates": self.candidates[:8],
                "root_var": self.root_var, "root_rel": self.root_rel, "entry": self.entry,
                "n_matched": self.n_matched, "note": self.note}


OFFSET_KINDS = ("none", "short", "long", "elsewhere", "foreign", "placeholder", "undeclared")


class RootVar:
    """A root the references hang on: a script variable (global/local), an entry script's
    implicit working directory (scope cwd), or a `cd` to a literal (scope cd)."""

    def __init__(self, engine, name, scope, key):
        self.engine, self.name, self.scope, self.key = engine, name, scope, key
        self.definitions = []        # (file, line, raw tmpl, tmpl in scope, entry)
        self.declared = None         # the definition template (may carry slots)
        self.declared_resolved = None  # archive-relative dir the declared template denotes
        self.placeholder = False
        self.proposed = None
        self.offset = None
        self.refs = []
        self.candidate_counts = {}
        self.n_resolved_under_proposed = 0
        self.default_dir = None      # cwd roots: the entry script's own directory

    def to_dict(self):
        vals = sorted(set(d[3] for d in self.definitions if d[3] is not None))
        return {"key": self.key, "engine": self.engine, "name": self.name, "scope": self.scope,
                "defined_at": ["%s:%d" % (f, l) for f, l, _, _, _ in self.definitions],
                "declared": self.declared, "declared_resolved": self.declared_resolved,
                "n_distinct_definitions": len(vals), "placeholder": self.placeholder,
                "proposed": self.proposed, "offset": self.offset,
                "n_refs": len(self.refs), "n_input_refs": sum(1 for r in self.refs if r.is_input()),
                "n_resolved_under_proposed": self.n_resolved_under_proposed,
                "candidates": sorted(self.candidate_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:6]}


def _is_abs_external(t):
    return bool(WIN_ABS_RE.match(t) or UNC_RE.match(t) or t.startswith(("/", "~")))


def _split_root(t):
    """'{name}/a/b' -> ('name', 'a/b'); a template with no leading slot -> (None, t)."""
    m = VAR_RE.match(t or "")
    if not m:
        return None, t
    rest = t[m.end():]
    return m.group(1), rest.lstrip("/\\")


def _norm_keep_dotdot(rel):
    """Fold '.' and interior '..' but keep leading '..' components."""
    parts = []
    for seg in _posix(rel).split("/"):
        if seg in ("", "."):
            continue
        if seg == ".." and parts and parts[-1] != "..":
            parts.pop()
        else:
            parts.append(seg)
    return "/".join(parts)


def _join_tmpl(base, rel):
    """Join a template base (may be '{x}/a' or a literal) with a relative path."""
    rel = _posix(rel)
    if not base:
        return _norm_keep_dotdot(rel)
    head, rest = _split_root(base)
    if head:
        return "{%s}" % head + ("/" + _norm_keep_dotdot((rest + "/" + rel) if rest else rel) if (rest or rel) else "")
    return _norm_keep_dotdot(base + "/" + rel)


class Resolver:
    """Simulates execution from each entry script, keeps every reference rooted on the variable
    it hangs on, and proposes each root from the archive directories that satisfy its
    references."""

    def __init__(self, index, scripts, archive_abs, engines=ENGINES):
        self.index = index
        self.scripts = scripts
        self.archive_abs = archive_abs
        self.engines = engines
        self.refs = []
        self.roots = {}
        self.outputs = set()
        self.visited_chain = set()
        self.done = set()
        self._anc_cache = {}
        self._here_root = None

    # -- catalogue -------------------------------------------------------------------------------
    def catalogue(self):
        for rel, (eng, evs) in self.scripts.items():
            for ev in evs:
                if ev.kind == "ref" and ev.kind2 == "output":
                    base = posixpath.basename(_posix(ev.tmpl or ""))
                    base = re.sub(r"\{[^}]*\}", "*", base)
                    if base and base != "*":
                        self.outputs.add(base.lower())
        for f in self.index.files:
            if f.lower().endswith(".rproj") or posixpath.basename(f) in (".here", "DESCRIPTION"):
                d = posixpath.dirname(f)
                if self._here_root is None or d.count("/") < self._here_root.count("/"):
                    self._here_root = d

    def entries(self):
        targets = set()
        for rel, (eng, evs) in self.scripts.items():
            for ev in evs:
                if ev.kind == "ref" and ev.kind2 == "script":
                    t = _norm_rel(re.sub(r"\{[^}]*\}", "", ev.tmpl or ""))
                    if t:
                        targets.add(posixpath.basename(t).lower())
                        if not posixpath.splitext(t)[1]:
                            targets.add(posixpath.basename(t).lower() + (".do" if eng == "stata" else ".m"))
        return [rel for rel in sorted(self.scripts) if posixpath.basename(rel).lower() not in targets]

    # -- roots -----------------------------------------------------------------------------------
    def _root(self, eng, name, scope, entry=None, file=None):
        # keys: cwd@<entry> | cd@<file>:<line> | <eng>.<name>#<entry> (a variable defined in that
        # entry's chain) | <eng>.<name>@<file> (a Stata local) | <eng>.<name> (used, never defined)
        if scope == "cwd":
            key = "cwd@%s" % entry
        elif scope == "cd":
            key = name
        elif scope == "local" and eng == "stata":
            key = "%s.%s@%s" % (eng, name, file)
        elif scope == "ref":
            if name in self.roots:
                key = name
            elif entry is not None and ("%s.%s#%s" % (eng, name, entry)) in self.roots:
                key = "%s.%s#%s" % (eng, name, entry)
            elif file is not None and ("%s.%s@%s" % (eng, name, file)) in self.roots:
                key = "%s.%s@%s" % (eng, name, file)
            else:
                key = "%s.%s" % (eng, name)
        else:
            key = "%s.%s#%s" % (eng, name, entry)
        rv = self.roots.get(key)
        if rv is None:
            rv = RootVar(eng, name, scope, key)
            self.roots[key] = rv
        return rv

    # -- simulation ------------------------------------------------------------------------------
    def run(self):
        self.catalogue()
        for e in self.entries():
            self._simulate(e, entry=e, env={}, cwd=None, depth=0, loops=[])
        for rel in sorted(self.scripts):
            if rel not in self.done:
                self._simulate(rel, entry=rel, env={}, cwd=None, depth=0, loops=[])
        self._propose()

    def _cwd_root(self, eng, entry):
        rv = self._root(eng, "__cwd__", "cwd", entry=entry)
        if rv.default_dir is None:
            rv.default_dir = posixpath.dirname(entry)
            rv.declared = rv.default_dir
            rv.definitions.append((entry, 0, "<the entry script's own directory>", rv.default_dir, entry))
        return rv

    def _simulate(self, rel, entry, env, cwd, depth, loops):
        if depth > MAX_CHAIN_DEPTH or (rel, entry) in self.visited_chain:
            return cwd
        self.visited_chain.add((rel, entry))
        self.done.add(rel)
        eng, evs = self.scripts[rel]
        env = dict(env)
        scriptdir = posixpath.dirname(rel)
        if cwd is None:
            cwd = "{%s}" % self._cwd_root(eng, entry).key
        loop_stack = list(loops)
        for ev in evs:
            if ev.kind == "define":
                t = self._subst_specials(ev.tmpl, scriptdir)
                if ("{%s}" % ev.name) in t:          # `global list "$list x"`: an accumulator, not a root
                    rv = self._root(eng, ev.name, ev.scope, entry=entry, file=rel)
                    rv.definitions.append((rel, ev.line, ev.tmpl, None, entry))
                    continue
                t = self._expand_nonroot(t, env, scriptdir)
                head, rest = _split_root(t)
                if head is None and not _is_abs_external(t) and not URL_RE.match(t) and not PLACEHOLDER_RE.search(t):
                    t = _join_tmpl(cwd, t)          # a relative literal is relative to the cwd here
                env[ev.name] = t
                rv = self._root(eng, ev.name, ev.scope, entry=entry, file=rel)
                rv.definitions.append((rel, ev.line, ev.tmpl, t, entry))
                if rv.declared is None:
                    rv.declared = t
            elif ev.kind == "loop":
                if ev.values is None and ev.tmpl:
                    vals = self._expand_nonroot(ev.tmpl, env, scriptdir)
                    vals = [] if VAR_RE.search(vals or "") else (vals or "").split()
                else:
                    vals = ev.values or []
                total = ev.n_values if ev.n_values is not None else len(vals)
                loop_stack.append((ev.name, vals[:MAX_ENUM], total))
            elif ev.kind == "endloop":
                if loop_stack:
                    loop_stack.pop()
            elif ev.kind == "cd":
                t = self._subst_specials(ev.tmpl, scriptdir)
                t = self._expand_nonroot(t, env, scriptdir)
                head, rest = _split_root(t)
                if head is None:
                    if _is_abs_external(t) or PLACEHOLDER_RE.search(t):
                        key = "cd@%s:%d" % (rel, ev.line)
                        rv = self._root(eng, key, "cd", entry=entry)
                        rv.definitions.append((rel, ev.line, ev.tmpl, t, entry))
                        rv.declared = t
                        new = "{%s}" % key
                    else:
                        new = _join_tmpl(cwd, t)
                else:
                    new = t
                r = Ref(rel, ev.line, eng, "cd", "dir", ev.raw, ev.tmpl, entry)
                self._classify(r, new, cwd, loop_stack, is_dir=True)
                self.refs.append(r)
                cwd = new
            elif ev.kind == "ref":
                r = Ref(rel, ev.line, eng, ev.cmd, ev.kind2, ev.raw, ev.tmpl, entry)
                t = self._subst_specials(ev.tmpl, scriptdir)
                t = self._expand_nonroot(t, env, scriptdir)
                self._classify(r, t, cwd, loop_stack, is_dir=(ev.kind2 in ("dir", "outdir")))
                self.refs.append(r)
                target = r.resolved
                if ev.kind2 == "script" and target is None and r.cand_files:
                    target = r.cand_files[r.candidates[0]]     # provisional: settled after the proposals
                if ev.kind2 == "script" and target and target in self.scripts:
                    sub_eng = self.scripts[target][0]
                    if sub_eng == eng:
                        sub_env = env
                        if eng == "stata":
                            sub_env = {k: v for k, v in env.items() if self._is_global(eng, k, entry)}
                        new_cwd = self._simulate(target, entry, sub_env, cwd, depth + 1, loop_stack)
                        if eng == "stata":
                            cwd = new_cwd
        return cwd

    def _is_global(self, eng, name, entry=None):
        rv = self.roots.get("%s.%s#%s" % (eng, name, entry)) or self.roots.get("%s.%s" % (eng, name))
        return rv is not None and rv.scope == "global"

    def _subst_specials(self, t, scriptdir):
        if t is None:
            return ""
        t = t.replace("{__scriptdir__}", "{__arch__}" + ("/" + scriptdir if scriptdir else ""))
        t = t.replace("{__here__}", "{here}")
        t = t.replace("{__cwd__}", "")
        return t

    def _expand_nonroot(self, t, env, scriptdir, depth=0, seen=frozenset()):
        """Substitute every slot except a leading one; a leading slot whose value is the WHOLE
        path (nothing after it) is substituted too. A name is substituted at most once along a
        chain (an accumulator macro such as `global list "$list x"` would otherwise double at every
        step), and a template past MAX_TEMPLATE_LEN is left as it is."""
        if depth > MAX_EXPAND_DEPTH or not t or len(t) > MAX_TEMPLATE_LEN:
            return t
        head, rest = _split_root(t)
        used = set()

        def rep(m):
            n = m.group(1)
            v = env.get(n)
            if v is None or n in seen or ("{%s}" % n) in v:
                return m.group(0)
            used.add(n)
            return v
        rest2 = VAR_RE.sub(rep, rest)
        if rest2 != rest and VAR_RE.search(rest2) and len(rest2) <= MAX_TEMPLATE_LEN:
            rest2 = self._expand_nonroot("{__x__}/" + rest2, env, scriptdir, depth + 1, seen | used)[len("{__x__}/"):]
        if head is None:
            return rest2
        if not rest2.strip("/") and head in env and env[head] is not None and head not in seen:
            val = env[head]
            vh, _ = _split_root(val)
            if ("{%s}" % head) in val:
                return "{%s}" % head
            if vh is not None or not (_is_abs_external(val) or PLACEHOLDER_RE.search(val) or URL_RE.match(val)):
                return self._expand_nonroot(val, env, scriptdir, depth + 1, seen | {head})
        return "{%s}" % head + ("/" + rest2 if rest2 else "")

    # -- classification --------------------------------------------------------------------------
    def _classify(self, r, t, cwd, loop_stack, is_dir):
        variants = [t]
        full = 1
        for name, vals, total in loop_stack:
            if ("{%s}" % name) in t and vals:
                full *= max(total, len(vals))
                variants = [v.replace("{%s}" % name, x) for v in variants for x in vals][:MAX_ENUM]
        r.expanded = t
        if full > len(variants):            # the loop(s) enumerate more values than the tool checked: a scan gap
            r.enum_capped = True
            r.note = "%d of %d enumerated values checked" % (len(variants), full)
        if r.kind in ("output", "outdir"):
            return self._classify_output(r, variants[0], cwd, is_dir)
        best, matched = None, 0
        for v in variants:
            r.root_var, r.root_rel = None, None
            st = self._lookup(r, v, cwd, is_dir) + (r.root_var, r.root_rel)
            if st[0].startswith("resolved") or st[0] == "misrooted":
                matched += 1
                if best is None or not (best[0].startswith("resolved") or best[0] == "misrooted"):
                    best = st
                elif st[0] == "misrooted" and best[0] == "misrooted":
                    for c, f in st[2].items():
                        best[2].setdefault(c, f)
            elif best is None or _rank(st[0]) < _rank(best[0]):
                best = st
        r.n_matched = matched
        status, resolved, cands, r.root_var, r.root_rel = best
        if len(variants) > 1 and matched:
            r.note = "%d/%d enumerated values shipped" % (matched, len(variants)) + \
                (" (%d of %d checked)" % (len(variants), full) if r.enum_capped else "")
        r.status, r.resolved = status, resolved
        r.cand_files = dict(cands) if isinstance(cands, dict) else {}
        r.candidates = sorted(r.cand_files, key=lambda d: (d.count("/"), d))[:MAX_CANDIDATES]
        r.cand_files = {d: r.cand_files[d] for d in r.candidates}
        if r.root_var:
            rv = self._root(r.engine, r.root_var, "ref", entry=r.entry, file=r.file)
            rv.refs.append(r)
            for c in r.candidates:
                rv.candidate_counts[c] = rv.candidate_counts.get(c, 0) + 1

    def _rel_to_archive(self, v):
        p = _posix(v)
        arch = _posix(self.archive_abs).rstrip("/") + "/"
        if p.startswith(arch):
            return _norm_rel(p[len(arch):])
        if p.rstrip("/") == arch.rstrip("/"):
            return ""
        m = re.search(r"(?:^|/)archive/(.+)$", p)
        if m and _is_abs_external(p):
            return _norm_rel(m.group(1))
        return None

    def _lookup(self, r, v, cwd, is_dir):
        """-> (status, resolved, {candidate dir: file}). Sets r.root_var / r.root_rel."""
        if v is None or not v.strip():
            return ("unresolved", None, {})
        v = _posix(v).strip()
        if URL_RE.match(v) or v.startswith(("/dev/", "pipe:", "stdin", "stdout", "con:", "nul")):
            return ("external", None, {})
        head, rest = _split_root(v)
        if head is None:
            arel = self._rel_to_archive(v)
            if arel is not None:
                r.note = "absolute path inside the staged archive"
                return self._direct(r, arel, is_dir)
            if _is_abs_external(v):
                parts = [p for p in _norm_rel(re.sub(r"^[A-Za-z]:", "", v)).split("/") if p and p != "~"]
                for k in range(len(parts), 0, -1):
                    tail = "/".join(parts[-k:])
                    cands = self._tail_candidates(r, tail, is_dir)
                    if cands:
                        r.root_rel = tail
                        r.note = "absolute path outside the archive; tail matched"
                        return ("misrooted", None, cands)
                return ("external", None, {})
            if PLACEHOLDER_RE.search(v):
                return ("dynamic", None, {})
            if cwd:
                v = _join_tmpl(cwd, v)
                head, rest = _split_root(v)
            if head is None:
                return self._direct(r, _norm_keep_dotdot(v), is_dir)
        if head == "__arch__":
            return self._direct(r, _norm_keep_dotdot(rest), is_dir)
        # rooted on a variable
        r.root_var = head
        rest = _norm_keep_dotdot(rest)
        r.root_rel = rest
        if VAR_RE.search(rest):
            return self._pattern(r, rest, is_dir)
        if not rest:
            return ("resolved", None, {})       # the root itself (`cd "$root"`)
        cands = self._tail_candidates(r, rest, is_dir)
        if cands:
            return ("misrooted", None, cands)
        if self._produced(rest):
            return ("produced", None, {})
        return ("unresolved", None, {})

    def _spellings(self, r, rel, is_dir):
        """[(spelling, kind)]: as written, with the engine-implied extension, alternates."""
        out = [(rel, "exact")]
        if is_dir:
            return out
        ext = posixpath.splitext(rel)[1].lower()
        imp = IMPLIED_EXT.get((r.engine, r.cmd))
        if imp is None and r.engine == "stata" and r.cmd in STATA_USING_CMDS + ("using",):
            imp = ".dta"
        if not ext and imp:
            out.append((rel + imp, "implied"))
        if ext in ALT_EXTS:
            out.extend((rel[:-len(ext)] + a, "alt") for a in ALT_EXTS[ext])
        return out

    def _status_for(self, r, wanted, actual):
        """resolved / resolved-case / resolved-ext for an archive member found for `wanted`."""
        for sp, kind in self._spellings(r, wanted, False):
            if actual == sp:
                return "resolved" if kind in ("exact", "implied") else "resolved-ext"
            if actual.lower() == sp.lower():
                return "resolved-case"
        return "resolved-ext"

    def _kth_ancestor(self, d, k):
        for _ in range(k):
            d = posixpath.dirname(d)
        return d

    def _tail_candidates(self, r, rel, is_dir):
        """{candidate root dir: archive member} for every archive member ending in `rel`
        (leading '..' components shift the candidate up the tree)."""
        parts = rel.split("/")
        k = 0
        while parts and parts[0] == "..":
            parts.pop(0)
            k += 1
        tail = "/".join(parts)
        if not tail:
            return {}
        out = {}
        scriptdir = posixpath.dirname(r.file)
        for sp, _kind in self._spellings(r, tail, is_dir):
            hits = self.index.dirs_containing_dir(sp) if is_dir else self.index.dirs_containing(sp)
            for base in hits[:MAX_CANDIDATES]:
                member = _norm_rel(base + "/" + sp) if base else sp
                member = self.index.ci(member) or member
                if k == 0:
                    out.setdefault(base, member)
                else:
                    # the directories whose k-th ancestor is `base`: the script's own directory (and its
                    # ancestors) first, then the shallowest -- capped, or a large tree fans out per reference
                    own = [d for d in (scriptdir, posixpath.dirname(scriptdir)) if d and self._kth_ancestor(d, k) == base and d != base]
                    for d in own:
                        out.setdefault(d, member)
                    if len(out) < MAX_CANDIDATES:
                        for d in self._dirs_under(base, k):
                            if d in out:
                                continue
                            out.setdefault(d, member)
                            if len(out) >= MAX_CANDIDATES:
                                break
            if out:
                break
        return out

    def _dirs_under(self, base, k):
        """Directories exactly k levels below `base`, shallowest-first order (cached per (base, k))."""
        key = (base, k)
        if key not in self._anc_cache:
            depth = (base.count("/") + 1 if base else 0) + k
            self._anc_cache[key] = sorted((d for d in self.index.dirs if d and d.count("/") + 1 == depth and self._kth_ancestor(d, k) == base),
                                          key=lambda d: (d.count("/"), d))
        return self._anc_cache[key]

    def _direct(self, r, rel, is_dir):
        for sp, kind in self._spellings(r, rel, is_dir):
            if (self.index.is_dir(sp) if is_dir else self.index.is_file(sp)):
                return ("resolved" if kind in ("exact", "implied") else "resolved-ext", sp, {})
            ci = self.index.ci(sp)
            if ci and (self.index.is_dir(ci) if is_dir else self.index.is_file(ci)):
                return ("resolved-case", ci, {})
        if rel == "" and is_dir:
            return ("resolved", "", {})
        for sp, _kind in self._spellings(r, rel, is_dir):
            cands = self._tail_candidates(r, sp, is_dir)
            if cands:
                r.root_rel = sp
                return ("misrooted", None, cands)
        base = posixpath.basename(rel)
        if base and base != rel:
            cands = self._tail_candidates(r, base, is_dir)
            if cands:
                r.root_rel = base
                r.note = "only the basename was found"
                return ("misrooted", None, cands)
        if self._produced(rel):
            return ("produced", None, {})
        return ("unresolved", None, {})

    def _pattern(self, r, rest, is_dir):
        pat = _norm_rel(VAR_RE.sub("*", rest))
        if not pat.strip("*/"):
            return ("dynamic", None, {})
        hits = self.index.glob("*/" + pat) + self.index.glob(pat)
        if not hits and not posixpath.splitext(pat)[1] and r.engine in ("stata", "matlab"):
            imp = ".dta" if r.engine == "stata" else ".mat"
            hits = self.index.glob("*/" + pat + imp) + self.index.glob(pat + imp)
        if hits:
            r.n_matched = len(hits)
            r.note = "pattern: %d shipped members match" % len(hits)
            hits = hits[:MAX_PATTERN_HITS]
            fixed = pat.split("*")[0]
            out = {}
            for h in hits:
                idx = h.lower().rfind(fixed.lower()) if fixed else -1
                d = h[:idx].rstrip("/") if idx >= 0 else posixpath.dirname(h)
                out.setdefault(d, h)
            return ("misrooted", None, out)
        if self._produced(pat):
            return ("produced", None, {})
        return ("dynamic", None, {})

    def _produced(self, rel):
        base = posixpath.basename(rel).lower()
        if not base:
            return False
        if base in self.outputs:
            return True
        for o in self.outputs:
            if "*" in o and fnmatch.fnmatchcase(base, o):
                return True
            if "*" in base and fnmatch.fnmatchcase(o, base):
                return True
        stem = posixpath.splitext(base)[0]
        return (stem + ".dta") in self.outputs or (stem + ".mat") in self.outputs or stem in self.outputs

    def _classify_output(self, r, v, cwd, is_dir):
        d = v if is_dir else posixpath.dirname(_posix(v))
        head, rest = _split_root(d)
        if head == "__arch__":
            head, d = None, _norm_keep_dotdot(rest)
            cwd = None
        if head is None:
            arel = self._rel_to_archive(d) if d else ""
            if arel is None:
                if _is_abs_external(d) or PLACEHOLDER_RE.search(d):
                    r.status = "output"
                    r.note = "output directory outside the archive"
                    return
                d = _join_tmpl(cwd, d) if cwd else _norm_keep_dotdot(d)
                head, rest = _split_root(d)
                arel = None if head else d
            if head is None:
                if arel == "" or self.index.is_dir(arel) or (self.index.ci(arel) in self.index.dirs):
                    r.status = "output"
                else:
                    r.status = "output-dir-missing"
                    r.resolved = arel
                    r.note = "the code writes into a directory the archive does not ship (mkdir)"
                return
        r.root_var = head
        r.root_rel = _norm_keep_dotdot(rest)
        r.status = "output"
        rv = self._root(r.engine, head, "ref", entry=r.entry, file=r.file)
        rv.refs.append(r)

    # -- proposals -------------------------------------------------------------------------------
    def _propose(self):
        roots = list(self.roots.values())
        # 1. proposals from the input references
        for rv in roots:
            inputs = [r for r in rv.refs if r.is_input()]
            counts = {}
            for r in inputs:
                for c in r.candidates:
                    counts[c] = counts.get(c, 0) + 1
            rv.candidate_counts = counts
        # 2. declared dirs, iterated so chained definitions can use other roots' proposals
        for _ in range(4):
            for rv in roots:
                rv.declared_resolved = self._declared_dir(rv)
            for rv in roots:
                self._pick(rv)
        # 3. offsets and reference resolution under the proposals
        for rv in roots:
            self._offset(rv)
            for r in rv.refs:
                self._settle(r, rv)

    def _pick(self, rv):
        counts = rv.candidate_counts
        if counts:
            best_n = max(counts.values())
            best = [c for c, n in counts.items() if n == best_n]
            if rv.declared_resolved in best:
                rv.proposed = rv.declared_resolved
            elif rv.default_dir in best:
                rv.proposed = rv.default_dir
            else:
                defdirs = set(posixpath.dirname(d[0]) for d in rv.definitions)
                pref = [c for c in best if c in defdirs]
                rv.proposed = sorted(pref or best, key=lambda d: (d.count("/"), d))[0]
            rv.n_resolved_under_proposed = sum(1 for r in rv.refs if r.is_input() and rv.proposed in r.candidates)
        elif rv.declared_resolved is not None:
            rv.proposed = rv.declared_resolved
        elif rv.scope == "cwd":
            rv.proposed = rv.default_dir

    def _offset(self, rv):
        if rv.proposed is None:
            rv.offset = None
        elif rv.declared is None:
            rv.offset = "undeclared"
        elif rv.declared_resolved is None:
            rv.offset = "placeholder" if rv.placeholder else ("foreign" if (_is_abs_external(rv.declared) or URL_RE.match(rv.declared)) else "undeclared")
        elif rv.declared_resolved == rv.proposed:
            rv.offset = "none"
        elif rv.declared_resolved == "" or rv.proposed.startswith(rv.declared_resolved + "/"):
            rv.offset = "short"
        elif rv.proposed == "" or rv.declared_resolved.startswith(rv.proposed + "/"):
            rv.offset = "long"
        else:
            rv.offset = "elsewhere"

    def _settle(self, r, rv):
        if r.kind in ("output", "outdir"):
            if rv.proposed is None:
                return
            d = _norm_rel(rv.proposed + "/" + (r.root_rel or "")) if r.root_rel else rv.proposed
            if d == "" or self.index.is_dir(d) or (self.index.ci(d) in self.index.dirs):
                r.status = "output"
            else:
                r.status = "output-dir-missing"
                r.resolved = d
                r.note = "the code writes into a directory the archive does not ship (mkdir)"
            return
        if r.status != "misrooted":
            if r.status == "resolved" and r.resolved is None and rv.proposed is not None:
                r.resolved = rv.proposed
            return
        if rv.proposed is not None and rv.proposed in r.cand_files:
            r.resolved = r.cand_files[rv.proposed]
            wanted = _norm_rel(rv.proposed + "/" + (r.root_rel or ""))
            r.status = self._status_for(r, wanted, r.resolved) if r.kind != "dir" else "resolved"
        elif r.cand_files:
            first = r.candidates[0]
            r.resolved = r.cand_files[first]
            r.status = "resolved-elsewhere"

    def _declared_dir(self, rv):
        declared = rv.declared
        if declared is None:
            return None
        d = _posix(declared).strip()
        if rv.scope == "cwd":
            return rv.default_dir
        if PLACEHOLDER_RE.search(d):
            rv.placeholder = True
            d2 = re.sub(r"^\.\.\.[/\\]?", "", d)
            d2 = re.sub(r"<[^>]*>[/\\]?", "", d2)
            d2 = re.sub(r"(?i)(path[_ ]?to|/path/to|YOUR[_ ]\w*|INSERT\w*|XXX+|change[_ ]?me|set[_ ]?this|TODO)[/\\]?", "", d2)
            d2 = VAR_RE.sub("", d2)
            d2 = _norm_rel(d2)
            if not d2:
                return None
            return self._dir_by_tail(d2)
        head, rest = _split_root(d)
        if head == "__arch__":
            head, d = None, _norm_keep_dotdot(rest)
        if head is not None:
            entry = rv.definitions[0][4] if rv.definitions else None
            other = (self.roots.get(head) or self.roots.get("%s.%s#%s" % (rv.engine, head, entry))
                     or self.roots.get("%s.%s@%s" % (rv.engine, head, rv.definitions[0][0] if rv.definitions else None))
                     or self.roots.get("%s.%s" % (rv.engine, head)))
            base = None
            if other is not None and other is not rv:
                base = other.proposed if other.proposed is not None else other.declared_resolved
            if base is None:
                return self._dir_by_tail(_norm_rel(VAR_RE.sub("", rest))) if rest else None
            full = _norm_keep_dotdot(base + "/" + rest) if rest else base
            if full.startswith(".."):
                return None
            if full == "" or self.index.is_dir(full):
                return full
            ci = self.index.ci(full)
            return ci if ci in self.index.dirs else self._dir_by_tail(full)
        arel = self._rel_to_archive(d)
        if arel is not None:
            if arel == "" or self.index.is_dir(arel):
                return arel
            ci = self.index.ci(arel)
            return ci if ci in self.index.dirs else None
        if _is_abs_external(d):
            parts = [p for p in _norm_rel(re.sub(r"^[A-Za-z]:", "", d)).split("/") if p and p != "~"]
            for k in range(len(parts), 0, -1):
                tail = "/".join(parts[-k:])
                cands = self.index.dirs_containing_dir(tail)
                if cands:
                    return _norm_rel(cands[0] + "/" + tail)
            return None
        rel = _norm_keep_dotdot(d)
        if rel.startswith(".."):
            return None
        if rel == "" or self.index.is_dir(rel):
            return rel
        ci = self.index.ci(rel)
        if ci in self.index.dirs:
            return ci
        return self._dir_by_tail(rel)

    def _dir_by_tail(self, rel):
        if not rel:
            return None
        if self.index.is_dir(rel):
            return rel
        ci = self.index.ci(rel)
        if ci in self.index.dirs:
            return ci
        cands = self.index.dirs_containing_dir(rel)
        if cands:
            return _norm_rel(cands[0] + "/" + rel)
        parts = rel.split("/")
        for k in range(len(parts) - 1, 0, -1):
            tail = "/".join(parts[-k:])
            cands = self.index.dirs_containing_dir(tail)
            if cands:
                return _norm_rel(cands[0] + "/" + tail)
        return None


def _rank(status):
    order = ["resolved", "resolved-case", "resolved-ext", "misrooted", "produced", "dynamic", "external", "unresolved"]
    return order.index(status) if status in order else 99


# ----------------------------------------------------------------------------------------------
# Plan
# ----------------------------------------------------------------------------------------------
class Plan:
    def __init__(self, case_dir, archive_dir, scripts_dir, resolver, index, n_scripts, engines):
        self.case_dir = case_dir
        self.archive_dir = archive_dir
        self.scripts_dir = scripts_dir
        self.res = resolver
        self.index = index
        self.n_scripts = n_scripts
        self.engines = engines
        self.generated = _utcnow()
        self.skipped_scripts = []      # (rel, bytes): over MAX_SCRIPT_BYTES, never scanned
        self.scan_errors = []          # (rel, error): the scanner raised; that script's references are unknown
        self.truncated_scripts = []    # (rel, n_events): events past MAX_EVENTS_PER_FILE dropped
        self.missing_scripts = []      # (rel, why): the index names a script the tree holds no readable file for
        self.walk_truncated_dirs = []  # directories the walk did not descend into (--max-depth): unscanned, unindexed
        self.degraded_scripts = []     # (rel, why): the parser rejected the script; the line scanner ran instead
        self.walk_errors = []          # (rel, error): a directory the walk could not list / an entry it could not read

    @property
    def refs(self):
        return self.res.refs

    @property
    def roots(self):
        return self.res.roots

    def unresolved(self):
        return [r for r in self.refs if r.status in ("unresolved", "dynamic") and r.kind in ("input", "script", "dir")]

    def scan_gaps(self):
        """Every reason the scan is INCOMPLETE. A plan with a gap can still prove an unresolved
        reference, but it can never clear a deposit: a script the tool did not read (too
        large, no engine recognised, a scanner exception, named by the index but not a readable file
        on disk, below a walk stopped at --max-depth or a directory the walk could not list), did not
        read the way the engine reads it (a
        python script the parser rejected, read by the line scanner instead) or did not read to the
        end (the per-file event cap, a loop enumeration cap) may name the very input that is not
        shipped. `--check` fails on any gap; `apply()` refuses unless partial=True."""
        out = []
        if self.n_scripts == 0:
            out.append({"class": "no-scripts", "file": None,
                        "detail": "no script of engines %s under %s" % (
                            ",".join(self.engines), os.path.relpath(self.scripts_dir, self.case_dir))})
        for rel, size in self.skipped_scripts:
            out.append({"class": "skipped-script", "file": rel,
                        "detail": "%d bytes > MAX_SCRIPT_BYTES %d; not scanned" % (size, MAX_SCRIPT_BYTES)})
        for rel, why in self.missing_scripts:
            out.append({"class": "missing-script", "file": rel, "detail": "%s; not scanned" % why})
        if self.walk_truncated_dirs:
            n = len(self.walk_truncated_dirs)
            out.append({"class": "walk-truncated", "file": self.walk_truncated_dirs[0],
                        "detail": "%d director%s at --max-depth not descended into (scripts and members below are unknown)%s" % (
                            n, "y" if n == 1 else "ies",
                            ("; also " + ", ".join(self.walk_truncated_dirs[1:4]) + (" ..." if n > 4 else "")) if n > 1 else "")})
        for rel, err in self.walk_errors:
            out.append({"class": "walk-error", "file": rel,
                        "detail": "the walk could not read it (%s): scripts and members below are unknown" % err})
        for rel, err in self.scan_errors:
            out.append({"class": "scan-error", "file": rel, "detail": err})
        for rel, why in self.degraded_scripts:
            out.append({"class": "scan-degraded", "file": rel,
                        "detail": "parser rejected the script, line scanner ran instead (a call split across lines or a path "
                                  "built in an expression is not seen): %s" % why})
        for rel, n in self.truncated_scripts:
            out.append({"class": "truncated-scan", "file": rel,
                        "detail": "%d events, only the first %d kept (MAX_EVENTS_PER_FILE)" % (n, MAX_EVENTS_PER_FILE)})
        for r in self.refs:
            if r.enum_capped:
                out.append({"class": "enumeration-capped", "file": r.loc(),
                            "detail": "loop enumeration capped at %d values (MAX_ENUM): %s" % (MAX_ENUM, r.note)})
        return out

    def scan_complete(self):
        return not self.scan_gaps()

    def blockers(self):
        """What `--check` reports and `apply()` refuses on: the scan gaps, then every unresolved input
        reference. Empty means the deposit is confirmed: every script was read to the end and every
        input reference resolves (directly, via a proposal, or as produced)."""
        return self.scan_gaps() + [{"class": "unresolved", "file": r.loc(),
                                    "detail": "%s %s  %s  [%s]%s" % (r.engine, r.cmd, r.expanded, r.status,
                                                                     (" " + r.note) if r.note else "")}
                                   for r in self.unresolved()]

    def offsets(self):
        """Roots whose declared value and proposed value differ (the staging-defect classes)."""
        return [rv for rv in self.roots.values() if rv.offset in ("short", "long", "elsewhere") and rv.refs]

    def unstaged_roots(self):
        """Roots the code never pins to a shipped directory (placeholder / foreign / undeclared)."""
        return [rv for rv in self.roots.values() if rv.offset in ("placeholder", "foreign", "undeclared") and rv.proposed is not None and rv.refs]

    def _root_base(self, r):
        if r.root_var:
            rv = (self.roots.get(r.root_var) or self.roots.get("%s.%s#%s" % (r.engine, r.root_var, r.entry))
                  or self.roots.get("%s.%s@%s" % (r.engine, r.root_var, r.file))
                  or self.roots.get("%s.%s" % (r.engine, r.root_var)))
            return rv.proposed if rv and rv.proposed is not None else None
        return None

    def symlinks(self):
        out, seen = [], set()
        for r in self.refs:
            if not r.is_input() or not r.resolved:
                continue
            base = self._root_base(r)
            if r.status == "resolved-elsewhere":
                link = _norm_rel(((base or "") + "/" + (r.root_rel or posixpath.basename(r.resolved))))
                reason = "resolves only under another archive directory"
            elif r.status in ("resolved-case", "resolved-ext"):
                if r.root_rel is not None and base is not None:
                    link = _norm_rel((base or "") + "/" + r.root_rel)
                else:
                    link = _norm_rel(r.expanded or "") if r.expanded and "{" not in r.expanded else None
                    if link and not self.index.exists(posixpath.dirname(link)) and posixpath.dirname(r.resolved):
                        link = _norm_rel(posixpath.dirname(r.resolved) + "/" + posixpath.basename(link))
                reason = "letter case differs" if r.status == "resolved-case" else "extension differs"
            else:
                continue
            if not link or link == r.resolved or (link, r.resolved) in seen:
                continue
            seen.add((link, r.resolved))
            out.append({"link": link, "target": r.resolved, "reason": reason, "at": r.loc()})
        return out

    def renames(self):
        return [s for s in self.symlinks() if s["reason"] in ("letter case differs", "extension differs")]

    def mkdirs(self):
        out, seen = [], set()
        for r in self.refs:
            if r.status == "output-dir-missing" and r.resolved and r.resolved not in seen:
                seen.add(r.resolved)
                out.append({"dir": r.resolved, "at": r.loc()})
        return out

    def summary(self):
        counts = {}
        for r in self.refs:
            counts[r.status] = counts.get(r.status, 0) + 1
        gaps = self.scan_gaps()
        return {"scripts_scanned": self.n_scripts, "references": len(self.refs), "by_status": counts,
                "roots": len(self.roots), "roots_with_offset": len(self.offsets()),
                "roots_unstaged": len(self.unstaged_roots()),
                "unresolved": len(self.unresolved()), "symlinks": len(self.symlinks()),
                "mkdirs": len(self.mkdirs()), "archive_members": len(self.index.files),
                "walk_truncated": self.index.walk_truncated, "skipped_trees": self.index.skipped_trees[:20],
                "skipped_scripts": ["%s (%d bytes)" % x for x in self.skipped_scripts[:20]],
                "missing_scripts": ["%s (%s)" % x for x in self.missing_scripts[:20]],
                "walk_truncated_dirs": self.walk_truncated_dirs[:20],
                "walk_errors": ["%s (%s)" % x for x in self.walk_errors[:20]],
                "scan_errors": ["%s: %s" % x for x in self.scan_errors[:20]],
                "degraded_scripts": ["%s: %s" % x for x in self.degraded_scripts[:20]],
                "truncated_scripts": ["%s (%d events)" % x for x in self.truncated_scripts[:20]],
                "enumeration_capped": sum(1 for r in self.refs if r.enum_capped),
                "scan_gaps": len(gaps), "scan_complete": not gaps,
                "certified": not gaps and not self.unresolved()}

    def to_dict(self):
        return {"tool": "staging_resolver", "version": VERSION, "generated_utc": self.generated,
                "case_dir": os.path.basename(os.path.abspath(self.case_dir)),
                "archive": os.path.relpath(self.archive_dir, self.case_dir) if self.archive_dir.startswith(os.path.abspath(self.case_dir)) else "archive",
                "engines": list(self.engines), "summary": self.summary(), "scan_gaps": self.scan_gaps(),
                "roots": [rv.to_dict() for rv in sorted(self.roots.values(), key=lambda x: (x.scope != "global", x.engine, x.key))
                          if rv.refs or rv.scope not in ("cwd", "cd")],
                "offsets": [rv.key for rv in self.offsets()],
                "symlinks": self.symlinks(), "renames": self.renames(), "mkdirs": self.mkdirs(),
                "unresolved": [r.to_dict() for r in self.unresolved()],
                "references": [r.to_dict() for r in self.refs]}

    def to_tsv(self):
        rows = ["file\tline\tengine\tcmd\tkind\tstatus\ttemplate\texpanded\tresolved\troot_var\tcandidates\tnote"]
        for r in self.refs:
            rows.append("\t".join(str(x if x is not None else "") for x in (
                r.file, r.line, r.engine, r.cmd, r.kind, r.status, r.tmpl, r.expanded, r.resolved,
                r.root_var, ";".join(r.candidates[:4]), r.note)))
        return "\n".join(rows) + "\n"

    def report(self, verbose=False):
        s = self.summary()
        lines = ["STAGING RESOLVER %s -- %s: %d scripts, %d references, %d archive members%s" % (
            VERSION, os.path.basename(os.path.abspath(self.case_dir)), s["scripts_scanned"], s["references"],
            s["archive_members"], " (walk truncated at --max-depth)" if s["walk_truncated"] else "")]
        lines.append("  by status: " + ", ".join("%s %d" % kv for kv in sorted(s["by_status"].items())))
        for g in self.scan_gaps():
            lines.append("  SCAN-GAP %s %s: %s" % (g["class"], g["file"] or "-", g["detail"]))
        for rv in sorted(self.roots.values(), key=lambda x: (x.scope != "global", x.engine, x.key)):
            if not rv.refs:
                continue
            lines.append("  ROOT %s (%s, %d refs): declared=%s -> %s; proposed=%s; offset=%s%s" % (
                rv.key, rv.scope, len(rv.refs), json.dumps(rv.declared) if rv.declared is not None else "none",
                json.dumps(rv.declared_resolved), json.dumps(rv.proposed), rv.offset,
                " [placeholder]" if rv.placeholder else ""))
        for l in self.symlinks():
            lines.append("  LINK %s -> %s  (%s; %s)" % (l["link"], l["target"], l["reason"], l["at"]))
        for d in self.mkdirs():
            lines.append("  MKDIR %s  (%s)" % (d["dir"], d["at"]))
        for r in self.unresolved():
            lines.append("  UNRESOLVED %s  %s %s  %s  [%s]%s" % (r.loc(), r.engine, r.cmd, r.expanded, r.status,
                                                                 (" " + r.note) if r.note else ""))
        if verbose:
            for r in self.refs:
                lines.append("    %s %s %s %s -> %s [%s]" % (r.loc(), r.engine, r.cmd, r.expanded, r.resolved, r.status))
        return "\n".join(lines)


# ----------------------------------------------------------------------------------------------
# Driver
# ----------------------------------------------------------------------------------------------
def _collect_scripts(scripts_dir, index, engines, archive_dir, max_depth):
    """Scripts to scan: from the archive index when scripts_dir is the archive, else a walk."""
    scripts = {}
    if os.path.abspath(scripts_dir) == os.path.abspath(archive_dir):
        rels = sorted(index.files)
        base = archive_dir
        walk_truncated_dirs = list(index.truncated_dirs)
        walk_errors = list(index.walk_errors)
    else:
        sub = ArchiveIndex(scripts_dir, max_depth=max_depth)
        rels = sorted(sub.files)
        base = scripts_dir
        # the archive index AND the --scripts walk: a walk stopped at --max-depth in either is the same gap (the
        # sub-walk's flag counts too); a directory either walk could not list likewise
        walk_truncated_dirs = list(index.truncated_dirs) + [d for d in sub.truncated_dirs if d not in index.truncated_dirs]
        walk_errors = list(index.walk_errors) + [x for x in sub.walk_errors if x not in index.walk_errors]
    skipped, errors, truncated, missing, degraded = [], [], [], [], []
    for rel in rels:
        eng = _engine_of(rel)
        if eng is None or eng not in engines:
            continue
        path = os.path.join(base, *rel.split("/"))
        if not os.path.isfile(path):
            # the index (a walk, or an --index listing / manifest) names a script the tree does not hold as a
            # readable file: absent, a dangling symlink, a directory -- the tool cannot read it, so it is a gap,
            # never a script silently left out of the scan
            why = ("dangling symlink" if os.path.islink(path) else "a directory" if os.path.isdir(path)
                   else "not on disk (listed in the archive index)")
            missing.append((rel, why))
            continue
        try:
            size = os.path.getsize(path)
        except OSError as e:
            errors.append((rel, "OSError: %s" % str(e)[:160]))
            continue
        if size > MAX_SCRIPT_BYTES:
            skipped.append((rel, size))       # a scan gap: --check fails on it, never an empty (clean) scan
            continue
        try:
            evs = scan_file(path, eng)
        except Exception as e:  # RecursionError included: the script's references are UNKNOWN -- a scan gap,
            errors.append((rel, "%s: %s" % (type(e).__name__, str(e)[:160])))   # not an inert event
            evs = []
        if isinstance(evs, DegradedScan):
            # the parser rejected the script and the line scanner ran instead: its events are kept (they can
            # prove a reference unresolved) but the script was not read the way the engine reads it -> a
            # scan-degraded gap, never a silent fallback that clears
            degraded.append((rel, "%s; %d event(s) from the line scanner" % (evs.reason, len(evs))))
        if len(evs) > MAX_EVENTS_PER_FILE:
            truncated.append((rel, len(evs)))
            evs = evs[:MAX_EVENTS_PER_FILE]
        scripts[rel] = (eng, list(evs))
    return scripts, skipped, errors, truncated, missing, walk_truncated_dirs, degraded, walk_errors


def resolve(case_dir, archive=None, scripts=None, index_file=None, max_depth=10, engines=ENGINES):
    case_dir = os.path.abspath(case_dir)
    archive_dir = os.path.abspath(archive) if archive else os.path.join(case_dir, "archive")
    if not os.path.isdir(archive_dir):
        raise FileNotFoundError("archive not staged: %s" % archive_dir)
    if index_file:
        index = ArchiveIndex.from_listing(archive_dir, index_file)
    else:
        index = ArchiveIndex(archive_dir, max_depth=max_depth)
    if not index.files:
        raise FileNotFoundError("archive is empty: %s" % archive_dir)
    scripts_dir = os.path.abspath(scripts) if scripts else archive_dir
    scr, skipped, errors, truncated, missing, walk_trunc, degraded, walk_errs = _collect_scripts(scripts_dir, index, engines, archive_dir, max_depth)
    res = Resolver(index, scr, archive_dir, engines)
    res.run()
    plan = Plan(case_dir, archive_dir, scripts_dir, res, index, len(scr), engines)
    plan.skipped_scripts, plan.scan_errors, plan.truncated_scripts = skipped, errors, truncated
    plan.missing_scripts, plan.walk_truncated_dirs, plan.degraded_scripts = missing, walk_trunc, degraded
    plan.walk_errors = walk_errs
    return plan


def _inside(path, root_real):
    """True when `path` (followed through symlinks) IS `root_real` or lies under it -- a path-COMPONENT
    test: a sibling whose name merely extends the root's (archive_copy/ beside archive/) is outside."""
    p = os.path.realpath(path)
    return p == root_real or p.startswith(root_real.rstrip(os.sep) + os.sep)


def apply(plan, case_dir=None, staging_dir=None, partial=False):
    """Write the plan under <case>/port/staging/. Never writes under archive/.

    A plan with a blocker -- a scan gap or an unresolved input reference -- establishes nothing, so
    it is REFUSED (ValueError, nothing written) unless partial=True: then what resolves is staged
    and APPLY.json records partial=true with every gap and unresolved reference, so a run log that
    cites APPLY.json cannot read as a clean staging."""
    case_dir = os.path.abspath(case_dir or plan.case_dir)
    staging = os.path.abspath(staging_dir or os.path.join(case_dir, "port", "staging"))
    arch_real = os.path.realpath(plan.archive_dir)
    if _inside(staging, arch_real):
        raise ValueError("refusing to write the staging plan inside archive/")
    blockers = plan.blockers()
    if blockers and not partial:
        raise ValueError("refusing to apply a plan that establishes nothing: %d scan gap(s), %d unresolved reference(s) "
                         "(pass partial=True / --partial to stage what resolves and record the rest): %s" % (
                             len(plan.scan_gaps()), len(plan.unresolved()),
                             "; ".join("%s %s" % (b["class"], b["file"] or "-") for b in blockers[:5])))
    written = []

    def _guard(path, what):
        """EVERY write goes through here: a path that resolves -- through a symlink planted inside the staging
        tree -- into archive/ is refused: the mkdirs/ tree and the two JSON files as well as the links (a
        `mkdirs -> archive/` link or a `staging.json -> archive/<file>` link is refused, so
        APPLY.json's archive_touched=false holds). So is a path that resolves outside the staging directory:
        a reference in a deposit's script can open with more `..` than its root has parts, and those survive
        into the plan's link and dir names."""
        if _inside(path, arch_real):
            raise ValueError("refusing to write under archive/: %s (%s)" % (path, what))
        if not _inside(path, os.path.realpath(staging)):
            raise ValueError("refusing to write outside the staging directory: %s (%s)" % (path, what))

    def _write_record(path, payload):
        _guard(path, "record")
        if os.path.islink(path):
            raise ValueError("refusing to write a record file through a symlink: %s" % path)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=1)

    def _link(link_path, target_abs):
        link_path = os.path.abspath(link_path)
        _guard(os.path.dirname(link_path), "link")
        os.makedirs(os.path.dirname(link_path), exist_ok=True)
        rel = os.path.relpath(target_abs, os.path.dirname(link_path))
        if os.path.islink(link_path):
            os.unlink(link_path)
        elif os.path.exists(link_path):
            raise ValueError("refusing to replace a non-link path: %s" % link_path)
        os.symlink(rel, link_path)
        written.append({"link": os.path.relpath(link_path, case_dir), "target": rel})

    def _arch(rel):
        return os.path.join(plan.archive_dir, *rel.split("/")) if rel else plan.archive_dir

    d = plan.to_dict()
    # The plan's link and dir names are checked before the first write.
    for l in d["symlinks"]:
        _guard(os.path.dirname(os.path.abspath(os.path.join(staging, "links", *l["link"].split("/")))), "link")
    for m in d["mkdirs"]:
        _guard(os.path.abspath(os.path.join(staging, "mkdirs", *m["dir"].split("/"))), "mkdir")
    os.makedirs(staging, exist_ok=True)
    for rv in d["roots"]:
        if rv["proposed"] is None or not rv["n_refs"]:
            continue
        _link(os.path.join(staging, "roots", _script_id(rv["key"])), _arch(rv["proposed"]))
    for l in d["symlinks"]:
        _link(os.path.join(staging, "links", *l["link"].split("/")), _arch(l["target"]))
    for m in d["mkdirs"]:
        p = os.path.join(staging, "mkdirs", *m["dir"].split("/"))
        _guard(p, "mkdir")
        os.makedirs(p, exist_ok=True)
        written.append({"mkdir": os.path.relpath(p, case_dir)})
    _write_record(os.path.join(staging, "staging.json"), d)
    record = {"tool": "staging_resolver", "version": VERSION, "applied_utc": _utcnow(),
               "staging_dir": os.path.relpath(staging, case_dir), "written": written,
               "archive_touched": False, "certified": not blockers, "partial": bool(blockers),
               "scan_gaps": plan.scan_gaps(),
               "unresolved": [{"at": r.loc(), "engine": r.engine, "cmd": r.cmd, "expanded": r.expanded, "status": r.status}
                              for r in plan.unresolved()]}
    _write_record(os.path.join(staging, "APPLY.json"), record)
    return record


# ----------------------------------------------------------------------------------------------
# Selftest: synthetic fixture trees
# ----------------------------------------------------------------------------------------------
def _write(path, text, crlf=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = text.replace("\n", "\r\n") if crlf else text
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(data)


def _touch(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(b"")


def build_fixture_stata(case):
    """A deposit whose master declares the data root ONE LEVEL SHORT of where the data lives
    (the offset class), a figure master whose path is a copy-paste slip (elsewhere), a
    placeholder path, a loop-enumerated file set, a case-mismatch and a produced file."""
    a = os.path.join(case, "archive", "Replication files")
    _write(os.path.join(a, "Data", "MASTER_datasetup.do"), """\
* master: adjust the working directory path below
global path ".../Replication files/Data/Data_setup"
global datapath ".../Replication files/Data"
global figpath "$path/../../Figures/Figures_data"
cd "$path"
do build_panel.do
do Figures_setup/figure_one.do
""")
    _write(os.path.join(a, "Data", "Data_setup", "build_panel.do"), """\
cd "$datapath"
use panel, clear            // implied .dta, lives in Data/Datasets
merge 1:1 id using "$datapath/prices.dta"
forvalues y = 1/3 {
    append using round_`y'.dta
}
use "Panel_extra.dta", clear   /* letter case differs on disk */
save "$datapath/built.dta", replace
cd "$path"
""")
    _write(os.path.join(a, "Data", "Data_setup", "Figures_setup", "figure_one.do"), """\
#delimit ;
use "$datapath/built.dta", clear ;   /* produced by build_panel.do */
import delimited using "$datapath/rates.csv", clear ;
#delimit cr
use nothing_here.dta, clear
""", crlf=True)
    _write(os.path.join(a, "Figures", "MASTER_figures.do"), """\
global path ".../Replication files/Data/Data_setup"
global controls "age educ"
forvalues k = 1/40 {
    global controls "$controls x`k' $controls"
    local suffix "`suffix'_`k'"
}
cd "$path"
do figure_two.do
""")
    _write(os.path.join(a, "Figures", "Figures_code", "figure_two.do"), """\
use "$datapath/panel.dta", clear
graph export "$figpath/fig2.pdf", replace
""")
    for f in ("panel.dta", "prices.dta", "round_1.dta", "round_2.dta", "rates.csv", "PANEL_EXTRA.DTA"):
        _touch(os.path.join(a, "Data", "Datasets", f))
    _touch(os.path.join(a, "Figures", "Figures_data", ".keep"))
    _touch(os.path.join(case, "archive", "__MACOSX", "junk.do"))
    _write(os.path.join(case, "archive", "envtree", "pyvenv.cfg"), "home = /nowhere\n")
    _write(os.path.join(case, "archive", "envtree", "lib", "pkg", "mod.py"), "open('never_scanned.txt')\n")
    return a


def build_fixture_r(case):
    a = os.path.join(case, "archive", "code_and_data")
    _write(os.path.join(a, "code", "master.R"), """\
# set the project root
root <- "C:/work/someone/project"
setwd(file.path(root, "code"))
source("clean.R")
source(here::here("code", "estimate.R"))
""")
    _write(os.path.join(a, "code", "clean.R"), """\
library(haven)
raw <- read_dta(file.path(root, "data", "raw", "survey.dta"))
prices <- read.csv(paste0(root, "/data/raw/prices.csv"))
extra <- readRDS("../data/derived/extra.rds")     # produced below
saveRDS(raw, file = "../data/derived/extra.rds")
write.csv(prices, file.path(root, "output", "tables", "prices_clean.csv"))
""")
    _write(os.path.join(a, "code", "estimate.R"), """\
load(file.path(root, "data", "raw", "moments.RData"))
d <- read_csv(sprintf("%s/data/raw/panel_%d.csv", root, 2))
missing <- read.csv(file.path(root, "data", "confidential", "secret.csv"))
""")
    for f in ("survey.dta", "prices.csv", "moments.RData", "panel_2.csv"):
        _touch(os.path.join(a, "data", "raw", f))
    return a


def build_fixture_matlab(case):
    a = os.path.join(case, "archive", "matlab_deposit")
    _write(os.path.join(a, "MAIN.m"), """\
%% main driver -- set direc to the deposit folder
direc = 'D:\\work\\deposit';
addpath(genpath(fullfile(direc, 'functions')));
cd([direc '/Estimation']);
run('estimate_model.m');
""")
    _write(os.path.join(a, "Estimation", "estimate_model.m"), """\
load('../Input/parameters.mat');
data = csvread([direc '/Input/moments.csv'], 1, 0);
tab = readtable(fullfile(direc, 'Input', 'Panel.CSV'));   % case differs
load calib   % command form, implied .mat, lives beside this script
save(fullfile(direc, 'Output', 'results.mat'), 'data');
fid = fopen([direc '/Output/log.txt'], 'w');
x = importdata('missing_input.txt');
""")
    _touch(os.path.join(a, "functions", "helper.m"))
    _write(os.path.join(a, "functions", "helper.m"), "function y = helper(x)\ny = x;\nend\n")
    for f in ("parameters.mat", "moments.csv", "panel.csv"):
        _touch(os.path.join(a, "Input", f))
    _touch(os.path.join(a, "Estimation", "calib.mat"))
    return a


def build_fixture_misc(case):
    """python / julia / fortran / c specimens in one small tree."""
    a = os.path.join(case, "archive", "misc")
    _write(os.path.join(a, "py", "run.py"), """\
import os, pandas as pd, numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
df = pd.read_csv(os.path.join(ROOT, "panel.csv"))
arr = np.load(f"{ROOT}/grid.npy")
with open("missing.txt") as fh:
    pass
df.to_csv(os.path.join(ROOT, "out", "panel_clean.csv"))
""")
    _write(os.path.join(a, "py", "legacy.py"), """\
print "python two"
data_dir = "../data"
f = open(data_dir + "/panel.csv")
""")
    _write(os.path.join(a, "jl", "main.jl"), """\
using CSV, DataFrames
const ROOT = joinpath(@__DIR__, "..", "data")
df = CSV.read(joinpath(ROOT, "panel.csv"), DataFrame)
m = readdlm("$ROOT/grid.txt")
include("helpers.jl")
CSV.write(joinpath(ROOT, "out", "res.csv"), df)
""")
    _write(os.path.join(a, "jl", "helpers.jl"), "f(x) = x\n")
    _write(os.path.join(a, "f90", "solve.f90"), """\
program solve
  open(unit=10, file='../data/grid.txt', status='old')
  open(unit=11, file='../data/out/result.dat', status='replace')
  open(12, file='absent.dat')
end program
""")
    _write(os.path.join(a, "c", "main.c"), """\
#include "params.h"
int main(void) {
  FILE *f = fopen("../data/panel.csv", "r");
  FILE *g = fopen("../data/out/c_out.txt", "w");
  return 0;
}
""")
    _write(os.path.join(a, "c", "params.h"), "#define N 3\n")
    for f in ("panel.csv", "grid.npy", "grid.txt"):
        _touch(os.path.join(a, "data", f))
    return a


def build_fixtures(base):
    cases = {}
    for name, builder in (("stata_case", build_fixture_stata), ("r_case", build_fixture_r),
                          ("matlab_case", build_fixture_matlab), ("misc_case", build_fixture_misc)):
        case = os.path.join(base, name)
        os.makedirs(case, exist_ok=True)
        builder(case)
        cases[name] = case
    return cases


def selftest(keep=False):
    base = tempfile.mkdtemp(prefix="staging_resolver_selftest_")
    results = []

    def check(name, cond, detail=""):
        results.append((name, bool(cond), detail))

    def by(plan, fname, cmd=None):
        for r in plan.refs:
            if r.file.endswith(fname) and (cmd is None or r.cmd == cmd):
                yield r

    try:
        cases = build_fixtures(base)
        # ---------------- Stata ----------------
        p = resolve(cases["stata_case"])
        d = p.to_dict()
        roots = {r["name"]: r for r in d["roots"] if r["scope"] == "global" and "MASTER_datasetup" in r["key"]}
        check("stata: scripts scanned (5; junk and a virtual environment inside archive/ skipped)", p.n_scripts == 5 and p.summary()["skipped_trees"] == ["envtree"], str((p.n_scripts, p.summary()["skipped_trees"])))
        dp = roots.get("datapath")
        check("stata: datapath declared (placeholder) -> Data", dp and dp["placeholder"] and dp["declared_resolved"] == "Replication files/Data", str(dp))
        check("stata: datapath proposed = Data/Datasets (from the use targets)", dp and dp["proposed"] == "Replication files/Data/Datasets", str(dp and dp["proposed"]))
        check("stata: datapath offset = short (the one-level-short class)", dp and dp["offset"] == "short", str(dp and dp["offset"]))
        pa = roots.get("path")
        check("stata: path declared resolves to Data/Data_setup, offset none", pa and pa["declared_resolved"] == "Replication files/Data/Data_setup" and pa["offset"] == "none", str(pa))
        use_panel = [r for r in by(p, "build_panel.do", "use")]
        check("stata: `use panel` after cd $datapath resolves with implied .dta under the proposal",
              any(r.resolved == "Replication files/Data/Datasets/panel.dta" and r.status == "resolved" for r in use_panel), str([(r.expanded, r.status, r.resolved) for r in use_panel]))
        app = [r for r in by(p, "build_panel.do", "append")]
        check("stata: forvalues enumeration 2/3 round files shipped", app and app[0].n_matched == 2 and app[0].status == "resolved" and "2/3" in app[0].note, str([(r.status, r.note, r.resolved) for r in app]))
        pe = [r for r in use_panel if "Panel_extra" in (r.expanded or "")]
        check("stata: letter-case mismatch -> resolved-case + rename proposal", pe and pe[0].status == "resolved-case" and any(s["reason"] == "letter case differs" for s in d["renames"]), str([(r.status, r.resolved) for r in pe]))
        built = [r for r in by(p, "figure_one.do", "use") if "built" in (r.expanded or "")]
        check("stata: #delimit ; + CRLF file parsed; produced file classed produced", built and built[0].status == "produced", str([(r.expanded, r.status) for r in built]))
        imp = [r for r in by(p, "figure_one.do") if r.cmd == "import delimited"]
        check("stata: import delimited using resolves", imp and imp[0].status == "resolved" and imp[0].resolved.endswith("rates.csv"), str([(r.status, r.resolved) for r in imp]))
        nh = [r for r in by(p, "figure_one.do", "use") if "nothing_here" in (r.expanded or "")]
        check("stata: an absent file is UNRESOLVED and listed", nh and nh[0].status == "unresolved" and any(u["file"].endswith("figure_one.do") for u in d["unresolved"]), str([(r.status) for r in nh]))
        f2 = [r for r in by(p, "MASTER_figures.do", "do")]
        check("stata: figure master's `do figure_two.do` after a copy-paste-slip cd resolves elsewhere -> symlink proposal",
              f2 and f2[0].status in ("resolved-elsewhere", "resolved") and f2[0].resolved == "Replication files/Figures/Figures_code/figure_two.do",
              str([(r.status, r.resolved) for r in f2]))
        check("stata: the only symlink proposal is the letter-case rename (figure_two resolves under its master's proposed root)",
              len(d["symlinks"]) == 1 and d["symlinks"][0]["reason"] == "letter case differs", str(d["symlinks"]))
        gx = [r for r in by(p, "figure_two.do") if r.cmd == "graph"]
        check("stata: output under a chained global is classed output (not unresolved)", gx and gx[0].status == "output", str([(r.status, r.expanded) for r in gx]))
        check("stata: --check would fail (1 unresolved)", len(p.unresolved()) == 1, str([(u.loc(), u.expanded, u.status) for u in p.unresolved()]))
        check("stata: the master's `do` chain resolves under path (cwd restored by the sub-script)",
              all(r.status == "resolved" for r in by(p, "MASTER_datasetup.do", "do")), str([(r.expanded, r.status, r.resolved) for r in by(p, "MASTER_datasetup.do", "do")]))
        check("stata: plan lists two offset roots: datapath (short) and the figure master's path (elsewhere)",
              sorted((rv.name, rv.offset) for rv in p.offsets()) == [("datapath", "short"), ("path", "elsewhere")], str([(rv.key, rv.offset) for rv in p.offsets()]))
        acc = [rv for rv in p.roots.values() if rv.name in ("controls", "suffix")]
        check("stata: accumulator macros (`global x \"$x ...\"` in a loop) neither blow up nor become roots", all(not rv.refs and rv.proposed is None for rv in acc), str([(rv.key, len(rv.refs)) for rv in acc]))
        p2k = [rv for rv in p.roots.values() if rv.name == "path"]
        check("stata: `path` is keyed per entry (two masters define it) and the figure master's copy reads offset=elsewhere",
              len(p2k) == 2 and sorted(rv.offset for rv in p2k) == ["elsewhere", "none"], str([(rv.key, rv.offset, rv.proposed) for rv in p2k]))
        # apply: the stata fixture carries ONE unresolved reference, so a bare apply() is refused and writes nothing
        st = os.path.join(cases["stata_case"], "port", "staging")
        try:
            apply(p)
            check("apply: refuses a plan with an unresolved reference (nothing written)", False)
        except ValueError as e:
            check("apply: refuses a plan with an unresolved reference (nothing written)", "establishes nothing" in str(e) and not os.path.exists(st), str(e))
        rec = apply(p, partial=True)
        check("apply: partial=True stages what resolves and APPLY.json records partial + the unresolved list",
              rec["partial"] is True and rec["certified"] is False and [u["expanded"] for u in rec["unresolved"]] == ["nothing_here.dta"] and rec["scan_gaps"] == [],
              str((rec["partial"], rec["unresolved"], rec["scan_gaps"])))
        rl = os.path.join(st, "roots", "stata.datapath__Replication__files__Data__MASTER_datasetup.do")
        check("apply: roots/ carries the global roots keyed by entry (+ the undeclared shared datapath of the figure chain)",
              sorted(os.listdir(os.path.join(st, "roots"))) == ["stata.datapath", "stata.datapath__Replication__files__Data__MASTER_datasetup.do", "stata.path__Replication__files__Data__MASTER_datasetup.do", "stata.path__Replication__files__Figures__MASTER_figures.do"], str(sorted(os.listdir(os.path.join(st, "roots")))))
        check("apply: roots/stata.datapath is a relative symlink to the proposed dir", os.path.islink(rl) and not os.path.isabs(os.readlink(rl)) and os.path.isfile(os.path.join(rl, "panel.dta")), str(os.path.islink(rl) and os.readlink(rl)))
        check("apply: staging.json + APPLY.json written, archive untouched flag", os.path.isfile(os.path.join(st, "staging.json")) and rec["archive_touched"] is False and os.path.isfile(os.path.join(st, "APPLY.json")))
        arch_before = sorted(ArchiveIndex(os.path.join(cases["stata_case"], "archive")).files)
        apply(p, partial=True)   # idempotent re-apply
        arch_after = sorted(ArchiveIndex(os.path.join(cases["stata_case"], "archive")).files)
        check("apply: re-apply is idempotent and archive/ listing unchanged", arch_before == arch_after and os.path.islink(rl))
        try:
            apply(p, staging_dir=os.path.join(cases["stata_case"], "archive", "staging"), partial=True)
            check("apply: refuses a staging dir inside archive/", False)
        except ValueError:
            check("apply: refuses a staging dir inside archive/", True)
        # a SIBLING of archive/ whose name merely extends it (archive_copy/) is outside archive/: a bare
        # startswith(arch_real) would refuse it (the safe direction, but an over-refusal); the test is per path component
        sib = os.path.join(cases["stata_case"], "archive_copy", "staging")
        try:
            rec_sib = apply(p, staging_dir=sib, partial=True)
            check("apply: a staging dir under a sibling archive_copy/ (name extends archive/) is WRITTEN, not refused as inside archive/",
                  os.path.isfile(os.path.join(sib, "APPLY.json")) and os.path.islink(os.path.join(sib, "roots", "stata.datapath")) and rec_sib["staging_dir"] == os.path.join("archive_copy", "staging"),
                  str(rec_sib["staging_dir"]))
        except ValueError as e:
            check("apply: a staging dir under a sibling archive_copy/ (name extends archive/) is WRITTEN, not refused as inside archive/", False, str(e))
        check("apply: the sibling write left archive/ unchanged", sorted(ArchiveIndex(os.path.join(cases["stata_case"], "archive")).files) == arch_before)
        os.symlink(os.path.join(cases["stata_case"], "archive"), os.path.join(cases["stata_case"], "arch_link"))
        try:
            apply(p, staging_dir=os.path.join(cases["stata_case"], "arch_link", "staging"), partial=True)
            check("apply: refuses a staging dir symlinked into archive/", False)
        except ValueError:
            check("apply: refuses a staging dir symlinked into archive/", True)
        sd_rl = os.path.join(cases["stata_case"], "port", "staging_rootlink")
        os.makedirs(sd_rl)
        os.symlink(os.path.join(cases["stata_case"], "archive"), os.path.join(sd_rl, "roots"))
        try:
            apply(p, staging_dir=sd_rl, partial=True)
            check("apply: refuses a link whose parent (staging/roots) is a symlink into archive/; archive/ unchanged", False)
        except ValueError:
            check("apply: refuses a link whose parent (staging/roots) is a symlink into archive/; archive/ unchanged",
                  sorted(ArchiveIndex(os.path.join(cases["stata_case"], "archive")).files) == arch_before)
        # a reference that opens with more `..` than its root has parts must not carry a write out of the staging directory
        esc = os.path.join(base, "esc_outer", "esc_inner")
        up = "../" * 14 + base.lstrip(os.sep).replace(os.sep, "/")
        _write(os.path.join(esc, "mk_case", "archive", "dep", "data", "panel.dta"), "")
        _write(os.path.join(esc, "mk_case", "archive", "dep", "master.do"),
               'global root "dep/data"\nuse "$root/panel.dta"\nsave "$root/%s/ESCAPED_DIR/x/out.dta"\n' % up)
        _write(os.path.join(esc, "ln_case", "archive", *(base.lstrip(os.sep).split(os.sep) + ["ESCAPED_LINK", "f.dta"])), "")
        _write(os.path.join(esc, "ln_case", "archive", "a", "MASTER.do"), 'use "%s/ESCAPED_LINK/f.dta"\n' % up)
        for nm, out in (("mk_case", "ESCAPED_DIR"), ("ln_case", "ESCAPED_LINK")):
            what = "apply: refuses a %s that climbs out of the staging directory (nothing written, inside or outside)" % ("mkdir" if nm == "mk_case" else "link")
            try:
                apply(resolve(os.path.join(esc, nm)))
                check(what, False, "written: %s" % os.path.lexists(os.path.join(base, out)))
            except ValueError as e:
                check(what, "outside" in str(e) and not os.path.lexists(os.path.join(base, out)) and not os.path.exists(os.path.join(esc, nm, "port")), str(e))
        # index listing instead of a walk
        listing = os.path.join(base, "listing.tsv")
        with open(listing, "w") as fh:
            fh.write("path\tbytes\n")
            for f in arch_before:
                fh.write("archive/%s\t0\n" % f)
        p2 = resolve(cases["stata_case"], index_file=listing)
        check("index: --index listing reproduces the walk's proposal", set(rv.proposed for rv in p2.roots.values() if rv.name == "datapath") == {"Replication files/Data/Datasets"}, str([(rv.key, rv.proposed) for rv in p2.roots.values() if rv.name == "datapath"]))
        # ---------------- R ----------------
        p = resolve(cases["r_case"])
        d = p.to_dict()
        roots = {r["name"]: r for r in d["roots"] if r["scope"] == "local"}
        rt = roots.get("root")
        check("r: root declared as a foreign absolute path (no tail match) -> proposed from the read targets, offset=foreign",
              rt and rt["proposed"] == "code_and_data" and rt["offset"] == "foreign", str(rt))
        sv = [r for r in by(p, "clean.R", "read_dta")]
        check("r: file.path(root, ...) resolves under the proposal", sv and sv[0].status == "resolved" and sv[0].resolved == "code_and_data/data/raw/survey.dta", str([(r.status, r.resolved) for r in sv]))
        pr = [r for r in by(p, "clean.R", "read.csv")]
        check("r: paste0(root, '/...') resolves", pr and pr[0].status == "resolved", str([(r.status, r.resolved, r.expanded) for r in pr]))
        ex = [r for r in by(p, "clean.R", "readRDS")]
        check("r: a produced .rds is classed produced (setwd + ../ relative)", ex and ex[0].status == "produced", str([(r.status, r.expanded) for r in ex]))
        sp = [r for r in by(p, "estimate.R", "read_csv")]
        check("r: sprintf('%s/...') fills the root", sp and sp[0].status == "resolved" and sp[0].resolved.endswith("panel_2.csv"), str([(r.status, r.expanded) for r in sp]))
        ms = [r for r in by(p, "estimate.R", "read.csv")]
        check("r: a confidential input is UNRESOLVED", ms and ms[0].status == "unresolved", str([(r.status, r.expanded) for r in ms]))
        he = [r for r in by(p, "master.R", "source") if "here" in (r.tmpl or "")]
        check("r: here::here(...) resolves to the project tree", he and he[0].status in ("resolved", "resolved-elsewhere") and he[0].resolved.endswith("estimate.R"), str([(r.status, r.resolved, r.tmpl) for r in he]))
        wc = [r for r in by(p, "clean.R", "write.csv")]
        check("r: write into an unshipped output dir -> mkdir proposal", wc and wc[0].status == "output-dir-missing" and any(m["dir"].endswith("output/tables") for m in d["mkdirs"]), str([(r.status, r.resolved) for r in wc]))
        # ---------------- MATLAB ----------------
        p = resolve(cases["matlab_case"])
        d = p.to_dict()
        roots = {r["name"]: r for r in d["roots"] if r["scope"] == "local"}
        dr = roots.get("direc")
        check("matlab: direc (Windows literal, no tail) proposed = deposit dir", dr and dr["proposed"] == "matlab_deposit", str(dr))
        ld = [r for r in by(p, "estimate_model.m", "load")]
        check("matlab: load('../Input/parameters.mat') resolves via the cd chain", any(r.status == "resolved" and r.resolved.endswith("parameters.mat") for r in ld), str([(r.expanded, r.status, r.resolved) for r in ld]))
        check("matlab: command-form `load calib` resolves with implied .mat", any(r.resolved == "matlab_deposit/Estimation/calib.mat" and r.status == "resolved" for r in ld), str([(r.expanded, r.status, r.resolved) for r in ld]))
        cr = [r for r in by(p, "estimate_model.m", "csvread")]
        check("matlab: [direc '/Input/moments.csv'] concatenation resolves", cr and cr[0].status == "resolved", str([(r.expanded, r.status) for r in cr]))
        rt2 = [r for r in by(p, "estimate_model.m", "readtable")]
        check("matlab: fullfile with a case-different name -> resolved-case", rt2 and rt2[0].status == "resolved-case", str([(r.expanded, r.status, r.resolved) for r in rt2]))
        ad = [r for r in by(p, "MAIN.m", "addpath")]
        check("matlab: addpath(genpath(fullfile(direc,'functions'))) is a dir ref that resolves", ad and ad[0].kind == "dir" and ad[0].status == "resolved", str([(r.expanded, r.status, r.kind) for r in ad]))
        im = [r for r in by(p, "estimate_model.m", "importdata")]
        check("matlab: importdata of an absent file is UNRESOLVED", im and im[0].status == "unresolved", str([(r.expanded, r.status) for r in im]))
        fo = [r for r in by(p, "estimate_model.m", "fopen")]
        check("matlab: fopen(...,'w') is an output into an unshipped dir -> mkdir", fo and fo[0].kind == "output" and fo[0].status == "output-dir-missing", str([(r.kind, r.status) for r in fo]))
        # ---------------- python / julia / fortran / c ----------------
        p = resolve(cases["misc_case"])
        d = p.to_dict()
        pc = [r for r in by(p, "py/run.py", "read_csv")]
        check("python: os.path.join(dirname(__file__), '..', 'data') root resolves", pc and pc[0].status == "resolved" and pc[0].resolved == "misc/data/panel.csv", str([(r.expanded, r.status, r.resolved) for r in pc]))
        npl = [r for r in by(p, "py/run.py", "load")]
        check("python: f-string over the root resolves", npl and npl[0].status == "resolved", str([(r.expanded, r.status) for r in npl]))
        op = [r for r in by(p, "py/run.py", "open")]
        check("python: open('missing.txt') is UNRESOLVED", op and op[0].status == "unresolved", str([(r.expanded, r.status) for r in op]))
        lg = [r for r in by(p, "py/legacy.py", "open")]
        check("python 2 (no ast): line fallback resolves data_dir + '/panel.csv'", lg and lg[0].status == "resolved", str([(r.expanded, r.status) for r in lg]))
        check("python 2 (no ast): the fallback is a scan-degraded gap naming legacy.py and the parser error (never silent); no other gap",
              [(x["class"], x["file"]) for x in p.scan_gaps()] == [("scan-degraded", "misc/py/legacy.py")] and "SyntaxError" in p.scan_gaps()[0]["detail"]
              and p.summary()["degraded_scripts"] and p.summary()["degraded_scripts"][0].startswith("misc/py/legacy.py: SyntaxError"), str((p.scan_gaps(), p.summary()["degraded_scripts"])))
        jc = [r for r in by(p, "jl/main.jl", "CSV.read")]
        check("julia: joinpath(@__DIR__, ...) root resolves", jc and jc[0].status == "resolved", str([(r.expanded, r.status) for r in jc]))
        jd = [r for r in by(p, "jl/main.jl", "readdlm")]
        check("julia: \"$ROOT/grid.txt\" interpolation resolves", jd and jd[0].status == "resolved", str([(r.expanded, r.status) for r in jd]))
        ji = [r for r in by(p, "jl/main.jl", "include")]
        check("julia: include('helpers.jl') resolves beside the script", ji and ji[0].status == "resolved", str([(r.expanded, r.status) for r in ji]))
        fr = [r for r in by(p, "solve.f90", "open")]
        check("fortran: open(file=..., status='old') input resolves; status='replace' is output; bare open is io",
              len(fr) == 3 and fr[0].kind == "input" and fr[0].status == "resolved" and fr[1].kind == "output" and fr[1].status == "output-dir-missing" and fr[2].kind == "io" and fr[2].status == "unresolved" and fr[2] not in p.unresolved(),
              str([(r.kind, r.status, r.expanded) for r in fr]))
        rec2 = apply(p, partial=True)     # misc_case carries open('missing.txt'): unresolved, so partial
        cw = [x for x in os.listdir(os.path.join(cases["misc_case"], "port", "staging", "roots")) if x.startswith("cwd__")]
        check("apply: an entry script's cwd root is written as roots/cwd@<script id>", bool(cw), str(os.listdir(os.path.join(cases["misc_case"], "port", "staging", "roots"))))
        cc = [r for r in by(p, "c/main.c")]
        check("c: fopen 'r' input resolves, 'w' output, #include script resolves",
              any(r.cmd == "fopen" and r.kind == "input" and r.status == "resolved" for r in cc) and
              any(r.cmd == "fopen" and r.kind == "output" for r in cc) and
              any(r.cmd == "include" and r.status == "resolved" for r in cc), str([(r.cmd, r.kind, r.status) for r in cc]))
        # ---------------- must-fail controls ----------------
        try:
            resolve(os.path.join(base, "no_such_case"))
            check("control: a missing archive raises", False)
        except FileNotFoundError:
            check("control: a missing archive raises", True)
        empty = os.path.join(base, "empty_case", "archive")
        os.makedirs(empty, exist_ok=True)
        try:
            resolve(os.path.join(base, "empty_case"))
            check("control: an empty archive raises", False)
        except FileNotFoundError:
            check("control: an empty archive raises", True)
        # a deposit whose declared root IS right must not be reported as an offset
        ok_case = os.path.join(base, "ok_case")
        _write(os.path.join(ok_case, "archive", "dep", "main.do"), 'global data "dep/data"\nuse "$data/x.dta", clear\n')
        _touch(os.path.join(ok_case, "archive", "dep", "data", "x.dta"))
        p = resolve(ok_case)
        rv = [x for x in p.roots.values() if x.name == "data"][0]
        check("control: a correct declared root reads offset=none, no symlinks, no unresolved",
              rv.offset == "none" and rv.proposed == "dep/data" and not p.symlinks() and not p.unresolved(), str((rv.offset, rv.proposed, p.symlinks())))
        check("control: a clean deposit reads scan_complete + confirmed with no scan gaps",
              p.scan_complete() and p.summary()["certified"] and p.summary()["scan_gaps"] == 0 and not p.blockers(), str(p.summary()))
        import subprocess
        me = os.path.abspath(__file__)
        # ---------------- scan gaps: a plan the tool did not read to the end never comes out clean ----------------
        # (a) a master over MAX_SCRIPT_BYTES that names an unshipped .dta: the reference is never seen, so the
        #     plan must FAIL on the gap, not print OK with 0 references
        big_case = os.path.join(base, "big_case")
        pad = "* " + ("x" * 78) + "\n"
        _write(os.path.join(big_case, "archive", "dep", "MASTER.do"),
               'global data "dep/data"\nuse "$data/absent.dta", clear\n' + pad * (MAX_SCRIPT_BYTES // len(pad) + 64))
        _touch(os.path.join(big_case, "archive", "dep", "data", "x.dta"))
        p = resolve(big_case)
        g = p.scan_gaps()
        check("gap: a script over MAX_SCRIPT_BYTES is a skipped-script gap (n_scripts 0, references 0, not confirmed)",
              p.n_scripts == 0 and not p.refs and any(x["class"] == "skipped-script" and x["file"] == "dep/MASTER.do" for x in g)
              and not p.scan_complete() and not p.summary()["certified"], str((p.n_scripts, len(p.refs), g)))
        rc = subprocess.run([sys.executable, me, big_case, "--check", "--quiet"], capture_output=True, text=True)
        check("cli: --check FAILS on the oversized master and names it (never OK with 0 references)",
              rc.returncode != 0 and "FAIL" in rc.stdout and "skipped-script" in rc.stdout and "dep/MASTER.do" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        # (b) a deposit in which no script is recognised (data + a README only, or an engine the tool does not
        #     scan): nothing was read, so nothing is confirmed
        nos_case = os.path.join(base, "noscript_case")
        _write(os.path.join(nos_case, "archive", "dep", "README.txt"), "run MASTER.sas\n")
        _write(os.path.join(nos_case, "archive", "dep", "MASTER.sas"), "data x; set 'dep/data/x.sas7bdat'; run;\n")
        _touch(os.path.join(nos_case, "archive", "dep", "data", "x.sas7bdat"))
        p = resolve(nos_case)
        check("gap: no recognised script -> no-scripts gap, not confirmed",
              p.n_scripts == 0 and any(x["class"] == "no-scripts" for x in p.scan_gaps()) and not p.summary()["certified"], str(p.scan_gaps()))
        rc = subprocess.run([sys.executable, me, nos_case, "--check", "--quiet"], capture_output=True, text=True)
        check("cli: --check FAILS when no script is recognised (n_scripts == 0)",
              rc.returncode != 0 and "no-scripts" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        rc = subprocess.run([sys.executable, me, ok_case, "--check", "--quiet", "--engines", "r"], capture_output=True, text=True)
        check("cli: --engines that exclude every shipped script also reads as no-scripts (never OK)",
              rc.returncode != 0 and "no-scripts" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        # (c) the scanner raises (RecursionError on pathological nesting, any other defect): the script's
        #     references are unknown -> a scan-error gap, not an empty scan and not an inert event
        import contextlib
        import io
        err_case = os.path.join(base, "scanerr_case")
        _write(os.path.join(err_case, "archive", "dep", "main.do"), 'global data "dep/data"\nuse "$data/x.dta", clear\n')
        _write(os.path.join(err_case, "archive", "dep", "helper.c"), '#include "absent.h"\n')
        _touch(os.path.join(err_case, "archive", "dep", "data", "x.dta"))
        saved = SCANNERS["c"]

        def _boom(text):
            raise RecursionError("maximum recursion depth exceeded")
        try:
            SCANNERS["c"] = _boom
            p = resolve(err_case)
            g = p.scan_gaps()
            check("gap: a RecursionError in a scanner is a scan-error gap naming the script (not [] / not inert)",
                  any(x["class"] == "scan-error" and x["file"] == "dep/helper.c" and "RecursionError" in x["detail"] for x in g)
                  and not any(r.cmd == "scan-error" for r in p.refs) and not p.scan_complete(), str((g, [(r.cmd, r.status) for r in p.refs])))
            check("gap: the other scripts are still scanned around the failing one",
                  p.n_scripts == 2 and any(r.file == "dep/main.do" and r.status == "resolved" for r in p.refs), str([(r.file, r.status) for r in p.refs]))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_err = main([err_case, "--check", "--quiet"])
            check("cli: --check FAILS on a scan error (in-process, scanner patched to raise)",
                  rc_err != 0 and "scan-error" in buf.getvalue() and "dep/helper.c" in buf.getvalue(), str(rc_err) + buf.getvalue()[-300:])

            def _boom2(text):
                raise ValueError("scanner defect")
            SCANNERS["c"] = _boom2
            p = resolve(err_case)
            check("gap: any other scanner exception is the same scan-error gap (with its type and message)",
                  any(x["class"] == "scan-error" and "ValueError: scanner defect" in x["detail"] for x in p.scan_gaps()), str(p.scan_gaps()))
        finally:
            SCANNERS["c"] = saved
        p = resolve(err_case)
        check("control: with the scanner restored, the same deposit has no scan-error gap (the absent header is an unresolved reference)",
              not any(x["class"] == "scan-error" for x in p.scan_gaps()) and any(r.file == "dep/helper.c" and r.status == "unresolved" for r in p.refs), str((p.scan_gaps(), [(r.file, r.status) for r in p.refs])))
        # (d) a script with more events than MAX_EVENTS_PER_FILE: the events past the cap are never seen (here the
        #     unshipped file is named LAST), so the truncation is a recorded gap, not a silently shorter scan
        global MAX_EVENTS_PER_FILE
        trunc_case = os.path.join(base, "trunc_case")
        _write(os.path.join(trunc_case, "archive", "dep", "main.do"),
               'global data "dep/data"\n' + 'use "$data/x.dta", clear\n' * 11 + 'use "$data/absent.dta", clear\n')
        _touch(os.path.join(trunc_case, "archive", "dep", "data", "x.dta"))
        cap_saved = MAX_EVENTS_PER_FILE
        try:
            MAX_EVENTS_PER_FILE = 8
            p = resolve(trunc_case)
            g = p.scan_gaps()
            check("gap: events past MAX_EVENTS_PER_FILE -> truncated-scan gap with the event count; summary.truncated_scripts lists the script",
                  len(p.refs) == 7 and not p.unresolved() and any(x["class"] == "truncated-scan" and x["file"] == "dep/main.do" and "13 events" in x["detail"] for x in g)
                  and p.summary()["truncated_scripts"] == ["dep/main.do (13 events)"] and not p.summary()["certified"], str((len(p.refs), g, p.summary()["truncated_scripts"])))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_t = main([trunc_case, "--check", "--quiet"])
            check("cli: --check FAILS on a truncated scan (the unshipped file sits past the cap)", rc_t != 0 and "truncated-scan" in buf.getvalue(), str(rc_t) + buf.getvalue()[-300:])
        finally:
            MAX_EVENTS_PER_FILE = cap_saved
        p = resolve(trunc_case)
        check("control: under the real cap the same script is read to the end and its absent file is the unresolved reference",
              not p.scan_gaps() and [u.expanded for u in p.unresolved()] == ["{data}/absent.dta"], str((p.scan_gaps(), [u.expanded for u in p.unresolved()])))
        # (e) a loop enumerating more values than MAX_ENUM: values past the cap are never checked (r_65..r_100
        #     are not shipped here, yet every checked value resolves) -> enumeration-capped gap
        enum_case = os.path.join(base, "enum_case")
        _write(os.path.join(enum_case, "archive", "dep", "main.do"),
               'global data "dep/data"\nforvalues i = 1/100 {\n  append using "$data/r_`i\'.dta"\n}\nforvalues j = 1/3 {\n  append using "$data/s_`j\'.dta"\n}\n')
        for i in range(1, MAX_ENUM + 1):
            _touch(os.path.join(enum_case, "archive", "dep", "data", "r_%d.dta" % i))
        for j in range(1, 4):
            _touch(os.path.join(enum_case, "archive", "dep", "data", "s_%d.dta" % j))
        p = resolve(enum_case)
        ap = [r for r in by(p, "main.do", "append")]
        check("gap: forvalues 1/100 is checked for 64 values only -> reference flagged enum_capped with '64 of 100 checked', summary.enumeration_capped 1, gap listed",
              len(ap) == 2 and ap[0].enum_capped and ap[0].n_matched == MAX_ENUM and "%d of 100 checked" % MAX_ENUM in ap[0].note
              and not ap[1].enum_capped and ap[1].n_matched == 3 and p.summary()["enumeration_capped"] == 1
              and [x["class"] for x in p.scan_gaps()] == ["enumeration-capped"] and p.scan_gaps()[0]["file"] == ap[0].loc(),
              str([(r.enum_capped, r.n_matched, r.note) for r in ap] + [p.scan_gaps()]))
        rc = subprocess.run([sys.executable, me, enum_case, "--check", "--quiet"], capture_output=True, text=True)
        check("cli: --check FAILS on a capped enumeration and names the file:line", rc.returncode != 0 and "enumeration-capped" in rc.stdout and "dep/main.do:3" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        # (f) the index names a script the tree holds no readable file for: an --index listing (a manifest) ahead
        #     of the staged tree, or a dangling symlink. The tool cannot read it -> missing-script gap, never a
        #     script silently left out (the other script is still scanned)
        miss_case = os.path.join(base, "missing_case")
        _write(os.path.join(miss_case, "archive", "dep", "helper.do"), 'use "dep/data/x.dta", clear\n')
        _touch(os.path.join(miss_case, "archive", "dep", "data", "x.dta"))
        listing = os.path.join(base, "missing_listing.tsv")
        _write(listing, "path\tbytes\narchive/dep/MASTER.do\t0\narchive/dep/helper.do\t0\narchive/dep/data/x.dta\t0\n")
        p = resolve(miss_case, index_file=listing)
        check("gap: an --index listing naming a script absent on disk -> missing-script gap; the other script still scanned; not confirmed",
              p.missing_scripts == [("dep/MASTER.do", "not on disk (listed in the archive index)")] and p.n_scripts == 1
              and [(x["class"], x["file"]) for x in p.scan_gaps()] == [("missing-script", "dep/MASTER.do")]
              and p.summary()["missing_scripts"] == ["dep/MASTER.do (not on disk (listed in the archive index))"] and not p.summary()["certified"],
              str((p.missing_scripts, p.n_scripts, p.scan_gaps())))
        rc = subprocess.run([sys.executable, me, miss_case, "--check", "--quiet", "--index", listing], capture_output=True, text=True)
        check("cli: --check --index FAILS (exit 1) naming the listed-but-absent script", rc.returncode == 1 and "missing-script" in rc.stdout and "dep/MASTER.do" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        os.symlink(os.path.join("nowhere", "MASTER.do"), os.path.join(miss_case, "archive", "dep", "MASTER.do"))
        p = resolve(miss_case)
        check("gap: a dangling symlink where the walk found a script is the same missing-script gap (dangling symlink)",
              p.missing_scripts == [("dep/MASTER.do", "dangling symlink")] and [x["class"] for x in p.scan_gaps()] == ["missing-script"], str((p.missing_scripts, p.scan_gaps())))
        # (g) a walk stopped at --max-depth: the scripts and members below it were neither scanned nor indexed
        #     (recording summary.walk_truncated is not enough: --check must fail) -> walk-truncated gap, through
        #     the archive walk and through a --scripts walk alike
        deep_case = os.path.join(base, "deep_case")
        _write(os.path.join(deep_case, "archive", "dep", "top.do"), 'use "dep/data/x.dta", clear\n')
        _write(os.path.join(deep_case, "archive", "dep", "a", "b", "c", "deep.do"), 'use "dep/data/absent.dta", clear\n')
        _touch(os.path.join(deep_case, "archive", "dep", "data", "x.dta"))
        p = resolve(deep_case, max_depth=3)
        check("gap: --max-depth 3 stops above dep/a/b -> walk-truncated gap naming the directory; summary.walk_truncated_dirs; not confirmed",
              p.n_scripts == 1 and not p.unresolved() and p.walk_truncated_dirs == ["dep/a/b"] and p.summary()["walk_truncated"] is True
              and [(x["class"], x["file"]) for x in p.scan_gaps()] == [("walk-truncated", "dep/a/b")] and not p.summary()["certified"],
              str((p.n_scripts, p.walk_truncated_dirs, p.scan_gaps())))
        rc = subprocess.run([sys.executable, me, deep_case, "--check", "--quiet", "--max-depth", "3"], capture_output=True, text=True)
        check("cli: --check --max-depth FAILS (exit 1) on the truncated walk (never OK)", rc.returncode == 1 and "walk-truncated" in rc.stdout and "dep/a/b" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        rc = subprocess.run([sys.executable, me, deep_case, "--check", "--quiet"], capture_output=True, text=True)
        check("control: the full walk reads deep.do and its absent input is the unresolved reference (exit 2)", rc.returncode == 2 and "absent.dta" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        run_dir = os.path.join(deep_case, "run")
        shutil.copytree(os.path.join(deep_case, "archive", "dep"), run_dir)
        rc = subprocess.run([sys.executable, me, deep_case, "--check", "--quiet", "--scripts", run_dir, "--max-depth", "3"], capture_output=True, text=True)
        check("cli: a --scripts walk stopped at --max-depth is the same walk-truncated gap (its flag counts too); both walks named",
              rc.returncode == 1 and "walk-truncated" in rc.stdout and "dep/a/b" in rc.stdout and "also a/b/c" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        # (h) a notebook the tool cannot read (malformed JSON, JSON with no cell list) must not scan as "" -- a clean
        #     script that references nothing -> a scan-error gap; well-formed nbformat 4 and 3 notebooks are read
        nb_case = os.path.join(base, "notebook_case")
        _write(os.path.join(nb_case, "archive", "dep", "ok.py"), 'open("dep/data/x.csv")\n')
        _touch(os.path.join(nb_case, "archive", "dep", "data", "x.csv"))
        nb_path = os.path.join(nb_case, "archive", "dep", "nb.ipynb")
        _write(nb_path, '{"cells": [ this is not json')
        p = resolve(nb_case)
        check("gap: a malformed .ipynb is a scan-error gap naming it (JSONDecodeError), not an empty clean scan",
              [(x["class"], x["file"]) for x in p.scan_gaps()] == [("scan-error", "dep/nb.ipynb")] and "JSONDecodeError" in p.scan_gaps()[0]["detail"] and not p.summary()["certified"], str(p.scan_gaps()))
        _write(nb_path, json.dumps({"some": "json", "but": "no cells"}))
        rc = subprocess.run([sys.executable, me, nb_case, "--check", "--quiet"], capture_output=True, text=True)
        check("cli: --check FAILS (exit 1, scan-error) on JSON that is not a notebook", rc.returncode == 1 and "scan-error" in rc.stdout and "dep/nb.ipynb" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        _write(nb_path, json.dumps({"nbformat": 4, "cells": [{"cell_type": "code", "source": ["import pandas as pd\n", "pd.read_csv('dep/data/absent.csv')\n"]}]}))
        rc = subprocess.run([sys.executable, me, nb_case, "--check", "--quiet"], capture_output=True, text=True)
        check("control: a well-formed nbformat-4 notebook is scanned; its unshipped input is the unresolved reference (exit 2)", rc.returncode == 2 and "absent.csv" in rc.stdout and "nb.ipynb" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        _write(nb_path, json.dumps({"nbformat": 3, "worksheets": [{"cells": [{"cell_type": "code", "input": ["open('dep/data/absent3.csv')\n"]}]}]}))
        rc = subprocess.run([sys.executable, me, nb_case, "--check", "--quiet"], capture_output=True, text=True)
        check("control: an nbformat-3 notebook (worksheets / input) is scanned too (exit 2)", rc.returncode == 2 and "absent3.csv" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        # (i) a python script the parser rejects (Python 2) falls back to the line scanner, to which an unshipped
        #     input in a call split across lines is invisible, so a silent fallback would clear it (exit 0):
        #     a scan-degraded gap naming the script and the parser error; the line scanner's events are kept
        py2_case = os.path.join(base, "py2_case")
        _write(os.path.join(py2_case, "archive", "dep", "legacy.py"),
               'print "python two"\nf = open(\n    "dep/data/absent.csv")\ng = open("dep/data/x.csv")\n')
        _touch(os.path.join(py2_case, "archive", "dep", "data", "x.csv"))
        p = resolve(py2_case)
        g = p.scan_gaps()
        check("gap: a python script the ast rejects is a scan-degraded gap naming it and the SyntaxError; summary.degraded_scripts; the line scanner's shipped open still resolves; not confirmed",
              [(x["class"], x["file"]) for x in g] == [("scan-degraded", "dep/legacy.py")] and "SyntaxError" in g[0]["detail"] and "1 event(s)" in g[0]["detail"]
              and p.summary()["degraded_scripts"] == ["dep/legacy.py: " + g[0]["detail"].split(": ", 1)[1]] and not p.summary()["certified"]
              and [(r.cmd, r.status) for r in p.refs] == [("open", "resolved")], str((g, p.summary()["degraded_scripts"], [(r.cmd, r.status) for r in p.refs])))
        rc = subprocess.run([sys.executable, me, py2_case, "--check", "--quiet"], capture_output=True, text=True)
        check("cli: --check FAILS (exit 1, scan-degraded) on the Python-2 script whose multi-line open the line scanner cannot see",
              rc.returncode == 1 and "scan-degraded" in rc.stdout and "dep/legacy.py" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        sd_py2 = os.path.join(base, "py2_staging")
        rc = subprocess.run([sys.executable, me, py2_case, "--apply", "--quiet", "--staging-dir", sd_py2], capture_output=True, text=True)
        check("cli: --apply alone is REFUSED on the degraded scan (exit 1, nothing written)", rc.returncode == 1 and "REFUSED" in rc.stdout and not os.path.exists(sd_py2), str(rc.returncode) + rc.stdout[-300:])
        _write(os.path.join(py2_case, "archive", "dep", "legacy.py"), 'print "python two"\nf = open("dep/data/absent.csv")\n')
        rc = subprocess.run([sys.executable, me, py2_case, "--check", "--quiet"], capture_output=True, text=True)
        check("cli: a one-line open the line scanner DOES see: exit 2 (the unresolved input outranks) with the scan-degraded gap still listed",
              rc.returncode == 2 and "absent.csv" in rc.stdout and "scan-degraded" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        _write(os.path.join(py2_case, "archive", "dep", "legacy.py"), 'f = open(\n    "dep/data/absent.csv")\n')
        rc = subprocess.run([sys.executable, me, py2_case, "--check", "--quiet"], capture_output=True, text=True)
        check("control: the same multi-line open in Python-3 syntax parses -> no gap, its absent input is the unresolved reference (exit 2)",
              rc.returncode == 2 and "absent.csv" in rc.stdout and "scan-degraded" not in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        # (j) a directory the walk cannot list (permission denied, an I/O error) is never skipped silently: the
        #     scripts and members below it are unknown, so --check must not print OK -> a walk-error gap naming it,
        #     through the archive walk and a --scripts walk alike (os.scandir patched to deny, then a real chmod-000
        #     directory)
        lk_case = os.path.join(base, "locked_case")
        _write(os.path.join(lk_case, "archive", "dep", "ok.py"), 'open("dep/data/x.csv")\n')
        _write(os.path.join(lk_case, "archive", "dep", "locked", "main.py"), 'open("dep/data/absent.csv")\n')
        _touch(os.path.join(lk_case, "archive", "dep", "data", "x.csv"))
        locked_dir = os.path.join(lk_case, "archive", "dep", "locked")
        run_lk = os.path.join(lk_case, "run")
        shutil.copytree(os.path.join(lk_case, "archive", "dep"), run_lk)
        real_scandir = os.scandir

        def _scandir_denied(path=".", *a, **k):
            ap = os.path.abspath(str(path))
            if os.path.basename(ap) == "locked" and ap.startswith(lk_case):
                raise PermissionError(13, "Permission denied", str(path))
            return real_scandir(path, *a, **k)
        os.scandir = _scandir_denied
        try:
            p = resolve(lk_case)
            check("gap: a directory the archive walk cannot list is a walk-error gap naming it (PermissionError); summary.walk_errors; the other script still scanned; not confirmed",
                  [(x["class"], x["file"]) for x in p.scan_gaps()] == [("walk-error", "dep/locked")] and "PermissionError" in p.scan_gaps()[0]["detail"]
                  and p.summary()["walk_errors"] == ["dep/locked (PermissionError: Permission denied)"] and p.n_scripts == 1 and not p.summary()["certified"],
                  str((p.scan_gaps(), p.summary()["walk_errors"], p.n_scripts)))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_lk = main([lk_case, "--check", "--quiet"])
            check("cli: --check FAILS (exit 1, walk-error dep/locked) on the directory the walk cannot list (in-process, os.scandir patched)",
                  rc_lk == 1 and "walk-error" in buf.getvalue() and "dep/locked" in buf.getvalue(), str(rc_lk) + buf.getvalue()[-300:])
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_lk2 = main([lk_case, "--check", "--quiet", "--scripts", run_lk])
            check("cli: a --scripts walk that cannot list a directory is the same walk-error gap; both walks named",
                  rc_lk2 == 1 and "walk-error dep/locked" in buf.getvalue() and "walk-error locked" in buf.getvalue(), str(rc_lk2) + buf.getvalue()[-300:])
        finally:
            os.scandir = real_scandir
        if getattr(os, "geteuid", lambda: -1)() != 0:
            os.chmod(locked_dir, 0)
            try:
                rc = subprocess.run([sys.executable, me, lk_case, "--check", "--quiet"], capture_output=True, text=True)
            finally:
                os.chmod(locked_dir, 0o700)
            check("cli: a real permission-denied directory (chmod 000, a subprocess) -> exit 1 walk-error dep/locked",
                  rc.returncode == 1 and "walk-error" in rc.stdout and "dep/locked" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        else:
            check("cli: SKIP the real chmod-000 probe under euid 0 (permission bits do not bind)", True)
        p = resolve(lk_case)
        check("control: with the directory listable the script below it is read and its absent input is the unresolved reference (no walk-error gap)",
              not p.scan_gaps() and any(r.file == "dep/locked/main.py" and r.status == "unresolved" for r in p.refs), str((p.scan_gaps(), [(r.file, r.status) for r in p.refs])))
        # (k) apply() guards every write, the links' parents included: a `mkdirs -> archive/` symlink planted in the
        #     staging tree (through which os.makedirs would create a directory inside archive/) and a planted
        #     staging.json / APPLY.json symlink to an archive file (through which the write would overwrite that
        #     file) -> both refused, archive/ unchanged
        pl_case = os.path.join(base, "planted_case")
        _write(os.path.join(pl_case, "archive", "dep", "main.py"), 'import pandas as pd\ndf = pd.read_csv("dep/data/x.csv")\ndf.to_csv("dep/out/r.csv")\n')
        _write(os.path.join(pl_case, "archive", "dep", "data", "x.csv"), "a\n1\n")
        p = resolve(pl_case)

        def _pl_arch():
            return sorted(os.path.relpath(os.path.join(dp, f), pl_case) for dp, dn, fn in os.walk(os.path.join(pl_case, "archive")) for f in dn + fn)
        pl_before = _pl_arch()
        check("control: the planted-link fixture is confirmed with one mkdir proposal (dep/out)", p.summary()["certified"] and [m["dir"] for m in p.mkdirs()] == ["dep/out"], str(p.summary()))
        sd_mk = os.path.join(pl_case, "port", "staging_mkdirs")
        os.makedirs(sd_mk)
        os.symlink(os.path.join(pl_case, "archive"), os.path.join(sd_mk, "mkdirs"))
        try:
            apply(p, staging_dir=sd_mk)
            check("apply: refuses a mkdir whose parent (staging/mkdirs) is a symlink into archive/ (no archive/dep/out created); archive/ unchanged", False, "written")
        except ValueError as e:
            check("apply: refuses a mkdir whose parent (staging/mkdirs) is a symlink into archive/ (no archive/dep/out created); archive/ unchanged",
                  "archive" in str(e) and _pl_arch() == pl_before and not os.path.exists(os.path.join(pl_case, "archive", "dep", "out")), str(e))
        for fn in ("staging.json", "APPLY.json"):
            sd_rc = os.path.join(pl_case, "port", "staging_" + fn.split(".")[0].lower())
            os.makedirs(sd_rc)
            os.symlink(os.path.join(pl_case, "archive", "dep", "data", "x.csv"), os.path.join(sd_rc, fn))
            try:
                apply(p, staging_dir=sd_rc)
                ok_rc, why = False, "written"
            except ValueError as e:
                ok_rc, why = "archive" in str(e), str(e)
            check("apply: refuses a planted %s symlink to an archive file (nothing written through it); the file intact" % fn,
                  ok_rc and _read_text(os.path.join(pl_case, "archive", "dep", "data", "x.csv")) == "a\n1\n", why)
        rec_pl = apply(p, staging_dir=os.path.join(pl_case, "archive_copy", "staging"))
        check("control: the same plan applies into a sibling archive_copy/ (mkdirs/dep/out created there, both JSON files written, archive/ unchanged)",
              rec_pl["certified"] and rec_pl["archive_touched"] is False and os.path.isdir(os.path.join(pl_case, "archive_copy", "staging", "mkdirs", "dep", "out"))
              and os.path.isfile(os.path.join(pl_case, "archive_copy", "staging", "APPLY.json")) and _pl_arch() == pl_before, str(rec_pl))
        rc = subprocess.run([sys.executable, me, cases["stata_case"], "--check", "--quiet"], capture_output=True, text=True)
        check("cli: --check exits 2 (inputs not staged) and names the unresolved reference", rc.returncode == EXIT_INPUTS_NOT_STAGED == 2 and "nothing_here" in rc.stdout, str(rc.returncode) + rc.stdout[-300:])
        rc = subprocess.run([sys.executable, me, ok_case, "--check"], capture_output=True, text=True)
        check("cli: --check exits 0 on a clean deposit", rc.returncode == 0, rc.stdout[-200:])
        rc = subprocess.run([sys.executable, me, os.path.join(base, "empty_case"), "--check"], capture_output=True, text=True)
        check("cli: --check exits 2 when archive/ is not staged", rc.returncode == 2, rc.stdout[-200:])
        rc = subprocess.run([sys.executable, me, big_case, "--check", "--quiet"], capture_output=True, text=True)
        check("cli: --check exits 1 (scan incomplete) on a gap with no unresolved reference proven", rc.returncode == EXIT_SCAN_INCOMPLETE == 1, str(rc.returncode) + rc.stdout[-200:])
        rc = subprocess.run([sys.executable, me, err_case, "--check", "--quiet", "--engines", "c"], capture_output=True, text=True)
        check("cli: an unresolved reference outranks a gap: exit 2 (here the absent header, scan complete)", rc.returncode == 2, str(rc.returncode) + rc.stdout[-200:])
        # --apply gates on the same blockers as --check
        sd = os.path.join(base, "apply_refused_staging")
        rc = subprocess.run([sys.executable, me, cases["stata_case"], "--apply", "--quiet", "--staging-dir", sd], capture_output=True, text=True)
        check("cli: --apply alone is REFUSED on an unresolved reference (exit 2, nothing written)",
              rc.returncode == 2 and "REFUSED" in rc.stdout and "nothing_here" in rc.stdout and not os.path.exists(sd), str(rc.returncode) + rc.stdout[-300:])
        rc = subprocess.run([sys.executable, me, big_case, "--apply", "--quiet", "--staging-dir", sd], capture_output=True, text=True)
        check("cli: --apply alone is REFUSED on a scan gap (exit 1, nothing written)",
              rc.returncode == 1 and "REFUSED" in rc.stdout and "skipped-script" in rc.stdout and not os.path.exists(sd), str(rc.returncode) + rc.stdout[-300:])
        rc = subprocess.run([sys.executable, me, cases["stata_case"], "--apply", "--partial", "--quiet", "--staging-dir", sd], capture_output=True, text=True)
        ap_json = os.path.join(sd, "APPLY.json")
        check("cli: --apply --partial writes and APPLY.json records partial=true with the unresolved list",
              rc.returncode == 0 and "PARTIAL" in rc.stdout and os.path.isfile(ap_json) and json.load(open(ap_json))["partial"] is True
              and [u["expanded"] for u in json.load(open(ap_json))["unresolved"]] == ["nothing_here.dta"], str(rc.returncode) + rc.stdout[-300:])
        sd2 = os.path.join(base, "apply_clean_staging")
        rc = subprocess.run([sys.executable, me, ok_case, "--apply", "--check", "--quiet", "--staging-dir", sd2], capture_output=True, text=True)
        check("cli: --apply on a confirmed plan writes with partial=false and --check reads OK (exit 0)",
              rc.returncode == 0 and os.path.isfile(os.path.join(sd2, "APPLY.json")) and json.load(open(os.path.join(sd2, "APPLY.json")))["partial"] is False
              and json.load(open(os.path.join(sd2, "APPLY.json")))["certified"] is True, str(rc.returncode) + rc.stdout[-300:])
        out_json = os.path.join(base, "plan.json")
        rc = subprocess.run([sys.executable, me, ok_case, "--json", out_json, "--quiet"], capture_output=True, text=True)
        check("cli: --json writes the plan", rc.returncode == 0 and os.path.isfile(out_json) and json.load(open(out_json))["tool"] == "staging_resolver")
    finally:
        if keep:
            print("selftest fixtures kept under %s" % base)
        else:
            shutil.rmtree(base, ignore_errors=True)
    n_ok = sum(1 for _, ok, _ in results if ok)
    for name, ok, detail in results:
        print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("" if ok else "  -- " + detail)))
    print("staging_resolver selftest: %d/%d PASS" % (n_ok, len(results)))
    return 0 if n_ok == len(results) else 1


# ----------------------------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------------------------
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "selftest":
        return selftest(keep="--keep" in argv)
    ap = argparse.ArgumentParser(description="resolve a deposit's data roots from its scripts' own use/load targets")
    ap.add_argument("case_dir", help="case folder (holds archive/)")
    ap.add_argument("--archive", default=None, help="the staged deposit directory (default <case_dir>/archive)")
    ap.add_argument("--scripts", default=None, help="scan scripts here instead of the archive (e.g. a run copy)")
    ap.add_argument("--index", default=None, help="archive listing (one path per line / manifest TSV) used instead of a walk")
    ap.add_argument("--max-depth", type=int, default=10, help="walk depth cap under archive/ (default 10)")
    ap.add_argument("--engines", default=",".join(ENGINES), help="comma list of engines to scan")
    ap.add_argument("--json", default=None, help="write staging.json here")
    ap.add_argument("--tsv", default=None, help="write the one-row-per-reference table here")
    ap.add_argument("--check", action="store_true",
                    help="exit 2 listing every unresolved input reference (inputs not staged), 1 when the scan is incomplete, 0 only when every script was read to the end and every input resolves")
    ap.add_argument("--apply", action="store_true",
                    help="write the plan into <case_dir>/port/staging/; refused (nothing written) when the plan has a scan gap or an unresolved input reference")
    ap.add_argument("--partial", action="store_true",
                    help="with --apply: stage what resolves even though the plan has gaps / unresolved references, recorded as partial in APPLY.json")
    ap.add_argument("--staging-dir", default=None, help="override the --apply target (never inside archive/)")
    ap.add_argument("--quiet", action="store_true", help="print only the verdict / unresolved lines")
    ap.add_argument("--verbose", action="store_true", help="print every reference")
    a = ap.parse_args(argv)
    engines = tuple(e.strip() for e in a.engines.split(",") if e.strip())
    try:
        plan = resolve(a.case_dir, archive=a.archive, scripts=a.scripts, index_file=a.index,
                       max_depth=a.max_depth, engines=engines)
    except FileNotFoundError as e:
        print("STAGING: inputs not staged -- %s" % e)
        return EXIT_INPUTS_NOT_STAGED
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(plan.to_dict(), fh, indent=1)
    if a.tsv:
        with open(a.tsv, "w", encoding="utf-8") as fh:
            fh.write(plan.to_tsv())
    if not a.quiet:
        print(plan.report(verbose=a.verbose))
    if a.apply:
        blk = plan.blockers()
        if blk and not a.partial:
            print("STAGING APPLY: REFUSED -- %d scan gap(s), %d unresolved reference(s); nothing written (pass --partial to stage what resolves and record the rest):" % (
                len(plan.scan_gaps()), len(plan.unresolved())))
            for b in blk:
                print("  %s %s: %s" % (b["class"], b["file"] or "-", b["detail"]))
            return EXIT_INPUTS_NOT_STAGED if plan.unresolved() else EXIT_SCAN_INCOMPLETE
        try:
            rec = apply(plan, staging_dir=a.staging_dir, partial=a.partial)
        except ValueError as e:
            print("STAGING APPLY: REFUSED -- %s" % e)
            return EXIT_INPUTS_NOT_STAGED
        print("STAGING APPLY: %d entries written under %s (archive untouched%s)" % (
            len(rec["written"]), rec["staging_dir"],
            "; PARTIAL -- %d scan gap(s), %d unresolved reference(s) recorded in APPLY.json" % (len(rec["scan_gaps"]), len(rec["unresolved"])) if rec["partial"] else ""))
    if a.check:
        gaps = plan.scan_gaps()
        un = plan.unresolved()
        offs = plan.offsets()
        if gaps or un:
            print("STAGING CHECK: FAIL -- %d scan gap(s), %d unresolved reference(s):" % (len(gaps), len(un)))
            for g in gaps:
                print("  SCAN-GAP %s %s: %s" % (g["class"], g["file"] or "-", g["detail"]))
            for r in un:
                print("  %s  %s %s  %s  [%s]%s" % (r.loc(), r.engine, r.cmd, r.expanded, r.status, (" " + r.note) if r.note else ""))
            # 2 = inputs not staged (the entrypoint's status: an input the code names is not in the archive),
            # 1 = the scan is incomplete, so nothing is confirmed either way
            return EXIT_INPUTS_NOT_STAGED if un else EXIT_SCAN_INCOMPLETE
        print("STAGING CHECK: OK -- %d script(s) read to the end, every input reference resolves (%d references, %d root offset(s) proposed, %d symlink(s))" % (
            plan.n_scripts, len(plan.refs), len(offs), len(plan.symlinks())))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
