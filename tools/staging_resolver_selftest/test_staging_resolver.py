# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""pytest suite for tools/staging_resolver.py -- the same synthetic fixture trees the module's
`selftest` builds (Stata, R, MATLAB, and a python/julia/fortran/c tree), driven through the
library and the CLI."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(os.path.dirname(HERE), "staging_resolver.py")
_spec = importlib.util.spec_from_file_location("staging_resolver", TOOL)
sr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sr)


@pytest.fixture(scope="module")
def cases(tmp_path_factory):
    base = tmp_path_factory.mktemp("staging_resolver_fixtures")
    return sr.build_fixtures(str(base))


def _root(plan, name, key_part=None):
    out = [rv for rv in plan.roots.values() if rv.name == name and (key_part is None or key_part in rv.key)]
    assert out, "no root named %r" % name
    return out[0]


def _refs(plan, fname, cmd=None):
    return [r for r in plan.refs if r.file.endswith(fname) and (cmd is None or r.cmd == cmd)]


# ---------------------------------------------------------------- Stata: the root-offset class
def test_stata_root_one_level_short(cases):
    plan = sr.resolve(cases["stata_case"])
    dp = _root(plan, "datapath", "MASTER_datasetup")
    assert dp.placeholder
    assert dp.declared_resolved == "Replication files/Data"
    assert dp.proposed == "Replication files/Data/Datasets"
    assert dp.offset == "short"


def test_stata_offsets_are_per_entry(cases):
    plan = sr.resolve(cases["stata_case"])
    offs = sorted((rv.name, rv.offset) for rv in plan.offsets())
    assert offs == [("datapath", "short"), ("path", "elsewhere")]
    figures_path = _root(plan, "path", "MASTER_figures")
    assert figures_path.proposed == "Replication files/Figures/Figures_code"
    data_path = _root(plan, "path", "MASTER_datasetup")
    assert data_path.offset == "none"


def test_stata_reference_classes(cases):
    plan = sr.resolve(cases["stata_case"])
    st = {(r.file.split("/")[-1], r.cmd, r.expanded): r.status for r in plan.refs}
    assert st[("build_panel.do", "use", "panel")] == "resolved"                # implied .dta under the proposal
    assert st[("build_panel.do", "use", "Panel_extra.dta")] == "resolved-case"  # letter case
    assert st[("figure_one.do", "use", "{datapath}/built.dta")] == "produced"   # written by another script
    assert st[("figure_one.do", "use", "nothing_here.dta")] == "unresolved"
    app = _refs(plan, "build_panel.do", "append")[0]
    assert app.n_matched == 2 and "2/3" in app.note                              # forvalues enumeration
    assert [u.expanded for u in plan.unresolved()] == ["nothing_here.dta"]


def test_stata_symlink_and_rename_proposals(cases):
    plan = sr.resolve(cases["stata_case"])
    links = plan.symlinks()
    assert len(links) == 1 and links[0]["reason"] == "letter case differs"
    assert links[0]["target"].endswith("PANEL_EXTRA.DTA")
    assert plan.renames() == links


def test_apply_writes_only_under_port_staging(cases):
    plan = sr.resolve(cases["stata_case"])
    case = cases["stata_case"]
    before = sorted(sr.ArchiveIndex(os.path.join(case, "archive")).files)
    rec = sr.apply(plan, partial=True)           # the fixture carries one unresolved reference on purpose
    after = sorted(sr.ArchiveIndex(os.path.join(case, "archive")).files)
    assert before == after and rec["archive_touched"] is False
    staging = os.path.join(case, "port", "staging")
    assert os.path.isfile(os.path.join(staging, "staging.json"))
    assert os.path.isfile(os.path.join(staging, "APPLY.json"))
    link = os.path.join(staging, "roots", "stata.datapath__Replication__files__Data__MASTER_datasetup.do")
    assert os.path.islink(link) and not os.path.isabs(os.readlink(link))
    assert os.path.isfile(os.path.join(link, "panel.dta"))
    sr.apply(plan, partial=True)   # idempotent
    assert os.path.islink(link)
    with pytest.raises(ValueError):
        sr.apply(plan, staging_dir=os.path.join(case, "archive", "staging"), partial=True)


