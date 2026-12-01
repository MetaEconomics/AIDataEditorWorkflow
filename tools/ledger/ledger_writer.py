#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""ledger_writer.py -- assemble <case>/ledger/ledger.json from source fragments.

Contract: the `## Ledger layout` section of the README of the companion
repository MetaEconomics/AIDataEditorDatabase
(https://github.com/MetaEconomics/AIDataEditorDatabase), the vocabulary of
record, carried in the VOCABULARY block below with the additions of this
workflow's own that WORKFLOW.md 7.0 names (one block shared byte for byte
with ledger_validate.py and gen_database_md.py). The ledger holds one
top-level key `notice` (the text stating the record's licence, written first on
every ledger: the text --notice gives, else DEFAULT_NOTICE, the empty string,
which states no licence) and then three
normalized tables, each a JSON array:

  values       one row per value stated anywhere in the published article or
               its online appendix that a reader would expect the authors
               calculated by code; fields (in order): VOCABULARY["value_fields"]
               -- value_id, label, printed, status, status_reason,
               declares_runnable, original_runnability, reproduced,
               reproduced_se, reproduced_se_method, reproduced_se_n, tolerance,
               tolerance_source, comparison_leg, comparison_class,
               printed_parsed, printed_decimals,
               log_checkable, logged, original_script, engine,
               engine_release, engine_value, engine_se,
               engine_value_source, port_vs_engine_reason, vs_print_reason
  appearances  one row per printed occurrence of a value; the defined total
               order over appearances is (doc, section, page, seq)
               fields: appearance_id, value_id, doc, section, page, seq,
                       element, location, detail, published, inferential
  alternatives one row per sensitivity/improvement variant tried
               fields: alternative_id, value_id, exercise, variant, value,
                       seconds, baseline_seconds, machine, runs, statistic,
                       the README's key note and this
                       workflow's own keys (machine among the ten above;
                       published, change, direction: WORKFLOW.md 7.0) on
                       the rows that carry them
                       (VOCABULARY["alternative_fields"]);
                       `machine` is the hardware and software configuration
                       the runtimes were measured on (WORKFLOW.md 7.0),
                       written as the fragment gives it;
                       `variant` on an extension row may carry
                       `extension_type:uncertainty`, `extension_type:sensitivity`
                       or `extension_type:substantive`. A secondary-analysis
                       row whose base is not a row in `values` is not
                       assembled here: its home is the sibling working file
                       `ledger/alternatives_unanchored.json` (WORKFLOW.md 7.0:
                       a `notice` and `rows`, each row the
                       alternatives fields plus `base_value_id` and
                       `why_unanchored`), and this writer
                       neither reads nor writes the file

Conventions pinned here (enforced by ledger_validate.py):
  * `status` is one of REPRODUCED, DIFFERS, NOT-REPRODUCIBLE, IN-PROGRESS or
    NONRUNNABLE:<label> (never a bare NONRUNNABLE; the label one of
    PACKAGE-DATA-ABSENT, PACKAGE-CODE-ABSENT, SOFTWARE-UNAVAILABLE:<name>,
    COMPUTE-TOO-HIGH). A fragment row that omits `status` is refused: the
    writer fills no status, because a status is a finding.
  * `reproduced` is a JSON number, null, or {"min": lo, "max": hi} -- the
    object form is permitted ONLY under true mathematical indeterminacy; null
    on every row whose status names no port value.
  * `reproduced_se` is a number, {"min","max"}, `n/a:<reason>`, `pending`, or
    empty; `reproduced_se_method` one token, a head and an optional `:<detail>`
    (`mc-sd:batch-means`; `none` where no uncertainty is computed);
    `reproduced_se_n` an integer or empty.
  * `comparison_leg`, `comparison_class`, `printed_parsed`, `printed_decimals`
    are filled on REPRODUCED cells (`comparison_class` also `two-step-rounding`
    on a DIFFERS cell booked ROUNDING) and empty otherwise; `vs_print_reason`
    on DIFFERS cells only; `status_reason` on NOT-REPRODUCIBLE cells only;
    `original_runnability` beside a port value only.
  * `tolerance` is the prespecified per-value tolerance defining "identical"
    for declared purposes: an absolute bound in the value's stored unit, 0 to
    claim bit-identity; null (or omitted) means the default, floating-point
    ULP of `reproduced`.
  * `tolerance_source` is the numerical tolerance, if any, the calculation of
    the value uses: `<value> <ABS|REL> <setting> <file>:<line>` when the
    package's code states it, `default <engine> <setting> <value>` when
    inferred, `<value> <ABS|REL> <setting> port` when the port's own
    calculation sets it; up to three (a list) when several apply, the binding
    one first; empty when the calculation uses none.
  * `logged` is empty when log_checkable="no"; when "yes" it carries the
    log's own printed string if the log has one (one-directional).
  * `printed` is the printed token the comparison read at the value's first
    appearance, with the sign and decimal point as read where the page's text
    layer renders a glyph differently (a minus sign rendered as another
    character, a dropped leading zero); an empty `printed` is filled with that appearance's
    `published` string as extracted, a given one is kept.
  * a running-text excerpt in `detail` or `label` keeps the printed token and a few
    words on each side (WINDOW_WORDS; the excerpt window below).
  * appearance_id == "<doc>_<section>_p<page>_<seq>" built from its own fields.
  * seq ranks the checked appearances on one (doc, page) 1..n in reading order.
  * A fragment row carrying a field outside its table, a vocabulary cell
    (VOCABULARY_FIELDS, save the open `reproduced_se_method` list) holding
    anything but a token of the layout (layout_token), or a free-text cell
    opening with the marker form (MARKER_HEAD_RE: a status written as text)
    is named on assembly and nothing is written. `note` is a field of the
    README's alternatives table, admitted there; the values table has none.

