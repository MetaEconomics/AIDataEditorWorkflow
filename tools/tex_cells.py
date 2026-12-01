#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""tex_cells.py -- reference parser for LaTeX table bodies (tabular / tabular* / tabularx /
longtable, booktabs rules, estout/esttab/outreg2/stargazer output) into a cell grid that KEEPS
EVERY CELL. One stdlib file; a case's port/run_all.py, a verify scaffold, or a census script
imports it from the repository (`tools/tex_cells.py`) or from a vendored copy beside the runner.

Archive-side anchors are read from the archive's rendered `.tex` tables
(WORKFLOW.md phase 2, archive side). Two defect classes of a row splitter (one that splits
each row on `&` and reads the pieces BEFORE the terminator) lose cells silently; this reader
guarantees neither occurs:

  D1  the TERMINAL cell of every row is dropped: a splitter that takes the text before each
      `&` never sees the piece between the last `&` and the row terminator `\\`, so the last
      column of every table (the last specification, the last statistic) is never censused;
  D2  estout's stacked statistic rows are read by their wrapper: a reader that recognises the
      `(se)` row under a coefficient but not a `[p]` row skips the bracket rows, so
      randomization-inference p-values (and any statistic estout prints in brackets or braces)
      are never censused, and the table looks "complete" at the coefficient/SE level.

This module is the single
reference reader; the selftest pins the two classes as synthetic fixtures with a naive
splitter as the negative control (it must lose exactly the cells the fixtures describe).

WHAT IS PARSED
==============
- Environments: `\\begin{tabular}`, `tabular*`, `tabularx`, `tabulary`, `xltabular`, `longtable`,
  `longtabu`, `tabu`, `supertabular`, `xtabular`, and tabularray's `tblr` / `longtblr` /
  `talltblr` (their `{inner spec}` is kept as `colspec`, uncounted). Column specs (with
  `*{n}{spec}` repeats, `p{}`/`m{}`/`b{}`, `S`, `X`, `D{}{}{}`, `@{}`, `!{}`, `>{}`, `<{}`,
  rules `|`) are counted so `Table.ncols_spec` is available; rows are NOT truncated or padded
  to it unless `pad=True` is asked for. A file with no recognised environment (an esttab
  `fragment`, an outreg2 body, a body inside `table`/`center` or an unknown table package's
  environment) is read as ONE bare body: wrapper environments never hide its terminators.
- Comments: `%` to end of line, except an escaped `\\%` (a literal percent sign, common in
  tables). Comment text never reaches a cell.
- Row terminators: `\\\\`, `\\\\*`, `\\\\[len]`, `\\tabularnewline`, `\\cr`, at brace depth 0 only --
  a `\\\\` inside `\\multicolumn{1}{p{3cm}}{a \\\\ b}`, `\\parbox{}{}`, `\\makecell{}` or a nested
  CELL-LEVEL environment (`$\\begin{array}..\\end{array}$`, matrices, `cases`, `aligned`,
  `minipage`, a nested `tabular`) is cell content, not a row end. The text after the LAST terminator and before `\\end{...}` is a row too when it
  carries any cell (the unterminated final row). Macro definitions in the file (`\\def\\sym#1{..}`,
  `\\newcommand`) and a brace group wrapping a bare fragment are stripped before splitting.
- Cell separators: `&` at brace depth 0; `\\&` is a literal ampersand and stays in the text.
- `\\multicolumn{n}{spec}{content}`: expanded to `n` grid cells (content in the first, the rest
  empty with `span_of` pointing back) so column indices line up with the header; `expand=False`
  keeps one cell with `span=n`. `\\multirow{n}{w}{content}` and `\\makecell{content}` unwrap.
- Rules and layout commands (`\\toprule`, `\\midrule`, `\\bottomrule`, `\\hline`, `\\cline`,
  `\\cmidrule`, `\\specialrule`, `\\addlinespace`, `\\noalign`, `\\hdashline`, `\\cdashline`,
  `\\endhead`/`\\endfirsthead`/`\\endfoot`/`\\endlastfoot`, `\\rowcolor`, `\\cellcolor`,
  `\\arrayrulecolor`, font-size switches, `\\centering`, `\\caption{}`, `\\label{}`) are stripped
  from cell text; a physical row that carried only rules/layout, or only empty cells (a
  spacer row), is not a row -- its rule count is recorded on the next data row as
  `rules_before`. A rule ends an estout stack (a statistic row never follows a rule).
- Cell classification (`Cell.kind`): `empty`, `number` (a bare numeric), `paren` `(x)`,
  `bracket` `[x]`, `brace` `\\{x\\}` (escaped braces, the third estout wrapper), `text`. A bare
  brace group `{x}` (a siunitx `S`-column escape, a plain TeX group) prints without braces and
  is unwrapped, so `{(0.01)}` is a `paren` cell and `{0.12}` a `number`. The numeric value
  (`Cell.value`), the digits exactly as printed (`Cell.printed`, e.g. `-0.0450` keeps its
  trailing zero), the wrapper, and the significance marker (`Cell.marker`: the marker's
  content -- `***` from `***`, `\\sym{***}` or `$^{***}$`; `a` from `\\textsuperscript{a}`;
  `\\dagger`) are separated; `Cell.stars` counts asterisks. Recognised numeric forms: `-0.12`,
  `$-$0.12`, `\\(-\\)0.12`, `\\textminus0.12`, U+2212, en dash used as a minus, thousands commas
  `12,345` or `12{,}345`, `0.5\\%`, `1.2e-05`, `$1.2\\times 10^{-5}$`, `1.2 \\times 10^{-5}`
  inside `\\num{}` or `\\numprint{}`, and relational bounds as p-values are printed --
  `<0.001`, `$<$0.001`, `\\textless 0.01`, `$\\leq$0.05` -- which are numeric cells whose
  `printed` keeps the relation (`<0.001`, `<=0.05`) and whose `value` is the bound.
- estout stacks (`stacked_blocks`): a block is a labelled row with numeric or wrapped cells,
  followed by any number of rows whose label cell is empty and whose non-empty cells are ALL
  wrapped (paren/bracket/brace) or bare numbers under a wrapped column. Every such row is
  kept and reported by wrapper kind, so `[p]` rows (randomization-inference p-values,
  q-values, bootstrap p-values) are censused exactly like `(se)` rows. A label printed on its
  own line (`Treatment effect \\\\` then an unlabelled numeric row) heads the block that follows.