def test_staging_dir_beside_archive_is_not_over_refused(tmp_path):
    """The inside-archive/ test is per path COMPONENT: a staging dir under a sibling whose name merely
    extends archive/ (archive_copy/) is outside archive/ and is written, not refused (a bare
    startswith(arch_real) would over-refuse it); a dir inside archive/, archive/ itself, and one
    symlinked into it stay refused."""
    case = tmp_path / "sib_case"
    sr._write(str(case / "archive" / "dep" / "main.do"), 'global data "dep/data"\nuse "$data/x.dta", clear\n')
    sr._touch(str(case / "archive" / "dep" / "data" / "x.dta"))
    plan = sr.resolve(str(case))
    before = sorted(sr.ArchiveIndex(str(case / "archive")).files)
    sib = case / "archive_copy" / "staging"
    rec = sr.apply(plan, staging_dir=str(sib))
    assert rec["certified"] is True and (sib / "APPLY.json").is_file()
    assert [x for x in os.listdir(sib / "roots") if x.startswith("stata.data") and os.path.islink(sib / "roots" / x)]
    rc = subprocess.run([sys.executable, TOOL, str(case), "--apply", "--quiet", "--staging-dir", str(case / "archive_copy2" / "staging")], capture_output=True, text=True)
    assert rc.returncode == 0 and (case / "archive_copy2" / "staging" / "APPLY.json").is_file()
    assert sorted(sr.ArchiveIndex(str(case / "archive")).files) == before
    for bad in (case / "archive" / "staging", case / "archive"):
        with pytest.raises(ValueError, match="archive"):
            sr.apply(plan, staging_dir=str(bad))
    os.symlink(str(case / "archive"), str(case / "arch_link"))
    with pytest.raises(ValueError, match="archive"):
        sr.apply(plan, staging_dir=str(case / "arch_link" / "staging"))
    rl = case / "port" / "staging_rootlink"
    rl.mkdir(parents=True)
    os.symlink(str(case / "archive"), str(rl / "roots"))
    with pytest.raises(ValueError, match="archive"):
        sr.apply(plan, staging_dir=str(rl))                       # the _link check: its parent resolves into archive/
    assert sorted(sr.ArchiveIndex(str(case / "archive")).files) == before
    assert sr._inside(str(case / "archive" / "dep"), os.path.realpath(str(case / "archive")))
    assert not sr._inside(str(case / "archive_copy"), os.path.realpath(str(case / "archive")))


def test_apply_gates_on_blockers(cases, tmp_path):
    """--apply on a plan with unresolved references is refused: a plan with a blocker establishes
    nothing, and no staging is written."""
    plan = sr.resolve(cases["stata_case"])
    assert [u.expanded for u in plan.unresolved()] == ["nothing_here.dta"]
    sd = tmp_path / "refused"
    with pytest.raises(ValueError, match="establishes nothing"):
        sr.apply(plan, staging_dir=str(sd))
    assert not sd.exists()                                         # nothing written before the refusal
    rec = sr.apply(plan, staging_dir=str(sd), partial=True)
    assert rec["partial"] is True and rec["certified"] is False
    assert [u["expanded"] for u in rec["unresolved"]] == ["nothing_here.dta"] and rec["scan_gaps"] == []
    assert json.loads((sd / "APPLY.json").read_text())["partial"] is True
    # the CLI: refused with the --check exit code, written only with --partial
    sd2 = tmp_path / "cli_refused"
    rc = subprocess.run([sys.executable, TOOL, cases["stata_case"], "--apply", "--quiet", "--staging-dir", str(sd2)], capture_output=True, text=True)
    assert rc.returncode == 2 and "STAGING APPLY: REFUSED" in rc.stdout and "nothing_here" in rc.stdout and not sd2.exists()
    rc = subprocess.run([sys.executable, TOOL, cases["stata_case"], "--apply", "--partial", "--quiet", "--staging-dir", str(sd2)], capture_output=True, text=True)
    assert rc.returncode == 0 and "PARTIAL" in rc.stdout and (sd2 / "APPLY.json").is_file()
    # a scan gap gates the same way (exit 1: incomplete, nothing proven missing)
    gap = tmp_path / "gap_case"
    sr._write(str(gap / "archive" / "dep" / "notes.txt"), "no code here\n")
    sr._touch(str(gap / "archive" / "dep" / "data" / "x.dta"))
    sd3 = tmp_path / "gap_refused"
    rc = subprocess.run([sys.executable, TOOL, str(gap), "--apply", "--quiet", "--staging-dir", str(sd3)], capture_output=True, text=True)
    assert rc.returncode == 1 and "no-scripts" in rc.stdout and not sd3.exists()
    # a confirmed plan applies without --partial and APPLY.json says so
    clean = _clean_case(tmp_path / "ok_case")
    rec = sr.apply(sr.resolve(clean))
    assert rec["partial"] is False and rec["certified"] is True and rec["unresolved"] == [] and rec["scan_gaps"] == []


def test_index_listing_instead_of_walk(cases, tmp_path):
    case = cases["stata_case"]
    listing = tmp_path / "listing.tsv"
    files = sorted(sr.ArchiveIndex(os.path.join(case, "archive")).files)
    listing.write_text("path\tbytes\n" + "".join("archive/%s\t0\n" % f for f in files))
    plan = sr.resolve(case, index_file=str(listing))
    assert _root(plan, "datapath", "MASTER_datasetup").proposed == "Replication files/Data/Datasets"


