# WORKFLOW.md — LLM workflow for verifying the reproducibility of an economics paper

This file is an executable specification. It is written for an LLM operator
(you) with shell access. The environment principle: the baseline operator
needs nothing beyond open-source software, and every capability beyond the
baseline is optional — rules below say what to do when you have
more.

- **Baseline (required).** Python 3.9 or later (enforced at install by
  the root `pyproject.toml`'s `requires-python` and at import by the leg
  verdict tool, `tools/log_grader.py`) with this repository's library
  installed (`pip install -e <clone>`, which needs pip 21.3 or later and
  setuptools 68 or later, the build backend the root `pyproject.toml`
  declares), and a layout-preserving PDF text extractor for
  phase 2 (`pdftotext` from poppler, or any extractor that preserves
  layout and glyphs — record which you used).
- **Optional engines.** R and GNU Octave, where the deposit calls for
  them. NO proprietary licences are assumed (no Stata, no MATLAB, no
  Mathematica): nothing below may REQUIRE them, and where an engine is
  available, section 4's original-engine rules govern its use.
- **Network.** The operator may use the internet (fetching the deposit,
  journal pages, cited papers, package installs). The port's entrypoints
  (`port/run_all.py` and its siblings) never do: they run offline and
  deterministically. A blocked or unavailable web check is recorded as
  blocked, never guessed around.

A human has staged one paper's materials at the prespecified locations
below and pointed you at this file. Work through
the phases in order. Every phase states what you must produce and the format
it must take. Do not skip a phase; do not reorder phases 5-7. The
Glossary at the end defines the words this document uses in a sense of
its own (book, leg, pin, fence and others).

**The audited paper and the output contract.** The workflow audits one
paper's replication package. The paper may be published or unpublished (a
working paper, a pre-submission draft); where a rule below distinguishes
the two cases it says so, and everything else applies to both. You work
in a **case folder** in the layout of phase 0: there you write and run
the port — your open-source reimplementation of the article's
calculations — and every verdict re-derives by re-running its
entrypoints (`python3 port/run_all.py --verify`, or one command per
mode). What the audit produces is the case's **record**: `README.md`
(the article link and the replication-package link),
`ledger/ledger.json` (every value checked) and `card/` (the summary
card and the per-article field table).
The installed library is the reference for every tool an entrypoint
uses. A case folder may also carry, under `port/`, byte-identical
copies of this repository's tools its entrypoints call, so that it runs
without the installed library; a copy that differs from the
repository's file is a defect. A copied file keeps its header, and a case folder
that carries copies also carries this repository's LICENSE.

What re-running this workflow reproduces: the deterministic core — the
folder layout, the port's outputs against its recorded references, the
reproduction results and discrepancy findings, and the deterministic field values
— is intended to reproduce across conforming runs. Discovery outputs
(which improvements are found, which extensions are proposed) are search
results: expect them to vary across operators, models, and runs.

Three laws govern everything below:

