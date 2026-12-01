% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function n = verify_verdict(lines_or_cells, out)
% VERIFY_VERDICT  Counts the lines -> [reproduced, differs, na] and prints the VERIFY-VERDICT line with the
% library's pin (verify.verify_pin) and the clock's stamp (stdout, and the log `out` when given):
% reproduced= and differs= count this library's cell lines by status, na= the NA lines; a scaffold's pin
% line (CONFIRMED | CONTRADICTED, status=pin) is neither and is counted under pin=<n>, written only when
% such lines are present. The argument is a cell array of lines or of statuses ('REPRODUCED', 'DIFFERS',
% 'NA'), or the path of a log file.
  if nargin < 2, out = ''; end
  if ischar(lines_or_cells)
    fid = fopen(lines_or_cells, 'r');
    if fid < 0
      error('verify_verdict: cannot read %s', lines_or_cells);
    end
    items = {};
    while true
      l = fgetl(fid);
      if ~ischar(l), break; end
      items{end + 1} = l;
    end
    fclose(fid);
  else
    items = lines_or_cells;
  end
  n = [0 0 0];
  pins = 0;
  for i = 1:numel(items)
    x = verify.vfy_line_read(items{i});
    if isempty(x)
      continue;
    end
    if strcmp(x.kind, 'PIN')
      pins = pins + 1;
    else
      k = find(strcmp(x.status, {'REPRODUCED', 'DIFFERS', 'NA'}), 1);
      if ~isempty(k)
        n(k) = n(k) + 1;
      end
    end
  end
  if pins > 0
    pintext = sprintf(' pin=%d', pins);
  else
    pintext = '';
  end
  line = sprintf('VERIFY-VERDICT reproduced=%d differs=%d na=%d total=%d%s lib=%s at=%s', n(1), n(2), n(3), sum(n), pintext, verify.verify_pin(), verify.verify_utc());
  fprintf('%s\n', line);
  if ~isempty(out)
    verify.verify_emit(out, line);
  end
end
