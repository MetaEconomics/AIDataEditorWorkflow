% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function n = vfy_dec_norm(s)
% VFY_DEC_NORM  A decimal string (plain or with an exponent) as a struct: neg, digits (no leading
% zeros; '0' for zero) and e, the power of ten of the last digit: value = (-1)^neg * digits * 10^e. The
% exponent is read digit by digit into a double (no reader of decimal text), an exponent of more than 15 digits
% after its leading zeros as 10^15 with its sign -- every such value lies beyond the range of a double, and
% verify.vfy_nearest reads it as Inf or 0 by the sign of the exponent before any digit vector is built -- so
% '1e2147483648' and '1e99999999999' read as Python's float() reads them, Inf and (with a minus) 0.
  s = verify.vfy_trim(char(s));               % the ends stripped of the whitespace table, as the R reader strips them
  n.neg = ~isempty(s) && s(1) == '-';
  s = regexprep(s, '^[-+]', '');
  if isempty(regexp(s, '^[0-9]*(\.[0-9]*)?([eE][-+]?[0-9]+)?$', 'once')) || isempty(regexp(s, '[0-9]', 'once'))
    error('vfy_dec_norm: not a decimal string: %s', s);
  end
  ex = 0;
  k = find(s == 'e' | s == 'E', 1);
  if ~isempty(k)
    x = s(k + 1:end); xs = 1;                 % the exponent, a whole number read digit by digit
    if x(1) == '-', xs = -1; x = x(2:end); elseif x(1) == '+', x = x(2:end); end
    x = regexprep(x, '^0+', '');
    ex = 0;
    if numel(x) > 15
      ex = 1e15;
    else
      for i = 1:numel(x), ex = ex * 10 + (x(i) - '0'); end
    end
    ex = xs * ex;
    s = s(1:k - 1);
  end
  frac = '';
  k = find(s == '.', 1);
  if ~isempty(k)
    frac = s(k + 1:end);
    s = s(1:k - 1);
  end
  digits = regexprep([s frac], '^0+', '');
  n.e = ex - numel(frac);
  if isempty(digits)
    digits = '0';
    n.neg = false;
  end
  n.digits = digits;
end
