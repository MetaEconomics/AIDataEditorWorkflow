#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""stata_runner_contract.py — outer-runner failure contract for Stata batch runs.

A Stata launcher's process exit status is not used as proof of success: a
nonzero status is always a failure, a zero status is recorded but decides
nothing, and the verdict is re-derived from the log and the outputs. This
module is the contract a runner applies:

THE CONTRACT
============
A Stata batch invocation is judged SUCCESS only if ALL of the following hold:

  S1  the OS process exit status is 0 (a nonzero status is always FAILURE,
      but a zero status proves nothing);
  S2  the batch log file exists and is non-empty (the judge takes the log
      path explicitly and never guesses it);
  S3  the final Stata return code parsed from the log is 0, i.e. the last
      line-anchored `r(#);` error line in the log — if any — has code 0.
      Stata prints the return code of a command that fails as `r(<code>);`
      on its own line ([U] 8, Error messages and return codes);
  S4  no unhandled `r(#)` error line appears ANYWHERE in the log. Because
      `capture` suppresses the error message and the r() line entirely, any
      line-anchored `r(#);` with # > 0 that reaches the log is by definition
      unhandled — including mid-log ones after which a wrapper continued;
  S5  every expected output file passed via --require exists and is
      non-empty;
  S6  (optional, --require-end-marker) the log contains Stata's
      `end of do-file` marker, guarding against logs truncated by a killed
      process.

The judge emits a machine-readable JSON verdict and exits 0 iff SUCCESS, so
a pipeline may use ITS exit status — the whole point is that it re-derives
that status from the log, never from the Stata launcher.

Line-anchored pattern:  ^\\s*r\\((\\d+)\\);?\\s*$
This does not match r(...) occurrences inside command echoes or display
output mid-line; it matches exactly the error-code lines Stata itself emits.

