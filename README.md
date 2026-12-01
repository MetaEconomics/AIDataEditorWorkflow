# AIDataEditorWorkflow

Open-source tools and an LLM workflow specification for verifying the
reproducibility of economics papers.

**The deliverable is [`WORKFLOW.md`](WORKFLOW.md).** It is written for an
LLM operator: stage one paper's materials, point the LLM at that file, and
it specifies phase by phase what to run, what to record, and what the
output must look like — inventory, two-sided anchor extraction,
open-source porting with engine labels, justified-tolerance comparison,
mandatory negative controls, the drop-observation sensitivity sweep, the
booking of every discrepancy by location, magnitude and mechanism, the
per-case ledger of
every value checked and every runtime measured, and receipts discipline
throughout. The audited paper may be published or unpublished (a working
paper, a pre-submission draft). The operator works in a **case
folder**, where the port — an open-source reimplementation of the
article's calculations — is written and run, and every verdict
re-derives by re-running its entrypoints. What the audit produces is the
case's **record**: `README.md`, `ledger/ledger.json` and `card/`. The
deterministic core (the layout, the port's outputs
against recorded references, the reproduction results and discrepancy findings,
the deterministic field values) is intended to reproduce across
conforming runs; discovery outputs (improvements found, extensions
proposed) are search results and will vary across operators, models, and
runs.

## Quickstart

1. Clone this repository and make its library importable (an editable
   install: pip 21.3 or later and setuptools 68 or later, the build
   backend the root `pyproject.toml` declares):

```
git clone https://github.com/MetaEconomics/AIDataEditorWorkflow
pip install -e AIDataEditorWorkflow
```

2. Create the case folder, named by the case identifier — for a
   published paper, the article DOI (lowercased, `/` → `_`); for an
   unpublished one, a short filesystem-safe identifier you choose —
   OUTSIDE this repository's clone, and stage the paper's materials
   (you supply them):

```
<doi_safe>/
  archive/        the extracted replication package (unzipped deposit)
paper.pdf         the audited paper's manuscript  (outside the case folder)
appendix.pdf      the online appendix, if one exists (outside the case folder)
```

   The article and appendix PDFs stay outside the case folder, and
   `archive/` never enters git.

3. Point your LLM agent at `WORKFLOW.md`:

   > Read WORKFLOW.md and carry out the full verification workflow on the
   > staged case folder. Follow its phase order and output contracts
   > exactly.

