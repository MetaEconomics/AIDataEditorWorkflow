% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function q = vfy_shquote(s)
% VFY_SHQUOTE  The string quoted for the shell: double quotes on Windows, single quotes elsewhere.
  s = char(s);
  if ispc()
    q = ['"' strrep(s, '"', '""') '"'];
  else
    q = ['''' strrep(s, '''', '''\''''') ''''];
  end
end
