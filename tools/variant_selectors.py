#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""variant_selectors.py -- selector variants of a shipped script take their values from the
script's OWN branch literals.

A case runner re-runs a shipped script under one of its selector values
(`local good = "..."` in Stata, a `switch` variable in MATLAB, a module constant in Python, a
`switch()` argument in R) by writing a generated copy with the selector line rewritten. The
selector vocabulary of a SIBLING script (a one-letter tag that names output files) is never
written into a script whose branches compare the full word. This module is
the shared rule, so no runner carries a hand-written alias table of its own:

  1. the accepted values of a selector are the string literals the TARGET script's own branches
     compare it against -- Stata `if "`name'" == "lit"` / `inlist("`name'", ...)`, MATLAB
     `switch name ... case 'lit'` / `case {'a','b'}` / `strcmp(name, 'lit')`, Python
     `name == "lit"` / `name in ("a", "b")` / `match name: case "lit"` (python >= 3.10) / the
     keys of a dict indexed by `name`, R `switch(name, lit = ...)` / `name == "lit"` /
     `name %in% c(...)` --
     plus the value the shipped assignment line itself carries (the authors' own default);
  2. a passed value that is not in that set is REFUSED, and the refusal prints the set;
  3. the generated variant records which literal it matched: a sidecar
     `<variant>.selectors.json` (requested value, written value, matched literal, the whole
     literal set with the lines it was read from, sha256 of source and variant) and, where the
     language allows a trailing comment on the assignment line, an inline note there;
  4. a selector the script never branches on has no literal set and is written only when the
     caller declares it unchecked (`--unchecked NAME`); the record says so.

Commented-out code never contributes a literal (Stata `*` / `//` / `/* */`, MATLAB `%` /
`%{ %}`, R `#`; Python is read through `ast`). A value that differs from exactly one literal
only by letter case is accepted and written in the script's spelling (mode
`matched-case-insensitive`). The empty string is never a literal (`if "`x'" == ""` tests
unset-ness, it does not name a value).

USAGE
=====
  variant_selectors.py literals SCRIPT [--lang stata|matlab|python|r] [NAME ...] [--json]
        print each selector's assignment line and literal set (all selectors that have an
        assignment AND at least one branch literal when no NAME is given)
  variant_selectors.py write SCRIPT --set NAME=VALUE [--set ...] [--lang L] [--unchecked NAME ...]
        [--out PATH] [--dry-run] [--no-annotate] [--json]
        write the variant (default `port_v_<stem>_<tag><ext>` beside SCRIPT, tag = the written
        name+value pairs) and its sidecar; exit 0 written, 1 refused, 2 usage / missing file
  variant_selectors.py selftest [--keep DIR]      (also: --selftest)
        synthetic scripts in the four languages, written to a tempdir (or DIR), exercised
        end to end; exit 0 iff every assertion holds; the same count on every supported
        interpreter (the match/case fixture is read on >= 3.10 and refused-as-not-parsing below)

Selftest: 123 assertions (python3 tools/variant_selectors.py --selftest)

LIBRARY
=======
  lang_of(path)                              -> "stata" | "matlab" | "python" | "r" | None
  literal_set(text, lang, name)              -> sorted list of literals (branches + default)
  literal_sites(text, lang, name)            -> [(lineno, literal, source), ...]
  find_assignment(text, lang, name)          -> (lineno, value) | None
  resolve(text, lang, name, value, unchecked=False) -> dict (raises SelectorRefused)
  write_variant(script, sets, lang=None, unchecked=(), out=None, dry_run=False,
                annotate=True)               -> record dict (raises SelectorRefused)

A runner that vendors nothing: import this file from the repository (`tools/variant_selectors.py`) via
importlib, exactly as case runners import the leg verdict tool `log_grader.py`; no runner carries its own copy of the rule.