Fill values for an OMITTED field of a fragment's values row (VALUE_DEFAULTS):
the yes/no flags take the README's "otherwise" values (declares_runnable=yes,
log_checkable=no), the string fields the empty string, the numeric fields
null; `status` has no fill.

Sources: every *.json file in the case's `work/ledger_sources/` directory
(override with --sources-dir), merged in sorted filename order -- later
files win by id. Each fragment carries any subset of the three tables (rows
in the shapes above), plus two optional overlay keys applied before its rows
are merged:

  {"rename_values": {"old_id": "new_id"},
   "drop": {"values": [...], "appearances": [...], "alternatives": [...]}}

Fragments are how the audit's own scripts (WORKFLOW.md phases 3, 5b-5d) and
the author's print extraction (phase 2) contribute rows: mechanical rows
are emitted by code from the same measurements the `logs/` records carry;
authored rows (published strings, pages, sections, seq) live in
hand-written fragments. Fragments are working files of the audit (under
`work/`); the assembled `ledger/ledger.json` is the record.

Build-side hygiene: an internal-infrastructure guard refuses to emit any
row containing absolute paths, session identifiers or temporary-directory
names. Run
ledger_validate.py on the result before the ledger ships.

An empty assembly never replaces a populated ledger: when the sources
directory is missing or holds no fragment, so that the assembled tables
would be empty, and `ledger/ledger.json` already holds a row in any table
(or cannot be read), the writer refuses -- one REFUSED line on stderr
naming the ledger, its row counts and the sources directory, nothing
written, exit status 1. Over no ledger, or one whose three tables are
empty, the empty ledger is written.

Usage:
  ledger_writer.py CASE_DIR [--sources-dir DIR] [--notice TEXT] [--dry-run] [-q]
  CASE_DIR may repeat; each gets <CASE_DIR>/ledger/ledger.json. --notice TEXT is the
  ledger's `notice`, the record's licence statement as its publisher words it; without
  it the notice is empty and the ledger states no licence.
  Exit status 0 when every case was assembled, 1 when any case was refused.
