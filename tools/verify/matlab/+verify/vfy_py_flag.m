% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function ok = vfy_py_flag(s)
% VFY_PY_FLAG  The ok= field of a python-step line: true, false, or NaN for none.
  switch s
    case 'true'
      ok = true;
    case 'false'
      ok = false;
    otherwise
      ok = NaN;
  end
end
