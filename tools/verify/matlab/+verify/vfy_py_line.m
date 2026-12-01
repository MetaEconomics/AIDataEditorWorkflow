% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function line = vfy_py_line(st, lines, head, what)
% VFY_PY_LINE  The one output line of the python step opening with `head `, or an error naming `what`.
  hit = lines(strncmp(lines, [head ' '], numel(head) + 1));
  if st ~= 0 || isempty(hit)
    error('%s: the python step failed: %s', what, verify.vfy_join(lines, ' | '));
  end
  line = hit{1};
end
