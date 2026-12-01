# Third-party components

AI Data Editor Workflow is MIT (LICENSE, Copyright (c) 2026 Anthropic, PBC; created by
Matthew D. Schwartz, code written by Claude (Anthropic) under his supervision): the code, the documentation pages
and the test fixtures (NOTICE, "Licensing"). The components below are third-party or
derived from third-party work; each
third-party component keeps its own license and copyright, which this repository does not
and cannot change. Each entry states the source and its terms as found.

## A. Vendored, forked or derived third-party source in this repository

None. No file of this repository carries third-party source code; every file that carries an
SPDX-License-Identifier line states MIT.

## B. Third-party data in this repository

None. No file of this repository carries a third-party data file.

## C. External engines and libraries used but not bundled

None is bundled. The tools run on Python; the verify library (`tools/verify/`) also has modules for R, for MATLAB
and GNU Octave and for Stata, which run under those programs as the user installs them; those
programs keep their own licenses and are obtained from their own distributors.

- GNU Octave (the GNU Octave project), GPL-3.0-or-later, external: the MATLAB/Octave module of the verify library
  (`tools/verify/matlab/`) runs under it; no file of Octave or of its packages is in this tree.
- R (the R Foundation), GPL-2 | GPL-3, external: the R module of the verify library
  (`tools/verify/verify_lib.R`) runs under base R, and `tools/r_env_provision.py` installs, into a library
  directory the user names, the CRAN packages a manifest names; no R source file and no CRAN package is in this
  tree.
- Stata (StataCorp LLC), MATLAB and its toolboxes (The MathWorks, Inc.), SAS (SAS Institute
  Inc.), GAUSS (Aptech Systems, Inc.), Mathematica (Wolfram Research, Inc.) and EViews:
  commercial programs, external and never bundled. This tree contains no source code,
  compiled file or internal file of any of them, and to the best of our knowledge none was
  read in writing it. A user of this repository needs none of them.

## D. Basis of this repository's code

This repository contains no source code of Stata, MATLAB,
SAS, GAUSS, EViews or Mathematica, or of the toolboxes and add-ons their vendors supply, and to the best of our
knowledge none was read in writing it. Third-party material is used only as its own licence permits, keeps
its copyright notice and is listed in this file; no file carries a copyleft licence (GPL, LGPL or AGPL). The full
statement is in NOTICE.

How these statements were checked. The following checks were run on the files as they are in this repository.

A search of every file of this repository for revision-control keyword markers (the RCS and CVS keywords, such as
Revision and Id) and for copyright lines that name a commercial vendor found none.

The following comparison found no copied passage:

- every `.m` file of this repository, as token sequences with comments dropped, against the function files of GNU
  Octave 8.4.0 and of the Octave packages installed with it.

A comparison of this kind finds copied passages; it does not find a rule restated in other words. No comparison was
made with the files of MATLAB or of its toolboxes.

## Trademarks

MATLAB is a trademark of The MathWorks, Inc.; Stata of StataCorp LLC; SAS of SAS
Institute Inc.; GAUSS of Aptech Systems, Inc.; Mathematica of
Wolfram Research, Inc. EViews,
Knitro and the other product names used here are trademarks of their respective owners.
Each may be registered in some jurisdictions. This project is not affiliated with,
endorsed by or sponsored by any of them; the names are used only to identify the
software.