KNOWN LIMITATIONS
=================
  - MATLAB block tracking counts `if/for/parfor/while/switch/try/function` openers against
    line-initial `end`s; an old-style function file whose functions carry no `end` mis-nests
    later `switch` blocks (their `case` literals are then attributed to the wrong selector or
    dropped). Stata `/* */` and MATLAB `%` masking is not string-aware across lines.
  - Selector references wrapped in a call (`lower(name)`, `name.strip()`, `tolower(name)`) are
    recognised; a selector copied into another variable first (`x = name; if x == "a"`) is not.
  - Only string-valued selectors: numeric `case 1` / `if n == 2` literals are ignored.
  - Stata `local` and `global` macros of one name are treated as one selector (the reference
    forms `name', ${name} and $name all count); a script that assigns a literal to both is
    refused as `multiple-assignments`.
  - A selector assigned a literal on more than one live line is refused (a later line would
    override the variant); there is no override flag -- rewrite the runner to name the line's
    selector, or declare the script out of scope.
  - Python `match` / `case` branches are read only where the interpreter parses them (python
    >= 3.10). On the documented python3 (3.9) such a script does not parse and is REFUSED as
    `python-source-does-not-parse` (the message names the script, the line and the interpreter);
    it is never silently read without its match literals. Every other Python form (`==`, `in`,
    dict keys) is read on 3.9.

Further rules the selftest pins: the `python >= 3.10` hint on a parse failure needs a failing line
shaped like a statement head (`match <subject>:` / `case <pattern>:`); a line that merely starts
with the word (`match =`, a source that fails on every interpreter) carries no hint. The Stata
assignment regex ends the name at a word boundary (`local goods ...` is not an assignment of
`good`) and never reads `=` as the value (a macro copied into itself is no literal assignment); a
Stata macro embedded in a longer quoted string that is compared against a literal contributes no
literal; MATLAB one-line `case 'a', tag = 'z';` names a only; R `df$name == "a"` / `%in%` is not
the selector; Python ast byte offsets are converted to character offsets, r/u string prefixes kept,
annotated assignments recognised; `default_out` sanitises the tag (a value with `/` or `..` never
leaves the directory); CRLF sources keep their line endings; a duplicate `--set NAME` is refused;
the selftest removes its tempdir. A `SelectorRefused` never escapes the CLI as a traceback:
`literals` and `write` print `VARIANT-SELECTORS: REFUSED ...` and return rc 1 (a missing script is
rc 2). The assertion count is the same on every interpreter.
"""
import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time

__version__ = "0.1.0"

# `match` / `case` exist in the ast module from python 3.10; on the documented python3 (3.9)
# the names are absent and `isinstance(node, ())` is simply False. A script that USES
# match/case does not parse there at all and is refused as such (see _py_tree), never mis-read.
_AST_MATCH = getattr(ast, "Match", ())
_AST_MATCH_OR = getattr(ast, "MatchOr", ())
_AST_MATCH_VALUE = getattr(ast, "MatchValue", ())
# a stripped source line shaped like a match/case statement head: the soft keyword, a subject
# or pattern that is not `=` / `==`, and the trailing colon (an optional comment after it)
_PY_MATCH_STMT = re.compile(r"(?:match|case)\b\s*(?!=)\S.*:\s*(?:#.*)?$")

LANGS = ("stata", "matlab", "python", "r")
EXT_LANG = {".do": "stata", ".ado": "stata", ".m": "matlab", ".py": "python", ".r": "r"}
COMMENT_LEADER = {"stata": "//", "matlab": "%", "python": "#", "r": "#"}
_IDENT = r"[A-Za-z_][A-Za-z0-9_]*"


class SelectorRefused(Exception):
    """A selector value the target script does not know (or cannot be checked)."""

    def __init__(self, script, name, value, literals, reason, detail=""):
        self.script, self.name, self.value = script, name, value
        self.literals, self.reason, self.detail = list(literals), reason, detail
        Exception.__init__(self, self.message())

    def message(self):
        s = os.path.basename(self.script) if self.script else "<text>"
        if self.reason == "not-in-literal-set":
            return ("selector %s=%r is not a value %s knows; its branch literals are {%s}"
                    % (self.name, self.value, s, ", ".join(self.literals)))
        if self.reason == "no-branch-literals":
            return ("selector %s has no branch literal in %s (only its assignment line): "
                    "pass it as unchecked to write %r anyway (the record will say so)"
                    % (self.name, s, self.value))
        if self.reason == "no-assignment":
            return "selector %s has no assignment line in %s" % (self.name, s)
        if self.reason == "multiple-assignments":
            return ("selector %s is assigned a literal on more than one line of %s (%s): a "
                    "later line would override the variant, nothing written"
                    % (self.name, s, self.detail))
        if self.reason == "python-source-does-not-parse":
            return ("python source of %s does not parse under python %s: %s -- no selector "
                    "of it can be read or written" % (s, _PY_VERSION, self.detail))
        return "selector %s=%r refused in %s: %s" % (self.name, self.value, s, self.reason)

    def bound(self, script=None, name=None, value=None):
        """The same refusal with the script / selector / value filled in where this one has
        none (a parse failure is raised below the level that knows the script)."""
        if (script is None or self.script is not None) and \
                (name is None or self.name != "?") and (value is None or self.value is not None):
            return self
        return SelectorRefused(self.script if self.script is not None else script,
                               self.name if self.name != "?" else name,
                               self.value if self.value is not None else value,
                               self.literals, self.reason, self.detail)


_PY_VERSION = "%d.%d.%d" % sys.version_info[:3]


def lang_of(path):
    return EXT_LANG.get(os.path.splitext(path)[1].lower())


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------- comment masking
def _blank_like(s):
    """Same length as s, spaces (newlines kept) -- keeps line numbers and columns stable."""
    return "".join("\n" if c == "\n" else " " for c in s)


def _mask_stata(text):
    text = re.sub(r"/\*.*?\*/", lambda m: _blank_like(m.group(0)), text, flags=re.S)
    out = []
    for line in text.split("\n"):
        if line.lstrip().startswith("*"):
            out.append("")
            continue
        m = re.search(r"(^|\s)//", line)
        out.append(line[:m.start()] if m else line)
    return "\n".join(out)


def _mask_matlab(text):
    out, in_block = [], False
    for line in text.split("\n"):
        s = line.strip()
        if in_block:
            if s == "%}":
                in_block = False
            out.append("")
            continue
        if s == "%{":
            in_block = True
            out.append("")
            continue
        res, i, n, in_s = [], 0, len(line), None
        while i < n:
            c = line[i]
            if in_s:
                res.append(c)
                if c == in_s:
                    if i + 1 < n and line[i + 1] == in_s:
                        res.append(line[i + 1])
                        i += 2
                        continue
                    in_s = None
                i += 1
                continue
            if c == '"':
                in_s = '"'
            elif c == "'":
                prev = line[i - 1] if i > 0 else ""
                if not (prev and (prev.isalnum() or prev in "_)]}'.")):
                    in_s = "'"
            elif c == "%" or line.startswith("...", i):
                break
            res.append(c)
            i += 1
        out.append("".join(res))
    return "\n".join(out)


def _mask_r(text):
    out = []
    for line in text.split("\n"):
        res, in_s = [], None
        for i, c in enumerate(line):
            if in_s:
                res.append(c)
                if c == in_s and line[i - 1] != "\\":
                    in_s = None
                continue
            if c in "\"'":
                in_s = c
            elif c == "#":
                break
            res.append(c)
        out.append("".join(res))
    return "\n".join(out)


def _mask(text, lang):
    return {"stata": _mask_stata, "matlab": _mask_matlab, "r": _mask_r}.get(
        lang, lambda t: t)(text)


# --------------------------------------------------------------------------- small parsers
def _balanced(s, i):
    """s[i] is an opening bracket; return the index of its match (string-aware) or -1."""
    depth, in_s, j = 0, None, i
    pairs = {"(": ")", "[": "]", "{": "}"}
    closer = pairs[s[i]]
    while j < len(s):
        c = s[j]
        if in_s:
            if c == in_s and (j == 0 or s[j - 1] != "\\"):
                in_s = None
        elif c in "\"'":
            in_s = c
        elif c in pairs:
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return j if c == closer else -1
        j += 1
    return -1


def _split_top(s, seps=","):
    """Split s on top-level separators (bracket- and string-aware)."""
    parts, depth, in_s, cur = [], 0, None, []
    for j, c in enumerate(s):
        if in_s:
            cur.append(c)
            if c == in_s and (j == 0 or s[j - 1] != "\\"):
                in_s = None
            continue
        if c in "\"'":
            in_s = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c in seps and depth == 0:
            parts.append("".join(cur))
            cur = []
            continue
        cur.append(c)
    parts.append("".join(cur))
    return parts


def _quoted(s):
    """All single- or double-quoted string literals in s (doubled quotes unescaped)."""
    out = []
    for m in re.finditer(r"'((?:[^'\\]|\\.|'')*)'|\"((?:[^\"\\]|\\.|\"\")*)\"", s):
        v = m.group(1) if m.group(1) is not None else m.group(2)
        out.append(v.replace("''", "'").replace('""', '"'))
    return out


def _is_ref(arg, name):
    """arg names the selector: `name`, `(name)`, or one call wrapping it (lower(name))."""
    a = arg.strip()
    return bool(re.fullmatch(r"\(?\s*(?:[\w.]+\s*\(\s*)?%s\s*\)?\s*\)?" % re.escape(name), a))


def _lineno(text, pos):
    return text.count("\n", 0, pos) + 1


# --------------------------------------------------------------------------- Stata
def _stata_assignments(masked, name):
    """Every live literal assignment line of the selector: [(lineno, value), ...].
    A literal value only: `local x = "`x'"` (a macro copied into itself) is no default, and
    the `=` is consumed as syntax, never read as the value. The name must end at a word
    boundary: `local goods ...` is not an assignment of `good`."""
    n = re.escape(name)
    pat = re.compile(r"^[ \t]*(?:local|loc|global|glo|gl)[ \t]+%s(?!\w)[ \t]*(?:=[ \t]*)?"
                     r"(?:`\"(?P<c>[^\"`$]*)\"'|\"(?P<q>[^\"`$]*)\"|(?P<u>[^\s\"`$=][^\s\"`$]*))"
                     % n, re.M)
    out = []
    for m in pat.finditer(masked):
        val = m.group("c") if m.group("c") is not None else (
            m.group("q") if m.group("q") is not None else m.group("u"))
        out.append((_lineno(masked, m.start()), val))
    return out


def _stata_assignment(masked, name):
    a = _stata_assignments(masked, name)
    return a[0] if a else None


def _stata_literals(masked, name):
    n = re.escape(name)
    # the reference is the WHOLE compared string ("`x'", "${x}", "$x") or the bare macro;
    # a macro embedded in a longer string ("KG_`x'" == "KG_a") is not a branch on x
    macro = r"(?:`%s'|\$\{%s\}|\$%s(?![\w]))" % (n, n, n)
    ref = r"(?:\"%s\"|(?<![\w\"'`])%s)" % (macro, macro)
    lit = r"\"([^\"`$]*)\""
    sites = []
    for m in re.finditer(r"%s\s*(?:==|!=|~=)\s*%s" % (ref, lit), masked):
        sites.append((_lineno(masked, m.start()), m.group(1)))
    for m in re.finditer(r"%s\s*(?:==|!=|~=)\s*%s" % (lit, ref), masked):
        sites.append((_lineno(masked, m.start()), m.group(1)))
    for m in re.finditer(r"\binlist\s*\(\s*%s\s*,([^)]*)\)" % ref, masked):
        for v in re.findall(r"\"([^\"`$]*)\"", m.group(1)):
            sites.append((_lineno(masked, m.start()), v))
    return sites


def _stata_render(line, value, name=_IDENT):
    n = r"(?:local|loc|global|glo|gl)[ \t]+%s(?!\w)[ \t]*(?:=[ \t]*)?" % name
    m = re.match(r"^([ \t]*%s)(`\"[^\"]*\"'|\"[^\"]*\"|[^\s\"`=][^\s\"`]*)" % n, line)
    if not m:
        return None
    old = m.group(2)
    if old.startswith('`"'):
        new = '`"%s"\'' % value
    elif old.startswith('"'):
        new = '"%s"' % value
    else:
        new = value if re.fullmatch(r"[^\s\"`=][^\s\"`]*", value) else '"%s"' % value
    return line[:m.start(2)] + new + line[m.end(2):]


