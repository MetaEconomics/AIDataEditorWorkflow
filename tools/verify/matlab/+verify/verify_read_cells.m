% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function cells = verify_read_cells(ledger_path, ids, exhibit, section)
% VERIFY_READ_CELLS  The ledger's values as a struct array (value_id, printed, printed_parsed,
% printed_decimals, comparison_class, reproduced (a number, NaN for a range or an empty cell, the text
% in reproduced_text), reproduced_se, reproduced_se_method, se_n (the ledger's reproduced_se_n as
% text), status, exhibit, location, appearance_index) through the python step, which validates the ledger first and writes a temporary
% tab-separated file this function reads; a refused ledger is an error naming the validator's checks.
% ids: a cell array of value_ids to keep; exhibit / section: the appearance filters.
  if nargin < 2, ids = {}; end
  if nargin < 3, exhibit = ''; end
  if nargin < 4, section = ''; end
  tsv = [tempname() '.tsv'];
  args = {'read-cells', char(ledger_path)};
  if ~isempty(ids)
    if ischar(ids), ids = {ids}; end
    args = [args {'--ids'} ids(:)'];
  end
  if ~isempty(exhibit), args = [args {'--exhibit', char(exhibit)}]; end
  if ~isempty(section), args = [args {'--section', char(section)}]; end
  args = [args {'--tsv', tsv}];
  [st, lines] = verify.vfy_python(args);
  ref = lines(strncmp(lines, 'REFUSED ', 8));
  if ~isempty(ref)
    error('verify_read_cells: %s', ref{1}(9:end));
  end
  if st ~= 0 || ~any(strncmp(lines, 'CELLS ', 6))
    error('verify_read_cells: the python step failed: %s', verify.vfy_join(lines, ' | '));
  end
  fid = fopen(tsv, 'r');
  header = verify.vfy_split(fgetl(fid), sprintf('\t'));
  cells = struct([]);
  k = 0;
  while true
    l = fgetl(fid);
    if ~ischar(l), break; end
    f = verify.vfy_split(l, sprintf('\t'));
    k = k + 1;
    for j = 1:numel(header)
      if j <= numel(f), v = f{j}; else, v = ''; end
      cells(k).(header{j}) = v;
    end
    cells(k).reproduced_text = cells(k).reproduced;
    cells(k).reproduced = verify.vfy_num_text(cells(k).reproduced_text);      % a range's JSON object reads NaN
    cells(k).printed_decimals = verify.vfy_num_text(cells(k).printed_decimals);
    cells(k).appearance_index = verify.vfy_num_text(cells(k).appearance_index);
  end
  fclose(fid);
  delete(tsv);
end