# ---------------------------------------------------------------- R
def test_r_root_from_read_targets(cases):
    plan = sr.resolve(cases["r_case"])
    rt = _root(plan, "root")
    assert rt.offset == "foreign" and rt.proposed == "code_and_data"
    st = {(r.file.split("/")[-1], r.cmd): r.status for r in plan.refs}
    assert st[("clean.R", "read_dta")] == "resolved"
    assert st[("clean.R", "read.csv")] == "resolved"
    assert st[("clean.R", "readRDS")] == "produced"
    assert st[("estimate.R", "read_csv")] == "resolved"
    assert st[("estimate.R", "read.csv")] == "unresolved"
    assert st[("clean.R", "write.csv")] == "output-dir-missing"
    assert any(m["dir"].endswith("output/tables") for m in plan.mkdirs())


# ---------------------------------------------------------------- MATLAB
def test_matlab_chain_and_forms(cases):
    plan = sr.resolve(cases["matlab_case"])
    assert _root(plan, "direc").proposed == "matlab_deposit"
    ld = {r.expanded: (r.status, r.resolved) for r in _refs(plan, "estimate_model.m", "load")}
    assert ld["../Input/parameters.mat"] == ("resolved", "matlab_deposit/Input/parameters.mat")
    assert ld["calib"] == ("resolved", "matlab_deposit/Estimation/calib.mat")
    assert _refs(plan, "estimate_model.m", "csvread")[0].status == "resolved"
    assert _refs(plan, "estimate_model.m", "readtable")[0].status == "resolved-case"
    assert _refs(plan, "estimate_model.m", "importdata")[0].status == "unresolved"
    fo = _refs(plan, "estimate_model.m", "fopen")[0]
    assert fo.kind == "output" and fo.status == "output-dir-missing"


# ---------------------------------------------------------------- python / julia / fortran / c
def test_misc_engines(cases):
    plan = sr.resolve(cases["misc_case"])
    st = {(r.file, r.cmd, r.expanded): r.status for r in plan.refs}
    assert st[("misc/py/run.py", "read_csv", "{ROOT}/panel.csv")] == "resolved"
    assert st[("misc/py/run.py", "open", "missing.txt")] == "unresolved"
    assert [s for (f, c, e), s in st.items() if f == "misc/py/legacy.py" and c == "open"] == ["resolved"]
    # the Python-2 script was read by the line scanner, not the parser: a scan-degraded gap, never a silent fallback
    assert [(g["class"], g["file"]) for g in plan.scan_gaps()] == [("scan-degraded", "misc/py/legacy.py")]
    assert [s for (f, c, e), s in st.items() if f == "misc/jl/main.jl" and c in ("CSV.read", "readdlm", "include")] == ["resolved"] * 3
    fr = _refs(plan, "solve.f90", "open")
    assert [r.kind for r in fr] == ["input", "output", "io"]
    assert fr[0].status == "resolved" and fr[1].status == "output-dir-missing"
    assert fr[2] not in plan.unresolved()       # an ambiguous open is advisory, never a --check failure
    cc = {(r.cmd, r.kind): r.status for r in _refs(plan, "main.c")}
    assert cc[("include", "script")] == "resolved" and cc[("fopen", "input")] == "resolved"


# ---------------------------------------------------------------- controls and the CLI contract
def test_controls(tmp_path):
    with pytest.raises(FileNotFoundError):
        sr.resolve(str(tmp_path / "no_such_case"))
    os.makedirs(tmp_path / "empty_case" / "archive")
    with pytest.raises(FileNotFoundError):
        sr.resolve(str(tmp_path / "empty_case"))
    ok = tmp_path / "ok_case"
    sr._write(str(ok / "archive" / "dep" / "main.do"), 'global data "dep/data"\nuse "$data/x.dta", clear\n')
    sr._touch(str(ok / "archive" / "dep" / "data" / "x.dta"))
    plan = sr.resolve(str(ok))
    rv = _root(plan, "data")
    assert rv.offset == "none" and rv.proposed == "dep/data"
    assert not plan.symlinks() and not plan.unresolved() and not plan.offsets()


# ---------------------------------------------------------------- scan gaps: a plan the tool did not read to the end never comes out clean
def _clean_case(root):
    sr._write(str(root / "archive" / "dep" / "main.do"), 'global data "dep/data"\nuse "$data/x.dta", clear\n')
    sr._touch(str(root / "archive" / "dep" / "data" / "x.dta"))
    return str(root)


