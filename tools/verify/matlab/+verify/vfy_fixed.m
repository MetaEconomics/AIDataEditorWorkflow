% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function s = vfy_fixed(dec, x)
% VFY_FIXED  The value printed at dec decimals (sprintf: the module requires the engine's fixed-point display of a
% double to be exact at the asked width, and the selftest checks it on the listed doubles), the signed zero folded; a negative
% dec -- the place of the last digit of an exponent print, 1e5 at -5 -- prints the value rounded to that power
% of ten on its exact decimal digits, half to even (verify.vfy_round_pow10), with no decimals: the ledger
% validator's fixed().
  if dec < 0
    s = sprintf('%.0f', verify.vfy_round_pow10(x, -dec));
  else
    s = sprintf('%.*f', dec, x);
  end
  if s(1) == '-' && ~any(s >= '1' & s <= '9')   % a signed zero, every digit 0, folded
    s = s(2:end);
  end
end
