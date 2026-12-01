% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function v = vfy_line_field(line, key, next_key)
% VFY_LINE_FIELD  The value of ` key=` on an output line of the python step, up to ` next_key=`, or
% to the end of the line when next_key is empty; '' when the key is absent.
  if nargin < 3 || isempty(next_key)
    pat = [' ' key '=(.*)$'];
  else
    pat = [' ' key '=(.*?) ' next_key '='];
  end
  t = regexp(line, pat, 'tokens', 'once');
  if isempty(t)
    v = '';
  else
    v = t{1};
  end
end
