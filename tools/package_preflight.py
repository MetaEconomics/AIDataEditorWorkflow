#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""package_preflight.py -- derive the package list a case's scripts actually invoke, check it
against the environment BEFORE anything runs, and pin vintages to the deposit date.

WORKFLOW.md 3.8 asks a runner to record package versions. Recording is after
the fact: a leg that needs a community-contributed Stata command, an R package or a Python
distribution that is not in the environment dies mid-chain (or runs against a later
vintage of the package than the one the deposit was built with -- version drift, e.g. across
reghdfe releases). The list of what a case needs is derivable from the code itself
(the install lines, the commands invoked, the library() calls, the imports), so the check belongs
at PREFLIGHT: every required package present in the environment, or the run refuses with a clear
list. Nothing here names a paper: the tool reads scripts and package trees only.

WHAT IT DERIVES (per engine; every requirement carries file:line evidence)
=========================================================================
  stata   `ssc install X`, `net install X [, from(URL)]`, `net from URL`, `github install U/R`,
          `[cap] which X`, `set scheme S` (community scheme packages), `mm_*()` mata calls
          (moremata), plus every community-contributed COMMAND NAME invoked as the first token
          of a logical line (prefixes `quietly`/`capture`/`noisily`/`by ...:`/`xi:`/`svy:` etc.
          stripped; comments and `///` continuations handled) that maps to a known package
          (KNOWN_STATA_PACKAGES, extendable with --known-packages FILE). Programs the deposit
          defines itself (`program define X`) and `.ado` files the deposit SHIPS are excluded from
          the missing list (shipped ones are reported as `shipped`, with their `*! version` line
          as the vintage).
  r       library(X) / require(X) / requireNamespace("X") / pacman::p_load(a, b) / X::f / X:::f /
          install.packages("X") / remotes|devtools::install_github("u/X"); base packages are
          listed as `base` (always present); a shipped renv.lock / packrat.lock / sessionInfo()
          transcript gives the deposit's own vintage.
  python  `import a.b` / `from a.b import c` in .py and .ipynb code cells; stdlib names (a
          vendored 3.9..3.12 list, unioned with sys.stdlib_module_names where the interpreter
          has it -- 3.10+) and modules defined inside the scanned tree are excluded;
          top-level module -> distribution via importlib.metadata.packages_distributions() for
          what is installed, MODULE_TO_DIST for the rest; a shipped requirements*.txt /
          environment.yml / Pipfile.lock / poetry.lock gives the deposit's own vintage.
  octave  `pkg load a b`, `pkg install ...` (Octave packages).
  julia   `using A, B` / `import A` / `Pkg.add("X")`; stdlib names excluded; a shipped
          Manifest.toml / Project.toml gives the deposit's own vintage (exact versions).

WHAT IT CHECKS (the environment, without launching any engine by default)
========================================================================
  stata   ado trees: the deposit's own ado dirs (`adopath ++`/`sysdir set PLUS` targets and any
          shipped `<cmd>.ado`), --stata-adopath DIR (repeatable), $STATA_ADOPATH (path-separated),
          then the user's PLUS tree if it exists (~/ado/plus and the macOS/Windows equivalents).
          A package is `present` when one of its commands' `.ado` (or a scheme's `.scheme`) is
          found; `shipped` when the deposit itself carries it; `missing` when an ado tree was
          available and none carries it; `unknown-env` when NO ado tree could be found at all
          (no Stata on this host and no --stata-adopath). unknown-env is NOT present: preflight
          refuses on it too, saying why.
  r       library trees ($R_LIBS, $R_LIBS_USER, $R_LIBS_SITE, --r-lib DIR, the user library,
          the system site-library/library): a package is present when <lib>/<pkg>/DESCRIPTION
          exists; its Version: line is the version as installed.
  python  importlib.metadata of the interpreter running this tool (or --python EXE, which runs
          that interpreter once to list its distributions): distribution==version as installed.
  octave  package dirs (--octave-pkgdir DIR, ~/octave, the system octave/packages dirs):
          `<name>-<version>` directories.
  julia   the active project's Manifest.toml (--julia-project DIR, $JULIA_PROJECT, else the
          default environment under $JULIA_DEPOT_PATH or ~/.julia/environments/v*/).
  --probe-engines additionally asks each engine binary that is on PATH for its own answer
  (Rscript .libPaths(); octave pkg list; julia Pkg.status()); OFF by default because a preflight
  must be safe to run anywhere, including hosts where no engine process may be started.

