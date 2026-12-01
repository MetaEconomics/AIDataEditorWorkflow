% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function ok = vfy_is_range(x)
% VFY_IS_RANGE  True for a range-valued port value: a struct with the fields min and max, both finite real
% scalars, min below max.
  ok = isstruct(x) && isscalar(x) && isfield(x, 'min') && isfield(x, 'max') && isnumeric(x.min) && isnumeric(x.max) ...
       && isscalar(x.min) && isscalar(x.max) && isreal(x.min) && isreal(x.max) && isfinite(x.min) && isfinite(x.max) && x.min < x.max;
end