USAGE
=====
  stata_runner_contract.py judge --log FILE --shell-status N
        [--require FILE ...] [--require-end-marker] [--json-out FILE]
  stata_runner_contract.py run -- <stata-binary> <args...>
        --log FILE [--require FILE ...] [--require-end-marker]
        (spawns the launcher, then judges; requires a Stata install)
  stata_runner_contract.py selftest [--fixtures-dir DIR] [--freeze]
        (DIR defaults to stata_runner_selftest/fixtures beside this script, from any
        working directory; writes synthetic log fixtures, judges each, asserts the expected
        verdicts — including a nonzero r(#) in the log beside shell status 0 — and compares each verdict
        with the frozen NAME.verdict.json beside the logs: a frozen verdict file is written
        only when it is absent, a mismatch fails the run and leaves the frozen file as it
        was, and --freeze alone rewrites a frozen file that differs)
"""

import argparse
import json
import os
import re
import subprocess
import sys

RCODE_RE = re.compile(r"^\s*r\((\d+)\);?\s*$")
END_MARKER = "end of do-file"


def parse_log(text):
    """Return (rcode_lines, final_rc, has_end_marker).

    rcode_lines: list of (1-based line number, int code) for every
    line-anchored r(#) line. final_rc: the code of the LAST such line, or 0
    if none exist.
    """
    rcode_lines = []
    for i, line in enumerate(text.splitlines(), 1):
        m = RCODE_RE.match(line)
        if m:
            rcode_lines.append((i, int(m.group(1))))
    final_rc = rcode_lines[-1][1] if rcode_lines else 0
    return rcode_lines, final_rc, (END_MARKER in text)


def judge(log_path, shell_status, require=(), require_end_marker=False):
    """Apply the contract; return a verdict dict."""
    reasons = []
    rcode_lines, final_rc, has_end = [], 0, False

    if shell_status != 0:
        reasons.append(f"S1: OS process exit status {shell_status} != 0")

    if not os.path.isfile(log_path) or os.path.getsize(log_path) == 0:
        reasons.append(f"S2: log missing or empty: {log_path}")
    else:
        with open(log_path, errors="replace") as f:
            text = f.read()
        rcode_lines, final_rc, has_end = parse_log(text)
        if final_rc != 0:
            reasons.append(f"S3: final Stata return code r({final_rc}) "
                           f"(log line {rcode_lines[-1][0]})")
        nonzero = [(ln, c) for ln, c in rcode_lines if c != 0]
        if nonzero:
            reasons.append(
                "S4: unhandled r(#) line(s) in log: "
                + ", ".join(f"r({c}) at line {ln}" for ln, c in nonzero))
        if require_end_marker and not has_end:
            reasons.append(f"S6: log lacks '{END_MARKER}' marker "
                           f"(possible truncation)")

    missing = [p for p in require
               if not os.path.isfile(p) or os.path.getsize(p) == 0]
    if missing:
        reasons.append(f"S5: expected output missing/empty: {missing}")

    return {
        "log": log_path,
        "shell_status": shell_status,
        "rcode_lines": [{"line": ln, "code": c} for ln, c in rcode_lines],
        "final_stata_rc": final_rc,
        "end_of_dofile_marker": has_end,
        "missing_outputs": missing,
        "verdict": "FAILURE" if reasons else "SUCCESS",
        "reasons": reasons,
    }


def cmd_judge(args):
    v = judge(args.log, args.shell_status, args.require,
              args.require_end_marker)
    out = json.dumps(v, indent=2)
    print(out)
    if args.json_out:
        with open(args.json_out, "w") as f:
            f.write(out + "\n")
    return 0 if v["verdict"] == "SUCCESS" else 1


def cmd_run(args):
    proc = subprocess.run(args.command)
    args.shell_status = proc.returncode
    return cmd_judge(args)


# ---------------------------------------------------------------------------
# Self-test fixtures. Synthetic, written in the documented batch-log grammar
# ([U] 8, Error messages and return codes: the `r(#);` line; the command
# echo; Stata's `end of do-file` marker), with invented commands, variables
# and file names.
# ---------------------------------------------------------------------------

FIX_SUCCESS = """\
synthetic batch log (runner-contract selftest fixture)

. do "check_case.do"
. use "deposit/main.dta", clear
. quietly regress y x1 x2, vce(cluster id)
. display _b[x1]
-.0316
. capture confirm file "deposit/optional.dta"
. file open fh using "anchors.json", write replace
. file close fh
.
end of do-file
"""

FIX_R111_SHELL0 = """\
. do "check_case.do"
. use "deposit/main.dta", clear
. summarize nosuchvar
variable nosuchvar not found
r(111);

end of do-file
r(111);
"""

FIX_R601_SHELL0 = """\
. do "check_case.do"
. use "deposit/main.dta", clear
. use "missing_input.dta", clear
file missing_input.dta not found
r(601);

end of do-file
r(601);
"""

FIX_MIDLOG_R_CONTINUES = """\
. do "check_case.do"
. use "deposit/main.dta", clear
. regress y nosuchvar
variable nosuchvar not found
r(111);

. local next_step 2
. display "wrapper continued past an unhandled error"
wrapper continued past an unhandled error
.
end of do-file
"""

FIX_TRUNCATED = """\
. do "check_case.do"
. use "deposit/main.dta", clear
. graph combine g1 g2, saving(fig1)
"""

CASES = [
    # (name, fixture_text_or_None, shell_status, require_missing,
    #  require_end_marker, expected_verdict, note)
    ("success_shell0", FIX_SUCCESS, 0, False, True, "SUCCESS",
     "clean run; only case that may pass"),
    ("success_log_shell_nonzero", FIX_SUCCESS, 1, False, True, "FAILURE",
     "S1: nonzero shell status always fails even with a clean log"),
    ("r111_shell0", FIX_R111_SHELL0, 0, False, False, "FAILURE",
     "S3/S4: r(111) in the log with shell status 0, judged FAILURE from the log"),
    ("r601_shell0", FIX_R601_SHELL0, 0, False, False, "FAILURE",
     "S3: `use` of a missing file ends the log r(601); shell 0"),
    ("midlog_r_continues", FIX_MIDLOG_R_CONTINUES, 0, False, False,
     "FAILURE", "S4: unhandled mid-log r(111), wrapper continued to a "
     "normal end marker"),
    ("missing_log", None, 0, False, False, "FAILURE",
     "S2: an absent log is failure, not success"),
    ("missing_required_output", FIX_SUCCESS, 0, True, False, "FAILURE",
     "S5: clean log but expected output file absent"),
    ("truncated_log_endmarker", FIX_TRUNCATED, 0, False, True, "FAILURE",
     "S6: truncated log (killed at graph boundary), no end-of-do-file"),
]


FIXTURES_PLACEHOLDER = "<fixtures>"


def _portable(obj, fdir):
    """Replace the absolute fixtures directory with a stable placeholder.

    Frozen verdict fixtures are committed, so they must not carry the machine
    path they happened to be generated on. Every path they hold points inside
    the fixtures directory, so substituting that prefix (and writing the
    separator as "/" on every platform) makes the fixtures byte-identical
    wherever the selftest is run from.
    """
    if isinstance(obj, str):
        s = obj.replace(fdir + os.sep, FIXTURES_PLACEHOLDER + "/")
        s = s.replace(fdir, FIXTURES_PLACEHOLDER)
        if os.sep != "/" and FIXTURES_PLACEHOLDER in s:
            s = s.replace(os.sep, "/")
        return s
    if isinstance(obj, list):
        return [_portable(x, fdir) for x in obj]
    if isinstance(obj, dict):
        return {k: _portable(v, fdir) for k, v in obj.items()}
    return obj


def cmd_selftest(args):
    fdir = os.path.abspath(args.fixtures_dir)
    os.makedirs(fdir, exist_ok=True)
    failures = 0
    print(f"stata_runner_contract selftest — fixtures under {fdir}")
    print(f"{'case':34s} {'shell':>5s} {'expected':9s} {'got':9s} result")
    for name, text, shell, req_missing, req_end, expected, note in CASES:
        log_path = os.path.join(fdir, f"{name}.log")
        if text is None:
            if os.path.exists(log_path):
                os.remove(log_path)
        else:
            with open(log_path, "w", newline="\n") as f:    # LF on every platform: the logs are byte-pinned
                f.write(text)
        require = ([os.path.join(fdir, f"{name}_absent_output.json")]
                   if req_missing else [])
        v = judge(log_path, shell, require, req_end)
        ok = v["verdict"] == expected
        failures += (not ok)
        print(f"{name:34s} {shell:5d} {expected:9s} {v['verdict']:9s} "
              f"{'ok' if ok else 'ASSERTION FAILED'}   # {note}")
        for r in v["reasons"]:
            print(f"    reason: {r}")
        vpath = os.path.join(fdir, f"{name}.verdict.json")
        payload = json.dumps(_portable(v, fdir), indent=2) + "\n"
        # Frozen verdict files are reference data: written only when absent,
        # never rewritten by a run that disagrees with them (that run fails
        # and the file stays as it was); --freeze is the one explicit way to
        # replace a frozen file that differs.
        if os.path.exists(vpath):
            with open(vpath, newline="") as f:
                frozen = f.read()
            if frozen != payload:
                if args.freeze:
                    with open(vpath, "w", newline="\n") as f:
                        f.write(payload)
                    print(f"    refrozen: {name}.verdict.json rewritten "
                          f"from this run (--freeze)")
                else:
                    failures += 1
                    print(f"    ASSERTION FAILED: frozen verdict fixture "
                          f"{name}.verdict.json does not match this run "
                          f"(left unchanged; rerun with --freeze to replace it)")
        else:
            with open(vpath, "w", newline="\n") as f:
                f.write(payload)
    print(f"selftest: {len(CASES) - failures}/{len(CASES)} assertions passed")
    if failures:
        print("selftest: FAIL")
        return 1
    print("selftest: PASS")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    j = sub.add_parser("judge", help="judge an existing log + shell status")
    j.add_argument("--log", required=True)
    j.add_argument("--shell-status", type=int, required=True)
    j.add_argument("--require", nargs="*", default=[])
    j.add_argument("--require-end-marker", action="store_true")
    j.add_argument("--json-out", default=None)

    r = sub.add_parser("run", help="spawn a Stata launcher, then judge")
    r.add_argument("--log", required=True)
    r.add_argument("--require", nargs="*", default=[])
    r.add_argument("--require-end-marker", action="store_true")
    r.add_argument("--json-out", default=None)
    r.add_argument("command", nargs=argparse.REMAINDER,
                   help="launcher argv after --")

    s = sub.add_parser("selftest", help="run synthetic-fixture self-test")
    s.add_argument("--fixtures-dir",
                   default=os.path.join(os.path.dirname(os.path.realpath(__file__)),
                                        "stata_runner_selftest", "fixtures"),
                   help="default: stata_runner_selftest/fixtures beside this script")
    s.add_argument("--freeze", action="store_true",
                   help="rewrite a frozen NAME.verdict.json that differs from this "
                        "run (without it a mismatch fails and nothing is written)")

    args = ap.parse_args()
    if args.cmd == "judge":
        sys.exit(cmd_judge(args))
    if args.cmd == "run":
        if args.command and args.command[0] == "--":
            args.command = args.command[1:]
        if not args.command:
            sys.exit("ERROR: run mode needs a launcher command after --")
        sys.exit(cmd_run(args))
    sys.exit(cmd_selftest(args))


if __name__ == "__main__":
    main()