VINTAGE PINS (--deposit-date YYYY-MM-DD)
========================================
  The pin record per requirement says WHERE a vintage comes from, never guesses one:
    shipped-ado-header   the deposit ships the .ado; its `*! version ... ddmmmyyyy` line
    deposit-lockfile     renv.lock / Manifest.toml / requirements.txt / environment.yml / a
                         sessionInfo() transcript shipped by the deposit names the version
    snapshot-url         R only: CRAN has dated snapshots -- the pin is the Posit package manager
                         URL for the deposit date (https://packagemanager.posit.co/cran/<date>);
                         emitted as an `options(repos=...)` line to run before installing
    wayback-candidate    Stata/SSC keeps only the CURRENT version of a package. The only dated
                         record of an SSC vintage is a web-archive capture of the package's .pkg
                         near the deposit date. The tool emits the candidate capture URL and,
                         with --online, asks the archive's availability API whether a capture
                         exists (records the capture stamp and the .pkg Distribution-Date it
                         carries). Without --online the vintage stays `unknown` -- the record
                         says so explicitly ("vintage unknown").
    pypi-release-dates   Python: the pin rule is "the latest release on or before the deposit
                         date per the index's per-version release dates"; resolvable only online
                         (--online queries the JSON API); without it, `unknown`.
    unknown              none of the above.
  --deposit-date defaults to the newest mtime among the deposit's own code files when the
  archive is staged (recorded as `deposit_date_source: "archive-mtime"`); pass the real deposit
  date whenever it is known (the repository record's date beats mtimes, which zip extraction
  can rewrite).

USAGE
=====
  package_preflight.py scan      <case_dir|dir> [--engines stata,r,python,octave,julia]
                                 [--deposit-date D] [--json OUT] [--tsv OUT] [--files-from LIST]
  package_preflight.py preflight <case_dir> [--deposit-date D] [--stata-adopath DIR ...]
                                 [--r-lib DIR ...] [--octave-pkgdir DIR ...] [--julia-project DIR]
                                 [--python EXE] [--probe-engines] [--online] [--dry-run]
                                 [--json OUT] [--tsv OUT]
  package_preflight.py selftest  [--keep]

  How to run its check: `python3 tools/package_preflight.py selftest` -- synthetic case trees in
  a temporary directory, the must-trip refusal control among them; exit 0 iff every check
  passes and the stated row below names the suite's count; runs under Python 3.9 and 3.12.

Selftest: 84 checks (python3 tools/package_preflight.py selftest)

  Exit status of `preflight`: 0 every requirement present/shipped (or --dry-run: report only);
  3 REFUSE -- at least one requirement missing or unresolvable, the list printed one per line
  with the install line for each; 2 the case folder has no scripts to scan (nothing staged).

  From a case's port/run_all.py (phase 0, before any stage):

      import package_preflight
      rep = package_preflight.preflight(CASE_DIR, deposit_date=DEPOSIT_DATE,
                                        stata_adopaths=[...], dry_run=False)
      rep.write_json(os.path.join(CASE_DIR, "logs", "package_preflight.json"))
      if rep.verdict == "REFUSE":
          print(rep.refusal_text()); sys.exit(3)

  The report and the printed text name no absolute path of the host: in the report a path under the
  case root is written relative to it, a path under the home directory as ~/..., any other as
  <path>/<basename>; the printed text names the root relative to the current directory, or by its
  basename.

  `scan` never touches the environment (pure derivation, safe on any host); `preflight` reads
  package trees on disk and launches nothing unless --probe-engines / --online is given.

KNOWN LIMITATIONS (by design; say so in the record rather than guess)
====================================================================
  - Stata command detection is table-driven: a community command absent from
    KNOWN_STATA_PACKAGES and never `ssc install`ed by the deposit is not seen. Extend the table
    with --known-packages FILE (one `package<TAB>cmd1,cmd2,...` per line); the record lists
    every unrecognised first token under `unrecognised_commands` so a reviewer can spot one.
  - Egen functions from egenmore / gtools are recognised only through the EGEN_FUNCTIONS table.
  - `unrecognised_commands` is pruned by BUILTIN_STATA_COMMANDS, a noise filter that is not a
    complete list of core Stata: a core command missing from it appears in the report as an
    unrecognised token (a reviewer's nuisance), never as a requirement (no false refusal).
  - Macro-built command names (a backquoted local as the command token) cannot be resolved
    statically; they are listed
    under `dynamic_commands`.
  - No engine is asked anything unless --probe-engines; an engine that keeps its packages
    somewhere this tool does not look is reported as unknown-env, not as present.
  - A Python import that is guarded everywhere it appears (`try: import X / except
    ImportError`) is an optional dependency: reported as `missing-optional`, never a refusal;
    one unguarded import of the same module makes it required.
  - R `library(p, character.only = TRUE)` / `lapply(pkgs, library, ...)` / `p_load(char = v)`
    name a VARIABLE: the tool expands it from the file's own string-vector literal
    (`pkgs <- c("a", "b")`) or lists the line under `dynamic_commands`; it never books the
    variable name as a package.
  - Python import name -> distribution name is resolved from the interpreter RUNNING this tool
    (its installed distributions' top_level.txt / file lists, else MODULE_TO_DIST); with
    `--python <other interpreter>` a distribution installed only there and named unlike its
    module resolves through MODULE_TO_DIST alone.

Interpreters. Runs under Python 3.9 and 3.12. Where `importlib.metadata.packages_distributions` is
absent (before 3.10) a backport (top_level.txt, else the file list) builds the import-name ->
distribution mapping, so an installed distribution named unlike its module (and absent from
MODULE_TO_DIST) books the same distribution on either interpreter (`module_dist_mapping_source` in
the env record). The selftest's vendored-list drift guard ignores what CPython's own
stdlib_module_names generator ignores (test, _test*, xx*, _xx*, the platform sysconfigdata module,
a distribution's site hooks and patch modules).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import importlib
import importlib.metadata as _md
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

__version__ = "0.1.0"

ENGINES = ("stata", "r", "python", "octave", "julia")

STATA_EXT = (".do", ".ado", ".mata")
R_EXT = (".r", ".rmd", ".rnw", ".qmd")
PY_EXT = (".py", ".ipynb")
OCT_EXT = (".m",)
JL_EXT = (".jl",)

SKIP_DIRS = {"__MACOSX", ".git", "__pycache__", ".ipynb_checkpoints", "node_modules",
             ".venv", "venv", "renv"}

# ----------------------------------------------------------------------------------------------
# Stata: community packages and the commands they provide (SSC unless noted). Table-driven by
# design (KNOWN LIMITATIONS); the first command listed is the package's primary command. Names
# are package/command names, nothing else.
# ----------------------------------------------------------------------------------------------
KNOWN_STATA_PACKAGES: dict[str, tuple[str, ...]] = {
    # regression / fixed effects / IV
    "reghdfe": ("reghdfe",),
    "ivreghdfe": ("ivreghdfe",),
    "ppmlhdfe": ("ppmlhdfe",),
    "ppml": ("ppml",),
    "ppml_panel_sg": ("ppml_panel_sg",),
    "hdfe": ("hdfe",),
    "reg2hdfe": ("reg2hdfe",),
    "a2reg": ("a2reg",),
    "felsdvreg": ("felsdvreg",),
    "ftools": ("ftools", "fcollapse", "fegen", "fisid", "fmerge", "fsort", "flevelsof", "join"),
    "gtools": ("gtools", "gegen", "gcollapse", "gstats", "gquantiles", "glevelsof", "gisid",
               "gduplicates", "gunique", "gdistinct", "gtop", "greshape", "gcontract", "gregress"),
    "ivreg2": ("ivreg2",),
    "ivreg210": ("ivreg210",),
    "ivreg29": ("ivreg29",),
    "ivreg28": ("ivreg28",),
    "xtivreg2": ("xtivreg2",),
    "ranktest": ("ranktest",),
    "weakivtest": ("weakivtest",),
    "weakiv": ("weakiv",),
    "avar": ("avar",),
    "ivreg2h": ("ivreg2h",),
    "ivhettest": ("ivhettest",),
    "xtoverid": ("xtoverid",),
    "overid": ("overid",),
    "ivendog": ("ivendog",),
    "xtabond2": ("xtabond2",),
    "xtdpdgmm": ("xtdpdgmm",),
    "xtlsdvc": ("xtlsdvc",),
    "xtpmg": ("xtpmg",),
    "xtmg": ("xtmg",),
    "xtscc": ("xtscc",),
    "xtcsd": ("xtcsd",),
    "xtcd": ("xtcd",),
    "xtcse2": ("xtcse2",),
    "xtdcce2": ("xtdcce2",),
    "xtwest": ("xtwest",),
    "pescadf": ("pescadf",),
    "multipurt": ("multipurt",),
    "xtserial": ("xtserial",),
    "xtfmb": ("xtfmb",),
    "xtqreg": ("xtqreg",),
    "qregpd": ("qregpd",),
    "ivqreg2": ("ivqreg2",),
    "ivqte": ("ivqte", "locreg", "lqte"),
    "cqiv": ("cqiv",),
    "rifhdreg": ("rifhdreg",),
    "rif": ("rifvar",),
    "oaxaca": ("oaxaca",),
    "nldecompose": ("nldecompose",),
    "mvdcmp": ("mvdcmp",),
    "cnsreg2": ("cnsreg2",),
    "gologit2": ("gologit2",),
    "oglm": ("oglm",),
    "fitstat": ("fitstat",),
    "spost13_ado": ("listcoef", "prchange", "prvalue", "prtab", "mtable", "mchange", "mgen"),
    "clarify": ("estsimp", "setx", "simqi", "sumqi"),
    "cmp": ("cmp",),
    "gllamm": ("gllamm", "gllapred", "gllasim"),
    "runmlwin": ("runmlwin",),
    "mixlogit": ("mixlogit", "mixlpred", "mixlcov"),
    "lclogit": ("lclogit",),
    "lclogit2": ("lclogit2",),
    "gmnl": ("gmnl",),
    "clogithet": ("clogithet",),
    "cquad": ("cquad",),
    "hnblogit": ("hnblogit",),
    "hplogit": ("hplogit",),
    "zinb2": ("zinb2",),
    "qcount": ("qcount",),
    "sfcross": ("sfcross",),
    "sfpanel": ("sfpanel",),
    "frontier2": ("frontier2",),
    "dea": ("dea",),
    "krls": ("krls",),
    "elasticregress": ("elasticregress", "lassoregress", "ridgeregress"),
    "lassopack": ("rlasso", "cvlasso", "lasso2"),
    "pdslasso": ("pdslasso", "ivlasso"),
    "ddml": ("ddml", "qddml"),
    "pystacked": ("pystacked",),
    "rforest": ("rforest",),
    "crossfold": ("crossfold",),
    "vselect": ("vselect",),
    "gsreg": ("gsreg",),
    "bma": ("bma",),
    "lars": ("lars",),
    "newey2": ("newey2",),
    "acreg": ("acreg",),
    "ols_spatial_HAC": ("ols_spatial_HAC",),
    "reg2hdfespatial": ("reg2hdfespatial",),
    "x_ols": ("x_ols",),
    "spreg": ("spreg",),
    "spivreg": ("spivreg",),
    "xsmle": ("xsmle",),
    "spmat": ("spmat",),
    "spatwmat": ("spatwmat",),
    "spatreg": ("spatreg",),
    "spatdiag": ("spatdiag",),
    "spatgsa": ("spatgsa",),
    "spatlsa": ("spatlsa",),
    "splagvar": ("splagvar",),
    # inference: clustering, bootstrap, randomization, multiple testing
    "cluster2": ("cluster2",),
    "clustse": ("clustse",),
    "cgmreg": ("cgmreg",),
    "cgmwildboot": ("cgmwildboot",),
    "boottest": ("boottest", "waldtest", "scoretest", "artest"),
    "wildbootstrap": ("wildbootstrap",),
    "ritest": ("ritest",),
    "randtreat": ("randtreat",),
    "randcmd": ("randcmd",),
    "permtest": ("permtest",),
    "rwolf": ("rwolf",),
    "rwolf2": ("rwolf2",),
    "wyoung": ("wyoung",),
    "mhtexp": ("mhtexp",),
    "mhtreg": ("mhtreg",),
    "qqvalue": ("qqvalue",),
    "smileplot": ("smileplot", "multproc"),
    "sharpenedq": ("sharpenedq",),
    "gsample": ("gsample",),
    "somersd": ("somersd", "cendif"),
    "cid": ("cid",),
    "ttable2": ("ttable2",),
    "ttable3": ("ttable3",),
    # program evaluation: matching, RD, DiD, synthetic control, bounds
    "psmatch2": ("psmatch2", "pstest", "psgraph"),
    "nnmatch": ("nnmatch",),
    "kmatch": ("kmatch",),
    "cem": ("cem", "imbalance"),
    "ebalance": ("ebalance",),
    "pscore": ("pscore", "attnd", "attnw", "attr", "atts", "attk"),
    "psacalc": ("psacalc",),
    "leebounds": ("leebounds",),
    "bpbounds": ("bpbounds",),
    "mhbounds": ("mhbounds",),
    "rbounds": ("rbounds",),
    "sensatt": ("sensatt",),
    "rdrobust": ("rdrobust", "rdbwselect", "rdplot"),
    "rddensity": ("rddensity", "rdbwdensity"),
    "rdmulti": ("rdmc", "rdmcplot", "rdms"),
    "rdlocrand": ("rdrandinf", "rdwinselect", "rdsensitivity", "rdrbounds"),
    "rdpower": ("rdpower", "rdsampsi"),
    "rd": ("rd",),
    "dcdensity": ("dcdensity",),
    "lpdensity": ("lpdensity", "lpbwdensity"),
    "nprobust": ("lprobust", "kdrobust", "lpbwselect", "kdbwselect"),
    "binsreg": ("binsreg", "binsqreg", "binslogit", "binsprobit", "binstest", "binspwc",
                "binsregselect"),
    "binscatter": ("binscatter",),
    "binscatter2": ("binscatter2",),
    "synth": ("synth",),
    "synth_runner": ("synth_runner", "single_treatment_graphs", "effect_graphs", "pval_graphs"),
    "sdid": ("sdid",),
    "sdid_event": ("sdid_event",),
    "scul": ("scul",),
    "allsynth": ("allsynth",),
    "diff": ("diff",),
    "did_multiplegt": ("did_multiplegt",),
    "did_multiplegt_dyn": ("did_multiplegt_dyn",),
    "csdid": ("csdid", "csdid_stats", "csdid_plot"),
    "drdid": ("drdid",),
    "eventdd": ("eventdd",),
    "eventstudyinteract": ("eventstudyinteract",),
    "eventstudyweights": ("eventstudyweights",),
    "did_imputation": ("did_imputation",),
    "stackedev": ("stackedev",),
    "jwdid": ("jwdid",),
    "fuzzydid": ("fuzzydid",),
    "bacondecomp": ("bacondecomp",),
    "twowayfeweights": ("twowayfeweights",),
    "honestdid": ("honestdid",),
    "xtevent": ("xtevent", "xteventplot", "xteventtest"),
    "cic": ("cic",),
    "ivmte": ("ivmte",),
    "mtefe": ("mtefe",),
    "localprojection": ("lpirf",),
    "lpirfs": ("lpirfs",),
    "pvar": ("pvar", "pvarsoc", "pvargranger", "pvarirf", "pvarfevd", "pvarstable"),
    "xtgcause": ("xtgcause",),
    # tables and output
    "estout": ("esttab", "estout", "eststo", "estadd", "estpost"),
    "outreg2": ("outreg2",),
    "outreg": ("outreg",),
    "frmttable": ("frmttable",),
    "tabout": ("tabout",),
    "texdoc": ("texdoc",),
    "texsave": ("texsave",),
    "listtex": ("listtex",),
    "sutex": ("sutex",),
    "sutex2": ("sutex2",),
    "dataout": ("dataout",),
    "outtable": ("outtable",),
    "outtex": ("outtex",),
    "latab": ("latab",),
    "latabstat": ("latabstat",),
    "tabstatmat": ("tabstatmat",),
    "mat2txt": ("mat2txt",),
    "matsave": ("matsave", "matload"),
    "svmat2": ("svmat2",),
    "regsave": ("regsave", "regsave_tbl"),
    "parmest": ("parmest", "parmby"),
    "estwrite": ("estwrite", "estread"),
    "erepost": ("erepost",),
    "xml_tab": ("xml_tab",),
    "logout": ("logout",),
    "asdoc": ("asdoc",),
    "fre": ("fre",),
    "table1": ("table1",),
    "table1_mc": ("table1_mc",),
    "baselinetable": ("baselinetable",),
    "balancetable": ("balancetable",),
    "orth_out": ("orth_out",),
    "ietoolkit": ("ieboilstart", "iebaltab", "iegraph", "iematch", "ieddtab", "iedropone",
                  "iekdensity", "iefolder"),
    "iefieldkit": ("iecodebook", "ieduplicates", "iecompdup", "ietestform", "iecorrect"),
    "markdoc": ("markdoc",),
    "markstat": ("markstat",),
    "webdoc": ("webdoc",),
    "log2html": ("log2html",),
    "sjlatex": ("sjlatex",),
    # graphics
    "coefplot": ("coefplot",),
    "grc1leg": ("grc1leg",),
    "grc1leg2": ("grc1leg2",),
    "addplot": ("addplot",),
    "sepscatter": ("sepscatter",),
    "grstyle": ("grstyle",),
    "blindschemes": ("blindschemes",),
    "scheme-burd": ("scheme-burd",),
    "scheme-lean": ("scheme-lean",),
    "schemepack": ("schemepack",),
    "cleanplots": ("cleanplots",),
    "palettes": ("colorpalette", "symbolpalette", "linepalette"),
    "colrspace": ("colrspace",),
    "heatplot": ("heatplot",),
    "spmap": ("spmap",),
    "maptile": ("maptile",),
    "shp2dta": ("shp2dta",),
    "geo2xy": ("geo2xy",),
    "vioplot": ("vioplot",),
    "violinplot": ("violinplot",),
    "catplot": ("catplot",),
    "tabplot": ("tabplot",),
    "spineplot": ("spineplot",),
    "cibar": ("cibar",),
    "ciplot": ("ciplot",),
    "eclplot": ("eclplot",),
    "stripplot": ("stripplot",),
    "distplot": ("distplot",),
    "qplot": ("qplot",),
    "cdfplot": ("cdfplot",),
    "kdens": ("kdens",),
    "akdensity": ("akdensity",),
    "mylabels": ("mylabels", "myticks", "myaxis"),
    "labutil": ("labmask", "labvarch", "labvalch", "labcopy"),
    "marginscontplot": ("marginscontplot",),
    "combomarginsplot": ("combomarginsplot",),
    "graphlog": ("graphlog",),
    # data management
    "winsor": ("winsor",),
    "winsor2": ("winsor2",),
    "egenmore": ("egenmore",),
    "egenmisc": ("egenmisc",),
    "_gwtmean": ("_gwtmean",),
    "unique": ("unique",),
    "distinct": ("distinct",),
    "carryforward": ("carryforward",),
    "tsspell": ("tsspell",),
    "tsegen": ("tsegen",),
    "mmerge": ("mmerge",),
    "rangestat": ("rangestat",),
    "rangejoin": ("rangejoin",),
    "rangerun": ("rangerun",),
    "runby": ("runby",),
    "fastxtile": ("fastxtile",),
    "xfill": ("xfill",),
    "mdesc": ("mdesc",),
    "missings": ("missings",),
    "nmissing": ("nmissing",),
    "dropmiss": ("dropmiss",),
    "mvpatterns": ("mvpatterns",),
    "sxpose": ("sxpose",),
    "rowsort": ("rowsort",),
    "rowranks": ("rowranks",),
    "savesome": ("savesome",),
    "keeporder": ("keeporder",),
    "orderalpha": ("orderalpha",),
    "sencode": ("sencode", "sdecode"),
    "renvars": ("renvars",),
    "renvarlab": ("renvarlab",),
    "labvars": ("labvars",),
    "elabel": ("elabel",),
    "labellist": ("labellist",),
    "splitvallabels": ("splitvallabels",),
    "findname": ("findname",),
    "lookfor_all": ("lookfor_all",),
    "dropvars": ("dropvars",),
    "nrow": ("nrow",),
    "tuples": ("tuples",),
    "matchit": ("matchit",),
    "reclink": ("reclink",),
    "reclink2": ("reclink2",),
    "strgroup": ("strgroup",),
    "dtalink": ("dtalink",),
    "jarowinkler": ("jarowinkler",),
    "ereplace": ("ereplace",),
    "isvar": ("isvar",),
    "confirmdir": ("confirmdir",),
    "fs": ("fs",),
    "ds3": ("ds3",),
    "filelist": ("filelist",),
    "fastcd": ("fastcd",),
    "project": ("project",),
    "cf2": ("cf2",),
    "cfout": ("cfout",),
    "charlist": ("charlist",),
    "chartab": ("chartab",),
    "seq": ("seq",),
    "sortobs": ("sortobs",),
    "shufflevar": ("shufflevar",),
    "stack2": ("stack2",),
    "sreshape": ("sreshape",),
    "tolong": ("tolong",),
    "xtpattern": ("xtpattern",),
    "xtbalance": ("xtbalance",),
    "panelstat": ("panelstat",),
    "spell": ("spell",),
    # distribution / inequality / statistics
    "fastgini": ("fastgini",),
    "ineqdeco": ("ineqdeco",),
    "ineqdec0": ("ineqdec0",),
    "povdeco": ("povdeco",),
    "poverty": ("poverty",),
    "glcurve": ("glcurve",),
    "sumdist": ("sumdist",),
    "lorenz": ("lorenz",),
    "pshare": ("pshare",),
    "duncan": ("duncan",),
    "seg": ("seg",),
    "hhi": ("hhi",),
    "hhi5": ("hhi5",),
    "entropyetc": ("entropyetc",),
    "polychoric": ("polychoric", "polychoricpca"),
    "kappaetc": ("kappaetc",),
    "corrtable": ("corrtable",),
    "corsp": ("corsp",),
    "pwcorrf": ("pwcorrf",),
    "mkcorr": ("mkcorr",),
    "collin": ("collin",),
    "whitetst": ("whitetst",),
    "bpagan": ("bpagan",),
    "moremata": ("moremata",),
    "mm_root": ("mm_root",),
    "kpss": ("kpss",),
    # zandrews: the Zivot-Andrews (1992) unit-root test with one structural break (an SSC
    # command, like kpss / clemao_io beside it).
    "zandrews": ("zandrews",),
    "clemao_io": ("clemao1", "clemao2", "clemio1", "clemio2"),
    "hprescott": ("hprescott",),
    "bkfilter": ("bkfilter",),
    "cffilter": ("cffilter",),
    "gphudak": ("gphudak",),
    "modlpr": ("modlpr",),
    "roblpr": ("roblpr",),
    "lomackinlay": ("lomackinlay",),
    "actest": ("actest",),
    "bgtest": ("bgtest",),
    "durbinh": ("durbinh",),
    "archlm": ("archlm",),
    "rollreg": ("rollreg",),
    "mvsumm": ("mvsumm",),
    "mvcorr": ("mvcorr",),
    "tscollap": ("tscollap",),
    "tsmktim": ("tsmktim",),
    "xtfisher": ("xtfisher",),
    "ipshin": ("ipshin",),
    "levinlin": ("levinlin",),
    "hadrilm": ("hadrilm",),
    "nharvey": ("nharvey",),
    "madfuller": ("madfuller",),
    "xtcips": ("xtcips",),
    "xtpedroni": ("xtpedroni",),
    "metan": ("metan",),
    "metareg": ("metareg",),
    "metabias": ("metabias",),
    "metafunnel": ("metafunnel",),
    "metatrim": ("metatrim",),
    "admetan": ("admetan",),
    "ipdmetan": ("ipdmetan",),
    "mvmeta": ("mvmeta",),
    "network": ("network",),
    "stpm2": ("stpm2",),
    "stpm3": ("stpm3",),
    "merlin": ("merlin",),
    "stcompet": ("stcompet",),
    "strs": ("strs",),
    "hshaz": ("hshaz",),
    "pgmhaz8": ("pgmhaz8",),
    "ice": ("ice",),
    "mim": ("mim",),
    "hotdeck": ("hotdeck",),
    "hotdeckvar": ("hotdeckvar",),
    "powercal": ("powercal",),
    "clsampsi": ("clsampsi",),
    "sampclus": ("sampclus",),
    "simsam": ("simsam",),
    "artbin": ("artbin",),
    "artcat": ("artcat",),
    "artsurv": ("artsurv",),
    "fapara": ("fapara",),
    "paran": ("paran",),
    "alphawgt": ("alphawgt",),
    "omega": ("omega",),
    "kr20": ("kr20",),
    "loevh": ("loevh",),
    "raschtest": ("raschtest",),
    "pcmodel": ("pcmodel",),
    "openirt": ("openirt",),
    "confa": ("confa",),
    "factortest": ("factortest",),
    "mfx2": ("mfx2",),
    "margeff": ("margeff",),
    "inteff": ("inteff",),
    "inteff3": ("inteff3",),
    "fitint": ("fitint",),
    "cvauroc": ("cvauroc",),
    "diagt": ("diagt",),
    "kapci": ("kapci",),
    "concord": ("concord",),
    "baplot": ("baplot",),
    "batplot": ("batplot",),
    "midas": ("midas",),
    "metandi": ("metandi",),
    "metaprop": ("metaprop",),
    "metaprop_one": ("metaprop_one",),
    "heterogi": ("heterogi",),
    "galbr": ("galbr",),
    "labbe": ("labbe",),
    "forestplot": ("forestplot",),
    "confunnel": ("confunnel",),
    "extfunnel": ("extfunnel",),
    "metacum": ("metacum",),
    "metainf": ("metainf",),
    "metasim": ("metasim",),
    "metapow": ("metapow",),
    "metaan": ("metaan",),
    "metaeff": ("metaeff",),
    "metagen": ("metagen",),
    "metaparm": ("metaparm",),
    # geography, distance, external data
    "geodist": ("geodist",),
    "geonear": ("geonear",),
    "geoinpoly": ("geoinpoly",),
    "vincenty": ("vincenty",),
    "nearstat": ("nearstat",),
    "geocircles": ("geocircles",),
    "spgrid": ("spgrid",),
    "spkde": ("spkde",),
    "spwmatrix": ("spwmatrix",),
    "geocode": ("geocode",),
    "geocode3": ("geocode3",),
    "geocodeopen": ("geocodeopen",),
    "opencagegeo": ("opencagegeo",),
    "traveltime": ("traveltime",),
    "traveltime3": ("traveltime3",),
    "osrmtime": ("osrmtime",),
    "georoute": ("georoute",),
    "mqtime": ("mqtime",),
    "wbopendata": ("wbopendata",),
    "freduse": ("freduse",),
    "getcensus": ("getcensus",),
    "sdmxuse": ("sdmxuse",),
    "eurostatuse": ("eurostatuse",),
    "dbnomics": ("dbnomics",),
    "qog": ("qog", "qogbook"),
    "pwt": ("pwt",),
    "ipumsuse": ("ipumsuse",),
    "statastates": ("statastates",),
    "cpigen": ("cpigen",),
    "deflate": ("deflate",),
    "usespss": ("usespss",),
    "usesas": ("usesas",),
    "savasas": ("savasas",),
    "insheetjson": ("insheetjson",),
    "libjson": ("libjson",),
    "jsonio": ("jsonio",),
    "readhtml": ("readhtml", "readhtmltable", "readhtmllist"),
    "xls2dta": ("xls2dta",),
    "xlsxtab": ("xlsxtab",),
    "excelcol": ("excelcol",),
    "rsource": ("rsource",),
    "rcall": ("rcall",),
    "matlab": ("matlab",),
    "sq": ("sqset", "sqdes", "sqtab", "sqindexplot"),
}

# Stata's OWN egen functions ([D] egen): never a requirement, whatever a table says. Kept as an
# explicit guard so that a community egen table listing one of these (std, mode, rowmedian,
# rowmiss, rowpctile ...) can never book a package and refuse on core code.
BUILTIN_EGEN_FUNCTIONS = set("""
anycount anymatch anyvalue concat count cut diff ends fill group iqr kurt mad max mdev mean median
min mode mtr pc pctile rank rowfirst rowlast rowmax rowmean rowmedian rowmin rowmiss rownonmiss
rowpctile rowsd rowtotal sd seq skew std tag total ma sum eqany neqany rsum rmean rmax rmin rsd
rmiss robs
""".split())
# Community egen functions (egen ... = fn()) -> package
EGEN_FUNCTIONS: dict[str, str] = {
    "rownvals": "egenmore", "rowsvals": "egenmore",
    "corr": "egenmore", "xtile2": "egenmore", "ntile": "egenmore",
    "record": "egenmore", "nmiss": "egenmore", "nvals": "egenmore",
    "first": "egenmore", "last": "egenmore", "lastnm": "egenmore", "firstnm": "egenmore",
    "gmean": "egenmore", "hmean": "egenmore", "semean": "egenmore", "sumoth": "egenmore",
    "rall": "egenmore", "rany": "egenmore", "rcount": "egenmore", "wtfreq": "egenmore",
    "var": "egenmore", "wpctile": "egenmore", "xtile": "egenmore", "dhms": "egenmore",
    "ewma": "egenmore", "filter": "egenmore", "bom": "egenmore", "eom": "egenmore",
    "wtmean": "_gwtmean", "group2": "egenmisc",
}

# Stata's own graph schemes (never a package)
BUILTIN_SCHEMES = {"s2color", "s2mono", "s1color", "s1mono", "s1rcolor", "s2manual", "s2gcolor",
                   "s2gmanual", "s1manual", "economist", "sj", "stcolor", "stcolor_alt",
                   "stgcolor", "stgcolor_alt", "stsj", "stmono1", "stmono2"}
# Community scheme name -> package
SCHEME_PACKAGES = {
    "burd": "scheme-burd", "burd3": "scheme-burd", "burd4": "scheme-burd", "burd5": "scheme-burd",
    "burd6": "scheme-burd", "burd7": "scheme-burd", "burd8": "scheme-burd", "burd9": "scheme-burd",
    "burd10": "scheme-burd", "burd11": "scheme-burd",
    "plotplain": "blindschemes", "plotplainblind": "blindschemes", "plottig": "blindschemes",
    "plottigblind": "blindschemes",
    "lean1": "scheme-lean", "lean2": "scheme-lean",
    "cleanplots": "cleanplots",
    "white_tableau": "schemepack", "black_tableau": "schemepack", "white_jet": "schemepack",
    "black_jet": "schemepack", "white_viridis": "schemepack", "white_hue": "schemepack",
    "white_cividis": "schemepack", "white_ptol": "schemepack", "white_brbg": "schemepack",
    "tab1": "schemepack", "tab2": "schemepack", "tab3": "schemepack",
    "modern": "scheme-modern", "uncluttered": "uncluttered", "tufte": "scheme-tufte",
    "mrc": "scheme_mrc", "rbn1mono": "scheme-rbn1mono", "rbn2coln": "scheme-rbn2coln",
}

# Stata's own commands (and their usual abbreviations) -- kept out of the `unrecognised` report
# so that list shows only tokens that are neither a known package command nor core Stata. Not
# exhaustive by design (it only prunes noise; it never decides a requirement). The underscore names (_rmcoll,
# _rmdcoll, _ms_findomitted, ...) are Stata programmer command names, listed by name only so they are not reported.
BUILTIN_STATA_COMMANDS = set("""
about adjust ado adopath anova append args assert bcal bitest bootstrap br break browse by bys bysort
c capture cap cd char chdir ci cii clear clist clogit cloglog close cluster cmdlog cnsreg codebook
collapse compare compress confirm constraint contract copy cor corr correlate count cox cross cscript
ct ctset cumul d datasignature de decode define delimit des describe dir discard display di dis do doedit
drop ds dstdize duplicates dydx e ed edit egen else en encode end erase ereturn est estat estimates
exit expand export fdause fdasave file fillin findfile findit for forvalues foreach form format frame
frames fvexpand fvset g ge gen generate gettoken gl glm global gmm gnbreg gr graph gsem gsort h hausman
heckman help hist histogram icd if import infile infix inlist input ins insheet inspect ivprobit ivregress
ivtobit jackknife joinby keep kdensity l la lab label levelsof lincom list ln local log logistic logit
lookfor loneway lowess lpoly lrtest ls m ma macro makecns manova margins marginsplot mark markout marksample
mat matrix mean median merge mfx mi mkdir ml mlogit more mprobit mvreg n nbreg net nl nlcom nlogit nlsur
noi noisily note notes numlabel numlist odbc ologit oprobit order outfile outsheet parse pause pctile
permute plot poisson post postclose postfile postutil predict predictnl preserve probit prog program prtest
pwcorr pwd q qreg quietly qui query r ranksum rcof recast recode reg regress rename renpfix replace reshape
restore ret return reg3 rmdir rm rmsg robvar rolling rreg run sample save saveold scalar sca scatter
scobit search separate serrbar set sh shell signrank simulate sktest sleep slogit sort spearman split
sqreg sret sreturn ssc st stata statsby stcox stcurve stdes streg sts stset stsplit stsum su sum summ
summarize sunflower svmat svy svyset sw swilk symmetry syntax sysdir sysuse ta tab tab1 tab2 table
tabdisp tabi tabstat tabulate te tempfile tempname tempvar test testnl tobit token tokenize total translate
treatreg truncreg tsappend tsfill tsline tsreport tsrevar tsset tssmooth ttest ttesti twoway type u
unab unabcmd update use var varbasic vec version vwls w webuse which while wntestb x xcorr xi xt xtabond
xtcloglog xtdata xtdes xtdescribe xtdpd xtfrontier xtgee xtgls xthtaylor xtintreg xtivreg xtline xtlogit
xtmixed xtmelogit xtmepoisson xtnbreg xtpcse xtpoisson xtprobit xtrc xtreg xtregar xtset xtsum xttab
xttobit xtunitroot zip zinb putexcel putdocx putpdf python frlink frget fralias frput frval fcast irf
esize etable dtable collect mkspline fp mfp mvtest pca factor rotate score screeplot loadingplot canon
alpha tabodds mhodds kwallis runtest prtesti bitesti sampsi power mata timer xtile _pctile centile ameans
eret tw line area bar connected dropline function lfit lfitci qfit qfitci lpolyci fpfit fpfitci rarea rbar
rcap rcapsym rconnected rline rscatter rspike spike pcarrow pcspike pccapsym pcscatter pci pcarrowi tsrline
mband mspline mkmat sortpreserve rmcoll _rmcoll _rmdcoll tsunab fvunab fvrevar _ms_findomitted
nlogitgen nlogittree churdle cpoisson fracreg betareg tpoisson ivpoisson intreg hetprobit hetregress
heckprobit heckoprobit biprobit mlogit_ asclogit asmprobit asroprobit cmclogit cmmixlogit cmmprobit
cmset xtheckman xtstreg xteregress eregress eprobit eoprobit eintreg didregress xtdidregress
teffects stteffects telasso lasso elasticnet sqrtlasso dsregress dslogit dspoisson poregress
poivregress xporegress xpoivregress xpologit xpopoisson bayes bayesmh bayesstats bayesgraph
arima arch dfactor dfuller pperron mswitch ucm sspace threshold vargranger varlmar varnorm varsoc
varstable vecrank veclmar vecnorm vecstable fcast_compute irf_create xtcointtest xtunitroot_ xthdidregress
meglm melogit meprobit mepoisson menbreg meologit meoprobit mestreg mecloglog mixed metobit meintreg
sem gsem_ estat_ predict_ margins_ contrast pwcompare pwmean lincom_ nlcom_ testparm boxcox cusum
qc sunflower_ pkexamine pkcollapse pksumm pkshape pkcross pkequiv ivfvset icc_ kappa kap
areg suest sureg newey prais ivreg oneway destring tostring isid matlist bsample bstat proportion
ratio xtologit xtoprobit xtdpdsys xttrans xteintreg xteprobit xteoprobit corrgram ac pac wntestq
cumsp pergram psdensity dfgls svar varwle arfima mgarch dvech forecast xtvar hettest vif
ovtest linktest imtest dfbeta rvfplot rvpplot avplot avplots cprplot acprplot lvr2plot dwstat
bgodfrey durbina szroeter filefilter unzipfile zipfile winexec checksum cf cls include continue
error _return unicode adoupdate forv forval mvencode mvdecode clonevar xpose stack expandcl
snapshot dyndoc dyntext markdown jdbc xmluse xmlsave iqreg bsqreg eivreg hetprob hetoprobit
ziologit zioprobit tnbreg heckpoisson etregress etpoisson eteffects frontier mlexp irt fmm menl
meta ciwidth rologit cmxtmixlogit cmrologit cmroprobit ltable stcrreg stir strate stptime
stdescribe stphplot stcoxkm logrank cs cc ir mcc csi cci iri mcci sdtest sdtesti signtest rocfit
roctab roccomp rocreg lroc lsens lstat exlogistic expoisson mds ca mca discrim candisc orthog
orthpoly nptrend ladder gladder qladder fracpoly fracgen sfrancia bcskew0 lnskew0 grmeanby
spikeplot dotplot stem pchart pchi qchi pnorm qnorm symplot quantile diagplot lv hsearch
hdidregress spset spregress spxtregress spivregress spmatrix spshape2dta spbalance spcompress
spdistance spgenerate grmap cvplot lassocoef lassoknots lassoinfo lassoselect lassogof
misstable tsfilter icc drawnorm corr2data dataex labelbook uselabel move aorder scatteri
binreg blogit bprobit glogit gprobit ktau tetrachoric pcorr hotelling clustermat pcamat
factormat rotatemat stjoin stgen stbase stfill stvary sttocc sttoct snapspan stintreg stmh
stmc stci view viewsource profiler memory creturn
""".split())

# Stata prefix words dropped before reading the command token
_STATA_PREFIX_WORDS = {"quietly", "qui", "quie", "quiet", "capture", "cap", "capt", "captu",
                       "captur", "noisily", "noi", "nois", "noisi", "noisil"}
# Prefix commands of the form `<word> [...]: <command>`
_STATA_COLON_PREFIX = re.compile(
    r"^(?:by|bys|bysort|xi|svy|bootstrap|bs|bstrap|jackknife|jknife|permute|simulate|statsby|"
    r"rolling|nestreg|stepwise|sw|fp|mfp|mi\s+estimate|mi\s+est|version\s+[\d.]+|"
    r"fracpoly|xtset|tsset|sort)\b[^:\"]*:\s*", re.I)

_SSC_INSTALL = re.compile(r"^(?:ssc|adoupdate)\s+(?:install|inst|ins|i)\s+([A-Za-z0-9_\-.]+)", re.I)
_NET_INSTALL = re.compile(r"^net\s+(?:install|ins|inst|get)\s+([A-Za-z0-9_\-.]+)(.*)$", re.I)
_NET_FROM = re.compile(r"^net\s+from\s+(\S+)", re.I)
_GITHUB_INSTALL = re.compile(r"^github\s+install\s+([A-Za-z0-9_\-./]+)", re.I)
_WHICH = re.compile(r"^which\s+([A-Za-z0-9_\-.]+)", re.I)
_SET_SCHEME = re.compile(r"^set\s+scheme\s+([A-Za-z0-9_\-]+)", re.I)
_EGEN = re.compile(r"^egen\b[^=]*=\s*([A-Za-z_][A-Za-z0-9_]*)\s*\(", re.I)
_PROGRAM_DEFINE = re.compile(r"^pr(?:o|og|ogr|ogra|ogram)?\s+(?:de(?:f|fi|fin|fine)?\s+)?"
                             r"([A-Za-z_][A-Za-z0-9_]*)", re.I)
_ADOPATH = re.compile(r"^(?:adopath\s+\+\+?|sysdir\s+set\s+(?:PLUS|PERSONAL|SITE|OLDPLACE))\s*"
                      r"\"?([^\"\s]+)\"?", re.I)
_MM_CALL = re.compile(r"\bmm_[a-z_0-9]+\s*\(")
_FROM_OPT = re.compile(r"from\s*\(\s*\"?([^\")]+?)\"?\s*\)", re.I)
_ADO_HEADER = re.compile(r"^\*!\s*(.+)$")
_ADO_VERSION = re.compile(r"(?:version\s+)?(\d+(?:\.\d+){0,3}[a-z]?)", re.I)
_ADO_DATE = re.compile(r"\b(\d{1,2})\s*([A-Za-z]{3})\s*(\d{4})\b")
_MONTHS = {m: i for i, m in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


# ----------------------------------------------------------------------------------------------
# Generic helpers
# ----------------------------------------------------------------------------------------------
def _utcnow():
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_text(path, limit=None):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(limit) if limit else fh.read()
    except OSError:
        return ""


def _walk_files(root, exts, files_from=None):
    """Yield files under root with the given extensions (case-insensitive); skips SKIP_DIRS.
    files_from: an explicit list of paths overrides the walk (the caller's own inventory)."""
    exts = tuple(e.lower() for e in exts)
    if files_from is not None:
        for p in files_from:
            if p.lower().endswith(exts):
                yield p
        return
    for r, dirs, fs in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for f in sorted(fs):
            if f.lower().endswith(exts):
                yield os.path.join(r, f)


def _rel(path, root):
    try:
        return os.path.relpath(path, root)
    except ValueError:
        return path


# the env fields of the environment checks that list host directories or files
_ENV_PATH_LISTS = ("adopath_dirs", "lib_dirs", "pkg_dirs", "manifests")


def _within(path, top):
    """True when the absolute, normalised path is top itself or lies under it."""
    try:
        return os.path.commonpath([path, top]) == top
    except ValueError:                       # another drive, or an absolute path beside a relative one
        return False


def _report_path(path, root, home=None):
    """A host path as the report writes it, so that the report names no absolute path of the host: a path under
    the case root relative to the root, a path under the home directory as ~/..., any other path as
    <path>/<basename> (nbrun's form for a path in a traceback). A relative path is read from the current
    directory, as the checks read it; a value with no directory part (an interpreter left for PATH to find, the
    label 'octave pkg list') names no place and is written as it is."""
    if not path or not isinstance(path, str):
        return path
    if not os.path.isabs(path):
        if not os.path.dirname(path):
            return path
        path = os.path.abspath(path)
    path = os.path.normpath(path)
    root = os.path.normpath(os.path.abspath(root))
    if os.path.dirname(root) != root and _within(path, root):
        return os.path.relpath(path, root)
    home = os.path.normpath(os.path.abspath(os.path.expanduser("~") if home is None else home))
    if os.path.dirname(home) != home and _within(path, home):
        rel = os.path.relpath(path, home)
        return "~" if rel == os.curdir else os.path.join("~", rel)
    return "<path>/" + os.path.basename(path)


class Requirement:
    """One package requirement of one engine, with evidence and (later) its check and pin."""
    __slots__ = ("engine", "package", "commands", "source", "source_url", "evidence",
                 "deposit_installs", "status", "found_at", "installed_version", "vintage",
                 "install_line", "note", "optional")

    def __init__(self, engine, package, commands=(), source="", source_url=""):
        self.engine = engine
        self.package = package
        self.commands = list(commands)
        self.source = source
        self.source_url = source_url
        self.evidence = []          # (relpath, line, kind, text)
        self.deposit_installs = False
        self.status = "unchecked"   # shipped | present | base | missing | missing-optional |
        #                             unknown-env | unchecked
        self.found_at = ""
        self.installed_version = ""
        self.vintage = {"kind": "unknown", "value": "unknown"}
        self.install_line = ""
        self.note = ""
        self.optional = False       # True when EVERY evidence line is guarded (python: an import
        #                             inside try/except ImportError); one unguarded use clears it

    def add(self, rel, line, kind, text, cmd=None, guarded=False):
        if guarded and not self.evidence:
            self.optional = True
        elif not guarded:
            self.optional = False
        if len(self.evidence) < 200:
            self.evidence.append((rel, line, kind, text.strip()[:160]))
        if cmd and cmd not in self.commands:
            self.commands.append(cmd)

    def to_dict(self):
        return {
            "engine": self.engine, "package": self.package, "commands": sorted(self.commands),
            "source": self.source, "source_url": self.source_url, "optional": self.optional,
            "deposit_installs": self.deposit_installs, "status": self.status,
            "found_at": self.found_at, "installed_version": self.installed_version,
            "vintage": self.vintage, "install_line": self.install_line, "note": self.note,
            "evidence": [{"file": f, "line": ln, "kind": k, "text": t}
                         for (f, ln, k, t) in self.evidence],
        }


class EngineScan:
    def __init__(self, engine):
        self.engine = engine
        self.files = []                  # relpaths scanned
        self.reqs: dict[str, Requirement] = {}
        self.local_programs = set()      # names defined by the deposit's own code
        self.shipped = {}                # name -> (relpath, header_line)   (stata .ado / .scheme)
        self.adopaths = []               # dirs the code adds to its adopath (relpaths)
        self.unrecognised = {}           # first tokens seen that map nowhere (stata) -> count
        self.dynamic_commands = []       # (relpath, line, text); first 500 kept, all counted
        self.dynamic_total = 0
        self.lockfiles = []              # (relpath, kind, {pkg: version})
        self.env = {}                    # what the check looked at
        self.note = ""

    def req(self, package, commands=(), source="", source_url=""):
        r = self.reqs.get(package)
        if r is None:
            r = Requirement(self.engine, package, commands, source, source_url)
            self.reqs[package] = r
        else:
            for c in commands:
                if c not in r.commands:
                    r.commands.append(c)
            if source and not r.source:
                r.source = source
            if source_url and not r.source_url:
                r.source_url = source_url
        return r


# ----------------------------------------------------------------------------------------------
# Stata
# ----------------------------------------------------------------------------------------------
def stata_logical_lines(text):
    """Yield (lineno, logical_line) with comments removed and `///` continuations joined.
    Handles `*` comment lines, `//` trailing comments (outside quotes), `/* ... */` blocks
    (possibly spanning lines) and `#delimit ;` mode. Mata blocks are yielded as-is (the caller
    looks for mm_ calls in them)."""
    lines = text.splitlines()
    in_block = False
    delim_semicolon = False
    buf, buf_start = [], None
    i = 0
    n = len(lines)
    while i < n:
        raw = lines[i]
        i += 1
        s = raw
        out = []
        j = 0
        in_q = False
        while j < len(s):
            c = s[j]
            if in_block:
                k = s.find("*/", j)
                if k < 0:
                    j = len(s)
                    break
                in_block = False
                j = k + 2
                continue
            if c == '"':
                in_q = not in_q
                out.append(c)
                j += 1
                continue
            if not in_q and s.startswith("/*", j):
                in_block = True
                j += 2
                continue
            if not in_q and s.startswith("//", j):
                if s.startswith("///", j):
                    out.append(" \0CONT\0")
                break
            out.append(c)
            j += 1
        piece = "".join(out)
        stripped = piece.strip()
        if not buf and stripped.startswith("*") and not stripped.startswith("*!"):
            # a `*` comment line; under `#delimit ;` the comment runs to the next `;`
            if delim_semicolon:
                while ";" not in piece and i < n:
                    piece = lines[i]
                    i += 1
            continue
        cont = piece.endswith("\0CONT\0")
        piece = piece.replace("\0CONT\0", " ")
        if buf_start is None:
            buf_start = i
        buf.append(piece)
        if cont:
            continue
        logical = " ".join(b.strip() for b in buf)
        buf, start = [], buf_start
        buf_start = None
        m = re.match(r"^\s*#delimit\s*(;|cr)?", logical, re.I)
        if m:
            delim_semicolon = (m.group(1) == ";")
            continue
        if delim_semicolon:
            # accumulate until a `;` ends the statement
            parts = [logical]
            while ";" not in logical and i < n:
                nxt = lines[i]
                i += 1
                logical = nxt
                parts.append(nxt)
            joined = " ".join(parts)
            for stmt in joined.split(";"):
                stmt = stmt.strip()
                if stmt:
                    yield start, stmt
            continue
        logical = logical.strip()
        if logical:
            yield start, logical


def _stata_strip_prefixes(line):
    """Drop `quietly`/`capture`/`noisily` and `by ...:`/`xi:`/`svy:` prefixes; return the command
    part (may be empty)."""
    s = line.strip()
    for _ in range(6):
        changed = False
        toks = s.split(None, 1)
        if not toks:
            return ""
        head = toks[0].rstrip(":").lower()
        if head in _STATA_PREFIX_WORDS:
            s = toks[1] if len(toks) > 1 else ""
            changed = True
            continue
        m = _STATA_COLON_PREFIX.match(s)
        if m and not s.lower().startswith(("sort ", "xtset ", "tsset ")):
            s = s[m.end():]
            changed = True
            continue
        if not changed:
            break
    return s.strip()


def _first_token(cmdline):
    toks = cmdline.split()
    if not toks:
        return ""
    t = toks[0].rstrip(",:")
    return t


def _parse_ado_header(path):
    """Return (header_text, version, date_iso) from an .ado's `*!` first lines."""
    text = _read_text(path, 4000)
    header, version, date_iso = "", "", ""
    for ln in text.splitlines()[:12]:
        m = _ADO_HEADER.match(ln.strip())
        if not m:
            continue
        h = m.group(1).strip()
        if not header:
            header = h
        if not version:
            mv = re.search(r"\b(?:v(?:ersion)?\s*)?(\d+\.\d+(?:\.\d+)*[a-z]?)\b", h, re.I)
            if mv:
                version = mv.group(1)
        if not date_iso:
            md = _ADO_DATE.search(h)
            if md:
                mon = _MONTHS.get(md.group(2).lower()[:3])
                if mon:
                    date_iso = "%s-%02d-%02d" % (md.group(3), mon, int(md.group(1)))
    return header, version, date_iso


def _parse_pkg(path):
    """Return (description, distribution_date_iso, [files]) from a Stata .pkg file
    (`d` description lines incl. `d Distribution-Date: YYYYMMDD`; `F` file lines)."""
    desc, dist, files = "", "", []
    for ln in _read_text(path, 20000).splitlines():
        s = ln.strip()
        if s.startswith("d "):
            body = s[2:].strip()
            m = re.match(r"Distribution-Date:\s*(\d{4})(\d{2})(\d{2})", body, re.I)
            if m:
                dist = "%s-%s-%s" % m.groups()
            elif not desc and body:
                desc = body
        elif s.startswith(("F ", "f ")):
            files.append(s[2:].strip())
    return desc, dist, files


def scan_stata(root, files=None, known_packages=None):
    """Derive the Stata requirements of the code under root (or of `files`)."""
    known = dict(KNOWN_STATA_PACKAGES)
    if known_packages:
        known.update(known_packages)
    cmd2pkg = {}
    for pkg, cmds in known.items():
        for c in cmds:
            cmd2pkg.setdefault(c.lower(), pkg)
    es = EngineScan("stata")
    all_files = list(_walk_files(root, STATA_EXT + (".scheme", ".mlib", ".sthlp", ".pkg"),
                                 files))
    # 1. what the deposit ships / defines
    for p in all_files:
        rel = _rel(p, root)
        low = p.lower()
        base = os.path.basename(p)
        stem = os.path.splitext(base)[0]
        if low.endswith(".ado"):
            header, ver, dt = _parse_ado_header(p)
            es.shipped[stem.lower()] = (rel, header, ver, dt)
        elif low.endswith(".scheme") and stem.lower().startswith("scheme-"):
            es.shipped[stem.lower()] = (rel, "", "", "")
        elif low.endswith(".pkg"):
            desc, dist, pkg_files = _parse_pkg(p)
            # a shipped .pkg = the deposit carries the package itself (its `net install X,
            # from(<tree>)` is a local install, not a download); Distribution-Date is its vintage
            es.shipped["pkg:" + stem.lower()] = (rel, ("pkg: " + desc) if desc else "pkg", "", dist)
    # 2. derive from the do/ado/mata files
    for p in all_files:
        low = p.lower()
        if not low.endswith(STATA_EXT):
            continue
        rel = _rel(p, root)
        es.files.append(rel)
        text = _read_text(p)
        in_mata = False
        macros = {}                 # local/global NAME -> literal tokens
        loopvars = {}               # foreach VAR -> literal tokens
        for lineno, logical in stata_logical_lines(text):
            if _MM_CALL.search(logical):
                r = es.req("moremata", ("moremata",), "ssc")
                r.add(rel, lineno, "mata-call", logical)
            if in_mata:
                if re.match(r"^\s*end\s*$", logical):
                    in_mata = False
                continue
            cmdline = _stata_strip_prefixes(logical)
            if not cmdline:
                continue
            if re.match(r"^mata\s*:?\s*$", cmdline):
                in_mata = True
                continue
            if cmdline.startswith("`") or cmdline.startswith("$"):
                es.dynamic_total += 1
                if len(es.dynamic_commands) < 500:
                    es.dynamic_commands.append((rel, lineno, logical[:120]))
                continue
            mm_ = re.match(r"^(local|global)\s+([A-Za-z_]\w*)\s+(.*)$", cmdline)
            if mm_ and not re.match(r"^\s*=", mm_.group(3)):
                macros[mm_.group(2)] = re.findall(r"[A-Za-z0-9_.\-]+", mm_.group(3).strip('"'))
            mf_ = re.match(r"^foreach\s+([A-Za-z_]\w*)\s+(in|of\s+(?:local|global|"
                           r"varlist|newlist|numlist))\s+(.*?)\s*\{?\s*$", cmdline)
            if mf_:
                body = mf_.group(3)
                if mf_.group(2).startswith("of local") or mf_.group(2).startswith("of global"):
                    loopvars[mf_.group(1)] = macros.get(body.strip(), [])
                elif mf_.group(2) == "in":
                    # `foreach p in "`list'"` / `foreach p in $list`: expand the macro first
                    body = re.sub(r"`(\w+)'|\$\{(\w+)\}|\$(\w+)",
                                  lambda m: " ".join(macros.get(m.group(1) or m.group(2) or
                                                                m.group(3), [])), body)
                    loopvars[mf_.group(1)] = re.findall(r"[A-Za-z0-9_.\-]+", body.strip('"'))
            # `if <cond> ssc install X` / `if _rc net install X ...` -- the conditional-install idiom
            mi_ = re.match(r"^if\b.*?\b((?:ssc|net|github)\s+(?:install|inst|ins|i|get|from)\b.*)$",
                           cmdline, re.I)
            if mi_:
                cmdline = mi_.group(1)
            # install targets written as a macro: expand from the enclosing foreach / local
            mx_ = re.match(r"^((?:ssc|net)\s+(?:install|inst|ins|i|get))\s+(?:`(\w+)'|\$\{?(\w+)\}?)"
                           r"(.*)$", cmdline, re.I)
            if mx_:
                var = mx_.group(2) or mx_.group(3)
                names = loopvars.get(var) or macros.get(var) or []
                if not names:
                    es.dynamic_total += 1
                    if len(es.dynamic_commands) < 500:
                        es.dynamic_commands.append((rel, lineno, logical[:120]))
                    continue
                for nm in names:
                    pkg = nm.lower()
                    src = "ssc" if cmdline.lower().startswith("ssc") else "net"
                    r = es.req(pkg, known.get(pkg, (pkg,)), src)
                    r.deposit_installs = True
                    r.add(rel, lineno, "%s-install (foreach/local)" % src, logical)
                continue
            m = _PROGRAM_DEFINE.match(cmdline)
            if m and re.match(r"^pr(?:o|og|ogr|ogra|ogram)?\s", cmdline, re.I) and \
                    m.group(1).lower() not in ("drop", "list", "dir", "define"):
                if low.endswith(".do"):      # a .ado's own define is `shipped`, not local
                    es.local_programs.add(m.group(1).lower())
                continue
            m = _SSC_INSTALL.match(cmdline)
            if m:
                pkg = m.group(1).lower()
                r = es.req(pkg, known.get(pkg, (pkg,)), "ssc")
                r.deposit_installs = True
                r.add(rel, lineno, "ssc-install", logical)
                continue
            m = _NET_FROM.match(cmdline)
            if m:
                es.env.setdefault("net_from", []).append(m.group(1))
                continue
            m = _NET_INSTALL.match(cmdline)
            if m:
                pkg = m.group(1).lower()
                url = ""
                mo = _FROM_OPT.search(m.group(2) or "")
                if mo:
                    url = mo.group(1)
                elif es.env.get("net_from"):
                    url = es.env["net_from"][-1]
                src = "ssc" if ("fmwww.bc.edu/repec/bocode" in url.lower()) else "net"
                r = es.req(pkg, known.get(pkg, (pkg,)), src, url)
                r.deposit_installs = True
                r.add(rel, lineno, "net-install", logical)
                continue
            m = _GITHUB_INSTALL.match(cmdline)
            if m:
                repo = m.group(1)
                pkg = repo.split("/")[-1].lower()
                r = es.req(pkg, known.get(pkg, (pkg,)), "github", "https://github.com/" + repo)
                r.deposit_installs = True
                r.add(rel, lineno, "github-install", logical)
                continue
            m = _ADOPATH.match(cmdline)
            if m:
                es.adopaths.append(m.group(1))
                continue
            m = _WHICH.match(cmdline)
            if m:
                c = m.group(1).lower()
                # `which` on core Stata, on a program the deposit defines (in this file or a
                # later one -- see the end-of-scan sweep) or on a shipped .ado is not a package
                if c in es.local_programs or c in BUILTIN_STATA_COMMANDS or c in es.shipped \
                        or not re.match(r"^[a-z_][a-z0-9_]*$", c):
                    continue
                pkg = cmd2pkg.get(c)
                if pkg:
                    r = es.req(pkg, known[pkg], "ssc")
                    r.add(rel, lineno, "which", logical, cmd=c)
                else:
                    # not in the community table: the same contract as a command token -- listed
                    # in the report under `unrecognised`, never booked from `which` alone (the
                    # deposit's own install line books it): BUILTIN_STATA_COMMANDS only prunes
                    # noise, so booking ANY such name would refuse on `cap which <core command
                    # outside the noise table>`.
                    es.unrecognised[c] = es.unrecognised.get(c, 0) + 1
                continue
            m = _SET_SCHEME.match(cmdline)
            if m:
                sch = m.group(1).lower()
                if sch not in BUILTIN_SCHEMES:
                    pkg = SCHEME_PACKAGES.get(sch, "scheme:" + sch)
                    r = es.req(pkg, ("scheme-" + sch,), "ssc" if sch in SCHEME_PACKAGES else "")
                    r.add(rel, lineno, "set-scheme", logical, cmd="scheme-" + sch)
                    if pkg.startswith("scheme:"):
                        r.note = "scheme not on the builtin list and not in SCHEME_PACKAGES; " \
                                 "package name unknown"
                continue
            m = _EGEN.match(cmdline)
            if m:
                fn = m.group(1).lower()
                pkg = None if fn in BUILTIN_EGEN_FUNCTIONS else EGEN_FUNCTIONS.get(fn)
                if pkg:
                    r = es.req(pkg, known.get(pkg, (pkg,)), "ssc")
                    r.add(rel, lineno, "egen-function", logical, cmd="_g" + fn)
                continue
            tok = _first_token(cmdline).lower()
            if not tok or not re.match(r"^[a-z_][a-z0-9_]*$", tok):
                continue
            if tok in es.local_programs:
                continue
            pkg = cmd2pkg.get(tok)
            if pkg:
                r = es.req(pkg, known[pkg], "ssc")
                r.add(rel, lineno, "command", logical, cmd=tok)
            elif tok in es.shipped:
                es.req(tok, (tok,), "shipped").add(rel, lineno, "shipped-command", logical,
                                                   cmd=tok)
            elif tok not in BUILTIN_STATA_COMMANDS:
                es.unrecognised[tok] = es.unrecognised.get(tok, 0) + 1
    # end-of-scan sweep: a `which X` seen before the file that `program define`s X (or before
    # the shipped .ado was listed) is not a requirement; drop which-only entries that resolved
    for name in [k for k, r in es.reqs.items()
                 if all(ev[2] == "which" for ev in r.evidence)
                 and any(c in es.local_programs or c in es.shipped for c in r.commands + [k])]:
        del es.reqs[name]
    for name in [k for k in es.unrecognised if k in es.local_programs or k in es.shipped]:
        del es.unrecognised[name]
    return es


# ----------------------------------------------------------------------------------------------
# R
# ----------------------------------------------------------------------------------------------
R_BASE = {"base", "stats", "utils", "graphics", "grDevices", "methods", "datasets", "tools",
          "parallel", "compiler", "grid", "splines", "stats4", "tcltk"}
_R_LIB = re.compile(r"\b(?:library|require|requireNamespace|loadNamespace)\s*\(\s*"
                    r"[\"']?([A-Za-z][A-Za-z0-9._]*)[\"']?")
_R_PLOAD = re.compile(r"\b(?:pacman::)?p_load\s*\(([^)]*)\)")
_R_NS = re.compile(r"(?<![A-Za-z0-9._])([A-Za-z][A-Za-z0-9._]*):{2,3}[A-Za-z._]")
_R_INSTALL = re.compile(r"\binstall\.packages\s*\(\s*(?:c\s*\()?([^)]*)\)?")
_R_GITHUB = re.compile(r"\b(?:remotes|devtools|pak)::(?:install_github|pkg_install)\s*\(\s*"
                       r"[\"']([^\"']+)[\"']")
_R_COMMENT = re.compile(r"(^|[^\"'])#.*$")


def _r_strip_comment(line):
    out, in_q = [], None
    for c in line:
        if in_q:
            out.append(c)
            if c == in_q:
                in_q = None
            continue
        if c in ("'", '"'):
            in_q = c
            out.append(c)
            continue
        if c == "#":
            break
        out.append(c)
    return "".join(out)


_R_CHAR_ONLY = re.compile(r"character\.only\s*=\s*T(?:RUE)?\b")
_R_APPLY_LIB = re.compile(r"\b(?:lapply|sapply|vapply|purrr::walk|purrr::map|walk|map|for)\s*\(\s*"
                          r"(?:\w+\s+in\s+)?([A-Za-z.][A-Za-z0-9._]*)\s*[,)].{0,80}?"
                          r"\b(?:library|require|requireNamespace)\b")


def _r_vector_literal(text, var):
    """The package names a variable holds when it is assigned a string vector literal anywhere
    in the file (`pkgs <- c("a", "b")`, `pkgs = "a"`); [] when it is not literal."""
    pat = re.compile(r"(?m)^\s*%s\s*(?:<-|=)\s*(c\s*\(([^)]*)\)|[\"']([A-Za-z][A-Za-z0-9._]*)[\"'])"
                     % re.escape(var))
    names = []
    for m in pat.finditer(text):
        body = m.group(2) if m.group(2) is not None else '"%s"' % m.group(3)
        names += re.findall(r"[\"']([A-Za-z][A-Za-z0-9._]*)[\"']", body)
    return names


def scan_r(root, files=None):
    es = EngineScan("r")
    for p in _walk_files(root, R_EXT, files):
        rel = _rel(p, root)
        es.files.append(rel)
        text = _read_text(p)
        for lineno, raw in enumerate(text.splitlines(), 1):
            line = _r_strip_comment(raw)
            if not line.strip():
                continue
            # `library(p, character.only = TRUE)` / `lapply(pkgs, library, character.only=TRUE)`:
            # the argument is a VARIABLE, never a package name; expand it from the file's own
            # literal assignment (`pkgs <- c("a", "b")`) or list the line as dynamic
            dyn_vars = []
            if _R_CHAR_ONLY.search(line):
                for m in _R_LIB.finditer(line):
                    dyn_vars.append(m.group(1))
                for m in _R_APPLY_LIB.finditer(line):
                    dyn_vars.append(m.group(1))
                expanded = False
                for var in dyn_vars:
                    for name in _r_vector_literal(text, var):
                        expanded = True
                        es.req(name, (name,), "cran").add(rel, lineno, "library (via %s)" % var,
                                                          raw)
                if not expanded:
                    es.dynamic_total += 1
                    if len(es.dynamic_commands) < 500:
                        es.dynamic_commands.append((rel, lineno, raw[:120]))
                continue
            for m in _R_LIB.finditer(line):
                es.req(m.group(1), (m.group(1),), "cran").add(rel, lineno, "library", raw)
            for m in _R_PLOAD.finditer(line):
                body = m.group(1)
                mc = re.match(r"\s*char\s*=\s*([A-Za-z.][A-Za-z0-9._]*)", body)
                if mc:                      # p_load(char = pkgs): a variable, expand or list
                    names = _r_vector_literal(text, mc.group(1))
                    for name in names:
                        es.req(name, (name,), "cran").add(rel, lineno, "p_load (via %s)"
                                                          % mc.group(1), raw)
                    if not names:
                        es.dynamic_total += 1
                        if len(es.dynamic_commands) < 500:
                            es.dynamic_commands.append((rel, lineno, raw[:120]))
                else:
                    for name in re.findall(r"[A-Za-z][A-Za-z0-9._]*", body):
                        if name not in ("character", "only", "c", "TRUE", "FALSE", "install",
                                        "update", "char", "T", "F"):
                            es.req(name, (name,), "cran").add(rel, lineno, "p_load", raw)
                es.req("pacman", ("pacman",), "cran").add(rel, lineno, "p_load", raw)
            for m in _R_NS.finditer(line):
                es.req(m.group(1), (m.group(1),), "cran").add(rel, lineno, "namespace", raw)
            for m in _R_INSTALL.finditer(line):
                for name in re.findall(r"[\"']([A-Za-z][A-Za-z0-9._]*)[\"']", m.group(1)):
                    r = es.req(name, (name,), "cran")
                    r.deposit_installs = True
                    r.add(rel, lineno, "install.packages", raw)
            for m in _R_GITHUB.finditer(line):
                repo = m.group(1)
                name = repo.split("/")[-1].split("@")[0]
                r = es.req(name, (name,), "github", "https://github.com/" + repo.split("@")[0])
                r.deposit_installs = True
                r.add(rel, lineno, "install_github", raw)
    for r in es.reqs.values():
        if r.package in R_BASE:
            r.status = "base"
    # vintage records the deposit ships: renv.lock / packrat.lock / an R environment transcript
    for p in _walk_files(root, (".lock", ".txt", ".log", ".md", ".rout", ".out"), files):
        base = os.path.basename(p).lower()
        rel = _rel(p, root)
        if base == "renv.lock":
            try:
                d = json.loads(_read_text(p))
                vers = {k: v.get("Version", "") for k, v in d.get("Packages", {}).items()}
                es.lockfiles.append((rel, "renv.lock", vers))
            except (ValueError, AttributeError):
                pass
        elif base == "packrat.lock":
            vers, cur = {}, None
            for ln in _read_text(p).splitlines():
                if ln.startswith("Package:"):
                    cur = ln.split(":", 1)[1].strip()
                elif ln.startswith("Version:") and cur:
                    vers[cur] = ln.split(":", 1)[1].strip()
            es.lockfiles.append((rel, "packrat.lock", vers))
        else:
            txt = _read_text(p, 200000)
            if "attached base packages" in txt or "other attached packages" in txt:
                vers = {}
                seg = txt.split("other attached packages", 1)[-1]
                for m in re.finditer(r"\b([A-Za-z][A-Za-z0-9.]+)_(\d[\w.\-]*)", seg):
                    vers.setdefault(m.group(1), m.group(2))
                if vers:
                    es.lockfiles.append((rel, "sessionInfo", vers))
    return es


# ----------------------------------------------------------------------------------------------
# Python
# ----------------------------------------------------------------------------------------------
MODULE_TO_DIST = {
    "sklearn": "scikit-learn", "cv2": "opencv-python", "PIL": "Pillow", "yaml": "PyYAML",
    "bs4": "beautifulsoup4", "dateutil": "python-dateutil", "skimage": "scikit-image",
    "docx": "python-docx", "pptx": "python-pptx", "dotenv": "python-dotenv",
    "sqlalchemy": "SQLAlchemy", "attr": "attrs", "jwt": "PyJWT", "OpenSSL": "pyOpenSSL",
    "Crypto": "pycryptodome", "zmq": "pyzmq", "serial": "pyserial", "tables": "tables",
    "wx": "wxPython", "gi": "PyGObject", "psycopg2": "psycopg2", "MySQLdb": "mysqlclient",
    "lxml": "lxml", "matplotlib": "matplotlib", "mpl_toolkits": "matplotlib",
    "numpy": "numpy", "pandas": "pandas", "scipy": "scipy", "statsmodels": "statsmodels",
    "linearmodels": "linearmodels", "pyfixest": "pyfixest", "seaborn": "seaborn",
    "tqdm": "tqdm", "requests": "requests", "openpyxl": "openpyxl", "xlrd": "xlrd",
    "pyreadstat": "pyreadstat", "sympy": "sympy", "numba": "numba", "jax": "jax",
    "torch": "torch", "tensorflow": "tensorflow", "dask": "dask", "pyarrow": "pyarrow",
    "geopandas": "geopandas", "shapely": "shapely", "fiona": "fiona", "rasterio": "rasterio",
    "networkx": "networkx", "cvxpy": "cvxpy", "pyblp": "pyblp", "econml": "econml",
    "dowhy": "dowhy", "patsy": "patsy", "h5py": "h5py", "netCDF4": "netCDF4",
    "xarray": "xarray", "joblib": "joblib", "plotnine": "plotnine", "rdrobust": "rdrobust",
    "rpy2": "rpy2", "google": "google", "IPython": "ipython", "ipywidgets": "ipywidgets",
    "nbformat": "nbformat", "yfinance": "yfinance", "pandas_datareader": "pandas-datareader",
    "quantecon": "quantecon", "interpolation": "interpolation", "pyomo": "Pyomo",
    "gurobipy": "gurobipy", "casadi": "casadi", "nlopt": "nlopt", "pymc": "pymc",
    "arviz": "arviz", "emcee": "emcee", "multiprocess": "multiprocess", "dill": "dill",
    "xlwt": "xlwt", "xlsxwriter": "XlsxWriter", "docopt": "docopt", "click": "click",
    "typer": "typer", "regex": "regex", "chardet": "chardet", "Levenshtein": "python-Levenshtein",
    "fuzzywuzzy": "fuzzywuzzy", "rapidfuzz": "rapidfuzz", "nltk": "nltk", "spacy": "spacy",
    "gensim": "gensim", "transformers": "transformers", "sentence_transformers":
    "sentence-transformers", "zipfile38": "zipfile38", "py7zr": "py7zr", "rarfile": "rarfile",
    "pdfminer": "pdfminer.six", "fitz": "PyMuPDF", "pypdf": "pypdf", "PyPDF2": "PyPDF2",
    "camelot": "camelot-py", "tabula": "tabula-py", "pdfplumber": "pdfplumber",
}
_PY_IMPORT = re.compile(r"^\s*(?:import\s+([A-Za-z_][\w.]*(?:\s*,\s*[A-Za-z_][\w.]*)*)"
                        r"|from\s+([A-Za-z_][\w.]*)\s+import\b)")

# Top-level standard-library module names, a fixed list of names: the union of the 3.9 stdlib tree (every
# package, .py and extension module under the interpreter's stdlib dir + lib-dynload, minus the
# test modules) and 3.12's sys.stdlib_module_names. sys.stdlib_module_names exists only from
# Python 3.10; on the documented python3 (3.9) `getattr(sys, "stdlib_module_names", ())` is
# EMPTY, which on its own would book every `import os` / `import json` as a missing third-party
# distribution and refuse with a bogus list. This list is the floor on every interpreter; the
# live attribute is unioned in when present, so a name a newer interpreter adds is still
# excluded there. Regenerate: run the selftest's coverage check, which fails naming the missing
# entries.
_STDLIB_MODULE_NAMES = frozenset("""
__future__ _abc _aix_support _ast _asyncio _bisect _blake2 _bootlocale _bootsubprocess _bz2
_codecs _codecs_cn _codecs_hk _codecs_iso2022 _codecs_jp _codecs_kr _codecs_tw _collections
_collections_abc _compat_pickle _compression _contextvars _crypt _csv _ctypes _ctypes_test
_curses _curses_panel _datetime _dbm _decimal _elementtree _frozen_importlib
_frozen_importlib_external _functools _gdbm _hashlib _heapq _imp _io _json _locale _lsprof _lzma
_markupbase _md5 _msi _multibytecodec _multiprocessing _opcode _operator _osx_support
_overlapped _peg_parser _pickle _posixshmem _posixsubprocess _py_abc _pydatetime _pydecimal
_pyio _pylong _queue _random _scproxy _sha1 _sha2 _sha256 _sha3 _sha512 _signal _sitebuiltins
_socket _sqlite3 _sre _ssl _stat _statistics _string _strptime _struct _symtable _thread
_threading_local _tkinter _tokenize _tracemalloc _typing _uuid _warnings _weakref _weakrefset
_winapi _wmi _zoneinfo abc aifc antigravity argparse array ast asynchat asyncio asyncore atexit
audioop base64 bdb binascii binhex bisect builtins bz2 cProfile calendar cgi cgitb chunk cmath
cmd code codecs codeop collections colorsys compileall concurrent configparser contextlib
contextvars copy copyreg crypt csv ctypes curses dataclasses datetime dbm decimal difflib dis
distutils doctest email encodings ensurepip enum errno faulthandler fcntl filecmp fileinput
fnmatch formatter fractions ftplib functools gc genericpath getopt getpass gettext glob graphlib
grp gzip hashlib heapq hmac html http idlelib imaplib imghdr imp importlib inspect io ipaddress
itertools json keyword lib2to3 linecache locale logging lzma mailbox mailcap marshal math
mimetypes mmap modulefinder msilib msvcrt multiprocessing netrc nis nntplib nt ntpath nturl2path
numbers opcode operator optparse os ossaudiodev parser pathlib pdb pickle pickletools pipes
pkgutil platform plistlib poplib posix posixpath pprint profile pstats pty pwd py_compile pyclbr
pydoc pydoc_data pyexpat queue quopri random re readline reprlib resource rlcompleter runpy
sched secrets select selectors shelve shlex shutil signal site smtpd smtplib sndhdr socket
socketserver spwd sqlite3 sre_compile sre_constants sre_parse ssl stat statistics string
stringprep struct subprocess sunau symbol symtable sys sysconfig syslog tabnanny tarfile
telnetlib tempfile termios textwrap this threading time timeit tkinter token tokenize tomllib
trace traceback tracemalloc tty turtle turtledemo types typing unicodedata unittest urllib uu
uuid venv warnings wave weakref webbrowser winreg winsound wsgiref xdrlib xml xmlrpc zipapp
zipfile zipimport zlib zoneinfo
""".split())


def _py_stdlib():
    """Names that are never a third-party requirement: the vendored list (the floor, present on
    every interpreter incl. 3.9) + sys.stdlib_module_names where the interpreter has it (3.10+)
    + the builtin modules. Never an empty set: an empty set would turn every stdlib import into a
    refusal."""
    names = set(_STDLIB_MODULE_NAMES)
    names.update(getattr(sys, "stdlib_module_names", ()))
    names.update(sys.builtin_module_names)
    names.add("__future__")
    return names


def _py_stdlib_source():
    return ("vendored-list + sys.stdlib_module_names" if hasattr(sys, "stdlib_module_names")
            else "vendored-list (sys.stdlib_module_names absent below Python 3.10)")


# Entries of an interpreter's stdlib directory that are NOT stdlib modules anyone imports, so the
# vendored-list drift guard ignores them: CPython's own test and example modules (the names
# Tools/build/generate_stdlib_module_names.py excludes from sys.stdlib_module_names -- `test`,
# the `_test*` modules, and the `xx*` / `_xx*` example extensions xxlimited, xxlimited_35,
# xxsubtype, _xxsubinterpreters, _xxtestfuzz), the platform `_sysconfigdata*` module, the site
# hooks a distribution drops beside the stdlib (sitecustomize, usercustomize) and its patch
# modules (_distutils_system_mod), and the sub-directories. `xx` is listed beside `_xx` because
# a python.org 3.9 ships `xxlimited` / `xxsubtype` WITHOUT the leading underscore in lib-dynload;
# a filter of `test`/`_test`/`_xx` alone would count them as drift on the documented python3.
_STDLIB_DIR_NOISE_PREFIXES = ("test", "_test", "xx", "_xx", "_sysconfigdata", "__", "config-")
_STDLIB_DIR_NOISE_NAMES = frozenset(("sitecustomize", "usercustomize", "_distutils_system_mod",
                                     "site-packages", "dist-packages", "lib-dynload"))


def _stdlib_dir_noise(base):
    """True for a stdlib-directory entry (or a sys.stdlib_module_names entry) the drift guard
    must not count: never a name a deposit script imports as a requirement."""
    return (not base or base.startswith(_STDLIB_DIR_NOISE_PREFIXES)
            or base in _STDLIB_DIR_NOISE_NAMES)


def _interpreter_stdlib_names(stdlib_dir=None):
    """The running interpreter's own stdlib top-level names from its stdlib directory (used by the
    selftest to prove the vendored list covers this interpreter when sys.stdlib_module_names is
    absent). Test and example modules, the site hooks and the platform sysconfigdata module are
    not names anyone imports (see _stdlib_dir_noise). `stdlib_dir` overrides sysconfig's answer
    (the selftest points it at a synthetic directory)."""
    import sysconfig
    std = stdlib_dir if stdlib_dir is not None else (sysconfig.get_paths().get("stdlib") or "")
    names = set()
    for d in (std, os.path.join(std, "lib-dynload")):
        if not os.path.isdir(d):
            continue
        for e in os.listdir(d):
            base = e.split(".")[0]
            if _stdlib_dir_noise(base):
                continue
            p = os.path.join(d, e)
            if os.path.isdir(p):
                if os.path.exists(os.path.join(p, "__init__.py")):
                    names.add(base)
            elif e.endswith(".py") or (".cpython-" in e and e.endswith((".so", ".pyd"))):
                names.add(base)
    return names


def _packages_distributions_backport(dists=None):
    """top-level import name -> [distribution names], the mapping that the Python 3.10+ documentation
    describes for importlib.metadata.packages_distributions(): a distribution's declared top_level.txt,
    else the top-level components of its installed file list. Runs on 3.9."""
    out = {}
    for d in (dists if dists is not None else _md.distributions()):
        name = (d.metadata["Name"] or "").strip()
        if not name:
            continue
        declared = (d.read_text("top_level.txt") or "").split()
        if declared:
            tops = set(declared)
        else:
            tops = set()
            for f in (d.files or []):
                top = f.parts[0] if len(f.parts) > 1 else f.with_suffix("").name
                if top and "." not in top and not top.endswith(("dist-info", "egg-info")):
                    tops.add(top)
        for t in tops:
            out.setdefault(t, []).append(name)
    return out


def _module_dist_mapping():
    """(top-level module -> [distribution names], source) for THIS interpreter. importlib.
    metadata.packages_distributions() exists from Python 3.10; below that the backport above is
    used (an EMPTY mapping would book an installed distribution whose name differs from its
    import name, and is not in MODULE_TO_DIST, under the module name and read it `missing` -> a
    refusal on the documented python3 (3.9) that 3.12 does not give), so both interpreters book
    the same distribution."""
    fn = getattr(_md, "packages_distributions", None)
    if fn is not None:
        try:
            return dict(fn()), "importlib.metadata.packages_distributions"
        except Exception:  # noqa: BLE001 - a broken site-packages entry; the backport reads what it can
            pass
    return (_packages_distributions_backport(),
            "backport (importlib.metadata.packages_distributions absent below Python 3.10)")


def _ipynb_code(path):
    try:
        nb = json.loads(_read_text(path))
    except ValueError:
        return []
    out = []
    for cell in nb.get("cells", []):
        if cell.get("cell_type") == "code":
            src = cell.get("source", "")
            out.append("".join(src) if isinstance(src, list) else src)
    return out


_PY_GUARD_EXC = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}


def _py_imports(code):
    """(lineno, top_module, text, guarded) for every import statement in `code`, via the ast
    (so an `import` inside a docstring or a string literal never counts). guarded = the import
    sits in a `try:` whose handlers catch ImportError/ModuleNotFoundError/Exception/bare (an
    optional dependency). Falls back to a line regex when the code does not parse (Python 2
    syntax, notebook magics), with guarded=False."""
    import ast
    out = []
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        for lineno, raw in enumerate(code.splitlines(), 1):
            m = _PY_IMPORT.match(raw)
            if not m:
                continue
            mods = m.group(1).split(",") if m.group(1) else [m.group(2)]
            for mod in mods:
                top = mod.strip().split(" as ")[0].split(".")[0].strip()
                if top:
                    out.append((lineno, top, raw, False))
        return out
    guarded_nodes = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Try):
            catches = False
            for h in node.handlers:
                if h.type is None:
                    catches = True
                else:
                    names = [h.type] if not isinstance(h.type, ast.Tuple) else list(h.type.elts)
                    for nm in names:
                        ident = getattr(nm, "id", None) or getattr(nm, "attr", None)
                        if ident in _PY_GUARD_EXC:
                            catches = True
            if catches:
                for sub in node.body:
                    for inner in ast.walk(sub):
                        if isinstance(inner, (ast.Import, ast.ImportFrom)):
                            guarded_nodes.add(id(inner))
    lines = code.splitlines()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            tops = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:                       # relative import: the tree's own module
                continue
            tops = [(node.module or "").split(".")[0]]
        else:
            continue
        raw = lines[node.lineno - 1] if 0 < node.lineno <= len(lines) else ""
        for top in tops:
            if top:
                out.append((node.lineno, top, raw, id(node) in guarded_nodes))
    return out


def scan_python(root, files=None):
    es = EngineScan("python")
    stdlib = _py_stdlib()
    es.env["stdlib_names_source"] = _py_stdlib_source()
    local = set()
    paths = list(_walk_files(root, PY_EXT, files))
    for p in paths:
        if p.lower().endswith(".py"):
            local.add(os.path.splitext(os.path.basename(p))[0])
            d = os.path.basename(os.path.dirname(p))
            if os.path.basename(p) == "__init__.py" and d:
                local.add(d)
    mapping, es.env["module_dist_mapping_source"] = _module_dist_mapping()
    for p in paths:
        rel = _rel(p, root)
        es.files.append(rel)
        if p.lower().endswith(".ipynb"):
            # notebook magics / shell escapes are not Python: blank them before parsing
            chunks = [re.sub(r"(?m)^\s*[%!].*$", "", c) for c in _ipynb_code(p)]
        else:
            chunks = [_read_text(p)]
        for chunk in chunks:
            for lineno, top, raw, guarded in _py_imports(chunk):
                if top in stdlib or top in local:
                    continue
                dists = mapping.get(top) or [MODULE_TO_DIST.get(top, top)]
                dist = sorted(dists)[0]
                r = es.req(dist, (top,), "pypi")
                r.add(rel, lineno, "import" + (" (try/except-guarded)" if guarded else ""),
                      raw, cmd=top, guarded=guarded)
    # deposit lockfiles
    for p in _walk_files(root, (".txt", ".yml", ".yaml", ".lock", ".toml"), files):
        base = os.path.basename(p).lower()
        rel = _rel(p, root)
        if base.startswith("requirements") and base.endswith(".txt"):
            vers = {}
            for ln in _read_text(p).splitlines():
                m = re.match(r"^\s*([A-Za-z0-9_.\-]+)\s*(==|>=|~=|<=|>|<)\s*([\w.\-+!]+)", ln)
                if m:
                    vers[m.group(1)] = ("" if m.group(2) == "==" else m.group(2)) + m.group(3)
            es.lockfiles.append((rel, "requirements", vers))
        elif base in ("environment.yml", "environment.yaml"):
            vers = {}
            for ln in _read_text(p).splitlines():
                m = re.match(r"^\s*-\s*([A-Za-z0-9_.\-]+)\s*(?:=+|>=|<=)\s*([\w.]+)", ln)
                if m:
                    vers[m.group(1)] = m.group(2)
            es.lockfiles.append((rel, "environment.yml", vers))
        elif base == "pipfile.lock":
            try:
                d = json.loads(_read_text(p))
                vers = {}
                for sec in ("default", "develop"):
                    for k, v in d.get(sec, {}).items():
                        vers[k] = (v.get("version", "") if isinstance(v, dict) else str(v)
                                   ).lstrip("=")
                es.lockfiles.append((rel, "Pipfile.lock", vers))
            except ValueError:
                pass
        elif base == "poetry.lock":
            vers, cur = {}, None
            for ln in _read_text(p).splitlines():
                m = re.match(r'^name\s*=\s*"([^"]+)"', ln)
                if m:
                    cur = m.group(1)
                m = re.match(r'^version\s*=\s*"([^"]+)"', ln)
                if m and cur:
                    vers[cur] = m.group(1)
                    cur = None
            es.lockfiles.append((rel, "poetry.lock", vers))
    return es


# ----------------------------------------------------------------------------------------------
# Octave
# ----------------------------------------------------------------------------------------------
_OCT_PKG = re.compile(r"^\s*pkg\s+(load|install|unload)\s+(.+?)\s*;?\s*$")


def scan_octave(root, files=None):
    es = EngineScan("octave")
    for p in _walk_files(root, OCT_EXT, files):
        rel = _rel(p, root)
        es.files.append(rel)
        for lineno, raw in enumerate(_read_text(p).splitlines(), 1):
            line = raw.split("%", 1)[0].split("#", 1)[0]
            m = _OCT_PKG.match(line)
            if not m:
                continue
            verb, rest = m.group(1), m.group(2)
            for tok in rest.replace(",", " ").split():
                tok = tok.strip("'\"")
                if tok.startswith("-") or tok in ("all",):
                    continue
                name = os.path.basename(tok)
                name = re.sub(r"-\d.*$", "", name).replace(".tar.gz", "")
                r = es.req(name, (name,), "octave-forge")
                if verb == "install":
                    r.deposit_installs = True
                r.add(rel, lineno, "pkg-" + verb, raw)
    return es


# ----------------------------------------------------------------------------------------------
# Julia
# ----------------------------------------------------------------------------------------------
JULIA_STDLIB = {"Base", "Core", "Main", "LinearAlgebra", "Statistics", "Random", "Dates", "Printf",
                "DelimitedFiles", "SparseArrays", "Distributed", "SharedArrays", "Test", "Pkg",
                "Serialization", "Logging", "Markdown", "InteractiveUtils", "Libdl", "Mmap",
                "Profile", "REPL", "Sockets", "TOML", "Unicode", "UUIDs", "Artifacts", "CRC32c",
                "Downloads", "FileWatching", "Future", "LazyArtifacts", "LibCURL", "LibGit2",
                "NetworkOptions", "SHA", "SuiteSparse", "Tar", "Base64", "ArgTools", "Libdl",
                "StyledStrings", "JuliaSyntaxHighlighting"}
_JL_USING = re.compile(r"^\s*(using|import)\s+(.+?)\s*$")
_JL_PKGADD = re.compile(r"Pkg\.add\s*\(\s*(\[[^\]]*\]|\"[^\"]+\"|PackageSpec[^)]*)\)")


def scan_julia(root, files=None):
    es = EngineScan("julia")
    for p in _walk_files(root, JL_EXT, files):
        rel = _rel(p, root)
        es.files.append(rel)
        for lineno, raw in enumerate(_read_text(p).splitlines(), 1):
            line = raw.split("#", 1)[0]
            m = _JL_USING.match(line)
            if m:
                body = m.group(2).split(";")[0]
                if ":" in body:
                    # `using A: x, y` -- everything after the colon is a NAME from A, not a package
                    body = body.split(":", 1)[0]
                for part in body.split(","):
                    name = part.strip().split(":")[0].split(".")[0].strip()
                    if not name or name.startswith("."):
                        continue
                    if name in JULIA_STDLIB or not re.match(r"^[A-Za-z_]\w*$", name):
                        continue
                    es.req(name, (name,), "julia-general").add(rel, lineno, m.group(1), raw)
            for m in _JL_PKGADD.finditer(line):
                for name in re.findall(r"\"([A-Za-z_]\w*)\"", m.group(1)):
                    r = es.req(name, (name,), "julia-general")
                    r.deposit_installs = True
                    r.add(rel, lineno, "Pkg.add", raw)
    for p in _walk_files(root, (".toml",), files):
        base = os.path.basename(p)
        rel = _rel(p, root)
        if base == "Manifest.toml":
            es.lockfiles.append((rel, "Manifest.toml", _parse_manifest_toml(_read_text(p))))
        elif base == "Project.toml":
            vers, in_compat = {}, False
            for ln in _read_text(p).splitlines():
                if ln.strip().startswith("["):
                    in_compat = ln.strip() == "[compat]"
                    continue
                m = re.match(r'^\s*([A-Za-z_]\w*)\s*=\s*"([^"]*)"', ln)
                if m and in_compat:
                    vers[m.group(1)] = "compat " + m.group(2)
            if vers:
                es.lockfiles.append((rel, "Project.toml", vers))
    return es


def _parse_manifest_toml(text):
    """Manifest.toml (format 1 or 2) -> {name: version}; stdlibs carry no version."""
    vers, cur = {}, None
    for ln in text.splitlines():
        m = re.match(r"^\s*\[\[(?:deps\.)?([A-Za-z_]\w*)\]\]", ln)
        if m:
            cur = m.group(1)
            vers.setdefault(cur, "")
            continue
        m = re.match(r'^\s*version\s*=\s*"([^"]+)"', ln)
        if m and cur:
            vers[cur] = m.group(1)
    return vers


SCANNERS = {"stata": scan_stata, "r": scan_r, "python": scan_python, "octave": scan_octave,
            "julia": scan_julia}


# ----------------------------------------------------------------------------------------------
# Environment checks (no engine launched unless probe_engines)
# ----------------------------------------------------------------------------------------------
def _run(cmd, timeout=60):
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return cp.returncode, cp.stdout
    except (OSError, subprocess.SubprocessError):
        return None, ""


def default_stata_adopaths():
    home = os.path.expanduser("~")
    cands = [os.path.join(home, "ado", "plus"), os.path.join(home, "ado", "personal"),
             os.path.join(home, "Library", "Application Support", "Stata", "ado", "plus"),
             os.path.join(home, "Documents", "Stata", "ado", "plus")]
    env = os.environ.get("STATA_ADOPATH", "")
    out = [p for p in env.split(os.pathsep) if p] + [c for c in cands if os.path.isdir(c)]
    return out


def _find_ado(name, dirs):
    """Return the path of <name>.ado (or scheme-<x>.scheme) under any of the ado dirs, checking
    both the flat layout and Stata's one-letter subdirectory layout."""
    fname = name + ".ado"
    if name.startswith("scheme-"):
        fname = name + ".scheme"
    for d in dirs:
        for cand in (os.path.join(d, fname), os.path.join(d, fname[0].lower(), fname),
                     os.path.join(d, "_", fname) if fname.startswith("_") else None):
            if cand and os.path.isfile(cand):
                return cand
    return ""


def check_stata(es, root, adopaths=(), probe_engines=False, env_only=False):
    dirs = []
    for a in es.adopaths:                      # the deposit's own adopath additions
        cand = a.strip('"').replace("\\", "/")
        p = os.path.join(root, cand) if not os.path.isabs(cand) else cand
        if os.path.isdir(p):
            dirs.append(p)
    dirs += [d for d in adopaths if os.path.isdir(d)]
    if not env_only:
        dirs += default_stata_adopaths()
    seen, uniq = set(), []
    for d in dirs:
        d = os.path.abspath(d)
        if d not in seen:
            seen.add(d)
            uniq.append(d)
    es.env = {"adopath_dirs": uniq, "engine_on_path": bool(shutil.which("stata") or
                                                            shutil.which("stata-mp") or
                                                            shutil.which("stata-se"))}
    for r in es.reqs.values():
        names = list(r.commands) or [r.package]
        shipped_hit = next(((n, es.shipped[n.lower()]) for n in names
                            if n.lower() in es.shipped), None)
        if shipped_hit is None and r.package.lower() in es.shipped:
            shipped_hit = (r.package, es.shipped[r.package.lower()])
        if shipped_hit is None and ("pkg:" + r.package.lower()) in es.shipped:
            shipped_hit = (r.package, es.shipped["pkg:" + r.package.lower()])
        if shipped_hit:
            n, (rel, header, ver, dt) = shipped_hit
            r.status = "shipped"
            r.found_at = rel
            r.installed_version = ver
            if header.startswith("pkg"):
                r.vintage = {"kind": "shipped-pkg",
                             "value": ("SSC Distribution-Date " + dt) if dt else "unknown",
                             "date": dt or "unknown", "header": header}
            elif header:
                r.vintage = {"kind": "shipped-ado-header", "value": ver or "unknown",
                             "date": dt or "unknown", "header": header}
            continue
        if r.package.startswith("scheme:"):
            r.status = "missing" if uniq else "unknown-env"
            continue
        hit = ""
        for n in names + [r.package]:
            hit = _find_ado(n, uniq)
            if hit:
                break
        if hit:
            r.status = "present"
            r.found_at = hit
            header, ver, dt = _parse_ado_header(hit) if hit.endswith(".ado") else ("", "", "")
            r.installed_version = ver
            if header:
                r.vintage.setdefault("installed_header", header)
        elif uniq:
            r.status = "missing"
        else:
            r.status = "unknown-env"
            r.note = (r.note + "; " if r.note else "") + \
                "no Stata ado tree found on this host (pass --stata-adopath)"
    return es


def default_r_libs():
    home = os.path.expanduser("~")
    libs = []
    for var in ("R_LIBS", "R_LIBS_USER", "R_LIBS_SITE"):
        libs += [p for p in os.environ.get(var, "").split(os.pathsep) if p]
    rdir = os.path.join(home, "R")
    if os.path.isdir(rdir):
        for plat in sorted(os.listdir(rdir)):
            pd = os.path.join(rdir, plat)
            if os.path.isdir(pd) and plat.endswith("-library"):
                for ver in sorted(os.listdir(pd)):
                    libs.append(os.path.join(pd, ver))
    libs += [os.path.join(home, "Library", "R")]
    libs += ["/usr/local/lib/R/site-library", "/usr/local/lib/R/library",
             "/usr/lib/R/site-library", "/usr/lib/R/library",
             "/opt/R/current/lib/R/library", "/Library/Frameworks/R.framework/Resources/library"]
    out = []
    for lib in libs:
        lib = os.path.expanduser(lib)
        if os.path.isdir(lib) and lib not in out:
            out.append(lib)
    return out


def check_r(es, r_libs=(), probe_engines=False, env_only=False):
    libs = [l for l in r_libs if os.path.isdir(l)] + ([] if env_only else default_r_libs())
    if probe_engines and shutil.which("Rscript"):
        rc, out = _run(["Rscript", "-e", "cat(.libPaths(), sep='\\n')"])
        if rc == 0:
            libs += [l.strip() for l in out.splitlines() if os.path.isdir(l.strip())]
    uniq = []
    for l in libs:
        if l not in uniq:
            uniq.append(l)
    es.env = {"lib_dirs": uniq, "engine_on_path": bool(shutil.which("Rscript"))}
    for r in es.reqs.values():
        if r.status == "base":
            continue
        hit, ver = "", ""
        for lib in uniq:
            desc = os.path.join(lib, r.package, "DESCRIPTION")
            if os.path.isfile(desc):
                hit = os.path.join(lib, r.package)
                m = re.search(r"^Version:\s*(\S+)", _read_text(desc, 20000), re.M)
                ver = m.group(1) if m else ""
                break
        if hit:
            r.status, r.found_at, r.installed_version = "present", hit, ver
        elif uniq:
            r.status = "missing"
        else:
            r.status = "unknown-env"
            r.note = "no R library tree found on this host (pass --r-lib)"
    return es


def _python_dists(python_exe=None):
    if not python_exe or python_exe == sys.executable:
        out = {}
        for d in _md.distributions():
            name = (d.metadata["Name"] or "").strip()
            if name:
                out[name.lower().replace("_", "-")] = d.version
        return out, sys.executable
    code = ("import importlib.metadata as m, json; print(json.dumps({(d.metadata['Name'] or '')"
            ".lower().replace('_','-'): d.version for d in m.distributions()}))")
    rc, out = _run([python_exe, "-c", code])
    if rc == 0:
        try:
            return json.loads(out), python_exe
        except ValueError:
            pass
    return None, python_exe


def check_python(es, python_exe=None):
    dists, exe = _python_dists(python_exe)
    es.env.update({"interpreter": exe, "distributions_seen": len(dists) if dists else 0})
    for r in es.reqs.values():
        key = r.package.lower().replace("_", "-")
        if dists is None:
            r.status = "unknown-env"
            r.note = "could not list the interpreter's distributions"
        elif key in dists:
            r.status, r.installed_version, r.found_at = "present", dists[key], exe
        else:
            r.status = "missing"
        if r.optional and r.status in ("missing", "unknown-env"):
            # every import of it is inside try/except ImportError: the code runs without it
            r.status = "missing-optional"
            r.note = (r.note + "; " if r.note else "") + \
                "optional: every import is try/except-guarded (not a refusal; listed)"
    return es


def default_octave_pkgdirs():
    home = os.path.expanduser("~")
    cands = [os.path.join(home, "octave"), "/usr/share/octave/packages",
             "/usr/local/share/octave/packages"]
    for libdir in ("/usr/lib", "/usr/local/lib", "/usr/lib64"):
        if os.path.isdir(libdir):
            for sub in sorted(os.listdir(libdir)):
                p = os.path.join(libdir, sub, "octave", "packages")
                if os.path.isdir(p):
                    cands.append(p)
            p = os.path.join(libdir, "octave", "packages")
            if os.path.isdir(p):
                cands.append(p)
    return [c for c in cands if os.path.isdir(c)]


def check_octave(es, pkgdirs=(), probe_engines=False, env_only=False):
    dirs = [d for d in pkgdirs if os.path.isdir(d)] + ([] if env_only else default_octave_pkgdirs())
    installed = {}
    for d in dirs:
        for sub in sorted(os.listdir(d)):
            m = re.match(r"^([A-Za-z][\w\-]*?)-(\d[\w.]*)$", sub)
            if m and os.path.isdir(os.path.join(d, sub)):
                installed.setdefault(m.group(1), (m.group(2), os.path.join(d, sub)))
    if probe_engines and shutil.which("octave-cli"):
        rc, out = _run(["octave-cli", "--no-gui", "-q", "--eval",
                        "l=pkg('list'); for i=1:numel(l) printf('%s %s\\n', l{i}.name, "
                        "l{i}.version); end"], timeout=120)
        if rc == 0:
            for ln in out.splitlines():
                parts = ln.split()
                if len(parts) == 2:
                    installed.setdefault(parts[0], (parts[1], "octave pkg list"))
    es.env = {"pkg_dirs": dirs, "engine_on_path": bool(shutil.which("octave-cli") or
                                                        shutil.which("octave"))}
    for r in es.reqs.values():
        if r.package in installed:
            r.status = "present"
            r.installed_version, r.found_at = installed[r.package]
        elif dirs:
            r.status = "missing"
        else:
            r.status = "unknown-env"
            r.note = "no Octave package dir found on this host (pass --octave-pkgdir)"
    return es


def default_julia_manifests(project=None, env_only=False):
    out = []
    if project:
        out.append(os.path.join(project, "Manifest.toml"))
    if env_only:
        return [m for m in out if os.path.isfile(m)]
    jp = os.environ.get("JULIA_PROJECT")
    if jp:
        out.append(os.path.join(jp, "Manifest.toml"))
    depots = [p for p in os.environ.get("JULIA_DEPOT_PATH", "").split(os.pathsep) if p]
    depots.append(os.path.join(os.path.expanduser("~"), ".julia"))
    for dep in depots:
        envs = os.path.join(dep, "environments")
        if os.path.isdir(envs):
            for v in sorted(os.listdir(envs), reverse=True):
                out.append(os.path.join(envs, v, "Manifest.toml"))
    return [m for m in out if os.path.isfile(m)]


def check_julia(es, project=None, probe_engines=False, env_only=False):
    manifests = default_julia_manifests(project, env_only)
    installed = {}
    for mf in manifests:
        for name, ver in _parse_manifest_toml(_read_text(mf)).items():
            installed.setdefault(name, (ver, mf))
    es.env = {"manifests": manifests, "engine_on_path": bool(shutil.which("julia"))}
    for r in es.reqs.values():
        if r.package in installed:
            r.status = "present"
            r.installed_version, r.found_at = installed[r.package]
        elif manifests:
            r.status = "missing"
        else:
            r.status = "unknown-env"
            r.note = "no Julia environment Manifest.toml found (pass --julia-project)"
    return es


# ----------------------------------------------------------------------------------------------
# Vintage pins
# ----------------------------------------------------------------------------------------------
SSC_MIRROR = "http://fmwww.bc.edu/repec/bocode"
WAYBACK = "https://web.archive.org/web"
WAYBACK_AVAIL = "https://archive.org/wayback/available"
POSIT_CRAN = "https://packagemanager.posit.co/cran"


def _http_get(url, timeout=20):
    import urllib.request
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310
            return resp.status, resp.read(200000).decode("utf-8", "replace")
    except Exception:  # noqa: BLE001 - offline / blocked / 404: all mean "not verified"
        return None, ""


def pin_vintages(scans, deposit_date, online=False):
    """Attach a vintage record to every requirement. deposit_date: 'YYYY-MM-DD' or None."""
    ymd = deposit_date.replace("-", "") if deposit_date else ""
    for es in scans.values():
        lock = {}
        for (rel, kind, vers) in es.lockfiles:
            for k, v in vers.items():
                lock.setdefault(k, (v, kind, rel))
        for r in es.reqs.values():
            if r.vintage.get("kind") in ("shipped-ado-header", "shipped-pkg"):
                continue
            lk = lock.get(r.package) or lock.get(r.package.lower())
            if es.engine == "stata" and r.source == "ssc":
                pkg = r.package
                pkg_url = "%s/%s/%s.pkg" % (SSC_MIRROR, pkg[0], pkg)
                rec = {"kind": "wayback-candidate", "value": "unknown", "ssc_current_pkg": pkg_url}
                if ymd:
                    rec["capture_url"] = "%s/%s/%s" % (WAYBACK, ymd, pkg_url)
                    if online:
                        st, body = _http_get("%s?url=%s&timestamp=%s" % (WAYBACK_AVAIL, pkg_url, ymd))
                        try:
                            snap = json.loads(body)["archived_snapshots"].get("closest", {})
                        except (ValueError, KeyError, AttributeError):
                            snap = {}
                        if snap.get("available"):
                            rec["capture_found"] = snap.get("url", "")
                            rec["capture_timestamp"] = snap.get("timestamp", "")
                            st2, pkgtxt = _http_get(snap.get("url", ""))
                            m = re.search(r"Distribution-Date:\s*(\d{8})", pkgtxt or "")
                            if m:
                                rec["value"] = "SSC Distribution-Date " + m.group(1)
                                rec["kind"] = "wayback-capture"
                        else:
                            rec["capture_found"] = ""
                            rec["note"] = "no web-archive capture near the deposit date"
                else:
                    rec["note"] = "no deposit date: no dated capture can be named"
                r.vintage = rec
                r.install_line = "ssc install %s, replace" % pkg
            elif es.engine == "stata":
                r.install_line = ("net install %s, from(%s) replace" % (r.package, r.source_url)
                                  if r.source_url else "")
                r.vintage = {"kind": "unknown", "value": "unknown",
                             "note": "non-SSC source; no dated archive known"}
            elif es.engine == "r":
                if r.status == "base":
                    r.vintage = {"kind": "engine-base", "value": "ships with R"}
                    continue
                if deposit_date and r.source == "cran":
                    repo = "%s/%s" % (POSIT_CRAN, deposit_date)
                    r.vintage = {"kind": "snapshot-url", "value": repo,
                                 "r_line": "options(repos = c(CRAN = \"%s\"))" % repo}
                    r.install_line = "install.packages(\"%s\", repos = \"%s\")" % (r.package, repo)
                else:
                    r.vintage = {"kind": "unknown", "value": "unknown"}
                    r.install_line = ("install.packages(\"%s\")" % r.package if r.source == "cran"
                                      else "remotes::install_github(\"%s\")" %
                                      r.source_url.replace("https://github.com/", ""))
            elif es.engine == "python":
                rec = {"kind": "pypi-release-dates", "value": "unknown",
                       "rule": "latest release on or before the deposit date"}
                if online and deposit_date:
                    st, body = _http_get("https://pypi.org/pypi/%s/json" % r.package)
                    best = ("", "")
                    try:
                        rels = json.loads(body)["releases"]
                        for ver, files in rels.items():
                            for f in files:
                                t = f.get("upload_time", "")[:10]
                                if t and t <= deposit_date and t > best[1]:
                                    best = (ver, t)
                    except (ValueError, KeyError, AttributeError, TypeError):
                        pass
                    if best[0]:
                        rec["value"], rec["released"] = best
                r.vintage = rec
                r.install_line = "pip install %s" % (r.package if rec["value"] == "unknown"
                                                     else "%s==%s" % (r.package, rec["value"]))
            elif es.engine == "octave":
                r.vintage = {"kind": "unknown", "value": "unknown"}
                r.install_line = "pkg install -forge %s" % r.package
            elif es.engine == "julia":
                r.vintage = {"kind": "unknown", "value": "unknown"}
                r.install_line = "julia -e 'import Pkg; Pkg.add(\"%s\")'" % r.package
            if lk and lk[0] and r.vintage.get("kind") != "engine-base":
                # the deposit's own lockfile / transcript names the version: it beats any
                # date-derived pin (that is the vintage the deposit was built with)
                r.vintage = {"kind": "deposit-lockfile", "value": lk[0], "file": lk[2],
                             "lockfile": lk[1]}
    return scans


# ----------------------------------------------------------------------------------------------
# Report
# ----------------------------------------------------------------------------------------------
class Report:
    def __init__(self, root, scans, deposit_date, deposit_date_source, mode, missing_inputs=()):
        self.root = root
        self.scans = scans
        self.deposit_date = deposit_date
        self.deposit_date_source = deposit_date_source
        self.mode = mode                      # scan | preflight | dry-run
        self.missing_inputs = list(missing_inputs)   # --files-from entries that do not exist
        self.stamp = _utcnow()

    @property
    def requirements(self):
        return [r for es in self.scans.values() for r in es.reqs.values()]

    @property
    def missing(self):
        return [r for r in self.requirements if r.status in ("missing", "unknown-env")]

    @property
    def verdict(self):
        if self.mode == "scan":
            return "SCANNED"
        if self.mode == "dry-run":
            return "DRY-RUN"
        return "REFUSE" if (self.missing or self.missing_inputs) else "PASS"

    def summary(self):
        counts = {}
        for r in self.requirements:
            counts[r.status] = counts.get(r.status, 0) + 1
        return {"required": len(self.requirements), "by_status": counts,
                "missing_or_unknown": len(self.missing),
                "files_scanned": {e: len(es.files) for e, es in self.scans.items()},
                "vintage_known": sum(1 for r in self.requirements
                                     if r.vintage.get("value") not in ("unknown", "", None)),
                "vintage_unknown": sum(1 for r in self.requirements
                                       if r.vintage.get("value") in ("unknown", "", None))}

    def _root_shown(self):
        """The root as the printed text names it: relative to the current directory when it lies there, else by
        its basename (a case's run_all.py prints this text into its port log)."""
        try:
            rel = os.path.relpath(self.root)
        except (ValueError, OSError):        # another drive, or no current directory
            rel = os.pardir
        if rel != os.pardir and not rel.startswith(os.pardir + os.sep):
            return rel
        return os.path.basename(os.path.normpath(self.root)) or self.root

    def to_dict(self):
        root = self.root

        def env(es):
            out = dict(es.env)                   # the in-memory record keeps the paths the checks used
            for key in _ENV_PATH_LISTS:
                if isinstance(out.get(key), list):
                    out[key] = [_report_path(os.path.abspath(p), root) for p in out[key]]
            if isinstance(out.get("interpreter"), str):
                out["interpreter"] = _report_path(out["interpreter"], root)
            return out

        def requirement(r):
            d = r.to_dict()
            found = r.found_at
            if found and r.status == "shipped" and not os.path.isabs(found):
                found = os.path.join(root, found)    # check_stata records a shipped file relative to the root
            d["found_at"] = _report_path(found, root)
            return d

        return {
            "tool": "package_preflight.py " + __version__, "stamp": self.stamp,
            # "root" is the case folder the report is written for: the scanned files are named relative to it, and
            # every path the environment checks record (env, found_at) goes through _report_path -- relative to the
            # root under it, ~/... under the home directory, <path>/<basename> anywhere else
            "root": ".", "mode": self.mode, "verdict": self.verdict,
            "deposit_date": self.deposit_date, "deposit_date_source": self.deposit_date_source,
            "missing_inputs": self.missing_inputs,
            "summary": self.summary(),
            "engines": {e: {
                "files": es.files, "env": env(es),
                "requirements": [requirement(es.reqs[k]) for k in sorted(es.reqs)],
                "local_programs": sorted(es.local_programs),
                "shipped": {k: {"file": v[0], "header": v[1], "version": v[2], "date": v[3]}
                            for k, v in sorted(es.shipped.items())},
                "adopaths_declared": es.adopaths,
                "unrecognised_commands": dict(sorted(es.unrecognised.items())),
                "dynamic_commands_total": es.dynamic_total,
                "dynamic_commands": [{"file": f, "line": ln, "text": t}
                                     for (f, ln, t) in es.dynamic_commands],
                "lockfiles": [{"file": f, "kind": k, "entries": len(v)}
                              for (f, k, v) in es.lockfiles],
            } for e, es in self.scans.items()},
        }

    def write_json(self, path):
        os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, indent=1, sort_keys=True)
            fh.write("\n")

    def tsv_rows(self):
        yield ("engine", "package", "status", "source", "deposit_installs", "installed_version",
               "vintage_kind", "vintage_value", "install_line", "n_evidence", "first_evidence")
        for r in sorted(self.requirements, key=lambda x: (x.engine, x.package)):
            ev = r.evidence[0] if r.evidence else ("", "", "", "")
            yield (r.engine, r.package, r.status, r.source, str(r.deposit_installs).lower(),
                   r.installed_version, r.vintage.get("kind", ""),
                   str(r.vintage.get("value", "")), r.install_line, str(len(r.evidence)),
                   "%s:%s" % (ev[0], ev[1]) if ev[0] else "")

    def write_tsv(self, path):
        with open(path, "w", encoding="utf-8") as fh:
            for row in self.tsv_rows():
                fh.write("\t".join(row) + "\n")

    def refusal_text(self):
        miss = sorted(self.missing, key=lambda x: (x.engine, x.package))
        lines = ["package_preflight: REFUSE -- %d required package(s) not present in the "
                 "environment (mode %s, root %s):" % (len(miss), self.mode, self._root_shown())]
        if self.missing_inputs:
            lines.append("  %d listed input file(s) do not exist (inputs not staged? paths are "
                         "relative to the root):" % len(self.missing_inputs))
            lines += ["    " + f for f in self.missing_inputs[:50]]
        for r in miss:
            ev = r.evidence[0] if r.evidence else ("", "", "", "")
            where = "%s:%s" % (ev[0], ev[1]) if ev[0] else "(no line)"
            how = ("installed by the deposit's own script" if r.deposit_installs
                   else "never shipped, never installed by the deposit")
            lines.append("  %-7s %-24s %-11s %s (+%d more) -- %s%s" % (
                r.engine, r.package, r.status, where, max(0, len(r.evidence) - 1), how,
                ("; " + r.note) if r.note else ""))
            if r.install_line:
                lines.append("          -> %s   [vintage: %s %s]" % (
                    r.install_line, r.vintage.get("kind", "unknown"),
                    r.vintage.get("value", "unknown")))
        return "\n".join(lines)

    def text(self):
        s = self.summary()
        out = ["package_preflight %s -- %s (root %s; deposit date %s [%s])" % (
            __version__, self.verdict, self._root_shown(), self.deposit_date or "none",
            self.deposit_date_source)]
        out.append("  files scanned: %s" % ", ".join("%s=%d" % kv for kv in
                                                    sorted(s["files_scanned"].items())))
        if self.missing_inputs:
            out.append("  listed inputs NOT FOUND: %d (first: %s)" % (
                len(self.missing_inputs), self.missing_inputs[0]))
        out.append("  requirements: %d  by status: %s  vintage known/unknown: %d/%d" % (
            s["required"], ", ".join("%s=%d" % kv for kv in sorted(s["by_status"].items())),
            s["vintage_known"], s["vintage_unknown"]))
        for r in sorted(self.requirements, key=lambda x: (x.engine, x.status, x.package)):
            ev = r.evidence[0] if r.evidence else ("", "", "", "")
            out.append("  %-7s %-24s %-11s %-14s %s:%s (%d)  vintage=%s:%s" % (
                r.engine, r.package, r.status, r.installed_version or "-", ev[0], ev[1],
                len(r.evidence), r.vintage.get("kind", "unknown"),
                r.vintage.get("value", "unknown")))
        for e, es in self.scans.items():
            if es.unrecognised:
                top = sorted(es.unrecognised.items(), key=lambda kv: -kv[1])[:15]
                out.append("  %s unrecognised first tokens (top 15): %s" % (
                    e, ", ".join("%s(%d)" % kv for kv in top)))
        if self.verdict == "REFUSE":
            out.append(self.refusal_text())
        return "\n".join(out)


# ----------------------------------------------------------------------------------------------
# Drivers
# ----------------------------------------------------------------------------------------------
def _load_known_packages(path):
    out = {}
    for ln in _read_text(path).splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        parts = ln.split("\t") if "\t" in ln else ln.split(None, 1)
        pkg = parts[0].strip().lower()
        cmds = tuple(c.strip().lower() for c in (parts[1] if len(parts) > 1 else pkg
                                                   ).replace(" ", ",").split(",") if c.strip())
        out[pkg] = cmds or (pkg,)
    return out


def _archive_mtime_date(root, files=None):
    newest = 0.0
    exts = STATA_EXT + R_EXT + PY_EXT + OCT_EXT + JL_EXT
    for p in _walk_files(root, exts, files):
        try:
            newest = max(newest, os.path.getmtime(p))
        except OSError:
            pass
    if not newest:
        return None
    return _dt.datetime.fromtimestamp(newest, _dt.timezone.utc).strftime("%Y-%m-%d")


def scan(root, engines=ENGINES, files=None, known_packages=None):
    scans = {}
    for e in engines:
        if e not in SCANNERS:
            raise ValueError("unknown engine %r (choose from %s)" % (e, ",".join(ENGINES)))
        if e == "stata":
            scans[e] = scan_stata(root, files, known_packages)
        else:
            scans[e] = SCANNERS[e](root, files)
    return scans


def preflight(root, deposit_date=None, engines=ENGINES, files=None, known_packages=None,
              stata_adopaths=(), r_libs=(), octave_pkgdirs=(), julia_project=None,
              python_exe=None, probe_engines=False, online=False, dry_run=False,
              scan_only=False, env_only=False):
    """The one call a case runner makes. Returns a Report; the caller decides on rep.verdict.
    env_only=True checks ONLY the trees passed explicitly (no host defaults) -- for tests and
    for hermetic environments."""
    root = os.path.abspath(root)
    missing_inputs = []
    if files is not None:
        # an explicit inventory: relative entries are relative to the case root; an entry that
        # does not exist is a staging defect and is REPORTED (a silent empty scan would read as
        # a false PASS)
        norm = []
        for f in files:
            f = f.strip()
            if not f:
                continue
            path = f if os.path.isabs(f) else os.path.join(root, f)
            if os.path.isfile(path):
                norm.append(path)
            else:
                missing_inputs.append(f)
        files = norm
    if deposit_date:
        try:
            _dt.datetime.strptime(deposit_date, "%Y-%m-%d")
        except (ValueError, TypeError):
            raise ValueError("deposit_date must be a real calendar date YYYY-MM-DD, got %r"
                             % (deposit_date,))
    scans = scan(root, engines, files, known_packages)
    src = "argument"
    if not deposit_date:
        deposit_date = _archive_mtime_date(root, files)
        src = "archive-mtime" if deposit_date else "none"
    if not scan_only:
        for e, es in scans.items():
            if e == "stata":
                check_stata(es, root, stata_adopaths, probe_engines, env_only)
            elif e == "r":
                check_r(es, r_libs, probe_engines, env_only)
            elif e == "python":
                check_python(es, python_exe)
            elif e == "octave":
                check_octave(es, octave_pkgdirs, probe_engines, env_only)
            elif e == "julia":
                check_julia(es, julia_project, probe_engines, env_only)
    pin_vintages(scans, deposit_date, online)
    mode = "scan" if scan_only else ("dry-run" if dry_run else "preflight")
    return Report(root, scans, deposit_date, src, mode, missing_inputs)


def require(root, **kw):
    """Run preflight and refuse (SystemExit 3, list on stdout) unless every requirement is met.
    Returns the Report on PASS."""
    rep = preflight(root, **kw)
    if rep.verdict == "REFUSE":
        print(rep.refusal_text())
        raise SystemExit(3)
    return rep


# ----------------------------------------------------------------------------------------------
# Selftest: synthetic fixtures written for this selftest and built in a tempdir (package names
# only), assertions on derivation, environment check, vintage pins and the refuse contract.
# ----------------------------------------------------------------------------------------------
_FIX_DO_MAIN = """\
* master do-file of a synthetic deposit
clear all
set more off
cap ssc install reghdfe, replace
capture which ivreg2
if _rc ssc install ivreg2
net install synthpkg, from("http://example.invalid/stata") replace
adopath ++ "ado"
set scheme burd
/* a block comment mentioning
   esttab that must not count */
// esttab in a line comment must not count either
program define mytab
    syntax varlist
    display "local program"
end
mytab price
quietly reghdfe y x, absorb(id year) cluster(id)   // uses reghdfe
bysort id: egen m = nvals(a)
eststo: reg y x
esttab using out.tex, ///
    replace
qui gcollapse (mean) y, by(id)
`cmdname' y x
mata:
    r = mm_quantile(x, 1, 0.5)
end
localado y
"""

_FIX_DO_DELIM = """\
#delimit ;
capture noisily
   winsor2 y, cuts(1 99)
   replace;
#delimit cr
local pkgs "ftools coefplot"
foreach p of local pkgs {
    cap which `p'
    if _rc != 0 ssc install `p'
}
foreach q in binscatter {
    ssc install `q', replace
}
local more "vincenty keeporder"
foreach z in "`more'" {
    ssc install `z'
}
"""

_FIX_ADO_LOCAL = """\
*! version 2.1.0  14mar2019
program define localado
    syntax varlist
end
"""

_FIX_R = """\
library(fixest)
require("data.table")
pacman::p_load(dplyr, ggplot2)
x <- haven::read_dta("d.dta")   # haven via namespace
library(stats)
# library(notapackage) in a comment must not count
install.packages("sandwich")
remotes::install_github("user/somegithubpkg")
"""

_FIX_R_SESSION = """\
R version 4.3.1
attached base packages:
[1] stats graphics
other attached packages:
[1] fixest_0.11.2  data.table_1.14.8
loaded via a namespace (and not attached):
[1] sandwich_3.0-2
"""

_FIX_PY = """\
import os, sys
import numpy as np
from scipy import optimize
import localhelper
from pkg_that_is_not_installed_anywhere import thing
"""

_FIX_REQ = "numpy==1.26.4\nscipy>=1.11\n"

_FIX_M = """\
pkg load statistics optim
% pkg load io in a comment must not count
pkg load somemissingoctpkg
"""

_FIX_JL = """\
using LinearAlgebra, Statistics
using DataFrames, CSV: read
import Optim
# using Commented
Pkg.add("JSON")
"""

_FIX_MANIFEST = """\
# This file is machine-generated
julia_version = "1.9.0"
manifest_format = "2.0"

[[deps.DataFrames]]
version = "1.6.1"

[[deps.CSV]]
version = "0.10.11"

[[deps.Statistics]]
uuid = "10745b16-79ce-11e8-11f9-7d13ad32a3b2"
"""


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _build_fixture(base):
    arc = os.path.join(base, "archive")
    _write(os.path.join(arc, "code", "main.do"), _FIX_DO_MAIN)
    _write(os.path.join(arc, "code", "delim.do"), _FIX_DO_DELIM)
    _write(os.path.join(arc, "ado", "l", "localado.ado"), _FIX_ADO_LOCAL)
    _write(os.path.join(arc, "r", "analysis.R"), _FIX_R)
    _write(os.path.join(arc, "r", "sessionInfo.txt"), _FIX_R_SESSION)
    _write(os.path.join(arc, "py", "leg.py"), _FIX_PY)
    _write(os.path.join(arc, "py", "localhelper.py"), "X = 1\n")
    _write(os.path.join(arc, "py", "requirements.txt"), _FIX_REQ)
    _write(os.path.join(arc, "oct", "run.m"), _FIX_M)
    _write(os.path.join(arc, "jl", "run.jl"), _FIX_JL)
    _write(os.path.join(arc, "jl", "Manifest.toml"), _FIX_MANIFEST)
    # a fake Stata PLUS tree with two of the packages, an R library with one, an Octave pkg dir
    plus = os.path.join(base, "fake_plus")
    _write(os.path.join(plus, "r", "reghdfe.ado"), "*! version 6.12.3 08aug2023\nprogram reghdfe\nend\n")
    _write(os.path.join(plus, "e", "esttab.ado"), "*! version 3.31 06feb2023\nprogram esttab\nend\n")
    _write(os.path.join(plus, "s", "scheme-burd.scheme"), "#!\n")
    rlib = os.path.join(base, "fake_rlib")
    _write(os.path.join(rlib, "fixest", "DESCRIPTION"), "Package: fixest\nVersion: 0.11.2\n")
    _write(os.path.join(rlib, "pacman", "DESCRIPTION"), "Package: pacman\nVersion: 0.5.1\n")
    octd = os.path.join(base, "fake_oct", "statistics-1.6.3")
    os.makedirs(octd, exist_ok=True)
    os.makedirs(os.path.join(base, "fake_oct", "optim-1.6.2"), exist_ok=True)
    jproj = os.path.join(base, "fake_julia")
    _write(os.path.join(jproj, "Manifest.toml"),
           '[[deps.DataFrames]]\nversion = "1.6.1"\n[[deps.Optim]]\nversion = "1.7.6"\n')
    return arc, plus, rlib, os.path.join(base, "fake_oct"), jproj


def selftest(keep=False):
    base = tempfile.mkdtemp(prefix="package_preflight_selftest_")
    results = []

    def check(name, cond, detail=""):
        results.append((name, bool(cond), detail))

    try:
        arc, plus, rlib, octd, jproj = _build_fixture(base)
        # ---- 1. derivation (scan only) ----
        rep = preflight(arc, deposit_date="2021-06-15", scan_only=True)
        st = rep.scans["stata"]
        names = set(st.reqs)
        check("stata: ssc install seen", "reghdfe" in names and st.reqs["reghdfe"].deposit_installs)
        check("stata: which + conditional install seen", "ivreg2" in names)
        check("stata: net install with from() seen", "synthpkg" in names and
              st.reqs["synthpkg"].source == "net" and "example.invalid" in st.reqs["synthpkg"].source_url)
        check("stata: set scheme -> scheme-burd", "scheme-burd" in names)
        check("stata: command name -> package (esttab/eststo -> estout)", "estout" in names and
              {"esttab", "eststo"} <= set(st.reqs["estout"].commands))
        check("stata: gcollapse -> gtools", "gtools" in names)
        check("stata: egen nvals -> egenmore", "egenmore" in names)
        check("stata: mm_ call -> moremata", "moremata" in names)
        check("stata: #delimit ; block -> winsor2", "winsor2" in names)
        check("stata: foreach/local install idiom expanded",
              {"ftools", "coefplot", "binscatter"} <= names and st.reqs["ftools"].deposit_installs
              and st.reqs["binscatter"].deposit_installs)
        check("stata: `if _rc ssc install` marks deposit_installs", st.reqs["ivreg2"].deposit_installs)
        check("stata: foreach-in over a quoted macro expands the local, never names the macro",
              {"vincenty", "keeporder"} <= names and "more" not in names)
        check("stata: local program excluded", "mytab" not in names and "mytab" in st.local_programs)
        check("stata: shipped .ado recognised", "localado" in st.shipped and
              st.shipped["localado"][2] == "2.1.0" and st.shipped["localado"][3] == "2019-03-14")
        check("stata: comment-only mentions do not count",
              all(e[2] != "command" or "comment" not in e[3] for e in st.reqs["estout"].evidence)
              and len(st.reqs["estout"].evidence) == 2)
        check("stata: dynamic command listed", any("`cmdname'" in t for (_, _, t) in st.dynamic_commands))
        check("stata: adopath declared", st.adopaths == ["ado"])
        check("stata: core commands pruned from the unrecognised report",
              "clear" not in st.unrecognised and "set" not in st.unrecognised)
        r_ = rep.scans["r"]
        check("r: library/require/p_load/namespace/install seen",
              {"fixest", "data.table", "dplyr", "ggplot2", "haven", "sandwich", "pacman",
               "somegithubpkg"} <= set(r_.reqs))
        check("r: base package marked base", r_.reqs["stats"].status == "base")
        check("r: comment mention ignored", "notapackage" not in r_.reqs)
        check("r: sessionInfo transcript parsed", any(k == "sessionInfo" and v.get("fixest") == "0.11.2"
                                                      for (_, k, v) in r_.lockfiles))
        py = rep.scans["python"]
        check("python: stdlib + local excluded, third-party kept",
              "numpy" in py.reqs and "scipy" in py.reqs and "os" not in py.reqs
              and "localhelper" not in py.reqs
              and "pkg_that_is_not_installed_anywhere" in py.reqs)
        check("python: requirements.txt parsed", any(k == "requirements" and v.get("numpy") == "1.26.4"
                                                     for (_, k, v) in py.lockfiles))
        oc = rep.scans["octave"]
        check("octave: pkg load names", {"statistics", "optim", "somemissingoctpkg"} == set(oc.reqs))
        jl = rep.scans["julia"]
        check("julia: using/import minus stdlib + Pkg.add",
              {"DataFrames", "CSV", "Optim", "JSON"} == set(jl.reqs))
        check("julia: Manifest.toml parsed", any(k == "Manifest.toml" and v.get("DataFrames") == "1.6.1"
                                                 for (_, k, v) in jl.lockfiles))
        check("scan mode never checks the environment",
              all(r.status in ("unchecked", "base") for r in rep.requirements))
        # ---- 2. preflight against the fake environments ----
        rep2 = preflight(arc, deposit_date="2021-06-15", stata_adopaths=[plus], r_libs=[rlib],
                         octave_pkgdirs=[octd], julia_project=jproj, python_exe=sys.executable,
                         env_only=True)
        s2 = rep2.scans["stata"].reqs
        check("stata: present via PLUS tree", s2["reghdfe"].status == "present" and
              s2["reghdfe"].installed_version == "6.12.3")
        check("stata: scheme present via .scheme file", s2["scheme-burd"].status == "present")
        check("stata: shipped ado -> shipped + header vintage",
              s2["localado"].status == "shipped" and
              s2["localado"].vintage["kind"] == "shipped-ado-header" and
              s2["localado"].vintage["date"] == "2019-03-14")
        check("stata: missing detected (ivreg2, gtools)", s2["ivreg2"].status == "missing"
              and s2["gtools"].status == "missing")
        check("stata: SSC vintage = wayback candidate, value unknown offline",
              s2["ivreg2"].vintage["kind"] == "wayback-candidate" and
              s2["ivreg2"].vintage["value"] == "unknown" and
              "/web/20210615/" in s2["ivreg2"].vintage["capture_url"])
        check("stata: install line emitted", s2["ivreg2"].install_line == "ssc install ivreg2, replace")
        r2 = rep2.scans["r"].reqs
        check("r: present with DESCRIPTION version", r2["fixest"].status == "present" and
              r2["fixest"].installed_version == "0.11.2")
        check("r: missing detected", r2["dplyr"].status == "missing")
        check("r: deposit lockfile vintage wins", r2["fixest"].vintage["kind"] == "deposit-lockfile"
              and r2["fixest"].vintage["value"] == "0.11.2")
        check("r: CRAN date snapshot pin", r2["dplyr"].vintage["kind"] == "snapshot-url" and
              r2["dplyr"].vintage["value"].endswith("/cran/2021-06-15"))
        p2 = rep2.scans["python"].reqs
        missing_py = [k for k in p2 if k.startswith("pkg")]
        check("python: missing detected", missing_py and p2[missing_py[0]].status == "missing")
        check("python: numpy status resolved from interpreter",
              p2["numpy"].status in ("present", "missing"))
        check("python: lockfile vintage for numpy", p2["numpy"].vintage["value"] == "1.26.4")
        o2 = rep2.scans["octave"].reqs
        check("octave: present/missing from pkg dirs", o2["statistics"].status == "present" and
              o2["statistics"].installed_version == "1.6.3" and
              o2["somemissingoctpkg"].status == "missing")
        j2 = rep2.scans["julia"].reqs
        check("julia: present/missing from project Manifest", j2["DataFrames"].status == "present"
              and j2["JSON"].status == "missing")
        check("julia: deposit Manifest vintage", j2["CSV"].vintage["value"] == "0.10.11")
        check("preflight verdict REFUSE with missing", rep2.verdict == "REFUSE")
        txt = rep2.refusal_text()
        check("refusal text names each missing package with a line",
              "ivreg2" in txt and "gtools" in txt and "dplyr" in txt and "code/main.do:" in txt)
        # ---- 3. the refuse contract (must trip) and dry-run (must not) ----
        tripped = False
        try:
            require(arc, deposit_date="2021-06-15", stata_adopaths=[plus], r_libs=[rlib],
                    octave_pkgdirs=[octd], julia_project=jproj, python_exe=sys.executable,
                    env_only=True)
        except SystemExit as e:
            tripped = (e.code == 3)
        check("require() exits 3 on a missing package (must-trip)", tripped)
        rep3 = preflight(arc, deposit_date="2021-06-15", stata_adopaths=[plus], r_libs=[rlib],
                         octave_pkgdirs=[octd], julia_project=jproj, python_exe=sys.executable,
                         dry_run=True, env_only=True)
        check("dry-run reports, never refuses", rep3.verdict == "DRY-RUN" and len(rep3.missing) >= 4)
        # ---- 4. unknown-env is not present ----
        bare = os.path.join(base, "bare")
        _write(os.path.join(bare, "one.do"), "ivreg2 y (x = z), cluster(id)\n")
        rep4 = preflight(bare, deposit_date="2021-06-15", engines=("stata",), stata_adopaths=[],
                         env_only=True)
        st4 = rep4.scans["stata"].reqs
        check("stata: unknown-env when no ado tree at all",
              st4["ivreg2"].status == "unknown-env" and "no Stata ado tree" in st4["ivreg2"].note)
        check("stata: the deposit's own ado dir counts as a tree (missing, not unknown-env)",
              rep2.scans["stata"].reqs["ivreg2"].status == "missing" and
              any(d.endswith("ado") for d in rep2.scans["stata"].env["adopath_dirs"]))
        check("r: lockfile vintage keeps the install line",
              r2["sandwich"].vintage["kind"] == "deposit-lockfile" and
              r2["sandwich"].install_line.startswith("install.packages"))
        check("unknown-env refuses", rep4.verdict == "REFUSE")
        # ---- 5. deposit date defaulting + JSON/TSV round trip ----
        rep5 = preflight(arc, engines=("stata",), scan_only=True)
        check("deposit date defaults to archive mtime", rep5.deposit_date_source == "archive-mtime"
              and re.match(r"^\d{4}-\d{2}-\d{2}$", rep5.deposit_date or ""))
        jpath = os.path.join(base, "out.json")
        rep2.write_json(jpath)
        d = json.loads(_read_text(jpath))
        check("json round trip", d["verdict"] == "REFUSE" and
              d["summary"]["missing_or_unknown"] == len(rep2.missing) and
              d["engines"]["stata"]["requirements"][0]["package"] <=
              d["engines"]["stata"]["requirements"][-1]["package"])
        tpath = os.path.join(base, "out.tsv")
        rep2.write_tsv(tpath)
        check("tsv written with header", _read_text(tpath).startswith("engine\tpackage\tstatus"))
        # ---- 6. --known-packages extension ----
        kp = os.path.join(base, "known.tsv")
        _write(kp, "# pkg\tcommands\nmytoolkit\tlocalado,othercmd\n")
        rep6 = preflight(arc, deposit_date="2021-06-15", engines=("stata",), scan_only=True,
                         known_packages=_load_known_packages(kp))
        check("known-packages file extends the table",
              "mytoolkit" in rep6.scans["stata"].reqs)
        # ---- 7. logical-line parser on edge cases ----
        ll = list(stata_logical_lines("reg y x /// cont\n   z\n* comment\nuse a // t\n"))
        check("stata parser: /// joins, * and // stripped",
              ll == [(1, "reg y x z"), (4, "use a")])
        # ---- 8. false refusals (core Stata, a shipped .pkg, R/Python/Julia idioms) and silent passes
        #         (--files-from with a missing entry, a non-calendar --deposit-date) ----
        adv = os.path.join(base, "adv")
        _write(os.path.join(adv, "core.do"),
               "egen z = std(y)\negen m = rowmedian(a b c)\negen k = mode(x)\negen r = rowmiss(a b)\n"
               "egen p = rowpctile(a b), p(25)\ncapture which regress\ncap which laterprog\n"
               "laterprog y\nadjust x, pr\n"
               "#delimit ;\n* a comment that continues\n  esttab onto this line ;\nreg y x ;\n"
               "#delimit cr\n")
        _write(os.path.join(adv, "later.do"), "program define laterprog\n syntax varlist\nend\n")
        _write(os.path.join(adv, "ado", "mypkg.pkg"),
               "v 3\nd mypkg. synthetic\nd Distribution-Date: 20190501\nF m/mycmd.ado\n")
        _write(os.path.join(adv, "ado", "m", "mycmd.ado"), "*! version 1.0 01may2019\nprogram mycmd\nend\n")
        _write(os.path.join(adv, "usepkg.do"),
               "net install mypkg, from(\"`c(pwd)'/ado\") replace\nmycmd y x\n")
        rep8 = preflight(adv, deposit_date="2021-06-15", engines=("stata",), stata_adopaths=[plus],
                         env_only=True)
        s8 = rep8.scans["stata"].reqs
        check("stata: core egen functions (std/rowmedian/mode/rowmiss/rowpctile) are not requirements",
              not ({"_gstd", "egenmore", "egenmisc"} & set(s8)))
        check("stata: `which <core command>` and `which <program defined in a later file>` are not requirements",
              "regress" not in s8 and "laterprog" not in s8)
        check("stata: `adjust` ships with Stata (not in the community table)", "adjust" not in s8)
        check("stata: #delimit ; multi-line `*` comment does not count (esttab)", "estout" not in s8)
        check("stata: a deposit-shipped .pkg net-installed from the tree is `shipped` with its "
              "Distribution-Date as vintage",
              s8["mypkg"].status == "shipped" and s8["mypkg"].vintage["kind"] == "shipped-pkg"
              and s8["mypkg"].vintage["date"] == "2019-05-01")
        check("stata: the whole false-refusal fixture passes (PASS)", rep8.verdict == "PASS",
              rep8.refusal_text() if rep8.verdict != "PASS" else "")
        _write(os.path.join(adv, "r", "loop.R"),
               'pkgs <- c("fixest", "data.table")\nfor (p in pkgs) library(p, character.only = TRUE)\n'
               'if (!require(p, character.only=TRUE)) install.packages(p)\n'
               'lapply(pkgs, require, character.only = TRUE)\npacman::p_load(char = pkgs)\n'
               'unknownvar <- get_list()\nlibrary(unknownvar, character.only = TRUE)\n')
        rep8r = preflight(adv, deposit_date="2021-06-15", engines=("r",), r_libs=[rlib], env_only=True)
        r8 = rep8r.scans["r"]
        check("r: library(p, character.only=TRUE) expands the file's own vector literal, never names the variable",
              {"fixest", "data.table"} <= set(r8.reqs) and "p" not in r8.reqs
              and "pkgs" not in r8.reqs and "unknownvar" not in r8.reqs)
        check("r: a non-literal character.only argument is listed as dynamic", r8.dynamic_total >= 1)
        _write(os.path.join(adv, "py", "opt.py"),
               '"""Module doc.\n    import notarealdist_docstring\n"""\nimport numpy as np\n'
               "try:\n    import notarealdist_optional\nexcept ImportError:\n"
               "    notarealdist_optional = None\n"
               "try:\n    import notarealdist_both\nexcept ImportError:\n    pass\n"
               "import notarealdist_both\n")
        rep8p = preflight(adv, deposit_date="2021-06-15", engines=("python",), env_only=True)
        p8 = rep8p.scans["python"].reqs
        check("python: an `import` inside a docstring does not count", "notarealdist_docstring" not in p8)
        check("python: a try/except-ImportError import is missing-optional, not a refusal",
              p8["notarealdist_optional"].status == "missing-optional"
              and p8["notarealdist_optional"] not in rep8p.missing
              and p8["notarealdist_optional"].optional)
        check("python: one unguarded import of the same module makes it required (must-trip)",
              p8["notarealdist_both"].status == "missing" and not p8["notarealdist_both"].optional)
        _write(os.path.join(adv, "jl", "names.jl"),
               "using CSV: read, write\nimport DataFrames: DataFrame, nrow\n")
        rep8j = preflight(adv, deposit_date="2021-06-15", engines=("julia",), julia_project=jproj,
                          env_only=True)
        check("julia: `using A: x, y` names A only", set(rep8j.scans["julia"].reqs) == {"CSV", "DataFrames"})
        rep8f = preflight(adv, deposit_date="2021-06-15", engines=("stata",), stata_adopaths=[plus],
                          env_only=True, files=["core.do", "absent.do"])
        check("--files-from: relative entries resolve against the root; a missing entry REFUSES (must-trip)",
              rep8f.verdict == "REFUSE" and rep8f.missing_inputs == ["absent.do"]
              and "core.do" in rep8f.scans["stata"].files)
        bad_date = False
        try:
            preflight(adv, deposit_date="2021-13-45", engines=("stata",), scan_only=True)
        except ValueError:
            bad_date = True
        check("deposit_date that is not a calendar date is rejected (must-trip)", bad_date)
        # ---- 9. the Python 3.9 paths (stdlib fail-open, distribution mapping); core table ----
        # (a) the stdlib exclusion must not depend on sys.stdlib_module_names (absent < 3.10):
        #     force the attribute away, whatever interpreter runs this, and scan a file whose
        #     imports are all stdlib but one.
        py39 = os.path.join(base, "py39")
        _write(os.path.join(py39, "std.py"),
               "import os, sys, json, re, ast, csv, math, random, subprocess, tempfile\n"
               "import collections, itertools, functools, dataclasses, typing, pathlib\n"
               "import datetime, argparse, logging, unittest, urllib.request, http.client\n"
               "import xml.etree.ElementTree as ET\nfrom email import message\n"
               "import numpy as np\n")
        had_attr = hasattr(sys, "stdlib_module_names")
        saved = getattr(sys, "stdlib_module_names", None)
        try:
            if had_attr:
                del sys.stdlib_module_names
            no_attr_names = _py_stdlib()
            rep9 = preflight(py39, deposit_date="2021-06-15", engines=("python",),
                             python_exe=sys.executable, env_only=True)
        finally:
            if had_attr:
                sys.stdlib_module_names = saved
        p9 = rep9.scans["python"].reqs
        check("python: stdlib exclusion holds WITHOUT sys.stdlib_module_names (the 3.9 path): "
              "os/json/re/ast/... are not requirements, numpy is (must-hold)",
              {"os", "json", "re", "ast", "typing", "urllib", "xml", "email", "http",
               "dataclasses"} <= no_attr_names and "numpy" not in no_attr_names
              and set(p9) == {"numpy"} and "vendored-list" in rep9.scans["python"].env.get(
                  "stdlib_names_source", ""),
              "requirements booked: %s" % sorted(p9))
        check("python: a stdlib-only file never refuses on the 3.9 path (no bogus missing list)",
              not [r for r in rep9.missing if r.package != "numpy"],
              ", ".join(r.package for r in rep9.missing))
        # (b) the vendored list covers THIS interpreter's own stdlib names (drift guard; on 3.10+
        #     against sys.stdlib_module_names, below that against the stdlib directory listing)
        if had_attr:
            extra = {n for n in saved if n not in _STDLIB_MODULE_NAMES
                     and not _stdlib_dir_noise(n)}
            src = "sys.stdlib_module_names"
        else:
            extra = _interpreter_stdlib_names() - _STDLIB_MODULE_NAMES
            src = "the interpreter's stdlib directory"
        check("python: the vendored stdlib list covers this interpreter's stdlib (%s, %d.%d)"
              % (src, sys.version_info[0], sys.version_info[1]), not extra,
              "not vendored: %s" % sorted(extra))
        # (b') a python.org CPython 3.9 stdlib dir ships `xxlimited` / `xxsubtype` (no leading
        #     underscore) in lib-dynload; a filter of test/_test/_xx alone would count them as
        #     drift. A synthetic stdlib dir holding exactly that layout (plus the
        #     _test*/_xx* modules, `test`, sysconfigdata, a distribution's site hooks) must
        #     yield only real module names -- and a genuinely unvendored name must still be
        #     caught, so the guard keeps its teeth.
        std9 = os.path.join(base, "stdlib9")
        for rel in ("os.py", os.path.join("json", "__init__.py"), os.path.join("test", "__init__.py"),
                    "_sysconfigdata__darwin_darwin.py", "sitecustomize.py", "usercustomize.py",
                    "_distutils_system_mod.py", "synthdriftmod.py", "LICENSE.txt",
                    os.path.join("__pycache__", "os.cpython-39.pyc"),
                    os.path.join("site-packages", "README.txt"),
                    os.path.join("lib-dynload", "xxlimited.cpython-39-darwin.so"),
                    os.path.join("lib-dynload", "xxlimited_35.cpython-39-darwin.so"),
                    os.path.join("lib-dynload", "xxsubtype.cpython-39-darwin.so"),
                    os.path.join("lib-dynload", "_xxtestfuzz.cpython-39-darwin.so"),
                    os.path.join("lib-dynload", "_xxsubinterpreters.cpython-39-darwin.so"),
                    os.path.join("lib-dynload", "_testcapi.cpython-39-darwin.so"),
                    os.path.join("lib-dynload", "math.cpython-39-darwin.so"),
                    os.path.join("lib-dynload", "_json.cpython-39-darwin.so")):
            _write(os.path.join(std9, rel), "")
        seen9 = _interpreter_stdlib_names(std9)
        check("python: a stdlib dir shipping xxlimited/xxsubtype (no leading underscore, as a "
              "python.org 3.9 does), _xx*/_test*/test, sysconfigdata and site hooks yields only "
              "real module names (must-hold)",
              seen9 == {"os", "json", "math", "_json", "synthdriftmod"},
              "names seen: %s" % sorted(seen9))
        check("python: the drift guard catches a genuinely unvendored stdlib name",
              seen9 - _STDLIB_MODULE_NAMES == {"synthdriftmod"},
              "extra: %s" % sorted(seen9 - _STDLIB_MODULE_NAMES))
        # (c) areg / suest: core Stata, never a requirement, never `unrecognised`;
        #     `which areg` books nothing
        core = os.path.join(base, "core9")
        _write(os.path.join(core, "core.do"),
               "areg y x, absorb(id) cluster(id)\nquietly suest m1 m2\nsureg (y1 x) (y2 z)\n"
               "newey y x, lag(2)\ndestring v, replace\ncap which areg\nwhich suest\n"
               "cap which tokennotintable\ntokennotintable y x\n"
               "misstable summarize y\nicc y id\ntsfilter hp yhp = y\ndrawnorm a b\n"
               "binreg y x\npcorr y x z\nstjoin\ndataex\ncap which misstable\n")
        rep9s = preflight(core, deposit_date="2021-06-15", engines=("stata",),
                          stata_adopaths=[plus], env_only=True)
        s9 = rep9s.scans["stata"]
        check("stata: areg/suest (and sureg/newey/destring) are core -- not requirements, not "
              "unrecognised; `which areg` books nothing",
              not set(s9.reqs) and not ({"areg", "suest", "sureg", "newey", "destring"}
                                        & set(s9.unrecognised)) and rep9s.verdict == "PASS",
              "reqs=%s unrecognised=%s" % (sorted(s9.reqs), sorted(s9.unrecognised)))
        check("stata: `which <token in neither table>` is listed as unrecognised for the reviewer, "
              "never booked as a requirement from `which` alone",
              "tokennotintable" in s9.unrecognised and "tokennotintable" not in s9.reqs)
        check("stata: a program defined in a LATER file is pruned from `unrecognised` too",
              "laterprog" not in rep8.scans["stata"].unrecognised)
        check("stata: misstable/icc/tsfilter/drawnorm/binreg/pcorr/stjoin/dataex are core -- not "
              "unrecognised, `which misstable` books nothing",
              not ({"misstable", "icc", "tsfilter", "drawnorm", "binreg", "pcorr", "stjoin",
                    "dataex"} & set(s9.unrecognised)) and "misstable" not in s9.reqs,
              "unrecognised=%s" % sorted(s9.unrecognised))
        # (d) table integrity: a core name can never shadow a community command (the `which`
        #     path consults BUILTIN_STATA_COMMANDS before booking)
        community = set(KNOWN_STATA_PACKAGES) | {c for v in KNOWN_STATA_PACKAGES.values()
                                                  for c in v}
        clash = BUILTIN_STATA_COMMANDS & community
        check("stata: BUILTIN_STATA_COMMANDS shares no name with the community table",
              not clash, "clash: %s" % sorted(clash))
        # (e) module -> distribution mapping must not depend on importlib.metadata.
        #     packages_distributions (3.10+): a synthetic site dir with two distributions whose
        #     import names differ from their names (one declares top_level.txt, one only a
        #     RECORD); the backport must map both, and a preflight on the 3.9 path (function
        #     forced away, whatever interpreter runs this) must book the DISTRIBUTION and read
        #     it present (an empty mapping would book the module name as missing -> a refusal
        #     on 3.9 only).
        site = os.path.join(base, "site9")
        _write(os.path.join(site, "synthdistname-1.2.3.dist-info", "METADATA"),
               "Metadata-Version: 2.1\nName: synthdistname\nVersion: 1.2.3\n")
        _write(os.path.join(site, "synthdistname-1.2.3.dist-info", "top_level.txt"), "synthmod\n")
        _write(os.path.join(site, "synthmod", "__init__.py"), "x = 1\n")
        _write(os.path.join(site, "othersynth-0.1.dist-info", "METADATA"),
               "Metadata-Version: 2.1\nName: othersynth\nVersion: 0.1\n")
        _write(os.path.join(site, "othersynth-0.1.dist-info", "RECORD"),
               "othermod/__init__.py,,\nothersynth-0.1.dist-info/METADATA,,\n")
        _write(os.path.join(site, "othermod", "__init__.py"), "y = 2\n")
        bp = _packages_distributions_backport(_md.distributions(path=[site]))
        check("python: the packages_distributions backport maps top_level.txt-declared and "
              "RECORD-inferred import names to their distributions (must-hold on 3.9)",
              bp.get("synthmod") == ["synthdistname"] and bp.get("othermod") == ["othersynth"],
              "mapping=%s" % bp)
        pydist = os.path.join(base, "pydist9")
        _write(os.path.join(pydist, "run.py"), "import os\nimport synthmod\nfrom othermod import y\n")
        had_fn = hasattr(_md, "packages_distributions")
        saved_fn = getattr(_md, "packages_distributions", None)
        sys.path.insert(0, site)
        try:
            if had_fn:
                del _md.packages_distributions
            rep9p = preflight(pydist, deposit_date="2021-06-15", engines=("python",),
                              python_exe=sys.executable, env_only=True)
        finally:
            if had_fn:
                _md.packages_distributions = saved_fn
            sys.path.remove(site)
        p9p = rep9p.scans["python"].reqs
        check("python: WITHOUT packages_distributions (the 3.9 path) an installed distribution "
              "whose name differs from its import name is booked by distribution and read "
              "present -- no refusal (must-hold)",
              set(p9p) == {"synthdistname", "othersynth"} and rep9p.verdict == "PASS"
              and all(r.status == "present" for r in p9p.values())
              and "backport" in rep9p.scans["python"].env.get("module_dist_mapping_source", ""),
              "reqs=%s verdict=%s" % ({k: r.status for k, r in p9p.items()}, rep9p.verdict))
        # ---- 10. the report a case writes under logs/ names no absolute host path: HOME and R_LIBS point into
        #          the fixture tree, so the default trees (a Stata PLUS tree, an R user library, an Octave package
        #          dir, a Julia environment) lie under the home directory and the R_LIBS library outside it ----
        home10 = os.path.join(base, "home")
        _write(os.path.join(home10, "ado", "plus", "r", "reghdfe.ado"),
               "*! version 6.12.3 08aug2023\nprogram reghdfe\nend\n")
        _write(os.path.join(home10, "R", "x86_64-pc-linux-gnu-library", "4.3", "dplyr", "DESCRIPTION"),
               "Package: dplyr\nVersion: 1.1.2\n")
        os.makedirs(os.path.join(home10, "octave", "statistics-1.6.3"), exist_ok=True)
        _write(os.path.join(home10, ".julia", "environments", "v1.9", "Manifest.toml"),
               '[[deps.DataFrames]]\nversion = "1.6.1"\n')
        rlibs10 = os.path.join(base, "site_rlib")
        _write(os.path.join(rlibs10, "fixest", "DESCRIPTION"), "Package: fixest\nVersion: 0.11.2\n")
        case10 = os.path.join(base, "case10")
        _write(os.path.join(case10, "code", "main.do"),
               'adopath ++ "ado"\nreghdfe y x, absorb(id)\nlocalado y\nivreg2 y (x = z)\n')
        _write(os.path.join(case10, "ado", "l", "localado.ado"), _FIX_ADO_LOCAL)
        _write(os.path.join(case10, "r", "a.R"), "library(fixest)\nlibrary(dplyr)\n")
        _write(os.path.join(case10, "py", "leg.py"), "import numpy\n")
        _write(os.path.join(case10, "oct", "run.m"), "pkg load statistics\n")
        _write(os.path.join(case10, "jl", "run.jl"), "using DataFrames\n")
        env_names = ("HOME", "USERPROFILE", "R_LIBS", "R_LIBS_USER", "R_LIBS_SITE", "STATA_ADOPATH",
                     "JULIA_PROJECT", "JULIA_DEPOT_PATH")
        saved_env = {k: os.environ.get(k) for k in env_names}
        try:
            for k in env_names:
                os.environ.pop(k, None)
            os.environ["HOME"] = os.environ["USERPROFILE"] = home10
            os.environ["R_LIBS"] = rlibs10
            rep10 = preflight(case10, deposit_date="2021-06-15", python_exe=sys.executable)
            json10 = os.path.join(case10, "logs", "package_preflight.json")
            rep10.write_json(json10)
            text10 = rep10.text()
        finally:
            for k, v in saved_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        d10 = json.loads(_read_text(json10))
        strings10, stack = [], [d10]
        while stack:
            item = stack.pop()
            if isinstance(item, dict):
                stack.extend(item.keys())
                stack.extend(item.values())
            elif isinstance(item, list):
                stack.extend(item)
            elif isinstance(item, str):
                strings10.append(item)
        absolute10 = sorted({s for s in strings10 if os.path.isabs(s) or base in s})
        e10 = d10["engines"]
        found10 = {(e, r["package"]): r["found_at"] for e in e10 for r in e10[e]["requirements"]}
        check("report: with HOME and R_LIBS in the fixture tree, the preflight JSON written to the case's logs/ "
              "holds no absolute path (under the case root relative, under HOME ~/..., elsewhere "
              "<path>/<basename>) and the printed text names the root without its directories (must-hold)",
              not absolute10 and base not in text10
              and "ado" in e10["stata"]["env"]["adopath_dirs"]
              and os.path.join("~", "ado", "plus") in e10["stata"]["env"]["adopath_dirs"]
              and found10[("stata", "reghdfe")] == os.path.join("~", "ado", "plus", "r", "reghdfe.ado")
              and found10[("stata", "localado")] == os.path.join("ado", "l", "localado.ado")
              and "<path>/site_rlib" in e10["r"]["env"]["lib_dirs"]
              and found10[("r", "fixest")] == "<path>/fixest"
              and found10[("r", "dplyr")] == os.path.join("~", "R", "x86_64-pc-linux-gnu-library", "4.3", "dplyr")
              and e10["python"]["env"]["interpreter"] == _report_path(sys.executable, case10, home10)
              and found10[("octave", "statistics")] == os.path.join("~", "octave", "statistics-1.6.3")
              and found10[("julia", "DataFrames")] == os.path.join("~", ".julia", "environments", "v1.9",
                                                                     "Manifest.toml")
              and rep10.scans["r"].env["lib_dirs"][0] == rlibs10,
              "absolute: %s" % absolute10[:5])
    finally:
        if keep:
            print("selftest fixtures kept under %s" % base)
        else:
            shutil.rmtree(base, ignore_errors=True)
    n_ok = sum(1 for (_, ok, _) in results if ok)
    for name, ok, detail in results:
        print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, (" -- " + detail) if detail else ""))
    print("package_preflight selftest: %d/%d PASS" % (n_ok, len(results)))
    docs_line, docs_ok = _docs_state_this_count(len(results))
    print(docs_line)
    return 0 if (n_ok == len(results) and docs_ok) else 1


