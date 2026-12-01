% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function V = verify_lib()
% VERIFY_LIB  The verify library for MATLAB and GNU Octave: puts the +verify package on the path and
% returns its functions as handles, so a verify script writes
%
%   addpath(fullfile(getenv('VERIFY_LIB'), 'tools', 'verify', 'matlab')); V = verify_lib(); V.verify_require();
%   cells = V.verify_read_cells('<case>/ledger/ledger.json');        % a struct array, one cell each
%   V.verify_cell('t1_c1', 0.4137, '0.414', [], 'plain', [], '', out)  % -> 'REPRODUCED'
%   V.verify_cell('t1_mc', 0.41, '0.414', [], 'plain', 0.002, 'mc-se', out, 400)  % se_n the trailing argument
%   V.verify_cell(cells(1), 0.4137, [], [], 'plain', [], '', out)      % a cell struct in place of the id and token
%   V.verify_na('fig_2', 'NOT-A-CALCULATION', 'a caption', out)        % -> 'NA'
%   V.verify_verdict(out, out)                                         % -> [reproduced differs na]
%   V.verify_smoke('<case>/ledger/ledger.json', 1, out)               % every cell through verify_cell; the SMOKE line
%
% or calls verify.verify_cell(...) and the others by their package names. The functions, their
% positional arguments and the VERIFY-CELL / VERIFY-NA / VERIFY-VERDICT lines are those of
% tools/verify/verify_lib.py. The numeric legs (half-unit, printed-truncation, relative-0.1pct,
% prose-approx, port-mc-3se) are computed here with the ledger validator's arithmetic (verify.vfy_leg:
% the half-unit by the value printed at the printed decimals and, for the tie, by the exact decimal gap
% of the shortest read-back digits; the truncation on those digits toward zero; the relative leg at
% 0.1 percent; the approximate leg within one unit; the resampling leg within three times the port's
% own error under a port-own token, the sweep count se_n -- the ledger's reproduced_se_n, an integer,
% a description, or empty, no minimum applied -- named in the detail as verify.vfy_se_sweep_name reads
% it, and the article's own count where the method's :<detail> states it as paper-n-<m>, read by
% verify.vfy_se_paper_count and named on the line as `, paper-n <m>`); a sign flip meets no numeric leg;
% a port value that is NaN, Inf or -Inf meets none and is written NaN, Inf, -Inf; every number on a line is
% written as its shortest decimal, the digits alone on a whole number. The VERIFY-CELL line carries PASS
% where the status is REPRODUCED and FAIL where it is DIFFERS, then status=; the VERIFY-VERDICT line carries
% lib=<sha|unpinned>, the library's pin (verify.verify_pin: the 40-hex `git rev-parse HEAD` of the root
% when it is a git checkout, else the first line of the root's .PIN file read under the one rule of every
% language -- ASCII spaces, tabs and carriage returns stripped at both ends, nothing else; empty after that
% is unpinned; the full commit or the word unpinned; anything else an error by name VERIFY-PIN-INVALID --
% else unpinned). verify_require is the
% gate a verify script runs first (VERIFY_LIB names the checkout holding this package; the stop
% VERIFY-LIBRARY-MISSING / VERIFY-PIN-INVALID is printed and the engine exits 97). The bound leg, the
% ledger's JSON, a range-valued port value (a struct with min and max) and a printed token this reader
% does not read go to the Python module in one shell step, `python3 -m tools.verify @<argsfile>` with
% the repository root (VERIFY_LIB, else four directories above the package) on PYTHONPATH and the
% arguments written one per line to a temporary file (no shell quoting), whose one output line is read
% back.
  here = fileparts(mfilename('fullpath'));
  if isempty(strfind(path(), here))
    addpath(here);
  end
  V = struct();
  V.verify_read_cells = @verify.verify_read_cells;
  V.verify_printed = @verify.verify_printed;
  V.verify_bound = @verify.verify_bound;
  V.verify_mc = @verify.verify_mc;
  V.verify_compare = @verify.verify_compare;
  V.verify_cell = @verify.verify_cell;
  V.verify_na = @verify.verify_na;
  V.verify_verdict = @verify.verify_verdict;
  V.verify_smoke = @verify.verify_smoke;
  V.verify_pin = @verify.verify_pin;
  V.verify_require = @verify.verify_require;
  V.verify_emit = @verify.verify_emit;
  V.verify_outfile = @verify.verify_outfile;
  V.verify_utc = @verify.verify_utc;
  V.vfy_rel = @verify.vfy_rel;
end