"""

import argparse
import glob
import json
import os
import re
import sys
from collections import OrderedDict

# ------------------------------------------------------------------ VOCABULARY
# The ledger vocabulary of record is the Database README's `## Ledger layout` section:
# its `values`, `appearances` and `alternatives` field tables, its status values, its
# runnability labels, its reason vocabulary, its comparison legs and classes and its
# `reproduced_se_method` tokens. The block carries that section's lists (the source named in
# VOCABULARY["source"] by the README's section title: Database README, section Ledger layout;
# the S17 message that refuses a token outside the layout prints it) plus the additions of this
# workflow's own, which WORKFLOW.md 7.0 defines: the `alternatives` keys `machine`, `published`, `change`
# and `direction` with the direction list (VOCABULARY["direction"]), and the
# `engine_value_source` token `other-party-run`. The three ledger modules (ledger_validate.py,
# ledger_writer.py, gen_database_md.py) carry this block as one text and the ledger selftest
# checks the three copies byte for byte. A token outside a field's list is refused by name,
# naming the field (S16); a vocabulary cell (VOCABULARY_FIELDS) holding anything but a token of
# the layout (layout_token) is refused by name as well (S17, an error), while the marker form
# opening a free-text cell (`DIFFERS: ...`, MARKER_HEAD_RE) draws a warning only, the row's
# `status` being the record. Where a list is open in the README (`reproduced_se_method` gives
# examples), VOCABULARY says so and the shape rule stands beside it (OPEN_LIST_FIELDS).
VOCABULARY = {
    "source": "Database README, section Ledger layout",
    # `values`: one row per value stated in the article or its online appendix, the fields
    # in the README's order
    "value_fields": [
        "value_id", "label", "printed", "status", "status_reason", "declares_runnable",
        "original_runnability", "reproduced", "reproduced_se", "reproduced_se_method",
        "reproduced_se_n", "tolerance", "tolerance_source", "comparison_leg",
        "comparison_class", "printed_parsed", "printed_decimals",
        "log_checkable", "logged", "original_script",
        "engine", "engine_release", "engine_value", "engine_se", "engine_value_source",
        "port_vs_engine_reason", "vs_print_reason"],
    # `engine_release`: the release the engine value was produced under, as
    # `<software> <version>` (`Stata 17.0`, `MATLAB R2021a`);
    # beside `engine`; empty when the run names no version (the README's row
    # `engine_release`); free text of that form, no token list
    # `engine_value_source`: where `engine_value` comes from, one token: `engine-run` or
    # `shipped-output` (the README's row `engine_value_source`), or this workflow's own
    # `other-party-run` (WORKFLOW.md 7.0): a run of the shipped code in its original software made
    # by another party, the values it printed transcribed with that party's agreement; never an
    # inference; empty where no engine value
    "engine_value_source": ["engine-run", "shipped-output", "other-party-run"],
    "appearance_fields": [
        "appearance_id", "value_id", "doc", "section", "page", "seq", "element", "location", "detail",
        "published", "inferential"],
    # `alternatives`: the README's nine fields of every row and this workflow's own `machine`
    # (WORKFLOW.md 7.0), then the secondary-row keys (the README's row `note`, and
    # this workflow's own keys `published`, `change` and `direction`, WORKFLOW.md 7.0);
    # `machine` and the secondary-row keys are present on the rows that carry them
    "alternative_fields": [
        "alternative_id", "value_id", "exercise", "variant", "value", "seconds",
        "baseline_seconds", "machine", "runs", "statistic",
        "published", "change", "direction", "note"],
    "alternative_secondary_fields": ["published", "change", "direction", "note"],
    "direction": ["same", "larger", "smaller", "sign-flip", "qualitative"],
    # `status`: one of five; NONRUNNABLE is never bare, its label one of the four below
    "status": ["REPRODUCED", "DIFFERS", "NOT-REPRODUCIBLE", "NONRUNNABLE:<label>", "IN-PROGRESS"],
    # `status_reason`: on NOT-REPRODUCIBLE cells only, one of four; OUT-OF-SCOPE (the Database
    # README's words: the article is outside the scope of the reproduction) and
    # NEEDS-ORIGINAL-SOFTWARE (the value cannot be reproduced from documented routines alone; a
    # limit of this project, not of the replication package) are read by the chain function as
    # open rows: the chain function names no exclusion class for them, so reproduction_status is
    # incomplete (repstatus_class) and the 7.1 Summary counts the row untested (null_row_class),
    # except under declares_runnable no, where the declaration governs (a package-documented
    # exclusion, blocked)
    "status_reason": ["NOT-A-CALCULATION", "NO-PRODUCING-CODE", "OUT-OF-SCOPE", "NEEDS-ORIGINAL-SOFTWARE"],
    # runnability labels: in `status` as NONRUNNABLE:<label>, in `original_runnability`
    # beside a port value, and as a `vs_print_reason`; the software name in lower case
    "runnability_labels": ["PACKAGE-DATA-ABSENT", "PACKAGE-CODE-ABSENT",
                           "SOFTWARE-UNAVAILABLE:<name>", "COMPUTE-TOO-HIGH"],
    # the eight release tokens of `vs_print_reason` / `port_vs_engine_reason`
    "reason_tokens": ["DEPOSIT-DOES-NOT-REPRODUCE-PRINT", "MC-ERROR", "ALGORITHM", "PRINTCONV",
                      "ROUNDING", "DATA-CHANGED-AFTER-PAPER", "TYPO", "BUG"],
    # `vs_print_reason` only: NO-AUTHOR-CODE and the four runnability labels
    "vs_print_reason_extra": ["NO-AUTHOR-CODE", "PACKAGE-DATA-ABSENT", "PACKAGE-CODE-ABSENT",
                              "SOFTWARE-UNAVAILABLE:<name>", "COMPUTE-TOO-HIGH"],
    # `port_vs_engine_reason` only: ENGINE-NOT-COMPUTABLE (no engine run can exist) and
    # UNDETERMINED (the cause open; the value then reads IN-PROGRESS)
    "port_vs_engine_reason_extra": ["ENGINE-NOT-COMPUTABLE", "UNDETERMINED"],
    # `comparison_leg`: on REPRODUCED cells
    "comparison_leg": ["half-unit", "port-mc-3se", "relative-0.1pct", "printed-truncation",
                       "prose-approx", "bound", "qualitative", "recorded-status"],
    # `comparison_class`: on REPRODUCED cells, plus `two-step-rounding` on a DIFFERS cell
    # whose only gap is a two-step rounding (vs_print_reason ROUNDING)
    "comparison_class": ["plain", "token-reading", "bound", "en-dash", "en-dash-minus",
                         "jpe-sign-glyph", "percent-as-fraction", "unit-word-stripped",
                         "flag:non-numeric-print", "flag:convention-reading",
                         "reason:printconv-narrative", "printconv:truncation",
                         "prose-approx", "recorded-status", "two-step-rounding"],
    # `reproduced_se_method`: one token, a head and an optional `:<detail>` (`mc-sd:batch-means`);
    # the README lists these as examples (an open list) and `none` where no uncertainty is computed
    "se_method_examples": ["mc-se", "mc-sd-over-seeds", "bootstrap-se", "mc-sd:batch-means", "seed-sd",
                           "posterior-sd", "se", "cluster-se", "robust-se", "delta", "printed-se", "none"],
    # the port's OWN error, the one list of record for the port-mc-3se leg (the README's
    # row `reproduced_se_method`): the README lists the family tokens with their examples --
    # the mc family (`mc`, `mc-se`, `mc-sd`, `mcse-*`; `mc-sd-over-seeds` and
    # `mc-sd:batch-means` its examples), `monte-carlo`, `bootstrap` (`bootstrap-se`), `seed`
    # (`seed-sd`, `seed-draws`, `seed-replication-sd`, `seed-variation`, `seed-spread-sd` and
    # the like), `posterior` (`posterior-sd`), each with any `:<detail>` suffix. A head is a
    # family's token, or a family's token followed by `-` and a suffix (fnmatch patterns;
    # `mcse` takes the suffix only) whose first word is none of the excluded words below
    "se_method_port_own_heads": ["mc", "mc-?*", "mcse-?*", "monte-carlo", "monte-carlo-?*",
                                 "bootstrap", "bootstrap-?*", "seed", "seed-?*", "posterior",
                                 "posterior-?*"],
    # the heads the same README row names as NOT the port's own error (printed, regression,
    # cluster, robust, delta-on-printed, t-stat; its analytic examples printed-se, cluster-se,
    # robust-se, delta, se are no family token): a token whose head is one of these is refused
    "se_method_not_port_own_heads": ["printed", "regression", "cluster", "robust", "delta-on-printed",
                                     "t-stat"],
    # the suffix rule, this tool's reading of the README's "and the like" and of its excluded
    # words: a family token followed by `-` and a suffix whose FIRST word is one of these is
    # not the port's own error (mc-printed, mc-delta-on-printed, bootstrap-printed-se,
    # bootstrap-cluster, mc-cluster, mc-regression, mc-t-stat), while a suffix whose first
    # word is another (mc-sd-over-seeds, seed-replication-sd, mc-bootstrap-cluster) is; a
    # cluster bootstrap is written `bootstrap:cluster`, the detail
    "se_method_port_own_excluded_suffix_words": ["printed", "regression", "cluster", "robust", "delta-on-printed",
                                                 "t-stat"],
    # `reproduced_se` sentinels beside a number (or an interval): `n/a:<reason>`, `pending`
    "se_sentinels": ["n/a:<reason>", "pending"],
    # the count behind a port-own error: `reproduced_se_n` (the README's row: the sample size
    # behind the error, a count or a description) is the number of seeds, replications or
    # runs of the port's own Monte Carlo of THAT statistic whose spread is the error; the
    # port-mc-3se leg line names the count where the field states one (an integer, or a
    # description whose first word is a whole number) and says `count not stated` otherwise;
    # the README sets no minimum and this tool refuses none. The article's own replication count,
    # where the ledger states it, is the word `paper-n-<m>` of the method token's `:<detail>`
    # (`mc-se:paper-n-1000`: the detail's last word, the only word starting `paper-n-`, `<m>`
    # ASCII digits with nothing after them -- se_paper_count), read from the article first and
    # the package's own documentation second, never from its program code; the leg line names
    # it.
    "se_sweep_count_forms": ["<integer>", "<integer> <description>", "<description>", ""],
    "se_paper_count_word": "paper-n-<m>",
    "yes_no": ["yes", "no"],
    "docs": ["article", "appendix"],
    "sections": ["abstract", "introduction", "body", "appendix"],
    "exercises": ["dropobs", "multistart", "precision", "reimplementation", "reformulation",
                  "extension"],
    "statistic": ["single", "median"],
}
# The vocabulary cells: a cell of one of these fields holds a token of the layout, and every other
# string cell is free text. `reproduced_se_method` is the open list (OPEN_LIST_FIELDS): its shape
# rule (S16) stands in place of a token list.
VOCABULARY_FIELDS = ("status", "status_reason", "declares_runnable", "original_runnability", "reproduced_se_method",
                     "comparison_leg", "comparison_class", "log_checkable", "engine_value_source",
                     "port_vs_engine_reason", "vs_print_reason", "exercise", "statistic", "doc", "section")
OPEN_LIST_FIELDS = ("reproduced_se_method",)
# The tokens of the layout: every entry of the lists a vocabulary cell takes (LAYOUT_TOKEN_LISTS),
# read whole; an entry's placeholder stands for its form -- `<label>` a runnability label, `<name>`
# a software name of one or more characters other than white space (the name in lower case is
# S16's rule).
LAYOUT_TOKEN_LISTS = ("status", "status_reason", "runnability_labels", "reason_tokens", "vs_print_reason_extra",
                      "port_vs_engine_reason_extra", "comparison_leg", "comparison_class", "se_method_examples",
                      "engine_value_source", "yes_no", "docs", "sections", "exercises", "statistic")


def _layout_pattern(entry):
    """One list entry as a pattern: its text, a placeholder standing for its form."""
    pattern = re.escape(entry).replace("<name>", r"\S+")
    if "<label>" in pattern:
        pattern = pattern.replace("<label>", "(?:%s)" % "|".join(_layout_pattern(x)
                                                                 for x in VOCABULARY["runnability_labels"]))
    return pattern


LAYOUT_TOKEN_RE = re.compile("|".join(_layout_pattern(x) for k in LAYOUT_TOKEN_LISTS for x in VOCABULARY[k]))


def layout_token(value):
    """True when `value` is, whole, a token of the ledger layout (LAYOUT_TOKEN_RE)."""
    return isinstance(value, str) and LAYOUT_TOKEN_RE.fullmatch(value) is not None


# The marker form: a status, label or reason word of the layout and a colon opening a free-text
# cell (`DIFFERS: ...`), a status written as text; S17 warns on it and the writer refuses the row.
MARKER_WORDS = tuple(sorted({x.split(":")[0] for k in ("status", "status_reason", "runnability_labels", "reason_tokens",
                                                        "vs_print_reason_extra", "port_vs_engine_reason_extra")
                             for x in VOCABULARY[k]}, key=lambda w: (-len(w), w)))
MARKER_HEAD_RE = re.compile(r"^\s*(%s)\s*:" % "|".join(re.escape(w) for w in MARKER_WORDS))
# ----------------------------------------------------------- end of VOCABULARY

VALUE_FIELDS = list(VOCABULARY["value_fields"])
APPEARANCE_FIELDS = list(VOCABULARY["appearance_fields"])
ALTERNATIVE_FIELDS = list(VOCABULARY["alternative_fields"])
# Fill values for an omitted field of a fragment's values row: the README's "otherwise"
# values for the two yes/no flags, the empty string for the string cells, null for the
# numeric cells; `status` has no fill (a status is a finding, never a default)
VALUE_NULL_FIELDS = ("reproduced", "reproduced_se_n", "tolerance", "tolerance_source", "engine_value",
                     "engine_se", "printed_decimals")
VALUE_DEFAULTS = {"declares_runnable": "yes", "log_checkable": "no"}
for _k in VALUE_FIELDS:
    if _k not in VALUE_DEFAULTS and _k not in ("value_id", "status"):
        VALUE_DEFAULTS[_k] = None if _k in VALUE_NULL_FIELDS else ""
TABLE_FIELDS = {"values": VALUE_FIELDS, "appearances": APPEARANCE_FIELDS,
                "alternatives": ALTERNATIVE_FIELDS}
TABLE_KEYS = {"values": "value_id", "appearances": "appearance_id",
              "alternatives": "alternative_id"}

DOCS = list(VOCABULARY["docs"])
SECTIONS = list(VOCABULARY["sections"])
EXERCISES = list(VOCABULARY["exercises"])

# The top-level `notice` of every ledger, written first: the text stating the record's licence (the
# README's Ledger layout), worded by whoever publishes the ledger and given as build_case's `notice` or
# the command line's --notice. The tool claims no licence for anyone's record: given no text, the notice
# is DEFAULT_NOTICE, the empty string, the same text as ledger_validate.DEFAULT_NOTICE (the ledger
# selftest asserts it).
DEFAULT_NOTICE = ""

# Strings that identify a build environment rather than the article: absolute paths,
# session identifiers and temporary-directory names never belong in a ledger; the
# same expression as ledger_validate.py's.
INFRA_RE = re.compile("|".join([
    r"/(?:mnt|home|srv|tmp|var|Users)/",
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
]))

# ------------------------------------------------------------- excerpt window
# The README's field table: an appearance's `detail` locates the print with "a few
# neighboring words for text", and a value's `label` says what the value is "in a few
# words". An excerpt of running text -- the detail of a text, footnote, notes, abstract,
# caption or equation appearance; a quotation that holds the printed token in any detail
# or label; a label that brackets the token inside a sentence -- keeps the token and, on a
# side holding more than WINDOW_OVER words with a letter, the nearest WINDOW_WORDS such
# words (numbers and symbols come along uncounted). A leading locator ("p. 942 text: ",
# "Figure V panel D: "), a trailing page locator and any wording outside the quotation
# marks stand. Running text in which the token cannot be found keeps its last
# 2*WINDOW_WORDS words with a letter once it holds more than TAIL_OVER (the print follows
# it); an unquoted note written into the ledger (it names the deposit, the port, the print or the text
# layer) is left as it is.
WINDOW_WORDS = 5
WINDOW_OVER = 7
TAIL_OVER = 19
_PROSE_ELEMENT_RE = re.compile(r"^(?:text|footnote|fn\b|abstract|in-text|running|body|introduction|conclusions?|equation)"
                               r"|\bnotes?\b|\bcaption\b", re.I)
_QUOTE_RE = re.compile(r"(?:(?<=^)|(?<=[\s(\[:;,=]))(?:'(?P<q>.+?)'|\"(?P<q2>.+?)\"|“(?P<q3>.+?)”|‘(?P<q4>.+?)’)"
                       r"(?=$|[\s)\]:;,.!?—–-])")
_LOCATOR_RE = re.compile(r"^(?:[^\s:;]+,\s+)?(?:(?:(?:pp?|n|fn|sec)\.\s*|(?:page|note|footnote|section|fn)\s+)[\w.\u2013-]+"
                         r"(?:\s+(?:text|prose|body|footnote|note))?\s*[:;,]\s+"
                         r"|(?:pp?|page|n|fn|note|footnote|section|sec)\s*[\w.\u2013-]+"
                         r"(?:\s+(?:text|prose|body|footnote|note))?\s*[:;]\s+)", re.I)
_LEAD_RE = re.compile(r"^[^:]{1,80}?:\s+")
_LEAD_WORDS_RE = re.compile(r"\b(?:table|tab|figure|fig|panel|p|pp|page|footnote|fn|note|notes|text|section|sec"
                            r"|col|column|row|appendix|abstract|introduction|conclusion|caption|equation|eq)\b", re.I)
_TAIL_RE = re.compile(r"\s*\((?:pp?\.\s*|pp?\s+|page\s+)[\divxlc][\w\u2013-]*\)\s*$", re.I)


def _locator_end(s):
    """End of a leading locator ("p. 942 text: ", "Figure V panel D: ") kept before an excerpt."""
    m = _LEAD_RE.match(s)
    if m and len(m.group(0).split()) <= 8 and _LEAD_WORDS_RE.search(m.group(0)):
        return m.end()
    m = _LOCATOR_RE.match(s)
    return m.end() if m else 0


_CONTEXT_RE = re.compile(r"\b(?:extracted\s+)?context:\s*", re.I)
_OURS_RE = re.compile(r"\b(?:deposit|port|ported|printed|prints|echo(?:ed|es|ing)?|earliest|the article|text[- ]layer"
                      r"|restat\w*|replication|convention|enumerated|magnitude-only|verbatim|quoted|in-words|rebuild"
                      r"|read from|plot read|pixel)\b|\s--\s|\s\u2014\s", re.I)
_TABLE_QUOTE_PRE_RE = re.compile(r"(?:row|col|column|panel|heading|header|line|labell?ed|label|sheet|variable|"
                                 r"sub-sample|outcome|title|name|of)\W*$", re.I)


def _token_forms(token):
    t = str(token or "").strip()
    forms = [t] if t else []
    m = re.search(r"\d[\d,.]*\d|\d|[.,]\d+", t)
    if m and m.group(0) != t:
        forms.append(m.group(0))
    return forms


def _find_token(text, token, lo=0, hi=None):
    hi = len(text) if hi is None else hi
    for form in _token_forms(token):
        pat = re.compile(r"(?<![0-9A-Za-z])" + re.escape(form) + r"(?![0-9]|[.,][0-9])")
        spans = [m.span() for m in pat.finditer(text, lo, hi)]
        if spans:
            return spans
    return []


def _window(text, lo, hi, spans, k, over):
    """(a, b): text[lo:hi] cut, on each side of one token occurrence that holds more than
    `over` words with a letter, to the nearest k such words (numbers, symbols and words
    without a letter come along and are not counted); None when some occurrence has at
    most `over` such words on each side."""
    words = [(a + lo, b + lo) for a, b in (m.span() for m in re.finditer(r"\S+", text[lo:hi]))]
    alpha = [bool(re.search(r"[^\W\d_]", text[a:b])) for a, b in words]
    best = None
    for s, e in spans:
        first = next((i for i, (a, b) in enumerate(words) if b > s), None)
        last = max((i for i, (a, b) in enumerate(words) if a < e), default=None)
        if first is None or last is None:
            continue
        nb, na = sum(alpha[:first]), sum(alpha[last + 1:])
        if nb <= over and na <= over:
            return None
        dist = abs((s + e) / 2.0 - (lo + hi) / 2.0)
        if best is None or dist < best[0]:
            best = (dist, first, last, nb, na)
    if best is None:
        return None
    _, first, last, nb, na = best
    i, j = 0, len(words) - 1
    if nb > over:
        c, i = 0, first
        while i > 0 and c < k:
            i -= 1
            c += alpha[i]
    if na > over:
        c, j = 0, last
        while j < len(words) - 1 and c < k:
            j += 1
            c += alpha[j]
    return words[i][0], words[j][1]


def _tail_window(s, lo, hi, k, over):
    """An excerpt whose text does not hold the token (the text layer split or dropped it)
    ends where the print follows: past TAIL_OVER words with a letter, keep the last 2*`k`
    such words (an opening quotation mark is kept with them)."""
    words = [m.span() for m in re.finditer(r"\S+", s[lo:hi])]
    alpha = [bool(re.search(r"[^\W\d_]", s[lo + a:lo + b])) for a, b in words]
    if sum(alpha) <= TAIL_OVER:
        return s, "no-token"
    c, i = 0, len(words)
    while i > 0 and c < 2 * k:
        i -= 1
        c += alpha[i]
    cut = s[lo + 1:lo + words[i][0]]
    close = {"“": "”", "‘": "’"}.get(s[lo], s[lo])
    lead = s[lo] if s[lo] in "'\"“‘" and s[lo + words[i][0]] != s[lo] and close not in cut else ""
    return s[:lo] + lead + s[lo + words[i][0]:hi] + s[hi:], "cut-tail"


def trim_excerpt(text, token, k=WINDOW_WORDS, over=WINDOW_OVER, quoted_only=False):
    """(new_text, how): how is "cut-quote", "cut-bracket", "cut-context", "cut-window",
    "same", "no-token" or "note" (an unquoted note written into the ledger, left as it is). Idempotent: a cut text is returned unchanged."""
    s = str(text or "")
    if not s.strip() or not str(token or "").strip():
        return s, "same"
    quotes = []
    for m in _QUOTE_RE.finditer(s):
        if _TABLE_QUOTE_PRE_RE.search(s[:m.start()]):
            continue
        lo, hi = m.span(next(g for g in ("q", "q2", "q3", "q4") if m.group(g) is not None))
        spans = _find_token(s, token, lo, hi)
        if spans:
            quotes.append((lo, hi, _window(s, lo, hi, spans, k, over)))
    if quotes:
        out, pos = [], 0
        for lo, hi, w in quotes:
            if w is not None:
                out += [s[pos:lo], s[w[0]:w[1]]]
                pos = hi
        out.append(s[pos:])
        t = "".join(out)
        return (t, "cut-quote") if t != s else (s, "same")
    br = "[" + str(token).strip() + "]"
    i = s.find(br)
    if i >= 0:
        lo = _locator_end(s)
        tl = _TAIL_RE.search(s, lo)
        hi = tl.start() if tl and tl.start() > i + len(br) else len(s)
        if quoted_only and _OURS_RE.search(s[lo:hi]):
            return s, "note"
        w = _window(s, lo, hi, [(i, i + len(br))], k, over)
        return (s, "same") if w is None else (s[:lo] + s[w[0]:w[1]] + s[hi:], "cut-bracket")
    if quoted_only:
        return s, "same"
    m = _CONTEXT_RE.search(s)
    if m:
        spans = _find_token(s, token, m.end(), len(s))
        if not spans:
            return _tail_window(s, m.end(), len(s), k, over)
        w = _window(s, m.end(), len(s), spans, k, over)
        return (s, "same") if w is None else (s[:m.end()] + s[w[0]:w[1]], "cut-context")
    lo = _locator_end(s)
    tl = _TAIL_RE.search(s, lo)
    hi = tl.start() if tl else len(s)
    if sum(bool(re.search(r"[^\W\d_]", x)) for x in s[lo:hi].split()) <= over:
        return s, "same"
    if _OURS_RE.search(s[lo:hi]):
        return s, "note"
    spans = _find_token(s, token, lo, hi)
    if not spans:
        return _tail_window(s, lo, hi, k, over)
    w = _window(s, lo, hi, spans, k, over)
    return (s, "same") if w is None else (s[:lo] + s[w[0]:w[1]] + s[hi:], "cut-window")


def is_prose_element(element):
    return bool(_PROSE_ELEMENT_RE.search(str(element or "").strip()))


def trim_row(table, row, k=WINDOW_WORDS):
    """(field, new, how) for an appearances row's `detail` (running-text elements in full,
    other elements in their quotations only) or a values row's `label` (quotations and a
    bracketed token only)."""
    if table == "appearances":
        new, how = trim_excerpt(row.get("detail"), row.get("published"), k,
                                quoted_only=not is_prose_element(row.get("element")))
        return "detail", new, how
    if table == "values":
        new, how = trim_excerpt(row.get("label"), row.get("printed"), k, quoted_only=True)
        return "label", new, how
    return None, None, "skip"


def trim_tables(tables, log, k=WINDOW_WORDS):
    """Cut the excerpts of every `detail` and `label` to the window; returns the count
    changed and logs one line per field touched."""
    n = {}
    for name in ("values", "appearances"):
        for row in tables.get(name, []):
            if not isinstance(row, dict):
                continue
            field, new, how = trim_row(name, row, k)
            if field and how.startswith("cut") and new != row.get(field):
                row[field] = new
                n[field] = n.get(field, 0) + 1
    for field, c in sorted(n.items()):
        log("cut %d %s excerpt(s) to the token and %d words each side" % (c, field, k))
    return sum(n.values())


def infra_scan(obj, where, problems):
    if isinstance(obj, str):
        m = INFRA_RE.search(obj)
        if m:
            problems.append("infra string %r in %s" % (m.group(0), where))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            infra_scan(v, where + "." + str(k), problems)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            infra_scan(v, "%s[%d]" % (where, i), problems)


def load_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return None


# ------------------------------------------------------------- fragment merge

def apply_fragment(tables, frag, name, log, problems=None):
    """Merge one fragment: rename_values, then drop, then upsert rows by id. A row
    carrying a field outside its table, a vocabulary cell holding a token outside the
    layout, a free-text cell opening with the marker form, or a values row with no
    status is named in `problems` (the build refuses when any is named)."""
    problems = [] if problems is None else problems
    if not isinstance(frag, dict):
        log("%s: not a JSON object -> skipped" % name)
        return
    ren = frag.get("rename_values") or {}
    if ren:
        for row in tables["values"]:
            if row["value_id"] in ren:
                row["value_id"] = ren[row["value_id"]]
        for t in ("appearances", "alternatives"):
            for row in tables[t]:
                if row.get("value_id") in ren:
                    row["value_id"] = ren[row["value_id"]]
    drop = frag.get("drop") or {}
    for t, ids in drop.items():
        if t in tables:
            tables[t] = [r for r in tables[t] if r[TABLE_KEYS[t]] not in set(ids)]
    for t in ("values", "appearances", "alternatives"):
        for row in frag.get(t, []) or []:
            if not isinstance(row, dict):
                problems.append("%s: a %s row that is not an object" % (name, t[:-1]))
                continue
            # a key outside the row's table is an unknown field (the README's alternatives table has its
            # own `note` field, TABLE_FIELDS["alternatives"]; the values table has none); a vocabulary
            # cell holds a token of the layout (the open `reproduced_se_method` list stands under its
            # shape rule, the validator's S16); a free-text cell never opens with the marker form
            unknown = [k for k in row if k not in TABLE_FIELDS[t]]
            if unknown:
                problems.append("%s: %s row %r carries unknown field(s) %s"
                                % (name, t[:-1], row.get(TABLE_KEYS[t]), ", ".join(unknown)))
            for k, val in row.items():
                if not isinstance(val, str) or not val:
                    continue
                if k in VOCABULARY_FIELDS:
                    if k not in OPEN_LIST_FIELDS and not layout_token(val):
                        problems.append("%s: %s row %r field %s carries %r: not a token of the ledger layout (%s)"
                                        % (name, t[:-1], row.get(TABLE_KEYS[t]), k, val, VOCABULARY["source"]))
                else:
                    m = MARKER_HEAD_RE.match(val)
                    if m:
                        problems.append("%s: %s row %r field %s opens with the marker form %r: a status written "
                                        "as text (the row's `status` is the record)"
                                        % (name, t[:-1], row.get(TABLE_KEYS[t]), k, m.group(1) + ":"))
            if t == "values":
                if "status" not in row:
                    problems.append("%s: values row %r carries no status (a status is a finding; the writer "
                                    "fills none)" % (name, row.get("value_id")))
                row = OrderedDict((k, row[k] if k in row else VALUE_DEFAULTS.get(k))
                                  for k in TABLE_FIELDS[t])
            else:
                row = OrderedDict((k, row.get(k)) for k in TABLE_FIELDS[t])
            existing = {r[TABLE_KEYS[t]]: i for i, r in enumerate(tables[t])}
            if row[TABLE_KEYS[t]] in existing:
                tables[t][existing[row[TABLE_KEYS[t]]]] = row
                log("%s replaced %s %r" % (name, t[:-1], row[TABLE_KEYS[t]]))
            else:
                tables[t].append(row)


# ------------------------------------------------------------------- ordering

def page_key(page):
    """Document-order sort key for printed page labels (1873, A3, S12, iv...)."""
    p = str(page)
    m = re.match(r"^([A-Za-z]*)(\d+)$", p)
    if m:
        return (0 if not m.group(1) else 1, m.group(1).upper(), int(m.group(2)))
    return (2, p, 0)


def appearance_order(row):
    return (DOCS.index(row["doc"]) if row["doc"] in DOCS else 99,
            SECTIONS.index(row["section"]) if row["section"] in SECTIONS else 99,
            page_key(row["page"]),
            row["seq"] if isinstance(row["seq"], int) else 10 ** 9)


def canonicalize(tables):
    """Sort the three tables into the defined order and fill an empty `printed` from the
    value's earliest appearance (the README: the printed token at the value's first
    appearance; the appearance's `published` is that string as extracted, and a `printed`
    given with the sign or decimal point read differently is kept as given)."""
    tables["appearances"].sort(key=appearance_order)
    first_app = {}
    for i, a in enumerate(tables["appearances"]):
        first_app.setdefault(a["value_id"], i)
    for v in tables["values"]:
        if v.get("printed") in (None, "") and v["value_id"] in first_app:
            v["printed"] = tables["appearances"][first_app[v["value_id"]]].get("published")
    tables["values"].sort(key=lambda v: (first_app.get(v["value_id"], 10 ** 9),
                                         v["value_id"]))
    tables["alternatives"].sort(key=lambda a: (a["value_id"],
                                               EXERCISES.index(a["exercise"])
                                               if a["exercise"] in EXERCISES else 99,
                                               a["alternative_id"]))


# --------------------------------------------------------------------- driver

def table_counts(ledger):
    """(values, appearances, alternatives) row counts of a loaded ledger object;
    None when the object is not a ledger (unparsable, or not a JSON object)."""
    if not isinstance(ledger, dict):
        return None
    return tuple(len(ledger[t]) if isinstance(ledger.get(t), list) else 0
                 for t in ("values", "appearances", "alternatives"))


def shown_path(path, case_dir):
    """A path inside the case folder relative to it; any other path as given."""
    rel = os.path.relpath(path, case_dir)
    return path if rel.startswith("..") else rel


def build_case(case_dir, sources_dir, dry, quiet, notice=DEFAULT_NOTICE):
    # notice: the text of the ledger's top-level `notice` (a string; DEFAULT_NOTICE, empty, when not given)
    if not isinstance(notice, str):
        raise TypeError("notice must be a string, not %s" % type(notice).__name__)
    case_dir = os.path.abspath(case_dir)
    doi_safe = os.path.basename(case_dir.rstrip("/"))
    msgs = []
    log = (lambda m: msgs.append(m))

    tables = {"values": [], "appearances": [], "alternatives": []}
    problems = []

    src = sources_dir or os.path.join(case_dir, "work", "ledger_sources")
    out = os.path.join(case_dir, "ledger", "ledger.json")
    frags = sorted(glob.glob(os.path.join(src, "*.json")))
    if not frags:
        # an empty assembly never replaces a populated ledger (nor one that cannot be
        # read): refuse, write nothing, and let main() exit non-zero
        if os.path.exists(out):
            held = table_counts(load_json(out))
            if held is None or any(held):
                print("REFUSED %s: refusing to replace %s %s (%s) with an empty assembly "
                      "from %s: no source fragments found; nothing written"
                      % (doi_safe, "a populated" if held else "an unreadable",
                         os.path.relpath(out, case_dir),
                         "%d values, %d appearances, %d alternatives" % held if held
                         else "not a ledger object", shown_path(src, case_dir)),
                      file=sys.stderr)
                return False
        log("no source fragments in %s -> empty ledger" % os.path.basename(src))
    for path in frags:
        name = os.path.basename(path)
        frag = load_json(path)
        if frag is None:
            print("REFUSED %s: unparsable fragment %s" % (doi_safe, name),
                  file=sys.stderr)
            return False
        log("fragment: " + name)
        apply_fragment(tables, frag, name, log, problems)

    canonicalize(tables)
    trim_tables(tables, log)

    infra_scan(tables, doi_safe, problems)
    if problems:
        for p in problems:
            print("REFUSED %s: %s" % (doi_safe, p), file=sys.stderr)
        return False

    ledger = OrderedDict([("notice", notice),
                          ("values", tables["values"]),
                          ("appearances", tables["appearances"]),
                          ("alternatives", tables["alternatives"])])
    if not dry:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w") as f:
            json.dump(ledger, f, indent=1, ensure_ascii=False)
            f.write("\n")
    if not quiet:
        print("%s: values=%d appearances=%d alternatives=%d%s" %
              (doi_safe, len(tables["values"]), len(tables["appearances"]),
               len(tables["alternatives"]), " (dry)" if dry else ""))
        for m in msgs:
            print("  - " + m)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("case_dirs", nargs="+")
    ap.add_argument("--sources-dir", default=None,
                    help="fragment directory (default: <case>/work/ledger_sources)")
    ap.add_argument("--notice", default=DEFAULT_NOTICE, metavar="TEXT",
                    help="the text of each ledger's top-level `notice`: the record's licence statement as its "
                         "publisher words it (default: empty, no licence stated)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("-q", "--quiet", action="store_true")
    args = ap.parse_args()
    ok = True
    for cd in args.case_dirs:
        ok = build_case(cd, args.sources_dir, args.dry_run, args.quiet, notice=args.notice) and ok
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