API
===
    parse_tables(text, expand=True, pad=False) -> list[Table]
    tex_cells(text, expand=True) -> list[list[str]]         # rows of cell strings, every cell
    numeric_cells(text, expand=True) -> list[NumericCell]   # (table, row, col, Cell) flat view
    stacked_blocks(table) -> list[Block]                     # estout-style label/coef/stat stacks
    Table.grid() -> list[list[str]]; Table.to_dict(); Cell.to_dict()

CLI
===
    tex_cells.py FILE [FILE ...] [--json | --tsv | --numeric] [--no-expand]
    tex_cells.py selftest [--fixtures-dir DIR] [--regenerate] [--seeds N]
    tex_cells.py --selftest

`selftest` parses every `tools/tex_cells_selftest/fixtures/*.tex`, compares the grid and the
stacked-block report against the committed `*.expected.json` (`--regenerate` rewrites them),
runs the negative control (the naive `&`-before-terminator splitter must lose exactly the
cells that the two fixtures `D1_terminal` / `D2_bracket_rows` document), and re-runs
the whole report in `N` child interpreters under `PYTHONHASHSEED=0..N-1` (default 6; `0` skips):
every child must reproduce the parent's report byte for byte. Exit 0 iff all assertions pass.

Fixtures. D1 / D2 pin the two defect classes; F03-F19 pin the cell rules (`\\(..\\)` math delimiters
around stars or a minus keep the cell numeric; relational p-values `[<0.001]` are numeric bounds; a
bare brace group `{(0.01)}` (siunitx S column) is a `paren` cell and `{0.12}` a `number`; a `\\\\`
inside a nested non-table environment (`array`, `cases`) is cell content; a label on its own line
heads the stack under it; a body inside an unrecognised wrapper environment keeps its rows);
`F20_mixedwrap` pins `_is_stat_row`: a statistic row mixing `(..)` and `[..]` takes its `kind` from
its most frequent wrapper, a tie going to the wrapper printed first (leftmost column), so the report
is a function of the input only and never of the hash seed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field

__version__ = "0.1.0"

# --------------------------------------------------------------------------- environments

_ENV_NAMES = ("tabular*", "tabularx", "tabular", "tabulary", "xltabular", "longtable",
              "longtabu", "tabu", "supertabular", "xtabular", "tblr", "longtblr", "talltblr")
_ENV_WIDTH_FIRST = ("tabular*", "tabularx", "tabulary", "xltabular", "tabu", "longtabu")
_R_BEGIN = re.compile(r"\\begin\s*\{(" + "|".join(re.escape(e) for e in _ENV_NAMES) + r")\}")
_R_END = re.compile(r"\\end\s*\{(" + "|".join(re.escape(e) for e in _ENV_NAMES) + r")\}")
# CELL-LEVEL environments nested in a body (math arrays/matrices/cases, aligned, minipage, a
# nested tabular) are one group for row/cell splitting: their `\\` and `&` are content.
# Not every environment: a wrapper the body may sit inside when no table
# environment is recognised (`table`, `center`, `threeparttable`, an unknown table package)
# must not hide the body's own terminators.
_CELL_ENV_NAMES = _ENV_NAMES + ("array", "matrix", "pmatrix", "bmatrix", "Bmatrix", "vmatrix",
                                "Vmatrix", "smallmatrix", "cases", "dcases", "rcases", "aligned",
                                "gathered", "split", "subarray", "minipage", "tabbing")
_R_CELL_ENV_BEGIN = re.compile(r"\\begin\s*\{(" + "|".join(re.escape(e) for e in _CELL_ENV_NAMES)
                               + r")\*?\}")
_R_CELL_ENV_END = re.compile(r"\\end\s*\{(" + "|".join(re.escape(e) for e in _CELL_ENV_NAMES)
                             + r")\*?\}")
# macro definitions that estout/esttab print around a table (`\def\sym#1{..}`) and that a
# hand-edited file may carry inside a bare fragment: stripped before splitting.
_R_MACRO_DEF = re.compile(r"\\(?:def|gdef|edef)\s*\\[A-Za-z@]+(?:\s*#\d)*\s*(?=\{)"
                          r"|\\(?:re)?newcommand\*?\s*(?:\{\s*\\[A-Za-z@]+\s*\}|\\[A-Za-z@]+)"
                          r"\s*(?:\[[^\]]*\]\s*)*(?=\{)"
                          r"|\\providecommand\*?\s*(?:\{\s*\\[A-Za-z@]+\s*\}|\\[A-Za-z@]+)"
                          r"\s*(?:\[[^\]]*\]\s*)*(?=\{)")

# rule / layout commands that carry no cell content. Order matters only for readability.
_R_RULES = re.compile(
    r"\\(?:toprule|midrule|bottomrule|hline|hdashline|morecmidrules)\b(?:\[[^\]]*\])?"
    r"|\\(?:cline|cdashline)\s*\{[^}]*\}"
    r"|\\cmidrule\s*(?:\([^)]*\))?\s*(?:\[[^\]]*\])?\s*\{[^}]*\}"
    r"|\\specialrule\s*\{[^}]*\}\s*\{[^}]*\}\s*\{[^}]*\}"
    r"|\\addlinespace\b(?:\[[^\]]*\])?"
    r"|\\noalign\s*\{(?:[^{}]|\{[^{}]*\})*\}"
)
_R_LAYOUT = re.compile(
    r"\\(?:endhead|endfirsthead|endfoot|endlastfoot|centering|raggedright|raggedleft"
    r"|footnotesize|scriptsize|tiny|small|normalsize|large|Large|LARGE|huge|Huge"
    r"|bfseries|itshape|scshape|slshape|upshape|mdseries|rmfamily|sffamily|ttfamily"
    r"|bf|it|rm|sc|sf|tt|em|sl|newline"
    r"|singlespacing|onehalfspacing|doublespacing|relax|strut)(?![A-Za-z])"
    r"|\\(?:rowcolor|cellcolor|arrayrulecolor)\s*(?:\[[^\]]*\])?\s*\{[^}]*\}"
    r"|\\(?:caption|label)\s*(?:\[[^\]]*\])?\s*\{(?:[^{}]|\{[^{}]*\})*\}"
    r"|\\(?:vspace|hspace|vskip|hskip)\*?\s*\{[^}]*\}"
    r"|\\(?:setlength|renewcommand|extrarowheight)\s*\{[^}]*\}\s*\{[^}]*\}"
    r"|\\(?:rule)\s*\{[^}]*\}\s*\{[^}]*\}"
)
_R_TERMINATOR = re.compile(r"\\\\\*?(?:\s*\[[^\]]*\])?|\\tabularnewline\b|\\cr\b")

