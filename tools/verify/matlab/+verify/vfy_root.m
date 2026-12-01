% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function r = vfy_root()
% VFY_ROOT  The repository root the python step runs in: VERIFY_LIB when set, else four
% directories above this file (+verify -> matlab -> verify -> tools -> root).
  r = getenv('VERIFY_LIB');
  if isempty(r)
    d = fileparts(mfilename('fullpath'));
    for k = 1:4
      d = fileparts(d);
    end
    r = d;
  end
end
