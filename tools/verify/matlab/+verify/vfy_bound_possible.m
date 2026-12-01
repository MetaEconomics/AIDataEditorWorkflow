% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function tf = vfy_bound_possible(token)
% VFY_BOUND_POSSIBLE  Whether a print can state a bound: true where it holds a character outside the number
% characters (digits, the point, the comma, plus, hyphen-minus, the minus and dash glyphs of the token rule, the
% whitespace of the table, percent, per mille, round and square brackets, a slash) -- an operator phrase needs a
% letter or a relation glyph, so a token of number characters alone reads no bound and the python step is not
% asked (this module's own rule; the validator's bound reader returns none on every such token).
  cps = verify.vfy_cps(char(token));
  if isempty(cps)
    tf = false;
    return;
  end
  num = [48:57, 46, 44, 43, 45, 37, 40, 41, 91, 93, 47, 8240, 8722, 8208, 8209, 8210, 8211, 8212, 8213, 727, 65123, 65293, 32, 9, 160, 8201, 8239, 8194, 8195, 12288];
  tf = any(~ismember(cps, num));
end
