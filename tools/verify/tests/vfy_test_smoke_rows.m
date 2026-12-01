% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function [ids, statuses, parsed, lines] = vfy_test_smoke_rows(logfile)
% VFY_TEST_SMOKE_ROWS  The VERIFY-CELL lines of a smoke's log (the selftest test_verify_lib.m): the value_id,
% the status and the parsed field of each, and every line of the file.
  lines = {};
  fid = fopen(logfile, 'r');
  if fid < 0
    error('vfy_test_smoke_rows: cannot read %s', logfile);
  end
  while true
    l = fgetl(fid);
    if ~ischar(l), break; end
    lines{end + 1} = l;
  end
  fclose(fid);
  ids = {}; statuses = {}; parsed = {};
  for i = 1:numel(lines)
    t = regexp(lines{i}, '^VERIFY-CELL (\S+) (PASS|FAIL) status=(\S+) leg=\S+ port=\S+ printed=.* parsed=(\S+) decimals=', 'tokens', 'once');
    if ~isempty(t)
      ids{end + 1} = t{1}; statuses{end + 1} = t{3}; parsed{end + 1} = t{4};
    end
  end
end