_UNWRAP_ONE = ("textbf", "textit", "textsc", "texttt", "textrm", "textsf", "emph", "text",
               "mathrm", "mathbf", "mathit", "makecell", "num", "numprint", "tablenum",
               "underline", "uline", "textcolor")  # textcolor handled with 2 args below
_UNWRAP_TWO_KEEP_LAST = ("textcolor", "multirow", "parbox", "raisebox")


# --------------------------------------------------------------------------- data model

@dataclass
class Cell:
    raw: str                       # text between separators after comment stripping (verbatim)
    text: str                      # cleaned text (wrappers unwrapped, layout stripped, trimmed)
    col: int                       # grid column index (after multicolumn expansion)
    span: int = 1                  # >1 for the head cell of a \multicolumn
    span_of: int | None = None     # for expanded filler cells: column of the head cell
    kind: str = "empty"            # empty | number | paren | bracket | brace | text
    value: float | None = None     # parsed numeric value (None when not numeric)
    printed: str = ""              # the digits exactly as printed (sign normalised to '-')
    wrapper: str = ""              # '' | '()' | '[]' | '{}'
    marker: str = ""               # significance marker content ('***', 'a', '\dagger', ...)
    stars: int = 0                 # number of asterisks in marker

    def to_dict(self):
        return {"col": self.col, "text": self.text, "kind": self.kind, "value": self.value,
                "printed": self.printed, "wrapper": self.wrapper, "marker": self.marker,
                "stars": self.stars, "span": self.span, "span_of": self.span_of}


@dataclass
class Row:
    cells: list[Cell]
    lineno: int                    # 1-based line of the row's first non-blank character
    rules_before: int = 0          # rule commands seen since the previous data row
    terminated: bool = True        # False for the unterminated final row

    @property
    def label(self) -> str:
        return self.cells[0].text if self.cells else ""

    def texts(self) -> list[str]:
        return [c.text for c in self.cells]

    def to_dict(self):
        return {"lineno": self.lineno, "rules_before": self.rules_before,
                "terminated": self.terminated, "cells": [c.to_dict() for c in self.cells]}


@dataclass
class Table:
    env: str                       # environment name, or 'body' for a bare fragment
    colspec: str
    ncols_spec: int | None
    rows: list[Row]
    lineno: int

    @property
    def ncols(self) -> int:
        return max((len(r.cells) for r in self.rows), default=0)

    def grid(self) -> list[list[str]]:
        return [r.texts() for r in self.rows]

    def to_dict(self):
        return {"env": self.env, "colspec": self.colspec, "ncols_spec": self.ncols_spec,
                "ncols": self.ncols, "lineno": self.lineno,
                "rows": [r.to_dict() for r in self.rows]}


@dataclass
class NumericCell:
    table: int
    row: int
    col: int
    cell: Cell


@dataclass
class Block:
    """An estout-style stack: a labelled row plus the statistic rows printed under it."""
    label: str
    head: Row
    stat_rows: list[tuple[str, Row]] = field(default_factory=list)   # (wrapper kind, row)

    def to_dict(self):
        return {"label": self.label, "head_lineno": self.head.lineno,
                "head": self.head.texts(),
                "stat_rows": [{"kind": k, "lineno": r.lineno, "cells": r.texts()}
                              for k, r in self.stat_rows]}


# --------------------------------------------------------------------------- comments

def strip_comments(text: str) -> str:
    """Remove `%` comments per line, keeping `\\%` (escaped) and the line structure."""
    out = []
    for line in text.split("\n"):
        i, n = 0, len(line)
        cut = None
        while i < n:
            ch = line[i]
            if ch == "\\":
                i += 2
                continue
            if ch == "%":
                cut = i
                break
            i += 1
        out.append(line if cut is None else line[:cut])
    return "\n".join(out)


# --------------------------------------------------------------------------- brace helpers

def _find_group(s: str, i: int) -> tuple[str, int] | None:
    """s[i] == '{': return (content, index after the matching '}')."""
    if i >= len(s) or s[i] != "{":
        return None
    depth, j = 0, i
    while j < len(s):
        ch = s[j]
        if ch == "\\":
            j += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    return None


def _skip_ws(s: str, i: int) -> int:
    while i < len(s) and s[i] in " \t\n\r":
        i += 1
    return i


def _split_depth0(s: str) -> tuple[list[tuple[str, int]], bool, str]:
    """Split a table body into rows at depth-0 terminators; each row is (raw, offset).

    Returns (rows, last_terminated, trailing) where `trailing` is the text after the last
    terminator (a candidate unterminated row)."""
    rows, depth, start, i, n = [], 0, 0, 0, len(s)
    while i < n:
        ch = s[i]
        if ch == "\\":
            mb = _R_CELL_ENV_BEGIN.match(s, i)
            if mb:                                    # a nested cell-level environment is one group
                depth += 1
                i = mb.end()
                continue
            me = _R_CELL_ENV_END.match(s, i)
            if me:
                depth = max(0, depth - 1)
                i = me.end()
                continue
            m = _R_TERMINATOR.match(s, i) if depth == 0 else None
            if m:
                rows.append((s[start:i], start))
                i = m.end()
                start = i
                continue
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth = max(0, depth - 1)
        i += 1
    return rows, True, s[start:]


def _split_cells_depth0(s: str) -> list[str]:
    cells, depth, start, i, n = [], 0, 0, 0, len(s)
    while i < n:
        ch = s[i]
        if ch == "\\":
            mb = _R_CELL_ENV_BEGIN.match(s, i)
            if mb:
                depth += 1
                i = mb.end()
                continue
            me = _R_CELL_ENV_END.match(s, i)
            if me:
                depth = max(0, depth - 1)
                i = me.end()
                continue
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth = max(0, depth - 1)
        elif ch == "&" and depth == 0:
            cells.append(s[start:i])
            start = i + 1
        i += 1
    cells.append(s[start:])
    return cells


# --------------------------------------------------------------------------- colspec

