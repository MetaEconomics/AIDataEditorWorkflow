% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function v = vfy_round_pow10(x, k)
% VFY_ROUND_POW10  x rounded to a multiple of 10^k (k >= 1) on its exact decimal digits, half to even, as the
% nearest double: the three steps of the ledger validator's fixed() at a negative decimal (Python's round(x, -k)
% rounds the double's exact decimal value half to even and returns the nearest double to the result; '%.0f'
% then prints that double's digits). The digits above the place are split from those below it (the integer
% digits of |x| from sprintf, exact: floor(|x|) is the whole part of the double, which sprintf writes as digits),
% the lower digits compared against 5 followed by zeros (a fractional part of |x| counts above zero), a tie
% resolved to the even upper digit, and the rounded digits followed by zeros read as the nearest double by
% verify.vfy_nearest (digit vectors, the correctly rounded reading); the digit comparisons decide every step,
% and the engine's reader of decimal text is not called -- the engine's round() is called in one place,
% verify.vfy_nearest's hint, where it proposes a bracket that the same digit comparisons check before it is
% used.
  x = double(x);
  if ~isfinite(x) || x == 0
    v = x;
    return;
  end
  a = abs(x);
  I = sprintf('%.0f', floor(a));
  frac_pos = a ~= floor(a);
  n = numel(I);
  if n <= k
    hi = '0'; lo = I;
  else
    hi = I(1:n - k); lo = I(n - k + 1:end);
  end
  lo = [repmat('0', 1, k - numel(lo)) lo];
  c = verify.vfy_big('cmp', lo, ['5' repmat('0', 1, k - 1)]);
  up = c > 0 || (c == 0 && frac_pos) || (c == 0 && mod(hi(end) - '0', 2) == 1);
  if up
    hi = verify.vfy_big('add', hi, '1');
  end
  v = verify.vfy_nearest([hi repmat('0', 1, k)]);
  if x < 0
    v = -v;
  end
end
