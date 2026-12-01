#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""verify_scaffold.py -- generator and auditor for the per-case original-engine
verification scripts (`original/verify.<ext>`, WORKFLOW.md phase 4).

`check` audits hand-written verify scripts for three defect classes in the scripts
themselves, none of them in the deposits:

  D1  a comparison that cannot be met on any engine -- a printed cell pinned as the
      reference with a tolerance tighter than the print rounding (|a/b - printed|
      < 0.01 when the true gap exceeds 0.01), or an exact double equality on a
      rounded value (`round(x, 0.001) == 0.317`);
  D2  a verdict swallowed by try/catch -- the decisive identity check wrapped so
      that an engine that cannot run it prints "UNCHECKED" and the script goes on
      to report success;
  D3  a script whose scope misses the leg the claim rests on -- every assertion
      passes while the producer of the claimed cell is never exercised.

THE CONTRACT the generated scripts follow (and `check` audits in existing ones)
================================================================================
  C1  PINS ARE UNROUNDED: every cell's reference is the ledger's UNROUNDED `reproduced`
      value, kept at its full floating-point precision (17 significant digits), never the
      printed string; the printed string is carried beside it for the
      print-precision orientation test only.
  C2  TOLERANCE CAN BE MET: tol = max(print-precision half-ulp, rel*|v|) with
      rel = 1e-8 by default. The half-ulp is 0.5 * 10^-d for a cell printed with d
      decimals; a cell with no parseable printed number gets the relative term
      only. A range `reproduced` {min,max} is pinned as the interval widened by tol.
  C3  ONE EXPLICIT VERDICT LINE PER CELL. The line is this module's contract, in the
      line grammar of `tools/verify/README.md` (Output lines) with its own marks and the
      `status=` field after the mark:
          VERIFY-CELL <value_id> CONFIRMED|CONTRADICTED status=pin leg=<leg> port=<value> \
              printed=<print> parsed=<number of record> decimals=<d> detail=<text>
      A scaffold line never carries PASS or FAIL: a tools/verify line carries PASS|FAIL
      with status=REPRODUCED|DIFFERS, and PASS means the port's value meets the print.
      The scaffold's claim is the PIN -- the ledger's recorded `reproduced` value in its
      orientation -- so `status=pin`, and CONFIRMED means the engine's value confirms
      the recorded value (on `pin:differs` it sits within tol of the pin and does not
      format to the print; on `pin:reproduces` it sits within tol and formats to the
      print; on `pin:nonrunnable` the blocker was shown); CONTRADICTED means it does
      not (an unfilled cell is CONTRADICTED). leg= is `pin:differs` |
      `pin:reproduces` | `pin:nonrunnable`; port= the engine's own value (17
      significant digits); printed= the published string at its decimals (`-` where
      none); parsed= the unrounded pin, or the interval `[lo,hi]` (`-` on a
      nonrunnable cell); decimals= the print's decimals, the half-ulp's d (`-` where
      none); detail= is the last field, `key=value` words separated by one space:
      `tol=<t> pin=<0|1> print_same=<0|1>` on a computed cell, `blocker_shown=<0|1>`
      on a nonrunnable cell, `uncovered=1` on an uncovered cell;
      followed by one `VERIFY-SUMMARY case=<token> leg=<tag> confirmed=<n>
      contradicted=<n> cells=<n>` line and a hard engine error when any cell is
      CONTRADICTED (MATLAB
      `error`, Stata `error 9` -> anchored `r(9);`, R `stop`, python
      `raise RuntimeError`), so `log_grader.py` reads the log's failure as well.
  C4  NO TRY/CATCH: nothing in a generated script catches an error. An engine
      error IS the verdict -- a contradicted run with the engine's own message in the log.
      A cell the operator's leg did not compute (its `got_*` still missing/NaN)
      is CONTRADICTED, never a skip: an unfilled scaffold cannot pass; a cell no leg
      covers (`--allow-uncovered`) prints CONTRADICTED with `uncovered=1`.
  C5  COVERAGE: every claim-bearing cell of the case has its compare block in
      the leg that produces it. The claim-bearing cells are read off the
      ledger exactly as `tools/ledger/ledger_validate.py` reads the C1/C2
      classes from the `status` of the ledger layout of the README of the
      companion repository MetaEconomics/AIDataEditorDatabase
      (https://github.com/MetaEconomics/AIDataEditorDatabase): for
      `earliest_rundifference=<section>` every DIFFERS value (the port value
      meets no leg of the comparison rule; `vs_print_reason` records why)
      with a parseable printed appearance in that section; for
      `earliest_nonrunnable=<section>` every NONRUNNABLE:<label> row under a
      package-fact label (PACKAGE-DATA-ABSENT, PACKAGE-CODE-ABSENT) that the
      package does not declare non-runnable (`declares_runnable` = no is a
      documented restriction, not a member; a project-limit row --
      SOFTWARE-UNAVAILABLE:<name>, COMPUTE-TOO-HIGH -- is a limit of this
      project and never the anchor: the chain function's class) with
      an appearance in that section that STATES a number (the chain
      function's states_a_number; a caption or a qualitative claim anchors
      nothing). A legs file assigns cells to legs; a claim
      cell assigned to no leg makes `gen` refuse (exit 2) unless
      --allow-uncovered, and even then the scaffold header names it and the
      summary fails on it.
  C6  ORIENTATION: a run-difference cell is CONFIRMED only when the engine's value is
      within tol of the unrounded pin AND does not print to the published
      string (`differs`); a context cell must print to it (`reproduces`); a
      non-runnable cell is CONFIRMED only when the leg has demonstrated the blocker
      by an executed check (`nonrunnable`; the scaffold ships it as CONTRADICTED).
  C7  RECEIPTS BY SHIPPED NAME: a receipt the script checks or reads (a path
      under logs/, port/, card/, original/, ledger/, dropobs/, improvement/ or
      extension/) is named by a name the case tree ships, or by a glob of its
      stem (Stata `local f : dir "logs" files "<stem>*.log", respectcase` +
      `assert `: word count `f'' >= 1`; MATLAB `dir('logs/<stem>*.log')` +
      `assert(~isempty(...))`; R `list.files(pattern=)`; python `glob.glob`),
      resolved from the cwd the header's "Run from" line declares; a deposit
      path under archive/ is not a receipt. And a rounded value is never
      compared exactly: `round(x, u) == lit` is `abs(round(x, u) - lit) < u/2`
      (u = the rounding unit; MATLAB `round(x*k)/k` has u = 1/k, R/python
      `round(x, d)` has u = 10^-d) -- the tolerance rule for rounded prints.
  C8  THE NOT-EXECUTED HEADER (WORKFLOW.md 4): a script that has not been executed on
      its engine opens with a header of two statements, a `NOT-EXECUTED:` line saying
      so, the engine named, and an `Engine version(s) it is written for:` line. The
      header forms the convention does not use (a generated `AUTHORED-NOT-RUN: generated by ...` block,
      an `AUTHORED, NOT RUN` narrative, the one-line prose `<script> was authored from
      ... and has NOT been executed ...`, any authoring clause) are class
      `stale_header`, and every hit names
      its form and that form's fate under `fix`; `fix` rewrites the two mechanical forms
      into the two-line header (the engine and the version phrase kept) followed by a
      neutral line naming what the script was written from -- `Written by <generator>
      from <source>.` for the generated block, whose `basis:` line and its wrapped
      continuation stay as written, `Written from <source>.` for the prose form -- and
      refuses a narrative or an authoring clause on an executed script -- that rewrite
      is a hand's.
  C9  THE VERSION LINE IS AN ENGINE NAME AND VERSION ONLY (WORKFLOW.md 4): an
      edition token (MP, SE, IC, BE) or a MATLAB update level is part of the version
      and is written without parentheses; the version is the one the script's own
      Stata `version N` statement pins where it has one; a script that needs two
      engines names both on that line, the engine that runs it first, separated by a
      slash; no provenance, run claim, source or other parenthetical; a package or
      toolbox the script needs is stated on the execution record's `Original:` line, never
      on this line. Classes: `version_field_narrative` (a parenthetical, a run claim
      or provenance pattern, a source clause, an unparenthesised clause, a version the
      script's own pin contradicts, an unclosed parenthetical), `version_field_requirement`
      (a package or toolbox requirement: refused to a hand, who moves it to the execution
      record), `version_field_edition` (an edition token or update level in
      parentheses: a punctuation rewrite, reported so that a checked set of scripts is
      a fixed point of `fix`), `version_field_two_engines` (two DISTINCT engines outside
      the slash form: `fix` writes `<engine> <version> / <engine> <version>`, with or
      without a version on either clause), and
      `header_engine_mismatch` (the engine line 1 states is not the engine the version
      line names: refused, never reordered).
  C10 DISPLAY BEFORE ASSERT (WORKFLOW.md 4): every realized value is displayed on its
      own line, in the engine's own idiom, BEFORE the assertion that can stop the run,
      so a failed leg shows the engine's number without a re-run. The tool reads
      `displayed` as displayed at full precision: a rounded print hides the digits a
      failure lives in. `gen` emits a `VERIFY-VALUE <id> got=<value>` line per cell (Stata
      `display %21.17g`, MATLAB `fprintf('%.17g')`, R `cat(sprintf('%.17g'))`, python
      `print(repr(...))`; a nonrunnable cell's line is `VERIFY-VALUE <id>
      blocker_shown=<0|1>`, a flag, Stata `%1.0f`) ahead of the VERIFY-CELL verdict and of
      every hard-fail; the Stata emitter reads every scalar through `scalar()`, so a
      dataset variable of the same or an abbreviated name cannot shadow a pin;
      `check` reports an assertion over a computed quantity that no earlier display in
      its scope showed as class `assert_before_display`, and one whose values were shown
      only at reduced precision as `display_reduced_precision`; `fix` inserts the
      display ahead of the assertion with a VERIFY-VALUE comment naming it (beside the
      reduced one, which stays: `fix` never deletes or edits a display line), or refuses
      the assertion to a hand. A receipt's existence or a shipped-file count is not a
      realized value.

Print-precision equality is formatted-string equality (`%.{d}f` in each engine's
own formatting), the same rule `ledger_validate.py` applies to `reproduced` vs
`published`. A tie at the last printed digit is inside the half-unit leg of the
Database README's comparison rule (the ledger's `comparison_leg`), which the
operator adjudicates from the two strings the verdict line prints.

USAGE
=====
  verify_scaffold.py cells <case_dir> [--claim rd=<section>] [--claim nr=<section>]
        list the claim-bearing cells (id, section, page, reproduced, printed, tol,
        orientation). Claims default to card/database.md's earliest_rundifference /
        earliest_nonrunnable; --claim overrides either.
  verify_scaffold.py gen <case_dir> --engine {matlab,stata,r,python} [--engine ...]
        [--claim ...] [--legs LEGS.json] [--out DIR] [--dry-run] [--rel 1e-8]
        [--case-token TOKEN] [--allow-uncovered] [--context] [--header-line TEXT ...]
        write one scaffold per leg per engine (verify.<ext>, or verify_<leg>.<ext>
        when the legs file names more than one leg) into --out (default
        <case_dir>/original); --dry-run prints what would be written and writes
        nothing. --context adds the reproducing cells that share an exhibit
        (label prefix) with a claim cell, orientation `reproduces`. A scaffold
        opens with the not-executed header (after a python shebang) and states
        no copyright and no licence; --header-line TEXT (repeatable) writes each
        TEXT, in the order given, as a comment line ahead of that header (a
        licence line of the user's choosing, for example), and a TEXT holding a
        line break is refused. Every
        header states the one-command form (`python3 port/run_all.py --verify`:
        the positive mode and then the --negative control in one invocation, the
        VERIFY-POSITIVE / VERIFY-NEGATIVE / VERIFY-COMBINED lines, exit 0 only on
        PASS + TRIPPED, the two single-mode commands kept) and the script's own
        runner hook: the python scaffold reads `--negative` (every pin shifted past
        its tolerance in memory, every blocker flag cleared, so every cell must
        FAIL; exit 1 TRIPPED, 3 DEFECT) and `--verify` (both modes in one process,
        then the three lines); a MATLAB / Stata / R scaffold the operator runs under
        its engine (WORKFLOW.md 4), and its hook line says so.
  verify_scaffold.py check <scaffold> --case <case_dir> [--claim ...] [--json-out F]
        audit an EXISTING script: swallowed verdicts (try/catch, Stata capture on a
        comparison), unsatisfiable literal-only comparisons, exact double equality on
        rounded values, rounded pins (a claim cell present only at print precision,
        whether or not its value_id is named), missing coverage (a claim cell whose
        pin appears at no precision -- naming the value_id is not a pin), implicit
        verdicts (asserts with no per-cell line), and unconditional verdicts (a
        PASS or a CONFIRMED printed under no condition over a computed quantity --
        `if True:` is no condition -- or a script with no hard-fail path outside try/catch/
        capture), and unshipped receipts (C7: a string literal a file-existence
        or file-read call consumes that resolves to nothing in the case tree;
        the hit names the shipped files that carry its stem). A number inside a
        string literal is not a pin.
        Exit 1 iff any class fires; 0 when CLEAN.
  verify_scaffold.py check <scaffold> --tree-list FILE [--case-token TOKEN] [--tree-prefix DIR]
        [--json-out F]
        the same audit against a file listing of a directory of case folders (one
        `<prefix>/<token>/<path>` line per file, as `find <dir> -type f` or a
        version-control listing prints it) instead of a case folder on disk: the
        receipt classes only (claim_cells and receipt coverage read `not-audited`);
        the case token defaults to the parent of the scaffold's original/ folder,
        else the header's `Case` line; --tree-prefix is the directory the case
        folders are listed under (default `cases`; `.` when the lines start at
        `<token>/`).
  verify_scaffold.py fix <scaffold> --case <case_dir>|--tree-list FILE [--case-token TOKEN]
        [--tree-prefix DIR] [--out FILE] [--dry-run]
        rewrite (i) every `unshipped_receipt` hit whose stem resolves to exactly
        one shipped file or one stem family into the engine's glob form (a list
        entry -- Stata `foreach ... in`, a cell array, `c()`, a python list -- is
        renamed to the one shipped file), and (ii) every `exact_double_eq` hit
        into `abs(<rounded> - lit) < u/2`; prints one `VERIFY-FIX <class>
        line=<n> old=<...> new=<...>` per rewrite and a `VERIFY-FIX-SUMMARY`;
        refuses (exit 2, nothing written) any hit it cannot resolve to one
        candidate -- 0 or several stem families, a glob matching nothing, a
        header/path cwd contradiction, a `capture confirm file` with no
        `assert _rc == 0` after it, a rounding unit that is not a literal.
        Idempotent: on its own output it rewrites nothing; `check` on the output
        is CLEAN for both classes (the summary's recheck= field says so).
  EXIT STATUS (every subcommand): 0 done / CLEAN; 1 `check` found a violation;
        2 REFUSED by the tool itself (a claim that is not a section, a legs file
        naming unknown cells or not readable as JSON, a claim cell no leg covers,
        an unsafe token, a --header-line holding a line break, an existing
        scaffold without --force, no ledger or one
        that is not readable JSON, a scaffold path naming no file) -- the
        reason on stderr after `verify_scaffold: REFUSED`; never a traceback's 1.
  verify_scaffold.py selftest
        builds a synthetic case in a tempdir, generates all four engines, checks the
        contract structurally (the one-command usage block and one runner hook line
        in every header; the python scaffold's `combined_verdict` the receipts
        skeleton's function byte for byte), executes the python scaffold unfilled
        (must FAIL), filled (must PASS), with two negative controls (must FAIL) and
        in its `--negative` / `--verify` modes (TRIPPED, the usage exit, the combined
        PASS, the combined FAIL unfilled, DEFECT on a cell that holds under the
        mutation); runs the
        MATLAB scaffold under Octave and the R scaffold under Rscript when those
        engines are on PATH (SKIP otherwise, and the summary line counts the SKIPs);
        then feeds `check` the hand-written specimens that each must trip their class,
        one probe script per audited form, and the generated scaffolds, which must be
        CLEAN; then builds a synthetic case tree with timestamped receipt names and
        runs the C7 probes (must trip), controls (must be CLEAN), `fix` (output CLEAN,
        idempotent, executed under python / Octave / Rscript) and the round-equality
        rewrites. Selftest 146 checks with Octave and Rscript on PATH, 140 with neither
        (each absent engine SKIPs its three execution checks and is named on the
        summary line).

LEGS FILE (--legs): a JSON list, one object per leg:
  [{"tag": "L1_producer", "engine": "stata", "script": "verify_L1.do",
    "cells": ["value_id", ...], "note": "what this leg runs"}]
`cells` holds ledger value_ids; a leg's `engine` selects the emitter for that leg
(defaulting to every --engine given). With no legs file every cell goes into one
leg `main`.

READINGS (the finer rules `check` and `fix` apply)
  Reading the script as code. Comment marks are cut only outside string literals (a
      `%` / `//` / `#` inside a string is not a comment); Stata `/* */` and MATLAB
      `%{ %}` blocks are blanked; Stata `///` continuations are joined; string blanking
      is engine-aware (a Stata `'` closes a macro quote, a MATLAB `'` after a word or a
      bracket is a transpose); a MATLAB `end` used as an index does not close a block;
      one-line and unclosed MATLAB `try` blocks, `qui` / `noi` before `capture` and
      python `suppress()` are all swallowing forms. A leading-dot literal (`.317`) is a
      literal everywhere -- a pin, an exact-equality side, a term of literal arithmetic;
      a unicode minus counts; a `-` right after `)` / `]` is a binary minus, so the pin
      after it is not negative; a bare-mantissa exponent literal (`1e-2`) is a decimal
      literal like `0.01`; `exact_double_eq` reads the equality in either order
      (`0.317 == round(x, 0.001)`). The ledger rules (published-number parsing, the
      rounding test, the status reading, appearance order) are imported name by
      name from the sibling `tools/ledger/ledger_validate.py` when present, so the
      two tools cannot drift; a name it lacks, or a failed import, falls back to the
      local copy and says so on stderr, and `cells` prints which is in force
      (`rounding_rule=`).
  The literal scans. The coverage classes run for every cell whether or not its
      value_id is named in code: naming the id is not a pin, a mention in a comment
      counts for nothing, a number inside a string literal is not a pin, and a literal
      is a rounded pin only at the cell's print precision or one digit more (so an
      integer literal is one only for a cell printed with no decimals). The
      `unsatisfiable` scan evaluates BOTH sides of a literal-only comparison as whole
      expressions through a bounded walker (`+ - * /` and the power; |exponent| <= 64,
      |base| <= 1e12, so `9^9^9` returns at once); `^` is the power in Stata / MATLAB / R
      and the exclusive or in python, `**` the python power; a side that fails to parse
      as a whole (a trailing operator, an identifier) is not literal-only and never a
      hit, so a comparison that holds in the engine is never reported.
  `unconditional`. A printed PASS or CONFIRMED (the affirming mark of either line grammar,
      with no FAIL or CONTRADICTED beside it on the line) must sit under a condition over a COMPUTED quantity:
      an enclosing if/else/switch block or an inline conditional; `if True:`, `if 1 {`,
      `if true`, `if (TRUE)` decide nothing, as `assert True` gates nothing; an `else` /
      `elif` inherits its `if`'s header; a hard-fail inside try/catch, under `capture`
      or in try()/tryCatch() is neither a hard-fail path nor a gate. Block tracking is
      MATLAB `if`/`switch`...`end`, Stata and R braces, python indentation.
  Receipts and refusals. A receipt literal (one a file-existence or file-read call
      consumes: Stata `confirm file` / `fileread()` / `file open` / `use`, MATLAB `exist`
      / `fileread` / `load` / `readtable` / `dlmread` / `importdata`, R `file.exists` /
      `readLines` / `read.csv`, python `os.path.exists` / `open` / `Path`) resolves from
      the cwd the header's `Run from` line declares; with no such line both the case
      root and `original/` are tried and either counts; a path that ships only from the
      other cwd than the declared one is an `unshipped_receipt` hit whose text says the
      header and the path contradict each other, and `fix` refuses it. Every refusal
      exits 2 with `verify_scaffold: REFUSED <reason>` on stderr: an unreadable ledger or
      legs file, a missing scaffold path, an unsafe token (a value_id, case token, leg
      tag or legs-file script name outside `[A-Za-z0-9_.-]`: they are written into
      format strings and file names), and for `fix` a file that does not decode as
      UTF-8 (read as bytes, nothing written).
      `fix` re-emits the file's own line ending (CRLF stays CRLF); an inserted `import
      glob` goes after the shebang / encoding line and the leading comment block; a
      receipt glob is never widened past its stem family (with `tab1_<stamp>.log` and
      `tab10_<stamp>.log` both shipped, `tab1*.log` would pass on the wrong file, so the
      one exact family file is named or the hit refused; a directory line of a tree
      listing is no file); an off-grid literal (`round(share, 1) == 2.34`, tested on the
      exact rational grid) is an authoring defect and is refused, not toleranced.
  The header rewriter (C8, C9). The header window is the leading comment block, at
      least 40 lines; the comment marks read are the engine's own (a `*`-led bullet
      inside a python or R docstring is no header line; the EViews `'` is a comment
      mark on a `.prg` and a string delimiter everywhere else; the body lines of an
      open block comment are comment text). The comment mark is re-emitted as read: a
      line mark copied, a self-closed `/* */` or `(* *)` line with its closer, a block
      comment that stays open with the file's own continuation prefix (the opener kept,
      the lines after it behind the `*`-led prefix of the line that follows, or bare), so
      the block opens and closes where it did; a closer mid-line, code after it, is
      refused. The engine named on line 1 is the file's own engine word when the
      vocabulary has it (MATLAB / GNU Octave, Stata, R, python3, Julia, SAS, GAUSS,
      Fortran, C, C++, EViews, RATS, SPSS, Ox, Mathematica, AMPL; `C++` and `C` are
      bounded by lookarounds, so `C++11` names neither), else the extension's (`.prg`
      EViews, `.ox` Ox, `.sps` SPSS, `.run` AMPL, ...), else the rewrite is refused;
      the prose form reads the engine after `executed on` / `no <engine> ...` and the
      version after `It is written for` / `verifies on genuine`, up to a colon. The
      version field: `fix` keeps the leading engine-and-version tokens and drops the
      parenthetical, on the `stale_header` forms and on an already-written header alike; a
      wrapped field is joined only across lines that continue its parenthetical
      (another header field whatever its letter case, a blank comment line, a code line or
      the wrap bound stops the join) and an unclosed parenthetical is refused with
      nothing deleted. The script's own Stata `version N` STATEMENT (also `version N;`
      under `#delimit ;`; never the `version N:` prefix command, which runs one command
      and pins nothing) supplies the version, applied only after the line-1 /
      version-line mismatch gate has passed on the pre-pin tokens, the edition token
      kept (`Stata 18 SE` + `version 16` -> `Stata 16 SE`). A floor (`or later`, `or
      above`, `or higher`, `or newer`, `and later`, `7.0+`) is version text, not a
      clause: it stays as written when nothing pins a version and when the pin agrees
      with it (`Stata 16 or later` + `version 16`); a pin that disagrees replaces it
      (`Stata 11 or later` + `version 13` -> `Stata 13`). An unparenthesised platform or
      compiler tail (`Stata 15.1 for Windows`, `MATLAB R2019b on Windows 10`, `C built
      with g++`) is no clause either: the field settles as written and audits CLEAN. An
      engine name alone is compliant when nothing pins a version. Refused to a hand:
      a phrase carrying a run claim or provenance pattern (ran, re-ran, rerun,
      was/were/been run with any adverb between, running it, reproduces, executed,
      exit, verified on, transcript, licence, receipts, the port, findings.md, port/,
      card/, ledger; a present-tense `runs this file` is a deposit fact and drops with
      the parenthetical), a source clause or remark in the tokens, a field naming no
      engine or version ahead of its parenthetical, an unparenthesised clause after the
      tokens naming data or an option (`Stata 15 with the rebuilt sample`: no requirement
      and no run claim, but the line is engine-and-version only), and a package or
      toolbox requirement
      whatever separator carries it (`with`, `,`, `;`, a dash, a parenthetical; the
      requirement is decided by its OBJECT: a name in the package lexicon is a
      requirement whatever noun follows it, an unknown object is a requirement too, a
      Stata built-in, an option word, a data word, a platform or environment clause
      (`for Windows`, `running under macOS`, `headless`, `64-bit`, `Unicode`) or a
      compiler (`built with g++`) is not; a stop word followed by `.`, `/` or `-` starts
      a package name, `data.table`; `needs SSC <pkg>` names the package after the
      prefix). A compiler named instead of the engine settles to `<engine> <compiler>
      <version>` (`gcc 13` on a `.c` -> `C gcc 13`), a bare compiler to the engine name
      alone (`gcc` -> `C`), and a compiler under a line 1 that names no readable engine
      is refused. Two distinct engines joined by `or`, `and`, `,`, `;`, `|` or `/` settle to
      the slash form with each clause's version kept as written, floors included
      (`MATLAB 7.0 or above, GNU Octave 3.0 or above` -> `MATLAB 7.0 or above / GNU
      Octave 3.0 or above`), with or without a version on either clause (`MATLAB R2021a
      or GNU Octave` -> `MATLAB R2021a / GNU Octave`, the bare `MATLAB or GNU Octave` ->
      `MATLAB / GNU Octave`); one engine at two versions (`R 4.1 or R 4.2`) settles as
      written; an empty settled field is impossible -- a field with no tokens left is
      refused, never written empty. Every rewrite asserts that line 1's engine equals
      the engine the settled tokens name. VERIFY-FIX-SUMMARY carries one column per
      rewrite class (they sum to `rewrites=`) and `out=refused` on a refused run.
  The display rule (C10). What an earlier line DISPLAYS is read from the display
      call's own arguments, not from the names it mentions: an assertion is covered
      when a display showed the realized expression itself, its raw side
      (`abs(got - 0.243)`), the whole object an index reads (`got` covers `got(2)`),
      every realized input of a function of them (`cor` and `pub` cover
      `reldif(round(cor, 0.001), pub)`), a Stata macro expanded inside a displayed
      string, or its r()/e() class (`return list`, `ereturn list`). Read as displays:
      python print; MATLAB fprintf / disp; R cat / print / message / writeLines / str;
      Stata display / summarize / tabulate / list / count / return list / ereturn list.
      Formatting wrappers (repr, str, float, int, format, num2str, mat2str, sprintf,
      as.character, as.numeric, string, strtrim, trim) add their value argument, at the
      wrapper's precision; a rounding call (round, signif, trunc, floor, ceil, fix) shows
      its value at the display's precision and its argument only rounded, so the
      argument counts as shown at reduced precision; a type, shape or identity call
      (func2str, class, type, numel,
      len, length, size, describe) shows no value; a display of another expression over
      the same name covers nothing (`_b[x]` does not cover `_se[x]`, `100*r(mean)` does
      not cover `r(mean)`); a hand-written VERIFY-VALUE tag on a line that displays
      nothing credits nothing; a Stata display line's trailing `//` comment is not part
      of its last displayed run. The display must be FULL precision to credit
      (`%21.17g`, `%20.0g` or wider, a hex `%21x`, `%d` for a count, `%.17g`, `repr` or
      python `str`, `digits = 17`, `num2str(x, 17)`, `num2str(x, '%.17g')`): a reduced
      one (`display %9.6f x`, a bare `display x`, `fprintf('%6.3g')`, `disp(x)`,
      `num2str(x)`, `sprintf('%.4f')`, `cat(x)`, `print(x)`, `"%.3f" % x`, `f"{x:.4f}"`,
      `round(x, 3)`) hides the digits a failure lives in and is class
      `display_reduced_precision` (`fix` adds the full-precision display ahead of the
      assertion, beside the reduced one, and never deletes or edits a display line); a
      string comparison is credited by a plain display.
      A credit ends when the name is reassigned (a plain, element or augmented
      assignment in any engine; an element reassignment with a literal index forgets
      that element and the whole object and keeps the other elements' displays, one
      with a computed index or a slice forgets the whole object), when an estimation
      command rebinds e() (a display of e(...), _b[...], _se[...], [eq]... or `ereturn
      list` credits only until the next one, or `estimates restore` / `use`) or an
      r-class command rebinds r() -- the two command lists are `_STATA_ECLASS_RE` and
      `_STATA_RCLASS_RE`, a command outside them rebinds nothing, and the command word is
      read behind every leading prefix, colon form or bare and stacked (`qui: regress`,
      `capture:`, `xi:`, `svy ...:`, `bootstrap ...:`, `by varlist:`, `version N:`, `mi
      estimate ...:`, `nestreg`, `stepwise`, `statsby`, `jackknife`, `permute`,
      `simulate`; `qui xi: regress`). A silenced Stata statement prints nothing and
      credits nothing: a `quietly` / `qui` prefix, `capture` without `noisily`, or an
      enclosing `quietly { }` or `capture { }` block with no `noisily` (the innermost
      `quietly` / `noisily` frame decides). The `shown` set is scope-aware: a display
      inside a Stata program, a MATLAB local function, an R function or a python def
      shows nothing to an assertion outside it, and the enclosing scope's displays
      return when the inner one closes. One display serves every later assertion over
      the same expression.
      What `fix` composes: every realized expression of every clause of the condition
      (`a == 1 and b == 2`, R's `stopifnot(a, b)`), read from the ORIGINAL line (the
      structural reads run on a length-preserving string mask, so a quoted key
      survives: `d['beta']`), in the display idiom the value's type calls for (read
      off the assertion's literal side: a quoted literal -> the string idiom; a numeric
      literal, an ordering comparison or a side that calls a numeric function
      (`round(x, 0.01)`, `sign(...)`, `r(mean)`, `float(...)`) -> full precision; no
      readable type -> `mat2str(x, 17)` / `format(x, digits = 17)` / `repr`, and a
      refusal in Stata, which has no type-agnostic full-precision display). `abs(A - B)`
      displays every COMPUTED side: a name bound to a literal alone (`scalar pub =
      0.243`, `pub <- 0.243`, `local pub 0.243`, `pub = [0.243 0.5]`, the macros a
      `tokenize`, `foreach ... in`, `foreach ... of numlist` or `forvalues` loop binds,
      a nested macro over a wholly pinned family) is that literal on either side and is
      not displayed against a computed side -- against a written literal or another
      pinned name it is displayed as any name is: a display is dropped only in favour
      of a computed side, never to nothing -- and a pinned name rebound to a computed
      value, or touched by an element or augmented assignment (`pub(2) = ...`, `pub +=
      got`, `matrix pub[1,1] = ...`), is a computed side from there on; `abs(A + lit)`
      reads like `abs(A - lit)`; a parenthesised literal, an expression of
      literals and operators alone (`2*0.12`, `388/816`), Stata's `.` / `.a` and a
      clause of literals only realize nothing; a unary minus after a binary operator
      and the sign of an exponent (`6.99e-05`) are signs, not operators; a numeric
      literal's exponent is no identifier; a core that is only `_n` / `_N` realizes
      nothing; `[eq]x` / `[eq]_cons` / `[eq]_b[x]` is one coefficient accessor, never
      the dataset variable `eq`. A Stata assertion over a DATASET VARIABLE runs on
      every observation: its variables are displayed by `summarize <vars>` (`tabulate
      <v>, missing` for `_merge`, a string variable, a variable compared with an
      integer or listed in inlist()), then `list <vars> if !(<assertion>)`, the rows
      that fail it; an assertion's own `if` / `in` qualifier and a `by varlist:` prefix
      are read, the qualifier carried into each form (a qualified `summarize` / `list` /
      `tabulate` covers only the same-qualified assertion); a time-series operand
      (`D.price`, `L2.x`, `L(1/4).x`) is the variable it names; `display %21.17g` reads
      the first observation only, so it neither covers a variable nor is composed for
      one, except in a one-observation block (`set obs 1`, `keep in 1`, `keep if _n==1`,
      a `collapse` without by()); `count [if]` displays r(N). What is a variable is
      read from the do-file: declared scalars, matrices and tempnames are not (a loop's
      macro-built name declares every name of its shape); generated, renamed, encoded
      and temp variables are, and so is a name used as a varlist (summarize, keep,
      drop, sort, order, replace, format, destring, recast, label variable); an
      undeclared bare name is a variable once data is in memory and a scalar before;
      `drop _all` empties the dataset state. The insert follows the line it precedes:
      under `#delimit ;` it carries its own `;`, inside a `quietly { }` block it is
      `noisily display`; an identifier bound on an earlier line to a receipt's
      existence or a shipped-file count (through an alias or a size only; data READ
      from a listed file is a realized value) is that count and gets no display; a
      clause guarded by an existence test on its own object (`~isempty(d) && d(1).bytes
      > 0`, `os.path.exists(p) and os.path.getsize(p) > 0`) is left undisplayed, since
      its display would halt the run ahead of the assertion the guard protects, while
      the other clauses go on (a missingness test, `x != .` or is.na, guards nothing);
      where some realized expressions of an assertion are already shown, only the
      uncovered ones are added; the VERIFY-VALUE comment keeps every printable
      character of the expression (`b(2,1)`, `_b[c.x#c.y]`, non-ASCII included). The
      refusal guard: a composed display that would be unbalanced or operator-terminated
      (well-formedness read on the masked core, so a bracket inside a string literal is
      text), a qualified Stata assertion over no dataset variable (`assert got > 0 if
      _n == 1` over a scalar: `display` rejects the qualifier), or an assertion whose
      condition holds no single comparison to read the realized expression from
      (`assert(isfinite(got))`; a Stata assertion over dataset variables needs none), is
      refused to a hand rather than written; a Stata `assert`'s expression stops at its
      top-level `,`,
      where the options sit (`assert reldif(a, b) < 1e-6, fast` displays `reldif(a,
      b)`); a refusal is per assertion, the assertion line itself is never altered, and
      the refusal reason carries no parentheses of its own. Every message of the class
      cites WORKFLOW.md 4 and the tool's contract (C10, verify_scaffold, the
      class) once. `fix` is a fixed point under this reading: a second pass over its own
      output writes nothing. Known limits, harmless: a macro expanded inside a
      displayed string credits a same-named scalar; a python chained condition whose
      first clause is `os.path.exists(p)` keeps only its unguarded clauses; forgetting a
      reassigned name drops every `name(` / `name[` entry (a redundant display at most).
  The one-command form. WORKFLOW.md 5 requires that every verdict re-derive with
      one command, and `python3 port/run_all.py --verify` is that command: the positive
      mode and then the --negative control, both verdicts and the combined line, exit 0
      only on PASS + TRIPPED (1 the positive mode failed, 3 the control did not trip, 2
      inputs not staged), the two single-mode commands and their transcripts in logs/
      kept. `gen` states it in every header beside the script's own runner hook (above,
      USAGE gen); the python scaffold's `combined_verdict` is the receipts skeleton's
      (verify_receipts_template.py), emitted byte for byte and asserted equal by the
      selftest, so the two runner forms print one grammar.

VERSION below names one behaviour: any change to what `check` reports or `fix` writes
takes a new number, so a harness that pins the version string can tell two copies of the
tool apart. Test fixtures and selftest specimens carry synthetic values and synthetic
identifiers only.

Reference record. Orientations per cell: `differs`, `reproduces`, `nonrunnable` -- the
last ships as CONTRADICTED until the leg sets the cell's `shown_*` flag by an executed check
that demonstrates the blocker; a range `reproduced` is pinned as `[lo,hi]`; a failing
scaffold ends in a hard engine error so tools/log_grader.py reads the failure in the log as
well. A legs file is a list of `{"tag", "engine", "script", "cells": [value_id, ...]}`.
The `fix` display for a Stata dataset variable uses the forms that read every
observation (`summarize`, `tabulate ..., missing` for `_merge`, string and
integer-compared variables, then `list <vars> if !(<assertion>)`). A built-in option
clause on the version line (`with the rebuilt sample`, `with aweight/sureg
conventions`, `with the small option`, `with sem`) is no requirement. C7: the
timestamped names a run step writes are `logs/<x>_<stamp>.log` and
`logs/out_<x>_<stamp>.log` where a hand-written script says `logs/<x>.json` or
`logs/out/<x>.txt`; a Stata glob is `: dir ... files "<stem>*.log"`; the
`unsatisfiable` scan evaluates `abs(a - b) <= 0.0005 + 1e-12` against 0.0005 + 1e-12.
Usage of the rewriter: `fix <scaffold> --case <dir>|--tree-list FILE [--out FILE]
[--dry-run]`.

The `fix` glob forms written per engine: Stata `local vs_files : dir "logs" files
"<stem>*.log", respectcase` then `assert `: word count `vs_files'' >= 1` and, when the
old line read the file, `local vs_f : word 1 of `vs_files'`; MATLAB `vs_d =
dir('../logs/<stem>*.log'); assert(~isempty(vs_d));` with `fullfile(vs_d(1).folder,
vs_d(1).name)` feeding the read; R `list.files(dir, pattern = "^<stem>.*\\\\.log$")`;
python `sorted(glob.glob(...))`, an `import glob` added when missing. The rounding unit
u of `round(x, u) == lit` is Stata's second argument (C7 gives the MATLAB / R / python units).

Two `check` rules stated with their constants. `implicit_assert` is a ratio heuristic:
it fires once per script when the assert-style checks (`assert`, `stopifnot`) number at
least four times the printed verdict lines (a `VERIFY-CELL` line, or a PASS / FAIL /
CONFIRMED / CONTRADICTED printed by a display call) -- verdict lines fewer than max(1, asserts // 4). The Stata
`capture` exemption of the `swallowed` class is a fixed housekeeping list: `capture`,
with any `quietly` / `noisily` prefix before or after it, on `log close`, `confirm`,
`mkdir`, `erase`, `rm`, `drop`, `program drop`, `scalar drop`, `macro drop`, `matrix
drop`, `cd`, `which`, `ssc`, `net`, `file close`, `graph drop`, `estimates drop`,
`set`, `use`, `copy`, `label`, `rename`, `generate`, `replace`, `destring`, `tostring`,
`describe`, `summarize`, `tabulate`, `ds` or `unab` swallows no verdict; `capture` on
any other command (a comparison, an `assert`) is the `swallowed` class.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile

VERSION = "0.1.0"
DEFAULT_REL = 1e-8


class Refusal(SystemExit):
    """A refusal by the tool itself (bad claim, uncovered claim cell, unsafe token, an
    existing file without --force, ...): the message goes to stderr and the process exits
    with status 2, the documented refusal code -- never 1, which `check` reserves for a
    script that violates the contract. `str(e)` is the message, so callers that catch the
    exception can read it."""

    def __init__(self, message):
        SystemExit.__init__(self, message)
        self.message = message
        self.code = 2

# --------------------------------------------------------------------------
# Ledger reading: the same rules as tools/ledger/ledger_validate.py. The
# functions are imported from it when the sibling file is present, so the two
# tools cannot drift; the local copies below are the fallback for a scaffold
# tool vendored on its own beside a case runner.
# --------------------------------------------------------------------------

DOCS = ["article", "appendix"]
SECTIONS = ["abstract", "introduction", "body", "appendix"]
_NUM_RE = re.compile(r"^[({\[]?\s*[-−]?\s*\$?\d[\d,]*(\.\d+)?\s*%?[)}\]]?$")


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _is_range(x):
    return (isinstance(x, dict) and set(x.keys()) == {"min", "max"}
            and _is_num(x["min"]) and _is_num(x["max"]))


def _parse_published(s):
    if not isinstance(s, str):
        return None
    t = s.strip()
    t = re.sub(r"[*†‡]+$", "", t).strip()
    if not _NUM_RE.match(t):
        return None
    t = re.sub(r"[(){}\[\]$%,\s]", "", t).replace("−", "-")
    try:
        val = float(t)
    except ValueError:
        return None
    dec = len(t.split(".")[1]) if "." in t else 0
    return val, dec


def _rounds_to(reproduced, pub_val, dec):
    target = "%.*f" % (dec, pub_val)
    if _is_num(reproduced):
        return ("%.*f" % (dec, reproduced)) == target
    if _is_range(reproduced):
        lo = "%.*f" % (dec, reproduced["min"])
        hi = "%.*f" % (dec, reproduced["max"])
        if lo == target and hi == target:
            return True
        if float(lo) <= pub_val <= float(hi) or lo == target or hi == target:
            return None
        return False
    return None


def _status_head(status):
    """The head of a `status` of the Database README's ledger layout: REPRODUCED, DIFFERS,
    NOT-REPRODUCIBLE, IN-PROGRESS, or NONRUNNABLE for NONRUNNABLE:<label> (a label after the
    colon required); None for anything else."""
    if not isinstance(status, str):
        return None
    if status in ("REPRODUCED", "DIFFERS", "NOT-REPRODUCIBLE", "IN-PROGRESS"):
        return status
    if status.startswith("NONRUNNABLE:") and status[len("NONRUNNABLE:"):]:
        return "NONRUNNABLE"
    return None


def _status_label(status):
    """The label of a NONRUNNABLE:<label> status; '' on every other value (the local fallback
    of the validator's status_label)."""
    return status[len("NONRUNNABLE:"):] if _status_head(status) == "NONRUNNABLE" else ""


def _project_limit_label(label):
    """True when `label` names a limit of this project rather than a fact of the replication
    package: COMPUTE-TOO-HIGH or SOFTWARE-UNAVAILABLE:<name> (the local fallback of the
    validator's project_limit_label; the package-fact labels PACKAGE-DATA-ABSENT and
    PACKAGE-CODE-ABSENT read False)."""
    return isinstance(label, str) and (label == "COMPUTE-TOO-HIGH" or label.startswith("SOFTWARE-UNAVAILABLE:"))


def nonrunnable_member(v):
    """The card's non-runnability class, as the chain function's earliest_nonrunnable and the
    validator's C1 read it: a row with no port value whose status is NONRUNNABLE:<label> under a
    package-fact label (PACKAGE-DATA-ABSENT, PACKAGE-CODE-ABSENT) and that the package declares
    runnable. A project-limit row (SOFTWARE-UNAVAILABLE:<name>, COMPUTE-TOO-HIGH) is a limit of
    this project and never sets the anchor; a row with `declares_runnable` = no is a documented
    restriction; neither takes a cell."""
    status = v.get("status")
    return (v.get("reproduced") is None and status_head(status) == "NONRUNNABLE"
            and str(v.get("declares_runnable", "")).lower() != "no"
            and not project_limit_label(status_label(status)))


def _page_key(page):
    s = str(page)
    m = re.match(r"^\s*([A-Za-z]*)\s*(\d+)", s)
    if m:
        return (0 if not m.group(1) else 1, m.group(1).lower(), int(m.group(2)))
    return (9, s, 0)


def _appearance_order(row):
    try:
        return (DOCS.index(row["doc"]), SECTIONS.index(row["section"]),
                _page_key(row["page"]), row["seq"])
    except (ValueError, KeyError, TypeError):
        return (99, 99, (9, "", 0), 10 ** 9)


def _load_database_md(case_dir):
    path = os.path.join(case_dir, "card", "database.md")
    fields = {}
    if not os.path.exists(path):
        return fields
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m = re.match(r"^\|\s*([A-Za-z_0-9]+)\s*\|\s*(.*?)\s*\|\s*$", line)
            if m and m.group(1) != "field":
                v = m.group(2)
                fields[m.group(1)] = "" if v in ("—", "-", "") else v
    return fields


def _states_a_number(s):
    """The local fallback of the chain function's stated-number rule: an appearance states a
    number when the print reader parses it."""
    return parse_published(s) is not None


parse_published, rounds_to, status_head = _parse_published, _rounds_to, _status_head
status_label, project_limit_label = _status_label, _project_limit_label
appearance_order, load_database_md, is_num, is_range = (_appearance_order, _load_database_md,
                                                         _is_num, _is_range)
states_a_number = _states_a_number
LEDGER_VALIDATE_SHARED = False        # True when the sibling validator was imported
LEDGER_VALIDATE_LOCAL = []            # names the sibling lacks (local copies serve those)
_LV_SIBLING = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ledger",
                           "ledger_validate.py")
try:  # prefer the sibling validator's own functions (one rounding rule, one class rule)
    if os.path.exists(_LV_SIBLING):
        sys.path.insert(0, os.path.dirname(_LV_SIBLING))
        import ledger_validate as _lv  # noqa: E402
        _shared = {}
        for _name in ("parse_published", "rounds_to", "status_head", "status_label",
                      "project_limit_label", "appearance_order", "is_num", "is_range",
                      "states_a_number"):
            if callable(getattr(_lv, _name, None)):
                _shared[_name] = getattr(_lv, _name)
            else:
                LEDGER_VALIDATE_LOCAL.append(_name)
        parse_published = _shared.get("parse_published", parse_published)
        states_a_number = _shared.get("states_a_number", states_a_number)
        rounds_to = _shared.get("rounds_to", rounds_to)
        status_head = _shared.get("status_head", status_head)
        status_label = _shared.get("status_label", status_label)
        project_limit_label = _shared.get("project_limit_label", project_limit_label)
        appearance_order = _shared.get("appearance_order", appearance_order)
        is_num, is_range = _shared.get("is_num", is_num), _shared.get("is_range", is_range)
        if callable(getattr(_lv, "load_database_md", None)) and hasattr(_lv, "Report"):
            def load_database_md(case_dir):  # noqa: F811
                return _lv.load_database_md(case_dir, _lv.Report())
        else:
            LEDGER_VALIDATE_LOCAL.append("load_database_md")
        LEDGER_VALIDATE_SHARED = True
        if LEDGER_VALIDATE_LOCAL:
            sys.stderr.write("verify_scaffold: the sibling ledger_validate.py lacks %s -- local "
                             "copies serve those names\n" % ",".join(LEDGER_VALIDATE_LOCAL))
except Exception as _e:  # the fallback copies above stay in force, and say so
    LEDGER_VALIDATE_SHARED = False
    sys.stderr.write("verify_scaffold: could not import the sibling ledger_validate.py (%s: %s) "
                     "-- local copies in force\n" % (type(_e).__name__, _e))


_BOUND_PRINT_RE = re.compile(r"(?i)^\s*(?:<=|>=|<|>|\u2264|\u2265|(?:[a-z']+\s+){0,4}?(?:less than|fewer than|smaller than|"
                             r"below|under|more than|greater than|larger than|above|over|exceeds?|at most|up to|at least)\b)")


def _print_kind(pub):
    """The kind of a print that states a number to the run-difference class but no single value to pin:
    `a bound print` when the sibling validator's read_bound reads it as a bound (or, without the sibling,
    when it opens with a bound operator or phrase), `a negated bound print the reader refuses` when the
    sibling reads none of a print that holds a bound phrase (the sibling's own grammar, _BOUND_WORD_RE or
    _BOUND_SYM_RE), a limit -- a digit, or a worded number of the sibling's list (_BOUND_WORDED_RE) -- and
    a negation marker of the sibling's list (its _bound_words_marked, or a bare `0` before the phrase,
    _BOUND_ZERO_RE: `none exceed 5`, `nothing above 5`, `nowhere above 5`, `0 estimates above 5`, `nothing
    above five`), `a bound print the reader refuses` when it reads none of a print that holds a bound
    phrase and a limit and no such marker (a second number, a word outside the sibling's after-word list:
    `less than 0.05 and 0.01`, `less than 1.2bn`, `less than 5 and twice that`), `a number-word print`
    when the sibling's stated-number rule classes it a number word (`nine`), else `an interval print` (an
    interval, a pair or a range: `between 10 and 20 percent`, `(0.12, 0.34)`, `50 to 65`)."""
    pub = pub or ""
    lv = globals().get("_lv")
    read_bound = getattr(lv, "read_bound", None)
    if callable(read_bound):
        if read_bound(pub) is not None:
            return "a bound print"
        word_re, sym_re = getattr(lv, "_BOUND_WORD_RE", None), getattr(lv, "_BOUND_SYM_RE", None)
        phrase = ((word_re.search(pub) if word_re is not None else None)
                  or (sym_re.match(pub) if sym_re is not None else None)
                  or (word_re is None and sym_re is None and _BOUND_PRINT_RE.match(pub)))
        marked = getattr(lv, "_bound_words_marked", None)
        worded_re, zero_re = getattr(lv, "_BOUND_WORDED_RE", None), getattr(lv, "_BOUND_ZERO_RE", None)
        limit = (any(ch.isdigit() for ch in pub)
                 or (worded_re is not None and phrase and worded_re.match(pub, phrase.end()) is not None))
        if phrase and limit:
            if (callable(marked) and marked(pub)) or (zero_re is not None and zero_re.search(pub[:phrase.start()])):
                return "a negated bound print the reader refuses"
            return "a bound print the reader refuses"
    elif _BOUND_PRINT_RE.match(pub):
        return "a bound print"
    if states_a_number(pub) == "number word":
        return "a number-word print"
    return "an interval print"


def rounding_rule_source():
    """Which implementation of the ledger rules is in force (printed by `cells` and selftest)."""
    if not LEDGER_VALIDATE_SHARED:
        return "local-copy"
    if LEDGER_VALIDATE_LOCAL:
        return "ledger_validate(local-copy-for:%s)" % "+".join(LEDGER_VALIDATE_LOCAL)
    return "ledger_validate"


# --------------------------------------------------------------------------
# Claim-bearing cells
# --------------------------------------------------------------------------

class Cell:
    """One ledger value the verify script must compare, with its pins."""

    def __init__(self, value_id, label, reproduced, status, orientation, section,
                 page, printed, dec, tol, claim, script=""):
        self.value_id = value_id
        self.label = label or ""
        self.reproduced = reproduced      # number | {min,max} | None
        self.status = status or ""        # the ledger's status, with its reason where one is recorded
        self.script = script or ""        # the ledger's original_script cell
        self.orientation = orientation    # differs | reproduces | nonrunnable
        self.section = section
        self.page = page
        self.printed = printed            # the published string, or None
        self.dec = dec                    # decimals of the printed string, or None
        self.tol = tol
        self.claim = claim                # "rd" | "nr" | "context"

    def as_dict(self):
        return {"value_id": self.value_id, "label": self.label, "reproduced": self.reproduced,
                "orientation": self.orientation, "section": self.section, "page": self.page,
                "printed": self.printed, "dec": self.dec, "tol": self.tol, "claim": self.claim,
                "status": self.status}


def tolerance_for(reproduced, dec, rel=DEFAULT_REL):
    """max(print-precision half-ulp, rel*|v|); range -> rel on the larger endpoint."""
    half = 0.5 * 10.0 ** (-dec) if dec is not None else 0.0
    if is_range(reproduced):
        mag = max(abs(float(reproduced["min"])), abs(float(reproduced["max"])))
    elif is_num(reproduced):
        mag = abs(float(reproduced))
    else:
        return None
    return max(half, rel * mag)


def load_ledger(case_dir):
    path = os.path.join(case_dir, "ledger", "ledger.json")
    if not os.path.isfile(path):
        raise Refusal("no ledger at %s (is %r a case folder?)" % (path, case_dir))
    try:
        with open(path, encoding="utf-8") as fh:
            led = json.load(fh)
    except (ValueError, OSError) as e:      # a crash would exit 1, which `check` reserves for VIOLATES
        raise Refusal("ledger %s is not readable JSON (%s: %s)" % (path, type(e).__name__, e))
    if not isinstance(led, dict):
        raise Refusal("ledger %s is not a JSON object" % path)
    values = led.get("values", [])
    apps = led.get("appearances", [])
    by_value = {}
    for a in apps:
        by_value.setdefault(a.get("value_id"), []).append(a)
    for k in by_value:
        by_value[k].sort(key=appearance_order)
    return values, by_value


def resolve_claims(case_dir, overrides):
    """{'rd': section|None, 'nr': section|None}; overrides win over database.md."""
    db = load_database_md(case_dir)
    claims = {"rd": db.get("earliest_rundifference", "") or None,
              "nr": db.get("earliest_nonrunnable", "") or None}
    for k, v in (overrides or {}).items():
        claims[k] = v
    for k in ("rd", "nr"):
        if claims[k] in ("none", "", None, "-", "—"):
            claims[k] = None
        elif claims[k] not in SECTIONS:
            raise Refusal("claim %s=%r is not a section in %s" % (k, claims[k], SECTIONS))
    return claims


def claim_cells(case_dir, claims, rel=DEFAULT_REL, context=False):
    """The claim-bearing cells (rd + nr classes as ledger_validate reads them),
    plus optional context cells. Returns (cells, diagnostics)."""
    values, by_value = load_ledger(case_dir)
    cells, diag = [], {"rd_section": claims.get("rd"), "nr_section": claims.get("nr"),
                       "rd_class_total": 0, "nr_class_total": 0, "rd_bound_prints": []}
    rd_sec, nr_sec = claims.get("rd"), claims.get("nr")
    exhibit_prefixes = set()
    def status_of(v):
        head = status_head(v.get("status"))
        text = str(v.get("status") or "")
        reason = v.get("vs_print_reason") if head == "DIFFERS" else v.get("status_reason") if head == "NOT-REPRODUCIBLE" else ""
        return head, (text + ("; reason " + reason if reason else ""))

    def script_of(v):
        return str(v.get("original_script") or "")
    for v in values:
        vid, r = v.get("value_id"), v.get("reproduced")
        head, status = status_of(v)
        apps = by_value.get(vid, [])
        # run-difference class: a DIFFERS value whose appearance states a number, as the chain
        # function's earliest_rundifference and the validator's C2 read the class (the status is
        # the record); the pin is read from a printed appearance the print reader parses -- a
        # bound print (`less than 0.05`), an interval, a range or a number word states a number to
        # the class and no single value to pin, and is listed under rd_bound_prints when it is the
        # earliest member appearance in the booked section and no pinnable appearance stands there
        if (r is not None) and head == "DIFFERS":
            stated = [a for a in apps if states_a_number(a.get("published"))]
            if stated:
                diag["rd_class_total"] += 1
                if rd_sec:
                    here = [a for a in stated if a.get("section") == rd_sec]
                    pins = [a for a in here if parse_published(a.get("published")) is not None]
                    if pins:
                        a0 = pins[0]
                        pv, dec = parse_published(a0.get("published"))
                        cells.append(Cell(vid, v.get("label"), r, status, "differs", rd_sec,
                                          a0.get("page"), a0.get("published"), dec,
                                          tolerance_for(r, dec, rel), "rd", script_of(v)))
                        exhibit_prefixes.add(_exhibit_prefix(vid))
                    elif here:
                        diag["rd_bound_prints"].append((vid, here[0].get("appearance_id"), here[0].get("published")))
        # non-runnable class: NONRUNNABLE:<label> rows under a package-fact label, as the chain
        # function's earliest_nonrunnable reads them (nonrunnable_member) -- a row the package
        # declares non-runnable (declares_runnable = no) is a documented restriction, a row under a
        # limit of this project (SOFTWARE-UNAVAILABLE:<name>, COMPUTE-TOO-HIGH) never sets the
        # anchor, neither is a member, and the anchors are the appearances that state a number
        # (states_a_number: a caption or a qualitative claim anchors nothing)
        if nonrunnable_member(v):
            diag["nr_class_total"] += 1
            if nr_sec:
                here = [a for a in apps if a.get("section") == nr_sec and states_a_number(a.get("published"))]
                if here:
                    a0 = here[0]
                    pp = parse_published(a0.get("published"))
                    cells.append(Cell(vid, v.get("label"), None, status, "nonrunnable", nr_sec,
                                      a0.get("page"), a0.get("published"),
                                      pp[1] if pp else None, None, "nr", script_of(v)))
    if context and exhibit_prefixes:
        have = {c.value_id for c in cells}
        for v in values:
            vid, r = v.get("value_id"), v.get("reproduced")
            if vid in have or r is None or _exhibit_prefix(vid) not in exhibit_prefixes:
                continue
            if status_head(v.get("status")) != "REPRODUCED":
                continue
            apps = by_value.get(vid, [])
            ok = [a for a in apps if parse_published(a.get("published")) is not None
                  and rounds_to(r, *parse_published(a.get("published"))) is True]
            if ok:
                a0 = ok[0]
                pv, dec = parse_published(a0.get("published"))
                cells.append(Cell(vid, v.get("label"), r, status_of(v)[1], "reproduces",
                                  a0.get("section"), a0.get("page"), a0.get("published"),
                                  dec, tolerance_for(r, dec, rel), "context", script_of(v)))
    diag["claim_cells"] = len(cells)
    return cells, diag


def _exhibit_prefix(value_id):
    """`t2_c3_beta` -> `t2`: the leading exhibit token of a value_id slug."""
    return (value_id or "").split("_")[0]


# --------------------------------------------------------------------------
# Legs and coverage
# --------------------------------------------------------------------------

def load_legs(path, cells, engines):
    """Read the legs file; return [(tag, engine, script, [Cell...], note)] and the
    list of claim cells no leg covers."""
    by_id = {c.value_id: c for c in cells}
    try:
        with open(path, encoding="utf-8") as fh:
            legs = json.load(fh)
    except (ValueError, OSError) as e:
        raise Refusal("legs file %s is not readable JSON (%s: %s)" % (path, type(e).__name__, e))
    if not isinstance(legs, list) or not legs:
        raise Refusal("legs file must be a non-empty JSON list")
    out, covered = [], set()
    for i, leg in enumerate(legs):
        tag = str(leg.get("tag") or "leg%d" % (i + 1))
        _require_safe("leg tag", tag)
        eng = leg.get("engine")
        if eng is not None and eng not in EMITTERS:
            raise Refusal("leg %r: engine %r not in %s" % (tag, eng, sorted(EMITTERS)))
        ids = leg.get("cells") or []
        unknown = [x for x in ids if x not in by_id]
        if unknown:
            raise Refusal("leg %r names cells that are not claim cells of this case "
                             "(run `cells` to list them): %s" % (tag, unknown))
        leg_cells = [by_id[x] for x in ids]
        covered.update(ids)
        for e in ([eng] if eng else engines):
            out.append((tag, e, leg.get("script"), leg_cells, leg.get("note") or ""))
    uncovered = [c for c in cells if c.value_id not in covered]
    return out, uncovered


# --------------------------------------------------------------------------
# Emitters. Each returns the script text for one leg. Shared vocabulary:
#   handle  c<k>          short engine-safe alias of the value_id (Stata names <= 32 chars)
#   got_c<k>              the operator's recomputed value (missing/NaN until assigned)
#   VERIFY-CELL ... line  the per-cell verdict (contract C3)
# --------------------------------------------------------------------------

def _num_lit(x):
    """Shortest round-trip literal (17 significant digits at most) for every engine."""
    if isinstance(x, bool):
        return "1" if x else "0"
    if isinstance(x, int):
        return str(x)
    r = repr(float(x))
    if r in ("inf", "-inf", "nan"):
        raise Refusal("a pin cannot be %s" % r)
    return r


def _clean_comment(text, width=100):
    """One-line-safe comment text: no newlines, Stata block-comment openers defused."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    t = t.replace("/*", "/ *").replace("*/", "* /")
    return t[:width] + (" ..." if len(t) > width else "")


def _wrap(text, width=96):
    words = re.sub(r"\s+", " ", str(text or "")).strip().split(" ")
    lines, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w) if cur else w
    if cur:
        lines.append(cur)
    return lines or [""]


# ---- the one-command form (WORKFLOW.md 5: every verdict re-derives "with one
# command"). Every emitted
# scaffold documents it in its header, and states its own runner hook: the python scaffold reads
# `--negative` / `--verify` itself (the control shifts every pin past its tolerance in memory and
# clears every blocker flag, so every cell must FAIL; `--verify` runs the positive mode and then
# that control in one process and prints the three verdict lines off combined_verdict, the
# receipts skeleton's own function, emitted byte for byte); the operator runs a MATLAB / Stata /
# R scaffold under its engine (WORKFLOW.md 4: no python driver of this tool invokes it and
# port/run_all.py runs no proprietary engine), so its hook is the documented placement.
VERIFY_USAGE_LEAD = "One command verifies the case folder (WORKFLOW.md 5): python3 port/run_all.py --verify"
VERIFY_HOOK_LEAD = "Runner hook:"


def verify_usage_lines(engine_name):
    """The header block every scaffold carries: the one-command form and this script's runner hook."""
    lines = [
        VERIFY_USAGE_LEAD,
        "runs the positive mode and then the --negative control in one invocation, lets both modes'",
        "own lines through, then prints",
        "  VERIFY-POSITIVE PASS|FAIL|NOT-STAGED exit=<n>",
        "  VERIFY-NEGATIVE TRIPPED|DEFECT|NOT-STAGED exit=<n>",
        "  VERIFY-COMBINED PASS|FAIL positive=<word> negative=<word> exit=<n>",
        "and exits 0 only on PASS + TRIPPED (1 the positive mode failed, 3 the control did not trip,",
        "2 inputs not staged); python3 port/run_all.py and python3 port/run_all.py --negative stay",
        "the two single-mode commands, both transcripts in logs/ as they write them.",
    ]
    if engine_name == "python3":
        lines += [VERIFY_HOOK_LEAD + " this script reads the same two words itself --",
                  "  python3 <this file>             the positive mode (every cell against its pin)",
                  "  python3 <this file> --negative  the control: every pin shifted past its tolerance in",
                  "                                  memory, every blocker flag cleared; every cell must FAIL",
                  "                                  (exit 1 TRIPPED, 3 DEFECT)",
                  "  python3 <this file> --verify    both, in one process, then the three lines above",
                  "its transcript goes under original/ (WORKFLOW.md 4), never logs/."]
    else:
        lines += [VERIFY_HOOK_LEAD + " the operator runs this original-engine script under " + engine_name,
                  "(WORKFLOW.md 4; port/run_all.py runs no proprietary engine), its transcript kept under",
                  "original/, never logs/; the one command above is the case folder's, this leg its",
                  "original-engine confirmation."]
    return lines


def _header_lines(case_token, tag, engine_name, cells, uncovered, claims, note):
    n_rd = sum(1 for c in cells if c.claim == "rd")
    n_nr = sum(1 for c in cells if c.claim == "nr")
    n_ctx = sum(1 for c in cells if c.claim == "context")
    lines = [
        # the not-executed header convention (WORKFLOW.md 4), two statements: that the
        # script has not been executed on the engine, then the engine version(s) it is
        # written for
        NOT_EXECUTED_TOKEN + " this script has not been executed on %s." % engine_name,
        VERSIONS_LEAD + " TODO(operator) <engine + version>.",
        "Run it from the case folder root; the deposit must be staged under archive/.",
        "",
    ]
    lines += verify_usage_lines(engine_name)
    lines += [
        "",
        "Contract: one VERIFY-CELL line per cell (value_id, CONFIRMED|CONTRADICTED, status=pin, leg=pin:<orientation>,",
        "port=, printed=, parsed=, decimals=, detail=tol/pin/print_same or blocker_shown or uncovered); CONFIRMED",
        "means the engine's value confirms the ledger's recorded value in its orientation (status=pin: the pin",
        "holds), CONTRADICTED that it does not (never PASS|FAIL: those marks are the verify library's, where PASS",
        "means the port's value meets the print); one VERIFY-SUMMARY line (confirmed= contradicted= cells=), a hard",
        "engine error when any cell is CONTRADICTED. No try/catch anywhere",
        "in this file: an engine error is a CONTRADICTED cell with the engine's own message. Pins are the ledger's",
        "unrounded `reproduced` values; tol = max(print-precision half-ulp, %s*|v|)." % _num_lit(DEFAULT_REL),
        "Print-precision equality = formatted-string equality at the printed decimals; a tie at",
        "the last printed digit is inside the half-unit leg; the operator adjudicates it from the strings.",
        "",
        "case: %s   leg: %s   engine: %s" % (case_token, tag, engine_name),
        "claims: earliest_rundifference=%s  earliest_nonrunnable=%s" % (
            claims.get("rd") or "none", claims.get("nr") or "none"),
        "cells in this leg: %d (run-difference %d, non-runnable %d, context %d)" % (
            len(cells), n_rd, n_nr, n_ctx),
    ]
    if note:
        lines += ["leg note: " + _clean_comment(note, 400)]
    if uncovered:
        lines += ["", "VERIFY-COVERAGE MISSING: the claim cells below are assigned to NO leg;",
                  "the summary of every leg fails on them until a legs file covers them:"]
        lines += ["  VERIFY-COVERAGE MISSING %s (%s, section %s)" % (c.value_id, c.orientation,
                                                                       c.section)
                  for c in uncovered]
    return lines


def _cell_comment(c):
    where = "section %s p.%s" % (c.section, c.page)
    if c.orientation == "nonrunnable":
        head = "cell %s NONRUNNABLE (%s; printed '%s'): the leg must demonstrate the blocker" % (
            c.value_id, where, _clean_comment(c.printed, 40))
    else:
        head = "cell %s (%s; printed '%s'; orientation %s)" % (
            c.value_id, where, _clean_comment(c.printed, 40), c.orientation)
    out = [head, "label: " + _clean_comment(c.label, 160)]
    if c.status:
        out += ["ledger status: " + _clean_comment(c.status, 300)]
    return out


def _fmt_spec(dec):
    return "%%.%df" % (dec if dec is not None else 6)


def _printed_target(c):
    """The formatted string the engine's value is compared against (validator rule)."""
    pp = parse_published(c.printed) if c.printed is not None else None
    if pp is None:
        return None
    return "%.*f" % (pp[1], pp[0])


def _decimals_field(c, tgt):
    """The `decimals=` field: the print's decimals, `-` where no printed number parses."""
    return str(c.dec) if tgt is not None and c.dec is not None else "-"


# ---- MATLAB / Octave ------------------------------------------------------

def emit_matlab(case_token, tag, cells, uncovered, claims, note, header_lines=()):
    L = ["% " + l for l in list(header_lines) + _header_lines(case_token, tag, "MATLAB / GNU Octave", cells,
                                                               uncovered, claims, note)]
    L += ["", "vs_n_pass = 0; vs_n_fail = 0; vs_fail_ids = {}; vs_words = {'CONTRADICTED', 'CONFIRMED'};",
          "vs_engine = 'MATLAB'; if exist('OCTAVE_VERSION', 'builtin') ~= 0, vs_engine = 'Octave'; end",
          "fprintf('VERIFY-START case=%s leg=%s engine=%%s %%s\\n', vs_engine, version);" % (
              case_token, tag),
          "", "% ---- handles: got_c<k> is the value THIS leg recomputes for each cell ----"]
    for k, c in enumerate(cells, 1):
        L.append("got_c%d = NaN;   %% %s" % (k, c.value_id) if c.orientation != "nonrunnable"
                 else "shown_c%d = false;   %% %s (set true only by an executed check)" % (
                     k, c.value_id))
    L += ["", "% ---- TODO(operator): run the deposit's own producer for this leg here and",
          "% assign every got_c<k> / shown_c<k> above from the engine's result. Never assign",
          "% a literal; never wrap the block in try/catch.", ""]
    for k, c in enumerate(cells, 1):
        L += ["% " + l for l in _cell_comment(c)]
        if c.orientation == "nonrunnable":
            L += ["fprintf('VERIFY-VALUE %s blocker_shown=%%d\\n', islogical(shown_c%d) && shown_c%d);" % (c.value_id, k, k),   # C10
                  "vs_ok = islogical(shown_c%d) && shown_c%d;" % (k, k),
                  "fprintf('VERIFY-CELL %s %%s status=pin leg=pin:nonrunnable port=- printed=- parsed=- decimals=- "
                  "detail=blocker_shown=%%d\\n', vs_words{vs_ok + 1}, vs_ok);" % c.value_id]
        else:
            tgt = _printed_target(c)
            if is_range(c.reproduced):
                L += ["vs_lo = %s; vs_hi = %s; vs_tol = %s;" % (
                    _num_lit(c.reproduced["min"]), _num_lit(c.reproduced["max"]), _num_lit(c.tol)),
                    "vs_got = got_c%d;" % k,
                    "fprintf('VERIFY-VALUE %s got=%%.17g\\n', vs_got);" % c.value_id,   # C10: the realized value first
                    "vs_pin = isfinite(vs_got) && vs_got >= vs_lo - vs_tol && vs_got <= vs_hi + vs_tol;",
                    "vs_want_str = sprintf('[%.17g,%.17g]', vs_lo, vs_hi);"]
            else:
                L += ["vs_want = %s; vs_tol = %s;" % (_num_lit(c.reproduced), _num_lit(c.tol)),
                      "vs_got = got_c%d;" % k,
                      "fprintf('VERIFY-VALUE %s got=%%.17g\\n', vs_got);" % c.value_id,   # C10: the realized value first
                      "vs_pin = isfinite(vs_got) && abs(vs_got - vs_want) <= vs_tol;",
                      "vs_want_str = sprintf('%.17g', vs_want);"]
            if tgt is not None:
                L += ["vs_same = isfinite(vs_got) && strcmp(sprintf('%s', vs_got), '%s');" % (
                    _fmt_spec(c.dec), tgt)]
                L += ["vs_ok = vs_pin && %svs_same;" % ("~" if c.orientation == "differs" else "")]
            else:
                L += ["vs_same = false;   % no parseable printed number: pin only",
                      "vs_ok = vs_pin;"]
            L += ["fprintf('VERIFY-CELL %s %%s status=pin leg=pin:%s port=%%.17g printed=%s parsed=%%s decimals=%s "
                  "detail=tol=%%.3g pin=%%d print_same=%%d\\n', vs_words{vs_ok + 1}, vs_got, "
                  "vs_want_str, vs_tol, vs_pin, vs_same);" % (
                      c.value_id, c.orientation, (tgt or "-").replace("'", ""), _decimals_field(c, tgt))]
        L += ["if vs_ok, vs_n_pass = vs_n_pass + 1; else, vs_n_fail = vs_n_fail + 1; "
              "vs_fail_ids{end+1} = '%s'; end" % c.value_id, ""]
    for c in uncovered:
        L += ["fprintf('VERIFY-CELL %s CONTRADICTED status=pin leg=pin:%s port=- printed=- parsed=- decimals=- detail=uncovered=1\\n'); "
              "vs_n_fail = vs_n_fail + 1; vs_fail_ids{end+1} = '%s';" % (c.value_id, c.orientation, c.value_id)]
    n = len(cells) + len(uncovered)
    L += ["fprintf('VERIFY-SUMMARY case=%s leg=%s confirmed=%%d contradicted=%%d cells=%d\\n', vs_n_pass, vs_n_fail);"
          % (case_token, tag, n),
          "if vs_n_fail > 0",
          "    error('VERIFY-FAIL %d cell(s): %s', vs_n_fail, strjoin(vs_fail_ids, ','));",
          "end",
          "disp('VERIFY-OK every cell confirmed');", ""]
    return "\n".join(L)


# ---- Stata ------------------------------------------------------------------

def emit_stata(case_token, tag, cells, uncovered, claims, note, header_lines=()):
    L = ["* " + l for l in list(header_lines) + _header_lines(case_token, tag, "Stata", cells, uncovered, claims, note)]
    L += ["* No `version` statement: a global version line changes the RNG stream",
          "* under Stata 14+; the deposit's own preamble governs the producer this leg runs.",
          "* Scalars are read through scalar() below so a dataset variable of the same or an",
          "* abbreviating name (the producer's data will be in memory) cannot shadow them.",
          "", "set more off",
          "local vs_n_pass = 0", "local vs_n_fail = 0", 'local vs_fail_ids ""',
          'di "VERIFY-START case=%s leg=%s engine=Stata " c(stata_version) " " c(current_date)' % (
              case_token, tag),
          "", "* ---- handles: got_c<k> is the value THIS leg recomputes for each cell ----"]
    for k, c in enumerate(cells, 1):
        if c.orientation == "nonrunnable":
            L.append("scalar shown_c%d = 0   // %s (set 1 only by an executed check)" % (k, c.value_id))
        else:
            L.append("scalar got_c%d = .   // %s" % (k, c.value_id))
    L += ["", "* ---- TODO(operator): run the deposit's own producer for this leg here and assign",
          "* every got_c<k> / shown_c<k> above from e()/r() results. Never assign a literal;",
          "* never put `capture` in front of the producer or of a comparison.", ""]
    for k, c in enumerate(cells, 1):
        L += ["* " + l for l in _cell_comment(c)]
        if c.orientation == "nonrunnable":
            L += ['di "VERIFY-VALUE %s blocker_shown=" %%1.0f scalar(shown_c%d)' % (c.value_id, k),   # C10: a 0/1 flag, not a %21.17g cell
                  "local vs_ok = (scalar(shown_c%d) == 1)" % k,
                  'di "VERIFY-CELL %s " cond(`vs_ok\', "CONFIRMED", "CONTRADICTED") " status=pin leg=pin:nonrunnable port=- printed=- '
                  'parsed=- decimals=- detail=blocker_shown=" scalar(shown_c%d)' % (c.value_id, k)]
        else:
            tgt = _printed_target(c)
            if is_range(c.reproduced):
                L += ["scalar vs_lo = %s" % _num_lit(c.reproduced["min"]),
                      "scalar vs_hi = %s" % _num_lit(c.reproduced["max"]),
                      "scalar vs_tol = %s" % _num_lit(c.tol),
                      "scalar vs_got = scalar(got_c%d)" % k,
                      'di "VERIFY-VALUE %s got=" %%21.17g scalar(vs_got)' % c.value_id,   # C10: the realized value first
                      "local vs_pin = (scalar(vs_got) < .) & (scalar(vs_got) >= scalar(vs_lo) - scalar(vs_tol)) "
                      "& (scalar(vs_got) <= scalar(vs_hi) + scalar(vs_tol))",
                      'local vs_want_str = "[" + trim(string(scalar(vs_lo), "%21.0g")) + "," '
                      '+ trim(string(scalar(vs_hi), "%21.0g")) + "]"']
            else:
                L += ["scalar vs_want = %s" % _num_lit(c.reproduced),
                      "scalar vs_tol = %s" % _num_lit(c.tol),
                      "scalar vs_got = scalar(got_c%d)" % k,
                      'di "VERIFY-VALUE %s got=" %%21.17g scalar(vs_got)' % c.value_id,   # C10: the realized value first
                      "local vs_pin = (scalar(vs_got) < .) & (abs(scalar(vs_got) - scalar(vs_want)) <= scalar(vs_tol))",
                      'local vs_want_str = trim(string(scalar(vs_want), "%21.0g"))']
            if tgt is not None:
                L += ['local vs_same = (scalar(vs_got) < .) & (trim(string(scalar(vs_got), "%%21.%df")) == "%s")' % (
                    c.dec, tgt)]
                L += ["local vs_ok = `vs_pin' & %s`vs_same'" % ("!" if c.orientation == "differs" else "")]
            else:
                L += ["local vs_same = 0   // no parseable printed number: pin only",
                      "local vs_ok = `vs_pin'"]
            L += ['di "VERIFY-CELL %s " cond(`vs_ok\', "CONFIRMED", "CONTRADICTED") " status=pin leg=pin:%s port=" trim(string(scalar(vs_got), "%%21.0g")) '
                  '" printed=%s parsed=`vs_want_str\' decimals=%s detail=tol=" trim(string(scalar(vs_tol), "%%9.3g")) '
                  '" pin=`vs_pin\' print_same=`vs_same\'"' % (c.value_id, c.orientation, (tgt or "-"), _decimals_field(c, tgt))]
        L += ["if `vs_ok' local vs_n_pass = `vs_n_pass' + 1",
              "else {", "    local vs_n_fail = `vs_n_fail' + 1",
              '    local vs_fail_ids "`vs_fail_ids\' %s"' % c.value_id, "}", ""]
    for c in uncovered:
        L += ['di "VERIFY-CELL %s CONTRADICTED status=pin leg=pin:%s port=- printed=- parsed=- decimals=- detail=uncovered=1"' % (
            c.value_id, c.orientation),
              "local vs_n_fail = `vs_n_fail' + 1", 'local vs_fail_ids "`vs_fail_ids\' %s"' % c.value_id]
    n = len(cells) + len(uncovered)
    L += ['di "VERIFY-SUMMARY case=%s leg=%s confirmed=`vs_n_pass\' contradicted=`vs_n_fail\' cells=%d"' % (
        case_token, tag, n),
          "if `vs_n_fail' > 0 {",
          '    di as err "VERIFY-FAIL `vs_n_fail\' cell(s):`vs_fail_ids\'"',
          "    error 9", "}",
          'di "VERIFY-OK every cell confirmed"', ""]
    return "\n".join(L)


# ---- R ----------------------------------------------------------------------

def emit_r(case_token, tag, cells, uncovered, claims, note, header_lines=()):
    L = ["# " + l for l in list(header_lines) + _header_lines(case_token, tag, "R", cells, uncovered, claims, note)]
    L += ["", "vs_n_pass <- 0L; vs_n_fail <- 0L; vs_fail_ids <- character(0)",
          "vs_verdict <- function(ok) if (isTRUE(ok)) 'CONFIRMED' else 'CONTRADICTED'",
          "cat(sprintf('VERIFY-START case=%s leg=%s engine=R %%s\\n', R.version.string))" % (
              case_token, tag),
          "", "# ---- handles: got_c<k> is the value THIS leg recomputes for each cell ----"]
    for k, c in enumerate(cells, 1):
        if c.orientation == "nonrunnable":
            L.append("shown_c%d <- FALSE   # %s (set TRUE only by an executed check)" % (k, c.value_id))
        else:
            L.append("got_c%d <- NA_real_   # %s" % (k, c.value_id))
    L += ["", "# ---- TODO(operator): run the deposit's own producer for this leg here and assign",
          "# every got_c<k> / shown_c<k> above from its result. Never assign a literal; never",
          "# wrap the block in try()/tryCatch().", ""]
    for k, c in enumerate(cells, 1):
        L += ["# " + l for l in _cell_comment(c)]
        if c.orientation == "nonrunnable":
            L += ["cat(sprintf('VERIFY-VALUE %s blocker_shown=%%d\\n', as.integer(isTRUE(shown_c%d))))" % (c.value_id, k),   # C10
                  "vs_ok <- isTRUE(shown_c%d)" % k,
                  "cat(sprintf('VERIFY-CELL %s %%s status=pin leg=pin:nonrunnable port=- printed=- parsed=- decimals=- "
                  "detail=blocker_shown=%%d\\n', vs_verdict(vs_ok), as.integer(vs_ok)))" % c.value_id]
        else:
            tgt = _printed_target(c)
            if is_range(c.reproduced):
                L += ["vs_lo <- %s; vs_hi <- %s; vs_tol <- %s" % (
                    _num_lit(c.reproduced["min"]), _num_lit(c.reproduced["max"]), _num_lit(c.tol)),
                      "vs_got <- got_c%d" % k,
                      "cat(sprintf('VERIFY-VALUE %s got=%%.17g\\n', vs_got))" % c.value_id,   # C10: the realized value first
                      "vs_pin <- is.finite(vs_got) && vs_got >= vs_lo - vs_tol && vs_got <= vs_hi + vs_tol",
                      "vs_want_str <- sprintf('[%.17g,%.17g]', vs_lo, vs_hi)"]
            else:
                L += ["vs_want <- %s; vs_tol <- %s" % (_num_lit(c.reproduced), _num_lit(c.tol)),
                      "vs_got <- got_c%d" % k,
                      "cat(sprintf('VERIFY-VALUE %s got=%%.17g\\n', vs_got))" % c.value_id,   # C10: the realized value first
                      "vs_pin <- is.finite(vs_got) && abs(vs_got - vs_want) <= vs_tol",
                      "vs_want_str <- sprintf('%.17g', vs_want)"]
            if tgt is not None:
                L += ["vs_same <- is.finite(vs_got) && identical(sprintf('%s', vs_got), '%s')" % (
                    _fmt_spec(c.dec), tgt)]
                L += ["vs_ok <- vs_pin && %svs_same" % ("!" if c.orientation == "differs" else "")]
            else:
                L += ["vs_same <- FALSE   # no parseable printed number: pin only", "vs_ok <- vs_pin"]
            L += ["cat(sprintf('VERIFY-CELL %s %%s status=pin leg=pin:%s port=%%.17g printed=%s parsed=%%s decimals=%s "
                  "detail=tol=%%.3g pin=%%d print_same=%%d\\n', vs_verdict(vs_ok), vs_got, vs_want_str, "
                  "vs_tol, as.integer(vs_pin), as.integer(vs_same)))" % (
                      c.value_id, c.orientation, (tgt or "-"), _decimals_field(c, tgt))]
        L += ["if (isTRUE(vs_ok)) vs_n_pass <- vs_n_pass + 1L else { vs_n_fail <- vs_n_fail + 1L; "
              "vs_fail_ids <- c(vs_fail_ids, '%s') }" % c.value_id, ""]
    for c in uncovered:
        L += ["cat('VERIFY-CELL %s CONTRADICTED status=pin leg=pin:%s port=- printed=- parsed=- decimals=- detail=uncovered=1\\n'); "
              "vs_n_fail <- vs_n_fail + 1L; vs_fail_ids <- c(vs_fail_ids, '%s')" % (c.value_id, c.orientation, c.value_id)]
    n = len(cells) + len(uncovered)
    L += ["cat(sprintf('VERIFY-SUMMARY case=%s leg=%s confirmed=%%d contradicted=%%d cells=%d\\n', vs_n_pass, vs_n_fail))"
          % (case_token, tag, n),
          "if (vs_n_fail > 0) stop(sprintf('VERIFY-FAIL %d cell(s): %s', vs_n_fail, "
          "paste(vs_fail_ids, collapse = ',')))",
          "cat('VERIFY-OK every cell confirmed\\n')", ""]
    return "\n".join(L)


# ---- python -----------------------------------------------------------------

# combined_verdict, the receipts skeleton's own function (verify_receipts_template.py), emitted into
# the python scaffold byte for byte so the scaffold's `--verify` and `port/verify_receipts.py --verify`
# read the two exit statuses by one table; the selftest asserts the twin against the sibling file.
COMBINED_VERDICT_SRC = '''def combined_verdict(pos_exit, neg_exit):
    """The --verify reading of the two single-mode exit statuses: (exit_code, [the three verdict
    lines]). Exit 0 only when the positive mode passed (0) AND the control tripped as designed (1);
    2 when either mode reported inputs not staged; 1 when the positive mode failed; 3 when the
    control did not trip. `port/run_all.py --verify` applies the same table to its two child runs."""
    pos_word = {0: "PASS", 2: "NOT-STAGED"}.get(pos_exit, "FAIL")
    neg_word = {1: "TRIPPED", 2: "NOT-STAGED"}.get(neg_exit, "DEFECT")
    if pos_exit == 0 and neg_exit == 1:
        code = 0
    elif 2 in (pos_exit, neg_exit):
        code = 2
    elif pos_exit != 0:
        code = 1
    else:
        code = 3
    return code, ["VERIFY-POSITIVE %s exit=%d" % (pos_word, pos_exit),
                  "VERIFY-NEGATIVE %s exit=%d" % (neg_word, neg_exit),
                  "VERIFY-COMBINED %s positive=%s negative=%s exit=%d" % ("PASS" if code == 0 else "FAIL", pos_word, neg_word, code)]
'''


def combined_verdict_source(template_path=None):
    """The `combined_verdict` function's text in the receipts skeleton beside this tool (None when
    the file is not there): what COMBINED_VERDICT_SRC must equal."""
    path = template_path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "verify_receipts_template.py")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as fh:
        m = re.search(r"(?ms)^def combined_verdict\(pos_exit, neg_exit\):.*?(?=\n\n\ndef )", fh.read())
    return (m.group(0) + "\n") if m else ""


def emit_python(case_token, tag, cells, uncovered, claims, note, header_lines=()):
    n = len(cells) + len(uncovered)
    L = ["#!/usr/bin/env python3"]
    L += ["# " + l for l in list(header_lines) + _header_lines(case_token, tag, "python3", cells, uncovered, claims, note)]
    L += ["import math, sys", "",
          "# ---- the runner hook: --negative is the in-memory control, --verify runs both modes here ----",
          "vs_args = sys.argv[1:]",
          "if '--verify' in vs_args and '--negative' in vs_args:",
          "    print('usage: python3 %s [--negative | --verify]' % sys.argv[0]); sys.exit(2)",
          "vs_modes = [False, True] if '--verify' in vs_args else ['--negative' in vs_args]",
          "def vs_verdict(ok): return 'CONFIRMED' if ok else 'CONTRADICTED'",
          "def vs_finite(x): return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)",
          "print('VERIFY-START case=%s leg=%s engine=python %%s' %% sys.version.split()[0])" % (
              case_token, tag),
          "", "# ---- handles: got_c<k> is the value THIS leg recomputes for each cell ----"]
    for k, c in enumerate(cells, 1):
        if c.orientation == "nonrunnable":
            L.append("shown_c%d = False   # %s (set True only by an executed check)" % (k, c.value_id))
        else:
            L.append("got_c%d = float('nan')   # %s" % (k, c.value_id))
    L += ["", "# ---- TODO(operator): run the deposit's own producer for this leg here and assign",
          "# every got_c<k> / shown_c<k> above from its result. Never assign a literal; never",
          "# wrap the block in try/except. The producer runs once; the modes below only read.", "",
          "# ---- combined_verdict: the receipts skeleton's (verify_receipts_template.py), the same text ----"]
    L += COMBINED_VERDICT_SRC.rstrip("\n").split("\n")
    L += ["", "",
          "vs_exits = []",
          "for vs_mutate in vs_modes:",
          "    vs_n_pass = 0; vs_n_fail = 0; vs_fail_ids = []",
          "    if len(vs_modes) == 2: print('==== verify: %s ====' % ('negative control (--negative, the mutation in memory)' if vs_mutate else 'positive mode'))",
          "    if vs_mutate: print('NEGATIVE-CONTROL mode: every pin shifted past its tolerance in memory, every blocker flag cleared; every cell must FAIL')"]
    for k, c in enumerate(cells, 1):
        B = ["# " + l for l in _cell_comment(c)]
        if c.orientation == "nonrunnable":
            B += ["print('VERIFY-VALUE %s blocker_shown=%%s' %% repr(shown_c%d))" % (c.value_id, k),   # C10
                  "vs_ok = shown_c%d is True and not vs_mutate   # the control clears the flag" % k,
                  "print('VERIFY-CELL %s %%s status=pin leg=pin:nonrunnable port=- printed=- parsed=- decimals=- "
                  "detail=blocker_shown=%%d' %% (vs_verdict(vs_ok), int(vs_ok)))" % c.value_id]
        else:
            tgt = _printed_target(c)
            if is_range(c.reproduced):
                B += ["vs_lo = %s; vs_hi = %s; vs_tol = %s" % (
                    _num_lit(c.reproduced["min"]), _num_lit(c.reproduced["max"]), _num_lit(c.tol)),
                      "vs_got = got_c%d + ((vs_hi - vs_lo) + 10 * vs_tol if vs_mutate else 0)   # the control's shift" % k,
                      "print('VERIFY-VALUE %s got=%%s' %% repr(vs_got))" % c.value_id,   # C10: the realized value first
                      "vs_pin = vs_finite(vs_got) and (vs_lo - vs_tol <= vs_got <= vs_hi + vs_tol)",
                      "vs_want_str = '[%.17g,%.17g]' % (vs_lo, vs_hi)"]
            else:
                B += ["vs_want = %s; vs_tol = %s" % (_num_lit(c.reproduced), _num_lit(c.tol)),
                      "vs_got = got_c%d + (10 * vs_tol if vs_mutate else 0)   # the control's shift" % k,
                      "print('VERIFY-VALUE %s got=%%s' %% repr(vs_got))" % c.value_id,   # C10: the realized value first
                      "vs_pin = vs_finite(vs_got) and abs(vs_got - vs_want) <= vs_tol",
                      "vs_want_str = '%.17g' % vs_want"]
            if tgt is not None:
                B += ["vs_same = vs_finite(vs_got) and ('%s' %% vs_got) == '%s'" % (_fmt_spec(c.dec), tgt)]
                B += ["vs_ok = vs_pin and %svs_same" % ("not " if c.orientation == "differs" else "")]
            else:
                B += ["vs_same = False   # no parseable printed number: pin only", "vs_ok = vs_pin"]
            B += ["print('VERIFY-CELL %s %%s status=pin leg=pin:%s port=%%.17g printed=%s parsed=%%s decimals=%s "
                  "detail=tol=%%.3g pin=%%d print_same=%%d' %% (vs_verdict(vs_ok), vs_got if vs_finite(vs_got) else "
                  "float('nan'), vs_want_str, vs_tol, int(vs_pin), int(vs_same)))" % (
                      c.value_id, c.orientation, (tgt or "-"), _decimals_field(c, tgt))]
        B += ["if vs_ok: vs_n_pass += 1",
              "else: vs_n_fail += 1; vs_fail_ids.append('%s')" % c.value_id, ""]
        L += ["    " + l if l else "" for l in B]
    for c in uncovered:
        L += ["    print('VERIFY-CELL %s CONTRADICTED status=pin leg=pin:%s port=- printed=- parsed=- decimals=- detail=uncovered=1'); "
              "vs_n_fail += 1; vs_fail_ids.append('%s')" % (c.value_id, c.orientation, c.value_id)]
    L += ["    print('VERIFY-SUMMARY case=%s leg=%s confirmed=%%d contradicted=%%d cells=%d' %% (vs_n_pass, vs_n_fail))"
          % (case_token, tag, n),
          "    if vs_mutate:",
          "        vs_tripped = vs_n_pass == 0 and vs_n_fail == %d" % n,
          "        print('NEGATIVE-CONTROL %s: %d of %d cells failed under the mutation' % "
          "('TRIPPED as designed' if vs_tripped else 'DEFECT (a cell held under the mutation)', vs_n_fail, " + "%d))" % n,
          "        vs_exits.append(1 if vs_tripped else 3)",
          "    else:",
          "        vs_exits.append(0 if vs_n_fail == 0 else 1)",
          "if len(vs_modes) == 2:",
          "    print('==== verify: verdicts ====')",
          "    vs_code, vs_lines = combined_verdict(vs_exits[0], vs_exits[1])",
          "    print('\\n'.join(vs_lines))",
          "    sys.exit(vs_code)",
          "if vs_modes[0]:",
          "    sys.exit(vs_exits[0])",
          "if vs_n_fail > 0:",
          "    raise RuntimeError('VERIFY-FAIL %d cell(s): %s' % (vs_n_fail, ','.join(vs_fail_ids)))",
          "print('VERIFY-OK every cell confirmed')", ""]
    return "\n".join(L)


EMITTERS = {"matlab": (emit_matlab, "m"), "stata": (emit_stata, "do"),
            "r": (emit_r, "R"), "python": (emit_python, "py")}
_COMMENT_MARK = {"matlab": "%", "stata": "*", "r": "#", "python": "#"}
# an emitter's `header_lines`: the lines a scaffold opens with (after a python shebang), each written as a
# comment in the engine's form ahead of the not-executed header; none by default, so that a generated script
# states no copyright and no licence (`gen --header-line` gives them: a licence line of the user's choosing)

# the not-executed header convention (WORKFLOW.md 4): the token `check` keys on and
# `gen` emits, and the lead of the engine-version line that follows it
NOT_EXECUTED_TOKEN = "NOT-EXECUTED:"
VERSIONS_LEAD = "Engine version(s) it is written for:"
# the header forms the not-executed header convention does not use (class `stale_header`): a
# generated block (a line that opens `AUTHORED-NOT-RUN: generated by <generator>`), a hand-written
# narrative carrying the AUTHORED, NOT RUN or AUTHORED-NOT-RUN token, the one-line prose
# "<script> was authored from <source> and has NOT been executed ..."
# and any other authoring clause ("authored from", or a clause naming this tool as the
# script's generator: `gen` writes the not-executed header and names no generator) in the
# leading comment block -- the not-executed header is its two statements (WORKFLOW.md 4). These
# are header forms the not-executed header convention does not use:
# `check` reports each as class `stale_header`, and `fix` rewrites the two mechanical forms (the
# generated block and the one-line prose) into that header, the authoring source kept on a
# neutral `Written by ...` / `Written from ...` line after it, and refuses the others, which are
# rewritten by hand.
_STALE_HEADER_RE = re.compile(r"AUTHORED-NOT-RUN|AUTHORED, NOT RUN|(?i:\bauthored from\b)|"
                              r"(?i:generated by verify_scaffold)")
# the opening line of a generated block, the form `fix` rewrites with its basis line(s) kept
_GENERATED_BLOCK_RE = re.compile(r"AUTHORED-NOT-RUN:\s*generated by\s+\S")
_HEADER_SCAN_LINES = 40          # the fixed window; a longer leading comment block widens it
_HEADER_SCAN_MAX = 400
# the one-line prose form `fix` rewrites: the authoring clause (its source, group `src`, kept on
# the neutral `Written from` line), the not-executed statement, the engine named after "no",
# and the version phrase after "We believe it verifies on genuine"
_PROSE_FORM_RE = re.compile(
    r"^(?:\S+\.\w+\s+)?was authored from (?P<src>.*?)\bhas NOT been executed\b(?:\s+end-to-end)?"
    r"(?:\s+on\s+(?P<eng2>[^.\s][^.]*?))?"
    r"(?:\s*[-\u2013\u2014]+\s*no\s+(?P<clause>[^.]*))?\.?\s*"
    r"(?:(?:We believe it verifies on genuine|It is written for)\s+(?P<ver>.+?))?\s*$")
# the engine vocabulary the prose's "no <...>" clause may name; any other word there
# ("local", "engine", "runtime") names no engine and the extension
# decides, else the line is refused. `C++` and `C` are bounded by lookarounds, not `\b`: no
# word boundary sits between `+` and a space, so `\bC\+\+\b` would backtrack to the bare `C`
# of `no C++ toolchain run`; `C++11` names neither
_ENGINE_WORD_RE = re.compile(r"(?<![\w+])(C\+\+)(?![\w+])|"
                             r"\b(Stata|MATLAB|Octave|Python|Julia|SAS|GAUSS|Mathematica|Fortran|"
                             r"EViews|RATS|SPSS|Ox|AMPL|R)\b|"
                             r"(?<![\w+])(C)(?![\w+])")
_ENGINE_DISPLAY = {"Python": "python3", "MATLAB": "MATLAB / GNU Octave", "Octave": "MATLAB / GNU Octave"}


def _engine_word(text):
    """The first engine-vocabulary word in `text`, else None."""
    m = _ENGINE_WORD_RE.search(text or "")
    return next(g for g in m.groups() if g) if m else None


def _engine_mismatch(engine, versions):
    """The engine the version tokens name when it is not the engine the not-executed line
    states, else None: the invariant every header rewrite asserts (line 1's engine equals
    line 2's). The version tokens are the field ahead of its parenthetical, so a source clause
    naming another engine's leg is not read; a field naming no vocabulary engine (`gfortran
    12`, the operator placeholder) asserts nothing."""
    named = _engine_word(versions.split("(", 1)[0])
    if named is None:
        return None
    canon = _ENGINE_DISPLAY.get(named, named)
    return None if canon == _ENGINE_DISPLAY.get(engine, engine) else canon


# the version line (WORKFLOW.md 4): an engine name and version only (an edition
# token such as MP or SE is part of the version), the version the script's own `version`
# statement pins where it has one; no provenance, run claim, or source; a package or toolbox the
# script needs is stated on the execution record's `Original:` line, never here. `fix` keeps the
# leading engine-and-version tokens and drops the parenthetical,
# and refuses a phrase carrying a run claim or a provenance / authoring-source pattern -- that
# header is a hand's, since the tool cannot tell whose run the phrase describes
_VERSION_PLACEHOLDER = "TODO(operator) <engine + version>"
_VERSION_NARRATIVE_RE = re.compile(
    r"(?i)(?:\b(?:re-?ran|ran|re-?runs?|(?:was|were|been|be|is|are|has been|have been)\s+(?:\w+\s+){0,2}run|"
    r"running it|reproduces?|executed|execution|exit(?:ed)?|verified on|transcripts?|licen[cs]e|receipts?|"
    r"the port|python port|numpy port|ledger)\b|findings\.md|port/|card/)")
# the run-claim vocabulary is adverb-tolerant (`were originally run`, `has been successfully run`,
# `is written to run`) and names the indirect forms too (`running it under 17 reproduces`,
# `verified on a second machine`, `the transcript is in logs/`); its hit count is a lower
# bound, as any vocabulary's is
# a package / toolbox requirement welded to the version tokens ("Stata 14 or later with reghdfe",
# "MATLAB running Dynare", "Python 3 with pandas"): a real run requirement that is not a version,
# so it is neither dropped nor kept on the version line -- class `version_field_requirement`,
# refused to a hand rather than deleted (a requirement belongs on the execution record's `Original:` line)
# the requirement is read on the WHOLE phrase, whatever separator carries it (`with`, `,` `;` a
# dash, a parenthetical): a requirement verb followed by a package-like object -- not by an
# article, an engine word, a version word or a deposit-fact object (`data`, `files`, `logs`, `tables`)
# a platform or environment clause is not a package: "running under macOS", "running on Windows",
# "with Windows 11", "using Linux", "headless", "Unicode-capable", "64-bit" settle to the bare version
_PLATFORM_STOP = (r"under|on|in|Windows|macOS|Mac|OS|OSX|Linux|Ubuntu|Debian|WSL|Unix|POSIX|headless|Unicode|"
                  r"Unicode-capable|\d\d-bit|x86|x86_64|amd64|arm64|Apple|Intel|GUI|console|batch|interactive|"
                  r"desktop|server|cluster|HPC|SLURM|a\s+headless")
_REQ_STOP = (r"(?:" + _PLATFORM_STOP + r"|the|no|not|only|neither|a|an|its|any|all|this|that|these|those|each|either|some|such|which|it|"
             r"them|both|version|versions|release|releases|number|numbers|at|nothing|arithmetic|exact-rational|"
             r"double-precision|base|areg|areg/cluster|xi|bstrap|simulate|simulate/bstat|author-run|"
             r"two-argument|whatever|whichever|classical|reference|matrix|small|graphics|extension|hard-coded|"
             r"stripped|xls|logistic|codebook|confidential|rebuilt|restricted|pre-stata-\d+|shipped|current|modern|"
             r"native|licensed|genuine|full|standard|default|matching|identical|exact|explicit|separate|equal|"
             r"comparable|scalar|scalars|file|files|data|code|scripts?|logs?|receipts?|values?|tables?|figures?|"
             r"cells?|checks?|floating|double|integer|string|numeric|rational|precision|"
             r"Stata\d*|StataMP|Stata/SE|Stata/MP|MATLAB|Matlab|Octave|R|Python|python3|Julia|SAS|GAUSS|Fortran|"
             r"EViews|RATS|SPSS|Ox|Mathematica|gcc|g\+\+|gfortran)")
# the OBJECT decides, never the noun after it: a package the lexicon knows is a requirement whatever
# follows (`with reghdfe estimates`, `requires estout tables`, `with pandas data`); a built-in, an
# option word or a data word is no requirement (`with aweight/sureg conventions`, `with the small
# option`, `with the rebuilt sample` -- their objects are _REQ_STOP words or Stata built-ins); an
# UNKNOWN object is a requirement, a hand's, whatever noun follows -- `requires barpkg data` is
# refused, never settled as written, and `(with foopkg tables)` is refused, its parenthetical never
# dropped silently on the noun alone
# package names a version line may carry as a requirement (Stata SSC / MATLAB toolboxes / R / python /
# Julia packages)
_PACKAGE_LEXICON = re.compile(
    r"(?i)^(?:reghdfe|ivreghdfe|ivreg2|xtivreg2|estout|esttab|outreg2?|boottest|ftools|psmatch2|rdrobust|xtscc|winsor2?|"
    r"coefplot|kmatch|moremata|vselect|cmp|cme|acreg|synth|synth_runner|did_multiplegt|csdid|eventdd|reg2hdfe|"
    r"leebounds|biprobittreat|texdoc|gtools|egenmore|xml_tab|xtabond2|weakivtest|ranktest|ivpoisson|"
    r"compecon|dynare|dlyap|knitro|gsl|nag|cvx|yalmip|pandas|numpy|scipy|statsmodels|linearmodels|"
    r"pyfixest|haven|fixest|lfe|data\.table|readxl|glmnet|synthdid|sandwich|lmtest|plm|readstattables\.jl|"
    r"csv\.jl|dataframes\.jl|jump|readstat|gensys)(?:\.jl|\.ado|\.m)?$")
# NOT in the lexicon: Stata built-ins (`sem`, `tabi`, `cii`, `mata`, `ssc`, `center`) -- a built-in is
# no requirement; a clause naming one is the clause rule's, not this class
_STATA_BUILTIN_RE = re.compile(r"(?i)^(?:sem|gsem|tabi|cii|ci|mata|ssc|center|regress|reg|ivregress|xtreg|areg|logit|probit|"
                               r"poisson|bootstrap|permute|simulate|margins|mixed|svy|sureg|reg3|nl|ml|gmm|teffects|xtabond|"
                               r"heckman|qreg|streg|stcox|arima|var|vec|glm|mlogit|ologit|oprobit|clogit|merge|collapse|reshape|"
                               r"[afip]weights?|robust)$")   # each word here has a selftest probe
_VERSION_REQUIREMENT_RE = re.compile(r"(?i)\b(?:requires?|needs?|depends on|with|running|using|plus)\s+(?:the\s+)?"
                                     r"(?:SSC\s+(?=[A-Za-z]))?"    # `needs SSC biprobittreat`: the package after the SSC prefix is the object
                                     r"(?!(?:" + _REQ_STOP + r")(?![\w+./-]))(?P<pkg>[A-Za-z][\w.+/-]*(?:\s+[Tt]oolbox)?)"
                                     r"(?![\w.+/-])")


def _requirement_match(phrase):
    """The requirement clause in `phrase`, else None: a requirement verb followed by a package-like
    object -- a name the lexicon knows (any part of an `a/b/c` list) whatever noun follows it, or
    an unknown object whatever noun follows it (a hand decides). A Stata built-in, an option word
    or a data word (`with sem`, `using mata`, `with aweight/sureg conventions`) is no requirement:
    the clause is the clause rule's."""
    for m in _VERSION_REQUIREMENT_RE.finditer(phrase):
        obj = m.group("pkg")
        parts = [p for p in re.split(r"[/+]|\s+", obj) if p]
        if any(_PACKAGE_LEXICON.match(p) for p in parts) or "toolbox" in obj.lower():
            return m
        if parts and all(_STATA_BUILTIN_RE.match(p) or re.match(r"(?i)^(?:" + _REQ_STOP + r")$", p) for p in parts):
            continue                                   # built-ins, option words, data words: no requirement
        return m                                       # an unknown object is a requirement, a hand's, whatever noun follows
    return None
# a source clause or a remark about the version statement inside the tokens themselves
_VERSION_SOURCE_RE = re.compile(r"(?i)\b(?:per|according|readme|package|deposit|declares?|pins?|statement|line|"
                                r"without|under)\b")
# toolchain words the version tokens may open with when the engine is a compiled language: the
# compiler IS the engine's version pin there, so the settled line reads `<engine> <compiler>
# <version>` (line 1's engine prepended when the tokens name none)
_TOOLCHAIN_WORD_RE = re.compile(r"(?<![\w+])(?:gcc|g\+\+|gfortran|ifort|ifx|clang|nvfortran|flang)(?![\w+])")
# the STATEMENT form only: `version N` (optionally `, user`) alone on its code line. A prefix
# command -- `version 8: reg ...` -- runs one command under that version's semantics and says
# nothing about the script's requirement, so it is neither a pin nor a floor;
# under `#delimit ;` the statement ends in `;` (`version 13;`): the same statement form, still no colon
_STATA_VERSION_PIN_RE = re.compile(r"^\s*version\s+(\d+(?:\.\d+)?)\s*(?:,\s*user\s*)?;?\s*$")


def _stata_version_pin(code):
    """The version a Stata script's own first `version N` STATEMENT pins (code lines, comments
    cut; a `version N:` prefix command is not a statement and is ignored), else None."""
    for c, _ln in code:
        m = _STATA_VERSION_PIN_RE.match(c)
        if m:
            return m.group(1)
    return None


# a clause word inside the tokens themselves (no parenthetical to drop): a few words that are not
# engine-and-version. `or later` / `or above` / `or higher` / `or newer` and the bare `MATLAB or
# GNU Octave` pair are not clauses
_VERSION_CLAUSE_RE = re.compile(r"(?i)\b(?:with|without|for|under|using|per|via|from|at|on|in|by|as|except|but|because|"
                                r"since|where|which|when|while|if|that|the|this|its|their)\b")
# a platform tail (`Stata 15.1 for Windows`, `MATLAB R2019b on Windows 10`) or a compiler tail
# (`C built with g++`) is not a clause the rule above refuses: both settle as written (the module
# docstring's version-line rules document both as settling)
_VERSION_TAIL_OK_RE = re.compile(r"(?i)\b(?:for|on|under|in|with|within)\s+(?:the\s+|a\s+)?(?:" + _PLATFORM_STOP + r")(?![\w-])"
                                 r"|\b(?:built|compiled|linked)\s+(?:with|by|using|under)\s+" + _TOOLCHAIN_WORD_RE.pattern)
# the two-engine form (WORKFLOW.md 4): a script that needs two engines names both on the version
# line, the engine that runs it first, separated by a slash --
# `<engine> <version> / <engine> <version>`. `fix` writes it from any separator (`,` `;` ` or `
# ` and ` `/`) and KEEPS each clause's version as written, floor included (`Stata 14 or later / R
# 4.x`). `check` reports a two-engine line not in that form (class
# `version_field_two_engines`, a rewrite) and a first engine that is not the engine line 1 names
# (`header_engine_mismatch`)
_TWO_ENGINE_VERSION_RE = re.compile(r"(?<![\w.])(R20\d\d[ab]|\d+(?:\.(?:\d+|x))*[a-z]?)\+?")


def _engine_clauses(head):
    """[(engine text, version | None)] for each clause of `head` that names an engine, when there
    are two or more, else None: the raw parse behind the two-engine class. The engine text is the
    clause up to its version token (`GNU Octave 3.0 or above` -> `GNU Octave`, `3.0 or above`); a
    clause with no version keeps its engine text alone."""
    # `or` / `and` separate two engines only when a floor word does not follow: `7.0 or above`,
    # `13 or later`, `9 and later` are one clause's version, not a second engine
    clauses = [c.strip() for c in re.split(r"\s*;\s*|\s*,\s*|\s+(?:or|and)\s+(?!above\b|later\b|higher\b|newer\b|"
                                           r"above,|later,)|\s+/\s+|\s*\|\s*", head) if c.strip()]   # `|` separates two engines too
    out = []
    for c in clauses:
        if not _engine_word(c):
            continue
        m = _TWO_ENGINE_VERSION_RE.search(c)
        if not m:
            eng, ver = c.strip(), None
        else:
            eng = c[:m.start()].strip()
            ver = c[m.start():].strip()          # the version AS WRITTEN, its floor kept ("14 or later", "7.0+")
        if not eng or not _engine_word(eng):
            return None
        out.append((eng, ver))
    if len(out) < 2:
        return None
    return out


def _two_engine_clauses(head):
    """The clauses of `head` when it names two or more DISTINCT engines, with or without a version
    on either (`MATLAB R2021a or GNU Octave`, the bare `MATLAB or GNU Octave`), else None. One
    engine at two versions (`R 4.1 or R 4.2`, `Stata 14 or Stata 15`) is not this class: see
    _one_engine_versions."""
    out = _engine_clauses(head)
    if out is None or len({_engine_word(e) for e, _v in out}) < 2:
        return None
    return out


def _one_engine_versions(head):
    """True when `head` names ONE engine at two or more versions, each clause versioned
    (`R 4.1 or R 4.2`, `Stata 16.1, Stata 17`): settled as written, never the two-engine form."""
    out = _engine_clauses(head)
    return bool(out) and len({_engine_word(e) for e, _v in out}) == 1 and all(v for _e, v in out)


def _two_engine_form(head, engine_name):
    """The settled two-engine line for `head` in the field's own order (the hand put the engine
    that runs the script first; a first engine that is not line 1's is a mismatch, not a
    reorder), else None when `head` is not a two-engine line."""
    parts = _two_engine_clauses(head)
    if parts is None:
        return None
    return " / ".join(e + (" " + v if v else "") for e, v in parts)


def _two_engine_first_word(field):
    """The first engine word of a two-engine version line, else None."""
    parts = _two_engine_clauses(re.split(r"\s*\(", field, maxsplit=1)[0])
    return _engine_word(parts[0][0]) if parts else None


_STATA_TOKENS_RE = re.compile(r"^(Stata(?:/(?:MP|SE|IC|BE))?)\s*(\d+(?:\.\d+)?)?\s*((?:MP|SE|IC|BE)\b)?", re.I)
# an edition token is part of the version and stays, written without parentheses (WORKFLOW.md 4:
# the bar is on content, not punctuation) -- `Stata 17 (MP)` reads `Stata 17 MP`; a MATLAB update
# level is a version detail of the same kind, so `MATLAB R2021a (R2021a Update 3)` reads `MATLAB
# R2021a Update 3` (the repeated release inside the parentheses dropped)
_EDITION_PAREN_RE = re.compile(r"\s*\((?:R20\d\d[ab]\s+)?(MP|SE|IC|BE|Update \d+)\)")


def _normalise_editions(field):
    """The field with an edition token's parentheses removed: `Stata 17 (MP)` -> `Stata 17 MP`,
    `MATLAB R2021a (R2021a Update 3)` -> `MATLAB R2021a Update 3`."""
    return _EDITION_PAREN_RE.sub(r" \1", field)


_VERSION_FLOOR_RE = re.compile(r"(?i)\b(?:or (?:later|higher|above|newer)|and later)\b|\d\+")


def _apply_version_pin(tokens, pin):
    """The Stata tokens with the script's own pinned version in place of theirs, the edition
    token kept: "Stata 18 SE" + 16 -> "Stata 16 SE", "Stata/MP 17" -> "Stata/MP 16", "Stata 13 or
    later" + 16 -> "Stata 16", "Stata" -> "Stata 16". A FLOOR the field already states is kept
    when the pin agrees with it ("Stata 11 or later" + `version 11` stays as written). Applied by the caller only after the mismatch gate has passed on the
    pre-pin tokens: a pin never manufactures an engine-and-version pair no line of the file
    states."""
    m = _STATA_TOKENS_RE.match(tokens)
    if not m:
        return tokens
    if m.group(2) == pin and _VERSION_FLOOR_RE.search(tokens):
        return tokens                     # the pin confirms the field's own floor: keep it as written
    return "%s %s%s" % (m.group(1), pin, (" " + m.group(3)) if m.group(3) else "")


def _settle_version_field(field, engine_name):
    """-> (settled field, None, None) or (None, reason, class). The settled field is the
    engine-and-version tokens ahead of the parenthetical (or of a `;` / dash clause), line 1's
    engine prepended when the tokens open with a compiler (the compiler is the version pin of a
    compiled language); an engine name alone is compliant when nothing pins a version; the
    operator placeholder and an empty field pass through. The script's own pin is NOT applied
    here (see _apply_version_pin: it follows the mismatch gate). Refused (class
    `version_field_narrative`): a phrase carrying a run claim or provenance pattern, tokens
    carrying a source clause or a remark, tokens naming no engine, toolchain or version, or a
    sentence; refused (class `version_field_requirement`): a package or toolbox requirement
    welded to the tokens."""
    f = _normalise_editions(field.strip().rstrip(".").strip())
    if f == _VERSION_PLACEHOLDER:
        return f, None, None
    if not f:                                        # an empty settled field is impossible: refused, a hand's
        return None, "is empty: names no engine or version", "version_field_narrative"
    # a `:` (followed by a space) introduces the field's evidence clause the way `;` does --
    # `Stata 14 or later: the deposit's data files are release-118 .dta files` -> `Stata 14 or later`
    tokens = re.split(r"\s*\(|\s*;|:\s|\s+[-–—]+\s+", f, maxsplit=1)[0]
    tokens = re.sub(r"[\s,;:.\-]+$", "", tokens).strip()
    if not tokens:
        return None, "names no engine or version ahead of its clause (%r)" % f[:40], "version_field_narrative"
    m = _requirement_match(f)                       # the WHOLE phrase, before any split, before the run patterns
    if m:
        return None, ("carries a package or toolbox requirement (%r): it belongs on the execution record's "
                      "`Original:` line, never in the header (WORKFLOW.md 4)" % m.group(0)), "version_field_requirement"
    m = _VERSION_NARRATIVE_RE.search(f)
    if m:
        return None, "carries a run claim or provenance pattern (%r)" % m.group(0), "version_field_narrative"
    if not tokens:
        return None, "names no engine or version ahead of its parenthetical", "version_field_narrative"
    head = re.split(r"\s*\(|:\s", f, maxsplit=1)[0]          # the whole field ahead of the parenthetical or a colon clause: a `;` may separate two engines
    two = _two_engine_form(head, engine_name)
    if two is not None:
        return two, None, None                           # the two-engine slash form (WORKFLOW.md 4)
    if _one_engine_versions(head):                       # one engine at two versions: kept as written
        return re.sub(r"[\s,;:.\-]+$", "", head).strip(), None, None
    m = _VERSION_SOURCE_RE.search(tokens)
    if m:
        return None, "carries a source clause or a remark in its tokens (%r)" % tokens[:60], "version_field_narrative"
    if len(tokens.split()) > 8:
        return None, "opens with a sentence, not an engine name and version (%r)" % tokens[:40], "version_field_narrative"
    if not (_engine_word(tokens) or _TOOLCHAIN_WORD_RE.search(tokens) or re.search(r"\d", tokens)):
        return None, "names no engine or version ahead of its parenthetical (%r)" % tokens[:40], "version_field_narrative"
    # an unparenthesised clause of a few words after the version tokens ("Stata 15 with the rebuilt
    # sample", "R 4.1 for the helper script") is neither a requirement nor a run claim, but section 4
    # is engine-and-version only: refused as narrative rather than settled with the clause kept
    if _VERSION_CLAUSE_RE.search(tokens) and not _TOOLCHAIN_WORD_RE.match(tokens) and not _VERSION_TAIL_OK_RE.search(tokens):
        return None, "carries a clause after the version tokens (%r)" % tokens[:60], "version_field_narrative"
    if _TOOLCHAIN_WORD_RE.match(tokens) and not _engine_word(tokens):
        if not engine_name or engine_name == "the original engine":
            # a compiler names no engine by itself and line 1 gave none the tool can read
            return None, ("names a compiler (%r) and line 1 names no engine the tool can read, so the engine "
                          "the compiler serves cannot be settled" % tokens[:40]), "version_field_narrative"
        tokens = tokens.split(" / ", 1)[0].strip()
        if not re.search(r"\d", tokens):     # a bare compiler name is no version: the engine alone
            tokens = engine_name
        else:
            tokens = "%s %s" % (engine_name, tokens)
    return tokens, None, None
# a header line that ends a generated block's basis / versions continuations: the Run-from line
# in either phrasing, the contract paragraph, the case / claims / cells lines
_HEADER_STOP_RE = re.compile(r"^(?:Run (?:it )?from\b|Contract:|case:|claims:|cells in this leg:|VERIFY-)")
# a header line that opens another field, in any case: never a continuation of the version line's
# parenthetical (the wrap-join stops here and, the parenthetical still open, refuses -- it never
# deletes a line that does not belong to the field)
_HEADER_LEAD_RE = re.compile(r"(?i)^(?:Run\b|Contract:|Case\b|Claims?\b|Cells\b|VERIFY-|History:|BUILD NOTE|Usage\b|"
                             r"NOT-EXECUTED:|Engine version|aea:|zenodo:|doi:|Written by|Written from|Finding:|Exhibit:|"
                             r"Pair table)")
_FIELD_WRAP_MAX = 4                # a version line wraps over at most this many continuation lines
_ENGINE_NAME_BY_EXT = {".do": "Stata", ".m": "MATLAB / GNU Octave", ".r": "R", ".py": "python3",
                       ".f90": "Fortran", ".f": "Fortran", ".gss": "GAUSS", ".wl": "Mathematica",
                       ".nb": "Mathematica", ".jl": "Julia", ".sas": "SAS", ".c": "C", ".cpp": "C++",
                       ".prg": "EViews", ".ox": "Ox", ".sps": "SPSS", ".run": "AMPL"}
# .prg is also the RATS extension: RATS sits in the vocabulary so a .prg program whose clause
# names RATS states RATS, not the extension's EViews. `.run` maps to AMPL (an AMPL command
# script), AMPL sitting in the vocabulary so a clause naming another engine still wins over the
# extension


_COMMENT_MARKS = {"python": r"#", "r": r"#", "stata": r"\*|//|/\*", "matlab": r"%|//",
                  "generic": r"%|\*|#|//|!|;|/\*|\(\*"}
# a mark one extension adds to its engine's set: the EViews `'` on a .prg program -- a string
# delimiter everywhere else, so it is never a mark on another extension
_COMMENT_MARKS_BY_EXT = {".prg": r"'|" + _COMMENT_MARKS["generic"]}


def _marks(engine, ext=""):
    """The comment-mark alternation the header scan reads for this engine and extension."""
    return _COMMENT_MARKS_BY_EXT.get(ext) or _COMMENT_MARKS.get(engine, _COMMENT_MARKS["generic"])


def _comment_text(line, engine, ext=""):
    """The text of a comment-only line with its comment mark(s) stripped, else None. The
    marks are the engine's own (python / R: `#`; Stata: `*`, `//`, `/*`; MATLAB: `%`, `//`;
    generic: every mark; a .prg program adds the EViews `'`), so a `*`-led bullet inside a
    python or R docstring is not a comment."""
    t = line.strip()
    m = re.match(r"^(?:%s)+\s?(.*?)\s*(?:\*/|\*\))?$" % _marks(engine, ext), t)
    if not m or (engine == "python" and t.startswith("#!")):
        return None
    return m.group(1)


# the block-comment openers an engine's mark set carries, with their closers
_BLOCK_OPENERS = (("/*", r"/\*", "*/"), ("(*", r"\(\*", "*)"))


def _comment_texts(lines, engine, ext="", limit=None):
    """[(text, kind)] per line for the header scan, block-comment aware: `text` is the
    comment text (None on a code line) and `kind` says where it sits -- "line" (a line behind
    its own mark), "self-closed" (a block comment that closes on its own line), "open" (a
    block opener whose comment runs on), "body" (an unmarked or `*`-led line inside an open
    block comment: comment text with no mark of its own), "close" (the line that closes the
    block, its closer last) or "close-mid" (the closer mid-line; what follows is code)."""
    openers = [(o, c) for o, pat, c in _BLOCK_OPENERS if pat in _marks(engine, ext)]
    out, closer = [], None
    for line in lines[:limit]:
        t = line.strip()
        if closer is not None:                            # inside an open block comment
            k = t.find(closer)
            if k < 0:
                text = _comment_text(line, engine, ext)
                out.append((t if text is None else text, "body"))
                continue
            head = t[:k]
            text = _comment_text(head, engine, ext)
            out.append((head.strip() if text is None else text, "close" if t.endswith(closer) else "close-mid"))
            closer = None
            continue
        text = _comment_text(line, engine, ext)
        kind = None if text is None else "line"
        if text is not None:
            for o, c in openers:
                if not t.startswith(o):
                    continue
                if len(t) >= len(o) + len(c) and t.endswith(c):
                    kind = "self-closed"
                elif c in t[len(o):]:
                    kind = "closed-mid"
                else:
                    kind, closer = "open", c
                break
        out.append((text, kind))
    return out


def _header_window(lines, engine, ext=""):
    """The number of leading lines the header scans: the leading run of comment and blank
    lines (a license block ahead of the header included; the body of an open block comment
    counted), never fewer than _HEADER_SCAN_LINES, capped at _HEADER_SCAN_MAX."""
    k = 0
    texts = _comment_texts(lines, engine, ext, _HEADER_SCAN_MAX)
    while k < len(texts) and (
            not lines[k].strip() or texts[k][0] is not None
            or (engine == "python" and lines[k].startswith("#!"))):
        k += 1
    return min(len(lines), max(_HEADER_SCAN_LINES, k))


def stale_header_scan(raw, engine, ext=""):
    """[(line_no, detail)] for the authored-not-run header forms (class `stale_header`) in the
    leading comment block (see _header_window): one hit per comment line carrying a generator's
    AUTHORED-NOT-RUN token, the AUTHORED, NOT RUN narrative, an "authored from" clause or a
    clause naming this tool as the generator. `ext` is the scaffold's extension (its own marks);
    the body lines of an open block comment are comment text."""
    hits = []
    lines = raw.split("\n")
    for i, (text, _kind) in enumerate(_comment_texts(lines, engine, ext, _header_window(lines, engine, ext)), 1):
        if text is None:
            continue
        m = _STALE_HEADER_RE.search(text)
        if not m:
            continue
        if _GENERATED_BLOCK_RE.match(text):
            form = "a generated authored-not-run block (fix rewrites it)"
        elif m.group(0).startswith("AUTHORED"):
            form = "an authoring narrative (fix refuses it: a hand's rewrite)"
        elif re.search(r"(?i)\bexecuted on\b", text) and not re.search(r"(?i)\bnot (?:been )?executed", text):
            form = "an authoring clause on an executed script (fix refuses it: delete it by hand)"
        elif _PROSE_FORM_RE.match(text.strip()):
            form = "the one-line prose form (fix rewrites it)"
        else:
            form = "an authoring clause (fix refuses it: a hand's rewrite)"
        hits.append((i, "%s (%r): the not-executed header convention (WORKFLOW.md 4) is two "
                        "statements, a %s line and the engine version(s) line"
                     % (form, m.group(0), NOT_EXECUTED_TOKEN)))
    return hits


def count_cell_lines(text, engine):
    """VERIFY-CELL verdict lines on code lines (comment lines excluded)."""
    mark = _COMMENT_MARK.get(engine, "#")
    return sum(1 for l in text.splitlines()
               if "VERIFY-CELL " in l and not l.lstrip().startswith(mark))


# --------------------------------------------------------------------------
# gen
# --------------------------------------------------------------------------

def _parse_claim_args(items):
    out = {}
    for it in items or []:
        m = re.match(r"^(rd|nr)=(.*)$", it.strip())
        if not m:
            raise Refusal("--claim takes rd=<section> or nr=<section>, got %r" % it)
        out[m.group(1)] = m.group(2).strip()
    return out


def cmd_cells(args):
    claims = resolve_claims(args.case_dir, _parse_claim_args(args.claim))
    cells, diag = claim_cells(args.case_dir, claims, rel=args.rel, context=args.context)
    print("VERIFY-CELLS case=%s rd=%s nr=%s rd_class_total=%d nr_class_total=%d claim_cells=%d "
          "rounding_rule=%s" % (os.path.basename(os.path.abspath(args.case_dir)),
                                claims["rd"] or "none", claims["nr"] or "none",
                                diag["rd_class_total"], diag["nr_class_total"], len(cells),
                                rounding_rule_source()))
    for c in cells:
        print("  %-10s %-12s %-40s section=%s page=%s reproduced=%s printed=%r dec=%s tol=%s" % (
            c.claim, c.orientation, c.value_id, c.section, c.page,
            json.dumps(c.reproduced), c.printed, c.dec,
            None if c.tol is None else "%.3g" % c.tol))
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({"claims": claims, "diag": diag, "cells": [c.as_dict() for c in cells]},
                      fh, indent=1)
    return 0


def plan_scaffolds(case_dir, claims, engines, legs_path=None, rel=DEFAULT_REL, context=False,
                   case_token=None, allow_uncovered=False, header_lines=()):
    """Returns (plans, cells, diag, uncovered): plans = [(filename, engine, text)]. `header_lines` are
    the lines every scaffold opens with, each written as a comment (none by default); a line holding a
    line break is refused."""
    header_lines = list(header_lines or ())
    for h in header_lines:
        if not isinstance(h, str) or (h and h.splitlines() != [h]):
            raise Refusal("header line %r holds a line break (or is not text): give each line as its own "
                          "--header-line" % (h,))
    cells, diag = claim_cells(case_dir, claims, rel=rel, context=context)
    token = case_token or os.path.basename(os.path.abspath(case_dir))
    claim_only = [c for c in cells if c.claim != "context"]
    if not claim_only and (claims["rd"] or claims["nr"]) and diag["rd_bound_prints"]:
        vid, aid, pub = diag["rd_bound_prints"][0]
        kind = _print_kind(pub)
        raise Refusal("VERIFY-COVERAGE the booked claims (rd=%s nr=%s) have no cell to pin: the earliest "
                         "run-difference appearance in the booked section is %s (value %r at %r, published %r), "
                         "which states a number to the class -- C1 / C2 hold and the ledger derives the booked "
                         "section, as the validator reads them: C1 / C2 refuse only where no class member states "
                         "a number in the booked section -- but states no single value for a scaffold to pin "
                         "(the print reader reads a bound, an interval, a range or a number word as no value; the "
                         "ledger's bound leg, not a scaffold, is the check of a bound print): nothing to scaffold" % (
                             claims["rd"] or "none", claims["nr"] or "none", kind, vid, aid, pub))
    if not claim_only and (claims["rd"] or claims["nr"]):
        raise Refusal("VERIFY-COVERAGE the booked claims (rd=%s nr=%s) have no cell in the ledger "
                         "(rd class %d, nr class %d member rows in the ledger, none with an appearance stating a "
                         "number in the booked section -- what C1 / C2 check, reading `no class member` where no "
                         "appearance of a member states a number): nothing to scaffold -- "
                         "the ledger does not derive the claim (WORKFLOW.md 7.2: a cell the ledger does "
                         "not derive is never filled from findings.md; the ledger validator refuses the "
                         "card on three checks: C1 / C2 where earliest_nonrunnable / earliest_rundifference "
                         "is booked in a section that is not the earliest class member's in the ledger, "
                         "read from the ledger alone (no member, or the earliest in another section); S21 "
                         "where the booked cell is not what the chain function derives from the ledger "
                         "(`none` where it holds no member, else the earliest member's section); S20 where "
                         "a dependent cell beside it (`_published_rounded`, `_alternative_full`) is filled "
                         "while the ledger holds no member at all, so the chain derives nothing for it -- "
                         "with a member in another section S21 names the derived value instead -- and S20 "
                         "on the booked earliest cell itself, with no S21, where the ledger holds no "
                         "appearances at all: the chain then derives nothing for it, not `none`)" % (
                             claims["rd"] or "none", claims["nr"] or "none",
                             diag["rd_class_total"], diag["nr_class_total"]))
    if not cells:
        raise Refusal("no claim booked (rd=none, nr=none) and no context cells: nothing to scaffold")
    if legs_path:
        legs, uncovered = load_legs(legs_path, cells, engines)
        multi = len({t for t, _, _, _, _ in legs}) > 1
    else:
        legs = [("main", e, None, list(cells), "") for e in engines]
        uncovered, multi = [], False
    if uncovered and not allow_uncovered:
        raise Refusal("VERIFY-COVERAGE %d claim cell(s) assigned to no leg: %s (add them to a leg "
                         "in the legs file, or pass --allow-uncovered to emit failing stubs)" % (
                             len(uncovered), [c.value_id for c in uncovered]))
    # everything that lands inside a format string or a quoted literal must be a bare token
    _require_safe("case token", token)
    for c in cells:
        _require_safe("value_id", c.value_id)
    plans = []
    for tag, eng, script, leg_cells, lnote in legs:
        emit, ext = EMITTERS[eng]
        fname = script or ("verify_%s.%s" % (tag, ext) if multi else "verify.%s" % ext)
        if not re.match(r"^[A-Za-z0-9_.-]+$", fname):
            raise Refusal("leg %r: script name %r must be a bare file name" % (tag, fname))
        plans.append((fname, eng, emit(token, tag, leg_cells, uncovered, claims, lnote, header_lines=header_lines)))
    return plans, cells, diag, uncovered


def cmd_gen(args):
    claims = resolve_claims(args.case_dir, _parse_claim_args(args.claim))
    engines = list(dict.fromkeys(args.engine))
    plans, cells, diag, uncovered = plan_scaffolds(
        args.case_dir, claims, engines, legs_path=args.legs, rel=args.rel, context=args.context,
        case_token=args.case_token, allow_uncovered=args.allow_uncovered, header_lines=args.header_line or ())
    out_dir = args.out or os.path.join(args.case_dir, "original")
    print("VERIFY-GEN case=%s rd=%s nr=%s claim_cells=%d context_cells=%d uncovered=%d legs=%d "
          "engines=%s out=%s%s" % (
              os.path.basename(os.path.abspath(args.case_dir)), claims["rd"] or "none",
              claims["nr"] or "none", sum(1 for c in cells if c.claim != "context"),
              sum(1 for c in cells if c.claim == "context"), len(uncovered),
              len({p[0] for p in plans}), ",".join(engines), out_dir,
              " (dry-run: nothing written)" if args.dry_run else ""))
    for fname, eng, text in plans:
        path = os.path.join(out_dir, fname)
        n_cells = count_cell_lines(text, eng)
        print("  %s engine=%s bytes=%d cell_lines=%d%s" % (
            fname, eng, len(text.encode("utf-8")), n_cells,
            " exists=1 (would overwrite; refused without --force)" if os.path.exists(path) else ""))
        if args.dry_run:
            continue
        if os.path.exists(path) and not args.force:
            raise Refusal("refusing to overwrite %s (pass --force)" % path)
        os.makedirs(out_dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    return 0


# --------------------------------------------------------------------------
# check -- audit an existing hand-written scaffold
# --------------------------------------------------------------------------

_ENGINE_BY_EXT = {".m": "matlab", ".do": "stata", ".r": "r", ".py": "python", ".jl": "generic"}
_CMP_TOKEN = re.compile(r"\bassert\b|==|<=|>=|(?<![<>=!])[<>](?!=)|\bisequal|\bstrcmp|\ball\.equal|"
                        r"\bstopifnot|\bidentical\(|VERIFY-CELL|PASS|FAIL|CONFIRMED|CONTRADICTED", re.I)
# a numeric literal in code: leading-dot forms (`.243`) count; a `-` directly after `)`, `]` or a
# word character is a binary minus (so `r(2)-1.12` yields +1.12 and `(-1.12)` yields -1.12); a
# number inside a format spec (`%.17g`, `%21.0g`) is not a literal
_NUM_LIT = re.compile(r"(?<![\w.)\]%])[-−]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?(?![\w.])")
# a decimal literal: `0.317`, `.317`, `1.5e-3`, and the bare-mantissa exponent forms `1e-2` /
# `5e-3` (`round(x, 2) == 1e-2` is the same exact double equality as `== 0.01`)
_DEC_LIT = r"[-−+]?(?:(?:\d+\.\d+|\.\d+)(?:[eE][-+]?\d+)?|\d+[eE][-+]?\d+)"
_ANY_LIT = r"[-−+]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][-+]?\d+)?"
# literal-only arithmetic: `^` (Stata / MATLAB / R power) and `**` (python) included, so `6^7`
# and `0.5*10^-3` evaluate; the right-hand side is the WHOLE literal expression up to the next
# non-arithmetic character (`< 0.0005 + 1e-12` is 0.0005 + 1e-12, not 0.0005)
_LIT_ARITH = r"[-−+*/^().\d\s eE]+"
_UNSAT_PATTERNS = [
    # abs(<literal arithmetic> - <literal arithmetic>) <|<= <literal arithmetic>
    re.compile(r"abs\s*\(\s*(?P<a>" + _LIT_ARITH + r"?)\s*\)\s*(?P<op><=|<)\s*"
               r"(?P<t>" + _LIT_ARITH + r")"),
    # <literal arithmetic> == <literal arithmetic>   (both sides literal)
    re.compile(r"(?<![\w.^*])(?P<a>" + _LIT_ARITH + r"?)\s*==\s*(?P<t>" + _LIT_ARITH + r")"),
]
# exact double equality on a rounded value, in either order:
#   round(x, 0.001) == .317      0.317 == round(x, 0.001)      floor(x*10)/10 == 8.3
_ROUND_CALL = r"\b(?:round|floor|ceil|fix|trunc|int)\s*\(.*?\)(?:\s*/\s*[\d.]+)?"
_ROUND_EQ = re.compile(r"(?:%s\s*==\s*%s(?![\w.])|(?<![\w.])%s\s*==\s*%s)" % (
    _ROUND_CALL, _DEC_LIT, _DEC_LIT, _ROUND_CALL), re.I)
# Stata: `quietly`/`noisily` (any abbreviation) may precede `capture`; housekeeping targets are exempt
_STATA_QN = r"(?:(?:qui\w*|noi\w*)\s+)*"
_STATA_CAP_OK = re.compile(r"^\s*" + _STATA_QN + r"(cap(?:t|tu|tur|ture)?)\s+" + _STATA_QN +
                           r"(log\s+close|confirm\b|"
                           r"mkdir\b|erase\b|rm\b|drop\b|program\s+drop|scalar\s+drop|macro\s+drop|"
                           r"matrix\s+drop|cd\b|which\b|ssc\b|net\b|file\s+close|graph\s+drop|"
                           r"estimates\s+drop|set\b|use\b|copy\b|label\b|rename\b|gen(?:erate)?\b|"
                           r"replace\b|destring\b|tostring\b|des(?:cribe)?\b|sum(?:marize)?\b|"
                           r"tab(?:ulate)?\b|ds\b|unab\b)", re.I)
_STATA_CAP = re.compile(r"^\s*" + _STATA_QN + r"(cap(?:t|tu|tur|ture)?)\s+", re.I)
_SAFE_TOKEN = re.compile(r"^[A-Za-z0-9_.-]+$")
_ML_OPEN = re.compile(r"^\s*(if|for|parfor|while|switch|try)\b")
_ML_END = re.compile(r"^\s*end\b")


def _require_safe(kind, s):
    if not isinstance(s, str) or not _SAFE_TOKEN.match(s):
        raise Refusal("%s %r is not a bare token [A-Za-z0-9_.-]+: refusing to write it into a "
                         "script (it would land inside a format string or a quoted literal)" % (kind, s))


def _trim_unbalanced(t):
    """A right-hand side read greedily may swallow the `)` that closes the enclosing call:
    cut at the first parenthesis that has no opener inside the expression."""
    depth = 0
    for i, ch in enumerate(t):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return t[:i]
    return t


_EVAL_MAX_EXP, _EVAL_MAX_BASE, _EVAL_MAX_VALUE = 64, 1e12, 1e300


def _eval_lit_node(node):
    """Evaluate a parsed literal-only expression: + - * / and the power, numbers only. The power
    is bounded (|exponent| <= 64, |base| <= 1e12, every intermediate <= 1e300) so a `9^9^9` line
    returns at once instead of hanging the audit; anything else raises."""
    import ast
    if isinstance(node, ast.Expression):
        return _eval_lit_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        v = _eval_lit_node(node.operand)
        return v if isinstance(node.op, ast.UAdd) else -v
    if isinstance(node, ast.BinOp):
        a, b = _eval_lit_node(node.left), _eval_lit_node(node.right)
        if isinstance(node.op, ast.Add):
            r = a + b
        elif isinstance(node.op, ast.Sub):
            r = a - b
        elif isinstance(node.op, ast.Mult):
            r = a * b
        elif isinstance(node.op, ast.Div):
            if b == 0:
                raise ZeroDivisionError
            r = a / b
        elif isinstance(node.op, ast.Pow):
            if abs(b) > _EVAL_MAX_EXP or abs(a) > _EVAL_MAX_BASE:
                raise OverflowError("power out of bounds")
            r = a ** b
            if isinstance(r, complex):
                raise ValueError("complex power")
        elif isinstance(node.op, ast.BitXor):        # python's `^` is the exclusive or
            if not (a.is_integer() and b.is_integer()):
                raise ValueError("xor of non-integers")
            r = int(a) ^ int(b)
        else:
            raise ValueError("operator")
        if abs(r) > _EVAL_MAX_VALUE:
            raise OverflowError
        return float(r)
    raise ValueError("not a literal expression")


def _safe_eval(expr, engine="generic"):
    """Evaluate a literal-only arithmetic expression with the engine's operators: `^` is the
    power in Stata / MATLAB / R and the exclusive or in python (`**` is python's power);
    None if anything else is in it, it does not parse as a whole (a trailing operator, a stray
    `e`), or the bounded evaluator refuses it (a power past the bounds)."""
    e = expr.replace("−", "-").strip()
    if not e or not re.fullmatch(r"[-+*/^().\d\s eE]+", e) or not re.search(r"\d", e):
        return None
    if re.search(r"[eE](?![-+]?\d)", e) or re.search(r"(?<![\d.])[eE]", e):
        return None
    if engine != "python":
        e = e.replace("^", "**")
    import ast
    try:
        return _eval_lit_node(ast.parse(e, mode="eval"))
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError, TypeError, RecursionError):
        return None


def _strip_block_comments(raw, engine):
    """Blank Stata `/* ... */` (nesting honoured) and MATLAB `%{ ... %}` block comments; every
    newline is kept so line numbers survive."""
    if engine == "stata":
        out, depth, i, n = [], 0, 0, len(raw)
        while i < n:
            two = raw[i:i + 2]
            if two == "/*":
                depth += 1
                out.append("  ")
                i += 2
                continue
            if two == "*/" and depth > 0:
                depth -= 1
                out.append("  ")
                i += 2
                continue
            ch = raw[i]
            out.append(ch if depth == 0 or ch == "\n" else " ")
            i += 1
        return "".join(out)
    if engine == "matlab":
        out, depth = [], 0
        for l in raw.split("\n"):
            s = l.strip()
            if s == "%{":
                depth += 1
                out.append("")
                continue
            if s == "%}" and depth > 0:
                depth -= 1
                out.append("")
                continue
            out.append(l if depth == 0 else "")
        return "\n".join(out)
    return raw


def _join_stata_continuations(lines):
    """`///` joins the next line onto this one (blank lines keep the numbering)."""
    out, i = [], 0
    while i < len(lines):
        cur, k = lines[i], i
        while "///" in cur and k + 1 < len(lines):
            cur = cur[:cur.index("///")] + " " + lines[k + 1]
            k += 1
        out.append(cur)
        out.extend([""] * (k - i))
        i = k + 1
    return out


def _strip_comment(line, engine):
    """The code part of one line: the engine's comment marker counts only OUTSIDE string
    literals (MATLAB '...' with '' escapes and "..."; Stata "..."; R/python '...'/"...")."""
    if engine == "stata" and re.match(r"^\s*\*", line):
        return ""
    quotes = '"' if engine == "stata" else "'\""
    in_q, i, n = None, 0, len(line)
    while i < n:
        ch = line[i]
        if in_q:
            if ch == in_q:
                if engine == "matlab" and line[i + 1:i + 2] == in_q:
                    i += 2
                    continue
                in_q = None
            elif ch == "\\" and engine in ("r", "python", "generic"):
                i += 1
            i += 1
            continue
        if ch in quotes:
            if engine == "matlab" and ch == "'":
                prev = line[i - 1] if i else ""
                if prev and (prev.isalnum() or prev in "_)]}'."):
                    i += 1          # transpose operator, not a string
                    continue
            in_q = ch
            i += 1
            continue
        if engine == "matlab" and (ch == "%" or line.startswith("...", i)):
            return line[:i]
        if engine == "stata" and line.startswith("//", i):
            return line[:i]
        if engine in ("r", "python", "generic") and ch == "#":
            return line[:i]
        i += 1
    return line


def _code_lines(raw, engine):
    """[(code, raw_line)], one entry per line of `raw`: block comments blanked, Stata
    continuations joined, line comments cut outside strings."""
    raw_lines = raw.split("\n")
    lines = _strip_block_comments(raw, engine).split("\n")
    if engine == "stata":
        lines = _join_stata_continuations(lines)
    return [(_strip_comment(l.rstrip("\r"), engine), r) for l, r in zip(lines, raw_lines)]


def _blank_strings(code, engine=None):
    """String literals replaced by '' for structural scans (an `end` inside a string is no block
    end; a number inside a printed string is no pin). Engine-aware when `engine` is given, with
    the quote rules of `_strip_comment`: Stata strings are "..." only (a `'` closes a macro, so
    `if `a' < `b'` keeps both macros), a MATLAB `'` after a word, `)`, `]`, `}` or `.` is the
    transpose operator, `''` inside a MATLAB string is an escaped quote, `\\` escapes in R/python."""
    if engine is None:
        return re.sub(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"", "''", code)
    quotes = '"' if engine == "stata" else "'\""
    out, in_q, i, n = [], None, 0, len(code)
    while i < n:
        ch = code[i]
        if in_q:
            if ch == in_q:
                if engine == "matlab" and code[i + 1:i + 2] == in_q:
                    i += 2
                    continue
                in_q = None
                out.append("''")
            elif ch == "\\" and engine in ("r", "python", "generic"):
                i += 1
            i += 1
            continue
        if ch in quotes:
            if engine == "matlab" and ch == "'":
                prev = code[i - 1] if i else ""
                if prev and (prev.isalnum() or prev in "_)]}'."):
                    out.append(ch)          # transpose operator, not a string
                    i += 1
                    continue
            in_q = ch
            i += 1
            continue
        out.append(ch)
        i += 1
    if in_q:
        out.append("''")                    # unclosed string: the rest of the line was inside it
    return "".join(out)


def _ml_closed_inline(rest):
    """MATLAB: an `end` on the rest of a block-opening line closes the block inline
    (`if ok, disp('x'); end`) unless it only indexes (`if x(end) > 0` opens a block)."""
    prev = None
    while prev != rest:
        prev, rest = rest, re.sub(r"\([^()]*\)|\[[^\[\]]*\]|\{[^{}]*\}", "", rest)
    return re.search(r"\bend\b", rest) is not None


def _literals_in(text):
    out = []
    for m in _NUM_LIT.finditer(text):
        s = m.group(0).replace("−", "-")
        try:
            mant = s.split("e")[0].split("E")[0]
            ndec = len(mant.split(".")[1]) if "." in mant else 0
            out.append((float(s), ndec, s))
        except ValueError:
            pass
    return out


def _cell_literal_coverage(cell, literals):
    """'full' (the unrounded pin is present as a literal), 'rounded' (only a print-precision
    form of it is), or None (no pin at any precision). The literal scan runs for every
    cell whether or not its value_id is named in the code: naming the id is NOT a pin, so an
    id-only script reads None (uncovered) and one pinning at print precision beside the ids
    reads 'rounded' -- neither audits CLEAN."""
    r = cell.reproduced
    vals = ([float(r["min"]), float(r["max"])] if is_range(r)
            else ([float(r)] if is_num(r) else []))
    if not vals:
        return None
    dec = cell.dec if cell.dec is not None else 0
    full = rounded = False
    for v in vals:
        for lit, ndec, _s in literals:
            if lit == v or abs(lit - v) <= max(1e-12 * abs(v), 5e-324):
                full = True
            elif ndec >= dec + 2 and abs(lit - v) <= 0.5 * 10.0 ** (-ndec):
                full = True                      # v rounded to the literal's own precision
            elif dec <= ndec <= dec + 1 and abs(lit - v) <= 0.5 * 10.0 ** (-ndec) and lit != v:
                rounded = True                   # print precision, or one digit more
    return "full" if full else ("rounded" if rounded else None)


def _nr_tokens(cell):
    toks = set(re.findall(r"[\w./-]+\.(?:dta|do|m|R|py|csv|txt|xlsx?|mat|ado|sas|json|log|zip)\b",
                          cell.script + " " + cell.label))
    toks |= set(re.findall(r"`([^`]{4,})`", cell.label))
    return {t for t in toks if len(t) >= 5}


# ---- conditional verdict + hard-fail path (class `unconditional`) --------------------------
# A verdict must be decided by the engine: a line that prints a literal affirming mark -- PASS
# (the verify library's line) or CONFIRMED (this module's contract, C3) -- with no FAIL or
# CONTRADICTED alternative is a hit unless it sits inside an if/else/switch block, carries an inline
# conditional (`if`, `cond(`, `ifelse(`, `?`), or comes after a GATE -- a hard-fail statement
# (assert / error / stop / raise / nonzero exit) that involves a computed quantity (an
# identifier outside the keyword/function stop-list; `assert 1 == 1` and `assert True` are
# no gate), directly or through the header of the conditional block it sits in. A script
# with no hard-fail statement on any code line is a hit on its own: its log can never read
# FAIL under the log check.
_HARD_FAIL = {
    "matlab": re.compile(r"\b(?:error|assert|throw|rethrow)\s*\(|\bexit\s*\(\s*[1-9]", re.I),
    "stata": re.compile(r"^\s*(?:(?:qui\w*|noi\w*|cap\w*)\s+)*(?:error\s+[1-9]|assert\b|exit\s+[1-9]|"
                        r"_assert\b)|\berror\s+[1-9]", re.I),
    "r": re.compile(r"\b(?:stop|stopifnot)\s*\(|\b(?:quit|q)\s*\([^)]*status\s*=\s*[1-9]", re.I),
    "python": re.compile(r"^\s*(?:raise\b|assert\b)|\b(?:sys\.exit|exit|os\._exit)\s*\((?!\s*0?\s*\))"),
}
_HARD_FAIL["generic"] = re.compile("|".join(p.pattern for p in _HARD_FAIL.values()), re.I)
_VERDICT_PRINT = re.compile(r"\b(?:disp|di|dis|display|fprintf|printf|cat|print|println|message|"
                            r"sprintf|noi|noisily|echo|write|writeLines)\b", re.I)
_INLINE_COND = re.compile(r"\bif\b|\bcond\s*\(|\bifelse\s*\(|\?", re.I)
_PY_BLOCK = re.compile(r"^\s*(if|elif|else|for|while|with|try|except|finally|def|class|match|case)\b")
_GATE_STOP = set("""
if else elseif elif end for parfor while switch case otherwise try catch function return break
continue in not and or is none true false na null inf nan then do done local global scalar
di dis display disp print println printf fprintf cat sprintf message paste paste0 error stop
stopifnot assert raise throw rethrow exit quit q sys os status save runtimeerror assertionerror
exception valueerror systemexit abs round floor ceil fix trunc int sqrt exp log max min isequal
isequaln strcmp identical all any istrue isfinite isnan isna math np numpy e as err msg with
suppress warning _assert noi noisily qui quietly cap capture c r e _b _se cond
""".split())


def _has_computed_ident(text):
    return any(t.lower() not in _GATE_STOP for t in re.findall(r"[A-Za-z_]\w*", text))


_AFFIRM_MARK = re.compile(r"\b(PASS|CONFIRMED)\b")
_NEGATE_MARK = re.compile(r"\b(FAIL|CONTRADICTED)\b")


def _bare_affirm(c):
    """The affirming mark a code line prints with no negating alternative on the line -- `PASS` (the
    verify library's grammar) or `CONFIRMED` (this module's contract), audited the same way -- or None."""
    m = _AFFIRM_MARK.search(c)
    if m is None or _NEGATE_MARK.search(c) is not None:
        return None
    return m.group(1) if ("VERIFY-CELL" in c or _VERDICT_PRINT.search(c) is not None) else None


# ---- C10 the realized value is displayed before the assertion that can stop the run ------------
# `gen` emits a VERIFY-VALUE line per cell ahead of the verdict and of every hard-fail; `check`
# reports an assertion over a computed quantity that no earlier display in its scope showed (class
# `assert_before_display`, or `display_reduced_precision` when it was shown at reduced precision
# only); `fix` inserts a display of every realized expression of the condition ahead of the
# assertion, in the engine's idiom, or refuses the assertion to a hand.
_DISPLAY_STMT = {
    "stata": re.compile(r"^\s*(?:(?:qui\w*|noi\w*|cap\w*)\s*:?\s+)*(?:(?:bys\w*|by)\s+[^:]+:\s*)?(?:(?:qui\w*|noi\w*|cap\w*)\s*:?\s+)*(?:di|dis|displ?a?y?|list|scalar\s+(?:list|dir)|matrix\s+list|"
                        r"su|summ?|summarize|tab\w*|codebook|count|return\s+list|ereturn\s+list)\b", re.I),
    "matlab": re.compile(r"\b(?:disp|display|fprintf|printf)\s*\(|^\s*[A-Za-z_]\w*\s*$"),
    "r": re.compile(r"\b(?:cat|print|message|writeLines|str)\s*\("),
    "python": re.compile(r"\bprint\s*\("),
}
_DISPLAY_STMT["generic"] = re.compile("|".join(p.pattern for p in _DISPLAY_STMT.values())
                                      + r"|\b(?:println|print|@printf|@show|Print|printf|write)\s*[\[(]", re.I)
_ASSERT_LINE = {
    # a `by varlist:` / `bysort varlist:` prefix runs the assertion per group: the display is the same
    # (the by-group is irrelevant to what is shown), so the prefix is read and skipped
    "stata": re.compile(r"^\s*(?:(?:qui\w*|noi\w*)\s*:?\s+)*(?:(?:bys\w*|by)\s+[^:]+:\s*)?(?:(?:qui\w*|noi\w*)\s*:?\s+)*(?:assert|_assert)\s+(?P<expr>.+?)\s*$", re.I),
    "matlab": re.compile(r"^\s*assert\s*\((?P<expr>.*)\)\s*;?\s*$"),
    "r": re.compile(r"^\s*stopifnot\s*\((?P<expr>.*)\)\s*$"),
    "python": re.compile(r"^\s*assert\s+(?P<expr>.+?)\s*$"),
}
_ASSERT_STOP = _GATE_STOP | set("scalar r e c cond string trim strtrim num2str sprintf isfinite is.finite _rc _n _N "
                                "len length numel nrow ncol size".split())
# an assertion over a receipt's existence or a shipped-file count (the C7 glob forms the tool
# itself writes) turns on no realized cell value: not this class
_ASSERT_EXISTENCE = re.compile(r"\bfileexists\b|\bexist\s*\(|file\.exists|os\.path\.(?:exists|isfile)|:\s*word count|"
                               r"\bisfile\b|\bisfolder\b|\bisdir\b|~?isempty\s*\(\s*vs_d|\b(?:len|length)\s*\(\s*vs_files|"
                               r"\bdir\s*\(|\bglob\.glob\b|\blist\.files\b|confirm\s+file|"
                               r"^\s*dir\s+\"|:\s*dir\s+\"|\bnumel\s*\(\s*d\b|\bnumel\s*\(\s*vs_d", re.I)
# the line that carries an existence-bound identifier forward: an alias (`m = files`) or a size of it
# (`n = len(files)`, `local n : word count \`files'`, `n <- length(files)`) -- NOT any right-hand side
# naming it (`d <- read.csv(vs_files[1])` reads DATA whose row count is a realized value)
_EXISTENCE_CARRY_RE = re.compile(r"^\s*(?::?\s*word\s+count\s+|(?:len|length|numel|size|nrow|ncol|wordcount|count)\s*\(\s*)?"
                                 r"[`\"']?(?P<id>[A-Za-z_][\w.]*)[`'\"]?\s*\)?\s*;?\s*$")
# the line that binds an identifier the assertion turns on: `local n : word count ...`, `files =
# glob.glob(...)`, `n <- length(list.files(...))` -- an identifier bound to a receipt's existence
# or a shipped-file count is that count, wherever the assertion sits
_BINDING = {
    "stata": re.compile(r"^\s*(?:(?:qui\w*|noi\w*)\s+)*(?:local|global|scalar|tempvar|gen\w*|egen)\s+(?P<name>\w+)\s*[:=]\s*(?P<rhs>.*)$", re.I),
    "python": re.compile(r"^\s*(?P<name>[A-Za-z_]\w*)\s*=\s*(?P<rhs>.*)$"),
    "r": re.compile(r"^\s*(?P<name>[A-Za-z_.][\w.]*)\s*(?:<-|=)\s*(?P<rhs>.*)$"),
    "matlab": re.compile(r"^\s*(?P<name>[A-Za-z_]\w*)\s*=\s*(?P<rhs>.*)$"),
}
# an element or augmented reassignment of a name (`pub(2) = mean(z)`, `pub[1] = ...`, `pub.x = ...`, `pub += got`,
# Stata `matrix pub[1,1] = ...`): from that line on the name does not hold the literal it was bound to
_UNPIN = {
    "matlab": re.compile(r"^\s*(?P<name>[A-Za-z_]\w*)\s*(?P<elem>[\(\[{.][^=]*?)\s*=(?!=)"),
    "python": re.compile(r"^\s*(?P<name>[A-Za-z_]\w*)\s*(?:(?P<elem>\[[^=]*\]|\.[\w.]*)\s*=(?!=)|(?:\+|-|\*|/|//|%|\*\*|@|&|\||\^|<<|>>)=)"),
    "r": re.compile(r"^\s*(?P<name>[A-Za-z_.][\w.]*)\s*(?P<elem>\[[^=]*\]|\$\w+|@\w+)\s*(?:<-|=)(?!=)"),
    "stata": re.compile(r"^\s*(?:(?:qui\w*|noi\w*)\s+)*(?:matrix|mat|matr|matri)\s+(?P<name>\w+)\s*\[", re.I),
}
_STATA_MACRO_BARE_RE = re.compile(r"^\s*(?:(?:qui\w*|noi\w*)\s+)*(?:local|global)\s+(?P<name>\w+)\s+(?![:=])(?P<rhs>\S.*)$", re.I)
_CMP_OPS = ("==", "~=", "!=", "<=", ">=", "<", ">")


def _top_level_split(expr, seps):
    """[(sep, position)] for each separator in `seps` found at parenthesis depth 0 (strings
    blanked by the caller), longest separators first at each position."""
    out, depth, i = [], 0, 0
    while i < len(expr):
        ch = expr[i]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif depth == 0:
            for sep in seps:
                if expr.startswith(sep, i):
                    out.append((sep, i))
                    i += len(sep) - 1
                    break
        i += 1
    return out


def _mask_strings(code, engine=None):
    """`code` with every string literal's interior replaced by spaces, the quotes kept -- the SAME
    LENGTH as `code`, so a span found on the masked text slices the original. The quote rules are
    _blank_strings's (Stata `"` only, the MATLAB transpose `'`, `\\` escapes in R / python)."""
    quotes = '"' if engine == "stata" else "'\""
    out, in_q, i, n = [], None, 0, len(code)
    while i < n:
        ch = code[i]
        if in_q:
            if ch == in_q:
                if engine == "matlab" and code[i + 1:i + 2] == in_q:
                    out.append("  ")
                    i += 2
                    continue
                in_q = None
                out.append(ch)
            elif ch == "\\" and engine in ("r", "python", "generic", None):
                out.append("  ")
                i += 2
                continue
            else:
                out.append(" ")
            i += 1
            continue
        if ch in quotes:
            if engine == "matlab" and ch == "'":
                prev = code[i - 1] if i else ""
                if prev and (prev.isalnum() or prev in "_)]}'."):
                    out.append(ch)
                    i += 1
                    continue
            in_q = ch
        out.append(ch)
        i += 1
    return "".join(out)


def _first_top_arg_span(masked):
    """(start, end) of the first top-level comma-separated argument of `masked`."""
    cuts = _top_level_split(masked, (",",))
    end = cuts[0][1] if cuts else len(masked)
    return 0, end


_NUM_TOKEN_RE = re.compile(r"(?<![\w.])(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?(?![\w.])")


# a call whose printed value is the argument's TYPE, SHAPE or IDENTITY, never the argument's own
# value, needs no special casing: under the structural reading a display of `numel(got)` credits
# the expression `numel(got)` and nothing else, never `got`
# a wrapper whose printed value IS the argument's value (formatted): reading through it credits the argument
_VALUE_WRAPPER_RE = re.compile(r"(?i)^(?:repr|str|float|int|format|num2str|mat2str|sprintf|as\.character|"
                               r"as\.numeric|string|strtrim|trim)\s*\((.*)\)$")   # formatting only: round()/signif() display their own value
_DISPLAY_CALL_RE = {
    "python": re.compile(r"\bprint\s*\("),
    "matlab": re.compile(r"\b(?:disp|display|fprintf|printf)\s*\("),
    "r": re.compile(r"\b(?:cat|print|message|writeLines|str)\s*\("),
}
_STATA_DISPLAY_RE = re.compile(r"^\s*(?:(?:qui\w*|noi\w*|cap\w*)\s*:?\s+)*(?:(?:bys\w*|by)\s+[^:]+:\s*)?(?:(?:qui\w*|noi\w*|cap\w*)\s*:?\s+)*(?P<cmd>di|dis|displ?a?y?|list|su|summ?|summarize|tab\w*|codebook|count|"
                               r"scalar\s+(?:list|dir)|matrix\s+list|return\s+list|ereturn\s+list)\b\s*(?P<rest>.*)$", re.I)
# a display of a dataset variable that reads EVERY observation (WORKFLOW.md 4): summarize, tabulate, list,
# codebook, tabstat -- carried in the shown set as `@obs:<name>`; a `display` of the name reads the first
# observation only and does not cover a variable
_STATA_OBS_FORMS = ("su", "sum", "summ", "summa", "summar", "summari", "summariz", "summarize", "list", "codebook", "tab", "tabulate",
                    "tab1", "tabstat", "table", "tabu", "tabul", "tabula", "tabulat")


def _norm_expr(e, engine=None):
    """The comparison form of an expression: whitespace gone, a Stata `scalar(x)` wrapper gone
    (a scalar displays through its name or through `scalar()` alike)."""
    t = re.sub(r"\s+", "", e or "")
    while t.startswith("(") and t.endswith(")") and _display_well_formed(t[1:-1]):
        t = t[1:-1]                                    # `(m4 - m1)` is `m4 - m1`
    if engine == "stata":
        m = re.match(r"^scalar\((\w+)\)$", t)
        if m:
            t = m.group(1)
        t = re.sub(r"`(\w+)'", r"\1", t)             # `n' -> n: the macro's name, as the display string expanded it
    return t


# a C-style conversion that shows every digit of a double: %.17g and up, %.16e and up, %.17f and up; %d / %i
# exact for an integer value; a Stata %21x / %16H / %16L hex or binary format is exact too; a reduced-format
# display hides the digits a failure lives in and does not credit
_CONV_RE = re.compile(r"%(?P<flags>[-+ 0#]*)(?P<width>\d*)(?:\.(?P<prec>\d+))?(?P<type>[diouxXfeEgGcs])")
_STATA_FMT_RE = re.compile(r"%-?0?(?P<width>\d*)(?:\.(?P<prec>\d+))?(?P<type>[gfeGFE]|x|H|L)c?$")


def _conv_is_full(prec, ctype):
    if ctype in ("d", "i", "x", "X", "o", "u", "H", "L"):
        return True
    if prec is None:
        return False
    p = int(prec)
    return (ctype in "gG" and p >= 17) or (ctype in "eE" and p >= 16) or (ctype in "fF" and p >= 17)


def _stata_fmt_full(spec):
    """A Stata display format (`%21.17g`, `%9.6f`, `%21x`) shows every digit, or not. A `%w.0g` takes
    its significant digits from the width: `%20.0g` and wider is the standard full-precision idiom."""
    m = _STATA_FMT_RE.match(spec.strip())
    if not m:
        return False
    if m.group("type") in "gG" and (m.group("prec") or "0") == "0" and m.group("width"):
        return int(m.group("width")) >= 20
    return _conv_is_full(m.group("prec"), m.group("type"))


def _format_conversions(fmt_text):
    """[(prec, type)] for the conversions of a C-style format string literal, in order, `%%` skipped."""
    out = []
    t = fmt_text.strip()
    if len(t) >= 2 and t[0] in "'\"" and t[-1] == t[0]:
        t = t[1:-1]
    i = 0
    while i < len(t):
        if t.startswith("%%", i):
            i += 2; continue
        m = _CONV_RE.match(t, i)
        if m:
            out.append((m.group("prec"), m.group("type"))); i = m.end(); continue
        i += 1
    return out


def _digits_kw(spans):
    """The `digits = N` keyword among call arguments, or None."""
    for p in spans:
        m = re.match(r"^\s*digits\s*=\s*(\d+)", p)
        if m:
            return int(m.group(1))
    return None


def _unwrap_value_p(arg, engine, conv=None):
    """[(value expression, full precision?)] for one display argument: a bare value prints at the display's
    own precision (`conv`: the C conversion it rides on, None = the engine's default -- MATLAB disp, R cat /
    print: reduced; python print: repr, full); `num2str(x, 17)`, `mat2str(x, 17)`, `format(x, digits = 17)`,
    `print(x, digits = 17)`, `sprintf('%.17g', x)`, python `repr` / `str` / `float` / `int` are full;
    `num2str(x)`, `mat2str(x)`, `format(x)`, `as.character(x)`, `round(x, n)`, `signif(x, n)` and a conversion
    below full precision are reduced. A string literal or a metadata call displays nothing."""
    a = arg.strip()
    if not a or re.match(r"^\s*(?:'[^']*'|\"[^\"]*\")\s*$", a):
        return []
    default_full = (engine == "python")
    full = _conv_is_full(*conv) if conv is not None else default_full
    m = re.match(r"^([A-Za-z_][\w.]*)\s*\((.*)\)$", a)
    if m and m.group(2).count("(") == m.group(2).count(")"):
        fn, inner = m.group(1), m.group(2)
        spans = [inner[x0:x1].strip() for x0, x1 in _top_arg_spans(inner)]
        lfn = fn.lower()
        if lfn in ("sprintf", "fprintf", "printf") and spans:
            convs = _format_conversions(spans[0]); out = [(a, True)]      # the call as a whole shows what it shows
            vals = [p for p in spans[1:] if not re.match(r"^\s*\w+\s*=", p)]
            for k, p in enumerate(vals):
                cv = convs[k % len(convs)] if convs else None
                out.extend(_unwrap_value_p(p, engine, None if (cv is not None and cv[1] == "s" and engine == "python") else (("0", "s") if (cv is not None and cv[1] == "s") else cv)))
            return out
        if lfn == "formatc" and spans:
            d = _digits_kw(spans) or 0
            return [(a, d >= 17)] + [(x, d >= 17) for x, _ in _unwrap_value_p(spans[0], engine, ("17", "g") if d >= 17 else ("7", "g"))]
        if lfn in ("num2str", "mat2str"):
            n = int(spans[1]) if len(spans) > 1 and re.match(r"^\d+$", spans[1]) else None
            f = n is not None and n >= 17
            if len(spans) > 1 and re.match(r"^\s*(?:'[^']*'|\"[^\"]*\")\s*$", spans[1]):
                convs = _format_conversions(spans[1])      # num2str(x, '%.17g'): the format literal decides, as fprintf's does
                f = bool(convs) and _conv_is_full(*convs[0])
            return [(a, f)] + [(x, f) for x, _ in _unwrap_value_p(spans[0], engine, ("17", "g") if f else ("4", "g"))]
        if lfn in ("repr", "str", "float", "int") and engine == "python":
            return [(a, True)] + ([(x, True) for x, _ in _unwrap_value_p(spans[0], engine, ("17", "g"))] if spans else [])   # str(float) is repr(float) in python 3
        if lfn in ("format", "print", "cat", "message", "writelines", "str", "prettynum", "tostring", "as.character", "paste", "paste0"):
            d = _digits_kw(spans)
            f = d is not None and d >= 17
            out = [(a, f)]
            for p in spans:
                if re.match(r"^\s*\w+\s*=", p):
                    continue
                out.extend(_unwrap_value_p(p, engine, ("17", "g") if f else ("7", "g")))
            return out
        if lfn in ("repr", "str", "float", "int", "string", "strtrim", "trim", "strofreal") and engine in ("python", "stata", "matlab"):
            return [(a, True)] + ([(x, True) for x, _ in _unwrap_value_p(spans[0], engine, ("17", "g"))] if spans else [])
        if lfn in ("round", "signif", "trunc", "floor", "ceil", "fix"):
            # the rounded expression itself shows at the display's precision (`display %21.17g round(x, 0.01)` is
            # a full display of round(x, 0.01)); the value inside it is shown rounded: reduced
            return [(a, full)] + ([(x, False) for x, _ in _unwrap_value_p(spans[0], engine, ("4", "g"))] if spans else [])
    if engine == "python":
        mp = re.match(r"^(?P<lit>'[^']*'|\"[^\"]*\")\s*%\s*\(?(?P<vals>.*?)\)?$", a)
        if mp:                                         # "%.3f" % x: the conversion decides for x
            convs = _format_conversions(mp.group("lit")); out = []
            vals = [mp.group("vals")[x0:x1].strip() for x0, x1 in _top_arg_spans(mp.group("vals"))]
            for k, p in enumerate(vals):
                cv = convs[k % len(convs)] if convs else None
                out.extend(_unwrap_value_p(p, engine, cv if (cv is not None and cv[1] != "s") else None))
            return out
        mf = re.match(r"^(?P<lit>'[^']*'|\"[^\"]*\")\s*\.format\s*\((?P<vals>.*)\)$", a)
        if mf:                                         # "{:.4f}".format(x): a spec with a precision below .17 is reduced
            specs = re.findall(r"\{[^{}:!]*(?:![rsa])?(?::([^{}]*))?\}", mf.group("lit"))
            out = []
            vals = [mf.group("vals")[x0:x1].strip() for x0, x1 in _top_arg_spans(mf.group("vals"))]
            for k, p in enumerate(vals):
                spec = specs[k] if k < len(specs) else ""
                red = re.search(r"\.\d+", spec) is not None and not re.search(r"\.(?:1[7-9]|[2-9]\d)", spec)
                out.extend(_unwrap_value_p(p, engine, ("4", "f") if red else None))
            return out
    return [(a, full)]


def _fstring_values(c):
    """[(expression, full?)] for the values a python f-string literal on the line interpolates: `{x}` and
    `{x!r}` print repr (full); `{x:.4f}` prints at the spec's precision (reduced below .17)."""
    out = []
    for m in re.finditer(r"""\b[fF]r?(['"])(.*?)(?<!\\)\1""", c):
        body = m.group(2)
        for mm in re.finditer(r"\{([^{}:!]+)(?:![rsa])?(?::([^{}]*))?\}", body):
            expr, spec = mm.group(1).strip(), mm.group(2) or ""
            red = re.search(r"\.\d+", spec) is not None and not re.search(r"\.(?:1[7-9]|[2-9]\d)", spec)
            out.append((expr, not red))
    return out


def _unwrap_value(arg):
    """`repr(x)` / `num2str(x, 17)` / `sprintf('%.17g', x)` / `format(x, digits = 17)` -> the value
    argument(s) x; a plain expression -> itself; a string literal or a metadata call -> nothing."""
    a = arg.strip()
    if not a or re.match(r"^\s*(?:'[^']*'|\"[^\"]*\")\s*$", a):
        return []
    out = [a]                                          # the argument as written always displays itself
    m = _VALUE_WRAPPER_RE.match(a)
    if m and m.group(1).count("(") == m.group(1).count(")"):
        inner = m.group(1)                             # a formatting wrapper displays its value argument(s) too
        for x0, x1 in _top_arg_spans(inner):
            p = inner[x0:x1].strip()
            if re.match(r"^\s*(?:'[^']*'|\"[^\"]*\")\s*$", p) or re.match(r"^\s*[-+]?\d+(?:\.\d*)?\s*$", p) or re.match(r"^\s*\w+\s*=", p):
                continue                               # a format string, a digits count, a keyword argument
            out.extend(_unwrap_value(p))
    return out


def _stata_qualifier_tag(rest_m, rest):
    """'' when a Stata command line carries no `if` / `in` qualifier, else `@if:<qualifier>` / `@in:<range>`
    with the qualifier normalised (whitespace removed; a trailing `, options` tail cut) -- the same
    normalisation an assertion's qualifier gets, so the two compare exactly."""
    m = re.search(r"\s+(if|in)\s+", rest_m)
    if not m:
        return ""
    tail_m = rest_m[m.end():]
    cut = _top_level_split(tail_m, (",",))
    end = cut[0][1] if cut else len(tail_m)
    text = rest[m.end():m.end() + end]
    return "@%s:%s" % (m.group(1), _norm_qualifier(text))


def _norm_qualifier(text):
    """A qualifier's comparison form: whitespace removed, enclosing parentheses stripped -- the folded
    form's `if (foreign == 1)` and the assertion's `if foreign == 1` compare equal."""
    return _unparen(re.sub(r"\s+", "", text))


_STATA_QUIET_RE = re.compile(r"(?i)^\s*(?:(?:quietly|qui|quie|quiet|quietl)\b\s*:?\s*)")
_STATA_NOISY_RE = re.compile(r"(?i)^\s*(?:(?:noisily|noi|nois|noisi|noisil)\b\s*:?\s*)")


_STATA_CAPTURE_PREFIX_RE = re.compile(r"(?i)^\s*(?:(?:capture|cap|capt|captu|captur)\b\s*:?\s*)")


def _stata_silenced(cs, in_quiet_block=False):
    """True when a Stata statement prints nothing: a `quietly` / `qui` prefix (bare or colon), a
    `capture` / `cap` prefix (capture suppresses the command's output, which is why `capture noisily`
    exists), or an enclosing `quietly { }` / `capture { }` block, with no `noisily` prefix after it
    -- `quietly count` leaves r(N) but shows it to nobody."""
    quiet = in_quiet_block; t = cs
    while True:
        mq = _STATA_QUIET_RE.match(t) or _STATA_CAPTURE_PREFIX_RE.match(t)
        if mq:
            quiet = True; t = t[mq.end():]; continue
        mn = _STATA_NOISY_RE.match(t)
        if mn:
            quiet = False; t = t[mn.end():]; continue
        break
    return quiet


def _displayed_expressions(cs, c, engine, with_precision=False):
    """The expressions a display LINE displays, read structurally from the display call's own
    arguments on the masked line (string interiors blank) and sliced from the original: the
    printed argument, wrappers that print the value read through, metadata calls dropped. Stata:
    the tokens `display` prints, the varlist of `summarize` / `tabulate` / `list`, macros
    expanded inside a displayed string, `return list` / `ereturn list` as `r(*)` / `e(*)`.
    With `with_precision`, [(expr, full)] -- `full` False for a numeric value shown at reduced
    precision (`display %9.6f x`, `fprintf('%6.3g')`, `sprintf('%.4f')`, `round(x, 3)`; a bare
    `display x`, MATLAB `disp(x)`, R `cat(x)` / `print(x)` print the engine's default digits)."""
    if with_precision:
        return _displayed_expressions_p(cs, c, engine)
    return [e for e, _f in _displayed_expressions_p(cs, c, engine)]


def _displayed_expressions_p(cs, c, engine):
    out = []
    if engine == "stata":
        m = _STATA_DISPLAY_RE.match(cs)
        if not m:
            return out
        cmd, rest_m, rest = m.group("cmd").lower(), m.group("rest"), c[m.start("rest"):]
        kc = rest_m.find("//")                         # a trailing comment (outside strings: the masked text) is not a token
        if kc >= 0:                                    # (else a `// VERIFY-VALUE` tag rides into the last displayed run)
            rest_m, rest = rest_m[:kc], rest[:kc]
        if rest_m.rstrip().endswith(";"):              # the #delimit ; terminator is not a token
            k = rest_m.rstrip().rfind(";")
            rest_m, rest = rest_m[:k], rest[:k]
        if cmd in ("return list",):
            return [("r(*)", True)]
        if cmd in ("ereturn list",):
            return [("e(*)", True)]
        if cmd == "count":
            return [("r(N)", True)]                    # `count [if]` prints the count it leaves in r(N)
        if cmd.startswith(("di", "dis")):
            # the display list: format specs, string literals (masked to blanks) and directives split it;
            # a run between them is ONE expression when it carries an operator or a bracket (`qa_p -
            # qb_p1`, `r(mean) - .1598 - 1`, the tool's own form), else its whitespace-separated names
            _DIRECTIVE = re.compile(r"(?i)^(?:as|text|txt|result|res|error|err|input|_newline|_n|_continue|_c|_skip|_col|_dup|_request|_asis)\b")
            runs, k, n, depth = [], 0, len(rest_m), 0
            cur = []; fmt_box = [None]                 # the format spec that precedes the current run, if any
            def flush():
                if cur:
                    a0, a1 = cur[0], cur[1]
                    runs.append((a0, a1, fmt_box[0]))
                    cur.clear(); fmt_box[0] = None
            while k < n:
                ch = rest_m[k]
                if ch == '"' and depth == 0:           # a (masked) string literal at top level: a separator
                    flush()
                    j = rest_m.find('"', k + 1)
                    k = (j + 1) if j >= 0 else n
                    continue
                if ch == "%" and depth == 0 and (k == 0 or rest_m[k - 1].isspace()):   # a format spec
                    flush()
                    j = k
                    while j < n and not rest_m[j].isspace(): j += 1
                    fmt_box[0] = rest_m[k:j]
                    k = j
                    continue
                if ch.isspace() and not cur:
                    k += 1
                    continue
                m2 = _DIRECTIVE.match(rest_m[k:]) if depth == 0 and (k == 0 or rest_m[k - 1].isspace()) and not cur else None
                if m2:
                    k += m2.end()
                    continue
                if ch in "([{": depth += 1
                elif ch in ")]}": depth = max(0, depth - 1)
                if not cur:
                    cur = [k, k + 1]
                else:
                    cur[1] = k + 1                     # a quote inside brackets is part of the expression
                k += 1
            flush()
            for a0, a1, fmt in runs:
                seg_m = rest_m[a0:a1].strip()
                seg = rest[a0:a1].strip()
                if not re.search(r"[A-Za-z0-9_]", seg_m):
                    continue                           # punctuation only (a compound-quote remnant)
                full = _stata_fmt_full(fmt) if fmt else False   # no format: Stata's default %9.0g / %10.0g, reduced
                if re.search(r"[-+*/^<>=&|()\[\]]", seg_m):
                    for x, f in _unwrap_value_p(seg, "stata", ("17", "g") if full else ("9", "g")):
                        out.append((x, f))             # one expression (a round(x, 0.01) inside it is reduced)
                else:
                    toks = [x for x in seg.split() if re.search(r"[A-Za-z0-9_]", x)]
                    for i, x in enumerate(toks):
                        out.append((x, full if i == 0 else False))   # the format applies to the item right after it
        else:                                          # summarize / tabulate / list / codebook / scalar list / matrix list
            head = re.split(r"\s+if\s+|\s+in\s+|,", rest_m, maxsplit=1)[0]
            obs = re.sub(r"\s+", " ", cmd) in _STATA_OBS_FORMS
            # a form that reads every observation is tagged `@obs:<name>`; with an `if` / `in` qualifier it
            # read the qualified observations only and is tagged `@obs:<name>@if:<qualifier>` -- covering
            # an assertion under the SAME qualifier, never an unqualified one
            qual = _stata_qualifier_tag(rest_m, rest)
            for k in re.finditer(r"(?i)(?:[DLFS](?:\d+|\([^)]*\))?)+\.[A-Za-z_]\w*|`?[A-Za-z_]\w*'?(?:\[[^\]]*\])?", head):
                out.append(((("@obs:" + rest[k.start():k.end()] + qual) if obs else rest[k.start():k.end()]), True))   # a ts operand is one name
        out.extend((x, False) for x in re.findall(r"`(\w+)'", c))   # a macro expanded inside a displayed string: the string's own digits
        return out
    pat = _DISPLAY_CALL_RE.get(engine)
    if not pat:
        return out
    for m in pat.finditer(cs):
        start = m.end()                                # just past the opening paren
        depth, k = 1, start
        while k < len(cs) and depth:
            if cs[k] in "([{": depth += 1
            elif cs[k] in ")]}": depth -= 1
            k += 1
        inner_m, inner = cs[start:k - 1], c[start:k - 1]
        args = [(a0, a1) for a0, a1 in _top_arg_spans(inner_m)]
        call = cs[m.start():m.end()].strip().rstrip("(").strip().lower()
        fmt_conv = None                                # MATLAB fprintf / printf: the format string's conversions ride the arguments
        digits_full = None                             # R print(x, digits = 17)
        if engine == "matlab" and call in ("fprintf", "printf") and args:
            a0, a1 = args[0]
            fmt_conv = _format_conversions(inner[a0:a1]) if re.match(r"^\s*(?:'[^']*'|\"[^\"]*\")\s*$", inner_m[a0:a1]) else []
        if engine == "r":
            d = _digits_kw([inner[a0:a1] for a0, a1 in args])
            if d is not None:
                digits_full = d >= 17
        vi = 0
        for a0, a1 in args:
            arg_m, arg = inner_m[a0:a1].strip(), inner[a0:a1].strip()
            if not arg_m or re.match(r"^\s*[fFrRbBuU]{0,2}(?:'[^']*'|\"[^\"]*\")\s*$", arg_m):
                if engine == "python":
                    out.extend(_fstring_values(arg))   # an f-string prints what it interpolates
                continue                               # a format string / a literal
            if re.match(r"^\s*\w+\s*=", arg_m) and engine in ("python", "r"):
                continue                               # a keyword argument (sep=, digits=)
            if fmt_conv is not None:
                cv = fmt_conv[vi % len(fmt_conv)] if fmt_conv else None; vi += 1
                out.extend(_unwrap_value_p(arg, engine, cv if (cv is None or cv[1] != "s") else ("0", "s")))
            elif digits_full is not None:
                out.extend(_unwrap_value_p(arg, engine, ("17", "g") if digits_full else ("7", "g")))
            else:
                out.extend(_unwrap_value_p(arg, engine, None))
    return out


def _raw_sides_of(core, cs, c, conds):
    """The non-literal comparison sides, as written, of every clause of the assertion whose
    realized expression is `core` (the side before an `abs(x - literal)` strip)."""
    out = []
    for a0, a1 in conds:
        for s0, e0 in _chain_spans(cs[a0:a1]):
            seg_m, seg = cs[a0 + s0:a0 + e0], c[a0 + s0:a0 + e0]
            cmps = _top_level_split(seg_m, _CMP_OPS)
            if len(cmps) != 1:
                continue
            sep, pos = cmps[0]
            for x0, x1 in ((0, pos), (pos + len(sep), len(seg_m))):
                y0, y1 = _strip_span(seg_m, x0, x1)
                side = seg[y0:y1]
                if side and not _is_literal(side):
                    out.append(side)
    return out


_ACCESSOR_RE = re.compile(r"(?i)^(?:r|e|s|c|_b|_se|scalar|el|st_numscalar)$")
# functions of their arguments (the realized inputs are the arguments): read through them
_KNOWN_FUNCTION_RE = re.compile(r"(?i)^(?:abs|round|reldif|mreldif|sqrt|exp|log|ln|log10|log1p|float|int|floor|ceil|trunc|sign|"
                                r"min|max|sum|mean|median|sd|var|std|strpos|strlen|substr|strtrim|trim|inrange|missing|"
                                r"normal|invnormal|Ftail|ttail|chi2tail|invFtail|invttail|nchar|as\.numeric|as\.integer|"
                                r"as\.character|isTRUE|all\.equal|identical|isequal|isfinite|is\.finite|any|all|length|"
                                r"len|numel|size|nrow|ncol|dim|str|repr|format|num2str|mat2str|sprintf|round_half_up|"
                                r"rounds_to|reldiff|cond|mod|rem|fix|real|imag|norm|det|rank|trace|diag|kron|inv|"
                                r"transpose|prod|cumsum|cumprod|sort|unique|find|which|ifelse|nanmean|nansum|isnan|is\.na|"
                                r"isempty|isreal|isnumeric|ischar|islogical|class|type|typeof|func2str)$")


def _realized_leaves(core, engine):
    """The realized inputs of `core`: every identifier that is not a function name (a name followed
    by `(` is a call and its arguments are read instead), an accessor call kept whole
    (`r(mean)`, `_b[x]`, `scalar(got)`), literals and stop words dropped. `reldif(round(cor, 0.001),
    pub)` -> {cor, pub}: the assertion's realized values are its inputs, and displaying each of them
    is displaying every realized value (WORKFLOW.md 4)."""
    m = _mask_strings(core, engine)
    m = re.sub(r"(?<![\w.`])(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?(?![\w.'])", lambda x: " " * len(x.group(0)), m)   # a numeric literal is no leaf (`1e3` is not `e3`; a macro `1' is a macro)
    leaves, i, n = [], 0, len(m)
    while i < n:
        if engine == "stata":
            # `[eq]_b[x]`, `[eq]_se[x]`, and the equation-level coefficient `[eq]x` / `[eq]_cons` (a
            # heckman's `[athrho]_cons`): one accessor, never the variable the equation is named after
            eq = re.match(r"\[\w+\](?:_(?:b|se)\[[^\]]*\]|[A-Za-z_]\w*)", m[i:])
            if eq:
                leaves.append(core[i:i + eq.end()]); i += eq.end()
                continue
        # a macro reference is ONE token, a nested one too (`want`q'' expands to one value); ${name} as well
        mm = (re.match(r"[A-Za-z_][\w.]*(?:\$[A-Za-z_][\w.]*)*|`(?:[^`']|`[^`']*')*'|\$\{?\w+\}?", m[i:]) if engine != "stata"
              else re.match(r"(?i)(?:[DLFS](?:\d+|\([^)]*\))?)+\.[A-Za-z_]\w*|[A-Za-z_][\w.]*|`(?:[^`']|`[^`']*')*'|\$\{?\w+\}?", m[i:]))
        if not mm:
            i += 1
            continue
        tok = mm.group(0); j = i + len(tok)
        if j < n and m[j] in "([" and not tok.startswith(("`", "$")):
            close = {"(": ")", "[": "]"}[m[j]]
            depth, k = 1, j + 1
            while k < n and depth:
                if m[k] == m[j]: depth += 1
                elif m[k] == close: depth -= 1
                k += 1
            inner_m, inner = m[j + 1:k - 1], core[j + 1:k - 1]
            if _ACCESSOR_RE.match(tok) or m[j] == "[":
                leaves.append(core[i:k]); i = k          # an accessor call or an index is itself the value
            elif _KNOWN_FUNCTION_RE.match(tok):
                i = j + 1                              # a function of its arguments: read the arguments
            else:
                inner_leaves = _realized_leaves(inner, engine)
                if not inner_leaves and engine == "matlab":
                    leaves.append(core[i:k])           # `got(2)`: an element of a realized object (MATLAB indexes with parentheses)
                elif inner_leaves:
                    leaves.append(core[i:k])           # an unknown call over realized inputs: the call as a whole,
                    leaves.extend(inner_leaves)        # OR (see _covers) each of its inputs
                i = k                                  # a call over literals only realizes nothing
            continue
        if tok.lower() not in _ASSERT_STOP and not tok[0].isdigit():
            leaves.append(core[i:j])
        i = j
    return leaves


def _covers(core, engine, shown_exprs, varlike=None, qual="", kind=None):
    """True when an earlier display line displayed `core` itself, the whole object `core` indexes or
    fields into, (Stata) the r()/e() class it belongs to, or every realized leaf of `core`. `varlike`
    (Stata) says whether a leaf, as written, is a dataset variable: such a leaf is covered only by a
    form that read every observation (`@obs:<name>`: an unqualified summarize / tabulate / list) or,
    when the assertion itself carries the qualifier `qual` (`@if:...` / `@in:...`), by the same form
    under the same qualifier; never by a `display` of it (first observation only) and never by a
    form qualified differently."""
    def shown(n, raw=None):
        if not n:
            return False
        if varlike is not None and raw is not None and varlike(raw):
            return ("@obs:" + n) in shown_exprs or bool(qual) and ("@obs:" + n + qual) in shown_exprs
        if n in shown_exprs or ("@obs:" + n) in shown_exprs:
            return True
        if kind == "str" and ("@red:" + n) in shown_exprs:
            return True                                # a string value has no digits to lose: the plain display shows it whole
        for e in shown_exprs:
            if e in ("r(*)", "e(*)") and n.startswith(e[0] + "("):
                return True
            if re.match(r"^[A-Za-z_][\w.]*$", e) and n.startswith(e) and len(n) > len(e) and n[len(e)] in "([$.{":
                return True                            # the whole vector / struct / frame was displayed
        return False
    if shown(_norm_expr(core, engine), core):
        return True
    leaves = _realized_leaves(core, engine)
    if not leaves:
        return False
    # an unknown call over realized inputs (`rnd(got, u)`, `r2(cor_p)`) is listed with its inputs: the
    # call counts as covered when it was displayed whole OR every input was (its inputs are the leaves)
    calls = {l for l in leaves if re.search(r"\w\s*\(", l) and not re.match(r"^\[", l) and not _ACCESSOR_RE.match(re.match(r"[\w.]*", l).group(0) or "")}
    inputs = [l for l in leaves if l not in calls]
    if calls and inputs and all(shown(_norm_expr(l, engine), l) for l in inputs):
        return True
    return all(shown(_norm_expr(l, engine), l) for l in leaves if l not in calls) and (not calls or all(shown(_norm_expr(l, engine), l) for l in calls))


def _assert_identifiers(cs):
    """The identifiers of a (masked) expression: numeric literals are cut first, so `1e3` is not
    the identifier `e3` (a literal-only comparison is nothing realized)."""
    cs = _NUM_TOKEN_RE.sub(" ", cs)
    return {t for t in re.findall(r"[A-Za-z_][\w.]*", cs) if t.lower() not in _ASSERT_STOP and not t[0].isdigit()}


_NUM_LIT_RE = re.compile(r"^[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$")
# a call whose value is numeric in every engine the tool writes for: the type of a literal-free side
_NUMERIC_CALL_RE = re.compile(r"^(?:round|float|sign|abs|ln|log|log10|log1p|exp|sqrt|int|floor|ceil|trunc|r|e|scalar|_b|_se|"
                              r"strlen|length|len|nrow|ncol|numel|size|mean|median|sum|min|max|real|value|reldif|mreldif|"
                              r"as\.numeric|as\.integer|nchar|norm|rank|det|trace|std|var|sd|quantile)\s*[\(\[]")
_STR_LIT_RE = re.compile(r"^(?:'[^']*'|\"[^\"]*\")$")


def _strip_span(text, start, end):
    """(start, end) narrowed past leading / trailing whitespace."""
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


# a name bound to a literal alone (`scalar pub = 0.243`, `pub <- 0.243`, `want = "abc"`, `pub = [1 2]`)
# is the literal, wherever the assertion reads it: `scalar(pub)`, the backquoted macro form, `$pub` read as the name
_PINNED_REF_RE = re.compile(r"^(?:scalar\s*\(\s*(?P<a>[A-Za-z_]\w*)\s*\)|`(?P<b>\w+)'|\$(?P<c>[A-Za-z_]\w*)|"
                            r"(?P<d>[A-Za-z_][\w.]*)\s*(?:\([^()]*\)|\[[^\[\]]*\])?)$")     # an element of a pinned vector is pinned
_VEC_LIT_RE = re.compile(r"^(?:\[\s*[-+.\d\s,;eE]*\]|c\(\s*[-+.\d\s,eE]*\))$")


def _literal_rhs(rhs_masked, rhs):
    """The literal text a binding's right-hand side IS, or None: a numeric or quoted literal, or
    a bracketed vector of numeric literals, with a trailing `;` and a trailing comment cut (the
    masked text decides, the original is returned so the quoted text survives)."""
    m = re.match(r"^\s*(.*?)\s*;?\s*(?:(?://|#|%).*)?$", rhs_masked)
    core_m = m.group(1) if m else rhs_masked.strip()
    core = rhs[m.start(1):m.end(1)] if m else rhs.strip()
    if _NUM_LIT_RE.match(core_m) or _STR_LIT_RE.match(core_m) or _VEC_LIT_RE.match(core_m):
        return core
    return None


def _unparen(text):
    """`text` without its enclosing parentheses: `(-0.0613)` is the literal `-0.0613`, `((x))` is `x`."""
    t = text.strip()
    while t.startswith("(") and t.endswith(")") and _display_well_formed(t[1:-1]) and t[1:-1].strip():
        t = t[1:-1].strip()
    return t


def _is_literal(text):
    """A written numeric or quoted literal, parenthesised or not; Stata's missing value `.` / `.a` too;
    and an expression of literals and operators alone (`2*0.12`, `388/816`, `(1 - 0.06 - 0.18)`): a
    constant, never a computed side."""
    t = _unparen(text)
    if _NUM_LIT_RE.match(t) or _STR_LIT_RE.match(t) or _STATA_MISSING_RE.match(t):
        return True
    m = _mask_strings(t)
    return bool(t) and not re.search(r"[A-Za-z_`$]", m) and re.search(r"\d", m) is not None and _display_well_formed(m)


# an existence / emptiness guard whose object a later clause indexes: the guarded clause's display would
# HALT the run (an index into an empty struct or a missing file); a missingness test (`x != .`, is.na) is not
# one -- a display of a missing value halts nothing, so that chain is displayed as any other
_GUARD_RE = re.compile(r"(?i)(?:~|!|not\s+)?\s*(?:isempty|exist|isfile|isfolder|isdir|file\.exists|os\.path\.exists|os\.path\.isfile|"
                       r"fileexists|is\.null)\s*\(\s*(?P<obj>[A-Za-z_][\w.]*)|"
                       r"\b(?:numel|length|len|nrow|size|strlen)\s*\(\s*(?P<obj2>[A-Za-z_][\w.]*)\s*\)\s*(?:>|>=|!=|~=)\s*0\b")


def _existence_free_conds(cs, conds):
    """The condition spans minus the clauses that are existence tests (`os.path.exists(p)`,
    `fileexists(...)`, a shipped-file count), each dropped on its own so a mixed assertion keeps
    its other clauses: `assert os.path.exists(p) and abs(other - 2.5) < 1e-9` keeps its second
    clause. Each returned span covers one clause when a clause was dropped, the whole condition
    when none was."""
    out = []
    for a0, a1 in conds:
        seg = cs[a0:a1]
        spans = _chain_spans(seg)
        if len(spans) < 2 or not any(_ASSERT_EXISTENCE.search(seg[s0:e0]) for s0, e0 in spans):
            if not (len(spans) == 1 and _ASSERT_EXISTENCE.search(seg)):
                out.append((a0, a1))
            continue
        for s0, e0 in spans:
            if not _ASSERT_EXISTENCE.search(seg[s0:e0]):
                out.append((a0 + s0, a0 + e0))
    return out


def _unexempt_clauses_exist(cs, x0, x1, engine):
    """True when the assertion's expression has at least one clause that is not an existence test."""
    seg = cs[x0:x1]
    if engine in ("matlab", "python", "stata"):
        a0, a1 = _first_top_arg_span(seg); seg = seg[a0:a1]
    spans = _chain_spans(seg)
    if engine == "r":
        spans = [(x0_, x1_) for a0_, a1_ in _top_arg_spans(seg) for x0_, x1_ in [(a0_ + s0, a0_ + e0) for s0, e0 in _chain_spans(seg[a0_:a1_])]]
    return any(not _ASSERT_EXISTENCE.search(seg[s0:e0]) for s0, e0 in spans)


def _unguarded_conds(cs, c, conds):
    """The condition spans minus the clauses an earlier clause GUARDS: `~isempty(d) && d(1).bytes > 0`
    -- the display of `d(1).bytes` halts the run when dir() returned nothing, ahead of the assertion
    the guard protects, so that clause is left undisplayed; a clause over another object stays. Each
    returned span covers one clause."""
    out = []
    for a0, a1 in conds:
        seg = cs[a0:a1]
        spans = _chain_spans(seg)
        if len(spans) < 2:
            out.append((a0, a1)); continue
        guarded = set()
        for s0, e0 in spans:
            for m in _GUARD_RE.finditer(seg[s0:e0]):
                obj = m.group("obj") or m.group("obj2")
                if obj:
                    guarded.add(obj)
        if not guarded:
            out.append((a0, a1)); continue             # no guard: the chain stays one condition (its list predicate whole)
        for s0, e0 in spans:
            clause = seg[s0:e0]
            if _GUARD_RE.search(clause):
                continue                               # the guard itself is an existence test: nothing realized
            if any(re.search(r"(?<![\w.])%s(?![\w])" % re.escape(g), clause) for g in guarded):
                continue                               # guarded by an existence test on its object
            out.append((a0 + s0, a0 + e0))
    return out


def _stata_literal_macros(cs, c):
    """[(name, literal | None)] for the macros a Stata line binds by a loop or a tokenize: `tokenize
    "0.25 0.05"` binds 1..n; `foreach p in 0.25 0.5 {` binds p; `foreach p of numlist 1/3 {` and
    `forvalues i = 1/5 {` bind a number; a loop over names or computed items binds a computed value
    (None). A macro bound to a literal is a pinned bucket: against a computed side the computed side
    alone is displayed, not the macro."""
    out = []
    m = re.match(r"(?i)^\s*(?:(?:qui\w*|noi\w*|cap\w*)\s*:?\s+)*tokenize\s+(?P<rest>.*)$", cs)
    if m:
        raw = c[m.start("rest"):m.end("rest")].strip().rstrip(";").strip()
        raw = re.sub(r'^`"(.*)"\'$', r"\1", raw); raw = raw.strip('"')
        toks = raw.split()
        if toks and all(_NUM_LIT_RE.match(t) for t in toks):
            return [(str(i + 1), t) for i, t in enumerate(toks)]
        return [(str(i + 1), None) for i in range(max(1, len(toks)))]
    m = re.match(r"(?i)^\s*(?:(?:qui\w*|noi\w*|cap\w*)\s*:?\s+)*foreach\s+(?P<name>\w+)\s+(?P<kind>in|of\s+numlist|of\s+local|of\s+global|of\s+varlist|of\s+newlist)\s+(?P<rest>.*?)\s*\{?\s*$", cs)
    if m:
        kind = re.sub(r"\s+", " ", m.group("kind").lower())
        items = c[m.start("rest"):m.end("rest")].strip().rstrip("{").split()
        if kind == "in" and items and all(_NUM_LIT_RE.match(t) or _STR_LIT_RE.match(t) for t in items):
            return [(m.group("name"), items[0])]
        if kind == "of numlist" and items:
            return [(m.group("name"), re.match(r"[-+]?[\d.]+", items[0]).group(0) if re.match(r"[-+]?[\d.]+", items[0]) else "1")]
        return [(m.group("name"), None)]
    m = re.match(r"(?i)^\s*(?:(?:qui\w*|noi\w*|cap\w*)\s*:?\s+)*forv(?:a|al|alu|alue|alues)?\s+(?P<name>\w+)\s*=\s*(?P<a>[-+]?[\d.]+)", cs)
    if m:
        return [(m.group("name"), m.group("a"))]
    return out


def _with_pinned_families(pinned, computed_names, expr):
    """`pinned` extended with the nested macros of `expr` whose family is wholly pinned: `pub`i''
    reads pinned when some local pub<...> is bound to a literal and none to a computed value --
    the loop index cannot pick a computed member."""
    if "`" not in expr:
        return pinned
    out = dict(pinned)
    for m in re.finditer(r"`(\w+)`\w+''", expr):
        fam = m.group(1)
        members = [k for k in pinned if k.startswith(fam)]
        if members and not any(k.startswith(fam) for k in computed_names):
            out[m.group(0)] = pinned[members[0]]
    return out


def _pinned_name(text, pinned):
    """The name `text` reads (bare, `scalar(name)`, the backquoted macro form, `$name`) when it is bound to a literal
    in `pinned`, else None."""
    if not pinned:
        return None
    t = _unparen(text)
    if t in pinned:
        return t                                       # a nested macro reference pinned by its family
    m = _PINNED_REF_RE.match(t)
    if not m:
        return None
    name = m.group("a") or m.group("b") or m.group("c") or m.group("d")
    return name if name in pinned else None


def _binary_positions(inner, op):
    """The depth-0 positions of `op` in `inner` where it is a BINARY operator: not at the start, and not
    directly after another operator or an opening bracket -- `got - -0.243` splits once, at the first
    minus; the second is the sign of the literal."""
    out = []
    for sp, p in _top_level_split(inner, (op,)):
        if p == 0:
            continue
        prev = inner[:p].rstrip()
        if not prev or prev[-1] in "+-*/^(<>=,&|!~%[":
            continue                                   # a unary sign after a binary operator or a bracket
        if re.search(r"(?<![A-Za-z_\w.])(?:\d+\.?\d*|\.\d+)[eE]$", inner[:p]) and p + 1 < len(inner) and inner[p + 1].isdigit():
            continue                                   # the sign of an exponent: `6.99e-05`, `2.5e+03`
        out.append((sp, p))
    return out


def _realized_expression(masked, original=None, pinned=None):
    """(core, kind): `core` is the text, FROM THE ORIGINAL LINE, of the expression whose value the
    assertion turns on -- the side of its ONE top-level comparison that is not a literal, with an
    `abs(<x> - <literal>)` wrapper stripped to `<x>`; `kind` is what the literal side says about
    the value's type: "num" (a numeric literal), "str" (a quoted literal), "ord" (an ordering
    comparison with no literal: numeric), or None (no literal, no ordering: unknown). The
    structural reads run on `masked` (string interiors blanked to spaces, same length), so a
    quote inside the expression is kept in `core`. (None, None) when the clause has no single
    comparison (a chained condition is split by _realized_expressions, one call per clause);
    ((lhs, kind), (rhs, kind)) when neither side is a literal: both are realized values.
    `pinned` (name -> literal text) names the scope's bindings to a literal alone: against a
    COMPUTED other side, a side that reads such a name is that literal (the pinned bucket) and
    is not displayed, on EITHER side (WORKFLOW.md 4: `abs(A - B)` displays every computed side,
    both when both are computed, never by position -- `abs(pub - got)` displays `got`). Against
    a written literal or another pinned name the pinned name is displayed as any name is: the
    tool drops a display only in favour of a computed side, never to nothing."""
    o = original if original is not None else masked
    s0, e0 = 0, len(masked)
    chain = _top_level_split(masked, ("&&", "||", "&", "|", " and ", " or "))
    if chain:
        e0 = chain[0][1]
    seg = masked[s0:e0]
    cmps = _top_level_split(seg, _CMP_OPS)
    if len(cmps) != 1:
        return None, None
    sep, pos = cmps[0]
    ls, le = _strip_span(masked, s0, s0 + pos)
    rs, re_ = _strip_span(masked, s0 + pos + len(sep), e0)
    lhs, rhs = o[ls:le], o[rs:re_]
    lit = _is_literal                                  # `(-0.0613)` is a literal (hand-written scripts write negatives so)
    def pinval(t):                                     # the literal a name is bound to, when it is
        pn = _pinned_name(t, pinned)
        return pinned[pn] if pn else None
    if lit(lhs) and not lit(rhs):
        side, litside = (rs, re_), lhs
    elif lit(rhs) and not lit(lhs):
        side, litside = (ls, le), rhs
    elif lit(lhs) and lit(rhs):
        return None, None                              # a literal-only comparison: nothing realized
    elif pinval(lhs) is not None and pinval(rhs) is None and rhs:
        side, litside = (rs, re_), pinval(lhs)         # `pub == got`: the pinned bucket against a computed side
    elif pinval(rhs) is not None and pinval(lhs) is None and lhs:
        side, litside = (ls, le), pinval(rhs)
    else:
        side, litside = (ls, le), None
    kind = ("str" if litside is not None and _STR_LIT_RE.match(_unparen(litside)) else
            "num" if litside is not None else
            "ord" if sep in ("<", ">", "<=", ">=") else None)
    if litside is None and lhs and rhs:
        # `c >= p`, `r(N) == scalar(n)`: neither side a literal, so BOTH are realized values and both
        # are displayed (displaying the left side alone would leave the right side's value hidden);
        # a side that is a call to a numeric function (`round(x, 0.01)`, `sign(\`1')`, `r(mean)`,
        # `float(pub_se)`, `abs(d)`) says the type: numeric
        if kind is None and (_NUMERIC_CALL_RE.match(lhs) or _NUMERIC_CALL_RE.match(rhs)):
            kind = "num"
        return ((lhs, kind), (rhs, kind))
    ss, se = side
    m = re.match(r"^abs\s*\((.*)\)$", masked[ss:se])
    if m and m.group(1).count("(") == m.group(1).count(")"):
        i0 = ss + m.start(1)
        inner = masked[i0:i0 + len(m.group(1))]
        minus = _binary_positions(inner, "-")
        if len(minus) != 1:                            # `abs(A + lit)`: the same reading with a plus
            minus = _binary_positions(inner, "+")
        if len(minus) == 1:
            a0, a1 = _strip_span(masked, i0, i0 + minus[0][1])
            b0, b1 = _strip_span(masked, i0 + minus[0][1] + 1, i0 + len(inner))
            a, b = o[a0:a1], o[b0:b1]
            if not lit(a) and not lit(b) and a and b:
                pa, pb = pinval(a), pinval(b)
                if pa is not None and pb is None:
                    return (b, "str" if _STR_LIT_RE.match(pa) else "num")     # `abs(pub - got)`: the computed side, never by position
                if pb is not None and pa is None:
                    return (a, "str" if _STR_LIT_RE.match(pb) else "num")
                return ((a, "num"), (b, "num"))        # both sides computed (or both pinned): both displayed
            ss, se = (b0, b1) if lit(a) and not lit(b) else (a0, a1)
            if kind is None:
                kind = "num" if _NUM_LIT_RE.match(_unparen(b if (ss, se) == (a0, a1) else a)) else kind
        else:
            ss, se = _strip_span(masked, i0, i0 + len(inner))
        if kind in (None, "ord"):
            kind = "num"                               # abs() of a difference: numeric
    core = o[ss:se].strip()
    return (core or None), kind


def _chain_spans(masked):
    """[(start, end)] of the top-level clauses of a chained condition (`a == 1 & b == 2`), one
    span when it is not chained."""
    spans, prev = [], 0
    for sep, pos in _top_level_split(masked, ("&&", "||", "&", "|", " and ", " or ")):
        spans.append((prev, pos))
        prev = pos + len(sep)
    spans.append((prev, len(masked)))
    return spans


def _top_arg_spans(masked):
    """[(start, end)] of every top-level comma-separated argument of `masked`."""
    spans, prev = [], 0
    for _sep, pos in _top_level_split(masked, (",",)):
        spans.append((prev, pos))
        prev = pos + 1
    spans.append((prev, len(masked)))
    return spans


def _realized_expressions(masked, original, pinned=None):
    """[(core, kind)] for every top-level clause of a condition whose realized expression reads,
    distinct cores in order: a chained condition (`a == 1 & b == 2`) displays BOTH a and b (its
    first clause alone would hide the second); [] when none reads."""
    out, seen = [], set()
    for s0, e0 in _chain_spans(masked):
        got = _realized_expression(masked[s0:e0], original[s0:e0], pinned)
        pairs = got if (got and isinstance(got[0], tuple)) else [got]
        for core, kind in pairs:
            if core and not re.search(r"[A-Za-z_`$]", _mask_strings(core)):
                continue                               # literals and operators only (`-20.0/-4.7`): nothing realized (a macro `1' is a value)
            if core and core.strip() in ("_n", "_N"):
                continue                               # `_n == 1`: the observation number is no cell value
            if core and core not in seen:
                seen.add(core)
                out.append((core, kind))
    return out


# a display `fix` composes must parse: balanced brackets, no leading binary operator, no trailing
# operator. A wrong split (`assert(abs(-20.0/-4.7) > 4)` cut at a unary minus) would emit
# `fprintf('%.17g\n', -20.0/)`, a parse error that halts the run BEFORE the assertion -- such a core is
# refused to a hand instead
_OPEN_TERMINATED_RE = re.compile(r"[-+*/^%&|<>=,:~!]\s*$")
_OPEN_LEADING_RE = re.compile(r"^\s*[*/^%&|<>=,:]")
# a Stata assertion's `if` or `in` qualifier (`assert x < 1e-6 if !missing(x)`, `assert x > 0 in 1/10`)
# is not part of the expression: carried into a `display` line it is rejected by `display` and halts
# the run -- refused to a hand
_STATA_QUALIFIER_RE = re.compile(r"\s+(?:if|in)\s+")


def _display_well_formed(core):
    """True when `core` is an expression a display statement can carry: every bracket closed, no
    operator at either end (the structural reads slice the source, so a wrong split shows up here)."""
    if not core or _OPEN_TERMINATED_RE.search(core) or _OPEN_LEADING_RE.match(core):
        return False
    depth, pairs = [], {")": "(", "]": "[", "}": "{"}
    for ch in core:
        if ch in "([{":
            depth.append(ch)
        elif ch in ")]}":
            if not depth or depth.pop() != pairs[ch]:
                return False
    return not depth


def _display_line(engine, indent, core, label, kind="num", term="", quiet=False):
    """The display of `core` in the engine's own idiom, ahead of the assertion, by the type the
    assertion's literal side gives the value: a numeric cell at full precision (Stata `display
    %21.17g`, MATLAB `fprintf('%.17g')`, R `cat(sprintf('%.17g'))`); a string cell through a
    string idiom (Stata `display`, MATLAB `fprintf('%s')`, R `cat(sprintf('%s'))`), since the
    numeric format would stop the run ahead of the assertion; a cell of unreadable type through
    a type-agnostic full-precision idiom where the engine has one (MATLAB `mat2str(x, 17)`, R
    `format(x, digits = 17)`, python `repr`) -- Stata has none, so its caller refuses. None when
    no idiom applies."""
    tag = re.sub(r"[\x00-\x1f\x7f]", "", label)[:60]                # every printable character, non-ASCII included: `_b[x_Δψ]` read as written
    di = "noisily display" if quiet else "display"     # inside a Stata `quietly { }` block a plain display is silenced
    if engine == "python":
        return "%sprint(repr(%s))   # VERIFY-VALUE %s" % (indent, core, tag)
    if kind == "str":
        if engine == "stata":                          # `term` is `;` under #delimit ;, else empty
            return "%s%s %s%s   // VERIFY-VALUE %s" % (indent, di, core, term, tag)
        if engine == "matlab":
            return "%sfprintf('%%s\\n', %s);   %% VERIFY-VALUE %s" % (indent, core, tag)
        if engine == "r":
            return "%scat(sprintf('%%s\\n', %s))   # VERIFY-VALUE %s" % (indent, core, tag)
        return None
    if kind in ("num", "ord"):
        if engine == "stata":
            return "%s%s %%21.17g %s%s   // VERIFY-VALUE %s" % (indent, di, core, term, tag)
        if engine == "matlab":
            return "%sfprintf('%%.17g\\n', %s);   %% VERIFY-VALUE %s" % (indent, core, tag)
        if engine == "r":
            return "%scat(sprintf('%%.17g\\n', %s))   # VERIFY-VALUE %s" % (indent, core, tag)
        return None
    if engine == "matlab":                             # type unreadable: the type-agnostic idioms
        return "%sfprintf('%%s\\n', mat2str(%s, 17));   %% VERIFY-VALUE %s" % (indent, core, tag)
    if engine == "r":
        return "%scat(format(%s, digits = 17), '\\n')   # VERIFY-VALUE %s" % (indent, core, tag)
    return None


_STATA_SYSTEM_NAMES = {"_N", "_n", "_rc", "_pi", "_b", "_se", "_cons", "_all", "_coef"}
# the commands that REBIND Stata's e() results (estimation commands and estimates restore/use) and r()
# results (the r-class summary commands): a display of e(N) / r(mean) / _b[x] / return list credits
# assertions only until the next such command runs (an e(N) display before one regression never
# credits an assertion after the next). The lists are named here in full; a command outside them
# rebinds nothing in the tool's reading.
_STATA_ECLASS_RE = re.compile(r"(?i)^(?:reg|regr|regre|regres|regress|ivreg|ivreg2|ivregress|xtreg|xtivreg|xtivreg2|areg|reghdfe|ivreghdfe|"
                              r"logit|logistic|probit|mlogit|mprobit|ologit|oprobit|tobit|heckman|heckprobit|poisson|nbreg|ppml|ppmlhdfe|"
                              r"xtlogit|xtprobit|xtpoisson|xtnbreg|glm|gmm|ml|sureg|reg3|var|svar|vec|arima|arch|stcox|streg|cnsreg|"
                              r"qreg|sqreg|iqreg|bsqreg|rreg|truncreg|intreg|biprobit|clogit|cloglog|xtabond|xtdpdsys|xtdpd|didregress|"
                              r"xtdidregress|teffects|eteffects|etregress|etpoisson|ivprobit|ivtobit|mixed|xtmixed|meglm|melogit|meprobit|"
                              r"mepoisson|nl|nlsur|newey|prais|xtgls|xtpcse|xthtaylor|xtfrontier|frontier|sem|gsem|lasso|elasticnet|"
                              r"csdid|did_multiplegt|eventdd|synth|synth_runner|rdrobust|rdbwselect|ivreg2h|mvreg|manova|anova|"
                              r"oneway|bootstrap|jackknife|permute|simulate|estimates|est|_regress)$")
_STATA_RCLASS_RE = re.compile(r"(?i)^(?:su|sum|summ|summa|summar|summari|summariz|summarize|tab|tab1|tab2|tabu|tabul|tabula|tabulat|tabulate|"
                              r"tabstat|table|count|cou|coun|correlate|corr|corre|correl|pwcorr|spearman|ktau|mean|total|ratio|proportion|"
                              r"ttest|ttesti|ranksum|signrank|signtest|kwallis|median|describe|d|des|desc|inspect|codebook|centile|ci|cii|"
                              r"_pctile|pctile|xtile|misstable|levelsof|distinct|duplicates|test|testparm|lincom|nlcom|"
                              r"estat|predictnl|margins|xtsum|xttab|xtdescribe|hausman|lrtest|sfrancia|swilk|sktest|"
                              r"ksmirnov|prtest|prtesti|bitest|bitesti|return|_return)$")


# a Stata command prefix, colon form (`qui:`, `capture:`, `xi:`, `svy [, options]:`, `bootstrap [, options]:`,
# `by varlist:`, `version N:`, `mi estimate [, options]:`, ...) or bare (`qui`, `capture noisily`), stacked in any
# number (`qui xi: regress`): stripped repeatedly before the command word is read
_STATA_PREFIX_RE = re.compile(r"(?i)^\s*(?:(?:quietly|qui|quie|quiet|quietl|noisily|noi|nois|noisi|noisil|capture|cap|capt|captu|captur|xi|svy|bootstrap|"
                              r"bootstr|bstrap|jackknife|jknife|permute|simulate|by|bysort|bys|statsby|version|mi\s+estimate|mi\s+est|nestreg|"
                              r"stepwise|sw)\b[^:\n]*?:\s*|(?:quietly|qui|quie|quiet|quietl|noisily|noi|nois|noisi|noisil|capture|cap|capt|captu|captur)\s+)")


def _strip_stata_prefixes(cs):
    """`cs` without its leading command prefixes, colon or bare, however many are stacked."""
    prev = None
    while prev != cs:
        prev, cs = cs, _STATA_PREFIX_RE.sub("", cs, count=1)
    return cs


_STATA_REPLACE_RE = re.compile(r"(?i)^\s*(?:(?:qui\w*|noi\w*|cap\w*)\s*:?\s+)*(?:(?:bys\w*|by)\s+[^:]+:\s*)?replace\s+(?P<name>\w+)\s*=")


def _drop_shown(shown_exprs, name, engine, elem=None):
    """Forget every display of `name` -- itself, an element or field of it, a macro form of it, the
    every-observation tag on it -- once the name is reassigned (a display of `v` in one loop never
    credits an assertion on the `v` a later loop reassigns). An ELEMENT reassignment (`s(2) = ...`,
    `v[1] = ...`, `x$f <- ...`; `elem` = the accessed element as written) forgets that element and
    the whole object, and keeps the other elements' displays."""
    if not shown_exprs or not name:
        return
    n = _norm_expr(name, engine)
    if elem:
        ne = _norm_expr(elem, engine)
        gone = {e for e in shown_exprs if e in (n, ne, "@obs:" + n, "@red:" + n, "@red:" + ne) or e.startswith("@obs:" + n + "@")}
        shown_exprs -= gone
        return
    gone = {e for e in shown_exprs
            if e in (n, "@obs:" + n, "@red:" + n) or e.startswith(("@obs:" + n + "@", n + "(", n + "[", n + ".", n + "$", n + "{", "@red:" + n + "(", "@red:" + n + "["))
            or e.startswith("@obs:" + n + "(") or e.startswith("@obs:" + n + "[")}
    shown_exprs -= gone


def _rebound_entries(shown_exprs, cmd, rest=""):
    """The entries of `shown_exprs` a Stata command `cmd` rebinds: e() results, _b / _se and the
    equation-level coefficients under an estimation command (`estimates` only as `restore` / `use`:
    `estimates store` keeps the current results); r() results under an r-class command."""
    if cmd.lower() in ("estimates", "est") and not re.match(r"\s*(?:restore|res|resto|use)\b", rest, re.I):
        return set()
    if _STATA_ECLASS_RE.match(cmd):
        return {e for e in shown_exprs if re.match(r"^(?:@obs:)?(?:e\(|_b\[|_se\[|\[\w+\])", e) or e == "e(*)"}
    if _STATA_RCLASS_RE.match(cmd):
        return {e for e in shown_exprs if re.match(r"^r\(", e) or e == "r(*)"}
    return set()
# a time-series operand: D. L. F. S. (with a lag number or a lag list) before a variable name, one token
_STATA_TS_RE = re.compile(r"(?i)^(?:[DLFS](?:\d+|\([^)]*\))?)+\.(?P<name>[A-Za-z_]\w*)$")
_STATA_MISSING_RE = re.compile(r"^\.[a-z]?$")
_STATA_STATE_RE = re.compile(r"^\s*(?:(?:qui\w*|noi\w*|cap\w*)\s+)*(?:(?:bys\w*|by)\s+[^:]+:\s*)?(?:(?:qui\w*|noi\w*|cap\w*)\s+)*(?P<cmd>[A-Za-z_]\w*)\b(?P<rest>.*)$", re.I)
_STATA_GEN_CMDS = {"g", "ge", "gen", "gene", "gener", "genera", "generat", "generate", "egen", "clonevar"}
_STATA_LOAD_CMDS = {"use", "u", "us", "import", "insheet", "infile", "infix", "webuse", "sysuse", "append", "joinby", "cross", "expand", "fillin", "reshape"}


class _StataData(object):
    """What the do-file says about names at the current line: declared scalars, matrices and tempnames
    (not variables), generated / renamed / temp variables, whether a dataset is in memory and whether it
    holds ONE observation (`set obs 1`, `keep in 1`, `keep if _n == 1`, a `collapse` without by()).
    A declaration whose name carries a macro (a loop's `scalar m_<macro> = r(mean)`, `gen x<macro> = ...`)
    declares every name of that shape (the macro reads as any run of word characters: a wholly
    macro-built scalar name makes every undeclared name a scalar). A name used as a varlist of summarize /
    tabulate / list / keep / drop / sort / order / replace / format / destring / recast / label variable
    is a variable (evidence from use). An undeclared bare name is a dataset variable once data is in
    memory and a scalar before."""
    _VARLIST_CMDS = ("su", "sum", "summ", "summa", "summar", "summari", "summariz", "summarize", "tab", "tabulate", "tab1", "tabstat",
                     "list", "keep", "drop", "sort", "gsort", "order", "replace", "format", "destring", "tostring", "recast", "codebook",
                     "label", "compress", "xtset", "tsset", "duplicates", "isid", "bysort", "bys")

    def __init__(self):
        self.scalars, self.vars, self.tempvars = set(), set(), set()
        self.scalar_pats, self.var_pats = [], []
        self.strvars = set()                           # declared string variables: tabulate, never summarize (no value printed)
        self.loaded, self.single = False, False

    @staticmethod
    def _pattern(token):
        """A compiled pattern for a declared name that carries a macro, None for a plain name."""
        if "`" not in token and "$" not in token:
            return None
        parts = re.split(r"`[^`']*(?:`[^`']*'[^`']*)*'|\$\{?\w+\}?", token)
        return re.compile("^" + r"\w*".join(re.escape(p) for p in parts) + "$")

    def _declare(self, token, into, pats):
        p = self._pattern(token)
        if p is not None:
            pats.append(p)
        elif re.match(r"^\w+$", token):
            into.add(token)

    def read(self, cs):
        m = _STATA_STATE_RE.match(cs)
        if not m:
            return
        cmd, rest = m.group("cmd").lower(), m.group("rest")
        name_tok = r"(?P<name>[\w`'$${}]+)"
        if cmd in ("scalar", "sca", "scal", "scala"):
            m2 = re.match(r"\s*(?:define\s+)?" + name_tok + r"\s*=", rest)
            if m2:
                self._declare(m2.group("name"), self.scalars, self.scalar_pats)
        elif cmd in ("matrix", "mat", "matr", "matri"):
            m2 = re.match(r"\s*(?:define\s+|input\s+)?" + name_tok + r"\s*=", rest)
            if m2:
                self._declare(m2.group("name"), self.scalars, self.scalar_pats)
        elif cmd == "tempname":
            self.scalars.update(re.findall(r"\w+", rest))
        elif cmd == "tempvar":
            self.tempvars.update(re.findall(r"\w+", rest))
        elif cmd in _STATA_GEN_CMDS:
            m2 = re.match(r"\s*(?:(?P<type>byte|int|long|float|double|str\d*|strL)\s+)?" + name_tok + r"\s*=", rest)
            if m2:
                self._declare(m2.group("name"), self.vars, self.var_pats)
                if (m2.group("type") or "").lower().startswith("str") and re.match(r"^\w+$", m2.group("name")):
                    self.strvars.add(m2.group("name"))
        elif cmd in ("rename", "ren", "rena", "renam"):
            groups = re.findall(r"\(([^()]*)\)", rest)
            if len(groups) >= 2:                       # `rename (A B) (x y)`: the second group's names
                for tok in groups[1].split():
                    self._declare(tok, self.vars, self.var_pats)
            else:
                names = rest.split()
                if len(names) >= 2:
                    self._declare(names[1], self.vars, self.var_pats)
        elif cmd in ("encode", "decode"):
            m2 = re.search(r"\bg(?:en|enerate)?\s*\(\s*(\w+)\s*\)", rest)
            if m2:
                self.vars.add(m2.group(1))
        elif cmd == "merge":
            self.vars.add("_merge")
            self.loaded, self.single = True, False
        elif cmd in _STATA_LOAD_CMDS:
            self.loaded, self.single = True, False
        elif cmd == "set":
            m2 = re.match(r"\s*obs\s+(\d+)", rest)
            if m2:
                self.loaded, self.single = True, int(m2.group(1)) == 1
        elif cmd == "keep":                            # before the varlist branch: `keep in 1` marks the one-observation block
            if re.match(r"\s*(?:in\s+1(?:/1)?\s*$|if\s+_n\s*==\s*1\s*$)", rest):
                self.single = True
            else:
                self._varlist_evidence(cmd, rest)      # `keep price cost`: the names kept are variables
        elif cmd == "collapse":
            if not re.search(r"\bby\s*\(", rest):
                self.single = True
        elif cmd == "clear":
            self.loaded, self.single = False, False
        elif cmd == "drop" and re.match(r"\s*_all\b", rest):
            self.loaded, self.single = False, False    # `drop _all` empties memory
            self.vars, self.tempvars, self.strvars = set(), set(), set()
        elif cmd in self._VARLIST_CMDS:                # a name used as a varlist is a variable (evidence from use)
            self._varlist_evidence(cmd, rest)

    def _varlist_evidence(self, cmd, rest):
        head = re.split(r"\s+if\s+|\s+in\s+|,|=|:", rest, maxsplit=1)[0]
        if cmd == "label":
            m2 = re.match(r"\s*var(?:i|ia|iab|iabl|iable)?\s+(\w+)", rest)
            head = m2.group(1) if m2 else ""
        for tok in head.split():
            if re.match(r"^\w+$", tok) and tok.lower() not in ("meanonly", "detail", "missing", "nolabel"):
                self.vars.add(tok)

    def is_var(self, leaf):
        """True when `leaf`, as written in an assertion, is a dataset variable at this line."""
        t = leaf.strip()
        m = re.match(r"^`(\w+)'$", t)
        if m:
            return m.group(1) in self.tempvars
        if "`" in t or "$" in t:
            return False                               # any other macro form expands to a value, not a variable name
        if t.startswith("["):
            return False                               # `[eq]_cons`, `[eq]x`, `[eq]_b[x]`: a coefficient accessor
        mt = _STATA_TS_RE.match(t)
        if mt:
            t = mt.group("name")                       # `D.price`, `L2.x`, `L(1/4).x`: the operand is the variable
        if not re.match(r"^[A-Za-z_]\w*$", t) or t in _STATA_SYSTEM_NAMES or t in self.scalars:
            return False
        if t in self.vars:
            return True
        if any(p.match(t) for p in self.scalar_pats):
            return False                               # declared as a scalar under a loop's macro-built name
        if any(p.match(t) for p in self.var_pats):
            return True
        return self.loaded


def _stata_top_qualifier(masked):
    """(start, end_of_keyword, kind) of the first `if` / `in` qualifier of a Stata assertion's
    expression at bracket depth 0, or None: `assert flag == 1 if foreign == 1` splits at ` if `;
    `assert inlist(x, 1) if y` too; an `if` inside a function call (cond()) is not a qualifier."""
    for m in _STATA_QUALIFIER_RE.finditer(masked):
        before = masked[:m.start()]
        if before.count("(") == before.count(")") and before.count("[") == before.count("]"):
            return m.start(), m.end(), m.group(0).strip()
    return None


def _stata_obs_lines(indent, var_leaves, expr_m, expr, term, quiet, qual=None, strvars=frozenset()):
    """The displays of the dataset variables an assertion reads, in the forms that read every
    observation (WORKFLOW.md 4): `tabulate <v>, missing` for `_merge` and for a variable the
    assertion compares with an integer or lists in inlist(); `summarize <vars>` for the others; then
    `list <vars> if !(<assertion>)`, the rows that fail it. An assertion under its own `if` / `in`
    qualifier (`qual` = (kind, text)) carries it into every form: `summarize <vars> if (<q>)`, `list
    <vars> if (<q>) & !(<assertion>)`; `summarize <vars> in <range>`, `list <vars> in <range> if
    !(<assertion>)`. [] when the assertion's expression cannot ride in the `if` (a wrong split: the
    caller refuses)."""
    if not _display_well_formed(expr_m):
        return []
    noi = "noisily " if quiet else ""
    qkind, qtext = (qual or (None, ""))
    if qkind == "if" and not _display_well_formed(_mask_strings(qtext, "stata")):
        return []
    q_form = (" if (%s)" % qtext.strip()) if qkind == "if" else (" in %s" % qtext.strip()) if qkind == "in" else ""
    list_form = (" if (%s) & !(%s)" % (qtext.strip(), expr.strip()) if qkind == "if" else
                 " in %s if !(%s)" % (qtext.strip(), expr.strip()) if qkind == "in" else
                 " if !(%s)" % expr.strip())
    cat, num = [], []
    for v in var_leaves:
        v_re = re.escape(v)
        categorical = (v == "_merge" or v in strvars or re.search(r"(?<![\w.])%s\s*(?:==|!=|~=)\s*-?\d+(?![\d.])" % v_re, expr_m) is not None
                       or re.search(r"(?<![\w.])-?\d+\s*(?:==|!=|~=)\s*%s(?![\w(])" % v_re, expr_m) is not None
                       or re.search(r"\binlist\s*\(\s*%s\s*," % v_re, expr_m) is not None)
        (cat if categorical else num).append(v)
    out = []
    for v in cat:
        out.append("%s%stabulate %s%s, missing%s   // VERIFY-VALUE %s" % (indent, noi, v, q_form, term, v))
    if num:
        out.append("%s%ssummarize %s%s%s   // VERIFY-VALUE %s" % (indent, noi, " ".join(num), q_form, term, " ".join(num)))
    out.append("%s%slist %s%s%s   // VERIFY-VALUE rows failing %s"
               % (indent, noi, " ".join(var_leaves), list_form, term, re.sub(r"[^\x20-\x7e]", "", expr.strip())[:50]))
    return out


def assert_before_display_scan(code, engine):
    """[(line_no, detail, core | None, indent)] for every assertion over a computed quantity
    with no display of any of its identifiers on an earlier code line; `core` is the realized
    expression `fix` would display (None when it cannot be read: a refusal)."""
    disp = _DISPLAY_STMT.get(engine, _DISPLAY_STMT["generic"])
    pat = _ASSERT_LINE.get(engine)
    hits, shown = [], set()
    shown_exprs = set()                                # the expressions earlier display lines displayed (structural)
    semi = False                                       # Stata `#delimit ;` in force at this line
    brace_stack = []                                   # Stata blocks open at this line: "q" (quietly / capture), "n" (noisily), "" (other)
    quiet_now = False                                  # the innermost quietly / noisily frame says whether a display prints
    bound_existence = set()                            # identifiers bound to a receipt's existence / a file count
    pinned = {}                                        # name -> the literal it is bound to (the pinned bucket)
    computed_names = set()                             # names bound to a computed value (a nested macro over a pinned family reads pinned)
    sd = _StataData() if engine == "stata" else None   # what the do-file says about names (variables vs scalars)
    scope, r_depth = [], 0                             # the enclosing scopes' `shown` sets; R brace depth
    bind = _BINDING.get(engine)
    for i, c, _heads, swallowed in _iter_blocks(code, engine):
        cs = _mask_strings(c, engine)                  # same length as `c`: spans map to the original
        # scope: a display inside a Stata program, a MATLAB local function, an R function or a
        # python def shows nothing to an assertion outside it (another object may carry the name);
        # the enclosing scope's displays return when the inner one closes
        if engine == "stata":
            if re.match(r"^\s*program\s+(?:def(?:i|in|ine)?\s+)?\w", cs, re.I):
                scope.append((shown, shown_exprs))
                shown, shown_exprs = set(), set()
            elif re.match(r"^\s*end\s*$", cs, re.I) and scope:
                shown, shown_exprs = scope.pop()
        elif engine == "matlab":
            if re.match(r"^\s*function\b", cs):
                shown, shown_exprs = set(), set()      # local functions follow the script body: nothing returns to it
        elif engine == "python":
            ind = len(c) - len(c.lstrip())
            while scope and cs.strip() and ind <= scope[-1][0]:
                shown, shown_exprs = scope.pop()[1]
            if re.match(r"^\s*(?:def|class)\s+\w", cs):
                scope.append((ind, (shown, shown_exprs)))
                shown, shown_exprs = set(), set()
        elif engine == "r":
            depth0 = r_depth
            r_depth += cs.count("{") - cs.count("}")
            while scope and r_depth <= scope[-1][0]:
                shown, shown_exprs = scope.pop()[1]
            if re.search(r"\bfunction\s*\(", cs) and r_depth > depth0:
                scope.append((depth0, (shown, shown_exprs)))
                shown, shown_exprs = set(), set()
        if bind:
            mu = _UNPIN.get(engine)
            mu = mu.match(cs) if mu is not None else None
            if mu:
                pinned.pop(mu.group("name"), None)     # `pub(2) = mean(z)`, `pub += got`: no longer the literal it was
                elem = (mu.groupdict().get("elem") or "").strip()
                # an element whose index is not an integer or string literal (`v[i] = ...`, `s(k) = ...`, a slice
                # `v[1:3] = ...`) may be the displayed element: the WHOLE object is un-pinned
                literal_index = bool(elem) and re.match(r"^[\(\[]\s*(?:[-+]?\d+|'[^']*'|\"[^\"]*\")\s*[\)\]]$", elem) is not None
                field_access = bool(elem) and re.match(r"^[.$@][A-Za-z_]\w*$", elem) is not None
                _drop_shown(shown_exprs, mu.group("name"), engine, (mu.group("name") + elem) if (literal_index or field_access) else None)
            mb = bind.match(cs)
            if mb is None and engine == "stata":
                mb = _STATA_MACRO_BARE_RE.match(cs)    # `local pub 0.243`: the value without an `=`
            if mb is None and engine == "stata":
                mr = _STATA_REPLACE_RE.match(cs)       # `replace x = ...`: the variable's values move
                if mr:
                    _drop_shown(shown_exprs, mr.group("name"), engine)
            if mb:
                _drop_shown(shown_exprs, mb.group("name"), engine)   # a display before the rebinding showed the OLD value
            if engine == "stata":                      # literal-bound loop / positional macros are pinned buckets too
                for name, litv in _stata_literal_macros(cs, c):
                    if litv is not None:
                        pinned[name] = litv
                    else:
                        pinned.pop(name, None); computed_names.add(name)
            if mb:
                mc = _EXISTENCE_CARRY_RE.match(mb.group("rhs"))
                if _ASSERT_EXISTENCE.search(mb.group("rhs")) or (mc and mc.group("id") in bound_existence):
                    bound_existence.add(mb.group("name"))
                else:
                    bound_existence.discard(mb.group("name"))
                litv = _literal_rhs(mb.group("rhs"), c[mb.start("rhs"):mb.end("rhs")])
                if litv is not None:
                    pinned[mb.group("name")] = litv; computed_names.discard(mb.group("name"))
                else:
                    pinned.pop(mb.group("name"), None)  # rebound to a computed value: no longer the bucket
                    computed_names.add(mb.group("name"))
        if engine == "stata":
            md = re.match(r"^\s*#delimit\s*(;|cr)(?!\w)", cs)
            if md:
                semi = md.group(1) == ";"
                continue
            cs_cmd = _strip_stata_prefixes(cs.rstrip().rstrip(";") if semi else cs)   # `qui: regress`, `qui xi: regress`
            sd.read(cs_cmd)
            mcmd = _STATA_STATE_RE.match(cs_cmd)
            if mcmd and shown_exprs:
                gone = _rebound_entries(shown_exprs, mcmd.group("cmd"), mcmd.group("rest"))
                if gone:
                    shown_exprs -= gone                # an e()/r() display credits only until the next rebinding command
            body = cs.strip()
            while body.startswith("}"):                # a block closes before this line's own text
                if brace_stack:
                    brace_stack.pop()
                body = body[1:].strip()
            opens = body.count("{") - body.count("}")
            if opens > 0:
                # the opener's own prefix decides the frame: `quietly {` / `capture {` silence, `noisily {` speaks
                # (a `noisily { }` nested in `quietly { }` prints), any other opener inherits
                frame = ("q" if re.match(r"^\s*(?:qui(?:e|et|etl|etly)?|cap(?:t|tu|tur|ture)?)\s*(?::\s*)?(?:\{|$)", body, re.I) else
                         "n" if re.match(r"^\s*(?:noi(?:s|si|sil|sily)?)\s*(?::\s*)?(?:\{|$)", body, re.I) else "")
                for _k in range(opens):
                    brace_stack.append(frame if _k == 0 else "")
            elif opens < 0:
                for _k in range(-opens):
                    if brace_stack:
                        brace_stack.pop()
            quiet_now = next((f for f in reversed(brace_stack) if f), "") == "q"
        if disp.search(cs) and not _ASSERT_LINE.get(engine, _ASSERT_LINE["python"]).match(cs):
            # the structural reading: what the line's display call PRINTS, not which names it mentions;
            # a silenced Stata statement (quietly, or inside quietly { } without noisily) prints nothing
            if not (engine == "stata" and _stata_silenced(cs, quiet_now)):
                for e, full in _displayed_expressions(cs, c, engine, with_precision=True):
                    shown_exprs.add(("" if full else "@red:") + _norm_expr(e, engine))   # a reduced-precision display is remembered as such
        if swallowed:
            continue
        m = pat.match(cs) if pat else None
        if not m:
            continue
        idents = _assert_identifiers(m.group("expr"))
        if not idents:
            continue                                   # `assert 1 == 1`, `assert True`: nothing realized
        if _ASSERT_EXISTENCE.search(m.group("expr")) and not _unexempt_clauses_exist(cs, m.start("expr"), m.end("expr"), engine):
            continue                                   # a receipt's existence, a shipped-file count: nothing realized (judged per clause)
        if idents and idents <= bound_existence:
            continue                                   # every identifier is a file count bound on an earlier line
        x0, x1 = m.start("expr"), m.end("expr")
        if engine == "stata" and semi and cs[x0:x1].rstrip().endswith(";"):
            x1 = x0 + cs[x0:x1].rstrip().rstrip(";").rstrip().__len__()   # the `;` terminator is not the expression
        conds = [(x0, x1)]                             # the condition spans: MATLAB / python pass a message after a comma
        qual, qtag = None, ""                          # a Stata assertion's own `if` / `in` qualifier, and its coverage tag
        if engine in ("matlab", "python", "stata"):    # MATLAB / python pass a message after a comma; Stata's
            a0, a1 = _first_top_arg_span(cs[x0:x1])    # `assert exp [if] [in] [, rc0 fast null]` carries its options there
            conds = [(x0 + a0, x0 + a1)]
            if engine == "stata":
                tq = _stata_top_qualifier(cs[x0 + a0:x0 + a1])
                if tq:                                 # the expression ends where the qualifier starts
                    q0, q1, qkind = tq
                    qual = (qkind, c[x0 + a0 + q1:x0 + a1])
                    qtag = "@%s:%s" % (qkind, _norm_qualifier(qual[1]))
                    conds = [(x0 + a0, x0 + a0 + q0)]
        elif engine == "r":                            # every argument of stopifnot() is a condition
            conds = [(x0 + a0, x0 + a1) for a0, a1 in _top_arg_spans(cs[x0:x1])]
        conds = _unguarded_conds(cs, c, conds)         # a clause guarded by an existence test on its object is left undisplayed
        conds = _existence_free_conds(cs, conds)       # a clause that is itself an existence test realizes nothing (per clause)
        if not conds:
            continue
        cores, seen = [], set()
        for a0, a1 in conds:
            for core, kind in _realized_expressions(cs[a0:a1], c[a0:a1], _with_pinned_families(pinned, computed_names, c[a0:a1])):
                if core not in seen:
                    seen.add(core)
                    cores.append((core, kind))
        varlike = sd.is_var if (sd is not None and not sd.single) else None   # a one-observation block reads by `display`
        kinds = {core: kind for core, kind in cores}
        covered = lambda core: (_covers(core, engine, shown_exprs, varlike, qtag, kinds.get(core))
                                or any(_covers(rs_, engine, shown_exprs, varlike, qtag, kinds.get(core)) for rs_ in _raw_sides_of(core, cs, c, conds)))
        reduced_shown = lambda core: any(("@red:" + _norm_expr(x, engine)) in shown_exprs
                                         for x in [core] + _raw_sides_of(core, cs, c, conds) + _realized_leaves(core, engine))
        if cores and all(covered(core) for core, _k in cores):
            continue                                   # every realized expression was displayed, structurally
        if cores:
            cores = [(core, kind) for core, kind in cores if not covered(core)]   # a display already shown is not written again
        # the class: a value shown only at reduced precision (display %9.6f, fprintf('%6.3g'), sprintf('%.4f'),
        # round(x, 3)) is class display_reduced_precision -- the display must be full precision in the engine's
        # idiom, since a rounded print hides the digits a failure lives in
        c10_class = ("display_reduced_precision" if cores and all(reduced_shown(core) for core, _k in cores)
                     else "assert_before_display")
        if not cores:
            # no single comparison (`assert inrange(a, b, c)`, `assert(hit)`, `assert rounds_to(1.24, .001, 1.244)`):
            # covered when every realized leaf of the expression was displayed; nothing realized when it has none
            leaves = [l for a0, a1 in conds for l in _realized_leaves(c[a0:a1], engine)]
            if not leaves or all(_covers(l, engine, shown_exprs, varlike, qtag) for l in leaves):
                continue
            c10_class = ("display_reduced_precision" if all(_covers(l, engine, shown_exprs, varlike, qtag) or ("@red:" + _norm_expr(l, engine)) in shown_exprs for l in leaves)
                         else "assert_before_display")

        indent = re.match(r"^\s*", c).group(0)
        # the refusal guard: never emit a display that would halt the run ahead of the assertion
        qualified = qual is not None                   # folded into the every-observation forms below when the assertion reads a variable
        # the well-formedness check reads the MASKED core (string interiors blanked, the same masking
        # the core-reader ran on), so a bracket inside a string literal (`strpos(name, "(")`) is text
        malformed = [core for core, _k in cores if not _display_well_formed(_mask_strings(core, engine))]
        if not cores and not any(_realized_leaves(c[a0:a1], engine) for a0, a1 in conds):
            continue                                   # no comparison and no realized leaf (`assert rounds_to(1.24, .001, 1.244)`): nothing realized
        reads_var = varlike is not None and any(varlike(l) for a0, a1 in conds for l in _realized_leaves(c[a0:a1], engine))
        if (qualified and not reads_var) or malformed:
            why = ("the assertion carries an if or in qualifier over no dataset variable, which a display line cannot carry" if qualified else
                   "the display composed for `%s` would be unbalanced or operator-terminated, a wrong split" % malformed[0][:40])
            hits.append((i, "assertion over %s with no display of its realized value on an earlier line: the "
                            "engine's own number is hidden when the run stops here (WORKFLOW.md 4; C10, verify_scaffold, "
                            "class %s); fix refuses it (%s)" % (", ".join(sorted(idents))[:60], c10_class, why),
                         None, indent))
            continue
        # under #delimit ; the display needs its own `;`, or the newline is whitespace and the
        # assertion is swallowed into the display command (the `//` comment runs to end of line)
        term = ";" if (engine == "stata" and semi) else ""
        # a Stata assertion over dataset variables runs on every observation: its variables are displayed
        # by forms that read every observation, the other realized expressions by `display`
        var_leaves, var_cores = [], set()
        if varlike is not None:
            units = cores if cores else [(c[a0:a1], None) for a0, a1 in conds]
            for core, _k in units:
                vl = [l for l in _realized_leaves(core, engine) if varlike(l) and not _covers(l, engine, shown_exprs, varlike, qtag)] + ([core] if varlike(core) else [])
                if vl:
                    var_cores.add(core)
                    var_leaves.extend(l for l in vl if l not in var_leaves)
        obs_d = []
        if var_leaves:
            a0, a1 = conds[0]
            obs_lines = _stata_obs_lines(indent, var_leaves, cs[a0:a1], c[a0:a1], term, quiet_now, qual, sd.strvars)
            if not obs_lines:
                hits.append((i, "assertion over %s with no display of its realized value on an earlier line: the "
                                "engine's own number is hidden when the run stops here (WORKFLOW.md 4; C10, verify_scaffold, "
                                "class %s); fix refuses it (the assertion's expression cannot ride in a "
                                "`list ... if` qualifier: unbalanced or operator-terminated, a wrong split)" % (", ".join(sorted(idents))[:60], c10_class),
                             None, indent))
                continue
            obs_d = [(" ".join(var_leaves), "obs", d) for d in obs_lines]
        lines_d = [(core, kind, _display_line(engine, indent, core, core, kind, term, quiet_now)) for core, kind in cores if core not in var_cores]
        shown_d = [(core, kind, d) for core, kind, d in lines_d if d]
        disp_line = "\n".join(d for _core, _kind, d in obs_d + shown_d) if (obs_d or shown_d) else None
        why = (None if disp_line else
               "no single comparison to read the realized expression from" if not cores else
               "the value's type cannot be read from the assertion (no literal side, no ordering) and the engine has "
               "no type-agnostic full-precision display")
        hits.append((i, "assertion over %s with %s on an earlier line: the "
                        "engine's own number is hidden when the run stops here (WORKFLOW.md 4; C10, verify_scaffold, "
                        "class %s); fix %s"
                     % (", ".join(sorted(idents))[:60],
                        "its realized value displayed at reduced precision only" if c10_class == "display_reduced_precision" else "no display of its realized value",
                        c10_class,
                        ("inserts %s displayed ahead of it%s" % (", ".join("`%s`" % d.strip().split("   //")[0][:48] for _c, _k, d in obs_d)
                                                                 + (", " if obs_d and shown_d else "")
                                                                 + ", ".join("`%s`" % core[:40] for core, _k, _d in shown_d),
                                                                 " as a string" if any(k == "str" for _c, k, _d in shown_d) else ""))
                        if disp_line else "refuses it (%s)" % why), disp_line, indent))
        if disp_line:                                  # one display serves every later assertion over it (no duplicate)
            # the composed lines are credited exactly as the second pass will read them (a string-kind
            # display is a bare `display x`: reduced for a later numeric assertion over the same value,
            # which then gets its own full-precision display on THIS pass -- the fixed point)
            for _core, _kind, d in shown_d:
                for e, full in _displayed_expressions(_mask_strings(d, engine), d, engine, with_precision=True):
                    shown_exprs.add(("" if full else "@red:") + _norm_expr(e, engine))
            for v in var_leaves:
                shown_exprs.add("@obs:" + _norm_expr(v, engine) + qtag)   # a folded form covers the same-qualified assertion
    return hits


_R_TRY = re.compile(r"\b(?:try|tryCatch)\s*\(")
_PY_SUPPRESS = re.compile(r"\bsuppress\s*\(")


def _iter_blocks(code, engine):
    """Yield (line_no, code, headers, swallowed): `headers` = string-blanked code of the
    enclosing CONDITIONAL blocks (if / elseif / else / switch), innermost last, [] outside
    any -- an `else` / `elif` / `case` carries the header of the `if` / `switch` it belongs to,
    so `if False: ... else:` reads as the tautology it is; `swallowed` = the line sits inside a
    try/catch (MATLAB, python; a `with suppress(...)` too), under a `capture` prefix (Stata),
    or in / inside a try() / tryCatch() (R). Loop, function and with blocks are tracked for
    nesting but are not conditional."""
    if engine == "matlab":
        stack = []                            # (kind, header)
        for i, (c, _l) in enumerate(code, 1):
            cs = _blank_strings(c, engine)
            m = _ML_OPEN.match(cs)
            if re.match(r"^\s*(?:else|elseif|case|otherwise)\b", cs) and stack:
                stack[-1] = (stack[-1][0], stack[-1][1] + " " + cs)
            heads = [h for k, h in stack if k in ("if", "switch")]
            if m and m.group(1) in ("if", "switch"):
                heads = heads + [cs]
            in_try = any(k == "try" for k, _h in stack) or (m is not None and m.group(1) == "try")
            yield i, c, heads, in_try
            if m and not _ml_closed_inline(cs[m.end():]):
                stack.append((m.group(1), cs))
            elif _ML_END.match(cs) and stack:
                stack.pop()
        return
    if engine in ("stata", "r"):
        stack = []                            # (is_conditional, header, is_try)
        if engine == "stata":
            cond_head = re.compile(r"^(?:(?:qui\w*|noi\w*|cap\w*)\s+)*(?:if|else)\b", re.I)
            else_head = re.compile(r"^(?:(?:qui\w*|noi\w*|cap\w*)\s+)*else\b", re.I)
        else:
            cond_head = re.compile(r"^(?:if\s*\(|else\b)")
            else_head = re.compile(r"^else\b")
        last_if = ""                          # header of the if just closed (block or one-line)
        for i, (c, _l) in enumerate(code, 1):
            cs = _blank_strings(c, engine)
            body = cs.lstrip()
            while body.startswith("}"):     # `}` / `} else {`: the closed block ends before this line
                if stack:
                    ok, h, _t = stack.pop()
                    if ok:
                        last_if = h
                body = body[1:].lstrip()
            heads = [h for ok, h, _t in stack if ok]
            is_cond = cond_head.match(body) is not None
            header = (last_if + " " + body).strip() if is_cond and else_head.match(body) else body
            if is_cond:
                heads = heads + [header]
            swallowed = ((engine == "stata" and _STATA_CAP.match(c) is not None)
                         or (engine == "r" and (_R_TRY.search(cs) is not None
                                                or any(t for _ok, _h, t in stack))))
            yield i, c, heads, swallowed
            net = body.count("{") - body.count("}")
            is_try = engine == "r" and _R_TRY.search(cs) is not None
            for _ in range(max(net, 0)):
                stack.append((is_cond, header, is_try))
            for _ in range(max(-net, 0)):
                if stack:
                    ok, h, _t = stack.pop()
                    if ok:
                        last_if = h
            if is_cond and net <= 0:          # one-line `if ... cmd`: an `else` on the next line is its else
                last_if = header
        return
    if engine == "python":
        stack = []                            # (indent, is_conditional, header, is_try)
        last_if = {}                          # indent -> header of the if/elif chain just closed there
        for i, (c, _l) in enumerate(code, 1):
            if not c.strip():
                yield i, c, [], False
                continue
            ce = c.expandtabs(8)
            indent = len(ce) - len(ce.lstrip(" "))
            while stack and indent <= stack[-1][0]:
                d, ok, h, _t = stack.pop()
                if ok:
                    last_if[d] = h
            heads = [h for _d, ok, h, _t in stack if ok]
            cs = _blank_strings(c, engine)
            m = _PY_BLOCK.match(c)
            kind = m.group(1) if m else None
            header = (last_if.get(indent, "") + " " + cs).strip() if kind in ("elif", "else") else cs
            if kind not in ("elif", "else"):
                last_if[indent] = ""          # any other statement at this indent ends the chain
            if kind in ("if", "elif", "else", "case"):
                heads = heads + [header]
            in_try = (any(t for _d, _ok, _h, t in stack) or kind == "try"
                      or _PY_SUPPRESS.search(cs) is not None)
            yield i, c, heads, in_try
            if m and c.rstrip().endswith(":"):
                stack.append((indent, kind in ("if", "elif", "else", "case"), header,
                              kind == "try" or (kind == "with" and _PY_SUPPRESS.search(cs) is not None)))
        return
    for i, (c, _l) in enumerate(code, 1):     # generic: inline conditionals only
        yield i, c, [], False


def unconditional_scan(code, engine):
    """Hits of the `unconditional` class: [(line, detail)]. A PASS or CONFIRMED line (_bare_affirm)
    is conditional only when the condition it sits under -- the enclosing if/else/switch headers, or the inline
    conditional on the line itself -- involves a computed quantity: `if True:`, `if 1 {`,
    `if true`, `if (TRUE)` decide nothing, exactly as `assert True` gates nothing. A hard-fail
    statement inside try/catch, under `capture`, or in try()/tryCatch() is neither a hard-fail
    path nor a gate: the engine never stops there."""
    hits, hard_fail = [], _HARD_FAIL.get(engine, _HARD_FAIL["generic"])
    gated, any_hard_fail = False, False
    for i, c, heads, swallowed in _iter_blocks(code, engine):
        cs = _blank_strings(c, engine)
        if hard_fail.search(cs) and not swallowed:
            any_hard_fail = True
            if _has_computed_ident(" ".join(heads + [cs])):
                gated = True
        mark = _bare_affirm(c)
        if mark is not None and not gated:
            cond = list(heads) + ([cs] if _INLINE_COND.search(cs) else [])
            if not (cond and _has_computed_ident(" ".join(cond))):
                hits.append((i, "%s printed under no condition (no enclosing if/else and no inline "
                             "conditional over a computed quantity, no comparison gate before it): %s"
                             % (mark, c.strip()[:70])))
    if not any_hard_fail:
        hits.insert(0, (0, "no hard-fail path: no assert / error / stop / raise / nonzero exit outside "
                        "try/catch/capture on any code line -- the log can never read FAIL under the log check"))
    return hits


# ---- C7 receipts by shipped name (class `unshipped_receipt`) and the `fix` rewriter -------------
# A scaffold names a receipt (a file under logs/, port/, card/, original/, ledger/, dropobs/,
# improvement/, extension/) only by a name the case tree ships, or by a glob of its stem. Every
# string literal a file-existence or file-read call consumes is resolved against the tree from
# the cwd the header declares ("Run from ..."); a literal that resolves nowhere is a hit whose
# text names the shipped files that carry its stem (the timestamped names a run step writes,
# `logs/<x>_<stamp>.log` and `logs/out_<x>_<stamp>.log`, among them). A glob (Stata `: dir`,
# MATLAB `dir()`, R `list.files(pattern=)`, python `glob.glob`) counts as resolved when at least
# one shipped file matches. Deposit paths (archive/...) are never this class.
_RECEIPT_TOP = ("logs", "port", "card", "original", "ledger", "dropobs", "improvement", "extension")
_STAMP_SUFFIX = re.compile(r"_\d{8}T\d{6}Z$")
_RUN_FROM = re.compile(r"\brun\s+(?:it\s+|this\s+(?:script|file|do-file)\s+)?from\b(?P<rest>[^\n]*)", re.I)
_CWD_FALLBACK = ["", "original"]      # a deposit-folder cwd arises only from a header that names it
_PATHISH = re.compile(r"^[\w./~+@%=,\[\]()-]+$")
# file-use contexts, matched on the string-blanked code line ('' stands for every literal)
_CTX = {
    "stata": {
        "glob": re.compile(r":\s*dir\s+''\s+files\s+''", re.I),
        "exists": re.compile(r"\bconfirm\s+file\b|\bfileexists\s*\(", re.I),
        "read": re.compile(r"\bfileread\s*\(|\busing\b|^\s*(?:(?:qui\w*|noi\w*|cap\w*)\s+)*"
                           r"(?:use|do|run|include|type|append|merge|joinby|copy|infile|insheet|infix|"
                           r"import(?:\s+\w+)?|hexdump|cat|file\s+open|filefilter|checkfile|sysuse)\b", re.I),
        "list": re.compile(r"^\s*foreach\b.*\bin\b", re.I),
        "assign": re.compile(r"^\s*(?:local|global)\s+\w+\s*(?:=\s*)?''\s*$", re.I),
    },
    "matlab": {
        "glob": re.compile(r"\b(?:dir|ls)\s*\("),
        "exists": re.compile(r"\b(?:exist|isfile|isfolder)\s*\("),
        "read": re.compile(r"\b(?:fileread|load|readtable|readmatrix|readcell|readlines|dlmread|csvread|"
                           r"importdata|xlsread|readvars|fopen|jsondecode|textread|imread|tdfread|"
                           r"readstruct|run|type|open)\s*\("),
        "list": re.compile(r"\{\s*''(?:\s*[,;]?\s*'')*\s*\}"),
        "assign": re.compile(r"^\s*\w+\s*=\s*''\s*;?\s*$"),
    },
    "r": {
        "glob": re.compile(r"\b(?:list\.files|Sys\.glob)\s*\("),
        "exists": re.compile(r"\bfile\.(?:exists|info|size|access|mtime)\s*\(|\bdir\.exists\s*\("),
        "read": re.compile(r"\b(?:readLines|read\.csv2?|read\.table|read\.delim|readRDS|load|source|scan|"
                           r"fread|read_csv|read_tsv|read_excel|read_dta|read_xlsx|fromJSON|read_json|"
                           r"readChar|read_rds|read\.dta|readMat|file|read_lines|read\.xlsx|readxl)\s*\("),
        "list": re.compile(r"\bc\s*\(\s*''(?:\s*,\s*'')*\s*\)"),
        "assign": re.compile(r"^\s*[\w.]+\s*(?:<-|=)\s*''\s*$"),
    },
    "python": {
        "glob": re.compile(r"\bglob\s*\(|\.glob\s*\(|\brglob\s*\("),
        "exists": re.compile(r"\bos\.path\.(?:exists|isfile|isdir|getsize|lexists)\s*\(|\bos\.access\s*\(|"
                             r"\bPath\s*\(\s*''\s*\)\s*\.\s*(?:exists|is_file|is_dir|stat)\s*\("),
        "read": re.compile(r"\bopen\s*\(|\bPath\s*\(|\bjson\.load\b|\bloadtxt\s*\(|\bgenfromtxt\s*\(|"
                           r"\bread_(?:csv|json|excel|table|stata|parquet|pickle|text)\s*\(|\bloadmat\s*\(|"
                           r"\bnp\.load\s*\(|\bos\.listdir\s*\(|\bos\.stat\s*\(|\bos\.scandir\s*\(|"
                           r"\bshutil\.copy\w*\s*\(|\bcsv\.reader\s*\(|\bload_workbook\s*\(|\bopen_workbook\s*\("),
        "list": re.compile(r"[\[(]\s*''(?:\s*,\s*'')+\s*,?\s*[\])]"),
        "assign": re.compile(r"^\s*\w+\s*=\s*''\s*$"),
    },
}
_CTX["generic"] = _CTX["python"]
_STATA_DIR_MACRO = re.compile(r':\s*dir\s+"(?P<d>[^"]*)"\s+files\s+"(?P<p>[^"]*)"', re.I)
_R_LIST_FILES = re.compile(r'\blist\.files\s*\(\s*(?:path\s*=\s*)?(?P<q>["\'])(?P<d>[^"\']*)(?P=q)'
                           r'(?:\s*,\s*(?:pattern\s*=\s*)?(?P<pq>["\'])(?P<p>[^"\']*)(?P=pq))?')
_JOIN_CALL = {                      # all-literal path joins collapsed into one literal before the scan
    "matlab": re.compile(r"\bfullfile\s*\(\s*((?:'[^']*'\s*,\s*)+'[^']*')\s*\)"),
    "r": re.compile(r"\b(?:file\.path|paste0)\s*\(\s*((?:\"[^\"]*\"\s*,\s*)+\"[^\"]*\")\s*\)"),
    "python": re.compile(r"\bos\.path\.join\s*\(\s*((?:\"[^\"]*\"\s*,\s*)+\"[^\"]*\")\s*\)|"
                         r"\bPath\s*\(\s*(\"[^\"]*\")\s*\)((?:\s*/\s*\"[^\"]*\")+)"),
}


TREE_PREFIX_DEFAULT = "cases"      # --tree-prefix: the directory a tree listing's case folders sit under


class CaseTree:
    """The files a case ships (relative paths, archive/ excluded), from a case folder walk or
    from a file listing of a directory of case folders (`<prefix>/<token>/<path>` lines)."""

    def __init__(self, files, source):
        self.files = set(f for f in files if not f.startswith("archive/"))
        self.dirs = set()
        for f in self.files:
            parts = f.split("/")
            for k in range(1, len(parts)):
                self.dirs.add("/".join(parts[:k]))
        self.source = source

    @classmethod
    def from_case_dir(cls, case_dir):
        if not os.path.isdir(case_dir):
            raise Refusal("no case folder at %s" % case_dir)
        files = []
        for root, dnames, fnames in os.walk(case_dir):
            rel = os.path.relpath(root, case_dir)
            if rel == ".":
                dnames[:] = [d for d in dnames if d not in ("archive", ".git")]
                rel = ""
            for fn in fnames:
                files.append((rel + "/" + fn) if rel else fn)
        return cls(files, "case:%s" % case_dir)

    @classmethod
    def from_tree_list(cls, tree_list, case_token, tree_prefix=TREE_PREFIX_DEFAULT):
        if not os.path.isfile(tree_list):
            raise Refusal("no tree list at %s" % tree_list)
        top = (tree_prefix or "").strip("/")
        prefix = ("%s/%s/" % (top, case_token)) if top and top != "." else "%s/" % case_token
        files = []
        with open(tree_list, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if line.startswith("./"):                   # `find . -type f` prints ./<prefix>/...
                    line = line[2:]
                if line.startswith(prefix):
                    rel = line[len(prefix):]
                    if rel and not rel.endswith("/"):       # a directory line is no file entry
                        files.append(rel)
        if not files:
            raise Refusal("no %s<path> line in the tree list %s (--tree-prefix names the directory "
                          "the case folders are listed under)" % (prefix, tree_list))
        return cls(files, "tree-list:%s" % case_token)

    def exists(self, p):
        return p in self.files or p in self.dirs

    def glob(self, pattern):
        import fnmatch
        pattern = _posix_norm(pattern)
        d, base = (pattern.rsplit("/", 1) + [""])[:2] if "/" in pattern else ("", pattern)
        out = []
        for f in self.files:
            fd, fb = (f.rsplit("/", 1) + [""])[:2] if "/" in f else ("", f)
            if fd == d and fnmatch.fnmatchcase(fb, base):
                out.append(f)
        return sorted(out)

    def regex_in_dir(self, d, pattern):
        d = _posix_norm(d)
        try:
            rx = re.compile(pattern)
        except re.error:
            return []
        out = []
        for f in self.files:
            fd, fb = (f.rsplit("/", 1) + [""])[:2] if "/" in f else ("", f)
            if fd == d and rx.search(fb):
                out.append(f)
        return sorted(out)

    def candidates(self, p, top=None):
        """Shipped files under the receipt folder the literal names (default: the path's top
        folder) whose name carries the literal's stem (extension and a `_<stamp>` suffix
        stripped); a stem shorter than 3 characters names nothing."""
        top = top or p.split("/")[0]
        base = p.rsplit("/", 1)[-1]
        stem = _STAMP_SUFFIX.sub("", os.path.splitext(base)[0])
        if len(stem) < 3 or not re.search(r"[A-Za-z0-9]", stem):
            return []
        return sorted(f for f in self.files if f.split("/")[0] == top and stem in f.rsplit("/", 1)[-1])


def _posix_norm(p):
    import posixpath
    p = p.replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    q = posixpath.normpath(p) if p else ""
    return "" if q == "." else q


def _family_key(f):
    d, b = (f.rsplit("/", 1) + [""])[:2] if "/" in f else ("", f)
    s, e = os.path.splitext(b)
    return (d, _STAMP_SUFFIX.sub("", s), e)


def _family(cands):
    """(dir, stem, ext) when every candidate is `<stem>.<ext>` or `<stem>_<stamp>.<ext>` in one
    folder -- one stem family a glob `<stem>*.<ext>` names; None otherwise."""
    keys = {_family_key(f) for f in cands}
    if len(keys) != 1:
        return None
    d, s, e = keys.pop()
    return (d, s, e) if s else None


def _expected_stem(path):
    """The timestamped name's stem for a receipt literal: `logs/<x>.<ext>` -> `<x>`, `logs/out/<x>.<ext>`
    -> `out_<x>` (a subfolder is folded into the name with `_`), a `_<stamp>` suffix dropped."""
    parts = path.split("/")
    stem = _STAMP_SUFFIX.sub("", os.path.splitext(parts[-1])[0])
    return "_".join(parts[1:-1] + [stem]) if len(parts) > 2 and parts[0] == "logs" else stem


def _pick_family(cands, expected):
    """(family, files): the one stem family when every candidate shares it; else, among several
    families, the one whose stem IS the literal's expected stem; else (None, [])."""
    fam = _family(cands)
    if fam is not None:
        return fam, list(cands)
    groups = {}
    for f in cands:
        groups.setdefault(_family_key(f), []).append(f)
    exact = [(k, v) for k, v in groups.items() if k[1] == expected]
    if len(exact) == 1:
        k, v = exact[0]
        return (k[0], k[1], k[2]), sorted(v)
    return None, []


def declared_cwd(raw):
    """[cwd, ...] from the header's "Run from" line: the declared cwd first (case root '',
    'original', or the deposit folder), or the fallback list when no line declares one."""
    head = "\n".join(raw.split("\n")[:80])
    m = _RUN_FROM.search(head)
    if not m:
        return list(_CWD_FALLBACK), None
    rest = m.group("rest")
    t = rest.split(":")[0] if rest.split(":")[0].strip() else rest
    tl = t.lower()

    def declared(first, how="header"):     # the declared cwd first, the others after it: a path
        rest_ = [c for c in _CWD_FALLBACK if c not in first]   # that resolves only from another
        return list(first) + rest_, how                        # cwd is a contradiction, not a miss
    # a listed case path, whatever directory the case folders sit under (--tree-prefix, not a
    # literal): <prefix>/<case>/ is the case root, <prefix>/<case>/original/ the original folder,
    # and under `--tree-prefix .` the one-segment <case>/ and <case>/original/ likewise; the FIRST
    # directory path of the line decides (a later one names an output, not the cwd), `original/`
    # is never a segment of the case path, a leading ./ is dropped, an archive/... path is the
    # deposit's (below), ../ is no listing
    mp = next((m for m in re.finditer(
        r"(?<![\w./-])(?:\./)?(?!archive/)((?:(?!original/)\w[\w.-]*/)*)(original/?)?(?=[\s.):;,`'\"]|$)", tl)
        if m.group(1) or m.group(2)), None)
    if mp:
        if mp.group(2) or "original" in tl[:mp.start()]:   # `original/ (writes output/figs/)`
            return declared(["original"])
        return declared([""])
    if re.search(r"\bcase\s+(?:folder|root|directory|dir)\b|\bcase-folder\b", tl):
        return declared([""])
    if re.search(r"\bdeposit\s+(?:root|folder|directory)\b|^\s*archive/|\bthe\s+archive\b", tl):
        ma = re.search(r"archive/[\w./-]*", tl)
        if ma:
            return declared([_posix_norm(ma.group(0))])
        return declared(["archive/deposit", "archive"], "header-deposit")
    if "original" in tl:
        return declared(["original"])
    if re.search(r"\banywhere\b", tl):
        return list(_CWD_FALLBACK), None
    if re.search(r"\broot\b", tl):
        return declared([""])
    return list(_CWD_FALLBACK), None


def _string_spans(line, engine):
    """[(qstart, qend, cstart, cend)] of every string literal on a code line, quote rules of
    `_strip_comment` (Stata: double quotes only; MATLAB: a `'` after a word is a transpose)."""
    quotes = '"' if engine == "stata" else "'\""
    out, in_q, i, n, qs = [], None, 0, len(line), 0
    while i < n:
        ch = line[i]
        if in_q:
            if ch == in_q:
                if engine == "matlab" and line[i + 1:i + 2] == in_q:
                    i += 2
                    continue
                out.append((qs, i + 1, qs + 1, i))
                in_q = None
            elif ch == "\\" and engine in ("r", "python", "generic"):
                i += 1
            i += 1
            continue
        if ch in quotes:
            if engine == "matlab" and ch == "'":
                prev = line[i - 1] if i else ""
                if prev and (prev.isalnum() or prev in "_)]}'."):
                    i += 1
                    continue
            in_q, qs = ch, i
            i += 1
            continue
        i += 1
    return out


def _prejoin(c, engine):
    """Collapse all-literal path joins (fullfile / file.path / os.path.join / Path(a) / b) into
    one literal so the joined path is what gets resolved. Returns (line, changed)."""
    rx = _JOIN_CALL.get(engine)
    if rx is None or not rx.search(c):
        return c, False

    def repl(m):
        if m.lastindex and m.lastindex >= 3 and m.group(3):
            parts = [m.group(2)] + re.findall(r"\"[^\"]*\"", m.group(3))
        else:
            parts = re.findall(r"'[^']*'|\"[^\"]*\"", m.group(1) or "")
        q = parts[0][0]
        return q + "/".join(p[1:-1] for p in parts) + q
    return rx.sub(repl, c), True


def _ctx_kind(cs, engine):
    ctx = _CTX.get(engine, _CTX["generic"])
    if engine == "stata" and re.search(r"\bconfirm\s+new\s+file\b", cs, re.I):
        return None
    for kind in ("glob", "exists", "read", "list", "assign"):
        if ctx[kind].search(cs):
            return kind
    return None


def _receipt_path(cwd, lit):
    """("receipt", path, folder) when the literal itself names a receipt folder (its first
    component after any leading `../` is logs/, port/, ...) and the path it reaches from `cwd`
    stays inside the case; ("escape", None, folder) when it walks out of the case from there;
    ("other", None, None) for everything else -- an absolute path or a concatenation fragment
    (`/TABLE_II.csv`), a deposit path (`archive/...`, `data/x.dta`), a bare name."""
    p = _posix_norm(lit.replace("\\", "/").rstrip("/"))
    if not p or p.startswith("/"):
        return ("other", None, None)
    parts = p.split("/")
    k = 0
    while k < len(parts) and parts[k] == "..":
        k += 1
    if k >= len(parts) or parts[k] not in _RECEIPT_TOP:
        return ("other", None, None)
    folder = parts[k]
    q = _posix_norm((cwd + "/" + p) if cwd else p)
    if q == ".." or q.startswith("../"):
        return ("escape", None, folder)
    return ("receipt", q, folder)


def receipt_scan(code, raw, engine, tree):
    """Hits of `unshipped_receipt`: (hits, records, cwd_report). Every record carries what
    `fix` needs (line, spans, kind, cwd, resolved path, candidates, stem family)."""
    cwds, how = declared_cwd(raw)
    raw_lines = raw.split("\n")
    hits, records = [], []
    resolved_under = {}
    for i, (c, _l) in enumerate(code, 1):
        if not c.strip() or '"' not in c and "'" not in c and not re.search(r"\b(?:foreach|local|global)\b", c):
            continue
        cj, joined = _prejoin(c, engine)
        cs = _blank_strings(cj, engine)
        kind = _ctx_kind(cs, engine)
        if kind is None:
            continue
        raw_line = raw_lines[i - 1] if i - 1 < len(raw_lines) else ""
        raw_ok = (not joined) and raw_line.startswith(cj)
        items = []                        # (qstart, qend, cstart, cend, literal, kind, consumed_by)
        consumed = []
        if engine == "stata":
            for m in _STATA_DIR_MACRO.finditer(cj):
                items.append((m.start(), m.end(), m.start(), m.end(),
                              _posix_norm(m.group("d") + "/" + m.group("p")) if m.group("d") else m.group("p"),
                              "glob", "dir-macro"))
                consumed.append((m.start(), m.end()))
        if engine == "r":
            for m in _R_LIST_FILES.finditer(cj):
                pat = m.group("p")
                items.append((m.start(), m.end(), m.start(), m.end(), m.group("d"),
                              "rdir", pat.replace("\\\\", "\\") if pat is not None else None))
                consumed.append((m.start(), m.end()))
        for qs, qe, s, e in _string_spans(cj, engine):
            if any(a <= qs < b for a, b in consumed):
                continue
            items.append((qs, qe, s, e, cj[s:e], kind, None))
        if engine == "stata" and kind in ("list", "assign"):
            for m in re.finditer(r"(?<![\w\"`$/])(?:%s)/[^\s\"]+" % "|".join(_RECEIPT_TOP), cs):
                items.append((m.start(), m.end(), m.start(), m.end(), m.group(0), kind, "bare"))
        for qs, qe, s, e, lit, k, extra in items:
            lit_n = lit.strip()
            if not lit_n or not _PATHISH.match(lit_n) or re.search(r"[`$%]", lit_n):
                continue
            if "/" not in lit_n and lit_n not in _RECEIPT_TOP:
                continue
            wildcard = k == "glob" or any(ch in lit_n for ch in "*?")
            per_cwd = []                      # (cwd, status, path, resolves)
            folder = None
            for cwd in cwds:
                st, p, fld = _receipt_path(cwd, lit_n)
                folder = folder or fld
                ok = False
                if st == "receipt":
                    if k == "rdir":
                        ok = bool(tree.regex_in_dir(p, extra)) if extra else tree.exists(p)
                    elif wildcard:
                        ok = bool(tree.glob(p))
                    else:
                        ok = tree.exists(p)
                per_cwd.append((cwd, st, p, ok))
            as_receipt = [x for x in per_cwd if x[1] == "receipt"]
            if not as_receipt:
                continue
            resolving = [x for x in as_receipt if x[3]]
            rec = {"line": i, "qstart": qs, "qend": qe, "start": s, "end": e, "literal": lit,
                   "kind": k, "raw_ok": raw_ok, "cwd": as_receipt[0][0], "path": as_receipt[0][2],
                   "resolved": False, "candidates": [], "family": None, "family_files": [],
                   "contradiction": None, "escapes": False, "cwd_declared": how is not None}
            if how is None:                      # no header: a deposit path from any cwd is not this class
                if any(x[1] == "other" for x in per_cwd):
                    continue
                if resolving:
                    rec["cwd"], rec["path"], rec["resolved"] = resolving[0][0], resolving[0][2], True
                    resolved_under[resolving[0][0]] = resolved_under.get(resolving[0][0], 0) + 1
                    records.append(rec)
                    continue
            else:
                declared = per_cwd[0]
                if declared[1] == "other":
                    continue
                if declared[1] == "receipt":
                    rec["cwd"], rec["path"] = declared[0], declared[2]
                    if declared[3]:
                        rec["resolved"] = True
                        resolved_under[declared[0]] = resolved_under.get(declared[0], 0) + 1
                        records.append(rec)
                        continue
                    if resolving:
                        rec["contradiction"] = resolving[0][0]
                else:                            # escapes the case from the declared cwd
                    rec["escapes"] = True
                    rec["cwd"] = declared[0]
                    if resolving:
                        rec["contradiction"] = resolving[0][0]
                        rec["path"] = resolving[0][2]
            if not wildcard and rec["path"]:
                rec["candidates"] = tree.candidates(rec["path"], top=folder)
                if rec["candidates"]:
                    rec["family"], rec["family_files"] = _pick_family(rec["candidates"], _expected_stem(rec["path"]))
            records.append(rec)
            cwd_name = rec["cwd"] or "case root"
            if rec["contradiction"] is not None:
                detail = ("%r (kind %s) is not shipped from the declared cwd %s but resolves from %s: "
                          "the header and the path contradict each other" % (
                              lit, k, cwd_name, rec["contradiction"] or "case root"))
            elif rec["escapes"]:
                detail = ("%r (kind %s) walks out of the case from the declared cwd %s, and %s is not "
                          "shipped from any cwd either: the header and the path contradict each other" % (
                              lit, k, cwd_name, rec["path"]))
            elif wildcard:
                detail = "%r (kind %s, cwd %s): the glob %s matches no shipped file" % (
                    lit, k, cwd_name, rec["path"])
            else:
                if rec["candidates"]:
                    fam = rec["family"]
                    others = [x for x in rec["candidates"] if x not in rec["family_files"]]
                    cand = ((("one stem family %s/%s*%s%s: " % (fam + (
                        "" if not others else " (the exact expected stem)",))) + ", ".join(rec["family_files"][:6])
                             + ("; other files with the stem: " + ", ".join(others[:4]) if others else ""))
                            if fam else ", ".join(rec["candidates"][:6]) + (" ..." if len(rec["candidates"]) > 6 else ""))
                    detail = "%r (kind %s, cwd %s): %s is not shipped; the tree carries %d file(s) with its stem: %s" % (
                        lit, k, cwd_name, rec["path"], len(rec["candidates"]), cand)
                else:
                    detail = "%r (kind %s, cwd %s): %s is not shipped and no file under %s/ carries its stem" % (
                        lit, k, cwd_name, rec["path"], folder or rec["path"].split("/")[0])
                if how is None:
                    detail += " (no Run-from header: tried cwd %s)" % ", ".join(
                        (x or "case root") for x in cwds)
            hits.append((i, detail))
    cwd_report = {"declared": (cwds[0] if how else None), "how": how or "none",
                  "tried": (cwds[:1] if how else cwds), "resolved_under": resolved_under}
    return hits, records, cwd_report


# ---- fix: the two rewrites (R1 receipts by shipped name, R2 half-unit tolerance) ---------------

def _half_unit(u):
    """u/2 as a plain decimal string; u a Fraction (exact) or a float."""
    from decimal import Decimal
    from fractions import Fraction
    try:
        d = (Decimal(u.numerator) / (Decimal(u.denominator) * 2)) if isinstance(u, Fraction) else Decimal(str(u)) / 2
    except Exception:
        return None
    return format(d.normalize(), "f")


def _round_unit_exact(args, div, engine):
    """The rounding unit as an exact Fraction (the grid the literal must lie on); None when it
    is not a literal. Same reading as `_round_unit`."""
    from fractions import Fraction
    if len(args) == 1:
        u = Fraction(1)
    elif len(args) == 2:
        a2 = re.sub(r"^(?:digits|n)\s*=\s*", "", args[1].strip()).replace("−", "-")
        try:
            v = Fraction(a2)
        except (ValueError, ZeroDivisionError):
            return None
        if engine == "stata":
            u = v
        else:
            if v.denominator != 1:
                return None
            u = Fraction(1, 10 ** int(v)) if v >= 0 else Fraction(10 ** (-int(v)))
    else:
        return None
    if div is not None:
        try:
            k = Fraction(div)
        except (ValueError, ZeroDivisionError):
            return None
        if k == 0:
            return None
        u = u / k
    return u


def _split_args(inner):
    out, depth, cur = [], 0, ""
    for ch in inner:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [a.strip() for a in out]


def _round_unit(fn, args, div, engine):
    """The rounding unit u of `fn(args) / div`: Stata round(x, u); MATLAB round(x, d) digits and
    round(x*k)/k; R/python round(x, d). None when it is not a literal."""
    u = None
    if len(args) == 1:
        u = 1.0
    elif len(args) == 2:
        a2 = re.sub(r"^(?:digits|n)\s*=\s*", "", args[1].strip())
        v = _safe_eval(a2, engine)
        if v is None:
            return None
        if engine == "stata":
            u = v
        else:
            if v != int(v):
                return None
            u = 10.0 ** (-int(v))
    else:
        return None
    if div is not None:
        k = _safe_eval(div, engine)
        if k is None or k == 0:
            return None
        u = u / k
    return u


def _find_round_calls(line):
    """[(start, end, fn, args, div)] for every rounding call with balanced parens, an optional
    `/ k` divisor included in the span."""
    out = []
    for m in re.finditer(r"\b(round|floor|ceil|fix|trunc|int)\s*\(", line, re.I):
        depth, j = 1, m.end()
        while j < len(line) and depth:
            if line[j] == "(":
                depth += 1
            elif line[j] == ")":
                depth -= 1
            j += 1
        if depth:
            continue
        inner = line[m.end():j - 1]
        end, div = j, None
        md = re.match(r"\s*/\s*(\d+(?:\.\d+)?)", line[j:])
        if md:
            div = md.group(1)
            end = j + md.end()
        out.append((m.start(), end, m.group(1), _split_args(inner), div))
    return out


def rewrite_round_eq(line, engine):
    """`round(x, u) == lit` / `lit == round(x, u)` -> `abs(round(x, u) - lit) < u/2` on one
    raw line. Returns (new_line, n_rewrites, refusal_reason)."""
    edits = []
    for s, e, fn, args, div in _find_round_calls(line):
        u = _round_unit(fn, args, div, engine)
        call = line[s:e]
        ma = re.match(r"\s*==\s*(" + _DEC_LIT + r")(?![\w.])", line[e:])
        mb = None
        if not ma:
            mb = re.search(r"(?<![\w.])(" + _DEC_LIT + r")\s*==\s*$", line[:s])
        if not (ma or mb):
            continue
        if u is None:
            return line, 0, "cannot read the rounding unit of %r (not a literal)" % call
        uf = _round_unit_exact(args, div, engine)
        lit = (ma.group(1) if ma else mb.group(1)).replace("−", "-").replace("+", "")
        # the literal must lie on the u-grid -- `round(share, 1) == 2.34` is an
        # authoring defect (a typo or the wrong unit), not a float-equality one; a tolerance would
        # change its meaning, so it is refused
        try:
            from fractions import Fraction
            on_grid = uf is not None and (Fraction(lit) / uf).denominator == 1
        except (ValueError, ZeroDivisionError):
            on_grid = False
        if not on_grid:
            return line, 0, ("the literal %s is not on the grid of %r (unit %s): an off-grid literal is an "
                             "authoring defect the tolerance must not paper over" % (
                                 lit, call, uf if uf is not None else "?"))
        half = _half_unit(uf)
        if half is None:
            return line, 0, "cannot format u/2 for %r" % call
        sign = "+" if lit.startswith("-") else "-"
        lit_abs = lit.lstrip("-")
        new = "abs(%s %s %s) < %s" % (call, sign, lit_abs, half)
        if ma:
            edits.append((s, e + ma.end(), new))
        else:
            edits.append((mb.start(1), e, new))
    for s, e, new in sorted(edits, reverse=True):
        line = line[:s] + new + line[e:]
    return line, len(edits), None


def _r_regex_escape(s):
    return re.sub(r"([.+*?^$()\[\]{}|\\])", r"\\\\\1", s)


def _rel_dir(cwd, d):
    import posixpath
    return posixpath.relpath(d or ".", cwd or ".")


def _engine_display_name(path, engine, raw):
    """The engine name the not-executed line states: the generated header's own
    `engine: <name>` line, else the extension's engine, else "the original engine"."""
    m = re.search(r"(?m)^\s*(?:%|\*|#|//|!)+\s*case: .*?\bengine: (.+?)\s*$", raw)
    if m:
        return m.group(1).strip()
    return _ENGINE_NAME_BY_EXT.get(os.path.splitext(path)[1].lower(), "the original engine")


# the comment mark a header line opens with, as the rewriter re-emits it: a line mark (%, *,
# #, //, !, ;, and the EViews ' on a .prg program) is copied; a block mark (/* or (*) is
# re-emitted with its closer when the line closes its own comment, and refused otherwise
_MARK_RE = re.compile(r"^(\s*)((?:%|\*|#|//|!|;)+\s?|/\*\s?|\(\*\s?)")
_MARK_RE_BY_EXT = {".prg": re.compile(r"^(\s*)((?:%|\*|#|//|!|;|')+\s?|/\*\s?|\(\*\s?)")}


def _line_mark(line, ext=""):
    """-> (indent + mark, closer) for a comment line the rewriter can re-emit, else None."""
    m = _MARK_RE_BY_EXT.get(ext, _MARK_RE).match(line)
    if not m:
        return None
    indent, mark = m.group(1), m.group(2)
    if mark.strip() == "/*":
        return (indent + mark, " */") if line.rstrip().endswith("*/") else None
    if mark.strip() == "(*":
        return (indent + mark, " *)") if line.rstrip().endswith("*)") else None
    return indent + mark, ""


_CONT_MARK_RE = re.compile(r"^(\s*(?:\*+\s?)?)")      # a block-comment line's own prefix: indent, `*` run


def _header_marks(lines, i, kind, ext=""):
    """-> (prefix, closer) for the not-executed line and (prefix, closer) for the versions
    line, for the header line `i` of comment kind `kind` (from _comment_texts), else None when
    the rewriter cannot re-emit its mark. A line behind its own mark, or a self-closed block
    comment, re-emits that mark (the closer kept on both lines). A block comment that stays
    open is rewritten with the file's own continuation prefix, which keeps the block exactly
    where it was: an opener line keeps its opener and the versions line takes the `*`-led
    prefix of the line that follows (bare when that line is bare); a line inside the block
    keeps its own prefix on both lines; a line that closes the block keeps the closer last, on
    the versions line only. Every new line is comment text of the same block -- neither
    sentence can carry an opener or a closer, since the engine word is vocabulary and the
    version phrase came from inside this very comment -- so the block opens and closes where
    it did. A closer mid-line (code after it on the same line) is not re-emitted: None."""
    line = lines[i]
    if kind in ("line", "self-closed"):
        lm = _line_mark(line, ext)
        return (lm, lm) if lm else None
    if kind == "open":
        m = _MARK_RE.match(line)
        if not m:
            return None
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        cm = _CONT_MARK_RE.match(nxt)
        cont = cm.group(1) if cm and cm.group(1).strip() and not nxt.strip().startswith(("*/", "*)")) else m.group(1)
        return (m.group(1) + m.group(2), ""), (cont.rstrip() + " " if cont.strip() else cont, "")
    if kind in ("body", "close"):
        pre = _CONT_MARK_RE.match(line).group(1)
        pre = pre.rstrip() + " " if pre.strip() else pre
        return (pre, ""), (pre, (" " + line.rstrip()[-2:]) if kind == "close" else "")
    return None                                        # "closed-mid" / "close-mid": code follows the closer


def _written_by_line(text):
    """The neutral authoring line kept from a generated block's token line: `Written by
    <generator clause>.`, the clause after `generated by` up to its semicolon as written ('' when
    there is none)."""
    m = re.search(r"generated by\s+(.*?)\s*(?:;|$)", text)
    clause = re.sub(r"\s+(?:from|by|on)$", "", re.sub(r"[\s,.:]+$", "", m.group(1))) if m else ""
    return "Written by %s." % clause if clause else ""


def _written_from_line(src):
    """The neutral authoring line kept from the one-line prose form: `Written from <source>.`, the
    words between `was authored from` and `has NOT been executed`, a trailing `and` and punctuation
    dropped ('' when there are none)."""
    s = re.sub(r"(?:[\s,;:]+and)?[\s,;:]*$", "", (src or "").strip())
    return "Written from %s." % s if s else ""


def stale_header_rewrite(lines, path, engine, raw):
    """-> (replacements {line_no: [new lines] | []}, rewrites, refusals) for the stale header
    forms `fix` rewrites into the not-executed header (WORKFLOW.md 4), the script's authoring
    source kept on a neutral line after it: the generated AUTHORED-NOT-RUN block (the engine
    version(s) kept, the generator clause kept as `Written by <generator> from <source>.`, the
    basis line(s) kept as written) and the one-line prose "<script> was authored from
    <source> and has NOT been executed - no <engine> ... We believe it
    verifies on genuine <versions>." (the engine and the version phrase kept, the authoring
    clause kept as `Written from <source>.`). A multi-line authoring narrative or an authoring
    clause on an executed script is refused: that rewrite is a hand's."""
    reps, rewrites, refusals = {}, [], []
    ext = os.path.splitext(path)[1].lower()
    n = _header_window(lines, engine, ext)
    texts = _comment_texts(lines, engine, ext, n)
    pin = _stata_version_pin(_code_lines(raw, engine)) if engine == "stata" else None
    i = 0
    while i < n:
        text, kind = texts[i]
        if text is None or not _STALE_HEADER_RE.search(text):
            i += 1
            continue
        ln = i + 1
        lm = _header_marks(lines, i, kind, ext)
        if lm is None:               # a mark the rewriter cannot re-emit
            refusals.append(("stale_header", ln, "a comment mark the rewriter cannot re-emit (a block comment "
                             "whose closer sits mid-line, code after it): rewrite it by hand into the "
                             "not-executed header (WORKFLOW.md 4)"))
            i += 1
            continue
        (mark, closer), (mark2, closer2) = lm
        mid = closer2 if closer2 == closer else ""     # a middle line's closer: only where each line closes
        if _GENERATED_BLOCK_RE.match(text):
            # a generated block: token line, the not-executed sentence, the versions line
            # (possibly wrapped), the basis line(s) -- up to the Run-from line or a blank; the
            # sentence and the versions lines are replaced, the basis line(s) kept as written
            j, versions, state, drop = i + 1, [], None, []   # state: None | "versions" | "basis"
            while j < n:
                t = texts[j][0]
                if t is None or not t.strip() or _HEADER_STOP_RE.match(t):
                    break
                if t.startswith("script has NOT been executed"):
                    drop.append(j)
                elif t.startswith("Engine version(s) it is believed to verify on:"):
                    state = "versions"
                    versions.append(t.split(":", 1)[1].strip())
                    drop.append(j)
                elif t.startswith("basis:"):
                    state = "basis"                     # the line and its continuations stay
                elif state == "versions":
                    versions.append(t.strip())
                    drop.append(j)
                elif state == "basis":
                    pass                                # a wrapped basis line: kept too
                else:
                    break
                j += 1
            ver = " ".join(versions).strip().rstrip(",.").strip() or _VERSION_PLACEHOLDER
            eng = _engine_display_name(path, engine, raw)
            ver, why, _cls = _settle_version_field(ver, eng)
            if why:
                refusals.append(("stale_header", ln, "the version line %s: rewrite it by hand into the "
                                 "not-executed header (WORKFLOW.md 4: an engine name and version only)" % why))
                i = j
                continue
            other = _engine_mismatch(eng, ver)
            if other is not None:
                refusals.append(("stale_header", ln, "the engine the header would state (%s) is not the engine "
                                 "the version line names (%s): rewrite it by hand into the not-executed "
                                 "header (WORKFLOW.md 4)" % (eng, other)))
                i = j
                continue
            if pin and eng == "Stata":                  # the pin follows the mismatch gate
                ver = _apply_version_pin(ver, pin)
            authoring = _written_by_line(text)
            new = [mark + NOT_EXECUTED_TOKEN + " this script has not been executed on %s." % eng + closer,
                   mark2 + VERSIONS_LEAD + " " + ver + "." + (mid if authoring else closer2)]
            if authoring:
                new.append(mark2 + authoring + closer2)
            reps[ln] = new
            for k in drop:
                reps[k + 1] = []
            rewrites.append(("stale_header", ln, lines[i].strip(), new[0].strip()))
            i = j
            continue
        m = _PROSE_FORM_RE.match(text.strip())
        if m:
            w = _engine_word(m.group("clause")) or _engine_word(m.group("eng2"))
            eng = _ENGINE_DISPLAY.get(w, w) if w else \
                _ENGINE_NAME_BY_EXT.get(os.path.splitext(path)[1].lower())
            if eng is None:
                refusals.append(("stale_header", ln, "the line names no engine (%r) and the extension "
                                 "names none: rewrite it by hand into the not-executed header (WORKFLOW.md 4)"
                                 % ((m.group("clause") or "").strip()[:40],)))
                i += 1
                continue
            ver = (m.group("ver") or "").strip().rstrip(".").strip() or _VERSION_PLACEHOLDER
            ver, why, _cls = _settle_version_field(ver, eng)
            if why:
                refusals.append(("stale_header", ln, "the version line %s: rewrite it by hand into the "
                                 "not-executed header (WORKFLOW.md 4: an engine name and version only)" % why))
                i += 1
                continue
            other = _engine_mismatch(eng, ver)
            if other is not None:
                refusals.append(("stale_header", ln, "the engine the header would state (%s) is not the engine "
                                 "the version phrase names (%s): rewrite it by hand into the not-executed "
                                 "header (WORKFLOW.md 4)" % (eng, other)))
                i += 1
                continue
            if pin and eng == "Stata":                  # the pin follows the mismatch gate
                ver = _apply_version_pin(ver, pin)
            authoring = _written_from_line(m.group("src"))
            new = [mark + NOT_EXECUTED_TOKEN + " this script has not been executed on %s." % eng + closer,
                   mark2 + VERSIONS_LEAD + " " + ver + "." + (mid if authoring else closer2)]
            if authoring:
                new.append(mark2 + authoring + closer2)
            reps[ln] = new
            rewrites.append(("stale_header", ln, lines[i].strip(), new[0].strip()))
            i += 1
            continue
        what = ("an authoring clause on an executed script" if re.search(r"(?i)\bexecuted on\b", text)
                and not re.search(r"(?i)\bnot (?:been )?executed", text)
                else "a multi-line authoring narrative")
        refusals.append(("stale_header", ln, "%s: rewrite it by hand into the not-executed header "
                         "(WORKFLOW.md 4: two statements, a %s line and the engine version(s) line)"
                         % (what, NOT_EXECUTED_TOKEN)))
        i += 1
    return reps, rewrites, refusals


def written_header_audit(lines, path, engine, raw):
    """The audit of an already-written not-executed header (WORKFLOW.md 4): the `Engine version(s)
    it is written for:` line -- wrapped continuations joined while its parenthetical stays open --
    must be an engine name and version only. -> {"hits": {class: [(line, detail)]}, "reps": {line:
    [new] | []}, "rewrites": [...], "refusals": [...]}: class `version_field_narrative` when the
    field carries a parenthetical (fix settles it to the leading tokens, the script's own pin
    preferred), a run claim or provenance pattern, or tokens that name no engine or version (fix
    refuses: rewrite it by hand)."""
    hits = {"version_field_narrative": [], "version_field_requirement": [], "header_engine_mismatch": [],
            "version_field_edition": [], "version_field_two_engines": []}
    out = {"hits": hits, "reps": {}, "rewrites": [], "refusals": []}
    ext = os.path.splitext(path)[1].lower()
    n = _header_window(lines, engine, ext)
    texts = _comment_texts(lines, engine, ext, n)
    i_ne = next((i for i in range(n) if texts[i][0] is not None
                 and texts[i][0].strip().startswith(NOT_EXECUTED_TOKEN)), None)
    if i_ne is None:
        return out
    m = re.search(r"\bexecuted on (.+?)\.\s*$", texts[i_ne][0].strip())
    eng1 = m.group(1).strip() if m else None
    i_v = next((i for i in range(i_ne + 1, n) if texts[i][0] is not None
                and texts[i][0].strip().startswith(VERSIONS_LEAD)), None)
    if i_v is None:
        return out
    field = texts[i_v][0].strip()[len(VERSIONS_LEAD):].strip()
    k = i_v
    depth = field.count("(") - field.count(")")
    while depth > 0 and k + 1 < n and k - i_v < _FIELD_WRAP_MAX:
        nxt = texts[k + 1][0]
        if nxt is None or not nxt.strip() or _HEADER_LEAD_RE.match(nxt.strip()):
            break                          # a code line, a blank line or another header field: no continuation
        k += 1
        field += " " + nxt.strip()
        depth = field.count("(") - field.count(")")
    field = field.strip().rstrip(".").strip()
    ln = i_v + 1
    if depth > 0:                          # the parenthetical never closes: refuse, delete nothing
        why = ("'s parenthetical does not close" + (" before a blank line" if k + 1 < n and texts[k + 1][0] is not None
               and not texts[k + 1][0].strip() else " within its wrap") + " (the lines that follow are not read as its continuation)")
        hits["version_field_narrative"].append((ln, "the version line%s: fix refuses it, a hand's (WORKFLOW.md 4)" % why))
        out["refusals"].append(("version_field_narrative", ln, "the version line%s: settle it by hand (WORKFLOW.md 4)" % why))
        return out
    pin = _stata_version_pin(_code_lines(raw, engine)) if engine == "stata" else None
    settled, why, cls = _settle_version_field(field, eng1)
    # the engine line 1 states must be the engine the (settled) version tokens name: a written
    # header whose two lines disagree is a hand's (a later edit to either line is never re-checked
    # by the rewrite-time invariant)
    other = _engine_mismatch(eng1, settled if settled is not None else field) if eng1 else None
    first2 = _two_engine_first_word(settled or field)
    if eng1 and first2 and _engine_word(eng1) and first2 != _engine_word(eng1):
        other = other or first2                          # a two-engine line whose first engine is not line 1's
    if other is not None:
        hits["header_engine_mismatch"].append((i_ne + 1, "line 1 states %s but the version line names %s: "
                                               "fix refuses it, a hand's (WORKFLOW.md 4)" % (eng1, other)))
        out["refusals"].append(("header_engine_mismatch", i_ne + 1, "line 1 states %s but the version line "
                                "names %s: rewrite the header by hand (WORKFLOW.md 4)" % (eng1, other)))
    pre_pin = settled
    if settled is not None and other is None and pin and eng1 == "Stata":
        settled = _apply_version_pin(settled, pin)      # the pin follows the mismatch gate
    if why:
        hits[cls].append((ln, "the version line %s: fix refuses it, a hand's "
                              "(WORKFLOW.md 4, C9: an engine name and version only)" % why))
        out["refusals"].append((cls, ln, "the version line %s: rewrite it by hand "
                                "(WORKFLOW.md 4, C9: an engine name and version only)" % why))
    elif settled != field:
        norm = _normalise_editions(field)
        edition_only = settled == norm and norm != field    # `Stata 17 (MP)` -> `Stata 17 MP`: punctuation, not narrative
        what = ("carries a parenthetical" if "(" in norm else
                "is not the version the script pins" if pin and settled != pre_pin else
                "names the compiler without the engine" if _TOOLCHAIN_WORD_RE.match(field) else
                "carries a clause after the version tokens")
        two_form = _two_engine_clauses(re.split(r"\s*\(", field, maxsplit=1)[0]) is not None and "(" not in field
        cls_rw = ("version_field_edition" if edition_only else
                  "version_field_two_engines" if two_form else "version_field_narrative")
        if two_form and not edition_only:  # a two-engine line not in the WORKFLOW.md 4 slash form: settled to it
            hits["version_field_two_engines"].append((ln, "the version line names two engines outside the slash "
                                                          "form: fix writes %r (WORKFLOW.md 4: `<engine> "
                                                          "<version> / <engine> <version>`, the engine that runs it first)" % settled))
        if edition_only:                 # reported too, so a file that passes check is a fixed point of fix
            hits["version_field_edition"].append((ln, "the version line carries an edition token in parentheses: "
                                                      "fix writes it without them, %r (WORKFLOW.md 4: "
                                                      "an edition token is part of the version)" % settled))
        elif not two_form:
            hits["version_field_narrative"].append((ln, "the version line %s: fix settles it to %r "
                                                        "(WORKFLOW.md 4: an engine name and version only)"
                                                    % (what, settled)))
        lm = _header_marks(lines, i_v, texts[i_v][1], ext)
        if lm is None or any(texts[j][1] in ("close-mid", "closed-mid") for j in range(i_v, k + 1)):
            out["refusals"].append(("version_field_narrative", ln, "a comment mark the rewriter cannot "
                                    "re-emit (a block comment whose closer sits mid-line): settle the version "
                                    "line by hand (WORKFLOW.md 4)"))
        else:
            (mark, closer), _second = lm
            if k > i_v and texts[k][1] == "close":        # the closer sat on the last wrapped line
                closer = " " + lines[k].rstrip()[-2:]
            new = mark + VERSIONS_LEAD + " " + settled + "." + closer
            out["reps"][ln] = [new]
            for j in range(i_v + 2, k + 2):
                out["reps"][j] = []
            out["rewrites"].append((cls_rw, ln, lines[i_v].strip(), new.strip()))
    return out


def fix_scaffold(path, tree, engine=None):
    """Rewrite the `unshipped_receipt` hits that resolve to one stem family, every
    `exact_double_eq` hit and the `stale_header` forms the rewriter reads (a generated
    block and the one-line prose form). Returns (new_text, rewrites, refusals, cwd_report); a
    refusal is (class, line, reason). Nothing is written here."""
    engine = engine or _ENGINE_BY_EXT.get(os.path.splitext(path)[1].lower(), "generic")
    res = check_scaffold(path, [], engine=engine, tree=tree)
    with open(path, "rb") as fh:
        raw_bytes = fh.read()
    try:                                   # a file the rewriter cannot round-trip is refused: a
        raw = raw_bytes.decode("utf-8")    # latin-1 byte would come back as U+FFFD on a line it
    except UnicodeDecodeError as e:        # never targeted
        raise Refusal("%s does not decode as UTF-8 (byte %d, %s): fix rewrites only what it can "
                      "write back byte for byte; nothing written" % (path, e.start, e.reason))
    # the file's own line ending is re-emitted: an untouched line keeps its ending
    # byte for byte, a rewritten or inserted line takes the file's convention (CRLF when the file is)
    n_crlf = raw.count("\r\n")
    nl = "\r\n" if n_crlf and n_crlf >= raw.count("\n") - n_crlf else "\n"
    src_lines = raw.split("\n")
    endings = [l.endswith("\r") for l in src_lines]
    lines = [l[:-1] if l.endswith("\r") else l for l in src_lines]
    rewrites, refusals = [], []
    new_lines = {}                     # line_no -> list of replacement lines (None = delete)
    counter = [0]

    def names():
        counter[0] += 1
        n = "" if counter[0] == 1 else str(counter[0])
        return {"stata": ("vs_files" + n, "vs_f" + n), "matlab": ("vs_d" + n, None),
                "r": ("vs_files" + n, None), "python": ("vs_files" + n, None)}.get(engine, ("vs_files" + n, None))

    by_line = {}
    for rec in res.get("receipts", []):
        if not rec["resolved"]:
            by_line.setdefault(rec["line"], []).append(rec)
    need_glob_import = False
    bound = {}                         # (cwd, dir, glob) -> the list variable already bound above
    for ln in sorted(by_line):
        recs = sorted(by_line[ln], key=lambda r: r["qstart"], reverse=True)
        cur = lines[ln - 1]
        indent = re.match(r"^\s*", cur).group(0)
        prefix_lines, inline_prefix, delete_next = [], "", False
        cwd = recs[0]["cwd"]
        for rec in recs:
            lit = rec["literal"]
            if rec["contradiction"] is not None or rec["escapes"]:
                refusals.append(("unshipped_receipt", ln, "%r %s the declared cwd: the header or the path "
                                 "needs a hand" % (lit, ("resolves from %s, not from" % (rec["contradiction"] or "case root"))
                                                   if rec["contradiction"] is not None else "walks out of the case from")))
                continue
            if not rec["raw_ok"]:
                refusals.append(("unshipped_receipt", ln, "%r sits on a continuation-joined or join-built line" % lit))
                continue
            if rec["kind"] in ("glob", "rdir"):
                refusals.append(("unshipped_receipt", ln, "the glob %r matches no shipped file" % lit))
                continue
            cands, fam = rec["candidates"], rec["family"]
            if not cands:
                refusals.append(("unshipped_receipt", ln, "%r: no shipped file carries its stem (0 candidates)" % lit))
                continue
            if fam is None:
                refusals.append(("unshipped_receipt", ln, "%r: %d candidates, not one stem family and none with "
                                 "the exact expected stem %r: %s" % (lit, len(cands), _expected_stem(rec["path"]),
                                                                  ", ".join(cands[:6]))))
                continue
            cands = rec["family_files"] or cands
            d, stem, ext = fam
            rel_d = _rel_dir(cwd, d)
            glob_name = stem + "*" + ext
            kind = rec["kind"]
            qs, qe, s, e = rec["qstart"], rec["qend"], rec["start"], rec["end"]
            # the glob must name exactly the family: with tab1_<stamp>.log and tab10_<stamp>.log shipped,
            # `tab1*.log` would let a check pass on the wrong file
            widened = set(tree.glob((d + "/" if d else "") + glob_name)) != set(cands)
            if kind in ("list", "assign") or (widened and len(cands) == 1):
                if len(cands) != 1:
                    refusals.append(("unshipped_receipt", ln, "%r in a list/assignment: %d shipped files in the "
                                     "family, a list entry names one file" % (lit, len(cands))))
                    continue
                newlit = _rel_dir(cwd, cands[0]) if "/" in cands[0] else cands[0]
                cur = cur[:s] + newlit + cur[e:]
                rewrites.append(("unshipped_receipt", ln, lit, newlit))
                continue
            if widened:
                refusals.append(("unshipped_receipt", ln, "%r: the glob %s/%s matches %d shipped files, the family "
                                 "has %d (%s): a glob that widens the check is refused" % (
                                     lit, rel_d, glob_name, len(tree.glob((d + "/" if d else "") + glob_name)),
                                     len(cands), ", ".join(cands[:4]))))
                continue
            key = (cwd, rel_d, glob_name)
            reuse = key in bound
            vf, vw = names()
            if reuse:
                vf = bound[key]
            else:
                bound[key] = vf
            if engine == "stata":
                dir_line = "%slocal %s : dir \"%s\" files \"%s\", respectcase" % (indent, vf, rel_d, glob_name)
                assert_line = "%sassert `: word count `%s'' >= 1" % (indent, vf)
                if kind == "exists":
                    if re.search(r"\bfileexists\s*\(", cur, re.I):
                        prefix_lines += [dir_line]
                        mfe = re.search(r"\bfileexists\s*\(\s*\"[^\"]*\"\s*\)", cur, re.I)
                        cur = cur[:mfe.start()] + "(`: word count `%s'' >= 1)" % vf + cur[mfe.end():]
                        rewrites.append(("unshipped_receipt", ln, lit, "%s/%s" % (rel_d, glob_name)))
                        continue
                    mc = re.match(r"^\s*((?:(?:qui\w*|noi\w*|cap\w*)\s+)*)confirm\s+file\s+\"[^\"]*\"\s*$", cur, re.I)
                    if not mc:
                        refusals.append(("unshipped_receipt", ln, "confirm file in a form the rewriter does not "
                                         "read: %r" % cur.strip()))
                        continue
                    captured = re.search(r"\bcap\w*\b", mc.group(1), re.I) is not None
                    if captured:
                        nxt = lines[ln] if ln < len(lines) else ""
                        if re.match(r"^\s*assert\s+(?:_rc\s*==\s*0|!\s*_rc|_rc\s*!=\s*[1-9]\d*\s*$)\s*$", nxt):
                            delete_next = True
                        else:
                            refusals.append(("unshipped_receipt", ln, "capture confirm file %r with no `assert _rc == 0` "
                                             "on the next line: the _rc handling needs a hand" % lit))
                            continue
                    cur = None
                    prefix_lines += [dir_line, assert_line]
                    rewrites.append(("unshipped_receipt", ln, lit, "%s/%s" % (rel_d, glob_name)))
                    continue
                prefix_lines += ([] if reuse else [dir_line, assert_line]) + [
                    "%slocal %s : word 1 of `%s'" % (indent, vw, vf)]
                cur = cur[:s] + "%s/`%s'" % (rel_d, vw) + cur[e:]
                rewrites.append(("unshipped_receipt", ln, lit, "%s/`%s'" % (rel_d, vw)))
            elif engine == "matlab":
                dir_call = "%s = dir('%s/%s');" % (vf, rel_d, glob_name)
                if kind == "exists":
                    rx = re.compile(r"(~\s*)?\b(exist|isfile)\s*\(\s*" + re.escape(cur[qs:qe]) +
                                    r"\s*(?:,\s*['\"]file['\"]\s*)?\)\s*(==\s*2|==\s*0|~=\s*2|~=\s*0|>\s*0|>=\s*1|~=\s*7|==\s*7)?")
                    mm = rx.search(cur)
                    if not mm:
                        refusals.append(("unshipped_receipt", ln, "exist/isfile in a form the rewriter does not read: %r"
                                         % cur.strip()))
                        continue
                    neg = bool(mm.group(1))
                    suf = re.sub(r"\s+", "", mm.group(3) or "")
                    if suf in ("==0", "~=2", "~=7"):
                        neg = not neg
                    cur = cur[:mm.start()] + ("isempty(%s)" % vf if neg else "~isempty(%s)" % vf) + cur[mm.end():]
                    inline_prefix += "" if reuse else (dir_call + " ")
                else:
                    cur = cur[:qs] + "fullfile(%s(1).folder, %s(1).name)" % (vf, vf) + cur[qe:]
                    inline_prefix += ("" if reuse else (dir_call + " ")) + "assert(~isempty(%s)); " % vf
                rewrites.append(("unshipped_receipt", ln, lit, "%s/%s" % (rel_d, glob_name)))
            elif engine == "r":
                pat = "^%s.*%s$" % (_r_regex_escape(stem), _r_regex_escape(ext))
                if not reuse:
                    prefix_lines.append("%s%s <- list.files(\"%s\", pattern = \"%s\")" % (indent, vf, rel_d, pat))
                if kind == "exists":
                    rx = re.compile(r"\b(?:file\.exists|file\.info|file\.size|file\.access)\s*\(\s*" + re.escape(cur[qs:qe]) + r"\s*\)")
                    mm = rx.search(cur)
                    if not mm:
                        refusals.append(("unshipped_receipt", ln, "file.exists in a form the rewriter does not read: %r"
                                         % cur.strip()))
                        if not reuse:
                            prefix_lines.pop()
                        continue
                    cur = cur[:mm.start()] + "(length(%s) >= 1)" % vf + cur[mm.end():]
                else:
                    prefix_lines.append("%sstopifnot(length(%s) >= 1)" % (indent, vf))
                    cur = cur[:qs] + "file.path(\"%s\", %s[1])" % (rel_d, vf) + cur[qe:]
                rewrites.append(("unshipped_receipt", ln, lit, "%s/%s" % (rel_d, glob_name)))
            else:                                   # python
                need_glob_import = True
                if not reuse:
                    prefix_lines.append("%s%s = sorted(glob.glob(\"%s/%s\"))" % (indent, vf, rel_d, glob_name))
                if kind == "exists":
                    rx = re.compile(r"\b(?:os\.path\.(?:exists|isfile|lexists)|os\.access)\s*\(\s*" + re.escape(cur[qs:qe]) +
                                    r"\s*(?:,[^)]*)?\)|\bPath\s*\(\s*" + re.escape(cur[qs:qe]) +
                                    r"\s*\)\s*\.\s*(?:exists|is_file)\s*\(\s*\)")
                    mm = rx.search(cur)
                    if not mm:
                        refusals.append(("unshipped_receipt", ln, "exists() in a form the rewriter does not read: %r"
                                         % cur.strip()))
                        if not reuse:
                            prefix_lines.pop()
                        continue
                    cur = cur[:mm.start()] + "(len(%s) >= 1)" % vf + cur[mm.end():]
                else:
                    prefix_lines.append("%sassert len(%s) >= 1" % (indent, vf))
                    cur = cur[:qs] + "%s[0]" % vf + cur[qe:]
                rewrites.append(("unshipped_receipt", ln, lit, "%s/%s" % (rel_d, glob_name)))
        out = list(prefix_lines)
        if cur is not None:
            if inline_prefix:
                cur = indent + inline_prefix + cur.lstrip()
            out.append(cur)
        if out != [lines[ln - 1]] or delete_next:
            new_lines[ln] = out
            if delete_next:
                new_lines[ln + 1] = []
    # R2: exact double equality on rounded values
    for ln, _detail in res["hits"]["exact_double_eq"]:
        src = new_lines[ln][-1] if ln in new_lines and new_lines[ln] else lines[ln - 1]
        new, n, why = rewrite_round_eq(src, engine)
        if why:
            refusals.append(("exact_double_eq", ln, why))
            continue
        if n == 0:
            refusals.append(("exact_double_eq", ln, "the equality on this line is in a form the rewriter does not read: %r"
                             % src.strip()))
            continue
        if ln in new_lines and new_lines[ln]:
            new_lines[ln][-1] = new
        else:
            new_lines[ln] = [new]
        rewrites.append(("exact_double_eq", ln, src.strip(), new.strip()))
    # C8: the stale authored-not-run header forms -> the not-executed header
    h_reps, h_rewrites, h_refusals = stale_header_rewrite(lines, path, engine, raw)
    for k, v in h_reps.items():
        if k not in new_lines:
            new_lines[k] = v
    rewrites.extend(h_rewrites)
    refusals.extend(h_refusals)
    # C10: the realized value displayed ahead of the assertion, in the engine's own idiom
    for ln, detail, disp, indent in assert_before_display_scan(_code_lines(raw, engine), engine):
        c10_cls = "display_reduced_precision" if "class display_reduced_precision)" in detail else "assert_before_display"
        if disp is None:
            why = detail.split("fix refuses it (", 1)[1] if "fix refuses it (" in detail else "no display idiom)"
            why = why[:-1] if why.endswith(")") else why   # exactly the one closing paren the hit wrapped the reason in
            refusals.append((c10_cls, ln, "%s: display the engine's value by hand ahead of this "
                             "assertion (WORKFLOW.md 4; C10, verify_scaffold, class %s)" % (why, c10_cls)))
            continue
        if ln in new_lines:
            if not new_lines[ln]:
                continue                               # another class deleted the line on this pass: nothing to display
            new_lines[ln] = [disp] + new_lines[ln]     # ahead of the line another class rewrote on this pass (R2)
        else:
            new_lines[ln] = [disp, lines[ln - 1]]
        rewrites.append((c10_cls, ln, lines[ln - 1].strip(), disp.strip()))   # the full-precision display beside a reduced one, never a deletion
    # the written header's version line (WORKFLOW.md 4): settled to the engine-and-version
    # tokens, or refused
    w = written_header_audit(lines, path, engine, raw)
    for k, v in w["reps"].items():
        if k not in new_lines:
            new_lines[k] = v
    rewrites.extend(w["rewrites"])
    refusals.extend(w["refusals"])
    cr = "\r" if nl == "\r\n" else ""
    out_lines = []
    for k, l in enumerate(lines, 1):
        if k in new_lines:
            out_lines.extend(x + cr for x in new_lines[k])
        else:
            out_lines.append(l + ("\r" if endings[k - 1] else ""))
    if need_glob_import and engine == "python" and not re.search(r"(?m)^\s*(?:import\s+glob\b|from\s+glob\s+import\b)", raw):
        last_import = 0
        for k, l in enumerate(out_lines, 1):
            if re.match(r"^(?:import\s+\w|from\s+\w[\w.]*\s+import\b)", l):
                last_import = k
        if not last_import:                 # no import at all: after the shebang / encoding line and
            while last_import < len(out_lines) and (      # the leading comment block
                    not out_lines[last_import].strip() or out_lines[last_import].lstrip().startswith("#")):
                last_import += 1
        out_lines.insert(last_import, "import glob" + cr)
        rewrites.append(("unshipped_receipt", 0, "", "import glob"))
    return "\n".join(out_lines), rewrites, refusals, res.get("cwd", {})


# every class a rewrite line can carry; the summary prints one column per class
_REWRITE_CLASSES = ("unshipped_receipt", "exact_double_eq", "stale_header", "version_field_narrative",
                    "version_field_edition", "version_field_requirement", "header_engine_mismatch",
                    "version_field_two_engines", "assert_before_display", "display_reduced_precision")


def cmd_fix(args):
    tree, token = _tree_for(args)
    text, rewrites, refusals, cwd = fix_scaffold(args.scaffold, tree, engine=args.engine)
    base = os.path.basename(args.scaffold)
    for cls, ln, old, new in rewrites:
        print("VERIFY-FIX %s line=%s old=%s new=%s" % (cls, ln or "-", json.dumps(old), json.dumps(new)))
    for cls, ln, why in refusals:
        print("VERIFY-FIX-REFUSED %s line=%s reason=%s" % (cls, ln, why))
    out_path = args.out or args.scaffold
    recheck = "-"
    if not refusals and rewrites:
        import tempfile as _tf
        fd, tmpp = _tf.mkstemp(suffix=os.path.splitext(args.scaffold)[1], prefix="verify_fix_")
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        try:
            r2 = check_scaffold(tmpp, [], engine=args.engine, tree=tree)
            _t2, rw2, rf2, _c2 = fix_scaffold(tmpp, tree, engine=args.engine)
        finally:
            os.unlink(tmpp)
        both = (r2["counts"]["unshipped_receipt"] + r2["counts"]["exact_double_eq"]
                + r2["counts"]["stale_header"] + r2["counts"]["version_field_narrative"]
                + r2["counts"]["version_field_requirement"] + r2["counts"]["header_engine_mismatch"]
                + r2["counts"]["version_field_edition"] + r2["counts"]["version_field_two_engines"]
                + r2["counts"]["assert_before_display"] + r2["counts"]["display_reduced_precision"])
        recheck = "CLEAN" if both == 0 else "VIOLATES"
        if rw2 or rf2:
            recheck += ",NOT-IDEMPOTENT"
    # one column per rewrite class, so the columns sum to rewrites= (the refusal-only classes print 0)
    n_by = {cls: sum(1 for r in rewrites if r[0] == cls) for cls in _REWRITE_CLASSES}
    print("VERIFY-FIX-SUMMARY scaffold=%s case=%s cwd=%s rewrites=%d unshipped_receipt=%d exact_double_eq=%d "
          "stale_header=%d version_field_narrative=%d version_field_edition=%d version_field_requirement=%d "
          "header_engine_mismatch=%d version_field_two_engines=%d assert_before_display=%d display_reduced_precision=%d refused=%d recheck=%s "
          "out=%s" % (
              base, token, (cwd.get("declared") if cwd.get("declared") is not None else "ambiguous") or "case root",
              len(rewrites), n_by["unshipped_receipt"], n_by["exact_double_eq"], n_by["stale_header"],
              n_by["version_field_narrative"], n_by["version_field_edition"], n_by["version_field_requirement"],
              n_by["header_engine_mismatch"], n_by["version_field_two_engines"], n_by["assert_before_display"],
              n_by["display_reduced_precision"], len(refusals),
              recheck, "refused" if refusals else ("dry-run" if args.dry_run else (out_path if rewrites else "unchanged"))))
    if refusals:
        raise Refusal("%d hit(s) resolve to no single candidate (see VERIFY-FIX-REFUSED); nothing written"
                      % len(refusals))
    if args.dry_run or not rewrites:
        return 0
    with open(out_path, "w", encoding="utf-8", newline="") as fh:   # the text carries its own endings
        fh.write(text)
    return 0


def case_token_for(scaffold, explicit=None):
    """The case token: --case-token, else the parent of the scaffold's original/ folder, else
    the header's `Case <doi>` line (doi with / -> _), else the scaffold's folder name."""
    if explicit:
        return explicit
    ap = os.path.abspath(scaffold)
    parent = os.path.dirname(ap)
    if os.path.basename(parent) == "original":
        return os.path.basename(os.path.dirname(parent))
    try:
        with open(scaffold, encoding="utf-8", errors="replace") as fh:
            head = "".join(fh.readline() for _ in range(40))
        m = re.search(r"\bCase\s+(10\.\d{4,9}/[^\s(]+)", head)
        if m:
            return m.group(1).replace("/", "_")
    except OSError:
        pass
    return os.path.basename(parent)


def _tree_for(args):
    """(CaseTree, case_token) from --tree-list (with the case token and --tree-prefix) or --case
    (folder walk)."""
    tree_list = getattr(args, "tree_list", None)
    token = case_token_for(args.scaffold, getattr(args, "case_token", None))
    if tree_list:
        prefix = getattr(args, "tree_prefix", None) or TREE_PREFIX_DEFAULT
        return CaseTree.from_tree_list(tree_list, token, prefix), token
    if getattr(args, "case", None):
        return CaseTree.from_case_dir(args.case), os.path.basename(os.path.abspath(args.case))
    raise Refusal("give --case <case_dir> or --tree-list FILE (the case tree the receipts resolve against)")


def check_scaffold(path, cells, engine=None, tree=None):
    """Audit one scaffold. Returns a dict with per-class hit lists and counts; with a CaseTree
    in `tree` the receipt literals are resolved against it (class `unshipped_receipt`, C7) and
    the result carries the records (`receipts`) and the cwd report (`cwd`) `fix` reads."""
    engine = engine or _ENGINE_BY_EXT.get(os.path.splitext(path)[1].lower(), "generic")
    if not os.path.isfile(path):
        raise Refusal("no scaffold at %s" % path)
    with open(path, encoding="utf-8", errors="replace") as fh:
        raw = fh.read()
    hits = {"swallowed": [], "unsatisfiable": [], "exact_double_eq": [], "unshipped_receipt": [],
            "rounded_pin": [], "uncovered": [], "implicit_assert": [], "unconditional": [],
            "stale_header": [], "version_field_narrative": [], "version_field_requirement": [],
            "header_engine_mismatch": [], "version_field_edition": [], "version_field_two_engines": [],
            "assert_before_display": [], "display_reduced_precision": []}
    code = _code_lines(raw, engine)
    code_text = "\n".join(c for c, _ in code)

    # C8 the header convention (WORKFLOW.md 4): an authored-not-run form is stale ----
    hits["stale_header"] = stale_header_scan(raw, engine, os.path.splitext(path)[1].lower())
    # C9 the written header's version line (WORKFLOW.md 4): an engine name and version only
    for cls, rows in written_header_audit(raw.split("\n"), path, engine, raw)["hits"].items():
        hits[cls] = rows

    # C3 unconditional verdicts: a PASS or a CONFIRMED decided by nothing, or no hard-fail path at all --------
    hits["unconditional"] = unconditional_scan(code, engine)
    # C10 the realized value is displayed before the assertion that can stop the run ------
    for ln, detail, _core, _ind in assert_before_display_scan(code, engine):
        hits["display_reduced_precision" if "class display_reduced_precision)" in detail else "assert_before_display"].append((ln, detail))

    # D2 swallowed verdicts -----------------------------------------------------------
    if engine == "matlab":
        stack = []          # open blocks (kind, line): only a `try` popped by `end` is a hit
        for i, (c, _l) in enumerate(code, 1):
            cs = _blank_strings(c, engine)
            m = _ML_OPEN.match(cs)
            if m:
                closed_inline = _ml_closed_inline(cs[m.end():])
                if m.group(1) == "try" and closed_inline:
                    what = "comparison" if _CMP_TOKEN.search(c) else "engine call"
                    hits["swallowed"].append((i, "one-line try/catch encloses a %s: %s" % (
                        what, c.strip()[:70])))
                elif not closed_inline:
                    stack.append((m.group(1), i))
            elif _ML_END.match(cs) and stack:
                kind, start = stack.pop()
                if kind == "try":
                    body = "\n".join(cc for cc, _ in code[start - 1:i])
                    what = "comparison" if _CMP_TOKEN.search(body) else "engine call"
                    hits["swallowed"].append((start, "try/catch block lines %d-%d encloses a %s" % (
                        start, i, what)))
        for kind, start in stack:
            if kind == "try":
                body = "\n".join(cc for cc, _ in code[start - 1:])
                what = "comparison" if _CMP_TOKEN.search(body) else "engine call"
                hits["swallowed"].append((start, "try block opened at line %d is never closed by a "
                                          "line-initial end; encloses a %s" % (start, what)))
    elif engine == "stata":
        for i, (c, _l) in enumerate(code, 1):
            if _STATA_CAP.match(c) and not _STATA_CAP_OK.match(c):
                hits["swallowed"].append((i, "capture on: " + c.strip()[:80]))
    elif engine == "r":
        for i, (c, _l) in enumerate(code, 1):
            if re.search(r"\b(tryCatch|try)\s*\(", c):
                hits["swallowed"].append((i, c.strip()[:80]))
    elif engine == "python":
        for i, (c, _l) in enumerate(code, 1):
            if re.match(r"^\s*(try\s*:|except\b)", c) or re.search(r"\bsuppress\s*\(", c):
                hits["swallowed"].append((i, c.strip()[:80]))

    # D1 unsatisfiable literal-only comparisons + exact double equality on rounded values
    for i, (c, _l) in enumerate(code, 1):
        if not _CMP_TOKEN.search(c):
            continue
        for pat in _UNSAT_PATTERNS:
            for m in pat.finditer(c):
                a_txt, t_txt = m.group("a"), _trim_unbalanced(m.group("t"))
                if _trim_unbalanced(a_txt) != a_txt:        # `round(x, 0.001) == .317`: the left side
                    continue                                # is an argument of a call, not literal-only
                before = c[:m.start("a")].rstrip()
                if before and before[-1] in "_)]" + "0123456789" or (before and before[-1].isalnum()):
                    if a_txt.lstrip()[:1] in "+-*/^":      # `x + 1 == 2`: the left side goes on past a name
                        continue
                a = _safe_eval(a_txt, engine)
                t = _safe_eval(t_txt, engine)
                if a is None or t is None:
                    continue
                if "op" in m.groupdict() and m.group("op"):
                    ok = abs(a) < t if m.group("op") == "<" else abs(a) <= t
                    if not ok:
                        hits["unsatisfiable"].append((i, "|%s| = %.17g is not %s %s = %.17g" % (
                            a_txt.strip(), abs(a), m.group("op"), t_txt.strip(), t)))
                else:
                    if a != t and abs(a - t) > 0:
                        hits["unsatisfiable"].append((i, "%s == %s is false (%.17g vs %.17g)" % (
                            a_txt.strip(), t_txt.strip(), a, t)))
        if _ROUND_EQ.search(c):
            hits["exact_double_eq"].append((i, c.strip()[:90]))

    # C7 receipts by shipped name: every receipt literal a file check consumes resolves in the tree
    receipts, cwd_report = [], {}
    if tree is not None:
        hits["unshipped_receipt"], receipts, cwd_report = receipt_scan(code, raw, engine, tree)

    # D3 coverage of the claim cells + C1 rounded pins (code only: a comment mention is not a check,
    # and a number inside a string literal -- `print('... parsed=0.243 ...')` -- is not a pin either)
    literals = _literals_in("\n".join(_blank_strings(c, engine) for c, _ in code))
    for cell in cells:
        if cell.orientation == "nonrunnable":
            toks = _nr_tokens(cell)
            if cell.value_id in code_text:
                continue
            if toks and any(t in code_text for t in toks):
                continue
            hits["uncovered"].append((0, "%s (nonrunnable, section %s): neither the value_id nor a "
                                      "blocker token from its label or script cells (%s) appears" % (
                                          cell.value_id, cell.section,
                                          ",".join(sorted(toks)[:3]) or "none")))
            continue
        cov = _cell_literal_coverage(cell, literals)
        named = bool(cell.value_id) and cell.value_id in code_text
        if cov is None:
            hits["uncovered"].append((0, "%s (%s, section %s, reproduced %s): no pin at any "
                                      "precision%s" % (
                                          cell.value_id, cell.orientation, cell.section,
                                          json.dumps(cell.reproduced),
                                          " (the value_id is named in code, which is not a pin)"
                                          if named else " and no value_id mention")))
        elif cov == "rounded":
            hits["rounded_pin"].append((0, "%s: reproduced %s appears only at <= %d decimals "
                                        "(print precision %s)%s" % (
                                            cell.value_id, json.dumps(cell.reproduced),
                                            (cell.dec or 0) + 1, cell.dec,
                                            "; the value_id is named in code" if named else "")))

    # C3 implicit verdicts: asserts with no per-cell verdict line at all ----------------
    n_assert = sum(1 for c, _ in code if re.search(r"\bassert\b|\bstopifnot\b", c))
    n_verdict_lines = sum(1 for c, _ in code if "VERIFY-CELL" in c
                          or re.search(r"\b(PASS|FAIL|CONFIRMED|CONTRADICTED)\b", c) and re.search(r"\b(disp|di|display|fprintf|cat|print|printf)\b", c))
    if n_assert and n_verdict_lines < max(1, n_assert // 4):
        hits["implicit_assert"].append((0, "%d assert-style checks, %d printed verdict lines" % (
            n_assert, n_verdict_lines)))

    counts = {k: len(v) for k, v in hits.items()}
    counts["claim_cells"] = len(cells)
    counts["engine"] = engine
    counts["verdict"] = "CLEAN" if not any(len(v) for v in hits.values()) else "VIOLATES"
    counts["receipt_refs"] = len(receipts)
    return {"path": path, "hits": hits, "counts": counts, "receipts": receipts, "cwd": cwd_report}


def cmd_check(args):
    tree, token = _tree_for(args)          # refuses when neither --case nor --tree-list is given
    cells, diag, claims = [], {}, {}
    if args.case:
        claims = resolve_claims(args.case, _parse_claim_args(args.claim))
        cells, diag = claim_cells(args.case, claims, rel=args.rel)
    res = check_scaffold(args.scaffold, cells, engine=args.engine, tree=tree)
    for cls, rows in res["hits"].items():
        for ln, detail in rows:
            print("VERIFY-CHECK %s class=%s line=%s %s" % (os.path.basename(args.scaffold), cls, ln or "-",
                                                             detail))
    c = res["counts"]
    cwd = res.get("cwd") or {}
    cwd_s = ("ambiguous" if not cwd else
             ((cwd["declared"] or "case root") if cwd.get("declared") is not None else "ambiguous"))
    print("VERIFY-CHECK-SUMMARY scaffold=%s engine=%s claim_cells=%s swallowed=%d unsatisfiable=%d "
          "exact_double_eq=%d unshipped_receipt=%d rounded_pin=%d uncovered=%d implicit_assert=%d "
          "unconditional=%d stale_header=%d version_field_narrative=%d version_field_requirement=%d "
          "header_engine_mismatch=%d version_field_edition=%d version_field_two_engines=%d assert_before_display=%d "
          "display_reduced_precision=%d receipt_refs=%s cwd=%s verdict=%s" % (
              args.scaffold, c["engine"], c["claim_cells"] if args.case else "not-audited",
              c["swallowed"], c["unsatisfiable"], c["exact_double_eq"], c["unshipped_receipt"],
              c["rounded_pin"], c["uncovered"], c["implicit_assert"], c["unconditional"],
              c["stale_header"], c["version_field_narrative"], c["version_field_requirement"],
              c["header_engine_mismatch"], c["version_field_edition"], c["version_field_two_engines"],
              c["assert_before_display"], c["display_reduced_precision"],
              c["receipt_refs"] if tree is not None else "not-audited", cwd_s, c["verdict"]))
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({"claims": claims, "diag": diag, "counts": c, "cwd": cwd, "case_token": token,
                       "receipts": res.get("receipts", []),
                       "hits": {k: [list(x) for x in v] for k, v in res["hits"].items()}}, fh, indent=1)
    return 0 if c["verdict"] == "CLEAN" else 1


# --------------------------------------------------------------------------
# selftest
# --------------------------------------------------------------------------

_SELFTEST_DB = """<!-- synthetic card -->

# synthetic case

| field | value |
|---|---|
| earliest_nonrunnable | appendix |
| earliest_rundifference | body |
"""

_SELFTEST_LEDGER = {
    "values": [
        {"value_id": "t1_c1_beta", "label": "synthetic coefficient, exhibit 1 column 1",
         "status": "DIFFERS", "declares_runnable": "yes", "reproduced": 0.24299999999999999,
         "tolerance": None, "log_checkable": "no", "logged": "", "vs_print_reason": "MC-ERROR"},
        {"value_id": "t1_c1_se", "label": "synthetic standard error, exhibit 1 column 1",
         "status": "REPRODUCED", "reproduced": 0.0493, "comparison_leg": "half-unit", "comparison_class": "plain"},
        {"value_id": "t1_c2_range", "label": "synthetic indeterminate statistic",
         "status": "DIFFERS", "reproduced": {"min": 1.12, "max": 1.19}, "vs_print_reason": "ALGORITHM"},
        {"value_id": "b_printconv", "label": "synthetic tie case",
         "status": "REPRODUCED", "reproduced": 0.125, "comparison_leg": "half-unit", "comparison_class": "plain"},
        {"value_id": "app_n_obs", "label": "synthetic appendix count",
         "status": "NONRUNNABLE:PACKAGE-DATA-ABSENT", "declares_runnable": "yes", "reproduced": None,
         "original_script": "code/count.do reads `panel_extra.dta`"},
        {"value_id": "app_gap_marker", "label": "synthetic row in progress",
         "status": "IN-PROGRESS", "reproduced": None},
    ],
    "appearances": [
        {"appearance_id": "article_body_p12_1", "value_id": "t1_c1_beta", "doc": "article",
         "section": "body", "page": "12", "seq": 1, "element": "table", "location": "t1_r1_c1", "detail": "exhibit 1 c1",
         "published": "0.29", "inferential": []},
        {"appearance_id": "article_body_p12_2", "value_id": "t1_c1_se", "doc": "article",
         "section": "body", "page": "12", "seq": 2, "element": "table", "location": "t1_r2_c1", "detail": "exhibit 1 c1 se",
         "published": "(0.05)", "inferential": []},
        {"appearance_id": "article_body_p12_3", "value_id": "t1_c2_range", "doc": "article",
         "section": "body", "page": "12", "seq": 3, "element": "table", "location": "t1_r1_c2", "detail": "exhibit 1 c2",
         "published": "1.30", "inferential": []},
        {"appearance_id": "appendix_appendix_p44_1", "value_id": "app_n_obs", "doc": "appendix",
         "section": "appendix", "page": "44", "seq": 1, "element": "table", "location": "ta1_r1_c1", "detail": "count",
         "published": "2,290", "inferential": []},
        {"appearance_id": "appendix_appendix_p44_2", "value_id": "app_gap_marker", "doc": "appendix",
         "section": "appendix", "page": "44", "seq": 2, "element": "table", "location": "ta1_r2_c1", "detail": "marker",
         "published": "17", "inferential": []},
        {"appearance_id": "article_body_p13_1", "value_id": "b_printconv", "doc": "article",
         "section": "body", "page": "13", "seq": 1, "element": "text", "location": "txt_p13_l1_n1", "detail": "tie",
         "published": "0.12", "inferential": []},
    ],
    "alternatives": [],
}

_BAD_MATLAB = """% hand-written specimen: swallowed identity check + unsatisfiable tolerance (synthetic values)
try
    [~, ~, a] = xlsread('x.xls');
    assert(isequaln(a, a));
catch err
    disp(['UNCHECKED ' err.message]);
end
assert(abs(100/6.4 - 15.6) < 0.01);
assert(abs(round(100/6.4*10)/10 - 15.6) < 1e-9);
assert(floor(8.352856*10)/10 == 8.3);
disp('done');
"""

_BAD_STATA = """* hand-written specimen: capture on the comparison + exact double equality on a rounded value
capture assert round(_b[x], 0.001) == 0.317
assert round(_se[x], 0.001) == 0.052
assert abs(round(0.4381, 0.01) - 0.44) < 1e-6
"""

_BAD_R = """# hand-written specimen: tryCatch around the decisive check
r <- tryCatch(stopifnot(abs(0.243 - 0.29) < 0.005), error = function(e) NULL)
cat('done\\n')
"""

_BAD_PY = """# hand-written specimen: except swallows the verdict; pin at print precision only
try:
    assert abs(0.243 - 0.29) < 0.005
except AssertionError:
    print('UNCHECKED')
"""

# adversarial specimens: each line is a form that is easy to misread (a one-line try/catch, a one-line
# if, a pin after a binary minus, index literals, block comments, prefixes before capture, ...)
_ADV_MATLAB = """% one-line try/catch/end; a one-line if is not a block; pins after a binary minus; index literals
try, [~, ~, a] = xlsread('x.xls'); assert(isequal(a, a)); catch, disp('UNCHECKED'); end
if k > 1, disp('one-line if'); end
assert(abs(b(1)-0.24299999999999999) < 0.001);
assert(abs(r(2)-1.12) < 0.001 && abs(r(3)-1.19) < 0.001);
assert(abs((100/6.4) − 15.6) <= 0.01);
assert(abs(e - 0.5) < 0.01); assert(abs(x) < 1e-6); if n == 1, disp('n'); end
%{
try
  assert(2 == 1);
%}
fprintf('cell %d: PASS (panel_extra.dta present)\\n', 1);
try
    x = xlsread('y.xls');
catch
    disp('no');
"""

_ADV_STATA = """* qui/noi before capture; exact equality in three forms; leading-dot pins; a block comment
qui cap assert abs(_b[x] - .243) < .0005
quietly capture assert abs(_b[y] - 1.12) < .0005
capture noisily assert abs(_b[z] - 1.19) < .0005
cap noi log close
assert 0.317 == round(_b[x], 0.001)
assert round(_b[x], 0.001) == .317
assert round(_b[z], 0.001) ///
    == 0.052
/* capture assert 1 == 2
   commentary only */
di "VERIFY-CELL app_n_obs FAIL: panel_extra.dta missing // not a comment"
"""

_ADV_PY = """# suppress() swallows; a value_id named only in a comment does not cover it
from contextlib import suppress
with suppress(Exception):
    assert abs(got - 0.243) < 0.005
# t1_c2_range is checked elsewhere; app_n_obs too; 1.12 1.19 panel_extra.dta
print('VERIFY-CELL t1_c1_beta PASS')
"""

# probe: the pins live inside printed strings -- naming a number is not pinning it
_VERIFY_STRING_PINS = [
    ("python", "strpin.py",
     "ok = got1 is not None\n"
     "assert ok\n"
     "print('VERIFY-CELL t1_c1_beta PASS parsed=0.24299999999999999 detail=tol=0.005')\n"
     "print('VERIFY-CELL t1_c2_range PASS parsed=[1.12,1.19]')\n"
     "print('VERIFY-CELL app_n_obs PASS')\n"),
    ("matlab", "strpin.m",
     "ok = ~isnan(got1); assert(ok);\n"
     "fprintf('VERIFY-CELL t1_c1_beta PASS parsed=0.24299999999999999\\n');\n"
     "fprintf('VERIFY-CELL t1_c2_range PASS parsed=[1.12,1.19]\\n');\n"
     "fprintf('VERIFY-CELL app_n_obs PASS\\n');\n"),
]

# probes for class `unconditional`: always-PASS scripts (verdict lines decided by nothing; a
# hard-fail that gates nothing; the only gate after the verdicts) -- each must trip; and the
# conditional forms a hand-written script legitimately uses -- none may trip. Synthetic values
# throughout.
_UNCOND_NEGATIVE = [
    ("python", "probe_alwayspass.py",
     "want1 = 0.24299999999999999; want2 = [1.12, 1.19]\n"
     "print('VERIFY-CELL t1_c1_beta PASS')\n"
     "print('VERIFY-CELL t1_c2_range PASS')\n"
     "print('VERIFY-CELL app_n_obs PASS')\n"
     "print('VERIFY-SUMMARY pass=3 fail=0')\n"),
    ("python", "probe_tautology.py",
     "assert True\n"
     "got1 = 0.24299999999999999\n"
     "print('VERIFY-CELL t1_c1_beta PASS')\n"),
    ("matlab", "probe_late_gate.m",
     "disp('VERIFY-CELL t1_c1_beta PASS');\n"
     "disp('VERIFY-CELL t1_c2_range PASS');\n"
     "if n_fail > 0, error('VERIFY-FAIL'); end\n"),
    ("stata", "probe_alwayspass.do",
     "scalar want1 = 0.24299999999999999\n"
     'di "VERIFY-CELL t1_c1_beta PASS"\n'
     'di "VERIFY-CELL t1_c2_range PASS"\n'
     'di "VERIFY-OK"\n'),
    ("r", "probe_alwayspass.R",
     "want1 <- 0.24299999999999999\n"
     "cat('VERIFY-CELL t1_c1_beta PASS\\n')\n"
     "cat('VERIFY-CELL t1_c2_range PASS\\n')\n"),
]
_UNCOND_NEGATIVE_LINES = {"probe_alwayspass.py": [0, 2, 3, 4], "probe_tautology.py": [3],
                          "probe_late_gate.m": [1, 2], "probe_alwayspass.do": [0, 2, 3],
                          "probe_alwayspass.R": [0, 2, 3]}
# the same defect in the contract's own mark (C3): an unconditional CONFIRMED is audited as an
# unconditional PASS is, in every engine; a CONTRADICTED beside it on the line is the alternative
_UNCOND_CONFIRMED = [
    ("python", "probe_alwaysconfirmed.py",
     "want1 = 0.24299999999999999\n"
     "print('VERIFY-CELL t1_c1_beta CONFIRMED status=pin leg=pin:differs port=0.2431 printed=0.24 parsed=0.24299999999999999 decimals=2 detail=tol=0.005 pin=1 print_same=0')\n"
     "print('VERIFY-CELL t1_c2_range CONFIRMED status=pin leg=pin:differs port=1.15 printed=1.30 parsed=[1.12,1.19] decimals=2 detail=tol=0.005 pin=1 print_same=0')\n"
     "print('VERIFY-SUMMARY case=x leg=main confirmed=2 contradicted=0 cells=2')\n", [0, 2, 3]),
    ("matlab", "probe_alwaysconfirmed.m",
     "want1 = 0.24299999999999999;\n"
     "fprintf('VERIFY-CELL t1_c1_beta CONFIRMED status=pin leg=pin:differs port=0.2431 printed=0.24 parsed=0.24299999999999999 decimals=2 detail=tol=0.005 pin=1 print_same=0\\n');\n"
     "if n_fail > 0, error('VERIFY-FAIL'); end\n", [2]),
    ("stata", "probe_alwaysconfirmed.do",
     "scalar want1 = 0.24299999999999999\n"
     'di "VERIFY-CELL t1_c1_beta CONFIRMED status=pin leg=pin:differs port=0.2431 printed=0.24 parsed=0.24299999999999999 decimals=2 detail=tol=0.005 pin=1 print_same=0"\n'
     'di "VERIFY-OK"\n', [0, 2]),
    ("r", "probe_alwaysconfirmed.R",
     "want1 <- 0.24299999999999999\n"
     "cat('VERIFY-CELL t1_c1_beta CONFIRMED status=pin leg=pin:differs port=0.2431 printed=0.24 parsed=0.24299999999999999 decimals=2 detail=tol=0.005 pin=1 print_same=0\\n')\n", [0, 2]),
    ("python", "cond_confirmed_ok.py",         # the conditional forms: none may trip
     "got = 0.2431; ok = abs(got - 0.24299999999999999) <= 0.005\n"
     "print('VERIFY-CELL t1_c1_beta %s status=pin leg=pin:differs port=0.2431 printed=0.24 parsed=0.24299999999999999 decimals=2 detail=pin=1' % ('CONFIRMED' if ok else 'CONTRADICTED'))\n"
     "if ok:\n"
     "    print('VERIFY-CELL t1_c2_range CONFIRMED status=pin leg=pin:differs port=1.15 printed=1.30 parsed=[1.12,1.19] decimals=2 detail=pin=1')\n"
     "else:\n"
     "    raise RuntimeError('VERIFY-FAIL')\n", []),
    ("matlab", "cond_confirmed_ok.m",
     "got = 0.2431; ok = abs(got - 0.24299999999999999) <= 0.005;\n"
     "vs_words = {'CONTRADICTED', 'CONFIRMED'};\n"
     "fprintf('VERIFY-CELL t1_c1_beta %s status=pin leg=pin:differs port=0.2431 printed=0.24 parsed=0.24299999999999999 decimals=2 detail=pin=%d\\n', vs_words{ok + 1}, ok);\n"
     "if ~ok, error('VERIFY-FAIL'); end\n", []),
]
_UNCOND_POSITIVE = [
    ("matlab", "cond_ok.m",
     "got = 0.2431; ok = abs(got - 0.24299999999999999) <= 0.005;\n"
     "if ok\n"
     "    disp('VERIFY-CELL t1_c1_beta PASS');\n"
     "else\n"
     "    disp('VERIFY-CELL t1_c1_beta FAIL'); error('VERIFY-FAIL');\n"
     "end\n"
     "switch ok\n"
     "    case 1\n"
     "        disp('VERIFY-CELL t1_c2_range PASS');\n"
     "end\n"
     "if ok, disp('VERIFY-CELL app_n_obs PASS'); end\n"),
    ("stata", "cond_ok.do",
     "scalar got = 0.2431\n"
     "assert abs(scalar(got) - 0.24299999999999999) <= 0.005\n"
     'di "VERIFY-CELL t1_c1_beta PASS"\n'
     "local ok = 1\n"
     "if `ok' {\n"
     '    di "VERIFY-CELL t1_c2_range PASS"\n'
     "}\n"
     "else {\n"
     "    error 9\n"
     "}\n"
     "if `ok' di \"VERIFY-CELL app_n_obs PASS\"\n"
     'di "VERIFY-CELL b_x " cond(`ok\', "PASS", "FAIL")\n'),
    ("r", "cond_ok.R",
     "got <- 0.2431\n"
     "if (abs(got - 0.24299999999999999) <= 0.005) cat('VERIFY-CELL t1_c1_beta PASS\\n') else stop('no')\n"
     "ok <- got >= 0.2\n"
     "if (ok) {\n"
     "  cat('VERIFY-CELL t1_c2_range PASS\\n')\n"
     "} else {\n"
     "  stop('VERIFY-FAIL')\n"
     "}\n"
     "stopifnot(ok)\n"
     "cat('VERIFY-CELL app_n_obs PASS\\n')\n"),
    ("python", "cond_ok.py",
     "got = 0.2431\n"
     "if abs(got - 0.24299999999999999) <= 0.005:\n"
     "    print('VERIFY-CELL t1_c1_beta PASS')\n"
     "else:\n"
     "    raise RuntimeError('VERIFY-FAIL')\n"
     "ok = got >= 0.2\n"
     "print('VERIFY-CELL t1_c2_range %s' % ('PASS' if ok else 'FAIL'))\n"
     "assert ok\n"
     "print('VERIFY-CELL app_n_obs PASS')\n"),
]

# further probes, in the same spirit as the `unconditional` ones above: a condition that decides
# nothing is no condition (`if True:` is `assert True`), a hard-fail the engine never stops at is
# no hard-fail path, a number inside a printed string is no pin. Synthetic values throughout.
_VERIFY_TAUTOLOGY = [                 # (engine, file, text, expected unconditional hit lines)
    ("python", "taut.py",
     "want1 = 0.24299999999999999; lo = 1.12; hi = 1.19\n"
     "if True:\n"
     "    print('VERIFY-CELL t1_c1_beta PASS')\n"
     "    print('VERIFY-CELL t1_c2_range PASS')\n"
     "    print('VERIFY-CELL app_n_obs PASS')\n"
     "assert True\n", [3, 4, 5]),
    ("python", "taut_else.py",
     "want1 = 0.24299999999999999\n"
     "if False:\n"
     "    raise RuntimeError('x')\n"
     "else:\n"
     "    print('VERIFY-CELL t1_c1_beta PASS')\n", [5]),
    ("matlab", "taut.m",
     "want1 = 0.24299999999999999; lo = 1.12; hi = 1.19;\n"
     "if true\n"
     "    disp('VERIFY-CELL t1_c1_beta PASS');\n"
     "    disp('VERIFY-CELL t1_c2_range PASS');\n"
     "    disp('VERIFY-CELL app_n_obs PASS');\n"
     "end\n"
     "assert(1 == 1);\n", [3, 4, 5]),
    ("stata", "taut.do",
     "scalar want1 = 0.24299999999999999\nscalar lo = 1.12\nscalar hi = 1.19\n"
     "if 1 {\n"
     '    di "VERIFY-CELL t1_c1_beta PASS"\n'
     '    di "VERIFY-CELL t1_c2_range PASS"\n'
     '    di "VERIFY-CELL app_n_obs PASS"\n'
     "}\n"
     "assert 1 == 1\n", [5, 6, 7]),
    ("r", "taut.R",
     "want1 <- 0.24299999999999999; lo <- 1.12; hi <- 1.19\n"
     "if (TRUE) {\n"
     "  cat('VERIFY-CELL t1_c1_beta PASS\\n')\n"
     "  cat('VERIFY-CELL t1_c2_range PASS\\n')\n"
     "  cat('VERIFY-CELL app_n_obs PASS\\n')\n"
     "}\n"
     "stopifnot(TRUE)\n", [3, 4, 5]),
]
_VERIFY_SWALLOWED_GATE = [            # a hard-fail inside try/capture/tryCatch gates nothing
    ("matlab", "swg.m",
     "try\n"
     "    assert(abs(got1 - 0.24299999999999999) < 0.005);\n"
     "catch\n"
     "end\n"
     "disp('VERIFY-CELL t1_c1_beta PASS');\n", [0, 5]),
    ("stata", "swg.do",
     "capture assert abs(scalar(got1) - 0.24299999999999999) < 0.005\n"
     'di "VERIFY-CELL t1_c1_beta PASS"\n', [0, 2]),
    ("python", "swg.py",
     "try:\n"
     "    assert abs(got1 - 0.24299999999999999) < 0.005\n"
     "except AssertionError:\n"
     "    pass\n"
     "print('VERIFY-CELL t1_c1_beta PASS')\n", [0, 5]),
    ("r", "swg.R",
     "try(stopifnot(abs(got1 - 0.24299999999999999) < 0.005), silent = TRUE)\n"
     "cat('VERIFY-CELL t1_c1_beta PASS\\n')\n", [0, 2]),
]
_VERIFY_COND_CONTROLS = [             # legitimate forms: none may trip, every pin must cover
    ("stata", "ctl.do",               # two macros in one header; `else {` on its own line
     "scalar got = 0.2431\n"
     "display %21.17g scalar(got)\n"
     "local a = abs(scalar(got) - 0.24299999999999999)\nlocal b = 0.005\n"
     "if `a' < `b' {\n"
     '    di "VERIFY-CELL t1_c1_beta PASS"\n'
     "}\n"
     "else {\n"
     '    di "VERIFY-CELL t1_c1_beta FAIL"\n'
     "    error 9\n"
     "}\n"
     "if `a' > `b' error 9\n"
     'else di "VERIFY-CELL t1_c2_range PASS"\n'
     "assert scalar(got) >= 1.12 & scalar(got) <= 1.19\n"
     'di "VERIFY-CELL app_n_obs " cond(`a\' < `b\', "PASS", "FAIL")\n'),
    ("matlab", "ctl.m",               # transposes beside a pin; `end` as an index; else branch
     "got = [0.2431 1.15]; w = [1.12 1.19];\n"
     "d = abs(got' * 1 - 0.24299999999999999); fprintf('%.17g\\n', d(1));\n"
     "assert(d(1) < 0.005);\n"
     "disp('VERIFY-CELL t1_c1_beta PASS');\n"
     "if got(end) < w(1) || got(end) > w(end)\n"
     "    error('VERIFY-FAIL');\n"
     "else\n"
     "    disp('VERIFY-CELL t1_c2_range PASS');\n"
     "end\n"
     "if ~exist('panel_extra.dta', 'file'), disp('VERIFY-CELL app_n_obs PASS'); else, error('x'); end\n"),
    ("python", "ctl.py",              # else / elif inherit the if they belong to
     "got = 0.2431\n"
     "print(repr(got))\n"
     "if abs(got - 0.24299999999999999) >= 0.005:\n"
     "    raise RuntimeError('VERIFY-FAIL')\n"
     "else:\n"
     "    print('VERIFY-CELL t1_c1_beta PASS')\n"
     "if not (1.12 <= got <= 1.19):\n"
     "    raise RuntimeError('VERIFY-FAIL')\n"
     "elif got > 0:\n"
     "    print('VERIFY-CELL t1_c2_range PASS')\n"
     "assert got == got\n"
     "print('VERIFY-CELL app_n_obs PASS')\n"),
    ("r", "ctl.R",
     "got <- 0.2431\n"
     "cat(sprintf('%.17g\\n', got))\n"
     "if (abs(got - 0.24299999999999999) >= 0.005) {\n"
     "  stop('VERIFY-FAIL')\n"
     "} else {\n"
     "  cat('VERIFY-CELL t1_c1_beta PASS\\n')\n"
     "}\n"
     "stopifnot(got >= 1.12, got <= 1.19)\n"
     "cat('VERIFY-CELL t1_c2_range PASS\\n')\n"
     "cat(sprintf('VERIFY-CELL app_n_obs %s\\n', ifelse(is.finite(got), 'PASS', 'FAIL')))\n"),
]


def _run(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=600)
    return p.returncode, p.stdout


def _have(exe):
    from shutil import which
    return which(exe) is not None


def _probe_uncond(tmp, cells, fname, text):
    """Write a specimen (or reuse the file when text is None), audit it, return the sorted
    line numbers of its `unconditional` hits (0 = the no-hard-fail-path hit)."""
    p = os.path.join(tmp, fname)
    if text is not None:
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
    return sorted(ln for ln, _d in check_scaffold(p, cells)["hits"]["unconditional"])


def _read_text(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def selftest():
    results, skipped = [], []

    def check(name, ok, detail=""):
        results.append(bool(ok))
        print("VERIFY-SELFTEST %-46s %s%s" % (name, "PASS" if ok else "FAIL",
                                              (" -- " + detail) if detail else ""))

    tmp = tempfile.mkdtemp(prefix="verify_scaffold_selftest_")
    case = os.path.join(tmp, "case_synthetic")
    os.makedirs(os.path.join(case, "ledger"))
    os.makedirs(os.path.join(case, "card"))
    with open(os.path.join(case, "ledger", "ledger.json"), "w") as fh:
        json.dump(_SELFTEST_LEDGER, fh, indent=1)
    with open(os.path.join(case, "card", "database.md"), "w") as fh:
        fh.write(_SELFTEST_DB)

    # rounding rule shared with the validator when it is beside this file (a silent fallback is a FAIL)
    check("rounding rule source", LEDGER_VALIDATE_SHARED or not os.path.exists(_LV_SIBLING),
          rounding_rule_source())
    check("parse_published strips wrappers", parse_published("(0.05)") == (0.05, 2)
          and parse_published("2,290") == (2290.0, 0) and parse_published("−5.20") == (-5.2, 2))
    check("rounds_to validator rule", rounds_to(0.243, 0.29, 2) is False
          and rounds_to(0.0493, 0.05, 2) is True and rounds_to({"min": 1.12, "max": 1.19}, 1.3, 2) is False)

    claims = resolve_claims(case, {})
    check("claims read from database.md", claims == {"rd": "body", "nr": "appendix"}, str(claims))
    cells, diag = claim_cells(case, claims)
    ids = [c.value_id for c in cells]
    check("claim cells = rd disagreements + nr rows", ids == ["t1_c1_beta", "t1_c2_range", "app_n_obs"],
          str(ids))
    check("a REPRODUCED row and an IN-PROGRESS row excluded",
          "b_printconv" not in ids and "app_gap_marker" not in ids)
    beta = cells[0]
    check("tolerance = max(half-ulp, rel*|v|)", beta.tol == 0.005 and beta.dec == 2
          and abs(tolerance_for(12345.678, None) - 12345.678e-8) < 1e-15, "tol=%r" % beta.tol)
    check("range pin tolerance uses the larger endpoint", cells[1].tol == 0.005)
    ctx, _ = claim_cells(case, claims, context=True)
    check("--context adds the reproducing exhibit-mate", [c.value_id for c in ctx if c.claim == "context"]
          == ["t1_c1_se"])

    # generate all four engines
    engines = list(EMITTERS)
    plans, _c, _d, unc = plan_scaffolds(case, claims, engines)
    check("one scaffold per engine, no uncovered", [p[0] for p in plans]
          == ["verify.m", "verify.do", "verify.R", "verify.py"] and not unc)
    texts = {eng: text for _f, eng, text in plans}
    ok, why = True, []
    for eng, text in texts.items():
        code = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith(_COMMENT_MARK[eng]))
        t = {"cells": count_cell_lines(text, eng) == 3 and "VERIFY-SUMMARY" in code,
             "pins": "0.243" in code and "1.12" in code and "1.19" in code and "0.005" in code,   # C1/C2
             "header": NOT_EXECUTED_TOKEN in text and VERSIONS_LEAD in text
                       and "AUTHORED-NOT-RUN" not in text and "generated by" not in text
                       and "authored" not in text.lower() and "basis:" not in text,
             "nocatch": not re.search(r"(?m)^\s*try\b|tryCatch|\bexcept\b|^\s*cap(?:ture)?\s", code),  # C4
             "hardfail": bool(re.search(r"error\(|error 9|stop\(|raise RuntimeError", code))}
        if not all(t.values()):
            ok = False
            why.append("%s:%s" % (eng, [k for k, v in t.items() if not v]))
    check("C1/C3/C4 structure in every emitter", ok, " ".join(why))
    check("Stata scalars keep names within 32 chars", all(len(m) <= 32 for m in re.findall(
        r"scalar\s+(\w+)", texts["stata"])))
    check("Stata scaffold carries no `version` line", not re.search(r"(?m)^\s*version\s+\d", texts["stata"]))

    # legs file: a cell assigned to no leg is refused; --allow-uncovered emits a failing stub
    legs = os.path.join(tmp, "legs.json")
    with open(legs, "w") as fh:
        json.dump([{"tag": "L1", "engine": "python", "script": "verify_L1.py", "cells": ["t1_c1_beta"]},
                   {"tag": "L2", "engine": "python", "script": "verify_L2.py", "cells": ["app_n_obs"]}], fh)
    refused = False
    try:
        plan_scaffolds(case, claims, ["python"], legs_path=legs)
    except SystemExit as e:
        refused = "VERIFY-COVERAGE" in str(e) and "t1_c2_range" in str(e)
    check("gen refuses a claim cell no leg covers (exit 2 path)", refused)
    # the process exit status of a refusal is 2 (a bare SystemExit(str) would exit 1);
    # a violating `check` is 1, a clean one 0, a claim that is not a section 2
    rc_ref, out_ref = _run([sys.executable, __file__, "gen", case, "--engine", "python", "--legs", legs,
                            "--dry-run"], tmp)
    check("process exit status: gen refusal = 2 with the reason on stderr",
          rc_ref == 2 and "REFUSED" in out_ref and "VERIFY-COVERAGE" in out_ref, "rc=%d" % rc_ref)
    rc_bad, _o = _run([sys.executable, __file__, "cells", case, "--claim", "rd=preface"], tmp)
    rc_noled, _o = _run([sys.executable, __file__, "cells", os.path.join(tmp, "not_a_case")], tmp)
    check("process exit status: bad --claim = 2, missing ledger = 2", rc_bad == 2 and rc_noled == 2,
          "rc=%d,%d" % (rc_bad, rc_noled))
    # an unreadable ledger / legs file or a missing scaffold is a refusal (2) as well: a traceback
    # would exit 1, which `check` reserves for VIOLATES
    case3 = os.path.join(tmp, "case_badjson")
    os.makedirs(os.path.join(case3, "ledger"))
    os.makedirs(os.path.join(case3, "card"))
    with open(os.path.join(case3, "ledger", "ledger.json"), "w") as fh:
        fh.write("{not json")
    with open(os.path.join(case3, "card", "database.md"), "w") as fh:
        fh.write(_SELFTEST_DB)
    with open(os.path.join(tmp, "legs_bad.json"), "w") as fh:
        fh.write("[{")
    rc_bj, out_bj = _run([sys.executable, __file__, "cells", case3], tmp)
    rc_bl, out_bl = _run([sys.executable, __file__, "gen", case, "--engine", "python", "--legs",
                          os.path.join(tmp, "legs_bad.json"), "--dry-run"], tmp)
    rc_ns, out_ns = _run([sys.executable, __file__, "check", os.path.join(tmp, "absent.do"), "--case", case], tmp)
    check("process exit status: unreadable ledger / legs file, missing scaffold = 2 (never 1)",
          (rc_bj, rc_bl, rc_ns) == (2, 2, 2) and all("REFUSED" in o and "Traceback" not in o
                                                     for o in (out_bj, out_bl, out_ns)),
          "rc=%d,%d,%d" % (rc_bj, rc_bl, rc_ns))
    plans2, _c, _d, unc2 = plan_scaffolds(case, claims, ["python"], legs_path=legs, allow_uncovered=True)
    check("--allow-uncovered names the cell and fails on it",
          [c.value_id for c in unc2] == ["t1_c2_range"]
          and all("VERIFY-COVERAGE MISSING t1_c2_range" in t and "uncovered=1" in t for _f, _e, t in plans2))
    # tokens that land inside format strings / quoted literals must be bare
    refused_tok = refused_id = False
    try:
        plan_scaffolds(case, claims, ["matlab"], case_token="case%s'x")
    except SystemExit as e:
        refused_tok = "case token" in str(e) and "not a bare token" in str(e)
    case2 = os.path.join(tmp, "case_unsafe_id")
    os.makedirs(os.path.join(case2, "ledger"))
    os.makedirs(os.path.join(case2, "card"))
    led2 = json.loads(json.dumps(_SELFTEST_LEDGER))
    led2["values"][0]["value_id"] = led2["appearances"][0]["value_id"] = "t1'c1\"beta"
    with open(os.path.join(case2, "ledger", "ledger.json"), "w") as fh:
        json.dump(led2, fh)
    with open(os.path.join(case2, "card", "database.md"), "w") as fh:
        fh.write(_SELFTEST_DB)
    try:
        plan_scaffolds(case2, claims, ["stata"])
    except SystemExit as e:
        refused_id = "value_id" in str(e) and "not a bare token" in str(e)
    check("gen refuses an unsafe case token and an unsafe value_id", refused_tok and refused_id)

    # execute the python scaffold: unfilled CONTRADICTED, filled CONFIRMED, two negative controls CONTRADICTED
    py = os.path.join(tmp, "verify.py")
    with open(py, "w") as fh:
        fh.write(texts["python"])
    rc, out = _run([sys.executable, py], tmp)
    check("unfilled python scaffold is CONTRADICTED (never silently confirmed)", rc != 0 and "Traceback" in out
          and out.count(" CONTRADICTED ") == 3 and "VERIFY-SUMMARY case=case_synthetic leg=main confirmed=0 contradicted=3" in out)

    def filled(beta_val, range_val, shown):
        t = texts["python"]
        t = t.replace("got_c1 = float('nan')", "got_c1 = %r" % beta_val)
        t = t.replace("got_c2 = float('nan')", "got_c2 = %r" % range_val)
        t = t.replace("shown_c3 = False", "shown_c3 = %r" % shown)
        p = os.path.join(tmp, "verify_filled.py")
        with open(p, "w") as fh:
            fh.write(t)
        return _run([sys.executable, p], tmp)

    rc, out = filled(0.2431, 1.15, True)
    check("filled python scaffold CONFIRMED within tol", rc == 0 and out.count(" CONFIRMED ") == 3
          and "VERIFY-OK" in out, out.strip().splitlines()[-1] if out.strip() else "")
    rc2, out2 = filled(0.2491, 1.15, True)         # outside tol (0.005) -> pin fails
    check("negative control: value outside tol CONTRADICTED", rc2 != 0 and "t1_c1_beta CONTRADICTED" in out2)
    rc3, out3 = filled(0.2431, 1.15, False)        # blocker not shown -> nr cell fails
    check("negative control: undemonstrated blocker CONTRADICTED", rc3 != 0 and "app_n_obs CONTRADICTED" in out3)
    # orientation: a value that prints as the published string cannot pass a `differs` cell
    t = texts["python"].replace("vs_want = 0.243; vs_tol = 0.005", "vs_want = 0.291; vs_tol = 0.005")
    t = t.replace("got_c1 = float('nan')", "got_c1 = 0.291").replace("got_c2 = float('nan')", "got_c2 = 1.15")
    t = t.replace("shown_c3 = False", "shown_c3 = True")
    p = os.path.join(tmp, "verify_orient.py")
    with open(p, "w") as fh:
        fh.write(t)
    rc4, out4 = _run([sys.executable, p], tmp)
    check("orientation differs: printing the published string is CONTRADICTED", rc4 != 0 and "print_same=1" in out4
          and "t1_c1_beta CONTRADICTED" in out4)

    # the one-command form: every engine's scaffold documents
    # `port/run_all.py --verify` in its header and states its runner hook; the python scaffold's
    # own argv reads --negative (the in-memory control) and --verify (both modes, one process, the
    # three verdict lines off the receipts skeleton's combined_verdict, emitted byte for byte)
    _mark = {"matlab": "% ", "stata": "* ", "r": "# ", "python": "# "}
    _engine_name = {"matlab": "MATLAB / GNU Octave", "stata": "Stata", "r": "R", "python": "python3"}
    for eng in ("matlab", "stata", "r", "python"):
        hl = texts[eng].split("\n")
        m_ = _mark[eng]
        usage = (m_ + VERIFY_USAGE_LEAD) in hl and any(l == m_ + "  VERIFY-COMBINED PASS|FAIL positive=<word> negative=<word> exit=<n>" for l in hl) \
            and any(l.startswith(m_) and "python3 port/run_all.py and python3 port/run_all.py --negative stay" in l for l in hl)
        hook = [l for l in hl if l.startswith(m_ + VERIFY_HOOK_LEAD)]
        hook_ok = len(hook) == 1 and (("reads the same two words itself" in hook[0] and any("--verify    both, in one process" in l for l in hl))
                                     if eng == "python" else ("runs this original-engine script under " + _engine_name[eng]) in hook[0])
        check("gen: %s scaffold header: the one-command usage block + its runner hook line" % eng, usage and hook_ok,
              "" if usage and hook_ok else "usage=%s hook=%s" % (usage, hook[:1]))
    check("combined_verdict emitted into the python scaffold = the receipts skeleton's text, byte for byte",
          combined_verdict_source() is not None and COMBINED_VERDICT_SRC == combined_verdict_source()
          and COMBINED_VERDICT_SRC.rstrip("\n") in texts["python"],
          "sibling %s" % ("absent" if combined_verdict_source() is None else ("same" if COMBINED_VERDICT_SRC == combined_verdict_source() else "differs")))

    def filled_modes(*args, **edit):
        t = texts["python"].replace("got_c1 = float('nan')", "got_c1 = 0.24").replace(
            "got_c2 = float('nan')", "got_c2 = 1.15").replace("shown_c3 = False", "shown_c3 = True")
        for a, b in edit.get("replace", ()):
            t = t.replace(a, b)
        p = os.path.join(tmp, edit.get("name", "verify_modes.py"))
        with open(p, "w") as fh:
            fh.write(t)
        return _run([sys.executable, p] + list(args), tmp)

    rc_v, out_v = filled_modes("--verify")
    lv = out_v.splitlines()
    check("python scaffold --verify (filled): positive PASS then the control TRIPPED, VERIFY-COMBINED PASS, exit 0",
          rc_v == 0 and "VERIFY-POSITIVE PASS exit=0" in lv and "VERIFY-NEGATIVE TRIPPED exit=1" in lv
          and lv[-1] == "VERIFY-COMBINED PASS positive=PASS negative=TRIPPED exit=0"
          and len([l for l in lv if l.startswith("VERIFY-CELL ") and " CONFIRMED " in l]) == 3
          and len([l for l in lv if l.startswith("VERIFY-CELL ") and " CONTRADICTED " in l]) == 3
          and -1 < out_v.find("==== verify: positive mode") < out_v.find("==== verify: negative control") < out_v.find("NEGATIVE-CONTROL TRIPPED as designed") < out_v.find("==== verify: verdicts"),
          "rc=%d %s" % (rc_v, lv[-3:]))
    rc_n, out_n = filled_modes("--negative")
    rc_u, out_u = filled_modes("--verify", "--negative")
    check("python scaffold --negative alone (filled): every cell CONTRADICTED, TRIPPED, exit 1, no VERIFY-COMBINED; --verify with --negative = usage, exit 2",
          rc_n == 1 and len([l for l in out_n.splitlines() if l.startswith("VERIFY-CELL ")]) == 3
          and not [l for l in out_n.splitlines() if l.startswith("VERIFY-CELL ") and " CONTRADICTED " not in l] and "NEGATIVE-CONTROL TRIPPED as designed" in out_n
          and "VERIFY-COMBINED" not in out_n and rc_u == 2 and "usage:" in out_u, "rc=%d,%d" % (rc_n, rc_u))
    rc_e, out_e = _run([sys.executable, py, "--verify"], tmp)
    check("python scaffold --verify (unfilled): VERIFY-COMBINED FAIL positive=FAIL negative=TRIPPED, exit 1",
          rc_e == 1 and out_e.strip().splitlines()[-1] == "VERIFY-COMBINED FAIL positive=FAIL negative=TRIPPED exit=1", "rc=%d" % rc_e)
    rc_d, out_d = filled_modes("--verify", name="verify_defect.py",
                               replace=[("vs_ok = shown_c3 is True and not vs_mutate", "vs_ok = shown_c3 is True")])
    check("python scaffold --verify, a cell that holds under the mutation: VERIFY-NEGATIVE DEFECT, combined FAIL, exit 3",
          rc_d == 3 and "VERIFY-NEGATIVE DEFECT exit=3" in out_d and "NEGATIVE-CONTROL DEFECT" in out_d
          and out_d.strip().splitlines()[-1] == "VERIFY-COMBINED FAIL positive=PASS negative=DEFECT exit=3", "rc=%d" % rc_d)

    # Octave and Rscript legs when available
    if _have("octave"):
        m = os.path.join(tmp, "verify.m")
        with open(m, "w") as fh:
            fh.write(texts["matlab"])
        rc, out = _run(["octave", "--no-gui", "--quiet", "--eval", "verify"], tmp)
        check("Octave: unfilled scaffold CONTRADICTED with error", rc != 0 and "VERIFY-FAIL" in out
              and out.count(" CONTRADICTED ") == 3, " | ".join(out.strip().splitlines()[-2:])[:160])
        t = texts["matlab"].replace("got_c1 = NaN;", "got_c1 = 0.2431;").replace(
            "got_c2 = NaN;", "got_c2 = 1.15;").replace("shown_c3 = false;", "shown_c3 = true;")
        with open(os.path.join(tmp, "verify_filled.m"), "w") as fh:
            fh.write(t)
        rc, out = _run(["octave", "--no-gui", "--quiet", "--eval", "verify_filled"], tmp)
        check("Octave: filled scaffold CONFIRMED", rc == 0 and "VERIFY-OK" in out and out.count(" CONFIRMED ") == 3,
              (out.strip().splitlines() or [""])[-1][:80])
    else:
        skipped.append("octave (2 checks)")
        print("VERIFY-SELFTEST Octave leg                                     SKIP -- octave not on PATH")
    if _have("Rscript"):
        r = os.path.join(tmp, "verify.R")
        with open(r, "w") as fh:
            fh.write(texts["r"])
        rc, out = _run(["Rscript", "--vanilla", r], tmp)
        check("Rscript: unfilled scaffold CONTRADICTED with error", rc != 0 and "VERIFY-FAIL" in out
              and out.count(" CONTRADICTED ") == 3, (out.strip().splitlines() or [""])[-1][:80])
        t = texts["r"].replace("got_c1 <- NA_real_", "got_c1 <- 0.2431").replace(
            "got_c2 <- NA_real_", "got_c2 <- 1.15").replace("shown_c3 <- FALSE", "shown_c3 <- TRUE")
        with open(os.path.join(tmp, "verify_filled.R"), "w") as fh:
            fh.write(t)
        rc, out = _run(["Rscript", "--vanilla", os.path.join(tmp, "verify_filled.R")], tmp)
        check("Rscript: filled scaffold CONFIRMED", rc == 0 and "VERIFY-OK" in out and out.count(" CONFIRMED ") == 3,
              (out.strip().splitlines() or [""])[-1][:80])
    else:
        skipped.append("Rscript (2 checks)")
        print("VERIFY-SELFTEST Rscript leg                                    SKIP -- Rscript not on PATH")

    # check: the generated scaffolds are CLEAN; the specimens each trip their class
    for eng, (fname, text) in {"matlab": ("verify.m", texts["matlab"]), "stata": ("verify.do", texts["stata"]),
                               "r": ("verify.R", texts["r"]), "python": ("verify.py", texts["python"])}.items():
        p = os.path.join(tmp, "gen_" + fname)
        with open(p, "w") as fh:
            fh.write(text)
        res = check_scaffold(p, cells)
        check("check: generated %s scaffold is CLEAN" % eng, res["counts"]["verdict"] == "CLEAN",
              json.dumps({k: v for k, v in res["counts"].items() if isinstance(v, int) and v}))
    specimens = {"matlab": ("bad.m", _BAD_MATLAB, {"swallowed": 1, "unsatisfiable": 1, "exact_double_eq": 1}),
                 "stata": ("bad.do", _BAD_STATA, {"swallowed": 1, "exact_double_eq": 2}),
                 "r": ("bad.R", _BAD_R, {"swallowed": 1}),
                 "python": ("bad.py", _BAD_PY, {"swallowed": 2})}
    for eng, (fname, text, want) in specimens.items():
        p = os.path.join(tmp, fname)
        with open(p, "w") as fh:
            fh.write(text)
        res = check_scaffold(p, cells)
        got = {k: res["counts"][k] for k in want}
        check("check: %s specimen trips %s" % (eng, ",".join(sorted(want))), got == want
              and res["counts"]["verdict"] == "VIOLATES", "got %s" % got)
    # C8 stale_header (WORKFLOW.md 4): every stale form trips, once per line; the not-executed
    # header, a plain comment and a code-only file do not
    stale_specimens = {
        "generated_block.do": "* AUTHORED-NOT-RUN: generated by header_writer.py from ledger/ledger.json; this\n"
                         "* script has NOT been executed on the original engine -- no run was performed.\n"
                         "* Engine version(s) it is believed to verify on: Stata 17 (MP),\n"
                         "* basis: the deposit's README.\n* Run it from the case folder root.\n"
                         "assert 1 == 1\n",
        "prose.m": "% verify.m was authored from the published tables and has NOT been executed - no "
                   "MATLAB run performed here. We believe it verifies on genuine MATLAB R2021a.\n"
                   "assert(1 == 1);\n",
        "narrative.do": "* AUTHORED, NOT RUN: this script was authored from the published\n"
                        "* tables and has NOT been executed -- no run.\n* It is believed to verify on Stata 14.\n"
                        "assert 1 == 1\n",
        "executed.R": "# Authored from the published tables, and EXECUTED on R 4.3.\n"
                      "stopifnot(TRUE)\n"}
    want_stale = {"generated_block.do": 1, "prose.m": 1, "narrative.do": 1, "executed.R": 1}
    got_stale = {}
    for fname, text in stale_specimens.items():
        p = os.path.join(tmp, fname)
        with open(p, "w") as fh:
            fh.write(text)
        got_stale[fname] = check_scaffold(p, [])["counts"]["stale_header"]
    check("check: stale_header trips on the generated block, the prose line, the narrative, the executed clause",
          got_stale == want_stale, str(got_stale))
    p = os.path.join(tmp, "fresh.do")
    with open(p, "w") as fh:
        fh.write("* %s this script has not been executed on Stata.\n* %s Stata 17 (MP).\n"
                 "* Run it from the case folder root.\nassert 1 == 1\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    res = check_scaffold(p, [])
    check("check: the not-executed header and a plain comment trip no stale_header",
          res["counts"]["stale_header"] == 0
          and check_scaffold(os.path.join(tmp, "gen_verify.do"), cells)["counts"]["stale_header"] == 0,
          str(res["counts"]["stale_header"]))
    # C8 fix: the generated block and the prose line are rewritten (versions kept, the authoring
    # source kept on a neutral Written by / Written from line, the basis line kept), the result
    # audits CLEAN on the class and is a fixed point; the narrative and the executed clause are
    # refused, nothing else touched
    _tree0 = CaseTree(set(), set())
    fixed = {}
    for fname in ("generated_block.do", "prose.m"):
        text, rw, rf, _c = fix_scaffold(os.path.join(tmp, fname), _tree0)
        fixed[fname] = (text, rw, rf)
    t_do, rw_do, rf_do = fixed["generated_block.do"]
    t_m, rw_m, rf_m = fixed["prose.m"]
    check("fix: the generated block -> NOT-EXECUTED line + versions kept, the generator on a Written by line, "
          "the basis line kept",
          not rf_do and len(rw_do) == 1 and rw_do[0][0] == "stale_header"
          and t_do.startswith("* %s this script has not been executed on Stata.\n* %s Stata 17 MP.\n"
                              "* Written by header_writer.py from ledger/ledger.json.\n* basis: the deposit's README.\n"
                              "* Run it from the case folder root.\nassert 1 == 1\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
          and "generated by" not in t_do and "AUTHORED" not in t_do,
          repr(t_do[:200]) + " " + str(rf_do))
    check("fix: the prose line -> NOT-EXECUTED line + the version phrase, the authoring clause on a Written "
          "from line",
          not rf_m and len(rw_m) == 1
          and t_m == "%% %s this script has not been executed on MATLAB / GNU Octave.\n%% %s MATLAB R2021a.\n"
                     "%% Written from the published tables.\nassert(1 == 1);\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD),
          repr(t_m[:200]) + " " + str(rf_m))
    ok_fp, why_fp = True, []
    for fname, (text, _rw, _rf) in fixed.items():
        q = os.path.join(tmp, "fixed_" + fname)
        with open(q, "w") as fh:
            fh.write(text)
        c8 = check_scaffold(q, [])["counts"]["stale_header"]
        t2, rw2, rf2, _c2 = fix_scaffold(q, _tree0)
        if c8 or rw2 or rf2 or t2 != text:
            ok_fp = False
            why_fp.append("%s: stale=%d rw=%d rf=%d same=%s" % (fname, c8, len(rw2), len(rf2), t2 == text))
    check("fix: the rewritten headers audit CLEAN on stale_header and are a fixed point", ok_fp, " ".join(why_fp))
    _t, rw_n, rf_n, _c = fix_scaffold(os.path.join(tmp, "narrative.do"), _tree0)
    _t, rw_e, rf_e, _c = fix_scaffold(os.path.join(tmp, "executed.R"), _tree0)
    check("fix: the multi-line narrative and the executed-script clause are refused, nothing rewritten",
          not rw_n and len(rf_n) == 1 and rf_n[0][0] == "stale_header" and "narrative" in rf_n[0][2]
          and not rw_e and len(rf_e) == 1 and "executed script" in rf_e[0][2],
          str(rf_n) + str(rf_e))
    # a CRLF prose file keeps its endings through the header rewrite
    p = os.path.join(tmp, "prose_crlf.R")
    with open(p, "wb") as fh:
        fh.write(b"# verify.R was authored from the published tables and has NOT been executed - no R "
                 b"runtime run performed here. We believe it verifies on genuine R 4.3.\r\nstopifnot(TRUE)\r\n")
    t_c, rw_c, rf_c, _c = fix_scaffold(p, _tree0)
    check("fix: a CRLF prose header keeps CRLF endings",
          not rf_c and t_c == "# %s this script has not been executed on R.\r\n# %s R 4.3.\r\n"
                              "# Written from the published tables.\r\nstopifnot(TRUE)\r\n"
          % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD), repr(t_c))
    # a .wl / .c one-line prose header in a self-closed block comment is rewritten with the
    # closer re-emitted; an unclosed block comment is refused, never a crash
    blk = {"v.wl": ("(* verify.wl was authored from the published tables and has NOT been executed - no "
                    "Mathematica run performed here. We believe it verifies on genuine Mathematica 13. *)\n"
                    "Print[1]\n",
                    "(* %s this script has not been executed on Mathematica. *)\n(* %s Mathematica 13. *)\n"
                    "(* Written from the published tables. *)\nPrint[1]\n"),
           "v.c": ("/* verify.c was authored from the published tables and has NOT been executed - no C "
                   "compiler/runtime run performed here. We believe it verifies on genuine C (gcc 12). */\n"
                   "int main(void) { return 0; }\n",
                   "/* %s this script has not been executed on C. */\n/* %s C. */\n"
                   "/* Written from the published tables. */\nint main(void) { return 0; }\n")}
    ok_b, why_b = True, []
    for fname, (text, want) in blk.items():
        p = os.path.join(tmp, fname)
        with open(p, "w") as fh:
            fh.write(text)
        try:
            t, rw, rf, _c = fix_scaffold(p, _tree0)
        except Exception as e:  # noqa: BLE001
            ok_b = False; why_b.append("%s: %s" % (fname, e.__class__.__name__)); continue
        if rf or len(rw) != 1 or t != want % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD) \
                or check_scaffold(p, [])["counts"]["stale_header"] != 1:
            ok_b = False; why_b.append("%s: %r %s" % (fname, t[:80], rf))
    check("fix: .wl and .c prose headers in self-closed block comments are rewritten with the closer",
          ok_b, " ".join(why_b))
    p = os.path.join(tmp, "unclosed.c")
    with open(p, "w") as fh:
        fh.write("/* verify.c was authored from the published tables and has NOT been executed - no C "
                 "compiler run. */ int main(void) { return 0; }\n")
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    tl_c8 = os.path.join(tmp, "c8_tree.txt")
    with open(tl_c8, "w") as fh:
        fh.write("cases/case_tree/port/run_all.py\n")
    rc_u, out_u = _run([sys.executable, __file__, "fix", p, "--tree-list", tl_c8, "--case-token", "case_tree", "--dry-run"], tmp)
    check("control fix: a block-comment header closed mid-line is refused (exit 2), never a traceback",
          not rw and len(rf) == 1 and "cannot re-emit" in rf[0][2] and rc_u == 2
          and "VERIFY-FIX-REFUSED stale_header" in out_u and "Traceback" not in out_u,
          "rc=%d %s" % (rc_u, out_u[-160:]))
    # the word after `no` is not the engine unless it is one -- the five phrasings on a .do
    # file all name Stata (the extension), `no MATLAB run` names MATLAB, and a file whose
    # extension names no engine is refused
    ok_e, why_e = True, []
    for ph in ("no run was performed.", "no local install.", "no Stata 18 here.",
               "no engine was available.", "no runtime available."):
        p = os.path.join(tmp, "eng.do")
        with open(p, "w") as fh:
            fh.write("* verify.do was authored from the published tables and has NOT been executed - %s\n"
                     "assert 1 == 1\n" % ph)
        t, rw, rf, _c = fix_scaffold(p, _tree0)
        if rf or not t.startswith("* %s this script has not been executed on Stata.\n" % NOT_EXECUTED_TOKEN):
            ok_e = False; why_e.append("%r -> %r %s" % (ph, t.split("\n")[0][-40:], rf))
    check("fix: the five 'no <word>' phrasings name the extension's engine, never the word", ok_e, " ".join(why_e))
    p = os.path.join(tmp, "eng.m")
    with open(p, "w") as fh:
        fh.write("% verify.m was authored from the published tables and has NOT been executed - no MATLAB "
                 "run was performed. We believe it verifies on genuine MATLAB R2019b.\nassert(1 == 1);\n")
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    p2 = os.path.join(tmp, "eng.txt")
    with open(p2, "w") as fh:
        fh.write("# verify.txt was authored from the published tables and has NOT been executed - no "
                 "engine run was performed.\nx = 1\n")
    t2, rw2, rf2, _c = fix_scaffold(p2, _tree0)
    check("fix: an engine word in the clause is read; no engine word and no engine extension is refused",
          not rf and t.startswith("%% %s this script has not been executed on MATLAB / GNU Octave.\n%% %s MATLAB R2019b.\n"
                                  % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
          and not rw2 and len(rf2) == 1 and "names no engine" in rf2[0][2],
          "%r %s | %s" % (t[:90], rf, rf2))
    # a basis line and its wrapped continuation stay as written under the rewritten header,
    # and the result is CLEAN and a fixed point
    p = os.path.join(tmp, "basis_wrapped.do")
    with open(p, "w") as fh:
        fh.write("* AUTHORED-NOT-RUN: generated by header_writer.py from ledger/ledger.json; this\n"
                 "* script has NOT been executed on the original engine -- no run was performed.\n"
                 "* Engine version(s) it is believed to verify on: Stata 17 (MP),\n"
                 "* basis: the deposit's README, whose install note\n"
                 "* which prints the same version string.\n"
                 "* Run it from the case folder root.\nassert 1 == 1\n")
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    q = os.path.join(tmp, "wrapped_fixed.do")
    with open(q, "w") as fh:
        fh.write(t)
    t2, rw2, rf2, _c = fix_scaffold(q, _tree0)
    check("fix: a wrapped basis line stays with the basis line, as written",
          not rf and t == "* %s this script has not been executed on Stata.\n* %s Stata 17 MP.\n"
                          "* Written by header_writer.py from ledger/ledger.json.\n* basis: the deposit's README, whose install note\n"
                          "* which prints the same version string.\n"
                          "* Run it from the case folder root.\nassert 1 == 1\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD)
          and check_scaffold(q, [])["counts"]["stale_header"] == 0
          and t2 == t and not rw2 and not rf2, repr(t))
    # a `*`-led bullet inside a python docstring is no comment (engine-aware
    # marks); a header behind a 45-line preamble block is still read (the window is the leading
    # comment block); the hit text says whether fix rewrites the form or refuses it
    p = os.path.join(tmp, "docstring.py")
    with open(p, "w") as fh:
        fh.write("#!/usr/bin/env python3\n\"\"\"Notes.\n\n* authored from the findings, then run.\n\"\"\"\n"
                 "import sys\nassert True\n")
    p2 = os.path.join(tmp, "preamble_header.do")
    with open(p2, "w") as fh:
        fh.write("".join("* preamble line %d\n" % k for k in range(45))
                 + "* verify.do was authored from the published tables and has NOT been executed - no "
                   "Stata run.\nassert 1 == 1\n")
    r1 = check_scaffold(p, [])["counts"]["stale_header"]
    r2 = check_scaffold(p2, [])
    t2, rw2, rf2, _c = fix_scaffold(p2, _tree0)
    check("check: a docstring bullet is no header; a header behind a 45-line preamble block is read and rewritten",
          r1 == 0 and r2["counts"]["stale_header"] == 1 and r2["hits"]["stale_header"][0][0] == 46
          and not rf2 and len(rw2) == 1 and t2.split("\n")[45].startswith("* %s this script has not been executed on Stata." % NOT_EXECUTED_TOKEN),
          "docstring=%d preamble=%d %s" % (r1, r2["counts"]["stale_header"], rf2))
    forms = {n: check_scaffold(os.path.join(tmp, n), [])["hits"]["stale_header"][0][1].split(" (")[0]
             for n in ("generated_block.do", "prose.m", "narrative.do", "executed.R")}
    check("check: the hit text says which forms fix rewrites and which it refuses",
          forms == {"generated_block.do": "a generated authored-not-run block",
                    "prose.m": "the one-line prose form",
                    "narrative.do": "an authoring narrative",
                    "executed.R": "an authoring clause on an executed script"}, str(forms))
    # the C++ engine word is reachable, and a rewrite whose version tokens name another engine
    # than line 1 is refused; the EViews ' is a comment mark on a .prg and .prg maps to EViews;
    # an open block comment's body lines are comment text, and the open block is rewritten with
    # the file's own continuation prefix
    p = os.path.join(tmp, "v.cpp")
    with open(p, "w") as fh:
        fh.write("// verify.cpp was authored from the published tables and has NOT been executed - no C++ "
                 "toolchain run performed here. We believe it verifies on genuine C++ (g++ 12).\nint main() { return 0; }\n")
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    check("fix: 'no C++ toolchain run' on a .cpp writes 'on C++.' (the engine word, not bare C)",
          not rf and t.startswith("// %s this script has not been executed on C++.\n// %s C++.\n"
                                  % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD)), "%r %s" % (t[:90], rf))
    p = os.path.join(tmp, "mismatch.do")
    with open(p, "w") as fh:
        fh.write("* verify.do was authored from the published tables and has NOT been executed - no Stata "
                 "run here. We believe it verifies on genuine MATLAB R2020b.\nassert 1 == 1\n")
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    p2 = os.path.join(tmp, "agree.m")
    with open(p2, "w") as fh:
        fh.write("% verify.m was authored from the published tables and has NOT been executed - no MATLAB "
                 "run here. We believe it verifies on genuine MATLAB R2020b (the version the package README declares; the reduced-form legs use Stata/MP 16.1).\n"
                 "assert(1 == 1);\n")
    t2, rw2, rf2, _c = fix_scaffold(p2, _tree0)
    check("fix: line 1's engine must equal the engine the version tokens name -- refused when they differ, "
          "a parenthetical naming another engine's leg is no mismatch",
          not rw and len(rf) == 1 and "Stata" in rf[0][2] and "MATLAB" in rf[0][2]
          and not rf2 and t2.startswith("%% %s this script has not been executed on MATLAB / GNU Octave.\n" % NOT_EXECUTED_TOKEN),
          "%s | %s" % (rf, rf2))
    p = os.path.join(tmp, "verify.prg")
    with open(p, "w") as fh:
        fh.write("' verify.prg was authored from the published tables and has NOT been executed - no "
                 "run was performed. We believe it verifies on genuine EViews 12.\n'\n' Case: a synthetic one.\nscalar a = 1\n")
    c8 = check_scaffold(p, [])["counts"]["stale_header"]
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    check("check/fix: the EViews ' is a comment mark on a .prg -- the prose header behind it trips and is "
          "re-emitted, the extension names EViews",
          c8 == 1 and not rf and t == "' %s this script has not been executed on EViews.\n' %s EViews 12.\n"
          "' Written from the published tables.\n'\n"
          "' Case: a synthetic one.\nscalar a = 1\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD), "stale=%d %r %s" % (c8, t[:80], rf))
    blk2 = {"bare.gss": ("/*\nverify.gss was authored from the published tables and has NOT been executed - no "
                         "GAUSS run here. We believe it verifies on genuine GAUSS 10.\nCase: a synthetic one.\n*/\na = 1;\n",
                         "/*\n%s this script has not been executed on GAUSS.\n%s GAUSS 10.\nWritten from the published tables.\n"
                         "Case: a synthetic one.\n*/\na = 1;\n"),
            "open.c": ("/* verify.c was authored from the published tables and has NOT been executed - no C "
                       "compiler run performed here. We believe it verifies on genuine gcc 12.\n *\n * BUILD NOTE: gcc -O2 -o "
                       "verify verify.c\n */\nint main(void) { return 0; }\n",
                       "/* %s this script has not been executed on C.\n * %s C gcc 12.\n * Written from the published tables.\n *\n "
                       "* BUILD NOTE: gcc -O2 -o "
                       "verify verify.c\n */\nint main(void) { return 0; }\n")}
    ok_o, why_o = True, []
    for fname, (text, want) in blk2.items():
        p = os.path.join(tmp, fname)
        with open(p, "w") as fh:
            fh.write(text)
        c8 = check_scaffold(p, [])["counts"]["stale_header"]
        t, rw, rf, _c = fix_scaffold(p, _tree0)
        q = os.path.join(tmp, "fixed_" + fname)
        with open(q, "w") as fh:
            fh.write(t)
        if c8 != 1 or rf or t != want % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD) \
                or check_scaffold(q, [])["counts"]["stale_header"] != 0 or fix_scaffold(q, _tree0)[0] != t:
            ok_o = False; why_o.append("%s: stale=%d %r %s" % (fname, c8, t[:80], rf))
    check("check/fix: an open block comment's body line trips; the open block is rewritten with the file's own "
          "continuation prefix, the block opening and closing where it did", ok_o, " ".join(why_o))
    # the version line is an engine name and version only (WORKFLOW.md 4) --
    # fix keeps the tokens, drops the parenthetical, prefers the script's own Stata pin and
    # refuses a run claim; a written header's field is settled under class version_field_narrative;
    # a written header whose two lines disagree is class header_engine_mismatch, refused
    p = os.path.join(tmp, "settle.do")
    with open(p, "w") as fh:
        fh.write("* verify.do was authored from the published tables and has NOT been executed - no Stata "
                 "run here. We believe it verifies on genuine Stata 13 or later (the deposit's README pins nothing).\n"
                 "version 16\nassert 1 == 1\n")
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    p2 = os.path.join(tmp, "runclaim.R")
    with open(p2, "w") as fh:
        fh.write("# verify.R was authored from the published tables and has NOT been executed - no R run "
                 "here. We believe it verifies on genuine R 3.x/4.x (R 4.3.3 ran the shipped script, exit 0).\nstopifnot(TRUE)\n")
    t2, rw2, rf2, _c = fix_scaffold(p2, _tree0)
    check("fix: the prose rewrite settles the version line to the tokens, the script's own pin preferred; a run "
          "claim is refused",
          not rf and t.startswith("* %s this script has not been executed on Stata.\n* %s Stata 16.\n"
                                  "* Written from the published tables.\nversion 16\n"
                                  % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
          and not rw2 and len(rf2) == 1 and "run claim or provenance" in rf2[0][2], "%r %s | %s" % (t[:120], rf, rf2))
    w1 = ("%% %s this script has not been executed on MATLAB / GNU Octave.\n%% %s MATLAB R2020b (the version the package "
          "README declares for the model layer).\n%% Run it from the case folder root.\nassert(1 == 1);\n"
          % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    p = os.path.join(tmp, "written.m")
    with open(p, "w") as fh:
        fh.write(w1)
    c9 = check_scaffold(p, [])["counts"]["version_field_narrative"]
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    q = os.path.join(tmp, "written_fixed.m")
    with open(q, "w") as fh:
        fh.write(t)
    check("check/fix: a written header's parenthetical is class version_field_narrative; fix settles the line, "
          "the result is CLEAN and a fixed point",
          c9 == 1 and not rf and t == w1.replace(" (the version the package README declares for the model layer).", ".")
          and check_scaffold(q, [])["counts"]["version_field_narrative"] == 0 and fix_scaffold(q, _tree0)[0] == t,
          "c9=%d %r %s" % (c9, t[:120], rf))
    p = os.path.join(tmp, "wrapped.gss")
    with open(p, "w") as fh:
        fh.write("/* %s this script has not been executed on GAUSS.\n** %s GAUSS (any modern version; the deposit\n"
                 "** pins no release).\n**\n** Run from the case folder root.\n*/\na = 1;\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    check("fix: a wrapped version line inside an open block comment is joined and settled, the block kept",
          not rf and t == "/* %s this script has not been executed on GAUSS.\n** %s GAUSS.\n**\n** Run from the case "
                          "folder root.\n*/\na = 1;\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD), "%r %s" % (t[:160], rf))
    p = os.path.join(tmp, "mismatch.cpp")
    with open(p, "w") as fh:
        fh.write("// %s this script has not been executed on C.\n// %s C++.\nint main() { return 0; }\n"
                 % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    res_m = check_scaffold(p, [])
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    p2 = os.path.join(tmp, "agree.cpp")
    with open(p2, "w") as fh:
        fh.write("// %s this script has not been executed on C++.\n// %s C++.\nint main() { return 0; }\n"
                 % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    c_agree = check_scaffold(p2, [])["counts"]
    check("check/fix: a written header whose line 1 and version line disagree is class header_engine_mismatch and "
          "refused; an agreeing one trips no header class",
          res_m["counts"]["header_engine_mismatch"] == 1 and res_m["counts"]["verdict"] == "VIOLATES"
          and not rw and len(rf) == 1 and rf[0][0] == "header_engine_mismatch"
          and c_agree["header_engine_mismatch"] == 0 and c_agree["version_field_narrative"] == 0,
          "%s %s" % (res_m["hits"]["header_engine_mismatch"], rf))
    # the readings: an engine name alone is compliant; a welded requirement is its own class,
    # refused; a compiler named instead of the engine settles to <engine> <compiler> <version>
    p = os.path.join(tmp, "alone.m")
    with open(p, "w") as fh:
        fh.write("%% %s this script has not been executed on MATLAB / GNU Octave.\n%% %s MATLAB.\nassert(1 == 1);\n"
                 % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    c_alone = check_scaffold(p, [])["counts"]
    p2 = os.path.join(tmp, "req.do")
    with open(p2, "w") as fh:
        fh.write("* %s this script has not been executed on Stata.\n* %s Stata 14 or later with reghdfe.\nassert 1 == 1\n"
                 % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    c_req = check_scaffold(p2, [])["counts"]
    _t, rw_r, rf_r, _c = fix_scaffold(p2, _tree0)
    p3 = os.path.join(tmp, "tc.c")
    with open(p3, "w") as fh:
        fh.write("// %s this script has not been executed on C.\n// %s g++ 13.3 / any C99 compiler (the deposit's solver).\n"
                 "int main(void) { return 0; }\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    t3, rw3, rf3, _c = fix_scaffold(p3, _tree0)
    p4 = os.path.join(tmp, "bare_tc.c")
    with open(p4, "w") as fh:
        fh.write("// %s this script has not been executed on C.\n// %s gcc (any C99 compiler).\n"
                 "int main(void) { return 0; }\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    t4, _rw4, rf4, _c = fix_scaffold(p4, _tree0)
    check("check/fix: an engine name alone is compliant; a welded requirement is class version_field_requirement, "
          "refused; a compiler named instead of the engine settles to <engine> <compiler> <version>, a bare "
          "compiler to the engine alone",
          c_alone["version_field_narrative"] == 0 and c_alone["version_field_requirement"] == 0
          and c_alone["header_engine_mismatch"] == 0
          and c_req["version_field_requirement"] == 1 and c_req["version_field_narrative"] == 0
          and not rw_r and len(rf_r) == 1 and rf_r[0][0] == "version_field_requirement"
          and not rf3 and t3.split("\n")[1] == "// %s C g++ 13.3." % VERSIONS_LEAD
          and not rf4 and t4.split("\n")[1] == "// %s C." % VERSIONS_LEAD,
          "%s | %s | %r %s | %r" % (c_alone["verdict"], rf_r, t3[:120], rf3, t4[:120]))
    # the pin follows the mismatch gate; a requirement is refused whatever
    # its separator; an unclosed parenthetical is refused with nothing deleted; an edition token
    # stays without parentheses; out=refused on a refused run
    p = os.path.join(tmp, "pin_mismatch.do")
    with open(p, "w") as fh:
        fh.write("* %s this script has not been executed on Stata.\n* %s MATLAB R2020b.\nversion 16\nassert 1 == 1\n"
                 % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    p2 = os.path.join(tmp, "pin_edition.do")
    with open(p2, "w") as fh:
        fh.write("* %s this script has not been executed on Stata.\n* %s Stata 18 SE.\nversion 16\nassert 1 == 1\n"
                 % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    t2, rw2, rf2, _c = fix_scaffold(p2, _tree0)
    check("fix: the Stata pin follows the mismatch gate (a MATLAB field under 'on Stata.' is refused, never pinned "
          "into agreement) and keeps the edition token",
          not rw and any(r[0] == "header_engine_mismatch" for r in rf)
          and not rf2 and t2.split("\n")[1] == "* %s Stata 16 SE." % VERSIONS_LEAD, "%s | %r %s" % (rf, t2[:100], rf2))
    ok_s, why_s = True, []
    for k, (field, mark, eng, ext) in enumerate((("Stata 15; requires estout", "*", "Stata", "do"),
                                                 ("Stata 15 - requires estout", "*", "Stata", "do"),
                                                 ("Stata 15 (requires estout)", "*", "Stata", "do"),
                                                 ("Stata 17 (MP) with reghdfe", "*", "Stata", "do"),
                                                 ("MATLAB R2021a; requires the Statistics Toolbox", "%", "MATLAB / GNU Octave", "m"))):
        p = os.path.join(tmp, "sep%d.%s" % (k, ext))
        with open(p, "w") as fh:
            fh.write("%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n"
                     % (mark, NOT_EXECUTED_TOKEN, eng, mark, VERSIONS_LEAD, field, mark))
        t, rw, rf, _c = fix_scaffold(p, _tree0)
        if rw or not (len(rf) >= 1 and rf[0][0] == "version_field_requirement"):
            ok_s = False; why_s.append("%s -> %s %s" % (field, [r[0] for r in rw], rf))
    check("fix: a package requirement is refused whatever separator carries it (`;`, a dash, a parenthetical, "
          "`with` after an edition)", ok_s, " ".join(why_s))
    p = os.path.join(tmp, "unclosed_paren.do")
    with open(p, "w") as fh:
        fh.write("* %s this script has not been executed on Stata.\n* %s Stata 17 (MP.\n* Case: a synthetic one.\n"
                 "* pins the values the ledger carries.\nassert 1 == 1\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    res_u = check_scaffold(p, [])
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    p2 = os.path.join(tmp, "blank_paren.do")
    with open(p2, "w") as fh:
        fh.write("* %s this script has not been executed on Stata.\n* %s Stata 14 (the README names 14\n*\n"
                 "*   and the package requires it).\nassert 1 == 1\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    t2, rw2, rf2, _c = fix_scaffold(p2, _tree0)
    check("check/fix: an unclosed parenthetical is refused with nothing deleted and the following lines never read "
          "as its continuation; a blank line inside a wrapped parenthetical refuses too",
          not rw and len(rf) == 1 and "does not close" in rf[0][2]
          and "ledger" not in res_u["hits"]["version_field_narrative"][0][1]
          and not rw2 and len(rf2) == 1 and "before a blank line" in rf2[0][2], "%s | %s" % (rf, rf2))
    p = os.path.join(tmp, "edition_paren.do")
    with open(p, "w") as fh:
        fh.write("* %s this script has not been executed on Stata.\n* %s Stata 17 (MP).\nassert 1 == 1\n"
                 % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    c_e = check_scaffold(p, [])["counts"]
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    check("check/fix: an edition token in parentheses is no narrative hit and settles without them (Stata 17 (MP) "
          "-> Stata 17 MP, a punctuation rewrite)",
          c_e["version_field_narrative"] == 0 and not rf and [r[0] for r in rw] == ["version_field_edition"]
          and t.split("\n")[1] == "* %s Stata 17 MP." % VERSIONS_LEAD, "%s %s %r" % (c_e["version_field_narrative"], rw, t[:100]))
    p = os.path.join(tmp, "out_refused.do")
    with open(p, "w") as fh:
        fh.write("* %s this script has not been executed on Stata.\n* %s Stata 14 or later with reghdfe.\n"
                 "assert round(x, 0.01) == 1.23\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    rc_o, out_o = _run([sys.executable, __file__, "fix", p, "--tree-list", tl_c8, "--case-token", "case_tree"], tmp)
    check("control fix: a run that refused prints out=refused, never a path nothing was written to",
          rc_o == 2 and "out=refused" in out_o and "VERIFY-FIX exact_double_eq" in out_o, "rc=%d %s" % (rc_o, out_o[-160:]))
    # a platform clause is no requirement; the edition class is a check
    # class (check clean <=> fix no-op); the summary columns sum to rewrites; a version prefix
    # command pins nothing; a non-package object settles
    ok_p, why_p = True, []
    for k, (mark, eng, field, want, ext) in enumerate((("#", "R", "R 4.1.0 (running under macOS)", "R 4.1.0", "R"),
                                                       ("*", "Stata", "Stata 17 (running on Windows)", "Stata 17", "do"),
                                                       ("*", "Stata", "Stata 14 (with the rebuilt sample)", "Stata 14", "do"),
                                                       ("*", "Stata", "Stata 12 (with aweight/sureg conventions)", "Stata 12", "do"),
                                                       ("//", "C", "C (built with g++)", "C", "c"))):
        p = os.path.join(tmp, "np%d.%s" % (k, ext))
        with open(p, "w") as fh:
            fh.write("%s %s this script has not been executed on %s.\n%s %s %s.\n%s body\n"
                     % (mark, NOT_EXECUTED_TOKEN, eng, mark, VERSIONS_LEAD, field, mark))
        c = check_scaffold(p, [])["counts"]
        t, rw, rf, _c = fix_scaffold(p, _tree0)
        if c["version_field_requirement"] or rf or t.split("\n")[1] != "%s %s %s." % (mark, VERSIONS_LEAD, want):
            ok_p = False; why_p.append("%s -> req=%d %s %r" % (field, c["version_field_requirement"], rf, t.split("\n")[1][:60]))
    check("check/fix: a platform clause, data, a built-in option or a compiler is no package requirement -- the "
          "field settles to the bare version", ok_p, " ".join(why_p))
    p = os.path.join(tmp, "edition_check.do")
    with open(p, "w") as fh:
        fh.write("* %s this script has not been executed on Stata.\n* %s Stata 17 (MP).\nassert 1 == 1\n"
                 % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    c_e = check_scaffold(p, [])["counts"]
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    q = os.path.join(tmp, "edition_checked.do")
    with open(q, "w") as fh:
        fh.write(t)
    c_q = check_scaffold(q, [])["counts"]
    check("check/fix: version_field_edition is a check class, so check clean <=> fix is a no-op (Stata 17 (MP) "
          "flagged, written as Stata 17 MP, then clean and a fixed point)",
          c_e["version_field_edition"] == 1 and c_e["verdict"] == "VIOLATES" and [r[0] for r in rw] == ["version_field_edition"]
          and c_q["version_field_edition"] == 0 and fix_scaffold(q, _tree0)[0] == t, "%s %s %s" % (c_e["version_field_edition"], rw, c_q["version_field_edition"]))
    p = os.path.join(tmp, "two_classes.do")
    with open(p, "w") as fh:
        fh.write("* %s this script has not been executed on Stata.\n* %s Stata 17 (MP).\nassert round(x, 0.01) == 1.23\n"
                 % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    rc_s, out_s = _run([sys.executable, __file__, "fix", p, "--tree-list", tl_c8, "--case-token", "case_tree", "--dry-run"], tmp)
    summary = [l for l in out_s.splitlines() if l.startswith("VERIFY-FIX-SUMMARY")]
    cols = dict(kv.split("=", 1) for kv in summary[-1].split()[1:] if "=" in kv) if summary else {}
    check("control fix: VERIFY-FIX-SUMMARY has one column per rewrite class and the columns sum to rewrites=",
          rc_s == 0 and all(k in cols for k in _REWRITE_CLASSES)
          and int(cols.get("rewrites", -1)) == sum(int(cols[k]) for k in _REWRITE_CLASSES if k in cols)
          and cols.get("exact_double_eq") == "1" and cols.get("version_field_edition") == "1",
          "rc=%d %s" % (rc_s, summary[-1][-200:] if summary else out_s[-160:]))
    p = os.path.join(tmp, "prefix_pin.do")
    with open(p, "w") as fh:
        fh.write("* %s this script has not been executed on Stata.\n* %s Stata 11 or later (the deposit sets no version).\n"
                 "assert 1 == 1\nversion 8: reg y x\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    p2 = os.path.join(tmp, "stmt_pin.do")
    with open(p2, "w") as fh:
        fh.write("* %s this script has not been executed on Stata.\n* %s Stata 11 or later (the deposit sets no version).\n"
                 "version 12\nassert 1 == 1\n" % (NOT_EXECUTED_TOKEN, VERSIONS_LEAD))
    t2, rw2, rf2, _c = fix_scaffold(p2, _tree0)
    check("fix: a 'version N:' prefix command pins nothing (the field keeps 'Stata 11 or later'); a 'version N' "
          "statement pins",
          not rf and t.split("\n")[1] == "* %s Stata 11 or later." % VERSIONS_LEAD
          and not rf2 and t2.split("\n")[1] == "* %s Stata 12." % VERSIONS_LEAD, "%r | %r" % (t.split("\n")[1], t2.split("\n")[1]))
    # C10: every realized value is displayed before the assertion that can stop the run -
    # gen emits VERIFY-VALUE ahead of each verdict in the four engines; check reports an undisplayed
    # assertion; fix inserts the display in the engine's idiom, refuses an assertion with no comparison
    ok_g, why_g = True, []
    for eng, fname in (("stata", "gen_verify.do"), ("matlab", "gen_verify.m"), ("r", "gen_verify.R"), ("python", "gen_verify.py")):
        gp = os.path.join(tmp, fname)
        if not os.path.isfile(gp):
            ok_g = False; why_g.append("%s missing" % fname); continue
        with open(gp, encoding="utf-8") as fh:
            glines = fh.read().split("\n")
        vals = [i for i, l in enumerate(glines) if "VERIFY-VALUE" in l and not l.lstrip().startswith(("*", "%", "#"))]
        verd = [i for i, l in enumerate(glines) if "VERIFY-CELL" in l and not l.lstrip().startswith(("*", "%", "#"))]
        c9 = check_scaffold(gp, cells)["counts"]["assert_before_display"]
        if not vals or not verd or len(vals) < len(verd) or any(not any(v < w for v in vals) for w in verd) or c9:
            ok_g = False; why_g.append("%s values=%d verdicts=%d c9=%d" % (fname, len(vals), len(verd), c9))
    check("gen: every cell's realized value is displayed on its own VERIFY-VALUE line ahead of its verdict, in all four "
          "engines, and the scaffold audits clean on assert_before_display", ok_g, " ".join(why_g))
    ok_c, why_c = True, []
    for eng, fname, body, want in (
            ("stata", "c9.do", "* header\nscalar got = 1\nassert abs(scalar(got) - 0.243) < 1e-3\n", "display %21.17g scalar(got)   // VERIFY-VALUE scalar(got)"),
            ("matlab", "c9.m", "% header\ngot = mean(x);\nassert(abs(got - 0.243) < 1e-3);\n", "fprintf('%.17g\\n', got);   % VERIFY-VALUE got"),
            ("r", "c9.R", "# header\ngot <- mean(x)\nstopifnot(abs(got - 0.243) < 1e-3)\n", "cat(sprintf('%.17g\\n', got))   # VERIFY-VALUE got"),
            ("python", "c9.py", "# header\ngot = 1\nassert abs(got - 0.243) < 1e-3\n", "print(repr(got))   # VERIFY-VALUE got")):
        p = os.path.join(tmp, fname)
        with open(p, "w") as fh:
            fh.write(body)
        c9 = check_scaffold(p, [])["counts"]["assert_before_display"]
        t, rw, rf, _c = fix_scaffold(p, _tree0)
        q = os.path.join(tmp, "fixed_" + fname)
        with open(q, "w") as fh:
            fh.write(t)
        if c9 != 1 or rf or t.split("\n")[2] != want or check_scaffold(q, [])["counts"]["assert_before_display"] or fix_scaffold(q, _tree0)[0] != t:
            ok_c = False; why_c.append("%s c9=%d %r %s" % (fname, c9, t.split("\n")[2][:60], rf))
    check("check/fix: an undisplayed assertion is class assert_before_display in all four engines; fix inserts the "
          "engine's display idiom ahead of it, clean and a fixed point after", ok_c, " ".join(why_c))
    # the refusal guard: fix never emits a display that halts the run ahead of the assertion
    def _fix_of(fname, body):
        p = os.path.join(tmp, fname)
        with open(p, "w") as fh:
            fh.write(body)
        t, rw, rf, _c = fix_scaffold(p, _tree0)
        return t, [x for x in rw if x[0] == "assert_before_display"], [x for x in rf if x[0] == "assert_before_display"]
    t, rw, rf = _fix_of("g1.m", "% header\ncb = 1; mp = 2;\nassert(abs(cb/mp) > 4 && abs(-20.0/-4.7) > 4);\n")
    # the unary minus is the literal's sign -- the literal-only clause
    # realizes nothing and `cb/mp` is displayed alone, never `-20.0/`; a qualified assertion over a
    # generated variable is folded (its qualifier carried), the refusal staying for a scalar
    check("guard: a unary minus after a binary operator is a literal's sign -- cb/mp displayed alone, never -20.0/",
          not rf and len(rw) == 1 and "fprintf('%.17g\\n', cb/mp);" in t and "-20.0/)" not in t
          and "-20.0/-4.7" not in "\n".join(l for l in t.split("\n") if "VERIFY-VALUE" in l), str(rf or rw)[:200])
    t, rw, rf = _fix_of("g2.do", "* header\ngen x = 1\nassert reldif(x, log(x + 1)) < 1e-6 if !missing(x)\n")
    t2, rw2, rf2 = _fix_of("g2b.do", "* header\nsummarize y\nscalar x = r(mean)\nassert x > 0 if _n == 1\n")
    check("guard: a qualified assertion over a variable is folded with its qualifier; over a scalar it is refused",
          not rf and len(rw) == 1 and "list x if (!missing(x)) & !(reldif(x, log(x + 1)) < 1e-6)" in t and "summarize x if (!missing(x))" in t
          and len(rf2) == 1 and not rw2 and "qualifier" in rf2[0][2] and not [l for l in t2.split("\n") if "VERIFY-VALUE" in l], str(rf or rw)[:200])
    # a reduced-precision display is class display_reduced_precision; fix writes the full-precision
    # line beside it and the fixed file is clean
    p_red = os.path.join(tmp, "red.do")
    with open(p_red, "w") as fh: fh.write("* header\nsummarize x\nscalar got = r(mean)\ndisplay %9.6f got\nassert abs(got - 0.243) < 1e-3\n")
    c_red = check_scaffold(p_red, [], tree=_tree0)["counts"]
    t_red, rw_red, rf_red, _c = fix_scaffold(p_red, _tree0)
    p_red2 = os.path.join(tmp, "red_fixed.do")
    with open(p_red2, "w") as fh: fh.write(t_red)
    c_red2 = check_scaffold(p_red2, [], tree=_tree0)["counts"]
    check("class display_reduced_precision: display %9.6f got does not credit; fix writes display %21.17g got beside it; CLEAN after",
          c_red["display_reduced_precision"] == 1 and c_red["assert_before_display"] == 0 and not rf_red
          and [x[0] for x in rw_red] == ["display_reduced_precision"] and "display %21.17g got" in t_red and "display %9.6f got" in t_red
          and c_red2["display_reduced_precision"] == 0 and c_red2["assert_before_display"] == 0, "%s %s" % (c_red, rw_red)[:200])
    t, rw, rf = _fix_of("g3.do", "* header\nscalar a = 1\nscalar b = 1\nassert reldif(a, b) < 1e-6, fast\n")
    check("guard: a Stata option tail stops the expression -- reldif(a, b) is displayed, never 1e-6, fast",
          not rf and len(rw) == 1 and "display %21.17g reldif(a, b)" in t and "1e-6, fast" not in "\n".join(l for l in t.split("\n") if "VERIFY-VALUE" in l), str(rw)[:200])
    t, rw, rf = _fix_of("g4.do", "* header\ngen name = \"x\"\nassert strpos(name, \"(\") == 0\n")
    check("guard: a bracket inside a string literal is text -- strpos(name, \"(\") is displayed, not refused",
          not rf and len(rw) == 1 and 'list name if !(strpos(name, "(") == 0)' in t and "summarize name" in t, str(rf or rw)[:200])   # a generated variable: the every-observation forms
    p = os.path.join(tmp, "c9_refuse.m")
    with open(p, "w") as fh:
        fh.write("% header\ngot = mean(x);\nassert(all(isfinite(got)));\n")
    t, rw, rf, _c = fix_scaffold(p, _tree0)
    p2 = os.path.join(tmp, "c9_shown.do")
    with open(p2, "w") as fh:
        fh.write("* header\nscalar got = 1\ndisplay %21.17g scalar(got)\nassert abs(scalar(got) - 0.243) < 1e-3\n")
    check("fix: an assertion with no comparison is refused (a hand displays the value); an assertion whose value "
          "was displayed earlier is no hit",
          not [r for r in rw if r[0] == "assert_before_display"] and any(r[0] == "assert_before_display" for r in rf)
          and check_scaffold(p2, [])["counts"]["assert_before_display"] == 0, "%s %s" % (rw, rf))
    # the requirement object rule, the clause rule, the two-engine slash form, the `version N;` pin and the AMPL entry
    ok_f, why_f = True, []
    for field, eng, want_cls in (("Stata 15 (with reghdfe estimates)", "Stata", "version_field_requirement"),
                                 ("R 4.1 (with data.table)", "R", "version_field_requirement"),
                                 ("Stata 12 (with aweight/sureg conventions)", "Stata", None),
                                 ("Stata 15 with the rebuilt sample", "Stata", "version_field_narrative"),
                                 ("MATLAB 7.0+ / GNU Octave 3.0+", "MATLAB / GNU Octave", None),      # settles (slash form)
                                 ("Stata 13 or later", "Stata", None)):
        got_cls = _settle_version_field(field, eng)[2]
        if got_cls != want_cls:
            ok_f = False; why_f.append("%s -> %s" % (field, got_cls))
    pin_ok = _stata_version_pin([("#delimit ;", 1), ("version 13;", 2)]) == "13" and _stata_version_pin([("version 8: reg y", 1)]) is None
    check("settle: the object decides a requirement (reghdfe estimates, data.table), a tail noun settles an unknown object, "
          "an unparenthesised clause is narrative, two versioned engines settle to the slash form; a 'version N;' statement pins",
          ok_f and pin_ok and _engine_word("no AMPL run") == "AMPL" and _ENGINE_NAME_BY_EXT[".run"] == "AMPL"
          and _settle_version_field("MATLAB 7.0 or above, GNU Octave 3.0 or above", "MATLAB / GNU Octave")[0]
          == "MATLAB 7.0 or above / GNU Octave 3.0 or above"
          and _settle_version_field("Stata 14 or later", "Stata")[0] == "Stata 14 or later"
          and _settle_version_field("Stata 13.1+", "Stata")[0] == "Stata 13.1+"
          and _apply_version_pin("Stata 11 or later", "11") == "Stata 11 or later"
          and _apply_version_pin("Stata 11 or later", "13") == "Stata 13",
          " ".join(why_f) + (" pin" if not pin_ok else ""))
    # rounded pin: the port value present only at print precision; coverage: cells never named
    p = os.path.join(tmp, "rounded.m")
    with open(p, "w") as fh:
        fh.write("assert(abs(0.24 - 0.29) > 0.01);\ndisp('VERIFY-CELL x PASS');\n")
    res = check_scaffold(p, cells)
    check("check: rounded pin + missing coverage detected",
          res["counts"]["rounded_pin"] == 1 and res["counts"]["uncovered"] == 2,
          json.dumps({k: v for k, v in res["counts"].items() if isinstance(v, int)}))
    # probe: a pin that appears only inside a printed string is not a pin
    ok, why = True, []
    for eng, fname, text in _VERIFY_STRING_PINS:
        p = os.path.join(tmp, fname)
        with open(p, "w") as fh:
            fh.write(text)
        res = check_scaffold(p, cells)
        k = res["counts"]
        if not (k["uncovered"] == 2 and k["rounded_pin"] == 0
                and all("named in code" in d for _ln, d in res["hits"]["uncovered"])):
            ok = False
            why.append("%s uncovered=%d rounded_pin=%d" % (fname, k["uncovered"], k["rounded_pin"]))
    check("verify probe: a pin inside a string literal is not a pin (uncovered fires)", ok, " ".join(why))
    # unsatisfiable with the exact specimen form and a satisfiable control
    p = os.path.join(tmp, "sat.m")
    with open(p, "w") as fh:
        fh.write("assert(abs(100/6.4 - 15.6) <= 0.05);\nassert(abs(100/21.5 - 4.65) < 0.03);\n")
    res = check_scaffold(p, cells)
    check("check: satisfiable literal asserts do not trip", res["counts"]["unsatisfiable"] == 0)
    # the right-hand side is the whole literal expression; `^` / `**` are the power
    p = os.path.join(tmp, "rhs_ok.m")
    with open(p, "w") as fh:
        fh.write("assert(abs(100/6.4 - 15.6) < 0.025 + 1e-12);\nassert(abs(0.0525 - 0.053) <= 0.0005 + 1e-12);\n"
                 "assert(6^7 == 279936);\nassert(abs(1.2345 - 1.23) < 0.5*10^-2);\nassert(15 + 1 == 16);\n")
    k_ok = check_scaffold(p, cells)["counts"]["unsatisfiable"]
    p = os.path.join(tmp, "rhs_ok.py")
    with open(p, "w") as fh:
        fh.write("assert 6**7 == 279936\nassert abs(0.0525 - 0.053) <= 0.0005 + 1e-12\nassert x + 1 == 2\n")
    k_ok_py = check_scaffold(p, cells)["counts"]["unsatisfiable"]
    p = os.path.join(tmp, "rhs_ok.do")
    with open(p, "w") as fh:
        fh.write("assert 2^10 == 1024\nassert abs(0.08815 - 0.0881) <= 0.00005 + 1e-12\n")
    k_ok_do = check_scaffold(p, cells)["counts"]["unsatisfiable"]
    p = os.path.join(tmp, "rhs_bad.m")
    with open(p, "w") as fh:
        fh.write("assert(abs(100/6.4 - 15.6) < 0.01 + 1e-12);\nassert(6^7 == 279937);\nassert(abs(0.0525 - 0.053) <= 0.0005 - 1e-12);\n")
    r_bad = check_scaffold(p, cells)
    check("check: whole right-hand side (`< t + 1e-12`) and `^`/`**` power evaluate -- true forms CLEAN, false forms trip",
          k_ok == 0 and k_ok_py == 0 and k_ok_do == 0 and r_bad["counts"]["unsatisfiable"] == 3
          and [h[0] for h in r_bad["hits"]["unsatisfiable"]] == [1, 2, 3],
          "ok=%d,%d,%d bad=%s" % (k_ok, k_ok_py, k_ok_do, r_bad["hits"]["unsatisfiable"]))

    # adversarial forms: what the auditor must see, and what it must not invent
    p = os.path.join(tmp, "adv.m")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(_ADV_MATLAB)
    res = check_scaffold(p, cells)
    k = res["counts"]
    sw = [h[0] for h in res["hits"]["swallowed"]]
    check("check: one-line try and an unclosed try are swallowed (MATLAB)",
          k["swallowed"] == 2 and sw == [2, 13], "lines %s" % sw)
    check("check: unicode minus + nested parens literal assert is unsatisfiable",
          k["unsatisfiable"] == 1 and res["hits"]["unsatisfiable"][0][0] == 6,
          str(res["hits"]["unsatisfiable"]))
    check("check: binary minus after ) keeps the pin; an index literal is no rounded pin",
          k["uncovered"] == 0 and k["rounded_pin"] == 0,
          json.dumps({x: k[x] for x in ("uncovered", "rounded_pin")}))
    check("check: %{ %} block ignored; PASS after %d in a string is a verdict line",
          k["implicit_assert"] == 0 and k["exact_double_eq"] == 0)
    p = os.path.join(tmp, "adv.do")
    with open(p, "w") as fh:
        fh.write(_ADV_STATA)
    res = check_scaffold(p, cells)
    k = res["counts"]
    sw = [h[0] for h in res["hits"]["swallowed"]]
    check("check: qui/noi prefixes before capture are swallowed; housekeeping exempt (Stata)",
          k["swallowed"] == 3 and sw == [2, 3, 4], "lines %s" % sw)
    eq = [h[0] for h in res["hits"]["exact_double_eq"]]
    check("check: exact equality reversed / leading-dot / /// continued (Stata)",
          k["exact_double_eq"] == 3 and eq == [6, 7, 8], "lines %s" % eq)
    check("check: leading-dot pins cover; /* */ block and // inside a string ignored",
          k["uncovered"] == 0 and k["rounded_pin"] == 0 and k["unsatisfiable"] == 0
          and k["implicit_assert"] == 0, json.dumps({x: v for x, v in k.items() if isinstance(v, int)}))
    p = os.path.join(tmp, "adv.py")
    with open(p, "w") as fh:
        fh.write(_ADV_PY)
    res = check_scaffold(p, cells)
    k = res["counts"]
    check("check: suppress() is swallowed; a comment mention is not coverage (python)",
          k["swallowed"] == 1 and k["uncovered"] == 2 and k["rounded_pin"] == 0,
          json.dumps({x: v for x, v in k.items() if isinstance(v, int)}))

    # the literal scan runs whether or not the value_id is named in code
    p = os.path.join(tmp, "probe_idonly.m")
    with open(p, "w") as fh:          # nothing but one id-naming PASS line per claim cell
        fh.write("".join("disp('VERIFY-CELL %s PASS');\n" % c.value_id for c in cells))
    res = check_scaffold(p, cells)
    k = res["counts"]
    check("probe: id-only verdict lines are not pins (uncovered fires, not CLEAN)",
          k["uncovered"] == 2 and k["verdict"] == "VIOLATES"
          and all("named in code" in d for _ln, d in res["hits"]["uncovered"]),
          json.dumps({x: v for x, v in k.items() if isinstance(v, int)}))
    p = os.path.join(tmp, "probe_rounded_ids.m")
    with open(p, "w") as fh:          # print-precision pin for the rd cell, ids named beside
        fh.write("assert(abs(got1 - 0.24) < 0.005); id1 = 't1_c1_beta';\n"
                 "assert(got2 >= 1.12 && got2 <= 1.19); id2 = 't1_c2_range';\n"
                 "id3 = 'app_n_obs'; disp(id3);\n")
    res = check_scaffold(p, cells)
    k = res["counts"]
    check("probe: a print-precision pin beside its value_id is a rounded pin",
          k["rounded_pin"] == 1 and k["uncovered"] == 0
          and res["hits"]["rounded_pin"][0][1].startswith("t1_c1_beta")
          and "named in code" in res["hits"]["rounded_pin"][0][1],
          json.dumps({x: v for x, v in k.items() if isinstance(v, int)}))

    # an unconditional always-PASS script must trip `unconditional`;
    # the id-only probe above is one (no hard-fail path + three PASS lines under no condition)
    check("probe: id-only always-PASS trips unconditional (no hard-fail path + 3 lines)",
          _probe_uncond(tmp, cells, "probe_idonly.m", None) == [0, 1, 2, 3])
    for eng, fname, text in _UNCOND_NEGATIVE:
        lines = _probe_uncond(tmp, cells, fname, text)
        check("probe: %s always-PASS variant trips unconditional (%s)" % (eng, fname),
              lines == _UNCOND_NEGATIVE_LINES[fname], "hit lines %s" % lines)
    for eng, fname, text in _UNCOND_POSITIVE:
        lines = _probe_uncond(tmp, cells, fname, text)
        check("probe: %s conditional verdict forms are not flagged" % eng, lines == [],
              "hit lines %s" % lines)
    for eng, fname, text, want in _UNCOND_CONFIRMED:
        lines = _probe_uncond(tmp, cells, fname, text)
        check("probe: %s CONFIRMED audited as PASS is (%s)" % (eng, fname), lines == want, "hit lines %s" % lines)
    hits = check_scaffold(os.path.join(tmp, "probe_alwaysconfirmed.py"), cells)["hits"]["unconditional"]
    check("probe: the unconditional hit names the mark it found",
          any(d.startswith("CONFIRMED printed under no condition") for _l, d in hits), str(hits)[:160])

    # further probes: a wrapper that decides nothing is no condition; a swallowed hard-fail
    # is no hard-fail path; the legitimate forms (two Stata macros in one header, a MATLAB
    # transpose beside a pin, `end` as an index, else/elif branches) stay CLEAN
    ok, why = True, []
    for eng, fname, text, want in _VERIFY_TAUTOLOGY:
        lines = _probe_uncond(tmp, cells, fname, text)
        if lines != want:
            ok = False
            why.append("%s hit lines %s want %s" % (fname, lines, want))
    check("verify probe: if True / if 1 / if true / if (TRUE) / else-of-if-False is no condition",
          ok, " ".join(why))
    ok, why = True, []
    for eng, fname, text, want in _VERIFY_SWALLOWED_GATE:
        lines = _probe_uncond(tmp, cells, fname, text)
        if lines != want:
            ok = False
            why.append("%s hit lines %s want %s" % (fname, lines, want))
    check("verify probe: a hard-fail inside try/catch, capture, try() is no hard-fail path", ok,
          " ".join(why))
    ok, why = True, []
    for eng, fname, text in _VERIFY_COND_CONTROLS:
        p = os.path.join(tmp, fname)
        with open(p, "w") as fh:
            fh.write(text)
        k = check_scaffold(p, cells)["counts"]
        other = {x: v for x, v in k.items() if isinstance(v, int) and v and x != "claim_cells"}
        if other:                                    # every class, C10 included: the controls display their values
            ok = False
            why.append("%s %s" % (fname, json.dumps(other)))
    check("verify probe: macros / transpose / x(end) / else branches stay CLEAN on every class (controls)", ok,
          " ".join(why))


    # C7 receipts by shipped name: a synthetic case tree with timestamped receipt names;
    # probes that must trip, controls that must stay CLEAN, `fix` rewrites that audit CLEAN and
    # change nothing on their own output; round-equality rewrites in all four engines.
    ct = os.path.join(tmp, "case_tree")
    for d in ("logs", "port", "original", "archive"):
        os.makedirs(os.path.join(ct, d), exist_ok=True)
    for f in ("logs/tab1_20260101T000000Z.log", "logs/fdb_tab1.log", "logs/out_fig2_20260101T000000Z.log",
              "logs/present.log", "logs/alpha_note.log", "logs/beta_note.log", "port/run_all.py", "archive/dep.dta"):
        with open(os.path.join(ct, f), "w") as fh:
            fh.write("receipt 0.243\n")
    tree = CaseTree.from_case_dir(ct)
    check("case tree: archive/ excluded, dirs derived",
          "logs/present.log" in tree.files and "archive/dep.dta" not in tree.files and "logs" in tree.dirs
          and tree.candidates("logs/out/fig2.json") == ["logs/out_fig2_20260101T000000Z.log"]
          and _pick_family(tree.candidates("logs/note.txt"), "note") == (None, [])
          and _pick_family(tree.candidates("logs/tab1.txt"), _expected_stem("logs/tab1.txt"))
          == (("logs", "tab1", ".log"), ["logs/tab1_20260101T000000Z.log"])
          and _expected_stem("logs/out/fig2.json") == "out_fig2" and _expected_stem("logs/x_20260101T000000Z.log") == "x"
          and _expected_stem("port/receipts/bias.m") == "bias")
    tl = os.path.join(tmp, "tree_list.txt")
    with open(tl, "w") as fh:
        fh.write("".join("cases/case_tree/%s\n" % f for f in sorted(tree.files | {"archive/dep.dta"})))
        fh.write("cases/other_case/logs/tab1.txt\n")
    tree2 = CaseTree.from_tree_list(tl, "case_tree")
    check("case tree from a tree listing equals the folder walk", tree2.files == tree.files)
    tl2 = os.path.join(tmp, "tree_list_prefixed.txt")
    with open(tl2, "w") as fh:
        fh.write("".join("audits/2026/case_tree/%s\n" % f for f in sorted(tree.files)))
    tree3 = CaseTree.from_tree_list(tl2, "case_tree", "audits/2026/")
    check("case tree from a tree listing under a non-default --tree-prefix equals the folder walk",
          tree3.files == tree.files)
    tl3 = os.path.join(tmp, "tree_list_dotslash.txt")       # as `find . -type f` prints it
    with open(tl3, "w") as fh:
        fh.write("".join("./cases/case_tree/%s\n" % f for f in sorted(tree.files)))
        fh.write("./cases/other_case/logs/tab1.txt\n")
    tl4 = os.path.join(tmp, "tree_list_dotslash_token.txt")  # ./<token>/<path> under --tree-prefix .
    with open(tl4, "w") as fh:
        fh.write("".join("./case_tree/%s\n" % f for f in sorted(tree.files)))
    check("case tree from a ./-prefixed tree listing (default prefix and --tree-prefix .) equals the folder walk",
          CaseTree.from_tree_list(tl3, "case_tree").files == tree.files
          and CaseTree.from_tree_list(tl4, "case_tree", ".").files == tree.files)
    check("Run-from header: original/ before a later directory path reads as original, not as that path",
          declared_cwd("* Run from original/ (writes output/figs/)\n")[0][0] == "original"
          and declared_cwd("* Run from original (writes output/figs/ and logs/)\n")[0][0] == "original"
          and declared_cwd("* Run from original/ (cases/c/original/)\n")[0][0] == "original"
          and declared_cwd("* Run from the case folder root (writes output/figs/)\n")[0][0] == "")
    check("Run-from header: one-segment case paths (--tree-prefix .) read as root / original",
          declared_cwd("* Run from 10.xxxx_yy/:  stata -b do original/verify.do\n")[0][0] == ""
          and declared_cwd("* Run from ./10.xxxx_yy/original/.\n")[0][0] == "original"
          and declared_cwd("* Run from 10.xxxx_yy/original/ (10.xxxx_yy/original/)\n")[0][0] == "original"
          and declared_cwd("* Run from `cases/10.xxxx_yy/`\n")[0][0] == "")
    check("Run-from header forms read as root / original / deposit / ambiguous",
          declared_cwd("* Run from the case folder root (cases/c/):  stata -b do original/verify.do\n")[0][0] == ""
          and declared_cwd("% Run from original/ (cases/c/original/):  matlab -batch verify\n")[0][0] == "original"
          and declared_cwd("* Run from cases/10.xxxx_yy/original/.\n")[0][0] == "original"
          and declared_cwd("* Run from this original/ directory with the deposit staged in ../archive/\n")[0][0] == "original"
          and declared_cwd("# Run it from the case folder root; the deposit must be staged under archive/.\n")[0][0] == ""
          and declared_cwd("* Run from the deposit root archive/deposit/ (staging receipt: logs/stage.log)\n")[0][0] == "archive/deposit"
          and declared_cwd("* Run from audits/2026/10.xxxx_yy/original/.\n")[0][0] == "original"
          and declared_cwd("* Run from ./audits/2026/10.xxxx_yy/:  stata -b do original/verify.do\n")[0][0] == ""
          and declared_cwd("* Run from the case folder root.\n")[1] == "header"
          and declared_cwd("* no header here\n")[1] is None
          and declared_cwd("* runs from anywhere in base Stata.\n")[1] is None)

    def rcp(fname, text, cells_=None, tr=tree):
        p = os.path.join(tmp, fname)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
        r = check_scaffold(p, cells_ or [], tree=tr)
        return p, r

    ROOT_DO = "* Run from the case folder root (cases/case_tree/):  stata -b do original/verify.do\n"
    ORIG_M = "% Run from original/ (cases/case_tree/original/):  matlab -batch verify\n"
    ROOT_PY = "# Run from the case folder root (cases/case_tree/):  python3 original/verify.py\n"
    ROOT_R = "# Run from the case folder root (cases/case_tree/):  Rscript original/verify.R\n"
    p_do, r = rcp("rc_probe.do", ROOT_DO + "clear all\nconfirm file \"logs/tab1.txt\"\nset obs 1\n"
                  "gen strL b = fileread(\"logs/tab1.txt\")\nassert strpos(b, \"0.243\") > 0\n"
                  "capture confirm file \"logs/out/fig2.json\"\nassert _rc == 0\n")
    check("C7 probe: Stata confirm / fileread / capture-confirm of unshipped names trip (3 hits, cwd root)",
          r["counts"]["unshipped_receipt"] == 3 and [h[0] for h in r["hits"]["unshipped_receipt"]] == [3, 5, 7]
          and r["cwd"]["declared"] == "" and all("stem family" in h[1] for h in r["hits"]["unshipped_receipt"]),
          json.dumps(r["hits"]["unshipped_receipt"])[:200])
    p_m, r = rcp("rc_probe.m", ORIG_M + "assert(exist('../logs/out/fig2.json', 'file') == 2);\n"
                 "txt = fileread('../logs/tab1.txt');\nassert(numel(txt) >= 0);\n")
    check("C7 probe: MATLAB exist / fileread of unshipped names trip (2 hits, cwd original)",
          r["counts"]["unshipped_receipt"] == 2 and r["cwd"]["declared"] == "original"
          and "logs/out_fig2*.log" in r["hits"]["unshipped_receipt"][0][1])
    p_py, r = rcp("rc_probe.py", ROOT_PY + "import os\nassert os.path.exists(\"logs/tab1.txt\")\n"
                  "with open(\"logs/tab1.txt\") as fh:\n    txt = fh.read()\nassert len(txt) >= 0\n")
    check("C7 probe: python os.path.exists / open of an unshipped name trip (2 hits)",
          r["counts"]["unshipped_receipt"] == 2)
    p_r, r = rcp("rc_probe.R", ROOT_R + "stopifnot(file.exists(\"logs/tab1.txt\"))\n"
                 "txt <- readLines(\"logs/tab1.txt\")\nstopifnot(length(txt) >= 0)\n")
    check("C7 probe: R file.exists / readLines of an unshipped name trip (2 hits)",
          r["counts"]["unshipped_receipt"] == 2)
    ok, why = True, []
    for fname, text in [
        ("rc_ctl.do", ROOT_DO + "local vs_files : dir \"logs\" files \"tab1*.log\", respectcase\n"
         "assert `: word count `vs_files'' >= 1\nlocal vs_f : word 1 of `vs_files'\n"
         "gen strL base = fileread(\"logs/`vs_f'\")\nconfirm file \"logs/present.log\"\n"
         "confirm file \"archive/dep.dta\"\nconfirm file \"archive/missing.dta\"\nuse \"archive/missing.dta\"\n"
         "di \"see logs/tab1.txt\"\nconfirm file \"logs\"\n"),
        ("rc_ctl.m", ORIG_M + "vs_d = dir('../logs/out_fig2*.log'); assert(~isempty(vs_d));\n"
         "txt = fileread(fullfile(vs_d(1).folder, vs_d(1).name));\n"
         "assert(exist('../logs/present.log', 'file') == 2);\nassert(exist('../archive/dep.dta', 'file') == 2);\n"),
        ("rc_ctl.R", ROOT_R + "vs_files <- list.files(\"logs\", pattern = \"^tab1.*\\\\.log$\")\n"
         "stopifnot(length(vs_files) >= 1)\nstopifnot(file.exists(\"logs/present.log\"))\n"),
        ("rc_ctl.py", ROOT_PY + "import glob, os\nvs_files = sorted(glob.glob(\"logs/tab1*.log\"))\n"
         "assert len(vs_files) >= 1\nassert os.path.exists(\"logs/present.log\")\nassert os.path.exists(\"port/run_all.py\")\n"),
        ("rc_noheader.do", "* a scaffold with no Run-from line\nconfirm file \"../logs/present.log\"\n"
         "confirm file \"logs/present.log\"\n"),
        ("rc_frag.m", ORIG_M + "base = '../archive';\nassert(exist([base '/TABLE_II.csv'], 'file') == 2);\n"
         "assert(exist('Supplementary/data/x.dta', 'file') == 2);\n"),
    ]:
        _p, r = rcp(fname, text)
        if r["counts"]["unshipped_receipt"] != 0:
            ok = False
            why.append("%s %s" % (fname, r["hits"]["unshipped_receipt"]))
    check("C7 controls: glob forms, shipped names, archive/ and fragment paths, a displayed path, no-header both-cwd resolve stay CLEAN",
          ok, " ".join(why)[:200])
    _p, r = rcp("rc_contra.do", ROOT_DO + "confirm file \"../logs/present.log\"\n")
    check("C7 probe: a path that resolves only from the other cwd is a header/path contradiction hit",
          r["counts"]["unshipped_receipt"] == 1 and "contradict" in r["hits"]["unshipped_receipt"][0][1])
    _p, r = rcp("rc_tl.do", ROOT_DO + "confirm file \"logs/tab1.txt\"\nconfirm file \"logs/present.log\"\n", tr=tree2)
    check("C7 probe: --tree-list tree gives the same verdict as the folder walk", r["counts"]["unshipped_receipt"] == 1)
    # fix: rewrites into the glob forms, the output audits CLEAN and is a fixed point
    ok, why, fixed = True, [], {}
    for p in (p_do, p_m, p_py, p_r):
        text, rw, rf, _c = fix_scaffold(p, tree)
        q = os.path.join(tmp, "fixed_" + os.path.basename(p))
        with open(q, "w", encoding="utf-8") as fh:
            fh.write(text)
        fixed[p] = q
        r2 = check_scaffold(q, [], tree=tree)
        text2, rw2, rf2, _c2 = fix_scaffold(q, tree)
        if rf or not rw or r2["counts"]["unshipped_receipt"] or rw2 or rf2 or text2 != text:
            ok = False
            why.append("%s rw=%d rf=%d after=%d idem=%s" % (os.path.basename(p), len(rw), len(rf),
                                                             r2["counts"]["unshipped_receipt"], not rw2))
    check("fix: C7 hits rewritten in all four engines, output CLEAN and a fixed point (idempotent)", ok, " ".join(why))
    fdo, fm, fpy, fr = (_read_text(fixed[k]) for k in (p_do, p_m, p_py, p_r))
    check("fix: Stata glob form (dir / word count / word 1 of), capture-confirm + assert _rc pair replaced",
          "local vs_files : dir \"logs\" files \"tab1*.log\", respectcase" in fdo
          and "assert `: word count `vs_files'' >= 1" in fdo
          and "local vs_f2 : word 1 of `vs_files'" in fdo and "fileread(\"logs/`vs_f2'\")" in fdo
          and "files \"out_fig2*.log\"" in fdo and "assert _rc == 0" not in fdo and "capture" not in fdo, fdo[-300:])
    check("fix: MATLAB dir()/fullfile form; python glob.glob + import glob; R list.files(pattern=)",
          "vs_d = dir('../logs/out_fig2*.log'); assert(~isempty(vs_d));" in fm
          and "fileread(fullfile(vs_d2(1).folder, vs_d2(1).name))" in fm
          and "import glob" in fpy and "vs_files = sorted(glob.glob(\"logs/tab1*.log\"))" in fpy
          and "(len(vs_files) >= 1)" in fpy and "open(vs_files[0])" in fpy
          and "vs_files <- list.files(\"logs\", pattern = \"^tab1.*\\\\.log$\")" in fr
          and "(length(vs_files) >= 1)" in fr and "readLines(file.path(\"logs\", vs_files[1]))" in fr,
          (fm + fpy + fr)[:300])
    rc_py, out_py = _run([sys.executable, fixed[p_py]], ct)
    check("fix: the rewritten python probe executes from the case root (rc 0)", rc_py == 0, out_py[-200:])
    if _have("octave"):
        with open(os.path.join(ct, "original", "fixed_probe.m"), "w") as fh:
            fh.write(fm)
        rc_o, out_o = _run(["octave", "--no-gui", "--quiet", "--eval", "fixed_probe"], os.path.join(ct, "original"))
        check("fix: Octave runs the rewritten MATLAB probe from original/ (rc 0)", rc_o == 0, out_o[-200:])
    else:
        skipped.append("octave fix probe (1 check)")
        print("VERIFY-SELFTEST Octave fix probe                               SKIP -- octave not on PATH")
    if _have("Rscript"):
        rc_r, out_r = _run(["Rscript", "--vanilla", fixed[p_r]], ct)
        check("fix: Rscript runs the rewritten R probe from the case root (rc 0)", rc_r == 0, out_r[-200:])
    else:
        skipped.append("Rscript fix probe (1 check)")
        print("VERIFY-SELFTEST Rscript fix probe                              SKIP -- Rscript not on PATH")
    # fix refusals: 0 candidates, 2 families, a header/path contradiction -- exit 2, nothing written
    ok, why = True, []
    for fname, text in [("rf_none.do", ROOT_DO + "confirm file \"logs/nothing.txt\"\n"),
                        ("rf_two.do", ROOT_DO + "confirm file \"logs/note.txt\"\n"),
                        ("rf_contra.do", ROOT_DO + "confirm file \"../logs/present.log\"\n"),
                        ("rf_macro.do", ROOT_DO + "local u = 0.1\nassert round(x, `u') == 0.7\n")]:
        p = os.path.join(tmp, fname)
        with open(p, "w") as fh:
            fh.write(text)
        outp = os.path.join(tmp, fname + ".out")
        rc, out = _run([sys.executable, __file__, "fix", p, "--case", ct, "--out", outp], tmp)
        if rc != 2 or "VERIFY-FIX-REFUSED" not in out or "REFUSED" not in out or os.path.exists(outp):
            ok = False
            why.append("%s rc=%d" % (fname, rc))
    check("fix: 0 candidates / two stem families / cwd contradiction / macro unit are refused (exit 2, nothing written)",
          ok, " ".join(why))
    # a glob wider than the family (tab1*.log would also match tab10_<stamp>.log) is
    # never emitted -- the one family file is named instead
    with open(os.path.join(ct, "logs", "tab10_20260101T000000Z.log"), "w") as fh:
        fh.write("other\n")
    tree_w = CaseTree.from_case_dir(ct)
    p = os.path.join(tmp, "widen.do")
    with open(p, "w") as fh:
        fh.write(ROOT_DO + "confirm file \"logs/tab1.txt\"\ngen strL b = fileread(\"logs/tab1.txt\")\n")
    tw, rww, rfw, _cw = fix_scaffold(p, tree_w)
    os.unlink(os.path.join(ct, "logs", "tab10_20260101T000000Z.log"))
    check("fix: a glob that would widen the check past the family names the exact file instead",
          not rfw and len(rww) == 2 and "logs/tab1_20260101T000000Z.log" in tw and "tab1*" not in tw
          and check_scaffold(p, [], tree=tree_w)["counts"]["unshipped_receipt"] == 2, tw[-200:])
    # R2: round(x, u) == lit -> abs(round(x, u) - lit) < u/2 in every engine
    ok, why = True, []
    for fname, text, want in [
        ("req.do", ROOT_DO + "scalar cost = 0.055*13.25\nassert round(cost, 0.1) == 0.7\n"
         "assert 0.729 == round(cost, 0.001)\nassert round(cost, 0.01) == .73 | round(cost, 1) == 1\n",
         ["assert abs(round(cost, 0.1) - 0.7) < 0.05", "assert abs(round(cost, 0.001) - 0.729) < 0.0005",
          "assert abs(round(cost, 0.01) - .73) < 0.005 | round(cost, 1) == 1"]),
        ("req.m", ORIG_M + "x = 0.72875;\nassert(round(x*10)/10 == 0.7);\nassert(floor(8.352856*10)/10 == 8.3);\n"
         "assert(round(x, 2) == 0.73);\n",
         ["assert(abs(round(x*10)/10 - 0.7) < 0.05);", "assert(abs(floor(8.352856*10)/10 - 8.3) < 0.05);",
          "assert(abs(round(x, 2) - 0.73) < 0.005);"]),
        ("req.R", ROOT_R + "x <- 0.3241\nstopifnot(round(x, 2) == 0.32)\nstopifnot(round(x, digits = 3) == -0.324 | TRUE)\n",
         ["stopifnot(abs(round(x, 2) - 0.32) < 0.005)", "stopifnot(abs(round(x, digits = 3) + 0.324) < 0.0005 | TRUE)"]),
        ("req.py", ROOT_PY + "x = 0.3241\nassert round(x, 2) == 0.32\n", ["assert abs(round(x, 2) - 0.32) < 0.005"]),
    ]:
        p = os.path.join(tmp, fname)
        with open(p, "w") as fh:
            fh.write(text)
        before = check_scaffold(p, [], tree=tree)["counts"]["exact_double_eq"]
        new, rw, rf, _c = fix_scaffold(p, tree)
        q = os.path.join(tmp, "fixed_" + fname)
        with open(q, "w") as fh:
            fh.write(new)
        after = check_scaffold(q, [], tree=tree)
        new2, rw2, rf2, _c2 = fix_scaffold(q, tree)
        rw_r2 = [r for r in rw if r[0] == "exact_double_eq"]      # C10 adds a display ahead of each assertion too
        if (before != len(want) or rf or len(rw_r2) != len(want) or after["counts"]["exact_double_eq"]
                or after["counts"]["unsatisfiable"] or rw2 or new2 != new or not all(w in new for w in want)):
            ok = False
            why.append("%s before=%d rw=%d after=%d idem=%s text=%r" % (
                fname, before, len(rw_r2), after["counts"]["exact_double_eq"], not rw2, new[-160:]))
    check("fix: round(x, u) == lit -> abs(round(x, u) - lit) < u/2 in Stata / MATLAB / R / python, CLEAN after, idempotent",
          ok, " ".join(why)[:300])
    rc_py, out_py = _run([sys.executable, os.path.join(tmp, "fixed_req.py")], tmp)
    check("fix: the rewritten python round probe executes (rc 0)", rc_py == 0, out_py[-120:])
    # the CLI: dry-run writes nothing and prints one VERIFY-FIX per rewrite; check on a --tree-list
    outp = os.path.join(tmp, "cli_out.do")
    rc_d, out_d = _run([sys.executable, __file__, "fix", p_do, "--tree-list", tl, "--case-token", "case_tree",
                        "--dry-run", "--out", outp], tmp)
    dry_wrote = os.path.exists(outp)
    rc_c, out_c = _run([sys.executable, __file__, "check", p_do, "--tree-list", tl, "--case-token", "case_tree"], tmp)
    rc_w, out_w = _run([sys.executable, __file__, "fix", p_do, "--tree-list", tl, "--case-token", "case_tree",
                        "--out", outp], tmp)
    rc_c2, out_c2 = _run([sys.executable, __file__, "check", outp, "--tree-list", tl, "--case-token", "case_tree"], tmp)
    check("CLI: fix --dry-run prints 3 VERIFY-FIX lines and writes nothing; check --tree-list exits 1 then 0 on the fixed file",
          rc_d == 0 and out_d.count("VERIFY-FIX unshipped_receipt") == 3 and "recheck=CLEAN" in out_d
          and not dry_wrote and rc_c == 1 and "unshipped_receipt=3" in out_c and "cwd=case root" in out_c
          and rc_w == 0 and os.path.exists(outp) and "unshipped_receipt=0" in out_c2 and "exact_double_eq=0" in out_c2,
          "rc=%d,%d,%d,%d" % (rc_d, rc_c, rc_w, rc_c2))
    rc_n, out_n = _run([sys.executable, __file__, "check", p_do], tmp)
    check("CLI: check with neither --case nor --tree-list is refused (exit 2)", rc_n == 2 and "REFUSED" in out_n)

    n_ok = sum(results)
    # the documented count is the full run (Octave and Rscript on PATH); an absent engine
    # SKIPs its execution checks and is named here so the two counts are not read as a drift
    print("VERIFY-SELFTEST %d/%d checks pass%s" % (
        n_ok, len(results), (" (SKIP: %s not on PATH)" % ", ".join(skipped)) if skipped else ""))
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if n_ok == len(results) else 1


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")

    def common(p):
        p.add_argument("--claim", action="append", metavar="rd=SEC|nr=SEC",
                       help="override the claim section read from card/database.md")
        p.add_argument("--rel", type=float, default=DEFAULT_REL,
                       help="relative term of the tolerance (default %g)" % DEFAULT_REL)

    p = sub.add_parser("cells", help="list the claim-bearing cells")
    p.add_argument("case_dir")
    common(p)
    p.add_argument("--context", action="store_true")
    p.add_argument("--json-out")

    p = sub.add_parser("gen", help="write the scaffolds")
    p.add_argument("case_dir")
    common(p)
    p.add_argument("--engine", action="append", required=True, choices=sorted(EMITTERS))
    p.add_argument("--legs", help="legs JSON (see module docstring)")
    p.add_argument("--out", help="output directory (default <case_dir>/original)")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force", action="store_true", help="overwrite existing scaffolds")
    p.add_argument("--context", action="store_true")
    p.add_argument("--case-token", help="case name for the headers (default: folder name)")
    p.add_argument("--allow-uncovered", action="store_true")
    p.add_argument("--header-line", action="append", default=None, metavar="TEXT",
                   help="a line every scaffold opens with, written as a comment ahead of the not-executed header "
                        "(repeatable, kept in order; a licence line, for example); none by default, so a "
                        "generated scaffold states no copyright and no licence")

    p = sub.add_parser("check", help="audit an existing scaffold")
    p.add_argument("scaffold")
    p.add_argument("--case", help="case folder (claims from its ledger; receipts against its tree)")
    p.add_argument("--tree-list", help="file listing of a directory of case folders "
                                       "(<prefix>/<token>/<path> lines) the receipt literals resolve "
                                       "against instead of a case folder")
    p.add_argument("--case-token", help="case token for --tree-list (default: parent of original/, "
                                        "else the header's Case line)")
    p.add_argument("--tree-prefix", default=TREE_PREFIX_DEFAULT,
                   help="directory the case folders are listed under in --tree-list (default %(default)s; "
                        "'.' when the lines start at <token>/)")
    common(p)
    p.add_argument("--engine", choices=sorted(EMITTERS) + ["generic"])
    p.add_argument("--json-out")

    p = sub.add_parser("fix", help="rewrite unshipped receipt names to the shipped stem glob and "
                                   "exact rounded equalities to a half-unit tolerance")
    p.add_argument("scaffold")
    p.add_argument("--case", help="case folder whose tree the receipts resolve against")
    p.add_argument("--tree-list", help="file listing of a directory of case folders instead of a case folder")
    p.add_argument("--case-token")
    p.add_argument("--tree-prefix", default=TREE_PREFIX_DEFAULT,
                   help="directory the case folders are listed under in --tree-list (default %(default)s)")
    p.add_argument("--engine", choices=sorted(EMITTERS) + ["generic"])
    p.add_argument("--out", help="write the rewritten scaffold here (default: in place)")
    p.add_argument("--dry-run", action="store_true", help="print the rewrites, write nothing")

    sub.add_parser("selftest", help="synthetic end-to-end test")

    args = ap.parse_args(argv)
    try:
        if args.cmd == "cells":
            return cmd_cells(args)
        if args.cmd == "gen":
            return cmd_gen(args)
        if args.cmd == "check":
            return cmd_check(args)
        if args.cmd == "fix":
            return cmd_fix(args)
        if args.cmd == "selftest":
            return selftest()
    except Refusal as e:          # exit 2 = refused (never 1, which is `check`'s VIOLATES)
        sys.stderr.write("verify_scaffold: REFUSED %s\n" % e.message)
        return 2
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
