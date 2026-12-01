% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function x = vfy_line_read(s)
% VFY_LINE_READ  A line read back as a struct (kind, status, mark), or [] where the line is none of: this
% library's cell line (PASS | FAIL with status=REPRODUCED | DIFFERS, the mark being the status), a
% scaffold's pin line (CONFIRMED | CONTRADICTED with status=pin), an NA line, a bare status word (no mark).
  x = [];
  s = char(s);
  if any(strcmp(s, {'REPRODUCED', 'DIFFERS', 'NA'}))
    x = struct('kind', 'status', 'status', s, 'mark', '');
    return;
  end
  t = regexp(s, '^VERIFY-CELL \S+ (PASS|FAIL|CONFIRMED|CONTRADICTED) status=(\S+) leg=', 'tokens', 'once');
  if ~isempty(t)
    mark = t{1}; status = t{2};
    if (strcmp(mark, 'PASS') && strcmp(status, 'REPRODUCED')) || (strcmp(mark, 'FAIL') && strcmp(status, 'DIFFERS'))
      x = struct('kind', 'CELL', 'status', status, 'mark', mark);
    elseif any(strcmp(mark, {'CONFIRMED', 'CONTRADICTED'})) && strcmp(status, 'pin')
      x = struct('kind', 'PIN', 'status', 'pin', 'mark', mark);
    end
    return;
  end
  if ~isempty(regexp(s, '^VERIFY-NA \S+ reason=', 'once'))
    x = struct('kind', 'NA', 'status', 'NA', 'mark', '');
  end
end
