#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""verify_receipts_template.py — annotated scaffold for a case folder's
`port/verify_receipts.py` receipt-verification script.

This is the receipt-verification pattern WORKFLOW.md section 5 specifies (the
negative control lives inside `port/`, behind `--negative` on `port/run_all.py`
directly or in a `port/verify_receipts.py` that `run_all.py` invokes; the pins,
measured references and tolerances are data files inside `port/`; both modes'
transcripts land in `logs/`). A case folder's `port/verify_receipts.py` is a
copy of this file with every FILL-IN block filled in and the CONTRACT section
kept as it stands: the modes, the exit codes, the line grammar and the
negative control are the interface anyone who re-runs the audit depends on.

CONTRACT:

  Usage:
      python3 port/verify_receipts.py <deposit_root> [--negative | --verify] [--emit-refs]

  <deposit_root> = the folder holding the staged replication deposit (the case
  folder's `archive/`, WORKFLOW.md phase 0; `port/run_all.py` passes it). The
  script must:
    - modify NOTHING on disk; need write access nowhere;
    - pin its engine (python3 + numpy/scipy or stated equivalent), and
      force single-threaded BLAS before numpy import (reproducibility);
    - sha256-pin every deposit file it reads (SHA256 dict below) and FAIL
      the corresponding checks if the deposit does not match;
    - name BOTH sides of every anchor: the ARCHIVE side (what the shipped
      artifact says) and the FRESH side (what the independent
      re-computation says);
    - print exactly one line per check:
          RECEIPT-VERIFY <check_name> PASS|FAIL[ <detail>]
    - carry a justified numeric tolerance on every floating-point
      comparison (derived from the arithmetic; measured headroom quoted in
      the docstring) and claim bit-equality ONLY for discrete semantics
      (integer streams, counts, flags, rendered strings);
    - carry reference values transcribed from a prior MEASURED run, and no
      expected value that was not measured (run first, transcribe after).

  Modes and exit codes:
      (default)    run all checks;                 exit 0 iff all PASS, else 1
      --negative   mutate the inputs IN MEMORY (never on disk) and rerun the
                   same checks. The mutation has to trip every designated
                   must-trip check and at least the declared minimum
                   number of checks.
                                                   exit 1  control TRIPPED (good)
                                                   exit 3  DEFECT: control did
                                                           not trip (the
                                                           positive result is
                                                           inadmissible)
      --verify     the positive mode and then the --negative control in
                   ONE invocation (one process: the archive side is read
                   once, the fresh side computed plain and mutated); both
                   modes' check lines are printed under a `==== verify:`
                   heading each, then one verdict line per mode and the
                   combined one:
                       VERIFY-POSITIVE PASS|FAIL|NOT-STAGED exit=<n>
                       VERIFY-NEGATIVE TRIPPED|DEFECT|NOT-STAGED exit=<n>
                       VERIFY-COMBINED PASS|FAIL positive=<word> negative=<word> exit=<n>
                                                   exit 0  checks PASS and the
                                                           control TRIPPED
                                                   exit 1  the positive mode
                                                           failed
                                                   exit 3  the control did not
                                                           trip (DEFECT)
                                                   exit 2  inputs not staged /
                                                           usage (--verify with
                                                           --negative or
                                                           --emit-refs)
                   `port/run_all.py --verify` reads the same three lines off
                   the two single-mode exit statuses (0 / 1 / 2 / 3 above).
      --emit-refs  print every measured quantity as JSON, no PASS/FAIL
                   (the measurement pass REFS is transcribed from);
                                                   exit 0

  A verification that ships without a working --negative control is not
  evidence: if the checks cannot fail on corrupted input, a PASS proves
  nothing. --negative runs right after the positive run, in the same
  environment, and both transcripts are kept -- or --verify runs both and
  says so on one combined line. A control that declares no must-trip
  check (an empty NEGATIVE_MUST_TRIP, a minimum below 1) cannot trip as
  designed: DEFECT.

The scaffold below is RUNNABLE end to end with a built-in toy case
(--selftest replaces <deposit_root>), so the contract mechanics can be
demonstrated without any deposit. It needs python3 with numpy, in the `dev` extra
of the repository's root package (`pip install -e ".[dev]"` at the repository root
installs it); nothing else is read or fetched:

    python3 verify_receipts_template.py --selftest             # exit 0
    python3 verify_receipts_template.py --selftest --negative  # exit 1 (trips)
    python3 verify_receipts_template.py --selftest --verify    # exit 0 (both, one command)

