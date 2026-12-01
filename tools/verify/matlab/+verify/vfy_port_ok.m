% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function ok = vfy_port_ok(x)
% VFY_PORT_OK  A port value this module compares: one real number (NaN, Inf and -Inf included), or a
% range given as a struct with the fields min and max (both finite, min below max).
  ok = (isnumeric(x) && isscalar(x) && isreal(x)) || verify.vfy_is_range(x);
end