- **Receipts discipline.** Run first, transcribe after. Every number you
  claim must have been measured by a command you actually ran in this
  session, with the numerical output saved under `<doi_safe>/logs/` (run
  products) or `<doi_safe>/work/` (internal transcripts). Never write an
  expected value, a PASS, a tolerance, or a runtime you have not measured.
  If you have not run it, say so plainly ("code-reviewed, not
  run-verified").
- **Append-only working record, current-view record.** During the
  audit, once a claim is written down, never silently edit it:
  corrections are new, dated entries in the internal corrections record
  (under `work/`) naming the superseded claim and saying why it was
  wrong; the case folder's git-ignored `.history/` slot (0) carries the
  case-side copy of such records. The TRACKED files (0) state the current
  result: findings.md, the ledger, the card and every tracked artifact
  describe the audit as its current sources give it, start to finish, so
  that each statement can be checked against the port and its logs as
  they stand. On re-adjudication — a newly obtained version of record, a
  corrected input — the tracked artifacts are regenerated from the
  current sources, and the dated working record keeps the history of the
  change.
- **Independent checks.** The adversarial and audit checks below (the
  extension registration gates, 5d; the independent audit pass, 7.6) run
  in a fresh context sharing no session state with the producing run —
  spawn a separate agent where the environment allows it. Where agents
  cannot be spawned, or the user has directed that none be, conduct the
  checks yourself with the same rigor; this fallback is strictly
  dispreferred, and the fresh-context version is mandatory whenever
  feasible.

---

## 0. Case folder and staging convention (prespecified; refuse to start if violated)

**The case identifier.** One audit = one paper = one identifier. For a
published paper the identifier is `doi_safe`: the article DOI,
lowercased, with every `/` replaced by `_` (e.g. a DOI of the form
`10.0000/jrnl.100.3.1104` gives `10.0000_jrnl.100.3.1104`). For an
unpublished paper the human staging the case supplies the identifier —
short, filesystem-safe (`[a-z0-9_.-]`), stable for the life of the
audit. Use the identifier as the `rid` in every internal artifact; never
invent a second one mid-audit. Throughout this document `<doi_safe>`
stands for the case identifier in either form: the DOI-derived string for
a published paper, the supplied identifier for an unpublished one.

**The case folder.** All work happens in ONE folder named `<doi_safe>/`.
It can live anywhere on disk, except inside this repository's clone.

The user stages exactly this layout:

```
<doi_safe>/
  archive/          the EXTRACTED replication package (the unzipped deposit,
                    top-level structure preserved exactly as unzipped)
paper.pdf           the audited paper's manuscript (version of record if available; the staged draft for an unpublished paper)
appendix.pdf        the online appendix (omit only if none exists)
```

`paper.pdf` and `appendix.pdf` are staged OUTSIDE the case folder (as
siblings of it, or at paths the user names). The **no-payload rule**:
published articles, appendices, and replication-archive contents never
enter git. Deposit text enters the tracked files in these
forms only, each kept to the least its purpose needs: the repair
declarations of phase 3 rule 4 (a substitution's match pattern and
replacement in `port/repairs.json`) and the record of each applied repair (file and line, the matched
text, and that line before and after the change); the quotations of 7.1 (the lines that show
a mechanism, each with its `archive/`-relative path and line range); and a
copy or patch of a deposit file where the licence recorded in phase 1
permits its redistribution. The case `README.md` links the article
and the replication package; `archive/` stays untracked in the
case folder: create a `.gitignore` there listing `archive/`
(and `annex/` where used), unless one is already in place, so the slots
stay untracked under git.

Rules:

- `archive/` is read-only for the entire audit. Never modify, move,
  rename, or re-save anything under it. All execution happens on copies.
- If `archive/` is missing or empty, or the article PDF is not staged,
  stop and tell the user what to stage. If the appendix is absent, record
  that fact in the inventory and proceed.

**Library access.** Before phase 3, make this repository's library
accessible to your python environment:

```
git clone https://github.com/MetaEconomics/AIDataEditorWorkflow
pip install -e AIDataEditorWorkflow
```

This exposes `verify` as a top-level import (see the root `pyproject.toml`).
`<doi_safe>/port/run_all.py` must run against this installed library,
never against hardcoded paths into a particular clone.

**You create and own**, inside `<doi_safe>/`:

```
README.md          phase 7 (7.3): the article link, the replication-package link and the results line, nothing else
card/
  findings.md      phase 7: the findings record (five-source rule)
  database.md      phase 7: the per-article field table
  card.tex         phase 7 (7.5): the summary card's source
  card.pdf         phase 7 (7.5): the summary card, compiled from card.tex
port/
  run_all.py       phase 3: single entrypoint that executes ALL port code
  ...              your open-source re-implementation
original/
  verify.<ext>     phase 4: original-engine verification, one per engine carrying a discrepancy or a non-runnability claim; run as the execution record's Original: line names (7.1), its execution log lands in logs/
dropobs/
  run_all.py       phase 5b: single entrypoint for the drop-observation sweep
improvement/
  run_all.py       phase 5c: entrypoint for the speed legs
  precision/
    run_all.py     phase 5c: entrypoint for the precision exercise
  multistart/
    run_all.py     phase 5c: entrypoint for the multistart exercise
extension/
  run_all.py       phase 5d: single entrypoint for the extension analysis
logs/              direct numerical output of port/, original/, dropobs/,
                   improvement/, extension/ (phases 3-4, 5b-5d)
ledger/
  ledger.json      phase 7.0: the ledger of every value checked and every
                   runtime measured (three normalized tables)
archive/           staged deposit (user-fetched; git-ignored)
work/              internal working artifacts (see below)
```

`dropobs/`, `improvement/` (with `improvement/precision/` and
`improvement/multistart/` beneath it), `extension/` and `original/` are
additional analysis for applicable cases: each exists only when its
exercise applies (phases 5b-5d, and phase 4 for `original/`); each of the
first four carries its own `run_all.py`, `original/` carries its
`verify.<ext>` script(s), and executing `<doi_safe>/{dropobs,
improvement{/precision, /multistart}, extension}/run_all.py` and the
`original/` script(s) is the optional verification step after `port/run_all.py`.

**The record, the tracked files and the internal files.** The case's
record is exactly `README.md`, `ledger/ledger.json` and, under `card/`,
`database.md`, `card.tex` and `card.pdf`: what
[AIDataEditorDatabase](https://github.com/MetaEconomics/AIDataEditorDatabase)
holds for each article, as `cases/<doi_safe>/`. The record is derived
from the rest of the case folder, which you keep under git as your
working folder. Its tracked files are exactly: `README.md`,
`card/`, `port/`, `original/` (only where a discrepancy or a non-runnability claim is booked),
`dropobs/`, `improvement/`, `extension/`
(each of the last three only where its exercise applies), `logs/`,
`ledger/`, and the case-folder `.gitignore`; beside them stand the
git-ignored `archive/` slot (and, where used,
the git-ignored `annex/` sibling, a git-ignored
`temp/` slot for port-written intermediates and binary
caches, such as `.mat`, `.npz`, `.npy` and pickle files, a
git-ignored `.history/` slot that keeps the case-side copy of
the dated process records — supersession notes, retraction receipts,
correction chronologies — while the tracked files state the current result, and a
git-ignored `local/` slot for local-only scratch). Section 7.0 defines the ledger layout (the
`tools/ledger` programs carry its token lists) and section 7.2 the
per-article field table; their rules concern what the case folder
commits, not what is held locally in git-untracked files or folders.
Everything else
you produce is internal and lives under `work/`:

```
work/
  inventory.json        phase 1
  anchors/anchors.tsv   phase 2
  ledger_sources/       phase 7.0 (fragments the ledger is assembled from)
  verdict.json          phase 7 (internal; coverage and fences — no card/database.md rows, see 7.4)
  MANIFEST.tsv          phase 7 (internal packaging check)
  corrections.md        the dated internal corrections record (the append-only law)
  <scratch>/            disposable scratch copies of archive material
```

`work/` never enters git — kept out with a
self-ignoring `work/.gitignore` containing exactly `*`. The tracked
folder is self-contained and portable: its files refer to one another,
and to `archive/` contents, by paths relative to the case folder, rely
on nothing under `work/`, and carry no absolute path, host name or user
name, so that the folder works wherever it is checked out.

Scratch naming: any temporary file or directory name you invent must carry
a session-unique suffix (e.g. `work/run_<UTCstamp>_<4hex>/`).

**Size and the annex convention.** The tracked set is prose, records, code,
and frozen pins/references. A run product too bulky to track
(a per-drop store of full re-estimated parameter vectors, a sampler
chain) moves to `annex/`, a git-ignored sibling of `archive/` — the
per-drop scalar records of 5b step 4, one value per dropped unit, are
`logs/` material and always stay there: never truncated, never deleted, with
its sha256 and the exact generating command recorded in `logs/` by the
step that produced it; no
selection ever reads `annex/`: every selection-ready record stays in
`logs/`. A tracked
file over 5MB is a lint tripwire, not a budget: it means a payload or an
annexable output was misclassified into the tracked set — investigate the
classification; never split a record to fit.

## 1. Inventory the archive

1. Enumerate every file under `archive/`: relative path, byte size,
   sha256. Ignore `__MACOSX/` and OS junk when counting content, but list it.

2. Classify code by engine: Stata (.do/.ado), MATLAB (.m), R, Python, Julia,
   Fortran/C (+ build files), EViews/GAUSS/SAS/SPSS/Mathematica/Dynare,
   shell. Note engine-version pins in headers or READMEs.

3. Read the archive README fully. Record: the documented run order / master
   script; documented data sources; any files the README promises that are
   NOT present; any files present that the README never mentions.

4. **`declares_runnable` evidence.** Read the package's documentation
   for a declaration about the data it includes: `yes` unless the
   documentation declares that the package does not contain sufficient
   data to reproduce at least some of the original computations
   (the package's README). A declaration that gates only some computations leaves the
   package-level field `yes`; the gated values carry `no` in their own
   ledger rows (7.0), and the package-level field never follows a single
   gated value. The receipt is booked in `card/findings.md`, never in
   `logs/`: the inventory of every documentation file reviewed, plus,
   for a `no`, the transcribed declaring sentence(s) with file + line
   locator — or, for a `yes`, the transcribed sentence that declares
   sufficiency, or an explicit "no contrary declaration found" record
   over that inventory. This is a
   documentation fact, not a prediction of whether the code actually
   runs. Where the deposit ships no README, the declaration may be
   carried by the code itself — scripts marked as the publication
   versions that name every shipped input — and the receipt then
   transcribes those markers; in every case the adjudication states
   WHICH artifact carries the declaration.

5. Data availability: for each data input, mark shipped / derivable from
   shipped / public-fetchable / confidential-restricted / missing. A
   deposit that ships no analysis data is still auditable (code-only
   checks, and public-data legs if the design permits) — record the limit,
   do not abandon.
   "Derivable from shipped" and "missing" are resolved by a package
   triage, not by eye: every input is classified as
   shipped / produced by another shipped script / dynamic / missing, and,
   in a MATLAB tree, every undefined function as defined elsewhere in the tree / a renamed
   copy / an engine gap / a vendorable public helper / genuinely missing.
   Only `genuinely-missing` (and an input no shipped script produces) may be
   booked as a deposit gap; the resolution's evidence line goes into the
   booking.

6. Sanity screens: zero-byte files;
   truncated archives; duplicated trees; the deposit containing a
   DIFFERENT paper's materials (compare README title against the staged
   article PDF's title first).

7. **Licence and terms of use.** Record the deposit's licence or terms of
   use: the file that states them (a LICENSE file, a licence or terms
   section of the README, or the terms the page the deposit was fetched
   from attaches to it) and the statement, transcribed verbatim — or
   `none stated` when nothing states any. The record goes into
   `work/inventory.json` (`licence`) and into the execution record of
   `card/findings.md`. It decides whether a copy or a patch of a deposit
   file may be tracked (phase 3, rule 4): only where the recorded statement
   permits redistribution; `none stated` permits none.

Write `work/inventory.json`:

```json
{
  "rid": "<doi_safe>",
  "paper": {"title": "...", "journal": "...", "year": 0, "doi": "..."},
  "staged": {"paper_pdf": true, "appendix_pdf": true},
  "files": [{"path": "...", "bytes": 0, "sha256": "..."}],
  "engines": {"stata": 0, "matlab": 0, "r": 0, "python": 0, "other": []},
  "declares_runnable": "yes|no",
  "readme_gaps": ["promised-but-absent ...", "present-but-undocumented ..."],
  "data_availability": [{"input": "...", "status": "shipped|derivable|public|confidential|missing"}],
  "screens": {"zero_byte": [], "mismatched_paper": false},
  "licence": {"file": "<archive-relative path, or the fetch page>", "statement": "<verbatim, or none stated>"}
}
```

For an unpublished paper, `journal` is `null`, `doi` is the case
identifier chosen at phase 0, and `year` is the manuscript's own year.

## 2. Extract printed anchors — BOTH sides

An **anchor** is a located claim of the article: a specific number with
coordinates, or a qualitative claim the code supports (section 7.0). A
**value** is what the reproduction computes for an anchor; an
**appearance** is one place the article prints it. Every later
verification claim must resolve to anchors extracted in this phase.

Extract from BOTH sides, and label each anchor with its side:

- **Print side** (the staged article and appendix PDFs): headline
  estimates, SEs, p-values, table cells, figure-derived values named in
  text, in-text numeric claims ("about 5 percent"), sample sizes, counts.
  Use a layout-preserving text extraction (`pdftotext -layout`); for any
  cell where glyph extraction is doubtful (minus signs, superscripts
  dropped), read the rendered page image before transcribing, and record
  extraction method per anchor. Coordinates = exhibit + row/column labels
  + page.
- **Archive side** (`archive/`): shipped result files — logs, rendered
  `.tex` tables, saved `.mat`/`.dta`/CSV outputs, notebook Output cells.
  These are the authors' own final-run artifacts.
  Coordinates = file path + locator (line, cell, variable name) + sha256
  of the file.

Rules:

- Transcribe digits exactly as printed; never round while transcribing.

- **Location class on every print anchor.** Label each print-side anchor
  with where it appears in the article: `abstract`, `introduction`,
  `body`, or `appendix`. The `earliest_nonrunnable`,
  `earliest_logdifference` and `earliest_rundifference` fields report
  this class (see phase 7); an anchor set without location classes
  cannot fill them.

- **Appearance coordinates on every print anchor.** Besides the class,
  record the ledger's appearance coordinates (phase 7.0): `doc`
  (`article`, `appendix`), `section` (`abstract`, `introduction`, `body`,
  `appendix`; always `appendix` when `doc=appendix`), `page` (the page
  number as printed, e.g. `1873`, `A3`), and `seq` (rank in reading order
  among checked appearances on this (`doc`, `page`): top-to-bottom, left
  column before right) — so that "earliest" is the ledger's defined total
  order over appearances, (doc, section, page, seq), not merely one of
  `abstract`, `introduction`, `body`, `appendix`. Each printed occurrence
  of a value is its own appearance, with its own coordinates. The logs
  contract (phase 3) requires sufficient information to populate the
  ledger's required fields on every checked value; extract the
  coordinates here, once, per anchor.

- **Inferential pairing.** Where the article or appendix publishes an
  inferential statistic (standard error, confidence interval, p-value,
  etc.) alongside a value — the SE in parentheses under a coefficient, a
  bracketed CI, a p-value column — transcribe it as its own anchor AND
  record the pairing: which point-value anchor it belongs to, with a
  descriptor naming what it is (SE, P, CI, ...). The logs contract
  (phase 3) requires any published inferential statistic on every checked
  value's record, and the `*_published_inferential` fields
  (phase 7.2) are selections over it; the pairing is extracted here,
  once, per anchor. Verification law for inferential claims (significance
  stars, significance sentences): the test that governs is the one the
  article specifies. Where the printed specification is ambiguous — its
  words admit more than one standard construction — the claim verifies
  if any reasonable construction consistent with the printed
  specification supports it at the printed threshold, and the
  non-supporting constructions (including the archive's implemented
  test, where it differs) are recorded in findings.md beside the value
  (7.1); the ledger row carries its status and no note.
  Where the print specifies the test unambiguously — or prints no
  specification and the archive implements one — that single test
  governs, and a claim it does not support is a discrepancy; a printed
  specification that the archive's own implementation contradicts is
  itself a finding.

- Record the print anchor's provenance class: `VoR` (published version of
  record), `accepted-ms`, `WP`, or `draft` (an unpublished manuscript). A "discrepancy" against a
  WP is not a finding against the paper. If your only print source is not
  the VoR, every downstream claim must carry that fence explicitly.

- Target scope: all code-supported findings (quantitative or
  qualitative) stated anywhere (text, tables, figures, etc.) in the
  audited paper's manuscript or online appendix — including sample
  sizes, fit statistics (R-squared and kin), and printed descriptive
  statistics, checked like any other value (these typically carry no
  published inferential companion). Start with all headline
  exhibits, plus
  every number the abstract or introduction quotes, but the scope you owe by the end is every
  code-supported finding, and a finding need not be a printed numeral: a
  qualitative code-supported claim is anchored by its printed claim in
  words. The census enumerates every reported value and excludes
  nothing silently: a reported value whose support is absent,
  restricted, or unverifiable stays in the census and books as blocked —
  or, where support is promised by the deposit's own documentation and
  missing, as nonrunnable — with a one-line reason. Coverage
  denominators count the full census.

Write `work/anchors/anchors.tsv` (tab-separated):

```
anchor_id  side(print|archive)  source  page_or_path  exhibit  cell  location(abstract|introduction|body|appendix|archive)  position(appearance coordinates doc:section:page:seq — the ledger total order; print side only)  value_verbatim  inferential_of(anchor_id of the point-value anchor this is a published inferential statistic for, plus descriptor SE|P|CI|...; else -)  provenance(VoR|accepted-ms|WP|draft|archive)  extraction(text|image|parse)
```

## 3. Build and run the open-source port

**The port is an independent implementation.** Write the port in your own
code, on open-source libraries, from the article, its appendix and
the documented behaviour of the replication package: run and read the
deposit's code to establish what was computed, then implement that
calculation. The deposit's code is never copied into the port; the only
deposit text a case folder carries is what the no-payload rule (phase 0)
lists.

**The entrypoint contract.** All port code lives in `port/`, and
`port/run_all.py` is its single entrypoint: one script that executes
everything in `port/` in the right order, end to end, with no manual
steps. The verification instruction is to execute this script:
`python3 port/run_all.py`, run from the case folder, must be
sufficient. Requirements:

- `run_all.py` imports this repository's library from the installed package
  (phase 0), plus
  standard open-source libraries. No proprietary engines; no network.

- It resolves all paths relative to the case folder (its own location),
  reads deposit inputs only from `archive/` (via scratch copies in a
  session-unique temporary directory the entrypoint itself creates and
  removes — tracked code never references `work/`); the frozen reference
  values — the print-side facts of execution-discipline step 1 below and
  the pins, measured values and tolerances of phase 5 — live under
  `port/` (a code directory holds only code and the essential inputs to
  it — inputs the code cannot extract from `archive/` — and these
  frozen values are such inputs), and writes every numerical product
  into `logs/`.

- If `archive/` is not staged, it prints the replication-package link from
  `README.md` and exits with status `2` (inputs-not-staged) — never `0`,
  and without crashing.

- **Data roots come from the code's own use/load targets, never from
  the archive's top level or the shipped literal alone.** Before its
  first leg (a leg is one engine execution of one script) the entrypoint
  resolves every input the scripts name against
  the archive tree and proposes each root variable from the directories
  that satisfy its references. A root declared one level short of where
  the targets live is a staging fact the plan states, applied as an
  offset under `port/staging/` and named in the run log — never by
  editing `archive/`, never by trial runs. An input the plan cannot
  resolve (not shipped, not produced by a scanned script, not a URL, a device or an absolute path outside the archive) refuses the
  run with the file:line list; a file another shipped script produces
  is `produced`, not missing. A plan the tool did not read to the end
  establishes nothing and refuses the run the same way.
  `tools/staging_resolver.py` implements this (`--check` / `--apply`).

- Exit status: `0` all checks pass, nonzero otherwise (see phase 5 for the
  `--negative` mode contract). "Pass" means agreement with the case's own
  RECORDED references — the pins, measured values, and tolerances frozen
  in `port/` — never with the published print: a documented discrepancy
  is a passing check, and exit `0` reads "our findings reproduce".

**The logs contract.** `logs/` is the direct numerical output of `port/`
(and later `original/`, `dropobs/`, `improvement/`, `extension/`) —
machine-readable evidence, not narrative. Three rules state it, and they
bind every entrypoint-run script in this workflow (an `original/` run's
execution log is the engine's own output of the verification script,
`original_<UTCstamp>.log`, never an account of it):

1. Each script records in `logs/` every value it checks, whether or not
   that value differs from the published value. For each, it records the
   published value, any published inferential statistic (standard error,
   confidence interval, p-value, etc.) corresponding to the published
   value, the alternative value we compute, whether the published and
   alternative values differ, and sufficient additional information to
   populate required fields in `<doi_safe>/ledger/ledger.json`. This
   holds for all values checked, not only those selected into the field
   table (phase 7.2).
2. Each script that times a calculation records in `logs/` every runtime
   it measures, whether or not that calculation was improved, along with
   the machine configuration on which it was measured, the number of
   timed runs, and whether the recorded figure is a single run or a
   median across runs.
3. Every calculated field in the field table (phase 7.2) is a selection
   over the per-calculation records in `logs/`, which are recorded in
   `<doi_safe>/ledger/ledger.json`, not an independent measurement.
   `logs/` is independent of which selection rule is in force: it records
   every calculation checked, whichever rule is current, so changing a
   selection rule (say, from largest to earliest, or the reverse)
   possibly rewrites `card/findings.md` and the field table,
   and nothing else — with NO re-execution of `/{port, dropobs, improvement,
   extension}`.

Implementation: one structured record per checked value, written inside
the step's `logs/<step>_<UTCstamp>.log` (7.2: only `.log` files under
`logs/` carry evidence), carrying at least —

- the published value, verbatim as printed (keep signs, trailing zeros,
  printed digit count);
- any published inferential statistic (standard error, confidence
  interval, p-value, etc.) corresponding to the published value,
  verbatim as printed (same digit fidelity), with a descriptor naming
  what it is (SE, P, CI, ...); an explicit none-published marker when
  the article prints no inferential statistic alongside the value —
  never a blank that could mean "not looked";
- the alternative value we compute, at full floating-point precision;
- whether the published and alternative values differ (under phase 4's
  comparison law; record the tolerance instantiation alongside);
- the appearance coordinates of the published value — `doc`, `section`,
  `page`, `seq`, the phase-2 extraction — so both the ledger's total
  order over appearances and the location class the case record reports
  are on file;
- exhibit metadata sufficient — in tandem with the code — to identify
  exactly which printed number it is: exhibit id (table/figure), panel,
  row and column labels;
- what (if anything) was done to produce a differing value (`none` for
  the original specification; otherwise the change: the dropped unit, the
  multistart start, the precision increase, the repair);

and, for every timed calculation, one runtime record per measurement with
machine configuration, number of timed runs, and single-run vs median.
This holds for ALL values checked, not only those that surface in the
field table (phase 7.2). Every downstream measure
(which cell is "largest", which is "earliest", how a change is
normalized) must be recomputable from `logs/` alone, as a selection,
without rerunning the heavy computations. The record's normalization of
these records is `ledger/ledger.json` (phase 7.0) — a record that cannot
populate its ledger rows (the value, its appearances, its alternatives)
is incomplete. Logs are evidence: never trim, never regenerate a log to
look cleaner.

Execution discipline:

1. **Frozen print-side facts.** The published values, inferential
   statistics, and appearance coordinates each script emits in its log
   records are frozen into a data file under `port/` (copied from
   `work/anchors/anchors.tsv` at setup, alongside the phase-5 pins);
   scripts read only the `port/` copy, never `work/`.

2. **Pristine inputs, scratch execution.** Never execute inside
   `archive/`. Manual and exploratory runs copy what they run into
   `work/<scratch>/`; the entrypoints create their own
   temporary scratch (see the entrypoint contract). Record the sha256 of every input consumed.

3. **Forced regeneration.** Never let a cached output stand in for fresh
   execution evidence. If an output file predates the run that claims to
   have produced it, the claim is void. Purge or quarantine stale outputs
   before rerunning; a quarantined cache is preserved and hashed, never
   compared as if fresh.

4. **Literal first, then repaired — kept separate.** Attempt the shipped
   code as-shipped and preserve that log even when it fails. Any repair
   (path fix, identifier shim, package pin) is a separately logged second
   attempt, with the received file's byte-identity proven in-log (hashes
   before/after; received programs are never edited in place — shims wrap
   them). Every repair the port applies is DECLARED and kept with the
   case as a declaration, never as a copy of a deposit file: a
   substitution in `port/repairs.json`, which `tools/repairs.py` applies
   at run time to a scratch copy of the staged archive. Each match pattern is the shortest text that
   locates the site. Shims and drivers written for the case are the case's
   own code and live under `port/`. A copy or patch of a deposit file
   is tracked only where the licence recorded in phase 1 permits its
   redistribution. The port names every repair in `port/repairs.json`
   (the manifest form is in the module docstring of `tools/repairs.py`).

   An AUTOMATED repair (a substitution applied to a run copy: a path
   re-point, a `parfor` -> `for`, a removed `addpath`, an unshipped-function
   rename) asserts its match count — at least one, an optional upper bound —
   and fails loudly instead of booking a silent no-op; its record carries
   file:line, the matched text, and the sha256 before and after. Every repair
   goes to a run copy outside the deposit root unless an in-place rewrite is
   declared explicitly. Declarations are replayed
   read-only against the pristine archive before a long leg starts.
   `tools/repairs.py` implements this contract.

5. **Engine labels on every number.** Every value you produce is labeled
   with the engine that produced it (`python3+numpy 1.x`, `Octave 8.4`,
   `R 4.x`, ...). Octave is NOT MATLAB: treat Octave output as its own engine, and
   as a deliberate negative control where its semantics are known to
   diverge. Same for any "compatible" reimplementation.

6. **Port conventions documented.** Every place your port must emulate an
   engine convention (float32 storage defaults, missing-value ordering,
   RNG stream construction, ties-rounding, collinearity drop order,
   quadrature node sets ...), name the convention in a comment and, where
   possible, use a tested open-source routine instead
   of reinventing it; check it BEFORE debugging a mysterious mismatch.