def test_oversized_script_is_a_gap_not_a_clean_plan(tmp_path):
    """A master over MAX_SCRIPT_BYTES naming an unshipped .dta: 0 references would read as clean."""
    case = tmp_path / "big_case"
    pad = "* " + "x" * 78 + "\n"
    sr._write(str(case / "archive" / "dep" / "MASTER.do"),
              'global data "dep/data"\nuse "$data/absent.dta", clear\n' + pad * (sr.MAX_SCRIPT_BYTES // len(pad) + 64))
    sr._touch(str(case / "archive" / "dep" / "data" / "x.dta"))
    plan = sr.resolve(str(case))
    assert plan.n_scripts == 0 and not plan.refs and not plan.unresolved()
    gaps = plan.scan_gaps()
    assert [g["class"] for g in gaps].count("skipped-script") == 1
    assert any(g["file"] == "dep/MASTER.do" for g in gaps)
    assert not plan.scan_complete() and plan.summary()["certified"] is False
    assert plan.summary()["skipped_scripts"] == ["dep/MASTER.do (%d bytes)" % os.path.getsize(case / "archive" / "dep" / "MASTER.do")]
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode != 0 and "STAGING CHECK: FAIL" in rc.stdout and "skipped-script" in rc.stdout and "dep/MASTER.do" in rc.stdout


def test_no_recognised_script_is_a_gap(tmp_path):
    """Data plus a README, or only an engine the tool does not scan: nothing was read, nothing is confirmed."""
    case = tmp_path / "noscript_case"
    sr._write(str(case / "archive" / "dep" / "README.txt"), "run MASTER.sas\n")
    sr._write(str(case / "archive" / "dep" / "MASTER.sas"), "data x; set 'dep/data/x.sas7bdat'; run;\n")
    sr._touch(str(case / "archive" / "dep" / "data" / "x.sas7bdat"))
    plan = sr.resolve(str(case))
    assert plan.n_scripts == 0
    assert [g["class"] for g in plan.scan_gaps()] == ["no-scripts"]
    assert plan.summary()["certified"] is False
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode != 0 and "no-scripts" in rc.stdout
    # the same through --engines that exclude every shipped script
    clean = _clean_case(tmp_path / "ok_case")
    rc = subprocess.run([sys.executable, TOOL, clean, "--check", "--quiet", "--engines", "r"], capture_output=True, text=True)
    assert rc.returncode != 0 and "no-scripts" in rc.stdout
    rc = subprocess.run([sys.executable, TOOL, clean, "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 0


def test_scanner_exception_is_a_gap(tmp_path, monkeypatch, capsys):
    """A scanner exception (RecursionError included) is a `scan-error` gap naming the script, never an
    empty reference list or an inert event that would read as a clean script; the other scripts are still scanned."""
    case = tmp_path / "scanerr_case"
    sr._write(str(case / "archive" / "dep" / "main.do"), 'global data "dep/data"\nuse "$data/x.dta", clear\n')
    sr._write(str(case / "archive" / "dep" / "helper.c"), '#include "absent.h"\n')
    sr._touch(str(case / "archive" / "dep" / "data" / "x.dta"))

    def boom(text):
        raise RecursionError("maximum recursion depth exceeded")
    monkeypatch.setitem(sr.SCANNERS, "c", boom)
    plan = sr.resolve(str(case))
    gaps = plan.scan_gaps()
    assert [(g["class"], g["file"]) for g in gaps] == [("scan-error", "dep/helper.c")]
    assert "RecursionError" in gaps[0]["detail"]
    assert not any(r.cmd == "scan-error" for r in plan.refs)          # no inert event
    assert plan.n_scripts == 2 and plan.summary()["scan_errors"] == ["dep/helper.c: RecursionError: maximum recursion depth exceeded"]
    assert any(r.file == "dep/main.do" and r.status == "resolved" for r in plan.refs)   # the rest is still scanned
    rc = sr.main([str(case), "--check", "--quiet"])
    out = capsys.readouterr().out
    assert rc != 0 and "STAGING CHECK: FAIL" in out and "scan-error" in out and "dep/helper.c" in out

    def boom2(text):
        raise ValueError("scanner defect")
    monkeypatch.setitem(sr.SCANNERS, "c", boom2)
    assert "ValueError: scanner defect" in sr.resolve(str(case)).scan_gaps()[0]["detail"]
    with pytest.raises(ValueError):
        sr.scan_file(str(case / "archive" / "dep" / "helper.c"), "c")   # scan_file itself propagates
    monkeypatch.undo()
    plan = sr.resolve(str(case))
    assert not any(g["class"] == "scan-error" for g in plan.scan_gaps())
    assert [r.status for r in plan.refs if r.file == "dep/helper.c"] == ["unresolved"]


def test_event_cap_truncation_is_recorded_and_fails_check(tmp_path, monkeypatch, capsys):
    """Events past MAX_EVENTS_PER_FILE are never seen; the unshipped file is named last on purpose."""
    case = tmp_path / "trunc_case"
    sr._write(str(case / "archive" / "dep" / "main.do"),
              'global data "dep/data"\n' + 'use "$data/x.dta", clear\n' * 11 + 'use "$data/absent.dta", clear\n')
    sr._touch(str(case / "archive" / "dep" / "data" / "x.dta"))
    monkeypatch.setattr(sr, "MAX_EVENTS_PER_FILE", 8)
    plan = sr.resolve(str(case))
    assert len(plan.refs) == 7 and not plan.unresolved()                       # the cap hid the absent file
    assert plan.truncated_scripts == [("dep/main.do", 13)]
    assert plan.summary()["truncated_scripts"] == ["dep/main.do (13 events)"]
    gaps = plan.scan_gaps()
    assert [(g["class"], g["file"]) for g in gaps] == [("truncated-scan", "dep/main.do")] and "13 events" in gaps[0]["detail"]
    rc = sr.main([str(case), "--check", "--quiet"])
    assert rc != 0 and "truncated-scan" in capsys.readouterr().out
    monkeypatch.undo()
    plan = sr.resolve(str(case))
    assert not plan.scan_gaps() and [u.expanded for u in plan.unresolved()] == ["{data}/absent.dta"]


def test_loop_enumeration_cap_is_recorded_and_fails_check(tmp_path):
    """forvalues 1/100 with r_1..r_64 shipped and r_65..r_100 absent: every checked value resolves,
    so without the gap the plan would clear a loop that dies at iteration 65."""
    case = tmp_path / "enum_case"
    sr._write(str(case / "archive" / "dep" / "main.do"),
              'global data "dep/data"\nforvalues i = 1/100 {\n  append using "$data/r_`i\'.dta"\n}\n'
              'forvalues j = 1/3 {\n  append using "$data/s_`j\'.dta"\n}\n')
    for i in range(1, sr.MAX_ENUM + 1):
        sr._touch(str(case / "archive" / "dep" / "data" / ("r_%d.dta" % i)))
    for j in range(1, 4):
        sr._touch(str(case / "archive" / "dep" / "data" / ("s_%d.dta" % j)))
    assert sr._stata_numlist("1/100") == ([str(i) for i in range(1, sr.MAX_ENUM + 1)], 100)
    assert sr._stata_numlist("1/3 7 9(2)13") == (["1", "2", "3", "7", "9", "11", "13"], 7)
    plan = sr.resolve(str(case))
    capped, plain = _refs(plan, "main.do", "append")
    assert capped.enum_capped and capped.n_matched == sr.MAX_ENUM and ("%d of 100 checked" % sr.MAX_ENUM) in capped.note
    assert not plain.enum_capped and plain.n_matched == 3 and plain.note == "3/3 enumerated values shipped"
    assert plan.summary()["enumeration_capped"] == 1
    assert [(g["class"], g["file"]) for g in plan.scan_gaps()] == [("enumeration-capped", "dep/main.do:3")]
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode != 0 and "enumeration-capped" in rc.stdout and "dep/main.do:3" in rc.stdout


def test_index_named_script_not_on_disk_is_a_gap(tmp_path):
    """An --index listing (a manifest) that names a script the staged tree does not hold, and a
    dangling symlink where the walk found one: the tool cannot read either, so neither may be
    left out of the scan silently."""
    case = tmp_path / "missing_case"
    sr._write(str(case / "archive" / "dep" / "helper.do"), 'use "dep/data/x.dta", clear\n')
    sr._touch(str(case / "archive" / "dep" / "data" / "x.dta"))
    listing = tmp_path / "listing.tsv"
    listing.write_text("path\tbytes\narchive/dep/MASTER.do\t0\narchive/dep/helper.do\t0\narchive/dep/data/x.dta\t0\n")
    plan = sr.resolve(str(case), index_file=str(listing))
    assert plan.n_scripts == 1 and plan.missing_scripts == [("dep/MASTER.do", "not on disk (listed in the archive index)")]
    assert [(g["class"], g["file"]) for g in plan.scan_gaps()] == [("missing-script", "dep/MASTER.do")]
    assert plan.summary()["missing_scripts"] == ["dep/MASTER.do (not on disk (listed in the archive index))"]
    assert plan.summary()["certified"] is False and not plan.unresolved()
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet", "--index", str(listing)], capture_output=True, text=True)
    assert rc.returncode == 1 and "missing-script" in rc.stdout and "dep/MASTER.do" in rc.stdout
    os.symlink(os.path.join("nowhere", "MASTER.do"), str(case / "archive" / "dep" / "MASTER.do"))
    plan = sr.resolve(str(case))
    assert plan.missing_scripts == [("dep/MASTER.do", "dangling symlink")] and [g["class"] for g in plan.scan_gaps()] == ["missing-script"]
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 1 and "dangling symlink" in rc.stdout
    os.unlink(str(case / "archive" / "dep" / "MASTER.do"))
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 0                                        # control: the same tree without the link is clean


def test_walk_stopped_at_max_depth_is_a_gap(tmp_path):
    """A walk stopped at --max-depth is a `walk-truncated` gap naming the directories and failing --check
    (recording summary.walk_truncated is not enough): a script below the depth cap naming an unshipped
    input was neither scanned nor indexed. Through the archive walk and a --scripts walk alike."""
    case = tmp_path / "deep_case"
    sr._write(str(case / "archive" / "dep" / "top.do"), 'use "dep/data/x.dta", clear\n')
    sr._write(str(case / "archive" / "dep" / "a" / "b" / "c" / "deep.do"), 'use "dep/data/absent.dta", clear\n')
    sr._touch(str(case / "archive" / "dep" / "data" / "x.dta"))
    plan = sr.resolve(str(case), max_depth=3)
    assert plan.n_scripts == 1 and not plan.unresolved() and plan.walk_truncated_dirs == ["dep/a/b"]
    assert plan.summary()["walk_truncated"] is True and plan.summary()["walk_truncated_dirs"] == ["dep/a/b"]
    assert [(g["class"], g["file"]) for g in plan.scan_gaps()] == [("walk-truncated", "dep/a/b")]
    assert plan.summary()["certified"] is False
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet", "--max-depth", "3"], capture_output=True, text=True)
    assert rc.returncode == 1 and "walk-truncated" in rc.stdout and "dep/a/b" in rc.stdout
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 2 and "absent.dta" in rc.stdout                  # control: the full walk reads deep.do
    run_dir = tmp_path / "run"
    shutil.copytree(str(case / "archive" / "dep"), str(run_dir))
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet", "--scripts", str(run_dir), "--max-depth", "3"], capture_output=True, text=True)
    assert rc.returncode == 1 and "walk-truncated" in rc.stdout and "dep/a/b" in rc.stdout and "also a/b/c" in rc.stdout
    plan = sr.resolve(str(case), scripts=str(run_dir), max_depth=3)
    assert plan.walk_truncated_dirs == ["dep/a/b", "a/b/c"]              # the archive walk's, then the --scripts walk's
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet", "--scripts", str(run_dir)], capture_output=True, text=True)
    assert rc.returncode == 2 and "absent.dta" in rc.stdout


def test_unreadable_notebook_is_a_scan_error_gap(tmp_path):
    """A malformed notebook (bad JSON, or JSON with no cell list) is a `scan-error` gap naming it: an empty
    code string would read as a notebook that references nothing, i.e. a clean one. Well-formed nbformat 4 and
    3 notebooks are read."""
    case = tmp_path / "notebook_case"
    sr._write(str(case / "archive" / "dep" / "ok.py"), 'open("dep/data/x.csv")\n')
    sr._touch(str(case / "archive" / "dep" / "data" / "x.csv"))
    nb = case / "archive" / "dep" / "nb.ipynb"
    nb.write_text('{"cells": [ this is not json')
    plan = sr.resolve(str(case))
    assert [(g["class"], g["file"]) for g in plan.scan_gaps()] == [("scan-error", "dep/nb.ipynb")]
    assert "JSONDecodeError" in plan.scan_gaps()[0]["detail"] and plan.summary()["certified"] is False
    with pytest.raises(ValueError):
        sr.scan_file(str(nb), "python")
    nb.write_text(json.dumps({"some": "json", "but": "no cells"}))
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 1 and "scan-error" in rc.stdout and "dep/nb.ipynb" in rc.stdout
    nb.write_text(json.dumps({"nbformat": 4, "cells": [{"cell_type": "code", "source": ["import pandas as pd\n", "pd.read_csv('dep/data/absent.csv')\n"]}]}))
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 2 and "absent.csv" in rc.stdout and "nb.ipynb" in rc.stdout     # nbformat 4 is read
    nb.write_text(json.dumps({"nbformat": 3, "worksheets": [{"cells": [{"cell_type": "code", "input": ["open('dep/data/absent3.csv')\n"]}]}]}))
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 2 and "absent3.csv" in rc.stdout                                 # nbformat 3 too
    nb.write_text(json.dumps({"nbformat": 4, "cells": [{"cell_type": "markdown", "source": ["notes only\n"]}]}))
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 0                                                                # control: a notebook with no code cells is clean


def test_python_parser_fallback_is_a_scan_degraded_gap(tmp_path):
    """A script the parser rejects (SyntaxError / ValueError / RecursionError) is read by the line scanner
    instead and recorded as a `scan-degraded` gap naming the parser's error, never a silent fallback: a
    line scan misses a call split across lines, so a Python-2 script whose unshipped input sits in one
    must not clear the deposit. The line scanner's events are kept; the same script in Python-3
    syntax parses and its input is unresolved."""
    case = tmp_path / "py2_case"
    script = case / "archive" / "dep" / "legacy.py"
    sr._write(str(script), 'print "python two"\nf = open(\n    "dep/data/absent.csv")\ng = open("dep/data/x.csv")\n')
    sr._touch(str(case / "archive" / "dep" / "data" / "x.csv"))
    evs = sr.scan_file(str(script), "python")
    assert isinstance(evs, sr.DegradedScan) and evs.reason.startswith("SyntaxError") and len(evs) == 1
    plan = sr.resolve(str(case))
    gaps = plan.scan_gaps()
    assert [(g["class"], g["file"]) for g in gaps] == [("scan-degraded", "dep/legacy.py")]
    assert "SyntaxError" in gaps[0]["detail"] and "1 event(s)" in gaps[0]["detail"]
    assert plan.summary()["degraded_scripts"] == ["dep/legacy.py: " + gaps[0]["detail"].split(": ", 1)[1]]
    assert plan.summary()["certified"] is False and not plan.scan_complete()
    assert [(r.cmd, r.status) for r in plan.refs] == [("open", "resolved")]        # the line scanner's events are kept
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 1 and "scan-degraded" in rc.stdout and "dep/legacy.py" in rc.stdout   # a degraded scan fails --check
    sd = tmp_path / "py2_staging"
    rc = subprocess.run([sys.executable, TOOL, str(case), "--apply", "--quiet", "--staging-dir", str(sd)], capture_output=True, text=True)
    assert rc.returncode == 1 and "REFUSED" in rc.stdout and not sd.exists()
    sr._write(str(script), 'print "python two"\nf = open("dep/data/absent.csv")\n')
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 2 and "absent.csv" in rc.stdout and "scan-degraded" in rc.stdout    # unresolved outranks, gap still listed
    sr._write(str(script), 'f = open(\n    "dep/data/absent.csv")\n')
    rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 2 and "absent.csv" in rc.stdout and "scan-degraded" not in rc.stdout   # control: Python-3 syntax parses
    assert not isinstance(sr.scan_file(str(script), "python"), sr.DegradedScan)


def test_unlistable_directory_is_a_walk_error_gap(tmp_path, monkeypatch, capsys):
    """A directory the walk cannot list (an OSError from os.scandir: permission denied, an I/O error) is a
    `walk-error` gap naming it -- the scripts and members below it are unknown -- never a directory
    silently left out of the index while --check prints OK; through the archive walk and a --scripts walk
    alike, the other script still scanned. Listable again, its script's absent input is unresolved."""
    case = tmp_path / "locked_case"
    sr._write(str(case / "archive" / "dep" / "ok.py"), 'open("dep/data/x.csv")\n')
    sr._write(str(case / "archive" / "dep" / "locked" / "main.py"), 'open("dep/data/absent.csv")\n')
    sr._touch(str(case / "archive" / "dep" / "data" / "x.csv"))
    run_dir = case / "run"
    shutil.copytree(str(case / "archive" / "dep"), str(run_dir))
    real_scandir = os.scandir

    def denied(path=".", *a, **k):
        p = os.path.abspath(str(path))
        if os.path.basename(p) == "locked" and p.startswith(str(case)):
            raise PermissionError(13, "Permission denied", str(path))
        return real_scandir(path, *a, **k)
    monkeypatch.setattr(os, "scandir", denied)
    plan = sr.resolve(str(case))
    assert [(g["class"], g["file"]) for g in plan.scan_gaps()] == [("walk-error", "dep/locked")]
    assert "PermissionError" in plan.scan_gaps()[0]["detail"]
    assert plan.summary()["walk_errors"] == ["dep/locked (PermissionError: Permission denied)"]
    assert plan.n_scripts == 1 and plan.summary()["certified"] is False          # the other script is still scanned
    rc = sr.main([str(case), "--check", "--quiet"])
    out = capsys.readouterr().out
    assert rc == 1 and "walk-error" in out and "dep/locked" in out                # a walk error fails --check
    rc = sr.main([str(case), "--check", "--quiet", "--scripts", str(run_dir)])
    out = capsys.readouterr().out
    assert rc == 1 and "walk-error dep/locked" in out and "walk-error locked" in out   # both walks named
    monkeypatch.undo()
    if getattr(os, "geteuid", lambda: -1)() != 0:                                 # a real chmod-000 directory
        os.chmod(str(case / "archive" / "dep" / "locked"), 0)
        try:
            rc = subprocess.run([sys.executable, TOOL, str(case), "--check", "--quiet"], capture_output=True, text=True)
        finally:
            os.chmod(str(case / "archive" / "dep" / "locked"), 0o700)
        assert rc.returncode == 1 and "walk-error" in rc.stdout and "dep/locked" in rc.stdout
    plan = sr.resolve(str(case))                                                  # control: listable again
    assert not plan.scan_gaps() and [r.status for r in plan.refs if r.file == "dep/locked/main.py"] == ["unresolved"]


def test_apply_guards_every_write_not_only_the_links(tmp_path):
    """apply() guards EVERY write, the links' parents included: a `mkdirs -> archive/` symlink planted in the
    staging tree (through which os.makedirs would create a directory inside archive/) and a planted
    staging.json / APPLY.json symlink to an archive file (through which the write
    would overwrite it) are refused with archive/ unchanged; the same plan applies into a sibling
    archive_copy/."""
    case = tmp_path / "planted_case"
    sr._write(str(case / "archive" / "dep" / "main.py"), 'import pandas as pd\ndf = pd.read_csv("dep/data/x.csv")\ndf.to_csv("dep/out/r.csv")\n')
    sr._write(str(case / "archive" / "dep" / "data" / "x.csv"), "a\n1\n")
    plan = sr.resolve(str(case))
    assert plan.summary()["certified"] and [m["dir"] for m in plan.mkdirs()] == ["dep/out"]

    def arch():
        return sorted(os.path.relpath(os.path.join(dp, f), str(case)) for dp, dn, fn in os.walk(str(case / "archive")) for f in dn + fn)
    before = arch()
    sd = case / "port" / "staging_mkdirs"
    sd.mkdir(parents=True)
    os.symlink(str(case / "archive"), str(sd / "mkdirs"))
    with pytest.raises(ValueError, match="archive"):
        sr.apply(plan, staging_dir=str(sd))
    assert arch() == before and not (case / "archive" / "dep" / "out").exists()
    for fn in ("staging.json", "APPLY.json"):
        sd = case / "port" / ("staging_" + fn.split(".")[0].lower())
        sd.mkdir(parents=True)
        os.symlink(str(case / "archive" / "dep" / "data" / "x.csv"), str(sd / fn))
        with pytest.raises(ValueError, match="archive"):
            sr.apply(plan, staging_dir=str(sd))
        assert (case / "archive" / "dep" / "data" / "x.csv").read_text() == "a\n1\n"
    rec = sr.apply(plan, staging_dir=str(case / "archive_copy" / "staging"))       # control: the sibling is written
    assert rec["certified"] is True and rec["archive_touched"] is False
    assert (case / "archive_copy" / "staging" / "mkdirs" / "dep" / "out").is_dir() and (case / "archive_copy" / "staging" / "APPLY.json").is_file()
    assert arch() == before


def test_cli_exit_codes(cases, tmp_path):
    """0 confirmed; 2 inputs not staged (archive/ absent OR an unresolved input reference -- the
    entrypoint's inputs-not-staged status in WORKFLOW.md phase 3); 1 the scan is incomplete."""
    assert (sr.EXIT_OK, sr.EXIT_SCAN_INCOMPLETE, sr.EXIT_INPUTS_NOT_STAGED) == (0, 1, 2)
    rc = subprocess.run([sys.executable, TOOL, cases["stata_case"], "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 2 and "nothing_here" in rc.stdout
    os.makedirs(tmp_path / "empty_case" / "archive")
    rc = subprocess.run([sys.executable, TOOL, str(tmp_path / "empty_case"), "--check"], capture_output=True, text=True)
    assert rc.returncode == 2
    clean = _clean_case(tmp_path / "ok_case")
    rc = subprocess.run([sys.executable, TOOL, clean, "--check", "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 0 and "STAGING CHECK: OK" in rc.stdout
    rc = subprocess.run([sys.executable, TOOL, clean, "--check", "--quiet", "--engines", "r"], capture_output=True, text=True)
    assert rc.returncode == 1                                   # a gap alone: incomplete, nothing proven missing
    sr._write(os.path.join(clean, "archive", "dep", "extra.R"), 'read.csv("dep/data/absent.csv")\n')
    rc = subprocess.run([sys.executable, TOOL, clean, "--check", "--quiet", "--engines", "r"], capture_output=True, text=True)
    assert rc.returncode == 2 and "absent.csv" in rc.stdout      # an unresolved reference outranks any gap
    out = tmp_path / "plan.json"
    rc = subprocess.run([sys.executable, TOOL, cases["matlab_case"], "--json", str(out), "--quiet"], capture_output=True, text=True)
    assert rc.returncode == 0
    d = json.loads(out.read_text())
    assert d["tool"] == "staging_resolver" and d["summary"]["references"] > 0
