# verify_scaffold

Two tools for the verification scripts of a case folder. `verify_scaffold.py` generates the per-leg original-engine
scripts `original/verify.<ext>` from a case's ledger (WORKFLOW.md phase 4) and audits or repairs hand-written ones
for the defect classes an engine run would expose. `verify_receipts_template.py` is the annotated skeleton of the
per-case `port/verify_receipts.py` (WORKFLOW.md phase 5) with its `--negative` control and one-command `--verify`.

## Install and use

Plain Python 3, standard library only, for `verify_scaffold.py`; `verify_receipts_template.py` needs `numpy` (in
the `dev` extra of the repository's root package: `pip install -e ".[dev]"` at the repository root). `verify_scaffold.py` reads a
case's `ledger/ledger.json` through the functions of `tools/ledger/ledger_validate.py` when that file sits beside it
(a name it lacks is served by the local copy and named on stderr and in the `rounding_rule=` field of `cells`).
The MATLAB, Stata and R scaffolds it writes are run under their engines by the operator; the python scaffold runs
itself. GNU Octave and Rscript, when on PATH, let the selftest execute the scaffolds it generates.

```
python3 tools/verify_scaffold/verify_scaffold.py cells <case>                        # the claim-bearing cells
python3 tools/verify_scaffold/verify_scaffold.py gen <case> --engine stata --dry-run  # one scaffold per leg
python3 tools/verify_scaffold/verify_scaffold.py gen <case> --engine stata --legs LEGS.json [--context] [--allow-uncovered] [--force]
python3 tools/verify_scaffold/verify_scaffold.py gen <case> --engine r --header-line 'SPDX-License-Identifier: MIT'   # a comment line of your own; none by default
python3 tools/verify_scaffold/verify_scaffold.py check <case>/original/verify.do --case <case>       # audit
python3 tools/verify_scaffold/verify_scaffold.py check <case>/original/verify.do --tree-list TREE.txt [--tree-prefix DIR] [--json-out F]
python3 tools/verify_scaffold/verify_scaffold.py fix <case>/original/verify.do --case <case> --dry-run [--out FILE]
python3 tools/verify_scaffold/verify_receipts_template.py --selftest [--negative | --verify | --emit-refs]
```

Exit status, every `verify_scaffold.py` subcommand but `selftest`: 0 done or CLEAN; 1 `check` found a violation; 2 refused by the
tool itself (a claim that is not a section, a legs file naming unknown cells or not readable as JSON, a claim cell no
leg covers, an unsafe token, a `--header-line` holding a line break, an existing scaffold without `--force`, no ledger or one that is not readable JSON, a
scaffold path that does not exist, a `fix` hit it cannot resolve to one candidate), the reason on stderr after
`verify_scaffold: REFUSED`, or usage. `verify_receipts_template.py`: 0 pass (and, under `--verify`, a
tripping control), 1 the positive mode failed or the control tripped as designed under `--negative`, 2 inputs not
staged or usage, 3 the control did not trip (DEFECT).

`--tree-list` audits a script against a file listing of a directory of case folders instead of a case folder on
disk (the receipt classes only): one `<prefix>/<token>/<path>` line per file, as `find <dir> -type f` or a
version-control listing prints it, with `--tree-prefix` the directory the case folders are listed under (default
`cases`; `.` when the lines start at `<token>/`) and `--case-token` the folder name of the case; a leading `./` on
a line (as `find . -type f` prints it) is dropped. A reader uses it when the case folder is not at hand but its
file list is. The header's `Run from` line is read the same way: the first directory path on the line names the
cwd (`<prefix>/<token>/` or, under `--tree-prefix .`, `<token>/` is the case root; the same with `original/`
appended is the original folder; a later path such as `(writes output/figs/)` names an output, not the cwd), else
the words `case folder root`, `deposit root` / `archive/...` or `original` decide.

## Modules

| module | what it covers |
|---|---|
| `verify_scaffold.py` | `cells` (the claim-bearing cells of `earliest_rundifference` / `earliest_nonrunnable`, read as the ledger validator's C1 / C2 read them; `--claim rd=` / `nr=` overrides, `--context`); `gen` (one scaffold per leg per engine -- MATLAB / Octave, Stata, R, python -- pinning the ledger's unrounded `reproduced` with `tol = max(print-precision half-ulp, 1e-8·\|v\|)`, one `VERIFY-VALUE` and one `VERIFY-CELL <value_id> CONFIRMED\|CONTRADICTED status=pin leg=pin:<orientation> port=<value> printed=<print> parsed=<pin or interval> decimals=<d> detail=<text>` line per cell (this module's contract C3, in the line grammar of `tools/verify/README.md` with its own marks and the `status=` field after the mark: CONFIRMED means the engine's value confirms the ledger's recorded value in its orientation, `status=pin`, CONTRADICTED that it does not; a scaffold line never carries PASS\|FAIL -- a `tools/verify` line carries PASS\|FAIL with `status=REPRODUCED\|DIFFERS`, and PASS means the port's value meets the print; `detail=` carries `tol=<t> pin=<0\|1> print_same=<0\|1>`, or `blocker_shown=<0\|1>` on a non-runnable cell, or `uncovered=1`), a `VERIFY-SUMMARY` (`confirmed=` `contradicted=` `cells=`), a hard engine error on any CONTRADICTED cell, no try/catch, the not-executed header (no copyright or licence line ahead of it unless `--header-line` gives one: each TEXT a comment line, in the order given), the one-command form `python3 port/run_all.py --verify` documented in every header, `--negative` / `--verify` in the python scaffold); `check` (the defect classes: `swallowed`, `unsatisfiable`, `exact_double_eq`, `rounded_pin`, coverage, `implicit_assert`, `unconditional` (a PASS or a CONFIRMED -- the affirming mark of either line grammar -- printed under no condition over a computed quantity, or a script with no hard-fail path outside try/catch/capture), an assertion whose realized value is not displayed before it (`assert_before_display`, C10: the engine's own number would be hidden when the run stops there), `display_reduced_precision`, unshipped receipts (`unshipped_receipt`, C7), stale headers (`stale_header`, C8: the authored-not-run forms in the leading comment block -- a generated `AUTHORED-NOT-RUN: generated by ...` block, an `AUTHORED, NOT RUN` narrative, the one-line prose `<script> was authored from ... and has NOT been executed ...`, any other authoring clause; `fix` rewrites the generated block and the one-line prose into the not-executed header, keeping the authoring source after it as a `Written by ...` or `Written from ...` line and a generated block's `basis:` line as written, and refuses the others, which are rewritten by hand), a version line that is not an engine name and version only (`version_field_narrative`, C9: a parenthetical, a run claim or provenance pattern, a source clause), `version_field_requirement`, `version_field_edition`, `version_field_two_engines`, `header_engine_mismatch`); `fix` (rewrites unshipped receipts into the engine's glob form, exact rounded equalities into a half-unit tolerance, stale headers into the not-executed header, version lines to engine-and-version tokens, and inserts the full-precision display ahead of an undisplayed assertion; refuses what only a hand can settle); `selftest` |
| `verify_receipts_template.py` | the `port/verify_receipts.py` pattern: sha256 pins on every deposit file read, reference values transcribed only from measured runs, justified tolerances (bit-equality only for discrete semantics), one `RECEIPT-VERIFY <name> PASS\|FAIL` line per check, the mandatory `--negative` in-memory mutation control (a control that declares no must-trip check is a DEFECT), `--verify` (the positive mode then the control in one invocation, the `VERIFY-POSITIVE` / `VERIFY-NEGATIVE` / `VERIFY-COMBINED` verdict lines), `--emit-refs`, `--selftest` |
| `tests/test_verify_scaffold_rules.py` | the rule tests: receipts by shipped name, rounded equality, the not-executed header, the header lines `gen --header-line` writes (none by default), the version-line classes, display before assert, the `fix` rewriter's file handling, the receipts skeleton's `--verify`, the VERIFY-CELL line grammar (C3), this README's stated selftest row |

The rules a script follows, in one paragraph (the module docstring states each in full). Every claim cell carries
its unrounded pin, its tolerance, its printed string and an orientation (the verdict line's `status=pin`,
`leg=pin:<orientation>`, `port=`, `parsed=`, `printed=`, `decimals=` and `detail=` fields; CONFIRMED = the pin holds, the
engine's value confirms the recorded value in its orientation; CONTRADICTED = it does not), and an unfilled scaffold
contradicts every cell.
The realized value is displayed at full precision before the assertion that can stop the run
(C10, WORKFLOW.md 4: a failed leg then shows the engine's own number without a re-run). The header states that the
script has not been executed on its engine, and its version line is an engine name
and version only (WORKFLOW.md 4): an edition token stays without parentheses, a package or toolbox requirement
belongs on the execution record's `Original:` line, and provenance, run claims and source clauses are the
`version_field_narrative` class. A receipt is asserted by a name the case tree ships or a glob of its stem (C7), and a
rounded value is never compared exactly.

## Running the tests

Selftest: 146 checks with Octave and Rscript on PATH; 140 with neither, the `unshipped_receipt` and `stale_header` classes and the `fix` rewrites included (python3 tools/verify_scaffold/verify_scaffold.py selftest)

```
python3 tools/verify_scaffold/verify_scaffold.py selftest            # each absent engine SKIPs its 3 execution checks, named on the summary line
cd tools/verify_scaffold && python3 -m pytest tests -q
python3 tools/verify_scaffold/tests/test_verify_scaffold_rules.py    # the same tests standalone; exits 1 on the first failure
python3 tools/verify_scaffold/verify_receipts_template.py --selftest --verify   # exit 0: both modes, the three verdict lines
```

`VERIFY_SCAFFOLD_PATH` / `VERIFY_RECEIPTS_PATH` point the rule tests at another copy of either tool. One rule test
runs the selftest as a subprocess and requires every check to pass; another requires the `Selftest:` row above to
name the count the tool's docstring states. Fixture values in the tests are synthetic.

## Basis

The tools implement WORKFLOW.md phase 4 (the original-engine verification scripts and the not-executed header
convention) and phase 5 (the receipts pattern, the negative control, the one-command form). No statistical engine
stands behind them: a generated scaffold is written for an engine the operator
runs, states in its header that it has not been executed, and cannot pass silently -- an unfilled scaffold fails
every cell and ends in a hard engine error. Correctness of the generator, the auditor and the rewriter rests on the
selftest (the generated Octave and R scaffolds executed when those
engines are on PATH) and on the rule tests; a file that passes `check` is a fixed point of `fix`.

## Where the detail is

- `WORKFLOW.md` (repository root), phases 4 and 5 -- the contracts these tools serve.
- The `verify_scaffold.py` module docstring -- the contract a generated script follows (orientations `differs` /
  `reproduces` / `nonrunnable`, tolerances, the legs file, the display-before-assert rule and the precision that
  credits, the header and version-line rules with every settle / refuse case, how `check` reads code, the C7
  receipt resolution and the `fix` glob forms per engine, the exit table).
- The `verify_receipts_template.py` docstring and body -- the receipts pattern annotated line by line, the exit-code
  contract, the verdict-line formats.

## License

MIT License. Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
Third-party components keep their own licenses (THIRD_PARTY.md).