# --------------------------------------------------------------------------- MATLAB / Octave
def _matlab_assignments(masked, name):
    pat = re.compile(r"^[ \t]*%s[ \t]*=[ \t]*(?:'((?:[^']|'')*)'|\"((?:[^\"]|\"\")*)\")"
                     % re.escape(name), re.M)
    out = []
    for m in pat.finditer(masked):
        v = m.group(1) if m.group(1) is not None else m.group(2)
        out.append((_lineno(masked, m.start()), v.replace("''", "'").replace('""', '"')))
    return out


def _matlab_assignment(masked, name):
    a = _matlab_assignments(masked, name)
    return a[0] if a else None


_ML_OPENER = re.compile(r"^\s*(if|for|parfor|while|switch|try|function|classdef|methods|"
                        r"properties|events|arguments)\b")
_ML_END = re.compile(r"^\s*end\b")


def _matlab_literals(masked, name):
    sites, stack = [], []   # stack entries: True when the block is `switch <name>`
    lines = masked.split("\n")
    for i, line in enumerate(lines, 1):
        s = line.strip()
        if _ML_END.match(s):
            if stack:
                stack.pop()
            continue
        mo = _ML_OPENER.match(s)
        if mo:
            if mo.group(1) == "switch":
                stack.append(_is_ref(s[mo.end():], name))
            elif not re.search(r"\bend\s*;?\s*$", s):
                stack.append(False)
            continue
        mc = re.match(r"^\s*case\b(.*)$", s)
        if mc and stack and stack[-1]:
            # only the case EXPRESSION: `case 'a', tag = 'b';` names a, not b
            for v in _quoted(_split_top(mc.group(1), seps=",;")[0]):
                sites.append((i, v))
    # function forms and == / ~= on the whole text
    for m in re.finditer(r"\b(strcmpi?|isequal|ismember|validatestring)\s*\(", masked):
        j = _balanced(masked, m.end() - 1)
        if j < 0:
            continue
        args = _split_top(masked[m.end():j])
        if any(_is_ref(a, name) for a in args):
            for a in args:
                if not _is_ref(a, name):
                    for v in _quoted(a):
                        sites.append((_lineno(masked, m.start()), v))
    n = re.escape(name)
    for m in re.finditer(r"(?<![\w.])%s\s*(?:==|~=)\s*('(?:[^']|'')*'|\"(?:[^\"]|\"\")*\")" % n,
                         masked):
        sites.append((_lineno(masked, m.start()), _quoted(m.group(1))[0]))
    for m in re.finditer(r"('(?:[^']|'')*'|\"(?:[^\"]|\"\")*\")\s*(?:==|~=)\s*%s(?![\w.])" % n,
                         masked):
        sites.append((_lineno(masked, m.start()), _quoted(m.group(1))[0]))
    return sites


def _matlab_render(line, value):
    m = re.match(r"^([ \t]*%s[ \t]*=[ \t]*)('(?:[^']|'')*'|\"(?:[^\"]|\"\")*\")" % _IDENT, line)
    if not m:
        return None
    q = m.group(2)[0]
    new = q + value.replace(q, q + q) + q
    return line[:m.start(2)] + new + line[m.end(2):]


# --------------------------------------------------------------------------- Python (ast)
def _py_tree(text):
    """ast of the Python source; a source THIS interpreter cannot parse is a refusal (reason
    `python-source-does-not-parse`, detail = the error, its line and -- when that line is a
    `match` / `case` statement on python < 3.10 -- the interpreter floor)."""
    try:
        return ast.parse(text)
    except (SyntaxError, ValueError, UnicodeError) as e:
        detail = "%s: %s" % (type(e).__name__, getattr(e, "msg", None) or e)
        ln = getattr(e, "lineno", None)
        if ln:
            lines = text.split("\n")
            src = lines[ln - 1].strip() if 0 < ln <= len(lines) else ""
            detail += " (line %d: %s)" % (ln, src[:60])
            # the interpreter-floor hint only for a line SHAPED like a match/case statement
            # (`match <subject>:` / `case <pattern>:`), never for `match = ...` or any other
            # failing line that merely starts with the word (such a source fails on every
            # version; the hint must not blame the interpreter for it)
            if sys.version_info < (3, 10) and _PY_MATCH_STMT.match(src):
                detail += " -- a `match` statement needs python >= 3.10"
        raise SelectorRefused(None, "?", None, [], "python-source-does-not-parse", detail)


def _py_target(node):
    """The single Name a plain or annotated assignment binds, else None."""
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and \
            isinstance(node.targets[0], ast.Name):
        return node.targets[0].id
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and \
            node.value is not None:
        return node.target.id
    return None


def _py_assignments(text, name):
    """Every single-line str-constant assignment of the selector (Assign or AnnAssign):
    [(lineno, value, col_offset, end_col_offset), ...] in line order; offsets are ast's
    UTF-8 BYTE offsets (converted in _py_render)."""
    tree = _py_tree(text)
    out = []
    for node in ast.walk(tree):
        if _py_target(node) == name and isinstance(node.value, ast.Constant) and \
                isinstance(node.value.value, str) and node.lineno == node.end_lineno:
            out.append((node.lineno, node.value.value, node.value.col_offset,
                        node.value.end_col_offset))
    return sorted(out)


def _py_assignment(text, name):
    a = _py_assignments(text, name)
    return a[0] if a else None


def _py_is_ref(node, name):
    if isinstance(node, ast.Name):
        return node.id == name
    if isinstance(node, ast.Call) and not node.args and isinstance(node.func, ast.Attribute):
        return _py_is_ref(node.func.value, name)      # name.lower(), name.strip()
    if isinstance(node, ast.Call) and len(node.args) == 1 and isinstance(node.func, ast.Name) \
            and node.func.id in ("str", "lower", "upper"):
        return _py_is_ref(node.args[0], name)
    return False


def _py_str_consts(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        out = []
        for e in node.elts:
            out += _py_str_consts(e)
        return out
    return []


def _py_literals(text, name):
    tree = _py_tree(text)
    dicts = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and \
                isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Dict):
            dicts[node.targets[0].id] = [k.value for k in node.value.keys
                                         if isinstance(k, ast.Constant)
                                         and isinstance(k.value, str)]
    sites = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, op, right = node.left, node.ops[0], node.comparators[0]
            if isinstance(op, (ast.Eq, ast.NotEq)):
                if _py_is_ref(left, name):
                    sites += [(node.lineno, v) for v in _py_str_consts(right)]
                elif _py_is_ref(right, name):
                    sites += [(node.lineno, v) for v in _py_str_consts(left)]
            elif isinstance(op, (ast.In, ast.NotIn)) and _py_is_ref(left, name):
                sites += [(node.lineno, v) for v in _py_str_consts(right)]
                if isinstance(right, ast.Name) and right.id in dicts:
                    sites += [(node.lineno, v) for v in dicts[right.id]]
        elif isinstance(node, _AST_MATCH) and _py_is_ref(node.subject, name):
            # python >= 3.10 only: on 3.9 _AST_MATCH is () and this branch is never taken
            for case in node.cases:
                pats = [case.pattern]
                while pats:
                    p = pats.pop()
                    if isinstance(p, _AST_MATCH_OR):
                        pats += p.patterns
                    elif isinstance(p, _AST_MATCH_VALUE):
                        sites += [(case.pattern.lineno, v) for v in _py_str_consts(p.value)]
        elif isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and \
                node.value.id in dicts and _py_is_ref(node.slice, name):
            sites += [(node.lineno, v) for v in dicts[node.value.id]]
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and \
                node.func.attr == "get" and isinstance(node.func.value, ast.Name) and \
                node.func.value.id in dicts and node.args and _py_is_ref(node.args[0], name):
            sites += [(node.lineno, v) for v in dicts[node.func.value.id]]
    return sites