def count_colspec(spec: str) -> int | None:
    """Count columns in a tabular column specification; None when it cannot be read."""
    spec = spec.strip()
    if not spec:
        return None
    # expand *{n}{spec}
    while True:
        m = re.search(r"\*\s*\{\s*(\d+)\s*\}", spec)
        if not m:
            break
        g = _find_group(spec, _skip_ws(spec, m.end()))
        if g is None:
            return None
        inner, end = g
        spec = spec[:m.start()] + inner * int(m.group(1)) + spec[end:]
    n, i = 0, 0
    while i < len(spec):
        ch = spec[i]
        if ch in " \t\n\r|:":
            i += 1
            continue
        if ch in "lcrXSNJ":
            n += 1
            i += 1
            continue
        if ch in "pmb":                          # p{width} m{width} b{width}
            g = _find_group(spec, _skip_ws(spec, i + 1))
            if g is None:
                return None
            n += 1
            i = g[1]
            continue
        if ch == "D":                            # D{sep}{sep}{places}
            j = i + 1
            for _ in range(3):
                g = _find_group(spec, _skip_ws(spec, j))
                if g is None:
                    return None
                j = g[1]
            n += 1
            i = j
            continue
        if ch in "@!><":                         # @{..} !{..} >{..} <{..}: no column
            g = _find_group(spec, _skip_ws(spec, i + 1))
            if g is None:
                return None
            i = g[1]
            continue
        if ch == "s" and spec.startswith("s[", i):    # siunitx S[...] options
            e = spec.find("]", i)
            if e == -1:
                return None
            i = e + 1
            continue
        if ch == "[":                            # column options, e.g. S[table-format=1.3]
            e = spec.find("]", i)
            if e == -1:
                return None
            i = e + 1
            continue
        return None
    return n


# --------------------------------------------------------------------------- cell cleaning

def _unwrap_commands(t: str) -> str:
    """Unwrap known one-argument text commands; strip layout; keep the content."""
    changed = True
    while changed:
        changed = False
        for name in _UNWRAP_TWO_KEEP_LAST:
            pat = "\\" + name
            j = t.find(pat)
            while j != -1:
                k = j + len(pat)
                # optional [..] then one or more groups; keep the LAST group's content
                k = _skip_ws(t, k)
                while k < len(t) and t[k] == "[":
                    e = t.find("]", k)
                    if e == -1:
                        break
                    k = _skip_ws(t, e + 1)
                groups = []
                while True:
                    g = _find_group(t, _skip_ws(t, k))
                    if g is None:
                        break
                    groups.append(g[0])
                    k = g[1]
                    if name == "multirow" and len(groups) == 3:
                        break
                    if name == "textcolor" and len(groups) == 2:
                        break
                    if name in ("parbox", "raisebox") and len(groups) == 2:
                        break
                if not groups:
                    break
                t = t[:j] + groups[-1] + t[k:]
                changed = True
                j = t.find(pat)
        for name in _UNWRAP_ONE:
            if name in _UNWRAP_TWO_KEEP_LAST:
                continue
            pat = "\\" + name
            j = t.find(pat)
            while j != -1:
                k = j + len(pat)
                if k < len(t) and (t[k].isalpha()):     # \textbfx is a different macro
                    j = t.find(pat, k)
                    continue
                k = _skip_ws(t, k)
                if k < len(t) and t[k] == "[":
                    e = t.find("]", k)
                    k = _skip_ws(t, e + 1) if e != -1 else k
                g = _find_group(t, k)
                if g is None:
                    j = t.find(pat, k)
                    continue
                t = t[:j] + g[0] + t[g[1]:]
                changed = True
                j = t.find(pat)
    return t


_R_PHANTOM = re.compile(r"\\(?:phantom|hphantom|vphantom)\s*\{(?:[^{}]|\{[^{}]*\})*\}")
_R_SPACING = re.compile(r"\\[,;:!>]|\\ |~|\\quad\b|\\qquad\b|\\enspace\b|\\thinspace\b")


_R_NESTED_BEGIN = re.compile(_R_BEGIN.pattern + r"\s*(?:\[[^\]]*\])?\s*\{[^{}]*\}(?:\s*\{[^{}]*\})?")


_R_ANY_NESTED_BEGIN = re.compile(r"\\begin\s*\{[^{}]*\}\s*(?:\[[^\]]*\])?(?:\s*\{[^{}]*\})*")
_R_ANY_END = re.compile(r"\\end\s*\{[^{}]*\}")


def clean_text(raw: str) -> str:
    t = _R_NESTED_BEGIN.sub(" ", raw)               # a nested tabular in a cell is flattened
    t = _R_END.sub(" ", t)
    t = _R_ANY_NESTED_BEGIN.sub(" ", t)             # array / cases / matrix / a wrapper's \begin
    t = _R_ANY_END.sub(" ", t)
    t = _R_TERMINATOR.sub(" ", t)                    # its `\\` (and a p-column's) become spaces
    t = _R_RULES.sub(" ", t)
    t = _R_LAYOUT.sub(" ", t)
    t = _R_PHANTOM.sub(" ", t)
    t = _unwrap_commands(t)
    t = _R_SPACING.sub(" ", t)
    t = t.replace("\\&", "&").replace("\\_", "_").replace("\\#", "#")
    t = re.sub(r"(?<!\\)\$", "", t)                  # math delimiters
    t = t.replace("\\(", "").replace("\\)", "")      # `\(..\)` inline math (estout's \sym body)
    t = re.sub(r"\\(?:hspace|vspace)\*?\s*\{[^}]*\}", " ", t)
    t = re.sub(r"(?<!\\)\{\s*\}", "", t)             # empty groups
    t = re.sub(r"(?<!\\)\{([,.])\}", r"\1", t)       # `12{,}345`, `0{.}5`
    t = re.sub(r"\s+", " ", t).strip()
    return t


# --------------------------------------------------------------------------- numeric parsing

_MINUS = r"(?:-|\u2212|\u2013|\\textminus(?![A-Za-z])|\\minus(?![A-Za-z]))"
_NUM_CORE = (r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d*)?|\.\d+")
_EXP = (r"(?:[eE][-+\u2212]?\d+|\s*(?:\\times|\\cdot|x|\u00d7)\s*10\s*\^\s*\{?\s*[-+\u2212]?\d+\s*\}?)?")
# relational bound printed as a p-value: `<0.001`, `\textless 0.01`, `\leq0.05`, U+2264/2265
_REL = (r"(?:<=|>=|<|>|\u2264|\u2265|\\textless(?![A-Za-z])|\\textgreater(?![A-Za-z])"
        r"|\\leq?(?![A-Za-z])|\\geq?(?![A-Za-z])|\\lt(?![A-Za-z])|\\gt(?![A-Za-z]))")