def _docs_state_this_count(n):
    """The stated row of this tool's own documentation -- the `Selftest: N checks (...)` line that
    opens a line of the module docstring above -- names the selftest count; it must equal the
    suite, so a check added without restating the count fails here. The row travels with the
    file, so the check reads the same in and out of the tree. Not a numbered check: the count
    it guards does not include it."""
    rows = re.findall(r"(?m)^Selftest: (\d+) checks\b", __doc__ or "")
    if not rows:
        return ("  docs: the module docstring has no `Selftest: N checks` row -- suite has %d: "
                "MISSING (restore the stated row)" % n, False)
    stated = [int(x) for x in rows]
    ok = all(v == n for v in stated)
    return ("  docs: the stated row says %s -- suite has %d: %s" % (
        "/".join(str(v) for v in stated), n,
        "CONSISTENT" if ok else "MISMATCH (update the `Selftest:` row in the module docstring)"), ok)


# ----------------------------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------------------------
def _common(ap):
    ap.add_argument("root", help="case folder (or any directory of scripts)")
    ap.add_argument("--engines", default=",".join(ENGINES),
                    help="comma list from %s (default all)" % ",".join(ENGINES))
    ap.add_argument("--deposit-date", default=None, help="YYYY-MM-DD; default: newest code mtime")
    ap.add_argument("--files-from", default=None,
                    help="file listing the paths to scan (one per line; overrides the walk)")
    ap.add_argument("--known-packages", default=None,
                    help="TSV extending KNOWN_STATA_PACKAGES: package<TAB>cmd1,cmd2")
    ap.add_argument("--json", default=None, help="write the full record here")
    ap.add_argument("--tsv", default=None, help="write the one-row-per-requirement table here")
    ap.add_argument("--quiet", action="store_true", help="print only the verdict line")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="derive the requirements only (touches no environment)")
    _common(s)
    p = sub.add_parser("preflight", help="derive, check the environment, pin; refuse on missing")
    _common(p)
    p.add_argument("--stata-adopath", action="append", default=[], help="Stata ado tree (repeatable)")
    p.add_argument("--r-lib", action="append", default=[], help="R library dir (repeatable)")
    p.add_argument("--octave-pkgdir", action="append", default=[], help="Octave packages dir")
    p.add_argument("--julia-project", default=None, help="Julia project dir (Manifest.toml)")
    p.add_argument("--python", default=None, help="python interpreter to check (default: this one)")
    p.add_argument("--probe-engines", action="store_true",
                   help="also ask Rscript/octave-cli for their package lists (launches engines)")
    p.add_argument("--online", action="store_true",
                   help="query the web archive / package index for dated vintages (network)")
    p.add_argument("--dry-run", action="store_true", help="report only; never refuse; exit 0")
    p.add_argument("--env-only", action="store_true",
                   help="check only the trees passed explicitly (no host defaults)")
    t = sub.add_parser("selftest", help="synthetic fixtures in a tempdir; assert the contract")
    t.add_argument("--keep", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        return selftest(args.keep)
    engines = tuple(e.strip() for e in args.engines.split(",") if e.strip())
    files = None
    if args.files_from:
        files = [ln.rstrip("\n") for ln in _read_text(args.files_from).splitlines() if ln.strip()]
    known = _load_known_packages(args.known_packages) if args.known_packages else None
    if not os.path.isdir(args.root):
        print("package_preflight: not a directory: %s" % args.root)
        return 2
    kw = dict(deposit_date=args.deposit_date, engines=engines, files=files, known_packages=known)
    if args.cmd == "scan":
        rep = preflight(args.root, scan_only=True, **kw)
    else:
        rep = preflight(args.root, stata_adopaths=args.stata_adopath, r_libs=args.r_lib,
                        octave_pkgdirs=args.octave_pkgdir, julia_project=args.julia_project,
                        python_exe=args.python, probe_engines=args.probe_engines,
                        online=args.online, dry_run=args.dry_run, env_only=args.env_only, **kw)
    if args.json:
        rep.write_json(args.json)
    if args.tsv:
        rep.write_tsv(args.tsv)
    if not any(es.files for es in rep.scans.values()):
        print("package_preflight: nothing to scan under %s (no %s files) -- inputs not staged?"
              % (args.root, "/".join(engines)))
        return 2
    if args.quiet:
        s = rep.summary()
        print("package_preflight %s: %d required, %d missing/unknown" % (
            rep.verdict, s["required"], s["missing_or_unknown"]))
    else:
        print(rep.text())
    if rep.verdict == "REFUSE":
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