def _py_render(line, value, col0, col1):
    # ast offsets are UTF-8 byte offsets: convert to character offsets first
    b = line.encode("utf-8", "surrogateescape")
    c0 = len(b[:col0].decode("utf-8", "surrogateescape"))
    c1 = len(b[:col1].decode("utf-8", "surrogateescape"))
    old = line[c0:c1]
    # keep a string prefix (r"..." / u"..."): the quote is the first quote char, not old[0]
    m = re.match(r"([rRuU]?)('''|\"\"\"|'|\")", old)
    if not m:
        return None
    pre, q = m.group(1), m.group(2)
    raw = "r" in pre.lower()
    if q[0] in value or "\n" in value or (raw and value.endswith("\\")):
        return None
    body = value if raw else value.replace("\\", "\\\\")
    return line[:c0] + pre + q + body + q + line[c1:]


# --------------------------------------------------------------------------- R
def _r_assignments(masked, name):
    pat = re.compile(r"^[ \t]*%s[ \t]*(?:<<-|<-|=)[ \t]*(?:'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\")"
                     % re.escape(name), re.M)
    return [(_lineno(masked, m.start()), m.group(1) if m.group(1) is not None else m.group(2))
            for m in pat.finditer(masked)]


def _r_assignment(masked, name):
    a = _r_assignments(masked, name)
    return a[0] if a else None


def _r_literals(masked, name):
    sites = []
    for m in re.finditer(r"\bswitch\s*\(", masked):
        j = _balanced(masked, m.end() - 1)
        if j < 0:
            continue
        args = _split_top(masked[m.end():j])
        if not args or not _is_ref(args[0], name):
            continue
        ln = _lineno(masked, m.start())
        for a in args[1:]:
            k = _split_eq(a)
            if k is None:
                continue
            k = k.strip()
            if re.fullmatch(r"[A-Za-z.][\w.]*", k):
                sites.append((ln, k))
            elif re.fullmatch(r"`[^`]+`", k):
                sites.append((ln, k[1:-1]))
            elif re.fullmatch(r"'[^']*'|\"[^\"]*\"", k):
                sites.append((ln, k[1:-1]))
    for m in re.finditer(r"\b(identical|match\.arg|setequal|all\.equal)\s*\(", masked):
        j = _balanced(masked, m.end() - 1)
        if j < 0:
            continue
        args = _split_top(masked[m.end():j])
        if any(_is_ref(a, name) for a in args):
            for a in args:
                if not _is_ref(a, name):
                    sites += [(_lineno(masked, m.start()), v) for v in _quoted(a)]
    n = re.escape(name)
    lit = r"('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")"
    # `df$good == "a"` / `obj@good` is a column or slot of that name, not the selector
    for m in re.finditer(r"(?<![\w.$@])%s\s*(?:==|!=)\s*%s" % (n, lit), masked):
        sites.append((_lineno(masked, m.start()), _quoted(m.group(1))[0]))
    for m in re.finditer(r"%s\s*(?:==|!=)\s*%s(?![\w.$@])" % (lit, n), masked):
        sites.append((_lineno(masked, m.start()), _quoted(m.group(1))[0]))
    for m in re.finditer(r"(?<![\w.$@])%s\s*%%in%%\s*c\s*\(" % n, masked):
        j = _balanced(masked, m.end() - 1)
        if j >= 0:
            sites += [(_lineno(masked, m.start()), v) for v in _quoted(masked[m.end():j])]
    return sites


def _split_eq(arg):
    """Name part of a `name = value` argument (top-level `=`, not `==`), else None."""
    depth, in_s = 0, None
    for j, c in enumerate(arg):
        if in_s:
            if c == in_s and arg[j - 1] != "\\":
                in_s = None
            continue
        if c in "\"'":
            in_s = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "=" and depth == 0:
            if arg[j + 1:j + 2] == "=" or (j > 0 and arg[j - 1] in "<>!="):
                return None
            return arg[:j]
    return None


def _r_render(line, value):
    m = re.match(r"^([ \t]*%s[ \t]*(?:<<-|<-|=)[ \t]*)('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")"
                 % _IDENT.replace("_]", "_.]"), line)
    if not m:
        return None
    q = m.group(2)[0]
    if q in value:
        return None
    return line[:m.start(2)] + q + value + q + line[m.end(2):]


# --------------------------------------------------------------------------- public API
def assignment_lines(text, lang, name):
    """[(lineno, shipped value)] of EVERY live literal assignment line of the selector."""
    if lang == "python":
        return [(a[0], a[1]) for a in _py_assignments(text, name)]
    masked = _mask(text, lang)
    return {"stata": _stata_assignments, "matlab": _matlab_assignments,
            "r": _r_assignments}[lang](masked, name)


def find_assignment(text, lang, name):
    """(lineno, shipped value) of the selector's first live assignment line, or None."""
    a = assignment_lines(text, lang, name)
    return a[0] if a else None


def literal_sites(text, lang, name):
    """[(lineno, literal, source)] -- source is 'branch' or 'assignment'; empty literals dropped."""
    if lang not in LANGS:
        raise ValueError("lang must be one of %s" % (LANGS,))
    if lang == "python":
        raw = _py_literals(text, name)
    else:
        masked = _mask(text, lang)
        raw = {"stata": _stata_literals, "matlab": _matlab_literals,
               "r": _r_literals}[lang](masked, name)
    sites = [(ln, v, "branch") for ln, v in raw if v != ""]
    a = find_assignment(text, lang, name)
    if a and a[1] != "":
        sites.append((a[0], a[1], "assignment"))
    seen, out = set(), []
    for s in sorted(sites):
        if s not in seen:
            seen.add(s)
            out.append(s)
    return out


def literal_set(text, lang, name, branches_only=False):
    """Sorted unique literals the script's branches (and, unless branches_only, its shipped
    assignment) name for the selector."""
    return sorted({v for _, v, src in literal_sites(text, lang, name)
                   if not (branches_only and src != "branch")})


def resolve(text, lang, name, value, unchecked=False, script=None):
    """Decide what to write for name=value. Returns the per-selector record; raises
    SelectorRefused when the value is not one the script knows (or has no assignment line)."""
    try:
        alist = assignment_lines(text, lang, name)
    except SelectorRefused as e:      # a Python source this interpreter does not parse
        raise e.bound(script, name, value)
    if not alist:
        raise SelectorRefused(script, name, value, [], "no-assignment")
    if len(alist) > 1:
        # a later literal assignment would silently override the variant's line
        raise SelectorRefused(script, name, value, [], "multiple-assignments",
                              "lines " + ", ".join("%d (%r)" % (ln, v) for ln, v in alist))
    a = alist[0]
    sites = literal_sites(text, lang, name)
    branch = sorted({v for _, v, src in sites if src == "branch"})
    lits = sorted({v for _, v, _ in sites})
    rec = {"requested": value, "assignment_line": a[0], "shipped_value": a[1],
           "literals": lits, "branch_literals": branch,
           "sites": [{"line": ln, "literal": v, "source": src} for ln, v, src in sites]}
    if not branch:
        if not unchecked:
            raise SelectorRefused(script, name, value, lits, "no-branch-literals")
        rec.update(written=value, matched=None, mode="unchecked")
        return rec
    if value in lits:
        rec.update(written=value, matched=value, mode="matched")
        return rec
    ci = [v for v in lits if v.lower() == value.lower()]
    if len(ci) == 1:
        rec.update(written=ci[0], matched=ci[0], mode="matched-case-insensitive")
        return rec
    raise SelectorRefused(script, name, value, lits, "not-in-literal-set")


def _annotate_ok(lang, text, line):
    if lang == "stata":
        return "#delimit" not in text and "///" not in line and "/*" not in line
    if lang == "matlab":
        return "..." not in line
    return True