7. **Judge Stata (and any batch engine) by the log, not the shell.** Use
   `tools/stata_runner_contract.py` semantics: a nonzero exit status is
   always a failure (the contract's S1) but a zero status proves nothing,
   so the log decides the verdict and the status is recorded beside it; the log must exist, end with `r(0)`-clean
   grammar, contain no unhandled `r(#)` anywhere, and the required
   outputs must exist. Apply the same skepticism to every engine wrapper.
   Grade every engine leg with `tools/log_grader.py`, the verdict by
   log: log grammar, completion footer, sentinels matched on
   engine-output lines only (never on echoed command or comment lines),
   runtime sanity against the documented `est_min`, and output mtimes
   inside the leg window;
   `--grade-by-exit` is the explicit opt-out. A `port/run_all.py` loads
   the grader from the file the environment variable `LOG_GRADER` names,
   else from `port/log_grader.py` beside the runner.

8. **Determinism pins.** Single-threaded BLAS
   (`OMP_NUM_THREADS=1` etc.) before numpy import; record seeds; record
   package versions. A port does not replicate the seeded
   random streams of the original software. A value that depends on such
   a stream, or whose original is unseeded Monte Carlo, is compared on
   the Monte Carlo leg (`port-mc-3se`), never bitwise: expect seed
   variation across runs and book it so in the ledger (7.0): the value is
   `REPRODUCED` on the `port-mc-3se` leg where the gap lies inside
   three times the port's own resampling error, `DIFFERS` with the reason
   `MC-ERROR` where it meets no leg; never tune a seed to match print.

9. **Long compute is a documented fence, not a silent skip.** If a full
   run is infeasible (weeks-scale MC, cluster-scale), run the feasible
   nucleus, extrapolate nothing, and record precisely which anchors remain
   unverified and why.

10. **Unparsable never verifies.** A published string the checking code
   cannot parse into a comparable value is NOT COMPARED, never verified
   (a range-valued `reproduced` is reserved for true mathematical
   indeterminacy, section 7.0).
   Threshold claims (`< 0.001`,
   `> 0.9`) are checkable: implement each as a logged predicate over the
   computed value and book its pass or fail like any anchor.

11. **Selector variants take their values from the script's own
   literals.** When a leg re-runs a shipped script under one of its
   selector values, the accepted values are the literals the target
   script's own branches compare that selector against, plus its shipped
   default; a value outside that set, letter case aside, is refused with the set printed, and
   the variant records which literal it matched. A selector the script
   never branches on is written only when the runner declares it
   unchecked, and the record says so. Each script's vocabulary is read
   from that script, never carried over from a sibling.
   `tools/variant_selectors.py` implements this.

Run products land in `logs/`, named `<step>_<UTCstamp>.log` (structured
records are written inside that file), referenced from `card/findings.md`. Every numerical output an
exercise books lives under `logs/`, never beside the exercise's code.
Shell transcripts that are session narrative rather than numerical output
stay under `work/`.

## 4. Compare under justified tolerances

The tolerance law (uniform; per-anchor instantiation recorded next to each
comparison):

1. **Bit-equality is claimed ONLY where semantics are discrete** — integer
   counts, ranks, flags,
   drop choices, element placement, NaN patterns, rendered display
   strings, log-grammar verdicts. There, bit-equality IS the claim.

2. **Every floating-point comparison carries a justified numeric
   tolerance** derived from the arithmetic: libm ulp bounds,
   summation-order slack, BLAS path differences, condition numbers,
   optimizer/quadrature tolerances. Record the measured agreement next to
   the bound ("tol 1e-7, measured max gap 3.8e-10"). No unearned
   bit-equality claims; no unexplained slack; a tolerance chosen to make a
   comparison pass is fabrication.

3. **Printed cells are compared at the print contract**: your computed
   value, rounded to the printed digits under the engine's own rounding
   convention, must equal the printed cell. Digit-for-digit at print
   precision — not "close". An exact tie that matches under the engine's
   own convention but not under half-even formatting is a
   printing-convention case: where the value meets a leg of the
   comparison rule, the row is `REPRODUCED` with `comparison_class`
   naming the reading (`printconv:truncation` for a truncating
   convention, `flag:convention-reading` otherwise) and findings.md
   names the convention; where it meets none, the row is `DIFFERS` with
   `vs_print_reason` `PRINTCONV` (7.0).

4. **Provenance classes per reference value**: `archived-original`
   (authors' shipped artifact, path + sha256), `documented-standard`
   (published vendor/reference semantics — cite the vendor's own
   documentation, source and version recorded; a port's tests
   may corroborate the citation but never replace it,
   and a conflict between a port and the vendor's documentation is a
   port bug, recorded in findings.md), `port-predicted` (your frozen
   prediction; not engine-confirmed). A `port-predicted`
   value that later FAILS on the original engine refutes the prediction —
   report it; never re-fit the reference. Where no isolatable original
   output exists, say "archived-original: none exist" rather than
   fabricating a reference.

For optimizer-based results (MLE/GMM/SMM), matching the published point is
not the end: check stationarity/convergence at the published point and
whether a standard local polish or seeded multistart escapes to a better
objective. "Published point is not a converged optimum" is a first-class,
demonstrable finding — demonstrate it from the archive's own objective, and
distinguish the objective value from coordinates
along flat ridges (do not compare those without saying
so).

**Original-engine verification scripts (`original/`).** For EVERY
discrepancy you report, and for every piece of analysis the package
declares runnable that you could not run, write a script in `original/` —
`verify.do` for Stata, `verify.m` for MATLAB, `verify.R` for R, and so on,
in the deposit's own engine — that reproduces the discrepant value, or
exhibits the non-runnability, on the ORIGINAL software; the `Original:` line of the execution record (7.1)
names the script and how it is run. The confirmation is executed
whenever the original software is open-source or the operator has access to
the proprietary engine the deposit names. Rules:

- One `verify.<ext>` per engine that carries a discrepancy or a non-runnability claim (number multiple scripts
  `verify_<exhibit>.<ext>` if the discrepancies need separate runs).
  Self-contained where possible: pin the published cell, the corrected
  value, and the checkable relations between them; state in comments which
  deposit files (relative paths under `archive/`) it needs, if any.
- Pin the UNROUNDED value (the ledger's `reproduced`, full floating-point
  precision), never the printed string, with a tolerance that can be met:
  `max(print-precision half-ulp, 1e-8·|v|)`; the printed string is carried
  beside the pin for the print-precision orientation test only (a
  run-difference cell passes when the engine's value sits within tolerance
  of the pin AND does not format to the printed string). Print one explicit
  verdict line per cell, the one line of this workflow:
  `VERIFY-CELL <value_id> <mark> status=<claim> leg=<leg> port=<value>
  printed=<print> parsed=<number of record> decimals=<d> detail=<text>`.

  The mark carries one meaning: `PASS` and `FAIL` say whether the port's
  value meets the print (a verify script of section 7.7: `status=` the
  computed `REPRODUCED` or `DIFFERS`, `leg` the leg met or `-`); a
  verification script of this section, whose claim is the pin, writes
  `CONFIRMED` or `CONTRADICTED` with `status=pin` and `leg=pin:differs`,
  `pin:reproduces` or `pin:nonrunnable`, and never `PASS` or `FAIL`.
  `port` is the realized value, `printed` the printed string, `parsed`
  the number of record it is held against (the pin here, the print's
  number in 7.7), `decimals` the print's decimals, `detail` the last field,
  the rest of the line (`key=value` words from a verification script of
  this section; the library's own text in 7.7). End in a hard engine error
  on any contradicted cell, so the log check reads the failure too.

  Never wrap a comparison, or the producer that feeds it, in
  try/catch/`capture`: an engine error IS the verdict. Display every
  realized value on its own line, in the engine's own idiom, before the
  assertion that can stop the run (a receipt's existence or a file count is not
  a realized value). Cover every
  claim-bearing cell (the ledger's C1/C2 class members in the booked
  section) in the leg that produces it; a script whose assertions all pass
  while the claimed cell's producer is never exercised verifies nothing.

  `tools/verify_scaffold/verify_scaffold.py gen` emits scripts under this
  contract for MATLAB/Octave, Stata, R and python, and `check` audits an
  existing script for the failure classes (among them swallowed verdicts,
  unsatisfiable or exact-double comparisons, rounded pins, missing
  coverage, a PASS or a CONFIRMED printed under no condition or with no
  hard-fail path). A generated script carries no licence or copyright line
  unless `gen --header-line TEXT` gives one (repeatable; each TEXT is
  written, in the order given, as a comment line ahead of the not-executed
  header).
- If you have the engine, RUN it as the execution record's `Original:` line names: the
  execution log lands in `logs/` as `original_<UTCstamp>.log` (the
  engine's own output, under the logs contract), cited from
  `card/findings.md` as the confirmation vehicle.
- If you do NOT have a licence, apply the **not-executed header
  convention**: the first lines of the script state, in the engine's own
  comment syntax, that it has not been executed on the engine, followed
  by the engine version(s) it is written for — an engine name and
  version only (an edition token such as MP or SE is part of the
  version), the version the script's own `version` statement pins where
  it has one; a script that needs two engines names both on that line,
  the engine that runs it first, separated by a slash. The header holds
  these two statements, and the execution record's `Original:` line names any
  package or toolbox the script needs. Never imply an original-engine run
  you did not perform.

**Engine precedence (the rebuttable port presumption).** Wherever the
original engine and the port disagree, the original engine outranks the
port. If an original-engine run fails to support a finding — the
discrepancy you claim does not appear when the deposit's own software
runs the same calculation — the working presumption is that the port
causes the difference and the published paper is supported by its code:
withdraw or re-derive the finding, and record the episode in the working
record. The presumption is rebuttable, but only by an identified
mechanism with forensic receipts (7.1) — for example, the engine version
run differs from the authors' vintage in a documented way that explains
both outputs, or the verification exercised a different code path than
the published calculation. Re-asserting the port's output is never a
rebuttal. A port convention changes only on the basis of public
documentation or published literature, never to reproduce the engine's
output; a disagreement those sources do not settle is recorded with its
magnitude and the finding is withdrawn. The presumption also governs
claims that shipped code CANNOT EXECUTE on its declared engine: such a claim requires the engine's own
documentation for the declared version or an attempted run on that
engine; a reading of a current manual alone leaves the affected values
untested under a limit of this audit (section 6), never an archive defect. Note the
presumption's precise content: it says the paper is
supported by its code, not that the calculation is right — the original
code may itself contain a bug and fail to implement what the authors
intended. That, too, is a findable finding, but it is concluded only
after the exact bug is located and tested (quote the offending line,
demonstrate the mechanism, per 7.1) — never inferred from the port's
disagreement alone.

## 5. Negative controls — the pass must be able to fail

For every family of checks you run, build an in-sample negative control: a
deliberate, targeted corruption (mutate the decisive column, shift the
sample window, perturb the headline input) applied IN MEMORY, that a
correct verification MUST catch. Then demonstrate it:

- Run the control in the same session. The designated headline checks must
  trip, and the trip must be visible in the transcript.
- A control that does not trip is a DEFECT in your verification, not a
  pass: the corresponding positive results are inadmissible until the
  checks are fixed and both runs are redone.
- The negative control lives INSIDE `port/`, behind a `--negative` flag on
  `port/run_all.py` (directly, or in a `port/verify_receipts.py` that
  `run_all.py` invokes), with declared must-trip anchors and a declared
  minimum trip count. Exit-code contract for the entrypoint: `0` all-pass, `2`
  inputs-not-staged (either mode),
  `1` positive-mode failure OR negative-mode tripped-as-designed, `3`
  negative-mode DEFECT.
- The sha256 pins, measured reference values, and justified tolerances the
  checks compare against are kept inside `port/`, and both modes'
  transcripts land in `logs/`. A reviewer with the deposit staged in
  `archive/` must be able to re-derive every verdict with one command,
  `python3 port/run_all.py --verify`, which runs the positive mode and the
  negative control in turn and reports both verdicts and the combined one;
  the two single-mode invocations (`python3 port/run_all.py` and
  `python3 port/run_all.py --negative`) stay available.

Use `tools/verify_scaffold/verify_receipts_template.py` (in this
repository) as the skeleton: copy it into `port/`, fill in the pins,
reference values (measured first — the receipts law), tolerances, and mutation.

## 5b. Influence sensitivity — the drop-observation sweep (`dropobs/`)

Protocol:

1. **Eligibility — the single trigger.** Throughout, for all four
   `*_eligible` fields, "we can reproduce" is a property of THIS audit:
   eligibility books `yes` only where this audit actually reproduced
   such a value, and fences — licences, confidential data, absent
   engines — flip eligibility to `no`. The `dropobs_eligible`
   criterion: there is runnable code, we can reproduce a point
   estimate whose corresponding inferential method implies the existence
   of an independent unit (row, cluster, etc.), and we can represent the
   empirical influence function for the estimator. Operationally this is
   the intersection of three conditions — a reported calculation computed
   from observation-level data reachable in the archive, runnable code
   reproducing it, and a representable empirical influence function for
   the estimator — and the intersection is necessary AND sufficient: the
   sweep below is part of THIS workflow exactly when it is non-empty, and
   `dropobs/` is absent otherwise (step 6). Scope within an eligible
   case: every eligible calculation (the intersection) — not just the
   headline. For each, identify the estimating sample and the drop unit
   (observation; use the design's natural unit — e.g. cluster — only when
   the paper's inference does, and say so).

2. **Influence ranking.** Rank observations by the Approximate Maximum
   Influence Perturbation of Broderick, Giordano, and Meager, "An
   Automatic Finite-Sample Robustness Metric: When Can Dropping a Little
   Data Make a Big Difference?" (arXiv:2011.14999v5): compute each
   observation's empirical-influence-function (linear) approximation to
   the change in the target quantity from dropping that observation, and
   rank by absolute approximated change. Take the TOP FIVE most
   influential observations per reported calculation. The approximation
   is the ranking device; measurement is step 3's refits.

3. **One at a time.** Drop each of the five separately (never jointly),
   re-run the calculation exactly as in `port/`, and record the post-drop
   value. Exact refits where feasible; if only the linear approximation is
   feasible for some calculation, label those values as approximation, not
   refit — in the ledger's `variant` field the marker is mandatory and
   verbatim, a `refit:` or `approx:` prefix.

4. **Log the FULL per-drop vector.** For every tested reported number,
   `logs/` receives: the base (no-drop) value at FULL floating-point
   precision; every computed per-drop value, each tagged with the dropped
   unit's identifier — never only a top-k summary, never only min/max
   envelopes; and the full phase-3 logs-contract record (published value
   and any published inferential statistic verbatim, appearance
   coordinates + location class, exhibit metadata, with the per-drop
   "what was done" field naming the dropped unit).
   Influence scores may be logged too, labeled as scores, not as refits.

5. **Entrypoint.** `dropobs/run_all.py` is the single entrypoint, under
   the same contract as `port/run_all.py` (library imports, case-relative
   paths, all output to `logs/`, clean not-staged behavior). Its
   execution is optional for verifiers; producing it is
   part of THIS workflow exactly when the case is dropobs-eligible
   (step 1).

6. **When it does not apply** (no observation-level estimation in the
   archive, purely theoretical/calibration exercises, confidential data
   blocking any refit, or an influence function that cannot be
   represented), do not fabricate a sweep: record in
   `card/findings.md` why the sweep is inapplicable, leave `dropobs/`
   absent, and set `dropobs_eligible` to `no` in `card/database.md`.

## 5c. Improvement — speed, multistart, and precision (`improvement/`)

Search from the computational structure of the paper's methods: identify
what each calculation approximates (an integral, an optimum, a
distribution, a fixed point) and ask whether a field closer to that
computation offers an approach that clearly dominates the one used —
faster at the same accuracy, more accurate at the same cost, or exact —
without imposing any additional assumption on the economic setting. Both
conditions bind. An improvement claim must be objectively decidable;
anything resting on an interpretation choice is a different output class.

1. **Eligibility.** The `improvement_eligible` criterion: there is
   runnable code and we can reproduce a reported value that
   depends on numerical optimization, integration, simulation, or other
   approximate numerical method. If no calculation qualifies, record
   that in `card/findings.md`, leave `improvement/` absent, and set
   `improvement_eligible` to `no`.
2. **Entrypoints.** `improvement/run_all.py` is the entrypoint of the
   speed legs; the precision and multistart exercises have their own,
   `improvement/precision/run_all.py` and `improvement/multistart/run_all.py`,
   each under the same contract as `port/run_all.py` (library imports,
   case-relative paths, all output to `logs/`, clean not-staged
   behavior). Their execution is optional for verifiers; producing each
   is part of THIS workflow whenever its exercise's scope is non-empty.
3. **Speed legs — reimplementation and reformulation.** For each
   qualifying calculation you improve: `reimplementation` keeps the
   algorithm and improves the implementation — standard computational best
   practices such as vectorizing or compiling: better programming, not
   better math; `reformulation` improves the mathematics or the algorithm
   — including replacing a previously approximated computation with its
   exact mathematical characterization or adopting an algorithm known to
   improve speed, accuracy, or both (same estimand, same answer under
   phase 4's tolerance law — the numerical test of fidelity to the
   mathematical intent of the published calculation). A single improving
   move books in exactly one of the two fields. If a change improves both,
   book it under the dominant source or measure the legs separately.

   A reimplementation's runtime counts only after its values
   reproduce the original's under phase 4's tolerance law, with the
   tolerance derived and recorded BEFORE the improved run is compared — in
   the value row's `tolerance` field (7.0): `0` claims bit-identity where
   semantics are discrete; a floating-point value otherwise, the default
   agreement to 12 significant digits, never below one ULP of `reproduced` (the row's `null`); a wider bound, fixed in
   advance, only with a one-line arithmetic justification in findings.md —
   accumulation length, conditioning — and the achieved gap logged in the
   `variant` text. The tolerance is never revised after seeing the gap: a
   comparison that exceeds it books NO reimplementation, and where no
   defensible bound exists (an ill-conditioned computation), claim no
   reimplementation at all — note the instability itself in findings.md.
   Timing follows the phase-3 logs contract: every runtime measured
   (baseline and improved, improved-or-not), machine configuration, number
   of timed runs, single-run vs median; baseline and improved runtimes
   measured in this session on the same hardware with identical
   single-thread pins. Runtimes are measured at the original workload's
   own scale — the deposit's actual grids, sample sizes, and iteration
   counts — never a reduced problem or a per-call microbenchmark; the
   `variant` text names the workload timed. Timing designs must be robust
   to machine drift: on short workloads, alternate competing legs across
   repetitions rather than timing each leg in one consecutive block.

   The reimplementation baseline branches on the port's structure. Where
   the phase-3 port is structurally faithful to the original
   implementation (same loops, same algorithmic skeleton), the baseline is
   that port's runtime — unoptimized, phase-4-validated, measured in this
   session. Where the port deviated structurally from the original (it
   already vectorized what the original loops, or restructured the
   computation), build a MIMIC instead: your own code in `improvement/`,
   written on open-source libraries, that performs the original
   calculation in the original's computational order (the same loops over
   the same objects and the same work per iteration, as running and
   reading the deposit's code shows). A mimic is never a line-by-line
   translation of the deposit's code and contains no text of it; the
   no-payload rule (phase 0) and the licence gate (phase 1, rule 7) apply
   to it as they do to the port. Validate it under phase 4 like any port
   artifact, and use its runtime as the baseline. Either way the baseline
   always runs, and cross-engine speedup from porting never counts as an
   improvement gain. The reformulation baseline is the reimplemented code,
   so the two gains chain and no runtime is counted twice. The ledger
   `variant` text names the baseline artifact used.

4. **Multistart leg.** Scope (`multistart_eligible`):
   improvement-eligible calculations where we can reproduce a point
   estimate that is produced by handing a custom objective to an
   optimizer. Re-optimize with 10 starts (phase 4's multistart
   check); the starts are restricted, as far as the article, appendix and
   replication package let you read them, to values consistent with the
   economic restrictions on the solver's arguments (a parameter the
   sources bound, sign or normalize starts inside that set; a restriction
   the sources do not state is not invented), and the restriction
   applied is logged beside the starts; log the published-point
   objective value/coordinates, every start, and every attained optimum. The exercise is exhaustive over
   its scope — every eligible optimizer estimate gets the probe — and
   the change is measured relative to published, per the contract
   formula. Scope requires the published output to BE a converged
   optimum of the archive's own objective: a published point
   demonstrably NOT converged (section 4's optimizer rules) is a
   first-class finding — booked once, with the confirmed converged
   optimum as its correction — and that calculation sits OUTSIDE this
   exercise's scope, so the defect's magnitude never enters the
   multistart statistic (the improvement legs presuppose the original
   finding reproduces as an optimum). Rows for the starts tried on in-scope estimates are logged,
   so a booked `0` stays ledger-derivable.

5. **Precision leg.** Scope (`precision_eligible`):
   improvement-eligible calculations where we can reproduce a reported
   value that depends on a numerical integral or simulation; the
   exercise is exhaustive — every such value gets the probe, and a
   compute limit is a documented fence, never a silent skip. Increase
   the precision (more nodes/draws/iterations, tighter tolerances),
   holding the estimand fixed; log base and improved values. Depth is
   to saturation, subject to a >=10x minimum — the accuracy of the
   integral or simulation increases by at least a factor of 10 — and
   beyond that floor, tighten each precision-controlling
   knob until the value moves by less than its own `tolerance` field
   between successive tightenings, and book the converged alternative —
   a compute limit that stops the tightening earlier is a documented
   fence (the long-compute rule), never a silent stop. Where
   the archive's counts fall below the paper's own stated specification,
   that is a reproduction discrepancy to record, not an improvement.

6. **Logging.** Every value any leg checks or changes gets the full
   phase-3 logs-contract record (published value and any published
   inferential statistic verbatim, computed value, differ flag,
   appearance coordinates + location class, exhibit metadata, and what
   was done — the reimplementation, the reformulation, the start, the
   precision increase). The
   `largest_*_gain` and `largest_*_change` fields are
   selections over these records (phase 7.2), never fresh measurements.

## 5d. Extension — additional analysis (`extension/`)

The `extension` exercise is the additional-analysis slot for applicable
cases, executed (optionally, by verifiers) via
`extension/run_all.py`; two fields define it (an extension's findings
take alternatives rows with exercise extension (7.0), its run products
land in logs/ and its account in card/findings.md):

- `extension_found`: whether we have identified a useful extension of
  the original article that does not require additional (or different)
  assumptions beyond those made in the original (`yes`/`no`).
- `extension_type`: the nature of the registered extension; where several
  extensions are registered, the one appearing earliest in the article.
  One of: `uncertainty` — quantifies uncertainty in a quantity for which
  the article quantifies none; `sensitivity` — adds sensitivity analysis
  beyond what the article reports; `substantive` — adds a counterfactual
  or other substantive calculation. Scoped to cases with
  `extension_found=yes`.

**The registration gates.** A candidate extension registers only after
two adversarial checks, each run under the independent-checks rule
(preamble: fresh context; the self-conducted fallback is strictly
dispreferred):

1. **Assumptions probe.** The checker's goal is to find a statistical or
   economic assumption the extension needs beyond those of the original
   article. An extension that needs one does not register; it is
   recorded under `work/` with the added assumption named, never in the
   tracked files. Where the relevant literature is reachable, the
   probe includes a prior-art check; a blocked check is recorded as
   "unchecked", never as cleared.
2. **Usefulness challenge.** The checker argues the extension is not
   useful to the article's readers; the extension registers only if the
   challenge fails on its merits.

Gate verdicts and rejected candidates are internal records under
`work/`; the tracked folder carries the registered extensions, each as
its code in `extension/`, its output in `logs/` and its result in
findings.md and the ledger.

If such an extension is identified and computed, it lives in
`extension/` behind `extension/run_all.py` (same entrypoint contract as
`port/run_all.py`; all numerical output to `logs/` under the phase-3
logs contract). If none is identified, leave `extension/` absent and set
`extension_found` to `no` — never pad this slot to have something to
show, and never register as an extension anything that needs assumptions
beyond the original article's.

## 6. Book the finding — magnitudes and locations

The record carries what was checked, what reproduced, and
for every discrepancy where it is (exhibit coordinates, page), how large
it is (published value, reproduced value, the difference at printed
precision), and its mechanism, with receipts. The field table (7.2)
selects positions and magnitudes from the ledger.

- **An engine-missing value is untested, never failed.** "Failed" is reserved for a value this audit
  computed that disagrees with the record (`DIFFERS`, 7.0). A value not
  computed only because the deposit's declared engine is missing is
  NONRUNNABLE:SOFTWARE-UNAVAILABLE:<name> (7.0), a limit of this
  audit: with `declares_runnable` = `yes` it is counted as untested, never as blocked or failed, and
  leaves its section open (7.2) — and only after a port attempt whose
  result is recorded or a stated reason no port is
  possible. Not yet verified is `IN-PROGRESS`.

- **Archive defects.** Where the deposit's own payload blocks reproduction
  (missing, broken, wrong-version files; code never shipped), that is the
  finding, booked as non-runnability (7.0, 7.2). A documented
  reconstruction that reproduces the record is recorded beside it, never
  in its place; one that disagrees with the print is a discrepancy with
  its magnitude.

- **The fence.** A discrepancy is measured against the paper's own
  archive and version of record (the staged manuscript, for an
  unpublished paper); WP-only comparisons never count for a published
  paper, and a discrepancy an original-engine run fails to support is not
  booked unless the section-4 presumption has been rebutted.

- **Magnitudes, not conclusions.** A corrected calculation that changes
  what an exhibit shows is reported as the two values side by side, after
  the negative controls of section 5 and an adversarial re-derivation —
  never as a judgment about the paper's claims.

- **Exercises** (5b-5d) are their measured numbers: 5b and 5c book the
  7.2 fields (largest changes, gains, baselines), 5d books
  `extension_found` / `extension_type` with the measured result and its
  receipts in findings.md — without inflation: a same-design re-pull on a new
  vintage, a first run of an archive-unproducible exhibit, a first CI on
  a printed point value are recorded as exactly what they are. Where
  nothing was attemptable, the reason is the record (the runnable flags,
  `earliest_nonrunnable`, the ledger statuses with their labels and
  reasons) with its receipt on file.

## 7. Write the record

The record is `README.md`, `ledger/ledger.json` and `card/`, in the
layout of phase 0, written with the findings record
(`card/findings.md`) that explains it. Produce, in this order:

### 7.0 `ledger/ledger.json` — every value checked, every runtime measured

The file `<doi_safe>/ledger/ledger.json` records every value checked
and every runtime measured, in three normalized tables (`values`,
`appearances`, `alternatives`), each a JSON array, with the fields,
status values, labels, reason tokens, comparison legs and classes this
section lists; `tools/ledger` carries these token lists in one
`VOCABULARY` block. Its first top-level key is `notice`, a string stating
the record's licence as its publisher words it: `ledger_writer.py` writes
first the text its `--notice TEXT` option gives, and an empty string
without it; the validator's S2 refuses a ledger without the key or with a
notice that is not a string. One
optional top-level key is admitted beside the three tables:
`enumeration`, the frozen enumeration of the article's printed values,
one object per row with exactly the string fields `location`,
`printed`, `value_id`, `kind` (S26). No other top-level key is
admitted. A secondary-analysis row whose base value has no row in
`values` goes in the sibling working file `ledger/alternatives_unanchored.json`
(a `notice` and `rows`, each row the `alternatives` fields plus
`base_value_id` and `why_unanchored`); the
validator names the file when present and checks no row in it.

`values`: one row per value stated anywhere (text, tables, printed on a
figure, etc.) in the published article or published online appendix
whose value a reader would expect that authors have calculated by code.
This is the phase-2 census: every reported value. Its fields:

- the identity of the value: `value_id` (a slug stable across runs; how
  `findings.md` and the card refer to it), `label` (what the value is,
  in a few words), `printed` (the printed token the comparison read, at
  the value's first appearance: the number as the article prints it,
  with the sign and decimal point as read where the page's text layer
  renders a glyph differently (a minus sign rendered as another
  character, a dropped leading zero); the appearance's own `published`
  keeps the first appearance's string as extracted, and other
  appearances are documented in the `appearances` table; where the row holds a `printed_parsed`, the legs are
  checked against it, never by re-parsing `printed`, and
  where `comparison_class` names a reading (`token-reading`,
  `jpe-sign-glyph`, `en-dash`, `en-dash-minus`, `percent-as-fraction`,
  `unit-word-stripped`, `prose-approx`), `printed_parsed` is that
  reading);

- the state of the value in the record, `status`, one of:
  `REPRODUCED` (the port value meets one of the legs of the comparison
  rule, named in `comparison_leg`), `DIFFERS` (the port value meets no
  leg, for one of the classified reasons named in `vs_print_reason`),
  `IN-PROGRESS` (verification not complete: the port value and the
  engine value are left empty),
  `NOT-REPRODUCIBLE` (no value of record can be
  produced; `status_reason` says why: `NOT-A-CALCULATION`,
  `NO-PRODUCING-CODE`, `OUT-OF-SCOPE` or `NEEDS-ORIGINAL-SOFTWARE`, the
  last for a value that cannot be reproduced from documented routines
  alone — the port would need behaviour of the original software that
  its documentation does not state, or results the original run saved
  in the package; a limit of this audit, not of the package), or
  `NONRUNNABLE:<label>` (the
  producing code cannot be run; never a bare `NONRUNNABLE`). The
  runnability labels are `PACKAGE-DATA-ABSENT` (the code is shipped, the
  data it needs are not in the package), `PACKAGE-CODE-ABSENT` (the
  package lacks the producing code or ships a binary without source),
  `SOFTWARE-UNAVAILABLE:<name>` (the software or library, named in lower
  case, is not available to this audit) and `COMPUTE-TOO-HIGH` (the
  run would exceed the audit's compute limit of 1,000
  processor-hours); the first two are facts of the replication
  package, the last two limits of the audit. A `COMPUTE-TOO-HIGH`
  booking rests on a measured basis — a timed partial
  run scaled to the full computation, or a stated per-unit cost times
  the count the package's code sets — recorded in findings.md; an
  estimate with no measured basis is not this label (the row stays
  `IN-PROGRESS`). The
  same labels stand in `original_runnability` beside a port value, where
  the original package cannot be run in its own software for that value;

- the declaration, `declares_runnable`: `no` when the package explicitly
  declares that the data included are not sufficient to reproduce this
  value, `yes` otherwise — the per-value form of the case-level field;
  the carrier of the declaration follows the 7.2 rule;

- the port value and its uncertainty: `reproduced` (our value at
  floating-point precision, stored in the PRINTED unit; a range only
  under true mathematical indeterminacy; empty on every status that
  names no port value), `reproduced_se` (the uncertainty our code
  computes: a standard error, an interval, `n/a:<reason>` where none is
  definable, `pending` where the run has not finished),
  `reproduced_se_method` (one token, a head and an optional `:<detail>`:
  `mc-se`, `mc-sd-over-seeds`, `bootstrap-se`, `mc-sd:batch-means`,
  `seed-sd`, `posterior-sd`, `se`, `cluster-se`, `robust-se`, `delta`,
  `printed-se`, ...; `none` where no uncertainty is computed; only the
  port's OWN error qualifies for the port-mc-3se leg — a method whose
  head belongs to the `mc` family (`mc`, `mc-se`, `mc-sd`, `mcse-*`),
  `monte-carlo`, `bootstrap`, `seed` or `posterior`, with any `:<detail>`
  suffix; a printed, regression, cluster, robust, delta-on-printed or
  t-statistic error is not; a standard error of zero, a pending or
  non-numeric one, or one at or above the magnitude of the printed value
  is refused for that leg), `reproduced_se_n` (the sample size behind
  it: the port's own count of seeds, replications or runs, which the
  leg line names; the article's own replication count, where the ledger
  states it, is the word `paper-n-<m>` of the method's `:<detail>`, read
  from the article first and the package's own documentation second,
  never from its program code -- unknown where neither states it);

- the tolerances: `tolerance` (the prespecified tolerance defining
  "identical" for this value for declared purposes: `0` for
  bit-identical, a floating-point value otherwise, stored as the
  absolute number in the value's stored unit and fixed BEFORE any
  improved-variant comparison; JSON null where none is fixed) and `tolerance_source` (the numerical tolerance, if any, the
  calculation uses — explicit in the package's code as `<value> <ABS|REL>
  <setting> <file>:<line>`, inferred as `default <engine> <setting>
  <value>`, set by the port's own calculation as `<value> <ABS|REL>
  <setting> port`; up to three, the binding one first; empty where the
  calculation declares none);

- the comparison, on `REPRODUCED` cells: `comparison_leg`, the leg the
  port value met, one of
  - `half-unit` (within half a unit of the printed number's last digit,
    the bound inclusive: a difference of exactly half a unit meets the
    leg),
  - `port-mc-3se` (within three times the port's own Monte-Carlo or
    bootstrap standard error; the leg line names the port's count of runs
    and, where the ledger states it, the article's own replication
    count),
  - `relative-0.1pct` (a port within 0.1 percent of the print (a whole-number port value against a printed calendar year: within one year), admitted on
    deterministic and on stochastic ports alike; on a stochastic port it
    stands beside `port-mc-3se`, whichever the comparison met; a cell
    that meets it on the same sign reads
    `REPRODUCED` on this leg whatever the comparison's head said, so a
    two-step rounding meets no leg only beyond 0.1 percent of the print),
  - `printed-truncation` (the port value truncated at the printed
    precision equals the print),
  - `prose-approx` (a value the article states approximately — `about`,
    `roughly`, `around`, `approximately`, `nearly`, a range in prose —
    within one unit of the last printed digit),
  - `bound` (the print states a bound and the value satisfies it in its
    direction and strictness),
  - `qualitative` (the print is a qualitative statement — a sign,
    significance at a stated level — and the value satisfies it), or
  - `recorded-status` (the status recorded by the article's own
    verification run stands without one of the legs being met);

  `comparison_class`, how the printed token was read (`plain`,
  `token-reading`, `bound`, `en-dash`, `en-dash-minus`, `jpe-sign-glyph`,
  `percent-as-fraction`, `unit-word-stripped`, `flag:non-numeric-print`,
  `flag:convention-reading`, `reason:printconv-narrative`,
  `printconv:truncation`, `prose-approx`, `recorded-status`; on a `DIFFERS`
  cell whose only gap is a two-step rounding, `two-step-rounding`;
  `jpe-sign-glyph` reads the print's leading non-digit glyph run as the
  minus sign, in an article from any journal, and is named for the Journal
  of Political Economy, in whose PDFs the text layer can render the minus
  sign as another character); `printed_parsed`, what the comparison read
  from the printed token (the signed number on the numeric legs, the
  operator and limit on the bound leg, the statement token, if any, on the
  qualitative leg); and `printed_decimals`, the number of decimals the
  printed token carries (both empty under a `flag:` or `reason:` class);

- the archive's own output: `log_checkable` (`yes` when the package
  includes sufficient code output, e.g. logs, to verify the value) and
  `logged` (the log's own printed string for the value; empty if
  `log_checkable=no`; one-directional: a checkable log that does not
  print this value leaves `logged` empty; evidence for
  verification-against-archive, §4, never a substitute for
  `reproduced`);

- the producing code: `original_script` (the file inside the
  replication package that computes the value, where known);

- the original software's run: `engine` (product and version only, e.g.
  `Stata 17`), `engine_release` (the release the engine value was
  produced under, read from the run record's engine descriptor as
  `<software> <version>`, e.g. `Stata 17.0`, `MATLAB R2021a`; beside
  `engine`; empty when the run record names no version),
  `engine_value` (the value that run produces),
  `engine_se` (its uncertainty, where printed or definable),
  `engine_value_source` (one token: `engine-run`, a run of the shipped
  code in its original software with the run record in the case's logs;
  `shipped-output`, the package's own stored output; or
  `other-party-run`, a run of the shipped code in its original software
  made by another party, the values it printed transcribed with that
  party's agreement: those values and the engine and version the run
  used, and no message text, names or contact details of that party;
  an inference is not a source, and a
  cell whose engine value is inferred carries no `engine_value`; the
  three are the evidence a `DEPOSIT-DOES-NOT-REPRODUCE-PRINT` reason
  admits) and
  `port_vs_engine_reason` (required whenever the engine value fails
  every leg against `reproduced`: a reason token below from `DEPOSIT-DOES-NOT-REPRODUCE-PRINT` to `BUG`, chiefly `MC-ERROR` or
  `ALGORITHM`; `ENGINE-NOT-COMPUTABLE` when no engine run can exist;
  `UNDETERMINED` while the cause is open, the value then reading
  `IN-PROGRESS`);

- the reason, on `DIFFERS` cells, `vs_print_reason`: exactly one token
  of the reason vocabulary,
  - `DEPOSIT-DOES-NOT-REPRODUCE-PRINT` (the package, run as shipped in
    its own software, does not produce the printed value either; evidence
    an original-software run or the package's own stored output, never an
    inference),
  - `MC-ERROR` (the result carries Monte Carlo error: random draws the
    package does not fix, the gap beyond the legs),
  - `ALGORITHM` (a deterministic computation with more than one
    legitimate method),
  - `PRINTCONV` (a printing convention — units, a sign convention, a
    scale, a misplaced decimal point — that leaves the print outside
    every leg),
  - `ROUNDING` (the print equals the port value only after a two-step
    rounding),
  - `DATA-CHANGED-AFTER-PAPER` (the shipped data are another vintage or
    sample),
  - `TYPO` (a transcription error of the computed value, established
    against the page image),
  - `BUG` (an error in the package's code or shipped data; the narrative
    names the file and the line),
  - `NO-AUTHOR-CODE`, or
  - a runnability label where the departure is attributed to the
    original not running.

  A value whose reason is none of these reads `IN-PROGRESS`.

A `values` row carries no free-text note and no marker: its `status`
with its label or `status_reason`, its `comparison_leg` and its reason
tokens carry the whole classification, and the narrative lives in
findings.md (7.1). The writer refuses to assemble a row that carries a
key outside these tables, and the validator refuses a ledger
that carries a key or a token outside them (S2, S16, S17).

Three comparison tolerances appear in this document under one word. The
per-comparison bound of phase 4 (rule 2: derived from the arithmetic,
the measured gap recorded beside it) is what README.md's
"justified-tolerance comparison" means; the pin tolerance of an
original-engine verification script (phase 4,
`max(print-precision half-ulp, 1e-8·|v|)`) belongs to that script alone;
the ledger field `tolerance` records neither of these but the row's
prespecified identity rule (`0` for bit-identical, a floating-point
value otherwise), fixed before any
improved-variant comparison as 5c requires.

`appearances`: one row per printed occurrence of a value — the earliest
occurrence and every canonical-exhibit occurrence are mandatory, and
later in-text echoes are kept for completeness; the defined
total order over appearances (which defines terms like "earliest") is by
(doc, section, page, seq), with ordering following the order listed in
fields below

| field | meaning |
|---|---|
| `appearance_id` | key; the position slug `<doc>_<section>_p<page>_<seq>` (e.g. `article_body_p1873_2`).  |
| `value_id` | the value printed here |
| `doc` | `article`, `appendix` (ordered as listed) |
| `section` | `abstract`, `introduction`, `body`, `appendix` (ordered as listed); always `appendix` when `doc=appendix` |
| `page` | page number as printed (e.g. `1873`, `A3`) (numeric labels ordered following document order) |
| `seq` | rank in reading order among checked appearances on this (`doc`, `page`): top-to-bottom, left column before right (ordering numeric) |
| `element` | where printed: `text`, `Table 3`, `Figure 2`, `equation (7)`, etc. |
| `location` | the printed spot's key, in a form S27 admits (e.g. `t3_r2_c4`); one appearance per spot in a doc |
| `detail` | enough to find it on the page: table row and column, or a few neighboring words for text |
| `published` | the value exactly as printed, as a string (so trailing zeros and printed digits survive); for a finding not printed as a number, the printed claim in words |
| `inferential` | inferential statistics printed alongside: array of `{stat, printed}` with `stat` ∈ SE, t, p, CI, etc.; empty if none |

`alternatives`: one row per sensitivity or improvement variant tried; each variant is attempted for each eligible value — the exercises are exhaustive over their scopes

| field | meaning |
|---|---|
| `alternative_id` | key |
| `value_id` | the value the variant recomputes |
| `exercise` | `dropobs`, `multistart`, `precision`, `reimplementation`, `reformulation`, or `extension`; dropobs, improvement and extension are the analysis phases of section 5 |
| `variant` | what was tried; dropobs rows carry the mandatory `refit:` or `approx:` prefix (5b step 3) (e.g. `refit: drop unit 1372, influence rank 1`; `analytic integral replaces quadrature`); an extension row may carry `extension_type:uncertainty`, `extension_type:sensitivity` or `extension_type:substantive`. The ledger has no separate prefix field: the prefix is the first word of the `variant` text; always write it on a dropobs row (the validator reads an unprefixed dropobs row as an exact refit, with a warning, S13) |
| `value` | the value under this variant, at floating-point precision; for reimplementations, agrees with `reproduced` within that value row's prespecified `tolerance` — "identical by rule" (`0` = bit-equality, the claim where semantics are discrete) — with the achieved gap noted in the `variant` text where nonzero |
| `seconds` | runtime of this variant; `null` where timing is not of interest |
| `baseline_seconds` | runtime of the code this variant improves on (for a reimplementation: the phase-3 port where structurally faithful to the original, else the validated mimic implementation held in `improvement/` — the 5c baseline law; the reimplemented code for a reformulation), on the same machine; `null` wherever `seconds` is |
| `machine` | the hardware and software configuration on which runtimes were measured — CPU model, cores, RAM, OS name+version, BLAS/threading pins: the facts a reader needs to compare the runtimes, and only those; `null` wherever `seconds` is |
| `runs` | number of timed runs; `null` wherever `seconds` is |
| `statistic` | `single` or `median`; `null` wherever `seconds` is |
| `note` | a short note on the row, where one is recorded |
| `published`, `change`, `direction` | present on the rows that carry them (the validator admits the three keys beside the one above): the printed value the variant's row is read against, as a string; the variant's change against it; and the direction of that change, one of `same`, `larger`, `smaller`, `sign-flip`, `qualitative` (S16) |

Of the first ten fields, all but `machine` stand on every row; `machine`, `note`, `published`, `change` and `direction` are present on the rows that carry them.

**When populated.** Every case's record holds a ledger. A `values` row for every
reported value in the phase-2 census (phase 3 fills `reproduced` for
the ones it reaches; every 5b-5c leg adds its variants, and a
registered extension its `extension` rows, 5d); an `appearances` row
for every checked printed occurrence of a value (the phase-2 anchors:
each printed occurrence is its own row, at its own coordinates); an
`alternatives` row for every sensitivity or improvement variant tried
(the per-drop refits of 5b, the reimplementation / reformulation /
multistart / precision variants of 5c, the extension rows of 5d) — with the timing fields filled
per the phase-3 logs contract wherever a runtime was measured, and
`null` (all five, together) where timing is not of interest. A table
with no qualifying rows is an empty array, never padding.

**What it must satisfy.** The ledger sits in this document's inference
chain: each fact in it must be inferable from the
five sources (the published article, the published online appendix, the
published replication package, the code in `/{port, dropobs,
improvement, extension}`, the numerical output in `logs/` — the same
five-source rule as findings.md, 7.1); each `card/database.md` field
outside the six source/archive rows is derived from the ledger alone (7.2); and it is
the record's normalization of the per-calculation records in `logs/`
(phase 3, rule 3) — every row restates measurements the logs already
carry, never a fresh measurement. The reason rule (7.1) makes the
ledger the primary home of WHY: for each
non-reproducible value and each discrepancy, the `status`, its label or
`status_reason` and the `vs_print_reason` carry the classification, and
findings.md carries the narrative (7.1).

**Statuses, legs and reasons in the record.** Every row of `values`
carries its `status`; no marker or note stands in for it. Four
consequences the rest of this document relies on:

- a value this audit computed that meets no leg of the comparison rule
  is `DIFFERS` with its reason, and is the `earliest_rundifference` class
  (7.2); a `REPRODUCED` value carries no mark even where its digits differ
  from the print, because the leg it names is the comparison of record,
  and the validator checks that the named leg holds wherever the leg can be read against the print (S12);

- a value whose producing code cannot be run is `NONRUNNABLE:<label>`.
  The card's non-runnability class — the `earliest_nonrunnable` class
  (7.2) and the non-runnable tally of the Summary (7.1) — is the
  package-fact labels (`PACKAGE-DATA-ABSENT`, `PACKAGE-CODE-ABSENT`) on
  rows the package declares runnable (`declares_runnable` = `yes`). A
  project-limit row (`SOFTWARE-UNAVAILABLE:<name>`, `COMPUTE-TOO-HIGH`)
  with `declares_runnable` = `yes` is a limit of this audit, not of the package: it is reported in
  findings.md with its reason, counted untested in the coverage
  statement (7.1), never sets `earliest_nonrunnable`, and leaves its
  section open in `reproduction_status` (7.2) — the number is neither
  reproduced nor declared not reproducible. A documented restriction
  (`PACKAGE-DATA-ABSENT` with `declares_runnable` = `no`) is blocked by
  the package's own declaration and stays out of the class. A value not
  computed because nothing of record can be produced is
  `NOT-REPRODUCIBLE` with its `status_reason` (under
  `NEEDS-ORIGINAL-SOFTWARE` with `declares_runnable` = `yes`, a limit of this audit, it is counted
  untested in the coverage statement (7.1), never sets
  `earliest_nonrunnable`, and leaves its section open in
  `reproduction_status` (7.2), as a project-limit row does); a value whose
  verification is not complete is `IN-PROGRESS`; with `declares_runnable` = `yes` it is the
  untested class of the coverage statement (7.1) and leaves its
  section open in `reproduction_status` (7.2), as do a row with no values
  row, a status outside the 7.0 vocabulary and a status that contradicts its row;

- a port does not replicate the seeded random streams of the
  original software: a value that depends on such a stream, or whose
  original is unseeded Monte Carlo, is compared on the Monte Carlo leg,
  never bitwise, and the ledger books it so: `REPRODUCED` on the
  `port-mc-3se` leg when the gap lies inside three times the port's own
  resampling error (a `reproduced_se` of the port's own family), and
  `DIFFERS` with the reason `MC-ERROR` when it meets no leg;

- a range-valued `reproduced` is allowed only under true mathematical
  indeterminacy, which findings.md states; a range is never a printed
  reproducing base (7.2), so it is neither a champion nor an eligibility
  ground.

Absolute filesystem paths never appear verbatim in tracked artifacts —
not even the authors' own (a hardcoded absolute home path in deposit
code): the
7.6 sweep refuses them regardless of
origin. Cite such a line with the path elided — `cd "<absolute path>"` —
in the ledger's text cells and findings.md alike; the verbatim line lives in the
internal working record under `work/`.

**Assembly and the validator gate.** Assemble the ledger from source
fragments under `work/ledger_sources/` with
`python3 <workflow-clone>/tools/ledger/ledger_writer.py
<path-to-case-folder> --notice "<the record's licence statement>"` (the
tools take case directories as positional arguments; without `--notice`
the ledger's `notice` is empty; this project's own ledgers pass the text
"This record is licensed under the MIT License (LICENSE at the repository
root); the printed values it quotes remain the article's under the
article's terms (NOTICE)."; fragments carry any
subset of the three tables; mechanical rows are emitted by the case's
own scripts, authored rows carry the print-side facts — see
`tools/ledger/ledger_writer.py`), or produce it any other way. Either way the
gate is the same and mandatory:
`python3 <workflow-clone>/tools/ledger/ledger_validate.py
<path-to-case-folder>` must report VALID —
schema checks S1-S17 and S23-S28 (field sets and order, types, key uniqueness,
referential integrity in both directions — every appearance points at a
value (S5) and every `values` row has at least one appearance (S23) —,
the `appearance_id` slug rebuild, ordering
totality, the vocabulary of record field by field (S16), the status
against the print (S12), a token outside this section's lists refused by name (S17),
the range form under the indeterminacy clause, timing
null-covariance, and no internal-infrastructure strings), the inference-chain checks
S20-S22 (7.2), and consistency
checks C1-C8 against `card/database.md` (each derivable field
CONSISTENT with its derivation, never CONTRADICTS). The
gate is part of the final self-check (7.6), which also names five
checks that report a warning rather than an error.

### 7.1 `card/findings.md` — the findings record, under the five-source rule

One markdown file stating what was checked, what reproduced, what did
not, and what was added — with receipts. The **five-source rule** governs
every sentence, and holds over the ledger and findings.md together: each
fact in `<doi_safe>/ledger/ledger.json` or
`<doi_safe>/card/findings.md` must be inferable from one or more of:

1. the final, published article;
2. the final, published online appendix;
3. the final, published replication package;
   (for an unpublished paper, read sources 1-3 as the STAGED manuscript,
   appendix, and replication package — closure over the declared evidence
   base is the rule; publication status is provenance recorded in
   phase 2, never a precondition)
4. the code in this folder's `/{port, dropobs, improvement, extension}`;
5. the numerical output in this folder's `logs/`.

Nothing else is admissible. (`original/` verification scripts are
authored FROM findings.md — cite them as confirmation vehicles, never as
a source a fact is inferred from.) In particular: no session narrative
("I then tried..."), no references to `work/`, to scratch paths, to
machine names, to compute infrastructure, or to any material outside the
five sources.
A reader holding the published article + appendix + deposit + this folder
must be able to verify every claim; a claim that needs anything else
either gets its evidence added to `port/`+`logs/` or is cut.

Required content (sections in this order, omitting only what is empty):

- **Summary**: the coverage statement over distinct reported values,
  and the discrepancy tally by class (print discrepancies, description
  class, non-runnable), each with its earliest location. The coverage
  statement says how many values are verified / failed / blocked /
  untested, by the statuses of 7.0, the four summing to the total:
  - verified: `REPRODUCED`;
  - failed: `DIFFERS`;
  - blocked: `NOT-REPRODUCIBLE` (other than under `OUT-OF-SCOPE` or
    `NEEDS-ORIGINAL-SOFTWARE`) together with `NONRUNNABLE:<label>` under
    a package-fact label, and every row of the next line whose `declares_runnable` is `no`;
  - untested, not blocked: `IN-PROGRESS` together with
    `NONRUNNABLE:<label>` under a limit of this audit
    (`SOFTWARE-UNAVAILABLE:<name>`, `COMPUTE-TOO-HIGH`) and
    `NOT-REPRODUCIBLE` under `OUT-OF-SCOPE` or `NEEDS-ORIGINAL-SOFTWARE`, each with `declares_runnable` = `yes`.

  Values verified on the `port-mc-3se` leg or as a range are counted as
  verified AND reported as their own subcategory — "N verified, of which
  M within three times the port's own resampling error or as a range" —
  never silently pooled with the other verifications and never counted
  as failed; where any value is verified on the `recorded-status` leg,
  the statement adds "of which K under the article's own verification
  status", never silently pooled with the compared verifications.

- **Description-class discrepancies.** Where a printed value reproduces
  the code that produced it but misdescribes its quantity (a label or
  description mismatch), or reproduces a shipped output whose own
  computation is shown defective, book it as a discrepancy of the
  DESCRIPTION CLASS: counted in the discrepancy tallies, the mechanism
  recorded as the finding beside the value the correct description
  yields and the magnitude of the difference; where such discrepancies
  cover a whole panel, column, or family of exhibits, name the family
  and its extent. In the ledger: where the correct description yields a
  different value, the row books that value as `reproduced`, its
  `status` `DIFFERS` with its `vs_print_reason`, and the mechanism lives
  in findings.md; where the number matches as printed and only its
  description is wrong, the row stays `REPRODUCED` and the mechanism
  lives in findings.md. A label, heading,
  or window defect over numbers that reproduce from the archive as
  printed is a label defect: the wrong label named in the finding, the
  numbers verified.

- **Findings**: each finding with exhibit coordinates (table/figure,
  panel, row/column, page), the published value verbatim, the reproduced
  or corrected value where one exists (otherwise that the value was
  blocked or not reproduced, and why), the evidence paths (`port/...`, `logs/...`,
  `original/...`), and the anchor class (VoR vs accepted-ms vs WP vs
  draft), quoted VERBATIM in any downstream use.

- **The reason, for every instance.** For any article for which we could
  not run a piece of analysis that the package declares as runnable, or
  for which we found a discrepancy, `<doi_safe>/ledger/ledger.json` (and
  possibly also `<doi_safe>/card/findings.md`) explains the reason for
  each instance of non-runnability and for each discrepancy. So each
  non-runnability instance and each discrepancy carries an explanation
  of WHY — its class in the affected value's ledger row (the `status`
  with its label or `status_reason`, the `vs_print_reason`, 7.0) and its
  narrative here in findings.md, with the receipts and the forensic
  detail the tokens cannot carry — a pinned mechanism, not a restatement
  of the mismatch.

  Name the cause class. For non-runnability, e.g. undocumented missing
  input file / data / code, broken or truncated payload, hardcoded
  external path, unresolvable dependency (a construct the substitute
  engine lacks or a dependency the audit host could not load is a limit of
  this audit, `SOFTWARE-UNAVAILABLE:<name>`, 7.0, and says nothing about
  the deposit); and, for each non-runnability instance, a non-runnability
  receipt: the affected print coordinates, the list of deposit paths
  (wildcards allowed) that would be needed to run the declared analysis,
  and the omission status. For a discrepancy, e.g. code error (wrong
  variable, wrong sample, wrong formula, stale hardcoded figure),
  engine/environment convention (RNG stream, rounding, collinearity drop
  order, solver default), numerical-method fragility (unconverged optimum,
  insufficient precision, seed variation), or version/vintage drift
  (package, engine, or data revision between the authors' run and the
  archive).

  Give the forensic evidence that separates code from environment from
  vintage: the offending code line — for a code-caused discrepancy, quote
  only the lines that show the mechanism, with their `archive/`-relative
  path and line range (eliding any absolute filesystem path inside the
  excerpt to `<absolute path>`, per the absolute-path rule of 7.0), and
  the corresponding original log excerpt where one exists (the port's
  otherwise), trimmed the same way — the convention pinned (cite the
  vendor's documentation where it decides it), or the vintage artifact (an
  archived log or output whose digits match one candidate mechanism and
  not the other). When the evidence is insufficient to pin the mechanism,
  write "undetermined" and state what was ruled out; the five-source rule
  applies to the reason exactly as to every other fact.
- **Receipt tables for every discrepancy**: published value (left column)
  vs corrected value (right column), one row per affected cell, with
  coordinates. These tables restate for a reader values the ledger
  already carries; a card takes its values from `ledger/ledger.json`
  (see 7.5), so a value missing from the ledger cannot reach the card.
- **Execution record**: what ran, what failed as-shipped, what was
  repaired and how, engine labels, the `logs/` filename for every
  claim, and the deposit's licence or terms as phase 1 recorded them
  (the file and its statement, or `none stated`). It states the
  execution step(s) that reproduce the findings — `python3
  port/run_all.py`, then `python3 port/run_all.py --negative` (the
  negative control must trip as designed), and whichever of
  `{dropobs, improvement, extension}/run_all.py` are present — and, for
  a case with an `original/` verification script (section 4), one
  `Original:` line naming it: the script's version line states the
  engine and version only, so a package or toolbox requirement or a run
  condition the script needs lives here, in a parenthetical in plain
  words with no nesting, in the form
  ``Original: `original/<script>` (<plain words>)`` — for example
  `(requires reghdfe)`, or
  `(run without a global version line so the bootstrap draws on the mt64 default stream)`;
  the parenthetical is absent when the script needs nothing. The script
  is run from the case folder root on the engine its header names, and
  its log lands in `logs/original_<UTCstamp>.log`.
- **Improvements and extensions** (if any): speedups, multistart
  escapes, precision upgrades, sensitivity results, registered
  extensions (phases 5b-5d) — each with the measured numbers that
  phase 7.2's fields will select.
- **Limits**: what was not checked and why. (findings.md
  states the current result; the dated corrections trail stays in the
  internal working record under `work/`, per the append-only law.)

Language rules: every claim must be traceable to a `logs/` file or one of
the five sources; "verified" means a command you ran; "code-reviewed"
means you read it and did not run it; prior-art checks that failed
(paywall or other access restriction) are reported as "unchecked", never as "none exists".

### 7.2 `card/database.md` — the per-article field table

A minimal file: ONE two-column table and nothing else — the file consists
only of a table of fields, so no heading (the
article's identifying link lives in the case `README.md`). A closing
HTML comment may state the record's licence, as the ledger's `notice`
does (7.0). Its rows are the
fields of the field table below (field set and order fixed). Every value
outside the six source/archive rows is derived from `ledger/ledger.json` alone (each such field
can be inferred from the ledger, which is itself under the five-source
rule); `card/findings.md` explains the record and supplies no other
cell. Use `—` for empty/not-applicable. Template:

```markdown
| field | value |
|---|---|
| manuscript_source | none|published|draft |
| appendix_source | none|published|draft|NA |
| archive_doi | DOI of the replication archive |
| archive_location | URL of the replication archive |
| archive_status | downloaded|not downloaded|defective |
| erratum_link | — or URL |
| declares_runnable | yes|no |
| earliest_nonrunnable | abstract|introduction|body|appendix|none |
| earliest_logdifference | abstract|introduction|body|appendix|none |
| earliest_rundifference | abstract|introduction|body|appendix|none |
| reproduction_status | complete|package-gated|incomplete |
| dropobs_eligible | yes|no |
| largest_dropobs_change | — or number (0, Inf conventions below) |
| improvement_eligible | yes|no |
| largest_reimplementation_gain | — or ratio (1 if none found) |
| largest_reformulation_gain | — or ratio (1 if none found) |
| largest_reimplementation_baseline | — or seconds (— if no timed attempt) |
| largest_reformulation_baseline | — or seconds (— if no timed attempt) |
| multistart_eligible | yes|no |
| largest_multistart_change | — or number (0, Inf conventions below) |
| precision_eligible | yes|no |
| largest_precision_change | — or number (0, Inf conventions below) |
| earliest_rundifference_published_rounded | — or verbatim printed string |
| largest_dropobs_published_rounded | — or verbatim printed string |
| largest_multistart_published_rounded | — or verbatim printed string |
| largest_precision_published_rounded | — or verbatim printed string |
| earliest_rundifference_published_inferential | — or verbatim printed string with descriptor (SE, P, CI, ...) |
| largest_dropobs_published_inferential | — or verbatim printed string with descriptor (SE, P, CI, ...) |
| largest_multistart_published_inferential | — or verbatim printed string with descriptor (SE, P, CI, ...) |
| largest_precision_published_inferential | — or verbatim printed string with descriptor (SE, P, CI, ...) |
| earliest_rundifference_published_full | — or full-precision number |
| largest_dropobs_published_full | — or full-precision number |
| largest_multistart_published_full | — or full-precision number |
| largest_precision_published_full | — or full-precision number |
| earliest_rundifference_alternative_full | — or full-precision number (`[min, max]` for a range) |
| largest_dropobs_alternative_full | — or full-precision number |
| largest_multistart_alternative_full | — or full-precision number |
| largest_precision_alternative_full | — or full-precision number |
| extension_found | yes|no |
| extension_type | —|uncertainty|sensitivity|substantive |
```

(The article's identifying link — the DOI link, or the title and
version or date of a draft — lives in the case `README.md`, not in
this table.)

**The inference chain.** Outside the six source/archive rows, this table is a pure function of
`ledger/ledger.json`, which rests on the five sources alone. Every
non-blank cell outside the six source/archive rows (`manuscript_source`
through `erratum_link`: case metadata the ledger does not carry, read
from `findings.md`) is
derived from the ledger by the chain function
(`tools/ledger/gen_database_md.py`); any other cell the ledger does not derive is
`—`, never filled from `findings.md`. A statement of a field in
`findings.md` — a deliberately marked line, `- **field**: value`,
`| field | value |`, `` `field` = value ``, or the field name opening
the line — explains the
record and is read by the gate as a cross-check: it never differs from
the derivation, and one field carries one statement of record (a later
line replacing an earlier value says so). The evidence behind a cell
lives in the article, the appendix, the package, the code, or the
numerical output in `logs/` — never in an ad-hoc summary file (a `.md` or
`.json` written beside an exercise, or a non-`.log` file under `logs/`);
numbers belong in `logs/*.log` and in ledger rows. `ledger_validate.py` enforces the
decidable part of this as S20-S22 (7.0 gate; 7.6 item 3): a non-blank cell the
ledger does not derive is an S20 finding, a non-blank cell that differs from its
derivation or from the findings statement of record an S21 error, and a
findings statement whose only cited source is an ad-hoc summary file is
an S22 error for a numeric, printed-string or `earliest_*` cell — the
statement is replaced by one citing the `logs/*.log`; a documentation
reading or an eligibility call cited to such a file is flagged (S22
warning) for the same replacement.

**Field-by-field measurement instructions.** Fill each field ONLY as
specified here; if the measurement was not performed, the value is
`—` (or the field's explicit "not run" vocabulary), never a guess. The
governing law is the phase-3 logs contract, rule 3: every calculated
field below is a SELECTION over the per-calculation records in `logs/`,
never an independent measurement — filling a field must never require
running anything, only selecting from records that phases 3-5d already
wrote.

- `manuscript_source` / `appendix_source`: which version of the article /
  online appendix the audit actually reviewed — `published` (version of
  record) or `none` (not reviewed): an audit whose only manuscript
  sighting is a working paper or an accepted manuscript books `none` —
  no published version was reviewed — with the fence recorded in
  findings.md (phase 2);
  `appendix_source` is `NA` when the paper has no online appendix. A
  standalone unpublished case books `draft` (the phase-2 `draft`
  provenance class). This
  is the provenance class of your phase-2 print anchors, not a statement
  about what exists.

- `erratum_link`: URL of any published erratum/corrigendum for the
  article, found from the journal's page for the article; `—` if none
  found (record in findings.md if the check itself was blocked). For an
  unpublished paper there is no journal page: book `—`.

- `declares_runnable`: the phase-1 documentation fact (`yes`/`no`), with
  its receipt (reviewed-file inventory and transcription, or the
  no-contrary-declaration record) in `card/findings.md`.

- `earliest_nonrunnable`: the location class (`abstract`, `introduction`,
  `body`, `appendix`) of the earliest print anchor that cannot be
  reproduced because of *undocumented* omissions from the package
  (missing files/data/code the documentation does not disclose).
  Documented restrictions (a declared confidential-data fence:
  `PACKAGE-DATA-ABSENT` with `declares_runnable` = `no`) do NOT
  count. The selection runs over the `NONRUNNABLE:<label>` rows of the
  ledger (7.0) whose label is a fact of the package
  (`PACKAGE-DATA-ABSENT`, `PACKAGE-CODE-ABSENT`) and whose
  `declares_runnable` is `yes`. A row under a limit of this audit
  (`SOFTWARE-UNAVAILABLE:<name>`, `COMPUTE-TOO-HIGH`, or a
  `NOT-REPRODUCIBLE` row under `NEEDS-ORIGINAL-SOFTWARE`) whose `declares_runnable` is `yes` never sets this
  field: it is reported in findings.md with its reason, counted untested
  (7.1), and leaves its section open in `reproduction_status` (below); a
  card that books such a row as the anchor fails the gate (C1), and a
  card that books `none` beside only such rows passes it.
  `none` if no such anchor. A selection over the `logs/` records
  (equivalently, the ledger's rows): "earliest" is the minimal
  appearance under the ledger's total order — (doc, section, page, seq),
  never the coarse class ordering alone — among the qualifying records;
  the field reports that appearance's `section`.

- `earliest_logdifference`: same selection rule, over the `values` rows
  with `log_checkable = yes` whose `logged` string (7.0) disagrees with
  the printed `published` at the printed precision — the package's own
  artefacts declaring the number differently — whether or not our
  reproduction agrees with either. A `logged` string that is not one
  number decides nothing, and so does a row whose `logged` string equals
  its own `reproduced`, that value not a whole number, with no shipped
  artefact named in its `label` or `original_script` (a port output
  booked as a log, never a log); a whole number (a count) is written with
  the same digits by every output and stays in the comparison. A log that renders
  a nonzero printed value under one of the fixed renderings — scale x1, x100
  or /100; sign; rounding or truncation at the printed digits — does not
  differ; the exemption is mechanical, needs no narrative, and the
  matched rendering is reported in the chain function's sidecar, never
  in the ledger. No tolerance fence
  applies; the printed precision is the comparison. `none` if no checkable log
  string differs, including when the package ships no checkable log at
  all; the cell is blank only while the comparison is pending. This is a
  statement about the archive, never about our run: `logged` never
  substitutes for `reproduced` (7.0), and a row may be a log difference
  and a run difference at once.

- `earliest_rundifference`: same selection rule, over the records whose
  reproduction RUNS but yields a different value under phase 4's
  comparison law (a failure at the print contract beyond justified
  tolerance). `none` if everything that
  ran matched. All three earliest_*
  selections run over NUMERIC anchors only. A qualitative code-supported
  claim is checked through a logged predicate: the supporting
  calculation(s), the direction or threshold the prose asserts, and
  whether the reproduced values satisfy it — recorded in `logs/` and the
  ledger through the claim's supporting value rows, and stated in
  findings.md as the reproduced values beside the printed predicate;
  qualitative claims never enter an earliest_* or largest_*
  selection.

- `reproduction_status`: `complete`, `package-gated` or `incomplete`,
  read from the ledger alone over the values the article's appearances
  name -- the values an appearance in the abstract, introduction, body
  or appendix names (the audit covers the findings stated in the
  article or its appendix); a values row no
  appearance names counts for nothing here; a value an appearance names
  with no values row is open; an empty set of named values leaves the
  field open.
  `complete`: all values recomputed except for package-documented
  exclusions. `package-gated`: all values recomputed except for
  package-undocumented exclusions as well. `incomplete`: the residual. A value
  is recomputed when its row is a `REPRODUCED` or `DIFFERS` cell (a
  port value of record; a difference is a finding, not a gap). A
  package-documented exclusion is a row whose own `declares_runnable`
  is `no` (the package declares the value not reproducible from what it
  ships), whatever `NONRUNNABLE:<label>`, `NOT-REPRODUCIBLE` or `IN-PROGRESS` status it carries without a port value. A package-undocumented exclusion
  is a `NONRUNNABLE:PACKAGE-DATA-ABSENT` or
  `NONRUNNABLE:PACKAGE-CODE-ABSENT` cell, or a `NOT-REPRODUCIBLE` cell
  with `status_reason` `NO-PRODUCING-CODE`, on a row the package
  declares runnable: a fact of the package its documentation does not
  disclose. A `NOT-REPRODUCIBLE` cell with `status_reason`
  `NOT-A-CALCULATION` is not a value to recompute and counts for
  nothing. Every other row is open and makes the field `incomplete`:
  an `IN-PROGRESS` cell, a `NONRUNNABLE:<label>` cell under a limit of
  this audit (`SOFTWARE-UNAVAILABLE:<name>`, `COMPUTE-TOO-HIGH`), a
  `NOT-REPRODUCIBLE` cell with `status_reason` `OUT-OF-SCOPE` or
  `NEEDS-ORIGINAL-SOFTWARE` (a limit of this audit), a value
  an appearance names with no values row, a status outside the 7.0
  vocabulary or one that contradicts its row. "Leaves its section open" (6, 7.0) means
  exactly this: the row is open and the field reads `incomplete`.

- `dropobs_eligible`: `yes` exactly when the phase-5b step-1 criterion
  holds (runnable code; a reproducible point estimate whose inferential
  method implies an independent unit; a representable empirical
  influence function); `no` otherwise, with the reason in findings.md.

- `largest_dropobs_change`: a selection over the phase-5b logs, over all
  (point estimate, dropped observation) pairs — the point estimates the
  step-1 criterion admits, never an inferential statistic derived from
  one: the largest change in
  absolute deviation relative to the initial absolute value, i.e.
  `abs(largest_dropobs_alternative_full - largest_dropobs_published_full)
  / abs(largest_dropobs_published_full)` for the maximizing pair. The
  field is `—` whenever `dropobs_eligible` is `no`. Zero means
  the post-drop and base values agree under the phase-4 tolerance
  recorded for that comparison;
  `Inf` if `largest_dropobs_published_full` is zero (a zero base that
  did not move is a change of 0; a zero base that moved is `Inf`).

- `improvement_eligible`: `yes` exactly when the phase-5c step-1
  criterion holds (runnable code; a reproducible reported value that
  depends on numerical optimization, integration, simulation, or other
  approximate numerical method); `no` otherwise. All improvement-
  dependent `largest_*` fields are `—` whenever the corresponding
  `*_eligible` is `no`; the `1` (speed) and `0`/`Inf` (change)
  conventions apply only when the exercise is eligible: the speed
  gain cells book `1` wherever no qualifying speedup was measured, the
  run recorded or owed, and the baseline cells the runtime measured
  (the baseline rows below); the change cells stay `—` until the
  exercise has run over a reproducing base.

- `largest_reimplementation_gain`: largest measured speed increase
  (ratio: baseline runtime / improved runtime, the baseline being the
  faithful port or the validated mimic per the 5c baseline law) across
  all improved
  calculations, obtained by KEEPING the algorithm and improving the
  implementation (phase 5c speed leg). Scope: all calculations with
  `improvement_eligible=yes`. `1` if no qualifying speedup was found. A
  selection over the phase-5c runtime records (which carry machine
  configuration, run counts, single-vs-median per the logs contract);
  the improved implementation must have reproduced the original's values
  under phase 4's tolerance law for its runtime to qualify.

- `largest_reformulation_gain`: same measurement and scope, where the
  speedup comes from CHANGING the algorithm (same estimand, same answer
  under the tolerance law). `1` if no qualifying speedup was found.

- `largest_reimplementation_baseline` / `largest_reformulation_baseline`:
  the runtime, in seconds, of the baseline against which the
  corresponding booked gain was measured — for a reimplementation the
  faithful port or validated mimic per the 5c baseline law — the
  original implementation as replicated by the port or mimic, measured
  in-session on the same hardware; for a reformulation the
  reimplemented code, so the two gains chain. A selection over the same
  phase-5c runtime records as the gains (the ledger's
  `baseline_seconds`). Scope: all calculations with
  `improvement_eligible=yes`; the measured baseline runtime whether or
  not a speedup was found, so a gain of `1` sits beside the runtime it
  was measured against, and `—` where no timed attempt exists (the
  gain cell then reads `1` by its own row).

- `multistart_eligible`: `yes` exactly when the phase-5c step-4 criterion
  holds (`improvement_eligible=yes` and a reproducible point estimate
  produced by handing a custom objective to an optimizer); `no`
  otherwise.

- `largest_multistart_change`: largest change (absolute deviation
  relative to initial absolute value) in a reported calculation from
  re-optimizing with 10 starts drawn within the economic restrictions on
  the solver arguments implied by the published article, appendix and
  replication package, as far as they can be read (5c step 4), i.e.
  `abs(largest_multistart_alternative_full -
  largest_multistart_published_full) /
  abs(largest_multistart_published_full)` for the maximizing point
  estimate (the step-4 object, never a statistic derived from one),
  selected over the phase-5c multistart records. Zero if no change
  relative to published; `Inf` if `largest_multistart_published_full` is
  zero (a zero base that did not move is a change of 0; a zero base that
  moved is `Inf`).

- `precision_eligible`: `yes` exactly when the phase-5c step-5 criterion
  holds (`improvement_eligible=yes` and a reproducible reported value
  that depends on a numerical integral or simulation); `no` otherwise.

- `largest_precision_change`: same relative measure and selection, for
  increasing the accuracy of a numerical integral or simulation by
  >=10x (more nodes/draws/iterations, tighter tolerances), holding the
  estimand fixed, over the phase-5c precision records. Zero / `Inf` conventions as
  above.

- The sixteen `{earliest_rundifference, largest_dropobs,
  largest_multistart, largest_precision}_{published_rounded,
  published_inferential, published_full, alternative_full}` fields
  expose the raw ingredients of the cell each headline field selected. For
  each exercise prefix:

  - `_published_rounded`: the value of that quantity exactly as it
    appears in the article or appendix, including the article's (or
    appendix's) own rounding, as a string (so that trailing zeros and
    the printed number of digits survive) — transcribe verbatim,
    significance stars included; a published string unparsable as a
    number is exempt from numeric comparison (keep
    "0.00", "-0.000", the sign as printed).

  - `_published_inferential`: any inferential statistic (standard
    error, confidence interval, p-value) published alongside the
    `_published_rounded` quantity, exactly as it appears in the article
    or appendix, including the article's (or appendix's) own rounding,
    as a string (so that trailing zeros and the printed number of
    digits survive), and with a descriptor (SE, P, CI, etc.) — the
    descriptor plus the verbatim printed string, taken from the selected
    record's published-inferential field (phase-2 pairing), rendered
    `<descriptor>=<printed>` with several joined by `; `: `SE=0.041`,
    `CI=[0.21, 1.38]`, `P=0.032`. `—` when the article
    publishes no inferential statistic alongside that quantity, even if
    the headline field itself is filled.

  - `_published_full`: the full-precision counterpart of the
    `_published_rounded` quantity — for the change-type
    exercises (dropobs / multistart / precision) this is the base
    (no-change) value from the exercise's base log record; for
    `earliest_rundifference` it is a full-precision recovery of the
    printed value from the authors' own shipped artifact (an archived
    log or output file carrying the unrounded value), `—` where no such
    artifact exists — never our differing reproduction, which is
    `_alternative_full`.

  - `_alternative_full`: the value of the `_published_rounded` quantity
    after the change described by the exercise, at floating point
    precision — the post-drop value for the maximizing dropped
    observation, the best-multistart value, the higher-precision value,
    or (for `earliest_rundifference`) the differing value our
    reproduction produces.

  For the `largest_*` prefixes, when the selected value has more than
  one printed appearance, the reporting appearance is the EARLIEST
  printed one in the ledger's position order — and
  `_published_inferential` is read from that same appearance.
  All four come from the selected records (for `earliest_rundifference`,
  `_published_full` comes from the authors' shipped artifact rather than
  a `logs/` record); all four are `—` when
  the corresponding headline field is `none`/`—`.

- `archive_doi` / `archive_location`: the replication archive's own DOI
  and its landing URL, booked in the DOI-resolver form
  (`https://doi.org/<archive_doi>`) wherever the archive has a DOI; where
  no DOI exists, the precedence is: the publisher-hosted permanent
  article or repository page, else a user-specified label (for a
  working paper staged locally, an author-page URL counts as a
  user-specified label). Sourced from the journal's or
  repository's page for the article —
  the same URL the case `README.md` gives as the replication-package link; if
  the journal's or repository's page is unreachable, record `—` and note
  the blocked check in findings.md. For an unpublished paper whose
  deposit was staged locally (7.3), book the deposit's own DOI and
  landing URL where it has them; otherwise `—`, with the staging
  provenance recorded in findings.md.

- `archive_status`: `downloaded` when the deposit was fetched and
  staged in `archive/` for this audit; `defective` in the rare case
  where the package the host serves is corrupted or unreadable.

- `extension_found`: `yes` wherever the ledger holds an `extension` row
  of `alternatives` (phase 5d registers a useful extension of the
  original article — one that does not require additional or different
  assumptions beyond those made in the original — as such a row, 7.0);
  `no` otherwise.

- `extension_type`: the nature of the registered extension —
  `uncertainty` / `sensitivity` / `substantive` per the phase-5d
  definitions — as the extension row's `variant` names it
  (`extension_type:uncertainty`, `extension_type:sensitivity`,
  `extension_type:substantive`); where several extensions are
  registered, the one whose value appears earliest in the article
  (the ledger's total order over appearances). `—` unless
  `extension_found=yes`.

### 7.3 `README.md` — the case front page

Exactly three things, and no other contents:

1. the article link — the DOI link for a published article; the
   manuscript's title and version or date for an unpublished one;
2. the replication-package link — the URL the deposit is fetched from
   (`archive_location`, 7.2), wherever the deposit has a posted URL;
   where it has none, the line is omitted;
3. the results line, which names the ledger and the card.

A closing HTML comment may state the record's licence, as the ledger's
`notice` does (7.0).

Template:

```markdown
Article: https://doi.org/<DOI>

Replication package: <archive_location URL>

Results: `ledger/ledger.json` (every value checked) and `card/` (the summary card: `card.pdf`, its source `card.tex`, and the index fields `database.md`).
```

### 7.4 `work/verdict.json` — internal

The machine-readable coverage record is an INTERNAL artifact
(coverage surfaces in the findings.md Summary, 7.1).
`coverage` carries the distinct-value counts of the Summary;
`headline_findings` lists each discrepancy as location, magnitude,
mechanism and receipt path; `fences` names the anchor classes in play;
`engines_used` and `logs` are the execution record. Write it under
`work/`:

```json
{
  "rid": "<doi_safe>",
  "coverage": {"anchors_total": 0, "anchors_verified": 0, "anchors_failed": 0, "anchors_blocked": 0, "anchors_untested": 0},
  "headline_findings": ["..."],
  "fences": ["WP-anchored", "VoR-unsighted", "seed-variation", "..."],
  "engines_used": ["python3+numpy", "octave-8.4"],
  "logs": ["logs/..."]
}
```

Coverage counts are over DISTINCT reported values: a value calculated
once and discussed in ten places is one unit of coverage, not ten. Every
appearance is still extracted, located, and verified (phase 2's
appearance coordinates; the ledger's appearance records), and appearance
counts may be reported alongside as secondary bookkeeping — but the
`anchors_*` denominators, and any coverage statement, count distinct
values.

`work/MANIFEST.tsv` (one `sha256<TAB>relative-path` line per tracked
file — the walk covers `<doi_safe>` minus `archive/`, `work/`, `annex/`, `temp/`, `.history/` and `local/`,
i.e. exactly the tracked set, with paths relative to `<doi_safe>`) is
likewise internal — a packaging self-check.

### 7.5 `card/card.tex` and `card/card.pdf` — the summary card

Write the summary card, `card/card.tex`, and compile `card/card.pdf`
from it, in the layout the README of
[AIDataEditorDatabase](https://github.com/MetaEconomics/AIDataEditorDatabase)
states. That repository holds each case's record — `README.md`,
`ledger/ledger.json` and `card/` with `database.md`, `card.tex` and
`card.pdf` — as `cases/<doi_safe>/`. A card takes the values it shows
from `ledger/ledger.json`, so the ledger must carry every value a card
shows, with its exhibit coordinates.

### 7.6 The independent audit pass and the final self-check

Before declaring the case done, run the **independent audit pass** — a
second look, under the independent-checks rule (preamble), at three
places:

- **Sampled provenance audit.** Re-verify a sample of ledger appearances
  against the staged manuscript at their recorded coordinates; escalate
  to exhaustive if any disagreement is found.
- **Anchor reconciliation.** Every phase-2 anchor accounted for as
  verified, failed, blocked, or untested, with the totals reconciling.
- **Adversarial discrepancy pass.** Every discrepancy re-examined by a
  checker whose goal is to overturn it; only survivors remain in
  `card/findings.md`.

Audit-pass outcomes and working notes are internal records under
`work/`; the tracked folder carries the result the pass leaves: the
findings that survive it and the ledger as the pass verified it.

Then verify from a clean shell:

1. the record is complete — `README.md`, `ledger/ledger.json`,
   `card/database.md`, `card/card.tex` and `card/card.pdf` — and
   the tracked folder contains exactly `README.md`, `card/`, `port/`,
   `original/` (if any discrepancy or non-runnability claim), `dropobs/` / `improvement/` /
   `extension/` (each if applicable), `logs/`, `ledger/` and the
   case-folder `.gitignore`, beside the git-ignored `archive/` and —
   where used — the git-ignored `annex/`, `temp/`,
   `.history/` and `local/` — and NO `work/` references
   anywhere inside it (`grep -r work/ <tracked files>` comes back empty,
   and likewise for absolute paths and host names: the folder is
   self-contained and portable), every tracked filename
   is portable across standard operating systems (no characters illegal
   on Windows — `< > : " | ? *` or control characters — no names
   differing only by letter case, no trailing dots or spaces), and no
   tracked file
   exceeds 5MB (a hit means a payload or annexable output was
   misclassified — investigate; never truncate);

2. `python3 port/run_all.py` from the case folder exits 0 and regenerates
   the `logs/` records it claims, and `python3 port/run_all.py
   --negative` trips as designed (exit 1);

3. `python3 <workflow-clone>/tools/ledger/ledger_validate.py
   <path-to-case-folder>` reports VALID — the 7.0 schema gates (S1-S17,
   S23-S28) pass, the inference-chain checks S20-S22 (7.2) pass and no
   `card/database.md` field CONTRADICTS the ledger
   (C1-C8). Five of these checks report a warning: the module-level
   constants below in `tools/ledger/ledger_validate.py` are `True`, and
   while a constant is `True` its check reports a WARNING instead of an
   error (set to `False`, it reports an error), so a ledger that fails
   only these checks is reported VALID with the warnings listed. The five, and what
   each reports as a warning:
   - `C4_NO_RECORD_WARN_ONLY` — a `largest_*_gain` above 1 or a
     `largest_*_baseline` runtime booked in `card/database.md` with no
     timed row of its exercise in the ledger;
   - `C7_PRINT_CONTRACT_WARN_ONLY` — a numeric `*_published_full`
     whose printed form differs from its `*_published_rounded` (for a `largest_*` full with a champion row: also under that row's leg and the scale reading, the row deterministic and stating no tolerance);
   - `S23_ORPHAN_WARN_ONLY` — a `values` row with no appearance;
   - `S24_YEAR_TAIL_WARN_ONLY` — an appearance whose `published` is
     the tail of a year range printed in its own `detail` or `element`;
   - `S25_AUDIT_PROSE_WARN_ONLY` — an appearance whose `published`
     is an audit description of a figure element rather than the
     printed string or the printed claim in words;

4. every `card/database.md` field passes its measurement instruction, and
   every ledger row and findings.md fact traces to the five sources;

5. the independent audit pass above has run, and every issue it raised
   is resolved or recorded.

---

### 7.7 The verify script and the verify library

A case's verify script is the second kind of code in the case folder:
the port computes the values, the verify script says whether each
computed value meets the printed one, and it says so only through the
verify library, `tools/verify` (Python `tools/verify/verify_lib.py`; R
`verify_lib.R`; MATLAB/Octave `matlab/+verify`; Stata `ado/`), the
installed library of the preamble (`pip install -e <clone>`) found
through the one variable `VERIFY_LIB`, the clone's root (the script
stops by name, `VERIFY-LIBRARY-MISSING`, where it is unset or names no
library).

The clone's commit is the script's pin, and the library's
`VERIFY-VERDICT` line names what it reads at `VERIFY_LIB`: `lib=<sha>`,
the clone's `git rev-parse HEAD`, else the first line of a `.PIN` file
there, which is the full commit or the word `unpinned` (the line read as
bytes with ASCII spaces, tabs and carriage returns stripped at both ends
and nothing else, in the four readers alike; empty after that, it reads
as `unpinned`; any other content refuses by name, `VERIFY-PIN-INVALID`),
else `unpinned`.

The script reads `ledger/ledger.json` with `verify_read_cells` -- the
ledger is the record of what is compared, and the reader refuses by name
a ledger the validator's structural checks refuse -- computes each cell
with the case's own code, and calls `verify_cell` once per cell (a
`Cell` from the reader stands in for the id, the token and the decimals,
so the number of record is the ledger's `printed_parsed` at
`printed_decimals`, and where that field is empty the print itself, read
under the cell's class) or `verify_na` with a reason token of 7.0
(`NOT-A-CALCULATION`, `NO-PRODUCING-CODE`, `OUT-OF-SCOPE`,
`NEEDS-ORIGINAL-SOFTWARE`, or `NONRUNNABLE:<label>`) where the cell has
nothing to compute; `verify_verdict` counts the lines at the end.

The script prints the one `VERIFY-CELL` line of section 4 per cell
(`PASS` where the cell is `REPRODUCED`, `FAIL` where it is `DIFFERS`,
`status=` that status; `leg` the leg met or `-`; `parsed` the print's
number of record), one `VERIFY-NA <value_id> reason=... detail=...` line
per cell declared NA and one
`VERIFY-VERDICT reproduced=<n> differs=<n> na=<n> total=<n> [pin=<n>] lib=<sha> at=<utc>`
line (`pin`, present only when the log holds a section-4 script's lines,
their count; `lib` the full commit the library reads at `VERIFY_LIB`,
else `unpinned`), to stdout and to the log file `verify_outfile` names.

The legs and their order are the library's (7.0: half-unit, port-mc-3se,
relative-0.1pct, printed-truncation, prose-approx, bound), decided in
Python by the ledger validator's own functions and in the other
languages by the same arithmetic pinned to the Python oracle through
`tools/verify/tests/leg_fixtures.tsv`. No helper is written per case and
no table of cells sits beside the script: a value the library cannot
compare is declared NA with its reason, and a printed token the library
cannot read is reported by name.

## Tool index (all open-source, all in this repository)

Install once per environment: `pip install -e <clone of this repository>`
(root `pyproject.toml`; exposes `verify`). Each row
names what a tool is for and how to run its own checks; fixtures and
comparison details are in the package READMEs or, for the single-file
tools, in their module docstrings.

| path | what it is | run it |
|---|---|---|
| `tools/nbrun/` | Runs a notebook's code cells in order without Jupyter, one JSON-lines log, one record per cell | `cd tools/nbrun && python3 -m pytest tests -q` |
| `tools/stata_runner_contract.py` | Judges a Stata batch run from the log's `r(#);` lines | `python3 tools/stata_runner_contract.py selftest` |
| `tools/log_grader.py` | Judges any engine leg from its log under a per-engine error vocabulary (the run verdict) | `python3 tools/log_grader.py selftest` |
| `tools/variant_selectors.py` | Lists the selector variants a script's own branch literals define | `python3 tools/variant_selectors.py selftest` |
| `tools/tex_cells.py` | Reads LaTeX table bodies into a complete cell grid | `python3 tools/tex_cells.py selftest` |
| `tools/verify_scaffold/` | Generates and audits per-case verification scripts and the receipts template | `python3 tools/verify_scaffold/verify_scaffold.py selftest` |
| `tools/verify/` | The library a case's verify script (7.7) calls to compare each computed value with the printed one; modules for Python, R, MATLAB/Octave and Stata | `python3 -m pytest -q tools/verify/tests` |
| `tools/package_preflight.py` | Lists the packages a case's scripts invoke and checks the host before a run | `python3 tools/package_preflight.py selftest` |
| `tools/ledger/` | Writes, validates and derives from `ledger/ledger.json` | `python3 tools/ledger/selftest.py` |
| `tools/staging_resolver.py` | Resolves a deposit's data roots from the code's load targets | `python3 tools/staging_resolver.py selftest` |
| `tools/repairs.py` | Declared substitutions on run copies of deposit code, each asserting its match count | `python3 tools/repairs.py selftest` |
| `tools/r_env_provision.py` | Vintage-pinned R package libraries from dated CRAN snapshots | `python3 tools/r_env_provision.py selftest` |
| `tools/r_env_manifests/` | An example manifest for `tools/r_env_provision.py`: R packages pinned to one CRAN snapshot date | no checks of its own; read through the `--manifest` option of `tools/r_env_provision.py` |

## Glossary

The words below have a sense of their own in this document and in the
tools' documentation.

- **book** (booked, booking): to record a value, a status or a field
  value in the ledger, `card/database.md` or `card/findings.md`.

- **census**: the enumeration of every value the article reports (phase
  2), one row each in the ledger's `values` table (7.0); a census row is
  one entry of it.

- **champion**: the record a `largest_*` field of the field table
  selects, the one with the largest change or gain (7.2).

- **fence**: a stated limit on what a result covers — a print source
  other than the version of record, a compute limit, a licence,
  confidential data, an engine this audit lacks, seed variation —
  recorded with the result, never left implicit.

- **hand**: a person editing by hand; a refusal to a hand, or an edit
  that is a hand's, is left to that person rather than made by the tool
  (`tools/verify_scaffold`).

- **leg**: one engine execution of one script, the unit
  `tools/log_grader.py` grades; by extension each exercise of 5c (its
  speed, multistart and precision legs). In the comparison rule, a leg
  is one of the tests a port value can meet (`comparison_leg`, 7.0).

- **of record**: the one value, comparison or statement the record uses
  where several exist (the number of record a `VERIFY-CELL` line holds a
  value against; a field's statement of record in findings.md, 7.2); the
  version of record is the published version of the article.

- **pin**: a value fixed in advance that a later run must match or use —
  a recorded reference value or tolerance, a sha256 digest, a commit, a
  package or engine version, a thread count or a seed.

- **receipt**: the recorded evidence a claim rests on — the saved output
  of a command actually run (the receipts discipline, preamble) or a
  transcription with its file and line (the `declares_runnable` receipt,
  phase 1); a non-runnability receipt (7.1) lists the print coordinates
  and deposit paths a non-runnability claim rests on.

- **refused by name**: rejected with an error whose message names the
  input, option or rule at fault, never computed silently; stops by name
  and reported by name have the same sense.

- **trip**: a check trips when it reports the failure it exists to catch
  (a negative control must trip, section 5).

License: Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; written by Claude (Anthropic) under his supervision. This text is licensed under the MIT License; see LICENSE, NOTICE and THIRD_PARTY.md.
