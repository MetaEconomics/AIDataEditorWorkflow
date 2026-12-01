% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function s = vfy_frepr(x)
% VFY_FREPR  A double written as the ledger validator writes a float: the shortest decimal with .0 on a
% whole number (the prose-approx unit in a detail: 1.0 at zero decimals, 0.1 at one).
  s = verify.vfy_repr(x);
  if ~isempty(regexp(s, '^-?[0-9]+$', 'once'))
    s = [s '.0'];
  end
end