Reference record. The check line is `RECEIPT-VERIFY <name> PASS|FAIL`;
`port/run_all.py --verify` (the runner's own `--verify` mode: `verify_scaffold.py gen`
emits it, or it is written into the runner by hand, WORKFLOW.md phase 5) prints the same three
lines off the two single-mode exit statuses and leaves both transcripts in
`logs/` as the single modes write them. tests/test_verify_scaffold_rules.py
v1 / v2 cover `--verify`, v4 the `gen` usage block and hook. Needs python3 with numpy (in the
`dev` extra of the repository's root package).
"""

# --- single-threaded BLAS BEFORE numpy import (part of every case script) ---
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
           "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import sys
import json
import hashlib

import numpy as np

# ---------------------------------------------------------------------------
# 1. PINS — sha256 of every deposit file this script reads.
#    FILL-IN (real case): the actual deposit members and their hashes, verified
#    in load_archive_side(); a mismatch FAILs the dependent checks.
# ---------------------------------------------------------------------------
SHA256 = {
    # "data/analysis.dta": "…64 hex chars…",
}

# ---------------------------------------------------------------------------
# 2. REFERENCE VALUES — measured, then transcribed. Every number here comes
#    from a logged run, whose path a comment beside it cites.
#    FILL-IN (real case): archive-side anchors (shipped outputs / exhibit cells
#    rounded per the print contract) and fresh-side measured values.
# ---------------------------------------------------------------------------
TOY_DATA = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0])  # stand-in "deposit"
REFS = {
    # toy anchors; in a real case these carry exhibit/cell coordinates and
    # provenance class (archived-original / documented-standard / port-predicted)
    "toy_mean": 4.5,          # measured: this file's --selftest --emit-refs (a real case cites the log's path)
    "toy_n_even": 4,          # discrete semantics -> exact equality claimed
}
TOLERANCES = {
    # justified per comparison; the docstring quotes the measured headroom
    "toy_mean": 1e-12,        # pure f64 summation of 8 exact values
}

# Negative-control declaration: which checks MUST trip, and the minimum
# number of tripped checks for the control to count as demonstrated.
NEGATIVE_MUST_TRIP = {"toy_mean"}
NEGATIVE_MIN_TRIPPED = 1


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_archive_side(deposit_root, selftest=False):
    """ARCHIVE side: reads (read-only) the shipped artifacts this audit
    anchors on, verifying SHA256 pins first.

    FILL-IN (real case): parses shipped logs/.mat/.dta/rendered tables and
    returns a dict of archive-side anchor values; raises with a clear message
    when the deposit is not the pinned vintage.
    """
    if selftest:
        return {"data": TOY_DATA.copy()}
    root = os.path.abspath(deposit_root)
    for rel, want in SHA256.items():
        p = os.path.join(root, rel)
        got = sha256_file(p)
        if got != want:
            raise SystemExit(f"deposit pin mismatch: {rel} sha256 {got} != {want}")
    raise SystemExit("FILL-IN: implement load_archive_side() for the real case")


def fresh_side(archive, mutate=False):
    """FRESH side: recompute the anchored quantities independently.

    --negative mutates IN MEMORY only. The mutation is one a correct pipeline
    must notice (a shifted headline sample, a perturbed decisive column), not
    one the checks happen to ignore.
    """
    data = archive["data"]
    if mutate:
        data = data + 0.5  # FILL-IN (real case): the designated in-sample mutation
    return {
        "toy_mean": float(np.mean(data)),
        "toy_n_even": int(np.sum(data.astype(np.int64) % 2 == 0)),
    }


def run_checks(vals):
    """Compare fresh-side values against REFS under the tolerance table.
    Returns {check_name: bool}."""
    results = {}
    # float comparison: justified tolerance, never silent bit-equality
    results["toy_mean"] = abs(vals["toy_mean"] - REFS["toy_mean"]) <= TOLERANCES["toy_mean"]
    # discrete semantics: exact equality IS the claim
    results["toy_n_even"] = (vals["toy_n_even"] == REFS["toy_n_even"])
    return results


def positive_verdict(results):
    """(exit_code, word) of the positive mode: 0 / PASS iff every check passed, else 1 / FAIL."""
    ok = all(results.values())
    return (0 if ok else 1), ("PASS" if ok else "FAIL")


def adjudicate_negative(results):
    """(exit_code, word, line) of a --negative run: 1 / TRIPPED when every NEGATIVE_MUST_TRIP
    check failed and at least NEGATIVE_MIN_TRIPPED checks did; 3 / DEFECT otherwise. A control
    that declares no must-trip check, or a minimum below 1, cannot trip as designed: DEFECT."""
    tripped = {n for n, ok in results.items() if not ok}
    if not NEGATIVE_MUST_TRIP or NEGATIVE_MIN_TRIPPED < 1:
        return 3, "DEFECT", ("NEGATIVE-CONTROL DEFECT: nothing declared to trip (NEGATIVE_MUST_TRIP=%s "
                             "NEGATIVE_MIN_TRIPPED=%s); tripped=%s" % (sorted(NEGATIVE_MUST_TRIP), NEGATIVE_MIN_TRIPPED, sorted(tripped)))
    must_missing = set(NEGATIVE_MUST_TRIP) - tripped
    if must_missing or len(tripped) < NEGATIVE_MIN_TRIPPED:
        return 3, "DEFECT", (f"NEGATIVE-CONTROL DEFECT: tripped={sorted(tripped)} "
                             f"required={sorted(NEGATIVE_MUST_TRIP)} min={NEGATIVE_MIN_TRIPPED}")
    return 1, "TRIPPED", f"NEGATIVE-CONTROL TRIPPED as designed: {sorted(tripped)}"


def combined_verdict(pos_exit, neg_exit):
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


def _print_checks(results):
    for name in sorted(results):
        print(f"RECEIPT-VERIFY {name} {'PASS' if results[name] else 'FAIL'}")


def run_verify(archive):
    """--verify: the positive mode, then the --negative control, in this one process; both modes'
    check lines, one verdict line per mode, the combined line; returns the combined exit code."""
    print("==== verify: positive mode ====")
    pos_results = run_checks(fresh_side(archive, mutate=False))
    _print_checks(pos_results)
    pos_exit, _pos_word = positive_verdict(pos_results)
    print("==== verify: negative control (--negative, the mutation in memory) ====")
    neg_results = run_checks(fresh_side(archive, mutate=True))
    _print_checks(neg_results)
    neg_exit, _neg_word, neg_line = adjudicate_negative(neg_results)
    print(neg_line)
    print("==== verify: verdicts ====")
    code, lines = combined_verdict(pos_exit, neg_exit)
    for line in lines:
        print(line)
    return code


def main(argv):
    args = [a for a in argv[1:]]
    verify = "--verify" in args
    negative = "--negative" in args
    emit_refs = "--emit-refs" in args
    selftest = "--selftest" in args
    pos = [a for a in args if not a.startswith("--")]
    if not (selftest or pos) or (verify and (negative or emit_refs)):
        print(__doc__)
        return 2
    deposit_root = pos[0] if pos else None

    archive = load_archive_side(deposit_root, selftest=selftest)
    if verify:
        return run_verify(archive)
    vals = fresh_side(archive, mutate=negative)

    if emit_refs:
        print(json.dumps(vals, indent=1, sort_keys=True))
        return 0

    results = run_checks(vals)
    _print_checks(results)

    if not negative:
        return positive_verdict(results)[0]

    # --negative adjudication
    code, _word, line = adjudicate_negative(results)
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