def render(text, lang, name, value, annotate=True, note=None):
    """Return text with the selector's assignment line rewritten to value (and annotated)."""
    lines = text.split("\n")
    if lang == "python":
        a = _py_assignment(text, name)
        if a is None:
            raise SelectorRefused(None, name, value, [], "no-assignment")
        ln, new = a[0], _py_render(lines[a[0] - 1], value, a[2], a[3])
    else:
        a = find_assignment(text, lang, name)
        if a is None:
            raise SelectorRefused(None, name, value, [], "no-assignment")
        ln = a[0]
        if lang == "stata":
            new = _stata_render(lines[ln - 1], value, re.escape(name))
        else:
            new = {"matlab": _matlab_render, "r": _r_render}[lang](lines[ln - 1], value)
    if new is None:
        raise SelectorRefused(None, name, value, [], "assignment line could not be rewritten")
    if annotate and note and _annotate_ok(lang, text, lines[ln - 1]):
        eol = "\r" if new.endswith("\r") else ""     # CRLF sources keep their line ending
        new = new.rstrip() + "  %s variant_selectors: %s" % (COMMENT_LEADER[lang], note) + eol
    lines[ln - 1] = new
    return "\n".join(lines)


def _note(name, rec, script_base):
    if rec["mode"] == "unchecked":
        return '%s "%s" unchecked (no branch literal in %s)' % (name, rec["written"], script_base)
    return '%s "%s" matched "%s" of {%s}' % (name, rec["written"], rec["matched"],
                                            ", ".join(rec["literals"]))


def default_out(script, written):
    """`port_v_<stem>_<tag><ext>` beside the script; the tag is the sorted name+value pairs
    with every character outside [A-Za-z0-9_] written as `_` (a value can carry `/`, `..`
    or a space: the variant never leaves the script's directory)."""
    stem, ext = os.path.splitext(os.path.basename(script))
    tag = "_".join("%s%s" % (k, v) for k, v in sorted(written.items())) or "default"
    safe = re.sub(r"[^A-Za-z0-9_]", "_", "port_v_%s_%s" % (stem, tag))
    return os.path.join(os.path.dirname(script), safe + ext)