4. The audit's product is the case's record, as specified in
   WORKFLOW.md phase 7: `README.md` (the three items of WORKFLOW.md 7.3:
   the article link, the replication-package link and the results line),
   `ledger/ledger.json` (the ledger of every value checked and every
   runtime measured — three normalized tables, gated by
   `tools/ledger/ledger_validate.py`), and `card/` (`database.md`,
   `card.tex`, `card.pdf`). The record is derived from the rest of the
   case folder, which is your working folder (WORKFLOW.md phase 0):
   `port/run_all.py` (the port's single entrypoint), `original/`
   (original-engine verification of any discrepancy or non-runnability
   claim), `{dropobs, improvement, extension}/run_all.py` (additional
   analysis for applicable cases: the drop-observation sweep, the
   improvement exercise, the extension analysis), `logs/` (direct
   numerical output), and `card/findings.md` (the findings record).
   Internal working artifacts (inventory, anchors, ledger source
   fragments, verdict JSON, manifest, scratch) stay in a `work/`
   subfolder.

## Tools

`pip install -e .` at the repository root exposes the verify library as
a top-level import — `verify`. Each row
names what a tool is for and how to run its own checks; the fixtures
and comparison details are in the package READMEs or, for the
single-file tools, in their module docstrings.

| path | what it is | run it |
|---|---|---|
| `tools/nbrun/` | Runs a notebook's code cells in order without Jupyter, one JSON-lines log, one record per cell | `cd tools/nbrun && python3 -m pytest tests -q` |
| `tools/stata_runner_contract.py` | Judges a Stata batch run from the log's `r(#);` lines, not a zero exit status | `python3 tools/stata_runner_contract.py selftest` |
| `tools/log_grader.py` | Judges any engine leg from its log under a per-engine error vocabulary (the run verdict) | `python3 tools/log_grader.py selftest` |
| `tools/variant_selectors.py` | Lists the selector variants a script's own branch literals define | `python3 tools/variant_selectors.py selftest` |
| `tools/tex_cells.py` | Reads LaTeX table bodies into a complete cell grid | `python3 tools/tex_cells.py selftest` |
| `tools/verify_scaffold/` | Generates and audits per-case verification scripts and the receipts template | `python3 tools/verify_scaffold/verify_scaffold.py selftest` |
| `tools/verify/` | The library a case's verification script calls to compare each computed value with the printed one; modules for Python, R, MATLAB/Octave and Stata | `python3 -m pytest -q tools/verify/tests` |
| `tools/package_preflight.py` | Lists the packages a case's scripts invoke and checks the host before a run | `python3 tools/package_preflight.py selftest` |
| `tools/ledger/` | Writes, validates and derives from `ledger/ledger.json` | `python3 tools/ledger/selftest.py` |
| `tools/staging_resolver.py` | Resolves a deposit's data roots from the code's load targets | `python3 tools/staging_resolver.py selftest` |
| `tools/repairs.py` | Declared substitutions on run copies of deposit code, each asserting its match count | `python3 tools/repairs.py selftest` |
| `tools/r_env_provision.py` | Vintage-pinned R package libraries from dated CRAN snapshots | `python3 tools/r_env_provision.py selftest` |
| `tools/r_env_manifests/` | An example manifest for `tools/r_env_provision.py`: R packages pinned to one CRAN snapshot date | no checks of its own; read through the `--manifest` option of `tools/r_env_provision.py` |

You stage the paper, its appendix and its replication archive yourself (WORKFLOW.md phase 0).

The companion repository MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase), published alongside this one under the MIT License, holds the case records this workflow produces. `tools/ledger` follows the ledger layout its README specifies and `tools/verify` the comparison legs that README defines.

## Security considerations

Treat input files from others as code. The workflow runs other people's
code: it executes the programs in replication packages, and some tools
run the contents of the files they read (notebook code cells in
`tools/nbrun`). Nothing in this repository sandboxes that code, so a
replication package or input file can run arbitrary commands on your
machine with the permissions of whoever runs the workflow, including the LLM
agent operating it. Run the workflow in a sandbox, container or virtual
machine that holds nothing you need to protect (no credentials, keys or
private data), and give the agent no access beyond it. The integrity checks
in this repository guard against accidents. They are not a security
boundary.

Environment variables such as `VERIFY_LIB` and `VERIFY_PYTHON` name the
folder or interpreter that is imported or run;
point them only at code you trust. The R,
MATLAB/Octave and Stata modules of `tools/verify` start the Python
interpreter and `git` through the system shell, and the Stata module
evaluates the text of its `se()` option as a Stata expression.
`tools/r_env_provision.py` downloads R packages from a CRAN snapshot
mirror (`--mirror` also accepts plain http) and builds them from source;
it does not check a signature. `tools/package_preflight.py --online`
queries the Internet Archive and PyPI.
`tools/repairs.py` writes edited copies of deposit programs, and
`tools/staging_resolver.py --apply` writes files and relative symlinks, by
default under the case folder's `port/staging/`.

The MATLAB/Octave and Stata selftests of `tools/verify`
(`tools/verify/tests/test_verify_lib.m` and `test_verify_lib.do`) write to
fixed folder names under the system temporary directory and run copies of
the library from them; run them only on a machine whose temporary
directory no one else can write to.

## License

MIT, see LICENSE: the code, the documentation pages and the test fixtures. Provenance and third-party components are described in NOTICE and THIRD_PARTY.md.

Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. This is not an officially supported Anthropic product; it is maintained by Matthew D. Schwartz. The AI Data Editor project is a collaboration of Matthew D. Schwartz with Isaiah Andrews and Jesse M. Shapiro.