_REL_NORM = {"\u2264": "<=", "\u2265": ">=", "\\textless": "<", "\\textgreater": ">",
             "\\le": "<=", "\\leq": "<=", "\\ge": ">=", "\\geq": ">=", "\\lt": "<", "\\gt": ">"}
_R_NUMBER = re.compile(r"^\s*(" + _REL + r")?\s*(" + _MINUS + r")?\s*(" + _NUM_CORE + r")("
                       + _EXP + r")\s*(\\%|%)?\s*$")

_R_MARKER = re.compile(
    r"(?:\\sym\s*\{([^{}]*)\}"                          # estout \sym{***}
    r"|\\textsuperscript\s*\{([^{}]*)\}"
    r"|\^\s*\{([^{}0-9+\-\u2212]*)\}"                  # ^{***}, ^{a}; never ^{-5}
    r"|\^(\*+|[a-zA-Z\u2020\u2021])"                    # ^*, ^a
    r"|(\*+)"                                           # bare stars
    r"|(\\d?dag(?:ger)?\b|\\ddagger\b|\u2020|\u2021)"   # daggers
    r")\s*$")


def _parse_number(s: str):
    m = _R_NUMBER.match(s)
    if not m:
        return None
    rel, sign, core, exp, pct = m.group(1), m.group(2), m.group(3), m.group(4) or "", m.group(5)
    rel = _REL_NORM.get(rel, rel) if rel else ""
    printed = (rel + ("-" if sign else "") + core + (exp.strip() if exp else "")
               + ("%" if pct else ""))
    try:
        val = float(core.replace(",", ""))
    except ValueError:
        return None
    if exp:
        e = re.search(r"([-+\u2212]?\d+)\s*\}?\s*$", exp)
        if e:
            val *= 10.0 ** float(e.group(1).replace("\u2212", "-"))
    if sign:
        val = -val
    return val, printed


def classify(text: str) -> tuple[str, float | None, str, str, str, int]:
    """(kind, value, printed, wrapper, marker, stars) for a cleaned cell text."""
    t = text.strip()
    # a bare brace group around the whole cell (`{0.12}`, `{(0.01)}`: siunitx S-column escape
    # or a plain TeX group) prints without the braces -- unwrap; `\{x\}` (escaped) is kept
    while t.startswith("{"):
        g = _find_group(t, 0)
        if g is None or g[1] != len(t):
            break
        t = g[0].strip()
    if not t:
        return "empty", None, "", "", "", 0
    # strip repeated markers at the end (e.g. `0.12***`, `0.12\sym{**}`, `(0.03)^{a}`)
    marker = ""
    while True:
        m = _R_MARKER.search(t)
        if not m or m.start() == 0:
            break
        found = next((g for g in m.groups() if g), m.group(0))
        marker = found + marker
        t = t[:m.start()].rstrip()
    stars = marker.count("*")
    wrapper = ""
    inner = t
    if t.startswith("(") and t.endswith(")"):
        wrapper, inner = "()", t[1:-1]
    elif t.startswith("[") and t.endswith("]"):
        wrapper, inner = "[]", t[1:-1]
    elif t.startswith("\\{") and t.endswith("\\}"):
        wrapper, inner = "{}", t[2:-2]
    elif t.startswith("{") and t.endswith("}"):
        wrapper, inner = "{}", t[1:-1]
    # a marker may sit INSIDE the wrapper: (0.03)*** handled above; (0.03***) here
    inner_marker = ""
    if wrapper:
        m = _R_MARKER.search(inner)
        if m and m.start() > 0:
            inner_marker = next((g for g in m.groups() if g), m.group(0))
            inner = inner[:m.start()].rstrip()
    num = _parse_number(inner)
    if num is None:
        if wrapper:
            return "text", None, "", wrapper, marker or inner_marker, stars
        return "text", None, "", "", marker, stars
    value, printed = num
    if inner_marker:
        marker = inner_marker + marker
        stars = marker.count("*")
    kind = {"": "number", "()": "paren", "[]": "bracket", "{}": "brace"}[wrapper]
    return kind, value, printed, wrapper, marker, stars


def make_cell(raw: str, col: int, span: int = 1, span_of=None) -> Cell:
    text = clean_text(raw)
    kind, value, printed, wrapper, marker, stars = classify(text)
    return Cell(raw=raw, text=text, col=col, span=span, span_of=span_of, kind=kind,
                value=value, printed=printed, wrapper=wrapper, marker=marker, stars=stars)


# --------------------------------------------------------------------------- rows

def _expand_multicolumn(raw: str):
    """Return (span, content_raw) when the cell is a \\multicolumn, else (1, raw)."""
    s = _R_LAYOUT.sub(" ", _R_RULES.sub(" ", raw)).strip()
    m = re.match(r"\\multicolumn\s*\{\s*(\d+)\s*\}", s)
    if not m:
        return 1, raw
    n = int(m.group(1))
    g = _find_group(s, _skip_ws(s, m.end()))       # the column spec
    if g is None:
        return n, raw
    g2 = _find_group(s, _skip_ws(s, g[1]))          # the content
    if g2 is None:
        return n, raw
    rest = s[g2[1]:]
    return n, g2[0] + rest


def _parse_row(raw: str, expand: bool) -> list[Cell]:
    pieces = _split_cells_depth0(raw)
    cells, col = [], 0
    for piece in pieces:
        span, content = _expand_multicolumn(piece)
        head = make_cell(content, col, span=span)
        cells.append(head)
        if expand and span > 1:
            for k in range(1, span):
                cells.append(Cell(raw="", text="", col=col + k, span=1, span_of=col))
            col += span
        else:
            col += 1
    return cells


def _row_is_blank(cells: list[Cell]) -> bool:
    return all(c.kind == "empty" for c in cells)


def _count_rules(raw: str) -> int:
    return len(_R_RULES.findall(raw))


