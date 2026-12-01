% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function rc = smoke_ledgers(list_file, port, out)
% SMOKE_LEDGERS  The row-feeding smoke over a list of ledgers (the MATLAB/Octave part of a test set that runs over a
% list of ledgers where MATLAB or Octave is present): for every line `<case><TAB><ledger path>` of the list file,
% verify.verify_smoke(ledger, port, out, case) prints the VERIFY-CELL lines and one `SMOKE <case> cells=<n>
% reproduced=<n> differs=<n> na=<n> stops=<n>` line (a refused ledger `REFUSED <case> <why>`), then `SMOKE-ALL
% ledgers=<n> stops=<n> refused=<n>` closes the run -> rc 1 where a stop was counted, else 0; when the engine runs
% this function from the command line (`octave-cli --norc --eval` or `matlab -batch`) it exits with that status.
%
% Run from the repository root (the root is VERIFY_LIB when set, else found from this file's path):
%   octave-cli --norc --eval "addpath('tools/verify/tests'); smoke_ledgers('<list.tsv>')"
%   matlab -batch "addpath('tools/verify/tests'); smoke_ledgers('<list.tsv>')"
% A relative ledger path in the list is read against the list file's directory. Blank lines and lines opening
% with `#` are skipped.
  if nargin < 2 || isempty(port), port = 1; end
  if nargin < 3, out = ''; end
  here = fileparts(mfilename('fullpath'));
  root = getenv('VERIFY_LIB');
  if isempty(root), root = fullfile(here, '..', '..', '..'); end
  setenv('VERIFY_LIB', root);
  addpath(fullfile(root, 'tools', 'verify', 'matlab'));
  if ischar(port), port = verify.vfy_nearest(port); end
  V = verify_lib();
  fid = fopen(list_file, 'r');
  if fid < 0
    error('smoke_ledgers: cannot read %s', list_file);
  end
  base = fileparts(list_file);
  if isempty(base), base = pwd(); end
  stops = 0; refused = 0; ledgers = 0;
  while true
    ln = fgetl(fid);
    if ~ischar(ln), break; end
    if isempty(strtrim(ln)) || strncmp(strtrim(ln), '#', 1), continue; end
    parts = strsplit(ln, sprintf('\t'), 'collapsedelimiters', false);
    if numel(parts) < 2
      fclose(fid);
      error('smoke_ledgers: a list line is `<case><TAB><ledger path>`, not ''%s''', ln);
    end
    case_name = strtrim(parts{1}); ledger = strtrim(parts{2});
    if isempty(regexp(ledger, '^(/|[A-Za-z]:)', 'once')), ledger = fullfile(base, ledger); end
    ledgers = ledgers + 1;
    n = V.verify_smoke(ledger, port, out, case_name);
    stops = stops + n.stops;
    if n.refused, refused = refused + 1; end
  end
  fclose(fid);
  line = sprintf('SMOKE-ALL ledgers=%d stops=%d refused=%d', ledgers, stops, refused);
  fprintf('%s\n', line);
  if ~isempty(out)
    V.verify_emit(out, line);
  end
  rc = double(stops > 0);
  if nargout == 0
    exit(rc);
  end
end
