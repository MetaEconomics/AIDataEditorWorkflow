% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function r = vfy_rel(a, b)
% VFY_REL  |a - b| / max(|b|, realmin): the relative difference the detail fields print.
  r = abs(double(a) - double(b)) / max(abs(double(b)), realmin);
end
