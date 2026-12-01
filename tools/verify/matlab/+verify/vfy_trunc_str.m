% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function s = vfy_trunc_str(x, dec)
% VFY_TRUNC_STR  The value truncated toward zero at dec decimals on its shortest read-back digits,
% as a plain string (the printed-truncation leg); a negative dec zeroes that many integer digits.
  N = verify.vfy_dec_norm(verify.vfy_repr(x));
  d = N.digits; e = N.e;
  if e >= 0
    int = [d repmat('0', 1, e)]; frac = '';
  else
    k = -e;
    if numel(d) <= k
      d = [repmat('0', 1, k - numel(d) + 1) d];
    end
    int = d(1:end - k); frac = d(end - k + 1:end);
  end
  int = verify.vfy_big('strip', int);
  if dec >= 0
    frac = [frac repmat('0', 1, dec)];
    frac = frac(1:dec);
    if dec > 0
      s = [int '.' frac];
    else
      s = int;
    end
  else
    k = -dec;
    if numel(int) <= k
      s = '0';
    else
      s = [int(1:end - k) repmat('0', 1, k)];
    end
  end
  if N.neg && any(s >= '1' & s <= '9')
    s = ['-' s];
  end
end