def write_variant(script, sets, lang=None, unchecked=(), out=None, dry_run=False,
                  annotate=True):
    """Write the selector variant of `script` for {name: value} `sets`; return the record.
    Raises SelectorRefused (nothing is written) when any value is not one the script knows."""
    lang = lang or lang_of(script)
    if lang not in LANGS:
        raise ValueError("cannot infer the language of %s; pass lang=" % script)
    if not os.path.isfile(script):
        raise FileNotFoundError(script)
    # newline="" : the source's own line endings survive into the variant
    with open(script, encoding="utf-8", errors="surrogateescape", newline="") as f:
        text = f.read()
    base = os.path.basename(script)
    records, written = {}, {}
    for name in sorted(sets):
        rec = resolve(text, lang, name, sets[name], unchecked=name in unchecked, script=script)
        records[name] = rec
        written[name] = rec["written"]
    new = text
    for name in sorted(sets):
        new = render(new, lang, name, written[name], annotate=annotate,
                     note=_note(name, records[name], base))
    out = out or default_out(script, written)
    record = {"tool": "variant_selectors", "version": __version__,
              "stamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "lang": lang, "source": {"path": base, "sha256": _sha256(script)},
              "variant": {"path": os.path.basename(out), "sha256": None, "written": False},
              "sidecar": os.path.basename(out) + ".selectors.json",
              "selectors": records}
    if dry_run:
        record["variant_text"] = new
        return record
    with open(out, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(new)
    record["variant"].update(sha256=_sha256(out), written=True)
    with open(out + ".selectors.json", "w", encoding="utf-8") as f:
        json.dump(record, f, indent=1, sort_keys=True)
        f.write("\n")
    record["out"] = out
    return record


# --------------------------------------------------------------------------- selftest
# Synthetic scripts written for this selftest: generic selector names and values.
FIXTURES = {
    "sel.do": r'''* synthetic selector script (Stata)
local good = "alpha"      // selector: alpha, beta or gamma
local level   "north"     // no branch below reads this one
global model = "base"
local start = 1
/* a commented-out branch must not count:
if "`good'" == "omega" {
    display "never"
}
*/
* if "`good'" == "sigma" display "also commented"
if "`good'" == "beta" {
    global tag = "b"
}
else if "`good'" == "alpha" {
    global tag = "a"
}
else if "`good'"=="gamma" {
    global tag = "g"
}
if inlist("`good'", "alpha", "beta") display "ab"
if "${model}" != "alt" {
    display "base model"
}
if "$model" == "base" & "`level'" != "" display "ok"
rename price_`good' price
''',
    "sel_letter.do": r'''* synthetic sibling script: the SAME selector under a one-letter vocabulary
local good = "a"
if ("`good'" == "a") {
    global tag = "alpha"
}
else if ("`good'" == "b") {
    global tag = "beta"
}
else if ("`good'" == "g") {
    global tag = "gamma"
}
''',
    "sel.m": r'''% synthetic selector script (MATLAB/Octave)
good = 'alpha';   % selector: alpha, beta or gamma
level = "north";  % no branch reads this one
model = 'base';
%{
switch good
    case 'omega'
        disp('never');
end
%}
% case 'sigma' -- commented out
switch lower(good)
    case 'alpha'
        tag = 'a';
    case {'beta', "gamma"}
        tag = 'bg';
    otherwise
        error('unknown good');
end
if strcmp(model, 'base') || strcmpi(model, 'alt')
    disp('model ok');
end
x = 'it''s % not a comment'; y = x';
for k = 1:2
    if k == 2, disp(k), end
end
switch model
    case 'base'
        disp('b');
end
''',
    "sel.py": r'''"""synthetic selector script (python)"""
good = "alpha"  # selector: alpha, beta or gamma
level = 'north'  # no branch reads this one
model = "base"
TABLE = {"base": 1, "alt": 2}
# if good == "omega":  (a comment must not count)
if good == "alpha":
    tag = "a"
elif good in ("beta", "gamma"):
    tag = "bg"
else:
    raise SystemExit("unknown good")
weight = TABLE[model]
''',
    # python >= 3.10 syntax: kept OUT of sel.py so the selftest runs on the documented python3
    # (3.9); exercised below per interpreter -- read on >= 3.10, refused as not parsing below
    "sel_match.py": r'''"""synthetic selector script (python, match/case)"""
good = "alpha"  # selector: alpha, beta or gamma
match good:
    case "alpha" | "beta":
        tag = "ab"
    case "gamma":
        tag = "g"
    case _:
        raise SystemExit("unknown good")
''',
    "sel.R": r'''# synthetic selector script (R)
good <- "alpha"   # selector: alpha, beta or gamma
level = 'north'   # no branch reads this one
model <- "base"
# if (good == "omega") stop("never")  -- a comment must not count
tag <- switch(good,
              alpha = "a",
              "beta" = "b",
              `gamma` = "g",
              stop("unknown good"))
if (model == "base" || model %in% c("alt")) {
  cat("model ok\n")
}
s <- "a # hash inside a string is not a comment"
''',
}

EXPECT = {  # per fixture: selector -> (branch literals, shipped default)
    "sel.do": {"good": (["alpha", "beta", "gamma"], "alpha"),
               "model": (["alt", "base"], "base"), "level": ([], "north")},
    "sel.m": {"good": (["alpha", "beta", "gamma"], "alpha"),
              "model": (["alt", "base"], "base"), "level": ([], "north")},
    "sel.py": {"good": (["alpha", "beta", "gamma"], "alpha"),
               "model": (["alt", "base"], "base"), "level": ([], "north")},
    "sel.R": {"good": (["alpha", "beta", "gamma"], "alpha"),
              "model": (["alt", "base"], "base"), "level": ([], "north")},
}


def selftest(keep=None):
    d = keep or tempfile.mkdtemp(prefix="variant_selectors_selftest_")
    os.makedirs(d, exist_ok=True)
    for fn, txt in FIXTURES.items():
        with open(os.path.join(d, fn), "w", encoding="utf-8") as f:
            f.write(txt)
    n_ok, n_all = 0, 0

    def check(cond, label):
        nonlocal n_ok, n_all
        n_all += 1
        n_ok += bool(cond)
        print("  %s  %s" % ("ok  " if cond else "FAIL", label))

    for fn, expect in EXPECT.items():
        p = os.path.join(d, fn)
        lang = lang_of(p)
        check(lang in LANGS, "%s: language inferred (%s)" % (fn, lang))
        text = FIXTURES[fn]
        for name, (branch, default) in expect.items():
            got = literal_set(text, lang, name, branches_only=True)
            check(got == branch, "%s: %s branch literals %s" % (fn, name, got))
            a = find_assignment(text, lang, name)
            check(a is not None and a[1] == default,
                  "%s: %s shipped default %r at line %s" % (fn, name, a and a[1], a and a[0]))
        # a known value: only the assignment line changes (plus its annotation)
        rec = write_variant(p, {"good": "beta"})
        with open(rec["out"], encoding="utf-8") as f:
            var = f.read().split("\n")
        src = text.split("\n")
        ln = rec["selectors"]["good"]["assignment_line"]
        check(len(var) == len(src) and all(var[i] == src[i] for i in range(len(src))
                                            if i != ln - 1),
              "%s: variant differs from source only on line %d" % (fn, ln))
        va = find_assignment("\n".join(var), lang, "good")
        check(va == (ln, "beta"),
              "%s: line %d now assigns beta: %s" % (fn, ln, var[ln - 1].strip()[:60]))
        check("variant_selectors: good \"beta\" matched \"beta\"" in var[ln - 1],
              "%s: inline note records the matched literal" % fn)
        check(rec["selectors"]["good"]["mode"] == "matched" and
              rec["selectors"]["good"]["matched"] == "beta",
              "%s: record mode=matched literal=beta" % fn)
        sc = os.path.join(d, rec["sidecar"])
        with open(sc, encoding="utf-8") as f:
            side = json.load(f)
        check(side["selectors"]["good"]["matched"] == "beta" and
              side["variant"]["sha256"] == _sha256(rec["out"]),
              "%s: sidecar %s carries the match and the variant sha256" % (fn, rec["sidecar"]))
        check(os.path.basename(rec["out"]) == "port_v_sel_goodbeta" + os.path.splitext(fn)[1],
              "%s: default variant name %s" % (fn, os.path.basename(rec["out"])))
        # letter case: written in the script's spelling, mode says so
        rec = write_variant(p, {"good": "GAMMA"}, dry_run=True)
        check(rec["selectors"]["good"]["written"] == "gamma" and
              rec["selectors"]["good"]["mode"] == "matched-case-insensitive",
              "%s: GAMMA -> gamma (matched-case-insensitive)" % fn)
        # a value the script's branches never name
        try:
            write_variant(p, {"good": "omega"})
            check(False, "%s: omega refused" % fn)
        except SelectorRefused as e:
            msg = str(e)
            check(e.reason == "not-in-literal-set" and all(v in msg for v in ("alpha", "beta", "gamma"))
                  and "omega" in msg, "%s: omega refused, list printed: %s" % (fn, msg[:90]))
        check(not os.path.exists(os.path.join(d, "port_v_sel_goodomega" + os.path.splitext(fn)[1])),
              "%s: nothing written on refusal" % fn)
        # a selector with no branch literal: refused unless declared unchecked
        try:
            write_variant(p, {"level": "south"}, dry_run=True)
            check(False, "%s: level refused without unchecked" % fn)
        except SelectorRefused as e:
            check(e.reason == "no-branch-literals", "%s: level refused (no branch literal)" % fn)
        rec = write_variant(p, {"level": "south"}, unchecked=("level",), dry_run=True)
        check(rec["selectors"]["level"]["mode"] == "unchecked" and
              rec["selectors"]["level"]["written"] == "south" and
              "south" in rec["variant_text"].split("\n")[rec["selectors"]["level"]["assignment_line"] - 1],
              "%s: level written unchecked, recorded as such" % fn)
        # a shipped default counts as a literal even with no branch on it: level=north passes
        rec = write_variant(p, {"level": "north"}, unchecked=("level",), dry_run=True)
        check(rec["selectors"]["level"]["mode"] == "unchecked",
              "%s: an unchecked selector is never reported as matched" % fn)
        # two selectors at once; a missing assignment is refused
        rec = write_variant(p, {"good": "gamma", "model": "alt"}, dry_run=True)
        check(rec["selectors"]["model"]["matched"] == "alt" and
              os.path.basename(default_out(p, {"good": "gamma", "model": "alt"}))
              == "port_v_sel_goodgamma_modelalt" + os.path.splitext(fn)[1],
              "%s: two selectors resolved, tag ordered by name" % fn)
        try:
            write_variant(p, {"nosuch": "x"}, dry_run=True)
            check(False, "%s: nosuch refused" % fn)
        except SelectorRefused as e:
            check(e.reason == "no-assignment", "%s: selector with no assignment refused" % fn)
        check(not os.path.exists(os.path.join(d, "port_v_sel_goodgamma_modelalt" + os.path.splitext(fn)[1])),
              "%s: dry-run wrote nothing" % fn)
    # two sibling scripts, word vs letter vocabularies
    w, l = os.path.join(d, "sel.do"), os.path.join(d, "sel_letter.do")
    check(literal_set(FIXTURES["sel_letter.do"], "stata", "good") == ["a", "b", "g"],
          "sibling: letter vocabulary read from its own branches")
    try:
        write_variant(w, {"good": "a"}, dry_run=True)
        check(False, "specimen: letter into the word script refused")
    except SelectorRefused as e:
        check("alpha" in str(e) and e.value == "a", "specimen: letter 'a' into the word script refused: %s" % str(e)[:80])
    try:
        write_variant(l, {"good": "alpha"}, dry_run=True)
        check(False, "specimen: word into the letter script refused")
    except SelectorRefused as e:
        check("a, b, g" in str(e), "specimen: word 'alpha' into the letter script refused: %s" % str(e)[:80])
    check(write_variant(l, {"good": "g"}, dry_run=True)["selectors"]["good"]["matched"] == "g",
          "specimen: each vocabulary accepted by its own script")
    # Stata: no inline note when the script uses #delimit (a trailing comment could swallow a ;)
    delim = "#delimit ;\nlocal good = \"alpha\" ;\nif \"`good'\" == \"beta\" { display 1 ; } ;\n"
    out = render(delim, "stata", "good", "beta", note="x")
    check("variant_selectors" not in out and 'local good = "beta" ;' in out,
          "stata: #delimit script rewritten without an inline note")
    # unquoted Stata form keeps its style
    out = render("local good alpha\nif \"`good'\"==\"beta\" {\n}\n", "stata", "good", "beta")
    check(out.startswith("local good beta"), "stata: unquoted assignment keeps its style")

    # ---- source shapes a naive reader gets wrong (the wrong line rewritten, or a value the
    # script never branches on accepted); one fixture per shape
    def refused(fn):
        try:
            fn()
            return None
        except SelectorRefused as e:
            return e

    def fx(fn, txt, newline="\n"):
        p = os.path.join(d, fn)
        with open(p, "w", encoding="utf-8", newline=newline) as f:
            f.write(txt)
        return p

    # Stata: a longer name sharing the prefix (`goods`) assigned before `good`
    p = fx("adv_prefix.do", 'local goods = "alpha beta gamma"\nlocal good = "alpha"\n'
                            'if "`good\'" == "beta" {\n}\n')
    check(find_assignment(open(p).read(), "stata", "good") == (2, "alpha"),
          "stata: `local goods` is not the assignment of `good`")
    rec = write_variant(p, {"good": "beta"}, dry_run=True)
    check(rec["variant_text"].split("\n")[0] == 'local goods = "alpha beta gamma"',
          "stata: the variant leaves the `goods` line alone")
    # Stata: the macro embedded in a longer string is not a branch on the selector
    p = fx("adv_embed.do", 'local good = "alpha"\nif "KG_`good\'" == "KG_beta" {\n}\n'
                           'if "`good\'" == "gamma" {\n}\n')
    check(literal_set(open(p).read(), "stata", "good", branches_only=True) == ["gamma"],
          "stata: \"KG_`good'\" == \"KG_beta\" yields no literal")
    # Stata: a macro copied into itself is no assignment; `=` is never the value
    p = fx("adv_copy.do", 'global good = "`good\'"\nlocal good = "alpha"\n'
                          'if "`good\'" == "beta" {\n}\n')
    check(find_assignment(open(p).read(), "stata", "good") == (2, "alpha") and
          "=" not in literal_set(open(p).read(), "stata", "good"),
          "stata: `global good = \"`good'\"` is not the assignment and `=` is not a literal")
    # a second literal assignment would override the variant: refused
    p = fx("adv_twice.do", 'local good = "alpha"\nlocal good = "gamma"\n'
                           'if "`good\'" == "beta" {\n}\n')
    e = refused(lambda: write_variant(p, {"good": "beta"}, dry_run=True))
    check(e is not None and e.reason == "multiple-assignments" and "2" in e.detail,
          "stata: two literal assignments refused (%s)" % (e and e.detail))
    # MATLAB: one-line `case 'a', tag = 'z';` names a only
    p = fx("adv_case.m", "good = 'alpha';\nswitch good\n    case 'alpha', tag = 'zzz';\n"
                         "    case {'beta', 'gamma'}, tag = 'yyy';\n    otherwise, error('bad');\nend\n")
    check(literal_set(open(p).read(), "matlab", "good", branches_only=True)
          == ["alpha", "beta", "gamma"], "matlab: one-line case reads the case expression only")
    # R: a data column of the selector's name is not the selector
    p = fx("adv_col.R", 'good <- "alpha"\nsub <- df[df$good == "zzz", ]\n'
                        'sub2 <- df[df$good %in% c("yyy"), ]\nif (good == "beta") cat("b")\n')
    check(literal_set(open(p).read(), "r", "good", branches_only=True) == ["beta"],
          "r: df$good comparisons contribute no literal")
    # Python: a string prefix and a non-ASCII identifier earlier on the line; annotated assignment
    p = fx("adv_prefix.py", 'good = r"alpha"\nif good == "beta":\n    pass\n')
    rec = write_variant(p, {"good": "beta"}, dry_run=True)
    check(rec["variant_text"].startswith('good = r"beta"'),
          "python: r-prefixed constant keeps its prefix: %s" % rec["variant_text"].split("\n")[0][:20])
    p = fx("adv_utf8.py", 'ü = 1; good = "alpha"\nif good == "beta":\n    pass\n')
    rec = write_variant(p, {"good": "beta"}, dry_run=True)
    check(rec["variant_text"].split("\n")[0].startswith('ü = 1; good = "beta"'),
          "python: byte offsets converted to character offsets")
    p = fx("adv_ann.py", 'good: str = "alpha"\nif good == "beta":\n    pass\n')
    check(find_assignment(open(p).read(), "python", "good") == (1, "alpha"),
          "python: annotated assignment recognised")
    # the variant's name never leaves the directory
    p = fx("adv_name.do", 'local good = "alpha"\nlocal where = "here"\n'
                          'if "`good\'" == "sub/dir" {\n}\n')
    o1 = default_out(p, {"where": "../../escape"})
    o2 = default_out(p, {"good": "sub/dir"})
    check(os.path.dirname(o1) == d and os.path.dirname(o2) == d and "/" not in os.path.basename(o2),
          "default_out: path characters in a value are sanitised (%s)" % os.path.basename(o1))
    # CRLF source: every line keeps its ending, the note included
    p = fx("adv_crlf.do", 'local good = "alpha"\r\nif "`good\'" == "beta" {\r\n}\r\n', newline="")
    rec = write_variant(p, {"good": "beta"})
    with open(rec["out"], "rb") as f:
        raw = f.read()
    check(raw.count(b"\r\n") == 3 and b"\n" not in raw.replace(b"\r\n", b""),
          "stata: CRLF source keeps CRLF on every line of the variant")
    # duplicate --set on the CLI is refused
    p = fx("adv_dup.do", 'local good = "alpha"\nif "`good\'" == "beta" {\n}\n')
    check(main(["write", p, "--set", "good=beta", "--set", "good=alpha", "--dry-run"]) == 2,
          "cli: --set NAME given twice is refused (rc 2)")

    # ---- the interpreter floor (python 3.9 has no match/case): the same assertion count on
    # every interpreter; what each one asserts depends on whether `match` parses here
    print("  interpreter python %s: ast.Match %s" % (
        _PY_VERSION, "present" if hasattr(ast, "Match") else "absent (match/case fixture gated)"))
    ext = ".py"
    # (1) a plain Python target -- compare / in / dict keys -- is read on THIS interpreter,
    # through the library and through the CLI (no ast.Match needed)
    p = os.path.join(d, "sel.py")
    check(literal_set(FIXTURES["sel.py"], "python", "good", branches_only=True) == ["alpha", "beta", "gamma"],
          "python %s: plain target read without ast.Match" % _PY_VERSION)
    check(main(["literals", p, "good", "model"]) == 0, "python %s: cli literals on the plain target rc 0" % _PY_VERSION)
    check(main(["write", p, "--set", "good=beta", "--dry-run"]) == 0,
          "python %s: cli write --dry-run on the plain target rc 0" % _PY_VERSION)
    # (2) the match/case fixture, per interpreter
    pm = os.path.join(d, "sel_match.py")
    if sys.version_info >= (3, 10):
        got = literal_set(FIXTURES["sel_match.py"], "python", "good", branches_only=True)
        check(got == ["alpha", "beta", "gamma"], "python >= 3.10: match/case literals read %s" % got)
        rec = write_variant(pm, {"good": "gamma"}, dry_run=True)
        check(rec["selectors"]["good"]["matched"] == "gamma",
              "python >= 3.10: the match/case script accepts its own literal")
        e = refused(lambda: write_variant(pm, {"good": "omega"}, dry_run=True))
        check(e is not None and e.reason == "not-in-literal-set" and "gamma" in str(e),
              "python >= 3.10: the match/case script refuses omega with the set")
        check(main(["literals", pm, "good"]) == 0, "python >= 3.10: cli literals on the match/case script rc 0")
        check(main(["write", pm, "--set", "good=gamma", "--dry-run"]) == 0,
              "python >= 3.10: cli write --dry-run on the match/case script rc 0")
    else:
        e = refused(lambda: write_variant(pm, {"good": "gamma"}, dry_run=True))
        check(e is not None and e.reason == "python-source-does-not-parse",
              "python < 3.10: the match/case script is refused as not parsing, never mis-read")
        check(e is not None and "sel_match.py" in str(e) and "line 3" in str(e)
              and "python >= 3.10" in str(e) and _PY_VERSION in str(e),
              "python < 3.10: the refusal names the script, the line and the interpreter: %s" % str(e)[:100])
        check(not [f for f in os.listdir(d) if f.startswith("port_v_sel_match")],
              "python < 3.10: nothing written for the match/case script")
        check(main(["literals", pm, "good"]) == 1,
              "python < 3.10: cli literals on the match/case script -> REFUSED rc 1, no traceback")
        check(main(["write", pm, "--set", "good=gamma", "--dry-run"]) == 1,
              "python < 3.10: cli write on the match/case script -> REFUSED rc 1, no traceback")
    # (3) the CLI boundary on every interpreter: a source that never parses, a missing script
    p = fx("adv_broken.py", 'good = "alpha"\nif good == :\n    pass\n')
    check(main(["literals", p, "good"]) == 1, "cli: literals on a non-parsing python source -> REFUSED rc 1")
    check(main(["literals", p]) == 1, "cli: literals with no NAME on a non-parsing python source -> REFUSED rc 1")
    check(main(["write", p, "--set", "good=beta", "--dry-run"]) == 1,
          "cli: write on a non-parsing python source -> REFUSED rc 1")
    check(not os.path.exists(os.path.join(d, "port_v_adv_broken_goodbeta" + ext)),
          "cli: nothing written for a non-parsing python source")
    check(main(["literals", os.path.join(d, "no_such_script.py"), "good"]) == 2,
          "cli: literals on a missing script -> rc 2 (as write)")
    e = refused(lambda: literal_set('x = "a"\nif x == :\n', "python", "x"))
    check(e is not None and e.reason == "python-source-does-not-parse" and "<text>" in str(e),
          "library: a non-parsing python text raises SelectorRefused(python-source-does-not-parse)")
    # ---- the interpreter-floor hint on a parse failure (same count on every interpreter)
    # (4) a failing line that merely STARTS with the word `match` is not a match statement: the
    # refusal must not blame the interpreter floor for a source that fails on every version
    e = refused(lambda: literal_set('good = "alpha"\nmatch = \nif good == "alpha":\n    pass\n',
                                    "python", "good"))
    check(e is not None and e.reason == "python-source-does-not-parse" and "line 2" in str(e)
          and "python >= 3.10" not in str(e),
          "library: `match =` parse failure carries no >= 3.10 hint: %s" % str(e)[:90])
    # (5) the selector branched by `==` while a `match` on ANOTHER variable is in the file
    mixed = ('good = "alpha"\nmode = "fast"\nif good == "alpha":\n    k = 1\nelif good == "beta":\n'
             '    k = 2\nmatch mode:\n    case "fast":\n        t = 1\n    case _:\n        t = 2\n')
    if sys.version_info >= (3, 10):
        check(literal_set(mixed, "python", "good", branches_only=True) == ["alpha", "beta"],
              "python >= 3.10: `==` literals read beside a match on another variable")
    else:
        e = refused(lambda: literal_set(mixed, "python", "good"))
        check(e is not None and e.reason == "python-source-does-not-parse" and "line 7" in str(e)
              and "python >= 3.10" in str(e),
              "python < 3.10: a match on another variable still refuses the whole source (line 7, hint)")

    print("selftest: %d/%d assertions passed" % (n_ok, n_all))
    print("selftest: %s" % ("PASS" if n_ok == n_all else "FAIL"))
    if keep:
        print("fixtures and variants kept under %s" % keep)
    else:
        shutil.rmtree(d, ignore_errors=True)
    return 0 if n_ok == n_all else 1


# --------------------------------------------------------------------------- CLI
def _cmd_literals(a):
    lang = a.lang or lang_of(a.script)
    if lang not in LANGS:
        print("variant_selectors: cannot infer the language of %s; pass --lang" % a.script)
        return 2
    if not os.path.isfile(a.script):
        print("variant_selectors: no such script %s" % a.script)
        return 2
    with open(a.script, encoding="utf-8", errors="surrogateescape", newline="") as f:
        text = f.read()
    out = {}
    try:      # a Python source this interpreter does not parse: REFUSED, rc 1, no traceback
        names = a.names or _candidate_names(text, lang)
        for name in names:
            asg = find_assignment(text, lang, name)
            sites = literal_sites(text, lang, name)
            out[name] = {"assignment_line": asg and asg[0], "shipped_value": asg and asg[1],
                         "branch_literals": sorted({v for _, v, s in sites if s == "branch"}),
                         "literals": sorted({v for _, v, _ in sites}),
                         "sites": [{"line": ln, "literal": v, "source": s} for ln, v, s in sites]}
    except SelectorRefused as e:
        print("VARIANT-SELECTORS: REFUSED %s" % e.bound(a.script))
        return 1
    if a.json:
        print(json.dumps(out, indent=1, sort_keys=True))
        return 0
    base = os.path.basename(a.script)
    for name, r in out.items():
        if r["assignment_line"] is None:
            print("%s: %s -- no assignment line" % (base, name))
            continue
        lines = sorted({s["line"] for s in r["sites"] if s["source"] == "branch"})
        print("%s: %s = %r (line %d); branch literals {%s} at lines %s" % (
            base, name, r["shipped_value"], r["assignment_line"],
            ", ".join(r["branch_literals"]), ",".join(str(x) for x in lines) or "-"))
    return 0


def _candidate_names(text, lang):
    """Selector names: string-assigned identifiers that at least one branch compares."""
    if lang == "python":
        names = [_py_target(n) for n in ast.walk(_py_tree(text))
                 if _py_target(n) and isinstance(n.value, ast.Constant)
                 and isinstance(n.value.value, str)]
    else:
        masked = _mask(text, lang)
        pat = {"stata": r"^[ \t]*(?:local|loc|global|glo|gl)[ \t]+(%s)" % _IDENT,
               "matlab": r"^[ \t]*(%s)[ \t]*=[ \t]*['\"]" % _IDENT,
               "r": r"^[ \t]*(%s)[ \t]*(?:<<-|<-|=)[ \t]*['\"]" % _IDENT.replace("_]", "_.]")}[lang]
        names = re.findall(pat, masked, re.M)
    out = []
    for n in names:
        if n not in out and find_assignment(text, lang, n) and \
                literal_set(text, lang, n, branches_only=True):
            out.append(n)
    return out


def _cmd_write(a):
    sets = {}
    for kv in a.set:
        if "=" not in kv:
            print("variant_selectors: --set expects NAME=VALUE, got %r" % kv)
            return 2
        k, v = kv.split("=", 1)
        if k.strip() in sets:
            print("variant_selectors: --set %s given twice (%r and %r); nothing written"
                  % (k.strip(), sets[k.strip()], v))
            return 2
        sets[k.strip()] = v
    if not os.path.isfile(a.script):
        print("variant_selectors: no such script %s" % a.script)
        return 2
    try:
        rec = write_variant(a.script, sets, lang=a.lang, unchecked=tuple(a.unchecked),
                            out=a.out, dry_run=a.dry_run, annotate=not a.no_annotate)
    except SelectorRefused as e:
        print("VARIANT-SELECTORS: REFUSED %s" % e)
        return 1
    except ValueError as e:
        print("variant_selectors: %s" % e)
        return 2
    base = os.path.basename(a.script)
    for name, r in rec["selectors"].items():
        print("  %s: %s" % (base, _note(name, r, base)))
    if a.dry_run:
        print("VARIANT-SELECTORS: DRY-RUN (nothing written) %s" % rec["variant"]["path"])
    else:
        print("VARIANT-SELECTORS: OK %s (sidecar %s)" % (rec["out"], rec["sidecar"]))
    if a.json:
        print(json.dumps({k: v for k, v in rec.items() if k != "variant_text"},
                         indent=1, sort_keys=True))
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv:
        argv = ["selftest"] + [x for x in argv if x != "--selftest"]
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version="variant_selectors " + __version__)
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("literals", help="list selectors and their branch literals")
    p.add_argument("script")
    p.add_argument("names", nargs="*")
    p.add_argument("--lang", choices=LANGS)
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=_cmd_literals)
    p = sub.add_parser("write", help="write a selector variant beside the script")
    p.add_argument("script")
    p.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", required=True)
    p.add_argument("--lang", choices=LANGS)
    p.add_argument("--unchecked", action="append", default=[], metavar="NAME",
                   help="write NAME without a branch-literal check (recorded as unchecked)")
    p.add_argument("--out")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-annotate", action="store_true",
                   help="no inline note on the assignment line (the sidecar is always written)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=_cmd_write)
    p = sub.add_parser("selftest", help="four-language synthetic selftest")
    p.add_argument("--keep", metavar="DIR", help="write the fixtures and variants here")
    p.set_defaults(fn=lambda a: selftest(a.keep))
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 2
    try:
        return a.fn(a)
    except SelectorRefused as e:      # the CLI boundary: a refusal is a line and rc 1, never a traceback
        print("VARIANT-SELECTORS: REFUSED %s" % e.bound(getattr(a, "script", None)))
        return 1


if __name__ == "__main__":
    sys.exit(main())
