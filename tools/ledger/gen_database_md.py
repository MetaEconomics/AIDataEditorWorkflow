#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""gen_database_md.py -- derive <case>/card/database.md from the ledger. This
generator writes card/database.md, whose every cell outside the six
source/archive rows is filled from ledger/ledger.json alone (WORKFLOW.md 7.2:
every value is derived from the ledger, never the other way), in the direction
of the inference chain 7.2 states:

  rule: every cell of card/database.md outside the six source/archive rows
        (manuscript_source .. erratum_link: case metadata the ledger does not
        carry, read from a findings.md statement) is derived from
        ledger/ledger.json; a cell the ledger does not derive is blank
        (rendered as an em dash), never filled from card/findings.md.

So database.md is a pure function of ledger.json; card/findings.md explains the
record and is read only as the cross-check (a deliberately marked statement of a
field is compared with the derivation and a disagreement is reported in the
sidecar, and by the validator's S21; the six source/archive rows excepted). This
script is that function. It never reads an existing card/database.md.
Deterministic; stdlib only.

The ledger it reads is laid out as the `## Ledger layout` section of the README of the
companion repository MetaEconomics/AIDataEditorDatabase
(https://github.com/MetaEconomics/AIDataEditorDatabase) states (the vocabulary of record, carried in VOCABULARY below with the additions of
this workflow's own that WORKFLOW.md 7.0 names): the top-level
`notice` string, then three tables
(`values`, `appearances`, `alternatives`), a values row's state in its `status`
(REPRODUCED / DIFFERS / NOT-REPRODUCIBLE / NONRUNNABLE:<label> / IN-PROGRESS), the
leg a REPRODUCED value met in `comparison_leg`, the reason a DIFFERS value records
in `vs_print_reason`. Every selection below reads the status, never a free-text
marker: one reading (row_class / null_row_class) for derive(), the 7.1 Summary and
the validator's C1 / C2 / S21, so no two surfaces disagree on a ledger.

Derivation rules (the field table of WORKFLOW.md 7.2 and the README's ledger layout;
cites by row name -- `tolerance`, `logged`, `earliest_logdifference`):
  ledger-derived (calculated fields = selections over ledger rows, the
  selection rule of WORKFLOW.md 7.2):
    earliest_nonrunnable        earliest appearance (order doc, section, page,
                                seq) STATING the value's own quantity
                                (states_a_number, the stated-number rule: a print the reader parses
                                or refuses by class, a hedged or unit-bearing
                                number, a pair or an interval, number words and
                                nothing else once a leading hedge or sign and a
                                trailing unit, percent or marker are stripped --
                                WORKFLOW.md 7.2: the three earliest_* selections
                                run over numeric anchors only; a caption, a
                                qualitative claim and a sentence or title in
                                which a number counts something else anchor
                                nothing) of a value in the card's non-runnability
                                class: status NONRUNNABLE:<label> (reproduced
                                null) with a package-fact label
                                (PACKAGE-DATA-ABSENT, PACKAGE-CODE-ABSENT) on a
                                row the package declares runnable. A
                                project-limit row (SOFTWARE-UNAVAILABLE:<name>,
                                COMPUTE-TOO-HIGH) never sets the anchor (reported
                                in findings.md, counted untested; so is a
                                NOT-REPRODUCIBLE row under OUT-OF-SCOPE or
                                NEEDS-ORIGINAL-SOFTWARE the package does not
                                declare not runnable); a documented
                                restriction (declares_runnable = no) is no
                                member. `none` when the ledger has appearances
                                and no such anchor (the values whose appearances
                                state no number named in the sidecar)
    earliest_logdifference      WORKFLOW.md 7.2 row `earliest_logdifference`: the run-difference
                                selection over the `logged` column -- earliest
                                appearance of a values row with log_checkable=yes
                                whose `logged` string (the package log's own
                                printed string), read as one number in the engine's
                                own float format (parse_logged), does not render the
                                printed `published` at its printed precision. The
                                exemption is MECHANICAL: a log that renders the print
                                under one of the fixed family -- scale x1, x100 or
                                /100; either sign; rounding or truncation at the
                                printed digits -- does not differ, with no marker
                                required and no status read; the matched rendering per
                                exempted row is reported in the sidecar
                                (`log_renderings`), never in the ledger
                                (log_renders_print). NO tolerance fence. Decides
                                nothing: a logged string that is not one plain
                                number, a print that is not one, and a suspect row --
                                a logged string equal to the row's own reproduced
                                value, that value not a whole number, with no
                                shipped artefact named in its label or
                                `original_script` (log_suspect). `none`
                                when the ledger has appearances and no such row;
                                blank only while no appearance exists to compare. A
                                statement about the archive, never about the port's run:
                                `logged` never substitutes for `reproduced`
    earliest_rundifference      earliest appearance STATING a number (states_a_number;
                                WORKFLOW.md 7.2: numeric anchors only -- the anchor's
                                own cells are the companions, its print VERBATIM) of a
                                value whose status is DIFFERS: the port value meets no
                                leg of the comparison rule and `vs_print_reason`
                                records why (the README's DIFFERS cell). A REPRODUCED
                                value is never a member, whatever its digits: it met
                                the leg named in `comparison_leg` (half-unit,
                                port-mc-3se, relative-0.1pct, printed-truncation,
                                prose-approx, bound, qualitative, or the recorded-status
                                it carries from the article's own verification run);
                                whether the named leg holds against the print is the
                                validator's check (leg_holds), never a second verdict
                                here. A DIFFERS value whose every print states no
                                number (a qualitative claim) is a member of the 7.1
                                tally that anchors nothing (the sidecar names it);
                                `none` when the ledger has appearances and no such
                                anchor
    reproduction_status         the README's domain, read from the appearance-named
                                values rows (the values an appearance in abstract,
                                introduction, body or appendix names: this workflow's
                                reading of the README's scope, every code-supported
                                finding stated anywhere in the published article or
                                its published online appendix; repstatus_class, one reading
                                per row): `complete` when
                                every value is recomputed (REPRODUCED or DIFFERS) except
                                for package-documented exclusions (a row whose own
                                `declares_runnable` is `no`), a NOT-A-CALCULATION row
                                counting for nothing; `package-gated` when every value
                                is recomputed except for package-undocumented exclusions
                                as well (NONRUNNABLE:PACKAGE-DATA-ABSENT,
                                NONRUNNABLE:PACKAGE-CODE-ABSENT or NOT-REPRODUCIBLE with
                                NO-PRODUCING-CODE on a row the package
                                declares runnable); `incomplete` (the residual) when any row is
                                open: IN-PROGRESS, NONRUNNABLE:<label> under a limit of
                                this project, OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE, each on a
                                row the package does not declare not runnable (under
                                `declares_runnable` no the declaration governs, whatever
                                the status: a package-documented exclusion), a status
                                outside the README or one that contradicts its row, a
                                value with no values row; and `incomplete`, never
                                `complete`, when no
                                appearance names any value (an empty domain recomputes
                                nothing; the note names it) (the block in derive()
                                states the rule in full)
    extension_found             `yes` wherever the ledger holds an `extension` row of
                                `alternatives`, `no` otherwise
    extension_type              the nature the registered extension's row names in its
                                `variant` (`extension_type:uncertainty` / `:sensitivity` /
                                `:substantive`); where several extensions are registered,
                                the row whose value appears earliest in the article, typed
                                or not: blank with a note where that earliest row names no
                                nature, whatever a later row names
    declares_runnable           the README's card row (whether the package documentation
                                declares the package sufficient to reproduce at least some
                                of the computations; WORKFLOW.md phase 1 item 4: a
                                declaration gating only some computations leaves the
                                package-level field yes, the gated values carrying no in
                                their own rows): `yes` where any values row carries
                                declares_runnable yes (an empty cell the README's
                                otherwise), `no` where every values row carries no, blank
                                where the ledger has no values rows
    earliest_rundifference_published_full
                                the full-precision counterpart of the anchor's print from
                                the authors' own shipped artefact (WORKFLOW.md 7.2): the
                                anchoring DIFFERS row's `logged` string read as one number
                                (parse_logged) on a row with log_checkable = yes that is no
                                suspect row (log_suspect); blank where the row carries none
    *_eligible                  a judgement of this audit (WORKFLOW.md 5b step
                                1, which 7.2 points to; the 7.2 rows: "we
                                can reproduce a reported value / a point
                                estimate" -- improvement_ and
                                precision_eligible say the first, dropobs_ and
                                multistart_eligible the second), never a
                                record of whether the exercise ran: yes where
                                the ledger holds rows of that exercise
                                (improvement: any of reimplementation,
                                reformulation, multistart, precision) over a
                                value with a PRINTED REPRODUCING base --
                                printed_base: reproducing_base (a REPRODUCED
                                status with a non-null port value, the
                                recorded-status leg included) AND an appearance
                                that states a number and is no audit description
                                of a figure element (printed_appearance) AND a
                                reproduced value that is a number, not a range (a
                                range fills no _published_full) -- the one
                                predicate the champion selection reads, "reported"
                                read as printed as a number; rows over a
                                reproducing base that has no appearance stating a
                                number are a record, named in the note with
                                their value ids, not evidence, and rows over a value
                                that is no reproducing base -- a null port value,
                                or a DIFFERS value -- are a reconstruction's
                                numbers, not evidence either; `no` where no row
                                forces (the 7.2 rows: no otherwise), the basis
                                naming the rows; a findings statement of the call
                                (statements_of_record / record_of_statements) fills
                                nothing and is noted where it differs; a `no` cell
                                over rows of the exercise names them in the note
                                (nothing is dropped)
    largest_{dropobs,multistart,precision}_change
                                max |value - reproduced| / |reproduced| over the
                                exercise's alternatives whose value is a
                                reproducing base AND has a PRINTED appearance
                                (states_a_number and no audit_description; WORKFLOW.md
                                7.2 rows `largest_<exercise>_change` and
                                `_published_rounded`: a value the article nowhere
                                states as a number is no champion); blank when the
                                exercise is eligible and no candidate is printed,
                                the unprinted rows named in the notes and the
                                sidecar (`unprinted_candidates`); Inf when
                                reproduced is zero and value is not; 0 when identical
    largest_{reimplementation,reformulation}_gain / _baseline
                                max baseline_seconds/seconds over the class's
                                timed rows whose value is a reproducing base, and
                                the baseline_seconds of that maximiser (at or below
                                1 the gain books the WORKFLOW.md 7.2 sentinel 1, the
                                baseline still the runtime); 1 / blank when
                                improvement_eligible=yes and the class has no such
                                timed row; blank / blank when not improvement-eligible
    *_published_rounded         the `published` string, VERBATIM, of the reporting
                                appearance (for earliest_rundifference the selected
                                appearance, for the largest_* prefixes the selected
                                value's earliest PRINTED appearance)
    *_published_inferential     that appearance's inferential rows rendered as
                                "STAT=printed; STAT=printed"; blank when []
    {largest_*}_published_full  the selected value's `reproduced`
    *_alternative_full          the selected alternative's `value`; for the
                                run-difference, the reproduced value itself
  findings-derived (the six source/archive rows WORKFLOW.md 7.2 exempts; no
  ledger field carries them):
    manuscript_source, appendix_source, archive_doi, archive_location,
    archive_status, erratum_link: explicit statements in
    findings.md of the forms `- **field**: value`, `| field | value |`,
    `field: value`, `field = value` (the field name may be back-quoted or bold); for
    enumerated fields the value must begin with a WORKFLOW.md 7.2 token.
  Every other cell is the ledger's: a findings statement of it is read as the
  cross-check only, a disagreement reported in the sidecar, and it fills no cell.
  A cell the ledger does not derive is emitted blank (rendered as an em dash) and
  listed in the sidecar report with the reason.

The 7.1 Summary (the coverage statement over distinct reported values --
verified / failed / blocked / untested, the four summing to the total -- and the
discrepancy tally by class with its earliest locations) is derived here too, from
the same per-value status derive() reads: verified = REPRODUCED (of which the
values on the port-mc-3se leg or with a range-valued reproduction, and the values
on the recorded-status leg -- not verified at printed precision by the database-wide
comparison -- each disclosed in a bracket), failed = DIFFERS, blocked =
NOT-REPRODUCIBLE and NONRUNNABLE:<label> under a package-fact label (the card's
non-runnability class a subcategory; a NONRUNNABLE row under a limit of this project, an
OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE row or an IN-PROGRESS row only under declares_runnable no, the
package's own declaration governing), untested = IN-PROGRESS, NONRUNNABLE:<label> under a limit of this project
(SOFTWARE-UNAVAILABLE:<name>, COMPUTE-TOO-HIGH) and NOT-REPRODUCIBLE under OUT-OF-SCOPE or
NEEDS-ORIGINAL-SOFTWARE, each on a row the package does not declare not runnable (open, as
reproduction_status holds it).
derive_summary(ledger) -> the counts and earliest
locations; render_summary(counts) -> the two-paragraph block the findings card
carries (no heading). A value with no printed appearance is outside the coverage
count and is reported beside it. A status that contradicts its row (REPRODUCED or
DIFFERS beside a null port value; NONRUNNABLE, NOT-REPRODUCIBLE or IN-PROGRESS
beside one; a status outside the README) is counted untested and named in the
notes; the validator refuses such a ledger.

Usage:
  gen_database_md.py CASE_DIR [CASE_DIR ...] [--write] [--sidecar-dir DIR]
                     [--stdout] [--summary] [--summary-nodetail]
                     [--cases-root DIR --all]
Without --write nothing under the case folder is touched; --stdout prints the
rendered table(s); --sidecar-dir writes <case>.json per case; --summary prints
the 7.1 Summary block derived from <case>/ledger/ledger.json (--summary-nodetail:
the earliest locations without the appearance detail string).

This file is the generator of record (the Database README defines the layout),
read by tools/ledger/ledger_validate.py S20-S22 as the one oracle for what
card/database.md must contain: the derivation (derive, findings_statements,
clean_statement) is the chain function's text, with its fixtures beside it;
render() emits the table only (WORKFLOW.md 7.2: ONE two-column table, no heading;
the article's identifying link lives in the case README.md). --all requires --cases-root.

The sub-1 gain clamp: in derive(), when the best baseline_seconds/seconds ratio over an
exercise's timed rows is below one, largest_{reimplementation,reformulation}_gain
books the WORKFLOW.md 7.2 sentinel 1 ("One if no qualifying speedup was found"); a
ratio of exactly one is no qualifying speedup either, so the clamp reads best <= 1.
The _baseline cell never books the sentinel: it books the baseline_seconds of the
selected row whatever its ratio, and is blank where the exercise has no timed row
over a reproducing base ("`--` where no timed attempt exists").
"""

import argparse
import decimal
import fnmatch
import json
import math
import os
import re
import sys
import unicodedata

# Output contract (WORKFLOW.md 7.2; its one-table rule, the card "consists only of a
# table of fields"): the rendered card is the two-column table and nothing else
# -- no provenance comment, no H1, no trailing prose. The article's identifying
# link lives in the case README.md, never in this file.

# WORKFLOW.md 7.2 field-table rows in their order.
DB_COLUMNS = [
    "manuscript_source", "appendix_source", "archive_doi", "archive_location",
    "archive_status", "erratum_link", "declares_runnable",
    "earliest_nonrunnable", "earliest_logdifference", "earliest_rundifference",
    "reproduction_status",
    "dropobs_eligible", "largest_dropobs_change",
    "improvement_eligible", "largest_reimplementation_gain",
    "largest_reformulation_gain", "largest_reimplementation_baseline",
    "largest_reformulation_baseline",
    "multistart_eligible", "largest_multistart_change",
    "precision_eligible", "largest_precision_change",
    "earliest_rundifference_published_rounded",
    "largest_dropobs_published_rounded",
    "largest_multistart_published_rounded",
    "largest_precision_published_rounded",
    "earliest_rundifference_published_inferential",
    "largest_dropobs_published_inferential",
    "largest_multistart_published_inferential",
    "largest_precision_published_inferential",
    "earliest_rundifference_published_full",
    "largest_dropobs_published_full",
    "largest_multistart_published_full",
    "largest_precision_published_full",
    "earliest_rundifference_alternative_full",
    "largest_dropobs_alternative_full",
    "largest_multistart_alternative_full",
    "largest_precision_alternative_full",
    "extension_found", "extension_type",
]

ENUMS = {
    "manuscript_source": ["none", "published", "draft"],
    "appendix_source": ["none", "published", "draft", "NA"],
    "archive_status": ["not downloaded", "downloaded", "defective"],
    "declares_runnable": ["yes", "no"],
    "earliest_nonrunnable": ["abstract", "introduction", "body", "appendix", "none"],
    "earliest_logdifference": ["abstract", "introduction", "body", "appendix", "none"],
    "earliest_rundifference": ["abstract", "introduction", "body", "appendix", "none"],
    "reproduction_status": ["complete", "package-gated", "incomplete"],
    "dropobs_eligible": ["yes", "no"],
    "improvement_eligible": ["yes", "no"],
    "multistart_eligible": ["yes", "no"],
    "precision_eligible": ["yes", "no"],
    "extension_found": ["yes", "no"],
    "extension_type": ["uncertainty", "sensitivity", "substantive"],
}
LINK_FIELDS = ["archive_doi", "archive_location", "erratum_link"]
# clean_statement's token tail (the separator rule), a DENY
# list: a WORKFLOW.md 7.2 token of an ENUMS field stands unless a letter or a decimal digit follows it
# directly (after optional whitespace) -- "no adjudication", "no1", "body text", a word joined
# to the token: a prose continuation, which states nothing -- the marker run aside: a closing
# marker run (`no`, **no**, "`yes` stands") ends the value, and a marker run followed by a word
# ("no_adjudication", "no*whatever") is a word. Every other glyph after the token (a dash of
# any kind with or without spaces, a slash, a bar, a semicolon, a colon, a comma, a period, a
# bracket, a quote, a footnote sign -- a superscript digit is a footnote sign, not a digit --
# a percent sign, a tilde, ...) is a separator, and so is the end. A token repeated across
# separators ("published / published", "no / no / no") states the token once.
ENUM_MARKER_RUN_RE = re.compile(r"^[`*_]+")


def enum_token_tail_ok(tail):
    """True when the text after an ENUMS token lets the token stand (the deny
    list above): a closing marker run ends the value unless a word follows the
    run; otherwise, after optional whitespace, the token stands unless a letter
    or a decimal digit follows (str.isalpha / str.isdecimal: a superscript
    digit, a footnote sign, is neither)."""
    m = ENUM_MARKER_RUN_RE.match(tail)
    if m:
        tail = tail[m.end():]
    else:
        tail = tail.lstrip()
    head = tail[:1]
    return not (head.isalpha() or head.isdecimal())
FLOAT_FIELDS = ["earliest_rundifference_published_full"]
# the six source/archive rows WORKFLOW.md 7.2 exempts from the chain (case metadata the ledger
# does not carry): the only cells read from a findings.md statement; every other cell is the
# ledger's or blank
FINDINGS_ONLY = ["manuscript_source", "appendix_source", "archive_doi",
                 "archive_location", "archive_status", "erratum_link"]

DOCS = ["article", "appendix"]
SECTIONS = ["abstract", "introduction", "body", "appendix"]
IMPROVEMENT_EXERCISES = ("reimplementation", "reformulation", "multistart",
                         "precision")
BLANK_TOKENS = ("", "—", "-", "--", "none", "none found", "n/a", "na", "null",
                "not found", "not populated", "unpopulated", "blank")


# ---------------------------------------------------------------- helpers
def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def is_range(x):
    return (isinstance(x, dict) and set(x.keys()) == {"min", "max"}
            and is_num(x["min"]) and is_num(x["max"]))


def page_key(page):
    p = str(page)
    m = re.match(r"^([A-Za-z]*)(\d+)$", p)
    if m:
        return (0 if not m.group(1) else 1, m.group(1).upper(), int(m.group(2)))
    return (2, p, 0)


def appearance_order(row):
    try:
        return (DOCS.index(row["doc"]), SECTIONS.index(row["section"]),
                page_key(row["page"]), int(row["seq"]))
    except (ValueError, KeyError, TypeError):
        return (99, 99, (9, "", 0), 10 ** 9)


# A printed cell is one plain number: an optional wrapper (parentheses, braces,
# brackets), sign (hyphen or the unicode minus) and currency mark, then digits
# with optional thousands separators and a decimal fraction -- or a leading-dot
# fraction (.228, -.030, (.17)), the number printed to that many decimals
# (the README's `published` row: "the value exactly as printed"; WORKFLOW.md 4.3:
# digit-for-digit at print precision), or plain scientific notation (an
# exponent of one or two digits after the mantissa, its sign a hyphen, a plus
# or the minus glyph: -2.26E-05, 1e5, 1.45e−04; the printed precision is the
# place of the last mantissa digit; a longer exponent is refused) -- then an optional percent sign and any
# significance marks (PRINT_MARKS: the ASCII, U+2217, U+204E and U+066D asterisks,
# the dagger, the double dagger, the section mark), inside or outside the closing wrapper:
# WORKFLOW.md 7.2's `_published_rounded` row transcribes the cell "verbatim,
# significance stars included", so the marks are part of the printed STRING
# and never of the number (.24*** is 0.24 at two decimals and compares). A
# middle dot (MIDDLE_DOTS: U+00B7 MIDDLE DOT, U+22C5 DOT OPERATOR, U+2219
# BULLET OPERATOR -- the three encodings text extraction gives the one raised
# dot a journal typesets as its decimal mark or its thousands separator; each
# reads the same) is read by the printed shape alone before the pattern
# (_middle_dot_form: two or more are thousands separators when the
# groups are a thousands shape, 1-3 leading digits then groups of three, else
# malformed and refused; one is the decimal point unless a non-zero integer
# part is followed by exactly three digits, which is ambiguous and refused with
# its class stated -- the cell stays not compared until the ledger transcribes
# the print in the article's convention). A footnote LETTER glued to the number
# (0.123a, 0.12***a) is ambiguous with a unit or a symbol and is refused with
# its class stated (FOOTNOTE_LETTER_RE); a claim in words is
# not a plain number here and compares nothing (a member only under a DIFFERS
# note). published_class names the class of any printed string. The validator
# carries the pattern, the marks, the dots and the three readers byte for byte
# (tools/ledger/selftest.py asserts it), so S12 and C2 read one grammar.
PRINT_MARKS = "*∗⁎٭†‡§"
MIDDLE_DOTS = "·⋅∙"
NUM_RE = re.compile(r"^[({\[]?\s*[-−]?\s*\$?(?:\d[\d,]*(?:\.\d+|\.(?=[eE]))?|\.\d+)(?:[eE][-+−]?\d{1,3})?\s*%?\s*[*∗⁎٭†‡§]*[)}\]]?[*∗⁎٭†‡§]*$")
# a footnote letter: ONE lower-case letter glued to the number (after its marks). A unit: a unit SYMBOL
# after the number -- a letter-run of at most three letters, glued or space-separated (0.01N, 12 m,
# 5km, 10 Hz, 50 bp, 2 pp, 3 kg, 12 USD) -- a quantity with its unit, refused with its own class, never
# read as a footnote to drop; a longer letter-run (percent, years, points) is prose, the words class,
# whose anchoring is states_a_number's question, not this parser's. Scientific notation written
# with a multiplication sign (1.2 · 10^−4, 1.2 × 10^-4, 2.5·10^{−4}, 1.2 · 10⁻⁴, a bare 10⁶; without the
# caret or a superscript the exponent must carry its sign, 1.2 · 10−4, so a decimal whose fraction
# begins with 10 -- 2·1024 -- stays a decimal; an interval of two such numbers, [a · 10^x, b · 10^y],
# with or without a set-membership sign before it, is the same class) is its own refused class: the
# print states mantissa × 10^exponent and the ledger owes the exponent form (1.2e-4; an interval as
# a range of two).
FOOTNOTE_LETTER_RE = re.compile(r"^[({\[]?\s*[-−]?\s*\$?(?:\d[\d,]*(?:\.\d+)?|\.\d+)(?:[eE][-+−]?\d{1,3})?%?[*∗⁎٭†‡§]*[a-z][)}\]]?$")
UNIT_RE = re.compile(r"^[({\[]?\s*[-−]?\s*\$?(?:\d[\d,]*(?:\.\d+)?|\.\d+)(?:[eE][-+−]?\d{1,3})?\s*%?[*∗⁎٭†‡§]*\s*[A-Za-z]{1,3}\s*[)}\]]?$")
# a unit WORD after the number: ONE trailing word of the print-anchor reader's unit vocabulary (the
# named word alternatives of ANCHOR_UNIT_RE: percent, per cent, pct, percentage point(s), pp, p.p.,
# basis point(s), bp(s), log point(s), standard deviation(s); NOT the percent sign, which is
# parse_published's own) -- EXACTLY ONE separator before it, one space or one hyphen
# (not none, not two, no other whitespace), one final period after it, nothing else.
# parse_published does NOT read it (the print stays the words / unit class for every caller);
# parse_published_unit_tail reads it for the comparisons that admit it -- compare_appearances and
# the validator's S12 / C2 -- as its ADMITTED READINGS: the number before the unit word and, for a word
# that carries a scale, the number under that scale (UNIT_WORD_SCALE_DIGITS: the decimal digits the
# scale adds to the printed precision). A bare noun after the number (years, points, dollars) is
# no unit of the number and is not read.
UNIT_WORD_RE = re.compile(r"(?i)(?<![A-Za-z\s-])[ -](?:percentage[ -]points?|basis[ -]points?|standard deviations?|"
                          r"log[ -]points?|per cent|percent|pct|pp|p\.p|bps?)\.?\s*$")
# the scale a unit word carries, by the word's letters: percent / per cent / pct -> the number over
# one hundred (a share and a percentage state one quantity), two digits; percentage point(s) / pp /
# p.p. -> the number over one hundred as well (N percentage points matches N over one hundred in
# common parlance), two digits; basis point(s) / bp(s) -> the number over ten thousand, four digits;
# log point(s) and standard deviation(s) carry no documented scale and read as the number only.
UNIT_WORD_SCALE_DIGITS = {"percent": 2, "pct": 2, "percentagepoint": 2, "percentagepoints": 2, "pp": 2,
                          "basispoint": 4, "basispoints": 4, "bp": 4, "bps": 4}
# one multiplication-dot number: a signed mantissa (a currency mark allowed), the dot or the times sign, 10 and an
# exponent -- a caret form, a signed run, or superscript digits -- or a bare power of ten (10^-4, 10⁶: a caret or
# superscript exponent, never a bare signed run); trailing significance marks and one footnote letter ride along
_MD_EXP = r"(?:\^\s*[({]?\s*[-−+]?\d{1,3}\s*[)}]?|[⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]{1,3})"
_MD_NUM = (r"(?:[-−]?\s*\$?\s*(?:\d[\d,]*(?:\.\d+)?|\.\d+)\s*[·⋅×]\s*10\s*(?:" + _MD_EXP + r"|[-−+]\d{1,3})"
           r"|[-−]?\s*10\s*" + _MD_EXP + r")[*∗⁎٭†‡§]*[a-z]?")
# the class: one such number, or an interval of two (`[a · 10^x, b · 10^y]`, an optional set-membership sign before it)
MULT_DOT_RE = re.compile(r"^(?:∈\s*)?[({\[]?\s*" + _MD_NUM + r"(?:\s*,\s*" + _MD_NUM + r")?\s*[)}\]]?$")


def _middle_dot_form(t):
    """(the printed string with its middle dots resolved, the class or None):
    no middle dot -> (t, None); two or more -> the thousands separators
    ('middle-dot thousands') when the digits are a thousands shape -- one to
    three leading digits, the first not zero, then groups of exactly three --
    else a shape no convention prints ('middle-dot malformed', t kept); one ->
    the decimal point ('middle-dot decimal') unless a non-zero integer part is
    followed by exactly three digits, which the printed shape alone cannot
    decide ('middle-dot ambiguous', t kept)."""
    n = sum(t.count(c) for c in MIDDLE_DOTS)
    if n == 0:
        return t, None
    u = "".join("·" if c in MIDDLE_DOTS else c for c in t)
    if re.search(r"\s·|·\s", u):
        return u, "middle-dot malformed"        # whitespace beside a middle dot: no convention prints it
    if n >= 2:
        body = re.sub(r"^[({\[]?\s*[-−]?\s*\$?|\s*%?\s*[*∗⁎٭†‡§]*[)}\]]?[*∗⁎٭†‡§]*$", "", u)
        if not re.match(r"^[1-9]\d{0,2}(?:·\d{3})+$", body):
            return u, "middle-dot malformed"
        return u.replace("·", ","), "middle-dot thousands"
    head, _, tail = u.partition("·")
    int_digits = re.sub(r"\D", "", head)
    frac = re.match(r"\d*", tail).group(0)
    if int_digits.strip("0") and len(frac) == 3:
        return u, "middle-dot ambiguous"
    return u.replace("·", "."), "middle-dot decimal"


def parse_published(s):
    """(float value, n decimals) for a plain printed number (NUM_RE; a
    leading-dot print such as .228 is 0.228 at three decimals; a significance
    mark after the number is not read; a middle dot is read by shape; plain
    scientific notation is the float at the place of its last mantissa digit,
    the mantissa's decimals minus the exponent: -2.26E-05 at seven decimals,
    1e5 at minus five); None otherwise -- a claim in words, a footnote letter,
    an ambiguous or malformed middle dot (published_class names which)."""
    if not isinstance(s, str):
        return None
    t, cls = _middle_dot_form(s.strip())
    if cls in ("middle-dot ambiguous", "middle-dot malformed") or not NUM_RE.match(t):
        return None
    t = re.sub(r"[(){}\[\]$%,\s*∗⁎٭†‡§]", "", t).replace("−", "-")
    try:
        val = float(t)
    except ValueError:
        return None
    mant, _, exp = re.split(r"([eE])", t, maxsplit=1) if re.search(r"[eE]", t) else (t, "", "")
    if math.isinf(val) or (val == 0 and mant.strip("-+0.")):
        return None     # an exponent beyond the double's range (1e400, 1e-400): no number the ledger books
    dec = len(mant.split(".")[1]) if "." in mant else 0
    if exp:
        dec -= int(exp)
    return val, dec


def _point_shifted(t, k):
    """The digit string of the plain number `t` with its decimal point moved
    `k` places to the left: the number over ten to the k as TEXT, so that
    parse_published takes the scaled reading off the digit string and never
    off a scaled float -- `45` over one hundred is `0.45`, `12` over ten
    thousand is `0.0012`, `150` over one hundred is `1.50`, `7,346.27` gives
    `73.4627`, `-0.5` gives `-0.005`; an exponent print keeps its mantissa and
    lowers its exponent (`1e4` over one hundred is `1e2`), so the place of its
    last digit moves with it. The sign, every printed digit and the trailing
    zeros are carried; a wrapper, a mark, the currency glyph and the grouping
    commas are dropped as parse_published drops them. None when `t` has no such
    shape."""
    u = re.sub(r"[(){}\[\]$%,\s*∗⁎٭†‡§]", "", _middle_dot_form(str(t).strip())[0]).replace("−", "-")
    m = re.match(r"^([-+]?)(\d*)(?:\.(\d*))?([eE][-+]?\d+)?$", u)
    if m is None or k < 1 or not (m.group(2) or m.group(3)):
        return None
    sign, whole, frac, exp = m.group(1), m.group(2), m.group(3) or "", m.group(4)
    if exp:
        return "%s%s%s%s%d" % (sign, whole, "." + frac if frac else "", exp[0], int(exp[1:]) - k)
    whole = whole.rjust(k + 1, "0")
    return "%s%s.%s%s" % (sign, whole[:-k], whole[-k:], frac)


def parse_published_unit_tail(s):
    """The ADMITTED READINGS of the leading number of a printed string that
    is ONE plain number (NUM_RE) followed by ONE unit word of UNIT_WORD_RE and
    nothing else, a list of (float value, n decimals, digit string) triples:
    each reading is the plain number its digit string states, read by
    parse_published, and that string is what the comparison leg is shown.
    The number before the unit word comes first, its digits as printed: `10.1
    log points` reads one reading, 10.1 at one decimal with its digit string.
    For a word that carries a
    scale (UNIT_WORD_SCALE_DIGITS) the number under that scale follows: its
    digit string is the printed one with the decimal point moved left by the
    digits of the scale (_point_shifted: the text is scaled, never the float,
    so a print of seventeen digits keeps its last one and an exponent print
    keeps its place) and its decimals are that string's own, the printed
    decimals plus the digits of the scale. `45 percent` reads 45 at no
    decimals and 0.45 at two -- a share and a percentage state one quantity, so
    a reproduced 0.45 or 0.451 prints as it and 0.46 does not --, `3.2 pp`
    reads 3.2 at one decimal, then 0.032 at three decimals (percentage point(s)
    and p.p. alike) -- and `12 basis points` reads 12 and 0.0012 at four decimals; an exponent
    print keeps its place (`1e4 percent` reads 1e4 at minus four decimals and
    1e2 at minus two). Log
    point(s) and standard deviation(s) carry no documented scale, so the list
    holds the number before the unit word alone: 0.032 against `3.2 log points`
    agrees with nothing. None, the refusal named: `percent sign` (the sign anywhere in the
    string: it is parse_published's, which reads the plain number with the
    sign glued or spaced and nothing after it); `separator` (anything
    but exactly one space or one hyphen between the number and the word: none,
    two, a doubled hyphen, a tab); `comma grouping` (a comma in the number that
    is not the thousands grouping -- one to three leading digits, then groups
    of exactly three, the decimals after them -- so 7,357.642 reads while 45,0
    does not; the plain parser's comma stripping is not inherited); and a string
    parse_published already reads, a bare noun after the number (years, points,
    dollars), a word outside the vocabulary, a hedge or a sign word before the
    number, a range, a second number or any text after the word, an ambiguous or
    malformed middle dot. parse_published itself refuses the unit-word
    print; the comparisons that admit it -- compare_appearances and the
    validator's S12 and C2 -- take each admitted reading through the path a
    plain printed number takes (rounds_to at the decimals of the reading, the
    comparison leg on the reading's digit string
    wherever that path consults them), so the appearance agrees when the
    reproduced value prints as one of its readings and joins the run-difference
    class, booked and noted as a plain print would be, when it prints as none
    of them."""
    if not isinstance(s, str) or "%" in s:                       # refused: percent sign
        return None
    t, cls = _middle_dot_form(s.strip())
    if cls in ("middle-dot ambiguous", "middle-dot malformed") or NUM_RE.match(t):
        return None
    m = UNIT_WORD_RE.search(t)                                    # no match = refused: separator (or no unit word)
    if m is None or m.start() == 0:
        return None
    head = t[:m.start()]
    digits = re.search(r"\d[\d,]*(?:\.\d+)?", head)
    if digits is not None and "," in digits.group(0) \
            and re.match(r"^\d{1,3}(?:,\d{3})*(?:\.\d+)?$", digits.group(0)) is None:
        return None                                               # refused: comma grouping
    pp = parse_published(head)
    if pp is None:
        return None
    readings = [(pp[0], pp[1], head)]                            # the number before the unit word, its digits as printed
    k = UNIT_WORD_SCALE_DIGITS.get(re.sub(r"[^a-z]", "", m.group(0).lower()), 0)
    if k:                                                         # the number under the word's scale: the point moved in the digit string, parsed by parse_published
        shifted = _point_shifted(head, k)
        sp = parse_published(shifted) if shifted is not None else None
        if sp is not None:
            readings.append((sp[0], sp[1], shifted))
    return readings


def published_class(s):
    """The class of a printed string: 'number' (NUM_RE, no mark), 'starred
    number' (a significance mark after the number), 'middle-dot decimal' /
    'middle-dot thousands' (read by shape), 'middle-dot ambiguous',
    'middle-dot malformed', 'multiplication-dot notation', 'footnote letter'
    and 'unit' (refused, the class stated), 'words' (anything else
    that does not parse), '' for a non-string. parse_published is the one
    reader; this names why it refused."""
    if not isinstance(s, str):
        return ""
    if MULT_DOT_RE.match(s.strip()):
        return "multiplication-dot notation"
    t, cls = _middle_dot_form(s.strip())
    if cls in ("middle-dot ambiguous", "middle-dot malformed"):
        return cls
    if NUM_RE.match(t):
        if parse_published(s) is None:
            return "words"      # an exponent beyond the double's range (1e400): parse_published refuses it
        if cls:
            return cls
        return "starred number" if any(c in t for c in PRINT_MARKS) else "number"
    if FOOTNOTE_LETTER_RE.match(t):
        return "footnote letter"
    if UNIT_RE.match(t):
        return "unit"
    return "words"


# ---- the print anchors (WORKFLOW.md 2: an anchor is "a specific number with coordinates",
# the print-side anchors including "in-text numeric claims (\"about 5 percent\")";
# WORKFLOW.md 7.2: all three earliest_* selections run over NUMERIC anchors only, a
# qualitative code-supported claim is checked through a logged predicate, and qualitative
# claims never enter an earliest_* or largest_* selection). The stated-number rule: an appearance anchors an earliest_* cell
# or a largest_* companion iff its print STATES the value's own quantity: in digits -- every
# print the reader parses or refuses by class, and otherwise a print whose remainder is digits
# and nothing else once a leading hedge / sign / direction verb + by, a trailing unit / percent
# / marker / rate word / comparative / parenthetical annotation and a range joiner between two
# numbers are stripped -- or in number words, when that remainder is number words and nothing
# else. A sentence, caption, title or label in which a number or a number word counts
# something else states no number for the value and anchors nothing. Whether the reader parses the print governs the
# COMPARISON alone, never the anchoring, and the anchor's print goes into the
# _published_rounded cell verbatim (7.2's row, restated: the print is copied as printed, and a
# published string the reader cannot parse as a number is kept out of the numeric comparison). The validator carries the
# regexes and states_a_number byte for byte (tools/ledger/selftest.py asserts
# inspect.getsource equality and the same table on both copies) and reads the C1 / C2
# anchors through this copy (_chain_states_a_number).
ANCHOR_HEDGE_RE = re.compile(          # a leading hedge or sign, repeated: "about", "roughly", "minus", "<", "declines by"
    r"(?i)^(?:(?:about|roughly|approximately|approx\.?|nearly|around|almost|circa|ca\.|some|over|under|"
    r"above|below|between|at least|at most|up to|more than|less than|fewer than|greater than|"
    r"just (?:over|under|above|below)|slightly (?:over|under|above|below|more than|less than)|"
    r"minus|negative|plus|positive|exactly|only|"
    r"(?:(?:in|de)creas(?:e|es|ed|ing)|declin(?:e|es|ed|ing)|ris(?:e|es|ing)|rose|risen|fall(?:s|ing)?|fell|fallen|"
    r"drop(?:s|ped|ping)?|reduc(?:e|es|ed|ing)|grow(?:s|n|ing)?|grew|rais(?:e|es|ed|ing)|lower(?:s|ed)?|"
    r"up|down|higher|lower|larger|smaller|more|less)\s+by)\s+|[<>≤≥~≈±]\s*)+")
ANCHOR_STAT_RE = re.compile(r"^[A-Za-z]{1,3}[²2]?\s*[=<>≤≥≈~]\s*")   # a statistic's name and relation: "t=", "p <", "N ="
ANCHOR_UNIT_RE = re.compile(           # a trailing unit, percent or marker, one, with its rate word and a comparative:
    r"(?i)(?<=[^\s-])(?:(?:\s+(?:a|an|of a|of an|of))?[\s-]*(?:%|[*∗⁎٭†‡§]+|\b(?:percentage[ -]points?|basis[ -]points?|"
    r"standard deviations?|log[ -]points?|per cent|percent|pct\.?|pp|p\.p\.|bps?|per\s+[A-Za-z]+(?:\s+[A-Za-z]+)?|[A-Za-z]+(?:-[A-Za-z]+)?|[A-Za-z]{2,}[0-9]+[A-Za-z]*))"
    r"(?:\s+per\s+[A-Za-z]+(?:\s+[A-Za-z]+)?)?)?(?:\s+(?:higher|lower|larger|smaller|more|less|greater|fewer|faster|slower|"
    r"longer|shorter|bigger|wider|narrower))?\s*$")      # "percent", "percentage points per year", "times larger", "***"
ANCHOR_BRACKETS_RE = re.compile(r"^[({\[]\s*(.*?)\s*[)}\]]$")      # the whole print bracketed: "(0.17)", "[0.12, 0.34]"
ANCHOR_ANNOTATION_RE = re.compile(r"^(.*\S)\s*\([^()]*\)\s*$")     # a trailing parenthetical annotation: "(pixel read)"
ANCHOR_JOINER_RE = re.compile(r"(?i)(?<=\d)\s+(?:to|and|or)\s+(?=[-−–+]?[$€£¥]?\.?\d)")   # "50 to 65", "3 and 4"
NUMBER_WORDS_RE = re.compile(          # number words and nothing else: "nine", "one half", "two-thirds", "five hundred"
    r"(?i)^(?:(?:a|an)\s+)?(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|"
    r"fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|"
    r"ninety|hundred|thousand|million|billion|trillion|half|halves|third|thirds|fourth|fourths|quarter|quarters|"
    r"fifth|fifths|sixth|sixths|seventh|sevenths|eighth|eighths|ninth|ninths|tenth|tenths|dozen)"
    r"(?:[\s-]+(?:and\s+|a\s+)?(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|"
    r"fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|"
    r"ninety|hundred|thousand|million|billion|trillion|half|halves|third|thirds|fourth|fourths|quarter|quarters|"
    r"fifth|fifths|sixth|sixths|seventh|sevenths|eighth|eighths|ninth|ninths|tenth|tenths|dozen))*$")
ANCHOR_LETTERS_RE = re.compile(r"[A-Za-z](?![-+−]?\d)|(?<!\d)[A-Za-z]")   # a letter that is not an exponent's e/E between digits
# The label rule (a refinement of the stated-number rule): a print states a number when its digits are
# the value's quantity, which a LABEL before the number does not undo -- a run of at most three
# letter-words ending in "=" or ":" ("slope = 0.000", "posterior mean: 0.0061"), or a bare noun
# phrase of at most three letter-words ("posterior mean 0.0042") -- nor a second number after the
# quantity (", significant at 5%") nor a rate word ("per century"). The label the strip removes is
# the NAME OF A QUANTITY, never an exhibit, panel,
# column, row or year designator with a letter or digit ordinal ("Panel B: 0.42", "Table A: 0.5",
# "Column IV: 0.5", "Year: 2011", "Table 3: 0.5" -- ANCHOR_DESIGNATORS), a month, a date or a
# counting phrase: a date with an appositive is a date, a four-digit year followed by a comma and
# any clause ("2003, the year of the toy reform", "2003, our sample year", "after 1901", "9 Feb, 2007"
# -- ANCHOR_DATE_RE); a sentence around an incidental count states nothing
# whatever clause follows ("we drop 4 outliers, then refit", "averaged across 2,000 plants":
# a pronoun, a conjunction or a preposition is no label word -- ANCHOR_SENTENCE_WORDS -- and a
# count noun after the number, not a unit, unmasks a sentence -- ANCHOR_NAMED_UNIT_RE); a list of
# several printed numbers states several, so it is not the value's quantity and anchors nothing
# ("12, 47, 63, 118, 240, and 305" -- ANCHOR_LIST_RE; a thousands shape spaced after its separators,
# "7, 402, 113", is one number -- ANCHOR_THOUSANDS_RE), and the clause cut never reads a list as its
# first member. An audit description (FIGURE_READING_RE) keeps the plain stated-number reading, its label being
# the figure element and not the value's name.
ANCHOR_MONTHS = (r"january|february|march|april|may|june|july|august|september|october|november|december|"
                 r"jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec")
ANCHOR_DESIGNATORS = (      # a designator names an exhibit, a place in the paper or a period, not a quantity
    r"figures?|figs?|tables?|panels?|columns?|cols?|rows?|sections?|chapters?|equations?|eqs?|appendix|appendices|"
    r"models?|specifications?|specs?|cases?|samples?|footnotes?|notes?|pages?|p|pp|lines?|steps?|iterations?|"
    r"rounds?|waves?|years?|versions?|treatments?|regimes?|scenarios?|types?|groups?|clusters?|quarters?|"
    r"months?|weeks?|days?|dates?|grades?|cohorts?|classes|class|stages?|phases?|periods?|eras?|centuries|century|decades?")
ANCHOR_SENTENCE_WORDS = (   # a function word, a pronoun, a conjunction or a preposition: a sentence, not a label
    r"a|an|the|of|in|at|by|to|for|from|on|with|than|as|is|are|was|were|be|been|being|and|or|nor|but|per|factors?|"
    r"times|about|around|over|under|above|below|between|within|near|only|all|some|any|no|not|out|"
    r"we|i|you|he|she|it|they|one|this|that|these|those|our|their|its|his|her|my|your|us|them|"
    r"when|if|where|while|whereas|which|who|whose|because|since|so|then|thus|hence|also|both|each|every|either|neither|"
    r"after|before|until|till|through|during|across|among|amid|against|along|into|onto|upon|via|versus|vs|towards?|"
    r"post|pre|prior|following|once|now|here|there|how|what|whether|yet|still|again|already|even")
_NOT_A_LABEL = ANCHOR_MONTHS + "|" + ANCHOR_DESIGNATORS + "|" + ANCHOR_SENTENCE_WORDS
# a label ending in "=" or ":": at most three letter-words, the first no sentence word ("When rho =",
# "the mean:" name no quantity) and the run no designator with its ordinal ("Panel B:", "Year:",
# "Column IV:", "Model A:", "Table 3:")
ANCHOR_LABEL_RE = re.compile(r"(?i)^(?!(?:%s)\b)(?!(?:%s)\b(?:\s+[A-Za-z0-9][A-Za-z0-9.()-]{0,3})?\s*[=:])"
                             r"(?:[A-Za-z][A-Za-z'’.-]*\s+){0,2}[A-Za-z][A-Za-z'’.-]*\s*[=:]\s*"
                             % (ANCHOR_SENTENCE_WORDS, ANCHOR_DESIGNATORS))
# a bare noun phrase before the number: a currency code glued to its sign ("NZ$3,150"), or one to three
# letter-words none of which is a month, a designator or a sentence word ("posterior mean 0.0042",
# "Rs 40", "rose 12 percent"; never "we drop 3", "after 1901", "Panel B 0.42")
ANCHOR_NOUN_RE = re.compile(r"(?i)^(?:[A-Za-z]{1,3}(?=[$€£¥]\.?\d)|(?:(?!(?:%s)\b)[A-Za-z][A-Za-z'’-]*\s+){1,3}(?=[-−+<>≤≥~≈±]?\s*[$€£¥]?\.?\d))" % _NOT_A_LABEL)
# a second number after the quantity, cut at its comma or semicolon ("6.2%, significant at 5%" ->
# "6.2%"; "p < 0.000373, toy rank test, n = 7" -> "0.000373"); never when the clause opens with a number (a
# pair, an interval or a list: "(0.3125, 0.4375)", "12, 47, 63") and never after a bare noun phrase
# was stripped (a sentence around a count states nothing whatever clause follows)
ANCHOR_CLAUSE_RE = re.compile(r"^([^,;]*\d[^,;]*?)\s*[,;]\s+(?![-−+]?\s*[$€£¥]?\s*[\[(]?\s*\.?\d)\S.*$")
# a date: a day, a month and a year in either order, a month and a year, a day and a month, a year
# behind a temporal preposition or `the year`, or a four-digit year followed by a comma and ANY
# clause ("2003, the year of the toy reform", "2003, our sample year", "2011, we drop the rest" -- the
# clause whatever it says)
_YEAR = r"(?:1[5-9]\d\d|20\d\d)"
_DAY = r"\d{1,2}(?:st|nd|rd|th)?"
ANCHOR_DATE_RE = re.compile(
    r"(?i)^(?:(?:%(day)s\s+)?(?:%(month)s)\.?,?\s+%(year)s|(?:%(month)s)\.?\s+%(day)s,?(?:\s+%(year)s)?|%(day)s\s+(?:%(month)s)\.?|"
    r"(?:after|before|since|until|till|through|during|from|in|by|as of|post|pre|prior to|the year|year)\s+(?:the\s+year\s+)?%(year)s|"
    r"%(year)s,\s+\S.*)\s*$"
    % {"day": _DAY, "month": ANCHOR_MONTHS, "year": _YEAR})
# a list of several printed numbers (three or more, a comma followed by a space, or a semicolon, between them,
# "and" / "or" before the last): the print states several, none the value's own quantity; a thousands
# shape with a space after each separator ("7, 402, 113": 1-3 digits, then 1-3
# groups of three -- up to a trillion) is one number, not a list; a fifth group makes it a list
# ("12, 47, 63, 118, 240, 305")
_LIST_NUM = r"[-−+]?\s*[$€£¥]?\s*(?:\d[\d,·∙⋅]*(?:\.\d+)?|\.\d+)(?:[eE][-+−]?\d+)?\s*%?[*∗⁎٭†‡§]*"
ANCHOR_LIST_RE = re.compile(r"^%(n)s(?:(?:,\s+(?:and\s+|or\s+)?|;\s*(?:and\s+|or\s+)?|\s+(?:and|or)\s+)%(n)s){2,}\s*$" % {"n": _LIST_NUM})
ANCHOR_THOUSANDS_RE = re.compile(r"^[-−+]?\s*[$€£¥]?\s*[1-9]\d{0,2}(?:,\s+\d{3}){1,3}\s*%?[*∗⁎٭†‡§]*\s*$")
# the units a number may carry after a bare noun phrase was stripped: percent, a marker, a rate, a
# magnitude, a currency or a time word ("rose 12 percent", "reaching 30 billion", "Rs 1.5 per day");
# any other trailing word is a count noun and the string a sentence ("contained 1.5 flaws")
ANCHOR_NAMED_UNIT_RE = re.compile(
    r"(?i)^(?:%|[*∗⁎٭†‡§]+|percentage[ -]points?|basis[ -]points?|standard deviations?|log[ -]points?|per cent|percent|"
    r"pct\.?|pp|p\.p\.|bps?|s\.?d\.?|s\.?e\.?|hundred|thousand|million|billion|trillion|dollars?|euros?|pounds?|cents?|pence|"
    r"yen|rupees?|francs?|years?|months?|weeks?|days?|hours?|minutes?|seconds?|times|fold|per\s+[A-Za-z]+(?:\s+[A-Za-z]+)?)"
    r"(?:\s+per\s+[A-Za-z]+(?:\s+[A-Za-z]+)?)?(?:\s+(?:higher|lower|larger|smaller|more|less|greater|fewer|faster|slower|"
    r"longer|shorter|bigger|wider|narrower))?\s*$")
# an audit description of a figure element: how the audit read the figure, never what the
# article prints -- the tokens of such descriptions (a pixel / vector / raster read, no printed numeral / value /
# digits, not printed, a figure / plot / curve / graph read, a figure anchor / geometry / element /
# count, read graphically, plotted, digitised) and the tokens of the strings the label rule promotes to stated
# numbers (a plotted point, a read at figure precision, an audit read, a render read, a curve
# regenerated deterministically -- "plotted point 0.066 (read at figure precision)", "curve peak
# 0.48 (deterministic regeneration)", "density bar 0.144 (render read)")
FIGURE_READING_RE = re.compile(
    r"pixel(?:\s*/\s*raster)?[ -]read|vector[ -](?:read|decoded)|raster[ -]read|"
    r"no (?:printed )?(?:numerals?|digits?|numeric cells?|value)\b|not printed|"
    r"figure[ -](?:read|anchor|geometry|element|count|line position|precision)|(?:plot|curve|graph|chart|axis)[ -]read|"
    r"read (?:only )?graphically|read (?:off|from) the (?:figure|graph|plot|axis|curve)|\(plotted\)|plotted point|digiti[sz]ed|"
    r"audit[ -]read|render(?:ed)?[ -]read|deterministic regeneration|regenerated (?:curve|figure|plot|panel|series|point)|"
    r"(?:curve|figure|plot|panel|series|point) regenerat(?:ed|ion)",
    re.I)


def audit_description(s):
    """The figure-reading token an appearance's `published` string carries, or None:
    such a string ('trace height 0.28 (vector read; no tick marks or digits printed
    beside it)', 'bar top near 0.41 (pixel read; the axis prints no numeral)', '1.75
    (pixel read)', 'plotted point 0.066 (read at figure precision)', 'curve peak 0.48
    (deterministic regeneration)', 'density bar 0.144 (render read)') describes how the
    audit read a figure element, not what the article prints -- the README's
    `published` is the value exactly as printed or, for a finding not printed as a
    number, the printed claim in words. Whether or not the string also states a number
    (states_a_number: '1.75 (pixel read)' does, under the stated-number rule), the value it belongs to is
    never an exercise champion (derive()'s largest_change) and never fills a largest_*
    companion; the validator names every such row under S25 (one line per case) and
    reads C3 / C5 through this function. One text in both files."""
    if not isinstance(s, str):
        return None
    m = FIGURE_READING_RE.search(s)
    return m.group(0) if m else None


def states_a_number(s):
    """The class of quantity a printed string STATES, or '' when it states none
    (the stated-number rule: a print states a number when it states the value's
    OWN quantity). The rule: strip a leading hedge / sign / direction verb + by
    (about, roughly, minus, negative, <, "declines by", a statistic's name with its
    relation sign), a trailing unit / percent / marker / rate word / comparative /
    parenthetical annotation ("percent", "percentage points per year", "times
    larger", "***", "(pixel read)") and a range joiner between two numbers ("50 to
    65"); the remainder must be number words or digits and nothing else. 'digits'
    -- a print the reader parses or refuses by class (published_class: a plain,
    marked, leading-dot, middle-dot, exponent, footnote-letter or unit print), or
    one whose remainder is digits in any glyph, a pair, an interval or a range with
    no words left around them: "50 percent", "roughly 65 percent", "€21.30",
    "slightly above 3 years", "(0.12, 0.34)", "p < 0.01", "50 to 65 years", "8–12
    percent lower", "declines by about 10 percent", "1.75 (pixel read)"; 'number
    word' -- no digit, and the remainder is number words and nothing else: "nine",
    "one half", "two-thirds", "about minus nine", "sixteen observations", "up to a
    third", "twenty times larger"; '' -- a qualitative claim (a caption, "positive
    and significant", "Yes", a check mark, "n.s.") and any sentence, caption, title
    or label in which a number or a number word counts something else ("in all 4
    runs", "Ninety percent bands drawn as dotted lines",
    "the second-highest share", "Figure 4: Histogram of Toy Scores",
    "March 2004", "curve value 12 (vector read)"), which states no number for the
    value and anchors nothing. The label rule: a label before the
    number -- at most three letter-words ending in "=" or ":" ("slope = 0.000"), or a
    bare noun phrase of at most three letter-words ("posterior mean 0.0042") -- a
    trailing-dot mantissa ("1.E-04", which NUM_RE reads), a second number after the
    quantity ("6.2%, significant at 5%") and a rate word ("1.8 per century") do not
    undo the digits. The label rule's edges: the label the strip removes is
    the name of a quantity, never an exhibit, panel, column or year designator with a
    letter or digit ordinal ("Panel B: 0.42", "Table A: 0.5", "Column IV: 0.5", "Year:
    2011", "Table 3: 0.5" state none), a date with an appositive is a date -- a four-digit
    year followed by a comma and any clause ("2003, the year of the toy reform", "2003, our
    sample year", "2011, we drop the rest"), "after 1901", "9 Feb, 2007" -- a sentence around an incidental
    count states nothing whatever clause follows ("we drop 4 outliers, then refit",
    "averaged across 2,000 plants", "contained 1.5 flaws"), and a list of
    several printed numbers states several, so it is not the value's quantity and
    anchors nothing ("12, 47, 63, 118, 240, and 305"; a pair, an interval and a
    thousands shape spaced after its separators stay one number); an audit
    description (FIGURE_READING_RE) keeps the plain stated-number reading. Only an appearance that states a number
    anchors an earliest_* cell or a largest_* companion (WORKFLOW.md 7.2); the
    number-word class is counted apart in the sidecar."""
    if not isinstance(s, str) or not s.strip():
        return ""
    if published_class(s) != "words":
        return "digits"
    t = s.strip()
    m = ANCHOR_BRACKETS_RE.match(t)
    if m:
        t = m.group(1)
    else:
        m = ANCHOR_ANNOTATION_RE.match(t)
        if m:
            t = m.group(1)
    if ANCHOR_DATE_RE.match(t):                     # label rule's edge: a date, with or without its appositive, is a date
        return ""
    t = ANCHOR_HEDGE_RE.sub("", t).strip()
    t = ANCHOR_STAT_RE.sub("", t).strip()
    noun_stripped = False
    if not FIGURE_READING_RE.search(s):
        # the label rule: a label before the number does not undo the digits ("slope = 0.000",
        # "posterior mean 0.0042", "mean: about 0.5"); an audit description keeps the plain
        # stated-number reading (its words name the figure element, not the value)
        t = ANCHOR_LABEL_RE.sub("", t).strip()
        t = ANCHOR_HEDGE_RE.sub("", t).strip()
        u = ANCHOR_NOUN_RE.sub("", t).strip()
        noun_stripped = u != t
        t = u
    if not noun_stripped:
        t = ANCHOR_CLAUSE_RE.sub(r"\1", t).strip()  # label rule: a second number after the quantity
    if ANCHOR_LIST_RE.match(t) and not ANCHOR_THOUSANDS_RE.match(t):     # label rule's edge: a list of several numbers states several
        return ""
    m = ANCHOR_UNIT_RE.search(t)
    core = t[:m.start()].strip() if m and 0 < m.start() < len(t) else t
    if noun_stripped and core != t and not ANCHOR_NAMED_UNIT_RE.match(t[m.start():].strip()):
        return ""                                   # label rule's edge: a count noun after the number -- a sentence
    for cand in (core, t):
        if not cand:
            continue
        if parse_published(cand) is not None:            # label rule: "1.E-04" behind a label
            return "digits"
        if any(ch.isdigit() for ch in cand):
            if not ANCHOR_LETTERS_RE.search(ANCHOR_JOINER_RE.sub(" ", cand)):
                return "digits"
        elif NUMBER_WORDS_RE.match(cand):
            return "number word"
    return ""


def fixed(dec, x):
    """The value printed at `dec` decimals ('%.*f') with the signed zero folded
    ('-0.00' -> '0.00': a tiny negative value prints as 0 at printed precision,
    not as a disagreement); a negative `dec` -- the place of the last printed
    digit of an exponent print such as 1e5, read by parse_published -- rounds
    to that power of ten and prints no decimals."""
    if dec < 0:
        s = "%.0f" % round(x, dec)
    else:
        s = "%.*f" % (dec, x)
    if s.startswith("-") and float(s) == 0:
        s = s[1:]
    return s


def rounds_to(reproduced, pub_val, dec):
    """Does the reproduced value (a number or a range) print as the published
    value at its printed precision (fixed)? True / False / None (a range that
    straddles the print without printing as it at both ends)."""
    target = fixed(dec, pub_val)
    if is_num(reproduced):
        return fixed(dec, reproduced) == target
    if is_range(reproduced):
        lo = fixed(dec, reproduced["min"])
        hi = fixed(dec, reproduced["max"])
        if lo == target and hi == target:
            return True
        if float(lo) <= pub_val <= float(hi) or lo == target or hi == target:
            return None
        return False
    return None


def range_contains(reproduced, pub_val, dec):
    """The containment comparison of a range-valued reproduction (the README's
    `reproduced` row: a range only under true mathematical indeterminacy; the
    half-unit leg on such a value): True when the print at its
    printed precision lies within [min, max] with the endpoints rounded at the
    printed decimals (a print outside the raw interval whose endpoint rounds
    to it is within), False when it lies outside, None when the reproduced
    value is not a range."""
    if not is_range(reproduced):
        return None
    lo = fixed(dec, reproduced["min"])
    hi = fixed(dec, reproduced["max"])
    return float(lo) <= pub_val <= float(hi)


def truncates_to(reproduced, pub_val, dec):
    """The printed-truncation leg of the README: the port value truncated at the printed
    precision equals the print. Truncation drops the digits beyond `dec` decimals (toward
    zero, on the decimal digits the ledger books: repr of the double, so that binary noise
    below the printed digits never moves a digit): -1.4500650 at two decimals is -1.45,
    never -1.46, and -0.0037 is -0.00. True / False; None where the port value is not a
    number."""
    if not is_num(reproduced):
        return None
    try:
        with decimal.localcontext() as ctx:
            ctx.prec = 60
            q = decimal.Decimal(1).scaleb(-dec)
            s = format(decimal.Decimal(repr(float(reproduced))).quantize(q, rounding=decimal.ROUND_DOWN), "f")
    except (ValueError, decimal.DecimalException, OverflowError):
        return False
    if s.startswith("-") and float(s) == 0:
        s = s[1:]
    return s == fixed(dec, pub_val)


def chain_print(reproduced, decs):
    """The printed string a rounding chain yields (the README's two-step
    rounding, `ROUNDING` / `two-step-rounding`): the reproduced number printed half
    away from zero at d1 decimals, that print rounded half away from zero again at
    d2, ... and last at dk. Every step is the module's own half-up rule (half_up:
    decimal arithmetic on the digits, a tie away from zero), each step reading the
    previous step's printed digits
    -- so a synthetic 0.2445180633 through 3>2>1 passes 0.245 and 0.25 and
    prints 0.3, where '%.1f' prints 0.2 and '%.2f' applied to the double
    nearest 0.245 would print 0.24. Returns None unless is_num(reproduced) holds and
    rounding_chain_refusal(decs) is empty (the chain's form alone -- two or more
    steps, declining, the first no finer than ROUNDING_CHAIN_MAX_DEC; the printed
    decimals are the caller's to check). Total: a step the decimal context
    cannot hold (a reproduced magnitude so large that its digits at the step's
    decimals exceed the context) yields None, never an exception."""
    if not is_num(reproduced) or rounding_chain_refusal(decs):
        return None
    d, s = reproduced, None
    try:
        for k in decs:
            s = half_up(d, k)
            if s is None:
                return None
            d = decimal.Decimal(s)
    except (ValueError, decimal.DecimalException):
        return None
    return s


def rounds_via_chain(reproduced, pub_val, decs):
    """The rounding-chain comparison: does the reproduced number, carried
    through the named chain of printed decimals (chain_print), read as the
    published value at the chain's last decimals (fixed, as rounds_to reads a
    print)? True / False; None when chain_print yields nothing (not a number,
    a refused chain). rounds_to reads no chain: a chain is read only where a
    DIFFERS row's comparison_class is two-step-rounding (two_step_rounds)."""
    s = chain_print(reproduced, decs)
    if s is None:
        return None
    return s == fixed(decs[-1], pub_val)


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


# ---- the status readers: one reading of a values row's state for every selection of
# derive(), the Summary and the validator's twin -- ledger_validate.py carries every
# function from status_head through differs_consistent byte for byte, and the ledger
# selftest asserts inspect.getsource equality on each.
STATUS_HEADS = ("REPRODUCED", "DIFFERS", "NOT-REPRODUCIBLE", "NONRUNNABLE", "IN-PROGRESS")
SOFTWARE_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._+-]*$")
ROUNDING_CHAIN_MAX_DEC = 20
TWO_STEP_SEARCH_STEPS = 12


def is_empty(x):
    """An empty cell: null or the empty string (the README's "empty otherwise")."""
    return x is None or x == ""


def status_head(status):
    """The head of a `status` value: one of STATUS_HEADS, or None when the value is not a
    status of the README (a bare NONRUNNABLE, an out-of-layout word, anything else). NONRUNNABLE
    reads as a head only with a label after its colon; the label's validity is
    runnability_label_ok's question."""
    if not isinstance(status, str):
        return None
    if status in ("REPRODUCED", "DIFFERS", "NOT-REPRODUCIBLE", "IN-PROGRESS"):
        return status
    if status.startswith("NONRUNNABLE:") and status[len("NONRUNNABLE:"):]:
        return "NONRUNNABLE"
    return None


def runnability_label_ok(label):
    """True when `label` is one of the four runnability labels of the README:
    PACKAGE-DATA-ABSENT, PACKAGE-CODE-ABSENT, COMPUTE-TOO-HIGH, or SOFTWARE-UNAVAILABLE:<name>
    with the software named in lower case (SOFTWARE_NAME_RE)."""
    if not isinstance(label, str):
        return False
    if label in ("PACKAGE-DATA-ABSENT", "PACKAGE-CODE-ABSENT", "COMPUTE-TOO-HIGH"):
        return True
    if label.startswith("SOFTWARE-UNAVAILABLE:"):
        return bool(SOFTWARE_NAME_RE.match(label[len("SOFTWARE-UNAVAILABLE:"):]))
    return False


def status_label(status):
    """The label of a NONRUNNABLE:<label> status; '' on every other value."""
    return status[len("NONRUNNABLE:"):] if status_head(status) == "NONRUNNABLE" else ""


def project_limit_label(label):
    """True when `label` is a runnability label that names a limit of this project rather
    than a fact of the replication package: COMPUTE-TOO-HIGH or SOFTWARE-UNAVAILABLE:<name>
    (runnability_label_ok). The package-fact labels PACKAGE-DATA-ABSENT and
    PACKAGE-CODE-ABSENT read False, as does anything that is not a runnability label."""
    return runnability_label_ok(label) and label not in ("PACKAGE-DATA-ABSENT", "PACKAGE-CODE-ABSENT")


def vs_print_reason_ok(tok):
    """True when `tok` is one token of the `vs_print_reason` vocabulary: the eight release
    tokens, NO-AUTHOR-CODE, or a runnability label (where the departure is attributed to
    the original not running)."""
    return (tok in VOCABULARY["reason_tokens"] or tok == "NO-AUTHOR-CODE"
            or runnability_label_ok(tok))


# one token: a head of lower-case letters, digits and hyphens, then an optional `:<detail>`
# (`mc-se`, `bootstrap-se`, `mc-sd:batch-means`, `none`) -- the README's reproduced_se_method row
SE_METHOD_RE = re.compile(r"^[a-z][a-z0-9-]*(?::[a-z0-9][a-z0-9._-]*)?$")


def row_class(v):
    """The class of a values row from its `status`: 'reproduced', 'differs',
    'not_reproducible', 'nonrunnable', 'in_progress', or None when the status is not one
    of the README's."""
    head = status_head((v or {}).get("status")) if isinstance(v, dict) else None
    return {"REPRODUCED": "reproduced", "DIFFERS": "differs", "NOT-REPRODUCIBLE": "not_reproducible",
            "NONRUNNABLE": "nonrunnable", "IN-PROGRESS": "in_progress"}.get(head)


def null_row_class(v):
    """The class of a row with no port value, one reading for the earliest_nonrunnable
    selection, the Summary and the validator's C1 -> ('untested' | 'nonrunnable' |
    'blocked', contradiction or None): IN-PROGRESS -> untested (verification not complete),
    except on a row whose `declares_runnable` is `no` -> blocked (the
    declaration governs, as for every other status); NONRUNNABLE:<label> with a package-fact label (PACKAGE-DATA-ABSENT,
    PACKAGE-CODE-ABSENT) on a row the package declares runnable -> nonrunnable (the card's
    non-runnability class: the tally class, and blocked); NONRUNNABLE:<label> with a
    project-limit label (SOFTWARE-UNAVAILABLE:<name>, COMPUTE-TOO-HIGH; project_limit_label)
    on a row the package does not declare not runnable -> untested (a limit of this project,
    not of the package: the row is reported in findings.md, never sets the anchor, and leaves
    its section open); NONRUNNABLE:<label> of either kind on a row whose `declares_runnable`
    is `no` -> blocked (a documented restriction: declared by the package, not an undocumented
    omission, so out of the class; the declaration governs); NOT-REPRODUCIBLE ->
    blocked (a reason on record: status_reason), except that a NOT-REPRODUCIBLE row with
    status_reason OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE on a row the package does not declare
    not runnable -> untested (OUT-OF-SCOPE: the article is outside the scope of the reproduction,
    the Database README's words; NEEDS-ORIGINAL-SOFTWARE: the value cannot be reproduced from
    documented routines alone, a limit of this project, read as a project-limit label is, so it
    never sets earliest_nonrunnable; the chain function names no exclusion class for either,
    `reproduction_status` holds the row open (repstatus_class), and the Summary counts it open
    too, never blocked; under `declares_runnable` no the declaration governs and the row is
    blocked). A REPRODUCED or
    DIFFERS status beside a
    null `reproduced` names a port value the row does not carry: the row is counted untested
    and the contradiction returned for the sidecar (the validator refuses the row); a status
    outside the README reads the same."""
    cls = row_class(v)
    if cls == "in_progress":
        if str(v.get("declares_runnable", "")).strip().lower() == "no":
            return "blocked", None
        return "untested", None
    if cls == "nonrunnable":
        if str(v.get("declares_runnable", "")).strip().lower() == "no":
            return "blocked", None
        if project_limit_label(status_label(v.get("status"))):
            return "untested", None
        return "nonrunnable", None
    if cls == "not_reproducible":
        if (v.get("status_reason") in ("OUT-OF-SCOPE", "NEEDS-ORIGINAL-SOFTWARE")
                and str(v.get("declares_runnable", "")).strip().lower() != "no"):
            return "untested", None
        return "blocked", None
    if cls in ("reproduced", "differs"):
        return "untested", ("status %s beside a null reproduced value (the status names a port "
                            "value the row does not carry)" % v.get("status"))
    return "untested", "status %r is not a status of the README" % (v.get("status"),)


def se_method_port_own(method):
    """True when a `reproduced_se_method` token names the port's OWN resampling error, the
    only kind that qualifies for the port-mc-3se leg. The README's list is the family tokens
    with their examples: the mc family (mc, mc-se, mc-sd, mcse-*; mc-sd-over-seeds and
    mc-sd:batch-means its examples), monte-carlo, bootstrap (bootstrap-se), seed (seed-sd,
    seed-draws, seed-replication-sd, seed-variation, seed-spread-sd and the like), posterior
    (posterior-sd), each with any `:<detail>` suffix; printed, regression, cluster, robust,
    delta-on-printed, t-stat, an analytic or delta-method standard error, a printed standard
    error, a confidence-interval half-width or a t-statistic is not. This tool reads the list
    so: the token's head (before any `:<detail>`) is port-own when it is a family's token
    (VOCABULARY["se_method_port_own_heads"]; a bare `seed` or `seed:draws` is the seed
    family, a head that runs the token into other letters -- mcse, bootstrapped, posteriorx
    -- is none of them), or a family's token followed by `-` and a suffix whose first word
    is not one of the excluded words (VOCABULARY["se_method_port_own_excluded_suffix_words"]:
    printed, regression, cluster, robust, delta-on-printed, t-stat). The suffix rule is this tool's
    reading of the README's "and the like" and of its excluded words: mc-sd-over-seeds,
    seed-replication-sd and mc-bootstrap-cluster are port-own; mc-printed,
    mc-delta-on-printed, bootstrap-printed-se, bootstrap-cluster, mc-cluster, mc-regression
    and mc-t-stat are not (a printed or analytic error re-labelled under a family token, or
    a resampling over the thing the excluded word names; a cluster bootstrap is written
    `bootstrap:cluster`, the detail, which is admitted whatever it says). The README's
    excluded heads (VOCABULARY["se_method_not_port_own_heads"]) and its analytic examples
    (printed-se, cluster-se, robust-se, delta, se) are refused as whole tokens."""
    if not isinstance(method, str) or not method:
        return False
    head = method.split(":", 1)[0].strip()
    if head in VOCABULARY["se_method_not_port_own_heads"]:
        return False
    if not any(fnmatch.fnmatchcase(head, pat) for pat in VOCABULARY["se_method_port_own_heads"]):
        return False
    for fam in ("monte-carlo", "mcse", "mc", "bootstrap", "seed", "posterior"):
        if head.startswith(fam + "-"):
            suffix = head[len(fam) + 1:]
            return not any(suffix == w or suffix.startswith(w + "-")
                           for w in VOCABULARY["se_method_port_own_excluded_suffix_words"])
    return True


def port_se_for_leg(v, pub_val=None):
    """The port's own standard error usable for the port-mc-3se leg -> (se, None) or
    (None, why): `reproduced_se` must be a number above zero, `reproduced_se_method` a
    port-own token (se_method_port_own), and the error below the magnitude of the printed
    value (the README refuses a zero, a pending, or an error at or above the print). The
    error is the port's own Monte Carlo spread of the statistic compared over the
    `reproduced_se_n` seeds, replications or runs (se_sweep_count reads it; the
    README sets no minimum and none is applied here). The leg is the Database README's row:
    three times the port's own error. The article's own replication count (`paper-n-<m>`,
    se_paper_count) is named on the leg line and enters no arithmetic."""
    se = v.get("reproduced_se")
    if se == "pending":
        return None, "reproduced_se is pending"
    if not is_num(se):
        return None, "reproduced_se is not a number"
    if se <= 0:
        return None, "reproduced_se is zero or negative"
    if not se_method_port_own(v.get("reproduced_se_method")):
        return None, "reproduced_se_method %r is not the port's own resampling error" % (v.get("reproduced_se_method"),)
    if pub_val is not None and abs(se) >= abs(pub_val):
        return None, "reproduced_se at or above the magnitude of the printed value"
    return se, None


def se_paper_count(method):
    """The article's own replication count a `reproduced_se_method` token's `:<detail>` states
    as the whole word `paper-n-<m>` -> a whole number, or None. The detail's words are its text
    split at every `.` and `_`; the count is read when exactly one word starts with `paper-n-`,
    that word is the last word of the detail, the characters after `paper-n-` are one or more
    ASCII digits (`0`-`9`), and nothing follows them, not a line break; otherwise None. So
    `paper-n-100`, `batch-means.paper-n-100` and `batch-means_paper-n-100` read 100, and `paper-n-007`
    reads 7 (the whole number the digits spell, leading zeros dropped);
    `paper-n-1.5`, `paper-n-1_000`, `paper-n-2.5e3`, `paper-n-2e3`, `paper-n-100.batch-means`,
    `paper-n-many`, a count in digits that are not ASCII (`paper-n-١٠٠`), a trailing line
    break (`paper-n-100\\n`) and two paper-n words (`paper-n-50.paper-n-100`) read None. The
    count is the article's or its package documentation's, never the program code's."""
    if not isinstance(method, str) or ":" not in method:
        return None
    words = [w for part in method.split(":", 1)[1].split(".") for w in part.split("_")]
    if sum(w.startswith("paper-n-") for w in words) != 1 or not words[-1].startswith("paper-n-"):
        return None
    digits = words[-1][len("paper-n-"):]
    return int(digits) if digits and all("0" <= c <= "9" for c in digits) else None


def se_sweep_count(n):
    """The count a `reproduced_se_n` field states -> a whole number, or None when the
    field is empty or a description without a leading count (`"the 400 bootstrap draws"`):
    an integer is the count; a string's first word is the count when it is a whole number
    (`"3 seeds"` -> 3). The port-mc-3se leg line names it; nothing is refused on it."""
    if isinstance(n, bool):
        return None
    if isinstance(n, int):
        return n
    if isinstance(n, float) and n.is_integer():
        return int(n)
    if isinstance(n, str):
        first = n.strip().split(" ", 1)[0] if n.strip() else ""
        return int(first) if re.fullmatch(r"\d+", first) else None
    return None


# the glyph readings of comparison_class (the README's comparison_class row): `en-dash` reads a dash
# before the digits as the end of a printed range, the unsigned number after it; `en-dash-minus`
# reads a leading en dash, U+2013, as the minus sign; `jpe-sign-glyph` reads the print's leading
# non-digit run as a minus sign.
# the characters a page's text layer renders for the minus sign (the README's `printed` row:
# "a minus sign rendered as another character"): U+2013 en dash, U+2014 em dash, U+2012 figure
# dash, U+2212 minus sign, U+02D7 modifier letter minus sign, U+FE63 small hyphen-minus, U+FF0D
# fullwidth hyphen-minus
_DASH_GLYPHS = "\u2013\u2014\u2012\u2212\u02d7\ufe63\uff0d"


def print_glyph_normal(s):
    """A printed string with the sign and decimal point as read (the README's `printed` row: the
    sign and decimal point as read where the page's text layer renders a glyph differently, a
    minus sign rendered as another character, a dropped leading zero), and no other change:
    a minus sign rendered as another character (_DASH_GLYPHS) read as `-` where the glyph stands
    as a sign -- before the digits or a bare decimal point (spaces between them allowed), and
    not after a digit, a decimal point, a closing bracket, a percent sign or a significance mark
    (spaces between them allowed) -- so a dash joining a range (`1980–90`, `0.2 – 0.4`) is no sign
    and is kept, while an exponent's sign (`1E–5`) and a sign after a word (`less than –0.05`)
    are read; a decimal point rendered as a middle dot read as `.` where _middle_dot_form reads
    the one dot as the decimal point (`0·25` -> `0.25`; thousands dots, an ambiguous or a
    malformed dot are kept); a dropped leading zero restored before a bare decimal point (`.25`
    -> `0.25`, `-.25` -> `-0.25`). The one normalisation under which `printed` may differ from
    the first appearance's `published`."""
    t = str(s or "")
    md, md_cls = _middle_dot_form(t)
    if md_cls == "middle-dot decimal":
        t = md
    out = []
    for i, ch in enumerate(t):
        if ch in _DASH_GLYPHS:
            before = t[:i].rstrip()
            after = t[i + 1:].lstrip()
            if (after[:1].isdigit() or (after[:1] == "." and after[1:2].isdigit())) and not (
                    before and (before[-1].isdigit() or before[-1] in ".)]}%" + PRINT_MARKS)):
                ch = "-"
        out.append(ch)
    return re.sub(r"(?<![\d.])\.(?=\d)", "0.", "".join(out))
# the hedges of an approximate statement (the prose-approx leg): the README's five words,
# about, roughly, around, approximately, nearly, and no other
_HEDGE_RE = re.compile(r"(?i)^(?:about|roughly|around|approximately|nearly)\s*")
# the symbol form of a bound: an operator at the start of the text, then the limit (_bound_number), whose
# run rule admits or refuses what follows
_BOUND_SYM_RE = re.compile(r"^\s*(<=|>=|<|>|≤|≥)")
# the word form of a bound, read by its grammar
#   [negation [to] [be | being | been] [adverb [adverb]]] [inclusion] operator-phrase [or equal to] limit
# the negation the grammar consumes: `no`, `not`, `never`, `nor`, `neither`, `cannot`, `not, however,`
# (the commas part of the form), the contractions `doesn't`, `didn't`, `don't`, `can't`, `won't`, `isn't`,
# `wasn't`, `aren't`, `weren't`, `hasn't`, `haven't`, `hadn't`, `couldn't`, `shouldn't`, `wouldn't`,
# `mustn't`, `shan't` (the apostrophe any one to three characters other than an ASCII letter or digit, a space among
# them, _BOUND_NT_GLYPH: U+0027, U+2019, U+02BC, U+2032, U+2018, U+00B4, U+0060, U+FF07, U+02B9, U+201B, U+02BB,
# U+02BD, U+02C8, U+055A, U+A78C, U+2035, U+1FBD, U+02CA, a doubled or split apostrophe (`isn''t`, `isn' t`,
# `isn 't`) and every other such character alike, so that a contraction never reads the opposite of the print;
# a run of four or more such characters is no contraction the grammar consumes and is a marker that refuses the
# print, `isn''''t above 5` reads none, never `>5`; the class is exact -- compiled with no case folding, so U+0130
# and U+212A, which fold to ASCII letters, are characters of the class; the stem is written in lowercase or in
# capitals, `isn't`, `ISN'T`, and a capitalised word -- an ASCII capital with lowercase letters after it, `Isn`,
# `Shan`, `Haven` -- is never a contraction stem, _BOUND_NT_STEMS), the same contractions written apart from their
# stem -- the stem, whitespace, then `n`, up to three such characters, and `t` (`is n't`, `do n't`, `ca n't`, `is
# nt`; _BOUND_NT_SEPARATED; after a word that is not one of the stems the separated `n't` is a marker the grammar
# does not consume, _BOUND_NT_RE, and the print reads none) -- and `does / do / did / can / could / will / would /
# should / must / shall / is / was / are / were / has / have / had` with `not`; it may be followed by `to`, by
# `be`, `being` or `been`, and by up to two of the adverbs `strictly`, `significantly`, `statistically`,
# `reliably`, `quite`, `even`,
# `ever`, `always`, `any`, `longer`; the inclusion before the phrase is `at or`, `equal to or`, `equal or` or
# `same as or`, after it `or equal to`; the operator is read from the phrase and then turned by the inclusion
# marks and the negation, never looked up as a literal. A negation marker the grammar did not consume
# (_BOUND_MARKER_WORDS, _bound_marker), before or after the phrase, refuses the print: see read_bound
_BOUND_NT_GLYPH = r"(?-i:[^A-Za-z0-9]{1,3})"
# the stems of the contractions, written in lowercase or in capitals (the class is exact, no case folding: a
# capitalised word, an ASCII capital with lowercase letters after it, is never a contraction stem, so `Isn't`,
# `Shan't`, `Isn t` and `the Shan t` are never consumed and never read the complement); the separated form is a
# stem, whitespace, `n`, up to three glyphs, `t`
_BOUND_NT_STEM_WORDS = ("does", "did", "do", "ca", "wo", "is", "was", "are", "were", "has", "have", "had", "could", "should",
                        "would", "must", "sha")
_BOUND_NT_STEMS = (r"(?-i:(?:" + "|".join(_BOUND_NT_STEM_WORDS) + r"|" + "|".join(w.upper() for w in _BOUND_NT_STEM_WORDS)
                   + r"))")
# the stems whose joined contraction is a marker when the apostrophe is whitespace alone (`isn t`, `needn t`,
# `ain t`): the grammar's stems and `need`, `might`, `ai`, written in lowercase or in capitals anywhere, and
# capitalised only where no word stands before it in the text (`Isn t above 5`, `exceeds 5, Isn t it`: a
# sentence's first word with its apostrophe dropped, refuses); any other word ending in `n` before whitespace and `t` is no contraction, a capitalised
# stem-shaped word after another word among them (`the mean t above 2`, `a median t below -1.96`, `the Shan t
# above 2`, `the Haven t above 2` read their operator: a name before `t`)
_BOUND_NT_MARKER_STEM_WORDS = _BOUND_NT_STEM_WORDS + ("need", "might", "ai")
_BOUND_NT_MARKER_STEMS = r"(?:" + "|".join(_BOUND_NT_MARKER_STEM_WORDS) + r")"
_BOUND_NT_MARKER_STEMS_UPPER = r"(?:" + "|".join(w.upper() for w in _BOUND_NT_MARKER_STEM_WORDS) + r")"
_BOUND_NT_MARKER_STEMS_CAPITALISED = r"(?:" + "|".join(w[0].upper() + w[1:] for w in _BOUND_NT_MARKER_STEM_WORDS) + r")"
_BOUND_NT_SEPARATED = _BOUND_NT_STEMS + r"\s+n(?:" + _BOUND_NT_GLYPH + r")?t"
_BOUND_NEGATION = (r"(?:(?:does|do|did|can|could|will|would|should|must|shall|is|was|are|were|has|have|had)\s+not|"
                   r"cannot|" + _BOUND_NT_STEMS + r"n" + _BOUND_NT_GLYPH + r"t|" + _BOUND_NT_SEPARATED + r"|"
                   r"not\s*,\s*however\s*,|neither|never|nor|not|no)")
_BOUND_ADVERB = r"(?:strictly|significantly|statistically|reliably|quite|even|ever|always|any|longer)"
_BOUND_OP_PHRASE = (r"(?P<op>less than|fewer than|smaller than|below|under|"
                    r"more than|greater than|larger than|above|over|exceeds?|"
                    r"at most|up to|at least)")
_BOUND_WORD_RE = re.compile(
    r"(?i)\b(?P<neg>" + _BOUND_NEGATION + r"\s+(?:to\s+)?(?:(?:be|being|been)\s+)?(?:" + _BOUND_ADVERB + r"\s+){0,2})?"
    r"(?P<incl_pre>(?:at|equal(?:\s+to)?|same\s+as)\s+or\s+)?"
    + _BOUND_OP_PHRASE +
    r"(?P<incl_post>\s+or\s+equal(?:\s+to)?)?\b")
# the operator each phrase states on its own: the strict phrases `<` and `>`, the inclusive phrases
# `<=` and `>=`
_BOUND_PHRASE_OPS = {"less than": "<", "fewer than": "<", "smaller than": "<", "below": "<", "under": "<",
                     "more than": ">", "greater than": ">", "larger than": ">", "above": ">", "over": ">",
                     "exceed": ">", "exceeds": ">", "at most": "<=", "up to": "<=", "at least": ">="}
# an inclusion mark (`at or below`, `equal to or less than`, `same as or less than`, `less than or equal to`)
# makes a strict operator inclusive; a negation (`not below`, `no more than`, `does not exceed`, `isn't
# above`) is the complement: `<` and `>=` are each other's complement, as are `>` and `<=`
_BOUND_INCLUSIVE = {"<": "<=", ">": ">=", "<=": "<=", ">=": ">="}
_BOUND_COMPLEMENT = {"<": ">=", ">=": "<", ">": "<=", "<=": ">"}
# the negation markers, a closed list: the words below, a word of the list before a possessive mark
# (`nobody's`), any word ending in `n`, a run of one or more characters other than an ASCII letter or digit with
# one of them no whitespace, and `t` (`needn't`, `mightn't`, `neednʽt`, `needn''t`, and a run of four or more
# after a stem the grammar would consume under a shorter one, `isn''''t`), a listed stem
# (_BOUND_NT_MARKER_STEMS: lowercase or capitals anywhere, capitalised where no word stands before it), `n`,
# whitespace alone and `t` (`needn t`, `ain t`, `Isn t`; `the mean t`, `the Shan t` are no
# contraction), the word `n` followed by a run of such characters of any length, or none, and `t` -- a
# contraction's `n't` written apart from its stem, which the grammar consumes only after one of its own stems
# (`is n't`, `ca n't`, _BOUND_NT_SEPARATED) and which is a marker after any other word (`need n't exceed 5`,
# `ai n't above 5`; _BOUND_NT_RE) -- and a bare `0` before the phrase (`0 estimates above 5`,
# _BOUND_ZERO_RE). One of them standing
# in the clause before the operator phrase without being the negation the grammar consumed, or anywhere in
# the text after the limit, refuses the print (`not much greater than 5`, `hardly above 5`, `rarely above
# 5`, `none exceed 5`, `nothing above 5`, `nobody's estimate exceeds 5`, `zero estimates exceed 5`,
# `impossible to exceed 5`, `refuses to exceed 5`, `lacks estimates above 5`, `fails to exceed 5`, `unlikely
# to exceed 5`, `doesnt exceed 5`, `not all above 5`, `without exceeding 5`, `whether or not above 0.05`,
# `not (above 7)`, `exceeds 5 in no case`, `exceeds 5 in few cases`, `exceeds 5 nowhere`, `above 5 is false`,
# `above 0.05 in none of the specifications`: the plain operator is never read); the modals `may` and `might`
# refuse alike (`might not exceed 5` states no bound), and `between` is a range word and refuses alike
# (`between 3 and less than 5`), as does a number followed by a conjunction right before the phrase (`3 or
# less than 5`, _BOUND_NUMBER_THEN_CONJ_RE). A word outside the list is not a marker (`seldom` is one, `only`
# is not) and the print reads as its operator says: the list is the whole rule. The clause
# before the phrase runs from the previous semicolon, colon, bar or sentence point (a point followed by a
# space and a capital letter, _BOUND_CLAUSE_RE), or from the previous phrase's limit, to the phrase, with
# every bracketed group closed inside it left out (_BOUND_BRACKET_GROUP_RE: `(not shown) below 5` reads
# `<5`; `not [strictly] above 7` and `not (above 7)`, where the marker stands outside the group, read none)
_BOUND_MARKER_WORDS = frozenset((
    "not", "no", "none", "never", "nor", "neither", "hardly", "rarely", "scarcely", "seldom", "unlikely",
    "fail", "fails", "failed", "failing", "unable", "without", "cannot", "may", "might", "between",
    "nothing", "nowhere", "nobody", "zero", "impossible", "refuse", "refuses", "refused", "declined", "lacks",
    "denies", "few", "nevermore", "false", "nary",
    # the contractions written with no apostrophe
    "doesnt", "dont", "didnt", "cant", "wont", "isnt", "wasnt", "arent", "werent", "hasnt", "havent", "hadnt",
    "couldnt", "shouldnt", "wouldnt", "mustnt", "shant", "neednt", "mightnt", "aint"))
_BOUND_CLAUSE_RE = re.compile(r"[;:|]|\.(?=\s+[A-Z])")
_BOUND_ZERO_RE = re.compile(r"(?<![\d.,])0(?![\d.,%])")
_BOUND_NT_RE = re.compile(
    r"(?:(?<=[a-z])n(?=[^A-Za-z0-9]*[^A-Za-z0-9\s])[^A-Za-z0-9]+t"                   # a word ending in n, a run of any length holding a non-space glyph, t
    r"|(?<![A-Za-z0-9])n[^A-Za-z0-9]*t)(?![A-Za-z0-9])")                                # the word n, a run of any length or none, t
# a listed stem, `n`, whitespace alone and `t`, read on the text as written: the stem in lowercase or in capitals
# anywhere, capitalised only where no word stands before it in the text
_BOUND_NT_SPACE_RE = re.compile(
    r"(?:(?<![A-Za-z0-9])" + _BOUND_NT_MARKER_STEMS + r"n\s+t"
    r"|(?<![A-Za-z0-9])" + _BOUND_NT_MARKER_STEMS_UPPER + r"N\s+T"
    r"|^[^A-Za-z0-9]*" + _BOUND_NT_MARKER_STEMS_CAPITALISED + r"n\s+t)(?![A-Za-z0-9])")
# the Format characters (Unicode general category Cf: U+200B, U+2060, U+FEFF, U+00AD, U+200C, U+200D among them)
# are invisible in a print and are stripped from the text before anything is read (read_bound), so that none of
# them hides a word, a mark or a second number from the rules below
_BOUND_FORMAT_RE = re.compile("[\u00ad\u0600-\u0605\u061c\u06dd\u070f\u0890-\u0891\u08e2\u180e\u200b-\u200f\u202a-\u202e"
                              "\u2060-\u2064\u2066-\u206f\ufeff\ufff9-\ufffb\U000110bd\U000110cd\U00013430-\U0001343f"
                              "\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0001\U000e0020-\U000e007f]")
_BOUND_BRACKET_GROUP_RE = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
# a number (digits or worded) and a conjunction right before the phrase state a range or a list, and refuse
# alike (`3 or less than 5`, `between 3 and less than 5`)
_BOUND_NUMBER_THEN_CONJ_RE = re.compile(r"(?i)(?:\d|\.\d|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
                                        r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|"
                                        r"seventy|eighty|ninety|hundred|thousand|million|billion|trillion|half|third|quarter|dozen))"
                                        r"[%\s]*,?\s*(?:and|or|but)\s+$")
_BOUND_TOKEN_RE = re.compile(r"[a-z]+")
# the marker test folds the ASCII capitals to lowercase and no other character (str.lower would turn U+0130 into
# an ASCII `i` and U+212A into `k`, and a contraction under either glyph into no contraction)
_BOUND_ASCII_LOWER = {ord(c): ord(c) + 32 for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
# before the limit's digits, only these characters: the seven minus glyphs the README's `printed` row
# admits (_DASH_GLYPHS), the ASCII minus and plus, and the space; any other character there leaves
# the bound unread (a whitelist: U+2010, U+2011, U+207B, U+FE58, U+2015, U+208B, U+2796,
# U+2043, U+FE31, U+FE32, U+2E3A, U+2E3B, a non-breaking space, a letter, each refused alike; the soft
# hyphen U+00AD is a Format character, stripped before reading, _BOUND_FORMAT_RE); a minus
# glyph is read as the sign there (before digits) and nowhere else -- after a number it is punctuation
# or a compound mark (_BOUND_RUN_REFUSED_RE)
_BOUND_PREFIX_OK = _DASH_GLYPHS + "-+ "
_MINUS_READ = str.maketrans({g: "-" for g in _DASH_GLYPHS})
# the digits of a limit: thousands groups -- a first group of one to three digits with no leading zero,
# then groups of exactly three joined by a comma, a space, a thin space (U+2009), a narrow no-break space
# (U+202F) or a no-break space (U+00A0) (`1,200`, `1 200`, `12 345.6`): a comma between digit groups of
# three reads as a thousands separator -- or a plain digit run; then an optional decimal part (a leading
# point with a dropped zero admitted, `.05`; the point with no decimals admitted before an exponent
# letter, `5.e-3`); then an optional `e` exponent, the letter followed by an optional sign and the digits
# with no space between them (`1e-13`, `2E-4`; the sign may be a minus glyph: `1e−5`, `1E–5`). A group
# that is not three digits is no thousands group (`1 20` is the number 1 and a run `20`), and a comma
# group with a leading zero (`0,001`: the number 0 and a run `,001`; `01,200`: the number 01 and `,200`)
# or of another length (`1,2345`) is a run the number reader refuses (_BOUND_RUN_REFUSED_RE)
_BOUND_GROUP_SEP = ",    "
_BOUND_DIGITS = (r"(?P<digits>(?:[1-9]\d{0,2}(?:[" + _BOUND_GROUP_SEP + r"]\d{3})+|\d+)?"
                 r"(?:\.\d+|\.(?=[eE][-+" + _DASH_GLYPHS + r"]?\d))?)(?P<eexp>[eE][-+" + _DASH_GLYPHS + r"]?\d+)?")
# a power of ten after the digits, or in place of them: `^` and an integer (`10^-5`, `10 ^ -5`, `10^ -5`),
# an HTML superscript (`10<sup>-5</sup>`), or a run of Unicode superscript digits with an optional
# superscript sign (`10⁻⁵`, U+207B then U+2075; `1 × 10 ⁻⁵`); and a significand before it joined by `×`,
# `x`, `*` or `·` (`3 x 10^-4`, `1 × 10⁻⁵`); the exponent's minus may be any of the README's minus glyphs
# (`10^−5`). A superscript run with no sign after digits other than `10` and with no `×` before them is
# a footnote mark, not a power (`0.05¹` is 0.05; `10²` is 100; `5⁻²`, a signed power of a base other than
# 10, is refused)
_SUPERSCRIPT_DIGITS = "⁰¹²³⁴⁵⁶⁷⁸⁹"
_BOUND_POWER = (r"(?P<power>\s*(?:(?P<times>[×xX*·])\s*10)?\s*"
                r"(?:\^\s*(?P<pexp>[-+" + _DASH_GLYPHS + r"]?\d+)|<sup>\s*(?P<sexp>[-+" + _DASH_GLYPHS + r"]?\d+)\s*</sup>|"
                r"(?P<uexp>[⁻⁺]?[" + _SUPERSCRIPT_DIGITS + r"]+)))?")
_BOUND_LIMIT_RE = re.compile(r"(?P<prefix>[^\d.]*)" + _BOUND_DIGITS + _BOUND_POWER)
# a multiplier word after the digits is part of the limit, read whole: `hundred`, `thousand`, `million`,
# `billion`, `trillion`, `dozen` (`1.2 million` is 1200000, `3 thousand` is 3000, `5 hundred` is 500, `2 dozen`
# is 24; a footnote mark may follow, `1.2 million¹`), never the significand; after an exponent or a power of
# ten it is refused (`1e3 million`); the power words `squared` and `cubed` are refused (`10 squared` reads
# nothing), as is any other number word after the limit, `millions` among them (_BOUND_SECOND_NUMBER_RE). The
# six words are the whole list the reader reads as a multiplier. The first word after the whole limit --
# joined to it or after any run of whitespace (spaces, tabs, line breaks, a no-break space U+00A0, a thin
# space U+2009, a narrow no-break space U+202F, a figure space U+2007 among them, so that no spacing bypasses
# the rule); letters, with inner points or hyphens (_BOUND_FIRST_WORD_RE: `pp`, `e.g.`,
# `p.p.`, `x-axis`; a footnote mark, a fraction, a Roman numeral or a circled digit glyph is no letter) -- or
# that word and the next, joined by whitespace, must be one of the closed list _BOUND_AFTER_WORDS of words
# and two-word phrases (the longest listed phrase is the match: `standard errors` is listed, `standard`
# alone is not), else the print reads nothing, never the significand: the unit words `percent`, `per cent`,
# `pct`, `pp`, `p.p.`, `percentage point(s)`, `basis point(s)`, `bp`, `bps`, `log point(s)`, `standard
# deviation(s)`, `standard error(s)`, `SD(s)`, `s.d.`, `SE(s)`, `s.e.`, `point(s)`, `unit(s)`, `level(s)`,
# `x-axis`, `y-axis`, `two-sided`, `one-sided`, `two-tailed`, `one-tailed`, `MPG`, `km`, `kg`, `g`, `mg`,
# `cm` (`mm` is not listed: read without case it is the multiplier abbreviation `MM`), `kWh`, `kW`, `MW`,
# `ton(s)`, `tonne(s)`, `acre(s)`, `hectare(s)`, `mile(s)`, `metre(s)`, `meter(s)`,
# `litre(s)`, `liter(s)`, `gallon(s)`, `hour(s)`, `minute(s)`, `seconds`, `degree(s)`, `calories`, `kcal`, and
# an ordinal suffix joined to the digits, `th`, `st`, `nd`, `rd` (`<15th`); the count and currency nouns
# `observation(s)`, `obs.`, `case(s)`, `firm(s)`, `country`, `countries`, `individual(s)`, `household(s)`,
# `year(s)`, `month(s)`, `week(s)`, `day(s)`, `driver(s)`, `trade(s)`, `subject(s)`, `municipality`,
# `municipalities`, `inhabitant(s)`, `trial(s)`, `student(s)`, `worker(s)`, `competitor(s)`, `respondent(s)`,
# `participant(s)`, `patient(s)`, `employee(s)`, `person(s)`, `people`, `adult(s)`, `child`, `children`,
# `women`, `men`, `city`, `cities`, `county`, `counties`, `state(s)`, `region(s)`, `village(s)`, `school(s)`,
# `bank(s)`, `loan(s)`, `plant(s)`, `product(s)`, `transaction(s)`, `vote(s)`, `voter(s)`, `job(s)`,
# `dollar(s)`, `euro(s)`, `USD`, `EUR`, `cent(s)`, `pound(s)`, `RMB`, `yuan`, `yen`, `peso(s)`, `rupee(s)`,
# `franc(s)`, `GBP`, `CNY`, `JPY`, `INR`; the
# connectives a sentence or a trailer form opens with: `in`, `of`, `for`, `at`, `on`, `by`, `from`, `to`,
# `through`, `since`, `during`, `until`, `till`, `before`, `after`, `across`, `within`, `with`, `as`, `per`,
# `among`, `and`, `or`, `but`, `nor`, `while`, `yet`, `whereas`, `versus`, `vs.`, `instead`, `out`, `the`,
# `a`, `an`, `is`, `are`, `was`, `were`, `even`, `e.g.`, `i.e.`, `cf.`, `viz.`, `see`, `also`, `which`, `that`,
# `respectively`; and a citation form opening right there (`Table 2`, `pp. 12-14`, `p. 4`, `Appendix B.2`,
# the forms of _BOUND_TRAILER_RE). So every multiplier abbreviation refuses by this rule and not by a list --
# `bn`, `B`, `k`, `K`, `mn`, `mln`, `MM`, `tn`, `thou`, `lakh`, `crore`, `score`, `gross`, `mio`, `bln`, `bil`,
# `trn`, `lacs`, `cr`, `mrd` (`1.2bn`, `5k`, `2.5B`, `1.2 MM`, `3 lakh`, `1.7 bln`, `5 cr` read nothing) -- and
# so does any other word there (`5 mm`, `5 Kelvin`, `5 ohms`, `5 CI`, `5 e`, `5 percentage of`, `1.2 million Kelvin`
# read nothing); a word or phrase of the list leaves the limit read (`5 percent`, `5pp`, `5 e.g. in`, `3 x-axis
# units`, `5 and significant`, `5 standard errors`, `2 SD`, `5 observations`, `0.05 two-sided`, `5 among women`, `5
# dollars`, `1.2 million dollars`, `47 MPG`, `1 km`, `200 trades`, `3,000 pounds`, `<15th`)
_BOUND_MULTIPLIER = {"hundred": 1e2, "thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12, "dozen": 12.0}
_BOUND_MULTIPLIER_RE = re.compile(r"(?i)\s+(?P<mult>hundred|thousand|million|billion|trillion|dozen)(?![a-z])")
_BOUND_AFTER_WORDS = frozenset((
    # the unit words and phrases
    "percent", "per cent", "pct", "pp", "p.p", "percentage point", "percentage points", "basis point", "basis points",
    "bp", "bps", "log point", "log points", "standard deviation", "standard deviations", "standard error", "standard errors",
    "sd", "sds", "s.d", "se", "ses", "s.e", "point", "points", "unit", "units", "level", "levels", "x-axis", "y-axis",
    "two-sided", "one-sided", "two-tailed", "one-tailed",
    "mpg", "km", "kg", "g", "mg", "cm", "kwh", "kw", "mw", "ton", "tons", "tonne", "tonnes", "acre", "acres", "hectare",
    "hectares", "mile", "miles", "metre", "metres", "meter", "meters", "litre", "litres", "liter", "liters", "gallon", "gallons",
    "hour", "hours", "minute", "minutes", "seconds", "degree", "degrees", "calories", "kcal",
    # an ordinal suffix joined to the digits (`<15th`, `>=25th`)
    "th", "st", "nd", "rd",
    # the count and currency nouns of a results sentence
    "observation", "observations", "obs", "case", "cases", "firm", "firms", "country", "countries", "individual",
    "individuals", "household", "households", "year", "years", "month", "months", "week", "weeks", "day", "days",
    "driver", "drivers", "trade", "trades", "subject", "subjects", "municipality", "municipalities", "inhabitant",
    "inhabitants", "trial", "trials", "student", "students", "worker", "workers", "competitor", "competitors", "respondent",
    "respondents", "participant", "participants", "patient", "patients", "employee", "employees", "person", "persons",
    "people", "adult", "adults", "child", "children", "women", "men", "city", "cities", "county", "counties", "state",
    "states", "region", "regions", "village", "villages", "school", "schools", "bank", "banks", "loan", "loans", "plant",
    "plants", "product", "products", "transaction", "transactions", "vote", "votes", "voter", "voters", "job", "jobs",
    "dollar", "dollars", "euro", "euros", "usd", "eur", "cent", "cents", "pound", "pounds", "rmb", "yuan", "yen", "peso",
    "pesos", "rupee", "rupees", "franc", "francs", "gbp", "cny", "jpy", "inr",
    # the connectives
    "in", "of", "for", "at", "on", "by", "from", "to", "through", "since", "during", "until", "till", "before", "after",
    "across", "within", "with", "as", "per", "among", "and", "or", "but", "nor", "while", "yet", "whereas", "versus", "vs",
    "instead", "out", "the", "a", "an", "is", "are", "was", "were", "even", "e.g", "i.e", "cf", "viz", "see", "also", "which",
    "that", "respectively"))
# the circled, parenthesised and dotted digit glyphs (U+2460-U+249B, U+24EA-U+24FF, U+2776-U+2793): digits of a second
# number (_BOUND_SECOND_NUMBER_RE), never letters of a word
_CIRCLED_DIGITS = r"\u2460-\u249b\u24ea-\u24ff\u2776-\u2793"
_SUBSCRIPT_DIGITS = "₀₁₂₃₄₅₆₇₈₉"
_BOUND_LETTER = r"(?:(?![" + _SUPERSCRIPT_DIGITS + _SUBSCRIPT_DIGITS + r"¼-¾⅐-⅞Ⅰ-ↈ" + _CIRCLED_DIGITS + r"])[^\W\d_])"    # a letter: no superscript, subscript, fraction, Roman or circled-digit glyph
_BOUND_WORD = _BOUND_LETTER + r"+(?:[-.]" + _BOUND_LETTER + r"+)*"
# the first word after the limit, and the word after it when one follows across whitespace (a two-word phrase of the list)
_BOUND_FIRST_WORD_RE = re.compile(r"\s*(?P<word>" + _BOUND_WORD + r")(?:\s+(?P<second>" + _BOUND_WORD + r"))?")
# a worded number (`nine`, `one half`, `the minus seventh` is `to the` and a power word; `twice`, `double`,
# `thrice`, `a couple`, `a hundredth`, `a millionth`, `a googol`, `nil`, `naught`, `nought`, `none`, `score`,
# `gross`, `myriad` are number words of this list too, and the list below is the whole list): a limit
# the number reader does not read, so a phrase followed by one reads None (`below nine`, `above 2 and below
# nine`), with or without a sign before it (`less than −nine while above 0.01` reads None, never the
# second phrase)
_BOUND_WORDED_WORDS = (
    r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|"
    r"seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|"
    r"billion|trillion|half|halves|third|thirds|fourth|fourths|quarter|quarters|fifth|fifths|sixth|sixths|seventh|"
    r"sevenths|eighth|eighths|ninth|ninths|tenth|tenths|hundredths?|thousandths?|millionths?|billionths?|"
    r"trillionths?|googol|couple|twice|double|thrice|dozen|nil|naught|nought|none|score|gross|myriad)\b")
_BOUND_WORDED_RE = re.compile(r"(?i)\s*(?:(?:a|an|the)\s+)?(?:minus\s+|[-+" + _DASH_GLYPHS + r"]\s*)?" + _BOUND_WORDED_WORDS)
# the run joined to the limit (after any spaces unless said otherwise) that refuses the number -- a second
# number inside the bound phrase, or a power mark or exponent letter with no exponent read: `-` or `+` joined
# to the digits (`10-5`, `2-fold`) or standing before a digit (`10 -5`); a minus glyph other than the em dash
# joined to the digits (`2–fold`, `10−5`); any minus glyph followed by a digit (`10 −5`, `3–5`, `3 — 5`); a
# digit (`1 20`, `0.05 0.01`); a comma or a point joined to the digits and followed by a digit (`0,001`,
# `1,2345`, `1.2.3`); a slash followed by a digit (`1/3`); a caret or `<sup>` (a power mark with no exponent
# read: `10 ^`, `10<sup>`); `×`, `·`, `**`, or `*` followed by a sign or a digit (`3 × 10`, `10 ** -5`,
# `3*10`); `x` or `X` not starting a word and not followed by `-` (`3 x 10`, `3 x`; `x-axis` is a word); `e`
# or `E` joined to the digits (a bare exponent letter, whatever follows it: `1e`, `1e-`, `1es`), or after a
# space with a sign and a digit (an exponent letter apart from its number: `5 e-3`); `to the` (a worded
# power: `10 to the -5`, `10 to the minus seventh`). What follows a limit that passes this rule is then read
# as its trailer (_bound_second)
_BOUND_RUN_REFUSED_RE = re.compile(
    r"(?:[-+]|[" + _DASH_GLYPHS.replace("—", "") + r"](?=[^\W\d_])|[eE]|[,.](?=\d)|/(?=\s*\d)"
    r"|\s*(?:[-+" + _DASH_GLYPHS + r"](?=\s*\d)|\d|\^|<sup>|[×·]|\*{1,2}(?=\s*[-+" + _DASH_GLYPHS + r"\d])"
    r"|[xX](?![a-zA-Z-])|[eE][-+" + _DASH_GLYPHS + r"]?\d|to\s+the\b))")
# the trailer forms after a whole limit: the closed list of the forms that carry digits or number words and
# are not a number of the print. A citation -- a reference word (_BOUND_REF_WORD: table, figure, fig., panel,
# column, col., row, footnote, note, fn., appendix, section, equation, eq., model, specification, spec.,
# sample, page, p., pp., chapter, line, step, part, item, exhibit, lemma, proposition, theorem, assumption,
# definition, remark, and their plurals) with its designator or designator list (`Table 2`, `Table A2`,
# `Figure 3b`, `Panel B`, `section 3.2`, `equation (5)`, `columns 1-3`, `columns 2, 4 and 6`, `pp. 12-14`),
# bracketed (`(Table 2)`, `(see Table 2, column 3)`) or not, an ordinal word before a reference word (`the
# third column`), a bracketed number list (`[12]`, `[3, 7]`), a bracketed year citation (`(2019)`, `(Smith,
# 2019)`); a year after a preposition (`in 2019`, `since 1990`, `in the 1990s`, `in 2010-19`); a column or
# a count of items (`in column 2`, `in 3 of 4 columns`, `of the 12`); a level (`at the 5% level`, `the 1
# percent level`, `5% significance level`); a footnote mark (a superscript digit run, `0.05¹`, which is
# no decimal digit); a unit word (`percent`, `pp`, `x-axis units`, which carry no digits and need no form).
# Each is read as the form it is and no wider: `1 in 20`, `(and <5)`, `2 cases`, `from 2010 to 2019` match
# none of them
_BOUND_REF_WORD = (r"(?:tables?|figures?|figs?\.?|panels?|columns?|cols?\.?|rows?|footnotes?|notes?|fn\.?|appendix|"
                   r"appendices|sections?|equations?|eqs?\.?|models?|specifications?|specs?\.?|samples?|pages?|pp?\.|"
                   r"chapters?|lines?|steps?|parts?|items?|exhibits?|lemmas?|propositions?|theorems?|assumptions?|"
                   r"definitions?|remarks?)")
# a designator: a number with an optional letter before it and a dotted sub-number (`2`, `A2`, `3b`, `3.2`), a
# capital letter with a dotted sub-number (`B.2`), a capital letter, a Roman numeral, each bracketed or not;
# a designator list joins designators by a dash (a range, `columns 1-3`, `pp. 12-14`) or by a comma, `and`, `&`,
# `or`, `to` or `through`, or by a comma followed by `and`, `&` or `or` (`columns 2, 4 and 6`, `Tables 2 and 3`,
# `Table II and III`, `Tables 2, 3, and 4`, `Tables 2, 3, or 4`). Whether a number joined
# by a comma or a conjunction is a designator of the list or a second limit is the citation rule, read on the
# tokens of the text after the limit (_bound_list_second, below): a second limit when a citation or a mark
# follows it, a designator otherwise
_BOUND_DESIG = (r"(?:\(?[A-Za-z]?[1-9]\d{0,2}(?:\.\d{1,2}){0,2}[a-z]?\)?|\(?[A-Z](?:\.\d{1,2}){1,2}\)?(?![a-z])|"
                r"\(?[A-Z]\)?(?![a-z])|\(?[IVX]+\)?(?![a-z]))")
_BOUND_REF = (r"\b" + _BOUND_REF_WORD + r"\s*" + _BOUND_DESIG
              + r"(?:\s*(?:[-–]\s*" + _BOUND_DESIG + r"|(?:,\s*(?:and|&|or)|,|and|&|or|to|through)\s*" + _BOUND_DESIG + r"))*")
# the citation rule (_bound_list_second), read on the tokens of the text after the limit -- a number (digits with
# dotted sub-numbers, `3.2.1`), a word (letters with inner points or hyphens, a trailing point kept: `cf.`, `Fig.`,
# `pp.`, `B.`, `IV.`), a superscript digit or sign, any other glyph, whitespace skipped: a number joined to a
# designator list by a comma, `and`, `&`, `or`, `to` or `through` is a second limit, and the print reads None, when a
# citation follows it, when it carries a mark no designator carries, when it carries a letter joined after its
# digits under a reference word of the singular (`7k`, `7m`, `7K`, `7b`, `7B`: a letter joined after the digits is a
# label's suffix, `3b`, `3B`, only where a plural reference word -- `Tables`, `Figures`, `columns`, `Panels`, `pp.`,
# `appendices` -- opens a list of labels; after a singular one, `Table 2 and 7k.`, the member is a count with a
# multiplier letter, _bound_cite_list_word and _bound_cite_suffixed), or when anything other than its own list
# membership follows it; otherwise it is a designator of the list and the limit is read. A citation is any text that
# reaches a reference label (_bound_cite_follows); the text between the number and the label is its introduction,
# whatever it is and however long -- words of any kind (`see`,
# `cf.`, `c.f.`, `vid.`, `q.v.`, `resp.`, `ref.`, `cp.`, `sc.`, `N.B.`, `esp.`, `ibid.`, `op. cit.`, `see our`,
# `according to`, `as reported in` and the words after it), punctuation and symbols of any kind (a comma, a semicolon, a
# colon, a slash, an equals sign, a dash of any glyph, a bullet, a middle dot, an ellipsis, `@`, `_`, a ring, a
# tilde, a grave, a diaeresis, a caret, a bracket or quote of any class, opening or closing, nested or not) -- so no
# introduction is listed and none is off a list. A reference label is a reference word (_BOUND_REF_WORD) followed
# by a designator (_bound_cite_label: an optional `(`, then a number of one to three digits with no leading zero and
# up to two dotted sub-numbers with an optional joined letter of either case before and/or after it (`2`, `A2`, `3b`,
# `3B`, `A3b`, `3.2`, `3.2.1`; the letter is an ASCII letter, A-Z or a-z, and no other character: a caseless or
# non-Latin letter after the digits, `7万`, `7億`, `7Β`, `7ǅ`, is no label suffix and the member is a second limit
# under any reference word), a capital letter with a dotted sub-number (`B.2`, `A.1`), a capital letter, a Roman
# numeral, the joined letter after the digits, the capital letter and the Roman numeral each with or without a
# trailing point (`3b.`, `3B.`, `A3b.`, `IV.`, `B.`; the tokenizer keeps a word's trailing point, and the point taken
# with the label is its sentence point), then an optional `)`), or an appendix word (_BOUND_CITE_APPENDIX: `appendix`,
# `appendices`, `supplement`) right after a naming word (_BOUND_CITE_NAMING: `online`, `internet`, `web`,
# `supplementary`, `supplemental`; `the Online Appendix`). A reference word with no label after it (`in the
# Appendix`) is none; a number joined by a dash is a range's end and is never tested. So `less than 5 in Table 2
# and 7 【Table 3】`, `and 7 ("Table 3")`, `and 7 [Table 3]`, `and 7 {Table 3}`, `and 7 ⟨Table 3⟩`, `and 7 （Table
# 3）`, `and 7 <Table 3>`, `and 7 «Table 3»`, `and 7: Table 3`, `and 7 — Table 3`, `and 7 ― Table 3`, `and 7 • Table
# 3`, `and 7 · Table 3`, `and 7 … Table 3`, `and 7 @ Table 3`, `and 7 _ Table 3`, `and 7 ˚ Table 3`, `and 7 ” Table
# 3`, `and 7 » Table 3`, `and 7 (cf. Table 9)`, `and 7 (c.f. Table 9)`, `and 7, e.g. in Table 3`, `and 7 cf. Fig.
# 9`, `and 7 see our Table 3`, `and 7 (op. cit. Table 3)`, `and 7 (N.B. Table 3)`, `or 7 according to Table 3`, `and
# 7 Table 3`, `and 7 in Table A.1`, `and 7 (Appendix B.2)`, `and 7 in Table IV.`, `and 7 in Section 3.2.1`, `in
# Table A.1, 8‰`, `and 17 (in Table 9)`, `and 17 in (Table 9)`, `and 17 as reported in Table 9`, `and 17 in the
# last column of Table 9`, `and 17 as seen in the second column of Table 2`, `and 17 as reported in the Online
# Appendix`, `and 17 as documented in Appendix B`, `and 17 in each column of Table 2`, `in Table 2, 7 in Table 3`,
# `in column 1 and 20 in column 2`, `in Panel A and 4 in Panel B`, `in columns 1-3 and 8 in column 4`, `in columns
# 2 and 3 of Table 1`, `in Tables 2 and 3 in Appendix B`, `in columns 2, 4 and 6 (Table 1)` read None, while `in
# columns 2, 4 and 6`, `in Tables 2 and 3`, `in Table II and III`, `in columns 1-3 in Table 2` (a range), `in Table
# A.1`, `(Appendix B.2)`, `in Table IV.` (a dotted or point-ended label after the limit alone) leave the limit read;
# `less than 5 in Table 2 and 7k.`, `and 7k`, `and 7m.`, `and 7K.`, `and 7M.`, `and 7b.` read None (`Table` is of the
# singular and a letter is joined after the member's digits), as `and 7bn.` does by the member-end rule, while `in
# Tables 2 and 3B`, `in Tables 2 and 3B.`, `in Tables A2 and A3b.`, `in Tables 2 and 3b.`, `in columns 2a and 2b` leave
# the limit read (`Tables` and `columns` are of the plural and open a list of labels).
# A list member's own membership (_bound_cite_member_end) is what may follow it and keep it a designator: the end of
# the text, a join (a comma, `&`, `and`, `or`, `to`, `through`, a dash glyph, or a comma followed by `and`, `&` or
# `or`, the Oxford comma of `Tables 2, 3, and 4`) that another label follows, a sentence mark of the closed list
# _bound_cite_sentence_mark -- a closing bracket (Unicode category Pe), a final quote (Pf), the ASCII point, comma,
# semicolon, colon, exclamation and question marks, and the other forms of those six listed at
# _BOUND_CITE_SENTENCE_MARK_GLYPHS -- or the point the label's own token carries (`3b.`, `3B.`, `A3b.`, `IV.`, `B.`,
# read as its sentence point: `in Tables 2 and 3b.`, `in Tables 2 and 3B.`, `in Tables A2 and A3b.`, `in Tables II and
# IV. The` leave the limit read as `in Tables 2 and 3.` does); anything else after the member makes it a second limit -- a word of any
# kind, among them a unit, currency or count word (`and 7 USD in Table 3`, `and 7 years in Table 3`, `and 7 MPG in
# Table 3`, `and 7 trades in Table 3`, `and 7bn in Table 3`, `less than 5 and 7 USD in Table 3`, `and 7 USD`, `and 7
# years`, `and 7 CHF`, `and 7bn`, `and 7 dollars`, `and 7 firms`), a connective (`and 7 in the sample`, `in Tables 2
# and 3 in the Appendix`, `in Tables 2 and 3 respectively`, `in Tables 2 and 3 and significant`), an opening bracket
# (`in Tables 2 and 3 (2019)`), a dash with no label after it, a symbol, a digit, any other punctuation character
# (`in Tables 2 and 3 #`, `in Tables 2 and 3 ##`, `in Tables 2 and 3 @`, `in Tables 2 and 3 &`, `in Tables 2 and 3 /`,
# `in Tables 2 and 3 §`, `in Tables 2 and 3 †`, `in Tables 2 and 3 %`, `in Tables 2 and 3 *`; a punctuation character
# of category Po that is no sentence mark, `in Tables 2 and 3٪`, `in Tables 2 and 3⁎`, `in Tables 2 and 3⸸`, `in
# Tables 2 and 3‵`, and one standing before a connective or a unit word, `in Table 2 and 7 • years`, `and 7 & years`,
# `and 7٪ in the sample`, alike) -- so each of these
# reads None, as do a bracketed citation after the last member (`in Tables 2 and 3 (Smith 2019)`: an opening bracket)
# and a reference phrase after it (`in Tables 2 and 3 of Appendix B.2`: the word `of`, and a member a citation follows),
# the rule's stated cost, while `in Tables 2 and 3.`, `in Tables 2 and 3, respectively`, `(Tables 2 and 3)`, `in Tables 2 and 3;
# the`, `in Tables 2 and 3”`, `in Tables 2 and 3!`, `in Tables 2 and 3?`, `in Tables 2 and 3。`, `in Tables 2 and 3，`,
# `in Tables 2, 3 and 4-6`, `in Tables 2, 3, and 4`, `in Tables 2 and 3b.`, `(see Table 2, column 3)` leave the limit
# read. The marks no designator carries
# (_bound_cite_mark), each after any whitespace: a symbol character -- one of the Unicode general categories Sm,
# the mathematical symbols (`∗`, `±`, `×`, `≤`, `∞`, `⁺`, `⁻`), Sc, the currency signs (`€`, `$`, `£`, `¥`, `₹`),
# So, the other symbols (`°`, `℃`, `℉`, `©`, `★`), or Sk, the modifier symbols (`˚`, `˜`, `` ` ``, `¨`, `^`), other than a
# dash glyph of _DASH_GLYPHS (a range's join) -- an ordinal indicator (`º`, `ª`),
# a percent or per-mille sign (`%`, `％`, `‰`, `‱`, `﹪`), a star (`*`), a dagger (`†`, `‡`), a section (`§`) or
# pilcrow (`¶`) sign, a prime (`′`, `″`, `‴`, `⁗`), a superscript digit or sign (_SUPERSCRIPT_DIGITS, `⁺`, `⁻`); a
# degree-unit form (`°C`, `°F`) is read at its degree sign; a unit word of the percent and point families (`percent`,
# `per cent`, `pct`, `pp`, `p.p.`, `percentage`, `basis`, `bp`, `bps`, `log`, `standard`, `SD`, `SE`, `s.d.`,
# `s.e.`, `point(s)`, `unit(s)`); and an exponent letter joined to the digits with its sign and digit (`and 7% in
# Table 3`, `and 7 % in Table 3`, `and 7 ％ in Table 3`, `and 7.5% in Table 3`, `and 7*** in Table 3`, `and 7∗ in
# Table 3`, `and 7° in Table 3`, `and 7°C in Table 3`, `and 7′ in Table 3`, `and 7€ in Table 3`, `and 7¹ in Table
# 3`, `and 7 percent in Table 3`, `and 7 pp`, `and 7e-3 in Table 3` read None)
_BOUND_CITE_TOKEN_RE = re.compile(r"(?P<num>\d+(?:\.\d+)*)|(?P<word>" + _BOUND_WORD + r"\.?)"
                                  r"|(?P<sup>[" + _SUPERSCRIPT_DIGITS + r"\u207b\u207a])|(?P<other>\S)")
_BOUND_CITE_REF_WORD_RE = re.compile(r"(?i)" + _BOUND_REF_WORD + r"$")
_BOUND_CITE_LABEL_NUM_RE = re.compile(r"[1-9]\d{0,2}(?:\.\d{1,2}){0,2}$")
# the one letter a label carries before or after its digits, or alone: an ASCII letter (A-Z, a-z) and no other
# character -- not a caseless or non-Latin letter (`7万`, `7億`, `7Β` (Greek), `7ǅ` are no label suffix and make the
# member a second limit)
_BOUND_CITE_LETTER_RE = re.compile(r"[A-Za-z]\.?$")
_BOUND_CITE_ROMAN_RE = re.compile(r"(?=[IVXLCDM]+$)M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})$"
                                  r"|(?=[ivxlcdm]+$)m{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})$")
_BOUND_CITE_SEPS = frozenset(("and", "or", "to", "through"))
# the reference words of the plural, which open a list of labels (_bound_cite_list_word): every plural of
# _BOUND_REF_WORD ends in `s` (`tables`, `figs.`, `cols.`, `eqs.`, `specs.`, `appendices`) but `pp.`
_BOUND_CITE_LIST_WORDS_EXTRA = frozenset(("pp",))
_BOUND_CITE_NAMING = frozenset(("online", "internet", "web", "supplementary", "supplemental"))
_BOUND_CITE_APPENDIX = frozenset(("appendix", "appendices", "supplement"))
# a list member's number with the exponent form (`7e-3`) or with a unit word of the percent and point families
# after it (`7 percent`, `7 pp`); a mark glyph is read by _bound_cite_mark on the character after the number
_BOUND_CITE_MARK_RE = re.compile(
    r"(?i)\(?[A-Za-z]?\d+(?:\.\d+)?[eE][-+" + _DASH_GLYPHS + r"]?\d"
    r"|\(?[A-Za-z]?\d+(?:\.\d+)*[a-z]?\)?\s*"
    r"(?:percent|per\s+cent|pct|pp|p\.p\.|percentage|basis|bps?|log|standard|sd|se|s\.d\.|s\.e\.|points?|units?)(?![a-z])")
_BOUND_CITE_MARK_NUM_RE = re.compile(r"\(?[A-Za-z]?\d+(?:\.\d+)*[A-Za-z]?\)?\s*")
# the mark glyphs outside the symbol categories: the percent and per-mille signs, the star, the daggers, the
# section and pilcrow signs, the primes, the superscript digits and signs, the ordinal indicators
_BOUND_CITE_MARK_GLYPHS = frozenset("%\uff05\u2030\u2031\ufe6a*\u2020\u2021\u00a7\u00b6\u2032\u2033\u2034\u2057\u207b\u207a\u00ba\u00aa"
                                    + _SUPERSCRIPT_DIGITS)
# the Unicode general categories of a mark: Sm, Sc, So and Sk
_BOUND_CITE_MARK_CATEGORIES = frozenset(("Sm", "Sc", "So", "Sk"))
# the sentence marks that end a list member's membership, a closed list (_bound_cite_sentence_mark): a character of
# the Unicode general category Pe (a closing bracket: `)`, `]`, `}`, `）`, `】`, `』`) or Pf (a final quote: `”`, `’`,
# `»`, `›`), or one of the glyphs below -- the ASCII point, comma, semicolon, colon, exclamation and question marks
# (`.`, `,`, `;`, `:`, `!`, `?`) and the other forms of those six: the fullwidth forms (U+FF0E `．`, U+FF0C `，`,
# U+FF1B `；`, U+FF1A `：`, U+FF01 `！`, U+FF1F `？`), the small forms (U+FE52 `﹒`, U+FE50 `﹐`, U+FE54 `﹔`, U+FE55 `﹕`,
# U+FE57 `﹗`, U+FE56 `﹖`), the ideographic full stop and comma (U+3002 `。`, U+3001 `、`) and their halfwidth forms
# (U+FF61 `｡`, U+FF64 `､`), the inverted exclamation and question marks (U+00A1 `¡`, U+00BF `¿`), the Arabic comma,
# semicolon and question mark (U+060C `،`, U+061B `؛`, U+061F `؟`) and the Greek question mark (U+037E `;`). No other
# character is a sentence mark: any other character of category Po (`#`, `@`, `%`, `&`, `*`, `/`, `\`, `'`, `"`, `§`,
# `†`, `‰`, `…`, `·`, `•`), a symbol, a digit or a letter after a list member makes it a second limit
_BOUND_CITE_SENTENCE_MARK_CATEGORIES = frozenset(("Pe", "Pf"))
_BOUND_CITE_SENTENCE_MARK_GLYPHS = frozenset(".,;:!?"
                                             "\uff0e\uff0c\uff1b\uff1a\uff01\uff1f"
                                             "\ufe52\ufe50\ufe54\ufe55\ufe57\ufe56"
                                             "\u3002\u3001\uff61\uff64"
                                             "\u00a1\u00bf"
                                             "\u060c\u061b\u061f"
                                             "\u037e")


def _bound_cite_sentence_mark(s):
    """Whether the one-character token `s` is a sentence mark of the closed list that ends a list
    member's membership: a closing bracket (Unicode category Pe), a final quote (Pf), or a glyph of
    _BOUND_CITE_SENTENCE_MARK_GLYPHS (the ASCII `.`, `,`, `;`, `:`, `!`, `?` and the fullwidth, small,
    ideographic, halfwidth, inverted, Arabic and Greek forms of those six listed there)."""
    return s in _BOUND_CITE_SENTENCE_MARK_GLYPHS or unicodedata.category(s) in _BOUND_CITE_SENTENCE_MARK_CATEGORIES


def _bound_cite_mark(rest, pos):
    """Whether the list member's number at `rest[pos:]` carries a mark no designator carries: after
    the number (an optional `(`, an optional letter, the digits with dotted sub-numbers, an optional
    joined letter, an optional `)`) and any whitespace, a character of the Unicode general category
    Sm (a mathematical symbol: `∗`, `±`, `×`, `≤`), Sc (a currency sign: `€`, `$`, `£`), So (an
    other symbol: `°`, `℃`, `©`, `★`) or Sk (a modifier symbol: `˚`, `˜`, `` ` ``, `¨`, `^`), the
    categories of _BOUND_CITE_MARK_CATEGORIES, other than a dash glyph of _DASH_GLYPHS, or a glyph of
    _BOUND_CITE_MARK_GLYPHS (a percent or per-mille sign, a star, a dagger, a section or pilcrow sign,
    a prime, a superscript digit or sign, an ordinal indicator `º` or `ª`); or the number with an
    exponent letter, its sign and digit
    joined, or with a unit word of the percent and point families after it (_BOUND_CITE_MARK_RE). A
    degree-unit form (`°C`, `°F`) is read at its degree sign."""
    if _BOUND_CITE_MARK_RE.match(rest, pos):
        return True
    m = _BOUND_CITE_MARK_NUM_RE.match(rest, pos)
    if m is None or m.end() >= len(rest):
        return False
    ch = rest[m.end()]
    return ch in _BOUND_CITE_MARK_GLYPHS or (ch not in _DASH_GLYPHS and unicodedata.category(ch) in _BOUND_CITE_MARK_CATEGORIES)


def _bound_cite_list_word(s):
    """Whether the reference word token `s` is of the plural (`Tables`, `Figures`, `Figs.`, `columns`,
    `cols.`, `Panels`, `pp.`, `appendices`), the form that opens a list of labels: the word with
    its trailing point taken off and its ASCII capitals folded ends in `s`, or is one of
    _BOUND_CITE_LIST_WORDS_EXTRA (`pp`); `Table`, `Fig.`, `column`, `Panel`, `p.`, `fn.`,
    `appendix` are of the singular."""
    w = s.rstrip(".").translate(_BOUND_ASCII_LOWER)
    return w.endswith("s") or w in _BOUND_CITE_LIST_WORDS_EXTRA


def _bound_cite_suffixed(toks, j, end):
    """Whether the designator at tokens j to end - 1 (one _bound_cite_label read) carries a letter
    joined after its digits: a number token with a one-letter word token joined to it (`7k`,
    `7m`, `7K`, `7b`, `3b`, `3B`, `A3b`; the letter's trailing point is its sentence point,
    `7k.`; an ASCII letter, _BOUND_CITE_LETTER_RE). A letter before the digits alone (`A2`,
    `b3`) is not one."""
    for k in range(j, end - 1):
        if (toks[k][0] == "num" and toks[k + 1][0] == "word" and toks[k + 1][2] == toks[k][3]
                and _BOUND_CITE_LETTER_RE.match(toks[k + 1][1])):
            return True
    return False


def _bound_cite_label(toks, j):
    """The index after the designator (a reference label) that starts at token j, or None: an
    optional `(`, then a number of one to three digits with no leading zero and up to two dotted
    sub-numbers with an optional joined letter of either case before and/or after it (`2`, `A2`,
    `3b`, `3B`, `A3b`, `3.2`, `3.2.1`), a capital letter with a dotted sub-number (`B.2`, `A.1`: the
    word token `B.` -- the tokenizer keeps a word's trailing point -- and the number joined to its
    point), a capital letter, a Roman numeral, the joined letter after the digits, the capital letter
    and the Roman numeral each with or without a trailing point (`3b.`, `3B.`, `A3b.`, `B.`, `IV.`,
    read with the point taken off; the point taken with the label is its sentence point,
    _bound_cite_member_end); then an optional `)`. The letter, joined or alone, is an ASCII letter
    (_BOUND_CITE_LETTER_RE: A-Z, a-z) and no other character: a caseless or non-Latin letter after
    the digits (`7万`, `7Β`, `7ǅ`) is no label suffix, and the token is then no designator."""
    n = len(toks)
    if j < n and toks[j][0] == "other" and toks[j][1] == "(":
        j += 1
    if j >= n:
        return None
    kind, s, lo, hi = toks[j]
    letter = kind == "word" and _BOUND_CITE_LETTER_RE.match(s) is not None
    if (letter and j + 1 < n and toks[j + 1][0] == "num" and toks[j + 1][2] == hi
            and _BOUND_CITE_LABEL_NUM_RE.match(toks[j + 1][1])):
        j += 1                              # `A2`, `b2`, `B.2` (the letter before the number, joined to it or to its point)
        kind, s, lo, hi = toks[j]
    if kind == "num":
        if not _BOUND_CITE_LABEL_NUM_RE.match(s):
            return None
        j += 1
        if j < n and toks[j][0] == "word" and toks[j][2] == hi and _BOUND_CITE_LETTER_RE.match(toks[j][1]):
            j += 1                          # `3b`, `3B`, `A3b`; `3b.`, `3B.`, `A3b.` (the letter's trailing point is the sentence point)
    elif letter and s.rstrip(".").isupper():
        j += 1                              # `B`, `B.`
    elif kind == "word" and _BOUND_CITE_ROMAN_RE.match(s.rstrip(".")):
        j += 1
    else:
        return None
    if j < n and toks[j][0] == "other" and toks[j][1] == ")":
        j += 1
    return j


def _bound_cite_follows(toks, j):
    """Whether a citation follows the designator that ends before token j: any run of tokens, of
    any length and any content (words, dotted abbreviations, punctuation, symbols, brackets and
    quotes of any class, opening or closing -- the introduction, which no list bounds), that
    reaches a reference label -- a reference word (_BOUND_CITE_REF_WORD_RE) with a designator
    after it (_bound_cite_label), or an appendix word (_BOUND_CITE_APPENDIX) right after a naming
    word (_BOUND_CITE_NAMING)."""
    n = len(toks)
    for k in range(j, n):
        if toks[k][0] != "word":
            continue
        s = toks[k][1]
        if _BOUND_CITE_REF_WORD_RE.match(s) and _bound_cite_label(toks, k + 1) is not None:
            return True
        w = s.rstrip(".").translate(_BOUND_ASCII_LOWER)
        if (w in _BOUND_CITE_APPENDIX and k > j and toks[k - 1][0] == "word"
                and toks[k - 1][1].rstrip(".").translate(_BOUND_ASCII_LOWER) in _BOUND_CITE_NAMING):
            return True
    return False


def _bound_cite_join_end(toks, k):
    """The index of the token after the join at token k: k + 1, or k + 2 when the join is a comma
    followed by `and`, `&` or `or` (the Oxford comma: `Tables 2, 3, and 4`)."""
    k1 = k + 1
    if (toks[k][0] == "other" and toks[k][1] == "," and k1 < len(toks)
            and ((toks[k1][0] == "word" and toks[k1][1].translate(_BOUND_ASCII_LOWER) in _BOUND_CITE_SEPS)
                 or (toks[k1][0] == "other" and toks[k1][1] == "&"))):
        k1 += 1
    return k1


def _bound_cite_member_end(toks, j):
    """Whether what follows a list member whose label ends before token j is the member's own
    list membership: nothing (the end of the text), a join -- a comma, `&`, `and`, `or`, `to`,
    `through` or a dash glyph, or a comma followed by `and`, `&` or `or` (the Oxford comma) --
    that another label follows (_bound_cite_label), a sentence mark of the closed list
    (_bound_cite_sentence_mark: a closing bracket, a final quote, the ASCII point, comma,
    semicolon, colon, exclamation and question marks and the other forms of those six), or the
    point the label's own token carries (`3b.`, `IV.`, `B.`: the tokenizer keeps a word's
    trailing point, and the point taken with the label is its sentence point, so `in Tables 2
    and 3b.` and `in Tables II and IV. The` leave the limit read as `in Tables 2 and 3.` does).
    Anything else after the member -- a word of any kind (a unit, currency or count word,
    `USD`, `years`, `MPG`, `trades`, `bn`, a connective, `in`, `of`, `respectively`, a
    reference word with no label), an opening bracket or quote, a dash with no label after
    it, a symbol, a digit, any other punctuation character (`#`, `@`, `&`, `/`, `§`, `†`, `%`,
    `*`, `٪`, `⁎`, `⸸`, `‵`) -- is not, and the member is then a second limit."""
    n = len(toks)
    if j > 0 and toks[j - 1][0] == "word" and toks[j - 1][1].endswith("."):
        return True                         # the label's own trailing point (`3b.`, `IV.`, `B.`) is the sentence point
    if j >= n:
        return True
    kind, s = toks[j][0], toks[j][1]
    if kind == "other" and (s == "-" or s in _DASH_GLYPHS or s in ",&"):
        if _bound_cite_label(toks, _bound_cite_join_end(toks, j)) is not None:
            return True
        return _bound_cite_sentence_mark(s)
    if kind == "word" and s.translate(_BOUND_ASCII_LOWER) in _BOUND_CITE_SEPS:
        return _bound_cite_label(toks, j + 1) is not None
    return kind == "other" and _bound_cite_sentence_mark(s)


def _bound_list_second(rest):
    """The citation rule: whether the text after a whole limit holds a designator list (a
    reference word, a designator, then designators joined by a dash, a comma, `and`, `&`, `or`,
    `to` or `through`, or by a comma followed by `and`, `&` or `or`, the Oxford comma) one of
    whose comma- or conjunction-joined members is a second limit -- a
    number that a citation follows (_bound_cite_follows), that carries a mark no designator
    carries (_bound_cite_mark), that carries a letter joined after its digits under a reference
    word of the singular (`Table 2 and 7k.`, `and 7m`, `and 7K.`, `and 7b.`: a count with a
    multiplier letter; under a plural one, `Tables 2 and 3B`, `columns 2a and 2b`, `Tables 2
    and 7k.`, the letter is a label's suffix and the member a designator of the list of labels;
    _bound_cite_list_word, _bound_cite_suffixed), or that anything other than its own list
    membership follows (_bound_cite_member_end: the end of the text, a join with another label,
    a sentence mark); a dash-joined member is a range's end and is not tested."""
    toks = [(m.lastgroup, m.group(), m.start(), m.end()) for m in _BOUND_CITE_TOKEN_RE.finditer(rest)]
    n = len(toks)
    i = 0
    while i < n:
        j = _bound_cite_label(toks, i + 1) if toks[i][0] == "word" and _BOUND_CITE_REF_WORD_RE.match(toks[i][1]) else None
        if j is None:
            i += 1
            continue
        singular = not _bound_cite_list_word(toks[i][1])
        k = j
        while k < n:
            kind, s = toks[k][0], toks[k][1]
            if kind == "other" and (s == "-" or s in _DASH_GLYPHS):
                j2 = _bound_cite_label(toks, k + 1)
                if j2 is None:
                    break
                k = j2
                continue
            if (kind == "other" and s in ",&") or (kind == "word" and s.translate(_BOUND_ASCII_LOWER) in _BOUND_CITE_SEPS):
                k1 = _bound_cite_join_end(toks, k)
                j2 = _bound_cite_label(toks, k1)
                if j2 is None:
                    break
                if (_bound_cite_mark(rest, toks[k1][2]) or (singular and _bound_cite_suffixed(toks, k1, j2))
                        or _bound_cite_follows(toks, j2) or not _bound_cite_member_end(toks, j2)):
                    return True
                k = j2
                continue
            break
        i = k
    return False


# the trailer forms; a bracketed year citation may carry a page or a citation after the year (`(Smith 2019,
# p. 4)`, `(Smith, 2019, pp. 12-14)`); a year after `by`, `until`, `till`, `through`, `before` or `after` is no
# trailer when a conjunction stands before the preposition (`more than 1500 and by 2000` is a second limit and
# reads None; `in 2010 and in 2019` stands); `of the N` is a count of items except after `instead` or `out`
# (`less than 5 instead of the 7`, `1 out of the 20` read None)
_BOUND_TRAILER_RE = re.compile(
    r"(?i)\((?:(?:see|also|cf\.|in|of|the)\s+)*" + _BOUND_REF + r"(?:\s*(?:,|;|and|&)\s*(?:the\s+)?" + _BOUND_REF + r")*\)"
    r"|" + _BOUND_REF
    + r"|\b(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last|final|next|previous|preceding|following)"
      r"\s+" + _BOUND_REF_WORD + r"\b"
    + r"|\[\d+(?:\s*[,–-]\s*\d+)*\]"
    + r"|\([^()\d]*(?:1[5-9]|20)\d\d[a-z]?(?:\s*,\s*" + _BOUND_REF + r")?\)"
    + r"|\b(?:in|for|since|during|from|as\s+of|year|(?<!and )(?<!or )(?<!& )(?<!nor )(?:by|until|till|through|before|after))"
      r"\s+(?:the\s+)?(?:1[5-9]|20)\d\d(?:s|[a-z]|[-–/]\d{2,4})?\b"
    + r"|\b(?:in|for|across|within)\s+\d+\s+of\s+(?:the\s+)?\d+\s+[a-z]+"
    + r"|(?<!instead )(?<!out )\bof\s+the\s+\d+\b(?!\s*(?:%|percent))"
    + r"|\b(?:at\s+)?(?:the\s+)?\d+(?:\.\d+)?\s*(?:%|percent|per\s+cent)\s+(?:significance\s+|confidence\s+)?levels?\b")
# a second number after a whole limit, in any form and after any connective, outside the trailer forms: a
# decimal digit (a rate `1 in 20`, `1 per 1,000`, `1 out of 20`; a power `10 raised to -5`, `10 to minus
# 5`; a range `5 to 10`, `5 through 10`, `5 ± 1`; a comma list `0.05, 0.01 and 0.001`; a number after `and`,
# `or`, `but`, `&`, `and/or`, `nor`, `plus`, `versus`, `vs.`, `to`, `through`, `while`, `yet`, `whereas`,
# `for ... and ...`; a bracketed symbol form `(and <5)`; a later conjunction `(Table 2) and <0.01`; a digit
# of any script -- a decimal digit of any script, a fullwidth digit, U+FF10-U+FF19, a circled, parenthesised
# or dotted digit, U+2460-U+249B, U+24EA-U+24FF, U+2776-U+2793: `and ７`, `and ⑦`, `and ⑶`; a superscript or
# subscript digit, U+00B9, U+00B2, U+00B3, U+2070-U+2079, U+2080-U+2089, standing apart from the limit and from
# a designator's digits -- after whitespace, a comma or `&` (_BOUND_SUBSUP_NUMBER_RE, read on the text after the
# limit before the trailer forms are taken out, from its second character): `and ₇ in Table 3`, `and ³`, `, ₇`,
# `in Table 2 ¹`, while one joined to the limit or to a designator, `0.05¹`, `1.2 million¹`, `Table 2¹`, is a
# footnote mark), a
# worded number (`five`, `twenty`, `hundred`, `half`, `a half`, `minus three`, `dozens`, `millions`), a
# multiplier or power word (`times`, `fold`, `squared`, `cubed`, `raised`, `power`), `plus`, `minus`, `±`
# or `×`, a vulgar fraction glyph (`½`, U+00BC-U+00BE and U+2150-U+215E), a Roman numeral glyph (`Ⅻ`,
# U+2160-U+2188), an ASCII Roman numeral of two or more letters, all capitals or all lowercase, after `and`,
# `&`, `or`, `to` or `through` (`and XII`, `and xii`; elsewhere capitals are an abbreviation, `CI`, not a
# number), and the words `twice`, `double`,
# `thrice`, `couple`, `hundredth`, `millionth`, `googol`, `nil`, `naught`, `nought`, `none`, `score`, `gross`,
# `myriad` and their plurals `couples`, `doubles`, `googols`, `nils`, `naughts`, `noughts`, `scores`, `grosses`,
# `myriads` (`and twice that`, `and a couple`, `and a hundredth`, `one-millionth`, `and nil`, `and a myriad`,
# `and scores`); the number words are the list _BOUND_WORDED_WORDS and the words named here, no other. A fraction
# slash (U+2044 `⁄`, U+2215 `∕`) after the limit is a fraction's bar and a second number: a mixed number written with
# superscript and subscript digits, `5⁷⁄₈`, `5 ⁷⁄₈`, is the limit, a footnote-form numerator and the bar, and reads
# None as `5½` (the vulgar glyph) and `5 7⁄8` (a digit) do; a subscript or superscript digit joined after a slash of
# any form (`/`, `⁄`, `∕`) is a fraction's denominator and a number (_BOUND_SUBSUP_NUMBER_RE: `5⁷/₈`), while one
# joined to the limit, `0.05¹`, `0.05¹²`, `1.2 million¹`, stays a footnote mark. Any
# of them refuses the print, whatever stands between it and the
# limit. A number word joined by a hyphen to a word is a compound word, not a number (`two-sided`,
# `one-tailed`, `half-life`, `double-digit`), unless the hyphen's tail is itself a number word (`two-thirds`,
# `twenty-five`, `two-fold`, `one-millionth`)
_BOUND_SECOND_NUMBER_RE = re.compile(
    r"(?i)\d|[±×⁄∕]|[¼-¾⅐-⅞Ⅰ-ↈ" + _CIRCLED_DIGITS + r"]"
    r"|(?:\b(?:and|or|to|through)|&)\s+(?-i:(?=[IVXLCDM]{2,}\b)M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})(?![A-Za-z])"
    r"|(?=[ivxlcdm]{2,}\b)m{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})(?![A-Za-z]))\b"
    r"|(?<![a-z])" + _BOUND_WORDED_WORDS[:-3]
    + r"|dozens|hundreds|thousands|millions|billions|trillions|couples|doubles|googols|nils|naughts|noughts|scores|grosses|myriads"
    r"|times|[a-z]*fold|squared|cubed|raised|power|plus|minus)(?![a-z]|-[a-z])")
_BOUND_SUBSUP_NUMBER_RE = re.compile(r"(?<![^\s,&/⁄∕])[" + _SUPERSCRIPT_DIGITS + _SUBSCRIPT_DIGITS + r"]")
_QUAL_SIGN = {"positive": lambda x: x > 0, "negative": lambda x: x < 0, "zero": lambda x: x == 0,
              "nonnegative": lambda x: x >= 0, "nonpositive": lambda x: x <= 0}
_QUAL_P_RE = re.compile(r"^\s*p\s*(<|<=|≤)\s*(0?\.\d+|\d+(?:\.\d+)?)\s*(%)?\s*$")


def _bound_words_marked(text):
    """Whether a text (its ASCII capitals folded to lowercase for the word tests, no other
    character changed) holds a negation marker: a word of _BOUND_MARKER_WORDS (a possessive
    of one, `nobody's`, holds the word before its mark), a contraction's `n't` with a run of
    one or more characters other than an ASCII letter or digit between the `n` and the `t`,
    one of them no whitespace (_BOUND_NT_RE: `needn't`, `neednʽt`, `mightnˈt`, `needn''t`,
    `isn''''t` -- a run of four or more after a stem the grammar consumes under a shorter
    one, `Isn't` -- a capitalised stem, which the grammar never consumes), the same with
    whitespace alone after a listed stem read on the text as written (_BOUND_NT_SPACE_RE: the
    stem in lowercase or in capitals, `needn t`, `ain t`, `ISN T`, or capitalised where no
    word stands before it, `Isn t`; `the mean t`, `the Shan t` hold none), or that `n't`
    written apart from its stem as the word `n`, a run of such characters of any length or
    none, and `t` (`need n't`, `ai n't`, `need nt`, `is n''''t`): the grammar consumes the
    separated form (up to three characters) after one of its own
    stems (`is n't`, cut off before this test), and after any other word it is a marker
    alike."""
    folded = text.translate(_BOUND_ASCII_LOWER)
    if _BOUND_NT_RE.search(folded) or _BOUND_NT_SPACE_RE.search(text):
        return True
    return any(w in _BOUND_MARKER_WORDS for w in _BOUND_TOKEN_RE.findall(folded))


def _bound_marker(text, lo, hi, consumed):
    """Whether the clause before an operator phrase -- `text[lo:hi]`, from the previous
    phrase's limit (or the start) to the phrase, after the negation the grammar consumed is
    cut off -- holds a negation marker. The clause runs from the last semicolon, colon, bar or
    sentence point in it (_BOUND_CLAUSE_RE, read on the text so the point sees the capital
    letter after it), with every bracketed group closed inside it left out
    (_BOUND_BRACKET_GROUP_RE); it is marked when one of its words is a marker
    (_bound_words_marked) or a bare `0` (`0 estimates above 5`, _BOUND_ZERO_RE); when the
    grammar consumed a negation and the word before it is `or` (`whether or not above 0.05`),
    which refuses alike; and when a number and a conjunction end it (`3 or less than 5`), which
    refuses alike."""
    cuts = [x.end() for x in _BOUND_CLAUSE_RE.finditer(text, lo) if x.end() <= hi]
    clause = text[(cuts[-1] if cuts else lo):hi]
    clause = _BOUND_BRACKET_GROUP_RE.sub(" ", clause)
    words = _BOUND_TOKEN_RE.findall(clause.translate(_BOUND_ASCII_LOWER))
    if consumed and words and words[-1] == "or":
        return True
    if _BOUND_NUMBER_THEN_CONJ_RE.search(clause) or _BOUND_ZERO_RE.search(clause):
        return True
    return _bound_words_marked(clause)


def _bound_second(rest):
    """Whether the text after a whole limit holds a second number or a negation marker: a
    designator list with a comma- or conjunction-joined member that a citation follows or that
    carries a mark no designator carries is a second limit (the citation rule,
    _bound_list_second); else the trailer forms (_BOUND_TRAILER_RE, the closed list) are taken
    out, then any decimal digit, number word, fraction or Roman numeral glyph, fraction slash
    (U+2044, U+2215: `5⁷⁄₈` is a mixed number, a second number joined to the limit), multiplier or
    power word, `plus`, `minus`, `±` or `×` left (_BOUND_SECOND_NUMBER_RE) is a second number,
    as is a superscript or subscript digit standing apart from the limit and from a
    designator's digits or joined after a slash of any form (_BOUND_SUBSUP_NUMBER_RE, read from
    the second character of the text after the limit: `and ₇`, `and ³`, `in Table 2 ¹`, `5⁷/₈`;
    `1.2 million¹` and `Table 2¹` are footnote marks),
    and any marker word (_BOUND_MARKER_WORDS, a possessive of one, a contraction's `n't`) is a
    negation; either refuses the print."""
    if _bound_list_second(rest):
        return True
    left = _BOUND_TRAILER_RE.sub(" ", rest)
    if _BOUND_SECOND_NUMBER_RE.search(left) or _BOUND_SUBSUP_NUMBER_RE.search(rest, 1):
        return True                         # the search from position 1: a glyph joined to the limit is its footnote mark
    return _bound_words_marked(rest)


def read_bound(text):
    """A printed bound as (operator, limit): the `printed_parsed` form (`<20.0`, `>=0.5`,
    `<1e-13,`) or the article's words (`less than 20 percent`, `above 0.5`, `at most 3`);
    None when the text states no bound this reader knows, or states one the grammar cannot
    read whole. One grammar reads the word form (_BOUND_WORD_RE):
    `[negation [to] [be | being | been] [adverb [adverb]]] [inclusion] operator-phrase [or equal to] limit`.
    The operator phrase states `<` (less than, fewer than, smaller than, below, under), `>`
    (more than, greater than, larger than, above, over, exceeds), `<=` (at most, up to) or
    `>=` (at least); an inclusion mark -- `at or`, `equal to or`, `equal or` or `same as or`
    before the phrase, `or equal to` after it -- makes a strict operator inclusive (`at or
    below`, `equal to or less than`, `same as or less than` and `less than or equal to` are
    `<=`, `at or above`, `equal or above` and `greater than or equal to` are `>=`); a negation
    before the phrase (`no`, `not`, `never`, `nor`, `neither`, `cannot`, `not, however,`, the
    contractions `doesn't`, `didn't`, `don't`, `can't`, `won't`, `isn't`, `wasn't`, `aren't`,
    `weren't`, `hasn't`, `haven't`, `hadn't`, `couldn't`, `shouldn't`, `wouldn't`, `mustn't`,
    `shan't` with any one to three characters other than an ASCII letter or digit as the
    apostrophe (a space among them) -- U+0027, U+2019, U+02BC, U+2032, U+2018, U+00B4, U+0060, U+FF07, U+02B9,
    U+201B, U+02BB, U+02BD, U+02C8, U+055A, U+A78C, U+2035, U+1FBD, U+02CA, a doubled or split
    apostrophe (`isn''t`, `isn' t`, `isn 't`) and every other such character alike; a run of
    four or more is no contraction the grammar consumes and refuses the print by the marker
    rule (`isn''''t above 5` reads none, never `>5`); the class is exact, read with no case
    folding, so U+0130 and U+212A are characters of it; the stem is written in lowercase or
    in capitals (`isn't`, `ISN'T`), and a capitalised word -- an ASCII capital with lowercase
    letters after it -- is never a contraction stem, so `Isn't above 5`, `Shan't above 5` and
    `Isn t above 5` refuse (the `n't` after it is a marker) and `the Shan t above 2`, `the
    Haven t above 2` read their operator (a name before `t`), none of them the complement --
    the same contractions written apart from their stem (the stem,
    whitespace, `n`, up to three such characters, and `t`: `is n't above`, `do n't exceed`,
    `ca n't exceed`, `is nt above` read the complement; after a word that is not one of
    the stems the separated `n't` is a marker the grammar does not consume, `need n't
    exceed 5`, and the print reads none, never the plain operator) -- or `does`, `do`,
    `did`, `can`, `could`,
    `will`, `would`, `should`, `must`,
    `shall`, `is`, `was`, `are`, `were`, `has`, `have`, `had` with `not`, followed or not by
    `to`, by `be`, `being` or `been`, and by up to two of the adverbs `strictly`,
    `significantly`, `statistically`, `reliably`, `quite`, `even`, `ever`, `always`, `any`,
    `longer`) reads the complement (`not less than`, `no fewer than`, `not below`, `is not
    strictly less than`, `not quite less than`, `no longer below`, `weren't below` are `>=`;
    `no more than`, `not greater than`, `isn't above`, `could not be above`, `doesn't exceed`,
    `couldn't exceed`, `not to exceed`, `has not been above`, `not being above`, `cannot be
    any greater than`, `not, however, above`, `nor greater than`, `not significantly greater
    than` are `<=`; `not less than or equal to` is `>`). A negation marker the grammar did not
    consume refuses the print, never the plain operator: the closed list `not`, `no`, `none`,
    `never`, `nor`, `neither`, `hardly`, `rarely`, `scarcely`, `seldom`, `unlikely`, `fail`,
    `fails`, `failed`, `failing`, `unable`, `without`, `cannot`, `nothing`, `nowhere`,
    `nobody`, `zero`, `impossible`, `refuse`, `refuses`, `refused`, `declined`, `lacks`,
    `denies`, `few`, `nevermore`, `false`, `nary`, the modals `may` and `might`, the range
    word `between`, the contractions written with no apostrophe (`doesnt`, `dont`, `didnt`,
    `cant`, `wont`, `isnt`, `wasnt`, `arent`, `werent`, `hasnt`, `havent`, `hadnt`,
    `couldnt`, `shouldnt`, `wouldnt`, `mustnt`, `shant`, `neednt`, `mightnt`, `aint`), a
    possessive of a listed word (`nobody's`), any word ending in `n`, a run of one or more
    characters other than an ASCII letter or digit with one of them no whitespace, and `t`
    (`needn't`, `neednʽt`, `needn''t`, `isn''''t`, `Isn't`), a stem of the contractions or
    `need`, `might`, `ai`, in lowercase or in capitals, with `n`, whitespace alone and `t`
    (`needn t`, `ain t`, `ISN T`), the same capitalised where no word stands before it (`Isn
    t above 5`, `exceeds 5, Isn t it`; after another word whitespace and `t` is no
    contraction: `the mean t above 2`, `a median t below -1.96`, `the Hansen t above 2`, `the
    Shan t above 2`, `the Haven t above 2` read their operator), the word `n` followed by a
    run of such characters of any length, or none, and `t` (`need n't`, `ai n't`, `is
    n''''t`), and a bare `0` before the phrase (`0 estimates above 5`),
    standing anywhere in the clause before the phrase (from the previous semicolon, colon, bar
    or sentence point, or from the previous phrase's limit; a bracketed group closed inside the
    clause is left out, so `(not shown) below 5` reads `<5` while `not [strictly] above 7` and
    `not (above 7)` read none) or anywhere in the text after the limit (`not much greater than
    5`, `not all above 5`, `not necessarily below 5`, `hardly above 5`, `rarely above 5`,
    `seldom above 5`, `none exceed 5`, `none of the estimates exceeds 5`, `nothing above 5`,
    `nobody's estimate exceeds 5`, `zero estimates exceed 5`, `impossible to exceed 5`,
    `refuses to exceed 5`, `declined to exceed 5`, `lacks estimates above 5`, `denies being
    above 5`, `fails to exceed 5`, `unable to exceed 5`, `unlikely to exceed 5`, `doesnt exceed
    5`, `isnt above 5`, `needn't exceed 5`, `between 3 and less than 5`, `exceeds 5 in no
    case`, `exceeds 5 in few cases`, `exceeds 5 nowhere`, `exceeds 5 nevermore`, `above 5 is
    false`, `above 0.05 in none of the specifications`, `above 0.05 for nobody`, `above 0.05 in
    nary a case` are None); a negation word from the stated list that the grammar does not
    consume refuses the print, and a word outside the list is not a marker: the print reads as
    its operator says (`only above 5`, `10 estimates above 5` are `>5`; the list is the whole
    rule). A consumed negation after `or` (`whether or not above 0.05`) refuses, as does a
    number followed
    by a conjunction right before the phrase (`3 or less than 5`). One number reader
    (_bound_number) reads the limit after the phrase: its sign through
    the minus glyphs the README's `printed` row admits (_DASH_GLYPHS, spaces between the sign
    and the digits admitted, a dropped leading zero read), its digits plain or in thousands
    groups of three joined by a comma, a space, a thin space, a narrow no-break space or a
    no-break space (`1,200`, `1 200`, `12 345.6`; a comma group with a leading zero, `0,001`,
    or of another length, `1,2345`, unread), a trailing point before an exponent letter part
    of the number (`5.e-3` is 0.005), an exponent or a power of ten part of the limit (`1e-13`,
    `1e−5`, `10⁻⁵`, `10^-5`, `10^−5`, `10 ^ -5`, `10^ -5`, `10<sup>-5</sup>`, `3 x 10^-4`,
    `1 × 10 ⁻⁵` read whole; a space between the base and a bare sign, `10 −5`, refused), a
    multiplier word part of the limit (`1.2 million` is 1200000, `3 thousand`, `5 hundred`,
    `2 dozen` read whole, never the significand, the product taken in decimal arithmetic and
    then rounded once to the nearest double; `hundred`, `thousand`, `million`, `billion`,
    `trillion`, `dozen` are the whole list; the first word after the whole limit, joined to it
    or after any run of whitespace (spaces, tabs, line breaks, a no-break, thin, narrow
    no-break or figure space), or that word with the next across whitespace, must be one of
    the closed list _BOUND_AFTER_WORDS of words and two-word phrases, the longest listed
    phrase the match -- the unit words `percent`, `per cent`, `pct`, `pp`, `p.p.`, `percentage
    point(s)`, `basis point(s)`, `bp`, `bps`, `log point(s)`, `standard deviation(s)`,
    `standard error(s)`, `SD(s)`, `s.d.`, `SE(s)`, `s.e.`, `point(s)`, `unit(s)`, `level(s)`,
    `x-axis`, `y-axis`, `two-sided`, `one-sided`, `two-tailed`, `one-tailed`, the measure
    units `MPG`, `km`, `kg`, `g`, `mg`, `cm` (not `mm`, which read without case is the
    multiplier abbreviation `MM`), `kWh`, `kW`, `MW`, `ton(s)`, `tonne(s)`,
    `acre(s)`, `hectare(s)`, `mile(s)`, `metre(s)`, `meter(s)`, `litre(s)`, `liter(s)`,
    `gallon(s)`, `hour(s)`, `minute(s)`, `seconds`, `degree(s)`, `calories`, `kcal`, an
    ordinal suffix joined to the digits (`th`, `st`, `nd`, `rd`: `<15th`), the count and
    currency nouns `observation(s)`, `obs.`, `case(s)`, `firm(s)`, `country`, `countries`,
    `individual(s)`, `household(s)`, `year(s)`, `month(s)`, `week(s)`, `day(s)`, `driver(s)`,
    `trade(s)`, `subject(s)`, `municipality`, `municipalities`, `inhabitant(s)`, `trial(s)`,
    `student(s)`, `worker(s)`, `competitor(s)`, `respondent(s)`, `participant(s)`, `patient(s)`,
    `employee(s)`, `person(s)`, `people`, `adult(s)`, `child`, `children`, `women`, `men`,
    `city`, `cities`, `county`, `counties`, `state(s)`, `region(s)`, `village(s)`, `school(s)`,
    `bank(s)`, `loan(s)`, `plant(s)`, `product(s)`, `transaction(s)`, `vote(s)`, `voter(s)`,
    `job(s)`, `dollar(s)`, `euro(s)`, `USD`, `EUR`, `cent(s)`, `pound(s)`, `RMB`, `yuan`, `yen`,
    `peso(s)`, `rupee(s)`, `franc(s)`, `GBP`, `CNY`, `JPY`, `INR`, the connectives `in`, `of`, `for`, `at`, `on`, `by`,
    `from`, `to`, `through`, `since`, `during`, `until`, `till`, `before`, `after`, `across`,
    `within`, `with`, `as`, `per`, `among`, `and`, `or`, `but`, `nor`, `while`, `yet`,
    `whereas`, `versus`, `vs.`, `instead`, `out`, `the`, `a`, `an`, `is`, `are`, `was`,
    `were`, `even`, `e.g.`, `i.e.`, `cf.`, `viz.`, `see`, `also`, `which`, `that`, `respectively` --
    or open a citation form (`Table 2`, `pp. 12-14`),
    else the print reads None, never the significand: so every multiplier abbreviation
    refuses by that rule and not by a list (`1.2bn`, `2.5B`, `5k`, `1.2 MM`, `3 lakh`, `2 score`,
    `1.7 bln`, `2 bil`, `3 trn`, `4 lacs`, `5 cr`, `6 mrd` read None, and `1.7 bn` after two
    spaces, a tab, a line break or a no-break space alike), as does any other word
    there (`5 mm`, `5 Kelvin`, `5 CI`, `5 e`, `5 percentage of`, `1.2 million Kelvin` read None),
    while `5 standard errors`, `2 SD`, `5 observations`, `0.05 two-sided`, `5 among women`, `5
    dollars`, `1.2 million dollars`, `0.05 level`, `47 MPG`, `1 km`, `<15th` read; `10 squared`
    and `10 cubed`
    refused), a limit outside the double's range refused
    (`1e400`, `1e-400`), and any character other than the admitted glyphs, `-`, `+` and a space
    before the digits refusing the token. After a whole limit, the trailer forms are the closed
    list of _BOUND_TRAILER_RE -- a citation (a reference word with its designator or
    designator list, under the citation rule _bound_list_second, read on the text's tokens: a
    number joined to the list by a comma, `and`, `&`, `or`, `to` or `through` is a second limit
    when a citation follows it -- any text, of any length and any content (words, dotted
    abbreviations, punctuation, symbols, brackets and quotes of any class: the introduction,
    which no list bounds), that reaches a reference label, a reference word with a designator
    (the designator token tolerant of points: `2`, `A2`, `3b`, `3.2.1`, `A.1`, `B.2`, `B.`,
    `IV`, `IV.`) or an appendix word after a naming word -- when it carries a mark no
    designator carries (after any whitespace, a symbol character of Unicode category Sm, Sc,
    So or Sk other than a dash glyph, an ordinal indicator, a percent or per-mille sign, a
    star, a dagger, a section or pilcrow sign, a prime, a superscript digit or sign; a unit
    word of the percent and point families; an exponent letter with its sign and digit), or
    when anything other than its own list membership follows it (_bound_cite_member_end: the
    end of the text, a join that another label follows, or a sentence mark of the closed list
    -- a closing bracket, a final quote, the ASCII point, comma, semicolon, colon, exclamation
    and question marks and the other forms of those six -- keep it a designator; a word of any
    kind after it, a unit, currency or count word among them, an opening bracket, a dash with
    no label, a symbol, a digit or any other punctuation character (`#`, `@`, `&`, `/`, `§`,
    `†`) make it a second limit),
    and a designator of the list otherwise: `less than 5 in Table 2 and 7 in Table 3`, `and 7
    【Table 3】`, `and 7 ("Table 3")`, `and 7 "(Table 3)"`, `and 7 [Table 3]`, `and 7 {Table
    3}`, `and 7 ⟨Table 3⟩`, `and 7 〈Table 3〉`, `and 7 《Table 3》`, `and 7 〔Table 3〕`, `and 7
    ‹Table 3›`, `and 7 （Table 3）`, `and 7 <Table 3>`, `and 7 «Table 3»`, `and 7: Table 3`,
    `and 7; Table 3`, `and 7 / Table 3`, `and 7 = Table 3`, `and 7 (see: Table 3)`, `and 7 --
    Table 3`, `and 7 (cf. Table 9)`, `and 7, e.g. in Table 3`, `and 7 cf. Fig. 9`, `and 17 (in Table
    9)`, `and 17 in (Table 9)`, `and 17 as reported in Table 9`, `and 17 in the last column of
    Table 9`, `and 17 as seen in the second column of Table 2`, `and 17 as reported in the
    Online Appendix`, `and 17 as documented in Appendix B`, `and 17 in each column of Table 2`,
    `in column 1 and 20 in column 2`, `in Panel A and 4 in Panel B`, `in columns 1-3 and 8 in
    column 4`, `in columns 2 and 3 of Table 1`, `and 7% in Table 3`, `and 7 % in Table 3`, `and
    7 ％ in Table 3`, `and 7.5% in Table 3`, `and 7*** in Table 3`, `and 7∗ in Table 3`, `and 7°
    in Table 3`, `and 7°C in Table 3`, `and 7′ in Table 3`, `and 7€ in Table 3`, `and 7¹ in
    Table 3`, `and 7 percent in Table 3`, `and 7e-3 in Table 3`, `and 7 USD in Table 3`, `and
    7 years in Table 3`, `and 7 MPG in Table 3`, `and 7 trades in Table 3`, `and 7bn in Table
    3`, `less than 5 and 7 USD in Table 3`, `and 7 USD`, `and 7 years`, `and 7 CHF`, `and
    7bn`, `and 7 dollars`, `and 7 firms`, `and 7 in the sample`, `in Tables 2 and 3 in the
    Appendix`, `in Tables 2 and 3 respectively`, `in Tables 2 and 3 and significant`, `in
    Tables 2 and 3 (2019)` read None, as do `in Tables 2 and 3 (Smith 2019)` (an opening
    bracket after the last member) and `in Tables 2 and 3 of Appendix B.2` (the word `of`, and
    a member a citation follows), the rule's stated cost; `(Appendix B.2)`, `(Smith 2019, p. 4)`, `(cf. Table 9)`,
    `cf. Fig. 9`, `, viz. Table 2`, `【Table 3】`, `("Table 3")`, `in the last column of Table
    9`, `as seen in the second column of Table 2`, `as reported in the Online Appendix`, `as
    documented in Appendix B`, `in each column of Table 2`, `in columns 2 and 3`, `in columns
    1-3 in Table 2`, `in Tables 2 and 3.`, `in Tables 2 and 3, respectively`, `(Tables 2 and
    3)`, `in Tables 2 and 3; the`, `in Tables 2, 3 and 4-6`, `in Tables 2, 3, and 4` (the Oxford
    comma is a join of the list), `in Tables 2 and 3b.`, `in Tables II and IV. The` (the point
    the label's token carries is its sentence point) stand), a year (`in 2019`,
    `by 2000`; `and by 2000` is a second limit), a column, a count of items (`of the 12`;
    `instead of the 7` is a second limit), a level, a footnote mark, a unit word: `less than
    0.05 (Table 2)`, `in 3 of 4 columns`, `at the 5% level`, `in 2019`, `in column 2`, `0.05¹`,
    `below 0.10 [12]`, `at most 3 of the 12`, `less than 0.05 e.g. in`, `at most 3 x-axis
    units`, as are a
    sentence's comma, point, semicolon, colon, bracket or quote, `***`, `†`, `?`, `/`, `pp`,
    a word of the closed list, an em dash used as punctuation (`less than 0.05***`, `at most
    3†`, `less than
    0.05—the`), which carry no number -- and leave the limit read; the Format characters of
    Unicode (general category Cf: U+200B, U+2060, U+FEFF, U+00AD, U+200C, U+200D among them),
    invisible in a print, are stripped from the text before anything is read (`1.2<U+200B>bn`
    reads None as `1.2bn` does, `isn<U+200B>'t above 5` reads `<=5` as `isn't above 5` does);
    any second number after the
    limit -- a digit of any script, a fullwidth, circled, parenthesised or dotted digit glyph
    (`and ７`, `and ⑦`, `and ⑶`), a superscript or subscript digit standing apart from the
    limit and from a designator's digits, after whitespace, a comma or `&` (`and ₇ in Table
    3`, `and ³`, `in Table 2 ¹`; joined, `0.05¹`, `1.2 million¹` and `Table 2¹` are footnote
    marks), a mixed number joined to the limit by a fraction slash (`5⁷⁄₈`, `5 ⁷⁄₈`, `5⁷/₈`:
    U+2044 or U+2215 after the limit is a fraction's bar, a subscript or superscript digit
    after a slash of any form its denominator; `5½`, the vulgar glyph, reads None alike), or a
    number word of the stated list (_BOUND_WORDED_WORDS and
    the words _BOUND_SECOND_NUMBER_RE names: `nil`, `naught`, `none`, `a dozen`, `score`,
    `gross`, `myriad` and the plurals `couples`, `doubles`, `googols`, `nils`, `naughts`,
    `noughts`, `scores`, `grosses`, `myriads` among them: `under 8 and nil`, `under 8 and a
    myriad`, `under 8 and scores` read None) -- after
    any connective, outside those forms (a second number that is a trailer form of the closed
    list -- a year after a preposition, `in 2019`, a count of items, `in 3 of 4 columns`, a
    level, `at the 5% level`, a bracketed year citation, `in Table 2 (2019)`, a footnote mark,
    a bracketed number list, a column -- leaves the limit read) refuses the print
    (_bound_second: a run joined to the limit, `1 20`, `10 −5`, `10−5`, `10 ** -5`, `10 to the
    -5`, `0,001`, `1.2.3`, `1/3`, `2-fold`, `2–fold`, `1es`, a power mark or exponent letter
    with no exponent read, `10 ^`, `3 x 10`, `1e`, `5 e-3`; a rate, `less than 1 in 20`, `1 per
    1,000`, `1 out of 20`, `5 per 100,000`; a multiplier or power in words, `2 times 10^-5`, `10
    raised to -5`, `10 to minus 5`, `1 times 10 to the -5`, `10 squared`; a range, `5 to 10
    percent`, `5 through 10`, `5 ± 1`; a comma list, `0.05, 0.01 and 0.001`, `0.05, 0.01`; a
    second number or operator phrase after any connective, `at least 3 and <5`, `at least 3
    and at most 5`, `less than 0.05 and 0.01`, `less than 0.05 and 0.01, respectively`, `less
    than 0.05 & 0.01`, `and/or 0.01`, `nor 0.01`, `plus 0.01`, `versus 0.10`, `vs. 0.10`, `to
    0.10`, `through 0.10`, `while <5`, `(and <5)`, `(Table 2) and <0.01`, `for men and 0.10 for
    women`, `<0.05 while above 0.01`, `1500 and by 2000`, `5 instead of the 7`; a worded number,
    `above 2 and below nine`, `5 and minus three`, `5 and a half`, `below 5 percent and <3`, `5
    and twice that`, `5 and double that`, `5 and thrice that`, `5 and a couple`, `5 and a
    hundredth`, `5 and a millionth`, `5 and a googol`, `5 and one-millionth`; a fraction or
    Roman numeral glyph or an ASCII Roman numeral, capitals or lowercase, after a conjunction,
    `5 and ½`, `5 and Ⅻ`, `5 and XII`, `5 and xii`; a mixed number, `5½`, `5⁷⁄₈`, `5 ⁷⁄₈`,
    `5⁷/₈`; an exponent followed by a power mark,
    `10e2^-5`, a signed power of a base other
    than 10, `5⁻²`). A phrase followed by a limit the reader does not read whole, or by a worded
    number, signed or not (`below nine`, `less than −nine while above 0.01`), makes the whole
    print None; a phrase with no limit beside one with a limit reads the one with the limit (`above
    the mean but below 0.10` is `<0.1`, `below 0.10 but above the mean` is `<0.1`); two phrases
    each with a limit (`less than 0.05 and greater than 0.01`) read None. The symbol form is an
    operator at the start of the text and the same limit reader."""
    if not isinstance(text, str):
        return None
    text = _BOUND_FORMAT_RE.sub("", text)
    m = _BOUND_SYM_RE.match(text)
    if m:
        got = _bound_number(text, m.end())
        if got is None:
            return None
        return ({"≤": "<=", "≥": ">="}.get(m.group(1), m.group(1)), got[0])
    found = []
    prev_end = 0
    for mm in _BOUND_WORD_RE.finditer(text):
        if mm.start() < prev_end:
            continue
        if _bound_marker(text, prev_end, mm.start(), bool(mm.group("neg"))):
            return None
        got = _bound_number(text, mm.end())
        if got is None:
            lm = _BOUND_LIMIT_RE.match(text, mm.end())
            if (lm and any(ch.isdigit() for ch in lm.group("digits"))
                    and all(ch in _BOUND_PREFIX_OK for ch in lm.group("prefix"))):
                return None     # a limit stands after the phrase and is not read whole
            if _BOUND_WORDED_RE.match(text, mm.end()):
                return None     # a worded number stands after the phrase
            continue
        op = _BOUND_PHRASE_OPS[mm.group("op").lower()]
        if mm.group("incl_pre") or mm.group("incl_post"):
            op = _BOUND_INCLUSIVE[op]
        if mm.group("neg"):
            op = _BOUND_COMPLEMENT[op]
        found.append((op, got[0]))
        prev_end = got[1]
    return found[0] if len(found) == 1 else None


def _bound_number(text, start):
    """The limit that follows position `start` of a bound's text, as (value, end) with `end`
    the position after it, or None. Before the digits only the characters of
    _BOUND_PREFIX_OK may stand (the README's minus glyphs, `-`, `+`, a space), with at most
    one sign among them; a minus glyph is read as the sign there and nowhere else. The
    digits are plain or in thousands groups of exactly three after a first group of one to
    three digits with no leading zero, joined by a comma, a space, a thin space, a narrow
    no-break space or a no-break space (`1,200.5`, `1 200`, `12 345.6`), with an optional
    decimal part (`.05`; a point with no decimals before an exponent letter, `5.e-3`), with
    an optional exponent, the letter followed by an optional sign and digits with no space
    (`1e-13`, `1e−5`, `1E–5`) or a power of ten (`10^-5`, `10^−5`, `10 ^ -5`, `10^ -5`,
    `10<sup>-5</sup>`, `10⁻⁵`, and a significand before it: `3 x 10^-4`, `1 × 10⁻⁵`,
    `1 × 10 ⁻⁵`), or a multiplier word (`1.2 million` is 1200000, `3 thousand` is 3000, `5
    hundred` is 500, `2 dozen` is 24; _BOUND_MULTIPLIER, the six words and no other), read
    whole to the nearest double (the digits times the multiplier taken in decimal arithmetic
    under a context precise enough for the exact product, forty digits more than the digits
    themselves, and rounded once by float(); the double product `v * mult`, and a product
    rounded at the default 28-digit precision first, can each be an ulp off);
    an exponent followed by a power mark (`10e2^-5`), a signed power of a base other than 10
    (`5⁻²`) and a multiplier word after an exponent or a power (`1e3 million`) are not read;
    the first word after the whole limit, joined to it or after any run of whitespace (spaces,
    tabs, line breaks, a no-break, thin, narrow no-break or figure space), and that word with
    the next across whitespace, are read against the closed list _BOUND_AFTER_WORDS of words
    and two-word phrases (the unit words, the count and currency nouns, the connectives, a
    citation form opening there; the longest listed phrase is the match) and any other word
    there refuses the number, never the significand (`1.2bn`, `5k`, `2.5B`, `1.2 MM`, `3
    lakh`, `1.7 bln`, `5 cr`, `5 mm`, `5 Kelvin`, `5 CI`, `5 e`, `5 percentage of`, `1.2 million Kelvin`,
    and `1.7 bn` after two spaces, a tab or a no-break space alike; `5 standard errors`, `2
    SD`, `5 observations`, `0.05 two-sided`, `5 dollars` read; _BOUND_FIRST_WORD_RE);
    a superscript run with no sign after digits other than `10`, with no `×` before them, is
    a footnote mark and the number stands (`0.05¹` is 0.05). The run after the number is
    then tested twice: it is refused when it is joined to the limit as a run
    _BOUND_RUN_REFUSED_RE names (a second number inside the phrase, a power mark or an
    exponent letter with no exponent read: `10-5`, `2-fold`, `2–fold`, `10 −5`, `1 20`,
    `0,001`, `1.2.3`, `1/3`, `10 ^`, `3 x 10`, `10 ** -5`, `1e`, `1es`, `5 e-3`, `10 to the
    -5`), and it is refused when the rest of the text holds a second number outside the
    trailer forms or a negation marker (_bound_second: `1 in 20`, `2 times 10^-5`, `10
    squared`, `5 to 10`, `0.05, 0.01`, `3 and <5`, `0.05 and 0.01, respectively`, `2 and
    below nine`, `5 in no case`); every other run is a trailer and the number is read (a
    space, a percent sign, a sentence's comma, point, semicolon, colon, bracket or quote,
    `***`, `†`, `?`, `/`, a word of the closed list _BOUND_AFTER_WORDS such as `pp`, `even`
    or `e.g.`, an em dash used as punctuation, an en dash after a space, and the trailer forms of the closed list
    _BOUND_TRAILER_RE: a citation, a year, a column, a count of items, a level, a footnote
    mark). A limit the double does not hold (an overflow to infinity, an underflow of
    non-zero digits to zero) is not read."""
    m = _BOUND_LIMIT_RE.match(text, start)
    if not m or not any(ch.isdigit() for ch in m.group("digits")):
        return None
    prefix = m.group("prefix")
    if any(ch not in _BOUND_PREFIX_OK for ch in prefix):
        return None
    signs = prefix.translate(_MINUS_READ).replace(" ", "")
    if signs not in ("", "-", "+"):
        return None
    digits, eexp = m.group("digits"), (m.group("eexp") or "").translate(_MINUS_READ)
    power = m.group("power") or ""
    exp = None
    if power.strip():
        if m.group("uexp") is not None and m.group("times") is None and digits != "10" and m.group("uexp")[0] not in "⁻⁺":
            pass                            # a footnote mark after the digits, not a power: the number stands
        elif eexp or (m.group("times") is None and digits != "10"):
            return None
        elif m.group("uexp") is not None:
            u = m.group("uexp").replace("⁻", "-").replace("⁺", "+")
            exp = int("".join(str(_SUPERSCRIPT_DIGITS.index(ch)) if ch in _SUPERSCRIPT_DIGITS else ch for ch in u))
        else:
            exp = int((m.group("pexp") if m.group("pexp") is not None else m.group("sexp")).translate(_MINUS_READ))
    end = m.end()
    mult = 1.0
    mm = _BOUND_MULTIPLIER_RE.match(text, end)
    if mm:
        if eexp or exp is not None:
            return None                     # an exponent or a power and a multiplier word together
        mult = _BOUND_MULTIPLIER[mm.group("mult").lower()]
        end = mm.end()
    fw = _BOUND_FIRST_WORD_RE.match(text, end)
    if fw:
        first = fw.group("word").lower()
        phrase = first + " " + fw.group("second").lower() if fw.group("second") else first
        if (first not in _BOUND_AFTER_WORDS and phrase not in _BOUND_AFTER_WORDS
                and not _BOUND_TRAILER_RE.match(text, fw.start("word"))):
            return None                     # a word or phrase outside the closed list: never the significand
    rest = text[end:]
    if _BOUND_RUN_REFUSED_RE.match(rest) or _bound_second(rest):
        return None
    plain = "".join(ch for ch in digits if ch not in _BOUND_GROUP_SEP)
    if exp is None:
        v = float(plain + eexp)
    elif m.group("times") is None:
        v = float("1e%d" % exp)
    else:
        v = float(plain + "e%d" % exp)
    if mult != 1.0:
        with decimal.localcontext() as ctx:
            ctx.prec = len(plain) + 40      # the product exact at any length of the digits, then rounded once
            v = float(decimal.Decimal(plain + eexp) * decimal.Decimal(mult))
    if math.isinf(v) or (v == 0 and any(ch not in "0." for ch in plain)):
        return None
    return (-v if signs == "-" else v, end)

def bound_holds(x, bound):
    op, lim = bound
    return {"<": x < lim, "<=": x <= lim, ">": x > lim, ">=": x >= lim}[op]


def read_qualitative(text):
    """A qualitative statement token as a predicate on the port value: a sign word
    (positive, negative, zero, ...) or a p-value level (`p<0.05`, `p<0.01`); None when the
    token is empty or not one this reader knows (the statement then stands as the article's
    own run recorded it)."""
    if not isinstance(text, str) or not text.strip():
        return None
    t = text.strip().lower()
    if t in _QUAL_SIGN:
        return _QUAL_SIGN[t]
    m = _QUAL_P_RE.match(t)
    if m:
        lim = float(m.group(2)) / (100.0 if m.group(3) else 1.0)
        return (lambda x, lim=lim, strict=(m.group(1) == "<"): (x < lim) if strict else (x <= lim))
    return None


def print_readings(published, comparison_class=None):
    """The numeric readings of a printed string under a comparison_class -> a list of
    (value, decimals, printed-as-read), or None when nothing numeric can be read:
    `plain`, `printconv:truncation`, `two-step-rounding` and an empty class read the print
    as parse_published does (a unit-word print under every admitted reading);
    `prose-approx` first drops a leading hedge (about, roughly, around, approximately,
    nearly); `en-dash` reads a dash before the digits (a hyphen or a
    glyph of _DASH_GLYPHS, at the start of the print or after its opening bracket) as the end
    of a printed range, the unsigned number after it (`–9.85` reads 9.85, never -9.85: the
    README's `en-dash` row, printed_parsed `+y`); `en-dash-minus` reads a leading en dash,
    U+2013 and no other glyph (at the start of the print or after its opening bracket), as the
    minus sign (`–0.678` reads -0.678; the README's `en-dash-minus` row); `jpe-sign-glyph` reads the print's leading non-digit glyph
    run as a minus sign; `percent-as-fraction` reads a percent print (a `%` mark or a
    percent word) as the fraction it states (45% -> 0.45 at two more decimals);
    `unit-word-stripped` reads the number before a unit word; `token-reading` is read by
    leg_holds from the row's own `printed_parsed` (the number the comparison read from the
    token), never from the print. The glyph classes are this tool's own readings of the
    README's class names."""
    s = str(published or "").strip()
    cls = comparison_class or ""
    if cls == "prose-approx":
        s = _HEDGE_RE.sub("", s, count=1).strip()
    if cls == "en-dash":
        s = re.sub(r"^(\s*[({\[]?\s*)[-%s]\s*(?=[\d.$])" % _DASH_GLYPHS, r"\1", s)
    elif cls == "en-dash-minus":
        s = re.sub(r"^(\s*[({\[]?\s*)\u2013\s*(?=[\d.$])", r"\1-", s)
    elif cls == "jpe-sign-glyph":
        s = re.sub(r"^[^\d.(\[]+(?=[\d.])", "-", s)
    pp = parse_published(s)
    tail = parse_published_unit_tail(s)
    if cls == "percent-as-fraction":
        if pp is not None and s.rstrip("*∗⁎٭†‡§)]} ").endswith("%"):
            return [(pp[0] / 100.0, pp[1] + 2, s)]
        if tail is not None and len(tail) > 1:
            return [tail[-1]]
        return None
    if cls == "unit-word-stripped":
        if tail is not None:
            return [tail[0]]
        return [(pp[0], pp[1], s)] if pp is not None else None
    if pp is not None:
        return [(pp[0], pp[1], s)]
    return tail


def within_half_unit(reproduced, pub_val, dec):
    """The half-unit leg of the README: the port value within half a unit of the printed
    number's last digit, the bound inclusive (an exact tie on the printed digits -- 0.1175
    printed .118 -- is within), read on the decimal digits the ledger books (repr of the
    double) so that binary noise decides no tie: True / False; on a range, True when the
    range contains the print at its printed precision (range_contains)."""
    if is_range(reproduced):
        return range_contains(reproduced, pub_val, dec) is True
    if not is_num(reproduced):
        return False
    if rounds_to(reproduced, pub_val, dec) is True:
        return True
    try:
        gap = abs(decimal.Decimal(repr(float(reproduced))) - decimal.Decimal(repr(float(pub_val))))
        return gap <= decimal.Decimal(5).scaleb(-(dec + 1))
    except (ValueError, decimal.DecimalException, OverflowError):
        return False


def within_three_se(reproduced, value, se):
    """The three-times-error leg of the README: the port value within three times the
    error of the number compared, the bound inclusive (an exact tie -- 0.122 against 0.125
    under an error of 0.001 -- is within), read on the decimal digits the ledger books
    (repr of the double) so that binary noise decides no tie: True / False. A gap that
    equals three times the error to 12 significant digits (a relative difference of at
    most 1e-12 of three times the error) is a tie and is within, so the last digits of a
    computed error decide nothing (0.32 against 0.35 under an error of
    0.009999999999999995). The error is the port's own against the print
    (port_se_for_leg) and the original software's own (`engine_se`) against the engine
    value."""
    try:
        gap = abs(decimal.Decimal(repr(float(reproduced))) - decimal.Decimal(repr(float(value))))
        bound = 3 * decimal.Decimal(repr(float(se)))
        return gap <= bound or abs(gap - bound) <= decimal.Decimal("1e-12") * bound
    except (TypeError, ValueError, decimal.DecimalException, OverflowError):
        return False


def two_step_rounds(reproduced, pub_val, dec):
    """The two-step rounding of the README (`ROUNDING`: the printed value equals the port
    value only after rounding an already rounded figure): True when some intermediate
    precision between dec+1 and dec+TWO_STEP_SEARCH_STEPS decimals, each step half away
    from zero on the decimal digits (chain_print), carries the port value to the print;
    False otherwise; None when the port value is not a number. The intermediate precision
    is not a ledger field, so this tool searches it: its own rule."""
    if not is_num(reproduced):
        return None
    for k in range(dec + 1, dec + 1 + TWO_STEP_SEARCH_STEPS):
        if rounds_via_chain(reproduced, pub_val, (k, dec)) is True:
            return True
    return False


def sign_flip(reproduced, pub_val):
    """The README's plain-class rule: a sign flip against the port never meets a numeric leg.
    True when the port value and the number of record are both nonzero and of opposite
    sign (a range-valued port value: both ends of the opposite sign); False otherwise,
    and False where either is not a number or the port value is NaN (a NaN has no sign). Read on every numeric leg (half-unit,
    printed-truncation, relative-0.1pct, prose-approx, port-mc-3se) before the leg's own
    arithmetic. Not read on the bound leg: the README's bound rule is met when the value
    satisfies the bound as printed, in its direction and strictness, whatever its sign
    (`less than 0.05` is met by -0.03), nor on the qualitative leg."""
    if not is_num(pub_val) or pub_val == 0:
        return False
    if is_range(reproduced):
        lo, hi = reproduced.get("min"), reproduced.get("max")
        return (is_num(lo) and is_num(hi) and lo != 0 and hi != 0
                and (lo > 0) != (pub_val > 0) and (hi > 0) != (pub_val > 0))
    if not is_num(reproduced) or reproduced == 0 or reproduced != reproduced:
        return False
    return (reproduced > 0) != (pub_val > 0)



def is_calendar_year_print(v, val):
    """True when the cell's print is a calendar year: the printed string is exactly four digits with
    no separator and the number lies in 1500-2100. A whole-number port value matches a year on the
    relative leg when it is within one year of the print."""
    s = str(v.get("printed") or "").strip()
    try:
        return len(s) == 4 and s.isdigit() and 1500 <= float(val) <= 2100 and float(val) == int(s)
    except (TypeError, ValueError):
        return False

def leg_holds(v, published=None):
    """Does the port value of a REPRODUCED row meet the comparison leg it names? ->
    (True | False | None, detail). The number compared is the row's recorded
    `printed_parsed` wherever it holds one (the README's `printed` row: the legs are checked
    against `printed_parsed`, never by re-parsing the print), the half-unit set by
    `printed_decimals` beside it; only where `printed_parsed` is empty is the print
    (`published` where given, else the row's `printed`) read under the row's
    comparison_class (print_readings), at the decimals the token carries. The legs of
    the README: half-unit (rounds_to; a range-valued port value contains the print at its
    printed precision, range_contains), port-mc-3se (within three times the port's own
    Monte Carlo spread of the statistic compared over the reproduced_se_n seeds, replications
    or runs, the count named on the leg line), relative-0.1pct (a port within 0.1 percent of the
    print, deterministic or stochastic alike), printed-truncation (truncates_to), prose-approx (within one
    unit of the last printed digit), bound (read_bound on printed_parsed, else on the
    print, in its direction and strictness), qualitative (read_qualitative on
    printed_parsed: the sign, or a p-value below the level; None where the token is empty,
    the reading standing as the article's own run recorded it), recorded-status (the status
    recorded by the article's own verification run stands without a leg being met by the
    database-wide comparison: None where a leg holds all the same (legs_met) and None where
    the value meets no leg -- the README's recorded-status token). None
    also where the print yields no numeric reading on a numeric leg under a flag or
    reason class (the flagged print is not compared), and False where it yields
    none under any other class. On every numeric leg a port value of the opposite sign
    to the number of record (both nonzero) meets no leg (sign_flip: the README's
    plain-class rule, a sign flip against the port never meets a numeric leg), whatever
    the leg's arithmetic would say; the bound leg reads the sign only through the bound
    itself (the README's bound rule: met in its direction and strictness)."""
    leg = v.get("comparison_leg")
    cls = v.get("comparison_class") or ""
    r = v.get("reproduced")
    pub = v.get("printed") if published is None else published
    if leg == "recorded-status":
        met, why = legs_met(v, pub)
        if met is None:
            return None, "recorded-status: the article's own verification status stands (%s)" % why
        if met:
            return None, "recorded-status: the article's own verification status stands; the %s leg holds as well" % met[0]
        return None, "recorded-status: the article's own verification status stands; the value meets no leg (%s)" % why
    if leg == "qualitative":
        pred = read_qualitative(v.get("printed_parsed"))
        if pred is None:
            return None, "qualitative: no statement token in printed_parsed; the reading stands as recorded"
        if not is_num(r):
            return False, "qualitative: the port value is not a number"
        return bool(pred(r)), "qualitative: %s against %s" % (v.get("printed_parsed"), fmt_num(r))
    if leg == "bound":
        bound = read_bound(v.get("printed_parsed")) or read_bound(pub)
        if bound is None:
            return None, "bound: no bound read from printed_parsed or the print"
        if not is_num(r):
            return False, "bound: the port value is not a number"
        return bound_holds(r, bound), "bound: %s %s%s" % (fmt_num(r), bound[0], fmt_num(bound[1]))
    recorded = parse_published(v.get("printed_parsed"))
    if cls == "token-reading":
        readings = [(recorded[0], recorded[1], v.get("printed_parsed"))] if recorded is not None else None
        if not readings:
            return False, "token-reading: printed_parsed %r is not a number" % (v.get("printed_parsed"),)
    elif recorded is not None and not (cls.startswith("flag:") or cls.startswith("reason:")):
        # the comparison's number is the recorded printed_parsed (the README's `printed` row: the
        # legs are checked against printed_parsed, never by re-parsing the print); whether it is the
        # number the print states under the class is the validator's S16 finding, not a change of leg
        readings = [(recorded[0], recorded[1], "%s (printed_parsed, read as recorded)" % v.get("printed_parsed"))]
    else:
        readings = print_readings(pub, cls)
    if not readings:
        if cls.startswith("flag:") or cls.startswith("reason:"):
            return None, "%s: the flagged print is not compared" % cls
        return False, "the print %r yields no numeric reading under class %r" % (pub, cls)
    if r is None or not (is_num(r) or is_range(r)):
        return False, "no port value to compare"
    pd = v.get("printed_decimals")
    results = []
    for val, dec, as_read in readings:
        # the half-unit: `printed_decimals` beside the recorded printed_parsed (the README's
        # printed_decimals row); where the print itself was read, the decimals the token carries
        # (a differing printed_decimals is the validator's S16 finding, not a change of leg)
        d = pd if (isinstance(pd, int) and not isinstance(pd, bool) and "read as recorded" in as_read) else dec
        if is_num(r) and r != r:
            results.append((False, "%s: the port value NaN is not a number and meets no numeric leg" % leg))
        elif sign_flip(r, val):
            results.append((False, "%s: the port value %s is of the opposite sign to the print %s: a sign flip "
                                   "meets no numeric leg" % (leg, fmt_num(r), as_read)))
        elif leg == "half-unit":
            results.append((within_half_unit(r, val, d), "half-unit at %d decimal(s) against %s" % (d, as_read)))
        elif leg == "printed-truncation":
            results.append((truncates_to(r, val, d) if is_num(r) else False,
                            "printed-truncation at %d decimal(s) against %s" % (d, as_read)))
        elif leg == "relative-0.1pct":
            if not is_num(r):
                results.append((False, "relative-0.1pct: the port value is not a number"))
            elif val == 0:
                results.append((r == 0, "relative-0.1pct against a printed zero"))
            elif is_num(r) and abs(r) < 1e6 and float(r) == int(r) and is_calendar_year_print(v, val):
                results.append((abs(r - val) <= 1, "relative-0.1pct on a calendar year: %s within one year of %s"
                                % (fmt_num(r), as_read)))
            else:
                results.append((abs(r - val) / abs(val) <= 0.001,
                                "relative-0.1pct: |%s - %s| / |%s|" % (fmt_num(r), as_read, as_read)))
        elif leg == "prose-approx":
            unit = 10.0 ** (-d)
            if is_num(r):
                results.append((abs(r - val) <= unit * (1 + 1e-9), "prose-approx: within %s of %s" % (fmt_num(unit), as_read)))
            else:
                results.append((range_contains(r, val, d) is True, "prose-approx on a range: contains %s" % as_read))
        elif leg == "port-mc-3se":
            se, why = port_se_for_leg(v, val)
            if se is None:
                results.append((False, "port-mc-3se refused: %s" % why))
            elif not is_num(r):
                results.append((False, "port-mc-3se: the port value is not a number"))
            else:
                n = se_sweep_count(v.get("reproduced_se_n"))
                m = se_paper_count(v.get("reproduced_se_method"))
                results.append((within_three_se(r, val, se),
                                "port-mc-3se: |%s - %s| <= 3 x %s (reproduced_se_n %s%s)"
                                % (fmt_num(r), as_read, fmt_num(se), n if n is not None else "count not stated",
                                   "" if m is None else ", paper-n %d" % m)))
        else:
            return None, "comparison_leg %r is not a leg of the README" % (leg,)
    hit = [d for ok, d in results if ok is True]
    if hit:
        return True, hit[0]
    if any(ok is None for ok, _ in results):
        return None, "; ".join(d for _, d in results)
    return False, "; ".join(d for _, d in results)


def number_of_record(v, published=None):
    """The number the numeric legs compare a row's port value with -> (value, decimals,
    as-read, hedged) or None where the row states none. The number is the row's recorded
    `printed_parsed` where it holds one (the README's `printed` row: the legs are checked
    against `printed_parsed`, never by re-parsing the print), else the print read plainly
    (print_readings), else -- where the print is an approximate statement, a hedge before
    the number (about, roughly, around, approximately, nearly; _HEDGE_RE) -- the number
    stated after the hedge; `hedged` says whether the print is such a statement. The
    decimals are `printed_decimals` where recorded, else the token's own."""
    pub = v.get("printed") if published is None else published
    hedged = bool(_HEDGE_RE.match(str(pub or "").strip()))
    recorded = parse_published(v.get("printed_parsed"))
    if recorded is not None:
        val, dec, as_read = recorded[0], recorded[1], "%s (printed_parsed)" % v.get("printed_parsed")
    else:
        readings = print_readings(pub, "prose-approx" if hedged else "plain")
        if not readings:
            return None
        val, dec, as_read = readings[0]
        if hedged:
            as_read = "%s (the number stated after the hedge in %r)" % (as_read, pub)
    pd = v.get("printed_decimals")
    d = pd if (isinstance(pd, int) and not isinstance(pd, bool)) else dec
    return val, d, as_read, hedged


def legs_met(v, published=None, legs=("half-unit", "printed-truncation", "port-mc-3se", "relative-0.1pct",
                                      "prose-approx", "bound", "qualitative")):
    """The legs of the comparison rule a row's port value meets, read mechanically against
    the record -> (list of leg names, detail naming the legs read), or (None, why) where
    no leg could be read (no port value; no number, bound, approximate statement or
    statement token to compare). The number of record for the numeric legs is
    number_of_record: the recorded `printed_parsed`, else the print read plainly, else the
    number an approximate statement states after its hedge; the half-unit is
    `printed_decimals` where recorded, else the token's own decimals. The legs tried, in
    order: half-unit (within_half_unit), printed-truncation (truncates_to), port-mc-3se
    (within three times the port's own error, port_se_for_leg, within_three_se), relative-0.1pct (within
    0.1 percent of the print, on a deterministic and on a stochastic port alike: the
    README admits the leg on both, beside port-mc-3se on a stochastic one), prose-approx
    (read only where the print is an approximate statement: the port value within one
    unit of the last digit of the number stated, the README's prose-approx token; a range
    contains that number), bound (read_bound on printed_parsed, else on the print's
    words, in its direction and strictness) and qualitative (read_qualitative on
    printed_parsed, else on the print's words: a sign word or a p-value level). A leg the
    row gives nothing to read is neither met nor tried. A port value of the opposite sign
    to the number of record (both nonzero; sign_flip, the README's plain-class rule) meets
    none of the numeric legs; the legs are still counted as tried and the detail names the
    flip. The bound leg is met when the bound holds as printed (the README's bound rule),
    whatever the value's sign."""
    r = v.get("reproduced")
    if r is None or not (is_num(r) or is_range(r)):
        return None, "no port value to compare"
    pub = v.get("printed") if published is None else published
    met, tried = [], []
    number = number_of_record(v, pub)
    flip = False
    if number is not None:
        val, d, as_read, hedged = number
        flip = sign_flip(r, val)
        for leg in ("half-unit", "printed-truncation", "port-mc-3se", "relative-0.1pct", "prose-approx"):
            if leg not in legs or (leg == "prose-approx" and not hedged):
                continue
            if flip:
                ok = False
            elif leg == "half-unit":
                ok = within_half_unit(r, val, d)
            elif leg == "printed-truncation":
                ok = is_num(r) and truncates_to(r, val, d) is True
            elif leg == "port-mc-3se":
                se, _why = port_se_for_leg(v, val)
                ok = is_num(r) and se is not None and within_three_se(r, val, se)
            elif leg == "relative-0.1pct":
                ok = is_num(r) and ((abs(r - val) <= 0.001 * abs(val)) if val != 0 else (r == 0))
                # a calendar year is matched within one year, not by relative tolerance
                if is_num(r) and abs(r) < 1e6 and float(r) == int(r) and is_calendar_year_print(v, val):
                    ok = abs(r - val) <= 1
            else:
                ok = (abs(r - val) <= 10.0 ** (-d) * (1 + 1e-9)) if is_num(r) else (range_contains(r, val, d) is True)
            tried.append(leg)
            if ok:
                met.append(leg)
    bound = read_bound(v.get("printed_parsed")) or read_bound(pub)
    if "bound" in legs and bound is not None:
        tried.append("bound")
        if is_num(r) and bound_holds(r, bound):
            met.append("bound")
    pred = read_qualitative(v.get("printed_parsed")) or read_qualitative(pub)
    if "qualitative" in legs and pred is not None:
        tried.append("qualitative")
        if is_num(r) and pred(r):
            met.append("qualitative")
    if not tried:
        return None, ("no leg could be read: no number, bound, approximate statement or statement token in "
                      "printed_parsed or the print %r" % (pub,))
    where = "against %s at %d decimal(s)" % (number[2], number[1]) if number is not None else "against the print %r" % (pub,)
    if flip:
        where += " (the port value %s is of the opposite sign: a sign flip meets no numeric leg)" % fmt_num(r)
    return met, "%s: %s; legs read: %s" % (where, ", ".join(met) if met else "no leg holds", ", ".join(tried))


def differs_consistent(v, published=None):
    """Is a DIFFERS row consistent with its print? -> (True | False | None, detail). The
    README's DIFFERS cell meets no leg of the comparison rule, so every leg this tool can
    read from the row is held against it (legs_met): half-unit, printed-truncation,
    port-mc-3se, relative-0.1pct, prose-approx where the print is an approximate
    statement, bound where printed_parsed or the print states a bound, qualitative where
    printed_parsed or the print carries a statement token; a port value meeting any one is
    REPRODUCED on that leg, not DIFFERS (False) -- the README's REPRODUCED token (the port
    value meets one of the legs), its DIFFERS token (meets no leg) and its MC-ERROR token (a
    gap within three times the port's own uncertainty, or within 0.1 percent of the
    print, is REPRODUCED on that leg). A DIFFERS cell with vs_print_reason ROUNDING and
    comparison_class two-step-rounding is the README's own exception, bounded by its
    comparison_leg row: a port value that equals the print only after a two-step rounding
    AND lies beyond 0.1 percent of it meets no leg; one within 0.1 percent of the print on
    the same sign reads REPRODUCED on the relative-0.1pct leg whatever the comparison's
    head said, so the relative-0.1pct leg is held against a two-step-rounding cell like
    every other (False where it holds). The prose-approx leg alone is not held against such
    a cell (its gap, at most about half a unit of the last printed digit, lies within one
    unit of that digit by construction); the other legs are (a two-step rounding carries
    the value past the half-unit away from zero, where its truncation never reaches the
    print). Beyond 0.1 percent it must reach the print through a two-step rounding
    (two_step_rounds; False where no intermediate precision does). A sign flip against
    the port (sign_flip) meets no numeric leg, so a flipped DIFFERS cell stands on every
    numeric leg. None, with the reason, where no leg could be
    read from the row (no number, bound, approximate statement or statement token: nothing
    decided, the cell stands as recorded and the validator says so on an info line)."""
    r = v.get("reproduced")
    pub = v.get("printed") if published is None else published
    two_step = v.get("comparison_class") == "two-step-rounding"
    met, why = legs_met(v, pub, legs=("half-unit", "printed-truncation", "port-mc-3se", "relative-0.1pct", "bound",
                                      "qualitative") if two_step
                        else ("half-unit", "printed-truncation", "port-mc-3se", "relative-0.1pct", "prose-approx",
                              "bound", "qualitative"))
    if met is None:
        return None, "%s: nothing decided" % why
    number = number_of_record(v, pub)
    val, d, as_read = (number[0], number[1], number[2]) if number is not None else (None, None, None)
    if "prose-approx" in met:
        return False, ("the print %r is an approximate statement and the port value %s is within one unit of the last "
                       "digit of the number it states (%s at %d decimal(s)): the prose-approx leg holds and the cell "
                       "is REPRODUCED on it, never DIFFERS" % (pub, fmt_num(r), as_read, d))
    if "half-unit" in met:
        return False, "the port value is within half a unit of the print %s at %d decimal(s): the half-unit leg holds" % (as_read, d)
    if "port-mc-3se" in met:
        se_used, _why = port_se_for_leg(v, val)
        n = se_sweep_count(v.get("reproduced_se_n"))
        return False, ("the port value %s is within three times the port's own error %s (%s, %s) of the print %s: "
                       "the port-mc-3se leg holds and the cell is REPRODUCED on it, never DIFFERS"
                       % (fmt_num(r), fmt_num(se_used), v.get("reproduced_se_method"),
                          "n %d" % n if n is not None else "count not stated", as_read))
    if "relative-0.1pct" in met:
        return False, ("the port value %s is within 0.1 percent of the print %s on the same sign: the relative-0.1pct "
                       "leg holds (the README admits it on deterministic and stochastic ports alike, whatever the "
                       "comparison's head said%s) and the cell is REPRODUCED on it, never DIFFERS"
                       % (fmt_num(r), as_read, "; a two-step rounding meets no leg only beyond 0.1 percent" if two_step else ""))
    if "printed-truncation" in met:
        return False, ("the port value %s truncated at %d decimal(s) equals the print %s: the printed-truncation leg "
                       "holds and the cell is REPRODUCED on it, never DIFFERS" % (fmt_num(r), d, as_read))
    if "bound" in met:
        bound = read_bound(v.get("printed_parsed")) or read_bound(pub)
        return False, ("the port value %s satisfies the printed bound %s%s in its direction and strictness: the bound "
                       "leg holds and the cell is REPRODUCED on it, never DIFFERS" % (fmt_num(r), bound[0], fmt_num(bound[1])))
    if "qualitative" in met:
        return False, ("the port value %s satisfies the printed statement %r: the qualitative leg holds and the cell "
                       "is REPRODUCED on it, never DIFFERS"
                       % (fmt_num(r), v.get("printed_parsed") if read_qualitative(v.get("printed_parsed")) else pub))
    if two_step:
        if number is None:
            return None, "the print %r states no number: the two-step rounding cannot be checked (%s)" % (pub, why)
        ok = two_step_rounds(r, val, d)
        if ok is not True:
            return False, "no two-step rounding carries %s to the print %s" % (fmt_num(r), as_read)
        return True, "a two-step rounding carries %s to the print %s" % (fmt_num(r), as_read)
    return True, "the port value meets no leg read from the row (%s)" % why


def half_up(value, dec):
    """The value printed half away from zero at `dec` decimals on its decimal digits
    (repr(float) for a float: the shortest round-trip decimal, the digits the ledger
    books; a Decimal as given): the step of a rounding chain. None where the decimal
    context cannot hold the digits."""
    try:
        d = value if isinstance(value, decimal.Decimal) else decimal.Decimal(repr(float(value)))
        with decimal.localcontext() as ctx:
            ctx.prec = 60
            q = decimal.Decimal(1).scaleb(-dec)
            s = format(d.quantize(q, rounding=decimal.ROUND_HALF_UP), "f")
    except (ValueError, decimal.DecimalException, OverflowError):
        return None
    if s.startswith("-") and float(s) == 0:
        s = s[1:]
    return s


def rounding_chain_refusal(decs, printed_dec=None):
    """Why a chain of printed decimals is refused: '' when it is well formed -- two or more
    steps, strictly declining, the first no finer than ROUNDING_CHAIN_MAX_DEC, and (where
    the print's decimals are given) ending at them."""
    if not isinstance(decs, (list, tuple)) or len(decs) < 2:
        return "a chain names two or more steps"
    if any(not isinstance(k, int) or isinstance(k, bool) or k < 0 for k in decs):
        return "every step is a count of decimals"
    if any(decs[i] <= decs[i + 1] for i in range(len(decs) - 1)):
        return "the steps decline"
    if decs[0] > ROUNDING_CHAIN_MAX_DEC:
        return "the first step is finer than %d decimals" % ROUNDING_CHAIN_MAX_DEC
    if printed_dec is not None and decs[-1] != printed_dec:
        return "the chain ends at the print's own decimals"
    return ""


def within_tolerance(reproduced, pub_val, tol):
    """The `tolerance` row's fence (the README's `tolerance` row): identical iff
    |reproduced - published| <= tolerance."""
    if not is_num(tol) or tol < 0:
        return False
    if is_num(reproduced):
        return abs(reproduced - pub_val) <= tol
    if is_range(reproduced):
        return (reproduced["min"] - tol) <= pub_val <= (reproduced["max"] + tol)
    return False


# ---- earliest_logdifference helpers (WORKFLOW.md 7.2 row `earliest_logdifference`).
# Shipped-artefact evidence for a suspect row is a
# FILE-LIKE TOKEN -- a stem of two or more name characters followed by a log /
# data / document / code extension, or an archive/ path -- in the row's note or
# label; a word such as "deposit" alone names none, and initials ("per J.M.",
# "e.g.", "i.e.") are not file tokens (the stem is one letter, and a letter-dot
# never precedes a file name).
LOG_EVIDENCE_RE = re.compile(
    r"(?i)\barchive/[\w./-]+|(?<![\w.])(?<![A-Za-z]\.)[\w][\w-]+(?:\.[\w-]+)*\.(?:log|txt|out|lst|"
    r"smcl|rout|mat|dta|xlsx?|csv|tsv|html?|pdf|tex|rtf|json|nb|md|rds|rdata|sav|do|ado|m|r|py|"
    r"ipynb|prn|dat|res|est|ster)(?![\w.])")
LOG_SCALES = ((1.0, "x1"), (100.0, "x100"), (0.01, "/100"))
# A logged string is ONE plain number in the engine's own float format: an
# optional sign (+, -, the unicode minus), digits with optional thousands
# separators, a leading-dot fraction (.235), an exponent (2.35e+00, 2.3500e-01,
# 1e5), an optional trailing percent sign. A parenthesised / bracketed number is
# NOT the value (in a log it is usually an SE), prose, a pointer, True, NaN, an
# expression or a missing-value mark are not numbers: each decides nothing.
LOGGED_NUM_RE = re.compile(r"^[-+−]?(?:\d[\d,]*(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?%?$")


def parse_logged(s):
    """The logged string as one number, else None (see LOGGED_NUM_RE)."""
    if is_num(s):
        s = fmt_num(s)
    if not isinstance(s, str):
        return None
    t = s.strip()
    if not LOGGED_NUM_RE.match(t):
        return None
    t = t.replace(",", "").replace("−", "-").rstrip("%")
    try:
        x = float(t)
    except ValueError:
        return None
    return x if math.isfinite(x) else None


# The fixed rendering family (WORKFLOW.md 7.2): scale x1, x100 or /100; either
# sign; rounding or truncation at the printed digits. The exemption is MECHANICAL: no
# marker is required and no status is read (the README books no reading on an agreeing
# row); the matched rendering is reported in the sidecar, never in the ledger.
LOG_SIGNS = ((1.0, ""), (-1.0, " sign"))


def log_renders_print(x, pv, dec):
    """-> the name of the fixed-family rendering under which the log number x gives
    the printed value pv at `dec` decimals ("x1 rounding", "x100 truncation sign",
    ...), else None. Rounding at scale x1 with the sign as printed is tried first;
    then scale x100 and /100, either sign, rounding or truncation at the printed
    digits. No note, no marker, no tolerance fence. A scaled candidate never matches
    a print that is zero at its precision."""
    if rounds_to(x, pv, dec) is True:
        return "x1 rounding"
    zero = fixed(dec, abs(pv)) == fixed(dec, 0.0)
    for scale, name in LOG_SCALES:
        if scale != 1.0 and zero:
            continue
        for sign, sname in LOG_SIGNS:
            y = x * scale * sign
            if rounds_to(y, pv, dec) is True:
                return "%s rounding%s" % (name, sname)
            if truncates_to(y, pv, dec) is True:
                return "%s truncation%s" % (name, sname)
    return None


def log_suspect(v, x, logged):
    """True when the logged string is the row's own reproduced value to all
    digits, that value is not a whole number, and neither the label nor the
    `original_script` names a shipped artefact (the README's `logged` row: the package
    log's own string, not the port's) -- a port output booked as a log, never a log; such a
    row decides nothing. A whole number (a count: observations, clusters, a whole
    percentage) is written with the same digits by every output, so its equality with
    the reproduced value tells nothing and the row stays in the comparison."""
    rep_ = v.get("reproduced")
    if not is_num(rep_) or x != rep_:
        return False
    if float(rep_).is_integer():
        return False
    return not LOG_EVIDENCE_RE.search("%s %s" % (v.get("label") or "", v.get("original_script") or ""))


def fmt_num(x):
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, int):
        return str(x)
    if isinstance(x, float):
        if math.isinf(x):
            return "Inf" if x > 0 else "-Inf"
        if math.isnan(x):
            return "NaN"
        if x == int(x) and abs(x) < 1e15:
            return repr(x)
        return repr(x)
    if is_range(x):
        return "[%s, %s]" % (fmt_num(x["min"]), fmt_num(x["max"]))
    return str(x)


def fmt_inferential(inf):
    if not inf:
        return ""
    parts = []
    for row in inf:
        if isinstance(row, dict):
            stat = str(row.get("stat", "")).strip()
            printed = str(row.get("printed", "")).strip()
            parts.append("%s=%s" % (stat, printed) if stat else printed)
        else:
            parts.append(str(row))
    return "; ".join(p for p in parts if p)


_CURRENCY = "$£€¥"


def printed_digits(s):
    """The digit string of a printed value for the exact test: whitespace
    removed, the minus glyph normalised, one outer ( ) / [ ] / { } wrapper, a
    currency glyph, thousands separators and a trailing percent sign dropped,
    a leading-dot print given its zero (.118 -> 0.118), the significance marks
    dropped, the middle dot mapped and an exponent resolved to the digits at
    the place of its last mantissa digit (1.2e-3 -> 0.0012) as parse_published
    reads them (one reader of the printed string, so the comparison legs
    and the significant-figure inference reach a starred, middle-dot or
    exponent print) -- glyphs, wrappers, marks and the zero before the
    point are renderings; sign, digits, the decimal point and every trailing
    zero are kept."""
    t = _middle_dot_form(str(s or "").strip())[0]        # before the whitespace strip: parse_published's reading
    t = re.sub(r"\s+", "", t).replace("−", "-")
    t = re.sub("[%s]" % re.escape(PRINT_MARKS), "", t)
    if re.search(r"\d\.?[eE][-+]?\d", t):                 # an exponent print (1.E-04 included): its digits at the printed place
        if parse_published(s) is not None:
            core = re.sub(r"[(){}\[\]$%,]", "", t)
            try:                                              # exact decimal digits (1e99 is a one and ninety-nine
                return format(decimal.Decimal(core), "f")     # zeros, 1.50e2 is 150), never a binary expansion
            except decimal.InvalidOperation:
                pass
    if len(t) >= 2 and t[0] + t[-1] in ("()", "[]", "{}"):
        t = t[1:-1]
    t = t.rstrip("%")
    if t[:1] in _CURRENCY:
        t = t[1:]
    elif t[:1] == "-" and t[1:2] in _CURRENCY:
        t = "-" + t[2:]
    t = t.replace(",", "")
    if t.startswith("."):            # a leading-dot print (.118) is 0.118 at its
        t = "0" + t                  # printed decimals (parse_published reads it so)
    elif t.startswith("-."):
        t = "-0" + t[1:]
    return t


def compare_appearances(v, rows):
    """Every appearance of one values row with its verdict, read as derive() reads the
    run-difference class from the row's `status` (the README: a REPRODUCED value meets a
    leg of the comparison rule and carries no mark even where its digits differ from the
    print; a DIFFERS value meets none and records a reason): False -- a run-difference
    member, every appearance of a DIFFERS row; True -- the print is reproduced, every
    appearance of a REPRODUCED row whose leg the database-wide comparison met; None --
    nothing the database-wide comparison decided, the appearances of a REPRODUCED row on
    the `recorded-status` leg (the status recorded by the article's own verification run
    stands without a leg). [] for a row with no port value (a NONRUNNABLE, NOT-REPRODUCIBLE
    or IN-PROGRESS row). Whether the named leg holds against the print is the validator's
    question (leg_holds), never a second verdict here: one oracle, the status."""
    r = v.get("reproduced")
    cls = row_class(v)
    if r is None or cls not in ("reproduced", "differs"):
        return []
    if cls == "differs":
        ok = False
    elif v.get("comparison_leg") == "recorded-status":
        ok = None
    else:
        ok = True
    return [(a, ok) for a in rows if isinstance(a, dict)]


def is_resampling_row(v):
    """The resampling subcategory of the 7.1 Summary: a REPRODUCED row on the port-mc-3se
    leg (within three times the port's own resampling error), or one whose port value is a
    range (a reproduction allowed to be an interval only under true mathematical
    indeterminacy); derive_summary's `resampling` count reads this one test."""
    return bool(is_range(v.get("reproduced")) or v.get("comparison_leg") == "port-mc-3se")


def disagreeing_appearances(v, rows):
    """The appearances of one values row that are run-difference members: the False
    verdicts of compare_appearances. derive()'s earliest_rundifference selection and the
    7.1 Summary's failed count read this one list, so the two never disagree on a ledger."""
    return [a for a, ok in compare_appearances(v, rows) if ok is False]


def reproducing_base(v, rows):
    """True when the value is a base this audit reproduced AT THE PRINT: its `status` is
    REPRODUCED and its `reproduced` is a number or a range (not null) -- the README's
    REPRODUCED cell, the recorded-status leg included. A value whose reproduction DIFFERS
    from its print is a reconstruction's number, not the archive's, and is no base for an
    exercise variant: its rows are not evidence of eligibility and never the champion
    (the eligibility rule: eligibility needs an executable chain that produces the
    printed value; no improvement on a value the port does not produce or produces differently).
    The validator's S20 / S21, C3, C4 and C5 read this one function."""
    if not isinstance(v, dict) or v.get("reproduced") is None:
        return False
    return row_class(v) == "reproduced"


def base_class(v, rows):
    """'reproducing' (reproducing_base), 'differs' (a non-null reproduced value under any
    other status), or 'null' (no reproduced value)."""
    if not isinstance(v, dict) or v.get("reproduced") is None:
        return "null"
    return "reproducing" if reproducing_base(v, rows) else "differs"


def printed_appearance(a):
    """True when an appearance's `published` string is a PRINTED number: it states
    a number (states_a_number, the print anchor of WORKFLOW.md 7.2, read under
    the label rule) and is no audit description of a figure element (audit_description). The
    appearance that makes its value a printed reproducing base (printed_base) and
    fills a largest_* companion (derive()'s earliest_printed)."""
    return (isinstance(a, dict) and bool(states_a_number(a.get("published")))
            and audit_description(a.get("published")) is None)


def printed_base(v, rows):
    """True when the value is a reproducing base (reproducing_base) that the
    article states AS A NUMBER: an appearance of it states a number and is no
    audit description of a figure element (printed_appearance). The one
    predicate under which an exercise row is evidence of eligibility
    (derive()'s eligibility: such rows force
    `<exercise>_eligible` yes) and its value a champion candidate
    (largest_change) -- the WORKFLOW.md 7.2 rows' phrase (we can reproduce a reported value, a
    point estimate) read as printed as a number: the eligibility rule
    (eligibility needs an executable chain that hits the print) and the
    printed-champion rule. A reproducing
    base that has no appearance stating a number (words that state none, or
    a figure element read by the audit) is a record, not evidence. A
    range-valued base -- a value whose `reproduced` is an interval {min, max},
    not a number (the README allows the range only under true mathematical
    indeterminacy) -- is no printed
    reproducing base either: it can fill no `largest_*_published_full` (the
    full-precision companion, WORKFLOW.md 7.2, of `_published_rounded`), the reading
    largest_change already applies to a champion's base (is_num(base)), and
    such a base is a record, not evidence. The validator's C3 / C5 and its
    S20 / S21 on the `*_eligible` cells read this one function."""
    if not reproducing_base(v, rows):
        return False
    if is_range(v.get("reproduced")):
        return False
    return any(printed_appearance(a) for a in rows)


def cell(v):
    v = "" if v is None else str(v)
    v = re.sub(r"\s*\n\s*", " ", v).strip()
    return v.replace("|", "\\|") if v else "—"


# ------------------------------------------------------------ findings.md
FIELD_NAMES = set(DB_COLUMNS)


# The deliberately marked statement shapes of a findings card (the statement of
# record the validator's S20-S22 read): a table row, a bare field name opening the
# line (after a bullet or a list number), a back-quoted name with its closing quote
# before the `:` / `=`, or a bold name. A mention inside prose ("requires
# `field=yes`", "(`field = no` in the ledger)") is not a statement of the field.
_RECORD_NAMES = "|".join(sorted(FIELD_NAMES, key=len, reverse=True))
RECORD_TABLE_RE = re.compile(r"^\|\s*[`*_]*(%s)[`*_]*\s*\|\s*(.*?)\s*\|" % _RECORD_NAMES)
# a marked name followed by its operator: back-quoted (`field` = value, or **`field` = value**
# wrapped in bold), bold (**field**: value, or **field: value** with the operator inside the
# bold) or bare (field: value); the operator sits outside the quotes, so "`field = no`" is a
# mention. A run of names sharing one operator
# ("`a` / `b` / `c`: no", "`a`, `b` = `no`", "**a** / **b**: `no` / `no`") states each of them
_RECORD_NAME_FORM = (r"(?:(?:\*\*)?`(%s)`(?:\*\*)?|\*\*(%s)\*\*|\*\*(%s)(?=\s*[:=])|(?<![A-Za-z0-9_`*])(%s)(?![A-Za-z0-9_`*]))"
                     % (_RECORD_NAMES, _RECORD_NAMES, _RECORD_NAMES, _RECORD_NAMES))
RECORD_NAME_ONE_RE = re.compile(_RECORD_NAME_FORM)
RECORD_NAME_RE = re.compile(r"%s(?:\s*(?:/|,|&|\band\b)\s*%s)*\s*(?::|=)\s*"
                            % (_RECORD_NAME_FORM, _RECORD_NAME_FORM))
# where a statement may stand: a bare name only at the line's start (after a bullet, a
# list number or a heading marker); a marked name (back-quoted or bold) there too, or after
# a joint -- a label's colon or its closing sentence ("**Eligibility.** `a` = yes"), a
# semicolon, a comma, a closing parenthesis, a dash, "and" or "&" -- the joints of a line
# that states several calls ("Eligibility under rule (a): `a`=yes and `b`=yes (...); `c`=no").
# A name after prose ("because it requires `field` = yes", "so `field` = no is booked",
# "scoped to field=yes", "(multistart: field=yes and ...)", "definitions (`field` = yes ...")
# stands after a word or an opening parenthesis, not a joint, and is a mention
RECORD_LINE_START_RE = re.compile(r"^\s*(?:[-*+]|\d+\.|#+)?\s*$")
RECORD_JOINT_RE = re.compile(r"(?::|;|,|\.|!|\?|\)|--|\u2014|&|\band)[*_\s]*$")
RECORD_FENCE_RE = re.compile(r"^\s*(?:```|~~~)")
# a four-space or tab indent is a code block unless it opens a nested list item
RECORD_INDENT_RE = re.compile(r"^(?: {4}|\t)(?![-*+]\s|\d+[.)]\s)")
# a value ends before the joint that introduces the next statement (the comma, the
# semicolon, "and", the dash, the sentence's period), and the last value of a line at
# the sentence end (a period followed by a capital or a marked token) -- never at a
# "p. 771"
RECORD_VALUE_TAIL_RE = re.compile(r"\s*(?:,|;|:|--|\u2014|&|\band|\.)\s*$")
RECORD_SENTENCE_END_RE = re.compile(r"\.\s+(?=[A-Z`*\[(_\"\u201c])")
# ... or before a joint that introduces another field's name without an operator ("65.10,
# `earliest_rundifference_published_inferential` blank")
RECORD_NEXT_NAME_RE = re.compile(r"\s*(?:,|;|:|--|\u2014|&|\band|\.)\s+(?:`|\*\*)(?:%s)(?:`|\*\*)" % _RECORD_NAMES)
# a statement's remark (after its dash) is bounded at the next marked name with an operator:
# "1.6 -- max of ... (...; 3 runs, median); `b` = 1.77" and "... 1150 s). `b` = 1 (the WORKFLOW.md 7.2
# sentinel)" state two. The hypothetical idiom, a marked name after a label naming
# a condition ("Flip condition: `improvement_eligible` = yes and such an estimate
# reproduced"), is a mention: what would flip the cell, not what it is
RECORD_CONDITION_RE = re.compile(r"(?i)\b(?:flip\s+)?conditions?\s*:\s*$")
# a `_published_rounded` right-hand side that is prose naming a derivation (a lower-case
# determiner opening it, the ledger's own words inside, no digit) states no value
RECORD_PROSE_RE = re.compile(r"^(?:the|that|this|its|an?)\s.*\b(?:appearance|string|value|cell|print(?:ed)?|rendering|derivation|ledger|row)\b")
# the record among several statements of one field (record_of_statements; the validator's
# S21 (c) reads the record through it, and its CHAIN_SUPERSEDED_RE is RECORD_SUPERSEDED_RE
# byte for byte, asserted by the ledger selftest): a statement withdrawn at its value -- the
# marker opens its value clause ("yes (superseded)", "no -- retired: ...") -- is never the
# record; between differing statements the later supersedes the earlier when either carries
# a supersession marker anywhere in its value clause ("yes -- supersedes the earlier `no`",
# "(supersedes the earlier no)", "no -- the earlier `yes` is superseded"); without one the
# differing values are the S21 (c) error and no record. The value clause, not the line: a
# table row's note saying an earlier call "is superseded" is not part of the row's value
RECORD_SUPERSEDED_RE = re.compile(
    r"(?i)\b(?:superseded|supersedes?|replaced by|replaces|retracted|withdrawn|was booked"
    r"|previously booked|formerly|no longer|old champion|prior champion|earlier champion"
    r"|retired)\b")
RECORD_RETIRED_RE = re.compile(
    r"(?i)^[`*_\s]*\S+?[`*_.]*\s*(?:\(|--|\u2014|-|;|,|:)?\s*(?:the\s+|now\s+)?(?:superseded|retracted"
    r"|withdrawn|retired|was booked|previously booked|formerly|no longer|replaced by|old champion"
    r"|prior champion|earlier champion)\b")


def statements_of_record(text):
    """[(lineno, field, raw, line)] -- the deliberately marked statements of a
    findings card in reading order, table rows first, then the inline
    statements in document order. A table row `| field | value |` is one; on
    any other line a marked name with its operator (`field` = value,
    **`field` = value**, **field**: value or **field: value**) is one where it stands at the line's
    start (after a bullet, a list number or a heading marker) or after a joint
    -- a label's colon or its closing sentence, a semicolon, a comma, a closing
    parenthesis, a dash, "and" or "&" -- and a bare name (field: value) only at
    the line's start; a run of names sharing one operator ("`a` / `b` / `c`:
    no", "`a`, `b` = `no`", "**a** / **b**: `no` / `no`") states each of them;
    each value is bounded at the next semicolon or the next statement (the live
    shape "Eligibility under rule (a): `a`=yes and `b`=yes (...); `c`=no (...);
    `d`=no (...)" states four). A value ends before the joint that introduces
    the next statement (`a` = SE=(.0018), `b` = -.0000 states "SE=(.0018)"),
    and the last value of a line at the next semicolon -- a
    `_published_inferential` value keeps its semicolons ("SE=(.046); County
    cluster SE=(.003)") and ends at the next statement or the line -- or at
    the sentence end (a period before a capital or a marked token). A mention
    inside prose ("because it requires `field` = yes", "so `field` = no is
    booked", "scoped to field=yes", "(multistart: field=yes and ...)",
    "(`field = no` in the ledger)") is not a statement, nor is the
    hypothetical idiom, a marked name after a label naming a condition ("Flip
    condition: `a` = yes and such an estimate reproduced"); a statement's
    remark is bounded at the next marked name with an operator, which states
    the next field; lines inside a fenced
    code block (a fence that a later fence closes; a lone fence line is prose)
    or a four-space code block (not a nested list item) are not read. Two
    latent shapes: a sentence wrapped onto a line that begins with a field
    name, and a marked name after a joint inside a sentence ("We did not run
    it, and `improvement_eligible` = yes would be wrong here." reads yes). The
    reader the validator's S20-S22 use; derive() reads the *_eligible
    judgement through record_of_statements()."""
    lines = (text or "").split("\n")
    tab, inl = [], []
    # a fence opens a block only where a later fence closes it (a lone fence line is prose)
    fence_at = [i for i, l in enumerate(lines) if RECORD_FENCE_RE.match(l)]
    fence_at = set(fence_at[:len(fence_at) - len(fence_at) % 2])
    fenced = False
    for i, line in enumerate(lines, 1):
        if (i - 1) in fence_at:
            fenced = not fenced
            continue
        if fenced or RECORD_INDENT_RE.match(line):
            continue
        m = RECORD_TABLE_RE.match(line)
        if m:
            tab.append((i, m.group(1), m.group(2), line))
            continue
        hits = []
        for h in RECORD_NAME_RE.finditer(line):
            names = [n.group(1) or n.group(2) or n.group(3) or n.group(4)
                     for n in RECORD_NAME_ONE_RE.finditer(h.group(0))]
            pre = line[:h.start()].rstrip()
            at_start = RECORD_LINE_START_RE.match(pre) is not None
            marked = RECORD_NAME_ONE_RE.match(h.group(0)).group(4) is None
            if RECORD_CONDITION_RE.search(pre):
                continue
            if at_start or (marked and RECORD_JOINT_RE.search(pre)):
                hits.append((h, names))
        for k, (h, names) in enumerate(hits):
            if k + 1 < len(hits):
                # up to the next statement, less the joint that introduces it
                seg = RECORD_VALUE_TAIL_RE.sub("", line[h.end():hits[k + 1][0].start()])
            else:
                seg = line[h.end():]
            if not any(n.endswith("_published_inferential") for n in names):
                # the next semicolon outside brackets ("(pixel read; no numeral printed)" is one value)
                depth = 0
                for j, ch in enumerate(seg):
                    depth += (ch in "([{") - (ch in ")]}")
                    if ch == ";" and depth <= 0:
                        seg = seg[:j]
                        break
            m = RECORD_SENTENCE_END_RE.search(seg)
            if m:
                seg = seg[:m.start()]
            m = RECORD_NEXT_NAME_RE.search(seg)
            if m:
                seg = seg[:m.start()]
            seg = re.sub(r"\.\s*$", "", seg.rstrip())   # the sentence's period
            raw = seg.strip()
            parts = [x.strip() for x in re.split(r" \u2014 | -- ", raw, maxsplit=1)[0].split("/")]
            for j, field in enumerate(names):
                inl.append((i, field, parts[j] if len(names) > 1 and len(parts) == len(names) else raw, line))
    return tab + inl


def record_of_statements(stmts, normalise):
    """The statement of record per field from statements_of_record(), one rule
    shared with the validator's S21 (c): a statement withdrawn at its value --
    the marker opens its value clause (RECORD_RETIRED_RE: "yes (superseded)",
    "no -- retired: ...") -- is never the record; a statement whose value the
    field's vocabulary does not admit (normalise -> None) is not one either;
    between the remaining statements of a field with differing values, in
    document order, the later supersedes the earlier ones when either carries
    a supersession marker anywhere in its value clause (RECORD_SUPERSEDED_RE:
    "yes -- supersedes the earlier `no`", "(supersedes the earlier no)", "no
    -- the earlier `yes` is superseded"); the statements left are the live
    ones: exactly one distinct value among them is the record, more than one
    is no record (the validator's S21 (c) error); distinct under
    statement_agrees() -- numbers at the coarser of the two precisions (4.2
    and 4.20 are one value), printed strings rendering-normalised, tokens
    exactly -- the one distinctness S21 (c) reads too. A marker elsewhere on
    the line (a table row's note, prose after the semicolon) is not in the
    value clause. -> (record: {field: (value, lineno, line)}, live: {field:
    [(value, lineno)]}, unparsed: {field: (raw, lineno)})."""
    record, live, unparsed = {}, {}, {}
    for ln, field, raw, line in stmts:
        val = normalise(field, raw)
        if val is None:
            unparsed.setdefault(field, (raw.strip(), ln))
            continue
        if RECORD_RETIRED_RE.search(raw):
            continue
        live.setdefault(field, []).append((val, ln, line, RECORD_SUPERSEDED_RE.search(raw) is not None))
    for field, items in live.items():
        kept = []
        for item in sorted(items, key=lambda x: x[1]):
            if kept and item[0] != kept[-1][0] and (item[3] or any(k[3] for k in kept)):
                kept = [item]
            else:
                kept.append(item)
        live[field] = kept
        distinct = []
        for val, ln, line, _ in kept:
            if not any(statement_agrees(field, val, v0) for v0, _, _ in distinct):
                distinct.append((val, ln, line))
        if len(distinct) == 1:
            record[field] = distinct[0]
    return record, {f: [(v, ln) for v, ln, _, _ in items] for f, items in live.items()}, unparsed


# the one distinctness of two statements of a field (record_of_statements above and the
# validator's S21 (c)): numbers at the coarser of the two precisions (a findings statement
# quotes a cell at fewer digits; gains at two significant figures), printed strings
# rendering-normalised (brackets, glyphs, spacing), tokens exactly. The validator's
# shipped-cell comparison (_chain_stmt_agrees) reads the same rules; the ledger selftest
# asserts the two agree on a battery.
AGREE_GAIN_RE = re.compile(r"^largest_(?:reimplementation|reformulation)_(?:gain|baseline)$")
AGREE_CHANGE_RE = re.compile(r"^largest_(?:dropobs|multistart|precision)_change$")
AGREE_FULL_RE = re.compile(r"_(?:published|alternative)_full$")
AGREE_STRING_RE = re.compile(r"_published_(?:rounded|inferential)$")
AGREE_GLYPHS = (("\u2217", "*"), ("\u2212", "-"), ("\u00a0", " "), ("\u2009", " "),
                ("\u202f", " "), ("\\|", "|"))


def _agree_float(s):
    t = (s or "").strip().replace("\u2212", "-").replace(",", "")
    if t.lower() in ("inf", "+inf", "infinity", "+infinity"):
        return float("inf")
    if t.lower() in ("-inf", "-infinity"):
        return float("-inf")
    try:
        return float(t)
    except ValueError:
        return None


def _agree_round_sf(x, sf):
    if x == 0:
        return 0.0
    mag = int(math.floor(math.log10(abs(x))))
    return round(x, sf - 1 - mag)


def _agree_num_at_booked(shipped, derived):
    """`derived` agrees with `shipped` at the digits `shipped` carries (never
    coarser than two significant figures)."""
    a, b = _agree_float(shipped), _agree_float(derived)
    if a is None or b is None:
        return (shipped or "").strip() == (derived or "").strip()
    if math.isinf(a) or math.isinf(b):
        return a == b
    t = (shipped or "").strip().lower().replace("\u2212", "-").replace(",", "").lstrip("+-")
    if "e" in t:
        mant = t.split("e")[0]
        sig = len(re.sub(r"[^0-9]", "", mant).lstrip("0")) or 1
        sig = max(sig, 2)
        if a == 0:
            return abs(b) < 0.5 * 10 ** (-sig)
        mag = int(math.floor(math.log10(abs(a))))
        tol = 0.5 * 10 ** (mag - sig + 1)
    elif "." in t and t.split(".")[1]:
        dec = len(t.split(".")[1])
        tol = 0.5 * 10 ** (-dec)
    else:
        # an integer, or "1." with no decimals (a sentence's period): the integer's tolerance
        t = t.rstrip(".")
        digits = len(t.lstrip("0")) or 1
        sig = max(2, digits)
        tol = 0.5 * 10 ** (len(t.lstrip("0") or "0") - sig) if t.lstrip("0") else 0.05
    return abs(a - b) <= tol * (1 + 1e-9) + 1e-15


def _agree_num_coarse(a_s, b_s, two_sf=False):
    """Two numeric strings agree at the coarser of their precisions; `two_sf`
    compares at two significant figures (the gain convention)."""
    a, b = _agree_float(a_s), _agree_float(b_s)
    if a is None or b is None:
        return (a_s or "").strip() == (b_s or "").strip()
    if math.isinf(a) or math.isinf(b):
        return a == b
    if two_sf:
        return _agree_round_sf(a, 2) == _agree_round_sf(b, 2)

    def digits(t):
        t = t.strip().lower().replace("\u2212", "-").replace(",", "").lstrip("+-")
        mant = t.split("e")[0]
        return len(re.sub(r"[^0-9]", "", mant).lstrip("0")) or 1
    if digits(a_s) <= digits(b_s):
        return _agree_num_at_booked(a_s, b_s)
    return _agree_num_at_booked(b_s, a_s)


def _agree_drop_qualifiers(s):
    """A parenthesised group of words inside an inferential value is a qualifier
    of the statistic's name or a remark ("p (joint F-test, col. (4))=.000",
    "significance=* (significant at the 5 percent level)"), not the printed
    number: dropped, innermost first; a group of digits is the printed number
    ("SE=(0.456)") and keeps its content."""
    while True:
        m = re.search(r"\(([^()]*)\)", s)
        if not m:
            return s
        g = m.group(1)
        numeric = re.search(r"\d", g) and re.match(r"^[\s\d.,+\-\u2212eE\u00d7x^*/%:;<>=]*$", g)
        s = s[:m.start()] + (g if numeric or not re.search(r"[A-Za-z]", g) else "") + s[m.end():]


def _agree_norm_string(s, inferential=False):
    s = s or ""
    for a, b in AGREE_GLYPHS:
        s = s.replace(a, b)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\.$", "", s).strip()   # a terminal sentence period is not the string's
    if inferential:
        s = _agree_drop_qualifiers(s)
    # a trailing parenthetical after a space is a remark ("-0.03 (appearance
    # `article_body_p4063_4`)"), not the printed string; an inferential value is read by its
    # grammar already, and "SE (0.456)" is a rendering of "SE=(0.456)"
    if not inferential:
        s = re.sub(r"\s+\([^()]*\)$", "", s)
    if inferential:
        s = re.sub(r"[\s=()\[\]{}]", "", s).replace(",", ";")
    else:
        s = re.sub(r"[()\[\]{}]", "", s)
    return s


def statement_agrees(field, a, b):
    """Two statements of `field` name one value: numbers at the coarser of the
    two precisions (gains at two significant figures), printed strings
    rendering-normalised, tokens exactly."""
    a = (a or "").strip()
    b = (b or "").strip()
    if (AGREE_GAIN_RE.match(field) or AGREE_CHANGE_RE.match(field) or AGREE_FULL_RE.search(field)
            or field == "earliest_rundifference_published_full"):
        return _agree_num_coarse(a, b, two_sf=bool(AGREE_GAIN_RE.match(field)))
    if AGREE_STRING_RE.search(field):
        inf = field.endswith("_inferential")
        na, nb = _agree_norm_string(a, inf), _agree_norm_string(b, inf)
        if inf and na and nb and na != nb:
            # a findings statement may carry prose after the value ("SE=(0.058) derive from
            # `article_body_p1380_14`"), and the ledger's rendering may gloss the card's
            # ("significance=* (significant at the 5 percent level)" / "significance=*"):
            # the two agree when one opens the other and the remainder is not more digits
            short, long_ = (na, nb) if len(na) < len(nb) else (nb, na)
            return long_.startswith(short) and not long_[len(short):len(short) + 1].isdigit()
        return na == nb
    return a.lower() == b.lower()


def findings_statements(text):
    """Explicit `field: value` statements in findings.md -> {field: [values]}.
    Recognised shapes (the field name optionally back-quoted / bold):
      - **field**: value          | field | value |        field: value
      field = value               `field` = value          `field: value`
    """
    out = {}
    if not text:
        return out
    name_pat = r"[`*_]*(%s)[`*_]*" % "|".join(sorted(FIELD_NAMES, key=len,
                                                     reverse=True))
    # table rows
    for m in re.finditer(r"^\|\s*%s\s*\|\s*(.*?)\s*\|" % name_pat, text, re.M):
        out.setdefault(m.group(1), []).append(m.group(2))
    # bullet / inline statements; value runs to end of line
    for m in re.finditer(r"(?<![A-Za-z0-9_])%s[`*_]*\s*(?::|=)\s*(.+)$" % name_pat,
                         text, re.M):
        out.setdefault(m.group(1), []).append(m.group(2))
    return out


def clean_statement(field, raw):
    """Normalise one explicit statement to a csv-ready value, or None if the
    statement carries no WORKFLOW.md 7.2 token / no link (e.g. 'not booked'). An ENUMS
    field's token stands unless a letter or a digit follows it directly
    (enum_token_tail_ok, the separator rule, a deny list; the marker run
    aside): "no adjudication -- ..." is a prose continuation and states nothing."""
    v = raw.strip()
    v = v.split(" — ")[0].split(" -- ")[0].strip()
    # a value wrapped whole in one marker (**yes**, `no`, "-0.08", a curly-quoted string)
    # is unwrapped; then a leading marker run is dropped, and a trailing one only for the
    # token fields -- a printed string keeps its significance stars (".169***")
    while True:
        m = re.match(r"^(?:\*\*(.+)\*\*|`(.+)`|_(.+)_|\*(.+)\*|[\"\u201c]([^\"\u201d]+)[\"\u201d].*|'([^']+)'.*)$", v)
        if not m:
            break
        v = next(g for g in m.groups() if g is not None).strip()
    v = re.sub(r"^[`*_\s]+", "", v)
    if field in ENUMS or field in LINK_FIELDS or field in FLOAT_FIELDS:
        v = re.sub(r"[`*_]+$", "", v).strip()
    else:
        v = re.sub(r"`+$", "", v).strip()
    if (field in FLOAT_FIELDS or AGREE_GAIN_RE.match(field) or AGREE_CHANGE_RE.match(field)
            or AGREE_FULL_RE.search(field)):
        # an arithmetic statement -- the whole value an expression of numbers -- states its
        # result ("77.48/32.08 = 2.4" states 2.4); a remark's "=" is not one
        m = re.match(r"^[-+\u2212\d.,eE\s/*\u00d7\u00f7()|]+=\s*([-+\u2212]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)$", v)
        if m:
            v = m.group(1)
    if field.endswith("_published_rounded") and v.lower().rstrip(".") not in BLANK_TOKENS \
            and not re.search(r"\d", v) and RECORD_PROSE_RE.match(v):
        # a right-hand side that is prose naming a derivation ("the printed string of that
        # appearance"), not a literal of the printed-string vocabulary, states no value: neither
        # a record nor a contradiction (the validator names it as unparsed)
        return None
    if field.endswith("_published_inferential") and v.lower().rstrip(".") not in BLANK_TOKENS:
        # the field's grammar is "STAT=printed; STAT=printed" (its definition above): a
        # statement without an "=" ("the champion prints no inferential statistic",
        # "t-statistic -.27") carries no value of the field's kind; prose after the value
        # ("SE=(0.058) derive from ...") is left to statement_agrees, which reads the
        # rendering that opens the other
        return v if "=" in v else None
    if field in ENUMS:
        # a token is the value unless a letter or a digit follows it directly (enum_token_tail_ok,
        # the separator rule's deny list): `no`, `no.`, `no (WORKFLOW.md 7.2)`, `no; the deposit ...`, `no - reason`,
        # "no / no" state no; "no adjudication" states nothing (None)
        low = v.lower()
        for tok in ENUMS[field]:
            t = tok.lower()
            if low == t or (low.startswith(t) and enum_token_tail_ok(low[len(t):])):
                return tok
        return None
    if field in LINK_FIELDS:
        v = v.strip("`*_ ")
        tok = v.split()[0].strip("`*_,;()") if v.split() else ""
        if tok.lower() in BLANK_TOKENS:
            return ""
        if field == "archive_doi":
            if re.match(r"^(doi:)?10\.\d{4,9}/\S+$", tok):
                return tok
            return None
        if re.match(r"^https?://\S+$", tok):
            return tok
        return None
    if field in FLOAT_FIELDS:
        tok = v.strip("`*_ ").split()[0].strip("`*_,;()") if v.strip() else ""
        try:
            float(tok)
            return tok
        except ValueError:
            return None
    return v or None


# ---------------------------------------------------------------- derive
def derive(case_dir):
    """-> (fields: {column: str}, report: the sidecar dict -- case, ledger_present,
    ledger_counts, basis: {column: str}, notes: [str], log_renderings, printconv,
    tolerance_verified, unprinted_candidates, print_classes)"""
    doi_safe = os.path.basename(os.path.normpath(case_dir))
    fields = {c: "" for c in DB_COLUMNS}
    basis = {c: "" for c in DB_COLUMNS}
    notes = []

    ledger_path = os.path.join(case_dir, "ledger", "ledger.json")
    findings_path = os.path.join(case_dir, "card", "findings.md")
    ledger = None
    if os.path.exists(ledger_path):
        try:
            with open(ledger_path, encoding="utf-8") as f:
                ledger = json.load(f)
            if (isinstance(ledger, dict) and all(
                    isinstance(ledger.get(k), list)
                    for k in ("values", "appearances", "alternatives"))):
                normalize_ledger(ledger)
            else:
                notes.append("ledger/ledger.json is not the three-table shape of the README; "
                             "ledger-derived fields have no basis")
                ledger = None
        except Exception as e:  # noqa: BLE001
            notes.append("ledger/ledger.json unparsable (%s); ledger-derived fields "
                         "have no basis" % e)
            ledger = None
    else:
        notes.append("ledger/ledger.json missing; ledger-derived fields have no basis")
    findings = ""
    if os.path.exists(findings_path):
        with open(findings_path, encoding="utf-8") as f:
            findings = f.read()

    # the statement of record per field (the deliberately marked shapes, the
    # validator's reading): the *_eligible judgement is read from it
    _record, _live, _unparsed = record_of_statements(statements_of_record(findings), clean_statement)
    record = {f: v for f, (v, _ln, _line) in _record.items()}
    for _field, _items in _live.items():
        _distinct = sorted({v for v, _ln in _items})
        if len(_distinct) > 1 and _field.endswith("_eligible"):
            notes.append("%s: findings.md states it more than once with different values (%s) and no "
                         "supersession marker on either: no statement of record (the "
                         "validator's S21 reads the same)"
                         % (_field, "; ".join("L%d %r" % (ln, v) for v, ln in _items)))
    stated_raw = findings_statements(findings)
    stated = {}
    for k, vals in stated_raw.items():
        cleaned = [clean_statement(k, v) for v in vals]
        cleaned = [c for c in cleaned if c is not None]
        if not cleaned:
            continue
        distinct = []
        for c in cleaned:
            if c not in distinct:
                distinct.append(c)
        stated[k] = distinct[0]
        if len(distinct) > 1 and not k.endswith("_eligible"):
            # the *_eligible fields are read through record_of_statements() above
            notes.append("findings.md states %s more than once with different values "
                         "%s; first taken" % (k, distinct))

    for _field, (_raw, _ln) in sorted(_unparsed.items(), key=lambda kv: kv[1][1]):
        if _field in ENUMS and _field not in stated:
            # a marked statement of an ENUMS field whose value is not one of its tokens
            # ("no adjudication -- ..."): it states nothing, and the cell is not filled from
            # it (the validator's S20 names the same statement as outside the enum)
            notes.append("%s statement: findings.md L%d states %r -- no WORKFLOW.md 7.2 token (%s); the field "
                         "is not stated there" % (_field, _ln, _raw[:80], " / ".join(ENUMS[_field])))
    values = ledger["values"] if ledger else []
    apps = ledger["appearances"] if ledger else []
    alts = ledger["alternatives"] if ledger else []
    vmap = {v.get("value_id"): v for v in values if isinstance(v, dict)}
    apps_by_value = {}
    for a in apps:
        if isinstance(a, dict):
            apps_by_value.setdefault(a.get("value_id"), []).append(a)

    def earliest_app(value_id):
        rows = apps_by_value.get(value_id, [])
        return min(rows, key=appearance_order) if rows else None

    def earliest_stating(value_id):
        """The value's earliest appearance whose print states a number (states_a_number),
        or None -- the print anchor of WORKFLOW.md 7.2 under the stated-number rule, read WITHOUT the audit exclusion:
        an audit description that also states a number ("1.75 (pixel read)") anchors
        earliest_nonrunnable and the run-difference family through this reader, while a
        champion and its largest_* companion read earliest_printed, which excludes it."""
        rows = [a for a in apps_by_value.get(value_id, [])
                if isinstance(a, dict) and states_a_number(a.get("published"))]
        return min(rows, key=appearance_order) if rows else None

    def earliest_printed(value_id):
        """The value's earliest PRINTED appearance (printed_appearance: one whose
        print states a number, states_a_number, and is no audit description of a
        figure element, audit_description) -- the appearance that makes the value
        a printed reproducing base (printed_base) and fills its largest_*
        companion; None where none is."""
        rows = [a for a in apps_by_value.get(value_id, []) if printed_appearance(a)]
        return min(rows, key=appearance_order) if rows else None

    # ---- earliest_nonrunnable: the earliest appearance STATING a number of a value in the
    # card's non-runnability class -- NONRUNNABLE:<label> with a package-fact label
    # (PACKAGE-DATA-ABSENT, PACKAGE-CODE-ABSENT) on a row the package declares runnable
    # (null_row_class; WORKFLOW.md 7.2) -- (states_a_number; WORKFLOW.md 7.2: numeric anchors
    # only -- a caption or a qualitative claim anchors nothing). A project-limit row
    # (SOFTWARE-UNAVAILABLE:<name>, COMPUTE-TOO-HIGH) never sets the anchor: it is reported in
    # findings.md, counted untested and leaves its section open, as is a NOT-REPRODUCIBLE row
    # under OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE the package does not declare not runnable; a
    # documented restriction (declares_runnable = no) is not an undocumented omission.
    unclassed_nulls = 0
    nr_hits = []
    nr_without_app = 0
    nr_no_anchor = []           # class members with appearances, none of them stating a number
    nr_word_anchors = []        # anchors that state a number in words only
    nr_contradicted = []        # a status that contradicts the row (a port value named, none carried)
    nr_declared = 0             # NONRUNNABLE rows the package declares not runnable (documented: not members)
    nr_project_limit = 0        # NONRUNNABLE rows under a limit of this project (not members; untested)
    for v in values:
        if not isinstance(v, dict) or "reproduced" not in v:
            continue
        if v["reproduced"] is None:
            # one reading with the Summary and the validator's C1 (null_row_class): the
            # NONRUNNABLE:<label> status, its label and the row's declaration are the class
            cls, contradiction = null_row_class(v)
            if contradiction:
                nr_contradicted.append("%s (%s)" % (v.get("value_id"), contradiction))
            if row_class(v) == "nonrunnable" and cls == "blocked":
                nr_declared += 1          # a documented restriction does not count (WORKFLOW.md 7.2)
            elif row_class(v) == "nonrunnable" and cls == "untested":
                nr_project_limit += 1     # a limit of this project never sets the anchor (WORKFLOW.md 7.2)
            elif cls == "nonrunnable":
                rows = apps_by_value.get(v.get("value_id"), [])
                anchors = [a for a in rows if isinstance(a, dict) and states_a_number(a.get("published"))]
                if anchors:
                    nr_hits.extend(anchors)
                elif rows:
                    nr_no_anchor.append(str(v.get("value_id")))
                else:
                    nr_without_app += 1
            else:
                unclassed_nulls += 1
    if nr_hits:
        e = min(nr_hits, key=appearance_order)
        fields["earliest_nonrunnable"] = e.get("section", "")
        basis["earliest_nonrunnable"] = "ledger: earliest NONRUNNABLE value at %s" % \
            e.get("appearance_id")
        if states_a_number(e.get("published")) == "number word":
            nr_word_anchors.append("%s (%s)" % (e.get("appearance_id"), e.get("published")))
    elif ledger and apps and not nr_without_app:
        fields["earliest_nonrunnable"] = "none"
        basis["earliest_nonrunnable"] = ("ledger: %d appearances, no value in the non-runnability class "
                                         "(a package-fact NONRUNNABLE label, declared runnable)%s"
                                         % (len(apps), " with an appearance stating a number" if nr_no_anchor else ""))
    else:
        notes.append("earliest_nonrunnable: no basis, the cell blank (%s%s)" % (
            "NONRUNNABLE values carry no appearance" if nr_without_app else
            ("ledger has no appearances" if ledger else "no ledger"),
            "; findings.md states %r, which fills no cell" % stated["earliest_nonrunnable"]
            if "earliest_nonrunnable" in stated else ""))
    if unclassed_nulls:
        notes.append("earliest_nonrunnable: %d null-reproduced value(s) whose status is "
                     "not NONRUNNABLE:<label> were not counted" % unclassed_nulls)
    if nr_no_anchor:
        notes.append("earliest_nonrunnable: %d NONRUNNABLE value(s) whose every appearance states no "
                     "number (a caption, a qualitative claim) anchor nothing (WORKFLOW.md 7.2: numeric "
                     "anchors only): %s" % (len(nr_no_anchor), ", ".join(nr_no_anchor[:6])))
    if nr_declared:
        notes.append("earliest_nonrunnable: %d NONRUNNABLE value(s) the package declares not runnable "
                     "(declares_runnable = no) are documented restrictions and not members (WORKFLOW.md 7.2)" % nr_declared)
    if nr_project_limit:
        notes.append("earliest_nonrunnable: %d NONRUNNABLE value(s) under a limit of this project "
                     "(SOFTWARE-UNAVAILABLE:<name>, COMPUTE-TOO-HIGH) are not members: reported in findings.md, "
                     "counted untested, and leave their section open in reproduction_status (WORKFLOW.md 7.2)"
                     % nr_project_limit)
    if nr_word_anchors:
        notes.append("earliest_nonrunnable: the anchor states its number in words only (a number word, "
                     "read as stating a quantity): %s" % "; ".join(nr_word_anchors))
    if nr_contradicted:
        notes.append("earliest_nonrunnable: %d null-reproduced value(s) carry a status that contradicts "
                     "the row (the validator refuses the ledger): kept out of the class: %s"
                     % (len(nr_contradicted), "; ".join(nr_contradicted[:6])))
    if ("earliest_nonrunnable" in stated and fields["earliest_nonrunnable"]
            and basis["earliest_nonrunnable"].startswith("ledger")
            and stated["earliest_nonrunnable"] != fields["earliest_nonrunnable"]):
        notes.append("earliest_nonrunnable: ledger derives %r, findings.md states %r; "
                     "ledger taken" % (fields["earliest_nonrunnable"],
                                       stated["earliest_nonrunnable"]))

    # ---- earliest_logdifference (WORKFLOW.md 7.2 row `earliest_logdifference`):
    # the run-difference selection below, over the
    # `logged` column -- values rows with log_checkable=yes whose logged string,
    # read as one number, renders the printed `published` at its printed
    # precision under none of the fixed family's renderings (log_renders_print:
    # scale x1 / x100 / /100, either sign, rounding or truncation; mechanical,
    # no note read, no tolerance fence; the sidecar names the match). Decides
    # nothing: a logged string or a print that is not one plain number, and a
    # suspect row (log_suspect: the logged string is the row's own reproduced
    # value, not a whole number, and no shipped artefact is named)
    ld_hits = []
    ld_checkable = ld_unparsable = 0
    ld_suspects = []
    ld_renderings = []              # rows exempted by a family rendering (the sidecar's, never the ledger's)
    for v in values:
        if not isinstance(v, dict):
            continue
        if str(v.get("log_checkable", "")).strip().lower() != "yes":
            continue
        ld_checkable += 1
        logged = v.get("logged")
        if is_num(logged):
            logged = fmt_num(logged)
        if not isinstance(logged, str) or not logged.strip():
            continue
        lv = parse_logged(logged)
        if lv is None:
            ld_unparsable += 1
            continue
        for a in apps_by_value.get(v.get("value_id"), []):
            pp = parse_published(a.get("published"))
            if pp is None:
                continue
            how = log_renders_print(lv, pp[0], pp[1])
            if how is not None:
                if how != "x1 rounding":       # exempted by a family rendering: the sidecar names it
                    ld_renderings.append({"value_id": v.get("value_id"),
                                          "appearance_id": a.get("appearance_id"),
                                          "logged": logged, "published": a.get("published"),
                                          "rendering": how})
                continue
            if log_suspect(v, lv, logged):
                ld_suspects.append(str(v.get("value_id")))
                continue
            ld_hits.append((a, v))
    if ld_hits:
        a, v = min(ld_hits, key=lambda t: appearance_order(t[0]))
        fields["earliest_logdifference"] = a.get("section", "")
        basis["earliest_logdifference"] = ("ledger: earliest appearance whose logged string "
                                           "differs from the print at printed precision: %s "
                                           "(logged %s, printed %s)"
                                           % (a.get("appearance_id"), v.get("logged"),
                                              a.get("published")))
    elif ledger and apps:
        fields["earliest_logdifference"] = "none"
        basis["earliest_logdifference"] = ("ledger: %d appearances, %d log-checkable row(s), no "
                                           "logged string differing at printed precision"
                                           % (len(apps), ld_checkable))
    else:
        notes.append("earliest_logdifference: no basis, the cell blank (%s%s)" % (
            "ledger has no appearances" if ledger else "no ledger",
            "; findings.md states %r, which fills no cell" % stated["earliest_logdifference"]
            if "earliest_logdifference" in stated else ""))
    if ld_unparsable:
        notes.append("earliest_logdifference: %d log-checkable row(s) whose logged string is "
                     "not a number compared nothing" % ld_unparsable)
    if ld_renderings:
        kinds = {}
        for r in ld_renderings:
            kinds[r["rendering"]] = kinds.get(r["rendering"], 0) + 1
        notes.append("earliest_logdifference: %d appearance(s) exempted by a fixed-family rendering "
                     "(%s); the matched rendering per row is in the sidecar's log_renderings"
                     % (len(ld_renderings), ", ".join("%s: %d" % kv for kv in sorted(kinds.items()))))
    if ld_suspects:
        seen = []
        for vid in ld_suspects:
            if vid not in seen:
                seen.append(vid)
        notes.append("earliest_logdifference: %d would-be member row(s) whose logged string is "
                     "the row's own reproduced value with no shipped artefact named decided "
                     "nothing: %s" % (len(seen), ", ".join(seen[:6])))
    if ("earliest_logdifference" in stated and fields["earliest_logdifference"]
            and basis["earliest_logdifference"].startswith("ledger")
            and stated["earliest_logdifference"] != fields["earliest_logdifference"]):
        notes.append("earliest_logdifference: ledger derives %r, findings.md states %r; "
                     "ledger taken" % (fields["earliest_logdifference"],
                                       stated["earliest_logdifference"]))

    # ---- earliest_rundifference (+ companions): the earliest run-difference member
    # STATING a number anchors the cell with its own cells, its print verbatim
    # (states_a_number; WORKFLOW.md 7.2: numeric anchors only); a DIFFERS-noted
    # qualitative claim stays a member of the 7.1 tally and anchors nothing
    rd_hits = []
    rd_qualitative = []         # values whose members state no number: they anchor nothing
    for v in values:
        if not isinstance(v, dict) or "reproduced" not in v:
            continue
        rows_v = apps_by_value.get(v.get("value_id"), [])
        bad = disagreeing_appearances(v, rows_v)
        for a in bad:
            # the anchors are the members that STATE a number (states_a_number); a
            # DIFFERS value printed as a qualitative claim stays a tally member and anchors nothing
            if states_a_number(a.get("published")):
                rd_hits.append((a, v))
            elif str(v.get("value_id")) not in rd_qualitative:
                rd_qualitative.append(str(v.get("value_id")))
    print_classes = {}
    refused_prints = {}
    for a in apps:
        if not isinstance(a, dict):
            continue
        cls = published_class(a.get("published"))
        print_classes[cls] = print_classes.get(cls, 0) + 1
        if cls in REFUSED_PRINT_CLASSES and vmap.get(a.get("value_id"), {}).get("reproduced") is not None:
            refused_prints[cls] = refused_prints.get(cls, 0) + 1
    if refused_prints:
        notes.append("%d printed appearance(s) on computed values refused by the print reader with the class "
                     "stated (%s): nothing compared on them, and the value stays not compared until the ledger "
                     "transcribes the print in the article's convention (an ambiguous middle dot as a decimal "
                     "point or a thousands comma; a footnote letter dropped from the printed string; a unit "
                     "named in the label, the number alone in the cell)"
                     % (sum(refused_prints.values()), refused_print_note(refused_prints)))
    if rd_hits:
        a, v = min(rd_hits, key=lambda t: appearance_order(t[0]))
        fields["earliest_rundifference"] = a.get("section", "")
        basis["earliest_rundifference"] = "ledger: earliest disagreeing appearance %s" % \
            a.get("appearance_id")
        fields["earliest_rundifference_published_rounded"] = str(a.get("published", ""))
        basis["earliest_rundifference_published_rounded"] = "ledger: appearance %s" % \
            a.get("appearance_id")
        fields["earliest_rundifference_published_inferential"] = \
            fmt_inferential(a.get("inferential"))
        basis["earliest_rundifference_published_inferential"] = \
            "ledger: appearance %s (%s)" % (a.get("appearance_id"),
                                            "inferential=[]" if not a.get("inferential")
                                            else "inferential rows")
        fields["earliest_rundifference_alternative_full"] = fmt_num(v["reproduced"])
        basis["earliest_rundifference_alternative_full"] = \
            "ledger: values.reproduced of %s" % v.get("value_id")
    elif ledger and apps:
        fields["earliest_rundifference"] = "none"
        basis["earliest_rundifference"] = ("ledger: %d appearances, none of a DIFFERS value%s"
                                           % (len(apps), " and stating a number (%d value(s) differ on "
                                              "a qualitative claim alone)" % len(rd_qualitative)
                                              if rd_qualitative else ""))
    else:
        notes.append("earliest_rundifference: no basis, the cell blank (%s%s)" % (
            "ledger has no appearances" if ledger else "no ledger",
            "; findings.md states %r, which fills no cell" % stated["earliest_rundifference"]
            if "earliest_rundifference" in stated else ""))
    if rd_qualitative:
        notes.append("earliest_rundifference: %d value(s) carry a run-difference member whose print states "
                     "no number (a DIFFERS value printed as a qualitative claim): a member of the 7.1 tally that anchors "
                     "nothing (WORKFLOW.md 7.2: numeric anchors only): %s"
                     % (len(rd_qualitative), ", ".join(rd_qualitative[:6])))
    if rd_hits:
        _a0 = min(rd_hits, key=lambda t: appearance_order(t[0]))[0]
        if states_a_number(_a0.get("published")) == "number word":
            notes.append("earliest_rundifference: the anchor states its number in words only (a number "
                         "word, read as stating a quantity): %s (%s)"
                         % (_a0.get("appearance_id"), _a0.get("published")))
    if ("earliest_rundifference" in stated and fields["earliest_rundifference"]
            and basis["earliest_rundifference"].startswith("ledger")
            and stated["earliest_rundifference"] != fields["earliest_rundifference"]):
        notes.append("earliest_rundifference: ledger derives %r, findings.md states %r; "
                     "ledger taken" % (fields["earliest_rundifference"],
                                       stated["earliest_rundifference"]))
    if fields["earliest_rundifference"] not in ("", "none"):
        # the full-precision counterpart of the anchor's print from the authors' own shipped
        # artefact (WORKFLOW.md 7.2: an archived log or output file carrying the unrounded value)
        # is the ledger's `logged` column on the anchoring row -- the log's own printed string,
        # read as one number (parse_logged) on a row with log_checkable = yes that is no suspect
        # row (log_suspect: a port output booked as a log); blank where the row carries none.
        # A findings statement of the cell fills nothing (the cross-check below)
        _rd_v = min(rd_hits, key=lambda t: appearance_order(t[0]))[1]
        _rd_logged = _rd_v.get("logged")
        if is_num(_rd_logged):
            _rd_logged = fmt_num(_rd_logged)
        _rd_full = None
        if (str(_rd_v.get("log_checkable", "")).strip().lower() == "yes"
                and isinstance(_rd_logged, str) and _rd_logged.strip()):
            _rd_full = parse_logged(_rd_logged)
            if _rd_full is not None and log_suspect(_rd_v, _rd_full, _rd_logged):
                notes.append("earliest_rundifference_published_full: the anchoring row's logged string %r is "
                             "the row's own reproduced value with no shipped artefact named (a port output "
                             "booked as a log, not the authors' artefact): no basis, the cell blank" % _rd_logged)
                _rd_full = None
            elif _rd_full is None:
                notes.append("earliest_rundifference_published_full: the anchoring row's logged string %r is "
                             "not one number: no basis, the cell blank" % _rd_logged)
        else:
            notes.append("earliest_rundifference_published_full: no basis, the cell blank (the anchoring "
                         "row %s carries no log-checkable `logged` string: the authors' shipped artefact "
                         "with the unrounded value is the ledger's `logged` column)" % _rd_v.get("value_id"))
        if _rd_full is not None:
            fields["earliest_rundifference_published_full"] = fmt_num(_rd_full)
            basis["earliest_rundifference_published_full"] = ("ledger: values.logged of %s (the authors' "
                                                               "shipped artefact's string, read as one number)"
                                                               % _rd_v.get("value_id"))
        if "earliest_rundifference_published_full" in stated:
            if not fields["earliest_rundifference_published_full"]:
                notes.append("earliest_rundifference_published_full: findings.md states %r, which fills no cell "
                             "(the cell is the ledger's `logged` column or blank)"
                             % stated["earliest_rundifference_published_full"])
            elif not statement_agrees("earliest_rundifference_published_full",
                                      stated["earliest_rundifference_published_full"],
                                      fields["earliest_rundifference_published_full"]):
                notes.append("earliest_rundifference_published_full: ledger derives %r, findings.md states %r; "
                             "ledger taken" % (fields["earliest_rundifference_published_full"],
                                               stated["earliest_rundifference_published_full"]))

    # ---- reproduction_status (the README's row and WORKFLOW.md 7.2): `complete`, `package-gated`
    # or `incomplete`, read from the ledger alone over the appearance-named values (the values
    # that an appearance in abstract, introduction, body or appendix names; a row no appearance
    # names is outside that domain; a value named by an appearance with no values row is a gap).
    # Each row is one of: RECOMPUTED -- a REPRODUCED or DIFFERS cell (a port value of
    # record; a difference is a finding, not a gap); a PACKAGE-DOCUMENTED EXCLUSION -- a row whose
    # own `declares_runnable` is `no` (the package declares the value not reproducible from what
    # it ships), whatever status it carries, the declaration governing; NOT A CALCULATION -- a
    # NOT-REPRODUCIBLE cell with status_reason NOT-A-CALCULATION (the printed number is not the
    # output of a calculation: nothing to recompute, it counts for nothing); a PACKAGE-UNDOCUMENTED
    # EXCLUSION -- a NONRUNNABLE:PACKAGE-DATA-ABSENT or NONRUNNABLE:PACKAGE-CODE-ABSENT cell, or a
    # NOT-REPRODUCIBLE cell with status_reason NO-PRODUCING-CODE, on a row the package
    # declares runnable (a fact of the package its documentation does not disclose); or OPEN (the residual)
    # -- an IN-PROGRESS cell (verification not complete), a NONRUNNABLE:<label> cell
    # under a limit of this project (SOFTWARE-UNAVAILABLE:<name>, COMPUTE-TOO-HIGH: the number is
    # neither recomputed nor excluded by the package), a NOT-REPRODUCIBLE cell with status_reason
    # OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE (a limit of this project), a status outside the
    # README or a status that contradicts its row. The field
    # is `incomplete` when any row is open, else `package-gated` when any row is a
    # package-undocumented exclusion, else `complete` (every value recomputed except for
    # package-documented exclusions). An empty domain (no appearance in those sections names any
    # value) recomputes nothing and leaves the field `incomplete`, never `complete`, with a note
    # naming the empty domain. The sidecar counts the rows per class.
    # The domain is the appearance-named values: the values that appear in the article's printed
    # text (an appearance in abstract, introduction, body or appendix). That is this workflow's
    # reading of the README's scope (every code-supported finding stated anywhere in the published
    # article or its published online appendix); the README itself names no narrower set. A values
    # row that no appearance names is outside the domain and counts for nothing here.
    rs_named = set()
    for a in apps:
        if isinstance(a, dict) and a.get("section") in SECTIONS:
            rs_named.add(a.get("value_id"))
    rs_class = {}
    for vid, v in vmap.items():
        if vid in rs_named:
            rs_class[vid] = repstatus_class(v)
    for vid in rs_named:
        if vid not in vmap:
            rs_class[vid] = "open: no values row"
    if ledger and values:
        rs_by = {}
        for c in rs_class.values():
            rs_by[c] = rs_by.get(c, 0) + 1
        if not rs_class:
            rs_status = "incomplete"
        elif any(c.startswith("open") for c in rs_class.values()):
            rs_status = "incomplete"
        elif any(c == "package-undocumented exclusion" for c in rs_class.values()):
            rs_status = "package-gated"
        else:
            rs_status = "complete"
        fields["reproduction_status"] = rs_status
        if rs_class:
            basis["reproduction_status"] = ("ledger: %s (the appearance-named values rows, as booked: this workflow's "
                                            "reading of the README's scope)" % ", ".join(
                "%s %d" % kv for kv in sorted(rs_by.items(), key=lambda kv: (-kv[1], kv[0]))))
        else:
            basis["reproduction_status"] = ("ledger: no value named by an appearance in abstract, introduction, body "
                                            "or appendix (the appearance-named domain is empty: nothing recomputed)")
            notes.append("reproduction_status: no appearance in abstract, introduction, body or appendix names a "
                         "value, so the domain is empty and nothing is recomputed; the field is incomplete, never "
                         "complete, until the appearances name the values")
        rs_open = [vid for vid, c in rs_class.items() if c.startswith("open")]
        if rs_open:
            rs_open_by = {}
            for vid in rs_open:
                c = rs_class[vid]; rs_open_by[c] = rs_open_by.get(c, 0) + 1
            notes.append("reproduction_status: %d value(s) neither recomputed nor excluded by the package "
                         "(%s) make the field incomplete" % (
                             len(rs_open), ", ".join("%s %d" % (k[len("open: "):], n) for k, n in
                                                     sorted(rs_open_by.items(), key=lambda kv: (-kv[1], kv[0])))))
    else:
        notes.append("reproduction_status: no basis (%s)" % (
            "ledger has no values rows" if ledger else "no ledger"))
    if ("reproduction_status" in stated and fields["reproduction_status"]
            and stated["reproduction_status"] != fields["reproduction_status"]):
        notes.append("reproduction_status: ledger derives %r, findings.md states %r; ledger taken"
                     % (fields["reproduction_status"], stated["reproduction_status"]))

    # ---- exercises
    unprinted = {}          # exercise -> the rows that were no candidates for want of a print

    def largest_change(exercise):
        """The champion: the largest relative change over the exercise's rows
        whose value is a PRINTED reproducing base -- is_printed_base, the one
        predicate eligibility() reads for its forcing rows (printed_base:
        reproducing_base AND an appearance stating a number, states_a_number,
        the print anchor, that is no audit description of a figure element;
        WORKFLOW.md 7.2 rows `largest_<exercise>_change` and `_published_rounded`, the
        value exactly as it appears); a row over a null base or over a value
        whose reproduction differs from its print is no candidate (notes name
        the count), and a row over a value the article nowhere states as a
        number is no candidate either -- kept, with its change, in `unprinted`
        (the notes and the sidecar name them, so nothing is dropped)."""
        best = None
        unprinted[exercise] = []
        for al in alts:
            if not isinstance(al, dict) or al.get("exercise") != exercise:
                continue
            if not is_num(al.get("value")):
                continue
            if not is_base(al):
                continue
            base = vmap.get(al.get("value_id"), {}).get("reproduced")
            if not is_num(base):
                continue
            if base == 0:
                ratio = 0.0 if al["value"] == 0 else float("inf")
            else:
                ratio = abs(al["value"] - base) / abs(base)
            if not is_printed_base(al):
                unprinted[exercise].append((ratio, al, base))
                continue
            if best is None or ratio > best[0]:
                best = (ratio, al, base)
        return best

    def largest_gain(exercise):
        """The largest baseline_seconds / seconds over the exercise's timed rows
        whose value is a reproducing base (reproducing_base; the eligibility
        rule: eligibility needs an executable
        chain that produces the printed value, no improvement on a value the
        chain does not produce or produces differently): a timed row over a null base,
        or over a value whose reproduction differs from its print, is a
        reconstruction's timing, not evidence -- the same rule as the cell --
        and no candidate."""
        best = None
        for al in alts:
            if not isinstance(al, dict) or al.get("exercise") != exercise:
                continue
            if not is_base(al):
                continue
            s, b = al.get("seconds"), al.get("baseline_seconds")
            if is_num(s) and is_num(b) and s > 0:
                g = b / s
                if best is None or g > best[0]:
                    best = (g, al)
        return best

    def book_selected(prefix, best, alt_value_field=True):
        ratio, al, base = best
        fields["largest_%s_change" % prefix] = fmt_num(ratio)
        basis["largest_%s_change" % prefix] = ("ledger: max over %s alternatives whose value has an "
                                               "appearance stating a number (%s)" % (prefix, al.get("alternative_id")))
        # the reporting appearance: the value's earliest PRINTED appearance (earliest_printed:
        # states a number and is no audit description of a figure element; WORKFLOW.md 7.2:
        # the EARLIEST printed one), its print verbatim -- a champion always has one
        # (largest_change selects over printed bases); the stating / any-appearance
        # fallbacks stay for a caller booking a row by hand
        a = (earliest_printed(al.get("value_id")) or earliest_stating(al.get("value_id"))
             or earliest_app(al.get("value_id")))
        if a is not None:
            fields["largest_%s_published_rounded" % prefix] = str(a.get("published", ""))
            basis["largest_%s_published_rounded" % prefix] = "ledger: appearance %s" % \
                a.get("appearance_id")
            fields["largest_%s_published_inferential" % prefix] = \
                fmt_inferential(a.get("inferential"))
            basis["largest_%s_published_inferential" % prefix] = \
                "ledger: appearance %s (%s)" % (a.get("appearance_id"),
                                                "inferential=[]" if not a.get("inferential")
                                                else "inferential rows")
        else:
            notes.append("largest_%s_published_rounded / _inferential: value %s has no "
                         "ledger appearance" % (prefix, al.get("value_id")))
        fields["largest_%s_published_full" % prefix] = fmt_num(base)
        basis["largest_%s_published_full" % prefix] = "ledger: values.reproduced of %s" % \
            al.get("value_id")
        fields["largest_%s_alternative_full" % prefix] = fmt_num(al.get("value"))
        basis["largest_%s_alternative_full" % prefix] = "ledger: alternatives.value of %s" % \
            al.get("alternative_id")

    def rows_of(exercises):
        return [al for al in alts if isinstance(al, dict) and al.get("exercise") in exercises]

    _base_cache = {}

    def base_of(value_id):
        """The class of the value a row varies (base_class), once per value."""
        if value_id not in _base_cache:
            _base_cache[value_id] = base_class(vmap.get(value_id), apps_by_value.get(value_id, []))
        return _base_cache[value_id]

    def is_base(al):
        return base_of(al.get("value_id")) == "reproducing"

    _printed_base_cache = {}

    def is_printed_base(al):
        """True when the value the row varies is a PRINTED reproducing base
        (printed_base: reproducing_base AND an appearance that states a number
        and is no audit description of a figure element) -- the one predicate
        under which the row is evidence of eligibility (eligibility) and its
        value a champion candidate (largest_change), so the cell and the
        champion never read "reported value" two ways; once per value."""
        vid = al.get("value_id")
        if vid not in _printed_base_cache:
            _printed_base_cache[vid] = printed_base(vmap.get(vid), apps_by_value.get(vid, []))
        return _printed_base_cache[vid]

    unprinted_rows = []     # the sidecar's unprinted_candidates: every row kept out for want of a print

    def unprinted_candidates(exercise, booked):
        """The rows of an exercise over a reproducing base whose value has no
        appearance stating a number: no champion candidates (WORKFLOW.md 7.2 rows
        `largest_<exercise>_change` / `_published_rounded` require a printed
        value). Named with their ids and changes -- in the notes and in the
        sidecar's unprinted_candidates -- whether a printed champion decided
        the cell (`booked`) or the cell is blank for want of one."""
        rows = sorted(unprinted.get(exercise, []), key=lambda t: -t[0])
        if not rows:
            return
        for ratio, al, base in rows:
            unprinted_rows.append({"exercise": exercise, "alternative_id": al.get("alternative_id"),
                                   "value_id": al.get("value_id"), "change": fmt_num(ratio),
                                   "reproduced": fmt_num(base), "alternative_value": fmt_num(al.get("value"))})
        listed = ", ".join("%s (value %s, change %s)" % (al.get("alternative_id"), al.get("value_id"), fmt_num(ratio))
                           for ratio, al, base in rows[:10]) + (" ..." if len(rows) > 10 else "")
        if booked:
            notes.append("largest_%s_change: %d %s row(s) over a reproducing base whose value has no appearance "
                         "stating a number (states_a_number: no print anchor; an audit description of a figure "
                         "element is none) were not candidates -- WORKFLOW.md 7.2 rows largest_%s_change / _published_rounded "
                         "require a printed value; the printed champion decides the cell: %s"
                         % (exercise, len(rows), exercise, exercise, listed))
        else:
            notes.append("largest_%s_change: %d %s row(s) over a reproducing base whose value has no appearance "
                         "stating a number (states_a_number: no print anchor; an audit description of a figure "
                         "element is none) were not candidates -- WORKFLOW.md 7.2 rows largest_%s_change / _published_rounded "
                         "require a printed value; no printed candidate exists, so the cell is blank: %s"
                         % (exercise, len(rows), exercise, exercise, listed))

    def based_rows(rows):
        """The rows of an exercise that sit over a reproducing base: the value
        they vary carries a non-null `reproduced` -- a number or a range on a
        ledger the validator's S3 admits -- that no printed appearance
        contradicts (reproducing_base)."""
        return [al for al in rows if is_base(al)]

    def baseless(rows, label):
        """'K over a value whose reproduction differs from its print, M over no
        reproduced value' for the rows of an exercise that sit over no
        reproducing base (the two classes named separately, the counts)."""
        n_diff = sum(1 for al in rows if base_of(al.get("value_id")) == "differs")
        n_null = sum(1 for al in rows if base_of(al.get("value_id")) == "null")
        parts = []
        if n_diff:
            parts.append("%d over a value whose reproduction differs from its print" % n_diff)
        if n_null:
            parts.append("%d over no reproduced value" % n_null)
        return ", ".join(parts)

    def eligibility(field, exercises, label):
        """The `*_eligible` cell (WORKFLOW.md 5b step 1 and the WORKFLOW.md 7.2 rows: a
        judgement of THIS audit -- "we can reproduce a reported value / a point
        estimate" the exercise applies to (improvement_ and precision_eligible
        say "a reported value", dropobs_ and multistart_eligible "a point
        estimate"), and no fence -- never a record of whether the exercise
        ran). The forcing rows are the rows of the exercise over a
        PRINTED reproducing base (is_printed_base -- printed_base: a reproduced
        value no printed appearance contradicts AND that some appearance states
        as a number; the one predicate largest_change reads for a champion
        candidate, so "reported value" has one reading in the cell and in the
        champion: the eligibility rule -- eligibility needs an executable chain
        that hits the print -- and the printed-champion rule): they force `yes` (the audit
        reproduced such a value at the print and varied it). Rows over a
        reproducing base that has no appearance stating a number (words that
        state none, or a figure element read by the audit) are a record --
        kept on the ledger, named in the note with their value ids -- and not
        evidence of eligibility; rows over a value
        that is no reproducing base -- a null reproduced value, or a
        reproduction that differs from its print -- are a reconstruction's
        numbers, not the archive's, and are not evidence either. Where no row
        forces the cell it is `no` (the WORKFLOW.md 7.2 rows: `no` otherwise;
        the inference chain: every cell from the ledger alone), the basis naming
        the rows that force nothing. A findings statement of the call
        (statements_of_record: a deliberately marked statement, never a mention
        inside prose) fills nothing: it is read as the cross-check, and a
        statement that differs from the derivation is named in the notes (the
        validator's S21). Returns the forcing rows."""
        rows = rows_of(exercises)
        based = based_rows(rows)
        forcing = [al for al in based if is_printed_base(al)]
        unprinted_based = [al for al in based if not is_printed_base(al)]
        unprinted_ids = []      # rows over a reproducing base that has no appearance stating a number
        ranged_ids = []         # rows over a range-valued base (reproduced an interval, not a number)
        n_ranged = 0
        for al in unprinted_based:
            ids = unprinted_ids
            if is_range(vmap.get(al.get("value_id"), {}).get("reproduced")):
                ids = ranged_ids
                n_ranged += 1
            if str(al.get("value_id")) not in ids:
                ids.append(str(al.get("value_id")))
        n_baseless = len(rows) - len(based)
        if unprinted_ids:
            notes.append("%s: %d %s row(s) vary a reproducing base that has no appearance stating a number -- "
                         "each print is words that state none, or a figure element the audit read; "
                         "records, not evidence of eligibility under the printed-champion rule: "
                         "%s" % (field, len(unprinted_based) - n_ranged, label, ", ".join(unprinted_ids)))
        if ranged_ids:
            notes.append("%s: %d %s row(s) vary a range-valued base (reproduced an interval, not a number); "
                         "records of the runs, not evidence of eligibility under the printed-champion rule: "
                         "%s" % (field, n_ranged, label, ", ".join(ranged_ids)))

        def classes():
            """The rows that force nothing, by class: the value ids of the rows over
            an unprinted reproducing base, the rows over a range-valued base counted
            with their value ids, then baseless()'s counts."""
            parts = []
            if unprinted_ids:
                parts.append(", ".join(unprinted_ids))
            if ranged_ids:
                parts.append("%d over a range-valued base: %s" % (n_ranged, ", ".join(ranged_ids)))
            if n_baseless:
                parts.append(baseless(rows, label))
            return "; ".join(parts)
        printed_word = "printed " if unprinted_based else ""
        if forcing:
            fields[field] = "yes"
            basis[field] = "ledger: %d %s row(s) over a printed reproducing base" % (len(forcing), label)
            if n_baseless:
                notes.append("%s: %d of %d %s row(s) sit over a value that is no reproducing "
                             "base (%s: a reconstruction's numbers, not the archive's) and are "
                             "not evidence of eligibility; the %d row(s) over a printed reproducing "
                             "base force yes" % (field, n_baseless, len(rows), label,
                                                 baseless(rows, label), len(forcing)))
        else:
            fields[field] = "no"
            basis[field] = "ledger: %s (the WORKFLOW.md 7.2 rows: no otherwise)" % (
                "no %s rows" % label if not rows
                else "%d %s row(s), none over a %sreproducing base (%s)" % (
                    len(rows), label, printed_word, classes()))
            if n_baseless:
                notes.append("%s: %d %s row(s) sit over a value that is no reproducing base (%s: "
                             "a reconstruction's numbers, not the archive's): not evidence of "
                             "eligibility; no" % (field, n_baseless, label, baseless(rows, label)))
            if record.get(field) == "yes":
                notes.append("%s: findings.md states yes while the ledger holds no %s row over a printed "
                             "reproducing base: the statement fills no cell (the cell is the ledger's: no); "
                             "the run over a printed value is owed, and the statement is replaced or the "
                             "rows booked" % (field, label))
        return forcing

    def excluded_candidates(exercise, timed=False):
        """The rows of an exercise that were no champion candidates because
        their value is no reproducing base (reproducing_base); noted."""
        rows = [al for al in rows_of((exercise,)) if not is_base(al)]
        if timed:
            rows = [al for al in rows if is_num(al.get("seconds")) and is_num(al.get("baseline_seconds"))]
        if rows:
            notes.append("largest_%s_%s: %d %s row(s) over a value that is no reproducing base (%s) "
                         "were not candidates (a reconstruction's numbers, not the archive's)"
                         % (exercise, "gain" if timed else "change", len(rows), exercise,
                            baseless(rows, exercise)))

    def run_records(field, label, rows):
        """A `no` cell over exercise rows that carry MEASURED RUNS (timed
        reimplementation / reformulation rows, multistart / precision / dropobs
        records) leaves the card's cells silent on those runs (the exercise's
        gain, baseline or change cell is blank). Under
        the nothing-is-dropped convention -- the sidecar names what the
        cell does not carry, as unprinted_candidates does -- the note names the
        rows and their count, with the measured quantity where the row carries
        one (the speedup baseline_seconds / seconds of a timed row; the relative
        change of a row with a numeric value over a numeric reproduced base),
        the largest first, the list capped at six with the remainder counted.
        The runs stand in the ledger; the cell is a judgement, not their record."""
        if not rows:
            return
        scored = []
        for al in rows:
            s, b = al.get("seconds"), al.get("baseline_seconds")
            base = vmap.get(al.get("value_id"), {}).get("reproduced")
            if is_num(s) and is_num(b) and s > 0:
                q, kind, rank = b / s, "speedup", 0
            elif is_num(al.get("value")) and is_num(base):
                q = ((0.0 if al["value"] == 0 else float("inf")) if base == 0
                     else abs(al["value"] - base) / abs(base))
                kind, rank = "change", 1
            else:
                q, kind, rank = None, "", 2
            scored.append((rank, -(q if q is not None and q != float("inf") else 1e300), al, kind, q))
        scored.sort(key=lambda t: (t[0], t[1]))
        n_timed = sum(1 for t in scored if t[3] == "speedup")
        listed = ", ".join(
            "%s (%s%s)" % (al.get("alternative_id"), al.get("exercise"),
                           ", %s %s" % (kind, fmt_num(q)) if kind else "")
            for _r, _k, al, kind, q in scored[:6])
        if len(scored) > 6:
            listed += "; and %d more" % (len(scored) - 6)
        notes.append("%s: no, while the ledger holds %d %s row(s)%s that stand as the record of the "
                     "runs made (nothing is dropped; the cell is a judgement of eligibility, not a "
                     "record of the runs): %s"
                     % (field, len(rows), label, " (%d timed)" % n_timed if n_timed else "", listed))

    # dropobs
    if ledger:
        based = eligibility("dropobs_eligible", ("dropobs",), "dropobs")
        if fields["dropobs_eligible"] == "yes":
            best = largest_change("dropobs")
            if best:
                book_selected("dropobs", best)
            elif based and unprinted.get("dropobs"):
                pass            # the cell is blank for want of a printed candidate: named below
            elif based:
                notes.append("largest_dropobs_change: dropobs alternatives present but "
                             "none with numeric value and numeric reproducing base")
            else:
                notes.append("largest_dropobs_change: dropobs_eligible=yes with no dropobs row "
                             "over a reproducing base: the run is owed (blank)")
            excluded_candidates("dropobs")
            unprinted_candidates("dropobs", bool(best))
    # improvement
    if ledger:
        eligibility("improvement_eligible", IMPROVEMENT_EXERCISES, "improvement-class")
        if fields["improvement_eligible"] == "yes":
            # the gains are a selection over the runtime records (WORKFLOW.md 7.2);
            # with no timed row there is nothing to select: the gain cell reads 1 per the
            # WORKFLOW.md 7.2 ("One if no qualifying speedup was found"), the run owed or not, and the
            # baseline is blank (nothing measured; the WORKFLOW.md 7.2 baseline row books no
            # runtime sentinel there but "`—` where no timed attempt exists" -- the blank
            # is that em dash)
            for ex in ("reimplementation", "reformulation"):
                best = largest_gain(ex)
                excluded_candidates(ex, timed=True)
                if best and best[0] <= 1:
                    # WORKFLOW.md 7.2 rows `largest_reimplementation_gain` / `largest_reformulation_gain`:
                    # "One if no qualifying speedup was found" -- a best ratio below one is no
                    # speedup and a ratio of exactly one (a variant timed identical to its
                    # baseline) is no qualifying speedup, so the gain cell takes the sentinel 1 and
                    # the timed rows remain in the ledger as the attempt's record (the
                    # validator's C4 floor reads the same way). The baseline row
                    # (`largest_{reimplementation, reformulation}_baseline`: the runtime of the
                    # baseline against which the gain is measured, naming no sentinel)
                    # books the measured baseline runtime of the selected attempt
                    # -- the best row's baseline_seconds -- whatever its ratio; the validator's C4
                    # baseline check reads the same row.
                    fields["largest_%s_gain" % ex] = "1"
                    fields["largest_%s_baseline" % ex] = fmt_num(best[1]["baseline_seconds"])
                    basis["largest_%s_gain" % ex] = "ledger: best baseline_seconds/seconds over " \
                        "%s rows is %s <= 1 (%s); WORKFLOW.md 7.2 'One if no qualifying speedup'" % (
                            ex, fmt_num(best[0]), best[1].get("alternative_id"))
                    basis["largest_%s_baseline" % ex] = \
                        "ledger: baseline_seconds of %s; best ratio <= 1, the gain books the WORKFLOW.md 7.2 sentinel 1" \
                        % best[1].get("alternative_id")
                elif best:
                    fields["largest_%s_gain" % ex] = fmt_num(best[0])
                    fields["largest_%s_baseline" % ex] = fmt_num(best[1]["baseline_seconds"])
                    basis["largest_%s_gain" % ex] = "ledger: max baseline_seconds/seconds " \
                        "over %s rows (%s)" % (ex, best[1].get("alternative_id"))
                    basis["largest_%s_baseline" % ex] = "ledger: baseline_seconds of %s" % \
                        best[1].get("alternative_id")
                else:
                    # no timed row over a reproducing base: nothing to select, hence 1 in the gain
                    # cell (the gain rows' sentence) while the baseline is BLANK -- nothing was
                    # measured; the WORKFLOW.md 7.2 baseline row books no runtime sentinel there
                    # but "`—` where no timed attempt exists", so the blank is that em dash;
                    # the sidecar names the blank
                    fields["largest_%s_gain" % ex] = "1"
                    fields["largest_%s_baseline" % ex] = ""
                    basis["largest_%s_gain" % ex] = "ledger: no timed %s row over a reproducing " \
                        "base; WORKFLOW.md 7.2 'One if no qualifying speedup'" % ex
                    basis["largest_%s_baseline" % ex] = "ledger: no timed %s row over a reproducing " \
                        "base; the WORKFLOW.md 7.2 baseline row's em dash where no timed attempt exists" % ex
                    notes.append("largest_%s_baseline: no timed %s row over a reproducing base -- "
                                 "nothing measured, the cell blank (the WORKFLOW.md 7.2 baseline row's "
                                 "em dash where no timed attempt exists; the gain books 1)" % (ex, ex))
        for ex in ("multistart", "precision"):
            if fields["improvement_eligible"] != "yes":
                # the WORKFLOW.md 7.2 rows: "Yes for cases where improvement_eligible=yes and ...":
                # a dependant is no wherever improvement_eligible is not yes, whatever
                # the findings call says (the contrary call is named; the validator errs
                # on a card that books it)
                fields["%s_eligible" % ex] = "no"
                basis["%s_eligible" % ex] = ("ledger: improvement_eligible=%s; the WORKFLOW.md 7.2 row requires "
                                             "improvement_eligible=yes for %s_eligible"
                                             % (fields["improvement_eligible"] or "blank", ex))
                if record.get("%s_eligible" % ex) == "yes":
                    notes.append("%s_eligible: findings.md states yes while improvement_eligible is %s; "
                                 "the WORKFLOW.md 7.2 row requires improvement_eligible=yes, so no is booked"
                                 % (ex, fields["improvement_eligible"] or "blank"))
                continue
            based = eligibility("%s_eligible" % ex, (ex,), ex)
            if fields["%s_eligible" % ex] == "yes":
                best = largest_change(ex)
                if best:
                    book_selected(ex, best)
                elif based and unprinted.get(ex):
                    pass        # the cell is blank for want of a printed candidate: named below
                elif based:
                    notes.append("largest_%s_change: %s alternatives present but none "
                                 "with numeric value and numeric reproducing base"
                                 % (ex, ex))
                else:
                    notes.append("largest_%s_change: %s_eligible=yes with no %s row over a "
                                 "reproducing base: the run is owed (blank)" % (ex, ex, ex))
                excluded_candidates(ex)
                unprinted_candidates(ex, bool(best))
        # the record of the rows over a reproducing base that has no appearance stating a number
        # stands whatever the cell (nothing dropped): for an exercise whose
        # cell is not yes the champion selection never ran, so it runs here for the report
        # alone -- the notes and the sidecar's unprinted_candidates name the rows, the cell
        # stays as booked (no forcing row exists, so no printed candidate does either)
        for ex in ("dropobs", "multistart", "precision"):
            if ex not in unprinted and largest_change(ex) is None and unprinted.get(ex):
                unprinted_candidates(ex, False)
        # a `no` cell -- derived by the rows, or by the requires-rule of WORKFLOW.md 7.2 -- over exercise rows
        # that carry measured runs names those rows (nothing is dropped: the runs
        # stand in the ledger and the sidecar says so, since the card's cells carry none of them)
        for fld, exs, lbl in (("dropobs_eligible", ("dropobs",), "dropobs"),
                              ("improvement_eligible", ("reimplementation", "reformulation"),
                               "reimplementation / reformulation"),
                              ("multistart_eligible", ("multistart",), "multistart"),
                              ("precision_eligible", ("precision",), "precision")):
            if fields.get(fld) == "no":
                run_records(fld, lbl, rows_of(exs))
    else:
        # no ledger: the four cells have no basis and stay blank (a findings call fills nothing)
        for c in ("dropobs_eligible", "improvement_eligible", "multistart_eligible",
                  "precision_eligible"):
            notes.append("%s: no basis, the cell blank (no ledger%s)"
                         % (c, "; findings.md states %r, which fills no cell" % record[c] if c in record else ""))
    for c in ("dropobs_eligible", "improvement_eligible", "multistart_eligible",
              "precision_eligible"):
        if c in record and fields[c] and record[c] != fields[c] \
                and not any(n.startswith("%s: findings.md states " % c) for n in notes):
            # one note per contradicted cell, one reason: a `no` against a findings yes is noted above
            # with its own reason (no row over a printed reproducing base, or the WORKFLOW.md 7.2
            # dependency on improvement_eligible); only a `yes` against a findings no is noted here
            notes.append("%s: ledger derives %r (%s), findings.md states %r; ledger taken"
                         % (c, fields[c], "rows over a printed reproducing base force yes" if fields[c] == "yes"
                            else "no row over a printed reproducing base", record[c]))

    # ---- extension_found / extension_type (the README's rows and WORKFLOW.md 7.2): read from the
    # ledger's `alternatives` rows alone. extension_found is `yes` wherever the ledger holds an
    # `extension` row, `no` otherwise (a ledger with no rows at all derives nothing). extension_type
    # is the nature the registered extension's row names in its `variant`
    # (`extension_type:uncertainty` / `:sensitivity` / `:substantive`); where several extensions
    # are registered, the one appearing earliest in the article -- the row whose value's earliest
    # appearance is first under the ledger's total order (rows over values with no appearance
    # after them, in row order), typed or not: the earliest row's own nature, and a blank cell with a
    # note where the earliest row names none, whatever a later row names.
    if ledger:
        ext_rows = [(i, a) for i, a in enumerate(alts)
                    if isinstance(a, dict) and a.get("exercise") == "extension"]
        fields["extension_found"] = "yes" if ext_rows else "no"
        basis["extension_found"] = ("ledger: %d extension row(s)" % len(ext_rows) if ext_rows
                                    else "ledger: no extension row")
        if ext_rows:
            def ext_order(item):
                i, a = item
                rows_a = apps_by_value.get(a.get("value_id"), [])
                first = min((appearance_order(r) for r in rows_a), default=None)
                return (0, first, i) if first is not None else (1, (), i)
            ext_rows.sort(key=ext_order)
            # the earliest extension row is the earliest, typed or not: the cell is the nature IT names,
            # and blank (with the row named) where it names none, whatever a later row names
            _i0, first_ext = ext_rows[0]
            m = re.search(r"extension_type:(uncertainty|sensitivity|substantive)\b",
                          str(first_ext.get("variant") or ""))
            later_typed = [a.get("alternative_id") for _i, a in ext_rows[1:]
                           if re.search(r"extension_type:(uncertainty|sensitivity|substantive)\b",
                                        str(a.get("variant") or ""))]
            if m:
                fields["extension_type"] = m.group(1)
                basis["extension_type"] = "ledger: the earliest extension row %s names it" % first_ext.get("alternative_id")
            else:
                notes.append("extension_type: no basis (the earliest extension row %s names no nature "
                             "`extension_type:uncertainty` / `:sensitivity` / `:substantive` in its variant%s; "
                             "%d extension row(s) in all)"
                             % (first_ext.get("alternative_id"),
                                "; a later row names one, which does not fill the cell: %s" % ", ".join(
                                    str(x) for x in later_typed[:4]) if later_typed else "",
                                len(ext_rows)))
        for c in ("extension_found", "extension_type"):
            if c in stated and stated[c] and fields[c] and stated[c] != fields[c]:
                notes.append("%s: ledger derives %r, findings.md states %r; ledger taken"
                             % (c, fields[c], stated[c]))
    else:
        for c in ("extension_found", "extension_type"):
            notes.append("%s: no basis, the cell blank (no ledger%s)"
                         % (c, "; findings.md states %r, which fills no cell" % stated[c]
                            if c in stated and stated[c] else ""))

    # ---- declares_runnable (the README's card row: whether the package documentation declares
    # that the package contains sufficient data to reproduce at least some of the original
    # computations, `yes` unless it declares otherwise; WORKFLOW.md phase 1 item 4: a declaration
    # that gates only some computations leaves the package-level field `yes`, the gated values
    # carrying `no` in their own ledger rows, and the field never follows a single gated value):
    # derived from the values rows' own `declares_runnable` (the README's ledger row: `no` when
    # the package explicitly declares the data insufficient for this value, `yes` otherwise, an
    # empty cell the README's otherwise) -- `yes` where any values row is declared runnable, `no`
    # where every values row carries `no` (the package declares nothing it ships reproducible),
    # blank where the ledger has no values rows. The findings card (the reviewed-file inventory
    # and the transcribed declaration) explains the record; a statement there is the cross-check
    if ledger and values:
        dr_yes = dr_no = dr_other = 0
        for v in values:
            if not isinstance(v, dict):
                continue
            tok = str(v.get("declares_runnable") if v.get("declares_runnable") is not None else "").strip().lower()
            if tok == "no":
                dr_no += 1
            elif tok in ("yes", ""):
                dr_yes += 1
            else:
                dr_other += 1           # not a token of the README (the validator's S16 refuses it)
        if dr_yes:
            fields["declares_runnable"] = "yes"
            basis["declares_runnable"] = ("ledger: %d of %d values row(s) carry declares_runnable yes%s "
                                          "(WORKFLOW.md phase 1: a declaration gating only some values "
                                          "leaves the package-level field yes)"
                                          % (dr_yes, len(values), ", %d no" % dr_no if dr_no else ""))
        elif dr_no:
            fields["declares_runnable"] = "no"
            basis["declares_runnable"] = ("ledger: every one of the %d values row(s) carries declares_runnable "
                                          "no (the package declares nothing it ships reproducible)" % dr_no)
        else:
            notes.append("declares_runnable: no basis, the cell blank (%d values row(s), none carrying a yes / "
                         "no declaration)" % dr_other)
        if dr_other:
            notes.append("declares_runnable: %d values row(s) carry a declares_runnable token outside yes / no "
                         "and count for nothing (the validator's S16 names them)" % dr_other)
        if "declares_runnable" in stated and fields["declares_runnable"] and stated["declares_runnable"] \
                and stated["declares_runnable"] != fields["declares_runnable"]:
            notes.append("declares_runnable: ledger derives %r (%s), findings.md states %r; ledger taken"
                         % (fields["declares_runnable"], basis["declares_runnable"][len("ledger: "):],
                            stated["declares_runnable"]))
    else:
        notes.append("declares_runnable: no basis, the cell blank (%s%s)"
                     % ("ledger has no values rows" if ledger else "no ledger",
                        "; findings.md states %r, which fills no cell" % stated["declares_runnable"]
                        if "declares_runnable" in stated and stated["declares_runnable"] else ""))

    # ---- the six source/archive rows (FINDINGS_ONLY): the case metadata the ledger does not carry,
    # the cells WORKFLOW.md 7.2 exempts from the chain, read from findings.md's statement
    for c in FINDINGS_ONLY:
        if c in stated:
            fields[c] = stated[c]
            basis[c] = ("findings.md explicit statement" if stated[c]
                        else "findings.md explicitly states blank/none")
    for c in FINDINGS_ONLY:
        if c in stated:
            continue          # stated, possibly as an explicit blank
        if not fields[c]:
            notes.append("%s: no basis (findings.md carries no explicit statement%s)"
                         % (c, "; blank emitted" if c == "erratum_link" else ""))

    report = {"case": doi_safe, "ledger_present": ledger is not None, "log_renderings": ld_renderings,
              "ledger_counts": {"values": len(values), "appearances": len(apps),
                                "alternatives": len(alts)},
              "basis": basis, "notes": notes, "unprinted_candidates": unprinted_rows,
              "print_classes": print_classes}
    return fields, report


# ------------------------------------------------------------ the 7.1 Summary
SUMMARY_HEAD = "Coverage (derived from `ledger/ledger.json`"
def repstatus_class(v):
    """The class of a values row for the `reproduction_status` derivation (the README's row:
    `complete` = all values recomputed except for package-documented exclusions, `package-gated`
    = all values recomputed except for package-undocumented exclusions, `incomplete` the
    residual), one reading for derive() and the validator's S21: 'recomputed' (REPRODUCED or
    DIFFERS with a port value), 'package-documented exclusion' (the row's own `declares_runnable`
    is `no`, whatever its status: the declaration governs), 'not a calculation' (NOT-REPRODUCIBLE
    with status_reason NOT-A-CALCULATION: nothing to recompute), 'package-undocumented exclusion'
    (NONRUNNABLE:PACKAGE-DATA-ABSENT, NONRUNNABLE:PACKAGE-CODE-ABSENT or NOT-REPRODUCIBLE with
    status_reason NO-PRODUCING-CODE on a row the package declares runnable), or 'open: <why>'
    (IN-PROGRESS; NONRUNNABLE under a limit of this project; NOT-REPRODUCIBLE with status_reason
    OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE (the chain function names no exclusion class for
    either, so the row is open; NEEDS-ORIGINAL-SOFTWARE is a limit of this project, open as a
    project-limit label is) or another reason; a
    status outside the README; a status that contradicts its
    row -- REPRODUCED or DIFFERS beside a null port value, or a port value beside the others)."""
    cls = row_class(v)
    has_port = isinstance(v, dict) and "reproduced" in v and v.get("reproduced") is not None
    if cls is None:
        return "open: status outside the README"
    if cls in ("reproduced", "differs"):
        if not has_port:
            return "open: status %s with no port value" % v.get("status")
        return "recomputed"
    if has_port:
        return "open: status %s beside a port value" % v.get("status")
    if str(v.get("declares_runnable", "")).strip().lower() == "no":
        return "package-documented exclusion"
    if cls == "not_reproducible":
        reason = v.get("status_reason")
        if reason == "NOT-A-CALCULATION":
            return "not a calculation"
        if reason == "NO-PRODUCING-CODE":
            return "package-undocumented exclusion"
        return "open: NOT-REPRODUCIBLE (%s)" % (reason if reason else "no status_reason")
    if cls == "nonrunnable":
        label = status_label(v.get("status"))
        if not runnability_label_ok(label):
            return "open: status outside the README"
        if project_limit_label(label):
            return "open: NONRUNNABLE under a limit of this project"
        return "package-undocumented exclusion"
    return "open: IN-PROGRESS (verification not complete)"
# the print reader's stated-class refusals (published_class): nothing compares on such an
# appearance, and the class is named in the sidecar and the Summary notes
REFUSED_PRINT_CLASSES = ("middle-dot ambiguous", "middle-dot malformed", "multiplication-dot notation",
                         "footnote letter", "unit")
# why each refused class compares nothing, and what the ledger owes (the notes name the class and the why)
REFUSED_PRINT_WHY = {
    "middle-dot ambiguous": "a single middle dot behind a non-zero integer part with exactly three digits: a decimal "
                            "point or a thousands separator, undecidable from the cell",
    "middle-dot malformed": "a middle-dot shape no convention prints (whitespace beside the dot, or groups that "
                            "are not thousands)",
    "multiplication-dot notation": "scientific notation written as mantissa x 10^exponent with a multiplication "
                                   "dot, or an interval of two such numbers: the ledger transcribes it in the "
                                   "exponent form (1.2e-4; an interval as a range of two)",
    "footnote letter": "a footnote letter glued to the number",
    "unit": "a unit symbol after the number (a letter-run of at most three letters): the print is a quantity "
            "with its unit, not a plain number; the ledger transcribes the number and names the unit in the label",
}


def refused_print_note(counts):
    """'class N (why); class M (why)' over the refused-class counts, in class order."""
    return ", ".join("%s %d (%s)" % (k, counts[k], REFUSED_PRINT_WHY[k]) for k in REFUSED_PRINT_CLASSES if counts.get(k))
SUMMARY_DESCRIPTION_CLASS = ("description class: not separable in the ledger (a "
                             "description-class discrepancy is booked as a print discrepancy "
                             "where the correct description yields a different value, or as "
                             "verified with the label defect named in the findings)")


def summary_location(app, detail=True):
    """'article, body, p. 656, Table 1 (col 3)' from an appearance row -- every
    piece verbatim from the ledger; the detail string cut at 90 characters."""
    parts = [str(app.get("doc", "")), str(app.get("section", ""))]
    if app.get("page") not in (None, ""):
        parts.append("p. %s" % app.get("page"))
    el = str(app.get("element") or "").strip()
    det = str(app.get("detail") or "").strip() if detail else ""
    if el:
        parts.append(el)
    s = ", ".join(p for p in parts if p)
    if det:
        det = det if len(det) <= 90 else det[:87].rstrip() + "..."
        s += " (%s)" % det
    return s


def derive_summary(ledger):
    """The 7.1 Summary's numbers from a ledger object (the three-table dict):
    coverage counts over distinct reported values with a printed appearance
    (anchors_total = verified + failed + blocked + untested, each a count of
    `status` values: verified = REPRODUCED, failed = DIFFERS, blocked =
    NOT-REPRODUCIBLE and NONRUNNABLE:<label> under a package-fact label together, and every
    null-value row -- IN-PROGRESS, NONRUNNABLE:<label> under a limit of this project,
    NOT-REPRODUCIBLE with status_reason OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE -- whose
    `declares_runnable` is `no` (the declaration governs),
    untested = IN-PROGRESS, NONRUNNABLE:<label> under a limit of this project and
    NOT-REPRODUCIBLE with status_reason OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE, each on a row the
    package does not declare not runnable (null_row_class: a project-limit row is reported in
    findings.md, never the anchor; an OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE row is open, as
    reproduction_status holds it);
    resampling = the verified values on the port-mc-3se leg or with a range-valued
    reproduction, is_resampling_row; recorded_status = the verified values on the
    recorded-status leg, on which the database-wide comparison decided nothing,
    disclosed as "of which K under the article's own verification status, not at
    printed precision by the database-wide comparison" -- never pooled with the
    values verified at printed precision;
    nonrunnable = the blocked values in the card's non-runnability class, a package-fact
    label on a value the package declares runnable), the
    values outside that count, the discrepancy tally (print_discrepancies,
    nonrunnable), the earliest location of each tallied class, and notes on rows
    that contradict themselves (a REPRODUCED or DIFFERS status beside a null port
    value, a port value beside a status that names none, a status outside the
    README: each counted as null_row_class / row_class read it and named)."""
    values = [v for v in ((ledger or {}).get("values") or []) if isinstance(v, dict)]
    apps = [a for a in ((ledger or {}).get("appearances") or []) if isinstance(a, dict)]
    by_val = {}
    for a in apps:
        by_val.setdefault(a.get("value_id"), []).append(a)
    d = dict(anchors_total=0, verified=0, resampling=0, failed=0, blocked=0,
             nonrunnable=0, untested=0, recorded_status=0, values_total=len(values), values_no_appearance=0,
             values_no_appearance_reproduced=0, appearances_total=len(apps),
             print_discrepancies=0, earliest={}, notes=[])
    pool = {"print": [], "nonrunnable": []}
    contradicted = []           # a status that contradicts the row's port value, or no status of the README
    refused = {}                # the stated-class refusals of the print reader, by class
    for v in values:
        rows = by_val.get(v.get("value_id")) or []
        r = v.get("reproduced")
        if not rows:
            d["values_no_appearance"] += 1
            if r is not None:
                d["values_no_appearance_reproduced"] += 1
            continue
        d["anchors_total"] += 1
        cls = row_class(v)
        if r is None:
            # one reading with derive()'s earliest_nonrunnable selection and the
            # validator's C1 (null_row_class)
            ncls, contradiction = null_row_class(v)
            if contradiction:
                contradicted.append("%s (%s)" % (v.get("value_id"), contradiction))
            if ncls == "nonrunnable":
                d["nonrunnable"] += 1
                d["blocked"] += 1
                pool["nonrunnable"].extend(rows)
            elif ncls == "blocked":
                d["blocked"] += 1
            else:
                d["untested"] += 1
            continue
        if cls == "differs":
            d["failed"] += 1
            d["print_discrepancies"] += 1
            pool["print"].extend((a, v) for a in rows)
        elif cls == "reproduced":
            d["verified"] += 1
            if is_resampling_row(v):
                d["resampling"] += 1
            if v.get("comparison_leg") == "recorded-status":
                d["recorded_status"] += 1
            for a in rows:
                pc = published_class(a.get("published"))
                if pc in REFUSED_PRINT_CLASSES:
                    refused[pc] = refused.get(pc, 0) + 1
        else:
            # a port value beside a status that names none (NONRUNNABLE, NOT-REPRODUCIBLE,
            # IN-PROGRESS) or outside the README: counted untested, the contradiction named
            d["untested"] += 1
            contradicted.append("%s (status %r beside a port value)" % (v.get("value_id"), v.get("status")))
    if refused:
        d["notes"].append("%d printed appearance(s) on verified values are of a class the print reader refuses "
                          "(%s): the leg named on the row is not checked against them until the ledger "
                          "transcribes the print in the article's convention"
                          % (sum(refused.values()), refused_print_note(refused)))
    if contradicted:
        d["notes"].append("%d value(s) carry a status that contradicts the row (the validator refuses the "
                          "ledger): counted untested: %s"
                          % (len(contradicted), "; ".join(contradicted[:6])))
    for k, rows in pool.items():
        if not rows:
            continue
        if k == "print":
            a, v = min(rows, key=lambda t: appearance_order(t[0]))
            d["earliest"][k] = dict(location=summary_location(a),
                                    location_nodetail=summary_location(a, False),
                                    published=str(a.get("published", "")),
                                    reproduced=fmt_num(v.get("reproduced")),
                                    appearance_id=a.get("appearance_id"),
                                    value_id=v.get("value_id"))
        else:
            a = min(rows, key=appearance_order)
            d["earliest"][k] = dict(location=summary_location(a),
                                    location_nodetail=summary_location(a, False),
                                    published=str(a.get("published", "")),
                                    appearance_id=a.get("appearance_id"),
                                    value_id=a.get("value_id"))
    return d


def _nonrunnable_subcategory(d):
    """The non-runnable subcategory of the blocked count, bare: an appearance
    grounds the class's location, never a cause, and the ledger states none
    the emitter can read, so none is asserted."""
    n = d.get("nonrunnable") or 0
    return "; of these %d non-runnable" % n if n else ""


def render_summary(d, nodetail=False):
    """The 7.1 Summary block: the coverage statement, a blank line, the
    discrepancy tally by class; every number from derive_summary(); no heading.
    nodetail: the earliest locations carry doc / section / page / element only."""
    n = d["anchors_total"]
    lk = "location_nodetail" if nodetail else "location"
    lines = []
    if n == 0:
        if d["values_total"] == 0:
            lines.append("%s; distinct reported values with a printed appearance): 0 in total -- "
                         "0 verified, 0 failed, 0 blocked, 0 untested: no value and no printed "
                         "appearance is booked, so nothing was tested." % SUMMARY_HEAD)
        else:
            lines.append("%s; distinct reported values with a printed appearance): 0 in total -- "
                         "0 verified, 0 failed, 0 blocked, 0 untested: the ledger books %d value%s, "
                         "none with a printed appearance (%d reproduced by the port, %d null), so no "
                         "printed-precision comparison is derivable from it."
                         % (SUMMARY_HEAD, d["values_total"], "" if d["values_total"] == 1 else "s",
                            d["values_no_appearance_reproduced"],
                            d["values_total"] - d["values_no_appearance_reproduced"]))
        lines.append("")
        lines.append("Discrepancy tally by class: print discrepancies 0; %s; non-runnable 0."
                     % SUMMARY_DESCRIPTION_CLASS)
        return "\n".join(lines) + "\n"
    cov = ("%s; distinct reported values with a printed appearance): %d in total -- %d verified "
           "(REPRODUCED under a leg of the comparison rule)" % (SUMMARY_HEAD, n, d["verified"]))
    # the two subcategories of the verified count: the values verified on the port's own
    # resampling error (or as a range), and the values on the recorded-status leg -- on which
    # the database-wide comparison decided nothing -- in one bracket, semicolon-separated
    # where both apply, never pooled silently with the rest
    subs = []
    if d["resampling"]:
        subs.append("of which %d within three times the port's own resampling error or as a range" % d["resampling"])
    if d.get("recorded_status"):
        subs.append("of which %d under the article's own verification status, not at printed precision by the "
                    "database-wide comparison" % d["recorded_status"])
    if subs:
        cov += " (%s)" % "; ".join(subs)
    cov += (", %d failed (DIFFERS: computed, meets no leg, reason recorded), %d blocked (NOT-REPRODUCIBLE, or "
            "NONRUNNABLE under a fact of the package; a NONRUNNABLE row under a limit of this project, an OUT-OF-SCOPE "
            "or NEEDS-ORIGINAL-SOFTWARE row or an IN-PROGRESS row only under declares_runnable no: not computed for a "
            "reason on record%s), "
            "%d untested "
            "(IN-PROGRESS, or NONRUNNABLE under a limit of this project, SOFTWARE-UNAVAILABLE:<name> or "
            "COMPUTE-TOO-HIGH, or NOT-REPRODUCIBLE under OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE, each on a row "
            "the package does not declare not runnable: open, as reproduction_status holds it)."
            % (d["failed"], d["blocked"], _nonrunnable_subcategory(d), d["untested"]))
    if d["values_no_appearance"]:
        one = d["values_no_appearance"] == 1
        cov += (" %d further ledger value%s carr%s no printed appearance (%d reproduced) and %s "
                "outside that count."
                % (d["values_no_appearance"], "" if one else "s", "ies" if one else "y",
                   d["values_no_appearance_reproduced"], "is" if one else "are"))
    lines.append(cov)
    lines.append("")
    e = d["earliest"]
    parts = []
    if d["print_discrepancies"]:
        parts.append("print discrepancies %d (earliest: %s -- printed %s, reproduced %s)"
                     % (d["print_discrepancies"], e["print"][lk], e["print"]["published"],
                        e["print"]["reproduced"]))
    else:
        parts.append("print discrepancies 0")
    parts.append(SUMMARY_DESCRIPTION_CLASS)
    if d["nonrunnable"] and "nonrunnable" in e:
        parts.append("non-runnable %d (earliest: %s -- printed %s)"
                     % (d["nonrunnable"], e["nonrunnable"][lk], e["nonrunnable"]["published"]))
    else:
        parts.append("non-runnable %d" % d["nonrunnable"])
    lines.append("Discrepancy tally by class: " + "; ".join(parts) + ".")
    return "\n".join(lines) + "\n"


# the released form of the Database ledgers: a values row carries the fields it fills (an
# omitted field reads as empty), a string cell may be null, a numeric cell may be a numeric
# string
VALUE_NULL_FIELDS = ("reproduced", "reproduced_se", "reproduced_se_n", "tolerance", "tolerance_source",
                     "engine_value", "engine_se", "printed_decimals")
STRING_NUMERIC_FIELDS = ("reproduced", "reproduced_se", "reproduced_se_n", "tolerance", "engine_value", "engine_se",
                         "printed_decimals")
NUMERIC_STRING_RE = re.compile(r"^\s*[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?\s*$")


def normalize_ledger(ledger):
    """The released form read as the layout: every values row filled to the README's fields
    (empty where omitted), null string cells read as "", numeric strings read as numbers (an
    empty yes/no flag stays empty: its `otherwise` reading is each consumer's), `machine` filled
    (null) where a released alternatives row omits it. In place; returns the ledger."""
    if not isinstance(ledger, dict):
        return ledger
    for r in ledger.get("values") or []:
        if not isinstance(r, dict):
            continue
        for k in VOCABULARY["value_fields"]:
            if k not in r or (r[k] is None and k not in VALUE_NULL_FIELDS):
                r[k] = None if k in VALUE_NULL_FIELDS else ""
        for k in STRING_NUMERIC_FIELDS:
            x = r.get(k)
            if isinstance(x, str) and NUMERIC_STRING_RE.match(x):
                try:
                    r[k] = int(x) if re.fullmatch(r"\s*[-+]?\d+\s*", x) else float(x)
                except ValueError:
                    pass
    for a in ledger.get("alternatives") or []:
        if isinstance(a, dict):
            a.setdefault("machine", None)
            if a.get("variant") is None:
                a["variant"] = ""
    return ledger


def load_ledger(case_dir):
    """(ledger object or None, note): <case>/ledger/ledger.json read as derive()
    reads it -- the three-table shape of the README, else None with the reason; the
    released form normalized (normalize_ledger)."""
    path = os.path.join(case_dir, "ledger", "ledger.json")
    if not os.path.exists(path):
        return None, "ledger/ledger.json missing"
    try:
        with open(path, encoding="utf-8") as f:
            ledger = json.load(f)
    except Exception as e:  # noqa: BLE001
        return None, "ledger/ledger.json unparsable (%s)" % e
    if not (isinstance(ledger, dict) and all(isinstance(ledger.get(k), list)
                                             for k in ("values", "appearances", "alternatives"))):
        return None, "ledger/ledger.json is not the three-table shape of the README"
    return normalize_ledger(ledger), ""


def render(fields, header=None):
    """The table, and only the table (the one-table rule of WORKFLOW.md 7.2). `header` is accepted and
    not rendered."""
    lines = ["| field | value |", "|---|---|"]
    for c in DB_COLUMNS:
        lines.append("| %s | %s |" % (c, cell(fields.get(c, ""))))
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("case_dirs", nargs="*")
    ap.add_argument("--cases-root", default=None,
                    help="with --all: every immediate subfolder is a case")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--write", action="store_true",
                    help="overwrite <case>/card/database.md (default: no writes)")
    ap.add_argument("--stdout", action="store_true", help="print rendered tables")
    ap.add_argument("--sidecar-dir", default=None,
                    help="write <doi_safe>.json derivation report per case here")
    ap.add_argument("--summary", action="store_true",
                    help="print the 7.1 Summary block derived from <case>/ledger/ledger.json")
    ap.add_argument("--summary-nodetail", action="store_true",
                    help="with --summary: earliest locations without the appearance detail")
    args = ap.parse_args(argv)

    dirs = list(args.case_dirs)
    if args.all:
        root = args.cases_root
        if not root:
            ap.error("--all requires --cases-root (case folders live outside this "
                     "repository)")
        dirs += [os.path.join(root, d) for d in sorted(os.listdir(root))
                 if os.path.isdir(os.path.join(root, d))]
    if not dirs:
        ap.error("no case folders given")
    if args.sidecar_dir:
        os.makedirs(args.sidecar_dir, exist_ok=True)
    n_blank_notes = 0
    rc = 0
    for cd in dirs:
        cd = os.path.abspath(cd)
        if args.summary:
            ledger, why = load_ledger(cd)
            if ledger is None:
                sys.stderr.write("gen_database_md: %s: %s; no Summary derivable\n"
                                 % (os.path.basename(cd), why))
                rc = 1
            else:
                counts = derive_summary(ledger)
                sys.stdout.write(render_summary(counts, nodetail=args.summary_nodetail))
                for n in counts["notes"]:
                    sys.stderr.write("gen_database_md: %s: %s\n" % (os.path.basename(cd), n))
            if not (args.stdout or args.write or args.sidecar_dir):
                continue
        fields, rep = derive(cd)
        txt = render(fields)
        n_blank_notes += len(rep["notes"])
        if args.stdout:
            sys.stdout.write(txt)
        if args.write:
            out = os.path.join(cd, "card", "database.md")
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "w", encoding="utf-8") as f:
                f.write(txt)
        if args.sidecar_dir:
            rep_out = dict(rep)
            rep_out["fields"] = fields
            with open(os.path.join(args.sidecar_dir, rep["case"] + ".json"), "w",
                      encoding="utf-8") as f:
                json.dump(rep_out, f, indent=1, ensure_ascii=False, sort_keys=True)
                f.write("\n")
    if args.summary and not (args.stdout or args.write or args.sidecar_dir):
        return rc
    sys.stderr.write("gen_database_md: %d case(s), %d sidecar note(s)%s\n"
                     % (len(dirs), n_blank_notes,
                        "" if args.write else " [no files written]"))
    return rc


if __name__ == "__main__":
    sys.exit(main())
