#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""pytest entry for tools/repairs.py -- synthetic fixtures only, built in a temp dir.

    python3 -m pytest tools/repairs_selftest -q
    python3 tools/repairs.py selftest          (the same assertions, no pytest needed)

Every fixture here is synthetic: no deposit, paper, or case is named.
"""
import json
import os
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import repairs  # noqa: E402


@pytest.fixture
def tree(tmp_path):
    arch = tmp_path / "archive" / "code"
    arch.mkdir(parents=True)
    prog = arch / "prog.m"
    prog.write_bytes(("% synthetic program\n"
                      "addpath('author-folder\\lib')\n"
                      "load('results\\state_a.mat')\n"
                      "parfor i = 1:10\n"
                      "  x(i) = i;\n"
                      "end\n"
                      "load('results\\state_b.mat')\n").encode())
    return tmp_path, str(prog)


def test_literal_backslash_counts_and_records(tree):
    root, prog = tree
    out = str(root / "run" / "prog.m")
    log = repairs.RepairLog(str(root / "logs" / "repairs.json"))
    rec = repairs.apply_repair(prog, "results\\", "", expect_max=2, literal=True, out=out,
                               repair_id="R1", log=log, record_file="code/prog.m")
    assert rec["matches"] == 2 and rec["written"]
    assert rec["at"] == ["code/prog.m:3", "code/prog.m:7"]
    assert rec["lines"][0]["before"] == "load('results\\state_a.mat')"
    assert rec["lines"][0]["after"] == "load('state_a.mat')"
    assert rec["sha256_before"] == repairs.sha256_file(prog)
    assert rec["sha256_after"] == repairs.sha256_file(out) != rec["sha256_before"]
    p = log.write()
    doc = json.load(open(p, encoding="utf-8"))
    assert doc["format"] == "repairs-record" and len(doc["repairs"]) == 1


def test_zero_match_trap_raises_and_writes_nothing(tree):
    root, prog = tree
    out = str(root / "run" / "prog.m")
    with pytest.raises(repairs.RepairNoMatch):
        repairs.apply_repair(prog, r"results\\\\", "", out=out)      # doubled backslashes
    assert not os.path.exists(out)


def test_over_match_raises(tree):
    root, prog = tree
    with pytest.raises(repairs.RepairOverMatch) as ei:
        repairs.apply_repair(prog, "results\\", "", expect_max=1, literal=True,
                             out=str(root / "run" / "p.m"))
    assert "lines 3,7" in str(ei.value)


def test_idempotent_rerun_and_strict_rerun(tree):
    root, prog = tree
    out = str(root / "run" / "prog.m")
    repairs.apply_repair(prog, r"^parfor\b", "for", flags="M", expect_max=1, out=out)
    # an in-place re-run on the run copy needs the explicit opt-in (R4)
    with pytest.raises(repairs.RepairInPlace):
        repairs.apply_repair(out, r"^parfor\b", "for", flags="M", idempotent=True)
    rec = repairs.apply_repair(out, r"^parfor\b", "for", flags="M", idempotent=True,
                               in_place_ok=True)
    assert rec["state"] == "already-applied" and rec["matches"] == 0 and not rec["written"]
    with pytest.raises(repairs.RepairNoMatch):
        repairs.apply_repair(out, r"^parfor\b", "for", flags="M", in_place_ok=True)


def test_in_place_under_archive_refused(tree):
    root, prog = tree
    before = repairs.sha256_file(prog)
    with pytest.raises(repairs.RepairInPlace):
        repairs.apply_repair(prog, "parfor", "for", literal=True)
    assert repairs.sha256_file(prog) == before
    rec = repairs.apply_repair(prog, "parfor", "for", literal=True, in_place_ok=True,
                               dry_run=True)
    assert rec["in_place"] and rec["matches"] == 1 and repairs.sha256_file(prog) == before


def test_crlf_and_non_utf8_preserved(tree):
    root, prog = tree
    crlf = root / "archive" / "code" / "crlf.do"
    crlf.write_bytes(b"cd \"C:\\old\\path\"\r\nuse data.dta\r\n\xff\r\n")
    out = root / "run" / "crlf.do"
    repairs.apply_repair(str(crlf), r'^cd "[^"]*"', 'cd "."', flags="M", expect_max=1,
                         out=str(out))
    assert out.read_bytes() == b"cd \".\"\r\nuse data.dta\r\n\xff\r\n"


def test_check_replay_and_drift(tree):
    root, prog = tree
    decl = [repairs._norm_decl({"id": "R1", "file": "code/prog.m", "literal": True,
                                "pattern": "results\\", "replacement": "", "expect_max": 2,
                                "sha256_before": repairs.sha256_file(prog)}, 0)]
    ok, rows = repairs.check_all(decl, str(root / "archive"))
    assert ok and rows[0]["matches"] == 2
    with open(prog, "ab") as fh:
        fh.write(b"% drift\n")
    ok, rows = repairs.check_all(decl, str(root / "archive"))
    assert not ok and "drift" in rows[0]["why"]
    bad = repairs._norm_decl({"id": "B", "file": "code/prog.m", "pattern": r"results\\\\",
                              "replacement": ""}, 0)
    ok, rows = repairs.check_all([bad], str(root / "archive"))
    assert not ok and rows[0]["matches"] == 0


def test_cli_apply_then_check(tree):
    root, prog = tree
    man = root / "decl.json"
    man.write_text(json.dumps({"repairs": [
        {"id": "R1", "file": "code/prog.m", "literal": True, "pattern": "results\\",
         "replacement": "", "expect_max": 2},
        {"id": "R3", "file": "code/prog.m", "pattern": "^parfor\\b", "replacement": "for",
         "flags": "M", "expect_max": 1}]}))
    me = os.path.join(os.path.dirname(HERE), "repairs.py")
    rec = root / "logs" / "r.json"
    r = subprocess.run([sys.executable, me, "apply", "--manifest", str(man), "--root",
                        str(root / "archive"), "--out-dir", str(root / "run"), "--record",
                        str(rec)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    got = (root / "run" / "code" / "prog.m").read_text()
    assert "parfor" not in got and "results\\" not in got
    r = subprocess.run([sys.executable, me, "--check", "--manifest", str(rec), "--root",
                        str(root / "archive")], capture_output=True, text=True)
    assert r.returncode == 0 and "REPAIRS CHECK: OK (2 declared, chained replay)" in r.stdout
    man.write_text(json.dumps({"repairs": [{"id": "X", "file": "code/prog.m",
                                            "pattern": "results\\\\\\\\", "replacement": ""}]}))
    r = subprocess.run([sys.executable, me, "check", "--manifest", str(man), "--root",
                        str(root / "archive")], capture_output=True, text=True)
    assert r.returncode == 1 and "REPAIRS CHECK: FAIL" in r.stdout
    r = subprocess.run([sys.executable, me, "apply", "--manifest", str(man), "--root",
                        str(root / "archive"), "--out-dir", str(root / "run")],
                       capture_output=True, text=True)
    assert r.returncode == 2


@pytest.mark.parametrize("kw", [
    dict(pattern="", replacement="X"),                       # empty pattern
    dict(pattern="", replacement="X", literal=True),
    dict(pattern=r"\\?", replacement=""),                    # zero-width matches everywhere
    dict(pattern="[", replacement=""),                       # invalid regex
    dict(pattern="parfor", replacement="for", flags="m"),    # bad flag letter
    dict(pattern="parfor", replacement="for", expect_min=-1),
    dict(pattern="parfor", replacement="for", expect_min=2, expect_max=1),
    dict(pattern="parfor", replacement="for", expect_max="one"),
])
def test_declaration_rejected_before_any_write(tree, kw):
    root, prog = tree
    out = str(root / "run" / "d.m")
    with pytest.raises(repairs.RepairDeclaration) as ei:
        repairs.apply_repair(prog, kw.pop("pattern"), kw.pop("replacement"), out=out, **kw)
    assert isinstance(ei.value, repairs.RepairError) and isinstance(ei.value, ValueError)
    assert not os.path.exists(out)


def test_manifest_file_must_stay_under_root(tree):
    root, prog = tree
    for f in (prog, "../outside.m", "code/../../x.m"):
        with pytest.raises(repairs.RepairDeclaration):
            repairs._norm_decl({"file": f, "pattern": "x", "replacement": ""}, 0)
    assert repairs._norm_decl({"file": "code/prog.m", "pattern": "x", "replacement": "",
                               "expect_max": "2"}, 0)["expect_max"] == 2


def test_archive_guard_covers_out_symlink_and_outdir_eq_root(tree):
    root, prog = tree
    before = repairs.sha256_file(prog)
    arch = root / "archive" / "code"
    for o in (str(arch / "copy.m"), str(arch / "." / "prog.m")):
        with pytest.raises(repairs.RepairInPlace):
            repairs.apply_repair(prog, "parfor", "for", literal=True, out=o)
    link = root / "link.m"
    os.symlink(prog, str(link))
    with pytest.raises(repairs.RepairInPlace):
        repairs.apply_repair(str(link), "parfor", "for", literal=True)
    man = root / "m.json"
    man.write_text(json.dumps({"repairs": [{"id": "A", "file": "code/prog.m", "pattern": "parfor",
                                            "replacement": "for", "literal": True}]}))
    me = os.path.join(os.path.dirname(HERE), "repairs.py")
    r = subprocess.run([sys.executable, me, "apply", "--manifest", str(man), "--root",
                        str(root / "archive"), "--out-dir", str(root / "archive")],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "Traceback" not in r.stderr
    assert repairs.sha256_file(prog) == before


def test_cli_declaration_defects_exit_2_without_traceback(tree):
    root, prog = tree
    me = os.path.join(os.path.dirname(HERE), "repairs.py")
    man = root / "m.json"
    for decl in ({"file": "code/prog.m", "pattern": "[", "replacement": ""},
                 {"file": "../outside.m", "pattern": "x", "replacement": ""},
                 {"file": "code/prog.m", "pattern": "x", "replacement": "", "expect_min": -1}):
        man.write_text(json.dumps({"repairs": [decl]}))
        for cmd in ("apply", "check"):
            extra = ["--out-dir", str(root / "run")] if cmd == "apply" else []
            r = subprocess.run([sys.executable, me, cmd, "--manifest", str(man), "--root",
                                str(root / "archive")] + extra, capture_output=True, text=True)
            assert r.returncode == 2, (cmd, decl, r.stdout, r.stderr)
            assert "Traceback" not in r.stderr and "REPAIR FAIL" in r.stderr


@pytest.fixture
def deposit(tmp_path):
    """A deposit root NOT named archive (R4: the guard is derived from the root, not from a directory name)."""
    dep = tmp_path / "deposit_original" / "code"
    dep.mkdir(parents=True)
    prog = dep / "prog.m"
    prog.write_bytes(b"% synthetic\nparfor i = 1:3\nend\n")
    man = tmp_path / "m.json"
    man.write_text(json.dumps({"repairs": [{"id": "A", "file": "code/prog.m", "pattern": "parfor",
                                            "replacement": "for", "literal": True}]}))
    return tmp_path, str(tmp_path / "deposit_original"), str(prog), str(man)


def _cli(*args):
    me = os.path.join(os.path.dirname(HERE), "repairs.py")
    return subprocess.run([sys.executable, me] + list(args), capture_output=True, text=True)


def test_root_not_named_archive_cli_apply_needs_out_dir(deposit):
    tmp, droot, prog, man = deposit
    before = repairs.sha256_file(prog)
    r = _cli("apply", "--manifest", man, "--root", droot)
    assert r.returncode == 2 and "REPAIR FAIL" in r.stderr and "--out-dir" in r.stderr
    assert "Traceback" not in r.stderr and repairs.sha256_file(prog) == before
    r = _cli("apply", "--manifest", man, "--root", droot, "--dry-run")
    assert r.returncode == 2 and repairs.sha256_file(prog) == before


@pytest.mark.parametrize("od", ["run", ".", "link"])
def test_root_not_named_archive_out_dir_inside_root_refused(deposit, od):
    tmp, droot, prog, man = deposit
    before = repairs.sha256_file(prog)
    if od == "link":
        out_dir = str(tmp / "rootlink")
        os.symlink(droot, out_dir)
    else:
        out_dir = os.path.join(droot, od)
    r = _cli("apply", "--manifest", man, "--root", droot, "--out-dir", out_dir)
    assert r.returncode == 2 and "Traceback" not in r.stderr, r.stdout + r.stderr
    assert repairs.sha256_file(prog) == before
    assert not os.path.exists(os.path.join(droot, "run", "code", "prog.m"))
    r = _cli("apply", "--manifest", man, "--root", droot, "--out-dir", str(tmp / "scratch"))
    assert r.returncode == 0 and repairs.sha256_file(prog) == before
    assert (tmp / "scratch" / "code" / "prog.m").read_text() == "% synthetic\nfor i = 1:3\nend\n"


def test_root_not_named_archive_library_guard(deposit):
    tmp, droot, prog, man = deposit
    before = repairs.sha256_file(prog)
    with pytest.raises(repairs.RepairInPlace):
        repairs.apply_repair(prog, "parfor", "for", literal=True)          # in place, no root
    with pytest.raises(repairs.RepairInPlace):
        repairs.apply_repair(prog, "parfor", "for", literal=True, dry_run=True)
    with pytest.raises(repairs.RepairInPlace):
        repairs.apply_repair(prog, "parfor", "for", literal=True,
                             out=os.path.join(droot, "copy.m"), root=droot)
    assert not os.path.exists(os.path.join(droot, "copy.m"))
    assert repairs.sha256_file(prog) == before
    rec = repairs.apply_repair(prog, "parfor", "for", literal=True, out=str(tmp / "run" / "p.m"),
                               root=droot)
    assert rec["written"] and not rec["in_place"] and not rec["in_place_ok"]
    assert repairs.sha256_file(prog) == before


def test_in_place_ok_is_explicit_and_recorded(deposit):
    tmp, droot, prog, man = deposit
    before = repairs.sha256_file(prog)
    rec_path = tmp / "logs" / "ip.json"
    r = _cli("apply", "--manifest", man, "--root", droot, "--in-place-ok", "--record", str(rec_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert repairs.sha256_file(prog) != before
    rec = json.load(open(rec_path, encoding="utf-8"))["repairs"][0]
    assert rec["in_place"] and rec["in_place_ok"] and rec["written"]


def test_expect_min_zero_is_rejected(tree):
    """R5: expect_min=0 is the silent no-op class -- rejected as a declaration."""
    root, prog = tree
    out = str(root / "run" / "min0.m")
    with pytest.raises(repairs.RepairDeclaration) as ei:
        repairs.apply_repair(prog, "nothing-here", "x", expect_min=0, literal=True, out=out)
    assert "expect_min must be >= 1" in str(ei.value) and not os.path.exists(out)
    with pytest.raises(repairs.RepairDeclaration):
        repairs.subn_guarded("abc", "zzz", "", expect_min=0, expect_max=0)   # absence assertion
    with pytest.raises(repairs.RepairDeclaration):
        repairs._norm_decl({"file": "code/prog.m", "pattern": "x", "replacement": "",
                            "expect_min": 0}, 0)
    man = root / "m.json"
    man.write_text(json.dumps({"repairs": [{"id": "Z", "file": "code/prog.m",
                                            "pattern": "nothing-here", "replacement": "x",
                                            "literal": True, "expect_min": 0}]}))
    for cmd, extra in (("apply", ["--out-dir", str(root / "run")]), ("check", [])):
        r = _cli(cmd, "--manifest", str(man), "--root", str(root / "archive"), *extra)
        assert r.returncode == 2 and "REPAIR FAIL" in r.stderr and "Traceback" not in r.stderr


def test_two_hits_on_one_line_record_distinct_hits(tree):
    """R2 per-hit record: the after-line shows THIS hit alone, with col/match/replaced."""
    root, prog = tree
    two = root / "archive" / "code" / "two.m"
    two.write_bytes(b"% two on a line\nload('results\\a.mat'); load('results\\b.mat')\n"
                    b"x = 1;\ny = 2;\n")
    rec = repairs.apply_repair(str(two), "results\\", "", literal=True, expect_max=2,
                               out=str(root / "run" / "two.m"))
    h = rec["lines"]
    assert [x["line"] for x in h] == [2, 2] and [x["col"] for x in h] == [7, 30]
    assert h[0]["after"] == "load('a.mat'); load('results\\b.mat')"
    assert h[1]["after"] == "load('results\\a.mat'); load('b.mat')"
    assert all(x["match"] == "results\\" and x["replaced"] == "" for x in h)
    assert b"load('a.mat'); load('b.mat')" in (root / "run" / "two.m").read_bytes()
    rec = repairs.apply_repair(str(two), r"x = (\d);\ny = (\d);", r"z = [\1 \2];", flags="S",
                               expect_max=1, out=str(root / "run" / "two2.m"))
    h = rec["lines"][0]
    assert h["line"] == 3 and h["before"] == "x = 1;\ny = 2;" and h["after"] == "z = [1 2];"
    assert h["match"] == "x = 1;\ny = 2;" and h["replaced"] == "z = [1 2];"
    rec = repairs.apply_repair(str(two), r"^(x|y) = (\d);$", r"\1 = 10*\2;", flags="M",
                               expect_max=2, out=str(root / "run" / "two3.m"))
    assert [x["after"] for x in rec["lines"]] == ["x = 10*1;", "y = 10*2;"]


def test_check_drift_is_per_declaration(tree):
    """R3: every declaration on a file is drift-checked, not the first only."""
    root, prog = tree
    good = repairs.sha256_file(prog)
    wrong = "0" * 64
    dA = repairs._norm_decl({"id": "DA", "file": "code/prog.m", "pattern": "parfor",
                             "replacement": "for", "literal": True, "sha256_before": good}, 0)
    dB = repairs._norm_decl({"id": "DB", "file": "code/prog.m", "pattern": "results\\",
                             "replacement": "", "literal": True, "expect_max": 2,
                             "sha256_before": wrong}, 1)
    ok, rows = repairs.check_all([dA, dB], str(root / "archive"))
    assert not ok and rows[0]["pass"] and not rows[1]["pass"] and "drift" in rows[1]["why"]
    ok, rows = repairs.check_all([dB, dA], str(root / "archive"))
    assert not ok and not rows[0]["pass"] and rows[1]["pass"] and rows[1]["matches"] == 1
    ok, rows = repairs.check_all([dB, dA], str(root / "archive"), chain=True)
    assert not ok and not rows[0]["pass"] and rows[1]["pass"]
    dC = repairs._norm_decl({"id": "DC", "file": "code/prog.m", "pattern": "results\\",
                             "replacement": "", "literal": True, "expect_max": 2}, 2)
    ok, rows = repairs.check_all([dA, dC], str(root / "archive"))
    assert ok


def test_literal_with_flags_writes_what_it_counted(tree):
    """literal=True + flags="I": the matcher counts case-insensitively, so the write must too
    (matches == substitutions in the run copy)."""
    root, prog = tree
    ci = root / "archive" / "code" / "ci.m"
    ci.write_bytes(b"Results\\one.mat; results\\two.mat\n")
    out = root / "run" / "ci.m"
    rec = repairs.apply_repair(str(ci), "results\\", "", literal=True, flags="I",
                               expect_max=2, out=str(out))
    assert rec["matches"] == 2 and out.read_bytes() == b"one.mat; two.mat\n"
    assert rec["sha256_after"] == repairs.sha256_file(str(out))
    assert [h["after"] for h in rec["lines"]] == ["one.mat; results\\two.mat",
                                                  "Results\\one.mat; two.mat"]


@pytest.fixture
def sibling_archive(tmp_path):
    """R4, the name belt: a deposit root beside a run-copy directory that happens to be NAMED
    archive (p/deposit, p/archive) -- the root the caller names decides, not the directory name."""
    dep = tmp_path / "p" / "deposit" / "code"
    dep.mkdir(parents=True)
    prog = dep / "prog.m"
    prog.write_bytes(b"% synthetic\nparfor i = 1:3\nend\n")
    man = tmp_path / "m.json"
    man.write_text(json.dumps({"repairs": [{"id": "A", "file": "code/prog.m", "pattern": "parfor",
                                            "replacement": "for", "literal": True}]}))
    return tmp_path / "p", str(prog), str(man)


def test_archive_name_belt_only_without_root(sibling_archive):
    """`--root p/deposit --out-dir p/archive`: the root-derived guard proved the target is
    outside the deposit, so the archive/ NAME belt must not refuse it; the belt fires only
    when no root is named."""
    p, prog, man = sibling_archive
    before = repairs.sha256_file(prog)
    r = _cli("apply", "--manifest", man, "--root", str(p / "deposit"), "--out-dir",
             str(p / "archive"))
    assert r.returncode == 0 and "REPAIR FAIL" not in r.stdout + r.stderr, r.stdout + r.stderr
    assert (p / "archive" / "code" / "prog.m").read_bytes() == b"% synthetic\nfor i = 1:3\nend\n"
    assert repairs.sha256_file(prog) == before
    rec = repairs.apply_repair(prog, "parfor", "for", literal=True,
                               out=str(p / "archive" / "lib" / "prog.m"), root=str(p / "deposit"))
    assert rec["written"] and not rec["in_place_ok"] and repairs.sha256_file(prog) == before
    with pytest.raises(repairs.RepairInPlace, match="no root"):          # belt without a root
        repairs.apply_repair(prog, "parfor", "for", literal=True,
                             out=str(p / "archive" / "noroot" / "prog.m"))
    assert not (p / "archive" / "noroot" / "prog.m").exists()
    with pytest.raises(repairs.RepairInPlace):
        repairs.guard_out_dir(None, str(p / "archive"))
    assert repairs.guard_out_dir(str(p / "deposit"), str(p / "archive")) is None


def test_repair_fail_printed_once_on_stderr(sibling_archive):
    """`REPAIR FAIL` is printed once, on stderr only, so a `2>&1` caller sees one line."""
    p, prog, man = sibling_archive
    me = os.path.join(os.path.dirname(HERE), "repairs.py")
    bad = p.parent / "bad.json"
    bad.write_text(json.dumps({"repairs": [{"id": "X", "file": "code/prog.m", "pattern": "[",
                                            "replacement": ""}]}))
    nomatch = p.parent / "nomatch.json"
    nomatch.write_text(json.dumps({"repairs": [{"id": "N", "file": "code/prog.m",
                                                "pattern": "nothing-here", "replacement": "",
                                                "literal": True}]}))
    scratch = str(p.parent / "scratch")
    for argv in (["apply", "--manifest", man, "--root", str(p / "deposit")],
                 ["apply", "--manifest", str(bad), "--root", str(p / "deposit"), "--out-dir", scratch],
                 ["apply", "--manifest", str(nomatch), "--root", str(p / "deposit"),
                  "--out-dir", scratch]):
        merged = subprocess.run([sys.executable, me] + argv, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        assert merged.returncode == 2 and merged.stdout.count("REPAIR FAIL") == 1, merged.stdout
        split = _cli(*argv)
        assert "REPAIR FAIL" in split.stderr and "REPAIR FAIL" not in split.stdout
        assert "Traceback" not in split.stderr


def test_builtin_selftest_passes():
    assert repairs.selftest(verbose=False) == 0