def _parse_body(body: str, base_offset: int, text: str, expand: bool) -> list[Row]:
    rows_raw, _, trailing = _split_depth0(body)
    rows: list[Row] = []
    pending_rules = 0
    for raw, off in rows_raw:
        pending_rules += _count_rules(raw)
        cells = _parse_row(raw, expand)
        if _row_is_blank(cells):
            continue                                  # a rule-only, spacer or empty physical row
        lineno = text.count("\n", 0, base_offset + off + (len(raw) - len(raw.lstrip()))) + 1
        rows.append(Row(cells=cells, lineno=lineno, rules_before=pending_rules))
        pending_rules = 0
    if trailing.strip():
        pending_rules += _count_rules(trailing)
        cells = _parse_row(trailing, expand)
        if not _row_is_blank(cells):
            off = len(body) - len(trailing)
            lineno = text.count("\n", 0, base_offset + off
                                + (len(trailing) - len(trailing.lstrip()))) + 1
            rows.append(Row(cells=cells, lineno=lineno, rules_before=pending_rules,
                            terminated=False))
    return rows


def _pad(rows: list[Row]) -> None:
    width = max((len(r.cells) for r in rows), default=0)
    for r in rows:
        while len(r.cells) < width:
            r.cells.append(Cell(raw="", text="", col=len(r.cells)))


# --------------------------------------------------------------------------- tables

def _strip_macro_defs(src: str) -> str:
    """Blank `\\def\\x#1{..}` / `\\newcommand{\\x}[n]{..}` (their braces would hide every
    terminator in a bare fragment); the line structure is kept so line numbers hold."""
    out, pos = [], 0
    while True:
        m = _R_MACRO_DEF.search(src, pos)
        if not m:
            break
        g = _find_group(src, m.end())
        if g is None:
            break
        out.append(src[pos:m.start()])
        out.append(re.sub(r"[^\n]", " ", src[m.start():g[1]]))
        pos = g[1]
    out.append(src[pos:])
    return "".join(out)


def _unwrap_body_group(src: str) -> str:
    """A bare fragment wrapped in one brace group (`{ ... }`) is the body inside it."""
    s = src.strip()
    if s.startswith("{"):
        g = _find_group(s, 0)
        if g is not None and g[1] == len(s):
            lead = src.find("{")
            return src[:lead] + " " + g[0] + " " + src[lead + len(s):]
    return src


def parse_tables(text: str, expand: bool = True, pad: bool = False) -> list[Table]:
    """Parse every tabular-like environment in `text`; a text with none is one bare body."""
    src = _strip_macro_defs(strip_comments(text))
    tables: list[Table] = []
    pos = 0
    while True:
        m = _R_BEGIN.search(src, pos)
        if not m:
            break
        env = m.group(1)
        i = m.end()
        # arguments: tabular* and tabularx take a width group first; longtable/tabular take
        # an optional [pos] then the colspec group
        i = _skip_ws(src, i)
        if i < len(src) and src[i] == "[":
            e = src.find("]", i)
            i = _skip_ws(src, e + 1) if e != -1 else i
        g = _find_group(src, i)
        colspec = ""
        if g is not None:
            first, i = g
            i = _skip_ws(src, i)
            if env in _ENV_WIDTH_FIRST and src[i:i + 1] == "{":
                g2 = _find_group(src, i)
                if g2 is not None:
                    colspec, i = g2
            else:
                colspec = first
        # find the matching \end (nesting-aware for the same family of environments)
        depth, j = 1, i
        while depth > 0:
            mb = _R_BEGIN.search(src, j)
            me = _R_END.search(src, j)
            if me is None:
                j = len(src)
                break
            if mb is not None and mb.start() < me.start():
                depth += 1
                j = mb.end()
            else:
                depth -= 1
                if depth == 0:
                    body_end = me.start()
                    j = me.end()
                    break
                j = me.end()
        else:
            body_end = j
        if depth > 0:
            body_end = j
        body = src[i:body_end]
        rows = _parse_body(body, i, src, expand)
        if pad:
            _pad(rows)
        tables.append(Table(env=env, colspec=colspec.strip(), ncols_spec=count_colspec(colspec),
                            rows=rows, lineno=src.count("\n", 0, m.start()) + 1))
        pos = j
    if not tables:
        src = _unwrap_body_group(src)
        rows = _parse_body(src, 0, src, expand)
        if pad:
            _pad(rows)
        if rows:
            tables.append(Table(env="body", colspec="", ncols_spec=None, rows=rows, lineno=1))
    return tables


def tex_cells(text: str, expand: bool = True) -> list[list[str]]:
    """Every row of every table as a list of cell strings -- the terminal cell included."""
    out: list[list[str]] = []
    for t in parse_tables(text, expand=expand):
        out.extend(t.grid())
    return out


def numeric_cells(text: str, expand: bool = True) -> list[NumericCell]:
    out: list[NumericCell] = []
    for ti, t in enumerate(parse_tables(text, expand=expand)):
        for ri, r in enumerate(t.rows):
            for c in r.cells:
                if c.value is not None:
                    out.append(NumericCell(table=ti, row=ri, col=c.col, cell=c))
    return out


# --------------------------------------------------------------------------- estout stacks

_WRAPPED = ("paren", "bracket", "brace")


def _is_stat_row(row: Row) -> str | None:
    """Return the wrapper kind of a statistic row (empty label, every non-empty cell wrapped
    or a bare number), else None.

    A row that mixes wrappers (`(0.01) & [0.05]`) reports the MOST FREQUENT wrapper; a tie goes
    to the wrapper printed FIRST (leftmost column). The answer is a function of the row's cells
    in column order only, never of the interpreter's hash seed (PYTHONHASHSEED), so a census
    keyed on `kind` buckets a mixed paren/bracket row the same way on every run."""
    if not row.cells or row.cells[0].kind != "empty":
        return None
    kinds = [c.kind for c in row.cells[1:] if c.kind != "empty"]      # column order, not a set
    if not kinds or any(k not in _WRAPPED and k != "number" for k in kinds):
        return None
    wrapped = [k for k in kinds if k in _WRAPPED]
    if not wrapped:
        return "number"
    first_col = {}
    for i, k in enumerate(wrapped):
        first_col.setdefault(k, i)
    # key is a total order (first_col is unique per kind), so the max is unique -> deterministic
    return max(first_col, key=lambda k: (wrapped.count(k), -first_col[k]))


