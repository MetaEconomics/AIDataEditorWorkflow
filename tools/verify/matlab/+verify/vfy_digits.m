% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function out = vfy_digits(op, a, b)
% VFY_DIGITS  Exact arithmetic on vectors of decimal digits (0-9, the most significant first), every value
% exact: 'of' -> the digits of sprintf('%.*f', b, a), the point dropped (a = the double, b = the fractional
% digits; the module requires sprintf('%.*f') to write the exact decimal expansion of a double at the asked
% precision, correctly rounded at that precision, and the selftest checks it on 2^-1074 at 1074 fractional
% digits and on the 20,000 doubles whose shortest forms it pins against Python); 'add' -> a + b and 'sub' -> a - b
% (a >= b) on vectors of one length, the sum one digit longer where it carries out; 'scale' -> a * b for a
% small whole b; 'cmp' -> -1 / 0 / 1 on vectors of one length. No double is read back from text to decide
% anything.
  switch op
    case 'of'
      s = double(sprintf('%.*f', b, a)) - 48;
      out = s(s >= 0);
    case 'add'
      s = a + b;
      while true
        k = find(s >= 10);
        if isempty(k), break; end
        s(k) = s(k) - 10;
        if k(1) == 1, s = [0 s]; k = k + 1; end
        s(k - 1) = s(k - 1) + 1;
      end
      out = s;
    case 'sub'
      s = a - b;
      while true
        k = find(s < 0);
        if isempty(k), break; end
        s(k) = s(k) + 10;
        s(k - 1) = s(k - 1) - 1;
      end
      out = s;
    case 'scale'
      s = a * b;
      while true
        k = find(s >= 10);
        if isempty(k), break; end
        carry = floor(s(k) / 10);
        s(k) = mod(s(k), 10);
        if k(1) == 1, s = [0 s]; k = k + 1; end
        s(k - 1) = s(k - 1) + carry;
      end
      out = s;
    case 'cmp'
      k = find(a ~= b, 1);
      if isempty(k)
        out = 0;
      elseif a(k) > b(k)
        out = 1;
      else
        out = -1;
      end
    otherwise
      error('vfy_digits: no such operation %s', op);
  end
end
