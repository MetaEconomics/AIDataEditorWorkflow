% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function n = verify_smoke(ledger, port, out, label)
% VERIFY_SMOKE  Every cell of a ledger through verify_cell with one stand-in port value (1 unless given):
% verify_read_cells -- a refused ledger prints `REFUSED [<label> ]<why>` and returns n.refused true with no SMOKE line;
% the python step failing on a ledger that is not refused is one stop under the value_id `-` -- then
% verify_cell(cells(i), port, [], [], 'plain', [], '', out) on each cell in the ledger's order, every error
% caught (try), printed as one line `SMOKE-STOP <value_id> <identifier>: <message>` (stdout, and the log
% `out` when given) and counted, and the SMOKE line closes the run: `SMOKE [<label> ]cells=<n>
% reproduced=<n> differs=<n> na=<n> stops=<n>` -> the struct n (refused, cells, reproduced, differs, na,
% stops). A library in order gives stops = 0 on every ledger the validator accepts; the statuses on a
% stand-in value carry no verdict.
  if nargin < 2 || isempty(port), port = 1; end
  if nargin < 3, out = ''; end
  if nargin < 4, label = ''; end
  head = char(label);
  if ~isempty(head), head = [head ' ']; end
  n = struct('refused', false, 'cells', 0, 'reproduced', 0, 'differs', 0, 'na', 0, 'stops', 0);
  try
    cells = verify.verify_read_cells(ledger);
  catch err
    msg = regexprep(err.message, '^verify_read_cells: ', '');
    if strncmp(msg, 'the python step failed', 22)
      say(out, ['SMOKE-STOP - ' vfy_err_name(err) ': ' verify.vfy_one_line(msg)]);
      n.stops = 1;
      cells = struct([]);
    else
      say(out, ['REFUSED ' head verify.vfy_one_line(msg)]);
      n.refused = true;
      return;
    end
  end
  n.cells = numel(cells);
  for i = 1:numel(cells)
    try
      status = verify.verify_cell(cells(i), port, [], [], 'plain', [], '', out);
    catch err
      say(out, sprintf('SMOKE-STOP %s %s: %s', char(cells(i).value_id), vfy_err_name(err), verify.vfy_one_line(err.message)));
      n.stops = n.stops + 1;
      continue;
    end
    if strcmp(status, 'REPRODUCED')
      n.reproduced = n.reproduced + 1;
    elseif strcmp(status, 'DIFFERS')
      n.differs = n.differs + 1;
    elseif strcmp(status, 'NA')
      n.na = n.na + 1;
    end
  end
  say(out, verify.vfy_smoke_line(n, label));
end

function say(out, line)
  fprintf('%s\n', line);
  if ~isempty(out)
    verify.verify_emit(out, line);
  end
end

function name = vfy_err_name(err)
% the error's identifier where it has one, else the word error
  name = 'error';
  try
    if ~isempty(err.identifier), name = err.identifier; end
  catch
  end
end