def stacked_blocks(table: Table) -> list[Block]:
    """Group estout-style stacks: a labelled row, then statistic rows under it (any wrapper)."""
    blocks: list[Block] = []
    current: Block | None = None
    pending_label: str | None = None          # a label printed on its own line
    for row in table.rows:
        stat_kind = _is_stat_row(row)
        if stat_kind is not None and current is not None and row.rules_before == 0:
            current.stat_rows.append((stat_kind, row))
            continue
        current = None
        has_data = any(c.kind in ("number",) + _WRAPPED for c in row.cells[1:])
        if row.cells and row.cells[0].kind != "empty" and has_data:
            current = Block(label=row.cells[0].text, head=row)
            blocks.append(current)
            pending_label = None
        elif (stat_kind == "number" and pending_label is not None and row.rules_before == 0):
            current = Block(label=pending_label, head=row)   # the unlabelled coefficient row
            blocks.append(current)
            pending_label = None
        elif row.cells and row.cells[0].kind != "empty" and not has_data:
            pending_label = row.cells[0].text                 # label-only row
        else:
            pending_label = None
    return blocks


# --------------------------------------------------------------------------- CLI

def _emit(tables: list[Table], mode: str, path: str) -> None:
    if mode == "json":
        print(json.dumps({"file": path, "tables": [t.to_dict() for t in tables]}, indent=1))
        return
    if mode == "numeric":
        for ti, t in enumerate(tables):
            for ri, r in enumerate(t.rows):
                for c in r.cells:
                    if c.value is not None:
                        print(f"{path}\t{ti}\t{ri}\t{c.col}\t{c.kind}\t{c.printed}\t{c.value!r}"
                              f"\t{c.marker}")
        return
    for ti, t in enumerate(tables):
        print(f"# {path} table {ti} env={t.env} ncols_spec={t.ncols_spec} ncols={t.ncols} "
              f"rows={len(t.rows)}")
        for r in t.rows:
            print("\t".join(r.texts()))


# --------------------------------------------------------------------------- selftest

def _naive_split(text: str) -> list[list[str]]:
    """NEGATIVE CONTROL ONLY -- the defect-class splitter: reads the pieces BEFORE each `&`,
    never the piece after the last one (D1), and keeps a statistic row only when its cells
    are parenthesised (D2). It must lose exactly the cells the D1 / D2 fixtures document."""
    rows = []
    for line in strip_comments(text).split("\n"):
        line = line.strip()
        if not line or line.startswith("\\") and "&" not in line:
            continue
        pieces = re.findall(r"(.*?)&", line)          # <- D1: the terminal cell is never matched
        cells = [p.strip() for p in pieces]
        if cells and cells[0] == "" and not any(c.startswith("(") for c in cells[1:]):
            continue                                  # <- D2: unlabelled non-paren rows skipped
        rows.append(cells)
    return rows


def _fixtures_dir_default() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex_cells_selftest",
                        "fixtures")


def _report(tables: list[Table]) -> dict:
    return {"grid": [t.grid() for t in tables],
            "ncols_spec": [t.ncols_spec for t in tables],
            "numeric": [[c.col, c.kind, c.printed, c.value, c.marker]
                        for t in tables for r in t.rows for c in r.cells if c.value is not None],
            "blocks": [b.to_dict() for t in tables for b in stacked_blocks(t)]}


def _all_reports(fdir: str) -> dict:
    """name -> report for every fixture, in name order (what a hash-seed child prints)."""
    out = {}
    for name in sorted(f[:-4] for f in os.listdir(fdir) if f.endswith(".tex")):
        with open(os.path.join(fdir, name + ".tex"), encoding="utf-8") as fh:
            out[name] = _report(parse_tables(fh.read()))
    return out


