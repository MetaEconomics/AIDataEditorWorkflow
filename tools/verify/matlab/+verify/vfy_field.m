% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function v = vfy_field(c, name)
% VFY_FIELD  A cell struct's field as text ('' when absent or empty; a number printed shortest).
  v = '';
  if isstruct(c) && isfield(c, name)
    x = c.(name);
    if isnumeric(x) && ~isempty(x) && ~any(isnan(x(:)))
      v = verify.vfy_repr(x(1));
    elseif ischar(x)
      v = x;
    end
  end
end
