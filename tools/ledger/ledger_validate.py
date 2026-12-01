#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""ledger_validate.py -- validate <case>/ledger/ledger.json.

Contract: the `## Ledger layout` section of the README of the companion repository
MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase) -- the vocabulary of record,
carried in the VOCABULARY block below with the additions of this workflow's own that
WORKFLOW.md 7.0 names (one block shared byte for byte with
ledger_writer.py and gen_database_md.py; the ledger selftest asserts it). The
consistency checks read the per-article field table of WORKFLOW.md section 7.2.

Schema checks (S*):
  S1  top level = object with exactly {values, appearances, alternatives}, each an array,
      the `notice` string the README writes on every ledger, and the optional `enumeration`
      array (S26)
  S2  the top-level `notice` is present and a string (the README's Ledger layout: the text
      stating the record's licence, written on every ledger; its wording is not checked);
      each row carries the README's fields (VALUE_FIELDS / APPEARANCE_FIELDS /
      ALTERNATIVE_FIELDS; a values row the fields it fills, `value_id` and `status`
      required); a field outside the row's table is refused by name (`note`, a field of the
      alternatives table, is refused on a values row); the row stays in the checks below on its
      fields of record. The fields a row carries are written in the README's order (the
      writer writes them so): a row written in another order is ONE warning per ledger
      and table, naming the rows -- the order carries no meaning the README states, so
      it is not an error
  S16 the vocabulary of record, field by field: `status` one of REPRODUCED / DIFFERS /
      NOT-REPRODUCIBLE / IN-PROGRESS / NONRUNNABLE:<label> (never bare; the label one of
      PACKAGE-DATA-ABSENT, PACKAGE-CODE-ABSENT, SOFTWARE-UNAVAILABLE:<name> with the name
      in lower case, COMPUTE-TOO-HIGH); a REPRODUCED or DIFFERS cell carries a port value
      and the other statuses none; `status_reason` (NOT-A-CALCULATION / NO-PRODUCING-CODE /
      OUT-OF-SCOPE / NEEDS-ORIGINAL-SOFTWARE) on NOT-REPRODUCIBLE cells only; `original_runnability` a runnability
      label beside a port value only; `reproduced_se` a number, an interval, `n/a:<reason>`
      or `pending` beside a port value (`pending` on IN-PROGRESS, empty on the other null
      cells); `reproduced_se_method` one token, a head and an optional `:<detail>`
      (`mc-sd:batch-means`; `none` where no uncertainty is computed; a method whose head is
      the port's own resampling error -- mc / mc-* / mcse*, monte-carlo*, bootstrap*,
      seed-*, posterior*, the README's one list of record -- is the only kind the
      port-mc-3se leg accepts, and a zero, a pending or an above-the-print error is refused
      there); on the qualitative leg `printed_parsed` is a sign word or a `p<level` token
      (an unrecognised token is refused by name);
      `comparison_leg` (half-unit / port-mc-3se / relative-0.1pct / printed-truncation /
      prose-approx / bound / qualitative / recorded-status), `comparison_class`,
      `printed_parsed` and `printed_decimals` on REPRODUCED cells (`two-step-rounding` the
      one class a DIFFERS cell booked ROUNDING may carry); `printed_parsed` the number this
      tool reads from the print under the class (checked), the operator and limit on the
      bound leg, a statement token on the qualitative leg, empty under a flag /
      reason class; `vs_print_reason` on DIFFERS cells only, one token (the eight
      release tokens, NO-AUTHOR-CODE, or a runnability label; DEPOSIT-DOES-NOT-REPRODUCE-PRINT
      names its evidence in `engine_value_source`); `port_vs_engine_reason` a release token,
      ENGINE-NOT-COMPUTABLE (no engine value) or UNDETERMINED (the cell then IN-PROGRESS), and
      required where an engine value fails the comparison rule against the port value (the
      half-unit and 0.1 percent legs, and three times `engine_se` where that is a number);
      `engine_release` empty or `<software> <version>` (a software word, then a version
      token carrying a digit), beside a non-empty `engine`; the
      engine fields withheld on IN-PROGRESS cells; `declares_runnable` / `log_checkable` yes|no;
      `logged` empty when log_checkable=no
  S17 tokens outside the layout, refused by name: a vocabulary cell (VOCABULARY_FIELDS: status,
      the reason and label cells, the legs and classes, the flags, the engine evidence, the
      exercise, statistic, doc and section cells; the open `reproduced_se_method` list stands
      under its shape rule, S16) holding anything but a token of the layout (layout_token: an
      entry of the VOCABULARY lists, read whole) is an error naming the field and the cell. In a
      free-text field (label, detail, variant, published, logged, `original_script`) the words
      are the article's own and pass; the marker form at the START of the text (a status, label
      or reason word of the layout and a colon, MARKER_HEAD_RE: a status written as text) is
      ONE warning per ledger naming the cells
  S3  types: strings where strings, numbers where numbers; reproduced is number | null |
      {"min","max"} with min < max (range form = mathematical-indeterminacy exception);
      tolerance is a number >= 0 (0 = bit-identical claimed) or null (the README's ledger layout
      default, floating-point ULP of reproduced); tolerance_source is empty, one string,
      or a list of up to three, each in the README's ledger layout form (`<value> <ABS|REL> <setting>
      <file>:<line>` explicit, `default <engine> <setting> <value>` inferred, `<value> <ABS|REL>
      <setting> port` set by the port's own calculation)
  S4  key uniqueness per table (value_id / appearance_id / alternative_id)
  S5  referential integrity: every appearances.value_id and alternatives.value_id exists
      (the sibling working file `ledger/alternatives_unanchored.json`, where WORKFLOW.md 7.0
      puts a secondary-analysis row whose base value has no row in `values`, is outside this
      check: its rows are never dangling alternatives; where the file exists an info line
      says so and it is parsed as JSON, nothing in it checked. Its shape is a `notice` and
      `rows`, each row the alternatives fields plus `base_value_id` and `why_unanchored`)
  S6  appearance_id == "<doc>_<section>_p<page>_<seq>" rebuilt from its own fields
  S7  doc/section enums; doc=appendix -> section=appendix
  S8  ordering totality: (doc, section, page, seq) unique; seq = 1..n contiguous rank
      within each (doc, page); array stored in the defined total order
  S9  section monotone with page order within each doc (warning)
  S10 published non-empty; inferential = array of {stat, printed} non-empty strings
  S11 the range form of `reproduced` is admitted under the README's indeterminacy clause
      (a range only under true mathematical indeterminacy, which the findings card states;
      the ledger has no field for it): an info line names the row; a range beside a
      port-own resampling `reproduced_se_method` is an across-seed envelope, not an
      indeterminacy, and is refused by name (the README's MC-ERROR treatment: a scalar with
      the port's own error in `reproduced_se`)
  S12 the status against the print: `printed` equals the published string of the value's
      first appearance (the README's `printed` row) up to the sign and decimal point as read (a
      minus sign rendered as another character where it stands as a sign, a decimal point
      rendered as a middle dot, a dropped leading zero: print_glyph_normal); a
      REPRODUCED cell's named leg holds against the number of record (leg_holds: the
      recorded printed_parsed wherever the row holds one -- the README: the legs are
      checked against printed_parsed, never by re-parsing the print -- and the print read
      under the row's comparison_class only where printed_parsed is empty; nothing
      compared under a flag / reason class; the half-unit set by
      printed_decimals where recorded, else by the token's own decimals as read; a
      printed_parsed that is not the number the print states under a reading class is
      S16's); the half-unit leg inclusive of an exact tie on the
      printed digits, the port-mc-3se leg within three times (an exact tie on the decimal
      digits within) the port's own Monte Carlo
      spread of the statistic compared over the reproduced_se_n seeds, replications or
      runs (the count named on the leg line; the README sets no minimum and none is
      applied), the relative-0.1pct leg, printed-truncation, prose-approx within one unit of
      the last printed digit, a bound in its direction and strictness, a qualitative
      statement where its token is computable; the recorded-status leg stands without a leg
      being met); a DIFFERS cell meets no leg
      (differs_consistent: every leg readable from the row is held against the port
      value -- within half a unit of the print, the truncation at the printed
      precision, within three times the port's own resampling error, within 0.1 percent
      of the print on a deterministic or a stochastic port, within one unit of the
      number an approximate statement states, a printed bound satisfied, a statement
      token satisfied -- and any one met contradicts the status; a ROUNDING cell
      classed two-step-rounding is the README's own exception to the relative-0.1pct
      and prose-approx legs and reaches the print through one intermediate half-up
      rounding, two_step_rounds; a DIFFERS cell no leg can be read from stands, on an
      info line saying so). The readers are the chain function's where it ships
      beside this validator, this copy's twins otherwise
  S13 alternatives: exercise enum; dropobs rows carry the refit: or approx: variant
      prefix (WORKFLOW 5b step 3; a row without one is read as an exact refit with a
      warning -- the ledger has no prefix field); reimplementation rows agree with reproduced
      within the value row's prespecified tolerance ("identical by rule";
      tolerance 0 = bit-equality)
  S14 timing null-covariance: seconds null <-> {baseline_seconds, machine, runs,
      statistic} null; else runs positive int, statistic in {single, median}
  S15 no internal-infrastructure strings anywhere (absolute paths, session
      identifiers, temporary-directory names)
  S20 unsupported booking -- the inference chain, class 1 (WORKFLOW.md 7.2,
      the inference chain): every non-blank database.md cell outside the six source/archive
      columns (manuscript_source .. erratum_link) must be derived by the chain
      function gen_database_md.py (beside this validator) from the ledger alone; a
      cell the ledger does not derive is `—` on the card, and a non-blank cell the
      ledger does not derive is an error whatever findings.md states (details at
      the block below)
  S21 card contradicts its sources -- class 2: a cell that differs from its
      derivation (booked digits for change/gain, bitwise for the `_full`
      companions, rendering-normalised strings, token equality), a findings
      statement of record that differs from the derivation (the statement is the
      cross-check WORKFLOW.md 7.2 describes: it never differs from the derivation,
      and never fills a cell), one field stated twice with
      different values and no supersession marker, `*_eligible=no` beside rows of
      the exercise over a PRINTED reproducing base -- the chain function's
      printed_base: a non-null reproduced value that no printed appearance
      contradicts and that the article states as a number (rows over a
      reproducing base that has no appearance stating a number -- words that
      state none, or a figure element read by the audit -- are records, not
      evidence of eligibility, and rows over a value that is no reproducing
      base -- a null reproduced value, or a reproduction that differs from its
      print -- are a reconstruction's numbers and not evidence either: `no`
      beside any of them is the chain function's own derivation, a note; nor are
      any of these rows champion candidates for C3 / C5, which read the printed
      predicate, while C4's timed rows keep reproducing_base)
  S22 evidence homed outside the chain -- class 3: a findings statement of a
      numeric, printed-string or earliest_* cell citing a write-up file (a .md,
      .json or other non-.log file under an exercise directory, a non-.log
      file under logs/, or a bare RECEIPT*.md name) and no logs/*.log is an
      error, whether the cell rests on that statement alone or the ledger also
      derives it (never a write-up file); a documentation reading or an eligibility
      call cited to a write-up file warns
  S23 every values row has at least one appearance -- the reverse of S5:
      a values row is by definition a value stated in the article or its appendix
      (the `values` table of the README's ledger layout) and the appearances table is where it is stated, so a
      row no appearance points at is an orphan -- the port's own output, a pseudo-value,
      or an enumeration gap. A WARNING while S23_ORPHAN_WARN_ONLY
      is True, an error when it is False. ONE line per case (the count, the first
      WARN_ONLY_IDS_SHOWN value ids, the rationale once), text and --json alike.
  S24 year-range tails booked as printed values: an appearance whose published
      is the tail of a year range printed
      in its own detail or element ("–90" beside "1980–90", "- 2000" beside
      "1990 - 2000") is a ledger defect -- the second half of a date range read as
      a number, a digit-attach sibling (year_range_tail). The validator names it;
      such rows are ledger defects to delete (the values rows they leave with no
      appearance are S23's), and the chain function reads the row as any other
      appearance. A WARNING while S24_YEAR_TAIL_WARN_ONLY
      is True, an error when it is False. ONE line per case (the count, the first
      WARN_ONLY_IDS_SHOWN appearance ids, the rationale once), text and --json alike.
  S25 an audit description is not a printed claim: an appearance whose `published`
      string carries a figure-reading token (audit_description, the chain function's
      twin -- a pixel / vector / raster read, no printed numeral / value / digits, not
      printed, a figure / plot / curve read, a figure anchor / geometry / element /
      count, read graphically, plotted, digitised) describes how the audit read a
      figure element ('trace height 0.28 (vector read; no tick marks or digits
      printed beside it)', 'bar top near 0.41 (pixel read; the axis prints no
      numeral)', 'heat-map cell (no printed digits)') and is not what the article
      prints, whether or not it also states a number ('1.75 (pixel read)' does, under
      the stated-number rule, and is named all the same). The README's `published` row is the value exactly
      as printed or, for a finding not printed as a number, the printed claim in
      words; the value such a row belongs to is never an exercise champion and never
      fills a largest_* companion (the chain function's largest_change and C3 / C5 read
      audit_description). ONE line per case (the count, the tokens, the first
      WARN_ONLY_IDS_SHOWN appearance ids, the rationale once), as S23 and S24; a
      WARNING while S25_AUDIT_PROSE_WARN_ONLY is True, an error when it is False; a
      printed claim in words ('roughly 65 percent') draws no line.
  S26 the enumeration block: when the top level carries `enumeration` (the frozen
      enumeration of the article's printed values, folded into the ledger), it is an
      array and every row is an object with exactly the four string fields
      {location, printed, value_id, kind}; S1 admits the key, S26 checks the rows.

Consistency checks vs card/database.md (C*), per the derivation rule (WORKFLOW.md 7.2); each
reports CONSISTENT or CONTRADICTS (error): a booked cell the ledger does not derive, or
derives otherwise, is an error (WORKFLOW.md 7.2: a cell the ledger does not derive is `—`,
never filled from findings.md):
  C1  earliest_nonrunnable   -- earliest appearance STATING a number of a value in the
      card's non-runnability class: NONRUNNABLE:<label> with a package-fact label
      (PACKAGE-DATA-ABSENT, PACKAGE-CODE-ABSENT) on a row the package declares runnable; a
      project-limit row (SOFTWARE-UNAVAILABLE:<name>, COMPUTE-TOO-HIGH, and a NOT-REPRODUCIBLE
      row under NEEDS-ORIGINAL-SOFTWARE alike) is no member and never
      the anchor -- a card that books a section on such a row alone is refused, and `none`
      beside only such rows is consistent; a documented restriction (declares_runnable = no)
      is no member (the chain function's states_a_number, the stated-number
      rule: a print that states the value's OWN quantity -- a print the reader parses or
      refuses by class, a hedged or unit-bearing number, a pair or an interval, number
      words and nothing else once a leading hedge or sign and a trailing unit, percent or
      marker are stripped -- WORKFLOW.md 7.2, "all three earliest_* selections run over
      NUMERIC anchors only"; a caption, a qualitative claim and a sentence or title in
      which a number counts something else anchor nothing); the class read as the chain
      function's null_row_class() reads the status, its label and the declaration (an
      IN-PROGRESS, NOT-REPRODUCIBLE or project-limit row is never a member), so C1 and S21
      never disagree on a card
  C2  earliest_rundifference -- earliest appearance stating a number of a DIFFERS value,
      read exactly as the chain function's derive() reads the rows (one oracle, so C2 and
      S21 never disagree on a card): the status is the record -- a REPRODUCED value is never
      a member whatever its digits (its leg is S12's check), a DIFFERS value printed as a
      qualitative claim is a member of the 7.1 tally and anchors nothing. Without the chain
      function beside the validator the validator's own twin of row_class applies and S20
      reports the missing oracle
  C6  earliest_logdifference -- WORKFLOW.md 7.2 row `earliest_logdifference`:
      the C2 selection over the `logged` column, read as the
      chain function's derive() reads it (one oracle): a values row with
      log_checkable=yes whose logged string, parsed as one number, does not
      render the printed `published` at its printed precision under none of the
      fixed family's renderings -- scale x1 / x100 / /100, either sign, rounding
      or truncation at the printed digits; mechanical, no status read, the matched
      rendering in the chain function's sidecar (log_renders_print); NO tolerance
      fence. A logged string or a print that is not one plain number, and a
      suspect row (the logged string equals the row's own reproduced value, that
      value not a whole number, and no shipped artefact is named in the label or
      `original_script`: log_suspect), decide nothing. Without the chain function: rounding at printed
      precision
  C3  largest_dropobs_change -- max |value-reproduced|/|reproduced| over refit:
      dropobs rows (approx: rows never enter the selection) whose value is a
      reproducing base AND has a printed appearance (the chain function's
      states_a_number under the label rule and no audit_description -- WORKFLOW.md 7.2 rows
      `largest_<exercise>_change` and `_published_rounded` require a printed champion;
      a row over a value the article nowhere states, or states only as an audit
      description of a figure element, is no candidate, as the chain function's
      largest_change reads it, so C3 / C5 and S21 never split on a champion)
  C4  largest_reimplementation_gain / largest_reformulation_gain -- max(1, max
      baseline_seconds/seconds over the exercise class): a booked value below 1 is an
      error (WORKFLOW.md 7.2 books One if no qualifying speedup was found); a gain above 1
      with no timed row of its exercise is reported under C4_NO_RECORD_WARN_ONLY
      (a warning while the switch is True, an error when the flag is False); largest_*_baseline
      is the measured
      baseline runtime of the selected attempt -- the best timed row's baseline_seconds
      whether or not its ratio is a qualifying speedup, blank with no timed row over a
      reproducing base (the WORKFLOW.md 7.2 baseline row books no runtime sentinel but
      "`—` where no timed attempt exists"; a
      booked One beside a timed row, or beside none, is an error;
      another runtime booked with no timed row has no record, C4_NO_RECORD_WARN_ONLY)
  C5  largest_multistart_change / largest_precision_change -- as C3 over the class;
      a zero base that did not move is a change of 0, a zero base that moved is Inf
      (WORKFLOW.md 7.2; the chain function's rule, one oracle with S21)
  C7  the print contract: a numeric {earliest_rundifference, largest_dropobs,
      largest_multistart, largest_precision}_published_full prints as its
      _published_rounded at the printed digits (WORKFLOW.md 7.2: the value of the rounded at
      floating-point precision); a largest_* full that is the case's own DIFFERS value of
      that quantity (the full "as computed by us") decides nothing; a dash on either side
      decides nothing; a WARNING while C7_PRINT_CONTRACT_WARN_ONLY is True, an error
      when it is False. The comparator's read before the fence, then the tolerance fence (the
      README's `tolerance` row, the prespecified fence that defines identical): an exercise
      champion's _published_full need not print as its _published_rounded -- the pair is
      read as the comparator reads a print, at printed decimals, then under the leg the
      champion row names (the chain function's leg_holds, the row's comparison_class
      reading the card's print), then under the scale reading (truncation at x1; x100, by
      rounding or truncation, only under the print's percent mark; never /100), and only a
      gap that survives meets the fence: inside the champion row's stated tolerance
      consistent (an info line naming the fence), above it inconsistent -- an error
      whatever the switch says; a tolerance of 0 is the bit-identity claim; a DIFFERS
      status carves nothing out -- and with no fence stated a stochastic or quadrature
      champion (stochastic_champion: the precision exercise, WORKFLOW.md 7.2 row
      precision_eligible -- a numerical integral or simulation; or a port-own resampling
      `reproduced_se_method` on the row) owes one, a WARNING naming the row ('tolerance
      owed'), while a deterministic champion is the print contract's own class. The
      champion row is the values row whose reproduced value the full IS and whose own
      appearance carries the card's print; a tie is refused (a warning, nothing decided),
      none is the card's pair not being one value's (the print contract's line); a
      tolerance that is not a number >= 0 is S3's error and decides nothing here.
      earliest_rundifference is untouched (the package's own float must print as the
      rounded)
  C8  the extension pairing: `extension_type` is scoped to `extension_found=yes` (WORKFLOW.md 7.2 rows
      `extension_found` / `extension_type`; WORKFLOW.md 5d) and takes one of uncertainty /
      sensitivity / substantive -- found=yes with the type blank (an incomplete registration), a
      type beside found no / blank (out of scope) and a type outside the three natures are errors;
      both blank, or found=no with the type blank, decide nothing; both cells are read case-folded

Exit 0 = valid (errors none); warnings do not fail -- the five classes S23 (orphan
rows), S24 (year-range tails), S25 (figure readings described in prose), C4 (a gain with
no runtime record) and C7 (the print contract) warn while their *_WARN_ONLY switches
(S23_ORPHAN, S24_YEAR_TAIL, S25_AUDIT_PROSE, C4_NO_RECORD, C7_PRINT_CONTRACT) are True,
and an empty ledger (all three tables empty) is valid by schema with an S1 warning and a
verdict that says it records nothing. --json for machine output.
--chain-only runs S20-S22 alone against card/database.md; --selftest runs the
synthetic chain fixtures and exits 0 iff every one passes.

`ledger_validate.py <case_dir>` reporting VALID is part of
WORKFLOW.md's final self-check (7.6): a case is not done while its ledger fails the
gate; a ledger produced by any means other than ledger_writer.py must pass the same
checks. The chain selftest's fixture families include the leg readings over starred,
middle-dot, exponent and unit-word prints (`truncation_*`, `unit_word_*`, `flagged_*`),
the status-print consistency (`*_leg_fails`, `*_agrees_under_differs`), the two-step
rounding, the tokens outside the layout and the marker form (`layout_*`) and the field set (`s2_*`).
"""

import argparse
import decimal
import fnmatch
import json
import math
import os
import re
import shutil
import sys
import tempfile
import unicodedata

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
# the fields whose empty cell is null (the numeric cells); every other empty cell is ""
VALUE_NULL_FIELDS = ("reproduced", "reproduced_se", "reproduced_se_n", "tolerance", "tolerance_source",
                     "engine_value", "engine_se", "printed_decimals")
# numeric cells the Database ledgers may write as numeric strings: read as numbers, warned once
STRING_NUMERIC_FIELDS = ("reproduced", "reproduced_se", "reproduced_se_n", "tolerance", "engine_value", "engine_se",
                         "printed_decimals")
# the alternatives keys a row may leave out: this workflow's own `machine` and the secondary-row keys
ALTERNATIVE_OPTIONAL_FIELDS = ("machine", "published", "change", "direction", "note")
# the alternatives keys of this workflow's own, beyond the README's ten-field table (named apart in S2's message)
ALTERNATIVE_OWN_KEYS = ("machine", "published", "change", "direction")
NUMERIC_STRING_RE = re.compile(r"^\s*[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?\s*$")


def _decimals_of(x):
    """The decimals a number carries in its shortest decimal form (repr): 1.22 -> 2, 1.0 -> 0, 1e-05 -> 5."""
    t = repr(float(x))
    if "e" in t or "E" in t:
        m = re.match(r"^-?(\d+)(?:\.(\d+))?[eE]([-+]?\d+)$", t)
        return max(0, len(m.group(2) or "") - int(m.group(3))) if m else 0
    frac = t.split(".")[1] if "." in t else ""
    return 0 if frac in ("", "0") else len(frac)


def parse_numeric_string(x):
    """A numeric string ('18.84', '1', '-2e-5') as its number (an int where the text is an
    integer), else None."""
    if not isinstance(x, str) or not NUMERIC_STRING_RE.match(x):
        return None
    t = x.strip()
    try:
        return int(t) if re.fullmatch(r"[-+]?\d+", t) else float(t)
    except ValueError:
        return None
# tolerance_source (the README's `tolerance_source` row): `<value> <ABS|REL> <setting> <file>:<line>` when explicit,
# `default <engine> <setting> <value>` when inferred, `<value> <ABS|REL> <setting> port` when the port's own
# calculation sets it. The README fixes the ORDER of the parts,
# not their character set: the check anchors on the fixed parts only -- the ABS|REL token, the
# trailing :<line> or the closing word port, the leading word default -- and lets value, setting, engine and file be
# non-empty text (a path with a space, a two-word setting, a literal as the code prints it
# such as 1.e-6 or 1d-8, a symbolic value such as eps or sqrt(eps), all as written).
TOLERANCE_SOURCE_RE = re.compile(
    r"^(?:.+? (?:ABS|REL) \S+(?: \S+)+:[0-9]+"       # explicit: value, class token, setting, file:line (two or more words after the token)
    r"|.+? (?:ABS|REL) \S+(?: \S+)* port"             # the port's own: value, class token, setting, the word port
    r"|default \S+(?: \S+){2,})$")                     # inferred: default, engine, setting, value (three or more words)
# A class under one of the warning switches below is reported as ONE line per case -- the
# count, the first WARN_ONLY_IDS_SHOWN value ids, the rationale stated once -- in the text
# report and in --json alike.
WARN_ONLY_IDS_SHOWN = 10
# C4: a gain booked above 1 with no runtime record of its exercise in the ledger has no basis in
# the phase-5c runtime records 7.2 selects over -- a WARNING while this is True (the case stays
# VALID), an error when the flag is False
C4_NO_RECORD_WARN_ONLY = True
# C7: the print contract between a numeric _published_full and its _published_rounded -- a WARNING
# while this is True (the case stays VALID), an error when the flag is False
C7_PRINT_CONTRACT_WARN_ONLY = True
C7_PRINT_CONTRACT_WHY = ("a warning while C7_PRINT_CONTRACT_WARN_ONLY is True: a numeric _published_full whose printed "
                         "form differs from _published_rounded (an error when the flag is False)")
C4_NO_RECORD_WHY = ("a warning while C4_NO_RECORD_WARN_ONLY is True: a gain above 1 or a baseline runtime with no "
                    "basis in the ledger's runtime records (an error when the flag is False)")
# S1 / S2 / S26: the three tables every ledger carries, the `notice` string the README's Ledger
# layout writes on every ledger (S2: its absence is an error; S1 admits the key), and the optional
# enumeration block (an array of {location, printed, value_id, kind} string rows -- the frozen
# enumeration schema).
TOP_LEVEL_TABLES = {"values", "appearances", "alternatives"}
#: `notice`: the one-line notice of every ledger (the README's Ledger layout: a text stating the record's
#: licence, written on every ledger), a string; its wording is the publisher's -- ledger_writer.py writes the
#: text its --notice option gives -- and is not checked; `enumeration`: the frozen enumeration schema folded
#: into the ledger
TOP_LEVEL_OPTIONAL = {"enumeration", "notice"}
TOP_LEVEL_REQUIRED_STRINGS = ("notice",)
#: the notice ledger_writer.py writes when given none (its DEFAULT_NOTICE; the ledger selftest asserts the two
#: are one text): the empty string, which states no licence; the selftest fixtures below carry it
DEFAULT_NOTICE = ""
ENUMERATION_FIELDS = ("location", "printed", "value_id", "kind")

# S23: a values row with no appearance (an own-output row, or a printed-but-unmapped row) is a
# WARNING while this is True; set False and the row becomes an S23 error, nothing else changes.
S23_ORPHAN_WARN_ONLY = True
S23_ORPHAN_WHY = ("a warning while S23_ORPHAN_WARN_ONLY is True: a values row with no appearance "
                  "(an error when the flag is False)")
# S24: an appearance whose published is the tail of a year range printed in its own
# detail ("–90" beside "1980–90") is a ledger defect, a digit-attach sibling, to be
# deleted together with the values row it leaves with no appearance (S23's). A WARNING
# while this is True; set False and the row
# becomes an S24 error, nothing else changes (the chain function reads the row as any
# other appearance).
S24_YEAR_TAIL_WARN_ONLY = True
S24_YEAR_TAIL_WHY = ("a warning while S24_YEAR_TAIL_WARN_ONLY is True: an appearance whose published is "
                     "the tail of a year range (an error when the flag is False)")
# S25: an appearance whose `published` string is an audit description of a figure element
# (audit_description) -- a WARNING while this is True (the case stays VALID), an error when the flag is False.
S25_AUDIT_PROSE_WARN_ONLY = True
S25_AUDIT_PROSE_WHY = ("a warning while S25_AUDIT_PROSE_WARN_ONLY is True: an appearance whose published "
                       "string is an audit description of a figure element, not the printed string "
                       "or the printed claim in words (an error when the flag is False)")
DOCS = list(VOCABULARY["docs"])
SECTIONS = list(VOCABULARY["sections"])
EXERCISES = list(VOCABULARY["exercises"])

# Strings that identify a build environment rather than the article: absolute paths,
# session identifiers and temporary-directory names never belong in a ledger.
INFRA_RE = re.compile("|".join([
    r"/(?:mnt|home|srv|tmp|var|Users)/",
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
]))

SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
# the README's `engine_release` form: `<software> <version>` -- a software name (letters, digits and the
# punctuation product names carry, `Stata/MP` among them), one space, a version token carrying a digit
# (`17.0`, `R2021a`, `8.4`, `4.3.1`)
ENGINE_RELEASE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.+/-]*(?: [A-Za-z][A-Za-z0-9_.+/-]*)* \S*\d\S*$")

# The status readers -- the chain function's twin: every function from status_head
# through differs_consistent below (and the arithmetic twins truncates_to, range_contains,
# chain_print, rounds_via_chain, fmt_num) is byte-identical to gen_database_md.py's (the
# ledger selftest asserts inspect.getsource equality on each), so S12, S16, C1, C2 and C7
# read one vocabulary with the chain function.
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

def same_bound_limit(printed, recorded):
    """Whether a recorded bound limit is the printed one: an exact zero limit compared
    exactly, otherwise the sign exactly and the magnitude within 1e-12 relative to the
    printed limit (so a limit of 1e-13 with its sign reversed is never the same)."""
    if printed == 0 or recorded == 0:
        return printed == recorded
    if (printed < 0) != (recorded < 0):
        return False
    return abs(printed - recorded) <= 1e-12 * abs(printed)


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



def first_ids(ids, n=None):
    """The first n value ids of a class under a warning switch, quoted, with the remainder counted."""
    n = WARN_ONLY_IDS_SHOWN if n is None else n
    shown = ", ".join(repr(i) for i in ids[:n])
    return shown if len(ids) <= n else "%s, ... (+%d more)" % (shown, len(ids) - n)


class Report:
    def __init__(self):
        self.errors, self.warnings, self.info = [], [], []

    def err(self, code, msg):
        self.errors.append("%s %s" % (code, msg))

    def warn(self, code, msg):
        self.warnings.append("%s %s" % (code, msg))

    def note(self, code, msg):
        self.info.append("%s %s" % (code, msg))


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def is_range(x):
    return (isinstance(x, dict) and set(x.keys()) == {"min", "max"}
            and is_num(x["min"]) and is_num(x["max"]) and x["min"] < x["max"])


LOCATION_RE = re.compile(r"^(?:t[a-z]*\d+[a-z]*_r\d+_c\d+(?:_\d+)?|f[a-z]*\d+[a-z]*_\d+|eq[a-z]*\d+[a-z]*_\d+|txt_p[a-z0-9]+_l\d+_[nw]\d+(?:_\d+)?)$")


def page_key(page):
    p = str(page)
    m = re.match(r"^([A-Za-z]*)(\d+)$", p)
    if m:
        return (0 if not m.group(1) else 1, m.group(1).upper(), int(m.group(2)))
    return (2, p, 0)


def appearance_order(row):
    try:
        return (DOCS.index(row["doc"]), SECTIONS.index(row["section"]),
                page_key(row["page"]), row["seq"])
    except (ValueError, KeyError, TypeError):
        return (99, 99, (9, "", 0), 10 ** 9)


# The chain function's print grammar (gen_database_md.py), byte for byte -- tools/ledger/selftest.py
# asserts the pattern, the marks, the dots and the three readers equal, so S12 (this copy) and C2 (the
# chain function's) read a printed cell the same way. A printed cell is one plain number: an optional wrapper (parentheses, braces,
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
# p.p. -> the number over one hundred as well, two digits; basis point(s) / bp(s) -> the number over ten thousand, four digits;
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


# The chain function's anchor test (gen_database_md.ANCHOR_*_RE / NUMBER_WORDS_RE / states_a_number),
# byte for byte -- tools/ledger/selftest.py asserts inspect.getsource equality and the
# same table on both copies. C1 / C2 read the anchors through the chain function
# (_chain_states_a_number); this copy serves a chain function without the reader and the
# validator's own reading.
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


# S24: a year-range tail -- a printed cell
# whose `published` is the second half of a date range printed in its own `detail` or
# `element` ("–90" beside "1980–90", "- 2000" beside "1990 - 2000") -- is a LEDGER defect,
# a digit-attach sibling; the validator names it here, the row being a defect to delete from
# the ledger. The chain function reads the row as any other appearance (the string states a
# number, and the hyphen form parses as a negative number).
YEAR_TAIL_RE = re.compile(r"^[-–−]\s*(\d{2}|(?:1[6-9]|20)\d{2})$")
YEAR_DASH = r"[-–−]"


def year_range_tail(app):
    """True when the appearance's `published` is the tail of a year range printed in its
    own `detail` (or `element`): the published string, stripped, is a dash (hyphen, en
    dash or minus), optional whitespace and two digits or a four-digit year, and the
    detail or element carries a four-digit year, optional whitespace, a dash of the three
    kinds, optional whitespace and exactly that tail, not followed by a digit. Anything
    else -- a number, a number beside a year range that is not its tail, the whole range as
    the print, a non-string -- is no tail."""
    if not isinstance(app, dict):
        return False
    pub = app.get("published")
    if not isinstance(pub, str):
        return False
    m = YEAR_TAIL_RE.match(pub.strip())
    if not m:
        return False
    tail_re = re.compile(r"(?:1[6-9]|20)\d{2}\s*" + YEAR_DASH + r"\s*" + re.escape(m.group(1)) + r"(?!\d)")
    for key in ("detail", "element"):
        text = app.get(key)
        if isinstance(text, str) and tail_re.search(text):
            return True
    return False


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


def load_database_md(case_dir, rep, warn_empty=True):
    """{field: value} from card/database.md. A card that is not there, or one
    that carries no `| field | value |` row, is said so (C0, a warning: the
    consistency and chain checks then have nothing to read -- the verdict
    label names it), never a silent {} that reads as a clean card."""
    path = os.path.join(case_dir, "card", "database.md")
    fields = {}
    if not os.path.exists(path):
        rep.warn("C0", "card/database.md missing -- consistency checks skipped")
        return fields
    with open(path, encoding="utf-8") as fh:     # closed: a ResourceWarning under -W error otherwise
        for line in fh:
            m = re.match(r"^\|\s*([A-Za-z_0-9]+)\s*\|\s*(.*?)\s*\|\s*$", line)
            if m and m.group(1) != "field":
                k = m.group(1)
                v = m.group(2)
                fields[k] = "" if v in ("—", "-", "") else v
    if not fields and warn_empty:
        rep.warn("C0", "card/database.md carries no `| field | value |` row -- consistency "
                 "checks skipped")
    return fields


def verdict_label(rep):
    """The one-line verdict: INVALID on any error; VALID, qualified when the ledger is
    empty (the S1 warning: nothing recorded) or when a C0 warning says the card checks
    (C1-C8, S20-S22) did not run."""
    if rep.errors:
        return "INVALID"
    if any(w.startswith("S1 the ledger is empty") for w in rep.warnings):
        return "VALID (empty ledger: valid by schema, no value checked and no runtime measured)"
    c0 = [w for w in rep.warnings if w.split()[0] == "C0"]
    if not c0:
        return "VALID"
    why = ("no card/database.md" if "missing" in c0[0]
           else "card/database.md carries no field row")
    return "VALID (schema only; consistency checks skipped: %s)" % why


def validate(case_dir, rep):
    case_dir = os.path.abspath(case_dir)
    path = os.path.join(case_dir, "ledger", "ledger.json")
    if not os.path.exists(path):
        rep.err("S0", "ledger/ledger.json missing")
        return
    try:
        with open(path) as f:
            ledger = json.load(f)
    except Exception as e:
        rep.err("S0", "unparsable JSON: %s" % e)
        return

    # S1
    if not isinstance(ledger, dict) or not (
            TOP_LEVEL_TABLES <= set(ledger.keys()) <= TOP_LEVEL_TABLES | TOP_LEVEL_OPTIONAL):
        rep.err("S1", "top level must be exactly {values, appearances, alternatives} "
                      "(plus the notice string every ledger carries and the optional enumeration array)")
        return
    for t in ("values", "appearances", "alternatives", "enumeration"):
        if t in ledger and not isinstance(ledger[t], list):
            rep.err("S1", "%s is not an array" % t)
            return

    values, apps, alts = ledger["values"], ledger["appearances"], ledger["alternatives"]
    # An empty ledger passes every schema check trivially; the report says what that
    # VALID means -- no value checked, no runtime measured -- instead of a bare verdict.
    if not values and not apps and not alts:
        rep.warn("S1", "the ledger is empty (no values, appearances or alternatives rows): valid by "
                       "schema, but it records no value checked and no runtime measured")

    # S2 the top-level `notice`: the README's Ledger layout writes the licence text on every ledger,
    # so its absence is an error (a top-level key, not a cell: the released-form tolerance for an
    # omitted cell does not reach it); a notice that is not a string is refused with it; its wording is
    # the publisher's and is not checked
    for k in TOP_LEVEL_REQUIRED_STRINGS:
        if k not in ledger:
            rep.err("S2", "top-level `%s` missing: the README's Ledger layout writes the fixed licence text on "
                          "every ledger (one top-level key before the three tables)" % k)
        elif not isinstance(ledger[k], str):
            rep.err("S2", "top-level `%s` is not a string: the fixed licence text the README's Ledger layout "
                          "writes on every ledger" % k)
    # S26 the enumeration block (optional): every row an object with exactly the four
    # string fields of ENUMERATION_FIELDS -- the frozen enumeration schema folded into the ledger.
    if "enumeration" in ledger:
        bad = [i for i, row in enumerate(ledger["enumeration"])
               if not (isinstance(row, dict) and set(row.keys()) == set(ENUMERATION_FIELDS)
                       and all(isinstance(row[k], str) for k in ENUMERATION_FIELDS))]
        if bad:
            rep.err("S26", "%d enumeration row%s not an object with exactly the string fields "
                           "{location, printed, value_id, kind}: row index %s"
                    % (len(bad), " is" if len(bad) == 1 else "s are", first_ids(bad)))

    # S2 field sets -- the released form of the Database ledgers: a values row carries the
    # fields it fills (an omitted field reads as empty; only `value_id` and `status` are
    # required), a string cell may be written as JSON null, and this workflow's own
    # alternatives key `machine` may be absent. An unknown field is refused by name
    # (every key outside the README's table, `engine_run_id` among them, and on a values row
    # the alternatives table's `note`). The
    # fields of record a row carries are written in the README's order (the writer's
    # order): a row whose fields are in another order is ONE warning per ledger and table
    # naming the rows (out_of_order_rows: the order carries no meaning the README states, so
    # it is a warning, not an error). A numeric cell
    # written as a numeric string is read as the number, ONE warning per ledger
    # (STRING_NUMERIC_FIELDS).
    string_numeric_rows, unknown_rows = [], {}
    out_of_order_rows = {"values": [], "appearances": [], "alternatives": []}

    def in_readme_order(row, fields):
        pos = [fields.index(k) for k in row if k in fields]
        return pos == sorted(pos)
    for i, r in enumerate(values):
        if not isinstance(r, dict):
            rep.err("S2", "values[%d] not an object" % i)
            continue
        keys = list(r.keys())
        if not in_readme_order(r, VALUE_FIELDS):
            out_of_order_rows["values"].append(r.get("value_id"))
        unknown = [k for k in keys if k not in VALUE_FIELDS]
        required_missing = [k for k in ("value_id", "status") if k not in keys]
        for k in unknown:
            unknown_rows.setdefault(k, []).append(r.get("value_id"))
        if required_missing:
            rep.err("S2", "values[%d] (%s) lacks %s: the two fields every row carries"
                    % (i, r.get("value_id"), ", ".join(required_missing)))
        for k in unknown:
            del r[k]            # the row stays in the checks below on its fields of record
        for k in VALUE_FIELDS:
            if k not in r or (r[k] is None and k not in VALUE_NULL_FIELDS):
                r[k] = None if k in VALUE_NULL_FIELDS else ""      # an omitted field reads as empty
        if r.get("declares_runnable") == "":
            r["declares_runnable"] = "yes"       # the README's `yes otherwise`
        if r.get("log_checkable") == "":
            r["log_checkable"] = "no"            # the README's `no otherwise`
        for k in STRING_NUMERIC_FIELDS:
            x = r.get(k)
            if isinstance(x, str) and x.strip() and parse_numeric_string(x) is not None:
                r[k] = parse_numeric_string(x)
                string_numeric_rows.append("%s.%s" % (r.get("value_id"), k))
    for k, ids in sorted(unknown_rows.items()):
        rep.err("S2", "%d values row%s carr%s the unknown field %s: not in the README's values table (%d fields); "
                      "refused by name: %s" % (len(ids), "" if len(ids) == 1 else "s", "ies" if len(ids) == 1 else "y",
                                              k, len(VALUE_FIELDS), first_ids(ids)))
    if string_numeric_rows:
        rep.warn("S2", "%d numeric cell%s written as a numeric string, read as the number: %s"
                 % (len(string_numeric_rows), "" if len(string_numeric_rows) == 1 else "s", first_ids(string_numeric_rows)))
    for t, rows, fields, optional in (("appearances", apps, APPEARANCE_FIELDS, ()),
                                      ("alternatives", alts, ALTERNATIVE_FIELDS, ALTERNATIVE_OPTIONAL_FIELDS)):
        for i, r in enumerate(rows):
            if not isinstance(r, dict):
                rep.err("S2", "%s[%d] not an object" % (t, i))
                continue
            keys = set(r.keys())
            unknown = [k for k in r if k not in fields]
            missing = [k for k in fields if k not in keys and k not in optional]
            if unknown or missing:
                # the alternatives fields of record are the README's ten and four keys of this
                # workflow's own (machine, published, change, direction; ALTERNATIVE_OWN_KEYS), named apart
                own = [k for k in fields if k in ALTERNATIVE_OWN_KEYS] if t == "alternatives" else []
                rep.err("S2", "%s[%d] fields: missing %s, unknown %s (the README's %s table: %s%s)"
                        % (t, i, missing, unknown, t, ", ".join(k for k in fields if k not in own),
                           "; and this workflow's own keys beyond the README's table: %s" % ", ".join(own) if own else ""))
            if not in_readme_order(r, fields):
                out_of_order_rows[t].append(r.get("appearance_id" if t == "appearances" else "alternative_id"))
            for k in unknown:
                del r[k]
            for k in optional:
                r.setdefault(k, None)
    for t, ids in out_of_order_rows.items():
        if ids:
            rep.warn("S2", "%d %s row%s carr%s fields in an order other than the README's table's (the order the "
                           "writer writes): %s" % (len(ids), t, "" if len(ids) == 1 else "s",
                                                   "ies its" if len(ids) == 1 else "y their", first_ids(ids)))

    # S16 on the secondary-row keys of alternatives: `direction` one of this workflow's own five
    # tokens (the README's alternatives table has no `direction` row; the key is one of
    # ALTERNATIVE_OWN_KEYS)
    for i, r in enumerate(alts):
        if isinstance(r, dict) and r.get("direction") not in (None, "") and r.get("direction") not in VOCABULARY["direction"]:
            rep.err("S16", "alternatives[%d] direction %r: one of %s" % (i, r.get("direction"), ", ".join(VOCABULARY["direction"])))

    def rows_ok(rows, fields):
        return [r for r in rows if isinstance(r, dict) and set(r.keys()) == set(fields)]

    values = [r for r in values if isinstance(r, dict)
              and set(r.keys()) == set(VALUE_FIELDS) and r.get("value_id") not in (None, "") and r.get("status") not in (None, "")]
    apps = rows_ok(apps, APPEARANCE_FIELDS)
    alts = rows_ok(alts, ALTERNATIVE_FIELDS)

    # S4 uniqueness
    def uniq(rows, key, code):
        seen = {}
        for r in rows:
            k = r[key]
            if k in seen:
                rep.err(code, "duplicate %s %r" % (key, k))
            seen[k] = r
        return seen

    vmap = uniq(values, "value_id", "S4")
    uniq(apps, "appearance_id", "S4")
    uniq(alts, "alternative_id", "S4")

    # S17 tokens outside the layout, refused by name: a vocabulary cell (VOCABULARY_FIELDS -- status,
    # the reason and label cells, the legs and classes, the yes/no flags; the open
    # `reproduced_se_method` list stands under its shape rule, S16) holding anything but a token of
    # the layout (layout_token) is an error naming the field and the cell; in a free-text field
    # (label, detail, variant, published, ...) the words are the article's own and pass, and only
    # the marker form opening the text (MARKER_HEAD_RE: "DIFFERS: ...", a status written as text)
    # draws a WARNING naming the cells
    marker_cells = []
    for t, rows in (("values", values), ("appearances", apps), ("alternatives", alts)):
        key = {"values": "value_id", "appearances": "appearance_id", "alternatives": "alternative_id"}[t]
        for r in rows:
            for k, val in r.items():
                if k in VOCABULARY_FIELDS:
                    if k not in OPEN_LIST_FIELDS and isinstance(val, str) and val and not layout_token(val):
                        rep.err("S17", "%s %r field %s carries %r: not a token of the ledger layout (%s)"
                                % (t[:-1], r.get(key), k, val, VOCABULARY["source"]))
                elif isinstance(val, str):
                    m = MARKER_HEAD_RE.match(val)
                    if m:
                        marker_cells.append("%s.%s (%s:)" % (r.get(key), k, m.group(1)))
    if marker_cells:
        rep.warn("S17", "%d free-text cell%s open%s with the marker form of a layout token (a status written as "
                        "text, not a status; the row's `status` is the record): %s"
                 % (len(marker_cells), "" if len(marker_cells) == 1 else "s", "s" if len(marker_cells) == 1 else "",
                    first_ids(marker_cells)))

    # S3 types; S16 the vocabulary of record, field by field (VOCABULARY)
    two_step_other = []
    for v in values:
        vid = v["value_id"]
        if not (isinstance(vid, str) and SLUG_RE.match(vid or "")):
            rep.err("S3", "value_id %r not a slug" % (vid,))
        if not isinstance(v["label"], str) or not v["label"].strip():
            rep.err("S3", "value %r label empty" % vid)
        r = v["reproduced"]
        if not (r is None or is_num(r) or is_range(r)):
            rep.err("S3", "value %r reproduced must be number|null|{min,max} range" % vid)
        t = v["tolerance"]
        if not (t is None or (is_num(t) and t >= 0)):
            rep.err("S3", "value %r tolerance must be a number >= 0, or null for the "
                    "README's default (floating-point ULP)" % vid)
        ts = v["tolerance_source"]
        ts_list = [] if ts is None or ts == "" else ([ts] if isinstance(ts, str) else ts)
        if not (isinstance(ts_list, list) and len(ts_list) <= 3 and all(isinstance(x, str) for x in ts_list)):
            rep.err("S3", "value %r tolerance_source must be a string, a list of one to three "
                    "strings, or empty (the README's `tolerance_source` row)" % vid)
        else:
            for x in ts_list:
                if not TOLERANCE_SOURCE_RE.match(x):
                    rep.err("S3", "value %r tolerance_source %r is not in the README's form "
                            "`<value> <ABS|REL> <setting> <file>:<line>` (explicit), "
                            "`default <engine> <setting> <value>` (inferred) or "
                            "`<value> <ABS|REL> <setting> port` (the port's own)" % (vid, x[:80]))
        for f in ("printed", "status", "status_reason", "original_runnability", "reproduced_se_method",
                  "comparison_leg", "comparison_class", "printed_parsed", "logged",
                  "original_script", "engine", "engine_release",
                  "engine_value_source", "port_vs_engine_reason", "vs_print_reason"):
            if not isinstance(v[f], str):
                rep.err("S3", "value %r %s must be a string (empty where the README says empty)" % (vid, f))
                v[f] = "" if v[f] is None else str(v[f])
        for f in ("engine_value",):
            if not (is_empty(v[f]) or is_num(v[f])):
                rep.err("S3", "value %r %s must be a number or empty" % (vid, f))
        if not (is_empty(v["engine_se"]) or is_num(v["engine_se"]) or is_range(v["engine_se"])
                or (isinstance(v["engine_se"], str) and v["engine_se"].startswith("n/a:") and v["engine_se"][4:].strip())):
            rep.err("S3", "value %r engine_se must be a number, a {min,max} interval, `n/a:<reason>` or empty" % vid)
        se = v["reproduced_se"]
        if not (is_empty(se) or is_num(se) or is_range(se) or se == "pending"
                or (isinstance(se, str) and se.startswith("n/a:") and se[4:].strip())):
            rep.err("S3", "value %r reproduced_se must be a number, a {min,max} interval, `n/a:<reason>`, "
                    "`pending` or empty (the README's `reproduced_se` row)" % vid)
        n = v["reproduced_se_n"]
        if isinstance(n, float) and n.is_integer() and n >= 1:
            n = v["reproduced_se_n"] = int(n)
        if not (is_empty(n) or (isinstance(n, int) and not isinstance(n, bool) and n >= 1)
                or (isinstance(n, str) and n.strip())):
            rep.err("S3", "value %r reproduced_se_n must be a positive integer, a description of the sample behind the "
                           "error, or empty" % vid)
        pd = v["printed_decimals"]
        if not (is_empty(pd) or (isinstance(pd, int) and not isinstance(pd, bool))):
            rep.err("S3", "value %r printed_decimals must be an integer or empty (negative for an exponent print: the "
                           "place of its last mantissa digit)" % vid)

        # ---- S16: the status and its companions, as the README's tables read them
        status = v["status"]
        head = status_head(status)
        if head is None:
            rep.err("S16", "value %r status %r is not a status of the README: one of %s (NONRUNNABLE never "
                           "bare, its label one of %s)"
                    % (vid, status, ", ".join(VOCABULARY["status"]), ", ".join(VOCABULARY["runnability_labels"])))
        elif head == "NONRUNNABLE" and not runnability_label_ok(status_label(status)):
            rep.err("S16", "value %r status %r: the label %r is not a runnability label of the README (%s; "
                           "the software name in lower case)"
                    % (vid, status, status_label(status), ", ".join(VOCABULARY["runnability_labels"])))
        for flag in ("declares_runnable", "log_checkable"):
            if v[flag] not in VOCABULARY["yes_no"]:
                rep.err("S16", "value %r %s must be \"yes\" or \"no\"" % (vid, flag))
        if v["log_checkable"] == "no" and v["logged"].strip():
            rep.err("S16", "value %r logged must be empty when log_checkable=no" % vid)
        has_port_value = head in ("REPRODUCED", "DIFFERS")
        if has_port_value and r is None:
            rep.err("S16", "value %r status %s requires a port value in `reproduced` (null given)" % (vid, head))
        if head in ("NONRUNNABLE", "NOT-REPRODUCIBLE", "IN-PROGRESS") and r is not None:
            rep.err("S16", "value %r status %s requires `reproduced` empty (the README: withheld on IN-PROGRESS, "
                           "empty on NONRUNNABLE:<label>, no value of record on NOT-REPRODUCIBLE)" % (vid, status))
        # status_reason: on NOT-REPRODUCIBLE cells only, one of four
        sr = v["status_reason"]
        if head == "NOT-REPRODUCIBLE":
            if sr not in VOCABULARY["status_reason"]:
                rep.err("S16", "value %r status_reason %r: a NOT-REPRODUCIBLE cell carries one of %s"
                        % (vid, sr, ", ".join(VOCABULARY["status_reason"])))
        elif sr:
            rep.err("S16", "value %r status_reason %r on a %s cell: empty on every status but NOT-REPRODUCIBLE"
                    % (vid, sr, status))
        # original_runnability: beside a port value only, a runnability label or empty
        orr = v["original_runnability"]
        if orr:
            if not runnability_label_ok(orr):
                rep.err("S16", "value %r original_runnability %r is not a runnability label of the README (%s)"
                        % (vid, orr, ", ".join(VOCABULARY["runnability_labels"])))
            elif head == "NONRUNNABLE" and orr != status_label(status):
                # the Database ledgers carry the label on null cells too (a fact about the original, admitted);
                # on a NONRUNNABLE cell it must be the status's own label
                rep.err("S16", "value %r original_runnability %r on a %s cell differs from the status's label"
                        % (vid, orr, status))
        # reproduced_se / reproduced_se_method / reproduced_se_n
        sem = v["reproduced_se_method"]
        if sem and not SE_METHOD_RE.match(sem):
            rep.err("S16", "value %r reproduced_se_method %r is not one token (a head of lower-case letters, digits "
                           "and hyphens, then an optional `:<detail>`; the README's examples: %s, `mc-sd:batch-means`)"
                    % (vid, sem, ", ".join(VOCABULARY["se_method_examples"])))
        if has_port_value:
            if is_empty(se) and sem != "none":
                rep.err("S16", "value %r reproduced_se is empty beside a port value with reproduced_se_method %r: a "
                               "number, a {min,max} interval, `n/a:<reason>` or `pending` (empty only with `none`)" % (vid, sem))
            if not sem:
                rep.err("S16", "value %r reproduced_se_method is empty beside a port value: one token, a head and "
                               "an optional `:<detail>` (`none` where no uncertainty is computed)" % vid)
            elif sem == "none" and (is_num(se) or is_range(se)):
                rep.err("S16", "value %r reproduced_se_method `none` beside a computed reproduced_se %s"
                        % (vid, fmt_num(se)))
        else:
            if not (is_empty(se) or (se == "pending" and head == "IN-PROGRESS")):
                rep.err("S16", "value %r reproduced_se %r on a %s cell: empty (`pending` on IN-PROGRESS only)"
                        % (vid, se, status))
            if sem not in ("", "none"):
                rep.err("S16", "value %r reproduced_se_method %r on a %s cell: empty or `none`" % (vid, sem, status))
            if not is_empty(n):
                rep.err("S16", "value %r reproduced_se_n on a %s cell: empty" % (vid, status))
        # comparison_leg / comparison_class / printed_parsed / printed_decimals: REPRODUCED cells
        leg, cls = v["comparison_leg"], v["comparison_class"]
        if head == "REPRODUCED":
            if leg not in VOCABULARY["comparison_leg"]:
                rep.err("S16", "value %r comparison_leg %r: every REPRODUCED cell names its leg, one of %s"
                        % (vid, leg, ", ".join(VOCABULARY["comparison_leg"])))
            if (cls not in VOCABULARY["comparison_class"] and cls != "qualitative") or cls == "two-step-rounding":
                rep.err("S16", "value %r comparison_class %r: a REPRODUCED cell carries one of %s (or `qualitative`, the "
                               "leg's own name, which this tool admits)"
                        % (vid, cls, ", ".join(c for c in VOCABULARY["comparison_class"] if c != "two-step-rounding")))
            if leg == "port-mc-3se":
                se_ok, why = port_se_for_leg(v)
                if se_ok is None:
                    rep.err("S16", "value %r comparison_leg port-mc-3se refused: %s (the leg needs the port's own "
                                   "resampling error: a number above zero with a port-own reproduced_se_method)"
                            % (vid, why))
            if leg == "recorded-status" and cls != "recorded-status":
                rep.err("S16", "value %r comparison_leg recorded-status with comparison_class %r: the class is "
                               "recorded-status (the reading is the one of the article's own verification run)" % (vid, cls))
            if leg == "prose-approx" and cls != "prose-approx":
                rep.err("S16", "value %r comparison_leg prose-approx with comparison_class %r: the class is "
                               "prose-approx (the approximate statement the leg reads)" % (vid, cls))
            if leg == "bound" and cls != "bound":
                rep.err("S16", "value %r comparison_leg bound with comparison_class %r: the class is bound "
                               "(a printed bound)" % (vid, cls))
            if cls.startswith("flag:") or cls.startswith("reason:"):
                if v["printed_parsed"] or not is_empty(pd):
                    rep.err("S16", "value %r comparison_class %s: printed_parsed and printed_decimals are empty for a "
                                   "flagged print" % (vid, cls))
            elif leg in ("half-unit", "printed-truncation", "prose-approx", "relative-0.1pct", "port-mc-3se"):
                if not v["printed_parsed"]:
                    rep.err("S16", "value %r printed_parsed is empty on the %s leg: the number the comparison read "
                                   "from the printed token (signed)" % (vid, leg))
                elif parse_published(v["printed_parsed"]) is None:
                    rep.err("S16", "value %r printed_parsed %r on the %s leg is not a number" % (vid, v["printed_parsed"], leg))
                elif cls in ("plain", "en-dash", "en-dash-minus", "jpe-sign-glyph", "printconv:truncation",
                             "percent-as-fraction", "unit-word-stripped", "prose-approx"):
                    # the legs read printed_parsed (leg_holds), so the recorded reading is checked here against
                    # this tool's reading of the print, on the classes that are a reading of the print (the
                    # README's `printed` row; `plain` is the printed number as written): the number among the
                    # print's readings, and printed_decimals the decimals of that token. Never checked where the
                    # reading is the recorded one (flag:*, reason:*, recorded-status) or the comparison's own
                    # (token-reading, bound, qualitative)
                    rd = print_readings(v["printed"], cls)
                    pv = parse_published(v["printed_parsed"])[0]
                    if rd and all(abs(val - pv) > 1e-12 * max(1.0, abs(val)) for val, _d, _s in rd):
                        rep.err("S16", "value %r printed_parsed %r is not the number this tool reads from the print %r "
                                       "under comparison_class %s (%s)"
                                % (vid, v["printed_parsed"], v["printed"], cls,
                                   ", ".join(fmt_num(val) for val, _d, _s in rd)))
                    elif rd and isinstance(pd, int) and not isinstance(pd, bool) and pd not in [dd for _v, dd, _s in rd]:
                        rep.err("S16", "value %r printed_decimals %r is not the number of decimals the printed token %r "
                                       "carries (%s): the half-unit is read at the token's own decimals"
                                % (vid, pd, v["printed"], ", ".join(str(dd) for _v, dd, _s in rd)))
                if is_empty(pd):
                    rep.err("S16", "value %r printed_decimals is empty on the %s leg: the number of decimals the printed "
                                   "token carries" % (vid, leg))
            elif leg == "bound":
                recorded_bound = read_bound(v["printed_parsed"])
                if recorded_bound is None and read_bound(v["printed"]) is None:
                    # neither text states a bound this tool reads: the leg has nothing to check against, and the
                    # cell is refused by name rather than passed as unchecked
                    rep.err("S16", "value %r printed_parsed %r on the bound leg: the operator and the limit as read "
                                   "(for example `<20.0`, `>=0.5`); the print %r states no bound this tool's reader reads "
                                   "either (no bound of its grammar read whole: read_bound), so the leg cannot be checked: "
                                   "record the bound as read, or name another leg" % (vid, v["printed_parsed"], v["printed"]))
                elif recorded_bound is None:
                    rep.err("S16", "value %r printed_parsed %r on the bound leg: the operator and the limit as read "
                                   "(for example `<20.0`, `>=0.5`)" % (vid, v["printed_parsed"]))
                else:
                    # the bound leg reads printed_parsed (leg_holds), so the recorded bound is checked here
                    # against this tool's reading of the print, as the numeric legs' printed_parsed is: the
                    # operator and the limit (its sign through the README's minus glyphs) must be the print's;
                    # the sign is compared exactly, the magnitude within 1e-12 relative to the print's limit,
                    # and an exact zero limit exactly (same_bound_limit)
                    printed_bound = read_bound(v["printed"])
                    if printed_bound is not None and (
                            printed_bound[0] != recorded_bound[0]
                            or not same_bound_limit(printed_bound[1], recorded_bound[1])):
                        rep.err("S16", "value %r printed_parsed %r is not the bound this tool reads from the print %r "
                                       "(%s%s): the operator and the limit as read, the sign included"
                                % (vid, v["printed_parsed"], v["printed"], printed_bound[0], fmt_num(printed_bound[1])))
            elif leg == "qualitative":
                if v["printed_parsed"].strip() and read_qualitative(v["printed_parsed"]) is None:
                    rep.err("S16", "value %r printed_parsed %r on the qualitative leg is not a statement token this "
                                   "tool can check: a sign word (%s) or a p-value level (`p<0.05`, `p<=0.01`, `p<5%%`); "
                                   "empty where the reading stands as the article's own run recorded it"
                            % (vid, v["printed_parsed"], ", ".join(sorted(_QUAL_SIGN))))
        else:
            for f, val in (("comparison_leg", leg), ("printed_parsed", v["printed_parsed"])):
                if val:
                    rep.err("S16", "value %r %s %r on a %s cell: empty on every cell but REPRODUCED" % (vid, f, val, status))
            if not is_empty(pd):
                rep.err("S16", "value %r printed_decimals on a %s cell: empty on every cell but REPRODUCED" % (vid, status))
            if cls:
                if head == "DIFFERS":
                    # the Database ledgers keep the token's reading on a DIFFERS cell; admitted when it is a class
                    # of the README (two-step-rounding only beside the ROUNDING reason)
                    if cls not in VOCABULARY["comparison_class"] and cls != "qualitative":
                        rep.err("S16", "value %r comparison_class %r is not a class of the README" % (vid, cls))
                    elif cls == "two-step-rounding" and v["vs_print_reason"] != "ROUNDING":
                        two_step_other.append("%s (%s)" % (vid, v["vs_print_reason"]))
                else:
                    rep.err("S16", "value %r comparison_class %r on a %s cell: empty on every cell but REPRODUCED and "
                                   "DIFFERS" % (vid, cls, status))
        # vs_print_reason: DIFFERS cells only, exactly one token
        vpr = v["vs_print_reason"]
        if head == "DIFFERS":
            if not vs_print_reason_ok(vpr):
                rep.err("S16", "value %r vs_print_reason %r: a DIFFERS cell carries exactly one token of %s, NO-AUTHOR-CODE, "
                               "or a runnability label (%s)"
                        % (vid, vpr, ", ".join(VOCABULARY["reason_tokens"]), ", ".join(VOCABULARY["runnability_labels"])))
            if vpr == "DEPOSIT-DOES-NOT-REPRODUCE-PRINT" and v["engine_value_source"] not in VOCABULARY["engine_value_source"]:
                rep.err("S16", "value %r vs_print_reason DEPOSIT-DOES-NOT-REPRODUCE-PRINT needs its evidence named in "
                               "engine_value_source (engine-run, shipped-output or other-party-run; never an inference)" % vid)
        elif vpr:
            rep.err("S16", "value %r vs_print_reason %r on a %s cell: empty on every status but DIFFERS" % (vid, vpr, status))
        # engine columns
        ev, pver = v["engine_value"], v["port_vs_engine_reason"]
        if v["engine_value_source"] == "none":
            v["engine_value_source"] = ""        # `none` for no source reads as empty
        if v["engine_value_source"] and v["engine_value_source"] not in VOCABULARY["engine_value_source"]:
            rep.err("S16", "value %r engine_value_source %r: engine-run, shipped-output or other-party-run (or empty)" % (vid, v["engine_value_source"]))
        if not is_empty(ev) and not v["engine"].strip():
            rep.err("S16", "value %r engine_value %s with no `engine` (product and version of the original software run)"
                    % (vid, fmt_num(ev)))
        rel = v["engine_release"].strip()
        if rel:
            # the README's `engine_release` row: `<software> <version>`
            # (`Stata 17.0`, `MATLAB R2021a`, `Octave 8.4`, `R 4.3.1`), beside `engine`; empty
            # when the run names no version. Checked as a form: a software word, then a version
            # token that carries a digit; and an `engine` to stand beside
            if not ENGINE_RELEASE_RE.match(rel):
                rep.err("S16", "value %r engine_release %r is not of the README's form `<software> <version>` (a "
                               "software name, then a version token with a digit: `Stata 17.0`, `MATLAB R2021a`); "
                               "empty when the run names no version" % (vid, v["engine_release"]))
            if not v["engine"].strip():
                rep.err("S16", "value %r engine_release %r with no `engine`: the release stands beside the product "
                               "and version of the original software run" % (vid, v["engine_release"]))
        if pver:
            if not (pver in VOCABULARY["reason_tokens"] or pver in VOCABULARY["port_vs_engine_reason_extra"]):
                rep.err("S16", "value %r port_vs_engine_reason %r: one token of %s, ENGINE-NOT-COMPUTABLE or UNDETERMINED"
                        % (vid, pver, ", ".join(VOCABULARY["reason_tokens"])))
            if pver == "UNDETERMINED" and head != "IN-PROGRESS":
                rep.err("S16", "value %r port_vs_engine_reason UNDETERMINED on a %s cell: the value then reads IN-PROGRESS"
                        % (vid, status))
            if pver == "ENGINE-NOT-COMPUTABLE" and not is_empty(ev):
                rep.err("S16", "value %r port_vs_engine_reason ENGINE-NOT-COMPUTABLE beside an engine_value: the token "
                               "says no engine run can exist" % vid)
            if pver in VOCABULARY["reason_tokens"] and is_empty(ev):
                rep.err("S16", "value %r port_vs_engine_reason %s with no engine_value to compare against" % (vid, pver))
        if head == "IN-PROGRESS":
            for f in ("engine", "engine_release", "engine_se"):
                if not is_empty(v[f]):
                    rep.err("S16", "value %r %s on an IN-PROGRESS cell: the engine fields are withheld until "
                                   "verification completes" % (vid, f))
            if not is_empty(ev):
                rep.err("S16", "value %r engine_value on an IN-PROGRESS cell: withheld until verification completes" % vid)
            if pver and pver != "UNDETERMINED":
                rep.err("S16", "value %r port_vs_engine_reason %r on an IN-PROGRESS cell: empty or UNDETERMINED" % (vid, pver))
        if has_port_value and is_num(ev) and is_num(r) and not pver:
            # the engine value against the port value under the half-unit leg at the printed
            # decimals (or the relative leg where no decimals are stated) and, where `engine_se`
            # is a number, within three times that error of the original software's own
            # (the README's `port_vs_engine_reason` row): a departure owes a reason
            d = pd if (isinstance(pd, int) and not isinstance(pd, bool)) else _decimals_of(ev)
            agrees = ((rounds_to(r, ev, d) is True) or (abs(r - ev) <= 0.001 * abs(ev) if ev else r == 0)
                      or (is_num(v["engine_se"]) and within_three_se(r, ev, v["engine_se"])))
            if not agrees:
                rep.err("S16", "value %r engine_value %s fails the comparison rule against reproduced %s with no "
                               "port_vs_engine_reason: the token is required whenever the engine value meets no leg"
                        % (vid, fmt_num(ev), fmt_num(r)))
        # (the two-step-rounding class beside another reason: collected, one warning per ledger below)
        # S11: the range form of `reproduced` is allowed only under true mathematical
        # indeterminacy (the README's `reproduced` row); the tool admits it on a cell that carries
        # a port value and names the row on an info line (the indeterminacy is the findings
        # card's statement; the ledger has no field for it)
        if is_range(r) and se_method_port_own(sem):
            rep.err("S11", "value %r reproduced is a range [%s, %s] beside the port-own resampling method %r: an "
                           "envelope over seeds, draws or bootstrap replicates is not a mathematical indeterminacy; "
                           "the README books the scalar in `reproduced` with the port's own error in `reproduced_se` "
                           "(reproduced_se_method %s, reproduced_se_n the number of seeds)"
                    % (vid, fmt_num(r["min"]), fmt_num(r["max"]), sem, sem))
        elif is_range(r):
            rep.note("S11", "value %r reproduced is a range [%s, %s]: admitted under the README's indeterminacy "
                            "clause (true mathematical indeterminacy, stated in findings.md)"
                     % (vid, fmt_num(r["min"]), fmt_num(r["max"])))

    # S5/S6/S7/S10 appearances
    dangling_apps = [a["appearance_id"] for a in apps if a["value_id"] not in vmap]
    if dangling_apps:
        rep.err("S5", "%d appearance%s reference%s a value the ledger does not carry: %s"
                % (len(dangling_apps), "" if len(dangling_apps) == 1 else "s", "s" if len(dangling_apps) == 1 else "",
                   first_ids(dangling_apps)))
    loc_seen = {}
    for a in apps:
        if a["doc"] not in DOCS:
            rep.err("S7", "appearance %r doc %r" % (a["appearance_id"], a["doc"]))
        if a["section"] not in SECTIONS:
            rep.err("S7", "appearance %r section %r" % (a["appearance_id"], a["section"]))
        if a["doc"] == "appendix" and a["section"] != "appendix":
            rep.err("S7", "appearance %r: doc=appendix requires section=appendix"
                    % a["appearance_id"])
        if not isinstance(a["seq"], int) or isinstance(a["seq"], bool) or a["seq"] < 1:
            rep.err("S8", "appearance %r seq must be a positive integer"
                    % a["appearance_id"])
        expect = "%s_%s_p%s_%s" % (a["doc"], a["section"], a["page"], a["seq"])
        if a["appearance_id"] != expect:
            rep.err("S6", "appearance_id %r != rebuilt %r" % (a["appearance_id"], expect))
        loc = a.get("location")
        if not isinstance(loc, str) or not LOCATION_RE.match(loc):
            rep.err("S27", "appearance %r location %r is not of the form t<n>_r<r>_c<c>[_<k>], f<n>_<k>, eq<n>_<k> or txt_p<page>_l<line>_n<k>"
                    % (a["appearance_id"], loc))
        else:
            loc_seen.setdefault((a["doc"], loc), []).append(a["appearance_id"])
        for f in ("element", "detail", "published"):
            if not isinstance(a[f], str) or not a[f].strip():
                rep.err("S10", "appearance %r %s empty" % (a["appearance_id"], f))
        inf = a["inferential"]
        if not isinstance(inf, list):
            rep.err("S10", "appearance %r inferential must be an array"
                    % a["appearance_id"])
        else:
            for j, st in enumerate(inf):
                if (not isinstance(st, dict) or set(st.keys()) != {"stat", "printed"}
                        or not all(isinstance(st[k], str) and st[k].strip()
                                   for k in ("stat", "printed"))):
                    rep.err("S10", "appearance %r inferential[%d] must be "
                            "{stat, printed} non-empty strings" % (a["appearance_id"], j))

    # S27 one printed spot, one appearance: two appearances at the same (doc, location) are one cell entered twice
    for (doc, loc), aids in loc_seen.items():
        if len(aids) > 1:
            rep.err("S27", "appearances %s share location %r in doc %r (one printed cell entered more than once)"
                    % (", ".join(repr(x) for x in aids), loc, doc))
    # S28 values stored in the order they first appear in the paper (values with no appearance last)
    first_app = {}
    for a in apps:
        k = appearance_order(a)
        if a["value_id"] not in first_app or k < first_app[a["value_id"]]:
            first_app[a["value_id"]] = k
    vkeys = [first_app.get(v["value_id"], (100,)) for v in values]
    if vkeys != sorted(vkeys):
        rep.err("S28", "values array not stored in the order of each value's first appearance in the paper")

    # S8 ordering totality + rank + stored order
    seen_pos = {}
    for a in apps:
        pos = (a["doc"], a["section"], str(a["page"]), a["seq"])
        if pos in seen_pos:
            rep.err("S8", "appearances %r and %r share position (doc,section,page,seq)"
                    % (seen_pos[pos], a["appearance_id"]))
        seen_pos[pos] = a["appearance_id"]
    bypage = {}
    for a in apps:
        bypage.setdefault((a["doc"], str(a["page"])), []).append(a["seq"])
    gapped = []
    for (doc, page), seqs in bypage.items():
        if sorted(seqs) != list(range(1, len(seqs) + 1)):
            gapped.append("%s p%s" % (doc, page))
    if gapped:
        # a ledger that holds part of a page's rows keeps the seq its rows carry: a warning naming the pages
        rep.warn("S8", "%d (doc, page) group%s whose seqs are not a contiguous 1..n rank (a ledger that holds part of a "
                       "page's rows keeps the ranks its rows carry): %s" % (len(gapped), "" if len(gapped) == 1 else "s", first_ids(gapped)))
    order = [appearance_order(a) for a in apps]
    if order != sorted(order):
        rep.err("S8", "appearances array not stored in (doc, section, page, seq) order")

    # S9 section vs page monotone within doc (warning): one pass over the page-sorted rows with the
    # running maximum section of the EARLIER pages (the same first-offender reading as a pairwise
    # scan, without its quadratic cost)
    for doc in DOCS:
        rows = [a for a in apps if a["doc"] == doc and a["section"] in SECTIONS]
        rows.sort(key=lambda a: page_key(a["page"]))
        keys = [page_key(a["page"]) for a in rows]
        run_max, j, n = None, 0, len(rows)
        while j < n:
            k = j
            while k < n and keys[k] == keys[j]:
                k += 1                                 # rows[j:k]: one page
            hit = None
            for a in rows[j:k]:
                if run_max is not None and SECTIONS.index(a["section"]) < run_max:
                    hit = a
                    break
            if hit is not None:
                rep.warn("S9", "appearance %r section %r behind a later section on an "
                         "earlier page" % (hit["appearance_id"], hit["section"]))
                break
            page_max = max(SECTIONS.index(a["section"]) for a in rows[j:k])
            run_max = page_max if run_max is None else max(run_max, page_max)
            j = k

    if two_step_other:
        rep.warn("S16", "%d DIFFERS cell%s carr%s comparison_class two-step-rounding beside a reason other than ROUNDING "
                        "(the README pairs the class with ROUNDING; the reading is kept as recorded): %s"
                 % (len(two_step_other), "" if len(two_step_other) == 1 else "s", "ies" if len(two_step_other) == 1 else "y",
                    first_ids(two_step_other)))
    gen_hint = _chain_function(case_dir)
    # S12 the status against the print: `printed` is the first appearance's `published`
    # (the README's `printed` row); a REPRODUCED cell's named leg holds against it
    # (leg_holds, the chain function's reading where it ships beside this validator, this
    # copy's twin otherwise); a DIFFERS cell meets no leg (differs_consistent: every leg
    # readable from the row is held against the port value -- half-unit, printed-truncation,
    # port-mc-3se, relative-0.1pct, prose-approx, bound, qualitative -- and a ROUNDING cell
    # classed two-step-rounding reaches the print through a two-step rounding; where no leg
    # can be read the cell stands on an info line). A NONRUNNABLE, NOT-REPRODUCIBLE or
    # IN-PROGRESS cell compares nothing.
    apps_by_value = {}
    for a in apps:
        apps_by_value.setdefault(a["value_id"], []).append(a)
    _leg_holds = getattr(gen_hint, "leg_holds", None) or leg_holds
    _differs_consistent = getattr(gen_hint, "differs_consistent", None) or differs_consistent
    for v in values:
        vid = v["value_id"]
        rows_v = apps_by_value.get(vid, [])
        if rows_v:
            first = min(rows_v, key=appearance_order)
            if not v["printed"]:
                rep.warn("S12", "value %r printed is empty: the README's `printed` row is the value as printed at its "
                                "first appearance (%s: %r)" % (vid, first["appearance_id"], first["published"]))
            elif print_glyph_normal(v["printed"]) != print_glyph_normal(first["published"]):
                rep.err("S12", "value %r printed %r is not the published string of its first appearance %s (%r): "
                               "the README's `printed` row is the value as printed at its first appearance, with the "
                               "sign and decimal point as read where the page's text layer renders a glyph differently "
                               "(a minus sign rendered as another character, a dropped leading zero: the one normalisation admitted)"
                        % (vid, v["printed"], first["appearance_id"], first["published"]))
        head = status_head(v["status"])
        if head == "REPRODUCED" and v["reproduced"] is not None:
            ok, detail = _leg_holds(v)
            if ok is False and v["comparison_leg"] == "recorded-status":
                rep.err("S12", "value %r reads REPRODUCED on the recorded-status leg against the print %r but %s"
                        % (vid, v["printed"], detail))
            elif ok is False:
                rep.err("S12", "value %r reads REPRODUCED on the %s leg, which does not hold against the print %r "
                               "(%s): the cell is DIFFERS with a vs_print_reason, or another leg is named"
                        % (vid, v["comparison_leg"], v["printed"], detail))
            elif ok is None:
                rep.note("S12", "value %r REPRODUCED on the %s leg: not checked against the print (%s)"
                         % (vid, v["comparison_leg"], detail))
        elif head == "DIFFERS" and v["reproduced"] is not None:
            ok, detail = _differs_consistent(v)
            if ok is False:
                rep.err("S12", "value %r reads DIFFERS (%s) against the print %r but %s"
                        % (vid, v["vs_print_reason"], v["printed"], detail))
            elif ok is None:
                rep.note("S12", "value %r DIFFERS (%s): no leg of the comparison rule could be read against the print %r "
                                "(%s); the cell stands as recorded" % (vid, v["vs_print_reason"], v["printed"], detail))

    # S23 every values row has at least one appearance (the reverse of S5): a
    # values row is a value stated in the article or its appendix (the `values`
    # table of the README) and the appearances table is where it is stated; a row no appearance
    # points at is an orphan -- the port's own output, a pseudo-value, an enumeration
    # gap. A warning while S23_ORPHAN_WARN_ONLY stands, an error when the flag is False.
    s23 = rep.warn if S23_ORPHAN_WARN_ONLY else rep.err
    appeared = {a["value_id"] for a in apps}
    orphans = [v["value_id"] for v in values if v["value_id"] not in appeared]
    if orphans:
        s23("S23", "%d values row%s no appearance: %s; every values row is a value stated "
            "in the article or its appendix and the appearances table is where it is "
            "stated; a row no appearance points at is an orphan (the port's own output, a "
            "pseudo-value, an enumeration gap) -- %s"
            % (len(orphans), " has" if len(orphans) == 1 else "s have",
               first_ids(orphans), S23_ORPHAN_WHY))

    # S24 year-range tails booked as printed values: an appearance whose published is
    # the tail of a year range printed in its own detail ("–90" beside "1980–90") is a
    # ledger defect -- the second half of a date range read as a number by the digit
    # attach. The validator names it; such rows are defects to delete (with the values
    # rows they leave with no appearance, which S23 then names); the chain function
    # reads the row as any other appearance. A warning while
    # S24_YEAR_TAIL_WARN_ONLY is True, an error when it is False.
    s24 = rep.warn if S24_YEAR_TAIL_WARN_ONLY else rep.err
    tails = [a["appearance_id"] for a in apps if year_range_tail(a)]
    if tails:
        s24("S24", "%d appearance%s the tail of a year range printed in %s own detail: %s; "
            "such a string is not a printed value (the second half of a date range read as "
            "a number) -- a ledger defect to delete, read by the "
            "chain function as any other appearance -- %s"
            % (len(tails), " is" if len(tails) == 1 else "s are",
               "its" if len(tails) == 1 else "their", first_ids(tails), S24_YEAR_TAIL_WHY))

    # S25 an audit description of a figure element is not a printed claim: a `published`
    # string carrying a figure-reading token (audit_description, the chain function's twin) names
    # how the audit read the figure, not what the article prints (the README's `published` row: the
    # value exactly as printed, or the printed claim in words), whether or not it also states a
    # number; such a value is never an exercise champion and never fills a largest_* companion.
    # ONE line per case (the count, the tokens, the first ids), as S23 / S24; a warning while
    # S25_AUDIT_PROSE_WARN_ONLY stands.
    s25 = rep.warn if S25_AUDIT_PROSE_WARN_ONLY else rep.err
    audits = [(a["appearance_id"], audit_description(a["published"])) for a in apps
              if audit_description(a["published"]) is not None]
    if audits:
        tokens = {}
        for _, tok in audits:
            tokens[tok.lower()] = tokens.get(tok.lower(), 0) + 1
        s25("S25", "%d appearance%s audit description%s of a figure element (%s): %s; such a string names "
            "how the audit read the figure, not what the article prints (the README's `published` row: the "
            "value exactly as printed or, for a finding not printed as a number, the printed claim in "
            "words), whether or not it also states a number -- it is never an exercise champion's print and "
            "never fills a largest_* companion (the chain function's audit_description); transcribe the "
            "printed string, state the claim as the article words it, or drop the row -- %s"
            % (len(audits), " is an" if len(audits) == 1 else "s are", "" if len(audits) == 1 else "s",
               ", ".join("%s %d" % kv for kv in sorted(tokens.items())), first_ids([i for i, _ in audits]),
               S25_AUDIT_PROSE_WHY))

    # S13/S14 alternatives
    empty_variants, unprefixed = [], []
    dangling_alts = [al["alternative_id"] for al in alts if al["value_id"] not in vmap]
    if dangling_alts:
        rep.err("S5", "%d alternative%s reference%s a value the ledger does not carry: %s"
                % (len(dangling_alts), "" if len(dangling_alts) == 1 else "s", "s" if len(dangling_alts) == 1 else "",
                   first_ids(dangling_alts)))
    # the sibling working file ledger/alternatives_unanchored.json is where WORKFLOW.md 7.0 puts a
    # secondary-analysis row whose base value has no row in `values`: a `notice` and `rows`, each row
    # the alternatives fields plus base_value_id and why_unanchored, the file present only where such
    # rows exist.
    # Those rows are outside the `alternatives` table and never dangling here. The file is named and
    # parsed as JSON; nothing in it is checked
    unanchored_path = os.path.join(case_dir, "ledger", "alternatives_unanchored.json")
    if os.path.isfile(unanchored_path):
        try:
            with open(unanchored_path, encoding="utf-8") as f:
                unanchored = json.load(f)
        except Exception as e:
            rep.warn("S5", "ledger/alternatives_unanchored.json is present but not JSON (%s): the sibling of "
                           "alternatives for rows whose base value has no row in values" % e)
        else:
            n_rows = len(unanchored.get("rows")) if isinstance(unanchored, dict) and isinstance(unanchored.get("rows"), list) else None
            rep.note("S5", "ledger/alternatives_unanchored.json is present (%s): the sibling of alternatives "
                           "for rows whose base value has no row in values; its rows are outside the alternatives table "
                           "and are not checked here"
                     % ("%d row%s" % (n_rows, "" if n_rows == 1 else "s") if n_rows is not None else "no `rows` array"))
    for al in alts:
        if al["exercise"] not in EXERCISES:
            rep.err("S13", "alternative %r exercise %r not in %s"
                    % (al["alternative_id"], al["exercise"], EXERCISES))
        if not isinstance(al["variant"], str) or not al["variant"].strip():
            empty_variants.append(al["alternative_id"])
            al["variant"] = "" if not isinstance(al["variant"], str) else al["variant"]
        if al["exercise"] == "dropobs":
            var = al["variant"] if isinstance(al["variant"], str) else ""
            if not (var.startswith("refit:") or var.startswith("approx:")):
                # WORKFLOW 5b step 3 mandates the prefix for this workflow's
                # operators; the ledger has no such field, so a prefix-free
                # ledger is read as exact refits (the reading of the README's ledger layout),
                # with one warning per ledger.
                unprefixed.append(al["alternative_id"])
                al["variant"] = "refit: " + var
        if not (al["value"] is None or is_num(al["value"])):
            rep.err("S13", "alternative %r value must be number|null"
                    % al["alternative_id"])
        if al["exercise"] == "reimplementation" and al["value_id"] in vmap:
            r = vmap[al["value_id"]]["reproduced"]
            tolr = vmap[al["value_id"]].get("tolerance")
            if tolr is None and is_num(r):
                # no tolerance on the value row: agreement to 12 significant
                # digits (relative difference at most 1e-12), never below one ULP
                tolr = max(math.ulp(float(r)), 1e-12 * abs(float(r)))
            # identical by rule: within the value row's prespecified
            # tolerance; tolerance 0 claims bit-equality
            ok = (is_num(r) and is_num(al["value"]) and is_num(tolr)
                  and abs(al["value"] - r) <= tolr)
            if not ok:
                rep.err("S13", "alternative %r (reimplementation) value must "
                        "agree with reproduced within the value row's "
                        "prespecified tolerance" % al["alternative_id"])
        s = al["seconds"]
        covar = [("baseline_seconds", al["baseline_seconds"]), ("machine", al.get("machine")),
                 ("runs", al["runs"]), ("statistic", al["statistic"])]
        if s is None:
            for name, x in covar:
                if x is not None:
                    rep.err("S14", "alternative %r %s must be null wherever seconds is"
                            % (al["alternative_id"], name))
        else:
            if not (is_num(s) and s > 0):
                rep.err("S14", "alternative %r seconds must be a positive number"
                        % al["alternative_id"])
            for name, x in covar:
                if x is None and name not in ALTERNATIVE_OPTIONAL_FIELDS:
                    rep.err("S14", "alternative %r %s required when seconds is set"
                            % (al["alternative_id"], name))
            if al["baseline_seconds"] is not None and not (is_num(al["baseline_seconds"])
                                                           and al["baseline_seconds"] > 0):
                rep.err("S14", "alternative %r baseline_seconds must be positive"
                        % al["alternative_id"])
            if al["machine"] is not None and not (isinstance(al["machine"], str)
                                                  and al["machine"].strip()):
                rep.err("S14", "alternative %r machine must be a non-empty string"
                        % al["alternative_id"])
            if al["runs"] is not None and (not isinstance(al["runs"], int)
                                           or isinstance(al["runs"], bool)
                                           or al["runs"] < 1):
                rep.err("S14", "alternative %r runs must be a positive integer"
                        % al["alternative_id"])
            if al["statistic"] not in (None, "single", "median"):
                rep.err("S14", "alternative %r statistic must be single|median"
                        % al["alternative_id"])
            elif al["statistic"] == "single" and al["runs"] not in (None, 1):
                rep.warn("S14", "alternative %r statistic=single with runs=%s"
                         % (al["alternative_id"], al["runs"]))

    if empty_variants:
        rep.warn("S13", "%d alternatives row%s carr%s an empty variant (the README's `variant`: what was tried): %s"
                 % (len(empty_variants), "" if len(empty_variants) == 1 else "s", "ies" if len(empty_variants) == 1 else "y",
                    first_ids(empty_variants)))
    if unprefixed:
        rep.warn("S13", "%d dropobs row%s carr%s no refit:/approx: prefix (WORKFLOW 5b step 3); read as exact refits: %s"
                 % (len(unprefixed), "" if len(unprefixed) == 1 else "s", "ies" if len(unprefixed) == 1 else "y",
                    first_ids(unprefixed)))

    # S15 infra strings
    def scan(obj, where):
        if isinstance(obj, str):
            m = INFRA_RE.search(obj)
            if m:
                rep.err("S15", "internal-infrastructure string %r in %s"
                        % (m.group(0), where))
        elif isinstance(obj, dict):
            for k, x in obj.items():
                scan(x, where + "." + str(k))
        elif isinstance(obj, list):
            for i, x in enumerate(obj):
                scan(x, "%s[%d]" % (where, i))
    scan(ledger, "ledger")

    # ---- C checks vs database.md
    db = load_database_md(case_dir, rep)
    if db:
        gen = _chain_function(case_dir)
        # C1 membership is the chain function's (one oracle; S21 reads the same rows
        # through derive()): the chain function's null_row_class() -- a row with no port
        # value whose status is NONRUNNABLE:<label> with a package-fact label, declared
        # runnable; a project-limit row and a documented restriction are no members
        def c1_member(v):
            if v["reproduced"] is not None or str(v.get("declares_runnable", "")).lower() == "no":
                return False      # a documented restriction does not count (WORKFLOW.md 7.2)
            if gen is not None and getattr(gen, "null_row_class", None) is not None:
                return gen.null_row_class(v)[0] == "nonrunnable"
            return null_row_class(v)[0] == "nonrunnable"

        def c1_project_limit(v):
            """A row with no port value under a limit of this project: NONRUNNABLE under
            SOFTWARE-UNAVAILABLE:<name> or COMPUTE-TOO-HIGH, or NOT-REPRODUCIBLE under
            NEEDS-ORIGINAL-SOFTWARE; reported in findings.md, it never sets earliest_nonrunnable."""
            if v["reproduced"] is not None:
                return False
            if status_head(v.get("status")) == "NONRUNNABLE":
                return project_limit_label(status_label(v.get("status")))
            return (status_head(v.get("status")) == "NOT-REPRODUCIBLE"
                    and v.get("status_reason") == "NEEDS-ORIGINAL-SOFTWARE")
        # the anchors are the member value's appearances that STATE a number (the chain
        # function's states_a_number, read through _chain_states_a_number; WORKFLOW.md
        # 7.2: the three earliest_* selections run over numeric anchors only -- a caption
        # or a qualitative claim anchors nothing; a chain function without the reader is
        # read by this copy's twin)
        c_earliest(rep, db, "earliest_nonrunnable", values, apps_by_value, c1_member, "C1",
                   app_member=lambda v, a: c1_member(v) and _chain_states_a_number(gen, a))
        # a booked section grounded only by a project-limit row is refused: the row is a limit
        # of this project, not an undocumented omission from the package (WORKFLOW.md 7.2)
        booked_nr = db.get("earliest_nonrunnable", "")
        if booked_nr in SECTIONS:
            def _in_booked(pred):
                return [(v, a) for v in values for a in apps_by_value.get(v["value_id"], [])
                        if a.get("section") == booked_nr and pred(v) and _chain_states_a_number(gen, a)]
            if not _in_booked(c1_member):
                for v, a in _in_booked(c1_project_limit)[:1]:
                    rep.err("C1", "earliest_nonrunnable booked %r on a project-limit row alone (value %r, status %s, "
                            "appearance %r): a limit of this project never sets the anchor -- book the earliest "
                            "package-fact member (PACKAGE-DATA-ABSENT, PACKAGE-CODE-ABSENT on a value declared "
                            "runnable) or none, and report the row in findings.md"
                            % (booked_nr, v.get("value_id"), v.get("status"), a.get("appearance_id")))
        # C2 membership is the chain function's (one oracle; S21 reads the same rows
        # through derive()): a DIFFERS value, every appearance stating a number
        c_earliest(rep, db, "earliest_rundifference", values, apps_by_value,
                   lambda v: v["reproduced"] is not None and status_head(v["status"]) == "DIFFERS", "C2",
                   app_member=lambda v, a: _c2_disagrees(gen, v, a))
        # C6 earliest_logdifference (WORKFLOW.md 7.2 row `earliest_logdifference`): the C2 selection over the
        # `logged` column, read as the chain function reads it (one oracle);
        # without the chain function the validator's own reader applies. C6 takes no
        # anchor filter (vacuously: every print the log reader renders carries digits,
        # so every C6 member states a number)
        c_earliest(rep, db, "earliest_logdifference", values, apps_by_value, None, "C6",
                   app_member=lambda v, a: _c6_log_differs(gen, v, a))
        c_largest_change(rep, db, "largest_dropobs_change", "dropobs", vmap, alts,
                         "C3", variant_prefix="refit:", apps_by_value=apps_by_value, gen=gen)
        # C3 / C4 / C5 select over the rows that sit over a reproducing base, as the chain
        # function's largest_change / largest_gain do (a row over a value the audit did not
        # reproduce, or reproduced differently from its print, is a reconstruction's number,
        # not evidence); S13 refuses a timed row over a null base on its own
        c_gain(rep, db, "largest_reimplementation_gain", "reimplementation", alts, "C4",
               vmap=vmap, apps_by_value=apps_by_value, gen=gen)
        c_gain(rep, db, "largest_reformulation_gain", "reformulation", alts, "C4",
               vmap=vmap, apps_by_value=apps_by_value, gen=gen)
        c_baseline(rep, db, "largest_reimplementation_baseline", "reimplementation", alts, "C4",
                   vmap=vmap, apps_by_value=apps_by_value, gen=gen)
        c_baseline(rep, db, "largest_reformulation_baseline", "reformulation", alts, "C4",
                   vmap=vmap, apps_by_value=apps_by_value, gen=gen)
        c_largest_change(rep, db, "largest_multistart_change", "multistart", vmap, alts, "C5",
                         apps_by_value=apps_by_value, gen=gen)
        c_largest_change(rep, db, "largest_precision_change", "precision", vmap, alts, "C5",
                         apps_by_value=apps_by_value, gen=gen)
        for _prefix in ("earliest_rundifference", "largest_dropobs", "largest_multistart", "largest_precision"):
            c_print_contract(rep, db, _prefix, "C7", vmap, apps_by_value, gen=gen)
        # C8 the extension pairing (WORKFLOW.md 7.2 rows extension_found / extension_type)
        c_extension_pairing(rep, db, "C8")
        # S20-S22: the inference chain (class 1-3), through the chain function
        check_inference_chain(case_dir, db, rep)


def _chain_audit_description(gen, a):
    """True when the appearance's print is an audit description of a figure element under
    the chain function's reading (audit_description: a figure-reading token; the value it
    belongs to is never an exercise champion); a chain function without the reader is read
    by this copy's twin."""
    fn = getattr(gen, "audit_description", None) if gen is not None else None
    if fn is None:
        fn = audit_description
    return fn(a.get("published") if isinstance(a, dict) else None) is not None


def _chain_states_a_number(gen, a):
    """True when the appearance's print states a number under the chain function's
    reading (states_a_number: a print that states the value's own quantity in
    digits or in number words once a leading hedge or sign and a trailing unit, percent
    or marker are stripped; a qualitative claim, a caption or a sentence around an
    incidental count states none -- WORKFLOW.md 7.2, numeric anchors only); a chain
    function without the reader is read by this copy's twin, the same regexes."""
    fn = getattr(gen, "states_a_number", None) if gen is not None else None
    if fn is None:
        fn = states_a_number
    return bool(fn(a.get("published") if isinstance(a, dict) else None))


def _c2_disagrees(gen, v, a):
    """One appearance of a value, read as the chain function's derive() reads it for
    the earliest_rundifference CELL: a run-difference member iff the value's status is
    DIFFERS (the README: the port value meets no leg of the comparison rule and
    `vs_print_reason` records why) and the appearance STATES a number (the chain
    function's states_a_number; WORKFLOW.md 7.2): a DIFFERS value printed as a
    qualitative claim is a member of the 7.1 tally and anchors nothing, so it is no C2
    member. A REPRODUCED value is never a member, whatever its digits (the leg it
    names is S12's check). C2 and S21 therefore never disagree on the same card."""
    if v["reproduced"] is None:
        return False
    if not _chain_states_a_number(gen, a):
        return False
    rc = getattr(gen, "row_class", None) if gen is not None else None
    cls = rc(v) if rc is not None else row_class(v)
    return cls == "differs"


def _c6_log_differs(gen, v, a):
    """One appearance of a log-checkable value, read as the chain function's
    derive() reads it for earliest_logdifference (WORKFLOW.md 7.2): a
    member iff the row's logged string, parsed as one number, renders the print
    at its printed precision under none of the fixed family's renderings -- scale
    x1 / x100 / /100, either sign, rounding or truncation; mechanical, no status
    read (gen.log_renders_print) -- and the row is not a suspect (gen.log_suspect:
    the logged string is the row's own reproduced value, not a whole number, and
    no shipped artefact is named). No tolerance fence. A logged string or a print that is not one
    plain number compares nothing. Without the chain function the validator's
    own parse_published / rounds_to apply."""
    if str(v.get("log_checkable", "")).strip().lower() != "yes":
        return False
    logged = v.get("logged")
    if is_num(logged):
        logged = repr(logged)     # a JSON number (S16 refuses it) read as derive() reads it
    if not isinstance(logged, str) or not logged.strip():
        return False
    pub = a.get("published")
    if gen is not None:
        parse_log = getattr(gen, "parse_logged", None)
        lv = parse_log(logged) if parse_log is not None else (
            gen.parse_published(logged) or (None,))[0]
        pp = gen.parse_published(pub)
        if lv is None or pp is None:
            return False
        renders = getattr(gen, "log_renders_print", None)
        suspect = getattr(gen, "log_suspect", None)
        if renders is not None:
            if renders(lv, pp[0], pp[1]) is not None:     # the fixed family, mechanical
                return False
        else:   # no log_renders_print: rounding at printed precision
            ok = gen.rounds_to(lv, pp[0], pp[1])
            if ok is not False:
                return False
        if suspect is not None and suspect(v, lv, logged):
            return False
        return True
    pl, pp = parse_published(logged), parse_published(pub)
    if pl is None or pp is None:
        return False
    return rounds_to(pl[0], pp[0], pp[1]) is False


def c_earliest(rep, db, field, values, apps_by_value, member, code, app_member=None):
    """Membership per value (`member(v)`: every appearance of a member value
    counts) or, when `app_member(v, a)` is given, per appearance (only the
    appearances that disagree count -- the chain function's reading)."""
    booked = db.get(field, "")
    if booked == "":
        rep.note(code, "%s not booked in database.md" % field)
        return
    hits = []
    for v in values:
        for a in apps_by_value.get(v["value_id"], []):
            if app_member(v, a) if app_member is not None else member(v):
                hits.append((a, v))

    def verdict(hs):
        """-> (kind, message): kind 'ok' (consistent) or 'err' (the cell is not the
        ledger's derivation: WORKFLOW.md 7.2, a cell the ledger does not derive is `—`,
        never filled from findings.md)."""
        if not hs:
            if booked == "none":
                return "ok", "%s=none consistent (no class member in ledger)" % field
            return "err", ("%s booked %r but the ledger holds no class member: the ledger derives "
                           "none (a cell the ledger does not derive is never filled from findings.md)"
                           % (field, booked))
        earliest = min((a for a, _ in hs), key=appearance_order)
        derived = earliest["section"]
        if booked == "none":
            return "err", ("%s booked none but ledger holds class member at %r"
                           % (field, earliest["appearance_id"]))
        if derived == booked:
            return "ok", "%s=%r CONSISTENT (earliest %r)" % (field, booked,
                                                             earliest["appearance_id"])
        if (derived in SECTIONS and booked in SECTIONS
                and SECTIONS.index(derived) < SECTIONS.index(booked)):
            return "err", ("%s booked %r but ledger shows earlier %r at %r"
                           % (field, booked, derived, earliest["appearance_id"]))
        return "err", ("%s booked %r but the ledger's earliest member is later, %r at %r: the cell "
                       "is the ledger's derivation, never filled from findings.md"
                       % (field, booked, derived, earliest["appearance_id"]))

    kind, msg = verdict(hits)
    if kind == "err":
        rep.err(code, msg)
    else:
        rep.note(code, msg)


def c_largest_change(rep, db, field, exercise, vmap, alts, code,
                     variant_prefix=None, apps_by_value=None, gen=None):
    """C3 / C5: the champion over the exercise's rows whose value is a PRINTED
    reproducing base (the chain function's printed_base through
    _chain_printed_base: a non-null reproduced value no printed appearance
    contradicts AND an appearance stating a number that is no audit description
    of a figure element -- WORKFLOW.md 7.2 rows `largest_<exercise>_change` /
    `_published_rounded` require a printed champion; the same predicate forces
    the `*_eligible` cells); a row over a null base, over a value whose
    reproduction differs from its print, or over a value the article nowhere
    states as a number is no candidate, as the chain function's largest_change
    reads it, so C3 / C5 and S21 never split on a champion."""
    booked = db.get(field, "")
    if booked == "":
        rep.note(code, "%s not booked in database.md" % field)
        return
    best = None
    for al in alts:
        if al["exercise"] != exercise or not is_num(al["value"]):
            continue
        if variant_prefix and not (al["variant"] or "").startswith(variant_prefix):
            continue
        if apps_by_value is not None and not _chain_printed_base(
                gen, vmap.get(al["value_id"]), apps_by_value.get(al["value_id"], [])):
            continue
        base = vmap.get(al["value_id"], {}).get("reproduced")
        if not is_num(base):
            continue
        # the chain function's rule (gen_database_md.largest_change; WORKFLOW.md 7.2): a zero
        # base that did not move is a change of 0, a zero base that moved is Inf -- the WORKFLOW.md 7.2
        # row read clause by clause (its zero-if-no-change clause covers an alternative equal to
        # its base, a zero base included: a parameter at its bound at both landings; its
        # Inf-if-the-full-is-zero clause is a zero base that moved). One oracle: C5 never
        # derives Inf where S21 derives 0.
        if base == 0:
            ratio = 0.0 if al["value"] == 0 else float("inf")
        else:
            ratio = abs(al["value"] - base) / abs(base)
        best = ratio if best is None else max(best, ratio)
    verdict_numeric(rep, code, field, booked, best)


def c_gain(rep, db, field, exercise, alts, code, vmap=None, apps_by_value=None, gen=None):
    """C4: the gain is max(1, max baseline_seconds / seconds) over the exercise's timed rows
    whose value is a reproducing base (the chain function's reproducing_base through `gen`:
    the eligibility rule -- eligibility needs an executable
    chain that produces the printed value, no improvement on a value the port does not produce
    or produces differently; a timed row over a null base or over a value whose reproduction
    differs from its print is no candidate, as the chain function's largest_gain reads it) --
    WORKFLOW.md 7.2 books One if no qualifying speedup was found, and a ratio below 1 is no speedup,
    so a booked value below 1 is an error; a gain above 1 with no timed row of its exercise has
    no basis in the runtime records (WORKFLOW.md 7.2) and is reported under
    C4_NO_RECORD_WARN_ONLY; the baseline is the selected row's runtime (c_baseline)."""
    booked = db.get(field, "")
    if booked == "":
        rep.note(code, "%s not booked in database.md" % field)
        return
    best, _best_row, n_rows, n_excluded = _c4_timed_best(exercise, alts, vmap, apps_by_value, gen)
    try:
        bval = float(booked.replace("Inf", "inf"))
    except (ValueError, AttributeError):
        bval = None
    if bval is not None and bval < 1.0 - 5e-3:         # the same band c_baseline reads One by
        rep.err(code, "%s booked %s below 1: WORKFLOW.md 7.2 books One if no qualifying speedup was found, "
                      "and a ratio below 1 is no speedup" % (field, booked))
        return
    if best is not None:
        best = max(1.0, best)                          # no qualifying speedup books One, never 0.97
    elif bval is not None and bval > 1:
        c4_flag = rep.warn if C4_NO_RECORD_WARN_ONLY else rep.err
        c4_flag(code, "%s=%s booked above 1 with %s (WORKFLOW.md 7.2: a selection over the phase-5c "
                      "runtime records) -- %s"
                % (field, booked, _c4_record(exercise, n_rows, n_excluded),
                   C4_NO_RECORD_WHY if C4_NO_RECORD_WARN_ONLY else "error"))
        return
    elif bval is not None:
        # One with no timed row over a reproducing base: the WORKFLOW.md 7.2 sentinel by absence
        # ("One if no qualifying speedup was found"), the chain function's own derivation
        rep.note(code, "%s=%s CONSISTENT (the WORKFLOW.md 7.2 sentinel: %s)"
                 % (field, booked, _c4_record(exercise, n_rows, n_excluded)))
        return
    verdict_numeric(rep, code, field, booked, best)


def _c4_timed_best(exercise, alts, vmap=None, apps_by_value=None, gen=None):
    """C4's selection over the runtime records: the timed rows of `exercise` whose value is a
    reproducing base (the chain function's reproducing_base through `gen`; without `vmap` /
    `apps_by_value` every row counts), the best baseline_seconds / seconds ratio and the FIRST
    row carrying it (the chain function's largest_gain keeps the first maximiser), an
    untimeable run (seconds 0) against a positive baseline read as Inf.
    Returns (best, best_row, n_rows, n_excluded); best is None where no timed row over a
    reproducing base exists."""
    best, best_row, n_rows, n_excluded = None, None, 0, 0
    for al in alts:
        if al["exercise"] != exercise:
            continue
        n_rows += 1
        if vmap is not None and apps_by_value is not None and not _chain_reproducing_base(
                gen, vmap.get(al["value_id"]), apps_by_value.get(al["value_id"], [])):
            if is_num(al["seconds"]) and is_num(al["baseline_seconds"]):
                n_excluded += 1
            continue
        if is_num(al["seconds"]) and is_num(al["baseline_seconds"]):
            if al["seconds"] > 0:
                g = al["baseline_seconds"] / al["seconds"]
            elif al["seconds"] == 0 and al["baseline_seconds"] > 0:
                g = float("inf")                       # an untimeable run against a positive baseline: Inf
            else:
                continue
            if best is None or g > best:
                best, best_row = g, al
    return best, best_row, n_rows, n_excluded


def _c4_record(exercise, n_rows, n_excluded):
    """The runtime record C4 found, in words: none, rows none timed, or the timed rows over no
    reproducing base."""
    return ("no runtime record of the %s exercise in the ledger" % exercise if n_rows == 0 else
            "%d %s row(s) in the ledger, none timed (seconds / baseline_seconds)" % (n_rows, exercise)
            if not n_excluded else
            "%d %s row(s) in the ledger, the %d timed one(s) over no reproducing base (a value with "
            "no reproduced number, or one whose reproduction differs from its print: no candidate)"
            % (n_rows, exercise, n_excluded))


def c_baseline(rep, db, field, exercise, alts, code, vmap=None, apps_by_value=None, gen=None):
    """C4: `largest_*_baseline` is the measured baseline runtime of the selected attempt --
    WORKFLOW.md 7.2 row `largest_{reimplementation, reformulation}_baseline` (the runtime of the baseline
    against which the gain is measured; the row books no runtime sentinel but "`—` where no
    timed attempt exists", the two gain rows the sentinel 1):
    the baseline_seconds of the timed row over a
    reproducing base with the best baseline_seconds / seconds ratio (_c4_timed_best, the row the
    chain function's largest_gain selects), whether or not that ratio is a qualifying speedup --
    at or below 1 the gain books One and the baseline the runtime -- and blank where the exercise
    has no timed row over a reproducing base (nothing was measured). A booked baseline that is
    not that row's baseline_seconds is an error, a booked One beside a timed row included; a
    booked One with no timed row is an error too, and any other
    runtime booked there has no runtime record (C4_NO_RECORD_WARN_ONLY, as the gain)."""
    booked = db.get(field, "")
    if booked == "":
        rep.note(code, "%s not booked in database.md" % field)
        return
    try:
        bval = float(booked.replace("Inf", "inf"))
    except (ValueError, AttributeError):
        rep.note(code, "%s booked %r not numeric -- skipped" % (field, booked))
        return
    sentinel = abs(bval - 1.0) < 5e-3                  # the band c_gain reads One by
    pin = (" -- the WORKFLOW.md 7.2 baseline row books no runtime sentinel, only the em dash "
           "where no timed attempt exists") if sentinel else ""
    best, row, n_rows, n_excluded = _c4_timed_best(exercise, alts, vmap, apps_by_value, gen)
    if best is None:
        record = _c4_record(exercise, n_rows, n_excluded)
        if sentinel:
            rep.err(code, "%s booked %s with no timed %s row over a reproducing base (%s): nothing was "
                          "measured and the chain function books blank%s"
                    % (field, booked, exercise, record, pin))
        else:
            c4_flag = rep.warn if C4_NO_RECORD_WARN_ONLY else rep.err
            c4_flag(code, "%s=%s booked with %s (WORKFLOW.md 7.2: a selection over the phase-5c runtime "
                          "records; the chain function books blank) -- %s"
                    % (field, booked, record, C4_NO_RECORD_WHY if C4_NO_RECORD_WARN_ONLY else "error"))
        return
    derived = row["baseline_seconds"]
    dec = len(booked.split(".")[1]) if "." in booked else 0
    tol = max(0.5 * 10 ** (-dec), 5e-3 * abs(bval))    # verdict_numeric's band: half the print unit or 0.5%
    if bval != float("inf") and abs(derived - bval) <= tol:
        rep.note(code, "%s CONSISTENT (booked %s, ledger %.6g: baseline_seconds of %s)"
                 % (field, booked, derived, row["alternative_id"]))
        return
    rep.err(code, "%s booked %s beside a timed %s row (%s, baseline_seconds %.6g): the baseline is "
                  "the selected attempt's measured baseline runtime%s"
            % (field, booked, exercise, row["alternative_id"], derived, pin))


def stochastic_champion(prefix, row):
    """The champion's stochastic / quadrature class -- the class that owes a tolerance fence when
    its row states none: the champion is a stochastic or quadrature value -- one whose reproduced
    baseline is a simulation, a bootstrap or a numerical integral -- when the exercise is
    `precision` (WORKFLOW.md 7.2 row precision_eligible: a reported value that depends on a numerical
    integral or simulation) or when the champion row itself says so: a `reproduced_se_method` of
    the port's own resampling family (se_method_port_own: mc-*, bootstrap*, *-over-seeds, ...).
    A dropobs or multistart champion with neither is deterministic. Returns the reason, or ''
    for a deterministic champion. (The caller passes a row whose reproduced value is a number;
    a range never reaches here.)"""
    if prefix == "largest_precision":
        return "the precision exercise, whose baseline is a simulation or a numerical integral"
    if not isinstance(row, dict):
        return ""
    if se_method_port_own(row.get("reproduced_se_method")):
        return "a reproduced_se_method of the port's own resampling family (%s)" % row.get("reproduced_se_method")
    return ""


def _chain_within_tolerance(gen, x, pub_val, tol):
    """The README's ledger layout fence (row `tolerance`): the chain function's within_tolerance -- the one
    C2 and the 7.1 Summary read through compare_appearances. No second implementation: C7
    reaches the fence only with a loaded chain function (without one it says so and the
    pair decides nothing)."""
    return bool(gen.within_tolerance(x, pub_val, tol))


def _c7_percent_mark(rounded):
    """The print's percent mark (the printed string, its significance marks and one
    enclosing pair of parentheses aside, ends in %) -- for a print NUM_RE admits, a %
    after the digits. The word "percent" is not read here: a print in words is refused
    by parse_published before C7 reads it, so that form never reaches here."""
    return bool(re.search(r"\d\s*%", rounded or ""))


def _c7_scale_reading(gen, fv, pub_val, dec, rounded):
    """The comparator's scale reading of a champion's full against its print, the last read tried
    BEFORE the fence and gated on the print's percent mark (the full at scale x1, and at
    x100 only when the printed string ends in a percent mark, each by rounding or
    truncation; never /100). Here: the
    print's own digits at scale x1 by truncation (rounding at x1 is the printed-decimals read
    that precedes this one), and under the percent mark (_c7_percent_mark) at x100 by
    rounding or truncation -- a proportion printed as a percent. A print without the mark is
    never scaled, no reading divides by 100, never a sign flip. -> the rendering's name, or
    None."""
    if gen.truncates_to(fv, pub_val, dec) is True:
        return "x1 truncation"
    if _c7_percent_mark(rounded):
        y = fv * 100.0
        if rounds_to(y, pub_val, dec) is True:
            return "x100 rounding"
        if gen.truncates_to(y, pub_val, dec) is True:
            return "x100 truncation"
    return None


def _c7_print_key(s):
    """A print as the champion match reads it: the minus glyph and whitespace normalised the
    way the arithmetic (parse_published) reads them -- a typographic minus is a hyphen, a
    blank is nothing -- and nothing else (a mark, a bracket, a percent sign is the print's
    own, transcribed verbatim into the card's `_published_rounded`)."""
    return re.sub(r"\s+", "", str(s if s is not None else "")).replace("\u2212", "-")


def c_print_contract(rep, db, prefix, code, vmap=None, apps_by_value=None, gen=None):
    """C7: a numeric `_published_full` prints as its `_published_rounded` at the printed digits.
    For `earliest_rundifference` WORKFLOW.md 7.2 defines the full as the value of the rounded at
    floating-point precision from the package's own artefacts, so it must print as the rounded
    (a warning while C7_PRINT_CONTRACT_WARN_ONLY is True). For `largest_*` the full is the
    value of the rounded `as computed by us` -- the comparator's read before the fence, then the
    tolerance fence (the README's `tolerance` row): the pair is read as the comparator reads a
    print -- at printed decimals, then under the leg the champion row names (the chain
    function's leg_holds, the row's comparison_class reading the card's print; a leg that does
    not reach the print says so on an info line), then under the scale reading
    (_c7_scale_reading: truncation at x1, and x100 by rounding or truncation only under the
    print's percent mark; never /100) -- and only a gap that survives that read meets the
    README's fence (its `tolerance` row, the chain function's within_tolerance): inside the
    champion row's stated tolerance consistent (an info line naming the fence), above it
    inconsistent (an error whatever the switch says; a tolerance of 0 is the bit-identity claim
    of the README's `tolerance` row); with no fence stated a stochastic or quadrature champion
    (stochastic_champion) owes one (a WARNING naming the row, 'tolerance owed') and a
    deterministic champion is the print contract's own class. The champion row is the values
    row whose reproduced value the full IS and whose own appearance carries the card's
    `_published_rounded` (matched as the arithmetic reads a print, _c7_print_key: the minus
    glyph, whitespace); several such rows are a tie the check refuses (a warning naming them by
    value_id, the pair decides nothing); none is the card's full and rounded not being one
    value's (the print contract's line). Without a loadable chain function the champion branch
    decides nothing and says so (the leg, the scale and the fence are the chain function's; S20
    names the oracle). A DIFFERS status carves nothing out: the pair is governed by the same
    read and the same fence. A tolerance stated as anything but a number >= 0 is S3's error
    and decides nothing here. A dash or a blank on either side decides nothing; a range decides
    nothing (C1/C2 read ranges)."""
    full, rounded = db.get(prefix + "_published_full", ""), db.get(prefix + "_published_rounded", "")
    if not full or not rounded or full.strip() in ("\u2014", "-", "\u2013") or rounded.strip() in ("\u2014", "-", "\u2013"):
        return
    pp = parse_published(rounded)
    fv = _chain_float(full)
    if pp is None or fv is None or fv in (float("inf"), float("-inf")):
        return
    pub_val, dec = pp
    if rounds_to(fv, pub_val, dec) is not False:
        return
    c7_flag = rep.warn if C7_PRINT_CONTRACT_WARN_ONLY else rep.err
    head = ("%s_published_full booked %s does not print as its _published_rounded %s at its printed place "
            "(dec=%d; prints %s)" % (prefix, full, rounded.strip(), dec, fixed(dec, fv)))
    if prefix != "earliest_rundifference" and vmap:
        rkey = _c7_print_key(rounded)
        # the champion row: its reproduced value IS the full and its OWN appearance carries the print
        # (matched as the arithmetic reads a print: the minus glyph and whitespace normalised)
        champion = [(vid, row) for vid, row in vmap.items()
                    if is_num(row.get("reproduced")) and float(row.get("reproduced")) == fv
                    and any(_c7_print_key(a.get("published")) == rkey for a in (apps_by_value or {}).get(vid, []))]
        if len(champion) > 1:
            rep.warn(code, "%s, and several values rows carry this full as their reproduced value and this print as "
                           "their own appearance (by value_id: %s): the champion is not one row's -- the pair decides "
                           "nothing until the ledger names one"
                     % (head, ", ".join(repr(v) for v in sorted(v for v, _ in champion))))
            return
        if not champion:
            c7_flag(code, "%s, and no values row carries both this full as its reproduced value and this print as "
                          "its own appearance: the card's full and rounded are not one value's -- WORKFLOW.md 7.2 defines "
                          "the full as the value of the rounded at floating-point precision -- %s"
                    % (head, C7_PRINT_CONTRACT_WHY if C7_PRINT_CONTRACT_WARN_ONLY else "error"))
            return
        vid, row = champion[0]
        if gen is None:
            rep.note(code, "%s; the chain function gen_database_md.py is not loadable (S20 names why): the leg the "
                           "champion row names, the scale reading and the README's fence are the chain function's, "
                           "and the pair decides nothing here (value %s)" % (head, vid))
            return
        # the comparator's read before the fence: the leg the champion row names (its
        # comparison_class reading the print), then the scale
        if status_head(row.get("status")) == "REPRODUCED" and row.get("comparison_leg"):
            ok, detail = gen.leg_holds(row, rounded)
            if ok is True:
                rep.note(code, "%s_published_full %s prints as its _published_rounded %s under the leg the champion "
                               "row names (%s, class %s; value %s): consistent, as the comparator reads it -- the leg "
                               "comes before the tolerance fence"
                         % (prefix, full, rounded.strip(), row.get("comparison_leg"), row.get("comparison_class"), vid))
                return
            rep.note(code, "%s_published_full %s against its _published_rounded %s: the champion row %s names the %s "
                           "leg, which does not reach this print (%s) -- the scale reading and the fence follow"
                     % (prefix, full, rounded.strip(), vid, row.get("comparison_leg"), detail))
        how = _c7_scale_reading(gen, fv, pub_val, dec, rounded)
        if how is not None:
            rep.note(code, "%s_published_full %s prints as its _published_rounded %s under the comparator's scale "
                           "reading (%s; value %s): consistent -- the scale reading comes before the tolerance fence" % (prefix, full, rounded.strip(), how, vid))
            return
        # the fence
        tol = row.get("tolerance") if "tolerance" in row else None
        gap = abs(fv - pub_val)
        if tol is not None and not (is_num(tol) and tol >= 0):
            rep.note(code, "%s; the champion row %s states a tolerance that is not a number >= 0 (%r, S3's error): the "
                           "fence decides nothing" % (head, vid, tol))
            return
        if tol is not None:
            if _chain_within_tolerance(gen, fv, pub_val, tol):
                rep.note(code, "%s_published_full %s prints as its _published_rounded %s within the champion row's "
                               "stated tolerance %s (gap %s; value %s): consistent -- the README's `tolerance` row is "
                               "the prespecified fence that defines identical"
                         % (prefix, full, rounded.strip(), "%.6g" % tol, "%.6g" % gap, vid))
                return
            rep.err(code, "%s and the gap %s exceeds the champion row's stated tolerance %s (value %s%s): the pair is "
                          "inconsistent (the README's `tolerance` row is the prespecified fence that defines "
                          "identical; the print contract's switch does not read this class)"
                    % (head, "%.6g" % gap, "%.6g" % tol, vid,
                       "; a tolerance of 0 is the bit-identity claim of the README's `tolerance` row" if tol == 0 else ""))
            return
        why = stochastic_champion(prefix, row)
        if why:
            rep.warn(code, "%s and the champion row %s states no tolerance: a stochastic / quadrature champion (%s) "
                           "owes one -- tolerance owed (the README's `tolerance` row, the prespecified fence set from "
                           "the reproduction's own precision record and stated on the values row)"
                     % (head, vid, why))
            return
        c7_flag(code, "%s and the champion row %s states no tolerance: a deterministic champion (the %s exercise; "
                      "no resampling reproduced_se_method) is read at its printed decimals, under the leg it "
                      "names and under the scale reading, and prints there under none -- WORKFLOW.md 7.2 defines the "
                      "full as the value of the rounded at floating-point precision -- %s"
                % (head, vid, prefix.replace("largest_", ""),
                   C7_PRINT_CONTRACT_WHY if C7_PRINT_CONTRACT_WARN_ONLY else "error"))
        return
    c7_flag(code, "%s: WORKFLOW.md 7.2 defines the full as the value of the rounded at floating-point precision -- %s"
            % (head, C7_PRINT_CONTRACT_WHY if C7_PRINT_CONTRACT_WARN_ONLY else "error"))


# C8: the extension pairing -- the validator's twin of the chain function's ENUMS["extension_type"]
# (the chain selftest asserts the two equal)
EXTENSION_TYPES = ("uncertainty", "sensitivity", "substantive")


def c_extension_pairing(rep, db, code):
    """C8: the extension pairing (WORKFLOW.md 7.2 rows `extension_found` / `extension_type`; WORKFLOW.md 5d and
    7.2): `extension_type` is scoped to cases with `extension_found=yes` and takes one of uncertainty /
    sensitivity / substantive. A card booking `extension_found=yes` with `extension_type` blank books a
    registered extension whose nature is not stated -- an incomplete registration, an error; a non-blank
    `extension_type` beside `extension_found` no / blank is out of the field's scope, an error; a value
    outside the three natures is an error. Both cells blank, or found=no with the type blank, decide
    nothing. A dash is blank. Both cells are read case-folded (`Yes` / `Sensitivity` are yes /
    sensitivity), as `_chain_equal` and the chain function's `clean_statement` read them; the error
    lines quote the cell as booked."""
    dash = ("", "\u2014", "-", "\u2013")
    found = (db.get("extension_found", "") or "").strip()
    etype = (db.get("extension_type", "") or "").strip()
    found = "" if found in dash else found
    etype = "" if etype in dash else etype
    found_l, etype_l = found.lower(), etype.lower()     # one strictness for both halves
    if found_l == "yes" and not etype:
        rep.err(code, "extension_found=yes with extension_type blank: the WORKFLOW.md 7.2 row extension_type is scoped to "
                      "extension_found=yes and takes one of uncertainty / sensitivity / substantive -- the earliest "
                      "extension row's `variant` names the nature (`extension_type:uncertainty` / `:sensitivity` / "
                      "`:substantive`), or the ledger holds no extension row and extension_found is no")
        return
    if etype and found_l != "yes":
        rep.err(code, "extension_type=%s booked while extension_found=%s: WORKFLOW.md 7.2 scopes extension_type to cases "
                      "with extension_found=yes" % (etype, found or "blank"))
        return
    if etype and etype_l not in EXTENSION_TYPES:
        rep.err(code, "extension_type=%s is outside the WORKFLOW.md 7.2 enum {uncertainty, sensitivity, substantive}" % etype)


def verdict_numeric(rep, code, field, booked, derived):
    try:
        bval = float(booked.replace("Inf", "inf"))
    except (ValueError, AttributeError):
        rep.note(code, "%s booked %r not numeric -- skipped" % (field, booked))
        return
    if derived is None:
        rep.err(code, "%s booked %r but the ledger derives nothing for it (WORKFLOW.md 7.2: a cell the ledger "
                      "does not derive is \u2014, never filled from findings.md)" % (field, booked))
        return
    # tolerance = half the booked string's print unit, or 0.5% (rounded bookings)
    dec = len(booked.split(".")[1]) if "." in booked else 0
    tol = max(0.5 * 10 ** (-dec), 5e-3 * abs(bval)) if bval != float("inf") else 0
    if bval == float("inf") and derived == float("inf"):
        rep.note(code, "%s CONSISTENT (both Inf)" % field)
    elif bval != float("inf") and abs(derived - bval) <= tol:
        rep.note(code, "%s CONSISTENT (booked %s, ledger %.6g)" % (field, booked, derived))
    elif derived > bval:
        rep.err(code, "%s booked %s but ledger derives larger %.6g" % (field, booked, derived))
    else:
        rep.err(code, "%s booked %s but the ledger derives %.6g: the cell is the ledger's derivation, never "
                      "filled from findings.md" % (field, booked, derived))


# ---------------------------------------------------------------------------
# S20 / S21 / S22 -- the inference chain (the inference chain of WORKFLOW.md 7.2: every
# card/database.md cell outside the six source/archive rows is derived from
# ledger/ledger.json alone, card/findings.md explains the record and never
# supplies a cell, and every fact in those two files comes from the article, the
# appendix, the package, the code and the numerical output in logs/). The
# three classes of drift the checks name: a booking the ledger does not derive,
# a card contradicted by its derivation or by the findings statement of record,
# evidence homed outside the chain.
#
# database.md is a pure function of ledger.json (findings.md read as the
# cross-check); that function is gen_database_md.py, the generator of record
# beside this validator (the Database README defines the layout). The checks
# read THAT derivation rather than a second, hand-written one. Apart from that
# import the block reads Report, the stdlib and the shared readers defined above
# (is_num, parse_published and the _chain_* twins).
#
#   S20  unsupported booking (class 1): a non-blank database.md cell -- the
#        metadata columns manuscript_source .. erratum_link excluded, they sit
#        outside the chain -- that the chain function does not derive from the
#        ledger is an error, whatever findings.md states (a cell the ledger does
#        not derive is `—`). `*_eligible` is a judgement of this audit (WORKFLOW.md
#        5b step 1, which 7.2 points to), never a record of whether the exercise ran: rows of the
#        exercise over a PRINTED reproducing base (the chain function's printed_base:
#        a non-null reproduced value no printed appearance contradicts, that the
#        article states as a number -- the champion's own predicate) force
#        `yes`, and with no such row the cell is `no`; a row over a reproducing
#        base that has no appearance stating a number (words that state none, or a
#        figure element read by the audit) is a record, not evidence. A findings
#        statement (`- **field**: value`, `| field | value |`, `field: value`,
#        `field = value`; the statement of record, as the chain function reads it)
#        is read as the cross-check: it fills no cell, and one that differs from
#        the derivation is an S21 error.
#        declares_runnable alone may also rest on the ledger's explicit
#        per-value declares_runnable flags (yes iff any row says yes).
#   S21  card contradicts its sources (class 2): (a) the ledger derives the
#        cell from rows and the shipped cell differs -- at the booked digits
#        (never coarser than two significant figures) for change / gain /
#        baseline, bitwise for the `_full` companions (the WORKFLOW.md 7.2 row `_alternative_full`: the value as
#        computed, never the printed string), rendering-normalised string
#        equality for `_published_rounded` / `_published_inferential`
#        (whitespace, brackets, `=`, the asterisk and minus glyphs), token equality for
#        sections and yes/no; a ledger that shows an EARLIER earliest_* member
#        than the booked section contradicts it, and so does one deriving `none`
#        or a later section; `*_eligible=no` while the
#        ledger holds rows of the exercise over a printed reproducing base (rows
#        over a reproducing base that has no appearance stating a number are
#        records, and rows over a value that is no reproducing base -- null, or a
#        reproduction differing from its print -- are not evidence: `no` beside
#        either is the derivation, a note); (b) the findings statement of
#        record differs from the derivation (the cross-check: it fills no cell);
#        (c) findings.md states one
#        field twice with different values and no supersession marker on the
#        later line (two champions, one cell); (d) declares_runnable is the values
#        rows' own declarations (yes where any row is declared runnable, no where
#        every row carries no), a statement differing from it an error as in (b).
#        A booked gain of 1 beside a ledger
#        class whose best ratio is below 1 is the WORKFLOW.md 7.2 sentinel; gains compare
#        at two significant figures. A findings statement of record is a
#        deliberately marked line (`- **field**: value`, `| field | value |`, a
#        `field` = value with its closing back-quote, a bare field name opening
#        the line); a mention inside prose is not one, and a statement agrees
#        with the cell at the coarser of the two precisions
#        (findings-vs-write-up claims in prose are outside this check).
#   S22  evidence homed outside the chain (class 3): a database field whose
#        only support is a findings statement citing a write-up file (a .md,
#        .json or other non-.log file under an exercise directory, a non-.log
#        file under logs/, a .log outside logs/, or a bare RECEIPT*.md name
#        such as RECEIPT.md cited without its directory) and no logs/<step>_<UTCstamp>.log
#        is an error for the numeric and printed-string cells and the earliest_*
#        sections, whether the cell rests on that statement alone or the ledger
#        also derives it (the rule is absolute: the statement is
#        replaced by one citing the log) -- the permitted sources of a fact are
#        the article, the appendix, the package, the code and the numerical
#        output in /logs (the five sources of WORKFLOW.md 7.1), never a write-up file; a documentation reading or
#        an eligibility call cited to a write-up file warns (the write-up is where the
#        call was written down, not the evidence for a number).
# ---------------------------------------------------------------------------

CHAIN_METADATA = ("manuscript_source", "appendix_source", "archive_doi",
                  "archive_location", "archive_status", "erratum_link")
CHAIN_IMPROVEMENT = ("reimplementation", "reformulation", "multistart", "precision")
CHAIN_FULL_RE = re.compile(r"_(?:published|alternative)_full$")
CHAIN_STRING_RE = re.compile(r"_published_(?:rounded|inferential)$")
CHAIN_GAIN_RE = re.compile(r"^largest_(?:reimplementation|reformulation)_(?:gain|baseline)$")
CHAIN_CHANGE_RE = re.compile(r"^largest_(?:dropobs|multistart|precision)_change$")
CHAIN_EARLIEST = ("earliest_nonrunnable", "earliest_logdifference", "earliest_rundifference")
CHAIN_SECTIONS = ("abstract", "introduction", "body", "appendix")
# the chain function's RECORD_SUPERSEDED_RE, byte for byte (the ledger selftest asserts it): one
# rule for the record and for S21 (c)
CHAIN_SUPERSEDED_RE = re.compile(
    r"(?i)\b(?:superseded|supersedes?|replaced by|replaces|retracted|withdrawn|was booked"
    r"|previously booked|formerly|no longer|old champion|prior champion|earlier champion"
    r"|retired)\b")
CHAIN_LOG_CITE_RE = re.compile(r"(?<![\w/])logs/[\w./-]*?\.log(?![\w])")
CHAIN_RECEIPT_CITE_RE = re.compile(
    r"(?<![\w/])(?:"
    r"(?:improvement|dropobs|extension|multistart|precision)/[\w./{},-]*?"
    r"\.(?:md|json|jsonl|csv|txt|out|log)"
    r"|logs/[\w./-]*?\.(?!log(?![\w]))[A-Za-z0-9]+(?![\w/])(?!\.[A-Za-z0-9])"   # any non-.log file under logs/
    r"|RECEIPT[\w.-]*\.md"
    r")(?![\w/])")
CHAIN_NUM_TOKEN_RE = re.compile(
    r"^[`*_\s]*([-−+]?(?:\d+(?:,\d{3})*(?:\.\d+)?|\.\d+)(?:[eE][-+]?\d+)?|[-−]?Inf(?:inity)?)"
    r"(?![\w.])", re.I)
CHAIN_BLANK_TOKENS = ("", "—", "-", "--", "none", "blank", "n/a", "na", "null",
                      "not booked", "unpopulated", "not populated", "empty")
CHAIN_GLYPHS = (("∗", "*"), ("⁎", "*"), ("٭", "*"), ("−", "-"), (" ", " "), (" ", " "),
                (" ", " "), ("\\|", "|"))
_CHAIN_GEN = {}        # candidate path -> the loaded module, or None
_CHAIN_GEN_WHY = {}    # candidate path -> why it is not the oracle (for the S20 line)
# every attribute of the oracle this validator reads (the ledger selftest asserts the list
# covers every `gen.<name>` in this file's checks): a copy lacking one is refused by name
# on the S20 line, never an AttributeError mid-check
CHAIN_GEN_ATTRS = ("derive", "DB_COLUMNS", "FIELD_NAMES", "ENUMS", "clean_statement",
                   "parse_published", "rounds_to", "truncates_to", "within_tolerance", "fixed",
                   "leg_holds", "differs_consistent", "row_class", "FLOAT_FIELDS", "LINK_FIELDS",
                   "null_row_class", "log_renders_print", "log_suspect", "render",
                   "statements_of_record", "record_of_statements", "statement_agrees",
                   "reproducing_base", "printed_base", "VOCABULARY")


def _chain_candidates(case_dir):
    # one location: the copy beside this validator (case_dir is kept in the
    # signature so the S20 line and the why-string read one candidate list)
    here = os.path.dirname(os.path.abspath(__file__))
    return (("beside this validator", os.path.join(here, "gen_database_md.py")),)


def _chain_function(case_dir):
    """The chain function gen_database_md.py, the copy beside this validator.
    None when it does not load -- the reason (not there / could not be loaded /
    lacks an attribute) is kept for the S20 line, never folded into "not found"."""
    import importlib.util
    for where, p in _chain_candidates(case_dir):
        if p in _CHAIN_GEN:
            if _CHAIN_GEN[p] is not None:
                return _CHAIN_GEN[p]
            continue
        mod = None
        if not os.path.isfile(p):
            _CHAIN_GEN_WHY[p] = "%s: not there" % where
        else:
            try:
                spec = importlib.util.spec_from_file_location("gen_database_md", p)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                lacks = [a for a in CHAIN_GEN_ATTRS if not hasattr(mod, a)]
                if lacks:
                    _CHAIN_GEN_WHY[p] = "%s: loads, but lacks %s" % (where, ", ".join(lacks))
                    mod = None
            except Exception as e:  # noqa: BLE001 -- named, never a silent "not found"
                detail = getattr(e, "msg", None) or str(e)
                if getattr(e, "lineno", None):
                    detail = "%s, line %s" % (detail, e.lineno)
                _CHAIN_GEN_WHY[p] = "%s: could not be loaded (%s: %s)" % (
                    where, type(e).__name__, detail)
                mod = None
        _CHAIN_GEN[p] = mod
        if mod is not None:
            return mod
    return None


def _chain_reproducing_base(gen, v, rows):
    """The chain function's reproducing_base (a non-null reproduced value that no
    printed appearance contradicts -- the base an exercise variant may vary; a
    PRINTED one, _chain_printed_base, is the base that evidences eligibility or
    carries a champion); a chain function without it reads a non-null reproduced
    value as the base; with no oracle, the same."""
    fn = getattr(gen, "reproducing_base", None) if gen is not None else None
    if fn is not None:
        return bool(fn(v, rows))
    return isinstance(v, dict) and v.get("reproduced") is not None


def _chain_printed_base(gen, v, rows):
    """The chain function's printed_base: a reproducing base the article states as
    a number (reproducing_base AND an appearance that states a number and is no
    audit description of a figure element) -- the one predicate under which an
    exercise row evidences eligibility (S20 / S21 on the `*_eligible` cells: such
    rows force yes; a row over a reproducing base that has no appearance
    stating a number, or over a range-valued base -- reproduced an interval, not
    a number -- is a record, not evidence) and its value carries
    a champion (C3 / C5), so the validator never demands yes where the chain
    function books no; a chain function without it is read through its parts, the
    validator's twins reading them in turn."""
    fn = getattr(gen, "printed_base", None) if gen is not None else None
    if fn is not None:
        return bool(fn(v, rows))
    return bool(_chain_reproducing_base(gen, v, rows)
                and any(_chain_states_a_number(gen, a) and not _chain_audit_description(gen, a)
                        for a in rows))


def _chain_function_why(case_dir):
    """'; '-joined reasons, one per candidate location, when no oracle loaded."""
    _chain_function(case_dir)
    return "; ".join(_CHAIN_GEN_WHY.get(p, "%s: not tried" % where)
                     for where, p in _chain_candidates(case_dir))


def _chain_exercise_of(field):
    for ex in ("dropobs", "multistart", "precision", "reimplementation", "reformulation"):
        if field.startswith("largest_%s_" % ex) or field == "%s_eligible" % ex:
            return (ex,)
    if field == "improvement_eligible":
        return CHAIN_IMPROVEMENT
    return ()


def _chain_is_numeric_field(field):
    return bool(CHAIN_GAIN_RE.match(field) or CHAIN_CHANGE_RE.match(field)
                or CHAIN_FULL_RE.search(field))


def _chain_float(s):
    t = (s or "").strip().replace("−", "-").replace(",", "")
    if t.lower() in ("inf", "+inf", "infinity", "+infinity"):
        return float("inf")
    if t.lower() in ("-inf", "-infinity"):
        return float("-inf")
    try:
        return float(t)
    except ValueError:
        return None


def _chain_drop_qualifiers(s):
    """A parenthesised group of words inside an inferential value is a qualifier
    or a remark, not the printed number: dropped, innermost first (the chain
    function's _agree_drop_qualifiers; the ledger selftest asserts the battery)."""
    while True:
        m = re.search(r"\(([^()]*)\)", s)
        if not m:
            return s
        g = m.group(1)
        numeric = re.search(r"\d", g) and re.match(r"^[\s\d.,+\-\u2212eE\u00d7x^*/%:;<>=]*$", g)
        s = s[:m.start()] + (g if numeric or not re.search(r"[A-Za-z]", g) else "") + s[m.end():]


def _chain_norm_string(s, inferential=False):
    s = s or ""
    for a, b in CHAIN_GLYPHS:
        s = s.replace(a, b)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\.$", "", s).strip()   # a terminal sentence period is not the string's
    if inferential:
        s = _chain_drop_qualifiers(s)
    # a trailing parenthetical after a space is a remark, not the printed string (the chain
    # function's statement_agrees reads the same; the ledger selftest asserts the battery);
    # an inferential value's brackets are its rendering ("SE (0.456)" is "SE=(0.456)")
    if not inferential:
        s = re.sub(r"\s+\([^()]*\)$", "", s)
    # brackets around a printed statistic are a rendering choice ("SE=(22.55)" and
    # "SE=22.55" name the same printed number); so are `=` and the separators
    if inferential:
        s = re.sub(r"[\s=()\[\]{}]", "", s).replace(",", ";")
    else:
        s = re.sub(r"[()\[\]{}]", "", s)
    return s


def _chain_num_equal_at_booked(shipped, derived):
    """Does `derived` agree with `shipped` at the digits `shipped` carries
    (never coarser than two significant figures)?"""
    a, b = _chain_float(shipped), _chain_float(derived)
    if a is None or b is None:
        return (shipped or "").strip() == (derived or "").strip()
    if math.isinf(a) or math.isinf(b):
        return a == b
    t = (shipped or "").strip().lower().replace("−", "-").replace(",", "").lstrip("+-")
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


def _chain_num_equal_coarse(a_s, b_s, two_sf=False):
    """Two numeric strings agree at the coarser of their precisions (a findings
    statement quotes the cell at fewer digits); `two_sf` compares at two
    significant figures (the gain convention)."""
    a, b = _chain_float(a_s), _chain_float(b_s)
    if a is None or b is None:
        return (a_s or "").strip() == (b_s or "").strip()
    if math.isinf(a) or math.isinf(b):
        return a == b
    if two_sf:
        return _chain_round_sf(a, 2) == _chain_round_sf(b, 2)

    def digits(t):
        t = t.strip().lower().replace("−", "-").replace(",", "").lstrip("+-")
        mant = t.split("e")[0]
        return len(re.sub(r"[^0-9]", "", mant).lstrip("0")) or 1
    if digits(a_s) <= digits(b_s):
        return _chain_num_equal_at_booked(a_s, b_s)
    return _chain_num_equal_at_booked(b_s, a_s)


def _chain_round_sf(x, sf):
    if x == 0:
        return 0.0
    mag = int(math.floor(math.log10(abs(x))))
    return round(x, sf - 1 - mag)


def _chain_stmt_agrees(field, shipped, stmt_val):
    """The shipped cell agrees with a findings statement of it: numbers at the
    coarser of the two precisions (gains at two significant figures), strings
    rendering-normalised (an inferential value and a statement that opens with
    it, or that it opens, agree: the statement may carry prose after the value,
    the rendering may gloss the card's), tokens exactly -- the chain function's
    statement_agrees, which the ledger selftest asserts on a battery."""
    shipped = (shipped or "").strip()
    stmt_val = (stmt_val or "").strip()
    if _chain_is_numeric_field(field) or field == "earliest_rundifference_published_full":
        return _chain_num_equal_coarse(shipped, stmt_val, two_sf=bool(CHAIN_GAIN_RE.match(field)))
    if field.endswith("_published_inferential"):
        na, nb = _chain_norm_string(shipped, True), _chain_norm_string(stmt_val, True)
        if na and nb and na != nb:
            short, long_ = (na, nb) if len(na) < len(nb) else (nb, na)
            return long_.startswith(short) and not long_[len(short):len(short) + 1].isdigit()
        return na == nb
    return _chain_equal(field, shipped, stmt_val)


def _chain_range(s):
    """A range-valued `_full` cell as the chain function renders it, `[min, max]`
    (fmt_num of each endpoint): the two endpoints as floats, or None where the
    text is not that form. A range IS the value as computed (the README's `reproduced` row:
    a range under true mathematical indeterminacy), so a `_full` cell carrying one compares
    endpoint by endpoint, each bitwise as a scalar `_full` compares."""
    t = (s or "").strip()
    m = re.match(r"^\[\s*([^,\]]+?)\s*,\s*([^,\]]+?)\s*\]$", t)
    if not m:
        return None
    lo, hi = _chain_float(m.group(1)), _chain_float(m.group(2))
    if lo is None or hi is None:
        return None
    return (lo, hi)


def _chain_equal(field, shipped, derived):
    """Shipped cell == derived value under the field's comparison rule."""
    shipped = (shipped or "").strip()
    derived = (derived or "").strip()
    if CHAIN_FULL_RE.search(field):
        ra, rb = _chain_range(shipped), _chain_range(derived)
        if ra is not None or rb is not None:
            return ra is not None and rb is not None and ra == rb
        a, b = _chain_float(shipped), _chain_float(derived)
        return a is not None and b is not None and a == b
    if CHAIN_GAIN_RE.match(field) and field.endswith("_gain"):
        return _chain_num_equal_coarse(shipped, derived, two_sf=True)
    if CHAIN_GAIN_RE.match(field) or CHAIN_CHANGE_RE.match(field):
        return _chain_num_equal_at_booked(shipped, derived)
    if CHAIN_STRING_RE.search(field):
        inf = field.endswith("_inferential")
        return _chain_norm_string(shipped, inf) == _chain_norm_string(derived, inf)
    if field == "earliest_rundifference_published_full":
        a, b = _chain_float(shipped), _chain_float(derived)
        if a is not None and b is not None:
            return a == b
        return shipped == derived
    return shipped.lower() == derived.lower()


def _chain_statements(gen, text):
    """[(lineno, field, raw, line)] in the chain function's reading order --
    the chain function's own statements_of_record(): a table row, or the marked
    names of a line whose first opens its clause, each value bounded at the
    next separator; a mention inside prose, a fenced or indented block is not
    a statement. One reader: S20-S22 run only with the chain function loaded."""
    return gen.statements_of_record(text), (text or "").split("\n")


def _chain_stmt_value(gen, field, raw):
    """The value a findings statement states for `field`, normalised as the
    chain function normalises it; "" for an explicit blank; None when the
    statement carries no value of the field's kind."""
    if field in gen.ENUMS or field in gen.LINK_FIELDS or field in gen.FLOAT_FIELDS:
        return gen.clean_statement(field, raw)
    v = gen.clean_statement(field, raw)
    if v is None:
        return None
    # back-quotes and spaces only: a printed string keeps its significance stars (".169***")
    v = v.strip().strip("` ").strip()
    if v.lower().rstrip(".") in CHAIN_BLANK_TOKENS:
        return ""
    if _chain_is_numeric_field(field):
        m = CHAIN_NUM_TOKEN_RE.match(v)
        if not m:
            return None
        tok = m.group(1).replace("−", "-").replace(",", "")
        return "Inf" if tok.lower().lstrip("+-").startswith("inf") and not tok.startswith("-") \
            else ("-Inf" if tok.lower().startswith("-inf") else tok)
    return v


def _chain_stmt_block(lines, ln, limit=6):
    """The statement line plus its continuation (until a blank line, a new
    bullet / heading / table row, or `limit` lines)."""
    out = [lines[ln - 1]]
    for j in range(ln, min(len(lines), ln - 1 + limit)):
        nxt = lines[j]
        if not nxt.strip() or re.match(r"^\s*(?:[-*+]\s|#|\||\d+\.\s)", nxt):
            break
        out.append(nxt)
    return "\n".join(out)


def _chain_ledger_hint(field, shipped, lvalues, lapps_by_value, gen=None):
    """A ledger member the chain function does not count but that sits in the
    booked section: for earliest_nonrunnable any null-reproduced value other than
    a row under a limit of this project (a NONRUNNABLE row under SOFTWARE-UNAVAILABLE:<name>
    or COMPUTE-TOO-HIGH, or a NOT-REPRODUCIBLE row under NEEDS-ORIGINAL-SOFTWARE: never a
    basis for a booking); for earliest_rundifference any value whose status is DIFFERS,
    counted by the chain function or not; for earliest_logdifference any
    log-checkable value whose logged string is not a number (the chain function
    compares only strings that parse)."""
    for v in lvalues:
        if field == "earliest_nonrunnable":
            ok = (v.get("reproduced") is None
                  and not (status_head(v.get("status")) == "NONRUNNABLE"
                           and project_limit_label(status_label(v.get("status"))))
                  and not (status_head(v.get("status")) == "NOT-REPRODUCIBLE"
                           and v.get("status_reason") == "NEEDS-ORIGINAL-SOFTWARE"))
        elif field == "earliest_logdifference":
            logged = v.get("logged") if isinstance(v.get("logged"), str) else ""
            parse_log = getattr(gen, "parse_logged", None) if gen is not None else None
            unparsable = ((parse_log(logged) is None) if parse_log is not None
                          else (parse_published(logged) is None))
            ok = (str(v.get("log_checkable", "")).strip().lower() == "yes"
                  and logged.strip() and unparsable)
        else:
            ok = v.get("reproduced") is not None and status_head(v.get("status")) == "DIFFERS"
        if not ok:
            continue
        for a in lapps_by_value.get(v.get("value_id"), []):
            if a.get("section") == shipped:
                return True
    return False


def _chain_dropobs_maximiser(lvalues, lalts):
    """The dropobs row of largest relative change by largest_change()'s ratio (max
    |value - reproduced| / |reproduced| over every dropobs row with a numeric
    value and a numeric base, the reproducing-base and printed-base filters not
    applied; a zero base counts as Inf unless value is 0); None when no row
    qualifies. Read only to name an approx: maximiser in an S21 message."""
    base_of = {v.get("value_id"): v.get("reproduced") for v in lvalues}
    best = None
    for al in lalts:
        if al.get("exercise") != "dropobs" or not is_num(al.get("value")):
            continue
        base = base_of.get(al.get("value_id"))
        if not is_num(base):
            continue
        if base == 0:
            ratio = 0.0 if al["value"] == 0 else float("inf")
        else:
            ratio = abs(al["value"] - base) / abs(base)
        if best is None or ratio > best[0]:
            best = (ratio, al)
    return best[1] if best else None


def check_inference_chain(case_dir, db, rep):
    """S20 / S21 / S22 on card/database.md against the chain function's
    derivation from ledger/ledger.json + card/findings.md."""
    gen = _chain_function(case_dir)
    if gen is None:
        rep.err("S20", "chain function gen_database_md.py: %s: S20-S22 cannot run (C1 and C2 "
                "read their members by the validator's own rule)" % _chain_function_why(case_dir))
        return
    findings_path = os.path.join(case_dir, "card", "findings.md")
    findings = ""
    if os.path.exists(findings_path):
        try:
            with open(findings_path, encoding="utf-8", errors="replace") as f:
                findings = f.read()
        except OSError as e:
            rep.err("S20", "card/findings.md unreadable: %s" % e)
    else:
        # a case folder with no card/findings.md: the cells are checked against the ledger's
        # derivation alone, and the closing S20 line counts no findings statement
        findings = None
    try:
        fields, report = gen.derive(case_dir)
    except Exception as e:  # noqa: BLE001
        rep.err("S20", "chain function failed on this case: %s" % e)
        return
    basis = report.get("basis") or {}
    gnotes = report.get("notes") or []
    stmts, lines = _chain_statements(gen, findings or "")
    # the record per field through the chain function's own rule (one rule with S21 (c)):
    # a statement withdrawn at its value is never the record, a value the field does not admit
    # is named but never the record, between differing statements the later supersedes the
    # earlier when either carries a supersession marker, and exactly one distinct live value
    # is the record
    record, live, unparsed = gen.record_of_statements(stmts, lambda f, raw: _chain_stmt_value(gen, f, raw))
    # S21 (c): one cell, one statement of record
    for field, items in sorted(live.items()):
        if field in CHAIN_METADATA:
            continue
        distinct = []
        for val, ln in items:
            # the chain function's distinctness (record_of_statements reads the same)
            if not any(gen.statement_agrees(field, val, v0) for v0, _ in distinct):
                distinct.append((val, ln))
        if len(distinct) > 1:
            rep.err("S21", "findings.md states %s more than once with different values "
                    "(%s) and no supersession marker on either: one cell, one "
                    "statement of record" % (field, "; ".join("L%d %r" % (ln, v)
                                                               for v, ln in distinct)))
    # the ledger as shipped (explicit per-value flags; rows per exercise). A
    # ledger that cannot be read is said so -- under --chain-only this is the
    # only place that reads it, and a silent None would disable the
    # declares_runnable cross-check and the S22 row scan without a word
    # (validate() stops on S0 / S1 before reaching here).
    ledger = None
    skipped = ("the ledger-derived cells have no basis; the ledger-row receipt scan "
               "(S22) did not run")
    lpath = os.path.join(case_dir, "ledger", "ledger.json")
    if not os.path.exists(lpath):
        rep.warn("S20", "ledger/ledger.json missing: %s" % skipped)
    else:
        try:
            with open(lpath, encoding="utf-8") as f:
                ledger = json.load(f)
        except Exception as e:  # noqa: BLE001
            rep.warn("S20", "ledger/ledger.json unparsable (%s: %s): %s"
                     % (type(e).__name__, e, skipped))
            ledger = None
        else:
            if not (isinstance(ledger, dict) and all(isinstance(ledger.get(k), list)
                                                     for k in ("values", "appearances",
                                                               "alternatives"))):
                rep.warn("S20", "ledger/ledger.json is not the three-table shape of the README "
                         "{values, appearances, alternatives}: %s" % skipped)
                ledger = None
    lvalues = [v for v in (ledger or {}).get("values", []) if isinstance(v, dict)]
    lapps_by_value = {}
    for a in (ledger or {}).get("appearances", []):
        if isinstance(a, dict):
            lapps_by_value.setdefault(a.get("value_id"), []).append(a)
    lalts = [a for a in (ledger or {}).get("alternatives", []) if isinstance(a, dict)]
    rows_of = {}
    based_of = {}          # rows of the exercise over a PRINTED reproducing base (the forcing rows)
    unprinted_of = {}      # rows over a reproducing base that is no printed one (records): no appearance
    ranged_of = {}         # stating a number, or -- counted apart for the words -- a range-valued base
    lvmap = {v.get("value_id"): v for v in lvalues}
    for a in lalts:
        rows_of[a.get("exercise")] = rows_of.get(a.get("exercise"), 0) + 1
        v_of_row, apps_of_row = lvmap.get(a.get("value_id")), lapps_by_value.get(a.get("value_id"), [])
        if _chain_printed_base(gen, v_of_row, apps_of_row):
            based_of[a.get("exercise")] = based_of.get(a.get("exercise"), 0) + 1
        elif _chain_reproducing_base(gen, v_of_row, apps_of_row):
            unprinted_of[a.get("exercise")] = unprinted_of.get(a.get("exercise"), 0) + 1
            if isinstance(v_of_row, dict) and (getattr(gen, "is_range", None) or is_range)(v_of_row.get("reproduced")):
                ranged_of[a.get("exercise")] = ranged_of.get(a.get("exercise"), 0) + 1    # the oracle's own range test

    def note_for(field):
        for n in gnotes:
            if n.startswith(field + ":"):
                return n[len(field) + 1:].strip()
        return ""

    def stated_but(field):
        """None, or 'states <raw> (L<n>), outside the field's enum {..}' when
        findings.md marks a statement of the field whose value is not one the
        field admits (an enum token, a DOI / URL, a number) and no admissible
        statement stands beside it."""
        if field in record or field not in unparsed:
            return None
        raw, ln = unparsed[field]
        if field in gen.ENUMS:
            why = "outside the field's enum {%s}" % ", ".join(gen.ENUMS[field])
        elif field in gen.LINK_FIELDS:
            why = "not a DOI / URL the field admits"
        elif field in gen.FLOAT_FIELDS or _chain_is_numeric_field(field):
            why = "not a number"
        else:
            why = "not a value of the field's kind"
        return "states %r (L%d), %s" % (raw[:80], ln, why)

    def s22_statement(field, shipped, stmt):
        """A citation of a write-up file alone behind a statement of record (read on every
        statement, whatever the cell: the statement is the cross-check and its
        evidence is owed to the log). Numeric, printed-string and earliest_*
        cells: an error (the statement is replaced by one citing the log). A
        documentation reading or an eligibility call cited to a write-up file warns:
        the write-up is where the call was written down, not the evidence for a
        number."""
        val, ln, _ = stmt
        block = _chain_stmt_block(lines, ln)
        logs = sorted(set(CHAIN_LOG_CITE_RE.findall(block)))
        recs = sorted(set(CHAIN_RECEIPT_CITE_RE.findall(block)))
        if recs and not logs:
            msg = ("%s: findings.md L%d states %s and cites %s alone -- a receipt, "
                   "not among the permitted sources of a fact (the article, the appendix, "
                   "the package, the code, the numerical output in logs/*.log); the numbers "
                   "belong in a logs/<step>_<UTCstamp>.log and in ledger rows"
                   % (field, ln, val, ", ".join(recs)))
            if not (_chain_is_numeric_field(field) or CHAIN_STRING_RE.search(field)
                    or field in CHAIN_EARLIEST):
                rep.warn("S22", "%s (a documentation reading / an eligibility call: the "
                         "receipt is where it was written down; the log citation is owed)"
                         % msg)
            else:
                rep.err("S22", "%s (the cell is the ledger's derivation; the statement's "
                        "evidence still sits in a receipt -- replace the citation with the "
                        "logs/*.log)" % msg)

    n_ledger = n_stmt = 0
    for field in gen.DB_COLUMNS:
        if field in CHAIN_METADATA:
            continue
        shipped = (db.get(field, "") or "").strip()
        derived = (fields.get(field, "") or "").strip()
        b = basis.get(field, "") or ""
        stmt = record.get(field)
        if stmt is not None:
            s22_statement(field, shipped, stmt)
        if shipped == "":
            if derived != "" and b.startswith("ledger"):
                rep.note("S20", "%s blank in database.md while the ledger derives %r "
                         "(under-booked; regenerate the card)" % (field, derived))
            if stmt is not None and derived == "" and str(stmt[0]).strip():
                # the cross-check on a blank cell: a statement of a value the ledger does not derive
                # explains nothing the card carries (WORKFLOW.md 7.2: never filled from findings.md)
                rep.note("S21", "%s blank, the ledger derives nothing; findings.md L%d states %r, which fills "
                         "no cell" % (field, stmt[1], stmt[0]))
            continue
        exs = _chain_exercise_of(field)
        n_rows = sum(rows_of.get(ex, 0) for ex in exs)
        n_based = sum(based_of.get(ex, 0) for ex in exs)
        n_unprinted = sum(unprinted_of.get(ex, 0) for ex in exs)
        n_ranged = sum(ranged_of.get(ex, 0) for ex in exs)
        n_baseless = n_rows - n_based - n_unprinted
        unprinted_class = ", ".join(p for p in (
            "%d over a reproducing base that has no appearance stating a number" % (n_unprinted - n_ranged)
            if n_unprinted - n_ranged else "",
            "%d over a range-valued base (reproduced an interval, not a number)" % n_ranged if n_ranged else "") if p)
        if field in ("multistart_eligible", "precision_eligible") and shipped.lower() == "yes" \
                and (db.get("improvement_eligible", "") or "").strip().lower() != "yes":
            rep.err("S21", "%s=yes beside improvement_eligible=%r: the WORKFLOW.md 7.2 row requires "
                    "improvement_eligible=yes (the chain function books no)"
                    % (field, (db.get("improvement_eligible", "") or "").strip()))
            continue
        if field in ("multistart_eligible", "precision_eligible") and "requires improvement_eligible=yes" in b \
                and shipped.lower() == derived.lower():
            # the WORKFLOW.md 7.2 rows' dependency: the chain books no wherever improvement_eligible is not
            # yes and the card agrees; a findings statement of yes there contradicts the derivation and is
            # the same S21 error as on any eligibility cell (WORKFLOW.md 7.2: a statement never differs
            # from the derivation), the message naming the dependency (a card that books yes there falls
            # through to the error above)
            n_ledger += 1
            if stmt is not None:
                n_stmt += 1
                if str(stmt[0]).strip().lower() == "yes":
                    rep.err("S21", "%s booked %r (ledger-derived) but findings.md L%d states %r: the statement "
                            "contradicts the ledger; the WORKFLOW.md 7.2 row requires improvement_eligible=yes "
                            "and improvement_eligible is %r, so the chain books no"
                            % (field, shipped, stmt[1], stmt[0], (db.get("improvement_eligible", "") or "").strip()))
            continue
        ledger_empty = ""
        if b.startswith("ledger") and derived == "":
            # the ledger names the appearance but carries nothing for the cell
            # (inferential=[]): no derivation -- the no-basis branch decides
            ledger_empty, b = b, ""
        gain_sentinel = False
        if b.startswith("ledger") and CHAIN_GAIN_RE.match(field):
            # WORKFLOW.md 7.2 "One if no qualifying speedup": a booked 1 beside a ledger
            # class whose best ratio is below 1 is the sentinel, not a difference
            gname = re.sub(r"_baseline$", "_gain", field)
            gd = _chain_float(fields.get(gname, "") or "")
            gs = _chain_float(db.get(gname, "") or "")
            gain_sentinel = (gd is not None and gd < 1 and gs == 1
                             and (field.endswith("_gain") or _chain_float(shipped) == 1
                                  or _chain_equal(field, shipped, derived)))
        if b.startswith("ledger"):
            if gain_sentinel:
                n_ledger += 1
                rep.note("S21", "%s=%s is the WORKFLOW.md 7.2 sentinel (the ledger's best %s ratio is "
                         "below 1)" % (field, shipped, "/".join(exs)))
                continue
            if _chain_equal(field, shipped, derived):
                n_ledger += 1
                if stmt is not None:
                    n_stmt += 1
                    if not _chain_stmt_agrees(field, shipped, stmt[0]):
                        rep.err("S21", "%s booked %r (ledger-derived) but findings.md L%d "
                                "states %r: the statement contradicts the ledger"
                                % (field, shipped, stmt[1], stmt[0]))
                elif field.endswith("_eligible") and shipped.lower() == "no" and n_rows:
                    rep.note("S21", "%s=no beside %d %s row(s), none over a printed reproducing base (%s): "
                             "the chain function's derivation; the rows are records, not evidence of "
                             "eligibility under the printed-champion rule"
                             % (field, n_rows, "/".join(exs),
                                ", ".join(p for p in (unprinted_class,
                                                      "%d over no reproducing base" % n_baseless if n_baseless else "") if p)))
                continue
            # the cell is not the ledger's derivation: an error whatever findings.md states (WORKFLOW.md
            # 7.2: a statement never differs from the derivation and never fills a cell); the message
            # names the statement where one stands, and what the ledger would need
            stated_tail = ""
            if stmt is not None:
                n_stmt += 1
                stated_tail = ("; findings.md L%d states %r, which %s" % (
                    stmt[1], stmt[0], "fills no cell" if _chain_stmt_agrees(field, shipped, stmt[0])
                    else "differs from the cell as well"))
            elif stated_but(field):
                stated_tail = "; findings.md %s, which fills no cell" % stated_but(field)
            if field.endswith("_eligible"):
                if derived == "no":
                    if n_unprinted:
                        rep.err("S21", "%s=yes but the ledger's %d %s row(s) sit over no printed reproducing "
                                "base (%s%s: not evidence of eligibility under the printed-champion rule): "
                                "the chain derives no%s"
                                % (field, n_rows, "/".join(exs), unprinted_class,
                                   ", %d over no reproducing base" % n_baseless if n_baseless else "", stated_tail))
                    elif n_rows:
                        rep.err("S21", "%s=yes but the ledger's %d %s row(s) sit over no reproducing base (a "
                                "reconstruction's numbers, not the archive's: not evidence of eligibility): "
                                "the chain derives no%s" % (field, n_rows, "/".join(exs), stated_tail))
                    else:
                        rep.err("S21", "%s=yes but the ledger holds no %s row: the chain derives no (the run "
                                "over a printed reproducing base is owed)%s" % (field, "/".join(exs), stated_tail))
                else:
                    rep.err("S21", "%s=no while the ledger holds %d %s row(s) over a printed reproducing "
                            "base: eligible by the ledger (such rows force yes)%s"
                            % (field, n_based, "/".join(exs), stated_tail))
            elif field in CHAIN_EARLIEST:
                hint = ""
                if derived == "none" and _chain_ledger_hint(field, shipped, lvalues, lapps_by_value, gen):
                    hint = (" -- the ledger holds a %s with an appearance in that section that the chain "
                            "function does not count: %s" % (
                                "null-reproduced value" if field == "earliest_nonrunnable"
                                else "log-checkable value whose logged string is not a number"
                                if field == "earliest_logdifference" else "DIFFERS value",
                                "record the log's own number as the logged string"
                                if field == "earliest_logdifference"
                                else "book the status (NONRUNNABLE:<label> / DIFFERS)"))
                if (derived == "none" or (shipped in CHAIN_SECTIONS and derived in CHAIN_SECTIONS
                                          and CHAIN_SECTIONS.index(shipped) < CHAIN_SECTIONS.index(derived))):
                    rep.err("S21", "%s booked %r but the chain derives %r (%s): the cell is the ledger's "
                            "derivation, never filled from findings.md%s%s"
                            % (field, shipped, derived, b, hint, stated_tail))
                else:
                    rep.err("S21", "%s booked %r but the ledger shows an earlier member: "
                            "derives %r (%s)%s" % (field, shipped, derived, b, stated_tail))
            elif CHAIN_GAIN_RE.match(field) and (("no timed" in b) or derived == "1"):
                rep.err("S21", "%s booked %r but the chain derives %r (%s): the ledger rows behind the "
                        "booking are owed, the cell is never filled from findings.md%s"
                        % (field, shipped, derived, b, stated_tail))
            else:
                why = ""
                if field.startswith("largest_dropobs_"):
                    # C3 keeps approx: rows out of the selection (WORKFLOW 5b
                    # step 3); the chain function has no prefix field and
                    # counts them. Where that is the whole difference, say so
                    # -- a C3-clean card failing S21 is a conflict of readings, not a booking error
                    top = _chain_dropobs_maximiser(lvalues, lalts)
                    if top is not None and str(top.get("variant") or "").startswith("approx:"):
                        why = ("; the maximising row %s is an approx: row, which the chain "
                               "function counts (the ledger has no prefix field) and "
                               "WORKFLOW 5b step 3 keeps out of the selection (C3 reads the "
                               "refit: rows alone): the two readings differ on this row"
                               % top.get("alternative_id"))
                rep.err("S21", "%s booked %r but the chain derives %r (%s)%s%s"
                        % (field, shipped, derived, b, why, stated_tail))
        else:
            # the ledger derives nothing for the cell: a non-blank cell has no basis (S20), whatever
            # findings.md states (a statement is named; it fills no cell)
            why = note_for(field) or (
                "the %s: nothing printed there" % ledger_empty if ledger_empty else "")
            sb = stated_but(field)
            if stmt is not None:
                n_stmt += 1
                rep.err("S20", "%s=%r has no basis: the ledger derives nothing%s; findings.md L%d states %r, "
                        "which fills no cell (WORKFLOW.md 7.2: a cell the ledger does not derive is \u2014, "
                        "never filled from findings.md)"
                        % (field, shipped, " (%s)" % why if why else "", stmt[1], stmt[0]))
            elif sb:
                rep.err("S20", "%s=%r has no basis: the ledger derives nothing%s; findings.md %s, which "
                        "fills no cell" % (field, shipped, " (%s)" % why if why else "", sb))
            else:
                rep.err("S20", "%s=%r has no basis: the ledger derives nothing%s (WORKFLOW.md 7.2: a cell "
                        "the ledger does not derive is \u2014)"
                        % (field, shipped, " (%s)" % why if why else ""))
    rep.note("S20", "inference chain: %d field(s) equal the ledger derivation; %d findings statement(s) "
             "read as cross-checks, %d of them on booked cells" % (n_ledger, len(stmts), n_stmt))


# ---------------------------------------------------------------------------
# --selftest: synthetic cases for S20 / S21 / S22 (a clean case, four
# fixture shapes, and the supersession /
# log-citation forms; every number below is synthetic). Runs the whole
# validator on each fixture; the chain function must ship beside this file.
# ---------------------------------------------------------------------------

def _chain_row(vid, label, rep, status=None, printed="", **kw):
    """A values row in the README's shape for the chain fixtures: REPRODUCED on the
    half-unit leg (plain reading) by default where a port value is given, IN-PROGRESS
    where none; a DIFFERS row books vs_print_reason BUG unless told otherwise; the
    print-side companions (printed, printed_parsed, printed_decimals) are filled by
    _chain_settle from the row's earliest appearance where left empty."""
    status = status or ("REPRODUCED" if rep is not None else "IN-PROGRESS")
    row = {k: "" for k in VALUE_FIELDS}
    for k in ("reproduced", "reproduced_se_n", "tolerance", "tolerance_source", "engine_value",
              "engine_se", "printed_decimals"):
        row[k] = None
    row.update(value_id=vid, label=label, printed=printed, status=status, declares_runnable="yes",
               reproduced=rep, log_checkable="yes" if rep is not None else "no",
               logged=repr(rep) if is_num(rep) else "")
    if status == "REPRODUCED":
        row.update(reproduced_se="n/a:deterministic", reproduced_se_method="none",
                   comparison_leg="half-unit", comparison_class="plain")
    elif status == "DIFFERS":
        row.update(reproduced_se="n/a:deterministic", reproduced_se_method="none", vs_print_reason="BUG")
    elif status == "IN-PROGRESS":
        row.update(reproduced_se="pending")
    row.update(kw)
    return row


def _chain_settle(ledger):
    """Fill the print-side companions of every values row from its earliest appearance:
    `printed` (the README: the first appearance's published string) where empty, and on a
    REPRODUCED row on a numeric leg with a readable class, `printed_parsed` and
    `printed_decimals` where empty (the number and decimals this tool reads under the
    row's comparison_class; where the print admits several readings -- a unit-word print
    read as the count and as the fraction -- the one nearest the row's port value in ratio,
    the reading the comparison made); the top-level `notice` (DEFAULT_NOTICE) where the
    ledger carries none; the values rows in the order of each value's first appearance
    (S28; a stable sort, values with no appearance last, as ledger_writer.py stores them).
    Rows are left as written otherwise."""
    if isinstance(ledger, dict) and "notice" not in ledger:
        # the notice the writer writes when given none, first as the writer writes it
        items = list(ledger.items())
        ledger.clear()
        ledger["notice"] = DEFAULT_NOTICE
        ledger.update(items)
    by_val = {}
    for a in ledger.get("appearances", []):
        by_val.setdefault(a["value_id"], []).append(a)
    if isinstance(ledger.get("values"), list):
        ledger["values"].sort(key=lambda v: min((appearance_order(a) for a in by_val.get(v.get("value_id"), ())),
                                                default=(100,)))
    for v in ledger.get("values", []):
        rows = by_val.get(v["value_id"])
        if rows and not v.get("printed"):
            v["printed"] = min(rows, key=appearance_order)["published"]
        if (status_head(v.get("status")) == "REPRODUCED"
                and v.get("comparison_leg") in ("half-unit", "printed-truncation", "prose-approx",
                                                "relative-0.1pct", "port-mc-3se")
                and not (str(v.get("comparison_class") or "").startswith(("flag:", "reason:", "recorded-status")))
                and v.get("comparison_class") != "token-reading"):
            rd = print_readings(v.get("printed"), v.get("comparison_class"))
            if rd:
                val, dec, as_read = rd[-1] if v.get("comparison_class") == "percent-as-fraction" else rd[0]
                if len(rd) > 1 and is_num(v.get("reproduced")) and v["reproduced"] != 0:
                    val, dec, as_read = min((x for x in rd if x[0] != 0),
                                            key=lambda x: abs(math.log(abs(v["reproduced"] / x[0]))))
                if not v.get("printed_parsed"):
                    v["printed_parsed"] = fmt_num(val)
                if v.get("printed_decimals") is None:
                    v["printed_decimals"] = dec
    return ledger


def _drop_top_level(cd, key):
    """Remove a top-level key of a written fixture ledger (the `after` hook of a fixture)."""
    p = os.path.join(cd, "ledger", "ledger.json")
    with open(p, encoding="utf-8") as f:
        led = json.load(f)
    led.pop(key, None)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(led, f, indent=1)


def _set_top_level(cd, key, value):
    """Set a top-level key of a written fixture ledger (the `after` hook of a fixture)."""
    p = os.path.join(cd, "ledger", "ledger.json")
    with open(p, encoding="utf-8") as f:
        led = json.load(f)
    led[key] = value
    with open(p, "w", encoding="utf-8") as f:
        json.dump(led, f, indent=1)


def _write_unanchored(cd, text):
    """Write ledger/alternatives_unanchored.json beside a fixture ledger (the `after` hook)."""
    with open(os.path.join(cd, "ledger", "alternatives_unanchored.json"), "w", encoding="utf-8") as f:
        f.write(text)


def _chain_fixture(root, name, ledger, findings, db_overrides=None, gen=None):
    """Write a synthetic case; database.md = the chain function's rendering
    with `db_overrides` applied on top (the shipped-cell defects under test)."""
    cd = os.path.join(root, name)
    os.makedirs(os.path.join(cd, "ledger"))
    os.makedirs(os.path.join(cd, "card"))
    _chain_settle(ledger)
    with open(os.path.join(cd, "ledger", "ledger.json"), "w", encoding="utf-8") as f:
        json.dump(ledger, f, indent=1)
    with open(os.path.join(cd, "card", "findings.md"), "w", encoding="utf-8") as f:
        f.write(findings)
    fields, _ = gen.derive(cd)
    for k, v in (db_overrides or {}).items():
        fields[k] = v
    with open(os.path.join(cd, "card", "database.md"), "w", encoding="utf-8") as f:
        f.write(gen.render(fields))
    return cd


def _chain_selftest_ledger():
    """A ledger in the README's shape: three values (one REPRODUCED at its print, one that
    DIFFERS, one REPRODUCED at its negative print), their appearances, dropobs refit rows
    over the first, a multistart row over the third (a row over the DIFFERS value would be
    no champion: its base is no reproducing base), one timed reimplementation row over the
    first, no reformulation row."""
    val = _chain_row

    def app(vid, sec, page, seq, location, published, inferential):
        return {"appearance_id": "article_%s_p%s_%d" % (sec, page, seq), "value_id": vid,
                "doc": "article", "section": sec, "page": page, "seq": seq,
                "element": "Table 1", "location": location, "detail": "col 1", "published": published,
                "inferential": inferential}

    def alt(aid, vid, ex, variant, value, timed=None):
        row = {"alternative_id": aid, "value_id": vid, "exercise": ex, "variant": variant,
               "value": value, "seconds": None, "baseline_seconds": None, "machine": None,
               "runs": None, "statistic": None}
        if timed:
            row.update(timed)
        return row
    values = [val("t1_c1_b", "Table 1 col 1 beta", 1.2345),
              val("t1_c2_b", "Table 1 col 2 beta", 8.7654321, "DIFFERS"),
              val("t1_c3_m", "Table 1 col 3 mu", -8.7654321)]
    apps = [app("t1_c1_b", "body", "12", 1, "t1_r1_c1", "1.23", [{"stat": "SE", "printed": "(0.456)"}]),
            app("t1_c3_m", "body", "12", 2, "t1_r1_c3", "-8.77", [{"stat": "SE", "printed": "3.21"}]),
            app("t1_c2_b", "body", "13", 1, "t1_r1_c2", "-8.77", [{"stat": "SE", "printed": "3.21"}])]
    alts = [alt("dropobs_t1_c1_b_rank1", "t1_c1_b", "dropobs",
                "refit: drop obs 206 (influence rank 1)",
                1.2600),
            alt("dropobs_t1_c1_b_rank2", "t1_c1_b", "dropobs",
                "refit: drop obs 17 (influence rank 2)",
                1.2400),
            alt("multistart_t1_c3_m_champion", "t1_c3_m", "multistart",
                "10 dispersed starts; best optimum",
                55.5),
            alt("reimpl_t1_c1_b", "t1_c1_b", "reimplementation",
                "vectorised loop", 1.2345,
                {"seconds": 2.5, "baseline_seconds": 40.0, "machine": "8-core node",
                 "runs": 5, "statistic": "median"})]
    return {"values": values, "appearances": apps, "alternatives": alts}


CHAIN_SELFTEST_FINDINGS = """- **article**: 10.0000/toy.2 (Toy 2026) — Author A
- **declares_runnable**: yes — the package README declares the data sufficient
- **extension_found**: no

## Exercises
- dropobs: champion t1_c1_b, obs 206 (rank 1): 1.2345 -> 1.26, change 0.02065613608748481 (logs/dropobs_run1.log).
- multistart: champion t1_c3_m, best of 10 starts 55.5 against -8.7654321, change 7.331693 (logs/multistart_run1.log).
- reimplementation: 40.0 s -> 2.5 s, gain 16 (logs/improvement_run1.log).
- **largest_reformulation_gain**: 1 — checked; no qualifying reformulation (logs/improvement_run1.log)
"""


def chain_selftest():
    """The synthetic S20-S22 fixtures under a fresh temporary tree, removed when the run ends
    (a finally: on a pass, a failure or an exception alike); 0 when every fixture passes."""
    root = tempfile.mkdtemp(prefix="ledger_validate_selftest_")
    try:
        return _chain_selftest_under(root)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def _chain_selftest_under(root):
    gen = _chain_function(os.path.join(root, "cases", "x"))
    if gen is None:
        print("selftest: chain function gen_database_md.py not found beside this validator")
        return 2
    L = _chain_selftest_ledger
    F = CHAIN_SELFTEST_FINDINGS
    V = _chain_row
    cases = []
    folded = {}             # fixture name under str.casefold() -> the name as written
    folded_pairs = []       # two names that are one name under case folding (one directory on such a filesystem)

    def add(name, ledger, findings, overrides, expect_err, expect_warn=(), forbid=(),
            runner=validate, after=None):
        if name.casefold() in folded:
            folded_pairs.append((folded[name.casefold()], name))
            return              # the fixture is not written: its directory would be the other's
        folded[name.casefold()] = name
        cd = _chain_fixture(root, name, ledger, findings, overrides, gen)
        if after is not None:
            after(cd)          # the defect under test lives outside the card
        cases.append((name, cd, expect_err, expect_warn, forbid, runner))

    def with_row(led, value, appearance=None, alternative=None):
        led["values"].append(value)
        if appearance is not None:
            led["appearances"].append(appearance)
        if alternative is not None:
            led["alternatives"].append(alternative)
        return led

    # 1. clean: the card is the chain function's own rendering
    add("clean", L(), F, {}, expect_err=[], forbid=["S20", "S21", "S22"])
    # 1a. a range-valued `_full` cell (the README's `reproduced` row: a range under true mathematical
    #     indeterminacy; the range IS the value as computed): the chain renders `[min, max]` and S21
    #     compares endpoint by endpoint, so the card the chain renders is clean (S11 names the range on
    #     an info line); a card carrying a different range errs
    def range_full():
        led = L()
        led["values"][1]["reproduced"] = {"min": 8.7612, "max": 8.7698}
        led["values"][1]["logged"] = "8.7612..8.7698"
        return led
    add("s21_range_full_clean", range_full(), F, {}, expect_err=[], forbid=["S21", "S11"])
    add("s21_range_full_moved", range_full(), F,
        {"earliest_rundifference_alternative_full": "[8.7612, 8.7699]"},
        expect_err=["S21 earliest_rundifference_alternative_full booked '[8.7612, 8.7699]' but the chain derives '[8.7612, 8.7698]'"])
    # 1b. a zero base that did NOT move (the WORKFLOW.md 7.2 row's zero-if-no-change-relative-to-published
    #     clause): a multistart row whose reproduced value is 0 and whose alternative is 0 is a change
    #     of 0, so the finite champion stands; C5 and S21 must both accept the card the chain renders
    led = L()
    with_row(led, V("t1_c3_z", "Table 1 col 3 lambda pre", 0),
             {"appearance_id": "article_body_p13_2", "value_id": "t1_c3_z", "doc": "article",
              "section": "body", "page": "13", "seq": 2, "element": "Table 1", "location": "t1_r2_c3", "detail": "col 3",
              "published": "0.000", "inferential": [{"stat": "SE", "printed": "[0.004]"}]},
             {"alternative_id": "multistart_t1_c3_z", "value_id": "t1_c3_z", "exercise": "multistart",
              "variant": "10 dispersed starts; at the bound 0 at every landing",
              "value": 0, "seconds": None, "baseline_seconds": None, "machine": None, "runs": None,
              "statistic": None})
    add("c5_zero_base_unchanged", led, F, {}, expect_err=[], forbid=["C5", "S20", "S21", "S22"])
    # 1c. a zero base that DID move (`Inf` if `largest_multistart_published_full` is zero)
    led2 = L()
    led2["values"].append(dict(led["values"][-1]))
    led2["appearances"].append(dict(led["appearances"][-1]))
    led2["alternatives"].append(dict(led["alternatives"][-1], value=0.02))
    add("c5_zero_base_moved", led2, F.replace(
        "- multistart: champion t1_c3_m, best of 10 starts 55.5 against -8.7654321, change 7.331693 (logs/multistart_run1.log).\n",
        "- multistart: champion t1_c3_z, best of 10 starts 0.02 against a base of 0, change Inf (logs/multistart_run1.log).\n"),
        {}, expect_err=[], forbid=["C5", "S20", "S21", "S22"])
    # 1d. a leading-dot print and the status: `.228` is 0.228 at three decimals. A DIFFERS value
    #     there decides earliest_rundifference (the chain function derives `abstract`, the print
    #     verbatim in the companion cell; both values of L() agree here, t1_c2_b's print moved to
    #     8.77 and its status REPRODUCED); a REPRODUCED value whose port value is within half a
    #     unit is no member (none derives); a REPRODUCED value whose half-unit leg does NOT hold
    #     (0.276 against .228) is S12's refusal, never a member (the status is the record)
    def leading_dot_ledger(reproduced, status, **kw):
        led = L()
        for v in led["values"]:
            if v["value_id"] == "t1_c2_b":
                v.update(status="REPRODUCED", vs_print_reason="", comparison_leg="half-unit", comparison_class="plain")
        for a in led["appearances"]:
            if a["value_id"] == "t1_c2_b":
                a["published"] = "8.77"
        led["values"].append(V("t2_c1_r", "Table 2 col 1 rho", reproduced, status, log_checkable="no", logged="", **kw))
        led["appearances"].insert(0, {
            "appearance_id": "article_abstract_p1_1", "value_id": "t2_c1_r", "doc": "article",
            "section": "abstract", "page": "1", "seq": 1, "element": "text", "location": "txt_p1_l1_n1",
            "detail": "\"an elasticity of .228\"", "published": ".228", "inferential": []})
        return led
    ld_cells = {"earliest_rundifference": "abstract",
                "earliest_rundifference_published_rounded": ".228",
                "earliest_rundifference_published_inferential": "",
                "earliest_rundifference_alternative_full": "0.276"}
    add("leading_dot_decides", leading_dot_ledger(0.276, "DIFFERS"),
        F, ld_cells, expect_err=[], forbid=["C2", "S12", "S20", "S21", "S22"])
    add("leading_dot_agrees", leading_dot_ledger(0.2281, "REPRODUCED"), F,
        {"earliest_rundifference": "none", "earliest_rundifference_published_rounded": "",
         "earliest_rundifference_published_inferential": "",
         "earliest_rundifference_alternative_full": ""},
        expect_err=[], forbid=["C2", "S12", "S20", "S21", "S22"])
    add("leading_dot_leg_fails", leading_dot_ledger(0.276, "REPRODUCED"), F,
        {"earliest_rundifference": "none", "earliest_rundifference_published_rounded": "",
         "earliest_rundifference_published_inferential": "",
         "earliest_rundifference_alternative_full": ""},
        expect_err=["S12 value 't2_c1_r' reads REPRODUCED on the half-unit leg, which does not hold against the print '.228'"],
        forbid=["C2", "S20", "S21", "S22"])
    # a DIFFERS row within half a unit of its print contradicts its status (S12); the chain
    # still counts it (the status is the record) and the card it renders draws no C2 line
    add("leading_dot_differs_but_agrees", leading_dot_ledger(0.2281, "DIFFERS"), F, {},
        expect_err=["S12 value 't2_c1_r' reads DIFFERS (BUG) against the print '.228' but the port value is within half a unit"],
        forbid=["C2", "S20", "S21", "S22"])
    # 1e. a significance mark after the number is part of the printed string, never of the
    #     number (WORKFLOW.md 7.2, the `_published_rounded` row: "transcribe verbatim, significance
    #     stars included"): `.031***` is 0.031 at three decimals -- a DIFFERS value there decides
    #     the cell with the print kept verbatim, a REPRODUCED value within half a unit is no
    #     member. The same shape for a middle-dot decimal; an ambiguous middle dot and a footnote
    #     letter are prints this tool's reader refuses by class: a REPRODUCED value there carries
    #     the flag:non-numeric-print class (nothing compared, S12 quiet, none derives)
    def marked_print_ledger(published, reproduced, status, **kw):
        led = L()
        for v in led["values"]:
            if v["value_id"] == "t1_c2_b":
                v.update(status="REPRODUCED", vs_print_reason="", comparison_leg="half-unit", comparison_class="plain")
        for a in led["appearances"]:
            if a["value_id"] == "t1_c2_b":
                a["published"] = "8.77"
        led["values"].append(V("t2_c1_s", "Table 2 col 1 share", reproduced, status, log_checkable="no", logged="", **kw))
        led["appearances"].insert(0, {
            "appearance_id": "article_abstract_p1_1", "value_id": "t2_c1_s", "doc": "article",
            "section": "abstract", "page": "1", "seq": 1, "element": "text", "location": "txt_p1_l1_n1",
            "detail": "the share, starred", "published": published, "inferential": []})
        return led
    FLAGGED = dict(comparison_class="flag:non-numeric-print")
    none_cells = {"earliest_rundifference": "none", "earliest_rundifference_published_rounded": "",
                  "earliest_rundifference_published_inferential": "",
                  "earliest_rundifference_alternative_full": ""}

    def member_cells(pub, rep_):
        return {"earliest_rundifference": "abstract", "earliest_rundifference_published_rounded": pub,
                "earliest_rundifference_published_inferential": "",
                "earliest_rundifference_alternative_full": gen.fmt_num(rep_)}
    QUIET = ["C2", "S12", "S20", "S21", "S22"]
    add("starred_print_decides", marked_print_ledger(".031***", 0.000306, "DIFFERS"),
        F, member_cells(".031***", 0.000306), expect_err=[], forbid=QUIET)
    add("starred_print_agrees", marked_print_ledger(".031***", 0.0312, "REPRODUCED"), F, none_cells,
        expect_err=[], forbid=QUIET)
    add("starred_print_leg_fails", marked_print_ledger(".031***", 0.000306, "REPRODUCED"), F, none_cells,
        expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the half-unit leg, which does not hold against the print '.031***'"],
        forbid=["C2", "S20", "S21", "S22"])
    add("middle_dot_decimal_decides", marked_print_ledger("−2·45", -2.5, "DIFFERS"),
        F, member_cells("−2·45", -2.5), expect_err=[], forbid=QUIET)
    for tag, pub, rep_ in (("middle_dot_ambiguous", "1·234", 1.5),
                           ("middle_dot_signed_ambiguous", "−2·448", -2.5),
                           ("footnote_letter", "0.123a", 0.5),
                           ("middle_dot_malformed", "0·5·5", 0.55),
                           ("footnote_letter_after_marks", "0.12***a", 0.5),
                           ("bullet_dot_ambiguous", "1∙234", 1.5),
                           ("bullet_dot_malformed", "0∙5∙5", 0.55),
                           ("mult_dot_notation", "1.2 · 10^−4", 0.00013),
                           ("mult_dot_interval", "[4.44 · 10^−5,8.43 · 10^−5]", 0.00005),
                           ("mult_dot_superscript_interval", "∈ [5 · 10⁵ , 10⁶ ]", 600000.0),
                           ("unit_symbol_print", "0.01N", 0.5),
                           ("percent_sign_in_word_slot", "45 %pp", 45),
                           ("percent_sign_period", "45 %.", 45),
                           ("doubled_separator", "45--percent", 45),
                           ("comma_not_grouping", "45,0 percent", 450)):
        # a print the reader refuses by class, booked REPRODUCED under the flagged class: nothing
        # compared (S12 says so on an info line), none derives; the same print under the plain
        # class is S12's refusal (no numeric reading)
        add("flagged_%s_quiet" % tag, marked_print_ledger(pub, rep_, "REPRODUCED", **FLAGGED), F, none_cells,
            expect_err=[], forbid=QUIET)
        add("flagged_%s_plain_refused" % tag, marked_print_ledger(pub, rep_, "REPRODUCED"), F, none_cells,
            expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the half-unit leg, which does not hold against the print"],
            forbid=["C2", "S20", "S21", "S22"])
    # 1f. the other direction: a starred print under a DIFFERS status that parses and AGREES
    #     (within half a unit) contradicts the status: S12 names it; the chain still counts the
    #     DIFFERS row (the card it renders draws no C2 line)
    add("starred_print_agrees_under_differs", marked_print_ledger("−0.017***", -0.017432, "DIFFERS"),
        F, {}, expect_err=["S12 value 't2_c1_s' reads DIFFERS (BUG) against the print '−0.017***' but the port value is within half a unit"],
        forbid=["C2", "S20", "S21", "S22"])
    # 1g. the printed-truncation leg reaches a starred / middle-dot print through the one reader of
    #     the printed string (the marks dropped, the middle dot mapped): a REPRODUCED value on that
    #     leg is no member (none derives); the same value booked on the half-unit leg is S12's
    #     refusal; a scale convention that leaves the print outside every leg is a DIFFERS cell
    #     with vs_print_reason PRINTCONV
    TRUNC = dict(comparison_leg="printed-truncation", comparison_class="printconv:truncation")
    for tag, pub, rep_ in (("starred", "0.301***", 0.3019), ("middle_dot", "$44·57", 44.579),
                           ("exponent", "1.2e-3", 0.00127)):
        add("truncation_%s_leg_holds" % tag, marked_print_ledger(pub, rep_, "REPRODUCED", **TRUNC), F, none_cells,
            expect_err=[], forbid=QUIET)
        add("truncation_%s_half_unit_fails" % tag, marked_print_ledger(pub, rep_, "REPRODUCED"), F, none_cells,
            expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the half-unit leg, which does not hold"],
            forbid=["C2", "S20", "S21", "S22"])
    add("printconv_scale_is_differs", marked_print_ledger("0.0543∗∗∗", 0.00005432, "DIFFERS", vs_print_reason="PRINTCONV"),
        F, member_cells("0.0543∗∗∗", 0.00005432), expect_err=[], forbid=QUIET)
    #     the bullet operator glyph is a third encoding of the printed dot: a decimal print under it
    #     decides the cell as the middle-dot print does; a thousands print that agrees derives none
    add("bullet_dot_decimal_decides", marked_print_ledger("−2∙45", -2.5, "DIFFERS"),
        F, member_cells("−2∙45", -2.5), expect_err=[], forbid=QUIET)
    add("bullet_dot_agrees_under_differs", marked_print_ledger("−2∙45", -2.45, "DIFFERS"), F, {},
        expect_err=["S12 value 't2_c1_s' reads DIFFERS (BUG) against the print '−2∙45' but the port value is within half a unit"],
        forbid=["C2", "S20", "S21", "S22"])
    add("bullet_dot_thousands_agrees", marked_print_ledger("1∙234∙567", 1234567.0, "REPRODUCED"), F, none_cells,
        expect_err=[], forbid=QUIET)
    # 1i. plain scientific notation is a number -- the value is the float, the printed precision the
    #     place of the last mantissa digit (-2.26E-05 at seven decimals): a DIFFERS value there decides
    #     the cell; a REPRODUCED value within half a unit agrees; the typographic minus inside an
    #     exponent parses; the U+204E asterisk is a mark
    add("exponent_print_decides", marked_print_ledger("-2.26E-05", -2.27e-05, "DIFFERS"),
        F, member_cells("-2.26E-05", -2.27e-05), expect_err=[], forbid=QUIET)
    add("exponent_print_agrees", marked_print_ledger("-2.26E-05", -2.2612e-05, "REPRODUCED"), F, none_cells,
        expect_err=[], forbid=QUIET)
    add("exponent_minus_glyph_decides", marked_print_ledger("−5.72e−05", -5.9e-05, "DIFFERS"),
        F, member_cells("−5.72e−05", -5.9e-05), expect_err=[], forbid=QUIET)
    add("low_asterisk_print_decides", marked_print_ledger(".031⁎⁎", 0.000306, "DIFFERS"),
        F, member_cells(".031⁎⁎", 0.000306), expect_err=[], forbid=QUIET)
    # 1j. the two-step rounding of the README (`ROUNDING`, comparison_class `two-step-rounding`): a
    #     DIFFERS cell whose port value reaches the print only through an intermediate rounding
    #     (15.847610745 -> 15.85 -> 15.9) and lies beyond 0.1 percent of the print is consistent (S12
    #     quiet, a member: the cell derives abstract); a port value no intermediate precision carries to
    #     the print (15.8401729) is S12's refusal; one within 0.1 percent of the print (6615.847610745
    #     against 6615.9) is REPRODUCED on the relative-0.1pct leg whatever the comparison's head said
    #     (the README's comparison_leg row) and is refused as DIFFERS; the class on a DIFFERS cell booked
    #     with another reason, or on a REPRODUCED cell, is S16's
    TWO_STEP = dict(vs_print_reason="ROUNDING", comparison_class="two-step-rounding")
    add("two_step_rounding_consistent", marked_print_ledger("15.9", 15.847610745, "DIFFERS", **TWO_STEP),
        F, member_cells("15.9", 15.847610745), expect_err=[], forbid=QUIET)
    add("two_step_rounding_not_through", marked_print_ledger("15.9", 15.8401729, "DIFFERS", **TWO_STEP),
        F, member_cells("15.9", 15.8401729),
        expect_err=["S12 value 't2_c1_s' reads DIFFERS (ROUNDING) against the print '15.9' but no two-step rounding carries 15.8401729 to the print"],
        forbid=["C2", "S20", "S21", "S22"])
    add("two_step_within_relative_refused", marked_print_ledger("6615.9", 6615.847610745, "DIFFERS", **TWO_STEP),
        F, member_cells("6615.9", 6615.847610745),
        expect_err=["S12 value 't2_c1_s' reads DIFFERS (ROUNDING) against the print '6615.9' but the port value 6615.847610745 is "
                    "within 0.1 percent of the print 6615.9 on the same sign: the relative-0.1pct leg holds (the README admits it "
                    "on deterministic and stochastic ports alike, whatever the comparison's head said; a two-step rounding meets "
                    "no leg only beyond 0.1 percent) and the cell is REPRODUCED on it, never DIFFERS"],
        forbid=["C2", "S20", "S21", "S22"])
    add("two_step_class_needs_rounding_reason",
        marked_print_ledger("15.9", 15.847610745, "DIFFERS", comparison_class="two-step-rounding"),
        F, member_cells("15.9", 15.847610745),
        expect_err=[], expect_warn=["S16 1 DIFFERS cell carries comparison_class two-step-rounding beside a reason other than ROUNDING"], forbid=["C2", "S21"])
    add("two_step_class_on_reproduced_refused",
        marked_print_ledger("15.9", 15.9, "REPRODUCED", comparison_class="two-step-rounding"), F, none_cells,
        expect_err=["S16 value 't2_c1_s' comparison_class 'two-step-rounding': a REPRODUCED cell carries one of"],
        forbid=["C2", "S21"])
    # 1k. prose: a hedged percent print is read by the prose-approx leg once its hedge is dropped
    #     (within one unit of the last printed digit); the same print on the half-unit leg reads nothing
    PROSE = dict(comparison_leg="prose-approx", comparison_class="prose-approx")
    add("prose_approx_leg_holds", marked_print_ledger("about 7362 percent", 7362.4, "REPRODUCED", **PROSE), F, none_cells,
        expect_err=[], forbid=QUIET)
    add("prose_approx_leg_fails", marked_print_ledger("about 7362 percent", 7365.4, "REPRODUCED", **PROSE), F, none_cells,
        expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the prose-approx leg, which does not hold"],
        forbid=["C2", "S20", "S21", "S22"])
    add("prose_print_half_unit_fails", marked_print_ledger("about 7362.09 percent", 7362.09, "REPRODUCED"), F, none_cells,
        expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the half-unit leg, which does not hold"],
        forbid=["C2", "S20", "S21", "S22"])
    # 1k'. the unit-word readings: a plain number followed by ONE unit word of the vocabulary --
    #     percent, percentage point(s), pp, basis point(s), log point(s), standard deviation(s) --
    #     is read under the class the row names: `unit-word-stripped` (the number before the word)
    #     or `percent-as-fraction` (the number under the word's scale, for the percent, percentage-
    #     point and basis-point words); where the named leg holds under that reading the value is
    #     REPRODUCED and no member, where it fails S12 refuses; log points carry no scale; a bare
    #     noun after the number is read through `token-reading` from printed_parsed. Synthetic numbers.
    UWS = dict(comparison_class="unit-word-stripped")
    PCT = dict(comparison_class="percent-as-fraction")
    # the DIFFERS member stands beyond 0.1 percent of the print (7355.312 against 7346.27: a value within 0.1
    # percent meets the relative-0.1pct leg and is REPRODUCED, S12's refusal under differs_consistent)
    uw_member_cells = member_cells("7346.27 percent", 7355.312)
    add("unit_word_print_agrees", marked_print_ledger("7346.27 percent", 7346.268, "REPRODUCED", **UWS), F, none_cells,
        expect_err=[], forbid=QUIET)
    add("unit_word_print_agrees_under_differs", marked_print_ledger("7360.58 percent", 7360.581, "DIFFERS"), F, {},
        expect_err=["S12 value 't2_c1_s' reads DIFFERS (BUG) against the print '7360.58 percent' but the port value is within half a unit"],
        forbid=["C2", "S20", "S21", "S22"])
    add("unit_word_print_unrounded_is_member", marked_print_ledger("7346.27 percent", 7355.312, "DIFFERS"), F, uw_member_cells,
        expect_err=[], forbid=QUIET)
    add("unit_word_print_within_relative_differs_refused", marked_print_ledger("7346.27 percent", 7346.312, "DIFFERS"), F, {},
        expect_err=["S12 value 't2_c1_s' reads DIFFERS (BUG) against the print '7346.27 percent' but the port value 7346.312 is "
                    "within 0.1 percent of the print 7346.27 on the same sign: the relative-0.1pct leg holds"],
        forbid=["C2", "S20", "S21", "S22"])
    add("unit_word_print_unrounded_reproduced_refused", marked_print_ledger("7346.27 percent", 7346.312, "REPRODUCED", **UWS), F, none_cells,
        expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the half-unit leg, which does not hold against the print '7346.27 percent'"],
        forbid=["C2", "S20", "S21", "S22"])
    # the `plain` class reads a hyphen or a U+2212 minus as a true sign (the README's comparison_class row): a sign
    # flip against the port meets no numeric leg -- print -0.25, port 0.25 on the half-unit leg is refused (S12);
    # the signed port against the signed print holds; a tie at exactly half a unit meets the inclusive bound
    add("plain_sign_flip_hyphen_refused", marked_print_ledger("-0.25", 0.25, "REPRODUCED"), F, none_cells,
        expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the half-unit leg, which does not hold against the print '-0.25'"],
        forbid=["C2", "S20", "S21", "S22"])
    add("plain_sign_flip_minus_sign_refused", marked_print_ledger("\u22120.25", 0.25, "REPRODUCED"), F, none_cells,
        expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the half-unit leg, which does not hold against the print '\u22120.25'"],
        forbid=["C2", "S20", "S21", "S22"])
    add("plain_signed_print_holds", marked_print_ledger("\u22120.25", -0.2504, "REPRODUCED"), F, none_cells,
        expect_err=[], forbid=QUIET)
    # the flip on EVERY numeric leg (the README's plain-class rule: a sign flip against the port never meets
    # a numeric leg): print 0.410, port -0.41 with a port-own error of 0.3 lies within three times that error
    # by arithmetic and is refused on the port-mc-3se leg all the same, as on printed-truncation,
    # relative-0.1pct and prose-approx; and the flipped DIFFERS cell stands on every leg
    FLIP_SE = dict(reproduced_se=0.3, reproduced_se_method="mc-sd-over-seeds", reproduced_se_n=20)
    for leg, cls, pub in (("port-mc-3se", "plain", "0.410"), ("printed-truncation", "plain", "0.410"),
                          ("relative-0.1pct", "plain", "0.410"), ("half-unit", "plain", "0.410"),
                          ("prose-approx", "prose-approx", "about 0.41")):
        add("sign_flip_refused_on_%s" % leg.replace("-", "_"),
            marked_print_ledger(pub, -0.41, "REPRODUCED", comparison_leg=leg, comparison_class=cls, **FLIP_SE), F, none_cells,
            expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the %s leg, which does not hold against the print %r (%s: the "
                        "port value -0.41 is of the opposite sign to the print 0.41 " % (leg, pub, leg)],
            forbid=["C2", "S20", "S21", "S22"])
    # the bound leg reads no sign of its own (the README's bound rule: the value meets the leg when it
    # satisfies the bound as printed, in its direction and strictness): a value of the opposite sign to the
    # limit that satisfies the bound is REPRODUCED on the leg and refused as DIFFERS; an unsatisfied bound
    # is refused as REPRODUCED
    for tag, pub, parsed, shown, rep_ in (("less_than", "less than 0.05", "<0.05", "<0.05", -0.03),
                                          ("at_most", "at most 3", "<=3", "<=3.0", -2.0),
                                          ("above_negative", "above -1", ">-1", ">-1.0", 0.5)):
        add("bound_satisfied_opposite_sign_%s_holds" % tag,
            marked_print_ledger(pub, rep_, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells, expect_err=[], forbid=QUIET)
        add("bound_satisfied_opposite_sign_%s_differs_refused" % tag,
            marked_print_ledger(pub, rep_, "DIFFERS", vs_print_reason="ALGORITHM"), F, member_cells(pub, rep_),
            expect_err=["S12 value 't2_c1_s' reads DIFFERS (ALGORITHM) against the print %r but the port value %s satisfies the "
                        "printed bound %s in its direction and strictness: the bound leg holds and the cell is REPRODUCED on it, "
                        "never DIFFERS" % (pub, gen.fmt_num(rep_), shown)],
            forbid=["C2", "S20", "S21", "S22"])
    add("bound_unsatisfied_opposite_sign_refused",
        marked_print_ledger("above 1", -0.5, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=">1"),
        F, none_cells,
        expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the bound leg, which does not hold against the print 'above 1' "
                    "(bound: -0.5 >1"],
        forbid=["C2", "S20", "S21", "S22"])
    # the limit's sign on the bound leg is read through the README's minus glyphs (read_bound reads the
    # _DASH_GLYPHS set print_glyph_normal reads): a print `less than <glyph>0.05` is a bound at -0.05 under
    # each of the seven glyphs -- a port value of -0.03 does not satisfy it (REPRODUCED refused, the DIFFERS
    # twin standing) and one of -0.07 does; and a bound row's printed_parsed is checked against the print
    # as a numeric row's is: `<0.05` beside `less than -0.05` is refused (S16), under the glyphs alike
    for gname, glyph in (("hyphen", "-"), ("en_dash", "\u2013"), ("em_dash", "\u2014"), ("figure_dash", "\u2012"),
                         ("minus_sign", "\u2212"), ("modifier_minus", "\u02d7"), ("small_hyphen", "\ufe63"),
                         ("fullwidth_hyphen", "\uff0d")):
        gpub = "less than %s0.05" % glyph
        add("bound_glyph_%s_unsatisfied_reproduced_refused" % gname,
            marked_print_ledger(gpub, -0.03, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<-0.05"),
            F, none_cells,
            expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the bound leg, which does not hold against the print %r "
                        "(bound: -0.03 <-0.05" % gpub],
            forbid=["C2", "S16", "S20", "S21", "S22"])
        add("bound_glyph_%s_unsatisfied_differs_stands" % gname,
            marked_print_ledger(gpub, -0.03, "DIFFERS", vs_print_reason="ALGORITHM"), F, member_cells(gpub, -0.03),
            expect_err=[], forbid=QUIET)
        add("bound_glyph_%s_satisfied_holds" % gname,
            marked_print_ledger(gpub, -0.07, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<-0.05"),
            F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        add("bound_glyph_%s_printed_parsed_unsigned_refused" % gname,
            marked_print_ledger(gpub, -0.03, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<0.05"),
            F, none_cells,
            expect_err=["S16 value 't2_c1_s' printed_parsed '<0.05' is not the bound this tool reads from the print %r (<-0.05): "
                        "the operator and the limit as read, the sign included" % gpub],
            forbid=["C2", "S20", "S21", "S22"])
    # the recorded limit against the print's: the sign exactly (a limit of 1e-13 with its sign reversed is
    # refused; the magnitude is within 1e-12 relative to the print's limit, an exact zero exactly); a sign
    # glyph followed by spaces and then the digits is the sign (`less than – 0.05` is -0.05, so `<-0.05`
    # validates and `<0.05` is refused); a dropped leading zero and a spaced sign are read in printed_parsed
    # (`<–.05`, `< − 0.05`); a comma inside the digits is not a decimal point and the token is
    # not read (`<-0,05` is refused on the bound leg, never read as -5 or -0.05)
    add("bound_tiny_limit_sign_reversed_refused",
        marked_print_ledger("less than -0.0000000000001", -0.0000000000002, "REPRODUCED", comparison_leg="bound",
                            comparison_class="bound", printed_parsed="<0.0000000000001"),
        F, none_cells,
        expect_err=["S16 value 't2_c1_s' printed_parsed '<0.0000000000001' is not the bound this tool reads from the print "
                    "'less than -0.0000000000001' (<-1e-13): the operator and the limit as read, the sign included"],
        forbid=["C2", "S20", "S21", "S22"])
    add("bound_tiny_limit_same_sign_holds",
        marked_print_ledger("less than -0.0000000000001", -0.0000000000002, "REPRODUCED", comparison_leg="bound",
                            comparison_class="bound", printed_parsed="<-0.0000000000001"),
        F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
    add("bound_zero_limit_exact",
        marked_print_ledger("below 0", -0.01, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<0"),
        F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
    add("bound_spaced_sign_glyph_signed_parsed_holds",
        marked_print_ledger("less than \u2013 0.05", -0.07, "REPRODUCED", comparison_leg="bound", comparison_class="bound",
                            printed_parsed="<-0.05"),
        F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
    add("bound_spaced_sign_glyph_unsigned_parsed_refused",
        marked_print_ledger("less than \u2013 0.05", -0.07, "REPRODUCED", comparison_leg="bound", comparison_class="bound",
                            printed_parsed="<0.05"),
        F, none_cells,
        expect_err=["S16 value 't2_c1_s' printed_parsed '<0.05' is not the bound this tool reads from the print "
                    "'less than \u2013 0.05' (<-0.05): the operator and the limit as read, the sign included"],
        forbid=["C2", "S20", "S21", "S22"])
    add("bound_parsed_dropped_zero_read",
        marked_print_ledger("less than \u2013.05", -0.07, "REPRODUCED", comparison_leg="bound", comparison_class="bound",
                            printed_parsed="<\u2013.05"),
        F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
    add("bound_parsed_spaced_minus_sign_read",
        marked_print_ledger("less than \u2212 0.05", -0.07, "REPRODUCED", comparison_leg="bound", comparison_class="bound",
                            printed_parsed="< \u2212 0.05"),
        F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
    add("bound_parsed_decimal_comma_refused",
        marked_print_ledger("less than \u20130,05", -0.07, "REPRODUCED", comparison_leg="bound", comparison_class="bound",
                            printed_parsed="<-0,05"),
        F, none_cells,
        expect_err=["S16 value 't2_c1_s' printed_parsed '<-0,05' on the bound leg: the operator and the limit as read "
                    "(for example `<20.0`, `>=0.5`)"],
        forbid=["C2", "S20", "S21", "S22"])
    add("bound_printed_parsed_operator_refused",
        marked_print_ledger("at most 3", 2.0, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<3"),
        F, none_cells,
        expect_err=["S16 value 't2_c1_s' printed_parsed '<3' is not the bound this tool reads from the print 'at most 3' (<=3.0): "
                    "the operator and the limit as read, the sign included"],
        forbid=["C2", "S20", "S21", "S22"])
    # a sentence's comma after the limit is not part of it: the print reads, so the cross-check of
    # printed_parsed runs (a sign-reversed `<-0.05` beside `less than 0.05, and` is S16) and a DIFFERS cell
    # whose value satisfies the bound is S12, under the comma as without it
    for tag, pub in (("comma_and", "less than 0.05, and"), ("comma_so", "less than 0.05, so"), ("comma_the", "below 0.05, the")):
        add("bound_%s_sign_reversed_parsed_refused" % tag,
            marked_print_ledger(pub, -0.07, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<-0.05"),
            F, none_cells,
            expect_err=["S16 value 't2_c1_s' printed_parsed '<-0.05' is not the bound this tool reads from the print %r (<0.05): "
                        "the operator and the limit as read, the sign included" % pub],
            forbid=["C2", "S20", "S21", "S22"])
        add("bound_%s_parsed_holds" % tag,
            marked_print_ledger(pub, 0.03, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<0.05"),
            F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        add("bound_%s_differs_satisfied_refused" % tag,
            marked_print_ledger(pub, 0.03, "DIFFERS", vs_print_reason="ALGORITHM"), F, member_cells(pub, 0.03),
            expect_err=["S12 value 't2_c1_s' reads DIFFERS (ALGORITHM) against the print %r but the port value 0.03 satisfies the "
                        "printed bound <0.05 in its direction and strictness" % pub],
            forbid=["C2", "S16", "S20", "S21", "S22"])
    add("bound_comma_signed_limit_read",
        marked_print_ledger("less than \u20130.05, respectively", -0.07, "REPRODUCED", comparison_leg="bound", comparison_class="bound",
                            printed_parsed="<0.05"),
        F, none_cells,
        expect_err=["S16 value 't2_c1_s' printed_parsed '<0.05' is not the bound this tool reads from the print "
                    "'less than \u20130.05, respectively' (<-0.05): the operator and the limit as read, the sign included"],
        forbid=["C2", "S20", "S21", "S22"])
    # `no less than` and `not less than` are >= (never <): a port value below the limit is refused on the leg,
    # and the recorded `>=0.05` is the print's bound (no S16)
    for tag, pub, parsed, shown in (("no_less_than", "no less than 0.05", ">=0.05", ">=0.05"), ("not_less_than", "not less than 3", ">=3", ">=3.0"),
                                    ("no_more_than", "no more than 0.5", "<=0.5", "<=0.5"), ("not_more_than", "not more than 3", "<=3", "<=3.0")):
        rep_ = 0.03 if ">" in parsed else 4.0
        add("bound_%s_unsatisfied_refused" % tag,
            marked_print_ledger(pub, rep_, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells,
            expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the bound leg, which does not hold against the print %r "
                        "(bound: %s %s" % (pub, gen.fmt_num(rep_), shown)],
            forbid=["C2", "S16", "S20", "S21", "S22"])
        add("bound_%s_short_phrase_operator_refused" % tag,
            marked_print_ledger(pub, rep_, "REPRODUCED", comparison_leg="bound", comparison_class="bound",
                                printed_parsed=parsed.replace("=", "")),
            F, none_cells,
            expect_err=["S16 value 't2_c1_s' printed_parsed %r is not the bound this tool reads from the print %r (%s): "
                        "the operator and the limit as read, the sign included" % (parsed.replace("=", ""), pub, shown)],
            forbid=["C2", "S20", "S21", "S22"])
    # an exponent is part of the limit: `<1e-13` beside `less than 1e-13` is the print's bound and a port value of
    # 1e-14 holds; `<1` (the significand) is refused as the recorded bound
    add("bound_exponent_parsed_holds",
        marked_print_ledger("less than 1e-13", 1e-14, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<1e-13"),
        F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
    add("bound_exponent_significand_parsed_refused",
        marked_print_ledger("less than 1e-13", 1e-14, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<1"),
        F, none_cells,
        expect_err=["S16 value 't2_c1_s' printed_parsed '<1' is not the bound this tool reads from the print 'less than 1e-13' (<1e-13): "
                    "the operator and the limit as read, the sign included"],
        forbid=["C2", "S20", "S21", "S22"])
    add("bound_exponent_differs_unsatisfied_stands",
        marked_print_ledger("below 1e-5", 0.5, "DIFFERS", vs_print_reason="ALGORITHM"), F, member_cells("below 1e-5", 0.5),
        expect_err=[], forbid=["C2", "S12", "S16", "S20", "S21", "S22"])
    add("bound_exponent_differs_inside_refused",
        marked_print_ledger("below 1e-5", 0.000001, "DIFFERS", vs_print_reason="ALGORITHM"), F, member_cells("below 1e-5", 0.000001),
        expect_err=["S12 value 't2_c1_s' reads DIFFERS (ALGORITHM) against the print 'below 1e-5' but the port value 1e-06 satisfies the "
                    "printed bound <1e-05 in its direction and strictness"],
        forbid=["C2", "S16", "S20", "S21", "S22"])
    # before the limit's digits only the README's seven minus glyphs, `-`, `+` and a space are admitted (a
    # whitelist); any other character there makes the print unreadable as a bound: no reading of the print is
    # held against printed_parsed or against a DIFFERS cell (never a positive limit, under which `<-0.05` would be
    # refused and DIFFERS 0.03 would be S12), sampled over the sign-like characters outside the set
    for gname, glyph in (("hyphen_u2010", "\u2010"), ("nb_hyphen_u2011", "\u2011"), ("superscript_minus_u207b", "\u207b"),
                         ("small_em_dash_ufe58", "\ufe58"), ("horizontal_bar_u2015", "\u2015"), ("subscript_minus_u208b", "\u208b"),
                         ("heavy_minus_u2796", "\u2796"), ("hyphen_bullet_u2043", "\u2043"),
                         ("vertical_em_dash_ufe31", "\ufe31"), ("vertical_en_dash_ufe32", "\ufe32"), ("two_em_dash_u2e3a", "\u2e3a"),
                         ("three_em_dash_u2e3b", "\u2e3b"), ("nb_space_u00a0", "\u00a0"), ("tilde", "~")):
        gpub = "less than %s0.05" % glyph
        add("bound_unread_glyph_%s_parsed_stands" % gname,
            marked_print_ledger(gpub, -0.07, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<-0.05"),
            F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        add("bound_unread_glyph_%s_differs_stands" % gname,
            marked_print_ledger(gpub, 0.03, "DIFFERS", vs_print_reason="ALGORITHM"), F, member_cells(gpub, 0.03),
            expect_err=[], forbid=["C2", "S12", "S16", "S20", "S21", "S22"])
    def differs_cells(pub, rep_):
        # the cells a DIFFERS cell derives: the chain anchors earliest_rundifference on a print that states a
        # number (the stated-number rule) and derives none on one that does not
        return member_cells(pub, rep_) if gen.states_a_number(pub) == "digits" else none_cells
    # the word form read by its grammar `[negation [to] [be | being | been] [adverb [adverb]]] [inclusion] operator-phrase
    # [or equal to] limit`: a negation reads the complement and an inclusion mark makes a strict phrase inclusive, so the recorded operator must
    # be the one the grammar reads (the reversed or the strict one is S16), and a port value on the wrong side
    # of the limit is refused on the leg (S12) while one on the right side holds
    for tag, pub, parsed, wrong, rep_ok, rep_bad in (
            ("not_greater_than", "not greater than 0.05", "<=0.05", ">0.05", 0.05, 0.07),
            ("no_larger_than", "no larger than 0.05", "<=0.05", ">0.05", 0.03, 0.06),
            ("does_not_exceed", "does not exceed 0.05", "<=0.05", ">0.05", 0.05, 0.07),
            ("not_above", "not above 0.05", "<=0.05", ">0.05", 0.03, 0.06),
            ("not_over", "not over 0.05", "<=0.05", ">0.05", 0.03, 0.06),
            ("not_below", "not below 10", ">=10", "<10", 10.0, 9.0),
            ("no_fewer_than", "no fewer than 10", ">=10", "<10", 12.0, 9.0),
            ("not_smaller_than", "not smaller than 10", ">=10", "<10", 10.0, 9.0),
            ("not_under", "not under 10", ">=10", "<10", 12.0, 9.0),
            ("less_than_or_equal_to", "less than or equal to 0.05", "<=0.05", "<0.05", 0.05, 0.06),
            ("at_or_below", "at or below 0.05", "<=0.05", "<0.05", 0.05, 0.06),
            ("greater_than_or_equal_to", "greater than or equal to 10", ">=10", ">10", 10.0, 9.0),
            ("at_or_above", "at or above 10", ">=10", ">10", 10.0, 9.0),
            ("not_less_than_or_equal_to", "not less than or equal to 3", ">3", ">=3", 4.0, 3.0)):
        shown = parsed.replace("10", "10.0") if parsed.endswith("10") else parsed.replace("3", "3.0")
        add("bound_grammar_%s_parsed_holds" % tag,
            marked_print_ledger(pub, rep_ok, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        add("bound_grammar_%s_unsatisfied_refused" % tag,
            marked_print_ledger(pub, rep_bad, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells,
            expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the bound leg, which does not hold against the print %r "
                        "(bound: %s %s" % (pub, gen.fmt_num(rep_bad), parsed)],
            forbid=["C2", "S16", "S20", "S21", "S22"])
        add("bound_grammar_%s_wrong_operator_refused" % tag,
            marked_print_ledger(pub, rep_ok, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=wrong),
            F, none_cells,
            expect_err=["S16 value 't2_c1_s' printed_parsed %r is not the bound this tool reads from the print %r (%s): "
                        "the operator and the limit as read, the sign included" % (wrong, pub, shown)],
            forbid=["C2", "S20", "S21", "S22"])
        add("bound_grammar_%s_differs_satisfied_refused" % tag,
            marked_print_ledger(pub, rep_ok, "DIFFERS", vs_print_reason="ALGORITHM"), F, differs_cells(pub, rep_ok),
            expect_err=["S12 value 't2_c1_s' reads DIFFERS (ALGORITHM) against the print %r but the port value %s satisfies the "
                        "printed bound %s in its direction and strictness" % (pub, gen.fmt_num(rep_ok), shown)],
            forbid=["C2", "S16", "S20", "S21", "S22"])
    # a power of ten after the digits is read whole as the limit (never the significand): `<1e-05` beside
    # `less than 10⁻⁵`, `10<sup>-5</sup>`, `10 ^ -5`, `1 × 10^-5` or `3 x 10^-4` is the print's bound and a
    # port value under it holds; `<10` or `<1` (the significand) is refused as the recorded bound, and a DIFFERS
    # cell whose value satisfies the bound is S12
    for tag, pub, parsed, shown, sig in (("unicode_superscript", "less than 10\u207b\u2075", "<1e-5", "<1e-05", "<10"),
                                         ("unicode_superscript_13", "below 10\u207b\u00b9\u00b3", "<1e-13", "<1e-13", "<10"),
                                         ("html_superscript", "less than 10<sup>-5</sup>", "<1e-5", "<1e-05", "<10"),
                                         ("caret_spaced", "less than 10 ^ -5", "<1e-5", "<1e-05", "<10"),
                                         ("times_caret", "less than 1 \u00d7 10^-5", "<1e-5", "<1e-05", "<1"),
                                         ("x_caret", "below 3 x 10^-4", "<3e-4", "<0.0003", "<3")):
        add("bound_power_%s_parsed_holds" % tag,
            marked_print_ledger(pub, 1e-14, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        add("bound_power_%s_significand_parsed_refused" % tag,
            marked_print_ledger(pub, 1e-14, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=sig),
            F, none_cells,
            expect_err=["S16 value 't2_c1_s' printed_parsed %r is not the bound this tool reads from the print %r (%s): "
                        "the operator and the limit as read, the sign included" % (sig, pub, shown)],
            forbid=["C2", "S20", "S21", "S22"])
        add("bound_power_%s_differs_satisfied_refused" % tag,
            marked_print_ledger(pub, 1e-14, "DIFFERS", vs_print_reason="ALGORITHM"), F, differs_cells(pub, 1e-14),
            expect_err=["S12 value 't2_c1_s' reads DIFFERS (ALGORITHM) against the print %r but the port value 1e-14 satisfies the "
                        "printed bound %s in its direction and strictness" % (pub, shown)],
            forbid=["C2", "S16", "S20", "S21", "S22"])
    # a run after the digits that is no power of ten (`10−5` with U+2212, `10-5`) leaves the print unread: no
    # reading is held against printed_parsed (never the significand 10, under which `<1e-5` would be S16
    # and a DIFFERS 5.0 would be S12)
    for tag, pub in (("minus_sign_run", "less than 10\u22125"), ("hyphen_run", "less than 10-5")):
        add("bound_unread_%s_parsed_stands" % tag,
            marked_print_ledger(pub, 1e-6, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<1e-5"),
            F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        add("bound_unread_%s_differs_stands" % tag,
            marked_print_ledger(pub, 5.0, "DIFFERS", vs_print_reason="ALGORITHM"), F, member_cells(pub, 5.0),
            expect_err=[], forbid=["C2", "S12", "S16", "S20", "S21", "S22"])
    # a limit outside the double's range is refused, in the print and in printed_parsed alike: `less than 1e400`
    # is not read (no S16 against a finite recorded limit, no S12 on a DIFFERS cell), and `<1e400` or `<1e-400`
    # recorded on the bound leg is refused as the operator and the limit as read
    for tag, pub, parsed in (("overflow", "less than 1e400", "<1e300"), ("underflow", "less than 1e-400", "<1e-300")):
        add("bound_%s_print_unread_parsed_stands" % tag,
            marked_print_ledger(pub, 1e-301 if tag == "underflow" else 1.0, "REPRODUCED", comparison_leg="bound",
                                comparison_class="bound", printed_parsed=parsed),
            F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        add("bound_%s_print_unread_differs_stands" % tag,
            marked_print_ledger(pub, 1.0, "DIFFERS", vs_print_reason="ALGORITHM"), F, member_cells(pub, 1.0),
            expect_err=[], forbid=["C2", "S12", "S16", "S20", "S21", "S22"])
    for tag, parsed in (("overflow", "<1e400"), ("underflow", "<1e-400")):
        add("bound_%s_parsed_refused" % tag,
            marked_print_ledger("less than 0.05", 0.03, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells,
            expect_err=["S16 value 't2_c1_s' printed_parsed %r on the bound leg: the operator and the limit as read "
                        "(for example `<20.0`, `>=0.5`)" % parsed],
            forbid=["C2", "S20", "S21", "S22"])
    # the symbol form with a sentence's comma after the limit: `<1e-13,` reads 1e-13, so the cross-check runs
    # (a sign-reversed recorded bound is S16) and the recorded `<1e-13` is the print's bound
    add("bound_symbol_comma_exponent_parsed_holds",
        marked_print_ledger("<1e-13,", 1e-14, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<1e-13"),
        F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
    add("bound_symbol_comma_exponent_sign_reversed_refused",
        marked_print_ledger("<1e-13,", -1e-14, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<-1e-13"),
        F, none_cells,
        expect_err=["S16 value 't2_c1_s' printed_parsed '<-1e-13' is not the bound this tool reads from the print '<1e-13,' (<1e-13): "
                    "the operator and the limit as read, the sign included"],
        forbid=["C2", "S20", "S21", "S22"])
    # two bound phrases each with a limit are a range, not a bound: the print is unread (no S16 against the
    # recorded bound, no S12 on a DIFFERS cell inside the range); a bound phrase with no limit beside one with
    # a limit reads the one with the limit (`above the mean but below 0.10` is `<0.1`: `>0.1` is S16, a DIFFERS
    # 0.03 is S12)
    add("bound_two_phrases_range_parsed_stands",
        marked_print_ledger("at least 3 and at most 5", 4.0, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=">=3"),
        F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
    add("bound_two_phrases_range_differs_stands",
        marked_print_ledger("at least 3 and at most 5", 4.0, "DIFFERS", vs_print_reason="ALGORITHM"), F, differs_cells("at least 3 and at most 5", 4.0),
        expect_err=[], forbid=["C2", "S12", "S16", "S20", "S21", "S22"])
    add("bound_phrase_without_limit_beside_one_with_parsed_holds",
        marked_print_ledger("above the mean but below 0.10", 0.03, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<0.1"),
        F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
    add("bound_phrase_without_limit_beside_one_with_reversed_refused",
        marked_print_ledger("above the mean but below 0.10", 0.3, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=">0.1"),
        F, none_cells,
        expect_err=["S16 value 't2_c1_s' printed_parsed '>0.1' is not the bound this tool reads from the print "
                    "'above the mean but below 0.10' (<0.1): the operator and the limit as read, the sign included"],
        forbid=["C2", "S20", "S21", "S22"])
    add("bound_phrase_without_limit_beside_one_with_differs_satisfied_refused",
        marked_print_ledger("above the mean but below 0.10", 0.03, "DIFFERS", vs_print_reason="ALGORITHM"), F, differs_cells("above the mean but below 0.10", 0.03),
        expect_err=["S12 value 't2_c1_s' reads DIFFERS (ALGORITHM) against the print 'above the mean but below 0.10' but the port value 0.03 "
                    "satisfies the printed bound <0.1 in its direction and strictness"],
        forbid=["C2", "S16", "S20", "S21", "S22"])
    # the limit read whole under the number reader's forms, and the recorded bound checked against it: thousands
    # groups joined by a space (`fewer than 1 200` is 1200: a correct `<1200` is not S16, `<1` -- the first group --
    # is, and a DIFFERS 900 is S12); a trailing point before the exponent letter (`at most 1.e-3` is 0.001: `<=1e-3`
    # is not S16, `<=1` is); a negation or an inclusion in a form the grammar admits (`doesn't exceed 5`, `could not
    # be above 5`, `is not strictly less than 5`, `equal to or less than 5`: the recorded operator is the grammar's,
    # the reversed or the strict one is S16, a value on the wrong side is S12)
    for tag, pub, parsed, wrong, rep_ok, rep_bad in (
            ("thousands_space", "fewer than 1 200", "<1200", "<1", 900.0, 1300.0),
            ("thousands_thin_space", "fewer than 1\u2009200", "<1200", "<1", 900.0, 1300.0),
            ("thousands_nnbsp", "less than 12\u202f345.6", "<12345.6", "<12", 900.0, 13000.0),
            ("trailing_point_exponent", "at most 1.e-3", "<=1e-3", "<=1", 0.0005, 0.002),
            ("trailing_point_capital_exponent", "below 5.E3", "<5000", "<5", 900.0, 6000.0),
            ("contraction_doesnt_exceed", "doesn't exceed 5", "<=5", ">5", 5.0, 6.0),
            ("contraction_cant_exceed", "can't exceed 5", "<=5", ">5", 5.0, 6.0),
            ("contraction_isnt_above", "isn't above 5", "<=5", ">5", 5.0, 6.0),
            ("could_not_be_above", "could not be above 5", "<=5", ">5", 5.0, 6.0),
            ("is_not_strictly_less_than", "is not strictly less than 5", ">=5", "<5", 5.0, 4.0),
            ("not_significantly_greater_than", "not significantly greater than 5", "<=5", ">5", 5.0, 6.0),
            ("not_quite_less_than", "not quite less than 5", ">=5", "<5", 5.0, 4.0),
            ("equal_to_or_less_than", "equal to or less than 5", "<=5", "<5", 5.0, 6.0),
            ("equal_or_less_than", "equal or less than 5", "<=5", "<5", 5.0, 6.0),
            ("equal_to_or_below", "equal to or below 5", "<=5", "<5", 5.0, 6.0),
            ("equal_to_or_greater_than", "equal to or greater than 5", ">=5", ">5", 5.0, 4.0),
            ("equal_or_above", "equal or above 5", ">=5", ">5", 5.0, 4.0)):
        pb = read_bound(pub)
        shown = "%s%s" % (pb[0], gen.fmt_num(pb[1]))
        add("bound_form_%s_parsed_holds" % tag,
            marked_print_ledger(pub, rep_ok, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        add("bound_form_%s_unsatisfied_refused" % tag,
            marked_print_ledger(pub, rep_bad, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells,
            expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the bound leg, which does not hold against the print %r "
                        "(bound: %s %s" % (pub, gen.fmt_num(rep_bad), shown)],
            forbid=["C2", "S16", "S20", "S21", "S22"])
        add("bound_form_%s_wrong_parsed_refused" % tag,
            marked_print_ledger(pub, rep_ok, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=wrong),
            F, none_cells,
            expect_err=["S16 value 't2_c1_s' printed_parsed %r is not the bound this tool reads from the print %r (%s): "
                        "the operator and the limit as read, the sign included" % (wrong, pub, shown)],
            forbid=["C2", "S20", "S21", "S22"])
        add("bound_form_%s_differs_satisfied_refused" % tag,
            marked_print_ledger(pub, rep_ok, "DIFFERS", vs_print_reason="ALGORITHM"), F, differs_cells(pub, rep_ok),
            expect_err=["S12 value 't2_c1_s' reads DIFFERS (ALGORITHM) against the print %r but the port value %s satisfies the "
                        "printed bound %s in its direction and strictness" % (pub, gen.fmt_num(rep_ok), shown)],
            forbid=["C2", "S16", "S20", "S21", "S22"])
    # after a whole limit a trailer is anything that is not a second limit, and never unreads it: beside `less than
    # 0.05***`, `at most 3\u2020`, a closing quote, `?`,
    # `/`, `pp`, `pp.`, `;`, `:`, an em dash used as punctuation, an en dash after a space, a citation, a count, a
    # level, a year, a column, a footnote mark, a bracketed number, `e.g.` and a hyphenated unit word, a DIFFERS
    # value that satisfies the bound is S12 and a sign-reversed recorded bound is S16, as without the trailer
    for tag, pub, parsed, rev, rep_, shown in (
            ("stars", "less than 0.05***", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("dagger", "at most 3\u2020", "<=3", "<=-3", 2.0, "<=3.0"),
            ("closing_quote", "less than 0.05\u201d", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("apostrophe", "less than 0.05'", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("question_mark", "less than 0.05?", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("slash", "less than 0.05/", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("pp_joined", "less than 0.05pp", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("pp_point", "less than 0.05 pp.", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("semicolon", "less than 0.05;", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("colon", "less than 0.05:", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("em_dash_punctuation", "less than 0.05\u2014the", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("en_dash_punctuation", "less than 0.05 \u2013 the", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("table_citation", "less than 0.05 (Table 2)", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("column_count", "less than 0.05 in 3 of 4 columns", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("level", "less than 0.05 at the 5% level", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("year", "less than 0.05 in 2019", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("column", "less than 0.05 in column 2", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("footnote_mark", "less than 0.05\u00b9", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("bracketed_citation", "below 0.10 [12]", "<0.1", "<-0.1", 0.03, "<0.1"),
            ("of_the_count", "at most 3 of the 12", "<=3", "<=-3", 2.0, "<=3.0"),
            ("e_g", "less than 0.05 e.g. in", "<0.05", "<-0.05", 0.03, "<0.05"),
            ("hyphenated_unit_word", "at most 3 x-axis units", "<=3", "<=-3", 2.0, "<=3.0"),
            ("symbol_table_citation", "<0.05 (Table 2)", "<0.05", "<-0.05", 0.03, "<0.05")):
        add("bound_trailer_%s_differs_satisfied_refused" % tag,
            marked_print_ledger(pub, rep_, "DIFFERS", vs_print_reason="ALGORITHM"), F, differs_cells(pub, rep_),
            expect_err=["S12 value 't2_c1_s' reads DIFFERS (ALGORITHM) against the print %r but the port value %s satisfies the "
                        "printed bound %s in its direction and strictness" % (pub, gen.fmt_num(rep_), shown)],
            forbid=["C2", "S16", "S20", "S21", "S22"])
        add("bound_trailer_%s_parsed_holds" % tag,
            marked_print_ledger(pub, rep_, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        add("bound_trailer_%s_sign_reversed_parsed_refused" % tag,
            marked_print_ledger(pub, -rep_, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=rev),
            F, none_cells,
            expect_err=["S16 value 't2_c1_s' printed_parsed %r is not the bound this tool reads from the print %r (%s): "
                        "the operator and the limit as read, the sign included" % (rev, pub, shown)],
            forbid=["C2", "S20", "S21", "S22"])
    # a print the reader does not read whole reads nothing, never a part of it: an exponent followed by a caret
    # (`below 10e2^-5`, never 1e-5 or 100), a space before the minus (`less than 10 \u22125`, `10 ** -5`, `10 to the
    # -5`, never the base 10), a comma group with a leading zero (`less than 0,001`, never 1), a thousands group that is not three
    # digits (`less than 1 20`, never 1) and two limits in a mixture of word and symbol forms (`at least 3 and <5`,
    # `less than 0.05 and 0.01, respectively`, never the first) -- no reading is held against printed_parsed and a
    # DIFFERS cell inside the part that was read stands
    for tag, pub, parsed, rep_ in (("exponent_then_caret", "below 10e2^-5", "<1e-5", 1e-6),
                                   ("exponent_then_caret_underflow", "below 10e-400^2", "<100", 5.0),
                                   ("space_before_minus", "less than 10 \u22125", "<10", 5.0),
                                   ("double_star_power", "less than 10 ** -5", "<10", 5.0),
                                   ("to_the_power", "less than 10 to the -5", "<10", 5.0),
                                   ("decimal_comma_three", "less than 0,001", "<0.001", 0.0005),
                                   ("decimal_comma_fifty", "less than 0,050", "<0.05", 0.03),
                                   ("short_group", "less than 1 20", "<1", 0.5),
                                   ("word_and_symbol_limits", "at least 3 and <5", ">=3", 4.0),
                                   ("two_limits_respectively", "less than 0.05 and 0.01, respectively", "<0.05", 0.03),
                                   ("conjunction_bare_number", "less than 0.05 and 0.01", "<0.05", 0.03),
                                   ("comma_then_phrase", "less than 0.05, below 0.01", "<0.05", 0.03),
                                   ("worded_second_limit", "above 2 and below nine", ">2", 3.0),
                                   ("worded_power", "under 10 to the minus seventh", "<10", 5.0),
                                   ("en_dash_compound", "more than 2\u2013fold", ">2", 3.0),
                                   ("hyphen_compound", "more than 2-fold", ">2", 3.0),
                                   ("between_range", "between 3 and less than 5", "<5", 4.0),
                                   ("whether_or_not", "whether or not above 0.05", "<=0.05", 0.03),
                                   ("leading_zero_comma_group", "less than 01,200", "<1200", 900.0),
                                   ("four_digit_comma_group", "less than 1,2345", "<1.2345", 1.0),
                                   ("mis_spaced_exponent", "less than 5 e-3", "<0.005", 0.001),
                                   ("signed_power_other_base", "less than 5\u207b\u00b2", "<0.04", 0.01)):
        add("bound_unread_%s_parsed_stands" % tag,
            marked_print_ledger(pub, rep_, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        add("bound_unread_%s_differs_stands" % tag,
            marked_print_ledger(pub, rep_, "DIFFERS", vs_print_reason="ALGORITHM"), F, differs_cells(pub, rep_),
            expect_err=[], forbid=["C2", "S12", "S16", "S20", "S21", "S22"])
    # a second number anywhere after a whole limit, in any form and after any connective, and a negation marker the
    # grammar does not consume, before or after the phrase: the print reads nothing, so a correct recorded bound stands
    # with no S16 (`<0.05` beside `less than 1 in 20`, `<=5` beside `none exceed 5`) and a DIFFERS value that satisfies
    # the first limit alone stands with no S12 (0.5 beside `less than 1 in 20`, 0.04 beside the comma list, 1.5 beside
    # `2 times 10^-5`, 6 beside `none exceed 5`): a rate, `times`, a power in any wording, a connective outside and /
    # or / but, a comma list, a range, a later conjunction, the symbol form beside a word phrase, a worded number, the
    # power words `squared` and `cubed`, an exponent letter joined to the digits, and the markers `none`, `fails`,
    # `failed`, `unable`, `doesnt`, `isnt`, `rarely`, `scarcely`, `seldom`, `unlikely`, a marker outside a bracketed
    # group the phrase stands in, and `in no case` / `in none of` after the limit
    for tag, pub, parsed, rep_ok, rep_differs in (
            ("rate_in", "less than 1 in 20", "<0.05", 0.025, 0.5),
            ("rate_in_thousands", "fewer than 1 in 1,000", "<0.001", 0.0005, 0.5),
            ("rate_per", "below 1 per 1,000", "<0.001", 0.0005, 0.5),
            ("rate_out_of", "less than 1 out of 20", "<0.05", 0.025, 0.5),
            ("rate_per_hundred_thousand", "under 5 per 100,000", "<5e-5", 2.5e-05, 4.0),
            ("times_power", "less than 2 times 10^-5", "<2e-5", 1e-05, 1.5),
            ("raised_to", "under 10 raised to -5", "<1e-5", 5e-06, 5.0),
            ("raised_to_the_power", "under 10 raised to the power -5", "<1e-5", 5e-06, 5.0),
            ("to_minus", "under 10 to minus 5", "<1e-5", 5e-06, 5.0),
            ("to_power", "under 10 to power -5", "<1e-5", 5e-06, 5.0),
            ("times_to_the", "less than 1 times 10 to the -5", "<1e-5", 5e-06, 0.5),
            ("ampersand", "less than 0.05 & 0.01", "<0.05", 0.025, 0.03),
            ("and_or", "less than 0.05 and/or 0.01", "<0.05", 0.025, 0.03),
            ("nor_number", "less than 0.05 nor 0.01", "<0.05", 0.025, 0.03),
            ("plus_number", "less than 0.05 plus 0.01", "<0.05", 0.025, 0.03),
            ("versus", "less than 0.05 versus 0.10", "<0.05", 0.025, 0.03),
            ("vs_point", "less than 0.05 vs. 0.10", "<0.05", 0.025, 0.03),
            ("to_number", "less than 0.05 to 0.10", "<0.05", 0.025, 0.03),
            ("through_number", "less than 0.05 through 0.10", "<0.05", 0.025, 0.03),
            ("ampersand_symbol", "at least 3 & <5", ">=3", 6.0, 4.0),
            ("while_symbol", "at least 3 while <5", ">=3", 6.0, 4.0),
            ("bracketed_and_symbol", "at least 3 (and <5)", ">=3", 6.0, 4.0),
            ("to_range_short", "at most 3 to 4", "<=3", 1.5, 2.0),
            ("comma_list", "less than 0.05, 0.01 and 0.001", "<0.05", 0.025, 0.04),
            ("comma_pair", "less than 0.05, 0.01", "<0.05", 0.025, 0.04),
            ("to_range_percent", "less than 5 to 10 percent", "<5", 2.5, 4.0),
            ("through_range", "below 5 through 10", "<5", 2.5, 4.0),
            ("plus_minus", "less than 5 \u00b1 1", "<5", 2.5, 4.0),
            ("later_conjunction", "less than 0.05 for men and 0.10 for women", "<0.05", 0.025, 0.03),
            ("citation_then_conjunction", "less than 0.05 (Table 2) and <0.01", "<0.05", 0.025, 0.03),
            ("symbol_while_phrase", "<0.05 while above 0.01", "<0.05", 0.025, 0.03),
            ("and_minus_worded", "less than 5 and minus three", "<5", 2.5, 4.0),
            ("and_a_half", "less than 5 and a half", "<5", 2.5, 4.0),
            ("percent_and_symbol", "below 5 percent and <3", "<5", 2.5, 4.0),
            ("squared", "less than 10 squared", "<100", 50.0, 50.0),
            ("cubed", "less than 10 cubed", "<1000", 500.0, 50.0),
            ("exponent_letter_joined", "less than 1es", "<1", 0.5, 0.5),
            ("none_exceed", "none exceed 5", "<=5", 2.5, 6.0),
            ("none_of_exceeds", "none of the estimates exceeds 5", "<=5", 2.5, 6.0),
            ("fails_to_exceed", "fails to exceed 5", "<=5", 2.5, 6.0),
            ("failed_to_exceed", "failed to exceed 5", "<=5", 2.5, 6.0),
            ("unable_to_exceed", "unable to exceed 5", "<=5", 2.5, 6.0),
            ("doesnt_no_apostrophe", "doesnt exceed 5", "<=5", 2.5, 6.0),
            ("isnt_no_apostrophe", "isnt above 5", "<=5", 2.5, 6.0),
            ("rarely_above", "rarely above 5", "<=5", 2.5, 6.0),
            ("scarcely_above", "scarcely above 5", "<=5", 2.5, 6.0),
            ("seldom_above", "seldom above 5", "<=5", 2.5, 6.0),
            ("unlikely_to_exceed", "unlikely to exceed 5", "<=5", 2.5, 6.0),
            ("not_bracketed_phrase", "not (above 7)", "<=7", 3.5, 8.0),
            ("not_bracketed_adverb", "not [strictly] above 7", "<=7", 3.5, 8.0),
            ("in_no_case_after", "exceeds 5 in no case", "<=5", 2.5, 6.0),
            ("in_none_of_after", "above 0.05 in none of the specifications", "<=0.05", 0.025, 0.06),
            # a second limit inside a citation's designator list (reference word, designator, conjunction, number,
            # reference word): the print reads nothing, never the first limit
            ("citation_list_second_limit_table", "less than 5 in Table 2 and 7 in Table 3", "<5", 2.5, 4.0),
            ("citation_list_second_limit_column", "below 10 in column 1 and 20 in column 2", "<10", 5.0, 8.0),
            ("citation_list_second_limit_model", "less than 5 in model 1 and 3.5 in model 2", "<5", 2.5, 4.0),
            ("citation_list_second_limit_panel", "at most 3 in Panel A and 4 in Panel B", "<=3", 1.5, 2.0),
            ("citation_list_second_limit_dashed_range", "less than 5 in columns 1-3 and 8 in column 4", "<5", 2.5, 4.0),
            # the markers `nothing`, `nowhere`, `nobody` and its possessive, `zero` and a bare `0`, `impossible`,
            # `refuses`, `declined`, `lacks`, `denies`, `few`, `nevermore`, `false`, `nary`, before the phrase or after
            # the limit, and an unconsumed contraction under the apostrophe glyphs U+FF07, U+02B9, U+201B, U+02BB
            ("nothing_above", "nothing above 5", "<=5", 2.5, 6.0), ("nowhere_above", "nowhere above 5", "<=5", 2.5, 6.0),
            ("nobody_above", "nobody above 5", "<=5", 2.5, 6.0), ("nobodys_estimate_exceeds", "nobody's estimate exceeds 5", "<=5", 2.5, 6.0),
            ("zero_estimates_exceed", "zero estimates exceed 5", "<=5", 2.5, 6.0), ("bare_zero_estimates_above", "0 estimates above 5", "<=5", 2.5, 6.0),
            ("impossible_to_exceed", "impossible to exceed 5", "<=5", 2.5, 6.0), ("refuses_to_exceed", "refuses to exceed 5", "<=5", 2.5, 6.0),
            ("declined_to_exceed", "declined to exceed 5", "<=5", 2.5, 6.0), ("lacks_estimates_above", "lacks estimates above 5", "<=5", 2.5, 6.0),
            ("denies_being_above", "denies being above 5", "<=5", 2.5, 6.0), ("in_few_cases_after", "exceeds 5 in few cases", "<=5", 2.5, 6.0),
            ("nowhere_after", "exceeds 5 nowhere", "<=5", 2.5, 6.0), ("nevermore_after", "exceeds 5 nevermore", "<=5", 2.5, 6.0),
            ("is_false_after", "above 5 is false", "<=5", 2.5, 6.0), ("nowhere_in_sample_after", "above 0.05 nowhere in the sample", "<=0.05", 0.025, 0.06),
            ("for_nobody_after", "above 0.05 for nobody", "<=0.05", 0.025, 0.06), ("nary_a_case_after", "above 0.05 in nary a case", "<=0.05", 0.025, 0.06),
            ("neednt_fullwidth_apostrophe", "needn\uff07t exceed 5", "<=5", 2.5, 6.0), ("mightnt_turned_comma_apostrophe", "mightn\u02bbt exceed 5", "<=5", 2.5, 6.0),
            # a second number outside the number vocabulary after the limit: `twice`, `double`, `thrice`, `a couple`,
            # `a hundredth`, `a millionth`, `a googol`, a fraction glyph, a Roman numeral glyph or an ASCII Roman numeral
            # after a conjunction, `one-millionth`; a signed worded limit beside a second phrase reads nothing, never
            # the second phrase; a year after `and by` and `instead of the N` are second limits
            ("and_twice_that", "less than 5 and twice that", "<5", 2.5, 4.0), ("and_double_that", "less than 5 and double that", "<5", 2.5, 4.0),
            ("and_thrice_that", "less than 5 and thrice that", "<5", 2.5, 4.0), ("and_a_couple", "less than 5 and a couple", "<5", 2.5, 4.0),
            ("and_a_hundredth", "less than 5 and a hundredth", "<5", 2.5, 4.0), ("and_a_millionth", "less than 5 and a millionth", "<5", 2.5, 4.0),
            ("and_a_googol", "less than 5 and a googol", "<5", 2.5, 4.0), ("and_vulgar_half", "less than 5 and \u00bd", "<5", 2.5, 4.0),
            ("and_roman_glyph", "less than 5 and \u216b", "<5", 2.5, 4.0), ("and_roman_ascii", "less than 5 and XII", "<5", 2.5, 4.0),
            ("and_one_millionth", "less than 5 and one-millionth", "<5", 2.5, 4.0),
            ("signed_worded_then_phrase", "less than \u2212nine while above 0.01", ">0.01", 0.02, 0.02),
            ("and_by_year", "more than 1500 and by 2000", ">1500", 1600.0, 1600.0), ("instead_of_the", "less than 5 instead of the 7", "<5", 2.5, 4.0),
            # a multiplier abbreviation after the digits: the print reads nothing, never the significand (a correct
            # recorded `<1200000000` or `<5000` stands with no S16; a DIFFERS value under the significand stands)
            ("abbrev_bn_joined", "less than 1.2bn", "<1200000000", 1e9, 1.0), ("abbrev_bn", "less than 1.2 bn", "<1200000000", 1e9, 1.0),
            ("abbrev_B", "less than 2.5B", "<2500000000", 2e9, 2.0), ("abbrev_k_lower", "less than 5k", "<5000", 4000.0, 4.0),
            ("abbrev_k_upper", "less than 5 K", "<5000", 4000.0, 4.0), ("abbrev_mn", "less than 2.5 mn", "<2500000", 2e6, 2.0),
            ("abbrev_mln", "less than 2.5 mln", "<2500000", 2e6, 2.0), ("abbrev_MM", "less than 1.2 MM", "<1200000", 1e6, 1.0),
            ("abbrev_tn", "less than 2 tn", "<2e12", 1e12, 1.0), ("abbrev_thou", "less than 3 thou", "<3000", 2000.0, 2.0),
            ("abbrev_lakh", "less than 3 lakh", "<300000", 2e5, 2.0), ("abbrev_crore", "less than 4 crore", "<40000000", 3e7, 3.0),
            ("abbrev_score", "less than 2 score", "<40", 30.0, 1.0), ("abbrev_gross", "less than 3 gross", "<432", 400.0, 2.0),
            ("abbrev_mio", "less than 1.2 mio", "<1200000", 1e6, 1.0),
            # a word outside the closed list after the limit refuses by the rule, not by a list: the multiplier
            # spellings bln, bil, trn, lacs, cr, mrd, a unit the list does not carry, a word after a multiplier word, a
            # phrase head alone (`percentage of`) (the parsed `<1700000000` and
            # `<5` stand with no S16; a DIFFERS value under the significand stands)
            ("offlist_bln", "below 1.7 bln", "<1700000000", 1e9, 1.0), ("offlist_bil", "below 1.7 bil", "<1700000000", 1e9, 1.0),
            ("offlist_trn", "below 1.7 trn", "<1.7e12", 1e12, 1.0), ("offlist_lacs", "below 3 lacs", "<300000", 2e5, 2.0),
            ("offlist_cr", "below 5 cr", "<50000000", 4e7, 4.0), ("offlist_mrd", "below 5 mrd", "<5000000000", 4e9, 4.0),
            ("offlist_unit_kelvin", "less than 5 Kelvin", "<5", 4.0, 4.0), ("offlist_after_multiplier", "more than 1.2 million Kelvin", ">1200000", 1.5e6, 1.5),
            ("offlist_percentage_of", "less than 5 percentage of", "<5", 4.0, 4.0), ("offlist_standard_candles", "less than 5 standard candles", "<5", 4.0, 4.0),
            # the first word is read after any run of whitespace: two spaces, a tab, a no-break space, a thin space, a
            # narrow no-break space or a line break before an abbreviation refuse the print as one space does (the parsed
            # `<1700000000` stands with no S16; a DIFFERS value under the significand stands)
            ("abbrev_bn_two_spaces", "less than 1.7  bn", "<1700000000", 1e9, 1.0), ("abbrev_bn_tab", "less than 1.7\tbn", "<1700000000", 1e9, 1.0),
            ("abbrev_bn_nb_space", "less than 1.7\u00a0bn", "<1700000000", 1e9, 1.0), ("abbrev_bn_thin_space", "less than 1.7\u2009bn", "<1700000000", 1e9, 1.0),
            ("abbrev_bn_narrow_nb_space", "less than 1.7\u202fbn", "<1700000000", 1e9, 1.0), ("abbrev_bn_line_break", "less than 1.7\nbn", "<1700000000", 1e9, 1.0),
            ("offlist_mrd_two_spaces", "below 5  mrd", "<5000000000", 4e9, 4.0), ("offlist_bln_nb_space", "below 1.7\u00a0bln", "<1700000000", 1e9, 1.0),
            ("symbol_abbrev_bn_two_spaces", "<1.7  bn", "<1700000000", 1e9, 1.0), ("symbol_abbrev_bn_nb_space", "<1.7\u00a0bn", "<1700000000", 1e9, 1.0),
            # a second number word of the list after the limit, singular or plural (the parsed `<8` stands with no S16)
            ("and_nil", "under 8 and nil", "<8", 4.0, 7.0), ("and_naught", "under 8 and naught", "<8", 4.0, 7.0),
            ("and_a_dozen", "under 8 and a dozen", "<8", 4.0, 7.0), ("and_a_myriad", "under 8 and a myriad", "<8", 4.0, 7.0),
            ("and_a_score", "under 8 and a score", "<8", 4.0, 7.0), ("and_a_gross", "under 8 and a gross", "<8", 4.0, 7.0),
            ("and_scores", "under 8 and scores", "<8", 4.0, 7.0), ("and_myriads", "under 8 and myriads", "<8", 4.0, 7.0),
            ("and_nils", "under 8 and nils", "<8", 4.0, 7.0), ("and_couples", "under 8 and couples", "<8", 4.0, 7.0),
            ("and_googols", "under 8 and googols", "<8", 4.0, 7.0), ("and_grosses", "under 8 and grosses", "<8", 4.0, 7.0),
            ("and_naughts", "under 8 and naughts", "<8", 4.0, 7.0), ("and_noughts", "under 8 and noughts", "<8", 4.0, 7.0),
            # a second number as a fullwidth, circled or parenthesised digit glyph, or a lowercase ASCII Roman numeral
            # after a conjunction
            ("and_fullwidth_seven", "less than 5 and \uff17", "<5", 2.5, 4.0), ("and_circled_seven", "less than 5 and \u2466", "<5", 2.5, 4.0),
            ("and_parenthesised_three", "less than 5 and \u2476", "<5", 2.5, 4.0), ("and_dotted_three", "less than 5 and \u248a", "<5", 2.5, 4.0),
            ("and_roman_lowercase", "less than 5 and xii", "<5", 2.5, 4.0), ("and_roman_lowercase_iv", "less than 5 and iv", "<5", 2.5, 4.0),
            # a second limit under the citation rule: a list member that a citation follows -- opened by a bracket of
            # the Ps class (`[`, `{`, `【`), a dash, a quote and a bracket, a preposition and a bracket in either order,
            # an introduction of any length (`as reported in`, `as seen in the second column of`, `in the last column
            # of`, `in each column of`, `as documented in`), or that reaches the Online Appendix (the parsed `<5` /
            # `<11` stands with no S16)
            ("citation_square_bracket_second_limit", "less than 5 in Table 2 and 7 [Table 3]", "<5", 2.5, 4.0),
            ("citation_lenticular_bracket_second_limit", "less than 5 in Table 2 and 7 \u3010Table 3\u3011", "<5", 2.5, 4.0),
            ("citation_quoted_bracket_second_limit", "less than 5 in Table 2 and 7 (\"Table 3\")", "<5", 2.5, 4.0),
            ("citation_last_column_second_limit", "less than 11 in Table 2 and 17 in the last column of Table 9", "<11", 5.0, 9.0),
            ("citation_as_seen_in_second_limit", "less than 11 in Table 2 and 17 as seen in the second column of Table 2", "<11", 5.0, 9.0),
            ("citation_online_appendix_second_limit", "less than 11 in Table 2 and 17 as reported in the Online Appendix", "<11", 5.0, 9.0),
            ("citation_as_documented_in_second_limit", "less than 11 in Table 2 and 17 as documented in Appendix B", "<11", 5.0, 9.0),
            ("citation_each_column_second_limit", "less than 11 in Table 2 and 17 in each column of Table 2", "<11", 5.0, 9.0),
            ("citation_curly_bracket_second_limit", "less than 5 in Table 2 and 7 {Table 3}", "<5", 2.5, 4.0),
            ("citation_dash_second_limit", "less than 5 in Table 2 and 7 \u2014 Table 3", "<5", 2.5, 4.0),
            ("citation_bracket_preposition_second_limit", "less than 11 in Table 2 and 17 (in Table 9)", "<11", 5.0, 9.0),
            ("citation_preposition_bracket_second_limit", "less than 11 in Table 2 and 17 in (Table 9)", "<11", 5.0, 9.0),
            ("citation_three_word_introduction_second_limit", "less than 11 in Table 2 and 17 as reported in Table 9", "<11", 5.0, 9.0),
            # an unconsumed contraction under a doubled or split apostrophe, under U+0130 or U+212A (glyphs that fold to
            # ASCII letters under case folding), or under whitespace alone after a listed stem, before the phrase or after
            # the limit, is a marker alike
            ("neednt_doubled_apostrophe", "needn''t exceed 5", "<=5", 2.5, 6.0), ("neednt_split_apostrophe", "needn 't exceed 5", "<=5", 2.5, 6.0),
            ("neednt_dotted_capital_i", "needn\u0130t exceed 5", "<=5", 2.5, 6.0), ("neednt_kelvin_sign", "needn\u212at exceed 5", "<=5", 2.5, 6.0),
            ("neednt_space", "needn t exceed 5", "<=5", 2.5, 6.0), ("aint_space", "ain t above 5", "<=5", 2.5, 6.0),
            ("isnt_space_after_limit", "exceeds 5, isn t it", "<=5", 2.5, 6.0),
            # a second limit after a comma in a designator list, or after a conjunction with any reference phrase (the
            # parsed `<5` stands with no S16, never the first limit)
            ("citation_list_comma_second_limit", "less than 5 in Table 2, 7 in Table 3", "<5", 2.5, 4.0),
            ("citation_list_from_second_limit", "less than 5 in Table 2 and 7 from Table 3", "<5", 2.5, 4.0),
            ("citation_list_of_second_limit", "less than 5 in Table 2 and 7 of Table 3", "<5", 2.5, 4.0),
            ("citation_list_bracket_second_limit", "less than 5 in Table 2 and 7 (Table 3)", "<5", 2.5, 4.0),
            ("citation_list_before_of", "less than 5 in columns 2 and 3 of Table 1", "<5", 2.5, 4.0),
            # an unconsumed contraction under U+02BD or U+02C8 is a marker alike
            ("neednt_reversed_comma_apostrophe", "needn\u02bdt exceed 5", "<=5", 2.5, 6.0),
            ("mightnt_vertical_line_apostrophe", "mightn\u02c8t exceed 5", "<=5", 2.5, 6.0),
            # a run of four or more apostrophe glyphs is a marker, joined to the stem or apart from it, never the plain
            # operator; a capitalised word is never a contraction stem, so `Isn't`, `Isn t`, `Don t` where no word stands
            # before them refuse (the `n't` is a marker), never the complement
            ("isnt_four_apostrophes", "isn''''t above 5", "<=5", 2.5, 6.0), ("is_separated_nt_four_apostrophes", "is n''''t above 5", "<=5", 2.5, 6.0),
            ("isnt_four_spaces", "isn    t above 5", "<=5", 2.5, 6.0), ("neednt_four_apostrophes", "needn''''t exceed 5", "<=5", 2.5, 6.0),
            ("capitalised_isnt_apostrophe", "Isn't above 5", "<=5", 2.5, 6.0), ("capitalised_shant_apostrophe", "Shan't above 5", "<=5", 2.5, 6.0),
            ("capitalised_isn_space_t", "Isn t above 5", "<=5", 2.5, 6.0), ("capitalised_don_space_t", "Don t above 5", "<=5", 2.5, 6.0),
            ("capitalised_isn_space_t_after_limit", "exceeds 5, Isn t it", "<=5", 2.5, 6.0),
            # a second limit carrying a mark no designator carries inside a designator list (a percent sign after any
            # whitespace, a decimal and a percent sign, stars, a footnote digit, an exponent, a unit word), or before a
            # reference phrase opened by a bracket or quote of the Unicode categories Ps or Pi, `"`, `'` or `<`, a
            # colon or a dotted abbreviation (the parsed `<5` stands)
            ("citation_list_percent_second_limit", "less than 5 in Table 2 and 7% in Table 3", "<5", 2.5, 4.0),
            ("citation_list_spaced_percent_second_limit", "less than 5 in Table 2 and 7 % in Table 3", "<5", 2.5, 4.0),
            ("citation_list_decimal_percent_second_limit", "less than 5 in Table 2 and 7.5% in Table 3", "<5", 2.5, 4.0),
            ("citation_list_stars_second_limit", "less than 5 in Table 2 and 7*** in Table 3", "<5", 2.5, 4.0),
            ("citation_list_footnote_second_limit", "less than 5 in Table 2 and 7\u00b9 in Table 3", "<5", 2.5, 4.0),
            ("citation_list_exponent_second_limit", "less than 5 in Table 2 and 7e-3 in Table 3", "<5", 2.5, 4.0),
            ("citation_list_percent_word_second_limit", "less than 5 in Table 2 and 7 percent in Table 3", "<5", 2.5, 4.0),
            ("citation_angle_bracket_second_limit", "less than 5 in Table 2 and 7 \u27e8Table 3\u27e9", "<5", 2.5, 4.0),
            ("citation_fullwidth_paren_second_limit", "less than 5 in Table 2 and 7 \uff08Table 3\uff09", "<5", 2.5, 4.0),
            ("citation_fullwidth_square_second_limit", "less than 5 in Table 2 and 7 \uff3bTable 3\uff3d", "<5", 2.5, 4.0),
            ("citation_fullwidth_curly_second_limit", "less than 5 in Table 2 and 7 \uff5bTable 3\uff5d", "<5", 2.5, 4.0),
            ("citation_less_than_bracket_second_limit", "less than 5 in Table 2 and 7 <Table 3>", "<5", 2.5, 4.0),
            ("citation_guillemet_second_limit", "less than 5 in Table 2 and 7 \u00abTable 3\u00bb", "<5", 2.5, 4.0),
            ("citation_colon_second_limit", "less than 5 in Table 2 and 7: Table 3", "<5", 2.5, 4.0),
            ("citation_cf_bracket_second_limit", "less than 5 in Table 2 and 7 (cf. Table 9)", "<5", 2.5, 4.0),
            ("citation_eg_second_limit", "less than 5 in Table 2 and 7, e.g. in Table 3", "<5", 2.5, 4.0),
            ("citation_cf_fig_second_limit", "less than 5 in Table 2 and 7 cf. Fig. 9", "<5", 2.5, 4.0),
            ("citation_viz_second_limit", "less than 5 in Table 2 and 7, viz. Table 3", "<5", 2.5, 4.0),
            # a Format character (U+200B, U+2060, U+FEFF, U+00AD, U+200C, U+200D) is stripped before reading: an
            # abbreviation behind one refuses the print as it does joined, never the significand
            ("format_zwsp_abbreviation", "less than 1.2\u200bbn", "<1.2", 1.0, 1.1), ("format_word_joiner_abbreviation", "less than 1.2\u2060bn", "<1.2", 1.0, 1.1),
            ("format_bom_abbreviation", "less than 1.2\ufeffbn", "<1.2", 1.0, 1.1), ("format_soft_hyphen_abbreviation", "less than 1.2\u00adbn", "<1.2", 1.0, 1.1),
            ("format_zwnj_abbreviation", "less than 1.2\u200cbn", "<1.2", 1.0, 1.1), ("format_zwj_abbreviation", "less than 1.2\u200dbn", "<1.2", 1.0, 1.1)):
        add("bound_unread_%s_parsed_stands" % tag,
            marked_print_ledger(pub, rep_ok, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        add("bound_unread_%s_differs_stands" % tag,
            marked_print_ledger(pub, rep_differs, "DIFFERS", vs_print_reason="ALGORITHM"), F, differs_cells(pub, rep_differs),
            expect_err=[], forbid=["C2", "S12", "S16", "S20", "S21", "S22"])
    # the negations the grammar consumes read the complement: a correct `<=5` beside `couldn't exceed 5` is not S16,
    # a reversed `>5` is, a DIFFERS 5.0 beside it is S12 (the value satisfies `<=5`); the same under every auxiliary,
    # contraction, apostrophe glyph, `to`, `being`, `been`, the adverbs `reliably`, `any`, `longer`, and `not, however,`
    for tag, pub, parsed, wrong, rep_ok, rep_bad in (
            ("couldnt_exceed", "couldn't exceed 5", "<=5", ">5", 5.0, 6.0),
            ("shouldnt_exceed", "shouldn't exceed 5", "<=5", ">5", 5.0, 6.0),
            ("wouldnt_exceed", "wouldn't exceed 5", "<=5", ">5", 5.0, 6.0),
            ("mustnt_exceed", "mustn't exceed 5", "<=5", ">5", 5.0, 6.0),
            ("werent_above", "weren't above 5", "<=5", ">5", 5.0, 6.0),
            ("hasnt_been_above", "hasn't been above 5", "<=5", ">5", 5.0, 6.0),
            ("has_not_been_above", "has not been above 5", "<=5", ">5", 5.0, 6.0),
            ("had_not_been_above", "had not been above 5", "<=5", ">5", 5.0, 6.0),
            ("not_to_exceed", "not to exceed 5", "<=5", ">5", 5.0, 6.0),
            ("never_to_exceed", "never to exceed 5", "<=5", ">5", 5.0, 6.0),
            ("not_being_above", "not being above 5", "<=5", ">5", 5.0, 6.0),
            ("not_reliably_greater_than", "not reliably greater than 5", "<=5", ">5", 5.0, 6.0),
            ("not_any_greater_than", "not any greater than 5", "<=5", ">5", 5.0, 6.0),
            ("cannot_be_any_greater_than", "cannot be any greater than 5", "<=5", ">5", 5.0, 6.0),
            ("no_longer_above", "no longer above 5", "<=5", ">5", 5.0, 6.0),
            ("no_longer_below", "no longer below 5", ">=5", "<5", 5.0, 4.0),
            ("nor_greater_than", "nor greater than 5", "<=5", ">5", 5.0, 6.0),
            ("neither_greater_than", "neither greater than 5", "<=5", ">5", 5.0, 6.0),
            ("not_however_above", "not, however, above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_modifier_apostrophe", "isn\u02bct above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_prime", "isn\u2032t above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_left_quote", "isn\u2018t above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_acute", "isn\u00b4t above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_grave", "isn\u0060t above 5", "<=5", ">5", 5.0, 6.0),
            # a consumed contraction under U+FF07, U+02B9, U+201B, U+02BB
            ("isnt_above_fullwidth_apostrophe", "isn\uff07t above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_modifier_prime", "isn\u02b9t above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_reversed_quote", "isn\u201bt above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_turned_comma", "isn\u02bbt above 5", "<=5", ">5", 5.0, 6.0),
            # the apostrophe of a consumed contraction is any one to three characters other than an ASCII letter or digit:
            # U+02BD, U+02C8, U+055A, U+A78C, U+2035, U+1FBD, U+02CA, a hyphen, a space, a doubled or split apostrophe,
            # and U+0130 and U+212A (which fold to ASCII letters under case folding; the class is exact), each read the
            # complement and never the opposite of the print
            ("isnt_above_reversed_comma", "isn\u02bdt above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_vertical_line", "isn\u02c8t above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_armenian_apostrophe", "isn\u055at above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_saltillo", "isn\ua78ct above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_reversed_prime", "isn\u2035t above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_greek_koronis", "isn\u1fbdt above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_acute_modifier", "isn\u02cat above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_hyphen", "isn-t above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_space", "isn t above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_doubled_apostrophe", "isn''t above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_apostrophe_space", "isn' t above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_space_apostrophe", "isn 't above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_dotted_capital_i", "isn\u0130t above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_kelvin_sign", "isn\u212at above 5", "<=5", ">5", 5.0, 6.0),
            ("isnt_above_capitals", "ISN'T above 5", "<=5", ">5", 5.0, 6.0), ("isn_space_t_above_capitals", "ISN T above 5", "<=5", ">5", 5.0, 6.0),
            # a word ending in `n` that is no listed stem, a space and `t` is no contraction, and a capitalised word is
            # never a contraction stem: a t-statistic print, a name before `t` among them, reads its operator (`>2` is the
            # print's bound; `<=2`, the complement, is S16)
            ("mean_t_above", "the mean t above 2", ">2", "<=2", 3.0, 2.0),
            ("median_t_below", "a median t below -1.96", "<-1.96", ">=-1.96", -2.5, -1.0),
            ("hansen_t_above", "the Hansen t above 2", ">2", "<=2", 3.0, 2.0),
            ("shan_t_above", "the Shan t above 2", ">2", "<=2", 3.0, 2.0), ("haven_t_above", "the Haven t above 2", ">2", "<=2", 3.0, 2.0),
            # a dotted abbreviation in a citation after the limit is citation text; a Format character anywhere is stripped
            # before reading (`<5` is the print's bound; `<-5` is S16)
            ("citation_cf_bracket", "less than 5 (cf. Table 9)", "<5", "<-5", 2.5, 6.0), ("citation_cf_fig", "less than 5 cf. Fig. 9", "<5", "<-5", 2.5, 6.0),
            ("citation_lenticular_bracket", "less than 5 \u3010Table 3\u3011", "<5", "<-5", 2.5, 6.0),
            ("citation_quoted_bracket", "less than 5 (\"Table 3\")", "<5", "<-5", 2.5, 6.0),
            ("citation_last_column", "less than 11 in the last column of Table 9", "<11", "<-11", 5.0, 12.0),
            ("citation_as_seen_in", "less than 11 as seen in the second column of Table 2", "<11", "<-11", 5.0, 12.0),
            ("citation_online_appendix", "less than 11 as reported in the Online Appendix", "<11", "<-11", 5.0, 12.0),
            ("citation_as_documented_in", "less than 11 as documented in Appendix B", "<11", "<-11", 5.0, 12.0),
            ("citation_each_column", "less than 11 in each column of Table 2", "<11", "<-11", 5.0, 12.0),
            ("citation_viz", "less than 5, viz. Table 2", "<5", "<-5", 2.5, 6.0), ("citation_see_eg", "less than 5 (see, e.g., Table 2)", "<5", "<-5", 2.5, 6.0),
            ("format_zwsp_before_percent", "less than 5\u200b percent", "<5", "<-5", 2.5, 6.0),
            ("format_soft_hyphen_before_digits", "less than \u00ad0.05", "<0.05", "<-0.05", 0.03, 0.06),
            ("format_zwsp_in_contraction", "isn\u200b't above 5", "<=5", ">5", 5.0, 6.0),
            # a word or phrase of the closed list after the limit leaves the limit read: a listed two-word phrase, the
            # unit abbreviations, the count and currency nouns, `among`, `level` (`<5` is the print's bound; `<-5` is S16)
            ("after_phrase_standard_errors", "less than 5 standard errors", "<5", "<-5", 2.5, 6.0),
            ("after_phrase_standard_deviations", "less than 5 standard deviations", "<5", "<-5", 2.5, 6.0),
            ("after_phrase_percentage_points", "less than 5 percentage points", "<5", "<-5", 2.5, 6.0),
            ("after_word_sd", "less than 2 SD", "<2", "<-2", 1.5, 3.0), ("after_word_sd_decimal", "less than 1.5 SD", "<1.5", "<-1.5", 1.0, 2.0),
            ("after_word_se_dotted", "less than 5 s.e.", "<5", "<-5", 2.5, 6.0), ("after_word_two_sided", "less than 0.05 two-sided", "<0.05", "<-0.05", 0.03, 0.06),
            ("after_word_observations", "fewer than 5 observations", "<5", "<-5", 2.5, 6.0), ("after_word_obs_dotted", "less than 5 obs.", "<5", "<-5", 2.5, 6.0),
            ("after_word_among", "less than 5 among women", "<5", "<-5", 2.5, 6.0), ("after_word_dollars", "less than 5 dollars", "<5", "<-5", 2.5, 6.0),
            ("after_word_years", "less than 5 years", "<5", "<-5", 2.5, 6.0), ("after_word_level", "less than 0.05 level", "<0.05", "<-0.05", 0.03, 0.06),
            ("after_word_households", "less than 5 households", "<5", "<-5", 2.5, 6.0), ("after_word_usd", "less than 5 USD", "<5", "<-5", 2.5, 6.0),
            ("after_word_mpg", "over 47 MPG", ">47", ">-47", 48.0, 46.0), ("after_word_units", "over 47 units", ">47", ">-47", 48.0, 46.0),
            ("after_word_km", "more than 1 km", ">1", ">-1", 2.0, 0.5), ("after_word_trades", "over 200 trades", ">200", ">-200", 250.0, 150.0),
            ("after_word_pounds", "over 3,000 pounds", ">3000", ">3", 3500.0, 2500.0), ("after_word_yuan", "under 1,500 yuan", "<1500", "<1.5", 1000.0, 2000.0),
            ("after_word_drivers", "over 37,000 drivers", ">37000", ">37", 40000.0, 30000.0), ("after_word_ordinal_th", "<15th", "<15", "<-15", 10.0, 20.0),
            ("after_word_ordinal_th_inclusive", "\u226525th", ">=25", ">=-25", 25.0, 20.0), ("after_word_months", ">12 months", ">12", ">-12", 13.0, 11.0),
            ("after_word_subjects", "more than 1,000 subjects", ">1000", ">1", 1200.0, 900.0), ("after_word_rmb", "more than 5 million RMB", ">5000000", ">5", 6e6, 4e6),
            # a lowercase or capital word of Roman letters that is no Roman numeral is a word, not a second number
            ("and_civil_word", "less than 5 and civil", "<5", "<-5", 2.5, 6.0), ("and_civil_capitals", "less than 5 and CIVIL", "<5", "<-5", 2.5, 6.0),
            ("werent_below_reversed_comma", "weren\u02bdt below 5", ">=5", "<5", 5.0, 4.0),
            # a citation with a dotted letter designator or a page after a year citation leaves the limit read
            ("appendix_dotted_designator", "less than 0.05 (Appendix B.2)", "<0.05", "<-0.05", 0.03, 0.06),
            ("year_citation_with_page", "less than 0.05 (Smith 2019, p. 4)", "<0.05", "<-0.05", 0.03, 0.06),
            ("dashed_range_before_reference", "less than 5 in columns 1-3 in Table 2", "<5", "<-5", 2.5, 6.0),
            # the first word after the limit from the closed list leaves the limit read (`<5` is the print's bound;
            # `<-5` is S16)
            ("after_word_percent", "less than 5 percent of the sample", "<5", "<-5", 2.5, 6.0),
            ("after_word_pp_joined", "less than 5pp", "<5", "<-5", 2.5, 6.0),
            ("after_word_eg", "less than 5 e.g. in", "<5", "<-5", 2.5, 6.0),
            ("after_word_x_axis", "at most 3 x-axis units", "<=3", "<=-3", 2.5, 6.0),
            ("after_word_citation_form", "less than 5 Table 2", "<5", "<-5", 2.5, 6.0),
            ("after_word_pages", "less than 0.05 pp. 12-14", "<0.05", "<-0.05", 0.03, 0.06),
            # the multiplier product in decimal arithmetic, rounded once (`<230`, never 229.99999999999997 as a print;
            # `<2.3` -- the significand -- is S16)
            ("multiplier_hundred_decimal", "less than 2.3 hundred", "<230", "<2.3", 200.0, 240.0),
            ("multiplier_dozen_decimal", "at most 0.1 dozen", "<=1.2", "<=0.1", 1.2, 1.3),
            # `same as or` is an inclusion mark before the phrase
            ("same_as_or_less_than", "same as or less than 5", "<=5", "<5", 5.0, 6.0),
            # a multiplier word after the digits is part of the limit, read whole (`<1.2` -- the significand -- is S16)
            ("multiplier_million", "more than 1.2 million", ">1200000", ">1.2", 1500000.0, 1000000.0),
            ("multiplier_thousand", "fewer than 3 thousand", "<3000", "<3", 2000.0, 4000.0),
            ("multiplier_billion", "under 2.5 billion", "<2.5e9", "<2.5", 2e9, 3e9),
            ("multiplier_hundred", "less than 5 hundred", "<500", "<5", 400.0, 600.0),
            ("multiplier_dozen", "at most 2 dozen", "<=24", "<=2", 24.0, 25.0),
            ("multiplier_symbol", "<2 million", "<2000000", "<2", 1000000.0, 3000000.0),
            ("multiplier_then_listed_noun", "more than 1.2 million dollars", ">1200000", ">1.2", 1500000.0, 1000000.0),
            # the comma texts: a comma between digit groups of three is a thousands separator (`<3141` is the print's
            # bound, `<3.141` is S16, a DIFFERS 3000 is S12)
            ("thousands_comma_3141", "below 3,141", "<3141", "<3.141", 3000.0, 3200.0),
            ("thousands_comma_1050", "less than 1,050", "<1050", "<1.05", 1000.0, 1100.0),
            # a minus glyph, an en dash or a hyphen inside an e-exponent or after a caret is the exponent's sign
            ("exponent_minus_glyph", "less than 1e\u22125", "<1e-5", "<1e5", 1e-6, 1e-4),
            ("exponent_en_dash", "less than 1E\u20135", "<1e-5", "<1e5", 1e-6, 1e-4),
            ("caret_minus_glyph", "less than 10^\u22125", "<1e-5", "<1e5", 1e-6, 1e-4),
            # spaces around a caret and before a superscript read
            ("caret_spaces", "less than 10 ^ -5", "<1e-5", "<10", 1e-6, 1e-4),
            ("caret_space_after", "less than 10^ -5", "<1e-5", "<10", 1e-6, 1e-4),
            ("superscript_after_space", "less than 1 \u00d7 10 \u207b\u2075", "<1e-5", "<1", 1e-6, 1e-4)):
        pb = read_bound(pub)
        shown = "%s%s" % (pb[0], gen.fmt_num(pb[1]))
        add("bound_form_%s_parsed_holds" % tag,
            marked_print_ledger(pub, rep_ok, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        add("bound_form_%s_unsatisfied_refused" % tag,
            marked_print_ledger(pub, rep_bad, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells,
            expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the bound leg, which does not hold against the print %r "
                        "(bound: %s %s" % (pub, gen.fmt_num(rep_bad), shown)],
            forbid=["C2", "S16", "S20", "S21", "S22"])
        add("bound_form_%s_wrong_parsed_refused" % tag,
            marked_print_ledger(pub, rep_ok, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=wrong),
            F, none_cells,
            expect_err=["S16 value 't2_c1_s' printed_parsed %r is not the bound this tool reads from the print %r (%s): "
                        "the operator and the limit as read, the sign included" % (wrong, pub, shown)],
            forbid=["C2", "S20", "S21", "S22"])
        add("bound_form_%s_differs_satisfied_refused" % tag,
            marked_print_ledger(pub, rep_ok, "DIFFERS", vs_print_reason="ALGORITHM"), F, differs_cells(pub, rep_ok),
            expect_err=["S12 value 't2_c1_s' reads DIFFERS (ALGORITHM) against the print %r but the port value %s satisfies the "
                        "printed bound %s in its direction and strictness" % (pub, gen.fmt_num(rep_ok), shown)],
            forbid=["C2", "S16", "S20", "S21", "S22"])
    # a negation marker the grammar did not consume refuses the print, never the plain operator: beside `not much
    # greater than 5`, `needn't exceed 5`, `hardly above 5`, `not all above 5`, `not necessarily below 5` and the
    # rest, no reading is held against printed_parsed (a recorded `<=5` or `>5` alike is not S16, each beside a value
    # that satisfies it) and a DIFFERS 4.0, 5.0 or 6.0 stands (never S12 on the plain operator or its complement)
    for tag, pub in (("neednt_exceed", "needn't exceed 5"), ("not_much_greater_than", "not much greater than 5"),
                     ("not_appreciably_greater_than", "not appreciably greater than 5"),
                     ("not_substantially_greater_than", "not substantially greater than 5"),
                     ("not_materially_greater_than", "not materially greater than 5"), ("not_all_above", "not all above 5"),
                     ("not_necessarily_below", "not necessarily below 5"), ("hardly_above", "hardly above 5"),
                     ("without_exceeding", "without exceeding 5"), ("not_however_above_no_commas", "not however above 5"),
                     ("marker_earlier_in_clause", "not significant, and below 5"), ("might_not_exceed", "might not exceed 5")):
        for parsed, rep_ in (("<=5", 5.0), (">5", 6.0), ("<5", 4.0), (">=5", 5.0)):
            add("bound_refused_%s_parsed_%s_stands" % (tag, {"<=5": "le", ">5": "gt", "<5": "lt", ">=5": "ge"}[parsed]),
                marked_print_ledger(pub, rep_, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
                F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        for rep_ in (4.0, 5.0, 6.0):
            add("bound_refused_%s_differs_%s_stands" % (tag, gen.fmt_num(rep_).replace(".", "_")),
                marked_print_ledger(pub, rep_, "DIFFERS", vs_print_reason="ALGORITHM"), F, differs_cells(pub, rep_),
                expect_err=[], forbid=["C2", "S12", "S16", "S20", "S21", "S22"])
    # a contraction written apart from its stem is consumed with the stem and reads the complement: a correct `<=11`
    # beside `is n't above 11` or `do n't exceed 11` is not S16, the plain `>11` is, a REPRODUCED 12 does not hold (S12),
    # a DIFFERS 10 satisfies `<=11` (S12) and a DIFFERS 12 stands; the same `n't` after a word that is not one of the
    # stems leaves the print unread (never the plain operator): a recorded `<=11` or `>11` alike is not S16 and a
    # DIFFERS 10, 11 or 12 stands
    for tag, pub in (("is_separated_nt_above", "is n't above 11"), ("do_separated_nt_exceed", "do n't exceed 11"),
                     ("does_separated_nt_right_quote_exceed", "does n\u2019t exceed 11"), ("ca_separated_nt_no_glyph_exceed", "ca nt exceed 11"),
                     ("is_separated_nt_space_glyph_above", "is n t above 11")):
        pb = read_bound(pub)
        shown = "%s%s" % (pb[0], gen.fmt_num(pb[1]))
        add("bound_form_%s_parsed_holds" % tag,
            marked_print_ledger(pub, 10.0, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<=11"),
            F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        add("bound_form_%s_unsatisfied_refused" % tag,
            marked_print_ledger(pub, 12.0, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="<=11"),
            F, none_cells,
            expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the bound leg, which does not hold against the print %r "
                        "(bound: %s %s" % (pub, gen.fmt_num(12.0), shown)],
            forbid=["C2", "S16", "S20", "S21", "S22"])
        add("bound_form_%s_wrong_parsed_refused" % tag,
            marked_print_ledger(pub, 10.0, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=">11"),
            F, none_cells,
            expect_err=["S16 value 't2_c1_s' printed_parsed %r is not the bound this tool reads from the print %r (%s): "
                        "the operator and the limit as read, the sign included" % (">11", pub, shown)],
            forbid=["C2", "S20", "S21", "S22"])
        add("bound_form_%s_differs_satisfied_refused" % tag,
            marked_print_ledger(pub, 10.0, "DIFFERS", vs_print_reason="ALGORITHM"), F, differs_cells(pub, 10.0),
            expect_err=["S12 value 't2_c1_s' reads DIFFERS (ALGORITHM) against the print %r but the port value %s satisfies the "
                        "printed bound %s in its direction and strictness" % (pub, gen.fmt_num(10.0), shown)],
            forbid=["C2", "S16", "S20", "S21", "S22"])
        add("bound_form_%s_differs_unsatisfied_stands" % tag,
            marked_print_ledger(pub, 12.0, "DIFFERS", vs_print_reason="ALGORITHM"), F, differs_cells(pub, 12.0),
            expect_err=[], forbid=["C2", "S12", "S16", "S20", "S21", "S22"])
    for tag, pub in (("need_separated_nt_exceed", "need n't exceed 11"), ("ai_separated_nt_above", "ai n't above 11"),
                     ("can_separated_nt_exceed", "can n't exceed 11")):
        for parsed, rep_ in (("<=11", 10.0), (">11", 12.0)):
            add("bound_refused_%s_parsed_%s_stands" % (tag, {"<=11": "le", ">11": "gt"}[parsed]),
                marked_print_ledger(pub, rep_, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
                F, none_cells, expect_err=[], forbid=QUIET + ["S16"])
        for rep_ in (10.0, 11.0, 12.0):
            add("bound_refused_%s_differs_%s_stands" % (tag, gen.fmt_num(rep_).replace(".", "_")),
                marked_print_ledger(pub, rep_, "DIFFERS", vs_print_reason="ALGORITHM"), F, differs_cells(pub, rep_),
                expect_err=[], forbid=["C2", "S12", "S16", "S20", "S21", "S22"])
    # a REPRODUCED cell on the bound leg whose print the reader does not read, beside a printed_parsed with no operator
    # and limit (bare digits, or empty), is refused by name: neither text states a bound, so the leg cannot be checked;
    # beside a recorded `>47` the recorded bound is the one checked (S12 where the value fails it), and a print the
    # reader reads is checked as every other bound print
    for tag, parsed in (("bare_digits", "47"), ("empty", "")):
        add("bound_unreadable_print_parsed_%s_refused" % tag,
            marked_print_ledger("over 47 CI", 46.0, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=parsed),
            F, none_cells,
            expect_err=["S16 value 't2_c1_s' printed_parsed %r on the bound leg: the operator and the limit as read (for example "
                        "`<20.0`, `>=0.5`); the print 'over 47 CI' states no bound this tool's reader reads either" % parsed],
            forbid=["C2", "S12", "S20", "S21", "S22"])
    add("bound_unreadable_print_parsed_operator_checked",
        marked_print_ledger("over 47 CI", 46.0, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed=">47"),
        F, none_cells,
        expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the bound leg, which does not hold against the print 'over 47 CI' "
                    "(bound: %s >%s" % (gen.fmt_num(46.0), gen.fmt_num(47.0))],
        forbid=["C2", "S16", "S20", "S21", "S22"])
    add("bound_readable_print_parsed_bare_digits_refused",
        marked_print_ledger("over 47 MPG", 48.0, "REPRODUCED", comparison_leg="bound", comparison_class="bound", printed_parsed="47"),
        F, none_cells,
        expect_err=["S16 value 't2_c1_s' printed_parsed '47' on the bound leg: the operator and the limit as read"],
        forbid=["C2", "S20", "S21", "S22"])
    add("sign_flip_differs_stands", marked_print_ledger("0.410", -0.41, "DIFFERS", vs_print_reason="MC-ERROR", **FLIP_SE), F,
        member_cells("0.410", -0.41), expect_err=[], forbid=QUIET)
    add("sign_flip_differs_range_stands", marked_print_ledger("0.410", {"min": -0.5, "max": -0.3}, "DIFFERS", vs_print_reason="MC-ERROR"), F,
        {"earliest_rundifference": "abstract", "earliest_rundifference_published_rounded": "0.410",
         "earliest_rundifference_published_inferential": "", "earliest_rundifference_alternative_full": "[-0.5, -0.3]"},
        expect_err=[], forbid=["C2", "S12", "S20", "S21", "S22"])
    add("same_sign_within_3se_holds", marked_print_ledger("0.410", 0.2, "REPRODUCED", comparison_leg="port-mc-3se",
                                                          comparison_class="plain", **FLIP_SE), F, none_cells,
        expect_err=[], forbid=QUIET)
    # the port-own heads of the port-mc-3se leg are the README's family tokens with their examples: the bare
    # `seed` head and `seed:<detail>` are the seed family (admitted), the README's examples (mc-sd-over-seeds,
    # mc-sd:batch-means, seed-replication-sd, seed-variation, seed-spread-sd, bootstrap-se, posterior-sd) are
    # admitted, and so is a family token with `-` and a suffix whose first word is none of the excluded words
    # (mc-bootstrap-cluster, mc-sd-cluster); a `:<detail>` says anything (bootstrap:cluster, seed-sd:t-stat)
    for method in ("seed", "seed:draws", "mcse-batch", "posterior-sd", "mc-sd:batch-means", "mc-sd-over-seeds",
                   "seed-replication-sd", "seed-variation", "seed-spread-sd", "bootstrap-se",
                   "mc-bootstrap-cluster", "mc-sd-cluster", "bootstrap:cluster", "seed-sd:t-stat", "mc-sd:printed", "mc-delta", "mc-delta-over-seeds"):
        add("port_own_head_%s_admitted" % method.replace(":", "_detail_").replace("-", "_"),
            marked_print_ledger("0.410", 0.2, "REPRODUCED", comparison_leg="port-mc-3se", comparison_class="plain",
                                reproduced_se=0.3, reproduced_se_method=method, reproduced_se_n=20), F, none_cells,
            expect_err=[], forbid=QUIET)
    # refused by name: the README's excluded heads as whole tokens (printed, regression, cluster, robust,
    # delta-on-printed, t-stat, with or without a `:<detail>`), its analytic examples (printed-se, cluster-se,
    # robust-se, delta, se), a head that runs a family's token into other letters, and a family token with `-`
    # and a suffix whose first word is an excluded word (mc-printed, mc-delta-on-printed, bootstrap-printed-se,
    # bootstrap-cluster, bootstrap-robust, mc-cluster, mc-regression, mc-t-stat: a printed or analytic error
    # re-labelled under a family token, or a resampling over the thing the excluded word names); mc-delta is
    # admitted above, its suffix's first word (delta) being none of the excluded words
    for method in ("mcse", "mcsefoo", "bootstrapped", "monte-carlox", "posteriorx", "printed", "regression", "cluster",
                   "robust", "delta-on-printed", "t-stat", "cluster:bootstrap", "printed-se", "cluster-se", "robust-se",
                   "delta", "se", "mc-printed", "mc-delta-on-printed", "bootstrap-printed-se", "bootstrap-cluster",
                   "bootstrap-robust", "mc-cluster", "mc-regression", "mc-t-stat"):
        add("port_own_head_%s_refused" % method.replace(":", "_detail_").replace("-", "_"),
            marked_print_ledger("0.410", 0.2, "REPRODUCED", comparison_leg="port-mc-3se", comparison_class="plain",
                                reproduced_se=0.3, reproduced_se_method=method, reproduced_se_n=20), F, none_cells,
            expect_err=["S16 value 't2_c1_s' comparison_leg port-mc-3se refused: reproduced_se_method %r is not the port's own "
                        "resampling error" % method],
            forbid=["C2", "S20", "S21", "S22"])
    add("half_unit_exact_tie_holds", marked_print_ledger("0.13", 0.125, "REPRODUCED"), F, none_cells,
        expect_err=[], forbid=QUIET)
    add("half_unit_beyond_tie_refused", marked_print_ledger("0.13", 0.1249, "REPRODUCED"), F, none_cells,
        expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the half-unit leg, which does not hold against the print '0.13'"],
        forbid=["C2", "S20", "S21", "S22"])
    # the relative-0.1pct leg on a stochastic port (the README: admitted on deterministic and stochastic ports
    # alike, beside port-mc-3se): a REPRODUCED cell naming it with a port-own se method is VALID
    REL = dict(comparison_leg="relative-0.1pct", comparison_class="plain", reproduced_se=0.2,
               reproduced_se_method="mc-sd-over-seeds", reproduced_se_n=20)
    add("relative_leg_on_stochastic_port_valid", marked_print_ledger("1000", 1000.9, "REPRODUCED", **REL), F, none_cells,
        expect_err=[], forbid=QUIET)
    add("relative_leg_on_stochastic_port_fails", marked_print_ledger("1000", 1001.1, "REPRODUCED", **REL), F, none_cells,
        expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the relative-0.1pct leg, which does not hold against the print '1000'"],
        forbid=["C2", "S20", "S21", "S22"])
    SEEDED = dict(vs_print_reason="MC-ERROR", reproduced_se=0.0001, reproduced_se_method="mc-sd-over-seeds", reproduced_se_n=20)
    add("differs_seed_within_relative_on_stochastic_refused", marked_print_ledger("1000", 1000.9, "DIFFERS", **SEEDED), F, {},
        expect_err=["S12 value 't2_c1_s' reads DIFFERS (MC-ERROR) against the print '1000' but the port value 1000.9 is within 0.1 "
                    "percent of the print 1000 on the same sign: the relative-0.1pct leg holds"],
        forbid=["C2", "S20", "S21", "S22"])
    add("differs_seed_beyond_relative_on_stochastic_member", marked_print_ledger("1000", 1001.1, "DIFFERS", **SEEDED), F,
        member_cells("1000", 1001.1), expect_err=[], forbid=QUIET)
    add("share_printed_as_percent_agrees_scaled", marked_print_ledger("7359.47 percent", 73.5947, "REPRODUCED", **PCT), F, none_cells,
        expect_err=[], forbid=QUIET)
    add("basis_points_print_agrees_scaled", marked_print_ledger("7352.48 basis points", 0.7352481937, "REPRODUCED", **PCT), F, none_cells,
        expect_err=[], forbid=QUIET)
    add("pp_print_over_hundred_agrees_scaled", marked_print_ledger("7350.73 pp", 73.5072916, "REPRODUCED", **PCT), F, none_cells,
        expect_err=[], forbid=QUIET)
    add("log_points_print_over_hundred_is_member", marked_print_ledger("7353.62 log points", 73.5361805, "DIFFERS"), F,
        member_cells("7353.62 log points", 73.5361805), expect_err=[], forbid=QUIET)
    add("log_points_print_no_scale_reading", marked_print_ledger("7353.62 log points", 73.5361805, "REPRODUCED", **PCT), F, none_cells,
        expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the half-unit leg, which does not hold"],
        forbid=["C2", "S20", "S21", "S22"])
    add("percent_print_seventeen_digits_agrees_scaled",
        marked_print_ledger("0.12345678901234567 percent", 0.0012345678901234567, "REPRODUCED", **PCT), F, none_cells,
        expect_err=[], forbid=QUIET)
    add("exponent_pp_print_truncation", marked_print_ledger("1e2 pp", 150, "REPRODUCED", comparison_leg="printed-truncation", **UWS),
        F, none_cells, expect_err=[], forbid=QUIET)
    add("exponent_percent_print_truncation_scaled", marked_print_ledger("1e4 percent", 150, "REPRODUCED", comparison_leg="printed-truncation", **PCT),
        F, none_cells, expect_err=[], forbid=QUIET)
    add("unit_word_sign_is_differs_printconv", marked_print_ledger("7346.27 percent", -7346.27, "DIFFERS", vs_print_reason="PRINTCONV"),
        F, member_cells("7346.27 percent", -7346.27), expect_err=[], forbid=QUIET)
    add("unit_word_truncation_scaled", marked_print_ledger("7346.27 percent", 73.46277912, "REPRODUCED", comparison_leg="printed-truncation", **PCT),
        F, none_cells, expect_err=[], forbid=QUIET)
    add("unit_word_truncation_scaled_half_unit_fails", marked_print_ledger("7346.27 percent", 73.46277912, "REPRODUCED", **PCT),
        F, none_cells, expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the half-unit leg, which does not hold"],
        forbid=["C2", "S20", "S21", "S22"])
    add("bare_noun_print_token_reading", marked_print_ledger("7361.72 years", 7361.7212, "REPRODUCED",
                                                             comparison_class="token-reading", printed_parsed="7361.72", printed_decimals=2),
        F, none_cells, expect_err=[], forbid=QUIET)
    add("bare_noun_print_plain_refused", marked_print_ledger("7361.72 years", 7361.7212, "REPRODUCED"), F, none_cells,
        expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the half-unit leg, which does not hold"],
        forbid=["C2", "S20", "S21", "S22"])
    #     printed_parsed is the number this tool reads from the print under the class: a recorded
    #     reading that is another number is S16's refusal
    add("printed_parsed_cross_check", marked_print_ledger("7346.27 percent", 7346.268, "REPRODUCED", printed_parsed="7346.2", printed_decimals=2, **UWS),
        F, none_cells, expect_err=["S16 value 't2_c1_s' printed_parsed '7346.2' is not the number this tool reads from the print '7346.27 percent' under comparison_class unit-word-stripped"],
        forbid=["C2", "S21"])
    # 2. class 1 fixture shape: multistart cells booked with no multistart rows and no
    #    statement; the reformulation gain booked 2.5 with no timed row and no statement
    led = L()
    led["alternatives"] = [a for a in led["alternatives"] if a["exercise"] != "multistart"]
    add("i1_unsupported", led, F.replace(
        "- **largest_reformulation_gain**: 1 — checked; no qualifying reformulation "
        "(logs/improvement_run1.log)\n", "").replace(
        "- multistart: champion t1_c2_b, best of 10 starts -55.5 against "
        "8.7654321, change 7.331693 (logs/multistart_run1.log).\n", ""),
        {"multistart_eligible": "yes", "largest_multistart_change": "7.33",
         "largest_multistart_published_rounded": "-8.77",
         "largest_multistart_published_full": "-8.77",
         "largest_multistart_alternative_full": "-55.5",
         "largest_reformulation_gain": "2.5"},
        expect_err=["S21 multistart_eligible=yes but the ledger holds no multistart row: the chain derives no",
                    "S20 largest_multistart_change=",
                    "S20 largest_multistart_published_rounded=",
                    "S20 largest_multistart_published_full=",
                    "S20 largest_multistart_alternative_full=",
                    "S21 largest_reformulation_gain booked '2.5' but the chain derives '1'"])
    # 3. class 2 specimen shape: the multistart cell booked 7.34 where the ledger derives
    #    7.3317; _published_full = the printed string with its sign dropped; _alternative_full
    #    with the other sign
    add("i2_contradiction", L(), F,
        {"largest_multistart_change": "7.34", "largest_multistart_published_full": "8.77",
         "largest_multistart_alternative_full": "-55.5"},
        expect_err=["S21 largest_multistart_change booked '7.34'",
                    "S21 largest_multistart_published_full booked '8.77'",
                    "S21 largest_multistart_alternative_full booked '-55.5'"])
    # 4. class 2, two-champions shape: two statements of one field, no supersession marker
    add("i2_two_statements", L(), F + "- **largest_reformulation_gain**: 3.3 — earlier run\n", {},
        expect_err=["S21 findings.md states largest_reformulation_gain more than once"])
    # 4b. the same with the later line marked superseded: no S21 (c)
    add("i2_superseded_ok", L(), F + "- **largest_reformulation_gain**: 3.3 — superseded by "
        "the sentinel above\n", {}, expect_err=[], forbid=["S21 findings.md states"])
    # 5. class 3 shape: reformulation gain 4.2 with no timed row, beside a
    #    findings statement whose only cited source is improvement/RECEIPT.md: the cell is
    #    not the ledger's derivation (S21: the sentinel 1 by absence; the statement fills
    #    nothing) and the statement's evidence sits in a write-up file (S22)
    add("i3_receipt_only", L(), F.replace(
        "- **largest_reformulation_gain**: 1 — checked; no qualifying reformulation "
        "(logs/improvement_run1.log)\n",
        "- **largest_reformulation_gain**: 4.2 — 6.3 s / 1.5 s medians, see "
        "improvement/RECEIPT.md and improvement/improve_analysis_results.json\n"),
        {"largest_reformulation_gain": "4.2"},
        expect_err=["S22 largest_reformulation_gain: findings.md L9 states 4.2 and cites",
                    "S21 largest_reformulation_gain booked '4.2' but the chain derives '1'"])
    # 6. C4: (a) a gain BELOW 1 is booked -- WORKFLOW.md 7.2 books One if
    #    no qualifying speedup was found, and a ratio below 1 is no speedup: an error; the derived
    #    ceiling is max(1, best), so a ledger whose timed row gives 0.97 books 1 cleanly
    led = L()
    for al in led["alternatives"]:
        if al["exercise"] == "reimplementation":
            al["seconds"], al["baseline_seconds"] = 41.2, 40.0          # 0.97: slower, no speedup
    add("c4_gain_below_one", led, F.replace("- **largest_reimplementation_gain**: 16 —", "- **largest_reimplementation_gain**: 0.97 —"),
        {"largest_reimplementation_gain": "0.97"},
        expect_err=["C4 largest_reimplementation_gain booked 0.97 below 1"])
    add("c4_gain_one_from_slower_row", led, F.replace("- **largest_reimplementation_gain**: 16 —", "- **largest_reimplementation_gain**: 1 —"),
        {"largest_reimplementation_gain": "1", "largest_reimplementation_baseline": "40.0"},
        expect_err=[], forbid=["C4"])
    #    (b) the baseline is the selected attempt's measured baseline runtime, whatever its ratio (WORKFLOW.md 7.2 row
    #    `largest_{reimplementation, reformulation}_baseline`: the runtime of the baseline against which
    #    the gain is measured, a row that books no runtime sentinel): the slower row's
    #    baseline_seconds 40.0 beside the gain 1 equals the chain function's rendering -- quiet
    add("c4_baseline_runtime_beside_gain_one", led, F.replace("- **largest_reimplementation_gain**: 16 —", "- **largest_reimplementation_gain**: 1 —"),
        {"largest_reimplementation_gain": "1", "largest_reimplementation_baseline": "40.0"},
        expect_err=[], forbid=["C4", "S20", "S21", "S22"])
    #    (b') One booked as the baseline beside the timed row is an error under C4 (the
    #    row's baseline_seconds named) and under S21 (the chain function's runtime)
    add("c4_baseline_sentinel_beside_timed_row", led, F.replace("- **largest_reimplementation_gain**: 16 —", "- **largest_reimplementation_gain**: 1 —"),
        {"largest_reimplementation_gain": "1", "largest_reimplementation_baseline": "1"},
        expect_err=["C4 largest_reimplementation_baseline booked 1 beside a timed reimplementation row (reimpl_t1_c1_b, baseline_seconds 40)",
                    "S21 largest_reimplementation_baseline booked '1' but the chain derives '40.0'"])
    #    (b'') no timed reformulation row: the reformulation baseline is BLANK on the chain function's card
    #    (nothing measured; the gain books 1 by absence), and One booked there is an error -- C4
    #    names the WORKFLOW.md 7.2 row, S20 the missing basis
    def _blank_baseline_probe(cd, rep):
        fields_nb, _rep_nb = gen.derive(cd)
        if fields_nb.get("largest_reformulation_gain") != "1" or fields_nb.get("largest_reformulation_baseline") != "":
            rep.err("C4-VENDOR", "the chain function rendered largest_reformulation_gain %r / baseline %r with no "
                    "timed reformulation row, not 1 / blank" % (fields_nb.get("largest_reformulation_gain"),
                                                                fields_nb.get("largest_reformulation_baseline")))
    add("c4_baseline_blank_without_timed_row_derive", L(), F, {}, expect_err=[], forbid=["C4-VENDOR"],
        runner=_blank_baseline_probe)
    add("c4_baseline_sentinel_without_timed_row", L(), F, {"largest_reformulation_baseline": "1"},
        expect_err=["C4 largest_reformulation_baseline booked 1 with no timed reformulation row over a reproducing base",
                    "S20 largest_reformulation_baseline='1' has no basis: the ledger derives nothing (no timed reformulation row over a reproducing base"])
    #    (c) a gain above 1 with NO runtime record of its exercise: a WARNING while
    #    C4_NO_RECORD_WARN_ONLY is True (the case stays VALID) -- the shape of 5b
    #    (a2) quiet above 1: a gain of 1.002 with its baseline 3.0 is no contradiction
    led = L()
    for al in led["alternatives"]:
        if al["exercise"] == "reimplementation":
            al["seconds"], al["baseline_seconds"] = 2.994, 3.0          # 1.002
    add("c4_gain_above_one_baseline_quiet", led, F.replace("- **largest_reimplementation_gain**: 16 —", "- **largest_reimplementation_gain**: 1.002 —"),
        {"largest_reimplementation_gain": "1.002", "largest_reimplementation_baseline": "3.0"},
        expect_err=[], forbid=["C4"])
    #    (b2) the below-1 test reads 0.999 as 1 (the gain is not "below 1"), and the baseline 40.0 beside it is
    #    the measured runtime the chain function renders: nothing to flag
    led = L()
    for al in led["alternatives"]:
        if al["exercise"] == "reimplementation":
            al["seconds"], al["baseline_seconds"] = 40.04, 40.0         # 0.999
    add("c4_gain_0999_is_one", led, F.replace("- **largest_reimplementation_gain**: 16 —", "- **largest_reimplementation_gain**: 0.999 —"),
        {"largest_reimplementation_gain": "0.999", "largest_reimplementation_baseline": "40.0"},
        expect_err=[],
        forbid=["C4 largest_reimplementation_gain booked 0.999 below 1", "C4 largest_reimplementation_baseline",
                "S20 largest_reimplementation_baseline", "S21 largest_reimplementation_baseline"])
    #    (b3) a ratio of exactly one (a variant timed identical to its baseline) is no qualifying speedup: the
    #    chain renders the gain 1 through the chain module gen_database_md.py (the clamp reads best <= 1) with the baseline 40.0,
    #    the measured runtime, and C4 sees nothing to flag; derive() itself returns 1 / 40.0
    led = L()
    for al in led["alternatives"]:
        if al["exercise"] == "reimplementation":
            al["seconds"], al["baseline_seconds"] = 40.0, 40.0          # exactly 1
    add("c4_gain_exactly_one_renders_sentinel", led, F.replace("- **largest_reimplementation_gain**: 16 —", "- **largest_reimplementation_gain**: 1 —"),
        {}, expect_err=[], forbid=["C4", "S20", "S21", "S22"])
    def _exactly_one_probe(cd, rep):
        fields_one, _rep_one = gen.derive(cd)
        if fields_one.get("largest_reimplementation_gain") != "1" or fields_one.get("largest_reimplementation_baseline") != "40.0":
            rep.err("C4-VENDOR", "the chain function rendered largest_reimplementation_gain %r / baseline %r for a "
                    "ratio of exactly 1, not 1 / 40.0" % (fields_one.get("largest_reimplementation_gain"),
                                                          fields_one.get("largest_reimplementation_baseline")))
    add("c4_gain_exactly_one_baseline_runtime_derive", led,
        F.replace("- **largest_reimplementation_gain**: 16 —", "- **largest_reimplementation_gain**: 1 —"), {},
        expect_err=[], forbid=["C4-VENDOR"], runner=_exactly_one_probe)
    #    (b4) a sub-1 ratio renders as 1 / the measured baseline through the chain module: the
    #    card IS the chain's rendering, nothing flagged; and derive()
    #    itself returns 1 / 40.0.
    led = L()
    for al in led["alternatives"]:
        if al["exercise"] == "reimplementation":
            al["seconds"], al["baseline_seconds"] = 41.2, 40.0          # 0.97
    def _derive_probe(cd, rep):
        fields_sub1, _rep_sub1 = gen.derive(cd)
        if fields_sub1.get("largest_reimplementation_gain") != "1" or fields_sub1.get("largest_reimplementation_baseline") != "40.0":
            rep.err("C4-VENDOR", "the chain function rendered largest_reimplementation_gain %r / baseline %r for a "
                    "0.97 ratio, not 1 / 40.0" % (fields_sub1.get("largest_reimplementation_gain"), fields_sub1.get("largest_reimplementation_baseline")))
    add("c4_sub1_ratio_renders_one_via_vendored_copy_derive", led,
        F.replace("- **largest_reimplementation_gain**: 16 —", "- **largest_reimplementation_gain**: 1 —"), {},
        expect_err=[], forbid=["C4-VENDOR"], runner=_derive_probe)
    add("c4_sub1_ratio_renders_one_via_vendored_copy", led, F.replace("- **largest_reimplementation_gain**: 16 —", "- **largest_reimplementation_gain**: 1 —"),
        {}, expect_err=[], forbid=["C4", "S20", "S21", "S22"])
    #    (c2) an untimeable run (seconds 0) against a positive baseline is Inf, not "no record"
    led = L()
    for al in led["alternatives"]:
        if al["exercise"] == "reimplementation":
            al["seconds"], al["baseline_seconds"] = 0, 40.0
    #    (S14 refuses a seconds of 0 on its own line, and the chain function reads the row as untimed and derives
    #    1 -- both said; C4 itself reads the record as Inf and neither warns "no record" nor errors)
    add("c4_untimed_zero_seconds_is_inf", led, F.replace("- **largest_reimplementation_gain**: 16 —", "- **largest_reimplementation_gain**: Inf —"),
        {"largest_reimplementation_gain": "Inf", "largest_reimplementation_baseline": "40.0"},
        expect_err=["S14 alternative 'reimpl_t1_c1_b' seconds must be a positive number",
                    "S21 largest_reimplementation_gain booked 'Inf' but the chain derives '1'"],
        forbid=["C4"])
    #    the untimed-rows wording apart from the no-rows wording
    led = L()
    for al in led["alternatives"]:
        if al["exercise"] == "reimplementation":
            al["seconds"], al["baseline_seconds"] = None, None
            al["machine"], al["runs"], al["statistic"] = None, None, None
    add("c4_untimed_rows_worded", led, F.replace("- **largest_reimplementation_gain**: 16 —", "- **largest_reimplementation_gain**: 16 —"),
        {"largest_reimplementation_gain": "16"},
        expect_err=["S21 largest_reimplementation_gain booked '16' but the chain derives '1'"],   # the chain's reading of the override, as in c7_full_is_the_alternative
        expect_warn=["C4 largest_reimplementation_gain=16 booked above 1 with 1 reimplementation row(s) in the ledger, none timed"])

    def c4_flag_off(cd, rep):
        global C4_NO_RECORD_WARN_ONLY
        C4_NO_RECORD_WARN_ONLY = False
        try:
            validate(cd, rep)
        finally:
            C4_NO_RECORD_WARN_ONLY = True

    def c7_flag_off(cd, rep):
        global C7_PRINT_CONTRACT_WARN_ONLY
        C7_PRINT_CONTRACT_WARN_ONLY = False
        try:
            validate(cd, rep)
        finally:
            C7_PRINT_CONTRACT_WARN_ONLY = True
    add("c4_no_record_flag_off", L(), F.replace(
        "- **largest_reformulation_gain**: 1 — checked; no qualifying reformulation "
        "(logs/improvement_run1.log)\n",
        "- **largest_reformulation_gain**: 4.2 — 6.3 s / 1.5 s medians "
        "(logs/improve_analysis_run1.log; see also improvement/RECEIPT.md)\n"),
        {"largest_reformulation_gain": "4.2"}, runner=c4_flag_off,
        expect_err=["C4 largest_reformulation_gain=4.2 booked above 1 with no runtime record of the reformulation exercise in the ledger"])
    add("c7_flag_off", L(), F, {"largest_multistart_published_full": "-55.5"}, runner=c7_flag_off,
        expect_err=["C7 largest_multistart_published_full booked -55.5 does not print as its _published_rounded -8.77"])
    add("c4_no_record_warns", L(), F.replace(
        "- **largest_reformulation_gain**: 1 — checked; no qualifying reformulation "
        "(logs/improvement_run1.log)\n",
        "- **largest_reformulation_gain**: 4.2 — 6.3 s / 1.5 s medians "
        "(logs/improve_analysis_run1.log; see also improvement/RECEIPT.md)\n"),
        {"largest_reformulation_gain": "4.2"},
        expect_err=["S21 largest_reformulation_gain booked '4.2' but the chain derives '1'"],
        expect_warn=["C4 largest_reformulation_gain=4.2 booked above 1 with no runtime record"],
        forbid=["C4 largest_reformulation_gain=4.2 booked above 1 with no runtime record of the reformulation exercise: error"])
    # 7. C7 the print contract: a numeric _published_full must
    #    print as its _published_rounded at the printed digits; the failing shape is a
    #    _published_full equal to the _alternative_full while the rounded prints another number
    add("c7_full_is_the_alternative", L(), F,
        {"largest_multistart_published_full": "-55.5"},
        expect_err=["S21 largest_multistart_published_full booked '-55.5'"],          # the chain's own reading of the override
        expect_warn=["C7 largest_multistart_published_full booked -55.5 does not print as its _published_rounded -8.77"])
    add("c7_dash_decides_nothing", L(), F,
        {"earliest_rundifference_published_full": "\u2014"}, expect_err=[], forbid=["C7"])
    #    a card booking, by hand, the fixture's DIFFERS value (printed -8.77, reproduced 8.7654321) as
    #    the multistart champion's full: a DIFFERS status carves nothing out of the read or the fence -- the pair
    #    is read at printed decimals, under no named convention and under no scale (a sign flip is
    #    none), meets no stated fence, and the multistart row is the print contract's deterministic
    #    class (a warning while C7_PRINT_CONTRACT_WARN_ONLY is True); S21 refuses the cell
    add("c7_differs_champion_meets_the_fence", L(), F,
        {"largest_multistart_published_full": "8.7654321"},
        expect_err=["S21 largest_multistart_published_full booked '8.7654321'"],
        expect_warn=["C7 largest_multistart_published_full booked 8.7654321 does not print as its _published_rounded -8.77 "
                     "at its printed place (dec=2; prints 8.77) and the champion row t1_c2_b states no tolerance: "
                     "a deterministic champion"])
    #    earliest_rundifference: the package's own full-precision value of the print must print as it
    add("c7_earliest_package_value", L(), F, {"earliest_rundifference_published_full": "43.60259"},
        expect_err=["S20 earliest_rundifference_published_full='43.60259' has no basis"],   # no statement backs the override
        expect_warn=["C7 earliest_rundifference_published_full booked 43.60259 does not print as its _published_rounded -8.77"])
    add("c7_earliest_package_value_ok", L(), F, {"earliest_rundifference_published_full": "-8.7712"},
        expect_err=["S20 earliest_rundifference_published_full='-8.7712' has no basis"], forbid=["C7 earliest_rundifference"])
    # 5b. the same statement citing a logs/*.log: no S22; the cell is still not the
    #     ledger's derivation (the timed row is owed: S21)
    add("i3_log_cited", L(), F.replace(
        "- **largest_reformulation_gain**: 1 — checked; no qualifying reformulation "
        "(logs/improvement_run1.log)\n",
        "- **largest_reformulation_gain**: 4.2 — 6.3 s / 1.5 s medians "
        "(logs/improve_analysis_run1.log; see also improvement/RECEIPT.md)\n"),
        {"largest_reformulation_gain": "4.2"},
        expect_err=["S21 largest_reformulation_gain booked '4.2' but the chain derives '1'"],
        forbid=["S22"])
    # 5d. a statement citing a write-up file alone, of a cell the ledger also derives: an error
    # (never a write-up file; the statement is replaced by one citing the
    # log), the ledger's derivation notwithstanding
    add("i3_derived_receipt", L(), F + "- **largest_reimplementation_gain**: 16 — see "
        "improvement/RECEIPT.md\n", {},
        expect_err=["S22 largest_reimplementation_gain: findings.md L10 states 16 and cites "
                    "improvement/RECEIPT.md alone -- a receipt, not among the "
                    "permitted sources of a fact (the article, the appendix, the package, the "
                    "code, the numerical output in logs/*.log); the numbers belong in a "
                    "logs/<step>_<UTCstamp>.log and in ledger rows (the cell is the ledger's "
                    "derivation; the statement's evidence still sits in a receipt -- replace the "
                    "citation with the logs/*.log)"],
        forbid=["S21 largest_reimplementation_gain"])
    # 5e. a documentation reading cited to a write-up file: a warning (the write-up is
    # where the reading was written down, not the evidence for a number)
    add("i3_reading_receipt", L(), F.replace(
        "- **declares_runnable**: yes — the package README declares the data sufficient",
        "- **declares_runnable**: yes — see improvement/RECEIPT.md"), {}, expect_err=[],
        expect_warn=["S22 declares_runnable: findings.md L2 states yes and cites "
                     "improvement/RECEIPT.md alone"])
    # 6. eligibility (WORKFLOW.md 5b step 1 and the WORKFLOW.md 7.2 rows: a judgement of this
    #    audit -- "we can reproduce" -- never a record of whether the exercise ran;
    #    WORKFLOW.md 7.2): rows over a printed reproducing base force yes; where none
    #    does, the cell is no (the inference chain: from the ledger alone, a findings call
    #    the cross-check); rows over a value that is no reproducing base (a
    #    null reproduced value, or -- 6f -- a reproduction that differs from its print: a
    #    reconstruction's numbers, not the archive's) are not evidence of eligibility
    led = L()
    led["alternatives"] = [a for a in led["alternatives"] if a["exercise"] != "dropobs"]
    add("elig_yes_no_rows", led, F, {"dropobs_eligible": "yes"},
        expect_err=["S21 dropobs_eligible=yes but the ledger holds no dropobs row: the chain derives no"])
    add("elig_no_with_rows", L(), F, {"dropobs_eligible": "no"},
        expect_err=["S21 dropobs_eligible=no while the ledger holds 2 dropobs row(s)"])
    # 6b. the flag yes with no rows: the card the chain renders books no (the statement fills
    #     no cell) and the statement contradicts the derivation (an error, naming the line)
    add("elig_flag_yes_no_rows_owed", led,
        F + "- **dropobs_eligible**: yes -- a reproducible point estimate with its printed "
            "standard error; the drop-one refits are owed\n",
        {}, expect_err=["S21 dropobs_eligible booked 'no' (ledger-derived) but findings.md L10 states 'yes': "
                        "the statement contradicts the ledger"],
        forbid=["S20 dropobs_eligible"])
    # 6c. the flag no with no rows: no, nothing owed (a control)
    add("elig_flag_no_no_rows", led,
        F + "- **dropobs_eligible**: no -- no reproduced point estimate carries an "
            "inferential statistic implying an independent unit\n",
        {}, expect_err=[], forbid=["S20 dropobs_eligible", "S21 dropobs_eligible"])
    # 6d. rows over a reproducing base force yes over a findings no: the card the chain
    #     renders books yes and the statement contradicts it (an error either way);
    #     the same card overridden to no is the S21 of 6. with the base named
    add("elig_rows_force_yes_over_stmt_no", L(),
        F + "- **dropobs_eligible**: no -- no reproduced estimate carries an independent unit\n", {},
        expect_err=["S21 dropobs_eligible booked 'yes' (ledger-derived) but findings.md L"])
    add("elig_rows_force_yes_card_no", L(), F, {"dropobs_eligible": "no"},
        expect_err=["S21 %s=no while the ledger holds %d %s row(s) over a printed reproducing base"
                    % ("dropobs_eligible", 2, "dropobs")])
    # 6e. rows over a value with NO port value (a precision row varying a value the audit has
    #     not reproduced: an IN-PROGRESS row): the cell is no (the rows are not evidence) --
    #     with the flag no in findings.md the statement agrees (a note, never an error); with
    #     findings.md silent a booked yes differs from the derivation; with the flag yes the
    #     statement contradicts the derivation (an error: the run over a printed value is owed)
    def unreproduced_base_ledger():
        led = L()
        with_row(led, V("t4_c1_p", "Table 4 col 1 pi", None, "IN-PROGRESS"),
                 {"appearance_id": "article_body_p15_1", "value_id": "t4_c1_p",
                  "doc": "article", "section": "body", "page": "15", "seq": 1,
                  "element": "Table 4", "location": "t4_r1_c1", "detail": "col 1", "published": "0.50",
                  "inferential": []},
                 {"alternative_id": "precision_t4_c1_p_x10", "value_id": "t4_c1_p",
                  "exercise": "precision", "variant": "10x draws",
                  "value": 0.5012, "seconds": None, "baseline_seconds": None,
                  "machine": None, "runs": None, "statistic": None})
        return led
    add("elig_unreproduced_base_retired", unreproduced_base_ledger(),
        F + "- **precision_eligible**: no -- the precision row varies a value not yet reproduced; "
            "the row is not evidence\n",
        {}, expect_err=[],
        forbid=["S21 precision_eligible", "S20 precision_eligible"])
    add("elig_unreproduced_base_silent", unreproduced_base_ledger(), F,
        {"precision_eligible": "yes"},
        expect_err=["S21 precision_eligible=yes but the ledger's 1 precision row(s) sit over no "
                    "reproducing base"],
        forbid=["S20 precision_eligible"])
    # 6f. the dependants (WORKFLOW.md 7.2 rows multistart_eligible / precision_eligible: "Yes for cases
    #     where improvement_eligible=yes and ..."): a findings call of precision yes beside
    #     improvement no books no, and a card booking the yes is an error
    led = L()
    led["alternatives"] = [x for x in led["alternatives"] if x["exercise"] not in ("reimplementation", "reformulation", "multistart", "precision")]
    add("elig_dependant_beside_improvement_no", led,
        F + "- **improvement_eligible**: no -- nothing numerical\n- **precision_eligible**: yes -- a simulation\n",
        {"precision_eligible": "yes"},
        expect_err=["S21 precision_eligible=yes beside improvement_eligible='no'"],
        forbid=["S20 precision_eligible"])
    # 6g. the record among several statements: a statement withdrawn at its value is never the
    #     record (the live table row is: the contradiction names the table row's line, not the
    #     withdrawn bullet that would agree), a later statement that supersedes the earlier one is
    #     (the contradiction names the later line), and two live differing values without a
    #     marker are the S21 (c) error with no record
    led = L()
    led["alternatives"] = [x for x in led["alternatives"] if x["exercise"] != "dropobs"]
    add("elig_record_retired_line", led,
        F + "- **dropobs_eligible**: no -- retired: the unit is not independent\n| dropobs_eligible | yes |\n",
        {}, expect_err=["S21 dropobs_eligible booked 'no' (ledger-derived) but findings.md L11 states 'yes'"],
        forbid=["S20 dropobs_eligible", "S21 findings.md states dropobs_eligible more than once"])
    add("elig_record_two_live_values", led,
        F + "- **dropobs_eligible**: yes -- owed\n| dropobs_eligible | no |\n", {},
        expect_err=["S21 findings.md states dropobs_eligible more than once with different values"])
    add("elig_record_later_supersedes", led,
        F + "- **dropobs_eligible**: no -- the earlier call\n- **dropobs_eligible**: yes \u2014 supersedes the "
        "earlier `no`: the unit is independent after all\n", {},
        expect_err=["S21 dropobs_eligible booked 'no' (ledger-derived) but findings.md L11 states 'yes'"],
        forbid=["S20 dropobs_eligible", "S21 findings.md states dropobs_eligible more than once"])
    # 6i. string-valued cells on a multi-statement line: a value ends before the joint that
    #     introduces the next statement, a `_published_inferential` value keeps its
    #     semicolons, a printed string keeps its stars and loses its quotes -- the card the
    #     chain renders agrees with each (no "contradicts the ledger")
    add("elig_string_cells_comma_joined", L(),
        F + "- Database cells this carries to `card/database.md`: `earliest_nonrunnable` = none, "
        "`largest_dropobs_published_inferential` = SE=(0.456), `largest_dropobs_published_rounded` = 1.23. "
        "`declares_runnable` stays `yes` (WORKFLOW.md 7.2) and the four `*_eligible` cells stand as booked.\n",
        {}, expect_err=[], forbid=["S21 largest_dropobs_published", "S21 earliest_nonrunnable"])
    led = L()
    led["appearances"][0]["inferential"] = [{"stat": "SE", "printed": "(0.456)"},
                                            {"stat": "Group cluster SE", "printed": "(0.003)"}]
    add("elig_string_cells_semicolons", led,
        F + "- **largest_dropobs_published_inferential**: SE=(0.456); Group cluster SE=(0.003) \u2014 Table 1 "
        "prints two standard errors beneath the column (1) coefficient\n",
        {}, expect_err=[], forbid=["S21 largest_dropobs_published_inferential"])
    led = L()
    led["appearances"][0]["published"] = "1.23***"
    add("elig_string_cells_stars_and_quotes", led,
        F + "- The champion (no floor). `largest_dropobs_change` = 0.020656136087484876; "
        "`largest_dropobs_published_rounded` = 1.23***; `largest_dropobs_published_inferential` = SE=(0.456); "
        "`largest_dropobs_published_full` = 1.2345\n- `largest_multistart_published_rounded` = \"-8.77\"\n",
        {}, expect_err=[], forbid=["S21 largest_dropobs_", "S21 largest_multistart_published_rounded"])
    # 6i-b. the inferential grammar bounds a value followed by prose, a trailing parenthetical
    #       remark is not part of a printed string, the last value of a line loses its period
    led = L()
    led["appearances"][0]["published"] = "1.23"
    add("elig_string_cells_prose_after", led,
        F + "- `largest_dropobs_published_inferential` = SE=(0.456) are the printed companions of "
        "`article_body_p12_1`; `largest_dropobs_published_rounded` = 1.23 (appearance `article_body_p12_1`).\n"
        "- **largest_dropobs_change**: 0.020656136087484876.\n",
        {}, expect_err=[], forbid=["S21 largest_dropobs_"])
    # 6j. two statements of one numeric cell at two precisions are one value (the record's
    #     distinctness is the chain function's statement_agrees, S21 (c)'s too): no S21 (c)
    #     line on the statements; the cell they state, which the ledger does not derive (no
    #     dropobs row), has no basis all the same (S20: the statement fills no cell)
    led = L()
    led["alternatives"] = [x for x in led["alternatives"] if x["exercise"] != "dropobs"]
    add("elig_record_coarser_precision", led,
        F + "- **dropobs_eligible**: yes -- the refit is owed\n"
        "- **largest_dropobs_change**: 0.0207 (logs/dropobs_run1.log)\n"
        "- **largest_dropobs_change**: 0.02066 (logs/dropobs_run1.log) \u2014 restated at four digits\n",
        {"largest_dropobs_change": "0.0207"},
        expect_err=["S20 largest_dropobs_change='0.0207' has no basis: the ledger derives nothing"],
        forbid=["S21 findings.md states largest_dropobs_change"])
    # 6k. a terminal sentence period is not the string's: a ledger value that ends in one and
    #     the statement the reader bounded before it agree
    led = L()
    led["appearances"][0]["published"] = "one quarter, as printed in the text."
    led["values"][0].update(FLAGGED)
    add("elig_string_cells_terminal_period", led,
        F + "- **largest_dropobs_published_rounded**: one quarter, as printed in the text.\n",
        {}, expect_err=[], forbid=["S21 largest_dropobs_published_rounded"])
    # 6l. a marked name inside the explanation of a line's own statement is a mention: no
    #     false "states twice" from the dependency clause
    led = L()
    led["alternatives"] = [x for x in led["alternatives"] if x["exercise"] == "dropobs"]
    add("elig_clause_initial_mention", led,
        F + "- **improvement_eligible**: no -- nothing numerical\n"
        "- **multistart_eligible**: no -- requires `improvement_eligible` = yes and a reproduced point estimate "
        "handed to an optimizer; nothing was run. Flip condition: `improvement_eligible` = yes and such an "
        "estimate reproduced.\n",
        {}, expect_err=[], forbid=["S21 findings.md states improvement_eligible", "S21 multistart_eligible"])
    # 6m. an arithmetic statement of a gain states its result
    add("elig_arithmetic_gain", L(),
        F + "- **largest_reimplementation_gain**: 16 \u2014 restated\n"
        "- **largest_reimplementation_gain**: 40.0/2.5 = 16 \u2014 restated as the ratio of the medians\n",
        {}, expect_err=[], forbid=["S21 findings.md states largest_reimplementation_gain", "S20 largest_reimplementation_gain"])
    # 6n. a card with no ledger: the chain renders every chain cell blank (nothing derived; the
    #     findings calls fill no cell) and the validator accepts the blank card, naming the
    #     statements that fill nothing on info lines
    def no_ledger(cd):
        os.remove(os.path.join(cd, "ledger", "ledger.json"))
        fields, _ = gen.derive(cd)
        with open(os.path.join(cd, "card", "database.md"), "w", encoding="utf-8") as f:
            f.write(gen.render(fields))
    add("elig_dependants_no_ledger", L(),
        "- **declares_runnable**: yes\n- **dropobs_eligible**: no -- nothing reproduced\n"
        "- **improvement_eligible**: no -- nothing numerical\n- **precision_eligible**: yes -- a simulation\n"
        "- **multistart_eligible**: yes -- an optimizer\n",
        {}, runner=chain_only, after=no_ledger, expect_err=[],
        expect_warn=["S20 ledger/ledger.json missing"], forbid=["S21", "S20 precision", "S20 declares_runnable"])
    def _no_ledger_probe(cd, rep):
        fields_nl, _ = gen.derive(cd)
        booked = {k: v for k, v in fields_nl.items() if v and k not in CHAIN_METADATA}
        if booked:
            rep.err("NOLEDGER-VENDOR", "the chain function filled %r with no ledger" % booked)
    add("elig_dependants_no_ledger_derive", L(),
        "- **declares_runnable**: yes\n- **dropobs_eligible**: no -- nothing reproduced\n"
        "- **improvement_eligible**: no -- nothing numerical\n- **precision_eligible**: yes -- a simulation\n"
        "- **multistart_eligible**: yes -- an optimizer\n- **earliest_nonrunnable**: body\n"
        "- **extension_found**: yes\n- **extension_type**: sensitivity\n",
        {}, runner=_no_ledger_probe, after=no_ledger, expect_err=[], forbid=["NOLEDGER-VENDOR"])
    # 6h. the gains select over rows with a reproduced base: a timed reimplementation row over
    #     a value with no port value and a findings yes books the sentinel 1 and the baseline
    #     blank (nothing measured over a reproducing base)
    led = unreproduced_base_ledger()
    led["alternatives"] = [x for x in led["alternatives"] if x["exercise"] not in ("reimplementation", "reformulation", "precision")]
    led["alternatives"].append({"alternative_id": "reimpl_t4_c1_p", "value_id": "t4_c1_p", "exercise": "reimplementation",
                                "variant": "vectorised loop", "value": 0.5,
                                "seconds": 2.5, "baseline_seconds": 10.0, "machine": "8-core node", "runs": 5,
                                "statistic": "median"})
    add("elig_gain_over_baseless_row", led,
        F + "- **improvement_eligible**: yes -- a reproduced simulated moment elsewhere\n",
        {"largest_reimplementation_gain": "1", "largest_reimplementation_baseline": ""},
        expect_err=["S13 alternative 'reimpl_t4_c1_p' (reimplementation) value must agree with reproduced"],
        forbid=["S21 largest_reimplementation", "C4"])
    def _baseless_probe(cd, rep):
        fields_bl, _rep_bl = gen.derive(cd)
        if fields_bl.get("largest_reimplementation_gain") != "1" or fields_bl.get("largest_reimplementation_baseline") != "":
            rep.err("C4-VENDOR", "the chain function rendered largest_reimplementation_gain %r / baseline %r over a "
                    "timed row with no reproducing base, not 1 / blank" % (fields_bl.get("largest_reimplementation_gain"),
                                                                         fields_bl.get("largest_reimplementation_baseline")))
    add("elig_gain_over_baseless_row_derive", led,
        F + "- **improvement_eligible**: yes -- a reproduced simulated moment elsewhere\n",
        {}, expect_err=[], forbid=["C4-VENDOR"], runner=_baseless_probe)
    add("elig_unreproduced_base_flag_yes", unreproduced_base_ledger(),
        F + "- **precision_eligible**: yes -- a reproduced simulated moment elsewhere in the "
            "table; its precision run is owed\n",
        {}, expect_err=["S21 precision_eligible booked 'no' (ledger-derived) but findings.md L10 states 'yes'"],
        forbid=["S20 precision_eligible"])
    # 6e'. the WORKFLOW.md 7.2 dependency: with improvement_eligible no (no improvement-class row), a findings
    #      statement of yes on multistart_eligible or precision_eligible is the same S21 ERROR as on any
    #      eligibility cell (one severity for the four; the message names the dependency), and the chain
    #      books no with ONE note per cell naming one reason (the dependency), never a second
    def dependency_ledger():
        led = L()
        led["alternatives"] = [al for al in led["alternatives"] if al["exercise"] == "dropobs"]
        return led
    dependency_findings = F.replace(
        "- reimplementation: 40.0 s -> 2.5 s, gain 16 (logs/improvement_run1.log).\n", "").replace(
        "- multistart: champion t1_c3_m, best of 10 starts 55.5 against -8.7654321, change 7.331693 (logs/multistart_run1.log).\n", "") \
        + "- **precision_eligible**: yes -- a reproduced simulated moment; its precision run is owed\n" \
        + "- **multistart_eligible**: yes -- an optimizer estimate is reproduced\n"
    add("elig_dependency_flag_yes_is_error", dependency_ledger(), dependency_findings, {},
        expect_err=["S21 precision_eligible booked 'no' (ledger-derived) but findings.md L8 states 'yes': the statement "
                    "contradicts the ledger; the WORKFLOW.md 7.2 row requires improvement_eligible=yes and "
                    "improvement_eligible is 'no', so the chain books no",
                    "S21 multistart_eligible booked 'no' (ledger-derived) but findings.md L9 states 'yes': the statement "
                    "contradicts the ledger; the WORKFLOW.md 7.2 row requires improvement_eligible=yes and "
                    "improvement_eligible is 'no', so the chain books no"],
        forbid=["S20 precision_eligible", "S20 multistart_eligible"])
    def _dependency_notes_probe(cd, rep):
        _f, rep_d = gen.derive(cd)
        for fld in ("multistart_eligible", "precision_eligible"):
            ns = [n for n in rep_d["notes"] if n.startswith(fld + ":")]
            if len(ns) != 1 or not ns[0].startswith("%s: findings.md states yes while improvement_eligible is no" % fld):
                rep.err("ELIG-NOTE", "%s: the sidecar carries %d note(s) for one no, not one naming the dependency: %r"
                        % (fld, len(ns), ns))
    add("elig_dependency_one_note_one_reason", dependency_ledger(), dependency_findings, {},
        expect_err=[], forbid=["ELIG-NOTE"], runner=_dependency_notes_probe)
    # 6f. rows over a value whose status is DIFFERS (the eligibility rule: eligibility needs a
    #     chain that produces the printed value; no improvement on a value the port produces
    #     differently): such rows are no evidence of eligibility and no champion candidates,
    #     as rows over a null base are. A precision row over t1_c2_b (DIFFERS): the cell is no;
    #     a booked yes differs from the derivation; the flag no agrees (a note); the flag yes
    #     contradicts the derivation (an error).
    def differs_base_ledger(extra=()):
        led = L()
        led["alternatives"].append({"alternative_id": "precision_t1_c2_b_x10", "value_id": "t1_c2_b",
                                    "exercise": "precision", "variant": "10x draws",
                                    "value": 8.7661, "seconds": None, "baseline_seconds": None,
                                    "machine": None, "runs": None, "statistic": None})
        for row in extra:
            led["alternatives"].append(row)
        return led
    add("elig_differs_base_silent", differs_base_ledger(), F,
        {"precision_eligible": "yes"},
        expect_err=["S21 precision_eligible=yes but the ledger's 1 precision row(s) sit over no "
                    "reproducing base"],
        forbid=["S20 precision_eligible", "C5"])
    add("elig_differs_base_card_is_chain", differs_base_ledger(), F, {}, expect_err=[],
        forbid=["S20 precision_eligible", "S21 precision_eligible", "C5"])
    add("elig_differs_base_retired", differs_base_ledger(),
        F + "- **precision_eligible**: no -- the precision row varies a value whose reproduction "
            "differs from its print (t1_c2_b); retired\n",
        {}, expect_err=[],
        forbid=["S21 precision_eligible", "S20 precision_eligible", "C5"])
    add("elig_differs_base_flag_yes", differs_base_ledger(),
        F + "- **precision_eligible**: yes -- a reproduced simulated moment elsewhere in the "
            "table; its precision run is owed\n",
        {}, expect_err=["S21 precision_eligible booked 'no' (ledger-derived) but findings.md L10 states 'yes'"],
        forbid=["S20 precision_eligible", "C5"])
    #     a champion over a DIFFERS base is no champion: a second precision row over the
    #     agreeing t1_c1_b decides the cell alone; a card booking the DIFFERS row's change
    #     instead is refused by S21 and by C5, which reads the same predicate (one oracle)
    _agreeing_precision = {"alternative_id": "precision_t1_c1_b_x10", "value_id": "t1_c1_b",
                           "exercise": "precision", "variant": "10x draws",
                           "value": 1.2350, "seconds": None, "baseline_seconds": None,
                           "machine": None, "runs": None, "statistic": None}
    add("champion_over_differs_base_excluded", differs_base_ledger((_agreeing_precision,)), F,
        {}, expect_err=[], forbid=["C5", "S20 precision", "S21 precision", "S20 largest_precision",
                                   "S21 largest_precision"])
    add("champion_over_differs_base_booked", differs_base_ledger((_agreeing_precision,)), F,
        {"largest_precision_change": "7.7e-05", "largest_precision_published_rounded": "-8.77",
         "largest_precision_published_full": "8.7654321", "largest_precision_alternative_full": "8.7661"},
        expect_err=["S21 largest_precision_change booked '7.7e-05'",
                    "C5 largest_precision_change booked 7.7e-05 but ledger derives larger"])
    #     the same for the runtime records (C4 / largest_gain): a timed reimplementation row over
    #     the DIFFERS value is no candidate
    led = L()
    for al in led["alternatives"]:
        if al["alternative_id"] == "reimpl_t1_c1_b":
            al["value_id"], al["alternative_id"], al["value"] = "t1_c2_b", "reimpl_t1_c2_b", 8.7654321
    add("gain_over_differs_base_excluded", led,
        F.replace("- reimplementation: 40.0 s -> 2.5 s, gain 16 (logs/improvement_run1.log).\n", ""),
        {}, expect_err=[], forbid=["C4", "S20 largest_reimplementation", "S21 largest_reimplementation"])
    add("gain_over_differs_base_booked", led,
        F.replace("- reimplementation: 40.0 s -> 2.5 s, gain 16 (logs/improvement_run1.log).\n", ""),
        {"largest_reimplementation_gain": "16", "largest_reimplementation_baseline": "40.0"},
        expect_err=["S21 largest_reimplementation_gain booked '16' but the chain derives '1'"],
        expect_warn=["C4 largest_reimplementation_gain=16 booked above 1 with 1 reimplementation row(s) in "
                     "the ledger, the 1 timed one(s) over no reproducing base"],
        forbid=["C4 largest_reimplementation_gain booked 16 but"])
    # 6j. The tolerance fence (the README's `tolerance` row; fixtures fence_*): an exercise
    #     champion's _published_full need not print as its _published_rounded -- the pair is
    #     consistent when the champion row's named leg reaches the print (the port-mc-3se leg:
    #     within three times the port's own resampling error), or when the gap is inside the
    #     row's stated tolerance, inconsistent when it exceeds a stated one; a stochastic or
    #     quadrature champion (the precision exercise, or a port-own reproduced_se_method) whose
    #     row states no tolerance owes one (a warning naming the row); a deterministic champion
    #     is read at its printed decimals first and, not printing as its rounded with no
    #     tolerance, is the print contract's own class. The stochastic shape is synthetic: a
    #     simulated skewness printed 0.01387, reproduced 0.00243, its precision row 0.0029417.
    def fence_value(tolerance, status="DIFFERS", **kw):
        row = V("t4_c1_s", "Table 4 col 1 skewness of the simulated draw", 0.00243, status, log_checkable="no", logged="",
                tolerance=tolerance, reproduced_se=0.004, reproduced_se_method="mc-se", reproduced_se_n=400)
        if status == "DIFFERS":
            row["vs_print_reason"] = "MC-ERROR"
        row.update(kw)
        return row
    _fence_app = {"appearance_id": "article_body_p15_1", "value_id": "t4_c1_s", "doc": "article", "section": "body",
                  "page": "15", "seq": 1, "element": "Table 4", "location": "t4_r1_c1", "detail": "col 1", "published": "0.01387",
                  "inferential": []}
    _fence_precision = {"alternative_id": "precision_t4_c1_s_x10", "value_id": "t4_c1_s", "exercise": "precision",
                        "variant": "10x simulation draws", "value": 0.0029417,
                        "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    _fence_cells = {"largest_precision_change": gen.fmt_num(abs(0.0029417 - 0.00243) / 0.00243),
                    "largest_precision_published_rounded": "0.01387", "largest_precision_published_inferential": "",
                    "largest_precision_published_full": "0.00243", "largest_precision_alternative_full": "0.0029417"}

    def fence_ledger(value):
        led = L()
        led["values"].append(value)
        led["appearances"].append(dict(_fence_app))
        led["alternatives"].append(dict(_fence_precision))
        return led
    MC_LEG = dict(comparison_leg="port-mc-3se", comparison_class="plain")
    #     (i) the port-mc-3se leg holds (|0.00243 - 0.01387| = 0.01144 <= 3 x 0.004): the value is
    #     REPRODUCED, a reproducing base, the chain books the champion, and C7 reads the pair
    #     consistent under the leg -- no line
    add("fence_stochastic_leg_holds", fence_ledger(fence_value(None, "REPRODUCED", **MC_LEG)), F, {}, expect_err=[],
        forbid=["C7", "S12", "S20 largest_precision", "S21 largest_precision", "C5"])
    #     (i') a stated tolerance covering the gap on a DIFFERS/MC-ERROR champion: the value is no
    #     reproducing base (the cells are booked by hand, S20 names them) and C7 reads the pair
    #     consistent within the fence
    add("fence_stochastic_within_tolerance", fence_ledger(fence_value(0.021)), F, dict(_fence_cells),
        expect_err=["S20 largest_precision_change="],
        forbid=["C7"])
    #     (ii) the gap above the stated tolerance (0.01144 > 0.0001): inconsistent -- an error
    #     whatever the print-contract switch says
    add("fence_stochastic_above_tolerance", fence_ledger(fence_value(0.0001)), F, dict(_fence_cells),
        expect_err=["C7 largest_precision_published_full booked 0.00243 does not print as its _published_rounded 0.01387 "
                    "at its printed place (dec=5; prints 0.00243) and the gap 0.01144 exceeds the champion row's stated "
                    "tolerance 0.0001 (value t4_c1_s): the pair is inconsistent",
                    "S20 largest_precision_change="])
    #     (iii) no tolerance stated: the stochastic champion owes one -- a warning naming the row,
    #     never the print contract's line
    add("fence_stochastic_tolerance_owed", fence_ledger(fence_value(None)), F, dict(_fence_cells),
        expect_err=["S20 largest_precision_change="],
        expect_warn=["C7 largest_precision_published_full booked 0.00243 does not print as its _published_rounded "
                     "0.01387 at its printed place (dec=5; prints 0.00243) and the champion row t4_c1_s states no "
                     "tolerance: a stochastic / quadrature champion (the precision exercise, whose baseline is a simulation or a numerical integral) owes one -- "
                     "tolerance owed"],
        forbid=["C7 largest_precision_published_full booked 0.00243 does not print as its _published_rounded 0.01387 "
                "at its printed place (dec=5; prints 0.00243): WORKFLOW.md 7.2 defines",
                "C7 largest_precision_published_full booked 0.00243 does not print as its _published_rounded 0.01387 "
                "at its printed place (dec=5; prints 0.00243) and the champion row t4_c1_s states no tolerance: "
                "a deterministic champion"])
    #     (iv) a deterministic champion printing as its rounded (the toy's dropobs refit over
    #     its base, printed 1.23): consistent at printed decimals, no tolerance needed -- no line
    add("fence_deterministic_prints_as_rounded", L(), F, {}, expect_err=[], forbid=["C7"])
    #     (v) a deterministic champion NOT printing as its rounded with no tolerance (a dropobs
    #     refit over 0.2913466, printed 0.21; a DIFFERS/BUG row with no resampling method): the
    #     print contract's own class, named as deterministic -- an error with the switch off, a
    #     warning with it on; such a value is no reproducing base, so the cells are
    #     booked by hand
    _fence_det = V("t4_c2_d", "Table 4 col 2 share of movers", 0.2913466, "DIFFERS", log_checkable="no", logged="")
    _fence_det_app = {"appearance_id": "article_body_p15_1", "value_id": "t4_c2_d", "doc": "article", "section": "body",
                      "page": "15", "seq": 1, "element": "Table 4", "location": "t4_r1_c2", "detail": "col 2", "published": "0.21",
                      "inferential": []}
    _fence_det_dropobs = {"alternative_id": "dropobs_t4_c2_d_rank1", "value_id": "t4_c2_d", "exercise": "dropobs",
                          "variant": "refit: drop obs 9 (influence rank 1)", "value": 0.31,
                          "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    _fence_det_cells = {"largest_dropobs_change": gen.fmt_num(abs(0.31 - 0.2913466) / 0.2913466),
                        "largest_dropobs_published_rounded": "0.21", "largest_dropobs_published_inferential": "",
                        "largest_dropobs_published_full": "0.2913466", "largest_dropobs_alternative_full": "0.31"}
    led = L()
    with_row(led, dict(_fence_det), dict(_fence_det_app), dict(_fence_det_dropobs))
    add("fence_deterministic_not_printing_flag_off", led, F, dict(_fence_det_cells), runner=c7_flag_off,
        expect_err=["C7 largest_dropobs_published_full booked 0.2913466 does not print as its "
                    "_published_rounded 0.21 at its printed place (dec=2; prints 0.29) and the champion row t4_c2_d "
                    "states no tolerance: a deterministic champion"],
        forbid=["C7 largest_dropobs_published_full booked 0.2913466 does not print as its _published_rounded "
                "0.21 at its printed place (dec=2; prints 0.29) and the champion row t4_c2_d states no tolerance: "
                "a stochastic"])
    add("fence_deterministic_not_printing_warns", led, F, dict(_fence_det_cells),
        expect_err=["S21 largest_dropobs_change booked"],
        expect_warn=["C7 largest_dropobs_published_full booked 0.2913466 does not print as its "
                     "_published_rounded 0.21 at its printed place (dec=2; prints 0.29) and the champion row t4_c2_d "
                     "states no tolerance: a deterministic champion"],
        forbid=["C7 largest_dropobs_published_full booked 0.2913466 does not print as its _published_rounded "
                "0.21 at its printed place (dec=2; prints 0.29): WORKFLOW.md 7.2 defines"])
    #     a dropobs champion whose row carries a port-own resampling method (bootstrap-se) with no
    #     tolerance is stochastic by its method: owed, not the deterministic class (the exercise
    #     column is not the only signal)
    led = L()
    with_row(led, dict(_fence_det, vs_print_reason="MC-ERROR", reproduced_se=0.01, reproduced_se_method="bootstrap-se", reproduced_se_n=200),
             dict(_fence_det_app), dict(_fence_det_dropobs))
    add("fence_resampling_method_is_stochastic", led, F, dict(_fence_det_cells),
        expect_err=["S21 largest_dropobs_change booked"],
        expect_warn=["C7 largest_dropobs_published_full booked 0.2913466 does not print as its "
                     "_published_rounded 0.21 at its printed place (dec=2; prints 0.29) and the champion row t4_c2_d "
                     "states no tolerance: a stochastic / quadrature champion (a reproduced_se_method of the port's own "
                     "resampling family (bootstrap-se)) owes one -- tolerance owed"],
        forbid=["C7 largest_dropobs_published_full booked 0.2913466 does not print as its _published_rounded "
                "0.21 at its printed place (dec=2; prints 0.29) and the champion row t4_c2_d states no tolerance: "
                "a deterministic"])
    # 6l. C7 reads the pair as the comparator reads a print (fixtures comparator_*): the leg the
    #     champion row names comes BEFORE the fence, the champion row is the row whose own appearance
    #     carries the print, a tie is refused, a DIFFERS status carves nothing out, a tolerance of 0
    #     is bit identity, a bad tolerance is S3's.
    #     a champion on the printed-truncation leg (reproduced 0.9002843 printed 0.9002): REPRODUCED, a
    #     reproducing base, the champion, and C7 reads the leg -- no line
    _pc_value = V("t4_c3_t", "Table 4 col 3 share at four decimals", 0.9002843, "REPRODUCED", log_checkable="no", logged="", **TRUNC)
    _pc_app = {"appearance_id": "article_body_p15_1", "value_id": "t4_c3_t", "doc": "article", "section": "body",
               "page": "15", "seq": 1, "element": "Table 4", "location": "t4_r1_c3", "detail": "col 3", "published": "0.9002", "inferential": []}
    _pc_dropobs = {"alternative_id": "dropobs_t4_c3_t_rank1", "value_id": "t4_c3_t", "exercise": "dropobs",
                   "variant": "refit: drop obs 4 (influence rank 1)", "value": 1.1,
                   "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    led = L()
    with_row(led, dict(_pc_value), dict(_pc_app), dict(_pc_dropobs))
    add("comparator_leg_before_the_fence", led, F, {}, expect_err=[], forbid=["C7", "S12", "S20 largest_dropobs", "S21 largest_dropobs", "C3"])
    #     the percent-as-fraction reading: a proportion printed as a percent (0.4123 printed 41.2%)
    #     and a share of one printed as 100% -- REPRODUCED under that class on the half-unit leg,
    #     reproducing bases, champions; C7 reads the leg -- never a fence failure
    _pct_value = V("t4_c4_p", "Table 4 col 4 share as a percent", 0.4123, "REPRODUCED", log_checkable="no", logged="", **PCT)
    _pct_app = {"appearance_id": "article_body_p15_1", "value_id": "t4_c4_p", "doc": "article", "section": "body",
                "page": "15", "seq": 1, "element": "Table 4", "location": "t4_r1_c4", "detail": "col 4", "published": "41.2%", "inferential": []}
    _pct_dropobs = {"alternative_id": "dropobs_t4_c4_p_rank1", "value_id": "t4_c4_p", "exercise": "dropobs",
                    "variant": "refit: drop obs 6 (influence rank 1)", "value": 0.47,
                    "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    led = L()
    with_row(led, dict(_pct_value), dict(_pct_app), dict(_pct_dropobs))
    add("comparator_percent_as_fraction_leg", led, F, {}, expect_err=[], forbid=["C7", "S12", "S20 largest_dropobs", "S21 largest_dropobs"])
    led = L()
    with_row(led, dict(_pct_value, reproduced=1.0), dict(_pct_app, published="100%"), dict(_pct_dropobs, value=0.9))
    add("comparator_one_printed_as_100_percent", led, F, {}, expect_err=[], forbid=["C7", "S12", "S20 largest_dropobs", "S21 largest_dropobs"])
    #     the champion row carries the print itself: an unrelated row with the same float and a
    #     wide fence (listed first, no appearance; the recorded-status leg, nothing to compare)
    #     decides nothing; the row whose own appearance carries the print decides -- here a
    #     stochastic DIFFERS row with no fence: owed
    led = fence_ledger(fence_value(None))
    led["values"].insert(0, V("t4_c0_x", "Table 4 col 0 an unrelated moment", 0.00243, "REPRODUCED", log_checkable="no", logged="",
                              tolerance=0.5, comparison_leg="recorded-status", comparison_class="recorded-status"))
    add("comparator_champion_carries_its_own_print", led, F, dict(_fence_cells), expect_err=["S20 largest_precision_change="],
        expect_warn=["C7 largest_precision_published_full booked 0.00243 does not print as its _published_rounded 0.01387 "
                     "at its printed place (dec=5; prints 0.00243) and the champion row t4_c1_s states no tolerance: "
                     "a stochastic / quadrature champion (the precision exercise, whose baseline is a simulation or a numerical integral) owes one -- tolerance owed"],
        forbid=["C7 largest_precision_published_full 0.00243 prints as its _published_rounded 0.01387 within"])
    #     a tie: two rows carry the full as their reproduced value and the print as their own
    #     appearance -- refused, the pair decides nothing; the rows are named by value_id (the
    #     twin sits FIRST in the ledger here), never in ledger order
    led = fence_ledger(fence_value(None, "REPRODUCED", **MC_LEG))
    led["values"].insert(0, dict(fence_value(None, "REPRODUCED", **MC_LEG), value_id="t4_c1_s2", label="Table 4 col 1 skewness, the second panel"))
    led["appearances"].append(dict(_fence_app, appearance_id="article_body_p16_1", value_id="t4_c1_s2", page="16", location="t4_r2_c1"))
    add("comparator_tie_refused", led, F, {}, expect_err=[],
        expect_warn=["C7 largest_precision_published_full booked 0.00243 does not print as its _published_rounded 0.01387 "
                     "at its printed place (dec=5; prints 0.00243), and several values rows carry this full as their "
                     "reproduced value and this print as their own appearance (by value_id: 't4_c1_s', 't4_c1_s2'): "
                     "the champion is not one row's"],
        forbid=["C7 largest_precision_published_full 0.00243 prints as", "S20 largest_precision", "S21 largest_precision"])
    #     a DIFFERS status carves nothing out: the pair meets the same fence -- above it an error
    #     (the tuple synthetic: 0.510176 printed 0.52 under a fence of 0.001)
    _dif_value = V("t4_c5_v", "Table 4 col 5 rate, differing", 0.510176, "DIFFERS", log_checkable="no", logged="", tolerance=0.001)
    _dif_app = {"appearance_id": "article_body_p15_1", "value_id": "t4_c5_v", "doc": "article", "section": "body",
                "page": "15", "seq": 1, "element": "Table 4", "location": "t4_r1_c5", "detail": "col 5", "published": "0.52", "inferential": []}
    _dif_dropobs = {"alternative_id": "dropobs_t4_c5_v_rank1", "value_id": "t4_c5_v", "exercise": "dropobs",
                    "variant": "refit: drop obs 3 (influence rank 1)", "value": 0.6,
                    "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    _dif_cells = {"largest_dropobs_change": gen.fmt_num(abs(0.6 - 0.510176) / 0.53338), "largest_dropobs_published_rounded": "0.52",
                  "largest_dropobs_published_inferential": "", "largest_dropobs_published_full": "0.510176",
                  "largest_dropobs_alternative_full": "0.6"}
    led = L()
    with_row(led, dict(_dif_value), dict(_dif_app), dict(_dif_dropobs))
    add("comparator_differs_meets_the_fence", led, F, dict(_dif_cells),
        expect_err=["C7 largest_dropobs_published_full booked 0.510176 does not print as its _published_rounded 0.52 at its "
                    "printed place (dec=2; prints 0.51) and the gap 0.009824 exceeds the champion row's stated tolerance "
                    "0.001 (value t4_c5_v): the pair is inconsistent"])
    #     a tolerance of 0 is the bit-identity claim of the README's `tolerance` row: a surviving gap
    #     is inconsistent, the line says so
    led = L()
    with_row(led, dict(_dif_value, tolerance=0), dict(_dif_app), dict(_dif_dropobs))
    add("comparator_tolerance_zero_is_bit_identity", led, F, dict(_dif_cells),
        expect_err=["C7 largest_dropobs_published_full booked 0.510176 does not print as its _published_rounded 0.52 at its "
                    "printed place (dec=2; prints 0.51) and the gap 0.009824 exceeds the champion row's stated tolerance 0 "
                    "(value t4_c5_v; a tolerance of 0 is the bit-identity claim"])
    #     minor: a tolerance stated as a string is S3's error and decides nothing here (never 'owed')
    led = L()
    with_row(led, dict(_dif_value, tolerance="about 0.01"), dict(_dif_app), dict(_dif_dropobs))
    add("comparator_bad_tolerance_decides_nothing", led, F, dict(_dif_cells),
        expect_err=["S3 value 't4_c5_v' tolerance must be a number >= 0"],
        forbid=["C7 largest_dropobs_published_full booked 0.510176 does not print as its _published_rounded 0.52 at its "
                "printed place (dec=2; prints 0.51) and"])
    #     minor: no row carries both the full and the print -- the card's pair is not one value's
    led = L()
    with_row(led, dict(_dif_value), dict(_dif_app), dict(_dif_dropobs))
    add("comparator_pair_not_one_values", led, F, dict(_dif_cells, largest_dropobs_published_rounded="0.53"),
        expect_err=["S21 largest_dropobs_published_rounded booked '0.53'"],
        expect_warn=["C7 largest_dropobs_published_full booked 0.510176 does not print as its _published_rounded 0.53 at its "
                     "printed place (dec=2; prints 0.51), and no values row carries both this full as its reproduced value "
                     "and this print as its own appearance: the card's full and rounded are not one value's"])
    # 6m. the scale reading is gated on the print's percent mark (x100 by rounding or truncation
    #     only under a % mark; never /100); the champion is matched to the card's print as the
    #     arithmetic reads it (the minus glyph, whitespace); without a loadable chain function the
    #     champion branch decides nothing and says so. Every tuple synthetic.

    def with_info(present, absent=()):
        """A runner that validates and then requires the info lines `present` and refuses the
        info lines `absent` (the fixture loop reads errors and warnings alone): a miss is an S0
        error the fixture forbids."""
        def run(cd, rep):
            validate(cd, rep)
            for pre in present:
                if not any(x.startswith(pre) for x in rep.info):
                    rep.err("S0", "missing info line %r" % pre[:160])
            for pre in absent:
                if any(x.startswith(pre) for x in rep.info):
                    rep.err("S0", "info line present %r" % pre[:160])
        return run
    _pl_value = V("t4_c6_r", "Table 4 col 6 rate of exits", 0.0051373, "DIFFERS", log_checkable="no", logged="", tolerance=0.001)
    _pl_app = {"appearance_id": "article_body_p15_1", "value_id": "t4_c6_r", "doc": "article", "section": "body",
               "page": "15", "seq": 1, "element": "Table 4", "location": "t4_r1_c6", "detail": "col 6", "published": "0.51", "inferential": []}
    _pl_dropobs = {"alternative_id": "dropobs_t4_c6_r_rank1", "value_id": "t4_c6_r", "exercise": "dropobs",
                   "variant": "refit: drop obs 8 (influence rank 1)", "value": 0.01,
                   "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    _pl_cells = {"largest_dropobs_change": gen.fmt_num(abs(0.01 - 0.0051373) / 0.0051373), "largest_dropobs_published_rounded": "0.51",
                 "largest_dropobs_published_inferential": "", "largest_dropobs_published_full": "0.0051373",
                 "largest_dropobs_alternative_full": "0.01"}
    led = L()
    with_row(led, dict(_pl_value), dict(_pl_app), dict(_pl_dropobs))
    add("comparator_percentless_print_not_scaled", led, F, dict(_pl_cells),
        expect_err=["C7 largest_dropobs_published_full booked 0.0051373 does not print as its _published_rounded 0.51 at its "
                    "printed place (dec=2; prints 0.01) and the gap 0.504863 exceeds the champion row's stated tolerance "
                    "0.001 (value t4_c6_r): the pair is inconsistent", "S21 largest_dropobs_change booked"],
        forbid=["S0"],
        runner=with_info([], absent=["C7 largest_dropobs_published_full 0.0051373 prints as its _published_rounded 0.51 under "
                                     "the comparator's scale reading"]))
    led = L()
    with_row(led, dict(_pl_value, reproduced=5.10057, tolerance=None), dict(_pl_app, published="0.05"), dict(_pl_dropobs, value=62))
    add("comparator_percentless_print_not_divided", led, F,
        dict(_pl_cells, largest_dropobs_change=gen.fmt_num(abs(62 - 5.10057) / 5.10057), largest_dropobs_published_rounded="0.05", largest_dropobs_published_full="5.10057",
             largest_dropobs_alternative_full=gen.fmt_num(62)),
        expect_err=["S21 largest_dropobs_change booked"],
        expect_warn=["C7 largest_dropobs_published_full booked 5.10057 does not print as its _published_rounded 0.05 at its "
                     "printed place (dec=2; prints 5.10) and the champion row t4_c6_r states no tolerance: a deterministic "
                     "champion"],
        forbid=["S0"],
        runner=with_info([], absent=["C7 largest_dropobs_published_full 5.10057 prints as its _published_rounded 0.05 under "
                                     "the comparator's scale reading"]))
    _tm_value = V("t4_c7_n", "Table 4 col 7 net inflow", -0.53338, "DIFFERS", log_checkable="no", logged="", tolerance=0.001)
    _tm_app = {"appearance_id": "article_body_p15_1", "value_id": "t4_c7_n", "doc": "article", "section": "body",
               "page": "15", "seq": 1, "element": "Table 4", "location": "t4_r1_c7", "detail": "col 7", "published": "-0.52", "inferential": []}
    _tm_dropobs = {"alternative_id": "dropobs_t4_c7_n_rank1", "value_id": "t4_c7_n", "exercise": "dropobs",
                   "variant": "refit: drop obs 5 (influence rank 1)", "value": -0.6,
                   "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    _tm_cells = {"largest_dropobs_change": gen.fmt_num(abs(-0.6 - -0.53338) / 0.53338),
                 "largest_dropobs_published_rounded": "−0.52", "largest_dropobs_published_inferential": "",
                 "largest_dropobs_published_full": "-0.53338", "largest_dropobs_alternative_full": "-0.6"}
    led = L()
    with_row(led, dict(_tm_value), dict(_tm_app), dict(_tm_dropobs))
    add("comparator_typographic_minus_is_one_print", led, F, dict(_tm_cells),
        expect_err=["C7 largest_dropobs_published_full booked -0.53338 does not print as its _published_rounded −0.52 at its "
                    "printed place (dec=2; prints -0.53) and the gap 0.01338 exceeds the champion row's stated tolerance "
                    "0.001 (value t4_c7_n): the pair is inconsistent", "S21 largest_dropobs_change booked"],
        forbid=["C7 largest_dropobs_published_full booked -0.53338 does not print as its _published_rounded −0.52 at its "
                "printed place (dec=2; prints -0.53), and no values row carries both"])
    #     without a loadable chain function (a copy of this validator beside a gen_database_md.py
    #     with a syntax error, run as a subprocess) the champion branch decides nothing and says
    #     so: the leg, the scale and the fence are the chain function's, and no second
    #     implementation stands in

    def no_oracle_champion(cd, rep):
        import shutil
        import subprocess
        here = os.path.dirname(os.path.abspath(__file__))
        alt = os.path.join(root, "no_oracle_champion_validator")
        os.makedirs(alt, exist_ok=True)
        shutil.copy(os.path.join(here, "ledger_validate.py"), alt)
        with open(os.path.join(here, "gen_database_md.py"), encoding="utf-8") as f, \
                open(os.path.join(alt, "gen_database_md.py"), "w", encoding="utf-8") as g:
            g.write(f.read() + "\ndef (broken\n")
        p = subprocess.run([sys.executable, os.path.join(alt, "ledger_validate.py"),
                            "--json", cd], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True)
        try:
            out = json.loads(p.stdout)
        except ValueError:
            rep.err("S0", "the copied validator printed no --json report: %s" % p.stderr[-300:])
            return
        r = out.get(os.path.basename(cd), {})
        rep.errors.extend(r.get("errors", []))
        rep.warnings.extend(r.get("warnings", []))
        rep.info.extend(r.get("info", []))
        want = ("C7 largest_precision_published_full booked 0.00243 does not print as its _published_rounded 0.01387 at its "
                "printed place (dec=5; prints 0.00243); the chain function gen_database_md.py is not loadable (S20 names "
                "why): the leg the champion row names, the scale reading and the README's fence are the "
                "chain function's, and the pair decides nothing here (value t4_c1_s)")
        if not any(x.startswith(want) for x in rep.info):
            rep.err("S0", "missing info line %r" % want[:160])
        if any(x.startswith("C7 largest_precision_published_full 0.00243 prints as its _published_rounded 0.01387 within")
               for x in rep.info):
            rep.err("S0", "the fence was read without a chain function")
    add("comparator_no_oracle_decides_nothing", fence_ledger(fence_value(0.021)), F, dict(_fence_cells), runner=no_oracle_champion,
        expect_err=["S20 chain function gen_database_md.py: beside this validator: could not be loaded (SyntaxError: "],
        forbid=["S0", "C7 largest_precision_published_full booked 0.00243 does not print as its _published_rounded 0.01387 "
                      "at its printed place (dec=5; prints 0.00243) and"])
    # 6g. the printed champion: the change cell of an exercise is selected over alternatives
    #     whose value has a PRINTED appearance (the chain function's printed_appearance: a
    #     `published` string that states a number under states_a_number -- digits, a starred
    #     print, a numeric claim in words -- and is no audit description of a figure element),
    #     because the WORKFLOW.md 7.2 rows `largest_<exercise>_change` and `_published_rounded`
    #     require a printed champion. A value with no appearance row at all (a plotted point whose
    #     digits are nowhere printed; REPRODUCED on the recorded-status leg, nothing to compare)
    #     carries a dropobs refit with a change of 0.5, larger than the toy's printed champion:
    #     the card the chain renders passes, and a card booking the unprinted row's change is
    #     refused by S21, C3 reading the same predicate. With every dropobs row over the
    #     unprinted value the exercise's eligibility cell is no by derivation and the change cell
    #     stays blank; a booked change then has no basis. A starred print counts as printed; a
    #     qualitative claim in words (the qualitative leg) does not, while a numeric claim in
    #     words (the prose-approx leg) states a number and does.
    RECORDED_STATUS = dict(comparison_leg="recorded-status", comparison_class="recorded-status")
    _unprinted_value = V("t3_c1_u", "Figure 6 upper panel, the plotted effect at the 1977 point", 2.0, "REPRODUCED",
                         log_checkable="no", logged="", **RECORDED_STATUS)
    _unprinted_dropobs = {"alternative_id": "dropobs_t3_c1_u_rank1", "value_id": "t3_c1_u", "exercise": "dropobs",
                          "variant": "refit: drop obs 412703 (influence rank 1)", "value": 3.0,
                          "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    _unprinted_cells = {"largest_dropobs_change": "0.5", "largest_dropobs_published_rounded": "",
                        "largest_dropobs_published_full": "2", "largest_dropobs_alternative_full": "3"}
    _toy_change = gen.fmt_num(abs(1.26 - 1.2345) / 1.2345)       # the toy's printed champion, as the chain function renders it

    def printed_ledger(values=(), apps=(), alts=(_unprinted_dropobs,)):
        led = L()
        led["values"].append(dict(_unprinted_value))
        for v in values:
            led["values"].append(dict(v))
        for a in apps:
            led["appearances"].append(dict(a))
        for al in alts:
            led["alternatives"].append(dict(al))
        return led
    add("printed_champion_card_is_chain", printed_ledger(), F, {}, expect_err=[],
        forbid=["C3", "S20 largest_dropobs", "S21 largest_dropobs", "S20 dropobs_eligible", "S21 dropobs_eligible"])
    add("printed_champion_unprinted_booked", printed_ledger(), F, dict(_unprinted_cells),
        expect_err=["S21 largest_dropobs_change booked '0.5' but the chain derives '%s'" % _toy_change,
                    "S21 largest_dropobs_published_full booked '2'",
                    "S21 largest_dropobs_alternative_full booked '3'"])
    led = printed_ledger(alts=())
    for al in led["alternatives"]:
        if al["exercise"] == "dropobs":
            al["value_id"] = "t3_c1_u"
            al["alternative_id"] = al["alternative_id"].replace("t1_c1_b", "t3_c1_u")
            al["value"] = {"dropobs_t3_c1_u_rank1": 3.0, "dropobs_t3_c1_u_rank2": 2.4}[al["alternative_id"]]
    add("printed_champion_none_blank", led, F, {}, expect_err=[],
        forbid=["C3", "S20 largest_dropobs", "S21 largest_dropobs", "S20 dropobs_eligible", "S21 dropobs_eligible=no while"])
    add("printed_champion_none_booked", led, F, {"largest_dropobs_change": "0.5"},
        expect_err=["S20 largest_dropobs_change='0.5' has no basis: the ledger derives nothing (2 dropobs row(s) "
                    "over a reproducing base whose value has no appearance stating a number"])
    _starred_value = V("t3_c2_s", "Toy table 2, column 2", 0.0286371, "REPRODUCED", log_checkable="no", logged="")
    _starred_app = {"appearance_id": "article_body_p14_1", "value_id": "t3_c2_s", "doc": "article", "section": "body",
                    "page": "14", "seq": 1, "element": "Table 2", "location": "t2_r1_c2", "detail": "col 2", "published": "0.028637***",
                    "inferential": []}
    _starred_dropobs = {"alternative_id": "dropobs_t3_c2_s_rank1", "value_id": "t3_c2_s", "exercise": "dropobs",
                        "variant": "refit: drop obs 41 (influence rank 1)", "value": 0.0316373,
                        "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    _starred_change = gen.fmt_num(abs(0.0316373 - 0.0286371) / 0.0286371)
    add("starred_print_counts_card_is_chain", printed_ledger((_starred_value,), (_starred_app,),
                                                             (_unprinted_dropobs, _starred_dropobs)), F, {},
        expect_err=[], forbid=["C3", "S20 largest_dropobs", "S21 largest_dropobs"])
    add("starred_print_counts_unprinted_booked", printed_ledger((_starred_value,), (_starred_app,),
                                                                (_unprinted_dropobs, _starred_dropobs)), F,
        dict(_unprinted_cells),
        expect_err=["S21 largest_dropobs_change booked '0.5' but the chain derives '%s'" % _starred_change])
    add("starred_print_counts_toy_booked", printed_ledger((_starred_value,), (_starred_app,),
                                                          (_unprinted_dropobs, _starred_dropobs)), F,
        {"largest_dropobs_change": "0.02065613608748481", "largest_dropobs_published_rounded": "1.23",
         "largest_dropobs_published_inferential": "SE=(0.456)", "largest_dropobs_published_full": "1.2345",
         "largest_dropobs_alternative_full": "1.26"},
        expect_err=["S21 largest_dropobs_change booked '0.02065613608748481' but the chain derives '%s'" % _starred_change,
                    "S21 largest_dropobs_published_rounded booked '1.23'"])
    #     a qualitative print states no number (states_a_number): the row over t3_c3_q ("positive
    #     and significant", REPRODUCED on the qualitative leg; 0.41 -> 0.52) is no candidate, the
    #     toy's printed champion stands; a card booking that row is refused. A numeric claim in
    #     words ("roughly 65 percent", the prose-approx leg; 0.65 -> 0.72) STATES a number and its
    #     row is the champion, the claim verbatim in the companion cell (a control)
    QUAL = dict(comparison_leg="qualitative", comparison_class="plain", printed_parsed="positive")
    _qual_value = V("t3_c3_q", "text, the toy effect's sign", 0.41, "REPRODUCED", log_checkable="no", logged="", **QUAL)
    _qual_app = {"appearance_id": "article_body_p14_1", "value_id": "t3_c3_q", "doc": "article", "section": "body",
                 "page": "14", "seq": 1, "element": "text", "location": "txt_p14_l1_n1", "detail": "\"a positive, significant toy effect\"",
                 "published": "positive and significant", "inferential": []}
    _qual_dropobs = {"alternative_id": "dropobs_t3_c3_q_rank1", "value_id": "t3_c3_q", "exercise": "dropobs",
                     "variant": "refit: drop obs 8 (influence rank 1)", "value": 0.52,
                     "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    _qual_change = gen.fmt_num(abs(0.52 - 0.41) / 0.41)
    add("qualitative_print_not_printed_card_is_chain", printed_ledger((_qual_value,), (_qual_app,), (_qual_dropobs,)), F,
        {}, expect_err=[], forbid=["C3", "S12", "S20 largest_dropobs", "S21 largest_dropobs", "S25"])
    add("qualitative_print_not_printed_booked", printed_ledger((_qual_value,), (_qual_app,), (_qual_dropobs,)), F,
        {"largest_dropobs_change": _qual_change, "largest_dropobs_published_rounded": "positive and significant",
         "largest_dropobs_published_inferential": "", "largest_dropobs_published_full": "0.41",
         "largest_dropobs_alternative_full": "0.52"},
        expect_err=["S21 largest_dropobs_change booked '%s' but the chain derives '%s'" % (_qual_change, _toy_change),
                    "S21 largest_dropobs_published_rounded booked 'positive and significant'"])
    #     the qualitative leg is checked where its token is computable: a negative port value
    #     under `positive` is S12's refusal; a p-value level reads the same way
    add("qualitative_leg_fails", printed_ledger((dict(_qual_value, reproduced=-0.41),), (_qual_app,), ()), F, {},
        expect_err=["S12 value 't3_c3_q' reads REPRODUCED on the qualitative leg, which does not hold against the print 'positive and significant' (qualitative: positive against -0.41)"])
    add("qualitative_p_level_holds", printed_ledger((dict(_qual_value, reproduced=0.021, printed_parsed="p<0.05"),),
                                                    (dict(_qual_app, published="significant at the 5 percent level"),), ()), F, {},
        expect_err=[], forbid=["S12"])
    add("qualitative_p_level_fails", printed_ledger((dict(_qual_value, reproduced=0.07, printed_parsed="p<0.05"),),
                                                    (dict(_qual_app, published="significant at the 5 percent level"),), ()), F, {},
        expect_err=["S12 value 't3_c3_q' reads REPRODUCED on the qualitative leg, which does not hold"])
    _words_value = V("t3_c3_w", "text, the share in words", 0.65, "REPRODUCED", log_checkable="no", logged="", **PROSE)
    _words_app = {"appearance_id": "article_body_p14_1", "value_id": "t3_c3_w", "doc": "article", "section": "body",
                  "page": "14", "seq": 1, "element": "text", "location": "txt_p14_l1_n1", "detail": "\"roughly 65 percent, the toy share\"",
                  "published": "roughly 65 percent", "inferential": []}
    _words_dropobs = {"alternative_id": "dropobs_t3_c3_w_rank1", "value_id": "t3_c3_w", "exercise": "dropobs",
                      "variant": "refit: drop obs 8 (influence rank 1)", "value": 0.72,
                      "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    _words_change = gen.fmt_num(abs(0.72 - 0.65) / 0.65)
    add("words_print_stating_a_number_card_is_chain", printed_ledger((_words_value,), (_words_app,), (_words_dropobs,)), F,
        {"largest_dropobs_change": _words_change, "largest_dropobs_published_rounded": "roughly 65 percent",
         "largest_dropobs_published_inferential": "", "largest_dropobs_published_full": "0.65",
         "largest_dropobs_alternative_full": "0.72"},
        expect_err=[], forbid=["C3", "S12", "S20 largest_dropobs", "S21 largest_dropobs", "S25"])
    #     the bound leg: a print stating a bound (`less than 20 percent`) is met in its direction and
    #     strictness, printed_parsed carrying the operator and the limit as read
    BOUND = dict(comparison_leg="bound", comparison_class="bound", printed_parsed="<20.0")
    _bound_value = V("t3_c3_b", "text, the share bounded", 0.183, "REPRODUCED", log_checkable="no", logged="", **BOUND)
    _bound_app = dict(_words_app, value_id="t3_c3_b", detail="\"less than 20 percent of the toy sample\"",
                      published="less than 20 percent")
    add("bound_leg_holds", printed_ledger((dict(_bound_value, reproduced=18.3),), (_bound_app,), ()), F, {},
        expect_err=[], forbid=["S12", "S16"])
    add("bound_leg_fails", printed_ledger((dict(_bound_value, reproduced=21.3),), (_bound_app,), ()), F, {},
        expect_err=["S12 value 't3_c3_b' reads REPRODUCED on the bound leg, which does not hold against the print 'less than 20 percent' (bound: 21.3 <20"])
    add("bound_leg_strictness", printed_ledger((dict(_bound_value, reproduced=20.0),), (_bound_app,), ()), F, {},
        expect_err=["S12 value 't3_c3_b' reads REPRODUCED on the bound leg, which does not hold"])
    #     the run-difference family untouched beside the unprinted exercise row (the expected
    #     cells written out, never read off the derivation)
    add("rundifference_untouched_unprinted_row", printed_ledger(), F,
        {"earliest_rundifference": "body", "earliest_rundifference_published_rounded": "-8.77",
         "earliest_rundifference_published_inferential": "SE=3.21",
         "earliest_rundifference_alternative_full": "8.7654321"},
        expect_err=[], forbid=["C2", "S20 earliest_rundifference", "S21 earliest_rundifference", "C3",
                               "S21 largest_dropobs"])
    # 6i. S25: an appearance whose `published` string is an audit description of a figure element
    #      (audit_description) is not a printed claim -- the README's `published` row: the value
    #      exactly as printed, or the printed claim in words -- ONE warning per case, whether or not
    #      the string also states a number; such a value is REPRODUCED under the flagged class
    #      (nothing compared) and never a champion; a printed claim in words draws none
    _figure_value = V("t3_c4_f", "Figure 5 toy trace, the first marker", 0.24171203, "REPRODUCED", log_checkable="no", logged="", **FLAGGED)
    _figure_app = {"appearance_id": "article_body_p14_1", "value_id": "t3_c4_f", "doc": "article", "section": "body",
                   "page": "14", "seq": 1, "element": "Figure 2", "location": "f2_1", "detail": "toy trace, its first marker above the baseline",
                   "published": "trace height 0.24171 (vector read; no tick marks or digits printed beside it)",
                   "inferential": []}
    add("s25_figure_reading_warns", printed_ledger((_figure_value,), (_figure_app,), ()), F, {}, expect_err=[],
        expect_warn=["S25 1 appearance is an audit description of a figure element (vector read 1): "
                     "'article_body_p14_1';"],
        forbid=["S12", "S10"])
    add("s25_words_print_quiet", printed_ledger((_words_value,), (_words_app,), ()), F, {}, expect_err=[],
        forbid=["S25", "S12"])
    _pixel_value = V("t3_c5_p", "Figure 4 bar height", 2.04, "REPRODUCED", log_checkable="no", logged="", **FLAGGED)
    _pixel_app = {"appearance_id": "article_body_p14_1", "value_id": "t3_c5_p", "doc": "article", "section": "body",
                  "page": "14", "seq": 1, "element": "Figure 4", "location": "f4_3", "detail": "third bar", "published": "2.04 (pixel read)",
                  "inferential": []}
    add("s25_annotated_digits_warns", printed_ledger((_pixel_value,), (_pixel_app,), ()), F, {}, expect_err=[],
        expect_warn=["S25 1 appearance is an audit description of a figure element (pixel read 1): 'article_body_p14_1';"],
        forbid=["S12"])
    _pixel_dropobs = {"alternative_id": "dropobs_t3_c5_p_rank1", "value_id": "t3_c5_p", "exercise": "dropobs",
                      "variant": "refit: drop obs 61 (influence rank 1)", "value": 2.55,
                      "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    _pixel_change = gen.fmt_num(abs(2.55 - 2.04) / 2.04)
    add("audit_digits_not_champion_card_is_chain", printed_ledger((_pixel_value,), (_pixel_app,), (_pixel_dropobs,)), F,
        {}, expect_err=[], forbid=["C3", "S20 largest_dropobs", "S21 largest_dropobs"])
    add("audit_digits_not_champion_booked", printed_ledger((_pixel_value,), (_pixel_app,), (_pixel_dropobs,)), F,
        {"largest_dropobs_change": _pixel_change, "largest_dropobs_published_rounded": "2.04 (pixel read)",
         "largest_dropobs_published_inferential": "", "largest_dropobs_published_full": "2.04",
         "largest_dropobs_alternative_full": "2.55"},
        expect_err=["S21 largest_dropobs_change booked '%s' but the chain derives '%s'" % (_pixel_change, _toy_change),
                    "S21 largest_dropobs_published_rounded booked '2.04 (pixel read)'"])
    _three_values = [dict(_pixel_value, value_id="t3_c7_a", label="Figure 7 heat-map tile"),
                     dict(_pixel_value, value_id="t3_c7_b", label="Figure 7 iso-line bend"),
                     dict(_pixel_value, value_id="t3_c7_c", label="Figure 7 shaded toy region")]
    _three_apps = [dict(_pixel_app, appearance_id="article_body_p14_1", value_id="t3_c7_a", element="Figure 7", location="f7_1",
                        detail="heat-map tile", published="heat-map tile (no printed digits)"),
                   dict(_pixel_app, appearance_id="article_body_p14_2", value_id="t3_c7_b", seq=2, element="Figure 7", location="f7_2",
                        detail="iso-line bend", published="bend of the toy iso-line at 0.61 (figure geometry, drawn locus)"),
                   dict(_pixel_app, appearance_id="article_body_p14_3", value_id="t3_c7_c", seq=3, element="Figure 7", location="f7_3",
                        detail="shaded toy region", published="shaded grey (a toy region; pixel/raster read)")]
    add("s25_three_rows_one_line", printed_ledger(_three_values, _three_apps, ()), F, {}, expect_err=[],
        expect_warn=["S25 3 appearances are audit descriptions of a figure element (figure geometry 1, no printed "
                     "digits 1, pixel/raster read 1): 'article_body_p14_1', 'article_body_p14_2', 'article_body_p14_3';"],
        forbid=["S12", "S25 1 appearance"])
    # 6l. The label rule's edges: a print behind an exhibit designator with a letter ordinal
    #     ("Panel B: 0.42") and a list of several printed numbers state no number for the value
    #     (read through `token-reading` from printed_parsed for the comparison), and an audit
    #     description the label rule promotes to a stated number is S25's -- none of the three
    #     rows over them is a champion candidate
    TOKEN = dict(comparison_class="token-reading")
    _designator_value = V("t3_c8_d", "Figure 3, panel B: a toy coefficient", 0.42, "REPRODUCED", log_checkable="no", logged="",
                          printed_parsed="0.42", printed_decimals=2, **TOKEN)
    _designator_app = {"appearance_id": "article_body_p14_1", "value_id": "t3_c8_d", "doc": "article", "section": "body",
                       "page": "14", "seq": 1, "element": "Figure 3", "location": "f3_1", "detail": "panel B, the label", "published": "Panel B: 0.42",
                       "inferential": []}
    _designator_dropobs = {"alternative_id": "dropobs_t3_c8_d_rank1", "value_id": "t3_c8_d", "exercise": "dropobs",
                           "variant": "refit: drop obs 23 (influence rank 1)", "value": 0.63,
                           "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    _list_value = V("t3_c8_n", "text, the first of the toy list", 91.04173, "REPRODUCED", log_checkable="no", logged="",
                    printed_parsed="91", printed_decimals=0, **TOKEN)
    _list_app = {"appearance_id": "article_body_p14_2", "value_id": "t3_c8_n", "doc": "article", "section": "body",
                 "page": "14", "seq": 2, "element": "text", "location": "txt_p14_l2_n1", "detail": "the list of six toy counts",
                 "published": "91, 116, 146, 214, 224, and 239", "inferential": []}
    _list_dropobs = {"alternative_id": "dropobs_t3_c8_n_rank1", "value_id": "t3_c8_n", "exercise": "dropobs",
                     "variant": "refit: drop obs 29 (influence rank 1)", "value": 136.562595,
                     "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    _promoted_value = V("t3_c8_r", "Figure 8 plotted point, the toy hazard at the first date", 0.0713217, "REPRODUCED",
                        log_checkable="no", logged="", **FLAGGED)
    _promoted_app = {"appearance_id": "article_body_p14_3", "value_id": "t3_c8_r", "doc": "article", "section": "body",
                     "page": "14", "seq": 3, "element": "Figure 8", "location": "f8_1", "detail": "first plotted point",
                     "published": "plotted point 0.07132 (read at figure precision)", "inferential": []}
    _promoted_dropobs = {"alternative_id": "dropobs_t3_c8_r_rank1", "value_id": "t3_c8_r", "exercise": "dropobs",
                         "variant": "refit: drop obs 31 (influence rank 1)", "value": 0.10698255,
                         "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    _edge_values = (_designator_value, _list_value, _promoted_value)
    _edge_apps = (_designator_app, _list_app, _promoted_app)
    _edge_alts = (_designator_dropobs, _list_dropobs, _promoted_dropobs)
    _designator_change = gen.fmt_num(abs(0.63 - 0.42) / 0.42)
    _list_change = gen.fmt_num(abs(136.562595 - 91.04173) / 91.04173)
    _promoted_change = gen.fmt_num(abs(0.10698255 - 0.0713217) / 0.0713217)
    add("label_rule_edges_card_is_chain", printed_ledger(_edge_values, _edge_apps, _edge_alts), F, {}, expect_err=[],
        expect_warn=["S25 1 appearance is an audit description of a figure element (plotted point 1): 'article_body_p14_3';"],
        forbid=["C3", "S12", "S20 largest_dropobs", "S21 largest_dropobs"])
    add("label_rule_designator_print_booked", printed_ledger(_edge_values, _edge_apps, _edge_alts), F,
        {"largest_dropobs_change": _designator_change, "largest_dropobs_published_rounded": "Panel B: 0.42",
         "largest_dropobs_published_inferential": "", "largest_dropobs_published_full": "0.42",
         "largest_dropobs_alternative_full": "0.63"},
        expect_err=["S21 largest_dropobs_change booked '%s' but the chain derives '%s'" % (_designator_change, _toy_change),
                    "S21 largest_dropobs_published_rounded booked 'Panel B: 0.42'"])
    add("label_rule_list_print_booked", printed_ledger(_edge_values, _edge_apps, _edge_alts), F,
        {"largest_dropobs_change": _list_change, "largest_dropobs_published_rounded": "91, 116, 146, 214, 224, and 239",
         "largest_dropobs_published_inferential": "", "largest_dropobs_published_full": gen.fmt_num(91.04173),
         "largest_dropobs_alternative_full": gen.fmt_num(136.562595)},
        expect_err=["S21 largest_dropobs_change booked '%s' but the chain derives '%s'" % (_list_change, _toy_change),
                    "S21 largest_dropobs_published_rounded booked '91, 116, 146, 214, 224, and 239'"])
    add("s25_promoted_audit_booked", printed_ledger(_edge_values, _edge_apps, _edge_alts), F,
        {"largest_dropobs_change": _promoted_change,
         "largest_dropobs_published_rounded": "plotted point 0.07132 (read at figure precision)",
         "largest_dropobs_published_inferential": "", "largest_dropobs_published_full": gen.fmt_num(0.0713217),
         "largest_dropobs_alternative_full": gen.fmt_num(0.10698255)},
        expect_err=["S21 largest_dropobs_change booked '%s' but the chain derives '%s'" % (_promoted_change, _toy_change),
                    "S21 largest_dropobs_published_rounded booked 'plotted point 0.07132 (read at figure precision)'"],
        expect_warn=["S25 1 appearance is an audit description of a figure element (plotted point 1): 'article_body_p14_3';"])
    #     token-reading reads the row's printed_parsed, never the print: a recorded reading the port
    #     value misses is S12's refusal, an empty one too
    add("token_reading_misses", printed_ledger((dict(_designator_value, reproduced=0.47),), (_designator_app,), ()), F, {},
        expect_err=["S12 value 't3_c8_d' reads REPRODUCED on the half-unit leg, which does not hold against the print 'Panel B: 0.42' (half-unit at 2 decimal(s) against 0.42)"])
    # 6k. The label rule: a print states a number when its digits are the value's quantity, which
    #      a label before the number does not undo -- "slope = 0.40" states 0.40, so the value it
    #      prints is a champion candidate with the print verbatim in the companion cell
    _label_value = V("t3_c6_l", "text, the slope stated with its label", 0.4, "REPRODUCED", log_checkable="no", logged="",
                     printed_parsed="0.40", printed_decimals=2, **TOKEN)
    _label_app = {"appearance_id": "article_body_p14_1", "value_id": "t3_c6_l", "doc": "article", "section": "body",
                  "page": "14", "seq": 1, "element": "text", "location": "txt_p14_l1_n1", "detail": "\"slope = 0.40\"", "published": "slope = 0.40",
                  "inferential": []}
    _label_dropobs = {"alternative_id": "dropobs_t3_c6_l_rank1", "value_id": "t3_c6_l", "exercise": "dropobs",
                      "variant": "refit: drop obs 12 (influence rank 1)", "value": 0.58,
                      "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None}
    add("label_rule_print_champion_booked", printed_ledger((_label_value,), (_label_app,), (_unprinted_dropobs, _label_dropobs)),
        F, {"largest_dropobs_change": gen.fmt_num(abs(0.58 - 0.4) / 0.4), "largest_dropobs_published_rounded": "slope = 0.40",
            "largest_dropobs_published_inferential": "", "largest_dropobs_published_full": "0.4",
            "largest_dropobs_alternative_full": "0.58"},
        expect_err=[], forbid=["C3", "S12", "S20 largest_dropobs", "S21 largest_dropobs", "S25"])
    # 6m. the *_eligible cells under the printed-champion rule: a row over a reproducing base that
    #     has no appearance stating a number forces nothing; with no forcing row and no statement
    #     the chain books no with a basis naming the rows, and the card it renders is accepted; a
    #     card booking yes there is refused with the class named; a findings yes stays owed a run;
    #     a findings no is a stated withdrawal
    def unprinted_base_dropobs():
        led = printed_ledger(alts=())
        for al in led["alternatives"]:
            if al["exercise"] == "dropobs":
                al["value_id"] = "t3_c1_u"
                al["alternative_id"] = al["alternative_id"].replace("t1_c1_b", "t3_c1_u")
                al["value"] = {"dropobs_t3_c1_u_rank1": 3.0, "dropobs_t3_c1_u_rank2": 2.4}[al["alternative_id"]]
        return led
    add("elig_unprinted_base_card_is_chain", unprinted_base_dropobs(), F, {}, expect_err=[],
        forbid=["C3", "S20 dropobs_eligible", "S21 dropobs_eligible=no while", "S21 dropobs_eligible=no beside 2 dropobs row(s) over no",
                "S20 largest_dropobs", "S21 largest_dropobs"])
    def _elig_unprinted_probe(cd, rep):
        fields_u, rep_u = gen.derive(cd)
        want = ("ledger: 2 dropobs row(s), none over a printed reproducing base (t3_c1_u) (the WORKFLOW.md 7.2 "
                "rows: no otherwise)")
        if fields_u.get("dropobs_eligible") != "no" or rep_u["basis"].get("dropobs_eligible") != want \
                or fields_u.get("largest_dropobs_change") != "":
            rep.err("ELIG-VENDOR", "the chain function rendered dropobs_eligible %r (basis %r) / largest_dropobs_change %r over "
                    "unprinted-only rows, not no / the row-naming basis / blank"
                    % (fields_u.get("dropobs_eligible"), rep_u["basis"].get("dropobs_eligible"), fields_u.get("largest_dropobs_change")))
    add("elig_unprinted_base_derive", unprinted_base_dropobs(), F, {}, expect_err=[], forbid=["ELIG-VENDOR"],
        runner=_elig_unprinted_probe)
    add("elig_unprinted_base_booked_yes", unprinted_base_dropobs(), F, {"dropobs_eligible": "yes"},
        expect_err=["S21 %s=yes but the ledger's %d %s row(s) sit over no printed reproducing base (%d over a reproducing base "
                    "that has no appearance stating a number: not evidence of eligibility under the printed-champion "
                    "rule)" % ("dropobs_eligible", 2, "dropobs", 2)],
        forbid=["S20 dropobs_eligible"])
    add("elig_unprinted_base_stated_yes", unprinted_base_dropobs(),
        F + "- **dropobs_eligible**: yes -- owed: a printed estimate awaits its refits\n", {},
        expect_err=["S21 dropobs_eligible booked 'no' (ledger-derived) but findings.md L10 states 'yes'"],
        forbid=["S20 dropobs_eligible", "C3"])
    add("elig_unprinted_base_stated_no", unprinted_base_dropobs(),
        F + "- **dropobs_eligible**: no -- no printed value of the class is reproduced; the refits ran over a plotted point\n",
        {}, expect_err=[],
        forbid=["S20 dropobs_eligible", "S21 dropobs_eligible"])
    add("elig_printed_base_card_no_refused", printed_ledger(), F, {"dropobs_eligible": "no"},
        expect_err=["S21 %s=no while the ledger holds %d %s row(s) over a printed reproducing base" % ("dropobs_eligible", 2, "dropobs")])
    def unprinted_base_improvement():
        led = printed_ledger(alts=())
        led["alternatives"] = [a for a in led["alternatives"] if a["exercise"] == "dropobs"]
        led["alternatives"].append({"alternative_id": "multistart_t3_c1_u_10start", "value_id": "t3_c1_u", "exercise": "multistart",
                                    "variant": "10 dispersed starts", "value": 2.1,
                                    "seconds": None, "baseline_seconds": None, "machine": None, "runs": None, "statistic": None})
        led["alternatives"].append({"alternative_id": "reimpl_t3_c1_u", "value_id": "t3_c1_u", "exercise": "reimplementation",
                                    "variant": "vectorised loop", "value": 2.0,
                                    "seconds": 2.5, "baseline_seconds": 40.0, "machine": "8-core node", "runs": 5,
                                    "statistic": "median"})
        return led
    F_NO_GAIN = F.replace("- reimplementation: 40.0 s -> 2.5 s, gain 16 (logs/improvement_run1.log).\n", "").replace(
        "- **largest_reformulation_gain**: 1 — checked; no qualifying reformulation (logs/improvement_run1.log)\n", "")
    add("elig_unprinted_improvement_card_is_chain", unprinted_base_improvement(), F_NO_GAIN, {}, expect_err=[],
        forbid=["S20 improvement_eligible", "S21 improvement_eligible", "S21 multistart_eligible", "S21 precision_eligible",
                "C4", "C5", "S20 largest_", "S21 largest_"])
    add("elig_unprinted_improvement_booked_yes", unprinted_base_improvement(), F_NO_GAIN, {"improvement_eligible": "yes"},
        expect_err=["S21 %s=yes but the ledger's %d %s row(s) sit over no printed reproducing base (%d over a reproducing base "
                    "that has no appearance stating a number: not evidence of eligibility under the printed-champion "
                    "rule)" % ("improvement_eligible", 2, "reimplementation/reformulation/multistart/precision", 2)])
    # 6n. a range-valued base is no printed reproducing base (printed_base: a value reproduced as an
    #     interval {min, max}, not a number, under the README's indeterminacy clause -- can fill no
    #     largest_*_published_full): precision rows over the toy's added simulated value, whose print
    #     the range contains (the half-unit leg on a range: range_contains), force nothing; with no
    #     statement the chain books no with a basis naming the class, and the card it renders is
    #     accepted; a card booking yes there is refused with the class named; a findings no agrees;
    #     a findings yes contradicts the derivation. S11 names the range on an info line.
    SEED_RANGE = {"min": 0.58, "max": 0.66}
    def range_base_precision(status="REPRODUCED"):
        led = L()
        with_row(led, V("t2_c1_s", "Table 2 col 1 (toy)", dict(SEED_RANGE), status, log_checkable="no", logged=""),
                 {"appearance_id": "article_body_p14_1", "value_id": "t2_c1_s", "doc": "article",
                  "section": "body", "page": "14", "seq": 1, "element": "Table 2", "location": "t2_r1_c1", "detail": "col 1",
                  "published": "0.62", "inferential": []})
        for aid, value in (("precision_t2_c1_s_x10", 0.64), ("precision_t2_c1_s_x100", 0.61)):
            led["alternatives"].append({"alternative_id": aid, "value_id": "t2_c1_s", "exercise": "precision",
                                        "variant": "%s toy draws" % aid.rsplit("_", 1)[1],
                                        "value": value, "seconds": None, "baseline_seconds": None, "machine": None,
                                        "runs": None, "statistic": None})
        return led
    RANGE_CLASS = "%d over a range-valued base (reproduced an interval, not a number)" % 2
    add("elig_range_base_card_is_chain", range_base_precision(), F, {}, expect_err=[],
        forbid=["S12", "S20 precision_eligible", "S21 %s=no while" % "precision_eligible", "S21 %s booked" % "precision_eligible",
                "S21 %s=no beside %d %s row(s) over no" % ("precision_eligible", 2, "precision"), "S20 largest_precision",
                "S21 largest_precision", "S21 improvement_eligible"])
    def _elig_range_probe(cd, rep):
        fields_r, rep_r = gen.derive(cd)
        want = ("ledger: %d %s row(s), none over a printed reproducing base (%d over a range-valued base: %s) "
                "(the WORKFLOW.md 7.2 rows: no otherwise)" % (2, "precision", 2, "t2_c1_s"))
        if fields_r.get("precision_eligible") != "no" or rep_r["basis"].get("precision_eligible") != want \
                or fields_r.get("largest_precision_change") != "" or fields_r.get("improvement_eligible") != "yes":
            rep.err("ELIG-VENDOR", "the chain function rendered precision_eligible %r (basis %r) / largest_precision_change %r / "
                    "improvement_eligible %r over range-valued rows, not no / the class-naming basis / blank / yes"
                    % (fields_r.get("precision_eligible"), rep_r["basis"].get("precision_eligible"),
                       fields_r.get("largest_precision_change"), fields_r.get("improvement_eligible")))
    add("elig_range_base_derive", range_base_precision(), F, {}, expect_err=[], forbid=["ELIG-VENDOR"],
        runner=_elig_range_probe)
    add("elig_range_base_booked_yes", range_base_precision(), F, {"precision_eligible": "yes"},
        expect_err=["S21 %s=yes but the ledger's %d %s row(s) sit over no printed reproducing base (%s: not evidence of "
                    "eligibility under the printed-champion rule)" % ("precision_eligible", 2, "precision", RANGE_CLASS)],
        forbid=["S20 precision_eligible"])
    add("elig_range_base_stated_no", range_base_precision(),
        F + "- **%s**: no -- the toy moment comes out as a range, never as one number; retired\n" % "precision_eligible",
        {}, expect_err=[],
        forbid=["S20 precision_eligible", "S21 precision_eligible"])
    add("elig_range_base_stated_yes", range_base_precision(),
        F + "- **%s**: yes -- owed: a seeded toy run is still to be made\n" % "precision_eligible", {},
        expect_err=["S21 precision_eligible booked 'no' (ledger-derived) but findings.md L10 states 'yes'"],
        forbid=["S20 precision_eligible", "C5 %s=" % "largest_precision_change"])
    # 6o. S11 / S16 on the range form: admitted on a cell with a port value (an info line, no
    #     error); a range outside the print on the half-unit leg is S12's refusal; a range on a
    #     cell whose status names no port value is S16's
    def range_info(cd, rep):
        validate(cd, rep)
        if not any(x.startswith("S11 value 't2_c1_s' reproduced is a range [0.58, 0.66]: admitted") for x in rep.info):
            rep.err("S0", "missing the S11 info line naming the range")
    add("s11_range_admitted_info", range_base_precision(), F, {}, runner=range_info, expect_err=[], forbid=["S0", "S11"])
    led = range_base_precision()
    led["appearances"][-1]["published"] = "0.70"
    add("s11_range_outside_print_refused", led, F, {},
        expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the half-unit leg, which does not hold against the print '0.70'"])
    led = range_base_precision("NONRUNNABLE:COMPUTE-TOO-HIGH")
    add("s16_range_on_nonrunnable_refused", led, F, {},
        expect_err=["S16 value 't2_c1_s' status NONRUNNABLE:COMPUTE-TOO-HIGH requires `reproduced` empty"])
    # 7. a findings statement contradicting a ledger-derived cell -> S21 (b)
    add("stmt_vs_ledger", L(), F + "- **largest_dropobs_change**: 0.5\n", {},
        expect_err=["S21 largest_dropobs_change booked '"])
    # 8. metadata columns sit outside the chain: no S20 on them
    add("metadata_excluded", L(), F, {"manuscript_source": "published",
                                       "archive_status": "downloaded"},
        expect_err=[], forbid=["S20 manuscript_source", "S20 archive_status"])
    # 9. earliest_rundifference booked earlier than the ledger's member: an S21 error, with or
    #    without a findings statement of the booked value (the statement fills no cell; C2 reads
    #    the same)
    add("earliest_stmt", L(), F + "- **earliest_rundifference**: introduction\n",
        {"earliest_rundifference": "introduction"},
        expect_err=["S21 earliest_rundifference booked 'introduction' but the chain derives 'body'",
                    "C2 earliest_rundifference booked 'introduction' but the ledger's earliest member is later"],
        forbid=["S20 earliest_rundifference"])
    add("earliest_nostmt", L(), F, {"earliest_rundifference": "introduction"},
        expect_err=["S21 earliest_rundifference booked 'introduction' but the chain derives 'body'",
                    "C2 earliest_rundifference booked 'introduction' but the ledger's earliest member is later"],
        forbid=["S20 earliest_rundifference"])
    add("earliest_later", L(), F, {"earliest_rundifference": "appendix"},
        expect_err=["S21 earliest_rundifference booked 'appendix' but the ledger shows an "
                    "earlier member"])
    # 9b. earliest_logdifference (WORKFLOW.md 7.2 row `earliest_logdifference`). In the clean ledger
    #     both log strings equal their rows' reproduced values with no shipped artefact named (the
    #     row builder logs repr(rep)): suspects, deciding nothing -> the chain derives none (and
    #     t1_c2_b's 8.7654321 renders the print -8.77 under the family's sign rendering anyway).
    #     LM() names the deposit's estimates.log in t1_c2_b's `original_script` and logs 8.7954321,
    #     which no family rendering brings to -8.77 -> a member at body.
    def LM(logged_c2="8.7954321", logged_c1=None, extra=None):
        led = L()
        for v in led["values"]:
            if v["value_id"] == "t1_c2_b":
                v["logged"] = logged_c2
                v["original_script"] = "estimates.log"
            if v["value_id"] == "t1_c1_b" and logged_c1 is not None:
                v["logged"] = logged_c1
                v["label"] += " (deposit main.log)"
        if extra:
            led["values"].append(extra["value"])
            led["appearances"].append(extra["appearance"])
        return led
    def suspect_led(label_suffix=""):
        led = L()
        for v in led["values"]:
            if v["value_id"] == "t1_c2_b":
                v["reproduced"] = 8.7954321
                v["logged"] = "8.7954321"
                v["label"] += label_suffix
        return led
    add("logdiff_suspects_none", L(), F, {"earliest_logdifference": "body"},
        expect_err=["S21 earliest_logdifference booked 'body' but the chain derives 'none'"])
    add("logdiff_member_clean", LM(), F, {}, expect_err=[],
        forbid=["C6", "S20 earliest_logdifference", "S21 earliest_logdifference"])
    add("logdiff_none_over_member", LM(), F, {"earliest_logdifference": "none"},
        expect_err=["C6 earliest_logdifference booked none but ledger holds class member at "
                    "'article_body_p13_1'",
                    "S21 earliest_logdifference booked 'none' but the ledger shows an earlier "
                    "member"])
    add("logdiff_agrees_booked_body", LM("-8.77"), F, {"earliest_logdifference": "body"},
        expect_err=["S21 earliest_logdifference booked 'body' but the chain derives 'none'"])
    add("logdiff_unparsable_hint", LM("see the estimation log"), F,
        {"earliest_logdifference": "body"},
        expect_err=["S21 earliest_logdifference booked 'body' but the chain derives 'none' (ledger: 3 appearances, "
                    "3 log-checkable row(s), no logged string differing at printed precision): the cell is the "
                    "ledger's derivation, never filled from findings.md -- the ledger holds a log-checkable value "
                    "whose logged string is not a number with an appearance in that section that the chain function "
                    "does not count: record the log's own number as the logged string"],
        forbid=["S20 earliest_logdifference"])
    add("logdiff_stmt", LM(), F + "- **earliest_logdifference**: introduction\n",
        {"earliest_logdifference": "introduction"},
        expect_err=["S21 earliest_logdifference booked 'introduction' but the chain derives 'body'",
                    "C6 earliest_logdifference booked 'introduction' but the ledger's earliest member is later"],
        forbid=["S20 earliest_logdifference"])
    add("logdiff_engine_float_member", LM("8.7954321e+00"), F,
        {"earliest_logdifference": "none"},
        expect_err=["C6 earliest_logdifference booked none but ledger holds class member at "
                    "'article_body_p13_1'"])
    add("logdiff_engine_float_agrees", LM("-8.770e+00"), F, {"earliest_logdifference": "body"},
        expect_err=["S21 earliest_logdifference booked 'body' but the chain derives 'none'"])
    add("logdiff_parenthesised_decides_nothing", LM("(8.7954321)"), F,
        {"earliest_logdifference": "body"},
        expect_err=["S21 earliest_logdifference booked 'body' but the chain derives 'none'",
                    "C6 earliest_logdifference booked 'body' but the ledger holds no class member"],
        forbid=["S20 earliest_logdifference"])
    led = LM("-8.77", logged_c1="1.26")
    for v in led["values"]:
        if v["value_id"] == "t1_c1_b":
            v["tolerance"] = 0.05
    add("logdiff_tolerance_no_fence", led, F, {"earliest_logdifference": "none"},
        expect_err=["C6 earliest_logdifference booked none but ledger holds class member at "
                    "'article_body_p12_1'",
                    "S21 earliest_logdifference booked 'none' but the ledger shows an earlier "
                    "member"])
    def share_row(logged, published, reproduced):
        return {"value": V("t3_c1_p", "Table 3 col 1 share", reproduced, "REPRODUCED", logged=logged),
                "appearance": {"appearance_id": "article_body_p14_1", "value_id": "t3_c1_p",
                               "doc": "article", "section": "body", "page": "14", "seq": 1,
                               "element": "Table 3", "location": "t3_r1_c1", "detail": "col 1",
                               "published": published, "inferential": []}}
    add("logdiff_render_family_valid", LM("-8.77", extra=share_row("0.0523", "5.23", 5.23)),
        F, {}, expect_err=[], forbid=["C6", "S12", "S20 earliest_logdifference", "S21 earliest_logdifference"])
    add("logdiff_render_family_exempt", LM("-8.77", extra=share_row("0.0523", "5.23", 5.23)),
        F, {"earliest_logdifference": "body"},
        expect_err=["S21 earliest_logdifference booked 'body' but the chain derives 'none'",
                    "C6 earliest_logdifference booked 'body' but the ledger holds no class member"],
        forbid=["S12"])
    add("logdiff_no_family_rendering_member", LM("-8.77", extra=share_row("0.0523", "5.24", 5.24)),
        F, {"earliest_logdifference": "none"},
        expect_err=["C6 earliest_logdifference booked none but ledger holds class member at "
                    "'article_body_p14_1'",
                    "S21 earliest_logdifference booked 'none' but the ledger shows an earlier "
                    "member"])
    led = L()
    for v in led["values"]:
        v["log_checkable"] = "no"
        v["logged"] = ""
    add("logdiff_nolog_none", led, F, {"earliest_logdifference": "body"},
        expect_err=["S21 earliest_logdifference booked 'body' but the chain derives 'none'"])
    led = LM()
    for v in led["values"]:
        if v["value_id"] == "t1_c2_b":
            v["log_checkable"] = "no"
    add("logdiff_not_checkable_gate", led, F, {"earliest_logdifference": "none"},
        expect_err=["S16 value 't1_c2_b' logged must be empty when log_checkable=no"],
        forbid=["C6", "S21 earliest_logdifference", "S20 earliest_logdifference"])
    led = suspect_led(" (per J.M. the convention holds; e.g. the table)")
    add("logdiff_initials_not_evidence", led, F, {"earliest_logdifference": "body"},
        expect_err=["S21 earliest_logdifference booked 'body' but the chain derives 'none'"])
    add("logdiff_suspect_decides_nothing", suspect_led(), F, {"earliest_logdifference": "body"},
        expect_err=["S21 earliest_logdifference booked 'body' but the chain derives 'none'"])
    led = suspect_led(" (deposit main.log)")
    add("logdiff_suspect_named_artefact", led, F, {"earliest_logdifference": "none"},
        expect_err=["C6 earliest_logdifference booked none but ledger holds class member at "
                    "'article_body_p13_1'"])
    #     the artefact may be named in `original_script` too (the README's row)
    led = suspect_led()
    for v in led["values"]:
        if v["value_id"] == "t1_c2_b":
            v["original_script"] = "code/estimates.do"
    add("logdiff_suspect_named_in_original_script", led, F, {"earliest_logdifference": "none"},
        expect_err=["C6 earliest_logdifference booked none but ledger holds class member at "
                    "'article_body_p13_1'"])
    #     a whole number (a count) is written with the same digits by every output: a logged
    #     string equal to a whole-number reproduced value is no suspect, so the row is a member
    #     with no artefact named (412 against the print -8.77), under either spelling of the count
    def count_led(logged):
        led = L()
        for v in led["values"]:
            if v["value_id"] == "t1_c2_b":
                v["reproduced"] = 412.0
                v["logged"] = logged
        return led
    add("logdiff_whole_number_member", count_led("412"), F, {"earliest_logdifference": "none"},
        expect_err=["C6 earliest_logdifference booked none but ledger holds class member at "
                    "'article_body_p13_1'",
                    "S21 earliest_logdifference booked 'none' but the ledger shows an earlier "
                    "member"])
    add("logdiff_whole_number_member_booked", count_led("412.0"), F, {"earliest_logdifference": "body"},
        expect_err=[], forbid=["C6", "S20 earliest_logdifference", "S21 earliest_logdifference"])
    #     the three forms of `tolerance_source` (the README's row): explicit with its file and line,
    #     inferred from an engine default, and set by the port's own calculation; a list of the three
    #     passes; free text in none of the forms is S3's error, and so is the word port with no setting
    def tolsrc_led(ts):
        led = L()
        for v in led["values"]:
            if v["value_id"] == "t1_c2_b":
                v["tolerance_source"] = ts
        return led
    add("tolerance_source_port_form", tolsrc_led("1e-6 ABS solver_tolerance port"), F, {},
        expect_err=[], forbid=["S3"])
    add("tolerance_source_three_forms_listed",
        tolsrc_led(["1e-6 ABS solver_tolerance port", "1e-4 REL TolX code/estimate.m:5",
                    "default Stata tolerance 1e-6"]), F, {}, expect_err=[], forbid=["S3"])
    add("tolerance_source_free_text_refused", tolsrc_led("1e-6 ABS tolerance of the fit"), F, {},
        expect_err=["S3 value 't1_c2_b' tolerance_source '1e-6 ABS tolerance of the fit' is not in the README's form "
                    "`<value> <ABS|REL> <setting> <file>:<line>` (explicit), `default <engine> <setting> <value>` "
                    "(inferred) or `<value> <ABS|REL> <setting> port` (the port's own)"])
    add("tolerance_source_port_without_setting_refused", tolsrc_led("1e-6 ABS port"), F, {},
        expect_err=["S3 value 't1_c2_b' tolerance_source '1e-6 ABS port' is not in the README's form"])
    # 10. rendering-normalised companions: glyph / spacing differences are not contradictions
    add("companion_render", L(), F, {"largest_dropobs_published_inferential": "SE (0.456)",
                                      "largest_multistart_published_rounded": "−8.77"},
        expect_err=[], forbid=["S21 largest_dropobs_published_inferential",
                               "S21 largest_multistart_published_rounded"])
    # 11. a marked statement whose value is outside the field's enum is named as such,
    # never reported as "no statement of the field" (precision_eligible: the toy holds no
    # precision row, so the chain derives no and the booked yes differs from it)
    add("enum_outside", L(), F + "- **precision_eligible**: maybe\n",
        {"precision_eligible": "yes"},
        expect_err=["S21 precision_eligible=yes but the ledger holds no precision row: the chain derives no (the run "
                    "over a printed reproducing base is owed); findings.md states 'maybe' (L10), outside the field's "
                    "enum {yes, no}, which fills no cell"],
        forbid=["findings.md states no eligibility call"])
    # 11a. extension_found / extension_type are read from the ledger's extension rows alone (the
    #      README's row: yes wherever the ledger holds an extension row): the toy ledger holds none, so a
    #      card booking yes contradicts the chain whatever findings.md says; a ledger with an extension
    #      row derives yes and the nature its variant names; two extension rows take the one whose value
    #      appears earliest in the article; a row naming no nature leaves extension_type blank
    def ext_ledger(*rows):
        led = L()
        for aid, vid, variant in rows:
            led["alternatives"].append({"alternative_id": aid, "value_id": vid, "exercise": "extension",
                                        "variant": variant, "value": 1.2345, "seconds": None,
                                        "baseline_seconds": None, "machine": None, "runs": None,
                                        "statistic": None})
        return led
    F_ext_yes = F.replace("- **extension_found**: no",
                          "- **extension_found**: yes \u2014 the toy registers an extension of the Table 1 coefficient\n"
                          "- **extension_type**: sensitivity")
    add("extension_found_yes_without_ledger_row", L(), F_ext_yes, {"extension_found": "yes", "extension_type": "sensitivity"},
        expect_err=["S21 extension_found booked 'yes' but the chain derives 'no' (ledger: no extension row)"])
    def _ext_probe(want_found, want_type):
        def run(cd, rep):
            fields_s, _ = gen.derive(cd)
            got = (fields_s.get("extension_found"), fields_s.get("extension_type"))
            if got != (want_found, want_type):
                rep.err("EXT-VENDOR", "extension derived %r, not %r" % (got, (want_found, want_type)))
        return run
    add("extension_row_derives_yes_typed",
        ext_ledger(("extension_t1_c1_b", "t1_c1_b", "extension_type:sensitivity")), F, {},
        runner=_ext_probe("yes", "sensitivity"), expect_err=[], forbid=["EXT-VENDOR"])
    add("extension_row_card_validates",
        ext_ledger(("extension_t1_c1_b", "t1_c1_b", "extension_type:sensitivity")),
        F.replace("- **extension_found**: no", "- **extension_found**: yes"), {},
        expect_err=[], forbid=["S21 extension_found", "S20 extension_found", "S21 extension_type", "S20 extension_type", "C8"])
    add("extension_row_card_no_contradicts",
        ext_ledger(("extension_t1_c1_b", "t1_c1_b", "extension_type:sensitivity")), F,
        {"extension_found": "no", "extension_type": ""},
        expect_err=["S21 extension_found booked 'no' but the chain derives 'yes' (ledger: 1 extension row(s))"])
    add("extension_rows_earliest_value_names_type",
        ext_ledger(("extension_t1_c2_b", "t1_c2_b", "extension_type:substantive"),
                   ("extension_t1_c1_b", "t1_c1_b", "extension_type:uncertainty")), F, {},
        runner=_ext_probe("yes", "uncertainty"), expect_err=[], forbid=["EXT-VENDOR"])
    add("extension_row_without_nature_blank_type",
        ext_ledger(("extension_t1_c1_b", "t1_c1_b", "a CI on the Table 1 coefficient")), F, {},
        runner=_ext_probe("yes", ""), expect_err=[], forbid=["EXT-VENDOR"])
    #      the earliest extension row is the earliest, typed or not: an untyped row over the value
    #      appearing first leaves the cell blank, and a later typed row over a later value never
    #      books itself as the earliest (the card the chain renders then trips C8, the registration
    #      being incomplete)
    add("extension_untyped_earliest_not_skipped",
        ext_ledger(("extension_t1_c1_b", "t1_c1_b", "a CI on the Table 1 coefficient"),
                   ("extension_t1_c2_b", "t1_c2_b", "extension_type:substantive")), F, {},
        runner=_ext_probe("yes", ""), expect_err=[], forbid=["EXT-VENDOR"])
    add("extension_untyped_earliest_card_later_type_refused",
        ext_ledger(("extension_t1_c1_b", "t1_c1_b", "a CI on the Table 1 coefficient"),
                   ("extension_t1_c2_b", "t1_c2_b", "extension_type:substantive")),
        F.replace("- **extension_found**: no", "- **extension_found**: yes"),
        {"extension_found": "yes", "extension_type": "substantive"},
        expect_err=["S20 extension_type='substantive' has no basis: the ledger derives nothing (no basis (the earliest "
                    "extension row extension_t1_c1_b names no nature"])
    # 11a'. the inference chain from the ledger alone (WORKFLOW.md 7.2): a findings statement of
    #      declares_runnable, of an eligibility call, of an earliest_* cell or of the
    #      run-difference's full value fills no cell -- the chain renders the ledger's derivation
    #      (declares_runnable from the values rows' own flags: yes where any row is declared
    #      runnable, no where every row carries no; an eligibility call no with no row over a printed
    #      reproducing base; an earliest_* cell none or blank; the full value from the `logged`
    #      column) and the validator names each statement as a contradiction of the derivation
    F_fill = F.replace("- **declares_runnable**: yes — the package README declares the data sufficient",
                       "- **declares_runnable**: no — the package README declares the data insufficient") + (
        "- **dropobs_eligible**: yes -- a reproducible point estimate; the refits are owed\n"
        "- **improvement_eligible**: yes -- a simulated moment; the runs are owed\n"
        "- **earliest_nonrunnable**: body\n- **earliest_rundifference_published_full**: -8.7701234\n")
    def _fill_probe(cd, rep):
        fields_f, rep_f = gen.derive(cd)
        want = {"declares_runnable": "yes", "dropobs_eligible": "no", "improvement_eligible": "no",
                "multistart_eligible": "no", "precision_eligible": "no", "earliest_nonrunnable": "none",
                "earliest_rundifference_published_full": ""}
        got = {k: fields_f.get(k) for k in want}
        if got != want:
            rep.err("FILL-VENDOR", "the chain function rendered %r, not %r: a findings statement filled a cell"
                    % (got, want))
        for k in ("declares_runnable", "dropobs_eligible", "improvement_eligible", "earliest_nonrunnable"):
            if not rep_f["basis"].get(k, "").startswith("ledger"):
                rep.err("FILL-VENDOR", "%s basis %r is not the ledger's" % (k, rep_f["basis"].get(k)))
    led = L()
    led["alternatives"] = [a for a in led["alternatives"]
                           if a["exercise"] not in ("dropobs", "reimplementation", "reformulation", "multistart", "precision")]
    add("chain_findings_fill_nothing_derive", led, F_fill, {}, runner=_fill_probe, expect_err=[], forbid=["FILL-VENDOR"])
    add("chain_findings_fill_nothing_validates", led, F_fill, {},
        expect_err=["S21 declares_runnable booked 'yes' (ledger-derived) but findings.md L2 states 'no': the statement "
                    "contradicts the ledger",
                    "S21 dropobs_eligible booked 'no' (ledger-derived) but findings.md L10 states 'yes'",
                    "S21 improvement_eligible booked 'no' (ledger-derived) but findings.md L11 states 'yes'",
                    "S21 earliest_nonrunnable booked 'none' (ledger-derived) but findings.md L12 states 'body'"],
        forbid=["S20 declares_runnable", "S20 dropobs_eligible", "S20 improvement_eligible", "S20 earliest_nonrunnable",
                "S20 earliest_rundifference_published_full"])
    add("chain_findings_fill_nothing_card_booked", led, F_fill,
        {"declares_runnable": "no", "dropobs_eligible": "yes", "improvement_eligible": "yes", "earliest_nonrunnable": "body",
         "earliest_rundifference_published_full": "-8.7701234"},
        expect_err=["S21 declares_runnable booked 'no' but the chain derives 'yes'",
                    "S21 dropobs_eligible=yes but the ledger holds no dropobs row: the chain derives no",
                    "S21 improvement_eligible=yes but the ledger holds no reimplementation/reformulation/multistart/precision "
                    "row: the chain derives no",
                    "S21 earliest_nonrunnable booked 'body' but the chain derives 'none'",
                    "S20 earliest_rundifference_published_full='-8.7701234' has no basis: the ledger derives nothing"])
    #      declares_runnable from the rows: every row no derives no (the card the chain renders
    #      validates, and a findings yes contradicts it); a single gated row leaves the field yes
    def flags(*tokens):
        led2 = L()
        for v, tok in zip(led2["values"], tokens):
            v["declares_runnable"] = tok
        return led2
    def _decl_probe(want):
        def run(cd, rep):
            fields_d, rep_d = gen.derive(cd)
            if fields_d.get("declares_runnable") != want or not rep_d["basis"].get("declares_runnable", "").startswith("ledger"):
                rep.err("DECL-VENDOR", "declares_runnable derived %r (basis %r), not %r from the rows"
                        % (fields_d.get("declares_runnable"), rep_d["basis"].get("declares_runnable"), want))
        return run
    add("declares_runnable_all_rows_no_derives_no", flags("no", "no", "no"), F, {},
        runner=_decl_probe("no"), expect_err=[], forbid=["DECL-VENDOR"])
    add("declares_runnable_all_rows_no_findings_yes_contradicts", flags("no", "no", "no"), F, {},
        expect_err=["S21 declares_runnable booked 'no' (ledger-derived) but findings.md L2 states 'yes': the statement "
                    "contradicts the ledger"],
        forbid=["S20 declares_runnable"])
    add("declares_runnable_one_gated_row_stays_yes", flags("yes", "no", "yes"), F, {},
        runner=_decl_probe("yes"), expect_err=[], forbid=["DECL-VENDOR"])
    add("declares_runnable_one_gated_row_card_validates", flags("yes", "no", "yes"), F, {},
        expect_err=[], forbid=["S20 declares_runnable", "S21 declares_runnable"])
    #      the run-difference's full value is the anchoring row's `logged` string read as one number
    #      (the authors' shipped artefact), never a findings statement: LM() below names the package's
    #      log and logs 8.7954321 on the DIFFERS anchor
    def _full_probe(want):
        def run(cd, rep):
            fields_l, rep_l = gen.derive(cd)
            got = fields_l.get("earliest_rundifference_published_full")
            if got != want or (want and not rep_l["basis"].get("earliest_rundifference_published_full", "").startswith("ledger")):
                rep.err("FULL-VENDOR", "earliest_rundifference_published_full derived %r (basis %r), not %r"
                        % (got, rep_l["basis"].get("earliest_rundifference_published_full"), want))
        return run
    led = L()
    for v in led["values"]:
        if v["value_id"] == "t1_c2_b":
            v["logged"], v["original_script"] = "8.7954321", "estimates.log"
    add("rundifference_full_from_logged", led, F, {}, runner=_full_probe("8.7954321"), expect_err=[], forbid=["FULL-VENDOR"])
    add("rundifference_full_from_logged_card_validates", led, F, {}, expect_err=[],
        forbid=["S20 earliest_rundifference_published_full", "S21 earliest_rundifference_published_full"])
    add("rundifference_full_suspect_logged_blank", L(), F + "- **earliest_rundifference_published_full**: -8.7701234\n", {},
        runner=_full_probe(""), expect_err=[], forbid=["FULL-VENDOR"])
    # 11b. C1 reads NONRUNNABLE membership as the chain function does: a row with no port value
    #      whose status is NONRUNNABLE:<label> under a package-fact label (PACKAGE-DATA-ABSENT,
    #      PACKAGE-CODE-ABSENT), declared runnable, is a member under both readings, so a booked
    #      `none` trips C1 and S21 together -- never S21 alone on a C1-clean card
    def nr_ledger(status, section="body", doc="article", page="14", **kw):
        led = L()
        with_row(led, V("t3_c1_g", "Table 3 col 1 gamma", None, status, **kw),
                 {"appearance_id": "%s_%s_p%s_1" % (doc, section, page), "value_id": "t3_c1_g", "doc": doc,
                  "section": section, "page": page, "seq": 1, "element": "Table 3", "location": "t3_r1_c1", "detail": "col 1",
                  "published": "0.9", "inferential": []})
        return led
    for tag, status in (("data_absent", "NONRUNNABLE:PACKAGE-DATA-ABSENT"),
                        ("code_absent", "NONRUNNABLE:PACKAGE-CODE-ABSENT")):
        add("c1_chain_" + tag, nr_ledger(status), F, {"earliest_nonrunnable": "none"},
            expect_err=["C1 earliest_nonrunnable booked none but ledger holds class member",
                        "S21 earliest_nonrunnable booked 'none' but the ledger shows an "
                        "earlier member"],
            forbid=["S16", "S17"])
    #      a project-limit row (SOFTWARE-UNAVAILABLE:<name>, COMPUTE-TOO-HIGH) is a limit of this
    #      project, not an undocumented omission from the package: never the anchor. A ledger whose
    #      only NONRUNNABLE row is such a row derives `none` and is VALID with `none` booked; a card
    #      that books the row's section as the anchor is refused by C1 (and has no basis, S20)
    def _nr_none_probe(cd, rep):
        validate(cd, rep)
        fields_s, _ = gen.derive(cd)
        if fields_s.get("earliest_nonrunnable") != "none":
            rep.err("RS-VENDOR", "earliest_nonrunnable derived %r, not 'none'" % fields_s.get("earliest_nonrunnable"))
    for tag, status in (("software", "NONRUNNABLE:SOFTWARE-UNAVAILABLE:stata"),
                        ("compute", "NONRUNNABLE:COMPUTE-TOO-HIGH")):
        add("c1_project_limit_%s_none_valid" % tag, nr_ledger(status), F, {"earliest_nonrunnable": "none"},
            runner=_nr_none_probe, expect_err=[],
            forbid=["C1", "S20 earliest_nonrunnable", "S21 earliest_nonrunnable", "S16", "S17", "RS-VENDOR"])
        add("c1_project_limit_%s_anchor_refused" % tag, nr_ledger(status), F, {"earliest_nonrunnable": "body"},
            expect_err=["C1 earliest_nonrunnable booked 'body' on a project-limit row alone (value 't3_c1_g', "
                        "status %s, appearance 'article_body_p14_1'): a limit of this project never sets the "
                        "anchor" % status,
                        "S21 earliest_nonrunnable booked 'body' but the chain derives 'none'"],
            forbid=["S16", "S17"])
    #      a documented restriction (PACKAGE-DATA-ABSENT with declares_runnable = no) is no member:
    #      `none` booked is VALID and derived
    add("c1_documented_restriction_none_valid", nr_ledger("NONRUNNABLE:PACKAGE-DATA-ABSENT", declares_runnable="no"), F,
        {"earliest_nonrunnable": "none"}, runner=_nr_none_probe, expect_err=[],
        forbid=["C1", "S21 earliest_nonrunnable", "S16", "S17", "RS-VENDOR"])
    #      a package-fact row declared runnable books its section: `body` is CONSISTENT
    add("c1_code_absent_body_consistent", nr_ledger("NONRUNNABLE:PACKAGE-CODE-ABSENT"), F, {"earliest_nonrunnable": "body"},
        expect_err=[], forbid=["C1", "S20 earliest_nonrunnable", "S21 earliest_nonrunnable", "S16", "S17"])
    #      a label outside the README (a bare NONRUNNABLE, a mixed-case software name, a label the
    #      layout does not list) is S16's refusal (S17's too where the status is no token of the
    #      layout); the chain function does not class the row, so the card it renders books none and
    #      C1 draws no line
    for tag, status, codes in (("bare", "NONRUNNABLE", ["S16 value 't3_c1_g' status 'NONRUNNABLE' is not a status of the README"]),
                               ("upper_software", "NONRUNNABLE:SOFTWARE-UNAVAILABLE:Stata",
                                ["S16 value 't3_c1_g' status 'NONRUNNABLE:SOFTWARE-UNAVAILABLE:Stata': the label 'SOFTWARE-UNAVAILABLE:Stata' is not a runnability label"]),
                               ("unlisted_label", "NONRUNNABLE:UNLISTED-LABEL",
                                ["S17 value 't3_c1_g' field status carries 'NONRUNNABLE:UNLISTED-LABEL': not a token "
                                 "of the ledger layout",
                                 "S16 value 't3_c1_g' status 'NONRUNNABLE:UNLISTED-LABEL': the label"])):
        add("c1_label_" + tag, nr_ledger(status), F, {}, expect_err=codes, forbid=["C1", "S21 earliest_nonrunnable"])
    #      a status that names a port value beside a null `reproduced` (and the reverse) is S16's
    #      refusal; the chain keeps such a row out of every class and names the contradiction
    add("status_reproduced_without_value", nr_ledger("REPRODUCED", comparison_leg="half-unit", comparison_class="plain",
                                                     reproduced_se="n/a:x", reproduced_se_method="none"), F, {},
        expect_err=["S16 value 't3_c1_g' status REPRODUCED requires a port value in `reproduced` (null given)"],
        forbid=["C1", "C2", "S21 earliest"])
    led = L()
    led["values"][0]["status"] = "NONRUNNABLE:PACKAGE-DATA-ABSENT"
    add("status_nonrunnable_with_value", led, F, {},
        expect_err=["S16 value 't1_c1_b' status NONRUNNABLE:PACKAGE-DATA-ABSENT requires `reproduced` empty"],
        forbid=["C1", "C3"])
    #      an IN-PROGRESS row (verification not complete) is never a C1 member and makes
    #      reproduction_status incomplete; a NOT-REPRODUCIBLE row with its status_reason is blocked, not a
    #      member
    add("in_progress_not_member", nr_ledger("IN-PROGRESS"), F, {"earliest_nonrunnable": "none"},
        expect_err=[], forbid=["C1", "S21 earliest_nonrunnable", "S16", "S17"])
    add("not_reproducible_not_member", nr_ledger("NOT-REPRODUCIBLE", status_reason="NOT-A-CALCULATION"), F,
        {"earliest_nonrunnable": "none"}, expect_err=[], forbid=["C1", "S21 earliest_nonrunnable", "S16", "S17"])
    add("not_reproducible_needs_reason", nr_ledger("NOT-REPRODUCIBLE"), F, {},
        expect_err=["S16 value 't3_c1_g' status_reason '': a NOT-REPRODUCIBLE cell carries one of NOT-A-CALCULATION, NO-PRODUCING-CODE, OUT-OF-SCOPE, NEEDS-ORIGINAL-SOFTWARE"])
    #      a token outside the README's table is refused on a NOT-REPRODUCIBLE cell; a reason of the
    #      table is refused on every other status (status_reason is empty on every status but
    #      NOT-REPRODUCIBLE)
    add("not_reproducible_unlisted_reason_refused", nr_ledger("NOT-REPRODUCIBLE", status_reason="UNLISTED-REASON"), F, {},
        expect_err=["S16 value 't3_c1_g' status_reason 'UNLISTED-REASON': a NOT-REPRODUCIBLE cell carries one of NOT-A-CALCULATION, NO-PRODUCING-CODE, OUT-OF-SCOPE, NEEDS-ORIGINAL-SOFTWARE"])
    for tag, status, kw in (("in_progress", "IN-PROGRESS", {}),
                            ("nonrunnable", "NONRUNNABLE:PACKAGE-DATA-ABSENT", {}),
                            ("reproduced", "REPRODUCED", dict(reproduced=0.9))):
        add("no_producing_code_on_%s_refused" % tag, nr_ledger(status, status_reason="NO-PRODUCING-CODE", **kw), F, {},
            expect_err=["S16 value 't3_c1_g' status_reason 'NO-PRODUCING-CODE' on a %s cell: empty on every status but NOT-REPRODUCIBLE" % status])
    #      NEEDS-ORIGINAL-SOFTWARE (the value cannot be reproduced from documented routines alone; a limit of
    #      this project, not of the replication package) is a reason of the table: accepted on a
    #      NOT-REPRODUCIBLE cell, refused on every other status. The row is no C1 member: `none` booked is
    #      VALID and derived; a card that books the row's section on that row alone is refused as a
    #      project-limit row is (C1), and the S21 line names no ledger member to book there
    def _nos_no_hint_probe(cd, rep):
        validate(cd, rep)
        if any("that the chain function does not count" in e for e in rep.errors):
            rep.err("HINT-VENDOR", "S21 names a row under a limit of this project as a member to book")
    add("needs_original_software_not_member", nr_ledger("NOT-REPRODUCIBLE", status_reason="NEEDS-ORIGINAL-SOFTWARE"),
        F, {"earliest_nonrunnable": "none"}, runner=_nr_none_probe, expect_err=[],
        forbid=["C1", "S20 earliest_nonrunnable", "S21 earliest_nonrunnable", "S16", "S17", "RS-VENDOR"])
    add("needs_original_software_section_refused",
        nr_ledger("NOT-REPRODUCIBLE", status_reason="NEEDS-ORIGINAL-SOFTWARE"), F, {"earliest_nonrunnable": "body"},
        runner=_nos_no_hint_probe,
        expect_err=["C1 earliest_nonrunnable booked 'body' on a project-limit row alone (value 't3_c1_g', "
                    "status NOT-REPRODUCIBLE, appearance 'article_body_p14_1')",
                    "S21 earliest_nonrunnable booked 'body' but the chain derives 'none'"],
        forbid=["S16", "S17", "HINT-VENDOR"])
    for tag, status, kw in (("in_progress", "IN-PROGRESS", {}),
                            ("nonrunnable", "NONRUNNABLE:COMPUTE-TOO-HIGH", {}),
                            ("reproduced", "REPRODUCED", dict(reproduced=0.9))):
        add("needs_original_software_on_%s_refused" % tag,
            nr_ledger(status, status_reason="NEEDS-ORIGINAL-SOFTWARE", **kw), F, {},
            expect_err=["S16 value 't3_c1_g' status_reason 'NEEDS-ORIGINAL-SOFTWARE' on a %s cell: empty on "
                        "every status but NOT-REPRODUCIBLE" % status])
    def _repstatus_probe(want):
        def run(cd, rep):
            fields_s, _ = gen.derive(cd)
            if fields_s.get("reproduction_status") != want:
                rep.err("RS-VENDOR", "reproduction_status derived %r, not %r" % (fields_s.get("reproduction_status"), want))
        return run
    #      reproduction_status takes the README's domain (complete / package-gated / incomplete) and its
    #      derivation from the appearance-named values rows: the toy (one REPRODUCED, one DIFFERS, one REPRODUCED
    #      value) derives complete -- a DIFFERS value is recomputed; a row the package declares not runnable
    #      (declares_runnable no) and a NOT-A-CALCULATION row keep it complete; a package-fact label or a
    #      NO-PRODUCING-CODE row on a value the package declares runnable (a package-undocumented
    #      exclusion) makes it package-gated, the same rows under declares_runnable no a documented one
    #      (complete), as does an OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE row under declares_runnable no; an
    #      IN-PROGRESS row, a project-limit label, an OUT-OF-SCOPE row and a NEEDS-ORIGINAL-SOFTWARE row (a limit
    #      of this project) make it incomplete; the card the chain renders VALIDATES on S21 in each case
    add("reproduction_status_toy_complete", L(), F, {}, runner=_repstatus_probe("complete"),
        expect_err=[], forbid=["RS-VENDOR"])
    for tag, status, kw in (("documented_restriction", "NONRUNNABLE:PACKAGE-DATA-ABSENT", dict(declares_runnable="no")),
                            ("documented_restriction_project_limit", "NONRUNNABLE:COMPUTE-TOO-HIGH", dict(declares_runnable="no")),
                            ("not_a_calculation", "NOT-REPRODUCIBLE", dict(status_reason="NOT-A-CALCULATION")),
                            ("no_producing_code_declared", "NOT-REPRODUCIBLE", dict(status_reason="NO-PRODUCING-CODE", declares_runnable="no")),
                            ("out_of_scope_declared", "NOT-REPRODUCIBLE", dict(status_reason="OUT-OF-SCOPE", declares_runnable="no")),
                            ("needs_original_software_declared", "NOT-REPRODUCIBLE",
                             dict(status_reason="NEEDS-ORIGINAL-SOFTWARE", declares_runnable="no"))):
        add("reproduction_status_%s_complete" % tag, nr_ledger(status, **kw), F, {},
            runner=_repstatus_probe("complete"), expect_err=[], forbid=["RS-VENDOR"])
    for tag, status, kw in (("package_data_absent", "NONRUNNABLE:PACKAGE-DATA-ABSENT", {}),
                            ("package_code_absent", "NONRUNNABLE:PACKAGE-CODE-ABSENT", {}),
                            ("no_producing_code", "NOT-REPRODUCIBLE", dict(status_reason="NO-PRODUCING-CODE"))):
        add("reproduction_status_%s_package_gated" % tag, nr_ledger(status, **kw), F, {},
            runner=_repstatus_probe("package-gated"), expect_err=[], forbid=["RS-VENDOR"])
    for tag, status, kw in (("in_progress", "IN-PROGRESS", {}),
                            ("software_unavailable", "NONRUNNABLE:SOFTWARE-UNAVAILABLE:toyengine", {}),
                            ("compute_too_high", "NONRUNNABLE:COMPUTE-TOO-HIGH", {}),
                            ("out_of_scope", "NOT-REPRODUCIBLE", dict(status_reason="OUT-OF-SCOPE")),
                            ("needs_original_software", "NOT-REPRODUCIBLE", dict(status_reason="NEEDS-ORIGINAL-SOFTWARE"))):
        add("reproduction_status_%s_incomplete" % tag, nr_ledger(status, **kw), F, {},
            runner=_repstatus_probe("incomplete"), expect_err=[], forbid=["RS-VENDOR"])
    for tag, status, kw, booked in (("package_data_absent", "NONRUNNABLE:PACKAGE-DATA-ABSENT", {}, "package-gated"),
                                    ("in_progress", "IN-PROGRESS", {}, "incomplete"),
                                    ("needs_original_software", "NOT-REPRODUCIBLE",
                                     dict(status_reason="NEEDS-ORIGINAL-SOFTWARE"), "incomplete")):
        add("reproduction_status_%s_card_validates" % tag, nr_ledger(status, **kw), F, {},
            expect_err=[], forbid=["S21 reproduction_status", "S20 reproduction_status"])
        add("reproduction_status_%s_card_contradicts" % tag, nr_ledger(status, **kw), F,
            {"reproduction_status": "complete"},
            expect_err=["S21 reproduction_status booked 'complete' but the chain derives '%s'" % booked])
    add("reproduction_status_section_token_refused", L(), F, {"reproduction_status": "body"},
        expect_err=["S21 reproduction_status booked 'body' but the chain derives 'complete'"])
    #      an empty domain (no appearance names any value) recomputes nothing: the chain derives incomplete,
    #      never complete, the card it renders validates (S23 warns of the orphan rows), and a card booking
    #      complete over the empty domain is an S21 error
    def empty_domain():
        led = _chain_settle(L())        # the print-side companions filled before the appearances go
        led["appearances"] = []
        return led
    add("reproduction_status_empty_domain_incomplete", empty_domain(), F, {}, runner=_repstatus_probe("incomplete"),
        expect_err=[], forbid=["RS-VENDOR"])
    add("reproduction_status_empty_domain_card_validates", empty_domain(), F, {},
        expect_err=[], forbid=["S21 reproduction_status", "S20 reproduction_status"])
    add("reproduction_status_empty_domain_complete_refused", empty_domain(), F, {"reproduction_status": "complete"},
        expect_err=["S21 reproduction_status booked 'complete' but the chain derives 'incomplete'"])
    def _repstatus_class_probe(want_cls):
        def run(cd, rep):
            led = json.load(open(os.path.join(cd, "ledger", "ledger.json"), encoding="utf-8"))
            v = next(x for x in led["values"] if x["value_id"] == "t3_c1_g")
            if gen.null_row_class(v)[0] != want_cls:
                rep.err("RS-VENDOR", "null_row_class derived %r, not %r" % (gen.null_row_class(v)[0], want_cls))
        return run
    for tag, status, kw, cls in (("package_data_absent", "NONRUNNABLE:PACKAGE-DATA-ABSENT", {}, "nonrunnable"),
                                 ("package_code_absent", "NONRUNNABLE:PACKAGE-CODE-ABSENT", {}, "nonrunnable"),
                                 ("software_unavailable", "NONRUNNABLE:SOFTWARE-UNAVAILABLE:toyengine", {}, "untested"),
                                 ("compute_too_high", "NONRUNNABLE:COMPUTE-TOO-HIGH", {}, "untested"),
                                 ("documented_restriction", "NONRUNNABLE:PACKAGE-DATA-ABSENT", dict(declares_runnable="no"), "blocked"),
                                 ("not_a_calculation", "NOT-REPRODUCIBLE", dict(status_reason="NOT-A-CALCULATION"), "blocked"),
                                 # an OUT-OF-SCOPE row the package does not declare not runnable is
                                 # open: the Summary counts it untested, as reproduction_status holds it open; under
                                 # declares_runnable no the declaration governs (blocked)
                                 ("out_of_scope", "NOT-REPRODUCIBLE", dict(status_reason="OUT-OF-SCOPE"), "untested"),
                                 ("out_of_scope_declared", "NOT-REPRODUCIBLE", dict(status_reason="OUT-OF-SCOPE", declares_runnable="no"), "blocked"),
                                 # a NEEDS-ORIGINAL-SOFTWARE row is a limit of this project: untested, as a
                                 # project-limit label is; under declares_runnable no the declaration governs
                                 ("needs_original_software", "NOT-REPRODUCIBLE", dict(status_reason="NEEDS-ORIGINAL-SOFTWARE"), "untested"),
                                 ("needs_original_software_declared", "NOT-REPRODUCIBLE",
                                  dict(status_reason="NEEDS-ORIGINAL-SOFTWARE", declares_runnable="no"), "blocked"),
                                 ("in_progress", "IN-PROGRESS", {}, "untested")):
        add("null_row_class_%s" % tag, nr_ledger(status, **kw), F, {}, runner=_repstatus_class_probe(cls),
            expect_err=[], forbid=["RS-VENDOR"])
    #      the chain function's repstatus_class reads a NOT-REPRODUCIBLE row by its status_reason under
    #      the declares_runnable gate: NO-PRODUCING-CODE is a package-undocumented exclusion on a row the
    #      package declares runnable (declares_runnable yes; the selftest pins the empty declaration, which
    #      the gate refuses on S16 and the reader takes as not `no`) and a package-documented exclusion
    #      where the row declares no; OUT-OF-SCOPE and NEEDS-ORIGINAL-SOFTWARE are open on a row the package
    #      declares runnable (the chain function names no exclusion class for them) and a package-documented
    #      exclusion where the row declares no
    def _repstatus_reason_probe(want_cls):
        def run(cd, rep):
            led = json.load(open(os.path.join(cd, "ledger", "ledger.json"), encoding="utf-8"))
            v = next(x for x in led["values"] if x["value_id"] == "t3_c1_g")
            if gen.repstatus_class(v) != want_cls:
                rep.err("RS-VENDOR", "repstatus_class derived %r, not %r" % (gen.repstatus_class(v), want_cls))
        return run
    for tag, kw, cls in (("no_producing_code", dict(status_reason="NO-PRODUCING-CODE"), "package-undocumented exclusion"),
                         ("out_of_scope_declared", dict(status_reason="OUT-OF-SCOPE", declares_runnable="no"),
                          "package-documented exclusion"),
                         ("no_producing_code_declared", dict(status_reason="NO-PRODUCING-CODE", declares_runnable="no"),
                          "package-documented exclusion"),
                         ("out_of_scope", dict(status_reason="OUT-OF-SCOPE"), "open: NOT-REPRODUCIBLE (OUT-OF-SCOPE)"),
                         ("needs_original_software", dict(status_reason="NEEDS-ORIGINAL-SOFTWARE"),
                          "open: NOT-REPRODUCIBLE (NEEDS-ORIGINAL-SOFTWARE)"),
                         ("needs_original_software_declared", dict(status_reason="NEEDS-ORIGINAL-SOFTWARE", declares_runnable="no"),
                          "package-documented exclusion")):
        add("repstatus_class_%s" % tag, nr_ledger("NOT-REPRODUCIBLE", **kw), F, {}, runner=_repstatus_reason_probe(cls),
            expect_err=[], forbid=["RS-VENDOR"])
    # 11b''. a claim in words under a DIFFERS status: `about minus nine` states a number in words
    # (the stated-number rule) and anchors the cell with its print verbatim; a qualitative claim
    # ("positive and significant") is a member of the 7.1 tally that anchors nothing (the cell
    # derives none with its companions blank; beside a later member that states a number, that
    # member anchors with its own cells); a print that states a number the reader does not parse
    # (`50 percent`) anchors with its print verbatim
    def words_ledger(published, reproduced=8.7654321):
        led = L()
        for v in led["values"]:
            if v["value_id"] == "t1_c2_b":
                v["reproduced"] = reproduced
                v["logged"] = repr(reproduced)
        for a in led["appearances"]:
            if a["value_id"] == "t1_c2_b":
                a["published"] = published
        return led
    add("number_words_anchor", words_ledger("about minus nine"), F,
        {"earliest_rundifference": "body", "earliest_rundifference_published_rounded": "about minus nine",
         "earliest_rundifference_published_inferential": "SE=3.21",
         "earliest_rundifference_alternative_full": "8.7654321"},
        expect_err=[], forbid=["C2", "S12", "S20", "S21", "S22"])
    def qualitative_ledger(extra_numeric=False):
        led = words_ledger("positive and significant")
        if extra_numeric:
            with_row(led, V("ta1_c1_r", "Table A1 col 1 rho", 0.276, "DIFFERS", log_checkable="no", logged=""),
                     {"appearance_id": "appendix_appendix_pA2_1", "value_id": "ta1_c1_r",
                      "doc": "appendix", "section": "appendix", "page": "A2", "seq": 1,
                      "element": "Table A1", "location": "ta1_r1_c1", "detail": "col 1", "published": "0.228",
                      "inferential": []})
        return led
    add("qualitative_member_not_anchor", qualitative_ledger(), F,
        {"earliest_rundifference": "none", "earliest_rundifference_published_rounded": "",
         "earliest_rundifference_published_inferential": "",
         "earliest_rundifference_alternative_full": ""},
        expect_err=[], forbid=["C2", "S12", "S20", "S21", "S22"])
    add("qualitative_then_number_anchor", qualitative_ledger(True), F,
        {"earliest_rundifference": "appendix", "earliest_rundifference_published_rounded": "0.228",
         "earliest_rundifference_published_inferential": "",
         "earliest_rundifference_alternative_full": "0.276"},
        expect_err=[], forbid=["C2", "S12", "S20", "S21", "S22"])
    add("percent_words_anchor", words_ledger("50 percent", 0.42), F,
        {"earliest_rundifference": "body", "earliest_rundifference_published_rounded": "50 percent",
         "earliest_rundifference_published_inferential": "SE=3.21",
         "earliest_rundifference_alternative_full": "0.42"},
        expect_err=[], forbid=["C2", "S12", "S20", "S21", "S22"])
    # a NONRUNNABLE value whose only appearance is a caption anchors nothing (none, C1
    # consistent); the same beside a number in the body anchors there, never on the caption
    def caption_ledger(numeric_too):
        led = L()
        led["values"].append(V("f1_panel", "Figure 1 panel A", None, "NONRUNNABLE:PACKAGE-DATA-ABSENT"))
        led["appearances"].insert(0, {"appearance_id": "article_introduction_p2_1", "value_id": "f1_panel",
                                      "doc": "article", "section": "introduction", "page": "2", "seq": 1,
                                      "element": "Figure 1", "location": "f1_1", "detail": "Figure 1",
                                      "published": "Panel A of the toy figure", "inferential": []})
        if numeric_too:
            led["appearances"].append({"appearance_id": "article_body_p14_1", "value_id": "f1_panel",
                                       "doc": "article", "section": "body", "page": "14", "seq": 1,
                                       "element": "Table 3", "location": "t3_r1_c1", "detail": "col 1", "published": "0.9",
                                       "inferential": []})
        return led
    add("caption_anchor_refused", caption_ledger(False), F, {"earliest_nonrunnable": "none"},
        expect_err=[], forbid=["C1", "S20", "S21", "S22", "S24"])
    add("caption_then_number_anchor", caption_ledger(True), F, {"earliest_nonrunnable": "body"},
        expect_err=[], forbid=["C1", "S20", "S21", "S22", "S24"])
    def caption_words_ledger():
        led = caption_ledger(False)
        for a in led["appearances"]:
            if a["value_id"] == "f1_panel":
                a["published"] = "Ninety-five percent confidence bands shown with dashed lines."
        return led
    add("caption_number_word_not_anchor", caption_words_ledger(), F, {"earliest_nonrunnable": "none"},
        expect_err=[], forbid=["C1", "S20", "S21", "S22", "S24"])
    add("incidental_count_sentence_not_anchor",
        words_ledger("rejection of the toy null hypothesis in all 5 cases", 0.42), F,
        {"earliest_rundifference": "none", "earliest_rundifference_published_rounded": "",
         "earliest_rundifference_published_inferential": "",
         "earliest_rundifference_alternative_full": ""},
        expect_err=[], forbid=["C2", "S12", "S20", "S21", "S22"])
    add("pair_print_anchor", words_ledger("(0.12, 0.34)", 0.42), F,
        {"earliest_rundifference": "body", "earliest_rundifference_published_rounded": "(0.12, 0.34)",
         "earliest_rundifference_published_inferential": "SE=3.21",
         "earliest_rundifference_alternative_full": "0.42"},
        expect_err=[], forbid=["C2", "S12", "S20", "S21", "S22"])
    # a year-range tail (S24): an appearance whose published is the tail of a year range printed
    # in its own detail ("-90" beside "1980-90") is a LEDGER defect -- the validator names it (a
    # warning while S24_YEAR_TAIL_WARN_ONLY stands) and the chain function keeps its reading
    def year_tail_ledger(published, detail):
        led = L()
        led["values"].append(V("t2_c1_y", "Table 2 col 1 year coefficient", -0.146, "DIFFERS", log_checkable="no", logged=""))
        led["appearances"].insert(0, {
            "appearance_id": "article_abstract_p1_1", "value_id": "t2_c1_y", "doc": "article",
            "section": "abstract", "page": "1", "seq": 1, "element": "text", "location": "txt_p1_l1_n1",
            "detail": detail, "published": published, "inferential": []})
        return led
    add("year_tail_s24_warns", year_tail_ledger("-90", "the toy coefficient for 1980-90"),
        F, {"earliest_rundifference": "abstract", "earliest_rundifference_published_rounded": "-90",
            "earliest_rundifference_published_inferential": "",
            "earliest_rundifference_alternative_full": "-0.146"},
        expect_err=[],
        expect_warn=["S24 1 appearance is the tail of a year range printed in its own detail: "
                     "'article_abstract_p1_1'"],
        forbid=["C2", "S12", "S20", "S21", "S22"])
    add("year_tail_endash_s24_warns", year_tail_ledger("–90", "the toy coefficient for 1980–90"),
        F, {"earliest_rundifference": "abstract", "earliest_rundifference_published_rounded": "–90",
            "earliest_rundifference_published_inferential": "",
            "earliest_rundifference_alternative_full": "-0.146"},
        expect_err=[], expect_warn=["S24 1 appearance is the tail of a year range"],
        forbid=["C2", "S12", "S20", "S21", "S22"])
    # 11c. an approx: dropobs row that out-changes every refit: row: C3 keeps it
    # out of the selection (WORKFLOW 5b step 3), the chain function counts it;
    # the S21 line names the row and the rule (a conflict of readings, not a booking error)
    led = L()
    led["alternatives"].append({"alternative_id": "dropobs_t1_c1_b_approx",
                                "value_id": "t1_c1_b", "exercise": "dropobs",
                                "variant": "approx: linear influence approximation, obs 44",
                                "value": 1.8, "seconds": None, "baseline_seconds": None,
                                "machine": None, "runs": None, "statistic": None})
    add("c3_approx_named", led, F,
        {"largest_dropobs_change": "0.02065613608748481",
         "largest_dropobs_alternative_full": "1.26"},
        expect_err=["S21 largest_dropobs_change booked '0.02065613608748481' but the chain "
                    "derives '0.458",
                    "S21 largest_dropobs_alternative_full booked '1.26' but the chain derives "
                    "'1.8' (ledger: alternatives.value of dropobs_t1_c1_b_approx); the "
                    "maximising row dropobs_t1_c1_b_approx is an approx: row, which the chain "
                    "function counts (the ledger has no prefix field) and WORKFLOW 5b step 3 "
                    "keeps out of the selection (C3 reads the refit: rows alone)"],
        forbid=["C3 "])
    # 11d. the status is the record on the toy's own value: t1_c1_b (1.2345) printed 1.24 on the
    # half-unit leg does not hold -- S12 refuses the REPRODUCED cell, and the chain (which reads the
    # status, never a second comparison) keeps the row out of the run-difference class, so the card
    # it renders draws no C2 / S21 line; the same row booked DIFFERS is a member at body with its
    # companions; an exact decimal tie (0.1175 printed .118) is within half a unit (REPRODUCED,
    # none derives); a truncation match (1.2399 printed 1.23) holds on the printed-truncation leg
    # and fails on the half-unit leg
    def toy_ledger(status, reproduced=None, published=None, **kw):
        led = L()
        for v in led["values"]:
            if v["value_id"] == "t1_c1_b":
                v["status"] = status
                if status == "DIFFERS":
                    v.update(comparison_leg="", comparison_class="", vs_print_reason="BUG")
                if reproduced is not None:
                    v["reproduced"] = reproduced
                    v["logged"] = repr(reproduced)
                v.update(kw)
            if v["value_id"] == "t1_c2_b":
                v.update(status="REPRODUCED", vs_print_reason="", comparison_leg="half-unit", comparison_class="plain")
        if reproduced is not None:
            for al in led["alternatives"]:
                if al["alternative_id"] == "reimpl_t1_c1_b":
                    al["value"] = reproduced      # S13: the reimplementation agrees with the row
        for a in led["appearances"]:
            if a["value_id"] == "t1_c1_b":
                a["published"] = published if published is not None else "1.24"
            if a["value_id"] == "t1_c2_b":
                a["published"] = "8.77"        # agrees: no second member
        return led
    blank = {"earliest_rundifference_published_rounded": "",
             "earliest_rundifference_published_inferential": "",
             "earliest_rundifference_alternative_full": ""}
    ov = dict(blank, earliest_rundifference="none")
    add("toy_leg_fails_s12", toy_ledger("REPRODUCED"), F, ov,
        expect_err=["S12 value 't1_c1_b' reads REPRODUCED on the half-unit leg, which does not hold against the print '1.24'"],
        forbid=["C2", "S21 earliest_rundifference", "S20 earliest_rundifference"])
    add("toy_differs_member", toy_ledger("DIFFERS"), F,
        {"earliest_rundifference": "body", "earliest_rundifference_published_rounded": "1.24",
         "earliest_rundifference_published_inferential": "SE=(0.456)",
         "earliest_rundifference_alternative_full": "1.2345"},
        expect_err=[], forbid=["C2", "S12", "S20 earliest", "S21 earliest", "S20 largest", "S21 largest", "S21 dropobs_eligible"])
    add("toy_halfup_tie_within_half_unit", toy_ledger("REPRODUCED", reproduced=0.1175, published=".118"), F, ov,
        expect_err=[], forbid=["C2", "S12", "S21", "S22"])
    add("toy_tolerance_boundary_within_half_unit", toy_ledger("REPRODUCED", reproduced=0.435, published=".44", tolerance=0.005), F, ov,
        expect_err=[], forbid=["C2", "S12", "S21", "S22"])
    add("toy_truncation_half_unit_fails", toy_ledger("REPRODUCED", reproduced=1.2399, published="1.23"), F, ov,
        expect_err=["S12 value 't1_c1_b' reads REPRODUCED on the half-unit leg, which does not hold against the print '1.23'"],
        forbid=["C2", "S21 earliest"])
    add("toy_truncation_leg_holds", toy_ledger("REPRODUCED", reproduced=1.2399, published="1.23", **TRUNC), F, ov,
        expect_err=[], forbid=["C2", "S12", "S21"])
    # a DIFFERS cell whose port value truncates to the print meets the printed-truncation leg and is
    # refused by S12 (the README's DIFFERS cell meets no leg); the card still derives from the status
    # alone (one oracle), so no C2 / S20 / S21 line beside
    add("toy_truncation_claim_differs_refused", toy_ledger("DIFFERS", reproduced=1.2399, published="1.23"), F,
        {"earliest_rundifference": "body", "earliest_rundifference_published_rounded": "1.23",
         "earliest_rundifference_published_inferential": "SE=(0.456)",
         "earliest_rundifference_alternative_full": "1.2399"},
        expect_err=["S12 value 't1_c1_b' reads DIFFERS (BUG) against the print '1.23' but the port value 1.2399 truncated at 2 decimal(s) equals the print 1.23: the printed-truncation leg holds and the cell is REPRODUCED on it, never DIFFERS"],
        forbid=["C2", "S20 earliest", "S21 earliest", "S21 dropobs_eligible"])
    # 12. --chain-only with no card / no case folder / a card without rows: an
    # error each, never a VALID with nothing checked
    add("chain_only_nocard", L(), F, {}, runner=chain_only,
        after=lambda cd: os.remove(os.path.join(cd, "card", "database.md")),
        expect_err=["S20 card/database.md missing: S20-S22 have nothing to check"])
    add("chain_only_norows", L(), F, {}, runner=chain_only,
        after=lambda cd: open(os.path.join(cd, "card", "database.md"), "w").close(),
        expect_err=["S20 card/database.md carries no `| field | value |` rows"],
        forbid=["C0 "])
    # 12b. the full validator on a card with no field rows: C1-C8 and S20-S22
    # have nothing to read, and the verdict says so (a qualified VALID, as for
    # a missing card) -- never a plain VALID with the card checks skipped
    add("validate_norows", L(), F, {}, runner=validate,
        after=lambda cd: open(os.path.join(cd, "card", "database.md"), "w").close(),
        expect_err=[], expect_warn=["C0 card/database.md carries no `| field | value |` row"])

    def label_check(cd, rep):
        validate(cd, rep)
        label = verdict_label(rep)
        if "carries no field row" not in label:
            rep.err("S0", "verdict label %r does not name the row-less card" % label)
    cases.append(("validate_norows_label", cases[-1][1], [], (), (), label_check))
    # 12c. an empty ledger (all three tables empty; the card rendered from the toy
    # ledger removed): every schema check passes trivially, so the report says what
    # that VALID means -- the S1 warning names the empty tables and the verdict line
    # is qualified (no value checked, no runtime measured), never a bare VALID

    def empty_ledger(cd):
        with open(os.path.join(cd, "ledger", "ledger.json"), "w", encoding="utf-8") as f:
            json.dump({"notice": DEFAULT_NOTICE, "values": [], "appearances": [], "alternatives": []}, f)
        os.remove(os.path.join(cd, "card", "database.md"))

    def empty_label_check(cd, rep):
        validate(cd, rep)
        label = verdict_label(rep)
        if label != "VALID (empty ledger: valid by schema, no value checked and no runtime measured)":
            rep.err("S0", "verdict label %r is not the qualified empty-ledger verdict" % label)
    add("empty_ledger_qualified_valid", L(), F, {}, runner=empty_label_check, after=empty_ledger,
        expect_err=[],
        expect_warn=["S1 the ledger is empty (no values, appearances or alternatives rows): valid by schema, "
                     "but it records no value checked and no runtime measured"])
    # 14. an oracle that ships beside the validator but cannot load (a copy of
    # this validator beside a gen_database_md.py with a syntax error, run as a
    # subprocess): the S20 line names the cause, never "not found"

    def broken_oracle(cd, rep):
        import shutil
        import subprocess
        here = os.path.dirname(os.path.abspath(__file__))
        alt = os.path.join(root, "broken_oracle_validator")
        os.makedirs(alt, exist_ok=True)
        shutil.copy(os.path.join(here, "ledger_validate.py"), alt)
        with open(os.path.join(here, "gen_database_md.py"), encoding="utf-8") as f, \
                open(os.path.join(alt, "gen_database_md.py"), "w", encoding="utf-8") as g:
            g.write(f.read() + "\ndef (broken\n")
        p = subprocess.run([sys.executable, os.path.join(alt, "ledger_validate.py"),
                            "--json", cd], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True)
        try:
            out = json.loads(p.stdout)
        except ValueError:
            rep.err("S0", "the copied validator printed no --json report: %s" % p.stderr[-300:])
            return
        r = out.get(os.path.basename(cd), {})
        rep.errors.extend(r.get("errors", []))
        rep.warnings.extend(r.get("warnings", []))
        rep.info.extend(r.get("info", []))
    add("broken_oracle", L(), F, {}, runner=broken_oracle,
        expect_err=["S20 chain function gen_database_md.py: beside this validator: could "
                    "not be loaded (SyntaxError: "],
        forbid=["S20 chain function gen_database_md.py not found"])
    # 14b. an oracle that loads but lacks the readers this validator calls (a
    #      gen_database_md.py of another version at the documented location): refused by name on the S20 line,
    #      never an AttributeError mid-check (the copied validator must still print its report)

    def lacking_oracle(cd, rep):
        import shutil
        import subprocess
        here = os.path.dirname(os.path.abspath(__file__))
        alt = os.path.join(root, "lacking_oracle_validator")
        os.makedirs(alt, exist_ok=True)
        shutil.copy(os.path.join(here, "ledger_validate.py"), alt)
        with open(os.path.join(here, "gen_database_md.py"), encoding="utf-8") as f, \
                open(os.path.join(alt, "gen_database_md.py"), "w", encoding="utf-8") as g:
            g.write(f.read() + "\ndel statements_of_record, record_of_statements, statement_agrees\n")
        p = subprocess.run([sys.executable, os.path.join(alt, "ledger_validate.py"),
                            "--json", cd], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True)
        try:
            out = json.loads(p.stdout)
        except ValueError:
            rep.err("S0", "the copied validator printed no --json report: %s" % p.stderr[-300:])
            return
        r = out.get(os.path.basename(cd), {})
        rep.errors.extend(r.get("errors", []))
        rep.warnings.extend(r.get("warnings", []))
        rep.info.extend(r.get("info", []))
    add("lacking_oracle", L(), F, {}, runner=lacking_oracle,
        expect_err=["S20 chain function gen_database_md.py: beside this validator: loads, but lacks "
                    "statements_of_record, record_of_statements, statement_agrees"],
        forbid=["S20 chain function gen_database_md.py not found", "S0 the copied validator printed no --json report"])
    # 14b'. an oracle that loads but lacks the exercise-base predicate (a
    #      gen_database_md.py of another version at the documented location): refused by name on the S20 line --
    #      never read through the "reproduced is not null" fallback, which is the no-oracle
    #      reading and not that oracle's

    def lacking_predicate(cd, rep):
        import shutil
        import subprocess
        here = os.path.dirname(os.path.abspath(__file__))
        alt = os.path.join(root, "lacking_predicate_validator")
        os.makedirs(alt, exist_ok=True)
        shutil.copy(os.path.join(here, "ledger_validate.py"), alt)
        with open(os.path.join(here, "gen_database_md.py"), encoding="utf-8") as f, \
                open(os.path.join(alt, "gen_database_md.py"), "w", encoding="utf-8") as g:
            g.write(f.read() + "\ndel reproducing_base\n")
        p = subprocess.run([sys.executable, os.path.join(alt, "ledger_validate.py"),
                            "--json", cd], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True)
        try:
            out = json.loads(p.stdout)
        except ValueError:
            rep.err("S0", "the copied validator printed no --json report: %s" % p.stderr[-300:])
            return
        r = out.get(os.path.basename(cd), {})
        rep.errors.extend(r.get("errors", []))
        rep.warnings.extend(r.get("warnings", []))
        rep.info.extend(r.get("info", []))
    add("lacking_predicate", L(), F, {}, runner=lacking_predicate,
        expect_err=["S20 chain function gen_database_md.py: beside this validator: loads, but lacks reproducing_base"],
        forbid=["S20 chain function gen_database_md.py not found", "S0 the copied validator printed no --json report"])
    # 14c. a prose right-hand side ("the printed string of that appearance") states no value of a
    #      printed-string field: neither a record nor a contradiction of the ledger's string
    add("prose_derivation_not_a_value", L(),
        F + "- `largest_dropobs_published_rounded` = the printed string of that appearance\n",
        {}, expect_err=[], forbid=["S21 largest_dropobs_published_rounded"])
    # 15. a case folder with no card/findings.md: the cells are checked against the ledger's
    # derivation alone, with no line about the file
    add("card_without_findings", L(), F, {}, runner=validate,
        after=lambda cd: os.remove(os.path.join(cd, "card", "findings.md")),
        expect_err=[], forbid=["S20 extension_found", "S20 declares_runnable", "S21", "findings.md"])
    # 16. C8 the extension pairing (WORKFLOW.md 7.2 rows `extension_found` / `extension_type`: the type is
    #     scoped to found=yes and takes one of uncertainty / sensitivity / substantive): found=yes with the type
    #     blank is an incomplete registration (an error); found=yes with a stated type passes; a
    #     type beside found=no is out of scope (an error); a type outside the three natures is an
    #     error; both cells blank decide nothing (C8 does not fire; whether a blank `extension_found`
    #     cell is legal is not this check's question); both cells are read case-folded, as
    #     `_chain_equal` and the chain function's `clean_statement` read them (`Yes` / `Sensitivity`
    #     on the card pass); the validator's twin of the enum equals the chain function's and
    #     asserts the folded comparison
    F_ext = F.replace("- **extension_found**: no",
                      "- **extension_found**: yes \u2014 the toy registers an extension of the Table 1 coefficient")
    ext_untyped = ext_ledger(("extension_t1_c1_b", "t1_c1_b", "a CI on the Table 1 coefficient"))
    ext_typed = ext_ledger(("extension_t1_c1_b", "t1_c1_b", "extension_type:sensitivity"))
    add("c8_found_yes_type_blank", ext_untyped, F_ext, {},
        expect_err=["C8 extension_found=yes with extension_type blank"])
    add("c8_found_yes_typed", ext_typed,
        F_ext + "- **extension_type**: sensitivity \u2014 the toy adds a sensitivity analysis the article does not report\n",
        {}, expect_err=[], forbid=["C8"])
    add("c8_type_beside_found_no", L(),
        F + "- **extension_type**: uncertainty \u2014 stated beside extension_found no\n", {"extension_type": "uncertainty"},
        expect_err=["C8 extension_type=uncertainty booked while extension_found=no"])
    add("c8_type_outside_enum", ext_typed, F_ext, {"extension_type": "other"},
        expect_err=["C8 extension_type=other is outside the WORKFLOW.md 7.2 enum"])
    add("c8_both_blank", L(), F.replace("- **extension_found**: no\n", ""), {"extension_found": ""},
        expect_err=[], forbid=["C8"])
    add("c8_type_case_folded", ext_typed,
        F_ext + "- **extension_type**: sensitivity \u2014 the toy adds a sensitivity analysis the article does not report\n",
        {"extension_found": "Yes", "extension_type": "Sensitivity"}, expect_err=[], forbid=["C8"])
    def c8_enum_twin(cd, rep):
        """The validator's EXTENSION_TYPES equals the chain function's ENUMS[extension_type], and C8
        compares case-folded as the chain function's clean_statement does: every casing of a member
        beside every casing of `yes` passes, a casing of a non-member is still refused."""
        twin = tuple(getattr(sys.modules[__name__], "EXTENSION_TYPES", ()))
        if twin != tuple(gen.ENUMS["extension_type"]):
            rep.err("C8", "the validator's EXTENSION_TYPES twin %r differs from the chain function's "
                           "ENUMS[extension_type] %r" % (twin, gen.ENUMS["extension_type"]))
            return
        for tok in gen.ENUMS["extension_type"]:
            for etype in (tok, tok.upper(), tok.capitalize()):
                for found in ("yes", "Yes", "YES"):
                    sub = Report()
                    c_extension_pairing(sub, {"extension_found": found, "extension_type": etype}, "C8")
                    if sub.errors or gen.clean_statement("extension_type", etype) != tok:
                        rep.err("C8", "extension_found=%s / extension_type=%s is not read case-folded: %s"
                                % (found, etype, "; ".join(sub.errors[:1])
                                   or "the chain function reads %r" % gen.clean_statement("extension_type", etype)))
                        return
        sub = Report()
        c_extension_pairing(sub, {"extension_found": "yes", "extension_type": "Other"}, "C8")
        if not any(e.startswith("C8 extension_type=Other is outside") for e in sub.errors):
            rep.err("C8", "extension_type=Other beside extension_found=yes passed the folded enum test: %s"
                    % (sub.errors[:1] or "no error"))
    cases.append(("c8_enum_twin", cases[-1][1], [], (), (), c8_enum_twin))
    cases.append(("chain_only_nocase", os.path.join(root, "absent_case"),
                  ["S0 case folder not found"], (), (), chain_only))
    # 13. --chain-only with a ledger that cannot be read: warned, never swallowed
    # (the ledger-derived cells then fail S20 as having no basis)

    def clobber(text):
        def f(cd):
            with open(os.path.join(cd, "ledger", "ledger.json"), "w") as fh:
                fh.write(text)
        return f
    add("chain_only_badledger", L(), F, {}, runner=chain_only, after=clobber("{not json\n"),
        expect_err=["S20 earliest_rundifference='body' has no basis: the ledger derives nothing"],
        expect_warn=["S20 ledger/ledger.json unparsable (JSONDecodeError"])
    add("chain_only_listledger", L(), F, {}, runner=chain_only, after=clobber("[1, 2]\n"),
        expect_err=["S20 earliest_rundifference='body' has no basis: the ledger derives nothing"],
        expect_warn=["S20 ledger/ledger.json is not the three-table shape of the README"])
    add("chain_only_noledger", L(), F, {}, runner=chain_only,
        after=lambda cd: os.remove(os.path.join(cd, "ledger", "ledger.json")),
        expect_err=["S20 earliest_rundifference='body' has no basis: the ledger derives nothing"],
        expect_warn=["S20 ledger/ledger.json missing"])

    # 16. the token guard (the chain function's clean_statement on an ENUMS field): a marked
    #     statement whose value continues in prose ("no adjudication -- ...") states no token.
    #     A booked `no` then rests on nothing the statement says (with per-value flags of yes:
    #     the flags-disagree warning, never the "findings.md states no" one); a booked `yes`
    #     rests on the flags (a note, never an S21 contradiction of a false `no`); the chain's
    #     own rendering is blank; a token followed by a bracketed remark still states it
    F_prose = F.replace("- **declares_runnable**: yes — the package README declares the data sufficient",
                        "- **declares_runnable**: no adjudication -- no such receipt is installed in this folder")
    add("token_guard_prose_no_booked", L(), F_prose, {"declares_runnable": "no"},
        expect_err=["S21 declares_runnable booked 'no' but the chain derives 'yes' (ledger: 3 of 3 values row(s) carry "
                    "declares_runnable yes"],
        forbid=["S21 declares_runnable: findings.md L2 states no", "S20 declares_runnable"])
    add("token_guard_prose_yes_on_flags", L(), F_prose, {"declares_runnable": "yes"}, expect_err=[],
        forbid=["S21 declares_runnable"])
    add("token_guard_prose_chain_blank", L(), F_prose, {}, expect_err=[],
        forbid=["S20 declares_runnable", "S21 declares_runnable"])

    def flags_no():
        led = L()
        for v in led["values"]:
            v["declares_runnable"] = "no"
        return led
    add("token_guard_remark_states_no", flags_no(),
        F.replace("- **declares_runnable**: yes — the package README declares the data sufficient",
                  "- **declares_runnable**: no (the documentation declares the data insufficient)"),
        {}, expect_err=[], forbid=["S20 declares_runnable", "S21 declares_runnable"])

    # 16. the printed-truncation leg against the half-unit leg on a five-decimal print: 0.947377931
    #     printed 0.94737 holds under truncation (REPRODUCED, none derives) and fails the half-unit leg;
    #     a value beyond the half-unit, truncation and relative legs (0.948377931, 0.11 percent off) booked
    #     DIFFERS is a member with the abstract cells derived; 0.947377931 booked DIFFERS meets the
    #     relative-0.1pct leg and is refused (S12)
    add("truncation_five_decimals_leg_holds", marked_print_ledger("0.94737", 0.947377931, "REPRODUCED", **TRUNC),
        F, none_cells, expect_err=[], forbid=["S21 earliest_rundifference", "C2", "S12"])
    add("truncation_five_decimals_half_unit_fails", marked_print_ledger("0.94737", 0.947377931, "REPRODUCED"),
        F, none_cells, expect_err=["S12 value 't2_c1_s' reads REPRODUCED on the half-unit leg, which does not hold"],
        forbid=["S21 earliest_rundifference", "C2"])
    add("truncation_five_decimals_differs_member", marked_print_ledger("0.94737", 0.948377931, "DIFFERS"), F,
        member_cells("0.94737", 0.948377931), expect_err=[], forbid=["S21 earliest_rundifference", "S20 earliest_rundifference", "C2", "S12"])
    add("truncation_five_decimals_differs_within_relative_refused", marked_print_ledger("0.94737", 0.947377931, "DIFFERS"), F,
        member_cells("0.94737", 0.947377931),
        expect_err=["S12 value 't2_c1_s' reads DIFFERS (BUG) against the print '0.94737' but the port value 0.947377931 is within "
                    "0.1 percent of the print 0.94737 on the same sign: the relative-0.1pct leg holds"])
    add("truncation_five_decimals_none_booked", marked_print_ledger("0.94737", 0.948377931, "DIFFERS"), F, none_cells,
        expect_err=["S21 earliest_rundifference booked 'none'"])
    # 17. a token outside the layout is refused by name in a vocabulary cell (S17, beside S16's refusal by
    #     field; S2 for a field outside the values table), and the marker form is warned at the head of a
    #     free-text cell: a word the layout does not list, a status in lower case or in the marker form, a
    #     label the layout does not list, a software label with no name, two tokens in one cell, each in
    #     `status`, a reason field, a label field, the leg and the class; a token of the layout standing in
    #     another field's cell is S16's refusal alone
    for tag, mutate, expect, forbid in (
            ("status_unlisted", lambda v: v.__setitem__("status", "UNLISTED"),
             ["S17 value 't1_c1_b' field status carries 'UNLISTED': not a token of the ledger layout",
              "S16 value 't1_c1_b' status 'UNLISTED' is not a status of the README"], ()),
            ("status_lower_case", lambda v: v.__setitem__("status", "reproduced"),
             ["S17 value 't1_c1_b' field status carries 'reproduced': not a token of the ledger layout"], ()),
            ("status_marker_form", lambda v: v.__setitem__("status", "DIFFERS: envelope"),
             ["S17 value 't1_c1_b' field status carries 'DIFFERS: envelope': not a token of the ledger layout"], ()),
            ("status_label_unlisted", lambda v: v.__setitem__("status", "NONRUNNABLE:UNLISTED-LABEL"),
             ["S17 value 't1_c1_b' field status carries 'NONRUNNABLE:UNLISTED-LABEL': not a token of the ledger "
              "layout"], ()),
            ("status_software_unnamed", lambda v: v.__setitem__("status", "NONRUNNABLE:SOFTWARE-UNAVAILABLE:"),
             ["S17 value 't1_c1_b' field status carries 'NONRUNNABLE:SOFTWARE-UNAVAILABLE:': not a token of the "
              "ledger layout"], ()),
            ("runnability_unlisted", lambda v: v.__setitem__("original_runnability", "unlisted-label"),
             ["S17 value 't1_c1_b' field original_runnability carries 'unlisted-label': not a token of the ledger layout",
              "S16 value 't1_c1_b' original_runnability 'unlisted-label' is not a runnability label"], ()),
            ("reason_unlisted", lambda v: v.update(status="DIFFERS", comparison_leg="", comparison_class="",
                                                   vs_print_reason="UNLISTED-REASON"),
             ["S17 value 't1_c1_b' field vs_print_reason carries 'UNLISTED-REASON': not a token of the ledger layout",
              "S16 value 't1_c1_b' vs_print_reason 'UNLISTED-REASON'"], ()),
            ("reason_two_tokens", lambda v: v.update(status="DIFFERS", comparison_leg="", comparison_class="",
                                                     vs_print_reason="MC-ERROR ALGORITHM"),
             ["S17 value 't1_c1_b' field vs_print_reason carries 'MC-ERROR ALGORITHM': not a token of the ledger layout",
              "S16 value 't1_c1_b' vs_print_reason 'MC-ERROR ALGORITHM'"], ()),
            ("token_of_another_field", lambda v: v.__setitem__("status", "ROUNDING"),
             ["S16 value 't1_c1_b' status 'ROUNDING' is not a status of the README"], ("S17",)),
            ("leg_marker_form", lambda v: v.__setitem__("comparison_leg", "half-unit: within"),
             ["S17 value 't1_c1_b' field comparison_leg carries 'half-unit: within': not a token of the ledger "
              "layout"], ()),
            ("class_unlisted", lambda v: v.__setitem__("comparison_class", "unlisted-class"),
             ["S17 value 't1_c1_b' field comparison_class carries 'unlisted-class': not a token of the ledger layout"], ()),
            ("field_note", lambda v: v.__setitem__("note", "DIFFERS: the port's value"),
             ["S2 1 values row carries the unknown field note"], ()),
            ("field_unlisted", lambda v: v.__setitem__("unlisted_field", "yes"),
             ["S2 1 values row carries the unknown field unlisted_field"], ())):
        led = L()
        mutate(led["values"][0])
        add("layout_" + tag, led, F, {}, expect_err=expect, forbid=forbid)
    #     in a FREE-TEXT field the words are the article's own and pass, the layout's own words among them;
    #     the marker form opening the text ("DIFFERS: ...", a status written as text) is warned once per
    #     ledger, never an error
    led = L()
    led["alternatives"][0]["variant"] = "DIFFERS: the envelope; refit: drop obs 206"
    add("layout_marker_opens_variant_warns", led, F, {}, expect_err=[],
        expect_warn=["S17 1 free-text cell opens with the marker form of a layout token (a status written as text"],
        forbid=["S17 alternative"])
    led = L()
    led["values"][0]["label"] = "PRINTCONV: the port's number was a reconstruction"
    led["values"][0]["logged"] = "NONRUNNABLE: 1.2345"
    add("layout_marker_opens_label_warns", led, F, {}, expect_err=[],
        expect_warn=["S17 2 free-text cells open with the marker form of a layout token"], forbid=["S17 value"])
    led = L()
    led["values"][0]["label"] = "Table 1 col 1 beta, the BUG WINDOW coefficient on TYPO contracts, ROUNDING households"
    led["alternatives"][0]["variant"] = "refit: drop obs 206; the DIFFERS envelope"
    add("layout_words_as_content_pass", led, F, {}, expect_err=[], forbid=["S17"])
    # 18. the field set of the README (S2) in the released form of the Database ledgers: a row carries
    #     the fields it fills -- an omitted field reads as empty, a null string cell is empty, a numeric
    #     string is read as the number, the non-released `machine` may be absent, only value_id and
    #     status are required (no error); an unknown field is refused by name (an error); a row whose
    #     fields stand in an order other than the README's table's (the order the writer writes) is
    #     warned once per ledger and table (a warning, no error)
    led = L()
    for k in ("engine_value_source", "engine", "original_runnability", "original_script"):
        del led["values"][0][k]
    led["values"][0]["status_reason"] = None
    for al in led["alternatives"]:
        al.pop("machine", None)
    add("s2_released_form_omitted_fields", led, F, {}, expect_err=[], forbid=["S2", "S3", "S14", "S16"])
    led = L()
    led["values"][0]["seed"] = 7
    add("s2_unknown_field", led, F, {}, expect_err=["S2 1 values row carries the unknown field seed"])
    led = L()
    row = led["values"][0]
    led["values"][0] = dict(reversed(list(row.items())))
    add("s2_order_other_than_readme_warns", led, F, {}, expect_err=[],
        expect_warn=["S2 1 values row carries its fields in an order other than the README's table's (the order the writer "
                     "writes): 't1_c1_b'"])
    led = L()
    led["appearances"][0] = dict(reversed(list(led["appearances"][0].items())))
    led["alternatives"][0] = dict(reversed(list(led["alternatives"][0].items())))
    led["alternatives"][1] = dict(reversed(list(led["alternatives"][1].items())))
    add("s2_order_other_than_readme_warns_once_per_table", led, F, {}, expect_err=[],
        expect_warn=["S2 1 appearances row carries its fields in an order other than the README's table's (the order the writer "
                     "writes): 'article_body_p12_1'",
                     "S2 2 alternatives rows carry their fields in an order other than the README's table's (the order the writer "
                     "writes): 'dropobs_t1_c1_b_rank1', 'dropobs_t1_c1_b_rank2'"])
    led = L()
    led["alternatives"][0]["engine_run_id"] = "x"
    add("s2_alternatives_unknown_key_names_own_keys_apart", led, F, {},
        expect_err=["S2 alternatives[0] fields: missing [], unknown ['engine_run_id'] (the README's alternatives table: alternative_id, "
                    "value_id, exercise, variant, value, seconds, baseline_seconds, runs, statistic, "
                    "note; and this workflow's own keys beyond the README's table: machine, published, change, direction)"])
    led = L()
    del led["values"][0]["status"]
    add("s2_status_required", led, F, {}, expect_err=["S2 values[0] (t1_c1_b) lacks status"])
    led = L()
    led["values"][0]["engine_run_id"] = "run_1"
    led["values"][1]["engine_run_id"] = "run_1"
    add("s2_engine_run_id_refused", led, F, {},
        expect_err=["S2 2 values rows carry the unknown field engine_run_id: not in the README's values table (27 fields); refused by name"])
    # the top-level `notice` (the README's Ledger layout: written on every ledger): absent, an S2 error; not a
    # string, an S2 error; any text, admitted with no warning (the fixture builder writes the writer's default,
    # the empty string, on every fixture here)
    add("s2_notice_missing", L(), F, {}, after=lambda cd: _drop_top_level(cd, "notice"),
        expect_err=["S2 top-level `notice` missing: the README's Ledger layout writes the fixed licence text on every ledger"],
        forbid=["S1"])
    add("s2_notice_not_a_string", L(), F, {}, after=lambda cd: _set_top_level(cd, "notice", ["x"]),
        expect_err=["S2 top-level `notice` is not a string"], forbid=["S1"])
    add("s2_notice_other_text_admitted", L(), F, {}, after=lambda cd: _set_top_level(cd, "notice", "another text"),
        expect_err=[], forbid=["S1", "S2"])
    # `engine_release` (the README's values table, between `engine` and `engine_value`): `<software> <version>`
    # beside `engine`, admitted; a release with no `engine`, or not of the form, refused by name (S16); an
    # omitted field reads as empty (the released form)
    led = L()
    led["values"][0].update(engine="Stata 17", engine_release="Stata 17.0", engine_value=led["values"][0]["reproduced"],
                            engine_value_source="engine-run")
    add("s16_engine_release_admitted", led, F, {}, expect_err=[], forbid=["S2", "S3", "S16"])
    led = L()
    led["values"][0].update(engine_release="Stata 17.0")
    add("s16_engine_release_without_engine", led, F, {},
        expect_err=["S16 value 't1_c1_b' engine_release 'Stata 17.0' with no `engine`"])
    led = L()
    led["values"][0].update(engine="Stata 17", engine_release="Stata", engine_value=led["values"][0]["reproduced"],
                            engine_value_source="engine-run")
    add("s16_engine_release_form", led, F, {},
        expect_err=["S16 value 't1_c1_b' engine_release 'Stata' is not of the README's form `<software> <version>`"])
    led = L()
    for v in led["values"]:
        v.pop("engine_release", None)
    add("s2_engine_release_omitted_reads_empty", led, F, {}, expect_err=[], forbid=["S2", "S3", "S16"])
    led = L()
    led["values"][0].update(status="IN-PROGRESS", reproduced=None, reproduced_se="pending", reproduced_se_method="",
                            comparison_leg="", comparison_class="", printed_parsed="", printed_decimals=None,
                            log_checkable="no", logged="", engine_release="Stata 17.0")
    add("s16_engine_release_withheld_in_progress", led, F, {},
        expect_err=["S16 value 't1_c1_b' engine_release on an IN-PROGRESS cell: the engine fields are withheld"],
        forbid=["S20 earliest_rundifference", "S21 earliest_rundifference", "S12"])
    def _unanchored_noted(want):
        def run(cd, rep):
            validate(cd, rep)
            if not any(x.startswith(want) for x in rep.info):
                rep.err("S5-NOTE", "the info line %r is missing: %s" % (want, [x for x in rep.info if x.startswith("S5")]))
        return run
    # the sibling working file ledger/alternatives_unanchored.json (WORKFLOW.md 7.0: rows whose base value has
    # no row in values): named on an info line, parsed as JSON, nothing in it checked -- its rows
    # are never dangling alternatives (S5)
    add("s5_unanchored_file_noted", L(), F, {}, after=lambda cd: _write_unanchored(cd, json.dumps(
        {"notice": "x", "rows": [{"alternative_id": "a_un_1", "value_id": "x_not_a_cell", "exercise": "dropobs", "variant": "refit: drop 1",
                                  "value": 1.0, "seconds": None, "baseline_seconds": None, "runs": None, "statistic": None,
                                  "base_value_id": "x_not_a_cell", "why_unanchored": "port-only-base"}]})),
        expect_err=[], forbid=["S5"], runner=_unanchored_noted("S5 ledger/alternatives_unanchored.json is present (1 row)"))
    add("s5_unanchored_file_not_json", L(), F, {}, after=lambda cd: _write_unanchored(cd, "{not json"),
        expect_err=[], expect_warn=["S5 ledger/alternatives_unanchored.json is present but not JSON"])
    led = L()
    led["values"][0]["reproduced"] = "1.2345"
    led["values"][0]["printed_decimals"] = "2"
    add("s2_numeric_strings_read_as_numbers", led, F, {}, expect_err=[],
        expect_warn=["S2 2 numeric cells written as a numeric string, read as the number: 't1_c1_b.reproduced', 't1_c1_b.printed_decimals'"],
        forbid=["S3", "S12", "S16", "S21"])
    led = L()
    led["values"][0].update(reproduced_se=None, reproduced_se_method="none")
    add("s16_se_empty_with_none_method", led, F, {}, expect_err=[], forbid=["S16"])
    led = L()
    led["values"][0].update(declares_runnable="", log_checkable="", logged="")
    add("s16_empty_flags_read_otherwise", led, F, {}, expect_err=[], forbid=["S16"])
    # 19. the engine columns: an engine value that meets no leg against the port value owes a
    #     port_vs_engine_reason; UNDETERMINED reads IN-PROGRESS; ENGINE-NOT-COMPUTABLE sits beside no
    #     engine value; a DEPOSIT-DOES-NOT-REPRODUCE-PRINT cell names its evidence
    led = L()
    led["values"][0].update(engine="Toy 1.0", engine_value=1.31)
    add("engine_departure_owes_reason", led, F, {},
        expect_err=["S16 value 't1_c1_b' engine_value 1.31 fails the comparison rule against reproduced 1.2345 with no port_vs_engine_reason"])
    led = L()
    led["values"][0].update(engine="Toy 1.0", engine_value=1.2346)
    add("engine_agrees_quiet", led, F, {}, expect_err=[], forbid=["S16"])
    led = L()
    led["values"][0].update(engine="Toy 1.0", engine_value=1.31, port_vs_engine_reason="MC-ERROR")
    add("engine_departure_with_reason", led, F, {}, expect_err=[], forbid=["S16"])
    led = L()
    led["values"][0].update(engine="Toy 1.0", engine_value=1.31, port_vs_engine_reason="UNDETERMINED")
    add("engine_undetermined_needs_in_progress", led, F, {},
        expect_err=["S16 value 't1_c1_b' port_vs_engine_reason UNDETERMINED on a REPRODUCED cell: the value then reads IN-PROGRESS"])
    led = L()
    led["values"][1].update(vs_print_reason="DEPOSIT-DOES-NOT-REPRODUCE-PRINT")
    add("deposit_reason_needs_evidence", led, F, {},
        expect_err=["S16 value 't1_c2_b' vs_print_reason DEPOSIT-DOES-NOT-REPRODUCE-PRINT needs its evidence named in engine_value_source"])
    led = L()
    led["values"][1].update(vs_print_reason="DEPOSIT-DOES-NOT-REPRODUCE-PRINT", engine="Toy 1.0", engine_value=8.7654, engine_value_source="engine-run")
    add("deposit_reason_with_evidence", led, F, {}, expect_err=[], forbid=["S16"])
    # 20. the port-mc-3se leg refuses an error that is not the port's own: an analytic standard
    #     error, a zero, a pending one, one at or above the print
    def mc_row(se, method):
        led = L()
        led["values"][0].update(comparison_leg="port-mc-3se", reproduced_se=se, reproduced_se_method=method, reproduced_se_n=400)
        return led
    add("mc_leg_holds", mc_row(0.01, "mc-se"), F, {}, expect_err=[], forbid=["S16", "S12"])
    add("mc_leg_refuses_analytic_se", mc_row(0.01, "cluster-se"), F, {},
        expect_err=["S16 value 't1_c1_b' comparison_leg port-mc-3se refused: reproduced_se_method 'cluster-se' is not the port's own resampling error"])
    add("mc_leg_refuses_zero_se", mc_row(0, "mc-se"), F, {},
        expect_err=["S16 value 't1_c1_b' comparison_leg port-mc-3se refused: reproduced_se is zero or negative"])
    add("mc_leg_refuses_pending_se", mc_row("pending", "mc-se"), F, {},
        expect_err=["S16 value 't1_c1_b' comparison_leg port-mc-3se refused: reproduced_se is pending"])
    add("mc_leg_refuses_se_above_print", mc_row(2.0, "mc-se"), F, {},
        expect_err=["S12 value 't1_c1_b' reads REPRODUCED on the port-mc-3se leg, which does not hold against the print '1.23' (port-mc-3se refused: reproduced_se at or above the magnitude of the printed value)"])
    # 20a. the README's reproduced_se_method token is a head and an optional `:<detail>`
    #      (`mc-sd:batch-means`); the head decides the port-own family, so the suffixed token
    #      carries the port-mc-3se leg; a token that is not one head (a space, an empty detail,
    #      capitals) is refused by name
    add("se_method_detail_suffix_admitted", mc_row(0.01, "mc-sd:batch-means"), F, {}, expect_err=[], forbid=["S16", "S12"])
    add("se_method_detail_suffix_analytic_head_refused", mc_row(0.01, "cluster-se:cr2"), F, {},
        expect_err=["S16 value 't1_c1_b' comparison_leg port-mc-3se refused: reproduced_se_method 'cluster-se:cr2' is not the port's own resampling error"])
    for tag, bad in (("space", "mc sd"), ("empty_detail", "mc-sd:"), ("capitals", "MC-SD")):
        add("se_method_shape_refused_" + tag, mc_row(0.01, bad), F, {},
            expect_err=["S16 value 't1_c1_b' reproduced_se_method %r is not one token (a head of lower-case letters, digits and hyphens, then an optional `:<detail>`" % bad])
    # 20c. the count behind the leg's error: `reproduced_se_n` is the count of seeds, replications
    #      or runs of the port's own Monte Carlo of the statistic compared; the leg admits the
    #      README's form (an integer, a description, or empty -- the README sets no minimum and
    #      none is applied) and the leg line names the count (a description's leading whole
    #      number reads as the count; otherwise `count not stated`)
    def mc_row_n(n, method="mc-sd-over-seeds"):
        led = L()
        led["values"][0].update(comparison_leg="port-mc-3se", reproduced_se=0.01, reproduced_se_method=method, reproduced_se_n=n)
        return led
    for tag, n in (("n3", 3), ("n1", 1), ("n5", 5), ("n12", 12), ("empty", None), ("leading_count_string", "3 seeds"),
                   ("description_without_count", "the bootstrap draws of the design")):
        add("mc_leg_sweep_count_admitted_" + tag, mc_row_n(n), F, {}, expect_err=[], forbid=["S16", "S12"])
    # 20d. the article's own replication count, stated as the word `paper-n-<m>` of the method's
    #      detail, is named on the leg line and enters no arithmetic; the leg is the README's row
    #      (three times the port's own error): the port 1.2345 against the print 1.23 (gap 0.0045)
    #      with se 0.001 misses on every form of the detail; the line names the count where the
    #      detail states it as a whole number (`paper-n-100`) and names none where the detail is
    #      absent or where the word after `paper-n-` is not a whole number (`paper-n-many`)
    def mc_row_paper(method, n=400):
        led = L()
        led["values"][0].update(comparison_leg="port-mc-3se", reproduced_se=0.001, reproduced_se_method=method, reproduced_se_n=n)
        return led
    MISS = ("S12 value 't1_c1_b' reads REPRODUCED on the port-mc-3se leg, which does not hold against the print '1.23' "
            "(port-mc-3se: |1.2345 - 1.23 (printed_parsed, read as recorded)| <= 3 x 0.001 (reproduced_se_n %s%s))")
    PAPER = ", paper-n 100"
    add("mc_leg_paper_count_named", mc_row_paper("mc-se:paper-n-100"), F, {}, expect_err=[MISS % ("400", PAPER)])
    add("mc_leg_paper_count_absent_port_error_alone", mc_row_paper("mc-se"), F, {}, expect_err=[MISS % ("400", "")])
    add("mc_leg_paper_count_without_port_count", mc_row_paper("mc-se:paper-n-100", n=None), F, {}, expect_err=[MISS % ("count not stated", PAPER)])
    add("mc_leg_paper_count_not_a_number_not_read", mc_row_paper("mc-se:paper-n-many"), F, {}, expect_err=[MISS % ("400", "")])
    add("mc_leg_paper_count_word_among_others", mc_row_paper("mc-sd:batch-means.paper-n-100"), F, {}, expect_err=[MISS % ("400", PAPER)])
    #      the count is the whole word: a number written with a point or an underscore after the digits is no count,
    #      so the line names none
    add("mc_leg_paper_count_decimal_not_read", mc_row_paper("mc-se:paper-n-1.5"), F, {}, expect_err=[MISS % ("400", "")])
    add("mc_leg_paper_count_underscore_group_not_read", mc_row_paper("mc-se:paper-n-1_000"), F, {}, expect_err=[MISS % ("400", "")])
    add("mc_leg_paper_count_exponent_not_read", mc_row_paper("mc-se:paper-n-2.5e3"), F, {}, expect_err=[MISS % ("400", "")])
    #      the leg reads the port's own error: the port 4.0 against the print 1.23 with se 0.4 under mc-se:paper-n-100
    #      over 10000 runs misses on 3 x 0.4 (the line naming both counts), and a spread of 9.2 under seed-sd:paper-n-1
    #      is refused by name as at or above the print
    def mc_row_port(se, method, n):
        led = L()
        led["values"][0].update(reproduced=4.0, comparison_leg="port-mc-3se", reproduced_se=se, reproduced_se_method=method,
                                reproduced_se_n=n)
        return led
    add("mc_leg_port_error_alone_misses_mc", mc_row_port(0.4, "mc-se:paper-n-100", 10000), F, {},
        expect_err=["S12 value 't1_c1_b' reads REPRODUCED on the port-mc-3se leg, which does not hold against the print '1.23' "
                    "(port-mc-3se: |4.0 - 1.23 (printed_parsed, read as recorded)| <= 3 x 0.4 (reproduced_se_n 10000, paper-n 100))"])
    add("mc_leg_port_error_at_or_above_print_refused_seed", mc_row_port(9.2, "seed-sd:paper-n-1", 100), F, {},
        expect_err=["S12 value 't1_c1_b' reads REPRODUCED on the port-mc-3se leg, which does not hold against the print '1.23' "
                    "(port-mc-3se refused: reproduced_se at or above the magnitude of the printed value)"])
    # 20b. `printed` against the first appearance's `published`: equal up to the sign-glyph
    #      normalisation of the README's `printed` row (a minus sign rendered as another character,
    #      a dropped leading zero); any other difference is refused
    def glyph_ledger(published, printed, **kw):
        led = L()
        led["appearances"][1]["published"] = published
        led["values"][2].update(printed=printed, **kw)
        return led
    add("printed_en_dash_glyph_normalised", glyph_ledger("\u20138.77", "-8.77", comparison_class="en-dash-minus"), F, {},
        expect_err=[], forbid=["S12", "S16"])
    add("printed_minus_glyph_normalised_plain", glyph_ledger("\u22128.77", "-8.77"), F, {},
        expect_err=[], forbid=["S12", "S16"])
    # the README's row admits U+02D7 modifier letter minus sign, U+FE63 small hyphen-minus and U+FF0D
    # fullwidth hyphen-minus for the minus sign
    for tag, glyph in (("modifier_minus", "\u02d7"), ("small_hyphen_minus", "\ufe63"), ("fullwidth_hyphen_minus", "\uff0d")):
        add("printed_%s_glyph_normalised" % tag, glyph_ledger(glyph + "8.77", "-8.77"), F, {},
            expect_err=[], forbid=["S12", "S16"])
    add("printed_leading_zero_normalised", glyph_ledger("-.77", "-0.77", reproduced=-0.77, logged="-0.77"), F, {},
        expect_err=[], forbid=["S12", "S16"])
    add("printed_other_string_refused", glyph_ledger("-8.77", "-8.78"), F, {},
        expect_err=["S12 value 't1_c3_m' printed '-8.78' is not the published string of its first appearance article_body_p12_2 ('-8.77')"])
    # the README's `printed` row admits the sign and the decimal point only: a decimal point rendered as a
    # middle dot is read; a dash joining a range is no sign and is not normalised
    add("printed_middle_dot_decimal_normalised", glyph_ledger("-8\u00b777", "-8.77"), F, {},
        expect_err=[], forbid=["S12", "S16"])
    add("printed_range_dash_not_a_sign_refused", glyph_ledger("8\u201377", "8-77"), F, {},
        expect_err=["S12 value 't1_c3_m' printed '8-77' is not the published string of its first appearance article_body_p12_2 ('8\u201377')"])
    # the README's comparison_class row: `en-dash` is the dash ending a printed range, printed_parsed `+y`
    # (the unsigned end, never its negative); `en-dash-minus` is a leading en dash, U+2013, read as the minus
    add("en_dash_range_end_unsigned_clean", glyph_ledger("\u20138.77", "\u20138.77", comparison_class="en-dash",
                                                         printed_parsed="8.77", reproduced=8.7654321, logged="8.7654321"),
        F, {}, expect_err=[], forbid=["S12", "S16"])
    add("en_dash_read_as_minus_refused", glyph_ledger("\u20138.77", "\u20138.77", comparison_class="en-dash",
                                                      printed_parsed="-8.77"), F, {},
        expect_err=["S16 value 't1_c3_m' printed_parsed '-8.77' is not the number this tool reads from the print '\u20138.77' under comparison_class en-dash"])
    add("en_dash_minus_em_dash_not_read", glyph_ledger("\u20148.77", "\u20148.77", comparison_class="en-dash-minus",
                                                       printed_parsed=""), F, {},
        expect_err=["S16 value 't1_c3_m' printed_parsed is empty on the half-unit leg"])
    # 20c. a DIFFERS cell meets NO leg (the README's DIFFERS token and its MC-ERROR token: a gap
    #      within three times the port's own uncertainty is REPRODUCED on the port-mc-3se leg):
    #      a DIFFERS/MC-ERROR cell whose value lies within three port-own errors of the print is refused;
    #      one outside them stands; an analytic error carries no such leg
    def seed_differs(reproduced, se=0.012, method="mc-sd-over-seeds"):
        led = L()
        led["values"][1].update(reproduced=reproduced, logged=repr(reproduced), reproduced_se=se,
                                reproduced_se_method=method, reproduced_se_n=20, vs_print_reason="MC-ERROR")
        return led
    add("differs_within_mc_leg_refused", seed_differs(-8.80), F, {},
        expect_err=["S12 value 't1_c2_b' reads DIFFERS (MC-ERROR) against the print '-8.77' but the port value -8.8 is within three times the port's own error 0.012 (mc-sd-over-seeds, n 20) of the print -8.77: the port-mc-3se leg holds and the cell is REPRODUCED on it, never DIFFERS"])
    add("differs_outside_mc_leg_stands", seed_differs(-8.90), F, {}, expect_err=[], forbid=["S12"])
    add("differs_within_analytic_se_stands", seed_differs(-8.80, method="cluster-se"), F, {}, expect_err=[], forbid=["S12"])
    # 20c'. a DIFFERS cell meets NO leg: every leg the row gives something to read is held against it
    #      (differs_consistent) -- one refused and one standing fixture per leg; a print read on no leg
    #      stands with an S12 info line (never a silent VALID); a bound print never raises
    def differs_print(published, reproduced, reason="ALGORITHM", **kw):
        led = L()
        led["values"][1].update(reproduced=reproduced, logged=repr(reproduced), vs_print_reason=reason, **kw)
        led["values"][1]["printed"] = published
        led["appearances"][2]["published"] = published
        return led
    S12_DIFFERS = "S12 value 't1_c2_b' reads DIFFERS (ALGORITHM) against the print %r but "
    add("differs_bound_print_no_crash", differs_print("less than 0.05", 0.03), F, {},
        expect_err=[S12_DIFFERS % "less than 0.05" + "the port value 0.03 satisfies the printed bound <0.05 in its direction and strictness: the bound leg holds and the cell is REPRODUCED on it, never DIFFERS"])
    add("differs_bound_print_outside_stands", differs_print("less than 0.05", 0.07), F, {}, expect_err=[], forbid=["S12"])
    add("differs_bound_strictness_on_the_limit_stands", differs_print("less than 0.05", 0.05), F, {}, expect_err=[], forbid=["S12"])
    add("differs_bound_at_most_on_the_limit_refused", differs_print("at most 0.05", 0.05), F, {},
        expect_err=[S12_DIFFERS % "at most 0.05" + "the port value 0.05 satisfies the printed bound <=0.05"])
    add("differs_relative_0_1pct_refused", differs_print("0.4100", 0.4103), F, {},
        expect_err=[S12_DIFFERS % "0.4100" + "the port value 0.4103 is within 0.1 percent of the print 0.4100 on the same sign: the relative-0.1pct leg holds"])
    add("differs_relative_0_1pct_outside_stands", differs_print("0.4100", 0.4105), F, {}, expect_err=[], forbid=["S12"])
    add("differs_printed_truncation_refused", differs_print("0.419", 0.4199), F, {},
        expect_err=[S12_DIFFERS % "0.419" + "the port value 0.4199 truncated at 3 decimal(s) equals the print 0.419: the printed-truncation leg holds and the cell is REPRODUCED on it, never DIFFERS"])
    add("differs_printed_truncation_outside_stands", differs_print("0.419", 0.4209), F, {}, expect_err=[], forbid=["S12"])
    add("differs_prose_approx_refused", differs_print("about 0.41", 0.418), F, {},
        expect_err=[S12_DIFFERS % "about 0.41" + "the print 'about 0.41' is an approximate statement and the port value 0.418 is within one unit of the last digit of the number it states (0.41 (the number stated after the hedge in 'about 0.41') at 2 decimal(s)): the prose-approx leg holds and the cell is REPRODUCED on it, never DIFFERS"])
    add("differs_prose_approx_on_one_unit_refused", differs_print("roughly 0.41", 0.42), F, {},
        expect_err=[S12_DIFFERS % "roughly 0.41" + "the print 'roughly 0.41' is an approximate statement and the port value 0.42 is within one unit"])
    add("differs_prose_approx_outside_stands", differs_print("about 0.41", 0.43), F, {}, expect_err=[], forbid=["S12"])
    add("differs_qualitative_token_refused", differs_print("positive", 0.3, printed_parsed="positive"), F, {},
        expect_err=[S12_DIFFERS % "positive" + "the port value 0.3 satisfies the printed statement 'positive': the qualitative leg holds and the cell is REPRODUCED on it, never DIFFERS",
                    "S16 value 't1_c2_b' printed_parsed 'positive' on a DIFFERS cell: empty on every cell but REPRODUCED"])
    add("differs_qualitative_print_word_refused", differs_print("negative", -0.3), F, {},
        expect_err=[S12_DIFFERS % "negative" + "the port value -0.3 satisfies the printed statement 'negative': the qualitative leg holds"])
    add("differs_qualitative_outside_stands", differs_print("negative", 0.3), F, {}, expect_err=[], forbid=["S12"])
    # truncation is read on the booked decimal digits: 0.29 does not truncate to .28 (the binary product
    # 0.29 * 100 falls below 29), so a REPRODUCED cell on that reading is refused and a DIFFERS cell stands
    add("differs_truncation_binary_noise_stands", differs_print(".28", 0.29), F, {}, expect_err=[], forbid=["S12"])
    led = L()
    led["values"][0].update(reproduced=0.29, logged="0.29", **TRUNC)
    led["values"][0]["printed"] = ".28"
    led["appearances"][0]["published"] = ".28"
    led["alternatives"] = [x for x in led["alternatives"] if x["value_id"] != "t1_c1_b"]
    add("reproduced_truncation_binary_noise_refused", led, F, {},
        expect_err=["S12 value 't1_c1_b' reads REPRODUCED on the printed-truncation leg, which does not hold against the print '.28'"])
    add("differs_half_unit_refused", differs_print("0.41", 0.4104), F, {},
        expect_err=[S12_DIFFERS % "0.41" + "the port value is within half a unit of the print 0.41 at 2 decimal(s): the half-unit leg holds"])

    def differs_unreadable_info(cd, rep):
        validate(cd, rep)
        want = ("S12 value 't1_c2_b' DIFFERS (ALGORITHM): no leg of the comparison rule could be read against the print "
                "'see the text' (no leg could be read: no number, bound, approximate statement or statement token in "
                "printed_parsed or the print 'see the text': nothing decided); the cell stands as recorded")
        if not any(x == want for x in rep.info):
            rep.err("S12", "the DIFFERS cell no leg can be read from carries no info line saying so (never a silent VALID): %r"
                    % ([x for x in rep.info if x.startswith("S12")],))
    add("differs_unreadable_print_stands_with_info", differs_print("see the text", 0.3), F, {}, expect_err=[],
        forbid=["S12"], runner=differs_unreadable_info)
    # the README's own exception: a ROUNDING cell classed two-step-rounding beyond 0.1 percent of the print
    # is not held to the prose-approx leg (a two-step gap meets it by arithmetic) and stands where a
    # two-step rounding carries the value to the print (a negative value's truncation is toward zero, never
    # the floor, so printed-truncation does not reach the print either); within 0.1 percent the
    # relative-0.1pct leg holds whatever the comparison's head said (the README's comparison_leg row)
    add("differs_two_step_negative_stands", differs_print("-0.7", -0.646513035, reason="ROUNDING", comparison_class="two-step-rounding"), F, {},
        expect_err=[], forbid=["S12"])
    add("differs_two_step_hedged_print_stands", differs_print("about 15.9", 15.847610745, reason="ROUNDING", comparison_class="two-step-rounding"), F, {},
        expect_err=[], forbid=["S12"])
    add("differs_two_step_within_relative_refused", differs_print("6615.9", 6615.847610745, reason="ROUNDING", comparison_class="two-step-rounding"), F, {},
        expect_err=["S12 value 't1_c2_b' reads DIFFERS (ROUNDING) against the print '6615.9' but the port value 6615.847610745 is within "
                    "0.1 percent of the print 6615.9 on the same sign: the relative-0.1pct leg holds"])
    # 20d. the recorded-status leg: the article's own verification status stands without a leg being
    #      met by the database-wide comparison (the README's recorded-status token): a value meeting no
    #      leg stands; a value that meets a leg stands as well
    def recorded_status_row(reproduced, **kw):
        led = L()
        row = V("t1_c4_o", "Table 1 col 4 omega", reproduced, "REPRODUCED", comparison_leg="recorded-status",
                comparison_class="recorded-status", log_checkable="no", logged="")
        row.update(kw)
        with_row(led, row, {"appearance_id": "article_body_p13_2", "value_id": "t1_c4_o", "doc": "article",
                            "section": "body", "page": "13", "seq": 2, "element": "Table 1", "location": "t1_r1_c4", "detail": "col 4",
                            "published": "0.731", "inferential": []})
        return led
    add("recorded_status_meets_no_leg_stands", recorded_status_row(9.9), F, {}, expect_err=[], forbid=["S12", "S16"])
    add("recorded_status_meets_half_unit_stands", recorded_status_row(0.7312), F, {}, expect_err=[], forbid=["S12", "S16"])
    add("recorded_status_recorded_parsed_read", recorded_status_row(9.9, printed_parsed="9.9", printed_decimals=1), F, {},
        expect_err=[], forbid=["S12"])
    # 20e. the legs read the recorded printed_parsed, never a re-parse of the print (the README's
    #      `printed` row): a printed_parsed that is not the number the print states under the class is
    #      S16's refusal and the leg is read against it (no S12 line beside); a unit-word print read as
    #      the count in printed_parsed is compared as the count, not as the fraction the port value meets
    led = L()
    led["values"][0].update(reproduced=9.9, logged="9.9", printed_parsed="9.9", printed_decimals=1)
    led["alternatives"] = [a for a in led["alternatives"] if a["value_id"] != "t1_c1_b"]
    add("legs_read_printed_parsed_s16_names_it", led, F, {},
        expect_err=["S16 value 't1_c1_b' printed_parsed '9.9' is not the number this tool reads from the print '1.23' under comparison_class plain (1.23)"],
        forbid=["S12"])
    led = L()
    led["values"][0].update(reproduced=0.65, logged="0.65", printed_parsed="65", printed_decimals=0, **PROSE)
    led["appearances"][0]["published"] = "roughly 65 percent"
    led["values"][0]["printed"] = "roughly 65 percent"
    led["alternatives"] = [a for a in led["alternatives"] if a["value_id"] != "t1_c1_b"]
    add("legs_read_printed_parsed_not_the_other_reading", led, F, {},
        expect_err=["S12 value 't1_c1_b' reads REPRODUCED on the prose-approx leg, which does not hold against the print 'roughly 65 percent' (prose-approx: within 1.0 of 65 (printed_parsed, read as recorded))"])
    led = L()
    led["values"][0].update(reproduced=0.65, logged="0.65", printed_parsed="0.65", printed_decimals=2, **PROSE)
    led["appearances"][0]["published"] = "roughly 65 percent"
    led["values"][0]["printed"] = "roughly 65 percent"
    led["alternatives"] = [a for a in led["alternatives"] if a["value_id"] != "t1_c1_b"]
    add("legs_read_printed_parsed_fraction_reading", led, F, {}, expect_err=[], forbid=["S12", "S16"])
    # 20f. the qualitative leg needs a statement token this tool can check in printed_parsed (a sign
    #      word or a p-value level); an unrecognised token is refused by name; empty stands as recorded
    def qual_row(token, reproduced=0.03):
        led = L()
        row = V("t1_c5_q", "text, the significance claim", reproduced, "REPRODUCED", comparison_leg="qualitative",
                comparison_class="qualitative", printed_parsed=token, log_checkable="no", logged="")
        with_row(led, row, {"appearance_id": "article_body_p13_2", "value_id": "t1_c5_q", "doc": "article",
                            "section": "body", "page": "13", "seq": 2, "element": "text", "location": "txt_p13_l2_n1", "detail": "\"significant at the 5 percent level\"",
                            "published": "significant at the 5 percent level", "inferential": []})
        return led
    add("qualitative_unrecognised_token_refused", qual_row("significant"), F, {},
        expect_err=["S16 value 't1_c5_q' printed_parsed 'significant' on the qualitative leg is not a statement token this tool can check"])
    add("qualitative_p_level_token_admitted", qual_row("p<0.05"), F, {}, expect_err=[], forbid=["S12", "S16"])
    add("qualitative_sign_word_admitted", qual_row("positive", 9.9), F, {}, expect_err=[], forbid=["S12", "S16"])
    add("qualitative_empty_token_stands_as_recorded", qual_row(""), F, {}, expect_err=[], forbid=["S12", "S16"])
    # 20g. the range form of `reproduced` beside a port-own resampling method is an across-seed
    #      envelope, refused by name (the README's MC-ERROR treatment: a scalar with the port's own error);
    #      a range beside no port-own error keeps the indeterminacy admission (S11 info)
    def range_row(method, se):
        led = L()
        row = V("t2_e", "Table 2 simulated effect", {"min": 0.05, "max": 0.09}, "REPRODUCED", reproduced_se=se,
                reproduced_se_method=method, reproduced_se_n=20 if method != "none" else None, log_checkable="no", logged="")
        with_row(led, row, {"appearance_id": "article_body_p13_2", "value_id": "t2_e", "doc": "article",
                            "section": "body", "page": "13", "seq": 2, "element": "Table 2", "location": "t2_r1_c1", "detail": "col 1",
                            "published": "0.07", "inferential": []})
        return led
    add("range_beside_seed_method_refused", range_row("mc-sd-over-seeds", 0.01), F, {},
        expect_err=["S11 value 't2_e' reproduced is a range [0.05, 0.09] beside the port-own resampling method 'mc-sd-over-seeds': an envelope over seeds"])
    add("range_beside_bootstrap_method_refused", range_row("bootstrap-se", 0.01), F, {},
        expect_err=["S11 value 't2_e' reproduced is a range [0.05, 0.09] beside the port-own resampling method 'bootstrap-se'"])
    add("range_under_indeterminacy_admitted", range_row("none", "n/a:indeterminate"), F, {}, expect_err=[], forbid=["S11", "S12", "S16"])
    # 21. the chain function's VOCABULARY equals this validator's, and each status reader is the
    #     same text in both files (one vocabulary, one reading)
    def vocabulary_twin(cd, rep):
        import inspect
        if (gen.VOCABULARY != VOCABULARY or tuple(gen.VOCABULARY_FIELDS) != tuple(VOCABULARY_FIELDS)
                or gen.LAYOUT_TOKEN_RE.pattern != LAYOUT_TOKEN_RE.pattern
                or gen.MARKER_HEAD_RE.pattern != MARKER_HEAD_RE.pattern):
            rep.err("S0", "the chain function's VOCABULARY block differs from the validator's")
        here = sys.modules[__name__]
        for name in ("status_head", "runnability_label_ok", "status_label", "row_class", "null_row_class",
                     "se_method_port_own", "port_se_for_leg", "read_bound", "_bound_number", "read_qualitative", "print_readings",
                     "within_half_unit", "two_step_rounds", "leg_holds", "number_of_record", "legs_met",
                     "differs_consistent", "vs_print_reason_ok", "truncates_to", "range_contains", "chain_print", "rounds_via_chain",
                     "fmt_num", "print_glyph_normal"):
            if inspect.getsource(getattr(gen, name)) != inspect.getsource(getattr(here, name)):
                rep.err("S0", "the validator's %s is not the chain function's text" % name)
    cases.append(("vocabulary_twin", cases[-1][1], [], (), ("S0",), vocabulary_twin))

    failures = 0
    # fixture names are distinct under str.casefold(): each is a directory, and on a filesystem that folds case
    # two names equal under folding are one directory (the second write fails before any fixture is run)
    for first, second in folded_pairs:
        failures += 1
        print("selftest fixture names %r and %r are one name under str.casefold(): FAIL" % (first, second))
    for name, cd, expect_err, expect_warn, forbid, runner in cases:
        rep = Report()
        runner(cd, rep)
        lines = rep.errors + rep.warnings     # info lines are never forbidden
        bad = []
        for e in expect_err:
            if not any(x.startswith(e) for x in rep.errors):
                bad.append("missing error %r" % e)
        for w in expect_warn:
            if not any(x.startswith(w) for x in rep.warnings):
                bad.append("missing warning %r" % w)
        for fb in forbid:
            hit = [x for x in lines if x.startswith(fb)]
            if hit:
                bad.append("forbidden %r present: %s" % (fb, hit[0][:120]))
        if not expect_err and rep.errors:
            bad.append("unexpected errors: %s" % rep.errors[:3])
        status = "PASS" if not bad else "FAIL"
        failures += bool(bad)
        print("selftest %-22s %s  (%d errors, %d warnings, %d info)"
              % (name, status, len(rep.errors), len(rep.warnings), len(rep.info)))
        for bline in bad:
            print("    " + bline)
    print("selftest %s (%d fixture(s), %d failure(s)) under %s, removed when the run ends"
          % ("PASS" if not failures else "FAIL", len(cases), failures, root))
    return 1 if failures else 0


def chain_only(case_dir, rep):
    """--chain-only: S20-S22 alone against card/database.md. A case folder that
    is not there, a card that is not there, or a card with no field rows is an
    error -- never a VALID with nothing checked."""
    case_dir = os.path.abspath(case_dir)
    if not os.path.isdir(case_dir):
        rep.err("S0", "case folder not found")
        return
    if not os.path.isfile(os.path.join(case_dir, "card", "database.md")):
        rep.err("S20", "card/database.md missing: S20-S22 have nothing to check")
        return
    db = load_database_md(case_dir, rep, warn_empty=False)
    if not db:
        rep.err("S20", "card/database.md carries no `| field | value |` rows: S20-S22 "
                "have nothing to check")
        return
    check_inference_chain(case_dir, db, rep)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("case_dirs", nargs="*")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("-q", "--quiet", action="store_true", help="summary lines only")
    ap.add_argument("--chain-only", action="store_true",
                    help="run only S20-S22 (the inference chain) against card/database.md")
    ap.add_argument("--selftest", action="store_true",
                    help="synthetic S20-S22 fixtures; exit 0 iff every fixture passes")
    args = ap.parse_args()
    if args.selftest:
        sys.exit(chain_selftest())
    if not args.case_dirs:
        ap.error("no case folders given")
    out = {}
    all_ok = True
    for cd in args.case_dirs:
        rep = Report()
        if args.chain_only:
            chain_only(cd, rep)
        else:
            validate(cd, rep)
        name = os.path.basename(os.path.abspath(cd).rstrip("/"))
        ok = not rep.errors
        all_ok = all_ok and ok
        out[name] = {"valid": ok, "errors": rep.errors,
                     "warnings": rep.warnings, "info": rep.info}
        if not args.json:
            print("%s: %s  (%d errors, %d warnings, %d info)" %
                  (name, verdict_label(rep),
                   len(rep.errors), len(rep.warnings), len(rep.info)))
            if not args.quiet:
                for e in rep.errors:
                    print("  ERROR   " + e)
                for w in rep.warnings:
                    print("  warning " + w)
                for i in rep.info:
                    print("  info    " + i)
    if args.json:
        json.dump(out, sys.stdout, indent=1)
        print()
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