def cmd_selftest(args) -> int:
    fdir = args.fixtures_dir or _fixtures_dir_default()
    if args.dump_reports:                       # hash-seed child: the report and nothing else
        print(json.dumps(_all_reports(fdir), sort_keys=True))
        return 0
    names = sorted(f[:-4] for f in os.listdir(fdir) if f.endswith(".tex"))
    n_ok = n_fail = 0

    def check(cond: bool, msg: str) -> None:
        nonlocal n_ok, n_fail
        if cond:
            n_ok += 1
        else:
            n_fail += 1
            print("FAIL:", msg)

    reports = {}
    for name in names:
        with open(os.path.join(fdir, name + ".tex"), encoding="utf-8") as fh:
            text = fh.read()
        tables = parse_tables(text)
        rep = _report(tables)
        reports[name] = rep
        exp_path = os.path.join(fdir, name + ".expected.json")
        if args.regenerate or not os.path.exists(exp_path):
            with open(exp_path, "w", encoding="utf-8") as fh:
                json.dump(rep, fh, indent=1, ensure_ascii=False)
                fh.write("\n")
            print(f"selftest: wrote {exp_path}")
        with open(exp_path, encoding="utf-8") as fh:
            exp = json.load(fh)
        check(exp == rep, f"{name}: parsed report drifted from {os.path.basename(exp_path)}")
        # invariants: no row is empty; none is wider than the column spec (a bare body has none)
        for t in tables:
            check(all(r.cells for r in t.rows), f"{name}: empty row emitted")
            if t.ncols_spec is not None:
                check(all(len(r.cells) <= t.ncols_spec for r in t.rows),
                      f"{name}: a row is wider than the column spec ({t.ncols_spec})")

    # --- D1 fixture: the terminal cell of every row is kept; the naive splitter loses it
    name = "D1_terminal"
    if name in reports:
        with open(os.path.join(fdir, name + ".tex"), encoding="utf-8") as fh:
            text = fh.read()
        grid = tex_cells(text)
        naive = _naive_split(text)
        check(all(len(r) == 3 for r in grid), f"{name}: every row must have 3 cells, got "
              f"{[len(r) for r in grid]}")
        check(all(len(r) == 2 for r in naive), f"{name}: negative control must lose the "
              f"terminal cell (got widths {[len(r) for r in naive]})")
        last_col = [r[-1] for r in grid]
        check(last_col == ["(2)", "0.222", "(0.044)", "-0.111", "(0.055)", "3,456", "0.22"],
              f"{name}: terminal column read as {last_col}")
        check(sum(len(r) for r in grid) - sum(len(r) for r in naive) == len(grid),
              f"{name}: the naive splitter must lose exactly one cell per row")

    # --- D2 fixture: bracket rows (RI p-values) are censused; the naive splitter skips them
    name = "D2_bracket_rows"
    if name in reports:
        with open(os.path.join(fdir, name + ".tex"), encoding="utf-8") as fh:
            text = fh.read()
        tables = parse_tables(text)
        blocks = [b for t in tables for b in stacked_blocks(t)]
        check(len(blocks) == 3, f"{name}: expected 3 labelled blocks (2 coefficients + "
              f"Observations), got {len(blocks)}")
        kinds = [[k for k, _ in b.stat_rows] for b in blocks]
        check(kinds == [["paren", "bracket"], ["paren", "bracket"], []],
              f"{name}: stat rows per block read as {kinds}")
        brackets = [c for t in tables for r in t.rows for c in r.cells if c.kind == "bracket"]
        check([c.printed for c in brackets] == ["0.012", "0.345", "0.067", "0.890"],
              f"{name}: bracket cells read as {[c.printed for c in brackets]}")
        check(all(c.value is not None for c in brackets), f"{name}: bracket values unparsed")
        naive = _naive_split(text)
        check(not any("[" in c for r in naive for c in r),
              f"{name}: negative control must skip every bracket row")
        n_missed = sum(1 for t in tables for r in t.rows if _is_stat_row(r) == "bracket")
        check(n_missed == 2, f"{name}: expected 2 bracket rows, got {n_missed}")
        stars = [c.stars for t in tables for r in t.rows for c in r.cells if c.stars]
        check(stars == [3, 1, 2], f"{name}: stars read as {stars}")

    # --- F20: a statistic row that mixes wrappers reports its most frequent wrapper, a tie
    # the wrapper printed first; bare numbers do not vote. The kind depends on column order
    # only, never on PYTHONHASHSEED.
    name = "F20_mixedwrap"
    if name in reports:
        kinds = [[s["kind"] for s in b["stat_rows"]] for b in reports[name]["blocks"]]
        check(kinds == [["bracket", "bracket", "paren", "bracket"], ["paren", "brace"]],
              f"{name}: mixed-wrapper stat rows read as {kinds}")
        with open(os.path.join(fdir, name + ".tex"), encoding="utf-8") as fh:
            rows = [r for t in parse_tables(fh.read()) for r in t.rows]
        tied = rows[2]                                    # `& [0.010] & (0.020) & &`
        rev = Row(cells=[tied.cells[0]] + list(reversed(tied.cells[1:])), lineno=tied.lineno)
        check(_is_stat_row(tied) == "bracket" and _is_stat_row(rev) == "paren",
              f"{name}: a tie must go to the leftmost wrapper (read {_is_stat_row(tied)!r}, "
              f"reversed row {_is_stat_row(rev)!r})")

    # --- F21: hand-built edge inputs -- `\\[2pt]` terminators, a `\midrule` glued to a
    # data line, `&` inside a `\multicolumn` argument, `\num{}`, `\sym{***}`, a `$-$` minus,
    # empty cells in every position
    name = "F21_edge_inputs"
    if name in reports:
        grid = reports[name]["grid"][0]
        check(len(grid) == 7 and all(len(r) == 4 for r in grid),
              f"{name}: expected 7 rows of 4 cells, got {[len(r) for r in grid]}")
        check(grid[0][1] == "Group A & B" and grid[1][1] == "Pre & Post",
              f"{name}: `&` inside a \\multicolumn argument split the row ({grid[0]}, {grid[1]})")
        printed = [c[2] for c in reports[name]["numeric"]]
        check(printed == ["3", "1", "2", "1234.5", "-0.250", "0.100", "0.300", "-1,250", "0.75",
                          "1,000", "2,000"], f"{name}: numeric cells read as {printed}")
        by_printed = {c[2]: c for c in reports[name]["numeric"]}   # [col, kind, printed, value, marker]
        check(by_printed["-0.250"][3] == -0.25 and by_printed["-0.250"][4] == "***",
              f"{name}: `$-$0.250\\sym{{***}}` read as {by_printed['-0.250']}")
        check(by_printed["1234.5"][3] == 1234.5 and by_printed["-1,250"][3] == -1250.0,
              f"{name}: `\\num{{}}` / `$-$1{{,}}250` read as "
              f"{by_printed['1234.5']} / {by_printed['-1,250']}")
        blocks = reports[name]["blocks"]
        check([b["label"] for b in blocks] == ["Gamma", "Delta", "Observations"]
              and [s["kind"] for s in blocks[0]["stat_rows"]] == ["paren"],
              f"{name}: blocks around the glued \\midrule / `\\\\[2pt]` rows read as "
              f"{[(b['label'], [s['kind'] for s in b['stat_rows']]) for b in blocks]}")

    # --- hash-seed sweep: the report is a function of the input only, never of
    # PYTHONHASHSEED. Each child interpreter re-parses every fixture under its own seed.
    for seed in range(args.seeds):
        env = dict(os.environ, PYTHONHASHSEED=str(seed))
        proc = subprocess.run([sys.executable, os.path.abspath(__file__), "selftest",
                               "--fixtures-dir", fdir, "--dump-reports"],
                              env=env, capture_output=True, text=True)
        check(proc.returncode == 0 and proc.stdout.strip() == json.dumps(reports, sort_keys=True),
              f"hash-seed sweep: the report under PYTHONHASHSEED={seed} differs "
              f"(rc {proc.returncode})")

    print(f"selftest: {n_ok}/{n_ok + n_fail} assertions passed over {len(names)} fixtures")
    print("selftest: PASS" if n_fail == 0 else "selftest: FAIL")
    return 0 if n_fail == 0 else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", help="`selftest` or .tex file(s)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--tsv", action="store_true")
    ap.add_argument("--numeric", action="store_true")
    ap.add_argument("--no-expand", action="store_true", help="keep \\multicolumn as one cell")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--fixtures-dir", default=None)
    ap.add_argument("--regenerate", action="store_true", help="selftest: rewrite expected json")
    ap.add_argument("--seeds", type=int, default=6, metavar="N",
                    help="selftest: re-run the report under PYTHONHASHSEED=0..N-1 (0 skips)")
    ap.add_argument("--dump-reports", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args(argv)
    if args.selftest or (args.paths and args.paths[0] == "selftest"):
        return cmd_selftest(args)
    if not args.paths:
        ap.print_help()
        return 2
    mode = "json" if args.json else "numeric" if args.numeric else "tsv"
    rc = 0
    for p in args.paths:
        try:
            with open(p, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as e:
            print(f"tex_cells: cannot read {p}: {e.strerror}", file=sys.stderr)
            rc = 2
            continue
        _emit(parse_tables(text, expand=not args.no_expand), mode, p)
    return rc


if __name__ == "__main__":
    sys.exit(main())
