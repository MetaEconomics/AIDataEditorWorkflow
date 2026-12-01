# log_grader_selftest

Synthetic-fixture self-test for `../log_grader.py` (the grade-by-log runner contract: L1-L6, E1, E2, N1).
The fixtures are minimal synthetic log shapes for the four false-verdict classes an exit-code
runner books (fixtures S1..S4 of the module's selftest table), their follow-up
shapes, one clean and one error fixture per engine vocabulary, the rc-check and generic
routes, the no-executed-statement rule (L6), the launcher-failure lines, the no-exit-status
rule (E2) and nested stages (N1). The shapes are labelled S1..S4;
data, file and variable names are generic, and the per-engine, launcher, E2 and N1 fixtures are
synthetic shapes only.

| fixture | what it models | expected |
|---|---|---|
| `S1_figure_leg_r601_exit0`, `S1b_table_leg_r199_exit0` | fixture S1: a Stata leg that dies on an anchored `r(601)` / `r(199)` with exit code 0 (the shape an exit-code runner books PASS) | FAIL |
| `S2_early_completion_runtime_floor` | fixture S2: an early "completion" -- a clean-looking master log after a run far shorter than its estimate (L4 runtime sanity) | FAIL |
| `S2b_missing_output` | fixture S2b: the chain's products are never written (L5) | FAIL |
| `S3_installer_abort_rc0` | fixture S3: a master that dies seconds after launch with exit 0 after its installer aborts (`r(199)`), far short of its `est_min` (L2 + L4) | FAIL |
| `S4a_sentinel_echoed_comment_is_clean` | fixture S4a: a per-leg sentinel (an invented marker; no engine carries a default sentinel) whose text appears only on echoed `. *` comment lines (direction 2: no false FAIL) | PASS |
| `S4b_sentinel_engine_output_fail` | fixture S4b: an engine-output line starts with that sentinel's text; its `. ` echo and `> ` continuation do not fire (direction 1, L3) | FAIL |
| `optout_grade_by_exit_flips_S1` | `--grade-by-exit`: exit 0 = PASS again, log verdict reported as advisory | PASS |
| `L4_pass_above_floor_and_frac` | L4 PASS side: est_min 120 min clears the 60-min floor and a 600 s runtime clears the 5% (360 s) requirement | PASS |
| `TYPE_BLOCK_false_r601_mitigated` | mitigation: a `type`d file's verbatim content containing an `r(601);`-shaped line is excluded from the anchored-r() check | PASS |
| `TYPE_BLOCK_then_real_error` | mitigation is scoped: a REAL anchored error right after the type block still FAILs | FAIL |
| `KNOWNLIMIT_display_fileread_r601` | KNOWN LIMITATION, pinned: `file read` + `display` of the same verbatim content is NOT mitigated -- reads FAIL though nothing failed | FAIL |
| `KNOWNLIMIT_display_endofdo_crash` | KNOWN LIMITATION, pinned: `display "end of do-file"` right before Stata dies with no further output reads PASS | PASS |
| **generic routes** | | |
| `generic_exit0`, `generic_empty_log_exit0` | a generic leg with no log (or an empty one) and exit 0: exit 0 alone is not a verdict -- **UNGRADED** | UNGRADED |
| `generic_clean_log_exit0_UNGRADED` | a generic leg with a clean log, no vocabulary, no `end_marker` | UNGRADED |
| `generic_end_marker_pass` / `generic_end_marker_absent_fail` | the supported generic route: an `end_marker` the log satisfies is completion evidence; a promised marker the log lacks is a killed/truncated run | PASS / FAIL |
| `generic_lastresort_killed_fail`, `generic_lastresort_traceback_fail` | the last-resort grammar: an OOM `Killed` line or a Python traceback in an undeclared leg's log | FAIL |
| `generic_optout_exit0_pass` | the explicit opt-out is the only way exit 0 alone passes a generic leg | PASS |
| `generic_exit2` | rc 2, no log: FAIL (E1: nonzero and no log-based override) | FAIL |
| **end-marker anchoring and the opt-out without a status** | | |
| `generic_xtrace_echo_marker_fail` | the marker sits only inside a `set -x` trace line (`+ echo STAGE-COMPLETE`): a command echo, not completion evidence | FAIL |
| `generic_marker_midline_fail` | the `end_marker` is anchored at the line start like a sentinel; a marker quoted mid-line is not evidence | FAIL |
| `generic_xtrace_then_real_marker_pass` | the traced `echo` is skipped and the marker line it printed is the evidence | PASS |
| `optout_no_exit_status_UNGRADED` | `--grade-by-exit` with no exit status at all has nothing to judge by | UNGRADED |
| **the rc check** | | |
| `rc_nonzero_ignore_no_completion_fail` | rc 1 + `exit_policy=ignore` + a clean log WITHOUT completion evidence: no log-based override | FAIL |
| `rc_nonzero_ignore_with_marker_pass` | rc 1 + `exit_policy=ignore` + a clean log WITH its `end_marker`: the override the policy is for | PASS |
| `rc_nonzero_strict_with_marker_fail` | the default strict policy: rc 1 fails even a clean, complete log | FAIL |
| `rc_zero_error_log_fail` | rc 0 never passes a log with an error line | FAIL |
| **empty-transcript and byte-order-mark edges** | | |
| `python_whitespace_only_log_fail` | a whitespace-only transcript (a lone newline included) is as empty as a 0-byte one: L1 FAIL | FAIL |
| `python_bom_first_line_fail` | a UTF-8 byte-order mark on line 1 does not hide a line-anchored pattern (`Killed`) | FAIL |
| `clean_log_exit1_ignore` | rc 1 + ignore + a Stata log with its `end of do-file` footer: completion evidence | PASS |
| **per-engine vocabulary** | | |
| `julia_clean` / `julia_loaderror_fail` / `julia_methoderror_tail_fail` / `julia_prompt_echo_clean` | Julia: clean; `ERROR: LoadError` + `Stacktrace:`; a bare exception-class line + stack without the `ERROR:` header; `julia> ` prompt echoes never fire | PASS / FAIL / FAIL / PASS |
| `python_clean` / `python_traceback_fail` / `python_terminal_line_only_fail` / `python_error_word_midline_clean` | Python: clean; Traceback; a forwarded terminal `<Name>Error:` line alone; `standard error:` / `Error rate:` are program text | PASS / FAIL / FAIL / PASS |
| `r_clean` / `r_error_colon_fail` / `r_batch_echo_clean` / `r_error_rate_clean` | R: clean; `Error: object not found` + `Execution halted`; `> `-prefixed R CMD BATCH echoes never fire; a printed `Error rate: 0.05` is not an engine error (the R vocabulary has no unanchored `Error ... :` clause) | PASS / FAIL / PASS / PASS |
| `octave_clean` / `octave_undefined_fail` | Octave: warnings are not errors; `error: 'x' undefined` + `called from` | PASS / FAIL |
| `matlab_error_lines` / `matlab_legacy_qqq_fail` / `matlab_prompt_echo_clean` | MATLAB: `Error using` / `Error in`; the pre-R2012 `??? Undefined function` prefix; `>> ` prompt echoes never fire | FAIL / FAIL / PASS |
| `fortran_clean_stop0` / `fortran_forrtl_fail` / `fortran_stop_message_fail` | Fortran: `STOP 0` is normal termination; `forrtl: severe (24)`; `STOP <message>` is an abnormal stop | PASS / FAIL / FAIL |
| `c_segfault_fail` / `c_assert_fail` | C: `Segmentation fault (core dumped)`; `Assertion ... failed` + `Aborted` | FAIL / FAIL |
| **no executed statement (L6)** | | |
| `stata_no_executed_statement_fail` / `stata_comments_only_no_statement_fail` / `stata_blank_echo_before_opener_fail` | Stata: a grammar-clean log with its footer but zero echoed statements after the opener `. do FILE`; comment and blank echoes are not statements; a blank `.` echo ahead of the opener does not take its place | FAIL |
| `stata_error_before_first_statement_fail` | an error before the first statement stays an L2 FAIL, never L6 | FAIL |
| `L6_run_only_pass` | `. run FILE` is an executed statement wherever it stands (its parent do-file beside the log) | PASS |
| **launcher-failure lines, E2 and N1** | | |
| `launch_*` | the one line a shell, `env`, a coreutils launcher, the Windows shell, csh, CPython, Rscript, Julia or a Python wrapper writes when the leg's program cannot be started, under every engine family (twenty-one rows, among them launcher lines inside an otherwise complete Stata log, `launch_stata_shell_child_*`); three clean controls: a Windows shell built-in inside a Stata log, program output and an echoed `print(...)` carrying a launcher text (`launch_stata_windows_builtin_clean`, `launch_python_text_in_program_output_clean`, `launch_python_text_in_echoed_print_clean`) | FAIL / PASS (the three controls) |
| `E2_*` | one exit-status-less clean transcript per engine: no status + a clean grammar + no completion evidence is UNGRADED, never PASS (seven rows); a Stata footer or a satisfied `end_marker` is that evidence (`E2_stata_footer_no_status_pass`, `E2_python_marker_no_status_pass`, `E2_generic_marker_no_status_pass`) | UNGRADED / PASS |
| `N1_*` (the inner logs committed beside the driver transcripts as `<name>.inner.log`; a `<name>.stage_cwd.inner.log` is the stage cwd's copy, never the one read) | nested stages graded on BOTH the python driver transcript and the inner engine log, PASS only if both pass: the transcript route (a clean / an `r(601)` inner Stata log), a driver Traceback over a clean inner log, the python-only scope control (no inner log named: a plain python leg), the stage-plan route for a Stata and a MATLAB inner log, the declared `{CASE}`-relative rows and the refused row (a declared `inner_log` absent at the case folder: `N1 REFUSED`) | as each name ends (`_pass` / `_fail`) |
| `octave_x11_notice_clean` | Octave: the headless start-up notices (`octave: X11 DISPLAY ...`, `octave: disabling GUI features`) are not errors | PASS |
| `clean_exit0` / `clean_log_exit1_strict` / `missing_log` / `truncated_no_footer` / `short_estimate_exempt` / `r_execution_halted` | a clean Stata run; the strict exit policy on rc 1 (E1); a missing log (L1); a Stata log with no `end of do-file` line (killed or truncated); the short-estimate exemption from L4; R's `Error in ...` + `Execution halted` | PASS / FAIL / FAIL / FAIL / PASS / FAIL |

Besides the fixtures the selftest runs RULE checks (the Stata log lookup -- a leg's log is the
do-file's own name, `<stem>.log`, also for a name that holds periods, and no truncated or other
derived name is predicted: a dotted do-file with only a shorter-named log beside it is not found
and fails L1, and the do-file beside a log is `<log stem>.do` only; the candidate order -- with the
do-file's log and a leg name's log both present, a clean do-file log beside a newer, unrelated
leg-name log carrying `r(601);` is the one found, and `grade_stage` judges it PASS; mtime decides
only among same-named files in different candidate directories; a stale first candidate yields to
a fresh second one; a datetime `t0` reaches `find_engine_log` without raising; the verdict digest
-- `grader_sha256` on the
record and on the LEG-VERDICT line equals the sha256 of `log_grader.py` for one log per engine and
for the launcher, E2 and nested records, and names the bytes loaded at import, not a file replaced
on disk afterwards) and VOCAB checks (every engine resolves to
a grammar, every pattern is line-anchored and labelled, every last-resort probe fires under
`generic` and under a declared engine, and a list of benign program lines -- `standard error:`,
`Error rate:`, `STOP 0`, prompt-echoed error words, shell xtrace lines -- fires under no grammar;
the launcher-failure lines fire under every engine and under every grammar and inside a
complete Stata log, shell built-ins and file utilities do not, and program output merely carrying
a launcher text is clean; and the module docstring states where the file is loaded from as
this repository's runner rule, with no search order added to it).

## Known limitations (see the module docstring for the full mechanism)

The log check can be fooled in both directions by program-printed text that mimics Stata's own
grammar:

- **FALSE FAIL** -- a do-file that `type`s/`list`s a text file whose content contains a line
  starting `r(601);` would read FAIL though nothing failed, because `type`/`list` writes the
  file's bytes into the log as plain, non-echoed lines indistinguishable from a real anchored
  r() line. Mitigated for the `type`/`list` route (`R_VERBATIM_ECHO`); a route that does not go
  through `type`/`list` (e.g. `display` of `file read` content) remains open.
- **FALSE PASS** -- a do-file whose last real statement is `display "end of do-file"` right
  before Stata dies with no further output reads PASS, because the completion check
  tests whether the log's last non-blank line is that literal string. Not mitigated: nothing in
  a plain-text transcript distinguishes a printed occurrence from Stata's real footer.

The `KNOWNLIMIT_*` fixtures above pin the verdict of these two cases as it stands.
The selftest reports them distinctly (`KNOWNLIMIT-PINNED`, not plain `ok`), so a change that
flips one of them is visible.

The same holds for the other vocabularies: a program that prints a line shaped exactly like its
engine's error line (`ERROR: ` at the start of a Julia line, `Error: ` in R, `<Name>Error: ` in
Python) reads FAIL. The vocabulary is anchored at the line start and never matched inside a
line or on an echoed command line, which is the whole mitigation.

`--fixtures-dir` defaults to this directory (resolved next to `log_grader.py`, not the caller's
working directory), so from the repository root:

```
python3 tools/log_grader.py selftest
```

or, equivalently, from `tools/`:

```
python3 log_grader.py selftest
```

Expected: `selftest: PASS`, exit 0, under the plain `python3` (Python 3.9 or later, the
repository floor, enforced at import). This
directory is read-only for the run:
fresh `*.verdict.json` fixtures are regenerated in a `tempfile.mkdtemp()` workdir and
diffed against the committed copies here with the per-run fields (`launched_at`, `finished_at`,
the `grader` tool-version string and the `grader_sha256` digest, which the RULE checks pin instead)
excluded, so a passing selftest never leaves the tree dirty; the committed copies carry none of these
per-run fields.
Passing `--fixtures-dir DIR` compares against a different (or updated) fixtures directory
instead. After a deliberate grammar change, `selftest --update-fixtures` is the explicit,
deliberate action that rewrites the committed fixtures from the regenerated ones (without the per-run
fields) -- the resulting
diff of `*.verdict.json` files is the record of exactly which verdicts the change moved.
`python3 tools/log_grader.py grammar [--engine E]` prints the vocabulary table as compiled.

## License

MIT License. Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
Third-party components keep their own licenses (THIRD_PARTY.md).
